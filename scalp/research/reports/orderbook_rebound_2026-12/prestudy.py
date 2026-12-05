# -*- coding: utf-8 -*-
"""호가 연구 전에 미리 알 수 있는 것 — 녹화 10종목의 급락 건수, 비용 하한, 조건 없이 샀을 때의 기준선.
녹화 구간(2026-12-03 ~)은 보지 않는다: 2026-09-01 ~ 2026-11-30 의 업비트 공식 1분봉만 쓴다.
사건·진입·답의 정의는 rebound_features_2026-12/events.py 와 같다(달별 상위 30종목 조건만 없다 — 녹화기는 이 10종목을 늘 받는다).
+X 는 '목표가 초과'(H > 목표가), −X 는 '손절가 이하'(L ≤ 손절가). 같은 분이면 미상(손실 쪽으로 계산).
사용: prestudy.py DATA"""
import datetime as dt
import hashlib
import io
import math
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(sys.argv[1])
(DATA / "up1m").mkdir(parents=True, exist_ok=True)
UTC = dt.timezone.utc
MARKETS = ["KRW-PIEVERSE", "KRW-SANC", "KRW-EUL", "KRW-O", "KRW-CASHCAT", "KRW-VANA", "KRW-CP", "KRW-DOS", "KRW-BARD", "KRW-TRUMP"]
MONTHS = ["202608", "202609", "202610", "202611"]        # 8월은 σ·준비용, 사건은 9/1 부터
UP = "https://crix-data.upbit.com"
mi = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() // 60)
T0, T1 = mi("2026-08-01"), mi("2026-12-01")
A, B = mi("2026-09-01") - T0, T1 - T0
N = T1 - T0
DROP, LOOK, MIN_TRADED, CLUSTER, J_MAX, WAIT, HORIZON = -0.03, 15, 10, 60, 60, 5, 240
FEE = 0.0010
TICK_TABLE = ((2000000, 1000.0), (1000000, 1000.0), (500000, 500.0), (100000, 100.0), (50000, 50.0), (10000, 10.0), (5000, 5.0), (1000, 1.0), (100, 1.0),
              (10, 0.1), (1, 0.01), (0.1, 0.001), (0.01, 0.0001), (0.001, 0.00001), (0.0001, 0.000001), (0.0, 0.0000001))


def tick_of(p):
    p = np.asarray(p, dtype=float)
    out = np.full(p.shape, np.nan)
    for lo, t in reversed(TICK_TABLE):
        out = np.where(p >= lo, t, out)
    return out


def get(url):
    for k in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research-fetch/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return None
        except Exception:
            pass
        time.sleep(1 + 2 * k)
    raise RuntimeError("받기 실패 " + url)


def fetch(m, ym):
    p = DATA / "up1m" / ("%s_%s.zip" % (m, ym))
    if p.exists() and p.stat().st_size > 0:
        return True
    key = "candle/%s/monthly/1m/%s/%s_candle-1m_%s.zip" % (m, ym[:4], m, ym)
    body = get("%s/%s" % (UP, key))
    if body is None:
        return False
    ck = get("%s/%s.checksum" % (UP, key))
    if ck is not None and hashlib.sha256(body).hexdigest() != ck.decode().split()[0].strip().lower():
        raise RuntimeError("체크섬 불일치 " + key)
    p.write_bytes(body)
    return True


def load(m):
    O, H, L, C = (np.full(N, np.nan) for _ in range(4))
    TR = np.zeros(N, dtype=bool)
    got = []
    for ym in MONTHS:
        if not fetch(m, ym):
            continue
        got.append(ym)
        with zipfile.ZipFile(DATA / "up1m" / ("%s_%s.zip" % (m, ym))) as z:
            df = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])))
        t = df["date_time_utc"].to_numpy().astype("datetime64[m]").astype(np.int64) - T0
        ok = (t >= 0) & (t < N)
        t = t[ok]
        O[t], H[t], L[t], C[t] = (df[c].to_numpy()[ok] for c in ("open", "high", "low", "close"))
        TR[t] = True
    idx = np.where(TR, np.arange(N), -1)
    np.maximum.accumulate(idx, out=idx)
    c = np.where(idx >= 0, C[np.maximum(idx, 0)], np.nan)
    prev = np.concatenate(([np.nan], c[:-1]))
    O, H, L = (np.where(TR, a, prev) for a in (O, H, L))
    return O, H, L, c, TR, got


