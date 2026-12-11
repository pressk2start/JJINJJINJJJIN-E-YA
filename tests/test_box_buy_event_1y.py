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
