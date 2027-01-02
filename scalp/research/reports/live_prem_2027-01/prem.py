#!/usr/bin/env python3
"""업비트에서만 비싸진 코인은 덜 오르나: 같은 코인의 바이낸스 값과 견준 웃돈으로 신호를 나눠 본다([탐색]. 서버 밖에서만 돌리고 주문은 없다). 식과 기준은 plan.md, 결과는 result.md.

  python3 prem.py load <받은 시세/live> <작업>                 1초 · 1분 봉을 종목마다 한 줄로(작업/price.npz)
  python3 prem.py look <되살린 기록> <작업> <rows.npz> [stops 작업]    으뜸 · 받침 1 · 참고. rows.npz = live_minute 의 minute.py rows 가 낸 것
  python3 prem.py money <되살린 기록> <작업> <stops 작업> [씨앗 수]    웃돈이 0 이하인 분에만 사면 ↔ 지금 ↔ 아무 분
  python3 prem.py month <받은 시세/month>                      받침 2: 12월의 공개 1분봉
  python3 prem.py chase <되살린 기록> <작업>                   둘째 물음: 크게 벌어진 순간만 사면
"""
import glob
import gzip
import io
import json
import os
import random
import sys
import zipfile
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", d) for d in ("live_minute_2027-01", "live_peak_2027-01")]
import minute as mi  # noqa: E402
import hold  # noqa: E402

pk, op, ot = hold.pk, hold.op, hold.ot
BASE, END = 1798329600, 1798768200                                 # 12/27 00:00 ~ 1/1 01:50 UTC
SEC0, LATE, STALE, DAY, ODD = 1798416000, 1, 300, 1440, 3.0        # 1초 봉은 12/28 00:00 UTC 부터 · 판단한 때보다 1초 앞까지 닫힌 것만 · 직전 5분에 거래가 없으면 모른다 · 24시간 · 종목의 가운데값이 ±3% 밖이면 뺀다
SPLIT = pk.FIND_END                                                # 12/31 05:00 KST
MON0, MON1, BIG, WIDE = 1795996800, 1798416000, 1e9, 3.0           # 11/30 00:00 ~ 12/28 00:00 UTC · 24시간 거래대금 10억 · 4시간 폭 3%


# ---------------------------------------------------------------- 시세 → 종목마다 한 줄
def table(path, cols, skip=0):
    """zip 안의 csv → 숫자 표. 바이낸스는 모두 숫자, 머리줄이 있으면(선물) 뺀다."""
    with zipfile.ZipFile(path) as z:
        text = z.read(z.namelist()[0]).decode("utf-8-sig")
    if not text[:1].isdigit():
        text = text[text.index("\n") + 1:]
    return np.fromstring(text.replace("\n", ","), sep=",").reshape(-1, cols) if text.strip() else np.zeros((0, cols))


def candles(path):
    """업비트 csv(date_time_utc, open, high, low, close, 거래대금, 거래량) → (초, 시가, 고가, 저가, 종가, 거래대금)."""
    with zipfile.ZipFile(path) as z:
        rows = [x.split(",") for x in z.read(z.namelist()[0]).decode("utf-8-sig").splitlines()[1:] if x]
    if not rows:
        return np.zeros((0, 6))
    at = np.array([x[0] for x in rows], "datetime64[s]").astype(np.int64)
    return np.column_stack([at, np.array([x[1:6] for x in rows], float)])


