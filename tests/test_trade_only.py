# -*- coding: utf-8 -*-
"""체결만으로 되는 지표 4개(reports/rebound_features_2026-12/trade_only.py) 검사 — 손으로 센 값과 같은지."""
import importlib.util
import math
import os
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("trade_only", os.path.join(HERE, "..", "scalp", "research", "reports", "rebound_features_2026-12", "trade_only.py"))
TO = importlib.util.module_from_spec(spec)
spec.loader.exec_module(TO)


def arrays(rows):
    ts = np.array([r[0] for r in rows], dtype=np.int64)
    px = np.array([r[1] for r in rows], dtype=float)
    val = px * np.array([r[2] for r in rows], dtype=float)
    return ts, px, val, np.array([r[3] for r in rows], dtype=bool)


class TradeOnly(unittest.TestCase):
    def test_an_order_is_trades_with_the_same_time_and_side(self):
        D = 1_000_000
        rows = [(D - 50000, 100.0, 1, False), (D - 50000, 99.0, 1, False),            # 매도 주문 하나가 두 가격을 먹음
                (D - 40000, 99.0, 1, False), (D - 40000, 99.0, 1, False),            # 같은 가격만 → 쓸어담기 아님
                (D - 30000, 99.0, 1, True), (D - 30000, 100.0, 1, True), (D - 30000, 101.0, 1, True),   # 매수 주문 하나가 세 가격
                (D - 30000, 101.0, 1, False), (D - 30000, 100.0, 1, False),          # 같은 시각이어도 방향이 바뀌면 다른 주문(매도, 두 가격)
                (D - 70000, 100.0, 1, False), (D - 70000, 98.0, 1, False),           # 60초보다 오래됨(아래에서 시각 순으로 놓는다)
                (D, 100.0, 1, False), (D, 90.0, 1, False)]                           # 판단 시각과 같은 시각의 체결은 쓰지 않는다
        rows.sort(key=lambda r: r[0])
        out = TO.compute(*arrays(rows), crash_a=D - 900000, d_ms=np.array([D], dtype=np.int64))
        self.assertEqual(out[0, :3].tolist(), [2.0, 1.0, 1.0])

    def test_buy_share_near_the_low(self):
        D = 2_000_000
        rows = [(D - 600000, 95.0, 10, False),       # 급락 구간의 최저가 95 (300초 창 밖이지만 저점은 여기서 정해진다)
                (D - 200000, 95.2, 2, True),         # 저점 + 0.3%(95.285) 안, 매수 주도 2
                (D - 100000, 95.285, 1, False),      # 경계 안, 매도 주도 1
                (D - 50000, 95.3, 5, True),          # 경계 밖
                (D - 10, 96.0, 7, True)]
        out = TO.compute(*arrays(rows), crash_a=D - 900000, d_ms=np.array([D - 250000, D], dtype=np.int64))
        self.assertTrue(math.isnan(out[0, 3]))                                         # 그때의 300초 창에는 저점 근처 체결이 없다
        self.assertAlmostEqual(out[1, 3], (95.2 * 2) / (95.2 * 2 + 95.285 * 1), places=12)

    def test_nothing_from_before_the_crash_window_sets_the_low(self):
        D = 3_000_000
        rows = [(D - 1000000, 50.0, 1, True), (D - 100, 100.0, 1, True)]             # 급락 구간(15분) 전의 싼 체결은 저점이 아니다
        out = TO.compute(*arrays(rows), crash_a=D - 900000, d_ms=np.array([D], dtype=np.int64))
        self.assertEqual(out[0, 3], 1.0)
        self.assertEqual(out[0, :3].tolist(), [0.0, 0.0, 0.0])


if __name__ == "__main__":
    unittest.main()
