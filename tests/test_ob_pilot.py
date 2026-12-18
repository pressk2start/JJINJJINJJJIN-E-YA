# -*- coding: utf-8 -*-
"""ob_pilot(호가 점수 소액 시범의 그림자 실행기) 검사 — 값, 순위 · 점수, 가상 매매(taker · maker · 나옴), 한도, 설정, 주문 코드가 없음."""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "scalp", "pilot")
sys.path.insert(0, SRC)
import ob_pilot as ob  # noqa: E402


def units(bb, ba, bid_sizes, ask_sizes, tick=1.0):
    n = max(len(bid_sizes), len(ask_sizes))
    return [{"bid_price": bb - i * tick, "ask_price": ba + i * tick,
             "bid_size": bid_sizes[i] if i < len(bid_sizes) else 0.0, "ask_size": ask_sizes[i] if i < len(ask_sizes) else 0.0} for i in range(n)]


def quote(bb, ba, bid=10.0, ask=10.0, trade_price=None, trade_ts=None, acc=None):
    """매수 · 매도 15단에 고르게 bid · ask 수량."""
    return {"units": units(bb, ba, [bid] * 15, [ask] * 15), "trade_price": trade_price, "trade_ts": trade_ts, "acc": acc}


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
        s.add(0.0, (1, 1, 1, 1, 1, 2), 900.0)
        s.add(5.0, (1, 1, 1, 1, 1, 2), None)                                                              # 현재가를 못 읽은 읽기
        s.add(10.0, (1, 1, 1, 1, 1, 2), 1000.0)
        s.add(15.0, (1, 1, 1, 1, 1, 2), 40.0)                                                             # 날이 바뀌어 누적이 0 부터 다시 — 새 값 전체를 더한다
        self.assertAlmostEqual(s.q[-1][7], 100.0 + 40.0)
        self.assertAlmostEqual(s.q[1][7], 0.0)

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
        ok = {"markets": {"KRW-AAA": MC}, "pilot": {"order_krw": 20000}, "depth_unit": "krw"}
        p = ob.check_config(ok)
        self.assertEqual((p["order_krw"], p["depth_unit"]), (20000, "krw"))
        for bad in ({"depth_unit": "coins"},
                    {"markets": {"KRW-AAA": dict(MC, bid_chg_q=[1.0, 0.0])}},
                    {"markets": {"KRW-AAA": dict(MC, score_cuts=[0.9, 0.4])}},
                    {"markets": {"KRW-AAA": {k: v for k, v in MC.items() if k != "busy_cut"}}},
                    {"pilot": {"order_size": 1}},
                    {"pilot": {"order_krw": 5100}},                                                        # 손절 뒤 최소 주문 금액 아래
                    {"pilot": {"max_open": 0}},
                    {"pilot": {"daily_loss_cap_krw": 0}},
                    {"pilot": {"budget_krw": 5000}}):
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
        self.assertEqual((ev[0]["ev"], ev[0]["px"], ev[0]["wait_sec"]), ("maker_fill", 100.0, 15.0))       # 건 뒤에 우리 값 아래에서 체결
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
        p = ob.Pilot(dict(PARAMS), {"KRW-AAA": MC}, ms)                                                    # ZZZ 는 설정이 없다 — 값만 적는다
        t = warm(p, ms)
        ev, rows = p.on_poll(t, signal_quotes(ms, t))
        self.assertEqual([e["m"] for e in ev], ["KRW-AAA"])
        self.assertEqual(sorted(r["m"] for r in rows), ms)
        self.assertNotIn("score", [r for r in rows if r["m"] == "KRW-ZZZ"][0])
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

    def test_open_positions_are_followed_even_if_the_market_list_changes(self):
        st = ob.new_state()
        st["open"]["KRW-OLD"] = {"style": "taker", "entry": 100.0, "qty": 100.0, "t_in": 0.0, "sig": {}}
        p = ob.Pilot(dict(PARAMS), {}, ["KRW-AAA"], st)
        self.assertIn("KRW-OLD", p.markets)
        ev, _ = p.on_poll(400.0, {"KRW-OLD": quote(100.2, 100.4)})
        self.assertEqual((ev[0]["m"], ev[0]["why"]), ("KRW-OLD", "time"))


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
            with open(os.path.join(td, ob.STATE_NAME), encoding="utf-8") as f:
                st = json.load(f)
            self.assertEqual((st["open"], st["cum_pnl"], st["halted"]), ({}, 0.0, False))
            rc, out = self.run_main(["--status"], {"OB_PILOT_MODE": "SHADOW", "OB_PILOT_STATE_DIR": td})
            self.assertIn("누적 손익 +0원", out)

    def test_fetch_merges_orderbook_and_ticker_and_tolerates_a_ticker_failure(self):
        def get(url):
            if "/orderbook" in url:
                return [{"market": "KRW-AAA", "orderbook_units": units(100.0, 101.0, [1], [1])}]
            return [{"market": "KRW-AAA", "trade_price": 100.5, "trade_timestamp": 2000, "acc_trade_price": 77.0}]
        q = ob.fetch_quotes(["KRW-AAA"], get=get)["KRW-AAA"]
        self.assertEqual((q["trade_price"], q["trade_ts"], q["acc"], len(q["units"])), (100.5, 2.0, 77.0, 1))

        def get2(url):
            if "/ticker" in url:
                raise OSError("x")
            return [{"market": "KRW-AAA", "orderbook_units": units(100.0, 101.0, [1], [1])}]
        q = ob.fetch_quotes(["KRW-AAA"], get=get2)["KRW-AAA"]
        self.assertEqual((q["trade_price"], q["acc"]), (None, None))

    def test_summary_counts_by_style(self):
        with tempfile.TemporaryDirectory() as td:
            led = os.path.join(td, "l.jsonl")
            ob.append_lines(led, [{"ev": "exit", "style": "taker", "why": "target", "pnl_pct": 0.8, "pnl_krw": 80.0},
                                  {"ev": "exit", "style": "taker", "why": "stop", "pnl_pct": -1.2, "pnl_krw": -120.0},
                                  {"ev": "exit", "style": "maker", "why": "time", "pnl_pct": 0.1, "pnl_krw": 10.0}, {"ev": "entry"}])
            st = ob.new_state()
            st["cum_pnl"] = -30.0
            out = ob.summarize(led, st)
            self.assertIn("taker 나옴 2: 평균 -0.200%", out)
            self.assertIn("목표 1 / 손절 1 / 시간 0", out)
            self.assertIn("maker 나옴 1", out)
            self.assertIn("누적 손익 -30원", out)


if __name__ == "__main__":
    unittest.main()
