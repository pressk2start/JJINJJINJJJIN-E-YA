# -*- coding: utf-8 -*-
"""급등 앞 보기 — 그 특징이 있던 때 급등은 평소의 몇 배, 급락은 몇 배인가. 고문 판정 2026-12-12 ② D. [탐색]

사용자의 물음은 '급등하는 종목은 오르기 전에 어떻게 달랐나' 다. 급등한 저점에서 거꾸로 재면 저점은 지나야 알고 저점 앞은 늘 내림이라 당연한 것만 나온다.
그래서 같은 물음을 판단 시각에서 앞으로 잰다: 그 특징이 있던 칸에서 뒤에 급등이 온 비율이 평소(무리 전체)의 몇 배인가(오름 배수), 급락은 몇 배인가(내림 배수),
급등한 칸 가운데 그 특징이 있던 몫(덮음). 박스를 전제로 두지 않는다.
여기서 나온 것을 돈에 바로 쓰지 않는다. 수익 연구가 아니다. **지금 거래되는 종목만 본 값이다(살아남은 종목).** 1년(2025-11-21 ~ 2026-11-20)은 이미 여러 번 본 구간이다.

[정함 — 고문 판정 12/12 ② D 가 정한 것. 계산 전에 적는다]
  판단 4시간마다. 무리 셋(그 시각 앞 30일 거래대금 순위 1 ~ 30 / 31 ~ 100 / 그 밖). 칸으로 세고 ± 는 7일 묶음, 종목 · 날 수를 적는다. 상위 30 은 체결이 있는 칸만(빠진 몫을 적는다).
  결과: 뒤 24 · 72시간 안 +10 · +20 · +30% 닿음, −10 · −20% 닿음(1시간봉). 처음 +10% 에 닿은 때를 뒤 0 ~ 6 / 6 ~ 24 / 24 ~ 72시간으로도.
  특징(판단 시각까지의 자료만. 따로 적지 않으면 낮음 · 가운데 · 높음 = 그 종목 앞 30일 값의 30 · 70번째 백분위):
    V6 · V24 · V7d  창 거래대금 ÷ 평소(창 시작 전 30일 안에 다 드는 같은 길이 창의 중앙값) → 1 미만 / 1 ~ 2 / 2 이상
    S6 · S24 · S7d  창 매수 주도 몫 B ÷ (B + S)
    R24 · R7d       창 변동폭
    P7d             가격 위치(7일 고저 안) → 아래 3분의 1 / 가운데 / 위 3분의 1
    M24             앞 24시간 수익 − 같은 시각 무리 중앙값 → 무리 안 3분의 1씩
    A24 받아냄      앞 24시간 매도 주도 금액 ÷ 평소 거래대금(24시간 창) ≥ 1 이면서 그 24시간 수익 ≥ −1% (켜짐 / 꺼짐)
    G24 늘어 감     앞 24시간을 6시간 넷으로 나눠 매수 주도 금액이 줄곧 늘어남 (켜짐 / 꺼짐)
    L24 끝에 몰림   앞 24시간 매수 주도 금액의 절반 이상이 마지막 6시간에 있음 (켜짐 / 꺼짐)
  적는 것: 칸마다 오름 · 내림 비율, 무리 전체 대비 배수 둘, 덮음, 칸 수 · 종목 · 날 수, 앞 / 뒤 절반, 새 날짜(2026-11-21 ~ ).
  주로 보는 것: 뒤 72시간 +10% 닿음 배수와 −10% 닿음 배수. +20 · +30% 는 둘째.
  통과 기준(미리 정함. 결과를 본 뒤 바꾸지 않는다): 오름 배수 ≥ 1.3 이고 내림 배수 ≤ 1.1, 두 절반 모두, 종목 · 날 300 이상, 새 날짜에서 (오름 배수 − 내림 배수)의 부호가 같음.
  훑는 칸 수를 머리에 적는다. 특징끼리의 조합은 이 PR 에서 하지 않는다.
[정함 — 사용자 12/12, 계산 전]
  '10% 도달은 늘 10% 를 먹으려는 것이 아니니 3 · 5 · 7% 도 같이 본다.' → 닿음을 +3 · +5 · +7% / −3 · −5 · −7% 로도 낸다. 통과 기준은 고문이 정한 ±10% 그대로 두고,
  같은 기준(오름 배수 ≥ 1.3 · 내림 배수 ≤ 1.1 …)을 ±3 · ±5 · ±7% 와 +20 / −20% 에 대 본 결과를 참고로 적는다. 작은 목표는 평소에도 자주 닿아 배수가 1 에 가깝게 나온다(1.3 이 그만큼 어려운 눈금이다).
[정함 — 쓰기 세션이 더한 것, 2026-12-12, 계산 전]
  · 1시간봉 · 무리 · 판단 칸은 box_vol_side_1y.load 그대로다(1시간봉 끝 2026-12-11 23시, 새 날짜 = 2026-11-21 ~ 2026-12-09 00시, 앞 / 뒤 절반은 2026-06-01). 사는 값 P = 판단 시각 직전 1시간봉 종가.
  · 칸의 범위(무리 전체): 무리 31 ~ 100 · 그 밖과 새 날짜는 그 무리의 모든 판단 칸. 무리 1 ~ 30 의 1년은 '그 달 바스켓(그 달이 시작되기 전에 정한 상위 30)에 든 종목의 칸' 만 —
    체결이 있는 칸을 뒤를 보지 않는 기준으로 고르려는 것이다(box_buy_event_1y 와 같다). 빠진 몫을 적는다. 새 날짜는 판단 칸의 앞 37일 체결을 무리를 가리지 않고 더 받아 채운다(받기 전에 개수를 적는다).
  · 닿음: 뒤 H 시간의 1시간봉 고가 ≥ P × (1 + x), 저가 ≤ P × (1 − x) (부동소수점 여유 TOL 포함). 체결 파일 유무를 조건으로 두지 않는다.
  · 특징은 4시간 칸마다 잰다(판단 기간 앞 30일의 값도 낸다). 백분위 문턱은 그 종목 앞 180칸(30일, 그 칸 제외) 가운데 값이 있는 칸이 120개 이상일 때 그 값들에서 낸다.
    낮음 = 값 ≤ 30번째, 높음 = 값 ≥ 70번째, 가운데 = 그 사이. 문턱이나 값을 낼 수 없는 칸은 그 특징의 어느 칸에도 들지 않는다(무리 전체에는 남는다. 그 몫을 적는다).
  · V 의 평소 = box_money_hour_1y.usual_hour(끝이 앞 180칸 … 창 길이만큼 앞인 같은 길이 창들의 거래대금 중앙값, 다 있어야). 6시간 창은 4시간 칸 둘(8시간) 앞까지의 창을 쓴다(지금 창과 겹치지 않게).
  · S · A · G · L 은 일별 체결 파일을 1시간씩 모은 매수 · 매도 주도 금액으로 낸다. 창의 모든 날 파일이 있어야 한다(1시간봉 거래대금이 0 인 날은 체결 0). B + S = 0 인 창의 S 는 값 없음.
    G24 는 네 토막이 엄밀히 늘어날 때 켜짐. L24 는 B24 > 0 이고 마지막 6시간이 절반 이상일 때 켜짐. 둘 다 24시간 체결이 다 있으면 꺼짐으로 센다.
  · R = 창의 (최고 − 최저) ÷ 평균 종가. P7d = (P − 7일 최저) ÷ (7일 최고 − 7일 최저). M24 = P ÷ 24시간 전 종가 − 1 에서 같은 시각 같은 무리(칸의 범위 안) 중앙값을 뺀 것을 그 시각 그 무리 안에서 3분의 1씩.
  · 배수 = 그 칸의 닿음 비율 ÷ 같은 무리 · 같은 열의 무리 전체 닿음 비율. 덮음 = 닿은 칸 가운데 그 특징 칸에 든 몫. 배수의 ± 는 7일 묶음으로 로그 배수를 선형화해 낸 1.96 × 표준오차 × 배수
    (그 칸은 무리 전체의 일부라 두 비율을 같은 묶음에서 함께 본다). 묶음이 5개 미만이거나 닿은 칸이 없으면 '-'.
  · 종목 · 날 = 그 칸에 든 (종목, 날)의 수(1년). 새 날짜의 배수를 낼 수 없으면(그 칸이 없거나 무리 전체 닿음이 0) '보류' 로 적는다.
  · 훑는 칸: 특징 칸 36(셋으로 나눈 특징 10 × 3 + 켜짐 / 꺼짐 3 × 2) × 무리 3 = 108줄. 주로 보는 것은 줄마다 배수 둘(72시간 ±10%) = 216칸, 열 넷까지 864칸. 판정은 108번(±10%)에 참고 크기 넷을 더해 540번 댄다.
사용: surge_lift_1y.py need  DATA HDIR2 OUT   새 날짜 칸의 앞 37일 체결 가운데 없는 것 → OUT/need_lift.json
      surge_lift_1y.py fetch DATA OUT         → DATA/uptrade_lift/
      surge_lift_1y.py flows DATA OUT         → OUT/hour_flows_lift.npz (새로 받은 것만. OUT/hour_flows.npz 는 box_vol_side_1y 의 것)
      surge_lift_1y.py run   DATA HDIR2 OUT   → OUT/surge_lift_1y.md"""
