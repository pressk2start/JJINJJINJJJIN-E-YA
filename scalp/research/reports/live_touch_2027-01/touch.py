#!/usr/bin/env python3
"""−1% 에 닿은 순간 반등할 것과 더 내릴 것을 가를 수 있나([탐색]. 서버 밖에서만 돌리고 실매매는 바뀌지 않는다). 방법과 판정은 plan.md

  python3 touch.py rows <되살린 폴더> <손절 폭 폴더> <작업 폴더>     손절 폭 폴더 = ../live_peak_2027-01/stops.py 가 낸 stop_<폭>.json 이 있는 곳
  python3 touch.py look <작업 폴더>
"""
import bisect
import gzip
import json
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "live_minute_2027-01"))
import minute as mi  # noqa: E402

pk = mi.pk
op, oc, ot = pk.op, pk.oc, pk.ot
WIDER, KNOWN, NEAR = (1.5, 2), 3, 0.06                       # 놔두는 폭(첫 것이 으뜸) · 다섯 가운데 이만큼은 알아야 한다 · 같은 읽기로 보는 여유(초)
FIVE = (("판 만큼 내린 폭", -1), ("다시 찬 매수 ÷ 맞은 것", 1), ("산 쪽 몫의 움직임 15초", 1), ("시장보다 30분", 1), ("5단 몫 변화 30초", 1))
WEAK, LONE = "켜진 약한 표시", "시장보다 30분"


# ---------------------------------------------------------------- 기록 → 닿은 것마다 한 줄
class Touch(pk.Story):
    """at 초의 읽기(지금의 법이 손절로 판 것)까지 먹인 것만으로 낸 모습."""

    def __init__(self, head, flow, tape, at):
        pk.Story.__init__(self, head, flow, tape)
        self.at, self.seen = at, None

    def tick(self, x):
        was = self.full
        pk.Story.tick(self, x)
        if self.seen is None and not was and x[0] >= self.at - NEAR:
            f = self.picture(x[0])
            f["산 뒤 몇 분"], f["그때까지의 꼭대기 %"], f["−1% 를 지나친 폭 %"] = x[0] / 60.0, self.best, 100.0 * (x[1] / (self.head["entry"] * (1 - op.RULES[op.SELL][1]["stop"])) - 1)
            f[WEAK] = oc.count(self.signs(self.first, x[0], x[1], x[2], 0.0)) if self.first else None
            # 기록의 '이 종목의 30분 변화' 는 신호가 켜진 분에만 적힌다(ob_paths 의 by). 닿을 때는 대개 꺼져 있어 665번 가운데 487번이 비었다(제3세션 1/2).
            # 그래서 모두 같은 셈으로 낸다: 적어 둔 호가로 낸 이 종목의 30분 변화 − 그 분의 모든 종목의 가운데값(1분 안에 닿아 아직 그 분이 없으면 살 때의 것)
            own, all_of = f["값 변화 30분"], f["시장 30분"] if f["시장 30분"] is not None else ((self.head.get("at") or {}).get("mk") or [None] * 4)[2]
            f[LONE] = None if own is None or all_of is None else own - all_of
            self.seen = [x[0], self.net(x[1]), f]


def one(job):
    """(raw 파일, 판 초, 그때의 순이익) → 모습. 판 읽기가 기록과 맞지 않으면 None."""
    path, at, net = job
    with gzip.open(path, "rt", encoding="utf-8") as f:
        told = pk.opened([x for x in f if x.strip()])
    head = told[0]["head"]
    with gzip.open(os.path.join(os.path.dirname(path).replace(os.path.join("paths", "raw"), "flow"), head["id"] + ".json.gz"), "rt", encoding="utf-8") as f:
        got = json.load(f)
    story = Touch(head, oc.Flow(got["bins"], got["full"]), ot.Tape(got["bins"], got["full"]), at)
    for x in told[1:]:
        story.feed(x)
        if story.seen:
            break
    return story.seen[2] if story.seen and abs(story.seen[0] - at) <= NEAR and abs(story.seen[1] - net) < 2e-3 else None


