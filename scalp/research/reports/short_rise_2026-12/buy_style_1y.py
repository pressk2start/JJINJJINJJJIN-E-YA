# -*- coding: utf-8 -*-
"""사는 방식 — 얼마나 샀나가 아니라 어떻게 샀나. 업비트 체결 1년치, 고문 판정 2026-12-09 ⑨ C 순서 나. [탐색]

같은 금액을 사도 한꺼번에 몰아 사는 것과 잘게 나눠 꾸준히 사는 것은 다르다(사용자 지시 2026-12-09 '몇 시간·며칠 전부터 매집했을 것', 제3세션 요청).
여기서는 창 안의 매수가 **여러 시간에 걸쳐 이어졌는지, 주문의 금액과 간격이 고른지, 큰 주문과 작은 주문 가운데 어느 쪽이 샀는지**를 재고 그 뒤를 본다.
급등에서 거꾸로 보지 않고, 그런 모습이 보인 모든 때의 그 뒤를 센다. 여기서 나온 것을 돈에 바로 쓰지 않는다.
1년(2025-11-21 ~ 2026-11-20)의 가격은 이미 여러 번 본 구간이다. 호가는 없다.

[정함 — 고문 판정 12/09 ⑨ C 순서 나 가 정한 것. 계산 전에 적는다]
  재는 것 넷:
    M1 순매수 우세였던 1시간 칸의 비율          M2 매수 주문 금액의 고름 = 표준편차 ÷ 평균
    M3 매수 주문 간격의 고름(표준편차 ÷ 평균)    M4 큰 주문의 순매수 · M5 작은 주문의 순매수
  자료·종목·날·15분 칸, 그 뒤를 재는 법(6·24·72시간: ±5%·±3% 가운데 먼저 닿은 쪽, 가장 많이 오른·내린 폭, 끝 가격의 같은 날 전체 평균 대비,
  이어진 칸은 첫 칸만 센 값, 앞 절반 / 뒤 절반)은 순서 가(trend_1y.py)와 같다. 문턱은 그 종목의 앞 30일.
  덜·많이 흔들림 × 매도 우위의 아홉 칸 표는 long_window_1y.md 의 것을 그대로 쓴다(여기서 다시 내지 않는다).
[정함 — 쓰기 세션이 더한 것, 2026-12-09, 계산 전]
  · 창 W = 24시간·72시간·7일·14일(순서 가와 같다). 창의 끝은 판단 시각이고 그 뒤 자료는 쓰지 않는다. 창의 모든 분에 체결 파일이 있어야 한다.
  · 한 주문 = 시각(ms)·방향이 같고 순번이 이어진 체결들로 **어림한 것**이다(주문 번호는 공개되지 않는다). 매수 주문 = 매수 주도(ask_bid = BID) 주문.
  · M1: 판단 시각에서 거꾸로 1시간씩 끊는다. (B > S 인 칸 수) ÷ (체결이 있은 칸 수). 체결이 있은 칸이 창의 절반보다 적으면 비운다.
  · M2: 창 안 매수 주문 금액 전부의 표준편차 ÷ 평균. 작을수록 고르다. 매수 주문이 100건보다 적으면 비운다.
  · M3: 창 안에서 이어진 두 매수 주문 사이 시간(초)의 표준편차 ÷ 평균. 고르게 오면 1 보다 작고, 제멋대로 오면 1, 몰려서 오면 1 보다 크다.
    체결 파일을 날마다 따로 읽으므로 그날 첫 주문의 간격(전날 마지막 주문과의 사이)은 뺀다. 간격이 100개보다 적으면 비운다.
  · M4·M5: 큰 주문 = 그 종목 직전 30일 주문 금액의 상위 5%(long_window_1y 와 같은 문턱), 작은 주문 = 그 나머지.
    순매수 비율 = (매수 − 매도) ÷ (매수 + 매도). 문턱이 없는 날이 창에 걸치면 비운다(큰 주문이 없었던 것과 잴 수 없었던 것을 가른다).
  · 더한 것 둘(M2·M3 의 표준편차 ÷ 평균은 가장 큰 주문 하나, 가장 긴 빈 시간 하나에 끌려가므로 나란히 둔다. 고문이 정한 것은 아니다):
    M2b 매수 주문 금액 로그(log10 원)의 표준편차, M3b 매수 주문 간격 로그(log10(1 + 초))의 표준편차.
  · 묶음: 재는 것마다 그 종목의 직전 30일(그 칸은 넣지 않는다) 값의 30번째·70번째 백분위로 낮음 / 가운데 / 높음(long_window_1y.tercile). 낮음과 높음을 적는다.
  · 미리 이름 붙인 모습(순매수 비율 = 창의 (B − S) ÷ (B + S). '높음' 은 업비트에서는 '매도 우위 약함' 이다):
      꾸준히 사는 모습   = 순매수 비율 높음 · M1 높음 · M2 낮음 · M3 낮음        (같은 것을 로그 기준 M2b·M3b 로도 적는다)
      몰아서 사는 모습   = 순매수 비율 높음 · M2 높음 · M3 높음
      큰 주문이 사는 모습 = M4 높음 · M5 낮음          작은 주문이 사는 모습 = M5 높음 · M4 낮음
  · 주로 보는 뒤는 24시간이다. 6시간·72시간은 줄여 적는다.
  · 고름은 흔들림과 얽혀 있을 수 있다. 24시간 창에서는 변동폭 묶음(덜 흔들림 / 가운데 / 많이 흔들림) 안에서 낮음과 높음을 따로 적는다.
  훑는 칸: 신호 (재는 것 7 + 참고 1) × 2 + 이름 붙인 5 = 21, × 창 4 × 뒤 3 × 재는 것 6가지. 24시간 창의 변동폭 묶음별 (7 × 2 + 1) × 3. 표만 남긴다.
[고침 — 2026-12-10, 제3세션의 #624 검토를 받아 trend_1y.py 와 같이. 정의는 그대로이고 세는 법만 고쳤다. 고치기 전의 표는 #625 의 buy_style_1y.md 에 있다]
  · 앞 절반에는 경계(2026-06-01) 앞 사흘을 넣지 않는다. 그 뒤 72시간에 거래가 12시간 넘게 끊긴 칸은 뺀다. ± 옆에 '7일 묶음 ±' 를 적는다.
사용: buy_style_1y.py orders DATA OUT   체결 파일 → OUT/style_blk.npz (15분 칸마다 매수 주문의 수·금액·간격의 합들. 파일 19,147개에 4코어로 6분쯤)
      buy_style_1y.py run DATA OUT      → OUT/buy_style_1y.md   (OUT 에 ticks_min.npz·big_min.npz 가 있어야 한다 — trend_1y.py 와 같다)"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from accum_ticks_1y import SPLIT, day_iso, mi, rolling_ext, sample_days  # noqa: E402
from long_window_1y import tercile  # noqa: E402
from trend_1y import Acc, BLK, HORIZONS, WINDOWS, blocks, day_diff, long_gap_after, outcomes, pct, week_pm  # noqa: E402

PER_DAY = 1440 // BLK
STATS = ("n", "s", "q2", "l1", "l2", "gn", "gs", "gq", "gl1", "gl2")
MIN_ORDERS, MIN_GAPS = 100, 100
MEAS = (("m1", "M1 순매수 우세였던 1시간 칸의 비율"), ("m2", "M2 매수 주문 금액의 표준편차 ÷ 평균"), ("m3", "M3 매수 주문 간격의 표준편차 ÷ 평균"),
        ("big", "M4 큰 주문의 순매수 비율"), ("small", "M5 작은 주문의 순매수 비율"), ("m2b", "M2b 매수 주문 금액 로그의 표준편차(더한 것)"),
        ("m3b", "M3b 매수 주문 간격 로그의 표준편차(더한 것)"), ("net", "참고: 순매수 비율"))
NAMED = (("steady", "꾸준히 사는 모습 (순매수 높음 · M1 높음 · M2 낮음 · M3 낮음)"), ("steady_b", "꾸준히 사는 모습, 로그 기준 (순매수 높음 · M1 높음 · M2b 낮음 · M3b 낮음)"),
         ("burst", "몰아서 사는 모습 (순매수 높음 · M2 높음 · M3 높음)"), ("by_big", "큰 주문이 사는 모습 (M4 높음 · M5 낮음)"), ("by_small", "작은 주문이 사는 모습 (M5 높음 · M4 낮음)"))
TIER = {0: "낮음", 2: "높음"}
RNG_T = ("덜 흔들림", "가운데", "많이 흔들림")


def block_stats(ts, seq, side, val, day0):
    """하루의 체결(시각 ms, 순번, 방향(참 = 매수 주도), 금액) → 15분 칸 96개마다 매수 주문의
    수 n, 금액 합 s, 금액 제곱합 q2, 금액 로그 합 l1·제곱합 l2, 앞 매수 주문과의 간격(초)의 수 gn·합 gs·제곱합 gq, 간격 로그 합 gl1·제곱합 gl2. → (10, 96)
    한 주문 = 시각과 방향이 같고 순번이 이어진 체결들. 간격은 뒤 주문이 든 칸에 넣는다. 그날 첫 매수 주문의 간격은 없다."""
    out = np.zeros((len(STATS), PER_DAY))
    if len(ts) == 0:
        return out
    o = np.lexsort((seq, ts))
    ts, seq, side, val = ts[o], seq[o], side[o], val[o]
    new = np.ones(len(ts), dtype=bool)
    new[1:] = (ts[1:] != ts[:-1]) | (side[1:] != side[:-1]) | (seq[1:] != seq[:-1] + 1)
    v = np.bincount(np.cumsum(new) - 1, weights=val)
    t, buy = ts[new], side[new]
    t, v = t[buy], v[buy]
    blk = t // (60000 * BLK) - day0 * PER_DAY
    ok = (blk >= 0) & (blk < PER_DAY) & (v > 0)
    t, v, blk = t[ok], v[ok], blk[ok].astype(np.int64)
    if len(t) == 0:
        return out
    lv = np.log10(v)
    cnt = lambda w=None, b=blk: np.bincount(b, weights=w, minlength=PER_DAY)
    out[0], out[1], out[2], out[3], out[4] = cnt(), cnt(v), cnt(v * v), cnt(lv), cnt(lv * lv)
    if len(t) > 1:
        g = np.diff(t) / 1000.0
        lg = np.log10(1.0 + g)
        b1 = blk[1:]
        out[5], out[6], out[7], out[8], out[9] = cnt(None, b1), cnt(g, b1), cnt(g * g, b1), cnt(lg, b1), cnt(lg * lg, b1)
    return out


def _job(job):
    from long_window_1y import _read
    path, day0 = job
    try:
        return block_stats(*_read(path), day0)
    except Exception:
        return None


def step_orders(DATA, OUT):
    from multiprocessing import Pool
    z = np.load(OUT / "ticks_min.npz")
    coins, d0, have = [str(c) for c in z["coins"]], int(z["day0"]), z["have"]
    nd = have.shape[1]
    where = [(k, dd) for k in range(len(coins)) for dd in range(nd) if have[k, dd]]
    jobs = [(str(DATA / "uptrade" / ("%s_%s.zip" % (coins[k], day_iso(d0 + dd).replace("-", "")))), d0 + dd) for k, dd in where]
    st = np.zeros((len(STATS), len(coins), nd * PER_DAY))
    ok = np.zeros((len(coins), nd), dtype=bool)
    with Pool(4) as pool:
        for n, ((k, dd), r) in enumerate(zip(where, pool.imap(_job, jobs, chunksize=32))):
            if r is not None:
                st[:, k, dd * PER_DAY:(dd + 1) * PER_DAY] = r
                ok[k, dd] = True
            if n % 2000 == 0:
                print("  %d / %d" % (n, len(where)), flush=True)
    np.savez_compressed(OUT / "style_blk.npz", st=st, ok=ok)
    print("읽은 종목·날 %d / %d, 매수 주문 %s건" % (int(ok.sum()), len(where), format(int(st[0].sum()), ",")))


# ---------------------------------------------------------------- 창마다의 값
def add_style(bk, st, valid_days):
    """trend_1y.blocks 가 만든 것에 15분 칸 값(st: (10, 칸 수))의 누적합을 더한다."""
    nb = bk["nb"]
    cum = lambda a: np.concatenate(([0.0], np.cumsum(a[:nb])))
    for i, name in enumerate(STATS):
        bk["c_" + name] = cum(st[i])
    bk["cVs"] = cum(np.repeat(valid_days, PER_DAY)[:nb].astype(float))
    return bk


def measures(bk, n):
    """칸 q(판단 시각 = 분 15q)마다 창 n 칸(칸 q − n … q − 1)의 값. → dict[이름] 배열(길이 nb + 1), 잴 수 없으면 nan."""
    nb = bk["nb"]
    q = np.arange(nb + 1)
    a = np.maximum(q - n, 0)
    d = lambda c: bk[c][q] - bk[c][a]
    ok = (q >= n) & (d("cV") == n * BLK)
    oks = ok & (d("cVs") == n)
    okb = ok & (d("cVb") == n * BLK)
    B, S, bB, bS = d("cB"), d("cS"), d("cbB"), d("cbS")
    out = {}
    with np.errstate(all="ignore"):
        out["net"] = np.where(ok & (B + S > 0), (B - S) / (B + S), np.nan)
        hi = np.concatenate(([np.nan], rolling_ext(bk["Hb"], n, True)))
        lo = np.concatenate(([np.nan], rolling_ext(bk["Lb"], n, False)))
        mean = d("cC") / (n * BLK)
        out["rng"] = np.where(ok & (mean > 0), (hi - lo) / mean, np.nan)
        # M1: 판단 시각에서 거꾸로 끊은 1시간 칸
        h4 = np.maximum(q - 4, 0)
        hB, hS = bk["cB"][q] - bk["cB"][h4], bk["cS"][q] - bk["cS"][h4]
        pos, act = ((q >= 4) & (hB > hS)).astype(float), ((q >= 4) & (hB + hS > 0)).astype(float)
        cp, ca = np.zeros(nb + 1), np.zeros(nb + 1)
        for r in range(4):                                                         # 4칸(1시간)씩 건너뛴 누적합
            cp[r::4], ca[r::4] = np.cumsum(pos[r::4]), np.cumsum(act[r::4])
        npos, nact = cp[q] - cp[a], ca[q] - ca[a]
        out["m1"] = np.where(ok & (nact >= n / 8.0), npos / nact, np.nan)
        # M2·M2b: 매수 주문 금액
        cnt, s, q2, l1, l2 = d("c_n"), d("c_s"), d("c_q2"), d("c_l1"), d("c_l2")
        mu = s / cnt
        okn = oks & (cnt >= MIN_ORDERS)
        out["m2"] = np.where(okn & (mu > 0), np.sqrt(np.maximum(q2 / cnt - mu * mu, 0.0)) / mu, np.nan)
        out["m2b"] = np.where(okn, np.sqrt(np.maximum(l2 / cnt - (l1 / cnt) ** 2, 0.0)), np.nan)
        # M3·M3b: 매수 주문 간격
        gn, gs, gq, gl1, gl2 = d("c_gn"), d("c_gs"), d("c_gq"), d("c_gl1"), d("c_gl2")
        gm = gs / gn
        okg = oks & (gn >= MIN_GAPS)
        out["m3"] = np.where(okg & (gm > 0), np.sqrt(np.maximum(gq / gn - gm * gm, 0.0)) / gm, np.nan)
        out["m3b"] = np.where(okg, np.sqrt(np.maximum(gl2 / gn - (gl1 / gn) ** 2, 0.0)), np.nan)
        # M4·M5: 큰 주문과 작은 주문
        sB, sS = B - bB, S - bS
        out["big"] = np.where(okb & (bB + bS > 0), (bB - bS) / (bB + bS), np.nan)
        out["small"] = np.where(okb & (sB + sS > 0), (sB - sS) / (sB + sS), np.nan)
    return out


def masks_of(T, OK, in_s):
    """묶음(0 낮음 · 1 가운데 · 2 높음)과 쓸 수 있는 칸 → (전체 칸, dict[신호] = 켜진 칸)."""
    core = in_s.copy()
    for k in ("net", "rng", "m1", "m2", "m3", "m2b", "m3b"):
        core &= OK[k]
    okbs = core & OK["big"] & OK["small"]
    out = {}
    for m, _l in MEAS:
        base = okbs if m in ("big", "small") else core
        for tier in (0, 2):
            out[(m, tier)] = base & (T[m] == tier)
    out[("steady", 1)] = core & (T["net"] == 2) & (T["m1"] == 2) & (T["m2"] == 0) & (T["m3"] == 0)
    out[("steady_b", 1)] = core & (T["net"] == 2) & (T["m1"] == 2) & (T["m2b"] == 0) & (T["m3b"] == 0)
    out[("burst", 1)] = core & (T["net"] == 2) & (T["m2"] == 2) & (T["m3"] == 2)
    out[("by_big", 1)] = okbs & (T["big"] == 2) & (T["small"] == 0)
    out[("by_small", 1)] = okbs & (T["small"] == 2) & (T["big"] == 0)
    return core, out


def spearman(x, y):
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 200:
        return float("nan")
    rk = lambda v: np.argsort(np.argsort(v)).astype(float)
    return float(np.corrcoef(rk(x[ok]), rk(y[ok]))[0, 1])


def main(DATA, OUT):
    z, zb, zs, u = np.load(OUT / "ticks_min.npz"), np.load(OUT / "big_min.npz"), np.load(OUT / "style_blk.npz"), np.load(DATA / "grid_up.npz")
    coins, d0 = [str(c) for c in z["coins"]], int(z["day0"])
    BUY, SELL, HAVE, BIGB, BIGS, THR, ST, STOK = z["buy"], z["sell"], z["have"], zb["bigb"], zb["bigs"], zb["thr"], zs["st"], zs["ok"]
    ucoins, T0 = [str(c) for c in u["coins"]], int(u["t0"])
    UC, UH, UL, UTR = u["C"], u["H"], u["L"], u["TR"]
    samp = sample_days(json.loads((DATA / "baskets.json").read_text(encoding="utf-8")))
    off = d0 * 1440 - T0
    nmin = min(BUY.shape[1], UC.shape[1] - off)
    nb = nmin // BLK
    qday = (np.arange(nb + 1) * BLK) // 1440 + d0
    split_day = mi(SPLIT) // 1440
    Cbtc = UC[ucoins.index("KRW-BTC"), off:off + nmin]
    sig = [(m, t) for m, _ in MEAS for t in (0, 2)] + [(k, 1) for k, _ in NAMED]
    A = {(w, s): Acc() for w, _ in WINDOWS for s in sig}
    AF = {(w, s): Acc() for w, _ in WINDOWS for s in sig}
    ALL = {w: Acc() for w, _ in WINDOWS}
    VOL = {(j, s): Acc() for j in range(3) for s in [("all", 1)] + [(m, t) for m, _ in MEAS[:7] for t in (0, 2)]}       # 24시간 창, 변동폭 묶음 j 안에서
    VALS = {(w, m): [] for w, _ in WINDOWS for m, _ in MEAS}                          # 종목마다의 중앙값
    CORR = {(m, o): [] for m, _ in MEAS[:7] for o in ("net", "rng")}
    for k, m in enumerate(coins):
        ku = ucoins.index(m)
        bk = blocks(UC[ku, off:off + nmin], UH[ku, off:off + nmin], UL[ku, off:off + nmin], BUY[k, :nmin], SELL[k, :nmin], BIGB[k, :nmin], BIGS[k, :nmin],
                    np.repeat(HAVE[k], 1440)[:nmin], np.repeat(np.isfinite(THR[k]), 1440)[:nmin], Cbtc)
        add_style(bk, ST[:, k], STOK[k])
        oc = outcomes(bk)
        in_s = np.isin(qday, np.fromiter(samp.get(m, ()), dtype=np.int64))
        in_s &= ~long_gap_after(UTR[ku, off:off + nmin], nb)                        # 그 뒤 72시간에 거래가 12시간 넘게 끊긴 칸은 뺀다
        for wn, n in WINDOWS:
            ms = measures(bk, n)
            T, OK = {}, {}
            for name in ms:
                T[name], OK[name] = tercile(ms[name])
            core, mk = masks_of(T, OK, in_s)
            ALL[wn].add(oc, core, k, qday)
            for s, mm in mk.items():
                A[(wn, s)].add(oc, mm, k, qday)
                AF[(wn, s)].add(oc, mm & ~np.concatenate(([False], mm[:-1])), k, qday)
            if core.sum() >= 500:
                for name, _l in MEAS:
                    v = ms[name][core]
                    v = v[np.isfinite(v)]
                    if len(v):
                        VALS[(wn, name)].append(float(np.median(v)))
            if wn == "24시간":
                for j in range(3):
                    mj = core & (T["rng"] == j)
                    VOL[(j, ("all", 1))].add(oc, mj, k, qday)
                    for name, _l in MEAS[:7]:
                        for tier in (0, 2):
                            VOL[(j, (name, tier))].add(oc, mk[(name, tier)] & mj, k, qday)
                sub = np.flatnonzero(core)[::4]                                    # 1시간마다 한 칸
                for name, _l in MEAS[:7]:
                    for o in ("net", "rng"):
                        r = spearman(ms[name][sub], ms[o][sub])
                        if np.isfinite(r):
                            CORR[(name, o)].append(r)
        if k % 25 == 0:
            print("  종목 %d / %d" % (k + 1, len(coins)), flush=True)
    lab, named = dict(MEAS), dict(NAMED)

    def name(s):
        return named[s[0]] if s[0] in named else "%s — %s" % (lab[s[0]], TIER[s[1]])

    def share(a, key, h):
        f = a.f[(key, h)]
        tot = max(1, sum(f))
        return "%.1f%% / %.1f%%" % (100 * f[0] / tot, 100 * f[1] / tot)

    md = ["## 사는 방식 — 업비트 체결 1년치 (고문 판정 12/09 ⑨ C 순서 나, 2026-12-09) [탐색]", "",
          "창 안의 매수가 여러 시간에 걸쳐 이어졌는지(M1), 매수 주문의 금액(M2)과 간격(M3)이 고른지, 큰 주문과 작은 주문 가운데 어느 쪽이 샀는지(M4·M5)를 재고 그 뒤를 본다.",
          "정의는 ⑨ 의 것과 쓰기 세션이 계산 전에 더한 것이고 `buy_style_1y.py` 머리에 적었다. 낮음·높음은 그 종목의 직전 30일 값의 30번째·70번째 백분위로 나눈 것이다(아무 뜻이 없어도 30% 쯤 켜진다).",
          "칸은 서로 겹치므로 종목·날과 묶음 수를 함께 본다. ± 는 같은 날의 전체 평균과의 차이를 날마다 낸 것의 1.96 × 표준오차(%p)이고,",
          "'7일 묶음 ±' 는 그 차이를 달력 7일씩 묶어 낸 것이다(이웃한 날끼리 닮은 것을 넣은 값. 이쪽이 더 믿을 만하다). 앞 절반에는 경계(2026-06-01) 앞 사흘을 넣지 않았다.", "",
          "### 값의 크기 (종목마다의 중앙값을 다시 중앙값으로)", "", "| 재는 것 | " + " | ".join(w for w, _ in WINDOWS) + " |", "|---|" + "---|" * len(WINDOWS)]
    for mname, l in MEAS:
        md.append("| %s | %s |" % (l, " | ".join("%.2f" % np.median(VALS[(w, mname)]) if VALS[(w, mname)] else "-" for w, _ in WINDOWS)))
    md += ["", "### 재는 것이 순매수 비율·변동폭과 얼마나 같이 움직이나 (24시간 창, 종목마다의 순위 상관의 중앙값)", "", "| 재는 것 | 순매수 비율과 | 변동폭과 |", "|---|---|---|"]
    for mname, l in MEAS[:7]:
        md.append("| %s | %+.2f | %+.2f |" % (l, np.median(CORR[(mname, "net")]) if CORR[(mname, "net")] else float("nan"), np.median(CORR[(mname, "rng")]) if CORR[(mname, "rng")] else float("nan")))
    md.append("")
    for wn, n in WINDOWS:
        base = ALL[wn]
        md += ["### 창 %s — 뒤 24시간" % wn, "",
               "전체: 칸 %s, 종목·날 %s. 뒤 24시간에 먼저 닿은 쪽 +5%% / −5%% = %s, +3%% / −3%% = %s, 끝 가격 변화 %s." % (
                   format(base.n, ","), format(len(base.cd), ","), share(base, "f5", "24시간"), share(base, "f3", "24시간"), pct(base.s[("end", "24시간")][0] / max(1, base.s[("end", "24시간")][1]))), "",
               "| 신호 | 켜진 비율 | 칸 | 종목·날 | 묶음 | 먼저 닿은 쪽 +5% / −5% | +3% / −3% | 끝: 같은 날 전체와의 차이 | 7일 묶음 ± | 앞 절반 | 뒤 절반 | 묶음 첫 칸의 차이 |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for s in sig:
            a, af = A[(wn, s)], AF[(wn, s)]
            if not a.n:
                md.append("| %s | 0%% | 0 | - | - | - | - | - | - | - | - | - |" % name(s))
                continue
            md.append("| %s | %.1f%% | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                name(s), 100 * a.n / max(1, base.n), format(a.n, ","), format(len(a.cd), ","), format(af.n, ","), share(a, "f5", "24시간"), share(a, "f3", "24시간"),
                day_diff(a, base, "24시간", split_day), week_pm(a, base, "24시간"), day_diff(a, base, "24시간", split_day, 0), day_diff(a, base, "24시간", split_day, 1), day_diff(af, base, "24시간", split_day)))
        md += ["", "| 신호 | 뒤 6시간 끝: 차이 | 뒤 6시간 +5% / −5% 먼저 | 뒤 72시간 끝: 차이 | 뒤 72시간 +5% / −5% 먼저 | 뒤 24시간 가장 많이 오른 / 내린 폭(평균) |", "|---|---|---|---|---|---|"]
        md.append("| 전체 | 기준 | %s | 기준 | %s | %s / %s |" % (share(base, "f5", "6시간"), share(base, "f5", "72시간"),
                                                         pct(base.s[("up", "24시간")][0] / max(1, base.n), 1), pct(base.s[("dn", "24시간")][0] / max(1, base.n), 1)))
        for s in sig:
            a = A[(wn, s)]
            if not a.n:
                continue
            md.append("| %s | %s | %s | %s | %s | %s / %s |" % (name(s), day_diff(a, base, "6시간", split_day), share(a, "f5", "6시간"), day_diff(a, base, "72시간", split_day), share(a, "f5", "72시간"),
                                                               pct(a.s[("up", "24시간")][0] / a.n, 1), pct(a.s[("dn", "24시간")][0] / a.n, 1)))
        md.append("")
    base = ALL["24시간"]
    md += ["### 24시간 창 — 변동폭 묶음 안에서 (뒤 24시간 끝: 같은 날 전체와의 차이. 칸 수)", "",
           "고름이 흔들림을 달리 적은 것에 지나지 않는지 본다. 같은 변동폭 묶음 안에서 낮음과 높음을 견준다.", "",
           "| 재는 것 | " + " | ".join("%s: 낮음 | %s: 높음" % (r, r) for r in RNG_T) + " |", "|---|" + "---|" * 6]
    cell = lambda a: "%s, 7일 묶음 %s (%s)" % (day_diff(a, base, "24시간", split_day), week_pm(a, base, "24시간"), format(a.n, ","))
    md.append("| 변동폭 묶음 전체 | " + " | ".join("%s | 〃" % cell(VOL[(j, ("all", 1))]) for j in range(3)) + " |")
    for mname, l in MEAS[:7]:
        md.append("| %s | %s |" % (l, " | ".join("%s | %s" % (cell(VOL[(j, (mname, 0))]), cell(VOL[(j, (mname, 2))])) for j in range(3))))
    md.append("")
    md = [x.replace("%%", "%") for x in md]
    (OUT / "buy_style_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    step, DATA, OUT = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    if step == "orders":
        step_orders(DATA, OUT)
    else:
        main(DATA, OUT)
