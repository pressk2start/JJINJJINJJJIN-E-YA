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

쓰기 (파일은 탐지기의 폴더에 있다: cause.jsonl 하나에 한 줄, cause.txt 아침 글에 붙일 줄)
  python3 ob_cause.py                                       지금까지 적은 것의 표
  python ob_cause.py --paths 받은폴더/paths --flow 받은폴더/flow      적어 둔 호가(paths/raw)와 체결(flow)로 처음부터 다시 셈한 표. 서버에서 말고, 내려받은 PC 에서 한다. 이 파일과 ob_paths.py · ob_pilot.py 가 한 폴더에 있으면 된다.
      12/30 15시 앞의 것도 참고로 따로 낸다. 그때는 다른 종목의 값이 1 · 5 · 15 · 30 · 60 · 240분에만 적혀 있어, lone 은 그 가운데 이미 지난 마지막 것으로 본다.
  한 줄의 꼴: out = {법: [판 초, 까닭, 수수료 뺀 %]}, again = {법: [판 뒤 바로 다시 산 것들, 손해 보고 판 뒤에는 새 신호에만 다시 산 것들]}(ob_paths 와 같다), saw = 처음 내려앉은 [초, {표시: [켜졌나, 값]}],
      after = {법: 처음 판 뒤 4시간까지 가장 높았던 매수 1호가(산 값에서 %)}, flow · rest = 체결을 다 받았나 · 다른 종목의 값이 1분마다 있나.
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
NEEDS = {"base": None, "cut": 0, "cause": NEED}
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


class Run(op.Chain):
    """처음 산 것부터 4시간 끝까지, 지금의 법으로 팔고 다시 사기를 이어 간 것. need = 내려앉았을 때 켜져 있어야 파는 표시의 수, None 이면 보지 않는다(지금 그대로)."""

    def __init__(self, look, need, fresh):
        op.Chain.__init__(self, look.rules["base"], fresh)
        h = look.head
        self.look, self.need, self.lost = look, need, -1e18
        self.leg = {"sec": 0.0, "ask": h["entry"], "top": 0.0, "t_top": 0.0, "low": 1e18, "dark": None, "sig": ((h.get("sig") or {}).get("score") or 0.0, look.run or 0.0), "eye": None, "paid": h["paid"]}

    def tick(self, sec, bb, ask, blind, strong, off, sig):
        op.Chain.tick(self, sec, bb, ask, blind, strong, off, None)      # 지금의 법으로 팔 때면 판다
        if self.leg and self.need is not None and self.look.falling(self.leg, sec, bb, ask, blind):
            saw = self.look.signs(self.leg["mark"], sec, bb, ask)
            if sum(bool(on) for on, _value in saw.values()) >= self.need:
                if not self.need and not self.got and not self.fresh:      # 처음 산 것이 처음 내려앉은 때의 모습
                    self.look.saw = [sec, saw]
                self.got.append(self.line(sec, "cause", bb))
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


