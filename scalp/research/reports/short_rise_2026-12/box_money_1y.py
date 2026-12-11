# -*- coding: utf-8 -*-
"""박스 + 평소 거래대금 대비 매수금액 — 덜 흔들린 때와 박스 매집형에서, 창 안의 매수 주도 금액이 평소 거래대금의 몇 배였나에 따라 그 뒤가 다른가.
업비트 체결 1년치, 고문 판정 2026-12-11 ① C 가. [탐색]

사용자 제안(2026-12-10 '평소 거래대금 대비 매수금액')에서 나왔다. 체결 금액은 누가 얼마를 가졌는지가 아니다. 지정가로 받아 모으는 매수는 '매도 주도' 로 찍힌다 —
그래서 매수 주도·매도 주도·합계를 같이 본다. 여기서 나온 것을 돈에 바로 쓰지 않는다. 1년(2025-11-21 ~ 2026-11-20)의 가격은 이미 여러 번 본 구간이다.

[정함 — 고문 판정 12/11 ① C 가 가 정한 것. 계산 전에 적는다]
  체결 1년치, 상위 30 바스켓, 15분 칸. 창 3·7·14일.
  대상 둘: ① 덜 흔들림 칸(창 변동폭 ≤ 그 종목 앞 30일 같은 길이 창의 30번째 백분위) ② 박스 매집형(정의 그대로).
  평소 = 그 종목 앞 30일의 같은 길이 창 거래대금(매수 + 매도)의 중앙값. 판단 시각까지의 자료만.
  재는 값:
    Q1 창 매수 주도 금액 ÷ 평소 (주로 본다) → 0.5 미만 / 0.5 ~ 1 / 1 ~ 2 / 2 이상
    Q2 창 매도 주도 금액 ÷ 평소 → 같은 문턱
    Q3 창 거래대금 ÷ 평소 → 1 미만 / 1 ~ 2 / 2 ~ 4 / 4 이상
    Q4 Q3 ≥ 2 안에서 창 순매수 비율 낮음 / 높음(그 종목 앞 30일의 30·70번째 백분위) — 매수 쪽만의 몫을 가른다
    Q5 ① 의 Q1 ≥ 1 안에서 M4 낮음 / 높음
  원화 금액(참고): Q1 을 억 원으로 1·5·10·30·50·100·300 에서 끊은 칸 수. 칸 200개 이상·종목·날 30개 이상인 줄만 그 뒤를 적는다.
  그 뒤: 뒤 24·72시간 끝(같은 날 전체 대비, 7일 묶음 ±), 뒤 72시간에 +3·+5·+10·+15%·−5·−10% 닿음, 네 숫자(x = 5%, 72시간), 가장 많이 오른·내린 폭,
    위 이탈·아래 이탈 가운데 먼저 온 쪽과 걸린 시간(중앙).
  견줄 것: 같은 대상의 가장 낮은 Q 칸, 대상 전체, 바스켓 전체.
  문턱은 위의 것뿐이고 결과를 보고 바꾸지 않는다. 칸이 200개보다 적은 줄은 건수만. 앞 / 뒤 절반, 훑은 칸 수.
  뒤 자료 규칙: 체결 파일 없는 날이 뒤 창에 걸친 칸과 12시간 연속 무거래만 뺀다. 무리 나눔은 판단 시각까지의 값만.
[정함 — 쓰기 세션이 더한 것, 2026-12-11, 계산 전]
  · 창 W 칸의 매수 주도·매도 주도 금액 = 판단 칸 q 앞 W 칸(q − W … q − 1)의 합. 창의 모든 분에 체결 파일이 있어야 한다.
  · '앞 30일의 같은 길이 창' 은 지금 창과 겹치지 않는 창만 쓴다: 날 d 의 칸이면, 끝이 날 d − (창의 날 수) − 30 … d − (창의 날 수) − 1 에 드는 창(15분마다 하나)들의
    거래대금 중앙값이다. 그 30일치(2,880개)가 다 있어야 평소를 낸다. (#638 의 P10 은 지금 창과 겹치는 창으로 평소를 재서 배수가 1 근처로 몰렸다. 제3세션도 겹치지 않게 재자고 했다.)
  · 덜 흔들림 = 창 변동폭((최고 − 최저) ÷ 평균 종가)이 long_window_1y.tercile 의 아래 무리 — 지금까지의 '덜 흔들림' 과 같은 것이다(그 문턱은 앞 30일의 겹치는 창으로 잰다).
  · 박스 매집형 = P3·P6·P7 높음 · 창 수익 가운데 무리. price_levels_1y.py 의 것 그대로이고(그 파일의 feat 단계가 만든 종목별 가격대 값을 읽는다), 쓸 수 있는 칸의 조건도 그 파일과 같게
    P1 ~ P7 의 묶음이 모두 있고 P5 가 있는 칸만 든다.
  · 바스켓 전체(기준) = 그날 표본 종목의 칸 가운데 뒤 자료 규칙을 지나고, 창이 온전하고, 평소와 변동폭 문턱이 있고, 창 수익 무리가 있는 칸. 끝 가격의 차이는 이 기준의 같은 날 평균과 견준다.
  · 창 수익 무리(박스 매집형에 쓴다)는 그 시각 표본 종목들 사이의 3분의 1씩이다(판단 시각까지의 값만, price_levels_1y 와 같다).
  · Q4 의 순매수 비율 = (매수 주도 − 매도 주도) ÷ 합, 그 창. 문턱은 long_window_1y.tercile(앞 30일).
  · Q5 의 M4 = 그 창의 큰 주문 순매수 비율(trend_more_1y 의 g 와 같은 것). 큰 주문의 문턱이 없는 날이 걸친 칸은 Q5 줄에서만 빠진다.
  · 닿음은 뒤 72시간(15분 칸 288개)의 가장 높은 고가·가장 낮은 저가로 본다. 가장 많이 오른·내린 폭은 그 평균과 중앙값.
    네 숫자 = +5% 먼저 / −5% 먼저(같은 분에 둘 다 찍고 못 가른 것 포함) / 둘 다 안 닿음 / 안 닿은 것의 끝 평균 → 맞대칭 청산 어림(비용 전).
  · 이탈은 price_levels_1y 의 위 이탈·아래 이탈(그 창의 70% 가격 범위를 15분 종가가 처음 벗어난 칸)이다. 판단 칸 뒤 72시간 안의 첫 이탈의 쪽과 걸린 시간.
  · 원화 금액 칸: 1억 미만 / 1 ~ 5 / 5 ~ 10 / 10 ~ 30 / 30 ~ 50 / 50 ~ 100 / 100 ~ 300 / 300억 원 이상(창 매수 주도 금액).
  · '가장 낮은 Q 칸과의 차이' 는 뒤 24시간 끝의 날마다 평균 차이(두 쪽 모두 칸 4개 이상인 날)다. Q4·Q5 는 낮음과 견준다.
  · 앞 / 뒤 절반은 뒤 24시간 끝으로 적는다(절반 경계 앞 사흘 제외).
  훑는 칸: 대상 2 × 창 3 × (Q 줄 14 + Q5 2 + 대상 전체 1 + 원화 8) × (끝 5 + 닿음 6 + 폭 2 + 네 숫자 1 + 이탈 2) ≈ 2,900. 표만 남긴다(체결 원자료·가공자료는 올리지 않는다).
[고침·더함 — 고문 판정 12/11 ② C-1·C-2, 2026-12-11. 다시 돌리기 전에 적는다. 고치기 전(#639)의 표는 그 PR 의 box_money_1y.md 에 있다]
  · C-1 평소: 창이 시작되기 전 30일 안에 다 드는 같은 길이 창들의 거래대금 중앙값(7일 창이면 판단 시각 − 37일 ~ − 7일 안의 7일 창들). 그 30일에 체결 파일이 다 있어야 낸다.
    날 단위로 맞춘다: 날 d 의 칸이면 끝 칸이 날 d − 30 … d − (창의 날 수) − 1 에 드는 창들이다(지금 창과는 겹치지 않는다).
    (#639 는 끝이 날 d − (창의 날 수) − 30 … d − (창의 날 수) − 1 에 드는 창, 곧 더 먼 과거까지 썼다. ⑥ 의 겹친 평소로 낸 P10 표는 price_levels_1y.md 에 그대로 둔다.)
  · C-2 표 하나 더: 대상 = 바스켓의 모든 칸(박스·덜 흔들림으로 좁히지 않는다). 창 3·7·14일.
    창 변동폭((최고 − 최저) ÷ 평균) 3% 이하 / 3 ~ 5% / 5 ~ 10% / 10% 초과 × Q1(매수 주도 ÷ 평소) 1 미만 / 1 ~ 2 / 2 이상 — 열두 칸.
    주로 볼 칸: 변동폭 5% 이하 × Q1 2 이상. 같은 변동폭의 Q1 1 미만과 견준다(줄을 따로 둔다). 그 뒤는 가 와 같다. 칸이 200개보다 적으면 건수만.
  · 쓰기 세션이 더한 것(계산 전): 변동폭의 경계는 '이하' 로 센다(3% 이하 = ≤ 0.03, 3 ~ 5% = 0.03 초과 0.05 이하 …). 열두 칸의 '가장 낮은 Q 칸' 은 같은 변동폭의 Q1 1 미만이다.
    훑는 칸 + 창 3 × 14줄 × 16.
[더함 — 고문 판정 12/11 ③ C(제3세션 7·5), 2026-12-11. 다시 돌리기 전에 적는다. 1년치의 마지막 PR]
  · 방향 넷: 평소(Q1 < 0.5 · Q2 < 0.5) / 매수만 큼(Q1 ≥ 1 · Q2 < 1) / 매도만 큼(Q2 ≥ 1 · Q1 < 1) / 양쪽 큼(Q1 ≥ 1 · Q2 ≥ 1).
    대상: ① 덜 흔들림, ③ 바스켓 전체. 그 뒤는 가 와 같다. 칸이 200개보다 적은 줄은 건수만. '가장 낮은 칸' 은 평소다(어느 줄에도 들지 않는 칸이 있다).
  · ③ C-1(절대 변동폭 × Q1)은 ② C-2 로 #643 에서 이미 냈다 — 그대로 둔다.
  · 쓰기 세션이 더한 것(계산 전): 첫 표에 '이어진 묶음' — 같은 종목에서 이어진 칸을 하나로 센 수(15분 칸 하나라도 끊기면 새 묶음) — 을 적는다(제3세션 12/11 의 '독립 사건 수').
    모든 줄에 적고, 숫자의 다른 열은 그대로다.
  훑는 칸 + 대상 2 × 창 3 × 4줄 × 16.
사용: box_money_1y.py DATA OUT   (OUT 에 ticks_min.npz·big_min.npz 와 price_levels_1y.py feat 이 만든 levels/) → OUT/box_money_1y.md"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from accum_ticks_1y import SPLIT, mi, sample_days  # noqa: E402
from long_window_1y import tercile  # noqa: E402
from price_levels_1y import PS, first_breakout  # noqa: E402
from trend_1y import BLK, HORIZONS, Acc, blocks, long_gap_after, outcomes, pct  # noqa: E402
from trend_more_1y import Four, cross_groups, pair_diff, pm, vs_base, window_extras  # noqa: E402

PER_DAY = 1440 // BLK
WINDOWS = (("3일", 288), ("7일", 672), ("14일", 1344))
Q12 = ((0.0, 0.5, "0.5 미만"), (0.5, 1.0, "0.5 ~ 1"), (1.0, 2.0, "1 ~ 2"), (2.0, np.inf, "2 이상"))
Q3T = ((0.0, 1.0, "1 미만"), (1.0, 2.0, "1 ~ 2"), (2.0, 4.0, "2 ~ 4"), (4.0, np.inf, "4 이상"))
WON = ((0.0, 1e8, "1억 원 미만"), (1e8, 5e8, "1 ~ 5억"), (5e8, 10e8, "5 ~ 10억"), (10e8, 30e8, "10 ~ 30억"), (30e8, 50e8, "30 ~ 50억"),
       (50e8, 100e8, "50 ~ 100억"), (100e8, 300e8, "100 ~ 300억"), (300e8, np.inf, "300억 원 이상"))
UP_X, DN_X = (0.03, 0.05, 0.10, 0.15), (0.05, 0.10)
RNG_ABS = ("변동폭 3% 이하", "변동폭 3 ~ 5%", "변동폭 5 ~ 10%", "변동폭 10% 초과")
D4 = ("방향: 평소(Q1 < 0.5 · Q2 < 0.5)", "방향: 매수만 큼(Q1 ≥ 1 · Q2 < 1)", "방향: 매도만 큼(Q2 ≥ 1 · Q1 < 1)", "방향: 양쪽 큼(Q1 ≥ 1 · Q2 ≥ 1)")
Q1C = ((0.0, 1.0, "Q1 1 미만"), (1.0, 2.0, "Q1 1 ~ 2"), (2.0, np.inf, "Q1 2 이상"))
ROW_MIN, CD_MIN = 200, 30
H72 = HORIZONS[-1][1]
TARGETS = (("calm", "① 덜 흔들림"), ("box", "② 박스 매집형"), ("all", "③ 바스켓 전체 — 변동폭 × Q1 (고문 판정 12/11 ② C-2)"))


def usual_total(tot, n, per_day=PER_DAY, days=30):
    """창 거래대금 tot(길이 nb + 1, 칸 q 의 창 = q − n … q − 1)의 평소(고문 판정 12/11 ② C-1). 날 d 의 칸이면, 창이 시작되기 전 days 일 안에 다 드는
    같은 길이 창들 — 끝 칸이 날 d − days … d − n/per_day − 1 에 드는 것 — 의 중앙값. 지금 창과 겹치지 않는다. 그 칸들이 다 있어야 낸다."""
    wd = n // per_day
    out = np.full(len(tot), np.nan)
    need = (days - wd) * per_day
    for d in range(days, (len(tot) + per_day - 1) // per_day):
        seg = tot[(d - days) * per_day:(d - wd) * per_day]
        if len(seg) == need and np.isfinite(seg).all():
            out[d * per_day:(d + 1) * per_day] = np.median(seg)
    return out


def abs_range_band(rng):
    """창 변동폭 → 0 (3% 이하) / 1 (3 ~ 5%) / 2 (5 ~ 10%) / 3 (10% 초과), 없으면 −1."""
    out = np.full(len(rng), -1, dtype=np.int8)
    with np.errstate(invalid="ignore"):
        for j, (lo, hi) in enumerate(((-np.inf, 0.03), (0.03, 0.05), (0.05, 0.10), (0.10, np.inf))):
            out[np.isfinite(rng) & (rng > lo) & (rng <= hi)] = j
    return out


def band(x, cuts):
    """값 x 를 (아래, 위, 이름) 문턱들로 나눈 번호. 값이 없으면 −1."""
    out = np.full(len(x), -1, dtype=np.int8)
    with np.errstate(invalid="ignore"):
        for j, (lo, hi, _l) in enumerate(cuts):
            out[np.isfinite(x) & (x >= lo) & (x < hi)] = j
    return out


class Row:
    """한 줄의 그 뒤: 끝 가격(Acc), 네 숫자, 닿음, 오른·내린 폭, 첫 이탈."""

    def __init__(self):
        self.acc, self.four = Acc(), Four()
        self.n = self.ep = 0
        self.up_hit, self.dn_hit = [0] * len(UP_X), [0] * len(DN_X)
        self.up, self.dn = [], []
        self.side = [0, 0, 0]
        self.dt = {1: [], -1: []}

    def add(self, oc, m, k, qday, ub, db):
        m = m & np.isfinite(oc[("end", "72시간")])
        if not m.any():
            return
        self.acc.add(oc, m, k, qday)
        self.ep += int((m & ~np.concatenate(([False], m[:-1]))).sum())                # 이어진 칸을 하나로 센 묶음
        self.four.add(oc[("f5", "72시간")], oc[("end", "72시간")], m)
        up, dn = oc[("up", "72시간")][m], oc[("dn", "72시간")][m]
        self.n += int(m.sum())
        for i, x in enumerate(UP_X):
            self.up_hit[i] += int((up >= x).sum())
        for i, x in enumerate(DN_X):
            self.dn_hit[i] += int((dn <= -x).sum())
        self.up.append(up.astype(np.float32)); self.dn.append(dn.astype(np.float32))
        cells = np.flatnonzero(m)
        dt, side, _e = first_breakout(cells, ub, db, H72)
        for sd, slot in ((1, 0), (-1, 1), (0, 2)):
            hit = side == sd
            self.side[slot] += int(hit.sum())
            if sd:
                self.dt[sd].append(dt[hit])


def d4_masks(base, q1, q2):
    """방향 넷(고문 판정 12/11 ③): 평소 / 매수만 큼 / 매도만 큼 / 양쪽 큼. → [(열쇠, 칸)]"""
    with np.errstate(invalid="ignore"):
        ok = np.isfinite(q1) & np.isfinite(q2)
        return [(("D4", 0), base & ok & (q1 < 0.5) & (q2 < 0.5)), (("D4", 1), base & ok & (q1 >= 1) & (q2 < 1)),
                (("D4", 2), base & ok & (q2 >= 1) & (q1 < 1)), (("D4", 3), base & ok & (q1 >= 1) & (q2 >= 1))]


def c2_masks(base, rng, q1):
    """C-2: 변동폭(절대) 넷 × Q1 셋, 그리고 '변동폭 5% 이하' 의 Q1 2 이상 / 1 미만. → [(열쇠, 칸)]"""
    rb, qb = abs_range_band(rng), band(q1, Q1C)
    out = [(("all", 0), base)]
    for i in range(len(RNG_ABS)):
        out += [(("C2_%d" % i, j), base & (rb == i) & (qb == j)) for j in range(len(Q1C))]
    low = base & ((rb == 0) | (rb == 1))
    out += [(("C2lo", 0), low & (qb == 0)), (("C2lo", 2), low & (qb == 2))]
    return out


def row_masks(target, base_t, q1, q2, q3, nt, nok, m4t, m4ok, buy_amt, with_q5):
    """한 대상의 줄들 → [(열쇠, 칸)]. 열쇠 = (값, 번호)."""
    out = [(("all", 0), base_t)]
    for key, v, cuts in (("Q1", q1, Q12), ("Q2", q2, Q12), ("Q3", q3, Q3T)):
        b = band(v, cuts)
        out += [((key, j), base_t & (b == j)) for j in range(len(cuts))]
    with np.errstate(invalid="ignore"):
        big = base_t & (q3 >= 2.0) & nok
        out += [(("Q4", 0), big & (nt == 0)), (("Q4", 2), big & (nt == 2))]
        if with_q5:
            hq = base_t & (q1 >= 1.0) & m4ok
            out += [(("Q5", 0), hq & (m4t == 0)), (("Q5", 2), hq & (m4t == 2))]
    b = band(buy_amt, WON)
    out += [(("won", j), base_t & (b == j)) for j in range(len(WON))]
    return out


def label(key):
    kind, j = key
    if kind == "all":
        return "대상 전체"
    if kind in ("Q1", "Q2"):
        return "%s %s ÷ 평소 %s" % (kind, "매수 주도 금액" if kind == "Q1" else "매도 주도 금액", Q12[j][2])
    if kind == "Q3":
        return "Q3 거래대금 ÷ 평소 %s" % Q3T[j][2]
    if kind == "Q4":
        return "Q4 거래대금 2배 이상 · 순매수 비율 %s" % ("낮음" if j == 0 else "높음")
    if kind == "Q5":
        return "Q5 매수 주도 1배 이상 · M4 %s" % ("낮음(큰 주문이 평소보다 많이 팖)" if j == 0 else "높음(큰 주문이 평소보다 많이 삼)")
    if kind.startswith("C2_"):
        return "%s × %s" % (RNG_ABS[int(kind[3:])], Q1C[j][2])
    if kind == "D4":
        return D4[j]
    if kind == "C2lo":
        return "**변동폭 5%% 이하 × %s**" % Q1C[j][2]
    return "원화(창 매수 주도 금액) %s" % WON[j][2]


def lowest(key):
    """'가장 낮은 Q 칸' 의 열쇠. 원화·대상 전체는 없다."""
    kind, j = key
    if (kind in ("Q1", "Q2", "Q3", "Q4", "Q5", "D4") or kind.startswith("C2")) and j != 0:
        return (kind, 0)
    return None


def tables(w, rows, base_row, split_day, target_lab, n_target):
    md = ["#### %s — 창 %s" % (target_lab, w), "",
          "| 줄 | 칸 (대상 안 비율) | 종목·날 | 이어진 묶음 | 뒤 24시간 | 24시간: 앞 절반 | 24시간: 뒤 절반 | 뒤 72시간 | 가장 낮은 Q 칸과의 차이(뒤 24시간) |", "|---|---|---|---|---|---|---|---|---|"]
    base = base_row.acc
    show = {}
    for key, r in rows.items():
        a = r.acc
        ok = a.n >= ROW_MIN and (key[0] != "won" or len(a.cd) >= CD_MIN)
        show[key] = ok
        if not ok:
            md.append("| %s | %s | %s | %s | - | - | - | - | - |" % (label(key), format(a.n, ","), format(len(a.cd), ","), format(r.ep, ",")))
            continue
        lo = lowest(key)
        diff = "-"
        if lo is not None and rows.get(lo) is not None and rows[lo].acc.n >= ROW_MIN:
            m_, c_, _nd = pair_diff(a, rows[lo].acc, "24시간")
            diff = pm(m_, c_)
        md.append("| %s | %s (%.1f%%) | %s | %s | %s | %s | %s | %s | %s |" % (
            label(key), format(a.n, ","), 100.0 * a.n / max(1, n_target), format(len(a.cd), ","), format(r.ep, ","), vs_base(a, base, "24시간"),
            vs_base(a, base, "24시간", split_day, 0), vs_base(a, base, "24시간", split_day, 1), vs_base(a, base, "72시간"), diff))
    md += ["", "| 줄 | 뒤 72시간 닿음: +3% / +5% / +10% / +15% | −5% / −10% | 가장 많이 오른 폭(평균 / 중앙) | 가장 많이 내린 폭(평균 / 중앙) | 네 숫자 ±5%, 72시간 | 첫 이탈: 위 / 아래 / 없음 | 걸린 시간(중앙): 위 / 아래 |",
           "|---|---|---|---|---|---|---|---|"]
    hrs = lambda v: "%.0f시간" % (float(np.median(v)) * BLK / 60.0) if len(v) >= 30 else "-"
    for key, r in [(("basket", 0), base_row)] + [(k_, r_) for k_, r_ in rows.items() if show[k_]]:
        n = max(1, r.n)
        up, dn = np.concatenate(r.up), np.concatenate(r.dn)
        dts = {sd: np.concatenate(v) if v else np.zeros(0) for sd, v in r.dt.items()}
        tot = max(1, sum(r.side))
        md.append("| %s | %s | %s | %s / %s | %s / %s | %s | %.0f%% / %.0f%% / %.0f%% | %s / %s |" % (
            "바스켓 전체(기준)" if key[0] == "basket" else label(key), " / ".join("%.1f%%" % (100.0 * h / n) for h in r.up_hit), " / ".join("%.1f%%" % (100.0 * h / n) for h in r.dn_hit),
            pct(float(up.mean())), pct(float(np.median(up))), pct(float(dn.mean())), pct(float(np.median(dn))), r.four.text(0.05),
            100.0 * r.side[0] / tot, 100.0 * r.side[1] / tot, 100.0 * r.side[2] / tot, hrs(dts[1]), hrs(dts[-1])))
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
    qq = np.arange(nb + 1)

    def frame(k):
        ku = ucoins.index(coins[k])
        bk = blocks(UC[ku, off:off + nmin], UH[ku, off:off + nmin], UL[ku, off:off + nmin], BUY[k, :nmin], SELL[k, :nmin], BIGB[k, :nmin], BIGS[k, :nmin],
                    np.repeat(HAVE[k], 1440)[:nmin], np.repeat(np.isfinite(THR[k]), 1440)[:nmin], Cbtc)
        return ku, bk, np.isin(qday, np.fromiter(samp.get(coins[k], ()), dtype=np.int64))

    # 1번째 돌기: 뒤 자료 규칙과 창 수익 무리(판단 시각까지의 값만)
    RET = {w: np.full((len(coins), nb + 1), np.nan, dtype=np.float32) for w in W}
    KEEP, NOW = np.zeros((len(coins), nb + 1), dtype=bool), np.zeros((len(coins), nb + 1), dtype=bool)
    n_sample = n_nofile = n_gap = 0
    for k in range(len(coins)):
        ku, bk, in_s = frame(k)
        has_after = np.zeros(nb + 1, dtype=bool)
        has_after[:nb - H72 + 1] = np.isfinite(bk["P"][:nb - H72 + 1])
        files_after = (qq + H72 <= nb) & ((bk["cV"][np.minimum(qq + H72, nb)] - bk["cV"][qq]) == H72 * BLK)
        gap = long_gap_after(UTR[ku, off:off + nmin], nb)
        cand = in_s & has_after
        n_sample += int(cand.sum()); n_nofile += int((cand & ~files_after).sum()); n_gap += int((cand & files_after & gap).sum())
        NOW[k], KEEP[k] = in_s, cand & files_after & ~gap
        for w, n in W.items():
            RET[w][k] = window_extras(bk, n)["ret"]
    G3 = {w: cross_groups(RET[w], NOW & np.isfinite(RET[w]), 3) for w in W}
    del RET
    print("  무리 나눔 끝", flush=True)

    BASE = {w: Row() for w in W}
    ROWS = {(t, w): {} for t, _l in TARGETS for w in W}
    NT = {(t, w): 0 for t, _l in TARGETS for w in W}
    for k in range(len(coins)):
        f = OUT / "levels" / (coins[k] + ".npz")
        if not f.exists():
            continue
        lv = np.load(f)
        ku, bk, _in = frame(k)
        oc = outcomes(bk)
        for w, n in W.items():
            aa = np.maximum(qq - n, 0)
            dd = lambda c: bk[c][qq] - bk[c][aa]
            wok = (qq >= n) & (dd("cV") == n * BLK)
            B, S = np.where(wok, dd("cB"), np.nan), np.where(wok, dd("cS"), np.nan)
            T = B + S
            usual = usual_total(T, n)
            ex = window_extras(bk, n)
            vt, vok = tercile(ex["rng"])
            with np.errstate(all="ignore"):
                q1, q2, q3 = B / usual, S / usual, T / usual
                net = np.where(T > 0, (B - S) / T, np.nan)
                big = np.where(wok & (dd("cVb") == n * BLK) & (dd("cbB") + dd("cbS") > 0), (dd("cbB") - dd("cbS")) / (dd("cbB") + dd("cbS")), np.nan)
            nt, nok = tercile(net)
            m4t, m4ok = tercile(big)
            base = KEEP[k] & wok & np.isfinite(usual) & (usual > 0) & vok & (G3[w][k] >= 0)
            TT, pl_ok = {}, base.copy()
            for key, _l in PS:
                TT[key], okk = tercile(lv["%s_%d" % (key, n)].astype(float))
                pl_ok &= okk
            pl_ok &= lv["P5_%d" % n] != -9
            ub, db = lv["ub_%d" % n], lv["db_%d" % n]
            BASE[w].add(oc, base, k, qday, ub, db)
            tg = {"calm": base & (vt == 0), "box": pl_ok & (TT["P3"] == 2) & (TT["P6"] == 2) & (TT["P7"] == 2) & (G3[w][k] == 1)}
            tg["all"] = base
            for t, _l in TARGETS:
                NT[(t, w)] += int((tg[t] & np.isfinite(oc[("end", "72시간")])).sum())
                masks = c2_masks(base, ex["rng"], q1) if t == "all" else row_masks(t, tg[t], q1, q2, q3, nt, nok, m4t, m4ok, B, t == "calm")
                if t in ("all", "calm"):
                    masks = masks + d4_masks(tg[t], q1, q2)
                for key, m in masks:
                    ROWS[(t, w)].setdefault(key, Row()).add(oc, m, k, qday, ub, db)
        if k % 25 == 0:
            print("  종목 %d / %d" % (k + 1, len(coins)), flush=True)

    md = ["## 박스 + 평소 거래대금 대비 매수금액 — 업비트 체결 1년치 (고문 판정 12/11 ① C 가, ② C-1·C-2 고침, 2026-12-11) [탐색]", "",
          "사용자 제안에서 나왔다. 덜 흔들린 때(①)와 박스 매집형(②)에서, 창 안의 매수 주도 금액이 평소 거래대금의 몇 배였나로 나눠 그 뒤를 본다. ③ 은 바스켓의 모든 칸을 변동폭 × Q1 으로 나눈 것이다.",
          "평소 = 창이 시작되기 전 30일 안에 다 드는 같은 길이 창들의 거래대금 중앙값(지금 창과 겹치지 않는다, 그 30일에 체결 파일이 다 있어야 낸다). '방향' 줄은 고문 판정 12/11 ③ 으로 더했다.",
          "'이어진 묶음' 은 같은 종목에서 이어진 15분 칸을 하나로 센 수다 — 칸은 서로 겹치므로 따로 선 일의 수는 이쪽에 가깝다.",
          "정의는 계산 전에 `box_money_1y.py` 머리에 적었다. 끝 가격은 같은 날 바스켓 전체와의 차이, ± 는 달력 7일씩 묶어 낸 1.96 × 표준오차(%p)다.",
          "**체결 금액은 누가 얼마를 가졌는지가 아니다. 지정가로 받아 모으는 매수는 '매도 주도' 로 찍힌다** — 그래서 매수 주도(Q1)·매도 주도(Q2)·합계(Q3)를 같이 본다.",
          "업비트에서는 평소 매수 주도가 거래대금의 절반이 안 된다 — Q1 의 0.5 는 대략 '평소의 매수', 1 은 '평소 매수의 두 배쯤' 이다.",
          "뒤 72시간에 체결 파일이 없는 날이 걸친 칸 %s개와 거래가 12시간 넘게 끊긴 칸 %s개를 뺐다(표본 칸 %s개 가운데). 칸이 %d개보다 적은 줄(원화 줄은 종목·날 %d개보다 적은 줄도)은 건수만 적었다." % (
              format(n_nofile, ","), format(n_gap, ","), format(n_sample, ","), ROW_MIN, CD_MIN), ""]
    for w in W:
        md += ["### 창 %s" % w, "", "바스켓 전체(기준) %s칸, 종목·날 %s. ① 덜 흔들림 %s칸(%.1f%%), ② 박스 매집형 %s칸(%.1f%%). ③ 은 바스켓 전체를 나눈 것이다." % (
            format(BASE[w].acc.n, ","), format(len(BASE[w].acc.cd), ","), format(NT[("calm", w)], ","), 100.0 * NT[("calm", w)] / max(1, BASE[w].acc.n),
            format(NT[("box", w)], ","), 100.0 * NT[("box", w)] / max(1, BASE[w].acc.n)), ""]
        for t, lab in TARGETS:
            md += tables(w, ROWS[(t, w)], BASE[w], split_day, lab, NT[(t, w)])
    md = [x.replace("%%", "%") for x in md]
    (OUT / "box_money_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
