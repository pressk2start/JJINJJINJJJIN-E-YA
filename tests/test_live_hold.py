"""−1% 에 팔고 자리를 비워 두는 셈(scalp/research/reports/live_peak_2027-01/hold.py)."""
import os
import sys

import pytest

np = pytest.importorskip("numpy")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scalp", "research", "reports", "live_peak_2027-01"))
import hold  # noqa: E402

A = np.array([(0, 999), (5, 995), (10, 989), (15, 985), (20, 1004), (25, 1010)], float)
NET = lambda px, entry: 100.0 * (px * 0.9995 / (entry * 1.0005) - 1)      # noqa: E731


def test_early_sells_at_the_first_touch_only_while_held():
    assert hold.early(A, 0, 1000, 25, 0.9) == pytest.approx(NET(989, 1000))
    assert hold.early(A, 0, 1000, 5, 0.9) == 0.9             # 닿기 앞에 팔렸다
    assert hold.early(A, 10, 989, 25, 2.0) == 2.0            # 산 그 읽기는 보지 않고, 985 는 아직 −1% 가 아니다
    assert hold.early(A, 0, 995, 25, 0.9) == pytest.approx(NET(985, 995))


def test_held_changes_only_the_result_not_the_times():
    leg = [0.0, 1000, 25.0, "turn", 0.9, 0.0, 1.0]
    r = {"id": "x", "y": {"out": {"base": [25.0, "turn", 0.9]}, "again": {"base": [[list(leg)], []]}, "pick": {"tight": [1, [[10.0, 989, 25.0, "turn", 2.0, 0.0, 1.0]]]}, "up": [0, [list(leg)]]}}
    got = hold.held(r, 1000, A)["y"]
    assert got["out"]["base"][:2] == [25.0, "turn"] and got["out"]["base"][2] == pytest.approx(NET(989, 1000))
    assert got["again"]["base"][0][0][:4] == leg[:4] and got["again"]["base"][0][0][4] == pytest.approx(NET(989, 1000)) and got["again"]["base"][1] == []
    assert got["pick"]["tight"] == r["y"]["pick"]["tight"] and got["up"][1][0][4] == pytest.approx(NET(989, 1000))
    assert r["y"]["out"]["base"][2] == 0.9                   # 원래 줄은 그대로
