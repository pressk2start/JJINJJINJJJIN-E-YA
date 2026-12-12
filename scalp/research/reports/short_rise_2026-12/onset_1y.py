# -*- coding: utf-8 -*-
"""출발 사건의 앞뒤 — 가격이 움직이기 시작한 시간의 앞 3일을 구간별로 견준다. 고문 판정 2026-12-12 ③ F. [탐색]

제3세션의 '실제 급등에서 출발하는 연구' 를 이 꼴로 받는다. 급등한 저점에서 거꾸로 재면 저점은 지나야 알므로, 그 시간까지의 가격만으로 정해지는 '출발'(1시간에 +3% 오르며 앞 24시간 고점을 넘음)을 사건으로 잡는다.
출발 뒤 이어진 것(±5% 에서 오름 먼저)과 꺾인 것(내림 먼저)의 앞 3일을 겹치지 않는 구간으로 나눠 견주고(표 ① 거꾸로), 거기서 갈린 값으로 출발 사건을 나눠 다시 앞으로 잰다(표 ②).
여기서 나온 것을 돈에 바로 쓰지 않는다. 수익 연구가 아니다. **지금 거래되는 종목만 본 값이다(살아남은 종목).** 1년(2025-11-21 ~ 2026-11-20)은 이미 여러 번 본 구간이다.

[정함 — 고문 판정 12/12 ③ F 가 정한 것. 계산 전에 적는다]
  무리: 31 ~ 100위, 그 밖. 1 ~ 30위는 체결이 있는 칸만 참고로.
  출발 사건(그 시간까지의 가격만으로 정한다): 1시간봉에서 그 시간 종가가 앞 24시간 최고가를 넘고, 그 시간의 상승(종가 ÷ 앞 시간 종가 − 1)이 +3% 이상.
    같은 종목에서 앞 72시간 안에 출발이 없던 첫 시간. 문턱 +2% · +5% 는 건수만 적는다.
  사는 값 = 출발 시간의 종가. 결과는 뒤 6 · 24 · 72시간, 12/12 ③ C 의 문턱들(+3 · +5 · +7 · +10% 닿음, ±3 · ±5 · ±7 · ±10% 먼저 닿음), 최대 상승 · 하락(1시간봉).
  나눔(사건을 한 번 고른 뒤): 이어짐 = 뒤 72시간 ±5% 에서 오름 먼저 / 꺾임 = 내림 먼저 / 그 밖.
  앞 구간(겹치지 않게): 72 ~ 48 / 48 ~ 24 / 24 ~ 12 / 12 ~ 6 / 6 ~ 3 / 3 ~ 1시간 전 / 바로 앞 1시간 / 출발 시간.
  구간마다 재는 값:
    시간당 거래대금 ÷ 평소(출발 72시간 전까지의 앞 30일 시간당 거래대금 중앙값)
    매수 주도 몫 B ÷ (B + S), 시간당 매도 주도 금액 ÷ 평소
    구간 수익, 구간 변동폭 (최고 − 최저) ÷ 평균, 구간 저점 ÷ 앞 구간 저점 − 1
    받아냄: 시간당 매도 주도 금액 ÷ 평소 ≥ 1 인데 구간 수익 ≥ −1% (켜짐 / 꺼짐)
  표 ① 거꾸로: 이어짐 대 꺾임의 구간별 중앙값과 차이(± 는 7일 묶음, 앞 / 뒤 절반).
    출발 사건 전체 대 견줄 시각(같은 종목의 출발 168시간 전, 그 ±72시간 안에 출발이 없을 때)도 나란히.
  표 ② 앞으로: 표 ① 에서 차이가 ± 밖이고 두 절반의 부호가 같은 값만, 출발 사건을 그 값의 3분의 1씩으로 나눠 ±5% 먼저의 (오름 − 내림)을 낸다. 새 날짜 열(2026-11-21 ~ ).
  통과 기준(미리 정함. 결과를 본 뒤 바꾸지 않는다): 표 ② 에서 위 3분의 1 과 아래 3분의 1 의 차이가 10%p 이상, 두 절반 모두, 새 날짜에서 부호 같음, 3분의 1 마다 사건 100 이상.
  훑는 칸 수를 머리에 적는다. 큰 주문 · 가격대 집중은 이 PR 에서 하지 않는다.
[정함 — 쓰기 세션이 더한 것, 2026-12-12, 계산 전]
  · 1시간봉 · 무리 · 기간은 box_vol_side_1y.load 그대로다(끝 2026-12-11 23시). 출발 시간의 무리 = 그 시간의 종가 시각이나 그 앞에서 가장 가까운 4시간 판단 칸의 무리
    (판단 칸의 무리는 그 시각 앞의 자료만으로 정한 것이다). 그 칸에 무리가 없으면(상장 30일 전, 판단 기간 밖, 뒤 72시간 1시간봉 없음) 출발로 세지 않는다.
  · 출발 조건: 그 시간 종가 > 앞 24개 1시간봉의 최고가, 그 시간 종가 ≥ 앞 시간 종가 × 1.03(부동소수점 여유 TOL 포함). 거래가 없던 시간은 앞 종가로 채워져 상승 0 이다.
    띄움은 종목 단위로(무리를 가리지 않고) 앞 72시간 안에 사건이 없던 첫 시간. 사건의 날 = 출발 시간 종가 시각의 날. 앞 / 뒤 절반은 2026-06-01, 새 날짜는 2026-11-21 부터.
  · 1 ~ 30위(참고)의 1년은 그 달 바스켓 종목의 사건만 쓴다(체결이 있고 뒤를 보지 않는 기준). 통과 기준은 31 ~ 100위 · 그 밖에만 댄다.
  · 그 뒤: 사는 값 P = 출발 시간의 종가, 뒤 = 그다음 1시간봉부터 72개. 닿음 = 고가 ≥ P × (1 + x), 저가 ≤ P × (1 − x)(TOL 포함). 같은 시간에 둘 다 닿으면 '같이'(이어짐도 꺾임도 아니다).
  · 구간은 출발 시간의 봉 번호 h 로: 72 ~ 48시간 전 = 봉 h − 72 … h − 49, …, 3 ~ 1시간 전 = 봉 h − 3 · h − 2, 바로 앞 1시간 = 봉 h − 1, 출발 시간 = 봉 h.
    구간 수익 = 구간 마지막 봉 종가 ÷ 구간 바로 앞 봉 종가 − 1. 구간 변동폭 = (구간 최고가 − 최저가) ÷ 구간 종가 평균. 첫 구간(72 ~ 48)의 '앞 구간 저점' 은 96 ~ 72시간 전의 저점이다.
    평소 = 봉 h − 792 … h − 73 (720개)의 시간당 거래대금 중앙값(거래 0 인 시간도 넣는다). 평소가 0 이면 평소로 나눈 값은 없다.
    체결로 내는 값(매수 주도 몫, 매도 ÷ 평소, 받아냄)은 그 구간의 모든 시간에 체결 자료가 있어야 낸다(1시간봉 거래대금이 0 인 날은 체결 0). B + S = 0 이면 몫은 없다.
  · 표 ① 의 차이: 값마다 이어짐의 중앙값 − 꺾임의 중앙값(받아냄은 켜진 몫의 차이). ± 는 사건의 달력 7일 묶음을 400번 다시 뽑아 낸 표준편차 × 1.96(씨앗 고정). 묶음이 5개 미만이면 '-'.
    '± 밖' = |차이| > ±. '두 절반의 부호가 같은' = 앞 절반 · 뒤 절반의 차이가 1년 차이와 같은 부호(0 이 아님).
    견줄 시각 = 봉 h − 168 을 출발 시간 자리에 놓고 같은 구간을 잰 것. 그 봉의 앞뒤 72시간(봉 h − 240 … h − 96)에 출발 조건을 채운 봉이 하나도 없을 때만 쓴다(짝이 있는 사건만 견준다).
  · 표 ② : 3분의 1 의 경계는 그 무리 1년 사건의 값(값이 있는 것)의 33.3 · 66.7번째 백분위로 한 번 정하고, 절반 · 새 날짜에도 같은 경계를 쓴다. 받아냄은 켜짐 / 꺼짐으로 나눈다(위 = 켜짐, 아래 = 꺼짐).
    차이 D = 방향 × ((오름 − 내림)[위] − (오름 − 내림)[아래]), 방향 = 표 ① 에서 이어짐 쪽이 컸으면 +1, 작았으면 −1.
    통과 = D ≥ 10%p 가 두 절반 모두, 새 날짜에서 D > 0(위 · 아래에 새 날짜 사건이 있어 낼 수 있을 때. 낼 수 없으면 '보류'), 위 · 가운데 · 아래(받아냄은 켜짐 · 꺼짐)마다 1년 사건 100 이상.
    ±3 · ±7 · ±10% 의 D(1년)를 참고 열로 적는다. 표 ① 로 값을 고르고 같은 사건으로 표 ② 를 내므로 1년 안의 D 는 좋게 치우친다 — 새 날짜 열이 그 밖의 유일한 확인이다.
  · 훑는 칸: 표 ① 은 무리마다 구간 8 × 값 7 = 56칸(이어짐 대 꺾임) + 56칸(출발 대 견줄 시각), 무리 셋이면 336칸. 표 ② 는 표 ① 에서 고른 값의 수만큼(결과 글에 적는다).
[첫 결과를 본 뒤 더한 것, 2026-12-12 — 정의와 통과 기준은 그대로다]
  · 눈금 재기: 표 ① 은 값 112개(무리 둘 × 구간 8 × 값 7)를 훑어 고르고 표 ② 는 같은 사건으로 내므로, 아무 이어짐이 없어도 통과가 나올 수 있다.
    결과(±5% 먼저의 점수)를 사건끼리 섞어 값과의 이어짐을 끊고 같은 고르기 · 판정을 100번 되풀이해(그 안의 ± 는 100번 다시 뽑기), 섞은 자료에서 고른 값 · 통과가 몇 개 나오는지 적는다.
    섞는 법 둘: '열 안'(1년끼리 · 새 날짜끼리), '주 안'(같은 무리 · 같은 7일 묶음 안에서만 — 주마다의 장세가 남는 더 엄한 눈금).
  · 표 ② 의 새 날짜 차이는 소수 둘째 자리까지 적는다(0 에 가까운 값의 부호를 보이려고).
사용: onset_1y.py DATA HDIR2 OUT   (HDIR2 = 늘린 1시간봉 폴더, OUT 에 hour_flows.npz · hour_flows_lift.npz) → OUT/onset_1y.md"""
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from accum_ticks_1y import rolling_ext, sample_days  # noqa: E402
from box_buy_event_1y import TOL, outcome, space_events  # noqa: E402
from box_vol_side_1y import GROUPS, coin_flows, load  # noqa: E402
from wide_1y import END, SPLIT, hour  # noqa: E402

