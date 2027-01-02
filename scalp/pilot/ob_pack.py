# -*- coding: utf-8 -*-
"""신호마다의 기록을 작은 글 파일로 모아 사용자의 텔레그램으로 보낸다. 주문과 상관없다
(사용자 2027-01-01: "우리가 그동안 산 것들을 분석해서 꼭대기가 높았던 것과 아닌 것들을 분리해서 비교하든지 해서 공식을 찾아내야 될 거 같아").

왜      산 것과 안 산 신호마다 사기 30분 전부터 4시간 뒤까지의 호가 · 점수(ob_paths 의 raw)와 체결(ob_probe 의 flow)은 서버에만 있다. 거래 서버에서는 연구를 돌리지 않으므로(고문 11/16)
        서버는 모아서 보내기만 하고, 견주기는 받은 쪽에서 한다.
무엇을  op.START(12/28 09:00 KST)부터의 신호 가운데 4시간을 다 보았고 아직 보내지 않은 것. 체결이 아직 모이지 않은 것은 하루까지 기다렸다가 다음에 보낸다.
        빼는 것: 기존 10종목의 2026-12-24 ~ 2027-01-13(급락 연구의 검증 구간이라 1/14 까지) · 급등한 뒤라 거른 신호(머리의 skip 1. 사지 않는 것이다).
        손익은 들어 있지만(산 것의 판 줄) 키는 들어 있지 않다.
줄이기  한 종목의 신호들은 네 시간 반씩 겹친다. 겹치는 만큼은 같은 읽기라 한 번만 담고, 값은 앞 값과의 차이로 적는다.
        그대로 되살아나는 것: 읽은 때(raw 의 초와 한 자리도 다르지 않다) · 호가 · 마지막 체결가 · 분마다의 신호와 점수와 그 분의 모습 · 사기 전 네 시간의 값, 그리고 사기 전 30분의 잔량과 체결 금액.
        그러니 살 때의 모습과 지금의 법으로 판 셈은 raw 로 셈한 것과 같다(제3세션 2027-01-01: 처음의 판은 초를 0.1초 칸으로 줄여 599.97초가 600초가 되면서 손절이 꺾임 익절로 바뀌었다).
        칸으로 줄이는 것: 산 뒤의 잔량(1% 칸)과 체결 금액(2% 칸) · 30분 거래대금(1% 칸). 산 뒤의 체결이나 잔량을 보고 다시 사는 셈(탐지기의 두 도구가 세는 것 가운데 몇)은 그만큼 다를 수 있다
        (지어낸 시장의 신호 283개로 재면 처음 살지 말지는 모두 같고, 다시 사는 분이 다른 신호가 2 ~ 6개였다).
        담지 않는 것: 줄마다의 거래대금(체결에 있다. 앞 줄 뒤로 거래가 있었으면 되살린 줄에 1, 없었으면 0) · 머리의 rest(견줄 종목들의 값. 그 평균은 분마다 있다) · 체결 칸의 가장 큰 한 건.
        업비트가 적어 준 호가 시각은 앞의 읽기와 달라졌는지만 적는다: 되살린 줄에는 달라진 것을 처음 본 초가 들어간다.
보낼 곳  한 곳뿐이다(receiver): 알림은 여러 방으로 갈 수 있지만 기록은 그 가운데 사람과의 대화 하나로만 가고, 거기서 받았다고 해야 보낸 것이다.
글 파일 한 줄에 base85 3,000바이트씩, 그 안은 bz2 로 누른 JSON 줄들이다. 글로 보내는 것은 대화에 붙일 수 있는 것이 글 파일이라서다.
        그래서 사람이 열면 뜻 없는 글자로 보인다(깨진 것이 아니다). 대화에 붙이면 앱이 그 글을 다 넣어 'Prompt is too long' 이 뜬다 — 그래서 2027-01-02 부터 저절로 보내지 않는다.

쓰기
  python3 ob_pack.py                            모아서 보낸다(서비스 ob-pack. 새 판을 올려도 저절로 돌지 않는다)
  python3 ob_pack.py --to 폴더                   모으기만 한다
  python3 ob_pack.py --open 받은파일… --to 폴더    되살린다: 폴더/paths/raw/<날>/<번호>.jsonl.gz 와 폴더/flow/<날>/<번호>.json.gz. 지금 있는 셈 도구들(ob_paths.py --replay 와 탐지기의 두 도구 --paths --flow)이 그대로 읽는다
"""
import argparse
import base64
import bisect
import bz2
import gzip
import json
import math
import os
import re
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ob_live as ol  # noqa: E402  (텔레그램 설정을 읽는 h3_executor · 기존 10종목)
import ob_paths as op  # noqa: E402  (언제부터의 것인가 · 4시간의 길이)
import ob_pilot as ob  # noqa: E402  (날짜)

