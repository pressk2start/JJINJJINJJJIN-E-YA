#!/usr/bin/env python3
"""손절 폭만 바꿔 같은 신호들을 다시 사고판다([탐색]. 서버 밖에서만 돌리고 실매매는 바뀌지 않는다). 사고파는 셈은 peak.py 의 것 그대로이고 손절 값만 갈아 끼운다. 결과는 stops.md.

  python3 stops.py <되살린 폴더> <작업 폴더>             한 폭에 1분 남짓. 이미 낸 폭은 작업 폴더의 것을 쓴다
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "live_minute_2027-01"))
import minute as mi  # noqa: E402
import peak as pk  # noqa: E402

WIDTHS = (1, 0.5, 0.7, 0.8, 1.5, 2, 3)                      # %. 첫 것(지금)이 기준, 12/28 밤까지는 2
BUYS = {"base": "지금 조건", "tight": "호가 차이 0.2% 안만", "fresh": "손해 보고 판 종목은 새 신호에만"}


def replay(folder, work, width):
    path = os.path.join(work, "stop_%g.json" % width)
    if not os.path.exists(path):
        os.makedirs(work, exist_ok=True)
        pk.op.RULES = dict(pk.op.RULES, **{pk.op.SELL: ("손절 −%g%%" % width, {"stop": width / 100.0})})
        rows = sorted(pk.walk(folder)[0], key=lambda r: (r["t"], r["id"]))
        pk.write(path, [{k: v for k, v in r.items() if k not in ("x", "more")} for r in rows])
    return pk.read(path)


def chained(rows, k, slots):
    """자리 slots 개에 차례로, 다시 산 것까지 → (성적, 날마다의 원)."""
    line = pk.op.Line(slots, k == "fresh")
    for r in rows:
        x = None if k == "tight" and not r["y"]["pick"] else pk.deal(r, k)
        if x:
            line.add(x, r["t"])
    s = line.done()
    return s, [pk.op.WON * s.by.get(d, 0.0) for d in pk.days_of(rows)]


def main(folder, work):
    was, now = {}, {}
    for width in WIDTHS:
        rows = replay(folder, work, width)
        y, t, coin = np.array([pk.net(r) for r in rows]), np.array([r["t"] for r in rows]), np.unique([r["m"] for r in rows], return_inverse=True)[1]
        was = was or {r["id"]: pk.net(r) for r in rows}
        more, err = mi.level(y - np.array([was[r["id"]] for r in rows]), t, coin)
        print("손절 −%g%% · 처음 산 것 %d번: 한 번 %+.3f%% · 이김 %.0f%% · 손절로 끝남 %.0f%% · 질 때 %+.2f%% · −1%%보다 %+.3f%%p(±%.3f)" % (
            width, len(rows), y.mean(), 100 * (y > 0).mean(), 100 * np.mean([r["y"]["out"]["base"][1] == "stop" for r in rows]), y[y <= 0].mean(), more, 2 * err))
        for slots in (3, 2):
            for k, name in BUYS.items():
                s, by = chained(rows, k, slots)
                by = np.array(by)
                now.setdefault((slots, "base"), by)
                print("  자리 %d · %s: %d번 · 이김 %.0f%% · 한 번 %+.3f%% · 모두 %+.0f원 · 가장 깊은 낙폭 %.0f원 · 지금보다 나은 날 %d/%d" % (
                    slots, name, s.n, 100.0 * s.won / s.n, (s.up - s.dn) / s.n, by.sum(), pk.op.WON * s.deep, (by > now[slots, "base"] + 1e-6).sum(), len(by)))


if __name__ == "__main__":
    main(*sys.argv[1:3])
