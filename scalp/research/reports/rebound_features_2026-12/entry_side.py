# -*- coding: utf-8 -*-
"""진입 체결이 어느 쪽 호가에서 났는지가 답에 섞이는지 본다 — 독립 재검(2026-12-05)에서 나온 점검.

진입가는 '다음 분의 첫 체결' 이다. 그 체결이 매도 주도(= 매수호가에서 체결)였으면 매수호가 가격에 산 셈이고, 매수 주도였으면 매도호가 가격에 산 셈이다.
시장가로 사면 늘 매도호가에 산다. 그래서 세 가지를 낸다.
  (1) 진입 체결이 매수호가 쪽이었던 행과 매도호가 쪽이었던 행의 '+X 먼저' 비율.
  (2) 지표의 맨 아래·맨 위 묶음에서 매수호가 쪽 체결의 비중 — 지표가 '어느 쪽 체결인가' 를 고르고 있는지.
  (3) 매수호가 쪽 체결이었던 행의 진입가를 호가 한 칸 올려(= 매도호가에 샀다고 보고) 답을 다시 냈을 때의 맨 위 − 맨 아래 차이.
지표는 screen.py 에서 검증까지 통과한 것(체결 답)이고 묶는 법도 같다. 사건 표본(씨앗 고정)의 틱 파일을 읽는다. 표본·행 기준 비율이며 검정은 하지 않는다.
답: +X = 목표가 초과 체결, −X = 손절가 이하 첫 체결, 진입 분부터 240분(labels_trade.py 와 같다).
사용: entry_side.py DATA OUT [사건 표본 수, 기본 1500]"""
import datetime as dt
import io
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2])
NS = int(sys.argv[3]) if len(sys.argv) > 3 else 1500
UTC = dt.timezone.utc
mi = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() // 60)
lab = np.load(OUT / "labels_trade.npz")
EV, coins, T0 = lab["ev"], [str(c) for c in lab["coins"]], int(lab["t0"])
NE, NJ = len(EV), 61
E_, UNF, SRC = (lab[k].reshape(NE, NJ) for k in ("e", "unfilled", "src"))
YS = {x: lab["y_" + x].reshape(NE, NJ) for x in ("x2", "x3")}
fz = np.load(OUT / "features.npz")
names, FM = [str(x) for x in fz["names"]], fz["F"]
scr = np.load(OUT / "screen_trade.npy", allow_pickle=True)
EXP = (T0 + EV[:, 1].astype(np.int64)) < mi("2026-06-01")
TICKS = ((2000000, 1000.0), (1000000, 1000.0), (500000, 500.0), (100000, 100.0), (50000, 50.0), (10000, 10.0), (5000, 5.0), (1000, 1.0), (100, 1.0),
         (10, 0.1), (1, 0.01), (0.1, 0.001), (0.01, 0.0001), (0.001, 0.00001), (0.0001, 0.000001), (0.0, 0.0000001))
tick = lambda p: next(t for lo, t in TICKS if p >= lo)
day = lambda m: dt.datetime.fromtimestamp((T0 + int(m)) * 60, tz=UTC).strftime("%Y%m%d")


def load(coin, m0, m1):
    parts = []
    for dd in sorted({day(m) for m in range(m0, m1 + 1, 60)} | {day(m1)}):
        f = DATA / "uptrade" / ("%s_%s.zip" % (coin, dd))
        if not f.exists():
            return None
        with zipfile.ZipFile(f) as z:
            parts.append(pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), usecols=["seq", "timestamp", "price", "ask_bid"]))
    df = pd.concat(parts).sort_values(["timestamp", "seq"], kind="stable")
    return df["timestamp"].to_numpy().astype(np.int64), df["price"].to_numpy().astype(float), df["ask_bid"].to_numpy() == "ASK"