VER = 2
BOOK, FLOW, FINE, FIVE, CLOCK = 100.0, 50.0, 1e4, 1e5, 10.0  # 로그의 칸: 잔량 1% · 체결 금액 2%, 소수 넷째 · 다섯째 자리, 읽은 때의 이름표 0.1초
TICK = 1 << 22                                               # 1초를 나눈 눈. 요즘의 때(초)를 담는 배정밀도 수는 이 눈의 정수라, 이것으로 세면 더하고 빼도 어긋나지 않는다
WAIT = 86400                                                 # 체결이 모이기를 기다리는 시간(초)
PART = 4.5e6                                                 # 한 파일에 담는 크기(누른 것, 바이트). 글로 바꾸면 1.25배가 된다
ROW, SIZES = ("bid", "gap", "last", "b15", "a15", "b5", "a5", "b1", "a1", "new"), ("b15", "a15", "b5", "a5", "b1", "a1")
MINUTE = ("flag", "won", "score", "rb", "ra", "rest", "up", "late4", "low")
OURS = re.compile(r"part\d+\.(txt|bz2)")                     # 이 프로그램이 만드는 파일의 이름
FIRST = "# 업비트 호가 시범의 기록(신호마다 사기 30분 전 ~ 4시간 뒤). 여는 법: python3 scalp/pilot/ob_pack.py --open 이파일 --to 폴더\n"


# ---------------------------------------------------------------- 수로 바꾸기
def steps(xs):
    """앞 값과의 차이로. 모르는 것(None)은 그대로 둔다."""
    out, was = [], 0
    for x in xs:
        out.append(None if x is None else x - was)
        was = was if x is None else x
    return out


def whole(ds):
    """steps 를 되돌린다."""
    out, was = [], 0
    for d in ds:
        was += d or 0
        out.append(None if d is None else was)
    return out


def log(x, k=BOOK):
    return round(k * math.log(x)) if x is not None and x > 0 else None


def power(n, k=BOOK):
    return None if n is None else float("%.7g" % math.exp(n / k))


def times(x, k):
    return None if x is None else round(x * k)


def part_of(n, k):
    return None if n is None else n / k


def digits(xs):
    """이 값들을 정수로 만들려면 소수점 아래 몇 자리가 필요한가."""
    return max([0] + [len(("%.10f" % x).rstrip("0").split(".")[1]) for x in set(xs)])


def base(n):
    """1% 칸의 수 n 이 가리키는 잔량을 유효 숫자 다섯 자리의 눈으로 센 것 → (정수, 눈). 원래 잔량은 여기서 0.5% 안이라, 1% 작은 수의 다섯째 자리를 눈으로 쓰면 그것도 이 눈의 정수다."""
    x = math.exp(n / BOOK)
    unit = 10.0 ** (math.floor(math.log10(0.99 * x)) - 4)
    return round(x / unit), unit


def left(x):
    """잔량 x 에서 1% 칸의 것(log)을 뺀 나머지. 둘을 합치면(exact) x 그대로다."""
    if log(x) is None:
        return None
    n, unit = base(log(x))
    return round(x / unit) - n


def exact(n, r):
    """log 와 left → 원래 잔량(유효 숫자 다섯)."""
    if n is None or r is None:
        return None
    k, unit = base(n)
    return float("%.5g" % ((k + r) * unit))


