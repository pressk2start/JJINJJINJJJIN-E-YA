"""살 때 이미 힘이 빠지고 있었나(live_flow_2027-01/flow.py): 글(plan.md)을 따로 다시 쓴 느린 셈과 같나, 판단한 뒤의 것을 쓰지 않나, 진짜 차이는 찾고 없는 차이는 만들지 않나."""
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
try:
    import flow
except ImportError:                                                 # numpy 가 없는 곳
    flow = None


def slow(ticks, bins, sec):
    """plan.md 의 '표시 둘' 과 참고 5 · 6 을 그대로 옮긴 셈 → (함께, 효율 저하, 불균형 약화, OFI 전환, 지지력 약화)."""
    seen, buy, won = [x for x in ticks if x[0] <= sec], {b[0]: b[1] for b in bins}, {b[0]: b[1] + b[2] for b in bins}
    usual = sum(won.get(k, 0) for k in range(-360, 0)) / 30.0

    def piece(end):
        total = 0
        for k in range(end - 1, end - 61, -1):
            total += won.get(k, 0)
            if total >= usual:
                return min(k, end - 3)
        return end - 60

    def price(k):
        got = [x for x in seen if (k - 2) * 5 < x[0] <= k * 5 + 1]
        return (got[-1][1] + got[-1][2]) / 2 if got else None
    end = int(sec // 5)
    a = piece(end)
    b = piece(a)
    bought = [sum(buy.get(k, 0) for k in range(lo, hi)) for lo, hi in ((b, a), (a, end))]
    p0, p1, p2 = price(b), price(a), (seen[-1][1] + seen[-1][2]) / 2 if seen and seen[-1][0] > sec - 10 else None
    if None in (p0, p1, p2):
        tired = None
    elif p1 - p0 <= 1e-7:
        tired = 0
    elif min(bought) < usual / 10 * (1 - 1e-9):
        tired = None
    else:
        tired = int((p2 - p1) / bought[1] <= 0.5 * (p1 - p0) / bought[0] + 1e-15)
    quotes, last = [], None
    for x in seen:
        if len(x) > 11 and None not in x[9:12] and (last is None or x[11] != last[11]):
            e = 0.0
            if last:
                e += x[9] if x[1] >= last[1] else 0
                e -= last[9] if x[1] <= last[1] else 0
                e -= x[10] if x[2] <= last[2] else 0
                e += last[10] if x[2] >= last[2] else 0
            quotes.append((x[0], x[9] / (x[9] + x[10]), x[9], e))
            last = x
    old, new = [[q for q in quotes if lo < q[0] <= hi] for lo, hi in ((b * 5, a * 5), (a * 5, sec))]
    lean = flip = bare = None
    if len(old) >= 3 and len(new) >= 3:
        (q0, s0, e0), (q1, s1, e1) = ([sum(q[i] for q in part) / len(part) for i in (1, 2, 3)] for part in (old, new))
        lean, flip, bare = int(q0 - q1 >= 0.2 - 1e-9 and q1 < 0.5 - 1e-9), int(e0 > 0 > e1), int(s1 <= s0 / 2 * (1 + 1e-9))
    return 0 if tired == 0 or lean == 0 else None if tired is None or lean is None else 1, tired, lean, flip, bare


def sized(r, lines):
    """만든 줄들 끝에 1호가 잔량 둘과 호가 시각을 붙인다: 가끔 시각이 앞과 같고(그때는 잔량도 같다), 가끔 못 읽었다."""
    out, state, old = [], 0.0, None
    for text in lines:
        x = json.loads(text)
        if isinstance(x, list):
            state = max(-3, min(3, state + r.gauss(0, 0.9)))
            if old is None or r.random() > 0.15:
                old = [round(100 * 2.718 ** state, 3), round(100 * 2.718 ** -state, 3), round(x[0] - r.random(), 3)]
            x = x[:9] + (old if r.random() < 0.97 else [None, None, None])
        out.append(json.dumps(x) + "\n")
    return out


@unittest.skipIf(flow is None, "numpy 가 없다")
class Signs(unittest.TestCase):
    def eye(self, prices, sizes, buys=(5, 5), same=False):
        """평소 1분 60 이 거래되는 종목: 두 토막은 저마다 1분이다. prices = (2분 전, 1분 전, 지금), sizes = 토막마다의 (매수, 매도) 1호가 잔량."""
        bins = [[k, 5, 0, 1, 0] for k in range(-360, -24)] + [[k, buys[k >= -12], 5 - buys[k >= -12], 1, 1] for k in range(-24, 0)]
        rows = []
        for sec in range(-600, 1, 5):
            px = prices[0] if sec <= -120 else prices[1] if sec <= -60 else prices[2]
            bid, ask = sizes[sec > -60]
            rows.append([float(sec), px - 0.05, px + 0.05, 1, 1, 1, 1, 0, None, bid, ask, -600.0 if same else float(sec)])
        return flow.Eye(flow.ot.Tape(bins, True)).see(rows, 0.0)

    def test_less_rise_for_the_same_buying(self):
        even = ((1, 1), (1, 1))
        for prices, want in (((100, 101, 101.4), 1), ((100, 101, 101.6), 0), ((100, 101, 100.5), 1), ((101, 100, 100), 0)):
            self.assertEqual(self.eye(prices, even)[flow.TIRED], want, prices)
        self.assertEqual(self.eye((100, 101, 101.4), even, (5, 2))[flow.TIRED], 0)      # 반도 안 되는 돈으로 오른 것이면 덜 오른 것이 아니다
        self.assertIsNone(self.eye((100, 101, 101.4), even, (5, 0))[flow.TIRED])        # 산 것이 거의 없으면 모른다

    def test_the_first_level_leans_the_other_way(self):
        for sizes, want in ((((8, 2), (4, 6)), 1), (((8, 2), (55, 45)), 0), (((6, 4), (45, 55)), 0), (((2, 8), (8, 2)), 0)):
            self.assertEqual(self.eye((100, 101, 101.4), sizes)[flow.LEAN], want, sizes)
        f = self.eye((100, 101, 101.4), ((8, 2), (4, 6)))
        self.assertEqual((f[flow.BOTH], f[flow.BARE]), (1, 1))
        self.assertEqual(self.eye((100, 101, 101.6), ((8, 2), (4, 6)))[flow.BOTH], 0)

    def test_an_unchanged_quote_is_not_a_new_one(self):
        f = self.eye((100, 101, 101.4), ((8, 2), (4, 6)), same=True)
        self.assertEqual([f[k] for k in flow.SIGNS], [None, 1, None, None, None])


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
            cls.told[oid] = sized(r, tc.raw(s["head"], s["body"])), s["bins"]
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

    @staticmethod
    def ticks(lines):
        return [x for x in map(json.loads, lines) if isinstance(x, list)]

    def test_the_signs_are_the_ones_in_the_text(self):
        seen = []
        for i, r in self.got.items():
            lines, bins = self.told[i]
            want = slow([x for x in self.ticks(lines) if x[0] <= 0], bins, 0.0)
            self.assertEqual(tuple(r["x"][k] for k in flow.SIGNS), want, i)
            seen.append(want)
        self.assertGreater(len(seen), 15)
        for j in (1, 2, 3, 4):
            self.assertTrue({0, 1} <= {w[j] for w in seen}, j)              # 켜진 것과 꺼진 것이 정말 들어 있었다

    def test_the_early_sale_is_the_first_reading_with_both(self):
        sold = [0, 0]
        for i, r in list(self.got.items())[:14]:
            lines, bins = self.told[i]
            ticks, head, end, want = self.ticks(lines), json.loads(lines[0])["head"], r["y"]["out"]["base"][0], [None, None]
            for x in ticks:
                if 0 < x[0] < end:
                    over = int(x[1] >= head["entry"] * 1.002 * (1 - 1e-9))
                    if want[over] is None and slow(ticks, bins, x[0])[0] == 1:
                        want[over] = [x[0], round(100.0 * (x[1] * (1 - 0.0005) / head["paid"] - 1), 4)]
            self.assertEqual([s and s[:2] for s in r["sells"]], want, i)
            sold = [a + bool(b) for a, b in zip(sold, want)]
        self.assertGreater(min(sold), 0)

    def test_nothing_after_the_decision_is_used(self):
        for i in list(self.got)[:12]:
            lines, bins = self.told[i]
            changed = []
            for text in lines:
                x = json.loads(text)
                if isinstance(x, list) and x[0] > 0 and None not in x[9:12]:
                    x[9:12] = [x[10] * 7, x[9] / 3, x[11]]
                changed.append(json.dumps(x) + "\n")
            got = flow.one(self.save("z" + i, changed, [b if b[0] < 0 else [b[0], b[2] * 9, b[1], b[4], b[3]] for b in bins]))[0]
            self.assertEqual(got["x"], self.got[i]["x"])

    def test_a_buy_is_skipped_only_while_both_are_lit(self):
        again = 0
        for i, r in self.got.items():
            first, legs = r["y"]["mine"]
            self.assertEqual(first, int(r["x"][flow.BOTH] != 1))
            if len(legs) and again < 12:
                again += 1
                ticks = self.ticks(self.told[i][0])
                for leg in legs[:2]:
                    self.assertNotEqual(slow(ticks, self.told[i][1], leg[0])[0], 1, i)
        self.assertGreater(again, 3)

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
