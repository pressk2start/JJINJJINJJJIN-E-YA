"""−1% 에 닿은 순간의 모습(live_touch_2027-01/touch.py): 앞날을 보지 않나, 놔둔 것과 판 것의 차이가 맞나, 없는 차이를 만들어 내지 않나."""
import gzip
import json
import os
import random
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "scalp", "pilot"), os.path.join(HERE, "..", "scalp", "research", "reports", "live_touch_2027-01"),
                os.path.join(HERE, "..", "scalp", "research", "reports", "live_peak_2027-01")]
try:
    import numpy as np
    import stops
    import touch
except ImportError:                                                 # numpy 가 없는 곳
    np = None
import ob_cause as oc  # noqa: E402
import ob_paths as op  # noqa: E402
import test_ob_cause as tc  # noqa: E402


def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write(text)


@unittest.skipIf(np is None, "numpy 가 없다")
class Touching(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir, r, cls.told = tempfile.TemporaryDirectory(), random.Random(5), {}
        cls.folder, cls.widths, cls.work = (os.path.join(cls.dir.name, x) for x in ("got", "widths", "work"))
        for _ in range(400):
            s, n = tc.story(r), len(cls.told)
            s["head"].update(id="k%d" % n, t=tc.T + 9000.0 * n, m="KRW-%s" % "ABC"[n % 3], kind="signal", **{"from": 0.0})
            s["head"]["at"].update(btc30=0.5, rank=1, signals=2, value24=3e9)
            lines = tc.raw(s["head"], s["body"])
            one = tc.last(lines, oc.Flow(s["bins"], True))
            if one and op.whole(one) and one["out"]["base"][1] == "stop":
                cls.told["k%d" % n] = lines, s["bins"]
                cls.save(cls.folder, "k%d" % n, lines, s["bins"])
            if len(cls.told) == 6:
                break
        cls.patches = [mock.patch.object(touch.pk, k, v) for k, v in (("FIRST", tc.T), ("SEEN", 300), ("WORKERS", 1))]
        for x in cls.patches:
            x.start()
        with mock.patch.object(op, "RULES", dict(op.RULES)):         # stops.replay 가 손절 값을 갈아 끼운다
            cls.by = {w: {r["id"]: r["y"]["out"]["base"] for r in stops.replay(cls.folder, cls.widths, w)} for w in (1, 1.5, 2)}
        touch.rows(cls.folder, cls.widths, cls.work)
        with open(os.path.join(cls.work, "touch.json"), encoding="utf-8") as f:
            cls.got = {r["id"]: r for r in json.load(f)}

    @classmethod
    def tearDownClass(cls):
        for x in cls.patches:
            x.stop()
        cls.dir.cleanup()

    @staticmethod
    def save(folder, oid, lines, bins):
        put(os.path.join(folder, "paths", "raw", "20261230", oid + ".jsonl.gz"), "".join(lines))
        put(os.path.join(folder, "flow", "20261230", oid + ".json.gz"), json.dumps({"id": oid, "full": True, "bins": bins}))

    def test_every_stop_has_a_row_and_the_gain_is_the_difference_of_the_two_sales(self):
        stopped = {i for i, b in self.by[1].items() if b[1] == "stop"}
        self.assertGreaterEqual(len(stopped), 3)
        self.assertEqual(set(self.got), stopped)
        for i, r in self.got.items():
            self.assertAlmostEqual(r["gain"][0], self.by[1.5][i][2] - self.by[1][i][2])
            self.assertAlmostEqual(r["gain"][1], self.by[2][i][2] - self.by[1][i][2])
            self.assertAlmostEqual(r["t"], r["sig"] + self.by[1][i][0])
            self.assertLessEqual(r["x"]["−1% 를 지나친 폭 %"], 1e-6)
            self.assertAlmostEqual(r["x"]["산 뒤 몇 분"] * 60, self.by[1][i][0], places=1)

    def test_the_coin_is_set_against_the_market_even_when_the_signal_is_off(self):
        """기록의 '이 종목의 30분 변화'(by)는 신호가 켜진 분에만 있다. 꺼져 있어도 적어 둔 호가로 낸다."""
        off = 0
        for i, r in self.got.items():
            (lines, bins), (at, net) = self.told[i], self.by[1][i][::2]
            told = [json.loads(x) for x in lines]
            k = next(n for n, x in enumerate(told) if isinstance(x, list))
            first, touched = told[k], next(x for x in told if isinstance(x, list) and abs(x[0] - at) < 0.05)
            if at - 1800 >= first[0]:
                continue
            long_ago = [at - 1800.0, 50.0, 50.1] + first[3:]           # 30분 앞에 읽은 줄 하나를 앞에 끼운다
            self.save(os.path.join(self.dir.name, "long"), i, lines[:k] + [json.dumps(long_ago) + "\n"] + lines[k:], bins)
            x = touch.one((os.path.join(self.dir.name, "long", "paths", "raw", "20261230", i + ".jsonl.gz"), at, net))
            minutes = [v for v in told if isinstance(v, dict) and "v" in v and v["v"][0] <= at]
            mk = (minutes[-1].get("mk") if minutes else told[0]["head"]["at"].get("mk"))[2]
            self.assertAlmostEqual(x[touch.LONE], 100.0 * ((touched[1] + touched[2]) / 100.1 - 1) - mk)
            off += bool(minutes) and not minutes[-1].get("by")
        self.assertGreater(off, 0)                                     # 신호가 꺼져 있던 것이 정말 들어 있었다

    def test_nothing_after_the_touch_is_used(self):
        for i, r in self.got.items():
            lines, bins = self.told[i]
            at, net = self.by[1][i][0], self.by[1][i][2]
            first = lambda x: x[0] if isinstance(x, list) else x["v"][0] if "v" in x else -1e9      # noqa: E731
            past = [x for x in lines if first(json.loads(x)) <= at + 0.05]
            self.assertLess(len(past), len(lines))
            odd = [b if 5 * (b[0] + 1) <= at else [b[0]] + [7 * v + 1e6 for v in b[1:]] for b in bins]      # 닿은 뒤의 체결을 엉뚱한 것으로
            self.save(os.path.join(self.dir.name, "cut"), i, past, odd)
            path = os.path.join(self.dir.name, "cut", "paths", "raw", "20261230", i + ".jsonl.gz")
            self.assertEqual(json.loads(json.dumps(touch.one((path, at, net)))), r["x"])

    def made(self, effect, seed, n=420):
        """닿은 것 n 개. 값 '가' 의 위 절반이 effect %p 만큼 더 반등한다. 다섯 값은 아무 뜻이 없다."""
        r, out = random.Random(seed), []
        for i in range(n):
            x = {k: r.gauss(0, 1) for k, _way in touch.FIVE}
            x.update({"가": r.gauss(0, 1), "나": r.gauss(0, 1), touch.WEAK: r.randrange(6)})
            up = r.random() < 0.22 + (effect / 2.25 if x["가"] > 0 else 0.0)
            t = touch.pk.FIRST + 4 * 86400.0 * i / n
            out.append({"id": "i%d" % i, "m": "KRW-%d" % r.randrange(40), "sig": t, "t": t + 900, "buy": False, "x": x, "gain": [1.75 if up else -0.5] * 2, "won": [up] * 2})
        return out

    def test_a_real_difference_is_found_and_none_is_made_up(self):
        first = touch.pk.FIRST
        seen = {}
        for effect in (0.9, 0.0):
            hits = 0
            for seed in range(6):
                data = self.made(effect, seed)
                sig = np.array([r["sig"] for r in data])
                y = np.array([r["gain"][0] for r in data])
                got, line, kept = touch.singles(data, y, sig < first + 2.5 * 86400, sig >= first + 2.7 * 86400, times=60, seed=seed)
                self.assertEqual(len(got), 8)
                hits += "가" in kept if effect else bool(kept)
            seen[effect] = hits
        self.assertGreaterEqual(seen[0.9], 5)
        self.assertLessEqual(seen[0.0], 2)

    def test_the_score_turns_each_value_the_way_fixed_before(self):
        data = self.made(0.0, 1, 50)
        for i, r in enumerate(data):
            for k, way in touch.FIVE:
                r["x"][k] = float(way * i)                           # 뒤로 갈수록 다섯 모두 좋아진다
        for k, _way in touch.FIVE[:3]:
            data[0]["x"][k] = None                                   # 셋을 모른다
        s = touch.score(data, np.ones(len(data), bool))
        self.assertTrue(np.isnan(s[0]))
        self.assertTrue((np.diff(s[1:]) > 0).all())

    def test_the_text_comes_out(self):
        work = os.path.join(self.dir.name, "text")
        os.makedirs(work, exist_ok=True)
        touch.pk.write(os.path.join(work, "touch.json"), self.made(0.9, 3))
        text = "\n".join(touch.look(work, touch.pk.FIRST + 2.5 * 86400, touch.pk.FIRST + 2.7 * 86400, times=40))
        self.assertIn("[으뜸]", text)
        self.assertIn("우연의 95% 선", text)


if __name__ == "__main__":
    unittest.main()
