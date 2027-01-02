#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""ob_tide — 시간이나 퍼센트가 아니라 흐름(체결과 호가)을 보고 사고팔았으면 얼마였을지를 적는다(기록만).
**주문 코드가 없고, 매매 프로그램은 이 파일을 부르지 않는다.** 탐지기(ob_probe)가 4시간이 끝난 신호마다 체결을 다 받은 뒤에 셈해 한 줄로 적고, 아침 글에 붙일 줄을 09:00 앞에 적어 둔다.

왜 있나
  사용자 2026-12-31 저녁: "몇프로에 도달했을때 시간이 얼마고 이런건 너무 구시대적이지 않나? 어떤 미세예민 지표가 고점을 찍고 내려올 때 이렇게 바뀌면 판다라던지 이런 흐름을 읽어야지."
  제3세션 그날 저녁: "실매매 규칙은 유지하고 기록으로 먼저 검증" · "각각 분리해서 검증한다. A 기존보다 빠른 흐름 약화 매도, B 매수세가 유지될 때 기존 매도 보류, C 10분 미갱신 조건 제거, D 위 조건 결합" ·
  "기존 매수 신호가 켜져 있어도 흐름이 무너졌을 때 매도할 수 있는 경우를 반드시 별도로 측정한다" · "매수에도 반대 방향의 동일 지표를 진입 직전부터 확인한다" · "미래 고점을 미리 아는 계산은 금지한다".
  12/31 아침까지 +0.5%(수수료를 빼고) 넘게 갔다가 잃고 끝난 신호 15번 가운데 13번은 사는 신호가 켜져 있어서 지금의 꺾임 규칙이 듣지 않은 것이었다.

토막 (제3세션 "고정 시간 외에 동일 체결 건수와 동일 누적 거래대금 단위의 변화도 비교한다")
  앞과 뒤를 시간이 아니라 **거래대금**으로 끊어 댄다. 한 토막 = 살 때의 평소 1분어치(직전 30분의 1분 평균 거래대금)가 거래될 때까지. 몰릴 때는 15초, 뜸할 때는 5분까지(5초 칸으로 세므로 그보다 잘게도 길게도 하지 않는다).
  고점을 만든 토막 = 고점에서 거꾸로 한 토막, 앞 토막 = 거기서 다시 거꾸로 한 토막, 지금 토막 = 지금에서 거꾸로 한 토막(고점보다 앞으로는 가지 않는다). A 는 토막을 60초로도, 체결 30건으로도 재 본다.

표시 여섯 (제3세션이 적어 준 여섯을 하나씩 옮겼다. 고점 = 산 뒤 지금까지 가장 높았던 매수 1호가를 처음 읽은 때. 값은 1호가의 가운데로 잰다)
  tired   사는 힘에 견줘 덜 오름: 고점을 만든 토막에서 산 금액에 견준 오른 폭이 앞 토막의 LESS(반) 밑이다. "대량 매수에도 못 오른다" 를 재는 첫째 것이다.
  easy    파는 힘에 견줘 더 내림: 고점 뒤로 판 금액에 견준 내린 폭이, 고점을 만들 때 산 금액에 견준 오른 폭의 EASE(두) 배 위다.
  dull    그만큼 더 사도 새 고점 없음: 고점 뒤로 산 금액이 고점을 만든 토막의 산 금액만큼 쌓였다.
  wall    매도벽이 다시 참: 지금 토막의 매도 15단 잔량 평균이 고점을 만든 토막의 1.25배 위(고점 뒤 1분까지는 1.08배. 두 값 모두 ob_cause 의 것이다).
  thin    매수벽이 안 차오름: 지금 토막의 매수 15단 잔량 평균이 고점을 만든 토막의 0.8배 밑(1분까지는 0.93배).
  flip    파는 쪽으로 넘어감: 지금 토막에서 판 쪽이 산 쪽의 HIT(두) 배 위인데, 고점을 만든 토막에서는 그렇지 않았다.
  체결을 견주는 넷(tired · easy · dull · flip)은 견줄 체결이 평소 1분어치의 SOME(10분의 1)은 되어야 안다. 모자라면 모른다로 둔다. 처음에는 판 체결이 하나도 없이 호가만 내려도 easy 가 켜져 넷을 채웠다(제3세션 12/31 밤. 1원만 팔려도 그랬다).
  bare    판 체결이 거의 없이 내림: 고점보다 내렸는데 그동안 판 금액이 그만큼도 안 된다. 파는 힘에 밀린 것이 아니라 호가가 물러난 것이라, **여섯에 넣지 않고** 따로 적기만 한다.
  여섯 가운데 **넷 이상**이면 꺾였다. 하나까지만 켜져 있으면(그리고 다섯은 알면) 흐름이 살아 있다. 모르는 것(읽은 것이 모자라다 · 체결을 다 받지 못했다)은 켜지지 않은 것으로 친다.
  그때까지 알 수 있던 것만 본다: 고점은 그때까지의 고점이고, 체결은 끝난 5초 칸만이고, 고점 뒤로 15초(세 번 읽기)는 지나야 본다.

파는 쪽 (손절 −1% · 4시간은 어디서나 지금 그대로다. +0.2% 밑에서는 흐름을 보지 않는다 — 떨어질 때 먼저 파는 것은 ob_cause 가 따로 잰다)
  A  꺾이면 먼저 팔기: +0.2% 위에서 여섯 가운데 넷이 켜지면 **사는 신호가 켜져 있어도** 판다. 신호가 켜져 있던 것과 꺼져 있던 것을 따로 낸다.
  B  살아 있으면 더 들기: 지금의 법이 꺾였다고 파는 때(신호가 꺼졌고 고점에서 −0.3%, 또는 10분째 새 고점이 없음)에 흐름이 살아 있으면 팔지 않는다. 고점에서 DEEP(0.6%) 내려오거나 +0.2% 밑이 되면 판다.
  C  10분 규칙 빼기: 10분째 새 고점이 없다는 까닭으로는 팔지 않는다. 나머지는 지금 그대로다.
  D  셋 다.
