# -*- coding: utf-8 -*-
"""박스 + 매수 우위 사건 뒤 '정해진 시간 안에 어디까지 오르나·내리나' — 업비트 체결 1년치 + 1분봉, 고문 판정 2026-12-11 ⑧ B-2. [탐색]

사용자의 물음: 박스권에서 매수 우위가 보인 뒤 급등이 오나. 평가는 끝 가격이 아니라 정해진 시간 안의 최대 상승(과 같은 시간의 최대 하락)이다.
여기서 나온 것을 돈에 바로 쓰지 않는다. 1년(2025-11-21 ~ 2026-11-20)의 가격은 이미 여러 번 본 구간이다. **지금 거래되는 종목만 본 값이다(살아남은 종목).**

[정함 — 고문 판정 12/11 ⑧ A·C 가 정한 것. 계산 전에 적는다]
  판단: 4시간마다(UTC 0·4·…·20시). 그 시각까지의 자료만 쓴다. 무리 = 그 시각 앞 30일 거래대금 순위 1 ~ 30 (이 글) / 31 ~ 100 / 그 밖 (B-3).
  박스: 창(3·7일) 변동폭 (최고 − 최저) ÷ 평균 ≤ 그 종목 앞 30일 같은 길이 창들의 30번째 백분위.
  매수 우위 둘(이 둘뿐)
    B1 창 매수 주도 금액 ÷ 평소 거래대금 ≥ 1 (평소 = 창 시작 전 30일 안에 다 드는 같은 길이 창의 중앙값, 1시간봉 거래대금으로 낸다)
    B2 창 순매수 비율 (B − S) ÷ (B + S) ≥ 그 종목 앞 30일 같은 길이 창들의 70번째 백분위
  사건 = 박스이면서 B1(또는 B2)인 칸 가운데, 같은 종목에서 앞 72시간 안에 사건이 없던 첫 칸. 결과 구간이 겹치지 않는다.
  견줄 칸: 같은 무리·같은 창의 박스이면서 B1·B2 둘 다 아닌 칸(Q1 < 0.5 이고 순매수 비율 ≤ 그 종목 중앙값). 같은 72시간 띄움 규칙. 무리 전체도 함께 적는다.
  사는 값 = 판단 시각 직전 종가. 같은 분에 오름·내림 목표를 다 찍으면 '같이' 로 따로 센다. 뒤 자료 조건은 가격이 있는지만 본다(뒤 체결 파일 조건을 두지 않는다).
  주된 평가: 사건 뒤 1·6·24·72시간 안의 최대 상승(평균·중앙·상위 25%·상위 10%), +3·5·10·20·30% 닿은 비율과 걸린 시간(중앙).
    같은 시간 안의 최대 하락, −3·5·10% 닿은 비율, 최고점 전 최저(중앙)를 같이 적는다. 7일(168시간)은 참고 열.
  판정: 견줄 칸 대비 '오름 닿음 증가(%p)' 와 '내림 닿음 증가(%p)' 를 나란히 적는다. 오름 증가가 내림 증가보다 뚜렷이 클 때만 급등 예측 후보로 본다(둘 다 늘면 흔들림).
  끝 가격·익절·손절·비용은 참고 열로만. ± 는 7일 묶음. 앞 / 뒤 절반, 사건 수, 종목 수, 상위 5종목의 몫. 살아남은 종목만이라는 한계를 표 머리에.
[정함 — 쓰기 세션이 더한 것, 2026-12-11, 계산 전]
  · 무리 1 ~ 30 은 wide_1y.prepare 의 무리 0 이다(상장 30일 지남, 판단하는 날 2025-11-21 ~ 2026-11-20, 뒤 72시간 1시간봉 있음이 함께 들어 있다).
    체결 자료(ticks_min.npz)는 그 달 바스켓(그 달이 시작되기 전에 정한 거래대금 상위 30) 종목의 날만 있으므로, 판단 칸은 '무리 1 ~ 30 이면서 그 달 바스켓' 인 칸이다
    (다음 달 바스켓 때문에 받아 둔 체결을 쓰면 뒤를 보는 거름이 되므로 쓰지 않는다). 무리 1 ~ 30 인데 바스켓 밖이라 빠진 칸 수를 적는다.
  · 박스와 평소는 box_money_hour_1y.hour_box_q3 그대로다(1시간봉, 앞 30일 = 4시간 칸 180개). 창 매수·매도 주도 금액은 체결 자료를 1시간씩 모은 것이고,
    창의 모든 시간에 체결 파일이 있어야 한다(없으면 B1·B2·견줄 칸에서 빠지고, 그 수를 적는다).
  · B2 의 문턱(70번째)과 견줄 칸의 문턱(중앙값)은 4시간 칸마다 잰 같은 길이 창의 순매수 비율 앞 180칸(30일, 그 칸 제외)에서 낸다. 180칸이 다 있어야 낸다.
  · 그 뒤는 1분봉(grid_up.npz)으로 본다. 판단 시각 t 의 뒤 H 시간 = 분 t … t + 60H − 1. 그 분들 가운데 값이 있는 분이 90% 이상이어야 그 H 의 값을 낸다(빈 분은 건너뛴다).
    최대 상승 = 그 사이 최고가 ÷ 사는 값 − 1, 최대 하락 = 최저가 ÷ 사는 값 − 1. 최고점 전 최저 = 최고가가 처음 난 분까지의 최저가 ÷ 사는 값 − 1.
    걸린 시간 = 처음 닿은 분까지(시간). 먼저 닿음은 ±5%·±10%(뒤 72시간)로 적는다 — 오름 먼저 / 내림 먼저 / 같이(같은 분) / 둘 다 안 닿음.
    사건은 뒤 72시간 값이 있어야 센다. 끝 = 마지막으로 값이 있는 분의 종가 ÷ 사는 값 − 1 (참고).
  · 비율의 ± 는 사건을 달력 7일씩 묶어 낸 1.96 × 표준오차이고, 증가(%p)의 ± 는 두 쪽 것을 제곱합한 것이다(두 쪽을 서로 무관하다고 본다).
  · 참고(제3세션의 '거꾸로 보기', 쓰기 세션이 더한 것): 급등 = 판단 칸 가운데 뒤 72시간 최대 상승 ≥ +20% 인 칸에서, 같은 종목 앞 72시간 안에 급등 칸이 없던 첫 칸.
    급등 가운데 그 칸에 박스 · B1(박스 · B2)이 켜져 있던 몫과, 그 칸을 포함한 앞 72시간(칸 18개) 안에 한 번이라도 켜졌던 몫을 적고,
    견줄 값으로 판단 칸 전체에서 같은 몫을 적는다.
  · 창 3·7일 × 줄 다섯(무리 전체 / 박스 전체 / 견줄 칸 / 박스 · B1 / 박스 · B2). 사건이 30개보다 적은 줄은 건수만 적는다.
  훑는 칸: 창 2 × 줄 5 × (최대 상승 4 × 뒤 5 + 최대 하락 4 × 뒤 5 + 최고점 전 최저·끝 2 × 뒤 4 + 닿음 8 × 뒤 4 + 걸린 시간 5 × 뒤 4 + 먼저 닿음 8)
          + 판정 창 2 × 줄 3 × 뒤 4 × 8 + 거꾸로 보기 창 2 × 6.
[첫 계산을 본 뒤 더한 것, 2026-12-11]
  · 판정 표에서 ⑧ B-1 의 기준(오름 증가 ≥ 3%p · 내림 증가 ≤ 1%p, ±3·5·10% 짝)에 드는 칸을 코드로 골라 앞 / 뒤 절반(2026-06-01 로 나눔)으로도 낸다.
    결과를 본 뒤 고르는 칸이라 따로 검증된 것이 아니다.
사용: box_buy_event_1y.py DATA HDIR OUT   (DATA = rf/data, HDIR = 1시간봉 폴더(wide_1y.py 와 같다), OUT 에 ticks_min.npz) → OUT/box_buy_event_1y.md"""
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from accum_ticks_1y import sample_days  # noqa: E402
from box_money_hour_1y import hour_box_q3  # noqa: E402
from wide2_1y import trailing_cut  # noqa: E402
from wide_1y import A, STEP, hour, prepare  # noqa: E402

