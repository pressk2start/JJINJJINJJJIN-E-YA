# -*- coding: utf-8 -*-
"""꼭대기 견주기(scalp/research/reports/live_peak_2027-01/peak.py): 앞날을 보지 않나, 서버의 셈과 같나, 확인하는 날을 열지 않나, 없는 차이를 지어내지 않나. 받은 기록은 쓰지 않는다(모두 지어낸 것)."""
import contextlib
import gzip
import importlib.util
import io
import json
import os
import random
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "scalp", "pilot")]
import ob_cause as oc  # noqa: E402
import ob_live as ol  # noqa: E402
import ob_paths as op  # noqa: E402
import ob_tide as ot  # noqa: E402
import test_ob_cause as tc  # noqa: E402

spec = importlib.util.spec_from_file_location("live_peak", os.path.join(HERE, "..", "scalp", "research", "reports", "live_peak_2027-01", "peak.py"))
peak = importlib.util.module_from_spec(spec)
spec.loader.exec_module(peak)
T = tc.T


def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write(text)


class Stories(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """아무렇게나 만든 신호 여덟: 넷은 찾는 날, 하나는 그 사이, 셋은 확인하는 날."""
        cls.patches = [mock.patch.object(peak, k, v) for k, v in (("FIRST", T), ("FIND_END", T + 21000.0), ("TEST", T + 30000.0), ("SEEN", 300), ("WORKERS", 1), ("TIMES", 5))]
        for x in cls.patches:
            x.start()
        r, cls.stories = random.Random(11), {}
        while len(cls.stories) < 8:
            s, n = tc.story(r), len(cls.stories)
            s["head"].update(id="b%d" % n, t=T + (5000.0 * n if n < 4 else 25000.0 if n == 4 else 30000.0 + 20000.0 * n), m="KRW-%s" % "AB"[n % 2], kind=("buy", "signal")[n % 2], **{"from": 0.0})
            s["head"]["at"].update(btc30=0.5, rank=1, signals=2, value24=3e9)
            s["full"] = True
            one = tc.last(tc.raw(s["head"], s["body"]), oc.Flow(s["bins"], True))
            if op.whole(one) and (n or one["again"]["base"][0]):      # 첫 신호는 다시 산 것이 있는 것으로
                cls.stories["b%d" % n] = s
        cls.dir = tempfile.TemporaryDirectory()
        cls.folder = cls.dir.name
        for oid, s in cls.stories.items():
            cls.save(cls.folder, oid, s["head"], s["body"], s["bins"])

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()
        for x in cls.patches:
            x.stop()

    @staticmethod
    def save(folder, oid, head, body, bins, full=True):
        put(os.path.join(folder, "paths", "raw", "20261230", oid + ".jsonl.gz"), "".join(tc.raw(head, body)))
        put(os.path.join(folder, "flow", "20261230", oid + ".json.gz"), json.dumps({"id": oid, "full": full, "bins": bins}))

    def one(self, folder, oid, formula=None, before=None):
        return peak.one((os.path.join(folder, "paths", "raw", "20261230", oid + ".jsonl.gz"), formula, before))

    def test_the_trades_are_those_of_the_server(self):
        rows = {r["id"]: r for r in peak.walk(self.folder)[0]}
        a, b = ({r["id"]: r for r in x.recount(os.path.join(self.folder, "paths"), os.path.join(self.folder, "flow"))} for x in (oc, ot))
        self.assertEqual(sorted(rows), sorted(self.stories))
        for oid, r in rows.items():
            self.assertEqual({k: r["y"][k] for k in ("out", "again", "pick", "turn", "only", "went", "high")}, {k: a[oid][k] for k in ("out", "again", "pick", "turn", "only", "went", "high")})
            self.assertEqual((r["y"]["up"], r["low5"]), (b[oid]["buy"]["e"], a[oid]["before"]["low5"]))
            self.assertEqual([round(s, 2) for s, _x in r["more"]], [x[0] for x in a[oid]["again"]["base"][0]])
            entry, paid, seen, best = r["y"]["out"], self.stories[oid]["head"]["paid"], self.stories[oid]["ticks"], []
            for x in seen:                                   # 꼭대기를 따로 셈한다: −1% 에 닿기 전까지의 가장 높은 순이익
                if x[0] > 0:
                    best.append(100 * (x[1] * (1 - op.FEE) / paid - 1))
                    if x[1] <= 99.0 + 1e-6:
                        break
            self.assertAlmostEqual(r["y"]["peak"], max(best), 3, (oid, entry))

    def test_the_picture_by_hand(self):
        names, n = ("호가 차이 %", "산 쪽 몫 1분", "산 쪽 몫의 움직임", "1분 거래 ÷ 평소", "값 변화 1분", "매수 15단 변화 1분", "5분 저점 − 앞 5분 저점", "15단 불균형"), 0
        for oid, s in self.stories.items():
            r = self.one(self.folder, oid)[0]
            for sec, x in [[0.0, r["x"]]] + r["more"]:
                seen = [t for t in s["ticks"] if t[0] <= sec]
                share = lambda lo, hi: [sum(b[i] for b in s["bins"] if sec - lo < 5 * b[0] + 5 <= sec - hi + 1e-9 and 5 * b[0] >= 5 * (int(sec // 5) - lo // 5)) for i in (1, 2)]      # noqa: E731
                ago = lambda a: next((t for t in reversed(seen) if t[0] <= sec - a + 1e-6 and t[0] >= sec - a - 30), None)      # noqa: E731
                size = lambda a: [t[3] for t in seen if sec - a - 15 < t[0] - 1e-6 and t[0] <= sec - a + 1e-6]      # noqa: E731
                low = [[t[1] for t in seen if sec - a + 1e-6 < t[0] <= sec - b + 1e-6] for a, b in ((300, 0), (600, 300))]
                end = 5 * int(sec // 5)
                (a, b), (c, d), e = share(60 + sec - end, 0), share(300 + sec - end, 60 + sec - end), sum(share(1800 + sec - end, 0)) / 30.0
                bb, ba, was = seen[-1][1], seen[-1][2], ago(60)
                want = [200 * (ba - bb) / (ba + bb), 100.0 * a / (a + b) if a + b else None, 100.0 * a / (a + b) - 100.0 * c / (c + d) if a + b and c + d else None, (a + b) / e if e else None,
                        100 * ((bb + ba) / (was[1] + was[2]) - 1) if was else None, 100 * (peak.mean(size(0)) / peak.mean(size(60)) - 1) if size(0) and size(60) else None,
                        100 * (min(low[0]) / min(low[1]) - 1) if all(low) else None, (seen[-1][3] - seen[-1][4]) / (seen[-1][3] + seen[-1][4])]
                for name, v in zip(names, want):
                    n += v is not None
                    self.assertEqual(x[name] is None, v is None, (oid, sec, name, x[name], v))
                    if v is not None:
                        self.assertAlmostEqual(x[name], v, 6, (oid, sec, name))
        self.assertGreater(n, 100)

    def test_nothing_after_the_moment_is_used(self):
        """그 뒤의 호가 · 체결 · 1분 줄을 모두 바꿔도 살 때의 모습은 그대로다. 다시 살 때도."""
        s, r = self.stories["b0"], self.one(self.folder, "b0")[0]
        for cut in [0.0] + [sec for sec, _x in r["more"]][:3]:
            body = []
            for x in s["body"]:
                if isinstance(x, list) and x[0] > cut:
                    x = [x[0], x[1] * 1.2, x[2] * 1.3, x[3] * 7, x[4] / 7.0] + x[5:]
                elif isinstance(x, dict) and "v" in x and x["v"][0] > cut:
                    x = dict(x, mk=[1.0, 9.0, 9.0, 99.0], **({"by": [9.0, 1, 9.0]} if "by" in x else {}))
                body.append(x)
            with tempfile.TemporaryDirectory() as td:
                self.save(td, "b0", s["head"], body, [[b[0], b[1] * 5 + 7, b[2] * 3 + 1] + b[3:] if 5 * b[0] + 5 > cut else b for b in s["bins"]])
                other = self.one(td, "b0")[0]
            want, got = ([r["x"]] + [x for sec, x in r["more"] if sec <= cut], [other["x"]] + [x for sec, x in other["more"] if sec <= cut])
            self.assertEqual(got, want, cut)
            self.assertNotEqual(other["y"]["out"], r["y"]["out"]) if not cut else None

    def test_confirming_days_stay_sealed(self):
        with tempfile.TemporaryDirectory() as td, contextlib.redirect_stdout(io.StringIO()) as said:
            peak.main(["rows", self.folder, td])
            find, test, sealed = (peak.read(os.path.join(td, k + ".json")) for k in ("find", "test", "sealed"))
            self.assertEqual(([r["id"] for r in find], [r["id"] for r in test], sorted(sealed)), (["b0", "b1", "b2", "b3"], ["b5", "b6", "b7"], ["b5", "b6", "b7"]))
            self.assertFalse([r["id"] for r in test if "y" in r])
            self.assertEqual(said.getvalue(), "찾는 날 4번 · 확인하는 날 3번 · 그 사이(12/31 05 ~ 09시) 1번 | 뺀 것: 없음\n")
            os.remove(os.path.join(td, "sealed.json"))
            os.remove(os.path.join(td, "test.json"))
            peak.main(["find", self.folder, td])             # 공식은 확인하는 날의 것이 아예 없어도 정해진다
            self.assertEqual(peak.read(os.path.join(td, "formula.json"))["parts"], [])      # 넷으로는 아무것도 찾지 못한다
        self.assertIn("공식: 찾지 못했다", said.getvalue())
        self.assertNotIn("확인하는 날(", said.getvalue())

    def test_what_is_left_out(self):
        s = self.stories["b0"]
        cases = (({"t": T - 1.0}, True, "12/28 09:00 앞"), ({"skip": 1}, True, "급등한 뒤라 거른 신호"), ({"skip": 2}, True, "호가 차이 0.5% 넘음"), ({"m": sorted(ol.BLIND_MARKETS)[0]}, True, "1/14 까지 빼 둔 종목"),
                 ({"from": 5.0}, True, "체결이 늦게 확인된 매수"), ({}, False, "체결을 다 못 받음"), ({"m": sorted(ol.BLIND_MARKETS)[0], "t": peak.HELD_OUT}, True, None))
        with tempfile.TemporaryDirectory() as td:
            for i, (more, full, _why) in enumerate(cases):
                self.save(td, "c%d" % i, dict(s["head"], id="c%d" % i, **more), s["body"], s["bins"], full)
            self.save(td, "c8", dict(s["head"], id="c8"), [x for x in s["body"] if not isinstance(x, list) or x[0] < 9000], s["bins"])
            self.save(td, "c9", dict(s["head"], id="c9"), [x for x in s["body"] if not isinstance(x, list) or x[0] > -200], s["bins"])
            put(os.path.join(td, "paths", "raw", "20261230", "d0.jsonl.gz"), "".join(tc.raw(dict(s["head"], id="d0"), s["body"])))
            got = {oid: self.one(td, oid) for oid in ["c%d" % i for i in range(7)] + ["c8", "c9", "d0"]}
            self.assertEqual([got["c%d" % i][1] for i in range(7)] + [got[k][1] for k in ("c8", "c9", "d0")], [why for _m, _f, why in cases] + ["4시간을 끝까지 못 봄", "산 때까지의 줄이 모자람", "체결 기록이 없음"])
            self.assertEqual([r["id"] for r in peak.walk(td)[0]], ["c6"])

    def test_the_formula_decides_each_purchase(self):
        rows = sorted(peak.walk(self.folder)[0], key=lambda r: r["t"])
        peak.history(rows)
        name = "산 쪽 몫 1분"
        xs = sorted(x[name] for r in rows for x in [r["x"]] + [x for _s, x in r["more"]] if x[name] is not None)
        always, never, real = ({"parts": [(name, 1, xs)], "line": line, "top": line} for line in (-1.0, 2.0, 0.5))
        for r in rows:
            r["x"][name] = xs[0] if r["x"][name] is None else r["x"][name]
        for formula in (always, never, real):
            peak.with_mine(rows, self.folder, formula)
            for r in rows:
                first, legs = r["y"]["mine"]
                if formula is never:
                    self.assertEqual((first, legs), (0, []))
                elif formula is always and all(x[name] is not None for _s, x in r["more"]):
                    self.assertEqual(legs[:1], r["y"]["again"]["base"][0][:1]) if first else None
                else:
                    self.assertIn(first, (0, 1))
        text = "\n".join(peak.tested_text(rows, real, "본보기"))
        self.assertIn("공식이 사라고 한 것 ↔ 사지 말라고 한 것(위 절반만)", text)
        self.assertEqual([k for k in peak.WAYS.values() if k + ": " not in text], [])
        for r in rows:                                       # 줄만 다시 세운 것은 사고판 것이 같고 점수만 다르다
            a, b = peak.deal(r, "base"), peak.deal(r, "base", real)
            self.assertEqual((a[:2] + a[3:6], [x[:1] + x[2:] for x in a[6]]), (b[:2] + b[3:6], [x[:1] + x[2:] for x in b[6]]))
            self.assertEqual(b[2], peak.score(real, r["x"]) or 0.0)
        line = op.Line(3)                                    # 지금 그대로의 하루는 아침 글의 것과 같은 셈이다
        for r in rows:
            line.add(op.brief(dict(r, **{k: r["y"][k] for k in ("out", "again")}), "base", False), r["t"])
        s = line.done()
        self.assertIn("· %.0f번 · 이김 %.0f%% ·" % (s.n / float(len(peak.days_of(rows))), 100.0 * s.won / s.n), peak.simulated(rows, "base"))

    def test_what_happened_before_is_only_what_had_ended(self):
        rows = [{"id": "h%d" % i, "m": m, "t": t, "x": {}, "more": [[60.0, {}]], "y": {"out": {"base": [sec, "stop", net]}}}
                for i, (m, t, sec, net) in enumerate((("A", T, 500.0, -1.2), ("A", T + 400, 50.0, 0.5), ("A", T + 600, 9.0, 0.1), ("B", T + 700, 9.0, 0.1), ("A", T + 86400, 9.0, 0.1)))]
        peak.history(rows)
        # 셋째가 켜질 때는 둘 다 끝나 있다: 바로 앞의 신호(둘째)는 벌었다. 둘째가 켜질 때 첫째는 아직 안 끝났다
        self.assertEqual([tuple(r["x"][k] for k in peak.PAST) for r in rows], [(1, None), (2, None), (3, 0), (1, None), (1, 0)])
        self.assertEqual(rows[2]["more"][0][1], rows[2]["x"])


class Formula(unittest.TestCase):
    def rows(self, effect, seed, n=360):
        """값 여섯은 모두 아무 뜻이 없고, effect 가 있으면 a 가 위 절반일 때만 그만큼 낫다."""
        r, out = random.Random(seed), []
        for i in range(n):
            x = {k: r.random() for k in "abcdef"}
            x["f"] = x["a"] + 0.05 * r.random()              # a 와 거의 같은 값
            out.append({"m": "KRW-%d" % r.randrange(30), "t": T + 86400.0 * (i % 3) + i, "x": x, "y": {"out": {"base": [9.0, "stop", r.gauss(-0.3, 0.9) + effect * (x["a"] > 0.5)]}}})
        return sorted(out, key=lambda q: q["t"])

    def test_a_real_difference_is_found(self):
        got = peak.find(self.rows(0.9, 1), 60)
        self.assertEqual(([(k in "af", way) for k, way, _xs in got["parts"]][0], len({"a", "f"} & {k for k, _w, _x in got["parts"]}) == 1), ((True, 1), True))      # 닮은 둘 가운데 하나만
        self.assertLess(got["rare"], 0.02)
        diff, err, by = got["half"][got["parts"][0][0]].see(peak.np.array([peak.net(r) for r in self.rows(0.9, 1)]))
        self.assertGreater(diff / err, got["strong"])
        self.assertEqual(len(by), 3)
        rows = self.rows(0.9, 2)                             # 다른 기록에서도 사라고 한 쪽이 낫다
        said = [peak.buys(got, r["x"]) for r in rows]
        half = peak.Half(rows, said)
        self.assertGreater(half.see(peak.np.array([peak.net(r) for r in rows]))[0], 0.4)

    def test_nothing_is_made_up(self):
        """아무 뜻이 없는 값들에서 나온 공식은, 뒤섞은 기록에서도 그만큼 나온다고 적힌다."""
        got = [peak.find(self.rows(0.0, seed), 40) for seed in range(10, 18)]
        self.assertEqual([(g["luck"], g["rare"]) for g in got if min(g["luck"], g["rare"]) < 0.02], [])
        self.assertLess(sum(bool(g["parts"]) for g in got), 5)
        self.assertEqual([(g["line"], g["top"]) for g in got if not g["parts"]], [(None, None)] * sum(not g["parts"] for g in got))

    def test_the_text_says_what_may_be_chance(self):
        rows = self.rows(0.9, 1)
        for r in rows:
            r.update(kind="buy")
            r["x"].update({"산 쪽 몫 1분": r["x"]["b"], "산 쪽 몫의 움직임": r["x"]["c"] - 0.5})
            r.update(low5=0.1)
            r["y"].update(pick={"tight": [1, []], "low": [1, []], "both": [1, []], "either": [1, []]}, peak=r["x"]["d"] * 3 - 1, went=[5.0, None] if r["x"]["e"] > 0.5 else [None, 5.0], high={"5": 0.1, "30": 0.2, "60": 0.3, "240": 0.4})
        got = peak.find(rows, 20)
        text = peak.found_text(rows, got)
        said = [x for x in text if x.startswith("공식: ")]
        self.assertEqual(len(said), 1)
        self.assertNotIn("우연일 수 있음", said[0].split(" + ")[0])      # 심어 둔 것은 우연의 선을 넘는다
        self.assertIn("공식: ", " ".join(peak.found_text(rows, dict(got, strong=99.0))))
        self.assertEqual([x.count("우연일 수 있음") for x in peak.found_text(rows, dict(got, strong=99.0)) if x.startswith("공식: ")], [len(got["got"])])
        self.assertTrue([x for x in text if "본전에도 못 감" in x and "모두 360번" in x])

    def test_the_hour_is_korean_time(self):
        rows = [{"t": 1798416000.0 + 3600 * h, "y": {"out": {"base": [1, "stop", v]}, "went": [1.0, None]}} for h, v in ((0, 1.0), (3.9, 3.0), (4, -1.0), (23.9, -2.0), (24, 5.0))]      # 12/28 09:00 KST 부터
        self.assertEqual(peak.hours_text(rows), ["산 시각마다: 09 ~ 13시 +3.00%(3번 · 간 것 100%) · 13 ~ 17시 -1.00%(1번 · 간 것 100%) · 17 ~ 21시 - · 21 ~ 01시 - · 01 ~ 05시 - · 05 ~ 09시 -2.00%(1번 · 간 것 100%)"])

    def test_the_error_counts_a_coin_once_a_day(self):
        """같은 종목의 같은 날 것을 열 번씩 되풀이해도 더 또렷해지지 않는다."""
        rows = self.rows(0.5, 3, 90)
        ten = [q for r in rows for q in [r] * 10]
        up = lambda xs: [int(r["x"]["a"] > 0.5) for r in xs]      # noqa: E731
        a, b = (peak.Half(x, up(x)).see(peak.np.array([peak.net(r) for r in x])) for x in (rows, ten))
        self.assertAlmostEqual(a[0], b[0], 9)
        self.assertAlmostEqual(a[1], b[1], 9)

    def test_models_read_an_answer_only_when_there_is_one(self):
        r = random.Random(4)
        for real in (True, False):
            rows = []
            for i in range(300):
                x = {k: r.random() for k in "abcd"}
                won = (x["a"] + x["b"] > 1) if real else r.random() < 0.5
                rows.append({"m": "KRW-%d" % (i % 20), "t": T + 86400.0 * (i % 3) + i, "x": x, "y": {"went": [5.0, None] if won else [None, 5.0]}})
            got = [float(x.split(" ")[-1 if "동전" in x else 2 if "회귀" in x else 2].split("(")[0]) for x in peak.ceiling(rows)[:2]]
            (self.assertGreater if real else self.assertLess)(min(got) if real else max(got), 0.8 if real else 0.62)


if __name__ == "__main__":
    unittest.main()
