# -*- coding: utf-8 -*-
"""업비트 체결 파일 1년치로 '긴 창' 을 본다 — 고문 판정 2026-12-09 ⑦ 과 덧붙임.

급등 몇 분 전이 아니라 6시간 ~ 7일 전부터의 체결 흐름을 본다(사용자 지시 2026-12-09). 호가는 없다. 호가 쪽 긴 창은 고문이 녹화분으로 한다.
급등에서 거꾸로 보지 않고, **상태가 켜진 모든 때의 그 뒤**를 센다(모으는 것처럼 보였는데 오르지 않은 경우가 함께 세어진다).
여기서 나온 것을 돈에 바로 쓰지 않는다. 1년(2025-11-21 ~ 2026-11-20)의 가격은 이미 여러 번 본 구간이다. 급락 연구의 검증 구간(2026-12-24 ~)과는 겹치지 않는다.

[정함 — 고문 판정 12/09 ⑦ 과 덧붙임이 정한 것. 계산 전에 적는다]
  자료: 공식 일별 체결 파일. 종목·날 = 그 달 바스켓(앞 30일 거래대금 상위 30종목, 스테이블·금 연동 제외)에 든 종목의 그 달.
  1분 막대: 매수 주도 금액 B, 매도 주도 금액 S, 종가·고가·저가. 한 주문 = 시각(ms)과 방향이 같고 순번이 이어진 체결들.
  판단 칸: 15분. 창 W = 6시간·24시간·72시간·7일. 창의 끝은 판단 시각(그 뒤 자료는 쓰지 않는다). 사는 값 P = 판단 시각 직전 분의 종가.
  백분위·문턱은 그 종목의 직전 30일(그날은 넣지 않는다, 날마다 다시 정한다) 값에서 낸다. 값이 2,880개보다 적으면 그날은 뺀다
  (accum_ticks_1y.MIN_POINTS. 5분 칸에서는 10일치였으나 여기 15분 칸에서는 30일치다 — 곧 앞 30일의 값이 모두 있어야 한다. 처음에 '10일치' 라고 잘못 적었고 제3세션이 짚어 2026-12-09 에 글을 고쳤다. 계산은 그대로다).
  재는 것 10가지(창마다):
    ① 순매수 비율 = (B − S) ÷ (B + S)            ② 가격 변화            ③ 움직인 폭 = (최고 − 최저) ÷ 평균(1분 종가의 평균)
    ④ 받아냄 = ① 의 백분위 ≤ 30 인데 ② ≥ 0        ⑤ 하락 효율 = Σ|음의 1분 수익| ÷ ΣS        ⑥ 상승 효율 = Σ(양의 1분 수익) ÷ ΣB
    ⑦ 저점 상승 = 창 뒤 절반의 최저가 ÷ 앞 절반의 최저가 − 1                ⑧ 상대강도 = ② − 같은 창의 BTC 가격 변화
    ⑨ 큰 주문 차이 = (큰 매수 주문 금액 − 큰 매도 주문 금액) ÷ (둘의 합). 큰 주문 = 그 종목 직전 30일 주문 금액의 상위 5%
    ⑩ 거래대금 ÷ 움직인 폭
  상태(24시간 창이 주, 6시간·72시간·7일도 적는다). 이름은 덧붙임 1 대로 — 업비트에서는 먼저 때리는 쪽이 대개 파는 쪽이라 '순매수 많음' 이 아니라 '매도 우위 약함' 이다:
    A 매도 우위 약함 + 덜 흔들림 = ① 백분위 ≥ 70 그리고 ③ 백분위 ≤ 30
    B 매도 우위 약함 + 많이 흔들림 = ① ≥ 70 그리고 ③ ≥ 70
    C 매도 우위 강함 + 덜 흔들림 = ① ≤ 30 그리고 ③ ≤ 30
  절대 기준(덧붙임 2, 24시간 창에서만):
    A2 = ① > 0 그리고 ③ ≤ 5%      B2 = ① > 0 그리고 ③ ≥ 15%      C2 = ① < −10% 그리고 ③ ≤ 5%
    D 받아냄 = ① < −10% 인데 ② ≥ 0 이고 ③ ≤ 5%
  그 뒤 1·6·24시간: +3%·+5% 오른 적(고가), −3%·−5% 내린 적(저가), 끝 가격 변화. 전체 칸과 나란히.
    이어서 켜진 칸은 첫 칸만 센 값(묶음)도 적는다. 칸 수, 종목·날 수, 달마다 '끝 가격 변화(6시간)가 전체보다 높았나' 가 한 해 전체와 같은 쪽인 달 수.
    참고: 켜진 칸에서 사서 6시간 뒤 판 손익(수수료 0.10% + 호가 한 칸).
  단계:
    [재현] 고문이 12/03 ~ 07 녹화분에서 방향을 정해 둔 것. R9: A 뒤 6시간에 −3% 내린 적 < 전체, 끝 가격 변화 > 전체. R10: B 뒤 6시간 끝 가격 변화 < 전체.
           R11: ±5% 사건이 시작되기 전 24시간의 가격 위치(창 안 0 ~ 1)가 급등 전 < 급락 전.
           견줄 12월 값: A 뒤 1시간 +3% 10.8% / −3% 2.1%, 뒤 6시간 끝 +1.35%(전체 +0.18%, 종목·날 13). B 뒤 6시간 끝 −1.67%.
    [탐색] ① ~ ⑩ 을 ±5%·±10% 사건이 시작되기 전에 본 표(앞 절반 / 뒤 절반).
[정함 — 쓰기 세션이 더한 것, 2026-12-09, 계산 전]
  · 사건의 시작은 accum_1y.starts 와 같다(직전 15분 저점 대비 +X 에 처음 닿은 분. 오르기 시작한 분이 아니라 닿은 분이다). 사건 전 표의 창은 시작 15 ~ 29분 앞에서 끝난다.
  · A·B·C 는 3 × 3 표(① 이 ≤ 30 / 가운데 / ≥ 70) × (③ 이 ≤ 30 / 가운데 / ≥ 70)의 세 칸이다. 나머지 여섯 칸도 함께 적는다[탐색] —
    덜 흔들리는 것만으로 생기는 차이와 ① 이 더하는 차이를 가르기 위해서다(제3세션 요청).
  · 뒤 6시간에 +3% 와 −3% 가운데 어느 쪽에 먼저 닿았는지도 적는다(15분 칸으로 본다. 같은 칸이면 '같이').
  · 끝 가격 변화의 차이는 '같은 날의 전체 평균과의 차이' 를 날마다 내어 평균 ± 1.96 × 표준오차로 적는다.
  · 종목·달마다 24시간 ① 이 0 을 넘는 칸의 비율(덧붙임 3)은 분포로 줄여 적는다.
  훑는 칸: 상태 (9 + 4) × 창 4(절대 기준은 1) × 뒤 3 × 5가지, 사건 전 10 × 4 × 폭 2 × (급등·급락). 표만 남긴다(체결 원자료·가공자료는 넣지 않는다).
사용: long_window_1y.py orders DATA OUT    주문 금액 분포와 큰 주문의 분 단위 금액 → OUT/big_min.npz (OUT/ticks_min.npz 는 accum_ticks_1y.py minute 가 만든다)
      long_window_1y.py run DATA OUT [창 이름들]   → OUT/long_window_1y.md. 창 이름을 주면(예: 7일,14일) 그 창만 보고 파일 이름 끝에 붙인다"""
