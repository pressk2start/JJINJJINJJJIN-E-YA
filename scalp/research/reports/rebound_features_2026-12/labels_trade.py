# -*- coding: utf-8 -*-
"""답을 체결로 다시 낸다 — 고문 판정 2026-12-04 ② 2번. 1분봉 답(events.py → labels.npz)과 다른 행 수를 센다.

[판정 ② 2] 체결 자료가 있는 기간에는 체결로 한다.
  +X 도달 = 목표가보다 높은 가격의 체결이 난 때(목표가와 같은 가격만 찍히면 미도달). −X 도달 = 손절가 이하 첫 체결. 같은 분 안의 순서도 체결로 가린다.
[정함, 2026-12-04, 결과를 보기 전]
  진입은 그대로(판단 시점 다음 분 시가 = 그 분의 첫 체결, 없으면 5분 안 첫 거래 분). 진입 체결 뒤의 체결부터 본다. 240분 범위도 그대로.
  찾는 법: 1분봉의 고가·저가는 그 분 체결의 최고·최저이므로, '고가 > 목표가' 인 첫 분과 '저가 ≤ 손절가' 인 첫 분을 1분봉으로 찾고,
        두 분이 같을 때만 그 분의 체결을 차례로 읽어 먼저 온 쪽을 정한다. (1분봉이 체결에서 만들어진 것이라 결과는 체결을 처음부터 다 읽는 것과 같다.)
  손익: +X 는 목표가에 판다(지정가 매도 — 목표가보다 높은 체결이 났다면 목표가 주문은 이미 체결됐다). −X 는 손절가 이하 첫 체결 가격에 판다(시장가 — 갭 손실 포함).
        미도달은 240번째 분 종가. 비용은 1분봉 답과 같다.
  체결 파일이 없는 (종목, 날)의 행은 1분봉 답을 그대로 쓰고 그 수를 적는다. 같은 분 순서를 체결로 가리지 못하면 미상으로 둔다.
사용: labels_trade.py DATA OUT"""
import datetime as dt
import io
import math
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2])
UTC = dt.timezone.utc
z = np.load(DATA / "grid_up.npz")
O, H, L, C = z["O"], z["H"], z["L"], z["C"]
coins = [str(c) for c in z["coins"]]
lab = np.load(OUT / "labels.npz")
T0 = int(lab["t0"])
EV = lab["ev"]
NE, NJ = len(EV), 61
E_ = lab["e"].reshape(NE, NJ)
P_ = lab["P"].reshape(NE, NJ)
UNF = lab["unfilled"].reshape(NE, NJ)
XS = (("x1", 0.01), ("x2", 0.02), ("x3", 0.03), ("s2", 2.0), ("s3", 3.0))
HOR = 240
TD = DATA / "uptrade"
ms = lambda m: (T0 + int(m)) * 60000
day_of = lambda m: dt.datetime.fromtimestamp((T0 + int(m)) * 60, tz=UTC).strftime("%Y%m%d")


def ticks(k, a_min, b_min):
    """[a_min, b_min) 분의 체결 (시각 ms, 가격) — 파일 순서(체결 순번) 그대로. 그 사이 날 파일이 하나라도 없으면 None."""
    days = sorted({day_of(m) for m in range(a_min, b_min, 60)} | {day_of(b_min - 1)})
    parts = []
    for dd in days:
        f = TD / ("%s_%s.zip" % (coins[k], dd))
        if not f.exists():
            return None
        with zipfile.ZipFile(f) as zz:
            df = pd.read_csv(io.BytesIO(zz.read(zz.namelist()[0])), usecols=["seq", "timestamp", "price"])
        parts.append(df.sort_values(["timestamp", "seq"], kind="stable"))
    df = pd.concat(parts)
    return df["timestamp"].to_numpy().astype(np.int64), df["price"].to_numpy().astype(float)


out = {}
for x, _v in XS:
    out["y_" + x] = lab["y_" + x].reshape(NE, NJ).copy()
    out["g_" + x] = lab["g_" + x].reshape(NE, NJ).copy()
