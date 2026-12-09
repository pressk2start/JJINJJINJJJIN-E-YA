# -*- coding: utf-8 -*-
"""급등 몇 시간·며칠 전부터 달라지는 것이 있나 — 1년치 1분봉으로 먼저 훑어보기 (사용자 말 2026-12-09: "몇 시간 전, 며칠 전부터 매집했을 것").

호가 녹화분은 며칠치뿐이라 긴 창을 볼 수 없다. 가격·거래대금은 1년치가 있으므로 '매집' 이 남길 만한 흔적을 거기서 먼저 본다.
탐색용이다. 통과 판정이 아니고, 여기서 나온 것을 돈에 바로 쓰지 않는다. 1년(2025-11-21 ~ 2026-11-20)은 이미 여러 번 본 구간이다.

[정함, 2026-12-09, 결과를 보기 전]
  종목: 그 달의 거래대금 상위 30종목(1차 연구의 바스켓). 스테이블(KRW-USD…)은 뺀다.
  급등 시작: 분 t 의 종가 ≥ (1 + X) × 직전 15분(t−15 … t−1) 최저 종가인 첫 분. 직전 15분 중 10분 이상 거래. 같은 종목은 60분에 한 번. X = 5%(주), 10%(큰 급등).
  급락 시작: 종가 ≤ (1 − X) × 직전 15분 최고 종가인 첫 분. 나머지는 같다. — 방향을 가르는지 보려고 옆에 놓는다.
  창: 길이 W = 1시간·4시간·24시간·72시간. 15분 칸에 맞춘다. 창의 끝은 급등 시작보다 15 ~ 29분 앞이다(오르기 시작한 구간을 넣지 않는다).
  본 것 7가지 × 창 4개 = 28칸:
    ret            창 동안의 가격 변화 — 이미 오르고 있었나
    range          창 동안의 (최고 − 최저) ÷ 최저 — 얼마나 좁게 움직였나
    val_rel        창의 분당 거래대금 ÷ 그 앞 30일의 분당 거래대금 — 거래가 평소보다 붙었나
    signed         Σ(1분봉이 양봉이면 +, 음봉이면 −) 거래대금 ÷ Σ 거래대금 — 사는 쪽이 우세했나(대용값. 1분봉에는 매수·매도 주도 구분이 없다)
    val_per_range  val_rel ÷ range — 가격은 덜 움직이는데 거래는 많았나(받아내며 모으는 모습의 대용값)
    bn_buy         바이낸스 현물의 taker 매수 거래대금 ÷ 전체 — 해외에서 사는 쪽이 우세했나(바이낸스에 있는 종목만)
    prem_chg       창 동안 (업비트 가격 ÷ 바이낸스 가격 × 원달러) 의 변화 — 업비트만 비싸졌나
  읽는 법: 종목 안 백분위(그 종목의 1년 15분 칸 전부에서의 순위, 50 = 평소). 급등 직전·급락 직전의 평균 백분위를 앞 절반(~ 2026-05-31)과 뒤 절반으로 나눠 적는다.
  켜졌을 때: 앞 절반에서 급등 직전 평균이 50 보다 높으면 '상위 20%', 낮으면 '하위 20%' 를 켜짐으로 한다(문턱도 방향도 그 종목의 앞 절반 값만으로 정한다.
            처음에는 방향을 1년 전체에서의 순위로 정했다 — 뒤 절반의 값이 섞인다는 제3세션의 지적으로 2026-12-09 에 고쳤다. 표 1 의 백분위는 묘사용이라 1년 전체에서의 순위 그대로다).
            뒤 절반의 15분 칸마다, 켜졌을 때 그 뒤 15 ~ 75분에 급등이 시작된 비율과 급락이 시작된 비율을 평소와 견준다.
  훑는 칸: 28 × X 2개 × (급등·급락), 켜짐 28.
사용: accum_1y.py DATA OUT   → OUT/accum_1y.md"""
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as swv

