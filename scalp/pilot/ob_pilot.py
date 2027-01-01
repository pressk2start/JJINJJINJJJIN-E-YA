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
     설정에 fit 이 있으면 **직전까지** 이랬던 종목만 산다(사용자 12/26 "9시 기준으로 초기화되는 걸 고르는 게 아니라 직전 얼마동안 어떤 거래량 이런 걸 체크해야").
     목록을 미리 뽑아 두지 않는다. 원화 전 종목을 읽으면서 1분마다 다시 보고, 몇 종목이 되는지는 정해 두지 않는다(점수 설정이 있는 종목만 살 수 있다):
       value24   직전 24시간 거래대금(원)이 이 값 이상. 업비트가 주는 구르는 24시간의 합이라 09:00 에 0 으로 돌아가지 않는다.
       range     직전 hold_sec 의 고가 ÷ 저가 − 1 (%) 이 이 값 이상 — 목표나 손절까지 갈 만큼 움직이고 있나. 어느 쪽으로 움직였는지는 보지 않는다.
       spread30  직전 window_sec 의 호가 차이(%)의 가운데값이 이 값 이하 — 살 때마다 반드시 내는 비용이다.
     위의 '거래 많음' 과 호가 점수도 직전 30분의 값이다.
     surge_pct 를 켜면 **급등을 뒤늦게 타지 않는다**: 직전 한 시간 안에, 15분 사이에 그만큼(3%) 넘게 뛰었고 지금도 뛰기 전보다 그만큼 넘게 위인 종목은
       신호가 켜져도 새로 사지 않는다(사용자 12/27 "처음부터 사서 떨어질 확률을 낮춰야지", "급등하는 걸 뒤늦게 타는 건 나도 반대"). 천천히 오르는 종목은 얼마나
       올랐든 거르지 않는다("한 시간 전보다 2% 올랐다고 안 사는 건 아닌 것 같아" — 그렇게 만들었다가 켜기 전에 버렸다). 3% 안으로 내려왔어도 급등하던
       때의 신호 그대로면 사지 않는다: 한 번 꺼졌다가 새로 켜져야 산다. 그러지 않으면 +5 → +4 → +3 → +2.9% 로 떨어지는 도중에 산다(제3세션 12/27 이 찾았다).
       근거: 1년치 1분봉에서 15분 저점보다 3% 뛴 분에 사면 한 시간 뒤 −0.39 ± 0.12%, 6시간 뒤 −1.23 ± 0.31% 다(5% 는 −0.97 / −2.32, 2% 는 −0.21 / −0.64, 아무 때나
       −0.01 / −0.10. rise_path_1y). 많이 뛴 뒤일수록 나쁘다. 우리 신호로 잰 것은 아니다 — 그래서 거른 신호도 4시간씩 따라가 적고(ob_paths) 아침마다 견준다.
       직전 조건에 맞고 거래가 많은 때의 6% 가 급등한 뒤다(2026-12-27 까지 사흘, 개수만 셌다).
       다시 띄워도 잊지 않는다: 1분마다의 값과 거르고 있던 신호를 적어 두었다가(minutes_*.jsonl) 되읽는다(read_back · Pilot.recall). 처음에는 켜기 전의 급등을 몰랐다 —
       2026-12-27 밤 HOLO 가 1분에 7.6% 뛴 뒤 23:02 에 다시 켰고, 살 수 있게 된 첫 분(23:33)에 그것을 사서 −2.47% 에 팔았다. 그다음 판은 3분마다 적는 판단 줄에서
       되읽어, 급등 앞의 바닥이 그 사이에 있으면 놓쳤다(50 → 48 → 50원. 제3세션 12/28 이 찾았다). 이제 꺼지지 않고 돈 것과 똑같이 안다 — 꺼져 있던 동안의 값만 모른다.
       그 급등은 61분 전의 것이라, 신호가 그때부터 켜져 있던 것이 아니면 잊지 않았어도 샀다. 그래서 네 시간까지 기억하면 어떨지도 함께 재어 적는다(late4). **거르는 것은 한 시간 그대로다** —
       네 시간이면 막히는 때가 7% → 16% 로 는다(개수만 셌다). 늘릴지는 견준 뒤에 정한다(제3세션 12/28).
       끄더라도(0) SURGE_PCT 로 재어 표시는 한다(late) — 사든 거르든 ob_paths 가 그 표시로 갈라 견준다.
       직전 조건과 힘(아래)에는 넣지 않는다: 들고 있는 것을 파는 법은 그대로다.
     나오는 법: 매수 1호가가 들어간 값의 +target / −stop 에 닿거나 hold_sec 이 지나면 매수 1호가에 판다.
     수수료는 양쪽 fee(0.05%)씩. 닿았는지는 poll_sec 간격으로만 본다.
     fade_sec 을 켜면 +target 에서 파는 대신 **꼭대기를 따라가다 꺾이면 판다**(사용자 12/26 "올라가고 있다 꺾이면 팔고 … 꼭대기에서 최대한 팔도록",
     "가다가도 힘이 붙으면 놔둬야지 계속 체크해서"). 꼭대기 = 산 뒤의 최고 매수 1호가. 들어간 값보다 fade_min(0.2% = 양쪽 수수료 0.1% + 0.1%) 넘게 위이고 힘이 없을 때만:
       꼭대기에서 fade_gap(0.3%) 내려오면 판다. fade_sec(10분) 동안 새 고점이 없으면 내려오기 전에도 판다 — +(fade_min + fade_gap) 위에서만.
     힘 = 마지막 분의 판단에서 사는 신호가 켜져 있다. 지금 다시 골라도 살 종목이라, 팔면 곧바로 도로 사면서 왕복 비용만 낸다 — 그래서 둔다.
     급등한 뒤라 새로는 사지 않는 때에도 힘은 신호만으로 본다(오르는 것을 끝까지 따라가려는 것이다).
     1분마다 다시 본다. 값을 못 낸 분은 마지막으로 낸 값을 STRONG_SEC(5분)까지 이어 쓰고, 그 뒤에는 힘이 없는 것으로 본다. −stop 과 hold_sec 은 힘과 상관없이 그대로다.
     판 뒤에는 쉬지 않고 다음 신호에 바로 산다(사용자 12/26 "그냥 팔면 판 시점에서 알아서 다시").
     가짜 시장 12가지(2026-12-26, 하루 종일 사고파는 모형)로 미리 안 것, 그 전 규칙 → 이 규칙: 이기는 비율 76% → 72%, 이길 때 +0.37% → +0.59%, 한 번 평균 −0.23% → −0.20%.
     12/26 밤까지의 식으면 팔기(장부의 why 'fade', 이름표 '+fade')는 힘이 없을 때 10분 제자리거나 번 것의 절반을 돌려주면 팔았고, +target 에서는 늘 팔았다.
  5) 호가 차이가 max_spread_pct(0.5%)를 넘는 종목에는 들어가지 않는다(실주문과 같게 — CP · BARD 처럼 한 칸이 큰 종목이 걸린다).
  5') 한도(사용자 2026-12-18 '보수적으로 시작' — 첫 30건): 한 번 order_krw(1만 원), 한 종목에 하나, 동시에 max_open(1),
     UTC 하루 max_entries_per_day(10)번, 열린 금액의 합 ≤ budget_krw(10만 원).
     그날(UTC, 09:00 KST 에 바뀜) 손익이 −daily_loss_cap_krw(1천 원) 이하면 그날은 새로 들어가지 않고,
     누적 손익이 −loss_cap_krw(5천 원) 이하면 멈춘다(--reset-halt 로만 푼다). 열린 것은 어느 경우에도 끝까지 나온다.
     손실 한도 둘은 0 이면 없는 것이다. 지금은 없다 — 사용자 12/27 "한도 걍 없애자"(start_live.sh 가 0 으로 적는다). 하루 횟수도 200 까지로 넓혔다:
     사는 것을 막으려는 것이 아니라, 프로그램이 고장 나 끝없이 사고파는 것을 막는 값이다(12/26 밤 ~ 27 아침에 열한 시간 동안 36번이었다).
  6) 모든 들어감 · 걸기 · 나옴 줄에 설정 파일의 version 을 찍는다(ver). 바꾸기 전후의 성과를 버전으로 가른다.

