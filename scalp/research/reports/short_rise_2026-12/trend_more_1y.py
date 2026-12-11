# -*- coding: utf-8 -*-
"""변화의 방향 보강 — '좋아져 가는 모습 뒤가 나쁘다' 가 지난 수익·흔들림을 달리 적은 것인지 가른다. 업비트 체결 1년치, 고문 판정 2026-12-10 ② D 순서 마. [탐색]

trend_1y.md 에서 켜진 T 가 많을수록 그 뒤가 나빴다. T2·T3·T8 은 가격의 길만으로 정해지므로, 그것이 '이미 오른 종목은 되돌린다' 와 같은 말인지,
지난 수익과 흔들림이 같은 칸끼리 견줘도 남는 것이 있는지 본다. 여기서 나온 것을 돈에 바로 쓰지 않는다. 호가는 없다.

[정함 — 고문 판정 12/10 ② D 마 가 정한 것. 계산 전에 적는다]
  a. 통제: 창 수익 세 무리(그 시각 바스켓 종목들 사이의 3분의 1씩) × 변동폭 세 무리의 아홉 칸마다 (겹친 개수 3 이상) − (1 이하). 창 수익 다섯 무리만의 결과도.
  b. 같은 종목의 1년 평균을 뺀 값으로도.
  c. ± 를 주 단위 묶음으로도. 절반 경계(6/1) 앞 사흘 칸은 뺀다. 겹친 개수 줄의 기준은 여덟 T 가 모두 있는 같은 칸으로.
     뒤 창의 15분 칸이 5% 넘게 비면 그 칸을 빼고 뺀 수를 적는다.
  d. T1 을 둘로: T1a 매도 주도 금액 감소, T1b 매수 주도 금액 증가(금액 ÷ 그 종목 앞 30일 같은 길이 토막의 중앙값). 네 짝.
  e. 변화의 때: 앞 → 가운데, 가운데 → 뒤를 각각 줄어듦·그대로·늘어남(그 종목 앞 30일 같은 변화의 아래·위 3분의 1 선)으로 나눈 3 × 3.
     재는 값 넷(매도 금액·매수 금액·변동폭·저점), 창 둘(24·72시간)만.
  f. 위쪽 수렴형 = T3 켜짐 + 세 토막 최고가의 (최대 − 최소) ≤ 창 전체 폭의 20%. 창 수익 가운데 무리 안에서 따로.
  g. 겹친 개수별 네 숫자(x = 2·5%, 뒤 6·24시간)를 변동폭 묶음 안에서.
     네 숫자 = +x 먼저 / −x 먼저 / 둘 다 안 닿음 / 안 닿은 것의 끝 평균. 맞대칭 청산 어림 = x × (오름 먼저 − 내림 먼저) + 안 닿음 × 그 끝 평균.
  h. '여섯 번에 한 번' 은 서로 무관한 값일 때의 이야기다. '켜진 비율' 을 기준으로 삼는다.
[정함 — 쓰기 세션이 더한 것, 2026-12-10, 계산 전]
  · T1 ~ T8, 창(24시간·72시간·7일·14일), 15분 칸, 그 뒤(6·24·72시간)는 trend_1y.py 그대로다. 주로 보는 것은 뒤 24시간 끝 가격이다.
  · 창 수익 = 판단 시각의 값 ÷ 창이 시작할 때의 값 − 1. 무리는 15분 칸마다, 그 칸에서 쓸 수 있는 표본 종목들(그 달 바스켓) 사이의 순위로 나눈다. 종목이 9개보다 적은 칸은 뺀다.
  · 변동폭 세 무리 = 창의 (최고 − 최저) ÷ 평균이 그 종목 직전 30일 값의 30번째·70번째 백분위 아래 / 사이 / 위(long_window_1y.tercile — 지금까지의 '덜 흔들림' 과 같은 것).
  · (3 이상) − (1 이하) 는 같은 날·같은 칸 안에서 낸 평균의 차이다. 날마다 두 쪽 모두 칸이 4개 이상인 날만 쓴다.
  · b: 끝 가격에서 그 종목의 표본 칸 전체 평균(같은 뒤)을 뺀 값으로 같은 표를 낸다 — 늘 약한 종목·늘 센 종목의 몫을 덜어낸다. 1년 전체의 평균이라 뒤 시점의 값이 섞인다(묘사용).
  · c 의 빈 칸: 그 뒤 72시간의 15분 칸 288개 가운데 거래가 한 번도 없는 칸이 5% 를 넘으면(15개 이상) 뺀다. 세 뒤(6·24·72시간)에 같은 칸을 쓴다.
    trend_1y.py 의 '12시간 넘게 끊긴 칸' 보다 엄한 기준이다. ± 는 7일 묶음만 적는다.
  · d: T1a 켜짐 = 매도 주도 금액이 앞 > 가운데 > 뒤, T1b 켜짐 = 매수 주도 금액이 앞 < 가운데 < 뒤. 반대는 부등호를 뒤집은 것. 네 짝 = (T1a, T1b) 가 (켜짐, 켜짐) / (켜짐, 아님) / (아님, 켜짐) / (아님, 아님).
    크기는 뒤 토막의 금액 ÷ 그 종목 직전 30일 같은 길이 토막 금액의 중앙값으로 적는다(1 = 평소).
  · e: 변화 = 로그(뒤 토막 ÷ 앞 토막). 저점은 로그(뒤 토막 최저가 ÷ 앞 토막 최저가). 문턱은 그 변화의 직전 30일 값의 33.3·66.7 백분위.
  · f: 세 토막의 최고가가 서로 비슷한데(창 폭의 20% 안) 최저가는 줄곧 높아진 것 — 고점은 눌려 있고 저점이 올라오는 모습.
  · g: 같은 15분 칸에 +x 와 −x 를 다 찍고 1분봉으로도 못 가른 것은 내림 먼저로 센다. 뒤가 자료 밖인 칸은 뺀다.
  훑는 칸: a (9 + 5) × 창 4, b 8 × 창 4, d 8 × 창 4, e 9 × 재는 값 4 × 창 2, f 3 × 창 4, g 18 × 4 × 창 4. 표만 남긴다(체결 원자료·가공자료는 올리지 않는다).
[더함 — 고문 판정 12/10 ③ F-3, 2026-12-10: 'M4 도 같은 네 숫자로 적는다']
  · g 의 표에 M4(큰 주문의 순매수 비율, 그 창)의 낮음·가운데·높음 줄을 더한다. 묶음은 buy_style_1y 와 같이 그 종목 직전 30일 값의 30·70 백분위. 큰 주문의 문턱이 없는 날이 걸친 칸은 뺀다.
    그 밖의 계산은 그대로다(다른 표의 숫자는 #630 과 같다). 훑는 칸 +9 × 4 × 창 4.
[고침 — 고문 판정 12/11 ① C 다(제3세션 지적: 미래 참조), 2026-12-11. 다시 돌리기 전에 적는다. 고치기 전의 표는 trend_more_1y_630.md 에 그대로 둔다]
  · 창 수익 무리(a 의 세 무리, 다섯 무리)를 판단 시각까지의 자료가 있는 모든 칸으로 나눈다 — 그 시각 표본 종목 가운데 창 수익이 있는 것 전부.
    전에는 뒤 72시간이 온전한 칸만 놓고 나눴다(뒤를 보고 거른 셈). 뒤 자료의 유효성은 성과를 셀 때만 쓴다.
  · 뒤 자료 규칙을 price_levels_1y·box_money_1y 와 같게 한다: 뒤 72시간에 체결 파일이 없는 날이 걸친 칸과 거래 없는 분이 12시간 넘게 이어진 칸(trend_1y.long_gap_after)만 뺀다.
    c 의 '15분 칸이 5% 넘게 비면 뺀다' 는 쓰지 않는다(고문 판정 12/10 ④ B-4).
  · 그 밖의 정의·문턱·표는 그대로다. 주로 본 줄(a 의 아홉 칸, 겹친 개수 (3 이상) − (1 이하), e, g)이 얼마나 달라졌는지 결과 글에 적는다.
사용: trend_more_1y.py DATA OUT   (OUT 에 ticks_min.npz·big_min.npz — trend_1y.py 와 같다) → OUT/trend_more_1y.md"""
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from accum_ticks_1y import SPLIT, mi, rolling_ext, sample_days, trailing_quantiles  # noqa: E402
from long_window_1y import tercile  # noqa: E402
from trend_1y import BLK, HORIZONS, TS, WINDOWS, Acc, blocks, day_values, first_touch, long_gap_after, outcomes, pct, segments, trend_flags, week_ci  # noqa: E402

