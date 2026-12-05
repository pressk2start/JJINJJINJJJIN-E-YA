# -*- coding: utf-8 -*-
"""12/24 점검이 판정을 낼 수 있는가 — 녹화 전 기간(9/1~11/30) 10종목 사건의 손익 흩어짐으로 어림한다.
사건마다 한 번(j = 0) 샀을 때의 비용 전 손익을 쓴다. 날짜 묶음(같은 날 사건은 함께 움직인다)을 살리려고 날 단위로 뽑는다.
사용: power.py DATA"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

DATA = Path(sys.argv[1])
df = pd.read_pickle(DATA / "prestudy_rows.pkl")
ev = df[(df["j"] == 0) & (df["y3"] != -9)].copy()
ev["day"] = (ev["d"] + 0) // 1440
rng = np.random.default_rng(20261205)
print("사건 %d건, %d일. 사건마다 한 번(j=0) 비용 전 손익:" % (len(ev), ev["day"].nunique()))
for gk, name in (("g2", "±2%"), ("g3", "±3%")):
    g = ev[gk].to_numpy()
    dm = ev.groupby("day")[gk].mean()
    icc_num = dm.var(ddof=1) - (ev.groupby("day")[gk].var(ddof=1).fillna(0) / ev.groupby("day")[gk].size()).mean()
    print("  %s: 평균 %+.2f%%, 사건별 표준편차 %.2f%%, 날 평균의 표준편차 %.2f%%, 평균 비용 하한 %.2f%%" % (name, 100 * g.mean(), 100 * g.std(ddof=1), 100 * dm.std(ddof=1), 100 * ev["cost"].mean()))

days = ev["day"].unique()
by_day = {d: ev[ev["day"] == d] for d in days}


def sim(n_days, per_day_scale, frac, edge, gk, n_sim=4000):
    """검증 구간 n_days 일을 날 단위로 뽑고, 그 사건의 frac 만 묶음에 든다고 본다(무작위 = 지표에 정보가 없다). 묶음 손익에 edge 를 더한다.
    돌려주는 것: 묶음의 (평균 손익 > 평균 비용) 인 비율, 묶음 사건 수 중앙값."""
    ok, ns = 0, []
    for _ in range(n_sim):
        pick = rng.choice(days, size=n_days, replace=True)
        parts = [by_day[d] for d in pick]
        sub = pd.concat(parts)
        if per_day_scale != 1.0:
            sub = sub.sample(n=max(5, int(round(len(sub) * per_day_scale))), replace=True, random_state=int(rng.integers(1 << 31)))
        m = rng.random(len(sub)) < frac
        if m.sum() < 5:
            continue
        g = sub[gk].to_numpy()[m] + edge
        c = sub["cost"].to_numpy()[m]
        ok += g.mean() > c.mean()
        ns.append(int(m.sum()))
    return ok / max(1, len(ns)), int(np.median(ns))


base_per_day = len(ev) / 91.0
print("\n검증 구간 10일, 묶음 = 사건의 5분의 1 또는 3분의 1. '합격선(묶음 평균 손익 > 묶음 평균 비용)을 넘을 확률'")
print("| 하루 사건 수 | 묶음 | 답 | 묶음 사건 수 | 정보가 없을 때(참값 0) | 참값이 비용과 같을 때(+0.4%) | 참값 +0.8% | 참값 +1.2% |")
print("|---|---|---|---|---|---|---|---|")
for per_day in (13.5, 30.0):
    for frac, fname in ((0.2, "5분의 1"), (1 / 3, "3분의 1")):
        for gk, name in (("g2", "±2%"), ("g3", "±3%")):
            res = [sim(10, per_day / base_per_day, frac, e, gk) for e in (0.0, 0.004, 0.008, 0.012)]
            print("| %.1f | %s | %s | %d | %.0f%% | %.0f%% | %.0f%% | %.0f%% |" % (per_day, fname, name, res[0][1], 100 * res[0][0], 100 * res[1][0], 100 * res[2][0], 100 * res[3][0]))