WINDOWS = (("3일", 72), ("7일", 168))
HORIZONS = (1, 6, 24, 72, 168)
MAIN_H = (1, 6, 24, 72)
UP = (0.03, 0.05, 0.10, 0.20, 0.30)
DN = (0.03, 0.05, 0.10)
FIRST = (0.05, 0.10)
assert all(x in UP and x in DN for x in FIRST)
SPACE = 72 // STEP                                         # 72시간 = 4시간 칸 18개
SURGE = 0.20
ROW_MIN = 30
BACK = 180
MINFRAC = 0.9
KEYS = ("all", "box", "ctrl", "b1", "b2")
UP_MIN, DN_MAX = 0.03, 0.01                                # ⑧ B-1 의 기준(오름 증가 ≥ 3%p · 내림 증가 ≤ 1%p)
TOL = 1e-9                                                 # 문턱 비교의 여유(상대값). 100 × 1.1 이 110.00000000000001 이 되어 정확히 110 에 닿은 것을 놓치던 것을 막는다(2026-12-12 고침)


def space_events(mask, gap=SPACE):
    """칸 차례대로 보며, 앞 gap 칸 안에 사건이 없던 켜진 칸만 남긴다(종목 하나)."""
    out = np.zeros(len(mask), dtype=bool)
    last = -10 ** 9
    for i in np.flatnonzero(mask):
        if i - last > gap:
            out[i] = True
            last = i
    return out


