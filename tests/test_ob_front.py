"""살 때 이미 힘이 빠지고 있었나(scalp/pilot/ob_front.py, 기록만): 정해 둔 글(live_flow_2027-01/plan.md)을 따로 다시 쓴 느린 셈과 같나, 판단한 뒤의 것을 쓰지 않나, 아침 글 한 줄이 맞나."""
import json
import os
import random
import re
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
PILOT = os.path.join(HERE, "..", "scalp", "pilot")
sys.path[:0] = [HERE, PILOT]
import ob_cause as oc  # noqa: E402
import ob_front as fr  # noqa: E402
import ob_paths as op  # noqa: E402
import ob_pilot as ob  # noqa: E402
import ob_tide as ot  # noqa: E402
import test_ob_cause as tc  # noqa: E402


# ---------------------------------------------------------------- 따로 쓴 셈
def slow(ticks, bins, sec):
    """plan.md 의 '표시 둘' 과 참고 5 · 6 을 그대로 옮긴 셈 → {표시: 1 · 0 · None}."""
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
    return {"both": 0 if tired == 0 or lean == 0 else None if tired is None or lean is None else 1, "tired": tired, "lean": lean, "flip": flip, "bare": bare}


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


def weak(lines, bins):
    """살 때 두 표시가 함께 켜지도록 사기 앞쪽을 바꾼 것: 앞 1분에는 올랐고, 뒤 1분에는 같은 돈을 사고도 덜 올랐으며 맨 앞 매수 잔량이 줄었다."""
    rows, before = [json.loads(x) for x in lines], []
    for sec in range(-600, 1, 5):
        px, (bid, ask) = 100.0 if sec <= -120 else 101.0 if sec <= -60 else 101.4, (8, 2) if sec <= -60 else (4, 6)
        before.append([float(sec), px - 0.05, px + 0.05, 1, 1, 1, 1, 0, None, bid, ask, float(sec)])
    rest = [x for x in rows[1:] if not (isinstance(x, list) and x[0] <= 0)]
    return [json.dumps(x) + "\n" for x in rows[:1] + before + rest], [[k, 5, 0, 1, 0] for k in range(-360, 0)] + [b for b in bins if b[0] >= 0]


def ticks(lines):
    return [x for x in map(json.loads, lines) if isinstance(x, list)]


def last(lines, bins, full=True):
    got = [r for r in fr.walk(lines, ot.Tape(bins, full)) if r]
    return got[-1] if got else None


def one(i, day=0, both=0, net=-0.3, again=(), tired=0, lean=0, **more):
    """적은 줄 하나. 그런 때 안 사면(skip) 함께 켜진 처음 것만 빠지고 나머지는 같다."""
    legs = [[1200.0 + 60 * j, 100.0, 1230.0 + 60 * j, "stop", x, 0.0, 1.0] for j, x in enumerate(again)]
    return dict({"id": "f%d" % i, "kind": "signal", "m": "KRW-M%d" % (i % 40), "t": fr.FROM + 86400.0 * day + 400.0 * i, "at": {"on": 0}, "sig": {"score": 1.5}, "full": True, "hole": 5.0, "flow": 1, "rest": 1,
                 "x": {"both": both, "tired": tired or both, "lean": lean or both, "flip": 0, "bare": 0}, "out": {"base": [900.0, "stop", net]}, "again": {"base": [legs]}, "buy": {"skip": [int(both != 1), legs]},
                 "sells": [None, None]}, **more)


