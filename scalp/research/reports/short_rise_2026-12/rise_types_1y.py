# -*- coding: utf-8 -*-
"""급등의 종류 — 급등을 한 덩어리로 보지 않고 나눠 본다. 업비트 1분봉 1년치, 고문 판정 2026-12-09 ⑨ C 순서 다. [탐색]

떨어진 뒤에 튄 것, 이미 오르던 것이 더 오른 것, 시장이 다 같이 오른 것, 조용하다가 갑자기 커진 것, 그 종목만 오른 것은 그 뒤가 다를 수 있다.
+5% 에 닿은 뒤 1시간·6시간을 종류마다 따로 센다. 여기서 나온 것을 돈에 바로 쓰지 않는다.
1년(2025-11-21 ~ 2026-11-20)의 가격은 이미 여러 번 본 구간이다. 호가도 체결 방향도 쓰지 않는다(1분봉만).

[정함 — 고문 판정 12/09 ⑨ C 순서 다 가 정한 것. 계산 전에 적는다]
  급등의 종류(겹쳐도 됨): 반등형 · 추세 지속형 · 시장 동조형 · 조용하다 커진 형 · 종목만 오른 형. 종류마다 건수와 +5% 도달 뒤 1·6시간.
[정함 — 쓰기 세션이 더한 것, 2026-12-09, 계산 전. 문턱은 여기 적은 것 하나씩뿐이고 결과를 보고 바꾸지 않는다]
  · 급등 = accum_1y.starts 의 +5%: 분 t 의 종가가 직전 15분 최저 종가의 1.05배 이상인 첫 분('닿은 분'. 오르기 시작한 분이 아니다).
    직전 15분 가운데 10분 이상 거래, 같은 종목은 60분에 한 번. 종목·날은 1년 체결 연구와 같다(그 달 바스켓에 든 종목의 그 달).
  · 종류는 닿은 분까지의 자료만으로 정한다. '앞 24시간' 은 닿은 분보다 15 ~ 29분 앞에서 끝나는 24시간이다(오르기 시작한 구간을 넣지 않는다. 15분 칸에 맞춘다).
      반등형            앞 24시간의 가격 변화 ≤ −5%                  떨어진 뒤에 튄 것
      추세 지속형        앞 24시간의 가격 변화 ≥ +5%                  이미 오르던 것이 더 오른 것
      조용하다 커진 형    앞 24시간의 변동폭((최고 − 최저) ÷ 평균)이 그 종목 직전 30일 값의 30번째 백분위 이하(long_window_1y 의 '덜 흔들림' 과 같은 문턱)
      시장 동조형        닿은 분까지 60분 동안 BTC 가 +1% 이상이거나, 그 달 바스켓 종목들의 60분 가격 변화의 중앙값이 +1% 이상
      종목만 오른 형      닿은 분까지 60분 동안 BTC 의 변화가 ±0.3% 안이고 바스켓 중앙값이 +0.3% 미만
      어느 것도 아님
    앞 24시간의 값이나 30일 문턱이 없는 급등은 종류를 정하지 못한 것으로 따로 센다.
  · 그 뒤: 사는 값 P = 닿은 분의 종가. 뒤 1시간·6시간의 끝 가격 변화, 가장 많이 오른 폭·내린 폭(1분봉 고가·저가),
    +3% 와 −3% 가운데 먼저 닿은 쪽(1분봉. 같은 분이면 '같이'), 참고로 비용(수수료 0.10% + 호가 한 칸) 뒤 손익.
    실제로는 닿은 분의 종가에 살 수 없다 — 다음 분 시가에 샀을 때의 끝 가격 변화를 나란히 적는다.
  · 평균의 ± 는 날로 묶은 1.96 × 표준오차다(같은 날의 급등은 서로 닮았다). 앞 절반(~ 2026-05-31) / 뒤 절반을 나란히 적는다.
  · 견줄 것: 급등 전체, 그리고 아무 때나 샀을 때(같은 종목·날의 4시간마다 한 칸).
  훑는 칸: 종류 6 + 전체 1, × 뒤 2 × 재는 것 6가지.
사용: rise_types_1y.py DATA OUT   (DATA 에 grid_up.npz·baskets.json) → OUT/rise_types_1y.md"""
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from accum_1y import starts  # noqa: E402
from accum_ticks_1y import PEGGED, SPLIT, day_iso, mi, rolling_ext, sample_days  # noqa: E402
from long_window_1y import tercile, tick_of  # noqa: E402

