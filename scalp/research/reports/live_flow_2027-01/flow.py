#!/usr/bin/env python3
"""살 때 이미 힘이 빠지고 있었나 — 1호가 잔량으로 보는 것. plan.md 의 글대로 셈한다(서버 밖에서만 돌리고 실매매는 바뀌지 않는다)

  python3 flow.py rows <되살린 폴더> <작업 폴더>     신호마다 한 줄
  python3 flow.py count <작업 폴더>                  표시마다 켜짐 · 꺼짐 · 모름의 수만(손익은 내지 않는다)
  python3 flow.py look <작업 폴더>                   으뜸과 참고

표시를 내는 셈(Eye)은 서버가 날마다 세는 것(scalp/pilot/ob_front.py)과 같은 것을 쓴다. 기록을 먹이는 틀은 따로라(peak.Story), 둘의 답이 같은지를 tests/test_live_flow.py 가 본다.
"""
import collections
import os
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "live_peak_2027-01"))
import peak as pk  # noqa: E402
import ob_front as fr  # noqa: E402  (peak 이 서버 파일들의 폴더를 길에 넣는다)

op, oc, ot, ob = pk.op, pk.oc, pk.ot, pk.ob
FROM = fr.FROM                                               # 1/1 09:00 KST 부터의 신호
SIGNS = {"both": "함께", "tired": "효율 저하", "lean": "불균형 약화", "flip": "OFI 전환", "bare": "지지력 약화"}
UP = 0.002                                                   # 산 직후와 오른 뒤를 가르는 곳


# ---------------------------------------------------------------- 기록 → 신호마다 한 줄
class Story(pk.Story):
    """peak.Story 의 '살 때의 모습' 자리에 이 표시들을 놓는다: zero = 주문을 판단한 때(초 0)까지의 것, mine = 두 표시가 함께 켜진 때에는 사지 않은 것(모르면 산다),
    sells = 산 뒤 처음 함께 켜진 읽기({0: +0.2% 밑, 1: 그 위}: [초, 그때 팔면 순이익 %, 사는 신호가 켜져 있었나]). 지금의 법이 판 뒤의 것은 보지 않는다."""

    def __init__(self, head, flow, tape):
        self.eye, self.ate, self.sells = fr.Eye(tape), 0, {}
        pk.Story.__init__(self, head, flow, tape, lambda f: f["both"] != 1)

    def picture(self, sec):
        for x in self.rows[self.ate:]:
            self.eye.eat(x)
        self.ate = len(self.rows)
        return self.eye.see(sec)

    def tick(self, x):
        done = self.full
        pk.Story.tick(self, x)
        over = int(x[1] >= self.head["entry"] * (1 + UP) * (1 - ob.TOL))
        if not done and x[0] > self.head["from"] and "base" not in self.out and over not in self.sells and self.picture(x[0])["both"] == 1:
            self.sells[over] = [x[0], round(self.net(x[1]), 4), int(self.t_on is not None and x[0] - self.t_on <= ob.STRONG_SEC)]


def one(path):
    read, why = pk.told_of(path)
    if why:
        return None, why
    _lines, told, got = read
    head = told[0]["head"]
    if head["t"] < FROM:
        return None, "1/1 09:00 앞"
    if not any(len(x) > 11 and x[0] <= 0 and None not in x[9:12] for x in told if isinstance(x, list)):
        return None, "1호가 잔량이 없음"
    story = Story(head, oc.Flow(got["bins"], got["full"]), ot.Tape(got["bins"], got["full"]))
    for x in told[1:]:
        story.feed(x)
    if story.zero is None or not story.n or story.secs[0] > -pk.SEEN:
        return None, "산 때까지의 줄이 모자람"
    r = story.row()
    if not op.whole(r):
        return None, "4시간을 끝까지 못 봄"
    return dict({k: r[k] for k in ("id", "kind", "m", "t", "at", "sig")}, x=story.zero, sells=[story.sells.get(i) for i in (0, 1)],
                y={"out": {"base": r["out"]["base"]}, "again": {"base": r["again"]["base"]}, "pick": None, "mine": [int(story.mine.first), story.legs(story.mine)[story.mine.first:]]}), None