PER_DAY = 1440 // BLK
EMPTY_SHARE = 0.05
RET_T = ("창 수익 낮음", "창 수익 가운데", "창 수익 높음")
RNG_T = ("덜 흔들림", "가운데", "많이 흔들림")
CH_T = ("줄어듦", "그대로", "늘어남")
E_MEAS = (("sell", "매도 주도 금액"), ("buy", "매수 주도 금액"), ("rng", "변동폭"), ("low", "저점"))
E_WINDOWS = ("24시간", "72시간")
G_X = (0.02, 0.05)
G_H = ("6시간", "24시간")
MIN_COINS = 9


def empty_after(tr, nb, n=HORIZONS[-1][1], share=EMPTY_SHARE):
    """15분 칸 q 마다, 그 뒤 n 칸 가운데 거래가 한 번도 없는 칸이 share 를 넘나. → bool(길이 nb + 1). 뒤가 자료 밖이면 거짓."""
    tr = np.asarray(tr[:nb * BLK], dtype=bool).reshape(nb, BLK)
    c = np.concatenate(([0], np.cumsum(~tr.any(1))))
    out = np.zeros(nb + 1, dtype=bool)
    q = np.arange(nb + 1)
    ok = q + n <= nb
    out[ok] = (c[q[ok] + n] - c[q[ok]]) > share * n
    return out