UTC = dt.timezone.utc
mi = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() // 60)
START, SPLIT, END = "2025-11-21", "2026-06-01", "2026-11-21"
BLK, LOOK, GAP, TRADED = 15, 15, 60, 10
WINDOWS = (("1시간", 4), ("4시간", 16), ("24시간", 96), ("72시간", 288))        # 15분 칸 수
BASE = 2880                                                                  # 30일
FEATS = (("ret", "가격 변화"), ("range", "움직인 폭"), ("val_rel", "거래대금(평소 대비)"), ("signed", "양봉 쪽 거래 비중"),
         ("val_per_range", "거래대금 ÷ 움직인 폭"), ("bn_buy", "바이낸스 매수 주도 비중"), ("prem_chg", "업비트만 비싸짐"))
XS = (0.05, 0.10)


def starts(c, tr, x, up):
    """분 종가 c 에서 급등(up) 또는 급락의 시작 분들. 직전 15분 대비, 앞 분은 조건을 채우지 못한 분, 60분에 한 번."""
    n = len(c)
    w = swv(c, LOOK)                                       # w[i] = c[i .. i+14] → 분 t = i + 15 의 직전 15분
    with np.errstate(invalid="ignore"):
        ref = (np.nanmin(w, axis=1) if up else np.nanmax(w, axis=1))[:-1]
        hit = (c[LOOK:] >= (1 + x) * ref) if up else (c[LOOK:] <= (1 - x) * ref)
    cs = np.concatenate(([0], np.cumsum(tr.astype(np.int64))))
    traded = (cs[LOOK:n] - cs[:n - LOOK]) >= TRADED
    first = hit & ~np.concatenate(([False], hit[:-1])) & traded
    out, last = [], -10 ** 9
    for t in np.flatnonzero(first) + LOOK:
        if t - last >= GAP:
            out.append(int(t))
            last = t
    return np.array(out, dtype=np.int64)


def block_features(C, H, L, O, V, TB, QV, prem):
    """15분 칸 q 마다(창 = 칸 q−n … q−1) 지표 7가지 × 창 4개. → {(이름, 창 이름): 배열(칸 수 + 1)}"""
    nb = len(C) // BLK
    r = lambda a: a[:nb * BLK].reshape(nb, BLK)
    Cb, Hb, Lb = r(C)[:, -1], np.nanmax(r(H), axis=1), np.nanmin(r(L), axis=1)
    Vb = r(V).sum(1)
    Sb = (np.sign(r(C) - r(O)) * r(V)).sum(1)
    TBb, QVb = np.nan_to_num(r(TB)).sum(1), np.nan_to_num(r(QV)).sum(1)
    Pb = r(prem)[:, -1]
    cum = lambda a: np.concatenate(([0.0], np.cumsum(a)))
    cV, cS, cTB, cQV = cum(Vb), cum(Sb), cum(TBb), cum(QVb)
    q = np.arange(nb + 1)
    out = {}
    for wn, n in WINDOWS:
        ok = q >= n
        a, b = np.maximum(q - n, 0), q
        v = cV[b] - cV[a]
        base_a = np.maximum(a - BASE, 0)
        base = (cV[a] - cV[base_a]) / np.maximum(a - base_a, 1)
        with np.errstate(all="ignore"):
            val_rel = np.where(ok & (a - base_a == BASE) & (base > 0), (v / n) / base, np.nan)
            c_end, c_beg = np.concatenate(([np.nan], Cb))[b], np.concatenate(([np.nan], Cb))[a]
            ret = np.where(ok, c_end / c_beg - 1, np.nan)
            hi, lo = np.full(nb + 1, np.nan), np.full(nb + 1, np.nan)
            hi[n:], lo[n:] = np.nanmax(swv(Hb, n), axis=1), np.nanmin(swv(Lb, n), axis=1)
            rng = (hi - lo) / lo
            signed = np.where(ok & (v > 0), (cS[b] - cS[a]) / v, np.nan)
            qv = cQV[b] - cQV[a]
            bn_buy = np.where(ok & (qv > 0), (cTB[b] - cTB[a]) / qv, np.nan)
            p_end, p_beg = np.concatenate(([np.nan], Pb))[b], np.concatenate(([np.nan], Pb))[a]
            prem_chg = np.where(ok, p_end - p_beg, np.nan)
            vpr = np.where(rng > 0, val_rel / rng, np.nan)
        for name, arr in (("ret", ret), ("range", rng), ("val_rel", val_rel), ("signed", signed), ("val_per_range", vpr), ("bn_buy", bn_buy), ("prem_chg", prem_chg)):
            out[(name, wn)] = arr
    return out


