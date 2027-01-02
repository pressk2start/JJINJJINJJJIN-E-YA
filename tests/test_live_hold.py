"""−1% 에 팔고 자리를 비워 두는 셈(scalp/research/reports/live_peak_2027-01/hold.py)."""
import os
import sys
import unittest

try:
    import numpy as np
except ImportError:
    raise unittest.SkipTest("numpy 가 없다")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scalp", "research", "reports", "live_peak_2027-01"))
import hold  # noqa: E402
from test_live_exit import about  # noqa: E402

A = np.array([(0, 999), (5, 995), (10, 989), (15, 985), (20, 1004), (25, 1010)], float)
NET = lambda px, entry: 100.0 * (px * 0.9995 / (entry * 1.0005) - 1)      # noqa: E731


def signal(name, t, score, end, net, more=()):
    return {"id": name, "m": name, "t": float(t), "at": {"on": 0.0}, "lag": 0.0, "sig": {"score": score},
            "y": {"out": {"base": [float(end), "stop", net]}, "again": {"base": [[list(g) for g in more], []]}}}


class Hold(unittest.TestCase):
    def test_early_sells_at_the_first_touch_only_while_held(self):
        assert hold.early(A, 0, 1000, 25, 0.9) == about(NET(989, 1000))
        assert hold.early(A, 0, 1000, 5, 0.9) == 0.9             # 닿기 앞에 팔렸다
        assert hold.early(A, 10, 989, 25, 2.0) == 2.0            # 산 그 읽기는 보지 않고, 985 는 아직 −1% 가 아니다
        assert hold.early(A, 0, 995, 25, 0.9) == about(NET(985, 995))

    def test_held_changes_only_the_result_not_the_times(self):
        leg = [0.0, 1000, 25.0, "turn", 0.9, 0.0, 1.0]
        r = {"id": "x", "y": {"out": {"base": [25.0, "turn", 0.9]}, "again": {"base": [[list(leg)], []]}, "pick": {"tight": [1, [[10.0, 989, 25.0, "turn", 2.0, 0.0, 1.0]]]}, "up": [0, [list(leg)]]}}
        got = hold.held(r, 1000, A)["y"]
        assert got["out"]["base"][:2] == [25.0, "turn"] and got["out"]["base"][2] == about(NET(989, 1000))
        assert got["again"]["base"][0][0][:4] == leg[:4] and got["again"]["base"][0][0][4] == about(NET(989, 1000)) and got["again"]["base"][1] == []
        assert got["pick"]["tight"] == r["y"]["pick"]["tight"] and got["up"][1][0][4] == about(NET(989, 1000))
        assert r["y"]["out"]["base"][2] == 0.9                   # 원래 줄은 그대로

    def test_back_is_when_the_money_returns_not_when_the_slot_frees(self):
        r = {"y": {"out": {"base": [25.0, "turn", 0.9]}, "again": {"base": [[[10.0, 989, 25.0, "turn", 2.0, 0.0, 1.0]], []]}}}
        assert hold.back(r, 1000, A) == [10.0, 25.0]             # 처음 것은 −1% 에 닿은 때, 다시 산 것은 닿지 않아 판 때

    def test_money_from_a_stop_buys_again_even_if_the_slot_is_kept_empty(self):
        """제3세션 1/1 밤: 자리는 셋인데 돈은 두 번 살 것뿐이면, 자리만 비워 두는 것으로는 덜 사지 않는다."""
        rows = [signal("A", 60, 3.0, 3600, -1.28), signal("B", 120, 2.0, 3600, -1.28), signal("C", 600, 1.0, 900, -1.28)]
        soon = {"A": [300.0], "B": [3600.0], "C": [900.0]}
        lost = 6003 * -0.0128
        assert hold.purse(rows, 12100) == (2, about(2 * lost))                        # 자리와 돈을 함께 비워 두면 C 는 못 산다
        assert hold.purse(rows, 12100, soon) == (3, about(3 * lost))                  # 자리만: A 의 돈이 돌아와 C 를 산다
        assert hold.purse(rows, 12100, soon, slots=2)[0] == 2                                 # 자리도 둘뿐이면 막힌다
        assert hold.purse(rows, 12080, soon)[0] == 2                                          # 잃은 만큼 모자라면(6,013원이 안 되면) 못 산다
        assert hold.purse(rows, 6012)[0] == 0 and hold.purse(rows, 1e9)[0] == 3

    def test_purse_with_endless_money_is_the_slot_line(self):
        import random
        dice, rows = random.Random(7), []
        for i in range(300):
            t, end = 60.0 * dice.randrange(3000), dice.choice((240.0, 1800.0, 5400.0))
            more = [(end + 60.0, 1, end + 900.0, "turn", dice.uniform(-1, 1), 0.0, dice.random())] if dice.random() < 0.5 else []
            rows.append(dict(signal("S%d" % i, t, dice.random(), end, dice.uniform(-1, 1), more), m="M%d" % dice.randrange(12)))
        rows.sort(key=lambda r: (r["t"], r["id"]))
        for slots in (1, 2, 3):
            s, by = hold.stops.chained(rows, "base", slots)
            n, won = hold.purse(rows, 1e9, slots=slots)
            assert n == s.n and abs(won - sum(by) * hold.NEED / (100 * hold.op.WON)) <= 0.5


if __name__ == "__main__":
    unittest.main()