사는 쪽 (제3세션 "매수에도 반대 방향의 동일 지표를")
  직전 10분 가운데 매도 1호가가 가장 낮았던 때를 저점으로 놓고, 산 쪽과 판 쪽 · 매수벽과 매도벽 · 오름과 내림을 바꿔 같은 여섯을 본다. 넷 이상이고 매도 1호가가 그 저점보다 올라와 있으면 흐름이 위로 돌아섰다.
  E  돌아선 분에만 사기: 사는 신호가 켜져 있고 흐름도 돌아선 분에만 산다(다시 살 때도 본다). 파는 법은 지금 그대로다.      F  E 처럼 사서 D 로 판다.

재기 전에 정한 것(2026-12-31 저녁 7시 반, SOME 만 그날 밤 9시 반. 고점이나 저점 뒤에 체결이 어떻게 바뀌는지는 아무도 세어 보지 않은 때다 — 이 파일이 서버에 올라간 적이 없다)
  으뜸은 파는 쪽과 사는 쪽에 하나씩, 둘이다:
    파는 쪽   **A 로 지금보다 먼저 판 것들의, 그때 판 것 − 지금처럼 둔 것(처음 산 것만, 한 번 평균).**
    사는 쪽   **흐름이 돌아선 분에 산 것들의 한 번 평균 − 지금처럼 산 것들의 한 번 평균(둘 다 다시 산 것까지, 지금의 법으로 판 것).**
  B · C · D · F, 표시의 수와 하나하나, 60초 · 30건 토막, 하루 손익, 흐름이 꺾여 판 뒤에는 새 신호에만 다시 사기는 참고다.
  1/1 09:00 KST(TIDE_FROM)부터 산 것 가운데 4시간을 끝까지 보았고 체결을 다 받은 것만 센다. 말하는 기준은 ob_paths 와 같다(14일 · 30번 · 오차의 세 배).
  그 앞(12/28 09:00 ~)의 것도 적어 둔 호가와 체결로 되짚어 셈하지만 **참고로만** 낸다. 규칙을 정한 뒤에 셈했어도, 그날들의 9시 글을 보고 나온 물음이기 때문이다. 되짚은 것은 새로 끝난 것 뒤에도 적히므로, 표는 적힌 차례가 아니라 산 차례로 낸다(ordered).
  LESS · EASE · HIT 는 반과 두 배라는 둥근 수이고, 잔량의 문턱은 ob_cause 가 잔량만 보고 정한 것을 그대로 쓴다. 넷은 지어낸 시장에서 골랐다: 힘이 몇 분에 걸쳐 세졌다 약해지는 시장에서 표시가 둘 켜진 때는
  아직 오를 힘이 남아 있었고(그 뒤의 기대가 +0.12%), 셋이면 반반이었고(0.00%), 넷이면 꺾인 뒤였다(−0.11%. 고점에서 4분쯤 뒤, 0.19% 밑이다. SOME 을 0.05 나 0.25 로 해도 −0.10 · −0.13% 다). 진짜 기록의 결과를 보고 고른 것은 없다. 결과를 보고 바꾸면 그날부터 다시 센다. 여기서 무엇이 나와도 저절로 바뀌지 않는다.

읽을 때 조심할 것
  A 로 판 뒤에도 사는 신호가 켜져 있으면 1분 안에 다시 산다. 그때마다 호가 차이와 수수료(합쳐 0.3% 안팎)를 또 낸다: 한 번의 차이가 좋아도 하루는 나빠질 수 있다. 그래서 하루 손익과, 그렇게 판 뒤에는 새 신호에만 다시 산 것을 함께 낸다.
  E 는 덜 사므로 하루 손해는 저절로 준다. 한 번 평균과 함께 읽는다.
  '넘게 갔다가 잃고 끝난 것' 은 뒤를 보고 고른 것이다. 그것만 골라 보면 어떤 법이든 먼저 파는 쪽이 좋아 보인다.
  스물 몇 가지를 늘어놓았으니 한둘은 우연으로도 좋아 보인다.
  적혀 있지 않아 재지 못하는 것: 1호가의 잔량(그래서 Microprice 와 정밀한 OFI 는 못 낸다), 5초 안의 차례, 같은 값에서 몇 번 다시 찼는지, 벽이 먹혔는지 걷혔는지(위아래 15단의 합만 5초마다 적혀 있다).
  실제로 쓰려면 매매 프로그램이 체결도 읽어야 한다(지금은 호가와 현재가만 읽는다).

미리 아는 것
  값의 모양으로만 꼭대기를 보는 법들은 12/31 아침까지 지금의 법과 한 번에 ±0.03%p 안에서 같았다. 손절 쪽에서 체결까지 본 것(ob_cause 의 cause)의 첫날은 −0.08%p(36번)였다. 좋게 나올 것이라고 볼 근거는 아직 없다.
  지어낸 시장으로 본 셈의 됨됨이(진짜 시세가 아니다):
    앞의 모든 것을 알아도 다음이 오를지 내릴지 반반인 시장 3,986번에서 파는 쪽 으뜸은 +0.03%p(오차 0.03), 사는 쪽 으뜸은 +0.01(오차 0.02)로 둘 다 0 이고, B · C · D 도 0.01 안쪽이다. 없는 것을 지어내지 않는다.
    힘이 몇 분에 걸쳐 세졌다 약해지는 시장 1,137번: 사는 쪽 +0.38(오차 0.03, 하루 −96 → +496원). 그런데 파는 쪽은 **−0.11**(오차 0.05)이다. 넷이 켜진 뒤의 기대는 −0.07% 로 맞게 읽었지만, 지금의 법은 잘못되면 거기서 끊고
    잘되면 따라가므로 그만한 힘으로는 기다리는 쪽이 낫다. 힘이 몇 분 서 있다가 갑자기 뒤집히는 시장 1,058번: 사는 쪽 +0.14(오차 0.03), 파는 쪽 +0.07(오차 0.04). 사는 체결은 많은데 누가 계속 내놓아 못 오르다가 내리는
    시장(제3세션이 그린 모습) 1,094번: 사는 쪽 +0.04(오차 0.03), 파는 쪽 +0.04(오차 0.03). **먼저 파는 것으로 버는 것은 정말 힘이 있는 시장에서도 한 번에 0.1% 안쪽이고, A 의 하루는 어느 시장에서도 뚜렷이 나아지지 않았다.**
    같은 힘이면 사는 데 쓰는 쪽이 컸다. 지어낸 시장의 성질일 뿐 진짜 시세가 그렇다는 증거는 아니다.

