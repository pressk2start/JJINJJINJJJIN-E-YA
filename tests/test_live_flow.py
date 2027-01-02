"""살 때 이미 힘이 빠지고 있었나(live_flow_2027-01/flow.py): 서버가 날마다 세는 것과 같나, 진짜 차이는 찾고 없는 차이는 만들지 않나. 표시의 셈은 tests/test_ob_front.py 가 본다."""
import gzip
import json
import os
import random
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "scalp", "pilot"), os.path.join(HERE, "..", "scalp", "research", "reports", "live_flow_2027-01")]
import test_ob_cause as tc  # noqa: E402
import test_ob_front as tf  # noqa: E402
try:
    import flow
except ImportError:                                                 # numpy 가 없는 곳
    flow = None


@unittest.skipIf(flow is None, "numpy 가 없다")
class Records(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir, r, cls.told = tempfile.TemporaryDirectory(), random.Random(11), {}
        cls.patches = [mock.patch.object(flow, "FROM", tc.T)] + [mock.patch.object(flow.pk, k, v) for k, v in (("FIRST", tc.T), ("SEEN", 300))]
        for x in cls.patches:
            x.start()
        for n in range(60):
            s, oid = tc.story(r), "k%d" % n
            s["head"].update(id=oid, t=tc.T + 9000.0 * n, m="KRW-A", kind="signal", **{"from": 0.0})
            cls.told[oid] = tf.sized(r, tc.raw(s["head"], s["body"])), s["bins"]
            if n % 4 == 0:
                cls.told[oid] = tf.weak(*cls.told[oid])
        cls.got = {i: flow.one(cls.save(i, *x))[0] for i, x in cls.told.items()}
        cls.got = {i: x for i, x in cls.got.items() if x}

    @classmethod
    def tearDownClass(cls):
        for x in cls.patches:
            x.stop()
        cls.dir.cleanup()

    @classmethod
    def save(cls, oid, lines, bins):
        paths = [os.path.join(cls.dir.name, *x) for x in (("paths", "raw", "20270101", oid + ".jsonl.gz"), ("flow", "20270101", oid + ".json.gz"))]
        for path, text in zip(paths, ("".join(lines), json.dumps({"id": oid, "full": True, "bins": bins}))):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with gzip.open(path, "wt", encoding="utf-8") as f:
                f.write(text)
        return paths[0]

    def test_the_server_says_the_same(self):
        """서버가 날마다 세는 것(ob_front.py)은 기록을 먹이는 틀이 다르다. 그 셈이 글(plan.md)과 같은지는 tests/test_ob_front.py 가 느린 셈으로 본다."""
        lit = [0, 0, 0]
        for i, r in self.got.items():
            s = tf.last(*self.told[i])
            self.assertEqual((r["x"], r["sells"], r["y"]["mine"]), (s["x"], s["sells"], s["buy"]["skip"]), i)
            self.assertEqual((r["y"]["out"]["base"], r["y"]["again"]["base"][0]), (s["out"]["base"], s["again"]["base"][0]), i)
            lit = [a + bool(b) for a, b in zip(lit, [r["x"]["both"]] + r["sells"])]
        self.assertGreater(min(lit + [len(self.got) - 15]), 2)              # 살 때 켜진 것 · 산 뒤 밑에서 · 위에서 켜진 것이 정말 들어 있었다

    def test_what_is_left_out_is_said(self):
        oid, (lines, bins) = next(iter(self.told.items()))
        bare = [json.dumps(x[:9] if isinstance(x, list) else x) + "\n" for x in map(json.loads, lines)]
        self.assertEqual(flow.one(self.save("bare", bare, bins)), (None, "1호가 잔량이 없음"))
        with mock.patch.object(flow, "FROM", tc.T + 1e9):
            self.assertEqual(flow.one(self.save(oid, lines, bins)), (None, "1/1 09:00 앞"))


@unittest.skipIf(flow is None, "numpy 가 없다")
class Told(unittest.TestCase):
    def text(self, effect, seed, days=20):
        r, out = random.Random(seed), []
        for n in range(days * 40):
            both = int(r.random() < 0.15)
            net = r.gauss(-0.3 + effect * both, 1.2)
            sec, t = 600.0, flow.FROM + 86400.0 * days * n / (days * 40)
            x = dict.fromkeys(flow.SIGNS, both)
            out.append({"id": "i%d" % n, "kind": "signal", "m": "KRW-%d" % (n % 50), "t": t, "at": {"on": 0}, "sig": {"score": 1.5}, "x": x, "sells": [[60.0, -0.4, 1], None],
                        "y": {"out": {"base": [sec, "stop", net]}, "again": {"base": [[], []]}, "pick": None, "mine": [1 - both, []]}})
        with tempfile.TemporaryDirectory() as work:
            flow.pk.write(os.path.join(work, "flow.json"), {"rows": out, "lost": {}})
            return "\n".join(flow.look(work))

    def test_a_real_loss_is_reported_and_asked_about(self):
        text = self.text(-1.5, 1)
        self.assertIn("사용자에게 묻는다", text)
        self.assertIn("함께: 켜짐", text)

    def test_nothing_is_said_too_early_or_from_noise(self):
        self.assertIn("아직 모른다", self.text(-1.5, 1, days=13).split("[으뜸]")[1].split("참고")[0])      # 14일이 안 되었다
        self.assertFalse(any("사용자에게 묻는다" in self.text(0.0, s) for s in range(6)))


if __name__ == "__main__":
    unittest.main()
