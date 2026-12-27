# -*- coding: utf-8 -*-
"""새 판 올리기 버튼(pilot-update.yml): 사람이 누를 때만, 지금 main 의 판만 올리고, 공개되는 기록에 계좌 · 손익을 남기지 않는다.
서버에서 돌 글을 그대로 꺼내 가짜 curl · 가짜 폴더로 돌려 본다. start_live.sh 자체는 tests/test_start_live.py 가 본다."""
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_deploy_manual import code_lines, triggers  # noqa: E402

SRC = (ROOT / ".github" / "workflows" / "pilot-update.yml").read_text(encoding="utf-8")
SIZE = (ROOT / ".github" / "workflows" / "pilot-size.yml").read_text(encoding="utf-8")
SCRIPT = textwrap.dedent(SRC.split("          script: |\n", 1)[1])
FIND = textwrap.dedent(SRC.split("        id: main\n        run: |\n", 1)[1].split("      - name:", 1)[0])
SHA = "ab" * 20
START = """echo "· 새 매수를 막았다(STOP)"
echo "$1" > "$HOME_DIR/asked"
echo "평소를 낸 종목 61개 · 우리 기록이 모자라 뺌 200 · 유의 종목이라 뺌 3 · 봉을 못 받아 뺌 0"
echo "지금 살 만한 종목 2개(AAA BBB)"
echo BASELINE_OK
echo "· 들고 있는 것: DOS (새 판이 이어서 판다)"
echo "  · 원화 충분"
echo "  · 계좌에 이미 있어 시범이 사지 않을 코인: BTC"
%s
echo "0123abcd  scalp/pilot/ob_pilot.py"
echo "[ob_pilot 실주문] 누적 -2877원 · 열린 것 1"
echo "LIVE_OK (직전 거래로 그때그때 · 동시 3종목 · 하루 60번)"
"""


class Button(unittest.TestCase):
    def test_only_a_person_can_start_it_and_only_from_main(self):
        self.assertEqual(triggers(SRC), ["workflow_dispatch"])
        for word in ("push:", "pull_request", "schedule:", "workflow_run", "repository_dispatch", "workflow_call"):
            self.assertFalse(any(word in ln for ln in code_lines(SRC)), word)
        self.assertIn("if: github.ref != 'refs/heads/main'", SRC)

    def test_the_key_goes_to_the_same_pinned_action_and_the_two_buttons_never_run_together(self):
        for part in ("appleboy/ssh-action@029f5b4aeeeb58fdfe1410a5d17f967dacf36262", "group: pilot-size", "cancel-in-progress: false", "permissions: {}"):
            self.assertIn(part, SRC)
            self.assertIn(part, SIZE)
        self.assertNotIn("${{", SCRIPT)

    def test_it_never_touches_the_other_bot_or_the_keys(self):
        for word in ("bot.py", ".env", "upbit-bot", "journalctl", "git ", "rm -rf"):
            self.assertNotIn(word, SCRIPT)


class WhichVersion(unittest.TestCase):
    """목록의 지난 실행을 '다시 실행'하면 github.sha 는 그때의 커밋이다. 그것을 쓰지 않고 누른 때의 main 을 읽어 올린다."""

    def find(self, says, code=0):
        with tempfile.TemporaryDirectory() as d:
            git = Path(d) / "git"
            git.write_text('#!/bin/bash\necho "$@" > "%s/asked"\nprintf %%b "%s"\nexit %d\n' % (d, says, code), encoding="utf-8")
            git.chmod(0o755)
            r = subprocess.run(["bash", "-e", "-c", FIND], capture_output=True, text=True, timeout=60, env=dict(
                os.environ, PATH="%s:%s" % (d, os.environ["PATH"]), GITHUB_REPOSITORY="some/repo", GITHUB_OUTPUT=d + "/out", GITHUB_SHA="cd" * 20))
            out = Path(d) / "out"
            return r.returncode, r.stdout, out.read_text() if out.exists() else "", (Path(d) / "asked").read_text().strip()

    def test_it_takes_what_main_is_now_not_the_commit_of_the_old_run(self):
        self.assertEqual(self.find(SHA + "\\trefs/heads/main\\n"), (0, "올리는 판 abababab\n", "sha=%s\n" % SHA, "ls-remote https://github.com/some/repo refs/heads/main"))
        self.assertIn("SHA: ${{ steps.main.outputs.sha }}", SRC)
        self.assertNotIn("github.sha", "\n".join(code_lines(SRC)))
        self.assertLess(SRC.index("id: main"), SRC.index("ssh-action@"))

    def test_without_a_number_the_server_is_never_reached(self):
        for says, code in (("", 0), ("", 128), ("not-a-number\\trefs/heads/main\\n", 0), (SHA[:12] + "\\trefs/heads/main\\n", 0), (SHA + "\\ta\\n" + SHA + "\\tb\\n", 0)):
            got = self.find(says, code)
            self.assertEqual(got[:3], (1, "::error::지금 main 의 판을 읽지 못했다 (서버는 그대로다)\n", ""), (says, code))
        for word in ("continue-on-error", "always()", "failure()"):               # 앞 단계가 실패하면 서버 단계는 돌지 않는다
            self.assertNotIn(word, SRC)


