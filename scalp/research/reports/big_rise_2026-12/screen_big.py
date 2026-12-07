# -*- coding: utf-8 -*-
"""'큰 상승' 연구의 가리기 — plan.md(커밋 45b9ba7)의 기준 그대로(1차 연구 정정본과 같다).

  지표 233개(features.npz 214 + past.npz 19) × 큰 답 2개. 탐색 구간 값의 5분위(값의 종류가 6개 이하면 값 그대로, 빈 묶음은 없앤다).
  잣대 = 닿은 것 중 '목표 먼저' 비율의 맨 위 묶음 − 맨 아래 묶음. 같은 날(UTC) 안에서 사건(방아쇠)끼리 답을 섞는 순열 500번(씨앗 20261205).
  탐색 통과: p < 0.01, 7개 달 중 5개 이상 같은 방향(두 묶음 모두 30행 이상인 달만 센다). 검증 통과: 같은 방향, p < 0.05, 6개 달 중 4개 이상.
  합격선: 검증까지 통과한 지표의 가장 좋은 묶음(탐색에서 정한 쪽)에서 검증 구간의 비용 뒤 평균(사건·방아쇠마다 한 번)이 날짜별 평균과 한 건마다 평균 둘 다 0 보다 크다.
  함께 적는다(통과 기준 아님): 날을 한 단위로 본 p, 가짜 지표의 통과율, 조건 없는 기준선.
사용: screen_big.py OUT 이름 [급락사건 labels.npz]   (OUT/labels_big.npz·features.npz·past.npz → OUT/screen_big.md, screen_big_full.md, screen_big.npy)
      세 번째 인자를 주면 기준선을 '급락 사건 뒤 60분 안 / 밖' 으로도 나눈다(방아쇠용)."""
import datetime as dt
import math
import sys
from pathlib import Path

import numpy as np

OUT, TITLE = Path(sys.argv[1]), sys.argv[2]
CRASH = sys.argv[3] if len(sys.argv) > 3 else None
UTC = dt.timezone.utc
mi = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() // 60)
lab = np.load(OUT / "labels_big.npz")
fz, pz = np.load(OUT / "features.npz"), np.load(OUT / "past.npz")
names = [str(x) for x in fz["names"]] + [str(x) for x in pz["names"]]
groups = [str(x) for x in fz["groups"]] + ["⑧ 과거 창"] * len(pz["names"])
T0, EV, NJ = int(lab["t0"]), lab["ev"], int(lab["nj"])
NE = len(EV)
FM = np.concatenate([fz["F"], pz["F"]], 1)
assert FM.shape[0] == NE * NJ
D = lab["d"].astype(np.int64).reshape(NE, NJ)
COST, UNF = lab["cost"].reshape(NE, NJ), lab["unfilled"].reshape(NE, NJ)
ev_t0 = EV[:, 1].astype(np.int64)
ev_day = (T0 + ev_t0) // 1440
ev_month = np.array([dt.datetime.fromtimestamp((T0 + t) * 60, tz=UTC).strftime("%Y-%m") for t in ev_t0])
EXP = (T0 + ev_t0) < mi("2026-06-01")
VAL = ~EXP
NPERM, SEED = 500, 20261205
ANS = (("b1", "큰 답 1 (−2% / +6%, 240분)"), ("b2", "큰 답 2 (−3% / +10%, 1,440분)"))
Y = {a: lab["y_" + a].reshape(NE, NJ).astype(np.int64) for a, _n in ANS}
G = {a: lab["g_" + a].reshape(NE, NJ) for a, _n in ANS}


def perms(mask, seed):
    rng = np.random.default_rng(seed)
    out, groups_ = [], [np.flatnonzero(mask & (ev_day == d)) for d in np.unique(ev_day[mask])]
    for _ in range(NPERM):
        p = np.arange(NE)
        for g in groups_:
            if len(g) > 1:
                p[g] = g[rng.permutation(len(g))]
        out.append(p)
    return out


PERM = {"exp": perms(EXP, SEED), "val": perms(VAL, SEED + 1)}