쓰기 (파일은 탐지기의 폴더에 있다: tide.jsonl 하나에 한 줄. 아침 글에 붙일 줄은 ob_cause 의 cause.txt 뒤에 이어 적는다)
  python3 ob_tide.py                                        지금까지 적은 것의 표
  python ob_tide.py --paths 받은폴더/paths --flow 받은폴더/flow       적어 둔 호가(paths/raw)와 체결(flow)로 처음부터 다시 셈한 표. 서버에서 말고, 내려받은 PC 에서 한다. 이 파일과 ob_cause.py · ob_paths.py · ob_pilot.py 가 한 폴더에 있으면 된다.
  한 줄의 꼴: out = {법: [판 초, 까닭, 수수료 뺀 %]}(처음 산 것. 까닭 flow = 흐름이 꺾임, late = 더 들다 내려옴), again = {법: [그 뒤 다시 산 것들(ob_paths 와 같다), a · d 에는 새 신호에만 다시 산 것들도]},
      buy = {e · f: [처음 신호에 샀나, 그 뒤에 산 것들]}, tries = {표시의 수(또는 bare): 지금의 법이 들고 있는 동안 그만큼 켜진 첫 [초, 그때 팔면 순이익 %, 사는 신호가 켜져 있었나]},
      broke = A 가 처음 판 [초, {표시: 1 · 0 · null(모른다)}, 신호가 켜져 있었나, 고점에서 팔았으면 순이익 %], ended = 지금의 법이 꺾였다고 판 때의 [켜진 수, 아는 수, 10분 규칙으로 판 것인가],
      mirror = 살 때 [돌아서 있었나, {거울 표시}](주문을 낸 읽기까지의 것으로만 본다), lag = 주문을 내고 몇 초 뒤에야 체결을 확인했나(제때 확인한 것에는 없다. 있으면 표에 넣지 않고 따로 센다 — ob_cause 의 사는 쪽 표와 같다), peak = 지금의 법으로 판 때까지의 고점에서 팔았으면 순이익 %, went = [처음 +0.5%(수수료를 빼고)에 간 초, 처음 −1% 에 간 초], flow = 체결을 다 받았나.