def rows(folder, widths, work):
    now, more = {r["id"]: r for r in pk.read(os.path.join(widths, "stop_1.json"))}, [{r["id"]: r["y"]["out"]["base"] for r in pk.read(os.path.join(widths, "stop_%g.json" % w))} for w in WIDER]
    path = {os.path.basename(p)[:-len(".jsonl.gz")]: p for p in pk.each(folder)}
    hit = sorted((r for r in now.values() if r["y"]["out"]["base"][1] == "stop"), key=lambda r: (r["t"], r["id"]))
    with Pool(4) as pool:
        got = pool.map(one, [(path[r["id"]], r["y"]["out"]["base"][0], r["y"]["out"]["base"][2]) for r in hit], 8)
    out = [{"id": r["id"], "m": r["m"], "sig": r["t"], "t": r["t"] + r["y"]["out"]["base"][0], "buy": r["kind"] == "buy", "x": x,
            "gain": [m[r["id"]][2] - r["y"]["out"]["base"][2] for m in more], "won": [m[r["id"]][2] > 0 for m in more]} for r, x in zip(hit, got) if x]
    os.makedirs(work, exist_ok=True)
    pk.write(os.path.join(work, "touch.json"), out)
    print("신호 %d번 가운데 −1%% 에 손절한 것 %d번, 모습을 낸 것 %d번 (값 %d개)" % (len(now), len(hit), len(out), len(out[0]["x"]) if out else 0))


# ---------------------------------------------------------------- 보기
def score(data, find, values=FIVE, least=KNOWN):
    """정해 둔 값들의 자리(찾는 날의 것 안에서 0 ~ 1)를 정한 방향으로 돌린 평균. 아는 것이 least 개가 안 되면 nan."""
    got = np.full((len(data), len(values)), np.nan)
    for j, (name, way) in enumerate(values):
        known = sorted(r["x"][name] for r, f in zip(data, find) if f and r["x"][name] is not None)
        for i, r in enumerate(data):
            if r["x"][name] is not None and known:
                p = (bisect.bisect_left(known, r["x"][name]) + bisect.bisect_right(known, r["x"][name])) / 2.0 / len(known)
                got[i, j] = p if way > 0 else 1 - p
    n = np.isfinite(got).sum(1)
    return np.where(n >= least, np.nansum(got, 1) / np.maximum(n, 1), np.nan)


def learned(data, y, find, check):
    """모든 값의 순위로 낸 선형식이 본 D. 찾는 날은 그날을 빼고(앞뒤 4시간도) 배운 것으로, 확인하는 날은 찾는 날 모두로 배운 것으로."""
    x = np.array([[np.nan if v is None else float(v) for v in r["x"].values()] for r in data])
    t, sig, out = np.array([r["t"] for r in data]), np.array([r["sig"] for r in data]), np.full(len(data), np.nan)

    def guess(train, to):
        r = mi.ranks(x, train)
        mid, a = r[train].mean(0), r[train] - r[train].mean(0)
        w = np.linalg.solve(a.T @ a + len(a) * np.eye(a.shape[1]), a.T @ (y[train] - y[train].mean()))
        out[to] = y[train].mean() + (r[to] - mid) @ w
    day = np.array([pk.day_of(s) for s in sig])
    for d in np.unique(day[find]):
        here = find & (day == d)
        guess(find & ~here & ((t < sig[here].min() - mi.GAP) | (sig > t[here].max() + mi.GAP)), here)
    if check.any():
        guess(find, check)
    return out


def singles(data, y, find, check, times=pk.TIMES, seed=1):
    """값 하나씩 → ([(이름, 찾는 날의 차이, 오차, 확인하는 날의 차이, 오차)] 센 차례, 우연의 95% 선, 남은 것의 이름). peak.find 와 같은 차례."""
    part = [r for r, f in zip(data, find) if f]
    later, ys, yl = [r for r, c in zip(data, check) if c], y[find], y[check]
    cut = {k: (c, h) for k in part[0]["x"] for c, h in [pk.halves(part, k)] if h}
    seen = {k: h.see(ys)[:2] for k, (_c, h) in cut.items()}
    line = pk.line95(pk.strongest({k: h.many(ys[pk.turns(part, times, np.random.default_rng(seed))]) for k, (_c, h) in cut.items()}))
    kept = [x[0] for x in pk.choose({k: h for k, (_c, h) in cut.items()}, ys, pk.alike(part, list(cut)), seen) if abs(x[2]) > line * x[3]]
    out = []
    for k, (d, e) in sorted(seen.items(), key=lambda x: -abs(x[1][0]) / x[1][1]):
        half = pk.Half(later, [None if r["x"][k] is None else r["x"][k] >= cut[k][0] for r in later])
        out.append((k, d, e) + (half.see(yl)[:2] if half.ok else (np.nan, np.nan)))
    return out, line, kept


