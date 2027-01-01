# -*- coding: utf-8 -*-
"""ob_pilot(호가 점수 소액 시범의 그림자 실행기) 검사 — 값, 순위 · 점수, 가상 매매(taker · maker · 나옴), 한도, 설정, 주문 코드가 없음."""
import gzip
import io
import json
import os
import random
import sys
import tempfile
import time
import unittest
import urllib.error
from contextlib import redirect_stdout
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "scalp", "pilot")
sys.path.insert(0, SRC)
import ob_pilot as ob  # noqa: E402


def units(bb, ba, bid_sizes, ask_sizes, tick=1.0):
    n = max(len(bid_sizes), len(ask_sizes))
    return [{"bid_price": bb - i * tick, "ask_price": ba + i * tick,
             "bid_size": bid_sizes[i] if i < len(bid_sizes) else 0.0, "ask_size": ask_sizes[i] if i < len(ask_sizes) else 0.0} for i in range(n)]


def quote(bb, ba, bid=10.0, ask=10.0, trade_price=None, trade_ts=None, acc=None, value24=None):
    """매수 · 매도 15단에 고르게 bid · ask 수량."""
    return {"units": units(bb, ba, [bid] * 15, [ask] * 15), "trade_price": trade_price, "trade_ts": trade_ts, "acc": acc, "value24": value24}


GONE = object()


def broken(us, key, value, level=0):
    """호가 단들에서 한 칸만 value 로(GONE 이면 칸이 없다)."""
    us = [dict(u) for u in us]
    if value is GONE:
        del us[level][key]
    else:
        us[level][key] = value
    return us


# 순위가 손으로 셈하기 쉬운 설정: 순위(bid_chg) = (v + 1) / 2, 순위(share5) = v
MC = {"bid_chg_q": [-1.0, 1.0], "ask_chg_q": [-1.0, 1.0], "share5_q": [0.0, 1.0], "score_cuts": [0.4, 0.9], "busy_cut": 1000.0}
PARAMS = dict(ob.DEFAULTS, window_sec=60, gap_tol_sec=10, poll_sec=5, hold_sec=300, maker_wait_sec=20,
              max_open=3, max_entries_per_day=60, loss_cap_krw=30000, daily_loss_cap_krw=30000,          # 매매 검사는 한도를 넉넉히 두고, 한도는 따로 본다
              max_spread_pct=5.0)                                                                            # 검사 호가(100 / 101)는 호가 차이가 1% 다


def warm(pilot, markets, t0=0.0, bid0=10.0, ask0=10.0, acc0=0.0):
    """t0 부터 window(60초)의 직전까지 5초마다 평범한 호가를 넣는다. 첫 읽기(t0)의 분 판단은 표본이 없어 아무것도 하지 않는다."""
    t = t0
    while t < t0 + 60:
        ev, _ = pilot.on_poll(t, {m: quote(100.0, 101.0, bid0, ask0, acc=acc0) for m in markets})
        assert ev == []
        t += 5
    return t


