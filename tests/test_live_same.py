"""판 둘에 같은 시세를 넣어 견주는 도구(live_peak_2027-01/same.py)와 시장을 따라간 승률(market.py): 다른 것을 정말 잡나, 앞날을 보지 않나."""
import os
import shutil
import sys
import tempfile
import unittest
from multiprocessing.pool import ThreadPool

try:
    import numpy as np
except ImportError:                                                 # 서버의 파이썬에는 없을 수 있다
    np = None

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "scalp", "research", "reports", "live_peak_2027-01"))
import same  # noqa: E402


class Same(unittest.TestCase):
    def tree(self, work, name, path=None, old=None, new=None):
        """지금 코드를 그대로 옮기고, 한 곳만 바꾼다."""
        root = os.path.join(work, name)
        for f in same.NEED:
            src, dst = os.path.join(ROOT, f), os.path.join(root, f)
            if os.path.isdir(src):
                shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
            else:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy(src, dst)
        if path:
            with open(os.path.join(root, path), encoding="utf-8") as f:
                text = f.read()
            self.assertEqual(text.count(old), 1, old)
            with open(os.path.join(root, path), "w", encoding="utf-8") as f:
                f.write(text.replace(old, new))
        return root

    def test_the_same_code_trades_the_same_and_a_small_change_is_noticed(self):
        with tempfile.TemporaryDirectory() as work:
            roots = [self.tree(work, "now"), self.tree(work, "again"),
                     self.tree(work, "signal", "scalp/pilot/ob_pilot.py", '"tier": 2 if s > hi else', '"tier": 2 if s > hi + 0.05 else'),
                     self.tree(work, "stop", "scalp/pilot/ob_live.py", 'bb <= entry * (1 - p["stop"]) * (1 + TOL)', 'bb <= entry * (1 - p["stop"] - 0.002) * (1 + TOL)')]
            with ThreadPool(4) as pool:
                now, again, signal, stop = pool.map(lambda r: same.run(r, 3, 2, 0.01, r + ".json"), roots, 1)
        self.assertGreater(len(now["orders"]), 10)                   # 사고판 것이 없으면 같다고 말할 것도 없다
        self.assertEqual(same.differ(now, again), (0, 0, False))
        self.assertGreater(same.differ(now, signal)[0], 0)
        self.assertEqual(same.differ(now, stop)[0], 0)               # 신호는 같고
        self.assertGreater(same.differ(now, stop)[1], 0)             # 판 때가 다르다

    def test_differ_counts_what_is_missing_too(self):
        a = {"signals": [1, 2, 3], "orders": [1, 2], "krw": 5.0}
        self.assertEqual(same.differ(a, {"signals": [1, 9], "orders": [1, 2], "krw": 6.0}), (2, 0, True))


@unittest.skipIf(np is None, "numpy 가 없다")
class Market(unittest.TestCase):
    def test_only_minutes_already_closed_are_used(self):
        import market
        t = market.BASE + 60 * 10 + 30                               # 열한째 분(10번)이 한창일 때 판단했다
        k = market.closed([t])
        self.assertEqual(k[0], 9)
        px = np.ones((3, 20))
        px[:, 10:] = 2.0                                             # 그 분에 두 배가 된 것은 아직 모른다
        self.assertEqual(market.moved(px, k - 5, k)[0], 0.0)
        self.assertEqual(market.moved(px, k, k + 5)[0], 100.0)
        self.assertTrue(np.isnan(market.moved(px, k - 15, k)[0]))     # 기록이 없던 때
        self.assertTrue(np.isnan(market.moved(px, k, k + 15)[0]))


if __name__ == "__main__":
    unittest.main()
