# -*- coding: utf-8 -*-
"""판단 시점마다 지표를 계산한다 — 고문 판정 2026-12-04 ① 4번. 판단 시점(분 d)이 닫힌 때까지 확정된 값만 쓴다.
결과: OUT/features.npz (F: 행 × 지표, float32, 행 순서 = labels.npz), OUT/features.md (지표 목록과 개수).

공통 [정함]
  - 1·5·15분 지표는 시계에 맞춘 봉(업비트 봉과 같은 경계)으로 계산하고, d 에서는 d 까지 '끝난' 마지막 봉의 값을 쓴다(15분봉은 최대 14분 묵은 값).
  - 지수이동평균은 처음 값에서 시작하는 재귀식(scipy lfilter). 와일더 평활 = 지수이동평균(α = 1/n).
  - 거래대금은 업비트 원 거래대금(acc_trade_price). VWAP 의 거래량 = 거래대금 ÷ 대표가((고+저+종)/3).
  - 시장·해외 지표는 같은 분 d 의 다른 종목 값을 쓴다(그 분이 닫혔을 때 이미 알 수 있다).
  - 바이낸스 선물 metrics(5분 간격)는 기록 시각이 d − 5분 이하인 마지막 줄(늦게 공개될 수 있어 한 칸 늦춘다). 펀딩비는 d 이전 마지막 정산값.
  - 업비트 틱은 d 분이 끝나는 시각(밀리초) 이전의 체결만.
  - 값을 낼 수 없으면 비워 둔다(nan). 바이낸스에 없는 종목, 선물이 없는 종목, 틱 파일이 없는 날이 그렇다.
  - 바이낸스 자료 품질 [정함, 지표와 답의 관계를 보기 전에]: 같은 이름의 다른 코인이거나 바이낸스 거래가 멈춘 경우를 빼려고,
    연구 기간 김프(매시 표본) 중앙값이 ±3% 를 넘는 종목은 바이낸스 지표를 쓰지 않는다. 행마다 바이낸스에 최근 5분 안의 거래가 없거나
    김프가 ±20% 를 넘으면 그 행의 바이낸스 지표를 비운다. 선물 지표는 그 종목의 첫 사건 날 선물 1분봉과 업비트 가격 차 중앙값이 ±3% 안인
    종목에만 쓴다(fetch.py futcheck — 선물만 있고 현물 짝이 없는 종목이 많아서 선물 가격으로 따로 확인한다).
  - 1분 범위의 평소 값(bar_norm 의 분모)은 거래가 있었던 분만으로 잡는다(거래가 드문 종목은 무거래 분의 범위 0 이 중앙값을 0 으로 만든다).
  - 과거 기록이 없어 낼 수 없는 것: 업비트 유의·주의 표시(2026-11-26 부터만 기록), 호가(녹화분만) → 이번 계산에서 빠진다.
사용: features.py DATA OUT"""
import datetime as dt
import io
import json
import math
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view as swv
from scipy.signal import lfilter

DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2])
UTC = dt.timezone.utc
z = np.load(DATA / "grid_up.npz")
O, H, L, C, V, TR = z["O"], z["H"], z["L"], z["C"], z["V"], z["TR"]
coins, T0 = [str(c) for c in z["coins"]], int(z["t0"])
NC, N = C.shape
KI = {m: i for i, m in enumerate(coins)}
bn = np.load(DATA / "grid_bn.npz")
BC, BQV, BTB, BTR = bn["C"], bn["QV"], bn["TB"], bn["TR"]
lab = np.load(OUT / "labels.npz")
EV = lab["ev"]
evi, J, D = lab["evi"].astype(np.int64), lab["j"].astype(np.int64), lab["d"].astype(np.int64)
NR = len(D)
RK = EV[evi, 0].astype(np.int64)                     # 행의 종목
RT0 = EV[evi, 1].astype(np.int64)                    # 행의 사건 시작
bk = json.loads((DATA / "baskets.json").read_text(encoding="utf-8"))
listing = json.loads((DATA / "listing.json").read_text(encoding="utf-8"))
fmap = json.loads((DATA / "futures_map.json").read_text(encoding="utf-8")) if (DATA / "futures_map.json").exists() else {}
mi = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() // 60)
F, REG = {}, []
log = lambda s: print(s, flush=True)


def put(name, group, desc, idx, val):
    if name not in F:
        F[name] = np.full(NR, np.nan, dtype=np.float32)
        REG.append((name, group, desc))
    F[name][idx] = val


def first_valid(x):
    f = np.where(np.isfinite(x))[0]
    return f[0] if len(f) else None


def ema(x, n=None, a=None):
    a = a if a is not None else 2.0 / (n + 1)
    y = np.full(len(x), np.nan)
    f = first_valid(x)
    if f is None:
        return y
    xx = np.nan_to_num(x[f:], nan=0.0)
    y[f:] = lfilter([a], [1, -(1 - a)], xx, zi=[(1 - a) * xx[0]])[0]
    return y


def roll(x, n, fn):
    out = np.full(len(x), np.nan)
    if len(x) >= n:
        out[n - 1:] = fn(swv(x, n), axis=1)
    return out


def shift(x, n):
    out = np.full(len(x), np.nan)
    if n < len(x):
        out[n:] = x[:-n]
    return out


def run_len(a):
    a = np.asarray(a, dtype=bool)
    ar = np.arange(len(a))
    lf = np.where(~a, ar, -1)
    np.maximum.accumulate(lf, out=lf)
    r = ar - lf
    r[~a] = 0
    return r


def sdiv(a, b):
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(b != 0, a / b, np.nan)


def wmax(x, ends, n):
    return np.array([np.nanmax(x[e - n + 1:e + 1]) if e - n + 1 >= 0 else np.nan for e in ends])


def wmin(x, ends, n):
    return np.array([np.nanmin(x[e - n + 1:e + 1]) if e - n + 1 >= 0 else np.nan for e in ends])


