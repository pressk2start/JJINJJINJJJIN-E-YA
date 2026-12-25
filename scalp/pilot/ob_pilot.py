#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""ob_pilot — 호가 점수 소액 시범의 실행기. **이 파일에는 주문 코드가 없다** — 실주문은 ob_live.py 에만 있고,
OB_PILOT_MODE=LIVE 일 때만 그 파일을 불러 쓴다(그림자만 쓸 때는 읽지도 않는다).
표준 라이브러리만 쓴다. bot.py · 녹화기(ws_recorder)를 import 하지도 건드리지도 않는다(별도 프로세스 · 별도 상태).
업비트의 공개 시세(키 없음)만 읽는다: 호가(/orderbook)와 현재가(/ticker)를 몇 초마다 한 번씩.

왜 있나 (사용자 결정 2026-12-17: "일단 라이브로 소액 시작하면서 수정해나가고 싶다")
  호가 연구 1차(고문 판정 12/15 ②, 녹화 5일 · 작은 10종목)에서 '거래 많음 × 호가 점수 위 3분의 1' 칸이 오름 쪽으로 기울었다.
  그 칸도 실제 호가로 사고팔면 −0.30% 였다(탐색, 밖 표본 확인 전). 이 시범의 목적은 수익이 아니라 **실제 체결을 재는 것**이다 —
  체결가, 매수 호가에 걸어 둔 주문이 체결되는 비율, 체결 뒤의 움직임. 이 파일은 주문 없이 같은 판단을 실시간으로 내고
  가상 매매(그림자)를 기록한다. LIVE 이면 같은 신호를 ob_live 에 넘겨 실제로도 산다(사용자 12/18 "하게 해 줘") — 그림자는 그대로
  함께 돌아 가상 · 실매매를 나란히 적는다.

하는 일
  1) poll_sec(기본 5초)마다 종목들의 호가와 현재가를 읽어 표본을 쌓는다(종목마다 window + 여유만큼).
  2) 분이 바뀔 때마다 종목마다 값을 낸다:
       bid_chg  = 매수 depth_levels(15)단 잔량 합 ÷ window_sec(30분) 전의 그것 − 1
       ask_chg  = 매도 쪽 같은 값
       share5   = 매수 top_levels(5)단 합 ÷ (매수 5단 합 + 매도 5단 합)
       value30  = 지난 window_sec 의 거래대금(현재가의 누적 거래대금의 차)
     30분 전 표본이 없거나(막 시작함 · 끊김) 지금 표본이 낡았으면 그 분은 값을 내지 않는다.
  3) 설정 파일(아래)이 그 종목의 분위 표를 주면 순위(0 ~ 1)로 바꿔 호가 점수 = 순위(bid_chg) − 순위(ask_chg) + 순위(share5),
     점수가 score_cuts[1] 을 넘으면 '위 3분의 1', value30 ≥ busy_cut 이면 '거래 많음' 이다. 설정에 없는 종목은 값만 적는다(모으기).
  4) '거래 많음 × 위 3분의 1' 인 종목에 가상으로 들어간다. 같은 신호를 두 장부에 함께 적는다(제3세션 12/18 — 방식의 차이를 시점의 차이와 가르려고):
       taker  매도 1호가에 바로 산다.
       maker  매수 1호가에 걸어 둔다. maker_wait_sec 안에 **가격이 우리 값을 뚫고 내려갔을 때만** 체결로 친다
              (매도 1호가 ≤ 우리 값, 또는 건 뒤의 체결가 < 우리 값). 우리 값에서 난 체결은 줄의 앞뒤를 몰라 치지 않는다 — 보수적이다.
              그래서 그림자의 maker 체결은 불리한 것만 남는다(가격이 내려올 때만 산다). 실제 체결 비율은 실주문으로만 안다.
     나오는 법은 하나: 매수 1호가가 들어간 값의 +target / −stop 에 닿거나 hold_sec 이 지나면 매수 1호가에 판다.
     수수료는 양쪽 fee(0.05%)씩. 닿았는지는 poll_sec 간격으로만 본다.
  5) 호가 차이가 max_spread_pct(0.5%)를 넘는 종목에는 들어가지 않는다(실주문과 같게 — CP · BARD 처럼 한 칸이 큰 종목이 걸린다).
  5') 한도(사용자 2026-12-18 '보수적으로 시작' — 첫 30건): 한 번 order_krw(1만 원), 한 종목에 하나, 동시에 max_open(1),
     UTC 하루 max_entries_per_day(10)번, 열린 금액의 합 ≤ budget_krw(10만 원).
     그날(UTC, 09:00 KST 에 바뀜) 손익이 −daily_loss_cap_krw(1천 원) 이하면 그날은 새로 들어가지 않고,
     누적 손익이 −loss_cap_krw(5천 원) 이하면 멈춘다(--reset-halt 로만 푼다). 열린 것은 어느 경우에도 끝까지 나온다.
     첫 30건 뒤 운영 오류가 없으면 고문 점검을 거쳐 동시 3 · 누적 3만 원으로 올리는 안이다(설정 파일의 pilot 로 바꾼다).
  6) 모든 들어감 · 걸기 · 나옴 줄에 설정 파일의 version 을 찍는다(ver). 바꾸기 전후의 성과를 버전으로 가른다.

설정 파일 (OB_PILOT_CONFIG, 기본 ~/ob_pilot_state/score.json — 저장소 밖. 녹화에서 낸 값이라 저장소에 올리지 않는다)
  {"version": "…", "depth_unit": "size" | "krw", "window_sec": 1800,
   "pilot": {"order_krw": 10000, …},                     ← 아래 DEFAULTS 의 이름으로 덮어쓴다(없어도 된다)
   "markets": {"KRW-SANC": {"bid_chg_q": […], "ask_chg_q": […], "share5_q": […],   ← 오름차순, 0 ~ 100 백분위를 고르게 나눈 값
                            "score_cuts": [아래 경계, 위 경계], "busy_cut": 거래대금 경계}, …}}
  분위 표 · 경계는 고문이 12/09 ~ 12/13 녹화로 정해 둔 값을 그대로 받는다. 쓰기 세션은 값을 만들지 않는다.
  **고문에게 확인받을 것(이 파일의 가정):** 잔량은 수량인가 금액인가(depth_unit), 30분 변화는 두 시각의 비인가, 순위는 종목 안 백분위인가,
  판단은 1분마다인가. 다르면 여기와 설정의 꼴을 고친다.

