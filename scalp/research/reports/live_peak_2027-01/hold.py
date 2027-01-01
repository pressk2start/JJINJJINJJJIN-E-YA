#!/usr/bin/env python3
"""−1% 에 팔되, 판 종목을 −W% 규칙이 팔 때까지 들고 있는 셈 치고 그 자리를 비워 두기(제3세션 1/1 밤). [재현]·[탐색]. 서버 밖에서만 돌리고 주문은 없다. 결과는 stops.md.

  python3 hold.py <되살린 폴더> <작업 폴더> [W]                  W = 비워 두는 기준(%), 기본 2. 작업 폴더의 stop_<폭>.json(stops.py 가 낸 것)을 쓴다
  python3 hold.py <되살린 폴더> <작업 폴더> random <씨앗>         '흐름이 위로 돌아선 분에만 사기' 의 분을, 같은 비율(PASS)로 아무렇게나 고른 분으로 바꿔 본다
"""
import glob
import gzip
import hashlib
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


def early(a, start, entry, end, was):
    """start 초에 entry 에 산 것을 end 초까지 드는 동안 매수 1호가가 −1% 에 닿았으면 거기서 판 순이익 %, 아니면 was."""
    i, j = np.searchsorted(a[:, 0], start + 0.05), np.searchsorted(a[:, 0], end + 0.05)
    hit = np.flatnonzero(a[i:j, 1] <= entry * (1 - STOP) * (1 + op.ob.TOL))
    return 100.0 * (float(a[i + hit[0], 1]) * (1 - FEE) / (entry * (1 + FEE)) - 1) if len(hit) else was


def held(r, entry, a):
    """−W% 규칙으로 산 줄 하나에서, 사고 자리를 비우는 때는 그대로 두고 손익만 −1% 에 판 것으로 바꾼다."""
    cut = lambda legs: [g[:4] + [early(a, g[0], g[1], g[2], g[4])] + g[5:] for g in legs]      # noqa: E731
    y, out = dict(r["y"]), r["y"]["out"]["base"]
    y["out"] = dict(y["out"], base=out[:2] + [early(a, 0.0, entry, out[0], out[2])] + out[3:])
    y["again"] = dict(y["again"], base=[cut(v) for v in y["again"]["base"]])
    if y.get("pick"):
        y["pick"] = {k: [v[0], cut(v[1])] for k, v in y["pick"].items()}
    return dict(r, y=dict(y, up=[y["up"][0], cut(y["up"][1])]))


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


def main(folder, work, w="2", seed=None):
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
    wide = stops.replay(folder, work, float(w))
    empty = [held(r, *path[r["id"]]) for r in wide]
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
