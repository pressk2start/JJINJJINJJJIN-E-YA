#!/usr/bin/env python3
"""기록기가 미리 정해 적어 온 파는 법들을 받은 기록으로 모두 다시: 일찍 빠져나오는 것들(다시 사는 것까지) · 오를 때 더 놔두는 것들(처음 산 것만). [탐색]. 서버 밖에서만 돌리고 주문은 없다. 결과는 stops.md.

  python3 rules.py <되살린 폴더> <작업 폴더>        작업 폴더에 rules.json 이 있으면 그것을 쓴다
"""
import glob
import json
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "live_minute_2027-01")]
import minute as mi  # noqa: E402
import peak as pk  # noqa: E402

op = pk.op
SOON = ("s08", "s07", "stage", "s10be", "s10beoff", "s10beoff30", "s10step", "s10fail", "s10low", "slim", "slimup", "k5", "k5p", "climb", "ladder")      # 질 때가 지금보다 작은 것
LONG = {"w5": "now", "w10": "now", "h60": "now", "turn": "now", "g8": "now", "old": "now", "hold": "now", "climb": "s10", "ladder": "s10", "slimup": "slim"}      # 오를 때 더 놔두는 것: 손절이 같은 짝


def row(path):
    got = op.load(path)
    return None if got is None else got.row()


def net(r, k):
    x = r["out"].get(k) or ()
    return x[2] if len(x) > 2 else None


def chain(rows, k, slots):
    s = op.Line(slots, False)
    for r in rows:
        s.add(op.brief(r, k, False), r["t"])
    s = s.done()
    return s.n, np.array([op.WON * s.by.get(d, 0.0) for d in sorted({int(r["t"] // 86400) for r in rows})])


def main(folder, work):
    keep = os.path.join(work, "rules.json")
    if not os.path.exists(keep):
        with Pool(4) as pool:
            rows = [r for r in pool.map(row, sorted(glob.glob(os.path.join(folder, "paths", "raw", "*", "*.jsonl.gz"))), 8) if r]
        with open(keep, "w") as f:
            json.dump(rows, f)
    with open(keep) as f:
        rows = sorted(json.load(f), key=lambda r: (r["t"], r["id"]))
    full = [r for r in rows if op.whole(r) and all(k in r["out"] and k in r.get("again", ()) for k in SOON + (op.SELL,))]
    was = {n: chain(full, op.SELL, n) for n in (3, 2)}
    print("일찍 빠져나오는 것 · 신호 %d번 · 지금: 질 때 %+.2f%% · %s" % (len(full), np.mean([x for x in (net(r, op.SELL) for r in full) if x <= 0]), " · ".join("자리 %d %d번 100" % (n, was[n][0]) for n in was)))
    for k in SOON:
        x, cells = np.array([net(r, k) for r in full]), []
        for n in was:
            c, by = chain(full, k, n)
            cells.append("자리 %d %d번 %.0f" % (n, c, 100 * by.sum() / was[n][1].sum()))
        print("  %-11s 한 번 %+.3f%% · 질 때 %+.2f%% · 잃은 돈(지금 100) %s" % (k, x.mean(), x[x <= 0].mean(), " · ".join(cells)))
    print("오를 때 더 놔두는 것 · 처음 산 것만 · 손절이 같은 짝과")
    for k, twin in LONG.items():
        use = [r for r in rows if net(r, k) is not None and net(r, twin) is not None]
        x, y = np.array([net(r, k) for r in use]), np.array([net(r, twin) for r in use])
        d, e = mi.level(x - y, np.array([r["t"] for r in use]), np.unique([r["m"] for r in use], return_inverse=True)[1])
        print("  %-7s − %-4s %+.3f%%p(±%.3f) · 이길 때 %+.2f ↔ %+.2f · 이김 %.0f ↔ %.0f%% · %s" % (k, twin, d, 2 * e, x[x > 0].mean(), y[y > 0].mean(), 100 * (x > 0).mean(), 100 * (y > 0).mean(), op.RULES[k][0]))


if __name__ == "__main__":
    main(*sys.argv[1:3])