def outcome(H, L, P, start, horizons=HORIZONS, C=None, minfrac=MINFRAC, per_hour=60, ups=UP, dns=DN, firsts=FIRST, tol=TOL):
    """1분봉 고가 H·저가 L(·종가 C)(한 종목), 사는 값 P, 시작 칸 start → {뒤 시간: 값들 dict 또는 None}.
    per_hour = 한 시간에 든 칸 수(1분봉 60, 1시간봉 1 — box_buy_wide_1y 가 1시간봉으로도 쓴다). 걸린 시간은 시간 단위.
    ups · dns · firsts = 닿음과 먼저 닿음을 보는 크기들(firsts 는 ups 와 dns 에 다 들어 있어야 한다).
    닿음 = 고가 ≥ P × (1 + x) × (1 − tol), 저가 ≤ P × (1 − x) × (1 + tol). tol 은 부동소수점 오차만큼의 여유다(tol = 0 이면 2026-12-12 전의 계산)."""
    res = {}
    for hh in horizons:
        n = hh * per_hour
        if start < 0 or start + n > len(H) or not np.isfinite(P) or P <= 0:
            res[hh] = None
            continue
        h, l = H[start:start + n], L[start:start + n]
        fh, fl = np.isfinite(h), np.isfinite(l)
        if (fh & fl).mean() < minfrac or (minfrac > 0 and not (fh & fl).any()):
            res[hh] = None
            continue
        if not (fh & fl).any():                            # minfrac = 0(자료가 있는 것은 따로 확인함)인데 체결이 하나도 없음 → 값이 사는 값에 머문 것으로 본다
            h, l = np.full(n, float(P)), np.full(n, float(P))
        h, l = np.where(np.isfinite(h), h, -np.inf), np.where(np.isfinite(l), l, np.inf)
        top = int(np.argmax(h))
        r = {"up": float(h[top]) / P - 1, "dn": float(l.min()) / P - 1, "pre": float(l[:top + 1].min()) / P - 1, "end": np.nan}
        if C is not None:
            f = np.flatnonzero(np.isfinite(C[start:start + n]))
            if len(f):
                r["end"] = float(C[start + f[-1]]) / P - 1
        for x in ups:
            hit = np.flatnonzero(h >= P * (1 + x) * (1 - tol))
            r[("u", x)] = (hit[0] + 1) / float(per_hour) if len(hit) else np.nan
        for x in dns:
            hit = np.flatnonzero(l <= P * (1 - x) * (1 + tol))
            r[("d", x)] = (hit[0] + 1) / float(per_hour) if len(hit) else np.nan
        for x in firsts:
            a, b = r[("u", x)], r[("d", x)]
            if not (np.isfinite(a) or np.isfinite(b)):
                r[("f", x)] = "none"
            elif np.isfinite(a) and (not np.isfinite(b) or a < b):
                r[("f", x)] = "up"
            elif np.isfinite(b) and (not np.isfinite(a) or b < a):
                r[("f", x)] = "dn"
            else:
                r[("f", x)] = "same"
        res[hh] = r
    return res