def rows(folder, work):
    with Pool(4) as pool:
        got = pool.map(one, pk.each(folder), 8)
    out, lost = sorted((r for r, _why in got if r), key=lambda r: (r["t"], r["id"])), collections.Counter(why for r, why in got if r is None)
    os.makedirs(work, exist_ok=True)
    pk.write(os.path.join(work, "flow.json"), {"rows": out, "lost": lost})
    print("신호 %d번, 뺀 것 %s" % (len(out), dict(lost)))


# ---------------------------------------------------------------- 보기
def counts(data):
    """표시마다 켜짐 · 꺼짐 · 모름(제3세션 1/2: 값마다 유효한 수를 함께 적는다)."""
    return ["%s: 켜짐 %d · 꺼짐 %d · 모름 %d" % ((name,) + tuple(sum(r["x"][k] == v for r in data) for v in (1, 0, None))) for k, name in SIGNS.items()]


def told(pile, rows):
    return "%d번 이김 %.0f%% 한 번 %+.2f%%" % (len(pile), 100.0 * sum(pk.net(r) > 0 for r in rows) / len(rows), pile.mean()) if rows else "없음"


def versus(data, k):
    """표시 k 가 켜진 신호들의 한 번 평균 − 꺼진 신호들의 것 → (글, op.apart 의 것)."""
    a, b = ([r for r in data if r["x"][k] == v] for v in (1, 0))
    p, q = (op.Pile((r["t"], pk.net(r)) for r in part) for part in (a, b))
    c = op.apart(p, q)
    return "%s: 켜진 것 %s ↔ 꺼진 것 %s | 차이 %s" % (SIGNS[k], told(p, a), told(q, b), op.verdict(c) if c else "한쪽이 없음"), c


def sooner(data, over, strong=None):
    """산 뒤 처음 함께 켜진 때 팔았으면 − 지금처럼 두었으면(+0.2% 밑 over = 0, 위 1). strong = 사는 신호가 켜져 있던 것(1) · 꺼져 있던 것(0)만."""
    got = [(r["t"], r["sells"][over][1] - pk.net(r)) for r in data if r["sells"][over] and strong in (None, r["sells"][over][2])]
    if not got:
        return "없음"
    return "%d번 %s" % (len(got), op.verdict(op.Pile(got).error() + (len(got),)))


def look(work):
    got = pk.read(os.path.join(work, "flow.json"))
    data, days = got["rows"], len({pk.day_of(r["t"]) for r in got["rows"]})
    assert all(r["t"] >= FROM for r in data)
    main, c = versus(data, "both")
    sure = op.sure(c) if c else 0
    out = ["신호 %d번, %d일(%d일 · 양쪽 %d번 · 오차의 %d배를 넘어야 말한다). 뺀 것 %s" % (len(data), days, op.MIN_DAYS, op.MIN_EACH, op.WIDE, got["lost"])] + counts(data)
    out += ["[으뜸] " + main, "→ " + ("아직 모른다" if not sure else "함께 켜진 때가 더 나쁘다: '그런 때는 사지 않기' 를 실매매에 넣을지 사용자에게 묻는다" if sure < 0 else "생각과 거꾸로다: 넣지 않는다")]
    out += ["참고 1 · " + versus(data, k)[0] for k in ("tired", "lean")]
    out += ["참고 2 · 자리 셋 · %s: %s" % (name, pk.simulated(data, k)) for k, name in (("base", "지금처럼"), ("mine", "함께 켜진 때는 안 삼"))]
    out.append("참고 3 · 산 직후(+0.2%% 밑)에 처음 함께 켜진 때 팔기 − 지금처럼: %s" % sooner(data, 0))
    out += ["참고 4 · 오른 뒤(+0.2%% 위)에 처음 함께 켜진 때 팔기 − 지금처럼, 사는 신호가 %s: %s" % (name, sooner(data, 1, on)) for on, name in ((1, "켜져 있던 것"), (0, "꺼져 있던 것"))]
    return out + ["참고 %d · %s" % (n, versus(data, k)[0]) for n, k in ((5, "flip"), (6, "bare"))]


if __name__ == "__main__":
    if sys.argv[1:2] == ["rows"] and len(sys.argv) == 4:
        rows(*sys.argv[2:])
    elif sys.argv[1:2] == ["count"] and len(sys.argv) == 3:
        print("\n".join(counts(pk.read(os.path.join(sys.argv[2], "flow.json"))["rows"])))
    elif sys.argv[1:2] == ["look"] and len(sys.argv) == 3:
        print("\n".join(look(sys.argv[2])))
    else:
        sys.exit(__doc__)
