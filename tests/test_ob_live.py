# -*- coding: utf-8 -*-
"""ob_live(호가 점수 소액 시범의 실주문 쪽) 검사 — 가짜 거래소로: 번호를 먼저 적고 보냄, 실제 체결로 센 손익, 한도,
bot.py 가 돌 때, 결과 모르는 주문 · 거절 · 들어가지 않은 주문, 다시 띄우기, 팔 수 없는 조각, 키 없음."""
import contextlib
import io
import json
import os
import socket
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "pilot"))
import ob_live as ol  # noqa: E402
import ob_pilot as ob  # noqa: E402

hx = ol.hx
PARAMS = dict(ob.DEFAULTS)                     # 사용자 12/18 한도: 1만 원 · 동시 1 · 하루 10 · 그날 −1천 · 누적 −5천 · 10만 원 · 호가 차이 0.5%
SC = {"score": 1.6, "r_bid": 0.9, "r_ask": 0.1, "r_share": 0.8}


class FakeEx(object):
    """시장가만 받는 가짜 거래소. 체결가는 px[종목](매수는 매도 1호가 쪽, 매도는 매수 1호가 쪽으로 테스트가 정한다)."""

    def __init__(self, krw=100000.0):
        self.bal, self.locked, self.orders, self.placed = {"KRW": krw}, {}, {}, []
        self.px = {}
        self.fail = None            # None | "reject" | "timeout_before" | "timeout_after" | "pending"
        self.on_place = None
        self.sell_only = None       # 매도 때 이만큼만 체결

    def place(self, market, side, identifier, krw=None, volume=None):
        if self.on_place:
            self.on_place(identifier)
        self.placed.append((market, side, identifier, krw, volume))
        fail, self.fail = self.fail, None
        if fail == "reject":
            e = hx.H3Error("upbit POST /v1/orders -> 400 insufficient_funds")
            e.code, e.name = 400, "insufficient_funds"
            raise e
        if fail == "timeout_before":
            raise socket.timeout("timed out")
        cur, px = market.split("-")[1], self.px[market]
        if side == "bid":
            vol, funds = krw / px, float(krw)
            fee = funds * 0.0005
            self.bal["KRW"] -= funds + fee
            self.bal[cur] = self.bal.get(cur, 0.0) + vol
            state = "cancel"                                   # 업비트의 금액 시장가 매수는 'cancel' 로 끝나기도 한다
        else:
            vol = float(volume) if self.sell_only is None else min(float(volume), self.sell_only)
            funds = vol * px
            fee = funds * 0.0005
            self.bal[cur] -= vol
            self.bal["KRW"] += funds - fee
            state = "done"
        o = {"uuid": "u-" + identifier, "state": "wait" if fail == "pending" else state, "executed_volume": repr(vol), "trades_count": 1,
             "paid_fee": repr(fee), "trades": [{"price": repr(px), "volume": repr(vol), "funds": repr(funds)}]}
        self.orders[identifier] = o
        if fail == "timeout_after":
            raise socket.timeout("timed out")
        return {"uuid": o["uuid"]}

    def order(self, identifier):
        return self.orders.get(identifier)

    def account(self, currency):
        return self.bal.get(currency, 0.0), self.locked.get(currency, 0.0)


def quotes(m="KRW-AAA", bb=100.0, ba=100.1):
    return {m: (bb, ba, None, None)}


