#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""ob_cause — 떨어진 까닭까지 보고 손절했으면 얼마였을지를 적는다(기록만).
**주문 코드가 없고, 매매 프로그램은 이 파일을 부르지 않는다.** 탐지기(ob_probe)가 4시간이 끝난 신호마다 체결을 다 받은 뒤에 셈해 한 줄로 적고, 아침 글에 붙일 줄을 09:00 앞에 적어 둔다.

왜 있나 (제3세션 2026-12-30 낮, 그날의 9시 글을 보고)
  "손실을 절반까지 줄이는 데는 성공했지만 승률이 무너졌습니다. 반등할 종목까지 너무 많이 팔고 있습니다." 앞의 손실 쪽 넷은 값의 움직임만, g8 · g4 는 호가 점수만 보았다. 그래서 "가격 하락의 원인까지 확인하는
  손절 방식" 을 모의로 견줘 보자고 했다. 이익 쪽과 마지막 −1% 손절은 지금 그대로 둔다. 함께 낸 조건(−0.5% 손실 · 15초 지속 · 양쪽 호가 동반 하락)도 같이 잰다 — 그 조건은 이 편지에서 처음 받았다.

무엇을 재나: 산 신호와 사지 않은 신호를 산 셈 치고(ob_paths 와 같다. 급등 · 호가 차이로 거른 것은 빼고), 지금의 법(−1% · 꺾임 · 4시간)에 아래를 더해 판다. 판 뒤 신호가 켜져 있으면 다시 산다.
  cut     **내려앉으면** 바로 판다: 매수 1호가가 산 값에서 0.5% 넘게 내려왔고, 매수 1호가도 매도 1호가도 산 때보다 낮고(한쪽만 비어 생긴 틈이 아니다), 그대로 15초가 지났다. 그 사이를 못 읽었으면 다시 센다.
  cause   거기에 **무너진 표시 다섯 가운데 셋 이상**이 켜져 있을 때만 판다. 셋이 될 때까지는 지금처럼 둔다(그러다 −1% 가 되면 판다). 모두 직전 60초를 산 때와 댄다:
    bid   매수벽이 줄고 안 차오름: 매수 15단 잔량의 60초 평균이 사기 앞 60초 평균의 THIN 배 밑. 한순간이 아니라 60초의 평균이라, 줄었다가 다시 찬 것은 켜지지 않는다.
    ask   매도 물량이 쌓임: 매도 15단 잔량의 60초 평균이 사기 앞 60초 평균의 THICK 배 위(매도 1호가는 이미 산 때보다 낮다).
    hit   파는 체결이 많음: 60초 동안 판 쪽이 먼저 낸 체결 금액이 산 쪽의 HIT 배 넘고, 사기 앞 30분의 1분 평균보다도 많다.
    low   고점 · 저점이 계속 낮아짐: 잇따른 1분 셋에서 매수 1호가의 고점도 저점도 앞 1분보다 낮다. 한 번 뚝 떨어지고 멈춘 것은 켜지지 않는다.
    lone  혼자 더 내림: 산 뒤 움직인 %(1호가의 가운데)가, 산 때 함께 살 수 있었지만 신호가 없던 종목들(ob_paths 의 others)의 평균보다 LONE %p 넘게 아래.
  모르는 것(읽은 것이 LEAST 번이 안 된다 · 견줄 종목이 없다)은 켜지지 않은 것으로 친다. 그때까지 알 수 있던 것만 본다: 체결은 끝난 5초 칸만, 다른 종목은 마지막 1분의 것까지.
  실제로 쓰려면 매매 프로그램이 체결도 읽어야 한다(지금은 호가와 현재가만 읽는다).

재기 전에 정한 것(2026-12-30 14시. 이 셈의 결과는 아무도 보지 않은 때다)
  으뜸은 하나다: **표시 셋으로 지금보다 먼저 판 것들의, 그때 판 것 − 지금처럼 둔 것(한 번 평균).** 다시 사는 것까지 넣은 하루 손익, 표시마다의 차이, 끝내 −1% 에 간 비율(잃을 것을 알아보나)은 참고다.
  12/30 15:00 KST(CAUSE_FROM)부터 산 것 가운데 4시간을 끝까지 보았고 체결을 다 받았고 다른 종목의 값이 1분마다 적힌(이 판부터) 것만 센다. 말하는 기준은 ob_paths 와 같다(14일 · 30번 · 오차의 세 배).
  0.5% 와 15초는 제3세션의 것이고, 나머지는 쓰기 세션이 정했다(셋 = "동시에 나타나는지" 를 다섯의 반 넘게로 읽었다). 결과를 보고 고른 것이 아니다. THIN 과 THICK 은 잔량이 평소 얼마나 출렁이는지로만 정했다: 같은 날
  13시에 살 만한 42종목의 공개 호가를 13분 동안 읽으니, 매수가 많고 매도가 적던 때(사는 신호가 켜지는 모습)에서 8분 뒤 매수 잔량이 0.8배 밑인 것이 21%, 매도 잔량이 1.25배 위인 것이 23% 였다(아무 때나 재면
  12% · 15%). 다섯에 한 번쯤 켜지게 한 것이고, 값이 어느 쪽으로 갔는지는 보지 않았다.
  여기서 무엇이 나와도 저절로 바뀌지 않는다.

