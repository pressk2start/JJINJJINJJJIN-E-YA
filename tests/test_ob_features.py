# -*- coding: utf-8 -*-
"""호가 지표(scalp/research/reports/orderbook_rebound_2026-12/ob_features.py) 검사 — 손으로 만든 호가·체결 줄로 값을 맞춰 본다."""
import importlib.util
import math
import os
import random
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("ob_features", os.path.join(HERE, "..", "scalp", "research", "reports", "orderbook_rebound_2026-12", "ob_features.py"))
ob_features = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ob_features)

M = "KRW-TEST"
T0 = 30000000                         # 사건 분(분 번호)
END = (T0 + 1) * 60000                # 사건 분의 끝 = j 0 의 판단 시각
BASE_A, BASE_B = END - 1800000, END - 900000


def ob(ts, bid=1000.0, ask=1001.0, bsz=10.0, asz=10.0, sizes_b=None, sizes_a=None, code=M, lag=5, tick=1.0):
    u = [{"bid_price": bid - i * tick, "ask_price": ask + i * tick,
          "bid_size": sizes_b[i] if sizes_b else bsz, "ask_size": sizes_a[i] if sizes_a else asz} for i in range(15)]
    return {"type": "orderbook", "code": code, "timestamp": ts - lag, "total_bid_size": 2 * sum(x["bid_size"] for x in u),
            "total_ask_size": 3 * sum(x["ask_size"] for x in u), "orderbook_units": u, "stream_type": "REALTIME", "level": 0, "recv_ts": ts}


def tr(ts, price, vol, side, sid, lag=5, code=M):
    return {"type": "trade", "code": code, "timestamp": ts - lag, "trade_timestamp": ts - lag, "trade_price": price, "trade_volume": vol,
            "ask_bid": "BID" if side > 0 else "ASK", "sequential_id": sid, "stream_type": "REALTIME", "recv_ts": ts}


def steady(until_j=3, **kw):
    """기준선 1분 전부터 j = until_j 의 판단 시각까지 1초마다 같은 호가."""
    return [ob(t, **kw) for t in range(BASE_A - 60000, END + until_j * 60000 + 1, 1000)]


def row(rows, j):
    return next(r for r in rows if r["j"] == j)