def simple(lo, hi):
    """lo ~ hi 의 정수 가운데 끝에 0 이 가장 많은 것(눌러 담으면 작아진다)."""
    p = 1
    while p < 10 ** 6 and hi // (10 * p) * (10 * p) >= lo:
        p *= 10
    return hi // p * p


class Clock(object):
    """읽은 때. 봇은 한 번에 모든 종목을 읽으므로 한 번의 읽기에는 종목과 상관없이 때가 하나다. raw 에는 신호마다 '산 때부터 몇 초' 가 0.01초 칸으로만 있으니,
    그 읽기를 담은 신호들이 적은 초가 모두 그대로 나오는 때를 하나 고른다(정말 읽은 때가 그런 때라 늘 있다). 이름표 k = 그 때를 0.1초 칸으로 센 수."""

    def __init__(self):
        self.ends = {}                                       # {이름표: (이른 끝, 늦은 끝)} (눈)

    def see(self, k, t, sec):
        """t 에 난 신호가 이 읽기를 sec 초라고 적었다: 때 − t 를 0.01초로 반올림하면 sec 이다."""
        t, s = int(t * TICK), round(100 * sec)
        lo, hi = t + (2 * s - 1) * TICK // 200 + 1, t + ((2 * s + 1) * TICK - 1) // 200
        a, b = self.ends.get(k, (lo, hi))
        self.ends[k] = max(a, lo), min(b, hi)

    def line(self):
        keys = sorted(self.ends)
        return [steps(keys), steps([simple(*(x - k * TICK // 10 for x in self.ends[k])) for k in keys])]


def clock(cols):
    """Clock.line → {이름표: 읽은 때(눈)}."""
    return {k: k * TICK // 10 + x for k, x in zip(*(whole(c) for c in cols))}


def near(ats, at):
    """때의 목록에서 at 의 자리(1초 안의 것). 없으면 None."""
    i = bisect.bisect_left(ats, at - 1)
    return i if i < len(ats) and ats[i] <= at + 1 else None


# ---------------------------------------------------------------- 담기
class Coin(object):
    """한 종목의 하루치(신호가 난 날로). 신호를 난 차례로 add 한다 → line(). watch = 그 글 파일의 Clock."""

    def __init__(self, m, watch):
        self.m, self.watch, self.rows, self.ats, self.close, self.mins, self.told, self.restarts, self.signals, self.mk, self.book = m, watch, [], [], [], [], [], [], [], {}, None      # ats · told = 읽은 때와 분의 때, close = 어느 신호의 사기 전(30분 남짓) 읽기인가, book = 앞 읽기의 호가 시각

    def add(self, lines, flow):
        """raw 한 파일의 줄들 · flow 파일(없으면 None). 앞의 신호가 이미 담은 읽기는 건너뛴다. 쓰다 만 줄도 건너뛴다."""
        head, one, sec, first, k, turn = None, {"cuts": [], "vs": [], "sell": [], "rest": [], "past": []}, -1e5, None, None, -1e5      # sec · k = 지금까지 본 마지막 읽기의 초와 이름표, first = 첫 읽기, turn = 마지막 분의 초
        seen, told = self.ats[-1] if self.ats else -1e18, self.told[-1] if self.told else -1e18
        for line in lines:
            try:
                if line[:1] == "[" and head:
                    sec = float(line[1:line.index(",")])
                    first, at = sec if first is None else first, head["t"] + sec
                    if at > seen + 1:
                        self.row(at, json.loads(line), head["t"])
                        i = len(self.rows) - 1
                    else:
                        i = near(self.ats, at)
                    if i is not None:
                        k = self.rows[i][0]
                        self.watch.see(k, head["t"], sec)
                        self.close[i] = self.close[i] or sec <= 0
                    continue
                x = json.loads(line)
            except ValueError:
                continue
            if not isinstance(x, dict):
                continue
            if "head" in x:
                head = dict(x["head"], rest={"담지 않음": len(x["head"].get("rest") or ())}) if x["head"].get("rest") else x["head"]
            elif "v" in x:
                turn = x["v"][0]
                at = head["t"] + turn
                self.mk[round(at)] = x.get("mk")
                if "rest" in x:
                    one["rest"].append((round(turn / 60.0), times(x["rest"], FINE)))
                if len(x["v"]) > 1:
                    if at > told + 1:
                        self.minute(at, x)
                    i = near(self.told, at)
                    if i is not None:
                        self.watch.see(self.mins[i][0], head["t"], turn)
            elif "restart" in x:
                if k is not None and k not in self.restarts:
                    self.restarts.append(k)
            else:                                            # 어느 읽기(분) 뒤에 적혀 있었나와 함께
                for key, where in (("cuts", sec), ("sell", sec), ("vs", turn), ("past", None)):
                    if key in x:
                        one[key].append([where, x[key]])
        past = [p for _, part in one.pop("past") for p in part]
        unit = 10 ** digits([p[1] for p in past])
        one.update(head=head, span=[first, max(sec, turn)], past=[steps([p[0] for p in past]), steps([times(p[1], unit) for p in past]), unit], rest=[steps(xs) for xs in zip(*one["rest"])], flow=None)
        if flow:
            cols = list(zip(*flow["bins"])) or [()] * 5
            one["flow"] = {"full": int(bool(flow["full"])), "at": steps(cols[0]), "n": cols[3:5]}      # 사기 전의 칸(0 밑)은 금액 그대로, 산 뒤의 칸은 2% 칸의 수
            one["flow"]["won"] = [[round(v) if b < 0 else max(1, log(v, FLOW)) if v > 0 else 0 for b, v in zip(cols[0], col)] for col in cols[1:3]]
        self.signals.append(one)

    def row(self, at, x, t):
        best = (x + [None] * 3)[9:12] if len(x) > 9 else [None] * 3
        book = None if best[2] is None else t + best[2]
        new = None if book is None else int(self.book is None or abs(book - self.book) > 0.01)
        self.book = book if book is not None else self.book
        last = None if not x[7] else True if x[8] is None else x[8]      # 거래가 없었으면 None, 있었지만 마지막 값을 모르면 True(사기 전의 줄이 그렇다)
        self.rows.append((round(CLOCK * at), x[1], x[2], last) + tuple(x[3:7] + best[:2]) + (new,))
        self.ats.append(at)
        self.close.append(False)

    def minute(self, at, x):
        v, by = x["v"] + [None] * 8, x.get("by") or [None] * 3
        flag = bool(v[1]) + 2 * bool(v[2]) + 4 * bool(x.get("late")) + 8 * bool(x.get("hot"))
        score, rb, ra, share = (times(y, FIVE) for y in v[4:8])
        self.mins.append((round(CLOCK * at), flag, log(v[3]), score, rb, ra, None if score is None else share - (score - rb + ra), times(by[0], FINE), by[1], times(by[2], FINE)))
        self.told.append(at)

    def line(self):
        k = 10 ** digits([r[i] for r in self.rows for i in (1, 2, 3) if r[i]])
        cols, mins = list(zip(*self.rows)) or [()] * 11, list(zip(*self.mins)) or [()] * 10
        bid, ask = ([times(x, k) for x in cols[i]] for i in (1, 2))
        row = dict(zip(ROW, [steps(bid), steps([a - b for a, b in zip(ask, bid)]), [x if x is None or x is True else times(x, k) - b for x, b in zip(cols[3], bid)]]
                       + [steps([log(x) for x in c]) for c in cols[4:10]] + [cols[10]]), t=steps(cols[0]))
        fine = [i for i, c in enumerate(self.close) if c]
        return {"coin": self.m, "unit": k, "row": row, "minute": dict(zip(MINUTE, [mins[1]] + [steps(c) for c in mins[2:]]), t=steps(mins[0])),
                "close": [steps(fine)] + [[left(c[i]) for i in fine] for c in cols[4:10]], "restart": self.restarts, "signals": self.signals}


class Part(object):
    """글 파일 하나. add 로 종목의 하루치를 담고 close 하면 글이 된다."""

    def __init__(self, folder, n, watch):
        self.path, self.watch, self.ids, self.kinds, self.ts, self.mk = os.path.join(folder, "part%d" % n), watch, [], [], [], {}
        self.f = bz2.open(self.path + ".bz2", "wt", encoding="utf-8")
        self.f.write(json.dumps({"pack": VER}) + "\n")

    def add(self, coin):
        self.f.write(json.dumps(coin.line(), ensure_ascii=False, separators=(",", ":")) + "\n")
        self.mk.update(coin.mk)
        for s in coin.signals:
            self.ids.append(s["head"]["id"])
            self.kinds.append(s["head"]["kind"])
            self.ts.append(s["head"]["t"])
        return os.path.getsize(self.path + ".bz2") >= PART

    def close(self):
        """분마다의 시장(BTC · 모든 종목의 1분 · 30분 변화 · 오른 종목의 %)과 읽은 때는 종목과 상관없이 같아 끝에 한 번만 적는다."""
        keys = sorted(k for k, v in self.mk.items() if v)
        cols = zip(*[[times(v, k) for v, k in zip(self.mk[i], (1, FINE, FINE, 10))] for i in keys])
        self.f.write(json.dumps({"mk": [steps(keys)] + [steps(c) for c in cols], "clock": self.watch.line()}, separators=(",", ":")) + "\n")
        self.f.close()
        with open(self.path + ".bz2", "rb") as f, open(self.path + ".txt", "w", encoding="utf-8", newline="\n") as out:
            out.write(FIRST)
            for piece in iter(lambda: f.read(3000), b""):
                out.write(base64.b85encode(piece).decode() + "\n")
        os.remove(self.path + ".bz2")
        self.watch = self.mk = None                          # 다 쓴 것은 놓는다(서버의 메모리)
        return self


def todo(state, probe, sent, now):
    """→ ({날: {종목: [(난 때, raw 파일, flow 파일 또는 None)]}}, 빼 둔 10종목의 수, 체결을 기다리는 수)."""
    out, hidden, waiting = {}, 0, 0
    for d, _, fns in os.walk(os.path.join(state, "paths", "raw")):
        for fn in fns:
            oid, raw = fn[:-len(".jsonl.gz")], os.path.join(d, fn)
            if not fn.endswith(".jsonl.gz") or oid in sent:
                continue
            try:
                with gzip.open(raw, "rt", encoding="utf-8") as f:
                    head = json.loads(f.readline())["head"]
            except (OSError, EOFError, ValueError, KeyError, TypeError):
                continue
            flow = os.path.join(probe, "flow", os.path.basename(d), oid + ".json.gz")
            if head["t"] < op.START or head.get("skip") == 1:
                continue
            if head["m"] in ol.BLIND_MARKETS and now < ol.BLIND_UNTIL:
                hidden += 1
            elif not os.path.exists(flow) and now - os.path.getmtime(raw) < WAIT:
                waiting += 1
            else:
                out.setdefault(os.path.basename(d), {}).setdefault(head["m"], []).append((head["t"], raw, flow if os.path.exists(flow) else None))
    return out, hidden, waiting


def pack(groups, folder):
    """→ 글 파일들(Part). 한 번에 한 종목의 하루치만 풀어 둔다(서버의 메모리가 416MB 다)."""
    parts, part, watch = [], None, Clock()
    for day in sorted(groups):
        for m in sorted(groups[day]):
            coin = Coin(m, watch)
            for _t, raw, flow in sorted(groups[day][m]):
                bins = None
                try:
                    if flow:
                        with gzip.open(flow, "rt", encoding="utf-8") as f:
                            bins = json.load(f)
                    with gzip.open(raw, "rt", encoding="utf-8") as f:
                        coin.add(f, bins)
                except (OSError, EOFError, ValueError) as exc:       # 깨진 파일 하나가 나머지를 막지 않는다
                    print("[ob_pack] 읽지 못했다: %s (%s)" % (os.path.basename(raw), type(exc).__name__), flush=True)
            if coin.signals and coin.rows:
                part = part or Part(folder, len(parts) + 1, watch)
                if part.add(coin):
                    parts, part, watch = parts + [part.close()], None, Clock()
    return parts + ([part.close()] if part else [])


# ---------------------------------------------------------------- 되살리기
def opened(paths):
    """받은 글 파일들 → 신호 하나씩 (머리, raw 와 같은 꼴의 줄들, flow 파일과 같은 꼴 또는 None)."""
    for path in paths:
        with open(path, encoding="utf-8") as f:
            data = bz2.decompress(b"".join(base64.b85decode(line.strip()) for line in f if line.strip() and not line.startswith("# ")))
        lines = [json.loads(x) for x in data.decode("utf-8").splitlines()]
        if lines[0].get("pack") != VER:
            raise ValueError("모르는 판의 파일이다: %s" % lines[0])
        cols = [whole(c) for c in lines[-1]["mk"]]
        mk, when = {i: [part_of(v, k) for v, k in zip(vs, (1, FINE, FINE, 10))] for i, *vs in zip(*cols)}, clock(lines[-1]["clock"])
        for c in lines[1:-1]:
            yield from coin_back(c, mk, when)


def sizes_back(c):
    """잔량 여섯 열: 사기 전의 읽기는 원래 숫자, 나머지는 1% 칸의 것."""
    fine = whole(c["close"][0])
    for key, rest in zip(SIZES, c["close"][1:]):
        logs = whole(c["row"][key])
        out = [power(n) for n in logs]
        for i, r in zip(fine, rest):
            out[i] = exact(logs[i], r)
        yield out


def coin_back(c, mk, when):
    """종목의 하루치(Coin.line) → 신호마다 opened 의 것. when = clock 의 것."""
    row, minute = c["row"], c["minute"]
    bid = whole(row["bid"])
    cols = [[x / c["unit"] for x in bid], [(b + g) / c["unit"] for b, g in zip(bid, whole(row["gap"]))]] + list(sizes_back(c))
    cols.append([g if g is None or g is True else (b + g) / c["unit"] for b, g in zip(bid, row["last"])])
    rows = list(zip(whole(row["t"]), *cols, row["new"]))
    mins = list(zip(whole(minute["t"]), minute["flag"], *(whole(minute[k]) for k in MINUTE[1:])))
    for s in c["signals"]:
        head, t = s["head"], int(s["head"]["t"] * TICK)
        sec_of = lambda k: round((when[k] - t) / TICK, 2)     # 이 신호의 raw 가 적은 초 그대로      # noqa: E731
        body, book, (first, end) = [], None, s["span"]
        for k, *x, last, new in rows:
            sec = sec_of(k)
            if first is not None and first <= sec <= end:     # 그 신호의 파일에 있던 첫 읽기부터 마지막 읽기까지
                book = sec if new or book is None and new is not None else book
                did, last = int(last is not None and sec > first), None if last is True or sec < head["from"] else last      # raw 처럼: 첫 줄의 거래대금은 0, 기록을 시작하기 전 줄의 마지막 체결가는 모른다
                body.append((sec, 3, [sec] + x[:6] + [did, last] + ([] if new is None and x[6] is None and x[7] is None else x[6:] + [None if new is None else book])))
        rest = dict(zip(*(whole(xs) for xs in s["rest"]))) if s["rest"] else {}
        for k, flag, won, score, rb, ra, off, up, late4, low in mins:
            sec, sharp = sec_of(k), round(k / CLOCK)
            if head["from"] + 1 < sec <= end:
                v = [sec, flag & 1, flag >> 1 & 1, power(won) or 0.0]
                if score is not None:
                    v += [score / FIVE, rb / FIVE, ra / FIVE, (score - rb + ra + off) / FIVE]
                x = {"v": v, "mk": next((mk[j] for j in (sharp, sharp - 1, sharp + 1) if j in mk), None)}      # 시각의 칸 때문에 1초 어긋날 수 있다
                x.update({k: 1 for k, bit in (("late", 4), ("hot", 8)) if flag & bit})
                if flag & 1 and late4 is not None:                                           # 12/29 15:51 앞의 판은 적지 않았다: '모름' 이 아니라 없던 것으로 되살린다
                    x["by"] = [part_of(up, FINE), late4, part_of(low, FINE)]
                if round(sec / 60.0) in rest:                                                # 이것도(12/30 저녁부터)
                    x["rest"] = part_of(rest[round(sec / 60.0)], FINE)
                body.append((sec, 1, x))
        body += [(sec_of(k), 4, {"restart": 1}) for k in c["restart"] if 0 <= sec_of(k) < end]
        body += [(sec, i, {key: x}) for key, i in (("vs", 2), ("sell", 5), ("cuts", 6)) for sec, x in s[key]]      # 한 읽기에서 적는 차례: 분 · 견줌 · 줄 · 다시 띄움 · 판 것 · 경계
        past = [[sec, v / s["past"][2]] for sec, v in zip(whole(s["past"][0]), whole(s["past"][1]))]
        flow = s["flow"] and {"id": head["id"], "m": head["m"], "t": head["t"], "full": bool(s["flow"]["full"]), "bin_sec": 5,
                              "bins": [[k] + [v if k < 0 else round(math.exp(v / FLOW)) if v else 0 for v in (a, b)] + [n, o] for k, a, b, n, o in zip(whole(s["flow"]["at"]), *s["flow"]["won"], *s["flow"]["n"])]}
        yield head, [{"head": head}, {"past": past}] + [x for _sec, _i, x in sorted(body, key=lambda b: b[:2])], flow


def restore(paths, folder):
    """→ 되살린 신호의 수."""
    n = 0
    for head, lines, flow in opened(paths):
        day, name = ob.utc_day(head["t"]).replace("-", ""), os.path.basename(head["id"])
        for where, text in (("paths/raw/%s/%s.jsonl.gz" % (day, name), "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines)),
                            ("flow/%s/%s.json.gz" % (day, name), flow and json.dumps(flow))):
            if text:
                path = os.path.join(folder, where)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with gzip.open(path, "wt", encoding="utf-8", compresslevel=1) as f:
                    f.write(text)
        n += 1
    return n


# ---------------------------------------------------------------- 보내기
def post(token, chat, path, name, caption):
    """→ 전달됐는가. 탈이 나도 까닭의 이름만 찍는다(주소에 토큰이 들어 있다)."""
    mark = "ob-pack-%d" % time.time_ns()
    body = "".join('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (mark, k, v) for k, v in (("chat_id", chat), ("caption", caption)))
    body += '--%s\r\nContent-Disposition: form-data; name="document"; filename="%s"\r\nContent-Type: text/plain\r\n\r\n' % (mark, name)
    try:
        with open(path, "rb") as f:
            data = body.encode() + f.read() + ("\r\n--%s--\r\n" % mark).encode()
        req = urllib.request.Request("https://api.telegram.org/bot%s/sendDocument" % token, data=data, headers={"Content-Type": "multipart/form-data; boundary=" + mark})
        return json.loads(urllib.request.urlopen(req, timeout=300).read().decode("utf-8", "replace")).get("ok") is True
    except Exception as exc:
        print("[ob_pack] 텔레그램으로 보내지 못했다: %s" % type(exc).__name__, flush=True)
        return False


def tell(part, i, n):
    when = lambda t: time.strftime("%m/%d %H시", time.gmtime(t + 9 * 3600))      # noqa: E731
    return ("[호가 시범] 신호들의 기록 %d/%d · %s ~ %s · 신호 %d번(산 것 %d번). 눌러 담은 것이라 열면 뜻 없는 글자로 보이는 것이 정상이다. 클로드 대화에는 붙이지 않는다(너무 커서 Prompt is too long 이 뜬다). 키는 들어 있지 않다"
            % (i, n, when(min(part.ts)), when(max(part.ts)), len(part.ids), part.kinds.count("buy")))


def receiver(chats):
    """기록을 받을 한 곳: 사람과의 대화(번호가 + 다) 가운데 첫째. 방과 채널(번호가 − 거나 @이름)에는 다른 사람이 있을 수 있어 보내지 않는다. 알림이 가는 곳이 하나뿐이면 그곳이 방이라도 거기다. 정할 수 없으면 None."""
    people = [c for c in chats if str(c).strip().isdigit()]
    return people[0] if people else chats[0] if len(chats) == 1 else None


def send(parts, token, chat, note):
    """하나씩 보낸다. 그곳이 받았다고 답하면 그 번호들을 note 에 적어 다시 보내지 않는다 → 보낸 파일의 수."""
    done = 0
    for i, part in enumerate(parts, 1):
        name = "ob_records_%s_%dof%d.txt" % (time.strftime("%m%d_%H%M", time.gmtime(max(part.ts) + 9 * 3600)), i, len(parts))
        for gap in (20, 60, 0):
            if post(token, chat, part.path + ".txt", name, tell(part, i, len(parts))):
                done += 1
                with open(note, "a", encoding="utf-8") as f:
                    f.write("".join(x + "\n" for x in part.ids))
                break
            time.sleep(gap)
    return done


def main(argv=None):
    ap = argparse.ArgumentParser(description="신호마다의 기록을 모아 사용자의 텔레그램으로 보낸다(주문 없음)")
    ap.add_argument("--open", nargs="+", metavar="파일", help="받은 글 파일들을 되살린다")
    ap.add_argument("--to", metavar="폴더", help="보내지 않고 이 폴더에 둔다")
    a = ap.parse_args(argv)
    if a.open:
        if not a.to:
            print("--to 로 되살릴 폴더를 적는다")
            return 2
        print("되살린 신호 %d번 → %s" % (restore(a.open, a.to), a.to))
        return 0
    home = lambda key, name: os.path.expanduser(os.environ.get(key) or "~/" + name)      # noqa: E731
    state, probe, own = home("OB_PILOT_STATE_DIR", "ob_pilot_state"), home("OB_PROBE_DIR", "ob_probe_state"), home("OB_PACK_DIR", "ob_pack_state")
    folder, note = a.to or own, os.path.join(own, "sent.txt")
    env = dict(os.environ)
    if not a.to:
        ol.hx.load_env_file(env.get("OB_PILOT_ENV_FILE") or "/home/ubuntu/bot/.env", env)
    token, chats = ol.hx.telegram_settings(env)
    del env
    if not a.to and not (token and receiver(chats)):
        print("[ob_pack] " + ("기록을 보낼 사람과의 대화를 정하지 못했다(방만 여럿이다)" if token and chats else "텔레그램 설정이 없어 보내지 못한다"))
        return 1
    os.makedirs(folder, exist_ok=True)
    old = sorted(fn for fn in os.listdir(folder) if OURS.fullmatch(fn))
    if a.to and old:                                         # 누가 둔 것인지 모른다: 지우지도 덮어쓰지도 않는다
        print("%s 에 이미 %s 이 있다. 빈 폴더를 적는다" % (folder, old[0]))
        return 2
    for fn in old:                                           # 제 폴더에 지난번에 하다 만 것
        os.remove(os.path.join(folder, fn))
    sent = set()
    if not a.to and os.path.exists(note):
        with open(note, encoding="utf-8") as f:
            sent = set(f.read().split())
    groups, hidden, waiting = todo(state, probe, sent, time.time())
    parts = pack(groups, folder)
    print("[ob_pack] 신호 %d번(산 것 %d번) · 파일 %d개 %.1fMB · 1/14 까지 빼 둔 10종목 %d번 · 체결을 기다리는 것 %d번" % (
        sum(len(p.ids) for p in parts), sum(p.kinds.count("buy") for p in parts), len(parts), sum(os.path.getsize(p.path + ".txt") for p in parts) / 1e6, hidden, waiting), flush=True)
    if a.to or not parts:
        return 0
    done = send(parts, token, receiver(chats), note)
    for p in parts:
        os.remove(p.path + ".txt")
    print("[ob_pack] 보낸 파일 %d / %d" % (done, len(parts)), flush=True)
    return 0 if done == len(parts) else 1


if __name__ == "__main__":
    sys.exit(main())
