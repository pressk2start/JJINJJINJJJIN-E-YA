# -*- coding: utf-8 -*-
"""조건 없이 샀을 때의 기준선 — 답 파일(1분봉 답 labels.npz 또는 체결 답 labels_trade.npz)마다. 정의는 events.py 와 같다.
사용: baseline.py OUT [답 파일]"""
import datetime as dt
import math
import sys
from pathlib import Path

import numpy as np

OUT = Path(sys.argv[1])
LABF = sys.argv[2] if len(sys.argv) > 2 else "labels.npz"
SUF = "_trade" if "trade" in LABF else ""
UTC = dt.timezone.utc
mi = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() // 60)
R = np.load(OUT / LABF)
T0 = int(R["t0"])
EV = R["ev"]
ev_t = EV[:, 1].astype(np.int64)
per = np.where(T0 + ev_t < mi("2026-06-01"), 0, 1)
rows_per = per[R["evi"].astype(np.int64)]
XS = ("x1", "x2", "x3", "s2", "s3")
XNAME = {"x1": "±1% (참고)", "x2": "±2% (주)", "x3": "±3% (주)", "s2": "±2σ", "s3": "±3σ"}
J = R["j"]
JB = (("j = 0 (사건 시각)", J == 0), ("j = 1~15", (J >= 1) & (J <= 15)), ("j = 16~60", J >= 16), ("j = 0~60 전부", J >= 0))


def day_mean(vals, minute):
    ok = np.isfinite(vals)
    vals, minute = vals[ok], minute[ok]
    if len(vals) == 0:
        return np.array([])
    u, inv = np.unique(minute, return_inverse=True)
    m = np.bincount(inv, weights=vals) / np.bincount(inv)
    du, dinv = np.unique((T0 + u) // 1440, return_inverse=True)
    return np.bincount(dinv, weights=m) / np.bincount(dinv)


def pct(v, d=2):
    return "-" if v is None or not np.isfinite(v) else ("%+." + str(d) + "f%%") % (100 * v)


def ci(dv):
    if len(dv) < 2:
        return "-"
    h = 1.96 * dv.std(ddof=1) / math.sqrt(len(dv))
    return "%s [%s, %s]" % (pct(dv.mean()), pct(dv.mean() - h), pct(dv.mean() + h))


out = ["## 기준선 — 조건 없이 샀을 때 (%s)" % ("체결 답: +X 는 목표가 초과 체결, −X 는 손절가 이하 첫 체결" if SUF else "1분봉 답"), "",
       "**넘어야 할 선 (판정 ② 5):** ±X 가 대칭이면, 판가름 난 사건 중 '+X 먼저' 비율이 50% + 왕복 비용 ÷ (2X) 를 넘어야 남는다(미도달·갭은 무시한 어림). "
       "예: X 3%, 비용 0.2% → 53.3%. 이 연구 사건의 평균 비용 0.41% 로는 ±2% 에서 60.3%, ±3% 에서 56.9%.", ""]
for p, name in ((0, "탐색 2025-11-21 ~ 2026-05-31"), (1, "검증 2026-06-01 ~ 2026-11-20")):
    out += ["### %s" % name, "",
            "| 답 | 판단 시점 | 행 | +X 먼저 | −X 먼저 | 같은 분(미상) | 240분 미도달 | 판가름 난 것 중 +X 먼저 | 넘어야 할 선 | 비용 전 (= 본전 비용) | 비용 뒤 날짜별 [95%] | 스트레스(비용 3배) | 평균 비용 |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for x in XS:
        y, g = R["y_" + x], R["g_" + x]
        for jn, jm in JB:
            m = jm & (rows_per == p) & (y != -9)
            if not m.any():
                continue
            yy = y[m]
            res = (yy == 1).sum() + (yy == -1).sum()
            gross = day_mean(g[m], R["d"][m])
            net = day_mean(g[m] - R["cost"][m], R["d"][m])
            stress = day_mean(g[m] - 3 * R["cost"][m], R["d"][m])
            cost = float(np.nanmean(R["cost"][m]))
            line = "-"
            if x.startswith("x"):
                line = "%.1f%%" % (100 * (0.5 + cost / (2 * float(x[1:]) / 100)))
            out.append("| %s | %s | %d | %.1f%% | %.1f%% | %.2f%% | %.1f%% | %.1f%% | %s | %s | %s | %s | %s |" % (
                XNAME[x], jn, int(m.sum()), 100 * (yy == 1).mean(), 100 * (yy == -1).mean(), 100 * (yy == 2).mean(), 100 * (yy == 0).mean(),
                100 * (yy == 1).sum() / max(1, res), line, pct(gross.mean(), 3), ci(net), pct(stress.mean()), pct(cost, 3).lstrip("+")))
    out.append("")
(OUT / ("baseline%s.md" % SUF)).write_text("\n".join(out), encoding="utf-8")
print("\n".join(out))