"""
import argparse
import bisect
import gzip
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ob_cause as oc  # noqa: E402  (자리 셋에 차례로 사 보는 표의 틀과 '간 것' 의 뜻을 그대로 쓴다)

op, ob = oc.op, oc.ob
TIDE_FROM = op.START + 4 * 86400                             # 1/1 09:00 KST. 이때부터 산 것으로만 센다(맨 위). 그 앞의 것은 참고
BIN, SHORT, LONG, USUAL = oc.BIN, 3, 60, 360                 # 체결 한 칸(초) · 토막의 가장 짧은 길이와 가장 긴 길이(칸: 15초 ~ 5분) · 평소를 재는 길이(칸: 30분)
MINUTE, TRADES = 12, 30                                      # 다르게 재는 토막: 60초(칸) · 체결 30건
BACK = 600                                                   # 사기 앞 이만큼(초) 안에서 저점을 찾는다
LESS, EASE, HIT = 0.5, 2.0, oc.HIT                           # 오르는 힘이 앞 토막의 이만큼(배) 밑 · 내리는 힘이 오르던 힘의 이만큼(배) 위 · 판 쪽이 산 쪽의 이만큼(배) 위
SOME = 0.1                                                   # 체결을 견주려면 그것이 평소 1분어치의 이만큼(배)은 되어야 한다. 모자라면 모른다
NEED, CALM, KNOWN = 4, 1, 5                                  # 여섯 가운데 이만큼 켜지면 꺾였다 · 이만큼까지만 켜져 있으면(그리고 이만큼은 알면) 흐름이 살아 있다
DEEP = 0.006                                                 # 흐름이 살아 있어도 고점에서 이만큼 내려오면 더 들지 않는다
SIGNS = {                                                    # {표시: (고점 뒤에 읽을 이름, 거울 = 저점 뒤에 읽을 이름)}
    "tired": ("사는 힘에 견줘 덜 오름", "파는 힘에 견줘 덜 내림"),
    "easy": ("파는 힘에 견줘 더 내림", "사는 힘에 견줘 더 오름"),
    "dull": ("그만큼 더 사도 새 고점 없음", "그만큼 더 팔아도 새 저점 없음"),
    "wall": ("매도벽이 다시 참", "매수벽이 다시 참"),
    "thin": ("매수벽이 안 차오름", "매도벽이 안 차오름"),
    "flip": ("파는 쪽으로 넘어감", "사는 쪽으로 넘어감"),
}
SHOWN = dict(SIGNS, bare=("판 체결이 거의 없이 내림", "산 체결이 거의 없이 오름"))      # 여섯과, 여섯에 넣지 않고 따로 적기만 하는 것
RIDES = {                                                    # {이름: (바꾸는 것, 흐름이 위로 돌아선 분에만 사나, 흐름이 꺾여 판 뒤에는 새 신호에만 다시 사나, 처음 산 것만 보나, 토막을 재는 법)}
    "base": ("", 0, 0, 0, "won"), "a": ("a", 0, 0, 0, "won"), "b": ("b", 0, 0, 0, "won"), "c": ("c", 0, 0, 0, "won"), "d": ("abc", 0, 0, 0, "won"),
    "a2": ("a", 0, 1, 0, "won"), "d2": ("abc", 0, 1, 0, "won"), "e": ("", 1, 0, 0, "won"), "f": ("abc", 1, 0, 0, "won"),
    "a60": ("a", 0, 0, 1, "sec"), "a30": ("a", 0, 0, 1, "n"),
}
SELLS = {"a": "A 꺾이면 먼저 팔기", "b": "B 살아 있으면 더 들기", "c": "C 10분 규칙 빼기", "d": "D 셋 다"}
BUYS = {"e": "흐름이 돌아선 분에만 사기", "f": "거기에 D로 팔기"}
ROWS, TITLE = "tide.jsonl", "흐름(체결 · 호가)을 보고 사고팔면"      # 탐지기의 폴더에 적는 것 · 아침 글에서의 이름
COUNTS = ("0 ~ 1개", "2 ~ 3개", "4개 이상")


# ---------------------------------------------------------------- 계산(파일 · 네트워크 없음)
class Tape(object):
    """그동안의 체결(5초 칸마다)을 앞에서부터 더해 둔 것. bins = ob_probe 의 flow 파일의 것, full = 사기 30분 앞까지 다 받았나."""

    def __init__(self, bins, full):
        self.at, self.full = [b[0] for b in bins], bool(full)
        self.buy, self.sell, self.won, self.n = [0], [0], [0], [0]
        for b in bins:
            for xs, x in ((self.buy, b[1]), (self.sell, b[2]), (self.won, b[1] + b[2]), (self.n, b[3] + b[4])):
                xs.append(xs[-1] + x)

    def sums(self, lo, hi):
        """lo 째 칸부터 hi 째 칸 앞까지의 (산 쪽, 판 쪽) 금액."""
        a, b = bisect.bisect_left(self.at, lo), bisect.bisect_left(self.at, hi)
        return self.buy[b] - self.buy[a], self.sell[b] - self.sell[a]

    def usual(self, sec):
        """sec 초까지 끝난 칸들로, 직전 30분의 1분 평균 거래대금(산 쪽 + 판 쪽)."""
        end = int(sec // BIN)
        return sum(self.sums(end - USUAL, end)) * MINUTE / float(USUAL)

    def piece(self, end, clock, usual):
        """end 째 칸 앞에서 끝나는 토막의 첫 칸(맨 위 '토막'). 거꾸로 세어 한 단위가 찰 때까지, 짧아도 SHORT 칸 길어도 LONG 칸."""
        if clock == "sec":
            return end - MINUTE
        xs, unit, j = self.won if clock == "won" else self.n, usual if clock == "won" else TRADES, bisect.bisect_left(self.at, end)
        i = bisect.bisect_right(xs, xs[j] - unit, 0, j + 1) - 1      # xs[i] = i 째 앞까지의 합. i 째부터의 합이 unit 이 되는 가장 뒤의 것
        return min(end - SHORT, max(end - LONG, end if i == j else self.at[i] if i >= 0 else end - LONG))


def lit(saw):
    """여섯 가운데 켜진 수. 모르는 것은 켜지지 않은 것이다."""
    return sum(saw[k] or 0 for k in SIGNS)


def known(saw):
    return sum(saw[k] is not None for k in SIGNS)


def less(a, b):
    """a − b. 같은 값이면(셈의 끝자리만 다르면) 0."""
    return 0.0 if abs(a - b) <= ob.TOL * abs(b) else a - b


class Ride(op.Chain):
    """처음 산 것부터 4시간 끝까지, RIDES 의 k 대로 사고팔기를 이어 간 것. 손절 · 꺾임 · 4시간은 실제로 쓰는 법(op.leave) 그대로이고, 여기서는 그 사이만 바꾼다."""

    def __init__(self, look, k):
        op.Chain.__init__(self, look.rules["base"], False)
        h = look.head
        self.look, self.k, (self.how, self.picky, self.wait, self.once, self.clock) = look, k, RIDES[k]
        self.first, self.lost = True, -1e18                  # first = 처음 신호에 샀나(picky 만 아닐 수 있다), lost = 새 신호를 기다리면, 판 초
        self.leg = dict(self.hold(0.0, h["entry"], ((h.get("sig") or {}).get("score") or 0.0, look.run or 0.0)), paid=h["paid"])

    def hold(self, sec, ask, sig):
        """sec 초에 ask 에 산 것. i = 고점을 몇 째로 읽었나, kept = 꺾였는데 흐름이 살아 있어 더 든 적이 있나(새 고점이 나면 지운다), usual = 살 때의 평소 1분."""
        return {"sec": sec, "ask": ask, "top": 0.0, "t_top": sec, "i": 0, "kept": False, "sig": sig, "usual": self.look.tape.usual(sec)}

    def tick(self, sec, bb, ask, blind, strong, off, sig):
        g = self.leg
        if g:
            if bb > g["top"]:
                g.update(top=bb, t_top=sec, i=len(self.look.at) - 1, kept=False)
            why = op.leave(self.r, bb, g["ask"], sec - g["sec"], g["top"], 0.0 if "c" in self.how else sec - g["t_top"], strong, off, 0.0, 0)
            if why in (None, "turn"):
                why = self.read(g, why, sec, bb, strong)
            if why:
                self.got.append(self.line(sec, why, bb))
                self.leg, self.lost = None, sec if self.wait and why == "flow" else -1e18
        if sig and self.leg is None and sec < op.PATH_SEC and sig[1] >= self.lost and not (self.once and self.got) and (not self.picky or self.look.rising(sec)[0]):
            self.leg = self.hold(sec, ask, sig)

    def read(self, g, why, sec, bb, strong):
        """지금의 법이 아직 안 팔거나(None) 꺾였다고 팔려는(turn) 때에 흐름을 읽는다 → 파는 까닭 또는 None. 처음 산 것을 지금의 법으로 든 동안의 모습은 Look 에 적어 둔다."""
        floor, deep, look = g["ask"] * (1 + op.BASE["fade_min"]) * (1 - ob.TOL), bb <= g["top"] * (1 - DEEP) * (1 + ob.TOL), self.look
        if why is None and g["kept"] and (deep or bb < floor):
            return "late"
        watch = self.k == "base" and not self.got
        if why is None and (bb < floor or bb >= g["top"] * (1 - ob.TOL)) or not (watch or "a" in self.how or "b" in self.how):
            return why
        saw = look.turned(sec, g["i"], 1, g["usual"], self.clock)
        n = lit(saw)
        if watch:
            if why:
                look.ended = [n, known(saw), int(bb > g["top"] * (1 - op.BASE["fade_gap"]) * (1 + ob.TOL))]
            for j in [str(x) for x in range(2, n + 1)] + ["bare"] * (saw["bare"] or 0) if why is None else ():
                look.tries.setdefault(j, [sec, round(look.net(bb), 4), int(strong)])
        elif why is None:
            if "a" in self.how and n >= NEED:
                if self.k == "a" and not self.got:
                    look.broke = [sec, saw, int(strong), round(look.net(g["top"]), 4)]
                return "flow"
        elif "b" in self.how and n <= CALM and not deep and known(saw) >= KNOWN:
            g["kept"] = True
            return None
        return why

    def line(self, sec, why, bb):
        got = op.Chain.line(self, sec, why, bb)
        if "paid" in self.leg:                               # 처음 산 것은 실제로 낸 돈으로
            got[4] = round(self.look.net(bb), 4)
            if self.k == "base":
                self.look.peak = round(self.look.net(self.leg["top"]), 4)
        return got


class Look(op.Trace):
    """적어 둔 4시간(ob_paths 의 raw 한 파일)과 그동안의 체결을 처음부터 먹인다 → 법마다 언제 얼마에 팔렸을지와 그때의 표시들."""

    def __init__(self, head, tape):
        op.Trace.__init__(self, dict(head), {"base": op.RULES[op.SELL]})
        self.tape, self.memo = tape, {}                      # memo = 이 읽기에서 이미 읽은 흐름
        self.at, self.mid, self.asks, self.books = [], [], [], ([0.0], [0.0])      # 읽은 초 · 1호가의 가운데 · 매도 1호가 · 매수 15단과 매도 15단 잔량을 앞에서부터 더한 것
        self.tries, self.broke, self.ended, self.mirror, self.peak, self.goal = {}, None, None, None, None, None      # row 에 적는 것
        self.out["runs"] = None                              # Trace.tick 이 판 뒤의 것들(again)에게 하듯 읽을 때마다 불러 준다
        self.again = {("runs", k): Ride(self, k) for k in RIDES}

    def tick(self, x):
        if self.full:
            return
        if self.mirror is None and x[0] > 0:                 # 주문을 낸 뒤 처음 읽은 것이다. 살 때의 흐름은 그 앞의 것으로만 본다
            fits, saw = self.rising(0.0)
            self.mirror = [int(fits), saw]
            for c in self.again.values():
                if c.picky and not fits:
                    c.first, c.leg = False, None
        self.at.append(x[0])
        self.mid.append((x[1] + x[2]) / 2.0)
        self.asks.append(x[2])
        for xs, size in zip(self.books, x[3:5]):
            xs.append(xs[-1] + size)
        self.memo = {}
        op.Trace.tick(self, x)
        if self.goal is None and self.n and self.net(x[1]) >= oc.GOAL - 0.0025:      # 여유는 ob_paths 의 꼭대기 표(PEAKS)와 같다
            self.goal = x[0]

    def mean(self, i, lo, hi):
        """lo 초 뒤 hi 초까지 읽은 잔량(i = 0 매수 · 1 매도)의 평균. 읽은 것이 셋이 안 되거나 있어야 할 것의 반이 안 되면 None."""
        a, b, xs = bisect.bisect_right(self.at, lo), bisect.bisect_right(self.at, hi), self.books[i]
        return (xs[b] - xs[a]) / (b - a) if b - a >= max(3, (hi - lo) / (2.0 * BIN)) else None

    def then(self, k):
        """k 째 칸이 시작할 때의 1호가 가운데. 그 앞 10초 안에 읽은 것이 없으면 None."""
        j = bisect.bisect_right(self.at, k * BIN + op.SAME) - 1
        return self.mid[j] if j >= 0 and self.at[j] > (k - 2) * BIN else None

    def turned(self, sec, i, side, usual, clock="won"):
        """i 째로 읽은 고점(side 1) · 저점(side −1) 뒤로 흐름이 바뀌었나 → {표시: 1 · 0 · None(모른다)}(맨 위 '표시 여섯').
        sec = 지금(체결은 그때까지 끝난 칸만), usual = 평소 1분. 저점이면 산 쪽과 판 쪽, 매수벽과 매도벽, 오름과 내림을 바꿔 읽는다."""
        key = i, side, usual, clock
        if key in self.memo:
            return self.memo[key]
        saw = self.memo[key] = dict.fromkeys(SHOWN)
        at, now, tape, (up, down) = self.at[i], self.at[-1], self.tape, (0, 1) if side > 0 else (1, 0)      # up = 고점(저점)을 만든 쪽, down = 그 맞은쪽
        top, end = int((at + BIN / 2.0) // BIN), int(sec // BIN)      # 고점을 읽은 때와 가장 가까운 칸 사이. 이 칸부터가 고점 뒤의 것이다
        if len(self.at) - 1 - i < SHORT or end - top < SHORT:
            return saw
        a, last = tape.piece(top, clock, usual), max(top, tape.piece(end, clock, usual))      # 고점을 만든 토막과 지금 토막의 첫 칸
        b = tape.piece(a, clock, usual)                      # 그 앞 토막의 첫 칸
        if tape.full:
            before, made, late, since = (tape.sums(*x) for x in ((b, a), (a, top), (last, end), (top, end)))
            p0, p1, p2, fell = self.then(b), self.then(a), self.mid[i], side * less(self.mid[i], self.mid[-1])
            rose = None if p1 is None else side * less(p2, p1)      # 고점을 만든 토막에서 오른 폭
            some = lambda *won: 0 < sum(won) >= SOME * usual * (1 - ob.TOL)      # noqa: E731  (견줄 만큼 체결되었나)
            if None not in (p0, p1):
                was = side * less(p1, p0)
                if was <= 0:                                 # 앞 토막에서 오르지 않았으면 덜 오른 것이 아니다
                    saw["tired"] = 0
                elif some(before[up]) and some(made[up]):
                    saw["tired"] = int(rose * before[up] <= LESS * was * made[up] * (1 + ob.TOL))
            if some(made[up]):
                saw["dull"] = int(since[up] >= made[up])
                if rose is not None and rose > 0 and (fell <= 0 or some(since[down])):
                    saw["easy"] = int(fell > 0 and fell * made[up] >= EASE * rose * since[down] * (1 - ob.TOL))
            if some(*late) and some(*made):
                saw["flip"] = int(late[down] >= HIT * late[up] and made[down] < HIT * made[up])
            saw["bare"] = int(fell > 0 and not some(since[down]))
        thin, thick = oc.YOUNG if now - at <= oc.WIN + op.SAME else (oc.THIN, oc.THICK)
        for name, j in (("wall", down), ("thin", up)):
            x, y = self.mean(j, at - BIN * (top - a), at), self.mean(j, max(at, now - BIN * (end - last)), now)
            if x and y is not None:
                saw[name] = int(round(y / x, 3) >= thick if name == "wall" else round(y / x, 3) <= thin)
        return saw

    def rising(self, sec):
        """지금 사면 흐름이 위로 돌아선 뒤에 사는 것인가 → (그런가, 표시들). 직전 BACK 초의 가장 낮은 매도 1호가(가장 싸게 살 수 있던 때)를 저점으로 보고, 고점의 거울로 읽는다."""
        lo = bisect.bisect_left(self.at, self.at[-1] - BACK) if self.at else 0
        if lo == len(self.at):
            return False, dict.fromkeys(SHOWN)
        i = min(range(lo, len(self.at)), key=self.asks.__getitem__)      # 같은 값이면 먼저 것
        saw = self.turned(sec, i, -1, self.tape.usual(sec))
        return lit(saw) >= NEED and self.asks[-1] > self.asks[i] * (1 + ob.TOL), saw

    def row(self):
        """끝난 것의 한 줄(맨 위 '한 줄의 꼴')."""
        h, legs = self.head, {k: self.legs(c) for (_runs, k), c in self.again.items()}
        out = {k: h[k] for k in ("id", "kind", "m", "t", "blind_until") if k in h}
        out.update(at={"on": h.get("at", {}).get("on")}, sig={"score": (h.get("sig") or {}).get("score")}, full=self.full, hole=round(self.hole, 1), flow=int(self.tape.full), rest=1,
                   out={k: legs[k][0][2:5] for k in ("base",) + tuple(SELLS) + ("a60", "a30")}, again={k: [legs[x][1:] for x in (k, k + "2") if x in legs] for k in ("base",) + tuple(SELLS)},
                   buy={k: [int(self.again["runs", k].first), legs[k][self.again["runs", k].first:]] for k in BUYS},
                   tries=self.tries, broke=self.broke, ended=self.ended, mirror=self.mirror, peak=self.peak, went=[self.goal, (self.lv.get("-1") or [None])[0]])
        return dict(out, lag=op.lag(h)) if op.lag(h) else out


def walk(lines, tape, make=None):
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
            look = (make or Look)(x["head"], tape)
        else:
            return
        if n % 50 == 0:
            yield None
    if look is not None and look.n:
        yield look.row()


class Tide(oc.Choice):
    """적은 줄을 하나씩 **산 차례로** 더해(add) 글로 낸다(lines): 지금의 법과 다르게 판 것만의 한 번 차이(A ~ D), 흐름이 위로 돌아선 분에만 산 것과 지금처럼 산 것, 다시 사는 것까지의 하루."""
    ways, field = {"base": "지금 그대로", "a": "A", "b": "B", "c": "C", "d": "D", "a2": "A, 그렇게 판 뒤에는 새 신호에만 다시", "d2": "D, 그렇게 판 뒤에는 새 신호에만 다시", "e": BUYS["e"], "f": BUYS["f"]}, "buy"
    lack, tell = "체결이 모자라 뺀 것", ("base",) + tuple(SELLS) + tuple(BUYS)      # tell = 아침 글에 적는 하루

    def __init__(self, now, since=TIDE_FROM, until=1e18):
        oc.Choice.__init__(self, now, since, until)
        self.last, self.sums = 0.0, {}                       # last = 더한 것 가운데 가장 늦게 산 때, sums = {법: [막은 손실, 놓친 이익](지금처럼 둔 것과의 차이, %)}

    def take(self, r):
        if r["t"] < self.last - 86400:                       # 자리에 차례로 사 보는 셈(ob_paths.Line)은 하루까지만 맞춰 준다. 그보다 어긋나면 틀린 하루가 조용히 나오므로 멈춘다
            raise ValueError("산 차례로 더해야 한다")
        self.last = max(self.last, r["t"])
        oc.Choice.take(self, r)

    def bought(self, r, k):
        if k in BUYS:                                        # 처음 신호에 샀으면 그것은 저마다의 법으로 판 것이다
            return op.chosen(dict(r, out={op.SELL: r["out"]["base" if k == "e" else "d"]}), k)
        return op.brief(r, k[0], k.endswith("2")) if k != "base" else op.brief(r, k, False)

    def count(self, r):
        t, out, base = r["t"], r["out"], r["out"]["base"]
        for k, got in out.items():
            if got != base:                                  # 지금의 법과 다르게 팔았다
                x = got[2] - base[2]
                self.drop(("다름", k), t, x)
                self.sums.setdefault(k, [0.0, 0.0])[x < 0] += x
        for n, (_sec, got, _strong) in r["tries"].items():
            self.drop(("표시", n), t, got - base[2])
        if r["broke"]:
            _sec, saw, strong, top = r["broke"]
            x = out["a"][2] - base[2]
            self.drop(("신호", strong), t, x)
            self.drop(("높이",), t, r["peak"] - base[2], top - out["a"][2])
            for k, on in saw.items():
                self.drop((k, bool(on)), t, x)
        if r["ended"]:
            n, _known, still = r["ended"]
            self.drop(("꺾임", many(n)), t, 100.0 * still)
        if r["peak"] >= oc.GOAL - 0.0025 and base[2] <= 0:   # 많이 올랐다가 잃고 끝난 것(뒤를 보고 고른 것이다)
            self.drop(("되돌림",), t, base[2], out["a"][2], out["d"][2])
        (first, legs), went, (fits, saw) = r["buy"]["e"], 100.0 * oc.reached(r), r["mirror"]
        for key, xs in ((("산 것", 0), [base[2]] + [x[4] for x in r["again"]["base"][0]]), (("산 것", 1), [base[2]] * first + [x[4] for x in legs])):
            for x in xs:
                self.drop(key, t, x)
        for key in [("살 때", fits), ("살 때 수", many(lit(saw)))] + [("살 때 " + k, bool(on)) for k, on in saw.items() if on is not None]:
            self.drop(key, t, base[2], went)

    def head_line(self):
        """으뜸 하나(맨 위): 흐름이 꺾여 지금보다 먼저 판 것들의, 그때 판 것 − 지금처럼 둔 것."""
        p = self.piles.get(("다름", "a"), (None,))[0]
        return p and p.error() + (len(p),)

    def buy_line(self):
        """으뜸 둘: 흐름이 위로 돌아선 분에만 산 것들 − 지금처럼 산 것들(다시 산 것까지, 지금의 법으로 판 한 번 평균). 한쪽이 없으면 None."""
        return op.apart(*(self.piles.get(("산 것", x), (op.Pile(),))[0] for x in (1, 0)))

    def gap(self, *key):
        """'+0.01%p(45)'. 없으면 '-'."""
        return "%+.2f%%p(%d)" % (self.piles[key][0].mean(), len(self.piles[key][0])) if key in self.piles else "-"

    def each_buy(self):
        """'돌아선 분에 산 45번 -0.18% ↔ 지금처럼 산 130번 -0.25%'."""
        return " ↔ ".join("%s %s" % (name, "%d번 %+.2f%%" % (len(self.piles[key][0]), self.piles[key][0].mean()) if key in self.piles else "0번") for key, name in ((("산 것", 1), "돌아선 분에 산"), (("산 것", 0), "지금처럼 산")))

    def slots(self, ways):
        return " · ".join("%s %s(모두 %d번)" % (self.ways[k], self.daily(k), self.line[k, False].done().n) for k in ways)

    def brief(self):
        """규칙을 정하기 앞의 것을 되짚은 것(참고)을 한 줄로."""
        return "· (참고) %s ~ %s의 %d번을 되짚으면: A %s · B %s · C %s · D %s | %s | 하루에: %s" % (
            (op.since_text(self.start), op.since_text(self.until), self.n) + tuple(self.gap("다름", k) for k in SELLS) + (self.each_buy(), self.slots(("base", "a", "d") + tuple(BUYS))))

    def lines(self, full=False, title=TITLE):
        dot, head = " " if full else "·", self.head(full, title)
        if not self.n:
            return [head] if self.left() else []
        c, buy = self.head_line(), self.buy_line()
        out = [head + ". 처음 산 것 가운데 지금의 법과 다르게 판 것만, 그것 − 지금처럼 둔 것(한 번에): " + " · ".join("%s %s" % (name, self.gap("다름", k)) for k, name in SELLS.items())]
        if full:
            out += self.more()
        if c:
            out.append("%s 으뜸 '%s': 먼저 판 %d번, 한 번에 %s | 사는 신호가 켜져 있어 지금의 법이 못 팔던 것 %s · 꺼져 있던 것 %s | 막은 손실 %s · 놓친 이익 %s | 토막을 60초로 재면 %s · 체결 %d건으로 재면 %s" % (
                dot, SELLS["a"], c[3], op.verdict(c), self.gap("신호", 1), self.gap("신호", 0), op.won(self.sums["a"][0]), op.won(self.sums["a"][1]), self.gap("다름", "a60"), TRADES, self.gap("다름", "a30")))
        out.append("%s 으뜸 '%s': 한 번에 %s%s | 처음 신호 때 돌아서 있던 것 %s ↔ 그 밖 %s" % (dot, BUYS["e"], self.each_buy(), ", 차이 " + op.verdict(buy) if buy else "", self.side("살 때", 1), self.side("살 때", 0)))
        out.append("%s 자리 셋에 차례로, 다시 산 것까지 하루에: %s" % (dot, self.slots(self.tell)))
        return out

    def more(self):
        """표에만: 어디서 나온 차이인가."""
        out = ["  지금의 법과 다르게 판 것(%s): %s · 막은 손실 %s · 놓친 이익 %s" % (name, op.spread(self.piles["다름", k][0].error()), op.won(self.sums[k][0]), op.won(self.sums[k][1])) for k, name in SELLS.items() if k in self.sums]
        out.append("  지금의 법이 아직 들고 있을 때, 표시가 이만큼 켜진 첫 때 판 것 − 지금처럼 둔 것: " + " · ".join("%d개 %s" % (n, self.gap("표시", str(n))) for n in range(2, len(SIGNS) + 1)) + " | 판 체결이 거의 없이 내린 첫 때 " + self.gap("표시", "bare"))
        if ("높이",) in self.piles:
            out += ["  A로 팔 때 '%s': 켜져 있던 것 %s ↔ 아닌 것 %s" % (name, self.gap(k, True), self.gap(k, False)) for k, (name, _low) in SHOWN.items()]
            out.append("  A로 먼저 판 것들: 고점에서 %.2f%% 밑에 팔았다(지금의 법으로는 끝까지의 고점에서 %.2f%% 밑)" % tuple(p.mean() for p in reversed(self.piles["높이",])))
        if any(("꺾임", i) in self.piles for i in range(3)):
            out.append("  지금의 법이 꺾였다고 판 때에 켜져 있던 표시: " + " · ".join("%s %d번(10분 규칙 %.0f%%)" % (name, len(self.piles["꺾임", i][0]), self.piles["꺾임", i][0].mean()) for i, name in enumerate(COUNTS) if ("꺾임", i) in self.piles))
        if ("되돌림",) in self.piles:
            out.append("  +%g%%(수수료 빼고) 넘게 갔다가 잃고 끝난 %d번(뒤를 보고 고른 것이라 증거가 아니다): 지금의 법 %+.2f%% · A %+.2f%% · D %+.2f%%" % ((oc.GOAL, len(self.piles["되돌림",][0])) + tuple(p.mean() for p in self.piles["되돌림",])))
        out += ["  하루에(%s): %s · %s" % (self.ways[k], self.gain(k), self.line[k, False].done().odds()) for k in self.ways if k != "base" and self.line[k, False].done().n]
        out.append("  처음 신호 때 켜져 있던 거울 표시: " + " · ".join("%s %s" % (name, self.side("살 때 수", i)) for i, name in enumerate(COUNTS)))
        return out + ["  처음 신호 때 '%s': 켜져 있던 것 %s ↔ 아닌 것 %s" % (name, self.side("살 때 " + k, True), self.side("살 때 " + k, False)) for k, (_top, name) in SHOWN.items()]


def many(n):
    """켜진 표시의 수 → COUNTS 의 차례."""
    return 0 if n <= CALM else 1 if n < NEED else 2


# ---------------------------------------------------------------- 파일
def when(r):
    """줄의 차례: 산 때, 같으면 번호. 무엇을 먼저 적었든 같은 답이 나온다."""
    return r["t"], r["id"]


def ordered(path, since=0.0):
    """tide.jsonl 의 줄을 하나씩 산 차례로, 같은 번호는 한 번만. 되짚은 지난 것은 새로 끝난 것 뒤에도 적히는데, 적힌 차례대로 더하면 하루 손익이 달라졌다(제3세션 12/31 밤).
    한 달치를 다 들고 있지 않으려고, 먼저 훑어 산 때와 파일에서의 자리만 적고(그동안은 None 을 내어 쉰다) 그 차례로 다시 읽는다."""
    at, pos = {}, 0
    if os.path.exists(path):
        with open(path, "rb") as f:
            for line in f:
                try:
                    x = json.loads(line)
                    if x["t"] >= since:
                        at.setdefault(x["id"], when(x) + (pos,))
                except (ValueError, KeyError, TypeError):    # 쓰다 만 줄
                    pass
                pos += len(line)
                yield None
            for _t, _id, pos in sorted(at.values()):
                f.seek(pos)
                yield json.loads(f.readline())


def tables(rows, now):
    """줄을 하나씩 더하며 쉬고(None), 끝에 → (이때부터 세는 것, 그 앞의 것을 되짚은 것). rows = ordered 가 내는 것, 또는 줄들의 목록(어떤 차례로 있어도 된다)."""
    sums = Tide(now), Tide(now, op.START, TIDE_FROM)
    for r in sorted(rows, key=when) if isinstance(rows, list) else rows:
        for x in sums if r else ():
            x.add(r)
        yield None
    yield sums


def morning(folder, at):
    """at(다음 09:00)의 아침 글에 붙일 줄들을, ob_cause 가 방금 적어 둔 cause.txt 뒤에 더 적는다. 한 줄 더할 때마다 쉰다(yield) — 부르는 쪽이 나눠 한다."""
    for sums in tables(ordered(os.path.join(folder, ROWS), at - op.TELL_DAYS * 86400), at):
        yield
    new, old = sums
    lines = new.lines() + ([old.brief()] if old.n else []) if new.n else old.lines(title="(참고 — 규칙을 정하기 앞의 것을 되짚은 것) " + TITLE)
    tell(folder, at, lines)


def tell(folder, at, lines):
    """at(다음 09:00)의 아침 글 줄들(cause.txt) 뒤에 lines 를 더 적는다. 이미 적은 줄은 또 적지 않는다."""
    path, day, said = os.path.join(folder, oc.TEXT), int(at // 86400), []
    try:
        with open(path, encoding="utf-8") as f:
            x = json.load(f)
        said = x["lines"] if x["day"] == day else []
    except (OSError, ValueError, KeyError, TypeError):       # 그쪽이 못 적었어도 이것은 적는다
        pass
    ob.save_json(path, {"day": day, "lines": [y for y in said if y not in lines] + lines})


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
                    out += [r for r in walk(f, Tape(x["bins"], x["full"])) if r]
    return sorted(out, key=when)


def report(rows, now):
    """표: 세는 것과, 그 앞에 산 것은 참고로."""
    for sums in tables(rows, now):
        pass
    new, old = sums
    out, was = new.lines(True) or ["%s부터 산 것 가운데 다 본 것이 아직 없다" % op.since_text(TIDE_FROM)], old.lines(True)
    return "\n".join(out + (["", "(참고 — %s 앞에 산 것을 되짚은 것. 규칙을 정한 뒤에 셈했지만, 그날들의 9시 글을 본 뒤라 증거로 치지 않는다)" % op.since_text(TIDE_FROM)] + was if was else []))


def main(argv=None):
    ap = argparse.ArgumentParser(description="흐름을 보고 사고팔았으면(주문 없음)")
    ap.add_argument("--dir", default=os.path.expanduser(os.environ.get("OB_PROBE_DIR", "~/ob_probe_state")), help="tide.jsonl 이 있는 폴더")
    ap.add_argument("--paths", help="받은 paths 폴더(raw 가 들어 있다). --flow 와 함께 적으면 처음부터 다시 셈한다")
    ap.add_argument("--flow", help="받은 flow 폴더")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")             # 윈도우에서 표를 파일로 받으면 cp949 라 '−' 에서 멈춘다
    if bool(a.paths) != bool(a.flow):
        print("--paths 와 --flow 는 함께 적는다")
        return 2
    print(report(recount(a.paths, a.flow) if a.paths else ordered(os.path.join(a.dir, ROWS)), time.time()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
