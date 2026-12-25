# -*- coding: utf-8 -*-
"""한 번 금액 버튼(pilot-size.yml): 사람이 누를 때만 돌고, 설정의 order_krw 하나만 바꾼다. 서버에서 돌 글을 그대로 꺼내 가짜 폴더에서 돌려 본다."""
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scalp" / "pilot"), str(ROOT / "tests")]
import ob_pilot as ob  # noqa: E402
from test_deploy_manual import code_lines, triggers  # noqa: E402

SRC = (ROOT / ".github" / "workflows" / "pilot-size.yml").read_text(encoding="utf-8")
SCRIPT = textwrap.dedent(SRC.split("          script: |\n", 1)[1])
MARKET = {"bid_chg_q": [0, 1], "ask_chg_q": [0, 1], "share5_q": [0, 1], "score_cuts": [-0.3, 0.3], "busy_cut": 1.0}


def config(**pilot):
    return {"version": "v", "depth_unit": "size", "window_sec": 1800, "markets": {"KRW-DOS": MARKET}, "pilot": pilot}


class Button(unittest.TestCase):
    def test_only_a_person_can_start_it_and_only_from_main(self):
        self.assertEqual(triggers(SRC), ["workflow_dispatch"])
        for word in ("push:", "pull_request", "schedule:", "workflow_run", "repository_dispatch", "workflow_call"):
            self.assertFalse(any(word in ln for ln in code_lines(SRC)), word)
        self.assertIn("if: github.ref != 'refs/heads/main'", SRC)

    def test_the_choice_is_a_variable_and_every_choice_is_within_the_limits(self):
        self.assertNotIn("${{", SCRIPT)
        sizes = [int(x) for x in re.findall(r'^          - "(\d+)"$', SRC, re.M)]
        self.assertEqual(sizes, [6000, 10000])
        for size in sizes:
            self.assertEqual(ob.check_config(config(order_krw=size))["order_krw"], size)

    def test_it_prints_no_log_and_reads_no_key(self):
        for word in ("journalctl", ".env", "ledger", "state_live", "systemctl start", "systemctl enable", "bot.py"):
            self.assertNotIn(word, SCRIPT)


class OnTheServer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / "bin").mkdir()
        self.tool("sudo", 'exec "$@"')
        self.tool("sleep", "")
        self.server("active", "active")
        self.put("score_all10.json", config(blind_ok=True))
        self.put("score.json", config(blind_ok=True, max_entries_per_day=60, daily_loss_cap_krw=5000))

    def tool(self, name, body):
        path = self.dir / "bin" / name
        path.write_text("#!/bin/bash\n%s\n" % body, encoding="utf-8")
        path.chmod(0o755)

    def server(self, before, after):
        self.tool("systemctl", 'cd %s\nif [ "$1" = is-active ]; then [ -f restarted ] && echo %s || echo %s; else echo "$@" >> restarted; fi' % (self.dir, after, before))

    def put(self, name, obj):
        (self.dir / name).write_text(obj if isinstance(obj, str) else json.dumps(obj), encoding="utf-8")

    def pilot(self, name):
        return json.loads((self.dir / name).read_text(encoding="utf-8"))["pilot"]

    def restarts(self):
        path = self.dir / "restarted"
        return path.read_text().splitlines() if path.exists() else []

    def press(self, size="6000"):
        text = SCRIPT.replace("/home/ubuntu/ob_pilot_state", str(self.dir)).replace("/home/ubuntu/ob_pilot/scalp/pilot", str(ROOT / "scalp" / "pilot"))
        self.assertNotIn("/home/ubuntu", text)
        env = dict(os.environ, SIZE=size, PATH="%s:%s" % (self.dir / "bin", os.environ["PATH"]))
        r = subprocess.run(["bash", "-c", text], env=env, capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout.strip()

    def test_it_changes_only_the_size_in_both_files_and_restarts_once(self):
        code, out = self.press()
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("SIZE_OK 한 번 6000원"), out)
        self.assertEqual(self.pilot("score.json"), {"blind_ok": True, "max_entries_per_day": 60, "daily_loss_cap_krw": 5000, "order_krw": 6000})
        self.assertEqual(self.pilot("score_all10.json"), {"blind_ok": True, "order_krw": 6000})
        self.assertEqual(self.restarts(), ["restart ob-pilot-live"])
        code, out = self.press()                                              # 한 번 더 눌러도 다시 켜지 않는다(30분을 또 잃지 않게)
        self.assertEqual((code, len(self.restarts())), (0, 1))
        self.assertIn("이미 6000원", out)
        self.assertEqual(self.press("10000")[0], 0)                           # 되돌리기
        self.assertEqual((self.pilot("score.json")["order_krw"], self.pilot("score_all10.json")["order_krw"], len(self.restarts())), (10000, 10000, 2))

    def test_other_amounts_and_broken_settings_change_nothing(self):
        before = (self.dir / "score_all10.json").read_text()
        self.assertEqual(self.press("50000")[0], 2)
        for bad in ('{"pilot": {"x": 1}}', "{"):
            self.put("score.json", bad)
            code, out = self.press()
            self.assertEqual(code, 1)
            self.assertIn("SIZE_FAIL", out)
            self.assertEqual((self.dir / "score.json").read_text(), bad)
        self.assertEqual((self.dir / "score_all10.json").read_text(), before)   # 한 파일이 틀리면 다른 파일도 그대로
        self.assertEqual(self.restarts(), [])

    def test_a_stopped_pilot_is_not_started(self):
        self.server("inactive", "inactive")
        for _ in range(2):                                                    # 두 번째는 '이미 그 금액' 이어도 꺼져 있다고 알린다
            code, out = self.press()
            self.assertEqual((code, self.restarts(), self.pilot("score.json")["order_krw"]), (0, [], 6000))
            self.assertIn("꺼져 있다(inactive). 켜지 않았다", out)

    def test_it_says_so_when_the_pilot_does_not_come_back(self):
        self.server("active", "failed")
        code, out = self.press()
        self.assertEqual(code, 1)
        self.assertIn("SIZE_FAIL", out)

    def test_it_works_without_the_backup_settings(self):
        (self.dir / "score_all10.json").unlink()
        self.assertEqual(self.press()[0], 0)
        self.assertFalse((self.dir / "score_all10.json").exists())


if __name__ == "__main__":
    unittest.main()
