# -*- coding: utf-8 -*-
"""box_buy_event_1y.py 의 띄움·뒤 결과·7일 묶음 비율·창 흐름 검사 (고문 판정 12/11 ⑧ B-2)."""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12"))
import box_buy_event_1y as bb  # noqa: E402


class SpaceEvents(unittest.TestCase):
    def test_keeps_first_and_skips_72h(self):
        m = np.zeros(60, dtype=bool)
        m[[2, 10, 20, 21, 39, 40]] = True
        self.assertEqual(list(np.flatnonzero(bb.space_events(m, gap=18))), [2, 21, 40])   # 10·20 은 2 의 18칸 안, 39 는 21 의 18칸 안


class Outcome(unittest.TestCase):
    def test_max_up_down_touch_and_first(self):
        n = 6 * 60
        H = np.full(n + 10, 100.0)
        L = np.full(n + 10, 100.0)
        H[30] = 106.0                                       # 31번째 분에 +6%
        L[100] = 94.0                                       # 101번째 분에 −6%
        H[200] = 111.0                                      # 201번째 분에 +11%
        o = bb.outcome(H, L, 100.0, 0, horizons=(1, 6))
        r1, r6 = o[1], o[6]
        self.assertAlmostEqual(r1["up"], 0.06)
        self.assertEqual(r1["dn"], 0.0)
        self.assertAlmostEqual(r1[("u", 0.05)], 31 / 60)
        self.assertTrue(np.isnan(r1[("u", 0.10)]))
        self.assertEqual((r1[("f", 0.05)], r1[("f", 0.10)]), ("up", "none"))
        self.assertAlmostEqual(r6["up"], 0.11)
        self.assertAlmostEqual(r6["dn"], -0.06)
        self.assertAlmostEqual(r6["pre"], -0.06)            # 최고점(201분) 전 최저
        self.assertEqual(r6[("f", 0.10)], "up")
        self.assertTrue(np.isnan(r6[("d", 0.10)]))

    def test_same_minute_gaps_and_short_data(self):
        H = np.full(60, 100.0)
        L = np.full(60, 100.0)
        H[5], L[5] = 106.0, 94.0                             # 같은 분에 ±5% 둘 다
        self.assertEqual(bb.outcome(H, L, 100.0, 0, horizons=(1,))[1][("f", 0.05)], "same")
        H2, L2 = H.copy(), L.copy()
        H2[10:20], L2[10:20] = np.nan, np.nan                # 빈 분 10개(1/6) → 90% 미만이라 값 없음
        self.assertIsNone(bb.outcome(H2, L2, 100.0, 0, horizons=(1,))[1])
        H3, L3 = H.copy(), L.copy()
        H3[10:13], L3[10:13] = np.nan, np.nan                # 빈 분 3개(5%) → 건너뛰고 값을 낸다
        self.assertGreater(bb.outcome(H3, L3, 100.0, 0, horizons=(1,))[1]["up"], 0.05)
        self.assertIsNone(bb.outcome(H, L, 100.0, 1, horizons=(1,))[1])   # 뒤 자료가 모자람


class ExactThreshold(unittest.TestCase):
    """문턱에 정확히 닿은 경우(제3세션 12/12): 100 × 1.1 = 110.00000000000001 이라 110 에 닿은 것을 놓쳤다."""

    def run3(self, P, path_h, path_l, **kw):
        return bb.outcome(np.array(path_h, dtype=float), np.array(path_l, dtype=float), P, 0, horizons=(len(path_h),), minfrac=0.0, per_hour=1, **kw)[len(path_h)]

    def test_exact_touch_counts(self):
        o = self.run3(100.0, [110.0, 100.0, 100.0], [100.0, 100.0, 89.0])
        self.assertEqual(o[("f", 0.10)], "up")                          # 100 → 110 → 89 는 오름 먼저
        self.assertAlmostEqual(o[("u", 0.10)], 1.0)
        self.assertEqual(self.run3(1000.0, [1100.0, 1000.0, 1000.0], [1000.0, 1000.0, 890.0])[("f", 0.10)], "up")
        o = self.run3(100.0, [100.0, 100.0], [90.0, 100.0])
        self.assertAlmostEqual(o[("d", 0.10)], 1.0)                     # 정확히 −10%
        for P in (7.0, 33.0, 100.0, 257.0, 1234.0, 98765.0):            # 여러 값에서 정확한 문턱
            for x in (0.03, 0.05, 0.10, 0.20, 0.30):
                up_exact, dn_exact = round(P * (100 + round(100 * x))) / 100.0, round(P * (100 - round(100 * x))) / 100.0
                o = bb.outcome(np.array([up_exact]), np.array([P]), P, 0, horizons=(1,), minfrac=0.0, per_hour=1, ups=(x,), dns=(x,), firsts=(x,))[1]
                self.assertTrue(np.isfinite(o[("u", x)]), (P, x))
                o = bb.outcome(np.array([P]), np.array([dn_exact]), P, 0, horizons=(1,), minfrac=0.0, per_hour=1, ups=(x,), dns=(x,), firsts=(x,))[1]
                self.assertTrue(np.isfinite(o[("d", x)]), (P, x))

    def test_one_tick_short_is_not_a_touch_and_old_behaviour_is_kept_with_tol_zero(self):
        o = self.run3(100.0, [109.99, 100.0], [100.0, 90.01])
        self.assertTrue(np.isnan(o[("u", 0.10)]) and np.isnan(o[("d", 0.10)]))
        old = self.run3(100.0, [110.0, 100.0, 100.0], [100.0, 100.0, 89.0], tol=0.0)
        self.assertEqual(old[("f", 0.10)], "dn")                        # 고치기 전의 계산(전후를 견줄 때 쓴다)

    def test_custom_sizes(self):
        o = self.run3(100.0, [103.0, 107.0, 100.0], [100.0, 100.0, 93.0], ups=(0.03, 0.07), dns=(0.03, 0.07), firsts=(0.03, 0.07))
        self.assertEqual((o[("u", 0.03)], o[("u", 0.07)], o[("d", 0.07)]), (1.0, 2.0, 3.0))
        self.assertEqual((o[("f", 0.03)], o[("f", 0.07)]), ("up", "up"))


class RatesAndFlow(unittest.TestCase):
    def test_week_rate(self):
        days = np.repeat(np.arange(0, 70, 7), 4)
        hits = np.tile([1, 0, 0, 0], 10)
        p, e = bb.week_rate(days, hits)
        self.assertAlmostEqual(p, 0.25)
        self.assertEqual(e, 0.0)                            # 묶음마다 같으면 0

    def test_window_flow(self):
        t = np.arange(0, 40 * 24, 4) + 24
        nh = t[-1] + 1
        hb, hs, hv = np.full(nh, 2.0), np.full(nh, 1.0), np.ones(nh, dtype=bool)
        hv[100] = False
        B, nr, hi, me = bb.window_flow(hb, hs, hv, t, 24, back=6)
        j = int(np.flatnonzero(t == 96)[0])
        self.assertEqual(B[j], 48.0)
        self.assertAlmostEqual(nr[j], 1 / 3)
        j2 = int(np.flatnonzero(t == 104)[0])
        self.assertTrue(np.isnan(B[j2]))                    # 창 안에 체결 없는 시간 → 값 없음


if __name__ == "__main__":
    unittest.main()
