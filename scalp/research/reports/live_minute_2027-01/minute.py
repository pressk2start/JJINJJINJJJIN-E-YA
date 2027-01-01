#!/usr/bin/env python3
"""신호 뒤 4시간의 모든 1분으로, 지금 사면(또는 팔면) 어떨지를 호가와 체결이 맞히는지 본다([탐색]. 서버 밖에서만 돌리고 실매매는 바뀌지 않는다). 방법과 으뜸은 plan.md 에 먼저 적어 두었다.

  python3 minute.py rows <되살린 폴더> <작업 폴더>             ob_pack.py --open 이 되살린 폴더 → 분마다 한 줄(작업 폴더/rows.npz)
  <scikit-learn 이 있는 python3> minute.py look <작업 폴더>    찾는 날에서 배우고, 하루씩 빼 둔 날과 확인하는 날에서 잰다
"""
import glob
import gzip
import json
import multiprocessing
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "live_peak_2027-01"))
import peak as pk  # noqa: E402

FEE, TOL, RULE = pk.op.FEE, pk.ob.TOL, dict(pk.op.BASE, **pk.op.RULES[pk.op.SELL][1])      # 지금 실제로 쓰는 파는 법
LATE, LAST, GAP = 15, 10800, 14400                          # 판단한 뒤 이 초 안에 다음 읽기가 있어야 산다 · 기록이 한 시간은 남은 분만 산다 · 배우는 날과 재는 날 사이를 비우는 초
BEST, FIFTH, WORST, CLIP = 95, 20, 10, 3.0                  # 모형이 고른 위 5% 에 산다 · 다섯 칸 · 아래 10% 면 판다 · 배울 때만 ±3% 로 자른다(몇 개의 큰 값에 끌려가지 않게)
TREES = dict(learning_rate=0.03, max_iter=100, max_leaf_nodes=4, min_samples_leaf=3000, l2_regularization=100.0, max_bins=64, early_stopping=False, random_state=0)
RIDGE = 0.3                                                 # 선형 쪽을 얼마나 눌러 두나(줄 수의 배). 둘 다 지어낸 시장에서 정했다(plan.md)


# ---------------------------------------------------------------- 기록 → 분마다 한 줄
class Minutes(pk.Story):
    """값을 낸 분마다, 그 읽기까지의 것만으로 낸 모습."""

    def __init__(self, head, flow, tape):
        pk.Story.__init__(self, head, flow, tape)
        self.looks, self.flags = [], []                      # [(초, 신호가 켜져 있나, 모습)] · [(초, 켜져 있나)]

    def feed(self, x):
        if isinstance(x, dict) and "v" in x and len(x["v"]) > 1:
            self.flags.append((x["v"][0], bool(x["v"][1])))
        elif isinstance(x, dict) and "restart" in x and self.secs:
            self.flags.append((self.secs[-1] + 1e-3, False))      # 다시 띄운 프로그램은 앞의 힘을 모른다(ob_paths 와 같다)
        pk.Story.feed(self, x)

    def tick(self, x):
        was = self.full
        pk.Story.tick(self, x)
        if not was and x[0] > 0 and self.now and self.now["v"][0] == x[0] and len(self.now["v"]) > 4:
            self.looks.append((x[0], bool(self.now["v"][1]), self.picture(x[0])))


def strong_at(secs, flags):
    """읽기마다: 마지막으로 값을 낸 분에 신호가 켜져 있었고 그 뒤로 STRONG_SEC 이 안 지났나."""
    at = np.array([s for s, _on in flags], float)
    i = np.searchsorted(at, secs, side="right") - 1
    return np.array([k >= 0 and flags[k][1] and s - at[k] <= pk.ob.STRONG_SEC for k, s in zip(i, secs)], bool)


