# -*- coding: utf-8 -*-
"""급등 뒤의 길 보강 — 문턱 다섯, 다음 문턱까지의 사다리, 긴 상태로 나눔. 업비트 1분봉 + 체결 1년치, 고문 판정 2026-12-10 ③ D. [탐색]

rise_path_1y.md 는 +2%·+3%·+5% 에 닿은 뒤를 봤다. 여기서는 오르기 시작한 더 이른 단계(+0.5%·+1%)를 더하고,
문턱에 닿을 때마다 '다음 문턱' 과 '사는 값 대비 −1%' 가운데 무엇에 먼저 닿는지를 센다(상승이 이어지는지 꺾이는지). 여기서 나온 것을 돈에 바로 쓰지 않는다.

[정함 — 고문 판정 12/10 ③ D 가 정한 것. 계산 전에 적는다]
  문턱을 다섯으로: +0.5%·+1%·+2%·+3%·+5%. 호가 한 칸 ÷ 가격이 문턱의 절반을 넘는 사건은 그 문턱에서 뺀다.
  사다리: 문턱에 닿은 사건마다 뒤 360분 안에 '다음 문턱(0.5 → 1 → 2 → 3 → 5 → 8%, 같은 15분 저점 기준)' 과 '사는 값 대비 −1%' 중 먼저 닿은 쪽.
  긴 상태로도 나눈다: 닿은 시각 직전 15분 칸의 24시간 창 겹친 개수(0 ~ 1 / 2 / 3 이상), M4 묶음(낮음·가운데·높음).
  사건은 그 분까지의 자료만으로 정한다(나중에 안 저점을 쓰지 않는다).
[정함 — 쓰기 세션이 더한 것, 2026-12-10, 계산 전]
  · 사건·사는 값·그 뒤를 재는 법은 rise_path_1y.py 그대로다(분 t 의 종가가 직전 15분 최저 종가의 (1 + 문턱)배 이상인 첫 분, 60분에 한 번. 다음 분 시가에 산다).
    15분 저점은 닿은 분보다 앞의 15분에서만 찾으므로 그 분까지의 자료로 정해진다. 호가 한 칸은 사는 값으로 잰다.
  · 사다리의 위 선 = 15분 저점 × (1 + 다음 문턱), 아래 선 = 사는 값 × 0.99. 1분봉의 고가가 위 선 이상, 저가가 아래 선 이하이면 닿은 것이다(분 t + 1 … t + 360).
    같은 분에 둘 다 닿으면 '같은 분' 으로 따로 센다(제3세션 요청). 사는 값이 이미 위 선 이상이면 '이미 넘음' 으로 빼고 수를 적는다.
  · 사다리의 건당 손익: 위 선 먼저면 위 선 ÷ 사는 값 − 1, 아래 선 먼저면 −1%, 안 닿으면 360분 뒤 끝 가격. '같은 분' 은 좋게 본 값(위 선)과 나쁘게 본 값(−1%)을 나란히 적는다.
    비용 = 수수료 0.10% + 호가 한 칸 ÷ 사는 값(어림).
  · 긴 상태: 닿은 분이 든 15분 칸의 판단 시각(그 분 이전의 15분 경계)까지의 자료로 정한다. 겹친 개수 = trend_1y 의 T1 ~ T8 가운데 켜진 수(24시간 창, 여덟이 모두 있을 때만).
    M4 = 큰 주문의 순매수 비율(24시간 창)을 그 종목 직전 30일 값의 30·70 백분위로 나눈 것(buy_style_1y 와 같다).
  · 견줄 것: 같은 긴 상태의 아무 때(표본의 모든 종목·날 4시간마다 한 칸).
  · ± 는 달력 7일씩 묶어 낸 1.96 × 표준오차. 앞 절반 / 뒤 절반(경계 앞 하루는 뺀다).
  훑는 칸: 문턱 5 × (끝 4 + 네 숫자 2 + 고점·반납 2) + 사다리 5 × 줄 10 × 6 + 긴 상태별 끝 5 × 6. 표만 남긴다.
[더함 — 고문 판정 12/10 ④ C-1(바-2), 2026-12-10. 계산 전에 적는다]
  · 같은 분에 +x 와 −x 를 다 찍은 것은 네 숫자에서도 따로 세고, 맞대칭 청산 어림을 두 가지(모두 오름 먼저 / 모두 내림 먼저)로 적는다(사다리는 이미 그렇게 한다).
  · 반납률은 고점 뒤 60분이 자료 안에 있는 사건만으로 낸다 — 이 계산은 처음부터 뒤 420분이 자료 안에 있는 사건만 쓴다. 고점이 15분 저점보다 높지 않은 사건은 반납률만 비운다(rise_path_1y 의 '고침').
  · 시장 상태로도 나눈다(고문 판정 12/10 ④ C-2 의 정의): BTC 앞 7일 수익 > 0 / ≤ 0, 전 종목(업비트 KRW, 상장 30일 지난 것) 앞 7일 수익의 중앙값 > 0 / ≤ 0.
    wide2_1y.py state 가 만든 market_state.npz 를 읽고, 닿은 분이 든 시간의 값(그 앞 시간의 종가까지로 정해진 것)을 쓴다. 훑는 칸 + 문턱 5 × 4줄.
사용: rise_ladder_1y.py DATA OUT [market_state.npz]   (DATA 에 grid_up.npz·baskets.json, OUT 에 ticks_min.npz·big_min.npz. 시장 상태 파일이 없으면 그 줄은 뺀다) → OUT/rise_ladder_1y.md"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from accum_1y import starts  # noqa: E402
from accum_ticks_1y import PEGGED, SPLIT, mi, sample_days  # noqa: E402
from long_window_1y import tercile, tick_of  # noqa: E402
from rise_path_1y import cluster_ci, four, paths, pm  # noqa: E402
from rise_types_1y import prior  # noqa: E402
from trend_1y import TS, blocks, segments, trend_flags  # noqa: E402

BLK, N_AFTER, STOP = 15, 360, 0.01
LADDER = (0.005, 0.01, 0.02, 0.03, 0.05, 0.08)
THRESHOLDS = LADDER[:-1]
MARKET = (("b1", "시장: BTC 앞 7일 > 0"), ("b0", "시장: BTC 앞 7일 ≤ 0"), ("a1", "시장: 전 종목 중앙값 > 0"), ("a0", "시장: 전 종목 중앙값 ≤ 0"))
STATES = (("all", "전체"), ("c01", "겹친 개수 0 ~ 1"), ("c2", "겹친 개수 2"), ("c3", "겹친 개수 3 이상"), ("m0", "M4 낮음(큰 주문이 평소보다 많이 팖)"), ("m1", "M4 가운데"),
          ("m2", "M4 높음(큰 주문이 평소보다 많이 삼)"), ("r0", "변동폭: 덜 흔들림"), ("r1", "변동폭: 가운데"), ("r2", "변동폭: 많이 흔들림"))


def ladder(C, H, L, O, ts, nxt, stop=STOP, n=N_AFTER):
    """닿은 분들 ts → dict(길이 len(ts)): code(+1 위 선 먼저 / −1 아래 선 먼저 / 2 같은 분 / 0 안 닿음 / 9 이미 넘음), mins(풀린 분), gain(위 선 ÷ 사는 값 − 1), end, ok.
    위 선 = 직전 15분 최저 종가 × (1 + nxt), 아래 선 = 사는 값(다음 분 시가) × (1 − stop)."""
    ts = np.asarray(ts, dtype=np.int64)
    k = len(ts)
    out = {"ok": np.zeros(k, dtype=bool)}
    if k == 0:
        return out
    ok = (ts >= BLK) & (ts + n < len(C))
    t = np.where(ok, ts, BLK)
    P = O[t + 1]
    C15 = C[t[:, None] + np.arange(-BLK, 0)[None, :]]
    with np.errstate(all="ignore"):
        low = np.nanmin(np.where(np.isfinite(C15), C15, np.inf), axis=1)
        up_lv, dn_lv = low * (1 + nxt), P * (1 - stop)
        idx = t[:, None] + np.arange(1, n + 1)[None, :]
        hu, hd = H[idx] >= up_lv[:, None], L[idx] <= dn_lv[:, None]
        iu, idn = np.where(hu.any(1), hu.argmax(1), 10 ** 6), np.where(hd.any(1), hd.argmax(1), 10 ** 6)
        code = np.where(iu < idn, 1, np.where(idn < iu, -1, np.where(iu < 10 ** 6, 2, 0)))
        code = np.where(P >= up_lv, 9, code)
        out["code"] = code
        out["mins"] = np.where(code == 0, np.nan, np.minimum(iu, idn) + 1.0)
        out["gain"] = up_lv / P - 1
        out["end"] = C[t + n] / P - 1
    ok &= np.isfinite(P) & (P > 0) & np.isfinite(low) & np.isfinite(out["end"])
    out["ok"] = ok
    return out


def payoff(code, gain, end, tie_up, stop=STOP):
    """사다리의 건당 손익. tie_up 이면 '같은 분' 을 위 선 먼저로, 아니면 아래 선 먼저로 본다. '이미 넘음' 은 nan."""
    tie = gain if tie_up else np.full(len(gain), -stop)
    return np.where(code == 1, gain, np.where(code == -1, -stop, np.where(code == 2, tie, np.where(code == 0, end, np.nan))))


def long_states(bk, n=96):
    """15분 칸마다 24시간 창의 겹친 개수(여덟 T 가 모두 있을 때만, 아니면 −1)와 M4 묶음(0·1·2, 없으면 −1)."""
    fl = trend_flags(segments(bk, n))
    ok = np.ones(bk["nb"] + 1, dtype=bool)
    for t, _l in TS:
        ok &= np.isfinite(fl[t])
    cnt = np.where(ok, sum((fl[t] == 1).astype(int) for t, _l in TS), -1)
    q = np.arange(bk["nb"] + 1)
    a = np.maximum(q - n, 0)
    d = lambda c: bk[c][q] - bk[c][a]
    okb = (q >= n) & (d("cV") == n * BLK) & (d("cVb") == n * BLK)
    bB, bS = d("cbB"), d("cbS")
    with np.errstate(all="ignore"):
        big = np.where(okb & (bB + bS > 0), (bB - bS) / (bB + bS), np.nan)
    m4, _ok = tercile(big)
    return cnt, m4


def state_masks(cnt, m4, rng, btc7=None, med7=None):
    """사건마다의 겹친 개수·M4 묶음·변동폭 묶음(과 시장 상태) → dict[상태] = bool 배열."""
    one = np.ones(len(cnt), dtype=bool)
    out = {"all": one, "c01": (cnt >= 0) & (cnt <= 1), "c2": cnt == 2, "c3": cnt >= 3, "m0": m4 == 0, "m1": m4 == 1, "m2": m4 == 2, "r0": rng == 0, "r1": rng == 1, "r2": rng == 2}
    if btc7 is not None:
        with np.errstate(invalid="ignore"):
            out.update({"b1": btc7 > 0, "b0": btc7 <= 0, "a1": med7 > 0, "a0": med7 <= 0})                  # 값이 없으면(nan) 어느 쪽에도 들지 않는다
    return out


def four_tie(ft, tie, end, x):
    """먼저 닿은 쪽(같은 분은 −1 로 들어 있다)과 같은 분 표시 → (오름 먼저, 내림 먼저, 같은 분, 안 닿음, 안 닿은 것의 끝 평균, 어림: 같은 분을 오름으로, 어림: 내림으로)."""
    n = max(1, len(ft))
    t = tie == 1
    up, dn, both, no = (ft == 1).sum() / n, ((ft == -1) & ~t).sum() / n, t.sum() / n, (ft == 0).sum() / n
    e = float(end[ft == 0].mean()) if (ft == 0).any() else 0.0
    return float(up), float(dn), float(both), float(no), e, float(x * (up + both - dn) + no * e), float(x * (up - dn - both) + no * e)


def state_at_minute(ms, t_abs):
    """market_state.npz 의 값에서, 분 t_abs(1970-01-01 부터의 분)가 든 시간의 (btc7, med7). 범위 밖이면 nan."""
    h = np.asarray(t_abs) // 60
    i = h - int(ms["hours"][0])
    ok = (i >= 0) & (i < len(ms["hours"]))
    ii = np.clip(i, 0, len(ms["hours"]) - 1)
    return np.where(ok, ms["btc7"][ii], np.nan), np.where(ok, ms["med7"][ii], np.nan)


class Rows:
    def __init__(self):
        self.parts = []

    def add(self, d, mask):
        if mask.any():
            self.parts.append({k: v[mask] for k, v in d.items()})

    def table(self):
        return {k: np.concatenate([p[k] for p in self.parts]) for k in self.parts[0]} if self.parts else None


def main(DATA, OUT, state_file=None):
    u, z, zb = np.load(DATA / "grid_up.npz"), np.load(OUT / "ticks_min.npz"), np.load(OUT / "big_min.npz")
    state_file = Path(state_file) if state_file else OUT / "market_state.npz"
    ms = dict(np.load(state_file)) if state_file.exists() else None
    all_states = STATES + (MARKET if ms is not None else ())
    coins, T0 = [str(c) for c in u["coins"]], int(u["t0"])
    UC, UH, UL, UO, UTR = u["C"], u["H"], u["L"], u["O"], u["TR"]
    tcoins, d0 = [str(c) for c in z["coins"]], int(z["day0"])
    BUY, SELL, HAVE, BIGB, BIGS, THR = z["buy"], z["sell"], z["have"], zb["bigb"], zb["bigs"], zb["thr"]
    samp = sample_days(json.loads((DATA / "baskets.json").read_text(encoding="utf-8")))
    off = d0 * 1440 - T0
    nmin = min(BUY.shape[1], UC.shape[1] - off)
    nb = nmin // BLK
    kb = coins.index("KRW-BTC")
    split = mi(SPLIT) - T0
    EV = {x: {s: Rows() for s, _ in all_states} for x in THRESHOLDS}
    ANY = {s: Rows() for s, _ in all_states}
    dropped = {x: [0, 0] for x in THRESHOLDS}                                       # [사건 수, 호가 한 칸 때문에 뺀 수]
    for k, m in enumerate(coins):
        if m not in samp or m[4:] in PEGGED:
            continue
        C, H, L, O = UC[k], UH[k], UL[k], UO[k]
        _ret, tier = prior(C, H, L)
        days = np.fromiter(sorted(samp[m]), dtype=np.int64)
        if m in tcoins:
            kt = tcoins.index(m)
            bk = blocks(C[off:off + nmin], H[off:off + nmin], L[off:off + nmin], BUY[kt, :nmin], SELL[kt, :nmin], BIGB[kt, :nmin], BIGS[kt, :nmin],
                        np.repeat(HAVE[kt], 1440)[:nmin], np.repeat(np.isfinite(THR[kt]), 1440)[:nmin], UC[kb, off:off + nmin])
            cnt, m4 = long_states(bk)
        else:
            cnt, m4 = np.full(nb + 1, -1), np.full(nb + 1, -1)

        def states_at(ts):
            q = (ts - off) // BLK
            inside = (q >= 0) & (q <= nb)
            qq = np.clip(q, 0, nb)
            rq = np.clip((ts - 15) // BLK, 0, len(tier) - 1)
            b7, a7 = state_at_minute(ms, ts + T0) if ms is not None else (None, None)
            return state_masks(np.where(inside, cnt[qq], -1), np.where(inside, m4[qq], -1), tier[rq], b7, a7)

        def gather(ts, nxt):
            r = paths(C, H, L, O, ts)
            lad = ladder(C, H, L, O, ts, nxt)
            d = {kk: vv for kk, vv in r.items() if kk != "ok"}
            d.update({"l_" + kk: vv for kk, vv in lad.items() if kk != "ok"})
            d["day"] = (ts + T0) // 1440
            d["half"] = np.where(ts >= split, 1, np.where(ts < split - 1440, 0, -1))
            return d, r["ok"] & lad["ok"]

        for i, x in enumerate(THRESHOLDS):
            ts = starts(C, UTR[k], x, True)
            ts = ts[np.isin((ts + T0) // 1440, days)] if len(ts) else ts
            if not len(ts):
                continue
            d, ok = gather(ts, LADDER[i + 1])
            with np.errstate(all="ignore"):
                wide = tick_of(O[np.minimum(ts + 1, len(O) - 1)]) / O[np.minimum(ts + 1, len(O) - 1)] > x / 2
            dropped[x][0] += int(ok.sum()); dropped[x][1] += int((ok & wide).sum())
            ok &= ~wide
            for s, msk in states_at(ts).items():
                EV[x][s].add(d, ok & msk)
        ta = (days[:, None] * 1440 - T0 + np.arange(0, 1440, 240)[None, :]).ravel()
        ta = ta[ta > BLK]
        d, ok = gather(ta, LADDER[1])
        for s, msk in states_at(ta).items():
            ANY[s].add(d, ok & msk)
        if k % 25 == 0:
            print("  종목 %d / %d" % (k + 1, len(coins)), flush=True)
    lab = dict(all_states)
    med = lambda v: float(np.nanmedian(v)) if len(v) else float("nan")
    md = ["## 급등 뒤의 길 보강 — 문턱 다섯·사다리·긴 상태 (고문 판정 12/10 ③ D, 2026-12-10) [탐색]", "",
          "`rise_path_1y.md` 에 +0.5%·+1% 문턱을 더하고, 문턱에 닿을 때마다 '다음 문턱' 과 '사는 값 대비 −1%' 가운데 먼저 닿는 쪽을 센다. 정의는 계산 전에 `rise_ladder_1y.py` 머리에 적었다.",
          "다음 분 시가에 산다. 호가 한 칸 ÷ 가격이 문턱의 절반을 넘는 사건은 그 문턱에서 뺐다. ± 는 달력 7일씩 묶어 낸 1.96 × 표준오차(%p)다.", "",
          "### 문턱마다 — 끝 가격, 네 숫자, 고점", "",
          "| 문턱 | 건수 (호가 한 칸 때문에 뺀 수) | 뒤 5분 | 뒤 15분 | 뒤 60분 | 뒤 360분 | 360분: 앞 / 뒤 절반 | ±1% 뒤 60분: 오름 먼저 / 내림 먼저 / 같은 분 / 안 닿음 / 안 닿은 것의 끝 → 어림(같은 분을 오름으로 / 내림으로) | 고점까지(중앙) | 고점 뒤 60분 반납률(중앙) |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    T = {x: {s: EV[x][s].table() for s, _ in all_states} for x in THRESHOLDS}
    A = {s: ANY[s].table() for s, _ in all_states}

    def row(name, t, extra=""):
        if t is None:
            return "| %s | 0 | - | - | - | - | - | - | - | - |" % name
        h0, h1 = t["half"] == 0, t["half"] == 1
        f = four_tie(t["ft_1_60"], t["tie_1_60"], t["end_60"], 0.01)
        return "| %s | %s%s | %s | %s / %s | %.0f%% / %.0f%% / %.1f%% / %.0f%% / %+.2f%% → %+.2f%% / %+.2f%% | %.0f분 | %.0f%% |" % (
            name, format(len(t["day"]), ","), extra, " | ".join(pm(*cluster_ci(t["end_%d" % h], t["day"])[:2]) for h in (5, 15, 60, 360)),
            pm(*cluster_ci(t["end_360"][h0], t["day"][h0])[:2]), pm(*cluster_ci(t["end_360"][h1], t["day"][h1])[:2]),
            100 * f[0], 100 * f[1], 100 * f[2], 100 * f[3], 100 * f[4], 100 * f[5], 100 * f[6], med(t["t_high"]), 100 * med(t["gb"]))
    md.append(row("아무 때(4시간마다)", A["all"]))
    for x in THRESHOLDS:
        md.append(row("+%g%%" % (100 * x), T[x]["all"], " (%s)" % format(dropped[x][1], ",")))
    md += ["", "### 사다리 — 뒤 360분 안에 '다음 문턱' 과 '사는 값 대비 −1%' 가운데 먼저", "",
           "건당 손익: 다음 문턱 먼저면 그 선까지의 폭, −1% 먼저면 −1%, 안 닿으면 360분 뒤 끝 가격. '같은 분' 은 좋게(다음 문턱) / 나쁘게(−1%) 본 값을 나란히 적는다.", "",
           "| 문턱 → 다음 | 상태 | 건수 (이미 넘음) | 다음 문턱 먼저 / −1% 먼저 / 같은 분 / 안 닿음 | 다음 문턱까지의 폭(중앙) | 걸린 분(중앙): 다음 문턱 / −1% | 건당 손익: 좋게 / 나쁘게 | 비용 뒤(나쁘게) | 나쁘게: 앞 / 뒤 절반 |",
           "|---|---|---|---|---|---|---|---|---|"]

    def lrow(name, sname, t):
        if t is None or len(t["day"]) < 30:
            return "| %s | %s | %s | - | - | - | - | - | - |" % (name, sname, "0" if t is None else format(len(t["day"]), ","))
        c = t["l_code"]
        live = c != 9
        n = max(1, int(live.sum()))
        sh = lambda v: 100.0 * float((c == v).sum()) / n
        pu, pd = payoff(c, t["l_gain"], t["l_end"], True), payoff(c, t["l_gain"], t["l_end"], False)
        h0, h1 = live & (t["half"] == 0), live & (t["half"] == 1)
        return "| %s | %s | %s (%s) | %.0f%% / %.0f%% / %.1f%% / %.0f%% | %+.2f%% | %.0f분 / %.0f분 | %+.2f%% / %s | %+.2f%% | %s / %s |" % (
            name, sname, format(int(live.sum()), ","), format(int((c == 9).sum()), ","), sh(1), sh(-1), sh(2), sh(0), 100 * med(t["l_gain"][live]),
            med(t["l_mins"][c == 1]), med(t["l_mins"][c == -1]), 100 * float(np.nanmean(pu[live])), pm(*cluster_ci(pd[live], t["day"][live])[:2]),
            100 * float(np.nanmean((pd - t["cost"])[live])), pm(*cluster_ci(pd[h0], t["day"][h0])[:2]), pm(*cluster_ci(pd[h1], t["day"][h1])[:2]))
    for i, x in enumerate(THRESHOLDS):
        for s, _l in all_states:
            md.append(lrow("+%g%% → +%g%%" % (100 * x, 100 * LADDER[i + 1]), lab[s], T[x][s]))
    md.append(lrow("아무 때 → 15분 저점 +1%", "전체", A["all"]))
    md += ["", "### 긴 상태로 나눈 끝 가격 — 뒤 360분 (건수)", "", "| 문턱 | " + " | ".join(l for _s, l in STATES[1:]) + " |", "|---|" + "---|" * (len(STATES) - 1)]
    cell = lambda t: "-" if t is None or len(t["day"]) < 30 else "%s (%s)" % (pm(*cluster_ci(t["end_360"], t["day"])[:2]), format(len(t["day"]), ","))
    md.append("| 아무 때(4시간마다) | %s |" % " | ".join(cell(A[s]) for s, _ in STATES[1:]))
    for x in THRESHOLDS:
        md.append("| +%g%% | %s |" % (100 * x, " | ".join(cell(T[x][s]) for s, _ in STATES[1:])))
    md.append("")
    if ms is not None:
        md += ["### 시장 상태로 나눈 끝 가격 — 뒤 360분 (건수)", "", "| 문턱 | " + " | ".join(l for _s, l in MARKET) + " |", "|---|" + "---|" * len(MARKET)]
        md.append("| 아무 때(4시간마다) | %s |" % " | ".join(cell(A[s]) for s, _ in MARKET))
        for x in THRESHOLDS:
            md.append("| +%g%% | %s |" % (100 * x, " | ".join(cell(T[x][s]) for s, _ in MARKET)))
        md.append("")
    (OUT / "rise_ladder_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else None)