def bars(k, tf):
    nb = N // tf
    sl = slice(0, nb * tf)
    if tf == 1:
        return O[k].copy(), H[k].copy(), L[k].copy(), C[k].copy(), V[k].copy()
    o = O[k, sl].reshape(nb, tf)[:, 0]
    h = H[k, sl].reshape(nb, tf).max(1)
    l = L[k, sl].reshape(nb, tf).min(1)
    c = C[k, sl].reshape(nb, tf)[:, -1]
    v = V[k, sl].reshape(nb, tf).sum(1)
    return o, h, l, c, v


IND = [("rsi14", "RSI(14)"), ("rsi6", "RSI(6)"), ("stoch_k", "스토캐스틱 %K(14)"), ("stoch_d", "스토캐스틱 %D(14,3)"), ("cci20", "CCI(20)"),
       ("roc1", "1봉 수익"), ("roc3", "3봉 수익"), ("roc6", "6봉 수익"), ("roc12", "12봉 수익"), ("mfi14", "MFI(14)"),
       ("macd", "MACD(12,26) ÷ 종가"), ("macd_sig", "MACD 신호선(9) ÷ 종가"), ("macd_hist", "MACD 히스토그램 ÷ 종가"),
       ("d_ema9", "종가 ÷ EMA9 − 1"), ("d_ema21", "종가 ÷ EMA21 − 1"), ("d_ema50", "종가 ÷ EMA50 − 1"), ("d_sma20", "종가 ÷ SMA20 − 1"),
       ("adx14", "ADX(14)"), ("di_diff", "+DI − −DI (14)"), ("aroon_up", "Aroon 위(25)"), ("aroon_dn", "Aroon 아래(25)"),
       ("atr_p", "ATR(14) ÷ 종가"), ("bb_pctb", "볼린저 %B(20,2)"), ("bb_width", "볼린저 폭 ÷ 중심(20,2)"), ("keltner", "(종가 − EMA20) ÷ 2·ATR"),
       ("ret_std20", "1봉 수익 표준편차(20)"), ("vol_ratio", "거래대금 ÷ 직전 20봉 평균"), ("vol_z", "log 거래대금 z(직전 20봉)"),
       ("obv_slope", "OBV 20봉 변화 ÷ 20봉 거래대금"), ("cmf20", "CMF(20)"), ("body", "몸통 ÷ 범위(부호)"), ("uwick", "윗꼬리 ÷ 범위"),
       ("lwick", "아랫꼬리 ÷ 범위"), ("bar_ret", "봉 수익(시가→종가)"), ("bar_range", "(고 − 저) ÷ 저"), ("ha_dir", "하이킨아시 방향(+1/−1)"),
       ("ha_run", "하이킨아시 같은 방향 연속(부호)"), ("td_buy", "TD 매수 셋업 연속(종가 < 4봉 전, 최대 13)"), ("td_sell", "TD 매도 셋업 연속(종가 > 4봉 전, 최대 13)")]


