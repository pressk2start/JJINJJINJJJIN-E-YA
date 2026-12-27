#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""ob_paths — 산 뒤 4시간을 통째로 남기고, 다르게 팔았으면 얼마였을지를 나란히 적는다.
**주문 코드가 없고, 사고파는 판단에 아무것도 돌려주지 않는다.** ob_pilot 이 읽기마다 주문을 다 낸 뒤에 부르고, 여기서 난 탈은 부르는 쪽이 잡아 알리기만 한다.

왜 있나 (사용자 2026-12-27 "기록만 하자 일단", "대신 제대로, 나중에 충분히 검토가 가능하게 다방면으로")
  이익은 얇게 끝나는데 손절은 −2% 까지 간다. +0.2% 밑에서 힘이 빠진 것을 더 일찍 정리하면 나을지 물었다. 가짜 시장으로는 가려지지 않았다 —
  손실 하나하나는 작아지지만 돌아올 것까지 팔아 합은 같거나 나빴다. 그래서 파는 법은 그대로 두고, 실제 값으로 견줄 것을 모은다.

무엇을 따라가나: 산 때부터 PATH_SEC(4시간 — 가장 오래 들고 있는 시간)까지. 판 뒤에도 끝까지 본다.
  buy     실제로 산 것 모두
  signal  사는 신호가 켜졌는데 사지 않은 것(자리가 없다 · 한도에 닿았다 …). 매도 1호가에 산 셈으로 친다. 산 셈 친 것이 '지금처럼' 팔린 뒤에도 켜져 있으면
          새로 시작한다(실제로도 팔고 나면 다시 산다). 들고 있는 동안의 신호는 어차피 사지 않을 것이라 세지 않는다.
  머리의 late = 그 신호가 급등한 뒤의 것인가(ob_pilot): "surge" 아직 3% 넘게 위 · "after" 내려왔지만 신호가 그때 그대로 · "" 아니다. skip = 그래서 사지 않고 걸렀다.
  late4 = 급등을 한 시간 대신 네 시간까지 기억하면 어떤가(거르는 데는 쓰지 않는다).

사는 쪽도 견준다 (사용자 2026-12-27 "처음부터 사서 떨어질 확률을 낮춰야지"): 살 때의 모습(SIDES)으로 갈라 두 물음에 따로 답한다 — '지금처럼' 판 한 번 평균,
  그리고 산 뒤 EARLY 분 안에 떨어진 비율(+0.5% 에 한 번도 못 가 보고 −1% 로 간 것). 가르는 값은 결과를 보기 전에 정했다(2026-12-27). **으뜸 비교는 첫 줄(급등한 뒤인가)
  하나뿐이다.** 나머지는 참고다: 여럿 가운데 하나는 우연으로도 좋아 보인다. '한 시간에 2% 오른 때' 는 거르지 않고 사는 것이다(사용자 "2% 올랐다고 안 사는 건 아닌 것 같아").
  한 번에 얼마가 아니라 모두 얼마가 되는지는 자리 셋에 차례대로 사 본다(lined): 거르지 않기 · 급등만 거르기 · 내려오는 중까지 거르기 · 네 시간까지 기억해 거르기. 거른 자리에 다른 것을
  사는 것까지 들어간다. 네 시간은 2026-12-27 밤 HOLO 를 급등한 지 61분 만에 산 일에서 나왔다(1년치 분봉에서 3% 뛴 뒤에 사면 한 시간 뒤 −0.39%, 여섯 시간 뒤 −1.23%). 막히는 때가
  곱절이 넘어 바로 켜지 않고 견준다. 급등한 뒤 계속 내려오는 중인가 같은 다른 가르기는 raw 의 past 로 나중에 해 볼 수 있다(제3세션 12/28).
  이 견주기의 틀(떨어진 때를 나눠 보기, 두 물음을 따로 판정하기, 양쪽 무리가 다 넉넉할 때만 말하기, 차례대로 사 보기)은 제3세션의 검토(12/27)를 따랐다.

견주는 파는 법(RULES)은 결과를 보기 전에 정했다(2026-12-27). 다른 것도 raw 로 나중에 돌려 볼 수 있지만, **으뜸 비교는 g8 대 now 하나뿐이다** —
  여럿을 늘어놓으면 그 가운데 하나는 우연으로도 좋아 보인다. 넷은 손실 쪽(힘 게이지 8 · 4, 나쁜 채 5분, −1% 이고 나쁨), 셋은 손절 폭, 셋은 이익 쪽, 둘은 견줄 기준이다.
  셋(f1 · low · never)은 같은 날 14시에 사용자가 물은 것이다: "0.1% 만 위여도 되지 않나", "왜 꼭대기에서 못 팔지", "−0.27% 가 꼭대기였는데 −2.18% 까지 두는 것도 이상하다".
  첫 결과가 나오기 전에 더했지만 그날 낮에 판 것을 보고 나온 생각이라, 이 셋은 12/28 부터 산 것으로만 센다(NEW).
  넷(h60 · turn · turn0 · arm)은 같은 날 저녁 사용자가 "꺾인다는 걸 감지하는 걸 얘기한 건데 단순히 0.3% 떨어지면 파는 게 맞나" 하고 물은 것이다. 역시 12/28 부터 산 것으로만 센다.
  지금 것은 5초마다 읽은 값이 한 번만 0.3% 낮아도 판다 — 살 만한 종목 열에 일곱은 호가 두세 칸이다. 제3세션의 검토 두 편(12/27)이 낸 방법을 지금 것과 나란히 적는다:
    h60    0.3% 넘게 내려온 채 60초 이어질 때만 판다. 0.6% 넘게 빠지면 바로. (HOLE 초 넘게 못 읽었으면 이어졌다고 치지 않고 다시 센다)
    turn   반등이 꼭대기를 못 넘고 저점을 깨면 판다(Eye). turn0 은 같은 것을 산 값 밑에서도 — 검토 글이 어느 쪽인지 적지 않아 둘 다.
    arm    지금 것은 +0.2% 위에서만 듣기 때문에, 그 밑으로 한꺼번에 빠지면 오히려 팔지 않는다. +0.5% 를 넘었던 것은 그때도 판다.
  가짜 시장에서는 h60 · turn · turn0 이 조금 나았고(한 번에 +0.01 ~ 0.02%p, 호가 칸이 클수록 더) 셋은 비슷했다. arm 은 그대로였다. 어느 것도 혼자서 비용(한 번 0.28% 안팎)을 넘지 못했다.
  하나(gone)는 12/28 새벽에 더했다. HOLO 가 산 뒤 한 번도 못 오르고 7분 만에 −2.47% 가 된 것을 보고 사용자가 "충분히 더 빨리 손절도 가능했을 텐데" 하고 물었고, 제3세션이
  "샀던 이유가 사라졌는데도 계속 들고 있는 구조" 라고 짚었다. 그 검토의 표(3분 동안 지켜본다 · 매수세가 살아 있으면 둔다 · −0.7% 밑이고 매수세가 약하고 저점이 낮아지면 나온다)를
  그대로 옮겼다: 산 지 WATCH 초가 지났고, 사는 신호가 꺼져 있고, 산 값에서 0.7% 넘게 내려온 채 산 뒤의 가장 낮은 값을 새로 쓰면 판다. 그날 02시부터 산 것으로만 센다.
  soft · never 도 같은 물음(이유가 사라졌으면 일찍 나올까)이라 아침 글에 셋을 함께 적는다(SOONER).
  가짜 시장 12가지로 미리 안 것(2026-12-28): 지는 폭은 −2.2% → −1.1 ~ −1.5% 로 줄지만 이기는 비율이 72% → 50 ~ 61% 로 떨어져, 한 번 평균은 셋 다 조금 나빴고(−0.02 ~ −0.05%p),
  팔고 다시 사는 비용까지 넣은 하루 합은 열두 가지 모두에서 나빴다. 가짜 시장은 신호가 꺼진 뒤 정말로 더 빠지는지를 모른다 — 그것을 실제 기록으로 본다.
  힘 게이지: 산 때 0. 1분마다 점수가 위 경계를 넘으면(사는 신호의 점수) 0 으로, 아니면 (아래 경계 − 점수) ÷ (위 경계 − 아래 경계) 만큼 움직인다(한 번에 +1 까지,
  0 밑으로는 안 간다). 호가가 나쁠수록 빨리 차고 좋아지면 준다. 값을 못 낸 분에는 그대로다. 차 있어도 +0.2% 위에서는 꺾이면 팔기에 맡긴다.

