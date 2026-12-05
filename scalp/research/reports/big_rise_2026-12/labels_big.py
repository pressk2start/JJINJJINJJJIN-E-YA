# -*- coding: utf-8 -*-
"""'큰 상승' 연구의 진입가와 큰 답 — plan.md(커밋 45b9ba7)에서 고정한 규칙 그대로.

  진입: 판단 시점 다음 분의 첫 체결(그 분에 거래가 없으면 5분 안 첫 거래 분, 없으면 뺀다).
  진입가 P: 그 첫 체결이 매도 주도(매수호가 쪽)였으면 체결가 + 한 칸, 매수 주도였으면 체결가. 틱 파일이 없으면 체결가 + 한 칸.
  큰 답 1 (b1): 손절 −2% / 목표 +6%, 진입 분부터 240분.   큰 답 2 (b2): 손절 −3% / 목표 +10%, 1,440분.
  1분봉으로 본다: 목표 = 고가 > 목표가, 손절 = 저가 ≤ 손절가, 같은 분에 둘 다면 손절.
  손익: 목표 +6%·+10%. 손절은 손절가(그 분이 손절가 아래에서 열렸으면 그 시가 — 진입한 분은 손절가). 미도달은 끝 분의 종가.
  비용 = 수수료 0.10% + 호가 한 칸.
사용: labels_big.py DATA OUT crash   (OUT/labels.npz 의 판단 시점 = 급락 사건 × 61)
      labels_big.py DATA OUT trig    (OUT/trig.npz 의 방아쇠 — OUT/labels.npz 도 만들어 features.py 가 읽게 한다)
결과: OUT/labels_big.npz (ev, evi, j, d, e, P0, P, side, cost, unfilled, y_b1, g_b1, y_b2, g_b2, nj)"""
import datetime as dt
import io
import sys
import zipfile
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

DATA, OUT, KIND = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
UTC = dt.timezone.utc
FEE, WAIT = 0.0010, 5
BIG = (("b1", 0.06, 0.02, 240), ("b2", 0.10, 0.03, 1440))
TICK_TABLE = ((2000000, 1000.0), (1000000, 1000.0), (500000, 500.0), (100000, 100.0), (50000, 50.0), (10000, 10.0), (5000, 5.0), (1000, 1.0), (100, 1.0),
              (10, 0.1), (1, 0.01), (0.1, 0.001), (0.01, 0.0001), (0.001, 0.00001), (0.0001, 0.000001), (0.0, 0.0000001))


def tick_of(p):
    p = np.asarray(p, dtype=float)
    out = np.full(p.shape, np.nan)
    for lo, t in reversed(TICK_TABLE):
        out = np.where(p >= lo, t, out)
    return out


def first_sides(job):
    """틱 파일 하나에서, 달라고 한 분들의 첫 체결이 매도 주도였는지(1) 매수 주도였는지(0). 파일이 없으면 빈 것."""
    path, t0, minutes = job
    if not Path(path).exists():
        return {}
    with zipfile.ZipFile(path) as zz:
        df = pd.read_csv(io.BytesIO(zz.read(zz.namelist()[0])), usecols=["seq", "timestamp", "ask_bid"])
    df = df.sort_values(["timestamp", "seq"], kind="stable")
    mn = df["timestamp"].to_numpy().astype(np.int64) // 60000 - t0
    u, first = np.unique(mn, return_index=True)
    side = (df["ask_bid"].to_numpy()[first] == "ASK").astype(np.int8)
    pos = np.searchsorted(u, minutes)
    return {int(m): int(side[p]) for m, p in zip(minutes, pos) if p < len(u) and u[p] == m}