def indicators(o, h, l, c, v):
    out = {}
    pc = shift(c, 1)
    d1 = c - pc
    for n in (14, 6):
        g = ema(np.where(np.isfinite(d1), np.maximum(d1, 0), np.nan), a=1.0 / n)
        s = ema(np.where(np.isfinite(d1), np.maximum(-d1, 0), np.nan), a=1.0 / n)
        with np.errstate(invalid="ignore", divide="ignore"):
            out["rsi%d" % n] = np.where(s > 0, 100 - 100 / (1 + g / s), np.where(g > 0, 100.0, 50.0))
    hh, ll = roll(h, 14, np.max), roll(l, 14, np.min)
    k_ = sdiv(c - ll, hh - ll) * 100
    out["stoch_k"], out["stoch_d"] = k_, roll(k_, 3, np.mean)
    tp = (h + l + c) / 3
    sma_tp = roll(tp, 20, np.mean)
    mad = np.full(len(tp), np.nan)
    if len(tp) >= 20:
        w = swv(tp, 20)
        mad[19:] = np.abs(w - w.mean(1, keepdims=True)).mean(1)
    out["cci20"] = sdiv(tp - sma_tp, 0.015 * mad)
    for n in (1, 3, 6, 12):
        out["roc%d" % n] = sdiv(c, shift(c, n)) - 1
    up = (tp > shift(tp, 1)).astype(float)
    dn = (tp < shift(tp, 1)).astype(float)
    pos, neg = roll(v * up, 14, np.sum), roll(v * dn, 14, np.sum)
    with np.errstate(invalid="ignore", divide="ignore"):
        out["mfi14"] = np.where(neg > 0, 100 - 100 / (1 + pos / neg), np.where(pos > 0, 100.0, 50.0))
    macd = ema(c, 12) - ema(c, 26)
    sig = ema(macd, 9)
    out["macd"], out["macd_sig"], out["macd_hist"] = sdiv(macd, c), sdiv(sig, c), sdiv(macd - sig, c)
    for n in (9, 21, 50):
        out["d_ema%d" % n] = sdiv(c, ema(c, n)) - 1
    out["d_sma20"] = sdiv(c, roll(c, 20, np.mean)) - 1
    ph, pl = shift(h, 1), shift(l, 1)
    upm, dnm = h - ph, pl - l
    pdm = np.where((upm > dnm) & (upm > 0), upm, 0.0)
    mdm = np.where((dnm > upm) & (dnm > 0), dnm, 0.0)
    tr = np.fmax(h - l, np.fmax(np.abs(h - pc), np.abs(l - pc)))
    atr = ema(tr, a=1 / 14)
    pdi, mdi = 100 * sdiv(ema(pdm, a=1 / 14), atr), 100 * sdiv(ema(mdm, a=1 / 14), atr)
    dx = 100 * sdiv(np.abs(pdi - mdi), pdi + mdi)
    out["adx14"], out["di_diff"] = ema(dx, a=1 / 14), pdi - mdi
    if len(h) >= 26:
        wh, wl = swv(h, 26), swv(l, 26)
        au, ad = np.full(len(h), np.nan), np.full(len(h), np.nan)
        au[25:] = 100 * (wh.argmax(1)) / 25.0           # 25 = 지금이 최고
        ad[25:] = 100 * (wl.argmin(1)) / 25.0
        out["aroon_up"], out["aroon_dn"] = au, ad
    else:
        out["aroon_up"] = out["aroon_dn"] = np.full(len(h), np.nan)
    out["atr_p"] = sdiv(atr, c)
    m20, s20 = roll(c, 20, np.mean), roll(c, 20, np.std)
    out["bb_pctb"], out["bb_width"] = sdiv(c - (m20 - 2 * s20), 4 * s20), sdiv(4 * s20, m20)
    out["keltner"] = sdiv(c - ema(c, 20), 2 * atr)
    r1 = sdiv(c, pc) - 1
    out["ret_std20"] = roll(r1, 20, np.std)
    pv = shift(roll(v, 20, np.mean), 1)
    out["vol_ratio"] = sdiv(v, pv)
    lv = np.log1p(v)
    out["vol_z"] = sdiv(lv - shift(roll(lv, 20, np.mean), 1), shift(roll(lv, 20, np.std), 1))
    obv = np.cumsum(np.nan_to_num(np.sign(d1) * v))
    out["obv_slope"] = sdiv(obv - shift(obv, 20), roll(v, 20, np.sum))
    mfm = sdiv((c - l) - (h - c), h - l)
    out["cmf20"] = sdiv(roll(np.nan_to_num(mfm) * v, 20, np.sum), roll(v, 20, np.sum))
    rng = h - l
    out["body"] = np.where(rng > 0, sdiv(c - o, rng), 0.0)
    out["uwick"] = np.where(rng > 0, sdiv(h - np.fmax(o, c), rng), 0.0)
    out["lwick"] = np.where(rng > 0, sdiv(np.fmin(o, c) - l, rng), 0.0)
    out["bar_ret"], out["bar_range"] = sdiv(c, o) - 1, sdiv(rng, l)
    hac = (o + h + l + c) / 4
    hao = np.full(len(c), np.nan)
    f = first_valid(hac)
    if f is not None:
        x = np.nan_to_num(hac[f:])
        h0 = (o[f] + c[f]) / 2                                   # ha_o[f] = (시가 + 종가) / 2, 그 뒤 ha_o[n] = (ha_o[n−1] + ha_c[n−1]) / 2
        hao[f:] = lfilter([0.5], [1, -0.5], np.concatenate(([h0], x[:-1])), zi=[0.5 * h0])[0]
    hd = np.sign(hac - hao)
    out["ha_dir"] = hd
    out["ha_run"] = run_len(hd > 0) - run_len(hd < 0)
    c4 = shift(c, 4)
    out["td_buy"] = np.minimum(run_len(c < c4), 13)
    out["td_sell"] = np.minimum(run_len(c > c4), 13)
    return out


rows_by_coin = {}
for k in np.unique(RK):
    rows_by_coin[k] = np.where(RK == k)[0]

# ---------------------------------------------------------------- ① 차트 지표 (1·5·15분)
log("① 차트 지표")
for k, idx in rows_by_coin.items():
    d = D[idx]
    for tf in (1, 5, 15):
        ind = indicators(*bars(k, tf))
        b = (d + 1) // tf - 1
        for name, desc in IND:
            put("%s_%dm" % (name, tf), "① 차트", "%s, %d분봉" % (desc, tf), idx, ind[name][b])
log("  지표 %d개" % len(F))

