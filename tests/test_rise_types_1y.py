# -*- coding: utf-8 -*-
"""급등의 종류(rise_types_1y.py) 검사 — 종류를 가르는 문턱, 닿은 뒤를 재는 법, 날로 묶은 표준오차."""
import math
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12"))
import rise_types_1y as RT  # noqa: E402


class Kinds(unittest.TestCase):
    def test_thresholds(self):
        on = lambda **kw: sorted(k for k, v in RT.kinds(**{"ret24": 0.0, "rng_tier": 1, "btc60": 0.005, "mkt60": 0.005, **kw}).items() if v)
        self.assertEqual(on(), ["none"])
        self.assertEqual(on(ret24=-0.05), ["rebound"])
        self.assertEqual(on(ret24=0.05), ["trend"])
        self.assertEqual(on(ret24=-0.049), ["none"])
        self.assertEqual(on(rng_tier=0), ["quiet"])
        self.assertEqual(on(btc60=0.01), ["market"])
        self.assertEqual(on(mkt60=0.012), ["market"])                     # BTC 가 가만있어도 바스켓이 다 같이 올랐으면 시장 동조
        self.assertEqual(on(btc60=-0.002, mkt60=0.001), ["alone"])
        self.assertEqual(on(btc60=-0.002, mkt60=0.004), ["none"])         # 바스켓이 조금 올랐다 — 종목만 오른 것이 아니다
        self.assertEqual(on(ret24=-0.08, rng_tier=0, btc60=0.0, mkt60=0.0), ["alone", "quiet", "rebound"])   # 겹칠 수 있다
        # 값이 비면 종류를 정하지 않는다
        self.assertIsNone(RT.kinds(float("nan"), 1, 0.0, 0.0))
        self.assertIsNone(RT.kinds(0.0, -1, 0.0, 0.0))
        self.assertIsNone(RT.kinds(0.0, 1, 0.0, float("nan")))


class After(unittest.TestCase):
    def test_first_touch_and_extremes_by_minute_bars(self):
        C = np.full(400, 100.0)
        H, L = C.copy(), C.copy()
        H[5], L[9] = 103.5, 96.0                                          # 5분 뒤 +3% 를 넘고, 9분 뒤 −3% 아래
        C[60] = 101.0
        end, up, dn, first = RT.after(C, H, L, 0, 60)
        self.assertAlmostEqual(end, 0.01)
        self.assertAlmostEqual(up, 0.035)
        self.assertAlmostEqual(dn, -0.04)
        self.assertEqual(first, 1.0)
        H2, L2 = C.copy(), C.copy()
        H2[9], L2[5] = 103.5, 96.0
        self.assertEqual(RT.after(C, H2, L2, 0, 60)[3], -1.0)
        H3, L3 = C.copy(), C.copy()
        H3[7], L3[7] = 103.5, 96.0
        self.assertEqual(RT.after(C, H3, L3, 0, 60)[3], 0.0)             # 같은 분
        self.assertTrue(math.isnan(RT.after(C, C.copy(), C.copy(), 0, 60)[3]))
        # 닿은 분 자체의 고가·저가는 세지 않는다(그 분의 종가에 샀다)
        H4 = C.copy(); H4[0] = 110.0
        self.assertTrue(math.isnan(RT.after(C, H4, C.copy(), 0, 60)[3]))
        # 다른 값에 샀을 때(다음 분 시가)
        self.assertAlmostEqual(RT.after(C, H, L, 0, 60, 100.5)[0], 101.0 / 100.5 - 1)
        # 뒤가 자료 밖이면 없다
        self.assertIsNone(RT.after(C, H, L, 350, 60))
        Cn = C.copy(); Cn[0] = np.nan
        self.assertIsNone(RT.after(Cn, H, L, 0, 60))


class Market(unittest.TestCase):
    def test_median_of_the_months_basket(self):
        T0 = RT.mi("2026-01-31") - 0                                      # 자료의 0분 = 2026-01-31 00:00
        n = 3 * 1440                                                      # 1/31, 2/1, 2/2
        C = np.ones((4, n))
        C[0, :] = np.linspace(100, 130, n)
        C[1, :] = 50.0
        C[2, :] = np.linspace(10, 9, n)
        C[3, :] = np.linspace(1, 5, n)                                    # 2월 바스켓에 없는 종목
        mk = RT.market_median(C, {"2026-01": [0, 1], "2026-02": [0, 1, 2]}, T0)
        t = 1440 + 600                                                    # 2월
        want = np.median([C[0, t] / C[0, t - 60] - 1, 0.0, C[2, t] / C[2, t - 60] - 1])
        self.assertAlmostEqual(mk[t], want)
        t = 700                                                           # 1월: 두 종목의 중앙값
        self.assertAlmostEqual(mk[t], np.mean([C[0, t] / C[0, t - 60] - 1, 0.0]))
        self.assertTrue(np.isnan(mk[30]))                                 # 60분 앞이 없다


class Prior(unittest.TestCase):
    def test_return_and_quiet_tier(self):
        rng = np.random.default_rng(3)
        days = 33
        n = days * 1440
        C = 100 * np.exp(np.cumsum(rng.normal(0, 0.002, n)))
        C[31 * 1440:32 * 1440] = C[31 * 1440 - 1]                         # 32번째 날은 꼼짝하지 않았다
        C[32 * 1440:] = C[31 * 1440 - 1] * np.exp(np.cumsum(rng.normal(0, 0.002, 1440)))
        ret, tier = RT.prior(C, C * 1.0005, C * 0.9995)
        q = 32 * 96                                                       # 33번째 날 00:00 — 앞 24시간이 조용한 날
        self.assertEqual(int(tier[q]), 0)
        self.assertAlmostEqual(ret[q], C[q * 15 - 1] / C[(q - 96) * 15 - 1] - 1)
        self.assertEqual(int(tier[20 * 96]), -1)                          # 앞 30일의 값이 다 차지 않았다 — 문턱이 없다
        self.assertTrue(np.isnan(ret[50]))


class Bags(unittest.TestCase):
    def test_error_bar_is_clustered_by_day(self):
        b = RT.Bag()
        vals = {1: [0.02] * 10, 2: [-0.02] * 10, 3: [0.01] * 5, 4: [0.0] * 5}
        for d, vs in vals.items():
            for v in vs:
                b.add(d, 0 if d < 3 else 1, 0, {"1시간": (v, 0.0, 0.0, 1.0, v, v)})
        mean, ci, n = b.stat("1시간", 0)
        allv = np.array([v for vs in vals.values() for v in vs])
        self.assertEqual(n, 30)
        self.assertAlmostEqual(mean, allv.mean())
        want = 1.96 * math.sqrt(sum((sum(v - allv.mean() for v in vs)) ** 2 for vs in vals.values())) / 30
        self.assertAlmostEqual(ci, want)
        self.assertGreater(ci, 1.96 * allv.std() / math.sqrt(30))        # 같은 날끼리 닮았으면 따로 센 것보다 넓다
        self.assertEqual(b.stat("1시간", 0, 0)[2], 20)
        self.assertTrue(math.isnan(b.stat("1시간", 0, 1)[0]))             # 20건이 안 되면 내지 않는다
        self.assertEqual(b.first("1시간")[0], 100.0)


if __name__ == "__main__":
    unittest.main()