class Signs(unittest.TestCase):
    def see(self, prices, sizes, buys=(5, 5), same=False, full=True):
        """평소 1분 60 이 거래되는 종목: 두 토막은 저마다 1분이다. prices = (2분 전, 1분 전, 지금), sizes = 토막마다의 (매수, 매도) 1호가 잔량."""
        eye = fr.Eye(ot.Tape([[k, 5, 0, 1, 0] for k in range(-360, -24)] + [[k, buys[k >= -12], 5 - buys[k >= -12], 1, 1] for k in range(-24, 0)], full))
        for sec in range(-600, 1, 5):
            px = prices[0] if sec <= -120 else prices[1] if sec <= -60 else prices[2]
            eye.eat([float(sec), px - 0.05, px + 0.05, 1, 1, 1, 1, 0, None] + list(sizes[sec > -60]) + [-600.0 if same else float(sec)])
        return eye.see(0.0)

    def test_less_rise_for_the_same_buying(self):
        even = ((1, 1), (1, 1))
        for prices, want in (((100, 101, 101.4), 1), ((100, 101, 101.6), 0), ((100, 101, 100.5), 1), ((101, 100, 100), 0)):
            self.assertEqual(self.see(prices, even)["tired"], want, prices)
        self.assertEqual(self.see((100, 101, 101.4), even, (5, 2))["tired"], 0)      # 반도 안 되는 돈으로 오른 것이면 덜 오른 것이 아니다
        self.assertIsNone(self.see((100, 101, 101.4), even, (5, 0))["tired"])        # 산 것이 거의 없으면 모른다

    def test_the_first_level_leans_the_other_way(self):
        for sizes, want in ((((8, 2), (4, 6)), 1), (((8, 2), (55, 45)), 0), (((6, 4), (45, 55)), 0), (((2, 8), (8, 2)), 0)):
            self.assertEqual(self.see((100, 101, 101.4), sizes)["lean"], want, sizes)
        f = self.see((100, 101, 101.4), ((8, 2), (4, 6)))
        self.assertEqual((f["both"], f["bare"]), (1, 1))
        self.assertEqual(self.see((100, 101, 101.6), ((8, 2), (4, 6)))["both"], 0)

    def test_what_it_does_not_know(self):
        want = ((100, 101, 101.4), ((8, 2), (4, 6)))
        self.assertEqual(self.see(*want, same=True), {"both": None, "tired": 1, "lean": None, "flip": None, "bare": None})      # 바뀌지 않은 호가는 새 호가가 아니다
        self.assertEqual(set(self.see(*want, full=False).values()), {None})          # 체결을 다 받지 못했다
        self.assertEqual(set(fr.Eye(ot.Tape([], True)).see(0.0).values()), {None})


