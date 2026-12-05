# -*- coding: utf-8 -*-
"""거꾸로 보는 표 — plan.md 의 정의 그대로. 묘사용이고 통과 판정이 아니다(저점은 나중에야 저점인 줄 안다).

  탐색 구간의 지그재그 저점을 '그 뒤 +10% 이상' 과 '+5 ~ 10%' 로 나누고, 저점 240·120·60·30·15·5분 전과 저점 시각에서
  지표 233개의 차이(평균 차 ÷ 합친 표준편차, 값은 1 ~ 99% 로 잘라서)를 낸다. 시각마다 차이가 큰 상위 20개.
사용: backward.py OUT_ZZ   (zz.npz, labels.npz, features.npz, past.npz → backward.md)"""
import datetime as dt
import sys
from pathlib import Path

import numpy as np

OUT = Path(sys.argv[1])
UTC = dt.timezone.utc
OFFS = (-240, -120, -60, -30, -15, -5, 0)
zz = np.load(OUT / "zz.npz")
Z, T0 = zz["z"], int(zz["t0"])
split = int(dt.datetime(2026, 6, 1, tzinfo=UTC).timestamp() // 60) - T0
big = Z[Z[:, 1] < split][:, 3] >= 0.10
fz, pz = np.load(OUT / "features.npz"), np.load(OUT / "past.npz")
names = [str(x) for x in fz["names"]] + [str(x) for x in pz["names"]]
groups = [str(x) for x in fz["groups"]] + ["⑧ 과거 창"] * len(pz["names"])
FM = np.concatenate([fz["F"], pz["F"]], 1).astype(np.float64)
NE, NJ = len(big), len(OFFS)
assert FM.shape[0] == NE * NJ
FM = FM.reshape(NE, NJ, -1)
SKIP = {"since_t0", "nth_today", "n_7d", "mkt_n_crash", "n_crash_starts_15", "legs", "crash_r15", "sigma", "hour_kst", "weekday", "days_listed"}   # 저점을 '사건' 으로 둬서 뜻이 달라지거나 시각뿐인 것
D = np.full((len(names), NJ), np.nan)
MB, MS = np.full((len(names), NJ), np.nan), np.full((len(names), NJ), np.nan)
for fi, nm in enumerate(names):
    if nm in SKIP:
        continue
    for j in range(NJ):
        x = FM[:, j, fi]
        fin = np.isfinite(x)
        if (fin & big).sum() < 200 or (fin & ~big).sum() < 200:
            continue
        lo, hi = np.quantile(x[fin], [0.01, 0.99])
        v = np.clip(x, lo, hi)
        a, b = v[fin & big], v[fin & ~big]
        sd = np.sqrt((a.var(ddof=1) * (len(a) - 1) + b.var(ddof=1) * (len(b) - 1)) / (len(a) + len(b) - 2))
        if sd > 0:
            D[fi, j], MB[fi, j], MS[fi, j] = (a.mean() - b.mean()) / sd, np.median(a), np.median(b)
top = set()
for j in range(NJ):
    order = np.argsort(-np.nan_to_num(np.abs(D[:, j]), nan=-1))[:20]
    top |= {int(i) for i in order if np.isfinite(D[i, j])}
md = ["## 거꾸로 보는 표 — 크게 오른 저점과 그러지 못한 저점 (탐색 구간, 묘사용)", "",
      "지그재그 저점 %d개 가운데 그 뒤 +10%% 이상 오른 것 %d개(%.0f%%), +5 ~ 10%% 에 그친 것 %d개." % (NE, big.sum(), 100 * big.mean(), (~big).sum()),
      "값 = (크게 오른 무리의 평균 − 그러지 못한 무리의 평균) ÷ 합친 표준편차. 굵은 글씨는 그 시각의 상위 20개. ±0.1 아래는 사실상 차이가 없다.",
      "지표는 저점 시각을 '사건 시작' 으로 두고 계산했다. 틱·선물 지표는 그날 파일이 있는 저점에서만 값이 있다.", "",
      "| 지표 | 묶음 | " + " | ".join("%d분 전" % -o if o else "저점" for o in OFFS) + " | 저점 시각의 중앙값: 크게 오른 / 그러지 못한 |", "|---|---|" + "---|" * (NJ + 1)]
rank = {j: set(np.argsort(-np.nan_to_num(np.abs(D[:, j]), nan=-1))[:20].tolist()) for j in range(NJ)}
for fi in sorted(top, key=lambda i: -np.nanmax(np.abs(D[i]))):
    cells = []
    for j in range(NJ):
        s = "-" if not np.isfinite(D[fi, j]) else "%+.2f" % D[fi, j]
        cells.append("**%s**" % s if fi in rank[j] and np.isfinite(D[fi, j]) else s)
    md.append("| `%s` | %s | %s | %.4g / %.4g |" % (names[fi], groups[fi], " | ".join(cells), MB[fi, -1], MS[fi, -1]))
md += ["", "가장 큰 차이(절댓값): " + ", ".join("%s %.2f" % ("%d분 전" % -o if o else "저점", np.nanmax(np.abs(D[:, j]))) for j, o in enumerate(OFFS)) + "."]
(OUT / "backward.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print("\n".join(md))