BLK, X, TOUCH = 15, 0.05, 0.03
HORIZONS = (("1시간", 60), ("6시간", 360))
KINDS = (("rebound", "반등형 (앞 24시간 ≤ −5%)"), ("trend", "추세 지속형 (앞 24시간 ≥ +5%)"), ("quiet", "조용하다 커진 형 (앞 24시간 덜 흔들림)"),
         ("market", "시장 동조형 (60분 BTC 또는 바스켓 중앙값 ≥ +1%)"), ("alone", "종목만 오른 형 (60분 BTC ±0.3% 안, 바스켓 중앙값 < +0.3%)"), ("none", "어느 것도 아님"))


def kinds(ret24, rng_tier, btc60, mkt60):
    """급등 하나의 종류들(겹칠 수 있다). 값이 비어 종류를 정할 수 없으면 None."""
    if not (np.isfinite(ret24) and rng_tier >= 0 and np.isfinite(btc60) and np.isfinite(mkt60)):
        return None
    k = {"rebound": ret24 <= -0.05, "trend": ret24 >= 0.05, "quiet": rng_tier == 0, "market": (btc60 >= 0.01) or (mkt60 >= 0.01),
         "alone": (abs(btc60) < 0.003) and (mkt60 < 0.003)}
    k["none"] = not any(k.values())
    return k


def after(C, H, L, t, n, p=None):
    """분 t 의 종가(p 를 주면 그 값)에 사서 뒤 n 분(분 t + 1 … t + n). → (끝 가격 변화, 가장 많이 오른 폭, 가장 많이 내린 폭, 먼저 닿은 쪽)
    먼저 닿은 쪽: +1 = +3% 먼저, −1 = −3% 먼저, 0 = 같은 분, nan = 둘 다 닿지 않음. 뒤가 자료 밖이면 None."""
    if t + n >= len(C):
        return None
    p = C[t] if p is None else p
    h, l = H[t + 1:t + 1 + n], L[t + 1:t + 1 + n]
    if not (np.isfinite(p) and p > 0 and np.isfinite(C[t + n])):
        return None
    hu, hd = h >= (1 + TOUCH) * p, l <= (1 - TOUCH) * p
    a, b = (int(hu.argmax()) if hu.any() else 10 ** 9), (int(hd.argmax()) if hd.any() else 10 ** 9)
    first = 1.0 if a < b else (-1.0 if b < a else (0.0 if a < 10 ** 9 else float("nan")))
    return float(C[t + n] / p - 1), float(np.nanmax(h) / p - 1), float(np.nanmin(l) / p - 1), first


def market_median(C, rows_by_month, T0, lag=60):
    """분마다, 그 달 바스켓 종목들의 lag 분 가격 변화의 중앙값. → 배열(분 수)"""
    n = C.shape[1]
    out = np.full(n, np.nan)
    for ym, rows in rows_by_month.items():
        y, m = int(ym[:4]), int(ym[5:7])
        a = mi("%04d-%02d-01" % (y, m)) - T0
        b = mi("%04d-%02d-01" % ((y, m + 1) if m < 12 else (y + 1, 1))) - T0
        a, b = max(a, lag), min(b, n)
        if b <= a or not rows:
            continue
        with np.errstate(all="ignore"):
            out[a:b] = np.nanmedian(C[rows, a:b] / C[rows, a - lag:b - lag] - 1, axis=0)
    return out