파일 (OB_PILOT_STATE_DIR, 기본 ~/ob_pilot_state)
  state_shadow_taker.json · state_shadow_maker.json   장부마다 열린 가상 포지션, 걸어 둔 가상 주문, 누적 손익, 세는 값. 다시 띄우면 이어 간다.
  ledger_shadow_taker.jsonl · ledger_shadow_maker.jsonl  가상 매매의 사건(들어감 · 걸어 둠 · 체결 · 취소 · 나옴 · 멈춤) 한 줄씩.
  decisions_YYYYMMDD.jsonl 분마다 종목마다의 값 · 순위 · 점수 한 줄씩(녹화로 낸 값과 대어 보는 데 쓴다). keep_days 지난 파일은 지운다.

환경변수
  OB_PILOT_MODE=SHADOW (기본) | LIVE (ob_live 로 실제 주문. 점수 설정 파일과 키가 있어야 한다). 다른 값이면 아무것도 하지 않고 끝난다.
  OB_PILOT_STATE_DIR, OB_PILOT_CONFIG, (LIVE) OB_PILOT_ENV_FILE — 키를 찾을 .env (기본 /home/ubuntu/bot/.env)

실행
  python3 ob_pilot.py                    계속 돈다(Ctrl-C · SIGTERM 으로 멈춘다. 같은 상태 폴더로 두 개는 못 띄운다)
  python3 ob_pilot.py --status           지금까지의 가상 매매 요약
  python3 ob_pilot.py --max-polls 12     몇 번만 읽고 끝낸다(점검용)
  python3 ob_pilot.py --reset-halt       손실 한도로 멈춘 것을 푼다(그림자 · 실주문 둘 다. 누적 손익은 그대로 둔다)
  python3 ob_pilot.py --forget-live KRW-X --got 9800
                                         팔 수 없게 남은 실주문 포지션을, 사람이 앱에서 정리한 뒤 장부에서 뺀다(주문 없음).
                                         --got = 앱에서 팔아 받은 원화, 꼭 적는다(모르면 0 — 넣은 돈이 모두 손실로 잡힌다).
                                         한 번만 친다: 그 뒤 같은 종목을 새로 샀으면 새로 산 것이 빠진다
  새로 사지 않게 하려면 상태 폴더에 STOP 파일을 만든다(touch ~/ob_pilot_state/STOP). 열린 것은 규칙대로 나온다.