def sold(secs, bid, strong, i, entry):
    """i 번째 읽기에 entry 에 샀다 → (판 초, 순이익 %). 파는 법은 실제로 쓰는 ob_pilot.exit_reason 그대로(산 다음 읽기부터 본다). 기록이 끝날 때까지 안 팔렸으면 마지막 매수 1호가로 친다."""
    b, s = bid[i + 1:], secs[i + 1:]
    top = np.maximum.accumulate(b)
    new = np.where(b > np.concatenate([[0.0], top[:-1]]), s, 0.0)
    still, up = s - np.maximum.accumulate(new), b >= entry * (1 + RULE["fade_min"]) * (1 - TOL)
    turn = ~strong[i + 1:] & up & ((b <= top * (1 - RULE["fade_gap"]) * (1 + TOL)) | ((still >= RULE["fade_sec"]) & (b >= entry * (1 + RULE["fade_min"] + RULE["fade_gap"]) * (1 - TOL))))
    out = turn | (b <= entry * (1 - RULE["stop"]) * (1 + TOL)) | (s - secs[i] >= RULE["hold_sec"])
    k = int(np.argmax(out)) if out.any() else len(b) - 1
    return float(s[k]), 100.0 * (b[k] * (1 - FEE) / (entry * (1 + FEE)) - 1)


def one(path):
    """raw 파일 하나 → {이름: 줄마다의 값} 또는 None(뺀 것). 빼는 것은 peak.one 과 같다."""
    with gzip.open(path, "rt", encoding="utf-8") as f:
        told = pk.opened([x for x in f if x.strip()])
    head = told[0].get("head") if told and isinstance(told[0], dict) else None
    flow = head and os.path.join(os.path.dirname(path).replace(os.path.join("paths", "raw"), "flow"), head["id"] + ".json.gz")
    if not head or head["t"] < pk.FIRST or head.get("skip") or (head["m"] in pk.ol.BLIND_MARKETS and head["t"] < pk.HELD_OUT) or pk.op.lag(head) or not os.path.exists(flow):
        return None
    with gzip.open(flow, "rt", encoding="utf-8") as f:
        got = json.load(f)
    if not got["full"]:
        return None
    story = Minutes(head, pk.oc.Flow(got["bins"], got["full"]), pk.ot.Tape(got["bins"], got["full"]))
    for x in told[1:]:
        story.feed(x)
    if not story.looks or not story.n:
        return None
    secs, bid, ask = (np.array([r[i] for r in story.rows], float) for i in (0, 1, 2))
    strong, base, out = strong_at(secs, story.flags), story.out.get("base"), []

    def after(i, sec):
        """i 번째 읽기에서 sec 초 뒤의 매수 1호가. 그 언저리를 못 읽었으면 nan."""
        j = int(np.searchsorted(secs, secs[i] + sec + 1e-6, side="right")) - 1
        return bid[j] if secs[i] + sec - secs[j] <= 20 and secs[-1] >= secs[i] + sec - 20 else np.nan
    for sec, on, f in story.looks:
        i = int(np.searchsorted(secs, sec + 1e-6, side="right"))      # 판단한 다음 읽기: 그 값에 사고판다
        if i >= len(secs) - 1 or secs[i] - sec > LATE:
            continue
        end, y = sold(secs, bid, strong, i, ask[i]) if sec <= LAST else (np.nan, np.nan)
        half = after(i, 1800)
        out.append([head["t"] + sec, sec, on, head["t"] + end, y, 100.0 * (half / bid[i] - 1), 100.0 * (after(i, 300) / bid[i] - 1), 100.0 * (half * (1 - FEE) / (ask[i] * (1 + FEE)) - 1),
                    story.net(bid[i]), base[0] if base else np.nan, base[2] if base else np.nan] + [np.nan if v is None else float(v) for v in f.values()])
    return None if not out else {"m": head["m"], "id": head["id"], "t": head["t"], "names": list(story.looks[0][2]), "rows": np.array(out, float)}


COLS = ("t", "sec", "on", "end", "now", "up30", "up5", "net30", "held", "base_sec", "base")      # 줄의 앞 열한 칸. now = 지금의 법으로 판 순이익, up30 · up5 = 매수 1호가의 30분 · 5분 변화, held = 신호 때 산 것을 이 분에 팔면