def bins(x):
    """탐색 구간 값으로 묶음을 정한다 → (묶음[NE, NJ], 묶음 수, 묶은 법) 또는 None."""
    v = x[EXP]
    v = v[np.isfinite(v)]
    u = np.unique(v)
    if len(u) < 2:
        return None
    B = np.full(x.shape, -1, dtype=np.int64)
    fin = np.isfinite(x)
    if len(u) <= 6:
        kind = "값 그대로"
        B[fin] = np.searchsorted(u, x[fin])
        B[fin & ~np.isin(x, u)] = -1
    else:
        kind = "5분위"
        B[fin] = np.searchsorted(np.unique(np.quantile(v, [0.2, 0.4, 0.6, 0.8])), x[fin], side="right")
    used = np.unique(B[EXP][B[EXP] >= 0])
    okb = B >= 0
    pos = np.searchsorted(used, B[okb])
    hit = (pos < len(used)) & (used[np.minimum(pos, len(used) - 1)] == B[okb])
    Bn = np.full(x.shape, -1, dtype=np.int64)
    Bn[okb] = np.where(hit, pos, -1)
    return (Bn, len(used), kind) if len(used) >= 2 else None


def stat(B, Yg, mask_ev, nb):
    m = mask_ev[:, None] & (B >= 0) & ((Yg == 1) | (Yg == -1))
    n = np.bincount(B[m], minlength=nb)
    s = np.bincount(B[m], weights=(Yg[m] == 1).astype(float), minlength=nb)
    with np.errstate(all="ignore"):
        r = s / n
    return r[nb - 1] - r[0], r, n


def months(B, Yg, mask_ev, nb, sign):
    hit = tot = 0
    for mo in np.unique(ev_month[mask_ev]):
        d, _r, n = stat(B, Yg, mask_ev & (ev_month == mo), nb)
        if np.isfinite(d) and n[0] >= 30 and n[nb - 1] >= 30:
            tot += 1
            hit += int(np.sign(d) == sign)
    return hit, tot


def daytest(B, Yg, mask_ev, nb):
    """날을 한 단위로: 날마다 (맨 위 − 맨 아래) 차이(두 묶음 모두 5행 이상인 날)의 평균이 0 인가 → p (정규 근사)."""
    m = mask_ev[:, None] & (B >= 0) & ((Yg == 1) | (Yg == -1))
    days = np.repeat(ev_day[:, None], NJ, 1)[m]
    b, up = B[m], (Yg[m] == 1).astype(float)
    v = []
    for dd in np.unique(days):
        k = days == dd
        lo, hi = b[k] == 0, b[k] == nb - 1
        if lo.sum() >= 5 and hi.sum() >= 5:
            v.append(up[k][hi].mean() - up[k][lo].mean())
    v = np.array(v)
    if len(v) < 10 or v.std(ddof=1) == 0:
        return float("nan")
    return float(math.erfc(abs(v.mean() / (v.std(ddof=1) / math.sqrt(len(v)))) / math.sqrt(2)))


