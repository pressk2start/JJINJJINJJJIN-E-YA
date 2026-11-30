# -*- coding: utf-8 -*-
"""사건 파일(events.csv.gz)만으로 HOLDOUT 판정값 일곱 개를 다시 낸다 — 시세를 받지 않고 판정표를 확인하는 용도.
같은 시각 사건을 먼저 평균 → 날 평균. 부트스트랩은 study.py 와 같은 씨앗·횟수다.  사용: from_csv.py events.csv.gz [verdict.json — 주면 맞춰 본다]"""
import csv, gzip, io, json, sys
import numpy as np

SEED, BOOT, FEE = 20261125, 10000, 0.0010
with gzip.open(sys.argv[1], "rb") as g:
    rows = list(csv.DictReader(io.TextIOWrapper(g, encoding="utf-8", newline="")))
want = json.loads(open(sys.argv[2], encoding="utf-8").read()) if len(sys.argv) > 2 else None


def by_day(pairs):
    """[(신호 시각, 값)] → 날짜순 일별 값 (같은 시각을 먼저 평균)."""
    t = {}
    for when, v in pairs:
        t.setdefault(when, []).append(v)
    d = {}
    for when, vs in t.items():
        d.setdefault(when[:10], []).append(sum(vs) / len(vs))
    return np.array([sum(d[k]) / len(d[k]) for k in sorted(d)])


def boot(dv):
    rng = np.random.default_rng(SEED)
    means = dv[rng.integers(0, len(dv), size=(BOOT, len(dv)))].mean(1)
    return float(np.percentile(means, 5)), float(np.percentile(means, 95))


ok_all = True
for scn in ("1", "2"):
    ev = [r for r in rows if r["시나리오"] == scn and r["구간"] == "HOLDOUT"]
    g5 = lambda r: float(r["5분"])
    cost = lambda r, k=1: FEE + k * float(r["호가 한 칸"]) / float(r["진입가"])
    net = by_day([(r["신호 시각(UTC)"], g5(r) - cost(r)) for r in ev])
    lo, hi = boot(net)
    stress = by_day([(r["신호 시각(UTC)"], g5(r) - cost(r, 2)) for r in ev]).mean()
    count = {}
    for r in ev:
        count[r["종목"]] = count.get(r["종목"], 0) + 1
    top = max(sorted(count), key=lambda c: count[c])
    ex_coin = by_day([(r["신호 시각(UTC)"], g5(r) - cost(r)) for r in ev if r["종목"] != top]).mean()
    ex_top5 = np.sort(net)[:-5].mean()
    paired = [r for r in ev if r["대조 5분"] != ""]
    vs = by_day([(r["신호 시각(UTC)"], g5(r) - float(r["대조 5분"])) for r in paired])
    got = {"n": len(ev), "days": len(net), "mean": float(net.mean()), "lo": lo, "hi": hi, "stress": float(stress), "top_coin": top,
           "ex_coin": float(ex_coin), "ex_top5": float(ex_top5), "ctrl_n": len(paired), "vs_ctrl": float(vs.mean())}
    print("시나리오 %s HOLDOUT: %d건 / %d일 · 일별 평균 %+.4f%% · 90%% 구간 %+.4f%% ~ %+.4f%% · 스트레스 %+.4f%% · 최다 종목(%s) 제외 %+.4f%% · 상위 5일 제외 %+.4f%% · 대조군 대비 %+.4f%% (짝 %d건)" % (
        scn, got["n"], got["days"], 100 * got["mean"], 100 * lo, 100 * hi, 100 * stress, top, 100 * ex_coin, 100 * ex_top5, 100 * got["vs_ctrl"], len(paired)))
    if want:
        ref = want["s" + scn]["holdout"]
        same = all(got[k] == ref[k] if isinstance(got[k], (int, str)) else abs(got[k] - ref[k]) < 5e-7 for k in got)     # 사건 파일은 소수 여섯 자리까지 적는다
        ok_all &= same
        print("   study.py 의 값과 %s" % ("같다(소수 여섯 자리 반올림 안에서)" if same else "다르다: %s" % {k: (got[k], ref[k]) for k in got if (got[k] != ref[k] if isinstance(got[k], (int, str)) else abs(got[k] - ref[k]) >= 5e-7)}))
if want:
    sys.exit(0 if ok_all else 1)