import io
import json
import math
import sys
import zipfile
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as swv

sys.path.insert(0, str(Path(__file__).parent))
from accum_ticks_1y import SPLIT, day_iso, mi, needed_days, rolling_ext, sample_days, trailing_quantiles  # noqa: E402

BLK = 15
PER_DAY = 1440 // BLK
ALL_WINDOWS = (("6시간", 24), ("24시간", 96), ("72시간", 288), ("7일", 672), ("14일", 1344))
WINDOWS = ALL_WINDOWS[:4]                                 # 고문 판정 12/09 ⑦ 의 네 창. run 의 넷째 인자로 바꿀 수 있다(예: 7일,14일 — 판정 12/09 ⑧ 순서 가)
HORIZONS = (("1시간", 4), ("6시간", 24), ("24시간", 96))
MEAS = (("net", "① 순매수 비율"), ("ret", "② 가격 변화"), ("rng", "③ 움직인 폭"), ("absorb", "④ 받아냄"), ("dn_eff", "⑤ 하락 효율"), ("up_eff", "⑥ 상승 효율"),
        ("low_rise", "⑦ 저점 상승"), ("rel", "⑧ 상대강도(BTC 대비)"), ("big", "⑨ 큰 주문 차이"), ("val_rng", "⑩ 거래대금 ÷ 움직인 폭"))
NET_T = ("매도 우위 강함", "가운데", "매도 우위 약함")
RNG_T = ("덜 흔들림", "가운데", "많이 흔들림")
ABS = (("A2", "① > 0 · ③ ≤ 5%"), ("B2", "① > 0 · ③ ≥ 15%"), ("C2", "① < −10% · ③ ≤ 5%"), ("D", "① < −10% · ② ≥ 0 · ③ ≤ 5%"))
TRAIL_DAYS, BIG_Q, MIN_ORDERS = 30, 0.95, 5000
EDGES = np.linspace(2.0, 12.0, 401)                       # 주문 금액(원)의 log10 칸
TICKS = ((2000000, 1000.0), (1000000, 1000.0), (500000, 500.0), (100000, 100.0), (50000, 50.0), (10000, 10.0), (5000, 5.0), (1000, 1.0), (100, 1.0),
         (10, 0.1), (1, 0.01), (0.1, 0.001), (0.01, 0.0001), (0.001, 0.00001), (0.0001, 0.000001), (0.0, 0.0000001))


