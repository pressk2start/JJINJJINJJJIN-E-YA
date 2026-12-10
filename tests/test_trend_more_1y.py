# -*- coding: utf-8 -*-
"""변화의 방향 보강(trend_more_1y.py, 고문 판정 12/10 ② 순서 마) 검사 — 무리를 나누는 법, 빈 칸을 가리는 법, 토막의 값, 네 숫자."""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12"))
import trend_more_1y as TM  # noqa: E402
from trend_1y import Acc, blocks  # noqa: E402


class Empty(unittest.TestCase):
    def test_cells_with_too_many_untraded_blocks_afterwards(self):
        nb = 96 * 6
        tr = np.ones(nb * 15, dtype=bool)
        tr[100 * 15:114 * 15] = False                                              # 15분 칸 14개가 통째로 비었다(5% = 14.4 — 넘지 않는다)
        tr[300 * 15:315 * 15] = False                                              # 15개 — 넘는다
        tr[400 * 15 + 1:401 * 15] = False                                          # 한 분이라도 거래가 있으면 빈 칸이 아니다
        g = TM.empty_after(tr, nb)
        empty = ~tr.reshape(nb, 15).any(1)
        want = [bool(q + 288 <= nb and empty[q:q + 288].sum() > 0.05 * 288) for q in range(nb + 1)]   # 하나하나 세어 본 것
        self.assertEqual(g.tolist(), want)
        self.assertFalse(g[12])                                                    # 뒤 288칸(12 … 299)에 빈 칸이 14개뿐이다(5% = 14.4)
        self.assertTrue(g[13] and g[200])                                          # 14개 + 다른 끊김의 1개 = 15개 / 15개가 통째로
        self.assertFalse(g[315])                                                   # 그 뒤로는 빈 칸이 없다
        self.assertFalse(g[nb - 100])                                              # 뒤가 자료 밖이면 표시하지 않는다
        self.assertEqual(int(empty.sum()), 29)                                     # 한 분이라도 거래가 있는 칸은 빈 칸이 아니다


