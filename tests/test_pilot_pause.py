# -*- coding: utf-8 -*-
"""매수 쉬기 · 다시 사기 버튼(pilot-pause.yml): 사람이 누를 때만 돌고, STOP 파일 하나만 만들거나 지운다. 서버에서 돌 글을 그대로 꺼내 가짜 폴더에서 돌려 본다.
STOP 이 있으면 새로 사지 않고 들고 있는 것은 파는 것은 tests/test_ob_live.py 가, 쉬는 동안에도 기록이 이어지는 것은 tests/test_ob_paths.py 가 본다."""
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scalp" / "pilot"), str(ROOT / "tests")]
import ob_live as ol  # noqa: E402
from test_deploy_manual import code_lines, triggers  # noqa: E402

SRC = (ROOT / ".github" / "workflows" / "pilot-pause.yml").read_text(encoding="utf-8")
SCRIPT = textwrap.dedent(SRC.split("          script: |\n", 1)[1])


class Button(unittest.TestCase):
    def test_only_a_person_can_start_it_and_only_from_main(self):
        self.assertEqual(triggers(SRC), ["workflow_dispatch"])
        for word in ("push:", "pull_request", "schedule:", "workflow_run", "repository_dispatch", "workflow_call"):
            self.assertFalse(any(word in ln for ln in code_lines(SRC)), word)
        self.assertIn("if: github.ref != 'refs/heads/main'", SRC)

    def test_it_shares_the_pinned_action_and_the_queue_with_the_other_buttons(self):
        for name in ("pilot-size.yml", "pilot-update.yml"):
            other = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            for part in ("appleboy/ssh-action@029f5b4aeeeb58fdfe1410a5d17f967dacf36262", "group: pilot-size", "cancel-in-progress: false", "permissions: {}"):
                self.assertIn(part, SRC)
                self.assertIn(part, other)
        self.assertNotIn("${{", SCRIPT)

    def test_anything_but_buying_again_means_a_pause(self):
        """고를 수 있는 것은 둘이고, 그냥 누르면 쉬기다. 값이 비거나 달라도 쉬는 쪽으로 간다."""
        self.assertIn('default: "매수 쉬기"\n        options:\n          - "매수 쉬기"\n          - "다시 사기"\n\n', SRC)
        self.assertIn("WHAT: ${{ inputs.what == '다시 사기' && 'resume' || 'pause' }}", SRC)

    def test_it_touches_nothing_but_the_stop_file(self):
        for word in ("restart", "systemctl start", "systemctl stop", "enable", "sudo", "journalctl", ".env", "ledger", "state_live", "bot.py", "upbit-bot", "rm -r", "git ", "curl", "python"):
            self.assertNotIn(word, SCRIPT)
        self.assertEqual(ol.STOP_NAME, "STOP")
        self.assertIn('rm "$D/STOP"\n', SCRIPT)


