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


def beats(a=BASE_A - 120000, b=END + 62 * 60000):
    """녹화기의 하트비트(60초마다) — 자료가 살아 있다는 표시."""
    return [{"_meta": "heartbeat", "recv_ts": t} for t in range(a, b + 1, 60000)]


def feat(lines, market=M, t0s=None, upto=None, beat=True, **kw):
    """하트비트를 붙여 지표를 낸다. upto 를 주면 그 시각 뒤의 줄은(하트비트도) 넣지 않는다."""
    L = list(lines) + (beats() if beat else [])
    if upto is not None:
        L = [x for x in L if x["recv_ts"] <= upto]
    return ob_features.features(L, market, [T0] if t0s is None else t0s, **kw)


def row(rows, j):
    return next(r for r in rows if r["j"] == j)


class ObFeatures(unittest.TestCase):
    def test_steady_book(self):
        r = row(feat(steady(), M, [T0]), 0)
        self.assertEqual(r["ok"], 1)
        self.assertEqual(len(ob_features.NAMES), 108)
        self.assertAlmostEqual(r["spr_now"], 1 / 1000.5 * 1e4, places=6)      # 스프레드 1원, 중간가 1000.5
        self.assertAlmostEqual(r["spr_ticks"], 1.0)                           # 한 칸
        self.assertAlmostEqual(r["spr_1m_rel"], 1.0)                          # 기준선과 같다
        self.assertEqual(r["spr_normal"], 1.0)
        self.assertAlmostEqual(r["obi1_now"], (1000 - 1001) / (1000 + 1001), places=9)   # 수량이 같으면 원화로는 매도 쪽이 조금 많다
        self.assertAlmostEqual(r["obi1_chg"], 0.0)
        self.assertAlmostEqual(r["bid_band1_left"], 1.0)
        self.assertAlmostEqual(r["bid15_left"], 1.0)
        self.assertAlmostEqual(r["total_bid_rel"], 1.0)
        self.assertAlmostEqual(r["obi_far"], (150 - 300) / (150 + 300))       # 16 ~ 30단: total − 15단 합 (수량)
        self.assertAlmostEqual(r["ofi_10s"], 0.0)
        self.assertAlmostEqual(r["upd_1m"], 1.0)                              # 1초에 한 줄
        self.assertAlmostEqual(r["upd_1m_rel"], 1.0)                          # 갱신 빈도가 기준선과 같다
        self.assertAlmostEqual(r["gap_bid"], 0.0)                             # 빈 호가 칸 없음
        self.assertEqual(r["combo_spread_depth"], 1.0)
        self.assertEqual((r["bid1"], r["ask1"], r["tick"]), (1000.0, 1001.0, 1.0))
        self.assertTrue(math.isnan(r["entry_px"]))                            # 매도 15단을 다 합쳐도 100만 원이 안 된다 → 진입 불가

    def test_time_weighted_window_and_baseline_ratio(self):
        L = steady()
        L = [x for x in L if x["recv_ts"] <= END - 4000] + [ob(END - 4000 + 1, ask=1003.0)]      # 마지막 4초(−1ms)는 스프레드 3원
        r = row(feat(L, M, [T0]), 0)
        s1, s3 = 1 / 1000.5 * 1e4, 3 / 1001.5 * 1e4
        self.assertAlmostEqual(r["spr_now"], (s1 * 6.001 + s3 * 3.999) / 10, places=6)
        self.assertAlmostEqual(r["spr_1m_rel"], (s1 * 56.001 + s3 * 3.999) / 60 / s1, places=6)
        self.assertAlmostEqual(r["spr_max_rel"], s3 / s1, places=6)
        self.assertAlmostEqual(r["spr_since_max"], 3.999, places=3)
        self.assertEqual(r["spr_normal"], 1.0)                                # 1분 평균은 기준선의 1.5배 안

    def test_ofi_one_step(self):
        L = [x for x in steady() if x["recv_ts"] <= END - 5000]
        L.append(ob(END - 3000, bid=1001.0, ask=1002.0, bsz=4.0, asz=10.0))    # 매수·매도 1호가가 한 칸씩 오름
        r = row(feat(L, M, [T0]), 0)
        # 1단: 매수 가격 오름 → +새 잔량(1001×4), 매도 가격 오름 → +옛 잔량(1001×10)
        base = (1000 * 10 + 1001 * 10) / 2
        self.assertAlmostEqual(r["ofi_10s"], (1001 * 4 + 1001 * 10) / base, places=6)
        self.assertAlmostEqual(r["ofi_1m"], r["ofi_10s"], places=9)
        self.assertEqual((r["bid1_updown"], r["ask1_downup"]), (1.0, -1.0))
        self.assertEqual((r["bid1_moves_1m"], r["ask1_moves_1m"]), (1.0, 1.0))

    def test_market_order_walk_and_big_level(self):
        sa = [100.0] + [1000.0] * 14                                           # 매도 1단 10만 원어치, 그 뒤는 넉넉
        sb = [10.0] * 5 + [500.0] + [10.0] * 9                                 # 매수 6단에 큰 물량
        r = row(feat(steady(sizes_a=sa, sizes_b=sb), M, [T0]), 0)
        qty = 100 + (1e6 - 100 * 1001) / 1002
        self.assertAlmostEqual(r["impact_buy"], (1e6 / qty - 1000.5) / 1000.5 * 1e4, places=6)
        self.assertAlmostEqual(r["entry_px"], 1e6 / qty, places=6)             # 진입가 = 시장가 매수 100만 원의 평균 체결가 (1단으로 모자라 2단까지)
        self.assertAlmostEqual(r["wall_bid_share"], 995 * 500 / sum((1000 - i) * s for i, s in enumerate(sb)), places=9)
        self.assertAlmostEqual(r["wall_bid_dist"], (1000.5 - 995) / 1000.5 * 1e4, places=6)
        self.assertTrue(math.isnan(r["impact_sell"]))                          # 매수 15단으로는 100만 원을 다 못 받는다

    def test_entry_one_second_later_uses_the_book_as_of_then(self):
        """참고 값(판정 12/06 ② 4): 판단 시각 1초 뒤까지 받은 마지막 호가에서 산 값. 그 사이 새 호가가 없으면 판단 시각의 값과 같다."""
        r = row(feat(steady(asz=1000.0), M, [T0]), 0)
        self.assertEqual((r["entry_px"], r["entry_px_1s"]), (1001.0, 1001.0))
        moved = [x for x in steady(asz=1000.0) if x["recv_ts"] <= END] + [ob(t, bid=1010.0, ask=1011.0, asz=1000.0) for t in range(END + 500, END + 240000, 1000)]
        r = row(feat(moved, M, [T0]), 0)
        self.assertEqual((r["entry_px"], r["entry_px_1s"]), (1001.0, 1011.0))  # 0.5초 뒤에 호가가 1% 올랐다

    def test_trades_sweeps_cancels(self):
        L = steady(bsz=10.0)
        t = END - 30000
        L = [x for x in L if not (t <= x["recv_ts"] <= END)]
        L += [tr(t, 1000.0, 2.0, -1, 1), tr(t, 999.0, 1.0, -1, 2),              # 한 주문이 두 가격을 먹음 = 쓸어담기 1번
              ob(t + 500, sizes_b=[5.0] + [10.0] * 14, lag=400)]               # 매수 1단 10 → 5: 체결 2, 나머지 3 은 취소
        r = row(feat(L, M, [T0]), 0)
        self.assertEqual((r["sweep_sell"], r["sweep_buy"], r["sweep_diff"]), (1.0, 0.0, 1.0))
        bv15, bv5 = sum((1000 - i) * 10.0 for i in range(15)), sum((1000 - i) * 10.0 for i in range(5))
        self.assertAlmostEqual(r["cxl_bid_share"], 3000.0 / (3000.0 + 2999.0), places=9)   # 1000원: 10 → 5 중 체결 2, 취소 3. 999원은 잔량이 그대로라 0
        self.assertAlmostEqual(r["net_bid"], -3000.0 / bv5, places=9)                      # 추가 0 − 취소 3000
        self.assertAlmostEqual(r["net_ask"], 0.0)
        self.assertAlmostEqual(r["swept"], (2 * 1000 + 1 * 999) / bv15, places=9)
        self.assertAlmostEqual(r["eff_spread"], (2 * 0.5 + 2 * 1.5) / 2 / 1000.5 * 1e4, places=6)      # 체결 2건, 체결 직전 중간가 1000.5
        full = sum((1000 - i) * 10.0 for i in range(10))                        # 띠 1% = 1000 ~ 991 원의 10단
        self.assertAlmostEqual(r["sell_vs_depth"], 2999.0 / ((full * 30.5 + (full - 5000.0) * 29.5) / 60), places=9)
        self.assertAlmostEqual(r["micro1_vs_last"], r["micro1_now"] * 0 + ((1001 * 5 + 1000 * 10) / 15 - 999.0) / 1000.5 * 1e4, places=6)   # 마지막 체결가 999

    def test_bid_wall_dip_and_recovery(self):
        L = [x for x in steady() if not (END - 600000 <= x["recv_ts"] < END - 500000)]
        L += [ob(t, bsz=2.0) for t in range(END - 600000, END - 500000, 1000)]            # 급락 구간에서 100초 동안 매수 잔량이 5분의 1
        r = row(feat(L, M, [T0]), 0)
        self.assertAlmostEqual(r["bid15_min"], 0.2, places=9)
        self.assertAlmostEqual(r["bid5_min"], 0.2, places=9)
        self.assertAlmostEqual(r["bid15_left"], 1.0, places=9)
        self.assertAlmostEqual(r["bid15_back"], 1.0, places=9)                            # 다 회복
        self.assertEqual(r["bid15_recovered"], 1.0)
        self.assertAlmostEqual(r["bid15_since_min"], 600.0, places=6)
        still = [x for x in steady() if x["recv_ts"] < END - 600000] + [ob(t, bsz=2.0) for t in range(END - 600000, END + 1, 1000)]
        r = row(feat(still, M, [T0]), 0)                                  # 회복하지 못한 경우
        self.assertEqual((r["bid15_recovered"], round(r["bid15_back"], 9), round(r["bid15_left"], 9)), (0.0, 0.0, 0.2))
        self.assertAlmostEqual(r["obi15_chg"], 0.0, places=9)                             # 6분 전부터 같은 상태 → 변화 없음

    def test_deep_levels_and_walls(self):
        t = END - 30000
        base = [x for x in steady() if x["recv_ts"] < t]
        # (1) 6 ~ 15단 매수 잔량이 체결 없이 절반으로 — 뒤쪽 호가가 빠졌다
        L = base + [ob(x, sizes_b=[10.0] * 5 + [5.0] * 10) for x in range(t, END + 1, 1000)]
        r = row(feat(L, M, [T0]), 0)
        deep = sum((1000 - i) * 10.0 for i in range(5, 15))
        self.assertAlmostEqual(r["deep_bid_chg"], -0.25, places=3)             # 1분 평균은 75%, 그 앞 5분은 100%
        self.assertAlmostEqual(r["net_deep_bid"], -0.5, places=9)              # 추가 0 − 취소(절반)
        self.assertAlmostEqual(r["net_bid"], 0.0)                              # 1 ~ 5단은 그대로
        self.assertAlmostEqual(r["deep_ask_chg"], 0.0)
        self.assertAlmostEqual(r["obi_deep_now"], (deep / 2 - sum((1001 + i) * 10.0 for i in range(5, 15))) / (deep / 2 + sum((1001 + i) * 10.0 for i in range(5, 15))), places=9)
        self.assertAlmostEqual(r["far_bid_chg"], (150 * 0.5 + 100 * 0.5) / 150 - 1, places=3)   # total − 15단 합도 같이 줄었다(수량)
        # (2) 매수 8단의 벽(500개)이 체결 없이 50개로 — 가짜 벽이 빠진 것
        wall = [10.0] * 7 + [500.0] + [10.0] * 7
        Lw = [ob(x["recv_ts"], sizes_b=wall) for x in base] + [ob(x, sizes_b=[10.0] * 7 + [50.0] + [10.0] * 7) for x in range(t, END + 1, 1000)]
        r = row(feat(Lw, M, [T0]), 0)
        bv15 = sum((1000 - i) * q for i, q in enumerate(wall))
        self.assertEqual(r["wall_bid_pulled"], 1.0)                            # 줄어든 것이 모두 취소
        self.assertAlmostEqual(r["wall_bid_cxl_rel"], 450 * 993.0 / bv15, places=9)
        self.assertEqual(r["wall_bid_hit_rel"], 0.0)
        self.assertAlmostEqual(r["wall_bid_age"], (END - (BASE_A - 60000)) / 1000.0, places=6)   # 벽은 같은 가격에 계속 있었다(줄어도 아직 가장 큰 단)
        self.assertEqual(r["wall_bid_step_5m"], 0.0)
        self.assertEqual(r["wall_ask_age"], 0.0)                               # 매도 쪽에는 벽이 없다
        # (3) 같은 벽이 체결로 깎인 경우 — 진짜로 받아낸 것
        Lh = [ob(x["recv_ts"], sizes_b=wall) for x in base] + [tr(t - 300, 993.0, 450.0, -1, 1), ob(t, sizes_b=[10.0] * 7 + [50.0] + [10.0] * 7, lag=100)]
        Lh += [ob(x, sizes_b=[10.0] * 7 + [50.0] + [10.0] * 7) for x in range(t + 1000, END + 1, 1000)]
        r = row(feat(Lh, M, [T0]), 0)
        self.assertEqual(r["wall_bid_pulled"], 0.0)
        self.assertAlmostEqual(r["wall_bid_hit_rel"], 450 * 993.0 / bv15, places=9)       # 벽에서 체결된 금액
        self.assertEqual(r["wall_ask_hit_rel"], 0.0)
        # (4) 벽이 한 칸 아래로 옮겨 감
        moved = [10.0] * 8 + [500.0] + [10.0] * 6
        Lm = [ob(x["recv_ts"], sizes_b=wall) for x in base] + [ob(x, sizes_b=moved) for x in range(t, END + 1, 1000)]
        r = row(feat(Lm, M, [T0]), 0)
        self.assertEqual(r["wall_bid_step_5m"], -1.0)
        self.assertAlmostEqual(r["wall_bid_age"], 30.0, places=6)              # 새 가격의 벽은 30초 됐다

    def test_rows_after_the_data_ends_are_dropped(self):
        # 녹화가 END+90초에서 멈췄다(뒤에 줄도 메타도 없다). 마지막 하트비트는 END+60초.
        stop = END + 90000
        rows = feat(steady(until_j=3), upto=stop)
        self.assertEqual([row(rows, j)["ok"] for j in (0, 1, 2, 3, 4, 10)], [1, 1, 1, 1, 0, 0])      # 하트비트가 150초 넘게 없으면 뺀다
        self.assertEqual((row(rows, 4)["why"], row(rows, 60)["why"]), ("자료 끝", "자료 끝"))
        self.assertTrue(math.isnan(row(rows, 4)["spr_now"]))                                   # 마지막 상태값이 이어지지 않는다
        self.assertEqual(sum(r["ok"] for r in ob_features.features(steady(), M, [T0])), 0)     # 메타 줄이 아예 없으면 살아 있는지 알 수 없다
        # 호가는 조용해도 하트비트가 이어지면 살아 있는 것이다
        rows = feat([x for x in steady(until_j=3) if x["recv_ts"] <= stop])
        self.assertEqual(row(rows, 10)["ok"], 1)

    def test_gap_marks_rows_but_keeps_them(self):
        L = steady(until_j=4)
        gap = [{"_meta": "disconnect", "recv_ts": END + 90000}, {"_meta": "connect", "recv_ts": END + 100000, "gap_since_last_disconnect_ms": 10000}]
        rows = feat(L + gap, M, [T0])
        self.assertEqual(len(rows), 61)
        self.assertEqual([row(rows, j)["ok"] for j in (0, 1, 2, 3)], [1, 1, 0, 0])
        self.assertEqual(row(rows, 2)["why"], "끊김")
        self.assertTrue(math.isnan(row(rows, 2)["spr_now"]))
        base_gap = [{"_meta": "recv_timeout", "recv_ts": BASE_A + 5000}, {"_meta": "connect", "recv_ts": BASE_A + 9000, "gap_since_last_disconnect_ms": None}]
        rows = feat(L + base_gap, M, [T0])
        self.assertEqual(sum(r["ok"] for r in rows), 0)
        self.assertEqual(row(rows, 0)["why"], "끊김(기준선)")

    def test_filters(self):
        L = steady()
        junk = [ob(END - 2000, bid=5000.0, ask=5005.0, code="KRW-OTHER"),       # 다른 종목
                ob(END - 1500, bid=1001.0, ask=1001.0),                          # 맞붙은 호가
                ob(END - 1200, ask=1009.0, lag=2500)]                            # 2초 넘게 늦은 줄
        a, b = row(feat(L, M, [T0]), 0), row(feat(L + junk, M, [T0]), 0)
        for k in ob_features.NAMES:
            self.assertTrue(a[k] == b[k] or (math.isnan(a[k]) and math.isnan(b[k])), k)
        dup = [tr(END - 20000, 1000.0, 1.0, -1, 7), dict(tr(END - 10000, 1000.0, 1.0, -1, 7), stream_type="SNAPSHOT")]   # 재접속 때 다시 온 같은 체결
        r = row(feat(L + dup, M, [T0]), 0)
        self.assertAlmostEqual(r["swept"], 1000.0 / sum((1000 - i) * 10.0 for i in range(15)), places=9)

    def test_an_empty_or_late_clip_gives_rows_that_say_why(self):
        rows = feat([], M, [T0])                                   # 녹화가 없던 시간의 빈 구간
        self.assertEqual((len(rows), sum(r["ok"] for r in rows), rows[0]["why"]), (61, 0, "자료 없음"))
        late = [x for x in steady() if x["recv_ts"] > BASE_A + 300000]             # 기준선이 시작된 뒤에야 녹화가 시작됨
        rows = feat(late, M, [T0])
        self.assertEqual((sum(r["ok"] for r in rows), rows[0]["why"]), (0, "기준선 앞 자료 없음"))

    def test_band_coverage_flag(self):
        r = row(feat(steady(bid=100.0, ask=101.0), M, [T0]), 0)     # 한 칸이 1% 인 호가: 15단이 띠를 다 덮는다
        self.assertEqual(r["cov_bid_1"], 1.0)
        r = row(feat(steady(bid=5000.0, ask=5005.0, tick=5.0), M, [T0]), 0)   # 15단이 1.5% 까지
        self.assertEqual(r["cov_bid_1"], 1.0)
        r = row(feat(steady(bid=3000.0, ask=3001.0), M, [T0]), 0)   # 15단이 0.5% 뿐
        self.assertEqual(r["cov_bid_1"], 0.0)
        self.assertTrue(math.isnan(r["ask_above_min"]))
        self.assertAlmostEqual(r["ask_above_width"], (3015 - 3000.5) / 3000.5 * 100, places=6)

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
        full = feat(L, M, [T0])
        for j in (0, 2, 5):
            d = END + j * 60000
            cut = feat(L, upto=d)
            a, b = row(full, j), row(cut, j)
            self.assertEqual(a["ok"], 1)
            for k in ob_features.NAMES + ob_features.AUX:
                same = (math.isnan(a[k]) and math.isnan(b[k])) or abs(a[k] - b[k]) <= 1e-9 * max(1.0, abs(a[k]))
                self.assertTrue(same, "%s at j=%d: %r != %r" % (k, j, a[k], b[k]))
        filled = [k for k in ob_features.NAMES if math.isfinite(row(full, 5)[k])]
        self.assertGreaterEqual(len(filled), 82, sorted(set(ob_features.NAMES) - set(filled)))   # 지표 대부분이 값을 낸다(이 호가는 얇아 100만 원 충격 셋은 빈다)


if __name__ == "__main__":
    unittest.main()
