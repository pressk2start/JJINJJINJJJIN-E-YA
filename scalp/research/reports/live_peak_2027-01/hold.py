#!/usr/bin/env python3
"""−1% 에 팔되, 판 종목을 −W% 규칙이 팔 때까지 들고 있는 셈 치고 그 자리를 비워 두기(제3세션 1/1 밤). [재현]·[탐색]. 서버 밖에서만 돌리고 주문은 없다. 결과는 stops.md.

  python3 hold.py <되살린 폴더> <작업 폴더> [W]                  W = 비워 두는 기준(%), 기본 2. 작업 폴더의 stop_<폭>.json(stops.py 가 낸 것)을 쓴다
  python3 hold.py <되살린 폴더> <작업 폴더> cash                 원화가 매매마다 바뀌는 셈으로(실매매는 자리와 원화를 따로 본다). 시작금을 50원씩 옮겨 가며
  python3 hold.py <되살린 폴더> <작업 폴더> width                손절 폭(−1 · −1.5 · −2%)마다, 원화가 매매마다 바뀌는 셈으로
  python3 hold.py <되살린 폴더> <작업 폴더> random <씨앗>         '흐름이 위로 돌아선 분에만 사기' 의 분을, 같은 비율(PASS)로 아무렇게나 고른 분으로 바꿔 본다
"""
import glob
import gzip
import hashlib
import heapq
import itertools
import json
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stops  # noqa: E402

pk = stops.pk
op, ot, STOP, FEE, PASS = pk.op, pk.ot, 0.01, 0.0005, 0.0264      # PASS = 신호가 켜진 분 가운데 흐름이 돌아서 있던 분의 비율(2,900 / 109,984)
NEED, LEAST = 6003.0, 6013.0                                       # 한 번 사는 데 나가는 원(6,000원과 수수료) · 계좌에 이만큼은 있어야 산다(ob_live.can_buy)
STEPS = (12050, 13000, 14000, 16000, 18000, 20001)                 # 가상 시작금의 구간
BUYS = {"base": "지금 조건", "tight": "호가 차이 0.2% 안만", "up": "흐름이 돌아선 분에만"}


def bids(path):
    """→ (번호, 산 값, [[초, 매수 1호가], …])."""
    head, rows = None, []
    for line in gzip.open(path, "rt", encoding="utf-8"):
        if line[0] == "[":
            x = json.loads(line)
            if x[1] and x[2] and (not rows or x[0] > rows[-1][0]):
                rows.append((x[0], x[1]))
        elif line.startswith('{"head"'):
            head = json.loads(line)["head"]
    return head["id"], head["entry"], np.array(rows, float).reshape(-1, 2)


def touch(a, start, entry, end):
    """start 초에 entry 에 산 것을 end 초까지 드는 동안 매수 1호가가 처음 −1% 에 닿은 줄 [초, 값]. 없으면 None."""
    i, j = np.searchsorted(a[:, 0], start + 0.05), np.searchsorted(a[:, 0], end + 0.05)
    hit = np.flatnonzero(a[i:j, 1] <= entry * (1 - STOP) * (1 + op.ob.TOL))
    return a[i + hit[0]] if len(hit) else None


def early(a, start, entry, end, was):
    """−1% 에 닿았으면 거기서 판 순이익 %, 아니면 was."""
    at = touch(a, start, entry, end)
    return was if at is None else 100.0 * (float(at[1]) * (1 - FEE) / (entry * (1 + FEE)) - 1)


def back(r, entry, a):
    """held 의 줄에서 판 돈이 돌아오는 초: 처음 산 것, 그다음 다시 산 것마다."""
    legs = [(0.0, entry, r["y"]["out"]["base"][0])] + [g[:3] for g in r["y"]["again"]["base"][0]]
    return [g[2] if at is None else float(at[0]) for g, at in ((g, touch(a, *g)) for g in legs)]


