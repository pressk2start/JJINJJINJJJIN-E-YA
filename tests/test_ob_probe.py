# -*- coding: utf-8 -*-
"""ob_probe(실매매 탐지기) 검사 — 진짜 ob_live 와 가짜 거래소를 함께 돌려: 보낸 순간을 잡는가, 새는 곳을 맞게 나누는가,
지정가 셈이 엄한가, 못 산 주문도 적는가, 주문을 낼 길이 없는가, 시세를 너무 많이 물으면 쉬는가."""
import gzip
import json
import os
import queue
import sys
import tempfile
import time
import unittest
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scalp" / "pilot"))
sys.path.insert(0, str(ROOT / "tests"))
import ob_pilot as ob  # noqa: E402
import ob_probe as pb  # noqa: E402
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
