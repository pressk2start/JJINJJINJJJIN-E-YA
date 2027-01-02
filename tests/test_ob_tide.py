# -*- coding: utf-8 -*-
"""ob_tide(흐름을 보고 사고팔았으면) 검사 — '지금 그대로' 가 ob_paths 의 답과 같은가, 토막 · 표시 여섯 · A ~ D · 돌아선 분에만 사기가 따로 쓴 셈과 같은가, 사는 쪽이 파는 쪽의 꼭 거울인가,
앞날과 모르는 것을 쓰지 않는가, 적힌 차례에 따라 답이 달라지지 않는가, 빼야 할 것을 빼고 세는가, 받은 파일만으로 같은 표가 다시 나오는가, 매매 프로그램과 떨어져 있는가."""
import bisect
import collections
import gzip
import itertools
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
PILOT = os.path.join(HERE, "..", "scalp", "pilot")
sys.path.insert(0, PILOT)
sys.path.insert(0, HERE)
import ob_cause as oc  # noqa: E402
import ob_paths as op  # noqa: E402
import ob_probe as pb  # noqa: E402
import ob_tide as ot  # noqa: E402
import test_ob_paths as tp  # noqa: E402

T = ot.TIDE_FROM + 3600.0
SIGNS = ("tired", "easy", "dull", "wall", "thin", "flip")
NAMES = SIGNS + ("bare",)                                   # 여섯과, 세지 않고 따로 적기만 하는 하나
WAYS = {"base": "", "a": "a", "b": "b", "c": "c", "d": "abc", "a2": "a", "d2": "abc", "e": "", "f": "abc", "a60": "a", "a30": "a"}


def raw(head, body):
    """→ raw 파일의 줄들."""
    return [json.dumps(x) + "\n" for x in [{"head": head}] + body]


def last(lines, tape):
    got = [r for r in ot.walk(lines, tape) if r]
    return got[-1] if got else None


# ---------------------------------------------------------------- 따로 쓴 셈(값은 0.0001원을 1 로 센 정수라 셈의 끝자리가 없다)
def piece_by_hand(bins, end, clock, usual):
    """end 째 칸 앞에서 한 칸씩 거꾸로 세어, 단위가 찰 때까지(짧아도 셋, 길어도 예순 칸) → 첫 칸. bins = {칸: (산 쪽, 판 쪽, 산 건수, 판 건수)}."""
    if clock == "sec":
        return end - 12
    k, got = end, 0
    while end - k < 60 and (end - k < 3 or got < (usual if clock == "won" else 30)):
        k -= 1
        got += sum(bins.get(k, (0, 0, 0, 0))[:2] if clock == "won" else bins.get(k, (0, 0, 0, 0))[2:])
    return k


