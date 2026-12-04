# -*- coding: utf-8 -*-
"""events.py 의 사건과 답을 다른 방식으로 다시 낸다 — 격자 배열·numpy 를 쓰지 않고, 원본 1분봉 zip 을 표준 라이브러리로 한 분씩 읽는다.
사용: check.py DATA OUT 종목들(쉼표, 예: KRW-BTC,KRW-DOGE)"""
import csv
import datetime as dt
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np                                            # labels.npz 를 읽는 데만 쓴다

DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2])
UTC = dt.timezone.utc
mi = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() // 60)
A, B = mi("2025-11-21"), mi("2026-11-21")
bk = json.loads((DATA / "baskets.json").read_text(encoding="utf-8"))
z = np.load(OUT / "labels.npz")
coins, T0 = [str(c) for c in z["coins"]], int(z["t0"])
ev = z["ev"]
XS = {"x2": 0.02, "x3": 0.03}
TICKS = ((2000000, 1000.0), (1000000, 1000.0), (500000, 500.0), (100000, 100.0), (50000, 50.0), (10000, 10.0), (5000, 5.0), (1000, 1.0), (100, 1.0),
         (10, 0.1), (1, 0.01), (0.1, 0.001), (0.01, 0.0001), (0.001, 0.00001), (0.0001, 0.000001), (0.0, 0.0000001))


def in_basket(m, t):
    d = dt.datetime.fromtimestamp(t * 60, tz=UTC)
    return m in bk.get("%04d-%02d" % (d.year, d.month), [])


def bars(m):
    rows = {}
    for f in sorted((DATA / "up1m").glob("%s_*.zip" % m)):
        with zipfile.ZipFile(f) as zz:
            for r in csv.DictReader(io.TextIOWrapper(zz.open(zz.namelist()[0]), encoding="utf-8")):
                t = int(dt.datetime.fromisoformat(r["date_time_utc"]).replace(tzinfo=UTC).timestamp() // 60)
                rows[t] = (float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]))
    return rows


ok_all = True
for m in sys.argv[3].split(","):
    raw = bars(m)
    ts = sorted(raw)
    last_close, grid = None, {}
    for t in range(ts[0], ts[-1] + 1):                        # 격자: 무거래 분은 직전 종가
        if t in raw:
            grid[t] = raw[t] + (True,)
            last_close = raw[t][3]
        elif last_close is not None:
            grid[t] = (last_close, last_close, last_close, last_close, False)
    mine, last = [], -10 ** 9
    for t in range(A, B):
        g, g15 = grid.get(t), grid.get(t - 15)
        if not g or not g15:
            continue
        traded = sum(1 for s in range(t - 14, t + 1) if grid.get(s, (0, 0, 0, 0, False))[4])
        if g[3] / g15[3] - 1 <= -0.03 and traded >= 10 and in_basket(m, t) and t - last >= 60:
            if t + 60 + 5 + 240 + 2 >= mi("2026-12-01"):
                continue
            mine.append(t)
            last = t
    k = coins.index(m)
    theirs = sorted(int(T0 + e[1]) for e in ev if int(e[0]) == k)
    same = mine == theirs
    ok_all &= same
    print("%s 사건: 단순 계산 %d건, events.py %d건 — %s" % (m[4:], len(mine), len(theirs), "일치" if same else "불일치 %s" % sorted(set(mine) ^ set(theirs))[:5]))
    # 답: 사건마다 j = 0, 7, 33, 60 의 ±2%·±3%
    evid = {int(T0 + e[1]): i for i, e in enumerate(ev) if int(e[0]) == k}
    bad, n = 0, 0
    for t0 in mine[:400]:
        for j in (0, 7, 33, 60):
            d = t0 + j
            e = next((s for s in range(d + 1, d + 6) if grid.get(s, (0, 0, 0, 0, False))[4]), None)
            row = np.where((z["evi"] == evid[t0]) & (z["j"] == j))[0][0]
            if e is None:
                bad += int(not z["unfilled"][row]); n += 1
                continue
            P = grid[e][0]
            cost = 0.0010 + next(tk for lo, tk in TICKS if P >= lo) / P
            bad += int(abs(z["cost"][row] - cost) > 1e-12 or abs(z["P"][row] - P) > 1e-9 * P)
            for x, X in XS.items():
                y = 0
                for s in range(e, e + 240):
                    o, h, l, c, _tr = grid[s]
                    up, dn = h >= P * (1 + X), l <= P * (1 - X)
                    if up and dn:
                        y = 2; break
                    if up:
                        y = 1; break
                    if dn:
                        y = -1; break
                bad += int(z["y_" + x][row] != y)
                n += 1
    ok_all &= bad == 0
    print("   답(±2%%·±3%%, j = 0·7·33·60, 진입가·비용 포함) %d개 비교, 다른 것 %d개" % (n, bad))
print("전체:", "일치" if ok_all else "불일치")
