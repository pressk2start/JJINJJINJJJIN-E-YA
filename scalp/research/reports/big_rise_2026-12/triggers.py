# -*- coding: utf-8 -*-
"""'큰 상승' 연구(고문 판정 2026-12-05 ⑥)의 판단 시점 (나): 방아쇠. 가격만 쓴다 — 답은 여기서 만들지 않는다.

[판정 ⑥ 3 (나)] 최근 60분 최저 종가보다 +2% 올라선 첫 분. 그 최저가 최근 30분 안에 있어야 한다. 종목당 60분에 한 번. 모든 시각에서.
[정함, 2026-12-05, 답을 보기 전]
  분 t 의 종가 c[t] ≥ 1.02 × min(c[t−60 … t−1]) 이고 그 최솟값이 t−30 … t−1 안에 있으며, 바로 앞 분(t−1)은 같은 조건을 채우지 못한 분.
  1차 연구의 사건과 같은 조건을 붙인다: 그 달의 상위 30종목, 직전 15분 중 10분 이상 거래. 기간도 같다(탐색 2025-11-21 ~ 2026-05-31, 검증 2026-06-01 ~ 11-20).
  같은 종목은 앞 방아쇠에서 60분이 지나야 다시 센다. 답을 내려면 뒤로 1,440분 + 진입 대기 5분이 있어야 한다.
결과: OUT/labels.npz 와 같은 꼴의 틀(ev, evi, j = 0, d) → OUT_TRIG/trig.npz, 그리고 틱 파일을 받을 (종목, 날) 목록 OUT_TRIG/trig_events.csv (fetch.py events 가 읽는 꼴).
사용: triggers.py DATA OUT_TRIG"""
import csv
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as swv

sys.path.insert(0, str(Path(__file__).parent))
from common import event_cols  # noqa: E402

DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
UTC = dt.timezone.utc
mi = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() // 60)
z = np.load(DATA / "grid_up.npz")
C, TR, Hh, Ll = z["C"], z["TR"], z["H"], z["L"]
coins, T0 = [str(c) for c in z["coins"]], int(z["t0"])
NC, N = C.shape
bk = json.loads((DATA / "baskets.json").read_text(encoding="utf-8"))
A, B = mi("2025-11-21") - T0, mi("2026-11-21") - T0
UP, LOOK, RECENT, GAP, TRADED = 0.02, 60, 30, 60, 10
EV = []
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
    w60 = swv(c, LOOK)                                   # w60[i] = c[i … i+59]
    with np.errstate(invalid="ignore"):
        m60 = np.full(N, np.nan); m60[LOOK:] = w60[:-1].min(1)                 # min(c[t−60 … t−1])
        m30 = np.full(N, np.nan); m30[RECENT:] = swv(c, RECENT)[:-1].min(1)    # min(c[t−30 … t−1])
        above = c >= (1 + UP) * m60
    cs = np.concatenate(([0], np.cumsum(TR[k].astype(np.int64))))
    trd = np.zeros(N, dtype=np.int64); trd[14:] = cs[15:] - cs[:-15]
    first = above & ~np.concatenate(([False], above[:-1]))
    sig = first & (m30 == m60) & (trd >= TRADED) & inb
    sig[:A] = False; sig[B:] = False
    last = -10 ** 9
    for t in np.flatnonzero(sig).tolist():
        if t - last >= GAP and t + 1440 + 7 < N:
            EV.append((k, t, float(c[t] / m60[t] - 1)))
            last = t
EV.sort(key=lambda e: (e[1], e[0]))
raw = np.array(EV, dtype=float)
ev = np.zeros((len(EV), 5))                              # features.py 가 읽는 꼴: 종목, 분, 그 분의 15분 수익, 거래 분 수, σ
for k in np.unique(raw[:, 0]).astype(int):
    m = raw[:, 0] == k
    ev[m] = event_cols(C, Hh, Ll, TR, k, raw[m, 1])
np.savez(OUT / "trig.npz", ev=ev, rise=raw[:, 2], coins=np.array(coins), t0=T0)
iso = lambda t: dt.datetime.fromtimestamp((T0 + int(t)) * 60, tz=UTC)
with open(OUT / "trig_events.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["id", "market", "t0_utc", "day"])
    for i, (k, t, _r) in enumerate(EV):
        w.writerow([i, coins[k], iso(t).strftime("%Y-%m-%d %H:%M"), iso(t).strftime("%Y-%m-%d")])
t = ev[:, 1].astype(np.int64)
exp = (T0 + t) < mi("2026-06-01")
days = (B - A) / 1440
print("방아쇠 %d개 (하루 %.1f개) · 탐색 %d, 검증 %d · 종목 %d개" % (len(EV), len(EV) / days, int(exp.sum()), int((~exp).sum()), len({k for k, _t, _r in EV})))
lab = np.load(DATA.parent / "out" / "labels.npz") if (DATA.parent / "out" / "labels.npz").exists() else None
if lab is not None:                                      # 급락 사건 뒤 60분 안인 방아쇠의 비율(가격만으로 센다)
    cr = {}
    for k_, t_ in lab["ev"][:, :2].astype(np.int64):
        cr.setdefault(int(k_), []).append(int(t_))
    near = sum(1 for k, t_, _r in EV if any(0 <= t_ - s <= 60 for s in cr.get(k, [])))
    print("급락 사건 뒤 60분 안: %.0f%%" % (100 * near / len(EV)))
pairs = {(coins[k], iso(t_ + o).strftime("%Y%m%d")) for k, t_, _r in EV for o in (-1455, 0)}
have = {p.name[:-4] for p in (DATA / "uptrade").glob("*.zip")}
print("틱 파일이 필요한 (종목, 날) %d쌍, 이미 받은 것 %d쌍" % (len(pairs), sum(1 for m, d in pairs if "%s_%s" % (m, d) in have)))
