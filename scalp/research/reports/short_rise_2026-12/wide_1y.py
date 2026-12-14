# -*- coding: utf-8 -*-
"""종목 범위 넓히기 — 거래대금 상위 30 밖에서도 같은가, 거래가 처음 붙는 종목은 어떤가. 업비트 KRW 전 종목 1시간봉 1년치, 고문 판정 2026-12-10 ② D 순서 라. [탐색]

지금까지의 1년 연구는 그 달의 거래대금 상위 30종목만 봤다 — 이미 눈에 띈 종목들이다. 평소 거래가 적던 종목에 처음 거래가 붙을 때를 보려면 범위를 넓혀야 한다.
체결 파일은 받지 않고 1시간봉만 쓴다(체결 방향·주문 크기는 없다). 여기서 나온 것을 돈에 바로 쓰지 않는다.

[정함 — 고문 판정 12/10 ② D 라 가 정한 것. 계산 전에 적는다]
  자료: KRW 전 종목 1시간봉 1년 + 앞 30일. 스테이블·금 연동 제외, 상장 30일 안 된 종목·날 제외.
  판단: 4시간마다. 그 시각 앞 30일 거래대금 순위로 세 무리(1 ~ 30 / 31 ~ 100 / 그 밖), 무리마다 따로.
  첫 활성화 = 앞 24시간 거래대금이 앞 30일 하루 중앙값의 5배 이상이 된 첫 칸(앞 7일에 그런 칸 없음).
  앞 3·7·14일의 모습: 거래대금 배수, 거래대금이 세 토막 줄곧 늘어 감, 변동폭 수축, 저점 상승, BTC 대비 강해짐, 가격 위치(창 고저 안 백분위).
  뒤 24·72시간: +15%·+30%·−15% 에 닿았나, +15% 와 −15% 중 먼저(네 숫자), 끝 가격의 같은 날 전 종목 평균 대비.
  두 가지를 낸다: ① 모습마다의 그 뒤 ② 첫 활성화 가운데 +15% 에 먼저 닿은 것과 아닌 것의 앞 모습 차이.
  앞 절반에서 고르고 뒤 절반에서 채점. 종목·날, 묶음 수, 주 단위 ±.
  계산 점검: 1 ~ 30 무리에서 저점 상승·BTC 대비 강해짐(24시간 창)이 #624 와 같은 쪽인지 먼저 적는다.
  참고 열: 무리마다 호가 한 칸 ÷ 가격의 중앙값.
[정함 — 쓰기 세션이 더한 것, 2026-12-10, 계산 전]
  · 1시간봉은 거래가 있었던 시간만 온다. 빈 시간은 앞 종가로 채우고 거래대금은 0 으로 둔다.
  · 상장한 때 = 받은 구간(2025-10-01 ~)의 첫 봉. 첫 봉이 구간의 첫날 안에 있으면 그 전부터 있던 종목으로 본다(상장 30일이 지난 것으로 친다).
    **지금 거래되는 종목만 받을 수 있다.** 상장 폐지된 종목은 목록에 없다 — 살아남은 종목만 본 것이다.
  · 판단 시각 = UTC 0·4·8·12·16·20시. 그 시각 직전 시간까지의 봉만 쓴다. 사는 값 P = 직전 시간의 종가. 판단하는 날은 2025-11-21 ~ 2026-11-20.
  · 쓸 수 있는 칸: 상장 30일 지남, 스테이블·금 연동 아님, 앞 30일 하루 거래대금의 중앙값 > 0, 뒤 72시간이 자료 안.
    순위는 그 시각에 쓸 수 있는 종목들의 앞 30일(720시간) 거래대금 합으로 매긴다.
  · 하루 거래대금의 중앙값 = 판단 시각에서 거꾸로 24시간씩 끊은 30토막의 중앙값. 활성화 = 앞 24시간 거래대금 ÷ 그 중앙값 ≥ 5.
    첫 활성화 = 활성화된 칸 가운데 앞 7일(42칸)에 활성화된 칸이 없는 것.
  · 모습(창 W = 3·7·14일, 세 토막은 W ÷ 3 씩):
      거래대금 배수 = 창의 하루 평균 거래대금 ÷ 중앙값 → 낮음(< 0.5) / 높음(≥ 2)
      거래대금 늘어 감 = 세 토막의 거래대금이 앞 < 가운데 < 뒤
      변동폭 수축 = 세 토막의 (최고 − 최저) ÷ 평균 종가가 앞 > 가운데 > 뒤
      저점 상승 = 세 토막의 최저가가 앞 < 가운데 < 뒤
      BTC 대비 강해짐 = 세 토막의 (종목 − BTC) 가격 변화가 앞 < 가운데 < 뒤
      가격 위치 = (P − 창 최저) ÷ (창 최고 − 창 최저) → 아래(< 1/3) / 위(≥ 2/3)
  · 그 뒤는 1시간봉의 고가·저가로 본다. 같은 시간에 +15% 와 −15% 를 다 찍으면 내림 먼저로 센다. 네 숫자와 맞대칭 청산 어림은 고문 판정 12/10 ② C-3 대로(x = 15%).
    끝 가격의 차이 = 그 모습의 날 평균 − 같은 날 쓸 수 있는 전 종목(세 무리 모두)의 평균. ± 는 달력 7일씩 묶은 1.96 × 표준오차.
  · '앞 절반에서 고르고 뒤 절반에서 채점': 무리마다, 앞 절반(~ 2026-05-31, 경계 앞 사흘은 뺀다)에서 뒤 72시간의 (+15% 먼저 − −15% 먼저)가 가장 컸던 모습 셋(앞 절반 칸 300개 이상)을 고르고 그 셋의 뒤 절반 값을 적는다.
  · ② 는 첫 활성화 칸에서, 뒤 72시간에 +15% 에 먼저 닿은 것과 나머지의 앞 모습(켜진 비율, 거래대금 배수·가격 위치의 중앙값)을 나란히 적는다.
  · 점검은 1 ~ 30 무리, 24시간 창(토막 8시간), 뒤 24시간 끝 가격의 같은 날 그 무리 평균과의 차이로 한다.
  훑는 칸: 무리 3 × 창 3 × 모습 8 × (닿음 3 × 뒤 2 + 네 숫자 2 + 끝 2), 첫 활성화 3, ② 무리 3 × 창 3 × 6. 표만 남긴다(원자료·가공자료는 올리지 않는다).
[더함 — 2026-12-10, 첫 결과를 본 뒤. 정의는 그대로 두고 '고른 모습' 에 점검 표를 붙였다]
  · (2026-12-10 뒤에 고침) 점검 표의 '달' 을 30.44일씩이 아니라 달력의 달로 센다. 준비 부분을 prepare() 로 떼었다(계산은 그대로).
  · 그 밖 무리의 '가격 위치 위' 에서 맞대칭 청산 어림이 비용 전에 0 을 넘었다. 그것이 비용·몇 종목·몇 달에 기댄 것인지 보려고, 앞 절반에서 고른 모습마다
    건당 손익(+15% 먼저면 +15%, −15% 먼저면 −15%, 안 닿으면 끝 가격)의 평균을 비용 전·뒤, 묶음의 첫 칸만, 달마다(0 을 넘은 달 수), 종목 쏠림(+15% 먼저 칸 가운데 상위 5종목의 몫)으로 적는다.
    비용 = 수수료 0.10% + 살 때 호가 한 칸 + (+15% 지정가로 판 것이 아니면) 팔 때 호가 한 칸.
사용: wide_1y.py DIR OUT   (DIR 에 <종목>.json: [UTC 시 번호, 시가, 고가, 저가, 종가, 거래대금] 줄들 — 업비트 1시간봉) → OUT/wide_1y.md"""
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from accum_ticks_1y import PEGGED, rolling_ext  # noqa: E402
from long_window_1y import tick_of  # noqa: E402