def window_extras(bk, n):
    """창 n 칸의 값들(길이 nb + 1): 창 수익 ret, 변동폭 rng, 세 토막의 매도·매수 금액과 최고가·최저가, 위쪽 수렴(conv)."""
    nb, m = bk["nb"], n // 3
    q = np.arange(nb + 1)
    sh = lambda a, s: np.concatenate((np.full(s, np.nan), a[:len(a) - s])) if s else a
    a = np.maximum(q - n, 0)
    ok = (q >= n) & ((bk["cV"][q] - bk["cV"][a]) == n * BLK)
    hi = np.concatenate(([np.nan], rolling_ext(bk["Hb"], n, True)))
    lo = np.concatenate(([np.nan], rolling_ext(bk["Lb"], n, False)))
    hi_m = np.concatenate(([np.nan], rolling_ext(bk["Hb"], m, True)))
    lo_m = np.concatenate(([np.nan], rolling_ext(bk["Lb"], m, False)))
    out = {}
    with np.errstate(all="ignore"):
        mean = (bk["cC"][q] - bk["cC"][a]) / (n * BLK)
        out["ret"] = np.where(ok, bk["P"] / sh(bk["P"], n) - 1, np.nan)
        out["rng"] = np.where(ok & (mean > 0), (hi - lo) / mean, np.nan)
        S, B, HI, LO = [], [], [], []
        for seg in range(3):                                                       # 0 = 앞, 1 = 가운데, 2 = 뒤
            back = (2 - seg) * m
            b_, a_ = np.maximum(q - back, 0), np.maximum(q - back - m, 0)
            S.append(np.where(ok, bk["cS"][b_] - bk["cS"][a_], np.nan))
            B.append(np.where(ok, bk["cB"][b_] - bk["cB"][a_], np.nan))
            HI.append(np.where(ok, sh(hi_m, back), np.nan))
            LO.append(np.where(ok, sh(lo_m, back), np.nan))
        out["S"], out["B"], out["HI"], out["LO"] = S, B, HI, LO
        spread = np.maximum(np.maximum(HI[0], HI[1]), HI[2]) - np.minimum(np.minimum(HI[0], HI[1]), HI[2])
        out["flat_top"] = np.where(ok & (hi > lo), spread <= 0.2 * (hi - lo), False)
        out["seg_rng"] = [np.where(ok & (mean > 0), (HI[k] - LO[k]) / mean, np.nan) for k in range(3)]
    return out


def tier3(x, lo=100.0 / 3, hi=200.0 / 3):
    """값 → 그 종목 직전 30일(그날 제외) 값의 아래·위 3분의 1 선으로 나눈 0·1·2. 문턱이 없으면 −1."""
    a, b = trailing_quantiles(x[:-1], PER_DAY, 30, lo=lo, hi=hi)
    a, b = np.append(a, np.nan), np.append(b, np.nan)
    ok = np.isfinite(x) & np.isfinite(a) & np.isfinite(b)
    with np.errstate(invalid="ignore"):
        t = np.where(x <= a, 0, np.where(x >= b, 2, 1))
    return np.where(ok, t, -1)


