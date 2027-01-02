# -*- coding: utf-8 -*-
"""ob_probe(실매매 탐지기) 검사 — 진짜 ob_live 와 가짜 거래소를 함께 돌려: 보낸 순간을 잡는가, 새는 곳을 맞게 나누는가,
지정가 셈이 엄한가, 못 산 주문도 적는가, 주문을 낼 길이 없는가, 시세를 너무 많이 물으면 쉬는가."""
import contextlib
import gzip
import io
import json
import os
import queue
import random
import sys
import tempfile
import time
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scalp" / "pilot"))
sys.path.insert(0, str(ROOT / "tests"))
import ob_cause as oc  # noqa: E402
import ob_front as fr  # noqa: E402
import ob_paths as op  # noqa: E402
import ob_pilot as ob  # noqa: E402
import ob_probe as pb  # noqa: E402
import ob_tide as ot  # noqa: E402
import test_ob_cause as tc  # noqa: E402
import test_ob_front as tf  # noqa: E402
import test_ob_paths as tp  # noqa: E402
import test_ob_tide as tt  # noqa: E402
from test_ob_live import PARAMS, SC, FakeEx, ol, quotes  # noqa: E402

M = "KRW-AAA"


def book(t, bb, ba, size=1000.0, n=15):
    return [t, int(t * 1000), [[round(bb - i * 0.1, 4), size, round(ba + i * 0.1, 4), size] for i in range(n)]]


def tick(t, px, vol, side, seq):
    return [t, px, vol, side, seq]


class Measure(unittest.TestCase):
    """손으로 센 값과 맞는가."""

    def trade(self, snaps, ticks, **over):
        orders = {"b1": {"side": "bid", "t_sig": 1000.0, "t_send": 1000.4, "info": {}}, "s1": {"side": "ask", "t_sig": 1100.0, "t_send": 1100.3, "info": {}}}
        return dict({"id": "b1", "m": M, "x": {"target": 0.01, "stop": 0.01, "hold_sec": 1800}, "orders": orders, "snaps": snaps, "ticks": ticks,
                     "ticks_full": True, "partial": False, "clock_ms": 50}, **over)

    BUY = {"ev": "buy", "id": "b1", "m": M, "t": 1000.0, "qty": 100.0, "funds": 10030.0, "fee": 5.0, "avg": 100.3, "bb": 100.0, "ba": 100.1, "latency_sec": 0.4}
    SELL = {"ev": "sell", "id": "s1", "m": M, "t": 1100.0, "qty": 100.0, "funds": 10150.0, "fee": 5.0, "avg": 101.5, "bb": 101.6, "why": "target", "closed": True,
            "pnl_krw": 110.0, "hold_sec": 100.0, "latency_sec": 0.3}

    def test_where_the_money_leaks(self):
        snaps = [book(999.0, 100.0, 100.1), book(1000.3, 100.1, 100.2), book(1002.0, 100.1, 100.3), book(1090.0, 101.4, 101.5), book(1097.0, 101.6, 101.7),
                 book(1100.2, 101.55, 101.7)]
        ticks = [tick(1000.5, 100.2, 40.0, "BID", 1), tick(1000.5, 100.3667, 60.0, "BID", 2), tick(1050.0, 101.3, 5.0, "BID", 3), tick(1100.4, 101.5, 100.0, "ASK", 4)]
        r = pb.measure(self.trade(snaps, ticks), self.BUY, [self.SELL], {"pnl": 1.3, "why": "target"})
        b, s = r["buy"], r["sell"]
        self.assertEqual((b["drift"], b["impact"], b["slip"]), (pb.pct(100.2, 100.1), pb.pct(100.3, 100.2), pb.pct(100.3, 100.1)))
        self.assertEqual((b["wait_send"], b["fill_sec"], b["fills"], b["top_krw"]), (0.4, 0.1, 2, 100200))
        self.assertAlmostEqual(s["drift"], -pb.pct(101.55, 101.6))                                # 팔 때는 내려간 것이 우리 손해(+)
        self.assertAlmostEqual(s["impact"], -pb.pct(101.5, 101.55))
        self.assertGreater(min(b["drift"], b["impact"], s["drift"], s["impact"]), 0)
        self.assertEqual(s["fills"], 1)
        self.assertAlmostEqual(r["real"], 110.0 / 10035.0 * 100, places=4)
        self.assertAlmostEqual(r["paper"], 100 * (101.6 * 0.9995 / (100.1 * 1.0005) - 1), places=4)
        self.assertAlmostEqual(r["gap"], r["real"] - r["paper"], places=4)
        self.assertEqual((r["why"], r["shadow"], r["missed_target"]), ("target", {"pnl": 1.3, "why": "target"}, False))
        self.assertAlmostEqual(r["react_sec"], 1100.3 - 1090.0, places=2)                         # 산 값(수수료 포함) 100.35 의 +1% = 101.3535 에 처음 닿은 호가

    def test_the_target_is_judged_from_the_same_price_as_the_live_program(self):
        """ob_live 는 수수료를 뺀 체결 평균(100.3)에서 +1% 를 잰다 = 101.303. 수수료를 넣어 재면(101.3535) 101.31 에 닿은 것을 모른다."""
        snaps = [book(1000.3, 100.1, 100.2), book(1095.0, 101.31, 101.4)]
        r = pb.measure(self.trade(snaps, []), self.BUY, [self.SELL])
        self.assertAlmostEqual(r["react_sec"], 1100.3 - 1095.0, places=2)
        self.assertEqual(r["best"], pb.pct(101.31, 100.3))

    def test_a_coin_that_followed_the_peak_did_not_miss_its_target(self):
        """꺾이면 파는 매매는 목표를 지나 따라간다 — '목표에 닿았는데 못 판 것' 이 아니다. 대신 꼭대기에서 얼마나 내려와 팔았는지를 센다."""
        snaps = [book(1000.3, 100.1, 100.2), book(1050.0, 103.0, 103.1), book(1097.0, 101.6, 101.7)]
        x = {"target": 0.01, "stop": 0.01, "hold_sec": 1800, "fade_sec": 600, "fade_min": 0.002, "fade_gap": 0.003}
        for why, rule, missed in (("turn", x, False), ("turn", {k: v for k, v in x.items() if k != "fade_gap"}, False), ("stop", x, False),
                                  ("stop", {k: x[k] for k in ("target", "stop", "hold_sec")}, True)):
            r = pb.measure(self.trade(snaps, [], x=rule), self.BUY, [dict(self.SELL, why=why)])
            self.assertEqual((r["missed_target"], r["best"]), (missed, pb.pct(103.0, 100.3)))
            text = pb.report([r], {})
            self.assertIn("목표에 닿았는데 못 판 것 %d건" % missed, text)
            line = "꺾여서 판 것: 꼭대기에서 판 값까지 %+.3f%% (1건)" % (pb.pct(101.5, 100.3) - pb.pct(103.0, 100.3))
            self.assertEqual(line in text, why == "turn")

    def test_a_resting_limit_counts_only_when_the_price_went_through(self):
        snaps = [book(1000.3, 100.1, 100.2), book(1050.0, 100.9, 101.0)]
        stop = dict(self.SELL, why="stop", funds=9930.0, avg=99.3, bb=99.3, pnl_krw=-110.0)
        for px, touched, filled in ((101.3, False, False), (101.4, True, False), (101.5, True, True)):       # 걸어 둔 값은 101.3535 를 한 칸 올린 101.4
            r = pb.measure(self.trade(snaps, [tick(1050.0, px, 1.0, "BID", 3)]), self.BUY, [stop])
            a = r["ask_limit"]
            self.assertEqual((a["px"], a["touched"], a["filled"]), (101.4, touched, filled))
            self.assertAlmostEqual(a["pnl"], 100 * (101.4 * 0.9995 / 100.35 - 1) if filled else r["real"], places=4)
        late = [tick(1100.5, 102.0, 1.0, "BID", 3)]                                                # 우리가 판 뒤에 지나간 것은 아니다
        self.assertFalse(pb.measure(self.trade(snaps, late), self.BUY, [stop])["ask_limit"]["filled"])

    def test_a_bid_limit_needs_a_lower_trade_within_a_minute(self):
        snaps = [book(1000.3, 100.1, 100.2)]
        for t, px, want in ((1030.0, 100.0, False), (1030.0, 99.9, True), (1061.0, 99.9, False), (1000.2, 99.9, False)):
            r = pb.measure(self.trade(snaps, [tick(t, px, 1.0, "ASK", 1)]), self.BUY, [])
            self.assertEqual(r["bid_limit"], {"filled": want, "saves": pb.pct(100.1, 100.0)})

    def test_missing_pieces_are_left_out_not_invented(self):
        tr = self.trade([], [], ticks_full=False)
        tr["orders"]["b1"]["t_send"] = None
        r = pb.measure(tr, self.BUY, [self.SELL])
        self.assertFalse({"ask_limit", "bid_limit", "react_sec", "best"} & set(r))
        self.assertEqual([r["buy"][k] for k in ("px_send", "drift", "impact", "top_krw", "spread")], [None] * 5)
        self.assertEqual(r["buy"]["slip"], pb.pct(100.3, 100.1))
        old = pb.measure(self.trade([book(990.0, 100.1, 100.2)], []), self.BUY, [self.SELL])       # 10초 낡은 호가는 '보낸 순간' 이 아니다
        self.assertIsNone(old["buy"]["px_send"])

    def test_shadow_is_paired_by_the_same_poll(self):
        rows = [{"ev": "entry", "m": M, "t": 900.0}, {"ev": "exit", "m": M, "t": 950.0, "pnl_pct": 9.0, "why": "time"}, {"ev": "entry", "m": M, "t": 1000.0},
                {"ev": "exit", "m": "KRW-B", "t": 1010.0, "pnl_pct": 5.0}, {"ev": "exit", "m": M, "t": 1100.0, "pnl_pct": 1.2, "why": "target"}]
        self.assertEqual(pb.shadow_pair(rows, M, 1000.0), {"pnl": 1.2, "why": "target"})
        self.assertIsNone(pb.shadow_pair(rows, M, 1300.0))


