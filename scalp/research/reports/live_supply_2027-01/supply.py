#!/usr/bin/env python3
"""사는 힘은 센데 값이 안 오르는 것(물량 출회)을 살 때 가려낼 수 있나([탐색]. 서버 밖에서만 돌리고 실매매는 바뀌지 않는다). 방법과 판정은 plan.md

  python3 supply.py rows <되살린 폴더> <작업 폴더>
  python3 supply.py look <작업 폴더>
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "live_touch_2027-01"))
import touch  # noqa: E402

pk, mi = touch.pk, touch.mi
SEALED = pk.FIRST + 4 * 86400                                # 1/1 09:00 KST. 여기부터의 신호는 live_flow 가 센다: 열지 않는다
GAINS = "산 쪽 몫의 움직임"
FOUR = (("산 만큼 오른 폭", 1), ("매도 15단 변화 5분", -1), ("5단 몫 변화 1분", 1), ("판 만큼 내린 폭", -1))


def rows(folder, work):
    got = [{"id": r["id"], "m": r["m"], "t": r["t"], "buy": r["kind"] == "buy", "x": {k: r["x"][k] for k in [GAINS] + [k for k, _w in FOUR]},
            "net": pk.net(r), "peak": r["y"]["peak"]} for r in pk.walk(folder)[0] if r["t"] < SEALED]
    os.makedirs(work, exist_ok=True)
    pk.write(os.path.join(work, "supply.json"), sorted(got, key=lambda r: (r["t"], r["id"])))
    print("신호 %d번(1/1 09:00 앞)" % len(got))


def look(work, find_end=pk.FIND_END, test=pk.TEST):
    data = pk.read(os.path.join(work, "supply.json"))
    assert all(r["t"] < SEALED for r in data)
    t, y, peak = (np.array([r[k] for r in data], float) for k in ("t", "net", "peak"))
    coin = np.unique([r["m"] for r in data], return_inverse=True)[1]
    gains, find, check = np.array([(r["x"][GAINS] or 0.0) > 0 for r in data]), t < find_end, t >= test
    parts = (("찾는 날 + 확인하는 날", find | check), ("찾는 날", find), ("확인하는 날", check))
    out = ["신호 %d번, 산 쪽 몫이 늘고 있던 것 %d번" % (len(data), gains.sum())]

    def versus(name, a, b, who=("위", "아래")):
        out.append(name)
        for part, e in parts:
            p, q, g = a & e, b & e, mi.gap(y, a & e, b & e, t, coin)
            say = lambda z: "%d번 이김 %.0f%% 본전도 못 감 %.0f%% 한 번 %+.2f%%" % (z.sum(), 100 * (y[z] > 0).mean(), 100 * (peak[z] < 0).mean(), y[z].mean()) if z.any() else "없음"      # noqa: E731
            out.append("  %s: %s %s ↔ %s %s | 차이 %+.3f%%p(±%.3f)" % (part, who[0], say(p), who[1], say(q), g[0], 2 * g[1]))
    for name, among in (("산 쪽 몫이 늘던 것에서 상승 흐름 ↔ 물량 출회 [으뜸]", gains), ("모든 신호에서", np.ones(len(data), bool))):
        s = touch.score(data, find & among, FOUR, 3)
        line = np.nanmedian(s[find & among])
        versus(name, among & (s > line), among & (s <= line))
    cut = {k: np.median([r["x"][k] for r, f in zip(data, find & gains) if f and r["x"][k] is not None]) for k, _w in FOUR}
    bad = np.array([sum(r["x"][k] is not None and (r["x"][k] < cut[k] if w > 0 else r["x"][k] > cut[k]) for k, w in FOUR) for r in data])
    versus("넷 가운데 셋 이상이 나쁜 쪽 ↔ 나머지(산 쪽 몫이 늘던 것)", gains & (bad >= 3), gains & (bad < 3), ("뚜렷한 출회", "나머지"))
    for k, w in FOUR:
        x = np.array([np.nan if r["x"][k] is None else r["x"][k] for r in data])
        good = gains & (x >= cut[k] if w > 0 else x <= cut[k])
        e = gains & np.isfinite(x) & (find | check)
        g = mi.gap(y, good & e, ~good & e, t, coin)
        out.append("하나씩 · %s: 좋다고 본 쪽 − 나쁜 쪽 %+.3f%%p(±%.3f), 값이 있는 것 %d번" % (k, g[0], 2 * g[1], e.sum()))
    return out


if __name__ == "__main__":
    if sys.argv[1:2] == ["rows"] and len(sys.argv) == 4:
        rows(*sys.argv[2:])
    elif sys.argv[1:2] == ["look"] and len(sys.argv) == 3:
        print("\n".join(look(sys.argv[2])))
    else:
        sys.exit(__doc__)