A, B = "2025-10-01", "2026-11-25"                           # 받은 구간
START, SPLIT, END = "2025-11-21", "2026-06-01", "2026-11-21"
STEP, LOOK30, WEEK, EDGE_DAYS = 4, 720, 7, 3
WINDOWS = (("3일", 72), ("7일", 168), ("14일", 336))
HORIZONS = (("24시간", 24), ("72시간", 72))
GROUPS = ("거래대금 1 ~ 30위", "31 ~ 100위", "그 밖")
ACT, X = 5.0, 0.15
SHAPES = (("mult_lo", "거래대금 배수 낮음(< 0.5)"), ("mult_hi", "거래대금 배수 높음(≥ 2)"), ("val_up", "거래대금 늘어 감"), ("rng_dn", "변동폭 수축"), ("low_up", "저점 상승"),
          ("rel_up", "BTC 대비 강해짐"), ("pos_lo", "가격 위치 아래(< 1/3)"), ("pos_hi", "가격 위치 위(≥ 2/3)"))


def hour(s):
    import datetime as dt
    return int(dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).timestamp() // 3600)


def grid(rows_by_coin, h0, n):
    """종목마다의 [시 번호, 시가, 고가, 저가, 종가, 거래대금] 줄들 → (O, H, L, C, V, first) 배열(종목 수 × n). 빈 시간은 앞 종가, 거래대금 0. 첫 봉 앞은 nan."""
    k = len(rows_by_coin)
    O, H, L, C = (np.full((k, n), np.nan) for _ in range(4))
    V, first = np.zeros((k, n)), np.full(k, -1, dtype=np.int64)
    for i, rows in enumerate(rows_by_coin):
        if not rows:
            continue
        r = np.asarray(rows, dtype=float)
        idx = r[:, 0].astype(np.int64) - h0
        ok = (idx >= 0) & (idx < n)
        r, idx = r[ok], idx[ok]
        if not len(idx):
            continue
        O[i, idx], H[i, idx], L[i, idx], C[i, idx], V[i, idx] = r[:, 1], r[:, 2], r[:, 3], r[:, 4], r[:, 5]
        first[i] = idx.min()
        last = np.maximum.accumulate(np.where(np.isfinite(C[i]), np.arange(n), -1))
        fill = np.where(last >= 0, C[i, np.maximum(last, 0)], np.nan)
        gap = ~np.isfinite(C[i])
        O[i, gap], H[i, gap], L[i, gap], C[i, gap] = fill[gap], fill[gap], fill[gap], fill[gap]
    return O, H, L, C, V, first