class EverySecond(unittest.TestCase):
    """파는 법은 그대로 두고 1초마다 봤다면(quick). 산 값은 100.3, 낸 돈은 100.35, 주문은 1000.4초에 나가 1000.8초에 알았다."""
    X = {"target": 0.02, "stop": 0.02, "hold_sec": 14400, "fade_sec": 600, "fade_min": 0.002, "fade_gap": 0.003}
    BUY = Measure.BUY

    def go(self, px, power=(1000.0, []), every=1.0, first=1001.6, bb=101.5, **over):
        tr = dict({"id": "b1", "x": self.X, "orders": {"b1": {"t_send": 1000.4}}, "snaps": [book(round(first + every * i, 3), p, p + 0.1) for i, p in enumerate(px)]}, **over)
        return pb.quick(tr, self.BUY, [{"bb": bb}] if bb else [], power)

    def net(self, bb):
        return round(100 * (bb * 0.9995 / 100.35 - 1), 4)

    def test_the_top_is_sold_sooner(self):
        path = [100.4] * 8 + [103.0, 102.8, 102.6, 101.5, 101.5]                                  # 5초마다 본 쪽은 101.5 에 팔았다
        self.assertEqual(self.go(path), {"sec": 11.6, "why": "turn", "net": self.net(102.6), "slow": self.net(101.5)})
        self.assertEqual(self.go(path, (1000.0, [(0.0, True)])), {"sec": 13.6, "why": "open", "net": self.net(101.5), "slow": self.net(101.5)})      # 신호가 켜져 있었으면 두었다 → 끝까지 걸리지 않았다: 마지막 값
        self.assertEqual(self.go(path, (1000.0, [(0.0, True), (12.0, False)]))["sec"], 12.6)      # 꺼진 분부터
        self.assertEqual(self.go([98.2, 98.0], bb=97.5), {"sec": 1.6, "why": "stop", "net": self.net(98.2), "slow": self.net(97.5)})
        slow = self.go([100.4] * 8 + [103.0] + [102.6] * 330, (1000.0, [(0.0, True)]))            # 그 뒤로 값을 못 냈다: 힘은 5분까지만 이어진다
        self.assertEqual((slow["sec"], slow["why"]), (300.6, "turn"))
        still = self.go([101.0] * 700, first=1002.0)                                                            # 꼭대기 그대로 10분: 같은 값에 다시 닿아도 처음 닿은 때부터 센다
        self.assertEqual((still["sec"], still["why"]), (602.0, "turn"))

    def test_what_is_looked_at(self):
        path = [100.4, 103.0, 100.4, 100.4, 102.0, 100.4, 100.4] + [100.4] * 9                    # 0.3초마다 읽은 때: 셋에 하나만 본다 → 103 은 못 본다
        self.assertEqual(self.go(path, every=0.3), {"sec": 6.1, "why": "open", "net": self.net(100.4), "slow": self.net(101.5)})
        self.assertEqual(self.go([90.0] * 4 + [100.4], first=999.5, every=0.6)["why"], "open")    # 산 것을 알기 전(1000.8초)과 바로 뒤(1001.3초)의 호가는 보지 않는다

    def test_it_is_left_out_when_it_cannot_be_told(self):
        path = [100.4, 103.0, 101.0]
        self.assertIsNotNone(self.go(path))
        for more in (dict(power=None), dict(bb=None), dict(partial=True), dict(x=None), dict(orders={}), dict(orders={"b1": {"t_send": None}}), dict(snaps=[])):
            self.assertIsNone(self.go(path, **more), more)

    def test_the_strength_is_read_from_the_path_file(self):
        lines = ['{"head": {"t": 1000.0, "t_on": -40.0}}', '{"cuts": [1, 2, 3]}', "[-5.0, 100.0, 100.1]", '{"v": [19.0, 1, 1, 5, 0.9, 0.5, 0.5, 0.5], "mk": null}', '{"v": [79.0], "mk": null}',
                 '{"v": [139.0, 0, 1, 5], "mk": null}', "[150.0, 100.0, 100.1]", "", '{"restart": 1}', '{"sell": {"t": 1160.0}}', '{"v": [199', '{"v": [259.0, 1, 1, 5], "mk": null}']
        self.assertEqual(pb.strength(lines), (1000.0, [(-40.0, True), (19.0, True), (139.0, False), (150.0, False), (259.0, True)]))
        self.assertEqual((pb.strength(['{"head": {"t": 7.0, "t_on": null}}']), pb.strength(lines[1:]), pb.strength([])), ((7.0, []), None, None))

    def test_it_sells_exactly_when_the_live_program_would_if_it_looked_every_second(self):
        """진짜 ob_live 를 1초마다 돌려 판 때 · 까닭 · 값과 맞춘다. 힘은 1분마다 켜졌다 꺼졌다 하고, 값을 못 낸 분도 있다."""
        r, seen = random.Random(5), {}
        for n in range(60):
            with tempfile.TemporaryDirectory() as td, contextlib.redirect_stdout(io.StringIO()), mock.patch.object(os, "fsync", lambda fd: None):
                ex, x = FakeEx(), dict(self.X, stop=0.006, hold_sec=r.choice((90, 700)), fade_sec=r.choice((60, 300)))
                live = ol.LiveTrader(dict(PARAMS, **x), ex, td, notify=lambda t: True, bot_pids=lambda: [], sleep=lambda s: None, version="v")
                px, turns, snaps, on, now = 100.0, [], [], None, 1000.0
                ex.px[M] = 100.1
                live.step(now, quotes(M, 100.0, 100.1), [(M, SC)])
                pos = dict(live.s["pos"][M])
                lines = [json.dumps({"head": {"t": now, "t_on": r.choice((None, 0.0))}})]
                on = json.loads(lines[0])["head"]["t_on"]
                on = None if on is None else now
                while live.s["pos"] and now < 1900:
                    now += 1.0
                    px = round(px * (1 + r.gauss(0, 0.05) / 100), 2)
                    if now % 60 == 30:
                        got = r.random()
                        lines.append(json.dumps({"v": [now - 1000.0] + ([] if got < 0.2 else [int(got < 0.5), 1, 5])}))
                        on = on if got < 0.2 else now if got < 0.5 else None
                    snaps.append(book(now, px, px + 0.1))
                    ex.px[M] = px
                    live.step(now, quotes(M, px, px + 0.1), None, {M} if on is not None and now - on <= ob.STRONG_SEC else set())
                buy, sell = [e for e in pb.read_jsonl(os.path.join(td, ol.LEDGER_NAME)) if e["ev"] in ("buy", "sell")]
                tr = {"id": buy["id"], "x": pos["x"], "orders": {buy["id"]: {"t_send": 1000.0}}, "snaps": snaps + [book(now + 1, 1.0, 1.1)]}
                got = pb.quick(tr, dict(buy, latency_sec=0.0), [sell], pb.strength(lines))
                self.assertEqual((got["sec"], got["why"], got["net"]), (sell["hold_sec"], sell["why"], got["slow"]), n)
                seen[got["why"]] = seen.get(got["why"], 0) + 1
        self.assertTrue(min(seen.get(k, 0) for k in ("turn", "stop", "time")) >= 5, seen)

    HEAD = {"id": "b1", "kind": "buy", "m": M, "t": 1000.0, "from": 0.0, "entry": 100.3, "paid": 100.35, "t_on": None, "again": 1, "at": {"mk": [None, 0.0, 0.0, 1.0]}}

    def widths(self, px, five, signals=(), **over):
        """px = 1002초부터 1초마다의 값, five = 적힌 5초마다의 줄 [(초, 값)], signals = [(초, 켜졌나)] → stops()."""
        rows = sorted([(sec, 1, [sec, bb, bb + 0.1, 1, 1, 1, 1, 0, None]) for sec, bb in five] + [(sec, 0, {"v": [sec, int(on), 1, 5], "mk": None}) for sec, on in signals], key=lambda x: x[:2])
        tr = dict({"id": "b1", "orders": {"b1": {"t_send": 1000.4}}, "snaps": [book(1002.0 + i, p, p + 0.1) for i, p in enumerate(px)]}, **over)
        got, more = (pb.stops(tr, self.BUY, [json.dumps(x) for x in [{"head": self.HEAD}, {"cuts": [0.0, 1.0, 0.0]}] + body]) for body in ([x for _sec, _k, x in rows], tp.with_best([x for _sec, _k, x in rows], 6.0)))
        self.assertEqual(more, got)                                                                        # 줄 끝에 무엇이 더 적혀 있어도 같다
        return got

    def test_every_width_is_seen_every_five_seconds_and_every_second(self):
        """제3세션 12/28 밤 "1초와 5초 호가 감시 차이를 비교한다": 1초에 0.2 씩 내려간다. 산 값 100.3 의 −0.7% = 99.598, −0.8% = 99.498, −1% = 99.297, −1.2% = 99.096, −1.5% = 98.796, −2% = 98.294."""
        px = [100.0 - 0.2 * i for i in range(12)]                                                           # 2초 100.0 … 13초 97.8
        got = self.widths(px, [(5.0, 99.4), (10.0, 98.4), (15.0, 97.4)])
        want = {"s07": (5, 99.4, 5, 99.4), "s08": (5, 99.4, 5, 99.4), "s10": (10, 98.4, 6, 99.2), "s12": (10, 98.4, 7, 99.0), "s15": (10, 98.4, 9, 98.6), "now": (15, 97.4, 11, 98.2), "stage": (5, 99.4, 5, 99.4), "s10be": (10, 98.4, 6, 99.2)}
        self.assertEqual(got, {k: [float(a), self.net(b), float(c), self.net(d)] for k, (a, b, c, d) in want.items()})
        self.assertEqual(list(got), list(op.STOPS))
        got = self.widths(px[:6], [(5.0, 99.4), (10.0, 98.4)])                                             # 5초 쪽이 아직 안 판 것(−2%)은 없고, 1초 쪽이 걸리지 않은 것은 마지막에 본 값(99.0)이다
        self.assertEqual((got["s10"], got["s15"], "now" in got), ([10.0, self.net(98.4), 6.0, self.net(99.2)], [10.0, self.net(98.4), None, self.net(99.0)], False))
        path, five = [100.4] * 8 + [103.0, 102.8, 102.6, 101.5, 101.5], [(5.0, 100.4), (10.0, 103.0), (15.0, 101.5)]
        self.assertEqual(self.widths(path, five)["now"], [15.0, self.net(101.5), 12.0, self.net(102.6)])   # 꺾이면 파는 것도
        self.assertEqual(self.widths(path, five, [(4.0, True), (12.5, False)])["now"], [15.0, self.net(101.5), 13.0, self.net(101.5)])      # 신호가 꺼진 것을 안 때부터
        for more in (dict(partial=True), dict(orders={}), dict(orders={"b1": {"t_send": None}}), dict(snaps=[])):
            self.assertIsNone(self.widths(px, [(5.0, 99.4)], **more), more)
        tr = {"id": "b1", "orders": {"b1": {"t_send": 1000.4}}, "snaps": [book(1002.0, 100.0, 100.1)]}
        self.assertEqual([pb.stops(tr, self.BUY, x) for x in ([], ['{"cuts": [1, 2, 3]}'], ["[5.0, 1, 1]"], ['{"head'])], [None] * 4)

    def test_every_width_against_the_other_calculations(self):
        """5초 쪽은 4시간 기록이 적은 것(ob_paths)과 같고, 1초 쪽의 −2% 는 quick 과, 다른 폭은 '그 폭에 닿은 첫 읽기와 지금처럼 파는 때 가운데 먼저' 와 같다."""
        r, early = random.Random(9), 0
        for n in range(60):
            px, px1, sec, signals, on = 100.3, [], 0, [], None
            while sec < 1500:
                sec += 1
                px = round(px * (1 + r.gauss(0, 0.06) / 100), 2)
                px1.append((sec, px))
                if sec % 60 == 30:
                    signals.append((sec + 0.5, r.random() < 0.5))
            five = [(float(sec), bb) for sec, bb in px1 if sec % 5 == 0]
            seen = [(sec, bb) for sec, bb in px1 if sec >= 2]
            got = self.widths([bb for _sec, bb in seen], five, signals)
            rows = [(sec, 0, {"v": [sec, int(on), 1, 5], "mk": None}) for sec, on in signals] + [(sec, 1, [sec, bb, bb + 0.1, 1, 1, 1, 1, 0, None]) for sec, bb in five]
            paper = op.Trace(dict(self.HEAD))
            for _sec, _k, x in sorted(rows, key=lambda x: x[:2]):
                paper.feed(x)
            self.assertEqual({k: v[:2] for k, v in got.items()}, {k: paper.out[k][::2] for k in op.STOPS if k in paper.out}, n)
            tr = {"id": "b1", "x": self.X, "orders": {"b1": {"t_send": 1000.4}}, "snaps": [book(1000.0 + sec, bb, bb + 0.1) for sec, bb in seen]}
            one = pb.quick(tr, self.BUY, [{"bb": 100.0}], (1000.0, [(sec, on) for sec, on in signals]))
            if "now" in got:
                self.assertEqual(got["now"][2:], [None if one["why"] == "open" else one["sec"], one["net"]], n)
            end = one["sec"] if one["why"] != "open" else 1e9
            for k, width in (("s07", 0.7), ("s08", 0.8), ("s10", 1.0), ("s12", 1.2), ("s15", 1.5)):
                hit = next(((float(sec), bb) for sec, bb in seen if 100 * (bb / 100.3 - 1) <= -width + 1e-7), (1e9, None))
                if k in got:
                    want = [hit[0], self.net(hit[1])] if hit[0] <= end else [end, one["net"]] if end < 1e9 else [None, self.net(seen[-1][1])]
                    self.assertEqual(got[k][2:], want, (n, k))
                    early += got[k][2] is not None and got[k][2] < got[k][0]
        self.assertGreater(early, 60)

    def test_it_is_in_the_report(self):
        row = lambda net, slow, **more: dict({"closed": True, "real": 0.1, "buy": {"after": {}, "drift": None, "impact": None, "spread": None, "wait_send": None, "top_krw": None},
                                              "sell": {"after": {}, "drift": None, "impact": None, "spread": None, "wait_send": None, "top_krw": None}, "quick": {"net": net, "slow": slow}}, **more)
        text = pb.report([row(1.0, 0.5), row(0.7, 0.4), row(0.2, 0.4), row(0.3, 0.3), row(9.0, 9.0, quick=None)], {})
        self.assertIn("  파는 법은 그대로 두고 1초마다 봤다면 +0.550% (4건)\n  그 건들을 5초마다 본 지금 +0.400% (4건)\n  1초마다 본 쪽이 비싸게 판 것 2건 · 싸게 판 것 1건\n", text)
        self.assertNotIn("1초마다", pb.report([row(9.0, 9.0, quick=None)], {}))
        wide = lambda slow, fast: {k: [9.0, slow, 8.0, fast] for k in op.STOPS}
        text = pb.report([row(0.1, 0.1, stops=x) for x in (dict(wide(-1.0, -0.8), s07=[9.0, -0.9, None, -0.5]), wide(-2.0, -2.2), wide(-1.5, -1.8), {k: v for k, v in wide(9.0, 9.0).items() if k != "stage"}, None)], {})
        self.assertIn("\n  손절 폭마다 한 번 평균, 5초 → 1초(3건. 괄호는 1초 쪽이 더 비싸게 · 더 싸게 판 것)\n    −2%(12/28 까지): -1.500% → -1.600% (1 · 2)\n", text)      # 한 폭이라도 없는 것은 뺀다
        self.assertIn("\n    −0.7%: -1.467% → -1.500% (1 · 2)\n    단계별: -1.500% → -1.600% (1 · 2)\n", text)
        self.assertNotIn("손절 폭마다", pb.report([row(0.1, 0.1)], {}))