def week_rate(days, hits):
    """(날, 0/1) → (비율, 7일 묶음 1.96 × 표준오차). 묶음이 5개보다 적으면 ± 는 nan."""
    days, hits = np.asarray(days), np.asarray(hits, dtype=float)
    n = len(hits)
    if n < 2:
        return (float(hits.mean()) if n else np.nan), np.nan
    p = hits.mean()
    g = days // 7
    sums = np.array([(hits[g == k] - p).sum() for k in np.unique(g)])
    G = len(sums)
    if G < 5:
        return float(p), np.nan
    return float(p), 1.96 * math.sqrt(G / (G - 1.0) * float((sums ** 2).sum())) / n


def diff_rate(ev, ctrl, hh, kind, x):
    """사건들과 견줄 칸의 '뒤 hh 시간 안에 x 에 닿은 비율' 차이 → (차이, ±). ± 는 두 쪽 7일 묶음 ± 의 제곱합."""
    ev, ctrl = [e for e in ev if e[2].get(hh)], [e for e in ctrl if e[2].get(hh)]
    a = week_rate([e[1] for e in ev], [np.isfinite(e[2][hh][(kind, x)]) for e in ev])
    b = week_rate([e[1] for e in ctrl], [np.isfinite(e[2][hh][(kind, x)]) for e in ctrl])
    se = math.sqrt((a[1] if np.isfinite(a[1]) else 0) ** 2 + (b[1] if np.isfinite(b[1]) else 0) ** 2)
    return a[0] - b[0], se


def tick_hours(BUY, SELL, HAVE, k, d0, h0, nh):
    """ticks_min 의 종목 k → 1시간봉 칸(h0 부터 nh 개)마다 매수 주도 금액, 매도 주도 금액, 체결 파일 있음."""
    hb, hs, hv = np.zeros(nh), np.zeros(nh), np.zeros(nh, dtype=bool)
    start_h = d0 * 24 - h0
    for dd in np.flatnonzero(HAVE[k]):
        a = start_h + dd * 24
        if 0 <= a and a + 24 <= nh:
            hb[a:a + 24] = BUY[k, dd * 1440:(dd + 1) * 1440].reshape(24, 60).sum(1)
            hs[a:a + 24] = SELL[k, dd * 1440:(dd + 1) * 1440].reshape(24, 60).sum(1)
            hv[a:a + 24] = True
    return hb, hs, hv


def window_flow(hb, hs, hv, t, w, back=BACK):
    """판단 시각 t 마다 창 w 시간의 매수 주도 금액 B, 순매수 비율, 그 70번째·50번째 문턱(앞 back 칸). 창 시간이 다 있어야 낸다."""
    cb, cs, cv = (np.concatenate(([0.0], np.cumsum(x))) for x in (hb, hs, hv.astype(float)))
    te = np.arange(w + (t[0] - w) % STEP, t[-1] + 1, STEP)
    okw = (cv[te] - cv[te - w]) == w
    Bw, Sw = np.where(okw, cb[te] - cb[te - w], np.nan), np.where(okw, cs[te] - cs[te - w], np.nan)
    with np.errstate(all="ignore"):
        nr = np.where(Bw + Sw > 0, (Bw - Sw) / (Bw + Sw), np.nan)
    hi70, med50 = trailing_cut(nr[None, :], back, 70)[0], trailing_cut(nr[None, :], back, 50)[0]
    pos = (t - te[0]) // STEP
    return Bw[pos], nr[pos], hi70[pos], med50[pos]


