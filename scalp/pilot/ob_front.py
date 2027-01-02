#!/usr/bin/env python3
"""살 때 이미 힘이 빠지고 있었나 — 맨 앞 호가(1호가)의 잔량으로 본다. 기록만 한다: 주문 · 키와 상관없고, 무엇이 나와도 실매매의 규칙은 저절로 바뀌지 않는다.

까닭
  사용자(12/31): "매도도 매도지만 매수가 문제인 것 같다. … 자주 사는 건 좋지만 타율을 높여야 될 것 같다." · (1/2) "일단 연구 만들어서 배포해줘"
  제3세션(12/31): "매수 체결 대비 가격 상승 효율 저하와 1호가 불균형 약화의 동시 발생을 우선 연구 후보로 제안한다."

식 · 문턱 · 으뜸 · 판정 기준은 기록을 열기 앞에 정해 두었다(scalp/research/reports/live_flow_2027-01/plan.md, 2026-12-31 밤 11시 반). 여기서는 그 글대로 셈만 한다. 바꾸면 그날부터 다시 센다.
  토막       ob_tide 의 것이다: 평소 1분어치가 거래될 때까지, 짧아도 15초 길어도 5분. 지금 토막 = 주문을 판단한 때(초 0)에서 거꾸로 한 토막, 앞 토막 = 거기서 다시 거꾸로 한 토막.
  tired      효율 저하: 앞 토막에서 올랐는데, 지금 토막의 (오른 폭 ÷ 산 금액)이 앞 토막의 LESS(반) 밑이다. 앞 토막에서 안 올랐으면 꺼진 것이다.
  lean       불균형 약화: 1호가 매수 잔량 ÷ (매수 + 매도 잔량)의 평균이 앞 토막보다 WEAKER(0.2) 넘게 낮아졌고 UNDER(0.5) 밑이다. 호가 시각이 앞과 같은 줄은 세지 않는다. 토막마다 서로 다른 호가가 EACH(셋)는 있어야 안다.
  both       둘 다 켜졌다. 하나라도 꺼졌으면 아니고, 나머지는 모른다.
  **으뜸     both 가 켜진 때의 신호들 − 아닌 신호들의 한 번 평균**(지금의 법으로 판 순이익 %, 처음 신호만). 1/1 09:00 KST(FROM)부터의 신호. 말하는 기준은 ob_paths 와 같다(14일 · 30번 · 오차의 세 배).
             그보다 낮으면 '그런 때는 사지 않기' 를 실매매에 넣을지 **사용자에게 묻는다.** 그 밖에는 넣지 않는다.
  참고       표시 하나씩, 그런 때 안 샀으면 하루에 얼마(자리 셋에 차례로, 다시 산 것까지. 모르면 산다). 더 자세한 것(산 뒤 처음 함께 켜진 때 팔기 · flip = OFI 어림의 방향 전환 · bare = 매수 1호가 잔량이 반으로)은
             여기에는 적어만 두고, 받은 기록으로 셈하는 live_flow_2027-01/flow.py 가 표로 낸다. 두 셈이 같은지 tests/test_ob_front.py 가 본다.

쓰기 (파일은 탐지기의 폴더에 있다: front.jsonl 하나에 한 줄. 아침 글에 붙일 한 줄은 cause.txt 뒤에 이어 적는다)
  한 줄의 꼴: x = 살 때의 {표시: 1 · 0 · null(모른다)}(1호가 잔량이 적히기 앞의 판이면 null), out = {base: 지금의 법으로 [판 초, 까닭, 수수료 뺀 %]}, again = {base: [그 뒤 다시 산 것들]}, buy = {skip: [처음 신호에 샀나, 그 뒤에 산 것들]},
      sells = [+0.2% 밑, 그 위]에서 처음 함께 켜진 [초, 그때 팔면 순이익 %, 사는 신호가 켜져 있었나], 나머지는 ob_tide 의 줄과 같다.
"""
import bisect
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ob_tide as ot  # noqa: E402  (토막과, 기록을 먹이고 아침 글에 잇는 틀을 그대로 쓴다)

oc, op, ob = ot.oc, ot.op, ot.ob
ROWS, FROM = "front.jsonl", ot.TIDE_FROM                     # 탐지기의 폴더에 적는 것 · 1/1 09:00 KST 부터의 신호
WEAKER, UNDER, EACH, THIN = 0.2, 0.5, 3, 0.5                 # 맨 위의 것들. THIN = 매수 1호가 잔량이 앞 토막의 이만큼(배) 밑(bare)
SIGNS = ("both", "tired", "lean", "flip", "bare")
TITLE = "살 때 이미 힘이 빠지고 있었나(사도 덜 오르고 맨 앞 매수 잔량도 줄던 때)"


