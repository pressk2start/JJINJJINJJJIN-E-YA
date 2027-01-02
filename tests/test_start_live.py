# -*- coding: utf-8 -*-
"""start_live.sh 검사 — 가짜 curl · sudo · systemctl 로 끝까지: 종목마다의 평소를 내고 켜는가, 들고 있는 것을 이어받는가, 실패하면 STOP 이 남고
옛 판으로 되돌아가는가, 탐지기(ob-probe) · 날마다 평소 내기(ob-baseline) · 기록 보내기(ob-pack)가 실매매에 영향을 주지 않는가."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scalp" / "pilot"))
import ob_paths as op  # noqa: E402
import ob_pilot as ob  # noqa: E402

MC = {"bid_chg_q": [-1, 0, 1], "ask_chg_q": [-1, 0, 1], "share5_q": [0, 0.5, 1], "score_cuts": [0.1, 0.8], "busy_cut": 5.0}
CFG = {"version": "server-20261222", "markets": {m: MC for m in ob.MARKETS}, "pilot": {"blind_ok": True}}
NOW_ON = {"blind_ok": True, "max_entries_per_day": 200, "max_open": 3, "fade_sec": 600, "surge_pct": 3, "stop": 0.01, "loss_cap_krw": 0, "daily_loss_cap_krw": 0}   # 다시 켜면: 하루 200번 · 동시 3종목 · 꺾이면 팔기 · 급등한 뒤 거르기 · 손절 −1% · 손실 한도 없음
FILES = ("scalp/pilot/ob_live.py", "scalp/pilot/ob_pilot.py", "scalp/pilot/ob_paths.py", "scalp/pilot/ob_ready.py", "scalp/pilot/ob_cause.py", "scalp/pilot/ob_tide.py", "scalp/pilot/ob_front.py", "scalp/pilot/ob_probe.py", "scalp/pilot/ob_pack.py", "scalp/pilot/crash_live.py", "trend/h3_executor.py")
MADE = {"version": "auto-20261228", "made": "2026-12-28", "fit": {"value24": 1e9, "range": 3.0, "spread30": 0.25}, "markets": {"KRW-NEW": MC}, "pilot": NOW_ON}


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
        self.calls.write_text("", encoding="utf-8")
        self.fake("curl", '[ -n "${NO_NET:-}" ] && exit 22; f="${@: -3:1}"; cp "%s/${f#*/%s/}" "${@: -1}"' % (ROOT, "a" * 40))
        self.units = Path(self.td.name) / "units"
        self.units.mkdir()
        (self.units / "ob-pilot-live.service").write_text("old\n", encoding="utf-8")
        self.fake("sudo", 'echo "$@" >> "%s"; [ "$1" != install ] || cp "${@: -2:1}" "${@: -1}"; case "$*" in *"ob-pack") [ -z "${PACK:-}" ];; esac' % self.calls)
        # ACTIVE = ob-pilot-live 의 상태를 다시 켤 때마다 하나씩(마지막 것은 계속): "active activating active" = 돌고 있었다 → 새 판이 안 켜졌다 → 되돌리니 켜졌다
        self.fake("systemctl", 'case "$2" in drop-pilot) echo "${DROP:-inactive}";; crash-pilot) echo "${CRASH:-inactive}";; ob-probe) echo "${PROBE:-active}";; ob-baseline.timer) echo "${TIMER:-active}";; '
                               '*) n=$(grep -c "restart ob-pilot-live" "%s"); set -- ${ACTIVE:-active}; shift $((n < $# ? n : $# - 1)); echo "$1";; esac' % self.calls)
        self.fake("python3", 'case "$*" in *"ob_ready.py check") cp "$OB_PILOT_CONFIG" "%s/checked.json"; ls "$OB_PILOT_STATE_DIR" > "%s/checked.ls"; echo "${CHECK:-READY_OK}";; '
                             '*"ob_ready.py baseline") cp "$OB_PILOT_CONFIG" "%s/asked.json"; echo "$OB_PILOT_STATE_DIR $OB_WATCH_STATE_DIR" > "%s/asked.dirs"; '
                             '[ -z "${BASE:-}" ] || { echo BASELINE_FAIL; exit 2; }; cp "%s/made.json" "$OB_PILOT_CONFIG"; echo BASELINE_OK;; '
                             '*--status) echo status;; *) exec "%s" "$@";; esac' % ((self.td.name,) * 5 + (sys.executable,)))
        Path(self.td.name, "made.json").write_text(json.dumps(MADE), encoding="utf-8")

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
                               env={"PATH": "%s:/usr/bin:/bin" % self.bin, "PILOT_HOME": str(self.home), "PILOT_UNITS": str(self.units), "PILOT_WAIT": "0", "LANG": "C.UTF-8", **env})
        return r.stdout + r.stderr, self.calls.read_text(encoding="utf-8")

    def stopped(self):
        return (self.state / "STOP").exists()

    def test_only_dos_is_left_and_everything_else_is_kept(self):
        out, calls = self.go()
        self.assertTrue(out.endswith("PROBE_OK (실매매 탐지)\nTIMER_OK (날마다 평소 값 새로 내기)\nPACK_OK (신호들의 기록을 모으기 시작했다. 다 되면 텔레그램으로 간다)\nLIVE_OK (KRW-DOS · 동시 3종목 · 하루 200번 · 손절 −1% · 손실 한도 없음)\n"), out)
        cfg = self.read("score.json")
        self.assertEqual(cfg, {"markets": {"KRW-DOS": MC}, "pilot": NOW_ON, "version": "server-20261222+DOS"})
        self.assertFalse(Path(self.td.name, "asked.json").exists())                             # 정해 준 종목만 산다: 평소를 새로 내지 않고, 날마다 내기도 끈다
        self.assertIn("disable --now ob-baseline.timer", calls)
        self.assertNotIn("enable ob-baseline.timer", calls)
        ob.check_config(cfg)
        self.assertEqual(self.read("score_all10.json"), CFG)
        self.assertEqual(json.loads(Path(self.td.name, "checked.json").read_text(encoding="utf-8")), cfg)      # 점검한 설정 = 놓은 설정
        self.assertEqual(Path(self.td.name, "checked.ls").read_text(encoding="utf-8").split(), ["state_live.json"])
        self.assertFalse(self.stopped())
        for f in FILES:
            self.assertEqual((self.home / "ob_pilot" / f).read_bytes(), (ROOT / f).read_bytes(), f)          # 주문 코드(h3_executor)까지 한 커밋의 것
            for name in re.findall(r"^import (ob_\w+)", (ROOT / f).read_text(encoding="utf-8"), re.M):
                self.assertIn("scalp/pilot/%s.py" % name, FILES, f)                             # 부르는 파일이 빠지면 서버에서만 못 켠다
        order = [calls.index(x) for x in ("stop ob-pilot\n", "enable ob-pilot-live", "restart ob-pilot-live", "disable --now ob-watch\n")]
        self.assertEqual(order, sorted(order))                                                  # 60종목을 따로 적던 것은 새 판이 켜진 뒤에 끈다
        self.assertNotIn("crash-pilot", calls)                                                  # 급락 시범은 켜지 않는다
        self.go()                                                                               # 두 번 쳐도 같다
        self.assertEqual((self.read("score.json"), self.read("score_all10.json")), (cfg, CFG))

    def test_the_usual_levels_are_made_before_the_start_and_every_day_after(self):
        self.go()                                                                               # DOS 만 켰다가
        out, calls = self.go(only="")
        self.assertTrue(out.endswith("TIMER_OK (날마다 평소 값 새로 내기)\nPACK_OK (신호들의 기록을 모으기 시작했다. 다 되면 텔레그램으로 간다)\nLIVE_OK (직전 거래로 그때그때 · 동시 3종목 · 하루 200번 · 손절 −1% · 손실 한도 없음)\n"), out)
        self.assertEqual((self.read("score.json"), self.read("score_all10.json"), self.stopped()), (MADE, CFG, False))
        self.assertEqual(json.loads(Path(self.td.name, "checked.json").read_text(encoding="utf-8")), MADE)     # 낸 뒤에 점검한다
        self.assertEqual(json.loads(Path(self.td.name, "asked.json").read_text(encoding="utf-8")), {**CFG, "made": "", "pilot": NOW_ON})
        self.assertEqual(Path(self.td.name, "asked.dirs").read_text(encoding="utf-8").split(), [str(self.state), str(self.home / "ob_watch_state")])
        self.assertIn("enable ob-baseline.timer\nsystemctl restart ob-baseline.timer", calls)
        for f in ("ob-baseline.service", "ob-baseline.timer", "ob-probe.service", "ob-pack.service", "ob-pilot-live.service"):
            self.assertEqual((self.units / f).read_bytes(), (ROOT / "scalp" / "pilot" / f).read_bytes(), f)

    def test_when_the_levels_cannot_be_made_the_ones_in_use_stay(self):
        out, _ = self.go(only="", BASE="fail")
        self.assertIn("그래서 쓰던 값으로 켠다", out)
        self.assertTrue(out.endswith("LIVE_OK (직전 거래로 그때그때 · 동시 3종목 · 하루 200번 · 손절 −1% · 손실 한도 없음)\n"), out)
        self.assertEqual(self.read("score.json"), {**CFG, "made": "", "pilot": NOW_ON})        # 아직 낸 적이 없으면 원래 10종목
        self.go(only="")
        self.go(only="", BASE="fail")
        self.assertEqual(self.read("score.json"), {**MADE, "made": ""})                         # 낸 적이 있으면 그것(직전 조건까지). 오늘 것이 아니라고 적힌다
        self.go()
        self.go(only="", BASE="fail")
        self.assertEqual(self.read("score.json"), {**CFG, "made": "", "pilot": NOW_ON})        # 정해 준 종목으로 켰던 것은 이어받지 않는다

    def test_the_fade_setting_written_by_hand_is_respected(self):
        self.put("score.json", {**CFG, "pilot": {"blind_ok": True, "fade_sec": 0}})
        self.go()
        self.assertEqual(self.read("score.json")["pilot"], {**NOW_ON, "fade_sec": 0})
        self.put("score_all10.json", {**CFG, "pilot": {"blind_ok": True, "surge_pct": 0}})   # 거르기도 같다: 손으로 꺼 두었으면 꺼진 채로
        self.go()
        self.assertEqual(self.read("score.json")["pilot"], {**NOW_ON, "surge_pct": 0})

    def test_only_the_daily_count_and_the_fade_exit_change_and_the_count_can_be_set(self):
        out, _ = self.go(only="", count="20", BASE="fail")
        self.assertTrue(out.endswith("LIVE_OK (직전 거래로 그때그때 · 동시 3종목 · 하루 20번 · 손절 −1% · 손실 한도 없음)\n"), out)
        p, old = ob.check_config(self.read("score.json")), ob.check_config(CFG)
        want = {"max_open": (1, 3), "fade_sec": (0, 600), "surge_pct": (0, 3), "loss_cap_krw": (5000, 0), "daily_loss_cap_krw": (1000, 0)}
        self.assertEqual({k: (old[k], p[k]) for k in p if p[k] != old[k]}, {**want, "max_entries_per_day": (10, 20)})
        self.go(only="", BASE="fail")
        p = ob.check_config(self.read("score.json"))
        self.assertEqual({k: (old[k], p[k]) for k in p if p[k] != old[k]}, {**want, "max_entries_per_day": (10, 200)})
        for bad in ("0", "-5", "abc", "201", "1000"):
            (self.state / "STOP").unlink(missing_ok=True)
            self.assertIn("START_FAIL", self.go(count=bad)[0])
            self.assertTrue(self.stopped())                                                     # "새로 사지 않는다" 는 글이 참이어야 한다

    def test_the_loss_caps_written_in_the_file_are_removed(self):
        """사용자 12/27 "한도 걍 없애자": 설정에 손실 한도가 적혀 있어도 0(없음)으로 켠다. 원본(score_all10.json)과 금액은 그대로다."""
        old = {**CFG, "pilot": {"blind_ok": True, "order_krw": 6000, "loss_cap_krw": 5000, "daily_loss_cap_krw": 1000}}
        self.put("score.json", old)
        self.go()
        self.assertEqual((self.read("score.json")["pilot"], self.read("score_all10.json")), ({**NOW_ON, "order_krw": 6000}, old))

    def test_the_stop_is_one_percent_for_what_is_bought_from_now_on(self):
        """사용자 12/28 "손절 1퍼센트로 변경": 설정 파일에 −2% 가 적혀 있어도 −1% 로 켜고, 나머지(목표 · 시간 · 금액)와 원본은 그대로다. 들고 있는 것은 살 때의 −2% 를 그대로 쓴다.
        기록기가 '(지금)' 이라 적는 법이 그렇게 켠 것과 같다 — 다르면 견주는 글이 거짓말이 된다."""
        old = {**CFG, "pilot": {"blind_ok": True, "order_krw": 6000, "target": 0.02, "stop": 0.02, "hold_sec": 14400}}
        held = {"pos": {"KRW-O": {"qty": 1.0, "x": op.BASE}}, "orders": {}}
        self.put("score.json", old)
        self.put("state_live.json", held)
        for _ in range(2):                                                                      # 두 번째는 원본(score_all10.json)에서 다시 만든다
            out, _calls = self.go(only="")
            self.assertIn("들고 있는 것: O (새 판이 이어서 판다)", out)
            asked = json.loads(Path(self.td.name, "asked.json").read_text(encoding="utf-8"))["pilot"]
            self.assertEqual(asked, {**NOW_ON, "order_krw": 6000, "target": 0.02, "hold_sec": 14400})
            self.assertEqual((self.read("state_live.json"), self.read("score_all10.json")), (held, old))
        p = ob.check_config({"pilot": asked})
        self.assertEqual([{k: p[k] for k in op.BASE}], [dict(op.BASE, **more) for name, more in op.RULES.values() if "(지금)" in name])
        self.assertEqual({k: v for k, v in p.items() if v != {**ob.check_config(old), **{k: NOW_ON[k] for k in NOW_ON if k != "stop"}}[k]}, {"stop": 0.01})      # 이번에 달라진 것은 손절 하나다

    def test_the_other_programs_failing_does_not_touch_live_trading(self):
        for env, want in (({"PROBE": "failed"}, "PROBE_FAIL"), ({"TIMER": "failed"}, "TIMER_FAIL"), ({"PACK": "failed"}, "PACK_FAIL")):
            out, _ = self.go(only="", **env)
            self.assertIn(want, out)
            self.assertTrue(out.endswith("LIVE_OK (직전 거래로 그때그때 · 동시 3종목 · 하루 200번 · 손절 −1% · 손실 한도 없음)\n"), out)
            self.assertFalse(self.stopped())

    def test_the_records_are_sent_once_after_trading_is_back_and_without_waiting(self):
        """기록 보내기(ob-pack)는 실매매가 켜진 뒤에 한 번 시작하고 끝나기를 기다리지 않는다. 켜질 때 저절로 돌게 하지도 않고, 실매매가 켜지지 않았으면 시작하지 않는다."""
        out, calls = self.go(only="")
        self.assertEqual((calls.count("ob-pack\n"), calls.count("restart --no-block ob-pack\n"), "enable ob-pack" in calls), (1, 1, False))
        self.assertLess(calls.index("restart ob-pilot-live"), calls.index("ob-pack"))
        self.assertTrue((self.home / "ob_pack_state").is_dir())                                 # 서비스가 쓰는 곳. 먼저 만들어 두어야 ubuntu 의 것이 된다
        self.calls.write_text("", encoding="utf-8")
        out, calls = self.go(only="", ACTIVE="active activating active")
        self.assertIn("START_FAIL", out)
        self.assertNotIn("ob-pack", calls)

    def test_what_is_held_is_handed_over(self):
        """들고 있어도 바꾼다(4시간씩 들고 있으면 빌 때를 기다릴 수 없다): 상태 파일은 그대로 두고, 켜지면 이어서 판다."""
        for st, want in (({"pos": {"KRW-O": {}}, "orders": {}}, "들고 있는 것: O (새 판이 이어서 판다)"), ({"pos": {}, "orders": {"a": {"status": "unknown"}}}, "들고 있는 것: 없음")):
            self.put("state_live.json", st)
            out, _ = self.go(only="")
            self.assertIn(want, out)
            self.assertTrue(out.endswith("LIVE_OK (직전 거래로 그때그때 · 동시 3종목 · 하루 200번 · 손절 −1% · 손실 한도 없음)\n"), out)
            self.assertEqual((self.read("state_live.json"), self.stopped()), (st, False))

    def test_a_stop_made_by_hand_stays_and_the_ones_made_here_go(self):
        """제3세션 12/28: 사람이 사지 않게 해 둔 STOP 을 배포가 지웠다. 그것은 남기고, 배포가 만든 것(앞의 배포가 실패하며 남긴 것까지)만 지운다."""
        stop, said = self.state / "STOP", "매수를 쉬게 해 두어 새로 사지 않는다(STOP). 다시 사려면 버튼 '실매매 매수 쉬기 · 다시 사기' 에서 '다시 사기' 를 고른다"
        for text in ("", "점심까지 멈춤\n", "button\n"):                                         # touch 로 만든 빈 것도, 버튼(pilot-pause.yml)이 만든 것도 사람이 만든 것이다
            self.calls.write_text("", encoding="utf-8")
            stop.write_text(text, encoding="utf-8")
            out, calls = self.go(only="")
            self.assertTrue(out.endswith("LIVE_OK (직전 거래로 그때그때 · 동시 3종목 · 하루 200번 · 손절 −1%% · 손실 한도 없음 · %s)\n" % said), out)
            self.assertEqual((stop.read_text(encoding="utf-8"), "restart ob-pilot-live" in calls), (text, True))
            self.calls.write_text("", encoding="utf-8")
            out, _ = self.go(only="", ACTIVE="active activating active")                        # 새 판이 켜지지 않아 되돌려도 그대로 남는다
            self.assertIn("START_FAIL", out)
            self.assertEqual(stop.read_text(encoding="utf-8"), text)
        stop.unlink()
        self.assertIn("START_FAIL", self.go(only="", CHECK="READY_FAIL")[0])
        self.assertEqual(stop.read_text(encoding="utf-8"), "deploy\n")
        out, _ = self.go(only="")
        self.assertTrue(out.endswith("손실 한도 없음)\n"), out)
        self.assertFalse(self.stopped())

    def test_nothing_changes_when_a_step_fails(self):
        for env in ({"CHECK": "READY_FAIL"}, {"NO_NET": "1"}, {"DROP": "active"}, {"CRASH": "active"}):
            out, calls = self.go(**env)
            self.assertIn("START_FAIL", out)
            self.assertEqual((calls, self.read("score.json"), self.stopped()), ("", CFG, True))
            self.assertEqual((self.pilot / "ob_live.py").read_text(encoding="utf-8"), "old\n")
        self.assertIn("START_FAIL", self.go(sha="main")[0])

    def test_the_old_version_comes_back_when_the_new_one_does_not_stay_up(self):
        """들고 있는 것을 팔 프로그램이 없는 채로 두지 않는다. STOP 은 남아 새로 사지 않는다."""
        for was, restarts, want in (("active", 2, "다시 켰다: active"), ("inactive", 1, "START_FAIL")):
            self.calls.write_text("", encoding="utf-8")
            (self.state / "STOP").unlink(missing_ok=True)
            out, calls = self.go(ACTIVE=was + " activating active")
            self.assertIn("START_FAIL", out)
            self.assertIn(want, out)
            self.assertEqual((calls.count("restart ob-pilot-live"), self.stopped(), self.read("score.json")), (restarts, True, CFG))
            for f in (self.pilot / "ob_live.py", self.units / "ob-pilot-live.service"):
                self.assertEqual(f.read_text(encoding="utf-8"), "old\n")


if __name__ == "__main__":
    unittest.main()
