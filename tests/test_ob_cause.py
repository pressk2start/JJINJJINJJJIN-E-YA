# -*- coding: utf-8 -*-
"""ob_cause(떨어진 까닭까지 보고 손절했으면) 검사 — '지금 그대로' 가 ob_paths 의 답과 같은가, 내려앉음 · 표시 다섯 · 다시 사기가 따로 쓴 셈과 같은가, 모르는 것과 앞날을 쓰지 않는가,
빼야 할 것을 빼고 세는가, 나눠 셈해도 같은가, 받은 파일만으로 같은 표가 다시 나오는가, 매매 프로그램과 떨어져 있는가."""
import bisect
import collections
import gzip
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PILOT = os.path.join(HERE, "..", "scalp", "pilot")
sys.path.insert(0, PILOT)
sys.path.insert(0, HERE)
import ob_cause as oc  # noqa: E402
import ob_paths as op  # noqa: E402
import ob_probe as pb  # noqa: E402
import test_ob_paths as tp  # noqa: E402

T = oc.CAUSE_FROM + 3600.0
NAMES = ("bid", "ask", "hit", "low", "lone")


def raw(head, body):
    """→ raw 파일의 줄들."""
    return [json.dumps(x) + "\n" for x in [{"head": head}] + body]


def last(lines, flow):
    got = [r for r in oc.walk(lines, flow) if r]
    return got[-1] if got else None