class Extras(unittest.TestCase):
    def test_segment_amounts_and_the_flat_top(self):
        n = 1440 * 3
        rng = np.random.default_rng(5)
        c = 100 + np.cumsum(rng.normal(0, 0.01, n))
        b, s = rng.uniform(1, 9, n), rng.uniform(1, 9, n)
        bk = blocks(c, c + 0.02, c - 0.02, b, s, b * 0, s * 0, np.ones(n, dtype=bool), np.ones(n, dtype=bool), c)
        ex = TM.window_extras(bk, 96)
        q = 96 * 2 + 30
        t = q * 15
        for k in range(3):
            a_, b_ = t - (3 - k) * 480, t - (2 - k) * 480
            self.assertAlmostEqual(ex["S"][k][q], s[a_:b_].sum(), places=6)
            self.assertAlmostEqual(ex["B"][k][q], b[a_:b_].sum(), places=6)
            self.assertAlmostEqual(ex["HI"][k][q], (c[a_:b_] + 0.02).max(), places=9)
            self.assertAlmostEqual(ex["LO"][k][q], (c[a_:b_] - 0.02).min(), places=9)
        self.assertAlmostEqual(ex["ret"][q], c[t - 1] / c[t - 1440 - 1] - 1, places=12)
        self.assertTrue(np.isnan(ex["ret"][50]))                                   # 창이 다 차지 않았다
        # 위쪽 수렴: 세 토막의 최고가가 같고 최저가만 올라온다
        c2 = np.full(n, 100.0)
        h2, l2 = c2 + 1.0, c2.copy()
        t0 = n - 1440
        l2[t0:t0 + 480], l2[t0 + 480:t0 + 960], l2[t0 + 960:] = 90.0, 94.0, 98.0
        bk2 = blocks(c2, h2, l2, b, s, b * 0, s * 0, np.ones(n, dtype=bool), np.ones(n, dtype=bool), c2)
        ex2 = TM.window_extras(bk2, 96)
        self.assertTrue(ex2["flat_top"][n // 15])
        h3 = h2.copy(); h3[t0 + 960:] = 105.0                                      # 뒤 토막의 최고가가 창 폭의 20% 넘게 높다
        bk3 = blocks(c2, h3, l2, b, s, b * 0, s * 0, np.ones(n, dtype=bool), np.ones(n, dtype=bool), c2)
        self.assertFalse(TM.window_extras(bk3, 96)["flat_top"][n // 15])


class Groups(unittest.TestCase):
    def test_cross_section_thirds_and_fifths(self):
        v = np.arange(30, dtype=float)[:, None] * np.ones((1, 3))                  # 종목 30개, 칸 3개
        ok = np.ones((30, 3), dtype=bool)
        ok[20:, 1] = False                                                         # 둘째 칸은 종목 20개만
        ok[5:, 2] = False                                                          # 셋째 칸은 5개뿐 — 나누지 않는다
        g3, g5 = TM.cross_groups(v, ok, 3), TM.cross_groups(v, ok, 5)
        self.assertEqual(g3[:, 0].tolist(), [0] * 10 + [1] * 10 + [2] * 10)
        self.assertEqual(g5[:, 0].tolist(), [0] * 6 + [1] * 6 + [2] * 6 + [3] * 6 + [4] * 6)
        self.assertEqual(g3[:20, 1].tolist(), [0] * 7 + [1] * 7 + [2] * 6)          # 20개를 셋으로: 순위 × 3 ÷ 20 의 내림
        self.assertTrue((g3[20:, 1] == -1).all() and (g3[:, 2] == -1).all())

    def test_trailing_thirds_need_thirty_days(self):
        x = np.tile(np.arange(96, dtype=float), 32)                                # 32일, 날마다 0 … 95
        x = np.append(x, 0.0)
        t = TM.tier3(x)
        self.assertTrue((t[:96 * 30] == -1).all())                                 # 앞 30일의 값이 다 차기 전에는 문턱이 없다
        day = t[96 * 30:96 * 31]
        self.assertEqual(day[:5].tolist() + day[-5:].tolist(), [0] * 5 + [2] * 5)
        self.assertEqual(int((day == 0).sum()), 32)                                # 0 … 31 이 아래 3분의 1 선(31.67) 아래
        self.assertEqual(int((day == 2).sum()), 32)


class Numbers(unittest.TestCase):
    def test_four_numbers(self):
        f = TM.Four()
        first = np.array([1.0] * 90 + [-1.0] * 60 + [0.0] * 10 + [np.nan] * 140 + [-9.0] * 50)   # 0 = 같은 분: 내림 먼저로
        end = np.concatenate((np.zeros(160), np.full(140, 0.004), np.zeros(50)))
        f.add(first, end, np.ones(350, dtype=bool))
        self.assertEqual(f.c, [90, 70, 140])                                       # 뒤가 자료 밖인 50칸은 세지 않는다
        self.assertEqual(f.text(0.02), "30% / 23% / 47% / +0.40% → +0.32%")        # 0.02 × (0.30 − 0.2333) + 0.4667 × 0.004
        self.assertEqual(TM.Four().text(0.02), "-")

    def test_pair_difference_uses_days_where_both_sides_have_cells(self):
        a, b = Acc(), Acc()
        for d in range(700, 730):
            a.day["24시간"][d] = [0.02 * 5, 5]
            b.day["24시간"][d] = [0.01 * 5, 5]
        a.day["24시간"][800] = [0.9, 5]                                             # 저쪽에 없는 날
        b.day["24시간"][705][1] = 3                                                 # 칸이 4개보다 적은 날
        mean, ci, n = TM.pair_diff(a, b)
        self.assertEqual(n, 29)
        self.assertAlmostEqual(mean, 0.01)
        self.assertAlmostEqual(ci, 0.0)


if __name__ == "__main__":
    unittest.main()
