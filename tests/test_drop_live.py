# -*- coding: utf-8 -*-
"""drop_live 검사 — 신호가 등록부의 규칙 · 채점 코드(discover.py)와 같은가, 한 시간 뒤에 파는가, 늦은 신호로 사지 않는가. 실제 거래소에 닿지 않는다."""
import contextlib
import importlib.util
import io
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scalp" / "pilot"), str(ROOT / "tests")]
import drop_live as dl  # noqa: E402
import ob_live as ol  # noqa: E402
from test_ob_live import FakeEx  # noqa: E402

SPEC = importlib.util.spec_from_file_location("disc_for_drop", ROOT / "scalp" / "research" / "discover.py")
D = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(D)
with open(ROOT / "scalp" / "research" / "forward" / "registry.json", encoding="utf-8") as f:
    REG = next(c for c in json.load(f) if c["id"] == dl.RULE_ID)
Q0 = D.day_q("2026-12-01")


def walk(seed, gaps, n=1500):
    """크게 흔들리는 가짜 15분봉 {종목: {봉: (종가, 거래대금)}}. 가끔 함께 급락하고, gaps 면 가끔 봉이 빠진다."""
    rnd, px, out = random.Random(seed), {m: 1000.0 for m in REG["universe"]}, {m: {} for m in REG["universe"]}
    for i in range(n):
        shock = rnd.uniform(-0.05, -0.02) if rnd.random() < 0.03 else 0.0
        for m in px:
            px[m] *= 1 + shock * rnd.uniform(0.3, 1.6) + rnd.gauss(0.0006, 0.008)
            if rnd.random() >= gaps:
                out[m][Q0 + i] = (px[m], rnd.uniform(1e6, 1e8))
    return out


class SameAsTheRegisteredRule(unittest.TestCase):
    def test_numbers_are_the_registrys(self):
        self.assertEqual([(c[1], c[2], c[3]) for c in REG["conds"]], [("ret_4h", "<=", dl.H4), ("btc_ret_1d", "<=", dl.BTC24)])
        self.assertEqual((REG["event"], -REG["move"], REG["vol_x"], REG["hold"] * dl.BAR), ("CRASH", dl.M15, 0.0, dl.PILOT["hold_sec"]))
        self.assertEqual(set(REG["universe"]) - set(REG["no_trade"]), set(dl.COINS))
        self.assertFalse(set(dl.COINS) & set(ol.BLIND_MARKETS))                                 # 급락 연구의 검증 구간 종목을 건드리지 않는다

    def both(self, bars):
        """→ (채점 코드의 거래, look 의 신호 가운데 뒤의 5봉이 다 있는 것) — 둘 다 {(종목, 진입 봉)}."""
        end = Q0 + 1500
        panel = {m: D.Bars({q: (c, c, c, c, v) for q, (c, v) in b.items()}) for m, b in bars.items()}
        want = {(t["market"], t["entry_q"]) for t in D.candidate_trades(panel, dict(REG, start="2026-12-02"), end)}
        got = {(m, q + 1) for q in range(Q0 + 96, end) for m, _ in dl.look({m: {k: b[k] for k in range(q - 99, q + 1) if k in b} for m, b in bars.items()}, q)[0]
               if all(k in bars[m] for k in range(q + 1, q + 6))}
        return want, got

    def test_same_trades_as_the_scoring_code(self):
        total = 0
        for seed in range(4):
            want, got = self.both(walk(seed, 0.0))
            self.assertEqual(got, want)
            total += len(want)
        self.assertGreater(total, 60)

    def test_with_missing_bars_only_the_unknowable_differs(self):
        """앞 급락의 뒤쪽 봉이 나중에 빠질 것은 그때 알 수 없다. 다른 곳에서는 채점과 같다."""
        total = diff = 0
        for seed in range(4, 8):
            bars = walk(seed, 0.004)
            want, got = self.both(bars)
            for m, e in want ^ got:
                diff += 1
                self.assertTrue(any(k not in bars[m] for k in range(e, e + 5)) or any(k not in bars[m] for k in range(e - 5, e)), (seed, m, e))
            total += len(want)
        self.assertGreater(total, 60)
        self.assertLess(diff, total * 0.05)

    def test_an_earlier_crash_that_did_not_qualify_still_blocks_for_an_hour(self):
        q = Q0 + 200
        b = {k: (100.0, 1.0) for k in range(q - 99, q + 1)}
        for k in range(q - 3, q):
            b[k] = (96.5, 1.0)                                                                  # q−3: −3.5% (4시간 조건은 못 채움)
        b[q] = (93.0, 1.0)
        bars = {m: dict(b) for m in dl.COINS}
        bars[dl.BTC] = {q - 96: (100.0, 1.0), q: (95.0, 1.0)}
        self.assertEqual(dl.look(bars, q)[0], [])
        for m in dl.COINS:
            bars[m][q - 3] = bars[m][q - 2] = bars[m][q - 1] = (97.5, 1.0)
        self.assertEqual(len(dl.look(bars, q)[0]), 5)

    def test_biggest_turnover_first_and_missing_values_are_no_signal(self):
        q = Q0 + 200
        bars = {m: {q - 96: (100.0, 1.0), q - 16: (100.0, 1.0), q - 1: (97.0, 1.0), q: (94.0, 5.0)} for m in (dl.BTC,) + dl.COINS}
        bars["KRW-SOL"][q] = (94.0, 9.0)
        self.assertEqual([m for m, _ in dl.look(bars, q)[0]], ["KRW-SOL", "KRW-ADA", "KRW-DOGE", "KRW-ETH", "KRW-XRP"])
        del bars["KRW-SOL"][q - 16]
        self.assertNotIn("KRW-SOL", [m for m, _ in dl.look(bars, q)[0]])
        del bars[dl.BTC][q - 96]
        self.assertEqual(dl.look(bars, q)[0], [])

    def test_the_running_bar_is_never_used(self):
        row = lambda t, p: {"candle_date_time_utc": t, "trade_price": p, "candle_acc_trade_price": 1.0}
        seen = []
        get = lambda url: seen.append(url) or [row("2026-12-01T00:15:00", 9.0), row("2026-12-01T00:00:00", 8.0)]
        self.assertEqual(dl.fetch_bars("KRW-ETH", Q0, get=get), {Q0: (8.0, 1.0)})
        self.assertIn("to=2026-12-01T00%3A15%3A00Z", seen[0])


