# -*- coding: utf-8 -*-
"""가격대별 누적 거래 — 어느 가격에서 얼마나 거래됐나, 그 가격대를 벗어난 뒤는 어떤가. 업비트 체결 1년치 + 1분봉, 고문 판정 2026-12-10 ③ E 순서 사. [탐색]

지금까지는 '언제 얼마나' 거래됐는지를 봤다. 여기서는 '어느 가격에서' 거래됐는지를 본다 — 며칠 동안 좁은 가격대에서 많은 물량이 손바뀜한 뒤(박스) 그 가격대를 벗어나는 경우다
(사용자 지시 2026-12-09 '몇 시간·며칠 전부터 매집했을 것', 제3세션 요청). 과거에 거래된 물량은 지금 호가에 남은 물량이 아니다 — 실제 매도 저항은 고문이 녹화 호가로 본다.
여기서 나온 것을 돈에 바로 쓰지 않는다. 1년(2025-11-21 ~ 2026-11-20)의 가격은 이미 여러 번 본 구간이다.

[정함 — 고문 판정 12/10 ③ E 가 정한 것. 계산 전에 적는다]
  분마다의 매수·매도 주도 금액을 그 분의 (고가 + 저가 + 종가) ÷ 3 가격에 놓는다(어림). 가격 칸은 0.5% 폭(로그). 창 3·7·14일. 판단은 15분 칸, 판단 시각까지의 자료만.
  재는 값:
    P1 위쪽 비중: 창 거래대금 가운데 지금 가격보다 위에서 거래된 비중
    P2 바로 위 비중(지금 ~ +3%), P2b 바로 아래 비중(−3% ~ 지금)
    P3 집중도: 가장 많이 거래된 칸(POC) ±1% 안의 비중
    P4 POC 대비 위치: 지금 가격 ÷ POC − 1
    P5 POC 이동: 세 토막의 POC 가 줄곧 오름 / 줄곧 내림 / ±0.5% 안
    P6 체류: 창의 분 가운데 지금 가격 ±1% 안에 있던 분의 비중
    P7 받아냄: POC ±1% 안 거래 가운데 매도 주도 금액의 비중
  묶음: 그 종목 앞 30일 값의 30·70번째 백분위(낮음·높음). P5 는 세 가지 그대로.
  이름 붙인 모습: 박스 매집형 = P3 높음 · P6 높음 · P7 높음 · 창 수익(그 시각 바스켓 안) 가운데 무리.
  이탈 사건: 창 거래대금의 70% 가 든 가격 범위(POC 에서 양쪽으로 넓혀 감)의 위 끝을 15분 종가가 처음 넘은 칸(위 이탈), 아래 끝을 처음 깬 칸(아래 이탈). 직전 24시간에 같은 쪽 이탈이 없을 때만.
  그 뒤 6·24·72시간: 끝 가격(같은 날 전체 대비), 네 숫자(x = 2·5%).
  견줄 것: 박스 매집형에서의 위 이탈과 그 밖의 위 이탈, 이탈하지 않은 박스 매집형. 변동폭 묶음 안에서도.
  앞 절반 / 뒤 절반, 7일 묶음 ±, 훑은 칸 수를 적는다.
[정함 — 쓰기 세션이 더한 것, 2026-12-10, 계산 전]
  · 가격 칸 = floor(ln(가격) ÷ ln(1.005)). 거래가 없던 분은 금액이 0 이라 거래대금에는 들지 않고, P6(체류)에는 그 분의 값(앞 종가)으로 든다.
  · 창의 모든 분에 체결 파일이 있어야 한다. 지금 가격 = 판단 시각 직전 분의 종가(P). '위' 는 P 가 든 칸보다 위의 칸, '바로 위' 는 그 위 여섯 칸(+3%), '바로 아래' 는 그 아래 여섯 칸.
    'POC ±1%' 는 POC 칸과 양옆 두 칸씩(다섯 칸, 2.5% 폭), '지금 가격 ±1%' 도 P 의 칸과 양옆 두 칸씩이다. POC 의 가격은 그 칸의 가운데 값이다.
  · P5: 세 토막(W ÷ 3)마다의 POC 칸이 앞 < 가운데 < 뒤 면 오름, 반대면 내림, 셋의 (최대 − 최소)가 한 칸 이하면 '제자리', 나머지는 '그 밖'(적지 않는다).
  · 70% 범위: POC 칸에서 시작해 위·아래 이웃 칸 가운데 거래대금이 큰 쪽을 하나씩 더해 70% 를 넘을 때까지. 위 끝 = 범위의 맨 위 칸의 위쪽 가장자리, 아래 끝 = 맨 아래 칸의 아래쪽 가장자리.
  · 이탈은 **직전 칸에서 잰 범위**와 견준다(이번 15분의 거래가 범위를 넓히기 전의 것). 위 이탈 = P > 직전 칸의 위 끝이고, 앞 24시간(96칸)에 그런 칸이 없었던 것. 아래 이탈도 같다.
  · 박스 매집형에서의 위 이탈 = 위 이탈이고 직전 칸이 박스 매집형이었던 것. 이탈하지 않은 박스 매집형 = 박스 매집형이고 P 가 직전 칸의 범위 안에 있는 칸.
  · 창 수익의 무리(그 시각 표본 종목들 사이의 3분의 1씩)와 변동폭 묶음, 뒤를 재는 법(끝 가격의 같은 날 전체와의 차이, 7일 묶음 ±, 절반 경계 앞 사흘 제외, 뒤 72시간의 15분 칸이 5% 넘게 빈 칸 제외),
    네 숫자는 trend_more_1y.py 의 것 그대로다. 주로 보는 뒤는 24시간이다.
  · 이탈은 드문 사건이다(하루에 한두 칸). 이탈 줄의 끝 가격 차이는 사건마다 (그 칸의 끝 가격 − 같은 날 전체 평균)을 내어 사건 수로 고르게 평균한다
    (모습 줄은 trend_1y 와 같이 날마다 칸 4개 이상인 날의 날 평균을 쓴다 — 그 규칙을 드문 사건에 쓰면 이탈이 몰린 날만 남는다). 사건이 30개보다 적으면 적지 않는다.
  훑는 칸: 창 3 × (P 일곱 × 2 + P5 셋 + 박스 1 + 이탈 2 + 견줄 것 3 + 변동폭 묶음별 9) × (끝 3 + 네 숫자 6). 표만 남긴다(체결 원자료·가공자료는 올리지 않는다).
[더함·고침 — 고문 판정 12/10 ④ C-3·B-4 와 제3세션의 사후 검토, 2026-12-10. 다시 돌리기 전에 적는다. 고치기 전의 표는 #633 의 price_levels_1y.md 에 있다]
  · P8 가격대별 순매수: 지금 가격 아래 3% 구간(P8a)과 위 3% 구간(P8b) 각각의 (매수 주도 − 매도 주도) ÷ 합. 그 구간에 거래가 없으면 비운다(전체 칸에서 빼지는 않는다).
    P8 은 빈 칸이 많아(가격이 창의 맨 위·맨 아래에 있으면 한쪽 구간에 거래가 없다), 다른 값처럼 '앞 30일이 다 차야 문턱을 낸다' 고 하면 줄이 거의 빈다 — 처음 돌렸을 때 그랬다(칸의 0 ~ 10%).
    그래서 P8 의 30·70 백분위 문턱은 앞 30일 가운데 값이 있는 칸이 10일치(960칸) 이상이면 낸다(tercile_loose). 그 뒤의 값을 보고 바꾼 것이 아니라 줄이 비어서 바꿨다.
  · P9 이탈 효율: 위 이탈 칸의 매수 주도 금액(이탈이 난 15분) ÷ 그 종목 앞 30일 15분 칸 매수 주도 금액의 중앙값. 작을수록 적은 매수로 벗어난 것이다.
    위 이탈을 P9 의 크기로 셋으로 나눠 적는다 — 경계는 그 창의 위 이탈 전체의 3분위라서 1년 전체의 값이 섞인다(묘사용).
  · 통제에 가격 위치(P4)도 쓴다: P1 낮음·높음, 박스 매집형, 위 이탈, 아래 이탈을 P4 묶음(낮음 / 가운데 / 높음) 안에서 따로 적는다.
  · 뒤 창의 '15분 칸이 5% 넘게 비면 뺀다' 를 거둔다(고문 판정 12/10 ④ B-4 — 정상적인 무거래를 뺀 셈이었다). 이제 뒤 72시간에 체결 파일이 없는 날이 걸친 칸과,
    거래 없는 분이 12시간 넘게 이어진 칸(trend_1y.long_gap_after)만 뺀다.
  · 창 수익의 무리를 나눌 때 뒤 72시간의 거래 여부로 종목을 먼저 거르던 것을 고친다(제3세션 지적). 무리는 판단 시각까지의 값만으로 나누고, 뒤가 온전하지 않은 칸은 그 뒤를 셀 때 뺀다.
  · 지난 체결은 지금 남은 호가가 아니다 — 결과 글 머리에 적는다.
[더함 — 고문 판정 12/10 ⑥ 1(사용자 제안 2026-12-10 '박스 매집형에 금액 크기 조건'). 계산 전에 적는다. 문턱은 여기 적은 것뿐이고 결과를 보고 바꾸지 않는다]
  · P10 박스 안 거래 크기. 대상은 박스 매집형 칸(정의 그대로), 창 3·7·14일.
    재는 값 셋: 창 안 POC ±1% 가격대(다섯 칸)에서 거래된 매수 주도 금액 / 매도 주도 금액 / 합계(원).
    나눔 둘 —
      상대: 그 금액 ÷ 그 종목 앞 30일의 같은 길이 창에서 잰 같은 값의 중앙값 → 1배 미만 / 1 ~ 2배 / 2배 이상
      절대: 박스 매집형 칸들 안에서 원화 금액의 3분의 1씩(하·중·상). 경계값(원)을 표에 적는다.
    그 뒤: 뒤 24·72시간 끝 가격(같은 날 전체 대비), 네 숫자(x = 2·5%), 위 이탈·아래 이탈까지 걸린 시간과 그 뒤.
    칸이 200개보다 적은 줄은 건수만 적는다.
[정함 — 쓰기 세션이 더한 것, 2026-12-10, 계산 전]
  · 사용자 지시 2026-12-10 '평소 거래대금 대비 매수금액' 을 한 가지 더 잰다(P10u): 창 안 POC ±1% 의 매수 주도 금액 ÷ 그 종목 앞 30일의 같은 길이 창 전체 거래대금의 중앙값.
    문턱을 미리 고를 근거가 없어 박스 매집형 칸들 안에서 3분의 1씩으로 나누고 경계값(배)을 적는다.
  · 상대 나눔의 중앙값은 다른 값과 같이 앞 30일(그날 제외)의 15분 칸 값이 다 차야 낸다(trailing_median). 창은 15분마다 한 칸씩 밀리므로 '앞 30일의 같은 길이 창' 은 서로, 그리고 지금 창과 겹친다 —
    창이 길수록 배수가 1 근처로 몰린다.
  · 절대 나눔과 P10u 의 경계는 그 창의 박스 매집형 칸 전체(1년, 모든 종목)의 3분위라 1년의 값이 섞인다(묘사용). 큰 종목은 늘 '상', 작은 종목은 늘 '하' 에 든다.
  · 네 숫자는 ±2% 를 뒤 24시간, ±5% 를 뒤 72시간으로 적는다.
  · 이탈까지 걸린 시간: 박스 매집형 칸 뒤 72시간(288칸) 안에서 처음 나온 이탈 사건(위 이탈·아래 이탈, 정의 그대로)까지의 칸 수. 위가 먼저 / 아래가 먼저 / 72시간 안에 없음의 비율과 걸린 시간의 중앙값을 적는다.
    그 뒤 = 그 이탈 칸의 뒤 24시간 끝 가격 − 이탈 칸 날의 전체 평균. 같은 이탈을 여러 박스 칸이 가리키므로 이탈마다 한 번만 세고, 그 이탈 바로 앞의 박스 매집형 칸(가장 늦은 칸)의 금액 무리에 넣는다.
    이탈이 30건보다 적으면 건수만 적는다.
  훑는 칸: 창 3 × (값 셋 × 나눔 둘 × 3 + P10u 3) × (끝 2 + 절반 2 + 네 숫자 2 + 이탈 5).
사용: price_levels_1y.py feat DATA OUT   종목마다 가격대 값들을 OUT/levels/<종목>.npz 로(3코어로 10분쯤. OUT 에 ticks_min.npz 가 있어야 한다)
      price_levels_1y.py run DATA OUT    → OUT/price_levels_1y.md"""
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from accum_ticks_1y import SPLIT, mi, sample_days  # noqa: E402
from long_window_1y import tercile  # noqa: E402
from trend_1y import BLK, EDGE_DAYS, HORIZONS, Acc, blocks, first_touch, long_gap_after, outcomes, pct  # noqa: E402
from trend_more_1y import Four, cross_groups, trailing_median, vs_base, window_extras  # noqa: E402

