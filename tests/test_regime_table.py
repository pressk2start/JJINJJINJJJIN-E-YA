# -*- coding: utf-8 -*-
"""장세로 나눈 기준선 표(reports/big_rise_2026-12/regime_table.py) 검사 — 장세 기준이 H3(trend_paper.py)와 같은지, ±X 답이 손으로 센 것과 같은지."""
import datetime as dt
import importlib.util
import os
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, *parts):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, "..", *parts))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RT = load("regime_table", "scalp", "research", "reports", "big_rise_2026-12", "regime_table.py")
H3 = load("trend_paper", "scalp", "research", "trend_paper.py")
UTC = dt.timezone.utc


class Regime(unittest.TestCase):
    def test_same_as_the_h3_rule_on_every_day(self):
        rng = np.random.default_rng(3)
        days, start = 130, dt.date(2025, 10, 1)
        t0 = int(dt.datetime(2025, 10, 1, tzinfo=UTC).timestamp() // 60) - 300          # 격자가 날 중간(19:00 UTC)에서 시작해도 된다
        n = 300 + days * 1440
        c = 100 * np.exp(np.cumsum(rng.normal(0, 0.0006, n)))
        reg, close = RT.regime_by_day(c, t0)
        data = {}
        for k in range(days):
            d = start + dt.timedelta(days=k)
            data[d.isoformat()] = (0.0, float(c[300 + (k + 1) * 1440 - 1]))               # (시가, 종가) — H3 는 종가만 본다
        seen = 0
        for k in range(days):
            d = start + dt.timedelta(days=k)
            no = int(dt.datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp() // 86400)
            if k < 50:
                self.assertNotIn(no, reg)                                                # 앞 50일 종가가 없으면 장세를 내지 않는다
                continue
            self.assertEqual(reg[no], H3.signal_for_open(data, d.isoformat(), 50)["on"])
            seen += 1
        self.assertEqual(seen, days - 50)
        self.assertIn(True, reg.values())
        self.assertIn(False, reg.values())


class Symmetric(unittest.TestCase):
    def make(self, highs, lows, opens=None, closes=None):
        n = len(highs)
        H, L = np.array([highs], dtype=float), np.array([lows], dtype=float)
        O = np.array([opens or [100.0] * n], dtype=float)
        C = np.array([closes or [100.0] * n], dtype=float)
        z = {"ev": np.array([[0.0, 0.0]]), "evi": np.array([0]), "e": np.array([0]), "P": np.array([100.0]), "unfilled": np.array([False])}
        return z, O, H, L, C

    def test_target_needs_a_high_above_it_and_the_same_minute_goes_to_the_stop(self):
        z, O, H, L, C = self.make([100, 102.0, 102.1, 100], [100, 99, 99, 99])           # 102.0 은 목표가와 같아 미도달, 102.1 에서 도달
        y, g = RT.symmetric(z, O, H, L, C, 0.02, hor=4)
        self.assertEqual((int(y[0]), round(float(g[0]), 6)), (1, 0.02))
        z, O, H, L, C = self.make([100, 103, 100, 100], [100, 97.9, 99, 99])             # 같은 분에 둘 다 → 손절
        y, g = RT.symmetric(z, O, H, L, C, 0.02, hor=4)
        self.assertEqual((int(y[0]), round(float(g[0]), 6)), (-1, -0.02))

    def test_a_gap_below_the_stop_sells_at_that_open_and_no_touch_ends_at_the_last_close(self):
        z, O, H, L, C = self.make([100, 100, 100, 100], [100, 96, 99, 99], opens=[100, 97.0, 100, 100])
        y, g = RT.symmetric(z, O, H, L, C, 0.02, hor=4)
        self.assertEqual((int(y[0]), round(float(g[0]), 6)), (-1, -0.03))
        z, O, H, L, C = self.make([100, 101, 101, 101], [100, 99, 99, 99], closes=[100, 100, 100, 100.5])
        y, g = RT.symmetric(z, O, H, L, C, 0.02, hor=4)
        self.assertEqual((int(y[0]), round(float(g[0]), 6)), (0, 0.005))
        y, g = RT.symmetric(z, O, H, L, C, 0.02, hor=5)                                  # 보유 구간이 자료 밖으로 나가면 답을 내지 않는다
        self.assertEqual(int(y[0]), -9)


if __name__ == "__main__":
    unittest.main()