rng = np.random.default_rng(20261205)
side = np.full((NE, NJ), -1, dtype=np.int8)                 # 1 = 진입 체결이 매도 주도(매수호가 쪽), 0 = 매수 주도(매도호가 쪽)
Y = {(x, v): np.full((NE, NJ), -9, dtype=np.int8) for x in ("x2", "x3") for v in ("orig", "ask")}
used = 0
for n_, ev in enumerate(rng.choice(NE, min(NS, NE), replace=False)):
    k, t0 = int(EV[ev, 0]), int(EV[ev, 1])
    if not SRC[ev].all():
        continue
    tk = load(coins[k], t0, t0 + 61 + 5 + 240)
    if tk is None:
        continue
    ts, px, at_bid = tk
    mn = ts // 60000 - T0
    used += 1
    for j in range(NJ):
        if UNF[ev, j]:
            continue
        e = int(E_[ev, j])
        a, end = np.searchsorted(mn, e), np.searchsorted(mn, e + 240)
        if a >= len(px) or mn[a] != e:
            continue
        P = px[a]
        side[ev, j] = int(at_bid[a])
        seg = px[a + 1:end]
        for x, X in (("x2", 0.02), ("x3", 0.03)):
            for v, P_ in (("orig", P), ("ask", P + tick(P) * int(at_bid[a]))):
                fu, fd = np.flatnonzero(seg > P_ * (1 + X)), np.flatnonzero(seg <= P_ * (1 - X))
                iu, idn = (fu[0] if len(fu) else 10 ** 9), (fd[0] if len(fd) else 10 ** 9)
                Y[(x, v)][ev, j] = 0 if iu == idn else (1 if iu < idn else -1)
    if n_ % 300 == 0:
        print("  %d / %d" % (n_, NS), flush=True)
ok = side >= 0


def rate(y, m):
    r = m & ((y == 1) | (y == -1))
    return (y[r] == 1).mean() if r.any() else float("nan")


md = ["## 진입 체결이 어느 쪽 호가였는지 (재검 점검, 사건 표본 %d건·판단 시점 %d개)" % (used, int(ok.sum())), "",
      "진입 체결(다음 분의 첫 체결) 가운데 매수호가 쪽(매도 주도)의 비중: %.1f%%. 다시 낸 답이 저장된 답과 같은 비율: ±2%% %.3f%%, ±3%% %.3f%%." % (
          100 * side[ok].mean(), 100 * (Y[("x2", "orig")][ok] == YS["x2"][ok]).mean(), 100 * (Y[("x3", "orig")][ok] == YS["x3"][ok]).mean()), "",
      "| 답 | '+X 먼저' 전체 | 진입 체결이 매수호가 쪽 | 매도호가 쪽 | 늘 매도호가에 샀다면 (전체) |", "|---|---|---|---|---|"]
for x, nm in (("x2", "±2%"), ("x3", "±3%")):
    yo, ya = Y[(x, "orig")], Y[(x, "ask")]
    md.append("| %s | %.1f%% | %.1f%% | %.1f%% | %.1f%% |" % (nm, 100 * rate(yo, ok), 100 * rate(yo, ok & (side == 1)), 100 * rate(yo, ok & (side == 0)), 100 * rate(ya, ok)))
md += ["", "| 지표 | 답 | 매수호가 쪽 체결 비중: 맨 아래 / 맨 위 묶음 | 맨 위 − 맨 아래: 원래 진입가 | 늘 매도호가에 샀다면 | 남는 몫 |", "|---|---|---|---|---|---|"]
for r in sorted((r for r in scr if r.get("pass_val")), key=lambda r: (r["group"], r["name"], r["x"])):
    Xf = FM[:, names.index(r["name"])].reshape(NE, NJ)
    fin = np.isfinite(Xf)
    if r["kind"] == "cat":
        lo_m, hi_m = fin & (Xf == r["edges"][0]), fin & (Xf == r["edges"][-1])
    else:
        B = np.where(fin, np.searchsorted(r["edges"], np.where(fin, Xf, 0.0), side="right"), -1)
        ub = np.unique(B[EXP][B[EXP] >= 0])
        lo_m, hi_m = B == ub[0], B == ub[-1]
    yo, ya = Y[(r["x"], "orig")], Y[(r["x"], "ask")]
    d0 = rate(yo, ok & hi_m) - rate(yo, ok & lo_m)
    d1 = rate(ya, ok & hi_m) - rate(ya, ok & lo_m)
    md.append("| `%s` | %s | %.0f%% / %.0f%% | %+.1f%%p | %+.1f%%p | %.0f%% |" % (
        r["name"], "±2%" if r["x"] == "x2" else "±3%", 100 * side[ok & lo_m].mean(), 100 * side[ok & hi_m].mean(), 100 * d0, 100 * d1, 100 * d1 / d0 if d0 else float("nan")))
(OUT / "entry_side.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print("\n".join(md))
