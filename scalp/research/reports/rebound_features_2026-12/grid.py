# -*- coding: utf-8 -*-
"""받은 월별 1분봉 파일을 분 격자 배열로 바꾼다 (pandas 필요).
  업비트: OUT/grid_up.npz — O,H,L,C (float64), V (거래대금 원), TR (그 분에 거래 있음), coins, t0
          무거래 분은 거래대금 0, 가격은 직전 종가(시·고·저·종 모두). 첫 거래 전은 nan.
  바이낸스 현물: OUT/grid_bn.npz — C (USDT 종가), QV (USDT 거래대금), TB (taker 매수 거래대금), NT (체결 수), TR. 업비트 coins 와 같은 순서, 없으면 nan.
사용: grid.py DATA 시작(YYYY-MM-DD) 끝(YYYY-MM-DD, 포함 안 함) [up | bn | all(기본)]"""
import datetime as dt
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(sys.argv[1])
UTC = dt.timezone.utc
T0 = int(dt.datetime.fromisoformat(sys.argv[2]).replace(tzinfo=UTC).timestamp() // 60)
T1 = int(dt.datetime.fromisoformat(sys.argv[3]).replace(tzinfo=UTC).timestamp() // 60)
N = T1 - T0
bk = json.loads((DATA / "baskets.json").read_text(encoding="utf-8"))
coins = sorted({m for ms in bk.values() for m in ms} | {"KRW-BTC", "KRW-ETH", "KRW-USDT"})
K = {m: i for i, m in enumerate(coins)}


def ffill(k, O, H, L, C, TR):
    ar = np.arange(N)
    idx = np.where(TR[k], ar, -1)
    np.maximum.accumulate(idx, out=idx)
    ok = idx >= 0
    c = np.where(ok, C[k, np.maximum(idx, 0)], np.nan)
    prev = np.concatenate(([np.nan], c[:-1]))
    for A in (O, H, L):
        A[k] = np.where(TR[k], A[k], prev)
    C[k] = c


def upbit():
    O, H, L, C = (np.full((len(coins), N), np.nan) for _ in range(4))
    V = np.zeros((len(coins), N), dtype=np.float64)
    TR = np.zeros((len(coins), N), dtype=bool)
    missing = []
    for m in coins:
        k = K[m]
        files = sorted((DATA / "up1m").glob("%s_*.zip" % m))
        if not files:
            missing.append(m)
            continue
        for f in files:
            with zipfile.ZipFile(f) as z:
                df = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])))
            t = df["date_time_utc"].to_numpy().astype("datetime64[m]").astype(np.int64) - T0     # 분 단위로 고정 (pandas 판에 따라 기본 단위가 다르다)
            ok = (t >= 0) & (t < N)
            t = t[ok]
            O[k, t], H[k, t], L[k, t], C[k, t] = (df[c].to_numpy()[ok] for c in ("open", "high", "low", "close"))
            V[k, t] = df["acc_trade_price"].to_numpy()[ok]
            TR[k, t] = True
        ffill(k, O, H, L, C, TR)
    np.savez(DATA / "grid_up.npz", O=O, H=H, L=L, C=C, V=V, TR=TR, coins=np.array(coins), t0=T0)
    print("업비트: 종목 %d개, 분 %d, 파일이 없는 종목: %s" % (len(coins), N, " ".join(m[4:] for m in missing) or "없음"), flush=True)


def binance():
    C = np.full((len(coins), N), np.nan)
    QV, TB, NT = (np.zeros((len(coins), N)) for _ in range(3))
    TR = np.zeros((len(coins), N), dtype=bool)
    have = []
    for m in coins:
        k = K[m]
        files = sorted((DATA / "bn1m").glob("%sUSDT_*.zip" % m[4:]))
        if not files:
            continue
        have.append(m)
        for f in files:
            with zipfile.ZipFile(f) as z:
                df = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), header=None)
            ts = df[0].to_numpy().astype(np.int64)
            ms = np.where(ts > 10 ** 14, ts // 1000, ts)               # 2025 년부터 마이크로초
            t = ms // 60000 - T0
            ok = (t >= 0) & (t < N)
            t = t[ok]
            C[k, t] = df[4].to_numpy()[ok]
            QV[k, t] = df[7].to_numpy()[ok]
            NT[k, t] = df[8].to_numpy()[ok]
            TB[k, t] = df[10].to_numpy()[ok]
            TR[k, t] = QV[k, t] > 0
        idx = np.where(~np.isnan(C[k]), np.arange(N), -1)
        np.maximum.accumulate(idx, out=idx)
        C[k] = np.where(idx >= 0, C[k, np.maximum(idx, 0)], np.nan)
    np.savez(DATA / "grid_bn.npz", C=C, QV=QV, TB=TB, NT=NT, TR=TR, coins=np.array(coins), t0=T0)
    print("바이낸스 현물: %d / %d 종목" % (len(have), len(coins)), flush=True)


which = sys.argv[4] if len(sys.argv) > 4 else "all"
if which in ("up", "all"):
    upbit()
if which in ("bn", "all"):
    binance()