def main(DATA, HDIR, OUT):
    d = prepare(HDIR)
    names, H, L, C, cumC, cumV, t, day, G = (d[k] for k in ("names", "H", "L", "C", "cumC", "cumV", "t", "day", "G"))
    z, u = np.load(OUT / "ticks_min.npz"), np.load(DATA / "grid_up.npz")
    tcoins, d0 = [str(c) for c in z["coins"]], int(z["day0"])
    BUY, SELL, HAVE = z["buy"], z["sell"], z["have"]
    ucoins, T0 = [str(c) for c in u["coins"]], int(u["t0"])
    UH, UL, UC = u["H"], u["L"], u["C"]
    samp = sample_days(json.loads((DATA / "baskets.json").read_text(encoding="utf-8")))
    h0, nh = hour(A), H.shape[1]
    off_m = h0 * 60 - T0                                   # 1시간봉 칸 i 의 첫 분 = 1분봉의 i × 60 + off_m
    in_g = [i for i in range(len(names)) if (G[i] == 0).any()]
    print("  무리 1 ~ 30 에 한 번이라도 든 종목 %d" % len(in_g), flush=True)
    flows = {}
    for i in in_g:
        c = names[i]
        if c in tcoins:
            flows[i] = tick_hours(BUY, SELL, HAVE, tcoins.index(c), d0, h0, nh)
    md_rows = {}
    for wn, w in WINDOWS:
        box_all, q3_all, val_all = hour_box_q3(H, L, C, cumC, cumV, t, w)
        rows = {k: [] for k in KEYS}
        cov = {"g0": 0, "g0_out": 0, "base": 0, "box": 0, "box_tick": 0, "no_min": 0, "no_after": 0}
        surge, base_on = [], {"box": 0, "b1": 0, "b2": 0, "b1_72": 0, "b2_72": 0, "n": 0}
        for i in in_g:
            c = names[i]
            g0 = G[i] == 0
            ins = g0 & np.isin(day, np.fromiter(samp.get(c, ()), dtype=np.int64))
            cov["g0"] += int(g0.sum())
            cov["g0_out"] += int((g0 & ~ins).sum())
            if not ins.any():
                continue
            box, q3, val = box_all[i], q3_all[i], val_all[i]
            if i in flows:
                Bt, nrt, hi, me = window_flow(*flows[i], t, w)
            else:
                Bt = nrt = hi = me = np.full(len(t), np.nan)
            with np.errstate(all="ignore"):
                q1 = Bt / (val / q3)
            tick = np.isfinite(q1) & np.isfinite(nrt)
            with np.errstate(invalid="ignore"):
                masks = {"all": ins, "box": ins & box, "ctrl": ins & box & tick & (q1 < 0.5) & np.isfinite(me) & (nrt <= me),
                         "b1": ins & box & tick & (q1 >= 1.0), "b2": ins & box & tick & np.isfinite(hi) & (nrt >= hi)}
            cov["base"] += int(ins.sum())
            cov["box"] += int(masks["box"].sum())
            cov["box_tick"] += int((masks["box"] & tick).sum())
            if c not in ucoins:
                cov["no_min"] += int(ins.sum())
                continue
            ku = ucoins.index(c)
            for key, m in masks.items():
                for j in np.flatnonzero(space_events(m)):
                    st = int(t[j] * 60 + off_m)
                    o = outcome(UH[ku], UL[ku], float(UC[ku, st - 1]) if st >= 1 else np.nan, st, C=UC[ku])
                    if o[72] is None:
                        cov["no_after"] += key == "all"
                        continue
                    rows[key].append((c, int(day[j]), o))
            # 거꾸로 보기
            up72 = np.full(len(t), np.nan)
            for j in np.flatnonzero(ins):
                st = int(t[j] * 60 + off_m)
                o = outcome(UH[ku], UL[ku], float(UC[ku, st - 1]) if st >= 1 else np.nan, st, horizons=(72,))
                if o[72] is not None:
                    up72[j] = o[72]["up"]
            have = ins & np.isfinite(up72)
            cb1, cb2 = (np.concatenate(([0], np.cumsum(masks[k]))) for k in ("b1", "b2"))
            jj = np.arange(len(t))
            lo = np.maximum(jj - SPACE, 0)
            b1_72, b2_72 = (cb1[jj + 1] - cb1[lo]) > 0, (cb2[jj + 1] - cb2[lo]) > 0
            base_on["n"] += int(have.sum())
            for k, m in (("box", masks["box"]), ("b1", masks["b1"]), ("b2", masks["b2"]), ("b1_72", b1_72), ("b2_72", b2_72)):
                base_on[k] += int((have & m).sum())
            with np.errstate(invalid="ignore"):
                for j in np.flatnonzero(space_events(have & (up72 >= SURGE - TOL))):
                    surge.append((bool(masks["box"][j]), bool(masks["b1"][j]), bool(masks["b2"][j]), bool(b1_72[j]), bool(b2_72[j])))
        md_rows["창 " + wn] = (rows, cov, surge, base_on)
        print("  창 %s 끝: %s %s" % (wn, {k: len(v) for k, v in rows.items()}, cov), flush=True)
    write(OUT, md_rows)


