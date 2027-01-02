# -*- coding: utf-8 -*-
"""꼭대기가 높았던 것과 못 간 것은 살 때 무엇이 달랐나 — 같은 폴더의 plan.md 대로 셈한다. [탐색]

받은 파일을 먼저 되살린다: python3 scalp/pilot/ob_pack.py --open 받은파일… --to <폴더>. 셈은 거래 서버 밖에서 한다. 받은 것과 신호마다의 줄(<일감>)은 저장소에 올리지 않는다 — 올리는 것은 글과 formula.json 뿐이다.
  python3 peak.py rows <폴더> <일감>     신호마다 한 줄씩. find.json = 찾는 날 · test.json = 확인하는 날의 살 때 모습만 · sealed.json = 확인하는 날의 산 뒤(test 말고는 아무것도 읽지 않는다)
  python3 peak.py find <폴더> <일감>     찾는 날에서 공식을 정하고 글을 낸다 → <일감>/formula.json(정한 때가 함께 적힌다)
  python3 peak.py test <폴더> <일감>     그 formula.json 을 이 폴더에 옮겨 커밋한 뒤: 확인하는 날. 이 폴더의 것만 읽는다. 공식을 정한 때의 앞(예비)과 뒤(독립)를 따로 낸다

살 때의 모습(picture)은 적어 둔 줄을 차례로 먹이다가 그 초까지 읽은 것만으로 낸다. 뒤의 줄은 아직 먹이지 않았으므로 섞일 수 없고, 체결은 그 초까지 끝난 5초 칸만 센다.
사고파는 셈은 서버가 아침 글에 쓰는 것과 같은 코드(ob_paths · ob_cause · ob_tide)다."""
import bisect
import collections
import glob
import gzip
import json
import math
import multiprocessing
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "pilot"))
import ob_cause as oc  # noqa: E402
import ob_live as ol  # noqa: E402
import ob_paths as op  # noqa: E402
import ob_pilot as ob  # noqa: E402
import ob_tide as ot  # noqa: E402

FIRST, FIND_END, TEST = 1798416000.0, 1798416000.0 + 2 * 86400 + 20 * 3600, 1798416000.0 + 3 * 86400      # 12/28 09:00 · 12/31 05:00 · 12/31 09:00 KST
HELD_OUT = 1799884800.0                                   # 급락 연구 열 종목을 여는 때(1/14 09:00 KST)
TIMES, LIKE, MOST, SEEN = 500, 0.6, 5, 1700                # 뒤섞어 보는 횟수(두 차례로 저마다) · 이만큼 닮았으면(순위 상관) 하나만 · 많아야 몇 개 · 사기 몇 초 앞부터는 적혀 있어야 하나
BLOCK = 7200                                              # 같은 때로 묶는 길이(초). 한 시간 · 두 시간 · 네 시간을 지어낸 기록으로 견주어 정했다(plan.md)
WORKERS, FORMULA = min(4, os.cpu_count() or 1), os.path.join(HERE, "formula.json")      # 커밋해 둔 공식
PEAKS = (("본전에도 못 감", -1e9, 0.0), ("0 ~ 0.5", 0.0, 0.5), ("0.5 ~ 1", 0.5, 1.0), ("1 ~ 2", 1.0, 2.0), ("2% 이상", 2.0, 1e9))
ALSO = {"본전에도 못 감": lambda y: 100.0 * (y["peak"] < 0), "+0.5% 에 먼저": lambda y: 100.0 * oc.reached(y), "+1% 에 먼저": lambda y: 100.0 * (y["peak"] >= 0.9975),
        "4시간 고점": lambda y: y["high"]["240"]}            # 보조 물음: 공식을 고르는 데 쓰지 않는다. 앞의 셋은 %(0.0025 의 여유는 ob_cause 와 같다), 넷째는 손절 · 매도와 상관없이 본 고점
WAYS = {"base": "지금 그대로", "tight": "호가 차이 0.2% 안만", "low": "5분 저점이 안 낮아진 것만", "both": "그 둘 다 맞아야", "either": "둘 다 어긋난 것만 거르기", "turn": "산 쪽 몫이 늘 때만",
        "only": "힘 표시 셋 이상만", "up": "흐름이 위로 돌아선 분에만", "fresh": "손해 보고 판 종목은 새 신호에만", "mine": "공식"}


