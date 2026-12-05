# -*- coding: utf-8 -*-
"""과거 창 지표 19개 — plan.md(커밋 45b9ba7)의 정의 그대로. 판단 시점 분 d 가 닫힌 때까지의 값만 쓴다.

  d = 판단 시점 분, c = 종가. 저점 = 최근 60분(d−59 … d) 최저 종가와 그 분 L. 저점 앞 고점 = L 앞 24시간(L−1440 … L−1) 최고 종가와 그 분 Hh.
  ret_120·ret_480, range_{60,120,240,480,1440}, volx_{60,120,240,480,1440}, fall_depth, fall_min, reb_val_ratio, reb_buy_share(틱), above_low_24h,
  mkt_share_up60·mkt_share_up240(그 달 상위 30종목 가운데 직전 1·4시간 수익이 플러스인 종목 비율 — 그 분에 값이 있는 종목만).
사용: past.py DATA OUT      (OUT/labels.npz 의 판단 시점) → OUT/past.npz (F: 행 × 19, names)"""
import datetime as dt
import io
import json
import sys
import zipfile
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view as swv

DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2])
UTC = dt.timezone.utc
WINS = (60, 120, 240, 480, 1440)
NAMES = (["ret_120", "ret_480"] + ["range_%d" % w for w in WINS] + ["volx_%d" % w for w in WINS]
         + ["fall_depth", "fall_min", "reb_val_ratio", "reb_buy_share", "above_low_24h", "mkt_share_up60", "mkt_share_up240"])


def buy_share(job):
    """틱 파일들에서 (시작 ms, 끝 ms] 구간마다 매수 주도 금액 비중."""
    paths, spans = job
    parts = []
    for p in paths:
        if not Path(p).exists():
            return [float("nan")] * len(spans)
        with zipfile.ZipFile(p) as zz:
            parts.append(pd.read_csv(io.BytesIO(zz.read(zz.namelist()[0])), usecols=["timestamp", "price", "volume", "ask_bid"]))
    df = pd.concat(parts).sort_values("timestamp", kind="stable")
    ts = df["timestamp"].to_numpy().astype(np.int64)
    val = df["price"].to_numpy() * df["volume"].to_numpy()
    cb = np.concatenate(([0.0], np.cumsum(np.where(df["ask_bid"].to_numpy() == "BID", val, 0.0))))
    ca = np.concatenate(([0.0], np.cumsum(val)))
    out = []
    for a, b in spans:
        i, j = np.searchsorted(ts, a, side="right"), np.searchsorted(ts, b, side="right")
        out.append((cb[j] - cb[i]) / (ca[j] - ca[i]) if ca[j] > ca[i] else float("nan"))
    return out