설정 파일 (OB_PILOT_CONFIG, 기본 ~/ob_pilot_state/score.json — 저장소 밖. 녹화에서 낸 값이라 저장소에 올리지 않는다)
  {"version": "…", "depth_unit": "size" | "krw", "window_sec": 1800,
   "pilot": {"order_krw": 10000, …},                     ← 아래 DEFAULTS 의 이름으로 덮어쓴다(없어도 된다)
   "markets": {"KRW-SANC": {"bid_chg_q": […], "ask_chg_q": […], "share5_q": […],   ← 오름차순, 0 ~ 100 백분위를 고르게 나눈 값
                            "score_cuts": [아래 경계, 위 경계], "busy_cut": 거래대금 경계,
                            "hl": [[반시간 번호, 고가, 저가], …]}, …},             ← hl 은 없어도 된다. 막 켰을 때도 직전 hold_sec 의 움직임을 알게 한다
   "fit": {"value24": 1e9, "range": 3, "spread30": 0.25}, "made": "2026-12-28"}   ← 없어도 된다(직전 조건을 보지 않는다)
  종목마다의 '평소'(분위 표 · 경계)는 날마다 서버의 기록으로 새로 낸다(ob_ready.py baseline, 09:20 KST). 돌고 있는 동안 바뀌면 다시 띄우지 않고 읽어 바꾼다 —
  "pilot" 의 값(금액 · 한도 · 파는 법)은 다시 띄워야 바뀐다. 설정에서 빠진 종목은 새로 사지 않고, 들고 있으면 끝까지 규칙대로 판다.
  **고문에게 확인받을 것(이 파일의 가정):** 잔량은 수량인가 금액인가(depth_unit), 30분 변화는 두 시각의 비인가, 순위는 종목 안 백분위인가,
  판단은 1분마다인가. 다르면 여기와 설정의 꼴을 고친다.

파일 (OB_PILOT_STATE_DIR, 기본 ~/ob_pilot_state)
  state_shadow_taker.json · state_shadow_maker.json   장부마다 열린 가상 포지션, 걸어 둔 가상 주문, 누적 손익, 세는 값. 다시 띄우면 이어 간다.
  ledger_shadow_taker.jsonl · ledger_shadow_maker.jsonl  가상 매매의 사건(들어감 · 걸어 둠 · 체결 · 취소 · 나옴 · 멈춤) 한 줄씩.
  decisions_YYYYMMDD.jsonl 분마다 종목마다의 값 · 순위 · 점수 한 줄씩(녹화로 낸 값과 대어 보고, 종목마다의 평소를 내는 데 쓴다). keep_days 지난 파일은
                           지운다. 직전 조건에 맞지 않은 종목은 3분마다 값만 적는다. 업비트에 새로 들어온 종목도 바로 적기 시작한다.
                           평소를 내는 데 다 쓴 것은 날마다 눌러 둔다(ob_ready.pack — decisions_*.jsonl.gz, 60일).
  minutes_YYYYMMDD.jsonl   1분마다 모든 종목의 값(1호가의 가운데)과 거르고 있던 신호. 다시 띄웠을 때 급등을 알아보는 데만 쓴다. 어제 것까지만 둔다(하루 8MB 안팎).
  paths/                   (LIVE) 산 것과 사지 못한 신호마다 4시간의 경로와, 다르게 팔았으면 얼마였을지(ob_paths.py). 파는 판단에는 쓰지 않는다.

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
import gzip
import itertools
import json
import math
import os
import signal
import struct
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from array import array
from collections import deque

API = "https://api.upbit.com/v1"
MARKETS = ("KRW-PIEVERSE", "KRW-SANC", "KRW-EUL", "KRW-O", "KRW-CASHCAT", "KRW-VANA", "KRW-CP", "KRW-DOS", "KRW-BARD", "KRW-TRUMP")   # 작은 10종목(고문 판정 12/16 ② B)
DEFAULTS = {
    "order_krw": 10000,            # 한 번에 사는 금액(사용자 12/17)
    "max_open": 1,                 # 동시에 여는 수(걸어 둔 것 포함). 사용자 12/18: 첫 단계는 1
    "loss_cap_krw": 5000,          # 누적 손익이 −이 값 이하면 멈춘다. 0 = 없음. 사용자 12/18: 첫 단계는 5천 원
    "daily_loss_cap_krw": 1000,    # 그날(UTC) 손익이 −이 값 이하면 그날은 새로 들어가지 않는다. 0 = 없음. 사용자 12/18
    "budget_krw": 100000,          # 열린 것 · 걸어 둔 것의 금액 합의 상한(시험 자금). 사용자 12/18
    "max_entries_per_day": 10,     # UTC 하루의 들어가기 · 걸기 횟수. 사용자 12/18
    "target": 0.01, "stop": 0.01,  # 들어간 값 대비
    "hold_sec": 1800,              # 이 시간이 지나면 나온다
    "fade_sec": 0,                 # 꺾이면 팔기(맨 위 4): 새 고점이 이만큼 없으면 제자리로 본다. 0 이면 쓰지 않고 target 에서 판다
    "fade_min": 0.002,             # 그 규칙으로 파는 가장 작은 오름(들어간 값 대비, 수수료 빼기 전)
    "fade_gap": 0.003,             # 산 뒤의 꼭대기에서 이만큼 내려오면 꺾인 것으로 본다
    "maker_wait_sec": 60,          # 걸어 둔 주문을 기다리는 시간
    "fee": 0.0005,                 # 한쪽 수수료
    "max_spread_pct": 0.5,         # 호가 차이(%)가 이보다 크면 들어가지 않는다
    "surge_pct": 0,                # 15분 사이에 이만큼(%) 넘게 뛰고 아직 그 위에 있는 종목에는 한 시간 동안 새로 들어가지 않는다(맨 위 4). 0 = 보지 않는다
    "blind_ok": False,             # 실주문: 2026-12-24 ~ 2027-01-13 기존 10종목(급락 연구 검증 구간)에서도 사도 되나. 고문이 정한다(ob_live)
    "poll_sec": 5, "window_sec": 1800, "gap_tol_sec": 20,
    "depth_levels": 15, "top_levels": 5, "depth_unit": "size",
    "keep_days": 14,
}
MIN_ORDER_KRW = 5000               # 업비트 최소 주문 금액. −stop 뒤에도 이 위여야 팔 수 있다
TOL = 1e-9                         # 문턱 비교의 상대 여유: 1.1 × 1.01 = 1.1110000000000002 같은 소수 오차로 정확히 닿은 것을 놓치지 않게(연구의 #656 과 같은 고침)
HARD_MAX = {"order_krw": 10000, "max_open": 3, "budget_krw": 100000, "max_entries_per_day": 200}     # 설정 파일로도 넘을 수 없는 값. 넘기려면 코드를 고친다
WHY = {"target": "목표", "stop": "손절", "time": "시간", "turn": "꺾임", "fade": "식음"}                  # 나온 까닭(식음 = 12/26 밤까지의 규칙)
STRONG_SEC = 300                   # 값을 못 내도 이만큼은 앞의 판단(힘이 붙어 있다)을 이어 쓴다: 현재가를 한 번 못 읽은 것 때문에 팔지 않게
NO_VALUE_SEC = 1800                # 점수 종목의 값을 이만큼 넘게 못 내면 알린다(그동안 그 종목은 사지 않는다)
NO_FIT_SEC = 10800                 # 직전 조건에 맞는 종목이 이만큼 하나도 없으면 알린다
HALF = 1800                        # 고가 · 저가를 모아 두는 칸의 길이(초)
FUTURE_SEC = 3600                  # 마지막 체결 시각이 지금보다 이만큼(초) 넘게 앞날이면 깨져 온 것이다(서버 시계가 조금 늦은 것으로 매매가 멈추지 않게 넉넉히)
FIT = ("value24", "range", "spread30")   # 직전 조건의 이름(맨 위 4)
SURGE_SEC, AFTER_SEC = 900, 3600   # 급등 = 이만큼의 시간 안에 뛴 것. 시작한 지 이만큼까지는 뒤늦게 타는 것으로 본다(surge_pct)
LONG_SEC = 14400                   # 이만큼까지 기억하면 어떨지도 재어 둔다(late4 — 적기만 한다). 1분마다의 값을 이만큼 둔다
SURGE_PCT = 3.0                    # surge_pct 가 0 이어도 기록에는 이 값으로 표시한다
ROW_EVERY = 3                      # 직전 조건에 맞지 않은 종목의 값은 이만큼의 분마다 적는다(평소를 내는 데 쓴다. 전 종목을 1분마다 적으면 하루 90MB 다)
SAMPLE = struct.Struct("<8d?")     # 표본 하나. 실수 여덟 개를 따로 두면 전 종목에 25MB 를 더 쓴다(서버 메모리가 416MB 다)
GONE_SEC = 60                      # 업비트에 없는 종목으로 확인되면 이만큼은 다시 묻지 않는다
LIST_SEC = 3600                    # 원화 종목 목록을 이만큼마다 다시 받는다(새로 들어온 종목)
GONE = {}                          # {업비트에 없는 종목: 다시 물어볼 시각}
BOOKS = ("taker", "maker")         # 같은 신호를 두 장부에 함께 적는다: 매도 1호가에 바로 산 것 / 매수 1호가에 걸어 둔 것
STATE_FMT, LEDGER_FMT = "state_shadow_%s.json", "ledger_shadow_%s.jsonl"
MINUTES_FMT, ROWS_FMT = "minutes_%s.jsonl", "decisions_%s.jsonl"             # %s = UTC 날(20261228)