class Eye(object):
    """읽은 줄을 차례로 먹고(eat), 그때까지의 두 토막으로 표시를 낸다(see). 평소 1분어치는 살 때의 것이다."""

    def __init__(self, tape):
        self.tape, self.usual, self.last = tape, tape.usual(0.0), None
        self.at, self.mid = [], []                           # 읽은 초 · 1호가의 가운데
        self.when, self.q, self.bid, self.step = [], [], [], []      # 바뀐 호가마다: 읽은 초 · 불균형 · 매수 1호가 잔량 · OFI 한 걸음

    def eat(self, x):
        self.at.append(x[0])
        self.mid.append((x[1] + x[2]) / 2.0)
        bid, ask, ts = x[9:12] if len(x) > 11 else [None] * 3
        if None in (bid, ask, ts) or self.last and ts == self.last[4]:      # 못 읽었거나, 앞 줄에서 바뀌지 않은 호가다
            return
        was, self.last = self.last, (x[1], x[2], bid, ask, ts)
        self.when.append(x[0])
        self.q.append(bid / (bid + ask))
        self.bid.append(bid)
        self.step.append(0.0 if was is None else (x[1] >= was[0]) * bid - (x[1] <= was[0]) * was[2] - (x[2] <= was[1]) * ask + (x[2] >= was[1]) * was[3])

    def then(self, k):
        """k 째 칸이 시작할 때의 1호가 가운데(ob_tide 의 then 과 같다). 그 앞 10초 안에 읽은 것이 없으면 None."""
        j = bisect.bisect_right(self.at, k * ot.BIN + op.SAME) - 1
        return self.mid[j] if j >= 0 and self.at[j] > (k - 2) * ot.BIN else None

    def tired(self, b, a, end, sec):
        p0, p1, p2 = self.then(b), self.then(a), self.mid[-1] if self.at and self.at[-1] > sec - 2 * ot.BIN else None
        if None in (p0, p1, p2):
            return None
        was, rose, before, made = ot.less(p1, p0), ot.less(p2, p1), self.tape.sums(b, a)[0], self.tape.sums(a, end)[0]
        if was <= 0:                                         # 앞 토막에서 오르지 않았으면 덜 오른 것이 아니다
            return 0
        if min(before, made) < ot.SOME * self.usual * (1 - ob.TOL):
            return None
        return int(rose * before <= ot.LESS * was * made * (1 + ob.TOL))

    def see(self, sec):
        """→ {표시: 1 · 0 · None(모른다)}. 먹은 줄은 모두 sec 초까지의 것이고, 체결은 그때까지 끝난 칸만 쓴다."""
        f = dict.fromkeys(SIGNS)
        if self.usual <= 0 or not self.tape.full:
            return f
        end = int(sec // ot.BIN)
        a = self.tape.piece(end, "won", self.usual)          # 지금 토막의 첫 칸
        b = self.tape.piece(a, "won", self.usual)            # 앞 토막의 첫 칸
        f["tired"] = self.tired(b, a, end, sec)
        i, j, k = (bisect.bisect_right(self.when, s + 1e-6) for s in (b * ot.BIN, a * ot.BIN, sec))
        if min(j - i, k - j) >= EACH:
            old, new = ([math.fsum(xs[x:y]) / (y - x) for xs in (self.q, self.bid, self.step)] for x, y in ((i, j), (j, k)))
            f["lean"] = int(round(old[0] - new[0], 9) >= WEAKER and round(new[0], 9) < UNDER)
            f["bare"], f["flip"] = int(new[1] <= THIN * old[1] * (1 + ob.TOL)), int(old[2] > 0 > new[2])
        two = f["tired"], f["lean"]
        f["both"] = 0 if 0 in two else None if None in two else 1
        return f


class Look(op.Trace):
    """적어 둔 4시간(ob_paths 의 raw 한 파일)과 그동안의 체결을 처음부터 먹인다 → 살 때의 표시와, 지금의 법으로 · 그런 때는 안 사고 사고팔았으면."""

    def __init__(self, head, tape):
        op.Trace.__init__(self, dict(head), {"base": op.RULES[op.SELL]})
        self.eye, self.zero, self.sells = Eye(tape), None, [None, None]
        self.out["runs"] = None                              # Trace.tick 이 판 뒤의 것들(again)에게 하듯 읽을 때마다 불러 준다
        self.again = {("runs", "base"): oc.Run(self, "base", False), ("runs", "skip"): oc.Only(self, lambda sec, _bb, _ba: self.eye.see(sec)["both"] != 1)}

    def mark(self, *_now):
        """oc.Run 이 살 때마다 적어 두는 모습. 여기서는 쓰지 않는다."""

    def tick(self, x):
        if self.full:
            return
        if self.zero is None and x[0] > 0:                   # 주문을 낸 뒤 처음 읽은 것이다. 살 때의 표시는 그 앞의 것으로만 본다
            self.zero, skip = self.eye.see(0.0) if self.eye.q else {}, self.again["runs", "skip"]
            if self.zero.get("both"):
                skip.first, skip.leg = False, None
        self.eye.eat(x)
        op.Trace.tick(self, x)
        over = int(x[1] >= self.head["entry"] * (1 + op.BASE["fade_min"]) * (1 - ob.TOL))
        if self.n and "base" not in self.out and self.sells[over] is None and self.eye.see(x[0])["both"]:      # 지금의 법이 아직 들고 있다
            self.sells[over] = [x[0], round(self.net(x[1]), 4), int(self.t_on is not None and x[0] - self.t_on <= ob.STRONG_SEC)]

    def row(self):
        """끝난 것의 한 줄(맨 위 '한 줄의 꼴')."""
        h, (base, skip) = self.head, (self.again["runs", k] for k in ("base", "skip"))
        out, legs = {k: h[k] for k in ("id", "kind", "m", "t", "blind_until") if k in h}, self.legs(base)
        out.update(at={"on": h.get("at", {}).get("on")}, sig={"score": (h.get("sig") or {}).get("score")}, full=self.full, hole=round(self.hole, 1), flow=int(self.eye.tape.full), rest=1, x=self.zero or None,
                   out={"base": legs[0][2:5]}, again={"base": [legs[1:]]}, buy={"skip": [int(skip.first), self.legs(skip)[skip.first:]]}, sells=self.sells)
        return dict(out, lag=op.lag(h)) if op.lag(h) else out


def walk(lines, tape):
    return ot.walk(lines, tape, Look)


class Front(oc.Choice):
    """적은 줄을 하나씩 **산 차례로** 더해(add) 아침 글 한 줄로 낸다(lines)."""
    ways, field, lack = {"base": "지금 그대로", "skip": "그런 때는 안 사면"}, "x", "체결이나 1호가 잔량이 모자라 뺀 것"

    def __init__(self, now, since=FROM, until=1e18):
        oc.Choice.__init__(self, now, since, until)

    def bought(self, r, k):
        return oc.picked(r, r["buy"], k)

    def count(self, r):
        net = r["out"]["base"][2]
        for k, on in r["x"].items():
            self.drop((k, on), r["t"], net, 100.0 * (net > 0))

    def head_line(self):
        """으뜸(맨 위). 한쪽이 없으면 None."""
        return self.apart("both")

    def apart(self, k):
        """표시 k 가 켜진 신호들 − 꺼진 신호들의 한 번 평균."""
        return op.apart(*(self.piles.get((k, on), (op.Pile(),))[0] for on in (1, 0)))

    def many(self, k, on):
        return len(self.piles.get((k, on), (op.Pile(),))[0])

    def told(self, on):
        net, up = self.piles.get(("both", on), (op.Pile(), op.Pile()))
        return "%d번 이김 %.0f%% %+.2f%%" % (len(net), up.mean(), net.mean()) if len(net) else "0번"

    def single(self, k, name):
        """표시 하나만 보았을 때: 차이(켜진 수 ↔ 꺼진 수, 모르는 수)."""
        c, blind = self.apart(k), self.many(k, None)
        return "%s %s(%d ↔ %d번%s)" % (name, "%+.2f%%p" % c[0] if c else "-", self.many(k, 1), self.many(k, 0), ", 모름 %d" % blind if blind else "")

    def lines(self):
        if not self.n:
            return [self.head(False, TITLE)] if self.left() else []
        c, blind = self.head_line(), self.many("both", None)
        return ["%s. 그런 때 산 %s ↔ 아닌 때 %s%s%s | 하나씩: %s | 하루에 %s" % (
            self.head(False, TITLE), self.told(1), self.told(0), " · 모름 %d번" % blind if blind else "", ", 차이 " + op.verdict(c, digits=2) if c else "",
            " · ".join(self.single(*x) for x in (("tired", "덜 오름"), ("lean", "잔량 줆"))), self.slots())]


def morning(folder, at):
    """at(다음 09:00)의 아침 글에 붙일 줄을 cause.txt 뒤에 더 적는다. 한 줄 더할 때마다 쉰다(yield) — 부르는 쪽이 나눠 한다."""
    sums = Front(at)
    for r in ot.ordered(os.path.join(folder, ROWS), at - op.TELL_DAYS * 86400):
        if r:
            sums.add(r)
        yield
    ot.tell(folder, at, sums.lines())
