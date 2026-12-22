# -*- coding: utf-8 -*-
"""start_dos.sh 검사 — 가짜 curl · sudo · systemctl 로 끝까지: DOS 만 남는가, 들고 있으면 안 바꾸는가, 실패하면 STOP 이 남는가."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scalp" / "pilot"))
import ob_pilot as ob  # noqa: E402

MC = {"bid_chg_q": [-1, 0, 1], "ask_chg_q": [-1, 0, 1], "share5_q": [0, 0.5, 1], "score_cuts": [0.1, 0.8], "busy_cut": 5.0}
CFG = {"version": "server-20261222", "markets": {m: MC for m in ob.MARKETS}, "pilot": {"blind_ok": True}}


class StartDos(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.home, self.bin = Path(self.td.name) / "home", Path(self.td.name) / "bin"
        self.state, self.pilot = self.home / "ob_pilot_state", self.home / "ob_pilot" / "scalp" / "pilot"
        for d in (self.state, self.pilot, self.home / "ob_pilot" / "trend", self.bin):
            d.mkdir(parents=True)
        (self.pilot / "ob_live.py").write_text("old\n", encoding="utf-8")
        self.put("score.json", CFG)
        self.put("state_live.json", {"pos": {}, "orders": {"a": {"status": "done"}}})
        self.calls = Path(self.td.name) / "calls"
        self.fake("curl", '[ -n "${NO_NET:-}" ] && exit 22; f="${@: -3:1}"; cp "%s/scalp/pilot/${f##*/}" "${@: -1}"' % ROOT)
        self.fake("sudo", 'echo "$@" >> "%s"' % self.calls)
        self.fake("systemctl", 'case "$2" in drop-pilot) echo "${DROP:-inactive}";; *) echo "${ACTIVE:-active}";; esac')
        self.fake("python3", 'case "$*" in *"ob_ready.py check") cp "$OB_PILOT_CONFIG" "%s/checked.json"; ls "$OB_PILOT_STATE_DIR" > "%s/checked.ls"; echo "${CHECK:-READY_OK}";; '
                             '*--status) echo status;; *) exec "%s" "$@";; esac' % (self.td.name, self.td.name, sys.executable))

    def tearDown(self):
        self.td.cleanup()

    def put(self, name, obj):
        (self.state / name).write_text(json.dumps(obj), encoding="utf-8")

    def read(self, name):
        return json.loads((self.state / name).read_text(encoding="utf-8"))

    def fake(self, name, body):
        p = self.bin / name
        p.write_text("#!/bin/bash\n%s\n" % body, encoding="utf-8")
        p.chmod(0o755)

    def go(self, sha="a" * 40, **env):
        with open(ROOT / "scalp" / "pilot" / "start_dos.sh", "rb") as f:                       # 실제로 쓰는 꼴 그대로: curl … | bash -s <번호>
            r = subprocess.run([shutil.which("bash"), "-s", sha], stdin=f, capture_output=True, text=True, timeout=60,
                               env={"PATH": "%s:/usr/bin:/bin" % self.bin, "PILOT_HOME": str(self.home), "PILOT_WAIT": "0", "LANG": "C.UTF-8", **env})
        return r.stdout + r.stderr, self.calls.read_text(encoding="utf-8") if self.calls.exists() else ""

    def stopped(self):
        return (self.state / "STOP").exists()

    def test_only_dos_is_left_and_everything_else_is_kept(self):
        out, calls = self.go()
        self.assertTrue(out.endswith("LIVE_OK (DOS 만)\n"), out)
        cfg = self.read("score.json")
        self.assertEqual((cfg["markets"], cfg["pilot"], cfg["version"]), ({"KRW-DOS": MC}, {"blind_ok": True}, "server-20261222+DOS"))
        ob.check_config(cfg)
        self.assertEqual(self.read("score_all10.json"), CFG)
        self.assertEqual(json.loads(Path(self.td.name, "checked.json").read_text(encoding="utf-8")), cfg)      # 점검한 설정 = 놓은 설정
        self.assertEqual(Path(self.td.name, "checked.ls").read_text(encoding="utf-8").split(), ["state_live.json"])
        self.assertFalse(self.stopped())
        self.assertEqual((self.pilot / "ob_live.py").read_bytes(), (ROOT / "scalp" / "pilot" / "ob_live.py").read_bytes())
        order = [calls.index(x) for x in ("stop ob-pilot ob-pilot-live", "enable ob-pilot-live", "restart ob-pilot-live")]
        self.assertEqual(order, sorted(order))
        self.go()                                                                               # 두 번 쳐도 같다
        self.assertEqual((self.read("score.json"), self.read("score_all10.json")), (cfg, CFG))

    def test_waits_while_something_is_held_or_unknown(self):
        for st in ({"pos": {"KRW-O": {}}, "orders": {}}, {"pos": {}, "orders": {"a": {"status": "unknown"}}}):
            self.put("state_live.json", st)
            out, calls = self.go()
            self.assertIn("WAIT", out)
            self.assertEqual((calls, self.read("score.json"), self.stopped()), ("", CFG, True))

    def test_nothing_changes_when_a_step_fails(self):
        for env in ({"CHECK": "READY_FAIL"}, {"NO_NET": "1"}, {"DROP": "active"}):
            out, calls = self.go(**env)
            self.assertIn("START_FAIL", out)
            self.assertEqual((calls, self.read("score.json"), self.stopped()), ("", CFG, True))
            self.assertEqual((self.pilot / "ob_live.py").read_text(encoding="utf-8"), "old\n")
        self.assertIn("START_FAIL", self.go(sha="main")[0])

    def test_stop_comes_back_when_the_service_does_not_stay_up(self):
        out, _ = self.go(ACTIVE="activating")
        self.assertIn("START_FAIL", out)
        self.assertTrue(self.stopped())


if __name__ == "__main__":
    unittest.main()