LOGW = math.log(1.005)
WINDOWS = (("3일", 288), ("7일", 672), ("14일", 1344))
NEAR_BINS, POC_BINS, VA_SHARE, DAY_CELLS = 6, 2, 0.70, 96
PS = (("P1", "P1 위쪽 비중"), ("P2", "P2 바로 위 비중(지금 ~ +3%)"), ("P2b", "P2b 바로 아래 비중(−3% ~ 지금)"), ("P3", "P3 집중도(POC ±1%)"), ("P4", "P4 POC 대비 위치"),
      ("P6", "P6 체류(지금 가격 ±1% 에 있던 분)"), ("P7", "P7 받아냄(POC ±1% 의 매도 주도 비중)"))
P8 = (("P8a", "P8a 아래 3% 구간의 순매수 비율 [계산 뒤 바꾼 문턱]"), ("P8b", "P8b 위 3% 구간의 순매수 비율 [계산 뒤 바꾼 문턱]"))      # 고문 판정 12/11 ① A: 표에 남긴다
P9_LAB = ("P9 낮음(적은 매수로 벗어남)", "P9 가운데", "P9 높음(많은 매수로 벗어남)")
CTRL = (("P1", 0), ("P1", 2), ("box", 1), ("ub", 1), ("db", 1))
P5_LAB = {1: "P5 POC 가 줄곧 오름", -1: "P5 POC 가 줄곧 내림", 0: "P5 POC 제자리(±0.5% 안)"}
RNG_T = ("덜 흔들림", "가운데", "많이 흔들림")
P10_V = (("b", "매수 주도 금액"), ("s", "매도 주도 금액"), ("t", "합계 금액"))
REL_T = ((0.0, 1.0, "평소의 1배 미만"), (1.0, 2.0, "1 ~ 2배"), (2.0, np.inf, "2배 이상"))
ROW_MIN = 200
G_X = (0.02, 0.05)
EVENTS = ("ub", "db", "ub_box", "ub_other", "ub_p9")