def tick_of(p):
    p = np.asarray(p, dtype=float)
    out = np.full(p.shape, np.nan)
    for lo, t in reversed(TICKS):
        out = np.where(p >= lo, t, out)
    return out


def order_values(ts, seq, side, val):
    """체결(시각 ms, 순번, 방향(참 = 매수 주도), 금액) → 주문마다 (분, 방향, 금액). 한 주문 = 시각과 방향이 같고 순번이 이어진 체결들."""
    o = np.lexsort((seq, ts))
    ts, seq, side, val = ts[o], seq[o], side[o], val[o]
    new = np.ones(len(ts), dtype=bool)
    new[1:] = (ts[1:] != ts[:-1]) | (side[1:] != side[:-1]) | (seq[1:] != seq[:-1] + 1)
    gid = np.cumsum(new) - 1
    return ts[new] // 60000, side[new], np.bincount(gid, weights=val)


def big_threshold(hist, d, days=TRAIL_DAYS):
    """날 d 의 큰 주문 문턱(원) = 앞 days 일(그날 제외) 주문 금액의 상위 5% 선. 주문이 MIN_ORDERS 보다 적으면 nan."""
    h = hist[max(0, d - days):d].sum(0)
    n = h.sum()
    if n < MIN_ORDERS:
        return float("nan")
    k = int(np.searchsorted(np.cumsum(h), BIG_Q * n))
    return float(10 ** EDGES[min(k + 1, len(EDGES) - 1)])


def _read(path):
    import pandas as pd
    with zipfile.ZipFile(path) as zz:
        df = pd.read_csv(io.BytesIO(zz.read(zz.namelist()[0])), usecols=["seq", "timestamp", "volume", "price", "ask_bid"])
    return (df["timestamp"].to_numpy().astype(np.int64), df["seq"].to_numpy().astype(np.int64), (df["ask_bid"].to_numpy() == "BID"),
            df["volume"].to_numpy().astype(float) * df["price"].to_numpy().astype(float))


def _hist_job(path):
    try:
        _m, _s, v = order_values(*_read(path))
    except Exception:
        return None
    return np.histogram(np.log10(np.maximum(v, 1.0)), bins=EDGES)[0].astype(np.uint32)


def _big_job(job):
    path, day0, thr = job
    try:
        mn, side, v = order_values(*_read(path))
    except Exception:
        return None
    mn = mn - day0 * 1440
    ok = (mn >= 0) & (mn < 1440) & (v >= thr)
    return (np.bincount(mn[ok & side], weights=v[ok & side], minlength=1440).astype(np.float32), np.bincount(mn[ok & ~side], weights=v[ok & ~side], minlength=1440).astype(np.float32))


def step_orders(DATA, OUT):
    from multiprocessing import Pool
    z = np.load(OUT / "ticks_min.npz")
    coins, d0, have = [str(c) for c in z["coins"]], int(z["day0"]), z["have"]
    nd = have.shape[1]
    path = lambda k, dd: str(DATA / "uptrade" / ("%s_%s.zip" % (coins[k], day_iso(d0 + dd).replace("-", ""))))
    where = [(k, dd) for k in range(len(coins)) for dd in range(nd) if have[k, dd]]
    hist = np.zeros((len(coins), nd, len(EDGES) - 1), dtype=np.uint32)
    with Pool(4) as pool:
        for n, ((k, dd), h) in enumerate(zip(where, pool.imap(_hist_job, [path(k, dd) for k, dd in where], chunksize=32))):
            if h is not None:
                hist[k, dd] = h
            if n % 4000 == 0:
                print("  분포 %d / %d" % (n, len(where)), flush=True)
    thr = np.full((len(coins), nd), np.nan)
    for k in range(len(coins)):
        for dd in range(nd):
            if have[k, dd]:
                thr[k, dd] = big_threshold(hist[k], dd)
    jobs = [(path(k, dd), d0 + dd, thr[k, dd]) for k, dd in where if np.isfinite(thr[k, dd])]
    wh2 = [(k, dd) for k, dd in where if np.isfinite(thr[k, dd])]
    bigb = np.zeros((len(coins), nd * 1440), dtype=np.float32)
    bigs = np.zeros((len(coins), nd * 1440), dtype=np.float32)
    with Pool(4) as pool:
        for n, ((k, dd), r) in enumerate(zip(wh2, pool.imap(_big_job, jobs, chunksize=32))):
            if r is not None:
                bigb[k, dd * 1440:(dd + 1) * 1440], bigs[k, dd * 1440:(dd + 1) * 1440] = r
            if n % 4000 == 0:
                print("  큰 주문 %d / %d" % (n, len(jobs)), flush=True)
    np.savez(OUT / "big_min.npz", bigb=bigb, bigs=bigs, thr=thr)
    print("문턱이 있는 종목·날 %d / %d, 문턱의 중앙값 %.0f만 원" % (len(jobs), len(where), np.nanmedian(thr) / 1e4))