XS = (0.03, 0.05, 0.07, 0.10)
MAIN_X = 0.05
RISE, RISE_ALT = 0.03, (0.02, 0.05)
LOOK, GAP, CTRL_BACK, USUAL_N = 24, 72, 168, 720
IVS = (("72 ~ 48시간 전", 72, 48), ("48 ~ 24시간 전", 48, 24), ("24 ~ 12시간 전", 24, 12), ("12 ~ 6시간 전", 12, 6), ("6 ~ 3시간 전", 6, 3), ("3 ~ 1시간 전", 3, 1),
       ("바로 앞 1시간", 1, 0), ("출발 시간", 0, -1))                    # (이름, a, b): 봉 h − a … h − b − 1
VALS = (("vol", "시간당 거래대금 ÷ 평소", "x"), ("share", "매수 주도 몫", "s"), ("sell", "시간당 매도 주도 ÷ 평소", "x"), ("ret", "구간 수익", "%"),
        ("rng", "구간 변동폭", "%"), ("low", "구간 저점 ÷ 앞 구간 저점 − 1", "%"), ("absorb", "받아냄(켜진 몫)", "r"))
PARTS = ("1년", "앞 절반", "뒤 절반", "새 날짜")
BOOT, SEED, WEEK_MIN = 400, 7, 5
PASS_D, TER_MIN, ROW_MIN = 0.10, 100, 30
N_PERM, BOOT_PERM, SEED_PERM = 100, 100, 11                # 눈금 재기: 섞는 횟수, 그 안에서 ± 를 내는 다시 뽑기 횟수, 씨앗


