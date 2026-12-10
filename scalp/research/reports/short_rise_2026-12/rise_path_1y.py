# -*- coding: utf-8 -*-
"""급등 뒤의 길 — +2·3·5% 에 닿은 뒤 얼마나 더 오르고, 언제 고점을 찍고, 얼마나 되돌리는가. 업비트 1분봉 1년치, 고문 판정 2026-12-10 ② D 순서 바. [탐색]

'오를 확률' 과 '끝 가격' 은 다른 물음이다(고문 판정 12/10 ② C-2, 제3세션 지적). 끝 가격 하나로 줄이지 않고, 어느 쪽에 먼저 닿는지·고점까지의 시간·되돌린 폭을 따로 센다.
여기서 나온 것을 돈에 바로 쓰지 않는다. 1년(2025-11-21 ~ 2026-11-20)의 가격은 이미 여러 번 본 구간이다. 호가도 체결 방향도 쓰지 않는다(1분봉만).

[정함 — 고문 판정 12/10 ② D 바 와 C-3 이 정한 것. 계산 전에 적는다]
  사건: rise_types_1y 와 같은 규칙. 문턱 +2%·+3%·+5% 를 따로(분 t 의 종가 ≥ (1 + 문턱) × 직전 15분 최저 종가인 첫 분, 직전 15분 중 10분 이상 거래, 같은 종목 60분에 한 번).
  사는 값: 다음 분(t + 1)의 시가. 뒤 5·15·60·360분.
  재는 것:
    끝 가격
    네 숫자(x = 1·2·3%): +x 에 먼저 닿은 비율, −x 에 먼저 닿은 비율, 둘 다 안 닿은 비율, 안 닿은 것의 끝 가격 평균.
      맞대칭 청산 어림 = x × (오름 먼저 − 내림 먼저) + 안 닿음 × 그 끝 평균. 비용 뒤도 참고로.
    뒤 360분 안의 고점까지 걸린 분(중앙값·사분위)과 그 폭
    고점 뒤 60분 반납률 = 고점에서 내린 폭 ÷ (15분 저점에서 고점까지 오른 폭)
    15분 저점에서 +1·2·3·5% 에 닿기까지 걸린 분
  나눔: 급등의 종류 다섯(rise_types_1y 의 것), 변동폭 묶음. 견줄 것: 같은 종목·날 아무 때, 변동폭 묶음이 같은 아무 때.
[정함 — 쓰기 세션이 더한 것, 2026-12-10, 계산 전]
  · 뒤 n 분 = 분 t + 1 … t + n. 끝 가격 = 분 t + n 의 종가 ÷ 사는 값 − 1. 뒤 420분(360 + 반납을 재는 60)이 자료 안에 있는 사건만 쓴다.
  · 먼저 닿은 쪽은 1분봉의 고가·저가로 본다. 같은 분에 둘 다 닿았으면 **내림 먼저**로 센다(불리한 쪽). 그런 것의 비율은 따로 적는다.
  · 비용 = 수수료 0.10% + 호가 한 칸 ÷ 사는 값(어림. 급등 중의 벌어진 호가와 미끄러짐은 들어 있지 않다).
  · 고점 = 뒤 360분 1분봉 고가의 최고(여럿이면 처음 것). 걸린 분은 닿은 분부터 센다. 폭 = 고점 ÷ 사는 값 − 1.
  · 15분 저점 = 사건을 정한 '직전 15분 최저 종가'. 그 분(여럿이면 가장 늦은 분)부터 종가가 저점 × (1 + k) 이상이 된 첫 분까지가 '걸린 분' 이다. 닿은 분 뒤 360분까지 본다.
    문턱보다 큰 k 는 닿지 못한 사건이 있다 — 닿은 비율을 함께 적는다.
  · 반납률의 '고점에서 내린 폭' = 고점 − 고점 뒤 60분 1분봉 저가의 최저. 1 을 넘으면 15분 저점 아래로 내려간 것이다.
  · 종류와 변동폭 묶음은 rise_types_1y 의 kinds·prior 그대로다(앞 24시간은 닿은 분 15 ~ 29분 앞에서 끝난다. 변동폭 묶음 = 그 종목 직전 30일 값의 30번째·70번째 백분위).
    +2%·+3% 사건의 종류도 같은 문턱(앞 24시간 ±5% 등)으로 가른다.
  · 견줄 것 둘: (가) 그 문턱의 급등이 있었던 종목·날의 매시 정각 24칸. (나) 표본의 모든 종목·날 4시간마다 한 칸 — 전체와 변동폭 묶음별.
  · ± 는 달력 7일씩 묶어 낸 1.96 × 표준오차(같은 주의 사건은 서로 닮았다). 앞 절반 / 뒤 절반(경계 2026-06-01, 앞 절반에는 경계 앞 하루를 넣지 않는다).
  훑는 칸: 문턱 3 × 줄 15(급등 전체, 종류 6, 변동폭 3, 견줄 것 5) × (끝 4 + 네 숫자 x 3 × 뒤 2 + 고점·반납 4 + 걸린 분 4). 급등 전체는 네 숫자를 뒤 5·15분에도.
[고침 — 2026-12-10, 제3세션의 #629 사후 검토를 받아]
  · 처음에는 뒤 360분의 고점이 15분 저점보다 높지 않은 사건을 통째로 뺐다(반납률의 분모가 0 이하라서). 그러면 닿자마자 크게 꺼진 사건과, 아무 때의 꼼짝하지 않은 칸이 빠진다 —
    나중에야 아는 값으로 사건을 고른 셈이다. 그런 사건은 반납률만 비우고 나머지에는 넣는다. 고치기 전의 표는 #629 의 rise_path_1y.md 에 있다.
사용: rise_path_1y.py DATA OUT   (DATA 에 grid_up.npz·baskets.json) → OUT/rise_path_1y.md"""
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from accum_1y import starts  # noqa: E402
from accum_ticks_1y import PEGGED, SPLIT, mi, sample_days  # noqa: E402
from long_window_1y import tick_of  # noqa: E402
from rise_types_1y import KINDS, kinds, market_median, prior  # noqa: E402