def once(B, best, a, mask_ev):
    """사건(방아쇠)마다 한 번: 그 묶음에 처음 든 판단 시점의 비용 뒤 손익 → (날짜별 평균, 한 건마다 평균, 건 수, 날 수, 목표 먼저 비율)."""
    net = G[a] - COST
    hit = mask_ev[:, None] & (B == best) & np.isfinite(net) & ~UNF
    ev = np.flatnonzero(hit.any(1))
    if len(ev) == 0:
        return float("nan"), float("nan"), 0, 0, float("nan")
    j = hit[ev].argmax(1)
    g, y = net[ev, j], Y[a][ev, j]
    u, inv = np.unique((T0 + D[ev, j]) // 1440, return_inverse=True)
    res = (y == 1) | (y == -1)
    return float((np.bincount(inv, weights=g) / np.bincount(inv)).mean()), float(g.mean()), len(ev), len(u), float((y[res] == 1).mean()) if res.any() else float("nan")


pct = lambda v, d=2: "-" if v is None or not np.isfinite(v) else ("%+." + str(d) + "f%%") % (100 * v)
sh = lambda v: "-" if not np.isfinite(v) else "%.1f%%" % (100 * v)
ALLB = np.zeros((NE, NJ), dtype=np.int64)                  # 조건 없이 전부: 묶음 하나
md = ["## %s — 가리기" % TITLE, "", "### 기준선 — 조건 없이 전부 샀을 때 (사건·방아쇠마다 한 번 = 첫 판단 시점)", "",
      "본전이 되는 '목표 먼저' 비율은 큰 답 1 이 25%(= 2 ÷ 8), 큰 답 2 가 23.1%(= 3 ÷ 13)에 비용을 더한 값이다.", "",
      "| 답 | 구간 | 무리 | 건 / 날 | 닿은 것 중 목표 먼저 | 비용 뒤: 날짜별 평균 | 한 건마다 평균 |", "|---|---|---|---|---|---|---|"]
sets = [("전부", np.ones(NE, dtype=bool))]
if CRASH:
    cr = {}
    for k_, t_ in np.load(CRASH)["ev"][:, :2].astype(np.int64):
        cr.setdefault(int(k_), []).append(int(t_))
    near = np.array([any(0 <= t - s <= 60 for s in cr.get(int(k), [])) for k, t in zip(EV[:, 0], ev_t0)])
    sets += [("급락 사건 뒤 60분 안", near), ("그 밖", ~near)]
for a, an in ANS:
    for pn, pm in (("탐색", EXP), ("검증", VAL)):
        for sn, sm in sets:
            o = once(ALLB, 0, a, pm & sm)
            md.append("| %s | %s | %s | %d / %d | %s | %s | %s |" % (an, pn, sn, o[2], o[3], sh(o[4]), pct(o[0]), pct(o[1])))
rows, skipped, n_tests = [], [], 0
for fi, name in enumerate(names):
    x = FM[:, fi].reshape(NE, NJ).astype(np.float64)
    bn = bins(x)
    if bn is None:
        skipped.append(name)
        continue
    B, nb, kind = bn
    for a, _an in ANS:
        d0, r0, n0 = stat(B, Y[a], EXP, nb)
        if not np.isfinite(d0):
            skipped.append("%s(%s)" % (name, a))
            continue
        n_tests += 1
        null = np.array([stat(B, Y[a][p], EXP, nb)[0] for p in PERM["exp"]])
        p_exp = (1 + np.sum(np.abs(null) >= abs(d0))) / (1 + NPERM)
        sign = np.sign(d0)
        mh, mt = months(B, Y[a], EXP, nb, sign)
        best = nb - 1 if d0 > 0 else 0
        rec = {"name": name, "group": groups[fi], "a": a, "nb": nb, "kind": kind, "d_exp": d0, "r_exp": r0, "p_exp": p_exp, "mon_exp": (mh, mt),
               "pass_exp": bool(p_exp < 0.01 and mh >= 5), "once_exp": once(B, best, a, EXP)}
        if rec["pass_exp"]:
            d1, r1, _n1 = stat(B, Y[a], VAL, nb)
            null1 = np.array([stat(B, Y[a][p], VAL, nb)[0] for p in PERM["val"]])
            p_val = (1 + np.sum(np.abs(null1) >= abs(d1))) / (1 + NPERM)
            vh, vt = months(B, Y[a], VAL, nb, sign)
            rec.update({"d_val": d1, "r_val": r1, "p_val": p_val, "mon_val": (vh, vt), "once_val": once(B, best, a, VAL),
                        "day_p": (daytest(B, Y[a], EXP, nb), daytest(B, Y[a], VAL, nb)),
                        "pass_val": bool(np.sign(d1) == sign and p_val < 0.05 and vh >= 4)})
        rows.append(rec)
    if fi % 25 == 0:
        print("  %d / %d" % (fi + 1, len(names)), flush=True)
np.save(OUT / "screen_big.npy", np.array(rows, dtype=object), allow_pickle=True)
pe = [r for r in rows if r["pass_exp"]]
pv = [r for r in pe if r.get("pass_val")]
win = [r for r in pv if r["once_val"][0] > 0 and r["once_val"][1] > 0]
md += ["", "### 가린 결과", "",
       "- 지표 %d개 × 답 2개 가운데 검정한 것 %d개. 탐색 통과 %d개, 그중 검증 통과 %d개. **합격선을 넘은 것 %d개.**" % (len(names), n_tests, len(pe), len(pv), len(win)),
       "- 우연히 탐색을 통과할 기대 수는 순열 검정이 맞게 보정돼 있다면 많아야 %.1f개다(아래 가짜 지표 점검)." % (0.01 * n_tests),
       "- 검정하지 못한 것: %s." % (", ".join("`%s`" % s_ for s_ in skipped) or "없음"), "",
       "'한 번씩' = 사건·방아쇠마다 가장 좋은 묶음에 처음 든 판단 시점에 한 번 산 비용 뒤 손익. '날 단위 p' 는 참고다.", "",
       "| 지표 | 묶음 | 답 | 방향 | 탐색: 맨 아래 → 맨 위 | p | 달 | 검증: 맨 아래 → 맨 위 | p | 달 | 날 단위 p (탐색 / 검증) | 탐색 한 번씩: 날짜별 / 한 건마다 (건) | 검증 한 번씩: 날짜별 / 한 건마다 (건 / 날) | 합격선 |",
       "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for r in sorted(pv, key=lambda r: -r["once_val"][0] if np.isfinite(r["once_val"][0]) else 9):
    oe, ov = r["once_exp"], r["once_val"]
    md.append("| `%s` | %s | %s | %s | %s → %s | %.3f | %d/%d | %s → %s | %.3f | %d/%d | %.3f / %.3f | %s / %s (%d) | %s / %s (%d / %d) | %s |" % (
        r["name"], r["group"], r["a"], "클수록 +" if r["d_exp"] > 0 else "작을수록 +", sh(r["r_exp"][0]), sh(r["r_exp"][-1]), r["p_exp"], *r["mon_exp"],
        sh(r["r_val"][0]), sh(r["r_val"][-1]), r["p_val"], *r["mon_val"], *r["day_p"], pct(oe[0]), pct(oe[1]), oe[2], pct(ov[0]), pct(ov[1]), ov[2], ov[3],
        "**넘음**" if r in win else ""))
if not pv:
    md.append("| 없음 | | | | | | | | | | | | | |")
md += ["", "탐색만 통과하고 검증에서 떨어진 것: %s." % (", ".join("`%s`(%s)" % (r["name"], r["a"]) for r in pe if not r.get("pass_val")) or "없음"), ""]
# ---- 가짜 지표 점검 (큰 답 1, 탐색)
rng = np.random.default_rng(SEED + 7)
slot = ((T0 + D) // 1440 - T0 // 1440) * 48 + ((T0 + D) % 1440) // 30
md += ["### 가짜 지표 점검 (큰 답 1, 탐색 구간, 100번씩)", "", "| 가짜 지표 | p < 0.01 | 탐색 통과 기준 |", "|---|---|---|"]
for nm, make in (("시장 가짜: (날, 30분 칸)마다 난수", lambda: rng.standard_normal(int(slot.max()) + 1)[slot]),
                 ("사건(방아쇠)마다 난수", lambda: np.repeat(rng.standard_normal(NE)[:, None], NJ, 1))):
    n = p01 = ok = 0
    for _ in range(100):
        bn = bins(make())
        d0 = stat(bn[0], Y["b1"], EXP, bn[1])[0]
        if not np.isfinite(d0):
            continue
        null = np.array([stat(bn[0], Y["b1"][p], EXP, bn[1])[0] for p in PERM["exp"][:200]])
        p = (1 + np.sum(np.abs(null) >= abs(d0))) / 201
        n += 1
        p01 += p < 0.01
        ok += p < 0.01 and months(bn[0], Y["b1"], EXP, bn[1], np.sign(d0))[0] >= 5
    md.append("| %s | %.0f%% | %.0f%% |" % (nm, 100 * p01 / max(n, 1), 100 * ok / max(n, 1)))
(OUT / "screen_big.md").write_text("\n".join(md) + "\n", encoding="utf-8")
full = ["| 지표 | 묶음 | 답 | 묶음별 '목표 먼저' | 위 − 아래 | p | 달 | 탐색 한 번씩(날짜별) | 통과 |", "|---|---|---|---|---|---|---|---|---|"]
for r in rows:
    full.append("| `%s` | %s | %s | %s | %s | %.3f | %d/%d | %s | %s |" % (r["name"], r["kind"] if r["kind"] != "5분위" else "5분위(%d)" % r["nb"], r["a"],
                " · ".join(sh(v) for v in r["r_exp"]), pct(r["d_exp"], 1), r["p_exp"], *r["mon_exp"], pct(r["once_exp"][0]),
                "검증 통과" if r.get("pass_val") else ("탐색만" if r["pass_exp"] else "")))
(OUT / "screen_big_full.md").write_text("\n".join(full) + "\n", encoding="utf-8")
print("\n".join(md))
