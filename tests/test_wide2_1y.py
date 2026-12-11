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


class HourBox(unittest.TestCase):
    def test_box_and_volume_against_direct_count(self):
        rng = np.random.default_rng(5)
        N, w = 1500, 72
        C = 100 * np.exp(np.cumsum(rng.normal(0, 0.003, (2, N)), axis=1))
        H, L = C * (1 + rng.uniform(0, 0.01, (2, N))), C * (1 - rng.uniform(0, 0.01, (2, N)))
        V = rng.uniform(1, 5, (2, N))
        C[1, :900], H[1, :900], L[1, :900], V[1, :900] = np.nan, np.nan, np.nan, 0.0     # 1번은 900시에 상장 — 앞 30일의 창이 다 차지 않는다
        cum = lambda a: np.concatenate((np.zeros((2, 1)), np.cumsum(np.nan_to_num(a), axis=1)), axis=1)
        t = np.arange(1000, 1400, 4)
        box, vol = W2.hour_box(H, L, C, cum(C), cum(V), t, w)
        rng_at = lambda te: (H[0, te - w:te].max() - L[0, te - w:te].min()) / C[0, te - w:te].mean()
        for j in (0, 37, len(t) - 1):
            prev = [rng_at(t[j] - 4 * i) for i in range(1, 181)]                   # 앞 30일 = 4시간 칸 180개(그 칸 제외)
            self.assertEqual(bool(box[0, j]), rng_at(t[j]) <= np.percentile(prev, 30))
            vals = [V[0, t[j] - 4 * i - w:t[j] - 4 * i].sum() for i in range(1, 181)]
            self.assertAlmostEqual(vol[0, j], V[0, t[j] - w:t[j]].sum() / np.median(vals))
        self.assertTrue(0 < box[0].sum() < len(t))
        self.assertFalse(box[1].any())
        self.assertTrue(np.isnan(vol[1]).all())


if __name__ == "__main__":
    unittest.main()
