# -*- coding: utf-8 -*-
"""급등 뒤의 길 보강(rise_ladder_1y.py, 고문 판정 12/10 ③ D) 검사 — 사다리의 먼저 닿은 쪽과 건당 손익, 긴 상태의 묶음."""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12"))
import rise_ladder_1y as RL  # noqa: E402


def series(n=900):
    c = np.full(n, 100.0)
    return c, c.copy(), c.copy(), c.copy()


class Ladder(unittest.TestCase):
    def test_next_threshold_or_minus_one_percent_first(self):
        C, H, L, O = series()
        ts = np.array([100, 200, 300, 400, 500, 5, 880])
        for t in ts[:5]:
            C[t - 15:t] = 98.0                                                     # 15분 저점 98 → 다음 문턱 +3% 의 위 선 = 100.94
            O[t + 1] = 100.0                                                       # 사는 값 100 → 아래 선 99
        H[100 + 7] = 101.0                                                         # 7분 뒤 위 선
        L[200 + 4], H[200 + 9] = 98.9, 101.0                                       # 4분 뒤 아래 선이 먼저
        H[300 + 6], L[300 + 6] = 101.0, 98.5                                       # 같은 분
        C[400 + 360] = 100.4                                                       # 어느 쪽에도 닿지 않고 +0.4% 로 끝
        O[500 + 1] = 101.5                                                         # 사는 값이 이미 위 선을 넘었다
        r = RL.ladder(C, H, L, O, ts, 0.03)
        self.assertEqual(r["code"][:5].tolist(), [1, -1, 2, 0, 9])
        self.assertEqual(r["mins"][:3].tolist(), [7.0, 4.0, 6.0])
        self.assertTrue(np.isnan(r["mins"][3]))
        self.assertAlmostEqual(r["gain"][0], 98.0 * 1.03 / 100.0 - 1)
        self.assertAlmostEqual(r["end"][3], 0.004)
        self.assertEqual(r["ok"].tolist(), [True] * 5 + [False, False])            # 앞 15분이 없거나 뒤가 자료 밖
        good, bad = RL.payoff(r["code"][:5], r["gain"][:5], r["end"][:5], True), RL.payoff(r["code"][:5], r["gain"][:5], r["end"][:5], False)
        g = 98.0 * 1.03 / 100.0 - 1
        np.testing.assert_allclose(good[:4], [g, -0.01, g, 0.004])                 # 같은 분을 좋게 보면 위 선
        np.testing.assert_allclose(bad[:4], [g, -0.01, -0.01, 0.004])              # 나쁘게 보면 −1%
        self.assertTrue(np.isnan(good[4]) and np.isnan(bad[4]))                    # 이미 넘은 것은 세지 않는다
        self.assertFalse(RL.ladder(C, H, L, O, np.array([], dtype=np.int64), 0.03)["ok"].any())

    def test_the_low_uses_only_minutes_before_the_event(self):
        C, H, L, O = series()
        t = 300
        C[t - 15:t] = 99.0
        C[t + 3] = 90.0                                                            # 닿은 뒤의 더 낮은 종가는 저점으로 쓰지 않는다
        r = RL.ladder(C, H, L, O, np.array([t]), 0.02)
        self.assertAlmostEqual(r["gain"][0], 99.0 * 1.02 / 100.0 - 1)


class States(unittest.TestCase):
    def test_state_masks(self):
        cnt = np.array([-1, 0, 1, 2, 3, 6])
        m4 = np.array([-1, 0, 1, 2, 0, 2])
        rng = np.array([0, 1, 2, -1, 0, 2])
        m = RL.state_masks(cnt, m4, rng)
        self.assertTrue(m["all"].all())
        self.assertEqual(np.flatnonzero(m["c01"]).tolist(), [1, 2])                # 여덟 T 가 다 없는 것(−1)은 어느 묶음에도 들지 않는다
        self.assertEqual(np.flatnonzero(m["c2"]).tolist(), [3])
        self.assertEqual(np.flatnonzero(m["c3"]).tolist(), [4, 5])
        self.assertEqual(np.flatnonzero(m["m0"]).tolist(), [1, 4])
        self.assertEqual(np.flatnonzero(m["m2"]).tolist(), [3, 5])
        self.assertEqual(np.flatnonzero(m["r0"]).tolist(), [0, 4])

    def test_long_states_come_from_trend_and_big_orders(self):
        from trend_1y import blocks
        n = 1440 * 35
        rng = np.random.default_rng(11)
        c = 100 * np.exp(np.cumsum(rng.normal(0, 0.0006, n)))
        b, s = rng.uniform(1, 9, n), rng.uniform(1, 9, n)
        bb, bs = b * rng.uniform(0, 0.4, n), s * rng.uniform(0, 0.4, n)
        vbig = np.ones(n, dtype=bool)
        vbig[1440 * 33:1440 * 34] = False                                          # 하루는 큰 주문의 문턱이 없다
        bk = blocks(c, c * 1.0004, c * 0.9996, b, s, bb, bs, np.ones(n, dtype=bool), vbig, c)
        cnt, m4 = RL.long_states(bk)
        q = 96 * 32 + 10
        self.assertTrue(0 <= cnt[q] <= 8)
        self.assertIn(int(m4[q]), (0, 1, 2))
        self.assertEqual(int(cnt[50]), -1)                                         # 창이 다 차지 않았다
        q2 = 96 * 34 + 20                                                          # 창이 문턱 없는 날에 걸친다 — T6·T7 과 M4 를 잴 수 없다
        self.assertEqual((int(cnt[q2]), int(m4[q2])), (-1, -1))
        self.assertTrue((m4[:96 * 30] == -1).all())                                # 앞 30일의 값이 차기 전에는 묶음이 없다


if __name__ == "__main__":
    unittest.main()