미리 아는 것
  호가 점수가 나쁜 채로 이어지면 파는 것(g8)은 12/30 아침까지 신호 580번에서 한 번 평균을 ±0.02%p 밖에 바꾸지 못했다. 새로운 것은 체결의 방향, 다른 종목과의 차이, 그리고 여럿이 함께 켜지는지다.
  −0.5% 에서 팔면 수수료와 밀린 값까지 −0.7% 안팎이다. 지금의 한 번 평균(이길 때 +0.6% · 질 때 −1.2% · 이김 52%)에서 끝내 질 것만 하나도 틀리지 않고 골라내도 본전 언저리다: 이것만으로 남지는 않는다.
  지어낸 시장으로 본 셈의 됨됨이(진짜 시세가 아니다): 방향이 없는 걸음 1,280번에서 으뜸은 −0.01%p(오차 0.03)로 0 이고 표시의 수와도 상관없었다. 절반이 잔량 · 체결과 함께 정말 무너지는 시장 1,280번에서는 +0.22%p(오차 0.02),
  무너진 표시가 셋 이상인 것에서 +0.29, 0 ~ 1개인 것에서 +0.18 이었다. 없는 것을 지어내지 않고 있으면 찾아낸다는 뜻일 뿐이다. 그런 시장에서도 다시 사는 것까지 넣은 하루 손익은 지금과 다르지 않았다.

산 직후부터 (제3세션 2026-12-30 밤, 사용자의 뜻을 다시 적어 준 글)
  "매수한 순간부터 상승할 힘이 있는지를 감시하고, 상승하지 못하면서 하락 징후가 나타나면 손실이 커지기 전에 매도하자." cause 는 −0.5% 까지 내려와 15초를 기다린 뒤에야 본다. 그 조건을 뺀 것을 따로 잰다.
  stall   산 지 SOON(15)초부터 읽을 때마다, **오르지 못하고 있고**(1호가의 가운데가 산 때보다 RISE(0.1%) 넘게 위가 아니다) 무너진 표시 다섯 가운데 **셋 이상**이 켜져 있으면 판다. 얼마나 잃고 있는지는 보지 않는다. "15초 동안
          오르지 않았다는 이유만으로 매도하지는 않습니다." 이익 쪽 · −1% · 4시간은 지금 그대로다.
    표시는 **산 뒤에 읽은 것만** 사기 앞과 댄다(산 지 1분이 안 됐으면 산 때부터 지금까지). cause 처럼 직전 60초를 그대로 보면 산 지 15초에는 그 넷 가운데 셋이 사기 앞의 것이다.
      bid · ask   산 뒤(길어야 60초)의 평균을 사기 앞 60초의 평균과 댄다. 산 지 1분까지는 YOUNG(0.93배 밑 · 1.08배 위), 그 뒤로는 위와 같다(0.8배 · 1.25배).
      hit         산 뒤(길어야 60초) 파는 체결이 사는 체결의 HIT 배 넘고, 사기 앞 30분의 같은 길이 평균보다도 많다.
      low         산 뒤(길어야 3분)에 읽은 것을 차례대로 셋으로 똑같이 나누면 토막마다 고점도 저점도 앞 토막보다 낮다. 산 지 15초면 세 번 잇달아 내린 것이다.
      lone        위와 같다. 사고 1분이 되기 앞에는 다른 종목의 값이 아직 없어 0 으로 본다.
  몇 초 만에 오르나   산 뒤 처음으로 1호가의 가운데가 산 때보다 0.1% 위 · 0.1% 아래가 된 초, 그때 팔아도 수수료를 빼고 손해가 없는 초(방향과 실제로 팔 수 있는 값을 따로 본다). 5초마다 읽으므로 더 잘게는 모른다.
          이긴 것 · 진 것은 지금의 법으로 끝까지 둔 결과로 가른다. **그 표만으로 '몇 초 안에 못 오르면 판다' 고 정하면 안 된다**: 방향이 없는 지어낸 시장에서도 이긴 것이 먼저 오른 것으로 나온다(5분 안에 오른 것이
          이긴 것의 67% ↔ 진 것의 46%). 이긴 것을 나중에 골라 놓고 거꾸로 보기 때문이다. 정할 수 있는 것은 '그때까지 못 오른 것을 지금처럼 두면 ↔ 그때 팔면' 쪽이다(그 시장에서는 둘이 같다).
  재기 전에 정한 것(2026-12-30 밤 11시 반. 산 뒤 몇 초의 값은 아무도 세어 보지 않은 때다)
    으뜸은 하나다: **stall 로 지금보다 먼저 판 것들의, 그때 판 것 − 지금처럼 둔 것(한 번 평균).** 다른 시각(5초 ~ 5분), 표시가 둘 · 넷이면, 하루 손익, 새 신호에만 다시 사기는 참고다.
    12/31 09:00 KST(SOON_FROM)부터 산 것만 센다. 빼는 것과 말하는 기준은 위와 같다. 15초는 사용자와 제3세션의 것이고(제3세션: "15초라는 숫자도 일단 가설입니다"), 0.1% 는 제3세션이 함께 준 셈(entry_timing.py)의 것이다.
    YOUNG 은 잔량만 보고 정했다: 위의 13분치 잔량에서, 매수가 많고 매도가 적던 때의 15 ~ 60초 뒤에 매수 잔량이 0.8배 밑인 것도 매도 잔량이 1.25배 위인 것도 3 ~ 4% 뿐이다 — 같은 문턱이면 첫 1분은 보지 않는 것과 같다.
    0.93배 · 1.08배면 다섯에 한 번쯤이다. 여기서 무엇이 나와도 저절로 바뀌지 않는다. 결과를 보고 15초나 셋을 바꾸면 그날부터 다시 센다.
  미리 아는 것(지어낸 시장이다. 진짜 시세가 아니다)
    방향이 없는 걸음 1,280번에서 으뜸은 −0.04%p(오차 0.04)로 0 이다. 절반이 산 지 1분 안에 잔량 · 체결과 함께 정말 무너지는 시장 1,920번에서는 +0.51%p(오차 0.02)로 cause(+0.30)보다 크다: 있으면 더 일찍 알아본다.
    **그런데도 하루 손익은 나아지지 않았다**(지금 그대로 −461원 ↔ −511원). 판 뒤에도 신호가 켜져 있으면 곧 다시 사서 하루 23번이 37번이 되고, 그때마다 호가 차이와 수수료를 또 낸다. 손해 보고 판 종목을 새 신호에만 다시 샀을 때
    그 시장의 하루가 덜 나빴다(−319원). 그래서 아침 글에도 둘을 함께 낸다: 빨리 파는 법은 어떻게 다시 사느냐와 따로 정할 수 없다.

