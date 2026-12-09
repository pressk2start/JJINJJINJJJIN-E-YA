# -*- coding: utf-8 -*-
"""급등 몇 시간·며칠 전을 보는 훑어보기(reports/short_rise_2026-12/accum_1y.py) 검사 — 사건 찾기와 창 계산이 손으로 센 것과 같은지."""
import importlib.util
import os
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("accum_1y", os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12", "accum_1y.py"))
AC = importlib.util.module_from_spec(spec)
spec.loader.exec_module(AC)


class Starts(unittest.TestCase):
    def test_first_minute_five_percent_above_the_fifteen_minute_low_once_an_hour(self):
        c = np.full(400, 100.0)
        c[100:] = 106.0            # 100분에 +6% → 급등 시작. 그 뒤 15분도 조건을 채우지만 이어진 것이라 세지 않는다
        c[130:] = 100.0            # 130분에 도로 내림(−5.7% → 급락 시작)
        c[140:] = 106.0            # 140분에 다시 +6% — 앞 급등에서 60분이 안 지나 세지 않는다
        c[300:] = 113.0            # 300분에 +6.6% → 급등 시작
        tr = np.ones(400, dtype=bool)
        self.assertEqual(AC.starts(c, tr, 0.05, True).tolist(), [100, 300])
        self.assertEqual(AC.starts(c, tr, 0.05, False).tolist(), [130])
        self.assertEqual(AC.starts(c, tr, 0.10, True).tolist(), [])
        quiet = tr.copy()
        quiet[85:100] = False      # 직전 15분에 거래가 없던 급등(100분)은 세지 않는다. 그러면 140분의 급등이 처음이 되어 세어진다
        self.assertEqual(AC.starts(c, quiet, 0.05, True).tolist(), [140, 300])


class Windows(unittest.TestCase):
    def test_block_features_match_a_direct_count(self):
        rng = np.random.default_rng(5)
        n = (AC.BASE + 400) * AC.BLK
        c = 100 * np.exp(np.cumsum(rng.normal(0, 0.001, n)))
        o = np.concatenate(([c[0]], c[:-1]))
        h, l = np.maximum(o, c) * 1.0005, np.minimum(o, c) * 0.9995
        v = rng.uniform(1e6, 5e6, n)
        qv = rng.uniform(1e3, 5e3, n)
        tb = qv * rng.uniform(0.3, 0.7, n)
        prem = rng.normal(0.01, 0.002, n)
        F = AC.block_features(c, h, l, o, v, tb, qv, prem)
        q = AC.BASE + 350                                  # 칸 번호: 창은 그 칸의 앞쪽 n칸
        for wn, nblk in AC.WINDOWS:
            a, b = (q - nblk) * AC.BLK, q * AC.BLK         # 분 범위 [a, b)
            self.assertAlmostEqual(F[("ret", wn)][q], c[b - 1] / c[a - 1] - 1, places=12)
            self.assertAlmostEqual(F[("range", wn)][q], (h[a:b].max() - l[a:b].min()) / l[a:b].min(), places=12)
            base = v[a - AC.BASE * AC.BLK:a].mean()
            self.assertAlmostEqual(F[("val_rel", wn)][q], v[a:b].mean() / base, places=9)
            self.assertAlmostEqual(F[("signed", wn)][q], (np.sign(c[a:b] - o[a:b]) * v[a:b]).sum() / v[a:b].sum(), places=12)
            self.assertAlmostEqual(F[("bn_buy", wn)][q], tb[a:b].sum() / qv[a:b].sum(), places=12)
            self.assertAlmostEqual(F[("prem_chg", wn)][q], prem[b - 1] - prem[a - 1], places=12)
            self.assertAlmostEqual(F[("val_per_range", wn)][q], F[("val_rel", wn)][q] / F[("range", wn)][q], places=9)
        self.assertTrue(np.isnan(F[("val_rel", "1시간")][AC.BASE]))    # 앞 30일이 다 없으면 비운다


if __name__ == "__main__":
    unittest.main()
