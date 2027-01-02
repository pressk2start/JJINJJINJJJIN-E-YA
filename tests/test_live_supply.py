"""물량 출회 가려내기(live_supply_2027-01/supply.py): 정한 방향대로 가르나, 진짜 차이는 찾고 없는 차이는 만들지 않나, 남겨 둔 날을 열지 않나."""
import os
import random
import re
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scalp", "research", "reports", "live_supply_2027-01"))
try:
    import supply
except ImportError:                                                 # numpy 가 없는 곳
    supply = None


@unittest.skipIf(supply is None, "numpy 가 없다")
class Supply(unittest.TestCase):
    def made(self, effect, seed, n=900):
        """물량 출회(네 값이 모두 나쁜 쪽)인 신호는 effect %p 만큼 더 잃는다. 반은 산 쪽 몫이 늘지 않던 것이다."""
        r, out = random.Random(seed), []
        for i in range(n):
            flow = r.random() < 0.5
            x = {k: way * (r.gauss(0.8 if flow else -0.8, 1)) for k, way in supply.FOUR}
            x[supply.GAINS] = r.choice([-5.0, 5.0])
            net = r.gauss(-0.27 if flow else -0.27 - effect, 1.2)
            out.append({"id": "i%d" % i, "m": "KRW-%d" % r.randrange(60), "t": supply.pk.FIRST + 3.99 * 86400 * i / n, "buy": False, "x": x, "net": net, "peak": net})
        return out

    def first(self, data):
        with tempfile.TemporaryDirectory() as work:
            supply.pk.write(os.path.join(work, "supply.json"), data)
            text = supply.look(work)
        line = text[text.index(next(x for x in text if "[으뜸]" in x)) + 1]
        return [float(v) for v in re.search(r"차이 ([+-][\d.]+)%p\(±([\d.]+)\)", line).groups()], "\n".join(text)

    def test_a_real_difference_is_seen_the_right_way_round(self):
        (diff, err), text = self.first(self.made(1.0, 1))
        self.assertGreater(diff, err)
        self.assertIn("뚜렷한 출회", text)

    def test_nothing_is_made_up(self):
        wrong = sum(abs(d) > e for d, e in (self.first(self.made(0.0, s))[0] for s in range(12)))
        self.assertLessEqual(wrong, 3)

    def test_the_days_kept_for_the_other_study_stay_closed(self):
        late = {"id": "a", "m": "KRW-A", "t": supply.SEALED + 1, "kind": "buy", "x": {}, "y": {}}
        with tempfile.TemporaryDirectory() as work, mock.patch.object(supply.pk, "walk", lambda _f: ([late], {})):
            supply.rows("", work)                                       # 값을 꺼내 보지도 않는다(비어 있어도 탈이 없다)
            self.assertEqual(supply.pk.read(os.path.join(work, "supply.json")), [])


if __name__ == "__main__":
    unittest.main()