src = np.zeros((NE, NJ), dtype=np.int8)                 # 1 = 체결로 냄, 0 = 체결 파일 없음(1분봉 답)
stats = {x: {"changed": 0, "eq_only": 0, "tie_resolved": 0, "tie_left": 0, "gap_price": 0} for x, _v in XS}
for ev in range(NE):
    k, t0, sg = int(EV[ev, 0]), int(EV[ev, 1]), EV[ev, 4]
    e = E_[ev]
    tk = ticks(k, int(e.min()), int(e.max()) + HOR)
    if tk is None:
        continue
    ts, px = tk
    src[ev] = 1
    win = e[:, None] + np.arange(HOR)[None, :]
    Hw, Lw, Cw = H[k][win], L[k][win], C[k][win]
    P = P_[ev]
    for x, v in XS:
        X = v if x.startswith("x") else v * sg
        if not np.isfinite(X) or X <= 0:
            continue
        up, dn = P * (1 + X), P * (1 - X)
        uh, dh = Hw > up[:, None], Lw <= dn[:, None]                      # + 는 목표가 '초과'
        iu = np.where(uh.any(1), uh.argmax(1), 10 ** 6)
        idn = np.where(dh.any(1), dh.argmax(1), 10 ** 6)
        y_old = out["y_" + x][ev].copy()
        y = np.where((iu == 10 ** 6) & (idn == 10 ** 6), 0, np.where(iu < idn, 1, np.where(idn < iu, -1, 2)))
        g = np.full(NJ, np.nan)
        for r in range(NJ):
            if UNF[ev, r]:
                y[r] = -9
                continue
            if y[r] == 0:
                g[r] = Cw[r, -1] / P[r] - 1
                continue
            m = e[r] + min(iu[r], idn[r])
            a = np.searchsorted(ts, ms(m))
            b = np.searchsorted(ts, ms(m + 1))
            if m == e[r]:
                a += 1                                                  # 진입한 분은 진입 체결(그 분의 첫 체결) 다음부터
            seg = px[a:b]
            if y[r] == 2:
                fu = np.flatnonzero(seg > up[r])
                fd = np.flatnonzero(seg <= dn[r])
                if len(fu) and len(fd):
                    y[r] = 1 if fu[0] < fd[0] else -1
                    stats[x]["tie_resolved"] += 1
                elif len(fu) or len(fd):
                    y[r] = 1 if len(fu) else -1
                    stats[x]["tie_resolved"] += 1
                else:
                    stats[x]["tie_left"] += 1
            if y[r] == 1:
                g[r] = X
            elif y[r] == -1:
                fd = np.flatnonzero(seg <= dn[r])
                fill = seg[fd[0]] if len(fd) else min(O[k, m], dn[r])
                stats[x]["gap_price"] += int(len(fd) and seg[fd[0]] < dn[r])
                g[r] = fill / P[r] - 1
            else:                                                       # 미상: 손실 쪽 (보수적)
                g[r] = dn[r] / P[r] - 1
        ok = ~UNF[ev]
        stats[x]["changed"] += int(((y != y_old) & ok).sum())
        stats[x]["eq_only"] += int(((y_old == 1) & (y != 1) & ok).sum())
        out["y_" + x][ev] = y
        out["g_" + x][ev] = g
    if ev % 500 == 0:
        print("  %d / %d" % (ev, NE), flush=True)

keep = {k_: lab[k_] for k_ in lab.files if not k_.startswith(("y_", "g_", "t_"))}
np.savez(OUT / "labels_trade.npz", src=src.ravel(), **keep, **{k_: v.ravel() for k_, v in out.items()})
rows_ok = (~UNF).sum()
md = ["## 체결로 낸 답과 1분봉 답의 차이 (판정 ② 2)", "",
      "판단 시점 %d개 중 체결 파일로 낸 것 %d개(%.1f%%). 나머지는 체결 파일이 없는 (종목, 날)이라 1분봉 답을 썼다." % (rows_ok, int((src.ravel() == 1)[~UNF.ravel()].sum()), 100 * (src.ravel() == 1)[~UNF.ravel()].mean()), "",
      "| 답 | 답이 바뀐 행 | 그중 1분봉에서 +X 였다가 아닌 것 (목표가와 같은 가격만 찍힘) | 같은 분 순서를 체결로 가린 행 | 체결로도 못 가린 행 | −X 가 손절가보다 낮은 체결로 처음 닿은 행 |",
      "|---|---|---|---|---|---|"]
for x, _v in XS:
    s = stats[x]
    md.append("| %s | %d (%.2f%%) | %d | %d | %d | %d |" % (x, s["changed"], 100 * s["changed"] / rows_ok, s["eq_only"], s["tie_resolved"], s["tie_left"], s["gap_price"]))
(OUT / "labels_trade.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print("\n".join(md))