def gather(folder, work):
    paths = sorted(glob.glob(os.path.join(folder, "paths", "raw", "*", "*.jsonl.gz")))
    with multiprocessing.Pool(pk.WORKERS) as pool:
        got = [r for r in pool.map(one, paths, chunksize=8) if r]
    names, who = got[0]["names"], sorted({r["m"] for r in got})
    coin = np.concatenate([np.full(len(r["rows"]), who.index(r["m"])) for r in got])
    sig = np.concatenate([np.full(len(r["rows"]), i) for i, r in enumerate(got)])
    rows = np.concatenate([r["rows"] for r in got])
    _u, first = np.unique(np.stack([coin, np.round(rows[:, 0] / 60)]), axis=1, return_index=True)      # 같은 종목의 같은 분은 한 번만(기록이 겹친다)
    once = np.zeros(len(rows), bool)
    once[first] = True
    os.makedirs(work, exist_ok=True)
    np.savez_compressed(os.path.join(work, "rows.npz"), coin=coin, sig=sig, rows=rows, once=once, names=np.array(names), t0=np.array([r["t"] for r in got]))
    print("신호 %d번 · 분 %d줄 · 겹친 것을 빼면 %d줄 · %d종목 · 값 %d" % (len(got), len(rows), once.sum(), len(who), len(names)))