class Records(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r, cls.made = random.Random(7), []
        for n in range(40):
            s = tc.story(r)
            s["head"].update(id="k%d" % n, t=fr.FROM + 9000.0 * n, **{"from": 0.0})
            lines, bins = sized(r, tc.raw(s["head"], s["body"])), s["bins"]
            if n % 4 == 0:
                lines, bins = weak(lines, bins)
            cls.made.append((lines, bins, last(lines, bins)))

    def test_the_signs_are_the_ones_in_the_text(self):
        seen = []
        for lines, bins, r in self.made:
            want = slow([x for x in ticks(lines) if x[0] <= 0], bins, 0.0)
            self.assertEqual(r["x"], want, r["id"])
            seen.append(want)
        for k in fr.SIGNS:
            self.assertTrue({0, 1} <= {w[k] for w in seen}, k)                       # 켜진 것과 꺼진 것이 정말 들어 있었다

    def test_what_is_sold_by_the_live_rule_is_the_same_as_everywhere(self):
        for lines, bins, r in self.made:
            tide = [x for x in ot.walk(lines, ot.Tape(bins, True)) if x][-1]
            self.assertEqual((r["out"]["base"], r["again"]["base"][0]), (tide["out"]["base"], tide["again"]["base"][0]))
            self.assertEqual([r[k] for k in ("t", "m", "kind", "at", "sig", "full", "hole", "flow")], [tide[k] for k in ("t", "m", "kind", "at", "sig", "full", "hole", "flow")])

    def test_the_first_reading_with_both_lit(self):
        met = [0, 0]
        for lines, bins, r in self.made[:12]:
            told, head, want = ticks(lines), json.loads(lines[0])["head"], [None, None]
            for x in told:
                if 0 < x[0] < r["out"]["base"][0]:
                    over = int(x[1] >= head["entry"] * 1.002 * (1 - 1e-9))
                    if want[over] is None and slow(told, bins, x[0])["both"] == 1:
                        want[over] = [x[0], round(100.0 * (x[1] * (1 - 0.0005) / head["paid"] - 1), 4)]
            self.assertEqual([s and s[:2] for s in r["sells"]], want, r["id"])
            met = [a + bool(b) for a, b in zip(met, want)]
        self.assertGreater(min(met), 0)

    def test_a_buy_is_skipped_only_while_both_are_lit(self):
        checked = skipped = 0
        for lines, bins, r in self.made:
            first, legs = r["buy"]["skip"]
            self.assertEqual(first, int(r["x"]["both"] != 1))
            skipped += not first
            for leg in legs[:2] if checked < 30 else ():
                checked += 1
                self.assertNotEqual(slow(ticks(lines), bins, leg[0])["both"], 1, r["id"])
        self.assertGreater(min(checked, skipped), 1)
        for lit in (0, None):                                                        # 한 번도 안 켜졌거나 모르면 지금 그대로 산다
            with mock.patch.object(fr.Eye, "see", lambda me, sec: dict.fromkeys(fr.SIGNS, lit)):
                got = [last(lines, bins) for lines, bins, _r in self.made[:6]]
            self.assertEqual([r["buy"]["skip"] for r in got], [[1, r["again"]["base"][0]] for r in got])
            self.assertTrue(any(r["again"]["base"][0] for r in got))

    def test_nothing_after_the_decision_is_used(self):
        for lines, bins, r in self.made[:12]:
            changed = []
            for x in map(json.loads, lines):
                if isinstance(x, list) and x[0] > 0 and None not in x[9:12]:
                    x[9:12] = [x[10] * 7, x[9] / 3, x[11]]
                changed.append(json.dumps(x) + "\n")
            self.assertEqual(last(changed, [b if b[0] < 0 else [b[0], b[2] * 9, b[1], b[4], b[3]] for b in bins])["x"], r["x"])

    def test_lines_of_the_older_recorder_and_broken_ones(self):
        lines, bins, r = self.made[0]
        self.assertIsNone(last([json.dumps(x[:9] if isinstance(x, list) else x) + "\n" for x in map(json.loads, lines)], bins)["x"])      # 1호가 잔량을 적기 앞의 판
        self.assertEqual(last(lines[:40] + ["{깨진", "\n"] + lines[40:], bins), r)
        self.assertEqual((last([], bins), last(lines[1:], bins)), (None, None))
        head = json.loads(lines[0])
        for more, want in (({"skip": 1}, None), ({"from": 7.0}, 7.0)):
            got = last([json.dumps({"head": dict(head["head"], **more)}) + "\n"] + lines[1:], bins)
            self.assertEqual(got and got["lag"], want)                               # 거른 신호는 하지 않고, 늦게 확인된 매수는 표시해 둔다


class Tables(unittest.TestCase):
    NOW = fr.FROM + 40 * 86400

    def told(self, rows, **more):
        x = fr.Front(self.NOW, **more)
        for r in sorted(rows, key=ot.when):
            x.add(r)
        return x

    def test_the_one_line(self):
        rows = [one(i, i // 8, both=int(i % 4 == 0), net=-1.2 if i % 4 == 0 else 0.5 if i % 4 == 1 else -0.3, tired=int(i % 4 == 1)) for i in range(16)] + [one(20, both=None), one(21, x=None)]
        rows[-2]["x"].update(tired=None, lean=0)
        (line,) = self.told(rows).lines()
        for want in ("▶ 살 때 이미 힘이 빠지고 있었나(사도 덜 오르고 맨 앞 매수 잔량도 줄던 때): 1/1 9시부터의 신호 17번 · 뺀 것 1. ", "그런 때 산 4번 이김 0% -1.20% ↔ 아닌 때 12번 이김 33% -0.03% · 모름 1번, 차이 -1.17%p(±",
                     ") — 아직 모른다 | 하나씩: 덜 오름 -0.05%p(8 ↔ 8번, 모름 1) · 잔량 줆 -1.15%p(4 ↔ 13번) | 하루에 지금 그대로 ", "(모두 17번) · 그런 때는 안 사면 ", "(모두 13번)"):
            self.assertIn(want, line.replace("01/01", "1/1"))
        self.assertEqual((self.told([]).lines(), len(self.told([one(0, x=None)]).lines())), ([], 1))

    def test_what_not_buying_then_would_have_done(self):
        x = self.told([one(0, both=1, net=-1.0, again=(0.5,)), one(1, net=0.4)])
        got = [x.line[k, False].done() for k in ("base", "skip")]
        self.assertEqual([(s.n, round(s.up - s.dn, 6)) for s in got], [(3, -0.1), (2, 0.9)])

    def test_it_speaks_only_after_enough_days_and_with_a_clear_difference(self):
        def sure(days, each, gap):
            r = random.Random(3)
            x = self.told([one(1000 * d + i, 0, both=int(i < each), net=-0.3 - gap * (i < each) + r.gauss(0, 0.3), t=fr.FROM + 86400.0 * d + 300.0 * i) for d in range(days) for i in range(4 * each)])
            return op.sure(x.head_line()), "더 나쁘다" in x.lines()[0]
        self.assertEqual([sure(14, 3, 1.0), sure(13, 3, 1.0), sure(14, 2, 1.0), sure(20, 3, 0.0)], [(-1, True), (0, False), (0, False), (0, False)])

    def test_what_is_left_out_is_counted(self):
        rows = [one(0), one(1, blind_until=self.NOW + 1), one(2, full=False), one(3, flow=0), one(4, x=None), one(5, lag=7.0), one(6, t=fr.FROM - 1)]
        x = self.told(rows)
        self.assertEqual((x.n, x.hidden, x.short, x.part, x.late), (1, 1, 1, 2, 1))
        self.assertIn("신호 1번 · 뺀 것 5. ", x.lines()[0])

    def test_the_line_follows_the_others_and_is_written_once(self):
        at = fr.FROM + 3 * 86400
        with tempfile.TemporaryDirectory() as td:
            rows, path = [one(i, i % 2, both=int(i % 3 == 0)) for i in range(9)], os.path.join(td, oc.TEXT)
            want = self.told(rows).lines()
            for order in (rows, rows[::-1] + rows[:2]):                              # 되짚은 것이 뒤에 적혀도, 두 번 적혀도 같다
                with open(os.path.join(td, fr.ROWS), "w", encoding="utf-8") as f:
                    f.writelines(json.dumps(r) + "\n" for r in order)
                ob.save_json(path, {"day": int(at // 86400), "lines": ["앞의 줄"]})
                for _again in range(2):
                    for _ in fr.morning(td, at):
                        pass
                self.assertEqual(op.cause_lines(td, at + 3), ["앞의 줄"] + want)
            os.remove(path)
            for _ in fr.morning(td, at):
                pass
            self.assertEqual(op.cause_lines(td, at + 3), want)                       # 앞의 둘이 못 적었어도 이것은 적는다


class Apart(unittest.TestCase):
    """기록만 한다: 매매 프로그램은 이 파일을 부르지 않고, 이 파일은 주문도 네트워크도 모른다."""

    def text(self, name):
        with open(os.path.join(PILOT, name), encoding="utf-8") as f:
            return f.read()

    def test_the_trading_program_does_not_know_it(self):
        self.assertEqual([name for name in sorted(os.listdir(PILOT)) if name.endswith(".py") and "ob_front" in self.text(name)], ["ob_front.py", "ob_probe.py"])
        self.assertEqual(set(re.findall(r"^\s*(?:import|from) (\w+)", self.text("ob_front.py"), re.M)), {"bisect", "math", "os", "sys", "ob_tide"})
        self.assertNotRegex(self.text("ob_front.py"), r"urlopen|requests|http|Authorization|create_order|ob\.fetch")

    def test_the_rules_were_fixed_before_the_records_were_opened(self):
        self.assertEqual((fr.WEAKER, fr.UNDER, fr.EACH, fr.THIN, ot.LESS, ot.SOME, ot.SHORT, ot.LONG), (0.2, 0.5, 3, 0.5, 0.5, 0.1, 3, 60))
        self.assertEqual((op.since_text(fr.FROM), op.MIN_DAYS, op.MIN_EACH, op.WIDE), ("01/01 9시", 14, 30, 3))


if __name__ == "__main__":
    unittest.main()
