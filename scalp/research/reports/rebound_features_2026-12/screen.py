# -*- coding: utf-8 -*-
"""지표 하나씩 가리기 — 고문 판정 2026-12-04 ① 6번. 탐색 구간에서 통과한 것만 검증 구간에서 다시 본다. 확인 구간(2024-11 ~ 2025-11)은 쓰지 않는다.

미리 정한 것 [정함, 2026-12-04, 결과를 보기 전]
  답: 주 = ±2%, ±3% (판정 3번). 지표 × 답마다 따로 본다.
  나누기: 탐색 구간의 값으로 5분위 경계를 정하고(검증 구간에도 같은 경계), 값의 종류가 6개 이하인 지표는 값 그대로 묶는다.
  잣대: '닿은 것 중 +X 먼저' 비율(+X 먼저 ÷ (+X 먼저 + −X 먼저))의 맨 위 묶음 − 맨 아래 묶음.
  우연 수준: 같은 날(UTC) 안에서 사건끼리 답(판단 시점 61개 묶음 통째로)을 섞는 순열 검정 500번, 양쪽 p = (1 + |섞은 값| ≥ |실제 값| 인 횟수) ÷ 501.
  달별 방향: 달마다 같은 잣대를 내고, 전체와 부호가 같은 달의 수.
  탐색 통과: p < 0.01 이고 7개 달 중 5개 이상 같은 방향.
  검증 통과: 탐색과 같은 방향, p < 0.05, 6개 달 중 4개 이상 같은 방향.
  함께 적는 것(통과 기준 아님): 묶음마다 비용 뒤 손익(날짜별 평균), 본전 비용, 날 단위로 '맨 위 묶음이 맨 아래보다 높았던 날' 비율.
  지표 × 답 = 검정 수를 머리에 적는다. 우연히 통과할 기대 수 = 검정 수 × 0.01 × (5개 달 이상 같은 방향일 확률).
사용: screen.py OUT [답 파일 — 기본 labels.npz(1분봉 답), labels_trade.npz 면 체결 답(판정 12/04 ② 2)이고 결과 파일 이름 끝에 _trade]"""
import datetime as dt
import math
import sys
from pathlib import Path

import numpy as np

OUT = Path(sys.argv[1])
UTC = dt.timezone.utc
mi = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() // 60)
LABF = sys.argv[2] if len(sys.argv) > 2 else "labels.npz"
SUF = "_trade" if "trade" in LABF else ""
lab = np.load(OUT / LABF)
fz = np.load(OUT / "features.npz")
FM, names, groups = fz["F"], [str(x) for x in fz["names"]], [str(x) for x in fz["groups"]]
T0 = int(lab["t0"])
EV = lab["ev"]
NE, NJ = len(EV), 61
evi, J, D = lab["evi"].astype(np.int64), lab["j"].astype(np.int64), lab["d"].astype(np.int64)
assert len(evi) == NE * NJ and (evi.reshape(NE, NJ) == np.arange(NE)[:, None]).all() and (J.reshape(NE, NJ) == np.arange(NJ)).all()
COST = lab["cost"].reshape(NE, NJ)
UNF = lab["unfilled"].reshape(NE, NJ)
ev_t0 = EV[:, 1].astype(np.int64)
ev_day = (T0 + ev_t0) // 1440
ev_month = np.array([dt.datetime.fromtimestamp((T0 + t) * 60, tz=UTC).strftime("%Y-%m") for t in ev_t0])
EXP = (T0 + ev_t0) < mi("2026-06-01")
VAL = ~EXP
NPERM, SEED = 500, 20261204
MAIN = ("x2", "x3")
XV = {"x2": 0.02, "x3": 0.03}


def grid(name):
    return lab[name].reshape(NE, NJ)


Y = {x: grid("y_" + x) for x in MAIN}
G = {x: grid("g_" + x) for x in MAIN}


def perms(mask_ev):
    """사건 순서를 같은 날 안에서만 섞는 순열들 (탐색·검증 각각)."""
    rng = np.random.default_rng(SEED)
    ids = np.where(mask_ev)[0]
    days = ev_day[ids]
    out = []
    order = np.argsort(days, kind="stable")
    ids, days = ids[order], days[order]
    cuts = np.flatnonzero(np.diff(days)) + 1
    groups_ = np.split(ids, cuts)
    for _ in range(NPERM):
        p = np.arange(NE)
        for g in groups_:
            if len(g) > 1:
                p[g] = g[rng.permutation(len(g))]
        out.append(p)
    return out


PERM = {"exp": perms(EXP), "val": perms(VAL)}


def bins_for(x_exp_rows):
    v = x_exp_rows[np.isfinite(x_exp_rows)]
    u = np.unique(v)
    if len(u) <= 6:
        return ("cat", u)
    edges = np.unique(np.quantile(v, [0.2, 0.4, 0.6, 0.8]))
    return ("q", edges)