class OnTheServer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / "bin").mkdir()
        (self.dir / "tmp").mkdir()
        curl = self.dir / "bin" / "curl"
        curl.write_text('#!/bin/bash\n[ -z "${NO_NET:-}" ] || exit 22\necho "${@: -3:1}" > "%s/url"\ncp "%s/start" "${@: -1}"\n' % (self.dir, self.dir), encoding="utf-8")
        curl.chmod(0o755)

    def press(self, middle="echo READY_OK", **env):
        (self.dir / "start").write_text(START % middle, encoding="utf-8")
        text = SCRIPT.replace("/tmp/", str(self.dir / "tmp") + "/").replace("/home/ubuntu/ob_pilot_state", str(self.dir))
        self.assertNotIn("/home/ubuntu", text)
        r = subprocess.run(["bash", "-c", text], env=dict(os.environ, SHA=SHA, HOME_DIR=str(self.dir), PATH="%s:%s" % (self.dir / "bin", os.environ["PATH"]), **env),
                           capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout

    def test_it_runs_that_commits_script_and_shows_only_public_lines(self):
        code, out = self.press()
        self.assertEqual(code, 0)
        self.assertEqual(out, "평소를 낸 종목 61개 · 우리 기록이 모자라 뺌 200 · 유의 종목이라 뺌 3 · 봉을 못 받아 뺌 0\n지금 살 만한 종목 2개(AAA BBB)\nBASELINE_OK\nREADY_OK\n"
                              "0123abcd  scalp/pilot/ob_pilot.py\nLIVE_OK (직전 거래로 그때그때 · 동시 3종목 · 하루 60번)\n")
        self.assertEqual((self.dir / "asked").read_text().strip(), SHA)
        self.assertEqual((self.dir / "url").read_text().strip(), "https://raw.githubusercontent.com/pressk2start/JJINJJINJJJIN-E-YA/%s/scalp/pilot/start_live.sh" % SHA)
        self.assertIn("누적 -2877원", (self.dir / "start_live.log").read_text(encoding="utf-8"))      # 빠진 줄은 서버에 남는다
        self.assertEqual(list((self.dir / "tmp").iterdir()), [])

    def test_a_failure_is_told_with_its_reason_but_not_the_balance(self):
        code, out = self.press('echo "  ✗ 쓸 수 있는 원화가 한 번 살 금액(6013원)보다 적다"; echo "  ✗ 옛 봇(bot.py)이 돌고 있다"; echo READY_FAIL; '
                               'echo "✗ 점검을 통과하지 못했다(위의 ✗ 줄)"; echo "START_FAIL (지금은 아무것도 새로 사지 않는다)"; exit 1')
        self.assertEqual(code, 1)
        self.assertTrue(out.endswith("BASELINE_OK\n  ✗ 원화를 확인한다\n  ✗ 옛 봇(bot.py)이 돌고 있다\nREADY_FAIL\n✗ 점검을 통과하지 못했다(위의 ✗ 줄)\nSTART_FAIL (지금은 아무것도 새로 사지 않는다)\n"), out)

    def test_nothing_runs_when_the_script_cannot_be_fetched(self):
        code, out = self.press(NO_NET="1")
        self.assertEqual((code, out, (self.dir / "asked").exists()), (1, "START_FAIL 스크립트를 받지 못했다 (서버는 그대로다)\n", False))


if __name__ == "__main__":
    unittest.main()
