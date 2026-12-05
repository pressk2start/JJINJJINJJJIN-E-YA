# -*- coding: utf-8 -*-
"""결합과 기준 후보 비교 — 고문 판정 2026-12-04 ① 6번(⑥ 기준 후보)·7번. 확인 구간은 쓰지 않는다.

미리 정한 것 [정함, 2026-12-04, screen.py 결과를 본 뒤·결합 결과를 보기 전]
  쓰는 지표: screen.py 에서 검증까지 통과한 지표(답과 상관없이 이름으로 모음) + 9년 조합 combo9(판정 ⑥ 의 기준 후보).
  ⑥ 기준 후보: combo9 = 1 인 행의 탐색·검증 성적(비용 뒤 날짜별 평균, '+X 먼저', 본전 비용)을 그대로 낸다 — 미리 정한 가설이라 검증 구간에서 바로 본다.
  둘씩 결합: 답(±2%, ±3%)마다 지표 쌍마다 3분위 × 3분위(이진 지표는 값 그대로) 칸을 만들고, 탐색에서 행 1,000개·날 30일 이상인 칸 중
             비용 뒤 날짜별 평균이 가장 높은 칸 하나를 고른다. 그 칸을 검증 구간에서 그대로 본다. 쌍 수와 칸 수를 적는다.
  얕은 나무: 답마다 회귀 나무(깊이 3, 잎마다 행 3,000개 이상)를 탐색 구간 행으로 '비용 뒤 손익' 에 맞추고, 검증 구간에 그대로 적용한다.
             탐색에서 예측이 가장 높은 잎과, 예측이 0 보다 큰 행 전체의 검증 성적을 낸다.
  검증 구간은 지표를 고를 때 이미 썼다 — 여기서 검증 성적이 좋아도 확인 구간(2024-11 ~ 2025-11)과 새 신호로만 판정한다(판정 5번).
사용: combine.py OUT [답 파일 — screen.py 와 같다]"""
import datetime as dt
import itertools
import math
import sys
from pathlib import Path

import numpy as np
from sklearn.tree import DecisionTreeRegressor

OUT = Path(sys.argv[1])
UTC = dt.timezone.utc
mi = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() // 60)
LABF = sys.argv[2] if len(sys.argv) > 2 else "labels.npz"
SUF = "_trade" if "trade" in LABF else ""
lab = np.load(OUT / LABF)
fz = np.load(OUT / "features.npz")
FM, names = fz["F"], [str(x) for x in fz["names"]]
T0 = int(lab["t0"])
EV = lab["ev"]
NE, NJ = len(EV), 61
D = lab["d"].astype(np.int64)
COST = lab["cost"]
UNF = lab["unfilled"]
ev_t0 = EV[:, 1].astype(np.int64)
row_t0 = np.repeat(ev_t0, NJ)
EXPR = (T0 + row_t0) < mi("2026-06-01")
VALR = ~EXPR
scr = np.load(OUT / ("screen%s.npy" % SUF), allow_pickle=True)
valid = sorted({r["name"] for r in scr if r.get("pass_val")})
use = valid + (["combo9"] if "combo9" not in valid else [])
XS = ("x2", "x3")
XN = {"x2": "±2%", "x3": "±3%"}


def day_avg(vals, mask):
    v, dd = vals[mask], D[mask]
    ok = np.isfinite(v)
    v, dd = v[ok], dd[ok]
    if len(v) == 0:
        return np.nan, 0
    u, inv = np.unique(dd, return_inverse=True)
    m = np.bincount(inv, weights=v) / np.bincount(inv)
    days = (T0 + u) // 1440
    du, di = np.unique(days, return_inverse=True)
    return float((np.bincount(di, weights=m) / np.bincount(di)).mean()), len(du)


