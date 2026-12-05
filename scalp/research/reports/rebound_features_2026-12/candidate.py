# -*- coding: utf-8 -*-
"""후보를 실제 매매처럼 다시 본다 — 사건마다 한 번만 산다. 확인 구간은 쓰지 않는다.

미리 정한 것 [정함, 2026-12-04, combine.py 결과를 본 뒤·이 계산 전]
  후보 A = 9년 조합(combo9 = 1) — 판정 ⑥ 의 기준 후보.
  후보 B = 9년 조합 + 1분 RSI(6) 가 탐색 구간 아래 3분위 — combine.py 의 ±3% 결합 1위(탐색 기준으로 고른 것).
  매매 규칙: 사건마다 판단 시점 j = 0 … 60 중 조건을 처음 채운 분에 한 번 산다(다음 분 시가). 240분 안에 ±3% 먼저 닿는 쪽에서 판다. 못 닿으면 240분 종가.
  보는 것: 매매 수·날 수, '+3% 먼저'(닿은 것 중), 비용 전·뒤 날짜별 평균, 비용 3배, 가장 좋은 5일을 뺀 값, 달마다 부호, 진입을 1분 늦춘 값
           (다음 분 종가에 사서 그 뒤 240분 — 직전 1분이 내려가던 순간을 잡는 이점이 호가 튐인지 보려고), 매매가 가장 많은 종목을 뺀 값.
  체결 답(labels_trade.npz)으로 돌릴 때도 '1분 늦춘 진입' 칸은 1분봉으로 낸다(어림).
  [정정 2026-12-05 에 더한 참고 칸] '매매마다 같은 무게' = 날짜별 평균이 아니라 매매 한 건씩 같은 무게로 낸 비용 뒤 평균, 그리고 매매가 가장 많은 5일의 비중.
    날짜별 평균은 매매가 몰린 날과 한 건뿐인 날을 같은 무게로 친다. 두 값의 부호가 다르면 그 결과는 무게를 주는 법에 달린 것이다.
사용: candidate.py DATA OUT [답 파일 — screen.py 와 같다]"""
import datetime as dt
import math
import sys
from pathlib import Path

import numpy as np

DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2])
UTC = dt.timezone.utc
mi = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() // 60)
z = np.load(DATA / "grid_up.npz")
O, H, L, C, TR = z["O"], z["H"], z["L"], z["C"], z["TR"]
coins = [str(c) for c in z["coins"]]
LABF = sys.argv[3] if len(sys.argv) > 3 else "labels.npz"
SUF = "_trade" if "trade" in LABF else ""
lab = np.load(OUT / LABF)
fz = np.load(OUT / "features.npz")
FM, names = fz["F"], [str(x) for x in fz["names"]]
T0 = int(lab["t0"])
EV = lab["ev"]
NE, NJ = len(EV), 61
E_ = lab["e"].reshape(NE, NJ)
D_ = lab["d"].reshape(NE, NJ)
UNF = lab["unfilled"].reshape(NE, NJ)
COST = lab["cost"].reshape(NE, NJ)
Y, G = lab["y_x3"].reshape(NE, NJ), lab["g_x3"].reshape(NE, NJ)
ev_t0 = EV[:, 1].astype(np.int64)
EXP = (T0 + ev_t0) < mi("2026-06-01")
X = 0.03
TICKS = ((2000000, 1000.0), (1000000, 1000.0), (500000, 500.0), (100000, 100.0), (50000, 50.0), (10000, 10.0), (5000, 5.0), (1000, 1.0), (100, 1.0),
         (10, 0.1), (1, 0.01), (0.1, 0.001), (0.01, 0.0001), (0.001, 0.00001), (0.0001, 0.000001), (0.0, 0.0000001))
tick = lambda p: next(t for lo, t in TICKS if p >= lo)
f = lambda nm: FM[:, names.index(nm)].reshape(NE, NJ)
combo, rsi6 = f("combo9"), f("rsi6_1m")
exp_rows = np.repeat(EXP[:, None], NJ, 1)
cut_rsi = np.quantile(rsi6[exp_rows & np.isfinite(rsi6)], 1 / 3)
CANDS = {"A 9년 조합": combo == 1, "B 9년 조합 + 1분 RSI(6) 아래 3분위(≤ %.1f)" % cut_rsi: (combo == 1) & (rsi6 <= cut_rsi)}