class WithTheRealTrader(unittest.TestCase):
    """진짜 ob_live 가 쓰는 파일을 진짜 순서로 읽는다."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.live, self.out = Path(self.td.name) / "live", Path(self.td.name) / "probe"
        self.live.mkdir()
        self.old, pb.POST_SEC = pb.POST_SEC, 0
        self.ex, self.q, self.bb, self.ba, self.public, self.urls = FakeEx(), queue.Queue(), 100.0, 100.1, [], []
        self.probe = pb.Probe(self.live, self.out, get=self.get, markets=[M])
        self.watch = pb.Watcher(str(self.live / ol.STATE_NAME), self.q)
        self.ex.on_place = self.placing
        self.tr = ol.LiveTrader(dict(PARAMS), self.ex, str(self.live), notify=lambda t: True, bot_pids=lambda: [], sleep=lambda s: None, version="v")
        self.tr.save()
        self.see()

    def tearDown(self):
        pb.POST_SEC = self.old
        self.td.cleanup()

    def get(self, url):
        self.urls.append(url)
        if "/orderbook" in url:
            t = time.time()
            return [{"market": M, "timestamp": int(t * 1000) - 40, "orderbook_units": [
                {"bid_price": u[0], "bid_size": u[1], "ask_price": u[2], "ask_size": u[3]} for u in book(t, self.bb, self.ba)[2]]}]
        return [] if "cursor" in url else list(reversed(self.public))

    def see(self):
        self.watch.look()
        while not self.q.empty():
            self.probe.on_state(*self.q.get())

    def placing(self, _oid):
        self.placed_at = time.time()
        self.see()                                                                               # 보내기 바로 앞에 저장된 상태가 이미 보여야 한다

    def step(self, bb, ba, px, cands=None):
        self.ex.px[M] = px
        self.probe.poll_book(time.time())
        time.sleep(0.02)                                                                         # 파일 시각은 몇 ms 뒤처진 눈금으로 적힌다
        self.tr.step(time.time(), quotes(M, bb, ba), cands)
        self.see()

    def finish(self):
        for _ in range(3):
            self.probe.fast_until = 0
            self.probe.step(time.time() + 0.01)
        return pb.read_jsonl(self.out / "probe.jsonl")

    def test_one_round_trip(self):
        self.bb, self.ba = 100.1, 100.2                                                          # 신호는 100.1 에 났는데 보낼 때는 100.2
        self.step(100.0, 100.1, 100.3, [(M, SC)])
        self.assertLess(abs(self.probe.trades[0]["orders"][self.probe.trades[0]["id"]]["t_send"] - self.placed_at), 0.05)
        self.assertEqual(self.finish(), [])                                                      # 들고 있는 동안은 적지 않는다
        self.bb, self.ba = 101.7, 101.8
        time.sleep(0.02)
        self.step(101.7, 101.8, 101.6)
        r, = self.finish()
        self.assertEqual((r["buy"]["px_send"], r["buy"]["drift"], r["buy"]["impact"]), (100.2, pb.pct(100.2, 100.1), pb.pct(100.3, 100.2)))
        self.assertEqual((r["why"], r["closed"], r["sell"]["px_send"]), ("target", True, 101.7))
        led = [e for e in pb.read_jsonl(self.live / ol.LEDGER_NAME) if e["ev"] == "sell"]
        self.assertAlmostEqual(r["real"], led[0]["pnl_pct"], places=3)
        raw, = (self.out / "raw").glob("*/*.json.gz")
        with gzip.open(raw, "rt", encoding="utf-8") as f:
            d = json.load(f)
        self.assertEqual((d["row"]["id"], len(d["orders"]), len(d["snaps"][0][2])), (r["id"], 2, 15))
        self.assertEqual(self.probe.trades, [])
        text = pb.report([r], pb.count_fails(led))
        for want in ("끝난 매매 1건", "실제 %+.3f%%" % r["real"], "탈 난 것: 없음"):
            self.assertIn(want, text)

    def test_a_broken_coin_does_not_hide_the_others(self):
        t = int(time.time() * 1000) - 40
        good = lambda m, **more: dict({"market": m, "timestamp": t, "orderbook_units": [{"bid_price": 1.0, "bid_size": 2.0, "ask_price": 3.0, "ask_size": 4.0}]}, **more)
        bad = [good("KRW-A", timestamp=None), good("KRW-B", orderbook_units=[{"bid_price": 1.0, "bid_size": None, "ask_price": 3.0, "ask_size": 4.0}]), good("KRW-C", orderbook_units=None),
               good("KRW-D", orderbook_units=[{"bid_price": 1.0}]), good("KRW-E", orderbook_units=[{"bid_price": "x", "bid_size": 2.0, "ask_price": 3.0, "ask_size": 4.0}]), {}, None]
        self.probe.get = lambda url: bad + [good(M)]
        self.probe.poll_book(time.time())
        self.assertEqual({m: [s[1:] for s in q] for m, q in self.probe.ring.items()}, {M: [[t, [[1.0, 2.0, 3.0, 4.0]]]]})
        self.assertEqual((len(self.probe.lag), self.probe.errors), (1, 0))

    def path_of(self, oid, where):
        """ob_paths 가 적는 파일: 5초마다 본 쪽은 1.5초에 −1.2% 를 읽었다."""
        folder = self.live / "paths" / where
        folder.mkdir(parents=True)
        with (open if where == "open" else gzip.open)(folder / (oid + (".jsonl" if where == "open" else ".jsonl.gz")), "wt", encoding="utf-8") as f:
            f.write(json.dumps({"head": dict(EverySecond.HEAD, t=self.placed_at, entry=100.1, paid=100.1 * 1.0005)}) + "\n[1.5, 98.9, 99.0, 1, 1, 1, 1, 0, null]\n")

    def test_what_was_cleared_by_hand_is_not_compared(self):
        """사람이 앱에서 정리한 것은 1초 호가가 거기서 끊기는데 5초 쪽은 4시간을 이어 간다: 견주면 1초 쪽만 못 본 것이 된다."""
        self.step(100.0, 100.1, 100.1, [(M, SC)])
        self.path_of(self.probe.trades[0]["id"], "open")
        self.probe.trades[0]["snaps"].append(book(time.time() + 1.0, 100.0, 100.1))
        self.tr.s["pos"].clear()
        self.tr.save()
        self.see()
        r, = self.finish()
        self.assertFalse({"quick", "stops"} & set(r))
        self.assertNotIn("failed", r)

    def test_every_second_is_added_when_the_path_is_there(self):
        """ob_paths 가 적고 있는 파일(open)이나 눌러 담은 것(raw)이 있을 때만 quick · stops 가 붙는다. 다른 값은 그대로다."""
        rows = {}
        for where in (None, "open", "raw/20260101"):
            self.step(100.0, 100.1, 100.1, [(M, SC)])
            oid = self.probe.trades[0]["id"]
            if where:
                self.path_of(oid, where)
            for tr in self.probe.trades:
                tr["snaps"] = [s for s in tr["snaps"] if s[0] <= time.time()]
            self.probe.trades[0]["snaps"].append(book(time.time() + 1.0, 101.9, 102.0))                 # 그사이 1초 호가: +1% 위에 닿았다
            self.step(101.7, 101.8, 101.6)
            rows[where] = self.finish()[-1]
        self.assertFalse({"quick", "stops"} & set(rows[None]))
        net = lambda bb: round(100 * (bb * 0.9995 / (100.1 * 1.0005) - 1), 4)
        for where in ("open", "raw/20260101"):
            q = rows[where]["quick"]
            self.assertEqual((q["why"], q["net"], q["slow"]), ("target", round(100 * (101.9 * 0.9995 / (100.1 * 1.0005) - 1), 4), round(100 * (101.7 * 0.9995 / (100.1 * 1.0005) - 1), 4)))
            self.assertEqual(rows[where]["stops"], {k: [1.5, net(98.9), None, net(101.9)] for k in ("s10", "s08", "s07", "stage", "s10be")})      # 아직 팔지 않은 폭은 없다
            self.assertEqual(set(rows[where]) - {"quick", "stops"}, set(rows[None]))

    def test_a_refused_buy_is_written_with_its_reason(self):
        self.ex.fail = "reject"
        self.step(100.0, 100.1, 100.1, [(M, SC)])
        r, = self.finish()
        self.assertEqual(r["failed"], "rejected")
        self.assertIn("insufficient_funds", r["error"])
        self.assertIn("거절 1", pb.report([r], pb.count_fails(pb.read_jsonl(self.live / ol.LEDGER_NAME))))

    def test_an_unknown_order_is_followed_until_it_settles(self):
        self.ex.fail = "timeout_after"
        self.step(100.0, 100.1, 100.1, [(M, SC)])
        self.assertEqual((self.finish(), len(self.probe.trades)), ([], 1))
        self.step(100.0, 100.1, 100.1)                                                           # 조회로 확인됨
        self.assertIsNone(self.probe.trades[0]["t_end"])

    def test_started_while_holding(self):
        self.step(100.0, 100.1, 100.1, [(M, SC)])
        self.probe = pb.Probe(self.live, self.out, get=self.get, markets=[M])
        self.watch.last = None
        self.see()
        self.assertEqual([(t["partial"], t["t_end"]) for t in self.probe.trades], [(True, None)])
        self.step(101.7, 101.8, 101.7)
        r, = self.finish()
        self.assertEqual((r["partial"], r["why"], r["buy"]["px_send"]), (True, "target", None))

    def test_too_many_requests_makes_it_rest(self):
        def busy(url):
            self.urls.append(url)
            raise urllib.error.HTTPError(url, 429, "too many", {}, None)
        self.probe.get, self.urls = busy, []
        now = time.time()
        for i in range(50):
            self.probe.step(now + i)
        self.assertEqual(len(self.urls), 1)
        self.probe.step(now + 61)
        self.assertEqual(len(self.urls), 2)


class PublicData(unittest.TestCase):
    """공개 시세: 하루를 넘긴 체결, 없어진 종목."""

    def probe(self, get, markets):
        return pb.Probe("/nowhere", "/nowhere", get=get, markets=markets)

    def test_a_trade_across_nine_in_the_morning_gets_all_its_ticks(self):
        """업비트의 체결 조회는 하루(UTC) 안에서만 뒤로 간다(2026-12-26 BTC 로 확인): 그날 것이 끝나면 빈 답 → days_ago 로 하루 앞을 묻는다."""
        day = 86400.0 * 20000
        ticks = [{"timestamp": int((day - 3600 + i * 10) * 1000), "trade_price": 100.0, "trade_volume": 1.0, "ask_bid": "BID", "sequential_id": 1000 + i} for i in range(720)]
        urls = []

        def get(url):
            urls.append(url)
            ago = 1 if "days_ago=1" in url else 0
            cur = int(url.split("cursor=")[1]) if "cursor=" in url else 10 ** 9
            mine = [k for k in ticks if (k["timestamp"] / 1000.0 < day) == bool(ago) and k["sequential_id"] < cur]
            return list(reversed(mine))[:200]
        pr = self.probe(get, [M])
        pr.start("b1", M, {"side": "bid", "t_sig": day - 1800, "t_send": day - 1800, "info": {}})
        tr = pr.trades[0]
        tr["t_end"] = day + 1800
        for _ in range(20):
            if pr.pull_ticks(tr, 0.0):
                break
        self.assertTrue(tr["ticks_full"])
        got = [k[0] for k in tr["ticks"]]
        self.assertEqual((got[0], got[-1], len(got)), (day - 1800 - pb.PRE_SEC, day + 1800 + pb.POST_SEC, (3600 + pb.PRE_SEC + pb.POST_SEC) // 10 + 1))
        self.assertEqual(got, sorted(got))
        ticks[:] = [k for k in ticks if k["timestamp"] / 1000.0 < day]                      # 09:00 직전에 끝났고, 오늘은 아직 체결이 없다
        pr.start("b2", M, {"side": "bid", "t_sig": day - 600, "t_send": day - 600, "info": {}})
        tr = pr.trades[1]
        tr["t_end"] = day - 100
        while not pr.pull_ticks(tr, 0.0):
            pass
        self.assertEqual((tr["ticks_full"], tr["ticks"][0][0], tr["ticks"][-1][0]), (True, day - 600 - pb.PRE_SEC, day - 10))

    def test_a_delisted_coin_does_not_blind_the_probe_and_a_new_one_is_followed(self):
        def get(url):
            if "/market/all" in url:
                return [{"market": M}, {"market": "KRW-NEW"}]
            asked = url.split("markets=")[1].split("&")[0].split(",")
            if "KRW-GONE" in asked:
                raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
            return [{"market": m, "timestamp": 0, "orderbook_units": [{"bid_price": 1.0, "bid_size": 1.0, "ask_price": 1.1, "ask_size": 1.0}]} for m in asked]
        pr = self.probe(get, [M, "KRW-GONE"])
        for i in range(4):
            pr.step(1000.0 + 3 * i)
        self.assertEqual((pr.markets, len(pr.ring[M]) > 0, pr.errors), ([M], True, 1))
        pr.start("b1", "KRW-NEW", {"side": "bid", "t_sig": 1012.0, "t_send": 1012.0, "info": {}})
        pr.step(1015.0)
        self.assertEqual((pr.markets, len(pr.trades[0]["snaps"])), ([M, "KRW-NEW"], 1))

    def test_it_follows_the_coins_that_fit_right_now(self):
        """전 종목을 1초마다 읽을 수는 없다 → 지금 살 수 있는 종목(ob_pilot 이 1분마다 적는 near)과 산 종목만."""
        with tempfile.TemporaryDirectory() as td:
            def near(names):
                with open(os.path.join(td, ob.STATE_FMT % "taker"), "w", encoding="utf-8") as f:
                    json.dump({"near": names}, f)
            pr = pb.Probe(td, td, get=lambda u: [], markets=[M, "KRW-OLD"])
            pr.follow(1000.0)                                                                # 아직 상태가 없으면 보던 것을 그대로
            near(None)
            pr.follow(1060.0)                                                                # 막 켜서 아직 모를 때도
            near([])
            pr.follow(1120.0)
            self.assertEqual(pr.markets, [M, "KRW-OLD"])
            pr.ring[M].append("앞의 호가")
            pr.trades = [{"m": "KRW-HELD"}]
            near([M, "KRW-NEW"])
            pr.follow(1180.0)
            self.assertEqual((pr.markets, sorted(pr.ring), list(pr.ring[M])), (sorted([M, "KRW-HELD", "KRW-NEW"]), sorted([M, "KRW-HELD", "KRW-NEW"]), ["앞의 호가"]))
            near(["KRW-NEW"])
            pr.follow(1780.0)
            self.assertIn(M, pr.markets)                                                     # 들락날락하는 종목은 10분 더 읽는다
            pr.follow(1781.0)
            self.assertEqual(pr.markets, ["KRW-HELD", "KRW-NEW"])


class Flow(unittest.TestCase):
    """4시간 따라간 것(ob_paths 의 whatif.jsonl)마다 그동안의 체결을 5초마다로 모은다."""
    DAY = 86400.0 * 20000                                                                    # 09:00 KST

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.live, self.out = Path(self.td.name) / "live", Path(self.td.name) / "probe"
        (self.live / "paths").mkdir(parents=True)
        self.out.mkdir()
        self.t0, self.now, self.urls, self.fail = self.DAY - 7200, self.DAY + 7260, [], None    # 산 뒤 두 시간에 날이 바뀐다
        self.ticks = [self.tick(self.t0 + 10 * i, 1.0 + i % 3, "BID" if i % 2 else "ASK") for i in range(-300, 1447)]

    def tearDown(self):
        self.td.cleanup()

    def tick(self, t, vol, side):
        return {"timestamp": int(t * 1000), "trade_price": 100.0, "trade_volume": vol, "ask_bid": side, "sequential_id": int(t * 1000)}

    def get(self, url):
        if "/orderbook" in url:
            return []
        self.urls.append((self.now, url))
        if self.fail:
            raise self.fail
        ago = int(url.split("days_ago=")[1][0]) if "days_ago=" in url else 0
        cur = int(url.split("cursor=")[1]) if "cursor=" in url else 1 << 62
        return [k for k in reversed(self.ticks) if k["timestamp"] // 86400000 == 20000 - ago and k["sequential_id"] < cur][:200]

    def followed(self, *ids, t=None):
        with open(self.live / "paths" / "whatif.jsonl", "a", encoding="utf-8") as f:
            for i in ids:
                f.write(json.dumps({"id": i, "kind": "signal", "m": M, "t": self.t0 if t is None else t, "out": {}}) + "\n")

    def probe(self):
        return pb.Probe(self.live, self.out, get=self.get, markets=[M])

    def go(self, pr, sec=20.0):
        end = self.now + sec
        while self.now < end:
            pr.step(self.now)
            self.now = round(self.now + 0.05, 2)

    def got(self, i, day="20241003"):
        with gzip.open(self.out / "flow" / day / (i + ".json.gz"), "rt", encoding="utf-8") as f:
            return json.load(f)

    def test_who_bought_and_who_sold_every_five_seconds(self):
        self.ticks += [self.tick(self.t0 + 1, 5.0, "BID"), self.tick(self.t0 + 3, 2.0, "BID"), self.tick(self.t0 + 4.9, 7.0, "ASK")]
        self.ticks.sort(key=lambda k: k["timestamp"])
        self.followed("b1")
        self.go(self.probe())
        got = self.got("b1")
        self.assertEqual((got["id"], got["m"], got["t"], got["full"], got["bin_sec"]), ("b1", M, self.t0, True, 5))
        want = {2 * i: [100 * (1 + i % 3) * (i % 2), 100 * (1 + i % 3) * (1 - i % 2), i % 2, 1 - i % 2, 100 * (1 + i % 3) * (i % 2), 100 * (1 + i % 3) * (1 - i % 2)] for i in range(-180, 1441)}
        want[0] = [700, 800, 2, 2, 500, 700]                                                 # 0초: 판 쪽 100원, 1초 · 3초: 산 쪽 500 · 200, 4.9초: 판 쪽 700
        self.assertTrue([b[0] for b in got["bins"]] == sorted(want))                         # 산 때의 30분 앞부터 4시간 뒤까지, 날이 바뀐 앞의 것도
        self.assertEqual([b for b in got["bins"] if b[1:] != want[b[0]]][:3], [])
        times = [t for t, _u in self.urls]
        self.assertGreaterEqual(min(b - a for a, b in zip(times, times[1:])), pb.FLOW_GAP - 1e-6)
        self.assertLessEqual(len(times), 12)
        n = len(times)
        self.go(self.probe())                                                                # 다시 띄워도 이미 모은 것은 또 받지 않는다
        self.assertEqual(len(self.urls), n)

    def test_only_what_ended_within_a_day_and_only_whole_lines(self):
        self.followed("old", t=self.now - 86400 - 14401)
        self.followed("b1")
        pr = self.probe()
        with open(self.live / "paths" / "whatif.jsonl", "a", encoding="utf-8") as f:
            f.write('{"id": "b2", "m": "%s", ' % M)                                          # 아직 적는 중이다
        self.go(pr)
        self.assertEqual(sorted(p.name for p in self.out.rglob("flow/*/*")), ["b1.json.gz"])
        with open(self.live / "paths" / "whatif.jsonl", "a", encoding="utf-8") as f:
            f.write('"t": %r}\n' % self.t0)
        self.go(pr, 100)
        self.assertEqual(sorted(p.name for p in self.out.rglob("flow/*/*")), ["b1.json.gz", "b2.json.gz"])

    def test_a_long_list_is_read_only_near_its_end(self):
        self.followed(*("x%05d" % i for i in range(30000)))                                  # 2.6MB
        pr = self.probe()
        pr.step(self.now)
        self.assertTrue(20000 < len(pr.jobs) < 28000)
        self.assertEqual(pr.jobs[-1]["id"], "x29999")

    def test_a_busy_exchange_makes_it_rest_and_go_on(self):
        self.followed("b1")
        pr = self.probe()
        self.go(pr, 1.2)
        self.fail = urllib.error.HTTPError("u", 429, "Too Many Requests", {}, None)
        self.go(pr, 1.0)
        n, at, self.fail = len(self.urls), self.urls[-1][0], None
        self.go(pr, 90)
        self.assertGreaterEqual(self.urls[n][0] - at, 60)
        self.assertEqual((self.got("b1")["full"], len(self.got("b1")["bins"])), (True, 1621))

    def test_a_delisted_coin_a_full_disk_and_an_odd_answer(self):
        self.followed("b1")
        pr = self.probe()
        self.go(pr, 1.2)
        self.fail = urllib.error.HTTPError("u", 404, "Not Found", {}, None)
        self.go(pr, 5.0)
        self.assertFalse(self.got("b1")["full"])                                             # 받은 데까지만
        self.fail = None
        with mock.patch.object(pb.shutil, "disk_usage", lambda p: mock.Mock(free=5e8)):
            self.followed("b2")
            self.go(pr, 100)
        self.assertIsNone(pr.job)
        self.assertFalse(self.out.joinpath("flow", "20241003", "b2.json.gz").exists())
        self.followed("b3")
        self.ticks[-1]["trade_price"] = None
        with mock.patch("builtins.print") as said:
            self.go(pr, 70)
        self.assertTrue(any("체결을 모으지 못함" in str(c) for c in said.call_args_list))
        self.assertGreater(pr.next_book, self.now - 5)                                       # 호가는 이어서 읽는다

    def test_a_trade_always_comes_first(self):
        self.followed("b1")
        pr = self.probe()
        pr.fast_until = self.now + 30                                                        # 주문이 오가는 중이다
        self.go(pr, 29)
        self.assertEqual(self.urls, [])
        self.go(pr, 5)
        self.assertGreater(len(self.urls), 0)

    # ---------------------------------------------------------------- 떨어진 까닭까지 보고 손절했으면(ob_cause.py) · 흐름을 보고 사고팔았으면(ob_tide.py)
    def path_of(self, i, seed, **more):
        """ob_paths 가 눌러 담아 둔 4시간 → 그 줄들."""
        s = tc.story(random.Random(seed))
        s["head"].update(id=i, t=self.t0, **more)
        lines, day = tf.sized(random.Random(seed), tc.raw(s["head"], s["body"])), self.live / "paths" / "raw" / "20241003"
        day.mkdir(parents=True, exist_ok=True)
        with gzip.open(day / (i + ".jsonl.gz"), "wt", encoding="utf-8") as f:
            f.writelines(lines)
        return lines

    def causes(self):
        return self.rows(oc.ROWS)

    def rows(self, name):
        path = self.out / name
        return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []

    def tide(self, lines, i, full=True, x=ot):
        """그 신호의 줄들과 모아 둔 체결로 한 번에 셈한 것(ob_tide · ob_front)."""
        return [r for r in x.walk(lines, ot.Tape(self.got(i)["bins"], full)) if r][-1]

    def test_the_cause_is_worked_out_from_the_kept_book_and_the_trades(self):
        lines = {i: self.path_of(i, seed) for i, seed in (("b1", 3), ("b2", 4))}
        self.path_of("late", 5, skip=1)
        self.followed("b1", "late", "없는 것", "b2")
        self.go(self.probe(), 60)
        self.assertEqual(sorted(p.name[:-8] for p in self.out.rglob("flow/*/*")), sorted(["b1", "late", "없는 것", "b2"]))
        self.assertEqual(self.causes(), [tc.last(lines[i], oc.Flow(self.got(i)["bins"], True)) for i in ("b1", "b2")])      # 거른 신호와, 4시간을 적어 둔 것이 없는 신호에는 없다
        self.assertEqual([(r["id"], r["flow"]) for r in self.causes()], [("b1", 1), ("b2", 1)])
        self.assertEqual(self.rows(ot.ROWS), [self.tide(lines[i], i) for i in ("b1", "b2")])
        self.assertEqual(self.rows(fr.ROWS), [self.tide(lines[i], i, x=fr) for i in ("b1", "b2")])
        self.assertTrue(any(None not in r["x"].values() for r in self.rows(fr.ROWS)))
        self.go(self.probe(), 60)                                                            # 다시 띄워도 또 적지 않는다
        self.assertEqual((len(self.causes()), len(self.rows(ot.ROWS)), len(self.rows(fr.ROWS))), (2, 2, 2))

    def test_it_is_done_in_small_pieces_between_the_quotes(self):
        self.path_of("b1", 3)
        self.path_of("b2", 4)
        self.followed("b1", "b2")
        pr, clock, seen, did = self.probe(), iter(0.01 * i for i in range(10 ** 7)), [], pb.Probe.chore

        def chore(me, now):
            had = did(me, now)
            seen.append((now, had, len(self.urls)))
            return had
        with mock.patch.object(pb.Probe, "chore", chore), mock.patch.object(pb.time, "perf_counter", lambda: next(clock)):      # 볼 때마다 0.01초가 간 셈: 한 번에 네 조각쯤
            self.go(pr, 60)
        busy = [now for now, had, _n in seen if had]
        self.assertGreater(len(busy), 40)
        self.assertEqual({b[2] - a[2] for a, b in zip(seen, seen[1:]) if a[1]}, {0})          # 셈하는 동안에는 체결을 더 받지 않는다(다음 것의 체결이 남아 있어도)
        self.assertEqual((len(self.causes()), len(self.rows(ot.ROWS))), (2, 2))
        self.assertGreater(pr.next_book, self.now - 5)                                       # 호가는 이어서 읽는다

    def kept(self, i, seed, t=None, full=True):
        """앞의 판이 이미 모아 둔 체결과 4시간 → 그 줄들."""
        lines, day = self.path_of(i, seed), self.out / "flow" / "20241003"
        day.mkdir(parents=True, exist_ok=True)
        with gzip.open(day / (i + ".json.gz"), "wt", encoding="utf-8") as f:
            json.dump({"id": i, "m": M, "t": self.t0 if t is None else t, "full": full, "bin_sec": 5, "bins": [[k, 100, 50 * (k % 7), 1, 1, 0, 0] for k in range(-360, 2880)]}, f)
        return lines

    def test_what_was_kept_before_is_worked_out_slowly(self):
        """이 셈이 생기기 앞에 모아 둔 것: 할 일이 없는 틈에 1초에 한 번씩만. 이미 적힌 것 · 거른 것 · START(맨 앞 호가는 FROM) 앞에 산 것은 하지 않는다."""
        with mock.patch.object(op, "START", self.t0 - 100.0), mock.patch.object(fr, "FROM", self.t0 - 50.0):
            lines = {i: self.kept(i, seed, full=i != "k3") for i, seed in (("k1", 3), ("k2", 4), ("k3", 5), ("done", 6))}
            self.kept("앞", 7, t=self.t0 - 101.0)
            lines["사이"] = self.kept("사이", 8, t=self.t0 - 75.0)
            (self.out / "flow" / "20241003" / "깨진 것.json.gz").write_bytes(b"x")
            for x in (ot, fr):
                ob.append_lines(self.out / x.ROWS, [{"id": "done", "t": self.t0}, {"odd": 1}])
            pr, clock, seen, did = self.probe(), iter(0.01 * i for i in range(10 ** 7)), [], pb.Probe.work

            def work(me, todo):
                seen.append((self.now, todo is me.old, len(todo)))
                return did(me, todo)
            with mock.patch.object(pb.Probe, "work", work), mock.patch.object(pb.time, "perf_counter", lambda: next(clock)), mock.patch("builtins.print") as said:      # 볼 때마다 0.01초가 간 셈
                self.go(pr, 100)
            slow = [now for now, old, n in seen if old and n]
            self.assertEqual({round(b - a, 2) for a, b in zip(slow, slow[1:])}, {1.0})
            self.assertGreater(len(slow), 30)
            self.assertEqual(self.rows(ot.ROWS)[2:], [self.tide(lines[i], i, i != "k3") for i in ("k1", "k2", "k3", "사이")])
            self.assertEqual(self.rows(fr.ROWS)[2:], [self.tide(lines[i], i, i != "k3", fr) for i in ("k1", "k2", "k3")])
            self.assertEqual((len(pr.old), self.causes(), self.urls), (0, [], []))
            self.assertEqual(sum("까닭 · 흐름을 셈하지 못함" in str(c) for c in said.call_args_list), 2)      # 깨진 것 하나(두 셈에서 한 번씩). 나머지는 이어서 한다
            with mock.patch("builtins.print"):
                self.go(self.probe(), 20)                                                    # 다시 띄워도 또 적지 않는다
            self.assertEqual((len(self.rows(ot.ROWS)), len(self.rows(fr.ROWS))), (6, 5))

    def test_what_is_new_comes_before_what_was_kept(self):
        with mock.patch.object(op, "START", self.t0 - 100.0):
            for i, seed in (("k1", 3), ("k2", 4)):
                self.kept(i, seed)
            self.path_of("new", 5)
            self.followed("new")
            clock, did, busy = iter(0.01 * i for i in range(10 ** 7)), pb.Probe.work, []

            def work(me, todo):
                busy.append((todo is me.old, me.job is not None))
                return did(me, todo)
            with mock.patch.object(pb.Probe, "work", work), mock.patch.object(pb.time, "perf_counter", lambda: next(clock)):
                self.go(self.probe(), 100)
        self.assertNotIn((True, True), busy)                                                 # 체결을 받는 동안에는 밀린 것을 하지 않는다
        self.assertEqual([r["id"] for r in self.rows(ot.ROWS)], ["new", "k1", "k2"])         # 켠 뒤에 받은 것을 밀린 것으로 또 셈하지 않는다
        self.assertEqual([r["id"] for r in self.causes()], ["new"])

    def test_one_failure_does_not_stop_the_others(self):
        self.path_of("b1", 3)
        self.path_of("b2", 4)
        self.followed("b1", "b2")
        walk = oc.walk
        with mock.patch.object(oc, "walk", lambda lines, flow: iter([None, 1 / 0]) if '"b1"' in lines[0] else walk(lines, flow)), mock.patch("builtins.print") as said:
            self.go(self.probe(), 60)
        self.assertEqual([[r["id"] for r in self.rows(x.ROWS)] for x in (oc, ot, fr)], [["b2"], ["b1", "b2"], ["b1", "b2"]])
        self.assertEqual(sum("까닭 · 흐름을 셈하지 못함: ZeroDivisionError" in str(c) for c in said.call_args_list), 1)
        pr, did = self.probe(), []
        pr.chores.extend(((1 / 0 for _ in range(1)), (did.append(1) for _ in range(1))))     # 둘이 함께 밀려 있어도
        with mock.patch("builtins.print"):
            self.assertTrue(pr.chore(self.now))
        self.assertEqual((did, len(pr.chores), pr.chore(self.now)), ([1], 0, False))

    def test_it_waits_while_an_order_is_watched_closely(self):
        """주문 직후에는 0.3초마다 호가를 읽는다. 그때는 셈하지 않는다."""
        pr, did = self.probe(), []
        pr.chores.append(did.append(1) for _ in range(1))
        pr.fast_until = self.now + 20
        self.go(pr, 15)
        self.assertEqual(did, [])
        self.go(pr, 10)
        self.assertEqual(did, [1])

    def test_trades_that_were_not_all_received_are_marked(self):
        lines = self.path_of("b1", 3)
        self.followed("b1")
        with mock.patch.object(pb, "FLOW_PAGES", 1):
            self.go(self.probe(), 10)
        self.assertFalse(self.got("b1")["full"])
        self.assertEqual(self.causes(), [tc.last(lines, oc.Flow(self.got("b1")["bins"], False))])
        self.assertEqual((self.causes()[0]["flow"], self.rows(ot.ROWS), self.rows(fr.ROWS)), (0, [self.tide(lines, "b1", False)], [self.tide(lines, "b1", False, fr)]))

    def test_the_morning_lines_are_written_just_before_nine(self):
        day = self.DAY + 86400
        rows = [tc.one(i, t=self.DAY + 600.0 * i, cut=-0.7, signs=("bid",), stall=(20.0, -0.4), turn=[1, []]) for i in range(3)]
        ob.append_lines(self.out / oc.ROWS, rows)
        ob.append_lines(self.out / ot.ROWS, [tt.one(i, t=self.DAY + 600.0 * i, a=0.1) for i in range(2)])
        ob.append_lines(self.out / fr.ROWS, [tf.one(i, t=self.DAY + 600.0 * i) for i in range(4)])
        with contextlib.ExitStack() as stack:                # 이 시험의 날은 2024년이다
            stack.enter_context(mock.patch.object(op, "START", self.DAY))
            for x in (oc.Table, oc.Soon, oc.Before, oc.Choice, oc.Clue):
                stack.enter_context(mock.patch.object(x.__init__, "__defaults__", (0.0, 1e18, False)))
            stack.enter_context(mock.patch.object(fr.Front.__init__, "__defaults__", (0.0, 1e18)))
            pr, self.now = self.probe(), day - pb.TELL_SEC - 5
            self.go(pr, 4)
            self.assertEqual((op.cause_lines(self.out, day + 3), (self.out / oc.TEXT).exists()), ([], False))
            self.go(pr, 5)
            sums = [x(day) for x in oc.PARTS]
            for r in rows:
                for x in sums:
                    x.add(r)
            lines = [line for x in sums for line in x.lines()]
            self.assertEqual(([x.n for x in sums], [x[0] for x in lines]), ([3] * 6, list("▶··▶··▶·▶·▶··▶··")))
            more = op.cause_lines(self.out, day + 3)[len(lines):]                            # 그 뒤에 흐름 쪽의 줄과, 맨 앞 호가의 한 줄이 이어진다
            self.assertIn("살 때 이미 힘이 빠지고 있었나", more[-1])
            self.assertIn("신호 4번", more[-1])
            self.assertEqual(([x[0] for x in more], "(참고 — 규칙을 정하기 앞의 것을 되짚은 것) 흐름(체결 · 호가)을 보고 사고팔면" in more[0], "신호 2번" in more[0]), (list("▶···▶"), True, True))
            lines += more
            self.assertEqual(op.cause_lines(self.out, day + 3), lines)
            ob.append_lines(self.out / oc.ROWS, [tc.one(9, t=self.DAY)])
            self.go(pr, 60)                                                                  # 하루에 한 번만 적는다
            self.assertEqual(op.cause_lines(self.out, day + 3), lines)
            self.assertEqual(op.cause_lines(self.out, day + 86400), ["▶ 떨어진 까닭까지 보고 손절하면: 탐지기가 오늘 것을 적지 못했다"])

    def test_old_ones_are_removed(self):
        for name, days in (("raw", (30, 31)), ("flow", (90, 91))):
            for d in days:
                (self.out / name / ob.utc_day(self.now - d * 86400).replace("-", "")).mkdir(parents=True)
        self.probe().prune(self.now)
        self.assertEqual([[p.name for p in (self.out / name).iterdir()] for name in ("raw", "flow")],
                         [[ob.utc_day(self.now - d * 86400).replace("-", "")] for d in (30, 90)])


class CannotOrder(unittest.TestCase):
    def test_no_keys_and_no_order_calls(self):
        src = (ROOT / "scalp" / "pilot" / "ob_probe.py").read_text(encoding="utf-8")
        for bad in ("h3_executor", "import ob_live", "ACCESS_KEY", "SECRET_KEY", ".env\"", "/orders", "POST\"", ".place("):
            self.assertNotIn(bad, src)
        unit = (ROOT / "scalp" / "pilot" / "ob-probe.service").read_text(encoding="utf-8").splitlines()
        for want in ("InaccessiblePaths=-/home/ubuntu/bot/.env", "ReadOnlyPaths=/home/ubuntu/ob_pilot_state", "User=ubuntu",
                     "Environment=OB_PROBE_DIR=/home/ubuntu/ob_probe_state"):
            self.assertIn(want, unit)

    def test_thin_and_tick_size(self):
        snaps = [book(t, 100.0, 100.1) for t in (0.0, 100.0, 200.0)]
        self.assertEqual([len(s[2]) for s in pb.thin(snaps, [95.0])], [5, 15, 5])
        self.assertAlmostEqual(pb.tick_size(snaps), 0.1, places=6)
        self.assertEqual(os.path.basename(ob.LEDGER_FMT % "taker"), "ledger_shadow_taker.jsonl")


if __name__ == "__main__":
    unittest.main()
