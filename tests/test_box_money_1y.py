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
    def test_median_of_windows_inside_the_thirty_days_before_the_window(self):
        rng = np.random.default_rng(2)
        days, n = 50, 288                                                          # 창 3일
        tot = rng.uniform(1, 100, days * 96 + 1)
        u = BM.usual_total(tot, n)
        for d in (30, 40, 49):
            want = np.median(tot[(d - 30) * 96:(d - 3) * 96])                      # 끝이 날 d − 30 … d − 4 인 창 = 창 시작 전 30일 안의 창
            for q in (d * 96, d * 96 + 50, d * 96 + 95):
                self.assertAlmostEqual(u[q], want)
                self.assertLessEqual((d - 3) * 96 - 1, q - n)                       # 쓴 창의 끝 칸 ≤ 지금 창의 첫 칸 — 겹치지 않는다
                self.assertGreaterEqual((d - 30) * 96 - n, q - n - 30 * 96 - 96)    # 쓴 창의 시작이 지금 창 시작 전 30일(날 단위) 안
        self.assertTrue(np.isnan(u[29 * 96]))                                      # 앞 30일이 없으면 내지 않는다
        tot[(40 - 10) * 96] = np.nan                                               # 그 30일 안의 칸 하나가 비면 그날은 내지 않는다
        self.assertTrue(np.isnan(BM.usual_total(tot, n)[40 * 96]))
        self.assertEqual(int(np.isfinite(BM.usual_total(tot, 14 * 96)).sum() > 0), 1)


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


class RangeByBuy(unittest.TestCase):
    def test_twelve_cells_and_the_low_range_rows(self):
        rng_ = np.array([0.02, 0.03, 0.031, 0.05, 0.07, 0.10, 0.2, 0.04, np.nan])
        q1 = np.array([0.5, 2.5, 1.5, 3.0, 0.2, 2.0, 1.0, 0.9, 3.0])
        self.assertEqual(BM.abs_range_band(rng_).tolist(), [0, 0, 1, 1, 2, 2, 3, 1, -1])
        rows = dict(BM.c2_masks(np.ones(len(q1), dtype=bool), rng_, q1))
        self.assertEqual(np.flatnonzero(rows[("C2_0", 2)]).tolist(), [1])          # 3% 이하 × Q1 2 이상
        self.assertEqual(np.flatnonzero(rows[("C2_1", 1)]).tolist(), [2])
        self.assertEqual(np.flatnonzero(rows[("C2lo", 2)]).tolist(), [1, 3])       # 변동폭 5% 이하 × Q1 2 이상
        self.assertEqual(np.flatnonzero(rows[("C2lo", 0)]).tolist(), [0, 7])
        self.assertEqual(sum(int(rows[("C2_%d" % i, j)].sum()) for i in range(4) for j in range(3)), 8)
        self.assertEqual(BM.lowest(("C2_2", 1)), ("C2_2", 0))
        self.assertIn("5% 이하", BM.label(("C2lo", 2)))


class Directions(unittest.TestCase):
    def test_four_directions_and_runs(self):
        q1 = np.array([0.2, 1.5, 0.4, 2.0, 0.7, 1.2, np.nan])
        q2 = np.array([0.3, 0.6, 1.4, 1.1, 0.2, 0.99, 0.1])
        rows = dict(BM.d4_masks(np.ones(len(q1), dtype=bool), q1, q2))
        self.assertEqual(np.flatnonzero(rows[("D4", 0)]).tolist(), [0])           # 평소(둘 다 0.5 미만)
        self.assertEqual(np.flatnonzero(rows[("D4", 1)]).tolist(), [1, 5])        # 매수만 큼
        self.assertEqual(np.flatnonzero(rows[("D4", 2)]).tolist(), [2])           # 매도만 큼
        self.assertEqual(np.flatnonzero(rows[("D4", 3)]).tolist(), [3])           # 양쪽 큼 — 4번(0.7 · 0.2)은 어디에도 없다
        self.assertEqual(BM.lowest(("D4", 3)), ("D4", 0))
        n = 400
        oc = {(k, h): np.zeros(n) for k in ("f5", "f3", "up", "dn", "end") for h, _n in BM.HORIZONS}
        m = np.zeros(n, dtype=bool)
        m[[10, 11, 12, 50, 52, 53]] = True                                         # 묶음 셋: 10 ~ 12, 50, 52 ~ 53
        r = BM.Row()
        r.add(oc, m, 0, np.arange(n) // 96, np.zeros(n, dtype=bool), np.zeros(n, dtype=bool))
        self.assertEqual((r.n, r.ep), (6, 3))


if __name__ == "__main__":
    unittest.main()