def held(r, entry, a):
    """−W% 규칙으로 산 줄 하나에서, 사고 자리를 비우는 때는 그대로 두고 손익만 −1% 에 판 것으로 바꾼다."""
    cut = lambda legs: [g[:4] + [early(a, g[0], g[1], g[2], g[4])] + g[5:] for g in legs]      # noqa: E731
    y, out = dict(r["y"]), r["y"]["out"]["base"]
    y["out"] = dict(y["out"], base=out[:2] + [early(a, 0.0, entry, out[0], out[2])] + out[3:])
    y["again"] = dict(y["again"], base=[cut(v) for v in y["again"]["base"]])
    if y.get("pick"):
        y["pick"] = {k: [v[0], cut(v[1])] for k, v in y["pick"].items()}
    return dict(r, y=dict(y, up=[y["up"][0], cut(y["up"][1])]))


def purse(rows, cash, paid=None, same=op.SAME, slots=3):
    """op.Line 과 같은 차례로 사되 원화도 본다 → (산 수, 끝에 늘거나 준 원). 실매매는 자리(max_open)와 원화를 따로 보므로,
    자리를 비워 두어도 손절로 돌아온 원화가 있으면 남은 자리에 산다(제3세션 1/1 밤).
    paid = {번호: back 의 초들}: 자리는 그대로 차 있고 돈만 먼저 돌아온다. 없으면 돈도 자리가 빌 때 돌아온다."""
    todo, held, due, n, money, turn = [], {}, [], 0, cash, itertools.count()

    def put(t, m, day, score, end, x, when, more):
        heapq.heappush(todo, (int((t + same) // 60), m, day, next(turn), score, t, end, x, when, more))
    for r in rows:
        t, m, score, end, x, _run, more = pk.deal(r, "base")
        when = [end] + [g[2] for g in more] if paid is None else [r["t"] + sec for sec in paid[r["id"]]]
        put(t, m, t, score, end, x, when[0], list(zip(more, when[1:])))
    while todo:
        now = [heapq.heappop(todo)]
        while todo and todo[0][0] == now[0][0]:
            now.append(heapq.heappop(todo))
        for _, m, day, _, _score, t, end, x, when, more in sorted({one[1]: one for one in now}.values(), key=lambda one: -one[4]):
            held = {c: free for c, free in held.items() if free > t + same}
            while due and due[0][0] <= t + same:
                money += heapq.heappop(due)[1]
            if m not in held:
                if len(held) >= slots or money < LEAST:
                    continue
                held[m], n, money = end, n + 1, money - NEED
                heapq.heappush(due, (when, NEED * (1 + x / 100.0)))
            for (sec, score, out, got, _on), w in more:
                put(sec, m, day, score, out, got, w, ())
    return n, money + sum(won for _, won in due) - cash


def line(rows, k, slots, was=None):
    s, by = stops.chained(rows, k, slots)
    by = np.array(by)
    return "%d번 · 이김 %.0f%% · 한 번 %+.3f%% · 모두 %+.0f원%s" % (s.n, 100.0 * s.won / s.n, (s.up - s.dn) / s.n, by.sum(), "" if was is None else " · 나은 날 %d/%d" % ((by > was + 1e-6).sum(), len(by))), by


def luck(job):
    """흐름이 돌아섰나 대신 (씨앗 · 종목 · 분)으로 정한 제비로 산 셈."""
    path, seed = job

    def drawn(self, sec):
        u = hashlib.md5(("%s|%s|%d" % (seed, self.head["m"], (self.head["t"] + sec) // 60)).encode()).hexdigest()[:8]
        return int(u, 16) / 2.0 ** 32 < PASS, dict.fromkeys(ot.SHOWN)
    ot.Look.rising = drawn
    got = json.load(gzip.open(path.replace(os.path.join("paths", "raw"), "flow").replace(".jsonl.gz", ".json.gz"), "rt", encoding="utf-8"))
    return os.path.basename(path)[:-9], [x for x in ot.walk(gzip.open(path, "rt", encoding="utf-8"), ot.Tape(got["bins"], got["full"])) if x][0]["buy"]["e"]


def purses(job):
    """(시작금, 여유) → 지금 · 자리만 비움 · 자리와 돈을 비움의 (산 수, 원)."""
    cash, same = job
    return [purse(NOW, cash, None, same), purse(EMPTY, cash, BACK, same), purse(EMPTY, cash, None, same)]


def paths(job):
    w, cash, same = job
    return purse(WIDE[w], cash, None, same)


def widths(folder, work, ws=(1, 1.5, 2)):
    """손절 폭마다 시작금을 조금씩 옮겨 가며: 산 수 · 잃은 돈(−1% = 100) · −1% 보다 나은 길의 비율."""
    global WIDE
    WIDE = {w: stops.replay(folder, work, w) for w in ws}
    with Pool(4) as pool:
        for same in (op.SAME, 0.0):
            for lo, hi in zip(STEPS, STEPS[1:]):
                x = [np.array(pool.map(paths, [(w, c, same) for c in range(lo, hi, 50)], 4), float) for w in ws]
                print("여유 %.0f초 · 시작금 한 번 사는 돈의 %.2f ~ %.2f배(%d길): %s" % (same, lo / NEED, hi / NEED, len(x[0]), " · ".join("−%g%% %.0f번 잃은 돈 %.0f(나은 길 %.0f%%)" % (
                    w, v[:, 0].mean(), 100 * v[:, 1].mean() / x[0][:, 1].mean(), 100 * (v[:, 1] > x[0][:, 1]).mean()) for w, v in zip(ws, x))))


def rich(now, empty, when):
    global NOW, EMPTY, BACK
    NOW, EMPTY, BACK = now, empty, when
    print("원화가 모자랄 일이 없으면(위의 자리 셋과 같아야 한다): 지금 %d번 · 비움 %d번" % (purse(now, 1e9)[0], purse(empty, 1e9, when)[0]))
    cash = list(range(STEPS[0], STEPS[-1], 50))
    for same in (op.SAME, 0.0):
        with Pool(4) as pool:
            x = np.array(pool.map(purses, [(c, same) for c in cash], 4), float)          # [시작금][법][번 · 원]
        for lo, hi in zip(STEPS, STEPS[1:]):
            use = [i for i, c in enumerate(cash) if lo <= c < hi]
            n, won = x[use, :, 0], x[use, :, 1]
            print("여유 %.0f초 · 시작금 한 번 사는 돈의 %.2f ~ %.2f배(%d길): %s" % (same, lo / NEED, hi / NEED, len(use), " · ".join("%s %.0f번 %+.0f원%s" % (
                what, n[:, k].mean(), won[:, k].mean(), "(나은 길 %.0f%%)" % (100 * (won[:, k] > won[:, 0]).mean()) if k else "") for k, what in enumerate(("지금", "자리만 비움", "자리와 돈을 비움")))))


def main(folder, work, w="2", seed=None):
    if w == "width":
        return widths(folder, work)
    files = sorted(glob.glob(os.path.join(folder, "paths", "raw", "*", "*.jsonl.gz")))
    now = stops.replay(folder, work, 1)
    if seed is not None:
        with Pool(4) as pool:
            drawn = dict(pool.map(luck, [(p, seed) for p in files], 8))
        for slots in (3, 2):
            print("자리 %d · 돌아선 분에만: %s" % (slots, line(now, "up", slots)[0]))
            print("       아무 분에나(씨앗 %s): %s" % (seed, line([dict(r, y=dict(r["y"], up=drawn[r["id"]])) for r in now], "up", slots)[0]))
        return
    with Pool(4) as pool:
        path = {i: (entry, a) for i, entry, a in pool.map(bids, files, 8)}
    wide = stops.replay(folder, work, 2 if w == "cash" else float(w))
    empty = [held(r, *path[r["id"]]) for r in wide]
    if w == "cash":
        rich(now, empty, {r["id"]: back(r, *path[r["id"]]) for r in wide})
        return
    for slots in (3, 2, 1):
        was = line(now, "base", slots)[1]
        for k, name in BUYS.items():
            for what, rows in (("지금 −1%", now), ("−1%% 에 팔고 자리 비움(−%s%% 까지)" % w, empty), ("−%s%% 까지 들기" % w, wide)):
                print("자리 %d · %s · %s: %s" % (slots, name, what, line(rows, k, slots, was)[0]))


if __name__ == "__main__":
    if sys.argv[3:4] == ["random"]:
        main(sys.argv[1], sys.argv[2], seed=sys.argv[4])
    else:
        main(*sys.argv[1:4])