if __name__ == "__main__":
    z = np.load(DATA / "grid_up.npz")
    O, H, L, C, TR = z["O"], z["H"], z["L"], z["C"], z["TR"]
    coins, T0 = [str(c) for c in z["coins"]], int(z["t0"])
    N = C.shape[1]
    if KIND == "crash":
        lab = np.load(OUT / "labels.npz")
        EV, evi, J, D = lab["ev"], lab["evi"].astype(np.int64), lab["j"].astype(np.int64), lab["d"].astype(np.int64)
        nj = 61
    else:
        EV = np.load(OUT / "trig.npz")["ev"]
        evi, J, D, nj = np.arange(len(EV)), np.zeros(len(EV), dtype=np.int64), EV[:, 1].astype(np.int64), 1
        np.savez(OUT / "labels.npz", ev=EV, evi=evi, j=J, d=D, coins=np.array(coins), t0=T0)
    K = EV[evi, 0].astype(np.int64)
    NR = len(D)
    # ---- 진입 분
    nxt = D[:, None] + 1 + np.arange(WAIT)[None, :]
    trn = TR[K[:, None], nxt]
    has = trn.any(1)
    E = np.where(has, nxt[np.arange(NR), trn.argmax(1)], D + 1)
    P0 = O[K, E]
    # ---- 그 분 첫 체결의 방향 (틱)
    day = lambda m: dt.datetime.fromtimestamp((T0 + int(m)) * 60, tz=UTC).strftime("%Y%m%d")
    days = np.array([day(m) for m in np.unique(E)])
    dmap = dict(zip(np.unique(E).tolist(), days.tolist()))
    jobs = {}
    for k, e in zip(K[has].tolist(), E[has].tolist()):
        jobs.setdefault((k, dmap[e]), set()).add(e)
    job_list = [(str(DATA / "uptrade" / ("%s_%s.zip" % (coins[k], dd))), T0, np.array(sorted(ms), dtype=np.int64)) for (k, dd), ms in jobs.items()]
    keys = list(jobs.keys())
    side = np.full(NR, -1, dtype=np.int8)
    look = {}
    with Pool(4) as pool:
        for n_, (key, res) in enumerate(zip(keys, pool.imap(first_sides, job_list, chunksize=8))):
            for m, s in res.items():
                look[(key[0], m)] = s
            if n_ % 1000 == 0:
                print("  틱 파일 %d / %d" % (n_, len(keys)), flush=True)
    side[has] = [look.get((k, e), -1) for k, e in zip(K[has].tolist(), E[has].tolist())]
    tick = tick_of(P0)
    P = np.where(side == 0, P0, P0 + tick)                 # 매수 주도(0)만 체결가 그대로. 매도 주도·방향 모름은 한 칸 위
    cost = FEE + tick_of(P) / P
    out = {}
    for name, xu, xd, hor in BIG:
        y = np.full(NR, -9, dtype=np.int8)
        g = np.full(NR, np.nan)
        for r in np.flatnonzero(has):
            k, e, p = K[r], E[r], P[r]
            if e + hor > N or not np.isfinite(p):
                continue
            hh, ll = H[k, e:e + hor], L[k, e:e + hor]
            up, dn = hh > p * (1 + xu), ll <= p * (1 - xd)
            iu = int(up.argmax()) if up.any() else 10 ** 9
            idn = int(dn.argmax()) if dn.any() else 10 ** 9
            if idn <= iu and idn < 10 ** 9:
                y[r] = -1
                stop = p * (1 - xd)
                g[r] = (min(O[k, e + idn], stop) if idn > 0 else stop) / p - 1
            elif iu < 10 ** 9:
                y[r], g[r] = 1, xu
            else:
                y[r], g[r] = 0, C[k, e + hor - 1] / p - 1
        out["y_" + name], out["g_" + name] = y, g
        print("  %s 끝" % name, flush=True)
    np.savez(OUT / "labels_big.npz", ev=EV, evi=evi, j=J, d=D, e=E, P0=P0, P=P, side=side, cost=cost, unfilled=~has, nj=nj, coins=np.array(coins), t0=T0, **out)
    ok = has & (out["y_b1"] != -9)
    print("%s: 판단 시점 %d개, 진입 %d개 | 첫 체결 방향: 매수호가 쪽 %.1f%%, 매도호가 쪽 %.1f%%, 모름(틱 없음) %.1f%% | 평균 비용 %.3f%%" % (
        KIND, NR, int(has.sum()), 100 * (side[has] == 1).mean(), 100 * (side[has] == 0).mean(), 100 * (side[has] == -1).mean(), 100 * np.nanmean(cost[ok])))