class Base(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir = self.td.name
        self.ex = FakeEx()
        self.sent = []
        self.pids = []

    def tearDown(self):
        self.td.cleanup()

    def trader(self, **over):
        return ol.LiveTrader(dict(PARAMS, **over), self.ex, self.dir, notify=lambda text: self.sent.append(text) or True,
                             bot_pids=lambda: list(self.pids), sleep=lambda s: None, version="v-test")

    def ledger(self):
        path = os.path.join(self.dir, ol.LEDGER_NAME)
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as f:
            return [json.loads(x) for x in f]

    def stuck(self, tr, m="KRW-AAA"):
        """프로그램이 '팔 수 없다' 고 알린 상태로 만든다(손으로 정리할 수 있는 것은 이런 것뿐이다)."""
        tr.s["pos"][m]["stuck"] = True
        tr.save()

    def buy(self, tr, t=1000.0, m="KRW-AAA", ba=100.1):
        self.ex.px[m] = ba
        tr.step(t, quotes(m, ba - 0.1, ba), [(m, SC)])


class Buying(Base):
    def test_the_order_number_is_saved_before_sending_and_the_fill_becomes_a_position(self):
        tr = self.trader()
        seen = {}

        def look(identifier):
            with open(os.path.join(self.dir, ol.STATE_NAME), encoding="utf-8") as f:
                seen.update(json.load(f)["orders"])
        self.ex.on_place = look
        self.buy(tr)
        oid = self.ex.placed[0][2]
        self.assertEqual(seen[oid]["status"], "sent")                                   # 보내기 전에 디스크에 있었다
        self.assertEqual(self.ex.placed[0][:2] + (self.ex.placed[0][3],), ("KRW-AAA", "bid", 10000))
        pos = tr.s["pos"]["KRW-AAA"]
        self.assertAlmostEqual(pos["qty"], 10000 / 100.1)
        self.assertAlmostEqual(pos["cost"], 10000 * 1.0005)
        self.assertAlmostEqual(pos["entry"], 100.1)
        b = [e for e in self.ledger() if e["ev"] == "buy"][0]
        self.assertEqual((b["ver"], b["slip_pct"], b["sig"]["score"]), ("v-test", 0.0, 1.6))
        self.assertEqual(tr.s["orders"][oid]["status"], "done")
        self.assertEqual(tr.s["day_entries"], 1)
        self.assertTrue(any("매수" in x for x in self.sent))

    def test_only_one_position_at_a_time_and_no_buy_without_a_signal_minute(self):
        tr = self.trader()
        self.buy(tr)
        self.ex.px["KRW-BBB"] = 50.0
        tr.step(1060.0, dict(quotes(), **quotes("KRW-BBB", 49.9, 50.0)), [("KRW-BBB", SC)])
        self.assertEqual(len(self.ex.placed), 1)                                       # 동시 1
        self.assertEqual(tr.s["skips"].get("max_open"), 1)
        tr.step(1065.0, quotes(), None)                                                 # 판단하는 분이 아니다
        self.assertEqual(len(self.ex.placed), 1)

    def test_reasons_not_to_buy(self):
        cases = [("spread", lambda tr: tr.step(1000.0, quotes(bb=99.0, ba=100.1), [("KRW-AAA", SC)])),      # 1.1% > 0.5%
                 ("holds_coin", lambda tr: (self.ex.bal.__setitem__("AAA", 20.0), self.buy(tr))),           # 계좌에 2,000원어치
                 ("krw", lambda tr: (self.ex.bal.__setitem__("KRW", 9000.0), self.buy(tr))),
                 ("stop_file", lambda tr: (open(os.path.join(self.dir, ol.STOP_NAME), "w").close(), self.buy(tr))),
                 ("bot_running", lambda tr: (self.pids.append(4242), self.buy(tr)))]
        for why, do in cases:
            with self.subTest(why=why):
                self.tearDown()
                self.setUp()
                tr = self.trader()
                do(tr)
                self.assertEqual(self.ex.placed, [])
                self.assertEqual(tr.s["skips"].get(why), 1)
        self.assertTrue(any("bot.py" in x for x in self.sent))                            # 봇이 돌면 알린다

    def test_day_entry_cap(self):
        tr = self.trader(max_entries_per_day=1)
        self.buy(tr)
        tr.s["pos"].clear()                                                              # 자리를 비워도
        self.buy(tr, t=1060.0)
        self.assertEqual(len(self.ex.placed), 1)
        self.assertEqual(tr.s["skips"].get("day_entries"), 1)


class Selling(Base):
    def test_target_exit_sells_the_held_quantity_and_counts_the_real_fill(self):
        tr = self.trader()
        self.buy(tr)
        qty = tr.s["pos"]["KRW-AAA"]["qty"]
        tr.step(1005.0, quotes(bb=101.0, ba=101.1), None)                                 # +1% 에 못 미침(101.101)
        self.assertEqual(len(self.ex.placed), 1)
        self.ex.px["KRW-AAA"] = 101.2
        tr.step(1010.0, quotes(bb=101.2, ba=101.3), None)
        m, side, oid, krw, vol = self.ex.placed[1]
        self.assertEqual((side, krw), ("ask", None))
        self.assertAlmostEqual(vol, qty)
        want = qty * 101.2 * (1 - 0.0005) - 10000 * 1.0005
        self.assertAlmostEqual(tr.s["cum_pnl"], want)
        self.assertAlmostEqual(tr.s["day_pnl"], want)
        self.assertEqual(tr.s["pos"], {})
        s = [e for e in self.ledger() if e["ev"] == "sell"][0]
        self.assertEqual((s["why"], s["closed"]), ("target", True))
        self.assertAlmostEqual(s["pnl_krw"], round(want, 2))

    def test_stop_and_time_exits(self):
        tr = self.trader()
        self.buy(tr)
        self.ex.px["KRW-AAA"] = 99.0
        tr.step(1005.0, quotes(bb=99.0, ba=99.1), None)                                  # 100.1 × 0.99 = 99.099 아래
        self.assertEqual([e["why"] for e in self.ledger() if e["ev"] == "sell"], ["stop"])
        tr2 = ol.LiveTrader(dict(PARAMS), self.ex, self.dir, notify=lambda t: True, bot_pids=lambda: [], sleep=lambda s: None)
        tr2.s = ol.new_state()
        self.buy(tr2, t=2000.0)
        tr2.step(2000.0 + 1799, quotes(bb=100.0, ba=100.1), None)
        self.assertIn("KRW-AAA", tr2.s["pos"])
        tr2.step(2000.0 + 1800, quotes(bb=100.0, ba=100.1), None)
        self.assertNotIn("KRW-AAA", tr2.s["pos"])

    def test_daily_cap_blocks_buys_for_the_day_and_total_cap_halts(self):
        tr = self.trader(daily_loss_cap_krw=150, loss_cap_krw=100000)
        self.buy(tr)
        self.ex.px["KRW-AAA"] = 98.0
        tr.step(1005.0, quotes(bb=98.0, ba=98.1), None)                                  # ≈ −2% → 약 −220원
        self.assertIn("day_halt", [e["ev"] for e in self.ledger()])
        self.buy(tr, t=1060.0)
        self.assertEqual(tr.s["skips"].get("day_cap"), 1)
        self.buy(tr, t=86400 + 60.0)                                                     # 다음 UTC 날에는 산다
        self.assertIn("KRW-AAA", tr.s["pos"])
        tr3 = self.trader(loss_cap_krw=150)
        tr3.s = ol.new_state()
        tr3.s["pos"]["KRW-AAA"] = dict(tr.s["pos"]["KRW-AAA"], t_in=200000.0)
        self.ex.px["KRW-AAA"] = 98.0
        tr3.step(200005.0, quotes(bb=98.0, ba=98.1), None)
        self.assertTrue(tr3.s["halted"])
        self.buy(tr3, t=200060.0)
        self.assertEqual(tr3.s["skips"].get("halted"), 1)

    def test_without_loss_caps_no_loss_stops_the_buying(self):
        """사용자 12/27 "한도 걍 없애자". 누적 한도로 이미 멈춘 상태를 이어받아도 풀리고, 크게 잃어도 다음 신호에 산다. 하루 횟수는 그대로 지킨다."""
        ol.save_state_file(self.dir, dict(ol.new_state(), halted=True, cum_pnl=-50000.0, day="1970-01-01", day_pnl=-20000.0, day_halted="1970-01-01"))
        tr = self.trader(loss_cap_krw=0, daily_loss_cap_krw=0, max_entries_per_day=3)
        tr.s = ol.LiveTrader(tr.p, self.ex, self.dir, ol.load_state(self.dir)).s
        self.assertFalse(tr.s["halted"])
        for k in range(3):
            self.ex.px["KRW-AAA"] = 100.0
            self.buy(tr, t=1000.0 + 60 * k)
            self.assertIn("KRW-AAA", tr.s["pos"])
            self.ex.px["KRW-AAA"] = 60.0
            tr.step(1005.0 + 60 * k, quotes(bb=60.0, ba=60.1), None)
        self.assertEqual([e["ev"] for e in self.ledger() if e["ev"] != "sent"], ["buy", "sell"] * 3)
        self.assertLess(tr.s["cum_pnl"], -61000.0)
        self.assertFalse(any("한도" in x for x in self.sent))
        self.assertFalse(tr.s["halted"])
        self.buy(tr, t=1300.0)
        self.assertEqual((tr.s["pos"], tr.s["skips"]), ({}, {"day_entries": 1}))

    def test_one_cap_can_be_kept_without_the_other(self):
        for caps, want in (((0, 150), "day_cap"), ((150, 0), "halted")):
            tr = self.trader(loss_cap_krw=caps[0], daily_loss_cap_krw=caps[1])
            tr.s = dict(ol.new_state(), day="1970-01-01")
            for lost, got in ((149.99, (True, "")), (150.0, (False, want))):
                tr.s.update(day_pnl=-lost, cum_pnl=-lost - 900.0, cum_base=-900.0)
                self.assertEqual(tr.can_buy(1000.0, "KRW-AAA", quotes()), got)

    def test_a_halt_is_released_only_by_a_setting_that_says_no_cap(self):
        for params, want in (({}, True), (dict(PARAMS), True), (dict(PARAMS, daily_loss_cap_krw=0), True), (dict(PARAMS, loss_cap_krw=0), False)):
            self.assertEqual(ol.LiveTrader(params, None, self.dir, dict(ol.new_state(), halted=True)).s["halted"], want)    # {} = 사람이 손으로 정리할 때(forget)

    def test_bot_running_blocks_buys_but_not_exits(self):
        tr = self.trader()
        self.buy(tr)
        self.pids.append(4242)
        self.ex.px["KRW-AAA"] = 102.0
        tr.step(1005.0, quotes(bb=102.0, ba=102.1), None)
        self.assertEqual(tr.s["pos"], {})                                                # 나오는 매도는 한다

    def test_selling_less_than_the_minimum_marks_it_stuck_and_forget_removes_it(self):
        tr = self.trader()
        self.buy(tr)
        self.ex.bal["AAA"] = 40.0                                                         # 밖에서 팔려 4,000원어치만 남음
        tr.step(1000.0 + 1800, quotes(bb=100.0, ba=100.1), None)
        self.assertEqual(len(self.ex.placed), 1)                                          # 팔지 않는다
        self.assertTrue(tr.s["pos"]["KRW-AAA"]["stuck"])
        self.assertTrue(any("팔 수 없다" in x for x in self.sent))
        pnl = ol.forget(self.dir, "KRW-AAA", 3990.0, now=1000.0 + 1900)["pnl_krw"]                       # 앱에서 팔아 3,990원을 받음
        self.assertAlmostEqual(pnl, 3990.0 - 10005.0)
        st = ol.load_state(self.dir)
        self.assertEqual(st["pos"], {})
        self.assertAlmostEqual(st["cum_pnl"], pnl)                                        # 제3세션: 손으로 정리한 손실이 장부에 없었다
        self.assertAlmostEqual(st["day_pnl"], pnl)
        self.assertIsNone(ol.forget(self.dir, "KRW-AAA", 0.0))
        tr2 = self.trader()
        tr2.s = st
        self.ex.bal["AAA"] = 0.0
        self.buy(tr2, t=1000.0 + 90000)                                                     # 다음 날이라도 누적 한도(−5천)를 넘었으니 사지 않는다
        self.assertEqual(tr2.s["skips"].get("halted"), 1)

    def test_partial_sell_keeps_the_rest(self):
        tr = self.trader()
        self.buy(tr)
        qty = tr.s["pos"]["KRW-AAA"]["qty"]
        self.ex.sell_only = qty / 3                                                       # 남는 3분의 2(약 6,660원)는 아직 팔 수 있다
        tr.step(1000.0 + 1800, quotes(bb=100.0, ba=100.1), None)
        self.assertAlmostEqual(tr.s["pos"]["KRW-AAA"]["qty"], qty * 2 / 3)
        self.assertAlmostEqual(tr.s["pos"]["KRW-AAA"]["cost"], 10000 * 1.0005 * 2 / 3)
        self.assertTrue(any("일부만 팔렸다" in x for x in self.sent))
        self.ex.sell_only = None
        tr.step(1000.0 + 1805, quotes(bb=100.0, ba=100.1), None)                           # 남은 것을 새 번호로
        self.assertEqual(tr.s["pos"], {})
        self.assertEqual(len({p[2] for p in self.ex.placed}), 3)

    def test_partial_sell_that_leaves_less_than_the_minimum_is_stuck(self):
        tr = self.trader()
        self.buy(tr)
        self.ex.sell_only = tr.s["pos"]["KRW-AAA"]["qty"] / 2                              # 남는 절반은 4,995원 — 팔 수 없다
        tr.step(1000.0 + 1800, quotes(bb=100.0, ba=100.1), None)
        tr.step(1000.0 + 1805, quotes(bb=100.0, ba=100.1), None)
        self.assertTrue(tr.s["pos"]["KRW-AAA"]["stuck"])
        self.assertEqual(len(self.ex.placed), 2)


class ReviewFixes(Base):
    """제3세션 12/18 의 #665 검토에서 나온 것(12/22 에 지금 코드로 다시 재현해 고침)."""

    def test_a_partly_filled_stop_keeps_selling_after_a_rebound(self):
        tr = self.trader()
        self.buy(tr)
        self.ex.sell_only, self.ex.px["KRW-AAA"] = tr.s["pos"]["KRW-AAA"]["qty"] / 3, 99.0
        tr.step(1005.0, quotes(bb=99.0, ba=99.1), None)
        self.ex.sell_only, self.ex.px["KRW-AAA"] = None, 100.0
        tr.step(1010.0, quotes(bb=100.0, ba=100.1), None)                                     # 문턱 위로 돌아왔어도
        self.assertEqual(tr.s["pos"], {})
        self.assertEqual([e["why"] for e in self.ledger() if e["ev"] == "sell"], ["stop", "stop"])

    def test_a_locked_balance_is_sold_once_it_is_free_again(self):
        tr = self.trader()
        self.buy(tr)
        full, self.ex.bal["AAA"] = self.ex.bal["AAA"], 0.0
        tr.step(2800.0, quotes(), None)
        self.assertTrue(tr.s["pos"]["KRW-AAA"]["stuck"])
        self.ex.bal["AAA"] = full
        tr.step(2805.0, quotes(), None)                                                       # 바로 다음 읽기에 판다
        self.assertEqual(tr.s["pos"], {})

    def test_holding_time_counts_from_when_the_order_was_sent(self):
        tr = self.trader()
        self.ex.fail = "timeout_after"
        real, self.ex.order = self.ex.order, lambda i: None
        self.buy(tr)
        self.ex.order = real
        tr.step(1000.0 + 2400, quotes(), None)                                                # 40분 뒤에야 확인 → 30분이 이미 지났으니 바로 판다
        sell = [e for e in self.ledger() if e["ev"] == "sell"][0]
        self.assertEqual((sell["why"], sell["hold_sec"]), ("time", 2400.0))

    def test_reset_starts_a_new_loss_budget_instead_of_removing_it(self):
        tr = self.trader(daily_loss_cap_krw=10000)
        tr.s.update(cum_pnl=-5001.0, halted=True)
        tr.save()
        self.assertEqual(ol.reset_halt(self.dir), -5001.0)
        tr = self.trader(daily_loss_cap_krw=10000)
        tr.s = ol.load_state(self.dir)
        self.buy(tr)
        self.ex.px["KRW-AAA"] = 99.0
        tr.step(1005.0, quotes(bb=99.0, ba=99.1), None)
        self.assertFalse(tr.s["halted"])                                                      # 푼 뒤 −120원 남짓
        tr.s["cum_pnl"] = -10001.0                                                            # 푼 뒤 5천 원을 더 잃으면
        self.assertEqual(tr.can_buy(2000.0, "KRW-AAA", quotes()), (False, "halted"))

    def test_an_unknown_amount_counts_as_a_full_loss_and_blocks_every_buy(self):
        """고문 ④ B 5 · 제3세션(미확인 원금이 남았는데 다른 종목을 삼, 뒤늦은 정산이 새로 산 것을 지움): 모르면 0 → 한도에 걸려 새로 사지 않는다."""
        tr = self.trader(daily_loss_cap_krw=1000)
        self.buy(tr)
        self.stuck(tr)
        with self.assertRaises(ValueError):
            ol.forget(self.dir, "KRW-AAA", None, now=1100.0)
        self.assertIn("KRW-AAA", ol.load_state(self.dir)["pos"])
        row = ol.forget(self.dir, "KRW-AAA", 0.0, now=1100.0)
        self.assertAlmostEqual(row["pnl_krw"], -10005.0)
        self.assertTrue(row["buy_id"].startswith("obp-"))
        self.ex.bal["AAA"] = 0.0
        tr = self.trader(daily_loss_cap_krw=1000)
        tr.s = ol.load_state(self.dir)
        for t in (1200.0, 1200.0 + 86400):                                                     # 그날도, 다음 날도
            tr.roll_day(t)
            for m in ("KRW-AAA", "KRW-BBB"):
                self.assertEqual(tr.can_buy(t, m, quotes(m)), (False, "halted"))

    def test_a_state_file_from_the_first_live_day_loads(self):
        st = ol.new_state()
        del st["cum_base"]                                                                    # 12/22 서버 판(4d4ff27)의 상태에는 없다
        st["cum_pnl"] = -559.14
        (Path(self.dir) / ol.STATE_NAME).write_text(json.dumps(st), encoding="utf-8")
        tr = self.trader()
        tr.s = ol.load_state(self.dir)
        self.assertFalse(tr.over_total_cap())
        self.assertTrue(tr.can_buy(1000.0, "KRW-AAA", quotes())[0])


class ReviewFixes2(Base):
    """제3세션 12/22 의 추가 검토(A ~ E). 고치기 전 판에서 모두 재현했다."""

    def test_stop_made_while_reading_the_account_blocks_the_order(self):
        tr = self.trader()
        real = self.ex.account

        def account(cur):
            (Path(self.dir) / ol.STOP_NAME).touch()
            return real(cur)
        self.ex.account = account
        self.buy(tr)
        self.assertEqual((self.ex.placed, tr.s["day_entries"], tr.s["skips"]), ([], 0, {"stop_file": 1}))

    def test_a_manual_loss_written_the_next_day_counts_for_that_day(self):
        tr = self.trader()
        self.buy(tr, t=86000.0)
        self.stuck(tr)
        ol.forget(self.dir, "KRW-AAA", 8500.0, now=86500.0)                                    # 00:00 UTC 를 넘겨 적음
        st = ol.load_state(self.dir)
        self.assertAlmostEqual(st["day_pnl"], -1505.0)
        self.ex.bal["AAA"] = 0.0
        tr = self.trader()
        tr.s = st
        self.assertEqual(tr.can_buy(86500.0, "KRW-AAA", quotes()), (False, "day_cap"))

    def test_forget_waits_for_an_unsettled_order_of_that_coin(self):
        tr = self.trader()
        self.buy(tr)
        self.ex.fail, self.ex.px["KRW-AAA"] = "timeout_after", 98.0
        tr.step(1005.0, quotes(bb=98.0, ba=98.1), None)                                       # 팔렸는데 프로그램은 아직 모름
        before = ol.load_state(self.dir)
        with self.assertRaises(ValueError):
            ol.forget(self.dir, "KRW-AAA", 0.0, now=1006.0)
        self.assertEqual(ol.load_state(self.dir), before)
        tr.step(1010.0, quotes(bb=98.0, ba=98.1), None)                                       # 조회로 정리되면 진짜 손익만 남는다
        self.assertEqual(tr.s["pos"], {})
        self.assertAlmostEqual(tr.s["cum_pnl"], sum(e["pnl_krw"] for e in self.ledger() if e["ev"] == "sell"), places=1)

    def test_forget_closes_an_order_the_exchange_never_got(self):
        tr = self.trader()
        self.buy(tr)
        self.ex.fail, self.ex.px["KRW-AAA"] = "timeout_before", 98.0
        tr.step(1005.0, quotes(bb=98.0, ba=98.1), None)
        self.ex.bal["AAA"] = 0.0                                                               # 그 사이 사람이 앱에서 팔았다 → 장부와 계좌가 안 맞음
        t = 1005.0
        for _ in range(40):
            t += 30
            tr.step(t, quotes(bb=98.0, ba=98.1), None)
        self.assertEqual(len(tr.unresolved()), 1)
        ol.forget(self.dir, "KRW-AAA", 9780.0, now=t)
        tr = self.trader()
        tr.s = ol.load_state(self.dir)
        self.assertEqual((tr.s["pos"], tr.unresolved()), ({}, {}))                              # 영영 못 사는 상태로 남지 않는다

    def test_exit_rule_is_the_one_at_sending_even_after_a_restart_with_new_settings(self):
        tr = self.trader()
        self.ex.fail = "timeout_after"
        real, self.ex.order = self.ex.order, lambda i: None
        self.buy(tr)
        self.ex.order = real
        st = ol.load_state(self.dir)
        tr = self.trader(target=0.02, stop=0.02, hold_sec=14400)
        tr.s = st
        tr.step(1010.0, quotes(), None)
        self.assertIn("KRW-AAA", tr.s["pos"])
        self.ex.px["KRW-AAA"] = 99.0
        tr.step(1015.0, quotes(bb=99.0, ba=99.1), None)
        self.assertEqual([(e["why"], e["stop"]) for e in self.ledger() if e["ev"] == "sell"], [("stop", 0.01)])      # 장부에도 살 때의 손절을 적는다

    def test_what_was_held_when_the_stop_changed_keeps_its_own(self):
        """사용자 12/28 "손절 1퍼센트로 변경": 바꾸기 전에 산 것은 −2% 에, 그 뒤에 산 것은 −1% 에 판다. 나란히 들고 있어도 섞이지 않는다."""
        rule = {"target": 0.02, "hold_sec": 14400, "fade_sec": 600, "fade_min": 0.002, "fade_gap": 0.003, "max_open": 3, "max_entries_per_day": 200}
        tr = self.trader(stop=0.02, **rule)
        self.buy(tr, 1000.0, "KRW-OLD")
        tr = self.trader(stop=0.01, **rule)
        tr.s = ol.load_state(self.dir)
        both = lambda bb: dict(quotes("KRW-OLD", bb, bb + 0.1), **quotes("KRW-NEW", bb, bb + 0.1))      # noqa: E731
        self.ex.px["KRW-NEW"] = 100.1
        tr.step(1005.0, both(100.0), [("KRW-NEW", SC)])
        self.assertEqual({m: pos["x"]["stop"] for m, pos in tr.s["pos"].items()}, {"KRW-OLD": 0.02, "KRW-NEW": 0.01})
        for t, bb, left in ((1010.0, 99.1, ["KRW-NEW", "KRW-OLD"]), (1015.0, 99.099, ["KRW-OLD"]), (1020.0, 98.099, ["KRW-OLD"]), (1025.0, 98.098, [])):      # 100.1 에 샀다: −1% = 99.099, −2% = 98.098
            self.ex.px.update({"KRW-OLD": bb, "KRW-NEW": bb})
            tr.step(t, both(bb), None)
            self.assertEqual(sorted(tr.s["pos"]), left, bb)
        self.assertEqual([(e["m"], e["why"], e["stop"]) for e in self.ledger() if e["ev"] == "sell"], [("KRW-NEW", "stop", 0.01), ("KRW-OLD", "stop", 0.02)])

    def test_numbers_that_are_not_numbers_are_refused(self):
        tr = self.trader()
        self.buy(tr)
        for bad in (float("nan"), float("inf"), -1.0):
            with self.subTest(got=bad), self.assertRaises(ValueError):
                ol.forget(self.dir, "KRW-AAA", bad, now=1100.0)
        self.assertIn("KRW-AAA", ol.load_state(self.dir)["pos"])
        for k in ("loss_cap_krw", "daily_loss_cap_krw", "order_krw", "max_open"):
            for bad in (float("nan"), "1000", True, None):
                with self.subTest(k=k, bad=bad), self.assertRaises(ValueError):
                    ob.check_config({"pilot": {k: bad}})

    def test_status_tells_the_stop_file_from_the_loss_halt(self):
        tr = self.trader()
        self.buy(tr)
        self.assertIn("누적 한도로 멈춤 아니오 · STOP 파일 없음", ol.summary(self.dir))
        (Path(self.dir) / ol.STOP_NAME).touch()
        self.assertIn("누적 한도로 멈춤 아니오 · STOP 파일 있음(새로 사지 않음)", ol.summary(self.dir))


class Uncertain(Base):
    def test_rejected_sell_waits_before_trying_again(self):
        tr = self.trader()
        self.buy(tr)
        self.ex.fail = "reject"
        tr.step(1000.0 + 1800, quotes(bb=100.0, ba=100.1), None)
        self.assertEqual(len(self.ex.placed), 2)
        tr.step(1000.0 + 1805, quotes(bb=100.0, ba=100.1), None)
        self.assertEqual(len(self.ex.placed), 2)                                          # 읽기마다 다시 보내지 않는다
        tr.step(1000.0 + 1860, quotes(bb=100.0, ba=100.1), None)
        self.assertEqual(len(self.ex.placed), 3)                                          # 60초 뒤 새 번호로
        self.assertEqual(tr.s["pos"], {})
        self.assertEqual(sum(1 for x in self.sent if "거절" in x), 1)                     # 같은 거절 알림은 10분에 한 번

    def test_rejected_order_makes_no_position_and_is_not_resent(self):
        tr = self.trader()
        self.ex.fail = "reject"
        self.buy(tr)
        self.assertEqual(tr.s["pos"], {})
        oid = self.ex.placed[0][2]
        self.assertEqual(tr.s["orders"][oid]["status"], "rejected")
        self.assertFalse(tr.unresolved())
        self.buy(tr, t=1060.0)                                                            # 다음 신호는 새 번호로
        self.assertEqual(len(self.ex.placed), 2)
        self.assertNotEqual(self.ex.placed[1][2], oid)

    def test_unknown_order_blocks_buys_until_found_then_counts_the_late_fill(self):
        tr = self.trader()
        self.ex.fail = "timeout_after"                                                    # 거래소에는 들어갔는데 응답을 못 받음
        self.buy(tr)
        oid = self.ex.placed[0][2]
        self.assertEqual(tr.s["orders"][oid]["status"], "unknown")
        self.assertEqual(tr.s["pos"], {})
        self.ex.px["KRW-BBB"] = 50.0
        tr.step(1060.0, dict(quotes(), **quotes("KRW-BBB", 49.95, 50.0)), [("KRW-BBB", SC)])   # 이번 읽기에서 먼저 조회해 찾는다
        self.assertIn("KRW-AAA", tr.s["pos"])                                             # 늦게 확인한 체결
        self.assertTrue([e for e in self.ledger() if e["ev"] == "buy"][0]["late"])
        self.assertEqual(len(self.ex.placed), 1)                                          # 동시 1 이라 BBB 는 사지 않는다

    def test_unknown_order_still_blocks_while_not_found(self):
        tr = self.trader()
        self.ex.fail = "pending"                                                          # 끝나지 않은 주문
        self.buy(tr)
        self.ex.px["KRW-BBB"] = 50.0
        tr.step(1060.0, dict(quotes(), **quotes("KRW-BBB", 49.95, 50.0)), [("KRW-BBB", SC)])
        self.assertEqual(tr.s["skips"].get("unresolved"), 1)
        self.assertEqual(len(self.ex.placed), 1)

    def test_order_that_never_arrived_is_cleared_after_three_misses_if_the_account_agrees(self):
        tr = self.trader()
        self.ex.fail = "timeout_before"
        self.buy(tr)
        oid = self.ex.placed[0][2]
        for t in (1010.0, 1020.0, 1030.0, 1045.0):                                       # 1020 은 15초 안이라 세지 않는다
            tr.step(t, quotes(), None)
        self.assertEqual(tr.s["orders"][oid]["status"], "unknown")                        # 60초가 아직 안 됐다
        tr.step(1070.0, quotes(), None)
        self.assertEqual(tr.s["orders"][oid]["status"], "absent")
        self.buy(tr, t=1080.0)
        self.assertEqual(len(self.ex.placed), 2)

    def test_absent_is_not_accepted_when_the_coin_is_in_the_account(self):
        tr = self.trader()
        self.ex.fail = "timeout_before"
        self.buy(tr)
        oid = self.ex.placed[0][2]
        self.ex.bal["AAA"] = 99.0                                                          # 계좌에는 코인이 있다(장부와 안 맞음)
        for t in (1020.0, 1040.0, 1060.0, 1080.0):
            tr.step(t, quotes(), None)
        self.assertEqual(tr.s["orders"][oid]["status"], "unknown")
        self.assertTrue(any("사람이 확인" in x for x in self.sent))

    def test_restart_settles_sent_orders_first(self):
        tr = self.trader()
        self.ex.px["KRW-AAA"] = 100.1
        oid = "obp-x-AAA-b-1"
        tr.s["orders"][oid] = {"m": "KRW-AAA", "side": "bid", "t": 900.0, "status": "sent", "krw": 10000, "volume": None, "misses": [], "info": {"ba": 100.1}}
        tr.save()
        self.ex.place("KRW-AAA", "bid", oid, krw=10000)                                     # 죽기 전에 들어갔던 주문
        tr2 = self.trader()
        tr2.s = ol.load_state(self.dir)
        tr2.startup(1000.0)
        self.assertIn("KRW-AAA", tr2.s["pos"])
        self.assertEqual(tr2.s["orders"][oid]["status"], "done")
        self.assertTrue(any("실주문 시작" in x for x in self.sent))

    def test_the_start_message_names_the_loss_caps_or_says_there_are_none(self):
        for total, day, want in ((0, 0, "손실 한도 없음"), (5000, 1000, "그날 −1000원 멈춤 · 누적 −5000원 멈춤"), (0, 1000, "그날 −1000원 멈춤"), (5000, 0, "누적 −5000원 멈춤")):
            self.trader(loss_cap_krw=total, daily_loss_cap_krw=day, max_entries_per_day=200).startup(1000.0)
            self.assertIn(" · 하루 200번 · %s · 누적 +0원 · 열린 것 0" % want, self.sent[-1])

    def test_the_start_message_names_the_stop(self):
        for more, want in (({"stop": 0.01}, " · 열린 것 0 · 손절 −1%"), ({"stop": 0.02, "fade_sec": 600, "fade_min": 0.002, "fade_gap": 0.003}, " · 열린 것 0 · 손절 −2% · 꼭대기에서 0.3% 꺾이면 판다"),
                           ({"stop": 0.007}, " · 열린 것 0 · 손절 −0.7%")):
            self.trader(**more).startup(1000.0, " · 덧붙임")
            self.assertTrue(self.sent[-1].endswith(want + " · 덧붙임"), self.sent[-1])

    def test_restart_warns_when_the_account_has_less_than_the_book(self):
        tr = self.trader()
        self.buy(tr)
        self.ex.bal["AAA"] = 0.0
        tr2 = self.trader()
        tr2.s = ol.load_state(self.dir)
        tr2.startup(1100.0)
        self.assertTrue(any("밖에서 팔렸는지" in x for x in self.sent))
        self.assertIn("KRW-AAA", tr2.s["pos"])                                             # 장부를 고치지 않는다


class Clock(object):
    """time 모듈 대신: 실제로 기다리지 않고 시각만 앞으로 간다."""

    def __init__(self, t):
        self.t = t

    def __getattr__(self, k):
        return getattr(time, k)

    def time(self):
        return self.t

    def sleep(self, sec):
        self.t += sec


class Stub(object):
    """main 이 부르는 것을 적기만 하는 실주문."""

    def __init__(self):
        self.s, self.calls, self.warned, self.said, self.strong = {"day": "", "pos": {}}, [], [], [], []

    def unresolved(self):
        return {}

    def startup(self, now, note=""):
        self.calls.append("startup" + note)

    def step(self, now, quotes, cands, strong=()):
        self.calls.append((sorted(quotes), cands))
        self.strong.append(sorted(strong))

    def alert(self, key, text, now, gap=0):
        self.warned.append((key, text, gap))

    def notify(self, text):
        self.said.append(text)
        return True


class Loop(Base):
    """ob_pilot.main 의 돌기: 가짜 시계 · 가짜 시세로."""
    T0 = 1798160400.0                                                                      # 2026-12-25 01:00 UTC
    COIN = {"bid_chg_q": [-1.0, 1.0], "ask_chg_q": [-1.0, 1.0], "share5_q": [0.0, 1.0], "score_cuts": [0.4, 0.9], "busy_cut": 1.0}
    UNITS = [{"bid_price": 100.0, "ask_price": 100.1, "bid_size": 1.0, "ask_size": 1.0}] * 15

    def flowing(self, markets):
        return {m: {"units": self.UNITS, "trade_price": 100.0, "trade_ts": self.clock.t - 1, "acc": self.clock.t - 1798160000.0} for m in markets}

    def run_main(self, trader, fetch, polls, coins=("KRW-AAA",), t0=None, poll_sec=10, pilot=(), listed=(), **more):
        """listed = 업비트의 원화 종목 전부(직전 조건 fit 을 쓸 때만 읽는다)."""
        with open(os.path.join(self.dir, "score.json"), "w", encoding="utf-8") as f:
            json.dump(dict({"version": "t", "pilot": dict(pilot, poll_sec=poll_sec), "markets": {m: self.COIN for m in coins}}, **more), f)
        self.clock = Clock(t0 or self.T0)
        env = {"OB_PILOT_MODE": "LIVE", "OB_PILOT_STATE_DIR": self.dir}
        with mock.patch.object(ol, "make_trader", lambda params, state_dir, version="": (trader, "")), mock.patch.object(ob, "fetch_quotes", fetch), \
                mock.patch.object(ob, "krw_markets", lambda: list(listed)), mock.patch.object(ob, "time", self.clock), mock.patch.dict(os.environ, env), \
                contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(ob.main(["--max-polls", str(polls), "--markets", "KRW-AAA"]), 0)
        return buf.getvalue()

    def test_main_loop_starts_the_trader_once_and_steps_it_every_poll(self):
        st = Stub()
        out = self.run_main(st, self.flowing, 2)
        self.assertIn("실주문(LIVE) + 그림자", out)
        self.assertEqual(st.calls, ["startup", (["KRW-AAA"], []), (["KRW-AAA"], None)])     # 처음 읽기는 판단하는 분(값은 아직 없음), 다음은 같은 분

    def test_warns_when_the_quotes_stop_but_not_when_they_flow(self):
        """12/25: 11시간 동안 사지 못했는데 알림이 없었다 → 값을 30분 넘게 못 내면 알린다."""
        ok, bad = Stub(), Stub()
        self.run_main(ok, self.flowing, 600)                                                # 100분
        self.assertEqual(ok.warned, [])

        def broken(markets):
            raise OSError("끊김")
        self.run_main(bad, broken, 600)
        self.assertTrue(bad.warned)
        self.assertLessEqual(len(bad.warned), 2)                                            # 기록에도 30분에 한 줄
        key, text, gap = bad.warned[0]
        self.assertEqual((key, gap), (["no_value_KRW-AAA"], 6 * 3600))
        self.assertIn("AAA", text)

    def test_a_second_coin_going_silent_is_told_too(self):
        tr = self.trader()

        def fetch(markets):
            late = self.clock.t - self.T0
            return self.flowing([m for m in markets if not (m == "KRW-AAA" and late > 1800 or m == "KRW-BBB" and late > 7200)])
        self.run_main(tr, fetch, 1300, coins=("KRW-AAA", "KRW-BBB"))                        # 3.6시간
        told = [x for x in self.sent if "못 내는 종목" in x]
        self.assertEqual([("AAA" in x, "BBB" in x) for x in told], [(True, False), (True, True)])

    def test_coins_only_in_the_settings_and_held_coins_off_the_list_are_read(self):
        tr, asked = self.trader(), set()
        self.buy(tr, t=self.T0 - 60, m="KRW-OLD")                                           # 예전에 샀는데 지금은 목록에도 설정에도 없다
        self.ex.px["KRW-OLD"] = 95.0

        def fetch(markets):
            asked.update(markets)
            q = self.flowing(markets)
            q["KRW-OLD"] = dict(q["KRW-OLD"], units=[{"bid_price": 95.0, "ask_price": 95.1, "bid_size": 1.0, "ask_size": 1.0}] * 15)
            return q
        self.run_main(tr, fetch, 1, coins=("KRW-AAA", "KRW-NEW"))
        self.assertEqual(asked, {"KRW-AAA", "KRW-NEW", "KRW-OLD"})
        self.assertEqual([(e["m"], e["why"]) for e in self.ledger() if e["ev"] == "sell"], [("KRW-OLD", "stop")])

    def test_new_levels_are_taken_without_a_restart(self):
        """날마다 평소 내기(ob_ready.py baseline)가 설정을 바꾸면 종목 · 경계 · 이름만 따라간다. 들고 있는 것과 견주는 것은 설정에서 빠져도 끝까지 읽는다."""
        tr, asked, path = self.trader(), [], os.path.join(self.dir, "score.json")
        self.buy(tr, t=self.T0 - 60, m="KRW-BBB")
        tr.s["ghosts"]["x"] = {"m": "KRW-CCC", "entry": 100.0, "t_in": self.T0, "x": {"target": 0.02, "stop": 0.02, "hold_sec": 14400}, "qty": 1.0, "cost": 100.0, "pnl": 0.3}

        def fetch(markets):
            asked.append(list(markets))
            if len(asked) == 3:
                ob.save_json(path, {"version": "auto-x", "made": "2026-12-25", "markets": {"KRW-NEW": self.COIN}, "pilot": {"order_krw": 9000}})
            if len(asked) == 6:
                Path(path).write_text('{"markets": {"KRW-BAD": {}}}', encoding="utf-8")                # 틀린 설정이면 쓰던 목록으로 이어 간다
            return self.flowing(markets)
        out = self.run_main(tr, fetch, 9, coins=("KRW-AAA", "KRW-BBB", "KRW-CCC", "KRW-DDD"), pilot={"fade_sec": 600})
        self.assertEqual((asked[2], asked[3], asked[8]), (["KRW-AAA", "KRW-BBB", "KRW-CCC", "KRW-DDD"], ["KRW-AAA", "KRW-BBB", "KRW-CCC", "KRW-NEW"], asked[3]))   # AAA 는 --markets 로 준 것
        self.assertIn("종목마다의 평소 값을 새로 읽었다: 1종목(새로 1 · 빠짐 4) · 설정 auto-x+turn", out)
        self.assertEqual([x[:14] for x in self.sent if "매수" not in x and "실주문 시작" not in x], ["⚠ [시범] 종목 목록을 "])      # 틀린 설정만 알린다. 평소를 새로 내는 것은 날마다 하는 일이다
        self.assertEqual((tr.ver, tr.p["order_krw"], out.count("종목 목록을 새로 읽지 못했다")), ("auto-x+turn", 10000, 1))
        self.assertIn("KRW-BBB", tr.s["pos"])

    def test_says_so_when_todays_levels_do_not_come(self):
        for made, polls, want in (("2026-12-24", 300, 0), ("2026-12-24", 400, 1), ("", 10, 1), (None, 400, 0)):        # T0 = 01:00 UTC. 02:00(11:00 KST)까지 기다려 준다
            st = Stub()
            self.run_main(st, self.flowing, polls, **({} if made is None else {"made": made}))
            told = {(key, gap) for key, text, gap in st.warned if key == "old_list"}
            self.assertEqual(told, {("old_list", 12 * 3600)} if want else set(), (made, polls))

    FIT = {"value24": 1e9, "range": 3.0, "spread30": 0.25}

    def test_with_the_conditions_on_every_coin_is_read_and_the_morning_line_names_the_fitting_ones(self):
        tr, asked = self.trader(), []

        def fetch(markets):
            asked.append(sorted(markets))
            q = self.flowing(markets)
            for m, v in q.items():
                v.update(value24=1e8 if m == "KRW-BBB" else 2e9, trade_price=100.0 if m == "KRW-CCC" or len(asked) % 2 else 103.5)      # BBB 는 거래가 적고 CCC 는 안 움직인다
            return q
        out = self.run_main(tr, fetch, 250, coins=("KRW-AAA", "KRW-BBB", "KRW-CCC"), t0=1798243200.0 - 2400, fit=self.FIT, listed=["KRW-AAA", "KRW-BBB", "KRW-CCC", "KRW-DDD"])
        self.assertEqual({tuple(x) for x in asked}, {("KRW-AAA", "KRW-BBB", "KRW-CCC", "KRW-DDD")})                      # DDD 는 평소를 몰라 사지 않지만 읽고 적는다
        self.assertIn("종목 원화 전부 (점수 설정 3", out)
        self.assertTrue([x for x in self.sent if "실주문 시작" in x][0].endswith(" · 살 종목은 직전 거래로 그때그때(3종목 가운데)"))
        self.assertTrue([x for x in self.sent if "지난 하루" in x][0].endswith(" · 지금 살 만한 종목 1개(AAA)"))
        self.assertIn(" · 지금 살 만한 종목 1개(AAA)", [x for x in out.splitlines() if "읽기 " in x][-2])
        with open(os.path.join(self.dir, ob.STATE_FMT % "taker"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["near"], ["KRW-AAA"])
        with mock.patch.dict(os.environ, {"OB_PILOT_STATE_DIR": self.dir}), contextlib.redirect_stdout(io.StringIO()) as buf:
            ob.main(["--status"])
        self.assertIn("지금 살 만한 종목 1개(AAA)", buf.getvalue())

    def test_the_list_of_coins_failing_does_not_lose_new_levels_or_stop_the_reading(self):
        tr, path, n = self.trader(), os.path.join(self.dir, "score.json"), [0]

        def fetch(markets):
            n[0] += 1
            if n[0] == 3:
                ob.save_json(path, {"version": "auto-x", "made": "2026-12-25", "fit": self.FIT, "markets": {"KRW-NEW": self.COIN}})
            return self.flowing(markets)
        out = self.run_main(tr, fetch, 9, fit=self.FIT, listed=[])                          # 빈 답은 못 받은 것으로 본다
        self.assertEqual((n[0], tr.ver, out.count("종목 목록을 새로 읽지 못했다")), (9, "auto-x", 2))
        self.assertIn("종목마다의 평소 값을 새로 읽었다: 1종목", out)

    def test_a_coin_that_left_upbit_is_dropped_but_a_held_one_is_kept(self):
        tr, asked = self.trader(), []
        self.buy(tr, t=self.T0 - 60, m="KRW-HELD")

        def fetch(markets):
            asked.append(sorted(markets))
            return self.flowing(markets)
        self.run_main(tr, fetch, 2, coins=("KRW-AAA", "KRW-GONE", "KRW-HELD"), fit=self.FIT, listed=["KRW-AAA", "KRW-NEW"])
        self.assertEqual(asked, [["KRW-AAA", "KRW-HELD", "KRW-NEW"]] * 2)

    def test_says_so_when_no_coin_fits_for_hours(self):
        for polls, want in ((1240, 0), (1450, 1)):                                          # 값을 모으는 30분 + 3시간 = 1260번. 30분마다 본다
            st = Stub()
            self.run_main(st, self.flowing, polls, fit=self.FIT, listed=["KRW-AAA"])
            self.assertEqual({(key, gap) for key, text, gap in st.warned}, {("no_fit", 12 * 3600)} if want else set(), polls)

    def test_the_trader_is_told_which_coins_are_strong_every_minute(self):
        """사는 신호가 켜진 분에는 그 종목이, 꺼진 분에는 아무것도 넘어가지 않는다."""
        st = Stub()

        def fetch(markets):
            minute = int((self.clock.t - self.T0) // 60)
            size = (2.0, 0.5) if minute in (32, 33) else (1.0, 1.0)                         # 매수 잔량이 두 배, 매도 잔량이 절반
            return {m: dict(q, units=[dict(u, bid_size=size[0], ask_size=size[1]) for u in q["units"]]) for m, q in self.flowing(markets).items()}
        self.run_main(st, fetch, 36 * 6)
        told = [st.strong[6 * k: 6 * k + 6] for k in range(36)]                             # 분마다 여섯 번 읽는다
        self.assertEqual([k for k in range(36) if told[k] == [["KRW-AAA"]] * 6], [32, 33])
        self.assertTrue(all(told[k] == [[]] * 6 for k in range(36) if k not in (32, 33)))

    def test_a_shadow_failure_does_not_stop_live_selling(self):
        """신호 계산이 탈 나면 새로 사지는 않지만, 들고 있는 것은 읽은 호가로 판다. 다른 가상 장부의 탈은 실주문과 상관없다."""
        real = ob.Pilot.on_poll
        for style, want in (("taker", (["KRW-AAA"], None)), ("maker", (["KRW-AAA"], []))):
            st = Stub()

            def on_poll(me, now, quotes, style=style):
                if me.style == style:
                    raise KeyError("x")
                return real(me, now, quotes)
            with mock.patch.object(ob.Pilot, "on_poll", on_poll):
                self.run_main(st, self.flowing, 5)
            self.assertEqual(st.calls[:2], ["startup", want])
            self.assertEqual(len(st.calls), 6)
            self.assertIn("새로 사지 않는다" if style == "taker" else "실주문은 그대로다", st.warned[0][1])

    def test_a_full_disk_does_not_stop_live_selling(self):
        st = Stub()
        with mock.patch.object(ob, "append_lines", mock.Mock(side_effect=OSError(28, "No space left on device"))):
            self.run_main(st, self.flowing, 5)
        self.assertEqual(len(st.calls), 6)
        self.assertIn("기록을 적지 못했다", st.warned[0][1])

    def test_one_line_when_the_day_ends(self):
        tr = self.trader()
        self.run_main(tr, self.flowing, 90, t0=1798243200.0 - 600)                          # 12/26 00:00 UTC(09:00 KST) 앞뒤
        lines = [x for x in self.sent if "지난 하루" in x]
        self.assertEqual(len(lines), 1)
        self.assertEqual(tr.s["day"], "2026-12-26")


class Honest(Base):
    """2026-12-26 전체 검토에서 나온 것."""

    def full_disk(self):
        """디스크가 찬 것처럼: 상태 · 장부를 적을 수 없다."""
        return mock.patch.object(ol, "open", mock.Mock(side_effect=OSError(28, "No space left on device")), create=True)

    def test_a_full_disk_blocks_buying_but_not_selling(self):
        tr = self.trader()
        with self.full_disk(), contextlib.redirect_stdout(io.StringIO()):
            self.buy(tr)
        self.assertEqual((self.ex.placed, tr.s["pos"], tr.s["orders"], tr.s["day_entries"]), ([], {}, {}, 0))
        self.assertEqual(len([x for x in self.sent if "디스크" in x]), 1)
        self.buy(tr, t=1060.0)
        self.assertEqual(len(self.ex.placed), 1)
        self.ex.px["KRW-AAA"] = 98.0
        with self.full_disk(), contextlib.redirect_stdout(io.StringIO()):
            tr.step(1065.0, quotes(bb=98.0, ba=98.1), None)
        self.assertEqual(([x[1] for x in self.ex.placed], tr.s["pos"]), (["bid", "ask"], {}))
        self.assertTrue(any("매도(손절)" in x for x in self.sent))
        tr.step(1070.0, quotes(), None)                                                     # 자리가 나면 지금 상태가 적힌다
        self.assertEqual(ol.load_state(self.dir)["pos"], {})

    def test_the_state_is_on_disk_before_the_message_goes_out(self):
        seen = []
        tr = self.trader()
        tr.notify = lambda text: seen.append(sorted(ol.load_state(self.dir)["pos"])) or True
        self.buy(tr)
        self.ex.px["KRW-AAA"] = 98.0
        tr.step(1005.0, quotes(bb=98.0, ba=98.1), None)
        self.assertEqual(seen[:2], [["KRW-AAA"], []])

    def test_says_so_when_a_held_coin_cannot_be_read(self):
        tr = self.trader(hold_sec=14400)
        self.buy(tr)
        for t in range(1005, 1300, 5):
            tr.step(float(t), {}, None)
        self.assertFalse([x for x in self.sent if "째 못 읽는다" in x])
        for t in range(1300, 1400, 5):
            tr.step(float(t), {}, None)
        self.assertEqual(len([x for x in self.sent if "째 못 읽는다" in x]), 1)             # 4시간 뒤가 아니라 5분 뒤에, 한 번
        tr.step(9000.0, quotes(), None)
        tr.step(9200.0, {}, None)                                                           # 다시 읽혔으면 거기서부터 센다
        self.assertEqual(len([x for x in self.sent if "째 못 읽는다" in x]), 1)

    def test_forget_is_only_for_what_cannot_be_sold(self):
        """제3세션 12/22 · 고문 ⑦ D: 같은 정리를 두 번 쳐서 그 뒤 새로 산 것을 장부에서 빼는 일."""
        tr = self.trader(loss_cap_krw=30000, daily_loss_cap_krw=10000)
        self.buy(tr)
        self.stuck(tr)
        ol.forget(self.dir, "KRW-AAA", 9900.0, now=1100.0)
        tr.s = ol.load_state(self.dir)
        self.ex.bal["AAA"] = 0.0
        self.buy(tr, t=1200.0)
        before = ol.load_state(self.dir)
        with self.assertRaisesRegex(ValueError, "규칙대로 판다"):
            ol.forget(self.dir, "KRW-AAA", 9900.0, now=1300.0)
        self.assertEqual(ol.load_state(self.dir), before)

    def test_one_order_that_cannot_be_checked_does_not_block_selling_the_others(self):
        tr = self.trader(max_open=2)
        self.buy(tr)
        self.ex.fail = "timeout_after"
        self.buy(tr, t=1060.0, m="KRW-BBB")
        oid, = tr.unresolved()
        self.ex.orders[oid] = {"state": "done", "trades": [{"price": "?", "volume": "1"}]}  # 거래소의 답이 이상하다(숫자가 아닌 값)
        self.ex.px["KRW-AAA"] = 98.0
        with contextlib.redirect_stdout(io.StringIO()):
            tr.step(1065.0, quotes(bb=98.0, ba=98.1), [("KRW-CCC", SC)])
        self.assertEqual([(x[0], x[1]) for x in self.ex.placed], [("KRW-AAA", "bid"), ("KRW-BBB", "bid"), ("KRW-AAA", "ask")])
        self.assertEqual((list(tr.unresolved()), tr.s["skips"].get("unresolved")), ([oid], 1))

    def test_an_alert_for_many_goes_out_when_one_of_them_is_new(self):
        tr = self.trader()
        with contextlib.redirect_stdout(io.StringIO()):
            for t, keys in ((0.0, ["a"]), (10.0, ["a"]), (20.0, ["a", "b"]), (30.0, ["b", "a"]), (40.0, [])):
                tr.alert(keys, "%d" % t, t, gap=100)
        self.assertEqual(self.sent, ["⚠ [시범] 0", "⚠ [시범] 20"])

    def test_the_days_line(self):
        tr = self.trader()
        self.buy(tr)
        self.assertEqual(tr.day_text(), "☀️ [시범] 지난 하루 매수 1번 · 손익 +0원 · 누적 +0원 · 들고 있는 것 AAA")
        (Path(self.dir) / ol.STOP_NAME).touch()
        self.assertIn("STOP 파일이 있어", tr.day_text())
        tr.s["halted"] = True
        self.assertIn("누적 손실 한도로 멈춰 있음", tr.day_text())


class Score(Base):
    """매도 알림의 성적(사용자 12/26 "수익률 수수료 제외 몇 프로 · 여태까지 평균 · 몇 건에 몇 건")."""

    def rows(self, *rows):
        with open(self.dir + "/ledger_live.jsonl", "a", encoding="utf-8") as f:
            f.write("".join(json.dumps(r) + "\n" if isinstance(r, dict) else r for r in rows))

    def sold(self, m, cost, got, fee=3.0, **more):
        return dict({"ev": "sell", "m": m, "funds": got + fee, "fee": fee, "pnl_krw": got - cost, "closed": True}, **more)

    def test_the_message_counts_what_was_sold_before_too(self):
        self.rows(self.sold("KRW-X", 10000, 10200), self.sold("KRW-Y", 6000, 5880), self.sold("KRW-X", 10000, 9900))       # +2% −2% −1%
        tr = self.trader()
        self.buy(tr)
        self.ex.px["KRW-AAA"] = 98.0
        tr.step(1005.0, quotes(bb=98.0, ba=98.1), None)
        pct = [json.loads(x) for x in open(self.dir + "/ledger_live.jsonl", encoding="utf-8")][-1]["pnl_pct"]
        first, new, second = self.sent[-1].split("\n")
        self.assertIn("🔴 [시범] KRW-AAA 매도(손절) %+.2f%% " % pct, first)
        self.assertEqual(new, "손절 −1%%로 산 것 1건 중 0건 이김(0%%) · 평균 %+.2f%%" % pct)      # 앞의 셋은 어느 폭으로 샀는지 적히지 않은 것이다
        self.assertTrue(first.endswith("원 (수수료 뺀 값)"))                                  # 산 뒤로 오른 적이 없으면 꼭대기는 적지 않는다
        self.assertLess(pct, 100 * (98.0 / 100.1 - 1))                                        # 수수료가 빠져 있다
        self.assertTrue(second.startswith("지금까지 4건 중 1건 이김(25%%) · 평균 %+.2f%%(이길 때 +2.00 · 질 때 %+.2f) · 누적 " % ((2 - 2 - 1 + pct) / 4, (-2 - 1 + pct) / 3)), second)
        self.assertIn("끝난 4건 중 1건 이김", ol.summary(self.dir))

    def test_a_sale_in_pieces_is_one_and_what_a_person_cleared_is_none(self):
        self.rows(self.sold("KRW-X", 5000, 5150, closed=False), self.sold("KRW-Y", 6000, 6060), self.sold("KRW-X", 5000, 4950),   # X: +100/10000 = +1%
                  self.sold("KRW-Z", 3000, 2000, closed=False), {"ev": "forget", "m": "KRW-Z", "pnl_krw": -3000.0}, self.sold("KRW-Z", 6000, 5940), '{"ev": "sell", "m"')
        self.assertEqual([round(x, 9) for x in ol.tally(self.dir)], [3, 2, round(1 / 3, 9), 1.0, -1.0])

    def test_nothing_sold_yet(self):
        self.assertEqual((ol.tally(self.dir), ol.tally_text(self.dir), ol.peaks_text(self.dir, 0.0), ol.record_text(self.dir)), ((0, 0, 0.0, 0.0, 0.0), "", "", ""))

    def test_what_was_really_won_and_lost(self):
        """제3세션 12/28 "184건 전체의 실제 평균 이익과 평균 손실도 기존 장부로": 이길 때 · 질 때 · 손익비 · 본전이 되려면 · 번 것과 잃은 것 · 낙폭. 꺾이면 팔기(꼭대기가 적힌 것)부터는 따로 한 줄 더."""
        self.rows(self.sold("KRW-X", 10000, 10100), self.sold("KRW-Y", 10000, 9800), self.sold("KRW-X", 5000, 5010, closed=False), self.sold("KRW-X", 5000, 5040),
                  self.sold("KRW-Z", 10000, 9900, top=100.0), self.sold("KRW-X", 10000, 10000, top=100.0), self.sold("KRW-X", 10000, 10300, top=100.0))
        self.assertEqual(ol.record_text(self.dir).split("\n"), [                                # +1% −2% +0.5% │ −1% 0% +3%. 돈: +100 −200 +50 −100 0 +300
            "", "📊 실제로 끝난 6건: 이김 50%(본전은 40%부터) · 이길 때 +1.50% · 질 때 -1.00% · 손익비 1.50 · 번 것 +450원 · 잃은 것 -300원 · 가장 깊은 낙폭 -250원",
            "· 그 가운데 꺾이면 팔기부터 3건: 이김 33%(본전은 14%부터) · 이길 때 +3.00% · 질 때 -0.50% · 손익비 6.00 · 번 것 +300원 · 잃은 것 -100원 · 가장 깊은 낙폭 -100원"])
        self.assertIn("(이길 때 +1.50 · 질 때 -1.00) · ", ol.tally_text(self.dir))
        self.setUp()
        new = {"top": 103.5, "qty": 100.0, "hold_sec": 1.0, "why": "turn"}
        self.rows(self.sold("KRW-X", 10000, 10100, **new), self.sold("KRW-X", 10000, 10300, **new))      # 진 것이 없으면 손익비를 댈 수 없고, 모두 꺾이면 팔기부터의 것이면 한 줄이다
        self.assertEqual(ol.record_text(self.dir), "\n📊 실제로 끝난 2건: 이김 100% · 이길 때 +2.00% · 번 것 +400원 · 잃은 것 +0원 · 가장 깊은 낙폭 0원")
        self.assertIn("이김(100%) · 평균 +2.00% · ", ol.tally_text(self.dir))
        self.rows(self.sold("KRW-X", 10000, 10200))                                             # 시작 알림에는 두 줄, 아침 글에는 모두의 것 한 줄만
        start, morning = (self.trader().peaks_text(0.0, *x).split("\n📈")[0].split("\n") for x in ((True,), ()))
        self.assertEqual((len(start), start[:2], start[2].split(":")[0]), (3, morning, "· 그 가운데 꺾이면 팔기부터 2건"))

    def test_what_was_bought_with_the_stop_in_use_has_its_own_line(self):
        """손절을 바꾼 뒤(사용자 12/28) 덜 잃는지 보려면 그 폭으로 산 것만 따로 봐야 한다: 앞의 206건과 섞이면 평균이 움직이지 않는다."""
        said = lambda *x, **p: self.trader(**p).peaks_text(0.0, *x).split("\n📈")[0].split("\n")[2:]      # noqa: E731
        self.rows(self.sold("KRW-X", 10000, 9800), self.sold("KRW-X", 10000, 9750, stop=0.02))
        self.assertEqual(said(stop=0.01), [])                                                   # 아직 없으면 적지 않는다
        self.rows(self.sold("KRW-X", 5000, 4940, closed=False, stop=0.01), self.sold("KRW-X", 5000, 4940, stop=0.01), self.sold("KRW-Y", 10000, 10060, stop=0.01), self.sold("KRW-Y", 10000, 9750, stop=0.02))
        line = "· 그 가운데 손절 −1%로 산 2건: 이김 50%(본전은 67%부터) · 이길 때 +0.60% · 질 때 -1.20% · 손익비 0.50 · 번 것 +60원 · 잃은 것 -120원 · 가장 깊은 낙폭 -120원"
        self.assertEqual((said(stop=0.01), said(True, stop=0.01)), ([line], [line]))            # 아침 글과 시작 알림에 다 있다
        self.assertEqual([x.split(":")[0] for x in said(stop=0.02)], ["· 그 가운데 손절 −2%로 산 2건"])
        self.assertEqual([ol.tally_text(self.dir, x) for x in (0.01, 0.015, None)], [            # 매도 알림에는 그 폭의 것을 앞에
            "손절 −1%로 산 것 2건 중 1건 이김(50%) · 평균 -0.30%(이길 때 +0.60 · 질 때 -1.20)\n지금까지 5건 중 1건 이김(20%) · 평균 -1.52%(이길 때 +0.60 · 질 때 -2.05) · "]
                         + ["지금까지 5건 중 1건 이김(20%) · 평균 -1.52%(이길 때 +0.60 · 질 때 -2.05) · "] * 2)
        self.setUp()
        self.rows(self.sold("KRW-X", 10000, 9900, stop=0.01))
        self.assertEqual((said(stop=0.01), ol.tally_text(self.dir, 0.01)), ([], "지금까지 1건 중 0건 이김(0%) · 평균 -1.00% · "))      # 모두 그 폭이면 위의 줄과 같으므로 적지 않는다

    def test_the_sell_notice_puts_the_stop_in_use_first(self):
        """제3세션 12/29 "기존 227건의 성적과 섞으면 개선 여부를 판단하기 어렵습니다": 둘째 줄에 지금의 폭으로 산 것만, 셋째 줄에 지금까지의 것. 바꾸기 앞에 산 것이 팔리면 셋째 줄에만 든다."""
        self.rows(self.sold("KRW-X", 10000, 9800, stop=0.02), self.sold("KRW-X", 10000, 10060, stop=0.01))
        old = self.trader(stop=0.02)
        self.buy(old)                                                                           # −2% 로 산 것을 들고 −1% 로 다시 띄웠다
        tr = self.trader(stop=0.01)
        tr.s = ol.load_state(self.dir)
        self.ex.px["KRW-AAA"] = 97.5
        tr.step(2005.0, quotes(bb=97.5, ba=97.6), None)
        pct = [json.loads(x) for x in open(self.dir + "/ledger_live.jsonl", encoding="utf-8")][-1]["pnl_pct"]
        first, second, third = self.sent[-1].split("\n")
        self.assertIn("🔴 [시범] KRW-AAA 매도(손절) %+.2f%% " % pct, first)
        self.assertEqual(second, "손절 −1%로 산 것 1건 중 1건 이김(100%) · 평균 +0.60%")
        self.assertTrue(third.startswith("지금까지 3건 중 1건 이김(33%%) · 평균 %+.2f%%(이길 때 +0.60 · 질 때 %+.2f) · 누적 " % ((-2 + 0.6 + pct) / 3, (-2 + pct) / 2)), third)

    def test_what_was_sold_is_split_by_how_high_it_had_been(self):
        """제3세션 12/28: 산 뒤의 꼭대기(거기서 팔았으면 수수료를 빼고 몇 %)로 나눠, 칸마다 몇 건 · 평균 · 합계, 그 가운데 손절된 것과 그 손실."""
        def one(top, got, why="turn", cost=6003.0, qty=60.0, **more):                          # 100원에 60개를 샀다(수수료 3원)
            return self.sold("KRW-X", cost, got, **dict({"qty": qty, "top": top, "why": why, "t": 1800000000.0, "hold_sec": 100.0}, **more))
        self.rows(one(99.9, 5870.0, "stop"), one(100.05, 5880.0, "stop"), one(100.3, 5876.0, "stop"), one(100.5, 6010.0), one(100.55, 5872.0, "stop"), one(100.9, 6020.0), one(103.0, 6150.0),
                  one(None, 9999.0), {k: v for k, v in one(1, 9999.0).items() if k != "top"},      # 꼭대기를 재지 않던 때의 것
                  one(100.4, 3000.0, cost=3001.5, qty=30.0, closed=False), one(100.4, 2950.0, "stop", cost=3001.5, qty=30.0))      # 두 번에 나눠 팔린 것은 한 건
        pct = lambda *gots: sum(100 * (g / 6003.0 - 1) for g in gots) / len(gots)
        self.assertEqual(ol.peaks_text(self.dir, 0.0).split("\n"), ["", "📈 산 뒤 꼭대기에서 팔았으면 얼마였나로 나눈 것(꺾이면 팔기부터 8건) → 실제로 끝난 값",
                         "· 본전에도 못 간 것: 2건 · 평균 %+.2f%% · -256원 (손절 2건 -256원)" % pct(5870, 5880),
                         "· 0.2 ~ 0.5%%: 4건 · 평균 %+.2f%% · -304원 (손절 3건 -311원)" % pct(5876, 6010, 5872, 5950),
                         "· 0.5 ~ 1%%: 1건 · 평균 %+.2f%% · +17원" % pct(6020), "· 2%% 넘게: 1건 · 평균 %+.2f%% · +147원" % pct(6150)])

    def test_how_many_never_reached_even_before_and_after_the_stop_changed(self):
        """제3세션 12/29 "한 번도 본전에 못 간 매수의 비율" 을 −1% 로 바꾼 뒤에 산 것만 따로. 한쪽이 없으면 적지 않는다."""
        one = lambda top, stop=None, m="KRW-X", t=1800000000.0: self.sold(m, 6003.0, 5930.0, t=t, qty=60.0, top=top, why="stop", hold_sec=100.0, **({"stop": stop} if stop else {}))      # noqa: E731
        line = lambda *x: [y for y in ol.peaks_text(self.dir, 0.0, *x).split("\n") if "비율" in y]      # noqa: E731
        self.rows(one(99.9), one(100.05, 0.02), one(100.4, 0.02))                               # 어느 폭인지 적지 않던 때의 것도 '그 앞의 것' 이다
        self.assertEqual(line(0.01), [])
        self.rows(one(100.0, 0.01), one(100.2, 0.01), one(101.5, 0.01), one(99.0, 0.01), dict(one(99.0, 0.01), top=None), one(99.0, 0.01, "KRW-DOS", ol.BLIND_FROM + 200))      # 꼭대기를 못 잰 것 · 1/14 까지 빼 둔 것은 세지 않는다
        self.assertEqual(line(0.01), ["· 본전에도 못 간 비율: 손절 −1%로 산 것 50%(2/4) · 그 앞의 것 67%(2/3) (손절이 좁으면 저절로 는다)"])
        self.assertEqual((line(), line(0.015)), ([], []))
        self.assertIn("비율: 손절 −1%로 산 것 50%(2/4)", self.trader(stop=0.01).peaks_text(0.0))

    def test_the_research_window_is_left_out_of_the_split(self):
        x = {"qty": 60.0, "top": 100.6, "why": "turn", "hold_sec": 100.0}
        self.rows(self.sold("KRW-DOS", 6003.0, 6020.0, t=ol.BLIND_FROM + 99, **x), self.sold("KRW-DOS", 6003.0, 6010.0, t=ol.BLIND_FROM + 100, **x), self.sold("KRW-X", 6003.0, 6005.0, t=ol.BLIND_FROM + 100, **x))
        self.assertIn("꺾이면 팔기부터 2건 · 1/14 까지 빼 둔 것 1)", ol.peaks_text(self.dir, ol.BLIND_UNTIL - 1))
        self.assertIn("꺾이면 팔기부터 3건)", ol.peaks_text(self.dir, ol.BLIND_UNTIL))

    def test_the_split_comes_with_the_start_and_never_stops_it(self):
        tr = self.trader()
        tr.startup(1000.0)
        self.assertNotIn("📈", self.sent[-1])
        self.rows(self.sold("KRW-X", 6003.0, 6020.0, t=1.0, hold_sec=1.0, qty=60.0, top=100.6, why="turn"))
        (Path(self.dir) / ol.STOP_NAME).touch()
        tr.startup(1000.0, " · 덧붙임")
        self.assertTrue(self.sent[-1].startswith("▶️ [시범] 실주문 시작 · "), self.sent[-1])
        self.assertIn(" · 덧붙임 · STOP 파일이 있어 새로 사지 않음\n📊 실제로 끝난 1건: 이김 100% · 이길 때 +0.28% · ", self.sent[-1])
        self.assertIn("낙폭 0원\n📈 산 뒤 꼭대기에서", self.sent[-1])
        self.rows(self.sold("KRW-X", 6003.0, 5900.0, t=1.0, hold_sec=1.0))                     # 꼭대기를 재지 않던 때의 것이 섞이면 한 줄 더
        tr.startup(1000.0)
        self.assertRegex(self.sent[-1], r"\n📊 실제로 끝난 2건: 이김 50%.*\n· 그 가운데 꺾이면 팔기부터 1건: 이김 100% .*\n📈 산 뒤 꼭대기에서")
        self.rows(self.sold("KRW-X", 6003.0, 6020.0, top="x"))                                 # 뜻밖의 줄
        tr.startup(1000.0)
        self.assertTrue(self.sent[-1].endswith("\n📈 꼭대기로 나눈 표를 만들지 못했다(KeyError)"), self.sent[-1])


class Turn(Base):
    """꼭대기를 따라가다 꺾이면 판다 — 실주문 쪽(사용자 12/26). 산 값 100.1: 바닥(+0.2%) 100.3002, 목표(+2%) 102.102."""

    def make(self, **over):
        return self.trader(**dict({"fade_sec": 600, "target": 0.02, "stop": 0.02, "hold_sec": 14400}, **over))

    def go(self, tr, t, bb, strong=(), cands=None):
        self.ex.px["KRW-AAA"] = bb
        tr.step(t, quotes(bb=bb, ba=bb + 0.1), cands, strong)

    def path(self, tr, *steps, t=1005.0, strong=()):
        for bb in steps:
            self.go(tr, t, bb, strong)
            t += 5
        return t

    def sells(self):
        return [e["why"] for e in self.ledger() if e["ev"] == "sell"]

    def test_the_rule_is_the_shadows_rule(self):
        p = dict(PARAMS, target=0.02, stop=0.02, hold_sec=14400, fade_sec=600)
        got = {}
        for bb in (97.9, 98.0, 99.0, 100.19, 100.2, 100.39, 100.5, 100.7, 101.0, 101.695, 102.0, 103.0, 104.0):
            for top in (100.2, 100.5, 101.0, 102.0, 104.0, 108.0):
                for still in (0, 599, 600):
                    for held in (0, 14400):
                        for strong in (True, False):
                            for q in (p, dict(p, fade_gap=0.005), dict(p, fade_sec=0), {k: p[k] for k in ("target", "stop", "hold_sec")}):
                                why = ol.exit_reason(bb, 100.0, held, q, max(top, bb), still, strong)
                                self.assertEqual(why, ob.exit_reason(bb, 100.0, held, q, max(top, bb), still, strong))
                                got[why] = got.get(why, 0) + 1
        self.assertEqual(sorted(map(str, got)), ["None", "stop", "target", "time", "turn"])

    def test_follows_the_rise_past_the_target_and_sells_near_the_peak(self):
        tr = self.make()
        self.buy(tr)
        t = self.path(tr, 100.0, 100.6, 101.4, 102.5, 104.0, 105.0, 104.8)
        self.assertEqual(self.sells(), [])                                                  # +2% 를 넘어도 오르는 동안은 둔다. 0.2% 밀린 것은 꺾인 것이 아니다
        self.go(tr, t, 104.6)
        self.assertEqual((self.sells(), tr.s["pos"]), (["turn"], {}))
        sell, held = [e for e in self.ledger() if e["ev"] in ("sell", "if_held")]
        self.assertEqual((sell["bb"], sell["top"]), (104.6, 105.0))
        self.assertAlmostEqual(sell["pnl_krw"], 10000 / 100.1 * 104.6 * 0.9995 - 10005, places=1)
        self.assertRegex(self.sent[-1], r"^🔵 \[시범\] KRW-AAA 매도\(꺾임\) \+4\.39% \+439원 \(수수료 뺀 값 · 꼭대기였으면 \+4\.79%\)\n지금까지 1건 중 1건 이김\(100%\) · 평균 \+4\.39% · 누적 \+439원$")
        self.assertEqual((held["why"], held["hold_sec"], held["real_krw"]), ("target", 20.0, sell["pnl_krw"]))      # 예전 규칙이면 102.5 에 닿았을 때 팔렸다 — 그 값으로 바로 견준다
        self.assertAlmostEqual(held["pnl_krw"], 10000 / 100.1 * 102.5 * 0.9995 - 10005, places=1)
        self.assertEqual((tr.s["ghosts"], tr.s["turn"]["n"]), ({}, 1))
        self.go(tr, t + 5, 104.6, cands=[("KRW-AAA", SC)])                                  # 쉬지 않는다: 다음 신호에 바로 산다
        self.assertIn("KRW-AAA", tr.s["pos"])

    def test_strength_is_left_alone_and_checked_again_every_time(self):
        tr = self.make()
        self.buy(tr)
        t = self.path(tr, 101.5, 101.0, 100.4, strong=("KRW-AAA",))                         # 1.1% 밀렸지만 힘이 붙어 있다
        self.assertEqual(self.sells(), [])
        t = self.path(tr, 102.0, 103.0, 102.5, t=t, strong=("KRW-AAA",))                    # 다시 오른다
        self.assertEqual(self.sells(), [])
        self.go(tr, t, 102.5)                                                               # 힘이 빠졌다 → 이미 꼭대기에서 0.3% 넘게 내려와 있으니 지금 값에 판다
        self.assertEqual(self.sells(), ["turn"])

    def test_strength_does_not_hold_back_the_stop_or_the_time(self):
        tr = self.make()
        self.buy(tr)
        self.path(tr, 104.1, 98.0, strong=("KRW-AAA",))
        self.assertEqual(self.sells(), ["stop"])
        self.buy(tr, 2000.0)
        self.path(tr, 104.1, t=2000.0 + 14400, strong=("KRW-AAA",))
        self.assertEqual(self.sells(), ["stop", "time"])

    def test_ten_minutes_without_a_new_high_count_from_the_last_high(self):
        tr = self.make()
        self.buy(tr)
        self.go(tr, 1005.0, 100.7)
        self.go(tr, 1500.0, 100.8)                                                          # 새 고점 — 여기서부터 다시 센다
        self.go(tr, 1700.0, 100.8)
        self.go(tr, 2095.0, 100.8)
        self.assertEqual(self.sells(), [])
        self.go(tr, 2100.0, 100.8, strong=("KRW-AAA",))                                     # 10분이 됐지만 힘이 붙어 있다
        self.assertEqual(self.sells(), [])
        self.go(tr, 2105.0, 100.8)
        self.assertEqual(self.sells(), ["turn"])

    def test_below_the_floor_it_waits_for_the_stop(self):
        tr = self.make()
        self.buy(tr)
        self.path(tr, 101.0, 100.3, 99.0, 98.2)
        self.assertEqual(self.sells(), [])
        self.path(tr, 98.0, t=1100.0)
        self.assertEqual((self.sells(), tr.s["ghosts"], tr.s["turn"]["n"]), (["stop"], {}, 0))      # 예전 규칙과 같은 값에 팔렸다 — 견줄 것이 없다
        self.assertRegex(self.sent[-1], r"매도\(손절\) -2\.\d\d% -\d+원 \(수수료 뺀 값 · 꼭대기였으면 \+0\.80%\)")

    def test_the_message_says_what_slipped_between_deciding_and_selling(self):
        """2026-12-27 밤 HOLO: 50.5 에 사서 49.4 를 보고 팔기로 했는데 49.3 에 팔렸다. 그 한 칸(0.2%)이 어디에도 안 보였다(제3세션 12/28)."""
        for fill, more in ((49.3, " · 팔기로 한 때의 값이면 -2.28%"), (49.4, ""), (49.5, " · 팔기로 한 때의 값이면 -2.28%")):
            self.setUp()
            tr = self.make()
            self.buy(tr, ba=50.5)
            self.go(tr, 1005.0, 49.5)
            self.assertEqual(self.sells(), [])
            self.ex.on_place = lambda _id: self.ex.px.update({"KRW-AAA": fill})                            # 보낸 뒤 팔리기 전에 값이 움직였다
            self.go(tr, 1010.0, 49.4)
            self.assertEqual(self.sells(), ["stop"])
            net = 100 * (fill * 0.9995 / (50.5 * 1.0005) - 1)
            self.assertIn("매도(손절) %+.2f%% %+.0f원 (수수료 뺀 값%s)\n" % (net, 100.05 * net, " · 꼭대기였으면 -2.08%" + more), self.sent[-1])
            sell = [e for e in self.ledger() if e["ev"] == "sell"][-1]
            self.assertEqual((sell["bb"], round(sell["avg"], 6), sell["slip_pct"]), (49.4, fill, round(100 * (fill / 49.4 - 1), 4)))
        self.buy(tr, 2000.0)
        tr.apply("x", {"m": "KRW-AAA", "side": "ask", "t": 2005.0, "info": {"why": "stop"}}, {"volume": tr.s["pos"]["KRW-AAA"]["qty"], "funds": 9800.0, "fee": 4.9}, 2006.0)
        self.assertIn("원 (수수료 뺀 값)\n", self.sent[-1])                                                  # 팔기로 한 때의 값을 모르면 적지 않는다

    def test_a_stop_after_the_target_was_passed_is_compared_too(self):
        """목표를 지나 따라가다 한 번에 손절까지 떨어진 것: 예전 규칙이면 목표에서 팔렸다. 이 손해가 견줌에서 빠지면 새 규칙이 좋아 보인다."""
        tr = self.make()
        self.buy(tr)
        self.path(tr, 102.4, 97.0)
        self.assertEqual(self.sells(), ["stop"])
        row, = [e for e in self.ledger() if e["ev"] == "if_held"]
        self.assertEqual((row["why"], row["real_krw"], row["sold"], row["ver"]), ("target", round(tr.s["cum_pnl"], 2), "stop", "v-test"))
        self.assertAlmostEqual(row["pnl_krw"], 10000 / 100.1 * 102.4 * 0.9995 - 10005, places=1)
        self.assertEqual(tr.s["turn"]["n"], 1)

    def test_a_target_touched_after_the_stop_was_decided_is_not_compared(self):
        """손절로 정했는데 거래소가 거절한 사이 +2% 를 찍고 내려온 것: 예전 규칙이어도 같은 값에 팔렸다."""
        tr = self.make()
        self.buy(tr)
        for t, bb in ((1005.0, 98.0), (1070.0, 102.4)):
            self.ex.fail = "reject"
            self.go(tr, t, bb)
        self.go(tr, 1140.0, 99.0)
        self.assertEqual((self.sells(), len(self.ex.placed), tr.s["ghosts"], tr.s["turn"]["n"]), (["stop"], 4, {}, 0))
        self.assertEqual([e for e in self.ledger() if e["ev"] == "if_held"], [])

    def test_what_holding_on_would_have_made_is_written_down_without_a_message(self):
        tr = self.make()
        self.buy(tr)
        self.path(tr, 101.1, 100.7)
        self.assertEqual(self.sells(), ["turn"])
        real, n = tr.s["cum_pnl"], len(self.sent)
        self.go(tr, 1500.0, 99.0)
        self.assertEqual((tr.s["turn"]["n"], len(tr.s["ghosts"])), (0, 1))                  # 아직 정해지지 않았다
        tr.s = ol.load_state(self.dir)                                                      # 다시 띄워도 이어진다
        self.go(tr, 2000.0, 98.0)
        row, = [e for e in self.ledger() if e["ev"] == "if_held"]
        held = 10000 / 100.1 * 98.0 * 0.9995 - 10000 * 1.0005
        self.assertEqual((row["why"], row["hold_sec"], row["real_krw"]), ("stop", 1000.0, round(real, 2)))
        self.assertAlmostEqual(row["pnl_krw"], held, places=2)
        self.assertEqual((tr.s["ghosts"], tr.s["cum_pnl"], len(self.sent)), ({}, real, n))  # 손익 · 알림에는 넣지 않는다
        want = " · 지금까지 꼭대기를 따라간 것 1번 %+.0f원(예전처럼 목표나 손절에 팔았으면 %+.0f원)" % (real, held)
        self.assertIn(want, tr.day_text())
        self.assertIn(want, ol.summary(self.dir))
        self.assertIn("꺾임 1 / 식음 0", ol.summary(self.dir))

    def test_a_comparison_that_cannot_be_finished_is_dropped(self):
        tr = self.make()
        self.buy(tr)
        self.path(tr, 101.1, 100.5)
        tr.step(1000.0 + 14400 + ol.NOQUOTE_SEC - 1, {}, None)
        self.assertEqual(len(tr.s["ghosts"]), 1)
        tr.step(1000.0 + 14400 + ol.NOQUOTE_SEC, {}, None)
        self.assertEqual((tr.s["ghosts"], tr.s["turn"]["n"]), ({}, 0))

    def test_a_sale_that_did_not_go_through_is_decided_again_at_the_next_price(self):
        """목표 · 손절은 한 번 정하면 끝까지 팔지만, 꺾임은 이익일 때만 파는 것이라 값이 바닥 아래로 내려왔으면 팔지 않는다."""
        tr = self.make()
        self.buy(tr)
        self.go(tr, 1005.0, 101.1)
        self.ex.fail = "reject"
        self.go(tr, 1010.0, 100.5)
        self.assertEqual(self.sells(), [])
        self.go(tr, 1080.0, 100.2)
        self.assertEqual((self.sells(), len(self.ex.placed)), ([], 2))
        self.go(tr, 1085.0, 100.4)
        self.assertEqual(self.sells(), ["turn"])

    def test_the_rest_of_a_partly_filled_sale_follows_the_same_rule(self):
        tr = self.make()
        self.buy(tr)
        self.go(tr, 1005.0, 101.1)
        self.ex.sell_only = 20.0
        self.go(tr, 1010.0, 100.5)
        self.ex.sell_only = None
        self.assertEqual((len(tr.s["ghosts"]), round(tr.s["pos"]["KRW-AAA"]["qty"], 3)), (1, round(10000 / 100.1 - 20, 3)))
        self.go(tr, 1015.0, 100.0)
        self.assertEqual(self.sells(), ["turn"])
        self.go(tr, 1020.0, 98.0)
        self.assertEqual(self.sells(), ["turn", "stop"])

    def test_what_was_bought_before_keeps_the_rule_of_that_time(self):
        tr = self.make(fade_sec=0)
        self.buy(tr)
        self.assertEqual(sorted(tr.s["pos"]["KRW-AAA"]["x"]), ["hold_sec", "stop", "target"])
        tr2 = self.make()
        tr2.s = ol.load_state(self.dir)
        self.path(tr2, 102.0, 100.5)
        self.assertEqual(self.sells(), [])
        self.go(tr2, 9000.0, 102.2)
        self.assertEqual((self.sells(), tr2.s["turn"]["n"]), (["target"], 0))
        self.assertEqual([e for e in self.ledger() if e["ev"] == "if_held"], [])            # 새 규칙으로 판 것이 아니다

    def test_what_was_bought_under_the_cooling_rule_follows_the_new_one(self):
        """12/26 밤 판을 바꿀 때 들고 있던 것: 산 때의 규칙에 fade_gap 이 없다. 그때 판 것을 견주던 것(hit 이 없다)은 끝까지 견주되 새 규칙의 합에는 넣지 않는다."""
        tr = self.make()
        self.buy(tr)
        self.assertEqual(sorted(tr.s["pos"]["KRW-AAA"]["x"]), ["fade_gap", "fade_min", "fade_sec", "hold_sec", "stop", "target"])
        del tr.s["pos"]["KRW-AAA"]["x"]["fade_gap"]
        tr.ver = "v-new"                                                                    # 장부에는 살 때의 설정 이름이 남는다
        tr.s["ghosts"]["old"] = {"m": "KRW-AAA", "entry": 100.0, "t_in": 900.0, "x": {"target": 0.02, "stop": 0.02, "hold_sec": 14400}, "qty": 1.0, "cost": 100.05, "pnl": 0.2}
        self.path(tr, 103.0, 102.6)
        self.assertEqual(self.sells(), ["turn"])
        self.assertEqual([(e["id"] == "old", e["why"], e["sold"], e["ver"]) for e in self.ledger() if e["ev"] == "if_held"], [(True, "target", "fade", ""), (False, "target", "turn", "v-test")])
        self.assertEqual((tr.s["ghosts"], tr.s["turn"]["n"]), ({}, 1))

    def test_a_state_file_without_the_new_fields_loads(self):
        st = {k: v for k, v in ol.new_state().items() if k not in ("ghosts", "turn")}
        (Path(self.dir) / ol.STATE_NAME).write_text(json.dumps(dict(st, fade={"n": 3, "real": 50.0, "held": 10.0})), encoding="utf-8")
        got = ol.load_state(self.dir)
        self.assertEqual((got["ghosts"], got["turn"], ol.turn_text(got)), ({}, {"n": 0, "real": 0.0, "held": 0.0}, ""))      # 예전 규칙의 합은 섞지 않는다


class Guards(Base):
    def test_live_limits_match_the_shadow_limits_and_exact_targets_are_not_missed(self):
        self.assertEqual(ol.LIVE_MAX, ob.HARD_MAX)
        self.assertEqual(ol.exit_reason(1.111, 1.100, 0, PARAMS), "target")
        self.assertEqual(ol.exit_reason(1.089, 1.100, 0, PARAMS), "stop")
        self.assertEqual(ol.over_limits(dict(PARAMS, order_krw=20000, max_open=4)), ["max_open", "order_krw"])
        tr, why = ol.make_trader(dict(PARAMS, order_krw=20000), self.dir, environ={}, exchange=self.ex)
        self.assertIsNone(tr)
        self.assertIn("order_krw", why)

    def test_exact_target_sells_in_live_too(self):
        tr = self.trader()
        self.ex.px["KRW-AAA"] = 1.100
        tr.step(1000.0, quotes(bb=1.099, ba=1.100), [("KRW-AAA", SC)])                                     # 호가 차이 0.09%
        self.assertIn("KRW-AAA", tr.s["pos"])
        self.ex.px["KRW-AAA"] = 1.111
        tr.step(1005.0, quotes(bb=1.111, ba=1.112), None)
        self.assertEqual([e["why"] for e in self.ledger() if e["ev"] == "sell"], ["target"])

    def test_the_ten_research_coins_are_not_bought_in_the_blind_window_unless_allowed(self):
        tr = self.trader()
        self.ex.px["KRW-SANC"] = 100.1
        t = ol.BLIND_FROM + 60.0
        tr.step(t, quotes("KRW-SANC"), [("KRW-SANC", SC)])
        self.assertEqual(self.ex.placed, [])
        self.assertEqual(tr.s["skips"].get("blind"), 1)
        tr.step(ol.BLIND_UNTIL + 60.0, quotes("KRW-SANC"), [("KRW-SANC", SC)])                              # 1/14 부터는 산다
        self.assertEqual(len(self.ex.placed), 1)
        tr2 = self.trader(blind_ok=True)
        tr2.s = ol.new_state()
        self.ex.bal.pop("SANC", None)
        tr2.step(t, quotes("KRW-SANC"), [("KRW-SANC", SC)])                                                 # 고문이 허락하면
        self.assertEqual(len(self.ex.placed), 2)
        self.assertEqual(sorted(ol.BLIND_MARKETS), sorted(ob.MARKETS))


class Making(Base):
    def test_make_trader_needs_keys_and_never_prints_them(self):
        env = {"OB_PILOT_ENV_FILE": os.path.join(self.dir, "없음.env")}
        tr, why = ol.make_trader(PARAMS, self.dir, environ=env)
        self.assertIsNone(tr)
        self.assertIn("API 키가 없다", why)
        with open(os.path.join(self.dir, "k.env"), "w", encoding="utf-8") as f:
            f.write('UPBIT_ACCESS_KEY="abc-access"\nUPBIT_SECRET_KEY=xyz-secret\n')
        tr, why = ol.make_trader(PARAMS, self.dir, version="v1", environ={"OB_PILOT_ENV_FILE": os.path.join(self.dir, "k.env")})
        self.assertEqual(why, "")
        self.assertIsInstance(tr.ex, hx.Upbit)
        self.assertEqual((tr.ex.access, tr.ex.secret, tr.ver), ("abc-access", "xyz-secret", "v1"))
        self.assertNotIn("xyz-secret", why)

    def test_a_long_message_goes_out_in_parts(self):
        """텔레그램은 4,096자를 넘는 글을 통째로 받지 않는다: 덩이(▶)나 줄이 끝나는 데서 나눠 차례로 보낸다. 짧은 글은 그대로고, 하나라도 못 갔으면 못 간 것이다."""
        sent, answers = [], []
        say = ol.in_parts(lambda t: (sent.append(t), answers.pop(0) if answers else True)[1])
        def go(text, *more):
            sent.clear()
            answers[:] = more
            return say(text), [len(x) for x in sent], [x[:3] for x in sent]
        most = ol.TG_MOST
        self.assertLess(most, 4096)
        self.assertEqual([go("가" * most, x) for x in (True, False)], [(True, [most], ["가가가"]), (False, [most], ["가가가"])])
        self.assertEqual(go("가" * (most + 1)), (True, [most, 1], ["가가가", "가"]))                         # 끊을 데가 없다
        rows = lambda name, n: "▶ %s" % name + "".join("\n· %03d %s" % (i, "나" * 93) for i in range(n))          # 한 줄에 100자
        text = "☀️ 머리\n" + "\n".join((rows("A", 10), rows("B", 20), rows("C", 15), rows("D", 45)))
        self.assertEqual(go(text), (True, [3013, 1503, 3903, 599], ["☀️ ", "▶ C", "▶ D", "· 0"]))           # ▶ 앞에서, 한 덩이가 너무 길면 줄 끝에서
        self.assertEqual("\n".join(sent), text)                                                            # 빠지거나 겹친 줄이 없다
        for answers_, want in (((True, False), False), ((False, True), False), ((True, True), True)):
            self.assertEqual(go(text, *answers_)[:2], (want, [3013, 1503, 3903, 599]))                      # 하나가 못 가도 나머지는 보낸다
        with mock.patch.object(hx, "telegram_to", lambda token, chats: lambda t: sent.append(t) or True):
            tr, _why = ol.make_trader(PARAMS, self.dir, environ={"OB_PILOT_ENV_FILE": "없음"}, exchange=self.ex)
        sent.clear()
        self.assertTrue(tr.notify(text))
        self.assertEqual(len(sent), 4)

    def test_summary_and_reset_halt(self):
        self.assertEqual(ol.summary(self.dir), "")
        tr = self.trader()
        self.buy(tr)
        self.ex.px["KRW-AAA"] = 99.0
        tr.step(1005.0, quotes(bb=99.0, ba=99.1), None)
        tr.s["halted"] = True
        tr.save()
        out = ol.summary(self.dir)
        self.assertIn("산 것 1 · 판 것 1", out)
        self.assertIn("손절 1", out)
        self.assertIn("멈춤 예", out)
        ol.reset_halt(self.dir)
        self.assertFalse(ol.load_state(self.dir)["halted"])


if __name__ == "__main__":
    unittest.main()
