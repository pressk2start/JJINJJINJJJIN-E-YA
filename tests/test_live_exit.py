"""지정가로 내놓았으면 언제 체결로 치나(scalp/research/reports/live_exit_2027-01/exit.py)."""
import importlib.util
import os
import sys
import unittest

try:
    import numpy as np
except ImportError:
    raise unittest.SkipTest("numpy 가 없다")
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scalp", "research", "reports", "live_exit_2027-01")
spec = importlib.util.spec_from_file_location("live_exit", os.path.join(HERE, "exit.py"))
ex = importlib.util.module_from_spec(spec)
sys.modules["live_exit"] = ex
spec.loader.exec_module(ex)


class about(float):
    """'거의 같다'(백만 분의 일까지). 깃헙의 자동 검사에는 pytest 가 없어 approx 를 못 쓴다."""
    __array_ufunc__, __hash__ = None, float.__hash__                 # numpy 의 수와 견줄 때도 이쪽의 __eq__ 를 쓰게

    def __eq__(self, other):
        return abs(float(self) - float(other)) <= max(1e-12, 1e-6 * abs(float(self)))


def path(rows, bins=()):
    """rows = (초, 매수 1호가, 매도 1호가, 거래대금, 마지막 체결가), bins = (5초 칸, 산 쪽, 판 쪽)."""
    p = ex.Path.__new__(ex.Path)
    p.head, p.a = {}, np.array(rows, float)
    p.at, p.sums = np.array([b[0] for b in bins], float), np.cumsum([(0.0, 0.0)] + [(b[1], b[2]) for b in bins], axis=0)
    return p


FLAT = [(s, 1000, 1003, 0, 1000) for s in range(0, 100, 5)]      # 한 칸 = 1원, 세 칸 벌어짐


class Exit(unittest.TestCase):
    def test_nothing_happens_sells_at_the_bid_after_waiting(self):
        assert ex.rest(path(FLAT), 0, True, "front", 30) == (1000, False)
        assert ex.rest(path(FLAT), 0, False, "front", 30) == (1003, False)

    def test_front_needs_enough_buying_after_our_own_bin(self):
        assert ex.rest(path(FLAT, [(0, 9e9, 0)]), 0, True, "front", 30) == (1000, False)      # 건 그 칸의 체결은 세지 않는다
        assert ex.rest(path(FLAT, [(2, 5999, 0)]), 0, True, "front", 30) == (1000, False)
        assert ex.rest(path(FLAT, [(2, 6000, 0)]), 0, True, "front", 30) == (1002, True)
        assert ex.rest(path(FLAT, [(2, 0, 9e9)]), 0, True, "front", 30) == (1000, False)      # 판 쪽 체결로는 팔리지 않는다
        assert ex.rest(path(FLAT, [(2, 0, 6000)]), 0, False, "front", 30) == (1001, True)
        assert ex.rest(path(FLAT, [(2, 6000, 0)]), 0, True, "strict", 30) == (1000, False)
        assert ex.rest(path(FLAT, [(2, 6000, 0)]), 0, True, "back", 30) == (1000, False)
        assert ex.rest(path(FLAT, [(9, 6000, 0)]), 0, True, "front", 30) == (1000, False)     # 거둔 뒤의 것
        some = []
        assert ex.rest(path(FLAT, [(2, 2500, 0)]), 0, True, "front", 30, some) == (1000, False) and some == [2500]      # 일부만 팔린 채 시간이 다 됐다

    def test_undercut_orders_take_the_buying_first(self):
        rows = [(s, 1000, 1001 if s >= 5 else 1003, 0, 1000) for s in range(0, 100, 5)]
        assert ex.rest(path(rows, [(k, 9000, 0) for k in range(1, 9)]), 0, True, "front", 30) == (1000, False)

    def test_price_passing_ours_fills_every_way(self):
        up = [(0, 1000, 1003, 0, 1000), (5, 1000, 1003, 500, 1004)] + [(s, 1000, 1003, 0, 1000) for s in range(10, 60, 5)]
        assert ex.rest(path(up), 0, True, "back", 30) == (1003, True) and ex.rest(path(up), 0, True, "strict", 30) == (1002, True)
        at = [(0, 1000, 1003, 0, 1000), (5, 1000, 1003, 500, 1003)] + up[2:]
        assert ex.rest(path(at), 0, True, "back", 30) == (1000, False)      # 우리 값에 나온 체결은 줄 앞사람 것이다
        high = [(0, 1000, 1003, 0, 1000), (5, 1003, 1005, 0, 1000)] + [(s, 1003, 1005, 0, 1000) for s in range(10, 60, 5)]
        assert ex.rest(path(high), 0, True, "back", 30) == (1003, True)
        low = [(0, 1000, 1003, 0, 1000), (5, 997, 1000, 0, 1000)] + [(s, 997, 1000, 0, 1000) for s in range(10, 60, 5)]
        assert ex.rest(path(low), 0, False, "back", 30) == (1000, True) and ex.rest(path(low), 0, True, "front", 30) == (997, False)

    def test_one_tick_spread_waits_at_the_back(self):
        rows = [(s, 1000, 1001, 0, 1000) for s in range(0, 100, 5)]
        assert ex.rest(path(rows, [(k, 9e6, 0) for k in range(1, 9)]), 0, True, "front", 30) == (1000, False)

    def test_gap_after_waiting_is_unknown(self):
        assert ex.rest(path(FLAT[:3] + [(200, 1000, 1003, 0, 1000)]), 0, True, "front", 30) is None
        assert ex.rest(path(FLAT[:3]), 0, True, "front", 30) is None

    def test_resting_profit_order_from_the_start(self):
        rows = [(0, 1000, 1001, 0, 1000), (5, 1005, 1006, 0, 1005), (10, 1011, 1012, 0, 1011), (15, 1012, 1013, 0, 1012), (20, 989, 990, 0, 989), (14400, 989, 990, 0, 989)]
        p = path(rows)
        won = ex.net(1012, 1000)                                  # 1%·수수료 → 1011.01 → 칸에 맞춰 1012
        assert ex.ahead(p, 1000, (20, "stop", ex.net(989, 1000)), 1.0, False, False) == about(won) and won > 1.0
        assert ex.ahead(p, 1000, (10, "turn", 0.9), 1.0, False, True) == about(0.9)      # 꺾임이 먼저
        assert ex.ahead(p, 1000, (20, "stop", ex.net(989, 1000)), 2.0, False, False) == about(ex.net(989, 1000))
        near = path([(0, 1000, 1001, 0, 1000), (5, 1010, 1012, 900, 1012), (10, 989, 990, 0, 989)])
        assert ex.ahead(near, 1000, (10, "stop", -1.2), 1.0, True, False) == about(won)          # 닿으면
        assert ex.ahead(near, 1000, (10, "stop", -1.2), 1.0, False, False) == about(ex.net(989, 1000))      # 뚫려야


if __name__ == "__main__":
    unittest.main()
