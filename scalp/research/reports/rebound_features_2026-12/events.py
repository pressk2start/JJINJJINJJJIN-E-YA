# -*- coding: utf-8 -*-
"""급락 사건, 판단 시점, 답(+X 먼저 / −X 먼저)과 조건 없는 기준선 — 고문 판정 2026-12-04 ① 1·2·3·8번.
[판정] = 판정에 적힌 것.  [정함] = 판정이 비워 둔 세부를 쓰기 세션이 결과를 보기 전에(2026-12-04) 정한 것.

사건 [판정 1]
  업비트 1분 격자(무거래 분은 거래대금 0, 가격은 직전 종가)에서 15분 수익 C[t]/C[t−15] − 1 ≤ −3%.
  직전 15분 중 10분 이상 거래가 있을 때만 — t−14 … t 의 15개 분 [정함: 수익을 재는 15분과 같은 창].
  같은 종목 60분 안 재발은 같은 사건 — 사건 시작 t0 부터 60분 안(t < t0+60)의 신호는 그 사건, 그 뒤 첫 신호가 다음 사건 [정함: 시작 기준].
  대상: 그 달(t0 의 UTC 달) 바스켓 종목 — 매달 1일 직전 30일 일봉 거래대금 상위 30, 법정화폐·금 연동 제외 [판정]. BTC·ETH 도 대상이다.
판단 시점 [판정 2]: t0 와 그 뒤 60분의 매 분 (j = 0 … 60, 사건마다 61개).
답 [판정 3]
  진입 = 판단 시점 다음 분 시가 [판정]. 그 분에 거래가 없으면 5분 안의 첫 거래 분 시가, 5분 안에 없으면 미체결 [정함].
  진입한 분부터 240분(진입 분 포함) 안에 +X 와 −X 중 먼저 닿는 쪽. 같은 분에 둘 다 닿으면 미상, 240분 안 미도달은 따로 센다 [판정].
  X = 2%·3% (주), 1% (참고), 종목별 평소 변동폭 σ 의 2배·3배 [판정].
  σ = 사건 시작 전 24시간의 시계 맞춤 15분봉 96개((고 − 저) ÷ 저)의 중앙값. 급락 자신의 15분이 섞이지 않게 t0−15 이전에 끝난 봉만 쓴다.
      48개 미만이면 없음. 한 사건의 61개 판단 시점이 같은 σ 를 쓴다 [정함].
      [정정 2026-12-05] 코드는 이 설명과 다르다: 't0−15 이전에 시작한' 마지막 봉까지 쓴다(그 봉은 t0−1 이전에 끝난다 — 미래 값은 아니다).
      그래서 사건의 38% 에서 급락 15분의 앞부분이 σ 에 섞이고, 그때 σ 가 평균 0.6% 크다(재검에서 600건 대조). ±2σ·±3σ 기준선과 `sigma` 지표에만 닿고
      주 답(±2%, ±3%)과는 무관해 코드는 그대로 두었다(계산한 것과 적은 것을 맞추려고 설명만 고친다).
손익 (기준선의 '비용 뒤 평균') [정함]
  +X 먼저: +X 가격에 판다(그 분이 +X 위에서 열렸으면 그 시가). −X 먼저: −X 가격(그 분이 −X 아래에서 열렸으면 그 시가 — 갭 손실).
  미도달: 240번째 분 종가. 미상: 손실 쪽으로 친다(보수적) — 비율은 따로 적는다.
  비용 [판정 8]: 왕복 = 수수료 10bp + 호가 한 칸 ÷ 진입가(하한). 스트레스 = 그 3배 [정함: 비용 전체의 3배]. 본전 비용 = 비용 전 평균.
통계: 같은 판단 분의 행을 먼저 평균 → 날(판단 시점의 UTC 날) 평균 → 날들의 평균.
구간 [판정 5]: 탐색 2025-11-21 ~ 2026-05-31, 검증 2026-06-01 ~ 2026-11-20. 확인 구간(2024-11-21 ~ 2025-11-20)은 여기서 계산하지 않는다.
사용: events.py DATA OUT"""
import csv
import datetime as dt
import json
import math
import sys
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as swv

DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
UTC = dt.timezone.utc
mi = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() // 60)
EXPLORE, VALIDATE = (mi("2025-11-21"), mi("2026-06-01")), (mi("2026-06-01"), mi("2026-11-21"))
DROP, LOOK, MIN_TRADED, CLUSTER, J_MAX, WAIT, HORIZON = -0.03, 15, 10, 60, 60, 5, 240
XS = (("x1", 0.01), ("x2", 0.02), ("x3", 0.03), ("s2", 2.0), ("s3", 3.0))      # s = σ 의 배수
FEE = 0.0010
TICK_TABLE = ((2000000, 1000.0), (1000000, 1000.0), (500000, 500.0), (100000, 100.0), (50000, 50.0), (10000, 10.0), (5000, 5.0), (1000, 1.0), (100, 1.0),
              (10, 0.1), (1, 0.01), (0.1, 0.001), (0.01, 0.0001), (0.001, 0.00001), (0.0001, 0.000001), (0.0, 0.0000001))   # flow_lag_2026-11 에서 확인한 표


def tick_of(p):
    p = np.asarray(p, dtype=float)
    out = np.full(p.shape, np.nan)
    for lo, t in reversed(TICK_TABLE):
        out = np.where(p >= lo, t, out)
    return out


z = np.load(DATA / "grid_up.npz")
O, H, L, C, V, TR = z["O"], z["H"], z["L"], z["C"], z["V"], z["TR"]
coins, T0 = [str(c) for c in z["coins"]], int(z["t0"])
NC, N = C.shape
when = lambda i: dt.datetime.fromtimestamp((T0 + int(i)) * 60, tz=UTC).strftime("%Y-%m-%d %H:%M")
bk = json.loads((DATA / "baskets.json").read_text(encoding="utf-8"))
INB = np.zeros((NC, N), dtype=bool)
for ym, ms in bk.items():
    y, m = int(ym[:4]), int(ym[5:])
    a = mi("%04d-%02d-01" % (y, m)) - T0
    b = mi("%04d-%02d-01" % (y + (m == 12), m % 12 + 1)) - T0
    a, b = max(a, 0), min(b, N)
    for c in ms:
        if c in coins and a < b:
            INB[coins.index(c), a:b] = True
lo_t, hi_t = EXPLORE[0] - T0, VALIDATE[1] - T0