적는 것 (상태 폴더의 paths/ 한 곳. 이 폴더만 내려받으면 된다)
  raw/YYYYMMDD/<번호>.jsonl.gz   따라간 것 하나가 한 파일. 이것만으로 어떤 파는 법이든 처음부터 다시 돌려 볼 수 있다(--replay). 줄의 꼴:
      {"head": …}                산 값 · 산 때의 점수 · 직전 조건의 값 · 그때 시장
      {"past": [[초, 값], …]}    사기 전 네 시간의 1분마다의 값(1호가의 가운데. 초는 산 때부터라 −). 급등을 다르게 가르는 법을 나중에 해 보는 데 쓴다. 되읽은 앞은 3분마다일 수 있다
      [초, 매수 1호가, 매도 1호가, 매수 15단 합, 매도 15단 합, 매수 5단 합, 매도 5단 합, 앞 줄부터의 거래대금(못 읽었으면 null), 마지막 체결가]
                                 읽을 때마다(5초). 초는 산 때부터 센 것이라 사기 전은 −, 사기 30분 전부터 있다. 못 읽은 때는 줄이 없다.
      {"v": [초, 신호, 직전 조건, 30분 거래대금, 점수, 매수 순위, 매도 순위, 쏠림 순위], "mk": [BTC 값, 1분 변화, 30분 변화, 30분 동안 오른 종목의 %]}
                                 1분마다. 변화는 모든 종목의 가운데값(%). v 가 짧으면 그 분에 값을 못 낸 것이다.
      {"cuts": [아래 경계, 위 경계, 거래 많음 경계]}   그 종목의 경계가 바뀔 때마다 · {"sell": …} 실제로 판 줄(장부 그대로) · {"restart": 1} 프로그램을 다시 띄운 곳
  open/<번호>.jsonl              따라가는 중인 것. 다시 띄우면 이것을 처음부터 먹여 이어 간다 — 상태를 따로 두지 않는다.
  whatif.jsonl                   끝난 것마다 한 줄: 파는 법마다 [초, 까닭, 수수료 뺀 %], 꼭대기에서 얼마나 내려와 팔았고 판 뒤 4시간까지 얼마나 더 올랐나(far),
                                 실제로 판 것, 가장 높고 낮았던 때, 몇 분 뒤의 값, 몇 분 안에 가장 높고 낮았던 값(soon), 어디까지 내려갔다 돌아왔나.
  raw 는 KEEP_DAYS 지나면 지운다(남은 디스크가 MIN_FREE_MB 의 두 배 밑이면 30일). MIN_FREE_MB 밑이면 새로 만들지 않는다. whatif.jsonl 은 지우지 않는다.

  '더 낫다 · 더 나쁘다' 는 같은 날 산 것을 한 덩이로 세어(시장을 함께 탄다) MIN_DAYS 이상이고 MIN_EACH 번 이상이고, 차이가 오차의 WIDE 배를 넘을 때만 적는다.
  날마다 들여다보면 두 배쯤은 우연으로도 자주 넘기 때문에 세 배로 한다. 두 무리를 댈 때는 날 수도 번 수도 적은 쪽으로 본다.
  기존 10종목의 2026-12-24 ~ 2027-01-13 은 급락 연구의 검증 구간이라 적기만 하고, 1/14 까지는 표와 아침 줄에서 뺀다(몇 개를 뺐는지는 적는다).

쓰기
  python3 ob_paths.py                                       지금까지 모은 것의 표
  python3 ob_paths.py --dir 받은폴더 --replay               raw 를 처음부터 다시 돌린 표. 서버에서 말고, 내려받은 PC 에서 한다
  python3 ob_paths.py --dir 받은폴더 --rule gauge=6,stop=0.015 --rule wait=120     다른 파는 법도 함께(BASE 에서 다른 값만 적는다)