def usual_by_hand(bins, sec):
    end = int(sec // 5)
    return sum(sum(bins.get(k, (0, 0))[:2]) for k in range(end - 360, end)) / 30.0


def turned_by_hand(s, sec, i, now, side, usual, clock="won"):
    """i 째 줄이 고점(side 1) · 저점(−1)일 때, now 째 줄까지 읽고 sec 초까지의 체결을 보고 → {표시: True · False · None}."""
    ticks, bins, secs, out = s["ticks"], s["bins"], s["secs"], dict.fromkeys(NAMES)
    at, end = ticks[i][0], int(sec // 5)
    edge = int((at + 2.5) // 5)
    if now - i < 3 or end - edge < 3:
        return out
    mid = lambda x: round((x[1] + x[2]) * 10000)                                             # noqa: E731
    money = lambda lo, hi, buys: s["cum"][0 if buys else 1][hi + 1000] - s["cum"][0 if buys else 1][lo + 1000]      # noqa: E731

    def px(k):
        j = min(now, bisect.bisect_right(secs, 5 * k + 1) - 1)                              # 그 칸이 시작할 때까지 읽은 마지막 줄
        return mid(ticks[j]) if j >= 0 and secs[j] > 5 * k - 10 else None

    def depth(lo, hi, bid):
        xs = [x[3 if bid else 4] for x in ticks[max(0, bisect.bisect_left(secs, lo) - 1):now + 1][:130] if lo < x[0] <= hi]
        return sum(xs) / len(xs) if len(xs) >= 3 and len(xs) >= (hi - lo) / 10 else None
    a, this = piece_by_hand(bins, edge, clock, usual), max(edge, piece_by_hand(bins, end, clock, usual))
    b, up = piece_by_hand(bins, a, clock, usual), side > 0
    if s["full"]:
        rose = None if px(a) is None else side * (mid(ticks[i]) - px(a))                    # 고점을 만든 토막에서 오른 칸 수
        fell, bought, sold = side * (mid(ticks[i]) - mid(ticks[now])), money(a, edge, up), money(edge, end, not up)
        few = lambda x: x == 0 or 10 * x < usual                                            # noqa: E731  (평소 1분어치의 10분의 1도 안 된다)
        if rose is not None and px(b) is not None:
            was, first = side * (px(a) - px(b)), money(b, a, up)
            out["tired"] = False if was <= 0 else None if few(first) or few(bought) else 2 * rose * first <= was * bought
        if not few(bought):
            out["dull"] = money(edge, end, up) >= bought
            if rose is not None and rose > 0:
                out["easy"] = False if fell <= 0 else None if few(sold) else fell * bought >= 2 * rose * sold
        late, against, before = money(this, end, not up), money(this, end, up), money(a, edge, not up)
        if not few(late + against) and not few(bought + before):
            out["flip"] = late >= 2 * against and before < 2 * bought
        out["bare"] = fell > 0 and few(sold)
    low, high = (0.93, 1.08) if ticks[now][0] - at <= 61 else (0.8, 1.25)
    for name, bid in (("wall", not up), ("thin", up)):
        was, new = depth(at - 5 * (edge - a), at, bid), depth(max(at, ticks[now][0] - 5 * (end - this)), ticks[now][0], bid)
        if was and new is not None:
            out[name] = round(new / was, 3) >= high if name == "wall" else round(new / was, 3) <= low
    return out


def on(saw):
    return sum(saw[k] is True for k in SIGNS)


def sure(saw):
    return sum(saw[k] is not None for k in SIGNS)


def rising_by_hand(s, sec, now, seen=None):
    """now 째 줄까지 읽고 sec 초에 사면 흐름이 위로 돌아선 뒤인가: 직전 10분의 가장 싼 매도 1호가를 저점으로."""
    xs = [j for j in range(max(0, now - 200), now + 1) if s["ticks"][j][0] >= s["ticks"][now][0] - 600]
    if not xs:
        return False, dict.fromkeys(NAMES)
    low = min(s["ticks"][j][2] for j in xs)
    i = next(j for j in xs if s["ticks"][j][2] == low)
    saw = turned_by_hand(s, sec, i, now, -1, usual_by_hand(s["bins"], sec))
    for k, x in saw.items() if seen is not None else ():
        seen["살 때", k, x] += 1
    return on(saw) >= 4 and s["ticks"][now][2] > low, saw


def by_hand(s, way, seen, note=None):
    """way 대로 4시간 끝까지 사고판 것들 → [[산 초, 산 값, 판 초, 까닭, 순이익 %, 신호가 켜진 초, 점수], …]. note = 처음 산 것을 지금의 법으로 든 동안 본 것."""
    how, picky, wait, once = WAYS[way], way in "ef", way in ("a2", "d2"), way in ("a60", "a30")
    clock, head, ticks, out = {"a60": "sec", "a30": "n"}.get(way, "won"), s["head"], s["ticks"], []
    minutes, cold = list(s["minutes"]), sorted(s["restarts"])
    t_on = heard = head["t_on"]
    began = None if head["at"]["on"] is None else round(head["from"] - head["at"]["on"], 2)      # 지금 켜져 있는 신호가 켜진 초
    before = [j for j, x in enumerate(ticks) if x[0] <= 0]                                  # 주문을 낸 읽기까지다. 체결이 늦게 확인됐어도(from) 그 사이의 것은 쓰지 않는다
    leg, sold = None, -1e18                                                                 # sold = 새 신호를 기다리면, 판 초
    if not picky or rising_by_hand(s, 0.0, before[-1] if before else -1, seen)[0]:
        leg = dict(sec=0.0, entry=head["entry"], paid=head["paid"], top=0.0, i=None, when=0.0, kept=False, run=None, score=None, usual=usual_by_hand(s["bins"], 0.0))
    for now, x in enumerate(ticks):
        sec, bb, ba = x[:3]
        if sec <= head["from"]:
            continue
        sig = None
        while cold and cold[0] <= sec:
            cold.pop(0)
            t_on = heard = began = None
        while minutes and minutes[0][0] <= sec:
            at, lit, score, late = minutes.pop(0)
            heard, t_on = at, at if lit else None
            began = None if not lit else at if began is None else began
            sig = (score, began) if lit and not late and at == sec and 200 * (ba - bb) / (ba + bb) <= 0.5 + 1e-9 else None
        if leg:
            if bb > leg["top"]:
                leg.update(top=bb, i=now, when=sec, kept=False)
            up, down, strong, why = 100 * (bb / leg["entry"] - 1), 100 * (1 - bb / leg["top"]), t_on is not None and sec - t_on <= 300, None
            if up <= -1 + 1e-7:
                why = "stop"
            elif sec - leg["sec"] >= 14400:
                why = "time"
            else:
                turn = up >= 0.2 - 1e-7 and not strong and (down >= 0.3 - 1e-7 or ("c" not in how and sec - leg["when"] >= 600 and up >= 0.5 - 1e-7))
                if not turn and leg["kept"] and (down >= 0.6 - 1e-7 or up < 0.2 - 1e-7):
                    why = "late"
                elif turn or (up >= 0.2 - 1e-7 and bb < leg["top"]):
                    saw = turned_by_hand(s, sec, leg["i"], now, 1, leg["usual"], clock)
                    for k, v in saw.items():
                        seen[clock, k, v] += 1
                    if turn:
                        alive = "b" in how and on(saw) <= 1 and sure(saw) >= 5 and down < 0.6 - 1e-7
                        why, leg["kept"] = (None, True) if alive else ("turn", leg["kept"])
                    elif "a" in how and on(saw) >= 4:
                        why = "flow"
                    if way == "base" and not out:
                        if turn:
                            note["ended"] = [on(saw), sure(saw), int(down < 0.3 - 1e-7)]
                        for j in list(map(str, range(2, on(saw) + 1))) + ["bare"] * (saw["bare"] is True) if not turn else ():
                            note["tries"].setdefault(j, [sec, round(100 * (bb * 0.9995 / leg["paid"] - 1), 4), int(strong)])
                    if way == "a" and why == "flow" and not out:
                        note["broke"] = [sec, saw, int(strong), round(100 * (leg["top"] * 0.9995 / leg["paid"] - 1), 4)]
            if why:
                if way == "base" and not out:
                    note["peak"] = round(100 * (leg["top"] * 0.9995 / leg["paid"] - 1), 4)
                out.append([leg["sec"], leg["entry"], sec, why, round(100 * (bb * 0.9995 / leg["paid"] - 1), 4), leg["run"], leg["score"]])
                leg, sold = None, sec if wait and why == "flow" else -1e18
        if sig and leg is None and sec < 14400 and sig[1] >= sold and not (once and out) and (not picky or rising_by_hand(s, sec, now, seen)[0]):
            leg = dict(sec=sec, entry=ba, paid=ba * 1.0005, top=0.0, i=None, when=sec, kept=False, run=sig[1], score=round(sig[0], 4), usual=usual_by_hand(s["bins"], sec))
    if leg:
        if way == "base" and not out:
            note["peak"] = round(100 * (leg["top"] * 0.9995 / leg["paid"] - 1), 4)
        out.append([leg["sec"], leg["entry"], sec, "end", round(100 * (bb * 0.9995 / leg["paid"] - 1), 4), leg["run"], leg["score"]])
    return out


def story(r):
    """아무렇게나 만든 4시간. ticks = [(초, 매수 1호가, 매도 1호가, 매수 잔량, 매도 잔량)](사기 앞의 것도), minutes = [(초, 신호, 점수, 거른 분인가)]."""
    step, at, shake = r.choice((5.0, 5.0, 5.01, 10.0)), r.choice((0.0, 0.0, 1.4)), r.choice(((0.0,), (-0.3, 0.0, 0.0, 0.3)))      # shake = 읽는 때가 이만큼씩 어긋난다
    head = {"id": "x%d" % r.randrange(10 ** 9), "kind": r.choice(("buy", "signal")), "m": "KRW-A", "t": T, "from": at, "entry": 100.0, "paid": r.choice((100.05, 100.09)), "bb": 99.9, "ba": 100.0, "ver": "v",
            "sig": {"score": 1.5}, "t_on": at if r.random() < 0.8 else None, "x": None, "late": "", "late4": "", "at": {"on": r.choice((0, 0, 60, None)), "mk": [None, 0.0, 0.0, 50.0]}, "by": [0.1, 0, 0.0], "mid": 99.95, "rest": {"KRW-B": 10.0}}
    if head["t_on"] is None:
        head["at"]["on"] = None
    body, ticks, minutes, restarts, bins = [{"cuts": tp.CUTS}], [], [], [], {}
    bb, state, wall, asks, lean, sec, next_min = 99.9, 0.3, 0.0, 0.0, 0.0, -720.0 + at, 60.0
    busy, size, move, mood = r.choice((0.6, 2.0, 6.0)), r.choice((300, 5000, 40000)), r.choice((0.04, 0.1, 0.3)), []      # move = 한 번 읽을 때 값이 움직일 확률, mood = 칸마다 사는 힘(lean): 체결 · 잔량 · 값이 함께 기운다
    for k in range(-365, 2890):
        lean = 0.97 * lean + r.gauss(0, 0.25)
        mood.append(lean)
        n = [int(r.expovariate(1 / busy) * w) for w in ((1.2, 0.8) if lean > 0 else (0.8, 1.2) if lean > -0.8 else (0.3, 2.0))]
        won = [sum(int(size * r.choice((0.2, 0.5, 1, 1, 3))) for _ in range(c)) for c in n]
        if sum(n) and r.random() < 0.97:
            bins[k] = won + n
    while sec < 14420:
        state = max(-1.0, min(1.0, state + r.gauss(0, 0.12)))
        lean = mood[int(sec // 5) + 365]
        wall, asks = 0.97 * wall + r.gauss(0.01 * lean, 0.05), 0.97 * asks + r.gauss(-0.01 * lean, 0.05)
        bb = round(max(60.0, bb + (r.random() < move) * r.choice((0.1, 0.1, 0.2)) * (1 if r.random() < 0.5 + 0.15 * max(-2, min(2, lean)) else -1)), 1)
        if sec > 0 and sec >= next_min:
            next_min += 60.0
            lit, late, known = state > 0.2, r.random() < 0.1, r.random() < 0.95
            v = [round(sec, 2), int(lit), 1, 5, round(0.7 + state, 5), 0.5, 0.5, 0.5] if known else [round(sec, 2)]
            body.append(dict({"v": v, "mk": [None, 0.0, 0.0, 50.0], "rest": 0.0}, **dict({"late": 1} if late else {}, **({"by": [0.1, 0, 0.0]} if lit and known else {}))))
            if known:
                minutes.append((round(sec, 2), int(lit), v[4], late))
        if r.random() < 0.985:                                                              # 가끔 못 읽는다
            ba = round(bb + r.choice((0.1, 0.1, 0.1, 0.2, 0.4, 0.6)), 1)
            x = [round(sec, 2), bb, ba, round(100 * 2.718 ** wall, 3), round(100 * 2.718 ** asks, 3), 5.0, 5.0, 100, bb]
            body.append(x)
            if not ticks or ticks[-1][0] < 14400:                                           # 4시간을 처음 넘긴 줄까지만 본다
                ticks.append(tuple(x[:5]))
        if r.random() < 0.002:
            sec += 45.0                                                                     # 잠깐 끊겼다
        if sec > 60 and r.random() < 0.0006:
            restarts.append(round(sec + 1.0, 2))                                            # 그 읽기를 다 적은 뒤에 다시 띄웠다
            body.append({"restart": 1})
        sec = round(sec + step + r.choice(shake), 2)
    cum = [list(itertools.accumulate([0] + [bins.get(k, (0, 0))[i] for k in range(-1000, 2900)])) for i in (0, 1)]      # cum[산 쪽 0 · 판 쪽 1][칸 + 1000] = 그 칸 앞까지의 합
    return {"head": head, "body": body, "bins": bins, "full": r.random() < 0.93, "ticks": ticks, "minutes": minutes, "restarts": restarts, "secs": [x[0] for x in ticks], "cum": cum}


def tape(s):
    return ot.Tape([[k] + list(v) + [0, 0] for k, v in sorted(s["bins"].items())], s["full"])


def plain(saw):
    return {k: None if x is None else bool(x) for k, x in saw.items()}


def check(case, s, seen, rows, n=0):
    """이야기 하나: 셈의 한 줄이 따로 쓴 셈과 다 같은가."""
    row, trace = last(raw(s["head"], s["body"]), tape(s)), op.Trace(dict(s["head"], again=1))
    case.assertEqual(last(raw(s["head"], tp.with_best(s["body"], (-1e9, 0.0, 3000.0)[len(s["body"]) % 3])), tape(s)), row, n)      # 줄 끝에 무엇이 더 적혀 있어도 같다
    for x in s["body"]:
        trace.feed(x)
    now, note = trace.row(), {"tries": {}, "broke": None, "ended": None, "peak": None}
    first = [now["out"].get("s10")] + now["again"]["s10"][0]                                 # '지금 그대로' 는 ob_paths 가 낸 것 그대로다. 4시간을 다 보지 못했는데 그때까지 팔지 않았으면 그쪽은 적지 않는다
    case.assertEqual((row["out"]["base"] if any(first) else (now["full"], row["out"]["base"][1]), row["again"]["base"]), (first[0] or first[1] if any(first) else (False, "end"), [now["again"]["s10"][0]]), n)
    case.assertEqual((row["full"], row["hole"], row["flow"], row["rest"]), (now["full"], now["hole"], int(s["full"]), 1), n)
    for k in WAYS:
        want = by_hand(s, k, seen, note)
        if k in "ef":
            first, legs = row["buy"][k]
            got = [[0.0, s["head"]["entry"]] + row["out"]["base" if k == "e" else "d"] + [None, None]] * first + legs
            rows[k, "처음에 삼" if first else "나중에 삼" if legs else "안 삼"] += 1
        else:
            got = [[0.0, s["head"]["entry"]] + row["out"][k[0] if k in ("a2", "d2") else k] + [None, None]] + (row["again"][k[0]][1] if k in ("a2", "d2") else row["again"][k][0] if k in row["again"] else [])
        case.assertEqual(got, want, (n, k))
        rows[k, "다시 산 것"] += len(want) - 1
        for x in want:
            rows[k, x[3]] += 1
    case.assertEqual((row["tries"], row["ended"], row["peak"]), (note["tries"], note["ended"], note["peak"]), n)
    case.assertEqual(row["broke"] and [row["broke"][0], plain(row["broke"][1])] + row["broke"][2:], note["broke"], n)
    before = [j for j, x in enumerate(s["ticks"]) if x[0] <= 0]
    fits, saw = rising_by_hand(s, 0.0, before[-1])
    case.assertEqual(row.get("lag"), s["head"]["from"] or None, n)
    case.assertEqual((row["mirror"][0], plain(row["mirror"][1])), (int(fits), saw), n)
    after = [x for x in s["ticks"] if x[0] > s["head"]["from"]]
    first_at = lambda ok: next((x[0] for x in after if ok(x[1])), None)                     # noqa: E731
    case.assertEqual(row["went"], [first_at(lambda bb: 100 * (bb * 0.9995 / s["head"]["paid"] - 1) >= 0.4975), first_at(lambda bb: bb <= 0.99 * s["head"]["entry"] + 1e-9)], n)
    return row


class SameAnswers(unittest.TestCase):
    def test_against_a_separate_calculation(self):
        r, seen, rows = random.Random(47), collections.Counter(), collections.Counter()
        for n in range(24):
            check(self, story(r), seen, rows, n)
        for clock in ("won", "sec", "n"):                                                   # 저마다 켜지고 꺼지고, 모르는 때도 있었다(고점을 만든 토막에서 오르지 않았으면 easy 는 늘 모른다)
            for k in NAMES:
                for v in (True, False, None):
                    self.assertGreater(seen[clock, k, v], 20, (clock, k, v))
        for k in NAMES:
            for v in (True, False, None):
                self.assertGreater(seen["살 때", k, v], 20, (k, v))
        for k in ("a", "d", "a2", "d2", "f", "a60", "a30"):
            self.assertGreater(rows[k, "flow"], 3, (k, dict(rows)))
        for k in ("b", "d", "d2"):
            self.assertGreater(rows[k, "late"], 3, (k, dict(rows)))
        for k in ("base", "a", "b", "c", "d", "a2", "d2", "e", "f"):
            for what in ("다시 산 것", "stop", "turn"):
                self.assertGreater(rows[k, what], 5, (k, what, dict(rows)))
        self.assertGreater(rows["e", "나중에 삼"], 10, dict(rows))
        self.assertLess(rows["a2", "다시 산 것"], rows["a", "다시 산 것"])


# ---------------------------------------------------------------- 눈으로 따라갈 수 있는 것들
def look(px, flow=lambda s: (100, 100), bid=lambda s: 100.0, ask=lambda s: 100.0, since=-120.0, until=600.0, full=True, count=(1, 1), skip_at=(), usual_from=-360, half=lambda s: 0.05, when=lambda s: s):
    """5초마다(when 이면 그 초에) px(초) = 1호가의 가운데(호가 차이의 반은 half)로 읽은 Look 과, 읽은 초들. 칸마다 산 쪽 100원 · 판 쪽 100원이면 평소 1분은 2,400원 = 열두 칸이다."""
    bins = [[k] + list(flow(5.0 * k)) + list(count) + [0, 0] for k in range(usual_from, int(until // 5) + 1)]
    got = ot.Look({"id": "h", "kind": "signal", "m": "KRW-A", "t": T, "from": 0.0, "entry": 100.05, "paid": 100.1, "at": {}, "sig": {"score": 1.5}, "t_on": 0.0}, ot.Tape(bins, full))
    got.feed({"cuts": tp.CUTS})
    for i in range(int(since // 5), int(until // 5) + 1):
        s = 5.0 * i
        if not any(lo < s < hi for lo, hi in skip_at):
            got.feed([when(s), round(px(s) - half(s), 4), round(px(s) + half(s), 4), bid(s), ask(s), 5.0, 5.0, 100, px(s)])
    return got


def climb(*points):
    """[(초, 값), …] 사이를 곧게 잇는다. 끝을 넘으면 끝의 값."""
    def at(s):
        for (a, x), (b, y) in zip(points, points[1:]):
            if s <= b:
                return x + (y - x) * max(0.0, s - a) / (b - a)
        return points[-1][1]
    return at


class Signs(unittest.TestCase):
    """고점은 120초(100.8)이고 그때까지 1분마다 한 토막(산 쪽 1,200원)이다: 앞 토막 0 ~ 60초, 고점을 만든 토막 60 ~ 120초."""

    def saw(self, px, sec=180.0, side=1, top=120.0, clock="won", **more):
        got = look(px, until=sec, **more)
        return got.turned(sec, got.at.index(top), side, got.tape.usual(0.0), clock)

    def test_less_rise_for_the_money_bought(self):
        for made, want in ((0.2, 1), (0.21, 0), (0.4, 0)):                                   # 앞 토막에서 0.4 올랐다. 고점을 만든 토막에서 0.2 면 꼭 반이다
            self.assertEqual(self.saw(climb((0, 100.0), (60, 100.4), (120, 100.4 + made), (180, 100.4)))["tired"], want, made)
        double = lambda s: (200, 100) if 60 <= s < 90 else (100, 100)                       # noqa: E731
        self.assertEqual(self.saw(climb((0, 100.0), (120, 100.8), (180, 100.4)), flow=double)["tired"], 0)      # 더 사기만 하고 똑같이 오른 것은 아직이다
        slow = climb((0, 100.0), (60, 100.4), (120, 100.68), (180, 100.4))                  # 0.28 이면 산 만큼 재도 켜지지 않지만
        self.assertEqual((self.saw(slow)["tired"], self.saw(slow, flow=lambda s: (175, 25) if 60 <= s < 120 else (100, 100))["tired"]), (0, 1))      # 같은 0.28 을 1.75배 사서 올렸으면 켜진다
        self.assertEqual(self.saw(climb((0, 100.0), (60, 99.9), (120, 100.0), (180, 99.9)))["tired"], 0)      # 앞 토막에서 오르지 않았으면 덜 오른 것이 아니다

    def test_more_fall_for_the_money_sold(self):
        up = (0, 100.0), (60, 100.4), (120, 100.8)
        for low, want in ((0.8, 1), (0.79, 0), (0.0, 0)):                                    # 고점을 만들 때 1,200원에 0.4 올랐다. 고점 뒤 판 것도 1,200원이면 0.8 부터
            self.assertEqual(self.saw(climb(*up, (180, 100.8 - low)))["easy"], want, low)
        self.assertEqual(self.saw(climb(*up, (180, 100.4)), flow=lambda s: (100, 50) if s >= 120 else (100, 100))["easy"], 1)      # 반만 팔고도 0.4 내렸다
        self.assertEqual(self.saw(climb(*up, (180, 100.8)), flow=lambda s: (100, 0) if s >= 120 else (100, 100))["easy"], 0)      # 아무도 안 팔았고 내리지도 않았다
        self.assertEqual(self.saw(climb(*up, (180, 100.8)), flow=lambda s: (100, 0) if s >= 120 else (100, 100))["bare"], 0)
        flat = climb((0, 100.0), (60, 100.8), (120, 100.8), (180, 100.0))
        self.assertIsNone(self.saw(flat, top=120.0)["easy"])                                 # 고점을 만든 토막에서 오르지 않았으면 댈 것이 없다
        self.assertLess((100.75 + 100.85) / 2.0, (100.7 + 100.9) / 2.0)                      # 가운데는 똑같이 100.8 인데 셈의 끝자리가 다르다: 오른 것이 아니다
        self.assertIsNone(self.saw(flat, top=120.0, half=lambda s: 0.05 if s <= 60 else 0.1)["easy"])

    def test_a_fall_without_sellers_is_not_a_fall_for_the_money_sold(self):
        """제3세션 12/31 밤: 판 체결이 0원인데 값만 내려도 easy 가 켜졌다. 견줄 체결이 평소 1분(2,400원)의 10분의 1은 되어야 안다. 모자란 채 내린 것은 bare 로 따로 적고 세지 않는다."""
        up, down = ((0, 100.0), (60, 100.4), (120, 100.8), (180, 100.4)), ((0, 100.0), (60, 99.6), (120, 99.2), (180, 99.6))
        for won, easy, bare in ((0, None, 1), (1, None, 1), (19, None, 1), (20, 1, 0), (100, 0, 0)):      # 열두 칸에 20원씩 = 240원
            for got in (self.saw(climb(*up), flow=lambda s, won=won: (100, won) if s >= 120 else (100, 100)), self.saw(climb(*down), side=-1, flow=lambda s, won=won: (won, 100) if s >= 120 else (100, 100))):
                self.assertEqual((got["easy"], got["bare"]), (easy, bare), won)
        self.assertEqual((ot.lit(got), ot.known(got)), (1, 6))                               # 다섯째 값까지 다 아는 때: dull 하나
        got = self.saw(climb(*up), flow=lambda s: (100, 0) if s >= 120 else (100, 100))
        self.assertEqual((got["bare"], ot.lit(got), ot.known(got)), (1, 1, 5))               # bare 는 켜진 수에도 아는 수에도 들지 않는다

    def test_too_few_trades_to_compare(self):
        """앞 토막 · 고점을 만든 토막 · 지금 토막도 같다: 그쪽 체결이 평소 1분의 10분의 1이 안 되면 그것에 견주는 표시는 모른다."""
        px, only = climb((0, 100.0), (60, 100.4), (120, 100.6), (180, 100.4)), lambda lo, hi, x: lambda s: x if lo <= s < hi else (100, 100)
        self.assertEqual([self.saw(px, flow=only(0, 60, (x, 200 - x)))["tired"] for x in (19, 20)], [None, 1])      # 앞에서는 240원에 0.4, 고점을 만들 때는 1,200원에 0.2 올랐다
        few, some = (self.saw(px, flow=only(60, 120, (x, 200 - x))) for x in (19, 20))
        self.assertEqual([[got[k] for k in ("tired", "easy", "dull")] for got in (few, some)], [[None] * 3, [0, 0, 1]])
        falls = climb((0, 100.0), (60, 99.9), (120, 100.6), (180, 100.4))
        self.assertEqual(self.saw(falls, flow=only(60, 120, (19, 181)))["tired"], 0)         # 앞 토막에서 오르지 않은 것은 체결과 상관없이 안다
        self.assertEqual([self.saw(px, flow=only(120, 180, (0, x)))["flip"] for x in (19, 20)], [None, 1])
        for bought, want in ((2, None), (3, 1)):                                              # 한 토막을 5분까지 거슬러도 체결이 모자란다: 평소가 2,164원인데 180원 ↔ 240원
            self.assertEqual(self.saw(px, flow=lambda s, n=bought: (n, 1) if -180 <= s < 120 else (100, 200) if s >= 120 else (100, 100))["flip"], want)
        self.assertEqual(self.saw(px, flow=lambda s: (0, 0))["flip"], None)                  # 체결이 아예 없으면 평소도 0 이지만, 견줄 것이 없기는 마찬가지다
        for clock in ("sec", "n"):
            self.assertIsNone(self.saw(px, clock=clock, flow=only(120, 180, (100, 19)))["easy"])

    def test_bought_as_much_again_without_a_new_top(self):
        px = climb((0, 100.0), (120, 100.8), (240, 100.6))
        self.assertEqual([self.saw(px, sec)["dull"] for sec in (175.0, 180.0, 240.0)], [0, 1, 1])      # 산 쪽 1,200원이 다시 쌓인 것은 180초다
        self.assertEqual(self.saw(px, flow=lambda s: (99, 100) if s >= 120 else (100, 100))["dull"], 0)

    def test_the_walls(self):
        px = climb((0, 100.0), (120, 100.8), (400, 100.6))
        step = lambda x, at=120.0: lambda s: x if s > at else 100.0                          # noqa: E731
        for more, want in ((1.08, 1), (1.079, 0)):                                           # 고점 뒤 1분까지
            self.assertEqual(self.saw(px, 180.0, ask=step(100 * more))["wall"], want, more)
        for more, want in ((1.25, 1), (1.249, 0)):                                           # 그 뒤로는 지금 토막(1분)끼리
            self.assertEqual(self.saw(px, 300.0, ask=step(100 * more))["wall"], want, more)
        for less, sec, want in ((0.93, 180.0, 1), (0.931, 180.0, 0), (0.8, 300.0, 1), (0.801, 300.0, 0)):
            self.assertEqual(self.saw(px, sec, bid=step(100 * less))["thin"], want, (less, sec))
        self.assertEqual(self.saw(px, 300.0, ask=lambda s: 150.0 if 120 < s <= 235 else 100.0)["wall"], 0)      # 찼다가 다시 준 것은 지금 토막에 없다
        self.assertEqual([self.saw(px, 180.0, **{k: step(50.0)})[name] for k, name in (("ask", "wall"), ("bid", "thin"))], [0, 1])
        self.assertEqual(self.saw(px, 180.0, top=120.3, ask=step(108.0), when=lambda s: 120.3 if s == 120 else s)["wall"], 1)      # 고점을 읽은 그 줄의 잔량은 고점 뒤의 것이 아니다

    def test_the_sellers_take_over(self):
        px = climb((0, 100.0), (120, 100.8), (400, 100.6))
        for sold, want in ((200, 1), (199, 0)):
            self.assertEqual(self.saw(px, flow=lambda s: (100, sold) if s >= 120 else (100, 100))["flip"], want, sold)
        self.assertEqual(self.saw(px, flow=lambda s: (100, 200))["flip"], 0)                 # 고점을 만들 때부터 파는 쪽이 두 배였으면 넘어간 것이 아니다
        self.assertEqual(self.saw(px, 300.0, flow=lambda s: (100, 300) if 120 <= s < 200 else (100, 100))["flip"], 0)      # 지금 토막에서는 다시 반반이다

    def test_it_waits_three_readings_and_three_finished_bins(self):
        px, none = climb((0, 100.0), (60, 100.4), (120, 100.5), (400, 100.0)), dict.fromkeys(NAMES)
        self.assertEqual([self.saw(px, sec) == none for sec in (125.0, 130.0, 135.0, 140.0)], [True, True, False, False])
        got = look(px, until=140.0, skip_at=((120.0, 135.0),))                               # 고점 뒤로 둘밖에 못 읽었다
        self.assertEqual(got.turned(140.0, got.at.index(120.0), 1, 2400.0), none)

    def test_what_it_does_not_know(self):
        px = climb((0, 100.0), (60, 100.4), (120, 100.5), (400, 100.0))
        part = self.saw(px, full=False, ask=lambda s: 200.0 if s > 120 else 100.0)           # 체결을 다 받지 못했다
        self.assertEqual(part, {"tired": None, "easy": None, "dull": None, "wall": 1, "thin": 0, "flip": None, "bare": None})
        gap = self.saw(px, skip_at=((-100.0, 30.0),))                                        # 앞 토막이 시작할 때의 값을 읽지 못했다
        self.assertEqual((gap["tired"], gap["easy"]), (None, 0))
        gap = self.saw(px, skip_at=((40.0, 100.0),))                                         # 고점을 만든 토막도, 그때의 잔량도 모른다
        self.assertEqual(gap, {"tired": None, "easy": None, "dull": 1, "wall": None, "thin": None, "flip": 0, "bare": 0})
        self.assertEqual((ot.lit(gap), ot.known(gap)), (1, 2))

    def test_the_length_of_a_piece(self):
        busy = ot.Tape([[k, 100, 100, 2, 3, 0, 0] for k in range(0, 200)], True)
        self.assertEqual([busy.piece(100, "won", x) for x in (0, 200, 600, 601, 2400, 11999, 12000, 12001, 1e9)], [97, 97, 97, 96, 88, 40, 40, 40, 40])      # 짧아도 셋, 길어도 예순 칸
        self.assertEqual((busy.piece(100, "sec", 2400), busy.piece(100, "n", 2400)), (88, 94))      # 60초 = 열두 칸, 체결 30건 = 여섯 칸
        self.assertEqual((busy.piece(10, "won", 1e9), ot.Tape([], True).piece(10, "won", 1.0)), (-50, -50))
        rare = ot.Tape([[k, 1000, 0, 1, 0, 0, 0] for k in (10, 50, 90)], True)
        self.assertEqual([rare.piece(end, "won", 1500) for end in (100, 91, 90, 51)], [50, 50, 30, 10])      # 거래가 드물면 예순 칸에서 멈춘다
        self.assertEqual((busy.usual(1000.0), busy.usual(999.9)), (200 * 200 / 30.0, 199 * 200 / 30.0))      # 끝난 칸만

    def test_buying_is_the_mirror_of_selling(self):
        r, both = random.Random(7), collections.Counter()
        for n in range(6):
            s = story(r)
            bins = [[k] + list(v) + [0, 0] for k, v in sorted(s["bins"].items())]
            a, b = (ot.Look(dict(s["head"]), ot.Tape(x, True)) for x in (bins, [[k, y, x, m, n, 0, 0] for k, x, y, n, m, _p, _q in bins]))
            for x in s["ticks"][:700]:
                a.feed(list(x) + [5.0, 5.0, 100, x[1]])
                b.feed([x[0], round(200.0 - x[2], 1), round(200.0 - x[1], 1), x[4], x[3], 5.0, 5.0, 100, x[1]])
                if len(a.at) % 7 == 0:
                    i, usual = r.randrange(max(0, len(a.at) - 90), len(a.at)), a.tape.usual(x[0])
                    for clock in ("won", "sec", "n"):
                        want = a.turned(x[0], i, 1, usual, clock)
                        self.assertEqual(b.turned(x[0], i, -1, usual, clock), want, (n, x[0]))
                        both.update((k, v) for k, v in want.items())
        for k in NAMES:
            self.assertGreater(min(both[k, 1], both[k, 0], both[k, None]), 5, (k, dict(both)))


def made(px, lit=range(1, 241), flow=lambda s: (100, 100), bid=lambda s: 100.0, ask=lambda s: 100.0, until=1500.0, full=True, count=(1, 1), late=(), restart=(), **head):
    """값의 가운데가 px(초)인 4시간의 앞부분 → row. lit = 사는 신호가 켜져 있는 분들, late = 그 가운데 거른 분들, restart = 그 초의 읽기 뒤에 다시 띄웠다."""
    h = dict({"id": "h", "kind": "signal", "m": "KRW-A", "t": T, "from": 0.0, "entry": 100.05, "paid": 100.1, "bb": 99.95, "ba": 100.05, "ver": "v", "sig": {"score": 1.5}, "t_on": 0.0, "x": None, "late": "", "late4": "",
              "at": {"on": 0, "mk": [None, 0.0, 0.0, 50.0]}, "by": [0.1, 0, 0.0], "mid": 100.0, "rest": {"KRW-B": 10.0}}, **head)
    body = [{"cuts": tp.CUTS}]
    for i in range(-150, int(until // 5) + 1):
        s = 5.0 * i
        if s > 0 and s % 60 == 0:
            on = s / 60 in lit
            body.append(dict({"v": [s, int(on), 1, 5, 1.5 if on else 0.6, 0.5, 0.5, 0.5], "mk": [None, 0.0, 0.0, 50.0], "rest": 0.0}, **dict({"late": 1} if s / 60 in late else {}, **({"by": [0.1, 0, 0.0]} if on else {}))))
        body.append([s, round(px(s) - 0.05, 4), round(px(s) + 0.05, 4), bid(s), ask(s), 5.0, 5.0, 100, px(s)])
        if s in restart:
            body.append({"restart": 1})
    bins = [[k] + list(flow(5.0 * k)) + list(count) + [0, 0] for k in range(-520, int(until // 5) + 1)]
    return last(raw(h, body), ot.Tape(bins, full))


def net(mid, paid=100.1):
    return round(100 * ((mid - 0.05) * 0.9995 / paid - 1), 4)


UP = (0, 100.0), (60, 100.4), (120, 100.8)                  # 두 토막에 똑같이 올라 120초가 고점(매수 1호가 100.75)이다


class Ways(unittest.TestCase):
    def fall(self, **more):
        """고점 뒤로 파는 쪽이 여섯 배 · 매도벽이 차고 매수벽이 줄고(셋이 켜진다), 산 쪽은 반만: 240초에 1,200원이 다시 쌓여 넷이 된다."""
        return made(climb(*UP, (240, 100.7), (300, 100.6), (600, 98.9)), **dict(dict(flow=lambda s: (50, 300) if s >= 120 else (100, 100), bid=lambda s: 80.0 if s > 120 else 100.0, ask=lambda s: 130.0 if s > 120 else 100.0), **more))

    def test_a_sells_on_the_flow_even_with_the_signal_on(self):
        r, stop = self.fall(), [565.0, "stop", net(climb((300, 100.6), (600, 98.9))(565.0))]
        self.assertEqual((r["out"]["base"], r["out"]["a"]), (stop, [240.0, "flow", net(100.7)]))      # 지금의 법은 신호가 켜져 있어 −1% 까지 간다
        self.assertEqual(r["broke"], [240.0, {"tired": 0, "easy": 0, "dull": 1, "wall": 1, "thin": 1, "flip": 1, "bare": 0}, 1, net(100.8)])
        self.assertEqual(r["tries"], {"2": [135.0, net(climb(*UP, (240, 100.7))(135.0)), 1], "3": [135.0, net(climb(*UP, (240, 100.7))(135.0)), 1], "4": [240.0, net(100.7), 1]})
        self.assertEqual((r["ended"], r["peak"], r["out"]["b"], r["out"]["c"], r["out"]["d"]), (None, net(100.8), stop, stop, r["out"]["a"]))
        self.assertEqual([self.fall(lit=x)["broke"][2] for x in ((1, 2, 3, 4), (1, 2, 3), (1, 2))], [1, 0, 0])      # 그 분의 값이 꺼졌다고 하면 바로 꺼진 것이다(실제 매매와 같다)
        off = self.fall(lit=(), at={"on": None}, t_on=None)
        self.assertEqual((off["out"]["a"], off["broke"][2], off["ended"]), ([240.0, "flow", net(100.7)], 0, [4, 6, 0]))      # 꺼져 있으면 지금의 법도 −0.3% 에 판다: 그때 넷이 켜져 있었다
        self.assertLess(off["out"]["base"][0], 400)

    def test_quotes_alone_do_not_make_the_fourth_sign(self):
        """제3세션 12/31 밤의 예: 판 체결 0원에 호가만 내렸다. 다른 셋(더 사도 새 고점 없음 · 벽 둘)과 합쳐 넷이 되어 팔던 것이 이제는 셋이다."""
        fall = lambda sold: made(climb(*UP, (240, 100.56), (600, 98.9)), flow=lambda s: (50, sold) if s >= 120 else (100, 100), bid=lambda s: 80.0 if s > 120 else 100.0, ask=lambda s: 130.0 if s > 120 else 100.0)      # noqa: E731
        none, some = fall(0), fall(10)
        self.assertEqual((none["out"]["a"], none["broke"], sorted(none["tries"])), (none["out"]["base"], None, ["2", "3", "bare"]))
        self.assertEqual(none["tries"]["bare"], [135.0, net(100.77), 1])      # 호가만 내린 첫 때는 따로 적는다
        self.assertEqual((some["out"]["a"], some["broke"][1]["easy"]), ([240.0, "flow", net(100.56)], 1))      # 240초에 판 것이 240원이 된다

    def test_what_follows_a_sale_on_the_flow(self):
        r = self.fall(lit=(1, 2, 3, 4, 5, 6, 9, 10, 11))
        now, new = r["again"]["a"]
        self.assertEqual([x[:2] + x[5:] for x in now][:1], [[240.0, 100.75, 0.0, 1.5]])      # 신호가 켜져 있으니 그 자리에서 다시 산다
        self.assertEqual([x[0] for x in new], [540.0])                                       # 새 신호(9분)를 기다린다
        self.assertEqual(r["again"]["d"][1][0][0], 540.0)
        self.assertEqual((len(r["again"]["base"]), len(r["again"]["b"]), len(r["again"]["c"])), (1, 1, 1))
        self.assertEqual((r["out"]["a60"][:2], r["out"]["a30"][:2]), ([240.0, "flow"], [270.0, "flow"]))      # 체결 30건은 열다섯 칸이라 고점을 만든 토막의 산 쪽이 1,500원이다
        with mock.patch.object(ot.Look, "row", lambda me: me):
            whole = self.fall(lit=range(1, 12))
        self.assertEqual([len(whole.legs(whole.again["runs", k])) for k in ("a60", "a30", "a")], [1, 1, 3])      # 다르게 잰 둘은 처음 산 것만 본다

    def test_it_never_sells_on_the_flow_below_the_floor_or_at_the_top(self):
        low = made(climb((0, 100.0), (60, 100.1), (120, 100.299), (600, 100.28)), flow=lambda s: (50, 300) if s >= 120 else (100, 100), bid=lambda s: 80.0 if s > 120 else 100.0, ask=lambda s: 130.0 if s > 120 else 100.0)
        self.assertEqual((low["out"]["a"][1], low["tries"], low["broke"]), ("end", {}, None))      # 매수 1호가가 +0.2%(100.2501) 밑이다
        high = made(climb((0, 100.0), (60, 100.1), (120, 100.301), (600, 100.301)), flow=lambda s: (50, 300) if s >= 120 else (100, 100), bid=lambda s: 80.0 if s > 120 else 100.0, ask=lambda s: 130.0 if s > 120 else 100.0)
        self.assertEqual((high["out"]["a"][1], high["tries"]), ("end", {}))                  # 고점에 그대로 있다
        self.assertEqual(self.fall(full=False)["broke"], None)                               # 체결을 모르면 넷이 될 수 없다
        self.assertEqual(sorted(self.fall(full=False)["tries"]), ["2"])

    def test_b_holds_while_the_flow_is_alive(self):
        off, alive = dict(lit=(), at={"on": None}, t_on=None), climb(*UP, (145, 100.8), (150, 100.49), (400, 100.49))
        turn = [150.0, "turn", net(100.49)]
        r = made(alive, until=390.0, **off)                                                  # 고점에서 −0.31%, 흐름은 그대로다(표시 0개)
        self.assertEqual((r["out"]["base"], r["ended"], r["out"]["b"], r["out"]["d"], r["out"]["c"], r["out"]["a"]), (turn, [0, 6, 0], [390.0, "end", net(100.49)], [390.0, "end", net(100.49)], turn, turn))
        deep = made(climb(*UP, (145, 100.8), (150, 100.49), (200, 100.49), (205, 100.19), (300, 100.19)), until=390.0, **off)
        self.assertEqual(deep["out"]["b"], [205.0, "late", net(100.19)])                     # +0.2% 밑으로 내려왔다
        far = made(climb((0, 100.0), (60, 100.7), (120, 101.4), (145, 101.4), (150, 101.09), (200, 101.09), (205, 100.8), (210, 100.79), (300, 100.79)), until=390.0, **off)      # 고점 101.35 에서 −0.6% = 100.7419
        self.assertEqual((far["out"]["base"][:2], far["out"]["b"][:2]), ([150.0, "turn"], [210.0, "turn"]))
        two = made(alive, until=390.0, bid=lambda s: 80.0 if s > 120 else 100.0, ask=lambda s: 130.0 if s > 120 else 100.0, **off)
        self.assertEqual((two["ended"], two["out"]["b"], two["tries"]), ([2, 6, 0], turn, {}))      # 표시가 둘이면 살아 있는 것이 아니다. 지금의 법도 그때 팔았으니 '먼저 팔았으면' 에는 넣지 않는다
        self.assertEqual(made(alive, until=390.0, full=False, **off)["out"]["b"], turn)      # 모르면 들지 않는다

    def test_b_starts_over_at_a_new_top_and_when_the_signal_comes_back(self):
        off = dict(lit=(), at={"on": None}, t_on=None)
        up = (145, 100.8), (150, 100.49), (200, 100.49), (260, 101.2)
        r = made(climb(*UP, *up, (265, 100.18), (600, 100.18)), until=500.0, **off)          # 다시 올라 새 고점(101.2)을 만들고 한 번에 +0.2% 밑으로: 새 고점 뒤로는 더 들던 것이 아니니 지금의 법처럼 둔다
        self.assertEqual((r["out"]["base"][:2], r["out"]["b"]), ([150.0, "turn"], [500.0, "end", net(100.18)]))
        r = made(climb(*UP, *up, (265, 100.88), (600, 100.88)), until=500.0, bid=lambda s: 80.0 if s > 260 else 100.0, ask=lambda s: 130.0 if s > 260 else 100.0, **off)      # 새 고점에서 −0.32%, 이번에는 표시가 둘
        self.assertEqual((r["out"]["b"][1], 265.0 <= r["out"]["b"][0] <= 280.0), ("turn", True))
        for px, want in ((climb(*UP, (145, 100.8), (150, 100.49), (200, 100.49), (230, 100.36), (235, 100.18), (400, 100.18)), [235.0, "late", net(100.18)]),
                         (climb((0, 100.0), (60, 100.7), (120, 101.4), (145, 101.4), (150, 101.09), (200, 101.09), (230, 100.81), (235, 100.79), (400, 100.79)), [235.0, "late", net(100.79)])):
            self.assertEqual(made(px, until=390.0, lit=(3,), at={"on": None}, t_on=None)["out"]["b"], want)      # 더 들던 것은 신호가 다시 켜져도 +0.2% 밑이거나 고점에서 −0.6%(100.7419) 면 판다

    def test_c_does_not_sell_for_the_ten_minutes(self):
        off = dict(lit=(), at={"on": None}, t_on=None)
        r = made(climb(*UP, (125, 100.75), (900, 100.75), (905, 100.4)), until=1200.0, **off)
        self.assertEqual((r["out"]["base"], r["out"]["c"]), ([720.0, "turn", net(100.75)], [905.0, "turn", net(100.4)]))
        self.assertEqual((r["ended"][2], made(climb(*UP, (125, 100.4), (900, 100.4)), **off)["ended"][2]), (1, 0))      # 10분 규칙으로 판 것인가

    def test_buying_only_when_the_flow_has_turned_up(self):
        """240초가 저점(매도 1호가 99.45). 그 뒤 사는 쪽이 세 배 · 매수벽이 차고 매도벽이 줄고, 판 쪽 1,200원이 다시 쌓이는 360초에 넷이 된다(거래대금은 칸마다 200원 그대로라 평소도 그대로다)."""
        px = climb((0, 100.0), (180, 99.8), (240, 99.4), (360, 99.6), (900, 101.0))
        r = made(px, flow=lambda s: (150, 50) if s >= 240 else (100, 100), bid=lambda s: 130.0 if s > 240 else 100.0, ask=lambda s: 80.0 if s > 240 else 100.0, until=1000.0)
        self.assertEqual((r["mirror"][0], r["buy"]["e"][0], r["buy"]["f"][0]), (0, 0, 0))
        self.assertEqual([x[:2] + [x[5]] for x in r["buy"]["e"][1]][:1], [[360.0, 99.65, 0.0]])
        self.assertEqual(r["buy"]["f"][1][0][:2], [360.0, 99.65])
        late = made(px, flow=lambda s: (150, 50) if s >= 240 else (100, 100), bid=lambda s: 130.0 if s > 240 else 100.0, ask=lambda s: 80.0 if s > 240 else 100.0, until=1000.0, late=(6,))
        self.assertEqual(late["buy"]["e"][1][0][0], 420.0)                                   # 거른 분에는 사지 않는다
        low = made(climb((0, 100.0), (180, 99.8), (240, 99.4), (900, 99.4)), flow=lambda s: (150, 50) if s >= 240 else (100, 100), bid=lambda s: 130.0 if s > 240 else 100.0, ask=lambda s: 80.0 if s > 240 else 100.0, until=1000.0)
        self.assertEqual(low["buy"]["e"], [0, []])                                           # 저점에 그대로 있으면 돌아선 것이 아니다

    def test_the_moment_of_buying_uses_only_what_came_before(self):
        px = climb((-240, 100.4), (-180, 100.2), (-120, 99.8), (0, 100.0), (300, 100.6), (600, 100.6))
        more = dict(flow=lambda s: (150, 50) if s >= -120 else (100, 100), bid=lambda s: 130.0 if s > -120 else 100.0, ask=lambda s: 80.0 if s > -120 else 100.0, until=600.0)
        r = made(px, **more)
        self.assertEqual(r["mirror"], [1, {"tired": 0, "easy": 0, "dull": 1, "wall": 1, "thin": 1, "flip": 1, "bare": 0}])
        self.assertEqual((r["buy"]["e"], r["buy"]["f"][0]), ([1, r["again"]["base"][0]], 1))      # 처음 신호에 샀고 파는 법이 같으니 그 뒤도 같다
        after = dict(more, flow=lambda s: more["flow"](s) if s < 0 else (0, 9000), bid=lambda s: more["bid"](s) if s <= 0 else 1.0)
        self.assertEqual(made(px, **after)["mirror"], r["mirror"])                           # 산 뒤의 것은 아무것도 바꾸지 않는다
        for sec in (10.0, 20.0):                                                             # 체결을 늦게 확인했어도 주문을 낸 읽기까지의 것만 본다(제3세션 1/1: 확인할 때까지의 것이 섞여 있었다)
            got = made(px, **dict(after, **{"from": sec}))
            self.assertEqual((got["mirror"], got["lag"]), (r["mirror"], sec))
        self.assertNotIn("lag", r)

    def test_nothing_that_has_not_happened_yet_changes_anything(self):
        r, same = random.Random(11), 0
        for n in range(8):
            s, cut = story(r), r.choice((900.0, 3000.0, 7000.0))
            other = dict(s, body=[[x[0], x[1] * 1.5, x[2] * 1.5, 1.0, 9e5] + x[5:] if isinstance(x, list) and x[0] > cut else x for x in s["body"]], bins={k: v if k < cut // 5 else [10 ** 7, 0, 90, 0] for k, v in s["bins"].items()})
            a, b = (last(raw(x["head"], x["body"]), tape(x)) for x in (s, other))
            for k in WAYS:
                one, two = ([[0.0, 100.0] + x["out"][k[0] if k in ("a2", "d2") else k]] + x["again"].get(k[0], [[], []])[k in ("a2", "d2")] if k not in "ef" else x["buy"][k][1] for x in (a, b))
                kept = [[[leg[0], leg[1], leg[2] if leg[2] <= cut else None] for leg in legs if leg[0] <= cut] for legs in (one, two)]
                self.assertEqual(kept[0], kept[1], (n, k))
                same += len(kept[0])
            self.assertEqual(a["mirror"], b["mirror"], n)
        self.assertGreater(same, 200)

    def test_broken_lines_and_skipped_signals(self):
        s = story(random.Random(3))
        lines, whole = raw(s["head"], s["body"]), tape(s)
        self.assertEqual(last(lines[:50] + ['{"v": [1, ', "\n"] + lines[50:], whole), last(lines, whole))
        self.assertIsNone(last(raw(dict(s["head"], skip=1), s["body"]), whole))
        self.assertEqual((last([], whole), last(lines[2:], whole), last(lines[:1], whole)), (None, None, None))
        self.assertEqual(last(lines, whole)["at"], {"on": s["head"]["at"]["on"]})
        self.assertGreater(sum(x is None for x in ot.walk(lines, whole)), 50)                # 오십 줄마다 쉰다
        self.assertEqual(last(raw(dict(s["head"], blind_until=9.0), s["body"]), whole)["blind_until"], 9.0)


# ---------------------------------------------------------------- 표
def one(i, day=0, base=(900.0, "stop", -1.2), a=None, b=None, c=None, d=None, strong=1, peak=0.6, tries=None, ended=None, mirror=2, turned=None, again=(), went=(None, 900.0), **more):
    """적은 줄 하나. a · b · c · d = 그 법으로 판 순이익 %(없으면 지금 그대로), mirror = 살 때 켜져 있던 거울 표시의 수, turned = 돌아선 분에만 샀으면 [처음에 샀나, 그 뒤에 산 것들의 순이익 %]."""
    base, legs = list(base), lambda xs: [[1200.0 + 60 * j, 100.0, 1230.0 + 60 * j, "stop", x, 0.0, 1.0] for j, x in enumerate(xs)]
    out = dict({k: base if x is None else [300.0, "flow" if k in "ad" else "turn", x] for k, x in (("a", a), ("b", b), ("c", c), ("d", d))}, base=base, a60=base, a30=base)
    first, then = turned if turned else (int(mirror >= 4), ())
    saw = {k: int(j < mirror) for j, k in enumerate(SIGNS)}
    return dict({"id": "r%d-%d" % (day, i), "kind": "buy" if i % 2 else "signal", "m": "KRW-%d" % (i % 9), "t": ot.TIDE_FROM + 86400.0 * day + 600.0 * i, "at": {"on": 0}, "sig": {"score": 1.0}, "full": True, "hole": 0.0, "flow": 1, "rest": 1, "out": out,
                 "again": dict({k: [legs(again)] for k in ("base", "b", "c")}, a=[legs(again), []], d=[legs(again), []]), "buy": {"e": [first, legs(then)], "f": [first, legs(then)]},
                 "tries": tries or {}, "broke": None if a is None else [300.0, {k: int(j < 4) for j, k in enumerate(SIGNS)}, strong, peak], "ended": ended, "mirror": [first, saw], "peak": peak, "went": list(went)}, **more)


def added(rows, now=ot.TIDE_FROM + 40 * 86400, **more):
    x = ot.Tide(now, **more)
    for r in rows:
        x.add(r)
    return x


class Tables(unittest.TestCase):
    def test_the_two_headlines(self):
        rows = [one(0, a=0.3, strong=1), one(1, a=-1.4, strong=0), one(2, b=-0.9, c=0.1, d=0.5), one(3, base=(500.0, "turn", 0.4), ended=[1, 6, 1], went=(300.0, None)), one(4, 1, a=0.3, mirror=5, again=(-0.5,)), one(5, 1, turned=(0, (0.7, -0.1)), peak=0.49)]
        x = added(rows)
        self.assertEqual([round(v, 4) if v else v for v in x.head_line()], [round((1.5 - 0.2 + 1.5) / 3, 4), round(x.head_line()[1], 4), 2, 3])
        self.assertEqual(ot.op.won(x.sums["a"][0]) + ot.op.won(x.sums["a"][1]), op.won(3.0) + op.won(-0.2))      # 막은 손실 · 놓친 이익
        buy, now = x.piles[("산 것", 1)][0], x.piles[("산 것", 0)][0]
        self.assertEqual((len(buy), round(buy.total(), 4), len(now), round(now.total(), 4)), (3, round(-1.2 + 0.7 - 0.1, 4), 7, round(-1.2 * 5 + 0.4 - 0.5, 4)))      # 다시 산 것까지
        self.assertAlmostEqual(x.buy_line()[0], buy.mean() - now.mean())
        self.assertEqual(len(x.piles["되돌림",][0]), 4)                                        # 번 것 하나와 +0.5% 까지 못 간 하나는 아니다
        text = x.lines()
        self.assertEqual([t[0] for t in text], list("▶···"))
        for want in ("01/01 9시부터의 신호 6번", "A 꺾이면 먼저 팔기 +0.93%p(3)", "B 살아 있으면 더 들기 +0.30%p(1)", "C 10분 규칙 빼기 +1.30%p(1)", "D 셋 다 +1.70%p(1)"):
            self.assertIn(want, text[0])
        for want in ("먼저 판 3번, 한 번에 +0.933%p(±", "못 팔던 것 +1.50%p(2) · 꺼져 있던 것 -0.20%p(1)", "막은 손실 +180원 · 놓친 이익 -12원", "60초로 재면 - · 체결 30건으로 재면 -"):
            self.assertIn(want, text[1])
        for want in ("돌아선 분에 산 3번 -0.20% ↔ 지금처럼 산 7번 -0.87%, 차이 +0.671%p — 아직 모른다", "처음 신호 때 돌아서 있던 것 -1.20%(1번 · 간 것 0%) ↔ 그 밖 -0.88%(5번 · 간 것 20%)"):
            self.assertIn(want, text[2])
        self.assertRegex(text[3], r"하루에: 지금 그대로 \S+원\(모두 \d+번\) · A \S+ \S+ · B \S+ \S+ · C \S+ \S+ · D \S+ \S+ · 흐름이 돌아선 분에만 사기 \S+ \S+ · 거기에 D로 팔기 \S+ \S+$")

    def test_the_day_follows_each_way(self):
        """하루 손익은 저마다의 법으로 처음 판 것과 그 뒤에 다시 산 것들로 낸다."""
        legs = lambda *xs: [[1200.0 + 60 * j, 100.0, 1230.0 + 60 * j, "stop", x, 0.0, 1.0] for j, x in enumerate(xs)]      # noqa: E731
        x = added([dict(one(0, a=0.3, d=0.5), again={"base": [legs(-1.0)], "a": [legs(-0.5), legs()], "b": [legs()], "c": [legs(0.1)], "d": [legs(0.2, 0.2), legs(-0.1)]}, buy={"e": [1, legs(0.6)], "f": [1, legs(0.7)]})])
        self.assertEqual(x.slots(x.ways), "지금 그대로 -132원(모두 2번) · A -12원(모두 2번) · B -72원(모두 1번) · C -66원(모두 2번) · D +54원(모두 3번) · A, 그렇게 판 뒤에는 새 신호에만 다시 +18원(모두 1번) · D, 그렇게 판 뒤에는 새 신호에만 다시 +24원(모두 2번)"
                                          " · 흐름이 돌아선 분에만 사기 -36원(모두 2번) · 거기에 D로 팔기 +72원(모두 2번)")

    def test_it_speaks_only_after_enough_days_and_with_a_clear_difference(self):
        many = lambda days, gain: [one(i, d, a=-1.2 + gain + 0.1 * ((i + d) % 3 - 1), turned=(0, (-1.2 + gain + 0.1 * ((i + d) % 3 - 1),))) for d in range(days) for i in range(4)]      # noqa: E731
        for days, gain, want in ((13, 0.5, "아직 모른다"), (14, 0.5, "더 낫다"), (14, -0.5, "더 나쁘다"), (14, 0.0, "아직 모른다")):
            text = added(many(days, gain)).lines()
            self.assertEqual([want in t for t in text], [False, True, True, False], (days, gain))

    def test_what_is_left_out_is_counted(self):
        now = ot.TIDE_FROM + 40 * 86400
        rows = [one(0), one(1, blind_until=now + 1.0), one(2, full=False), one(3, flow=0), one(4, t=ot.TIDE_FROM - 1.0), one(5, hole=1e6)]
        x = added(rows, now)
        self.assertEqual((x.n, x.hidden, x.short, x.part), (1, 1, 2, 1))
        self.assertIn("신호 1번 · 뺀 것 4", x.lines()[0])
        self.assertIn("(산 것 0 · 안 산 신호 1) · 1/14 까지 빼 둔 것 1 · 끝까지 못 본 것 2 · 체결이 모자라 뺀 것 1", x.lines(True)[0])
        self.assertEqual((added([]).lines(), added(rows[3:4]).lines()), ([], ["▶ %s: 01/01 9시부터의 신호 0번 · 체결이 모자라 뺀 것 1" % ot.TITLE]))
        late = [one(6, lag=10.0), one(7, lag=10.0, t=ot.TIDE_FROM - 1.0)]                    # 늦게 확인된 매수: 같은 신호가 '안 산 신호' 로도 적혀 있다
        x = added(rows + late, now)
        self.assertEqual((x.n, x.late), (1, 1))
        self.assertIn("신호 1번 · 뺀 것 5", x.lines()[0])
        self.assertIn(" · 체결이 모자라 뺀 것 1 · 늦게 확인된 매수 1", x.lines(True)[0])

    def test_the_first_ones_only_look_back(self):
        """1/1 아침까지는 되짚은 것만 있다: 참고라고 적는다. 그 뒤로는 한 줄로 준다."""
        old, new = [one(i, -2, a=0.1) for i in range(3)], [one(i, a=0.2) for i in range(2)]
        with tempfile.TemporaryDirectory() as td:
            told = os.path.join(td, oc.TEXT)

            def morning(rows, at, before=None):
                with open(os.path.join(td, ot.ROWS), "w", encoding="utf-8") as f:
                    f.writelines(json.dumps(r) + "\n" for r in rows)
                if before is not None:
                    oc.ob.save_json(told, before)
                for _ in ot.morning(td, at):
                    pass
                with open(told, encoding="utf-8") as f:
                    return json.load(f)
            at = ot.TIDE_FROM
            x = morning(old, at, {"day": int(at // 86400), "lines": ["▶ 까닭"]})
            self.assertEqual((x["day"], x["lines"][0], x["lines"][1:]), (int(at // 86400), "▶ 까닭", added(old, since=op.START, until=at).lines(title="(참고 — 규칙을 정하기 앞의 것을 되짚은 것) " + ot.TITLE)))
            self.assertIn("▶ (참고 — 규칙을 정하기 앞의 것을 되짚은 것) 흐름(체결 · 호가)을 보고 사고팔면: 12/30 9시부터의 신호 3번", x["lines"][1])
            self.assertEqual(op.cause_lines(td, at + 3), x["lines"])                         # 매매 프로그램이 그대로 옮긴다
            self.assertEqual(morning(old, at)["lines"], x["lines"])                          # 두 번 불러도 한 번만 적힌다
            at += 86400
            y = morning(old + new, at)                                                       # 어제 것(까닭 쪽이 오늘 것을 못 적었다)은 지운다
            self.assertEqual((y["day"], y["lines"]), (int(at // 86400), added(new).lines() + [added(old, since=op.START, until=ot.TIDE_FROM).brief()]))
            self.assertEqual([t[0] for t in y["lines"]], list("▶····"))
            self.assertRegex(y["lines"][-1], r"^· \(참고\) 12/30 9시 ~ 01/01 9시의 3번을 되짚으면: A \+1\.30%p\(3\) · B - · C - · D - \| .*하루에: 지금 그대로 \S+원\(모두 3번\) · A \S+원\(모두 3번\) · D \S+원\(모두 3번\) · 흐름이")
            self.assertEqual(morning([], at, {"day": int(at // 86400), "lines": ["▶ 까닭"]})["lines"], ["▶ 까닭"])      # 셀 것이 없으면 붙이지 않는다
            self.assertEqual(morning(new, at, ["깨진 것"])["lines"], added(new).lines())
            late = [one(0, 5, a=0.1), one(1, 12, a=0.2)]                                     # 30일치만 본다
            self.assertEqual(morning(late, ot.TIDE_FROM + 41 * 86400)["lines"], added(late[1:], ot.TIDE_FROM + 41 * 86400).lines())

    def test_the_order_they_were_written_in_does_not_matter(self):
        """되짚은 지난 것이 새로 끝난 것 뒤에 적혀도 같은 글이 나온다. 제3세션 12/31 밤: 같은 신호 여섯을 먹이는 차례만 바꿔도 하루 손익이 달라졌다."""
        r = random.Random(0)
        six, new = ([one(j, day, m="KRW-A", a=r.choice((None, 0.4, -0.3)), base=(r.choice((900.0, 7000.0)), "stop", r.choice((-1.2, 0.6))), again=[r.choice((-1.1, 0.5)) for _ in range(r.randrange(3))]) for j, day in enumerate(days)] for days in ((-4, -4, -3, -3, -1, -1), (0, 0, 2, 2)))
        text, at = lambda rows: ot.report(list(rows), ot.TIDE_FROM + 5 * 86400), ot.TIDE_FROM + 5 * 86400      # noqa: E731
        with mock.patch.object(ot.Tide, "take", oc.Choice.take):                             # 맞추지 않고 먹이면 정말 달라진다
            self.assertGreater(len({added(rows, since=op.START, until=ot.TIDE_FROM).slots(("base", "a")) for rows in itertools.permutations(six)}), 3)
        self.assertEqual(len({text(rows) for rows in itertools.permutations(six)}), 1)       # 720가지 차례
        with self.assertRaises(ValueError):                                                  # 하루 넘게 어긋난 것을 그냥 먹이면 틀린 수를 내지 않고 멈춘다
            added(new[2:] + new[:2])
        self.assertEqual(added([new[1], new[0]] + new[2:]).n, 4)                             # 하루 안은 셈이 맞춰 준다
        with tempfile.TemporaryDirectory() as td:
            got = set()
            for n in range(30):
                rows = new + six if n == 0 else six + new if n == 1 else r.sample(six + new, 10)
                with open(os.path.join(td, ot.ROWS), "w", encoding="utf-8") as f:
                    f.write("".join(json.dumps(x, ensure_ascii=False) + "\n" + r.choice(("", "", "null\n", '{"id": "반만", "t": \n')) for x in rows) + json.dumps(dict(rows[n % 10], out="또 적힌 것")) + '\n{"id": "쓰는 중')      # 같은 번호는 먼저 적힌 것만
                for _ in ot.morning(td, at):
                    pass
                with open(os.path.join(td, oc.TEXT), encoding="utf-8") as f:
                    got.add("\n".join(json.load(f)["lines"]))
                steps = list(ot.ordered(os.path.join(td, ot.ROWS)))
                self.assertEqual([x for x in steps if x], sorted(six + new, key=lambda x: x["t"]))
                self.assertGreater(steps.count(None), 10)                                    # 훑는 동안에도 한 줄마다 쉰다
                for sums in ot.tables(rows, at):
                    pass
                got.add("\n".join(sums[0].lines() + [sums[1].brief()]))
            self.assertEqual(len(got), 1)
        self.assertEqual(list(ot.ordered(os.path.join(td, "없다"))), [])

    def test_the_whole_table(self):
        rows = [one(i, d, a=(0.3, None, -1.3)[i % 3], b=(None, -1.0)[i % 2], c=(None, None, None, 0.2)[i % 4], d=0.1 * i, tries={"2": [40.0, 0.1, 1], "4": [60.0, 0.3, 1], "bare": [20.0, -0.2, 1]}, ended=(None, [1, 6, 1], [5, 6, 0])[i % 3], mirror=i % 6, again=(0.1, -0.4), went=((50.0, 900.0), (None, 90.0))[i % 2]) for d in range(3) for i in range(12)]
        text = ot.report(rows + [one(i, -1, a=0.1) for i in range(4)], ot.TIDE_FROM + 5 * 86400).splitlines()
        text, was = text[:text.index("")], text[text.index("") + 1:]
        self.assertTrue(was[0].startswith("(참고 — 01/01 9시 앞에 산 것을 되짚은 것") and was[1].startswith("■ 흐름(체결 · 호가)을 보고 사고팔면: 12/31 9시부터의 신호 4번(산 것 2 · 안 산 신호 2)"), was[:2])
        for want in ("■ 흐름(체결 · 호가)을 보고 사고팔면: 01/01 9시부터의 신호 36번(산 것 18 · 안 산 신호 18)", "  지금의 법과 다르게 판 것(A 꺾이면 먼저 팔기): +0.700%p(±", "2개 +1.30%p(36) · 3개 - · 4개 +1.50%p(36) · 5개 - · 6개 - | 판 체결이 거의 없이 내린 첫 때 +1.00%p(36)",
                     "  A로 팔 때 '파는 쪽으로 넘어감': 켜져 있던 것 - ↔ 아닌 것 +0.70%p(24)", "  A로 팔 때 '판 체결이 거의 없이 내림': 켜져 있던 것 - ↔ 아닌 것 -", "  처음 신호 때 '산 체결이 거의 없이 오름': 켜져 있던 것 - ↔ 아닌 것 -", "  A로 먼저 판 것들: 고점에서 1.10% 밑에 팔았다(지금의 법으로는 끝까지의 고점에서 1.80% 밑)", "0 ~ 1개 12번(10분 규칙 100%) · 4개 이상 12번(10분 규칙 0%)",
                     "넘게 갔다가 잃고 끝난 36번(뒤를 보고 고른 것이라 증거가 아니다): 지금의 법 -1.20% · A -0.73% · D +0.55%", "  하루에(A, 그렇게 판 뒤에는 새 신호에만 다시): 지금보다 하루", "0 ~ 1개 -1.20%(12번 · 간 것 50%) · 2 ~ 3개 -1.20%(12번 · 간 것 50%) · 4개 이상 -1.20%(12번 · 간 것 50%)",
                     "  처음 신호 때 '사는 쪽으로 넘어감': 켜져 있던 것 - ↔ 아닌 것 -1.20%(36번 · 간 것 50%)"):
            self.assertEqual(sum(want in t for t in text), 1, want)
        self.assertEqual(ot.report([], ot.TIDE_FROM), "01/01 9시부터 산 것 가운데 다 본 것이 아직 없다")

    def test_the_received_files_give_the_same_rows(self):
        """받은 raw 와 flow 만으로 처음부터 다시 셈해도 같다. 이 파일과 ob_cause · ob_paths · ob_pilot 만 있으면 된다(네트워크도 키도 없이)."""
        r = random.Random(5)
        with tempfile.TemporaryDirectory() as td:
            want = []
            for n in range(3):
                s = story(r)
                s["head"].update(id="p%d" % n, t=T + 700.0 * (3 - n))
                lines, bins = raw(s["head"], s["body"]), [[k] + list(v) + [0, 0] for k, v in sorted(s["bins"].items())]
                for name, text in (("paths/raw/20270101/p%d.jsonl.gz" % n, "".join(lines)), ("flow/20270101/p%d.json.gz" % n, json.dumps({"id": "p%d" % n, "m": "KRW-A", "t": T, "full": True, "bin_sec": 5, "bins": bins}))):
                    os.makedirs(os.path.dirname(os.path.join(td, name)), exist_ok=True)
                    with gzip.open(os.path.join(td, name), "wt", encoding="utf-8") as f:
                        f.write(text)
                want.insert(0, last(lines, ot.Tape(bins, True)))
            for name in ("paths/raw/20270101/혼자.jsonl.gz", "flow/20270101/혼자2.json.gz"):
                with gzip.open(os.path.join(td, name), "wt", encoding="utf-8") as f:
                    f.write("{}")
            for back in (False, True):                                                       # 파일을 어떤 차례로 받아도 산 차례로 셈한다
                with mock.patch.object(ot.os, "walk", lambda top, walk=os.walk: [(d, x, sorted(names, reverse=back)) for d, x, names in walk(top)]):
                    self.assertEqual(ot.recount(os.path.join(td, "paths"), os.path.join(td, "flow")), want)
            os.mkdir(os.path.join(td, "code"))
            for name in ("ob_tide.py", "ob_cause.py", "ob_paths.py", "ob_pilot.py"):
                with open(os.path.join(PILOT, name), "rb") as a, open(os.path.join(td, "code", name), "wb") as b:
                    b.write(a.read())
            run = lambda *more: subprocess.run([sys.executable, "-I", os.path.join(td, "code", "ob_tide.py")] + list(more), capture_output=True, encoding="utf-8", timeout=60)      # noqa: E731
            got = run("--paths", os.path.join(td, "paths"), "--flow", os.path.join(td, "flow"))
            self.assertEqual((got.returncode, got.stderr), (0, ""))
            late = sum("lag" in x for x in want)
            self.assertEqual(late, 1)
            self.assertIn("신호 %d번(산 것 0 · 안 산 신호 2) · 늦게 확인된 매수 %d. " % (3 - late, late), got.stdout)
            with open(os.path.join(td, ot.ROWS), "w", encoding="utf-8") as f:
                f.writelines(json.dumps(x) + "\n" for x in want + want[:1])                  # 같은 번호는 한 번만
            self.assertEqual(run("--dir", td).stdout, got.stdout)
            self.assertEqual(run("--paths", td).returncode, 2)


class Apart(unittest.TestCase):
    """기록만 한다: 매매 프로그램은 이 파일을 부르지 않고, 이 파일은 주문도 네트워크도 모른다."""

    def text(self, name):
        with open(os.path.join(PILOT, name), encoding="utf-8") as f:
            return f.read()

    def test_the_trading_program_does_not_know_it(self):
        self.assertEqual([name for name in sorted(os.listdir(PILOT)) if name.endswith(".py") and "ob_tide" in self.text(name)], ["ob_front.py", "ob_probe.py", "ob_tide.py"])
        used = set(re.findall(r"^\s*(?:import|from) (\w+)", self.text("ob_tide.py"), re.M))
        self.assertEqual(used - {"argparse", "bisect", "gzip", "json", "os", "sys", "time"}, {"ob_cause"})
        self.assertNotRegex(self.text("ob_tide.py"), r"urlopen|requests|http|Authorization|create_order|ob\.fetch")

    def test_the_rules_were_fixed_before_the_first_signal_counted(self):
        self.assertEqual((ot.SHORT, ot.LONG, ot.USUAL, ot.MINUTE, ot.TRADES, ot.BACK, ot.LESS, ot.EASE, ot.HIT, ot.SOME, ot.NEED, ot.CALM, ot.KNOWN, ot.DEEP), (3, 60, 360, 12, 30, 600, 0.5, 2.0, 2.0, 0.1, 4, 1, 5, 0.006))
        self.assertEqual((op.since_text(ot.TIDE_FROM), op.since_text(op.START), oc.THIN, oc.THICK, oc.YOUNG, oc.WIN, tuple(ot.SIGNS)), ("01/01 9시", "12/28 9시", 0.8, 1.25, (0.93, 1.08), 60, SIGNS))
        self.assertEqual(tuple(ot.SHOWN), NAMES)
        self.assertEqual({k: x[0] for k, x in ot.RIDES.items()}, WAYS)
        self.assertEqual({k: x[1:] for k, x in ot.RIDES.items() if x[1:] != (0, 0, 0, "won")}, {"a2": (0, 1, 0, "won"), "d2": (0, 1, 0, "won"), "e": (1, 0, 0, "won"), "f": (1, 0, 0, "won"), "a60": (0, 0, 1, "sec"), "a30": (0, 0, 1, "n")})


if __name__ == "__main__":
    unittest.main()
