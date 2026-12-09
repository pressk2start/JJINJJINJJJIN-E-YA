# -*- coding: utf-8 -*-
"""'조용히 사 모으는 모습' 뒤를 보는 계산(reports/short_rise_2026-12/accum_ticks_1y.py) 검사 — 창·문턱·그 뒤가 손으로 센 것과 같은지."""
import importlib.util
import os
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("accum_ticks_1y", os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12", "accum_ticks_1y.py"))
AT = importlib.util.module_from_spec(spec)
spec.loader.exec_module(AT)


class Pieces(unittest.TestCase):
    def test_rolling_extremes_match_brute_force(self):
        rng = np.random.default_rng(1)
        a = rng.normal(size=257)
        a[40:43] = np.nan
        for n in (1, 3, 7, 64, 100, 257):
            hi, lo = AT.rolling_ext(a, n, True), AT.rolling_ext(a, n, False)
            for i in (n - 1, n, 50, 123, 256):
                if i < n - 1 or i >= len(a):
                    continue
                w = a[i - n + 1:i + 1]
                w = w[np.isfinite(w)]
                self.assertAlmostEqual(hi[i], w.max()) if len(w) else self.assertTrue(np.isnan(hi[i]))
                self.assertAlmostEqual(lo[i], w.min()) if len(w) else self.assertTrue(np.isnan(lo[i]))
            if n > 1:
                self.assertTrue(np.isnan(hi[n - 2]))

    def test_thresholds_use_only_earlier_days(self):
        old = AT.MIN_POINTS
        AT.MIN_POINTS = 20
        try:
            per_day = 10
            x = np.concatenate([np.arange(30.0), np.full(10, 1000.0)])           # 3일은 0 ~ 29, 넷째 날은 1000
            lo, hi = AT.trailing_quantiles(x, per_day, days=2)
            self.assertTrue(np.isnan(lo[:20]).all())                             # 앞 2일은 값이 모자라 문턱이 없다
            self.assertAlmostEqual(hi[20], np.percentile(np.arange(20.0), 70))    # 셋째 날의 문턱 = 첫째·둘째 날 값
            self.assertAlmostEqual(hi[30], np.percentile(np.arange(10.0, 30.0), 70))   # 넷째 날의 문턱에 그날의 1000 은 들어가지 않는다
        finally:
            AT.MIN_POINTS = old

    def test_sample_days_follow_the_monthly_basket(self):
        bk = {"2025-11": ["KRW-AAA", "KRW-USDT"], "2025-12": ["KRW-BBB"]}
        s = AT.sample_days(bk, "2025-11-21", "2025-12-03")
        self.assertEqual(len(s["KRW-AAA"]), 10)                                    # 11/21 ~ 11/30
        self.assertEqual(len(s["KRW-BBB"]), 2)                                     # 12/01 ~ 12/02
        self.assertNotIn("KRW-USDT", s)                                            # 스테이블은 뺀다


class Frame(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(3)
        self.n = 1440 * 6
        self.c = 100 * np.exp(np.cumsum(rng.normal(0, 0.0008, self.n)))
        self.h, self.l = self.c * 1.0004, self.c * 0.9996
        self.buy, self.sell = rng.uniform(1e5, 9e5, self.n), rng.uniform(1e5, 9e5, self.n)
        self.valid = np.ones(self.n, dtype=bool)

    def test_windows_and_what_follows_match_a_direct_count(self):
        fr = AT.coin_frame(self.c, self.h, self.l, self.buy, self.sell, self.valid)
        q = 1100                                                                   # 판단 시각 = 5,500분
        t = q * AT.BLK
        P = self.c[t - 1]
        self.assertAlmostEqual(fr["P"][q], P)
        for wn, nblk in AT.WINDOWS:
            a = t - nblk * AT.BLK
            if a < 0:
                self.assertTrue(np.isnan(fr[("net", wn)][q]))
                continue
            b, s = self.buy[a:t].sum(), self.sell[a:t].sum()
            hi, lo = self.h[a:t].max(), self.l[a:t].min()
            self.assertAlmostEqual(fr[("net", wn)][q], (b - s) / (b + s), places=9)
            self.assertAlmostEqual(fr[("rng", wn)][q], (hi - lo) / lo, places=12)
            self.assertAlmostEqual(fr[("pos", wn)][q], (P - lo) / (hi - lo), places=9)
            self.assertAlmostEqual(fr[("ret", wn)][q], P / self.c[a - 1] - 1, places=12)
        for hn, nblk in AT.HORIZONS:
            e = t + nblk * AT.BLK
            self.assertEqual(bool(fr[("up", hn)][q]), bool(self.h[t:e].max() >= 1.03 * P))
            self.assertEqual(bool(fr[("dn", hn)][q]), bool(self.l[t:e].min() <= 0.97 * P))
            self.assertAlmostEqual(fr[("end", hn)][q], self.c[e - 1] / P - 1, places=12)
        self.assertTrue(np.isnan(fr[("end", "24시간")][-10]))                       # 뒤가 자료 밖이면 비운다

    def test_a_day_without_a_trade_file_blanks_every_window_that_touches_it(self):
        valid = self.valid.copy()
        valid[1440 * 2:1440 * 3] = False                                           # 셋째 날의 체결 파일이 없다
        fr = AT.coin_frame(self.c, self.h, self.l, self.buy, self.sell, valid)
        q_in, q_after = (1440 * 3 + 60) // AT.BLK, (1440 * 4 + 30) // AT.BLK
        self.assertTrue(np.isnan(fr[("net", "6시간")][q_in]))                       # 6시간 창이 빈 날에 걸친다
        self.assertFalse(np.isnan(fr[("net", "6시간")][q_after]))                   # 이틀 뒤 00:30 의 6시간 창(전날 18:30 ~)은 빈 날에 걸치지 않는다
        self.assertTrue(np.isnan(fr[("net", "72시간")][q_after]))                   # 72시간 창은 걸친다

    def test_states_need_both_thresholds(self):
        old = AT.MIN_POINTS
        AT.MIN_POINTS = 100
        try:
            fr = AT.coin_frame(self.c, self.h, self.l, self.buy, self.sell, self.valid)
            st, ok = AT.states(fr, "6시간", 1440 // AT.BLK)
            self.assertFalse(ok[:288].any())                                       # 첫날은 앞 자료가 없어 문턱이 없다
            self.assertTrue(ok[288 * 2:288 * 5].any())
            self.assertFalse((st["조용한 매집"] & st["시끄러운 순매수"]).any())      # 조용함과 시끄러움은 함께 켜지지 않는다
            self.assertTrue((st["조용한 매집"] <= st["순매수만"]).all())
            self.assertTrue((st["조용한 매집"] <= st["조용함만"]).all())
        finally:
            AT.MIN_POINTS = old


if __name__ == "__main__":
    unittest.main()
