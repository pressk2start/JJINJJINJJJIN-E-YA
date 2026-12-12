# -*- coding: utf-8 -*-
"""surge_lift_1y.py(고문 판정 12/12 ② D) 검사 — 문턱, 칸 나누기, 체결 모습, 무리 안 3분의 1, 배수와 미리 정한 통과 기준."""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12"))
import surge_lift_1y as sl  # noqa: E402


class Thresholds(unittest.TestCase):
    def test_trailing_pcts_uses_only_the_past_and_needs_enough_values(self):
        v = np.arange(20, dtype=float)
        q = sl.trailing_pcts(v, back=10, qs=(30, 70), min_n=8)
        self.assertTrue(np.isnan(q[:, :10]).all())                     # 앞 10칸이 차기 전에는 없다
        self.assertAlmostEqual(q[0, 10], np.percentile(np.arange(10), 30))   # 칸 10 의 문턱 = 칸 0 … 9 의 값(그 칸 제외)
        self.assertAlmostEqual(q[1, 19], np.percentile(np.arange(9, 19), 70))
        v2 = v.copy()
        v2[2:5] = np.nan                                               # 값 없는 칸 셋 → 칸 10 은 7개뿐이라 못 낸다
        q2 = sl.trailing_pcts(v2, back=10, qs=(30, 70), min_n=8)
        self.assertTrue(np.isnan(q2[0, 10]))
        self.assertAlmostEqual(q2[0, 13], np.nanpercentile(v2[3:13], 30))     # 칸 13: 값 8개(둘 빠짐) → 있는 값으로 낸다

    def test_tercile_own_and_band3(self):
        v = np.array([1.0, 2.0, 3.0, 4.0, np.nan, 2.0])
        lo, hi = np.full(6, 2.0), np.full(6, 3.0)
        hi[5] = np.nan
        self.assertEqual(list(sl.tercile_own(v, lo, hi)), [0, 0, 2, 2, -1, -1])   # ≤ 30번째 낮음, ≥ 70번째 높음
        self.assertEqual(list(sl.tercile_own(np.array([2.5]), np.array([2.0]), np.array([3.0]))), [1])
        self.assertEqual(list(sl.band3(np.array([0.99, 1.0, 1.99, 2.0, np.nan]), 1.0, 2.0)), [0, 1, 1, 2, -1])


class Flows(unittest.TestCase):
    def cum(self, x):
        return np.concatenate(([0.0], np.cumsum(x)))

    def test_win_flow_needs_every_hour(self):
        hb, hs, hv = np.full(48, 2.0), np.full(48, 1.0), np.ones(48)
        hv[30] = 0
        te = np.array([24, 28, 36, 48])
        B, S = sl.win_flow(self.cum(hb), self.cum(hs), self.cum(hv), te, 6)
        self.assertEqual((B[0], S[0], B[1]), (12.0, 6.0, 12.0))
        self.assertTrue(np.isnan(B[2]) and np.isnan(S[2]))            # 30시의 자료가 없다(창 30 ~ 35시)
        self.assertEqual(B[3], 12.0)

    def test_flow_shapes(self):
        hb = np.zeros(72)
        hb[0:6], hb[6:12], hb[12:18], hb[18:24] = 1, 2, 3, 4           # 늘어 감(6 < 12 < 18 < 24), 마지막 6시간 몫 24 / 60
        hb[24:30], hb[30:36], hb[36:42], hb[42:48] = 1, 1, 1, 10       # 끝에 몰림(60 / 78), 늘어 가지는 않음(같음이 있다)
        hv = np.ones(72)
        hv[60] = 0
        g, l = sl.flow_shapes(self.cum(hb), self.cum(hv), np.array([24, 48, 72]))
        self.assertEqual((int(g[0]), int(l[0])), (1, 0))
        self.assertEqual((int(g[1]), int(l[1])), (0, 1))
        self.assertEqual((int(g[2]), int(l[2])), (-1, -1))            # 24시간 자료가 다 없다


class Groups(unittest.TestCase):
    def test_cross_tercile(self):
        rel = np.array([0.3, np.nan, -0.1, 0.0, 0.2, 0.1, -0.2])
        c = sl.cross_tercile(rel)
        self.assertEqual(int(c[1]), -1)
        self.assertEqual(sorted(int(x) for x in c if x >= 0), [0, 0, 1, 1, 2, 2])
        self.assertEqual((int(c[6]), int(c[0])), (0, 2))               # 가장 낮은 것은 아래, 가장 높은 것은 위
        self.assertTrue((sl.cross_tercile(np.array([0.1, np.nan, 0.2])) == -1).all())   # 값이 셋보다 적으면 못 나눈다


