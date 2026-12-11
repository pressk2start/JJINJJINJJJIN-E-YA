# -*- coding: utf-8 -*-
"""1시간봉 박스 + 평소 대비 거래대금(box_money_hour_1y.py, 고문 판정 12/11 ① C 나) 검사 — 박스는 wide2_1y 와 같고, 평소는 지금 창과 겹치지 않는다."""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12"))
import box_money_hour_1y as BH  # noqa: E402
import wide2_1y as W2  # noqa: E402


class HourBoxQ3(unittest.TestCase):
    def test_box_matches_wide2_and_usual_does_not_overlap(self):
        rng = np.random.default_rng(7)
        N, w = 1700, 72
        C = 100 * np.exp(np.cumsum(rng.normal(0, 0.003, (1, N)), axis=1))
        H, L = C * (1 + rng.uniform(0, 0.01, (1, N))), C * (1 - rng.uniform(0, 0.01, (1, N)))
        V = rng.uniform(1, 5, (1, N))
        cum = lambda a: np.concatenate((np.zeros((1, 1)), np.cumsum(a, axis=1)), axis=1)
        t = np.arange(1200, 1600, 4)
        box, q3, val = BH.hour_box_q3(H, L, C, cum(C), cum(V), t, w)
        box2, _vol2 = W2.hour_box(H, L, C, cum(C), cum(V), t, w)
        self.assertTrue((box == box2).all())                                       # 박스는 #637 과 같다
        for j in (0, 41, len(t) - 1):
            tj = t[j]
            self.assertAlmostEqual(val[0, j], V[0, tj - w:tj].sum())
            ends = list(range(tj - 720, tj - w + 1, 4))                            # 창이 시작되기 전 30일(tj − w − 720 … tj − w) 안에 다 드는 창들
            self.assertEqual(len(ends), (720 - w) // 4 + 1)
            usual = np.median([V[0, e - w:e].sum() for e in ends])
            self.assertAlmostEqual(q3[0, j], V[0, tj - w:tj].sum() / usual)
            self.assertLessEqual(max(ends), tj - w)                                # 지금 창과 겹치지 않는다
            self.assertGreaterEqual(min(ends) - w, tj - w - 720)


if __name__ == "__main__":
    unittest.main()