# ---------------------------------------------------------------- 출발과 구간 값
def onset_mask(H, L, C, rise=RISE, look=LOOK):
    """1시간봉(한 종목) → 봉마다 '출발 조건'(그 봉 종가 > 앞 look 봉의 최고가, 종가 ≥ 앞 봉 종가 × (1 + rise)). 자료가 모자란 봉은 거짓."""
    n = len(C)
    out = np.zeros(n, dtype=bool)
    if n <= look:
        return out
    prev = np.full(n, np.nan)
    prev[look:] = rolling_ext(H, look, True)[look - 1:n - 1]         # 봉 h 의 앞 look 봉(h − look … h − 1)의 최고가
    pc = np.concatenate(([np.nan], C[:-1]))
    with np.errstate(invalid="ignore"):
        out = np.isfinite(prev) & np.isfinite(pc) & (C > prev) & (C >= pc * (1 + rise) * (1 - TOL))
    return out


def hour_groups(G_i, t, nh):
    """판단 칸마다의 무리(한 종목) → 1시간봉마다, 그 봉의 종가 시각이나 그 앞에서 가장 가까운 판단 칸의 무리. 없으면 −1."""
    hh = np.arange(nh)
    step = int(t[1] - t[0])
    j = ((hh + 1) // step * step - int(t[0])) // step
    ok = (j >= 0) & (j < len(t))
    return np.where(ok, G_i[np.clip(j, 0, len(t) - 1)], -1)


def interval_values(Hc, Lc, Cc, val_h, cumV, cb, cs, cv, h):
    """출발 시간의 봉 번호 h → (구간 8 × 값 7) 배열. 낼 수 없는 값은 nan. 받아냄은 1 / 0."""
    out = np.full((len(IVS), len(VALS)), np.nan)
    if h - 72 - USUAL_N < 0 or h - 96 < 0 or h >= len(Cc):
        return out
    usual = float(np.median(val_h[h - 72 - USUAL_N:h - 72]))
    prev_low = float(np.min(Lc[h - 96:h - 72]))
    for k, (_n, a, b) in enumerate(IVS):
        s, e = h - a, h - b
        hours = e - s
        hi, lo, cm = float(np.max(Hc[s:e])), float(np.min(Lc[s:e])), float(np.mean(Cc[s:e]))
        ret = Cc[e - 1] / Cc[s - 1] - 1 if Cc[s - 1] > 0 else np.nan
        out[k, 3] = ret
        out[k, 4] = (hi - lo) / cm if cm > 0 else np.nan
        out[k, 5] = lo / prev_low - 1 if prev_low > 0 else np.nan
        prev_low = lo
        if usual > 0:
            out[k, 0] = (cumV[e] - cumV[s]) / hours / usual
        if (cv[e] - cv[s]) == hours:
            B, S = cb[e] - cb[s], cs[e] - cs[s]
            if B + S > 0:
                out[k, 1] = B / (B + S)
            if usual > 0:
                out[k, 2] = S / hours / usual
                if np.isfinite(ret):
                    out[k, 6] = 1.0 if (out[k, 2] >= 1.0 and ret >= -0.01) else 0.0
    return out


# ---------------------------------------------------------------- 견주기
def boot_pm(weeks, fn, n_boot=BOOT, seed=SEED):
    """사건의 7일 묶음을 되풀이해 뽑아 fn(뽑힌 사건 번호들)의 표준편차 × 1.96. 묶음이 WEEK_MIN 개 미만이거나 절반 넘게 낼 수 없으면 nan."""
    uw = np.unique(weeks)
    if len(uw) < WEEK_MIN:
        return np.nan
    by = [np.flatnonzero(weeks == w) for w in uw]
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        ii = np.concatenate([by[k] for k in rng.integers(0, len(uw), len(uw))])
        v = fn(ii)
        if np.isfinite(v):
            vals.append(v)
    return 1.96 * float(np.std(vals)) if len(vals) >= n_boot // 2 else np.nan


def center(v, kind):
    """값들의 가운데: 받아냄('r')은 켜진 몫(평균), 그 밖은 중앙값. 값이 없으면 nan."""
    v = v[np.isfinite(v)]
    if not len(v):
        return np.nan
    return float(np.mean(v)) if kind == "r" else float(np.median(v))


def two_diff(v, lab, weeks, kind, a=1, b=-1, n_boot=BOOT):
    """lab 이 a 인 사건과 b 인 사건의 가운데 값 차이 → (a 쪽, b 쪽, 차이, ±, a 쪽 수, b 쪽 수)."""
    fa, fb = np.isfinite(v) & (lab == a), np.isfinite(v) & (lab == b)
    ca, cb_ = center(v[fa], kind), center(v[fb], kind)
    d = ca - cb_ if np.isfinite(ca) and np.isfinite(cb_) else np.nan
    pm = boot_pm(weeks, lambda ii: center(v[ii][lab[ii] == a], kind) - center(v[ii][lab[ii] == b], kind), n_boot=n_boot) if np.isfinite(d) else np.nan
    return ca, cb_, d, pm, int(fa.sum()), int(fb.sum())


def plain_diff(v, lab, kind, a=1, b=-1):
    """lab 이 a 인 사건과 b 인 사건의 가운데 값 차이(± 없이)."""
    ca, cb_ = center(v[lab == a], kind), center(v[lab == b], kind)
    return ca - cb_ if np.isfinite(ca) and np.isfinite(cb_) else np.nan


def tercile_cuts(v):
    """값이 있는 것의 33.3 · 66.7번째 백분위."""
    v = v[np.isfinite(v)]
    return (float(np.percentile(v, 100 / 3.0)), float(np.percentile(v, 200 / 3.0))) if len(v) >= 3 else (np.nan, np.nan)


def tercile_of(v, cuts, kind):
    """값 → 0 아래 / 1 가운데 / 2 위(받아냄은 0 꺼짐 / 2 켜짐), 값이 없으면 −1."""
    c = np.full(len(v), -1, dtype=np.int8)
    ok = np.isfinite(v)
    if kind == "r":
        c[ok & (v < 0.5)] = 0
        c[ok & (v >= 0.5)] = 2
        return c
    with np.errstate(invalid="ignore"):
        c[ok] = 1
        c[ok & (v <= cuts[0])] = 0
        c[ok & (v > cuts[1])] = 2
    return c


def verdict(n_bins, d_front, d_back, d_new):
    """미리 정한 통과 기준 → '통과' / '보류 — …' / '탈락 — …'. n_bins = 3분의 1 마다의 1년 사건 수, d· = 방향을 맞춘 (위 − 아래) 차이."""
    why = []
    if min(n_bins) < TER_MIN:
        why.append("사건 %d < %d" % (min(n_bins), TER_MIN))
    for lab, dv in (("앞 절반", d_front), ("뒤 절반", d_back)):
        if not np.isfinite(dv):
            why.append("%s 낼 수 없음" % lab)
        elif dv < PASS_D - 1e-12:
            why.append("%s %+.1f%%p < 10" % (lab, 100 * dv))
    seen = np.isfinite(d_new)
    if seen and d_new <= 0:
        why.append("새 날짜에서 부호가 다름(%+.1f%%p)" % (100 * d_new))
    if why:
        return "탈락 — " + ", ".join(why)
    return "통과" if seen else "보류 — 새 날짜 값을 낼 수 없음"


def tercile_gap(s, ter, mask, sgn):
    """mask 인 사건에서 방향을 맞춘 (위 3분의 1 의 평균 점수 − 아래 3분의 1 의 평균 점수). 어느 한쪽이 비면 nan."""
    up, lo = mask & (ter == 2), mask & (ter == 0)
    if not up.any() or not lo.any():
        return np.nan
    return sgn * (float(s[up].mean()) - float(s[lo].mean()))


def screen_count(Fg, s5, part, week, n_boot=BOOT):
    """한 무리의 사건들(값 Fg: 사건 × 구간 × 값, ±5% 점수 s5, 열 part, 7일 묶음 week)에 표 ① 의 고르기와 표 ② 의 통과 기준을 그대로 댄 것 → (고른 값 수, 통과 수, 보류 수)."""
    lab = s5.astype(np.int64)
    y = part < 2
    n_sel = n_pass = n_hold = 0
    for vi, (_k, _n, kind) in enumerate(VALS):
        for ki in range(len(IVS)):
            v = Fg[:, ki, vi]
            dv, pm = two_diff(v[y], lab[y], week[y], kind, n_boot=n_boot)[2:4]
            if not (np.isfinite(dv) and np.isfinite(pm) and abs(dv) > pm):
                continue
            hv = [plain_diff(v[y & (part == hp)], lab[y & (part == hp)], kind) for hp in (0, 1)]
            if not all(np.isfinite(x) and x != 0 and (x > 0) == (dv > 0) for x in hv):
                continue
            n_sel += 1
            sgn = 1.0 if dv > 0 else -1.0
            ter = tercile_of(v, tercile_cuts(v[y]), kind)
            nb3 = [int((y & (ter == b)).sum()) for b in ((0, 2) if kind == "r" else (0, 1, 2))]
            vd = verdict(nb3, tercile_gap(s5, ter, part == 0, sgn), tercile_gap(s5, ter, part == 1, sgn), tercile_gap(s5, ter, part == 2, sgn))
            n_pass += vd == "통과"
            n_hold += vd.startswith("보류")
    return n_sel, n_pass, n_hold


def shuffle_calibration(F, s5, E, groups=(1, 2), n_perm=N_PERM, n_boot=BOOT_PERM, seed=SEED_PERM):
    """결과(±5% 점수)를 사건끼리 섞어 값과의 이어짐을 끊고 같은 절차를 되풀이 → {섞는 법: [(고른 값 수, 통과 수, 보류 수), …]}.
    '열 안' = 1년끼리 · 새 날짜끼리 섞는다. '주 안' = 같은 무리 · 같은 7일 묶음 안에서만 섞는다(주마다의 장세는 그대로 남는다 — 더 엄한 눈금)."""
    rng = np.random.default_rng(seed)
    out = {"열 안": [], "주 안": []}
    for mode in out:
        for _ in range(n_perm):
            tot = np.zeros(3, dtype=np.int64)
            for g in groups:
                idx = np.flatnonzero(E["g"] == g)
                s, prt, wk = s5[idx].copy(), E["part"][idx], E["week"][idx]
                blocks = [prt < 2, prt == 2] if mode == "열 안" else [wk == w for w in np.unique(wk)]
                for m in blocks:
                    s[m] = rng.permutation(s[m])
                tot += np.array(screen_count(F[idx], s, prt, wk, n_boot))
            out[mode].append(tuple(int(x) for x in tot))
    return out


def score_of(first):
    return 1.0 if first == "up" else (-1.0 if first == "dn" else 0.0)


# ---------------------------------------------------------------- 계산
def collect(DATA, HDIR2, OUT):
    d = load(HDIR2)
    names, H, L, C, cumV, t, G, h0, nh = (d[k] for k in ("names", "H", "L", "C", "cumV", "t", "G", "h0", "nh"))
    samp = sample_days(json.loads((DATA / "baskets.json").read_text(encoding="utf-8")))
    zs = [np.load(OUT / f) for f in ("hour_flows.npz", "hour_flows_lift.npz") if (OUT / f).exists()]
    by = {}
    for z in zs:
        zc, zci, zday, HB, HS = [str(c) for c in z["coins"]], z["ci"], z["day"], z["hb"], z["hs"]
        for r, ci in enumerate(zci):
            by.setdefault(zc[ci], []).append((int(zday[r]), HB[r], HS[r]))
    hd = (h0 + np.arange(nh)) // 24
    day_end, day_split = hour(END) // 24, hour(SPLIT) // 24
    ev = {k: [] for k in ("coin", "h", "g", "part", "day")}
    feats, ctrl, outs = [], [], []
    alt = {r: np.zeros(3, dtype=np.int64) for r in RISE_ALT}
    for i, c in enumerate(names):
        if not (G[i] >= 0).any():
            continue
        Gh = hour_groups(G[i], t, nh)
        dayh = (h0 + np.arange(nh) + 1) // 24
        elig = Gh >= 0
        bk = np.isin(dayh, np.fromiter(samp.get(c, ()), dtype=np.int64))
        elig &= ~((Gh == 0) & (dayh < day_end)) | bk                     # 1 ~ 30위의 1년은 바스켓 종목만
        raw = onset_mask(H[i], L[i], C[i])
        for r in RISE_ALT:                                              # 다른 문턱은 건수만(1년)
            m = space_events(onset_mask(H[i], L[i], C[i], rise=r) & elig, gap=GAP)
            for g in range(3):
                alt[r][g] += int((m & (Gh == g) & (dayh < day_end)).sum())
        hs_ev = np.flatnonzero(space_events(raw & elig, gap=GAP))
        if not len(hs_ev):
            continue
        val_h = np.nan_to_num(np.diff(cumV[i]))
        rows = by.get(c, ())
        zero = np.flatnonzero(np.bincount(hd - hd[0], weights=val_h) == 0) + hd[0]
        fl = coin_flows(np.array([r[0] for r in rows], dtype=np.int64), np.array([r[1] for r in rows]) if rows else np.zeros((0, 24)),
                        np.array([r[2] for r in rows]) if rows else np.zeros((0, 24)), range(len(rows)), h0, nh, zero)
        cb, cs, cv = (np.concatenate(([0.0], np.cumsum(x))) for x in (fl[0], fl[1], fl[2].astype(float)))
        craw = np.concatenate(([0], np.cumsum(raw)))
        for h in hs_ev:
            h = int(h)
            o = outcome(H[i], L[i], float(C[i, h]), h + 1, horizons=(6, 24, 72), minfrac=0.0, per_hour=1, ups=XS, dns=XS, firsts=XS)
            if o[72] is None:
                continue
            ev["coin"].append(i)
            ev["h"].append(h)
            ev["g"].append(int(Gh[h]))
            ev["day"].append(int(dayh[h]))
            ev["part"].append(2 if dayh[h] >= day_end else (1 if dayh[h] >= day_split else 0))
            feats.append(interval_values(H[i], L[i], C[i], val_h, cumV[i], cb, cs, cv, h))
            hc = h - CTRL_BACK
            if hc - GAP >= 0 and (craw[hc + GAP + 1] - craw[hc - GAP]) == 0:
                ctrl.append(interval_values(H[i], L[i], C[i], val_h, cumV[i], cb, cs, cv, hc))
            else:
                ctrl.append(np.full((len(IVS), len(VALS)), np.nan))
            outs.append({"up": o[72]["up"], "dn": o[72]["dn"], "f": {x: o[72][("f", x)] for x in XS},
                         "u": {(hh, x): bool(np.isfinite(o[hh][("u", x)])) for hh in (6, 24, 72) for x in XS},
                         "d": {(hh, x): bool(np.isfinite(o[hh][("d", x)])) for hh in (6, 24, 72) for x in XS}})
    E = {k: np.array(v) for k, v in ev.items()}
    E["week"] = E["day"] // 7
    return names, E, np.array(feats), np.array(ctrl), outs, alt


def main(DATA, HDIR2, OUT):
    names, E, F, Fc, outs, alt = collect(DATA, HDIR2, OUT)
    n = len(outs)
    print("  사건 %d (무리 %s)" % (n, [int((E["g"] == g).sum()) for g in range(3)]), flush=True)
    sc = {x: np.array([score_of(o["f"][x]) for o in outs]) for x in XS}
    lab = sc[MAIN_X].astype(np.int64)                                    # +1 이어짐, −1 꺾임, 0 그 밖
    year = E["part"] < 2
    pct = lambda v: "%.1f%%" % (100 * v) if np.isfinite(v) else "-"
    pp = lambda v: "%+.1f" % (100 * v) if np.isfinite(v) else "-"
    ppm = lambda v, e: "%s ± %s" % (pp(v), ("%.1f" % (100 * e)) if np.isfinite(e) else "-")
    fmt = lambda v: format(v, ",")

    def show(v, kind, signed=False):
        if not np.isfinite(v):
            return "-"
        if kind == "x":
            return ("%+.2f" if signed else "%.2f") % v
        if kind == "s":
            return ("%+.3f" if signed else "%.3f") % v
        return ("%+.2f%%" if signed else "%.2f%%") % (100 * v) if kind == "%" else ("%+.1f%%p" if signed else "%.1f%%") % (100 * v)

    md = ["## 출발 사건의 앞뒤 — 가격이 움직이기 시작한 시간의 앞 3일 (고문 판정 12/12 ③ F, 2026-12-12) [탐색]", "",
          "**살아남은 종목만 본 값이다(지금 거래되는 종목).** 정의와 통과 기준은 계산 전에 `onset_1y.py` 머리에 적었다. 수익 연구가 아니다.",
          "출발 = 1시간봉 종가가 앞 24시간 최고가를 넘고 그 시간에 +3% 이상 오른 시간(같은 종목 72시간 띄움). 사는 값은 그 시간의 종가, 그 뒤는 1시간봉으로 본다.",
          "이어짐 = 뒤 72시간 ±5% 에서 오름 먼저, 꺾임 = 내림 먼저. 열: 1년(2025-11-21 ~ 2026-11-20) / 앞 절반 / 뒤 절반(2026-06-01) / 새 날짜(2026-11-21 ~ ). **새 날짜는 12/04 폭락 주를 낀 3주다.**",
          "± 는 사건의 7일 묶음을 400번 다시 뽑아 낸 것이다. 1 ~ 30위는 참고다(1년은 그 달 바스켓 종목만).",
          "문턱을 달리한 출발의 건수(1년, 1 ~ 30위 / 31 ~ 100위 / 그 밖): " + " · ".join("+%d%% %s" % (round(100 * r), " / ".join(fmt(int(x)) for x in alt[r])) for r in RISE_ALT)
          + " · +3%% %s." % " / ".join(fmt(int((year & (E["g"] == g)).sum())) for g in range(3)), ""]
    summary = []
    for g in (1, 2, 0):
        gm = E["g"] == g
        md += ["### %s%s" % (GROUPS[g], " (참고)" if g == 0 else ""), "",
               "**출발 뒤**", "",
               "| 열 | 사건 | 종목 | 상위 5종목 몫 | 이어짐 / 꺾임 / 그 밖 | 뒤 6시간 +3 / +5 / +7 / +10% | 24시간 | 72시간 | 72시간 내림 −3 / −5 / −7 / −10% | ±3% 먼저: 오름 / 내림 | ±7% | ±10% | 72시간 최대 상승 · 하락(중앙) |",
               "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for p, pn in enumerate(PARTS):
            m = gm & (year if p == 0 else (E["part"] == p - 1))
            idx = np.flatnonzero(m)
            if len(idx) < ROW_MIN:
                md.append("| %s | %d건 | | | | | | | | | | | |" % (pn, len(idx)))
                continue
            cs_ = np.bincount(E["coin"][idx])
            top5 = np.sort(cs_)[::-1][:5].sum() / float(len(idx))
            r = lambda kind, hh: " / ".join(pct(np.mean([outs[q][kind][(hh, x)] for q in idx])) for x in XS)
            fr = lambda x: "%s / %s" % (pct(np.mean(sc[x][idx] > 0)), pct(np.mean(sc[x][idx] < 0)))
            md.append("| %s | %s | %d | %s | %s / %s / %s | %s | %s | %s | %s | %s | %s | %s | %s · %s |" % (
                pn, fmt(len(idx)), int((cs_ > 0).sum()), pct(top5), pct(np.mean(lab[idx] > 0)), pct(np.mean(lab[idx] < 0)), pct(np.mean(lab[idx] == 0)),
                r("u", 6), r("u", 24), r("u", 72), r("d", 72), fr(0.03), fr(0.07), fr(0.10),
                pct(np.median([outs[q]["up"] for q in idx])), pct(np.median([outs[q]["dn"] for q in idx]))))
        # ---- 표 ①
        iy = np.flatnonzero(gm & year)
        wk = E["week"][iy]
        md += ["", "**표 ① 거꾸로 — 이어짐 대 꺾임, 출발 대 견줄 시각 (1년)**", "",
               "| 값 | 구간 | 이어짐 (수) | 꺾임 (수) | 차이 ± | 앞 절반 · 뒤 절반의 차이 | 표 ② 로 | 출발 전체 | 견줄 시각 (짝 수) | 차이 ± |", "|---|---|---|---|---|---|---|---|---|---|"]
        picked = []
        for vi, (vk, vn, kind) in enumerate(VALS):
            for ki, (kn, _a, _b) in enumerate(IVS):
                v = F[iy, ki, vi]
                ca, cb_, dv, pm, na, nb = two_diff(v, lab[iy], wk, kind)
                halves = []
                for hp in (0, 1):
                    mh = E["part"][iy] == hp
                    halves.append(plain_diff(v[mh], lab[iy][mh], kind) if mh.any() else np.nan)
                sel = np.isfinite(dv) and np.isfinite(pm) and abs(dv) > pm and all(np.isfinite(x) and x != 0 and (x > 0) == (dv > 0) for x in halves)
                if sel:
                    picked.append((vi, ki, 1.0 if dv > 0 else -1.0, dv, pm))
                vc = Fc[iy, ki, vi]
                pair = np.isfinite(v) & np.isfinite(vc)
                ea, ec = center(v[pair], kind), center(vc[pair], kind)
                dc = ea - ec if pair.any() else np.nan
                pmc = boot_pm(wk[pair], lambda ii: center(v[pair][ii], kind) - center(vc[pair][ii], kind)) if pair.sum() >= ROW_MIN else np.nan
                md.append("| %s | %s | %s (%d) | %s (%d) | %s ± %s | %s · %s | %s | %s | %s (%d) | %s ± %s |" % (
                    vn, kn, show(ca, kind), na, show(cb_, kind), nb, show(dv, kind, True), show(pm, kind).lstrip("+") if np.isfinite(pm) else "-",
                    show(halves[0], kind, True), show(halves[1], kind, True), "○" if sel else "", show(ea, kind), show(ec, kind), int(pair.sum()),
                    show(dc, kind, True), show(pmc, kind) if np.isfinite(pmc) else "-"))
        # ---- 표 ②
        md += ["", "**표 ② 앞으로 — 표 ① 에서 고른 값(%d개)으로 출발 사건을 3분의 1씩 나눠 ±5%% 먼저의 (오름 − 내림)**" % len(picked), ""]
        if not picked:
            md += ["고른 값이 없다.", ""]
        else:
            md += ["| 값 · 구간 | 이어짐 쪽이 | 경계 | 아래 / 가운데 / 위: 사건 · (오름 − 내림) (1년) | 방향 맞춘 (위 − 아래) %p: 1년 ± | 앞 절반 | 뒤 절반 | 새 날짜 (위 · 아래 사건) | ±3 / ±7 / ±10% (1년) | 판정 |",
                   "|---|---|---|---|---|---|---|---|---|---|"]
        ia = np.flatnonzero(gm)
        for vi, ki, sgn, dv, pm in picked:
            vk, vn, kind = VALS[vi]
            v_all = F[ia, ki, vi]
            cuts = tercile_cuts(F[iy, ki, vi])
            ter = tercile_of(v_all, cuts, kind)
            prt = E["part"][ia]
            wka = E["week"][ia]

            def D(mask, x=MAIN_X, with_pm=False):
                up, lo = mask & (ter == 2), mask & (ter == 0)
                if not up.any() or not lo.any():
                    return (np.nan, np.nan) if with_pm else np.nan
                s = sc[x][ia]
                val = sgn * (float(s[up].mean()) - float(s[lo].mean()))
                if not with_pm:
                    return val
                sub = np.flatnonzero(mask)
                return val, boot_pm(wka[sub], lambda ii: sgn * (np.mean(s[sub][ii][ter[sub][ii] == 2]) - np.mean(s[sub][ii][ter[sub][ii] == 0]))
                                    if (ter[sub][ii] == 2).any() and (ter[sub][ii] == 0).any() else np.nan)
            my = prt < 2
            nb3 = [int((my & (ter == b)).sum()) for b in ((0, 2) if kind == "r" else (0, 1, 2))]
            d1, p1 = D(my, with_pm=True)
            df, db, dn = D(prt == 0), D(prt == 1), D(prt == 2)
            vd = verdict(nb3, df, db, dn) if g != 0 else "참고(1 ~ 30위)"
            cells = " / ".join("%d · %s" % (int((my & (ter == b)).sum()), pp(float(sc[MAIN_X][ia][my & (ter == b)].mean())) if (my & (ter == b)).any() else "-") for b in (0, 1, 2))
            md.append("| %s · %s | %s | %s | %s | %s | %s | %s | %s (%d · %d) | %s | %s |" % (
                vn, IVS[ki][0], "큼" if sgn > 0 else "작음", "켜짐 / 꺼짐" if kind == "r" else "%s · %s" % (show(cuts[0], kind), show(cuts[1], kind)), cells,
                ppm(d1, p1), pp(df), pp(db), ("%+.2f" % (100 * dn)) if np.isfinite(dn) else "-", int(((prt == 2) & (ter == 2)).sum()), int(((prt == 2) & (ter == 0)).sum()),
                " / ".join(pp(D(my, x)) for x in (0.03, 0.07, 0.10)), vd))
            if g != 0:
                summary.append((GROUPS[g], vn, IVS[ki][0], vd))
        md.append("")
    ok = [s for s in summary if not s[3].startswith("탈락")]
    n_pass = sum(1 for s in ok if s[3] == "통과")
    head = ["### 통과 기준에 댄 결과 (31 ~ 100위 · 그 밖)", "",
            "표 ① 에서 고른 값 %d개 가운데 통과 %d, 보류 %d. %s" % (len(summary), n_pass, sum(1 for s in ok if s[3].startswith("보류")),
                                                        ("→ " + " / ".join("%s · %s · %s — %s" % s for s in ok)) if ok else ""), ""]
    chk = np.zeros(3, dtype=np.int64)
    for g in (1, 2):
        idx = np.flatnonzero(E["g"] == g)
        chk += np.array(screen_count(F[idx], sc[MAIN_X][idx], E["part"][idx], E["week"][idx]))
    cal = shuffle_calibration(F, sc[MAIN_X], E)
    head += ["**눈금 — 결과를 섞어 같은 절차를 되풀이한 것(첫 결과를 본 뒤 더한 것, 통과 기준은 그대로).** 값 112개(무리 둘 × 구간 8 × 값 7)를 훑어 고르고 같은 사건으로 표 ② 를 내므로, 아무 이어짐이 없어도 고른 값과 통과가 나온다.",
             "결과(±5%% 먼저의 점수)를 사건끼리 섞어 값과의 이어짐을 끊고 고르기 · 판정을 %d번 되풀이했다(그 안의 ± 는 %d번 다시 뽑기). 섞지 않은 것을 같은 함수로 세면 고른 값 %d · 통과 %d · 보류 %d 다." % (
                 N_PERM, BOOT_PERM, chk[0], chk[1], chk[2]), "",
             "| 섞는 법 | 고른 값 수(평균) | 통과 수(평균) | 통과가 %d개 이상 나온 횟수 | 통과가 하나라도 나온 횟수 |" % max(1, n_pass), "|---|---|---|---|---|"]
    for mode, rows in cal.items():
        a = np.array(rows)
        head.append("| %s | %.1f | %.2f | %d / %d | %d / %d |" % (mode, a[:, 0].mean(), a[:, 1].mean(), int((a[:, 1] >= max(1, n_pass)).sum()), len(a), int((a[:, 1] >= 1).sum()), len(a)))
    head += ["", "'열 안' 은 1년끼리 · 새 날짜끼리 섞은 것, '주 안' 은 같은 무리 · 같은 7일 묶음 안에서만 섞은 것이다(주마다의 장세가 남으므로 더 엄하다).", ""]
    md = md[:8] + head + md[8:]
    (OUT / "onset_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:12]))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