"""
import argparse
import bisect
import datetime
import fcntl
import json
import math
import os
import signal
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque

API = "https://api.upbit.com/v1"
MARKETS = ("KRW-PIEVERSE", "KRW-SANC", "KRW-EUL", "KRW-O", "KRW-CASHCAT", "KRW-VANA", "KRW-CP", "KRW-DOS", "KRW-BARD", "KRW-TRUMP")   # 작은 10종목(고문 판정 12/16 ② B)
DEFAULTS = {
    "order_krw": 10000,            # 한 번에 사는 금액(사용자 12/17)
    "max_open": 1,                 # 동시에 여는 수(걸어 둔 것 포함). 사용자 12/18: 첫 단계는 1
    "loss_cap_krw": 5000,          # 누적 손익이 −이 값 이하면 멈춘다. 사용자 12/18: 첫 단계는 5천 원
    "daily_loss_cap_krw": 1000,    # 그날(UTC) 손익이 −이 값 이하면 그날은 새로 들어가지 않는다. 사용자 12/18
    "budget_krw": 100000,          # 열린 것 · 걸어 둔 것의 금액 합의 상한(시험 자금). 사용자 12/18
    "max_entries_per_day": 10,     # UTC 하루의 들어가기 · 걸기 횟수. 사용자 12/18
    "target": 0.01, "stop": 0.01,  # 들어간 값 대비
    "hold_sec": 1800,              # 이 시간이 지나면 나온다
    "maker_wait_sec": 60,          # 걸어 둔 주문을 기다리는 시간
    "fee": 0.0005,                 # 한쪽 수수료
    "max_spread_pct": 0.5,         # 호가 차이(%)가 이보다 크면 들어가지 않는다
    "blind_ok": False,             # 실주문: 2026-12-24 ~ 2027-01-13 기존 10종목(급락 연구 검증 구간)에서도 사도 되나. 고문이 정한다(ob_live)
    "poll_sec": 5, "window_sec": 1800, "gap_tol_sec": 20,
    "depth_levels": 15, "top_levels": 5, "depth_unit": "size",
    "keep_days": 14,
}
MIN_ORDER_KRW = 5000               # 업비트 최소 주문 금액. −stop 뒤에도 이 위여야 팔 수 있다
TOL = 1e-9                         # 문턱 비교의 상대 여유: 1.1 × 1.01 = 1.1110000000000002 같은 소수 오차로 정확히 닿은 것을 놓치지 않게(연구의 #656 과 같은 고침)
HARD_MAX = {"order_krw": 10000, "max_open": 3, "loss_cap_krw": 30000, "daily_loss_cap_krw": 10000,   # 설정 파일로도 넘을 수 없는 값.
            "budget_krw": 100000, "max_entries_per_day": 60}                                         # 사용자가 정한 둘째 단계(동시 3 · 누적 3만 원)까지만. 넘기려면 코드를 고친다
NO_VALUE_SEC = 1800                # 점수 종목의 값을 이만큼 넘게 못 내면 알린다(그동안 그 종목은 사지 않는다)
GONE_SEC = 60                      # 업비트에 없는 종목으로 확인되면 이만큼은 다시 묻지 않는다
GONE = {}                          # {업비트에 없는 종목: 다시 물어볼 시각}
BOOKS = ("taker", "maker")         # 같은 신호를 두 장부에 함께 적는다: 매도 1호가에 바로 산 것 / 매수 1호가에 걸어 둔 것
STATE_FMT, LEDGER_FMT = "state_shadow_%s.json", "ledger_shadow_%s.jsonl"


# ---------------------------------------------------------------- 값
def book_sums(units, levels, top, unit):
    """호가 단(가까운 순, 업비트 orderbook_units) → (매수 levels단 합, 매도 levels단 합, 매수 top단 합, 매도 top단 합, 매수 1호가, 매도 1호가).
    unit = 'size' 면 수량, 'krw' 면 가격 × 수량. 단이 levels 보다 적으면 있는 만큼만 더한다. 비었으면 None."""
    if not units:
        return None
    w = (lambda p, s: p * s) if unit == "krw" else (lambda p, s: s)
    b = [w(float(u["bid_price"]), float(u["bid_size"])) for u in units[:levels]]
    a = [w(float(u["ask_price"]), float(u["ask_size"])) for u in units[:levels]]
    return (sum(b), sum(a), sum(b[:top]), sum(a[:top]), float(units[0]["bid_price"]), float(units[0]["ask_price"]))


class Series:
    """한 종목의 표본들: (시각, 매수 합, 매도 합, 매수 top 합, 매도 top 합, 매수 1호가, 매도 1호가, 누적 거래대금). keep_sec 만큼만 둔다."""

    def __init__(self, keep_sec):
        self.keep = keep_sec
        self.q = deque()
        self.cumv = 0.0
        self.last_acc = None
        self.last_day = None

    def add(self, ts, sums, acc_value, trade_ts=None):
        """acc_value = 현재가의 누적 거래대금(UTC 0시부터). None 이면 이번에는 못 읽은 것. trade_ts = 그 응답의 마지막 체결 시각(초).
        같은 날의 값이면 늘어난 만큼 더하고, 줄었으면 늦게 도착한 옛 응답으로 보고 버린다(제3세션 12/18: 같은 날 10,000,000 → 9,999,999 가
        9,999,999 의 거래로 세어졌다). 다음 날의 값이면 새 값 전체를 더한다(0시에 0 부터 다시 센다). 앞날의 값이 뒤늦게 오면 버린다.
        어느 날의 값인지는 읽은 시각이 아니라 **마지막 체결 시각**으로 정한다: 업비트는 0시가 지나도 새 체결이 나올 때까지 전날 합을 그대로 준다.
        읽은 시각으로 정했더니 0시 첫 읽기의 전날 합이 '오늘 값' 이 되고 진짜 오늘 값은 모두 '옛 응답' 으로 버려져, 오늘 합이 전날 합을 넘을 때까지
        그 종목을 사지 못했다(2026-12-25 DOS: 09:00 ~ 21:58 KST). 체결 시각이 없으면 읽은 시각을 쓴다.
        표본마다 이번 읽기에서 거래대금을 새로 받았는지(fresh)를 적는다 — 30분 거래대금은 양 끝이 모두 새로 받은 값일 때만 낸다."""
        fresh = False
        if acc_value is not None:
            day = utc_day(ts if trade_ts is None else trade_ts)
            if self.last_acc is None:
                fresh = True
            elif day == self.last_day and acc_value >= self.last_acc:
                self.cumv += acc_value - self.last_acc
                fresh = True
            elif day > self.last_day:
                self.cumv += acc_value
                fresh = True
            if fresh:
                self.last_acc, self.last_day = acc_value, day
        self.q.append((ts,) + tuple(sums) + (self.cumv, fresh))
        while self.q and self.q[0][0] < ts - self.keep:
            self.q.popleft()

    def at_or_before(self, ts):
        """시각이 ts 이하인 표본 가운데 가장 늦은 것. 없으면 None."""
        got = None
        for row in self.q:
            if row[0] <= ts:
                got = row
            else:
                break
        return got

    def features(self, now, window_sec, gap_tol_sec):
        """→ {'bid_chg', 'ask_chg', 'share5', 'value30', 'bb', 'ba', …} 또는 None(지금 표본이 낡았거나 window 전 표본이 없다)."""
        if not self.q:
            return None
        cur = self.q[-1]
        if now - cur[0] > gap_tol_sec:
            return None
        then = self.at_or_before(now - window_sec)
        if then is None or (now - window_sec) - then[0] > gap_tol_sec:
            return None
        if then[1] <= 0 or then[2] <= 0 or cur[3] + cur[4] <= 0:
            return None
        if not (cur[8] and then[8]):                                     # 어느 한쪽에서 현재가를 못 읽었다 → 거래대금을 0 으로 치지 않고 그 분은 건너뛴다
            return None
        return {"bid_chg": cur[1] / then[1] - 1, "ask_chg": cur[2] / then[2] - 1, "share5": cur[3] / (cur[3] + cur[4]),
                "value30": cur[7] - then[7], "bid_sum": cur[1], "ask_sum": cur[2], "bb": cur[5], "ba": cur[6]}


def pct_rank(v, q):
    """오름차순 분위 표 q(0 ~ 100 백분위를 고르게 나눈 값들) 안에서 v 의 자리(0 ~ 1). 사이는 곧게 잇는다."""
    n = len(q)
    if n < 2:
        raise ValueError("분위 표는 값이 둘 이상이어야 한다")
    if v <= q[0]:
        return 0.0
    if v >= q[-1]:
        return 1.0
    i = bisect.bisect_right(q, v)
    lo, hi = q[i - 1], q[i]
    return (i - 1 + ((v - lo) / (hi - lo) if hi > lo else 0.0)) / (n - 1)


def score_of(f, mc):
    """값 f 와 그 종목의 설정 mc → {'r_bid', 'r_ask', 'r_share', 'score', 'tier'(0 아래 / 1 가운데 / 2 위), 'busy'}."""
    rb, ra, rs = pct_rank(f["bid_chg"], mc["bid_chg_q"]), pct_rank(f["ask_chg"], mc["ask_chg_q"]), pct_rank(f["share5"], mc["share5_q"])
    s = rb - ra + rs
    lo, hi = mc["score_cuts"]
    return {"r_bid": rb, "r_ask": ra, "r_share": rs, "score": s, "tier": 2 if s > hi else (0 if s <= lo else 1), "busy": bool(f["value30"] >= mc["busy_cut"])}


def check_config(cfg):
    """설정의 꼴을 본다. 틀리면 ValueError(어느 종목의 무엇인지 적는다)."""
    for m, mc in (cfg.get("markets") or {}).items():
        for k in ("bid_chg_q", "ask_chg_q", "share5_q"):
            q = mc.get(k)
            if not isinstance(q, list) or len(q) < 2 or any(q[i] > q[i + 1] for i in range(len(q) - 1)):
                raise ValueError("%s 의 %s: 오름차순 값 둘 이상이어야 한다" % (m, k))
        sc = mc.get("score_cuts")
        if not isinstance(sc, list) or len(sc) != 2 or sc[0] > sc[1]:
            raise ValueError("%s 의 score_cuts: [아래 경계, 위 경계]" % m)
        if not isinstance(mc.get("busy_cut"), (int, float)):
            raise ValueError("%s 의 busy_cut: 숫자" % m)
    p = dict(DEFAULTS)
    p.update({k: cfg[k] for k in ("depth_unit", "window_sec") if k in cfg})
    for k, v in (cfg.get("pilot") or {}).items():
        if k not in DEFAULTS:
            raise ValueError("pilot 의 %s: 모르는 이름" % k)
        p[k] = v
    if p["depth_unit"] not in ("size", "krw"):
        raise ValueError("depth_unit 은 size 또는 krw")
    if type(p["blind_ok"]) is not bool:                                 # "false" 라는 글도 참으로 읽힌다
        raise ValueError("blind_ok 는 true 또는 false")
    for k, d in DEFAULTS.items():                                       # NaN 은 어떤 비교도 거짓이라 한도가 꺼진 채로 통과한다
        if type(d) in (int, float) and not (type(p[k]) in (int, float) and math.isfinite(p[k])):
            raise ValueError("pilot 의 %s: 숫자여야 한다(%r)" % (k, p[k]))
    for k, cap in HARD_MAX.items():
        if p[k] > cap:
            raise ValueError("%s=%s 는 넘을 수 없는 값 %s 보다 크다(사용자가 정한 둘째 단계까지만 — 넘기려면 코드를 고친다)" % (k, p[k], cap))
    if p["order_krw"] * (1 - p["stop"]) * (1 - 0.02) < MIN_ORDER_KRW:      # 손절 값에서 2% 더 밀려도 최소 주문 금액 위
        raise ValueError("order_krw 가 작다: 손절 뒤에 최소 주문 금액(%d원) 아래로 내려갈 수 있다" % MIN_ORDER_KRW)
    if p["max_spread_pct"] <= 0:
        raise ValueError("max_spread_pct 는 0 보다 커야 한다")
    if p["daily_loss_cap_krw"] <= 0 or p["loss_cap_krw"] <= 0:
        raise ValueError("daily_loss_cap_krw · loss_cap_krw 는 0 보다 커야 한다")
    if p["budget_krw"] < p["order_krw"]:
        raise ValueError("budget_krw 가 order_krw 보다 작다: 한 번도 들어갈 수 없다")
    if p["max_open"] < 1 or p["poll_sec"] <= 0 or p["window_sec"] <= 0:
        raise ValueError("max_open · poll_sec · window_sec 는 0 보다 커야 한다")
    return p


def exit_reason(bb, entry, held_sec, p):
    """매수 1호가 bb · 들어간 값 entry · 들고 있은 시간 → 'target' | 'stop' | 'time' | None. 문턱은 TOL 만큼 넉넉히 본다(정확히 닿은 것을 놓치지 않게)."""
    if bb >= entry * (1 + p["target"]) * (1 - TOL):
        return "target"
    if bb <= entry * (1 - p["stop"]) * (1 + TOL):
        return "stop"
    if held_sec >= p["hold_sec"]:
        return "time"
    return None


# ---------------------------------------------------------------- 가상 매매
def new_state():
    return {"version": 1, "open": {}, "pending": {}, "cum_pnl": 0.0, "halted": False, "n_entries": 0, "day": "", "day_entries": 0, "day_pnl": 0.0,
            "day_halted": "", "last_minute": -1, "cum_base": 0.0,
            "stats": {"taker": 0, "maker_put": 0, "maker_fill": 0, "maker_cancel": 0, "exits": 0}}


def utc_day(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%d")


class Pilot:
    """그림자 실행기의 몸통. on_poll(now, quotes) 를 poll 마다 부른다 → (가상 매매 사건들, 그 분의 판단 줄들). 파일 · 네트워크를 만지지 않는다."""

    def __init__(self, params, market_cfg, markets, state=None, version="", style=None):
        """style = 'taker' | 'maker' 면 그 장부는 그 방식으로만 들어간다. None 이면 번갈아(예전 방식 — 검사용)."""
        self.p = params
        self.style = style
        self.mcfg = market_cfg or {}
        self.ver = str(version)
        self.last_quotes, self.last_cands, self.decided = {}, [], False     # 실주문(ob_live)에 넘기는 값: 이번 읽기의 1호가, 그 분의 신호
        self.s = state if state is not None else new_state()
        self.s.setdefault("day_pnl", 0.0)                                   # 옛 상태 파일(12/17)에는 없다
        self.s.setdefault("day_halted", "")
        self.s.setdefault("cum_base", 0.0)
        self.markets = list(markets)
        for m in sorted(set(self.s["open"]) | set(self.s["pending"])):       # 종목 목록이 바뀌어도 열린 것 · 걸어 둔 것은 끝까지 본다
            if m not in self.markets:
                self.markets.append(m)
        keep = params["window_sec"] + 4 * params["gap_tol_sec"] + 60
        self.series = {m: Series(keep) for m in self.markets}
        self.t_first, self.t_value = None, {}                               # 처음 읽은 때, 종목마다 마지막으로 값을 낸 때

    def no_value(self, now):
        """점수 설정이 있는데 값을 NO_VALUE_SEC 넘게 못 낸 종목들. 막 켠 뒤 window_sec 은 원래 값이 없으니 그 뒤부터 센다."""
        if self.t_first is None:
            return []
        t0 = self.t_first + self.p["window_sec"]
        return [m for m in self.markets if m in self.mcfg and now - self.t_value.get(m, t0) > NO_VALUE_SEC]

    # 한 번의 읽기
    def on_poll(self, now, quotes):
        """quotes = {종목: {'units': 호가 단들, 'trade_price', 'trade_ts'(초), 'acc'(누적 거래대금)}} — 못 읽은 종목은 없어도 된다."""
        p, s, ev = self.p, self.s, []
        self.roll_day(now)
        if self.t_first is None:
            self.t_first = now
        live = {}
        for m in self.markets:
            qt = quotes.get(m)
            if not qt:
                continue
            sums = book_sums(qt.get("units"), p["depth_levels"], p["top_levels"], p["depth_unit"])
            if sums is None or not (0 < sums[4] < sums[5]):
                continue
            self.series[m].add(now, sums[:6], qt.get("acc"), qt.get("trade_ts"))
            live[m] = (sums[4], sums[5], qt.get("trade_price"), qt.get("trade_ts"))
        self.last_quotes, self.decided = live, False
        if s["pending"] and not self.can_hold_orders():                  # 멈췄거나 그날 한도에 닿았다 → 걸어 둔 것을 거둔다(실주문이라면 취소)
            self.cancel_pending(now, live, ev, "halt")
        for m in sorted(s["pending"]):                                   # 걸어 둔 가상 주문: 기다리는 시간 안에 뚫렸으면 체결, 시간이 지나면 취소
            od = s["pending"][m]
            q = live.get(m)
            age, wait = now - od["t_put"], p["maker_wait_sec"]
            # 시간이 지난 뒤의 가격으로는 체결로 치지 않는다(제3세션 12/18: 60초 주문이 65 · 180초 뒤 가격으로 체결됐다).
            # 지금의 매도 1호가는 기다리는 시간 안에 읽었을 때만, 체결 증거(우리 값 아래의 마지막 체결)는 그 체결 시각이 기다리는 시간 안일 때만 센다.
            by_book = age <= wait and bool(q) and q[1] <= od["limit"]
            by_trade = bool(q) and q[2] is not None and q[3] is not None and od["t_put"] < q[3] <= od["t_put"] + wait and q[2] < od["limit"]
            if by_book or by_trade:
                t_fill = now if by_book else q[3]
                del s["pending"][m]
                s["open"][m] = {"style": "maker", "entry": od["limit"], "qty": p["order_krw"] / od["limit"], "t_in": t_fill, "sig": od["sig"], "ver": od.get("ver", "")}
                s["stats"]["maker_fill"] += 1
                ev.append({"ev": "maker_fill", "m": m, "t": now, "px": od["limit"], "wait_sec": round(t_fill - od["t_put"], 1), "by": "book" if by_book else "trade"})
            elif age >= wait:
                del s["pending"][m]
                s["stats"]["maker_cancel"] += 1
                ev.append({"ev": "maker_cancel", "m": m, "t": now, "why": "timeout", "limit": od["limit"], "bb": q[0] if q else None, "ba": q[1] if q else None})
        for m in sorted(s["open"]):                                      # 열린 가상 포지션: 매수 1호가로 나온다
            q = live.get(m)
            if not q:
                continue
            pos, bb = s["open"][m], q[0]
            why = exit_reason(bb, pos["entry"], now - pos["t_in"], p)
            if why is None:
                continue
            cost = pos["qty"] * pos["entry"] * (1 + p["fee"])
            pnl = pos["qty"] * bb * (1 - p["fee"]) - cost
            del s["open"][m]
            s["cum_pnl"] += pnl
            s["day_pnl"] += pnl
            s["stats"]["exits"] += 1
            ev.append({"ev": "exit", "m": m, "t": now, "style": pos["style"], "why": why, "px_in": pos["entry"], "px_out": bb, "pnl_krw": round(pnl, 2),
                       "pnl_pct": round(100 * pnl / cost, 4), "hold_sec": round(now - pos["t_in"], 1), "sig": pos["sig"], "ver": pos.get("ver", "")})
            if s["day_pnl"] <= -p["daily_loss_cap_krw"] and s["day_halted"] != s["day"]:
                s["day_halted"] = s["day"]
                ev.append({"ev": "day_halt", "t": now, "day": s["day"], "day_pnl": round(s["day_pnl"], 2)})
            if not s["halted"] and s["cum_pnl"] - s["cum_base"] <= -p["loss_cap_krw"]:
                s["halted"] = True
                ev.append({"ev": "halt", "t": now, "cum_pnl": round(s["cum_pnl"], 2)})
            if s["pending"] and not self.can_hold_orders():                  # 한도에 닿은 바로 그 읽기에서 걸어 둔 것을 거둔다
                self.cancel_pending(now, live, ev, "halt")
        rows = []
        minute = int(now // 60)
        if minute != s["last_minute"]:
            s["last_minute"] = minute
            rows = self.decide(now, live, ev)
            self.decided = True
        return ev, rows

    def roll_day(self, now):
        """UTC 날이 바뀌었으면 그날의 횟수 · 손익을 0 으로."""
        day = utc_day(now)
        if day != self.s["day"]:
            self.s["day"], self.s["day_entries"], self.s["day_pnl"] = day, 0, 0.0

    def can_hold_orders(self):
        """걸어 둔 주문을 그대로 둬도 되나 — 멈춤 · 그날 손실 한도에 닿지 않았을 때만."""
        return not (self.s["halted"] or self.s["day_pnl"] <= -self.p["daily_loss_cap_krw"])

    def cancel_pending(self, now, live, ev, why):
        for m in sorted(self.s["pending"]):
            od = self.s["pending"].pop(m)
            q = live.get(m)
            self.s["stats"]["maker_cancel"] += 1
            ev.append({"ev": "maker_cancel", "m": m, "t": now, "why": why, "limit": od["limit"], "bb": q[0] if q else None, "ba": q[1] if q else None})

    def can_enter(self):
        """새로 들어가도 되나 — 멈춤 · 그날 손실 한도 · 동시 수 · 시험 자금 · 하루 횟수."""
        p, s = self.p, self.s
        n_open = len(s["open"]) + len(s["pending"])
        return not (s["halted"] or s["day_pnl"] <= -p["daily_loss_cap_krw"] or n_open >= p["max_open"]
                    or (n_open + 1) * p["order_krw"] > p["budget_krw"] or s["day_entries"] >= p["max_entries_per_day"])

    # 분마다의 판단
    def decide(self, now, live, ev):
        p, s = self.p, self.s
        self.roll_day(now)
        rows, cands = [], []
        for m in self.markets:
            f = self.series[m].features(now, p["window_sec"], p["gap_tol_sec"])
            if f is None:
                continue
            self.t_value[m] = now
            row = {"t": int(now), "m": m}
            row.update({k: f[k] for k in ("bid_chg", "ask_chg", "share5", "value30", "bid_sum", "ask_sum", "bb", "ba")})
            mc = self.mcfg.get(m)
            if mc:
                sc = score_of(f, mc)
                row.update(sc)
                if sc["busy"] and sc["tier"] == 2 and m in live:
                    cands.append((sc["score"], m, sc))
            rows.append(row)
        cands.sort(key=lambda c: (-c[0], c[1]))                             # 점수 높은 순, 같으면 이름 순
        self.last_cands = [(m, sc) for _score, m, sc in cands]              # 실주문은 그림자의 열린 것과 상관없이 같은 신호를 받는다
        for _score, m, sc in cands:
            if m in s["open"] or m in s["pending"]:
                continue
            if not self.can_enter():
                break
            bb, ba = live[m][0], live[m][1]
            if (ba - bb) / ((ba + bb) / 2) > p["max_spread_pct"] / 100.0:
                continue
            sig = {"score": round(sc["score"], 4), "r_bid": round(sc["r_bid"], 4), "r_ask": round(sc["r_ask"], 4), "r_share": round(sc["r_share"], 4),
                   "spread_pct": round(100 * (ba - bb) / ((ba + bb) / 2), 4)}
            style = self.style or ("taker" if s["n_entries"] % 2 == 0 else "maker")
            s["n_entries"] += 1
            s["day_entries"] += 1
            if style == "taker":
                s["open"][m] = {"style": "taker", "entry": ba, "qty": p["order_krw"] / ba, "t_in": now, "sig": sig, "ver": self.ver}
                s["stats"]["taker"] += 1
                ev.append({"ev": "entry", "m": m, "t": now, "style": "taker", "px": ba, "sig": sig, "ver": self.ver})
            else:
                s["pending"][m] = {"limit": bb, "t_put": now, "sig": sig, "ver": self.ver}
                s["stats"]["maker_put"] += 1
                ev.append({"ev": "maker_put", "m": m, "t": now, "limit": bb, "sig": sig, "ver": self.ver})
        return rows


# ---------------------------------------------------------------- 파일 · 네트워크
def http_json(url, timeout=6):
    req = urllib.request.Request(url, headers={"accept": "application/json", "user-agent": "ob-pilot-shadow"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def listed(markets, get=http_json):
    """지금 업비트에 있는 종목만."""
    there = {x["market"] for x in get("%s/market/all" % API)}
    return [m for m in markets if m in there]


def fetch_quotes(markets, get=http_json):
    """공개 시세에서 호가와 현재가를 읽어 {종목: {'units', 'trade_price', 'trade_ts', 'acc'}}. 현재가를 못 읽으면 호가만 준다.
    업비트는 없는 종목이 하나라도 끼면 요청 전체를 404 로 답한다(2026-12-26 확인). 거래가 끝난 종목 하나 때문에 나머지를 못 사고 못 팔지 않게,
    404 면 지금 있는 종목만 추려 다시 묻는다."""
    ask = [m for m in markets if GONE.get(m, 0) <= time.time()]
    if not ask:
        return {}
    try:
        books = get("%s/orderbook?markets=%s" % (API, urllib.parse.quote(",".join(ask), safe=",-")))
    except urllib.error.HTTPError as e:
        left = listed(ask, get) if e.code == 404 else []
        if not left or len(left) == len(ask):                            # 다른 탈이거나, 없는 종목 때문이 아니다
            raise
        for m in set(ask) - set(left):
            if m not in GONE:
                print("[ob_pilot] %s 는 지금 업비트에 없다 — 빼고 읽는다" % m, flush=True)
            GONE[m] = time.time() + GONE_SEC
        ask = left
        books = get("%s/orderbook?markets=%s" % (API, urllib.parse.quote(",".join(ask), safe=",-")))
    qs = urllib.parse.quote(",".join(ask), safe=",-")
    out = {}
    for ob in books:
        out[ob["market"]] = {"units": ob.get("orderbook_units") or [], "trade_price": None, "trade_ts": None, "acc": None}
    try:
        for tk in get("%s/ticker?markets=%s" % (API, qs)):
            if tk["market"] in out:
                ts = tk.get("trade_timestamp")
                out[tk["market"]].update({"trade_price": tk.get("trade_price"), "trade_ts": ts / 1000.0 if ts else None, "acc": tk.get("acc_trade_price")})
    except Exception:                                                    # 호가만으로도 표본은 쌓는다(거래대금은 다음 읽기가 따라잡는다)
        pass
    return out


def top_of_book(quotes):
    """fetch_quotes 의 결과 → {종목: (매수 1호가, 매도 1호가)}. 호가가 비면 뺀다."""
    out = {}
    for m, x in quotes.items():
        u = x.get("units") or []
        if u and float(u[0]["bid_price"]) > 0:
            out[m] = (float(u[0]["bid_price"]), float(u[0]["ask_price"]))
    return out


def save_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def append_lines(path, items):
    if not items:
        return
    with open(path, "a", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")


def prune_decisions(state_dir, now, keep_days):
    cut = utc_day(now - keep_days * 86400).replace("-", "")
    for fn in os.listdir(state_dir):
        if fn.startswith("decisions_") and fn.endswith(".jsonl") and fn[10:18] < cut:
            os.remove(os.path.join(state_dir, fn))


def summarize(ledger_path, state, book=""):
    """장부 → 요약 글 한 덩이."""
    by = {"taker": [], "maker": []}
    if os.path.exists(ledger_path):
        with open(ledger_path, encoding="utf-8") as f:
            for line in f:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if e.get("ev") == "exit" and e.get("style") in by:
                    by[e["style"]].append(e)
    st = state["stats"]
    out = ["[ob_pilot 그림자%s] 누적 손익 %+.0f원 · 그날(%s) %+.0f원 · 멈춤 %s · 열린 것 %d · 걸어 둔 것 %d" % (
               (" " + book) if book else "",
               state["cum_pnl"], state.get("day") or "-", state.get("day_pnl", 0.0), "예" if state["halted"] else "아니오", len(state["open"]), len(state["pending"])),
           "  taker 들어감 %d · maker 걸기 %d (체결 %d, 취소 %d)" % (st["taker"], st["maker_put"], st["maker_fill"], st["maker_cancel"])]
    for k in ("taker", "maker"):
        xs = by[k]
        if xs:
            n = len(xs)
            why = {w: sum(1 for e in xs if e["why"] == w) for w in ("target", "stop", "time")}
            out.append("  %s 나옴 %d: 평균 %+.3f%% · 합 %+.0f원 · 목표 %d / 손절 %d / 시간 %d" % (
                k, n, sum(e["pnl_pct"] for e in xs) / n, sum(e["pnl_krw"] for e in xs), why["target"], why["stop"], why["time"]))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="호가 점수 소액 시범의 실행기(그림자 · 실주문은 OB_PILOT_MODE=LIVE)")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--reset-halt", action="store_true")
    ap.add_argument("--forget-live", default="")
    ap.add_argument("--got", type=float, default=None)
    ap.add_argument("--max-polls", type=int, default=0)
    ap.add_argument("--markets", default="")
    a = ap.parse_args(argv)
    mode = os.environ.get("OB_PILOT_MODE", "SHADOW").strip().upper()
    if mode not in ("SHADOW", "LIVE"):
        print("[ob_pilot] OB_PILOT_MODE=%s — SHADOW 또는 LIVE 만 안다. 아무것도 하지 않고 끝낸다." % mode, flush=True)
        return 2
    state_dir = os.path.expanduser(os.environ.get("OB_PILOT_STATE_DIR", "~/ob_pilot_state"))
    cfg_path = os.path.expanduser(os.environ.get("OB_PILOT_CONFIG", os.path.join(state_dir, "score.json")))
    os.makedirs(state_dir, exist_ok=True)
    state_paths = {b: os.path.join(state_dir, STATE_FMT % b) for b in BOOKS}
    ledger_paths = {b: os.path.join(state_dir, LEDGER_FMT % b) for b in BOOKS}
    states = {}
    for b in BOOKS:
        states[b] = new_state()
        if os.path.exists(state_paths[b]):
            with open(state_paths[b], encoding="utf-8") as f:
                states[b] = json.load(f)
    live_exists = os.path.exists(os.path.join(state_dir, "state_live.json"))
    if a.status:
        for b in BOOKS:
            print(summarize(ledger_paths[b], states[b], b))
        if live_exists:
            import ob_live
            print(ob_live.summary(state_dir))
        return 0
    cfg = {}
    if os.path.exists(cfg_path):
        with open(cfg_path, encoding="utf-8") as f:
            cfg = json.load(f)
    try:
        params = check_config(cfg)
    except ValueError as e:
        print("[ob_pilot] 설정이 틀렸다: %s — 아무것도 하지 않고 끝낸다." % e, flush=True)
        return 2
    if mode == "LIVE" and not cfg.get("markets") and not (a.reset_halt or a.forget_live):
        print("[ob_pilot] LIVE 인데 점수 설정(%s 의 markets)이 없다 — 신호가 없으니 실주문을 하지 않는다. 끝낸다." % cfg_path, flush=True)
        return 2
    lock = open(os.path.join(state_dir, "lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("[ob_pilot] 같은 상태 폴더로 이미 돌고 있다. 끝낸다.", flush=True)
        return 2
    try:
        if a.reset_halt:
            for b in BOOKS:
                states[b]["halted"], states[b]["cum_base"] = False, states[b]["cum_pnl"]
                save_json(state_paths[b], states[b])
                print("[ob_pilot] 그림자 %s 멈춤을 풀었다(누적 손익 %+.0f원은 그대로)." % (b, states[b]["cum_pnl"]), flush=True)
            if live_exists:
                import ob_live
                print("[ob_pilot] 실주문 멈춤을 풀었다. 지금까지 %+.0f원, 여기서 %d원 더 잃으면 다시 멈춘다." % (ob_live.reset_halt(state_dir), params["loss_cap_krw"]), flush=True)
            return 0
        if a.forget_live:
            import ob_live
            try:
                row = ob_live.forget(state_dir, a.forget_live, a.got)
            except ValueError as e:
                print("[ob_pilot] %s. 아무것도 바꾸지 않았다." % e, flush=True)
                return 2
            if row is None:
                print("[ob_pilot] %s 는 실주문 장부에 없다." % a.forget_live, flush=True)
                return 2
            print("[ob_pilot] %s 실주문 장부에서 뺐다(주문은 내지 않았다). 손익 %+.0f원을 누적에 더했다. 같은 정리를 다시 치지 않는다." % (a.forget_live, row["pnl_krw"]), flush=True)
            return 0
        trader = None
        if mode == "LIVE":
            import ob_live
            trader, why = ob_live.make_trader(params, state_dir, version=cfg.get("version", ""))
            if trader is None:
                print("[ob_pilot] 실주문을 시작하지 못한다: %s — 끝낸다." % why, flush=True)
                return 2
        markets = [m.strip() for m in a.markets.split(",") if m.strip()] or list(MARKETS)
        more = set(cfg.get("markets") or {}).union(*[set(s["open"]) | set(s["pending"]) for s in states.values()])
        if trader:                                                       # 목록에서 빠진 종목이라도 들고 있으면 끝까지 읽어 판다
            more |= set(trader.s["pos"]) | {o["m"] for o in trader.unresolved().values()}
        markets += sorted(more - set(markets))
        scored = [m for m in markets if m in (cfg.get("markets") or {})]
        pilots = {b: Pilot(params, cfg.get("markets"), markets, states[b], version=cfg.get("version", ""), style=b) for b in BOOKS}
        lead = pilots[BOOKS[0]]                                          # 판단 줄 · 실주문에 넘길 신호는 이 장부에서(값은 두 장부가 같다)
        print("[ob_pilot] %s · 종목 %d (점수 설정 %d — 없는 종목은 값만 적는다) · %d초마다 · 한 번 %d원 · 동시 %d · 하루 %d번 · "
              "하루 손실 한도 %d원 · 누적 손실 한도 %d원 · 시험 자금 %d원 · 설정 %s" % (
                  "실주문(LIVE) + 그림자" if trader else "그림자(주문 없음)", len(markets), len(scored), params["poll_sec"], params["order_krw"], params["max_open"], params["max_entries_per_day"],
                  params["daily_loss_cap_krw"], params["loss_cap_krw"], params["budget_krw"], cfg.get("version", "없음")), flush=True)
        stop = {"now": False}
        old_handlers = {sg: signal.signal(sg, lambda *_: stop.update(now=True)) for sg in (signal.SIGTERM, signal.SIGINT)}
        n_poll = n_err = n_bad = 0
        last_beat = time.time()

        def trouble(what, e, now):
            """그림자 계산 · 기록이 탈 나도 돌기를 멈추지 않는다(멈추면 들고 있는 것을 팔 프로그램이 없다). 알림은 같은 탈에 여섯 시간에 한 번."""
            nonlocal n_bad
            n_bad += 1
            if n_bad <= 3 or n_bad % 60 == 0:
                text = "%s (%s, %d번째)" % (what, type(e).__name__, n_bad)
                if trader:
                    trader.alert("trouble_" + what, text, now, gap=6 * 3600)
                else:
                    print("[ob_pilot] " + text, flush=True)

        if trader:
            trader.startup(time.time())
        while not stop["now"]:
            t0 = time.time()
            try:
                quotes = fetch_quotes(markets)
            except Exception as e:                                           # 못 읽은 읽기는 건너뛴다(값은 끊김으로 처리된다)
                n_err += 1
                quotes = {}
                if n_err <= 3 or n_err % 60 == 0:
                    print("[ob_pilot] 시세를 못 읽음(%d번째): %s" % (n_err, type(e).__name__), flush=True)
            got = {}
            for b in BOOKS:
                try:
                    got[b] = pilots[b].on_poll(t0, quotes)
                except Exception as e:
                    trouble("신호 계산 오류 — 그동안 새로 사지 않는다. 들고 있는 것은 판다" if b == BOOKS[0] else "가상 매매(%s) 계산 오류 — 실주문은 그대로다" % b, e, t0)
            if BOOKS[0] in got:
                live, cands = lead.last_quotes, lead.last_cands if lead.decided else None
            else:                                                            # 신호는 못 내도, 읽은 호가로 들고 있는 것은 판다
                live, cands = top_of_book(quotes), None
            if trader:
                try:
                    line = trader.day_text() if trader.s["day"] not in ("", utc_day(t0)) else ""        # 날이 바뀌면(09:00 KST) 어제 하루 한 줄
                    trader.step(t0, live, cands)
                    if line:
                        trader.notify(line)
                    gone = lead.no_value(t0) if cands is not None and int(t0 // 60) % 30 == 0 else []   # 30분마다 한 번 본다
                    if gone:                                                                            # 조용히 눈이 멀지 않게(12/25: 알림 없이 11시간)
                        trader.alert(["no_value_" + m for m in gone], "호가 값을 %d분 넘게 못 내는 종목 %d개(%s) — 그동안 그 종목은 새로 사지 않는다" % (
                            NO_VALUE_SEC // 60, len(gone), " ".join(m.split("-", 1)[-1] for m in gone)), t0, gap=6 * 3600)
                except Exception as e:                                       # 한 번의 실패가 돌기를 멈추지 않는다(상태는 주문마다 저장됐다)
                    trader.alert("step", "실주문 처리 중 오류(%s) — 다음 읽기에 이어 간다" % type(e).__name__, t0)
            n_poll += 1
            try:                                                             # 기록은 주문 뒤에: 디스크가 차도 파는 것이 먼저다
                for b, (ev_b, rows_b) in got.items():
                    append_lines(ledger_paths[b], ev_b)
                    if ev_b or rows_b:
                        save_json(state_paths[b], pilots[b].s)
                    if b == BOOKS[0]:
                        append_lines(os.path.join(state_dir, "decisions_%s.jsonl" % utc_day(t0).replace("-", "")), rows_b)
                    for e in ev_b:
                        if e["ev"] in ("entry", "maker_fill", "exit", "halt", "day_halt"):
                            print("[ob_pilot] %s" % json.dumps(dict(e, book=b), ensure_ascii=False), flush=True)
                if t0 - last_beat >= 600:
                    prune_decisions(state_dir, t0, params["keep_days"])
            except OSError as e:
                trouble("기록을 적지 못했다 — 실주문은 그대로다", e, t0)
            if t0 - last_beat >= 600:
                last_beat = t0
                print("[ob_pilot] 읽기 %d · 못 읽음 %d · " % (n_poll, n_err) + " · ".join("%s 열린 것 %d · 걸어 둔 것 %d · 누적 %+.0f원%s" % (
                    b, len(pilots[b].s["open"]), len(pilots[b].s["pending"]), pilots[b].s["cum_pnl"], " · 멈춤" if pilots[b].s["halted"] else "") for b in BOOKS), flush=True)
            if a.max_polls and n_poll >= a.max_polls:
                break
            left = params["poll_sec"] - (time.time() - t0)
            while left > 0 and not stop["now"]:
                time.sleep(min(left, 0.5))
                left = params["poll_sec"] - (time.time() - t0)
        for b in BOOKS:
            save_json(state_paths[b], pilots[b].s)
        print("[ob_pilot] 끝. 읽기 %d · 못 읽음 %d" % (n_poll, n_err), flush=True)
        return 0
    finally:
        for sg, h in locals().get("old_handlers", {}).items():
            signal.signal(sg, h)
        lock.close()


if __name__ == "__main__":
    sys.exit(main())