class OnTheServer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir, self.bin = Path(tmp.name) / "state", Path(tmp.name) / "bin"
        self.dir.mkdir()
        self.bin.mkdir()
        self.stop = self.dir / "STOP"
        (self.dir / "score.json").write_text("{}", encoding="utf-8")
        tool = self.bin / "systemctl"
        tool.write_text('#!/bin/bash\necho "$@" >> "%s/calls"\ncase "$2" in ob-pilot-live) s="${LIVE:-active}";; crash-pilot) s="${CRASH:-inactive}";; *) s=inactive;; esac\n'
                        'echo "$s"\n[ "$s" = active ]\n' % self.bin, encoding="utf-8")      # 진짜처럼, 켜져 있지 않으면 0 이 아닌 값으로 끝난다
        tool.chmod(0o755)

    def press(self, what, **env):
        text = SCRIPT.replace("/home/ubuntu/ob_pilot_state", str(self.dir))
        self.assertNotIn("/home/ubuntu", text)
        r = subprocess.run(["bash", "-c", text], env=dict(os.environ, WHAT=what, PATH="%s:%s" % (self.bin, os.environ["PATH"]), **env), capture_output=True, text=True, timeout=60)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir() if p.name != "STOP"), ["score.json"])      # 다른 것은 만들지도 지우지도 않는다
        self.assertEqual((r.stderr, r.stdout.count("\n")), ("", 1))
        return r.returncode, r.stdout.strip()

    def text(self):
        return self.stop.read_text(encoding="utf-8") if self.stop.exists() else None

    def test_pause_and_buy_again(self):
        self.assertEqual(self.press("pause"), (0, "PAUSE_OK 새로 사지 않는다. 들고 있는 것은 규칙대로 팔고 기록은 이어진다 · 실매매 켜짐"))
        self.assertEqual(self.text(), "button\n")
        self.assertEqual(self.press("pause"), (0, "PAUSE_OK 이미 쉬고 있다 · 실매매 켜짐"))
        self.assertEqual(self.text(), "button\n")
        self.assertEqual(self.press("resume"), (0, "PAUSE_OK 다시 산다(다음 분부터) · 실매매 켜짐"))
        self.assertIsNone(self.text())
        self.assertEqual(self.press("resume"), (0, "PAUSE_OK 쉬고 있지 않다(바꾼 것 없음) · 실매매 켜짐"))
        self.assertIsNone(self.text())
        calls = (self.bin / "calls").read_text(encoding="utf-8").splitlines()
        self.assertEqual(sorted(set(calls)), ["is-active crash-pilot", "is-active drop-pilot", "is-active ob-pilot-live"])      # 켜거나 끄지 않는다

    def test_what_a_failed_update_left_is_not_opened_here(self):
        """배포가 끝나지 못해 남은 STOP 을 여기서 풀면, 되돌린 옛 판이 까닭도 모른 채 사기 시작한다. 쉬기로 바꾸는 것은 된다(그 뒤에 새 판이 켜져도 사지 않는다)."""
        self.stop.write_text("deploy\n", encoding="utf-8")
        code, out = self.press("resume")
        self.assertEqual((code, self.text()), (1, "deploy\n"))
        self.assertIn("PAUSE_FAIL 새 판 올리기가 끝나지 못해 멈춘 것이다", out)
        self.assertEqual((self.press("pause")[0], self.text()), (0, "button\n"))

    def test_a_stop_made_by_hand(self):
        for text in ("", "점심까지 멈춤\n"):                      # touch 로 만든 빈 것도 사람이 만든 것이다
            self.stop.write_text(text, encoding="utf-8")
            self.assertEqual((self.press("pause"), self.text()), ((0, "PAUSE_OK 이미 쉬고 있다 · 실매매 켜짐"), text))
            self.assertEqual((self.press("resume")[0], self.text()), (0, None))

    def test_two_programs_never_buy_together(self):
        """고문 12/22: 급락 프로그램이 켜져 있을 때 STOP 을 지우면 두 프로그램이 같은 계좌에서 산다."""
        self.stop.write_text("button\n", encoding="utf-8")
        code, out = self.press("resume", CRASH="active")
        self.assertEqual((code, self.text()), (1, "button\n"))
        self.assertIn("PAUSE_FAIL 급락 프로그램(crash-pilot)이 켜져 있다", out)

    def test_a_stopped_pilot_is_told_and_not_started(self):
        for what, said, left in (("pause", "PAUSE_OK 새로 사지 않는다", "button\n"), ("resume", "PAUSE_OK 다시 산다", None)):
            code, out = self.press(what, LIVE="inactive")
            self.assertEqual((code, self.text()), (0, left))
            self.assertTrue(out.startswith(said) and out.endswith("실매매는 꺼져 있다(inactive). 켜지 않았다"), out)

    def test_a_strange_order_changes_nothing(self):
        for what in ("", "stop", "매수 쉬기"):
            self.assertEqual((self.press(what), self.text()), ((2, "PAUSE_FAIL 모르는 값이다 (바꾼 것 없음)"), None))
        (self.dir / "score.json").rename(self.dir.parent / "gone")
        text = SCRIPT.replace("/home/ubuntu/ob_pilot_state", str(self.dir))
        r = subprocess.run(["bash", "-c", text], env=dict(os.environ, WHAT="pause", PATH="%s:%s" % (self.bin, os.environ["PATH"])), capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout, list(self.dir.iterdir())), (1, "PAUSE_FAIL 실매매 폴더를 찾지 못했다 (바꾼 것 없음)\n", []))


if __name__ == "__main__":
    unittest.main()