if __name__ == "__main__":
    DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2])
    OUT.mkdir(parents=True, exist_ok=True)
    u, bn = np.load(DATA / "grid_up.npz"), np.load(DATA / "grid_bn.npz")
    coins, T0 = [str(c) for c in u["coins"]], int(u["t0"])
    bk = json.loads((DATA / "baskets.json").read_text(encoding="utf-8"))
    UC, UH, UL, UO, UV, UTR = (u[x] for x in ("C", "H", "L", "O", "V", "TR"))     # npz 는 읽을 때마다 통째로 풀므로 한 번만 읽는다
    BC, BTB, BQV = (bn[x] for x in ("C", "TB", "QV"))
    N = UC.shape[1]
    A, S, B = mi(START) - T0, mi(SPLIT) - T0, mi(END) - T0
    kusdt = coins.index("KRW-USDT")
    usdt = UC[kusdt]
    month_of_min = np.array([dt.datetime.fromtimestamp((T0 + m) * 60, tz=UTC).strftime("%Y-%m") for m in range(0, N, 1440)])   # 날마다
    keys = [(f, w) for f, _ in FEATS for w, _n in WINDOWS]
    # 사건마다 백분위, 켜짐 채점용 집계
    PCT = {(x, up): {k: [] for k in keys} for x in XS for up in (True, False)}
    EVT = {(x, up): [] for x in XS for up in (True, False)}                    # (종목, 분)
    DIR = {k: [] for k in keys}                                                 # 앞 절반 +5% 급등 직전의 백분위(앞 절반 값 안에서의 순위)
    per_coin = []
    for k, m in enumerate(coins):
        if m.startswith("KRW-USD"):
            continue
        inb_day = np.array([m in bk.get(mo, ()) for mo in month_of_min])
        if not inb_day.any():
            continue
        inb = np.repeat(inb_day, 1440)[:N]
        C, H, L, O, V, TR = UC[k], UH[k], UL[k], UO[k], UV[k], UTR[k]
        with np.errstate(all="ignore"):
            prem = C / (BC[k] * usdt) - 1
        F = block_features(C, H, L, O, V, BTB[k], BQV[k], prem)
        nb = N // BLK
        qmin = np.arange(nb + 1) * BLK                                         # 칸 q 의 창이 끝나는 분
        elig = (qmin >= A) & (qmin < B) & np.concatenate((inb[::BLK][:nb], [False]))
        first = elig & (qmin < S)
        ev = {}
        for x in XS:
            for up in (True, False):
                t = starts(C, TR, x, up)
                t = t[(t >= A) & (t < B) & inb[np.minimum(t, N - 1)]]
                ev[(x, up)] = t
                EVT[(x, up)] += [(k, int(v)) for v in t]
        # 뒤 절반 칸마다: 그 뒤 15 ~ 75분에 급등·급락(X = 5%)이 시작됐나
        def flag(t):
            y = np.zeros(nb + 1, dtype=bool)
            for v in t:
                qa, qb = (v - 75) // BLK + 1, (v - 15) // BLK
                y[max(qa, 0):max(qb, -1) + 1] = True
            return y
        y_up, y_dn = flag(ev[(0.05, True)]), flag(ev[(0.05, False)])
        second = elig & (qmin >= S)
        for key in keys:
            arr = F[key]
            base = np.sort(arr[elig & np.isfinite(arr)])
            if len(base) < 1000:
                continue
            for (x, up), t in ev.items():
                qe = (t - LOOK) // BLK
                v = arr[qe]
                okv = np.isfinite(v)
                PCT[(x, up)][key] += [(100.0 * np.searchsorted(base, vv, side="right") / len(base), int(tt) < S) for vv, tt in zip(v[okv], t[okv])]
            b1 = arr[first & np.isfinite(arr)]
            if len(b1) < 500:
                continue
            s1 = np.sort(b1)                                # 켜짐의 방향을 정할 때는 앞 절반의 값만 쓴다(뒤 절반의 값이 순위에 섞이지 않게)
            t5 = ev[(0.05, True)]
            v5 = arr[(t5[t5 < S] - LOOK) // BLK]
            DIR[key] += (100.0 * np.searchsorted(s1, v5[np.isfinite(v5)], side="right") / len(s1)).tolist()
            per_coin.append((key, k, np.quantile(b1, 0.2), np.quantile(b1, 0.8), arr, second, y_up, y_dn))
    # ---- 표 1: 급등 직전·급락 직전의 평균 백분위
    ARR = {ev_key: {key: (np.array([p for p, _f in v]), np.array([f for _p, f in v], dtype=bool)) for key, v in d.items()} for ev_key, d in PCT.items()}

    def pick(x, up, key, h):
        p, f = ARR[(x, up)][key]
        return p[f == h] if len(p) else p

    mean = lambda a: float(a.mean()) if len(a) else float("nan")
    HI = {key: (float(np.mean(DIR[key])) if DIR[key] else 50.0) >= 50 for key in keys}   # 켜짐의 방향은 앞 절반의 값만으로 정한다
    md = ["## 급등 몇 시간·며칠 전 — 1년치 1분봉으로 훑어본 것 (2026-12-09, 탐색용)", "",
          "호가가 아니라 가격·거래대금이다. 기준은 결과를 보기 전에 `accum_1y.py` 머리에 적었다. 숫자는 종목 안 백분위(50 = 그 종목의 평소)이고, 칸은 **앞 절반 / 뒤 절반**이다.",
          "창의 끝은 급등 시작보다 15 ~ 29분 앞이다.", ""]
    for x in XS:
        nu, nd = len(EVT[(x, True)]), len(EVT[(x, False)])
        days = lambda e: len({(k_, (T0 + t_) // 1440) for k_, t_ in e})
        md += ["### 직전 15분 저점 대비 +%d%% 급등 %s건(종목·날 %s), −%d%% 급락 %s건(종목·날 %s)" % (
            round(100 * x), format(nu, ","), format(days(EVT[(x, True)]), ","), round(100 * x), format(nd, ","), format(days(EVT[(x, False)]), ",")), "",
            "| 본 것 | 창 | 급등 직전 (앞 / 뒤) | 급락 직전 (앞 / 뒤) | 급등 − 급락 (앞 / 뒤) |", "|---|---|---|---|---|"]
        for f, fname in FEATS:
            for w, _n in WINDOWS:
                key = (f, w)
                a1, a2, d1, d2 = (mean(pick(x, True, key, True)), mean(pick(x, True, key, False)), mean(pick(x, False, key, True)), mean(pick(x, False, key, False)))
                md.append("| %s `%s` | %s | %.0f / %.0f | %.0f / %.0f | %+.0f / %+.0f |" % (fname, f, w, a1, a2, d1, d2, a1 - d1, a2 - d2))
        md.append("")
    # ---- 표 2: 켜졌을 때(뒤 절반)
    md += ["### 켜졌을 때 그 뒤 15 ~ 75분에 +5% 급등·−5% 급락이 시작된 비율 (뒤 절반, 15분 칸)", "",
           "켜짐 = 앞 절반에서 급등 직전 평균이 50 보다 높았으면 그 종목 앞 절반 값의 상위 20%, 낮았으면 하위 20%.", "",
           "| 본 것 | 창 | 켜짐 | 켜진 칸 | 급등 비율: 켜짐 / 평소 | 급락 비율: 켜짐 / 평소 |", "|---|---|---|---|---|---|"]
    agg = {}
    for key, k, q20, q80, arr, second, y_up, y_dn in per_coin:
        hi = HI[key]
        ok = second & np.isfinite(arr)
        on = ok & ((arr >= q80) if hi else (arr <= q20))
        a = agg.setdefault(key, [hi, 0, 0, 0, 0, 0, 0])
        a[1] += int(on.sum()); a[2] += int((on & y_up).sum()); a[3] += int((on & y_dn).sum())
        a[4] += int(ok.sum()); a[5] += int((ok & y_up).sum()); a[6] += int((ok & y_dn).sum())
    for f, fname in FEATS:
        for w, _n in WINDOWS:
            a = agg.get((f, w))
            if not a or not a[1] or not a[4]:
                continue
            md.append("| %s `%s` | %s | %s 20%% | %s | %.2f%% / %.2f%% | %.2f%% / %.2f%% |" % (
                fname, f, w, "상위" if a[0] else "하위", format(a[1], ","), 100 * a[2] / a[1], 100 * a[5] / a[4], 100 * a[3] / a[1], 100 * a[6] / a[4]))
    md.append("")
    (OUT / "accum_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