import glob
import json
import math
import os
import sys
import warnings
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from accum_ticks_1y import rolling_ext, sample_days  # noqa: E402
from box_buy_event_1y import TOL  # noqa: E402
from box_money_hour_1y import usual_hour  # noqa: E402
from box_vol_side_1y import GROUPS, NEW_B, coin_flows, day_tag, load, step_flows  # noqa: E402
from wide_1y import STEP, hour  # noqa: E402

UPS = (0.03, 0.05, 0.07, 0.10, 0.20, 0.30)
DNS = (0.03, 0.05, 0.07, 0.10, 0.20)
PAIRS = ((0.03, 0.03), (0.05, 0.05), (0.07, 0.07), (0.10, 0.10), (0.20, 0.20))      # (오름 크기, 내림 크기) — 통과 기준은 (0.10, 0.10)
MAIN = (0.10, 0.10)
BACK, MIN_N, GRID0 = 180, 120, 168                         # 앞 30일 = 4시간 칸 180개, 문턱을 내는 가장 적은 칸 수, 특징을 재기 시작하는 시(7일 창이 다 드는 첫 칸)
LIFT_UP, LIFT_DN, CD_MIN = 1.3, 1.1, 300
PARTS = ("1년", "앞 절반", "뒤 절반", "새 날짜")
T3 = ("낮음", "가운데", "높음")
FEATS = (("V6", "6시간 거래대금 ÷ 평소", ("1 미만", "1 ~ 2", "2 이상")), ("V24", "24시간 거래대금 ÷ 평소", ("1 미만", "1 ~ 2", "2 이상")), ("V7d", "7일 거래대금 ÷ 평소", ("1 미만", "1 ~ 2", "2 이상")),
         ("S6", "6시간 매수 주도 몫", T3), ("S24", "24시간 매수 주도 몫", T3), ("S7d", "7일 매수 주도 몫", T3),
         ("R24", "24시간 변동폭", T3), ("R7d", "7일 변동폭", T3),
         ("P7d", "7일 고저 안 가격 위치", ("아래 3분의 1", "가운데", "위 3분의 1")), ("M24", "앞 24시간 수익(무리 대비)", ("아래 3분의 1", "가운데", "위 3분의 1")),
         ("A24", "받아냄(큰 매도 · 가격 지킴)", ("꺼짐", "켜짐")), ("G24", "매수 주도가 늘어 감", ("꺼짐", "켜짐")), ("L24", "매수 주도가 끝에 몰림", ("꺼짐", "켜짐")))