def assign(X, spec):
    kind, e = spec
    B = np.full(X.shape, -1, dtype=np.int64)
    ok = np.isfinite(X)
    if kind == "cat":
        B[ok] = np.searchsorted(e, X[ok])
        B[ok & ~np.isin(X, e)] = -1
    else:
        B[ok] = np.searchsorted(e, X[ok], side="right")
    return B


def stat(B, Yg, mask_ev, nb):
    """맨 위 묶음 − 맨 아래 묶음의 '닿은 것 중 +X 먼저' 비율 (행 기준)."""
    m = mask_ev[:, None] & (B >= 0) & ((Yg == 1) | (Yg == -1))           # 미체결 행은 답이 −9 라 빠진다
    b = B[m]
    up = (Yg[m] == 1).astype(float)
    n = np.bincount(b, minlength=nb)
    s = np.bincount(b, weights=up, minlength=nb)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = s / n
    return r[nb - 1] - r[0], r, n


def month_dirs(B, Yg, mask_ev, nb, sign):
    hits, tot = 0, 0
    for mo in np.unique(ev_month[mask_ev]):
        mm = mask_ev & (ev_month == mo)
        d, _r, n = stat(B, Yg, mm, nb)
        if np.isfinite(d) and n[0] >= 30 and n[nb - 1] >= 30:
            tot += 1
            hits += int(np.sign(d) == sign)
    return hits, tot


def day_avg(vals, mask, d_rows):
    v, dd = vals[mask], d_rows[mask]
    ok = np.isfinite(v)
    v, dd = v[ok], dd[ok]
    if len(v) == 0:
        return np.nan, 0
    u, inv = np.unique(dd, return_inverse=True)
    m = np.bincount(inv, weights=v) / np.bincount(inv)
    days = (T0 + u) // 1440
    du, di = np.unique(days, return_inverse=True)
    dm = np.bincount(di, weights=m) / np.bincount(di)
    return float(dm.mean()), len(dm)


DG = D.reshape(NE, NJ)


def pnl_by_bin(B, x, mask_ev, nb):
    out = []
    for b in range(nb):
        m = mask_ev[:, None] & (B == b) & ~UNF
        net, nd = day_avg(G[x] - COST, m, DG)
        gross, _ = day_avg(G[x], m, DG)
        out.append((net, gross, nd))
    return out


def daywin(B, Yg, mask_ev, nb, sign):
    """날마다 맨 위 − 맨 아래 비율을 내고, 전체 방향과 같은 날의 비율."""
    m = mask_ev[:, None] & (B >= 0) & ((Yg == 1) | (Yg == -1))
    days = np.repeat(ev_day[:, None], NJ, 1)[m]
    b, up = B[m], (Yg[m] == 1).astype(float)
    win = tot = 0
    for dd in np.unique(days):
        k = days == dd
        lo, hi = (b[k] == 0), (b[k] == nb - 1)
        if lo.sum() >= 5 and hi.sum() >= 5:
            tot += 1
            win += int(np.sign(up[k][hi].mean() - up[k][lo].mean()) == sign)
    return win, tot


def daytest(B, Yg, mask_ev, nb):
    """[정정 2026-12-05 에 더함, 통과 기준 아님] 날을 한 단위로 본 검정. 날마다 (맨 위 − 맨 아래) 비율 차이를 내고(두 묶음 모두 5행 이상인 날),
    그 평균이 0 인지 본다(t 검정, 날 수가 100 을 넘어 정규 근사). 같은 날 사건들이 함께 움직여도 부풀지 않는다 → (평균 차이, p, 날 수)."""
    m = mask_ev[:, None] & (B >= 0) & ((Yg == 1) | (Yg == -1))
    days = np.repeat(ev_day[:, None], NJ, 1)[m]
    b, up = B[m], (Yg[m] == 1).astype(float)
    v = []
    for dd in np.unique(days):
        k = days == dd
        lo, hi = (b[k] == 0), (b[k] == nb - 1)
        if lo.sum() >= 5 and hi.sum() >= 5:
            v.append(up[k][hi].mean() - up[k][lo].mean())
    v = np.array(v)
    if len(v) < 10 or v.std(ddof=1) == 0:
        return float("nan"), float("nan"), len(v)
    t = v.mean() / (v.std(ddof=1) / math.sqrt(len(v)))
    return float(v.mean()), float(math.erfc(abs(t) / math.sqrt(2))), len(v)