# ---------------------------------------------------------------- 재기
def spread(v, t, coin):
    """몫마다의 v(합하면 잰 값의 어긋남) → 오차. (종목, 날)로 묶은 것과 같은 두 시간으로 묶은 것을 함께 센다(peak.Half 와 같은 셈)."""
    day, block, coin = (t // 86400).astype(np.int64), (t // pk.BLOCK).astype(np.int64), coin.astype(np.int64) * 10 ** 7

    def var(key):
        s = np.bincount(np.unique(key, return_inverse=True)[1].ravel(), v)
        return (s ** 2).sum() * len(s) / max(len(s) - 1.0, 1.0)
    a, b, ab = var(coin + day), var(block), var(coin + block)
    return float(np.sqrt(max(a, b, a + b - ab)))


def level(y, t, coin):
    return (float(y.mean()), spread((y - y.mean()) / len(y), t, coin)) if len(y) > 1 else (np.nan, np.nan)


def gap(y, hi, lo, t, coin):
    """hi 인 줄의 평균 − lo 인 줄의 평균과 오차."""
    e = (hi | lo) & np.isfinite(y)
    y, hi, t, coin = y[e], hi[e], t[e], coin[e]
    if min(hi.sum(), (~hi).sum()) < 30:
        return np.nan, np.nan
    a, b = y[hi].mean(), y[~hi].mean()
    return float(a - b), spread(np.where(hi, (y - a) / hi.sum(), (b - y) / (~hi).sum()), t, coin)


def ends(x, of):
    """값 하나의 (위 5분의 1인가, 아래 5분의 1인가). of = 자르는 값을 정하는 줄들. 값이 몇 가지뿐이라 두 자르는 값이 같으면 그것보다 큰 것과 작은 것(한쪽이 거의 없으면 그 값인 것)."""
    known = x[of & np.isfinite(x)]
    if len(known) < 1000:
        return None
    lo, hi = np.percentile(known, [FIFTH, 100 - FIFTH])
    up, down = (x >= hi, x <= lo) if hi > lo else (x > hi, x < lo)
    few = 0.03 * len(known)
    if hi == lo and (up & of).sum() < few:
        up = x == lo
    elif hi == lo and (down & of).sum() < few:
        down = x == lo
    return (up, down) if min((up & of).sum(), (down & of).sum()) >= few else None


def thin(pick, t, end, coin):
    """고른 분들 가운데 실제로 살 수 있는 것: 같은 종목을 들고 있는 동안에는 다시 사지 않는다."""
    out, free = [], {}
    for i in np.flatnonzero(pick)[np.argsort(t[pick], kind="stable")]:
        if t[i] >= free.get(coin[i], 0.0):
            out.append(i)
            free[coin[i]] = end[i]
    return np.array(out, int)


def ranks(x, of):
    """값마다 of 인 줄들에서의 순위(−1 ~ 1). 모르는 값은 가운데."""
    out = np.zeros(x.shape)
    for k in range(x.shape[1]):
        known = np.sort(x[of & np.isfinite(x[:, k]), k])
        out[:, k] = np.where(np.isfinite(x[:, k]), (np.searchsorted(known, x[:, k], "left") + np.searchsorted(known, x[:, k], "right")) / max(len(known), 1) - 1.0, 0.0)
    return out


def guess(x, y, train, to):
    """train 인 줄로 배워 to 인 줄을 맞힌다: 순위의 선형식과 아주 약한 나무 모형을 반씩(저마다 배운 줄에서의 크기로 나눈다)."""
    from sklearn.ensemble import HistGradientBoostingRegressor
    y, r = np.clip(y[train], -CLIP, CLIP), ranks(x, train)
    a = r[train] - r[train].mean(0)
    w = np.linalg.solve(a.T @ a + RIDGE * len(a) * np.eye(a.shape[1]), a.T @ (y - y.mean()))
    trees = HistGradientBoostingRegressor(**TREES).fit(x[train], y)
    own, out = trees.predict(x[train]), trees.predict(x[to])
    return (r[to] - r[train].mean(0)) @ w / max((a @ w).std(), 1e-12) + (out - own.mean()) / max(own.std(), 1e-12)


def learned(x, y, t, use, find, check):
    """→ 줄마다의 예측. 찾는 날은 그날을 빼고(앞뒤 4시간도 비우고) 배운 것으로, 확인하는 날은 찾는 날 모두로 배운 것으로."""
    ok, p, day = use & find & np.isfinite(y), np.full(len(y), np.nan), np.floor(t / 86400)
    for d in np.unique(day[find]):
        p[find & (day == d)] = guess(x, y, ok & ((t < d * 86400 - GAP) | (t >= (d + 1) * 86400 + GAP)), find & (day == d))
    if check.any():
        p[check] = guess(x, y, ok, check)
    return p


def pct(got):
    return "모자람" if not np.isfinite(got[0]) else "%+.2f%%(±%.2f)" % (got[0], 2 * got[1])


def look(work, find_end=pk.FIND_END, test=pk.TEST):
    z = np.load(os.path.join(work, "rows.npz"))
    c, coin, sig, once, names = dict(zip(COLS, z["rows"].T)), z["coin"], z["sig"], z["once"], [str(n) for n in z["names"]]
    x, t = z["rows"][:, len(COLS):], c["t"]
    good = [i for i in range(x.shape[1]) if np.isfinite(x[once, i]).mean() >= 0.3]
    x, names = np.column_stack([x[:, good], c["on"]]), [names[i] for i in good] + ["신호가 켜져 있나"]
    find, check = t < find_end, t >= test
    parts, out = (("배우지 않은 날 모두(찾는 날은 하루씩 빼고 배운 것 + 확인하는 날)", find | check), ("그 가운데 찾는 날", find), ("그 가운데 확인하는 날", check)), []
    p_now, p_30 = learned(x, c["now"], t, once, find, check), learned(x, c["up30"], t, once, find, check)
    line, worst = np.nanpercentile(p_now[find & once & np.isfinite(c["now"])], BEST), np.nanpercentile(p_30[find & once], WORST)
    can = once & np.isfinite(c["now"])
    for name, part in parts:
        out.append("%s: 분 %d줄 · 신호 %d번" % (name, (part & once).sum(), len(np.unique(sig[part]))))
        for what, pick in (("아무 분에나 사면", can & part), ("신호가 켜진 분에 사면", can & part & (c["on"] > 0)), ("모형이 고른 위 5% 에 사면" + (" [으뜸]" if name is parts[0][0] else ""), can & part & (p_now >= line))):
            i = thin(pick, t, c["end"], coin)
            n30 = c["net30"][i][np.isfinite(c["net30"][i])]
            out.append("  %s: 한 번 %s · 이김 %.0f%% · %d번 | 30분 뒤에 그냥 팔면 %+.2f%%" % (what, pct(level(c["now"][i], t[i], coin[i])), 100 * (c["now"][i] > 0).mean() if len(i) else 0, len(i), n30.mean() if len(n30) else np.nan))
        for what, p, y in (("30분", p_30, c["up30"]), ("5분", p_30, c["up5"])):
            e = ends(p, find & once)
            out.append("  앞으로 %s의 매수 1호가, 모형이 본 위 5분의 1 − 아래 5분의 1: %s (위 %+.2f · 아래 %+.2f)" % (
                what, pct(gap(y, e[0] & part & once, e[1] & part & once, t, coin)), np.nanmean(y[e[0] & part & once]), np.nanmean(y[e[1] & part & once])))
        out.append("  신호 때 산 것을, 모형이 아래 10%% 라고 한 첫 분에 먼저 팔면 − 지금처럼: %s" % early(c, sig, p_30 <= worst, part, z["t0"], coin))
    out += ["", "값 하나씩(위 5분의 1 − 아래 5분의 1, 앞으로 30분 · 5분의 매수 1호가 변화):"] + singles(x, names, c, t, coin, once, find, check)
    return out


def early(c, sig, bad, part, t0, coin):
    """신호마다: 지금의 법으로 팔기 앞에 bad 인 첫 분이 있으면 그때 판 것 − 지금처럼 판 것(없으면 0)."""
    got = []
    for s in np.unique(sig[part]):
        i = np.flatnonzero((sig == s) & np.isfinite(c["base"]))
        if len(i) and part[i[0]]:
            hit = i[bad[i] & (c["sec"][i] < c["base_sec"][i])]
            got.append((c["held"][hit[0]] - c["base"][i[0]] if len(hit) else 0.0, t0[s], coin[i[0]], len(hit) > 0, c["base"][i[0]]))
    d, t, who, did, base = (np.array(v, float) for v in zip(*got))
    return "한 번 %s · %d번 가운데 %d번을 먼저 팖 · 지금처럼 %+.2f%%" % (pct(level(d, t, who)), len(d), did.sum(), base.mean())


def singles(x, names, c, t, coin, once, find, check):
    got, day = [], np.floor(t / 86400)
    for key in ("up30", "up5"):
        y, tried, kept = c[key], 0, []
        for k, name in enumerate(names):
            e = ends(x[:, k], find & once)
            if e is None:
                continue
            tried += 1
            hi, lo = e[0] & once, e[1] & once
            diff, err = gap(y, hi & find, lo & find, t, coin)
            days = [gap(y, hi & (day == d), lo & (day == d), t, coin)[0] for d in np.unique(day[find])]
            kept.append((abs(diff) / err, name, diff, err, days, gap(y, hi & check, lo & check, t, coin)))
        kept.sort(reverse=True)
        on = [k for k in kept if k[0] > 2 and len({np.sign(d) for d in k[4]}) == 1]
        again = [k for k in on if k[5][0] * k[2] > 0]
        got.append("  %s: 값 %d개 가운데 찾는 날에 두 배를 넘고 사흘 부호가 같은 것 %d개 → 확인하는 날에도 같은 쪽 %d개, 그 가운데 두 배를 넘은 것 %d개" % (
            {"up30": "30분", "up5": "5분"}[key], tried, len(on), len(again), sum(abs(k[5][0]) > 2 * k[5][1] for k in again)))
        for _s, name, diff, err, days, late in (on or kept)[:8]:
            got.append("    %s: %s 날마다 %s → 확인하는 날 %s" % (name, pct((diff, err)), " ".join("%+.2f" % d for d in days), pct(late)))
    return got


if __name__ == "__main__":
    at = time.time()
    if sys.argv[1] == "rows":
        gather(*sys.argv[2:4])
    else:
        print("\n".join(look(sys.argv[2])))
    print("(%.0f초)" % (time.time() - at), file=sys.stderr)