"""
import argparse
import datetime
import gzip
import json
import math
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ob_pilot as ob  # noqa: E402  (점수 · 파는 규칙을 그대로 불러 쓴다)

PATH_SEC = 14400                   # 산 뒤 따라가는 시간
LATE_SEC = 600                     # 그때까지 다 팔리지 않았거나 호가가 안 읽히면 이만큼 더 기다린다
MAX_OPEN = 100                     # 함께 따라가는 수가 이만큼이면 사지 않은 신호는 새로 시작하지 않는다(산 것은 늘 따라간다)
KEEP_DAYS, MIN_FREE_MB = 90, 1000  # 하나에 60KB 안팎, 하루 200 ~ 400개면 하루 20MB 안팎
MIN_DAYS, MIN_EACH, WIDE = 14, 30, 3                         # 차이가 있다고 말하려면(맨 위)
HOLE = ob.DEFAULTS["gap_tol_sec"]  # 읽기가 이보다 오래(초) 끊겼으면 이어진 것으로 치지 않는다
TELL_DAYS = 60                     # 아침 글은 이만큼의 것으로 센다(서버에서 다 들고 있지 않으려고)
FEE = ob.DEFAULTS["fee"]
MARKS = (1, 3, 5, 10, 20, 30, 60, 120, 180, 240)             # 산 뒤 몇 분의 값을 적나
SOON, EARLY = (1, 3, 5, 15, 30), 30                          # 산 뒤 몇 분 안에 가장 높고 낮았던 값을 적나. '처음부터 떨어졌다' 는 EARLY 분 안의 것만(사는 신호를 고른 길이다)
LEVELS = (-3, -2, -1.5, -1, -0.5, 0.5, 1, 2, 3, 5)           # 산 값에서 이만큼(%) 간 적이 있나
BASE = {"target": 0.02, "stop": 0.02, "hold_sec": PATH_SEC, "fade_sec": 600, "fade_min": 0.002, "fade_gap": 0.003}       # 2026-12-27 에 쓰는 파는 법(#681)
RULES = {                                                    # {이름: (읽을 이름, BASE 에서 다른 것)}
    "now": ("지금처럼", {}),
    "g8": ("힘이 다 빠지면(8)", {"gauge": 8}),
    "g4": ("힘이 다 빠지면(4)", {"gauge": 4}),
    "bad5": ("호가가 나쁜 채 5분이면", {"bad": 5}),
    "soft": ("−1% 이고 호가도 나쁘면", {"soft": 0.01}),
    "s10": ("손절 −1%", {"stop": 0.01}),
    "s15": ("손절 −1.5%", {"stop": 0.015}),
    "s30": ("손절 −3%", {"stop": 0.03}),
    "any": ("힘이 붙어 있어도 꺾이면", {"any": 1}),
    "w5": ("+0.5% 위에서 0.5% 꺾이면", {"fade_min": 0.005, "fade_gap": 0.005}),
    "w10": ("+1% 위에서 0.5% 꺾이면", {"fade_min": 0.01, "fade_gap": 0.005}),
    "f1": ("+0.1% 위에서 0.3% 꺾이면", {"fade_min": 0.001}),                 # 0.1% = 양쪽 수수료, 곧 본전
    "low": ("꺾이면 산 값 밑에서도", {"fade_min": -0.02}),                    # 10분째 제자리인 것도
    "never": ("한 번도 본전에 못 간 것은 −1% 에", {"never": 0.01}),
    "gone": ("신호가 꺼졌고 −0.7% 밑으로 더 내려가면", {"gone": 0.007}),
    "h60": ("0.3% 꺾인 채 1분 이어지면", {"wait": 60, "fast": 0.006}),
    "turn": ("반등에 실패하면", {"fail": 1, "wait": 60, "fast": 0.006}),
    "turn0": ("반등에 실패하면(산 값 밑에서도)", {"fail": 1, "wait": 60, "fast": 0.006, "arm": 0.005}),
    "arm": ("+0.5% 를 넘었던 것은 산 값 밑에서도 꺾이면", {"arm": 0.005}),
    "old": ("예전처럼 +2% 에", {"fade_sec": 0}),
    "hold": ("4시간 그냥 들고", {"fade_sec": 0, "target": 99.0, "stop": 0.99}),
}
MAIN = "g8"                                                  # 으뜸 비교: 이것 대 now
BEND = ("h60", "turn", "turn0", "arm")                       # 꺾임을 달리 보는 법. 아침 줄에는 '지금보다' 로만 적는다(세기 시작한 날이 달라 평균끼리 대면 안 된다)
SOONER = ("soft", "never", "gone")                           # 산 이유가 사라졌을 때 일찍 파는 법. 아침 줄에 BEND 와 같은 꼴로
SINCE = 1798383600                                           # 12/28 00:00 KST
NEW = dict(dict.fromkeys(("f1", "low", "never") + BEND, SINCE), gone=SINCE + 7200)       # 뒤에 더한 것은 이때부터 산 것으로만 센다
WATCH = 180                                                  # gone: 산 뒤 이만큼(초)은 지켜보기만 한다
MORE = ("gauge", "bad", "soft", "never", "gone", "any", "wait", "fast", "fail", "arm")       # BASE 에 없지만 --rule 로 적을 수 있는 이름
TELL = ("now", MAIN, "s10", "hold")                          # 아침 줄에 적는 것
SIDES = (                                                    # 살 때의 모습으로 가르기: (이런 것, 그 밖, 값, 경계). 값이 경계 이상이면 이런 것
    ("급등한 뒤의 신호", "그 밖의 신호", lambda r: {"": 0, "surge": 1, "after": 1}.get(r.get("late")), 1),      # 이 셋만 거른 것까지 센다. late 가 없는 것(이 판 전의 줄)은 뺀다
    ("그 가운데 아직 3% 넘게 위인 것", "그 밖의 신호", lambda r: {"": 0, "surge": 1}.get(r.get("late")), 1),
    ("그 가운데 내려왔지만 신호가 그때 그대로인 것", "그 밖의 신호", lambda r: {"": 0, "after": 1}.get(r.get("late")), 1),
    ("네 시간까지 기억하면 더 걸리는 것", "급등이 없던 신호", lambda r: None if r.get("late") != "" or r.get("late4") is None else float(bool(r["late4"])), 1),
    ("한 시간 전보다 2% 넘게 오른 때", "그 밖의 때", lambda r: r["at"].get("chg60"), 2.0),
    ("호가 차이가 0.15% 넘을 때", "0.15% 안일 때", lambda r: 100.0 * (r["ba"] / r["bb"] - 1) if r.get("bb") and r.get("ba") else None, 0.15),
    ("신호가 앞 1분에도 켜져 있었을 때", "막 켜졌을 때", lambda r: r["at"].get("on"), 30),      # 1분에 한 번 보지만 5초 간격으로 읽어 58초일 때도 있다
    ("직전 4시간의 위쪽 절반에서", "아래쪽 절반에서", lambda r: r["at"].get("place"), 0.5))


# ---------------------------------------------------------------- 계산(파일 · 네트워크 없음)
def step_of(px):
    """업비트 원화 호가 한 칸(2026-12-27 전 종목 호가창과 맞춰 봤다. USDT · USDC 만 다르고, 둘은 사지 않는다)."""
    for least, one in ((1e6, 1000), (5e5, 500), (1e5, 100), (5e4, 50), (1e4, 10), (5e3, 5), (100, 1)):
        if px >= least:
            return one
    return 10.0 ** (math.floor(math.log10(px)) - 2)


class Eye(object):
    """꺾임을 알아보는 눈. wait 이 있는 파는 법마다 하나씩 두고 읽을 때마다 보여 준다(see) → 지금 꺾여 있나. 힘과 +0.2% 바닥은 leave 가 본다.
    기다리기(h60): 꼭대기에서 fade_gap 넘게 내려온 채 wait 초가 지났다. 그 안으로 다시 올라오면 처음부터 센다.
    반등 실패(turn): 꼭대기 = 잇따른 세 번의 가운데값 가운데 가장 높았던 것(한 번 튄 값은 꼭대기가 아니다). 그것이 fade_min + fade_gap(+0.5%) 위일 때, fade_gap 넘게 그리고 두 칸 넘게
      내려오면 지켜본다. 꼭대기를 되찾으면 처음부터. 저점에서 한 칸이라도 올라왔다가 그 저점을 깨거나, wait 초 안에 꼭대기를 못 찾으면 꺾인 것이다.
    둘 다 fast 만큼(turn 은 두 칸 넘게도) 빠지면 기다리지 않는다. HOLE 초 넘게 못 읽었으면 그 사이를 모르므로 wait 은 지금부터 다시 센다(제3세션 12/27)."""

    def __init__(self, r, entry):
        self.r, self.least = r, entry * (1 + r["fade_min"] + r["fade_gap"]) * (1 - ob.TOL)
        self.last, self.top, self.t0, self.low, self.up = [], 0.0, None, 0.0, False      # t0 = 지켜보기 시작한 초, low = 그 뒤의 저점, up = 저점에서 올라온 적이 있다
        self.prev = None                                     # 앞에 읽은 초

    def see(self, sec, bb):
        r, fell = self.r, lambda gap: bb <= self.top * (1 - gap) * (1 + ob.TOL)      # noqa: E731
        blind, self.prev = self.prev is not None and sec - self.prev > HOLE, sec
        if blind:
            self.last, self.t0 = [], None if self.t0 is None else sec
        if not r.get("fail"):
            self.top = max(self.top, bb)
            self.t0 = None if not fell(r["fade_gap"]) else sec if self.t0 is None else self.t0
            return self.t0 is not None and (sec - self.t0 >= r["wait"] or fell(r["fast"]))
        self.last = (self.last + [bb])[-3:]
        if self.t0 is not None and bb >= self.top * (1 - ob.TOL):
            self.t0 = None
        if len(self.last) == 3:
            self.top = max(self.top, sorted(self.last)[1])
        two, broke = bb <= (self.top - 2 * step_of(bb)) * (1 + ob.TOL), False
        if self.t0 is None:
            if self.top < self.least or not two or not fell(r["fade_gap"]):
                return False
            self.t0, self.low, self.up = sec, bb, False
        elif bb < self.low:
            self.low, broke = bb, self.up
        elif bb > self.low:
            self.up = True
        return broke or sec - self.t0 >= r["wait"] or (two and fell(r["fast"]))


def leave(r, bb, entry, held, top, still, strong, g, bad, seen=None, lower=False):
    """파는 법 r 이면 지금 파나 → 까닭 또는 None. 손절 · 시간 · 꺾임은 실제로 쓰는 ob_pilot.exit_reason 그대로이고, 이익이 아닐 때 '힘이 빠졌다' 만 여기서 더한다.
    g = 힘 게이지, bad = 점수가 아래 경계 밑인 채로 이어진 분. never 는 산 뒤 한 번도 본전(산 값 + 양쪽 수수료)에 못 간 것에만 듣는다.
    seen = 눈(Eye)이 있는 파는 법에서 지금 꺾여 있나(None = 눈이 없다). arm 은 한 번 그만큼 올랐던 것이면 fade_min 밑에서도 꺾임으로 판다. lower = 산 뒤의 가장 낮은 값을 지금 새로 썼나(gone)."""
    strong = strong and not r.get("any")
    why = ob.exit_reason(bb, entry, held, r, top if seen is None else bb, still, strong)      # 눈이 있으면 꺾임은 눈이 정한다(꼭대기 = 지금이면 꺾임이 아니다)
    if why is None and not strong and (seen if seen is not None else "arm" in r and bb <= top * (1 - r["fade_gap"]) * (1 + ob.TOL)):
        if bb >= entry * (1 + r["fade_min"]) * (1 - ob.TOL) or top >= entry * (1 + r.get("arm", 1e9)) * (1 - ob.TOL):
            return "turn"
    if why is None and bb < entry * (1 + r["fade_min"]) * (1 - ob.TOL) and (
            g >= r.get("gauge", 1e9) or bad >= r.get("bad", 1e9) or (bad and bb <= entry * (1 - r.get("soft", 1.0)) * (1 + ob.TOL))
            or (not strong and top < entry * (1 + 2 * FEE) * (1 - ob.TOL) and bb <= entry * (1 - r.get("never", 1.0)) * (1 + ob.TOL))
            or (not strong and lower and held >= WATCH and bb <= entry * (1 - r.get("gone", 1.0)) * (1 + ob.TOL))):
        return "weak"
    return why


class Trace(object):
    """산 것 하나의 4시간. 적는 줄을 그대로 차례로 먹는다(feed) → 파는 법마다 언제 얼마에 팔렸을지가 나온다.
    적으면서 낸 결과와, 적어 둔 파일을 나중에 다시 먹여 낸 결과가 같다 — 그래서 다시 띄울 때도 파일만 다시 먹인다."""

    def __init__(self, head, rules=None):
        self.head, self.lines, self.raw = head, [], True     # lines = 아직 파일에 안 쓴 줄, raw = 파일에 적고 있나
        self.rules = {k: dict(BASE, **more) for k, (_name, more) in (rules or RULES).items() if head["t"] >= NEW.get(k, 0)}
        self.eyes = {k: Eye(r, head["entry"]) for k, r in self.rules.items() if r.get("wait")}
        self.cuts, self.g, self.bad, self.t_on = None, 0.0, 0, head.get("t_on")
        self.top, self.low, self.t_top, self.t_low = 0.0, 1e18, 0.0, 0.0
        self.last, self.hole, self.n, self.minutes, self.full = head["from"], 0.0, 0, 0, False
        self.out, self.far, self.marks, self.lv, self.k = {}, {}, {}, {}, 0      # far = {파는 법: [그때까지의 꼭대기, 판 뒤 가장 높았던 값, 판 값]}
        self.real, self.closed, self.cumv = None, False, None
        self.soon, self.j = {}, 0                            # {분: [그 안에 가장 높았던 값, 가장 낮았던 값](산 값에서 %)}

    def add(self, x):
        self.lines.append(json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n")
        self.feed(x)

    def feed(self, x):
        if isinstance(x, list):
            self.tick(x)
        elif "v" in x:
            self.minute(x["v"])
        elif "cuts" in x:
            self.cuts = x["cuts"]
        elif "sell" in x:
            self.sell(x["sell"])
        elif "restart" in x:
            self.t_on = None                                 # 다시 띄운 프로그램은 앞의 힘을 모른다(실제 매매도 그렇다)

    def net(self, bb):
        """매수 1호가 bb 에 팔면 낸 돈의 몇 %(양쪽 수수료를 뺀 값)."""
        return 100.0 * (bb * (1 - FEE) / self.head["paid"] - 1)

    def pct(self, px):
        """산 값에서 몇 % 위인가(수수료를 빼지 않은 값)."""
        return round(100.0 * (px / self.head["entry"] - 1), 4)

    def minute(self, v):
        if len(v) < 2:                                       # 그 분에 값을 못 냈다
            return
        self.minutes += 1
        self.t_on = v[0] if v[1] else None
        if len(v) > 4:
            (lo, hi), sc = self.cuts[:2], v[4]
            self.g = 0.0 if sc > hi else max(0.0, self.g + min(1.0, (lo - sc) / max(hi - lo, 1e-9)))
            self.bad = self.bad + 1 if sc <= lo else 0

    def tick(self, x):
        sec, bb, entry = x[0], x[1], self.head["entry"]
        if sec <= self.head["from"] or self.full:            # 사기 전의 것은 적어 두기만 한다
            return
        while self.j < len(SOON) and sec > 60 * SOON[self.j]:      # 지금 것을 넣기 전 = 그때까지의 것. 처음이나 그 언저리를 못 읽었으면 적지 않는다
            if self.n and max(self.head["from"], 60 * SOON[self.j] - self.last) <= HOLE:
                self.soon[str(SOON[self.j])] = [self.pct(self.top), self.pct(self.low)]
            self.j += 1
        self.hole, self.last, self.n = max(self.hole, sec - self.last), sec, self.n + 1
        lower = bb < self.low
        if bb > self.top:
            self.top, self.t_top = bb, sec
        if lower:
            self.low, self.t_low = bb, sec
        strong = self.t_on is not None and sec - self.t_on <= ob.STRONG_SEC
        for k, r in self.rules.items():
            if k in self.out:
                self.far[k][1] = max(self.far[k][1], bb)
                continue
            why = leave(r, bb, entry, sec, self.top, sec - self.t_top, strong, self.g, self.bad, self.eyes[k].see(sec, bb) if k in self.eyes else None, lower)
            if why:
                self.out[k], self.far[k] = [sec, why, round(self.net(bb), 4)], [self.top, bb, bb]
        up = round(100.0 * (bb / entry - 1), 4)
        for k in LEVELS:                                     # 거기까지 처음 간 때와, 그 뒤 4시간 안에 가장 좋았던(올랐던 것은 가장 나빴던) 값
            was = self.lv.get(str(k))
            if was:
                was[1] = max(was[1], up) if k < 0 else min(was[1], up)
            elif up <= k if k < 0 else up >= k:
                self.lv[str(k)] = [sec, up]
        while self.k < len(MARKS) and sec >= 60 * MARKS[self.k]:
            if sec - 60 * MARKS[self.k] <= 60:
                self.marks[str(MARKS[self.k])] = round(self.net(bb), 4)
            self.k += 1
        self.full = sec >= PATH_SEC

    def sell(self, e):
        """실제로 판 줄. 나눠 팔렸으면 더한다."""
        r = self.real or {"krw": 0.0, "cost": 0.0}
        r["krw"], r["cost"] = r["krw"] + e["pnl_krw"], r["cost"] + e["funds"] - e["fee"] - e["pnl_krw"]
        r.update(sec=round(e["t"] - self.head["t"], 2), why=e.get("why"), bb=e.get("bb"))
        self.real, self.closed = r, bool(e.get("closed", True))

    def row(self):
        """끝난 것의 한 줄."""
        out = {k: v for k, v in self.head.items() if k not in ("from", "t_on")}
        out.update(out=self.out, far={k: [round(100.0 * (at / top - 1), 4), round(100.0 * (after / at - 1), 4)] for k, (top, after, at) in self.far.items()},
                   best=[self.t_top, self.pct(self.top)] if self.n else None, worst=[self.t_low, self.pct(self.low)] if self.n else None,
                   marks=self.marks, soon=self.soon, lv=self.lv, n=self.n, minutes=self.minutes, hole=round(self.hole, 1), raw=self.raw)
        if self.head["kind"] == "buy":
            r = self.real
            out["real"] = {"sec": r["sec"], "why": r["why"], "net": round(100.0 * r["krw"] / r["cost"], 4), "krw": round(r["krw"], 2), "bb": r["bb"]} if r and self.closed else None
        return out


def load(path, rules=None):
    """적어 둔 파일 하나를 처음부터 먹인다 → Trace, 머리 줄이 없으면 None. 쓰다 만 줄은 건너뛴다."""
    tr = None
    with (gzip.open if path.endswith(".gz") else open)(path, "rt", encoding="utf-8") as f:
        for line in f:
            try:
                x = json.loads(line)
            except ValueError:
                continue
            if tr is not None:
                tr.feed(x)
            elif isinstance(x, dict) and "head" in x:
                tr = Trace(x["head"], rules)
            else:
                return None
    return tr


def back(s, ts, slack):
    """시각이 ts 이하인 표본 가운데 가장 늦은 것을 뒤에서부터 찾는다. slack 초보다 더 앞의 것뿐이면 None."""
    for raw in reversed(s.q):
        r = ob.SAMPLE.unpack(raw)
        if r[0] <= ts:
            return r if ts - r[0] <= slack else None
    return None


def middle(xs):
    return sorted(xs)[len(xs) // 2] if xs else None


# ---------------------------------------------------------------- 모으기
class Recorder(object):
    """읽기마다 step 을 한 번(주문 뒤에). 실제로 사고판 것은 실주문 장부에 새로 적힌 줄로 안다."""

    def __init__(self, state_dir):
        import ob_live as ol
        self.dir, self.ledger = os.path.join(state_dir, "paths"), os.path.join(state_dir, ol.LEDGER_NAME)
        self.blind = (ol.BLIND_MARKETS, ol.BLIND_FROM, ol.BLIND_UNTIL)
        self.at = os.path.getsize(self.ledger) if os.path.exists(self.ledger) else 0      # 켜기 전의 줄은 보지 않는다
        self.open, d = {}, os.path.join(self.dir, "open")    # {번호: Trace}
        self.todo = sorted(os.listdir(d)) if os.path.isdir(d) else []            # 앞 프로그램이 따라가던 것들. 읽는 것은 처음 부를 때부터 — 파는 일이 먼저다
        self.t_flush, self.seen = 0.0, (None, None)          # seen = (시각, 그때의 market)
        self.probe = os.path.expanduser(os.environ.get("OB_PROBE_DIR", "~/ob_probe_state"))      # 탐지기가 매매마다 적는 줄(1초마다 봤다면). 읽기만 한다

    def file(self, tr):
        return os.path.join(self.dir, "open", tr.head["id"] + ".jsonl")

    def step(self, now, lead, cands, held):
        """lead = 신호를 내는 ob_pilot.Pilot(보기만 한다), cands = 그 분의 신호 또는 None(판단하는 분이 아니다), held = 실주문의 들고 있는 것."""
        if self.todo:
            self.resume()
            if self.todo:                                    # 다 되살린 다음에 이어 간다(그동안 사고판 것은 장부에 남아 있다)
                return
        if cands is not None:                                # 실제 매매와 같은 차례: 그 분의 점수를 먼저, 그 다음에 지금 값
            self.minute(now, lead)
        for tr in self.open.values():
            s = lead.series.get(tr.head["m"])
            if s is not None and s.t_last == now:
                tr.add(self.sample(tr, ob.SAMPLE.unpack(s.q[-1]), lead.last_quotes.get(tr.head["m"])))
        if self.begin(now, lead, cands or (), held, lead.last_skips if cands is not None else ()) or now - self.t_flush >= 55:
            self.t_flush = now
            self.flush()
        self.finish(now)

    def news(self):
        """실주문 장부에 새로 적힌 줄들(다 적힌 줄까지만)."""
        size = os.path.getsize(self.ledger) if os.path.exists(self.ledger) else 0
        if size <= self.at:
            self.at = size
            return []
        with open(self.ledger, "rb") as f:
            f.seek(self.at)
            text = f.read(size - self.at)
        text = text[:text.rfind(b"\n") + 1]
        self.at += len(text)
        out = []
        for line in text.splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
        return [e for e in out if isinstance(e, dict)]

    def sold(self, e):
        mine = [tr for tr in self.open.values() if tr.head["kind"] == "buy" and tr.head["m"] == e.get("m") and not tr.closed]
        if not mine:
            return                                           # 이 기록을 켜기 전에 산 것
        tr = max(mine, key=lambda tr: tr.head["t"])
        if e["ev"] == "sell":
            tr.add({"sell": {k: e.get(k) for k in ("t", "id", "why", "bb", "avg", "funds", "fee", "pnl_krw", "closed", "late")}})
        else:                                                # 사람이 앱에서 정리한 것: 얼마에 팔렸는지 견줄 수 없다
            tr.closed = True

    def sample(self, tr, r, q):
        """표본(ob_pilot.SAMPLE) → 적는 줄."""
        dv = None
        if r[8]:
            dv, tr.cumv = 0 if tr.cumv is None else round(r[7] - tr.cumv), r[7]
        return [round(r[0] - tr.head["t"], 2), r[5], r[6]] + [float("%.5g" % v) for v in r[1:5]] + [dv, q[2] if q else None]

    def market(self, now, lead):
        """→ ([BTC 값, 모든 종목의 1분 · 30분 변화의 가운데값(%), 30분 동안 오른 종목의 %], {종목: 30분 변화 %}). 같은 읽기에서는 한 번만 센다."""
        if self.seen[0] == now:
            return self.seen[1]
        mid, slack = (lambda r: (r[5] + r[6]) / 2.0), lead.p["gap_tol_sec"]
        one, half, btc = [], {}, None
        for m, s in lead.series.items():
            if s.t_last != now or not s.q:
                continue
            cur, a, b = mid(ob.SAMPLE.unpack(s.q[-1])), back(s, now - 60 + 1, slack), s.at_or_before(now - lead.p["window_sec"])
            if m == "KRW-BTC":
                btc = cur
            if a:
                one.append(100.0 * (cur / mid(a) - 1))
            if b and now - lead.p["window_sec"] - b[0] <= slack:
                half[m] = 100.0 * (cur / mid(b) - 1)
        r4 = lambda x: None if x is None else round(x, 4)    # noqa: E731
        self.seen = now, ([btc, r4(middle(one)), r4(middle(half.values())), round(100.0 * sum(x > 0 for x in half.values()) / len(half), 1) if half else None], half)
        return self.seen[1]

    def minute(self, now, lead):
        if not self.open:
            return
        (mk, _), near, p, seen = self.market(now, lead), set(lead.near), lead.p, {}      # seen = {종목: (경계, 값들)}. 한 종목을 여럿 따라갈 수도 있어 한 번만 센다
        for tr in self.open.values():
            m = tr.head["m"]
            if m not in seen:
                s, mc, v, cuts = lead.series.get(m), lead.mcfg.get(m), [], None
                f = s.features(now, p["window_sec"], p["gap_tol_sec"]) if s is not None else None
                if f:
                    v = [int(lead.t_on.get(m) == now), int(m in near), round(f["value30"])]
                    if mc:
                        cuts, sc = list(mc["score_cuts"]) + [mc["busy_cut"]], ob.score_of(f, mc)
                        v += [round(sc[k], 5) for k in ("score", "r_bid", "r_ask", "r_share")]
                seen[m] = cuts, v
            cuts, v = seen[m]
            if cuts and cuts != tr.cuts:
                tr.add({"cuts": cuts})
            tr.add({"v": [round(now - tr.head["t"], 2)] + v, "mk": mk})

    def begin(self, now, lead, cands, held, skips):
        """장부에 새로 적힌 것(산 것 · 판 것)을 적힌 차례대로 옮기고, 사지 못한 신호와 거른 신호(skips)를 시작한다 → 새로 적힌 것이 있나."""
        rank, n, news = {m: i + 1 for i, (m, _sc) in enumerate(cands)}, len(self.open), self.news()
        for e in news:
            if e.get("ev") in ("sell", "forget"):
                self.sold(e)
            elif e.get("ev") == "buy" and e["id"] not in self.open:
                pos = held.get(e["m"]) or {}
                mine = pos.get("buy_id") == e["id"]
                self.start(now, lead, "buy", e["id"], e["m"], pos["t_in"] if mine else e["t"], e["avg"], (e["funds"] + e["fee"]) / e["qty"],
                           (e.get("bb"), e.get("ba")), e.get("sig"), (rank.get(e["m"]), len(cands)), pos.get("x") if mine else None)
        tag = lambda m: (m, lead.late.get(m, ""), m in lead.late4)      # noqa: E731
        busy = {(tr.head["m"], tr.head.get("late", ""), bool(tr.head.get("late4", tr.head.get("late")))) for tr in self.open.values() if "now" not in tr.out}      # 산 셈 치고 아직 들고 있는 것. 급등한 뒤의 것은 따로 센다
        for skip, sigs in ((0, cands), (1, skips)):
            for m, sc in sigs:
                bb, ba = lead.last_quotes[m][:2]
                if tag(m) not in busy and m not in held and len(self.open) < MAX_OPEN and (ba - bb) / ((ba + bb) / 2) <= lead.p["max_spread_pct"] / 100.0:
                    self.start(now, lead, "signal", "sig-%s-%s" % (time.strftime("%y%m%d%H%M%S", time.gmtime(now)), m.split("-", 1)[-1]), m, now, ba, ba * (1 + FEE),
                               (bb, ba), {k: round(sc[k], 4) for k in ("score", "r_bid", "r_ask", "r_share")}, (rank.get(m), len(cands)), None, skip, lead.p["max_open"] - len(held))
        return bool(news) or len(self.open) > n

    def start(self, now, lead, kind, oid, m, t_in, entry, paid, quote, sig, rank, x, skip=0, room=None):
        s, p, (mk, half) = lead.series[m], lead.p, self.market(now, lead)
        rows = list(s.rows())
        wide = middle([r[6] / r[5] for r in rows if r[0] >= now - p["window_sec"]])
        ends = [v for k, v in s.hl.items() if k >= int(now // ob.HALF) - int(p["hold_sec"] // ob.HALF)]
        hi, lo = (max(v[0] for v in ends), min(v[1] for v in ends)) if ends else (0.0, 0.0)
        rose, burst, burst4 = s.rise(), s.surge(), s.surge(ob.LONG_SEC)
        head = {"id": oid, "kind": kind, "m": m, "t": t_in, "from": round(now - t_in, 2), "entry": entry, "paid": paid, "bb": quote[0], "ba": quote[1], "ver": lead.ver, "sig": sig,
                "t_on": round(lead.t_on[m] - t_in, 2) if m in lead.t_on else None, "unit": p["depth_unit"], "x": x, "late": lead.late.get(m, ""), "late4": lead.late4.get(m, ""),
                "at": {"rank": rank[0], "signals": rank[1], "room": room,                                      # room = 사지 못한 신호: 그때 빈 자리가 몇이었나
                       "value24": s.value24, "range": round(s.swing(now, p["hold_sec"]), 3), "spread30": round(100.0 * (wide - 1), 4) if wide else None,
                       "place": round((rows[-1][5] - lo) / (hi - lo), 3) if hi > lo and rows else None,        # 직전 4시간의 가장 낮은 값 0 ~ 가장 높은 값 1
                       "chg30": round(half[m], 4) if m in half else None, "chg60": None if rose is None else round(rose, 4),
                       "surge": None if burst is None else round(burst, 4),                                   # 직전 한 시간 안에 15분 사이 뛴 폭 가운데 남아 있는 것(%)
                       "surge4": None if burst4 is None else round(burst4, 4),                                # 직전 네 시간으로 재면
                       "on": round(now - lead.t_from[m]) if m in lead.t_from else None,                        # 사는 신호가 끊기지 않고 켜져 있은 지 몇 초
                       "btc30": round(half["KRW-BTC"], 4) if "KRW-BTC" in half else None, "mk": mk}}
        if skip:
            head["skip"] = 1
        if m in self.blind[0] and self.blind[1] <= t_in < self.blind[2]:
            head["blind_until"] = self.blind[2]
        os.makedirs(os.path.join(self.dir, "open"), exist_ok=True)
        tr = self.open[oid] = Trace(head)
        tr.raw = shutil.disk_usage(self.dir).free >= MIN_FREE_MB * 1e6
        tr.lines.append(json.dumps({"head": head}, ensure_ascii=False) + "\n")
        tr.add({"past": [[round(t - t_in), float("%.7g" % v)] for t, v in zip(s.mt, s.mv)]})
        if m in lead.mcfg:
            tr.add({"cuts": list(lead.mcfg[m]["score_cuts"]) + [lead.mcfg[m]["busy_cut"]]})
        for r in rows:
            tr.add(self.sample(tr, r, lead.last_quotes.get(m) if r[0] == now else None))

    # ---------------------------------------------------------------- 파일
    def flush(self):
        """모아 둔 줄을 파일에. 못 쓴 것은 그 뒤로 파일에 적지 않는다(견주기는 이어 간다)."""
        bad = None
        for tr in self.open.values():
            text, tr.lines = "".join(tr.lines), []
            if text and tr.raw:
                try:
                    with open(self.file(tr), "a", encoding="utf-8") as f:
                        f.write(text)
                except OSError as e:
                    bad, tr.raw = e, False
        if bad:
            raise bad

    def resume(self):
        """다시 띄웠다: 따라가던 것들을 파일에서 되살린다. 한 번에 1초어치까지(파는 일을 오래 막지 않게). 읽지 못하는 파일은 그대로 두고 넘어간다."""
        t = time.perf_counter()
        while self.todo and time.perf_counter() - t < 1:
            tr = load(os.path.join(self.dir, "open", self.todo.pop(0)))
            if tr is not None:
                tr.lines.append("\n")                        # 앞 프로그램이 줄을 쓰다 만 채 꺼졌을 수 있다
                tr.add({"restart": 1})
                self.open[tr.head["id"]] = tr

    def finish(self, now):
        """다 본 것을 눌러 담고 한 줄로 적는다. 한 번에 하나만(눌러 담는 데 수십 ms 걸린다). 하다가 탈이 나면 open/ 에 남아 다음에 띄울 때 다시 한다."""
        for oid, tr in self.open.items():
            if now - tr.head["t"] >= PATH_SEC + LATE_SEC or (tr.full and (tr.closed or tr.head["kind"] != "buy")):
                self.flush()
                del self.open[oid]
                path, days = self.file(tr), os.path.join(self.dir, "raw")
                if os.path.exists(path):
                    day = os.path.join(days, ob.utc_day(tr.head["t"]).replace("-", ""))
                    os.makedirs(day, exist_ok=True)
                    to = os.path.join(day, os.path.basename(path) + ".gz")
                    with open(path, "rb") as f, gzip.open(to + ".tmp", "wb", 6) as z:
                        shutil.copyfileobj(f, z)
                    os.replace(to + ".tmp", to)
                ob.append_lines(os.path.join(self.dir, "whatif.jsonl"), [tr.row()])
                if os.path.exists(path):
                    os.remove(path)
                cut = ob.utc_day(now - 86400 * (KEEP_DAYS if shutil.disk_usage(self.dir).free >= 2 * MIN_FREE_MB * 1e6 else 30)).replace("-", "")
                for d in os.listdir(days) if os.path.isdir(days) else ():
                    if d.isdigit() and d < cut:
                        shutil.rmtree(os.path.join(days, d), ignore_errors=True)
                return

    def close(self):
        if self.open:
            self.flush()

    def day_text(self, now):
        """아침 알림에 붙이는 줄. 끝난 것이 없으면 빈 글."""
        since = now - TELL_DAYS * 86400
        return tell(*read_rows(self.dir, now, since, TELL + SOONER + BEND)) + quick_text(self.probe, now, since, self.blind)


# ---------------------------------------------------------------- 보기
def read_rows(folder, now, since=0, names=None):
    """whatif.jsonl → (줄들, 급락 연구의 검증 구간이라 아직 뺀 수). 같은 번호가 둘이면(적다가 꺼졌다 켜진 것) 뒤의 것.
    since = 이때부터 산 것만, names = 이 파는 법들의 결과만 들고 온다(서버의 아침 글)."""
    by, path = {}, os.path.join(folder, "whatif.jsonl")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                    if r["t"] >= since:
                        by[r["id"]] = r if names is None else {"kind": r["kind"], "t": r["t"], "blind_until": r.get("blind_until", 0), "skip": r.get("skip"), "late": r.get("late"), "late4": r.get("late4"), "early": early(r), "dip": dipped(r),
                                                               "out": {k: r["out"][k] for k in names if k in r["out"]}}
                except (ValueError, KeyError, TypeError):
                    continue
    return visible(by.values(), now)


def visible(rows, now):
    rows = sorted(rows, key=lambda r: r["t"])
    got = [r for r in rows if r.get("blind_until", 0) <= now]
    return got, len(rows) - len(got)


def error(ds, ts):
    """차이들의 (평균, 표준오차, 날 수). 같은 날(09:00 KST 부터) 산 것들은 시장을 함께 타므로 한 덩이로 센다 — 따로 세면 오차가 실제보다 작게 나온다."""
    mean, by = sum(ds) / len(ds), {}
    for d, t in zip(ds, ts):
        by.setdefault(int(t // 86400), []).append(d - mean)
    k = len(by)
    return mean, (k / (k - 1.0) * sum(sum(x) ** 2 for x in by.values())) ** 0.5 / len(ds) if k > 1 else None, k


def compare(rows, k):
    """→ (평균, 표준오차, 날 수, 쌍의 수): 파는 법 k − 지금처럼, 한 번에 몇 %p. 견줄 것이 없으면 None."""
    both = [r for r in rows if k in r["out"] and "now" in r["out"]]
    return error([r["out"][k][2] - r["out"]["now"][2] for r in both], [r["t"] for r in both]) + (len(both),) if both else None


def early(r, minutes=EARLY):
    """처음부터 떨어졌나: 산 값에서 +0.5% 에 한 번도 못 가 보고 −1% 로 갔다, 산 뒤 minutes 분 안에."""
    if "early" in r:
        return r["early"]
    down, up = r["lv"].get("-1"), r["lv"].get("0.5")
    return down is not None and down[0] <= 60 * minutes and (up is None or down[0] < up[0])


def dipped(r):
    """'지금처럼' 팔 때까지 들고 있는 동안 −1% 까지 내려갔나."""
    return r["dip"] if "dip" in r else "-1" in r["lv"] and "now" in r["out"] and r["lv"]["-1"][0] <= r["out"]["now"][0]


def net(r):
    return r["out"]["now"][2]


def fell(r):
    return 100.0 * early(r)


def apart(a, b, value):
    """서로 다른 두 무리의 평균 차이 a − b → compare 와 같은 꼴. value = net('지금처럼' 판 %) 또는 fell(떨어진 것 = 100). 한쪽이라도 없으면 None.
    같은 날 산 것은 한 덩이로 세고, 날 수와 번 수는 적은 쪽의 것이다. 한쪽이 몇 번뿐이면 그쪽은 흔들리지 않는 것처럼 보이므로(한 번이면 0)
    둘을 섞어 낸 흔들림보다 작게는 보지 않는다(제3세션 12/27: 1번 대 14번으로 '거르기를 잘했다' 가 나왔다)."""
    if not a or not b:
        return None
    by, means, every = {}, [], [value(r) for r in a + b]
    for rows, sign in ((a, 1.0), (b, -1.0)):
        means.append(average([value(r) for r in rows]))
        for r in rows:
            by[int(r["t"] // 86400)] = by.get(int(r["t"] // 86400), 0.0) + sign * (value(r) - means[-1]) / len(rows)
    k, mid = min(len({int(r["t"] // 86400) for r in rows}) for rows in (a, b)), average(every)
    least = sum((v - mid) ** 2 for v in every) / len(every) * (1.0 / len(a) + 1.0 / len(b))
    return means[0] - means[1], max(k / (k - 1.0) * sum(v * v for v in by.values()), least) ** 0.5 if k > 1 else None, k, min(len(a), len(b))


def spread(c, digits=3):
    """→ '+0.123%p(±0.456)'. ± = 우연으로도 나는 폭."""
    return "%+.*f%%p%s" % (digits, c[0], "(±%.*f)" % (digits, WIDE * c[1]) if c[1] is not None else "")


def sure(c):
    """차이가 있다고 말해도 되면 그 부호(1 · −1), 아직 모르면 0(맨 위의 MIN_DAYS · MIN_EACH · WIDE)."""
    mean, se, k, n = c
    return 0 if se is None or k < MIN_DAYS or n < MIN_EACH or abs(mean) <= WIDE * se else 1 if mean > 0 else -1


def verdict(c, up="더 낫다", down="더 나쁘다", digits=3):
    return "%s — %s" % (spread(c, digits), ("아직 모른다", up, down)[sure(c)])


def day_of(r):
    return datetime.datetime.fromtimestamp(r["t"] + 9 * 3600, datetime.timezone.utc).strftime("%m/%d")


def average(xs):
    return sum(xs) / len(xs) if xs else None


def split(rows):
    """→ (거르지 않은 것, 거른 것). 파는 법은 앞의 것으로만 견준다 — 사지 않을 것으로 파는 법을 고르지 않게."""
    return [r for r in rows if not r.get("skip")], [r for r in rows if r.get("skip")]


def tell(rows, hidden=0):
    """아침 글: 산 것들을 다르게 팔았으면, 그리고 사지 못한 신호까지 합친 으뜸 비교, 급등한 뒤의 신호는 어땠나. 끝난 것이 없으면 빈 글."""
    rows, aside = split(rows)
    mine, c = [r for r in rows if r["kind"] == "buy"], compare(rows, MAIN)
    out = []
    if mine:
        out.append("📒 산 것 %d번을 다르게 팔았으면(한 번 평균)%s" % (len(mine), " — 1/14 까지 빼 둔 것 %d" % hidden if hidden else ""))
        out += ["· %s: %+.2f%%" % (RULES[k][0].split("(")[0], average([r["out"][k][2] for r in mine if k in r["out"]])) for k in TELL if any(k in r["out"] for r in mine)]
        deep = [r for r in mine if dipped(r)]
        if deep:
            out.append("· −1%% 까지 내려간 %d번 가운데 돌아와 이익으로 끝난 것 %d번" % (len(deep), sum(net(r) > 0 for r in deep)))
    if c:
        out.append("%s%s'%s' 이 '%s' 보다 %s" % ("" if mine else "📒 ", "사지 못한 신호까지 %d번으로 보면 " % len(rows) if len(rows) > len(mine) else "", RULES[MAIN][0].split("(")[0],
                                             RULES["now"][0], verdict(c)))
    for title, names in (("산 이유가 사라졌을 때 일찍 팔면", SOONER), ("꺾임을 달리 보면", BEND)):
        same = [r for r in rows if all(k in r["out"] for k in names + ("now",))]      # 세기 시작한 때가 저마다 다르다 → 다 있는 것끼리만
        if same:
            out.append("%s 지금보다 한 번에(%s 부터 %d번, ± 는 우연으로도 나는 폭)" % (title, day_of(same[0]), len(same)))
            out += ["· %s: %s" % (RULES[k][0], spread(compare(same, k))) for k in names]
    known = [r for r in rows + aside if r.get("late") is not None and "now" in r["out"]]        # 표시를 적기 시작한 뒤의 것끼리 댄다
    late, rest = [r for r in known if r["late"]], [r for r in known if not r["late"]]
    look = lambda xs: (average([net(r) for r in xs]), average([fell(r) for r in xs]))      # noqa: E731
    if late:
        n = sum(bool(r.get("skip")) for r in late)
        out.append("%s급등한 뒤의 신호 %d번%s: 한 번 평균 %+.2f%% · %d분 안에 −1%% 로 떨어진 것 %.0f%%" % (
            "" if out else "📒 ", len(late), "(안 산 것 %d, 샀으면)" % n if n else "", look(late)[0], EARLY, look(late)[1]))
    if late and rest:
        out.append("· 그 밖의 신호 %d번: %+.2f%% · %.0f%% → 평균은 %s · 떨어질 확률은 %s" % ((len(rest),) + look(rest) + (
            ("아직 모른다", "급등한 뒤가 낫다", "급등한 뒤가 나쁘다")[sure(apart(late, rest, net))], ("아직 모른다", "급등한 뒤가 높다", "급등한 뒤가 낮다")[sure(apart(late, rest, fell))])))
        more = [r for r in rest if r.get("late4")]
        if more:
            out.append("· 그 가운데 급등을 4시간 기억했으면 걸렀을 것 %d번: %+.2f%% · %.0f%%" % ((len(more),) + look(more)))
    return "\n" + "\n".join(out) if out else ""


def quick_text(folder, now, since, blind):
    """아침 글: 같은 규칙을 1초마다 봤다면(탐지기 ob_probe 가 매매마다 적어 둔 quick). blind = 급락 연구의 (종목들, 처음, 끝). 적힌 것이 없으면 빈 글."""
    rows, path = [], os.path.join(folder, "probe.jsonl")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                    if r["t"] >= since and r.get("quick") and not (r["m"] in blind[0] and blind[1] <= r["t"] < blind[2] and now < blind[2]):
                        rows.append((r["quick"]["net"] - r["quick"]["slow"], r["t"]))
                except (ValueError, KeyError, TypeError):
                    continue
    return "\n들고 있는 것을 5초 대신 1초마다 봤으면 한 번에 %s (%d번)" % (verdict(error(*zip(*rows)) + (len(rows),)), len(rows)) if rows else ""


def table(rows, rules):
    lines = []
    for k, (name, _more) in rules.items():
        xs = [r["out"][k][2] for r in rows if k in r["out"]]
        if not xs:
            continue
        up, dn, c = [x for x in xs if x > 0], [x for x in xs if x <= 0], compare(rows, k)
        far = [r["far"][k] for r in rows if k in r.get("far", ())]           # 12/27 까지의 판이 적은 줄에는 없다(--replay 하면 나온다)
        lines.append("  %s%s: 평균 %+.3f%% · 이김 %.0f%% · 이길 때 %s · 질 때 %s(가장 나쁜 것 %+.2f%%)%s%s" % (
            name, "" if len(xs) == len(rows) else "(%d번만)" % len(xs), average(xs), 100.0 * len(up) / len(xs), "%+.2f%%" % average(up) if up else "-", "%+.2f%%" % average(dn) if dn else "-", min(xs),
            " · 꼭대기에서 %.2f%% 내려와 팔고 그 뒤 4시간까지 %+.2f%% 더 갔다" % (-average([x[0] for x in far]), average([x[1] for x in far])) if far else "",
            "" if k == "now" or not c else " · 지금보다 " + spread(c)))
    return lines


def sides(rows, aside):
    """살 때의 모습으로 갈라 본 줄들. 거른 것은 급등을 보는 셋에만 들어간다."""
    out = []
    for i, (name, other, value, edge) in enumerate(SIDES):
        both = ([], [])
        for r in rows + (aside if i < 3 else []):
            v = value(r) if "now" in r["out"] else None
            if v is not None:
                both[v < edge].append(r)
        if both[0] and both[1]:
            for text, xs in ((name, both[0]), (other, both[1])):
                n = sum(bool(r.get("skip")) for r in xs)
                out.append("  %s %d%s: 평균 %+.3f%% · 이김 %.0f%% · 떨어진 것 %.0f%%" % (text, len(xs), "(거른 것 %d)" % n if n else "", average([net(r) for r in xs]),
                                                                          100.0 * average([net(r) > 0 for r in xs]), average([fell(r) for r in xs])))
            out.append("    → 앞의 것이 평균 %s · 떨어진 비율 %s" % (verdict(apart(*both, net)), verdict(apart(*both, fell), "더 높다", "더 낮다", 0)))
    return ["■ 살 때의 모습으로 나눠 보면('%s' 팔았을 때. 떨어진 것 = %d분 안에, +0.5%% 에 못 가 보고 −1%% 로) — 으뜸은 첫 줄, 나머지는 참고" % (RULES["now"][0], EARLY)] + out if out else []


def soon_text(rows, aside):
    """산 뒤 몇 분 안에 어디까지 갔나. 적기 시작한 뒤의 것만."""
    out = []
    for name, xs in (("급등한 뒤의 신호", [r for r in rows + aside if r.get("late")]), ("그 밖의 신호", [r for r in rows if r.get("late") == ""])):
        part = [(k, [r for r in xs if str(k) in r.get("soon", ())]) for k in SOON]
        if any(ys for _k, ys in part):
            out.append("  %s %d: " % (name, len(xs)) + " · ".join("%d분 %+.2f/%+.2f%%(%.0f%%)" % (k, average([r["soon"][str(k)][0] for r in ys]), average([r["soon"][str(k)][1] for r in ys]),
                                                                                       100.0 * average([early(r, k) for r in ys])) for k, ys in part if ys))
    return ["■ 산 뒤 그때까지 가장 높았던 값/가장 낮았던 값의 평균(괄호는 +0.5% 에 못 가 보고 −1% 로 떨어진 것)"] + out if out else []


def lined(rows, ok, slots=3):
    """차례대로 산 셈: 자리가 비었고 그 종목을 들고 있지 않을 때만, 같은 분에는 점수 높은 것부터 → [(시각, 순이익 %)].
    신호가 켜진 처음만 적혀 있어, 자리가 나기를 기다렸다 산 것은 세지 못한다(견주는 것이 다 그렇다)."""
    got, held = [], {}
    for r in sorted(rows, key=lambda r: (int(r["t"] // 60), -((r.get("sig") or {}).get("score") or 0.0))):
        held = {m: t for m, t in held.items() if t > r["t"]}
        if ok(r) and r["m"] not in held and len(held) < slots:
            held[r["m"]] = r["t"] + r["out"]["now"][0]
            got.append((r["t"], net(r)))
    return got


def lines_text(rows, aside):
    """거르지 않기 · 급등만 거르기 · 내려오는 중까지 거르기 · 네 시간까지 기억해 거르기를 저마다 처음부터 끝까지 사 본 셈. 네 시간 표시가 없는 줄(12/28 새벽까지)은 한 시간 것으로 친다."""
    known, out, first = [r for r in rows + aside if r.get("late") is not None and "now" in r["out"]], [], None
    if not any(r["late"] or r.get("late4") for r in known):
        return []
    for name, ok in (("거르지 않기", lambda r: True), ("급등만 거르기(3% 안으로 내려오면 바로 산다)", lambda r: r["late"] != "surge"), ("내려오는 중까지 거르기", lambda r: not r["late"]),
                     ("네 시간까지 기억해 거르기", lambda r: not (r["late"] or r.get("late4")))):
        got, by = lined(known, ok), {int(r["t"] // 86400): 0.0 for r in known}
        for t, x in got:
            by[int(t // 86400)] += x
        first = first or by
        c = error([by[d] - first[d] for d in sorted(by)], [86400.0 * d for d in sorted(by)])
        out.append("  %s: %d번 · 한 번 %+.3f%% · 모두 %+.1f%%%s" % (name, len(got), average([x for _t, x in got]) or 0.0, sum(x for _t, x in got), "" if by is first else " · 거르지 않기보다 하루에 " + spread(c, 2)))
    return ["■ 자리 셋에 차례대로 샀다면('%s' 팔고, 같은 분에는 점수 높은 것부터. 거른 자리에 다른 것을 산 것까지)" % RULES["now"][0]] + out


def report(rows, hidden, rules=None):
    """모은 것 → 요약 글."""
    rules, (rows, aside) = rules or RULES, split(rows)
    mine = [r for r in rows if r["kind"] == "buy"]
    out = ["[파는 법 견주기] 끝난 것 %d (산 것 %d · 사지 못한 신호 %d)%s%s" % (len(rows), len(mine), len(rows) - len(mine), " · %s ~ %s" % (day_of(rows[0]), day_of(rows[-1])) if rows else "",
                                                                 " · 따로: 급등한 뒤라 거른 신호 %d" % len(aside) if aside else "")]
    if hidden:
        out.append("  급락 연구의 검증 구간이라 1/14 까지 빼 둔 것 %d" % hidden)
    if not rows:
        return "\n".join(out)
    done = [r for r in mine if r.get("real") and "now" in r["out"] and (r.get("x") or BASE) == BASE]
    if done:
        same = sum(1 for r in done if r["real"]["why"] == r["out"]["now"][1] and abs(r["real"]["sec"] - r["out"]["now"][0]) < 1)
        out.append("  적은 것이 맞나 — 실제로 판 때 · 까닭이 '%s' 과 같은 것 %d/%d · 실제 평균 %+.3f%%" % (RULES["now"][0], same, len(done), average([r["real"]["net"] for r in done])))
    for name, part in (("산 것 %d" % len(mine), mine), ("사지 못한 신호까지 %d" % len(rows), rows)):
        if part and (part is mine or len(rows) > len(mine)):
            out += ["■ %s — 수수료를 뺀 값, ± 는 우연으로도 나는 폭" % name] + table(part, rules)
    out.append("■ 으뜸 비교('%s' − '%s')를 나눠 보면" % (RULES[MAIN][0], RULES["now"][0]))
    half = len(rows) // 2
    for name, part in (("모두", rows), ("산 때 시장이 내리고 있던 것", [r for r in rows if (r["at"]["mk"][2] or 0) < 0]), ("산 때 시장이 오르고 있던 것", [r for r in rows if (r["at"]["mk"][2] or 0) > 0]),
                       ("앞 절반", rows[:half]), ("뒤 절반", rows[half:])):
        c = compare(part, MAIN)
        if c:
            out.append("  %s %d: %s" % (name, c[3], verdict(c)))
    if "now" in rules:
        out += sides(rows, aside) + lines_text(rows, aside) + soon_text(rows, aside)
    out.append("■ 4시간 동안 어디까지 갔나(산 값에서, 수수료 빼기 전)")
    out.append("  오른 쪽: " + " · ".join("+%g%% %.0f%%" % (k, 100.0 * sum(str(k) in r["lv"] for r in rows) / len(rows)) for k in LEVELS if k > 0))
    for k in LEVELS[::-1]:
        hit = [r["lv"][str(k)] for r in rows if str(k) in r["lv"]]
        if k < 0 and hit:
            out.append("  %g%% 까지 내려간 것 %d(%.0f%%) — 그 뒤 +0.2%% 위로 돌아온 것 %.0f%%" % (k, len(hit), 100.0 * len(hit) / len(rows), 100.0 * sum(x[1] >= 0.2 for x in hit) / len(hit)))
    out.append("  그냥 들고 있었으면(한 번 평균): " + " · ".join("%d분 %+.2f%%" % (k, average([r["marks"][str(k)] for r in rows if str(k) in r["marks"]]))
                                                   for k in MARKS if any(str(k) in r["marks"] for r in rows)))
    holes = sum(r["hole"] > 120 for r in rows)
    out.append("  2분 넘게 끊긴 데가 있는 것 %d · raw 가 다 있지 않은 것 %d" % (holes, sum(not r["raw"] for r in rows)))
    return "\n".join(out)


def parse_rule(text):
    """'gauge=6,stop=0.015' → (읽을 이름, 다른 것)."""
    more = {}
    for part in text.split(","):
        k, _, v = part.partition("=")
        if k not in tuple(BASE) + MORE:
            raise ValueError("모르는 이름 %r — %s" % (k, " · ".join(tuple(BASE) + MORE)))
        more[k] = float(v)
    if more.get("hold_sec", 0) > PATH_SEC:
        raise ValueError("%d초까지만 적혀 있다" % PATH_SEC)
    if (more.get("fail") or "fast" in more) and not more.get("wait"):
        raise ValueError("fail · fast 는 wait(초)와 함께 적는다")
    if more.get("wait"):
        more.setdefault("fast", 1.0)                      # 적지 않으면 급히 빠져도 기다린다
    return text, more


def main(argv=None):
    ap = argparse.ArgumentParser(description="산 뒤 4시간의 기록으로 파는 법을 견준다(주문 없음)")
    ap.add_argument("--dir", default=os.path.join(os.path.expanduser(os.environ.get("OB_PILOT_STATE_DIR", "~/ob_pilot_state")), "paths"))
    ap.add_argument("--replay", action="store_true", help="raw 를 처음부터 다시 돌린다")
    ap.add_argument("--rule", action="append", default=[], help="다시 돌려 볼 파는 법, 예: gauge=6,stop=0.015 (여러 번 적을 수 있다)")
    a = ap.parse_args(argv)
    try:
        rules = dict(RULES, **{t: parse_rule(t) for t in a.rule})
    except ValueError as e:
        print("파는 법을 읽지 못했다: %s" % e)
        return 2
    if a.replay or a.rule:
        got = [load(os.path.join(d, fn), rules) for d, _, fns in os.walk(os.path.join(a.dir, "raw")) for fn in sorted(fns) if fn.endswith(".gz")]
        rows, hidden = visible([tr.row() for tr in got if tr is not None], time.time())
    else:
        rows, hidden = read_rows(a.dir, time.time())
    print(report(rows, hidden, rules))
    return 0


if __name__ == "__main__":
    sys.exit(main())