def day_of(t):
    """09:00 KST 에 바뀌는 날."""
    return int(t // 86400)


def mean(xs):
    return sum(xs) / len(xs) if len(xs) else None


def ratio(a, b):
    return a / b if a is not None and b else None


# ---------------------------------------------------------------- 신호 하나
def mid(r):
    return (r[1] + r[2]) / 2.0


def until(rows, at, sec, slack):
    """sec 초까지 마지막으로 읽은 줄. 그보다 slack 초 넘게 앞의 것뿐이면 None. at = 줄마다의 초."""
    i = bisect.bisect_right(at, sec + 1e-6) - 1
    return rows[i] if i >= 0 and sec - at[i] <= slack else None


def lower(rows, at, sec):
    """최근 5분의 가장 낮은 매수 1호가가 그 앞 5분의 것보다 몇 % 위인가(− 면 저점이 낮아졌다)."""
    lows = [[r[1] for r in rows[bisect.bisect_right(at, sec - a + 1e-6):bisect.bisect_right(at, sec - b + 1e-6)]] for a, b in ((300, 0), (600, 300))]
    return 100.0 * (min(lows[0]) / min(lows[1]) - 1) if all(lows) else None


def opened(lines):
    """글 줄들 → 되살린 줄들. 쓰다 만 줄은 건너뛴다. 12/29 15:51 앞의 판이 적은 것에는 사는 조건이 보는 모습(by = [30분 변화, 급등한 뒤인가, 5분 저점])이 없다. 적어 둔 호가로 채운다:
    머리의 것은 산 때까지, 신호가 켜진 분의 것은 그 읽기까지의 줄만 쓴다(ob_paths 의 market · lower 와 같은 셈). 급등한 뒤인가는 여기서 쓰지 않으므로 0 으로 둔다."""
    out = []
    for x in lines:
        try:
            out.append(json.loads(x))
        except ValueError:
            continue
    rows = [x for x in out if isinstance(x, list)]
    at = [x[0] for x in rows]

    def by(sec):
        now, was, low = until(rows, at, sec, op.SAME), until(rows, at, sec - 1800, 20), lower(rows, at, sec)
        return [round(100.0 * (mid(now) / mid(was) - 1), 4) if now and was else None, 0, None if low is None else round(low, 4)]
    for x in out:
        if isinstance(x, dict) and "head" in x and "by" not in x["head"]:
            x["head"]["by"] = by(0.0)
        elif isinstance(x, dict) and "v" in x and len(x["v"]) > 1 and x["v"][1] and "by" not in x:
            x["by"] = by(x["v"][0])
    return out


class Story(oc.Look):
    """적어 둔 4시간을 차례로 먹인다. ob_cause 의 셈에 더해 살 때의 모습(zero), 지금처럼 다시 산 때마다의 모습(bought), 꼭대기(best), fits 가 있으면 그것이 사라고 한 분에만 산 것(mine)."""

    def __init__(self, head, flow, tape, fits=None):
        oc.Look.__init__(self, head, flow)
        mk = (head.get("at") or {}).get("mk") or [None]
        self.tape, self.rows, self.secs, self.now, self.btc, self.ago = tape, [], [], None, [(0.0, mk[0])] if mk[0] else [], []
        self.zero, self.bought, self.best, self.dead, self.fits, self.mine = None, [], None, False, fits, None
        if fits:
            self.mine = self.again["runs", "mine"] = oc.Only(self, lambda sec, _bb, _ba: fits(self.picture(sec)))

    def feed(self, x):
        if isinstance(x, dict) and "v" in x:
            self.now = x
            if x.get("mk") and x["mk"][0]:
                self.btc.append((x["v"][0], x["mk"][0]))
        elif isinstance(x, dict) and "past" in x:
            self.ago = x["past"]
        oc.Look.feed(self, x)

    def tick(self, x):
        if self.full:
            return
        if self.zero is None and x[0] > 0:                   # 주문을 낸 뒤 처음 읽은 것이다. 이것을 넣기 앞에 본다
            self.zero = self.picture(0.0)
            if self.mine:
                self.mine.first = bool(self.fits(self.zero))
        self.rows.append(x)
        self.secs.append(x[0])
        oc.Look.tick(self, x)
        if x[0] > self.head["from"] and not self.dead:       # 꼭대기 = 지금의 손절에 닿기 전까지의 가장 높은 순이익
            self.best = max(-1e9 if self.best is None else self.best, self.net(x[1]))
            self.dead = x[1] <= self.head["entry"] * (1 - op.RULES[op.SELL][1]["stop"]) * (1 + ob.TOL)
        leg = self.again["runs", ("base", False)].leg
        if leg and x[0] > 0 and leg["sec"] == x[0]:          # 지금처럼 팔고 다시 산 읽기
            self.bought.append([x[0], self.picture(x[0])])

    def picture(self, sec):
        """지금까지 먹인 것만으로 낸 모습 → {이름: 값 또는 None(모른다)}. sec = 사는 초(체결은 그때까지 끝난 칸만)."""
        rows, at, last, f = self.rows, self.secs, self.rows[-1], {}
        then = lambda ago, slack: until(rows, at, sec - ago, slack)      # ago 초 전에 마지막으로 읽은 줄      # noqa: E731

        def level(ago, i):
            """ago 초 전까지 15초 동안 읽은 i 째 값의 평균."""
            return mean([r[i] for r in rows[bisect.bisect_right(at, sec - ago - 15 + 1e-6):bisect.bisect_right(at, sec - ago + 1e-6)]])

        def change(ago, slack=30):
            was = then(ago, slack)
            return None if was is None else 100.0 * (mid(last) / mid(was) - 1)
        h, v = (self.head.get("at") or {}, None) if sec <= 0 else ({}, self.now)
        by, mk = (self.head.get("by"), h.get("mk")) if v is None else (v.get("by"), v.get("mk"))
        by, mk = by or [None] * 3, mk or [None] * 4
        bb, ba = last[1], last[2]
        # 호가
        f["호가 차이 %"], f["호가 차이 단위"], f["한 단위 %"] = 200.0 * (ba - bb) / (ba + bb), round((ba - bb) / op.step_of(ba), 6), 100.0 * op.step_of(ba) / ba
        sig = self.head.get("sig") or {}
        for i, (k, name) in enumerate((("score", "점수"), ("r_bid", "매수 순위"), ("r_ask", "매도 순위"), ("r_share", "쏠림 순위"))):
            f[name] = sig.get(k) if v is None else v["v"][4 + i] if len(v["v"]) > 4 + i else None
        part = lambda r: ratio(r[5], r[5] + r[6]) if r else None      # noqa: E731
        f["5단 매수 몫"] = part(last)
        for ago, name in ((30, "30초"), (60, "1분"), (300, "5분")):
            was = part(then(ago, 20))
            f["5단 몫 변화 " + name] = None if was is None or f["5단 매수 몫"] is None else f["5단 매수 몫"] - was
        for i, name in ((3, "매수 15단"), (4, "매도 15단")):
            for ago, span in ((60, "1분"), (300, "5분")):
                x = ratio(level(0, i), level(ago, i))
                f["%s 변화 %s" % (name, span)] = None if x is None else 100.0 * (x - 1)
        f["15단 불균형"] = ratio(last[3] - last[4], last[3] + last[4])
        # 체결
        won = lambda ago: self.flow.upto(sec, ago)           # noqa: E731
        for ago, name in ((15, "15초"), (30, "30초"), (60, "1분"), (180, "3분"), (300, "5분")):
            f["산 쪽 몫 " + name] = 100.0 * won(ago)[0] / sum(won(ago)) if sum(won(ago)) > 0 else None
        f["산 쪽 몫의 움직임"], f["산 쪽 몫의 움직임 15초"] = oc.swing(won(60), won(300)), oc.swing(won(15), won(60))
        usual, px = sum(won(1800)) / 30.0, 1.0 if self.head.get("unit") == "krw" else mid(last)
        f["1분 거래 ÷ 평소"], f["1분 순매수 ÷ 매도 5단"] = ratio(float(sum(won(60))), usual), ratio(won(60)[0] - won(60)[1], last[6] * px)
        rel = oc.ahead(by, mk)
        saw = self.force(sec, sec, bb, ba, rel)
        f["매수벽이 버틴 분"], f["다시 찬 매수 ÷ 맞은 것"], f["1분 판 쪽 ÷ 평소"], f["산 쪽 ÷ 줄어든 매도"] = self.stand(sec) / 60.0, saw["fill"][1], saw["hold"][1], saw["eaten"][1]
        f["상승 효율"], f["상승 효율의 변화"] = self.ease(sec, then)
        f["산 만큼 오른 폭"], f["판 만큼 내린 폭"] = self.answer(sec, then, usual)
        # 값
        for ago, name in ((30, "30초"), (60, "1분"), (180, "3분"), (300, "5분"), (900, "15분"), (1800, "30분")):
            f["값 변화 " + name] = change(ago)
        far = [p for p in self.ago if p[0] <= min(0.0, sec)]
        i = bisect.bisect_right([p[0] for p in far], sec - 3600 + 1) - 1
        f["값 변화 60분"] = change(3600, 60) if then(3600, 60) else 100.0 * (mid(last) / far[i][1] - 1) if i >= 0 and sec - 3600 - far[i][0] <= 120 else None
        four = [p[1] for p in far if p[0] >= sec - 14400] + [mid(r) for r in rows[bisect.bisect_left(at, sec - 14400):]]
        lo, hi = min(four), max(four)
        f["4시간 폭"], f["4시간 안의 자리"] = 100.0 * (hi / lo - 1), ratio(mid(last) - lo, hi - lo)
        f["5분 저점 − 앞 5분 저점"] = lower(rows, at, sec)
        f["30분 고점에서"] = 100.0 * (mid(last) / max(mid(r) for r in rows[bisect.bisect_left(at, sec - 1800):]) - 1)
        steps = [then(60 * k, 30) for k in range(31)]
        moves = [100.0 * (mid(a) / mid(b) - 1) for a, b in zip(steps, steps[1:]) if a and b]
        f["1분 변화의 흔들림"] = float(np.std(moves, ddof=1)) if len(moves) >= 20 else None
        # 시장 · 신호 · 종목
        i = bisect.bisect_right(self.btc, (sec - 1800 + 30, 1e18)) - 1
        f["BTC 30분"] = h.get("btc30") if v is None else 100.0 * (mk[0] / self.btc[i][1] - 1) if mk[0] and i >= 0 and sec - 1800 - self.btc[i][0] <= 90 else None
        f["시장 1분"], f["시장 30분"], f["오르는 종목 %"] = mk[1:4]
        f["시장보다 1분"], f["시장보다 30분"] = None if None in (change(60), mk[1]) else change(60) - mk[1], rel
        f["신호 켜진 분"] = ratio(h.get("on"), 60.0) if v is None else None if self.run is None else (sec - self.run) / 60.0
        f["신호 순위"], f["함께 켜진 신호"], f["24시간 거래대금"] = h.get("rank"), h.get("signals"), (self.head.get("at") or {}).get("value24")
        return f

    def ease(self, sec, then):
        """(지금 토막의 오른 폭 % ÷ 산 금액이 평소 몇 분어치인가, 그것 − 앞 토막의 것). 토막은 ob_tide 의 것이다: 평소 1분어치가 거래될 때까지, 15초 ~ 5분. 산 금액이 평소 1분의 SOME 배가 안 되면 모른다."""
        usual, end, out = self.tape.usual(sec), int(sec // ot.BIN), []
        if not self.tape.full or usual <= 0:
            return None, None
        cuts = [end]
        for _ in range(2):
            cuts.append(self.tape.piece(cuts[-1], "won", usual))
        for hi, lo in zip(cuts, cuts[1:]):
            a, b, much = then(sec - ot.BIN * lo, 10), then(sec - ot.BIN * hi, 10), self.tape.sums(lo, hi)[0] / usual
            out.append(100.0 * ((a and b) and (b[1] + b[2]) / (a[1] + a[2]) - 1) / much if a and b and much >= ot.SOME else None)
        return out[0], None if None in out else out[0] - out[1]

    def answer(self, sec, then, usual):
        """직전 5분을 15초씩 스무 토막으로 나눈다 → (산 쪽이 더 많던 토막들에서 오른 폭 % ÷ 그 토막들의 산 금액 − 판 금액이 평소 몇 분어치인가, 판 쪽이 더 많던 토막들에서 내린 폭으로 똑같이).
        앞의 것이 작으면 사도 안 오른다(위에서 받아 판다), 뒤의 것이 작으면 팔아도 안 내린다(밑에서 받아 산다). 그 금액이 평소 1분의 SOME 배가 안 되면 모른다."""
        sums = {1: [0.0, 0.0], -1: [0.0, 0.0]}
        for k in range(20 if usual > 0 else 0):
            a, b, (up, down) = then(15 * k, 10), then(15 * k + 15, 10), self.flow.upto(sec - 15 * k, 15)
            if a and b and up != down:
                one = sums[1 if up > down else -1]
                one[0] += 100.0 * (mid(a) / mid(b) - 1)
                one[1] += abs(up - down) / usual
        return tuple(way * sums[way][0] / sums[way][1] if sums[way][1] >= ot.SOME else None for way in (1, -1))


def each(folder):
    return sorted(glob.glob(os.path.join(folder, "paths", "raw", "*", "*.jsonl.gz")))


def told_of(path):
    """raw 파일 → ((글 줄들, 되살린 줄들, 체결), None) 또는 (None, 뺀 까닭)."""
    with gzip.open(path, "rt", encoding="utf-8") as f:
        lines = [x for x in f if x.strip()]
    told = opened(lines)
    head = told[0].get("head") if told and isinstance(told[0], dict) else None
    if not head:
        return None, "머리 줄이 없음"
    flow = os.path.join(os.path.dirname(path).replace(os.path.join("paths", "raw"), "flow"), head["id"] + ".json.gz")
    for bad, why in ((head["t"] < FIRST, "12/28 09:00 앞"), (head.get("skip") == 1, "급등한 뒤라 거른 신호"), (head.get("skip"), "호가 차이 0.5% 넘음"),
                     (head["m"] in ol.BLIND_MARKETS and head["t"] < HELD_OUT, "1/14 까지 빼 둔 종목"), (op.lag(head), "체결이 늦게 확인된 매수"), (not os.path.exists(flow), "체결 기록이 없음")):
        if bad:
            return None, why
    with gzip.open(flow, "rt", encoding="utf-8") as f:
        got = json.load(f)
    if not got["full"]:
        return None, "체결을 다 못 받음"
    return (lines, told, got), None


def one(job):
    """(raw 파일, 공식, 이 신호의 앞일(PAST)) → (한 줄, None) 또는 (None, 뺀 까닭). 공식이 있으면 그것이 사라고 한 분에만 산 것(mine)만 낸다."""
    path, formula, before = job
    read, why = told_of(path)
    if why:
        return None, why
    lines, told, got = read
    head, tape = told[0]["head"], ot.Tape(got["bins"], got["full"])
    fits = (lambda x: buys(formula, dict(x, **before))) if formula else None
    story = Story(head, oc.Flow(got["bins"], got["full"]), tape, fits)
    for x in told[1:]:
        story.feed(x)
    if story.zero is None or not story.n or story.secs[0] > -SEEN:
        return None, "산 때까지의 줄이 모자람"
    r = story.row()
    if not op.whole(r):
        return None, "4시간을 끝까지 못 봄"
    if formula:
        return {"id": r["id"], "mine": [int(story.mine.first), story.legs(story.mine)[story.mine.first:]]}, None
    up = [x for x in ot.walk(lines, tape) if x][0]
    return dict({k: r[k] for k in ("id", "kind", "m", "t", "at", "sig")}, low5=r["before"]["low5"], x=story.zero, more=story.bought,
                y=dict({k: r[k] for k in ("pick", "turn", "only", "went", "high")}, out={"base": r["out"]["base"]}, again={"base": r["again"]["base"]}, up=up["buy"]["e"], peak=round(story.best, 4))), None


def walk(folder, formula=None, before=None):
    """→ ([한 줄 …], {뺀 까닭: 수}). 공식이 있으면 before(신호마다의 앞일)에 있는 신호만 본다."""
    jobs = [(p, formula, before and before[i]) for p in each(folder) for i in [os.path.basename(p)[:-len(".jsonl.gz")]] if before is None or i in before]
    if WORKERS > 1:
        with multiprocessing.Pool(WORKERS) as pool:
            got = pool.map(one, jobs, chunksize=8)
    else:
        got = [one(x) for x in jobs]
    lost = collections.Counter(why for r, why in got if r is None)
    return [r for r, _why in got if r], lost


PAST = ("그날 몇 번째", "직전 신호가 손해")                # 다른 신호의 기록까지 보아야 아는 값


def history(rows):
    """같은 종목의 그날 몇 번째 신호인가 · 직전 신호가 손해였나(그때까지 끝난 것만)를 살 때의 모습에 더한다."""
    seen, last = collections.Counter(), collections.defaultdict(list)
    for r in sorted(rows, key=lambda r: (r["t"], r["id"])):
        seen[r["m"], day_of(r["t"])] += 1
        done = [net for end, net in last[r["m"]] if end < r["t"]]
        for x in [r["x"]] + [x for _sec, x in r["more"]]:
            x[PAST[0]], x[PAST[1]] = seen[r["m"], day_of(r["t"])], None if not done else int(done[-1] < 0)
        last[r["m"]].append((r["t"] + r["y"]["out"]["base"][0], r["y"]["out"]["base"][2]))


# ---------------------------------------------------------------- 공식 정하기
def net(r):
    return r["y"]["out"]["base"][2]


class Half(object):
    """값 하나의 위 절반 − 아래 절반: 손익(들)을 넣으면 (차이, 오차, 날마다의 차이).
    오차는 (종목, 날)로 묶은 것과 같은 두 시간으로 묶은 것을 함께 센다(둘의 합 − 종목도 시간도 같은 것, 둘 어느 쪽보다 작지 않게): 같은 종목의 이어진 신호는 4시간이 겹치고, 같은 때의 신호들은 시장과 함께 움직인다."""

    def __init__(self, rows, up):
        """up = 줄마다 1(위) · 0(아래) · None(모른다)."""
        self.idx = np.array([i for i, u in enumerate(up) if u is not None], int)
        self.up = np.array([bool(up[i]) for i in self.idx], bool)
        self.days, self.sets = np.array([day_of(rows[i]["t"]) for i in self.idx], int), []
        for of in (lambda r: (r["m"], day_of(r["t"])), lambda r: int(r["t"] // BLOCK), lambda r: (r["m"], int(r["t"] // BLOCK))):
            names = {}
            who = np.array([names.setdefault(of(rows[i]), len(names)) for i in self.idx], int)
            order = np.argsort(who, kind="stable")
            self.sets.append((order, np.flatnonzero(np.diff(who[order], prepend=-1)), len(names)))      # 묶음마다 모아 놓는 차례 · 묶음이 시작하는 자리 · 묶음의 수
        self.ok = min(int(self.up.sum()), int((~self.up).sum())) >= 10 and min(n for _o, _s, n in self.sets) > 1

    def many(self, ys):
        """손익이 여러 벌(벌 × 줄) → (차이들, 오차들)."""
        y, up = ys[:, self.idx], self.up
        a, b = y[:, up].mean(1), y[:, ~up].mean(1)
        v = np.where(up, (y - a[:, None]) / up.sum(), (b[:, None] - y) / (~up).sum())
        coin, hours, both = ((np.add.reduceat(v[:, order], start, axis=1) ** 2).sum(1) * n / (n - 1.0) for order, start, n in self.sets)
        return a - b, np.maximum(np.sqrt(np.maximum(np.maximum(coin, hours), coin + hours - both)), 1e-9)

    def daily(self, ys):
        y, out = ys[self.idx], {}
        for d in np.unique(self.days):
            e = self.days == d
            out[int(d)] = float(y[e & self.up].mean() - y[e & ~self.up].mean()) if (e & self.up).any() and (e & ~self.up).any() else None
        return out

    def see(self, ys):
        diff, err = self.many(ys[None])
        return float(diff[0]), float(err[0]), self.daily(ys)


def halves(rows, name):
    """→ (위 절반이 시작하는 값, Half). 값이 몇 가지뿐이라 가운데 값이 가장 작은 값이면 그것보다 큰 것부터 위로 친다."""
    xs = [r["x"][name] for r in rows]
    known = sorted(x for x in xs if x is not None)
    if len(known) < 40 or known[0] == known[-1]:
        return None, None
    cut = known[len(known) // 2]
    if cut == known[0]:
        cut = known[bisect.bisect_right(known, cut)]
    half = Half(rows, [None if x is None else x >= cut for x in xs])
    return cut, half if half.ok else None


def ranks(xs):
    """순위(같은 값은 가운데 순위). 모르는 것은 nan."""
    out, known = np.full(len(xs), np.nan), sorted(x for x in xs if x is not None)
    for i, x in enumerate(xs):
        if x is not None:
            out[i] = (bisect.bisect_left(known, x) + bisect.bisect_right(known, x)) / 2.0
    return out


def alike(rows, names):
    """{(값, 값): 순위 상관}."""
    col, out = {k: ranks([r["x"][k] for r in rows]) for k in names}, {}
    for a in names:
        for b in names:
            both = ~(np.isnan(col[a]) | np.isnan(col[b]))
            p, q = col[a][both], col[b][both]
            out[a, b] = float(np.corrcoef(p, q)[0, 1]) if len(p) > 9 and p.std() > 0 and q.std() > 0 else 0.0
    return out


def turns(rows, times, rng):
    """뒤섞은 차례 → (2 × times 벌, 줄): j 째 벌의 i 째 신호는 [j, i] 째 신호의 손익을 받는다. 이어져 있던 것은 이어진 채로 두고 살 때의 모습과의 짝만 깬다.
    앞의 times 벌: 날마다 시각 차례로 늘어놓은 손익을 한꺼번에 민다(그날의 10 ~ 90%. 같은 때의 신호들은 함께 움직인다). 뒤의 times 벌: 종목마다 모아 시각 차례로 늘어놓고 종목의 차례를 바꾼다(같은 종목의 신호는 이어진다)."""
    out, keys = np.empty((2 * times, len(rows)), int), [(r["m"], r["t"]) for r in rows]
    for d in days_of(rows):
        idx = np.array(sorted((i for i, r in enumerate(rows) if day_of(r["t"]) == d), key=lambda i: keys[i][::-1]), int)
        least = max(1, len(idx) // 10)
        for j in range(times):
            out[j, idx] = np.roll(idx, int(rng.integers(least, max(least, len(idx) - least) + 1)))
    line = np.array(sorted(range(len(rows)), key=lambda i: keys[i]), int)
    coins = [line[[rows[i]["m"] == m for i in line]] for m in sorted({m for m, _t in keys})]
    for j in range(times):
        out[times + j, line] = np.concatenate([coins[i] for i in rng.permutation(len(coins))])
    return out


def strongest(seen):
    """{이름: (차이들, 오차들)} → 벌마다 모든 값 가운데 가장 센 |차이| ÷ 오차."""
    return np.max([np.abs(d) / e for d, e in seen.values()], axis=0) if seen else np.zeros(1)


def line95(most):
    """우연의 95% 선: 뒤섞은 두 차례에서 이보다 센 비율을 더하면 5% 가 되는 값. 시각 차례로 민 것은 종목의 우연을, 종목을 바꾼 것은 때의 우연을 놓치므로 둘을 더한다."""
    return float(np.sort(most)[int(0.975 * len(most))])


def often(hit):
    """뒤섞은 두 차례 저마다의 비율을 더한 것(많아야 1)."""
    return min(1.0, sum(float(np.mean(x)) for x in np.split(np.asarray(hit), 2)))


def choose(half, ys, corr, seen=None):
    """plan.md 의 차례 1 · 2 → [(이름, 방향, 차이, 오차)]: 차이가 오차의 두 배를 넘고 날마다의 부호가 같은 것을 뚜렷한 차례로, 닮은 것은 하나만, 많아야 MOST 개. seen = 미리 셈해 둔 {이름: (차이, 오차)}."""
    good = []
    for name, (diff, err) in (seen or {k: h.see(ys)[:2] for k, h in half.items()}).items():
        if abs(diff) > 2 * err and all(d is not None and d * diff > 0 for d in half[name].daily(ys).values()):
            good.append((abs(diff) / err, name, 1 if diff > 0 else -1, diff, err))
    out = []
    for _, name, way, diff, err in sorted(good, reverse=True):
        if len(out) < MOST and all(abs(corr[name, x[0]]) < LIKE for x in out):
            out.append((name, way, diff, err))
    return out


def grid(xs):
    """백분위 0 · 1 · … · 100 에 있는 값 101개. 공식은 저장소에 올리므로 신호마다의 값은 넣지 않는다."""
    xs = sorted(xs)
    return [xs[int(round(i * (len(xs) - 1) / 100.0))] for i in range(101)]


def score(formula, x):
    """남은 값마다 찾는 날에서의 백분위(나쁜 쪽 0 · 좋은 쪽 1)의 평균. 하나도 모르면 None."""
    got = []
    for name, way, xs in formula["parts"]:
        if x.get(name) is not None:
            p = (bisect.bisect_left(xs, x[name]) + bisect.bisect_right(xs, x[name])) / (2.0 * len(xs))
            got.append(p if way > 0 else 1 - p)
    return mean(got)


def buys(formula, x, line="line"):
    """공식이 사라고 하나 → 1 · 0. 하나도 모르면 사지 않는다."""
    got = score(formula, x)
    return int(got is not None and got >= formula[line])


def find(rows, times=TIMES, seed=1):
    """찾는 날의 줄들 → {parts · line · top(공식. 남은 값이 없으면 parts 가 비었다) · also(보조 물음마다 가장 센 값 셋과 그 자르는 값), got · half(값마다), 살 때의 모습과 손익이 아무 상관이 없게 뒤섞은 세상에서:
    luck(값이 그만큼 남은 비율) · sizes(남은 수) · strong(가장 센 값의 95% 선) · rare(가장 센 값이 여기의 가장 센 값만큼 센 비율) · lines(보조 물음마다의 95% 선)}."""
    names, ys = list(rows[0]["x"]), np.array([net(r) for r in rows])
    cut = {k: (c, h) for k, (c, h) in ((k, halves(rows, k)) for k in names) if h}
    half = {k: h for k, (_c, h) in cut.items()}
    corr = alike(rows, list(half))
    turn = turns(rows, times, np.random.default_rng(seed))
    got = choose(half, ys, corr)
    seen = {k: h.many(ys[turn]) for k, h in half.items()}
    sizes = [len(choose(half, ys[idx], corr, {k: (d[j], e[j]) for k, (d, e) in seen.items()} if seen else None)) for j, idx in enumerate(turn)]
    most, best = strongest(seen), strongest({k: h.many(ys[None]) for k, h in half.items()})[0]
    also, lines = {}, {}
    for name, of in ALSO.items():
        y = np.array([of(r["y"]) for r in rows], float)
        said = {k: h.see(y)[:2] for k, h in half.items()}
        also[name] = [[k, cut[k][0], d, e] for k, (d, e) in sorted(said.items(), key=lambda x: -abs(x[1][0]) / x[1][1])[:3]]
        lines[name] = line95(strongest({k: h.many(y[turn]) for k, h in half.items()})) if half else 0.0
    out = {"parts": [(name, way, grid(r["x"][name] for r in rows if r["x"][name] is not None)) for name, way, _d, _e in got], "line": None, "top": None, "also": also}
    if got:
        all_of = sorted(score(out, r["x"]) or 0.0 for r in rows)
        out.update(line=all_of[len(all_of) // 2], top=all_of[len(all_of) * 2 // 3])
    return dict(out, got=got, half=half, lines=lines, sizes=collections.Counter(sizes), luck=float(np.mean([k >= max(1, len(got)) for k in sizes])), strong=line95(most) if seen else 0.0, rare=often(most >= best) if seen else 1.0)


# ---------------------------------------------------------------- 글
def went(r):
    return oc.reached(r["y"])


def side(rows):
    return "%+.2f%%(%d번 · 간 것 %.0f%%)" % (mean([net(r) for r in rows]), len(rows), 100.0 * mean([went(r) for r in rows])) if rows else "-"


def versus(rows, up):
    """두 무리의 한 번 평균과 그 차이(± 는 오차의 두 배). up = 줄마다 1 · 0 · None."""
    a, b = ([r for r, u in zip(rows, up) if u is not None and bool(u) == k] for k in (True, False))
    half = Half(rows, up)
    more = " · 차이 %+.2f%%p(±%.2f)" % (half.see(np.array([net(r) for r in rows]))[0], 2 * half.see(np.array([net(r) for r in rows]))[1]) if half.ok else ""
    dim = sum(u is None for u in up)
    return side(a) + " ↔ " + side(b) + more + (" · 모르는 것 %d" % dim if dim else "")


def far(rows):
    """보조 물음 넷을 한 줄로."""
    return " · ".join("%s %s" % (name, "%+.2f%%(평균)" % mean([of(r["y"]) for r in rows]) if name == "4시간 고점" else "%.0f%%" % mean([of(r["y"]) for r in rows])) for name, of in ALSO.items()) if rows else "-"


def also_text(rows, also, lines=None):
    """보조 물음마다, 찾는 날에 가장 셌던 값 셋의 위 절반 − 아래 절반. lines(우연의 95% 선)가 있으면 찾는 날의 글, 없으면 찾는 날의 자르는 값 그대로 다른 날을 갈라 다시 잰 글."""
    out = []
    for name, of in ALSO.items():
        y, some, form = np.array([of(r["y"]) for r in rows], float), [], "%+.2f" if name == "4시간 고점" else "%+.1f"
        for k, cut, diff, err in also[name]:
            if lines:
                some.append(("%s " + form + "(±" + form[:1] + form[2:] + ")%s") % (k, diff, 2 * err, " ← 선을 넘음" if abs(diff) / err > lines[name] else ""))
            else:
                half = Half(rows, [None if r["x"][k] is None else r["x"][k] >= cut for r in rows])
                some.append(("%s 찾는 날 " + form + " → %s") % (k, diff, (form + "(±" + form[:1] + form[2:] + ")") % (half.see(y)[0], 2 * half.see(y)[1]) if half.ok else "모자람"))
        out.append("%s: %s%s" % (name, " · ".join(some) or "-", " | 우연의 95%% 선 %.1f" % lines[name] if lines else ""))
    return out


def named(rows):
    """제3세션이 이름 붙인 물음 셋. 하나씩 한 번만 본다."""
    xs = sorted(r["x"]["산 쪽 몫 1분"] for r in rows if r["x"]["산 쪽 몫 1분"] is not None)
    three = (("산 쪽 몫이 늘고 있던 것 ↔ 아닌 것", [None if r["x"]["산 쪽 몫의 움직임"] is None else r["x"]["산 쪽 몫의 움직임"] > 0 for r in rows]),
             ("1분 산 쪽 몫의 위 절반 ↔ 아래 절반", [None if r["x"]["산 쪽 몫 1분"] is None else r["x"]["산 쪽 몫 1분"] >= xs[len(xs) // 2] for r in rows]),
             ("호가 차이도 넓고 저점도 낮아진 것을 뺀 나머지 ↔ 뺀 것", [kept(r, "either") for r in rows]))
    return ["%s: %s" % (name, versus(rows, up)) for name, up in three]


def kept(r, k):
    """법 k 가 처음 신호를 사나 → 1 · 0 · None(모른다)."""
    if k in ("base", "fresh"):
        return 1
    if k in ("tight", "low", "both", "either"):
        if not r["y"]["pick"]:
            return None
        tight, low = r["y"]["pick"]["tight"][0], None if r["low5"] is None else r["y"]["pick"]["low"][0]
        return {"tight": tight, "low": low, "both": 0 if 0 in (tight, low) else None if low is None else 1, "either": 1 if tight else low}[k]
    return r["y"][k][0]


def deal(r, k, formula=None):
    """법 k 로 산 셈 → op.Line 이 먹는 것. formula 가 있으면 같은 것을 사되 줄 세우는 점수만 공식의 것으로 바꾼다."""
    got = op.brief(dict(r, out=r["y"]["out"], again=r["y"]["again"]), "base", k == "fresh") if k in ("base", "fresh") else oc.picked(
        dict(r, out=r["y"]["out"]), dict(r["y"]["pick"] or {}, **{q: r["y"][q] for q in ("turn", "only", "up", "mine") if q in r["y"]}), k)
    if got and formula:
        then = {round(r["t"] + sec, 2): x for sec, x in r["more"]}
        t, m, _score, end, x, run, more = got
        got = t, m, score(formula, r["x"]) or 0.0, end, x, run, [(a, score(formula, then[round(a, 2)]) or 0.0, b, c, d) for a, _s, b, c, d in more]
    return got


def days_of(rows):
    return sorted({day_of(r["t"]) for r in rows})


def simulated(rows, k, formula=None):
    """자리 셋에 차례로, 다시 산 것까지 → 하루 평균 · 횟수 · 승률 · 최대 낙폭."""
    line = op.Line(3, k == "fresh")
    for r in rows:
        x = None if k not in ("base", "fresh") and k in ("tight", "low", "both", "either") and not r["y"]["pick"] else deal(r, k, formula)
        if x:
            line.add(x, r["t"])
    s, n = line.done(), float(len(days_of(rows)))
    return "하루 %s · %.0f번 · 이김 %.0f%% · 한 번 %+.2f%% · 최대 낙폭 %.0f원" % (op.won((s.up - s.dn) / n), s.n / n, 100.0 * s.won / s.n, (s.up - s.dn) / s.n, op.WON * s.deep) if s.n else "산 것 없음"


def ways_of(rows, mine):
    """법마다: 사는 처음 신호의 간 비율 · 한 번 평균 · 지금의 몇 % 를 사나 · 이긴 것의 몇 % 가 남나, 그리고 이어서 산 하루."""
    out, won = [], [r for r in rows if net(r) > 0]
    for k, name in WAYS.items():
        if k == "mine" and not mine:
            continue
        ok = [r for r in rows if kept(r, k)]
        out.append("%s: %s · 신호의 %.0f%% · 이긴 것의 %.0f%% 가 남음 | %s | %s" % (name, side(ok), 100.0 * len(ok) / len(rows), 100.0 * sum(bool(kept(r, k)) for r in won) / max(1, len(won)), far(ok), simulated(rows, k)))
    return out


def group(r):
    return next(i for i, (_name, lo, hi) in enumerate(PEAKS) if lo <= r["y"]["peak"] < hi)


def chance(a, b):
    """a 에서 하나, b 에서 하나 뽑을 때 a 쪽이 클 비율(같으면 반)."""
    b = sorted(b)
    return mean([(bisect.bisect_left(b, x) + bisect.bisect_right(b, x)) / (2.0 * len(b)) for x in a]) if a and b else None


def peaks_text(rows):
    """꼭대기의 다섯 무리."""
    out = ["꼭대기(−1% 에 닿기 전까지의 가장 높은 순이익)로 나누면:"]
    for what, some in (("모두", rows), ("산 것", [r for r in rows if r["kind"] == "buy"]), ("안 산 신호", [r for r in rows if r["kind"] != "buy"])):
        out.append("  %s %d번: " % (what, len(some)) + " · ".join("%s %d번 %s" % (name, len(g), "%+.2f%%" % mean([net(r) for r in g]) if g else "-") for i, (name, _lo, _hi) in enumerate(PEAKS) for g in [[r for r in some if group(r) == i]]))
    out.append("  손절과 상관없이 본 고점(가운데 값): " + " · ".join("%s분 %+.2f%%" % (t, float(np.median([r["y"]["high"][t] for r in rows if t in r["y"]["high"]]))) for t in ("5", "30", "60", "240")))
    return out


def hours_text(rows):
    """산 시각(KST, 네 시간씩)마다. 보이기만 한다: 며칠로는 날과 시각을 가르지 못한다."""
    at = lambda r: int(r["t"] // 3600 % 24) // 4              # 0 = 09 ~ 13시(09:00 KST 가 0시 UTC)      # noqa: E731
    return ["산 시각마다: " + " · ".join("%02d ~ %02d시 %s" % ((9 + 4 * i) % 24, (13 + 4 * i) % 24, side([r for r in rows if at(r) == i])) for i in range(6))]


def values_text(rows, got):
    """값마다: 다섯 무리의 가운데 값 · 간 것이 못 간 것보다 클 비율 · 위 절반 − 아래 절반의 손익 차이."""
    ys, out = np.array([net(r) for r in rows]), []
    for name in rows[0]["x"]:
        xs = [[r["x"][name] for r in rows if group(r) == i and r["x"][name] is not None] for i in range(len(PEAKS))]
        c = chance(sum(xs[2:], []), sum(xs[:2], []))
        line = "%s: %s" % (name, " · ".join("%.3g" % float(np.median(x)) if x else "-" for x in xs)) + (" | 간 것이 클 비율 %.0f%%" % (100 * c) if c is not None else "")
        if name in got["half"]:
            diff, err, by = got["half"][name].see(ys)
            line += " | 위 − 아래 %+.2f%%p(±%.2f) 날마다 %s%s" % (diff, 2 * err, " ".join("-" if d is None else "%+.2f" % d for d in by.values()), " ← 우연의 95%% 선(%.1f)을 넘음" % got["strong"] if abs(diff) / err > got["strong"] else "")
        out.append((abs(diff) / err if name in got["half"] else 0.0, line))
    return [x for _t, x in sorted(out, key=lambda x: -x[0])]


def alone(rows):
    """겹치지 않는 신호만: 같은 종목은 4시간에 하나."""
    last, out = {}, []
    for r in rows:
        if r["t"] >= last.get(r["m"], 0.0) + op.PATH_SEC:
            last[r["m"]] = r["t"]
            out.append(r)
    return out


def table(rows, names, like):
    """모형이 먹는 표: 값마다 like 에서의 백분위(−0.5 ~ 0.5). 모르면 0."""
    known = {k: sorted(r["x"][k] for r in like if r["x"][k] is not None) for k in names}
    place = lambda xs, x: 0.0 if x is None or not xs else (bisect.bisect_left(xs, x) + bisect.bisect_right(xs, x)) / (2.0 * len(xs)) - 0.5      # noqa: E731
    return np.array([[place(known[k], r["x"][k]) for k in names] for r in rows])


def logit(x, y, keep=10.0):
    """로지스틱 회귀(계수를 0 쪽으로 당긴다) → 점수를 내는 함수."""
    a, w = np.hstack([np.ones((len(x), 1)), x]), np.zeros(x.shape[1] + 1)
    pull = np.diag([0.0] + [keep] * x.shape[1])
    for _ in range(25):
        p = 1 / (1 + np.exp(-np.clip(a @ w, -30, 30)))
        step = np.linalg.solve((a * (p * (1 - p) + 1e-9)[:, None]).T @ a + pull, a.T @ (y - p) - pull @ w)
        w = w + step
        if np.abs(step).max() < 1e-6:
            break
    return lambda q: np.hstack([np.ones((len(q), 1)), q]) @ w


def trees(x, y, rng, many=200, deep=3, least=15):
    """나무 여럿(저마다 다시 뽑은 줄과 몇 개의 값으로 가른다) → 점수를 내는 함수."""
    def grow(idx, left):
        if not left or len(idx) < 2 * least:
            return float(y[idx].mean())
        best = None
        for k in rng.choice(x.shape[1], max(1, int(math.sqrt(x.shape[1]))), replace=False):
            for cut in np.quantile(x[idx, k], (0.2, 0.35, 0.5, 0.65, 0.8)):
                up = x[idx, k] > cut
                n = int(up.sum())
                if min(n, len(idx) - n) >= least:
                    gain = n * (len(idx) - n) * (y[idx][up].mean() - y[idx][~up].mean()) ** 2
                    best = max(best or (-1.0,), (float(gain), int(k), float(cut)))
        if best is None:
            return float(y[idx].mean())
        up = x[idx, best[1]] > best[2]
        return best[1], best[2], grow(idx[up], left - 1), grow(idx[~up], left - 1)

    def read(node, q):
        while isinstance(node, tuple):
            node = node[2] if q[node[0]] > node[1] else node[3]
        return node
    forest = [grow(rng.integers(0, len(x), len(x)), deep) for _ in range(many)]
    return lambda qs: np.array([mean([read(t, q) for t in forest]) for q in qs])


def ceiling(rows, seed=1):
    """이 값들에 답이 들어 있기는 한가: 하루씩 빼고 배운 모형이 그 하루의 간 것과 못 간 것을 가르는 비율. 0.5 = 동전 던지기."""
    names, rng, out = list(rows[0]["x"]), np.random.default_rng(seed), {"로지스틱 회귀": [], "나무 여럿": []}
    for d in days_of(rows):
        fit, left = [r for r in rows if day_of(r["t"]) != d], [r for r in rows if day_of(r["t"]) == d]
        y, on = np.array([float(went(r)) for r in fit]), np.array([went(r) for r in left])
        if len(fit) < 40 or y.std() == 0 or on.all() or not on.any():
            continue
        a, b = table(fit, names, fit), table(left, names, fit)
        for name, model in (("로지스틱 회귀", logit(a, y)), ("나무 여럿", trees(a, y, rng))):
            s = model(b)
            out[name].append((chance(list(s[on]), list(s[~on])), int(on.sum()) * int((~on).sum())))
    wide = 2 * math.sqrt((1.0 / sum(went(r) for r in rows) + 1.0 / max(1, sum(not went(r) for r in rows))) / 12.0) if any(went(r) for r in rows) else 0.0
    return ["%s %.2f(날마다 %s)" % (name, sum(a * n for a, n in xs) / sum(n for _a, n in xs), " ".join("%.2f" % a for a, _n in xs)) for name, xs in out.items() if xs] + ["동전 던지기 0.50(±%.2f)" % wide]


def found_text(rows, got):
    """찾는 날의 글."""
    out = ["찾는 날(%s ~ %s): 신호 %d번(산 것 %d · 안 산 신호 %d) · %d종목" % (op.since_text(rows[0]["t"]), op.since_text(rows[-1]["t"]), len(rows), sum(r["kind"] == "buy" for r in rows), sum(r["kind"] != "buy" for r in rows), len({r["m"] for r in rows}))]
    out += peaks_text(rows) + hours_text(rows) + ["", "살 때의 모습(본전에도 못 감 · 0 ~ 0.5 · 0.5 ~ 1 · 1 ~ 2 · 2% 이상의 가운데 값):"] + ["  " + x for x in values_text(rows, got)]
    out += ["", "이름 붙은 물음 셋:"] + ["  " + x for x in named(rows)]
    out += ["", "보조 물음 넷(공식을 고르는 데 쓰지 않는다. %s). 저마다 가장 센 값 셋의 위 절반 − 아래 절반(%%p):" % far(rows)] + ["  " + x for x in also_text(rows, got["also"], got["lines"])]
    if got["parts"]:
        out += ["", "공식: " + " + ".join("%s(%s%s)" % (name, "클수록" if way > 0 else "작을수록", "" if abs(diff) / err > got["strong"] else ", 우연일 수 있음") for name, way, diff, err in got["got"])]
        out += ["  겹치지 않는 신호만 보아도: " + " · ".join("%s %s" % (name, versus(alone(rows), [None if r["x"][name] is None else (r["x"][name] >= halves(rows, name)[0]) for r in alone(rows)])) for name, _w, _d, _e in got["got"])]
    else:
        out += ["", "공식: 찾지 못했다"]
    out += ["  아무 상관이 없게 뒤섞은 기록에서도 값이 이만큼 남은 비율 %.0f%% · 가장 센 값만큼 센 값이 나온 비율 %.1f%%" % (100 * got["luck"], 100 * got["rare"])]
    out += ["", "이 값들로 가를 수 있기는 한가: " + " · ".join(ceiling(rows))]
    return out


def tested_text(rows, formula, what):
    """공식이 정해진 뒤의 글. what = 어느 날들인가."""
    if not rows:
        return [what + ": 아직 신호가 없다"]
    out = [what + ": 신호 %d번 · %d일" % (len(rows), len(days_of(rows)))]
    if formula["parts"]:
        for line, name in (("line", "위 절반만"), ("top", "위 3분의 1만")):
            said = [buys(formula, r["x"], line) for r in rows]
            out.append("  공식이 사라고 한 것 ↔ 사지 말라고 한 것(%s): %s" % (name, versus(rows, said)))
            out.append("    " + " ↔ ".join(far([r for r, u in zip(rows, said) if u == k]) for k in (1, 0)))
        out.append("  다시 줄 세우기(사는 것은 지금 그대로, 자리가 모자랄 때 공식 점수로): %s ↔ 지금 %s" % (simulated(rows, "base", formula), simulated(rows, "base")))
    out += ["  " + x for x in ways_of(rows, bool(formula["parts"]))] + ["  " + x for x in named(rows)]
    return out


def confirmed(rows, formula):
    """확인하는 날의 글: 공식을 정한 때의 앞(그때 이미 있던 기록 = 예비 검증)과 뒤(새로 난 신호 = 독립 검증)를 섞지 않는다."""
    out = []
    for what, some in (("예비 검증(12/31 09:00 ~ 공식을 정한 %s. 으뜸의 판정에 쓰지 않는다)" % op.since_text(formula["made"]), [r for r in rows if r["t"] < formula["made"]]),
                       ("독립 검증(공식을 정한 뒤에 난 신호)", [r for r in rows if r["t"] >= formula["made"]])):
        out += tested_text(some, formula, what)
        if some:
            out += ["  보조 물음 넷, 찾는 날에 가장 셌던 값 셋씩(%p):"] + ["    " + x for x in also_text(some, formula["also"])] + peaks_text(some) + hours_text(some)
        out.append("")
    return out


def read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write(path, x):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(x, f, ensure_ascii=False)


def with_mine(rows, folder, formula):
    """공식이 사라고 한 분에만 산 것을 줄마다 더한다."""
    got = {r["id"]: r["mine"] for r in walk(folder, formula, {r["id"]: {k: r["x"][k] for k in PAST} for r in rows})[0]} if formula["parts"] else {}
    for r in rows:
        if got:
            r["y"]["mine"] = got[r["id"]]
    return rows


def main(argv):
    what, folder, work = argv
    path = lambda name: os.path.join(work, name + ".json")      # noqa: E731
    if what == "rows":
        rows, lost = walk(folder)
        rows.sort(key=lambda r: (r["t"], r["id"]))
        history(rows)
        os.makedirs(work, exist_ok=True)
        late = [r for r in rows if r["t"] >= TEST]
        write(path("find"), [r for r in rows if r["t"] < FIND_END])
        write(path("test"), [dict((k, v) for k, v in r.items() if k != "y") for r in late])
        write(path("sealed"), {r["id"]: r["y"] for r in late})
        print("찾는 날 %d번 · 확인하는 날 %d번 · 그 사이(12/31 05 ~ 09시) %d번 | 뺀 것: %s" % (sum(r["t"] < FIND_END for r in rows), len(late), sum(FIND_END <= r["t"] < TEST for r in rows), " · ".join("%s %d" % x for x in lost.most_common()) or "없음"))
    elif what == "find":
        rows = read(path("find"))
        got = find(rows)
        formula = dict({k: got[k] for k in ("parts", "line", "top", "also")}, made=round(time.time()))
        write(path("formula"), formula)
        print("\n".join(found_text(rows, got) + [""] + tested_text(with_mine(rows, folder, formula), formula, "찾는 날에 그대로 대 보면(찾은 날이라 좋게 나오는 것이 당연하다)")))
    elif what == "test":
        rows, sealed, formula = read(path("test")), read(path("sealed")), read(FORMULA)
        print("\n".join(confirmed(with_mine([dict(r, y=sealed[r["id"]]) for r in rows], folder, formula), formula)))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
