# -*- coding: utf-8 -*-
"""start_live.sh 검사 — 가짜 curl · sudo · systemctl 로 끝까지: 살 종목만 남는가, 들고 있으면 안 바꾸는가, 실패하면 STOP 이 남는가,
기록용(ob-watch)과 탐지기(ob-probe)가 실매매에 영향을 주지 않는가."""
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


class StartLive(unittest.TestCase):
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
        self.fake("systemctl", 'case "$2" in drop-pilot) echo "${DROP:-inactive}";; ob-watch) echo "${WATCH:-active}";; ob-probe) echo "${PROBE:-active}";; *) echo "${ACTIVE:-active}";; esac')
        (self.home / "ob_watch_state").mkdir()
        (self.home / "ob_watch_state" / "markets.env").write_text("WATCH_MARKETS=KRW-BTC\n", encoding="utf-8")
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

    def go(self, sha="a" * 40, only="KRW-DOS", count="", **env):
        with open(ROOT / "scalp" / "pilot" / "start_live.sh", "rb") as f:                       # 실제로 쓰는 꼴 그대로: curl … | bash -s <번호>
            r = subprocess.run([shutil.which("bash"), "-s", sha] + ([only or "all", count] if count else [only] if only else []), stdin=f, capture_output=True, text=True, timeout=60,
                               env={"PATH": "%s:/usr/bin:/bin" % self.bin, "PILOT_HOME": str(self.home), "PILOT_WAIT": "0", "WATCH_MIN_MB": "1", "LANG": "C.UTF-8", **env})
        return r.stdout + r.stderr, self.calls.read_text(encoding="utf-8") if self.calls.exists() else ""

    def stopped(self):
        return (self.state / "STOP").exists()

    def test_only_dos_is_left_and_everything_else_is_kept(self):
        out, calls = self.go()
        self.assertTrue(out.endswith("PROBE_OK (실매매 탐지)\nWATCH_OK (기록만 하는 60종목)\nLIVE_OK (KRW-DOS · 하루 60번)\n"), out)
        cfg = self.read("score.json")
        self.assertEqual((cfg["markets"], cfg["pilot"], cfg["version"]), ({"KRW-DOS": MC}, {"blind_ok": True, "max_entries_per_day": 60}, "server-20261222+DOS"))
        ob.check_config(cfg)
        self.assertEqual(self.read("score_all10.json"), CFG)
        self.assertEqual(json.loads(Path(self.td.name, "checked.json").read_text(encoding="utf-8")), cfg)      # 점검한 설정 = 놓은 설정
        self.assertEqual(Path(self.td.name, "checked.ls").read_text(encoding="utf-8").split(), ["state_live.json"])
        self.assertFalse(self.stopped())
        for f in ("ob_live.py", "ob_probe.py"):
            self.assertEqual((self.pilot / f).read_bytes(), (ROOT / "scalp" / "pilot" / f).read_bytes())
        order = [calls.index(x) for x in ("stop ob-pilot ob-pilot-live", "enable ob-pilot-live", "restart ob-pilot-live")]
        self.assertEqual(order, sorted(order))
        self.go()                                                                               # 두 번 쳐도 같다
        self.assertEqual((self.read("score.json"), self.read("score_all10.json")), (cfg, CFG))

    def test_all_coins_by_default_even_after_a_dos_only_start(self):
        self.go()
        out, _ = self.go(only="")
        self.assertTrue(out.endswith("LIVE_OK (점수 설정의 전 종목 · 하루 60번)\n"), out)
        self.assertEqual(self.read("score.json"), {**CFG, "pilot": {"blind_ok": True, "max_entries_per_day": 60}})
        self.assertFalse(self.stopped())

    def test_only_the_daily_count_changes_and_it_can_be_set(self):
        out, _ = self.go(only="", count="20")
        self.assertTrue(out.endswith("LIVE_OK (점수 설정의 전 종목 · 하루 20번)\n"), out)
        p, old = ob.check_config(self.read("score.json")), ob.check_config(CFG)
        self.assertEqual({k: (old[k], p[k]) for k in p if p[k] != old[k]}, {"max_entries_per_day": (10, 20)})
        self.go(only="")
        p = ob.check_config(self.read("score.json"))
        self.assertEqual({k: (old[k], p[k]) for k in p if p[k] != old[k]}, {"max_entries_per_day": (10, 60)})
        for bad in ("0", "-5", "abc", "100"):
            (self.state / "STOP").unlink(missing_ok=True)
            self.assertIn("START_FAIL", self.go(count=bad)[0])
            self.assertTrue(self.stopped())                                                     # "새로 사지 않는다" 는 글이 참이어야 한다

    def test_the_recorder_failing_does_not_touch_live_trading(self):
        for env, want in (({"WATCH": "failed"}, "WATCH_FAIL"), ({"WATCH_MIN_MB": "999999999"}, "WATCH_FAIL"), ({"PROBE": "failed"}, "PROBE_FAIL")):
            out, _ = self.go(only="", **env)
            self.assertIn(want, out)
            self.assertTrue(out.endswith("LIVE_OK (점수 설정의 전 종목 · 하루 60번)\n"), out)
            self.assertFalse(self.stopped())

    def test_the_recorder_never_orders_and_has_its_own_folder(self):
        lines = (ROOT / "scalp" / "pilot" / "ob-watch.service").read_text(encoding="utf-8").splitlines()
        for want in ("Environment=OB_PILOT_MODE=SHADOW", "Environment=OB_PILOT_STATE_DIR=/home/ubuntu/ob_watch_state", "User=ubuntu"):
            self.assertIn(want, lines)
        self.assertFalse([x for x in lines if "LIVE" in x or "ob_pilot_state" in x])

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
