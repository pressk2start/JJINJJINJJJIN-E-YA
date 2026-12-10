# -*- coding: utf-8 -*-
"""급등 뒤의 길(rise_path_1y.py, 고문 판정 12/10 ② 순서 바) 검사 — 손으로 만든 1분봉에서 길을 재는 법이 맞는지."""
import math
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12"))
import rise_path_1y as RP  # noqa: E402


def flat(n=1200, p=100.0):
    c = np.full(n, p)
    return c, c.copy(), c.copy(), c.copy()


class Paths(unittest.TestCase):
    def test_a_hand_made_path(self):
        C, H, L, O = flat()
        t = 100
        C[t - 15:t] = [99, 98, 97, 96, 95, 95, 96, 97, 98, 99, 99, 99, 99, 99, 99]   # 15분 저점 95, 가장 늦은 것은 t − 10
        C[t] = 100.0                                                                # 닿은 분
        O[t + 1] = 100.0                                                            # 사는 값
        H[t + 3], L[t + 8] = 101.5, 98.5                                            # 3분 뒤 +1% 넘고, 8분 뒤 −1% 아래
        H[t + 40] = 104.0                                                           # 고점: 40분 뒤
        L[t + 70] = 97.0                                                            # 고점 뒤 30분에 97
        C[t + 5], C[t + 15], C[t + 60], C[t + 360] = 100.5, 101.0, 99.0, 98.0
        C[t + 2] = 97.9                                                             # 15분 저점(95)의 +3% = 97.85 를 넘는 종가는 이미 앞에 있다
        r = RP.paths(C, H, L, O, np.array([t]))
        self.assertTrue(r["ok"][0])
        self.assertAlmostEqual(r["end_5"][0], 0.005)
        self.assertAlmostEqual(r["end_15"][0], 0.01)
        self.assertAlmostEqual(r["end_60"][0], -0.01)
        self.assertAlmostEqual(r["end_360"][0], -0.02)
        self.assertEqual(r["ft_1_5"][0], 1.0)                                       # 뒤 5분: +1% 먼저
        self.assertEqual(r["ft_1_60"][0], 1.0)
        self.assertEqual(r["ft_2_5"][0], 0.0)                                       # ±2% 는 5분 안에 안 닿았다
        self.assertEqual(r["ft_2_60"][0], 1.0)                                      # 40분 뒤 +4% — 먼저 +2%
        self.assertEqual(r["ft_3_360"][0], 1.0)
        self.assertEqual(r["t_high"][0], 40.0)
        self.assertAlmostEqual(r["high"][0], 0.04)
        self.assertAlmostEqual(r["low_up"][0], 104.0 / 95.0 - 1)
        self.assertAlmostEqual(r["gb"][0], (104.0 - 97.0) / (104.0 - 95.0))          # 고점 뒤 60분에 97 까지
        # 15분 저점(분 t − 10, 종가 95)에서: +1%(95.95)는 다음 분의 96, +2%(96.9)는 97, +3%(97.85)는 98, +5%(99.75)는 닿은 분의 100
        self.assertEqual(r["reach_1"][0], 1.0)
        self.assertEqual(r["reach_2"][0], 2.0)
        self.assertEqual(r["reach_3"][0], 3.0)
        self.assertEqual(r["reach_5"][0], 10.0)
        self.assertAlmostEqual(r["cost"][0], 0.001 + 1.0 / 100.0)                   # 100원대의 호가 한 칸은 1원(long_window_1y.tick_of)

    def test_same_minute_counts_as_down_and_out_of_data_is_dropped(self):
        C, H, L, O = flat()
        t = 200
        C[t - 15:t] = 99.0
        H[t + 4], L[t + 4] = 101.5, 98.0                                            # 같은 분에 +1% 와 −1%
        r = RP.paths(C, H, L, O, np.array([t, 5, len(C) - 100]))
        self.assertEqual(r["ft_1_15"][0], -1.0)                                     # 불리한 쪽으로
        self.assertEqual(r["tie_1_15"][0], 1.0)
        self.assertEqual(r["ft_3_360"][0], 0.0)                                     # ±3% 는 끝까지 안 닿았다
        self.assertEqual(r["ok"].tolist(), [True, False, False])                     # 앞 15분이 없는 것, 뒤가 자료 밖인 것
        self.assertTrue(np.isnan(r["reach_5"][0]))                                  # 15분 저점에서 +5% 에는 닿지 못했다
        self.assertFalse(RP.paths(C, H, L, O, np.array([], dtype=np.int64))["ok"].any())

    def test_an_event_whose_later_high_never_clears_the_low_is_kept(self):
        """뒤 360분의 고점이 15분 저점보다 높지 않아도 사건은 남긴다 — 반납률만 비운다(제3세션 지적, 2026-12-10)."""
        C, H, L, O = flat()
        t = 300                                                                    # 값이 꼼짝하지 않았다: 고점 = 15분 저점
        r = RP.paths(C, H, L, O, np.array([t]))
        self.assertTrue(r["ok"][0])
        self.assertTrue(np.isnan(r["gb"][0]))
        self.assertAlmostEqual(r["end_360"][0], 0.0)
        C2, H2, L2, O2 = flat()
        C2[t - 15:t] = 100.0
        O2[t + 1] = 100.0
        H2[t + 1:t + 500], L2[t + 1:t + 500], C2[t + 1:t + 500] = 97.0, 96.0, 96.5  # 닿자마자 꺼져서 저점(100) 위로 돌아오지 못했다
        r2 = RP.paths(C2, H2, L2, O2, np.array([t]))
        self.assertTrue(r2["ok"][0] and np.isnan(r2["gb"][0]))
        self.assertAlmostEqual(r2["end_60"][0], -0.035)
        self.assertEqual(r2["ft_3_60"][0], -1.0)


class Numbers(unittest.TestCase):
    def test_four_numbers_and_the_symmetric_estimate(self):
        first = np.array([1, 1, 1, -1, -1, 0, 0, 0, 0, 0], dtype=float)
        end = np.array([9, 9, 9, 9, 9, 0.004, 0.004, -0.002, -0.002, 0.006])
        up, dn, no, e, est = RP.four(first, end, 0.02)
        self.assertEqual((up, dn, no), (0.3, 0.2, 0.5))
        self.assertAlmostEqual(e, 0.002)                                            # 안 닿은 다섯의 끝 평균
        self.assertAlmostEqual(est, 0.02 * (0.3 - 0.2) + 0.5 * 0.002)

    def test_week_blocks(self):
        days = np.repeat(np.arange(700, 770), 3)
        v = np.where((days // 7) % 2 == 0, 0.01, -0.01)
        mean, ci, n = RP.cluster_ci(v, days)
        r = v - v.mean()
        sums = np.array([r[days // 7 == k].sum() for k in np.unique(days // 7)])
        self.assertEqual(n, 210)
        self.assertAlmostEqual(ci, 1.96 * math.sqrt(len(sums) / (len(sums) - 1.0) * (sums ** 2).sum()) / 210)
        self.assertGreater(ci, 3 * 1.96 * v.std() / math.sqrt(210))                 # 같은 주끼리 닮았으면 따로 센 것보다 훨씬 넓다
        self.assertTrue(math.isnan(RP.cluster_ci(v[:10], days[:10])[0]))            # 20개가 안 되면 내지 않는다
        m, c, _ = RP.cluster_ci(np.array([0.01] * 30), np.array([700] * 30))        # 묶음이 5개가 안 되면 평균만
        self.assertTrue(math.isnan(c) and abs(m - 0.01) < 1e-12)


if __name__ == "__main__":
    unittest.main()