def bracket(k, e, P):
    """e 분 시가 P 에 사서 240분 안 ±3% 먼저 (갭 반영), 못 닿으면 240번째 분 종가 → (손익, 답)."""
    up, dn = P * (1 + X), P * (1 - X)
    for s in range(e, e + 240):
        hu, hd = H[k, s] >= up, L[k, s] <= dn
        if hu and hd:
            return (min(O[k, s], dn) if s > e else dn) / P - 1, 2
        if hu:
            return (max(O[k, s], up) if s > e else up) / P - 1, 1
        if hd:
            return (min(O[k, s], dn) if s > e else dn) / P - 1, -1
    return C[k, e + 239] / P - 1, 0


def day_avg(v, t):
    days = (T0 + t) // 1440
    u, inv = np.unique(days, return_inverse=True)
    dm = np.bincount(inv, weights=v) / np.bincount(inv)
    return dm, u


def pct(v, d=2):
    return "-" if v is None or not np.isfinite(v) else ("%+." + str(d) + "f%%") % (100 * v)


md = ["## 후보를 매매처럼 다시 보기 (사건마다 한 번, ±3%, 240분)", ""]
for name, cond in CANDS.items():
    md += ["### " + name, "",
           "| 구간 | 매매 / 날 / 종목 | '+3% 먼저' | 비용 전 | 비용 뒤 날짜별 [95%] | 비용 3배 | 가장 좋은 5일 빼고 | 최다 종목 빼고 | 1분 늦춘 진입(비용 뒤) | 달마다 부호(+/−) | 매매마다 같은 무게(비용 뒤) | 매매가 많은 5일의 비중 |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for per, pm in (("탐색", EXP), ("검증", ~EXP)):
        recs = []
        for ev in np.where(pm)[0]:
            ok = cond[ev] & ~UNF[ev]
            if not ok.any():
                continue
            j = int(np.argmax(ok))
            k, e = int(EV[ev, 0]), int(E_[ev, j])
            g, y = G[ev, j], Y[ev, j]
            P1 = C[k, e]                                     # 1분 늦춤: 그 분 종가에 사서 다음 분부터 240분
            g1, _y1 = bracket(k, e + 1, P1)
            g1 = (P1 * (1 + g1)) / P1 - 1
            recs.append((ev, k, int(D_[ev, j]), g, y, COST[ev, j], g1, 0.0010 + tick(P1) / P1))
        if not recs:
            md.append("| %s | 0 | | | | | | | | | | |" % per)
            continue
        a = np.array(recs, dtype=float)
        t, g, y, c, g1, c1, kk = a[:, 2].astype(np.int64), a[:, 3], a[:, 4], a[:, 5], a[:, 6], a[:, 7], a[:, 1].astype(int)
        net, days = day_avg(g - c, t)
        gross, _ = day_avg(g, t)
        st, _ = day_avg(g - 3 * c, t)
        late, _ = day_avg(g1 - c1, t)
        res = (y == 1) | (y == -1)
        h = 1.96 * net.std(ddof=1) / math.sqrt(len(net)) if len(net) > 1 else float("nan")
        top = np.bincount(kk).argmax()
        keep = kk != top
        nk, _ = day_avg((g - c)[keep], t[keep]) if keep.any() else (np.array([np.nan]), None)
        months = {}
        for v, tt in zip(g - c, t):
            months.setdefault(dt.datetime.fromtimestamp((T0 + tt) * 60, tz=UTC).strftime("%Y-%m"), []).append(v)
        signs = "".join("+" if np.mean(v) > 0 else "−" for _m, v in sorted(months.items()))
        busy = np.sort(np.unique((T0 + t) // 1440, return_counts=True)[1])[-5:].sum() / len(t)
        md.append("| %s | %d / %d / %d | %.1f%% | %s | %s [%s, %s] | %s | %s | %s (%s 제외) | %s | %s | %s | %.0f%% |" % (
            per, len(a), len(days), len(np.unique(kk)), 100 * (y[res] == 1).mean() if res.any() else float("nan"), pct(gross.mean()), pct(net.mean()),
            pct(net.mean() - h), pct(net.mean() + h), pct(st.mean()), pct(np.sort(net)[:-5].mean() if len(net) > 5 else float("nan")),
            pct(nk.mean()), coins[top][4:], pct(late.mean()), signs, pct((g - c).mean()), 100 * busy))
    md.append("")
(OUT / ("candidate%s.md" % SUF)).write_text("\n".join(md) + "\n", encoding="utf-8")
print("\n".join(md))