rows = []
n_tests = 0
skipped = []          # 검정하지 못한 것 (묶음이 하나뿐이거나 잣대를 낼 수 없음) — 보고서 머리에 적는다
for fi, name in enumerate(names):
    X = FM[:, fi].reshape(NE, NJ)
    spec = bins_for(X[EXP])
    nb = len(spec[1]) + (0 if spec[0] == "cat" else 1)
    if nb < 2:
        skipped.append(name)
        continue
    B = assign(X, spec)
    squeezed = False
    if spec[0] == "q":
        # [정정 2026-12-05] 값이 한쪽에 몰린 지표(예: 0 이 20% 넘는 것)는 5분위 경계가 최솟값과 겹쳐 맨 아래 묶음이 빈다.
        # 처음에는 그런 지표 24개를 검정 수에는 세고 실제로는 조용히 건너뛰었다. 탐색 구간에서 빈 묶음은 없애고 번호를 당긴다
        # (경계와 묶는 법은 그대로다 — 이미 검정한 지표의 결과는 바뀌지 않는다). 탐색에 없던 묶음에 드는 검증 행은 뺀다.
        used = np.unique(B[EXP][B[EXP] >= 0])
        if len(used) < nb:
            okb = B >= 0
            pos = np.searchsorted(used, B[okb])
            hit = (pos < len(used)) & (used[np.minimum(pos, len(used) - 1)] == B[okb])
            Bn = np.full(B.shape, -1, dtype=np.int64)
            Bn[okb] = np.where(hit, pos, -1)
            B, nb, squeezed = Bn, len(used), True
            if nb < 2:
                skipped.append(name)
                continue
    for x in MAIN:
        Yg = Y[x]
        d0, r0, n0 = stat(B, Yg, EXP, nb)
        if not np.isfinite(d0):
            skipped.append("%s(%s)" % (name, x))
            continue
        n_tests += 1
        null = np.array([stat(B, Yg[p], EXP, nb)[0] for p in PERM["exp"]])
        p_exp = (1 + np.sum(np.abs(null) >= abs(d0))) / (1 + NPERM)
        sign = np.sign(d0)
        mh, mt = month_dirs(B, Yg, EXP, nb, sign)
        pass_exp = p_exp < 0.01 and mh >= 5
        rec = {"name": name, "group": groups[fi], "x": x, "nb": nb, "kind": spec[0], "edges": spec[1], "squeezed": squeezed, "d_exp": d0, "r_exp": r0, "n_exp": n0,
               "p_exp": p_exp, "mon_exp": (mh, mt), "pass_exp": pass_exp, "pnl_exp": pnl_by_bin(B, x, EXP, nb), "dw_exp": daywin(B, Yg, EXP, nb, sign)}
        if pass_exp:
            rec["dt_exp"] = daytest(B, Yg, EXP, nb)
        if pass_exp:
            d1, r1, n1 = stat(B, Yg, VAL, nb)
            null1 = np.array([stat(B, Yg[p], VAL, nb)[0] for p in PERM["val"]])
            p_val = (1 + np.sum(np.abs(null1) >= abs(d1))) / (1 + NPERM)
            vh, vt = month_dirs(B, Yg, VAL, nb, sign)
            rec.update({"d_val": d1, "r_val": r1, "n_val": n1, "p_val": p_val, "mon_val": (vh, vt), "pnl_val": pnl_by_bin(B, x, VAL, nb),
                        "dw_val": daywin(B, Yg, VAL, nb, sign), "dt_val": daytest(B, Yg, VAL, nb),
                        "pass_val": bool(np.sign(d1) == sign and p_val < 0.05 and vh >= 4)})
        rows.append(rec)
    if fi % 20 == 0:
        print("  %d / %d" % (fi + 1, len(names)), flush=True)


def pct(v, d=1):
    return "-" if v is None or not np.isfinite(v) else ("%+." + str(d) + "f%%") % (100 * v)


def share(v):
    return "-" if not np.isfinite(v) else "%.1f%%" % (100 * v)


np.save(OUT / ("screen%s.npy" % SUF), np.array(rows, dtype=object), allow_pickle=True)
passed_e = [r for r in rows if r["pass_exp"]]
passed_v = [r for r in passed_e if r.get("pass_val")]
md = ["## 지표 하나씩 가리기", "",
      "- 지표 %d개 × 답 2개(±2%%, ±3%%) 가운데 실제로 검정한 것 %d개. 탐색 통과 기준(p < 0.01, 7개 달 중 5개 이상 같은 방향)을 우연히 넘을 기대 수는 "
      "순열 검정이 맞게 보정돼 있다면 많아야 %.1f개다(여러 종목이 함께 쓰는 시장 지표는 이보다 많다 — 머리의 정정 절)." % (len(names), n_tests, n_tests * 0.01),
      "- 검정하지 못한 것: %s." % (", ".join("`%s`" % s_ for s_ in skipped) if skipped else "없음"),
      "- 값이 한쪽에 몰려 묶음이 5개보다 적은 지표(빈 묶음을 없앰): %s." % (", ".join("`%s`(%d)" % (n_, b_) for n_, b_ in sorted({(r["name"], r["nb"]) for r in rows if r.get("squeezed")})) or "없음"),
      "- 탐색 통과 %d개, 그중 검증 통과 %d개." % (len(passed_e), len(passed_v)), ""]