def prior(C, H, L):
    """15분 칸 q(끝 = 분 15q)마다 앞 24시간의 가격 변화와 변동폭 묶음(0 = 덜 흔들림, −1 = 문턱 없음)."""
    nb = len(C) // BLK
    r = lambda a: np.asarray(a[:nb * BLK], dtype=float).reshape(nb, BLK)
    with np.errstate(all="ignore"):
        Hb, Lb, Cb = np.nanmax(r(H), axis=1), np.nanmin(r(L), axis=1), r(C)[:, -1]
    P = np.concatenate(([np.nan], Cb))
    n = 96
    q = np.arange(nb + 1)
    cC = np.concatenate(([0.0], np.cumsum(np.nan_to_num(r(C)).sum(1))))
    cN = np.concatenate(([0.0], np.cumsum(np.isfinite(r(C)).sum(1))))
    a = np.maximum(q - n, 0)
    ok = (q >= n) & ((cN[q] - cN[a]) == n * BLK)
    hi = np.concatenate(([np.nan], rolling_ext(Hb, n, True)))
    lo = np.concatenate(([np.nan], rolling_ext(Lb, n, False)))
    with np.errstate(all="ignore"):
        mean = (cC[q] - cC[a]) / (n * BLK)
        rng = np.where(ok & (mean > 0), (hi - lo) / mean, np.nan)
        ret = np.where(ok, P / np.concatenate((np.full(n, np.nan), P[:-n])) - 1, np.nan)
    tier, _ok = tercile(rng)
    return ret, tier


class Bag:
    """한 종류의 급등들."""

    def __init__(self):
        self.rows = []                                     # (날, 절반, 종목 번호, {뒤: (끝, 오른 폭, 내린 폭, 먼저, 비용 뒤, 다음 분 시가 기준 끝)})

    def add(self, day, half, k, res):
        self.rows.append((day, half, k, res))

    def stat(self, h, i, half=None):
        """뒤 h 의 i 번째 값의 평균과 날로 묶은 1.96 × 표준오차."""
        rows = [r for r in self.rows if half is None or r[1] == half]
        v = np.array([r[3][h][i] for r in rows])
        if len(v) < 20:
            return float("nan"), float("nan"), len(v)
        mean = float(v.mean())
        days = {}
        for r, y in zip(rows, v):
            days[r[0]] = days.get(r[0], 0.0) + (y - mean)
        se = math.sqrt(sum(x * x for x in days.values())) / len(v)
        return mean, 1.96 * se, len(v)

    def first(self, h, half=None):
        f = np.array([r[3][h][3] for r in self.rows if half is None or r[1] == half])
        n = max(1, len(f))
        return 100 * (f == 1).sum() / n, 100 * (f == -1).sum() / n, 100 * np.isnan(f).sum() / n


def pm(mean, ci, d=2):
    return "-" if not np.isfinite(mean) else ("%+." + str(d) + "f%% ± %." + str(d) + "f") % (100 * mean, 100 * ci)


