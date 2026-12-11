# -*- coding: utf-8 -*-
"""박스 + 평소 거래대금 대비 매수금액(box_money_1y.py, 고문 판정 12/11 ① C 가) 검사 — 평소가 지금 창과 겹치지 않는지, 문턱 나눔."""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12"))
import box_money_1y as BM  # noqa: E402


class Usual(unittest.TestCase):
    def test_median_of_windows_that_end_before_the_current_window(self):
        rng = np.random.default_rng(2)
        days, n = 50, 288                                                          # 창 3일
        tot = rng.uniform(1, 100, days * 96 + 1)
        u = BM.usual_total(tot, n)
        for d in (33, 40, 49):
            want = np.median(tot[(d - 3 - 30) * 96:(d - 3) * 96])                  # 끝이 날 d − 33 … d − 4 인 창
            for q in (d * 96, d * 96 + 50, d * 96 + 95):
                self.assertAlmostEqual(u[q], want)
                self.assertLessEqual((d - 3) * 96 - 1 - 1, q - n - 1)              # 쓴 창의 마지막 칸 < 지금 창의 첫 칸
        self.assertTrue(np.isnan(u[32 * 96]))                                      # 앞 33일이 없으면 내지 않는다
        tot[(40 - 3 - 10) * 96] = np.nan                                           # 쓰는 칸 하나가 비면 그날은 내지 않는다
        self.assertTrue(np.isnan(BM.usual_total(tot, n)[40 * 96]))


class Bands(unittest.TestCase):
    def test_thresholds(self):
        x = np.array([0.1, 0.5, 0.99, 1.0, 1.99, 2.0, 7.0, np.nan])
        self.assertEqual(BM.band(x, BM.Q12).tolist(), [0, 1, 1, 2, 2, 3, 3, -1])
        self.assertEqual(BM.band(x, BM.Q3T).tolist(), [0, 0, 0, 1, 1, 2, 3, -1])
        self.assertEqual(BM.band(np.array([5e7, 1e8, 3.1e10]), BM.WON).tolist(), [0, 1, 7])

    def test_q4_and_q5_stay_inside_their_groups(self):
        n = 8
        base = np.ones(n, dtype=bool)
        q1 = np.array([0.2, 1.5, 1.5, 0.2, 3.0, 1.0, 0.7, np.nan])
        q3 = np.array([0.5, 2.5, 4.5, 2.0, 1.0, 3.0, 2.1, 2.2])
        nt = np.array([0, 0, 2, 2, 0, 1, 0, 2])
        m4t = np.array([0, 2, 0, 2, 2, 0, 2, 0])
        ok = np.ones(n, dtype=bool)
        rows = dict(BM.row_masks("calm", base, q1, q1, q3, nt, ok, m4t, ok, np.full(n, 2e8), True))
        self.assertEqual(np.flatnonzero(rows[("Q4", 0)]).tolist(), [1, 6])        # 거래대금 2배 이상 · 순매수 낮음
        self.assertEqual(np.flatnonzero(rows[("Q4", 2)]).tolist(), [2, 3, 7])
        self.assertEqual(np.flatnonzero(rows[("Q5", 0)]).tolist(), [2, 5])        # 매수 주도 1배 이상 · M4 낮음
        self.assertEqual(np.flatnonzero(rows[("Q5", 2)]).tolist(), [1, 4])
        self.assertEqual(int(rows[("won", 1)].sum()), n)
        self.assertNotIn(("Q5", 0), dict(BM.row_masks("box", base, q1, q1, q3, nt, ok, m4t, ok, np.full(n, 2e8), False)))


if __name__ == "__main__":
    unittest.main()
