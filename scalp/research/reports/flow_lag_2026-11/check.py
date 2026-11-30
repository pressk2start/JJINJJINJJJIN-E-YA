# -*- coding: utf-8 -*-
"""study.py 의 주 정의 사건·대조 분·성적을 다른 방식(원자료를 한 분씩 도는 단순 계산)으로 다시 내어 맞춰 본다.
study.py 의 배열·함수를 쓰지 않는다 — 원자료 파일과 baskets.json 만 읽는다.  사용: check.py DATA OUT"""
import datetime as dt
import gzip
import json
import math
import statistics
import sys
from pathlib import Path

import numpy as np

DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2])
UTC = dt.timezone.utc
T0 = int(dt.datetime(2025, 11, 21, tzinfo=UTC).timestamp() // 60)
N = 365 * 1440
CUT = int(365 * 0.7) * 1440
sig = np.load(OUT / "signals.npz")
baskets = json.loads((DATA / "baskets.json").read_text(encoding="utf-8"))
MONTHS = sorted(baskets)
mstart = lambda ym: max(0, int(dt.datetime(int(ym[:4]), int(ym[5:]), 1, tzinfo=UTC).timestamp() // 60) - T0)
STARTS = [mstart(ym) for ym in MONTHS]
when = lambda i: dt.datetime.fromtimestamp((T0 + int(i)) * 60, tz=UTC).strftime("%Y-%m-%d %H:%M")


def month_of(i):
    j = 0
    for x, a in enumerate(STARTS):
        if i >= a:
            j = x
    return MONTHS[j]


def tick(p):
    for lo, t in ((2000000, 1000.0), (1000000, 1000.0), (500000, 500.0), (100000, 100.0), (50000, 50.0), (10000, 10.0), (5000, 5.0), (1000, 1.0), (100, 1.0),
                  (10, 0.1), (1, 0.01), (0.1, 0.001), (0.01, 0.0001), (0.001, 0.00001), (0.0001, 0.000001), (0.0, 0.0000001)):
        if p >= lo:
            return t


class Coin(object):
    """한 종목의 원자료: 받은 구간들, 분 → 봉. 격자 값(무거래 분은 직전 종가)은 구간 안에서만 잇는다."""

    def __init__(self, m):
        self.m, self.rows, self.spans = m, {}, []
        for f in sorted((DATA / "m1").glob("%s_*.jsonl.gz" % m)):
            name, a, b = f.name[:-9].rsplit("_", 2)
            if name != m:
                continue
            s = int(dt.datetime.strptime(a, "%Y-%m-%d").replace(tzinfo=UTC).timestamp() // 60) - T0
            e = int(dt.datetime.strptime(b, "%Y-%m-%d").replace(tzinfo=UTC).timestamp() // 60) - T0
            self.spans.append((s, e))
            with gzip.open(f, "rt") as g:
                for line in g:
                    try:
                        page = json.loads(line)
                    except ValueError:
                        continue
                    for r in page:
                        if s <= r[0] - T0 < e:
                            self.rows[r[0] - T0] = r
        self.grid = {}

    def span(self, i):
        for s, e in self.spans:
            if s <= i < e:
                return s, e
        return None

    def fill(self, a, b):
        """[a, b) 의 격자 값을 만든다: i → (시, 고, 저, 종, 거래대금, 거래 있음). 값이 없으면 넣지 않는다."""
        last, sp = None, None
        for i in range(a, b):
            now = self.span(i)
            if now != sp:
                sp, last = now, None
                if now is not None:                          # 구간 시작부터 그 분까지의 마지막 종가
                    j = i - 1
                    while j >= now[0] and j not in self.rows:
                        j -= 1
                    last = self.rows[j][4] if j >= now[0] else None
            if now is None:
                continue
            r = self.rows.get(i)
            if r:
                self.grid[i] = (r[1], r[2], r[3], r[4], r[6], True)
                last = r[4]
            elif last is not None:
                self.grid[i] = (last, last, last, last, 0.0, False)
            else:
                self.grid[i] = (None, None, None, None, 0.0, False)


COINS = {}


def coin(m):
    if m not in COINS:
        COINS[m] = Coin(m)
    return COINS[m]


def eligible(c, i):
    g = c.grid.get(i)
    return bool(g and g[3] is not None and c.m in baskets[month_of(i)] and tick(g[3]) / g[3] <= 0.0015)


def cooled(xs):
    out, last = [], -10 ** 9
    for i in xs:
        if i - last >= 15:
            out.append(i)
            last = i
    return out


def s1_naive(m, a, b):
    """[a, b) 의 시나리오 1 주 정의 신호(묶기 전)와 대조 후보."""
    c = coin(m)
    c.fill(a - 1500, b + 20)
    val = lambda i: c.grid[i][4] if i in c.grid else 0.0
    sig_min, cand = [], []
    over_prev = None
    for e in range(a - 1, b):
        sp = c.span(e)
        if sp is None or e - sp[0] < 1440:
            over_prev = False
            continue
        win = sorted(val(i) for i in range(e - 1440, e))
        q = lambda p: float(np.percentile(win, p))
        v = val(e)
        over = v >= q(99.5) and v > 0
        g, gp = c.grid.get(e), c.grid.get(e - 1)
        cond = False
        if g and g[3] is not None and gp and gp[3] is not None and all(c.grid.get(i) and c.grid[i][1] is not None for i in range(e - 59, e + 1)):
            hi = max(c.grid[i][1] for i in range(e - 59, e + 1))
            lo = min(c.grid[i][2] for i in range(e - 59, e + 1))
            cond = (hi - lo) / lo <= 0.01 and abs(g[3] / gp[3] - 1) <= max(0.001, tick(g[3]) / g[3]) and eligible(c, e)
        if e >= a and cond:
            if over and not over_prev:
                sig_min.append(e)
            if q(40) <= v <= q(60):
                cand.append(e)
        over_prev = over
    return sig_min, cand


def controls(events, cand):
    ev = sorted(events)
    cand = [x for x in cand if all(abs(x - e) >= 15 for e in ev)]
    used, out = set(), []
    for e in events:
        best = -1
        for x in cand:
            if x in used or (x // 60) % 24 != (e // 60) % 24 or abs(x // 1440 - e // 1440) > 1 or (x < CUT) != (e < CUT):
                continue
            if best < 0 or abs(x - e) < abs(best - e) or (abs(x - e) == abs(best - e) and x < best):
                best = x
        if best >= 0:
            used.add(best)
        out.append(best)
    return out


def s2_naive(m, a, b):
    c = coin(m)
    btc = coin("KRW-BTC")
    sig_min, cand = [], []
    filled = set()
    for e in range(a, b):
        ym = month_of(e)
        members = baskets[ym]
        if m not in members:
            continue
        for x in members:
            key = (x, ym)
            if key not in filled:
                coin(x).fill(max(0, STARTS[MONTHS.index(ym)] - 30), STARTS[MONTHS.index(ym) + 1] + 30 if MONTHS.index(ym) + 1 < len(MONTHS) else N)
                filled.add(key)

        def ret5(cc):
            g1, g0 = cc.grid.get(e), cc.grid.get(e - 5)
            sp = cc.span(e)
            if not g1 or not g0 or g1[3] is None or g0[3] is None or sp is None or e - sp[0] < 5:
                return None
            return g1[3] / g0[3] - 1
        traded = lambda cc: sum(1 for i in range(e - 4, e + 1) if cc.grid.get(i) and cc.grid[i][5])
        rt, rb = ret5(c), ret5(btc)
        if rt is None or rb is None:
            continue
        peers = []
        for x in members:
            if x in (m, "KRW-BTC"):
                continue
            cx = coin(x)
            r = ret5(cx)
            if r is not None and traded(cx) > 0:
                peers.append(r)
        if len(peers) < 12:
            continue
        base = abs(rt) <= 0.002 and traded(c) >= 4 and abs(rb) <= 0.003 and eligible(c, e)
        if not base:
            continue
        med = statistics.median(peers)
        if sum(1 for r in peers if r > 0) / len(peers) >= 2.0 / 3.0 and med >= 0.005:
            sig_min.append(e)
        if abs(med) <= 0.001:
            cand.append(e)
    return sig_min, cand


def g5(m, e):
    c = coin(m)
    c.fill(e, e + 8)
    a, b = c.grid.get(e + 1), c.grid.get(e + 5)
    if not a or not b or a[0] is None or b[3] is None:
        return None
    return b[3] / a[0] - 1, 0.0010 + tick(a[0]) / a[0]


ok_all = True
windows = [("TRAIN", 150 * 1440, 162 * 1440), ("HOLDOUT", 300 * 1440, 312 * 1440)]
s1_names = sorted(k[3:] for k in sig.files if k.startswith("s1_"))
s2_names = sorted(k[3:] for k in sig.files if k.startswith("s2_"))
pick1 = [x for x in ("BTC", "XRP", "SOL", "DOGE") if x in s1_names][:3] + [x for x in s1_names if x not in ("BTC", "ETH", "XRP", "SOL", "DOGE")][:1]
pick2 = [x for x in ("XRP", "ETH", "SOL") if x in s2_names][:2] + [x for x in s2_names if x not in ("BTC", "ETH", "XRP", "SOL")][:1]
if len(sys.argv) > 4:                                        # 맞춰 볼 종목을 직접 고른다: check.py DATA OUT 시나리오1종목들 시나리오2종목들 (쉼표로) [대조 분을 맞춰 볼 6일의 첫날 번호]
    pick1, pick2 = [x for x in sys.argv[3].split(",") if x], [x for x in sys.argv[4].split(",") if x]
CTRL_DAY = int(sys.argv[5]) if len(sys.argv) > 5 else 300
for label, a, b in windows:
    for name in pick1:
        raw, cand = s1_naive("KRW-" + name, a - 2880, b)
        mine = [x for x in cooled(raw) if a <= x < b]
        theirs = [int(x) for x in sig["s1_" + name] if a <= x < b]
        same = mine == theirs
        ok_all &= same
        print("시나리오 1 %s %s (%s ~ %s): 단순 계산 %d건, study.py %d건, %s" % (name, label, when(a)[:10], when(b)[:10], len(mine), len(theirs),
                                                                    "일치" if same else "불일치 %s" % [when(x) for x in sorted(set(mine) ^ set(theirs))[:6]]))
    for name in pick2:
        raw, cand = s2_naive("KRW-" + name, a - 2880, b)
        mine = [x for x in cooled(raw) if a <= x < b]
        theirs = [int(x) for x in sig["s2_" + name] if a <= x < b]
        same = mine == theirs
        ok_all &= same
        print("시나리오 2 %s %s: 단순 계산 %d건, study.py %d건, %s" % (name, label, len(mine), len(theirs), "일치" if same else "불일치 %s" % [when(x) for x in sorted(set(mine) ^ set(theirs))[:6]]))

# 대조 분: 한 종목의 한 해 전체를 단순 계산으로 다시 고르기는 느리다 — 한 달치 사건을 같은 규칙으로 다시 골라 맞춘다(앞뒤 하루씩 후보를 더 본다)
for scn, names, naive in (("1", pick1[:2], s1_naive), ("2", pick2[:1], s2_naive)):
    for name in names:
        a, b = CTRL_DAY * 1440, (CTRL_DAY + 6) * 1440
        ev_all = [int(x) for x in sig["s%s_%s" % (scn, name)]]
        ct_all = [int(x) for x in sig["c%s_%s" % (scn, name)]]
        raw, cand = naive("KRW-" + name, a - 2880, b + 2880)
        inside = [(e, c) for e, c in zip(ev_all, ct_all) if a <= e < b]
        used_before = {c for e, c in zip(ev_all, ct_all) if e < a and c >= 0}
        cand = [x for x in cand if x not in used_before]
        mine = controls([e for e, _c in inside], [x for x in cand if all(abs(x - e) >= 15 for e in ev_all)])
        same = mine == [c for _e, c in inside]
        ok_all &= same
        print("대조 분 시나리오 %s %s (%s ~ %s): 사건 %d건, %s" % (scn, name, when(a)[:10], when(b)[:10], len(inside), "일치" if same else "불일치"))

# 성적: 주 정의 사건 전체의 5분 순수익을 원자료에서 다시 내어 구간별 일별 평균을 맞춘다
want = json.loads((OUT / "verdict.json").read_text(encoding="utf-8"))
for scn in ("1", "2"):
    by = {"TRAIN": {}, "HOLDOUT": {}}
    n = {"TRAIN": 0, "HOLDOUT": 0}
    for key in sig.files:
        if not key.startswith("s%s_" % scn):
            continue
        m = "KRW-" + key[3:]
        c = coin(m)
        for e in sig[key].tolist():
            sp = c.span(e)
            if sp is None or sp[1] - 1 - e < 17:
                continue
            got = g5(m, e)
            if got is None:
                continue
            which = "TRAIN" if e < CUT else "HOLDOUT"
            by[which].setdefault(e // 1440, {}).setdefault(e, []).append(got[0] - got[1])
            n[which] += 1
    for which in ("TRAIN", "HOLDOUT"):
        days = [statistics.mean(statistics.mean(v) for v in mins.values()) for mins in by[which].values()]
        mine = statistics.mean(days) if days else float("nan")
        ref = want["s" + scn][which.lower()]
        same = n[which] == ref["n"] and len(days) == ref["days"] and (not days or abs(mine - ref["mean"]) < 1e-9)
        ok_all &= same
        print("성적 시나리오 %s %s: 단순 계산 %d건 / %d일 %+.4f%%, study.py %d건 / %d일 %+.4f%% — %s" % (
            scn, which, n[which], len(days), 100 * mine, ref["n"], ref["days"], 100 * ref.get("mean", float("nan")), "일치" if same else "불일치"))
print("전체:", "일치" if ok_all else "불일치")