def main(DATA, OUT):
    u = np.load(DATA / "grid_up.npz")
    coins, T0 = [str(c) for c in u["coins"]], int(u["t0"])
    UC, UH, UL, UO, UTR = u["C"], u["H"], u["L"], u["O"], u["TR"]
    bk = json.loads((DATA / "baskets.json").read_text(encoding="utf-8"))
    samp = sample_days(bk)
    rows_by_month = {ym: [coins.index(m) for m in ms if m in coins and m[4:] not in PEGGED] for ym, ms in bk.items()}
    MK = market_median(UC, rows_by_month, T0)
    kb = coins.index("KRW-BTC")
    with np.errstate(all="ignore"):
        BTC60 = np.concatenate((np.full(60, np.nan), UC[kb, 60:] / UC[kb, :-60] - 1))
    split = mi(SPLIT) - T0
    day_of = lambda t: (t + T0) // 1440
    bags = {k: Bag() for k, _ in KINDS}
    bags["all"], bags["any_time"] = Bag(), Bag()
    untyped, overlap = 0, {(a, b): 0 for a, _ in KINDS for b, _ in KINDS}
    for k, m in enumerate(coins):
        if m not in samp or m[4:] in PEGGED:
            continue
        C, H, L, O = UC[k], UH[k], UL[k], UO[k]
        days = np.fromiter(samp[m], dtype=np.int64)
        ret24, tier = prior(C, H, L)
        with np.errstate(all="ignore"):
            cost_of = lambda p: 0.001 + float(tick_of(p)) / p

        def result(t):
            res = {}
            for hn, n in HORIZONS:
                a = after(C, H, L, t, n)
                if a is None:
                    return None
                nxt = after(C, H, L, t, n, O[t + 1]) if t + 1 < len(C) else None
                res[hn] = a + (a[0] - cost_of(C[t]), nxt[0] if nxt else float("nan"))
            return res
        for t in starts(C, UTR[k], X, True):
            if day_of(t) not in samp[m]:
                continue
            res = result(int(t))
            if res is None:
                continue
            half = int(t >= split)
            bags["all"].add(int(day_of(t)), half, k, res)
            qe = (int(t) - 15) // BLK
            kd = kinds(ret24[qe], int(tier[qe]), BTC60[t], MK[t]) if 0 < qe < len(ret24) else None
            if kd is None:
                untyped += 1
                continue
            on = [name for name, v in kd.items() if v]
            for a in on:
                bags[a].add(int(day_of(t)), half, k, res)
                for b in on:
                    overlap[(a, b)] += 1
        for d in days:                                     # 아무 때나: 그 종목·날의 4시간마다 한 칸
            for hh in range(0, 24, 4):
                t = int(d * 1440 - T0 + hh * 60)
                if t < 1 or not np.isfinite(C[t]):
                    continue
                res = result(t)
                if res is not None:
                    bags["any_time"].add(int(d), int(t >= split), k, res)
    lab = dict(KINDS)
    lab.update({"all": "급등 전체 (+5% 에 닿은 분)", "any_time": "견줄 것: 아무 때나 (4시간마다 한 칸)"})
    order = ["any_time", "all"] + [k for k, _ in KINDS]
    n_all = len(bags["all"].rows)
    md = ["## 급등의 종류 — 업비트 1분봉 1년치 (고문 판정 12/09 ⑨ C 순서 다, 2026-12-09) [탐색]", "",
          "+5% 에 닿은 급등을 닿기 전의 모습으로 나눠, 닿은 분의 종가에 샀을 때 뒤 1시간·6시간을 센다. 종류는 겹칠 수 있다. 정의와 문턱은 계산 전에 `rise_types_1y.py` 머리에 적었다.",
          "± 는 날로 묶은 1.96 × 표준오차(%%p)다. 급등 %s건(종목 %d개, %d일), 그 가운데 종류를 정하지 못한 것 %d건." % (
              format(n_all, ","), len({r[2] for r in bags["all"].rows}), len({r[0] for r in bags["all"].rows}), untyped), ""]
    for hn, _n in HORIZONS:
        md += ["### 닿은 뒤 %s" % hn, "",
               "| 종류 | 건수 (앞 / 뒤 절반) | 급등 가운데 | 끝 가격 변화 | 앞 절반 | 뒤 절반 | 가장 많이 오른 / 내린 폭 | +3% 먼저 / −3% 먼저 / 둘 다 안 닿음 | 비용 뒤 | 다음 분 시가에 샀을 때 끝 |",
               "|---|---|---|---|---|---|---|---|---|---|"]
        for key in order:
            b = bags[key]
            if not b.rows:
                md.append("| %s | 0 | - | - | - | - | - | - | - | - |" % lab[key])
                continue
            n0, n1 = sum(1 for r in b.rows if r[1] == 0), sum(1 for r in b.rows if r[1] == 1)
            e, e0, e1 = b.stat(hn, 0), b.stat(hn, 0, 0), b.stat(hn, 0, 1)
            up, dn, net, nx = b.stat(hn, 1), b.stat(hn, 2), b.stat(hn, 4), b.stat(hn, 5)
            f = b.first(hn)
            md.append("| %s | %s (%s / %s) | %s | %s | %s | %s | %+.1f%% / %+.1f%% | %.0f%% / %.0f%% / %.0f%% | %+.2f%% | %+.2f%% |" % (
                lab[key], format(len(b.rows), ","), format(n0, ","), format(n1, ","), "-" if key in ("all", "any_time") else "%.0f%%" % (100 * len(b.rows) / max(1, n_all)),
                pm(e[0], e[1]), pm(e0[0], e0[1]), pm(e1[0], e1[1]), 100 * up[0], 100 * dn[0], f[0], f[1], f[2], 100 * net[0], 100 * nx[0]))
        md.append("")
    md += ["### 종류가 겹치는 정도 (건수. 가로 줄의 종류이면서 세로 칸의 종류이기도 한 급등)", "",
           "| | " + " | ".join(l.split(" (")[0] for _k, l in KINDS) + " |", "|---|" + "---|" * len(KINDS)]
    for a, la in KINDS:
        md.append("| %s | %s |" % (la.split(" (")[0], " | ".join(format(overlap[(a, b)], ",") for b, _ in KINDS)))
    md.append("")
    (OUT / "rise_types_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