# ---------------------------------------------------------------- 따로 쓴 셈
def signs_by_hand(ticks, went, fine, bins, full, at, bought):
    """표시 다섯을 처음부터 끝까지 놓고 센 것 → {이름: [켜졌나(None = 모른다), 값]}. ticks = [(초, 매수, 매도, 매수 잔량, 매도 잔량)], went = [(초, 견줄 종목들의 %)](견줄 종목이 없으면 None),
    fine = 그것이 1분마다의 것인가, bought = (산 초, 잔량을 보는 끝, 매수, 매도)."""
    t0, cut, bb0, ba0 = bought

    def span(lo, hi, i):
        return [x[i] for x in ticks[bisect.bisect_right(ticks, (lo, 1e18)):bisect.bisect_right(ticks, (hi, 1e18))]]

    def avg(xs):
        return sum(xs) / len(xs) if len(xs) > 5 else None

    def money(lo, hi, i):
        return sum(b[i] for b in bins if lo <= b[0] < hi)

    def others(t):
        """그때 아는 마지막 것. 1분마다의 것이면 75초까지만 믿는다."""
        if went is None:
            return None
        sec, x = [x for x in [(0.0, 0.0)] + went if x[0] <= max(t, 0.0) and x[1] is not None][-1]
        return None if fine and t - sec > 75 else x
    out = {}
    for name, i, ok in (("bid", 3, lambda x: x <= 0.8), ("ask", 4, lambda x: x >= 1.25)):
        a, b = avg(span(at - 60, at, i)), avg(span(cut - 60, cut, i))
        out[name] = [None, None] if a is None or b is None else [ok(round(a / b, 3)), round(a / b, 3)]
    done, first = int(at // 5), int(t0 // 5)
    buy, sell, usual = money(done - 12, done, 1), money(done - 12, done, 2), money(first - 360, first, 2) / 30
    out["hit"] = [None if not full else sell >= 2 * buy and sell > usual, [buy, sell, round(usual)]]
    a, b, c = (span(at - 60 * k, at - 60 * k + 60, 1) for k in (3, 2, 1))
    out["low"] = [None if min(len(a), len(b), len(c)) < 6 else all(max(p) > max(q) and min(p) > min(q) for p, q in ((a, b), (b, c))), None]
    now, then = others(at), others(t0)
    (bb,), (ba,) = span(at - 0.001, at, 1), span(at - 0.001, at, 2)
    gap = None if now is None or then is None else round(100 * ((bb + ba) / (bb0 + ba0) - (100 + now) / (100 + then)), 4)
    out["lone"] = [None if gap is None else gap <= -0.5, gap]
    return out


def by_hand(s, need, fresh, seen):
    """처음 산 것부터 끝까지 → [[산 초, 산 값, 판 초, 까닭, 순이익 %, 켜진 초, 점수], …]. 지금의 법으로 언제 팔리는지는 tests/test_ob_paths.py 의 by_hand 가 센다. s = story, seen = 본 표시들을 센다."""
    head, ticks, minutes, restarts = s["head"], s["ticks"], s["minutes"], s["restarts"]
    out, live, px = [], [x for x in ticks if x[0] > head["from"]], {x[0]: x for x in ticks}

    def leg(sec, entry, paid, bb0, ba0, cut, run, score):
        later = [x for x in live if x[0] > sec]
        cold = max([x for x in restarts if x <= sec], default=None)
        heard = [(at - sec, on, sc) for at, on, sc, _late in minutes if cold is None or at >= cold]
        end = tp.by_hand("s10", op.RULES["s10"][1], entry, [(x[0] - sec, x[1]) for x in later], heard, None if out else head["t_on"], [x - sec for x in restarts if x > sec])
        end = (round(sec + end[0], 2), end[1], end[2]) if end else (later[-1][0], "end", later[-1][1]) if later else (sec, "end", px[sec][1])
        since, before = None, cut
        for x in later if need is not None else ():
            down = 100 * (1 - x[1] / entry) >= 0.5 - 1e-7 and x[1] < bb0 and x[2] < ba0
            since = None if not down else x[0] if since is None or x[0] - before > 20 else since
            before = x[0]
            if x[0] >= end[0] and end[1] != "end":
                break
            if since is not None and x[0] - since >= 14:
                got = signs_by_hand(ticks, s["went"], s["fine"], s["bins"], s["full"], x[0], (sec, cut, bb0, ba0))
                for k, (on, _value) in got.items():
                    seen[k, on] += 1
                if sum(on is True for on, _value in got.values()) >= need:
                    end = x[0], "cause", x[1]
                    break
        net = round(100 * (end[2] * 0.9995 / paid - 1), 4)
        out.append([sec, entry, end[0], end[1], net, run, score])
        return (end[0] if end[1] != "end" else 1e9), net
    sold, net = leg(0.0, head["entry"], head["paid"], head["bb"], head["ba"], head["from"], None, None)
    lost = sold if net <= 0 else None
    for sec, lit, score, late in minutes:
        if sec < sold or sec >= 14400 or not lit or late or sec not in px or 200 * (px[sec][2] - px[sec][1]) / (px[sec][2] + px[sec][1]) > 0.5:
            continue
        cold = max([x for x in restarts if x <= sec], default=None)
        known = [m for m in minutes if m[0] <= sec and (cold is None or m[0] >= cold)]
        dark = [i for i, m in enumerate(known) if not m[1]]
        on = head["at"]["on"]
        run = known[dark[-1] + 1][0] if dark else known[0][0] if on is None or cold is not None else round(head["from"] - on, 2)
        if fresh and lost is not None and run < lost:
            continue
        ask = px[sec][2]
        sold, net = leg(sec, ask, ask * 1.0005, px[sec][1], ask, sec, run, round(score, 4))
        lost = sold if net <= 0 else lost
    return out


def story(r):
    """아무렇게나 만든 4시간."""
    step, at = r.choice((5.0, 5.0, 5.01, 10.0, 20.0)), r.choice((0.0, 0.0, 1.4))      # 10초마다면 1분에 꼭 여섯 번 읽는다(그보다 적으면 모른다)
    head = {"id": "x%d" % r.randrange(10 ** 9), "kind": r.choice(("buy", "signal")), "m": "KRW-A", "t": T, "from": at, "entry": 100.0, "paid": r.choice((100.05, 100.09)), "bb": 99.9, "ba": 100.0, "ver": "v",
            "sig": {"score": 1.5}, "t_on": at if r.random() < 0.8 else None, "x": None, "late": "", "late4": "", "at": {"on": r.choice((0, 0, 60, None)), "mk": [None, 0.0, 0.0, 50.0]}, "by": [0.1, 0, 0.0]}
    if head["t_on"] is None:
        head["at"]["on"] = None
    near, per_minute = r.random() < 0.9, r.random() < 0.7    # 12/30 앞의 판이 적은 것에는 1분마다의 값이 없다
    if near:
        head.update(mid=99.95, rest={"KRW-B": 10.0, "KRW-C": 20.0, "KRW-D": 5.0})
    body, ticks, minutes, went, restarts, bins, told = [{"cuts": tp.CUTS}], [], [], [], [], {}, set()
    bb, state, wall, asks, others, sec, next_min = 99.9, 0.3, 0.0, 0.0, 0.0, -400.0 + at, 60.0
    drift, lean = r.choice((-0.004, 0.0, -0.001)), r.choice((0.0, -0.012, 0.01))
    while sec < 14420:
        state = max(-1.0, min(1.0, state + r.gauss(0, 0.12)))
        wall, asks, others = 0.97 * wall + r.gauss(lean if sec > 0 else 0, 0.06), 0.97 * asks + r.gauss(-lean if sec > 0 else 0, 0.06), others + r.gauss(0, 0.02) * step / 5
        bb = round(max(60.0, bb + drift * step / 5 + r.choice((0.0, 0.0, 0.0, 0.1, -0.1, 0.1, -0.1, 0.2, -0.2))), 1)
        if sec > 0 and sec >= next_min:
            next_min += 60.0
            lit, late, known, sure = state > 0.2, r.random() < 0.1, r.random() < 0.95, r.random() < 0.9
            v = [round(sec, 2), int(lit), 1, 5, round(0.7 + state, 5), 0.5, 0.5, 0.5] if known else [round(sec, 2)]
            x = {"v": v, "mk": [None, 0.0, 0.0, 50.0]}
            if late:
                x["late"] = 1
            if lit and known:
                x["by"] = [0.1, 0, 0.0]
            if near and per_minute:
                x["rest"] = round(others, 4) if sure else None
                went.append((round(sec, 2), x["rest"]))
            body.append(x)
            if known:
                minutes.append((round(sec, 2), int(lit), v[4], late))
            h = next((h for h in op.VS if h <= round(sec / 60) <= h + 1 and h not in told), None)
            if near and h:
                told.add(h)
                body.append({"vs": [h, 0.7, round(others + 9.0 * per_minute, 4), 50.0, 3]})      # 1분마다의 것이 있으면 이것은 쓰지 않는다
                if not per_minute:
                    went.append((round(sec, 2), round(others, 4)))
        if r.random() < 0.985:                               # 가끔 못 읽는다
            ba = round(bb + r.choice((0.1, 0.1, 0.1, 0.2, 0.4, 0.6)), 1)
            x = [round(sec, 2), bb, ba, round(100 * 2.718 ** wall, 3), round(100 * 2.718 ** asks, 3), 5.0, 5.0, 100, bb]
            body.append(x)
            if not ticks or ticks[-1][0] < 14400:            # 4시간을 처음 넘긴 줄까지만 본다
                ticks.append(tuple(x[:5]))
        if r.random() < 0.002:
            sec += 45.0                                      # 잠깐 끊겼다
        if sec > 60 and r.random() < 0.0006:
            restarts.append(round(sec + 1.0, 2))             # 그 읽기를 다 적은 뒤에 다시 띄웠다
            body.append({"restart": 1})
        if r.random() < 0.9:
            bins[int(sec // 5)] = [r.choice((0, 100, 300, 1000)), r.choice((0, 200, 500, 3000))]
        sec = round(sec + step, 2)
    for k in range(-360, -80):
        bins.setdefault(k, [r.choice((0, 100, 300)), r.choice((0, 100, 300))])
    return {"head": head, "body": body, "bins": [[k] + v + [1, 1, 0, 0] for k, v in sorted(bins.items())], "full": r.random() < 0.9, "ticks": ticks, "minutes": minutes,
            "went": went if near else None, "fine": near and per_minute, "restarts": restarts}


class SameAnswers(unittest.TestCase):
    def test_against_a_separate_calculation(self):
        r, seen, rows = random.Random(30), collections.Counter(), collections.Counter()
        for n in range(28):
            s = story(r)
            row, trace = last(raw(s["head"], s["body"]), oc.Flow(s["bins"], s["full"])), op.Trace(dict(s["head"], again=1))
            for x in s["body"]:
                trace.feed(x)
            now = trace.row()
            self.assertEqual((row["out"]["base"], row["again"]["base"]), (now["out"]["s10"], [now["again"]["s10"][0], now["buy"]["fresh"][1]]), n)      # '지금 그대로' 는 ob_paths 가 낸 것 그대로다
            self.assertEqual((row["full"], row["hole"], row["flow"], row["rest"]), (now["full"], now["hole"], int(s["full"]), int(s["fine"])), n)
            for name, need in (("base", None), ("cut", 0), ("cause", 3)):
                for fresh in (0, 1):
                    want = by_hand(s, need, fresh, seen if name == "cause" else collections.Counter())
                    self.assertEqual([[0.0, 100.0] + row["out"][name] + [None, None]] + row["again"][name][fresh], want, (n, name, fresh))
                    rows[name, "다시 산 것"] += len(want) - 1
                    rows[name, "까닭으로 판 것"] += sum(x[3] == "cause" for x in want)
                    rows[name, "까닭으로 판 뒤 다시 산 것"] += any(x[3] == "cause" for x in want[:-1])
            if row["out"]["cut"][1] == "cause":              # 처음 내려앉은 때의 모습
                sec, saw = row["saw"]
                self.assertEqual({k: [None if v[0] is None else bool(v[0]), v[1]] for k, v in saw.items()}, signs_by_hand(s["ticks"], s["went"], s["fine"], s["bins"], s["full"], sec, (0.0, s["head"]["from"], 99.9, 100.0)), n)
                self.assertEqual((tuple(saw), sec), (NAMES, row["out"]["cut"][0]))
                rows["saw"] += 1
            else:
                self.assertIsNone(row["saw"])
            for k in ("cut", "cause"):
                self.assertEqual(row["after"].get(k), max((trace.pct(x[1]) for x in s["ticks"] if x[0] >= row["out"][k][0]), default=None) if row["out"][k][1] != "end" else None, (n, k))
        for k in NAMES:                                      # 다섯이 저마다 켜지고 꺼지고, 모르는 때도 있었다
            for v in (True, False, None):
                self.assertGreater(seen[k, v], 20, (k, v, dict(seen)))
        for k in ("cut", "cause"):
            for what in ("다시 산 것", "까닭으로 판 것", "까닭으로 판 뒤 다시 산 것"):
                self.assertGreater(rows[k, what], 20, (k, what, dict(rows)))
        self.assertGreater(rows["saw"], 5, dict(rows))
        self.assertGreater(rows["cut", "까닭으로 판 것"], rows["cause", "까닭으로 판 것"])


# ---------------------------------------------------------------- 눈으로 따라갈 수 있는 것들
def made(bb, ba=None, bid=lambda s: 100.0, ask=lambda s: 100.0, rest=lambda s: 0.0, lit=(), until=700.0, flow=lambda s: (100, 100), full=True, skip_at=(), bought=(99.9, 100.0), **head):
    """매수 1호가 bb(초) 등으로 만든 것 → row. lit = 신호가 켜져 있는 분들."""
    body = [{"cuts": tp.CUTS}]
    for i in range(-24, int(until // 5) + 1):
        s = 5.0 * i
        if s > 0 and s % 60 == 0:
            body.append(dict({"v": [s, int(s / 60 in lit), 1, 5, 1.5 if s / 60 in lit else 0.6, 0.5, 0.5, 0.5], "mk": [None, 0.0, 0.0, 50.0]}, **({} if rest is None else {"rest": rest(s)})))
        if not any(lo < s < hi for lo, hi in skip_at):
            body.append([s, bb(s), (ba or (lambda s: round(bb(s) + 0.1, 2)))(s), bid(s), ask(s), 5.0, 5.0, 100, bb(s)])
    h = dict({"id": "h", "kind": "signal", "m": "KRW-A", "t": T, "from": 0.0, "entry": 100.0, "paid": 100.05, "bb": bought[0], "ba": bought[1], "ver": "v", "sig": {"score": 1.5}, "t_on": 0.0, "x": None,
              "late": "", "late4": "", "at": {"on": 0, "mk": [None, 0.0, 0.0, 50.0]}, "by": [0.1, 0, 0.0], "mid": 99.95, "rest": {"KRW-B": 10.0}}, **head)
    return last(raw(h, body), oc.Flow([[k] + list(flow(5.0 * k)) + [1, 1, 0, 0] for k in range(-360, int(until // 5) + 1)], full))


def drop(to, at=300.0):
    return lambda s: to if s >= at else 99.9


class Moments(unittest.TestCase):
    def saw(self, **more):
        return {k: v[0] for k, v in made(drop(99.4), **more)["saw"][1].items()}

    def test_half_a_percent_for_fifteen_seconds_with_both_quotes_down(self):
        self.assertEqual(made(drop(99.5))["out"]["cut"], [315.0, "cause", round(100 * (99.5 * 0.9995 / 100.05 - 1), 4)])
        self.assertEqual(made(drop(99.51))["out"]["cut"][1], "end")                                        # −0.49% 는 아니다
        self.assertEqual(made(drop(99.4), ba=lambda s: 100.0)["out"]["cut"][1], "end")                      # 매도 1호가는 그대로: 사는 쪽만 비어 생긴 틈이다
        self.assertEqual(made(drop(99.4), ba=lambda s: 99.99)["out"]["cut"][0], 315.0)
        self.assertEqual(made(lambda s: 99.5, ba=lambda s: 99.8, bought=(99.5, 100.0))["out"]["cut"][1], "end")      # 살 때 매수 1호가가 이미 거기였다
        self.assertEqual(made(lambda s: 99.4, ba=lambda s: 99.8, bought=(99.5, 100.0))["out"]["cut"][0], 20.0)
        self.assertEqual(made(lambda s: 99.4 if 300 <= s < 315 or s >= 400 else 99.9)["out"]["cut"][0], 415.0)      # 10초 만에 돌아온 것은 세지 않는다
        self.assertEqual(made(drop(99.4), skip_at=((305, 330),))["out"]["cut"][0], 345.0)                    # 그 사이를 못 읽었으면 다시 센다
        self.assertEqual(made(drop(99.4), skip_at=((300, 320),))["out"]["cut"][0], 320.0)                    # 20초까지는 이어진 것으로 본다

    def test_each_sign_answers_to_its_own_cause(self):
        quiet = dict.fromkeys(NAMES, 0)
        self.assertEqual(self.saw(rest=lambda s: -0.5), quiet)
        for name, more, on in (("bid", dict(bid=lambda s: 80.0 if s > 240 else 100.0), 1), ("bid", dict(bid=lambda s: 81.0 if s > 240 else 100.0), 0),
                               ("bid", dict(bid=lambda s: 10.0 if 300 <= s < 310 else 100.0), 0),            # 10초 만에 다시 찼다
                               ("ask", dict(ask=lambda s: 125.0 if s > 240 else 100.0), 1), ("ask", dict(ask=lambda s: 124.0 if s > 240 else 100.0), 0),
                               ("hit", dict(flow=lambda s: (100, 200) if s >= 250 else (100, 100)), 1), ("hit", dict(flow=lambda s: (100, 199) if s >= 250 else (100, 100)), 0),
                               ("hit", dict(flow=lambda s: (10, 90) if s >= 250 else (100, 100)), 0),         # 산 쪽보다 많지만 평소보다 적다
                               ("hit", dict(flow=lambda s: (100, 9000) if s >= 315 else (100, 100)), 0),      # 아직 끝나지 않은 칸
                               ("hit", dict(full=False), None),
                               ("lone", dict(rest=lambda s: -0.00025), 1), ("lone", dict(rest=lambda s: -0.0005), 0), ("lone", dict(rest=lambda s: 0.1), 1), ("lone", dict(rest=lambda s: None if s >= 240 else 0.1), None), ("lone", dict(rest=lambda s: None if s >= 300 else 0.1), 1)):
            self.assertEqual(self.saw(**dict({"rest": lambda s: -0.5}, **more)), dict(quiet, **{name: on}), (name, on))
        for name, bb, on in (("1분마다 더 낮아졌다", lambda s: 99.9 if s < 140 else 99.8 if s < 200 else 99.7 if s < 260 else 99.4, 1), ("앞의 두 1분은 고점이 같다", lambda s: 99.9 if s < 200 else 99.8 if s < 260 else 99.4, 0),
                             ("앞의 두 1분은 저점이 같다", lambda s: 99.9 if s < 140 else 99.7 if s < 220 else 99.6 if s < 260 else 99.4, 0), ("한 번 뚝 떨어졌다", lambda s: 99.9 if s < 260 else 99.4, 0)):
            sec, saw = made(bb, rest=lambda s: -0.5)["saw"]
            self.assertEqual((sec, {k: v[0] for k, v in saw.items()}), (275.0, dict(quiet, low=on)), name)

    def test_three_signs_sell_and_two_wait_for_the_stop(self):
        thin, thick = dict(bid=lambda s: 70.0 if s > 240 else 100.0), dict(ask=lambda s: 130.0 if s > 240 else 100.0)
        fall = lambda s: 99.9 if s < 300 else 99.4 if s < 500 else 98.9      # noqa: E731
        two, three = made(fall, rest=lambda s: -0.6, **dict(thin, **thick)), made(fall, rest=lambda s: 0.0, **dict(thin, **thick))
        self.assertEqual((two["out"]["cause"][:2], three["out"]["cause"][:2], three["out"]["base"][:2]), ([500.0, "stop"], [315.0, "cause"], [500.0, "stop"]))
        self.assertEqual(two["out"]["cut"], three["out"]["cut"])
        self.assertEqual((two["after"], three["after"]), ({"cut": -0.6, "cause": -1.1}, {"cut": -0.6, "cause": -0.6}))
        late = made(fall, rest=lambda s: 0.0 if s >= 420 else -0.6, **dict(thin, **thick))                    # 셋째가 나중에 켜지면 그때 판다
        self.assertEqual((late["out"]["cause"][:2], late["saw"][0]), ([420.0, "cause"], 315.0))

    def test_the_profit_side_is_left_alone(self):
        got = made(lambda s: 99.9 if s < 60 else 101.0 if s < 400 else 100.6, lit=(), until=700.0)
        self.assertEqual(got["out"], {k: [400.0, "turn", round(100 * (100.6 * 0.9995 / 100.05 - 1), 4)] for k in oc.WAYS})
        self.assertIsNone(got["saw"])

    def test_after_a_sale_the_lit_signal_is_bought_again_and_judged_from_there(self):
        fall = lambda s: 99.9 if s < 300 else 99.4 if s < 420 else 98.9      # noqa: E731
        got = made(fall, lit=(1, 2, 3, 4, 5, 6, 7, 8, 9, 10))
        self.assertEqual(got["out"]["cut"][:2], [315.0, "cause"])
        (again, last_one), only_new = got["again"]["cut"]
        self.assertEqual(again[:4] + again[5:], [360.0, 99.5, 435.0, "cause", 0.0, 1.5])                      # 99.5 에 다시 사서 98.9(−0.6%)에 내려앉은 채 15초
        self.assertEqual((last_one[0], last_one[3], only_new), (480.0, "end", []))                            # 한 번도 꺼지지 않은 신호다

    def test_nothing_after_the_moment_is_used(self):
        """그때 뒤의 줄과 체결을 다 바꿔도 그때의 답은 같다."""
        r, n = random.Random(8), 0
        while n < 12:
            s = story(r)
            row = last(raw(s["head"], s["body"]), oc.Flow(s["bins"], s["full"]))
            if not row["saw"]:
                continue
            n, sec = n + 1, row["saw"][0]
            now = max(i for i, x in enumerate(s["body"]) if isinstance(x, list) and x[0] <= sec)
            cut = last(raw(s["head"], s["body"][:now + 1]), oc.Flow([b if 5 * b[0] + 5 <= sec else [b[0], 1e9, 9e9] for b in s["bins"]], s["full"]))
            self.assertEqual((cut["saw"], cut["out"]["cut"]), (row["saw"], row["out"]["cut"]))
            if row["out"]["cause"][1] == "cause" and row["out"]["cause"][0] == sec:
                self.assertEqual(cut["out"]["cause"], row["out"]["cause"])

    def test_signals_that_were_filtered_out_are_not_followed(self):
        self.assertIsNotNone(made(drop(99.4)))
        for skip in (1, 2):
            self.assertIsNone(made(drop(99.4), skip=skip))
        self.assertIsNone(last(["{\"v\": [1]}\n", "부서진 줄\n"], oc.Flow([], True)))
        self.assertIsNone(last([], oc.Flow([], True)))
        s = story(random.Random(1))
        self.assertIsNone(last(raw(s["head"], [x for x in s["body"] if isinstance(x, list) and x[0] <= 0]), oc.Flow([], True)))      # 산 뒤에 읽은 것이 없다

    def test_a_broken_line_is_passed_over_and_the_work_comes_in_small_pieces(self):
        s = story(random.Random(3))
        lines, flow = raw(s["head"], s["body"]), oc.Flow(s["bins"], s["full"])
        steps = [x is None for x in oc.walk(lines[:900] + ["[905.0, 99.\n"] + lines[900:], flow)]
        self.assertEqual(last(lines[:900] + ["[905.0, 99.\n"] + lines[900:], flow), last(lines, flow))
        self.assertEqual((steps[-1], sum(steps) >= len(lines) // 50 - 1), (False, True))                      # 쉰 줄마다 한 번 놓아준다(부르는 쪽이 사이사이 호가를 읽는다)
        self.assertEqual(oc.BIN, pb.FLOW_BIN)


# ---------------------------------------------------------------- 표
def one(i, day=0, kind="signal", base=-1.2, cut=None, cause=None, signs=(), after=-0.3, **more):
    """cause.jsonl 의 한 줄. cut · cause = 먼저 팔았을 때의 순이익 %(None = 지금처럼)."""
    saw = [100.0, {k: [int(k in signs), None] for k in NAMES}] if cut is not None else None
    out = {k: [200.0, "stop", base] if x is None else [100.0, "cause", x] for k, x in (("base", None), ("cut", cut), ("cause", cause))}
    return dict({"id": "r%d" % i, "kind": kind, "m": "KRW-%d" % i, "t": T + 86400.0 * day + 600.0 * i, "at": {"on": 0}, "sig": {"score": 1.0}, "full": True, "hole": 5.0, "flow": 1, "rest": 1,
                 "out": out, "again": {k: [[], []] for k in oc.WAYS}, "saw": saw, "after": {"cut": after, "cause": after}}, **more)


class Tables(unittest.TestCase):
    def table(self, rows, now=T + 40 * 86400, **more):
        sums = oc.Table(now, **more)
        for r in rows:
            sums.add(r)
        return sums

    def test_what_is_counted(self):
        rows = [one(0), one(1, cut=-0.7), one(2, t=oc.CAUSE_FROM - 1.0, cut=-0.7), one(3, blind_until=T + 99 * 86400, cut=-0.7), one(4, full=False), one(5, hole=200.0), one(6, flow=0), one(7, rest=0, cut=-0.7), one(8, kind="buy")]
        sums = self.table(rows)
        self.assertEqual((sums.n, sums.hidden, sums.short, sums.part, sums.kinds), (3, 1, 2, 2, [1, 2]))
        self.assertIn("신호 3번 가운데 −0.5% 밑에 15초 내려앉은 것 1번 · 1/14 까지 빼 둔 것 1 · 끝까지 못 본 것 2 · 체결이나 다른 종목의 값이 모자라 뺀 것 2", sums.lines()[0])
        self.assertIn("(산 것 1 · 안 산 신호 2)", sums.lines(True)[0])
        before = self.table(rows, since=op.START, until=oc.CAUSE_FROM, loose=True)
        self.assertEqual((before.n, len(before.piles["모두", ][0])), (1, 1))
        self.assertEqual(self.table(rows, loose=True).n, 4)
        self.assertEqual(self.table([]).lines(), [])
        self.assertEqual(len(self.table([rows[3]]).lines()), 1)                                             # 셀 것이 없으면 왜 없는지만
        now_on, said, early = oc.report([one(0), one(2, t=oc.CAUSE_FROM - 1.0, rest=0)], T + 40 * 86400).partition("\n\n(참고 — ")
        self.assertEqual((now_on.count("의 신호 1번(산 것 0 · 안 산 신호 1)"), early.count("의 신호 1번(산 것 0 · 안 산 신호 1)")), (1, 1))      # 앞의 것은 다른 종목의 값이 1분마다 없어도 참고로 낸다

    def test_the_numbers(self):
        rows = [one(0, cut=-0.7, signs=("bid",)), one(1, cut=-0.6, signs=("bid", "ask"), base=0.4), one(2, cut=-0.8, cause=-0.8, signs=("bid", "ask", "hit"), after=0.5),
                one(3, 1, cut=-0.7, cause=-0.9, signs=("ask", "hit", "low", "lone"), base=0.3, after=0.1), one(4, 1, cut=-0.7, cause=-1.1, signs=())]
        for i in (1, 3):                                     # 지금처럼 두면 꺾임에 팔렸을 것
            rows[i]["out"]["base"][1] = "turn"
        rows[4]["saw"][1]["lone"] = [None, None]                                                            # 모르는 것은 켜진 쪽에도 아닌 쪽에도 넣지 않는다
        sums, text, table = self.table(rows), "\n".join(self.table(rows).lines()), "\n".join(self.table(rows).lines(True))
        self.assertIn("모두 -0.12(5 · 60%) · 무너진 표시 0 ~ 1개 +0.50(2 · 100%) · 2개 -1.00(1 · 0%) · 3개 이상 -0.30(2 · 50%)", text)
        self.assertIn("  매수벽이 줄고 안 차오름: 켜졌을 때 -0.03(3 · 67%) ↔ 아닐 때 -0.25(2 · 50%)\n", table)
        self.assertIn("  혼자 더 내림: 켜졌을 때 -1.00(1 · 0%) ↔ 아닐 때 -0.03(3 · 67%)\n", table)
        self.assertEqual((text.count("\n"), len([x for x in table.split("\n") if "켜졌을 때" in x])), (3, 5))      # 아침 글은 넉 줄이다
        self.assertIn(": 12/30 16시부터의 신호 5번", text)    # 세기 시작한 때가 아니라 센 것 가운데 가장 먼저 산 때
        c = sums.head_line()                                 # 표시 셋으로 먼저 판 셋: +0.4 · −1.2 · +0.1
        self.assertAlmostEqual(c[0], (0.4 - 1.2 + 0.1) / 3)
        self.assertEqual((c[2:], sums.back), ((2, 3), [3, 1]))
        self.assertIn("으뜸 '표시 셋 이상이면 판다': 먼저 판 3번, 한 번에 " + op.verdict(c) + " · 그 뒤 산 값 +0.2% 위로 돌아온 것 1", text)
        for k, x in (("base", (-1.2 + 0.4 - 1.2 + 0.3 - 1.2) / 2), ("cut", (-0.7 - 0.6 - 0.8 - 0.7 - 0.7) / 2), ("cause", (-1.2 + 0.4 - 0.8 - 0.9 - 1.1) / 2)):
            self.assertIn("%s %s(5번)" % (oc.WAYS[k], op.won(x)), text)
        self.assertIsNone(self.table(rows[:2]).head_line())

    def test_the_words_need_fourteen_days_thirty_sales_and_three_errors(self):
        good = [one(20 * d + i, d, cut=-0.7, cause=-0.7, signs=NAMES[:3], base=-1.2 if (i + d) % 9 else -0.9) for d in range(14) for i in range(3)]
        self.assertIn("더 낫다", self.table(good).lines()[-1])
        self.assertNotIn("더 낫다", self.table([r for r in good if r["t"] < T + 12.5 * 86400]).lines()[-1])
        self.assertNotIn("더 낫다", self.table([one(20 * d, d, cut=-0.7, cause=-0.7, signs=NAMES[:3]) for d in range(14)]).lines()[-1])
        bad = [dict(r, out=dict(r["out"], base=[9.0, "turn", 0.4])) for r in good]
        self.assertIn("더 나쁘다", self.table([dict(r, out=dict(r["out"], cause=[8.0, "cause", -0.7 - 0.01 * (i % 7)])) for i, r in enumerate(bad)]).lines()[-1])


# ---------------------------------------------------------------- 파일
class Files(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def write(self, rows, more=""):
        with open(os.path.join(self.dir.name, oc.ROWS), "w", encoding="utf-8") as f:
            f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows) + more)

    def run_it(self, *args):
        got = subprocess.run([sys.executable, os.path.join(PILOT, "ob_cause.py")] + list(args), capture_output=True, text=True, encoding="utf-8")
        return got.returncode, got.stdout + got.stderr

    def test_the_morning_lines(self):
        rows = [one(i, cut=-0.7, signs=("bid",)) for i in range(4)]
        self.write(rows + rows[:2], "쓰다 만 줄")
        at = (T // 86400 + 1) * 86400
        steps = sum(1 for _ in oc.morning(self.dir.name, at))
        with open(os.path.join(self.dir.name, oc.TEXT), encoding="utf-8") as f:
            got = json.load(f)
        want = oc.Table(at)
        for r in rows:
            want.add(r)
        self.assertEqual((steps, got), (7, {"day": int(at // 86400), "lines": want.lines()}))                # 줄마다 쉰다. 같은 번호는 한 번만 센다
        self.assertEqual(op.cause_lines(self.dir.name, at + 3.0), want.lines())
        for x in oc.morning(os.path.join(self.dir.name), at + 30 * 86400):                                   # 아침 글이 세는 날들보다 앞의 것은 세지 않는다
            self.assertIsNone(x)
        self.assertEqual(op.cause_lines(self.dir.name, at + 30 * 86400), [])

    def test_received_files_give_the_same_rows(self):
        r, rows = random.Random(5), []
        for n in range(5):
            s = story(r)
            s["head"].update(id="b%d" % n, t=T + 5000.0 * n - (86400.0 if n == 4 else 0))
            for name, x in (("paths/raw/20261230/b%d.jsonl.gz" % n, "".join(raw(s["head"], s["body"]))), ("flow/20261230/b%d.json.gz" % n, json.dumps({"id": "b%d" % n, "full": s["full"], "bins": s["bins"]}))):
                path = os.path.join(self.dir.name, name)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                if n != 3 or "flow" not in name:             # 체결이 없는 것은 셈할 수 없다
                    with gzip.open(path, "wt", encoding="utf-8") as f:
                        f.write(x)
            if n != 3:
                rows.append(last(raw(s["head"], s["body"]), oc.Flow(s["bins"], s["full"])))
        got = oc.recount(os.path.join(self.dir.name, "paths"), os.path.join(self.dir.name, "flow"))
        self.assertEqual(got, sorted(rows, key=lambda x: x["t"]))
        code, text = self.run_it("--paths", os.path.join(self.dir.name, "paths"), "--flow", os.path.join(self.dir.name, "flow"))
        self.assertEqual((code, text.rstrip("\n")), (0, oc.report(got, T + 40 * 86400)))
        self.assertIn("(참고 — 12/30 15시 앞에 산 것", text)
        self.write(rows)
        self.assertEqual(self.run_it("--dir", self.dir.name), (0, oc.report(rows, T + 40 * 86400) + "\n"))
        self.assertEqual(self.run_it("--paths", self.dir.name)[0], 2)

    def test_nothing_yet(self):
        code, text = self.run_it("--dir", os.path.join(self.dir.name, "없는 폴더"))
        self.assertEqual((code, text), (0, "12/30 15시부터 산 것 가운데 다 본 것이 아직 없다\n"))


class Apart(unittest.TestCase):
    """기록만 한다: 매매 프로그램은 이 파일을 부르지 않고, 이 파일은 주문도 네트워크도 모른다."""

    def text(self, name):
        with open(os.path.join(PILOT, name), encoding="utf-8") as f:
            return f.read()

    def test_the_trading_program_does_not_know_it(self):
        for name in ("ob_live.py", "ob_pilot.py", "ob_ready.py"):
            self.assertNotIn("ob_cause", self.text(name), name)
        self.assertEqual([name for name in sorted(os.listdir(PILOT)) if name.endswith(".py") and re.search(r"(?:import|from) ob_cause", self.text(name))], ["ob_probe.py"])
        used = set(re.findall(r"^\s*(?:import|from) (\w+)", self.text("ob_cause.py"), re.M))
        self.assertEqual(used - {"argparse", "bisect", "gzip", "json", "os", "sys", "time", "collections"}, {"ob_paths"})
        self.assertNotRegex(self.text("ob_cause.py"), r"urlopen|requests|http|Authorization|create_order|ob\.fetch")

    def test_the_rules_were_fixed_before_the_first_signal_counted(self):
        self.assertEqual((oc.DROP, oc.HOLD, oc.NEED, oc.WIN, oc.THIN, oc.THICK, oc.HIT, oc.LONE), (0.005, 15, 3, 60, 0.8, 1.25, 2.0, -0.5))
        self.assertEqual(op.since_text(oc.CAUSE_FROM), "12/30 15시")
        self.assertEqual((oc.WAYS.keys(), oc.SIGNS.keys()), (oc.NEEDS.keys(), dict.fromkeys(NAMES).keys()))


if __name__ == "__main__":
    unittest.main()
