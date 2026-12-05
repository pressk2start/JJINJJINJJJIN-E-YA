# -*- coding: utf-8 -*-
"""거꾸로 보는 표의 재료 — 지그재그 저점 (plan.md 의 '거꾸로 보는 표'. 묘사용이고 통과 판정이 아니다).

  종가의 지그재그(되돌림 5%): 저점에서 5% 오르면 그 저점이 확정되고, 그 뒤 고점에서 5% 내리면 그 고점이 확정된다.
  저점은 나중에야 저점인 줄 안다 — 이 표로는 규칙을 만들지 않는다.
  저점을 '그 뒤 고점까지 +10% 이상' 과 '그러지 못함(+5 ~ 10%)' 으로 나눈다. 그 달의 상위 30종목, 1차 연구의 탐색·검증 구간.
  시작 유형 [정함]: 급락 사건 뒤 60분 안 / 직전 4시간 수익 −2% 미만(내리던 중) / ±2% 안(횡보) / +2% 초과(오르던 중).
결과: OUT_ZZ/zz.npz (저점마다: 종목, 저점 분, 고점 분, 오른 폭, +5% 까지 분, 30분 뒤 남은 폭, 유형)
      OUT_ZZ/labels.npz (탐색 구간 저점 × 시각 7개(저점 240·120·60·30·15·5분 전, 저점) — features.py·past.py 가 읽는 꼴)
사용: zigzag.py DATA OUT_ZZ CRASH_LABELS"""
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import event_cols  # noqa: E402

DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
UTC = dt.timezone.utc
mi = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() // 60)
z = np.load(DATA / "grid_up.npz")
C, Hg, Lg, TRg = z["C"], z["H"], z["L"], z["TR"]
coins, T0 = [str(c) for c in z["coins"]], int(z["t0"])
NC, N = C.shape
bk = json.loads((DATA / "baskets.json").read_text(encoding="utf-8"))
A, B, SPLIT = mi("2025-11-21") - T0, mi("2026-11-21") - T0, mi("2026-06-01") - T0
REV, BIG, OFFS = 0.05, 0.10, (-240, -120, -60, -30, -15, -5, 0)
cr = {}
for k_, t_ in np.load(sys.argv[3])["ev"][:, :2].astype(np.int64):
    cr.setdefault(int(k_), []).append(int(t_))
rows = []
for k in range(NC):
    inb = np.zeros(N, dtype=bool)
    for ym, ms in bk.items():
        if coins[k] in ms:
            y, m = int(ym[:4]), int(ym[5:])
            a, b = mi("%04d-%02d-01" % (y, m)) - T0, mi("%04d-%02d-01" % (y + (m == 12), m % 12 + 1)) - T0
            inb[max(a, 0):min(b, N)] = True
    if not inb[A:B].any():
        continue
    c = C[k]
    start = max(int(np.argmax(np.isfinite(c))), A - 1440)
    lo_t, hi_t, mode = start, start, 0                   # mode 0 = 아직 방향 모름, 1 = 저점 확정 뒤 오르는 중, −1 = 고점 확정 뒤 내리는 중
    low_conf = None
    for t in range(start + 1, min(B + 2880, N)):
        p = c[t]
        if not np.isfinite(p):
            continue
        if mode <= 0:
            if p < c[lo_t]:
                lo_t = t
            elif p >= c[lo_t] * (1 + REV):               # 저점 확정
                low_conf, hi_t, mode, up5 = lo_t, t, 1, t
        else:
            if p > c[hi_t]:
                hi_t = t
            elif p <= c[hi_t] * (1 - REV):               # 고점 확정 → 저점 하나 끝
                L = low_conf
                if A <= L < B and inb[L]:
                    r240 = c[L] / c[L - 240] - 1 if L >= 240 and np.isfinite(c[L - 240]) else np.nan
                    kind = 0 if any(0 <= L - s <= 60 for s in cr.get(k, [])) else (1 if r240 < -0.02 else (2 if r240 <= 0.02 else 3))
                    late = c[hi_t] / c[L + 30] - 1 if hi_t > L + 30 else np.nan
                    rows.append((k, L, hi_t, c[hi_t] / c[L] - 1, up5 - L, late, kind))
                lo_t, mode = t, -1
rows.sort(key=lambda r: (r[1], r[0]))
Z = np.array(rows, dtype=float)
np.savez(OUT / "zz.npz", z=Z, coins=np.array(coins), t0=T0)
exp = Z[Z[:, 1] < SPLIT]
ne = len(exp)                                            # 탐색 구간 저점 × 시각 7개. 행마다 그 시각을 '사건 시작' 으로 둔다(1차 연구의 지표 코드는
kk = np.repeat(exp[:, 0].astype(np.int64), len(OFFS))    # 판단 시점이 사건 시작보다 앞일 수 없다). 그 분까지의 값만 들어간다 — 오른 폭 같은 뒤의 값은 zz.npz 에만 둔다.
D = (exp[:, 1].astype(np.int64)[:, None] + np.array(OFFS)[None, :]).ravel()
ev = np.zeros((len(D), 5))
for k in np.unique(kk):
    m = kk == k
    ev[m] = event_cols(C, Hg, Lg, TRg, int(k), D[m])
np.savez(OUT / "labels.npz", ev=ev, evi=np.arange(len(D)), j=np.zeros(len(D), dtype=np.int64), d=D, coins=np.array(coins), t0=T0)
days = (B - A) / 1440
big = Z[:, 3] >= BIG
print("지그재그 저점 %d개 (하루 %.1f개), 그중 +10%% 이상 %d개 (%.0f%%, 하루 %.1f개). 탐색 구간 %d개." % (len(Z), len(Z) / days, big.sum(), 100 * big.mean(), big.sum() / days, ne))
print("| 무리 | 저점 수 | 오른 폭 중앙값 | 저점 → 고점 분(중앙값) | 저점 → +5%% 분(중앙값) | 저점 30분 뒤에 사도 남는 폭(중앙값) | 급락 사건 뒤 60분 안 | 내리던 중 | 횡보 | 오르던 중 |")
print("|---|---|---|---|---|---|---|---|---|---|")
for nm, m in (("+10% 이상", big), ("+5 ~ 10%", ~big), ("전부", np.ones(len(Z), dtype=bool))):
    q = Z[m]
    print("| %s | %d | %+.1f%% | %.0f | %.0f | %+.1f%% | %.0f%% | %.0f%% | %.0f%% | %.0f%% |" % (
        nm, len(q), 100 * np.median(q[:, 3]), np.median(q[:, 2] - q[:, 1]), np.median(q[:, 4]), 100 * np.nanmedian(q[:, 5]),
        *(100 * (q[:, 6] == i).mean() for i in range(4))))