# ---------------------------------------------------------------- 값
def number(v):
    """업비트가 준 값 → 0 이상의 수. 빠졌거나(null) 수가 아니거나 음수 · NaN · Infinity 면 None."""
    try:
        v = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return v if 0 <= v < math.inf else None


def best_price(units):
    """호가 단 → (매수 1호가, 매도 1호가). 비었거나 값이 깨졌으면 None."""
    try:
        bb, ba = number(units[0]["bid_price"]), number(units[0]["ask_price"])
    except (IndexError, KeyError, TypeError):
        return None
    return None if bb is None or ba is None else (bb, ba)


def book_sums(units, levels, top, unit):
    """호가 단(가까운 순, 업비트 orderbook_units) → (매수 levels단 합, 매도 levels단 합, 매수 top단 합, 매도 top단 합, 매수 1호가, 매도 1호가).
    unit = 'size' 면 수량, 'krw' 면 가격 × 수량. 단이 levels 보다 적으면 있는 만큼만 더한다. 비었거나 그 단들의 값이 하나라도 깨졌으면 None."""
    try:
        rows = [(float(u["bid_price"]), float(u["bid_size"]), float(u["ask_price"]), float(u["ask_size"])) for u in units[:levels]]
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    if not rows or not all(0 <= bp < math.inf and 0 <= bs < math.inf and 0 <= ap < math.inf and 0 <= sz < math.inf for bp, bs, ap, sz in rows):
        return None
    w = (lambda p, s: p * s) if unit == "krw" else (lambda p, s: s)
    b, a = [w(r[0], r[1]) for r in rows], [w(r[2], r[3]) for r in rows]
    return (sum(b), sum(a), sum(b[:top]), sum(a[:top]), rows[0][0], rows[0][2])


