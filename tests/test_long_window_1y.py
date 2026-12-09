# -*- coding: utf-8 -*-
"""긴 창 계산(reports/short_rise_2026-12/long_window_1y.py, 고문 판정 12/09 ⑦) 검사 — 주문 묶기, 재는 것 10가지, 그 뒤, 묶음이 손으로 센 것과 같은지."""
import importlib.util
import os
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("long_window_1y", os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12", "long_window_1y.py"))
LW = importlib.util.module_from_spec(spec)
spec.loader.exec_module(LW)


class Orders(unittest.TestCase):
    def test_an_order_is_same_time_same_side_and_consecutive_numbers(self):
        ts = np.array([1000, 1000, 1000, 1000, 61000, 61000, 61000], dtype=np.int64)
        seq = np.array([1, 2, 3, 5, 6, 7, 8], dtype=np.int64)                      # 3 과 5 사이는 순번이 끊겼다
        side = np.array([True, True, False, False, True, True, True])
        val = np.array([10.0, 20.0, 5.0, 7.0, 1.0, 2.0, 3.0])
        mn, sd, v = LW.order_values(ts, seq, side, val)
        self.assertEqual(v.tolist(), [30.0, 5.0, 7.0, 6.0])                        # 매수 30, 매도 5, (순번 끊김) 매도 7, 다음 분의 매수 6
        self.assertEqual(sd.tolist(), [True, False, False, True])
        self.assertEqual(mn.tolist(), [0, 0, 0, 1])

    def test_big_order_line_comes_from_earlier_days_only(self):
        old = LW.MIN_ORDERS
        LW.MIN_ORDERS = 100
        try:
            hist = np.zeros((40, len(LW.EDGES) - 1), dtype=np.uint32)
            k5, k8 = np.searchsorted(LW.EDGES, 5.0), np.searchsorted(LW.EDGES, 8.0)
            hist[:35, k5] = 100                                                     # 앞 35일: 하루 100건, 모두 10만 원쯤
            hist[35, k8] = 100000                                                   # 36일째에 1억 원짜리가 쏟아졌다
            self.assertTrue(np.isnan(LW.big_threshold(hist, 0)))                    # 앞 자료가 없다
            t35 = LW.big_threshold(hist, 35)                                        # 36일째의 문턱은 그날을 넣지 않는다
            self.assertLess(t35, 1e6)
            self.assertGreater(LW.big_threshold(hist, 36), 1e7)                     # 그다음 날부터 반영된다
        finally:
            LW.MIN_ORDERS = old


class Frame(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(11)
        self.n = 1440 * 9
        self.c = 100 * np.exp(np.cumsum(rng.normal(0, 0.0009, self.n)))
        self.h, self.l = self.c * 1.0003, self.c * 0.9997
        self.b, self.s = rng.uniform(1e5, 9e5, self.n), rng.uniform(1e5, 9e5, self.n)
        self.bb, self.bs = self.b * rng.uniform(0, 0.3, self.n), self.s * rng.uniform(0, 0.3, self.n)
        self.btc = 5e7 * np.exp(np.cumsum(rng.normal(0, 0.0004, self.n)))
        self.valid = np.ones(self.n, dtype=bool)
        self.fr = LW.frame(self.c, self.h, self.l, self.b, self.s, self.bb, self.bs, self.valid, self.btc)

    def test_ten_measures_match_a_direct_count(self):
        q = 96 * 8 + 10
        t = q * LW.BLK
        P = self.c[t - 1]
        r1 = np.concatenate(([0.0], self.c[1:] / self.c[:-1] - 1))
        for wn, nblk in LW.WINDOWS:
            a = t - nblk * LW.BLK
            b, s = self.b[a:t].sum(), self.s[a:t].sum()
            hi, lo, mean = self.h[a:t].max(), self.l[a:t].min(), self.c[a:t].mean()
            mid = a + (nblk // 2) * LW.BLK
            want = {"net": (b - s) / (b + s), "ret": P / self.c[a - 1] - 1, "rng": (hi - lo) / mean,
                    "dn_eff": np.maximum(-r1[a:t], 0).sum() / s, "up_eff": np.maximum(r1[a:t], 0).sum() / b,
                    "low_rise": self.l[mid:t].min() / self.l[a:mid].min() - 1,
                    "rel": (P / self.c[a - 1] - 1) - (self.btc[t - 1] / self.btc[a - 1] - 1),
                    "big": (self.bb[a:t].sum() - self.bs[a:t].sum()) / (self.bb[a:t].sum() + self.bs[a:t].sum()),
                    "val_rng": (b + s) / ((hi - lo) / mean), "pos": (P - lo) / (hi - lo)}
            for name, v in want.items():
                self.assertAlmostEqual(self.fr[(name, wn)][q] / v, 1.0, places=8, msg="%s %s" % (name, wn))

    def test_what_follows_and_which_side_is_touched_first(self):
        n = 1440 * 3
        c = np.full(n, 100.0)
        t = 1440 + 300                                                              # 판단 시각(15분 칸의 경계)
        c[t + 40:] = 96.5                                                           # 40분 뒤 −3.5%
        c[t + 200:] = 104.0                                                         # 200분 뒤 +4%
        fr = LW.frame(c, c, c, np.ones(n), np.ones(n), np.zeros(n), np.zeros(n), np.ones(n, dtype=bool), c)
        q = t // LW.BLK
        self.assertEqual((fr[("up3", "1시간")][q], fr[("dn3", "1시간")][q]), (0.0, 1.0))
        self.assertEqual((fr[("up3", "6시간")][q], fr[("dn3", "6시간")][q], fr[("up5", "6시간")][q], fr[("dn5", "6시간")][q]), (1.0, 1.0, 0.0, 0.0))
        self.assertEqual(fr[("first", "6시간")][q], -1.0)                           # 내림에 먼저 닿았다
        self.assertAlmostEqual(fr[("end", "6시간")][q], 0.04)
        self.assertTrue(np.isnan(fr[("first", "1시간")][q - 40]))                    # 그 한참 전의 1시간에는 어느 쪽에도 닿지 않았다
        self.assertTrue(np.isnan(fr[("end", "24시간")][-5]))                         # 뒤가 자료 밖이면 비운다

    def test_a_missing_day_blanks_the_windows_that_touch_it(self):
        valid = self.valid.copy()
        valid[1440 * 4:1440 * 5] = False
        fr = LW.frame(self.c, self.h, self.l, self.b, self.s, self.bb, self.bs, valid, self.btc)
        self.assertTrue(np.isnan(fr[("net", "24시간")][96 * 5 + 20]))               # 빈 날 다음 날 05:00 의 24시간 창
        self.assertFalse(np.isnan(fr[("net", "6시간")][96 * 5 + 40]))               # 10:00 의 6시간 창은 걸치지 않는다
        self.assertTrue(np.isnan(fr[("net", "7일")][96 * 8 + 10]))


class Pieces(unittest.TestCase):
    def test_first_cells_and_run_lengths(self):
        m = np.array([0, 1, 1, 1, 0, 0, 1, 0, 1, 1], dtype=bool)
        st, ln = LW.first_cells(m)
        self.assertEqual(np.flatnonzero(st).tolist(), [1, 6, 8])
        self.assertEqual(ln.tolist(), [3, 1, 2])

    def test_terciles_use_the_previous_thirty_days(self):
        import accum_ticks_1y as AT
        old = AT.MIN_POINTS
        AT.MIN_POINTS = 96
        try:
            x = np.concatenate([np.tile(np.arange(96.0), 3), np.full(96, 500.0), [np.nan]])   # 사흘은 0 ~ 95, 나흘째는 500
            t, ok = LW.tercile(x)
            self.assertFalse(ok[:96].any())                                         # 첫날은 앞 자료가 없다
            self.assertEqual((int(t[96 + 10]), int(t[96 + 50]), int(t[96 + 90])), (0, 1, 2))
            self.assertTrue((t[96 * 3:96 * 4] == 2).all())                          # 나흘째의 500 은 앞 사흘의 문턱으로 보면 모두 맨 위다
        finally:
            AT.MIN_POINTS = old

    def test_trailing_percentile_ignores_the_cell_itself_and_later_cells(self):
        x = np.concatenate([np.arange(1000.0), [10 ** 6, -5.0]])
        self.assertAlmostEqual(LW.trailing_pct(x, 1000, n=900), 100.0)             # 앞 900칸보다 크다
        self.assertAlmostEqual(LW.trailing_pct(x, 1001, n=900), 0.0)
        self.assertTrue(np.isnan(LW.trailing_pct(x, 100, n=900)))                   # 앞 값이 3분의 1 보다 적다

    def test_tick_table(self):
        self.assertEqual(LW.tick_of(np.array([63720000.0, 1064.0, 360.0, 65.6])).tolist(), [1000.0, 1.0, 1.0, 0.1])


if __name__ == "__main__":
    unittest.main()
