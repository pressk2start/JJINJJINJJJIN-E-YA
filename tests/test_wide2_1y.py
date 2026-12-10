# -*- coding: utf-8 -*-
"""종목 범위 넓히기 2(wide2_1y.py, 고문 판정 12/10 ④ C-2) 검사 — 시장 상태와 첫 활성화 앞의 길."""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12"))
import wide2_1y as W2  # noqa: E402


class State(unittest.TestCase):
    def test_seven_day_returns_use_only_the_past(self):
        n = 400
        C = np.full((4, n), 100.0)
        C[0, 200:] = 110.0                                                         # BTC(0번): 200시부터 +10%
        C[1, 200:] = 90.0
        C[2, 200:] = 105.0
        C[3, 200:] = 500.0                                                         # 쓸 수 없는 종목 — 중앙값에 넣지 않는다
        t = np.array([100, 200, 201, 300, 370])
        elig = np.ones((4, len(t)), dtype=bool)
        elig[3] = False
        btc7, med7 = W2.market_state(C, 0, elig, t)
        self.assertTrue(np.isnan(btc7[0]))                                         # 앞 7일(168시간)이 없다
        self.assertAlmostEqual(btc7[1], 0.0)                                       # 판단 시각 200 은 199시의 종가까지만 본다
        self.assertAlmostEqual(btc7[2], 0.10)
        self.assertAlmostEqual(med7[2], 0.05)                                      # +10%, −10%, +5% 의 중앙값
        self.assertAlmostEqual(btc7[4], 0.0)                                       # 202시 뒤로는 7일 전도 이미 오른 뒤


class Ramp(unittest.TestCase):
    def test_time_from_two_fold_to_five_fold(self):
        m24 = np.ones((2, 60))
        P = np.full((2, 60), 100.0)
        fa = np.zeros((2, 60), dtype=bool)
        m24[0, 40:44], m24[0, 44] = 2.5, 6.0                                       # 0번: 40번 칸에서 2배를 넘고 44번 칸에서 첫 활성화
        P[0, 40], P[0, 44], P[0, 26] = 102.0, 108.0, 96.0
        fa[0, 44] = True
        m24[1, 50] = 7.0                                                           # 1번: 한 번에 뛰었다
        P[1, 50], P[1, 32] = 120.0, 100.0
        fa[1, 50] = True
        ii, jj, steps, chg, chg_all = W2.ramp(m24, P, fa)
        self.assertEqual((ii.tolist(), jj.tolist()), ([0, 1], [44, 50]))
        self.assertEqual(steps.tolist(), [4.0, 0.0])                               # 4칸 = 16시간 / 한 번에
        self.assertAlmostEqual(chg[0], 108.0 / 102.0 - 1)
        self.assertAlmostEqual(chg_all[0], 108.0 / 96.0 - 1)                       # 앞 72시간(18칸) 전체
        self.assertAlmostEqual(chg_all[1], 0.20)
        m24[0, 20] = 3.0                                                           # 72시간보다 더 앞의 2배는 보지 않는다
        self.assertEqual(W2.ramp(m24, P, fa)[2].tolist(), [4.0, 0.0])


if __name__ == "__main__":
    unittest.main()