BLK = 15
THRESHOLDS = (0.02, 0.03, 0.05)
HZ = (5, 15, 60, 360)
XS = (0.01, 0.02, 0.03)
REACH = (0.01, 0.02, 0.03, 0.05)
AFTER_HIGH = 60
WEEK = 7
RNG_T = ("덜 흔들림", "가운데", "많이 흔들림")


def paths(C, H, L, O, ts):
    """닿은 분들 ts(분 번호 배열) → dict[이름] = 배열(길이 len(ts)). 뒤가 자료 밖이거나 사는 값이 없으면 ok = 거짓.
    end_<n>: 끝 가격 변화. ft_<x>_<n>: 먼저 닿은 쪽(+1 오름 / −1 내림(같은 분 포함) / 0 둘 다 안 닿음). tie_<x>_<n>: 같은 분에 둘 다.
    t_high·high: 고점까지 걸린 분과 폭. gb: 고점 뒤 60분 반납률. low_up: 15분 저점에서 고점까지 오른 폭. reach_<k>: 15분 저점에서 +k 에 닿기까지 걸린 분(못 닿으면 nan). cost."""
    ts = np.asarray(ts, dtype=np.int64)
    n, N, last = len(ts), len(C), HZ[-1]
    out = {"ok": np.zeros(n, dtype=bool)}
    if n == 0:
        return out
    ok = (ts >= BLK) & (ts + last + AFTER_HIGH < N)
    t = np.where(ok, ts, BLK)                                                      # 자료 밖인 것은 아무 데나 대고 나중에 지운다
    P = O[t + 1]
    ok &= np.isfinite(P) & (P > 0) & np.isfinite(C[t + last])
    idx = t[:, None] + np.arange(1, last + 1)[None, :]
    Hm, Lm, Cm = H[idx], L[idx], C[idx]
    with np.errstate(all="ignore"):
        for h in HZ:
            out["end_%d" % h] = Cm[:, h - 1] / P - 1
        for x in XS:
            up, dn = Hm >= (1 + x) * P[:, None], Lm <= (1 - x) * P[:, None]
            iu, idn = np.where(up.any(1), up.argmax(1), 10 ** 6), np.where(dn.any(1), dn.argmax(1), 10 ** 6)
            for h in HZ:
                first = np.where((iu < h) & (iu < idn), 1.0, np.where(idn < h, -1.0, 0.0))
                out["ft_%g_%d" % (100 * x, h)] = first
                out["tie_%g_%d" % (100 * x, h)] = ((iu == idn) & (iu < h)).astype(float)
        im = np.nanargmax(np.where(np.isfinite(Hm), Hm, -np.inf), axis=1)
        high = Hm[np.arange(n), im]
        out["t_high"], out["high"] = (im + 1).astype(float), high / P - 1
        i15 = t[:, None] + np.arange(-BLK, 0)[None, :]
        C15 = np.where(np.isfinite(C[i15]), C[i15], np.inf)
        jr = C15[:, ::-1].argmin(1)                                                # 가장 늦은 최저
        low = C15[np.arange(n), BLK - 1 - jr]
        c_low = BLK - 1 - jr                                                       # 분 t − 15 부터 센 자리
        th = t + 1 + im
        L2 = L[th[:, None] + np.arange(1, AFTER_HIGH + 1)[None, :]]
        out["low_up"] = high / low - 1
        out["gb"] = np.where(high > low, (high - np.nanmin(L2, axis=1)) / (high - low), np.nan)   # 고점이 15분 저점보다 높지 않으면 반납률만 비운다
        CA = C[t[:, None] + np.arange(-BLK, last + 1)[None, :]]
        col = np.arange(CA.shape[1])[None, :]
        for k in REACH:
            hit = (CA >= (1 + k) * low[:, None]) & (col > c_low[:, None])
            out["reach_%g" % (100 * k)] = np.where(hit.any(1), hit.argmax(1) - c_low, np.nan).astype(float)
        out["cost"] = 0.001 + tick_of(P) / P
    ok &= np.isfinite(low)
    out["ok"] = ok
    return out


