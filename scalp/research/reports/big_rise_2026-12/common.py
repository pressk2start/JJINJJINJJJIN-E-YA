# -*- coding: utf-8 -*-
"""'큰 상승' 연구에서 함께 쓰는 것. 1차 연구의 지표 코드(features.py)는 사건 표의 열 (종목, 사건 분, 그 분의 15분 수익, 직전 15분 중 거래 분 수, σ)를 읽는다.
방아쇠와 지그재그 저점도 같은 꼴로 만들어 준다 — 모두 그 분까지의 값이다(뒤의 값은 넣지 않는다)."""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as swv


def sigma_series(H, L):
    """1차 연구 events.py 의 sigma_series 와 같다: 분 t 에서 쓸 수 있는, 시계 맞춤 15분봉 96개 범위((고 − 저) ÷ 저)의 중앙값."""
    N = len(H)
    nb = N // 15
    h, l = H[:nb * 15].reshape(nb, 15).max(1), L[:nb * 15].reshape(nb, 15).min(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        rng = (h - l) / l
    med = np.full(nb, np.nan)
    w = swv(rng, 96)
    cnt = np.isfinite(w).sum(1)
    with np.errstate(all="ignore"):
        m = np.nanmedian(np.where(np.isfinite(w), w, np.nan), axis=1)
    med[95:] = np.where(cnt >= 48, m, np.nan)
    out = np.full(N, np.nan)
    b_done = (np.arange(N) - 15) // 15
    ok = b_done >= 0
    out[ok] = med[b_done[ok]]
    return out


def event_cols(C, H, L, TR, k, t):
    """(종목 k, 분 t 들) → 사건 표의 열 [k, t, 15분 수익, 직전 15분 중 거래 분 수, σ]."""
    t = np.asarray(t, dtype=np.int64)
    c = C[k]
    cs = np.concatenate(([0], np.cumsum(TR[k].astype(np.int64))))
    with np.errstate(invalid="ignore", divide="ignore"):
        r15 = c[t] / c[t - 15] - 1
    return np.column_stack([np.full(len(t), k, dtype=float), t.astype(float), r15, (cs[t + 1] - cs[t - 14]).astype(float), sigma_series(H[k], L[k])[t]])