if __name__ == "__main__":
    z = np.load(DATA / "grid_up.npz")
    H, L, C, V = z["H"], z["L"], z["C"], z["V"]
    coins, T0 = [str(c) for c in z["coins"]], int(z["t0"])
    NC, N = C.shape
    lab = np.load(OUT / "labels.npz")
    EV, evi, D = lab["ev"], lab["evi"].astype(np.int64), lab["d"].astype(np.int64)
    K = EV[evi, 0].astype(np.int64)
    NR = len(D)
    F = {n: np.full(NR, np.nan) for n in NAMES}
    mi = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() // 60)
    bk = json.loads((DATA / "baskets.json").read_text(encoding="utf-8"))
    # ---- 시장: 그 달 상위 30종목 가운데 직전 1·4시간 수익이 플러스인 비율 (분마다)
    up = {w: (np.zeros(N), np.zeros(N)) for w in (60, 240)}
    for ym, ms in bk.items():
        y, m = int(ym[:4]), int(ym[5:])
        a, b = max(mi("%04d-%02d-01" % (y, m)) - T0, 0), min(mi("%04d-%02d-01" % (y + (m == 12), m % 12 + 1)) - T0, N)
        if a >= b:
            continue
        for mk in ms:
            if mk not in coins:
                continue
            c = C[coins.index(mk)]
            for w in (60, 240):
                lo = max(a, w)
                with np.errstate(invalid="ignore", divide="ignore"):
                    r = c[lo:b] / c[lo - w:b - w] - 1
                fin = np.isfinite(r)
                up[w][0][lo:b] += (r > 0) & fin
                up[w][1][lo:b] += fin
    with np.errstate(invalid="ignore", divide="ignore"):
        F["mkt_share_up60"], F["mkt_share_up240"] = (up[w][0][D] / up[w][1][D] for w in (60, 240))
    spans, span_rows = {}, {}
    ms_end = lambda m: (T0 + int(m) + 1) * 60000
    day = lambda m: dt.datetime.fromtimestamp((T0 + int(m)) * 60, tz=UTC).strftime("%Y%m%d")
    for k in np.unique(K):
        idx = np.flatnonzero(K == k)
        d = D[idx]
        c, h, l, v = C[k], H[k], L[k], V[k]
        cv = np.concatenate(([0.0], np.cumsum(v)))
        with np.errstate(invalid="ignore", divide="ignore"):
            F["ret_120"][idx], F["ret_480"][idx] = c[d] / c[d - 120] - 1, c[d] / c[d - 480] - 1
            base = (cv[d + 1] - cv[np.maximum(d + 1 - 10080, 0)]) / 10080.0             # 직전 7일(d 까지)의 분당 평균 거래대금
            for w in WINS:
                hi = np.array([np.nanmax(h[x - w + 1:x + 1]) for x in d])
                lo = np.array([np.nanmin(l[x - w + 1:x + 1]) for x in d])
                F["range_%d" % w][idx] = (hi - lo) / lo
                F["volx_%d" % w][idx] = (cv[d + 1] - cv[d + 1 - w]) / (base * w)
            w60 = np.stack([c[x - 59:x + 1] for x in d])
            Lm = d - 59 + np.nanargmin(np.where(np.isfinite(w60), w60, np.inf), axis=1)                 # 저점 분
            lowc = c[Lm]
            Hh, hic = np.zeros(len(d), dtype=np.int64), np.full(len(d), np.nan)
            for i, x in enumerate(Lm):
                seg = c[max(x - 1440, 0):x]
                if len(seg) and np.isfinite(seg).any():
                    j = int(np.nanargmax(seg))
                    Hh[i], hic[i] = max(x - 1440, 0) + j, seg[j]
            F["fall_depth"][idx] = lowc / hic - 1
            F["fall_min"][idx] = np.where(np.isfinite(hic), Lm - Hh, np.nan)
            reb_n = d - Lm
            dec_a = np.maximum(Hh, Lm - 240)
            dec_n = Lm - dec_a
            reb = (cv[d + 1] - cv[Lm + 1]) / np.where(reb_n > 0, reb_n, np.nan)
            dec = (cv[Lm + 1] - cv[dec_a + 1]) / np.where(dec_n > 0, dec_n, np.nan)
            F["reb_val_ratio"][idx] = np.where(np.isfinite(hic), reb / dec, np.nan)
            F["above_low_24h"][idx] = c[d] / np.array([np.nanmin(c[x - 1439:x + 1]) for x in d]) - 1
        for r, a, b in zip(idx.tolist(), Lm.tolist(), d.tolist()):
            if b > a:                                    # 반등 구간이 있어야 한다(저점이 지금이면 비움)
                key = (int(k), tuple(sorted({day(a + 1), day(b)})))
                spans.setdefault(key, []).append((ms_end(a), ms_end(b)))
                span_rows.setdefault(key, []).append(r)
    keys = list(spans.keys())
    jobs = [([str(DATA / "uptrade" / ("%s_%s.zip" % (coins[k], dd))) for dd in dds], spans[(k, dds)]) for k, dds in keys]
    with Pool(4) as pool:
        for n_, (key, res) in enumerate(zip(keys, pool.imap(buy_share, jobs, chunksize=8))):
            F["reb_buy_share"][span_rows[key]] = res
            if n_ % 1000 == 0:
                print("  틱 묶음 %d / %d" % (n_, len(keys)), flush=True)
    M = np.stack([F[n] for n in NAMES], 1).astype(np.float32)
    np.savez(OUT / "past.npz", F=M, names=np.array(NAMES))
    for i, n in enumerate(NAMES):
        print("  %-16s 값 있음 %.1f%%" % (n, 100 * np.isfinite(M[:, i]).mean()))