def fill(at, px, size, start, step, n):
    """띄엄띄엄 있는 봉 → 칸마다 (마지막 종가, 거래). 앞의 것이 없으면 nan."""
    k = ((at - start) // step).astype(np.int64)
    ok = (k >= 0) & (k < n)
    close, won = np.full(n, np.nan), np.zeros(n)
    close[k[ok]], won[k[ok]] = px[ok], size[ok]
    last = np.where(np.isfinite(close), np.arange(n), 0)
    return close[np.maximum.accumulate(last)], won


def sheets(folder, name, binance):
    """한 종목의 날 파일들과 1/1 의 앞 시간(tail) → (초, 종가, 거래)."""
    got = []
    for p in sorted(glob.glob(os.path.join(folder, name + "_2*.zip"))):
        if binance:
            x = table(p, 12)
            got.append(np.column_stack([x[:, 0] / (1e6 if len(x) and x[0, 0] > 1e15 else 1e3), x[:, 4], x[:, 7]]))
        else:
            got.append(candles(p)[:, [0, 4, 5]])
    tail = os.path.join(folder, name + "_tail.json")
    if os.path.exists(tail):
        with open(tail) as f:
            rows = json.load(f)
        if binance:
            got.append(np.array([(x[0] / 1e3, float(x[4]), float(x[7])) for x in rows], float).reshape(-1, 3))
        else:
            at = np.array([x["candle_date_time_utc"] for x in rows], "datetime64[s]").astype(np.int64)
            got.append(np.column_stack([at, [x["trade_price"] for x in rows], [x["candle_acc_trade_price"] for x in rows]])[::-1] if len(rows) else np.zeros((0, 3)))
    return np.concatenate(got) if got else np.zeros((0, 3))


def coin_sheet(job):
    folder, c, spot = job
    n1, n60, out = END - SEC0, (END - BASE) // 60, {}
    if spot:
        x = sheets(os.path.join(folder, "bn1s"), c, True)
        out["s"], won = fill(x[:, 0], x[:, 1], x[:, 2], SEC0, 1, n1)
        out["sv"] = np.concatenate([[0.0], np.cumsum(won)])
    x = sheets(os.path.join(folder, "bn1m" if spot else "perp1m"), c, True)
    out["m"], won = fill(x[:, 0], x[:, 1], x[:, 2], BASE, 60, n60)
    out["mv"] = np.concatenate([[0.0], np.cumsum(won)])
    x = sheets(os.path.join(folder, "up1m"), c, False)
    out["u"], won = fill(x[:, 0], x[:, 1], x[:, 2], BASE, 60, n60)
    out["uv"] = np.concatenate([[0.0], np.cumsum(won)])
    return c, out


def load(folder, work):
    with open(os.path.join(folder, "coins.json")) as f:
        coins = json.load(f)
    jobs = [(folder, c, c in coins["spot"]) for c in coins["spot"] + coins["perp"]]
    with Pool(4) as pool:
        got = dict(pool.map(coin_sheet, jobs, 2))
    usdt = sheets(os.path.join(folder, "up1m"), "USDT", False)
    keep = {"%s|%s" % (c, k): v for c, d in got.items() for k, v in d.items()}
    keep["USDT|u"] = fill(usdt[:, 0], usdt[:, 1], usdt[:, 2], BASE, 60, (END - BASE) // 60)[0]
    os.makedirs(work, exist_ok=True)
    np.savez(os.path.join(work, "price.npz"), **keep)
    print("종목 %d(현물 %d · 선물만 %d)" % (len(got), len(coins["spot"]), len(coins["perp"])))


# ---------------------------------------------------------------- 웃돈
class Prices(object):
    """판단한 때까지 닫힌 봉만 쓰는 웃돈. 모르면 nan."""

    def __init__(self, data):
        self.by = {}
        for k in data:
            c, what = k.split("|")
            self.by.setdefault(c, {})[what] = data[k]
        self.usd = self.by.pop("USDT")["u"]
        self.odd = set()
        for c, d in self.by.items():                         # 분 종가의 웃돈: 두 시장 모두 직전 5분에 거래가 있던 분만
            k = np.arange(len(d["m"]))
            lo = np.maximum(k + 1 - STALE // 60, 0)
            ok = (d["mv"][k + 1] > d["mv"][lo]) & (d["uv"][k + 1] > d["uv"][lo])
            d["p"] = np.where(ok, 100.0 * (d["u"] / (d["m"] * self.usd) - 1), np.nan)
            if not abs(np.nanmedian(d["p"])) <= ODD if np.isfinite(d["p"]).any() else True:
                self.odd.add(c)

    def has(self, c):
        return c in self.by and c not in self.odd

    def abroad(self, c, t):
        """t 에 알 수 있던 바이낸스 값(달러)."""
        d = self.by.get(c)
        if d is None or c in self.odd:
            return np.nan
        if "s" in d:                                         # 1초 봉 k 는 SEC0 + k + 1 에 닫힌다
            k, px, won, back = int(np.floor(t - LATE - 1 - SEC0)), d["s"], d["sv"], STALE
        else:
            k, px, won, back = int(t // 60) - 1 - BASE // 60, d["m"], d["mv"], STALE // 60
        if k < 0 or k >= len(px) or won[k + 1] <= won[max(k + 1 - back, 0)]:
            return np.nan
        return px[k]

    def prem(self, c, t, px):
        """업비트 값 px 의 웃돈(%)."""
        k = int(t // 60) - 1 - BASE // 60
        usd = self.usd[k] if 0 <= k < len(self.usd) else np.nan
        return 100.0 * (px / (self.abroad(c, t) * usd) - 1)

    def past(self, c, t):
        """t 에 닫혀 있던 마지막 분까지의 분 종가 웃돈 → (직전 24시간의 가운데값, 15분 동안의 변화)."""
        if not self.has(c):
            return np.nan, np.nan
        p, k = self.by[c]["p"], int(t // 60) - 1 - BASE // 60
        day = p[max(k + 1 - DAY, 0):k + 1]
        day = day[np.isfinite(day)]
        return float(np.median(day)) if len(day) >= 60 else np.nan, p[k] - p[k - 15] if 15 <= k < len(p) else np.nan


def prices(work):
    with np.load(os.path.join(work, "price.npz")) as z:
        return Prices({k: z[k] for k in z.files})


# ---------------------------------------------------------------- 재기
def quotes(path):
    """→ 머리와 [[초, 매수1, 매도1], …]."""
    head, rows = None, []
    for line in gzip.open(path, "rt", encoding="utf-8"):
        if line[0] == "[":
            x = json.loads(line)
            if x[1] and x[2] and (not rows or x[0] > rows[-1][0]):
                rows.append(x[:3])
        elif line.startswith('{"head"'):
            head = json.loads(line)["head"]
    return {k: head[k] for k in ("id", "m", "t", "bb", "ba")}, np.array(rows, float).reshape(-1, 3)


def files(folder):
    return sorted(glob.glob(os.path.join(folder, "paths", "raw", "*", "*.jsonl.gz")))


def say(got, n=3):
    return "모자람" if not np.isfinite(got[0]) else "%+.*f%%p(±%.*f)" % (n, got[0], n, 2 * got[1])


def parted(x, y, t, coin, share, of=None, n=3):
    """x 가 낮은 몫 − 높은 몫의 y 차이와, 앞뒤로 나눈 것. of = 자르는 값을 정하는 줄들."""
    ok = np.isfinite(x) & np.isfinite(y)
    cut = np.percentile(x[ok if of is None else of & np.isfinite(x)], [100 * share, 100 - 100 * share])
    lo, hi = ok & (x <= cut[0]), ok & (x >= cut[1])
    a, b = t < SPLIT, t >= SPLIT
    return "%s · 앞 %s 뒤 %s · 낮은 쪽 %+.3f%% 높은 쪽 %+.3f%% · 자른 값 %+.2f / %+.2f · %d ↔ %d" % (
        say(mi.gap(y, lo, hi, t, coin), n), say(mi.gap(y, lo & a, hi & a, t, coin), n), say(mi.gap(y, lo & b, hi & b, t, coin), n), y[lo].mean(), y[hi].mean(), cut[0], cut[1], lo.sum(), hi.sum())


def look(folder, work, rows, stops_work):
    P = prices(work)
    with Pool(4) as pool:
        path = {h["id"]: (h, a) for h, a in pool.map(quotes, files(folder), 8)}
    with open(os.path.join(stops_work, "stop_1.json")) as f:
        sig = [r for r in json.load(f)]
    name = lambda m: m.split("-", 1)[1]      # noqa: E731
    who = {m: i for i, m in enumerate(sorted({r["m"] for r in sig}))}
    t, coin = np.array([r["t"] for r in sig]), np.array([who[r["m"]] for r in sig])
    y = np.array([r["y"]["out"]["base"][2] for r in sig], float)
    mid = np.array([(path[r["id"]][0]["bb"] + path[r["id"]][0]["ba"]) / 2.0 for r in sig])
    x = np.array([P.prem(name(r["m"]), r["t"], v) for r, v in zip(sig, mid)])
    past = np.array([P.past(name(r["m"]), r["t"]) for r in sig])
    score = np.array([(r.get("sig") or {}).get("score") or np.nan for r in sig], float)
    ok = np.isfinite(x)
    print("신호 %d번 · 바이낸스에 있어 웃돈을 아는 것 %d번(한 번 %+.3f%%) · 모르는 것 %d번(%+.3f%%) · 이름만 같거나 멈춘 종목 %s" % (len(sig), ok.sum(), y[ok].mean(), (~ok).sum(), y[~ok].mean(), " ".join(sorted(P.odd)) or "없음"))
    print("웃돈: 10 · 25 · 50 · 75 · 90%% 자리 %s · 0 이하 %.0f%%" % (" · ".join("%+.2f" % v for v in np.percentile(x[ok], [10, 25, 50, 75, 90])), 100.0 * (x[ok] <= 0).mean()))
    print("으뜸  웃돈 낮은 3분의 1 − 높은 3분의 1: " + parted(x, y, t, coin, 1 / 3.0))
    five = np.searchsorted(np.percentile(x[ok], [20, 40, 60, 80]), x[ok])
    print("      다섯 칸(낮은 쪽부터): " + " · ".join("%+.2f%%(이김 %.0f%%)" % (y[ok][five == k].mean(), 100 * (y[ok][five == k] > 0).mean()) for k in range(5)))
    for what, v in (("웃돈 − 24시간 가운데값", x - past[:, 0]), ("웃돈의 15분 변화", past[:, 1])):
        print("참고  %s: %s" % (what, parted(v, y, t, coin, 1 / 3.0)))
    good = ok & np.isfinite(score)
    a, b = x <= np.median(x[good]), score >= np.median(score[good])
    print("참고  웃돈 낮은 반 × 점수 높은 반: " + " · ".join("%s %+.3f%%(%d번)" % (w, y[good & e].mean(), (good & e).sum()) for w, e in (("둘 다", a & b), ("웃돈만", a & ~b), ("점수만", ~a & b), ("아님", ~a & ~b))))
    minutes(P, path, rows, sig, who)


def minutes(P, path, rows, sig, who):
    """받침 1: 모든 1분. 그 분을 판단한 읽기의 1호가 가운데로 웃돈을 낸다."""
    z = np.load(rows)
    c, once, t0, s = dict(zip(mi.COLS, z["rows"].T)), z["once"], z["t0"], z["sig"]
    by = {(round(r["t"], 3), who[r["m"]]): r["id"] for r in sig}
    first = {k: i for i, k in reversed(list(enumerate(s)))}
    ids = [by[round(t0[k], 3), int(z["coin"][first[k]])] for k in range(len(t0))]
    x, lead = np.full(len(s), np.nan), np.full(len(s), np.nan)
    for i in np.flatnonzero(once):
        h, a = path[ids[s[i]]]
        m, sec, t = h["m"].split("-", 1)[1], c["sec"][i], c["t"][i]
        if not P.has(m):
            continue
        k = int(np.searchsorted(a[:, 0], sec + 1e-6, side="right")) - 1
        now = (a[k, 1] + a[k, 2]) / 2.0 if k >= 0 else (h["bb"] + h["ba"]) / 2.0
        x[i] = P.prem(m, t, now)
        j = int(np.searchsorted(a[:, 0], sec - 60 + 1e-6, side="right")) - 1
        if j >= 0 and abs(a[j, 0] - (sec - 60)) <= 10:
            lead[i] = 100.0 * (P.abroad(m, t) / P.abroad(m, t - 60) - 2 * now / (a[j, 1] + a[j, 2]))
    ok = once & np.isfinite(x)
    print("모든 1분 %d줄 가운데 웃돈을 아는 것 %d줄" % (once.sum(), ok.sum()))
    for what, v in (("웃돈", x), ("바이낸스가 먼저(60초)", -lead)):
        for key, name in (("up30", "30분 뒤 매수 1호가"), ("up5", "5분 뒤 매수 1호가"), ("now", "그 분에 샀다면 순이익")):
            e = ok & np.isfinite(v) & np.isfinite(c[key])
            print("%s  %s 낮은 5분의 1 − 높은 5분의 1, %s: %s" % ("받침1" if v is x else "참고 ", what if v is x else "업비트가 먼저 오른 만큼", name, parted(v[e], c[key][e], c["t"][e], z["coin"][e], 0.2)))
    on = ok & (c["on"] > 0) & np.isfinite(c["now"])
    for what, e in (("신호가 켜진 분", on), ("그 가운데 웃돈 0 이하", on & (x <= 0)), ("그 가운데 웃돈이 낮은 5분의 1", on & (x <= np.percentile(x[on], 20)))):
        i = mi.thin(e, c["t"], c["end"], z["coin"])
        v = mi.level(c["now"][i], c["t"][i], z["coin"][i])
        print("      %s에 사면: 한 번 %+.3f%%(±%.3f) · 이김 %.0f%% · %d번 · 몫 %.0f%%" % (what, v[0], 2 * v[1], 100 * (c["now"][i] > 0).mean(), len(i), 100.0 * e.sum() / on.sum()))


# ---------------------------------------------------------------- 돈으로
def cheap(job):
    """한 신호를 '웃돈이 0 이하인 분에만' 사는 것으로 걸어 본다. seed 가 있으면 남의 웃돈으로(plan.md 의 '아무 분')."""
    path, seed = job

    def fits(self, sec):
        c, t = self.head["m"].split("-", 1)[1], self.head["t"] + sec
        if not P.has(c):
            return False, dict.fromkeys(ot.SHOWN)
        if seed is None:
            x = P.prem(c, t, self.mid[-1] if self.mid else (self.head["bb"] + self.head["ba"]) / 2.0)
        elif not np.isfinite(P.abroad(c, t)):
            x = np.nan
        else:
            other, shift = BORROW[seed][c]
            p = P.by[other]["p"][DAY:]                       # 12/28 부터의 분들을 둥글게 민다
            x = p[(int(t // 60) - 1 - BASE // 60 - DAY + shift) % len(p)]
        return bool(x <= 0), dict.fromkeys(ot.SHOWN)
    ot.Look.rising = fits
    with gzip.open(path.replace(os.path.join("paths", "raw"), "flow").replace(".jsonl.gz", ".json.gz"), "rt", encoding="utf-8") as f:
        got = json.load(f)
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return os.path.basename(path)[:-9], [x for x in ot.walk(f, ot.Tape(got["bins"], got["full"])) if x][0]["buy"]["e"]


def borrow(seed):
    """종목마다 (남의 종목, 몇 분 민 때)."""
    dice, coins = random.Random(seed), sorted(c for c in P.by if P.has(c))
    n = len(P.by[coins[0]]["p"]) - DAY
    return {c: (dice.choice([o for o in coins if o != c]), dice.randrange(360, n - 360)) for c in coins}


def money(folder, work, stops_work, seeds=20):
    global P, BORROW
    P = prices(work)
    with open(os.path.join(stops_work, "stop_1.json")) as f:
        now = json.load(f)
    BORROW = {s: borrow(s) for s in range(int(seeds))}
    here = [r for r in now if P.has(r["m"].split("-", 1)[1])]
    for what, rows in (("지금", now), ("바이낸스에 있는 종목만 지금처럼", here)):
        print("%s: %s" % (what, " | ".join("자리 %d %s" % (n, hold.line(rows, "base", n)[0]) for n in (3, 2))), flush=True)
    with Pool(4) as pool:
        for seed in [None] + sorted(BORROW):
            picked = dict(pool.imap_unordered(cheap, [(p, seed) for p in files(folder)], 16))
            rows = [dict(r, y=dict(r["y"], up=picked[r["id"]])) for r in here]
            print("%s: %s" % ("웃돈 0 이하인 분에만" if seed is None else "아무 분(씨앗 %d)" % seed, " | ".join("자리 %d %s" % (n, hold.line(rows, "up", n)[0]) for n in (3, 2))), flush=True)


# ---------------------------------------------------------------- 둘째 물음: 크게 벌어진 순간
GAPS, STOP, HOLD, NEXT, CUT = (0.5, 0.3, 1.0), 0.01, 1800.0, 15.0, 60.0      # 벌어짐(첫째가 으뜸) · 손절 · 30분 · 다음 읽기는 이 안에 · 이보다 끊기면 뺀다


def follow(t, bid, ask, far, usual, gap):
    """한 종목의 읽기들을 차례로: 벌어짐이 gap 이상이면 그다음 읽기에 산다 → [(산 때, 순이익 %, 까닭, 든 초, 살 때 남은 벌어짐, 그동안 바이낸스의 변화 %), …]. far = 바이낸스 값(원), usual = 평소 웃돈(%)."""
    dear = 100.0 * (ask / far - 1)
    hit, got, i, n = np.flatnonzero(usual - dear >= gap), [], 0, len(t)
    while True:
        k = np.searchsorted(hit, i)
        if k >= len(hit) or hit[k] + 1 >= n:
            return got
        b = hit[k] + 1
        if t[b] - t[b - 1] > NEXT:
            i = b
            continue
        j, why = b + 1, None
        while j < n and t[j] - t[j - 1] <= CUT:
            if bid[j] <= ask[b] * (1 - STOP) * (1 + 1e-9):
                why = "손절"
            elif 100.0 * (bid[j] / far[j] - 1) >= usual[j]:
                why = "돌아옴"
            elif t[j] - t[b] >= HOLD:
                why = "30분"
            if why:
                got.append((t[b], 100.0 * (bid[j] * (1 - op.FEE) / (ask[b] * (1 + op.FEE)) - 1), why, t[j] - t[b], usual[b] - dear[b], 100.0 * (far[j] / far[b] - 1)))
                break
            j += 1
        i = j


def chase(folder, work):
    P = prices(work)
    with Pool(4) as pool:
        told = pool.map(quotes, files(folder), 8)
    by, rows = {}, {g: [] for g in GAPS}
    for h, a in told:
        if P.has(h["m"].split("-", 1)[1]):
            by.setdefault(h["m"].split("-", 1)[1], []).append(np.column_stack([h["t"] + a[:, 0], a[:, 1:]]))
    seen = 0
    for n, (c, parts) in enumerate(sorted(by.items())):
        a = np.concatenate(parts)
        a = a[np.argsort(a[:, 0], kind="stable")]
        a = a[np.concatenate([[True], np.diff(a[:, 0]) > 2.0]) & (a[:, 0] < END)]      # 겹쳐 적힌 같은 읽기는 한 번만 · 시세를 받은 데까지
        far = np.array([P.abroad(c, t) for t in a[:, 0]]) * P.usd[(a[:, 0] // 60).astype(int) - 1 - BASE // 60]
        m = (a[:, 0] // 60).astype(int)
        day = {k: P.past(c, 60.0 * k)[0] for k in np.unique(m)}
        usual = np.array([day[k] for k in m])
        seen += np.isfinite(far * usual).sum()
        for g in GAPS:
            rows[g] += [x + (n,) for x in follow(a[:, 0], a[:, 1], a[:, 2], far, usual, g)]
    print("읽기 %d번(종목 %d)" % (seen, len(by)))
    for g in GAPS:
        r = rows[g]
        t, y, left, moved, who = (np.array([x[i] for x in r], float) for i in (0, 1, 4, 5, 6))
        if len(r) < 2:
            print("  벌어짐 %.1f%% 이상: %d번뿐" % (g, len(r)))
            continue
        parts = " · ".join("%s %+.3f%%(%d번)" % (w, y[e].mean(), e.sum()) for w, e in (("앞", t < SPLIT), ("뒤", t >= SPLIT)) if e.any())
        why = " · ".join("%s %d번 %+.2f%%" % (w, len(v), np.mean(v)) for w, v in ((w, [x[1] for x in r if x[2] == w]) for w in ("돌아옴", "손절", "30분")) if v)
        v = mi.level(y, t, who.astype(int))
        print("%s벌어짐 %.1f%% 이상: %d번 · 종목 %d · 한 번 %+.3f%%(±%.3f) · 이김 %.0f%% · 가운데값 %.0f초 | %s | %s" % ("으뜸  " if g == GAPS[0] else "참고  ", g, len(r), len(set(who)), v[0], 2 * v[1], 100 * (y > 0).mean(), np.median([x[3] for x in r]), parts, why))
        back = np.array([x[2] == "돌아옴" for x in r])
        print("      돌아와서 판 것: 살 때 남은 벌어짐 %.2f%% · 그동안 바이낸스 %+.2f%%" % (left[back].mean(), moved[back].mean()))


# ---------------------------------------------------------------- 받침 2: 12월
def rolled(x, n, how):
    """칸마다 직전 n 칸(제 칸까지)의 최고 · 최저."""
    pad = np.concatenate([np.full(n - 1, np.nan), x])
    view = np.lib.stride_tricks.sliding_window_view(pad, n)
    return (np.nanmax if how > 0 else np.nanmin)(view, axis=1)


def coin_month(job):
    folder, c, usd = job
    n = (MON1 - MON0) // 60 + 241
    up = [candles(p) for p in sorted(glob.glob(os.path.join(folder, "up1m", c + "_2026*.zip")))]
    bn = [table(p, 12) for p in sorted(glob.glob(os.path.join(folder, "bn1m", c + "_2026*.zip")))]
    if not up or not bn:
        return None
    up, bn = np.concatenate(up), np.concatenate(bn)
    k = ((up[:, 0] - MON0) // 60).astype(np.int64)
    ok = (k >= 0) & (k < n)
    k, up = k[ok], up[ok]
    op_, hi, lo, won = (np.full(n, np.nan) for _ in range(4))
    op_[k], hi[k], lo[k], won[k] = up[:, 1], up[:, 2], up[:, 3], up[:, 5]
    close, _ = fill(up[:, 0], up[:, 4], up[:, 5], MON0, 60, n)
    far, bwon = fill(bn[:, 0] / 1e6, bn[:, 4], bn[:, 7], MON0, 60, n)
    sums, bsum = np.concatenate([[0.0], np.cumsum(np.nan_to_num(won))]), np.concatenate([[0.0], np.cumsum(bwon)])
    d = np.arange(DAY, (MON1 - MON0) // 60, 5)
    prem = 100.0 * (close / (far * usd) - 1)
    fresh = (sums[d + 1] > sums[d - 4]) & (bsum[d + 1] > bsum[d - 4])
    wide = 100.0 * (rolled(hi, 240, 1)[d] / rolled(lo, 240, -1)[d] - 1)
    buy = np.full(len(d), np.nan)
    for j in range(5, 0, -1):                                # 그다음 분부터 다섯 분 안의 첫 체결가
        buy = np.where(np.isfinite(op_[d + j]), op_[d + j], buy)
    live = fresh & (sums[d + 1] - sums[d + 1 - DAY] >= BIG) & (wide >= WIDE) & np.isfinite(buy) & np.isfinite(prem[d])
    mid = np.nanmedian(prem[d][fresh]) if fresh.any() else np.nan
    if not abs(mid) <= ODD:
        return c, None
    day = np.array([np.nanmedian(prem[i + 1 - DAY:i + 1]) if g else np.nan for i, g in zip(d, live)])
    return c, np.column_stack([MON0 + 60.0 * (d + 1), prem[d], prem[d] - day, prem[d] - prem[d - 15], 100.0 * (close[d + 30] / buy - 1), 100.0 * (close[d + 240] / buy - 1)])[live]


def month(folder):
    global SPLIT
    import ob_ready as ready
    with open(os.path.join(folder, "coins.json")) as f:
        coins = [c for c in json.load(f)["spot"] if "KRW-" + c not in ready.SKIP and "KRW-" + c not in pk.ol.BLIND_MARKETS]
    usd = np.concatenate([candles(p) for p in sorted(glob.glob(os.path.join(folder, "up1m", "USDT_2026*.zip")))])
    usd = fill(usd[:, 0], usd[:, 4], usd[:, 5], MON0, 60, (MON1 - MON0) // 60 + 241)[0]
    with Pool(4) as pool:
        got = [g for g in pool.map(coin_month, [(folder, c, usd) for c in coins], 2) if g]
    odd, got = [c for c, x in got if x is None], [(c, x) for c, x in got if x is not None and len(x)]
    x, coin = np.concatenate([v for _, v in got]), np.concatenate([np.full(len(v), i) for i, (_, v) in enumerate(got)])
    t, SPLIT = x[:, 0], (MON0 + 86400 + MON1) / 2.0          # 앞뒤 = 12월의 앞 반과 뒤 반
    print("12월 · 종목 %d(이름만 같거나 멈춘 것 %s 은 뺌) · 조건에 드는 5분마다의 때 %d · 웃돈 10 · 50 · 90%% 자리 %s" % (len(got), " ".join(odd) or "없음", len(x), " · ".join("%+.2f" % v for v in np.percentile(x[:, 1], [10, 50, 90]))))
    for k, what in ((1, "웃돈"), (2, "웃돈 − 24시간 가운데값"), (3, "웃돈의 15분 변화")):
        for j, name in ((4, "30분 뒤"), (5, "4시간 뒤")):
            print("%s  %s 낮은 5분의 1 − 높은 5분의 1, %s(비용 앞): %s" % ("받침2" if k == 1 else "참고 ", what, name, parted(x[:, k], x[:, j], t, coin, 0.2)))
    for share in (20, 5, 1):
        e = x[:, 1] <= np.percentile(x[:, 1], share)
        print("      웃돈이 낮은 %d%%(%+.2f%% 밑): 30분 뒤 %s · 4시간 뒤 %s" % (share, np.percentile(x[:, 1], share), *("%+.3f%%(±%.3f)" % (v[0], 2 * v[1]) for v in (mi.level(x[e, j], t[e], coin[e]) for j in (4, 5)))))


if __name__ == "__main__":
    {"load": load, "look": look, "money": money, "month": month, "chase": chase}[sys.argv[1]](*sys.argv[2:])