md += ["### 검증까지 통과한 지표", ""]
n_hold = 0
if passed_v:
    md += ["'날 단위 p' 는 통과 기준이 아니다(정정 때 더한 참고 열). 날마다 낸 (맨 위 − 맨 아래) 차이의 평균이 0 인지 본 것으로, 탐색·검증 둘 다 0.05 아래이고 방향이 같으면 '버팀'이다.", "",
           "| 지표 | 답 | 방향 | 탐색: 맨 아래 → 맨 위 '+X 먼저' | p | 달 | 검증: 맨 아래 → 맨 위 | p | 달 | 맨 위 묶음 비용 뒤 (탐색 / 검증) | 맨 위 묶음 본전 비용 (탐색 / 검증) | 날 단위 p (탐색 / 검증) |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(passed_v, key=lambda r: -abs(r["d_val"])):
        top = r["nb"] - 1 if r["d_exp"] > 0 else 0
        de, dv = r["dt_exp"], r["dt_val"]
        holds = de[1] < 0.05 and dv[1] < 0.05 and np.sign(de[0]) == np.sign(r["d_exp"]) and np.sign(dv[0]) == np.sign(r["d_exp"])
        n_hold += int(holds)
        md.append("| `%s` | %s | %s | %s → %s | %.3f | %d/%d | %s → %s | %.3f | %d/%d | %s / %s | %s / %s | %.3f / %.3f%s |" % (
            r["name"], "±2%" if r["x"] == "x2" else "±3%", "클수록 +" if r["d_exp"] > 0 else "작을수록 +",
            share(r["r_exp"][0]), share(r["r_exp"][-1]), r["p_exp"], *r["mon_exp"], share(r["r_val"][0]), share(r["r_val"][-1]), r["p_val"], *r["mon_val"],
            pct(r["pnl_exp"][top][0], 2), pct(r["pnl_val"][top][0], 2), pct(r["pnl_exp"][top][1], 2), pct(r["pnl_val"][top][1], 2), de[1], dv[1], "" if holds else " ✗"))
    md += ["", "날 단위로도 버티는 것: %d / %d (✗ = 버티지 못함)." % (n_hold, len(passed_v))]
else:
    md.append("없음.")
md += ["", "### 탐색만 통과하고 검증에서 떨어진 지표", ""]
fail_v = [r for r in passed_e if not r.get("pass_val")]
if fail_v:
    md += ["| 지표 | 답 | 탐색 차이 (p, 달) | 검증 차이 (p, 달) |", "|---|---|---|---|"]
    for r in sorted(fail_v, key=lambda r: r["p_exp"]):
        md.append("| `%s` | %s | %s (%.3f, %d/%d) | %s (%.3f, %d/%d) |" % (r["name"], "±2%" if r["x"] == "x2" else "±3%", pct(r["d_exp"]), r["p_exp"], *r["mon_exp"],
                                                                         pct(r.get("d_val")), r.get("p_val", float("nan")), *r.get("mon_val", (0, 0))))
else:
    md.append("없음.")
(OUT / ("screen%s.md" % SUF)).write_text("\n".join(md) + "\n", encoding="utf-8")
full = ["## 지표별 표 (탐색 구간, 맨 아래 → 맨 위 묶음)", "",
        "'+X 먼저' = 닿은 것 중 +X 먼저 비율. 비용 뒤 = 그 묶음의 비용 뒤 손익 날짜별 평균. p = 날 안 순열 검정(500번).", "",
        "| 지표 | 묶은 법 | 답 | 묶음별 '+X 먼저' | 묶음별 비용 뒤 | 위 − 아래 | p | 같은 방향 달 | 같은 방향 날 | 통과 |", "|---|---|---|---|---|---|---|---|---|---|"]
for r in rows:
    full.append("| `%s` | %s | %s | %s | %s | %s | %.3f | %d/%d | %d/%d | %s |" % (
        r["name"], "값 그대로" if r["kind"] == "cat" else ("5분위" if not r.get("squeezed") else "5분위(묶음 %d)" % r["nb"]), "±2%" if r["x"] == "x2" else "±3%", " · ".join(share(v) for v in r["r_exp"]),
        " · ".join(pct(p[0], 2) for p in r["pnl_exp"]), pct(r["d_exp"]), r["p_exp"], *r["mon_exp"], *r["dw_exp"],
        "검증 통과" if r.get("pass_val") else ("탐색만" if r["pass_exp"] else "")))
(OUT / ("screen_full%s.md" % SUF)).write_text("\n".join(full) + "\n", encoding="utf-8")
print("\n".join(md))