class Lift(unittest.TestCase):
    def test_lift_and_cover(self):
        m_k = np.full(10, 100.0)
        b_k = np.full(10, 20.0)                                        # 무리 전체 20%
        n_k = np.full(10, 10.0)
        a_k = np.array([4, 4, 4, 4, 4, 4, 4, 4, 4, 4], dtype=float)     # 그 칸 40%
        p1, lift, pm = sl.lift_stats(n_k, a_k, m_k, b_k)
        self.assertAlmostEqual(p1, 0.4)
        self.assertAlmostEqual(lift, 2.0)
        self.assertAlmostEqual(pm, 0.0)                                # 묶음마다 같으면 0
        a2 = np.array([8, 0, 8, 0, 8, 0, 8, 0, 8, 0], dtype=float)
        self.assertGreater(sl.lift_stats(n_k, a2, m_k, b_k)[2], 0.5)    # 묶음마다 크게 다르면 ± 가 크다
        self.assertTrue(np.isnan(sl.lift_stats(n_k[:4], a_k[:4], m_k[:4], b_k[:4])[2]))   # 묶음 5개 미만이면 ± 를 내지 않는다
        self.assertTrue(np.isnan(sl.lift_stats(n_k, a_k, m_k, np.zeros(10))[1]))          # 무리 전체에 닿은 칸이 없으면 배수 없음
        self.assertTrue(all(np.isnan(v) for v in sl.lift_stats(np.zeros(10), np.zeros(10), m_k, b_k)))

    def test_first_idx_and_diff_stats(self):
        hit = np.array([[0, 0, 1, 1], [0, 0, 0, 0], [1, 0, 0, 0]], dtype=bool)
        self.assertEqual(list(sl.first_idx(hit)), [2, 999, 0])
        m_k, t_k = np.full(10, 100.0), np.full(10, 10.0)               # 무리 전체: (오름 − 내림) = +10%p
        n_k, s_k = np.full(10, 20.0), np.full(10, 5.0)                 # 그 칸: +25%p
        p1, dv, pm = sl.diff_stats(n_k, s_k, m_k, t_k)
        self.assertAlmostEqual(p1, 0.25)
        self.assertAlmostEqual(dv, 0.15)
        self.assertAlmostEqual(pm, 0.0)                                # 묶음마다 같으면 0
        s2 = np.array([15, -5, 15, -5, 15, -5, 15, -5, 15, -5], dtype=float)
        self.assertGreater(sl.diff_stats(n_k, s2, m_k, t_k)[2], 0.2)
        self.assertTrue(np.isnan(sl.diff_stats(n_k[:4], s_k[:4], m_k[:4], t_k[:4])[2]))     # 묶음 5개 미만이면 ± 를 내지 않는다(0 으로 치지 않는다)
        self.assertTrue(all(np.isnan(v) for v in sl.diff_stats(np.zeros(10), np.zeros(10), m_k, t_k)))

    def test_verdict_follows_the_preset_rule(self):
        """고문 판정 12/12 ③ E: ±5% 먼저의 (오름 − 내림)이 무리 전체보다 5%p 이상(두 절반), 종목 · 날 300 이상, 새 날짜에서 같은 부호."""
        self.assertEqual(sl.verdict(500, 0.05, 0.08, 0.01), "통과")
        self.assertIn("종목 · 날 299", sl.verdict(299, 0.05, 0.08, 0.01))
        self.assertIn("앞 절반 +4.90%p < 5", sl.verdict(500, 0.049, 0.08, 0.01))
        self.assertIn("뒤 절반", sl.verdict(500, 0.06, -0.01, 0.01))
        self.assertIn("새 날짜에서 부호가 다름", sl.verdict(500, 0.06, 0.06, -0.02))
        self.assertTrue(sl.verdict(500, 0.06, 0.06, np.nan).startswith("보류"))
        self.assertIn("낼 수 없음", sl.verdict(500, np.nan, 0.06, 0.01))

    def test_lift_verdict_is_kept_for_reference(self):
        self.assertEqual(sl.verdict_lift(500, 1.3, 1.1, 1.4, 1.0, 1.2, 1.0), "통과")
        self.assertIn("앞 절반 오름 1.29", sl.verdict_lift(500, 1.29, 1.0, 1.4, 1.0, 1.2, 1.0))
        self.assertIn("뒤 절반 내림 1.11", sl.verdict_lift(500, 1.3, 1.0, 1.4, 1.11, 1.2, 1.0))
        self.assertIn("새 날짜에서 부호가 다름", sl.verdict_lift(500, 1.3, 1.0, 1.4, 1.0, 0.9, 1.0))
        self.assertTrue(sl.verdict_lift(500, 1.3, 1.0, 1.4, 1.0, np.nan, 1.0).startswith("보류"))

    def test_feature_bins_total(self):
        self.assertEqual(sum(len(f[2]) for f in sl.FEATS), 36)          # 머리에 적은 훑는 칸 수
        self.assertEqual(len(sl.OUTS), 33)                              # 닿음 22 + 처음 닿은 때 3 + 먼저 닿음 8
        self.assertEqual((sl.MAIN_F, sl.PASS_D, sl.CD_MIN), (0.05, 0.05, 300))


if __name__ == "__main__":
    unittest.main()