OUTS = [("u", 72, x) for x in UPS] + [("d", 72, x) for x in DNS] + [("u", 24, x) for x in UPS] + [("d", 24, x) for x in DNS] + [("t", 0, "0 ~ 6"), ("t", 0, "6 ~ 24"), ("t", 0, "24 ~ 72")]
OI = {o: k for k, o in enumerate(OUTS)}


# ---------------------------------------------------------------- 받을 체결(새 날짜)
def step_need(DATA, HDIR2, OUT):
    d = load(HDIR2)
    names, cumV, t, G, part, h0, nh = (d[k] for k in ("names", "cumV", "t", "G", "part", "h0", "nh"))
    have = set()
    for sub in ("uptrade", "uptrade_wide", "uptrade_side", "uptrade_lift"):
        have |= set(os.path.basename(p)[:-4] for p in glob.glob(str(DATA / sub / "*.zip")))
    hd = (h0 + np.arange(nh)) // 24
    last = hour(NEW_B) // 24
    out, n, n_all = {}, 0, 0
    for i, c in enumerate(names):
        js = np.flatnonzero((G[i] >= 0) & (part == 2))
        if not len(js):
            continue
        a0, a1 = h0 + int(t[js[0]]), h0 + int(t[js[-1]])
        traded = set(int(x) for x in np.unique(hd[np.nan_to_num(np.diff(cumV[i])) > 0]))
        need = [x for x in range((a0 - 168 - BACK * STEP) // 24, (a1 - 1) // 24 + 1) if x in traded and x < last]
        keep = [x for x in need if day_tag(c, x) not in have]
        n_all += len(need)
        if keep:
            out[c] = keep
            n += len(keep)
    (OUT / "need_lift.json").write_text(json.dumps(out))
    print("새 날짜 칸의 앞 37일 종목 · 날 %d, 그 가운데 받을 파일 %d (종목 %d)" % (n_all, n, len(out)), flush=True)


# ---------------------------------------------------------------- 특징
def trailing_pcts(v, back=BACK, qs=(30, 70), min_n=MIN_N):
    """v(칸마다의 값)의 칸 j 마다, 앞 back 칸(그 칸 제외) 가운데 값이 있는 칸이 min_n 개 이상이면 그 값들의 qs 백분위 → (len(qs) × 칸 수). 아니면 nan."""
    from numpy.lib.stride_tricks import sliding_window_view
    out = np.full((len(qs), len(v)), np.nan)
    if len(v) <= back:
        return out
    w = sliding_window_view(v, back)[:-1]                  # w[j] = v[j … j + back − 1] → 칸 j + back 의 문턱
    ok = np.isfinite(w).sum(1) >= min_n
    if ok.any():
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            res = np.nanpercentile(w[ok], qs, axis=1)
        idx = np.flatnonzero(ok) + back
        out[:, idx] = res
    return out


def tercile_own(v, lo, hi):
    """값 v 와 그 종목의 문턱(lo, hi) → 0 낮음 / 1 가운데 / 2 높음, 낼 수 없으면 −1."""
    c = np.full(len(v), -1, dtype=np.int8)
    ok = np.isfinite(v) & np.isfinite(lo) & np.isfinite(hi)
    with np.errstate(invalid="ignore"):
        c[ok] = 1
        c[ok & (v <= lo)] = 0
        c[ok & (v >= hi)] = 2
    return c


def band3(v, a, b):
    """값 v → 0 (v < a) / 1 (a ≤ v < b) / 2 (v ≥ b), 값이 없으면 −1."""
    c = np.full(len(v), -1, dtype=np.int8)
    ok = np.isfinite(v)
    with np.errstate(invalid="ignore"):
        c[ok] = 1
        c[ok & (v < a)] = 0
        c[ok & (v >= b)] = 2
    return c


def win_flow(cb, cs, cv, te, w):
    """누적 매수 · 매도 주도 금액과 '자료 있음' 누적 → 시각 te 직전 w 시간의 (B, S). 그 w 시간에 자료가 다 있어야 낸다."""
    ok = (cv[te] - cv[te - w]) == w
    return np.where(ok, cb[te] - cb[te - w], np.nan), np.where(ok, cs[te] - cs[te - w], np.nan)


def flow_shapes(cb, cv, te):
    """앞 24시간을 6시간 넷으로 → (늘어 감 G24, 끝에 몰림 L24) 0 / 1, 24시간 자료가 다 없으면 −1."""
    ok = (cv[te] - cv[te - 24]) == 24
    b = [cb[te - 18 + 6 * k] - cb[te - 24 + 6 * k] for k in range(4)]
    tot = cb[te] - cb[te - 24]
    g = np.where(ok, ((b[0] < b[1]) & (b[1] < b[2]) & (b[2] < b[3])).astype(np.int8), -1).astype(np.int8)
    l = np.where(ok, ((tot > 0) & (b[3] >= 0.5 * tot)).astype(np.int8), -1).astype(np.int8)
    return g, l


def coin_features(Hc, Lc, Cc, cumC, cumV, flows, te):
    """한 종목의 특징 칸 코드들(te 격자, 무리와 무관한 것만) → {이름: int8 배열}. M24 는 무리 안에서 따로 낸다."""
    out = {}
    with np.errstate(all="ignore"):
        for name, w in (("V6", 6), ("V24", 24), ("V7d", 168)):
            val = cumV[te] - cumV[te - w]
            usual = usual_hour(val[None, :], BACK, -(-w // STEP))[0]
            out[name] = band3(np.where(usual > 0, val / usual, np.nan), 1.0, 2.0)
            if w == 24:
                usual24 = usual
        for name, w in (("R24", 24), ("R7d", 168)):
            hi, lo = rolling_ext(Hc, w, True)[te - 1], rolling_ext(Lc, w, False)[te - 1]
            rng = (hi - lo) / ((cumC[te] - cumC[te - w]) / w)
            rng = np.where(np.isfinite(rng) & (rng > 0), rng, np.nan)
            q = trailing_pcts(rng)
            out[name] = tercile_own(rng, q[0], q[1])
        P = Cc[te - 1]
        hi7, lo7 = rolling_ext(Hc, 168, True)[te - 1], rolling_ext(Lc, 168, False)[te - 1]
        out["P7d"] = band3(np.where(hi7 > lo7, (P - lo7) / (hi7 - lo7), np.nan), 1.0 / 3, 2.0 / 3)
        ret24 = P / Cc[te - 25] - 1
        hb, hs, hv = flows
        cb, cs, cv = (np.concatenate(([0.0], np.cumsum(x))) for x in (hb, hs, hv.astype(float)))
        for name, w in (("S6", 6), ("S24", 24), ("S7d", 168)):
            B, S = win_flow(cb, cs, cv, te, w)
            share = np.where(B + S > 0, B / (B + S), np.nan)
            q = trailing_pcts(share)
            out[name] = tercile_own(share, q[0], q[1])
            if w == 24:
                S24 = S
        a = np.full(len(te), -1, dtype=np.int8)
        ok = np.isfinite(S24) & np.isfinite(usual24) & (usual24 > 0) & np.isfinite(ret24)
        a[ok] = ((S24[ok] / usual24[ok] >= 1.0) & (ret24[ok] >= -0.01)).astype(np.int8)
        out["A24"] = a
        out["G24"], out["L24"] = flow_shapes(cb, cv, te)
    return out, ret24


def cross_tercile(rel):
    """같은 시각 한 무리의 값들(없으면 nan) → 무리 안 3분의 1씩 0 / 1 / 2, 값이 없으면 −1. 값이 셋보다 적으면 모두 −1."""
    c = np.full(len(rel), -1, dtype=np.int8)
    idx = np.flatnonzero(np.isfinite(rel))
    n = len(idx)
    if n < 3:
        return c
    order = idx[np.argsort(rel[idx], kind="stable")]
    c[order] = (np.arange(n) * 3 // n).astype(np.int8)
    return c


# ---------------------------------------------------------------- 배수와 판정
def lift_stats(n_k, a_k, m_k, b_k):
    """7일 묶음마다의 (칸 수, 닿은 칸 수): 그 특징 칸 n_k · a_k, 무리 전체 m_k · b_k → (닿음 비율, 배수, 배수의 ±). 낼 수 없으면 nan."""
    N, A, M, B = float(n_k.sum()), float(a_k.sum()), float(m_k.sum()), float(b_k.sum())
    if N == 0:
        return np.nan, np.nan, np.nan
    p1 = A / N
    if M == 0 or B == 0:
        return p1, np.nan, np.nan
    p0 = B / M
    lift = p1 / p0
    G = int((m_k > 0).sum())
    if A == 0 or G < 5:
        return p1, lift, np.nan
    z = (a_k - p1 * n_k) / A - (b_k - p0 * m_k) / B
    return p1, lift, 1.96 * lift * math.sqrt(G / (G - 1.0) * float((z ** 2).sum()))


def verdict(cd_year, uf, df, ub, db, un, dn):
    """미리 정한 통과 기준 → '통과' / '보류 — …' / '탈락 — …'. u· = 오름 배수, d· = 내림 배수(f 앞 절반, b 뒤 절반, n 새 날짜)."""
    why = []
    if cd_year < CD_MIN:
        why.append("종목 · 날 %d < %d" % (cd_year, CD_MIN))
    for lab, u, d in (("앞 절반", uf, df), ("뒤 절반", ub, db)):
        if not (np.isfinite(u) and np.isfinite(d)):
            why.append("%s 낼 수 없음" % lab)
            continue
        if u < LIFT_UP - 1e-12:
            why.append("%s 오름 %.2f < %.1f" % (lab, u, LIFT_UP))
        if d > LIFT_DN + 1e-12:
            why.append("%s 내림 %.2f > %.1f" % (lab, d, LIFT_DN))
    seen = np.isfinite(un) and np.isfinite(dn)
    if seen and un - dn <= 0:
        why.append("새 날짜에서 부호가 다름(오름 %.2f · 내림 %.2f)" % (un, dn))
    if why:
        return "탈락 — " + ", ".join(why)
    return "통과" if seen else "보류 — 새 날짜 배수를 낼 수 없음"


def step_run(DATA, HDIR2, OUT):
    d = load(HDIR2)
    names, H, L, C, cumC, cumV, t, day, G, P, part, h0, nh = (d[k] for k in ("names", "H", "L", "C", "cumC", "cumV", "t", "day", "G", "P", "part", "h0", "nh"))
    k, nt = len(names), len(t)
    te = np.arange(GRID0 + (t[0] - GRID0) % STEP, t[-1] + 1, STEP)
    pos = (t - te[0]) // STEP
    # 칸의 범위
    samp = sample_days(json.loads((DATA / "baskets.json").read_text(encoding="utf-8")))
    U = G >= 0
    n0_all = int(((G == 0) & (part < 2)[None, :]).sum())
    for i, c in enumerate(names):
        g0y = (G[i] == 0) & (part < 2)
        if g0y.any():
            U[i] &= ~g0y | np.isin(day, np.fromiter(samp.get(c, ()), dtype=np.int64))
    n0_keep = int((U & (G == 0) & (part < 2)[None, :]).sum())
    # 체결
    zs = [np.load(OUT / f) for f in ("hour_flows.npz", "hour_flows_lift.npz") if (OUT / f).exists()]
    by = {}
    for z in zs:
        zc, zci, zday, HB, HS = [str(c) for c in z["coins"]], z["ci"], z["day"], z["hb"], z["hs"]
        for r, ci in enumerate(zci):
            by.setdefault(zc[ci], []).append((int(zday[r]), HB[r], HS[r]))
    hd = (h0 + np.arange(nh)) // 24
    val_h = np.nan_to_num(np.diff(cumV, axis=1))
    F = len(FEATS)
    fi = {f[0]: n for n, f in enumerate(FEATS)}
    codes = np.full((k, nt, F), -1, dtype=np.int8)
    outs = np.zeros((k, nt, len(OUTS)), dtype=bool)
    ret24 = np.full((k, nt), np.nan)
    use = np.flatnonzero(U.any(axis=1))
    for n, i in enumerate(use):
        rows = by.get(names[i], ())
        zero = np.flatnonzero(np.bincount(hd - hd[0], weights=val_h[i]) == 0) + hd[0]
        days = np.array([r[0] for r in rows], dtype=np.int64)
        HBc = np.array([r[1] for r in rows]) if rows else np.zeros((0, 24))
        HSc = np.array([r[2] for r in rows]) if rows else np.zeros((0, 24))
        fl = coin_flows(days, HBc, HSc, range(len(rows)), h0, nh, zero)
        fc, r24 = coin_features(H[i], L[i], C[i], cumC[i], cumV[i], fl, te)
        for name, arr in fc.items():
            codes[i, :, fi[name]] = arr[pos]
        ret24[i] = r24[pos]
        with np.errstate(all="ignore"):
            fmx = {hh: rolling_ext(H[i], hh, True)[np.minimum(t + hh - 1, nh - 1)] for hh in (6, 24, 72)}
            fmn = {hh: rolling_ext(L[i], hh, False)[np.minimum(t + hh - 1, nh - 1)] for hh in (24, 72)}
            for hh in (24, 72):
                for x in UPS:
                    outs[i, :, OI[("u", hh, x)]] = fmx[hh] >= P[i] * (1 + x) * (1 - TOL)
                for x in DNS:
                    outs[i, :, OI[("d", hh, x)]] = fmn[hh] <= P[i] * (1 - x) * (1 + TOL)
            u6 = fmx[6] >= P[i] * 1.10 * (1 - TOL)
        u24, u72 = outs[i, :, OI[("u", 24, 0.10)]], outs[i, :, OI[("u", 72, 0.10)]]
        outs[i, :, OI[("t", 0, "0 ~ 6")]] = u6
        outs[i, :, OI[("t", 0, "6 ~ 24")]] = u24 & ~u6
        outs[i, :, OI[("t", 0, "24 ~ 72")]] = u72 & ~u24
        if n % 60 == 0:
            print("  특징 %d / %d" % (n, len(use)), flush=True)
    # M24: 같은 시각 같은 무리(칸의 범위 안)에서
    for g in range(3):
        m = U & (G == g)
        for j in np.flatnonzero(m.any(axis=0)):
            rel = np.where(m[:, j], ret24[:, j], np.nan)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                med = np.nanmedian(rel)
            ct = cross_tercile(rel - med)
            codes[m[:, j], j, fi["M24"]] = ct[m[:, j]]
    # 납작하게
    ii, jj = np.nonzero(U)
    fg, fpart, fweek, fcd = G[ii, jj].astype(np.int8), part[jj].astype(np.int8), (day[jj] // 7).astype(np.int64), ii.astype(np.int64) * 100000 + day[jj]
    fout, fcode = outs[ii, jj], codes[ii, jj]
    print("  칸 %d (무리 %s)" % (len(ii), [int((fg == g).sum()) for g in range(3)]), flush=True)
    res = {"n0_all": n0_all, "n0_keep": n0_keep, "base": {}, "bins": {}, "undef": {}}
    for g in range(3):
        for p in range(4):
            sel = (fg == g) & ((fpart < 2) if p == 0 else (fpart == p - 1))
            wk = fweek[sel]
            if not len(wk):
                res["base"][(g, p)] = None
                continue
            uw = np.unique(wk)
            wi = np.searchsorted(uw, wk)
            W = len(uw)
            o, cdd, cd_ids = fout[sel], fcode[sel], fcd[sel]
            m_k = np.bincount(wi, minlength=W).astype(float)
            b_k = [np.bincount(wi, weights=o[:, q], minlength=W) for q in range(len(OUTS))]
            res["base"][(g, p)] = {"n": int(sel.sum()), "cd": int(len(np.unique(cd_ids))), "rate": [float(b.sum() / m_k.sum()) for b in b_k]}
            for f, (fname, _lab, bins) in enumerate(FEATS):
                col = cdd[:, f]
                if p == 0:
                    res["undef"][(g, fname)] = float((col < 0).mean())
                for b in range(len(bins)):
                    mk = col == b
                    n_k = np.bincount(wi[mk], minlength=W).astype(float)
                    st = []
                    for q in range(len(OUTS)):
                        a_k = np.bincount(wi[mk], weights=o[mk, q], minlength=W)
                        p1, lift, pm = lift_stats(n_k, a_k, m_k, b_k[q])
                        st.append((p1, lift, pm, float(a_k.sum() / b_k[q].sum()) if b_k[q].sum() > 0 else np.nan))
                    res["bins"][(g, p, fname, b)] = {"n": int(mk.sum()), "cd": int(len(np.unique(cd_ids[mk]))), "st": st}
    write(OUT, res)


def write(OUT, res):
    pct = lambda v: "%.1f%%" % (100 * v) if np.isfinite(v) else "-"
    lf = lambda v: "%.2f" % v if np.isfinite(v) else "-"
    lpm = lambda v, s: "%s ± %s" % (lf(v), ("%.2f" % s) if np.isfinite(s) else "-")
    fmt = lambda v: format(v, ",")
    xl = lambda x: "%d%%" % round(100 * x)
    short = lambda v: v.split(" ")[0]
    U72, D72 = (lambda x: OI[("u", 72, x)]), (lambda x: OI[("d", 72, x)])
    md = ["## 급등 앞 보기 — 그 특징이 있던 때 급등 · 급락은 평소의 몇 배인가 (고문 판정 12/12 ② D, 2026-12-12) [탐색]", "",
          "**살아남은 종목만 본 값이다(지금 거래되는 종목).** 정의와 통과 기준은 계산 전에 `surge_lift_1y.py` 머리에 적었다. 수익 연구가 아니다 — 판단 시각에서 앞으로 재는 닿음 비율만 본다. 박스를 전제로 두지 않는다.",
          "4시간마다의 판단 칸을 그대로 센다(띄우지 않는다 — 칸끼리 겹치므로 ± 는 7일 묶음으로 낸다). 닿음은 1시간봉 고가 · 저가로, 사는 값은 판단 시각 직전 1시간봉 종가다.",
          "배수 = 그 특징 칸의 닿음 비율 ÷ 같은 무리 · 같은 열의 무리 전체 닿음 비율. 덮음 = 닿은 칸 가운데 그 특징 칸에 든 몫.",
          "열: 1년(2025-11-21 ~ 2026-11-20) / 앞 절반 / 뒤 절반(2026-06-01 로 나눔) / 새 날짜(2026-11-21 ~ 2026-12-09). **새 날짜는 12/04 폭락 주를 낀 3주다.**",
          "통과 = 뒤 72시간 +10% 닿음의 오름 배수 ≥ 1.3 이고 −10% 닿음의 내림 배수 ≤ 1.1 이 두 절반 모두, 종목 · 날 300 이상, 새 날짜에서 (오름 배수 − 내림 배수) > 0.",
          "무리 1 ~ 30 의 1년은 그 달 바스켓 종목의 칸만 쓴다(체결이 있는 칸): 판단 칸 %s 가운데 %s (빠진 몫 %s)." % (fmt(res["n0_all"]), fmt(res["n0_keep"]), pct(1 - res["n0_keep"] / max(1, res["n0_all"]))), ""]
    verd = {}
    for g in range(3):
        for fname, _lab, bins in FEATS:
            for b in range(len(bins)):
                for xu, xd in PAIRS:
                    r = [res["bins"].get((g, p, fname, b)) for p in range(4)]
                    get = lambda p, q: r[p]["st"][q][1] if r[p] else np.nan
                    verd[(g, fname, b, xu)] = verdict(r[0]["cd"] if r[0] else 0, get(1, U72(xu)), get(1, D72(xd)), get(2, U72(xu)), get(2, D72(xd)), get(3, U72(xu)), get(3, D72(xd)))
    ok = [(GROUPS[g], f[1], f[2][b], verd[(g, f[0], b, MAIN[0])]) for g in range(3) for f in FEATS for b in range(len(f[2])) if not verd[(g, f[0], b, MAIN[0])].startswith("탈락")]
    md += ["### 통과 기준에 댄 결과 (±10%, 108줄)", "",
           "통과 또는 보류인 줄: %s" % ("없음." if not ok else " / ".join("%s · %s · %s — %s" % o for o in ok)), "",
           "같은 기준을 다른 크기에 대 본 것(참고 — 사용자 12/12 의 ±3 · ±5 · ±7% 와 고문의 둘째 +20%. 작은 목표는 평소에도 자주 닿아 배수가 1 에 가깝다):", ""]
    for xu, xd in PAIRS:
        if (xu, xd) == MAIN:
            continue
        o2 = [(GROUPS[g], f[1], f[2][b], short(verd[(g, f[0], b, xu)])) for g in range(3) for f in FEATS for b in range(len(f[2])) if not verd[(g, f[0], b, xu)].startswith("탈락")]
        md.append("- +%s / −%s: 통과 %d줄, 보류 %d줄%s" % (xl(xu), xl(xd), sum(1 for o in o2 if o[3] == "통과"), sum(1 for o in o2 if o[3] == "보류"),
                                                      (" — " + " / ".join("%s · %s · %s" % o[:3] for o in o2)) if o2 else "."))
    md.append("")
    for g, gn in enumerate(GROUPS):
        base = [res["base"].get((g, p)) for p in range(4)]
        md += ["### %s" % gn, "",
               "무리 전체(칸의 범위): " + " / ".join("%s 칸 %s · 종목 · 날 %s" % (PARTS[p], fmt(base[p]["n"]), fmt(base[p]["cd"])) for p in range(4) if base[p]) + ".", "",
               "| 무리 전체 닿음 비율 | 72시간 오름 +3 / +5 / +7 / +10 / +20 / +30% | 72시간 내림 −3 / −5 / −7 / −10 / −20% | 24시간 +10% / −10% | 처음 +10%: 0 ~ 6 / 6 ~ 24 / 24 ~ 72시간 |", "|---|---|---|---|---|"]
        for p in range(4):
            if not base[p]:
                continue
            rt = base[p]["rate"]
            md.append("| %s | %s | %s | %s / %s | %s |" % (PARTS[p], " / ".join(pct(rt[U72(x)]) for x in UPS), " / ".join(pct(rt[D72(x)]) for x in DNS),
                                                       pct(rt[OI[("u", 24, 0.10)]]), pct(rt[OI[("d", 24, 0.10)]]), " / ".join(pct(rt[OI[("t", 0, s)]]) for s in ("0 ~ 6", "6 ~ 24", "24 ~ 72"))))
        md += ["", "특징을 잴 수 없던 칸의 몫(1년): " + ", ".join("%s %s" % (f[0], pct(res["undef"].get((g, f[0]), np.nan))) for f in FEATS) + ".", "",
               "**주로 보는 것 — 뒤 72시간 +10% 닿음과 −10% 닿음**", "",
               "| 특징 | 칸 | 칸 수 (무리 안 몫) | 종목 · 날 | +10% 닿음 | 오름 배수 | −10% 닿음 | 내림 배수 | 덮음 | 앞 절반: 오름 / 내림 배수 | 뒤 절반 | 새 날짜 (칸 수) | 판정 |",
               "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        iu, idn = U72(0.10), D72(0.10)
        for fname, flab, bins in FEATS:
            for b, bl in enumerate(bins):
                r = [res["bins"].get((g, p, fname, b)) for p in range(4)]
                if not r[0] or r[0]["n"] == 0:
                    md.append("| %s | %s | 0 | | | | | | | | | | |" % (flab, bl))
                    continue
                su, sd = r[0]["st"][iu], r[0]["st"][idn]
                half = lambda p: "%s / %s" % (lf(r[p]["st"][iu][1]), lf(r[p]["st"][idn][1])) if r[p] and r[p]["n"] else "-"
                md.append("| %s | %s | %s (%s) | %s | %s | %s | %s | %s | %s | %s | %s | %s (%s) | %s |" % (
                    flab, bl, fmt(r[0]["n"]), pct(r[0]["n"] / float(base[0]["n"])), fmt(r[0]["cd"]), pct(su[0]), lpm(su[1], su[2]), pct(sd[0]), lpm(sd[1], sd[2]), pct(su[3]),
                    half(1), half(2), half(3), fmt(r[3]["n"]) if r[3] else "0", short(verd[(g, fname, b, 0.10)])))
        md += ["", "**다른 크기 · 다른 시간 (1년, 배수)**", "",
               "| 특징 | 칸 | 72시간 오름 배수 +3 / +5 / +7 / +20 / +30% | 72시간 내림 배수 −3 / −5 / −7 / −20% | 24시간 +10% / −10% 배수 | 처음 +10% 에 닿은 때: 0 ~ 6 / 6 ~ 24 / 24 ~ 72시간 (칸 안 비율) |", "|---|---|---|---|---|---|"]
        for fname, flab, bins in FEATS:
            for b, bl in enumerate(bins):
                r0 = res["bins"].get((g, 0, fname, b))
                if not r0 or r0["n"] == 0:
                    continue
                st = r0["st"]
                md.append("| %s | %s | %s | %s | %s / %s | %s |" % (
                    flab, bl, " / ".join(lf(st[U72(x)][1]) for x in (0.03, 0.05, 0.07, 0.20, 0.30)), " / ".join(lf(st[D72(x)][1]) for x in (0.03, 0.05, 0.07, 0.20)),
                    lf(st[OI[("u", 24, 0.10)]][1]), lf(st[OI[("d", 24, 0.10)]][1]), " / ".join(pct(st[OI[("t", 0, s)]][0]) for s in ("0 ~ 6", "6 ~ 24", "24 ~ 72"))))
        md.append("")
    (OUT / "surge_lift_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:16]))


if __name__ == "__main__":
    step = sys.argv[1]
    if step == "need":
        step_need(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    elif step == "fetch":
        from box_buy_wide_1y import step_fetch
        step_fetch(Path(sys.argv[2]), Path(sys.argv[3]), need_name="need_lift.json", dest_name="uptrade_lift")
    elif step == "flows":
        step_flows(Path(sys.argv[2]), Path(sys.argv[3]), subs=("uptrade_lift",), name="hour_flows_lift.npz")
    elif step == "run":
        step_run(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