class ObFeatures(unittest.TestCase):
    def test_steady_book(self):
        r = row(ob_features.features(steady(), M, [T0]), 0)
        self.assertEqual(r["ok"], 1)
        self.assertAlmostEqual(r["A1"], 1 / 1000.5 * 1e4, places=6)          # 스프레드 1원, 중간가 1000.5
        self.assertAlmostEqual(r["A3"], 1.0)                                  # 한 칸
        self.assertAlmostEqual(r["A4"], 1.0)                                  # 기준선과 같다
        self.assertAlmostEqual(r["A6"], 1.0)
        self.assertAlmostEqual(r["B1"], (1000 - 1001) / (1000 + 1001), places=9)   # 수량이 같으면 원화로는 매도 쪽이 조금 많다
        self.assertAlmostEqual(r["B7"], 1.0)
        self.assertAlmostEqual(r["B9"], 1.0)
        self.assertAlmostEqual(r["B6"], (150 - 300) / (150 + 300))            # 16 ~ 30단: total − 15단 합 (수량)
        self.assertAlmostEqual(r["C1"], 0.0)
        self.assertAlmostEqual(r["C14"], 1.0)                                 # 갱신 빈도가 기준선과 같다
        self.assertAlmostEqual(r["B23"], 0.0)                                 # 빈 호가 칸 없음
        self.assertEqual(r["E7"], 1.0)

    def test_time_weighted_window_and_baseline_ratio(self):
        L = steady()
        L = [x for x in L if x["recv_ts"] <= END - 4000] + [ob(END - 4000 + 1, ask=1003.0)]      # 마지막 4초(−1ms)는 스프레드 3원
        r = row(ob_features.features(L, M, [T0]), 0)
        s1, s3 = 1 / 1000.5 * 1e4, 3 / 1001.5 * 1e4
        self.assertAlmostEqual(r["A1"], (s1 * 6.001 + s3 * 3.999) / 10, places=6)
        self.assertAlmostEqual(r["A2"], (s1 * 56.001 + s3 * 3.999) / 60, places=6)
        self.assertAlmostEqual(r["A4"], r["A2"] / s1, places=6)
        self.assertAlmostEqual(r["A8"], s3 / s1, places=6)
        self.assertAlmostEqual(r["A7"], 3.999, places=3)

    def test_ofi_one_step(self):
        L = [x for x in steady() if x["recv_ts"] <= END - 5000]
        L.append(ob(END - 3000, bid=1001.0, ask=1002.0, bsz=4.0, asz=10.0))    # 매수·매도 1호가가 한 칸씩 오름
        r = row(ob_features.features(L, M, [T0]), 0)
        # 1단: 매수 가격 오름 → +새 잔량(1001×4), 매도 가격 오름 → +옛 잔량(1001×10)
        base = (1000 * 10 + 1001 * 10) / 2
        self.assertAlmostEqual(r["C1"], (1001 * 4 + 1001 * 10) / base, places=6)
        self.assertEqual(r["C12"], 1.0)
        self.assertEqual(r["C13"], -1.0)

    def test_market_order_walk_and_big_level(self):
        sa = [100.0] + [1000.0] * 14                                           # 매도 1단 10만 원어치, 그 뒤는 넉넉
        sb = [10.0] * 5 + [500.0] + [10.0] * 9                                 # 매수 6단에 큰 물량
        r = row(ob_features.features(steady(sizes_a=sa, sizes_b=sb), M, [T0]), 0)
        qty = 100 + (1e6 - 100 * 1001) / 1002
        self.assertAlmostEqual(r["B16"], (1e6 / qty - 1000.5) / 1000.5 * 1e4, places=6)
        self.assertAlmostEqual(r["B19"], 995 * 500 / sum((1000 - i) * s for i, s in enumerate(sb)), places=9)
        self.assertAlmostEqual(r["B20"], (1000.5 - 995) / 1000.5 * 1e4, places=6)
        self.assertTrue(math.isnan(r["B17"]))                                  # 매수 15단으로는 100만 원을 다 못 받는다

    def test_trades_sweeps_cancels(self):
        L = steady(bsz=10.0)
        t = END - 30000
        L = [x for x in L if not (t <= x["recv_ts"] <= END)]
        L += [tr(t, 1000.0, 2.0, -1, 1), tr(t, 999.0, 1.0, -1, 2),              # 한 주문이 두 가격을 먹음 = 쓸어담기 1번
              ob(t + 500, sizes_b=[5.0] + [10.0] * 14, lag=400)]               # 매수 1단 10 → 5: 체결 2, 나머지 3 은 취소
        r = row(ob_features.features(L, M, [T0]), 0)
        self.assertEqual(r["D4"], 1.0)
        self.assertEqual(r["D5"], 0.0)
        bv15 = sum((1000 - i) * 10.0 for i in range(15))
        self.assertAlmostEqual(r["C20"], (3.0 * 1000 + 0.0) / bv15, places=9)   # 999 원은 잔량이 그대로라 체결분은 취소로 세지 않는다
        self.assertAlmostEqual(r["E1"], (2 * 1000 + 1 * 999) / bv15, places=9)
        self.assertAlmostEqual(r["D8"], (2 * 0.5 + 2 * 1.5) / 2 / 1000.5 * 1e4, places=6)      # 체결 2건, 체결 직전 중간가 1000.5
        full = sum((1000 - i) * 10.0 for i in range(10))                        # 띠 1% = 1000 ~ 991 원의 10단
        self.assertAlmostEqual(r["D2"], 2999.0 / ((full * 30.5 + (full - 5000.0) * 29.5) / 60), places=9)

    def test_gap_marks_rows_but_keeps_them(self):
        L = steady(until_j=4)
        gap = [{"_meta": "disconnect", "recv_ts": END + 90000}, {"_meta": "connect", "recv_ts": END + 100000, "gap_since_last_disconnect_ms": 10000}]
        rows = ob_features.features(L + gap, M, [T0])
        self.assertEqual(len(rows), 61)
        self.assertEqual([row(rows, j)["ok"] for j in (0, 1, 2, 3)], [1, 1, 0, 0])
        self.assertEqual(row(rows, 2)["why"], "끊김")
        self.assertTrue(math.isnan(row(rows, 2)["A1"]))
        base_gap = [{"_meta": "recv_timeout", "recv_ts": BASE_A + 5000}, {"_meta": "connect", "recv_ts": BASE_A + 9000, "gap_since_last_disconnect_ms": None}]
        rows = ob_features.features(L + base_gap, M, [T0])
        self.assertEqual(sum(r["ok"] for r in rows), 0)
        self.assertEqual(row(rows, 0)["why"], "끊김(기준선)")

    def test_filters(self):
        L = steady()
        junk = [ob(END - 2000, bid=5000.0, ask=5005.0, code="KRW-OTHER"),       # 다른 종목
                ob(END - 1500, bid=1001.0, ask=1001.0),                          # 맞붙은 호가
                ob(END - 1200, ask=1009.0, lag=2500)]                            # 2초 넘게 늦은 줄
        a, b = row(ob_features.features(L, M, [T0]), 0), row(ob_features.features(L + junk, M, [T0]), 0)
        for k in ob_features.NAMES:
            self.assertTrue(a[k] == b[k] or (math.isnan(a[k]) and math.isnan(b[k])), k)
        dup = [tr(END - 20000, 1000.0, 1.0, -1, 7), dict(tr(END - 10000, 1000.0, 1.0, -1, 7), stream_type="SNAPSHOT")]   # 재접속 때 다시 온 같은 체결
        r = row(ob_features.features(L + dup, M, [T0]), 0)
        self.assertAlmostEqual(r["E1"], 1000.0 / sum((1000 - i) * 10.0 for i in range(15)), places=9)

    def test_band_coverage_flag(self):
        r = row(ob_features.features(steady(bid=100.0, ask=101.0), M, [T0]), 0)     # 한 칸이 1% 인 호가: 15단이 띠를 다 덮는다
        self.assertEqual(r["cov_bid_1"], 1.0)
        r = row(ob_features.features(steady(bid=5000.0, ask=5005.0, tick=5.0), M, [T0]), 0)   # 15단이 1.5% 까지
        self.assertEqual(r["cov_bid_1"], 1.0)
        r = row(ob_features.features(steady(bid=3000.0, ask=3001.0), M, [T0]), 0)   # 15단이 0.5% 뿐
        self.assertEqual(r["cov_bid_1"], 0.0)
        self.assertTrue(math.isnan(r["E3"]) or r["E3"] != r["E3"])
        self.assertAlmostEqual(r["E4_width"], (3015 - 3000.5) / 3000.5 * 100, places=6)

    def test_nothing_after_the_decision_time_is_used(self):
        rnd = random.Random(7)
        L, sid, bid = [], 0, 1500.0
        for t in range(BASE_A - 60000, END + 6 * 60000, 400):
            if rnd.random() < 0.3:
                bid = max(1200.0, bid + rnd.choice([-2, -1, 0, 1, 2]))
            sp = rnd.choice([1.0, 1.0, 2.0, 3.0])
            L.append(ob(t, bid=bid, ask=bid + sp, sizes_b=[rnd.uniform(1, 50) for _ in range(15)], sizes_a=[rnd.uniform(1, 50) for _ in range(15)], lag=rnd.randint(1, 300)))
            for _ in range(rnd.choice([0, 0, 1, 2])):
                sid += 1
                side = rnd.choice([-1, 1])
                L.append(tr(t + rnd.randint(1, 399), bid if side < 0 else bid + sp, rnd.uniform(0.1, 30), side, sid, lag=rnd.randint(1, 300)))
        L.sort(key=lambda x: x["recv_ts"])
        full = ob_features.features(L, M, [T0])
        for j in (0, 2, 5):
            d = END + j * 60000
            cut = ob_features.features([x for x in L if x["recv_ts"] <= d], M, [T0])
            a, b = row(full, j), row(cut, j)
            self.assertEqual(a["ok"], 1)
            for k in ob_features.NAMES + ob_features.AUX:
                same = (math.isnan(a[k]) and math.isnan(b[k])) or abs(a[k] - b[k]) <= 1e-9 * max(1.0, abs(a[k]))
                self.assertTrue(same, "%s at j=%d: %r != %r" % (k, j, a[k], b[k]))
        filled = [k for k in ob_features.NAMES if math.isfinite(row(full, 5)[k])]
        self.assertGreaterEqual(len(filled), 70, sorted(set(ob_features.NAMES) - set(filled)))   # 지표 대부분이 값을 낸다


if __name__ == "__main__":
    unittest.main()