class Running(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir, self.ex, self.now, self.reads = self.td.name, FakeEx(), 0.0, 0
        self.q = Q0 + 300
        self.close = (self.q + 1) * dl.BAR
        base = {k: (100.0, 1.0) for k in range(self.q - 99, self.q)}
        self.bars = {m: dict(base) for m in (dl.BTC,) + dl.COINS}
        self.bars[dl.BTC][self.q] = (97.0, 1.0)
        for m in dl.COINS:
            self.bars[m][self.q] = (99.5, 1.0)
        self.bars["KRW-XRP"][self.q] = (93.0, 1.0)                                              # XRP 만 급락
        self.bid = 1000.0
        for m in dl.COINS:
            self.ex.px[m] = 1001.0
        self.tr = ol.LiveTrader(dl.params(), self.ex, self.dir, notify=lambda t: True, bot_pids=lambda: [], sleep=lambda s: None, version=dl.RULE_ID)
        self.run_ = dl.Runner(self.tr, self.dir, bars=self.get_bars, quotes=self.get_quotes, clock=lambda: self.now)

    def tearDown(self):
        self.td.cleanup()

    def get_bars(self, m, q):
        self.reads += 1
        return {k: v for k, v in self.bars[m].items() if k <= q}

    def get_quotes(self, ms):
        return {m: {"units": [{"bid_price": self.bid, "ask_price": self.bid + 1, "bid_size": 1, "ask_size": 1}]} for m in ms}

    def turn(self, t):
        self.now = t
        with contextlib.redirect_stdout(io.StringIO()):
            self.run_.turn()

    def sells(self):
        with open(os.path.join(self.dir, ol.LEDGER_NAME), encoding="utf-8") as f:
            return [e for e in map(json.loads, f) if e["ev"] == "sell"]

    def test_buys_once_after_the_bar_and_sells_an_hour_later(self):
        self.turn(self.close + 1)
        self.assertEqual((self.reads, self.ex.placed), (0, []))                                 # 봉이 막 끝났다 — 조금 기다린다
        self.turn(self.close + 4)
        self.assertEqual([x[:2] for x in self.ex.placed], [("KRW-XRP", "bid")])
        self.assertEqual(self.ex.placed[0][3], 10000)
        self.bid = 700.0                                                                        # −30%: 등록된 규칙에는 손절이 없다
        self.ex.px["KRW-XRP"] = 700.0
        for k in range(1, 5):
            for m in self.bars:
                self.bars[m][self.q + k] = self.bars[m][self.q]
        self.turn(self.close + 1800)
        self.turn(self.close + 3599)
        self.assertEqual(len(self.ex.placed), 1)
        self.bid = self.ex.px["KRW-XRP"] = 1020.0
        self.turn(self.close + 3605)
        self.assertEqual([x[1] for x in self.ex.placed], ["bid", "ask"])
        self.assertEqual([(e["why"], e["ver"]) for e in self.sells()], [("time", dl.RULE_ID)])
        with open(os.path.join(self.dir, ol.LEDGER_NAME), encoding="utf-8") as f:
            self.assertIn("m15", [e for e in map(json.loads, f) if e["ev"] == "buy"][0]["sig"])

    def test_one_bar_is_judged_once_and_idle_turns_read_nothing(self):
        self.bars["KRW-XRP"][self.q] = (99.0, 1.0)
        self.turn(self.close + 4)
        n = self.reads
        for t in range(5, 890, 5):
            self.turn(self.close + t)
        self.assertEqual((self.reads, self.ex.placed), (n, []))

    def test_a_late_signal_is_recorded_but_not_bought(self):
        self.turn(self.close + dl.LATE_SEC + 5)
        self.assertEqual(self.ex.placed, [])
        self.turn(self.close + dl.LATE_SEC + 10)
        self.assertEqual(self.ex.placed, [])
        with open(os.path.join(self.dir, dl.WATCH_NAME), encoding="utf-8") as f:
            w = json.load(f)
        self.assertEqual((w["late"], w["signals"]), (True, ["KRW-XRP"]))

    def test_waits_for_a_slow_bar_then_goes_without_that_coin(self):
        slow = self.bars["KRW-ADA"].pop(self.q)
        self.turn(self.close + 4)
        self.assertEqual(self.ex.placed, [])
        self.bars["KRW-ADA"][self.q] = slow
        self.turn(self.close + 9)
        self.assertEqual(len(self.ex.placed), 1)

    def test_a_coin_without_the_bar_does_not_block_the_others(self):
        del self.bars["KRW-ADA"][self.q]
        self.turn(self.close + 4)
        self.turn(self.close + dl.WAIT_SEC + 2)
        self.assertEqual([x[0] for x in self.ex.placed], ["KRW-XRP"])

    def test_read_failures_are_retried_and_stop_blocks_buying(self):
        real, self.run_.bars = self.run_.bars, lambda m, q: (_ for _ in ()).throw(OSError("x"))
        self.turn(self.close + 4)
        self.run_.bars = real
        (Path(self.dir) / ol.STOP_NAME).touch()
        self.turn(self.close + 9)
        self.assertEqual((self.ex.placed, self.tr.s["skips"]), ([], {"stop_file": 1}))

    def test_status_says_how_far_it_is(self):
        self.assertIn("아직 한 번도", dl.watch_text(self.dir, 0))
        self.turn(self.close + 4)
        text = dl.watch_text(self.dir, self.close + 64)
        for want in ("1분 전", "신호 XRP", "BTC 24시간 -1.73% 이하(지금 -3.00%)", "XRP   15분 -7.00%", "정상이다"):
            self.assertIn(want, text)
        self.assertIn("⚠", dl.watch_text(self.dir, self.close + 4000))

    def test_limits_are_the_agreed_ones(self):
        p = dl.params()
        self.assertEqual([p[k] for k in ("order_krw", "max_open", "daily_loss_cap_krw", "loss_cap_krw", "max_spread_pct")], [10000, 1, 1000, 5000, 0.5])
        self.assertEqual(ol.over_limits(p), [])
        self.assertGreater(p["order_krw"] * (1 - p["stop"]), 5000)

    def test_service_file(self):
        lines = (ROOT / "scalp" / "pilot" / "drop-pilot.service").read_text(encoding="utf-8").splitlines()
        for want in ("ExecStart=/usr/bin/python3 /home/ubuntu/ob_pilot/scalp/pilot/drop_live.py", "Environment=DROP_PILOT_STATE_DIR=/home/ubuntu/drop_pilot_state",
                     "User=ubuntu", "Restart=on-failure", "WantedBy=multi-user.target"):
            self.assertIn(want, lines)
        self.assertFalse([x for x in lines if "KEY" in x or "TOKEN" in x])


class Installing(unittest.TestCase):
    """설치 스크립트를 가짜 curl · sudo · systemctl 로 끝까지 돌려 본다."""
    SHA = "a" * 40

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.home, self.bin = Path(self.td.name) / "home", Path(self.td.name) / "bin"
        (self.home / "ob_pilot_state").mkdir(parents=True)
        self.bin.mkdir()
        for d in ("trend", "scalp/research", "scalp/pilot"):
            (self.home / "ob_pilot" / d).mkdir(parents=True)
        (self.home / "ob_pilot" / "scalp" / "pilot" / "ob_live.py").write_text("old\n", encoding="utf-8")
        self.calls = Path(self.td.name) / "calls"
        self.fake("curl", 'f="${@: -3:1}"; [ -n "${NO_NET:-}" ] && exit 22; cp "%s/scalp/pilot/${f##*/}" "${@: -1}"' % ROOT)
        self.fake("sudo", 'echo "$@" >> "%s"' % self.calls)
        self.fake("systemctl", "echo ${ACTIVE:-active}")
        self.fake("python3", 'case "$*" in *--check) echo "${CHECK:-READY_OK}";; *) echo status;; esac')

    def tearDown(self):
        self.td.cleanup()

    def fake(self, name, body):
        p = self.bin / name
        p.write_text("#!/bin/bash\n%s\n" % body, encoding="utf-8")
        p.chmod(0o755)

    def go(self, sha=SHA, **env):
        r = subprocess.run([shutil.which("bash"), str(ROOT / "scalp" / "pilot" / "install_drop.sh"), sha], capture_output=True, text=True, timeout=60,
                           env={"PATH": "%s:/usr/bin:/bin" % self.bin, "DROP_HOME": str(self.home), "DROP_WAIT": "0", "LANG": "C.UTF-8", **env})
        calls = self.calls.read_text(encoding="utf-8") if self.calls.exists() else ""
        return r.stdout, calls, (self.home / "ob_pilot" / "scalp" / "pilot" / "ob_live.py").read_text(encoding="utf-8")

    def test_ok(self):
        out, calls, ob_live = self.go()
        self.assertTrue(out.endswith("LIVE_OK\n"), out)
        self.assertIn("restart drop-pilot", calls)
        self.assertNotIn(" stop ", calls)                                                       # 돌던 시범은 끄지 않는다(들고 있던 것을 팔아야 한다)
        self.assertTrue((self.home / "ob_pilot_state" / "STOP").exists())
        self.assertEqual(ob_live, (ROOT / "scalp" / "pilot" / "ob_live.py").read_text(encoding="utf-8"))
        self.assertTrue((self.home / "ob_pilot" / "scalp" / "pilot" / "drop_live.py").exists())

    def test_nothing_is_installed_when_the_check_or_the_download_fails(self):
        for env in ({"CHECK": "READY_FAIL"}, {"NO_NET": "1"}):
            out, calls, ob_live = self.go(**env)
            self.assertIn("INSTALL_FAIL", out)
            self.assertEqual((calls, ob_live), ("", "old\n"))
            self.assertTrue((self.home / "ob_pilot_state" / "STOP").exists())                   # 옛 신호의 매수는 어떤 경우에도 먼저 막는다
        self.assertIn("INSTALL_FAIL", self.go(sha="main")[0])

    def test_a_service_that_does_not_stay_up_is_reported(self):
        self.assertTrue(self.go(ACTIVE="failed")[0].endswith("LIVE_FAIL\n"))


if __name__ == "__main__":
    unittest.main()