# ---------------------------------------------------------------- 15분 칸의 지표와 그 뒤
def frame(C, H, L, B, S, bigB, bigS, valid, Cbtc):
    """분 배열(0분 = 어느 UTC 날의 00:00) → 15분 칸 q(판단 시각 = 분 15q)마다. → dict[(이름, 창)] 과 그 뒤(up3·up5·dn3·dn5·end·first[뒤]), P."""
    nb = len(C) // BLK
    r = lambda a: np.asarray(a[:nb * BLK], dtype=float).reshape(nb, BLK)
    C = np.asarray(C, dtype=float)
    with np.errstate(all="ignore"):
        r1 = np.concatenate(([0.0], C[1:] / C[:-1] - 1))
    r1 = np.nan_to_num(r1)
    with np.errstate(all="ignore"):
        Hb, Lb, Cb = np.nanmax(r(H), axis=1), np.nanmin(r(L), axis=1), r(C)[:, -1]
    cum = lambda a: np.concatenate(([0.0], np.cumsum(a)))
    cB, cS, cV = cum(np.nan_to_num(r(B)).sum(1)), cum(np.nan_to_num(r(S)).sum(1)), cum(r(valid).sum(1))
    cbB, cbS = cum(np.nan_to_num(r(bigB)).sum(1)), cum(np.nan_to_num(r(bigS)).sum(1))
    cUp, cDn = cum(np.maximum(r(r1), 0).sum(1)), cum(np.maximum(-r(r1), 0).sum(1))
    cC = cum(np.nan_to_num(r(C)).sum(1))
    q = np.arange(nb + 1)
    P = np.concatenate(([np.nan], Cb))
    Pb = np.concatenate(([np.nan], np.asarray(Cbtc[:nb * BLK], dtype=float).reshape(nb, BLK)[:, -1]))
    out = {"P": P}
    lag = lambda a, n: np.concatenate((np.full(n, np.nan), a[:-n])) if len(a) > n else np.full(len(a), np.nan)
    for wn, n in WINDOWS:
        a = np.maximum(q - n, 0)
        ok = (q >= n) & ((cV[q] - cV[a]) == n * BLK)
        b, s = cB[q] - cB[a], cS[q] - cS[a]
        hi = np.concatenate(([np.nan], rolling_ext(Hb, n, True)))
        lo = np.concatenate(([np.nan], rolling_ext(Lb, n, False)))
        half = n // 2
        lo2 = np.concatenate(([np.nan], rolling_ext(Lb, half, False)))             # 뒤 절반(칸 q − half … q − 1)의 최저
        lo1 = lag(lo2, half)                                                       # 앞 절반
        mean = (cC[q] - cC[a]) / (n * BLK)
        bb, bs = cbB[q] - cbB[a], cbS[q] - cbS[a]
        with np.errstate(all="ignore"):
            net = np.where(ok & (b + s > 0), (b - s) / (b + s), np.nan)
            ret = np.where(ok, P / lag(P, n) - 1, np.nan)
            rng = np.where(ok & (mean > 0), (hi - lo) / mean, np.nan)
            out[("net", wn)], out[("ret", wn)], out[("rng", wn)] = net, ret, rng
            out[("pos", wn)] = np.where(ok & (hi > lo), (P - lo) / (hi - lo), np.nan)
            out[("dn_eff", wn)] = np.where(ok & (s > 0), (cDn[q] - cDn[a]) / s, np.nan)
            out[("up_eff", wn)] = np.where(ok & (b > 0), (cUp[q] - cUp[a]) / b, np.nan)
            out[("low_rise", wn)] = np.where(ok, lo2 / lo1 - 1, np.nan)
            out[("rel", wn)] = ret - (Pb / lag(Pb, n) - 1)
            out[("big", wn)] = np.where(ok & (bb + bs > 0), (bb - bs) / (bb + bs), np.nan)
            out[("val_rng", wn)] = np.where(ok & (rng > 0), (b + s) / rng, np.nan)
    for hn, n in HORIZONS:
        k = nb - n + 1                                                             # 뒤가 다 있는 칸 q = 0 … nb − n
        up3, up5, dn3, dn5, end, first = (np.full(nb + 1, np.nan) for _ in range(6))
        if k > 0:
            WH, WL, p = swv(Hb, n), swv(Lb, n), P[:k][:, None]
            with np.errstate(invalid="ignore"):
                u3, d3 = WH >= 1.03 * p, WL <= 0.97 * p
                up3[:k], dn3[:k] = u3.any(1), d3.any(1)
                up5[:k], dn5[:k] = (WH >= 1.05 * p).any(1), (WL <= 0.95 * p).any(1)
            iu, idn = np.where(u3.any(1), u3.argmax(1), 10 ** 6), np.where(d3.any(1), d3.argmax(1), 10 ** 6)
            first[:k] = np.where(iu < idn, 1.0, np.where(idn < iu, -1.0, np.where(iu < 10 ** 6, 0.0, np.nan)))   # +1 오름 먼저, −1 내림 먼저, 0 같은 칸, nan 둘 다 없음
            end[:k] = Cb[n - 1:] / P[:k] - 1
            bad = ~np.isfinite(P[:k])
            for arr in (up3, up5, dn3, dn5, end, first):
                arr[:k][bad] = np.nan
        out[("up3", hn)], out[("up5", hn)], out[("dn3", hn)], out[("dn5", hn)], out[("end", hn)], out[("first", hn)] = up3, up5, dn3, dn5, end, first
    return out


