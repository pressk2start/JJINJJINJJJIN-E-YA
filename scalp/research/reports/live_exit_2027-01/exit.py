#!/usr/bin/env python3
"""잠깐 지정가로 내놓고 안 되면 바로 팔았으면(샀으면) 얼마를 더 받았을지([탐색], plan.md 그대로. 서버 밖에서만 돌리고 주문은 없다).

  python3 exit.py <되살린 폴더> <작업 폴더>      작업 폴더에는 live_peak 의 stop_1.json(지금 법으로 다시 돌린 것)이 있어야 한다
"""
import glob
import gzip
import json
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("live_minute_2027-01", "live_peak_2027-01"):
    sys.path.insert(0, os.path.join(HERE, "..", d))
import minute as mi  # noqa: E402
import peak as pk  # noqa: E402

op, TOL, FEE, BIN, OURS = pk.op, 1e-9, 0.0005, 5, 6000.0
WAITS, LATE, GAP = (15, 30, 60, 120), 1798416000 + 3 * 86400, 30.0      # LATE = 12/31 09:00 KST, GAP = 기다린 뒤의 읽기가 이보다 늦으면(초) 세지 않는다
WAYS = {"front": "맨 앞", "back": "줄 뒤", "strict": "뚫려야"}
GOALS = (0.3, 0.5, 0.7, 1.0, 1.5, 2.0, 3.0)                  # 사자마자 걸어 두는 익절(수수료를 뺀 %)


