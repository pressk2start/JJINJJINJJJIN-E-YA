# -*- coding: utf-8 -*-
"""장세로 나눈 기준선 표 한 장 (고문 판정 2026-12-06 ② 6, 탐색용 — 통과 판정이 아니다).

[정함, 2026-12-07, 결과를 보기 전]
  장세: H3(trend_paper.py)와 같은 기준 하나만 쓴다. UTC 날 D 는, BTC(KRW-BTC)의 전일(D−1) 종가 > 직전 50일(D−50 ~ D−1) 종가 평균이면 '오름', 아니면 '내림'.
        종가는 UTC 일봉 종가 = 그날 마지막 1분봉 종가. 사건의 장세는 그 판단 시각이 든 UTC 날의 장세다.
  사건: (가) 급락 사건 4,917건의 사건 시각(j = 0), (나) 방아쇠 14,681번. 조건 없이 사건마다 한 번 산다.
  답:   큰 답 1(−2% / +6%, 240분), 큰 답 2(−3% / +10%, 1,440분) — labels_big.npz 그대로.
        ±2%·±3%(240분) — 급락 사건은 1차 연구의 체결 답(labels_trade.npz) 그대로. 방아쇠는 1차 연구의 답이 없어 이번에 큰 답과 같은 방식
        (진입가·비용은 labels_big 그대로, 1분봉으로 목표 = 고가 > 목표가, 손절 = 저가 ≤ 손절가, 같은 분이면 손절)으로 낸다.
  셈:   1차 연구 baseline.py 와 같다 — 같은 분끼리 평균 → 같은 날끼리 평균 → 날들의 평균, 95% 구간 = 1.96 × 날 평균의 표준편차 ÷ √날 수.
  훑는 칸: 사건 2 × 답 4 × 장세 2 = 16.
사용: regime_table.py DATA OUT(급락) OUT_TRIG(방아쇠)   → OUT/regime.md"""
import datetime as dt
import math
import sys
from pathlib import Path

import numpy as np

UTC = dt.timezone.utc
N_SMA = 50
START, END = "2025-11-21", "2026-11-21"                  # 연구 1년(끝 날 제외)
day_no = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() // 86400)


def regime_by_day(C_btc, t0):
    """→ {UTC 날 번호: True(오름)/False(내림)}, 일 종가 dict. 앞 50일이 다 있는 날만."""
    first = (t0 + 1439) // 1440                           # 격자 안에서 처음으로 온전한 UTC 날
    close = {}
    d = first
    while (d + 1) * 1440 - t0 <= len(C_btc):
        close[d] = float(C_btc[(d + 1) * 1440 - t0 - 1])
        d += 1
    reg = {}
    for d in close:
        prev = [close.get(d - k) for k in range(N_SMA, 0, -1)]
        if all(v is not None and math.isfinite(v) for v in prev):
            reg[d] = prev[-1] > sum(prev) / N_SMA
    return reg, close