# ---------------------------------------------------------------- ①·② 분 단위 (급락의 생김새, VWAP, 되돌림)
log("② 급락의 생김새")
ar = np.arange(N)
for k, idx in rows_by_coin.items():
    d, t0, j = D[idx], RT0[idx], J[idx]
    c, h, l, v, o = C[k], H[k], L[k], V[k], O[k]
    for n, nm in ((15, "15분"), (60, "1시간"), (240, "4시간"), (1440, "24시간")):
        put("ret_%d" % n, "② 급락", "%s 수익(판단 시점)" % nm, idx, sdiv(c[d], c[d - n]) - 1)
    hi60 = wmax(h, d, 60)
    put("dd_60", "② 급락", "60분 고점 대비", idx, c[d] / hi60 - 1)
    hi24, lo24 = wmax(h, d, 1440), wmin(l, d, 1440)
    put("dd_24h", "② 급락", "24시간 고점 대비", idx, c[d] / hi24 - 1)
    put("pos_24h", "② 급락", "24시간 고저 안 위치(0 = 저점)", idx, sdiv(c[d] - lo24, hi24 - lo24))
    hi7, lo7 = wmax(h, d, 10080), wmin(l, d, 10080)
    put("pos_7d", "② 급락", "7일 고저 안 위치", idx, sdiv(c[d] - lo7, hi7 - lo7))
    w = np.stack([d - 59 + i for i in range(60)], 1)
    put("min_since_hi60", "② 급락", "60분 고점에서 지난 분", idx, 59 - h[w].argmax(1))
    put("min_since_lo60", "② 급락", "60분 저점에서 지난 분", idx, 59 - l[w].argmin(1))
    r1 = sdiv(c, shift(c, 1)) - 1
    w15 = np.stack([d - 14 + i for i in range(15)], 1)
    put("worst1m_15", "② 급락", "최근 15분 중 가장 나쁜 1분 수익", idx, np.nanmin(r1[w15], 1))
    put("n_drop1m_15", "② 급락", "최근 15분 중 −0.5% 이하인 1분 수", idx, (r1[w15] <= -0.005).sum(1))
    pre = t0 - 15
    put("pre_ret_4h", "② 급락", "급락 전 4시간 수익", idx, sdiv(c[pre], c[pre - 240]) - 1)
    put("pre_ret_24h", "② 급락", "급락 전 24시간 수익", idx, sdiv(c[pre], c[pre - 1440]) - 1)
    put("pre_runup_24h", "② 급락", "급락 전 24시간 최고 종가 ÷ 24시간 전 종가 − 1", idx, sdiv(wmax(c, pre, 1441), c[pre - 1440]) - 1)
    put("crash_r15", "② 급락", "사건 시각의 15분 수익", idx, EV[evi[idx], 2])
    put("sigma", "② 급락", "평소 15분 고저 폭 σ", idx, EV[evi[idx], 4])
    put("since_t0", "② 급락", "사건 시작 뒤 지난 분 (판단 시점 j)", idx, j)
    tp = (h + l + c) / 3
    q = sdiv(v, tp)
    cv, cq = np.concatenate(([0], np.cumsum(np.nan_to_num(v)))), np.concatenate(([0], np.cumsum(np.nan_to_num(q))))
    a0 = pre
    put("vwap_anchor", "① 차트", "종가 ÷ 급락 시작점부터의 VWAP − 1", idx, c[d] / sdiv(cv[d + 1] - cv[a0], cq[d + 1] - cq[a0]) - 1)
    put("vwap_60", "① 차트", "종가 ÷ 최근 60분 VWAP − 1", idx, c[d] / sdiv(cv[d + 1] - cv[d - 59], cq[d + 1] - cq[d - 59]) - 1)
    peak = np.array([h[x - 60:x + 1].max() for x in t0])
    low = np.array([l[a:b + 1].min() for a, b in zip(pre, d)])
    put("retrace", "① 차트", "되돌림 비율: (종가 − 급락 저점) ÷ (급락 전 60분 고점 − 저점)", idx, sdiv(c[d] - low, peak - low))
    vmax = np.array([v[a:b + 1].max() for a, b in zip(pre, d)])
    put("vol_fade", "⑤ 선물", "청산 소진①: 지금 1분 거래대금 ÷ 급락 뒤 최고 1분 거래대금", idx, sdiv(v[d], vmax))
    rng1 = sdiv(h - l, l)
    rng_tr = np.where(TR[k], rng1, np.nan)                             # 거래가 있었던 분만
    ue, ui = np.unique(pre, return_inverse=True)                    # 사건마다 한 번
    with np.errstate(all="ignore"):
        med_rng = np.array([np.nanmedian(rng_tr[x - 1440:x]) for x in ue])[ui]
    put("bar_norm", "⑤ 선물", "청산 소진③: 지금 1분 범위 ÷ 급락 전 24시간 1분 범위 중앙값", idx, sdiv(rng1[d], med_rng))
    put("opp_bar", "⑤ 선물", "청산 소진④: 지금 1분봉이 양봉(1/0)", idx, (c[d] > o[d]).astype(float))
    # 다리 수: 사건 1시간 전부터 판단 시점까지 1분 종가의 0.5% 지그재그에서 내림 다리 수
    for e in np.unique(evi[idx]):
        ii = idx[evi[idx] == e]
        tt0 = int(EV[e, 1])
        seq = c[tt0 - 60: tt0 + 61]
        legs, cnt, direction, ext = [], 0, 0, seq[0]
        for x in seq:
            if direction >= 0:
                if x > ext:
                    ext = x
                elif x <= ext * 0.995:
                    direction, ext, cnt = -1, x, cnt + 1
            else:
                if x < ext:
                    ext = x
                elif x >= ext * 1.005:
                    direction, ext = 1, x
            legs.append(cnt)
        put("legs", "② 급락", "내림 다리 수(0.5% 지그재그, 사건 1시간 전부터)", ii, np.array(legs)[60 + J[ii]])
    day = (T0 + t0) // 1440
    allt = np.sort(EV[EV[:, 0] == k, 1].astype(np.int64))
    nth = np.searchsorted(allt, t0, side="right") - np.searchsorted((T0 + allt) // 1440, day)
    put("nth_today", "② 급락", "그 종목의 그날(UTC) 몇 번째 급락", idx, nth)
    put("n_7d", "② 급락", "그 종목의 직전 7일 급락 수", idx, np.searchsorted(allt, t0) - np.searchsorted(allt, t0 - 10080))
    ls = listing.get(coins[k])
    put("days_listed", "② 급락", "원화 시장 상장 뒤 일수(자료는 2017-10-24 부터)", idx, ((T0 + t0) - mi(ls)) / 1440 if ls else np.nan)
log("  지표 %d개" % len(F))

# ---------------------------------------------------------------- ③ 시장
log("③ 시장")
for name in ("KRW-BTC", "KRW-ETH"):
    k = KI[name]
    for n, nm in ((1, "1분"), (5, "5분"), (15, "15분"), (60, "60분"), (1440, "24시간")):
        put("%s_ret_%d" % (name[4:].lower(), n), "③ 시장", "%s %s 수익" % (name[4:], nm), np.arange(NR), sdiv(C[k, D], C[k, D - n]) - 1)
INB = np.zeros((NC, N), dtype=bool)
for ym, ms in bk.items():
    y, m = int(ym[:4]), int(ym[5:])
    a, b = max(mi("%04d-%02d-01" % (y, m)) - T0, 0), min(mi("%04d-%02d-01" % (y + (m == 12), m % 12 + 1)) - T0, N)
    for cc in ms:
        if cc in KI and a < b:
            INB[KI[cc], a:b] = True
ud = np.unique(D)
pos_d = np.searchsorted(ud, D)
R15 = sdiv(C[:, ud], C[:, ud - 15]) - 1
R60 = sdiv(C[:, ud], C[:, ud - 60]) - 1
MB = INB[:, ud]
alt = np.ones(NC, dtype=bool)
alt[[KI["KRW-BTC"], KI["KRW-ETH"], KI["KRW-USDT"]]] = False
neg = (R15 < 0) & MB
nb = MB.sum(0)
self_in = MB[RK, pos_d]
self_neg = neg[RK, pos_d]
put("mkt_share_down15", "③ 시장", "바스켓에서 15분 수익 < 0 인 종목 비율(자기 제외)", np.arange(NR), sdiv(neg.sum(0)[pos_d] - self_neg, nb[pos_d] - self_in))
crash = (R15 <= -0.03) & MB
put("mkt_n_crash", "③ 시장", "바스켓에서 지금 15분 −3% 이하인 종목 수(자기 제외)", np.arange(NR), crash.sum(0)[pos_d] - crash[RK, pos_d])
A15 = np.where(MB & alt[:, None], R15, np.nan)
A60 = np.where(MB & alt[:, None], R60, np.nan)
with np.errstate(all="ignore"):
    med15, med60 = np.nanmedian(A15, 0), np.nanmedian(A60, 0)
put("alt_med15", "③ 시장", "바스켓 알트 15분 수익 중앙값", np.arange(NR), med15[pos_d])
put("alt_med60", "③ 시장", "바스켓 알트 60분 수익 중앙값", np.arange(NR), med60[pos_d])
starts = np.sort(EV[:, 1].astype(np.int64))
put("n_crash_starts_15", "③ 시장", "최근 15분 안에 시작한 급락 사건 수(전 종목, 자기 포함)", np.arange(NR), np.searchsorted(starts, D, side="right") - np.searchsorted(starts, D - 14))
ku = KI["KRW-USDT"]
put("usdt_ret_15", "③ 시장", "KRW-USDT 15분 변화", np.arange(NR), sdiv(C[ku, D], C[ku, D - 15]) - 1)
put("usdt_ret_60", "③ 시장", "KRW-USDT 60분 변화", np.arange(NR), sdiv(C[ku, D], C[ku, D - 60]) - 1)
usdt_m = np.array([np.nanmedian(C[ku, x - 1440:x:15]) for x in ud])
put("usdt_dev_24h", "③ 시장", "KRW-USDT ÷ 24시간 중앙값 − 1", np.arange(NR), C[ku, D] / usdt_m[pos_d] - 1)
put("hour_kst", "③ 시장", "한국 시각(시)", np.arange(NR), ((T0 + D) // 60 + 9) % 24)
put("weekday", "③ 시장", "요일(0 = 월, 한국 시각)", np.arange(NR), (((T0 + D) + 540) // 1440 + 3) % 7)
log("  지표 %d개" % len(F))

# ---------------------------------------------------------------- ④ 해외 (바이낸스 현물)
log("④ 해외")
ku = KI["KRW-USDT"]
bad_bn, bad_old = [], []
for k in range(NC):
    if np.isfinite(BC[k]).any() and k != ku:
        with np.errstate(all="ignore"):
            pall = C[k, ::60] / (BC[k, ::60] * C[ku, ::60]) - 1
            ctr_ = np.concatenate(([0], np.cumsum(BTR[k])))
            tt = np.arange(0, N, 60)
            fresh_ = (ctr_[tt + 1] - ctr_[np.maximum(tt - 4, 0)]) > 0     # [정정 2026-12-05] 그 시각 직전 5분 안에 바이낸스 거래가 있는 표본만.
            pmed = np.nanmedian(pall[fresh_]) if fresh_.any() else np.nan    # 거래가 멈춘 뒤의 낡은 종가(마지막 값이 이어짐)가 중앙값에 섞이지 않게 한다.
            pold = np.nanmedian(pall)
        if not np.isfinite(pmed) or abs(pmed) > 0.03:
            bad_bn.append(coins[k])
        if not np.isfinite(pold) or abs(pold) > 0.03:
            bad_old.append(coins[k])
log("  바이낸스 지표를 쓰지 않는 종목(김프 중앙값 ±3%% 초과): %s" % " ".join(m[4:] for m in bad_bn))
log("  (낡은 종가를 섞어 잰 예전 방식이면: %s)" % " ".join(m[4:] for m in bad_old))
for k, idx in rows_by_coin.items():
    if not np.isfinite(BC[k]).any() or coins[k] in bad_bn:
        continue
    ctr = np.concatenate(([0], np.cumsum(BTR[k])))
    fresh_rows = (ctr[D[idx] + 1] - ctr[D[idx] - 4]) > 0                # 최근 5분 안에 바이낸스 거래
    prem_d = sdiv(C[k, D[idx]], BC[k, D[idx]] * C[ku, D[idx]]) - 1
    keep = fresh_rows & (np.abs(prem_d) <= 0.20)
    idx = idx[keep]
    if len(idx) == 0:
        continue
    d = D[idx]
    bc = BC[k]
    for n in (1, 5, 15):
        put("bn_ret_%d" % n, "④ 해외", "바이낸스 현물 %d분 수익" % n, idx, sdiv(bc[d], bc[d - n]) - 1)
    prem = sdiv(C[k], bc * C[ku]) - 1
    put("prem", "④ 해외", "김프: 업비트 ÷ (바이낸스 × KRW-USDT) − 1", idx, prem[d])
    put("prem_chg15", "④ 해외", "김프 15분 변화", idx, prem[d] - prem[d - 15])
    put("prem_chg60", "④ 해외", "김프 60분 변화", idx, prem[d] - prem[d - 60])
    pm = np.array([np.nanmedian(prem[x - 1440:x:15]) for x in d])
    put("prem_dev24", "④ 해외", "김프 − 24시간 김프 중앙값", idx, prem[d] - pm)
    put("bn_lead5", "④ 해외", "바이낸스 5분 수익 − 업비트 5분 수익(+ 면 바이낸스가 먼저 반등)", idx, (sdiv(bc[d], bc[d - 5]) - 1) - (sdiv(C[k, d], C[k, d - 5]) - 1))
    put("bn_lead15", "④ 해외", "바이낸스 15분 수익 − 업비트 15분 수익", idx, (sdiv(bc[d], bc[d - 15]) - 1) - (sdiv(C[k, d], C[k, d - 15]) - 1))
    w = np.stack([d - 59 + i for i in range(60)], 1)
    bw = bc[w]
    ok = np.isfinite(bw).all(1)
    put("bn_bottom_lead", "④ 해외", "바이낸스 60분 저점이 업비트보다 먼저 난 분(+ 면 바이낸스가 먼저)", idx,
        np.where(ok, (59 - np.nan_to_num(bw, nan=np.inf).argmin(1)) - (59 - L[k][w].argmin(1)), np.nan))
    cq, ctb = np.concatenate(([0], np.cumsum(BQV[k]))), np.concatenate(([0], np.cumsum(BTB[k])))
    for n in (5, 15):
        put("bn_taker_buy_%d" % n, "④ 해외", "바이낸스 현물 최근 %d분 taker 매수 비중" % n, idx, sdiv(ctb[d + 1] - ctb[d + 1 - n], cq[d + 1] - cq[d + 1 - n]))
    put("bn_vol_ratio5", "④ 해외", "바이낸스 최근 5분 거래대금 ÷ (24시간 분당 평균 × 5)", idx, sdiv(cq[d + 1] - cq[d - 4], (cq[d - 4] - cq[d - 4 - 1440]) / 1440 * 5))
log("  지표 %d개" % len(F))

# ---------------------------------------------------------------- ⑤ 선물 (바이낸스 metrics·펀딩비)
log("⑤ 선물")
fchk = json.loads((DATA / "futures_check.json").read_text(encoding="utf-8"))
log("  선물 지표를 쓰지 않는 종목(선물 1분봉과 업비트 가격 차 중앙값 ±3%% 초과 또는 파일 없음): %s" % " ".join(
    sorted(m[4:] for m, v in fchk.items() if v is None or abs(v) > 0.03)))
FD = DATA / "bnfut"


def load_metrics(sym, days):
    parts = []
    for dd in days:
        f = FD / ("metrics_%s_%s.zip" % (sym, dd))
        if f.exists():
            with zipfile.ZipFile(f) as zz:
                parts.append(pd.read_csv(io.BytesIO(zz.read(zz.namelist()[0]))))
    if not parts:
        return None
    df = pd.concat(parts)
    t = df["create_time"].to_numpy().astype("datetime64[m]").astype(np.int64) - T0
    o = np.argsort(t)
    cols = ("sum_open_interest", "count_long_short_ratio", "sum_toptrader_long_short_ratio", "count_toptrader_long_short_ratio", "sum_taker_long_short_vol_ratio")
    return t[o], {c_: pd.to_numeric(df[c_], errors="coerce").to_numpy()[o] for c_ in cols}


def load_funding(sym, yms):
    parts = []
    for ym in yms:
        f = FD / ("funding_%s_%s.zip" % (sym, ym))
        if f.exists():
            with zipfile.ZipFile(f) as zz:
                parts.append(pd.read_csv(io.BytesIO(zz.read(zz.namelist()[0]))))
    if not parts:
        return None
    df = pd.concat(parts)
    ts = pd.to_numeric(df["calc_time"]).to_numpy().astype(np.int64)
    t = np.where(ts > 10 ** 14, ts // 1000, ts) // 60000 - T0
    o = np.argsort(t)
    return t[o], pd.to_numeric(df["last_funding_rate"]).to_numpy()[o]


def asof(t, x, q):
    i = np.searchsorted(t, q, side="right") - 1
    return np.where(i >= 0, x[np.maximum(i, 0)], np.nan), np.where(i >= 0, t[np.maximum(i, 0)], -10 ** 9)


for k, idx in rows_by_coin.items():
    sym = fmap.get(coins[k])
    if not sym or fchk.get(coins[k]) is None or abs(fchk[coins[k]]) > 0.03:     # 선물 가격으로 같은 코인임이 확인된 종목만 [정함]
        continue
    d = D[idx]
    days = sorted({dt.datetime.fromtimestamp((T0 + int(x) + o_) * 60, tz=UTC).strftime("%Y-%m-%d") for x in np.unique(d) for o_ in (-1440, 0)})
    got = load_metrics(sym, days)
    if got is not None:
        t, cols = got
        q = d - 5
        oi_now, tt = asof(t, cols["sum_open_interest"], q)
        fresh = (q - tt) <= 10                              # 10분 넘게 비면 쓰지 않는다
        for n in (15, 60, 240):
            oi_then, tt2 = asof(t, cols["sum_open_interest"], q - n)
            ok = fresh & ((q - n - tt2) <= 10)
            put("oi_chg_%d" % n, "⑤ 선물", "미결제약정 %d분 변화" % n, idx, np.where(ok, sdiv(oi_now, oi_then) - 1, np.nan))
        for col, nm, desc in (("count_long_short_ratio", "lsr_acct", "전체 계정 롱·숏 비율"), ("sum_toptrader_long_short_ratio", "lsr_top_pos", "상위 트레이더 포지션 롱·숏 비율"),
                              ("count_toptrader_long_short_ratio", "lsr_top_acct", "상위 트레이더 계정 롱·숏 비율"), ("sum_taker_long_short_vol_ratio", "taker_ratio", "선물 taker 매수 ÷ 매도 거래량")):
            now, _t = asof(t, cols[col], q)
            put(nm, "⑤ 선물", desc, idx, np.where(fresh, now, np.nan))
            if nm != "lsr_top_acct":
                then, tt2 = asof(t, cols[col], q - 60)
                put(nm + "_chg60", "⑤ 선물", desc + " 60분 변화", idx, np.where(fresh & ((q - 60 - tt2) <= 10), now - then, np.nan))
    fr = load_funding(sym, sorted({dt.datetime.fromtimestamp((T0 + int(x)) * 60, tz=UTC).strftime("%Y%m") for x in np.unique(d)} |
                                  {dt.datetime.fromtimestamp((T0 + int(x) - 1440 * 9) * 60, tz=UTC).strftime("%Y%m") for x in np.unique(d)}))
    if fr is not None:
        v_, tt = asof(fr[0], fr[1], d)
        put("funding", "⑤ 선물", "마지막 펀딩비", idx, np.where(d - tt <= 1440, v_, np.nan))
vf, ois, bnorm, opp = F["vol_fade"], F.get("oi_chg_15"), F["bar_norm"], F["opp_bar"]
if ois is not None:
    combo = np.where(np.isfinite(ois), ((vf <= 0.3) & (ois < 0) & (bnorm <= 2) & (opp > 0)).astype(np.float32), np.nan)
    put("liq_exhaust", "⑤ 선물", "청산 소진 조합: 거래대금 ≤ 급락 최고의 30% + 미결제약정 15분 감소 + 1분 범위 ≤ 평소의 2배 + 양봉 (1/0)", np.arange(NR), combo)
log("  지표 %d개" % len(F))

# ---------------------------------------------------------------- ⑥ 9년 연구의 조합
r240, b1440 = F["ret_240"], F["btc_ret_1440"]
put("combo9", "⑥ 기준 후보", "9년 조합: 그 종목 4시간 ≤ −5.92% 이고 BTC 24시간 ≤ −1.73% (1/0)", np.arange(NR),
    np.where(np.isfinite(r240) & np.isfinite(b1440), ((r240 <= -0.0592) & (b1440 <= -0.0173)).astype(np.float32), np.nan))

# ---------------------------------------------------------------- ⑦ 업비트 체결 흐름 (틱)
log("⑦ 체결")
TD = DATA / "uptrade"
n_ok = 0
for e in range(len(EV)):
    k, t0 = int(EV[e, 0]), int(EV[e, 1])
    idx = np.where(evi == e)[0]
    days = sorted({dt.datetime.fromtimestamp((T0 + t0 + o_) * 60, tz=UTC).strftime("%Y%m%d") for o_ in (-1455, -15, 0, 61)})
    parts = []
    for dd in days:
        f = TD / ("%s_%s.zip" % (coins[k], dd))
        if f.exists():
            with zipfile.ZipFile(f) as zz:
                parts.append(pd.read_csv(io.BytesIO(zz.read(zz.namelist()[0])), usecols=["timestamp", "volume", "price", "ask_bid"]))
    if not parts:
        continue
    df = pd.concat(parts)
    ts = df["timestamp"].to_numpy().astype(np.int64)
    o_ = np.argsort(ts, kind="stable")
    ts = ts[o_]
    val = (df["volume"].to_numpy() * df["price"].to_numpy())[o_]
    bid = (df["ask_bid"].to_numpy() == "BID")[o_]
    ms = lambda m: (T0 + m) * 60000
    a24, a0 = np.searchsorted(ts, ms(t0 - 15 - 1440)), np.searchsorted(ts, ms(t0 - 15))
    if a0 - a24 < 50 or ts[0] > ms(t0 - 15 - 1440) + 3600000:          # 24시간 기준값을 만들 만큼 없으면 건너뛴다
        continue
    n_ok += 1
    base_val, base_n = val[a24:a0], a0 - a24
    p99 = np.percentile(base_val, 99)
    mean_rate = base_n / 1440.0
    mean_size = base_val.mean()
    cv = np.concatenate(([0], np.cumsum(val)))
    cb = np.concatenate(([0], np.cumsum(val * bid)))
    big = val >= p99
    cbig = np.concatenate(([0], np.cumsum(val * big)))
    cbigb = np.concatenate(([0], np.cumsum(val * big * bid)))
    d = D[idx]
    end = np.searchsorted(ts, ms(d + 1))
    for n in (1, 5, 15):
        st = np.searchsorted(ts, ms(d + 1 - n))
        put("up_buy_share_%d" % n, "⑦ 체결", "업비트 최근 %d분 매수 주도 거래대금 비중" % n, idx, sdiv(cb[end] - cb[st], cv[end] - cv[st]))
    st5 = np.searchsorted(ts, ms(d - 4))
    tot5 = cv[end] - cv[st5]
    put("up_big_share_5", "⑦ 체결", "최근 5분 거래대금 중 큰 체결(24시간 99분위 이상) 비중", idx, sdiv(cbig[end] - cbig[st5], tot5))
    put("up_big_buy_5", "⑦ 체결", "최근 5분 큰 체결 중 매수 주도 비중", idx, sdiv(cbigb[end] - cbigb[st5], cbig[end] - cbig[st5]))
    mx = np.array([val[a:b].max() if b > a else np.nan for a, b in zip(st5, end)])
    put("up_max_trade_5", "⑦ 체결", "최근 5분 가장 큰 1건 ÷ 5분 거래대금", idx, sdiv(mx, tot5))
    put("up_rate_5", "⑦ 체결", "최근 5분 체결 수 ÷ (24시간 분당 평균 × 5)", idx, (end - st5) / (5 * mean_rate))
    put("up_size_5", "⑦ 체결", "최근 5분 평균 체결 크기 ÷ 24시간 평균", idx, sdiv(tot5 / np.maximum(end - st5, 1), mean_size))
    crash_share = (cb[a0 + (np.searchsorted(ts, ms(t0 + 1)) - a0)] - cb[a0]) / max(cv[np.searchsorted(ts, ms(t0 + 1))] - cv[a0], 1e-9)
    put("up_buy_shift", "⑦ 체결", "최근 5분 매수 비중 − 급락 15분의 매수 비중", idx, sdiv(cb[end] - cb[st5], tot5) - crash_share)
    # ---- 판정 ② 1 로 더한 것: 10초·1분·5분 매수·매도 금액, 체결 속도, 큰 체결 비중, 최저가 뒤 매도 감소, 매수 주도 전환
    px = df["price"].to_numpy()[o_]
    sell = ~bid
    cs_ = np.concatenate(([0], np.cumsum(val * sell)))
    v_per_s, n_per_s = base_val.sum() / 86400.0, base_n / 86400.0
    endms = ms(d + 1)
    for w, wn in ((10, "10s"), (60, "1m"), (300, "5m")):
        st = np.searchsorted(ts, endms - w * 1000)
        bv, sv = cb[end] - cb[st], cs_[end] - cs_[st]
        put("up_buy_val_%s" % wn, "⑦ 체결", "최근 %s 매수 주도 거래대금 ÷ 24시간 평균(같은 길이)" % wn, idx, sdiv(bv, v_per_s * w))
        put("up_sell_val_%s" % wn, "⑦ 체결", "최근 %s 매도 주도 거래대금 ÷ 24시간 평균(같은 길이)" % wn, idx, sdiv(sv, v_per_s * w))
        if wn == "10s":
            put("up_buy_share_10s", "⑦ 체결", "최근 10초 매수 주도 거래대금 비중", idx, sdiv(bv, bv + sv))
        if wn != "5m":                                                   # 5분은 up_rate_5·up_big_share_5 가 이미 같은 정의
            put("up_rate_%s" % wn, "⑦ 체결", "최근 %s 체결 수 ÷ 24시간 평균(같은 길이) — 체결 속도" % wn, idx, sdiv((end - st).astype(float), n_per_s * w))
            put("up_big_share_%s" % wn, "⑦ 체결", "최근 %s 거래대금 중 큰 체결(24시간 99분위 이상) 비중" % wn, idx, sdiv(cbig[end] - cbig[st], bv + sv))
    a0c = np.searchsorted(ts, ms(t0 - 15))
    sal, ssl = np.full(len(idx), np.nan), np.full(len(idx), np.nan)
    for r_, en in enumerate(end):
        if en - a0c < 5:
            continue
        il = a0c + int(np.argmin(px[a0c:en]))                              # 급락 시작 뒤 최저가가 처음 찍힌 체결
        after = (endms[r_] - ts[il]) / 1000.0
        ssl[r_] = after
        if after >= 10:
            ba = np.searchsorted(ts, ts[il] - 300000)
            sal[r_] = sdiv((cs_[en] - cs_[il + 1]) / after, (cs_[il] - cs_[ba]) / 300.0)
    put("up_sell_after_low", "⑦ 체결", "최저가 뒤 초당 매도 주도 금액 ÷ 최저가 전 5분의 초당 매도 주도 금액 (작을수록 매도 감소)", idx, sal)
    put("up_sec_since_low", "⑦ 체결", "급락 시작 뒤 최저가 체결에서 지난 초", idx, ssl)
    g0 = ms(t0 - 15)
    nsec = (ms(t0 + 61) - g0) // 1000
    b1 = np.searchsorted(ts, ms(t0 + 61))
    sec = (ts[a0c:b1] - g0) // 1000
    bs = np.bincount(sec, weights=(val * bid)[a0c:b1], minlength=nsec)[:nsec]
    ss = np.bincount(sec, weights=(val * sell)[a0c:b1], minlength=nsec)[:nsec]
    cb1, cs1 = np.concatenate(([0], np.cumsum(bs))), np.concatenate(([0], np.cumsum(ss)))
    si = np.arange(nsec)
    lo_ = np.maximum(si - 59, 0)
    rb, rs = cb1[si + 1] - cb1[lo_], cs1[si + 1] - cs1[lo_]
    with np.errstate(invalid="ignore", divide="ignore"):
        dom = np.where(rb + rs > 0, rb / (rb + rs), 0.5) > 0.5                # 최근 60초 매수 주도 비중 > 50%
    age = np.where(dom, run_len(dom), -run_len(~dom))
    tsec = np.clip((endms - g0) // 1000 - 1, 0, nsec - 1)
    put("up_dom_age", "⑦ 체결", "최근 60초 매수 주도가 50% 를 넘은 상태가 이어진 초(+), 아닌 상태가 이어진 초(−) — 매수 주도로 바뀐 시점", idx, age[tsec])
log("  틱으로 지표를 낸 사건 %d / %d, 지표 %d개" % (n_ok, len(EV), len(F)))

# ---------------------------------------------------------------- 저장
names = [r[0] for r in REG]
M = np.stack([F[nm] for nm in names], 1)
M[~np.isfinite(M)] = np.nan                                         # 아주 작은 분모로 생긴 무한대는 비운다
np.savez(OUT / "features.npz", F=M, names=np.array(names), groups=np.array([r[1] for r in REG]))
cover = np.isfinite(M).mean(0)
groups = {}
for (nm, g, desc), cv_ in zip(REG, cover):
    groups.setdefault(g, []).append((nm, desc, cv_))
md = ["## 지표 목록 (모두 %d개)" % len(names), ""]
for g in sorted(groups):
    md += ["### %s — %d개" % (g, len(groups[g])), "", "| 이름 | 뜻 | 값이 있는 행 |", "|---|---|---|"]
    md += ["| `%s` | %s | %.0f%% |" % (nm, desc, 100 * cv_) for nm, desc, cv_ in groups[g]]
    md.append("")
md += ["바이낸스 지표를 쓰지 않은 종목(김프 중앙값 ±3%% 초과 — 같은 이름의 다른 코인이거나 바이낸스 거래 중단): %s." % (" ".join(m[4:] for m in bad_bn) or "없음"), ""]
md += ["과거 기록이 없어 이번에 계산하지 못한 것: 업비트 유의·주의 표시(2026-11-26 부터만 기록), 호가 지표(녹화분만, 2026-12-03 부터).", ""]
(OUT / "features.md").write_text("\n".join(md), encoding="utf-8")
log("저장: 행 %d × 지표 %d" % M.shape)