def sigma_series(k):
    """분 t → t 이전에 끝난 시계 맞춤 15분봉 96개 범위의 중앙값 (t 에서 쓸 수 있는 값). 봉 끝 = 15의 배수 분."""
    nb = N // 15
    h = H[k, :nb * 15].reshape(nb, 15).max(1)
    l = L[k, :nb * 15].reshape(nb, 15).min(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        rng = (h - l) / l
    med = np.full(nb, np.nan)
    w = swv(rng, 96)
    cnt = np.isfinite(w).sum(1)
    with np.errstate(all="ignore"):
        m = np.nanmedian(np.where(np.isfinite(w), w, np.nan), axis=1)
    med[95:] = np.where(cnt >= 48, m, np.nan)            # med[b] = 봉 b-95 … b 의 중앙값 (봉 b 는 분 15b … 15b+14)
    out = np.full(N, np.nan)
    b_done = (np.arange(N) - 15) // 15                   # 분 t 에서 t−15 이전에 '시작한' 마지막 봉(15b ≤ t−15, 끝 분 15b+14 ≤ t−1). 머리말의 [정정] 참고
    ok = b_done >= 0
    out[ok] = med[b_done[ok]]
    return out


EV = []          # (k, t0, r15, traded, sigma)
for k in range(NC):
    c = C[k]
    with np.errstate(invalid="ignore", divide="ignore"):
        r15 = np.full(N, np.nan)
        r15[LOOK:] = c[LOOK:] / c[:-LOOK] - 1
    trd = np.zeros(N, dtype=np.int64)
    cs = np.concatenate(([0], np.cumsum(TR[k].astype(np.int64))))
    trd[LOOK - 1:] = cs[LOOK:] - cs[:-LOOK]               # t−14 … t
    sig = (r15 <= DROP) & (trd >= MIN_TRADED) & INB[k]
    sig[:lo_t] = False
    sig[hi_t:] = False
    last = -10 ** 9
    sg = None
    for t in np.where(sig)[0].tolist():
        if t - last >= CLUSTER:
            if t + J_MAX + WAIT + HORIZON + 2 >= N:
                continue
            if sg is None:
                sg = sigma_series(k)
            EV.append((k, t, float(r15[t]), int(trd[t]), float(sg[t])))
            last = t
EV.sort(key=lambda e: (e[1], e[0]))
print("사건 %d개" % len(EV), flush=True)

# ---- 판단 시점과 답
J = np.arange(J_MAX + 1)
rows = {name: [] for name in ("evi", "j", "d", "e", "P", "cost", "unfilled", "late")}
lab = {x: [] for x, _ in XS}
pnl = {x: [] for x, _ in XS}
tmin = {x: [] for x, _ in XS}
for i, (k, t0, r, trd, sg) in enumerate(EV):
    d = t0 + J
    nxt = d[:, None] + 1 + np.arange(WAIT)[None, :]
    trn = TR[k][nxt]
    has = trn.any(1)
    e = np.where(has, nxt[np.arange(len(d)), trn.argmax(1)], d + 1)
    P = O[k, e]
    win = e[:, None] + np.arange(HORIZON)[None, :]
    Hw, Lw, Ow, Cw = H[k][win], L[k][win], O[k][win], C[k][win]
    cost = FEE + tick_of(P) / P
    rows["evi"].append(np.full(len(d), i)); rows["j"].append(J); rows["d"].append(d); rows["e"].append(e); rows["P"].append(P)
    rows["cost"].append(cost); rows["unfilled"].append(~has); rows["late"].append(e - d - 1)
    for x, v in XS:
        X = v if x.startswith("x") else v * sg
        if not np.isfinite(X) or X <= 0:
            lab[x].append(np.full(len(d), -9)); pnl[x].append(np.full(len(d), np.nan)); tmin[x].append(np.full(len(d), -1))
            continue
        up, dn = P * (1 + X), P * (1 - X)
        uh, dh = Hw >= up[:, None], Lw <= dn[:, None]
        iu = np.where(uh.any(1), uh.argmax(1), 10 ** 6)
        id_ = np.where(dh.any(1), dh.argmax(1), 10 ** 6)
        y = np.where((iu == 10 ** 6) & (id_ == 10 ** 6), 0, np.where(iu == id_, 2, np.where(iu < id_, 1, -1)))
        r = np.arange(len(d))
        ou = Ow[r, np.minimum(iu, HORIZON - 1)]
        od = Ow[r, np.minimum(id_, HORIZON - 1)]
        fill_u = np.where(iu > 0, np.maximum(ou, up), up)
        fill_d = np.where(id_ > 0, np.minimum(od, dn), dn)
        exitp = np.where(y == 1, fill_u, np.where((y == -1) | (y == 2), fill_d, Cw[:, -1]))
        g = exitp / P - 1
        lab[x].append(np.where(has, y, -9)); pnl[x].append(np.where(has, g, np.nan)); tmin[x].append(np.where(y == 1, iu, np.where(y == 0, -1, id_)))
R = {k_: np.concatenate(v) for k_, v in rows.items()}
for x, _ in XS:
    R["y_" + x], R["g_" + x], R["t_" + x] = np.concatenate(lab[x]), np.concatenate(pnl[x]), np.concatenate(tmin[x])
ev_arr = np.array([(k, t0, r, trd, sg) for k, t0, r, trd, sg in EV], dtype=float).reshape(-1, 5)
np.savez(OUT / "labels.npz", ev=ev_arr, coins=np.array(coins), t0=T0, **R)
with open(OUT / "events.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["id", "market", "t0_utc", "day", "period", "r15", "traded15", "sigma"])
    for i, (k, t0, r, trd, sg) in enumerate(EV):
        w.writerow([i, coins[k], when(t0), when(t0)[:10], "explore" if T0 + t0 < EXPLORE[1] else "validate", "%.6f" % r, trd, "" if not np.isfinite(sg) else "%.6f" % sg])


# ---- 기준선 표
def day_mean(vals, minute):
    ok = np.isfinite(vals)
    vals, minute = vals[ok], minute[ok]
    if len(vals) == 0:
        return np.array([])
    u, inv = np.unique(minute, return_inverse=True)
    m = np.bincount(inv, weights=vals) / np.bincount(inv)
    days = (T0 + u) // 1440
    du, dinv = np.unique(days, return_inverse=True)
    return np.bincount(dinv, weights=m) / np.bincount(dinv)


def pct(v, d=2):
    return "-" if v is None or not np.isfinite(v) else ("%+." + str(d) + "f%%") % (100 * v)


def ci(dv):
    if len(dv) < 2:
        return "-"
    h = 1.96 * dv.std(ddof=1) / math.sqrt(len(dv))
    return "%s [%s, %s]" % (pct(dv.mean()), pct(dv.mean() - h), pct(dv.mean() + h))


ev_t = ev_arr[:, 1].astype(np.int64)
per = np.where(T0 + ev_t < EXPLORE[1], 0, 1)
rows_per = per[R["evi"].astype(np.int64)]
JB = (("j = 0 (사건 시각)", R["j"] == 0), ("j = 1~15", (R["j"] >= 1) & (R["j"] <= 15)), ("j = 16~60", R["j"] >= 16), ("j = 0~60 전부", R["j"] >= 0))
XNAME = {"x1": "±1% (참고)", "x2": "±2% (주)", "x3": "±3% (주)", "s2": "±2σ", "s3": "±3σ"}
out = ["## 사건과 기준선 (조건 없이 샀을 때)", ""]
for p, name in ((0, "탐색 2025-11-21 ~ 2026-05-31"), (1, "검증 2026-06-01 ~ 2026-11-20")):
    sel = per == p
    days = (T0 + ev_t[sel]) // 1440
    span = ((EXPLORE if p == 0 else VALIDATE)[1] - (EXPLORE if p == 0 else VALIDATE)[0]) // 1440
    out.append("- %s: 사건 %d건, 급락이 있었던 날 %d / %d일, 종목 %d개, 하루 %.1f건." % (
        name, int(sel.sum()), len(np.unique(days)), span, len(np.unique(ev_arr[sel, 0])), sel.sum() / span))
uf = R["unfilled"]
out += ["- 판단 시점 %d개 중 미체결(5분 안에 거래 없음) %d개 (%.2f%%), 다음 분에 거래가 없어 2~5분 뒤에 진입한 것 %d개." % (
    len(uf), int(uf.sum()), 100 * uf.mean(), int(((R["late"] > 0) & ~uf).sum())), ""]
sig_ok = np.isfinite(ev_arr[:, 4])
out += ["σ(평소 15분 고저 폭의 중앙값): 중앙값 %s, 10~90%% %s ~ %s (사건 %d건 중 계산된 것 %d건)." % (
    pct(np.median(ev_arr[sig_ok, 4])), pct(np.percentile(ev_arr[sig_ok, 4], 10)), pct(np.percentile(ev_arr[sig_ok, 4], 90)), len(ev_arr), int(sig_ok.sum())), ""]
for p, name in ((0, "탐색"), (1, "검증")):
    out += ["### 기준선 — %s 구간" % name, "",
            "| 답 | 판단 시점 | 행 | +X 먼저 | −X 먼저 | 같은 분(미상) | 240분 미도달 | 닿은 것 중 +X 먼저 | 비용 전 (= 본전 비용) | 비용 뒤 날짜별 [95%] | 스트레스(비용 3배) | 평균 비용 |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for x, _ in XS:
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
            out.append("| %s | %s | %d | %.1f%% | %.1f%% | %.1f%% | %.1f%% | %.1f%% | %s | %s | %s | %s |" % (
                XNAME[x], jn, int(m.sum()), 100 * (yy == 1).mean(), 100 * (yy == -1).mean(), 100 * (yy == 2).mean(), 100 * (yy == 0).mean(),
                100 * (yy == 1).sum() / max(1, res), pct(gross.mean(), 3), ci(net), pct(stress.mean()), pct(np.nanmean(R["cost"][m]), 3).lstrip("+")))
    out.append("")
out += ["넘어야 할 선: ±X 가 대칭이면 '닿은 것 중 +X 먼저' 가 50% + 왕복 비용 ÷ (2X) 를 넘어야 남는다(미도달·갭은 무시한 어림). "
        "예: X = 2%, 비용 0.15% → 53.8%. X = 3%, 비용 0.5% → 58.3%.", ""]
(OUT / "baseline.md").write_text("\n".join(out), encoding="utf-8")
print("\n".join(out))