쓰기 (파일은 탐지기의 폴더에 있다: cause.jsonl 하나에 한 줄, cause.txt 아침 글에 붙일 줄)
  python3 ob_cause.py                                       지금까지 적은 것의 표
  python ob_cause.py --paths 받은폴더/paths --flow 받은폴더/flow      적어 둔 호가(paths/raw)와 체결(flow)로 처음부터 다시 셈한 표. 서버에서 말고, 내려받은 PC 에서 한다. 이 파일과 ob_paths.py · ob_pilot.py 가 한 폴더에 있으면 된다.
      그 앞에 산 것(12/28 09:00 부터)도 참고로 따로 낸다. 12/30 저녁까지는 다른 종목의 값이 1 · 5 · 15 · 30 · 60 · 240분에만 적혀 있어, lone 은 그 가운데 이미 지난 마지막 것으로 본다.
  한 줄의 꼴: out = {법: [판 초, 까닭, 수수료 뺀 %]}, again = {법: [판 뒤 바로 다시 산 것들, 손해 보고 판 뒤에는 새 신호에만 다시 산 것들]}(ob_paths 와 같다), saw = 처음 내려앉은 [초, {표시: [켜졌나, 값]}],
      after = {법: 처음 판 뒤 4시간까지 가장 높았던 매수 1호가(산 값에서 %)}, flow · rest = 체결을 다 받았나 · 다른 종목의 값이 1분마다 있나,
      rise = {up · down · even: 처음 오른 · 내린 · 본전이 된 초}, when = {산 뒤 몇 초: [실제로 읽은 초, 1호가의 가운데가 산 때보다 몇 %, 그때 팔면 순이익 %, 켜진 표시의 수(15초부터)] 또는 null(모른다)},
      tries = {표시의 수: 못 오르는 동안 그만큼 켜진 첫 [초, 그때 팔면 순이익 %]}(지금의 법으로 팔리기 앞까지만).