def look(work, find_end=pk.FIND_END, test=pk.TEST, times=pk.TIMES):
    data = pk.read(os.path.join(work, "touch.json"))
    sig, t, coin = np.array([r["sig"] for r in data]), np.array([r["t"] for r in data]), np.unique([r["m"] for r in data], return_inverse=True)[1]
    y, far, up = np.array([r["gain"][0] for r in data]), np.array([r["gain"][1] for r in data]), np.array([r["won"][0] for r in data])      # won = 놔두면 순이익이 0 위로 끝났나(시간이 다 되어 손해로 판 것은 아니다)
    find, check = sig < find_end, sig >= test
    s = score(data, find)
    keep, weak = s > np.nanmedian(s[find]), np.array([r["x"][WEAK] is not None and r["x"][WEAK] < 3 for r in data])
    guess = learned(data, y, find, check)
    parts = (("찾는 날 + 확인하는 날", find | check), ("찾는 날", find), ("확인하는 날", check))
    said = lambda v, e: "모자람" if e.sum() < 10 else "%+.3f%%p(±%.3f)" % (lambda g: (g[0], 2 * g[1]))(mi.level(v[e], t[e], coin[e]))      # noqa: E731
    out = ["−1%% 에 닿은 것 %d번 (찾는 날 %d · 확인하는 날 %d, 실제로 산 것 %d)" % (len(data), find.sum(), check.sum(), sum(r["buy"] for r in data))]
    out.append("값이 있는 수: " + " · ".join("%s %d" % (k, sum(r["x"][k] is not None for r in data)) for k, _way in FIVE) + " · 다섯 모두 %d" % sum(all(r["x"][k] is not None for k, _w in FIVE) for r in data))
    for name, pick in (("모두 놔두면", np.ones(len(data), bool)), ("다섯의 위 절반만 놔두면 [으뜸]", keep), ("다섯의 아래 절반(지금처럼 파는 것)을 놔뒀다면", ~keep),
                       ("약한 표시가 셋 미만일 때만 놔두면", weak), ("선형식이 오른다고 본 것만 놔두면", guess > 0)):
        out.append(name)
        for part, e in parts:
            q = pick & e
            out.append("  %s: %d번, 이익으로 바뀜 %.1f%%, 한 번 %s | −2%% 까지면 %s" % (part, q.sum(), 100 * up[q].mean() if q.any() else 0, said(y, q), said(far, q)))
    buy = np.array([r["buy"] for r in data])
    for name, e in (("실제로 산 것", buy), ("자리나 돈이 없어 못 산 것", ~buy)):
        e = e & np.isfinite(s)
        g = mi.gap(y, keep & e, ~keep & e, t, coin)
        out.append("%s만(사후): 위 절반 %d번 이익으로 바뀜 %.1f%% ↔ 아래 %d번 %.1f%%, 한 번의 차이 %+.3f%%p(±%.3f)" % (
            name, (keep & e).sum(), 100 * up[keep & e].mean(), (~keep & e).sum(), 100 * up[~keep & e].mean(), g[0], 2 * g[1]))
    both = [mi.gap(y, keep & e, ~keep & e, t, coin) for _n, e in parts]
    out.append("위 절반 − 아래 절반: " + " · ".join("%s %+.3f%%p(±%.3f)" % (n, g[0], 2 * g[1]) for (n, _e), g in zip(parts, both)))
    got, line, kept = singles(data, y, find, check, times)
    out.append("값 하나씩 %d개: 우연의 95%% 선 %.2f배 · 선을 넘어 남은 것 %s" % (len(got), line, ", ".join(kept) or "없음"))
    out += ["  %s: 찾는 날 %+.3f(%.1f배) → 확인하는 날 %+.3f(%.1f배)" % (k, d, abs(d) / e, d2, abs(d2) / e2) for k, d, e, d2, e2 in got[:8]]
    return out


if __name__ == "__main__":
    if sys.argv[1:2] == ["rows"] and len(sys.argv) == 5:
        rows(*sys.argv[2:])
    elif sys.argv[1:2] == ["look"] and len(sys.argv) == 3:
        print("\n".join(look(sys.argv[2])))
    else:
        sys.exit(__doc__)