def cluster_ci(v, days, block=WEEK):
    """값 v 와 그 날 → (평균, 달력 block 일씩 묶어 낸 1.96 × 표준오차, 개수). 20개보다 적거나 묶음이 5개보다 적으면 nan."""
    v, days = np.asarray(v, dtype=float), np.asarray(days)
    m = np.isfinite(v)
    v, g = v[m], days[m] // block
    if len(v) < 20:
        return float("nan"), float("nan"), len(v)
    r = v - v.mean()
    sums = np.array([r[g == k].sum() for k in np.unique(g)])
    G = len(sums)
    if G < 5:
        return float(v.mean()), float("nan"), len(v)
    return float(v.mean()), 1.96 * math.sqrt(G / (G - 1.0) * float((sums ** 2).sum())) / len(v), len(v)


def four(first, end, x):
    """먼저 닿은 쪽(+1 / −1 / 0)과 끝 가격 → (오름 먼저, 내림 먼저, 안 닿음 비율, 안 닿은 것의 끝 평균, 맞대칭 청산 어림)."""
    n = max(1, len(first))
    up, dn, no = (first == 1).sum() / n, (first == -1).sum() / n, (first == 0).sum() / n
    e = float(end[first == 0].mean()) if (first == 0).any() else 0.0
    return float(up), float(dn), float(no), e, float(x * (up - dn) + no * e)


class Rows:
    """한 무리의 사건들."""

    def __init__(self):
        self.parts = []

    def add(self, res, mask, day, half):
        m = mask & res["ok"]
        if m.any():
            d = {k: v[m] for k, v in res.items() if k != "ok"}
            d["day"], d["half"] = day[m], half[m]
            self.parts.append(d)

    def table(self):
        if not self.parts:
            return None
        return {k: np.concatenate([p[k] for p in self.parts]) for k in self.parts[0]}