class Look(op.Trace):
    """적어 둔 4시간(ob_paths 의 raw 한 파일)과 그동안의 체결을 처음부터 먹인다 → 법마다 언제 얼마에 팔렸을지와, 내려앉았을 때의 표시들."""

    def __init__(self, head, flow):
        op.Trace.__init__(self, dict(head), {"base": op.RULES[op.SELL]})
        self.flow, self.q, self.saw, self.after = flow, deque(), None, {}      # q = 직전 3분의 줄, saw · after = row 에 적는 것
        self.went, self.fine = (0.0, 0.0), None              # went = 다른 종목들이 산 뒤 움직인 평균의 마지막 (초, %), fine = 그것을 1분마다 적은 판인가(None = 아직 모른다)
        self.out["runs"] = None                              # Trace.tick 이 판 뒤의 것들(again)에게 하듯 읽을 때마다 불러 준다
        self.again = {("runs", (k, fresh)): Run(self, need, fresh) for k, need in NEEDS.items() for fresh in (False, True)}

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
            for c in self.again.values():
                c.leg["mark"] = self.mark(0.0, h["from"], h.get("bb") or h["entry"], h.get("ba") or h["entry"])
        self.q.append(x)
        while self.q[0][0] <= x[0] - 3 * WIN:
            self.q.popleft()
        op.Trace.tick(self, x)
        for k in ("cut", "cause"):
            if self.n and self.again["runs", (k, False)].got:
                self.after[k] = max(self.after.get(k, -100.0), self.pct(x[1]))

    def mean(self, i, sec):
        """직전 WIN 초의 줄들에서 i 째 값의 평균. 읽은 것이 모자라면 None."""
        xs = [x[i] for x in self.q if sec - WIN < x[0] <= sec]
        return sum(xs) / len(xs) if len(xs) >= LEAST else None

    def others_went(self, sec):
        """다른 종목들이 산 뒤 움직인 % 의 평균. 견줄 종목이 없거나 낡았으면 None. 앞의 판이 적은 것에는 때마다의 것밖에 없어 낡아도 쓴다(맨 위 '쓰기')."""
        return self.went[1] if self.head.get("rest") and (not self.fine or sec - self.went[0] <= FRESH_SEC) else None

    def mark(self, sec, end, bb, ba):
        """산 때의 모습. end = 잔량을 어디까지 볼까(처음 산 것은 산 초와 적기 시작한 초가 조금 다르다), t0 = 내려앉기 시작한 초."""
        return {"bb": bb, "ba": ba, "bid": self.mean(3, end), "ask": self.mean(4, end), "sold": self.flow.upto(sec, 1800)[1] / 30.0, "went": self.others_went(sec), "t0": None}

    def falling(self, leg, sec, bb, ba, blind):
        k = leg["mark"]
        k["t0"] = op.began(k["t0"], sec, bb <= leg["ask"] * (1 - DROP) * (1 + ob.TOL) and bb < k["bb"] and ba < k["ba"], blind)
        return k["t0"] is not None and sec - k["t0"] >= HOLD - op.SAME

    def signs(self, k, sec, bb, ba):
        """→ {표시: [켜졌나(1 · 0 · None = 모른다), 값]}. k = 산 때의 모습."""
        out, ratio = {}, lambda a, b: round(a / b, 3) if a is not None and b else None      # noqa: E731
        bid, ask = ratio(self.mean(3, sec), k["bid"]), ratio(self.mean(4, sec), k["ask"])
        out["bid"] = [None if bid is None else int(bid <= THIN), bid]
        out["ask"] = [None if ask is None else int(ask >= THICK), ask]
        bought, sold = self.flow.upto(sec, WIN)
        out["hit"] = [int(sold >= HIT * bought and sold > k["sold"]) if self.flow.full else None, [round(bought), round(sold), round(k["sold"])]]
        part = [[x[1] for x in self.q if sec - WIN * (j + 1) < x[0] <= sec - WIN * j] for j in (2, 1, 0)]
        if min(map(len, part)) >= LEAST:
            (h2, h1, h0), (l2, l1, l0) = map(max, part), map(min, part)
            out["low"] = [int(h2 > h1 > h0 and l2 > l1 > l0), None]
        else:
            out["low"] = [None, None]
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
                   out={k: legs[k, False][0][2:5] for k in WAYS}, again={k: [legs[k, False][1:], legs[k, True][1:]] for k in WAYS}, saw=self.saw, after=self.after)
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

    def __init__(self, now, since=CAUSE_FROM, until=1e18, loose=False):
        op.Ways.__init__(self, True)
        self.now, self.since, self.until, self.loose, self.start = now, since, until, loose, 1e18      # start = 센 것 가운데 가장 먼저 산 때
        self.hidden, self.short, self.part, self.piles, self.back, self.kinds = 0, 0, 0, {}, [0, 0], [0, 0]      # back = [표시 셋으로 먼저 판 것, 그 뒤 산 값 +0.2% 위로 돌아온 것]

    def put(self, key, r, k):
        """piles = {무리: (법 k − 지금처럼, 지금처럼 두면 끝내 −1% 에 손절되나(100 · 0))}."""
        base = r["out"]["base"]
        for p, x in zip(self.piles.setdefault(key, (op.Pile(), op.Pile())), (r["out"][k][2] - base[2], 100.0 * (base[1] == "stop"))):
            p.add(r["t"], x)

    def add(self, r):
        if not self.since <= r["t"] < self.until:
            return
        if r.get("blind_until", 0) > self.now:               # 급락 연구의 검증 구간
            self.hidden += 1
        elif not op.whole(r):
            self.short += 1
        elif not r["flow"] or not (r["rest"] or self.loose):
            self.part += 1
        else:
            op.Ways.add(self, r)
            self.kinds[r["kind"] != "buy"] += 1
            self.start = min(self.start, r["t"])
            if r["saw"]:
                on = {k: x[0] for k, x in r["saw"][1].items()}
                n = sum(bool(x) for x in on.values())
                for key in [("모두",), ("수", 0 if n < 2 else 1 if n < NEED else 2)] + [(k, x) for k, x in on.items() if x is not None]:
                    self.put(key, r, "cut")
            if r["out"]["cause"][1] == "cause":
                self.put(("으뜸",), r, "cause")
                self.back = [self.back[0] + 1, self.back[1] + (r["after"]["cause"] >= 0.2 - 1e-6)]

    def head_line(self):
        """으뜸(맨 위): compare 와 같은 꼴. 아직 없으면 None."""
        p = self.piles.get(("으뜸",), (None,))[0]
        return p and p.error() + (len(p),)

    def lines(self, full=False):
        """full = 표. 아니면 아침 글 — 이미 길어서 꼭 볼 것만 넣는다(표시마다의 것과 '새 신호에만' 은 표에만 있다)."""
        dot, out = " " if full else "·", []
        look = lambda key: "%+.2f(%d · %.0f%%)" % (self.piles[key][0].mean(), len(self.piles[key][0]), self.piles[key][1].mean()) if key in self.piles else "-"      # noqa: E731
        left = "".join(" · %s %d" % x for x in (("1/14 까지 빼 둔 것", self.hidden), ("끝까지 못 본 것", self.short), ("체결이나 다른 종목의 값이 모자라 뺀 것", self.part)) if x[1])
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
            out.append("%s 자리 셋에 차례로, %s 하루에: " % (dot, name) + " · ".join("%s %s(%d번)" % (WAYS[k], self.daily(k, fresh), self.line[k, fresh].done().n) for k in WAYS))
        if full:
            for k in ("cut", "cause"):
                out += ["  %s%s: %s · %s" % (WAYS[k], " · 새 신호에만" if fresh else "", self.gain(k, fresh), self.line[k, fresh].done().odds()) for fresh in (False, True)]
            out.append("  지금 그대로: %s" % self.line["base", False].done().odds())
        c = self.head_line()
        if c:
            out.append("%s 으뜸 '표시 셋 이상이면 판다': 먼저 판 %d번, 한 번에 %s · 그 뒤 산 값 +0.2%% 위로 돌아온 것 %d" % (dot, self.back[0], op.verdict(c), self.back[1]))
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
    sums = Table(at)
    for r in each(os.path.join(folder, ROWS), at - op.TELL_DAYS * 86400):
        if r:
            sums.add(r)
        yield
    ob.save_json(os.path.join(folder, TEXT), {"day": int(at // 86400), "lines": sums.lines()})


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
    sums = Table(now), Table(now, op.START, CAUSE_FROM, True)
    for r in rows:
        for x in sums:
            x.add(r)
    now_on, before = (x.lines(True) for x in sums)
    return "\n".join((now_on or ["12/30 15시부터 산 것 가운데 다 본 것이 아직 없다"]) + (["", "(참고 — 12/30 15시 앞에 산 것. 이 생각이 나온 뒤에 셈했지만, 그때의 9시 글들을 본 뒤라 증거로 치지 않는다)"] + before if before else []))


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
