# -*- coding: utf-8 -*-
"""ob_cause(떨어진 까닭까지 보고 손절했으면 · 산 직후부터 보다가 팔았으면 · 사기 직전의 모습 · 호가 차이와 저점을 함께 · 지정가로 샀으면) 검사 — '지금 그대로' 가 ob_paths 의 답과 같은가, 내려앉음 · 못 오름 · 표시 다섯 · 다시 사기 · 몇 초 만에 올랐나 · 힘 표시 다섯이 따로 쓴 셈과 같은가, 모르는 것과 앞날을 쓰지 않는가,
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
FORCES = ("stand", "fill", "hold", "eaten", "ahead")
PAIRS, RESTS = ("tight", "low", "both"), ("limit", "front", "chase")
PICKS = PAIRS + ("either",)


def raw(head, body):
    """→ raw 파일의 줄들."""
    return [json.dumps(x) + "\n" for x in [{"head": head}] + body]


def last(lines, flow):
    got = [r for r in oc.walk(lines, flow) if r]
    return got[-1] if got else None


# ---------------------------------------------------------------- 따로 쓴 셈
def won(bins, lo, hi, i):
    """lo 째 칸부터 hi 째 칸 앞까지의 산 쪽(1) · 판 쪽(2) 금액. bins = 칸의 차례로 놓인 것."""
    return sum(b[i] for b in bins[bisect.bisect_left(bins, [lo]):bisect.bisect_left(bins, [hi])])


def signs_by_hand(ticks, went, fine, bins, full, at, bought):
    """표시 다섯을 처음부터 끝까지 놓고 센 것 → {이름: [켜졌나(None = 모른다), 값]}. ticks = [(초, 매수, 매도, 매수 잔량, 매도 잔량)], went = [(초, 견줄 종목들의 %)](견줄 종목이 없으면 None),
    fine = 그것이 1분마다의 것인가, bought = (산 초, 잔량을 보는 끝, 매수, 매도)."""
    t0, cut, bb0, ba0 = bought

    def span(lo, hi, i):
        return [x[i] for x in ticks[bisect.bisect_right(ticks, (lo, 1e18)):bisect.bisect_right(ticks, (hi, 1e18))]]

    def avg(xs):
        return sum(xs) / len(xs) if len(xs) > 5 else None

    def money(lo, hi, i):
        return won(bins, lo, hi, i)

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


def soon_by_hand(ticks, went, fine, bins, full, at, bought):
    """산 뒤에 읽은 것만으로 본 표시 다섯. 뜻은 signs_by_hand 와 같다."""
    t0, cut, bb0, ba0 = bought
    lo, hi = bisect.bisect_right(ticks, (max(cut, at - 180), 1e18)), bisect.bisect_right(ticks, (at, 1e18))
    three_minutes = ticks[lo:hi]                             # 산 뒤, 길어야 3분
    minute = [x for x in three_minutes if x[0] > at - 60]
    before = ticks[bisect.bisect_right(ticks, (cut - 60, 1e18)):bisect.bisect_right(ticks, (cut, 1e18))]
    young, out = at - t0 <= 61, {}
    for name, i, line in (("bid", 3, 0.93 if young else 0.8), ("ask", 4, 1.08 if young else 1.25)):
        if len(minute) < 3 or 10 * len(minute) < min(60, at - t0) or len(before) < 6:
            out[name] = [None, None]
        else:
            x = round((sum(t[i] for t in minute) / len(minute)) / (sum(t[i] for t in before) / len(before)), 3)
            out[name] = [x <= line if name == "bid" else x >= line, x]
    done, start = int(at // 5), next(k for k in range(int(t0 // 5), int(t0 // 5) + 2) if 5 * k >= t0)      # start = 산 뒤에 시작한 첫 칸
    start = max(start, done - 12)
    buy, sell = (won(bins, start, done, i) for i in (1, 2))
    usual = won(bins, int(t0 // 5) - 360, int(t0 // 5), 2) / 360 * (done - start)      # 5초 칸 하나의 평균 × 칸 수
    out["hit"] = [None if not full or done <= start else sell >= 2 * buy and sell > usual, [buy, sell, round(usual)]]
    k = len(three_minutes) // 3
    a, b, c = ([x[1] for x in three_minutes[len(three_minutes) - n * k:][:k]] for n in (3, 2, 1))
    known = len(three_minutes) >= 3 and 10 * len(three_minutes) >= min(180, at - t0)
    out["low"] = [None if not known else max(a) > max(b) > max(c) and min(a) > min(b) > min(c), None]
    out["lone"] = signs_by_hand(ticks[lo - 1 if lo else 0:hi], went, fine, [], True, at, bought)["lone"]
    return out


def first_moves(s, base):
    """→ (rise, when, tries) 를 처음부터 끝까지 놓고 센 것. base = 지금의 법으로 판 초(안 팔렸으면 1e9)."""
    h, bought = s["head"], (0.0, s["head"]["from"], s["head"]["bb"], s["head"]["ba"])
    live = [x for x in s["ticks"] if x[0] > h["from"]]
    mid = lambda x: (x[1] + x[2]) / (h["bb"] + h["ba"]) * 100 - 100      # noqa: E731
    net = lambda x: round(100 * (x[1] * 0.9995 / h["paid"] - 1), 4)      # noqa: E731
    on = lambda x: sum(v[0] is True for v in soon_by_hand(s["ticks"], s["went"], s["fine"], s["bins"], s["full"], x[0], bought).values())      # noqa: E731
    rise = {k: x[0] for k, f in (("up", lambda x: mid(x) > 0.0999), ("down", lambda x: mid(x) < -0.0999), ("even", lambda x: net(x) >= 0)) for x in [next((x for x in live if f(x)), None)] if x}
    when, tries = {}, {}
    for t in (5, 10, 15, 30, 60, 120, 300):
        x = next((x for x in live if x[0] >= t - 1), None)
        if x:
            when[str(t)] = [x[0], round(mid(x), 4), net(x), on(x) if t >= 15 else None] if x[0] <= t + 6 and 5 * len([y for y in live if y[0] <= x[0]]) >= 0.8 * t else None
    for x in live:
        if x[0] >= base or len(tries) == 3:
            break
        if x[0] >= 14 and mid(x) < 0.0999:
            for n in range(2, on(x) + 1):
                if n < 5:
                    tries.setdefault(str(n), [x[0], net(x)])
    return rise, when, tries


def steady(lines, end):
    """이 줄들이 end 까지 20초 넘게 빈 데 없이 이어지고, 매수 잔량의 가장 적은 것이 가장 많은 것의 0.8배를 넘나."""
    at, bids = [x[0] for x in lines] + [end], [x[3] for x in lines]
    return max(b - a for a, b in zip(at, at[1:])) <= 20 and min(bids) >= 0.8 * max(bids)


def force_by_hand(s, at, end, bb, ba, rel):
    """힘 표시 다섯 → {이름: [켜졌나(None = 모른다), 값]}. at = 사는 초, end = 그때 마지막으로 읽은 초, rel = 30분 동안 시장보다 몇 %p. 버틴 초(stand 의 값)는 before_by_hand 가 센다."""
    ticks, now, price = s["ticks"], int(at // 5), 1.0 if s["head"].get("unit") == "krw" else (bb + ba) / 2
    seen = ticks[bisect.bisect_left(ticks, (end - 330,)):bisect.bisect_right(ticks, (end, 1e18))]
    won = lambda bins, i: sum(b[i] for b in s["bins"][bisect.bisect_left(s["bins"], [now - bins]):bisect.bisect_left(s["bins"], [now])])      # noqa: E731
    five_ago = [i for i, x in enumerate(seen) if x[0] <= end - 299]
    out = {"stand": [bool(five_ago) and steady(seen[five_ago[-1]:], end), None]}
    near, old = ([x for x in seen if end - k - 10 < x[0] <= end - k] for k in (0, 300))
    known, usual = bool(near and old), won(360, 2) / 30
    more_bid, less_ask = (sum(x[3] for x in near) / len(near) - sum(x[3] for x in old) / len(old), sum(x[4] for x in old) / len(old) - sum(x[4] for x in near) / len(near)) if known else (None, None)
    out["fill"] = [won(60, 2) > 5 * usual and more_bid >= 0 if s["full"] and known else None, round(1 + more_bid * price / won(60, 2), 3) if known and won(60, 2) else None]
    minute_ago = [x for x in seen if end - 70 < x[0] <= end - 59][-1:]
    out["hold"] = [won(12, 2) > usual and bb > minute_ago[0][1] - 1e-6 if s["full"] and minute_ago else None, round(won(12, 2) / usual, 3) if usual else None]
    out["eaten"] = [less_ask >= sum(x[4] for x in old) / len(old) / 10 - 1e-9 and won(60, 1) > less_ask * price if s["full"] and known else None, round(won(60, 1) / (less_ask * price), 3) if known and less_ask > 0 else None]
    out["ahead"] = [None if rel is None else rel > 0, None if rel is None else round(rel, 4)]
    return out


def before_by_hand(s):
    """→ (before, went, high): 사기 직전의 모습과, 산 뒤 언제 +0.5% · −1% 에 갔고 몇 분 안의 고점이 얼마였나."""
    h, end, late = s["head"], 0.0, s["head"]["from"] > 0     # late = 체결이 늦게 확인됐다: 머리에 적힌 모습은 그때의 것이라 살 때의 것으로 쓰면 안 된다
    both = h["bb"] + h["ba"]
    seen, live = [x for x in s["ticks"] if x[0] <= 0], [x for x in s["ticks"] if x[0] > h["from"]]
    won = lambda t, i: sum(b[i] for b in s["bins"] if -t / 5 <= b[0] < 0)      # noqa: E731
    out = {"chg": {}, "bid": {}, "ask": {}, "flow": {str(t): [won(t, 1), won(t, 2)] for t in (10, 30, 60, 300)}, "usual": [round(won(1800, i) / 30) for i in (1, 2)], "spread": round(200 * (h["ba"] - h["bb"]) / both, 4), "step": 1.0, "low5": None if late else h["by"][2]}
    for t in (10, 30, 60, 300):
        old = [x for x in seen if end - t - 10 < x[0] <= end - t + 1][-1:]
        out["chg"][str(t)] = round(100 * (both / (old[0][1] + old[0][2]) - 1), 4) if old else None
        for name, i in (("bid", 3), ("ask", 4)):
            a, b = ([x[i] for x in seen if end - k - 10 < x[0] <= end - k] for k in (0, t))
            out[name][str(t)] = round((sum(a) / len(a)) / (sum(b) / len(b)), 4) if a and b else None
    minute, half = (None, None) if late else h["at"]["mk"][1:3]
    rel = None if late or h["by"][0] is None or half is None else h["by"][0] - half
    out["rel"] = [None if minute is None or out["chg"]["60"] is None else round(out["chg"]["60"] - minute, 4), None if rel is None else round(rel, 4)]
    out["stand"] = round(next((end - seen[i][0] for i in range(len(seen)) if steady(seen[i:], end)), 0.0), 1)
    out["signs"] = force_by_hand(s, 0.0, end, h["bb"], h["ba"], rel)
    out["signs"]["stand"][1] = out["stand"]
    net = lambda x: round(100 * (x[1] * 0.9995 / h["paid"] - 1), 4)      # noqa: E731
    went = [next((x[0] for x in live if f(x)), None) for f in (lambda x: net(x) >= 0.4975, lambda x: x[1] / h["entry"] < 0.990001)]
    return out, went, {str(m): max(net(x) for x in live if x[0] <= 60 * m + 1) for m in (5, 30, 60, 240)}


def more_by_hand(s, at):
    """산 쪽 몫이 직전 1분에 그 앞 4분보다 몇 %p 큰가. 어느 쪽이든 체결이 없으면 None."""
    now = int(at // 5)
    near, old = ([sum(b[i] for b in s["bins"] if lo <= b[0] < hi) for i in (1, 2)] for lo, hi in ((now - 12, now), (now - 60, now - 12)))
    return None if 0 in (sum(near), sum(old)) else 100 * near[0] / sum(near) - 100 * old[0] / sum(old)


def lit_from(s, sec):
    """sec 분에 켜져 있는 신호가 언제 켜졌나(초). 다시 띄웠으면 그 앞은 모른다."""
    head, cold = s["head"], max([x for x in s["restarts"] if x <= sec], default=None)
    known = [m for m in s["minutes"] if m[0] <= sec and (cold is None or m[0] >= cold)]
    dark = [i for i, m in enumerate(known) if not m[1]]
    on = head["at"]["on"]
    return known[dark[-1] + 1][0] if dark else known[0][0] if on is None or cold is not None else round(head["from"] - on, 2)


def rest_by_hand(s, way):
    """매수 1호가에 걸어 두고 산 셈을 처음부터 끝까지 놓고 센 것 → [처음 건 것이 체결됐나, [[산 초, 산 값, 판 초, 까닭, 순이익 %, 켜진 초, 점수], …]], 그리고 무슨 일이 몇 번 있었나."""
    head, ticks, px, sells, what = s["head"], s["ticks"], {x[0]: x for x in s["ticks"]}, {b[0]: b[2] for b in s["bins"]}, collections.Counter()
    live = [x for x in ticks if x[0] > head["from"]]
    lit = [m for m in s["minutes"] if m[0] < 14400 and m[1] and not m[3] and m[0] in px and 200 * (px[m[0]][2] - px[m[0]][1]) / (px[m[0]][2] + px[m[0]][1]) <= 0.5]
    out, first, (put, limit, run, score) = [], 0, (head["from"], head["bb"], 0.0 if head["at"]["on"] is None else round(head["from"] - head["at"]["on"], 2), head["sig"]["score"])

    def bought(sec, entry, same):
        """→ 그것을 판 초(끝까지 들고 있었으면 None). same = 산 그 읽기에도 팔 수 있나."""
        later = [x for x in live if x[0] > sec or same and x[0] == sec]
        cold = max([x for x in s["restarts"] if x <= sec], default=None)
        end = tp.by_hand("s10", op.RULES["s10"][1], entry, [(x[0] - sec, x[1]) for x in later], [(at - sec, on, sc) for at, on, sc, _late in s["minutes"] if cold is None or at >= cold],
                         None if cold is not None or head["t_on"] is None else head["t_on"] - sec, [x - sec for x in s["restarts"] if x > sec])
        at, why, bb = (round(sec + end[0], 2), end[1], end[2]) if end else (live[-1][0], "end", live[-1][1])
        out.append([sec, entry, at, why, round(100 * (bb * 0.9995 / (entry * 1.0005) - 1), 4), run, score])
        what["그 읽기에 판 것"] += at == sec
        return None if why == "end" else at
    while True:
        done, before, hit, got, gone = int((put + 2.5) // 5), limit, 0, None, None      # done = 여기까지의 체결은 걸기 앞의 것이다
        for x in live:
            if x[0] <= put:
                continue
            if x[0] <= put + 61:
                if x[2] < limit + 1e-9 or x[7] and x[8] is not None and x[8] < limit - 1e-9:
                    got = x[0]
                    what["매도 1호가가 내려왔다" if x[2] < limit + 1e-9 else "밑에서 체결됐다"] += 1
                    break
                new = sum(sells.get(k, 0) for k in range(done, int(x[0] // 5)))
                done, hit, before = max(done, int(x[0] // 5)), hit + new * (min(before, x[1]) < limit + 1e-9), x[1]
                if way == "front" and hit >= 6000:
                    got = x[0]
                    what["우리 차례가 왔다"] += 1
                    break
            if x[0] >= put + 59:
                gone = x[0]
                what["거뒀다"] += 1
                break
        if got is None and gone is None:
            return [first, out], what
        first = first or int(got is not None and put == head["from"])
        if got is not None:
            free = bought(got, limit, True)
        elif way == "chase" and any(m[0] == gone for m in lit):
            run, score = lit_from(s, gone), round(next(m[2] for m in lit if m[0] == gone), 4)
            free = bought(gone, px[gone][2], False)
            what["바로 샀다"] += 1
        else:
            free = gone
        again = next((m for m in lit if free is not None and m[0] >= free), None)
        if again is None:
            return [first, out], what
        put, limit, run, score = again[0], px[again[0]][1], lit_from(s, again[0]), round(again[2], 4)


def by_hand(s, way, fresh, seen):
    """처음 산 것부터 끝까지 → [[산 초, 산 값, 판 초, 까닭, 순이익 %, 켜진 초, 점수], …]. 지금의 법으로 언제 팔리는지는 tests/test_ob_paths.py 의 by_hand 가 센다. s = story, seen = 본 표시들을 센다."""
    head, ticks, minutes, restarts, need = s["head"], s["ticks"], s["minutes"], s["restarts"], {"cut": 0, "cause": 3, "stall": 3}.get(way)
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
            ripe = x[0] - sec >= 14 and (x[1] + x[2]) / (bb0 + ba0) < 1.001 - 1e-8 if way == "stall" else since is not None and x[0] - since >= 14
            if ripe:
                got = (soon_by_hand if way == "stall" else signs_by_hand)(ticks, s["went"], s["fine"], s["bins"], s["full"], x[0], (sec, cut, bb0, ba0))
                for k, (on, _value) in got.items():
                    seen[k, on] += 1
                if sum(on is True for on, _value in got.values()) >= need:
                    end = x[0], "stall" if way == "stall" else "cause", x[1]
                    break
        net = round(100 * (end[2] * 0.9995 / paid - 1), 4)
        out.append([sec, entry, end[0], end[1], net, run, score])
        return (end[0] if end[1] != "end" else 1e9), net

    def strong(at, end, bb, ba, rel):
        """only: 힘 표시가 셋 이상일 때만 산다. tight · low · both: 호가 차이가 0.2% 안이고(이거나) 5분 저점이 낮아지지 않았을 때만. either: 벌어졌고 저점도 낮아진 것만 아니면. turn: 산 쪽 몫이 늘고 있을 때만."""
        if way in PAIRS:
            low = s["bys"][at][2]
            return (way == "low" or 200 * (ba - bb) / (ba + bb) <= 0.2) and (way == "tight" or low is not None and low >= 0)
        if way == "either":
            return not (200 * (ba - bb) / (ba + bb) > 0.2 and s["bys"][at][2] is not None and s["bys"][at][2] < 0)
        if way == "turn":
            return (more_by_hand(s, at) or 0) > 0
        got = force_by_hand(s, at, end, bb, ba, rel) if way == "only" else {}
        for k, (on, _value) in got.items():
            seen[k, on] += 1
        return way != "only" or sum(on is True for on, _value in got.values()) >= 3
    sold, lost = 0.0, None
    if strong(0.0, 0.0, head["bb"], head["ba"], None if head["from"] else s["lead"][0.0]):
        sold, net = leg(0.0, head["entry"], head["paid"], head["bb"], head["ba"], head["from"], None, None)
        lost = sold if net <= 0 else None
    for sec, lit, score, late in minutes:
        if sec < sold or sec >= 14400 or not lit or late or sec not in px or 200 * (px[sec][2] - px[sec][1]) / (px[sec][2] + px[sec][1]) > 0.5:
            continue
        run = lit_from(s, sec)
        if fresh and lost is not None and run < lost or not strong(sec, sec, px[sec][1], px[sec][2], s["lead"].get(sec)):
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
    q = random.Random(head["id"])                            # 앞의 것들의 차례를 바꾸지 않게 따로 둔다
    z = random.Random(head["id"] + "z")                      # 이것도(5분 저점 · 마지막 체결)
    dip, trade = lambda: z.choice((None, -0.2, 0.0, 0.0, 0.3)), lambda bb, ba: [z.choice((None, 0, 100, 100)), z.choice((None, bb, bb, ba, ba))]      # noqa: E731
    head["by"][2], head["bb"] = dip(), z.choice((99.9, 99.9, 99.7))      # 살 때의 호가 차이 0.1% 또는 0.3%
    if near:
        head["mid"] = (head["bb"] + head["ba"]) / 2
    half, rough, deep = lambda: q.choice((None, -0.4, 0.0, 0.1, 0.1, 0.7)), q.choice((0.06, 0.06, 0.01)), q.choice((100, 100, 1500))      # noqa: E731
    head["by"][0], head["at"]["mk"][1:3] = half(), [q.choice((None, 0.03, -0.05)), half()]
    if q.random() < 0.3:
        head["unit"] = "krw"
    gap = lambda by, mk: None if by[0] is None or mk[2] is None else by[0] - mk[2]      # noqa: E731
    body, ticks, minutes, went, restarts, bins, told, lead, bys = [{"cuts": tp.CUTS}], [], [], [], [], {}, set(), {0.0: gap(head["by"], head["at"]["mk"])}, {0.0: head["by"]}
    bb, state, wall, asks, others, sec, next_min = 99.9, 0.3, 0.0, 0.0, 0.0, -400.0 + at, 60.0
    drift, lean = r.choice((-0.004, 0.0, -0.001)), r.choice((0.0, -0.012, 0.01))
    while sec < 14420:
        state = max(-1.0, min(1.0, state + r.gauss(0, 0.12)))
        wall, asks, others = 0.97 * wall + r.gauss(lean if sec > 0 else 0, rough), 0.97 * asks + r.gauss(-lean if sec > 0 else 0, 0.06), others + r.gauss(0, 0.02) * step / 5
        bb = round(max(60.0, bb + drift * step / 5 + r.choice((0.0, 0.0, 0.0, 0.1, -0.1, 0.1, -0.1, 0.2, -0.2))), 1)
        if sec > 0 and sec >= next_min:
            next_min += 60.0
            lit, late, known, sure = state > 0.2, r.random() < 0.1, r.random() < 0.95, r.random() < 0.9
            v = [round(sec, 2), int(lit), 1, 5, round(0.7 + state, 5), 0.5, 0.5, 0.5] if known else [round(sec, 2)]
            x = {"v": v, "mk": [None, 0.0, half(), 50.0]}
            if late:
                x["late"] = 1
            if lit and known:
                x["by"] = bys[round(sec, 2)] = [half(), 0, dip()]
                lead[round(sec, 2)] = gap(x["by"], x["mk"])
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
            x = [round(sec, 2), bb, ba, round(deep * 2.718 ** wall, 3), round(deep * 2.718 ** asks, 3), 5.0, 5.0] + trade(bb, ba)
            body.append(x)
            if not ticks or ticks[-1][0] < 14400:            # 4시간을 처음 넘긴 줄까지만 본다
                ticks.append(tuple(x))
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
            "went": went if near else None, "fine": near and per_minute, "restarts": restarts, "lead": lead, "bys": bys}


class SameAnswers(unittest.TestCase):
    def test_against_a_separate_calculation(self):
        r, seen, soon, force, rows = random.Random(30), collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
        for n in range(36):
            s = story(r)
            row, trace = last(raw(s["head"], s["body"]), oc.Flow(s["bins"], s["full"])), op.Trace(dict(s["head"], again=1))
            self.assertEqual(last(raw(s["head"], tp.with_best(s["body"], (-1e9, 0.0, 3000.0)[n % 3])), oc.Flow(s["bins"], s["full"])), row, n)      # 줄 끝에 무엇이 더 적혀 있어도 같다
            for x in s["body"]:
                trace.feed(x)
            now = trace.row()
            late = s["head"]["from"] > 0                     # 체결이 늦게 확인된 매수: 머리의 모습은 산 뒤의 것이라 사는 조건을 셈하지 않는다
            rows["늦게 확인됨"] += late
            self.assertEqual([x.get("lag") for x in (row, now)], [s["head"]["from"] or None] * 2)
            for k in () if late else PAIRS[:2]:
                self.assertEqual([int(bool(row["pick"][k][0])), row["pick"][k][1]], now["buy"][k], (n, k))      # 하나씩 보는 것은 ob_paths 의 '사는 조건' 과 같다
            self.assertEqual((row["out"]["base"], row["again"]["base"][:1 + (not late)]), (now["out"]["s10"], [now["again"]["s10"][0]] + ([] if late else [now["buy"]["fresh"][1]])), n)      # '지금 그대로' 는 ob_paths 가 낸 것 그대로다
            self.assertEqual((row["full"], row["hole"], row["flow"], row["rest"]), (now["full"], now["hole"], int(s["full"]), int(s["fine"])), n)
            for name in ("base", "cut", "cause", "stall"):
                for fresh in (0, 1):
                    want = by_hand(s, name, fresh, {"cause": seen, "stall": soon}.get(name, collections.Counter()))
                    self.assertEqual([[0.0, 100.0] + row["out"][name] + [None, None]] + row["again"][name][fresh], want, (n, name, fresh))
                    rows[name, "다시 산 것"] += len(want) - 1
                    rows[name, "까닭으로 판 것"] += sum(x[3] in ("cause", "stall") for x in want)
                    rows[name, "까닭으로 판 뒤 다시 산 것"] += any(x[3] in ("cause", "stall") for x in want[:-1])
            want, (first, legs) = by_hand(s, "only", 0, force), row["only"]
            self.assertEqual([[0.0, 100.0] + row["out"]["base"] + [None, None]] * first + legs, want, (n, "only"))      # 처음 신호가 맞으면 처음 산 것은 지금 그대로다
            rows["only", "맞음" if first else "안 맞음"] += 1
            rows["only", "나중에 삼"] += bool(legs) and not first
            rows["only", "다시 산 것"] += len(want) - 1
            if late:
                self.assertEqual((row["pick"], "buy" in now), (None, False))
            for k in ("turn",) if late else PICKS + ("turn",):
                want, (fits, legs) = by_hand(s, k, 0, force), row["turn"] if k == "turn" else row["pick"][k]
                self.assertEqual([[0.0, 100.0] + row["out"]["base"] + [None, None]] * (fits or 0) + legs, want, (n, k))
                more, (tight, low) = more_by_hand(s, 0.0), (200 * (s["head"]["ba"] - s["head"]["bb"]) / (s["head"]["ba"] + s["head"]["bb"]) <= 0.2, s["head"]["by"][2])
                self.assertEqual(fits, {"turn": None if more is None else int(more > 0), "tight": int(tight), "low": None if low is None else int(low >= 0), "either": int(tight or low is None or low >= 0),
                                        "both": 0 if not tight or low is not None and low < 0 else None if low is None else 1}[k], (n, k))      # 모르는 것은 어긋난 것과 다르다
                rows[k, "맞음" if fits else "모름" if fits is None else "안 맞음"] += 1
                rows[k, "나중에 삼"] += bool(legs) and not fits
                rows[k, "다시 산 것"] += len(want) - 1
            for k in RESTS:
                want, what = rest_by_hand(s, k)
                self.assertEqual(row["lim"][k], want, (n, k))
                rows[k, "처음 것이 됨" if want[0] else "처음 것이 안 됨"] += 1
                rows[k, "산 것"] += len(want[1])
                rows.update({(k, x): c for x, c in what.items()})
            before, went, high = before_by_hand(s)
            self.assertEqual({k: [None if v[0] is None else bool(v[0]), v[1]] for k, v in row["before"]["signs"].items()}, before.pop("signs"), n)
            self.assertEqual(({k: v for k, v in row["before"].items() if k != "signs"}, row["went"], row["high"]), (before, went, high), n)
            self.assertEqual((tuple(row["before"]["signs"]), first), (FORCES, int(sum(v[0] or 0 for v in row["before"]["signs"].values()) >= 3)), n)
            rows["간 것" if oc.reached(row) else "못 간 것"] += 1
            self.assertEqual((row["rise"], row["when"], row["tries"]), first_moves(s, row["out"]["base"][0] if row["out"]["base"][1] != "end" else 1e9), n)
            if row["out"]["stall"][1] == "stall":            # 처음 산 것을 판 때 = 표시 셋이 켜진 첫 때
                self.assertEqual(row["tries"]["3"], row["out"]["stall"][::2], n)
                rows["처음 산 것을 산 직후에"] += row["out"]["stall"][0] < 61
            else:
                self.assertNotIn("3", row["tries"], n)
            rows.update("본 때 %s" % k for k, x in row["when"].items() if x)
            rows.update("모르는 때 %s" % k for k, x in row["when"].items() if not x)
            rows.update("먼저 %s" % k for k in [min(("up", "down"), key=lambda k: row["rise"].get(k, 1e9))])
            if row["out"]["cut"][1] == "cause":              # 처음 내려앉은 때의 모습
                sec, saw = row["saw"]
                self.assertEqual({k: [None if v[0] is None else bool(v[0]), v[1]] for k, v in saw.items()}, signs_by_hand(s["ticks"], s["went"], s["fine"], s["bins"], s["full"], sec, (0.0, s["head"]["from"], s["head"]["bb"], s["head"]["ba"])), n)
                self.assertEqual((tuple(saw), sec), (NAMES, row["out"]["cut"][0]))
                rows["saw"] += 1
            else:
                self.assertIsNone(row["saw"])
            for k in ("cut", "cause", "stall"):
                self.assertEqual(row["after"].get(k), max((trace.pct(x[1]) for x in s["ticks"] if x[0] >= row["out"][k][0]), default=None) if row["out"][k][1] != "end" else None, (n, k))
        for k in NAMES:                                      # 다섯이 저마다 켜지고 꺼지고, 모르는 때도 있었다
            for v in (True, False, None):
                self.assertGreater(seen[k, v], 20, (k, v, dict(seen)))
                self.assertGreater(soon[k, v], 20, (k, v, dict(soon)))
        for k in FORCES:
            for v in (True, False) + (None,) * (k != "stand"):      # 버틴 시간은 늘 안다(못 읽었으면 거기까지다)
                self.assertGreater(force[k, v], 20, (k, v, dict(force)))
        for k in (("only", "맞음"), ("only", "안 맞음"), ("only", "나중에 삼"), "간 것", "못 간 것"):
            self.assertGreater(rows[k], 3, (k, dict(rows)))
        self.assertGreater(rows["only", "다시 산 것"], 20, dict(rows))
        self.assertTrue(5 < rows["늦게 확인됨"] < 25, dict(rows))
        for k in PICKS + ("turn",):
            for what, least in (("맞음", 3), ("안 맞음", 1 if k == "either" else 3), ("나중에 삼", 1 if k == "either" else 3), ("다시 산 것", 20)) + (("모름", 0),) * (k in ("low", "both")):      # 둘 다 어긋난 것은 드물다
                self.assertGreater(rows[k, what], least, (k, what, dict(rows)))
        for k in RESTS:                                      # 까닭마다 체결도 되고, 안 되기도 하고, 산 그 읽기에 팔리기도 했다
            for what, least in (("처음 것이 됨", 3), ("처음 것이 안 됨", 3), ("산 것", 40), ("매도 1호가가 내려왔다", 10), ("밑에서 체결됐다", 10), ("거뒀다", 40), ("그 읽기에 판 것", 0)) + (("우리 차례가 왔다", 40),) * (k == "front") + (("바로 샀다", 20),) * (k == "chase"):
                self.assertGreater(rows[k, what], least, (k, what, dict(rows)))
        for k in ("cut", "cause", "stall"):
            for what in ("다시 산 것", "까닭으로 판 것", "까닭으로 판 뒤 다시 산 것"):
                self.assertGreater(rows[k, what], 20, (k, what, dict(rows)))
        self.assertGreater(rows["saw"], 5, dict(rows))
        self.assertGreater(rows["cut", "까닭으로 판 것"], rows["cause", "까닭으로 판 것"])
        for k in ["본 때 %d" % t for t in oc.TIMES] + ["먼저 up", "먼저 down"]:
            self.assertGreater(rows[k], 3, (k, dict(rows)))
        self.assertGreater(sum(n for k, n in rows.items() if str(k).startswith("모르는 때")), 3, dict(rows))


# ---------------------------------------------------------------- 눈으로 따라갈 수 있는 것들
def made(bb, ba=None, bid=lambda s: 100.0, ask=lambda s: 100.0, rest=lambda s: 0.0, lit=(), until=700.0, flow=lambda s: (100, 100), full=True, skip_at=(), bought=(99.9, 100.0), since=-120.0, trade=None, by=lambda s: [0.1, 0, 0.0], **head):
    """매수 1호가 bb(초) 등으로 만든 것 → row. lit = 신호가 켜져 있는 분들, since = 사기 몇 초 앞부터 적혀 있나, trade(초) = (앞 읽기 뒤로 거래된 금액, 마지막 체결가), by(초) = 살 때(0초)와 켜진 분의 모습(함수가 아니면 살 때의 것만)."""
    look = by if callable(by) else lambda s: [0.1, 0, 0.0] if s else by      # noqa: E731
    body = [{"cuts": tp.CUTS}]
    for i in range(int(since // 5), int(until // 5) + 1):
        s = 5.0 * i
        if s > 0 and s % 60 == 0:
            body.append(dict({"v": [s, int(s / 60 in lit), 1, 5, 1.5 if s / 60 in lit else 0.6, 0.5, 0.5, 0.5], "mk": [None, 0.0, 0.0, 50.0]}, **dict({} if rest is None else {"rest": rest(s)}, **({"by": look(s)} if s / 60 in lit else {}))))
        if not any(lo < s < hi for lo, hi in skip_at):
            body.append([s, bb(s), (ba or (lambda s: round(bb(s) + 0.1, 2)))(s), bid(s), ask(s), 5.0, 5.0] + list(trade(s) if trade else (100, bb(s))))
    h = dict({"id": "h", "kind": "signal", "m": "KRW-A", "t": T, "from": 0.0, "entry": 100.0, "paid": 100.05, "bb": bought[0], "ba": bought[1], "ver": "v", "sig": {"score": 1.5}, "t_on": 0.0, "x": None,
              "late": "", "late4": "", "at": {"on": 0, "mk": [None, 0.0, 0.0, 50.0]}, "by": look(0.0), "mid": 99.95, "rest": {"KRW-B": 10.0}}, **head)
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
        self.assertEqual([[x["after"][k] for k in ("cut", "cause")] for x in (two, three)], [[-0.6, -1.1], [-0.6, -0.6]])
        late = made(fall, rest=lambda s: 0.0 if s >= 420 else -0.6, **dict(thin, **thick))                    # 셋째가 나중에 켜지면 그때 판다
        self.assertEqual((late["out"]["cause"][:2], late["saw"][0]), ([420.0, "cause"], 315.0))

    def test_the_profit_side_is_left_alone(self):
        got = made(lambda s: 99.9 if s < 60 else 101.0 if s < 400 else 100.6, lit=(), until=700.0)
        self.assertEqual(got["out"], {k: [400.0, "turn", round(100 * (100.6 * 0.9995 / 100.05 - 1), 4)] for k in oc.NEEDS})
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
        for s in (story(r) for _ in range(100)):
            if n == 12:
                break
            row = last(raw(s["head"], s["body"]), oc.Flow(s["bins"], s["full"]))
            if not row["saw"]:
                continue
            n, sec = n + 1, row["saw"][0]
            now = max(i for i, x in enumerate(s["body"]) if isinstance(x, list) and x[0] <= sec)
            cut = last(raw(s["head"], s["body"][:now + 1]), oc.Flow([b if 5 * b[0] + 5 <= sec else [b[0], 1e9, 9e9] for b in s["bins"]], s["full"]))
            self.assertEqual((cut["saw"], cut["out"]["cut"]), (row["saw"], row["out"]["cut"]))
            if row["out"]["cause"][1] == "cause" and row["out"]["cause"][0] == sec:
                self.assertEqual(cut["out"]["cause"], row["out"]["cause"])
        self.assertEqual(n, 12)

    def test_nothing_after_the_moment_is_used_right_after_buying_either(self):
        r, n = random.Random(9), 0
        for s in (story(r) for _ in range(100)):
            if n == 12:
                break
            row = last(raw(s["head"], s["body"]), oc.Flow(s["bins"], s["full"]))
            if row["out"]["stall"][1] != "stall":
                continue
            n, sec = n + 1, row["out"]["stall"][0]
            now = max(i for i, x in enumerate(s["body"]) if isinstance(x, list) and x[0] <= sec)
            cut = last(raw(s["head"], s["body"][:now + 1]), oc.Flow([b if 5 * b[0] + 5 <= sec else [b[0], 1e9, 9e9] for b in s["bins"]], s["full"]))
            self.assertEqual((cut["out"]["stall"], cut["tries"]), (row["out"]["stall"], {k: x for k, x in row["tries"].items() if x[0] <= sec}))
            self.assertEqual((cut["rise"], cut["when"]), ({k: x for k, x in row["rise"].items() if x <= sec}, {k: x for k, x in row["when"].items() if k in cut["when"]}))
        self.assertEqual(n, 12)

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


class RightAfterBuying(unittest.TestCase):
    """산 지 15초부터: 못 오르고 있고 표시가 셋이면 판다. −0.5% 를 기다리지 않고, 못 올랐다는 것만으로는 팔지 않는다."""
    BAD = dict(bid=lambda s: 90.0 if s > 0 else 100.0, ask=lambda s: 110.0 if s > 0 else 100.0, flow=lambda s: (100, 300) if s >= 0 else (100, 100))

    def out(self, bb=lambda s: 99.9, **more):
        got = made(bb, **more)
        return got["out"]["stall"][:2]

    def test_it_does_not_wait_for_half_a_percent(self):
        got = made(lambda s: 99.9, **self.BAD)                                                              # 값은 산 때 그대로다(손해는 호가 차이와 수수료뿐)
        self.assertEqual(got["out"]["stall"], [15.0, "stall", round(100 * (99.9 * 0.9995 / 100.05 - 1), 4)])
        self.assertEqual([got["out"][k][1] for k in ("base", "cut", "cause")], ["end"] * 3)
        self.assertEqual((got["tries"], got["when"]["10"][3], got["when"]["15"][3]), ({"2": [15.0, got["out"]["stall"][2]], "3": [15.0, got["out"]["stall"][2]]}, None, 3))

    def test_not_having_risen_is_not_enough(self):
        for bb in (lambda s: 99.9, lambda s: 99.5 if s > 0 else 99.9):
            for more in ({}, dict(self.BAD, bid=lambda s: 100.0)):                                          # 표시가 없거나 둘이면 둔다
                self.assertEqual(self.out(bb, rest=lambda s: -0.45, **more)[1], "end")
        self.assertEqual(self.out(lambda s: 100.0 if s > 0 else 99.9, **self.BAD)[1], "end")                 # 가운데가 산 때보다 0.1% 위: 오르고 있으면 표시가 셋이어도 둔다
        self.assertEqual(self.out(lambda s: 99.99 if s > 0 else 99.9, **self.BAD), [15.0, "stall"])          # 0.09% 위는 오른 것이 아니다
        self.assertEqual(self.out(lambda s: 100.0 if 0 < s < 200 else 99.9, **self.BAD)[1], "end")           # 200초에는 문턱이 다르다(0.9배 · 1.1배로는 켜지지 않는다)
        self.assertEqual(self.out(lambda s: 100.0 if 0 < s < 200 else 99.9, **dict(self.BAD, bid=lambda s: 80.0 if s > 0 else 100.0, ask=lambda s: 125.0 if s > 0 else 100.0)), [200.0, "stall"])      # 올랐다 내려온 것도 본다

    def test_only_what_was_read_after_the_purchase(self):
        """산 지 15초에 직전 60초를 그대로 보면 사기 앞의 것이 넷 가운데 셋이라 켜지지 않는다."""
        k = made(lambda s: 99.9, until=15.0, **self.BAD)
        self.assertEqual(k["when"]["15"], [15.0, 0.0, k["out"]["base"][2], 3])
        for name, more, on in (("bid", dict(bid=lambda s: 93.0 if s > 0 else 100.0), 1), ("bid", dict(bid=lambda s: 93.1 if s > 0 else 100.0), 0), ("bid", dict(bid=lambda s: 100.0 if s > 0 else 107.0), 0),
                               ("ask", dict(ask=lambda s: 108.0 if s > 0 else 100.0), 1), ("ask", dict(ask=lambda s: 107.9 if s > 0 else 100.0), 0),
                               ("hit", dict(flow=lambda s: (100, 200) if s >= 0 else (100, 100)), 1), ("hit", dict(flow=lambda s: (100, 199) if s >= 0 else (100, 100)), 0),
                               ("hit", dict(flow=lambda s: (10, 90) if s >= 0 else (100, 100)), 0), ("hit", dict(flow=lambda s: (100, 9000) if s >= 15 or s < -1800 else (100, 100)), 0), ("hit", dict(full=False), 0),
                               ("low", dict(bb=lambda s: 99.9 - 0.02 * max(0.0, s) / 5), 1), ("low", dict(bb=lambda s: 99.9 - 0.02 * (s > 0) - 0.02 * (s > 10)), 0), ("lone", dict(bb=lambda s: 99.4 if s > 0 else 99.9), 1),
                               ("lone", dict(bb=lambda s: 99.41 if s > 0 else 99.9), 0), ("모자람", dict(self.BAD, skip_at=((5, 15),)), 1)):
            got = made(**dict({"bb": lambda s: 99.9, "until": 15.0}, **more))
            self.assertEqual(got["when"]["15"] and got["when"]["15"][3], None if name == "모자람" else on, (name, on))      # 하나만 켜진다
        self.assertEqual((k["when"]["30"] if "30" in k["when"] else "아직"), "아직")

    def test_the_depth_line_moves_after_the_first_minute(self):
        low = lambda s: 99.9 - 0.002 * max(0.0, s) / 5      # noqa: E731
        for bid, ask, first in ((93.0, 100.0, 15.0), (81.0, 100.0, 15.0), (100.0, 108.0, 15.0)):
            more = dict(bid=lambda s: bid if s > 0 else 100.0, ask=lambda s: ask if s > 0 else 100.0)
            flow = lambda at: dict(flow=lambda s: (100, 300) if s >= at else (100, 100))      # noqa: E731
            self.assertEqual(self.out(low, **more, **flow(0.0))[0], first)                                  # 셋: 잔량 하나 + 파는 체결 + 저점이 낮아짐
            self.assertEqual(self.out(low, **more, **flow(60.0))[1], "end")                                 # 1분이 지나면 0.8배 · 1.25배라야 한다
            self.assertEqual(self.out(low, **more, **flow(25.0))[1], "stall")
        self.assertEqual(self.out(low, bid=lambda s: 80.0 if s > 0 else 100.0, flow=lambda s: (100, 300) if s >= 60 else (100, 100))[1], "stall")

    def test_when_it_first_rose_or_fell(self):
        got = made(lambda s: 99.9 if s < 20 else 99.8 if s < 40 else 100.0 if s < 90 else 100.2, until=400.0)
        self.assertEqual(got["rise"], {"down": 20.0, "up": 40.0, "even": 90.0})
        self.assertEqual({k: v[:2] for k, v in got["when"].items()}, {"5": [5.0, 0.0], "10": [10.0, 0.0], "15": [15.0, 0.0], "30": [30.0, -0.1001], "60": [60.0, 0.1001], "120": [120.0, 0.3002], "300": [300.0, 0.3002]})
        self.assertEqual(got["when"]["120"][2], round(100 * (100.2 * 0.9995 / 100.05 - 1), 4))
        for to, what in ((0.1, "up"), (-0.1, "down")):       # 꼭 0.1% 면 오른(내린) 것이다
            moved = made(lambda s: round(99.9 + (s > 5) * to, 2), ba=lambda s: round(100.1 + (s > 5) * to, 2), bought=(99.9, 100.1), until=60.0)
            self.assertEqual(moved["rise"], {what: 10.0})
        got = made(lambda s: 99.9, until=400.0, skip_at=((5, 25), (110, 131)))
        self.assertEqual({k: v and v[0] for k, v in got["when"].items()}, {"5": 5.0, "10": None, "15": None, "30": None, "60": None, "120": None, "300": 300.0})      # 그때까지 읽을 것의 다섯에 넷이 안 되거나 한참 늦게 읽었으면 모른다

    def test_what_was_bought_again_is_looked_at_from_there(self):
        """다시 산 것은 그때부터 다시 15초를 세고, 그때의 잔량과 댄다."""
        got = made(lambda s: 99.9, lit=(5, 6), bid=lambda s: 90.0 if 0 < s <= 30 or s > 310 else 100.0, ask=lambda s: 110.0 if 0 < s <= 30 or s > 310 else 100.0, flow=lambda s: (100, 300) if 0 <= s < 30 or s >= 300 else (100, 100), bought=(99.9, 100.0))
        self.assertEqual(got["out"]["stall"][:2], [15.0, "stall"])
        (first, second), only_new = got["again"]["stall"]
        self.assertEqual((first[0], first[2], first[3]), (300.0, 350.0, "stall"))                            # 305 · 310초의 것이 섞여 매수는 335초에 0.93배(파는 체결과 함께 둘), 매도는 350초에 1.08배 → 셋
        self.assertGreaterEqual(second[0], first[2])
        self.assertEqual(only_new[0][:4], first[:4])                                                        # 새로 켜진 신호다


class BeforeBuying(unittest.TestCase):
    """사기 직전의 모습: 힘 표시 다섯이 저마다 제 까닭에만 켜지고, 살 때 이미 읽은 것만 본다."""
    QUIET = dict(stand=1, fill=0, hold=0, eaten=0, ahead=0)  # 잔량이 그대로면 벽은 버티고 있는 것이다

    def look(self, bb=lambda s: 99.9, **more):
        return made(bb, **dict({"since": -350.0, "until": 60.0, "by": [0.0, 0, 0.0]}, **more))["before"]

    def test_each_sign_answers_to_its_own_cause(self):
        early, late, both = (lambda s: (100, 200) if -300 <= s < -60 else (100, 100)), (lambda s: (100, 200) if s >= -60 else (100, 100)), (lambda s: (100, 200) if s >= -300 else (100, 100))
        less = lambda s: 99.0 if s > -200 else 100.0      # noqa: E731
        for name, want, more in (
                ("그대로", {}, {}),
                ("0.8배까지는 버틴 것이다", {}, dict(bid=lambda s: 80.0 if -200 < s < -100 else 100.0)), ("한 번이라도 그 밑이면 아니다", dict(stand=0), dict(bid=lambda s: 79.9 if s == -150 else 100.0)),
                ("방금 생긴 벽", dict(stand=0), dict(bid=lambda s: 100.0 if s > -100 else 79.0)), ("무너지고 있는 벽", dict(stand=0), dict(bid=lambda s: 100.0 - 0.08 * (s + 300) if s > -300 else 100.0)),
                ("5분 앞의 것은 보지 않는다", {}, dict(bid=lambda s: 100.0 if s >= -300 else 50.0)), ("못 읽은 데가 있으면 거기까지다", dict(stand=0), dict(skip_at=((-200, -170),))),
                ("맞았는데 그대로다", dict(fill=1), dict(flow=early)), ("맞고 줄었다", {}, dict(flow=early, bid=less)), ("늘었지만 맞지 않았다", {}, dict(bid=lambda s: 101.0 if s > -200 else 100.0)),
                ("1분을 받아냈다", dict(hold=1), dict(flow=late, bid=less)), ("받아내다 밀렸다", {}, dict(flow=late, bid=less, bb=lambda s: 100.0 if s == -60 else 99.9)), ("그 앞에 높았던 것은 상관없다", dict(hold=1), dict(flow=late, bid=less, bb=lambda s: 100.0 if s == -65 else 99.9)),
                ("둘 다", dict(fill=1, hold=1), dict(flow=both)),
                ("산 쪽이 먹었다", dict(eaten=1), dict(ask=lambda s: 90.0 if s > -200 else 100.0)), ("열에 하나가 안 줄었다", {}, dict(ask=lambda s: 90.1 if s > -200 else 100.0)),
                ("그만큼 사지 않았다(걷어 갔다)", {}, dict(ask=lambda s: 90.0 if s > -200 else 100.0, flow=lambda s: (16, 100))), ("줄어든 만큼은 샀다", dict(eaten=1), dict(ask=lambda s: 90.0 if s > -200 else 100.0, flow=lambda s: (17, 100))),
                ("잔량이 원으로 적힌 것", dict(eaten=1), dict(ask=lambda s: 9000.0 if s > -200 else 10000.0, unit="krw")), ("원으로 적힌 것, 걷어 갔다", {}, dict(ask=lambda s: 90000.0 if s > -200 else 100000.0, unit="krw")),
                ("시장보다 올랐다", dict(ahead=1), dict(by=[0.1, 0, 0.0])), ("시장이 더 올랐다", {}, dict(by=[0.1, 0, 0.0], at={"on": 0, "mk": [None, 0.0, 0.2, 50.0]})), ("시장보다 덜 내렸다", dict(ahead=1), dict(by=[-0.5, 0, 0.0], at={"on": 0, "mk": [None, 0.0, -0.6, 50.0]})),
                ("30분 앞의 값이 없다", dict(ahead=None), dict(by=[None, 0, 0.0])), ("시장을 모른다", dict(ahead=None), dict(at={"on": 0, "mk": [None, 0.0, None, 50.0]})),
                ("체결을 다 받지 못했다", dict(fill=None, hold=None, eaten=None), dict(full=False, flow=both)), ("적힌 것이 2분뿐이다", dict(stand=0, fill=None, eaten=None), dict(since=-120.0))):
            self.assertEqual({k: v[0] for k, v in self.look(**more)["signs"].items()}, dict(self.QUIET, **want), name)

    def test_the_last_five_minutes(self):
        got = self.look(lambda s: 99.0 if s <= -300 else 99.5 if s <= -60 else 99.7 if s <= -30 else 99.8 if s <= -10 else 99.9, bid=lambda s: 50.0 if s <= -300 else 80.0 if s <= -60 else 100.0, ask=lambda s: 200.0 if s <= -30 else 100.0,
                        flow=lambda s: (0, 0) if s < -300 else (100, 300) if s < -60 else (300, 100), by=[0.7, 0, 0.0], at={"on": 0, "mk": [None, 0.1, 0.5, 50.0]})
        self.assertEqual(got["chg"], {str(t): round(100 * (99.95 / (x + 0.05) - 1), 4) for t, x in ((10, 99.8), (30, 99.7), (60, 99.5), (300, 99.0))})
        self.assertEqual((got["bid"], got["ask"]), ({"10": 1.0, "30": 1.0, "60": 1.25, "300": 2.0}, {"10": 1.0, "30": 0.5, "60": 0.5, "300": 0.5}))
        self.assertEqual((got["flow"], got["usual"]), ({"10": [600, 200], "30": [1800, 600], "60": [3600, 1200], "300": [8400, 15600]}, [280, 520]))
        self.assertEqual((got["rel"], got["spread"], got["step"], got["stand"]), ([round(got["chg"]["60"] - 0.1, 4), 0.2], 0.1001, 1.0, 295.0))
        cheap = self.look(bought=(24.9, 25.0))
        self.assertEqual((cheap["spread"], cheap["step"]), (0.4008, 0.4))                                   # 25원이면 한 칸이 0.1원이다
        none = self.look(since=-5.0, at={"on": 0, "mk": [None, None, 0.0, 50.0]})
        self.assertEqual((none["chg"], none["bid"], none["rel"]), (dict.fromkeys(("10", "30", "60", "300")),) * 2 + ([None, 0.0],))

    def test_it_waits_until_three_signs_are_lit(self):
        sell = lambda at: lambda s: (100, 200) if s >= at else (100, 100)      # noqa: E731
        got = made(lambda s: 99.9, since=-350.0, lit=range(1, 11), flow=sell(120.0))                        # 벽이 버티고 시장보다 세지만 둘뿐이다. 120초부터 파는 체결을 받아낸다
        self.assertEqual((oc.count(got["before"]["signs"]), got["only"][0], [x[:4] for x in got["only"][1]]), (2, 0, [[180.0, 100.0, 700.0, "end"]]))
        self.assertEqual(made(lambda s: 99.9, since=-350.0, lit=(1, 2, 4, 5), flow=sell(120.0))["only"][1][0][0], 240.0)      # 신호가 꺼진 분에는 사지 않는다
        self.assertEqual(made(lambda s: 99.9, since=-350.0, lit=range(1, 11), flow=sell(1e9))["only"], [0, []])
        first = made(lambda s: 99.9 if s < 200 else 98.9, bid=lambda s: 100.0 if s < 200 else 70.0, since=-350.0, lit=range(1, 11), flow=sell(-60.0))
        self.assertEqual((first["only"][0], first["out"]["base"][:2]), (1, [200.0, "stop"]))
        self.assertEqual(([x[0] for x in first["again"]["base"][0]], [x[0] for x in first["only"][1]]), ([240.0], [540.0]))      # 판 뒤에도 셋이라야 다시 산다: 벽이 무너진 뒤 5분을 다시 버텼을 때다

    def test_did_it_get_there_before_the_stop(self):
        up = 100.05 * 1.005 / 0.9995
        for bb, went, reached in ((lambda s: 99.9 if s < 300 else 100.7, [300.0, None], True), (lambda s: 99.9 if s < 300 else 99.0 if s < 600 else 100.7, [600.0, 300.0], False),
                                  (lambda s: 99.9 if s < 300 else 100.7 if s < 600 else 98.0, [300.0, 600.0], True), (lambda s: 99.9 if s < 300 else round(up - 0.02, 2), [None, None], False), (lambda s: 99.9 if s < 300 else 99.01, [None, None], False)):
            got = made(bb)
            self.assertEqual((got["went"], oc.reached(got)), (went, reached))
        got = made(lambda s: 100.0 if s < 305 else 100.4 if s < 1805 else 100.6 if s < 3605 else 100.9, until=14400.0)
        self.assertEqual(got["high"], {m: round(100 * (x * 0.9995 / 100.05 - 1), 4) for m, x in (("5", 100.0), ("30", 100.4), ("60", 100.6), ("240", 100.9))})      # 판 뒤에도(꺾임 · 손절과 상관없이) 끝까지 잰다

    def test_nothing_after_the_purchase_is_used(self):
        """산 뒤의 줄과 그때 아직 끝나지 않은 체결을 다 바꿔도 사기 직전의 모습은 같다. 나중에 산 것도 그 읽기까지의 것으로만 산다."""
        r, n, later, delayed = random.Random(10), 0, 0, 0
        for s in (story(r) for _ in range(100)):
            if n >= 12 and later >= 8 and delayed >= 3:
                break
            row = last(raw(s["head"], s["body"]), oc.Flow(s["bins"], s["full"]))
            n, late = n + 1, s["head"]["from"] > 0

            def cut(sec):
                now = max(i for i, x in enumerate(s["body"]) if isinstance(x, list) and x[0] <= sec)
                return last(raw(s["head"], s["body"][:now + 1]), oc.Flow([b if 5 * b[0] + 5 <= sec else [b[0], 1e9, 9e9] for b in s["bins"]], s["full"]))
            first = min(x[0] for x in s["body"] if isinstance(x, list) and x[0] > s["head"]["from"])
            wild = [x if not isinstance(x, list) or x[0] <= 0 else [x[0], 50.0, 150.0, 1e6, 1e-3] + x[5:] for x in s["body"] if not isinstance(x, list) or x[0] <= first]
            head = dict(s["head"], by=[9.0, 1, 9.0], at=dict(s["head"]["at"], mk=[None, 9.0, -9.0, 99.0])) if late else s["head"]      # 늦게 확인된 매수는 머리의 모습도 그 뒤의 것이다
            self.assertEqual(last(raw(head, wild), oc.Flow([b if b[0] < 0 else [b[0], 1e9, 9e9] for b in s["bins"]], s["full"]))["before"], row["before"])
            delayed += late
            for leg in row["only"][1][:2]:
                got = cut(leg[0])["only"]
                self.assertEqual((got[0], got[1][-1][:2], got[1][-1][5:]), (row["only"][0], leg[:2], leg[5:]))
                later += 1
            for i, leg in enumerate(row["turn"][1][:2]):
                got = cut(leg[0])["turn"]
                self.assertEqual((got[0], len(got[1]), got[1][-1][:2], got[1][-1][5:]), (row["turn"][0], i + 1, leg[:2], leg[5:]))
            for name, k in (() if late else (("pick", "both"), ("pick", "either"))) + (("lim", "limit"), ("lim", "front"), ("lim", "chase")):
                for i, leg in enumerate(row[name][k][1][:2]):
                    got = cut(leg[0])[name][k]
                    self.assertEqual((got[0], len(got[1]), got[1][-1][:2], got[1][-1][5:]), (row[name][k][0], i + 1, leg[:2], leg[5:]), (name, k))
        self.assertGreaterEqual((n, later), (12, 8))
        self.assertTrue(3 <= delayed < n - 3, (delayed, n))

    def test_a_purchase_confirmed_late_is_seen_as_of_the_order(self):
        """주문을 내고 10초 뒤에야 체결을 확인했다. 그 10초 동안 매수 잔량이 다 빠지고 팔자가 쏟아져도 '사기 직전' 은 그대로다(제3세션 1/1: 예전에는 그것이 섞였다)."""
        calm = dict(since=-350.0, until=120.0, lit=(1, 2), by=[0.1, 0, 0.1])
        now = made(lambda s: 99.9, **calm)
        rush = dict(calm, bid=lambda s: 1.0 if s > 0 else 100.0, ask=lambda s: 900.0 if s > 0 else 100.0, flow=lambda s: (0, 9000) if s >= 0 else (100, 100))
        for sec in (5.0, 10.0, 20.0):
            got = made(lambda s: 99.9, **dict(rush, **{"from": sec}))
            self.assertEqual((got["lag"], got["pick"], got["turn"][0]), (sec, None, 0))
            self.assertEqual(got["before"], dict(now["before"], low5=None, rel=[None, None], signs=dict(now["before"]["signs"], ahead=[None, None])))      # 머리에 적힌 모습(30분 움직임 · 저점)은 확인한 때의 것이라 모른다
        self.assertEqual(("lag" in now, now["before"]["low5"], now["pick"]["low"][0]), (False, 0.1, 1))


class OnlyWhenItFits(unittest.TestCase):
    """호가 차이 0.2% 안과 5분 저점: 처음 신호에도, 다시 살 때도 그 분의 것으로 본다."""

    def picks(self, low=lambda s: 0.0, bb=lambda s: 99.9, ba=None, **more):
        got = made(bb, ba, by=lambda s: [0.1, 0, low(s)], lit=range(1, 11), **more)
        return {k: [first, [x[0] for x in legs]] for k, (first, legs) in got["pick"].items()}

    def test_the_first_purchase(self):
        wide = dict(bought=(99.7, 100.0), ba=lambda s: 100.2)
        self.assertEqual(self.picks(), dict.fromkeys(PICKS, [1, []]))
        self.assertEqual(self.picks(**wide), {"tight": [0, []], "low": [1, []], "both": [0, []], "either": [1, []]})      # 그 뒤로도 줄곧 넓다(0.3%)
        self.assertEqual([self.picks(**dict(wide, bought=(bb, 100.0)))["tight"] for bb in (99.8002, 99.8)], [[1, []], [0, []]])      # 0.19999% · 0.2002%
        self.assertEqual(self.picks(low=lambda s: -0.01), {"tight": [1, []], "low": [0, []], "both": [0, []], "either": [1, []]})
        self.assertEqual(self.picks(low=lambda s: None), {"tight": [1, []], "low": [None, []], "both": [None, []], "either": [1, []]})      # 모르는 것은 사지 않지만, 어긋난 것(0)으로 적지 않는다(제3세션 1/1)
        self.assertEqual(self.picks(low=lambda s: None, **wide), {"tight": [0, []], "low": [None, []], "both": [0, []], "either": [1, []]})      # 벌어졌으면 저점을 몰라도 both 는 어긋난 것이다. either 는 둘 다 어긋난 것을 알 때만 거른다
        self.assertEqual(self.picks(low=lambda s: -0.01, **wide), dict.fromkeys(PICKS, [0, []]))
        self.assertIsNone(made(lambda s: 99.9, by=lambda s: None)["pick"])                                  # 살 때의 모습이 적히지 않은 앞의 판

    def test_it_waits_for_the_minute_that_fits(self):
        self.assertEqual(self.picks(low=lambda s: 0.0 if s >= 180 else -0.1), {"tight": [1, []], "low": [0, [180.0]], "both": [0, [180.0]], "either": [1, []]})
        self.assertEqual(self.picks(low=lambda s: 0.0 if s >= 180 else -0.1, bought=(99.7, 100.0), ba=lambda s: 100.2 if s < 300 else 100.0), {"tight": [0, [300.0]], "low": [0, [180.0]], "both": [0, [300.0]], "either": [0, [180.0]]})
        by = made(lambda s: 99.9, by=lambda s: [0.1, 0, -0.1] if not s else [0.1, 0, 0.0] if s >= 180 else None, lit=range(1, 11))["pick"]
        self.assertEqual([x[0] for x in by["low"][1]], [180.0])      # 모습이 적히지 않은 분은 맞지 않은 것이다

    def test_it_looks_again_when_buying_again(self):
        fall = dict(bb=lambda s: 99.9 if s < 90 else 98.9, ba=lambda s: 100.0 if s < 90 else 99.2 if s < 240 else 99.0)      # 90초에 손절. 120 · 180초에는 0.3% 로 벌어져 있다
        self.assertEqual(self.picks(low=lambda s: 0.0 if not 200 < s < 400 else -0.1, **fall), {"tight": [1, [240.0]], "low": [1, [120.0]], "both": [1, [420.0]], "either": [1, [120.0]]})
        self.assertEqual(self.picks(low=lambda s: -0.1 if 100 < s < 400 else 0.0, **fall)["either"], [1, [240.0]])      # 120 · 180초에는 벌어졌고 저점도 낮아졌다


class WhenBuyersGrow(unittest.TestCase):
    """산 쪽 몫이 늘고 있을 때만 산다: 직전 1분의 체결 금액 가운데 산 쪽의 몫이 그 앞 4분의 것보다 큰가."""

    def legs(self, flow, **more):
        first, legs = made(lambda s: 99.9, flow=flow, lit=range(1, 11), **more)["turn"]
        return [first, [x[0] for x in legs]]

    def test_the_first_purchase(self):
        part = lambda near, old: lambda s: near if -60 <= s < 0 else old if -300 <= s < -60 else (100, 100) if s < 0 else (0, 0)      # noqa: E731
        for near, old, want in (((60, 40), (50, 50), 1), ((51, 49), (50, 50), 1), ((50, 50), (50, 50), 0), ((49, 51), (50, 50), 0), ((6, 4), (500, 500), 1), ((400, 600), (500, 500), 0),      # 금액의 크기가 아니라 몫이다
                                ((0, 0), (50, 50), None), ((50, 50), (0, 0), None), ((0, 0), (0, 0), None)):      # 체결이 없으면 모른다: 사지 않지만 줄어든 것으로 치지도 않는다
            self.assertEqual(self.legs(part(near, old)), [want, []], (near, old))
        self.assertEqual(self.legs(lambda s: (100, 300) if s >= 0 else (60, 40) if s >= -60 else (50, 50))[0], 1)                            # 산 뒤의 체결은 보지 않는다
        self.assertEqual(self.legs(lambda s: (0, 9000) if s < -300 else (60, 40) if s >= -60 else (50, 50))[0], 1)                            # 5분보다 앞의 것도
        before = made(lambda s: 99.9, flow=part((60, 40), (45, 55)))["before"]
        self.assertAlmostEqual(oc.swing(before["flow"]["60"], before["flow"]["300"]), 15.0)
        self.assertEqual([oc.swing(*x) for x in (((0, 0), (50, 50)), ((50, 50), (50, 50)))], [None, None])

    def test_it_waits_for_the_minute_when_they_grow(self):
        grows = lambda at: lambda s: (80, 20) if at - 60 <= s < at else (50, 50)      # noqa: E731
        self.assertEqual(self.legs(grows(180.0)), [0, [180.0]])
        self.assertEqual(self.legs(grows(210.0)), [0, [180.0]])      # 180초에는 반이 들었다
        self.assertEqual(self.legs(lambda s: (50, 50)), [0, []])
        fall = made(lambda s: 99.9 if s < 90 else 98.9, flow=lambda s: (60, 40) if s < 0 and s >= -60 else (80, 20) if 240 <= s < 300 else (50, 50), lit=range(1, 11))
        self.assertEqual((fall["out"]["base"][:2], fall["turn"][0], [x[0] for x in fall["turn"][1]], [x[0] for x in fall["again"]["base"][0]]), ([90.0, "stop"], 1, [300.0], [120.0]))      # 다시 살 때도 본다


class WithALimitOrder(unittest.TestCase):
    """지정가로 샀으면: 신호 때의 매수 1호가(99.9)에 건 것을 언제 체결됐다고 치나."""

    def legs(self, bb=lambda s: 99.9, ba=lambda s: 100.0, flow=lambda s: (0, 0), trade=lambda s: (100, 99.9), **more):
        return {k: [first, [x[:2] + x[3:4] for x in legs]] for k, (first, legs) in made(bb, ba, flow=flow, trade=trade, **more)["lim"].items()}

    def test_when_the_price_goes_through(self):
        at = lambda s0, a, b: lambda s: a if s == s0 else b      # noqa: E731
        got, none = [1, [[30.0, 99.9, "end"]]], [0, []]
        self.assertEqual(self.legs(), dict.fromkeys(RESTS, none))
        self.assertEqual(self.legs(ba=at(30, 99.9, 100.0)), dict.fromkeys(RESTS, got))                      # 매도 1호가가 우리 값까지 왔다. 산 값은 건 값이다
        self.assertEqual(self.legs(ba=at(30, 99.91, 100.0)), dict.fromkeys(RESTS, none))
        self.assertEqual(self.legs(trade=at(30, (100, 99.8), (100, 99.9))), dict.fromkeys(RESTS, got))      # 우리 값보다 싸게 체결됐다
        for x in ((0, 99.8), (None, 99.8), (100, None)):     # 앞 읽기 뒤로 거래된 것이 없으면(모르면) 옛 체결가다
            self.assertEqual(self.legs(trade=at(30, x, (100, 99.9))), dict.fromkeys(RESTS, none), x)
        self.assertEqual(self.legs(bb=lambda s: 99.8 if s >= 30 else 99.9)["limit"], none)                  # 매수 1호가만 내려간 것은 모른다: 앞의 줄이 걷힌 것일 수도 있다

    def test_when_our_turn_comes(self):
        sells = lambda x: dict(flow=lambda s: (9e6, x) if s >= 0 else (0, 9e6))      # noqa: E731
        got = self.legs(**sells(1500))
        self.assertEqual((got["front"], got["limit"], got["chase"]), ([1, [[20.0, 99.9, "end"]]], [0, []], [0, []]))      # 5초 칸 넷이 끝난 때. 걸기 앞의 체결과 산 쪽 체결은 세지 않는다
        self.assertEqual(self.legs(**sells(1499))["front"][1][0][0], 25.0)
        self.assertEqual(self.legs(**sells(500))["front"][1][0][0], 60.0)                                   # 열두 칸이 꼭 6,000원이다
        self.assertEqual(self.legs(**sells(499))["front"], [0, []])
        away = lambda s: 100.0 if 0 < s < 40 else 99.9      # noqa: E731
        self.assertEqual(self.legs(bb=away, ba=lambda s: 100.1, **sells(1500))["front"][1][0][0], 50.0)     # 5초까지의 칸은 센다(걸 때는 우리 값이었다). 그 뒤 40초까지는 더 비싼 값에 팔린 것이라 세지 않는다
        self.assertEqual(self.legs(flow=lambda s: (0, 0) if s >= 0 else (0, 9e6))["front"], [0, []])

    def test_it_waits_a_minute(self):
        late = lambda t: lambda s: 99.9 if s >= t else 100.0      # noqa: E731
        self.assertEqual(self.legs(ba=late(60))["limit"], [1, [[60.0, 99.9, "end"]]])
        self.assertEqual(self.legs(ba=late(65)), dict.fromkeys(RESTS, [0, []]))                             # 60초에 거뒀다
        self.assertEqual(self.legs(ba=late(30), skip_at=((25, 70),)), dict.fromkeys(RESTS, [0, []]))        # 70초에야 읽었다: 그 사이의 것은 모른다
        self.assertEqual(self.legs(ba=late(30), skip_at=((25, 60),))["limit"][1][0][0], 60.0)

    def test_it_is_put_again_while_the_signal_is_on(self):
        up = lambda s: 99.9 if s < 60 else 100.2      # noqa: E731
        got = self.legs(bb=up, ba=lambda s: 100.2 if s == 90 else round(up(s) + 0.1, 2), trade=lambda s: (100, 100.3), lit=(1, 2, 3))
        self.assertEqual((got["limit"], got["front"]), ([0, [[90.0, 100.2, "end"]]],) * 2)                   # 그 분의 매수 1호가에 다시 걸었다
        self.assertEqual(got["chase"], [0, [[60.0, 100.3, "end"]]])                                         # 안 되면 그 분의 매도 1호가에 바로
        self.assertEqual(self.legs(ba=lambda s: 99.9 if s == 90 else 100.0, lit=(2, 3)), dict.fromkeys(RESTS, [0, []])
                         | {"chase": [0, [[180.0, 100.0, "end"]]]})                                         # 60초에는 꺼져 있어 걸지 않는다. 120초에 건 것이 안 되면 180초에 바로
        self.assertEqual(self.legs(ba=lambda s: 99.9 if s == 90 else 100.0, lit=(1,))["limit"], [0, [[90.0, 99.9, "end"]]])
        legs = made(up, lambda s: 100.2 if s == 90 else round(up(s) + 0.1, 2), flow=lambda s: (0, 0), trade=lambda s: (100, 100.3), lit=(1, 2, 3))["lim"]["limit"][1]
        self.assertEqual([x[5:] for x in legs], [[0.0, 1.5]])                                               # 켜진 초와 점수는 건 분의 것이다

    def test_it_is_sold_as_now(self):
        crash = made(lambda s: 99.9 if s < 30 else 98.0, flow=lambda s: (0, 0), lit=(1,))
        self.assertEqual(crash["lim"]["limit"], [1, [[30.0, 99.9, 30.0, "stop", round(100 * (98.0 * 0.9995 / (99.9 * 1.0005) - 1), 4), 0.0, 1.5]]])      # 값이 지나가 버렸으면 산 그 읽기에 손절이다
        self.assertEqual(crash["out"]["base"][:2], [30.0, "stop"])
        fall = lambda s: 99.9 if s < 30 else 99.8 if s < 200 else 98.8      # noqa: E731
        got = self.legs(bb=fall, ba=lambda s: round(fall(s) + 0.1, 2), trade=lambda s: (100, fall(s)), lit=range(1, 11))
        self.assertEqual(got["limit"], [1, [[30.0, 99.9, "stop"]]])                                         # 200초에 손절, 240초에 다시 건 것(98.8)은 그 뒤로 지나가지 않았다
        self.assertEqual(got["chase"], [1, [[30.0, 99.9, "stop"], [300.0, 98.9, "end"]]])
        self.assertEqual(made(lambda s: 99.9, until=14460.0, lit=(239, 240), flow=lambda s: (0, 0))["lim"], dict.fromkeys(RESTS, [0, []]))      # 4시간이 되면 더 사지 않는다


# ---------------------------------------------------------------- 표
def seen(on=(), unknown=(), stand=300.0, part=(500, 500), chg=0.0, rel=0.0, spread=0.1, step=0.05, low5=None):
    """한 줄의 before. on · unknown = 켜진 · 모르는 힘 표시, part = 1분 동안의 [산 쪽, 판 쪽], chg = 5분 움직임, rel = 시장과 댄 30분 움직임."""
    all_same = lambda x: {k: x for k in ("10", "30", "60", "300")}      # noqa: E731
    return {"chg": dict(all_same(0.0), **{"300": chg}), "bid": all_same(1.0), "ask": all_same(1.0), "flow": dict(all_same([500, 500]), **{"60": list(part)}), "usual": [500, 500], "rel": [0.0, rel], "spread": spread, "step": step, "low5": low5,
            "stand": stand, "signs": {k: [None if k in unknown else int(k in on), None if k in unknown else 1.0] for k in FORCES}}


def one(i, day=0, kind="signal", base=-1.2, cut=None, cause=None, signs=(), after=-0.3, stall=None, **more):
    """cause.jsonl 의 한 줄. cut · cause = 먼저 팔았을 때의 순이익 %(None = 지금처럼), stall = (판 초, 순이익 %)."""
    saw = [100.0, {k: [int(k in signs), None] for k in NAMES}] if cut is not None else None
    out = {k: [200.0, "stop", base] if x is None else [100.0, "cause", x] for k, x in (("base", None), ("cut", cut), ("cause", cause), ("stall", None))}
    if stall:
        out["stall"] = [stall[0], "stall", stall[1]]
    return dict({"id": "r%d" % i, "kind": kind, "m": "KRW-%d" % i, "t": T + 86400.0 * day + 600.0 * i, "at": {"on": 0}, "sig": {"score": 1.0}, "full": True, "hole": 5.0, "flow": 1, "rest": 1,
                 "out": out, "again": {k: [[], []] for k in oc.NEEDS}, "saw": saw, "after": {"cut": after, "cause": after, "stall": after}, "rise": {}, "when": {}, "tries": {},
                 "before": seen(), "went": [None, 200.0], "high": dict.fromkeys(("5", "30", "60", "240"), -0.3), "only": [0, []],
                 "pick": {k: [1, []] for k in PICKS}, "lim": {k: [0, []] for k in RESTS}}, **more)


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
        self.assertIn("신호 3번 가운데 −0.5% 밑에 15초 내려앉은 것 1번 · 1/14 까지 빼 둔 것 1 · 끝까지 못 본 것 2 · 체결 · 다른 종목 값이 모자라 뺀 것 2", sums.lines()[0])
        self.assertIn("(산 것 1 · 안 산 신호 2)", sums.lines(True)[0])
        before = self.table(rows, since=op.START, until=oc.CAUSE_FROM, loose=True)
        self.assertEqual((before.n, len(before.piles["모두", ][0])), (1, 1))
        self.assertEqual(self.table(rows, loose=True).n, 4)
        self.assertEqual(self.table([]).lines(), [])
        self.assertEqual(len(self.table([rows[3]]).lines()), 1)                                             # 셀 것이 없으면 왜 없는지만
        now_on, said, early = oc.report([one(0), one(2, t=oc.CAUSE_FROM - 1.0, rest=0)], T + 40 * 86400).split("\n■ 산 직후부터")[0].partition("\n\n(참고 — ")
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
            self.assertIn("%s %s(모두 5번)" % (oc.WAYS[k], op.won(x)), text)
        self.assertIsNone(self.table(rows[:2]).head_line())

    def test_when_the_three_signs_came(self):
        three = NAMES[:3]
        rows = [one(0, cut=-0.7, cause=-0.7, signs=three),                                                  # 12/31 12시 앞에 산 것은 나누지 않는다
                one(1, t=N, cut=-0.7, cause=-0.8, signs=three), one(2, t=N + 60, cut=-0.7, cause=-0.6, signs=NAMES, rise={"up": 99.9}), one(3, t=N + 120, cut=-0.7, cause=-1.0, signs=NAMES[:2], rise={"up": 100.0}),
                one(4, t=N + 180, cut=-0.7, cause=-0.9, signs=(), rise={"up": 30.0}), one(5, t=N + 240, cut=-0.7, signs=three)]      # 끝의 것은 표시 셋으로 팔지 않은 것(산 뒤의 기록이 다르면 그럴 수 있다)
        for r, sec in zip(rows, (100.0, 61.0, 61.5, 300.9, 301.5, 20.0)):
            r["saw"][0] = sec
        sums = self.table(rows)
        tail = " | 12/31 12시부터 내려앉은 때에 이미 셋 +0.50(2) · 나중에 셋 +0.25(2) | 한 번도 못 오르고 +0.30(2) · 올랐다 내려와서 +0.45(2)"
        self.assertTrue(sums.lines()[-1].endswith("돌아온 것 0" + tail), sums.lines()[-1])                    # 1번 +0.4 · 2번 +0.6 | 3번 +0.2(판 바로 그 초에 처음 오른 것은 못 오른 것이다) · 4번 +0.3
        self.assertTrue(sums.lines(True)[-1].endswith(tail))
        self.assertTrue(self.table(rows[:1]).lines()[-1].endswith("돌아온 것 0"))
        self.assertIn("\n  산 지 1분 안에 내려앉은 것의 무너진 표시: 0 ~ 1개 - · 2개 - · 3개 이상 +0.50(2 · 100%)\n  5분 안에 내려앉은 것의 무너진 표시: 0 ~ 1개 - · 2개 +0.50(1 · 100%) · 3개 이상 +0.50(2 · 100%)\n"
                      "  그 뒤에 내려앉은 것의 무너진 표시: 0 ~ 1개 +0.50(1 · 100%) · 2개 - · 3개 이상 -\n", "\n".join(sums.lines(True)))
        self.assertIn("으뜸 '표시 셋 이상이면 판다': 먼저 판 5번, 한 번에 " + op.verdict(sums.head_line()), sums.lines()[-1])      # 으뜸은 나누기 앞의 모두다

    def test_the_words_need_fourteen_days_thirty_sales_and_three_errors(self):
        good = [one(20 * d + i, d, cut=-0.7, cause=-0.7, signs=NAMES[:3], base=-1.2 if (i + d) % 9 else -0.9) for d in range(14) for i in range(3)]
        self.assertIn(" — 더 낫다 · 그 뒤 산 값", self.table(good).lines()[-1])
        self.assertNotIn("더 낫다", self.table([r for r in good if r["t"] < T + 12.5 * 86400]).lines()[-1])
        self.assertNotIn("더 낫다", self.table([one(20 * d, d, cut=-0.7, cause=-0.7, signs=NAMES[:3]) for d in range(14)]).lines()[-1])
        bad = [dict(r, out=dict(r["out"], base=[9.0, "turn", 0.4])) for r in good]
        self.assertIn("더 나쁘다", self.table([dict(r, out=dict(r["out"], cause=[8.0, "cause", -0.7 - 0.01 * (i % 7)])) for i, r in enumerate(bad)]).lines()[-1])


S, N = oc.SOON_FROM + 3600.0, oc.NOON + 3600.0


class SoonTables(unittest.TestCase):
    ROWS = [                                                 # (지금의 법: 판 초 · 순이익 %), 처음 오른 · 내린 · 본전 초, 15 · 30 · 60 · 120 · 300초의 (순이익 %, 표시 수), 표시가 둘 · 셋 · 넷이 된 첫 (초, 순이익 %), stall
        ((900.0, 0.6), dict(up=10.0, even=40.0), {15: (-0.10, 0), 30: (-0.05, 0), 60: (0.2, 0)}, {}, None),
        ((900.0, 0.4), dict(down=5.0, up=50.0, even=100.0), {5: (-0.45, None), 10: (-0.45, None), 15: (-0.50, 1), 30: (-0.40, 2), 60: (0.0, 0)}, {2: (30.0, -0.4)}, None),
        ((250.0, -1.2), dict(down=20.0), {15: (-0.25, 0), 30: (-0.60, 3), 60: (-0.70, 4), 120: (-0.80, 3), 300: (-1.80, 3)}, {2: (25.0, -0.5), 3: (30.0, -0.6), 4: (60.0, -0.7)}, (30.0, -0.6)),
        ((900.0, 0.5), dict(up=200.0, even=250.0), {15: (-0.30, 0), 30: (-0.30, 1), 60: (-0.30, 2), 120: (-0.35, 3), 300: (0.10, 0)}, {2: (20.0, -0.3), 3: (100.0, -0.35)}, (100.0, -0.35)),
        ((900.0, -1.1), dict(up=40.0, down=500.0), {15: (-0.15, 0), 30: (-0.15, 1), 60: (-0.05, 0)}, {2: (600.0, -0.8), 3: (700.0, -0.9)}, (700.0, -0.9)),
        ((900.0, -1.3), dict(), {15: None, 30: (-0.30, 1), 60: (-0.30, 0), 120: (-0.30, 0), 300: (-0.30, 0)}, {}, None)]

    def rows(self):
        out = []
        for i, ((sec, net), rise, when, tries, stall) in enumerate(self.ROWS):
            r = one(i, t=S + 600.0 * i, stall=stall, rise=rise, when={str(k): v and [float(k), 0.0, v[0], v[1]] for k, v in when.items()}, tries={str(k): list(v) for k, v in tries.items()}, after=0.6 if i == 3 else -0.1, kind="buy" if i < 2 else "signal")
            for k in ("base", "cut", "cause") + (() if stall else ("stall",)):
                r["out"][k] = [sec, "stop" if net < -1 else "turn", net]
            out.append(r)
        return out

    def table(self, rows, now=S + 40 * 86400, **more):
        sums = oc.Soon(now, **more)
        for r in rows:
            sums.add(r)
        return sums

    def test_the_numbers(self):
        sums = self.table(self.rows())
        text, table = sums.lines(), "\n".join(sums.lines(True))
        self.assertEqual(text, [
            "▶ 산 직후부터 보면: 12/31 10시부터의 신호 6번. 산 뒤 0.1% 오르기까지 15초 · 1분 · 5분 안: 끝내 이긴 3번의 33 · 67 · 100% ↔ 진 3번의 0 · 33 · 33%",
            "· 15초까지 못 오른 것 4번: 지금처럼 두면 이김 50% · 한 번 -0.35% ↔ 그때 팔면 -0.30%",               # 10초에 오른 것과 15초에 못 읽은 것은 뺀다
            "· 으뜸 '못 오르는데 표시가 셋이면 판다'(−0.5%를 안 기다림): 먼저 판 3번(1분 안 1), 한 번에 -0.017%p — 아직 모른다 · 돌아온 것 1 · 하루 " + op.won(0.6 + 0.4 - 0.6 - 0.35 - 0.9 - 1.3)
            + "(새 신호에만 다시 사면 " + op.won(0.6 + 0.4 - 0.6 - 0.35 - 0.9 - 1.3) + " · 지금 그대로 " + op.won(0.6 + 0.4 - 1.2 + 0.5 - 1.1 - 1.3) + ") | 15초에 이미 셋 - · 나중에 셋 -0.02(3) | 한 번도 못 오르고 -0.12(2) · 올랐다 내려와서 +0.20(1)"])
        for want in ("신호 6번(산 것 2 · 안 산 신호 4)\n",
                     "산 뒤 0.1% 오르기까지(1호가의 가운데) 5초 · 10초 · 15초 · 30초 · 1분 · 2분 · 5분 안: 끝내 이긴 3번의 0 · 33 · 33 · 33 · 67 · 67 · 100% ↔ 진 3번의 0 · 0 · 0 · 0 · 33 · 33 · 33%\n",
                     "산 뒤 0.1% 내리기까지(1호가의 가운데) 5초 · 10초 · 15초 · 30초 · 1분 · 2분 · 5분 안: 끝내 이긴 3번의 33 · 33 · 33 · 33 · 33 · 33 · 33% ↔ 진 3번의 0 · 0 · 0 · 33 · 33 · 33 · 33%\n",
                     "산 뒤 본전이 되기까지(매수 1호가에 팔고 수수료를 빼도 손해가 없다) 5초 · 10초 · 15초 · 30초 · 1분 · 2분 · 5분 안: 끝내 이긴 3번의 0 · 0 · 0 · 0 · 33 · 67 · 100% ↔ 진 3번의 0 · 0 · 0 · 0 · 0 · 0 · 0%\n",
                     "\n  처음부터 오름(15초 안): 1번 · 끝내 이김 100% · 한 번 +0.60%\n  내렸다가 오름: 1번 · 끝내 이김 100% · 한 번 +0.40%\n  제자리 있다가 오름: 2번 · 끝내 이김 50% · 한 번 -0.30%\n"
                     "  5분 안에 못 오르고 내림: 1번 · 끝내 이김 0% · 한 번 -1.20%\n  5분 동안 제자리: 1번 · 끝내 이김 0% · 한 번 -1.30%\n",
                     "\n  30초까지 못 오른 것 5번: 지금처럼 두면 이김 40% · 한 번 -0.54% ↔ 그때 팔면 -0.35% · 차이 +0.190%p\n    그때 켜진 표시 0 ~ 1개 3번: 지금처럼 두면 이김 33% · 한 번 -0.63% ↔ 그때 팔면 -0.25%\n"
                     "    그때 켜진 표시 2개 1번: 지금처럼 두면 이김 100% · 한 번 +0.40% ↔ 그때 팔면 -0.40%\n    그때 켜진 표시 3개 이상 1번: 지금처럼 두면 이김 0% · 한 번 -1.20% ↔ 그때 팔면 -0.60%\n",
                     "\n  5분까지 못 오른 것 1번: 지금처럼 두면 이김 0% · 한 번 -1.30% ↔ 그때 팔면 -0.30%",             # 250초에 손절된 것은 이미 팔렸다
                     "켜진 첫 때 판 것 − 지금처럼 둔 것: 2개 -0.15%p(4) · 3개 -0.02%p(3) · 4개 +0.50%p(1)\n",
                     "나눠 보면: 산 지 1분 안에 +0.60%p(1) · 5분 안에 -0.85%p(1) · 그 뒤에 +0.20%p(1) / 15초에 이미 셋 - · 나중에 셋 -0.02%p(3) / 한 번도 못 오른 것 -0.12%p(2) · 올랐다 내려온 것 +0.20%p(1)\n",
                     "\n  으뜸 '못 오르는데 표시가 셋이면 판다'(−0.5%를 안 기다림): 먼저 판 3번(1분 안 1), 한 번에 -0.017%p — 아직 모른다 · 그 뒤 산 값 +0.2% 위로 돌아온 것 1"):
            self.assertIn(want, table)
        self.assertNotIn("-1.80", table)                                                                   # 이미 팔린 뒤의 값은 쓰지 않는다
        self.assertEqual([table.count("  %s까지 못 오른 것 " % x) for x in ("5초", "10초", "15초", "30초", "1분", "2분", "5분")], [0, 0, 1, 1, 1, 1, 1])      # 15초 앞에는 표시를 보지 않는다

    def test_the_first_five_minutes_tell_the_course(self):
        for want, rise in ((0, dict(up=5.0, down=10.0)), (0, dict(up=15.0)), (1, dict(down=5.0, up=10.0)), (1, dict(down=200.0, up=300.0)), (2, dict(up=20.0)), (2, dict(up=300.9)), (3, dict(down=100.0, up=400.0)), (3, dict(down=300.0)), (4, dict(up=400.0)), (4, dict())):
            self.assertEqual(oc.course(rise), want, rise)

    def test_what_is_counted(self):
        rows = self.rows()
        old = {k: v for k, v in one(7, t=S + 7000.0).items() if k not in ("rise", "when", "tries")}          # 앞의 판이 적은 줄에는 산 직후의 것이 없다
        del old["out"]["stall"], old["again"]["stall"]
        more = [old, one(8, t=oc.SOON_FROM - 1.0), one(9, t=S, blind_until=S + 99 * 86400), one(10, t=S, full=False), one(11, t=S, flow=0), one(12, t=S, rest=0)]
        sums = self.table(rows + more)
        self.assertEqual((sums.n, sums.hidden, sums.short, sums.part, sums.kinds), (6, 1, 1, 3, [2, 4]))
        self.assertIn("신호 6번 · 뺀 것 5. 산 뒤", sums.lines()[0])
        self.assertIn("신호 6번(산 것 2 · 안 산 신호 4) · 1/14 까지 빼 둔 것 1 · 끝까지 못 본 것 1 · 체결 · 다른 종목 값이 모자라거나 앞의 판이 적어 뺀 것 3", sums.lines(True)[0])
        self.assertEqual((self.table([]).lines(), self.table([one(1)]).lines(), len(self.table(more).lines())), ([], [], 1))
        early = oc.report([dict(one(3), flow=1)] + rows, S + 40 * 86400)                                    # 12/31 9시 앞의 것은 참고로만
        self.assertEqual([x.count("■ 산 직후부터 보면: ") for x in early.split("\n\n(참고 — 12/31 9시 앞에 산 것")], [1, 1])
        self.assertEqual(re.findall(r"산 직후부터 보면: \S+ \S+부터의 신호 (\d)번\(산 것 (\d)", early), [("6", "2"), ("1", "0")])

    def test_a_sale_right_after_buying_is_counted_with_what_was_bought_again(self):
        """먼저 팔고 다시 산 것까지 넣은 하루. 손해 보고 판 뒤 '새 신호에만' 은 다시 사지 않는다."""
        r = one(0, t=S, stall=(20.0, -0.4))
        r["again"]["stall"] = [[[60.0, 100.0, 300.0, "stall", -0.5, 0.0, 1.1], [360.0, 99.0, 900.0, "turn", 0.3, 300.0, 1.2]], []]
        sums = self.table([r])
        self.assertIn(" · 하루 " + op.won(-0.4 - 0.5 + 0.3) + "(새 신호에만 다시 사면 " + op.won(-0.4) + " · 지금 그대로 " + op.won(-1.2) + ") | 15초에 이미 셋 - · 나중에 셋 +0.80(1) | ", sums.lines()[-1])
        self.assertIn(") | 15초에 이미 셋 +0.80(1) · 나중에 셋 - | 한 번도 못 오르고 +0.80(1) · 올랐다 내려와서 -", self.table([one(0, t=S, stall=(19.9, -0.4))]).lines()[-1])      # 5초마다 읽으므로 20초 앞에 판 것이 15초에 본 것이다
        self.assertIn("손해 보고 판 종목은 새 신호에만 다시 하루에: 지금 그대로 %s(모두 1번) · 못 오르는데 표시가 셋이면 %s(모두 1번)\n" % (op.won(-1.2), op.won(-0.4)), "\n".join(sums.lines(True)))

    def test_the_words_need_fourteen_days_thirty_sales_and_three_errors(self):
        good = [one(20 * d + i, t=S + 86400.0 * d + 600 * i, stall=(20.0, -0.4 - 0.01 * i)) for d in range(14) for i in range(3)]
        self.assertIn(" — 더 낫다 · ", self.table(good).lines()[-1])
        self.assertIn(" — 아직 모른다 · ", self.table(good[:39]).lines()[-1])


class BeforeTables(unittest.TestCase):
    LEG = [300.0, 100.0, 900.0, "turn"]
    ROWS = [                                                 # 지금의 법으로 순이익 %, [+0.5% 에 간 초, −1% 에 간 초], 직전의 모습, 5 · 30 · 60 · 240분 안의 고점, only
        (0.6, [300.0, None], dict(low5=0.1, on=FORCES[:3], stand=600.0, part=(700, 300), chg=0.3, rel=0.5, spread=0.10), (0.5, 0.7, 0.7, 0.7), [1, []]),
        (0.4, [500.0, 2000.0], dict(low5=0.0, on=FORCES[1:], stand=480.0, part=(600, 400), chg=0.1, rel=0.3, spread=0.15), (0.1, 0.5, 0.5, 0.5), [1, []]),
        (-1.2, [None, 200.0], dict(low5=-0.2, on=FORCES[2:], stand=120.0, part=(500, 500), chg=0.0, rel=None, spread=0.25), (-0.2, -0.2, -0.2, 0.49), [1, [LEG + [0.2, 240.0, 1.2]]]),
        (-1.2, [400.0, 100.0], dict(low5=-0.1, on=FORCES[:1], stand=60.0, part=(0, 0), chg=-0.2, rel=-0.1, spread=0.30), (-0.3, 0.6, 0.6, 0.6), [0, []]),
        (-1.1, [None, 900.0], dict(low5=-0.3, on=FORCES[3:], stand=30.0, part=(300, 700), chg=None, rel=0.1, spread=0.20), (-0.2, -0.2, -0.2, -0.2), [0, [LEG + [0.3, 240.0, 1.2]]]),
        (0.5, [800.0, None], dict(low5=0.4, unknown=FORCES[1:2], stand=300.0, part=(450, 550), chg=0.2, rel=0.0, spread=0.05), (0.0, 0.4975, 0.6, 0.6), [0, []])]

    def rows(self):
        return [one(i, t=S + 600.0 * i, base=net, went=went, before=seen(**look), high=dict(zip(("5", "30", "60", "240"), high)), only=only, kind="buy" if i < 2 else "signal") for i, (net, went, look, high, only) in enumerate(self.ROWS)]

    def table(self, rows, now=S + 40 * 86400, **more):
        sums = oc.Before(now, **more)
        for r in rows:
            sums.add(r)
        return sums

    def test_the_numbers(self):
        sums = self.table(self.rows())
        self.assertEqual(sums.lines(), [
            "▶ 사기 직전의 모습: 12/31 10시부터의 신호 6번. −1%보다 먼저 +0.5%(수수료 빼고)에 간 3번 ↔ 못 간 3번의 가운데값: 매수벽이 버틴 시간 8.0 ↔ 1.0분 · 1분 동안 산 쪽 몫 60 ↔ 40% · 5분 움직임 +0.20 ↔ -0.10% · 시장과 댄 30분 움직임 +0.30 ↔ +0.00%p · 호가 차이 0.10 ↔ 0.25%",
            "· 힘 표시(매수벽 버팀 · 맞고도 다시 참 · 받아내며 안 밀림 · 매도벽 먹힘 · 시장보다 셈) 0 ~ 1개 -0.35%(2번 · 간 것 50%) · 2개 -1.10%(1번 · 간 것 0%) · 3개 이상 -0.07%(3번 · 간 것 67%)",
            "· 으뜸 '셋 이상이면 산다': 그 밖의 것보다 한 번에 +0.533%p — 아직 모른다 · 그것만 사면 하루 " + op.won(0.6 + 0.4 - 1.2 + 0.2 + 0.3) + "(모두 5번 · 한 번 +0.06%) ↔ 지금 그대로 " + op.won(-2.0) + "(모두 6번 · 한 번 -0.33%)"])
        table = "\n".join(sums.lines(True))
        for want in ("■ 사기 직전의 모습: 12/31 10시부터의 신호 6번(산 것 2 · 안 산 신호 4)\n  산 뒤 4시간 안에 −1%보다 먼저 +0.5%(수수료 빼고)에 간 3번 ↔ 못 간 3번의 가운데값",
                     "\n  매수벽이 버틴 시간 8.0 ↔ 1.0분 · +1.67%p\n",         # (0.6 + 0.4 + 0.5 − (−1.2 − 1.2 − 1.1)) ÷ 3
                     "\n  시장과 댄 30분 움직임 +0.30 ↔ +0.00%p · +0.32%p\n",  # 모르는 하나를 뺀 다섯: (0.6 + 0.4 − 1.1) ÷ 3 − (0.5 − 1.2) ÷ 2
                     "\n  호가 차이가 몇 칸 2.0 ↔ 5.0칸 · -1.67%p\n",
                     "\n  5분 저점이 그 앞 5분의 것보다 +0.10 ↔ -0.20% · +1.67%p\n",
                     "\n  매수 잔량이 10초 전의 1.00 ↔ 1.00배\n",              # 다 같으면 가를 수 없다
                     "−1% 를 먼저 갔는지 따지지 않고 5 · 30 · 60 · 240분 안의 고점이 +0.5%(수수료 빼고)를 넘은 것: 모두 17 · 67 · 67 · 67% | 힘 표시 셋 이상 33 · 67 · 67 · 67% ↔ 그 밖 0 · 67 · 67 · 67%\n",
                     "\n  힘 표시 '매수벽 버팀': 켜졌을 때 -0.30%(2번 · 간 것 50%) ↔ 아닐 때 -0.35%(4번 · 간 것 50%)\n",
                     "\n  힘 표시 '맞고도 다시 참': 켜졌을 때 +0.50%(2번 · 간 것 100%) ↔ 아닐 때 -1.17%(3번 · 간 것 0%)\n",      # 모르는 것은 어느 쪽에도 넣지 않는다
                     "\n  지금 그대로와 대면: 지금보다 하루 " + op.won(0.3 + 2.0)):
            self.assertIn(want, table)
        self.assertEqual(table.count("\n") + 1, 2 + len(oc.MEASURES) + 1 + 5 + 3)

    def test_what_is_counted(self):
        rows = self.rows()
        old = {k: v for k, v in one(7, t=S + 7000.0).items() if k not in ("before", "went", "high", "only")}      # 앞의 판이 적은 줄에는 사기 직전의 것이 없다
        more = [old, one(8, t=oc.SOON_FROM - 1.0), one(9, t=S, blind_until=S + 99 * 86400), one(10, t=S, full=False), one(11, t=S, flow=0), one(12, t=S, rest=0)]
        sums = self.table(rows + more)
        self.assertEqual((sums.n, sums.hidden, sums.short, sums.part, sums.kinds), (6, 1, 1, 3, [2, 4]))
        self.assertIn("신호 6번 · 뺀 것 5. −1%보다", sums.lines()[0])
        self.assertIn("신호 6번(산 것 2 · 안 산 신호 4) · 1/14 까지 빼 둔 것 1 · 끝까지 못 본 것 1 · 체결 · 다른 종목 값이 모자라거나 앞의 판이 적어 뺀 것 3\n", "\n".join(sums.lines(True)))
        self.assertEqual((self.table([]).lines(), self.table([one(1)]).lines(), len(self.table(more).lines())), ([], [], 1))
        early = oc.report([one(3)] + rows, S + 40 * 86400)   # 12/31 9시 앞의 것은 참고로만
        self.assertTrue(early.startswith("■ 사기 직전의 모습: 12/31 10시부터의 신호 6번"))
        self.assertEqual([x.count("■ 사기 직전의 모습: ") for x in early.split("\n\n(참고 — 12/31 9시 앞에 산 것")], [1, 1])

    def test_one_side_alone(self):
        rows = self.rows()
        for few, want in (([rows[0]], "간 1번 ↔ 못 간 0번의 가운데값: 매수벽이 버틴 시간 10.0 ↔ -분"), ([rows[3]], "간 0번 ↔ 못 간 1번의 가운데값: 매수벽이 버틴 시간 - ↔ 1.0분 · 1분 동안 산 쪽 몫 - ↔ -%")):
            sums = self.table(few)
            self.assertIsNone(sums.head_line())              # 견줄 무리가 없으면 으뜸의 말도 없다
            self.assertIn(want, sums.lines()[0])
            self.assertTrue(sums.lines()[-1].startswith("· 으뜸 '셋 이상이면 산다': 그것만 사면 하루 "))
            self.assertGreater(len(sums.lines(True)), 30)
        self.assertIn("그것만 사면 하루 +0원(모두 0번) ↔ 지금 그대로 " + op.won(-1.2) + "(모두 1번 · 한 번 -1.20%)", self.table([rows[3]]).lines()[-1])

    def test_the_words_need_fourteen_days_thirty_of_each_and_three_errors(self):
        good = [one(20 * d + i, t=S + 86400.0 * d + 600 * i, base=(0.3 if i < 3 else -0.4) - 0.01 * (d % 3), before=seen(on=FORCES[:3] if i < 3 else FORCES[:2])) for d in range(14) for i in range(6)]
        self.assertIn("그 밖의 것보다 한 번에 +0.700%p", self.table(good).lines()[-1])
        self.assertIn(" — 더 낫다 · 그것만", self.table(good).lines()[-1])
        self.assertIn(" — 아직 모른다 · 그것만", self.table(good[:-6]).lines()[-1])                          # 열사흘
        self.assertIn(" — 아직 모른다 · 그것만", self.table([r for r in good if int(r["id"][1:]) % 20 != 0]).lines()[-1])      # 셋 이상인 것이 28번뿐


class PairTables(unittest.TestCase):
    FOUR = {(1, 1): (0.6, 0.2, -1.2), (1, 0): (-1.1, 0.4), (0, 1): (-1.3,), (0, 0): (0.5, -1.2)}                # {(호가 차이, 저점): 지금의 법으로 순이익 %}

    def rows(self, days=1, start=N):
        out = []
        for d in range(days):
            for (tight, low), nets in self.FOUR.items():
                for net in nets:
                    again = [[600.0, 100.0, 900.0, "turn", 0.3, 600.0, 1.1]]
                    pick = {"tight": [tight, [] if tight else again], "low": [low, [] if low else again], "both": [tight * low, []]}      # 처음에 안 맞은 것은 나중에 한 번 샀다(both 는 끝내 안 샀다)
                    i = len(out)
                    out.append(one(i, t=start + 86400.0 * d + 600.0 * (i % 8), base=net, went=[100.0 if net > 0 else None, 200.0], pick=pick, before=seen(low5=0.1 if low else -0.1), kind="buy" if i % 8 < 3 else "signal"))
        return out

    def table(self, rows, now=N + 40 * 86400, **more):
        sums = oc.Pair(now, **more)
        for r in rows:
            sums.add(r)
        return sums

    def test_the_numbers(self):
        sums, w = self.table(self.rows()), op.won
        both, now, extra = -0.4, -0.4 - 0.7 - 1.3 - 0.7, 0.3
        self.assertEqual(sums.lines(), [
            "▶ 호가 차이 0.2% 안과 5분 저점 유지를 함께 보면: 12/31 13시부터의 신호 8번. 처음 신호의 한 번 평균: 둘 다 맞음 -0.13%(3번 · 간 것 67%) · 호가 차이만 -0.35%(2번 · 간 것 50%) · 저점만 -1.30%(1번 · 간 것 0%) · 둘 다 아님 -0.35%(2번 · 간 것 50%)",
            "· 으뜸 '호가 차이가 맞을 때 저점도 맞으면': 깨진 것보다 한 번에 +0.217%p — 아직 모른다 · 그것만 사면 하루 둘 다 " + w(both) + "(모두 3번 · 한 번 -0.13%) · 호가 차이만 보면 " + w(both - 0.7 + 3 * extra) + "(모두 8번 · 한 번 -0.02%)"
            " · 저점만 보면 " + w(both - 1.3 + 4 * extra) + "(모두 8번 · 한 번 -0.06%) ↔ 지금 그대로 " + w(now) + "(모두 8번 · 한 번 -0.39%)"])
        table = sums.lines(True)
        self.assertEqual((len(table), table[1][2:]), (5, sums.lines()[1][2:]))
        self.assertTrue(table[0].startswith("■ 호가 차이 0.2% 안과 5분 저점 유지를 함께 보면: 12/31 13시부터의 신호 8번(산 것 3 · 안 산 신호 5). 처음 신호의"))
        for x, k, diff in zip(table[2:], ("둘 다", "호가 차이만 보면", "저점만 보면"), (both - now, both - 0.7 + 3 * extra - now, both - 1.3 + 4 * extra - now)):
            self.assertTrue(x.startswith("  지금 그대로와 대면(%s): 지금보다 하루 %s · " % (k, w(diff))), x)
            self.assertIn(" · 이김 ", x)

    def test_as_it_is_now_buys_again_at_once(self):
        """'지금 그대로'에는 판 뒤 바로 다시 산 것까지 든다(새 신호에만 산 것이 아니다)."""
        r = one(0, t=N, base=-1.0)
        r["again"]["base"] = [[[600.0, 100.0, 900.0, "turn", 0.3, 600.0, 1.1]], []]
        self.assertTrue(self.table([r]).lines()[-1].endswith("지금 그대로 %s(모두 2번 · 한 번 -0.35%%)" % op.won(-0.7)))

    def test_what_is_counted(self):
        rows = self.rows()
        old, older = one(20, t=N), one(21, t=N, pick=None)                                                  # 앞의 판이 적은 것 · 살 때의 모습이 없는 것
        del old["pick"]
        sums = self.table(rows + [old, older, one(22, t=oc.NOON - 1.0), one(23, t=N, blind_until=N + 99 * 86400), one(24, t=N, full=False), one(25, t=N, rest=0)])
        self.assertEqual((sums.n, sums.hidden, sums.short, sums.part, sums.kinds), (8, 1, 1, 3, [3, 5]))
        self.assertIn("신호 8번 · 뺀 것 5. 처음", sums.lines()[0])
        self.assertIn("신호 8번(산 것 3 · 안 산 신호 5) · 1/14 까지 빼 둔 것 1 · 끝까지 못 본 것 1 · 체결 · 다른 종목 값이 모자라거나 앞의 판이 적어 뺀 것 3. 처음", sums.lines(True)[0])
        self.assertEqual((self.table([]).lines(), self.table([old]).lines()), ([], ["▶ 호가 차이 0.2% 안과 5분 저점 유지를 함께 보면: 12/31 12시부터의 신호 0번 · 체결 · 다른 종목 값이 모자라거나 앞의 판이 적어 뺀 것 1"]))
        lone = self.table([r for r in rows if r["pick"]["tight"][0] and not r["pick"]["low"][0]])            # 견줄 무리가 없으면 으뜸의 말도 없다
        self.assertTrue(lone.lines()[1].startswith("· 으뜸 '호가 차이가 맞을 때 저점도 맞으면': 그것만 사면 하루 둘 다 +0원(모두 0번) · "))
        self.assertIn("둘 다 맞음 - · 호가 차이만 -0.35%(2번 · 간 것 50%) · 저점만 - · 둘 다 아님 -", lone.lines()[0])
        self.assertEqual(len(lone.lines(True)), 4)           # 한 번도 사지 않은 것은 대면 줄이 없다

    def test_a_low_that_is_not_known_is_not_a_broken_low(self):
        """5분 저점을 모르는 신호(값이 모자라다)는 깨진 쪽에 넣지 않는다. 앞의 판은 그것도 0 으로 적었다(제3세션 1/1)."""
        rows, want = self.rows(), self.table(self.rows()).lines()
        dim = [one(30 + i, t=N + 7000.0 + i, base=-3.0, pick={"tight": [tight, []], "low": [low, []], "both": [low, []]}, before=seen(low5=None)) for i, (tight, low) in enumerate(((1, 0), (0, 0), (1, None)))]
        sums = self.table(rows + dim)
        self.assertEqual(sums.lines()[0], want[0].replace("신호 8번", "신호 11번") + " · 저점을 모르는 것 3번")
        self.assertEqual(sums.head_line(), self.table(rows).head_line())
        self.assertEqual((sums.n, sums.line["both", False].done().n), (11, 3))      # 모르면 사지 않는다
        older = one(40, t=N, pick={"tight": [1, []], "low": [0, []], "both": [0, []]})      # 저점의 값을 적기 앞의 판
        del older["before"]["low5"]
        self.assertEqual(oc.tight_low(older), (1, 0))

    def test_a_purchase_confirmed_late_is_counted_apart(self):
        rows = self.rows()
        sums = self.table(rows + [one(30, t=N, lag=10.0, pick=None), one(31, t=oc.NOON - 1.0, lag=10.0, pick=None)])
        self.assertEqual((sums.n, sums.late, sums.part), (8, 1, 0))
        self.assertIn("신호 8번 · 뺀 것 1. 처음", sums.lines()[0])
        self.assertIn(" · 늦게 확인된 매수 1. 처음", sums.lines(True)[0])
        for x in (oc.Before, oc.Limit):                      # 사는 쪽의 표는 다 그렇고, 산 뒤를 보는 표는 그대로 센다
            sums = x(N + 40 * 86400)
            sums.add(one(30, t=N, lag=10.0))
            self.assertEqual((sums.n, sums.late), (0, 1))
        for x in (oc.Table, oc.Soon):
            sums = x(N + 40 * 86400)
            sums.add(one(30, t=N, lag=10.0))
            self.assertEqual((sums.n, sums.late), (1, 0))

    def test_the_words_need_fourteen_days_thirty_of_each_and_three_errors(self):
        good = [one(20 * d + i, t=N + 86400.0 * d + 600 * i, base=(0.3 if i < 3 else -0.4) - 0.01 * (d % 3), pick={"tight": [1, []], "low": [int(i < 3), []], "both": [int(i < 3), []]}, before=seen(low5=0.1 if i < 3 else -0.1)) for d in range(14) for i in range(6)]
        self.assertIn("깨진 것보다 한 번에 +0.700%p", self.table(good).lines()[-1])
        self.assertIn(" — 더 낫다 · 그것만", self.table(good).lines()[-1])
        self.assertIn(" — 아직 모른다 · 그것만", self.table(good[:-6]).lines()[-1])
        self.assertIn(" — 아직 모른다 · 그것만", self.table([r for r in good if int(r["id"][1:]) % 20 != 3 and r["t"] < N + 9.5 * 86400]).lines()[-1])


C = oc.CLUE_FROM + 3600.0


class ClueTables(unittest.TestCase):
    LEG = [600.0, 100.0, 900.0, "turn", 0.3, 600.0, 1.1]
    ROWS = [                                                 # 지금의 법으로 순이익 %, 1분 · 5분의 [산 쪽, 판 쪽], 호가 차이가 맞나, 5분 저점, [늘고 있을 때만 · 둘 다 어긋난 것만 거르기]로 그 밖에 산 것의 수
        (0.6, [60, 40], [200, 300], 1, 0.1, (0, 0)), (-1.2, [90, 10], [500, 500], 0, -0.1, (1, 1)), (0.4, [50, 50], [300, 200], 0, 0.0, (1, 0)), (-1.1, [40, 60], [200, 300], 1, -0.2, (0, 0)), (-1.3, [0, 0], [300, 200], 0, None, (0, 0)),
        (-1.2, [10, 90], [50, 450], 0, -0.3, (0, 0))]

    def rows(self, t=C):
        out = []
        for i, (net, near, five, tight, low, (a, b)) in enumerate(self.ROWS):
            look = dict(seen(low5=low), flow={"10": [0, 0], "30": [0, 0], "60": near, "300": five})
            turn, either = oc.gains(look), int(tight or low is None or low >= 0)
            pick = {"tight": [tight, []], "low": [None if low is None else int(low >= 0), []], "both": [0, []], "either": [either, [self.LEG] * b]}
            out.append(one(i, t=t + 600.0 * i, base=net, went=[100.0 if net > 0 else None, 200.0], before=look, turn=[turn, [self.LEG] * a], pick=pick, kind="buy" if i < 2 else "signal"))
        return out

    def table(self, rows, now=C + 40 * 86400, **more):
        sums = oc.Clue(now, **more)
        for r in rows:
            sums.add(r)
        return sums

    def test_the_numbers(self):
        rows, w = self.rows(), op.won
        self.assertEqual([r["turn"][0] for r in rows], [1, 1, 0, 0, None, 0])      # 0.6 ↔ 0.35 · 0.9 ↔ 0.46 · 0.5 ↔ 0.625 · 0.4 ↔ 0.4(그대로) · 체결 없음 · 0.1 ↔ 0.1
        sums, now = self.table(rows), 0.6 - 1.2 + 0.4 - 1.1 - 1.3 - 1.2
        text = sums.lines()
        self.assertEqual(text[0], "▶ 1/1에 더한 사는 조건 둘: 01/01 16시부터의 신호 6번. 지금 그대로 하루 %s(모두 6번 · 한 번 -0.63%%)" % w(now))
        self.assertEqual(text[1], "· 으뜸 '산 쪽 몫이 늘고 있을 때만 산다': 늘고 있던 것 -0.30%%(2번 · 간 것 50%%) ↔ 아닌 것 -0.63%%(3번 · 간 것 33%%) · 모르는 것 1번, 한 번에 +0.333%%p — 아직 모른다 | 하루 %s(모두 4번 · 한 번 +0.00%%), 지금의 67%%만큼 산다"
                         % w(0.6 - 1.2 + 0.3 + 0.3))
        self.assertEqual(text[2], "· 으뜸 '호가 차이도 넓고 5분 저점도 낮아진 것만 안 산다': 남긴 것 -0.03%%(3번 · 간 것 67%%) ↔ 거른 것 -1.20%%(2번 · 간 것 0%%) · 모르는 것 1번, 한 번에 +1.167%%p — 아직 모른다 | 하루 %s(모두 5번 · 한 번 -0.22%%), 지금의 83%%만큼 산다"
                         % w(0.6 + 0.3 + 0.4 - 1.1 - 1.3))      # 넓은데 저점을 모르는 것은 사지만(−1.3) 견주는 데는 넣지 않는다
        table = sums.lines(True)
        self.assertEqual((len(text), [x[:2] for x in table], [x[2:] for x in (table[1], table[3])]), (3, ["■ ", "  ", "  ", "  ", "  "], [x[2:] for x in text[1:]]))
        self.assertTrue(table[0].startswith("■ 1/1에 더한 사는 조건 둘: 01/01 16시부터의 신호 6번(산 것 2 · 안 산 신호 4). 지금 그대로 하루 "))
        for x, diff in ((table[2], 0.0 - now), (table[4], -1.1 - now)):
            self.assertTrue(x.startswith("  지금 그대로와 대면: 지금보다 하루 %s · " % w(diff)), x)
        self.assertEqual([round(sums.head_line(k)[0], 4) for k in ("turn", "either")], [0.3333, 1.1667])

    def test_what_is_counted(self):
        rows = self.rows()
        old = one(20, t=C)                                   # 앞의 판이 적은 것
        sums = self.table(rows + [old, one(21, t=C, turn=[1, []], pick=None), dict(rows[0], id="x1", t=oc.CLUE_FROM - 1.0), dict(rows[0], id="x2", blind_until=C + 99 * 86400), dict(rows[0], id="x3", full=False), dict(rows[0], id="x4", lag=5.0)])
        self.assertEqual((sums.n, sums.hidden, sums.short, sums.part, sums.late, sums.kinds), (6, 1, 1, 2, 1, [2, 4]))
        self.assertIn("신호 6번 · 뺀 것 5. 지금", sums.lines()[0])
        self.assertEqual((self.table([]).lines(), self.table([old]).lines()), ([], ["▶ 1/1에 더한 사는 조건 둘: 01/01 15시부터의 신호 0번 · 체결 · 다른 종목 값이 모자라거나 앞의 판이 적어 뺀 것 1"]))
        lone = self.table(rows[4:5])                         # 모르는 것 하나뿐: 견줄 것이 없다
        self.assertEqual(lone.lines()[1], "· 으뜸 '산 쪽 몫이 늘고 있을 때만 산다': 늘고 있던 것 - ↔ 아닌 것 - · 모르는 것 1번 | 하루 +0원(모두 0번), 지금의 0%만큼 산다")
        self.assertEqual(len(lone.lines(True)), 4)           # 한 번도 사지 않은 것은 대면 줄이 없다

    def test_the_words_need_fourteen_days_thirty_of_each_and_three_errors(self):
        grow, fall = [dict(seen(low5=x), flow={"10": [0, 0], "30": [0, 0], "60": near, "300": [500, 500]}) for near, x in (([60, 40], 0.1), ([40, 60], -0.1))]
        good = [one(20 * d + i, t=C + 86400.0 * d + 600 * i, base=(0.3 if i < 3 else -0.4) - 0.01 * (d % 3), before=grow if i < 3 else fall, turn=[int(i < 3), []], pick={k: [int(i < 3), []] for k in PICKS}) for d in range(14) for i in range(6)]
        for rows, word in ((good, "더 낫다"), (good[:-6], "아직 모른다"), ([r for r in good if int(r["id"][1:]) % 20 != 3 and r["t"] < C + 9.5 * 86400], "아직 모른다")):
            for x in self.table(rows).lines()[1:]:
                self.assertIn(", 한 번에 +0.700%p(±", x)
                self.assertIn(" — %s | 하루 " % word, x)


class LimitTables(unittest.TestCase):
    ROWS = [                                                 # 바로 샀으면 순이익 %, [limit 으로 처음 것이 체결됐으면 순이익 %, front 로, chase 로 바로 산 것], 산 종류
        (0.6, None, 0.8, 0.5, "buy"), (0.4, None, None, 0.3, "signal"), (-1.2, -1.0, -1.0, None, "signal"), (-1.1, -0.9, -0.9, None, "signal"), (0.5, 0.7, 0.75, None, "buy")]

    def rows(self):
        leg = lambda sec, net: [sec, 99.9, 900.0, "turn", net, 0.0, 1.2]      # noqa: E731
        out = []
        for i, (now, through, front, chase, kind) in enumerate(self.ROWS):
            lim = {"limit": [int(through is not None), [leg(30.0, x) for x in [through] if x is not None] + ([leg(1200.0, 0.2)] if i == 1 else [])],      # 처음 것이 체결 안 된 둘째는 나중에 하나 샀다
                   "front": [int(front is not None), [leg(20.0, x) for x in [front] if x is not None]], "chase": [int(through is not None), [leg(30.0, through) if through is not None else leg(60.0, chase)]]}
            out.append(one(i, t=N + 600.0 * i, base=now, went=[100.0 if now > 0 else None, 200.0], lim=lim, kind=kind))
        return out

    def table(self, rows, now=N + 40 * 86400, **more):
        sums = oc.Limit(now, **more)
        for r in rows:
            sums.add(r)
        return sums

    def test_the_numbers(self):
        sums, w = self.table(self.rows()), op.won
        day = "하루에(다시 산 것까지): 지금 그대로 " + w(-0.8) + "(모두 5번 · 한 번 -0.16%) · 지정가만 " + w(-1.0) + "(모두 4번 · 한 번 -0.25%) · 안 되면 바로 사기 " + w(-0.4) + "(모두 5번 · 한 번 -0.08%) · 줄 맨 앞이었으면 " + w(-0.35) + "(모두 4번 · 한 번 -0.09%)"
        self.assertEqual(sums.lines(), [
            "▶ 지정가로 샀으면(신호 때의 매수 1호가에 걸어 60초, 안 되면 안 산다): 12/31 13시부터의 신호 5번. 체결 3번(60%): 그 값에 산 것 -0.40% ↔ 그것들을 바로 샀으면 -0.60% · 체결 안 된 것을 바로 샀으면 +0.50%",
            "· " + day, "· 으뜸 '지정가로 산 것 − 모두 바로 산 것': 한 번에 -0.240%p — 아직 모른다 · 줄 맨 앞이었으면(가장 좋게 본 것) 4번에 -0.09%"])
        table = sums.lines(True)
        self.assertEqual(table[:4], [
            "■ 지정가로 샀으면(신호 때의 매수 1호가에 걸어 60초, 안 되면 안 산다): 12/31 13시부터의 신호 5번(산 것 2 · 안 산 신호 3)",
            "  값이 지나갔을 때만 산 것으로 치면(가장 나쁘게 본 것) — 체결 3번(60%): 그 값에 산 것 -0.40% ↔ 그것들을 바로 샀으면 -0.60% · 체결 안 된 것을 바로 샀으면 +0.50% · 아낀 것 +0.200%p · 간 것 33% ↔ 100%",
            "  줄 맨 앞에 서 있었으면(가장 좋게 본 것) — 체결 4번(80%): 그 값에 산 것 -0.09% ↔ 그것들을 바로 샀으면 -0.30% · 체결 안 된 것을 바로 샀으면 +0.40% · 아낀 것 +0.213%p · 간 것 50% ↔ 100%", "  " + day])
        self.assertEqual((len(table), [x.split("): ")[0] for x in table[4:7]], table[7]), (8, ["  지금 그대로와 대면(지정가만", "  지금 그대로와 대면(안 되면 바로 사기", "  지금 그대로와 대면(줄 맨 앞이었으면"], "  으뜸 '지정가로 산 것 − 모두 바로 산 것': 한 번에 -0.240%p — 아직 모른다"))
        self.assertIn("지금보다 하루 " + w(-0.2), table[4])

    def test_what_is_counted(self):
        rows = self.rows()
        old = one(20, t=N)
        del old["lim"]
        sums = self.table(rows + [old, one(22, t=oc.NOON - 1.0), one(23, t=N, blind_until=N + 99 * 86400), one(24, t=N, full=False), one(25, t=N, flow=0)])
        self.assertEqual((sums.n, sums.hidden, sums.short, sums.part, sums.kinds), (5, 1, 1, 2, [2, 3]))
        self.assertIn("신호 5번 · 뺀 것 4. 체결 3번", sums.lines()[0])
        self.assertEqual((self.table([]).lines(), len(self.table([old]).lines())), ([], 1))
        never = self.table([one(i, t=N + i, lim={k: [0, []] for k in RESTS}) for i in range(3)])             # 하나도 체결되지 않았으면 으뜸이 없다
        self.assertIsNone(never.head_line())
        self.assertEqual(never.lines()[1:], ["· 하루에(다시 산 것까지): 지금 그대로 " + op.won(-3.6) + "(모두 3번 · 한 번 -1.20%) · 지정가만 +0원(모두 0번) · 안 되면 바로 사기 +0원(모두 0번) · 줄 맨 앞이었으면 +0원(모두 0번)"])
        self.assertTrue(never.lines()[0].endswith("신호 3번. 체결 0번(0%) · 체결 안 된 것을 바로 샀으면 -1.20%"))
        self.assertEqual([x.split(" — ")[-1] for x in never.lines(True)[1:3]], ["체결 0번(0%) · 체결 안 된 것을 바로 샀으면 -1.20%"] * 2)
        always = self.table([r for r in rows if r["lim"]["limit"][0]])                                      # 모두 체결됐으면 안 된 것이 없다
        self.assertTrue(always.lines()[0].endswith("체결 3번(100%): 그 값에 산 것 -0.40% ↔ 그것들을 바로 샀으면 -0.60%"))
        self.assertTrue(always.lines(True)[1].endswith(" · 간 것 33% ↔ -"))

    def test_only_the_first_order_of_a_signal_is_compared(self):
        """처음 건 것끼리 견준다. 판 뒤에 다시 산 것은 하루 손익에만 든다."""
        legs = [[30.0, 99.9, 300.0, "turn", 0.4, 0.0, 1.2], [600.0, 99.9, 900.0, "stop", -1.3, 600.0, 1.2]]
        sums = self.table([one(0, t=N, base=0.2, lim={k: [1, legs] for k in RESTS})])
        self.assertTrue(sums.lines()[0].endswith("체결 1번(100%): 그 값에 산 것 +0.40% ↔ 그것들을 바로 샀으면 +0.20%"))
        self.assertIn("지정가만 %s(모두 2번 · 한 번 -0.45%%)" % op.won(-0.9), sums.lines()[1])
        self.assertIn("한 번에 +0.200%p", sums.lines()[2])

    def test_the_words_need_fourteen_days_thirty_of_each_and_three_errors(self):
        make = lambda i, d, net: one(20 * d + i, t=N + 86400.0 * d + 600 * i, base=-0.4 - 0.01 * (d % 3), lim=dict({k: [0, []] for k in RESTS}, limit=[int(i < 3), [[30.0, 99.9, 900.0, "turn", net, 0.0, 1.2]] * (i < 3)]))      # noqa: E731
        good = [make(i, d, 0.3) for d in range(14) for i in range(6)]
        self.assertIn("한 번에 +0.709%p", self.table(good).lines()[-1])      # 0.3 + 0.4 + 0.01 × 13/14
        self.assertTrue(self.table(good).lines()[-1].endswith(" — 더 낫다"))
        self.assertTrue(self.table(good[:-6]).lines()[-1].endswith(" — 아직 모른다"))
        self.assertTrue(self.table([make(i, d, -1.0) for d in range(14) for i in range(6)]).lines()[-1].endswith(" — 더 나쁘다"))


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
        self.assertEqual((steps, got), (7 + len(oc.PARTS), {"day": int(at // 86400), "lines": want.lines()}))      # 줄마다, 표마다 쉰다. 같은 번호는 한 번만 센다
        self.assertEqual(op.cause_lines(self.dir.name, at + 3.0), want.lines())
        for x in oc.morning(os.path.join(self.dir.name), at + 30 * 86400):                                   # 아침 글이 세는 날들보다 앞의 것은 세지 않는다
            self.assertIsNone(x)
        self.assertEqual(op.cause_lines(self.dir.name, at + 30 * 86400), [])
        soon = [one(20 + i, t=S + 600.0 * i, stall=(20.0, -0.4)) for i in range(3)] + [one(30 + i, t=N + 600.0 * i) for i in range(2)]      # 다음 날부터는 그 뒤에 시작한 것들도 붙는다
        self.write(rows + soon)
        collections.deque(oc.morning(self.dir.name, at + 86400), 0)
        sums = [x(at + 86400) for x in (oc.Before, oc.Pair, oc.Limit, oc.Table, oc.Soon)]                   # 사는 쪽이 먼저, 파는 쪽이 나중이다
        for r in rows + soon:
            for x in sums:
                x.add(r)
        self.assertEqual([(x.n, len(x.lines())) for x in sums], [(5, 3), (2, 2), (2, 2), (9, 4 - 1), (5, 3)])      # 체결된 것이 없고 표시 셋으로 먼저 판 것이 없어 그 으뜸 줄들은 없다
        self.assertEqual(op.cause_lines(self.dir.name, at + 86403.0), [y for x in sums for y in x.lines()])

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

    def test_each_part_counts_only_its_own_time(self):
        rows = [one(i, t=oc.CAUSE_FROM - 5000.0 + 600 * i) for i in range(2)] + [one(10 + i, t=oc.CAUSE_FROM + 600.0 * i) for i in range(3)] + [one(20 + i, t=S + 600.0 * i) for i in range(4)] + [one(30 + i, t=N + 600.0 * i) for i in range(6)]
        text = oc.report(rows + [one(40 + i, t=C + 600.0 * i, turn=[1, []]) for i in range(7)], S + 40 * 86400)
        got = [(x[2:4], int(re.search(r"신호 (\d+)번", x).group(1))) for x in text.split("\n") if x.startswith("■")]
        self.assertEqual(got, [("사기", 17), ("1/", 7), ("호가", 13), ("지정", 13), ("떨어", 3 + 17), ("산 ", 17), ("떨어", 2), ("사기", 2 + 3), ("산 ", 2 + 3), ("호가", 2 + 3 + 4), ("지정", 2 + 3 + 4)])      # 앞의 여섯이 세는 것, 나머지가 그 앞에 산 것(참고)
        self.assertEqual(re.findall(r"\(참고 — (\S+ \S+) 앞에 산 것", text), ["12/30 15시", "12/31 9시", "12/31 12시"])
        text = oc.report([dict(r, turn=[1, []]) for r in rows], S + 40 * 86400)              # 받은 것으로 처음부터 다시 셈하면 앞의 신호에도 1/1 에 더한 것이 있다: 참고로만 보인다
        self.assertRegex(text, r"\n\n\(참고 — 01/01 15시 앞에 산 것\. [^\n]*\n■ 1/1에 더한 사는 조건 둘: 12/30 13시부터의 신호 15번")

    def test_nothing_yet(self):
        code, text = self.run_it("--dir", os.path.join(self.dir.name, "없는 폴더"))
        self.assertEqual((code, text), (0, "12/30 15시부터 산 것 가운데 다 본 것이 아직 없다\n12/31 9시부터 산 것 가운데 다 본 것이 아직 없다\n"))


class Apart(unittest.TestCase):
    """기록만 한다: 매매 프로그램은 이 파일을 부르지 않고, 이 파일은 주문도 네트워크도 모른다."""

    def text(self, name):
        with open(os.path.join(PILOT, name), encoding="utf-8") as f:
            return f.read()

    def test_the_trading_program_does_not_know_it(self):
        for name in ("ob_live.py", "ob_pilot.py", "ob_ready.py"):
            self.assertNotIn("ob_cause", self.text(name), name)
        self.assertEqual([name for name in sorted(os.listdir(PILOT)) if name.endswith(".py") and re.search(r"(?:import|from) ob_cause", self.text(name))], ["ob_probe.py", "ob_tide.py"])
        used = set(re.findall(r"^\s*(?:import|from) (\w+)", self.text("ob_cause.py"), re.M))
        self.assertEqual(used - {"argparse", "array", "bisect", "gzip", "json", "os", "sys", "time", "collections"}, {"ob_paths"})
        self.assertNotRegex(self.text("ob_cause.py"), r"urlopen|requests|http|Authorization|create_order|ob\.fetch")

    def test_the_rules_were_fixed_before_the_first_signal_counted(self):
        self.assertEqual((oc.DROP, oc.HOLD, oc.NEED, oc.WIN, oc.THIN, oc.THICK, oc.HIT, oc.LONE), (0.005, 15, 3, 60, 0.8, 1.25, 2.0, -0.5))
        self.assertEqual((op.since_text(oc.CAUSE_FROM), op.since_text(oc.NOON)), ("12/30 15시", "12/31 12시"))
        self.assertEqual((oc.PAIR, oc.LIMITS, oc.WAIT, oc.OURS), ({"tight": ("tight",), "low": ("low",), "both": ("tight", "low")}, RESTS, 60, 6000.0))
        self.assertEqual([x.__name__ for x in oc.PARTS], ["Before", "Clue", "Pair", "Limit", "Table", "Soon"])
        self.assertEqual((op.since_text(oc.CLUE_FROM), oc.CLUE_FROM - op.START, oc.PICKS, op.TIGHT), ("01/01 15시", 4 * 86400 + 6 * 3600, PICKS, 0.2))
        self.assertEqual((oc.WAYS.keys() | oc.SOON_WAYS.keys(), oc.SIGNS.keys()), (oc.NEEDS.keys(), dict.fromkeys(NAMES).keys()))
        self.assertEqual((oc.SOON, oc.RISE, oc.YOUNG, oc.TIMES, oc.NEEDS["stall"], op.since_text(oc.SOON_FROM)), (15, 0.001, (0.93, 1.08), (5, 10, 15, 30, 60, 120, 300), 3, "12/31 9시"))
        self.assertEqual((oc.SPANS, oc.AVG, oc.STAND, oc.WALL, oc.EATEN, oc.GOAL, oc.HIGHS, tuple(oc.FORCE)), ((10, 30, 60, 300), 10, 300, 0.8, 0.9, 0.5, (5, 30, 60, 240), FORCES))


if __name__ == "__main__":
    unittest.main()