def trailing_median(x):
    a, _b = trailing_quantiles(x[:-1], PER_DAY, 30, lo=50, hi=50)
    return np.append(a, np.nan)


def cross_groups(vals, ok, k):
    """vals(종목 수 × 칸 수)의 칸마다, 쓸 수 있는 종목들 사이의 순위로 k 무리(0 … k − 1). 종목이 MIN_COINS 보다 적은 칸과 못 쓰는 곳은 −1."""
    v = np.where(ok, vals, np.nan)
    n = np.isfinite(v).sum(0)
    order = np.argsort(np.argsort(np.where(np.isfinite(v), v, np.inf), axis=0), axis=0).astype(float)   # 0 … n − 1
    with np.errstate(all="ignore"):
        g = np.floor(order * k / np.maximum(n, 1)[None, :])
    g = np.where(np.isfinite(v) & (n[None, :] >= MIN_COINS), np.minimum(g, k - 1), -1)
    return g.astype(np.int8)


def pair_diff(a, b, h="24시간"):
    """두 무리의 날마다 평균의 차이(a − b). 두 쪽 모두 칸이 4개 이상인 날만. → (평균, 7일 묶음 1.96 × 표준오차, 날 수)"""
    v = [(d, x[0] / x[1] - b.day[h][d][0] / b.day[h][d][1]) for d, x in a.day[h].items() if x[1] >= 4 and d in b.day[h] and b.day[h][d][1] >= 4]
    if len(v) < 10:
        return float("nan"), float("nan"), len(v)
    return float(np.mean([y for _d, y in v])), week_ci(sorted(v)), len(v)


def pm(mean, ci):
    if not np.isfinite(mean):
        return "-"
    return pct(mean) + ("" if not np.isfinite(ci) else " ± %.2f" % (100 * ci))


def vs_base(acc, base, h="24시간", split_day=None, which=None):
    v = day_values(acc, base, h, split_day, which)
    if len(v) < 10:
        return "-"
    return pm(float(np.mean([y for _d, y in v])), week_ci(v))


class Four:
    """네 숫자를 모은다: 오름 먼저, 내림 먼저(같은 칸·같은 분 포함), 안 닿음, 안 닿은 것의 끝 합."""

    def __init__(self):
        self.c = [0, 0, 0]
        self.e = 0.0

    def add(self, first, end, m):
        f = first[m]
        ok = f != -9
        f, e = f[ok], end[m][ok]
        none = np.isnan(f)
        self.c[0] += int((f == 1).sum()); self.c[1] += int(((f == -1) | (f == 0)).sum()); self.c[2] += int(none.sum())
        self.e += float(np.nansum(e[none]))

    def text(self, x):
        n = sum(self.c)
        if n < 200:
            return "-"
        up, dn, no = self.c[0] / n, self.c[1] / n, self.c[2] / n
        e = self.e / self.c[2] if self.c[2] else 0.0
        return "%.0f%% / %.0f%% / %.0f%% / %s → %s" % (100 * up, 100 * dn, 100 * no, pct(e), pct(x * (up - dn) + no * e))