def cov_top30(cov):
    pct = lambda v: "%.1f%%" % (100 * v) if np.isfinite(v) else "-"
    fmt = lambda v: format(v, ",")
    return ("판단 칸(띄움 전): 무리 1 ~ 30 %s칸 가운데 그 달 바스켓 밖이라 빠진 칸 %s. 남은 %s칸 가운데 박스 %s칸, 그 가운데 창 전체에 체결이 있어 B1·B2 를 잴 수 있는 칸 %s (%s). "
            "1분봉이 없는 종목의 칸 %s, 뒤 72시간 1분봉이 모자라 빠진 무리 전체 사건 %s." % (
                fmt(cov["g0"]), fmt(cov["g0_out"]), fmt(cov["base"]), fmt(cov["box"]), fmt(cov["box_tick"]), pct(cov["box_tick"] / max(1, cov["box"])), fmt(cov["no_min"]), fmt(cov["no_after"])))


HEAD_TOP30 = ["## 박스 + 매수 우위 사건 뒤 — 정해진 시간 안에 어디까지 (고문 판정 12/11 ⑧ B-2, 2026-12-11) [탐색]", "",
              "**살아남은 종목만 본 값이다(지금 거래되는 종목).** 무리 = 그 시각 앞 30일 거래대금 순위 1 ~ 30 이면서 그 달 바스켓(체결 자료가 있는 종목). 4시간마다 판단하고, 같은 종목에서 72시간 안에 다시 세지 않는다.",
              "정의는 계산 전에 `box_buy_event_1y.py` 머리에 적었다. 사는 값은 판단 시각 직전 1분봉 종가이고, 그 뒤는 1분봉 고가·저가로 본다. ± 는 사건을 달력 7일씩 묶어 낸 1.96 × 표준오차다.",
              "끝 가격은 참고 열이다 — 주된 값은 정해진 시간 안의 최대 상승과 같은 시간의 최대 하락이다.", ""]