def summary(x, mask):
    y, g = lab["y_" + x], lab["g_" + x]
    m = mask & ~UNF & (y != -9)
    net, nd = day_avg(g - COST, m)
    gross, _ = day_avg(g, m)
    res = m & ((y == 1) | (y == -1))
    up = float((y[res] == 1).mean()) if res.any() else np.nan
    return {"rows": int(m.sum()), "days": nd, "net": net, "gross": gross, "up": up, "cost": float(np.nanmean(COST[m])) if m.any() else np.nan}


def pct(v, d=2):
    return "-" if v is None or not np.isfinite(v) else ("%+." + str(d) + "f%%") % (100 * v)


def sh(v):
    return "-" if not np.isfinite(v) else "%.1f%%" % (100 * v)


md = ["## 결합과 기준 후보", "", "쓴 지표: 검증까지 통과한 %d개(%s) + 9년 조합 `combo9`." % (len(valid), ", ".join("`%s`" % v for v in valid)), ""]

# ---- ⑥ 기준 후보
cb = FM[:, names.index("combo9")]
md += ["### ⑥ 기준 후보 — 9년 조합 (그 종목 4시간 ≤ −5.92% + BTC 24시간 ≤ −1.73%)", "",
       "| 답 | 구간 | 행 / 날 | '+X 먼저' (닿은 것 중) | 비용 전 (본전 비용) | 비용 뒤 날짜별 | 평균 비용 |", "|---|---|---|---|---|---|---|"]
for x in XS:
    for nm, per in (("탐색", EXPR), ("검증", VALR)):
        for lbl, m in (("조합 1", cb == 1), ("조합 0", cb == 0)):
            s = summary(x, per & m)
            md.append("| %s | %s · %s | %d / %d | %s | %s | %s | %s |" % (XN[x], nm, lbl, s["rows"], s["days"], sh(s["up"]), pct(s["gross"], 3), pct(s["net"]), pct(s["cost"], 3).lstrip("+")))
md.append("")


# ---- 둘씩 결합
def cells(v, mask_exp):
    f = v[mask_exp & np.isfinite(v)]
    u = np.unique(f)
    if len(u) <= 6:
        return ("cat", u)
    return ("q", np.unique(np.quantile(f, [1 / 3, 2 / 3])))


def assign(v, spec):
    kind, e = spec
    b = np.full(len(v), -1, dtype=np.int64)
    ok = np.isfinite(v)
    if kind == "cat":
        b[ok] = np.searchsorted(e, v[ok])
        b[ok & ~np.isin(v, e)] = -1
    else:
        b[ok] = np.searchsorted(e, v[ok], side="right")
    return b, (len(e) if kind == "cat" else len(e) + 1)


B = {}
for nm in use:
    v = FM[:, names.index(nm)]
    B[nm] = assign(v, cells(v, EXPR))
pairs = list(itertools.combinations(use, 2))
res = {x: [] for x in XS}
n_cells = 0
for x in XS:
    y, g = lab["y_" + x], lab["g_" + x]
    base = ~UNF & (y != -9)
    net_all = g - COST
    for a, b in pairs:
        ba, na = B[a]
        bb, nb = B[b]
        best = None
        for i in range(na):
            for j in range(nb):
                n_cells += 1
                m = EXPR & base & (ba == i) & (bb == j)
                if m.sum() < 1000:
                    continue
                net, nd = day_avg(net_all, m)
                if nd < 30:
                    continue
                if best is None or net > best[0]:
                    best = (net, i, j, int(m.sum()), nd)
        if best is None:
            continue
        net, i, j, rows, nd = best
        mv = VALR & (ba == i) & (bb == j)
        res[x].append({"a": a, "b": b, "i": i, "j": j, "exp": summary(x, EXPR & (ba == i) & (bb == j)), "val": summary(x, mv)})
md += ["### 둘씩 결합", "",
       "지표 쌍 %d개 × 답 2개, 칸 %d개를 봤다. 쌍마다 탐색에서 가장 좋은 칸 하나를 골라 검증에서 그대로 봤다." % (len(pairs), n_cells), ""]
