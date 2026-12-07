# -*- coding: utf-8 -*-
"""'하락하다 튀는 것만 먹기' 를 1년 급락 사건으로 어림한다 (사용자 질문 2026-12-05). 통과 판정이 아니다. 보기 전에 정한 것:
  사건 = 1차 연구의 급락 4,917건, 사건 시각(j = 0)에 매도호가로 산다(labels_big 의 진입가).
  먹고 빠지기 둘만 본다: (A) 목표 +2% / 손절 −4% / 60분, (B) 목표 +3% / 손절 −5% / 240분. 1분봉, 같은 분에 둘 다면 손절, 미도달은 끝 종가.
  무리 둘: 전부, 하락장(그 종목 4시간 ≤ −5.92% 이고 BTC 24시간 ≤ −1.73% = 9년 조합). 탐색·검증 따로. 비용 = 0.10% + 한 칸.
  함께: 진입 뒤 60분·240분 동안 가장 많이 오른 폭과 가장 많이 내린 폭의 중앙값.
사용: deadcat_quick.py WORK   (WORK/rf/data/grid_up.npz, WORK/rf/out/labels_big.npz·features.npz)"""
import sys, datetime as dt
import numpy as np
S = sys.argv[1]
z = np.load(S + "/rf/data/grid_up.npz"); O, H, L, C = z["O"], z["H"], z["L"], z["C"]
lb = np.load(S + "/rf/out/labels_big.npz"); T0 = int(lb["t0"]); EV = lb["ev"]; NE = len(EV)
g = lambda k: lb[k].reshape(NE, 61)[:, 0]
E, P, cost, unf = g("e").astype(int), g("P"), g("cost"), g("unfilled")
K = EV[:, 0].astype(int)
fz = np.load(S + "/rf/out/features.npz"); names = [str(x) for x in fz["names"]]
combo = fz["F"][:, names.index("combo9")].reshape(NE, 61)[:, 0] == 1
exp = (T0 + EV[:, 1].astype(np.int64)) < int(dt.datetime(2026, 6, 1, tzinfo=dt.timezone.utc).timestamp() // 60)
ok = ~unf & np.isfinite(P)
day = (T0 + EV[:, 1].astype(np.int64)) // 1440
def run(xu, xd, hor):
    y = np.zeros(NE); gg = np.full(NE, np.nan)
    for r in np.flatnonzero(ok):
        k, e, p = K[r], E[r], P[r]
        hh, ll = H[k, e:e + hor], L[k, e:e + hor]
        up, dn = hh > p * (1 + xu), ll <= p * (1 - xd)
        iu = up.argmax() if up.any() else 10 ** 9; idn = dn.argmax() if dn.any() else 10 ** 9
        if idn <= iu and idn < 10 ** 9: y[r] = -1; gg[r] = (min(O[k, e + idn], p * (1 - xd)) if idn > 0 else p * (1 - xd)) / p - 1
        elif iu < 10 ** 9: y[r] = 1; gg[r] = xu
        else: gg[r] = C[k, e + hor - 1] / p - 1
    return y, gg
def dm(v, m):
    u, inv = np.unique(day[m], return_inverse=True)
    return (np.bincount(inv, weights=v[m]) / np.bincount(inv)).mean()
print("| 먹고 빠지기 | 무리 | 구간 | 사건 / 날 | 목표 먼저 | 손절 먼저 | 본전 승률(비용 포함) | 비용 전: 건당 | 비용 뒤: 건당 / 날짜별 |"); print("|---|---|---|---|---|---|---|---|---|")
for nm, xu, xd, hor in (("A 목표 +2% / 손절 −4% / 60분", .02, .04, 60), ("B 목표 +3% / 손절 −5% / 240분", .03, .05, 240)):
    y, gg = run(xu, xd, hor)
    for gn, gm in (("전부", np.ones(NE, bool)), ("하락장(9년 조합)", combo)):
        for pn, pm in (("탐색", exp), ("검증", ~exp)):
            m = ok & gm & pm & np.isfinite(gg)
            print("| %s | %s | %s | %d / %d | %.1f%% | %.1f%% | %.1f%% | %+.2f%% | %+.2f%% / %+.2f%% |" % (nm, gn, pn, m.sum(), len(np.unique(day[m])), 100 * (y[m] == 1).mean(), 100 * (y[m] == -1).mean(),
                  100 * (xd + cost[m].mean()) / (xu + xd), 100 * gg[m].mean(), 100 * (gg - cost)[m].mean(), 100 * dm(gg - cost, m)))
print()
print("| 무리 | 사건 | 60분 안 가장 많이 오른 폭 / 내린 폭 (중앙값) | 240분 안 | 60분 안에 +2% 를 한 번이라도 넘은 비율 | −2% 아래로 간 비율 |"); print("|---|---|---|---|---|---|")
for gn, gm in (("전부", np.ones(NE, bool)), ("하락장(9년 조합)", combo)):
    m = np.flatnonzero(ok & gm)
    mfe = {h: np.array([H[K[r], E[r]:E[r] + h].max() / P[r] - 1 for r in m]) for h in (60, 240)}
    mae = {h: np.array([L[K[r], E[r]:E[r] + h].min() / P[r] - 1 for r in m]) for h in (60, 240)}
    print("| %s | %d | %+.2f%% / %+.2f%% | %+.2f%% / %+.2f%% | %.0f%% | %.0f%% |" % (gn, len(m), 100 * np.median(mfe[60]), 100 * np.median(mae[60]), 100 * np.median(mfe[240]), 100 * np.median(mae[240]),
          100 * (mfe[60] > .02).mean(), 100 * (mae[60] < -.02).mean()))