def pm(mean, ci, d=2):
    if not np.isfinite(mean):
        return "-"
    return ("%+." + str(d) + "f%%") % (100 * mean) + ("" if not np.isfinite(ci) else (" ± %." + str(d) + "f") % (100 * ci))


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
    names = ["all"] + [k for k, _ in KINDS] + ["rng0", "rng1", "rng2", "same_day"]
    G = {x: {g: Rows() for g in names} for x in THRESHOLDS}
    ANY = {g: Rows() for g in ("any", "any0", "any1", "any2")}
    untyped = {x: 0 for x in THRESHOLDS}
    for k, m in enumerate(coins):
        if m not in samp or m[4:] in PEGGED:
            continue
        C, H, L, O = UC[k], UH[k], UL[k], UO[k]
        ret24, tier = prior(C, H, L)
        days = np.fromiter(sorted(samp[m]), dtype=np.int64)
        in_s = lambda ts: np.isin((ts + T0) // 1440, days)
        half_of = lambda ts: np.where(ts >= split, 1, np.where(ts < split - 1440, 0, -1))
        tier_of = lambda ts: tier[np.clip((ts - 15) // BLK, 0, len(tier) - 1)]
        for x in THRESHOLDS:
            ts = starts(C, UTR[k], x, True)
            ts = ts[in_s(ts)] if len(ts) else ts
            if len(ts):
                res = paths(C, H, L, O, ts)
                day, half, tr_ = (ts + T0) // 1440, half_of(ts), tier_of(ts)
                one = np.ones(len(ts), dtype=bool)
                G[x]["all"].add(res, one, day, half)
                kd = [kinds(ret24[q], int(tier[q]), BTC60[t], MK[t]) if 0 < q < len(ret24) else None for t, q in zip(ts, (ts - 15) // BLK)]
                untyped[x] += int(sum(1 for a, o in zip(kd, res["ok"]) if a is None and o))
                for name, _l in KINDS:
                    G[x][name].add(res, np.array([bool(a and a[name]) for a in kd]), day, half)
                for j in range(3):
                    G[x]["rng%d" % j].add(res, tr_ == j, day, half)
                ed = np.unique(day[res["ok"]])                                     # 그 문턱의 급등이 있었던 날의 매시 정각
                if len(ed):
                    tb = (ed[:, None] * 1440 - T0 + np.arange(0, 1440, 60)[None, :]).ravel()
                    tb = tb[(tb > BLK)]
                    rb = paths(C, H, L, O, tb)
                    G[x]["same_day"].add(rb, np.ones(len(tb), dtype=bool), (tb + T0) // 1440, half_of(tb))
        ta = (days[:, None] * 1440 - T0 + np.arange(0, 1440, 240)[None, :]).ravel()   # 모든 종목·날 4시간마다
        ta = ta[ta > BLK]
        ra = paths(C, H, L, O, ta)
        da, ha, tra = (ta + T0) // 1440, half_of(ta), tier_of(ta)
        ANY["any"].add(ra, np.ones(len(ta), dtype=bool), da, ha)
        for j in range(3):
            ANY["any%d" % j].add(ra, tra == j, da, ha)
        if k % 25 == 0:
            print("  종목 %d / %d" % (k + 1, len(coins)), flush=True)
    lab = dict(KINDS)
    lab.update({"all": "급등 전체", "same_day": "견줄 것: 급등이 있었던 종목·날의 아무 때(매시)", "any": "견줄 것: 모든 종목·날 아무 때(4시간마다)"})
    for j in range(3):
        lab["rng%d" % j] = "변동폭 묶음: %s" % RNG_T[j]
        lab["any%d" % j] = "견줄 것: 아무 때 · %s" % RNG_T[j]
    ANYT = {g: r.table() for g, r in ANY.items()}
    md = ["## 급등 뒤의 길 — 업비트 1분봉 1년치 (고문 판정 12/10 ② D 순서 바, 2026-12-10) [탐색]", "",
          "+2%·+3%·+5% 에 닿은 급등을 다음 분 시가에 샀을 때의 그 뒤다. 정의와 문턱은 계산 전에 `rise_path_1y.py` 머리에 적었다. 종류는 겹칠 수 있다.",
          "± 는 달력 7일씩 묶어 낸 1.96 × 표준오차(%p)다. '네 숫자' = +x 에 먼저 닿은 비율 / −x 에 먼저 닿은 비율 / 둘 다 안 닿은 비율 / 안 닿은 것의 끝 가격 평균,",
          "'어림' = x × (오름 먼저 − 내림 먼저) + 안 닿음 × 그 끝 평균(같은 폭에서 익절·손절한다고 쳤을 때의 건당 기대값, 비용 전). 같은 분에 둘 다 닿은 것은 내림 먼저로 셌다.", ""]
    for x in THRESHOLDS:
        T = {g: r.table() for g, r in G[x].items()}
        T.update(ANYT)
        order = ["any", "any0", "any1", "any2", "same_day", "all"] + [k for k, _ in KINDS] + ["rng0", "rng1", "rng2"]
        a = T["all"]
        md += ["### 문턱 +%d%% — 급등 %s건 (%d일, 종류를 정하지 못한 것 %d건)" % (
                   round(100 * x), format(len(a["day"]), ","), len(np.unique(a["day"])), untyped[x]), "",
               "#### 끝 가격 (다음 분 시가에 사서)", "",
               "| 무리 | 건수 (앞 / 뒤 절반) | 뒤 5분 | 뒤 15분 | 뒤 60분 | 뒤 360분 | 360분: 앞 절반 | 360분: 뒤 절반 | 360분 비용 뒤 |", "|---|---|---|---|---|---|---|---|---|"]
        for g in order:
            t = T.get(g)
            if t is None:
                md.append("| %s | 0 | - | - | - | - | - | - | - |" % lab[g])
                continue
            cells = [pm(*cluster_ci(t["end_%d" % h], t["day"])[:2]) for h in HZ]
            h0, h1 = t["half"] == 0, t["half"] == 1
            md.append("| %s | %s (%s / %s) | %s | %s | %s | %+.2f%% |" % (
                lab[g], format(len(t["day"]), ","), format(int(h0.sum()), ","), format(int(h1.sum()), ","), " | ".join(cells),
                pm(*cluster_ci(t["end_360"][h0], t["day"][h0])[:2]), pm(*cluster_ci(t["end_360"][h1], t["day"][h1])[:2]), 100 * float((t["end_360"] - t["cost"]).mean())))
        for h in (60, 360):
            md += ["", "#### 네 숫자 — 뒤 %d분 (오름 먼저 / 내림 먼저 / 안 닿음 / 안 닿은 것의 끝 → 어림, 비용 뒤)" % h, "",
                   "| 무리 | x = 1% | x = 2% | x = 3% |", "|---|---|---|---|"]
            for g in order:
                t = T.get(g)
                if t is None:
                    continue
                cells = []
                for xx in XS:
                    up, dn, no, e, est = four(t["ft_%g_%d" % (100 * xx, h)], t["end_%d" % h], xx)
                    cells.append("%.0f%% / %.0f%% / %.0f%% / %+.2f%% → %+.2f%%, %+.2f%%" % (100 * up, 100 * dn, 100 * no, 100 * e, 100 * est, 100 * (est - float(t["cost"].mean()))))
                md.append("| %s | %s |" % (lab[g], " | ".join(cells)))
        md += ["", "#### 네 숫자 — 급등 전체, 뒤 5분·15분", "", "| 뒤 | x = 1% | x = 2% | x = 3% | 같은 분에 둘 다 닿은 비율(x = 1%) |", "|---|---|---|---|---|"]
        for h in (5, 15):
            cells = []
            for xx in XS:
                up, dn, no, e, est = four(a["ft_%g_%d" % (100 * xx, h)], a["end_%d" % h], xx)
                cells.append("%.0f%% / %.0f%% / %.0f%% / %+.2f%% → %+.2f%%" % (100 * up, 100 * dn, 100 * no, 100 * e, 100 * est))
            md.append("| %d분 | %s | %.1f%% |" % (h, " | ".join(cells), 100 * float(a["tie_1_%d" % h].mean())))
        q = lambda v, p: float(np.nanpercentile(v, p))
        md += ["", "#### 고점과 반납 (뒤 360분 안의 고점, 그 뒤 60분)", "",
               "| 무리 | 고점까지 걸린 분 (25% / 중앙 / 75%) | 15분 안에 고점 | 고점의 폭 (사는 값 대비, 중앙 / 평균) | 15분 저점에서 고점까지 (중앙) | 고점 뒤 60분 반납률 (중앙 / 평균) | 반납률 50% 이상 | 100% 이상 |",
               "|---|---|---|---|---|---|---|---|"]
        for g in order:
            t = T.get(g)
            if t is None:
                continue
            md.append("| %s | %.0f / %.0f / %.0f | %.0f%% | %+.2f%% / %+.2f%% | %+.2f%% | %.0f%% / %.0f%% | %.0f%% | %.0f%% |" % (
                lab[g], q(t["t_high"], 25), q(t["t_high"], 50), q(t["t_high"], 75), 100 * float((t["t_high"] <= 15).mean()), 100 * q(t["high"], 50), 100 * float(t["high"].mean()),
                100 * q(t["low_up"], 50), 100 * q(t["gb"], 50), 100 * float(np.nanmean(np.clip(t["gb"], 0, 5))), 100 * float((t["gb"][np.isfinite(t["gb"])] >= 0.5).mean()), 100 * float((t["gb"][np.isfinite(t["gb"])] >= 1.0).mean())))
        md += ["", "#### 15분 저점에서 +k% 에 닿기까지 걸린 분 (닿은 비율, 닿은 것의 25% / 중앙 / 75%)", "", "| 무리 | +1% | +2% | +3% | +5% |", "|---|---|---|---|---|"]
        for g in ["all"] + [k for k, _ in KINDS] + ["rng0", "rng1", "rng2"]:
            t = T.get(g)
            if t is None:
                continue
            cells = []
            for kk in REACH:
                v = t["reach_%g" % (100 * kk)]
                r = v[np.isfinite(v)]
                cells.append("%.0f%%, %.0f / %.0f / %.0f" % (100 * len(r) / max(1, len(v)), q(r, 25), q(r, 50), q(r, 75)) if len(r) else "0%")
            md.append("| %s | %s |" % (lab[g], " | ".join(cells)))
        md.append("")
    (OUT / "rise_path_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