for x in XS:
    rr = sorted(res[x], key=lambda r: -r["exp"]["net"])
    pos_val = sum(1 for r in rr if np.isfinite(r["val"]["net"]) and r["val"]["net"] > 0)
    md += ["**%s** — 고른 칸의 검증 비용 뒤 평균이 0 보다 큰 쌍: %d / %d." % (XN[x], pos_val, len(rr)), "",
           "| 쌍 (칸: 3분위 번호, 0 = 낮음) | 탐색 행 / 날 · '+X 먼저' · 비용 뒤 · 본전 | 검증 행 / 날 · '+X 먼저' · 비용 뒤 · 본전 |", "|---|---|---|"]
    for r in rr[:12]:
        e, v = r["exp"], r["val"]
        md.append("| `%s`=%d × `%s`=%d | %d / %d · %s · %s · %s | %d / %d · %s · %s · %s |" % (
            r["a"], r["i"], r["b"], r["j"], e["rows"], e["days"], sh(e["up"]), pct(e["net"]), pct(e["gross"], 3),
            v["rows"], v["days"], sh(v["up"]), pct(v["net"]), pct(v["gross"], 3)))
    md.append("")

# ---- 얕은 나무
md += ["### 얕은 나무 (깊이 3, 잎마다 행 3,000개 이상, 탐색으로 맞추고 검증에 적용)", ""]
cols = [names.index(nm) for nm in use]
for x in XS:
    y, g = lab["y_" + x], lab["g_" + x]
    base = ~UNF & (y != -9) & np.isfinite(g)
    tr = EXPR & base
    Xtr, ytr = FM[tr][:, cols], (g - COST)[tr]
    tree = DecisionTreeRegressor(max_depth=3, min_samples_leaf=3000, random_state=0).fit(Xtr, ytr)
    Xall = FM[:, cols]
    pred = tree.predict(np.where(np.isfinite(Xall), Xall, np.nan))
    leaf = tree.apply(np.where(np.isfinite(Xall), Xall, np.nan))
    leaves = sorted(np.unique(leaf[tr]), key=lambda l: -float(pred[tr][leaf[tr] == l][0]))
    md += ["**%s** — 잎 %d개." % (XN[x], len(leaves)), "",
           "| 잎 (탐색 예측 순) | 탐색 행 / 날 · '+X 먼저' · 비용 뒤 · 본전 | 검증 행 / 날 · '+X 먼저' · 비용 뒤 · 본전 |", "|---|---|---|"]
    for l in leaves[:4]:
        e, v = summary(x, EXPR & (leaf == l)), summary(x, VALR & (leaf == l))
        md.append("| %d | %d / %d · %s · %s · %s | %d / %d · %s · %s · %s |" % (
            l, e["rows"], e["days"], sh(e["up"]), pct(e["net"]), pct(e["gross"], 3), v["rows"], v["days"], sh(v["up"]), pct(v["net"]), pct(v["gross"], 3)))
    e, v = summary(x, EXPR & (pred > 0)), summary(x, VALR & (pred > 0))
    md += ["| 예측 > 0 인 행 전체 | %d / %d · %s · %s · %s | %d / %d · %s · %s · %s |" % (
        e["rows"], e["days"], sh(e["up"]), pct(e["net"]), pct(e["gross"], 3), v["rows"], v["days"], sh(v["up"]), pct(v["net"]), pct(v["gross"], 3)), ""]
    imp = sorted(zip(use, tree.feature_importances_), key=lambda t: -t[1])
    md += ["나무가 쓴 지표: " + ", ".join("`%s` %.0f%%" % (n, 100 * w) for n, w in imp if w > 0), ""]
(OUT / ("combine%s.md" % SUF)).write_text("\n".join(md) + "\n", encoding="utf-8")
print("\n".join(md))