def day_mean(vals, minute, t0):
    ok = np.isfinite(vals)
    vals, minute = vals[ok], minute[ok]
    if len(vals) == 0:
        return np.array([])
    u, inv = np.unique(minute, return_inverse=True)
    m = np.bincount(inv, weights=vals) / np.bincount(inv)
    _du, dinv = np.unique((t0 + u) // 1440, return_inverse=True)
    return np.bincount(dinv, weights=m) / np.bincount(dinv)


def pct(v, d=2):
    return "-" if v is None or not np.isfinite(v) else ("%+." + str(d) + "f%%") % (100 * v)


def ci(dv):
    if len(dv) < 2:
        return "-"
    h = 1.96 * dv.std(ddof=1) / math.sqrt(len(dv))
    return "%s [%s, %s]" % (pct(dv.mean()), pct(dv.mean() - h), pct(dv.mean() + h))


def symmetric(z, O, H, L, C, X, hor=240):
    """방아쇠의 ±X(240분) — labels_big.py 와 같은 규칙(같은 분이면 손절, 손절은 손절가 또는 그 아래에서 연 시가, 미도달은 끝 분 종가)."""
    K, E, P, has = z["ev"][z["evi"].astype(np.int64), 0].astype(np.int64), z["e"].astype(np.int64), z["P"], ~z["unfilled"]
    N = C.shape[1]
    y, g = np.full(len(E), -9, dtype=np.int8), np.full(len(E), np.nan)
    for r in np.flatnonzero(has):
        k, e, p = K[r], E[r], P[r]
        if e + hor > N or not np.isfinite(p):
            continue
        up, dn = H[k, e:e + hor] > p * (1 + X), L[k, e:e + hor] <= p * (1 - X)
        iu = int(up.argmax()) if up.any() else 10 ** 9
        idn = int(dn.argmax()) if dn.any() else 10 ** 9
        if idn <= iu and idn < 10 ** 9:
            stop = p * (1 - X)
            y[r], g[r] = -1, (min(O[k, e + idn], stop) if idn > 0 else stop) / p - 1
        elif iu < 10 ** 9:
            y[r], g[r] = 1, X
        else:
            y[r], g[r] = 0, C[k, e + hor - 1] / p - 1
    return y, g


if __name__ == "__main__":
    DATA, OUT, OUT_TRIG = (Path(x) for x in sys.argv[1:4])
    z = np.load(DATA / "grid_up.npz")
    O, H, L, C = z["O"], z["H"], z["L"], z["C"]
    coins, T0 = [str(c) for c in z["coins"]], int(z["t0"])
    reg, close = regime_by_day(C[coins.index("KRW-BTC")], T0)
    a, b = day_no(START), day_no(END)
    days = [d for d in range(a, b)]
    assert all(d in reg for d in days), "장세를 낼 수 없는 날이 있다(앞 50일 종가 부족)"
    n_up = sum(1 for d in days if reg[d])
    btc = close[b - 1] / close[a - 1] - 1

    big_c, tr_c = np.load(OUT / "labels_big.npz"), np.load(OUT / "labels_trade.npz")
    big_t = np.load(OUT_TRIG / "labels_big.npz")
    j0 = big_c["j"] == 0
    assert (tr_c["j"] == big_c["j"]).all() and (tr_c["d"] == big_c["d"]).all()
    sets = [("(가) 급락 사건", [("큰 답 1 (−2% / +6%, 240분)", big_c["y_b1"][j0], big_c["g_b1"][j0], big_c["cost"][j0], big_c["d"][j0]),
                           ("큰 답 2 (−3% / +10%, 1,440분)", big_c["y_b2"][j0], big_c["g_b2"][j0], big_c["cost"][j0], big_c["d"][j0]),
                           ("±2% (240분, 체결 답)", tr_c["y_x2"][j0], tr_c["g_x2"][j0], tr_c["cost"][j0], tr_c["d"][j0]),
                           ("±3% (240분, 체결 답)", tr_c["y_x3"][j0], tr_c["g_x3"][j0], tr_c["cost"][j0], tr_c["d"][j0])])]
    y2, g2 = symmetric(big_t, O, H, L, C, 0.02)
    y3, g3 = symmetric(big_t, O, H, L, C, 0.03)
    sets.append(("(나) 방아쇠", [("큰 답 1 (−2% / +6%, 240분)", big_t["y_b1"], big_t["g_b1"], big_t["cost"], big_t["d"]),
                             ("큰 답 2 (−3% / +10%, 1,440분)", big_t["y_b2"], big_t["g_b2"], big_t["cost"], big_t["d"]),
                             ("±2% (240분, 1분봉)", y2, g2, big_t["cost"], big_t["d"]),
                             ("±3% (240분, 1분봉)", y3, g3, big_t["cost"], big_t["d"])]))
    md = ["## 장세로 나눈 기준선 — 조건 없이 사건마다 한 번 샀을 때 (고문 판정 12/06 ② 6, 탐색용)", "",
          "통과 판정이 아니다. 지표 없이 '언제 샀느냐' 만 둘로 나눠 본 표다. 기준은 H3 와 같은 것 하나만 썼고, 결과를 보기 전에 `regime_table.py` 머리에 적었다.", "",
          "- 장세: 그 시각이 든 UTC 날에, BTC 전일 종가 > 직전 %d일 종가 평균이면 **오름**, 아니면 **내림**." % N_SMA,
          "- 연구 1년(%s ~ %s) 365일 가운데 오름 %d일, 내림 %d일. 그동안 BTC(원화)는 %s." % (START, "2026-11-20", n_up, len(days) - n_up, pct(btc, 0)),
          "- 날짜별 = 같은 분 → 같은 날 → 날들의 평균(1차 연구 기준선과 같은 셈). 구간은 날 평균의 95% 구간. 비용 = 수수료 0.10% + 호가(그 연구의 정의 그대로).",
          "- 급락 사건의 ±2%·±3% 는 1차 연구의 체결 답이다. 방아쇠의 ±2%·±3% 는 이번에 큰 답과 같은 방식(1분봉, 같은 분이면 손절)으로 냈다. 두 줄을 서로 견주지는 말 것.", "",
          "| 사건 | 답 | 장세 | 건 | 날 | 목표 먼저 | 손절 먼저 | 미도달 | 비용 전 날짜별 [95%] | 비용 뒤 날짜별 [95%] | 비용 뒤 건당 |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for sname, answers in sets:
        for aname, y, g, cost, d in answers:
            dn_ = (T0 + d.astype(np.int64)) // 1440
            inper = (dn_ >= a) & (dn_ < b) & (y != -9)
            up = np.array([reg.get(int(x), False) for x in dn_])
            for rname, rm in (("오름", up), ("내림", ~up)):
                m = inper & rm
                if not m.any():
                    md.append("| %s | %s | %s | 0 | 0 | - | - | - | - | - | - |" % (sname, aname, rname))
                    continue
                yy = y[m]
                md.append("| %s | %s | %s | %s | %d | %.1f%% | %.1f%% | %.1f%% | %s | %s | %s |" % (
                    sname, aname, rname, format(int(m.sum()), ","), len(np.unique(dn_[m])), 100 * (yy == 1).mean(), 100 * (yy == -1).mean(), 100 * (yy == 0).mean(),
                    ci(day_mean(g[m], d[m], T0)), ci(day_mean(g[m] - cost[m], d[m], T0)), pct(float(np.nanmean(g[m] - cost[m])))))
    md.append("")
    (OUT / "regime.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
