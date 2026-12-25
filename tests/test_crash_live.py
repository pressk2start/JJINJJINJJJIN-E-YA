# -*- coding: utf-8 -*-
"""crash_live 검사 — 신호가 등록부의 규칙 · 추적기 코드(discover.py) · 9년 사건 표와 같은가, 60분 뒤에 파는가, 한도 · STOP · 다시 띄우기 ·
늦은 신호 · 그림자. 실제 거래소에 닿지 않는다."""
import contextlib
import csv
import gzip
import importlib.util
import io
import json
import os
import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scalp" / "pilot"), str(ROOT / "tests")]
import crash_live as cl  # noqa: E402
import ob_live as ol  # noqa: E402
from test_ob_live import FakeEx  # noqa: E402

SPEC = importlib.util.spec_from_file_location("disc_for_crash", ROOT / "scalp" / "research" / "discover.py")
D = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(D)
with open(ROOT / "scalp" / "research" / "forward" / "registry.json", encoding="utf-8") as f:
    REG = next(c for c in json.load(f) if c["id"] == cl.RULE_ID)
EVENTS = ROOT / "scalp" / "research" / "reports" / "crash_surge_2026-11" / "crash9" / "crash_events_9y.csv.gz"
Q0 = D.day_q("2026-12-01")


def walk(seed, gaps, n=1500):
    """크게 흔들리는 가짜 15분봉 {종목: {봉: 종가}}. 가끔 함께 급락하고, gaps 면 가끔 봉이 빠진다."""
    rnd, px, out = random.Random(seed), {m: 1000.0 for m in REG["universe"]}, {m: {} for m in REG["universe"]}
    for i in range(n):
        shock = rnd.uniform(-0.05, -0.02) if rnd.random() < 0.03 else 0.0
        for m in px:
            px[m] *= 1 + shock * rnd.uniform(0.3, 1.6) + rnd.gauss(0.0006, 0.008)
            if rnd.random() >= gaps:
                out[m][Q0 + i] = px[m]
    return out


