# -*- coding: utf-8 -*-
"""종목 범위 넓히기 2 — 오르는 장과 내리는 장을 나눠 보고, 거래가 붙어 가는 단계를 본다. 업비트 KRW 전 종목 1시간봉 1년치, 고문 판정 2026-12-10 ④ C-2. [탐색]

**살아남은 종목만 본 값이다** — 업비트에서 지금 거래되는 종목만 받을 수 있어, 이 1년 사이 상장 폐지된 종목은 없다.
이 해는 전 종목이 하루 −0.35% 쯤 내린 해였다. wide_1y.md 의 맞대칭 청산 어림이 음인 것은 '안 닿은 것의 끝 평균' 이 낮기 때문이다 — 시장 상태로 나눠 그 몫을 본다.
여기서 나온 것을 돈에 바로 쓰지 않는다. 체결 방향·주문 크기·호가는 없다(1시간봉만).

[정함 — 고문 판정 12/10 ④ C-2 가 정한 것. 계산 전에 적는다]
  시장 상태 둘: BTC 앞 7일 수익 > 0 / ≤ 0, 전 종목 앞 7일 수익의 중앙값 > 0 / ≤ 0.
    무리 전체·활성화·첫 활성화·가격 위치 위·아래의 네 숫자와 끝 가격을 상태별로.
  거래대금 배수 단계(앞 24시간 ÷ 앞 30일 하루 중앙값): 0.5 미만 / 0.5 ~ 1 / 1 ~ 2 / 2 ~ 3 / 3 ~ 5 / 5 이상 별 그 뒤.
  첫 활성화 앞 72시간에 단계가 어떻게 올라왔나(2배를 처음 넘은 뒤 5배까지 걸린 시간, 그동안의 가격 변화)를 +15% 먼저 닿은 것과 나머지로.
  살아남은 종목만이라는 한계를 표 머리에 적는다.
[정함 — 쓰기 세션이 더한 것, 2026-12-10, 계산 전]
  · 자료·판단 칸(4시간마다)·무리(앞 30일 거래대금 1 ~ 30위 / 31 ~ 100위 / 그 밖)·활성화·그 뒤를 재는 법은 wide_1y.py 그대로다(wide_1y.prepare).
  · 앞 7일 수익 = 판단 시각 직전 시간의 종가 ÷ 168시간 전의 종가 − 1. '전 종목' 은 그 시각에 쓸 수 있는 종목(상장 30일 지남, 스테이블·금 연동 아님) 전부다.
    시장 상태는 판단 시각까지의 값만으로 정해진다.
  · 가격 위치는 7일 창의 것이다(아래 = 창 고저의 아래 3분의 1, 위 = 위 3분의 1).
  · 상태별 표에는 뒤 72시간의 네 숫자(x = 15%. 같은 시간에 둘 다 닿으면 내림 먼저)와 맞대칭 청산 어림, 끝 가격의 평균(견주지 않은 값)과 같은 날 전 종목과의 차이를 적는다.
    어림의 비용 뒤 값 = 수수료 0.10% + 살 때 호가 한 칸 + (+15% 지정가로 판 것이 아니면) 팔 때 호가 한 칸.
  · 배수 단계별 표는 무리마다. 뒤 72시간의 ±15% 닿음, 네 숫자, 끝 가격의 차이(7일 묶음 ±), 앞 절반 / 뒤 절반.
  · 첫 활성화 앞의 길: 첫 활성화 칸에서 거꾸로 72시간(18칸) 안에서 배수가 2 이상이 된 가장 이른 칸을 찾는다. 걸린 시간 = 그 칸부터 첫 활성화까지(없으면 0 — 한 번에 뛴 것).
    그동안의 가격 변화 = 첫 활성화 때의 값 ÷ 그 칸의 값 − 1. 앞 72시간 전체의 가격 변화도 적는다. 2배를 넘은 칸이 72시간 앞보다 더 이르면 72시간으로 친다.
  훑는 칸: 상태 4 × 무리 3 × 줄 5 × 6, 단계 6 × 무리 3 × 8, 첫 활성화 앞 3 × 2 × 5. 표만 남긴다(원자료·가공자료는 올리지 않는다).
[더함 — 2026-12-10, 첫 결과를 본 뒤. 정의는 그대로 두고 점검 표를 붙였다]
  · 오르는 장(전 종목 중앙값 > 0, BTC 앞 7일 > 0)의 '그 밖' 무리에서 어림이 비용 뒤에도 0 을 넘는 칸이 나왔다. 그것이 몇 번의 오르는 구간·몇 달에 기댄 것인지 보려고,
    그 칸들의 건당 손익(비용 뒤)을 앞 절반 / 뒤 절반, 묶음의 첫 칸만, 달력의 달마다(0 을 넘은 달 수), 그 상태가 이어진 구간마다(0 을 넘은 구간 수)로 적는다.
    구간 = 그 시장 상태가 끊기지 않고 이어진 판단 칸들. 칸이 200개보다 적은 달·구간은 세지 않는다.
[더함 — 고문 판정 12/10 ⑥ 2(사용자 제안 2026-12-10 '박스 매집형에 금액 크기 조건'). 계산 전에 적는다. 문턱은 여기 적은 것뿐이고 결과를 보고 바꾸지 않는다]
  1시간봉의 박스 + 거래 크기(세 무리 모두):
    박스 = 창(3·7일)의 (최고 − 최저) ÷ 평균이 그 종목 앞 30일 같은 길이 창 값의 30번째 백분위 이하.
    그 안에서 창 거래대금 ÷ 평소 같은 길이 거래대금(앞 30일 중앙값): 1배 미만 / 1 ~ 2배 / 2배 이상.
    그 뒤는 라와 같다(뒤 24·72시간, ±15% 네 숫자, 끝 가격). 시장 상태로도 나눈다.
[정함 — 쓰기 세션이 더한 것, 2026-12-10, 계산 전]
  · 최고·최저 = 창 안 1시간봉 고가의 최대·저가의 최소, 평균 = 창 안 1시간 종가의 평균. 창이 상장 앞에 걸치면 값이 없다.
  · '앞 30일 같은 길이 창 값' = 판단 칸(4시간마다)에서 잰 같은 값의 앞 180칸(그 칸 제외). 180칸이 다 있어야 문턱을 낸다(상장 뒤 30일 + 창 길이가 지나야 한다).
    평소 같은 길이 거래대금 = 같은 180칸에서 잰 창 거래대금의 중앙값. 창은 4시간마다 한 칸씩 밀리므로 지금 창과 앞의 창들이 겹친다.
    (wide_1y 의 '거래대금 배수' 는 창의 하루 평균 ÷ 앞 30일 하루 중앙값이라 이것과 다르다.)
  · 줄: 무리 3 × 창 2 × (박스 전체 / 1배 미만 / 1 ~ 2배 / 2배 이상). 견줄 것으로 무리 전체를 같이 적는다.
    뒤 24·72시간의 네 숫자(x = 15%)와 어림, 뒤 72시간 어림의 비용 뒤 값, 끝 가격의 같은 날 전 종목과의 차이(뒤 24·72시간, 7일 묶음 ±), 뒤 72시간의 앞 절반 / 뒤 절반.
    시장 상태별 표는 뒤 72시간만. 칸이 200개보다 적은 줄은 건수만 적는다.
  훑는 칸: 무리 3 × 창 2 × 4줄 × 8 + 시장 상태 4 × 무리 3 × 창 2 × 4줄 × 4.
사용: wide2_1y.py run DIR OUT     (DIR 은 wide_1y.py 와 같다) → OUT/wide2_1y.md
      wide2_1y.py state DIR OUT   시간마다의 시장 상태 → OUT/market_state.npz (rise_ladder_1y.py 가 읽는다)"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from long_window_1y import tick_of  # noqa: E402
from wide_1y import A, GROUPS, STEP, X, day_diff, four, hour, pm, prepare, roll, win_sum  # noqa: E402

WEEK_H = 168
STAGES = ((0.0, 0.5, "0.5배 미만"), (0.5, 1.0, "0.5 ~ 1배"), (1.0, 2.0, "1 ~ 2배"), (2.0, 3.0, "2 ~ 3배"), (3.0, 5.0, "3 ~ 5배"), (5.0, np.inf, "5배 이상"))
STATE_LAB = (("btc_up", "BTC 앞 7일 > 0"), ("btc_dn", "BTC 앞 7일 ≤ 0"), ("all_up", "전 종목 중앙값 > 0"), ("all_dn", "전 종목 중앙값 ≤ 0"))
BACK = 18                                                   # 72시간 = 4시간 칸 18개
BOX_W = (("3일", 72), ("7일", 168))
BOX_BACK, BOX_Q, BOX_MIN = 180, 30, 200                     # 앞 30일 = 4시간 칸 180개, 30번째 백분위, 줄을 적는 가장 적은 칸 수
VOL_T = ((0.0, 1.0, "1배 미만"), (1.0, 2.0, "1 ~ 2배"), (2.0, np.inf, "2배 이상"))


def market_state(C, kb, eligible, t):
    """판단 시각 t(시간 번호 배열)마다 BTC 앞 7일 수익과, 쓸 수 있는 종목들의 앞 7일 수익의 중앙값. → (btc7, med7) 길이 len(t). 값이 없으면 nan."""
    ok = t - 1 - WEEK_H >= 0
    a, b = np.maximum(t - 1 - WEEK_H, 0), t - 1
    with np.errstate(all="ignore"):
        r = np.where(ok[None, :], C[:, b] / C[:, a] - 1, np.nan)
        med = np.nanmedian(np.where(eligible, r, np.nan), axis=0)
    return r[kb], med


def ramp(m24, P, fa, back=BACK):
    """첫 활성화 칸마다: 앞 back 칸 안에서 배수가 2 이상이 된 가장 이른 칸까지 거슬러, (걸린 칸 수, 그동안의 가격 변화, 앞 back 칸 전체의 가격 변화). → 종목·칸 좌표와 세 배열"""
    ii, jj = np.nonzero(fa)
    steps, chg, chg_all = np.zeros(len(ii)), np.zeros(len(ii)), np.full(len(ii), np.nan)
    for n, (i, j) in enumerate(zip(ii, jj)):
        lo = max(0, j - back)
        seg = m24[i, lo:j]
        hit = np.flatnonzero(seg >= 2.0)
        if len(hit):
            k = lo + int(hit[0])
            steps[n] = j - k
            chg[n] = P[i, j] / P[i, k] - 1 if np.isfinite(P[i, k]) and P[i, k] > 0 else np.nan
        if j - back >= 0 and np.isfinite(P[i, j - back]) and P[i, j - back] > 0:
            chg_all[n] = P[i, j] / P[i, j - back] - 1
    return ii, jj, steps, chg, chg_all


def trailing_cut(v, back, q):
    """v(종목 수 × 칸 수)의 칸마다, 그 종목 앞 back 칸(그 칸 제외) 값의 q 번째 백분위. 앞 back 칸이 다 있어야 낸다(아니면 nan)."""
    from numpy.lib.stride_tricks import sliding_window_view
    out = np.full(v.shape, np.nan)
    if v.shape[1] <= back:
        return out
    for i in range(v.shape[0]):
        w = sliding_window_view(v[i], back)[:-1]                                      # w[j] = 칸 j … j + back − 1 → 칸 j + back 의 문턱
        fin = np.isfinite(w).all(1)
        if fin.any():
            out[i, back:][fin] = np.percentile(w[fin], q, axis=1)
    return out


def hour_box(H, L, C, cumC, cumV, t, w, back=BOX_BACK, q=BOX_Q):
    """판단 시각 t 마다 → (box, vol). box = 창 w 시간의 (최고 − 최저) ÷ 평균 종가가 그 종목 앞 back 칸의 같은 값의 q 번째 백분위 이하.
    vol = 창 거래대금 ÷ 앞 back 칸에서 잰 같은 길이 창 거래대금의 중앙값. 잴 수 없으면 box 는 거짓, vol 은 nan."""
    te = np.arange(w + (t[0] - w) % STEP, t[-1] + 1, STEP)                           # t 보다 앞에서부터 같은 간격으로(앞 30일의 값을 내려고)
    first = np.array([np.flatnonzero(np.isfinite(C[i]))[0] if np.isfinite(C[i]).any() else 10 ** 9 for i in range(C.shape[0])])
    with np.errstate(all="ignore"):
        rng = (roll(H, w, True, te) - roll(L, w, False, te)) / (win_sum(cumC, te, w) / w)
        val = win_sum(cumV, te, w)
    inside = (te[None, :] - w) >= first[:, None]                                     # 창이 상장 뒤에 다 들어 있다
    rng, val = np.where(inside & np.isfinite(rng) & (rng > 0), rng, np.nan), np.where(inside, val, np.nan)
    cut, med = trailing_cut(rng, back, q), trailing_cut(val, back, 50)
    pos = (t - te[0]) // STEP
    with np.errstate(all="ignore"):
        box = np.isfinite(cut) & (rng <= cut)
        vol = np.where(med > 0, val / med, np.nan)
    return box[:, pos], vol[:, pos]


def step_state(DIR, OUT):
    d = prepare(DIR)
    C, kb, t, ok = d["C"], d["kb"], d["t"], d["ok"]
    hrs = np.arange(WEEK_H + 1, C.shape[1] + 1)                                      # 시간마다(1분봉 연구가 분 → 시간으로 찾아 쓴다)
    first = np.array([np.flatnonzero(np.isfinite(C[i]))[0] if np.isfinite(C[i]).any() else 10 ** 9 for i in range(C.shape[0])])
    first = np.where(first <= 24, -10 ** 6, first)                                  # 구간 첫날에 이미 있던 종목은 상장 30일이 지난 것으로(wide_1y 와 같다)
    elig = (hrs[None, :] - first[:, None]) >= 720
    btc7, med7 = market_state(C, kb, elig, hrs)
    np.savez(OUT / "market_state.npz", hour0=hour(A), hours=hrs + hour(A), btc7=btc7, med7=med7)
    print("시간 %d개, BTC 앞 7일 > 0 인 시간 %.0f%%, 전 종목 중앙값 > 0 인 시간 %.0f%%" % (len(hrs), 100 * np.nanmean(btc7 > 0), 100 * np.nanmean(med7 > 0)))


def main(DIR, OUT):
    d = prepare(DIR)
    names, C, kb, t, day, half, P, ok, G, m24, act, fa, OC, SH = (d[k] for k in ("names", "C", "kb", "t", "day", "half", "P", "ok", "G", "m24", "act", "fa", "OC", "SH"))
    e72, f72 = OC["72시간"]["end"], OC["72시간"]["first"]
    e24, f24 = OC["24시간"]["end"], OC["24시간"]["first"]
    btc7, med7 = market_state(C, kb, G >= 0, t)                                      # 무리(G)는 판단 시각까지의 값만으로 정해져 있다
    ST = {"btc_up": btc7 > 0, "btc_dn": btc7 <= 0, "all_up": med7 > 0, "all_dn": med7 <= 0}
    with np.errstate(all="ignore"):
        tk = tick_of(P) / P
        cost = 0.001 + tk * np.where(f72 == 1, 1.0, 2.0)
    pos = SH["7일"]
    note = "**살아남은 종목만 본 값이다(상장 폐지된 종목은 없다).**"
    md = ["## 종목 범위 넓히기 2 — 시장 상태와 거래대금의 단계 (고문 판정 12/10 ④ C-2 + ⑥ 2 박스와 거래 크기, 2026-12-10) [탐색]", "",
          "`wide_1y.md` 와 같은 자료(KRW %d종목 1시간봉, 4시간마다 판단)다. 정의는 계산 전에 `wide2_1y.py` 머리에 적었다. %s" % (len(names), note),
          "네 숫자 = +15% 에 먼저 닿은 비율 / −15% 에 먼저 닿은 비율 / 둘 다 안 닿은 비율 / 안 닿은 것의 끝 평균 → 맞대칭 청산 어림(비용 전), 뒤 72시간. ± 는 달력 7일씩 묶은 1.96 × 표준오차(%p)다.", "",
          "### 시장 상태의 크기", "", "| 시장 상태 | 판단 칸(4시간마다)의 비율 | 그때 전 종목의 뒤 72시간 끝 평균 |", "|---|---|---|"]
    for key, lab in STATE_LAB:
        M = ok & ST[key][None, :]
        md.append("| %s | %.0f%% | %+.2f%% |" % (lab, 100.0 * np.nanmean(ST[key][np.isfinite(btc7) & np.isfinite(med7)]), 100 * float(np.nanmean(e72[M]))))
    md.append("")

    def line(name, M):
        n = int(M.sum())
        f = four(f72[M], e72[M])
        if f is None:
            return "| %s | %s | - | - | - | - |" % (name, format(n, ","))
        pay = np.where(f72[M] == 1, X, np.where(f72[M] == -1, -X, e72[M]))
        return "| %s | %s | %.1f%% / %.1f%% / %.0f%% / %+.2f%% → %+.2f%% | %+.2f%% | %+.2f%% | %s |" % (
            name, format(n, ","), 100 * f[0], 100 * f[1], 100 * f[2], 100 * f[3], 100 * f[4], 100 * float(np.nanmean(pay - cost[M])), 100 * float(np.nanmean(e72[M])), pm(day_diff(M, ok, e72, day)))
    for key, lab in STATE_LAB:
        st = ST[key][None, :]
        md += ["### 시장 상태: %s — %s" % (lab, note), "", "| 무리 · 모습 | 칸 | 네 숫자 → 어림 | 어림(비용 뒤) | 끝 가격 평균 | 끝: 같은 날 전 종목과의 차이 |", "|---|---|---|---|---|---|"]
        for g in range(3):
            base = ok & (G == g) & st
            for nm, M in (("무리 전체", base), ("활성화(5배 이상)", act & base), ("첫 활성화", fa & base), ("가격 위치 위(7일 창)", base & pos["pos_hi"]), ("가격 위치 아래(7일 창)", base & pos["pos_lo"])):
                md.append(line("%s · %s" % (GROUPS[g], nm), M))
        md.append("")
    md += ["### 거래대금 배수의 단계 — 앞 24시간 거래대금 ÷ 앞 30일 하루 중앙값. %s" % note, "",
           "| 무리 | 단계 | 칸 (무리 안 비율) | 뒤 72시간: +15% / −15% 닿음 | 네 숫자 → 어림 | 어림(비용 뒤) | 끝: 같은 날 전 종목과의 차이 | 앞 절반 | 뒤 절반 |", "|---|---|---|---|---|---|---|---|---|"]
    for g in range(3):
        base = ok & (G == g)
        bn = int(base.sum())
        for lo, hi, lab in STAGES:
            with np.errstate(invalid="ignore"):
                M = base & (m24 >= lo) & (m24 < hi)
            n = int(M.sum())
            f = four(f72[M], e72[M])
            if f is None:
                md.append("| %s | %s | %s | - | - | - | - | - | - |" % (GROUPS[g], lab, format(n, ",")))
                continue
            pay = np.where(f72[M] == 1, X, np.where(f72[M] == -1, -X, e72[M]))
            md.append("| %s | %s | %s (%.1f%%) | %.1f%% / %.1f%% | %.1f%% / %.1f%% / %.0f%% / %+.2f%% → %+.2f%% | %+.2f%% | %s | %s | %s |" % (
                GROUPS[g], lab, format(n, ","), 100.0 * n / max(1, bn), 100 * OC["72시간"]["up"][M].mean(), 100 * OC["72시간"]["dn"][M].mean(),
                100 * f[0], 100 * f[1], 100 * f[2], 100 * f[3], 100 * f[4], 100 * float(np.nanmean(pay - cost[M])),
                pm(day_diff(M, ok, e72, day)), pm(day_diff(M & (half == 0)[None, :], ok, e72, day)), pm(day_diff(M & (half == 1)[None, :], ok, e72, day))))
    md.append("")
    pay_all = np.where(f72 == 1, X, np.where(f72 == -1, -X, e72)) - cost
    mon = day.astype("datetime64[D]").astype("datetime64[M]").astype(int)
    md += ["### 점검 (첫 결과를 본 뒤 더한 것) — 오르는 장에서 어림이 0 을 넘은 칸들의 건당 손익(비용 뒤). %s" % note, "",
           "| 시장 상태 | 무리 · 모습 | 칸 | 앞 절반 / 뒤 절반 | 묶음 첫 칸만 | 0 을 넘은 달 | 그 상태가 이어진 구간 수(날 수) | 0 을 넘은 구간 |", "|---|---|---|---|---|---|---|---|"]
    for key in ("all_up", "btc_up"):
        st1 = ST[key] & np.isfinite(btc7) & np.isfinite(med7)
        spell = np.cumsum(np.concatenate(([0], (st1[1:] != st1[:-1]).astype(int))))           # 상태가 바뀔 때마다 번호가 는다
        for g, nm, extra in ((2, "무리 전체", None), (2, "가격 위치 위(7일 창)", pos["pos_hi"]), (2, "거래대금 2 ~ 5배", (m24 >= 2) & (m24 < 5)), (1, "무리 전체", None), (0, "무리 전체", None)):
            M = ok & (G == g) & st1[None, :]
            if extra is not None:
                M = M & extra
            st = M & ~np.concatenate((np.zeros((M.shape[0], 1), dtype=bool), M[:, :-1]), axis=1)
            cnt = lambda idx: [float(np.nanmean(pay_all[M & (idx == v)[None, :]])) for v in np.unique(idx[st1]) if int((M & (idx == v)[None, :]).sum()) >= 200]
            ms, sp = cnt(mon), cnt(spell)
            h0, h1 = M & (half == 0)[None, :], M & (half == 1)[None, :]
            f_ = lambda m_: "%+.2f%%" % (100 * float(np.nanmean(pay_all[m_]))) if m_.any() else "-"
            md.append("| %s | %s · %s | %s | %s / %s | %s (%s개) | %d / %d | %d (%d일) | %d / %d |" % (
                dict(STATE_LAB)[key], GROUPS[g], nm, format(int(M.sum()), ","), f_(h0), f_(h1), f_(st), format(int(st.sum()), ","), sum(1 for v in ms if v > 0), len(ms),
                len(np.unique(spell[st1])), len(np.unique(day[st1])), sum(1 for v in sp if v > 0), len(sp)))
    md.append("")
    ii, jj, steps, chg, chg_all = ramp(m24, P, fa)
    win = f72[ii, jj] == 1
    md += ["### 첫 활성화 앞 72시간 — 2배를 처음 넘은 뒤 5배까지. %s" % note, "",
           "| 무리 | | 건수 | 한 번에 뛴 것(앞 72시간에 2배 이상인 칸이 없음) | 걸린 시간(중앙, 한 번에 뛴 것 빼고) | 그동안의 가격 변화(중앙) | 앞 72시간 전체의 가격 변화(중앙) |", "|---|---|---|---|---|---|---|"]
    med_ = lambda v: float(np.nanmedian(v)) if len(v) and np.isfinite(v).any() else float("nan")
    for g in range(3):
        gm = G[ii, jj] == g
        for lab, m_ in (("+15% 에 먼저 닿은 것", gm & win), ("나머지", gm & ~win)):
            n = int(m_.sum())
            if n < 20:
                md.append("| %s | %s | %d | - | - | - | - |" % (GROUPS[g], lab, n))
                continue
            slow = m_ & (steps > 0)
            md.append("| %s | %s | %s | %.0f%% | %.0f시간 | %+.1f%% | %+.1f%% |" % (GROUPS[g], lab, format(n, ","), 100.0 * (steps[m_] == 0).mean(), 4 * med_(steps[slow]), 100 * med_(chg[slow]), 100 * med_(chg_all[m_])))
    md.append("")
    BX = {wn: hour_box(d["H"], d["L"], C, d["cumC"], d["cumV"], t, wh) for wn, wh in BOX_W}
    fo = lambda f: "-" if f is None else "%.1f%% / %.1f%% / %.0f%% / %+.2f%% → %+.2f%%" % (100 * f[0], 100 * f[1], 100 * f[2], 100 * f[3], 100 * f[4])

    def box_rows(base):
        """(이름, 칸) 줄들: 무리 전체, 그리고 창마다 박스 전체와 거래 크기 셋."""
        rows = [("무리 전체", base)]
        for wn, _wh in BOX_W:
            box, vol = BX[wn]
            rows.append(("%s 박스 전체" % wn, base & box))
            with np.errstate(invalid="ignore"):
                rows += [("%s 박스 · 거래 %s" % (wn, lab), base & box & (vol >= lo) & (vol < hi)) for lo, hi, lab in VOL_T]
        return rows
    md += ["### 1시간봉의 박스 + 거래 크기 (고문 판정 12/10 ⑥ 2) — %s" % note, "",
           "박스 = 창의 (최고 − 최저) ÷ 평균이 그 종목 앞 30일 같은 길이 창 값의 30번째 백분위 이하. 거래 크기 = 창 거래대금 ÷ 앞 30일 같은 길이 창 거래대금의 중앙값. 칸이 %d개보다 적은 줄은 건수만 적었다." % BOX_MIN, "",
           "| 무리 | 줄 | 칸 (무리 안 비율) | 네 숫자 뒤 24시간 → 어림 | 네 숫자 뒤 72시간 → 어림 | 72시간 어림(비용 뒤) | 뒤 24시간 끝: 같은 날 전 종목과의 차이 | 뒤 72시간 끝: 차이 | 72시간: 앞 절반 | 뒤 절반 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for g in range(3):
        base = ok & (G == g)
        bn = int(base.sum())
        for nm, M in box_rows(base):
            n = int(M.sum())
            if n < BOX_MIN:
                md.append("| %s | %s | %s | - | - | - | - | - | - | - |" % (GROUPS[g], nm, format(n, ",")))
                continue
            md.append("| %s | %s | %s (%.1f%%) | %s | %s | %+.2f%% | %s | %s | %s | %s |" % (
                GROUPS[g], nm, format(n, ","), 100.0 * n / max(1, bn), fo(four(f24[M], e24[M])), fo(four(f72[M], e72[M])), 100 * float(np.nanmean(pay_all[M])),
                pm(day_diff(M, ok, e24, day)), pm(day_diff(M, ok, e72, day)), pm(day_diff(M & (half == 0)[None, :], ok, e72, day)), pm(day_diff(M & (half == 1)[None, :], ok, e72, day))))
    md.append("")
    for key, lab in STATE_LAB:
        st = ST[key][None, :]
        md += ["### 박스 + 거래 크기, 시장 상태: %s (뒤 72시간) — %s" % (lab, note), "", "| 무리 · 줄 | 칸 | 네 숫자 → 어림 | 어림(비용 뒤) | 끝 가격 평균 | 끝: 같은 날 전 종목과의 차이 |", "|---|---|---|---|---|---|"]
        for g in range(3):
            for nm, M in box_rows(ok & (G == g) & st):
                md.append(line("%s · %s" % (GROUPS[g], nm), M) if int(M.sum()) >= BOX_MIN else "| %s · %s | %s | - | - | - | - |" % (GROUPS[g], nm, format(int(M.sum()), ",")))
        md.append("")
    (OUT / "wide2_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    step, DIR, OUT = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    if step == "state":
        step_state(DIR, OUT)
    else:
        main(DIR, OUT)