def levels(C, H, L, B, S, valid):
    """분 배열 → 15분 칸 × 가격 칸의 누적합(매수·매도 주도 금액, 분 수). 가격 칸 = floor(ln((고가 + 저가 + 종가) ÷ 3) ÷ ln(1.005))."""
    nb = len(C) // BLK
    N = nb * BLK
    with np.errstate(all="ignore"):
        tp = (np.asarray(H[:N], dtype=float) + np.asarray(L[:N], dtype=float) + np.asarray(C[:N], dtype=float)) / 3.0
        ok = np.asarray(valid[:N], dtype=bool) & np.isfinite(tp) & (tp > 0)
        b = np.where(ok, np.floor(np.log(np.where(ok, tp, 1.0)) / LOGW), 0).astype(np.int64)
    if not ok.any():
        return None
    b0, nbin = int(b[ok].min()), int(b[ok].max() - b[ok].min() + 1)
    flat = (np.arange(N) // BLK)[ok] * nbin + (b[ok] - b0)
    mat = lambda w: np.bincount(flat, weights=w, minlength=nb * nbin).reshape(nb, nbin)
    cum = lambda a: np.concatenate((np.zeros((1, a.shape[1])), np.cumsum(a, axis=0)), axis=0)
    cV = np.concatenate(([0.0], np.cumsum(np.asarray(valid[:N], dtype=float).reshape(nb, BLK).sum(1))))
    return {"nb": nb, "nbin": nbin, "b0": b0, "cB": cum(mat(np.nan_to_num(np.asarray(B[:N], dtype=float))[ok])), "cS": cum(mat(np.nan_to_num(np.asarray(S[:N], dtype=float))[ok])),
            "cM": cum(mat(None)), "cV": cV}


def value_area(tot, poc, T, share=VA_SHARE):
    """줄마다 POC 칸에서 양쪽으로 넓혀 거래대금의 share 를 넘는 칸 범위. → (맨 아래 칸, 맨 위 칸)"""
    rows, nbin = tot.shape
    r = np.arange(rows)
    lo, hi = poc.copy(), poc.copy()
    acc = tot[r, poc].astype(float)
    target = share * T
    active = (T > 0) & (acc < target)
    while active.any():
        ra = np.flatnonzero(active)
        up = np.where(hi[ra] + 1 < nbin, tot[ra, np.minimum(hi[ra] + 1, nbin - 1)], -1.0)
        dn = np.where(lo[ra] - 1 >= 0, tot[ra, np.maximum(lo[ra] - 1, 0)], -1.0)
        none = (up < 0) & (dn < 0)
        go_up = (up >= dn) & ~none
        go_dn = ~go_up & ~none
        hi[ra[go_up]] += 1
        lo[ra[go_dn]] -= 1
        acc[ra] += np.where(go_up, up, np.where(go_dn, dn, 0.0))
        active[ra] = (acc[ra] < target[ra]) & ~none
    return lo, hi


def window_feats(lv, P, n):
    """창 n 칸의 가격대 값들. → dict[이름] = 배열(길이 nb + 1, 칸 q 의 창은 칸 q − n … q − 1). 잴 수 없으면 nan."""
    nb, nbin, b0 = lv["nb"], lv["nbin"], lv["b0"]
    out = {k: np.full(nb + 1, np.nan) for k in ("P1", "P2", "P2b", "P3", "P4", "P6", "P7", "P8a", "P8b", "A10t", "A10s", "WT", "va_hi", "va_lo")}
    out["P5"] = np.full(nb + 1, -9, dtype=np.int8)
    if nb < n:
        return out
    q = np.arange(n, nb + 1)
    rows = len(q)
    r = np.arange(rows)
    HS = (lv["cS"][n:] - lv["cS"][:-n]).astype(np.float32)
    tot = (lv["cB"][n:] - lv["cB"][:-n]).astype(np.float32) + HS
    HM = (lv["cM"][n:] - lv["cM"][:-n]).astype(np.float32)
    T, MT = tot.sum(1, dtype=np.float64), HM.sum(1, dtype=np.float64)
    p = np.asarray(P[q], dtype=float)
    ok = ((lv["cV"][n:] - lv["cV"][:-n]) == n * BLK) & (T > 0) & np.isfinite(p) & (p > 0)
    with np.errstate(all="ignore"):
        bnow = np.clip(np.floor(np.log(np.where(ok, p, 1.0)) / LOGW) - b0, 0, nbin - 1).astype(np.int64)
    z = lambda a: np.concatenate((np.zeros((rows, 1)), np.cumsum(a, axis=1, dtype=np.float64)), axis=1)      # z[:, k] = k 번째 칸 앞까지의 합
    take = lambda c, lo, hi: c[r, np.clip(hi + 1, 0, nbin)] - c[r, np.clip(lo, 0, nbin)]                     # 칸 lo … hi 의 합
    ct, cs, cm = z(tot), z(HS), z(HM)
    poc = tot.argmax(1)
    with np.errstate(all="ignore"):
        near = take(ct, poc - POC_BINS, poc + POC_BINS)
        f = {"P1": take(ct, bnow + 1, np.full(rows, nbin - 1)) / T, "P2": take(ct, bnow + 1, bnow + NEAR_BINS) / T, "P2b": take(ct, bnow - NEAR_BINS, bnow - 1) / T,
             "P3": near / T, "P4": p / np.exp((poc + b0 + 0.5) * LOGW) - 1, "P6": take(cm, bnow - POC_BINS, bnow + POC_BINS) / MT,
             "P7": take(cs, poc - POC_BINS, poc + POC_BINS) / near}
        below, above = take(ct, bnow - NEAR_BINS, bnow - 1), take(ct, bnow + 1, bnow + NEAR_BINS)
        f["P8a"] = np.where(below > 0, (below - 2 * take(cs, bnow - NEAR_BINS, bnow - 1)) / below, np.nan)     # (매수 − 매도) ÷ 합 = (합 − 2 × 매도) ÷ 합
        f["P8b"] = np.where(above > 0, (above - 2 * take(cs, bnow + 1, bnow + NEAR_BINS)) / above, np.nan)
        f["A10t"], f["A10s"], f["WT"] = near, take(cs, poc - POC_BINS, poc + POC_BINS), T                       # POC ±1% 의 합계·매도 주도 금액(원), 창 전체 거래대금
    for k, v in f.items():
        out[k][n:] = np.where(ok, v, np.nan)
    del ct, cs, cm, HS, HM
    lo, hi = value_area(tot, poc, T)
    out["va_hi"][n:] = np.where(ok, np.exp((hi + b0 + 1) * LOGW), np.nan)
    out["va_lo"][n:] = np.where(ok, np.exp((lo + b0) * LOGW), np.nan)
    del tot
    m = n // 3
    cT = lambda i: lv["cB"][i] + lv["cS"][i]
    pk = []
    for k in range(3):                                                             # 0 = 앞, 1 = 가운데, 2 = 뒤
        e = q - (2 - k) * m
        seg = cT(e) - cT(e - m)
        pk.append(np.where(seg.sum(1) > 0, seg.argmax(1), -10 ** 6))
        del seg
    a, b, c = pk
    have = (a > -10 ** 6) & (b > -10 ** 6) & (c > -10 ** 6) & ok
    spread = np.maximum(np.maximum(a, b), c) - np.minimum(np.minimum(a, b), c)
    cat = np.where(spread <= 1, 0, np.where((a < b) & (b < c), 1, np.where((a > b) & (b > c), -1, 2)))
    out["P5"][n:] = np.where(have, cat, -9).astype(np.int8)
    return out


def breakouts(P, va_hi, va_lo, back=DAY_CELLS):
    """직전 칸의 범위와 견줘: (위에 있음, 아래에 있음, 위 이탈, 아래 이탈). 이탈 = 그 칸이 밖이고 앞 back 칸에 같은 쪽으로 밖인 칸이 없었던 것."""
    n = len(P)
    ph, pl = np.concatenate(([np.nan], va_hi[:-1])), np.concatenate(([np.nan], va_lo[:-1]))
    with np.errstate(invalid="ignore"):
        above, below = np.isfinite(ph) & (P > ph), np.isfinite(pl) & (P < pl)
    def first(x):
        c = np.concatenate(([0], np.cumsum(x)))
        j = np.arange(n)
        return x & ((c[j] - c[np.maximum(j - back, 0)]) == 0)
    return above, below, first(above), first(below)


def ev_vs_base(acc, base, h="24시간", split_day=None, which=None, min_events=30):
    """드문 사건의 끝 가격 차이: 날마다 (사건의 평균 − 같은 날 전체의 평균)을 사건 수로 무게를 두어 평균하고, 달력 7일씩 묶어 1.96 × 표준오차를 낸다."""
    rows = [(d, x[1], x[0] / x[1] - base.day[h][d][0] / base.day[h][d][1]) for d, x in acc.day[h].items() if x[1] >= 1 and d in base.day[h] and base.day[h][d][1] >= 4]
    if which == 0:
        rows = [r for r in rows if r[0] < split_day - EDGE_DAYS]
    elif which == 1:
        rows = [r for r in rows if r[0] >= split_day]
    n = sum(r[1] for r in rows)
    if n < min_events:
        return "-"
    mean = sum(r[1] * r[2] for r in rows) / n
    g = {}
    for d, w, y in rows:
        g[d // 7] = g.get(d // 7, 0.0) + w * (y - mean)
    G = len(g)
    if G < 5:
        return pct(mean)
    return "%s ± %.2f" % (pct(mean), 100 * 1.96 * math.sqrt(G / (G - 1.0) * sum(v * v for v in g.values())) / n)


def tercile_loose(x, min_points=960, days=30, per_day=96):
    """값 x 를 그 종목 직전 days 일(그날 제외) 값의 30·70 백분위로 나눈 0·1·2 와 쓸 수 있는 칸. 앞 구간에 값이 min_points 개 이상이면 문턱을 낸다(빈 칸이 많은 값에 쓴다)."""
    n = len(x)
    lo, hi = np.full(n, np.nan), np.full(n, np.nan)
    for d in range(1, (n + per_day - 1) // per_day):
        seg = x[max(0, d - days) * per_day:d * per_day]
        seg = seg[np.isfinite(seg)]
        if len(seg) >= min_points:
            a, b = np.percentile(seg, [30, 70])
            lo[d * per_day:(d + 1) * per_day], hi[d * per_day:(d + 1) * per_day] = a, b
    ok = np.isfinite(x) & np.isfinite(lo) & np.isfinite(hi)
    with np.errstate(invalid="ignore"):
        t = np.where(x <= lo, 0, np.where(x >= hi, 2, 1))
    return np.where(ok, t, -1), ok


def next_event(ev, none=10 ** 9):
    """칸 q 마다 q 보다 뒤(q 제외)에서 처음 ev 가 참인 칸. 없으면 none."""
    n = len(ev)
    idx = np.where(ev, np.arange(n), none)
    nxt = np.minimum.accumulate(idx[::-1])[::-1]
    return np.concatenate((nxt[1:], [none]))


def first_breakout(cells, ub, db, horizon):
    """박스 칸들(cells) 마다 뒤 horizon 칸 안의 첫 이탈. → (걸린 칸 수, 쪽 +1 위 / −1 아래 / 0 없음, 이탈 칸)"""
    nu, nd = next_event(ub)[cells], next_event(db)[cells]
    e = np.minimum(nu, nd)
    dt = e - cells
    side = np.where(dt > horizon, 0, np.where(nu < nd, 1, -1))
    return dt, side, e


def assign_events(e, side):
    """같은 이탈을 여러 박스 칸이 가리키면 가장 늦은 박스 칸 하나에만 준다. → (이탈 칸, 그 박스 칸의 번호(cells 안), 쪽)"""
    last = {}
    for i, (ee, sd) in enumerate(zip(e.tolist(), side.tolist())):
        if sd != 0:
            last[ee] = (i, sd)
    ev = np.array(sorted(last), dtype=np.int64)
    return ev, np.array([last[x][0] for x in ev.tolist()], dtype=np.int64), np.array([last[x][1] for x in ev.tolist()], dtype=np.int64)


def _feat_job(job):
    name, C, H, L, B, S, valid, P, path = job
    lv = levels(C, H, L, B, S, valid)
    if lv is None:
        return name, False
    out = {}
    for wn, n in WINDOWS:
        fw = window_feats(lv, P, n)
        ab, be, ub, db = breakouts(P, fw["va_hi"], fw["va_lo"])
        for k in ("P1", "P2", "P2b", "P3", "P4", "P6", "P7", "P8a", "P8b"):
            out["%s_%d" % (k, n)] = fw[k].astype(np.float32)
        for k in ("A10t", "A10s", "WT"):
            out["%s_%d" % (k, n)] = fw[k]
        out["P5_%d" % n] = fw["P5"]
        out["in_%d" % n], out["ub_%d" % n], out["db_%d" % n] = np.isfinite(fw["va_hi"]) & ~ab & ~be, ub, db
    np.savez_compressed(path, **out)
    return name, True


def step_feat(DATA, OUT):
    from multiprocessing import Pool
    z, u = np.load(OUT / "ticks_min.npz"), np.load(DATA / "grid_up.npz")
    coins, d0 = [str(c) for c in z["coins"]], int(z["day0"])
    BUY, SELL, HAVE = z["buy"], z["sell"], z["have"]
    ucoins, T0 = [str(c) for c in u["coins"]], int(u["t0"])
    UC, UH, UL = u["C"], u["H"], u["L"]                                             # npz 는 꺼낼 때마다 통째로 읽으므로 한 번만 꺼낸다
    off = d0 * 1440 - T0
    nmin = min(BUY.shape[1], UC.shape[1] - off)
    nb = nmin // BLK
    (OUT / "levels").mkdir(exist_ok=True)

    def jobs():
        for k, m in enumerate(coins):
            ku = ucoins.index(m)
            C = np.asarray(UC[ku, off:off + nmin], dtype=float)
            P = np.concatenate(([np.nan], C[:nb * BLK].reshape(nb, BLK)[:, -1]))
            yield (m, C, UH[ku, off:off + nmin], UL[ku, off:off + nmin], BUY[k, :nmin], SELL[k, :nmin], np.repeat(HAVE[k], 1440)[:nmin], P, str(OUT / "levels" / (m + ".npz")))
    with Pool(3) as pool:
        for i, (name, ok) in enumerate(pool.imap(_feat_job, jobs())):
            if i % 20 == 0:
                print("  %d / %d %s %s" % (i, len(coins), name, "" if ok else "(자료 없음)"), flush=True)


def won(v):
    """원 → 읽기 쉬운 금액."""
    if not np.isfinite(v):
        return "-"
    return "%s억 원" % format(round(v / 1e8, 1), ",") if v >= 1e8 else "%s만 원" % format(int(round(v / 1e4)), ",")


def p10_tables(w, rows, cuts, base, split_day):
    """P10(박스 안 거래 크기) 두 표: 그 뒤와 이탈."""
    def lab(row):
        x_, how, j = row
        if x_ == "box":
            return "박스 매집형 전체"
        if x_ == "u":
            c_ = cuts["u"]
            return "매수 주도 ÷ 평소 창 거래대금 — " + ("하(≤ %.3f배)" % c_[0], "중", "상(≥ %.3f배)" % c_[1])[j]
        nm = dict(P10_V)[x_]
        if how == "rel":
            return "%s ÷ 평소 — %s" % (nm, REL_T[j][2])
        c_ = cuts[x_]
        return "%s — %s" % (nm, ("하(≤ %s)" % won(c_[0]), "중", "상(≥ %s)" % won(c_[1]))[j])
    md = ["#### 박스 안 거래 크기 (P10, 고문 판정 12/10 ⑥ 1) — 창 %s" % w, "",
          "박스 매집형 칸의 POC ±1%% 가격대에서 거래된 금액. '÷ 평소' = 그 종목 앞 30일의 같은 길이 창에서 잰 같은 값의 중앙값과의 배수. 하·중·상 = 박스 매집형 칸 전체(1년) 안의 3분의 1씩. 칸이 %d개보다 적은 줄은 건수만 적었다." % ROW_MIN, "",
          "| 줄 | 칸 | 종목·날 | 뒤 24시간 | 24시간: 앞 절반 | 24시간: 뒤 절반 | 뒤 72시간 | 네 숫자 ±2%: 뒤 24시간 | 네 숫자 ±5%: 뒤 72시간 |", "|---|---|---|---|---|---|---|---|---|"]
    for row, acc, f24, f72, _s, _d, _eu, _ed in rows:
        if acc.n < ROW_MIN:
            md.append("| %s | %s | - | - | - | - | - | - | - |" % (lab(row), format(acc.n, ",")))
            continue
        md.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            lab(row), format(acc.n, ","), format(len(acc.cd), ","), vs_base(acc, base, "24시간"), vs_base(acc, base, "24시간", split_day, 0), vs_base(acc, base, "24시간", split_day, 1),
            vs_base(acc, base, "72시간"), f24.text(0.02), f72.text(0.05)))
    md += ["", "| 줄 | 뒤 72시간 안의 첫 이탈: 위 / 아래 / 없음 | 걸린 시간(중앙): 위 / 아래 | 위 이탈(박스마다 한 번) 건수 · 그 뒤 24시간 | 아래 이탈 건수 · 그 뒤 24시간 |", "|---|---|---|---|---|"]
    hrs = lambda v: "%.1f시간" % (float(np.median(v)) * BLK / 60.0) if len(v) >= 30 else "-"
    for row, acc, _f24, _f72, sides, dts, eu, ed in rows:
        tot = sum(sides)
        if tot < ROW_MIN:
            md.append("| %s | - | - | %s | %s |" % (lab(row), format(eu.n, ","), format(ed.n, ",")))
            continue
        md.append("| %s | %.0f%% / %.0f%% / %.0f%% | %s / %s | %s · %s | %s · %s |" % (
            lab(row), 100.0 * sides[0] / tot, 100.0 * sides[1] / tot, 100.0 * sides[2] / tot, hrs(dts[1]), hrs(dts[-1]),
            format(eu.n, ","), ev_vs_base(eu, base, "24시간"), format(ed.n, ","), ev_vs_base(ed, base, "24시간")))
    md.append("")
    return md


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
        return ku, bk, np.isin(qday, np.fromiter(samp.get(coins[k], ()), dtype=np.int64))

    RET = {w: np.full((len(coins), nb + 1), np.nan, dtype=np.float32) for w in W}
    KEEP, NOW = np.zeros((len(coins), nb + 1), dtype=bool), np.zeros((len(coins), nb + 1), dtype=bool)
    P9V = {w: [] for w in W}
    h72 = HORIZONS[-1][1]
    qq = np.arange(nb + 1)
    n_sample = n_nofile = n_gap = 0

    def p9_of(bk):
        b15 = np.concatenate(([np.nan], np.diff(bk["cB"])))                            # 판단 시각 직전 15분의 매수 주도 금액
        with np.errstate(all="ignore"):
            return b15 / trailing_median(b15)
    for k in range(len(coins)):
        ku, bk, in_s = frame(k)
        has_after = np.zeros(nb + 1, dtype=bool)
        last = nb - h72 + 1
        has_after[:last] = np.isfinite(bk["P"][:last])
        files_after = (qq + h72 <= nb) & ((bk["cV"][np.minimum(qq + h72, nb)] - bk["cV"][qq]) == h72 * BLK)      # 뒤 72시간의 모든 분에 체결 파일이 있다
        gap = long_gap_after(UTR[ku, off:off + nmin], nb)
        cand = in_s & has_after
        n_sample += int(cand.sum()); n_nofile += int((cand & ~files_after).sum()); n_gap += int((cand & files_after & gap).sum())
        NOW[k], KEEP[k] = in_s, cand & files_after & ~gap
        for w, n in W.items():
            RET[w][k] = window_extras(bk, n)["ret"]
        f = OUT / "levels" / (coins[k] + ".npz")
        if f.exists():
            lv, p9 = np.load(f), p9_of(bk)
            for w, n in W.items():
                v = p9[KEEP[k] & lv["ub_%d" % n]]
                P9V[w].append(v[np.isfinite(v)])
    G3 = {w: cross_groups(RET[w], NOW & np.isfinite(RET[w]), 3) for w in W}             # 무리는 판단 시각까지의 값만으로
    P9CUT = {w: np.percentile(np.concatenate(P9V[w]), [100.0 / 3, 200.0 / 3]) if sum(len(v) for v in P9V[w]) >= 30 else np.array([np.nan, np.nan]) for w in W}
    del RET
    print("  무리 나눔 끝", flush=True)
    A = {w: {} for w in W}
    F4 = {w: {} for w in W}
    C4 = {w: {} for w in W}                                                             # P4 묶음 안에서
    REC = {w: [] for w in W}                                                            # 박스 매집형 칸의 금액·그 뒤(P10)
    ALL = {w: Acc() for w in W}
    for k in range(len(coins)):
        f = OUT / "levels" / (coins[k] + ".npz")
        if not f.exists():
            continue
        lv = np.load(f)
        ku, bk, in_s = frame(k)
        oc = outcomes(bk)
        f2 = {h: first_touch(bk, 0.02, nh) for h, nh in HORIZONS}
        p9 = p9_of(bk)
        for w, n in W.items():
            vt, vok = tercile(window_extras(bk, n)["rng"])
            T, base = {}, KEEP[k] & vok & (G3[w][k] >= 0)
            for key, _l in PS:
                T[key], okk = tercile(lv["%s_%d" % (key, n)].astype(float))
                base &= okk
            p5 = lv["P5_%d" % n]
            base &= p5 != -9
            ALL[w].add(oc, base, k, qday)
            box = base & (T["P3"] == 2) & (T["P6"] == 2) & (T["P7"] == 2) & (G3[w][k] == 1)
            box_prev = np.concatenate(([False], box[:-1]))
            cells = np.flatnonzero(box)
            if len(cells):                                                             # P10 — 박스 안 거래 크기
                a_t, a_s, wt = (lv["%s_%d" % (x_, n)].astype(float) for x_ in ("A10t", "A10s", "WT"))
                amt = {"b": a_t - a_s, "s": a_s, "t": a_t}
                rel = {}
                with np.errstate(all="ignore"):
                    for x_, v_ in amt.items():
                        md_ = trailing_median(v_)
                        rel[x_] = np.where(md_ > 0, v_ / md_, np.nan)[cells]
                    mw = trailing_median(wt)
                    u10 = np.where(mw > 0, amt["b"] / mw, np.nan)[cells]
                dt, side, e1 = first_breakout(cells, lv["ub_%d" % n], lv["db_%d" % n], h72)
                ev, ev_from, ev_side = assign_events(e1, side)
                REC[w].append({"k": k, "amt": {x_: v_[cells] for x_, v_ in amt.items()}, "rel": rel, "u": u10, "qday": qday[cells],
                               "oc": {key: v_[cells] for key, v_ in oc.items()}, "f2": f2["24시간"][cells], "dt": dt, "side": side,
                               "ev_from": ev_from, "ev_side": ev_side, "ev_ok": base[ev] if len(ev) else np.zeros(0, dtype=bool),
                               "ev_oc": {key: v_[ev] for key, v_ in oc.items()}, "ev_qday": qday[ev]})
            ub, db, inside = lv["ub_%d" % n], lv["db_%d" % n], lv["in_%d" % n]
            sig = {}
            for key, _l in PS:
                sig[(key, 0)], sig[(key, 2)] = base & (T[key] == 0), base & (T[key] == 2)
            for c in (1, -1, 0):
                sig[("P5", c)] = base & (p5 == c)
            for key, _l in P8:                                                         # 그 구간에 거래가 없으면 비어 있다 — 전체 칸에서 빼지 않고 이 줄에서만 뺀다
                t8, ok8 = tercile_loose(lv["%s_%d" % (key, n)].astype(float))
                sig[(key, 0)], sig[(key, 2)] = base & ok8 & (t8 == 0), base & ok8 & (t8 == 2)
            sig[("box", 1)] = box
            sig[("ub", 1)], sig[("db", 1)] = base & ub, base & db
            sig[("ub_box", 1)], sig[("ub_other", 1)], sig[("box_in", 1)] = base & ub & box_prev, base & ub & ~box_prev, box & inside
            with np.errstate(invalid="ignore"):
                p9t = np.where(~np.isfinite(p9), -1, np.where(p9 <= P9CUT[w][0], 0, np.where(p9 >= P9CUT[w][1], 2, 1)))
            for j in range(3):
                sig[("ub_p9", j)] = base & ub & (p9t == j)
            for key in CTRL:
                for j in range(3):
                    C4[w].setdefault((key, j), Acc()).add(oc, sig[key] & (T["P4"] == j), k, qday)
            for j in range(3):
                for key in ("ub_box", "ub_other", "box_in"):
                    sig[(key, "r%d" % j)] = sig[(key, 1)] & (vt == j)
            for s, m_ in sig.items():
                A[w].setdefault(s, Acc()).add(oc, m_, k, qday)
                if s[0] in ("box", "ub", "db", "ub_box", "ub_other", "box_in") or s == ("all", 1):
                    for x in G_X:
                        for h, _nh in HORIZONS:
                            first = f2[h] if x == 0.02 else oc[("f5", h)]
                            F4[w].setdefault((s, x, h), Four()).add(first, oc[("end", h)], m_)
            for x in G_X:
                for h, _nh in HORIZONS:
                    first = f2[h] if x == 0.02 else oc[("f5", h)]
                    F4[w].setdefault((("all", 1), x, h), Four()).add(first, oc[("end", h)], base)
        if k % 25 == 0:
            print("  종목 %d / %d" % (k + 1, len(coins)), flush=True)
    P10R, P10C = {w: [] for w in W}, {}
    for w in W:                                                                         # P10: 절대 금액의 경계는 박스 매집형 칸 전체(1년)의 3분위
        recs = REC[w]
        if not recs:
            continue
        cuts = {x_: np.percentile(np.concatenate([r["amt"][x_] for r in recs]), [100.0 / 3, 200.0 / 3]) for x_, _l in P10_V}
        uu = np.concatenate([r["u"] for r in recs])
        uu = uu[np.isfinite(uu)]
        cuts["u"] = np.percentile(uu, [100.0 / 3, 200.0 / 3]) if len(uu) >= 30 else np.array([np.nan, np.nan])
        P10C[w] = cuts

        def tier(r, x_, how):
            v_ = r["u"] if x_ == "u" else (r["rel"][x_] if how == "rel" else r["amt"][x_])
            if how == "rel":
                lo_hi = [(a_, b_) for a_, b_, _l in REL_T]
                return np.select([np.isfinite(v_) & (v_ >= a_) & (v_ < b_) for a_, b_ in lo_hi], [0, 1, 2], -1)
            c_ = cuts[x_]
            with np.errstate(invalid="ignore"):
                return np.where(~np.isfinite(v_), -1, np.where(v_ <= c_[0], 0, np.where(v_ >= c_[1], 2, 1)))
        rows = [("box", None, None)] + [(x_, how, j) for x_, _l in P10_V for how in ("rel", "abs") for j in range(3)] + [("u", "abs", j) for j in range(3)]
        for row in rows:
            acc, f24, f72, eu, ed = Acc(), Four(), Four(), Acc(), Acc()
            sides, dts = [0, 0, 0], {1: [], -1: []}
            for r in recs:
                m_ = np.ones(len(r["qday"]), dtype=bool) if row[0] == "box" else tier(r, row[0], row[1]) == row[2]
                acc.add(r["oc"], m_, r["k"], r["qday"])
                f24.add(r["f2"], r["oc"][("end", "24시간")], m_)
                f72.add(r["oc"][("f5", "72시간")], r["oc"][("end", "72시간")], m_)
                for sd, slot in ((1, 0), (-1, 1), (0, 2)):
                    hit = m_ & (r["side"] == sd)
                    sides[slot] += int(hit.sum())
                    if sd:
                        dts[sd].append(r["dt"][hit])
                if len(r["ev_from"]):
                    em = r["ev_ok"] & m_[r["ev_from"]]
                    eu.add(r["ev_oc"], em & (r["ev_side"] == 1), r["k"], r["ev_qday"])
                    ed.add(r["ev_oc"], em & (r["ev_side"] == -1), r["k"], r["ev_qday"])
            P10R[w].append((row, acc, f24, f72, sides, {sd: np.concatenate(v_) if v_ else np.zeros(0) for sd, v_ in dts.items()}, eu, ed))
    print("  P10 끝", flush=True)
    plab = dict(PS + P8)

    def name(s):
        key, v = s
        tail = "" if not isinstance(v, str) else " · " + RNG_T[int(v[1])]
        if key in plab:
            return "%s — %s" % (plab[key], "낮음" if v == 0 else "높음")
        if key == "P5":
            return P5_LAB[v]
        if key == "ub_p9":
            return "위 이탈 · " + P9_LAB[v]
        return {"box": "박스 매집형 (P3 · P6 · P7 높음, 창 수익 가운데 무리)", "ub": "위 이탈 (전체)", "db": "아래 이탈 (전체)", "ub_box": "박스 매집형에서의 위 이탈", "ub_other": "그 밖의 위 이탈",
                "box_in": "이탈하지 않은 박스 매집형"}[key] + tail

    n_of = lambda a: format(a.n, ",")
    md = ["## 가격대별 누적 거래 — 업비트 체결 1년치 (고문 판정 12/10 ③ E 순서 사 + ④ C-3 보강 + ⑥ 1 박스 안 거래 크기, 2026-12-10) [탐색]", "",
          "분마다의 매수·매도 주도 금액을 그 분의 (고가 + 저가 + 종가) ÷ 3 가격의 0.5% 칸에 놓고, 창 3·7·14일 동안 어느 가격에서 얼마나 거래됐는지를 본다. 정의는 고문 판정의 것이고 계산 전에 `price_levels_1y.py` 머리에 적었다.",
          "낮음·높음은 그 종목 직전 30일 값의 30·70번째 백분위로 나눈 것이다(P8 은 앞 30일에 값이 10일치 이상 있으면 문턱을 낸다). 값은 끝 가격의 같은 날 전체와의 차이, ± 는 달력 7일씩 묶어 낸 1.96 × 표준오차(%p)다.",
          "네 숫자 = +x 먼저 / −x 먼저 / 둘 다 안 닿음 / 안 닿은 것의 끝 → 맞대칭 청산 어림(비용 전).",
          "**지난 체결은 지금 남은 호가가 아니다.** 여기의 '위쪽 비중' 은 그 가격에서 손바뀜이 있었다는 것뿐이고, 실제 매도 저항(호가 잔량)은 고문이 녹화 자료로 본다.",
          "뒤 72시간에 체결 파일이 없는 날이 걸친 칸 %s개와 거래가 12시간 넘게 끊긴 칸 %s개를 뺐다(표본 칸 %s개 가운데). 창 수익의 무리는 판단 시각까지의 값만으로 나눴다." % (
              format(n_nofile, ","), format(n_gap, ","), format(n_sample, ",")), ""]
    for w, n in W.items():
        base = ALL[w]
        order = [(k_, t_) for k_, _l in PS + P8 for t_ in (0, 2)] + [("P5", 1), ("P5", -1), ("P5", 0), ("box", 1), ("box_in", 1), ("ub", 1), ("ub_box", 1), ("ub_other", 1),
                                                                     ("ub_p9", 0), ("ub_p9", 1), ("ub_p9", 2), ("db", 1)]
        md += ["### 창 %s" % w, "", "쓸 수 있는 칸 %s개, 종목·날 %s." % (n_of(base), format(len(base.cd), ",")), "",
               "| 모습 | 켜진 비율 | 칸 | 종목·날 | 뒤 6시간 | 뒤 24시간 | 24시간: 앞 절반 | 24시간: 뒤 절반 | 뒤 72시간 |", "|---|---|---|---|---|---|---|---|---|"]
        for s in order:
            a = A[w].get(s)
            if a is None or not a.n:
                md.append("| %s | 0%% | 0 | - | - | - | - | - | - |" % name(s))
                continue
            vb = ev_vs_base if s[0] in EVENTS else vs_base
            md.append("| %s | %.2f%% | %s | %s | %s | %s | %s | %s | %s |" % (
                name(s), 100.0 * a.n / max(1, base.n), n_of(a), format(len(a.cd), ","), vb(a, base, "6시간"), vb(a, base, "24시간"),
                vb(a, base, "24시간", split_day, 0), vb(a, base, "24시간", split_day, 1), vb(a, base, "72시간")))
        md += ["", "| 견줄 것 | 네 숫자 ±2%: 뒤 6시간 | ±2%: 뒤 24시간 | ±5%: 뒤 24시간 | ±5%: 뒤 72시간 |", "|---|---|---|---|---|"]
        for s in [("all", 1), ("box", 1), ("box_in", 1), ("ub", 1), ("ub_box", 1), ("ub_other", 1), ("db", 1)]:
            g = lambda x, h: F4[w][(s, x, h)].text(x) if (s, x, h) in F4[w] else "-"
            md.append("| %s | %s | %s | %s | %s |" % ("전체" if s[0] == "all" else name(s), g(0.02, "6시간"), g(0.02, "24시간"), g(0.05, "24시간"), g(0.05, "72시간")))
        md += ["", "| 변동폭 묶음 안에서 (뒤 24시간, 칸 수) | %s |" % " | ".join(RNG_T), "|---|---|---|---|"]
        for key in ("ub_box", "ub_other", "box_in"):
            cells = []
            for j in range(3):
                a = A[w].get((key, "r%d" % j))
                cells.append("-" if a is None or not a.n else "%s (%s)" % ((ev_vs_base if key in EVENTS else vs_base)(a, base, "24시간"), n_of(a)))
            md.append("| %s | %s |" % (name((key, 1)), " | ".join(cells)))
        md += ["", "P9 의 3분위 경계: %.1f배 / %.1f배(위 이탈 칸의 매수 주도 금액 ÷ 평소 15분의 중앙값)." % (P9CUT[w][0], P9CUT[w][1]), "",
               "| 가격 위치(P4) 묶음 안에서 (뒤 24시간, 칸 수) | P4 낮음(POC 보다 아래) | 가운데 | P4 높음(POC 보다 위) |", "|---|---|---|---|"]
        for key in CTRL:
            cells = []
            for j in range(3):
                a = C4[w].get((key, j))
                cells.append("-" if a is None or not a.n else "%s (%s)" % ((ev_vs_base if key[0] in EVENTS else vs_base)(a, base, "24시간"), n_of(a)))
            md.append("| %s | %s |" % (name(key), " | ".join(cells)))
        md.append("")
        if w in P10C:
            md += p10_tables(w, P10R[w], P10C[w], ALL[w], split_day)
    md = [x.replace("%%", "%") for x in md]
    (OUT / "price_levels_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    step, DATA, OUT = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    if step == "feat":
        step_feat(DATA, OUT)
    else:
        main(DATA, OUT)