class Series:
    """한 종목의 표본들: (시각, 매수 합, 매도 합, 매수 top 합, 매도 top 합, 매수 1호가, 매도 1호가, 누적 거래대금). keep_sec 만큼만 둔다.
    따로 직전 24시간 거래대금(업비트가 준 값), 반시간마다의 고가 · 저가(하루치), 1분마다의 값(네 시간치)을 둔다."""

    def __init__(self, keep_sec):
        self.keep = keep_sec
        self.q, self.t_last = deque(), None                              # q 에는 SAMPLE 로 눌러 담은 것을 둔다
        self.cumv = 0.0
        self.last_acc = None
        self.last_day = None
        self.value24, self.hl = None, {}                                 # hl = {반시간 번호: (고가, 저가)}
        self.mt, self.mv = array("d"), array("d")                        # 1분의 첫 읽기마다의 시각과 값(1호가의 가운데). 맨 앞 = 네 시간 전에 마지막으로 읽은 값

    def add(self, ts, sums, acc_value, trade_ts=None, px=None, value24=None):
        """acc_value = 현재가의 누적 거래대금(UTC 0시부터). None 이면 이번에는 못 읽은 것. trade_ts = 그 응답의 마지막 체결 시각(초).
        같은 날의 값이면 늘어난 만큼 더하고, 줄었으면 늦게 도착한 옛 응답으로 보고 버린다(제3세션 12/18: 같은 날 10,000,000 → 9,999,999 가
        9,999,999 의 거래로 세어졌다). 다음 날의 값이면 새 값 전체를 더한다(0시에 0 부터 다시 센다). 앞날의 값이 뒤늦게 오면 버린다.
        어느 날의 값인지는 읽은 시각이 아니라 **마지막 체결 시각**으로 정한다: 업비트는 0시가 지나도 새 체결이 나올 때까지 전날 합을 그대로 준다.
        읽은 시각으로 정했더니 0시 첫 읽기의 전날 합이 '오늘 값' 이 되고 진짜 오늘 값은 모두 '옛 응답' 으로 버려져, 오늘 합이 전날 합을 넘을 때까지
        그 종목을 사지 못했다(2026-12-25 DOS: 09:00 ~ 21:58 KST). 체결 시각이 없으면 읽은 시각을 쓴다.
        체결 시각이 앞날(FUTURE_SEC)이면 어느 날의 합인지 모르므로 이번에는 못 읽은 것으로 친다(제3세션 2027-01-01): 아주 큰 값이면 날짜를 못 내어 같은 읽기의 뒤쪽 종목까지
        멈췄고, 내일의 값이면 그날 합을 통째로 한 번 더 더한 뒤 진짜 값은 모두 '옛 응답' 으로 버렸다(다시 띄울 때까지 그 종목을 사지 못한다).
        표본마다 이번 읽기에서 거래대금을 새로 받았는지(fresh)를 적는다 — 30분 거래대금은 양 끝이 모두 새로 받은 값일 때만 낸다.
        px = 마지막 체결가, value24 = 직전 24시간 거래대금. 같은 시각의 표본이 이미 있으면 아무것도 하지 않는다(두 장부가 표본을 함께 쓴다)."""
        if self.t_last == ts:
            return
        self.t_last = ts
        self.mark(ts, (sums[4] + sums[5]) / 2.0)
        if value24 is not None:
            self.value24 = value24
        if px:
            k = int(ts // HALF)
            if k not in self.hl:
                for old in [i for i in self.hl if i < k - 86400 // HALF]:
                    del self.hl[old]
            self.seed([(k, px, px)])
        fresh = False
        if acc_value is not None and (trade_ts is None or trade_ts <= ts + FUTURE_SEC):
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
        self.q.append(SAMPLE.pack(ts, *sums, self.cumv, fresh))
        while SAMPLE.unpack(self.q[0])[0] < ts - self.keep:
            self.q.popleft()

    def mark(self, ts, mid):
        """1분에 하나씩 두는 값(급등을 알아보는 데 쓴다). 늘 시각 차례로 있다: 시계가 뒤로 갔으면 지금보다 뒤의 것은 버린다."""
        while self.mt and self.mt[-1] > ts:
            self.mt.pop()
            self.mv.pop()
        if not self.mt or ts // 60 != self.mt[-1] // 60:
            self.mt.append(ts)
            self.mv.append(mid)
            while len(self.mt) > 1 and self.mt[1] <= ts - LONG_SEC:
                del self.mt[0], self.mv[0]

    def rows(self):
        """표본들, 오래된 것부터."""
        return map(SAMPLE.unpack, self.q)

    def seed(self, hl):
        """반시간마다의 (번호, 고가, 저가)를 더한다."""
        for k, hi, lo in hl:
            was = self.hl.get(k, (hi, lo))
            self.hl[k] = (max(was[0], hi), min(was[1], lo))

    def swing(self, now, sec):
        """직전 sec 의 고가 ÷ 저가 − 1 (%). 반시간 칸으로 세므로 실제 길이는 sec ~ sec + 30분이다. 모르면 0."""
        xs = [v for k, v in self.hl.items() if k >= int(now // HALF) - int(sec // HALF)]
        return 100.0 * (max(x[0] for x in xs) / min(x[1] for x in xs) - 1) if xs else 0.0

    def rise(self):
        """지금이 한 시간 전보다 몇 % 위인가(1분마다의 값으로). 그때를 모르면 아는 것 가운데 가장 앞의 값보다. 기록에만 쓴다. 읽은 것이 없으면 None."""
        if not self.mt:
            return None
        return 100.0 * (self.mv[-1] / self.mv[max(0, bisect.bisect_right(self.mt, self.mt[-1] - AFTER_SEC) - 1)] - 1)

    def surge(self, sec=AFTER_SEC):
        """직전 sec(한 시간) 안에 시작된 급등 가운데 지금도 남아 있는 폭(%, 1분마다의 값으로): 앞의 값마다 min(그 뒤 15분의 꼭대기, 지금) ÷ 그 값 − 1 을 내어 가장 큰 것.
        5% 뛰었다가 3% 내려왔으면 2% 가 남은 것이다. 천천히 오른 것은 얼마나 올랐든 15분어치만 센다. 읽은 것이 없으면 None."""
        if not self.mt:
            return None
        ts, vs, best = self.mt, self.mv, 0.0
        for i in range(bisect.bisect_left(ts, ts[-1] - sec), len(ts)):
            best = max(best, min(vs[-1], max(vs[i:bisect.bisect_right(ts, ts[i] + SURGE_SEC)])) / vs[i] - 1)
        return 100.0 * best

    def fits(self, now, window_sec, hold_sec, fit):
        """직전 조건(맨 위 4)에 맞나. fit 에 없는 조건은 보지 않고, 값을 아직 모르면 맞지 않는 것으로 본다."""
        if (self.value24 or 0.0) < fit.get("value24", 0.0) or self.swing(now, hold_sec) < fit.get("range", 0.0):
            return False
        if "spread30" not in fit:
            return True
        xs = sorted(r[6] / r[5] for r in self.rows() if r[0] >= now - window_sec)
        return bool(xs) and 100.0 * (xs[len(xs) // 2] - 1) <= fit["spread30"]

    def at_or_before(self, ts):
        """시각이 ts 이하인 표본 가운데 가장 늦은 것. 없으면 None."""
        got = None
        for row in self.rows():
            if row[0] <= ts:
                got = row
            else:
                break
        return got

    def features(self, now, window_sec, gap_tol_sec):
        """→ {'bid_chg', 'ask_chg', 'share5', 'value30', 'bb', 'ba', …} 또는 None(지금 표본이 낡았거나 window 전 표본이 없다)."""
        if not self.q:
            return None
        cur = SAMPLE.unpack(self.q[-1])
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
        if not all(len(x) == 3 and 0 < x[2] <= x[1] for x in mc.get("hl", ())):
            raise ValueError("%s 의 hl: [반시간 번호, 고가, 저가] 들" % m)
    for k, v in (cfg.get("fit") or {}).items():
        if k not in FIT or type(v) not in (int, float) or not 0 < v < math.inf:
            raise ValueError("fit 의 %s=%r: %s 가운데 하나이고 0 보다 큰 수여야 한다" % (k, v, " · ".join(FIT)))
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
            raise ValueError("%s=%s 는 넘을 수 없는 값 %s 보다 크다(넘기려면 코드를 고친다)" % (k, p[k], cap))
    if p["order_krw"] * (1 - p["stop"]) * (1 - 0.02) < MIN_ORDER_KRW:      # 손절 값에서 2% 더 밀려도 최소 주문 금액 위
        raise ValueError("order_krw 가 작다: 손절 뒤에 최소 주문 금액(%d원) 아래로 내려갈 수 있다" % MIN_ORDER_KRW)
    if p["fade_sec"] < 0 or not 2 * p["fee"] < p["fade_min"] <= 0.02 or not 0 < p["fade_gap"] <= 0.02:      # 0.3% 를 0.3 으로 적으면 꺾여도 팔지 않는다
        raise ValueError("fade_sec 은 0 이상, fade_min 은 양쪽 수수료(%g) ~ 0.02, fade_gap 은 0 ~ 0.02 여야 한다(비율이다: 0.3%% = 0.003)" % (2 * p["fee"]))
    if p["max_spread_pct"] <= 0:
        raise ValueError("max_spread_pct 는 0 보다 커야 한다")
    if p["surge_pct"] != 0 and not 1 <= p["surge_pct"] <= 100:             # 3% 를 0.03 으로 적으면 거의 아무것도 사지 않는다
        raise ValueError("surge_pct 는 0(보지 않는다) 또는 1 ~ 100 이어야 한다(%로 적는다: 3% = 3)")
    if p["daily_loss_cap_krw"] < 0 or p["loss_cap_krw"] < 0:
        raise ValueError("daily_loss_cap_krw · loss_cap_krw 는 0 이상이어야 한다(0 = 한도 없음)")
    if p["budget_krw"] < p["order_krw"]:
        raise ValueError("budget_krw 가 order_krw 보다 작다: 한 번도 들어갈 수 없다")
    if p["max_open"] < 1 or p["poll_sec"] <= 0 or p["window_sec"] <= 0:
        raise ValueError("max_open · poll_sec · window_sec 는 0 보다 커야 한다")
    return p


def exit_reason(bb, entry, held_sec, p, top=0.0, still_sec=0.0, strong=False):
    """매수 1호가 bb · 들어간 값 entry · 들고 있은 시간 → 'target' | 'stop' | 'time' | 'turn' | None. 문턱은 TOL 만큼 넉넉히 본다(정확히 닿은 것을 놓치지 않게).
    top = 산 뒤의 최고 매수 1호가, still_sec = 그 뒤로 새 고점이 없던 시간, strong = 사는 신호가 켜져 있다(꺾이면 팔기 — 맨 위 4)."""
    turn = p.get("fade_sec")
    if not turn and bb >= entry * (1 + p["target"]) * (1 - TOL):
        return "target"
    if bb <= entry * (1 - p["stop"]) * (1 + TOL):
        return "stop"
    if held_sec >= p["hold_sec"]:
        return "time"
    if turn and not strong and bb >= entry * (1 + p["fade_min"]) * (1 - TOL):
        gap = p.get("fade_gap", 0.003)
        if bb <= top * (1 - gap) * (1 + TOL) or (still_sec >= turn and bb >= entry * (1 + p["fade_min"] + gap) * (1 - TOL)):
            return "turn"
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

    def __init__(self, params, market_cfg, markets, state=None, version="", style=None, fit=None):
        """style = 'taker' | 'maker' 면 그 장부는 그 방식으로만 들어간다. None 이면 번갈아(예전 방식 — 검사용). fit = 직전 조건."""
        self.p = params
        self.style = style
        self.mcfg, self.fit = market_cfg or {}, fit or {}
        self.ver = str(version)
        self.last_quotes, self.last_cands, self.decided = {}, [], False     # 실주문(ob_live)에 넘기는 값: 이번 읽기의 1호가, 그 분의 신호
        self.broken = []                                                    # 이번 읽기에서 호가의 값이 깨져 온 종목(그 종목만 건너뛴다)
        self.last_skips = []                                                # 그 분의 신호 가운데 급등한 뒤라 거른 것(실주문에는 넘기지 않는다. 기록하는 ob_paths 만 본다)
        self.t_on, self.t_from = {}, {}                                     # {마지막으로 낸 값에서 사는 신호가 켜져 있던 종목: 켜진 것을 이번 읽기의 표본으로 본 마지막 시각}, {그 종목: 이어서 켜져 있는 것의 처음}
        self.late, self.late4 = {}, {}                                      # {지금 켜져 있는 신호가 급등한 뒤의 것인 종목: 'surge' 아직 그 위 · 'after' 내려왔지만 신호가 그때 그대로}. late4 = 네 시간까지 기억하면(적기만 한다)
        self.near, self.t_near = [], None                                   # 마지막 분에 직전 조건에 맞은 종목(점수 · 거래 많음은 빼고), 하나라도 있던 마지막 때
        self.s = state if state is not None else new_state()
        self.s.setdefault("day_pnl", 0.0)                                   # 옛 상태 파일(12/17)에는 없다
        self.s.setdefault("day_halted", "")
        self.s.setdefault("cum_base", 0.0)
        if params["loss_cap_krw"] == 0:                                     # 누적 한도를 없앴다 → 그 한도로 멈춰 있던 것을 푼다
            self.s["halted"] = False
        self.markets = list(markets)
        for m in sorted(set(self.s["open"]) | set(self.s["pending"])):       # 종목 목록이 바뀌어도 열린 것 · 걸어 둔 것은 끝까지 본다
            if m not in self.markets:
                self.markets.append(m)
        self.keep = params["window_sec"] + 4 * params["gap_tol_sec"] + 60
        self.series = {m: Series(self.keep) for m in self.markets}
        self.t_first, self.t_value = None, {}                               # 처음 읽은 때, 종목마다 마지막으로 값을 낸 때
        self.seed()

    def seed(self):
        for m, mc in self.mcfg.items():
            if m in self.series:
                self.series[m].seed(mc.get("hl", ()))

    def follow(self, markets, market_cfg, version, now, fit=None):
        """읽는 종목과 점수 설정을 돌면서 바꾼다. 남는 종목의 표본은 그대로 이어지고, 새 종목은 window_sec 뒤부터 값이 난다."""
        self.markets, self.mcfg, self.ver, self.fit = list(markets), market_cfg or {}, str(version), fit or {}
        for m in set(self.series) - set(self.markets):
            del self.series[m]
            self.t_value.pop(m, None)
        for m in self.markets:
            if m not in self.series:
                self.series[m] = Series(self.keep)
                self.t_value[m] = now + self.p["window_sec"]                # 그때까지 값이 없는 것은 탈이 아니다(no_value)
        self.seed()

    def fresh(self, now):
        """이번 읽기에서 새로 둔 1분의 값들과 지금의 표시 → 적어 둘 한 줄(read_back 이 되읽는다). 새로 둔 것이 없으면 None. 1분에 한 줄이고, 그 분의 첫 읽기에 빠진 종목이 있었으면 한 줄 더."""
        mids = {m: s.mv[-1] for m, s in self.series.items() if s.mt and s.mt[-1] == now}
        return {"t": now, "mid": mids, "late": self.late, "late4": self.late4} if mids else None

    def recall(self, lines, now):
        """다시 띄웠다: 되읽은 것(read_back)으로 앞의 값과, 급등한 뒤라 거르고 있던 신호를 되찾는다 → 값을 되찾은 종목 수.
        거르고 있던 신호는 처음 값을 내는 때(30분 뒤)에도 켜져 있으면 그때의 것으로 본다. 그 사이에 꺼졌다 켜졌는지는 알 수 없어, 사지 않는 쪽으로 둔다. 한 시간이 지난 것은 잊는다."""
        last = {}
        for t, mids, late, late4 in lines:
            for m in mids if t <= now else ():
                if m in self.series:
                    self.series[m].mark(t, mids[m])
                    last[m] = t, late.get(m), late4.get(m)
        for m, (t, late, late4) in last.items():
            for tags, tag in ((self.late, late), (self.late4, late4)):
                if tag and t >= now - AFTER_SEC:
                    tags[m] = tag
        return len(last)

    def no_value(self, now):
        """점수 설정이 있는데 값을 NO_VALUE_SEC 넘게 못 낸 종목들(거래가 적어 어차피 사지 않을 것은 빼고). 막 켠 뒤 window_sec 은 원래 값이 없으니 그 뒤부터 센다."""
        if self.t_first is None:
            return []
        t0, least = self.t_first + self.p["window_sec"], self.fit.get("value24", 0.0)
        return [m for m in self.markets if m in self.mcfg and now - self.t_value.get(m, t0) > NO_VALUE_SEC
                and (self.series[m].value24 is None or self.series[m].value24 >= least)]

    def none_near(self, now):
        """직전 조건에 맞는 종목이 하나도 없은 지 몇 초인가(막 켠 뒤 window_sec 은 빼고)."""
        return 0.0 if self.t_first is None else now - max(self.t_near or 0.0, self.t_first + self.p["window_sec"])

    def strong(self, now):
        """힘이 붙어 있는(들고 있으면 놔둘) 종목들: 마지막으로 낸 값에서 사는 신호가 켜져 있었고, 그 값이 STRONG_SEC 보다 낡지 않았다."""
        return {m for m, t in self.t_on.items() if now - t <= STRONG_SEC}

    # 한 번의 읽기
    def on_poll(self, now, quotes):
        """quotes = {종목: {'units': 호가 단들, 'trade_price', 'trade_ts'(초), 'acc'(누적 거래대금)}} — 못 읽은 종목은 없어도 된다."""
        p, s, ev = self.p, self.s, []
        self.roll_day(now)
        if self.t_first is None:
            self.t_first = now
        live, self.broken = {}, []
        for m in self.markets:
            qt = quotes.get(m)
            if not (qt and qt.get("units")):
                continue
            best, sums = best_price(qt["units"]), book_sums(qt["units"], p["depth_levels"], p["top_levels"], p["depth_unit"])
            if sums is None:
                self.broken.append(m)
            if best is None or not 0 < best[0] < best[1]:
                continue
            live[m] = best + (qt.get("trade_price"), qt.get("trade_ts"))
            if sums is not None:                                         # 잔량이 깨졌으면 그 종목의 표본만 빠진다. 1호가를 읽었으니 들고 있는 것은 판다
                self.series[m].add(now, sums[:6], qt.get("acc"), qt.get("trade_ts"), qt.get("trade_price"), qt.get("value24"))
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
            if bb > pos.get("top", 0.0):
                pos["top"], pos["t_top"] = bb, now
            why = exit_reason(bb, pos["entry"], now - pos["t_in"], p, pos["top"], now - pos["t_top"], m in self.strong(now))
            if why is None:
                continue
            cost = pos["qty"] * pos["entry"] * (1 + p["fee"])
            pnl = pos["qty"] * bb * (1 - p["fee"]) - cost
            del s["open"][m]
            s["cum_pnl"] += pnl
            s["day_pnl"] += pnl
            s["stats"]["exits"] += 1
            ev.append({"ev": "exit", "m": m, "t": now, "style": pos["style"], "why": why, "px_in": pos["entry"], "px_out": bb, "top": pos["top"], "pnl_krw": round(pnl, 2),
                       "pnl_pct": round(100 * pnl / cost, 4), "hold_sec": round(now - pos["t_in"], 1), "sig": pos["sig"], "ver": pos.get("ver", "")})
            if self.over_day_cap() and s["day_halted"] != s["day"]:
                s["day_halted"] = s["day"]
                ev.append({"ev": "day_halt", "t": now, "day": s["day"], "day_pnl": round(s["day_pnl"], 2)})
            if not s["halted"] and 0 < p["loss_cap_krw"] <= s["cum_base"] - s["cum_pnl"]:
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

    def over_day_cap(self):
        """그날 손익이 한도에 닿았나. 한도 0 = 없음."""
        return 0 < self.p["daily_loss_cap_krw"] <= -self.s["day_pnl"]

    def can_hold_orders(self):
        """걸어 둔 주문을 그대로 둬도 되나 — 멈춤 · 그날 손실 한도에 닿지 않았을 때만."""
        return not (self.s["halted"] or self.over_day_cap())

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
        return not (s["halted"] or self.over_day_cap() or n_open >= p["max_open"]
                    or (n_open + 1) * p["order_krw"] > p["budget_krw"] or s["day_entries"] >= p["max_entries_per_day"])

    # 분마다의 판단
    def decide(self, now, live, ev):
        p, s = self.p, self.s
        self.roll_day(now)
        rows, cands, skips, self.near, known, every = [], [], [], [], False, int(now // 60) % ROW_EVERY == 0
        for m in self.markets:
            f = self.series[m].features(now, p["window_sec"], p["gap_tol_sec"])
            if f is None:
                continue
            self.t_value[m], known = now, True
            mc = self.mcfg.get(m)
            sc = score_of(f, mc) if mc else {}
            ok = bool(sc) and self.series[m].fits(now, p["window_sec"], p["hold_sec"], self.fit)
            if ok:
                self.near.append(m)
                self.t_near = now
            if ok and sc["busy"] and sc["tier"] == 2:
                self.t_from.setdefault(m, now)
                if self.series[m].t_last == now:                        # 이번 읽기에서 표본까지 받은 것만: 앞 표본의 신호로는 사지도 않고, 힘이 붙어 있다고 새로 치지도 않는다(제3세션 1/1: 꺾임 매도가 미뤄졌다)
                    self.t_on[m] = now
                    for tags, sec in ((self.late, AFTER_SEC), (self.late4, LONG_SEC)):
                        if self.series[m].surge(sec) + 100 * TOL >= (p["surge_pct"] or SURGE_PCT):
                            tags[m] = "surge"
                        elif m in tags:
                            tags[m] = "after"
                    (skips if p["surge_pct"] and m in self.late else cands).append((sc["score"], m, sc))
            else:                                                           # 신호가 꺼졌다 → 다음에 켜지는 것은 새 신호다
                for x in (self.t_on, self.t_from, self.late, self.late4):
                    x.pop(m, None)
            if ok or every:
                row = dict({"t": int(now), "m": m}, **{k: x[m] for k, x in (("late", self.late), ("late4", self.late4)) if m in x})
                row.update({k: float("%.7g" % f[k]) for k in ("bid_chg", "ask_chg", "share5", "value30", "bid_sum", "ask_sum")}, bb=f["bb"], ba=f["ba"])
                rows.append(dict(row, **sc) if ok else row)
        s["near"] = self.near if known else None                            # 탐지기(ob_probe)가 미리 읽어 둘 종목 · --status. None = 아직 값을 못 낸다(켠 뒤 30분)
        for xs in (cands, skips):
            xs.sort(key=lambda c: (-c[0], c[1]))                            # 점수 높은 순, 같으면 이름 순
        self.last_cands = [(m, sc) for _score, m, sc in cands]              # 실주문은 그림자의 열린 것과 상관없이 같은 신호를 받는다
        self.last_skips = [(m, sc) for _score, m, sc in skips]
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
    """눌러 담은 답(gzip)으로 받는다: 전 종목의 호가 · 현재가가 한 번에 1.1MB → 0.26MB."""
    req = urllib.request.Request(url, headers={"accept": "application/json", "accept-encoding": "gzip", "user-agent": "ob-pilot-shadow"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read()
        return json.loads(gzip.decompress(body) if r.headers.get("content-encoding") == "gzip" else body)


def krw_markets(get=http_json):
    """지금 업비트에서 원화로 사고파는 종목."""
    return sorted(x["market"] for x in get("%s/market/all" % API) if x["market"].startswith("KRW-"))


def fetch_quotes(markets, get=http_json):
    """공개 시세에서 호가와 현재가를 읽어 {종목: {'units', 'ts', 'trade_price', 'trade_ts', 'acc', 'value24'}}. 현재가를 못 읽으면 호가만 준다.
    ts = 업비트가 그 호가에 적어 준 때(1/1000초). 받은 그대로 넘기고, 산 뒤의 기록(ob_paths)만 읽는다.
    한 종목의 값이 깨져 와도(제3세션 12/31) 다른 종목은 그대로 읽는다: 깨진 현재가 · 거래대금은 못 읽은 것(None)으로 두고, 깨진 호가는 book_sums · best_price 가 거른다.
    업비트는 없는 종목이 하나라도 끼면 요청 전체를 404 로 답한다(2026-12-26 확인). 거래가 끝난 종목 하나 때문에 나머지를 못 사고 못 팔지 않게,
    404 면 지금 있는 종목만 추려 다시 묻는다."""
    ask = [m for m in markets if GONE.get(m, 0) <= time.time()]
    if not ask:
        return {}
    try:
        books = get("%s/orderbook?markets=%s" % (API, urllib.parse.quote(",".join(ask), safe=",-")))
    except urllib.error.HTTPError as e:
        there = set(krw_markets(get)) if e.code == 404 else ()
        left = [m for m in ask if m in there]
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
        if isinstance(ob, dict) and ob.get("market"):
            out[ob["market"]] = {"units": ob.get("orderbook_units") or [], "ts": ob.get("timestamp"), "trade_price": None, "trade_ts": None, "acc": None, "value24": None}
    if books and not out:                                                # 답이 통째로 이상하다: 못 읽은 것이다
        raise ValueError("호가 답에 종목이 없다")
    try:
        for tk in get("%s/ticker?markets=%s" % (API, qs)):
            if isinstance(tk, dict) and tk.get("market") in out:
                ts = number(tk.get("trade_timestamp"))
                out[tk["market"]].update({"trade_price": number(tk.get("trade_price")) or None, "trade_ts": ts / 1000.0 if ts else None,
                                          "acc": number(tk.get("acc_trade_price")), "value24": number(tk.get("acc_trade_price_24h"))})
    except Exception:                                                    # 호가만으로도 표본은 쌓는다(거래대금은 다음 읽기가 따라잡는다)
        pass
    return out


def top_of_book(quotes):
    """fetch_quotes 의 결과 → {종목: (매수 1호가, 매도 1호가)}. 호가가 비었거나 1호가가 깨진 종목은 뺀다."""
    out = {m: best_price(x.get("units")) for m, x in quotes.items()}
    return {m: best for m, best in out.items() if best and best[0] > 0}


def near_text(near):
    """직전 조건에 맞는 종목 → 글. 많으면 앞의 15개만 이름을 적는다."""
    return "지금 살 만한 종목 %d개%s" % (len(near), "(%s%s)" % (" ".join(m.split("-", 1)[-1] for m in near[:15]), " …" if len(near) > 15 else "") if near else "")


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


def lines_since(state_dir, fmt, now, sec):
    """날마다의 파일(fmt)에서 직전 sec 의 줄을 오래된 것부터 하나씩(서버의 메모리가 작다). 줄 앞의 시각({"t": 1798300800, …)만 보고 쓸 줄만 푼다. 깨진 줄은 건너뛴다."""
    for day in sorted({utc_day(now - sec), utc_day(now)}):
        path = os.path.join(state_dir, fmt % day.replace("-", ""))
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    if float(line[6:line.find(",")]) < now - sec:
                        continue
                    r = json.loads(line)
                    float(r["t"])
                except (ValueError, KeyError, TypeError):
                    continue
                yield r


def read_back(state_dir, now, sec=LONG_SEC):
    """직전 sec 의 1분마다의 값을 오래된 것부터 → (시각, {종목: 1호가의 가운데}, {종목: late}, {종목: late4}).
    1분마다 적은 것(minutes_*.jsonl)이 그만큼 앞까지 없으면 그보다 앞은 판단 줄(decisions_*.jsonl)에서 읽는다: 분마다 적지 않던 판(12/28 아침까지)에서 넘어올 때의 일이다.
    거기에는 직전 조건에 맞지 않은 종목이 3분마다만 있어, 급등 앞의 바닥을 놓칠 수 있다."""
    minutes = (r for r in lines_since(state_dir, MINUTES_FMT, now, sec) if isinstance(r.get("mid"), dict))
    first = next(minutes, None)
    if first is None or first["t"] > now - sec + 120:
        for r in lines_since(state_dir, ROWS_FMT, now, sec):
            try:
                if first is None or r["t"] < first["t"]:
                    m = r["m"]
                    yield float(r["t"]), {m: (r["bb"] + r["ba"]) / 2.0}, {m: r.get("late")}, {m: r.get("late4", r.get("late"))}      # late4 가 없던 때(12/27)의 줄은 late 로 안다
            except (KeyError, TypeError):
                continue
    for r in itertools.chain([first] if first else [], minutes):
        yield r["t"], r["mid"], r.get("late") or {}, r.get("late4") or {}


def prune(state_dir, now, keep_days):
    """오래된 파일을 지운다: 판단 줄은 keep_days 일, 1분마다의 값은 어제 것까지만 둔다."""
    for fmt, days in ((ROWS_FMT, keep_days), (MINUTES_FMT, 1)):
        head, cut = fmt.split("%s")[0], utc_day(now - days * 86400).replace("-", "")
        for fn in os.listdir(state_dir):
            if fn.startswith(head) and fn.endswith(".jsonl") and fn[len(head):len(head) + 8] < cut:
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
            out.append("  %s 나옴 %d: 평균 %+.3f%% · 합 %+.0f원 · %s" % (
                k, n, sum(e["pnl_pct"] for e in xs) / n, sum(e["pnl_krw"] for e in xs),
                " / ".join("%s %d" % (nm, sum(1 for e in xs if e["why"] == w)) for w, nm in WHY.items())))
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
        if states[BOOKS[0]].get("near") is not None:
            print("  마지막 판단 때 " + near_text(states[BOOKS[0]]["near"]))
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
                print("[ob_pilot] 실주문 멈춤을 풀었다. 지금까지 %+.0f원, %s." % (ob_live.reset_halt(state_dir), "여기서 %d원 더 잃으면 다시 멈춘다" % params["loss_cap_krw"] if params["loss_cap_krw"] else "손실 한도는 없다"), flush=True)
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

        def label():
            """장부에 남는 설정 이름. 사고파는 법이 다른 매매를 가를 수 있게 꺾이면 팔기 · 급등한 뒤 거르기를 켰으면 붙인다."""
            return str(cfg.get("version", "")) + ("+turn" if params["fade_sec"] else "") + ("+surge%g" % params["surge_pct"] if params["surge_pct"] else "")
        if mode == "LIVE":
            import ob_live
            trader, why = ob_live.make_trader(params, state_dir, version=label())
            if trader is None:
                print("[ob_pilot] 실주문을 시작하지 못한다: %s — 끝낸다." % why, flush=True)
                return 2
        base = [m.strip() for m in a.markets.split(",") if m.strip()] or list(MARKETS)
        listed = []                                                      # 업비트의 원화 종목 전부. 직전 조건을 쓸 때만 받는다(refresh)

        def reading():
            """읽을 종목: 정해 둔 것 + 점수 설정의 것(직전 조건을 쓰면 원화 전 종목 — 거래가 끝난 종목은 여기서 빠진다)
            + 끝까지 볼 것(들고 있는 것 · 걸어 둔 것 · 결과 모르는 주문 · 꺾여서 판 뒤 견주는 것)."""
            first, more = listed or base, set() if listed else set(cfg.get("markets") or {})
            more = more.union(*[set(s["open"]) | set(s["pending"]) for s in states.values()])
            if trader:
                more |= set(trader.s["pos"]) | {o["m"] for o in trader.unresolved().values()} | {g["m"] for g in trader.s.get("ghosts", {}).values()}
            return first + sorted(more - set(first))
        markets = reading()
        scored = [m for m in markets if m in (cfg.get("markets") or {})]
        pilots = {b: Pilot(params, cfg.get("markets"), markets, states[b], version=label(), style=b, fit=cfg.get("fit")) for b in BOOKS}
        lead = pilots[BOOKS[0]]                                          # 판단 줄 · 실주문에 넘길 신호는 이 장부에서(값은 두 장부가 같다)
        for p in pilots.values():
            p.series = lead.series                                       # 같은 읽기의 표본이라 한 벌만 둔다(전 종목이면 메모리가 40MB 준다)
        print("[ob_pilot] %s · 종목 %s (점수 설정 %d — 없는 종목은 값만 적는다) · %d초마다 · 한 번 %d원 · 동시 %d · 하루 %d번 · "
              "하루 손실 한도 %d원 · 누적 손실 한도 %d원(0 = 없음) · 시험 자금 %d원 · 설정 %s" % (
                  "실주문(LIVE) + 그림자" if trader else "그림자(주문 없음)", "원화 전부" if cfg.get("fit") else len(markets), len(scored), params["poll_sec"], params["order_krw"], params["max_open"], params["max_entries_per_day"],
                  params["daily_loss_cap_krw"], params["loss_cap_krw"], params["budget_krw"], label() or "없음"), flush=True)
        stop = {"now": False}
        old_handlers = {sg: signal.signal(sg, lambda *_: stop.update(now=True)) for sg in (signal.SIGTERM, signal.SIGINT)}
        n_poll = n_err = n_bad = 0
        last_beat, t_list = time.time(), 0.0
        stamp = os.stat(cfg_path).st_mtime_ns if cfg.get("markets") else 0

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

        def follow(now):
            nonlocal markets
            markets = reading()
            for p in pilots.values():
                p.follow(markets, cfg.get("markets"), label(), now, cfg.get("fit"))

        def refresh(now):
            """읽는 종목을 돌면서 맞춘다. 점수 설정이 새로 놓였으면(날마다 09:20 KST, ob_ready.py baseline) 종목마다의 평소와 직전 조건을 바꾼다 —
            다시 띄우면 모든 종목이 30분 동안 값을 못 내기 때문이다. 금액 · 한도 · 파는 법은 다시 띄워야 바뀐다."""
            nonlocal listed, t_list, stamp
            at = os.stat(cfg_path).st_mtime_ns if cfg.get("markets") else stamp
            if at != stamp:
                stamp = at
                with open(cfg_path, encoding="utf-8") as f:
                    new = json.load(f)
                check_config(new)
                if not new.get("markets"):
                    raise ValueError("종목이 없다")
                was = set(cfg["markets"])
                for k in ("markets", "version", "fit", "made"):
                    cfg.pop(k, None)
                    if k in new:
                        cfg[k] = new[k]
                print("[ob_pilot] 종목마다의 평소 값을 새로 읽었다: %d종목(새로 %d · 빠짐 %d) · 설정 %s" % (
                    len(new["markets"]), len(set(new["markets"]) - was), len(was - set(new["markets"])), label()), flush=True)
                if trader:
                    trader.ver = label()
                follow(now)
            if cfg.get("fit") and now >= t_list:                             # 새로 들어온 종목 · 거래가 끝난 종목
                t_list = now + 60                                            # 못 받으면 1분 뒤에 다시
                got = krw_markets()
                if not got:
                    raise ValueError("빈 목록")
                listed, t_list = got, now + LIST_SEC
                follow(now)

        known = 0                                                        # 켜기 전의 값을 되찾은 종목 수
        try:
            known = lead.recall(read_back(state_dir, time.time()), time.time())
            for p in pilots.values():
                p.late, p.late4 = dict(lead.late), dict(lead.late4)
        except Exception as e:
            trouble("켜기 전의 값을 되읽지 못했다 — 그 전에 급등한 종목은 거르지 못한다", e, time.time())
        paths = None                                                     # 산 뒤 4시간의 기록(ob_paths). 파는 판단과 상관없고, 여기서 난 탈은 알리기만 한다
        if trader:
            try:
                import ob_paths
                paths = ob_paths.Recorder(state_dir)
            except Exception as e:
                trouble("산 뒤의 값을 따로 남기는 일을 시작하지 못했다 — 매매는 그대로다", e, time.time())
            trader.startup(time.time(), (" · 살 종목은 직전 거래로 그때그때(%d종목 가운데)" % len(cfg["markets"]) if cfg.get("fit") else "")
                           + (" · 15분에 %g%% 넘게 뛴 것은 뒤늦게 사지 않는다(%s)" % (params["surge_pct"], "켜기 전의 급등도 안다: %d종목" % known if known else "켜기 전의 급등은 모른다")
                              if params["surge_pct"] else ""))

        def compared(now):
            """아침 글에 붙일 '다르게 팔았으면'. 탈이 나도 아침 글은 간다."""
            try:
                return paths.day_text(now) if paths else ""
            except Exception as e:
                trouble("다르게 팔았으면 얼마였을지를 아침 글에 붙이지 못했다", e, now)
                return ""
        while not stop["now"]:
            t0 = time.time()
            try:
                refresh(t0)
            except Exception as e:
                trouble("종목 목록을 새로 읽지 못했다 — 쓰던 목록으로 이어 간다", e, t0)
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
            if trader and lead.broken:
                trader.alert("broken", "호가 값이 깨져 온 종목 %d개(%s%s) — 그동안 그 종목은 새로 사지 않는다. 들고 있는 것은 1호가가 읽히면 판다" % (
                    len(lead.broken), " ".join(m.split("-", 1)[-1] for m in lead.broken[:10]), " …" if len(lead.broken) > 10 else ""), t0, gap=6 * 3600)
            if trader:
                try:
                    line = trader.day_text() if trader.s["day"] not in ("", utc_day(t0)) else ""        # 날이 바뀌면(09:00 KST) 어제 하루 한 줄
                    trader.step(t0, live, cands, lead.strong(t0))
                    if line:
                        trader.notify(line + (" · " + near_text(lead.near) if cfg.get("fit") and lead.s.get("near") is not None else "") + trader.peaks_text(t0) + compared(t0))
                    look = cands is not None and int(t0 // 60) % 30 == 0                                # 30분마다 한 번 본다
                    gone = lead.no_value(t0) if look else []
                    if look and "made" in cfg and cfg["made"] < utc_day(t0 - 7200):                     # 날마다 새로 내는데 오늘 것이 두 시간이 지나도 없다
                        trader.alert("old_list", "종목마다의 평소 값을 오늘 새로 내지 못했다 — 전에 낸 것으로 이어 간다", t0, gap=12 * 3600)
                    if gone:                                                                            # 조용히 눈이 멀지 않게(12/25: 알림 없이 11시간)
                        trader.alert(["no_value_" + m for m in gone], "호가 값을 %d분 넘게 못 내는 종목 %d개(%s%s) — 그동안 그 종목은 새로 사지 않는다" % (
                            NO_VALUE_SEC // 60, len(gone), " ".join(m.split("-", 1)[-1] for m in gone[:10]), " …" if len(gone) > 10 else ""), t0, gap=6 * 3600)
                    elif look and lead.none_near(t0) > NO_FIT_SEC:
                        trader.alert("no_fit", "직전 조건(거래대금 · 움직임 · 호가 차이)에 맞는 종목이 %d시간 넘게 하나도 없다 — 그동안 새로 사지 않는다" % (NO_FIT_SEC // 3600), t0, gap=12 * 3600)
                except Exception as e:                                       # 한 번의 실패가 돌기를 멈추지 않는다(상태는 주문마다 저장됐다)
                    trader.alert("step", "실주문 처리 중 오류(%s) — 다음 읽기에 이어 간다" % type(e).__name__, t0)
            n_poll += 1
            try:                                                             # 기록은 주문 뒤에: 디스크가 차도 파는 것이 먼저다
                for b, (ev_b, rows_b) in got.items():
                    append_lines(ledger_paths[b], ev_b)
                    if ev_b or pilots[b].decided:
                        save_json(state_paths[b], pilots[b].s)
                    if b == BOOKS[0]:
                        day, line = utc_day(t0).replace("-", ""), lead.fresh(t0)
                        append_lines(os.path.join(state_dir, MINUTES_FMT % day), [line] if line else [])
                        append_lines(os.path.join(state_dir, ROWS_FMT % day), rows_b)
                    for e in ev_b:
                        if e["ev"] in ("entry", "maker_fill", "exit", "halt", "day_halt"):
                            print("[ob_pilot] %s" % json.dumps(dict(e, book=b), ensure_ascii=False), flush=True)
                if t0 - last_beat >= 600:
                    prune(state_dir, t0, params["keep_days"])
            except OSError as e:
                trouble("기록을 적지 못했다 — 실주문은 그대로다", e, t0)
            if paths:
                try:
                    paths.step(t0, lead, cands, trader.s["pos"], quotes)
                except Exception as e:
                    trouble("산 뒤의 값을 따로 남기지 못했다 — 매매는 그대로다", e, t0)
            if t0 - last_beat >= 600:
                last_beat = t0
                print("[ob_pilot] 읽기 %d · 못 읽음 %d · " % (n_poll, n_err) + " · ".join("%s 열린 것 %d · 걸어 둔 것 %d · 누적 %+.0f원%s" % (
                    b, len(pilots[b].s["open"]), len(pilots[b].s["pending"]), pilots[b].s["cum_pnl"], " · 멈춤" if pilots[b].s["halted"] else "") for b in BOOKS)
                      + (" · " + near_text(lead.near) if cfg.get("fit") and lead.s.get("near") is not None else ""), flush=True)
            if a.max_polls and n_poll >= a.max_polls:
                break
            left = params["poll_sec"] - (time.time() - t0)
            while left > 0 and not stop["now"]:
                time.sleep(min(left, 0.5))
                left = params["poll_sec"] - (time.time() - t0)
        for b in BOOKS:
            save_json(state_paths[b], pilots[b].s)
        if paths:
            try:
                paths.close()
            except Exception as e:
                trouble("산 뒤의 값을 마저 적지 못했다", e, time.time())
        print("[ob_pilot] 끝. 읽기 %d · 못 읽음 %d" % (n_poll, n_err), flush=True)
        return 0
    finally:
        for sg, h in locals().get("old_handlers", {}).items():
            signal.signal(sg, h)
        lock.close()


if __name__ == "__main__":
    sys.exit(main())