def win_sum(cum, t, n):
    """누적합 cum(… × (시간 수 + 1))에서 시각 t 직전 n 시간의 합. t < n 이면 nan."""
    out = cum[..., t] - cum[..., np.maximum(t - n, 0)]
    return np.where(t >= n, out, np.nan)


def roll(a, n, largest, t):
    """종목마다 시각 t 직전 n 시간의 최대(또는 최소). → (종목 수 × len(t))"""
    out = np.full((a.shape[0], len(t)), np.nan)
    ok = t >= n
    for i in range(a.shape[0]):
        out[i, ok] = rolling_ext(a[i], n, largest)[t[ok] - 1]
    return out


def ranks_to_groups(val, ok):
    """칸마다 쓸 수 있는 종목들의 val 내림차순 순위 → 무리 0(1 ~ 30) · 1(31 ~ 100) · 2(그 밖). 못 쓰는 곳은 −1."""
    v = np.where(ok, val, -np.inf)
    rank = np.argsort(np.argsort(-v, axis=0, kind="stable"), axis=0, kind="stable")     # 0 = 가장 큼
    g = np.where(rank < 30, 0, np.where(rank < 100, 1, 2))
    return np.where(ok, g, -1).astype(np.int8)


def first_activation(act, back=7 * 24 // STEP):
    """활성화된 칸(종목 수 × 칸 수) 가운데 앞 back 칸에 활성화된 칸이 없는 것."""
    c = np.concatenate((np.zeros((act.shape[0], 1)), np.cumsum(act, axis=1)), axis=1)
    j = np.arange(act.shape[1])
    prev = c[:, j] - c[:, np.maximum(j - back, 0)]
    return act & (prev == 0)


def shapes(Hh, Lh, C, cumV, cumC, Cbtc, med, t, n):
    """창 n 시간의 모습들(종목 수 × len(t), bool) 과 거래대금 배수·가격 위치(값)."""
    m = n // 3
    P = C[:, t - 1]
    seg = lambda cum, k: win_sum(cum, t - (2 - k) * m, m)                           # k = 0 앞, 1 가운데, 2 뒤
    v = [seg(cumV, k) for k in range(3)]
    hi = [roll(Hh, m, True, t - (2 - k) * m) for k in range(3)]
    lo = [roll(Lh, m, False, t - (2 - k) * m) for k in range(3)]
    okt = (t >= n)[None, :]
    with np.errstate(all="ignore"):
        mean = [seg(cumC, k) / m for k in range(3)]
        rng = [(hi[k] - lo[k]) / mean[k] for k in range(3)]
        e = lambda k: np.maximum(t - (2 - k) * m - 1, 0)
        s = lambda k: np.maximum(t - (3 - k) * m - 1, 0)
        rel = [(C[:, e(k)] / C[:, s(k)] - 1) - (Cbtc[e(k)] / Cbtc[s(k)] - 1)[None, :] for k in range(3)]
        whi, wlo = np.maximum(np.maximum(hi[0], hi[1]), hi[2]), np.minimum(np.minimum(lo[0], lo[1]), lo[2])
        mult = win_sum(cumV, t, n) / (n / 24.0) / med
        pos = (P - wlo) / (whi - wlo)
        out = {"mult": mult, "pos": pos,
               "mult_lo": okt & (mult < 0.5), "mult_hi": okt & (mult >= 2.0),
               "val_up": okt & (v[0] < v[1]) & (v[1] < v[2]),
               "rng_dn": okt & (rng[0] > rng[1]) & (rng[1] > rng[2]),
               "low_up": okt & (lo[0] < lo[1]) & (lo[1] < lo[2]),
               "rel_up": okt & (rel[0] < rel[1]) & (rel[1] < rel[2]),
               "pos_lo": okt & (pos < 1.0 / 3), "pos_hi": okt & (pos >= 2.0 / 3)}
    return out


def after(H, L, C, t, n, x=X):
    """시각 t(직전 시간의 종가에 산다) 뒤 n 시간. → dict: up(+x 닿음), up2(+2x), dn(−x), first(+1 / −1(같은 시간 포함) / 0 안 닿음), end. 뒤가 자료 밖이면 nan/−9."""
    k, N = H.shape[0], H.shape[1]
    ok = t + n <= N
    P = C[:, t - 1]
    fmax, fmin = np.full((k, len(t)), np.nan), np.full((k, len(t)), np.nan)
    for i in range(k):
        fmax[i, ok] = rolling_ext(H[i], n, True)[t[ok] + n - 1]
        fmin[i, ok] = rolling_ext(L[i], n, False)[t[ok] + n - 1]
    with np.errstate(all="ignore"):
        up, up2, dn = fmax >= (1 + x) * P, fmax >= (1 + 2 * x) * P, fmin <= (1 - x) * P
        end = np.where(ok[None, :], C[:, np.minimum(t + n - 1, N - 1)] / P - 1, np.nan)
    first = np.where(up & ~dn, 1.0, np.where(dn & ~up, -1.0, 0.0))
    for i, j in zip(*np.nonzero(up & dn)):                                          # 둘 다 닿았다 — 시간을 따라가 먼저를 가린다
        h, l, p = H[i, t[j]:t[j] + n], L[i, t[j]:t[j] + n], P[i, j]
        a, b = int((h >= (1 + x) * p).argmax()), int((l <= (1 - x) * p).argmax())
        first[i, j] = 1.0 if a < b else -1.0
    bad = ~ok[None, :] | ~np.isfinite(P) | ~np.isfinite(end)
    first[np.broadcast_to(bad, first.shape)] = -9.0
    return {"up": up & ~bad, "up2": up2 & ~bad, "dn": dn & ~bad, "first": first, "end": np.where(bad, np.nan, end)}


def week_ci(vals, block=WEEK):
    if len(vals) < 10:
        return float("nan")
    y = np.array([b for _a, b in vals])
    g = np.array([a // block for a, _b in vals])
    r = y - y.mean()
    sums = np.array([r[g == k].sum() for k in np.unique(g)])
    G = len(sums)
    return float("nan") if G < 5 else 1.96 * math.sqrt(G / (G - 1.0) * float((sums ** 2).sum())) / len(y)


def day_diff(M, base, end, day):
    """모습 M 의 날 평균 − base 의 같은 날 평균(끝 가격). → [(날, 차이)] (날마다 M 쪽 칸 4개 이상)"""
    fin = np.isfinite(end)
    d = np.broadcast_to(day[None, :], end.shape)
    def per_day(mask):
        m = mask & fin
        return np.bincount(d[m], weights=end[m], minlength=int(day.max()) + 1), np.bincount(d[m], minlength=int(day.max()) + 1)
    s1, n1 = per_day(M)
    s0, n0 = per_day(base)
    ok = (n1 >= 4) & (n0 >= 4)
    return [(int(k), float(s1[k] / n1[k] - s0[k] / n0[k])) for k in np.flatnonzero(ok)]


def pm(vals):
    if len(vals) < 10:
        return "-"
    c = week_ci(vals)
    return "%+.2f%%" % (100 * np.mean([y for _d, y in vals])) + ("" if not np.isfinite(c) else " ± %.2f" % (100 * c))


def four(first, end, x=X):
    f = first[first != -9]
    e = end[first != -9]
    n = len(f)
    if n < 100:
        return None
    up, dn, no = float((f == 1).sum()) / n, float((f == -1).sum()) / n, float((f == 0).sum()) / n
    en = float(e[f == 0].mean()) if (f == 0).any() else 0.0
    return up, dn, no, en, x * (up - dn) + no * en


def prepare(DIR, b=None, end=None, a=None, start=None, split=None):
    """1시간봉을 읽어 판단 칸마다의 값들을 만든다(wide2_1y.py 도 이것을 쓴다). → dict
    b(받은 구간의 끝)·end(판단하는 날의 끝)를 주면 그만큼 늘린다 — box_vol_side_1y.py 가 새 날짜까지 볼 때 쓴다. 주지 않으면 전과 같다.
    a(받은 구간의 처음)·start(판단하는 날의 처음)·split(절반을 나누는 날)도 줄 수 있다 — onset_1y.py 가 그 전 해를 볼 때 쓴다."""
    a, b, start, end, split_s = a or A, b or B, start or START, end or END, split or SPLIT
    files = sorted(p for p in DIR.glob("KRW-*.json"))
    names = [p.stem for p in files if p.stem[4:] not in PEGGED]
    rows = [json.loads((DIR / (m + ".json")).read_text()) for m in names]
    h0, n = hour(a), hour(b) - hour(a)
    O, H, L, C, V, first = grid(rows, h0, n)
    del rows
    kb = names.index("KRW-BTC")
    t = np.arange(LOOK30, n - HORIZONS[-1][1] + 1, STEP)
    t = t[t % STEP == 0]
    day = (h0 + t) // 24
    in_p = (day >= hour(start) // 24) & (day < hour(end) // 24)
    split = hour(split_s) // 24
    half = np.where(day >= split, 1, np.where(day < split - EDGE_DAYS, 0, -1))
    cumV = np.concatenate((np.zeros((len(names), 1)), np.cumsum(V, axis=1)), axis=1)
    cumC = np.concatenate((np.zeros((len(names), 1)), np.cumsum(np.nan_to_num(C), axis=1)), axis=1)
    listed = np.where(first <= 24, -10 ** 6, first)                                 # 구간 첫날에 이미 있던 종목은 상장 30일이 지난 것으로
    P = C[:, t - 1]
    blocks30 = np.stack([win_sum(cumV, t - 24 * j, 24) for j in range(30)])
    med = np.median(blocks30, axis=0)
    val30 = win_sum(cumV, t, LOOK30)
    ok = (first[:, None] >= 0) & ((t[None, :] - listed[:, None]) >= LOOK30) & np.isfinite(P) & (med > 0) & in_p[None, :]
    G = ranks_to_groups(val30, ok)
    with np.errstate(all="ignore"):
        m24 = win_sum(cumV, t, 24) / med
    act = ok & (m24 >= ACT)
    fa = first_activation(act)
    OC = {hn: after(H, L, C, t, hh) for hn, hh in HORIZONS}
    ok &= OC["72시간"]["first"] != -9
    act, fa = act & ok, fa & ok
    SH = {wn: shapes(H, L, C, cumV, cumC, C[kb], med, t, wh) for wn, wh in WINDOWS}
    return {"names": names, "H": H, "L": L, "C": C, "kb": kb, "t": t, "day": day, "half": half, "cumV": cumV, "cumC": cumC, "P": P, "med": med, "ok": ok, "G": G,
            "m24": m24, "act": act, "fa": fa, "OC": OC, "SH": SH}


def main(DIR, OUT):
    d = prepare(DIR)
    names, H, L, C, kb, t, day, half, cumV, cumC, P, med, ok, G, act, fa, OC, SH = (d[k] for k in (
        "names", "H", "L", "C", "kb", "t", "day", "half", "cumV", "cumC", "P", "med", "ok", "G", "act", "fa", "OC", "SH"))
    e24, e72 = OC["24시간"]["end"], OC["72시간"]["end"]
    print("  값 계산 끝: 종목 %d, 칸 %d" % (len(names), len(t)), flush=True)

    def episodes(M):
        return int((M & ~np.concatenate((np.zeros((M.shape[0], 1), dtype=bool), M[:, :-1]), axis=1)).sum())

    def coin_days(M):
        return int(sum(len(np.unique(day[M[i]])) for i in range(M.shape[0]) if M[i].any()))

    def line(name, M, base_n):
        nn = int(M.sum())
        if nn < 100:
            return "| %s | %s | - | - | - | - | - | - | - | - |" % (name, format(nn, ","))
        f24, f72 = four(OC["24시간"]["first"][M], e24[M]), four(OC["72시간"]["first"][M], e72[M])
        r = lambda a: "%.1f%%" % (100.0 * a[M].mean())
        o24, o72 = OC["24시간"], OC["72시간"]
        fo = lambda f: "-" if f is None else "%.1f%% / %.1f%% / %.0f%% / %+.2f%% → %+.2f%%" % (100 * f[0], 100 * f[1], 100 * f[2], 100 * f[3], 100 * f[4])
        h0_, h1_ = M & (half == 0)[None, :], M & (half == 1)[None, :]
        return "| %s | %s (%.1f%%) | %s / %s | %s / %s / %s | %s / %s / %s | %s | %s | %s | %s | %s |" % (
            name, format(nn, ","), 100.0 * nn / max(1, base_n), format(coin_days(M), ","), format(episodes(M), ","),
            r(o24["up"]), r(o24["up2"]), r(o24["dn"]), r(o72["up"]), r(o72["up2"]), r(o72["dn"]), fo(f24), fo(f72),
            pm(day_diff(M, ok, e72, day)), pm(day_diff(h0_, ok, e72, day)), pm(day_diff(h1_, ok, e72, day)))

    head = ["| 모습 | 칸 (무리 안 비율) | 종목·날 / 묶음 | 뒤 24시간: +15% / +30% / −15% 닿음 | 뒤 72시간: +15% / +30% / −15% 닿음 | 네 숫자 뒤 24시간 | 네 숫자 뒤 72시간 | 뒤 72시간 끝: 같은 날 전 종목과의 차이 | 앞 절반 | 뒤 절반 |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    md = ["## 종목 범위 넓히기 — 업비트 KRW 전 종목 1시간봉 1년치 (고문 판정 12/10 ② D 순서 라, 2026-12-10) [탐색]", "",
          "지금 거래되는 KRW 종목 %d개(스테이블·금 연동 제외)의 1시간봉이다. 4시간마다 판단하고, 그 시각 앞 30일 거래대금 순위로 세 무리를 나눠 따로 본다. 정의는 계산 전에 `wide_1y.py` 머리에 적었다." % len(names),
          "네 숫자 = +15% 에 먼저 닿은 비율 / −15% 에 먼저 닿은 비율 / 둘 다 안 닿은 비율 / 안 닿은 것의 끝 평균 → 맞대칭 청산 어림. ± 는 달력 7일씩 묶은 1.96 × 표준오차(%p)다.", ""]
    # 점검
    wh, m8 = 24, 8
    sc = shapes(H, L, C, cumV, cumC, C[kb], med, t, wh)
    gA = ok & (G == 0)
    md += ["### 계산 점검 — 1 ~ 30위 무리, 24시간 창(토막 8시간), 뒤 24시간 끝 가격의 같은 날 그 무리 평균과의 차이", "",
           "| 모습 | 칸 | 차이 | `trend_1y.md`(15분 칸, 체결 파일이 있는 상위 30 바스켓)의 값 |", "|---|---|---|---|"]
    for key, lab, ref in (("low_up", "저점 상승(T3)", "−0.52% ± 0.19"), ("rel_up", "BTC 대비 강해짐(T8)", "−0.32% ± 0.10")):
        M = gA & sc[key]
        md.append("| %s | %s | %s | %s |" % (lab, format(int(M.sum()), ","), pm(day_diff(M, gA, e24, day)), ref))
    md.append("")
    with np.errstate(all="ignore"):
        tk = tick_of(P) / P
    md += ["### 무리의 크기", "", "| 무리 | 칸 | 종목 수(한 번이라도 든) | 종목·날 | 호가 한 칸 ÷ 가격(중앙값) | 앞 30일 하루 거래대금의 중앙값(중앙값) | 뒤 72시간: +15% / +30% / −15% 닿음 | 네 숫자 뒤 72시간 |", "|---|---|---|---|---|---|---|---|"]
    for g in range(3):
        M = ok & (G == g)
        f = four(OC["72시간"]["first"][M], e72[M])
        md.append("| %s | %s | %d | %s | %.2f%% | %s억 원 | %.1f%% / %.1f%% / %.1f%% | %s |" % (
            GROUPS[g], format(int(M.sum()), ","), int(M.any(1).sum()), format(coin_days(M), ","), 100 * float(np.nanmedian(tk[M])), format(round(float(np.median(med[M])) / 1e8, 1), ","),
            100 * OC["72시간"]["up"][M].mean(), 100 * OC["72시간"]["up2"][M].mean(), 100 * OC["72시간"]["dn"][M].mean(),
            "-" if f is None else "%.1f%% / %.1f%% / %.0f%% / %+.2f%% → %+.2f%%" % (100 * f[0], 100 * f[1], 100 * f[2], 100 * f[3], 100 * f[4])))
    md.append("")
    picks = []
    for g in range(3):
        base = ok & (G == g)
        bn = int(base.sum())
        md += ["### ① 모습마다의 그 뒤 — %s" % GROUPS[g], ""] + head
        md.append(line("무리 전체", base, bn))
        md.append(line("활성화(앞 24시간 거래대금 ≥ 5배)", act & base, bn))
        md.append(line("첫 활성화(앞 7일에 없던)", fa & base, bn))
        cand = []
        for wn, _wh in WINDOWS:
            for key, lab in SHAPES:
                M = base & SH[wn][key]
                md.append(line("%s · %s" % (wn, lab), M, bn))
                Mf, Mb = M & (half == 0)[None, :], M & (half == 1)[None, :]
                ff = four(OC["72시간"]["first"][Mf], e72[Mf])
                if ff is not None and int(Mf.sum()) >= 300:
                    cand.append((ff[0] - ff[1], "%s · %s" % (wn, lab), Mf, Mb))
        md.append("")
        fb, bb = base & (half == 0)[None, :], base & (half == 1)[None, :]
        f0, f1 = four(OC["72시간"]["first"][fb], e72[fb]), four(OC["72시간"]["first"][bb], e72[bb])
        picks.append((g, sorted(cand, key=lambda c: -c[0])[:3], f0, f1))
    md += ["### 앞 절반에서 고르고 뒤 절반에서 채점 — 뒤 72시간의 (+15% 먼저 − −15% 먼저)", "",
           "| 무리 | 앞 절반에서 고른 모습 | 앞 절반: 오름 먼저 / 내림 먼저 (차이) | 뒤 절반: 오름 먼저 / 내림 먼저 (차이) | 뒤 절반 어림 | 무리 전체의 차이(앞 / 뒤) |", "|---|---|---|---|---|---|"]
    for g, top, f0, f1 in picks:
        ref = "%+.1f%%p / %+.1f%%p" % (100 * (f0[0] - f0[1]), 100 * (f1[0] - f1[1])) if f0 and f1 else "-"
        for _d, lab, Mf, Mb in top:
            a, b = four(OC["72시간"]["first"][Mf], e72[Mf]), four(OC["72시간"]["first"][Mb], e72[Mb])
            md.append("| %s | %s | %.1f%% / %.1f%% (%+.1f%%p) | %s | %s | %s |" % (
                GROUPS[g], lab, 100 * a[0], 100 * a[1], 100 * (a[0] - a[1]),
                "-" if b is None else "%.1f%% / %.1f%% (%+.1f%%p)" % (100 * b[0], 100 * b[1], 100 * (b[0] - b[1])), "-" if b is None else "%+.2f%%" % (100 * b[4]), ref))
    md.append("")
    f72a = OC["72시간"]["first"]
    pay = np.where(f72a == 1, X, np.where(f72a == -1, -X, e72))
    with np.errstate(all="ignore"):
        cost = 0.001 + tk * np.where(f72a == 1, 1.0, 2.0)
    mon = day.astype("datetime64[D]").astype("datetime64[M]").astype(int)              # 달력의 달(처음에는 30.44일씩 끊었다 — 제3세션 지적으로 고침)
    md += ["### 고른 모습의 점검 (첫 결과를 본 뒤 더한 것) — 건당 손익 = +15% 먼저면 +15%, −15% 먼저면 −15%, 안 닿으면 뒤 72시간 끝 가격", "",
           "| 무리 | 모습 | 비용 전: 앞 절반 / 뒤 절반 | 비용 뒤: 앞 절반 / 뒤 절반 | 묶음 첫 칸만(비용 뒤, 전체 기간) | 비용 뒤 0 을 넘은 달 | +15% 먼저 칸 가운데 상위 5종목의 몫 | 호가 한 칸 ÷ 가격(중앙) |", "|---|---|---|---|---|---|---|---|"]
    for g, top, _f0, _f1 in picks:
        for _d, lab, Mf, Mb in top:
            M = Mf | Mb
            Mall = M                                                               # 경계 앞 사흘은 빠져 있다
            st = M & ~np.concatenate((np.zeros((M.shape[0], 1), dtype=bool), M[:, :-1]), axis=1)
            net = pay - cost
            months = [float(net[M & (mon == k)[None, :]].mean()) for k in np.unique(mon) if int((M & (mon == k)[None, :]).sum()) >= 200]
            upc = (M & (f72a == 1)).sum(1)
            md.append("| %s | %s | %+.2f%% / %+.2f%% | %+.2f%% / %+.2f%% | %+.2f%% (%s개) | %d / %d | %.0f%% | %.2f%% |" % (
                GROUPS[g], lab, 100 * pay[Mf].mean(), 100 * pay[Mb].mean(), 100 * np.nanmean(net[Mf]), 100 * np.nanmean(net[Mb]), 100 * np.nanmean(net[st]), format(int(st.sum()), ","),
                sum(1 for v in months if v > 0), len(months), 100.0 * np.sort(upc)[-5:].sum() / max(1, upc.sum()), 100 * float(np.nanmedian(tk[Mall]))))
    for g in range(3):
        M = ok & (G == g)
        net = pay - cost
        months = [float(net[M & (mon == k)[None, :]].mean()) for k in np.unique(mon) if int((M & (mon == k)[None, :]).sum()) >= 200]
        md.append("| %s | 견줄 것: 무리 전체 | %+.2f%% / %+.2f%% | %+.2f%% / %+.2f%% | - | %d / %d | - | %.2f%% |" % (
            GROUPS[g], 100 * pay[M & (half == 0)[None, :]].mean(), 100 * pay[M & (half == 1)[None, :]].mean(), 100 * np.nanmean(net[M & (half == 0)[None, :]]), 100 * np.nanmean(net[M & (half == 1)[None, :]]),
            sum(1 for v in months if v > 0), len(months), 100 * float(np.nanmedian(tk[M]))))
    md.append("")
    md += ["### ② 첫 활성화 — 뒤 72시간에 +15% 에 먼저 닿은 것과 나머지의 앞 모습", "",
           "| 무리 | 첫 활성화 | +15% 먼저 / −15% 먼저 / 안 닿음 | 창 | 거래대금 배수(중앙): 먼저 닿은 것 / 나머지 | 가격 위치(중앙) | 거래대금 늘어 감 | 변동폭 수축 | 저점 상승 | BTC 대비 강해짐 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for g in range(3):
        base = fa & ok & (G == g)
        f72 = OC["72시간"]["first"]
        win, rest = base & (f72 == 1), base & (f72 != 1)
        nb_, nw = int(base.sum()), int(win.sum())
        for wn, _wh in WINDOWS:
            s = SH[wn]
            med2 = lambda v: "%.2f / %.2f" % (float(np.nanmedian(v[win])) if nw else float("nan"), float(np.nanmedian(v[rest])) if rest.any() else float("nan"))
            rate = lambda key: "%.0f%% / %.0f%%" % (100.0 * s[key][win].mean() if nw else float("nan"), 100.0 * s[key][rest].mean() if rest.any() else float("nan"))
            md.append("| %s | %s | %.1f%% / %.1f%% / %.1f%% | %s | %s | %s | %s | %s | %s | %s |" % (
                GROUPS[g], format(nb_, ","), 100.0 * nw / max(1, nb_), 100.0 * (f72[base] == -1).mean() if nb_ else 0.0, 100.0 * (f72[base] == 0).mean() if nb_ else 0.0, wn,
                med2(s["mult"]), med2(s["pos"]), rate("val_up"), rate("rng_dn"), rate("low_up"), rate("rel_up")))
    md.append("")
    (OUT / "wide_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