class Path(object):
    """한 신호의 5초 줄과 5초 칸의 체결."""

    def __init__(self, path):
        self.head, rows = None, []
        for line in gzip.open(path, "rt", encoding="utf-8"):
            if line[0] == "[":
                x = json.loads(line)
                if x[1] and x[2] and (not rows or x[0] > rows[-1][0]):
                    rows.append((x[0], x[1], x[2], x[7] or 0.0, x[8] or 0.0))
            elif line.startswith('{"head"'):
                self.head = json.loads(line)["head"]
        self.a = np.array(rows, float).reshape(-1, 5)        # 초 · 매수 1호가 · 매도 1호가 · 앞 줄부터의 거래대금 · 마지막 체결가
        flow = os.path.join(os.path.dirname(path).replace(os.path.join("paths", "raw"), "flow"), os.path.basename(path).replace(".jsonl.gz", ".json.gz"))
        bins = json.load(gzip.open(flow, "rt", encoding="utf-8"))["bins"] if os.path.exists(flow) else []
        self.at, self.sums = np.array([b[0] for b in bins], float), np.cumsum([(0.0, 0.0)] + [(b[1], b[2]) for b in bins], axis=0)

    def done(self, sec, side):
        """sec 초까지 끝난 칸들의 산 쪽(0) · 판 쪽(1) 금액."""
        return self.sums[np.searchsorted(self.at, sec // BIN), side]

    def near(self, sec):
        """sec 초의 줄. 없으면 None."""
        k = int(np.searchsorted(self.a[:, 0], sec - 0.05))
        return k if k < len(self.a) and abs(self.a[k, 0] - sec) < 1.0 else None


def rest(p, k, sell, way, wait, part=None):
    """k 째 줄에서 지정가를 걸었으면 → (받은(낸) 값, 체결됐나). 끝내 모르면 None. part = [] 를 주면, 우리만 있는 값에 걸 수 있었을 때 그때까지 체결된 원을 적어 준다."""
    a, (sec, bid, ask) = p.a, p.a[k, :3]
    tick = op.step_of(bid)
    lone = way != "back" and ask - bid > 1.5 * tick          # 우리만 있는 값에 걸 수 있나
    px = (ask - tick if lone else ask) if sell else (bid + tick if lone else bid)
    hit, was, edge = 0.0, p.done(sec + BIN, 0 if sell else 1), ask if sell else bid      # 건 그 칸은 빼고 센다
    for j in range(k + 1, len(a)):
        now, b, s, paid, last = a[j]
        if part is not None and lone:
            part[:] = [hit]
        if now - sec > wait + 0.05:
            return (b if sell else s, False) if now - sec <= wait + GAP else None
        if (b >= px * (1 - TOL) or paid and last > px * (1 + TOL)) if sell else (s <= px * (1 + TOL) or paid and 0 < last < px * (1 - TOL)):
            return px, True                                  # 값이 우리 값을 지나갔다
        got = max(was, p.done(now, 0 if sell else 1))
        if min(edge, s) >= px * (1 - TOL) if sell else max(edge, b) <= px * (1 + TOL):
            hit += got - was
        was, edge = got, s if sell else b
        if way == "front" and lone and hit >= OURS:
            return px, True                                  # 이때 part 는 앞 줄까지의 것이다(다 팔린 것이라 쓰지 않는다)
    return None


def ahead(p, entry, was, goal, touch, turn):
    """사자마자 수수료를 빼고 goal% 남는 값에 걸어 뒀으면 → 순이익 %. touch = 닿으면 체결로 친다, turn = 꺾이면 파는 지금 법(was = [초, 까닭, 순이익])도 함께 둔다."""
    a, px = p.a[p.a[:, 0] > 0.05], entry * (1 + goal / 100.0) * (1 + FEE) / (1 - FEE)
    tick = op.step_of(px)
    px = np.ceil(px / tick - 1e-6) * tick
    hit = (a[:, 1] >= px * (1 - TOL)) | (a[:, 3] > 0) & (a[:, 4] >= px * (1 - TOL) if touch else a[:, 4] > px * (1 + TOL))
    end = (a[:, 1] <= entry * (1 - op.RULES[op.SELL][1]["stop"]) * (1 + op.ob.TOL)) | (a[:, 0] >= 4 * 3600 - 0.05)
    if turn:
        end |= a[:, 0] >= was[0] - 0.05
    i, j = (int(np.argmax(x)) if x.any() else len(a) for x in (hit, end))
    if i < j:
        return net(px, entry)
    return was[2] if turn and was[1] == "turn" else net(a[min(j, len(a) - 1), 1], entry)


def net(px, entry):
    return 100.0 * (px * (1 - FEE) / (entry * (1 + FEE)) - 1)


AFTER = (5, 30, 60, 300)                                     # 판 뒤 몇 초


def drift(p, k):
    """판 때의 (1호가 가운데가 산 때보다 몇 %, 매수 1호가가 산 값보다 몇 %)와 판 뒤 매수 1호가가 움직인 %(산 값에 댄 것)."""
    a, e, out = p.a, p.head["entry"], [100.0 * ((p.a[k, 1] + p.a[k, 2]) / (p.head["bb"] + p.head["ba"]) - 1), 100.0 * (p.a[k, 1] / p.head["entry"] - 1)]
    for d in AFTER:
        j = int(np.searchsorted(a[:, 0], a[k, 0] + d - 1.5))
        out.append(100.0 * (a[j, 1] - a[k, 1]) / e if j < len(a) and a[j, 0] - a[k, 0] - d < GAP else None)
    return out


def one(job):
    path, (sec, why, was) = job
    p = Path(path)
    h, out = p.head, {}
    k, k0 = p.near(sec), p.near(0.0)
    for way in WAYS:
        for wait in WAITS:
            x = rest(p, k, True, way, wait) if k is not None else None
            out["sell", way, wait] = None if x is None else (net(x[0], h["entry"]) - net(p.a[k, 1], h["entry"]), x[1])
            x = rest(p, k0, False, way, wait) if k0 is not None else None
            out["buy", way, wait] = None if x is None else (100.0 * (p.a[k0, 2] / x[0] - 1), x[1])
    for goal in GOALS:
        for touch in (False, True):
            for turn in (False, True):
                x = ahead(p, h["entry"], (sec, why, was), goal, touch, turn)
                out["tp", goal, touch, turn] = (x - was, x > 0)
    some = []
    done = rest(p, k, True, "front", 60, some) if k is not None else None
    return h["m"], h["t"], h["kind"] == "buy", why, was, None if k is None else net(p.a[k, 1], h["entry"]), out, None if k is None else drift(p, k), (done[1], some[0]) if done and some else None


def table(rows, key, ok=lambda r: True):
    use = [r for r in rows if r[6][key] is not None and ok(r)]
    if len(use) < 30:
        return "%d번뿐" % len(use)
    y, hit, t, coin = np.array([r[6][key][0] for r in use]), np.array([r[6][key][1] for r in use]), np.array([r[1] for r in use]), np.unique([r[0] for r in use], return_inverse=True)[1]
    m, e = mi.level(y, t, coin)
    return "%d번 · 체결 %.0f%% · %+.3f%%p(±%.3f) · 앞 %+.3f 뒤 %+.3f · 체결된 것 %+.3f 안 된 것 %+.3f" % (len(y), 100 * hit.mean(), m, 2 * e, y[t < LATE].mean(), y[t >= LATE].mean(), y[hit].mean(), y[~hit].mean() if (~hit).any() else 0.0)


def main(folder, work):
    sold = {r["id"]: r["y"]["out"]["base"][:3] for r in pk.read(os.path.join(work, "stop_1.json"))}
    jobs = [(x, sold[os.path.basename(x)[:-9]]) for x in sorted(glob.glob(os.path.join(folder, "paths", "raw", "*", "*.jsonl.gz"))) if os.path.basename(x)[:-9] in sold]
    with Pool(4) as pool:
        rows = pool.map(one, jobs, 8)
    off = [abs(r[4] - r[5]) for r in rows if r[5] is not None]
    print("신호 %d번 · 판 줄을 찾은 것 %d · 지금 법의 결과와 다른 것 %d" % (len(rows), len(off), sum(x > 2e-3 for x in off)))
    print("으뜸  팔기 맨 앞 60초: " + table(rows, ("sell", "front", 60)))
    print("둘째  사기 맨 앞 60초: " + table(rows, ("buy", "front", 60)))
    alone = [r[8] for r in rows if r[8]]
    some = [won for full, won in alone if not full and won > 0]
    print("  우리만 있는 값에 걸 수 있던 것 %d번 · 60초에 다 팔림 %.0f%% · 일부만 팔림 %d번(%.1f%%, 그 가운데 남은 것이 5,000원 밑 %d번)" % (
        len(alone), 100.0 * np.mean([full for full, _ in alone]), len(some), 100.0 * len(some) / len(alone), sum(OURS - won < 5000 for won in some)))
    for name, why in (("손절", "stop"), ("꺾임", "turn")):
        use = [r for r in rows if r[3] == why and r[7]]
        t, coin, x = np.array([r[1] for r in use]), np.unique([r[0] for r in use], return_inverse=True)[1], np.array([[np.nan if v is None else v for v in r[7]] for r in use])
        after = []
        for c, d in enumerate(AFTER):
            ok = np.isfinite(x[:, c + 2])
            after.append("%d초 %+.3f(±%.3f)" % ((d,) + tuple(v * m for v, m in zip(mi.level(x[ok, c + 2], t[ok], coin[ok]), (1, 2)))))
        print("  %s %d번: 판 때 1호가 가운데 %+.3f%% · 매수 1호가 %+.3f%% | 그 뒤 매수 1호가가 움직인 %%p: %s" % (name, len(use), x[:, 0].mean(), x[:, 1].mean(), " · ".join(after)))
    for name, ok in (("손절", lambda r: r[3] == "stop"), ("꺾임", lambda r: r[3] == "turn"), ("실제로 산 것", lambda r: r[2])):
        print("  팔기 맨 앞 60초 · %s: %s" % (name, table(rows, ("sell", "front", 60), ok)))
        worse = np.array([r[6]["sell", "front", 60][0] for r in rows if r[6]["sell", "front", 60] is not None and ok(r)])
        print("    기다리다 더 나빠진 꼬리: 스무 번에 한 번 %+.2f%%p 밑 · 가장 나쁜 것 %+.2f%%p" % (np.percentile(worse, 5), worse.min()))
    print("셋째  사자마자 +1% 에 걸어 두기 · 뚫려야 · 꺾임 없이(체결 = 이김): " + table(rows, ("tp", 1.0, False, False)))
    for turn in (False, True):
        for touch in (False, True):
            for goal in GOALS:
                print("  미리 +%g%% · %s · %s: %s" % (goal, "닿으면" if touch else "뚫려야", "꺾임도" if turn else "꺾임 없이", table(rows, ("tp", goal, touch, turn))))
    for side, word in (("sell", "팔기"), ("buy", "사기")):
        for way in WAYS:
            for wait in WAITS:
                print("  %s %s %d초: %s" % (word, WAYS[way], wait, table(rows, (side, way, wait))))


if __name__ == "__main__":
    main(*sys.argv[1:3])