class Values(unittest.TestCase):
    def test_book_sums_by_size_and_by_krw(self):
        u = units(100.0, 101.0, [1, 2, 3], [4, 5, 6])
        self.assertEqual(ob.book_sums(u, 15, 2, "size"), (6.0, 15.0, 3.0, 9.0, 100.0, 101.0))               # 단이 모자라면 있는 만큼
        b, a, b2, a2, bb, ba = ob.book_sums(u, 2, 1, "krw")
        self.assertAlmostEqual(b, 100 * 1 + 99 * 2)
        self.assertAlmostEqual(a, 101 * 4 + 102 * 5)
        self.assertAlmostEqual(b2, 100.0)
        self.assertAlmostEqual(a2, 404.0)
        self.assertIsNone(ob.book_sums([], 15, 5, "size"))

    def test_a_broken_value_is_no_value(self):
        nan, inf = float("nan"), float("inf")
        for v, want in ((3, 3.0), ("2.5", 2.5), (0, 0.0), (None, None), ("x", None), ([1], None), (-0.1, None), (nan, None), (inf, None), (-inf, None), (10 ** 400, None)):
            self.assertEqual(ob.number(v), want, v)
        self.assertEqual([ob.best_price(units(*x, [1], [1])) for x in ((100, 101.0), (0.0, 101.0), (100.0, 0.0))], [(100.0, 101.0), (0.0, 101.0), (100.0, 0.0)])
        for u in (None, [], {}, "x", [None], [{}]):
            self.assertEqual((ob.best_price(u), ob.book_sums(u, 15, 5, "size")), (None, None), u)
        for unit in ("size", "krw"):
            good = ob.book_sums(units(100.0, 101.0, [1.0] * 15, [2.0] * 15), 9, 5, unit)
            for key in ("bid_price", "bid_size", "ask_price", "ask_size"):
                for v in (None, "x", -1.0, nan, inf, GONE):
                    for level in (0, 8, 9):
                        u = broken(units(100.0, 101.0, [1.0] * 15, [2.0] * 15), key, v, level)
                        self.assertEqual(ob.book_sums(u, 9, 5, unit), good if level == 9 else None, (unit, key, v, level))      # 더하지 않는 단은 보지 않는다
                        self.assertEqual(ob.best_price(u), None if level == 0 and key.endswith("price") else (100.0, 101.0), (key, v, level))

    def test_features_need_a_sample_from_one_window_ago(self):
        s = ob.Series(200)
        s.add(0.0, (100.0, 200.0, 30.0, 10.0, 99.0, 100.0), 1000.0)
        self.assertIsNone(s.features(0.0, 60, 10))                                                        # 30분(여기서는 60초) 전 표본이 없다
        s.add(60.0, (150.0, 100.0, 60.0, 20.0, 99.0, 100.0), 1500.0)
        f = s.features(60.0, 60, 10)
        self.assertAlmostEqual(f["bid_chg"], 0.5)
        self.assertAlmostEqual(f["ask_chg"], -0.5)
        self.assertAlmostEqual(f["share5"], 0.75)
        self.assertAlmostEqual(f["value30"], 500.0)
        self.assertIsNone(s.features(75.0, 60, 10))                                                       # 지금 표본이 낡았다(15초 전)
        s.add(100.0, (150.0, 100.0, 60.0, 20.0, 99.0, 100.0), 1500.0)
        self.assertIsNone(s.features(100.0, 60, 10))                                                      # 40초 시각의 표본이 없다(가장 가까운 앞 표본이 0초 — 끊김)

    def test_traded_value_survives_the_daily_reset_and_a_missed_read(self):
        s = ob.Series(1000)
        t0 = 86400 - 10.0                                                                                 # UTC 0시 10초 전
        s.add(t0, (1, 1, 1, 1, 1, 2), 900.0)
        s.add(t0 + 3, (1, 1, 1, 1, 1, 2), None)                                                           # 현재가를 못 읽은 읽기
        s.add(t0 + 6, (1, 1, 1, 1, 1, 2), 1000.0)
        s.add(t0 + 15, (1, 1, 1, 1, 1, 2), 40.0)                                                          # 0시를 넘어 누적이 0 부터 다시 — 새 값 전체를 더한다
        self.assertEqual([r[7] for r in s.rows()], [0.0, 0.0, 100.0, 140.0])
        self.assertEqual([r[8] for r in s.rows()], [True, False, True, True])                                  # 읽기마다 새로 받았나

    def test_a_late_stale_response_on_the_same_day_is_not_counted(self):
        """제3세션 12/18: 같은 날 10,000,000 → 9,999,999 가 9,999,999 의 거래로 세어졌다."""
        s = ob.Series(1000)
        s.add(100.0, (1, 1, 1, 1, 1, 2), 10000000.0)
        s.add(105.0, (1, 1, 1, 1, 1, 2), 9999999.0)
        self.assertEqual(list(s.rows())[-1][7:], (0.0, False))
        s.add(110.0, (1, 1, 1, 1, 1, 2), 10000500.0)                                                     # 다음 응답은 버린 값이 아니라 마지막으로 받은 값과 견준다
        self.assertEqual(list(s.rows())[-1][7:], (500.0, True))

    def test_yesterdays_total_served_after_midnight_does_not_blind_the_coin(self):
        """2026-12-25 실매매: 업비트는 0시 뒤 첫 체결까지 전날 합을 그대로 준다 → 진짜 오늘 값이 '옛 응답' 으로 하루 내내 버려졌다."""
        s, row, mid = ob.Series(1000), (1, 1, 1, 1, 1, 2), 86400.0
        s.add(mid - 3, row, 1000.0, mid - 4)
        s.add(mid + 2, row, 1000.0, mid - 4)                                                              # 0시 2초 뒤: 아직 전날 합
        s.add(mid + 7, row, 40.0, mid + 5)                                                                # 첫 체결 뒤: 오늘 합
        s.add(mid + 12, row, 90.0, mid + 11)
        self.assertEqual([r[7:] for r in s.rows()], [(0.0, True), (0.0, True), (40.0, True), (90.0, True)])
        s.add(mid + 17, row, 1000.0, mid - 4)                                                             # 늦게 온 전날 응답을 큰 거래로 세지 않는다
        self.assertEqual(list(s.rows())[-1][7:], (90.0, False))
        s.add(mid + 22, row, 95.0, mid + 20)
        self.assertEqual(list(s.rows())[-1][7:], (95.0, True))

    def test_values_keep_coming_through_the_daily_reset(self):
        """0시 앞뒤 10분: 첫 체결이 0시보다 8초 늦어도 종목의 값이 분마다 나온다."""
        mid = 86400.0 * 20000
        pl = ob.Pilot(PARAMS, {"KRW-AAA": MC}, ["KRW-AAA"])
        got, t = [], mid - 300
        while t < mid + 600:
            old = t < mid + 8
            acc, tt = (1e6, mid - 1) if old else ((t - mid) * 10, t - 1)
            _, rows = pl.on_poll(t, {"KRW-AAA": quote(100.0, 101.0, trade_price=100.0, trade_ts=min(tt, t), acc=acc)})
            got += [int(r["t"] - mid) for r in rows]
            t += 5
        self.assertEqual(got, list(range(-240, 600, 60)))                                                 # 처음 1분(표본 모으기) 뒤로 한 분도 빠지지 않는다

    def test_no_value_lists_coins_that_went_silent(self):
        pl = ob.Pilot(PARAMS, {"KRW-AAA": MC, "KRW-BBB": MC}, ["KRW-AAA", "KRW-BBB", "KRW-CCC"])
        self.assertEqual(pl.no_value(0.0), [])                                                             # 읽기 전
        t = 0.0
        while t <= 60 + ob.NO_VALUE_SEC + 5:
            qs = {"KRW-AAA": quote(100.0, 101.0, acc=t), "KRW-CCC": quote(100.0, 101.0)}                    # BBB 는 한 번도 못 읽음, CCC 는 점수 설정이 없음
            pl.on_poll(t, qs)
            if t <= 60 + ob.NO_VALUE_SEC:
                self.assertEqual(pl.no_value(t), [])
            t += 5
        self.assertEqual(pl.no_value(t), ["KRW-BBB"])
        for k in range(1, ob.NO_VALUE_SEC // 5 + 14):                                                      # AAA 도 현재가를 못 읽기 시작한다
            pl.on_poll(t + 5 * k, {"KRW-AAA": quote(100.0, 101.0)})
        self.assertEqual(pl.no_value(t + 5 * k), ["KRW-AAA", "KRW-BBB"])

    def test_no_traded_value_when_the_ticker_was_not_read(self):
        """제3세션 12/18: 현재가를 못 읽은 읽기에서 30분 거래대금이 0 으로 계산될 수 있었다 → 그 분은 값을 내지 않는다."""
        s = ob.Series(200)
        s.add(0.0, (100.0, 200.0, 30.0, 10.0, 99.0, 100.0), 1000.0)
        s.add(60.0, (150.0, 100.0, 60.0, 20.0, 99.0, 100.0), None)
        self.assertIsNone(s.features(60.0, 60, 10))
        s2 = ob.Series(200)
        s2.add(0.0, (100.0, 200.0, 30.0, 10.0, 99.0, 100.0), None)
        s2.add(60.0, (150.0, 100.0, 60.0, 20.0, 99.0, 100.0), 1500.0)
        self.assertIsNone(s2.features(60.0, 60, 10))                                                     # 30분 전 쪽을 못 읽었어도

    def test_pct_rank_and_score(self):
        q = [0.0, 1.0, 1.0, 3.0, 5.0]
        self.assertEqual(ob.pct_rank(-1, q), 0.0)
        self.assertEqual(ob.pct_rank(9, q), 1.0)
        self.assertAlmostEqual(ob.pct_rank(0.5, q), 0.125)
        self.assertAlmostEqual(ob.pct_rank(2.0, q), (2 + 0.5) / 4)
        self.assertAlmostEqual(ob.pct_rank(1.0, q), 0.5)                                                  # 같은 값이 이어진 곳은 그 끝
        with self.assertRaises(ValueError):
            ob.pct_rank(1.0, [1.0])
        f = {"bid_chg": 0.5, "ask_chg": -0.5, "share5": 0.75, "value30": 1000.0}
        sc = ob.score_of(f, MC)
        self.assertAlmostEqual(sc["score"], 0.75 - 0.25 + 0.75)
        self.assertEqual((sc["tier"], sc["busy"]), (2, True))
        self.assertEqual(ob.score_of(dict(f, bid_chg=-0.5, ask_chg=0.5, share5=0.2, value30=999.0), MC)["tier"], 0)
        self.assertFalse(ob.score_of(dict(f, value30=999.0), MC)["busy"])
        self.assertEqual(ob.score_of(dict(f, bid_chg=0.0, ask_chg=0.0, share5=0.9), MC)["tier"], 1)       # 점수가 위 경계와 같으면 가운데


class Config(unittest.TestCase):
    def test_defaults_are_the_amounts_the_user_set(self):
        p = ob.check_config({})
        self.assertEqual((p["order_krw"], p["max_open"], p["max_entries_per_day"]), (10000, 1, 10))            # 사용자 12/18 '보수적으로 시작'
        self.assertEqual((p["daily_loss_cap_krw"], p["loss_cap_krw"], p["budget_krw"]), (1000, 5000, 100000))
        self.assertEqual((p["target"], p["stop"], p["hold_sec"], p["depth_levels"], p["top_levels"]), (0.01, 0.01, 1800, 15, 5))
        self.assertEqual(len(ob.MARKETS), 10)

    def test_bad_configs_are_refused(self):
        ok = {"markets": {"KRW-AAA": MC}, "pilot": {"max_open": 3, "loss_cap_krw": 30000}, "depth_unit": "krw"}   # 사용자의 둘째 단계까지는 된다
        p = ob.check_config(ok)
        self.assertEqual((p["max_open"], p["loss_cap_krw"], p["depth_unit"]), (3, 30000, "krw"))
        p = ob.check_config({"pilot": {"loss_cap_krw": 0, "daily_loss_cap_krw": 0, "max_entries_per_day": 200}})  # 0 = 손실 한도 없음(사용자 12/27 "한도 걍 없애자")
        self.assertEqual((p["loss_cap_krw"], p["daily_loss_cap_krw"], p["max_entries_per_day"]), (0, 0, 200))
        for bad in ({"depth_unit": "coins"},
                    {"pilot": {"depth_unit": "coins"}},                                                    # 조용히 수량으로 세지 않는다
                    {"pilot": {"blind_ok": "false"}},                                                      # 글 "false" 는 참으로 읽힌다
                    {"markets": {"KRW-AAA": dict(MC, bid_chg_q=[1.0, 0.0])}},
                    {"markets": {"KRW-AAA": dict(MC, score_cuts=[0.9, 0.4])}},
                    {"markets": {"KRW-AAA": {k: v for k, v in MC.items() if k != "busy_cut"}}},
                    {"pilot": {"order_size": 1}},
                    {"pilot": {"order_krw": 5100}},                                                        # 손절 뒤 최소 주문 금액 아래
                    {"pilot": {"max_open": 0}},
                    {"pilot": {"order_krw": 20000}},                                                       # 제3세션 12/18: 설정으로 한도를 넓힐 수 있었다
                    {"pilot": {"max_open": 4}},
                    {"pilot": {"loss_cap_krw": -1}},
                    {"pilot": {"budget_krw": 200000}},
                    {"pilot": {"max_entries_per_day": 201}},
                    {"pilot": {"daily_loss_cap_krw": -1}},
                    {"pilot": {"budget_krw": 5000}},
                    {"pilot": {"fade_sec": -1}},
                    {"pilot": {"fade_sec": True}},
                    {"pilot": {"fade_min": 0.001}},                                                        # 수수료만큼만 올라서는 남는 것이 없다
                    {"pilot": {"fade_gap": 0}},                                                            # 꼭대기에 닿자마자 팔게 된다
                    {"pilot": {"fade_gap": 0.3}}, {"pilot": {"fade_min": 0.2}},                            # 0.3% 를 0.3 으로 적었다 → 꺾여도 팔지 않게 된다
                    {"pilot": {"fade_gap": float("nan")}},
                    {"pilot": {"surge_pct": -1}},
                    {"pilot": {"surge_pct": 0.03}},                                                        # 3% 를 0.03 으로 적었다 → 거의 아무것도 사지 않게 된다
                    {"pilot": {"surge_pct": "3"}}, {"pilot": {"surge_pct": True}}, {"pilot": {"surge_pct": 101}},
                    {"fit": {"value": 1e9}},                                                               # 모르는 조건을 조용히 지나치지 않는다
                    {"fit": {"range": 0}},
                    {"fit": {"value24": float("nan")}},
                    {"fit": {"spread30": "0.25"}},
                    {"markets": {"KRW-AAA": dict(MC, hl=[[1, 99.0, 100.0]])}},                             # 고가 < 저가
                    {"markets": {"KRW-AAA": dict(MC, hl=[[1, 100.0]])}}):
            with self.assertRaises(ValueError):
                ob.check_config(bad)


def signal_quotes(markets, t, acc=5000.0, bb=100.0, ba=101.0):
    """매수 잔량이 두 배, 매도 잔량이 절반, 거래대금 5,000 — 설정 MC 로는 순위 1.0 − 0.25 + 0.8 = 점수 1.55(위), 거래 많음."""
    return {m: quote(bb, ba, 20.0, 5.0, acc=acc) for m in markets}


class Trading(unittest.TestCase):
    def make(self, markets=("KRW-AAA",), **over):
        return ob.Pilot(dict(PARAMS, **over), {m: MC for m in markets}, markets)

    def test_taker_entry_then_target_exit_at_the_bid(self):
        p = self.make()
        t = warm(p, ["KRW-AAA"])
        ev, rows = p.on_poll(t, signal_quotes(["KRW-AAA"], t))                                             # 60초: 분이 바뀌고 값이 난다
        self.assertEqual([e["ev"] for e in ev], ["entry"])
        self.assertEqual((ev[0]["style"], ev[0]["px"]), ("taker", 101.0))                                  # 매도 1호가에 산다
        self.assertAlmostEqual(rows[0]["score"], 1.0 - 0.25 + 0.8)
        self.assertAlmostEqual(rows[0]["ask_chg"], -0.5)
        self.assertAlmostEqual(rows[0]["bid_chg"], 1.0)
        self.assertAlmostEqual(rows[0]["share5"], 0.8)
        ev, _ = p.on_poll(t + 5, {"KRW-AAA": quote(101.5, 102.5)})
        self.assertEqual(ev, [])                                                                          # 매수 1호가가 +1% (102.01)에 못 미침
        ev, _ = p.on_poll(t + 10, {"KRW-AAA": quote(102.1, 103.0)})
        e = ev[0]
        self.assertEqual((e["ev"], e["why"], e["px_out"]), ("exit", "target", 102.1))
        qty = 10000 / 101.0
        want = qty * 102.1 * (1 - 0.0005) - qty * 101.0 * (1 + 0.0005)
        self.assertAlmostEqual(e["pnl_krw"], round(want, 2))
        self.assertAlmostEqual(p.s["cum_pnl"], want)
        self.assertEqual(p.s["open"], {})

    def test_stop_and_time_exits(self):
        p = self.make()
        t = warm(p, ["KRW-AAA"])
        p.on_poll(t, signal_quotes(["KRW-AAA"], t))
        ev, _ = p.on_poll(t + 5, {"KRW-AAA": quote(99.9, 100.9)})                                          # 101 × 0.99 = 99.99 아래
        self.assertEqual((ev[0]["why"], ev[0]["px_out"]), ("stop", 99.9))
        self.assertLess(ev[0]["pnl_krw"], 0)
        p2 = self.make()
        t = warm(p2, ["KRW-AAA"])
        p2.on_poll(t, signal_quotes(["KRW-AAA"], t))
        self.assertEqual(p2.on_poll(t + 295, {"KRW-AAA": quote(100.5, 101.5)})[0], [])
        ev, _ = p2.on_poll(t + 300, {"KRW-AAA": quote(100.5, 101.5)})
        self.assertEqual((ev[0]["why"], ev[0]["hold_sec"]), ("time", 300.0))

    def test_no_quote_no_exit(self):
        p = self.make()
        t = warm(p, ["KRW-AAA"])
        p.on_poll(t, signal_quotes(["KRW-AAA"], t))
        self.assertEqual(p.on_poll(t + 5, {})[0], [])                                                      # 못 읽은 읽기에는 나오지 않는다
        self.assertEqual(p.on_poll(t + 10, {"KRW-AAA": quote(103.0, 104.0)})[0][0]["why"], "target")

    def test_second_entry_is_a_maker_order_filled_only_when_price_trades_through(self):
        ms = ["KRW-AAA", "KRW-BBB"]
        p = self.make(ms)
        t = warm(p, ms)
        ev, _ = p.on_poll(t, signal_quotes(ms, t))
        self.assertEqual([(e["ev"], e["m"]) for e in ev], [("entry", "KRW-AAA"), ("maker_put", "KRW-BBB")])  # 번갈아: taker, maker
        self.assertEqual(ev[1]["limit"], 100.0)                                                             # 매수 1호가에 건다
        hold = {"KRW-AAA": quote(100.0, 101.0)}
        ev, _ = p.on_poll(t + 5, dict(hold, **{"KRW-BBB": quote(100.0, 101.0, trade_price=100.0, trade_ts=t + 3)}))
        self.assertEqual(ev, [])                                                                           # 우리 값에서 난 체결은 치지 않는다
        ev, _ = p.on_poll(t + 10, dict(hold, **{"KRW-BBB": quote(99.0, 101.0, trade_price=99.5, trade_ts=t - 1)}))
        self.assertEqual(ev, [])                                                                           # 걸기 전의 체결
        ev, _ = p.on_poll(t + 15, dict(hold, **{"KRW-BBB": quote(99.5, 100.5, trade_price=99.5, trade_ts=t + 12)}))
        self.assertEqual((ev[0]["ev"], ev[0]["px"], ev[0]["wait_sec"], ev[0]["by"]), ("maker_fill", 100.0, 12.0, "trade"))   # 건 뒤 12초에 우리 값 아래에서 체결
        self.assertEqual(p.s["open"]["KRW-BBB"]["style"], "maker")
        self.assertEqual((p.s["stats"]["maker_put"], p.s["stats"]["maker_fill"]), (1, 1))

    def test_maker_fills_when_the_ask_comes_down_and_cancels_on_timeout(self):
        ms = ["KRW-AAA", "KRW-BBB"]
        p = self.make(ms)
        t = warm(p, ms)
        p.on_poll(t, signal_quotes(ms, t))
        ev, _ = p.on_poll(t + 5, {"KRW-BBB": quote(99.0, 100.0)})                                          # 매도 1호가가 우리 값까지 내려옴
        self.assertEqual(ev[0]["ev"], "maker_fill")
        p2 = self.make(ms)
        t = warm(p2, ms)
        p2.on_poll(t, signal_quotes(ms, t))
        self.assertEqual(p2.on_poll(t + 15, {"KRW-BBB": quote(100.0, 101.0)})[0], [])
        ev, _ = p2.on_poll(t + 20, {"KRW-BBB": quote(100.5, 101.5)})
        self.assertEqual((ev[0]["ev"], ev[0]["limit"]), ("maker_cancel", 100.0))
        self.assertEqual((p2.s["pending"], p2.s["stats"]["maker_cancel"]), ({}, 1))

    def test_limits_max_open_one_per_market_daily_cap(self):
        ms = ["KRW-AAA", "KRW-BBB", "KRW-CCC", "KRW-DDD"]
        p = self.make(ms)
        t = warm(p, ms)
        ev, _ = p.on_poll(t, signal_quotes(ms, t))
        self.assertEqual(len(ev), 3)                                                                       # 동시에 3개(걸어 둔 것 포함)
        self.assertEqual(len(p.s["open"]) + len(p.s["pending"]), 3)
        t2 = t + 60
        ev, _ = p.on_poll(t2, signal_quotes(ms, t2, acc=10000.0))
        self.assertNotIn("entry", [e["ev"] for e in ev])                                                   # 자리가 없고, 이미 든 종목에 또 들어가지 않는다
        self.assertNotIn("maker_put", [e["ev"] for e in ev])
        p3 = self.make(ms, max_entries_per_day=1)
        t = warm(p3, ms)
        ev, _ = p3.on_poll(t, signal_quotes(ms, t))
        self.assertEqual(len(ev), 1)                                                                       # 하루 한도

    def test_decides_once_a_minute_and_only_scored_markets_trade(self):
        ms = ["KRW-AAA", "KRW-ZZZ"]
        p = ob.Pilot(dict(PARAMS), {"KRW-AAA": MC}, ms)                                                    # ZZZ 는 설정이 없다 — 값만, 3분마다 적는다
        t = warm(p, ms, t0=120.0)
        ev, rows = p.on_poll(t, signal_quotes(ms, t))
        self.assertEqual([e["m"] for e in ev], ["KRW-AAA"])
        self.assertEqual([(r["m"], "score" in r) for r in rows], [("KRW-AAA", True), ("KRW-ZZZ", False)])
        self.assertEqual(p.on_poll(t + 5, signal_quotes(ms, t + 5))[1], [])                                # 같은 분에는 다시 판단하지 않는다

    def test_loss_cap_stops_new_entries_but_lets_open_ones_exit(self):
        ms = ["KRW-AAA", "KRW-BBB"]
        p = self.make(ms, loss_cap_krw=50, max_open=2)
        t = warm(p, ms)
        p.on_poll(t, {"KRW-AAA": signal_quotes(ms, t)["KRW-AAA"], "KRW-BBB": quote(100.0, 101.0, acc=0.0)})  # AAA 만 신호
        ev, _ = p.on_poll(t + 5, {"KRW-AAA": quote(99.0, 100.0), "KRW-BBB": quote(100.0, 101.0, acc=0.0)})
        self.assertEqual([e["ev"] for e in ev], ["exit", "halt"])                                          # −1% 남짓 ≈ −208원 → 한도 50원
        self.assertTrue(p.s["halted"])
        t2 = t + 120
        for tt in range(int(t + 10), int(t2), 5):
            p.on_poll(float(tt), {m: quote(100.0, 101.0, 10.0, 10.0, acc=5000.0) for m in ms})
        ev, rows = p.on_poll(t2, signal_quotes(ms, t2, acc=20000.0))
        self.assertTrue(any(r.get("tier") == 2 and r.get("busy") for r in rows))                           # 신호는 있지만
        self.assertEqual(ev, [])                                                                           # 들어가지 않는다

    def test_without_loss_caps_it_goes_on_and_an_old_halt_is_released(self):
        ms = ["KRW-AAA"]
        for old, caps, want in ((False, (0, 0), ["exit"]), (True, (0, 0), ["exit"]), (False, (50, 0), ["exit", "halt"]), (False, (0, 50), ["exit", "day_halt"])):
            p = ob.Pilot(dict(PARAMS, loss_cap_krw=caps[0], daily_loss_cap_krw=caps[1]), {m: MC for m in ms}, ms, dict(ob.new_state(), halted=old, cum_pnl=-9.0, day_pnl=-9.0))
            self.assertFalse(p.s["halted"])
            t = warm(p, ms)
            self.assertEqual([e["ev"] for e in p.on_poll(t, signal_quotes(ms, t))[0]], ["entry"])
            self.assertEqual([e["ev"] for e in p.on_poll(t + 5, {"KRW-AAA": quote(99.0, 100.0)})[0]], want)                # 약 −208원
            self.assertEqual((p.can_enter(), p.can_hold_orders()), (want == ["exit"],) * 2)
        self.assertTrue(ob.Pilot(dict(PARAMS), {}, ms, dict(ob.new_state(), halted=True)).s["halted"])       # 한도를 둔 채로 다시 띄우면 그대로 멈춰 있다

    def test_a_cap_is_hit_exactly_at_its_amount(self):
        def lose_once(total, day):
            p = self.make(["KRW-AAA"], loss_cap_krw=total, daily_loss_cap_krw=day)
            t = warm(p, ["KRW-AAA"])
            p.on_poll(t, signal_quotes(["KRW-AAA"], t))
            return [e["ev"] for e in p.on_poll(t + 5, {"KRW-AAA": quote(99.0, 100.0)})[0]], -p.s["cum_pnl"]
        ev, lost = lose_once(0, 0)
        self.assertEqual((ev, lost > 200), (["exit"], True))
        for total, day, want in ((lost, 0, ["exit", "halt"]), (0, lost, ["exit", "day_halt"]), (lost + 0.01, lost + 0.01, ["exit"])):
            self.assertEqual(lose_once(total, day)[0], want)

    def test_daily_loss_cap_stops_new_entries_until_the_next_utc_day(self):
        p = self.make(daily_loss_cap_krw=150)
        t0 = 86400 - 420                                                                                  # 1970-01-01 의 끝 무렵(분의 처음에 맞춤)
        t = warm(p, ["KRW-AAA"], t0=t0)
        self.assertEqual(p.on_poll(t, signal_quotes(["KRW-AAA"], t))[0][0]["ev"], "entry")
        ev, _ = p.on_poll(t + 5, {"KRW-AAA": quote(99.0, 100.0)})                                         # 손절 ≈ −208원
        self.assertEqual([e["ev"] for e in ev], ["exit", "day_halt"])
        self.assertFalse(p.s["halted"])                                                                   # 누적 한도(3만 원)는 아니다
        tt, acc, seen = t + 10, 6000.0, 0
        while tt < 86400 + 120:                                                                           # 같은 날 다시 신호가 와도 들어가지 않는다
            q = signal_quotes(["KRW-AAA"], tt, acc=acc) if tt % 120 == 0 else {"KRW-AAA": quote(100.0, 101.0, acc=acc)}   # 신호는 2분에 한 번(1분 전 표본은 평범하게)
            ev, rows = p.on_poll(float(tt), q)
            day = ob.utc_day(tt)
            if day == "1970-01-01":
                self.assertEqual([e for e in ev if e["ev"] in ("entry", "maker_put")], [])
                seen += sum(1 for r in rows if r.get("tier") == 2 and r.get("busy"))
            elif [e for e in ev if e["ev"] in ("entry", "maker_put")]:
                break                                                                                     # 다음 날에는 들어간다
            tt += 5
            acc += 2000.0
        else:
            self.fail("다음 날에도 들어가지 않았다")
        self.assertGreaterEqual(seen, 1)                                                                  # 그날 막힌 신호가 실제로 있었다
        self.assertEqual((p.s["day"], p.s["day_pnl"]), ("1970-01-02", 0.0))
        self.assertLess(p.s["cum_pnl"], -150)                                                             # 누적은 그대로 이어진다

    def test_budget_caps_the_money_out(self):
        ms = ["KRW-AAA", "KRW-BBB", "KRW-CCC"]
        p = self.make(ms, budget_krw=20000)
        t = warm(p, ms)
        ev, _ = p.on_poll(t, signal_quotes(ms, t))
        self.assertEqual(len(ev), 2)                                                                       # 1만 원씩 둘이면 2만 원

    def test_every_entry_and_exit_carries_the_config_version(self):
        p = ob.Pilot(dict(PARAMS), {"KRW-AAA": MC}, ["KRW-AAA"], version="v1218")
        t = warm(p, ["KRW-AAA"])
        self.assertEqual(p.on_poll(t, signal_quotes(["KRW-AAA"], t))[0][0]["ver"], "v1218")
        self.assertEqual(p.on_poll(t + 5, {"KRW-AAA": quote(103.0, 104.0)})[0][0]["ver"], "v1218")

    def test_old_state_files_without_day_fields_still_load(self):
        st = ob.new_state()
        del st["day_pnl"], st["day_halted"]
        p = ob.Pilot(dict(PARAMS), {}, ["KRW-AAA"], st)
        self.assertEqual((p.s["day_pnl"], p.s["day_halted"]), (0.0, ""))

    def test_a_maker_order_cannot_fill_after_its_wait(self):
        """제3세션 12/18: 60초 주문이 65 · 180초 뒤의 가격으로 체결됐다."""
        ms = ["KRW-AAA", "KRW-BBB"]
        p = self.make(ms)
        t = warm(p, ms)
        p.on_poll(t, signal_quotes(ms, t))                                                                  # BBB 는 maker, 100.0 에 걸림
        ev, _ = p.on_poll(t + 65, {"KRW-BBB": quote(99.0, 99.5, trade_price=99.0, trade_ts=t + 64)})       # 늦은 읽기: 이제야 가격이 내려옴
        self.assertEqual([(e["ev"], e.get("why")) for e in ev], [("maker_cancel", "timeout")])
        self.assertNotIn("KRW-BBB", p.s["open"])
        p2 = self.make(ms)
        t = warm(p2, ms)
        p2.on_poll(t, signal_quotes(ms, t))
        ev, _ = p2.on_poll(t + 65, {"KRW-BBB": quote(100.5, 101.0, trade_price=99.5, trade_ts=t + 10)})    # 늦게 읽었지만 체결은 기다리는 시간(검사는 20초) 안에 났다
        self.assertEqual((ev[0]["ev"], ev[0]["by"], ev[0]["wait_sec"]), ("maker_fill", "trade", 10.0))
        self.assertEqual(p2.s["open"]["KRW-BBB"]["t_in"], t + 10)
        p3 = self.make(ms)
        t = warm(p3, ms)
        p3.on_poll(t, signal_quotes(ms, t))
        ev, _ = p3.on_poll(t + 65, {"KRW-BBB": quote(100.5, 101.0, trade_price=99.5, trade_ts=t + 30)})    # 체결이 기다리는 시간 뒤(30초)
        self.assertEqual(ev[0]["ev"], "maker_cancel")

    def test_halt_withdraws_waiting_orders_at_once(self):
        """제3세션 12/18: 누적 손실 한도로 멈춘 뒤에도 걸어 둔 주문이 체결돼 새 포지션이 생겼다."""
        ms = ["KRW-AAA", "KRW-BBB"]
        p = self.make(ms, loss_cap_krw=50)
        t = warm(p, ms)
        p.on_poll(t, signal_quotes(ms, t))                                                                  # AAA taker, BBB maker
        ev, _ = p.on_poll(t + 5, {"KRW-AAA": quote(99.0, 100.0), "KRW-BBB": quote(100.0, 101.0)})          # AAA 손절 → 멈춤
        self.assertEqual([e["ev"] for e in ev], ["exit", "halt", "maker_cancel"])
        self.assertEqual(ev[-1]["why"], "halt")
        ev, _ = p.on_poll(t + 10, {"KRW-BBB": quote(99.0, 99.5)})                                          # 가격이 내려와도
        self.assertEqual(ev, [])
        self.assertEqual(p.s["open"], {})
        p2 = self.make(ms, daily_loss_cap_krw=50)                                                          # 그날 한도도 같다
        t = warm(p2, ms)
        p2.on_poll(t, signal_quotes(ms, t))
        ev, _ = p2.on_poll(t + 5, {"KRW-AAA": quote(99.0, 100.0), "KRW-BBB": quote(100.0, 101.0)})
        self.assertEqual([e["ev"] for e in ev], ["exit", "day_halt", "maker_cancel"])

    def test_an_exact_one_percent_move_is_not_missed(self):
        """제3세션 12/18: 1.100 → 1.111 (정확히 +1%) 가 소수 오차로 목표 미달이 됐다."""
        p = dict(PARAMS)
        self.assertEqual(ob.exit_reason(1.111, 1.100, 0, p), "target")
        self.assertEqual(ob.exit_reason(1.089, 1.100, 0, p), "stop")                                       # 정확히 −1%
        self.assertIsNone(ob.exit_reason(1.1109, 1.100, 0, p))
        self.assertEqual(ob.exit_reason(1.105, 1.100, 1800, dict(p, hold_sec=1800)), "time")
        self.assertGreater(1.100 * 1.01, 1.111)                                                            # 고치기 전의 비교라면 놓쳤다

    def test_the_same_signal_goes_to_both_books(self):
        """제3세션 12/18: 번갈아 쓰면 방식의 차이와 시점의 차이가 섞인다 → taker · maker 장부에 같은 신호를 함께."""
        books = {b: ob.Pilot(dict(PARAMS), {"KRW-AAA": MC}, ["KRW-AAA"], style=b) for b in ob.BOOKS}
        t = 0.0
        for b in ob.BOOKS:
            t = warm(books[b], ["KRW-AAA"])
        q = signal_quotes(["KRW-AAA"], t)
        evs = {b: books[b].on_poll(t, q)[0] for b in ob.BOOKS}
        self.assertEqual([(e["ev"], e.get("style")) for e in evs["taker"]], [("entry", "taker")])
        self.assertEqual([e["ev"] for e in evs["maker"]], ["maker_put"])
        self.assertEqual(evs["taker"][0]["sig"], evs["maker"][0]["sig"])

    def test_open_positions_are_followed_even_if_the_market_list_changes(self):
        st = ob.new_state()
        st["open"]["KRW-OLD"] = {"style": "taker", "entry": 100.0, "qty": 100.0, "t_in": 0.0, "sig": {}}
        p = ob.Pilot(dict(PARAMS), {}, ["KRW-AAA"], st)
        self.assertIn("KRW-OLD", p.markets)
        ev, _ = p.on_poll(400.0, {"KRW-OLD": quote(100.2, 100.4)})
        self.assertEqual((ev[0]["m"], ev[0]["why"]), ("KRW-OLD", "time"))


class Turn(unittest.TestCase):
    """꼭대기를 따라가다 꺾이면 판다(사용자 12/26 "올라가고 있다 꺾이면 팔고 … 꼭대기에서 최대한 팔도록", "가다가도 힘이 붙으면 놔둬야지 계속 체크해서")."""
    P = dict(PARAMS, target=0.02, stop=0.02, hold_sec=14400, fade_sec=600)

    def why(self, bb, top=None, still=0, strong=False, held=1000, **over):
        return ob.exit_reason(bb, 100.0, held, dict(self.P, **over), top or bb, still, strong)

    def test_it_follows_the_rise_and_sells_when_the_price_turns(self):
        for top in (100.6, 101.0, 102.0, 105.0, 130.0):                                                    # 오르는 동안은 +2% 를 넘어도 팔지 않는다
            self.assertIsNone(self.why(top))
            self.assertIsNone(self.why(top * 0.9971, top))
            self.assertEqual(self.why(top * 0.997, top), "turn")                                           # 꼭대기에서 0.3% 내려왔다
            self.assertEqual(self.why(100.2, top), "turn")                                                 # 한 번에 많이 내려왔어도 그 값에 판다
        self.assertIsNone(self.why(100.7, 101.0, fade_gap=0.004))

    def test_it_never_sells_below_the_floor(self):
        """0.2% 아래는 예전대로 손절 · 시간으로만 나온다(그 아래를 어떻게 할지는 따로 정한다)."""
        for top in (100.4, 101.0, 105.0):
            for strong in (False, True):
                self.assertIsNone(self.why(100.19, top, still=9999, strong=strong))
                self.assertIsNone(self.why(98.1, top, still=9999, strong=strong))
        self.assertIsNone(self.why(100.2, 100.4))                                                          # 꼭대기가 +0.5% 에 못 미쳤으면 0.3% 내려온 자리가 0.2% 아래다 → 기다린다

    def test_standing_still_for_ten_minutes_is_enough_when_the_gain_is_not_thin(self):
        self.assertEqual(self.why(100.5, still=600), "turn")
        self.assertIsNone(self.why(100.5, still=599))
        self.assertIsNone(self.why(100.49, still=9999))                                                    # 얇은 이익(+0.2 ~ 0.5%)에 가만히 있는 것은 팔지 않는다
        self.assertIsNone(self.why(100.5, still=9999, strong=True))

    def test_strength_is_left_alone_however_far_it_came_down(self):
        """지금 다시 골라도 살 종목을 팔면 1분 안에 도로 사면서 왕복 비용만 낸다(처음 판은 번 것의 절반을 돌려주면 팔았다)."""
        for bb, top in ((103.5, 104.0), (102.0, 104.0), (100.3, 104.0), (100.7, 102.0)):
            self.assertIsNone(self.why(bb, top, strong=True))
            self.assertEqual(self.why(bb, top), "turn")                                                    # 힘이 빠진 분에 바로 판다

    def test_the_old_exits_and_it_is_off_unless_asked(self):
        for strong in (False, True):
            self.assertEqual(self.why(98.0, 103.0, strong=strong), "stop")
            self.assertEqual(self.why(103.0, held=14400, strong=strong), "time")
            self.assertEqual(self.why(102.0, strong=strong, fade_sec=0), "target")
            self.assertIsNone(self.why(100.5, 101.9, still=9999, strong=strong, fade_sec=0))
        self.assertEqual(ob.check_config({})["fade_sec"], 0)                                               # 급락 시범도 이 기본값을 쓴다

    def test_strong_means_there_is_a_buy_signal_now(self):
        ms = ["KRW-AAA", "KRW-BBB", "KRW-OLD", "KRW-NEW"]
        p = ob.Pilot(dict(PARAMS), {m: MC for m in ms if m != "KRW-OLD"}, ms)                              # OLD 는 오늘 목록에서 빠졌다
        t = warm(p, ms[:3])                                                                                # NEW 는 막 들어와 아직 값이 없다
        p.on_poll(t, {**signal_quotes(ms, t), "KRW-BBB": quote(100.0, 101.0, acc=5000.0)})
        self.assertEqual((p.strong(t), [m for m, _ in p.last_cands]), ({"KRW-AAA"}, ["KRW-AAA"]))
        p.on_poll(t + 60, {"KRW-AAA": quote(100.0, 101.0, acc=5000.0)})
        self.assertEqual(p.strong(t + 60), set())                                                          # 분마다 다시 본다

    def test_a_missed_read_is_not_lost_strength(self):
        """현재가를 한 번 못 읽으면 그 분의 값이 없다. 그것을 '힘이 빠졌다' 로 보면 잘 가던 종목을 판다(검토에서 찾음, 12/26)."""
        p = ob.Pilot(dict(PARAMS), {"KRW-AAA": MC}, ["KRW-AAA"])
        t = warm(p, ["KRW-AAA"])
        p.on_poll(t, signal_quotes(["KRW-AAA"], t))
        for k in range(1, 6):
            p.on_poll(t + 60 * k, {"KRW-AAA": dict(signal_quotes(["KRW-AAA"], t)["KRW-AAA"], acc=None)})
            self.assertEqual((p.decided, p.last_cands, p.strong(t + 60 * k)), (True, [], {"KRW-AAA"}))     # 새로 사지는 않는다
        self.assertEqual(p.strong(t + ob.STRONG_SEC + 1), set())                                           # 계속 못 내면 힘이 없는 것으로 본다

    def test_a_book_holds_through_missed_reads_and_lets_go_after_five_minutes(self):
        p, m = ob.Pilot(dict(self.P), {"KRW-AAA": MC}, ["KRW-AAA"], style="taker"), ["KRW-AAA"]
        t = t0 = warm(p, m)
        p.on_poll(t, signal_quotes(m, t, ba=100.1))
        got = []
        while not got:                                                                                     # 꼭대기 101.5 에서 0.5% 밀린 채 현재가를 계속 못 읽는다
            t += 5
            got = p.on_poll(t, {"KRW-AAA": quote(101.5 if t == t0 + 5 else 101.0, 101.6, acc=None)})[0]
        self.assertEqual((got[0]["why"], got[0]["px_out"], t - t0), ("turn", 101.0, ob.STRONG_SEC + 5))

    def test_a_book_follows_the_peak_and_buys_the_next_signal_at_once(self):
        p, m = ob.Pilot(dict(self.P), {"KRW-AAA": MC}, ["KRW-AAA"], style="taker"), ["KRW-AAA"]
        t = t0 = warm(p, m)
        self.assertEqual(p.on_poll(t, signal_quotes(m, t, ba=100.1))[0][0]["px"], 100.1)
        path = {5: 101.0, 10: 100.6, 60: 101.0, 65: 102.5, 70: 104.0, 75: 103.7, 80: 103.68}               # 처음 1분은 힘이 붙어 있어 0.4% 밀려도 둔다. 60초에 신호가 꺼진다
        got = []
        while not got:
            t += 5
            bb = path.get(t - t0, 100.7)
            got = p.on_poll(t, {"KRW-AAA": quote(bb, bb + 0.1, acc=5000.0)})[0]
        self.assertEqual((got[0]["why"], got[0]["px_out"], got[0]["top"], t - t0), ("turn", 103.68, 104.0, 80))
        self.assertAlmostEqual(got[0]["pnl_pct"], 100 * (103.68 * 0.9995 / (100.1 * 1.0005) - 1), places=3)
        while not (t - t0) % 60 == 55:
            t += 5
            p.on_poll(t, {"KRW-AAA": quote(100.6, 100.7, acc=5000.0)})
        ev, _ = p.on_poll(t + 5, signal_quotes(m, t, acc=99999.0, bb=100.6, ba=100.7))
        self.assertEqual([e["ev"] for e in ev], ["entry"])


class Follow(unittest.TestCase):
    """읽는 종목이 돌면서 바뀐다(사용자 12/26 "고정하지 말고 변동되도록")."""

    def test_the_samples_stay_and_a_new_coin_is_no_false_alarm(self):
        both = {"KRW-AAA": MC, "KRW-BBB": MC}
        p = ob.Pilot(dict(PARAMS), both, list(both), version="v1")
        t = warm(p, list(both))
        p.follow(["KRW-AAA", "KRW-NEW"], {"KRW-AAA": MC, "KRW-NEW": MC}, "v2", t)
        ev, rows = p.on_poll(t, signal_quotes(["KRW-AAA", "KRW-BBB", "KRW-NEW"], t))
        self.assertEqual([(e["m"], e["ver"]) for e in ev], [("KRW-AAA", "v2")])                            # 남은 종목은 바로 산다
        self.assertEqual([(r["m"], r["bb"]) for r in rows], [("KRW-AAA", 100.0)])                         # 새 종목은 window 만큼 모은 뒤부터
        self.assertEqual(sorted(p.series), ["KRW-AAA", "KRW-NEW"])
        self.assertEqual(p.no_value(t + 60 + ob.NO_VALUE_SEC), ["KRW-AAA"])
        self.assertEqual(p.no_value(t + 61 + ob.NO_VALUE_SEC), ["KRW-AAA", "KRW-NEW"])

    def test_with_the_conditions_on_every_won_coin_is_read_and_new_listings_join(self):
        class Clock(object):
            t = 1798160400.0
            time = lambda self: self.t

            def __getattr__(self, k):
                return getattr(time, k)

            def sleep(self, sec):
                self.t += sec
        clock, asked, there = Clock(), [], ["BTC-AAA", "KRW-AAA", "KRW-BBB", "USDT-AAA"]

        def get(url):
            if not asked:
                raise OSError("끊김")                                                                      # 처음에 목록을 못 받아도 1분 뒤에 다시
            if clock.t < 1798160400.0 + 90:
                return []                                                                                  # 빈 답도 마찬가지
            return [{"market": m} for m in there + (["KRW-NEW"] if clock.t > 1798160400.0 + 1800 else [])]

        def fetch(markets):
            asked.append((clock.t - 1798160400.0, sorted(markets)))
            return {m: quote(100.0, 101.0, acc=clock.t - 1798160000.0) for m in markets}
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "score.json"), "w", encoding="utf-8") as f:
                json.dump({"pilot": {"poll_sec": 10}, "fit": {"range": 3.0}, "markets": {"KRW-AAA": MC}}, f)
            real = ob.krw_markets
            with mock.patch.object(ob, "time", clock), mock.patch.object(ob, "fetch_quotes", fetch), mock.patch.object(ob, "krw_markets", lambda: real(get)), \
                    mock.patch.dict(os.environ, {"OB_PILOT_MODE": "SHADOW", "OB_PILOT_STATE_DIR": td}), redirect_stdout(io.StringIO()) as buf:
                self.assertEqual(ob.main(["--markets", "KRW-AAA", "--max-polls", "580"]), 0)
            rows, minutes = [], []
            for fn in sorted(os.listdir(td)):
                if fn.startswith(("decisions_", "minutes_")):
                    with open(os.path.join(td, fn), encoding="utf-8") as f:
                        (rows if fn[0] == "d" else minutes).extend(json.loads(x) for x in f)
        change = [(t, ms) for i, (t, ms) in enumerate(asked) if i == 0 or ms != asked[i - 1][1]]
        self.assertEqual(change, [(0.0, ["KRW-AAA"]), (120.0, ["KRW-AAA", "KRW-BBB"]), (3720.0, ["KRW-AAA", "KRW-BBB", "KRW-NEW"])])
        self.assertEqual({m: min(r["t"] for r in rows if r["m"] == m) - 1798160400 for m in ("KRW-AAA", "KRW-BBB", "KRW-NEW")}, {"KRW-AAA": 1800, "KRW-BBB": 1980, "KRW-NEW": 5580})      # 30분을 모은 뒤 첫 3분째부터 적는다
        self.assertEqual({m: min(r["t"] for r in minutes if m in r["mid"]) - 1798160400 for m in ("KRW-AAA", "KRW-BBB", "KRW-NEW")}, {"KRW-AAA": 0, "KRW-BBB": 120, "KRW-NEW": 3720})      # 1분마다의 값은 읽기 시작한 때부터
        self.assertEqual(([r["t"] - 1798160400 for r in minutes], minutes[-1]["mid"]), ([60.0 * k for k in range(97)], {"KRW-AAA": 100.5, "KRW-BBB": 100.5, "KRW-NEW": 100.5}))
        self.assertTrue(all("value30" in r for r in rows))
        self.assertEqual({(r["t"] // 60 % 3, "score" in r) for r in rows}, {(0, False)})                   # 움직임이 없어 어느 종목도 직전 조건에 맞지 않았다
        self.assertIn("종목 원화 전부", buf.getvalue())
        self.assertIn("종목 목록을 새로 읽지 못했다", buf.getvalue())


class Recent(unittest.TestCase):
    """직전 조건(사용자 12/26 "9시 기준으로 초기화되는 걸 고르는 게 아니라 직전 얼마동안 어떤 거래량 이런 걸 체크해야")."""
    FIT = {"value24": 1e9, "range": 3.0, "spread30": 0.25}
    MID = 86400.0 * 20000

    def series(self, wide=0, value24=1e9, hi=103.0):
        """30분 동안 5초마다: 호가 차이 0.2%(앞의 wide 번은 1%), 값은 100 에서 시작해 한 번 hi 까지."""
        s = ob.Series(2000)
        for i in range(361):
            s.add(self.MID + 5 * i, (1, 1, 1, 1, 100.0, 101.0 if i < wide else 100.2), 1.0, None, hi if i == 200 else 100.0, value24)
        return s, self.MID + 1800

    def fits(self, s, now, fit=None):
        return s.fits(now, 1800, 14400, self.FIT if fit is None else fit)

    def test_each_condition(self):
        self.assertTrue(self.fits(*self.series()))
        self.assertFalse(self.fits(*self.series(value24=9.99e8)))                                          # 직전 24시간 거래대금
        self.assertFalse(self.fits(*self.series(value24=None)))                                            # 모르면 사지 않는다
        self.assertFalse(self.fits(*self.series(hi=102.9)))                                                # 직전 4시간의 움직임
        self.assertTrue(self.fits(*self.series(wide=180)))                                                 # 호가 차이는 30분의 가운데값: 잠깐 벌어진 것은 넘어간다
        self.assertFalse(self.fits(*self.series(wide=181)))
        self.assertTrue(self.fits(*self.series(value24=None, hi=100.0, wide=361), fit={}))                 # 조건을 쓰지 않는 설정이면 예전 그대로

    def test_old_moves_do_not_count(self):
        s, now = self.series(hi=100.0)
        k = int(now // ob.HALF)
        s.seed([(k - 9, 110.0, 100.0)])                                                                    # 4시간 30분보다 앞의 급등
        self.assertFalse(self.fits(s, now))
        s.seed([(k - 8, 101.0, 97.0)])
        self.assertAlmostEqual(s.swing(now, 14400), 100 * (101 / 97.0 - 1))
        self.assertTrue(self.fits(s, now))
        s.add(now + 86400 + ob.HALF, (1, 1, 1, 1, 100.0, 100.2), 1.0, None, 100.0, 1e9)
        self.assertEqual(sorted(s.hl), [k + 49])                                                           # 하루 지난 칸은 버린다

    def pilot(self, **over):
        ms = ["KRW-AAA", "KRW-BBB"]
        mc = {m: dict(MC, hl=[[int(self.MID // ob.HALF) - 2, 104.0, 100.0]]) for m in ms}
        return ob.Pilot(dict(PARAMS, hold_sec=14400, **over), mc, ms, style="taker", fit=self.FIT), ms

    def poll(self, p, t, value, spread=0.1, signal=False):
        acc = t % 86400.0 * 100 + 5000.0 * signal
        return p.on_poll(t, {m: quote(100.0, 100.0 + spread, *((20.0, 5.0) if signal else (10.0, 10.0)), trade_price=100.0, trade_ts=t, acc=acc, value24=v) for m, v in value.items()})

    def test_the_coin_is_chosen_anew_every_minute(self):
        p, ms = self.pilot()
        t = self.MID - 60
        self.poll(p, t, dict.fromkeys(ms, 2e9))
        self.assertIsNone(p.s["near"])                                                                     # 막 켰다: 아직 모른다
        while t < self.MID - 5:
            t += 5
            self.poll(p, t, dict.fromkeys(ms, 2e9))
        ev, rows = self.poll(p, self.MID, {"KRW-AAA": 2e9, "KRW-BBB": 9e8}, signal=True)
        self.assertEqual(([e["m"] for e in ev], p.near, p.s["near"], p.strong(t)), (["KRW-AAA"], ["KRW-AAA"], ["KRW-AAA"], {"KRW-AAA"}))      # BBB 도 신호는 켜졌지만 거래가 적다
        self.assertEqual([m for m, _ in p.last_cands], ["KRW-AAA"])                                        # 실주문에 넘기는 것도 같다
        for i in range(1, 24):
            self.poll(p, self.MID + 5 * i, {"KRW-AAA": 2e9, "KRW-BBB": 9e8})
        ev, rows = self.poll(p, self.MID + 120, {"KRW-AAA": 9e8, "KRW-BBB": 2e9}, signal=True)             # 2분 뒤 둘이 바뀌었다
        self.assertEqual(([e["m"] for e in ev], p.near, p.strong(t)), (["KRW-BBB"], ["KRW-BBB"], {"KRW-BBB"}))
        self.assertEqual([(r["m"], "score" in r) for r in rows], [("KRW-BBB", True)])

    def test_nothing_is_reset_at_nine(self):
        """09:00 KST(0시 UTC) 앞뒤 10분: 오늘 거래대금은 0 부터 다시 세지만 맞는 종목은 그대로다."""
        p, ms = self.pilot()
        got = []
        for i in range(-120, 121):
            ev, rows = self.poll(p, self.MID + 5 * i, dict.fromkeys(ms, 2e9))
            if p.decided:
                got.append(p.s["near"])
        self.assertEqual(got, [None] + [ms] * 20)

    def test_a_coin_that_does_not_fit_is_written_every_third_minute_without_a_score(self):
        p, ms = self.pilot()
        got = []
        for i in range(0, 12 * 8 + 1):
            got += [((r["t"] - int(self.MID)) // 60, r["m"][4:], "score" in r) for r in self.poll(p, self.MID + 5 * i, {"KRW-AAA": 2e9, "KRW-BBB": 9e8})[1]]
        self.assertEqual(got, [(k, "AAA", True) for k in (1, 2)] + [(3, "AAA", True), (3, "BBB", False)] + [(k, "AAA", True) for k in (4, 5)]
                         + [(6, "AAA", True), (6, "BBB", False)] + [(k, "AAA", True) for k in (7, 8)])

    def test_quiet_coins_raise_no_alarm_and_no_fitting_coin_is_counted(self):
        p, ms = self.pilot()
        self.assertEqual((p.none_near(self.MID), p.no_value(self.MID)), (0.0, []))
        t = self.MID
        while t <= self.MID + 60 + ob.NO_VALUE_SEC + 5:
            p.on_poll(t, {"KRW-AAA": quote(100.0, 100.1, value24=9e8), "KRW-BBB": quote(100.0, 100.1, value24=2e9)})     # 둘 다 거래대금을 못 읽는다
            t += 5
        self.assertEqual(p.no_value(t), ["KRW-BBB"])                                                       # AAA 는 거래가 적어 어차피 사지 않는다
        self.assertEqual(p.none_near(t), t - self.MID - 60)                                                # 값을 모으던 처음은 빼고
        for i in range(25):
            self.poll(p, t + 5 * i, dict.fromkeys(ms, 2e9))
        self.assertLess(p.none_near(t + 120), 60)

    def test_two_books_can_share_the_samples(self):
        p, ms = self.pilot()
        q = ob.Pilot(p.p, p.mcfg, ms, style="maker", fit=self.FIT)
        q.series = p.series
        for i in range(13):
            for x in (p, q):
                ev, rows = self.poll(x, self.MID + 5 * i, dict.fromkeys(ms, 2e9), signal=i == 12)
        self.assertEqual((len(p.series["KRW-AAA"].q), len(q.last_cands), q.last_cands == p.last_cands), (13, 2, True))


class Surged(unittest.TestCase):
    """급등을 뒤늦게 타지 않는다: 15분 사이에 3% 넘게 뛰고 아직 그 위에 있는 종목은 한 시간 동안 새로 사지 않는다(사용자 12/27). 천천히 오른 것은 산다."""
    A, B = "KRW-AAA", "KRW-BBB"

    def series(self, mids):
        """mids = [(분, 값)…] — 1분의 첫 읽기마다의 1호가 가운데."""
        s = ob.Series(100)
        for t, v in mids:
            s.add(60.0 * t + 3, (1, 1, 1, 1, v - 0.5, v + 0.5), 1.0)
        return s

    def test_what_is_left_of_a_surge(self):
        self.assertEqual((ob.Series(100).surge(), ob.Series(100).rise()), (None, None))
        jump = [(t, 1000.0 if t < 30 else 1050.0) for t in range(200)]
        for upto, mids, want in ((29, jump, 0.0), (30, jump, 5.0), (89, jump, 5.0), (90, jump, 0.0),                      # 뛰기 바로 앞 값에서 한 시간까지
                                 (40, jump[:36] + [(36, 1030.0)], 3.0), (40, jump[:36] + [(36, 990.0)], 0.0),              # 내려온 만큼은 뺀다
                                 (80, [(t, 1000.0 * 1.001 ** t) for t in range(80)], 100 * (1.001 ** 15 - 1)),             # 80분에 +8% 를 천천히: 15분어치만
                                 (50, [(0, 1000.0), (16, 1060.0)], 0.0), (50, [(0, 1000.0), (15, 1060.0)], 6.0),           # 15분 안에 뛴 것만
                                 (50, [(0, 1000.0), (5, 1040.0), (10, 1060.0), (50, 1070.0)], 6.0),                        # 그 뒤 천천히 더 오른 것은 급등에 넣지 않는다
                                 (50, [(0, 1100.0), (10, 1000.0), (24, 1010.0), (50, 1040.0)], 1.0),                       # 떨어지기 전의 높은 값은 급등이 아니다
                                 (65, [(0, 1000.0), (10, 1050.0), (65, 1050.0)], 0.0)):                                    # 한 시간보다 앞에서 시작한 것은 잊는다
            self.assertAlmostEqual(self.series([x for x in mids if x[0] <= upto]).surge(), want, places=9)

    def test_the_memory_is_one_hour_and_four_whatever_is_read(self):
        s = ob.Series(100)                                                                                 # 표본은 100초치만 두어도 네 시간 전의 값을 안다
        mid = lambda t: 1000.0 + (t % 700) / 7.0 + t / 100.0
        for t in range(3, 5 * 3600, 5):
            s.add(float(t), (1, 1, 1, 1, mid(t) - 0.5, mid(t) + 0.5), 1.0)
            if t % 420 == 3:                                                                               # 판단하는 때(그 분의 첫 읽기)
                self.assertAlmostEqual(s.rise(), 100 * (mid(t) / mid(max(3, t - 3600)) - 1), places=9)
                for sec, got in ((3600, s.surge()), (14400, s.surge(ob.LONG_SEC))):
                    ago = range(max(3, t - sec), t + 1, 60)
                    self.assertAlmostEqual(got, 100 * max(min(mid(t), mid(b)) / mid(a) - 1 for a in ago for b in range(a, min(t, a + 900) + 1, 60)), places=9)
            self.assertLessEqual(len(s.mt), 241)
        self.assertEqual((len(s.mt), len(s.mv), s.mt[0]), (241, 241, 5 * 3600 - 57 - 14400))
        s.add(5 * 3600 + 5400.0, (1, 1, 1, 1, 1999.5, 2000.5), 1.0)                                        # 한 시간 반 동안 못 읽었다: 그 사이에 언제 뛰었는지 모른다 → 급등으로 치지 않는다
        self.assertEqual((s.surge(), s.rise() > 60, 5 < s.surge(ob.LONG_SEC) < 11), (0.0, True, True))
        s.add(5 * 3600 + 90000.0, (1, 1, 1, 1, 2999.5, 3000.5), 1.0)
        self.assertEqual((len(s.mt), s.surge(ob.LONG_SEC), round(s.rise())), (2, 0.0, 50))

    def test_a_clock_that_goes_back(self):
        """켤 때의 시계가 20분 앞서 있다가 바로잡혔다: 앞으로의 값이 스무 분 동안 안 적히거나 차례가 뒤섞이지 않는다."""
        s, book = ob.Series(100), lambda v: (1, 1, 1, 1, v - 0.5, v + 0.5)
        for k, (t, v) in enumerate(((60, 1000.0), (120, 1000.0), (1300, 1000.0), (1360, 1000.0), (180, 1000.0), (240, 1040.0), (241, 1060.0), (230, 1030.0), (300, 1050.0))):
            s.add(float(t), book(v), 1.0)
            self.assertEqual(list(s.mt), sorted(s.mt), k)
        self.assertEqual((list(s.mt), list(s.mv)), ([60.0, 120.0, 180.0, 300.0], [1000.0, 1000.0, 1000.0, 1050.0]))
        self.assertAlmostEqual(s.surge(), 5.0)

    def pilot(self, limit=3, fit=None, **over):
        ms = [self.A, self.B]
        return ob.Pilot(dict(PARAMS, surge_pct=limit, **over), {m: MC for m in ms}, ms, style="taker", fit=fit)

    def poll(self, p, t, a, b=100.0, signal=(), acc=0.0):
        """a · b = 두 종목의 매수 1호가(호가 차이 0.1). 신호는 분마다 더 세진다: 한 창(1분) 앞의 신호와 견주어도 켜지게."""
        k = 2.0 ** (t // 60)
        return p.on_poll(t, {m: quote(bb, bb + 0.1, *((10.0 * k, 10.0 / k) if m in signal else (10.0, 10.0)), trade_price=bb, acc=acc + 5000.0 * (m in signal), value24=2e9)
                             for m, bb in ((self.A, a), (self.B, b))})

    def go(self, p, rises, off=()):
        """처음 1분은 100.05(가운데)에 머물고, 그 뒤 1분마다 A 가 그보다 rises 만큼(%) 위에 있다. 두 종목 다 신호가 켜져 있다(off = A 의 신호가 꺼진 분들) → 분마다 (살 것, 거른 것, 산 것). A 의 표시는 marks 에."""
        out, acc, self.marks = [], 0.0, []
        for t in range(0, 60, 5):
            self.poll(p, float(t), 100.0)
        for k, up in enumerate(rises):
            acc += 5000.0
            ev, _ = self.poll(p, 60.0 * (k + 1), 100.05 * (1 + up / 100.0) - 0.05, signal=(self.B,) if k in off else (self.A, self.B), acc=acc)
            out.append(([m[4:] for m, _ in p.last_cands], [m[4:] for m, _ in p.last_skips], [e["m"][4:] for e in ev if e["ev"] == "entry"]))
            self.marks.append(p.late.get(self.A))
            for i in range(1, 12):
                self.poll(p, 60.0 * (k + 1) + 5 * i, 100.05 * (1 + up / 100.0) - 0.05, acc=acc + 5000.0)
        return out

    def test_the_edge_and_the_way_back(self):
        both = ["AAA", "BBB"]
        self.assertEqual(self.go(self.pilot(), [3.0, 2.99, 2.99], off=(1,)), [(["BBB"], ["AAA"], ["BBB"]), (["BBB"], [], []), (both, [], ["AAA"])])      # 3% 안에서 신호가 새로 켜지면 바로 산다
        self.assertEqual(self.go(self.pilot(), [2.99]), [(both, [], both)])
        self.assertEqual(self.go(self.pilot(0), [9.0]), [(both, [], both)])                                                  # 0 = 보지 않는다
        self.assertEqual(self.go(self.pilot(5), [4.9, 5.0]), [(both, [], both), (["BBB"], ["AAA"], [])])
        self.assertEqual(self.go(self.pilot(), [-5.0, -5.0, -1.0]), [(both, [], both), (both, [], []), (["BBB"], ["AAA"], [])])      # 꺼졌다 되튄 것도 15분 저점에서 잰다

    def test_it_is_not_bought_on_the_way_down(self):
        """제3세션 12/27: +5 → +4 → +3 → +2.9% 로 떨어지는 동안 신호가 내내 켜져 있으면, 3% 안에 들어왔다고 사지 않는다. 꺼졌다 켜져야 새 신호다."""
        down, tags, both = [5.0, 4.0, 3.0, 2.9, 1.0, 1.0, 1.0], ["surge"] * 3 + ["after"] * 2 + [None] * 2, ["AAA", "BBB"]
        got = self.go(self.pilot(), down, off=(5,))
        self.assertEqual([(cands, skips) for cands, skips, _new in got], [(["BBB"], ["AAA"])] * 5 + [(["BBB"], []), (both, [])])
        self.assertEqual((["AAA" in new for _c, _s, new in got], self.marks), ([False] * 6 + [True], tags))
        got = self.go(self.pilot(0), down, off=(5,))                                                                         # 거르지 않을 때는 사되, 같은 표시를 남긴다
        self.assertEqual(([(cands, skips) for cands, skips, _new in got], got[0][2], self.marks), ([(both, [])] * 5 + [(["BBB"], []), (both, [])], both, tags))
        self.go(self.pilot(), [3.5, 1.0, 4.5])                                                                               # 신호가 켜진 채로 내려왔다가 다시 뛰면 다시 급등이다
        self.assertEqual(self.marks, ["surge", "after", "surge"])
        self.go(self.pilot(), [2.9, 1.0])                                                                                    # 급등한 적이 없으면 표시가 없다
        self.assertEqual(self.marks, [None, None])

    def test_a_minute_without_a_value_does_not_make_the_signal_new(self):
        p, real = self.pilot(), ob.Series.features
        blind = lambda s, now, *a: None if s is p.series[self.A] and now == 120.0 else real(s, now, *a)
        with mock.patch.object(ob.Series, "features", blind):
            got = self.go(p, [3.5, 2.0, 2.0])
        self.assertEqual(([["AAA" in xs for xs in x[:2]] for x in got], self.marks), ([[False, True], [False, False], [False, True]], ["surge", "surge", "after"]))

    # ---------------------------------------------------------------- 다시 띄워도 잊지 않는다
    def ran(self, p, prices, signal=lambda k: (), first=0, td=None):
        """first 분부터 분마다 A 의 매수 1호가를 prices 대로 → 판단 줄들. signal(k) = k 째 분에 신호가 켜진 종목들. td 가 있으면 1분마다의 값을 실제로 돌 때처럼 거기에 적는다."""
        rows = []
        for k, a in enumerate(prices):
            for i in range(0, 60, 5):
                t = 60.0 * (first + k) + i
                rows += self.poll(p, t, a, signal=signal(k) if i == 0 else (), acc=5000.0 * (first + k + (i > 0)))[1]
                line = p.fresh(t)
                self.assertEqual(line is None, i > 0, t)
                if td and line:
                    ob.append_lines(os.path.join(td, "minutes_19700101.jsonl"), [line])
        return rows

    def test_what_was_written_brings_back_what_was_known(self):
        """꺼지지 않고 돈 실행기와, 적어 둔 것을 되읽은 실행기가 같은 급등을 본다."""
        up = [100.0] * 5 + [104.0] * 3 + [101.0] * 4
        with tempfile.TemporaryDirectory() as td:
            p, q, now = self.pilot(), self.pilot(), 12 * 60.0
            self.ran(p, up, signal=lambda k: (self.A, self.B) if k >= 5 else (), td=td)
            self.assertEqual(q.recall(ob.read_back(td, now), now), 2)
            for m in (self.A, self.B):
                self.assertEqual((p.series[m].mt, p.series[m].mv, len(p.series[m].mt)), (q.series[m].mt, q.series[m].mv, 12))
            self.assertEqual((p.late, p.late4), ({self.A: "after"}, {self.A: "after"}))
            self.assertEqual((q.late, q.late4), (p.late, p.late4))
            self.assertEqual((q.t_on, q.last_cands, len(q.series[self.A].q)), ({}, [], 0))                 # 힘 · 표본은 되살리지 않는다: 30분은 그대로 사지 않는다
            for later, want in ((3540, {self.A: "after"}), (3541, {})):                                    # 마지막 줄(660초)이 한 시간을 넘으면 표시는 잊는다. 값은 네 시간까지 쓴다
                r = self.pilot()
                self.assertEqual((r.recall(ob.read_back(td, now + later), now + later), r.late, r.late4, len(r.series[self.A].mt)), (2, want, want, 12), later)
        lines = [(0.0, {self.A: 100.0, self.B: 1.0}, {self.A: "surge", self.B: "after"}, {self.A: "surge", self.B: "after"}), (60.0, {self.A: 100.0, self.B: 1.0}, {}, {self.A: "after"})]
        r = self.pilot()
        r.recall(lines, 100.0)                                                                             # 종목마다 마지막 줄의 표시만: BBB 의 신호는 꺼졌다
        self.assertEqual((r.late, r.late4), ({}, {self.A: "after"}))
        r = self.pilot()
        r.recall(lines[:1] + [(60.0, {self.B: 1.0}, {self.A: "surge"}, {})], 100.0)                        # AAA 는 마지막 분에 못 읽었다: 그 종목의 마지막 줄을 본다
        self.assertEqual((r.late, r.late4), ({self.A: "surge"}, {self.A: "surge"}))

    def test_a_low_between_the_written_rows_is_not_lost(self):
        """제3세션 12/28: 50 → 48 → 50원이 3분마다 적는 줄 사이에 있으면, 이어서 돈 것은 +4.2% 로 막는데 다시 띄운 것은 0% 로 알고 샀다. 어느 분에 바닥이 있어도 같아야 한다."""
        for low in range(5, 11):
            path = [50.0] * low + [48.0] + [50.0] * (14 - low)
            with tempfile.TemporaryDirectory() as td:
                p, q = self.pilot(), self.pilot()
                self.ran(p, path, td=td)
                q.recall(ob.read_back(td, 900.0), 900.0)
                for x in (p, q):
                    self.ran(x, [50.0], first=15)
                got = [x.series[self.A].surge() for x in (p, q)]
                self.assertEqual(got[0], got[1], low)
                self.assertAlmostEqual(got[1], 100 * (50.05 / 48.05 - 1), msg=low)

    def test_stopping_anywhere_changes_nothing_that_is_known_about_surges(self):
        """아무 때나 여러 번 다시 띄워도(꺼져 있던 시간 없이), 꺼지지 않고 돈 것과 1분마다의 값 · 급등한 폭이 늘 같다. 못 읽은 때가 섞여도."""
        rnd, near = random.Random(11), lambda x: [(t, v) for t, v in zip(x.mt, x.mv) if t >= x.mt[-1] - ob.LONG_SEC]      # noqa: E731  (그 앞의 하나는 급등을 재는 데 쓰지 않는다)
        for _ in range(4):
            stops, px = sorted(rnd.sample(range(20, 400), 4)), {self.A: 100.0, self.B: 50.0}
            with tempfile.TemporaryDirectory() as td:
                p, q = self.pilot(), self.pilot()
                for k in range(400):
                    if k in stops:
                        q = self.pilot()
                        q.recall(ob.read_back(td, 60.0 * k), 60.0 * k)
                    for i in (0, 25, 50):
                        t = 60.0 * k + i
                        for m in px:
                            px[m] *= 1 + rnd.gauss(0, 0.01)
                        got = {m: quote(v, v * 1.001, 10.0, 10.0, trade_price=v, acc=0.0, value24=2e9) for m, v in px.items() if rnd.random() < 0.9}
                        for x in (p, q):
                            x.on_poll(t, got)
                        line = q.fresh(t)
                        ob.append_lines(os.path.join(td, "minutes_19700101.jsonl"), [line] if line else [])
                    for m in px:
                        a, b = p.series[m], q.series[m]
                        self.assertEqual((near(a), a.surge(), a.surge(ob.LONG_SEC), a.rise()), (near(b), b.surge(), b.surge(ob.LONG_SEC), b.rise()), (k, m))
            self.assertGreater(len(near(p.series[self.A])), 235)

    def test_the_signal_that_was_held_back_stays_held_back_until_it_goes_off(self):
        """급등한 뒤라 거르던 신호가 있는 채로 다시 띄웠다. 급등은 이미 식었어도(+1%), 처음 값을 낼 때 신호가 아직 켜져 있으면 사지 않는다. 꺼졌다 켜지면 산다."""
        up, on = [100.0] * 2 + [104.0] * 2 + [101.0] * 2, lambda k: (self.A, self.B) if k >= 2 else ()
        with tempfile.TemporaryDirectory() as td:
            rows = self.ran(self.pilot(), up, signal=on, td=td)
            self.assertEqual([(r["t"], r.get("late")) for r in rows if r["m"] == self.A and r.get("late")], [(120, "surge"), (180, "surge"), (240, "after"), (300, "after")])
            for known, want in ((True, [[], [], [], [self.A]]), (False, [[], [self.A], [], [self.A]])):
                q, got = self.pilot(), []
                if known:
                    q.recall(ob.read_back(td, 360.0), 360.0)
                for k in range(6, 10):                                                                     # 6분: 아직 값이 없다 · 7분: 켜져 있다 · 8분: 꺼졌다 · 9분: 다시 켜졌다
                    rows = self.ran(q, [101.0], signal=lambda _: (self.A, self.B) if k != 8 else (self.B,), first=k)
                    got.append([m for m, _ in q.last_cands if m == self.A])
                    if k == 6:
                        self.assertEqual((rows, q.late, q.late4), ([],) + ((({self.A: "after"},) * 2) if known else ({}, {})))
                self.assertEqual(got, want)

    def test_two_restarts_in_a_row(self):
        """다시 띄운 지 30분이 안 돼(값을 못 내는 동안) 또 띄웠다. 그 사이의 급등도, 그 전부터 거르던 신호도 안다."""
        with tempfile.TemporaryDirectory() as td:
            self.ran(self.pilot(), [100.0, 104.0, 101.0], signal=lambda k: (self.A,), td=td)               # 1분에 뛰었고, 2분에는 식었지만 신호가 그대로다
            q = self.pilot(window_sec=1800)
            q.recall(ob.read_back(td, 180.0), 180.0)
            self.assertEqual(self.ran(q, [101.0] * 6 + [106.0] * 6, first=3, td=td), [])                   # 값은 하나도 못 냈다. 9분에 또 뛰었다
            r = self.pilot()
            self.assertEqual((r.recall(ob.read_back(td, 900.0), 900.0), r.late), (2, {self.A: "after"}))
            self.assertEqual(list(r.series[self.A].mt), [60.0 * k for k in range(15)])
            self.assertAlmostEqual(r.series[self.A].surge(), 100 * (106.05 / 100.05 - 1))

    def test_four_hours_are_only_written_down(self):
        """90분 전에 뛰어 그대로 머문 종목: 네 시간으로 재면 급등한 뒤지만 규칙은 한 시간이라 산다. 표시만 다르게 남는다."""
        def known():
            p = self.pilot()
            for k in range(90):
                p.series[self.A].mark(60.0 * k, 100.05 if k < 5 else 104.05)
            self.ran(p, [104.0], first=90)
            return p
        p = known()
        rows = self.ran(p, [104.0, 104.0, 100.5, 100.5, 100.5], signal=lambda k: (self.A, self.B) if k in (0, 2, 4) else (), first=91)
        self.assertEqual([(r["t"] // 60, r.get("late"), r.get("late4")) for r in rows if r["m"] == self.A], [(91, None, "surge"), (92, None, None), (93, None, None), (94, None, None), (95, None, None)])
        self.assertEqual(([m for m, _ in p.last_cands], p.last_skips, p.late, p.late4), ([self.A, self.B], [], {}, {}))
        p, got = known(), []
        for k, a in ((91, 104.0), (92, 101.0)):                                                            # 신호가 켜진 채로 내려왔다
            self.ran(p, [a], signal=lambda _: (self.A, self.B), first=k)
            got.append((p.late, dict(p.late4), p.last_skips, self.A in dict(p.last_cands)))
        self.assertEqual(got, [({}, {self.A: "surge"}, [], True), ({}, {self.A: "after"}, [], True)])

    def test_reading_back_takes_only_what_it_needs(self):
        day = 1798329600.0                                                                                 # 2026-12-27 00:00 UTC
        row = lambda t, m="KRW-AAA", **more: dict({"t": t, "m": m, "bb": 100.0, "ba": 102.0}, **more)
        line = lambda t, mid=None, **more: dict({"t": t, "mid": mid or {"KRW-AAA": 7.0, "KRW-BBB": 8.0}}, **more)
        one = lambda t, m="KRW-AAA", late=None, late4=None: (t, {m: 101.0}, {m: late}, {m: late4})
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(list(ob.read_back(td, day)), [])                                              # 처음 켰다: 파일이 없다
            ob.append_lines(os.path.join(td, "decisions_20261226.jsonl"), [row(int(day) - 11000, late="after", late4="surge"), row(int(day) - 10800), row(int(day) - 60, value30=5.0)])
            ob.append_lines(os.path.join(td, "decisions_20261227.jsonl"), [row(int(day), "KRW-BBB"), row(int(day) + 7200, late4="surge")])
            ob.append_lines(os.path.join(td, "decisions_20261225.jsonl"), [row(int(day) - 60, "KRW-CCC")])
            with open(os.path.join(td, "decisions_20261227.jsonl"), "a", encoding="utf-8") as f:
                f.write('{"t": 1798336800, "m": "KRW-AAA", "bb"\n\n[]\n{"t": 1798336800, "m": "KRW-AAA"}\n{"t": 1798336800, "bb": 1, "ba": 1}\n{"t": 1798336800, "m": "KRW-AAA", "bb": null, "ba": 1}\n[1798336800, 1798336800]\n')
                f.write(json.dumps(row(int(day) + 7260)) + "\n" + '{"t": 17983')                           # 쓰다 만 줄에서 끝났다
            now = day + 3600.0
            want = [one(day - 10800), one(day - 60), one(day, "KRW-BBB"), one(day + 7200, late4="surge"), one(day + 7260)]
            self.assertEqual(list(ob.read_back(td, now)), want)                                            # 1분마다 적지 않던 판에서 넘어왔다: 판단 줄에서
            self.assertEqual(list(ob.read_back(td, day + 7200, 3600)), want[3:])
            p = self.pilot()
            self.assertEqual((p.recall(ob.read_back(td, now), now), list(p.series[self.A].mt), list(p.series[self.B].mt), p.late4), (2, [day - 10800, day - 60], [day], {}))      # 앞날의 줄은 쓰지 않는다
            self.assertEqual(self.pilot().recall([(1.0, {"KRW-없다": 1.0}, {}, {})], 2.0), 0)
            ob.append_lines(os.path.join(td, "decisions_20261228.jsonl"), [row(int(day) + 86400, late="surge"), row(int(day) + 86460, late4="after")])
            self.assertEqual([[*x[2].values(), *x[3].values()] for x in ob.read_back(td, day + 86500, 600)], [["surge", "surge"], [None, "after"]])      # 네 시간 표시를 적지 않던 판(12/27)의 줄은 한 시간 것으로 안다
            # 1분마다 적은 것이 있으면 그것을 쓰고, 그보다 앞만 판단 줄에서
            ob.append_lines(os.path.join(td, "minutes_20261227.jsonl"), [line(day + 30.5, late={"KRW-AAA": "surge"}, late4={"KRW-AAA": "surge"}), line(day + 90.25)])
            with open(os.path.join(td, "minutes_20261227.jsonl"), "a", encoding="utf-8") as f:
                f.write('{"t": 1798329700.0, "mid": {"KRW-AAA": 7.\n\n{"t": 1798329700.0}\n{"t": 1798329700.0, "mid": null}\n')
            ob.append_lines(os.path.join(td, "minutes_20261227.jsonl"), [line(day + 150.0, {"KRW-BBB": 9.0})])
            mid = {"KRW-AAA": 7.0, "KRW-BBB": 8.0}
            mine = [(day + 30.5, mid, {"KRW-AAA": "surge"}, {"KRW-AAA": "surge"}), (day + 90.25, mid, {}, {}), (day + 150.0, {"KRW-BBB": 9.0}, {}, {})]
            self.assertEqual(list(ob.read_back(td, now)), want[:3] + mine)
            self.assertEqual(list(ob.read_back(td, day + 14300.0)), want[1:3] + mine)
            self.assertEqual(list(ob.read_back(td, day + 14400.0)), mine)                                  # 네 시간 앞까지 닿으면 큰 파일(판단 줄, 하루 수십 MB)은 열지 않는다
            ob.append_lines(os.path.join(td, "minutes_20261226.jsonl"), [line(day - 10790.0)])
            self.assertEqual(list(ob.read_back(td, now)), [(day - 10790.0, mid, {}, {})] + mine)

    def test_only_what_is_needed_is_kept(self):
        now = 1798329600.0 + 100                                                                           # 2026-12-27
        with tempfile.TemporaryDirectory() as td:
            for fn in ("minutes_20261225.jsonl", "minutes_20261226.jsonl", "minutes_20261227.jsonl", "decisions_20261212.jsonl", "decisions_20261213.jsonl", "decisions_20261226.jsonl",
                       "decisions_20261201.jsonl.gz", "ledger_live.jsonl", "minutes.txt"):
                open(os.path.join(td, fn), "w").close()
            ob.prune(td, now, 14)
            self.assertEqual(sorted(os.listdir(td)), ["decisions_20261201.jsonl.gz", "decisions_20261213.jsonl", "decisions_20261226.jsonl", "ledger_live.jsonl", "minutes.txt",
                                                      "minutes_20261226.jsonl", "minutes_20261227.jsonl"])

    def test_the_mark_is_written_with_the_values(self):
        for limit in (3, 0):
            p, rows = self.pilot(limit), []
            for t in range(0, 60, 5):
                self.poll(p, float(t), 100.0)
            for t, a in ((60.0, 104.0), (120.0, 101.0)):
                rows += self.poll(p, t, a, signal=(self.A, self.B), acc=5000.0 * t / 60)[1]
                for i in range(1, 12):
                    self.poll(p, t + 5 * i, a, acc=5000.0 * t / 60 + 5000.0)
            self.assertEqual([(r["t"], r["m"], r.get("late")) for r in rows], [(60, self.A, "surge"), (60, self.B, None), (120, self.A, "after"), (120, self.B, None)])

    def test_a_slow_climb_is_bought(self):
        """1분에 +0.19% 씩 오른다: 한 시간이면 +11% 지만 15분에는 +2.9% 다."""
        p, acc = self.pilot(), 0.0
        for k in range(63):
            on = (self.A,) if k in (0, 62) else ()
            acc += 5000.0
            self.poll(p, 60.0 * k, 100.0 * 1.0019 ** k, signal=on, acc=acc)
            for i in range(1, 12):
                self.poll(p, 60.0 * k + 5 * i, 100.0 * 1.0019 ** k, acc=acc)
        self.assertEqual(([m for m, _ in p.last_cands], [m for m, _ in p.last_skips]), ([self.A], []))
        self.assertGreater(p.series[self.A].rise(), 11)
        self.assertLess(p.series[self.A].surge(), 3)

    def test_the_skipped_are_in_the_same_order_as_the_bought(self):
        for jump, name in ((4.0, "last_skips"), (0.0, "last_cands")):
            p = self.pilot()
            for t in range(0, 60, 5):
                self.poll(p, float(t), 100.0)
            p.on_poll(60.0, {m: quote(100.0 + jump, 100.1 + jump, 10.0 * k, 10.0 / k, trade_price=100.0, acc=5000.0, value24=2e9) for m, k in ((self.A, 2.0), (self.B, 4.0))})
            got = getattr(p, name)
            self.assertEqual(([m for m, _ in got], got[0][1]["score"] > got[1][1]["score"], len(p.last_skips) + len(p.last_cands)), ([self.B, self.A], True, 2))

    def test_strength_and_the_list_of_coins_do_not_see_it(self):
        """거르는 것은 새로 사는 일뿐이다: 힘(꺾이면 팔기) · 직전 조건에 맞는 종목 · 적는 줄은 규칙이 없을 때와 같다."""
        seen = []
        for limit in (3, 0):
            p = self.pilot(limit, fit={"value24": 1e9})
            self.go(p, [3.5])
            seen.append((p.near, p.s["near"], p.t_on, p.t_from, p.strong(60.0)))
        self.assertEqual(seen[0], seen[1])
        self.assertEqual(seen[0], ([self.A, self.B], [self.A, self.B], {self.A: 60.0, self.B: 60.0}, {self.A: 60.0, self.B: 60.0}, {self.A, self.B}))

    def test_what_is_held_is_sold_the_same_way(self):
        """산 뒤에 3% 넘게 뛰었다: 신호가 켜져 있는 동안 두고, 꺼진 뒤 꺾이면 판다 — 규칙이 있든 없든 같은 때 같은 값에."""
        got = []
        for limit in (3, 0):
            p, ev = self.pilot(limit, fade_sec=600, hold_sec=14400, stop=0.02, max_open=1), []
            for t in range(0, 60, 5):
                self.poll(p, float(t), 100.0)
            acc = 0.0
            for k in range(1, 9):                                                                          # 1분에 사서 분마다 +0.6%, 신호는 7분째까지. 8분째에 0.4% 내린다
                acc += 5000.0
                bb = 100.0 + 0.6 * (k - 1) if k < 8 else 103.2
                for i in range(12):
                    ev += self.poll(p, 60.0 * k + 5 * i, bb, signal=(self.A,) if k < 8 and i == 0 else (), acc=acc)[0]
            got.append([(e["ev"], e["m"], e["t"], e.get("why"), e.get("px_out")) for e in ev])
        self.assertEqual(got[0], got[1])
        self.assertEqual(got[0], [("entry", self.A, 60.0, None, None), ("exit", self.A, 485.0, "turn", 103.2)])      # 그림자는 팔지 먼저 보고 그 분의 신호를 낸다 → 한 번 뒤

    def test_both_books_follow_it_and_the_time_a_signal_has_been_on(self):
        p, q = self.pilot(), self.pilot()
        q.style, q.series = "maker", p.series
        for t in range(0, 60, 5):
            for x in (p, q):
                self.poll(x, float(t), 100.0)
        acc = 0.0
        for k, (sig, want) in enumerate((((self.A, self.B), {self.A: 60.0, self.B: 60.0}), ((self.A,), {self.A: 60.0}), ((), {}), ((self.A,), {self.A: 240.0}))):
            acc += 5000.0
            t = 60.0 * (k + 1)
            for x in (p, q):
                self.poll(x, t, 103.2, signal=sig, acc=acc)
                self.assertEqual((x.t_from, [m for m, _ in x.last_skips], self.A in x.s["open"] or self.A in x.s["pending"]), (want, [self.A] if self.A in sig else [], False))
            for i in range(1, 12):
                for x in (p, q):
                    self.poll(x, t + 5 * i, 103.2, acc=acc + 5000.0)


class Broken(unittest.TestCase):
    """한 종목의 값이 깨져 오면 그 종목만 건너뛴다(제3세션 2026-12-31: 한 종목의 잔량이 빠지면 같은 읽기의 뒤쪽 종목까지 신호를 내지 못했다)."""
    MS = ["KRW-AAA", "KRW-BBB", "KRW-CCC"]
    BAD = [(key, v) for key in ("bid_price", "bid_size", "ask_price", "ask_size") for v in (None, "x", -1.0, float("nan"), float("inf"), GONE)]

    def test_only_the_broken_coin_is_skipped(self):
        for key, v in self.BAD:
            for level in (0, 14):
                with self.subTest(key=key, v=v, level=level):
                    p = ob.Pilot(dict(PARAMS), {m: MC for m in self.MS}, self.MS, style="taker")
                    t = warm(p, self.MS)
                    p.on_poll(t - 1, signal_quotes(self.MS, t - 1))                                        # 바로 앞의 읽기에서는 셋 다 신호의 모습이다(아직 그 분의 판단은 끝났다)
                    self.assertEqual((p.broken, p.decided), ([], False))
                    qs = signal_quotes(self.MS, t)
                    qs["KRW-BBB"]["units"] = broken(qs["KRW-BBB"]["units"], key, v, level)
                    ev, _ = p.on_poll(t, qs)
                    priced = level == 14 or key.endswith("size")
                    self.assertEqual((p.broken, p.decided, sorted(p.last_quotes)), (["KRW-BBB"], True, self.MS if priced else ["KRW-AAA", "KRW-CCC"]))
                    self.assertEqual([m for m, _ in p.last_cands], ["KRW-AAA", "KRW-CCC"])                 # 앞 표본의 신호로도 사지 않는다
                    self.assertEqual([(e["ev"], e["m"]) for e in ev], [("entry", "KRW-AAA"), ("entry", "KRW-CCC")])
                    self.assertEqual([p.series[m].t_last for m in self.MS], [t, t - 1, t])                 # 깨진 읽기는 표본에 남지 않는다
                    self.assertEqual(sorted(ob.top_of_book(qs)), sorted(p.last_quotes))
                    p.on_poll(t + 5, signal_quotes(self.MS, t + 5))                                        # 다음에 제대로 오면 이어진다
                    self.assertEqual((p.broken, sorted(p.last_quotes), p.series["KRW-BBB"].t_last), ([], self.MS, t + 5))

    def test_what_is_held_is_sold_when_only_a_size_is_broken(self):
        for key, v in self.BAD:
            with self.subTest(key=key, v=v):
                p = ob.Pilot(dict(PARAMS), {"KRW-AAA": MC}, ["KRW-AAA"], style="taker")
                t = warm(p, ["KRW-AAA"])
                p.on_poll(t, signal_quotes(["KRW-AAA"], t))
                qs = {"KRW-AAA": quote(90.0, 91.0, acc=5000.0)}
                qs["KRW-AAA"]["units"] = broken(qs["KRW-AAA"]["units"], key, v)
                ev, _ = p.on_poll(t + 5, qs)
                self.assertEqual([(e["ev"], e["why"]) for e in ev], [("exit", "stop")] if key.endswith("size") else [])
                ev, _ = p.on_poll(t + 10, {"KRW-AAA": quote(90.0, 91.0, acc=5000.0)})
                self.assertEqual([(e["ev"], e["why"]) for e in ev], [] if key.endswith("size") else [("exit", "stop")])      # 1호가를 못 읽었으면 읽히는 대로

    def test_a_trade_time_far_ahead_is_not_believed(self):
        """마지막 체결 시각이 앞날로 온다(제3세션 1/1). 아주 크면 날짜를 못 내어 같은 읽기의 뒤쪽 종목까지 멈췄고, 내일이면 그날 합을 통째로 더한 뒤 진짜 값을 모두 '옛 응답' 으로 버려 다시 띄울 때까지 사지 못했다."""
        for far, believed in ((ob.FUTURE_SEC, True), (ob.FUTURE_SEC + 1, False), (86400.0, False), (1e12, False), (1e15, False), (1e300, False)):
            with self.subTest(far=far):
                p = ob.Pilot(dict(PARAMS), {m: MC for m in self.MS}, self.MS, style="taker")
                t = warm(p, self.MS)
                qs, mine = signal_quotes(self.MS, t), lambda: list(p.series["KRW-BBB"].rows())[-1][7:]
                qs["KRW-BBB"]["trade_ts"] = t + far
                ev, _ = p.on_poll(t, qs)
                self.assertEqual([(e["ev"], e["m"]) for e in ev], [("entry", m) for m in self.MS if believed or m != "KRW-BBB"])
                self.assertEqual((p.broken, p.series["KRW-BBB"].t_last, mine()), ([], t, (5000.0, True) if believed else (0.0, False)))      # 호가는 받고, 거래대금만 못 읽은 것이다
                for i in range(1, 25):                                                                      # 다음 읽기부터 제대로 온다
                    ev, _ = p.on_poll(t + 5 * i, {m: dict(quote(100.0, 101.0, 20.0 + 20 * (i == 24), 5.0, acc=5000.0 + 100 * i), trade_ts=t + 5 * i - 1) for m in self.MS})
                    self.assertEqual(mine(), (5000.0 + 100 * i, True))
                self.assertEqual([(e["ev"], e["m"]) for e in ev], [] if believed else [("entry", "KRW-BBB")])      # 2분 뒤의 새 신호에는 산다(1분 뒤에는 견줄 1분 전 값이 그 못 읽은 것이라 넘긴다)

    def missing(self, p, t, back=5, key="bid_size", lit=True, bad=True, **px):
        """t 에서 판단한다. 바로 앞(back 초)의 읽기까지 셋 다 1분에 매수 잔량이 두 배, 매도 잔량이 절반이 되어 신호의 모습이고(lit 가 아니면 BBB 는 그대로다), 판단하는 읽기에서는 BBB 의 잔량 하나가 빠졌다(bad)."""
        def read(s, k, m):
            k = k if lit or m != "KRW-BBB" else 0
            return quote(100.0, 101.0, 10.0 * 2 ** k, 10.0 / 2 ** k, acc=100.0 * s)
        k = int(t // 60)
        for s in [x for x in range(int(t) - 55, int(t) - back, 5)] + [t - back]:
            p.on_poll(float(s), {m: read(s, k - (s < t - back), m) for m in self.MS})
        qs = {m: read(t, k, m) for m in self.MS}
        if bad:
            qs["KRW-BBB"]["units"] = broken(qs["KRW-BBB"]["units"], key, None, 14)
        return p.on_poll(float(t), qs)

    def test_a_signal_seen_only_in_the_sample_before_is_not_new_strength(self):
        """판단하는 읽기에서 잔량이 빠졌다. 앞 표본이 신호의 모습이어도 '힘이 붙어 있다' 를 새로 적지 않는다(제3세션 1/1: 새로 적는 바람에 꺾임 매도가 미뤄졌다)."""
        others = ["KRW-AAA", "KRW-CCC"]
        for back in (1, 3, 8):
            for key in ("bid_size", "ask_size"):
                with self.subTest(back=back, key=key):
                    p = ob.Pilot(dict(PARAMS), {m: MC for m in self.MS}, self.MS, style="taker")
                    warm(p, self.MS)
                    p.on_poll(60.0, {m: quote(100.0, 101.0, acc=0.0) for m in self.MS})
                    self.missing(p, 120, back, key)
                    self.assertEqual((p.broken, p.decided, p.series["KRW-BBB"].t_last, [m for m, _ in p.last_cands]), (["KRW-BBB"], True, 120 - back, others))
                    self.assertEqual((sorted(p.strong(120)), sorted(p.t_on), sorted(p.t_from)), (others, others, self.MS))      # 신호가 켜진 때(t_from)는 예전처럼 이때부터 센다: 사지는 않았어도 다음 분에 새 신호인 것은 아니다
                    p = ob.Pilot(dict(PARAMS), {m: MC for m in self.MS}, self.MS, style="taker")
                    warm(p, self.MS)
                    p.on_poll(60.0, {m: quote(100.0, 101.0, acc=0.0) for m in self.MS})
                    self.missing(p, 120, back, bad=False)
                    self.assertEqual((sorted(p.strong(120)), set(p.t_on.values())), (self.MS, {120.0}))
                    for k in range(3, 9):                                                                   # 여섯 번 이어서 그렇다: 제대로 본 마지막 때부터 5분이 넘으면 힘이 없는 것이다
                        self.missing(p, 60 * k, back, key)
                        self.assertEqual((p.t_on["KRW-BBB"], p.t_from["KRW-BBB"], "KRW-BBB" in p.strong(60 * k)), (120.0, 120.0, k < 8), k)
                    self.missing(p, 540, back, key, lit=False)                                              # 앞 표본에서 신호가 꺼졌으면 꺼진 것이다
                    self.assertEqual([m for x in (p.t_on, p.t_from) for m in sorted(x)], others * 2)

    def test_a_turn_is_not_put_off_by_the_sample_before(self):
        """꼭대기에서 0.5% 내려왔는데, 분마다 판단하는 읽기에서만 잔량이 빠진다. 마지막으로 신호를 제대로 본 때부터 5분이면 판다. 예전에는 앞 표본으로 끝없이 미뤘다."""
        p = ob.Pilot(dict(Turn.P), {"KRW-AAA": MC}, ["KRW-AAA"], style="taker")
        t = t0 = warm(p, ["KRW-AAA"])
        self.assertEqual([e["ev"] for e in p.on_poll(t, signal_quotes(["KRW-AAA"], t, ba=100.1))[0]], ["entry"])
        got = []
        while not got and t < t0 + 1200:
            t += 5
            bb, k = 101.5 if t == t0 + 5 else 101.0, 1 + (t - t0) / 60.0                                    # 잔량만 보면 늘 신호의 모습이다(1분마다 두 배 · 절반)
            q = quote(bb, bb + 0.1, 10.0 * 2 ** k, 10.0 / 2 ** k, acc=5000.0 + 100 * (t - t0))
            if (t - t0) % 60 == 0:
                q["units"] = broken(q["units"], "bid_size", None, 14)
            got = p.on_poll(t, {"KRW-AAA": q})[0]
        self.assertEqual(([(e["why"], e["px_out"]) for e in got], t - t0), ([("turn", 101.0)], ob.STRONG_SEC + 5))

    def test_a_book_with_one_side_is_not_broken(self):
        """살 사람이나 팔 사람이 없어 0 이 온 것은 깨진 것이 아니다: 예전처럼 신호 없이 지나가고, 살 사람이 있으면 파는 쪽은 그 값을 안다."""
        for bb, ba, seen in ((0.0, 101.0, []), (100.0, 0.0, ["KRW-AAA"]), (101.0, 100.0, ["KRW-AAA"])):
            p, qs = ob.Pilot(dict(PARAMS), {}, ["KRW-AAA"]), {"KRW-AAA": {"units": units(bb, ba, [1.0], [1.0]), "trade_price": None}, "KRW-BBB": {"units": []}}
            p.on_poll(0.0, qs)
            self.assertEqual((p.broken, p.last_quotes, sorted(ob.top_of_book(qs))), ([], {}, seen))

    def test_a_broken_answer_for_one_coin_leaves_the_others(self):
        def read(change, which):
            books = [{"market": m, "timestamp": 5000, "orderbook_units": units(100.0, 101.0, [1.0], [1.0])} for m in self.MS]
            ticks = [{"market": m, "trade_price": 100.5, "trade_timestamp": 2000, "acc_trade_price": 77.0, "acc_trade_price_24h": 99.0} for m in self.MS]
            change({"orderbook": books, "ticker": ticks}[which])
            return ob.fetch_quotes(self.MS, get=lambda url: ticks if "/ticker" in url else books)
        good = read(lambda xs: None, "ticker")
        self.assertEqual({k: v for k, v in good["KRW-AAA"].items() if k != "units"}, {"ts": 5000, "trade_price": 100.5, "trade_ts": 2.0, "acc": 77.0, "value24": 99.0})
        for key, to in (("trade_price", "trade_price"), ("trade_timestamp", "trade_ts"), ("acc_trade_price", "acc"), ("acc_trade_price_24h", "value24")):
            for v in (None, "x", -1.0, float("nan"), float("inf"), GONE):
                with self.subTest(key=key, v=v):
                    got = read(lambda xs: xs.__setitem__(0, broken(xs, key, v)[0]), "ticker")
                    self.assertEqual(got, dict(good, **{"KRW-AAA": dict(good["KRW-AAA"], **{to: None})}))
        for x in (None, "x", {}, {"market": None}):
            self.assertEqual(read(lambda xs: xs.__setitem__(0, x), "ticker"), dict(good, **{"KRW-AAA": dict(good["KRW-AAA"], trade_price=None, trade_ts=None, acc=None, value24=None)}))
            self.assertEqual(read(lambda xs: xs.__setitem__(0, x), "orderbook"), {m: good[m] for m in self.MS[1:]})
            with self.assertRaises(ValueError):                                                              # 답이 통째로 이상하면 못 읽은 것이다
                read(lambda xs: xs.__setitem__(slice(None), [x] * 3), "orderbook")


class Program(unittest.TestCase):
    def run_main(self, argv, env, fetch=None):
        old_env = {k: os.environ.get(k) for k in ("OB_PILOT_MODE", "OB_PILOT_STATE_DIR", "OB_PILOT_CONFIG", "OB_PILOT_ENV_FILE")}
        old_fetch = ob.fetch_quotes
        os.environ.update(env)
        if fetch:
            ob.fetch_quotes = fetch
        buf = io.StringIO()
        try:
            with redirect_stdout(buf):
                rc = ob.main(argv)
        finally:
            ob.fetch_quotes = old_fetch
            for k, v in old_env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        return rc, buf.getvalue()

    def test_wide_spread_markets_are_skipped_but_still_signal(self):
        p = self.make_pilot = ob.Pilot(dict(PARAMS, max_spread_pct=0.5), {"KRW-AAA": MC}, ["KRW-AAA"])
        t = warm(p, ["KRW-AAA"])
        ev, rows = p.on_poll(t, signal_quotes(["KRW-AAA"], t))                                             # 호가 차이 1% > 0.5%
        self.assertEqual(ev, [])
        self.assertEqual([m for m, _ in p.last_cands], ["KRW-AAA"])                                        # 신호는 실주문 쪽에 그대로 넘긴다
        self.assertTrue(p.decided)
        self.assertEqual(p.last_quotes["KRW-AAA"][:2], (100.0, 101.0))
        p.on_poll(t + 5, signal_quotes(["KRW-AAA"], t + 5))
        self.assertFalse(p.decided)                                                                        # 같은 분에는 판단하지 않는다

    def test_this_file_has_no_order_code(self):
        with open(os.path.join(SRC, "ob_pilot.py"), encoding="utf-8") as f:
            src = f.read()
        for word in ("/orders", "Authorization", "ACCESS_KEY", "SECRET_KEY", "jwt", "POST", "hmac", "/accounts"):
            self.assertNotIn(word, src)                                                                    # 주문 · 계좌 · 키를 쓰는 코드가 없다

    def test_unknown_mode_does_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            rc, out = self.run_main([], {"OB_PILOT_MODE": "PAPER", "OB_PILOT_STATE_DIR": os.path.join(td, "st")},
                                    fetch=lambda m: self.fail("시세를 읽으면 안 된다"))
            self.assertEqual(rc, 2)
            self.assertIn("SHADOW 또는 LIVE", out)
            self.assertFalse(os.path.exists(os.path.join(td, "st")))

    def test_live_without_score_settings_does_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            rc, out = self.run_main(["--max-polls", "1"], {"OB_PILOT_MODE": "LIVE", "OB_PILOT_STATE_DIR": td},
                                    fetch=lambda m: self.fail("시세를 읽으면 안 된다"))
            self.assertEqual(rc, 2)
            self.assertIn("점수 설정", out)

    def test_live_without_keys_does_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "score.json"), "w", encoding="utf-8") as f:
                json.dump({"version": "t", "markets": {"KRW-AAA": MC}}, f)
            env = {"OB_PILOT_MODE": "LIVE", "OB_PILOT_STATE_DIR": td, "OB_PILOT_ENV_FILE": os.path.join(td, "없는.env")}
            saved = {k: os.environ.pop(k) for k in ("OB_PILOT_ACCESS_KEY", "OB_PILOT_SECRET_KEY", "UPBIT_ACCESS_KEY", "UPBIT_SECRET_KEY") if k in os.environ}
            try:
                rc, out = self.run_main(["--max-polls", "1"], env, fetch=lambda m: self.fail("시세를 읽으면 안 된다"))
            finally:
                os.environ.update(saved)
            self.assertEqual(rc, 2)
            self.assertIn("API 키가 없다", out)
            self.assertFalse(os.path.exists(os.path.join(td, "state_live.json")))

    def test_bad_config_does_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "score.json"), "w", encoding="utf-8") as f:
                json.dump({"pilot": {"order_krw": 100}}, f)
            rc, out = self.run_main(["--max-polls", "1"], {"OB_PILOT_MODE": "SHADOW", "OB_PILOT_STATE_DIR": td},
                                    fetch=lambda m: self.fail("시세를 읽으면 안 된다"))
            self.assertEqual(rc, 2)
            self.assertIn("설정이 틀렸다", out)

    def test_a_short_run_writes_state_and_survives_a_failed_read(self):
        calls = {"n": 0}

        def fetch(markets):
            calls["n"] += 1
            if calls["n"] == 1:
                raise OSError("끊김")
            return {m: quote(100.0, 101.0, acc=1.0) for m in markets}
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "score.json"), "w", encoding="utf-8") as f:
                json.dump({"version": "t", "pilot": {"poll_sec": 0.01}, "markets": {"KRW-AAA": MC}}, f)
            rc, out = self.run_main(["--max-polls", "3", "--markets", "KRW-AAA"], {"OB_PILOT_MODE": "SHADOW", "OB_PILOT_STATE_DIR": td}, fetch=fetch)
            self.assertEqual(rc, 0)
            self.assertIn("못 읽음", out)
            for b in ob.BOOKS:
                with open(os.path.join(td, ob.STATE_FMT % b), encoding="utf-8") as f:
                    st = json.load(f)
                self.assertEqual((st["open"], st["cum_pnl"], st["halted"]), ({}, 0.0, False))
            rc, out = self.run_main(["--status"], {"OB_PILOT_MODE": "SHADOW", "OB_PILOT_STATE_DIR": td})
            self.assertIn("[ob_pilot 그림자 taker] 누적 손익 +0원", out)
            self.assertIn("[ob_pilot 그림자 maker]", out)

    def test_fetch_merges_orderbook_and_ticker_and_tolerates_a_ticker_failure(self):
        def get(url):
            if "/orderbook" in url:
                return [{"market": "KRW-AAA", "timestamp": 1800147600123, "orderbook_units": units(100.0, 101.0, [1], [1])}]
            return [{"market": "KRW-AAA", "trade_price": 100.5, "trade_timestamp": 2000, "acc_trade_price": 77.0, "acc_trade_price_24h": 99.0}]
        q = ob.fetch_quotes(["KRW-AAA"], get=get)["KRW-AAA"]
        self.assertEqual((q["trade_price"], q["trade_ts"], q["acc"], q["value24"], len(q["units"]), q["ts"]), (100.5, 2.0, 77.0, 99.0, 1, 1800147600123))

        def get2(url):
            if "/ticker" in url:
                raise OSError("x")
            return [{"market": "KRW-AAA", "orderbook_units": units(100.0, 101.0, [1], [1])}]
        q = ob.fetch_quotes(["KRW-AAA"], get=get2)["KRW-AAA"]
        self.assertEqual((q["trade_price"], q["acc"], q["ts"]), (None, None, None))                      # 업비트가 호가의 시각을 주지 않아도 읽는다

    def test_answers_are_read_packed_or_plain(self):
        for headers, body in (({"content-encoding": "gzip"}, gzip.compress('{"a": "가"}'.encode("utf-8"))), ({}, '{"a": "가"}'.encode("utf-8"))):
            r = mock.MagicMock(headers=headers)
            r.__enter__.return_value = r
            r.read.return_value = body
            with mock.patch.object(ob.urllib.request, "urlopen", return_value=r) as opened:
                self.assertEqual(ob.http_json("https://x/y"), {"a": "가"})
            self.assertEqual(opened.call_args[0][0].get_header("Accept-encoding"), "gzip")

    def test_a_delisted_coin_does_not_hide_the_others(self):
        """업비트는 없는 종목이 하나라도 끼면 요청 전체에 404 로 답한다(2026-12-26 실제로 확인) → 있는 것만 다시 묻고, 60초 동안은 없는 것을 묻지 않는다."""
        urls, there = [], ["KRW-AAA", "KRW-BBB"]

        def get(url):
            urls.append(url)
            if "/market/all" in url:
                return [{"market": m} for m in there]
            asked = url.split("markets=")[1].split(",")
            if set(asked) - set(there):
                raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
            if "/ticker" in url:
                return [{"market": m, "trade_price": 100.5, "trade_timestamp": 2000, "acc_trade_price": 77.0} for m in asked]
            return [{"market": m, "orderbook_units": units(100.0, 101.0, [1], [1])} for m in asked]
        now = [1000.0]
        with mock.patch.dict(ob.GONE, clear=True), mock.patch.object(ob.time, "time", lambda: now[0]), redirect_stdout(io.StringIO()) as buf:
            q = ob.fetch_quotes(["KRW-AAA", "KRW-GONE", "KRW-BBB"], get=get)
            self.assertEqual((sorted(q), q["KRW-BBB"]["acc"], len(urls)), (["KRW-AAA", "KRW-BBB"], 77.0, 4))
            urls.clear()
            self.assertEqual(len(ob.fetch_quotes(["KRW-AAA", "KRW-GONE", "KRW-BBB"], get=get)), 2)
            self.assertEqual((len(urls), [u for u in urls if "GONE" in u]), (2, []))
            self.assertEqual(ob.fetch_quotes(["KRW-GONE"], get=get), {})
            now[0], there[:] = 1061.0, there + ["KRW-GONE"]                                                  # 다시 생기면 다시 읽는다
            self.assertEqual(len(ob.fetch_quotes(["KRW-AAA", "KRW-GONE", "KRW-BBB"], get=get)), 3)
        self.assertEqual(buf.getvalue().count("지금 업비트에 없다"), 1)

    def test_other_read_failures_are_still_failures(self):
        for code, there in ((429, ["KRW-AAA"]), (404, ["KRW-AAA"]), (404, [])):
            def get(url, code=code, there=there):
                if "/market/all" in url:
                    return [{"market": m} for m in there]
                raise urllib.error.HTTPError(url, code, "x", {}, None)
            with mock.patch.dict(ob.GONE, clear=True), self.assertRaises(urllib.error.HTTPError):
                ob.fetch_quotes(["KRW-AAA"], get=get)

    def test_summary_counts_by_style(self):
        with tempfile.TemporaryDirectory() as td:
            led = os.path.join(td, "l.jsonl")
            ob.append_lines(led, [{"ev": "exit", "style": "taker", "why": "target", "pnl_pct": 0.8, "pnl_krw": 80.0},
                                  {"ev": "exit", "style": "taker", "why": "stop", "pnl_pct": -1.2, "pnl_krw": -120.0},
                                  {"ev": "exit", "style": "taker", "why": "turn", "pnl_pct": 0.7, "pnl_krw": 70.0},
                                  {"ev": "exit", "style": "maker", "why": "time", "pnl_pct": 0.1, "pnl_krw": 10.0}, {"ev": "entry"}])
            st = ob.new_state()
            st["cum_pnl"] = -30.0
            out = ob.summarize(led, st)
            self.assertIn("taker 나옴 3: 평균 +0.100%", out)
            self.assertIn("목표 1 / 손절 1 / 시간 0 / 꺾임 1 / 식음 0", out)
            self.assertIn("maker 나옴 1", out)
            self.assertIn("누적 손익 -30원", out)


if __name__ == "__main__":
    unittest.main()