def tercile(x):
    """칸 값 → (그 종목의 앞 30일 문턱으로 나눈 묶음 0·1·2, 쓸 수 있는 칸). 문턱은 30번째·70번째."""
    lo, hi = trailing_quantiles(x[:-1], PER_DAY, TRAIL_DAYS)
    lo, hi = np.append(lo, np.nan), np.append(hi, np.nan)
    ok = np.isfinite(x) & np.isfinite(lo) & np.isfinite(hi)
    with np.errstate(invalid="ignore"):
        t = np.where(x <= lo, 0, np.where(x >= hi, 2, 1))
    return np.where(ok, t, -1), ok


def first_cells(mask):
    """이어서 켜진 칸들의 첫 칸만 참. → (첫 칸, 묶음마다의 길이)"""
    m = np.asarray(mask, dtype=bool)
    start = m & ~np.concatenate(([False], m[:-1]))
    idx = np.flatnonzero(np.diff(np.concatenate(([0], m.astype(np.int8), [0]))))
    return start, (idx[1::2] - idx[0::2])


def trailing_pct(x, q, n=TRAIL_DAYS * PER_DAY):
    """칸 q 의 값이 그 앞 n 칸(그 칸 제외) 값 가운데 몇 번째 백분위인가. 값이 n 의 3분의 1 보다 적으면 nan."""
    v = x[q]
    if not np.isfinite(v):
        return float("nan")
    seg = x[max(0, q - n):q]
    seg = seg[np.isfinite(seg)]
    if len(seg) < n // 3:
        return float("nan")
    return 100.0 * float((seg <= v).sum()) / len(seg)


# ---------------------------------------------------------------- 분석
def pct(v, d=2):
    return "-" if v is None or not np.isfinite(v) else ("%+." + str(d) + "f%%") % (100 * v)


class Acc:
    """한 상태의 그 뒤를 모은다."""
    F = ("up3", "up5", "dn3", "dn5", "end")

    def __init__(self):
        self.n = {h: 0 for h, _ in HORIZONS}
        self.s = {(f, h): 0.0 for f in self.F for h, _ in HORIZONS}
        self.cd, self.first, self.pnl, self.month, self.day = set(), [0, 0, 0, 0], [0.0, 0], {}, {}

    def add(self, fr, m, k, qday, cost, base_day):
        for h, _n in HORIZONS:
            mm = m & np.isfinite(fr[("end", h)])
            self.n[h] += int(mm.sum())
            for f in self.F:
                self.s[(f, h)] += float(np.nansum(fr[(f, h)][mm]))
        mm = m & np.isfinite(fr[("end", "6시간")])
        if not mm.any():
            return
        self.cd.update((k, int(d)) for d in np.unique(qday[mm]))
        f6 = fr[("first", "6시간")][mm]
        self.first[0] += int((f6 == 1).sum()); self.first[1] += int((f6 == -1).sum()); self.first[2] += int((f6 == 0).sum()); self.first[3] += int(np.isnan(f6).sum())
        e = fr[("end", "6시간")][mm]
        self.pnl[0] += float((e - cost[mm]).sum()); self.pnl[1] += int(mm.sum())
        for d in np.unique(qday[mm]):
            sel = mm & (qday == d)
            x = self.day.setdefault(int(d), [0.0, 0])
            x[0] += float(fr[("end", "6시간")][sel].sum()); x[1] += int(sel.sum())

    def row(self, name, alln):
        c = lambda f, h: "%.1f%%" % (100 * self.s[(f, h)] / self.n[h]) if self.n[h] else "-"
        cells = ["%s / %s / %s" % (c("up3", h), c("dn3", h), pct(self.s[("end", h)] / self.n[h]) if self.n[h] else "-") for h, _ in HORIZONS]
        return "| %s | %s | %s | %s |" % (name, format(self.n["6시간"], ","), format(len(self.cd), ","), " | ".join(cells))