def main(DATA, OUT):
    z, zb, u = np.load(OUT / "ticks_min.npz"), np.load(OUT / "big_min.npz"), np.load(DATA / "grid_up.npz")
    coins, d0 = [str(c) for c in z["coins"]], int(z["day0"])
    BUY, SELL, HAVE, BIGB, BIGS, THR = z["buy"], z["sell"], z["have"], zb["bigb"], zb["bigs"], zb["thr"]
    ucoins, T0 = [str(c) for c in u["coins"]], int(u["t0"])
    UC, UH, UL, UTR = u["C"], u["H"], u["L"], u["TR"]
    samp = sample_days(json.loads((DATA / "baskets.json").read_text(encoding="utf-8")))
    off = d0 * 1440 - T0
    nmin = min(BUY.shape[1], UC.shape[1] - off)
    nb = nmin // BLK
    qday = (np.arange(nb + 1) * BLK) // 1440 + d0
    split_day = mi(SPLIT) // 1440
    Cbtc = UC[ucoins.index("KRW-BTC"), off:off + nmin]
    W = dict(WINDOWS)

    def frame(k):
        ku = ucoins.index(coins[k])
        bk = blocks(UC[ku, off:off + nmin], UH[ku, off:off + nmin], UL[ku, off:off + nmin], BUY[k, :nmin], SELL[k, :nmin], BIGB[k, :nmin], BIGS[k, :nmin],
                    np.repeat(HAVE[k], 1440)[:nmin], np.repeat(np.isfinite(THR[k]), 1440)[:nmin], Cbtc)
        in_s = np.isin(qday, np.fromiter(samp.get(coins[k], ()), dtype=np.int64))
        return ku, bk, in_s

    # 1번째 돌기: 종목마다의 창 수익과 쓸 수 있는 칸 → 그 시각 종목들 사이의 무리
    RET = {w: np.full((len(coins), nb + 1), np.nan, dtype=np.float32) for w in W}
    USE = {w: np.zeros((len(coins), nb + 1), dtype=bool) for w in W}
    n_before = n_nofile = n_gap = 0
    qq0 = np.arange(nb + 1)
    h72 = HORIZONS[-1][1]
    KEEP = np.zeros((len(coins), nb + 1), dtype=bool)
    for k in range(len(coins)):
        ku, bk, in_s = frame(k)
        files_after = (qq0 + h72 <= nb) & ((bk["cV"][np.minimum(qq0 + h72, nb)] - bk["cV"][qq0]) == h72 * BLK)      # 뒤 72시간의 모든 분에 체결 파일이 있다
        gap = long_gap_after(UTR[ku, off:off + nmin], nb)
        P = bk["P"]
        has_after = np.zeros(nb + 1, dtype=bool)
        has_after[:nb - HORIZONS[-1][1] + 1] = np.isfinite(P[:nb - HORIZONS[-1][1] + 1])
        cand = in_s & has_after
        n_before += int(cand.sum()); n_nofile += int((cand & ~files_after).sum()); n_gap += int((cand & files_after & gap).sum())
        KEEP[k] = cand & files_after & ~gap
        for w, n in W.items():
            ex = window_extras(bk, n)
            RET[w][k] = ex["ret"]
            USE[w][k] = in_s & np.isfinite(ex["ret"])                                   # 무리는 판단 시각까지의 값만으로(뒤 자료는 성과를 셀 때만)
    G3 = {w: cross_groups(RET[w], USE[w], 3) for w in W}
    G5 = {w: cross_groups(RET[w], USE[w], 5) for w in W}
    del RET
    print("  무리 나눔 끝", flush=True)

    mk = lambda: {w: {} for w in W}
    ALL8, CNT, CNTD, ALL8D = {w: Acc() for w in W}, mk(), mk(), {w: Acc() for w in W}
    A9, A5, L5, AD = mk(), mk(), mk(), mk()                # a: 아홉 칸·다섯 무리의 (3 이상, 1 이하), 다섯 무리 자체, b: 평균을 뺀 값의 (3 이상, 1 이하)
    T1, E, F, G = mk(), mk(), mk(), mk()
    MAG = {w: {"T1a": [], "T1b": []} for w in W}
    for k in range(len(coins)):
        ku, bk, in_s = frame(k)
        oc = outcomes(bk)
        f2 = {h: first_touch(bk, 0.02, dict(HORIZONS)[h]) for h in G_H}
        keep = KEEP[k]
        ocd = dict(oc)                                     # b: 그 종목의 평균을 뺀 끝 가격
        for h, _n in HORIZONS:
            e = oc[("end", h)]
            sel = keep & np.isfinite(e)
            ocd[("end", h)] = e - (float(e[sel].mean()) if sel.any() else 0.0)
        for w, n in W.items():
            fl = trend_flags(segments(bk, n))
            ex = window_extras(bk, n)
            vt, vok = tercile(ex["rng"])
            qq = np.arange(nb + 1)
            aa = np.maximum(qq - n, 0)
            dd = lambda c: bk[c][qq] - bk[c][aa]
            with np.errstate(all="ignore"):
                big = np.where((qq >= n) & (dd("cV") == n * BLK) & (dd("cVb") == n * BLK) & (dd("cbB") + dd("cbS") > 0), (dd("cbB") - dd("cbS")) / (dd("cbB") + dd("cbS")), np.nan)
            m4t, _m4ok = tercile(big)
            all8 = keep & vok & (G3[w][k] >= 0)
            for t, _l in TS:
                all8 &= np.isfinite(fl[t])
            cnt = sum((fl[t] == 1).astype(int) for t, _l in TS)
            hi3, lo1 = all8 & (cnt >= 3), all8 & (cnt <= 1)
            add = lambda store, key, o, m: store[w].setdefault(key, Acc()).add(o, m, k, qday)
            ALL8[w].add(oc, all8, k, qday); ALL8D[w].add(ocd, all8, k, qday)
            for c in range(6):
                mc = all8 & ((cnt == c) if c < 5 else (cnt >= 5))
                add(CNT, c, oc, mc); add(CNTD, c, ocd, mc)
            add(AD, "hi", ocd, hi3); add(AD, "lo", ocd, lo1); add(AD, "hi_raw", oc, hi3); add(AD, "lo_raw", oc, lo1)
            for i in range(3):
                for j in range(3):
                    cell = (G3[w][k] == i) & (vt == j)
                    add(A9, (i, j, "hi"), oc, hi3 & cell); add(A9, (i, j, "lo"), oc, lo1 & cell)
            for i in range(5):
                cell = G5[w][k] == i
                add(A5, (i, "hi"), oc, hi3 & cell); add(A5, (i, "lo"), oc, lo1 & cell); add(L5, i, oc, all8 & cell)
            # d: T1 을 둘로
            S, B = ex["S"], ex["B"]
            with np.errstate(invalid="ignore"):
                a_on, a_rev = (S[0] > S[1]) & (S[1] > S[2]), (S[0] < S[1]) & (S[1] < S[2])
                b_on, b_rev = (B[0] < B[1]) & (B[1] < B[2]), (B[0] > B[1]) & (B[1] > B[2])
            for key, m_ in (("T1a", a_on), ("T1a 반대", a_rev), ("T1b", b_on), ("T1b 반대", b_rev), ("둘 다", a_on & b_on), ("T1a 만", a_on & ~b_on), ("T1b 만", ~a_on & b_on),
                            ("둘 다 아님", ~a_on & ~b_on)):
                add(T1, key, oc, all8 & m_)
            with np.errstate(all="ignore"):
                ms, mb = S[2] / trailing_median(S[2]), B[2] / trailing_median(B[2])
            for key, m_, v in (("T1a", all8 & a_on, ms), ("T1b", all8 & b_on, mb)):
                vv = v[m_]
                vv = vv[np.isfinite(vv)]
                if len(vv) >= 50:
                    MAG[w][key].append(float(np.median(vv)))
            # e: 변화의 때
            if w in E_WINDOWS:
                src = {"sell": S, "buy": B, "rng": ex["seg_rng"], "low": ex["LO"]}
                for name, _l in E_MEAS:
                    x = src[name]
                    with np.errstate(all="ignore"):
                        c1, c2 = np.log(x[1] / x[0]), np.log(x[2] / x[1])
                    c1, c2 = np.where(np.isfinite(c1), c1, np.nan), np.where(np.isfinite(c2), c2, np.nan)
                    t1, t2 = tier3(c1), tier3(c2)
                    for i in range(3):
                        for j in range(3):
                            add(E, (name, i, j), oc, all8 & (t1 == i) & (t2 == j))
            # f: 위쪽 수렴형
            conv = all8 & (fl["T3"] == 1) & ex["flat_top"]
            add(F, "conv", oc, conv); add(F, "conv_mid", oc, conv & (G3[w][k] == 1)); add(F, "mid", oc, all8 & (G3[w][k] == 1))
            add(F, "t3_mid", oc, all8 & (fl["T3"] == 1) & (G3[w][k] == 1))
            # g: 겹친 개수별 네 숫자
            for j in range(3):
                for c in range(6):
                    mc = all8 & (vt == j) & ((cnt == c) if c < 5 else (cnt >= 5))
                    for x in G_X:
                        for h in G_H:
                            first = f2[h] if x == 0.02 else oc[("f5", h)]
                            G[w].setdefault((j, c, x, h), Four()).add(first, oc[("end", h)], mc)
                for x in G_X:
                    for h in G_H:
                        first = f2[h] if x == 0.02 else oc[("f5", h)]
                        G[w].setdefault((j, "all", x, h), Four()).add(first, oc[("end", h)], all8 & (vt == j))
                        for mt in range(3):
                            G[w].setdefault((j, "m%d" % mt, x, h), Four()).add(first, oc[("end", h)], all8 & (vt == j) & (m4t == mt))
        if k % 25 == 0:
            print("  종목 %d / %d" % (k + 1, len(coins)), flush=True)

    n_of = lambda a: format(a.n, ",")
    md = ["## 변화의 방향 보강 — 업비트 체결 1년치 (고문 판정 12/10 ② D 순서 마, 12/11 ① C 다 고침, 2026-12-11) [탐색]", "",
          "`trend_1y.md` 의 '켜진 T 가 많을수록 그 뒤가 나쁘다' 를, 지난 수익과 흔들림이 같은 칸끼리 견줘 다시 본다. 정의는 고문 판정의 것이고 계산 전에 `trend_more_1y.py` 머리에 적었다.",
          "값은 뒤 24시간 끝 가격의 차이이고 ± 는 달력 7일씩 묶어 낸 1.96 × 표준오차(%p)다. 괄호 안은 칸 수다.",
          "뒤 72시간에 체결 파일이 없는 날이 걸친 칸 %s개와 거래가 12시간 넘게 끊긴 칸 %s개를 뺐다(표본 칸 %s개 가운데). 창 수익의 무리는 판단 시각까지의 값만으로 나눴다." % (
              format(n_nofile, ","), format(n_gap, ","), format(n_before, ",")),
          "세 토막이 서로 무관하다면 T 하나는 여섯 번에 한 번 켜진다 — 실제 기준은 '켜진 비율' 이다. 고치기 전(#630·#632)의 표는 `trend_more_1y_630.md` 에 있다.", ""]
    md = [x.replace("%%", "%") for x in md]
    for w, n in W.items():
        base = ALL8[w]
        md += ["### 창 %s" % w, "", "여덟 T 가 모두 있고 무리를 나눌 수 있는 칸 %s개, 종목·날 %s." % (n_of(base), format(len(base.cd), ",")), "",
               "#### 겹친 개수 — 같은 날 전체와의 차이 (b: 종목의 1년 평균을 뺀 값으로도)", "",
               "| 겹친 개수 | 켜진 비율 | 칸 | 차이 | 앞 절반 | 뒤 절반 | 종목 평균을 뺀 값의 차이 |", "|---|---|---|---|---|---|---|"]
        for c in range(6):
            a, ad = CNT[w][c], CNTD[w][c]
            md.append("| %s | %.1f%% | %s | %s | %s | %s | %s |" % ("%d" % c if c < 5 else "5 이상", 100.0 * a.n / max(1, base.n), n_of(a), vs_base(a, base), vs_base(a, base, "24시간", split_day, 0),
                                                                   vs_base(a, base, "24시간", split_day, 1), vs_base(ad, ALL8D[w])))
        d_raw, d_dm = pair_diff(AD[w]["hi_raw"], AD[w]["lo_raw"]), pair_diff(AD[w]["hi"], AD[w]["lo"])
        md += ["", "(3 이상) − (1 이하): %s (%s / %s칸). 종목 평균을 뺀 값으로는 %s." % (pm(*d_raw[:2]), n_of(AD[w]["hi_raw"]), n_of(AD[w]["lo_raw"]), pm(*d_dm[:2])), "",
               "#### a. 창 수익 × 변동폭 아홉 칸 안에서 (겹친 개수 3 이상) − (1 이하)", "", "| | %s |" % " | ".join(RNG_T), "|---|---|---|---|"]
        for i in range(3):
            cells = []
            for j in range(3):
                hi_, lo_ = A9[w][(i, j, "hi")], A9[w][(i, j, "lo")]
                cells.append("%s (%s / %s)" % (pm(*pair_diff(hi_, lo_)[:2]), n_of(hi_), n_of(lo_)))
            md.append("| %s | %s |" % (RET_T[i], " | ".join(cells)))
        md += ["", "| 창 수익 다섯 무리 | 그 무리 자체: 같은 날 전체와의 차이 | 무리 안에서 (3 이상) − (1 이하) | 3 이상인 칸의 비율 |", "|---|---|---|---|"]
        for i in range(5):
            hi_, lo_, lv = A5[w][(i, "hi")], A5[w][(i, "lo")], L5[w][i]
            md.append("| %s | %s (%s) | %s (%s / %s) | %.1f%% |" % (("1 (가장 낮음)", "2", "3 (가운데)", "4", "5 (가장 높음)")[i], vs_base(lv, base), n_of(lv), pm(*pair_diff(hi_, lo_)[:2]), n_of(hi_), n_of(lo_),
                                                                 100.0 * hi_.n / max(1, lv.n)))
        md += ["", "#### d. T1 을 둘로 — 매도 주도 금액 감소(T1a), 매수 주도 금액 증가(T1b)", "", "| 신호 | 켜진 비율 | 칸 | 차이 | 앞 절반 | 뒤 절반 |", "|---|---|---|---|---|---|"]
        for key in ("T1a", "T1a 반대", "T1b", "T1b 반대", "둘 다", "T1a 만", "T1b 만", "둘 다 아님"):
            a = T1[w][key]
            lab = {"T1a": "T1a 매도 금액 감소", "T1a 반대": "T1a 반대(매도 금액 증가)", "T1b": "T1b 매수 금액 증가", "T1b 반대": "T1b 반대(매수 금액 감소)", "둘 다": "T1a · T1b 둘 다",
                   "T1a 만": "T1a 만(매도는 줄고 매수는 늘지 않음)", "T1b 만": "T1b 만(매수는 늘고 매도는 줄지 않음)", "둘 다 아님": "둘 다 아님"}[key]
            md.append("| %s | %.1f%% | %s | %s | %s | %s |" % (lab, 100.0 * a.n / max(1, base.n), n_of(a), vs_base(a, base), vs_base(a, base, "24시간", split_day, 0), vs_base(a, base, "24시간", split_day, 1)))
        md += ["", "크기: T1a 가 켜진 칸의 뒤 토막 매도 금액은 평소(그 종목 직전 30일 같은 길이 토막의 중앙값)의 %.2f배, T1b 가 켜진 칸의 뒤 토막 매수 금액은 %.2f배(종목마다의 중앙값의 중앙값)." % (
            np.median(MAG[w]["T1a"]) if MAG[w]["T1a"] else float("nan"), np.median(MAG[w]["T1b"]) if MAG[w]["T1b"] else float("nan")), ""]
        if w in E_WINDOWS:
            md += ["#### e. 변화의 때 — 앞 → 가운데(세로) × 가운데 → 뒤(가로)", ""]
            for name, l in E_MEAS:
                md += ["| %s | 가운데 → 뒤: %s |" % (l, " | ".join(CH_T)), "|---|---|---|---|"]
                for i in range(3):
                    md.append("| 앞 → 가운데: %s | %s |" % (CH_T[i], " | ".join("%s (%s)" % (vs_base(E[w][(name, i, j)], base), n_of(E[w][(name, i, j)])) for j in range(3))))
                md.append("")
        f = F[w]
        md += ["#### f. 위쪽 수렴형 (T3 켜짐 + 세 토막의 최고가가 창 폭의 20% 안)", "", "| | 켜진 비율 | 칸 | 종목·날 | 차이 | 앞 절반 | 뒤 절반 |", "|---|---|---|---|---|---|---|"]
        for key, lab, b_ in (("conv", "위쪽 수렴형", base), ("conv_mid", "위쪽 수렴형 · 창 수익 가운데 무리 안(그 무리 전체와 견줌)", f["mid"]), ("t3_mid", "참고: T3 만 · 창 수익 가운데 무리 안", f["mid"])):
            a = f[key]
            md.append("| %s | %.1f%% | %s | %s | %s | %s | %s |" % (lab, 100.0 * a.n / max(1, b_.n), n_of(a), format(len(a.cd), ","), vs_base(a, b_), vs_base(a, b_, "24시간", split_day, 0), vs_base(a, b_, "24시간", split_day, 1)))
        md += ["", "#### g. 겹친 개수별 네 숫자 — 변동폭 묶음 안에서 (오름 먼저 / 내림 먼저 / 안 닿음 / 안 닿은 것의 끝 → 맞대칭 청산 어림)", "",
               "| 변동폭 | 겹친 개수 · M4 | ±2%, 뒤 6시간 | ±2%, 뒤 24시간 | ±5%, 뒤 6시간 | ±5%, 뒤 24시간 |", "|---|---|---|---|---|---|"]
        for j in range(3):
            for c in ["all", 0, 1, 2, 3, 4, 5, "m0", "m1", "m2"]:
                cells = [G[w][(j, c, x, h)].text(x) if (j, c, x, h) in G[w] else "-" for x in G_X for h in G_H]
                lab_c = {"all": "전체", "m0": "M4 낮음(큰 주문이 평소보다 많이 팖)", "m1": "M4 가운데", "m2": "M4 높음(큰 주문이 평소보다 많이 삼)"}.get(c) or ("겹친 개수 %d" % c if c < 5 else "겹친 개수 5 이상")
                md.append("| %s | %s | %s |" % (RNG_T[j], lab_c, " | ".join(cells)))
        md.append("")
    (OUT / "trend_more_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