def day_mean(vals, minute):
    ok = np.isfinite(vals)
    vals, minute = vals[ok], minute[ok]
    if len(vals) == 0:
        return np.array([])
    u, inv = np.unique(minute, return_inverse=True)
    m = np.bincount(inv, weights=vals) / np.bincount(inv)
    du, dinv = np.unique((T0 + u) // 1440, return_inverse=True)
    return np.bincount(dinv, weights=m) / np.bincount(dinv)


def ci(dv):
    if len(dv) < 2:
        return "-"
    h = 1.96 * dv.std(ddof=1) / math.sqrt(len(dv))
    return "%+.2f%% [%+.2f, %+.2f]" % (100 * dv.mean(), 100 * (dv.mean() - h), 100 * (dv.mean() + h))


rows = []           # (coin, d, j, P, cost, y2, g2, y3, g3)
per_coin = []
for m in MARKETS:
    O, H, L, C, TR, got = load(m)
    first = int(np.argmax(TR)) if TR.any() else N
    with np.errstate(invalid="ignore", divide="ignore"):
        r15 = np.full(N, np.nan)
        r15[LOOK:] = C[LOOK:] / C[:-LOOK] - 1
    cs = np.concatenate(([0], np.cumsum(TR.astype(np.int64))))
    trd = np.zeros(N, dtype=np.int64)
    trd[LOOK - 1:] = cs[LOOK:] - cs[:-LOOK]
    sig = (r15 <= DROP) & (trd >= MIN_TRADED)
    sig[:max(A, first)] = False
    ev, last = [], -10 ** 9
    for t in np.where(sig)[0].tolist():
        if t - last >= CLUSTER:
            if t + J_MAX + WAIT + HORIZON + 2 >= N:
                continue
            ev.append(t)
            last = t
    a = max(A, first)
    days = (B - a) / 1440.0
    px = C[a:B]
    tk = tick_of(px) / px
    traded_share = TR[a:B].mean()
    per_coin.append((m, got, days, len(ev), np.nanmedian(px), np.nanmedian(tk), np.nanpercentile(tk, 10), np.nanpercentile(tk, 90), traded_share))
    J = np.arange(J_MAX + 1)
    for t0 in ev:
        d = t0 + J
        nxt = d[:, None] + 1 + np.arange(WAIT)[None, :]
        trn = TR[nxt]
        has = trn.any(1)
        e = np.where(has, nxt[np.arange(len(d)), trn.argmax(1)], d + 1)
        P = O[e]
        win = e[:, None] + np.arange(HORIZON)[None, :]
        Hw, Lw, Ow, Cw = H[win], L[win], O[win], C[win]
        cost = FEE + tick_of(P) / P
        out = {}
        for X in (0.02, 0.03):
            up, dn = P * (1 + X), P * (1 - X)
            uh, dh = Hw > up[:, None], Lw <= dn[:, None]
            iu = np.where(uh.any(1), uh.argmax(1), 10 ** 6)
            idn = np.where(dh.any(1), dh.argmax(1), 10 ** 6)
            y = np.where((iu == 10 ** 6) & (idn == 10 ** 6), 0, np.where(iu == idn, 2, np.where(iu < idn, 1, -1)))
            r = np.arange(len(d))
            od = Ow[r, np.minimum(idn, HORIZON - 1)]
            fill_d = np.where(idn > 0, np.minimum(od, dn), dn)
            exitp = np.where(y == 1, up, np.where((y == -1) | (y == 2), fill_d, Cw[:, -1]))
            out[X] = (np.where(has, y, -9), np.where(has, exitp / P - 1, np.nan))
        for i in range(len(d)):
            rows.append((m, d[i], J[i], P[i], cost[i], out[0.02][0][i], out[0.02][1][i], out[0.03][0][i], out[0.03][1][i]))

df = pd.DataFrame(rows, columns=["coin", "d", "j", "P", "cost", "y2", "g2", "y3", "g3"])
print("## 녹화 10종목 — 2026-09-01 ~ 2026-11-30 (녹화 전 기간, 업비트 공식 1분봉)\n")
print("| 종목 | 자료가 있는 날 | 급락 사건 | 하루 | 가격 중앙값(원) | 호가 한 칸 ÷ 가격: 중앙값 (10%~90%) | 비용 하한 = 수수료 0.10% + 한 칸 | 거래가 있던 분 |")
print("|---|---|---|---|---|---|---|---|")
tot_ev, tot_days = 0, 0.0
for m, got, days, n, p50, t50, t10, t90, ts in per_coin:
    tot_ev += n
    tot_days = max(tot_days, days)
    print("| %s | %.0f | %d | %.1f | %s | %.2f%% (%.2f ~ %.2f) | %.2f%% | %.0f%% |" % (m[4:], days, n, n / days if days > 0 else float("nan"), ("%.4g" % p50), 100 * t50, 100 * t10, 100 * t90, 100 * (FEE + t50), 100 * ts))
print("\n사건 합계 %d건. 10종목 모두 자료가 있는 날 기준 하루 합계는 아래 표.\n" % tot_ev)

ok_all = df[df["y3"] != -9]
print("| 종목 | 답 | 판단 시점(행) | 사건 | +X 먼저 | −X 먼저 | 같은 분 | 240분 미도달 | 판가름 난 것 중 +X 먼저 | 넘어야 할 선(한 칸 비용) | 비용 전 날짜별 [95%] | 평균 비용 하한 |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|")
for name, sub in [(m[4:], ok_all[ok_all["coin"] == m]) for m in MARKETS] + [("10종목 합", ok_all)]:
    for X, yk, gk in ((0.02, "y2", "g2"), (0.03, "y3", "g3")):
        if len(sub) == 0:
            continue
        y = sub[yk].to_numpy()
        res = (y == 1).sum() + (y == -1).sum()
        gross = day_mean(sub[gk].to_numpy(), sub["d"].to_numpy())
        cost = float(sub["cost"].mean())
        print("| %s | ±%d%% | %d | %d | %.1f%% | %.1f%% | %.2f%% | %.1f%% | %.1f%% | %.1f%% | %s | %.2f%% |" % (
            name, round(100 * X), len(sub), int((sub["j"] == 0).sum()), 100 * (y == 1).mean(), 100 * (y == -1).mean(), 100 * (y == 2).mean(), 100 * (y == 0).mean(),
            100 * (y == 1).sum() / max(1, res), 100 * (0.5 + cost / (2 * X)), ci(gross), 100 * cost))

# 하루 사건 수 (10종목 합) 분포와 3주 예상
evs = df[df["j"] == 0]
per_day = evs.groupby((T0 + evs["d"]) // 1440).size()
alld = np.arange((T0 + A) // 1440, (T0 + B) // 1440)
pd_full = per_day.reindex(alld, fill_value=0)
print("\n하루 사건 수(10종목 합, 9/1~11/30 — 상장 전인 종목은 0으로 들어감): 평균 %.1f, 중앙값 %.0f, 10%%~90%% %.0f ~ %.0f" % (pd_full.mean(), pd_full.median(), pd_full.quantile(0.1), pd_full.quantile(0.9)))
last30 = pd_full.iloc[-30:]
print("마지막 30일(11/1~11/30): 평균 %.1f, 중앙값 %.0f, 사건이 있는 날 %d / 30" % (last30.mean(), last30.median(), int((last30 > 0).sum())))
df.to_pickle(DATA / "prestudy_rows.pkl")