class SameAsTheRegisteredRule(unittest.TestCase):
    def test_numbers_are_the_registrys(self):
        self.assertEqual([(c[1], c[2], c[3]) for c in REG["conds"]], [("ret_4h", "<=", cl.H4), ("btc_ret_1d", "<=", cl.BTC24)])
        self.assertEqual((REG["event"], -REG["move"], REG["vol_x"], REG["hold"] * cl.BAR), ("CRASH", cl.M15, 0.0, cl.PILOT["hold_sec"]))
        self.assertEqual(set(REG["universe"]) - set(REG["no_trade"]), set(cl.COINS))
        self.assertFalse(set(cl.COINS) & set(ol.BLIND_MARKETS))                                 # 급락 연구의 검증 구간 종목을 건드리지 않는다

    def test_same_answer_as_the_nine_year_event_table(self):
        """큰 5종목의 2023년 이후 −3% 사건 전부: 표의 세 값으로 봉을 만들어 넣으면 표의 '조합' 과 같은 답."""
        n = yes = 0
        with gzip.open(EVENTS, "rt", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if "KRW-" + r["종목"] not in cl.COINS or r["신호 시각(UTC)"] < "2023":
                    continue
                m15, h4, btc = float(r["15분 수익"]), float(r["알트 4시간"]), float(r["BTC 24시간"])
                q, start = Q0, 100.0 / (1 + h4)
                coin = {k: 100.0 / (1 + m15) for k in range(q - 15, q)}
                coin.update({k: start for k in range(q - 99, q - 15)})
                coin[q] = 100.0
                self.assertEqual(cl.fires(coin, {q - 96: 100.0 / (1 + btc), q: 100.0}, q), r["조합"] == "1", r["사건 ID"])
                n, yes = n + 1, yes + (r["조합"] == "1")
        self.assertEqual((n, yes), (294, 90))

    def both(self, bars):
        """→ (추적기의 거래, look 의 신호 가운데 뒤의 5봉이 다 있는 것) — 둘 다 {(종목, 진입 봉)}."""
        end = Q0 + 1500
        panel = {m: D.Bars({q: (c, c, c, c, 1e6) for q, c in b.items()}) for m, b in bars.items()}
        want = {(t["market"], t["entry_q"]) for t in D.candidate_trades(panel, dict(REG, start="2026-12-02"), end)}
        got = {(m, q + 1) for q in range(Q0 + 96, end) for m, _ in cl.look({m: {k: b[k] for k in range(q - 99, q + 1) if k in b} for m, b in bars.items()}, q)[0]
               if all(k in bars[m] for k in range(q + 1, q + 6))}
        return want, got

    def test_same_trades_as_the_tracker(self):
        total = 0
        for seed in range(4):
            want, got = self.both(walk(seed, 0.0))
            self.assertEqual(got, want)
            total += len(want)
        self.assertGreater(total, 60)

    def test_with_missing_bars_only_the_unknowable_differs(self):
        """앞 급락의 뒤쪽 봉이 나중에 빠질 것은 그때 알 수 없다. 다른 곳에서는 추적기와 같다."""
        total = diff = 0
        for seed in range(4, 8):
            bars = walk(seed, 0.004)
            want, got = self.both(bars)
            for m, e in want ^ got:
                diff += 1
                self.assertTrue(any(k not in bars[m] for k in range(e - 5, e + 5)), (seed, m, e))
            total += len(want)
        self.assertGreater(total, 60)
        self.assertLess(diff, total * 0.05)

    def test_an_earlier_crash_that_did_not_qualify_still_blocks(self):
        q = Q0 + 200
        b = {k: 100.0 for k in range(q - 99, q + 1)}
        for k in range(q - 3, q):
            b[k] = 96.5                                                                         # q−3: −3.5% (4시간 조건은 못 채움)
        b[q] = 93.0
        btc = {q - 96: 100.0, q: 95.0}
        self.assertFalse(cl.fires(b, btc, q))
        self.assertTrue(cl.fires({**b, q - 3: 97.5, q - 2: 97.5, q - 1: 97.5}, btc, q))

    def test_biggest_drop_first_and_missing_values_are_no_signal(self):
        q = Q0 + 200
        bars = {m: {q - 96: 100.0, q - 16: 100.0, q - 1: 97.0, q: 94.0} for m in (cl.BTC,) + cl.COINS}
        bars["KRW-SOL"][q] = 91.0
        self.assertEqual([m for m, _ in cl.look(bars, q)[0]], ["KRW-SOL", "KRW-ADA", "KRW-DOGE", "KRW-ETH", "KRW-XRP"])
        del bars["KRW-SOL"][q - 16]
        self.assertNotIn("KRW-SOL", [m for m, _ in cl.look(bars, q)[0]])
        del bars[cl.BTC][q - 96]
        self.assertEqual(cl.look(bars, q)[0], [])

    def test_the_running_bar_is_never_used(self):
        seen = []

        def get(url):
            seen.append(url)
            return [{"candle_date_time_utc": t, "trade_price": p} for t, p in (("2026-12-01T00:15:00", 9.0), ("2026-12-01T00:00:00", 8.0))]
        self.assertEqual(cl.fetch_bars("KRW-ETH", Q0, get=get), {Q0: 8.0})
        self.assertIn("to=2026-12-01T00%3A15%3A00Z", seen[0])


class Running(unittest.TestCase):
    CRASHED = ("KRW-XRP",)

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir, self.ex, self.now, self.reads, self.sent, self.rivals = self.td.name, FakeEx(), 0.0, 0, [], []
        self.q = Q0 + 300
        self.close = (self.q + 1) * cl.BAR
        self.bars = {m: {k: 100.0 for k in range(self.q - 99, self.q)} for m in (cl.BTC,) + cl.COINS}
        self.bars[cl.BTC][self.q] = 97.0
        self.bid = 1000.0
        for m in cl.COINS:
            self.bars[m][self.q] = 99.5
            self.ex.px[m] = 1001.0
        self.crash("KRW-XRP")
        self.start()

    def tearDown(self):
        self.td.cleanup()

    def crash(self, *ms):
        for i, m in enumerate(ms):
            self.bars[m][self.q] = 93.0 - i

    def start(self):
        self.tr = ol.LiveTrader(cl.params(), self.ex, self.dir, ol.load_state(self.dir), notify=lambda t: self.sent.append(t) or True, bot_pids=lambda: [],
                                sleep=lambda s: None, version=cl.RULE_ID)
        self.run_ = cl.Runner(self.tr, bars=self.get_bars, quotes=self.get_quotes, clock=lambda: self.now, rivals=lambda: list(self.rivals))

    def get_bars(self, m, q):
        self.reads += 1
        return {k: self.bars[m].get(k, self.bars[m].get(self.q)) for k in list(self.bars[m]) + list(range(self.q + 1, q + 1)) if k <= q}

    def get_quotes(self, ms):
        return {m: {"units": [{"bid_price": self.bid, "ask_price": self.bid + 1}]} for m in ms}

    def turn(self, t):
        self.now = self.close + t
        with contextlib.redirect_stdout(io.StringIO()):
            self.run_.turn()

    def rows(self, ev):
        path = os.path.join(self.dir, ol.LEDGER_NAME)
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as f:
            return [e for e in map(json.loads, f) if e["ev"] == ev]

    def test_buys_after_the_bar_and_sells_sixty_minutes_later(self):
        self.turn(1)
        self.assertEqual((self.reads, self.ex.placed), (0, []))                                 # 봉이 막 끝났다 — 조금 기다린다
        self.turn(4)
        self.assertEqual([(x[0], x[1], x[3]) for x in self.ex.placed], [("KRW-XRP", "bid", 10000)])
        self.bid = self.ex.px["KRW-XRP"] = 700.0                                                # −30%: 손절은 없다
        self.turn(1800)
        self.turn(3599)
        self.assertEqual(len(self.ex.placed), 1)
        self.bid = self.ex.px["KRW-XRP"] = 1020.0
        self.turn(3605)
        self.assertEqual([x[1] for x in self.ex.placed], ["bid", "ask"])
        self.assertEqual([(e["why"], e["ver"]) for e in self.rows("sell")], [("time", cl.RULE_ID)])
        self.assertEqual(set(self.rows("buy")[0]["sig"]), {"m15", "h4", "btc24"})

    def test_two_at_once_biggest_drop_first(self):
        self.crash("KRW-SOL", "KRW-ADA", "KRW-ETH")                                             # −7 · −8 · −9%, XRP −7%
        self.turn(4)
        self.assertEqual([x[0] for x in self.ex.placed], ["KRW-ETH", "KRW-ADA"])
        self.assertEqual(self.tr.s["skips"], {"max_open": 1})

    def test_restart_keeps_the_position_and_does_not_judge_the_bar_again(self):
        self.turn(4)
        self.start()
        self.turn(9)
        self.assertEqual(len(self.ex.placed), 1)
        self.start()
        self.turn(3606)
        self.assertEqual([x[1] for x in self.ex.placed], ["bid", "ask"])

    def test_the_days_loss_stops_new_buys(self):
        self.turn(4)
        self.bid = self.ex.px["KRW-XRP"] = 850.0                                                # −15% 로 끝남 → 그날 한도
        self.turn(3605)
        self.assertLess(self.tr.s["day_pnl"], -1000)
        self.q += 8
        for m in self.bars:
            self.bars[m] = {k: 100.0 for k in range(self.q - 99, self.q)}
            self.bars[m][self.q] = 93.0
        self.turn(8 * cl.BAR + 4)
        self.assertEqual((len(self.ex.placed), self.tr.s["skips"]), (2, {"day_cap": 1}))

    def test_stop_file_and_a_running_old_pilot_block_buying(self):
        self.rivals = [7]
        self.turn(4)
        self.assertEqual(self.ex.placed, [])
        self.assertIn("옛 시범", self.sent[-1])
        os.unlink(os.path.join(self.dir, cl.WATCH_NAME))
        self.rivals = []
        self.start()
        (Path(self.dir) / ol.STOP_NAME).touch()
        self.turn(9)
        self.assertEqual((self.ex.placed, self.tr.s["skips"]), ([], {"stop_file": 1}))

    def test_a_late_signal_is_recorded_but_not_bought(self):
        for t in (cl.LATE_SEC + 5, cl.LATE_SEC + 10):
            self.turn(t)
        self.assertEqual((self.ex.placed, [e["late"] for e in self.rows("signal")]), ([], [True]))

    def test_waits_for_a_slow_bar_then_goes_without_that_coin(self):
        slow = self.bars["KRW-ADA"].pop(self.q)
        self.turn(4)
        self.turn(cl.WAIT_SEC)
        self.assertEqual(self.ex.placed, [])
        self.turn(cl.WAIT_SEC + 3)
        self.assertEqual([x[0] for x in self.ex.placed], ["KRW-XRP"])
        self.assertEqual(self.run_.w["missing"], ["KRW-ADA"])
        self.assertIsNotNone(slow)

    def test_read_failures_are_retried(self):
        real, self.run_.bars = self.run_.bars, lambda m, q: (_ for _ in ()).throw(OSError("x"))
        self.turn(4)
        self.run_.bars = real
        self.turn(9)
        self.assertEqual(len(self.ex.placed), 1)

    def failing(self, *bad):
        """그 종목들의 봉만 읽기에 실패한다."""
        real = self.get_bars
        self.run_.bars = lambda m, q: (_ for _ in ()).throw(OSError("x")) if m in bad else real(m, q)

    def test_one_coin_that_cannot_be_read_does_not_hide_the_others(self):
        self.failing("KRW-ADA")
        self.turn(4)
        self.assertEqual(self.ex.placed, [])
        self.turn(cl.WAIT_SEC + 3)
        self.assertEqual([x[0] for x in self.ex.placed], ["KRW-XRP"])
        self.assertEqual((self.run_.w["missing"], self.run_.w["n_miss"]), (["KRW-ADA"], 1))      # 아침 한 줄이 '정상' 이라고 하지 않는다

    def test_waits_for_btc_as_long_as_buying_is_allowed(self):
        """BTC 봉이 늦게 나오면 다섯 종목 모두 판단할 수 없다: 20초에서 포기하지 않는다."""
        slow = self.bars[cl.BTC].pop(self.q)
        self.turn(cl.WAIT_SEC + 10)
        self.assertNotIn("q", self.run_.w)
        self.bars[cl.BTC][self.q] = slow
        self.turn(cl.WAIT_SEC + 15)
        self.assertEqual([x[0] for x in self.ex.placed], ["KRW-XRP"])

    def test_a_bar_nobody_could_read_is_counted_as_missed(self):
        self.failing(cl.BTC, *cl.COINS)
        for t in (4, 30, cl.LATE_SEC + 5):
            self.turn(t)
        self.assertEqual((self.run_.w["q"], self.run_.w["n_miss"], self.ex.placed), (self.q, 1, []))

    def test_rests_until_the_next_bar_unless_something_is_open(self):
        self.crash()
        self.bars["KRW-XRP"][self.q] = 99.0
        self.turn(4)
        self.assertEqual((self.reads, self.ex.placed, self.run_.rest()), (6, [], cl.BAR - 1))
        self.turn(400)
        self.assertEqual(self.reads, 6)
        self.now = self.close + cl.BAR + 5
        self.assertEqual(self.run_.rest(), 5)                                                   # 새 봉이 끝났는데 아직 못 봤다
        self.now = self.close + 4
        self.tr.s["pos"]["KRW-XRP"] = {"qty": 1}
        self.assertEqual(self.run_.rest(), 5)

    def test_one_line_a_day(self):
        first = (Q0 // 96) * 96 + 96 * 5
        self.bars = {m: {k: 100.0 for k in range(first - 100, first + 300)} for m in self.bars}
        self.run_.bars = lambda m, q: {k: v for k, v in self.bars[m].items() if k <= q}
        for q in range(first, first + 96 * 2 + 1):
            if q == first + 96 + 10:
                continue                                                                        # 둘째 날 한 봉을 못 봤다
            self.now = (q + 1) * cl.BAR + 4
            with contextlib.redirect_stdout(io.StringIO()):
                self.run_.turn()
        self.assertEqual(self.sent, ["☀️ [시범] 정상, 신호 없음", "⚠ [시범] 제때 못 본 15분봉 1개, 신호 없음"])
        self.assertEqual(cl.daily_text(2, 0), "☀️ [시범] 정상, 신호 2번")

    def test_status_says_how_far_it_is(self):
        self.assertIn("아직 기록이 없다", cl.status_text(self.dir, 0))
        self.turn(4)
        text = cl.status_text(self.dir, self.close + 64)
        for want in ("== 실주문 ==", "1분 전", "신호 XRP", "BTC 24시간 -1.73% 이하(지금 -3.00%)", "XRP   15분 -7.00%", "정상이다", "열린 것 1"):
            self.assertIn(want, text)
        self.assertNotIn("그림자", text)
        self.assertIn("⚠", cl.watch_text(self.dir, self.close + 4000))

    def test_shadow_trades_on_paper_only(self):
        ex = cl.PaperEx()
        tr = ex.trader = ol.LiveTrader(cl.params(), ex, self.dir, bot_pids=lambda: [], sleep=lambda s: None, version=cl.RULE_ID)
        self.run_ = cl.Runner(tr, bars=self.get_bars, quotes=self.get_quotes, clock=lambda: self.now, rivals=lambda: [])
        self.turn(4)
        self.bid = 1101.1
        self.turn(3605)
        self.assertEqual(self.ex.placed, [])
        self.assertAlmostEqual(self.rows("sell")[0]["pnl_pct"], 100 * (1.1 * 0.9995 / 1.0005 - 1), places=3)


class Setup(unittest.TestCase):
    def test_limits_are_the_rulings(self):
        p = cl.params()
        self.assertEqual([p[k] for k in ("order_krw", "max_open", "max_entries_per_day", "daily_loss_cap_krw", "loss_cap_krw", "max_spread_pct")], [10000, 2, 10, 1000, 5000, 0.5])
        self.assertEqual(ol.over_limits(p), [])
        with self.assertRaises(ValueError):                                                     # 판정의 0.9 는 최소 주문 금액 검사에 걸린다
            cl.ob.check_config({"pilot": dict(cl.PILOT, stop=0.9)})

    def test_finds_old_live_pilots_only(self):
        with tempfile.TemporaryDirectory() as td:
            for pid, cmd, env in ((1, ["python3", "/x/ob_pilot.py"], "OB_PILOT_MODE=LIVE"), (2, ["python3", "/x/ob_pilot.py"], "OB_PILOT_MODE=SHADOW"),
                                  (3, ["python3", "/x/ob_pilot.py", "--status"], "OB_PILOT_MODE=LIVE"), (4, ["python3", "/x/drop_live.py"], "A=1"),
                                  (5, ["vi", "/x/notes"], "OB_PILOT_MODE=LIVE")):
                os.mkdir(os.path.join(td, str(pid)))
                for name, items in (("cmdline", cmd), ("environ", ["PATH=/bin", env])):
                    Path(td, str(pid), name).write_bytes(b"\0".join(x.encode() for x in items) + b"\0")
            self.assertEqual(cl.old_pilots(td), [1, 4])

    def test_live_needs_the_mode_and_refuses_next_to_an_old_pilot(self):
        with tempfile.TemporaryDirectory() as td:
            env = {"CRASH_PILOT_STATE_DIR": td, "CRASH_PILOT_MODE": "LIVE", "OB_PILOT_ENV_FILE": os.path.join(td, "none")}
            old, was = cl.old_pilots, dict(os.environ)
            os.environ.update(env)
            try:
                for k in ("OB_PILOT_ACCESS_KEY", "UPBIT_ACCESS_KEY"):
                    os.environ.pop(k, None)
                for pids, want in (([9], "옛 시범"), ([], "키가 없다")):
                    cl.old_pilots = lambda: pids
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf):
                        self.assertEqual(cl.main([]), 2)
                    self.assertIn(want, buf.getvalue())
                os.environ["CRASH_PILOT_MODE"] = "ON"
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(cl.main([]), 2)
            finally:
                cl.old_pilots = old
                os.environ.clear()
                os.environ.update(was)

    def test_service_file(self):
        lines = (ROOT / "scalp" / "pilot" / "crash-pilot.service").read_text(encoding="utf-8").splitlines()
        for want in ("ExecStart=/usr/bin/python3 /home/ubuntu/ob_pilot/scalp/pilot/crash_live.py", "Environment=CRASH_PILOT_STATE_DIR=/home/ubuntu/crash_pilot_state",
                     "Environment=CRASH_PILOT_MODE=LIVE", "User=ubuntu", "Restart=on-failure", "WantedBy=multi-user.target"):
            self.assertIn(want, lines)
        self.assertFalse([x for x in lines if "KEY" in x or "TOKEN" in x])


if __name__ == "__main__":
    unittest.main()