def step_run(DATA, OUT, names=None):
    global WINDOWS
    from accum_1y import starts
    if names:
        WINDOWS = tuple(w for w in ALL_WINDOWS if w[0] in names)
    has24 = any(w[0] == "24시간" for w in WINDOWS)
    z, zb, u = np.load(OUT / "ticks_min.npz"), np.load(OUT / "big_min.npz"), np.load(DATA / "grid_up.npz")
    coins, d0 = [str(c) for c in z["coins"]], int(z["day0"])
    BUY, SELL, HAVE, BIGB, BIGS = z["buy"], z["sell"], z["have"], zb["bigb"], zb["bigs"]
    ucoins, T0 = [str(c) for c in u["coins"]], int(u["t0"])
    UC, UH, UL, UTR = u["C"], u["H"], u["L"], u["TR"]
    bk = json.loads((DATA / "baskets.json").read_text(encoding="utf-8"))
    samp = sample_days(bk)
    off = d0 * 1440 - T0
    nmin = min(BUY.shape[1], UC.shape[1] - off)
    nb = nmin // BLK
    qday = (np.arange(nb + 1) * BLK) // 1440 + d0
    qmon = np.array([day_iso(d)[:7] for d in qday])
    half = (np.arange(nb + 1) >= (mi(SPLIT) - d0 * 1440) // BLK).astype(int)
    Cbtc = UC[ucoins.index("KRW-BTC"), off:off + nmin]
    S9 = {(w, i, j): Acc() for w, _ in WINDOWS for i in range(3) for j in range(3)}
    S9F = {(w, i, j): Acc() for w, _ in WINDOWS for i in range(3) for j in range(3)}       # 묶음의 첫 칸
    DUR = {(w, i, j): [] for w, _ in WINDOWS for i in range(3) for j in range(3)}
    ALL = {w: Acc() for w, _ in WINDOWS}
    SA, SAF, DURA = {a: Acc() for a, _ in ABS}, {a: Acc() for a, _ in ABS}, {a: [] for a, _ in ABS}
    ALLD = {w: {} for w, _ in WINDOWS}                                                       # 날 → [끝 합, 수] (전체)
    MON = {}                                                                                 # (창, i, j 또는 절대 이름, 달) → [상태 끝 합, 수, 전체 끝 합, 수]
    EVP = {(x, up, hf): {(m, w): [] for m, _ in MEAS for w, _ in WINDOWS} for x in (0.05, 0.10) for up in (True, False) for hf in (0, 1)}
    R11 = {(up, hf): [] for up in (True, False) for hf in (0, 1)}
    NPOS = []                                                                                # 종목·달마다 24시간 ① > 0 인 칸의 비율
    for k, m in enumerate(coins):
        ku = ucoins.index(m)
        C, H, L = UC[ku, off:off + nmin], UH[ku, off:off + nmin], UL[ku, off:off + nmin]
        fr = frame(C, H, L, BUY[k, :nmin], SELL[k, :nmin], BIGB[k, :nmin], BIGS[k, :nmin], np.repeat(HAVE[k], 1440)[:nmin], Cbtc)
        in_s = np.isin(qday, np.fromiter(samp.get(m, ()), dtype=np.int64))
        with np.errstate(all="ignore"):
            cost = 0.001 + tick_of(fr["P"]) / fr["P"]
        for wn, _n in WINDOWS:
            tn, okn = tercile(fr[("net", wn)])
            tr_, okr = tercile(fr[("rng", wn)])
            ok = in_s & okn & okr
            fr[("absorb", wn)] = np.where(okn & np.isfinite(fr[("ret", wn)]), ((tn == 0) & (fr[("ret", wn)] >= 0)).astype(float), np.nan)
            ALL[wn].add(fr, ok, k, qday, cost, None)
            e6 = fr[("end", "6시간")]
            okd = ok & np.isfinite(e6)
            for d in np.unique(qday[okd]):
                sel = okd & (qday == d)
                x = ALLD[wn].setdefault(int(d), [0.0, 0])
                x[0] += float(e6[sel].sum()); x[1] += int(sel.sum())
            for mo in np.unique(qmon[okd]):
                sel = okd & (qmon == mo)
                tot = (float(e6[sel].sum()), int(sel.sum()))
                for i in range(3):
                    for j in range(3):
                        mm = sel & (tn == i) & (tr_ == j)
                        x = MON.setdefault((wn, i, j, mo), [0.0, 0, 0.0, 0])
                        x[0] += float(e6[mm].sum()); x[1] += int(mm.sum()); x[2] += tot[0]; x[3] += tot[1]
            for i in range(3):
                for j in range(3):
                    mm = ok & (tn == i) & (tr_ == j)
                    S9[(wn, i, j)].add(fr, mm, k, qday, cost, None)
                    st, ln = first_cells(mm)
                    S9F[(wn, i, j)].add(fr, st, k, qday, cost, None)
                    DUR[(wn, i, j)] += ln.tolist()
            if wn == "24시간":
                net, rng, ret = fr[("net", wn)], fr[("rng", wn)], fr[("ret", wn)]
                with np.errstate(invalid="ignore"):
                    ab = {"A2": (net > 0) & (rng <= 0.05), "B2": (net > 0) & (rng >= 0.15), "C2": (net < -0.10) & (rng <= 0.05),
                          "D": (net < -0.10) & (ret >= 0) & (rng <= 0.05)}
                for a, mk in ab.items():
                    mm = ok & mk
                    SA[a].add(fr, mm, k, qday, cost, None)
                    st, ln = first_cells(mm)
                    SAF[a].add(fr, st, k, qday, cost, None)
                    DURA[a] += ln.tolist()
                    for mo in np.unique(qmon[okd]):
                        sel = okd & (qmon == mo)
                        x = MON.setdefault((wn, a, mo), [0.0, 0, 0.0, 0])
                        x[0] += float(e6[sel & mk].sum()); x[1] += int((sel & mk).sum()); x[2] += float(e6[sel].sum()); x[3] += int(sel.sum())
                okp = in_s & np.isfinite(net)
                for mo in np.unique(qmon[okp]):
                    sel = okp & (qmon == mo)
                    if sel.sum() >= PER_DAY * 5:
                        NPOS.append(float((net[sel] > 0).mean()))
        # 사건이 시작되기 전(탐색)과 R11(재현)
        tr1 = UTR[ku, off:off + nmin]
        for x in (0.05, 0.10):
            for up in (True, False):
                for t in starts(C, tr1, x, up):
                    qe = (t - 15) // BLK
                    if not (0 < qe <= nb and in_s[qe]):
                        continue
                    hf = int(half[qe])
                    for mname, _l in MEAS:
                        for wn, _n in WINDOWS:
                            v = trailing_pct(fr[(mname, wn)], qe) if mname != "absorb" else (100.0 * fr[(mname, wn)][qe] if np.isfinite(fr[(mname, wn)][qe]) else float("nan"))
                            if np.isfinite(v):
                                EVP[(x, up, hf)][(mname, wn)].append(v)
                    if x == 0.05 and has24 and np.isfinite(fr[("pos", "24시간")][qe]):
                        R11[(up, hf)].append(float(fr[("pos", "24시간")][qe]))
        if k % 25 == 0:
            print("  종목 %d / %d" % (k + 1, len(coins)), flush=True)
    # ---------------- 글
    def day_diff(acc, wn):
        v = np.array([x[0] / x[1] - ALLD[wn][d][0] / ALLD[wn][d][1] for d, x in acc.day.items() if x[1] >= 4 and d in ALLD[wn]])
        return "%s ± %.2f%%p (%d일)" % (pct(v.mean()), 100 * 1.96 * v.std(ddof=1) / math.sqrt(len(v)), len(v)) if len(v) >= 10 else "-"

    def months(key_prefix):
        rows = [v for kk, v in MON.items() if kk[:len(key_prefix)] == key_prefix and v[1] >= 20 and v[3] > 0]
        if not rows:
            return "-"
        tot = sum(v[0] for v in rows) / sum(v[1] for v in rows) - sum(v[2] for v in rows) / sum(v[3] for v in rows)
        same = sum(1 for v in rows if np.sign(v[0] / v[1] - v[2] / v[3]) == np.sign(tot))
        return "%d / %d" % (same, len(rows))

    def extra(acc, accf, dur, wn, mkey):
        a6 = acc.n["6시간"]
        f = acc.first
        return "| %s | %s | %s | %s | %.0f%% / %.0f%% | %s | %s | %s칸 |" % (
            day_diff(acc, wn), months(mkey), pct(acc.pnl[0] / acc.pnl[1]) if acc.pnl[1] else "-",
            "%.1f%% / %.1f%%" % (100 * acc.s[("up5", "6시간")] / a6, 100 * acc.s[("dn5", "6시간")] / a6) if a6 else "-",
            100 * f[0] / max(1, f[0] + f[1] + f[2]), 100 * f[1] / max(1, f[0] + f[1] + f[2]),
            format(accf.n["6시간"], ","), ("%.1f%% / %.1f%% / %s" % (100 * accf.s[("up3", "6시간")] / accf.n["6시간"], 100 * accf.s[("dn3", "6시간")] / accf.n["6시간"],
                                                                    pct(accf.s[("end", "6시간")] / accf.n["6시간"]))) if accf.n["6시간"] else "-",
            ("%.0f" % np.median(dur)) if dur else "-")

    md = ["## 긴 창 — 업비트 체결 1년치 (고문 판정 12/09 ⑦, 2026-12-09)", "",
          "정의는 고문 판정 12/09 ⑦ 과 덧붙임의 것이고 계산 전에 `long_window_1y.py` 머리에 적었다. 15분 칸, 문턱은 그 종목의 직전 30일. 호가는 없다.",
          "상태가 켜진 모든 칸의 그 뒤를 센 것이다(오르지 않은 경우가 함께 들어 있다). 칸은 서로 겹치므로 따로 선 표본은 종목·날과 묶음 수로 본다.", ""]
    names9 = {(2, 0): "A ", (2, 2): "B ", (0, 0): "C "}
    for wn, _n in WINDOWS:
        md += ["### 창 %s — 상태 뒤 (칸은 +3%% 오른 적 / −3%% 내린 적 / 끝 가격 변화)" % wn, "",
               "| 상태 | 칸 | 종목·날 | 뒤 1시간 | 뒤 6시간 | 뒤 24시간 |", "|---|---|---|---|---|---|", ALL[wn].row("전체", None)]
        for i in (2, 1, 0):
            for j in range(3):
                md.append(S9[(wn, i, j)].row("%s%s + %s" % (names9.get((i, j), ""), NET_T[i], RNG_T[j]), None))
        if wn == "24시간":
            for a, d in ABS:
                md.append(SA[a].row("%s (%s)" % (a, d), None))
        md += ["", "| 상태 | 뒤 6시간 끝: 같은 날 전체와의 차이 | 같은 쪽인 달 | 사서 6시간 뒤 판 손익(비용 뒤) | 뒤 6시간 +5%% / −5%% | +3%% 먼저 / −3%% 먼저 | 묶음 수 | 묶음 첫 칸의 뒤 6시간 | 묶음 길이(중앙) |",
               "|---|---|---|---|---|---|---|---|---|"]
        for i in (2, 1, 0):
            for j in range(3):
                md.append("| %s%s + %s " % (names9.get((i, j), ""), NET_T[i], RNG_T[j]) + extra(S9[(wn, i, j)], S9F[(wn, i, j)], DUR[(wn, i, j)], wn, (wn, i, j)))
        if wn == "24시간":
            for a, _d in ABS:
                md.append("| %s " % a + extra(SA[a], SAF[a], DURA[a], wn, (wn, a)))
        md.append("")
    md = [x.replace("%%", "%") for x in md]
    # R11 과 사건 전 표
    if has24:
        md += ["### [재현] R11 — ±5% 사건이 시작되기 전 24시간의 가격 위치 (0 = 창의 맨 아래, 1 = 맨 위. 앞 절반 / 뒤 절반)", "",
               "| | 건수 | 가격 위치 평균 |", "|---|---|---|"]
        for up, nm in ((True, "+5% 급등 전"), (False, "−5% 급락 전")):
            a, b = R11[(up, 0)], R11[(up, 1)]
            md.append("| %s | %d / %d | %.2f / %.2f |" % (nm, len(a), len(b), np.mean(a) if a else float("nan"), np.mean(b) if b else float("nan")))
        md.append("")
    for x in (0.05, 0.10):
        md += ["### [탐색] ±%d%% 사건이 시작되기 전 — 재는 것 10가지의 백분위(그 종목의 직전 30일 안에서, 50 = 평소. ④ 는 켜진 비율 %%). 칸은 앞 절반 / 뒤 절반" % round(100 * x), "",
               "건수: 급등 %d / %d, 급락 %d / %d" % (len(EVP[(x, True, 0)][("ret", WINDOWS[0][0])]), len(EVP[(x, True, 1)][("ret", WINDOWS[0][0])]),
                                               len(EVP[(x, False, 0)][("ret", WINDOWS[0][0])]), len(EVP[(x, False, 1)][("ret", WINDOWS[0][0])])), "",
               "| 재는 것 | 창 | 급등 전 | 급락 전 | 급등 − 급락 |", "|---|---|---|---|---|"]
        mean = lambda v: float(np.mean(v)) if len(v) else float("nan")
        for mname, lab in MEAS:
            for wn, _n in WINDOWS:
                a1, a2 = mean(EVP[(x, True, 0)][(mname, wn)]), mean(EVP[(x, True, 1)][(mname, wn)])
                d1, d2 = mean(EVP[(x, False, 0)][(mname, wn)]), mean(EVP[(x, False, 1)][(mname, wn)])
                md.append("| %s | %s | %.0f / %.0f | %.0f / %.0f | %+.0f / %+.0f |" % (lab, wn, a1, a2, d1, d2, a1 - d1, a2 - d2))
        md.append("")
    NP = np.array(NPOS)
    if len(NP):
        md += ["### 24시간 순매수 비율이 0 을 넘는 칸의 비율 (종목·달 %d개)" % len(NP), "",
               "- 중앙값 %.0f%%, 4분위 %.0f%% ~ %.0f%%. 한 번도 넘지 않은 종목·달 %.0f%%, 절반 넘게 넘은 종목·달 %.0f%%." % (
                   100 * np.median(NP), 100 * np.percentile(NP, 25), 100 * np.percentile(NP, 75), 100 * (NP == 0).mean(), 100 * (NP > 0.5).mean()), ""]
    (OUT / ("long_window_1y.md" if not names else "long_window_1y_%s.md" % "_".join(w[0] for w in WINDOWS))).write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    step, DATA, OUT = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    if step == "orders":
        step_orders(DATA, OUT)
    else:
        step_run(DATA, OUT, sys.argv[4].split(",") if len(sys.argv) > 4 else None)