def write(OUT, md_rows, head=HEAD_TOP30, grp="1 ~ 30위", cov_text=cov_top30, fname="box_buy_event_1y.md"):
    """md_rows = {절 이름: (줄마다 사건들, 덮음 셈, 급등들, 판단 칸 셈)} → OUT/fname. box_buy_wide_1y.py(31위 밖)도 이것을 쓴다."""
    split = hour("2026-06-01") // 24
    LAB = {"all": "무리 전체(%s)" % grp if grp else "무리 전체", "box": "박스 전체", "ctrl": "견줄 칸(박스 · 매수 우위 아님)", "b1": "박스 · B1(매수 주도 ≥ 평소 거래대금)", "b2": "박스 · B2(순매수 비율 ≥ 70번째)"}
    fmt = lambda v: format(v, ",")
    pct = lambda v: "%.1f%%" % (100 * v) if np.isfinite(v) else "-"
    md = list(head)

    def four(v, low=False):
        if len(v) < ROW_MIN:
            return "-"
        q = (25, 10) if low else (75, 90)
        return "%s / %s / %s / %s" % (pct(v.mean()), pct(np.median(v)), pct(np.percentile(v, q[0])), pct(np.percentile(v, q[1])))

    for wn, (rows, cov, surge, base_on) in md_rows.items():
        md += ["### %s" % wn, "", cov_text(cov), "",
               "| 줄 | 사건 | 종목 | 상위 5종목의 몫 | 앞 / 뒤 절반 사건 |", "|---|---|---|---|---|"]
        for key, lab in LAB.items():
            ev = rows[key]
            cs = {}
            for e in ev:
                cs[e[0]] = cs.get(e[0], 0) + 1
            top5 = sum(sorted(cs.values(), reverse=True)[:5])
            fr = sum(1 for e in ev if e[1] < split)
            md.append("| %s | %s | %d | %s | %d / %d |" % (lab, fmt(len(ev)), len(cs), pct(top5 / max(1, len(ev))), fr, len(ev) - fr))
        md += ["", "**최대 상승** (평균 / 중앙 / 상위 25% / 상위 10%)", "",
               "| 줄 | 1시간 | 6시간 | 24시간 | 72시간 | 168시간(참고) |", "|---|---|---|---|---|---|"]
        for key, lab in LAB.items():
            ev = rows[key]
            if len(ev) < ROW_MIN:
                md.append("| %s | %d건 | | | | |" % (lab, len(ev)))
                continue
            md.append("| %s | %s |" % (lab, " | ".join(four(np.array([e[2][hh]["up"] for e in ev if e[2].get(hh)])) for hh in HORIZONS)))
        md += ["", "**최대 하락** (평균 / 중앙 / 아래 25% / 아래 10%)", "",
               "| 줄 | 1시간 | 6시간 | 24시간 | 72시간 | 168시간(참고) |", "|---|---|---|---|---|---|"]
        for key, lab in LAB.items():
            ev = rows[key]
            if len(ev) < ROW_MIN:
                continue
            md.append("| %s | %s |" % (lab, " | ".join(four(np.array([e[2][hh]["dn"] for e in ev if e[2].get(hh)]), low=True) for hh in HORIZONS)))
        md += ["", "**최고점 전 최저(중앙) · 끝(중앙, 참고)**", "",
               "| 줄 | 1시간 | 6시간 | 24시간 | 72시간 |", "|---|---|---|---|---|"]
        for key, lab in LAB.items():
            ev = rows[key]
            if len(ev) < ROW_MIN:
                continue
            md.append("| %s | %s |" % (lab, " | ".join("%s · %s" % (pct(np.median([e[2][hh]["pre"] for e in ev if e[2].get(hh)])),
                                                                    pct(np.nanmedian([e[2][hh]["end"] for e in ev if e[2].get(hh)] or [np.nan]))) for hh in MAIN_H)))
        md += ["", "**닿은 비율** — 오름 +3 / +5 / +10 / +20 / +30%, 내림 −3 / −5 / −10%. 걸린 시간은 닿은 사건이 10개 이상일 때의 중앙(시간)", "",
               "| 줄 | 뒤 | 오름 닿음 | 내림 닿음 | 걸린 시간 +3 / +5 / +10 / +20 / +30% |", "|---|---|---|---|---|"]
        for key, lab in LAB.items():
            ev = rows[key]
            if len(ev) < ROW_MIN:
                continue
            for hh in MAIN_H:
                ee = [e[2][hh] for e in ev if e[2].get(hh)]
                ups = " / ".join(pct(np.mean([np.isfinite(r[("u", x)]) for r in ee])) for x in UP)
                dns = " / ".join(pct(np.mean([np.isfinite(r[("d", x)]) for r in ee])) for x in DN)
                tts = []
                for x in UP:
                    v = [r[("u", x)] for r in ee if np.isfinite(r[("u", x)])]
                    tts.append("%.1f" % np.median(v) if len(v) >= 10 else "-")
                md.append("| %s | %d시간 | %s | %s | %s |" % (lab, hh, ups, dns, " / ".join(tts)))
        md += ["", "**판정 — 견줄 칸 대비 증가(%p)**: 오름 닿음 증가 / 내림 닿음 증가 (± 는 7일 묶음). 오름 증가가 내림 증가보다 뚜렷이 클 때만 후보로 본다.", "",
               "| 줄 | 뒤 | +3% / −3% | +5% / −5% | +10% / −10% | +20% | +30% |", "|---|---|---|---|---|---|---|"]
        ctrl = rows["ctrl"]
        picked = []
        for key in ("b1", "b2", "box"):
            ev = rows[key]
            if len(ev) < ROW_MIN or len(ctrl) < ROW_MIN:
                md.append("| %s | - | %d건(견줄 칸 %d건) | | | | |" % (LAB[key], len(ev), len(ctrl)))
                continue
            for hh in MAIN_H:
                md.append("| %s | %d시간 | %s / %s | %s / %s | %s / %s | %s | %s |" % ((LAB[key], hh) + tuple(
                    "%+.1f ± %.1f" % tuple(100 * v for v in diff_rate(ev, ctrl, hh, kind, x)) for kind, x in
                    (("u", 0.03), ("d", 0.03), ("u", 0.05), ("d", 0.05), ("u", 0.10), ("d", 0.10), ("u", 0.20), ("u", 0.30)))))
                for x in DN:
                    du, dd = diff_rate(ev, ctrl, hh, "u", x)[0], diff_rate(ev, ctrl, hh, "d", x)[0]
                    if du >= UP_MIN and dd <= DN_MAX:
                        picked.append((key, hh, x))
        md += ["", "**B-1 기준(오름 증가 ≥ 3%p · 내림 증가 ≤ 1%p, ±3·5·10%)에 드는 칸 — 앞 / 뒤 절반(2026-06-01 로 나눔)**. 계산 뒤 기준으로 고른 칸이라 따로 검증된 것이 아니다.", ""]
        if not picked:
            md.append("없음.")
        else:
            md += ["| 줄 | 뒤 | ±x | 전체: 오름 / 내림 증가 | 앞 절반 | 뒤 절반 | 사건(앞 / 뒤) |", "|---|---|---|---|---|---|---|"]
            for key, hh, x in picked:
                ev = rows[key]
                cells = []
                for part in (None, 0, 1):
                    f = (lambda e: True) if part is None else (lambda e, p=part: (e[1] >= split) == bool(p))
                    a, b = [e for e in ev if f(e)], [e for e in ctrl if f(e)]
                    u, d = diff_rate(a, b, hh, "u", x), diff_rate(a, b, hh, "d", x)
                    cells.append("%+.1f ± %.1f / %+.1f ± %.1f" % (100 * u[0], 100 * u[1], 100 * d[0], 100 * d[1]))
                fr = sum(1 for e in ev if e[1] < split)
                md.append("| %s | %d시간 | %d%% | %s | %s / %s |" % (LAB[key], hh, round(100 * x), " | ".join(cells), fr, len(ev) - fr))
        md += ["", "**먼저 닿음(뒤 72시간)** — 오름 먼저 / 내림 먼저 / 같이(같은 분) / 둘 다 안 닿음", "",
               "| 줄 | ±5% | ±10% |", "|---|---|---|"]
        for key, lab in LAB.items():
            ev = rows[key]
            if len(ev) < ROW_MIN:
                continue
            cells = []
            for x in FIRST:
                f = [e[2][72][("f", x)] for e in ev]
                cells.append(" / ".join(pct(f.count(s) / len(f)) for s in ("up", "dn", "same", "none")))
            md.append("| %s | %s |" % (lab, " | ".join(cells)))
        n_s, nb = len(surge), max(1, base_on["n"])
        sh = lambda k: pct(sum(s[k] for s in surge) / max(1, n_s))
        md += ["", "참고(거꾸로 보기, 쓰기 세션이 더한 것): 뒤 72시간 최대 상승 ≥ +20%% 인 급등 칸(같은 종목 72시간 띄움) %d개 가운데, 그 칸에 박스 %s · 박스 · B1 %s · 박스 · B2 %s, "
               "그 칸을 포함한 앞 72시간 안에 박스 · B1 이 켜졌던 몫 %s · 박스 · B2 %s. 견줄 값(판단 칸 %s개 전체): 박스 %s · B1 %s · B2 %s, 앞 72시간 안 B1 %s · B2 %s." % (
                   n_s, sh(0), sh(1), sh(2), sh(3), sh(4), fmt(base_on["n"]), pct(base_on["box"] / nb), pct(base_on["b1"] / nb), pct(base_on["b2"] / nb),
                   pct(base_on["b1_72"] / nb), pct(base_on["b2_72"] / nb)), ""]
    (OUT / fname).write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
