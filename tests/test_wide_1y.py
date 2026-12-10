# -*- coding: utf-8 -*-
"""종목 범위 넓히기(wide_1y.py, 고문 판정 12/10 ② 순서 라) 검사 — 빈 시간 채우기, 순위 무리, 첫 활성화, 모습, 그 뒤."""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12"))
import wide_1y as WD  # noqa: E402


class Grid(unittest.TestCase):
    def test_empty_hours_are_filled_with_the_last_close_and_zero_value(self):
        rows = [[1002, 10, 12, 9, 11, 500.0], [1005, 11, 15, 11, 14, 800.0], [999, 1, 1, 1, 1, 1.0], [1010, 1, 1, 1, 1, 1.0]]   # 구간 밖의 줄은 버린다
        O, H, L, C, V, first = WD.grid([rows, []], 1000, 8)
        self.assertTrue(np.isnan(C[0, :2]).all())                                   # 첫 봉 앞은 값이 없다
        self.assertEqual(C[0, 2:].tolist(), [11, 11, 11, 14, 14, 14])
        self.assertEqual(H[0, 2:].tolist(), [12, 11, 11, 15, 14, 14])               # 빈 시간의 고가·저가·시가는 앞 종가
        self.assertEqual(V[0].tolist(), [0, 0, 500, 0, 0, 800, 0, 0])
        self.assertEqual(first.tolist(), [2, -1])
        self.assertTrue(np.isnan(C[1]).all())


class Groups(unittest.TestCase):
    def test_rank_groups_and_first_activation(self):
        val = np.arange(120, 0, -1, dtype=float)[:, None] * np.ones((1, 2))         # 종목 120개, 0번이 가장 크다
        ok = np.ones((120, 2), dtype=bool)
        ok[0, 1] = False                                                           # 둘째 칸에서는 0번을 쓸 수 없다 — 순위가 하나씩 당겨진다
        g = WD.ranks_to_groups(val, ok)
        self.assertEqual(g[:, 0].tolist(), [0] * 30 + [1] * 70 + [2] * 20)
        self.assertEqual(g[:, 1].tolist(), [-1] + [0] * 30 + [1] * 70 + [2] * 19)
        act = np.zeros((1, 120), dtype=bool)
        act[0, [10, 11, 12, 40, 60, 110]] = True
        fa = WD.first_activation(act)
        self.assertEqual(np.flatnonzero(fa[0]).tolist(), [10, 110])                 # 11·12 는 이어진 것, 40 은 30칸 뒤, 60 은 20칸 뒤 — 모두 앞 42칸 안에 활성화가 있다


class Shapes(unittest.TestCase):
    def test_three_segment_shapes(self):
        n = 400
        C = np.full((2, n), 100.0)
        t0 = 200                                                                   # 창 72시간 = 시간 128 … 199, 토막 24시간씩
        C[0, 128:152], C[0, 152:176], C[0, 176:200] = 100.0, 104.0, 108.0           # 0번 종목: 저점이 줄곧 오른다
        H, L = C * 1.0, C * 1.0
        H[0, 128:152] = 106.0                                                      # 앞 토막이 가장 크게 흔들린다
        L[0, 128:152], L[0, 152:176], L[0, 176:200] = 98.0, 103.0, 107.5
        V = np.ones((2, n))
        V[0, 152:176], V[0, 176:200] = 2.0, 3.0                                    # 거래대금이 줄곧 는다
        cum = lambda a: np.concatenate((np.zeros((2, 1)), np.cumsum(a, axis=1)), axis=1)
        med = np.full((2, 1), 24.0)                                                # 하루 거래대금의 중앙값 24(시간당 1)
        s = WD.shapes(H, L, C, cum(V), cum(C), C[1], med, np.array([t0]), 72)
        self.assertTrue(s["val_up"][0, 0] and s["low_up"][0, 0])
        self.assertFalse(s["rel_up"][0, 0])                                         # 토막의 수익은 0% → +4% → +3.8% — 줄곧 커지지 않았다
        self.assertTrue(s["rng_dn"][0, 0])                                          # (106 − 98) > (104 − 103) > (108 − 107.5)
        self.assertAlmostEqual(s["mult"][0, 0], (24 * 1 + 24 * 2 + 24 * 3) / 3.0 / 24.0)   # 하루 평균 48 ÷ 24 = 2
        self.assertTrue(s["mult_hi"][0, 0] and not s["mult_lo"][0, 0])
        self.assertAlmostEqual(s["pos"][0, 0], (108.0 - 98.0) / (108.0 - 98.0))     # 창의 맨 위
        self.assertTrue(s["pos_hi"][0, 0])
        self.assertFalse(s["val_up"][1, 0] or s["low_up"][1, 0] or s["rng_dn"][1, 0])   # 1번 종목은 꼼짝하지 않았다
        self.assertFalse(WD.shapes(H, L, C, cum(V), cum(C), C[1], med, np.array([50]), 72)["val_up"].any())   # 창이 다 차지 않았다


class After(unittest.TestCase):
    def test_touches_and_which_came_first(self):
        n = 200
        C = np.full((4, n), 100.0)
        H, L = C.copy(), C.copy()
        H[0, 60], L[0, 70] = 116.0, 84.0                                           # 0번: +15% 가 먼저
        L[1, 55], H[1, 80] = 84.0, 131.0                                           # 1번: −15% 가 먼저(뒤에 +30% 도)
        H[2, 65], L[2, 65] = 116.0, 84.0                                           # 2번: 같은 시간 — 내림 먼저로
        C[0, 50 + 72 - 1] = 103.0
        r = WD.after(H, L, C, np.array([50, 150]), 72)
        self.assertEqual(r["first"][:, 0].tolist(), [1.0, -1.0, -1.0, 0.0])
        self.assertEqual(r["up"][:, 0].tolist(), [True, True, True, False])
        self.assertEqual(r["up2"][:, 0].tolist(), [False, True, False, False])
        self.assertEqual(r["dn"][:, 0].tolist(), [True, True, True, False])
        self.assertAlmostEqual(r["end"][0, 0], 0.03)
        self.assertTrue((r["first"][:, 1] == -9).all() and np.isnan(r["end"][:, 1]).all())   # 뒤가 자료 밖

    def test_four_numbers_and_day_difference(self):
        first = np.array([1.0] * 30 + [-1.0] * 10 + [0.0] * 160 + [-9.0] * 20)
        end = np.concatenate((np.zeros(40), np.full(160, -0.01), np.zeros(20)))
        up, dn, no, e, est = WD.four(first, end)
        self.assertEqual((up, dn, no), (0.15, 0.05, 0.8))
        self.assertAlmostEqual(est, 0.15 * (0.15 - 0.05) + 0.8 * (-0.01))
        self.assertIsNone(WD.four(first[:50], end[:50]))
        day = np.repeat(np.arange(700, 740), 6)                                    # 40일, 하루 6칸
        endm = np.zeros((3, 240))
        endm[0] = 0.02                                                             # 0번 종목만 +2%
        M = np.zeros((3, 240), dtype=bool); M[0] = True
        v = WD.day_diff(M, np.ones((3, 240), dtype=bool), endm, day)
        self.assertEqual(len(v), 40)
        self.assertTrue(all(abs(y - (0.02 - 0.02 / 3)) < 1e-12 for _d, y in v))     # 같은 날 전 종목 평균(0.67%)과의 차이
        self.assertEqual(WD.pm(v), "+1.33% ± 0.00")


if __name__ == "__main__":
    unittest.main()