"""
import argparse
import bisect
import gzip
import json
import os
import sys
import time
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ob_paths as op  # noqa: E402  (4시간을 다시 먹이는 셈 · 파는 법 · 자리 셋에 차례로 사 보기를 그대로 쓴다)

ob = op.ob
CAUSE_FROM = op.START + 2 * 86400 + 6 * 3600                 # 12/30 15:00 KST. 이때부터 산 것으로만 센다(맨 위)
DROP, HOLD, NEED = 0.005, 15, 3                              # 내려앉았다 = 산 값에서 이만큼 밑 · 이만큼(초) 이어짐. 표시가 이만큼 켜지면 판다
WIN, LEAST, BIN = 60, 6, 5                                   # 표시가 보는 길이(초) · 그 안에 읽은 것이 이보다 적으면 모른다 · 체결 한 칸(초, ob_probe 의 FLOW_BIN)
THIN, THICK, HIT, LONE = 0.8, 1.25, 2.0, -0.5                # 표시의 문턱(맨 위)
FRESH_SEC = 75                                               # 다른 종목의 값이 이보다 오래(초) 됐으면 모른다
SIGNS = {"bid": "매수벽이 줄고 안 차오름", "ask": "매도 물량이 쌓임", "hit": "파는 체결이 많음", "low": "고점 · 저점이 계속 낮아짐", "lone": "혼자 더 내림"}
WAYS = {"base": "지금 그대로", "cut": "내려앉으면 바로", "cause": "표시가 셋 이상이면"}
SOON_FROM = CAUSE_FROM + 18 * 3600                           # 12/31 09:00 KST. 산 직후부터 보는 것(stall)과 몇 초 만에 오르나는 이때부터 산 것으로만 센다(맨 위 '산 직후부터')
SOON, RISE, YOUNG = 15, 0.001, (0.93, 1.08)                  # 산 지 이만큼(초)부터 본다 · 1호가의 가운데가 산 때보다 이만큼 위면 올랐다고 친다 · 산 지 1분까지의 THIN 과 THICK
TIMES = (5, 10, 15, 30, 60, 120, 300)                        # 산 뒤 몇 초의 모습을 적나
SOON_WAYS = {"base": "지금 그대로", "stall": "못 오르는데 표시가 셋이면"}
COURSES = ("처음부터 오름(15초 안)", "내렸다가 오름", "제자리 있다가 오름", "5분 안에 못 오르고 내림", "5분 동안 제자리")
NEEDS = {"base": None, "cut": 0, "cause": NEED, "stall": NEED}
ROWS, TEXT = "cause.jsonl", "cause.txt"                      # 탐지기의 폴더에 적는 것
GROUPS = ("0 ~ 1개", "2개", "3개 이상")


# ---------------------------------------------------------------- 계산(파일 · 네트워크 없음)
class Flow(object):
    """그동안의 체결: bins = 5초 칸마다 [칸, 산 쪽 금액, 판 쪽 금액, …](ob_probe 의 flow 파일), full = 사기 30분 앞까지 다 받았나."""

    def __init__(self, bins, full):
        self.at, self.sums, self.full = [b[0] for b in bins], [(0.0, 0.0)], bool(full)
        for b in bins:
            self.sums.append((self.sums[-1][0] + b[1], self.sums[-1][1] + b[2]))

    def upto(self, sec, span):
        """sec 초까지 끝난 칸들 가운데 직전 span 초어치의 (산 쪽, 판 쪽) 금액."""
        end = int(sec // BIN)
        a, b = (self.sums[bisect.bisect_left(self.at, k)] for k in (end - span // BIN, end))
        return b[0] - a[0], b[1] - a[1]


def count(saw):
    """켜진 표시의 수. 모르는 것은 켜지지 않은 것이다."""
    return sum(bool(on) for on, _value in saw.values())


class Run(op.Chain):
    """처음 산 것부터 4시간 끝까지, 지금의 법으로 팔고 다시 사기를 이어 간 것. k = 거기에 더하는 법(NEEDS). need = 볼 때가 됐을 때 켜져 있어야 파는 표시의 수, None 이면 보지 않는다(지금 그대로)."""

    def __init__(self, look, k, fresh):
        op.Chain.__init__(self, look.rules["base"], fresh)
        h = look.head
        self.look, self.k, self.need, self.lost = look, k, NEEDS[k], -1e18
        self.leg = {"sec": 0.0, "ask": h["entry"], "top": 0.0, "t_top": 0.0, "low": 1e18, "dark": None, "sig": ((h.get("sig") or {}).get("score") or 0.0, look.run or 0.0), "eye": None, "paid": h["paid"]}

    def tick(self, sec, bb, ask, blind, strong, off, sig):
        op.Chain.tick(self, sec, bb, ask, blind, strong, off, None)      # 지금의 법으로 팔 때면 판다
        if self.leg and self.need is not None and (self.look.stuck(self.leg, sec, bb, ask) if self.k == "stall" else self.look.falling(self.leg, sec, bb, ask, blind)):
            saw = self.look.signs(self.leg["mark"], sec, bb, ask, self.leg["sec"] if self.k == "stall" else None)
            if count(saw) >= self.need:
                if not self.need and not self.got and not self.fresh:      # 처음 산 것이 처음 내려앉은 때의 모습
                    self.look.saw = [sec, saw]
                self.got.append(self.line(sec, "stall" if self.k == "stall" else "cause", bb))
                self.leg = None
                self.sold(sec, self.got[-1][4])
        if self.leg is None:
            op.Chain.tick(self, sec, bb, ask, blind, strong, off, sig)     # 신호가 켜져 있으면 다시 산다
            if self.leg:
                self.leg["mark"] = self.look.mark(sec, sec, bb, ask)

    def line(self, sec, why, bb):
        got = op.Chain.line(self, sec, why, bb)
        if "paid" in self.leg:                               # 처음 산 것은 실제로 낸 돈으로
            got[4] = round(self.look.net(bb), 4)
        return got


def rose(k, bb, ba):
    """산 때의 모습 k 보다 올라 있나: 1호가의 가운데가 RISE 넘게 위인가. 매수 1호가만 보면 산 순간부터 호가 차이만큼 내린 것이 된다."""
    return (bb + ba) / (k["bb"] + k["ba"]) - 1 >= RISE * (1 - 1e-6)


class Look(op.Trace):
    """적어 둔 4시간(ob_paths 의 raw 한 파일)과 그동안의 체결을 처음부터 먹인다 → 법마다 언제 얼마에 팔렸을지와, 내려앉았을 때의 표시들."""

    def __init__(self, head, flow):
        op.Trace.__init__(self, dict(head), {"base": op.RULES[op.SELL]})
        self.flow, self.q, self.saw, self.after = flow, deque(), None, {}      # q = 직전 3분의 줄, saw · after = row 에 적는 것
        self.went, self.fine = (0.0, 0.0), None              # went = 다른 종목들이 산 뒤 움직인 평균의 마지막 (초, %), fine = 그것을 1분마다 적은 판인가(None = 아직 모른다)
        self.first, self.rise, self.when, self.tries = None, {}, {}, {}      # first = 처음 산 때의 모습(mark), 나머지는 row 에 적는 것(맨 위 '몇 초 만에')
        self.out["runs"] = None                              # Trace.tick 이 판 뒤의 것들(again)에게 하듯 읽을 때마다 불러 준다
        self.again = {("runs", (k, fresh)): Run(self, k, fresh) for k in NEEDS for fresh in (False, True)}

    def feed(self, x):
        if isinstance(x, dict):
            if "v" in x:
                self.fine = "rest" in x if self.fine is None else self.fine
                if x.get("rest") is not None:
                    self.went = (x["v"][0], x["rest"])
            elif "vs" in x and not self.fine:                # 앞의 판에는 이것뿐이다. 언제 것인지는 따지지 않는다(others_went)
                self.went = (0.0, x["vs"][2])
        op.Trace.feed(self, x)

    def tick(self, x):
        if self.full:
            return
        h = self.head
        if not self.n and x[0] > h["from"]:                  # 산 뒤 처음 읽은 것이다. 산 때의 모습은 그 앞의 것으로만 본다
            self.first = self.mark(0.0, h["from"], h.get("bb") or h["entry"], h.get("ba") or h["entry"])
            for c in self.again.values():
                c.leg["mark"] = dict(self.first)
        self.q.append(x)
        while self.q[0][0] <= x[0] - 3 * WIN:
            self.q.popleft()
        op.Trace.tick(self, x)
        for k in ("cut", "cause", "stall"):
            if self.n and self.again["runs", (k, False)].got:
                self.after[k] = max(self.after.get(k, -100.0), self.pct(x[1]))
        if self.n:
            self.follow(*x[:3])

    def follow(self, sec, bb, ba):
        """산 뒤 읽을 때마다: 처음 오른 · 내린 · 본전이 된 초(rise), TIMES 마다의 모습(when), 못 오르는 동안 표시가 둘 · 셋 · 넷이 된 첫 때(tries)."""
        k, net = self.first, round(self.net(bb), 4)
        way = (bb + ba) / (k["bb"] + k["ba"]) - 1
        for name, on in (("up", rose(k, bb, ba)), ("down", way <= -RISE * (1 - 1e-6)), ("even", net >= 0)):
            if on:
                self.rise.setdefault(name, sec)
        for t in TIMES:                                      # 그때까지 읽은 것이 모자라거나 한참 늦게 읽었으면 모른다
            if sec >= t - op.SAME and str(t) not in self.when:
                self.when[str(t)] = [sec, round(100.0 * way, 4), net, count(self.signs(k, sec, bb, ba, 0.0)) if t >= SOON else None] if self.n * BIN >= 0.8 * t and sec <= t + BIN + op.SAME else None
        if "base" not in self.out and len(self.tries) < 3 and self.stuck({"mark": k, "sec": 0.0}, sec, bb, ba):
            n = count(self.signs(k, sec, bb, ba, 0.0))
            for j in range(2, min(n, 4) + 1):
                self.tries.setdefault(str(j), [sec, net])

    def mean(self, i, sec):
        """직전 WIN 초의 줄들에서 i 째 값의 평균. 읽은 것이 모자라면 None."""
        xs = [x[i] for x in self.q if sec - WIN < x[0] <= sec]
        return sum(xs) / len(xs) if len(xs) >= LEAST else None

    def others_went(self, sec):
        """다른 종목들이 산 뒤 움직인 % 의 평균. 견줄 종목이 없거나 낡았으면 None. 앞의 판이 적은 것에는 때마다의 것밖에 없어 낡아도 쓴다(맨 위 '쓰기')."""
        return self.went[1] if self.head.get("rest") and (not self.fine or sec - self.went[0] <= FRESH_SEC) else None

    def mark(self, sec, end, bb, ba):
        """산 때의 모습. end = 잔량을 어디까지 볼까(처음 산 것은 산 초와 적기 시작한 초가 조금 다르다). 그 뒤에 읽은 것이 산 뒤의 것이다. t0 = 내려앉기 시작한 초."""
        return {"bb": bb, "ba": ba, "bid": self.mean(3, end), "ask": self.mean(4, end), "sold": self.flow.upto(sec, 1800)[1] / 30.0, "went": self.others_went(sec), "end": end, "t0": None}

    def falling(self, leg, sec, bb, ba, blind):
        k = leg["mark"]
        k["t0"] = op.began(k["t0"], sec, bb <= leg["ask"] * (1 - DROP) * (1 + ob.TOL) and bb < k["bb"] and ba < k["ba"], blind)
        return k["t0"] is not None and sec - k["t0"] >= HOLD - op.SAME

    def stuck(self, leg, sec, bb, ba):
        """산 지 SOON 초가 지났는데 오르지 못하고 있나."""
        return sec - leg["sec"] >= SOON - op.SAME and not rose(leg["mark"], bb, ba)

    def since(self, k, sec, bought):
        """산 뒤에 읽은 것만으로 → (매수 잔량의 평균, 매도 잔량의 평균, 고점 · 저점을 견줄 세 토막, 체결을 볼 길이(초)). 산 지 1분(토막은 3분)이 안 됐으면 산 때부터 지금까지다. 읽은 것이 있어야 할 것의 반이 안 되거나 셋이 안 되면 None."""
        xs, age = [x for x in self.q if x[0] > k["end"]], sec - bought
        near, third = [x for x in xs if x[0] > sec - WIN], len(xs) // 3
        some = len(near) >= max(3, min(WIN, age) / (2.0 * BIN))
        part = [[x[1] for x in xs[len(xs) - third * (j + 1):len(xs) - third * j]] for j in (2, 1, 0)] if len(xs) >= max(3, min(3 * WIN, age) / (2.0 * BIN)) else None
        return [sum(x[i] for x in near) / len(near) if some else None for i in (3, 4)] + [part, BIN * min(WIN // BIN, int(sec // BIN) + int(-bought // BIN))]

    def signs(self, k, sec, bb, ba, bought=None):
        """→ {표시: [켜졌나(1 · 0 · None = 모른다), 값]}. k = 산 때의 모습. bought = 산 초: 적으면 산 뒤에 읽은 것만으로 본다(stall), 없으면 직전 60초를 그대로 본다(cut · cause)."""
        out, ratio, thin, thick = {}, lambda a, b: round(a / b, 3) if a is not None and b else None, THIN, THICK
        if bought is None:
            bid, ask, span = self.mean(3, sec), self.mean(4, sec), WIN
            part = [[x[1] for x in self.q if sec - WIN * (j + 1) < x[0] <= sec - WIN * j] for j in (2, 1, 0)]
            part = part if min(map(len, part)) >= LEAST else None
        else:
            bid, ask, part, span = self.since(k, sec, bought)
            thin, thick = YOUNG if sec - bought <= WIN + op.SAME else (THIN, THICK)
        bid, ask, usual = ratio(bid, k["bid"]), ratio(ask, k["ask"]), k["sold"] * span / WIN
        out["bid"] = [None if bid is None else int(bid <= thin), bid]
        out["ask"] = [None if ask is None else int(ask >= thick), ask]
        got, sold = self.flow.upto(sec, span)
        out["hit"] = [int(sold >= HIT * got and sold > usual) if self.flow.full and span > 0 else None, [round(got), round(sold), round(usual)]]
        out["low"] = [None if part is None else int(all(f(a) > f(b) for f in (max, min) for a, b in zip(part, part[1:]))), None]
        went, lone = self.others_went(sec), None
        if went is not None and k["went"] is not None:       # 둘 다 처음 산 때부터의 % 라, 다시 산 것은 그때의 것으로 나눈다
            lone = round(100.0 * ((bb + ba) / (k["bb"] + k["ba"]) - (1 + went / 100.0) / (1 + k["went"] / 100.0)), 4)
        out["lone"] = [None if lone is None else int(lone <= LONE), lone]
        return out

    def row(self):
        """끝난 것의 한 줄(맨 위 '한 줄의 꼴')."""
        h, legs = self.head, {k: self.legs(c) for (_runs, k), c in self.again.items()}
        out = {k: h[k] for k in ("id", "kind", "m", "t", "blind_until") if k in h}
        out.update(at={"on": h.get("at", {}).get("on")}, sig={"score": (h.get("sig") or {}).get("score")}, full=self.full, hole=round(self.hole, 1), flow=int(self.flow.full), rest=int(bool(self.fine)),
                   out={k: legs[k, False][0][2:5] for k in NEEDS}, again={k: [legs[k, False][1:], legs[k, True][1:]] for k in NEEDS}, saw=self.saw, after=self.after,
                   rise=self.rise, when=self.when, tries=self.tries)
        return out


def walk(lines, flow):
    """raw 의 줄들을 하나씩 먹인다. 조금씩 나눠 할 수 있게 사이사이 None 을 내고, 끝에 한 줄(row)을 낸다. 거른 신호(skip)이거나, 머리 줄이 없거나, 산 뒤에 읽은 것이 없으면 내지 않는다."""
    look = None
    for n, line in enumerate(lines):
        try:
            x = json.loads(line)
        except ValueError:                                   # 쓰다 만 줄
            continue
        if look is not None:
            look.feed(x)
        elif isinstance(x, dict) and "head" in x and not x["head"].get("skip"):
            look = Look(x["head"], flow)
        else:
            return
        if n % 50 == 0:
            yield None
    if look is not None and look.n:
        yield look.row()


class Table(op.Ways):
    """적은 줄을 하나씩 더해(add) 글로 낸다(text). since ~ until 에 산 것만. loose = 다른 종목의 값이 1분마다 없는 것도 넣는다(참고로만 보는 앞의 것)."""
    ways, base, main, fresh, than = WAYS, "base", "cause", tuple(WAYS), "지금보다"
    lack = "체결 · 다른 종목 값이 모자라 뺀 것"

    def __init__(self, now, since=CAUSE_FROM, until=1e18, loose=False):
        op.Ways.__init__(self, True)
        self.now, self.since, self.until, self.loose, self.start = now, since, until, loose, 1e18      # start = 센 것 가운데 가장 먼저 산 때
        self.hidden, self.short, self.part, self.piles, self.back, self.kinds = 0, 0, 0, {}, [0, 0], [0, 0]      # back = [표시 셋으로 먼저 판 것, 그 뒤 산 값 +0.2% 위로 돌아온 것]

    def drop(self, key, t, *xs):
        """piles = {무리: 재는 것마다의 더미}."""
        for p, x in zip(self.piles.setdefault(key, [op.Pile() for _x in xs]), xs):
            p.add(t, x)

    def put(self, key, r, k):
        """법 k − 지금처럼, 지금처럼 두면 끝내 −1% 에 손절되나(100 · 0)."""
        base = r["out"]["base"]
        self.drop(key, r["t"], r["out"][k][2] - base[2], 100.0 * (base[1] == "stop"))

    def add(self, r):
        if not self.since <= r["t"] < self.until:
            return
        if r.get("blind_until", 0) > self.now:               # 급락 연구의 검증 구간
            self.hidden += 1
        elif not op.whole(r):
            self.short += 1
        elif not r["flow"] or not (r["rest"] or self.loose) or self.main not in r["out"]:      # 끝의 것 = 그 법을 세기 앞의 판이 적은 줄
            self.part += 1
        else:
            op.Ways.add(self, r)
            self.kinds[r["kind"] != "buy"] += 1
            self.start = min(self.start, r["t"])
            self.count(r)
            if r["out"][self.main][1] == self.main:          # 으뜸인 법이 지금보다 먼저 판 것
                self.put(("으뜸",), r, self.main)
                self.back = [self.back[0] + 1, self.back[1] + (r["after"][self.main] >= 0.2 - 1e-6)]

    def count(self, r):
        if r["saw"]:
            on, n = {k: x[0] for k, x in r["saw"][1].items()}, count(r["saw"][1])
            for key in [("모두",), ("수", group(n))] + [(k, x) for k, x in on.items() if x is not None]:
                self.put(key, r, "cut")

    def head_line(self):
        """으뜸(맨 위): compare 와 같은 꼴. 아직 없으면 None."""
        p = self.piles.get(("으뜸",), (None,))[0]
        return p and p.error() + (len(p),)

    def left(self):
        return "".join(" · %s %d" % x for x in (("1/14 까지 빼 둔 것", self.hidden), ("끝까지 못 본 것", self.short), (self.lack, self.part)) if x[1])

    def slots(self, fresh=False):
        """자리 셋에 차례로, 다시 산 것까지 하루에 얼마인가를 법마다."""
        return " · ".join("%s %s(%d번)" % (name, self.daily(k, fresh), self.line[k, fresh].done().n) for k, name in self.ways.items())

    def deep(self, *ways):
        """표에만: 법마다 지금 그대로와의 하루 차이와 성적."""
        return ["  %s%s: %s · %s" % (self.ways[k], " · 새 신호에만" if fresh else "", self.gain(k, fresh), self.line[k, fresh].done().odds()) for k in ways for fresh in (False, True)] + [
            "  지금 그대로: %s" % self.line["base", False].done().odds()]

    def lines(self, full=False):
        """full = 표. 아니면 아침 글 — 이미 길어서 꼭 볼 것만 넣는다(표시마다의 것과 '새 신호에만' 은 표에만 있다)."""
        dot, out = " " if full else "·", []
        look = lambda key: "%+.2f(%d · %.0f%%)" % (self.piles[key][0].mean(), len(self.piles[key][0]), self.piles[key][1].mean()) if key in self.piles else "-"      # noqa: E731
        left = self.left()
        title = "%s 떨어진 까닭까지 보고 손절하면(이익 쪽과 −1%%는 지금 그대로): %s부터의 신호 %d번" % ("■" if full else "▶", op.since_text(self.start if self.n else self.since), self.n)
        if not self.n:
            return [title + left] if left else []
        fell = self.piles.get(("모두",), ((),))[0]
        out.append(title + ("(산 것 %d · 안 산 신호 %d)" % tuple(self.kinds) if full else "") + " 가운데 −%g%% 밑에 %d초 내려앉은 것 %d번" % (100 * DROP, HOLD, len(fell)) + left)
        if fell:
            out.append("%s 그때 판 것 − 지금처럼 둔 것, 한 번에 %%p(번 수 · 지금처럼 두면 끝내 −1%%에 간 것): 모두 %s · 무너진 표시 " % (dot, look(("모두",))) + " · ".join("%s %s" % (name, look(("수", i))) for i, name in enumerate(GROUPS)))
        if fell and full:
            out += ["  %s: 켜졌을 때 %s ↔ 아닐 때 %s" % (name, look((k, 1)), look((k, 0))) for k, name in SIGNS.items()]
        for fresh, name in ((False, "다시 산 것까지"), (True, "손해 보고 판 종목은 새 신호에만 다시"))[:1 + full]:
            out.append("%s 자리 셋에 차례로, %s 하루에: " % (dot, name) + self.slots(fresh))
        if full:
            out += self.deep("cut", "cause")
        c = self.head_line()
        if c:
            out.append("%s 으뜸 '표시 셋 이상이면 판다': 먼저 판 %d번, 한 번에 %s · 그 뒤 산 값 +0.2%% 위로 돌아온 것 %d" % (dot, self.back[0], op.verdict(c), self.back[1]))
        return out


def group(n):
    """표시의 수 → GROUPS 의 차례."""
    return 0 if n < 2 else 1 if n < NEED else 2


def course(rise):
    """산 뒤 5분의 첫 움직임 → COURSES 의 차례."""
    up, down = (x if x <= TIMES[-1] + op.SAME else 1e18 for x in (rise.get(k, 1e18) for k in ("up", "down")))
    if up > 1e17:
        return 3 if down < 1e17 else 4
    return 1 if down < up else 0 if up <= SOON + op.SAME else 2


def clock(sec):
    return "%d초" % sec if sec < 60 else "%d분" % (sec // 60)


class Soon(Table):
    """산 직후부터 본 것(맨 위 '산 직후부터' · '몇 초 만에'): 언제 오르기 시작하나, 그때까지 못 오른 것은 끝내 어찌 되나, 못 오르는 동안 표시가 셋이면 바로 팔았으면."""
    ways, main, fresh = SOON_WAYS, "stall", tuple(SOON_WAYS)
    lack = "체결 · 다른 종목 값이 모자라거나 앞의 판이 적어 뺀 것"

    def __init__(self, now, since=SOON_FROM, until=1e18, loose=False):
        Table.__init__(self, now, since, until, loose)
        self.ends, self.by = [0, 0], {}                      # ends = 지금의 법으로 [진 것, 이긴 것], by = {(up · down · even, 몇 초, 이겼나): 그 안에 거기에 간 수}

    def count(self, r):
        t, (end, _why, net), rise, sold = r["t"], r["out"]["base"], r["rise"], r["out"]["stall"]
        win = net > 0
        self.ends[win] += 1
        for what, sec in rise.items():
            for i in TIMES:
                if sec <= i + op.SAME:
                    self.by[what, i, win] = self.by.get((what, i, win), 0) + 1
        self.drop(("길", course(rise)), t, net, 100.0 * win)
        for i in TIMES:
            at = r["when"].get(str(i))
            if i >= SOON and at and end > at[0] and rise.get("up", 1e18) > at[0]:      # 그때까지 못 올랐고, 지금의 법으로는 아직 들고 있다
                for key in (("못", i), ("못", i, group(at[3]))):
                    self.drop(key, t, net, 100.0 * win, at[2], at[2] - net)
        for n, (_sec, got) in r["tries"].items():
            self.drop(("표시", int(n)), t, got - net)
        if sold[1] == "stall":
            for key in (("때", 0 if sold[0] <= WIN + op.SAME else 1 if sold[0] <= 5 * WIN + op.SAME else 2), ("올랐다", int(rise.get("up", 1e18) < sold[0]))):
                self.drop(key, t, sold[2] - net)

    def share(self, what, win, times):
        """진(이긴) 것 가운데 몇 초 안에 거기에 간 것의 %."""
        return " · ".join("%.0f" % (100.0 * self.by.get((what, i, win), 0) / self.ends[win]) for i in times) + "%" if self.ends[win] else "-"

    def slow(self, *key):
        """그때까지 못 오른 것: 지금처럼 두면 ↔ 그때 팔면."""
        if key not in self.piles:
            return "-"
        kept, win, then, _more = self.piles[key]
        return "%d번: 지금처럼 두면 이김 %.0f%% · 한 번 %+.2f%% ↔ 그때 팔면 %+.2f%%" % (len(kept), win.mean(), kept.mean(), then.mean())

    def lines(self, full=False):
        dot, times = (" ", TIMES) if full else ("·", (SOON, 60, 300))
        head = "%s 산 직후부터 보면: %s부터의 신호 %d번" % ("■" if full else "▶", op.since_text(self.start if self.n else self.since), self.n)
        if not self.n:
            return [head + self.left()] if self.left() else []
        within = lambda what: "%s 안: 끝내 이긴 %d번의 %s ↔ 진 %d번의 %s" % (" · ".join(map(clock, times)), self.ends[1], self.share(what, 1, times), self.ends[0], self.share(what, 0, times))      # noqa: E731
        diff = lambda *key: "%s(%d)" % (op.spread(self.piles[key][0].error(), 2), len(self.piles[key][0])) if key in self.piles else "-"      # noqa: E731
        if full:
            out = [head + "(산 것 %d · 안 산 신호 %d)" % tuple(self.kinds) + self.left()]
            out += ["  %s %s" % (name, within(what)) for what, name in (("up", "산 뒤 0.1% 오르기까지(1호가의 가운데)"), ("down", "산 뒤 0.1% 내리기까지(1호가의 가운데)"), ("even", "산 뒤 본전이 되기까지(매수 1호가에 팔고 수수료를 빼도 손해가 없다)"))]
            out += ["  %s: %d번 · 끝내 이김 %.0f%% · 한 번 %+.2f%%" % (name, len(self.piles["길", i][0]), self.piles["길", i][1].mean(), self.piles["길", i][0].mean()) for i, name in enumerate(COURSES) if ("길", i) in self.piles]
            for i in TIMES[2:]:
                out.append("  %s까지 못 오른 것 %s" % (clock(i), self.slow("못", i)) + (" · 차이 %s" % op.spread(self.piles["못", i][3].error()) if ("못", i) in self.piles else ""))
                out += ["    그때 켜진 표시 %s %s" % (name, self.slow("못", i, j)) for j, name in enumerate(GROUPS) if ("못", i, j) in self.piles]
            out.append("  못 오르는 동안 표시가 이만큼 켜진 첫 때 판 것 − 지금처럼 둔 것: " + " · ".join("%d개 %s" % (n, diff("표시", n)) for n in (2, 3, 4)))
            out.append("  셋에 판 것을 나눠 보면: 산 지 1분 안 %s · 5분 안 %s · 그 뒤 %s / 한 번도 못 오른 것 %s · 올랐다 내려온 것 %s" % tuple(diff(*key) for key in (("때", 0), ("때", 1), ("때", 2), ("올랐다", 0), ("올랐다", 1))))
            out += ["  자리 셋에 차례로, %s 하루에: %s" % (name, self.slots(fresh)) for fresh, name in ((False, "다시 산 것까지"), (True, "손해 보고 판 종목은 새 신호에만 다시"))] + self.deep("stall")
        else:
            gone = self.hidden + self.short + self.part      # 까닭마다의 수는 표와, 바로 위의 '떨어진 까닭' 줄에 있다(거의 같은 신호들이다)
            out = [head + (" · 뺀 것 %d" % gone if gone else "") + ". 산 뒤 0.1% 오르기까지 " + within("up"), "· 15초까지 못 오른 것 " + self.slow("못", SOON)]
        c = self.head_line()
        if c:
            out.append("%s 으뜸 '못 오르는데 표시가 셋이면 판다'(−0.5%%를 안 기다림): 먼저 판 %d번(1분 안 %d), 한 번에 %s · %s돌아온 것 %d%s" % (
                dot, self.back[0], len(self.piles.get(("때", 0), ((),))[0]), op.verdict(c), "그 뒤 산 값 +0.2% 위로 " if full else "", self.back[1], "" if full else " · 하루 %s(새 신호에만 다시 사면 %s · 지금 그대로 %s)" % (self.daily("stall"), self.daily("stall", True), self.daily("base"))))
        return out


# ---------------------------------------------------------------- 파일
def each(path, since=0.0):
    """cause.jsonl 의 줄을 하나씩, 같은 번호는 한 번만. 건너뛴 줄에는 None 을 낸다(부르는 쪽이 조금씩 나눠 읽을 수 있게)."""
    seen = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                r = None
                try:
                    x = json.loads(line)
                    if x["t"] >= since and x["id"] not in seen:
                        seen.add(x["id"])
                        r = x
                except (ValueError, KeyError, TypeError):
                    pass
                yield r


def morning(folder, at):
    """at(다음 09:00)의 아침 글에 붙일 줄들을 cause.txt 에 적어 둔다. 한 줄 더할 때마다 쉰다(yield) — 부르는 쪽이 나눠 한다."""
    sums = Table(at), Soon(at)
    for r in each(os.path.join(folder, ROWS), at - op.TELL_DAYS * 86400):
        for x in sums if r else ():
            x.add(r)
        yield
    ob.save_json(os.path.join(folder, TEXT), {"day": int(at // 86400), "lines": [line for x in sums for line in x.lines()]})


def recount(paths, flows):
    """받은 raw 와 flow 로 처음부터 다시 셈한 줄들, 산 차례로."""
    raw = {fn[:-len(".jsonl.gz")]: os.path.join(d, fn) for d, _, fns in os.walk(paths) for fn in fns if fn.endswith(".jsonl.gz")}
    out = []
    for d, _, fns in os.walk(flows):
        for fn in fns:
            oid = fn[:-len(".json.gz")]
            if fn.endswith(".json.gz") and oid in raw:
                with gzip.open(os.path.join(d, fn), "rt", encoding="utf-8") as f:
                    x = json.load(f)
                with gzip.open(raw[oid], "rt", encoding="utf-8") as f:
                    out += [r for r in walk(f, Flow(x["bins"], x["full"])) if r]
    return sorted(out, key=lambda r: r["t"])


def report(rows, now):
    """표: 세는 것과, 그 앞에 산 것은 참고로."""
    sums = Table(now), Soon(now), Table(now, op.START, CAUSE_FROM, True), Soon(now, op.START, SOON_FROM, True)
    for r in rows:
        for x in sums:
            x.add(r)
    cause, soon, cause_was, soon_was = (x.lines(True) for x in sums)
    note = lambda since, xs: ["", "(참고 — %s 앞에 산 것. 이 생각이 나온 뒤에 셈했지만, 그때의 9시 글들을 본 뒤라 증거로 치지 않는다)" % since] + xs if xs else []      # noqa: E731
    return "\n".join((cause or ["12/30 15시부터 산 것 가운데 다 본 것이 아직 없다"]) + (soon or ["12/31 9시부터 산 것 가운데 다 본 것이 아직 없다"]) + note("12/30 15시", cause_was) + note("12/31 9시", soon_was))


def main(argv=None):
    ap = argparse.ArgumentParser(description="떨어진 까닭까지 보고 손절했으면(주문 없음)")
    ap.add_argument("--dir", default=os.path.expanduser(os.environ.get("OB_PROBE_DIR", "~/ob_probe_state")), help="cause.jsonl 이 있는 폴더")
    ap.add_argument("--paths", help="받은 paths 폴더(raw 가 들어 있다). --flow 와 함께 적으면 처음부터 다시 셈한다")
    ap.add_argument("--flow", help="받은 flow 폴더")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")             # 윈도우에서 표를 파일로 받으면 cp949 라 '−' 에서 멈춘다
    if bool(a.paths) != bool(a.flow):
        print("--paths 와 --flow 는 함께 적는다")
        return 2
    print(report(recount(a.paths, a.flow) if a.paths else filter(None, each(os.path.join(a.dir, ROWS))), time.time()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
