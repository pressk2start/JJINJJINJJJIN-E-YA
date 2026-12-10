# -*- coding: utf-8 -*-
"""변화의 방향 — 며칠에 걸쳐 어떻게 달라져 가는가. 업비트 체결 1년치, 고문 판정 2026-12-09 ⑨ C 순서 가. [탐색]

지금까지는 창 안의 '양'(얼마나 샀나, 얼마나 받아냈나)을 봤고 방향이 갈리지 않았다(long_window_1y.md).
여기서는 창을 길이가 같은 세 토막(앞·가운데·뒤)으로 나눠 **달라져 가는 방향**을 본다.
여기서 나온 것을 돈에 바로 쓰지 않는다. 1년(2025-11-21 ~ 2026-11-20)의 가격은 이미 여러 번 본 구간이다. 호가는 없다.

[정함 — 고문 판정 12/09 ⑨ C 가 정한 것. 계산 전에 적는다]
  자료·종목·날·15분 칸은 long_window_1y.py 와 같다. 창 W = 24시간·72시간·7일·14일. 세 토막은 W ÷ 3 씩(8시간·24시간·56시간·112시간).
  토막마다 잰 값이 앞 → 가운데 → 뒤로 **줄곧 같은 쪽**이면 켜진다:
    T1 매도 압력 감소   순매수 비율 (B − S) ÷ (B + S) 가 앞 < 가운데 < 뒤
    T2 변동폭 수축      변동폭 (최고 − 최저) ÷ 평균 이 앞 > 가운데 > 뒤
    T3 저점 상승        최저가가 앞 < 가운데 < 뒤
    T4 하락 둔화        하락 효율 Σ|음의 1분 수익| ÷ ΣS 가 앞 > 가운데 > 뒤
    T5 상승 민감        상승 효율 Σ(양의 1분 수익) ÷ ΣB 가 앞 < 가운데 < 뒤
    T6 큰 매도 감소     큰 주문의 매도 금액 비중이 앞 > 가운데 > 뒤
    T7 큰 매수 증가     큰 주문의 매수 금액 비중이 앞 < 가운데 < 뒤
    T8 시장 대비 강해짐 (종목 − BTC) 가격 변화가 앞 < 가운데 < 뒤
  각 T 와 그 반대(부등호를 뒤집은 것), 겹친 개수(0 ~ 8), 미리 이름 붙인 둘: 수축형 = T1·T2·T3 모두, 방어형 = T1·T3·T4 모두.
  그 뒤 6·24·72시간: +5% 와 −5% 가운데 먼저 닿은 쪽(±3% 도), 가장 많이 오른 폭·내린 폭, 끝 가격 변화의 '같은 날 전체 평균과의 차이'(날 단위).
  이어진 칸은 첫 칸만 센 값(묶음)도 적는다. 아무 뜻이 없어도 여섯 번에 한 번은 켜지므로 켜진 비율을 함께 적는다. 앞 절반(~ 2026-05-31) / 뒤 절반으로 나눠 적는다.
  덜·많이 흔들림 × 매도 우위의 아홉 칸 표는 long_window_1y.md 의 것을 그대로 쓴다(여기서 다시 내지 않는다).
[정함 — 쓰기 세션이 더한 것, 2026-12-09, 계산 전]
  · 큰 주문의 매도(매수) 금액 비중 = 그 토막의 큰 매도(매수) 주문 금액 ÷ 그 토막의 매도(매수) 주도 금액 전체. 큰 주문 = 그 종목 직전 30일 주문 금액의 상위 5%.
    한 주문은 시각(ms)·방향이 같고 순번이 이어진 체결들로 **어림한 것**이다(주문 번호는 공개되지 않는다).
    문턱이 없는 날(앞 30일의 주문이 5,000건 미만)이 창에 걸치면 T6·T7 은 비운다 — 큰 주문이 없었던 것과 잴 수 없었던 것을 가른다(제3세션 지적).
  · 창의 모든 분에 체결 파일이 있어야 한다. 어느 토막의 값이 비면 그 T 는 그 칸에서 켜짐도 반대도 아니고 '빔' 이다. 겹친 개수는 여덟 T 가 모두 있는 칸에서만 센다.
  · 먼저 닿은 쪽은 15분 칸으로 찾고, 같은 칸에 둘 다 닿았을 때만 그 칸의 1분봉으로 가린다(같은 분이면 '같이').
  · 주로 보는 뒤는 24시간이다. 6시간·72시간은 줄여 적는다.
  · 문턱(백분위)은 쓰지 않는다. T 는 크기의 순서만 본다.
  훑는 칸: 신호 (8 × 2 + 겹친 개수 6 + 이름 붙인 둘 2) × 창 4 × 뒤 3 × 재는 것 6가지. 표만 남긴다(체결 원자료·가공자료는 올리지 않는다).
[고침 — 2026-12-10, 제3세션의 #624 검토를 받아. 정의(T1 ~ T8, 창, 그 뒤)는 그대로이고 세는 법만 고쳤다. 고치기 전의 표는 #624 의 trend_1y.md 에 있다]
  · 앞 절반 / 뒤 절반: 경계(2026-06-01) 앞 사흘의 칸은 그 뒤 72시간이 뒤 절반에 걸치므로 어느 절반에도 넣지 않는다(EDGE_DAYS). 전체 값에는 그대로 들어간다.
  · 그 뒤 72시간 안에 거래가 한 번도 없는 시간이 12시간 넘게 이어지면 그 칸은 뺀다(거래 정지·상장 폐지 등으로 가격이 멈춘 것을 '움직이지 않았다' 로 세지 않게. GAP_MIN).
  · 겹친 개수는 여덟 T 가 모두 있는 칸끼리 견준다(켜진 비율도, 같은 날 전체와의 차이도 그 칸들이 기준이다). 고치기 전에는 기준에 T6·T7 이 빈 칸이 섞여 있었다.
  · ± 옆에 '7일 묶음 ±' 를 적는다: 날마다의 차이를 달력 7일씩 묶어 낸 1.96 × 표준오차. 뒤 24·72시간은 이웃한 날과 겹치므로 날끼리 무관하다고 본 ± 는 좁게 나온다.
  · '여섯 번에 한 번' 은 세 토막의 값이 서로 무관하고 같은 분포에서 나올 때의 값이다. 실제 기준은 표의 '켜진 비율' 이다.
사용: trend_1y.py DATA OUT   (OUT 에 ticks_min.npz·big_min.npz 가 있어야 한다. 14일 창까지 보려면 accum_ticks_1y.py 를 앞 날 수 47 로 돌린 것) → OUT/trend_1y.md"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as swv

sys.path.insert(0, str(Path(__file__).parent))
from accum_ticks_1y import SPLIT, mi, rolling_ext, sample_days  # noqa: E402

BLK = 15
WINDOWS = (("24시간", 96), ("72시간", 288), ("7일", 672), ("14일", 1344))
HORIZONS = (("6시간", 24), ("24시간", 96), ("72시간", 288))
TS = (("T1", "매도 압력 감소"), ("T2", "변동폭 수축"), ("T3", "저점 상승"), ("T4", "하락 둔화"), ("T5", "상승 민감"), ("T6", "큰 매도 감소"), ("T7", "큰 매수 증가"),
      ("T8", "시장 대비 강해짐"))
RISE = {"T1": True, "T2": False, "T3": True, "T4": False, "T5": True, "T6": False, "T7": True, "T8": True}       # 참 = 앞 < 가운데 < 뒤 가 켜짐
EDGE_DAYS = 3                                             # 절반의 경계 앞 며칠을 어느 절반에도 넣지 않는가(가장 긴 뒤 = 72시간)
GAP_MIN = 720                                             # 그 뒤 72시간 안에 거래 없는 분이 이만큼 이어지면 그 칸을 뺀다
WEEK = 7                                                  # 표준오차를 묶는 날 수


def blocks(C, H, L, B, S, bigB, bigS, valid, vbig, Cbtc):
    """분 배열 → 15분 칸의 누적합과 칸 값들."""
    nb = len(C) // BLK
    r = lambda a: np.asarray(a[:nb * BLK], dtype=float).reshape(nb, BLK)
    C = np.asarray(C, dtype=float)
    with np.errstate(all="ignore"):
        r1 = np.nan_to_num(np.concatenate(([0.0], C[1:] / C[:-1] - 1)))
        Hb, Lb, Cb = np.nanmax(r(H), axis=1), np.nanmin(r(L), axis=1), r(C)[:, -1]
    cum = lambda a: np.concatenate(([0.0], np.cumsum(a)))
    return {"nb": nb, "Hb": Hb, "Lb": Lb, "Cb": Cb, "P": np.concatenate(([np.nan], Cb)),
            "Pb": np.concatenate(([np.nan], np.asarray(Cbtc[:nb * BLK], dtype=float).reshape(nb, BLK)[:, -1])),
            "cB": cum(np.nan_to_num(r(B)).sum(1)), "cS": cum(np.nan_to_num(r(S)).sum(1)), "cbB": cum(np.nan_to_num(r(bigB)).sum(1)), "cbS": cum(np.nan_to_num(r(bigS)).sum(1)),
            "cUp": cum(np.maximum(r(r1), 0).sum(1)), "cDn": cum(np.maximum(-r(r1), 0).sum(1)), "cC": cum(np.nan_to_num(r(C)).sum(1)),
            "cV": cum(r(valid).sum(1)), "cVb": cum(r(vbig).sum(1)), "C": C, "H": np.asarray(H, dtype=float), "L": np.asarray(L, dtype=float)}


def segments(bk, n):
    """창 n 칸을 세 토막으로 나눠 토막마다의 값. → dict[이름] = (앞, 가운데, 뒤) 배열들(길이 nb + 1, 칸 q 의 창은 칸 q − n … q − 1)"""
    nb, m = bk["nb"], n // 3
    q = np.arange(nb + 1)
    out = {k: [] for k in ("net", "rng", "low", "dn_eff", "up_eff", "big_s", "big_b", "rel")}
    shift = lambda a, s: np.concatenate((np.full(s, np.nan), a[:len(a) - s])) if s else a
    hi_e = np.concatenate(([np.nan], rolling_ext(bk["Hb"], m, True)))             # 끝이 칸 q − 1 인 m 칸의 최고
    lo_e = np.concatenate(([np.nan], rolling_ext(bk["Lb"], m, False)))
    for seg in range(3):                                                           # 0 = 앞, 1 = 가운데, 2 = 뒤
        back = (2 - seg) * m                                                       # 이 토막의 끝이 판단 시각보다 back 칸 앞
        b_ = q - back
        a_ = b_ - m
        ok = (a_ >= 0)
        ai, bi = np.maximum(a_, 0), np.maximum(b_, 0)
        d = lambda c: bk[c][bi] - bk[c][ai]
        full = ok & (d("cV") == m * BLK)
        fullb = full & (d("cVb") == m * BLK)
        B, S = d("cB"), d("cS")
        hi, lo = shift(hi_e, back), shift(lo_e, back)
        mean = d("cC") / (m * BLK)
        P_e, P_s = shift(bk["P"], back), shift(bk["P"], back + m)
        Pb_e, Pb_s = shift(bk["Pb"], back), shift(bk["Pb"], back + m)
        with np.errstate(all="ignore"):
            out["net"].append(np.where(full & (B + S > 0), (B - S) / (B + S), np.nan))
            out["rng"].append(np.where(full & (mean > 0), (hi - lo) / mean, np.nan))
            out["low"].append(np.where(full, lo, np.nan))
            out["dn_eff"].append(np.where(full & (S > 0), d("cDn") / S, np.nan))
            out["up_eff"].append(np.where(full & (B > 0), d("cUp") / B, np.nan))
            out["big_s"].append(np.where(fullb & (S > 0), d("cbS") / S, np.nan))
            out["big_b"].append(np.where(fullb & (B > 0), d("cbB") / B, np.nan))
            out["rel"].append(np.where(full, (P_e / P_s - 1) - (Pb_e / Pb_s - 1), np.nan))
    return out


def trend_flags(seg):
    """→ dict[T 이름] = +1(켜짐) / −1(반대) / 0(어느 쪽도 아님) / nan(빔)."""
    src = {"T1": "net", "T2": "rng", "T3": "low", "T4": "dn_eff", "T5": "up_eff", "T6": "big_s", "T7": "big_b", "T8": "rel"}
    out = {}
    for t, key in src.items():
        a, b, c = seg[key]
        ok = np.isfinite(a) & np.isfinite(b) & np.isfinite(c)
        with np.errstate(invalid="ignore"):
            up, dn = (a < b) & (b < c), (a > b) & (b > c)
        on, rev = (up, dn) if RISE[t] else (dn, up)
        out[t] = np.where(ok, np.where(on, 1.0, np.where(rev, -1.0, 0.0)), np.nan)
    return out


def first_touch(bk, x, n):
    """칸 q 마다 뒤 n 칸 안에 +x 와 −x 가운데 먼저 닿은 쪽: +1 / −1 / 0(같은 분) / nan(둘 다 없음). 뒤가 자료 밖이면 −9."""
    nb, P, Hb, Lb = bk["nb"], bk["P"], bk["Hb"], bk["Lb"]
    out = np.full(nb + 1, -9.0)
    k = nb - n + 1
    if k <= 0:
        return out
    p = P[:k][:, None]
    with np.errstate(invalid="ignore"):
        u, d = swv(Hb, n)[:k] >= (1 + x) * p, swv(Lb, n)[:k] <= (1 - x) * p
    iu, idn = np.where(u.any(1), u.argmax(1), 10 ** 7), np.where(d.any(1), d.argmax(1), 10 ** 7)
    res = np.where(iu < idn, 1.0, np.where(idn < iu, -1.0, np.nan))
    for q in np.flatnonzero((iu == idn) & (iu < 10 ** 7)):                         # 같은 칸에 둘 다 닿았다 — 그 칸의 1분봉으로 가린다
        m0 = (q + int(iu[q])) * BLK
        h, l = bk["H"][m0:m0 + BLK], bk["L"][m0:m0 + BLK]
        with np.errstate(invalid="ignore"):
            hu, hd = h >= (1 + x) * P[q], l <= (1 - x) * P[q]
        a, b = (int(hu.argmax()) if hu.any() else 99), (int(hd.argmax()) if hd.any() else 99)
        res[q] = 1.0 if a < b else (-1.0 if b < a else 0.0)
    res[~np.isfinite(P[:k])] = -9.0
    out[:k] = res
    return out


def long_gap_after(tr, nb, horizon=HORIZONS[-1][1] * BLK, limit=GAP_MIN):
    """15분 칸 q(판단 시각 = 분 15q)마다, 그 뒤 horizon 분 가운데 '거래 없는 분이 limit 분째 이어지고 있는' 분이 하나라도 있나. → bool(길이 nb + 1)
    끊김이 판단 시각 전에 시작됐어도 센다(그런 칸은 사는 값부터 묵은 값이다). 뒤가 자료 밖이면 거짓."""
    tr = np.asarray(tr, dtype=bool)
    idx = np.arange(len(tr))
    run = (idx - np.maximum.accumulate(np.where(tr, idx, -1))).astype(float)        # 이 분까지 이어진 거래 없는 분 수
    mx = rolling_ext(run, horizon, True)                                           # 끝이 i 인 horizon 분 창의 최대
    out = np.zeros(nb + 1, dtype=bool)
    q = np.arange(nb + 1)
    end = q * BLK + horizon - 1                                                    # 칸 q 의 뒤 = 분 15q … 15q + horizon − 1
    ok = end < len(tr)
    with np.errstate(invalid="ignore"):
        out[ok] = mx[end[ok]] >= limit
    return out


def outcomes(bk):
    """→ dict[(이름, 뒤)]: f5·f3(먼저 닿은 쪽), up·dn(가장 많이 오른·내린 폭), end."""
    nb, P, out = bk["nb"], bk["P"], {}
    for hn, n in HORIZONS:
        k = nb - n + 1
        up, dn, end = (np.full(nb + 1, np.nan) for _ in range(3))
        if k > 0:
            with np.errstate(all="ignore"):
                up[:k] = rolling_ext(bk["Hb"], n, True)[n - 1:] / P[:k] - 1
                dn[:k] = rolling_ext(bk["Lb"], n, False)[n - 1:] / P[:k] - 1
                end[:k] = bk["Cb"][n - 1:] / P[:k] - 1
        out[("up", hn)], out[("dn", hn)], out[("end", hn)] = up, dn, end
        out[("f5", hn)], out[("f3", hn)] = first_touch(bk, 0.05, n), first_touch(bk, 0.03, n)
    return out


class Acc:
    def __init__(self):
        self.n = 0
        self.cd = set()
        self.f = {(k, h): [0, 0, 0, 0] for k in ("f5", "f3") for h, _ in HORIZONS}      # 오름 먼저, 내림 먼저, 같이, 없음
        self.s = {(k, h): [0.0, 0] for k in ("up", "dn", "end") for h, _ in HORIZONS}
        self.med = {(k, h): [] for k in ("up", "dn") for h, _ in HORIZONS}
        self.day = {h: {} for h, _ in HORIZONS}

    def add(self, oc, m, k, qday):
        m = m & np.isfinite(oc[("end", "72시간")])                                  # 뒤 72시간이 다 있는 칸만(세 뒤를 같은 칸으로 본다)
        n = int(m.sum())
        if not n:
            return
        self.n += n
        self.cd.update((k, int(d)) for d in np.unique(qday[m]))
        for h, _n in HORIZONS:
            for key in ("f5", "f3"):
                v = oc[(key, h)][m]
                a = self.f[(key, h)]
                a[0] += int((v == 1).sum()); a[1] += int((v == -1).sum()); a[2] += int((v == 0).sum()); a[3] += int(np.isnan(v).sum())
            for key in ("up", "dn", "end"):
                v = oc[(key, h)][m]
                self.s[(key, h)][0] += float(v.sum()); self.s[(key, h)][1] += n
            for key in ("up", "dn"):
                v = oc[(key, h)][m]
                self.med[(key, h)].append(np.percentile(v, 50))                    # 종목마다의 중앙값을 모아 둔다(전체 중앙값의 어림)
            e = oc[("end", h)]
            dd = self.day[h]
            for d in np.unique(qday[m]):
                sel = m & (qday == d)
                x = dd.setdefault(int(d), [0.0, 0])
                x[0] += float(e[sel].sum()); x[1] += int(sel.sum())


def pct(v, d=2):
    return "-" if v is None or not np.isfinite(v) else ("%+." + str(d) + "f%%") % (100 * v)


def day_values(acc, base, h, split_day=None, which=None):
    """날마다 (그 신호의 평균 − 같은 날 전체의 평균). which: 0 = 앞 절반(경계 앞 EDGE_DAYS 일은 뺀다), 1 = 뒤 절반, None = 전체. → [(날, 차이)]"""
    v = [(d, x[0] / x[1] - base.day[h][d][0] / base.day[h][d][1]) for d, x in acc.day[h].items() if x[1] >= 4 and d in base.day[h]]
    if which == 0:
        v = [(d, y) for d, y in v if d < split_day - EDGE_DAYS]
    elif which == 1:
        v = [(d, y) for d, y in v if d >= split_day]
    return sorted(v)


def day_diff(acc, base, h, split_day, which=None):
    v = np.array([y for _d, y in day_values(acc, base, h, split_day, which)])
    if len(v) < 10:
        return "-"
    return "%s ± %.2f" % (pct(v.mean()), 100 * 1.96 * v.std(ddof=1) / math.sqrt(len(v)))


def week_ci(vals, block=WEEK):
    """[(날, 차이)] → 달력 block 일씩 묶어 낸 1.96 × 표준오차(같은 묶음 안의 날들은 서로 닮았다고 본다). 묶음이 5개보다 적으면 nan."""
    if len(vals) < 10:
        return float("nan")
    y = np.array([b for _a, b in vals])
    g = np.array([a // block for a, _b in vals])
    r = y - y.mean()
    sums = np.array([r[g == k].sum() for k in np.unique(g)])
    G = len(sums)
    if G < 5:
        return float("nan")
    return 1.96 * math.sqrt(G / (G - 1.0) * float((sums ** 2).sum())) / len(y)


def week_pm(acc, base, h):
    c = week_ci(day_values(acc, base, h))
    return "-" if not np.isfinite(c) else "± %.2f" % (100 * c)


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
    sig = [(t, +1) for t, _ in TS] + [(t, -1) for t, _ in TS] + [("겹친 개수", c) for c in range(6)] + [("수축형", 1), ("방어형", 1)]
    A = {(w, s): Acc() for w, _ in WINDOWS for s in sig}
    AF = {(w, s): Acc() for w, _ in WINDOWS for s in sig}                           # 묶음의 첫 칸
    ALL = {w: Acc() for w, _ in WINDOWS}
    ALL8 = {w: Acc() for w, _ in WINDOWS}                                           # 여덟 T 가 모두 있는 칸(겹친 개수의 기준)
    n_gap = 0
    for k, m in enumerate(coins):
        ku = ucoins.index(m)
        bk = blocks(UC[ku, off:off + nmin], UH[ku, off:off + nmin], UL[ku, off:off + nmin], BUY[k, :nmin], SELL[k, :nmin], BIGB[k, :nmin], BIGS[k, :nmin],
                    np.repeat(HAVE[k], 1440)[:nmin], np.repeat(np.isfinite(THR[k]), 1440)[:nmin], Cbtc)
        oc = outcomes(bk)
        in_s = np.isin(qday, np.fromiter(samp.get(m, ()), dtype=np.int64))
        gap = long_gap_after(UTR[ku, off:off + nmin], nb)
        n_gap += int((in_s & gap & np.isfinite(oc[("end", "72시간")])).sum())
        in_s &= ~gap
        for wn, n in WINDOWS:
            fl = trend_flags(segments(bk, n))
            core = in_s & np.isfinite(fl["T1"]) & np.isfinite(fl["T2"]) & np.isfinite(fl["T3"]) & np.isfinite(fl["T4"]) & np.isfinite(fl["T5"]) & np.isfinite(fl["T8"])
            ALL[wn].add(oc, core, k, qday)
            masks = {}
            for t, _l in TS:
                ok = core & np.isfinite(fl[t])
                masks[(t, +1)], masks[(t, -1)] = ok & (fl[t] == 1), ok & (fl[t] == -1)
            all8 = core & np.isfinite(fl["T6"]) & np.isfinite(fl["T7"])
            ALL8[wn].add(oc, all8, k, qday)
            cnt = sum((fl[t] == 1).astype(int) for t, _l in TS)
            for c in range(6):
                masks[("겹친 개수", c)] = all8 & ((cnt == c) if c < 5 else (cnt >= 5))
            masks[("수축형", 1)] = core & (fl["T1"] == 1) & (fl["T2"] == 1) & (fl["T3"] == 1)
            masks[("방어형", 1)] = core & (fl["T1"] == 1) & (fl["T3"] == 1) & (fl["T4"] == 1)
            for s, mk in masks.items():
                A[(wn, s)].add(oc, mk, k, qday)
                AF[(wn, s)].add(oc, mk & ~np.concatenate(([False], mk[:-1])), k, qday)
        if k % 25 == 0:
            print("  종목 %d / %d" % (k + 1, len(coins)), flush=True)
    lab = dict(TS)

    def name(s):
        t, v = s
        if t == "겹친 개수":
            return "겹친 개수 %s" % ("%d" % v if v < 5 else "5 이상")
        if t in lab:
            return "%s %s%s" % (t, lab[t], "" if v > 0 else " — 반대")
        return {"수축형": "수축형 (T1·T2·T3)", "방어형": "방어형 (T1·T3·T4)"}[t]

    def share(a, key, h):
        f = a.f[(key, h)]
        tot = max(1, sum(f))
        return "%.1f%% / %.1f%%" % (100 * f[0] / tot, 100 * f[1] / tot)

    md = ["## 변화의 방향 — 업비트 체결 1년치 (고문 판정 12/09 ⑨ C 순서 가, 2026-12-09) [탐색]", "",
          "창을 세 토막으로 나눠, 잰 값이 앞 → 가운데 → 뒤로 줄곧 같은 쪽이면 켜진 것으로 본다. 정의는 ⑨ 의 것이고 계산 전에 `trend_1y.py` 머리에 적었다.",
          "세 토막의 값이 서로 무관하고 같은 분포에서 나온다면 여섯 번에 한 번(16.7%)은 켜진다. 실제 기준은 표의 '켜진 비율' 이다. 칸은 서로 겹치므로 종목·날과 묶음 수를 함께 본다.",
          "± 는 같은 날의 전체 평균과의 차이를 날마다 낸 것의 1.96 × 표준오차(%p)이고, '7일 묶음 ±' 는 그 차이를 달력 7일씩 묶어 낸 것이다(이웃한 날끼리 닮은 것을 넣은 값. 이쪽이 더 믿을 만하다).",
          "겹친 개수는 여덟 T 가 모두 있는 칸끼리 견준 것이다. 앞 절반에는 경계(2026-06-01) 앞 사흘을 넣지 않았다. 그 뒤 72시간에 거래가 12시간 넘게 끊긴 칸 %d개는 뺐다." % n_gap, ""]
    for wn, n in WINDOWS:
        base = ALL[wn]
        md += ["### 창 %s (토막 %s) — 뒤 24시간" % (wn, {96: "8시간", 288: "24시간", 672: "56시간", 1344: "112시간"}[n]), "",
               "전체: 칸 %s, 종목·날 %s. 뒤 24시간에 먼저 닿은 쪽 +5%% / −5%% = %s, +3%% / −3%% = %s, 끝 가격 변화 %s. 여덟 T 가 모두 있는 칸 %s(뒤 6시간에 먼저 닿은 쪽 +5%% / −5%% = %s)." % (
                   format(base.n, ","), format(len(base.cd), ","), share(base, "f5", "24시간"), share(base, "f3", "24시간"), pct(base.s[("end", "24시간")][0] / max(1, base.s[("end", "24시간")][1])),
                   format(ALL8[wn].n, ","), share(ALL8[wn], "f5", "6시간")), "",
               "| 신호 | 켜진 비율 | 칸 | 종목·날 | 묶음 | 먼저 닿은 쪽 +5% / −5% | +3% / −3% | 끝: 같은 날 전체와의 차이 | 7일 묶음 ± | 앞 절반 | 뒤 절반 | 묶음 첫 칸의 차이 |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for s in sig:
            a, af = A[(wn, s)], AF[(wn, s)]
            b = ALL8[wn] if s[0] == "겹친 개수" else base                          # 겹친 개수는 여덟 T 가 모두 있는 칸끼리
            if not a.n:
                md.append("| %s | 0%% | 0 | - | - | - | - | - | - | - | - | - |" % name(s))
                continue
            md.append("| %s | %.1f%% | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                name(s), 100 * a.n / max(1, b.n), format(a.n, ","), format(len(a.cd), ","), format(af.n, ","), share(a, "f5", "24시간"), share(a, "f3", "24시간"),
                day_diff(a, b, "24시간", split_day), week_pm(a, b, "24시간"), day_diff(a, b, "24시간", split_day, 0), day_diff(a, b, "24시간", split_day, 1), day_diff(af, b, "24시간", split_day)))
        md += ["", "| 신호 | 뒤 6시간 끝: 차이 | 뒤 6시간 +5% / −5% 먼저 | 뒤 72시간 끝: 차이 | 뒤 72시간 +5% / −5% 먼저 | 뒤 24시간 가장 많이 오른 / 내린 폭(평균) |", "|---|---|---|---|---|---|"]
        md.append("| 전체 | 기준 | %s | 기준 | %s | %s / %s |" % (share(base, "f5", "6시간"), share(base, "f5", "72시간"),
                                                         pct(base.s[("up", "24시간")][0] / base.n, 1), pct(base.s[("dn", "24시간")][0] / base.n, 1)))
        for s in sig:
            a = A[(wn, s)]
            b = ALL8[wn] if s[0] == "겹친 개수" else base
            if not a.n:
                continue
            md.append("| %s | %s | %s | %s | %s | %s / %s |" % (name(s), day_diff(a, b, "6시간", split_day), share(a, "f5", "6시간"), day_diff(a, b, "72시간", split_day), share(a, "f5", "72시간"),
                                                               pct(a.s[("up", "24시간")][0] / a.n, 1), pct(a.s[("dn", "24시간")][0] / a.n, 1)))
        md.append("")
    md = [x.replace("%%", "%") for x in md]
    (OUT / "trend_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
