# -*- coding: utf-8 -*-
"""횡보 중 거래 증가 · 뒤처진 알트 — 고문 판정 2026-11-25 ① 의 사전 고정 정의 그대로 한 번 계산한다. 연구용이다. 돈을 넣는 근거가 아니다.

[판정] = 고문 판정 2026-11-25 ① 에 적힌 것 그대로.  [정함] = 판정이 비워 둔 세부를 쓰기 세션이 결과를 보기 전에(2026-11-26) 정한 것.
고문 판정 2026-11-26 ② 가 계산 전에 확정한 것: 법정화폐 연동 토큰(JPYC 등) 제외·XAUT 유지 / 앞 255일·뒤 110일(2026-08-03~) / 신호봉 등락은 직전 봉 종가 대비 /
시나리오 2 대조 분도 같은 방식 / 점검 직후 사건은 주 정의에 포함하고 뺀 값은 보조 / 대조 분은 TRAIN·HOLDOUT 경계를 넘지 않는다 / 바스켓 선정용 일봉은 2025-11-21 이전 것도 쓴다.
나머지 [정함] 은 쓰기 세션이 정한 그대로다(2026-11-26 에 적었고 그 뒤 바꾸지 않았다).

공통
  자료        업비트 1분봉 2025-11-21 ~ 2026-11-20 (UTC). 분 격자로 펴고 무거래 분은 거래대금 0, 가격은 직전 종가 [판정].
              종목은 바스켓에 든 달과 그 전날 하루만 받았다(전날은 직전 1440분 계산용) [정함]. 2025-11-21 이전 1분봉은 열지 않는다 [판정].
  구간        날(UTC) 기준 앞 70% TRAIN, 뒤 30% HOLDOUT [판정]. 365일 × 0.7 = 255.5 → 앞 255일이 TRAIN(~2026-08-02), 뒤 110일이 HOLDOUT(2026-08-03~) [정함: 내림].
  바스켓      매달 1일, 직전 30일 일봉 거래대금 상위 30종목, 스테이블 제외, 그달에만 쓴다 [판정]. 일봉은 UTC 날짜 기준이고 2025-11 바스켓은 2025-10 일봉으로 정한다 [정함].
              스테이블 = 법정화폐에 묶인 것(USDT·USDC·USD1·USDS·USDE·PYUSD·RLUSD·USDG·EURC·JPYC 등). 금에 묶인 XAUT 는 빼지 않는다 [정함].
              지금 상장 목록에 없는 종목(거래지원 종료)은 시세를 받을 수 없어 바스켓에 들어가지 못한다 — 살아남은 종목 쪽으로 치우친다.
  매수 대상   바스켓 종목 중 신호 시점 호가 한 칸 ÷ 신호봉 종가 ≤ 15bp [판정]. 호가 한 칸 = 가격대별 표(TICK_TABLE). 표는 지금의 공식 값
              (/v1/orderbook/instruments)과 자료에서 관측한 가격 간격으로 맞춰 본다 [판정: tick_size.py 방식].
  진입        다음 1분봉 시가(무거래 분이면 격자의 값 = 직전 종가) [판정]. 보유 h 분 = 진입한 분부터 h 번째 분의 종가. 주 판정은 5분, 1·3·5·10·15분을 모두 적는다 [판정].
  비용        왕복 = 수수료 10bp + 호가 한 칸 ÷ 진입가. 스트레스 = 10bp + 두 칸 [판정]. 순수익 = 수익 − 비용 [정함: 빼기].
              한 봉 늦춘 값 = 다음 봉 종가에 사서 같은 길이(5분) 보유 [정함: 보유 길이].
  통계        같은 시각 사건을 먼저 평균 → 날 평균. 일 단위 부트스트랩 90% 구간(1만 번, 씨앗 20261125, 5~95 백분위) [판정, 횟수·씨앗은 정함].
  합격        HOLDOUT, 주 정의 1개만: 사건 ≥ 100이고 날 ≥ 20 / 일별 평균 > 0 / 90% 하한 > 0 / 스트레스 비용 평균 > 0 / 최다 종목 제외 > 0 /
              상위 5일 제외 > 0 / 대조군보다 > 0 [판정]. 대조군보다 = (사건 5분 수익 − 짝지은 대조 분의 5분 수익)의 날짜별 평균 > 0, 비용 전(같은 종목이라 비용이 같다) [정함].
              상위 5일 = 일별 평균이 가장 높은 5일 [정함]. 최다 종목 = 그 구간에서 사건이 가장 많은 종목 [정함].
  묶음        같은 종목의 사건 뒤 15분 안의 신호는 버린다(다음 사건은 15분 뒤부터) [판정: 15분 묶음].
  점검        거래소 점검(BTC 30분 넘게 무거래)과 그 뒤 60분의 사건도 주 정의에는 그대로 둔다(판정에 제외 규칙이 없다). 사건 파일에 표시하고 뺀 값을 보조로 낸다 [정함].

시나리오 1 — 횡보 중 거래 증가 (대상에 BTC 포함)
  주 정의     막 닫힌 1분봉 거래대금 ≥ 직전 1440분(현재 봉 제외)의 99.5 백분위이고 직전 봉은 그 아래(처음 넘은 봉) / 신호봉 포함 최근 60분 (고−저)÷저 ≤ 1.0% /
              신호봉 종가 등락이 max(0.1%, 한 칸) 이내 / 같은 종목 15분 묶음 [판정].
              백분위 = numpy 기본(선형 보간). 직전 봉은 그 봉 자신의 직전 1440분 기준으로 본다. 등락 = 신호봉 종가 ÷ 직전 봉 종가 − 1. 거래대금 0 인 봉은 신호가 아니다 [정함].
  대조군      같은 종목, 같은 UTC 시, ±1일 안에서 횡보·봉 등락 조건은 같고 거래대금이 40~60 백분위인 분. 사건과 15분 이상 떨어진 것 중 가장 가까운 1개, 재사용 금지 [판정].
              '사건' = 그 종목의 주 정의 사건. 사건 시각순으로 하나씩 고른다. 대조 분도 매수 대상 조건(바스켓·호가)을 채워야 한다 [정함].
              대조 분은 사건과 같은 구간(TRAIN 또는 HOLDOUT) 안에서만 고른다 [판정 11/26 ②].
  보조        백분위 99 / 99.9, 횡보 0.5%, 횡보 창 15·30분, 3분·5분봉, 두 봉 연속, 범위 안 마감 위치 3분위, 신호봉 방향, 바스켓 거래대금 동반 여부, BTC 5분 방향 [판정].
              3·5분봉 = 시계에 맞춘 봉, 직전 24시간 같은 길이 봉의 99.5 백분위. 두 봉 연속 = 처음 넘은 봉의 다음 봉도 넘으면 그 봉에서 신호.
              마감 위치 = 60분 범위를 셋으로 나눈 하·중·상단. 바스켓 동반 = 그 종목을 뺀 바스켓 거래대금이 직전 1440분 평균의 2배 이상 [정함].

시나리오 2 — 뒤처진 알트 (대상에서 BTC 제외)
  주 정의     1분봉 마감마다 계산. 비교군 = 바스켓에서 대상과 BTC 를 뺀 종목 중 직전 5분에 거래가 있었던 것(12개 이상일 때만) / 직전 5분 수익 > 0 인 비율 ≥ 2/3 이고
              중앙값 ≥ +0.5% / 대상 직전 5분 수익 ±0.2% 이내이고 5분 중 거래 있는 분 ≥ 4 / BTC ±0.3% 이내 / 대상별 15분 묶음 [판정].
              직전 5분 수익 = 신호봉 종가 ÷ 5분 전 종가 − 1. 직전 5분 = 신호봉을 포함한 5개 분 [정함].
  대조군      같은 대상, 같은 UTC 시, ±1일 안에서 대상 조건은 같고 비교군 중앙값이 ±0.1% 이내인 분 [판정].
              대상 조건 = 대상 ±0.2%·거래 4분 이상·매수 대상 조건, 그리고 BTC ±0.3%·비교군 12개 이상도 같게 둔다. 고르는 법은 시나리오 1 과 같다(15분 이상 떨어진 가장 가까운 1개, 재사용 금지) [정함].
  같이 낼 것  같은 5·10·15분의 비교군 중앙값 수익과 BTC 수익(진입 시각부터), 격차가 누구 움직임으로 좁혀졌는지 4분류(대상 +0.1% 이상 = 상승, 비교군 중앙값 −0.1% 이하 = 하락),
              같은 시각 가장 많이 오른 3종목의 이후 수익 [판정, 문턱 0.1% 는 정함].
  보조        중앙값 0.3 / 0.4 / 0.6%, 돌아보는 길이 3·10분(거래 있는 분 ≥ 길이 − 1), 대상 거래가 1분 이하였던 경우, 대상 거래대금 배수 3분위(직전 5분 ÷ 직전 1440분 평균의 5배),
              시나리오 1 과 겹침(앞 15분 안에 같은 종목의 시나리오 1 사건) [판정, 괄호 안은 정함].
사용: study.py DATA OUT"""
import bisect
import csv
import datetime as dt
import gzip
import io
import json
import math
import sys
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as swv

DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
UTC = dt.timezone.utc
T0 = int(dt.datetime(2025, 11, 21, tzinfo=UTC).timestamp() // 60)
T1 = int(dt.datetime(2026, 11, 21, tzinfo=UTC).timestamp() // 60)
N = T1 - T0
NDAY = N // 1440
TRAIN_DAYS = int(NDAY * 0.7)
CUT = TRAIN_DAYS * 1440
HZ = (1, 3, 5, 10, 15)
COOL, FEE, MAX_TICK = 15, 0.0010, 0.0015
SEED, BOOT = 20261125, 10000
TICK_TABLE = ((2000000, 1000.0), (1000000, 1000.0), (500000, 500.0), (100000, 100.0), (50000, 50.0), (10000, 10.0), (5000, 5.0), (1000, 1.0), (100, 1.0),
              (10, 0.1), (1, 0.01), (0.1, 0.001), (0.01, 0.0001), (0.001, 0.00001), (0.0001, 0.000001), (0.0, 0.0000001))   # (가격 하한, 호가 한 칸). 자료와 공식 값으로 맞춰 본다
log = lambda s: print(s, flush=True)
when = lambda i: dt.datetime.fromtimestamp((T0 + int(i)) * 60, tz=UTC).strftime("%Y-%m-%d %H:%M")


def tick_of(price):
    out = np.full(np.shape(price), np.nan)
    for lo, t in reversed(TICK_TABLE):
        out = np.where(price >= lo, t, out)
    return out


# ---------------------------------------------------------------- 자료
baskets = json.loads((DATA / "baskets.json").read_text(encoding="utf-8"))
MONTHS = sorted(baskets)
COINS = sorted({m for ms in baskets.values() for m in ms})
KI = {m: k for k, m in enumerate(COINS)}
NC = len(COINS)
BTC = KI["KRW-BTC"]
minute_of = lambda y, mo: int(dt.datetime(y, mo, 1, tzinfo=UTC).timestamp() // 60) - T0
MSTART = [max(0, minute_of(int(ym[:4]), int(ym[5:]))) for ym in MONTHS]
MEND = MSTART[1:] + [N]
MIDX = np.zeros(N, dtype=np.int64)
for j, a in enumerate(MSTART):
    MIDX[a:] = j
INB = np.zeros((NC, len(MONTHS)), dtype=bool)                # 그달 바스켓에 들었나
for j, ym in enumerate(MONTHS):
    for m in baskets[ym]:
        INB[KI[m], j] = True


def load():
    cache = OUT / "dense.npz"
    if cache.exists():
        z = np.load(cache)
        return z["O"], z["H"], z["L"], z["C"], z["V"], z["TR"], z["HAVE"]
    O, H, L, C = (np.full((NC, N), np.nan) for _ in range(4))
    V = np.zeros((NC, N))
    TR, HAVE = np.zeros((NC, N), dtype=bool), np.zeros((NC, N), dtype=bool)
    for f in sorted((DATA / "m1").glob("*.jsonl.gz")):
        m, a, b = f.name[:-9].rsplit("_", 2)
        if m not in KI:
            continue                                         # 바스켓에서 빠진 종목(받아 둔 것만 남아 있다)
        if not f.with_suffix(".done").exists():
            raise RuntimeError("받다 만 파일: %s" % f.name)
        k = KI[m]
        s = int(dt.datetime.strptime(a, "%Y-%m-%d").replace(tzinfo=UTC).timestamp() // 60) - T0
        e = int(dt.datetime.strptime(b, "%Y-%m-%d").replace(tzinfo=UTC).timestamp() // 60) - T0
        HAVE[k, s:e] = True
        with gzip.open(f, "rt") as g:
            for line in g:
                try:
                    page = json.loads(line)
                except ValueError:
                    continue
                for r in page:
                    i = r[0] - T0
                    if s <= i < e:
                        O[k, i], H[k, i], L[k, i], C[k, i], V[k, i], TR[k, i] = r[1], r[2], r[3], r[4], r[6], True
    ar = np.arange(N)
    for k in range(NC):
        start = np.where(HAVE[k] & ~np.concatenate(([False], HAVE[k][:-1])), ar, -1)
        np.maximum.accumulate(start, out=start)             # 그 분이 속한 구간의 시작
        idx = np.where(TR[k], ar, -1)
        np.maximum.accumulate(idx, out=idx)                 # 직전 거래 분
        ok = HAVE[k] & (idx >= 0) & (idx >= start)           # 구간 안에서 이미 한 번은 거래가 있었다
        ff = np.where(ok, C[k, np.maximum(idx, 0)], np.nan)
        prev = np.concatenate(([np.nan], ff[:-1]))
        for A in (O, H, L):
            A[k] = np.where(TR[k], A[k], np.where(ok, prev, np.nan))
        C[k] = ff
    np.savez(cache, O=O, H=H, L=L, C=C, V=V, TR=TR, HAVE=HAVE)
    return O, H, L, C, V, TR, HAVE


O, H, L, C, V, TR, HAVE = load()
log("종목 %d개, 분 %d, TRAIN %d일 · HOLDOUT %d일 (경계 %s)" % (NC, N, TRAIN_DAYS, NDAY - TRAIN_DAYS, when(CUT)))
ARN = np.arange(N)
DAY = ARN // 1440
HOUR = (ARN // 60) % 24
SINCE = np.zeros((NC, N), dtype=np.int64)                    # 그 구간이 시작된 뒤 지난 분 (받지 않은 분은 −1)
for k in range(NC):
    start = np.where(HAVE[k] & ~np.concatenate(([False], HAVE[k][:-1])), ARN, -1)
    np.maximum.accumulate(start, out=start)
    SINCE[k] = np.where(HAVE[k], ARN - start, -1)
LEFT = np.zeros((NC, N), dtype=np.int64)                     # 그 구간이 끝날 때까지 남은 분
for k in range(NC):
    end = np.where(HAVE[k] & ~np.concatenate((HAVE[k][1:], [False])), ARN, N + 10 ** 6)
    end = np.minimum.accumulate(end[::-1])[::-1]
    LEFT[k] = np.where(HAVE[k], end - ARN, -1)
with np.errstate(invalid="ignore"):
    TICK = tick_of(C)
    TBP = TICK / C
ELIG = np.zeros((NC, N), dtype=bool)                         # 매수 대상: 그달 바스켓 + 호가 한 칸 ≤ 15bp
for k in range(NC):
    ELIG[k] = INB[k][MIDX] & (TBP[k] <= MAX_TICK)
_last = np.where(TR[BTC], ARN, -1)
np.maximum.accumulate(_last, out=_last)
_halt = ((ARN - _last) >= 30).astype(float)
BAD = np.zeros(N, dtype=bool)                                # 거래소 점검과 그 뒤 60분
BAD[59:] = swv(_halt, 60).max(1) > 0


def roll(a, w, fn):
    out = np.full(a.shape[-1], np.nan)
    out[w - 1:] = fn(swv(a, w), axis=1)
    return out


def roll_q(vals, w, qs):
    """out[j][i] = vals[i-w .. i-1] 의 qs[j] 분위 (numpy 기본 = 선형 보간). 앞 w 개는 nan."""
    n = len(vals)
    outs = [[math.nan] * n for _ in qs]
    lst = vals.tolist()
    win = sorted(lst[:w])
    spec = []
    for q in qs:
        p = q * (w - 1)
        lo = int(math.floor(p))
        spec.append((lo, min(lo + 1, w - 1), p - lo))
    for i in range(w, n):
        for j, (lo, hi, fr) in enumerate(spec):
            a = win[lo]
            outs[j][i] = a + (win[hi] - a) * fr
        del win[bisect.bisect_left(win, lst[i - w])]
        bisect.insort(win, lst[i])
    return [np.array(o) for o in outs]


def cooled(idx, cool=COOL):
    out, last = [], -10 ** 9
    for i in idx.tolist():
        if i - last >= cool:
            out.append(i)
            last = i
    return np.array(out, dtype=np.int64)


def prev_mean(a, w):
    """out[i] = a[i-w .. i-1] 의 평균 (앞 w 개는 nan)."""
    cs = np.concatenate(([0.0], np.cumsum(a)))
    out = np.full(len(a), np.nan)
    out[w:] = (cs[w:-1] - cs[:-w - 1]) / w
    return out


# ---------------------------------------------------------------- 결과 값
def outcomes(k, e):
    """종목 k, 신호 분 e(배열) → 진입(다음 분 시가) 기준 값. 뒤 16분이 같은 구간 안에 있어야 한다."""
    e = np.asarray(e, dtype=np.int64)
    ok = LEFT[k, e] >= 17
    e1 = np.where(ok, e + 1, 0)
    entry = O[k, e1]
    ok &= np.isfinite(entry)
    t = tick_of(entry)
    out = {"ok": ok, "e": e, "entry": entry, "tick": t, "cost": FEE + t / entry, "stress": FEE + 2 * t / entry, "traded_entry": TR[k, e1]}
    for h in HZ:
        out["g%d" % h] = C[k, np.where(ok, e + h, 0)] / entry - 1
    late = C[k, e1]
    out["late5"] = C[k, np.where(ok, e + 6, 0)] / late - 1
    out["late_cost"] = FEE + tick_of(late) / late
    return out


def gather(sets, extra=None):
    """[(종목, 신호 분 배열)] → 값 배열 dict(뒤가 모자란 것은 뺀다) 와 뺀 수."""
    parts, cut = [], 0
    for k, e in sets:
        if len(e) == 0:
            continue
        o = outcomes(k, e)
        ok = o.pop("ok")
        cut += int((~ok).sum())
        o = {a: b[ok] for a, b in o.items()}
        o["k"] = np.full(int(ok.sum()), k)
        if extra:
            for name, fn in extra.items():
                o[name] = fn(k, o["e"])
        parts.append(o)
    if not parts:
        return None, cut
    return {a: np.concatenate([p[a] for p in parts]) for a in parts[0]}, cut


def by_day(vals, minute):
    """같은 분의 사건을 먼저 평균 → 날마다 평균 → (날 번호, 일별 값)."""
    if len(vals) == 0:
        return np.array([], dtype=np.int64), np.array([])
    u, inv = np.unique(minute, return_inverse=True)
    m = np.bincount(inv, weights=vals) / np.bincount(inv)
    du, dinv = np.unique(DAY[u], return_inverse=True)
    return du, np.bincount(dinv, weights=m) / np.bincount(dinv)


def boot(dv):
    if len(dv) < 2:
        return (math.nan, math.nan)
    rng = np.random.default_rng(SEED)
    means = dv[rng.integers(0, len(dv), size=(BOOT, len(dv)))].mean(1)
    return (float(np.percentile(means, 5)), float(np.percentile(means, 95)))


def pct(v, d=2):
    return "-" if v is None or not np.isfinite(v) else ("%+." + str(d) + "f%%") % (100 * v)


def stats(o, sel, ctrl=None):
    """값 배열 dict 와 고른 사건(sel) → 한 구간의 요약."""
    n = int(sel.sum())
    if n == 0:
        return {"n": 0, "days": 0}
    e, k = o["e"][sel], o["k"][sel]
    net5 = o["g5"][sel] - o["cost"][sel]
    days, dv = by_day(net5, e)
    lo, hi = boot(dv)
    kc = np.bincount(k, minlength=NC)
    top = int(kc.argmax())
    keep = k != top
    out = {"n": n, "days": len(dv), "coins": int((kc > 0).sum()), "mean": float(dv.mean()), "lo": lo, "hi": hi,
           "net": {h: float(by_day(o["g%d" % h][sel] - o["cost"][sel], e)[1].mean()) for h in HZ},
           "gross5": float(by_day(o["g5"][sel], e)[1].mean()), "cost": float(o["cost"][sel].mean()),
           "stress": float(by_day(o["g5"][sel] - o["stress"][sel], e)[1].mean()),
           "late": float(by_day(o["late5"][sel] - o["late_cost"][sel], e)[1].mean()),
           "top_coin": COINS[top][4:], "top_share": float(kc[top]) / n,
           "ex_coin": float(by_day(net5[keep], e[keep])[1].mean()) if keep.any() else math.nan,
           "ex_top5": float(np.sort(dv)[:-5].mean()) if len(dv) > 5 else math.nan,
           "win": float((net5 > 0).mean()), "signed": float(o["g5"][sel].mean()), "abs": float(np.abs(o["g5"][sel]).mean()),
           "untraded_entry": float((~o["traded_entry"][sel]).mean())}
    if ctrl is not None:
        c = ctrl[sel]
        has = np.isfinite(c)
        out["ctrl_n"] = int(has.sum())
        if has.any():
            d = by_day((o["g5"][sel] - c)[has], e[has])[1]
            out["vs_ctrl"], out["vs_lo"], out["vs_hi"] = float(d.mean()), *boot(d)
            out["ctrl_signed"], out["ctrl_abs"] = float(c[has].mean()), float(np.abs(c[has]).mean())
            out["ev_signed_m"], out["ev_abs_m"] = float(o["g5"][sel][has].mean()), float(np.abs(o["g5"][sel][has]).mean())
    return out


def passed(s):
    """합격 기준 7가지 → [(이름, 값 글, 통과)]."""
    if s["n"] == 0:
        return [("사건 ≥ 100 이고 날 ≥ 20", "0건", False)]
    v = lambda key: s.get(key, math.nan)
    ok = lambda x: bool(np.isfinite(x) and x > 0)
    return [("사건 ≥ 100 이고 날 ≥ 20", "%d건 / %d일" % (s["n"], s["days"]), s["n"] >= 100 and s["days"] >= 20),
            ("일별 평균 > 0", pct(s["mean"]), ok(s["mean"])),
            ("90% 구간 하한 > 0", "%s (구간 %s ~ %s)" % (pct(s["lo"]), pct(s["lo"]), pct(s["hi"])), ok(s["lo"])),
            ("스트레스 비용(10bp + 두 칸) 평균 > 0", pct(s["stress"]), ok(s["stress"])),
            ("최다 종목(%s, %.0f%%) 제외 > 0" % (s["top_coin"], 100 * s["top_share"]), pct(s["ex_coin"]), ok(s["ex_coin"])),
            ("상위 5일 제외 > 0", pct(s["ex_top5"]), ok(s["ex_top5"])),
            ("대조군보다 > 0 (짝 %d건)" % s.get("ctrl_n", 0), "%s (90%% 구간 %s ~ %s)" % (pct(v("vs_ctrl")), pct(v("vs_lo")), pct(v("vs_hi"))), ok(v("vs_ctrl")))]


def pick_controls(k, events, cand):
    """사건마다 대조 분 하나: 같은 UTC 시, ±1일, 사건들과 15분 이상 떨어진 후보 중 가장 가까운 것. 재사용 금지. → 대조 분 배열(없으면 −1)."""
    ev = np.sort(np.asarray(events, dtype=np.int64))
    cand = np.asarray(cand, dtype=np.int64)
    if len(ev) and len(cand):
        pos = np.searchsorted(ev, cand)
        near = np.minimum(np.abs(cand - ev[np.clip(pos - 1, 0, len(ev) - 1)]), np.abs(cand - ev[np.clip(pos, 0, len(ev) - 1)]))
        cand = cand[near >= COOL]
    by = {}
    for c in cand.tolist():
        by.setdefault((c // 1440, (c // 60) % 24), []).append(c)
    used, out = set(), []
    for e in events.tolist():
        best, d0, h = -1, e // 1440, (e // 60) % 24
        for d in (d0 - 1, d0, d0 + 1):
            for c in by.get((d, h), ()):
                if (c < CUT) != (e < CUT):                   # 대조 분은 TRAIN·HOLDOUT 경계를 넘지 않는다 (고문 판정 2026-11-26 ②)
                    continue
                if c not in used and (best < 0 or abs(c - e) < abs(best - e) or (abs(c - e) == abs(best - e) and c < best)):
                    best = c
        if best >= 0:
            used.add(best)
        out.append(best)
    return np.array(out, dtype=np.int64)


def control_g5(k, cmin):
    """대조 분의 5분 수익(다음 분 시가 → 5번째 분 종가). 없거나 뒤가 모자라면 nan."""
    out = np.full(len(cmin), np.nan)
    ok = (cmin >= 0)
    ok[ok] &= LEFT[k, cmin[ok]] >= 17
    c = cmin[ok]
    out[ok] = C[k, c + 5] / O[k, c + 1] - 1
    return out


# ---------------------------------------------------------------- 호가 단위 확인
def tick_check():
    """가격대마다, 그달 그 종목의 체결가(시·고·저·종) 가운데 표의 호가 한 칸의 배수인 비율을 낸다. 지금의 공식 값도 표와 맞춰 본다.
    가장 작은 가격 차로 보면 안 된다 — 옛 호가 단위로 걸려 있던 주문이 드물게 체결돼 칸에 안 맞는 값이 조금 섞여 있다(그래서 100% 가 아닌 달이 있다)."""
    edges = [lo for lo, _t in TICK_TABLE]
    seen = {}
    for k in range(NC):
        for j in range(len(MONTHS)):
            if not INB[k, j]:
                continue
            a, b = MSTART[j], MEND[j]
            tr = TR[k, a:b]
            if tr.sum() < 100:
                continue
            px = np.concatenate([X[k, a:b][tr] for X in (O, H, L, C)])
            for lo, t in TICK_TABLE:
                hi = min([x for x in edges if x > lo] or [float("inf")])
                p = px[(px >= lo) & (px < hi)]
                if len(p) < 400:
                    continue
                r = p / t
                seen.setdefault(lo, []).append((float((np.abs(r - np.round(r)) < 1e-6).mean()), COINS[k][4:], MONTHS[j], len(p)))
    rows, bad = [], []
    for lo, t in TICK_TABLE:
        got = seen.get(lo)
        if got:
            rows.append((lo, t, len(got), 100 * min(g[0] for g in got), sum(1 for g in got if g[0] < 0.995)))
            bad += ["%s %s (가격대 %g 이상, 표의 칸에 맞는 체결가 %.1f%%)" % (c, ym, lo, 100 * sh) for sh, c, ym, _n in got if sh < 0.995]
    official = []
    f = DATA / "instruments.json"
    if f.exists():
        ins = json.loads(f.read_text(encoding="utf-8"))
        diff = [(m, ins["price"][m], ins["tick"][m], float(tick_of(ins["price"][m]))) for m in ins["tick"] if m in ins["price"]
                and abs(ins["tick"][m] - float(tick_of(ins["price"][m]))) > 1e-12]
        official = [len(ins["tick"]), ins.get("at", "-"), diff]
    return rows, bad, official


R = []
# 호가 단위
log("호가 단위 확인")
trow, tbad, toff = tick_check()
R += ["## 자료와 매수 대상", "", "### 호가 단위 표의 확인", "",
      "| 가격대(이상) | 표의 호가 한 칸 | 확인한 종목·달 | 체결가가 표의 칸에 맞는 비율(가장 낮은 종목·달) | 99.5% 에 못 미친 종목·달 |", "|---|---|---|---|---|"]
R += ["| %g | %g | %d | %.2f%% | %d |" % r for r in sorted(trow, reverse=True)]
R += ["", "그달 그 가격대에서 찍힌 체결가(1분봉의 시·고·저·종)가 표의 호가 한 칸의 배수인 비율이다. 옛 호가 단위로 걸려 있던 주문이 드물게 체결돼 100% 가 아닌 달이 있다.",
      "99.5%% 에 못 미친 종목·달: %s." % ("없음" if not tbad else "; ".join(tbad[:8]) + (" 외 %d건" % (len(tbad) - 8) if len(tbad) > 8 else ""))]
if toff:
    R += ["지금의 공식 값(%s, KRW %d종목)과 표가 다른 종목: %s." % (toff[1], toff[0], "없음" if not toff[2] else ", ".join("%s(가격 %g, 공식 %g, 표 %g)" % (m[4:], p, t, tt) for m, p, t, tt in toff[2][:8]))]
R += [""]

# 매수 대상 종목·달
R += ["### 달마다 매수 대상이 된 종목 (그달에 호가 한 칸 ≤ 15bp 였던 분의 비율)", "", "| 달 | 종목 (비율 · 호가 한 칸 bp 범위 · ※ = 그달에 호가 한 칸이 바뀜) |", "|---|---|"]
for j, ym in enumerate(MONTHS):
    a, b = MSTART[j], MEND[j]
    cells = []
    for k in np.where(INB[:, j])[0]:
        el = ELIG[k, a:b]
        if not el.any():
            continue
        tb = TBP[k, a:b][el]
        changed = len(np.unique(TICK[k, a:b][np.isfinite(TICK[k, a:b])])) > 1
        cells.append((-el.mean(), "%s %.0f%% · %.1f~%.1f%s" % (COINS[k][4:], 100 * el.mean(), 1e4 * np.nanmin(tb), 1e4 * np.nanmax(tb), " ※" if changed else "")))
    R.append("| %s | %s |" % (ym, ", ".join(c for _x, c in sorted(cells))))
R += [""]

(OUT / "ticks.md").write_text("\n".join(R), encoding="utf-8")
if len(sys.argv) > 3 and sys.argv[3] == "ticks":
    log("호가 단위 확인만 하고 멈춤")
    sys.exit(0)

# ---------------------------------------------------------------- 시나리오 1
log("시나리오 1 지표")
S1_COINS = [k for k in range(NC) if ELIG[k].any()]
HI, LO, P, QC, POS, MOVE, FIRST, BASK2 = {}, {}, {}, {}, {}, {}, {}, {}
BT = {}                                                      # 달마다 바스켓 거래대금 합 (그달과 전날)
for j in range(len(MONTHS)):
    members = np.where(INB[:, j])[0]
    BT[j] = V[members].sum(0)
for k in S1_COINS:
    for w in (60, 30, 15):
        HI[(k, w)], LO[(k, w)] = roll(H[k], w, np.max), roll(L[k], w, np.min)
    q99, q995, q999, q40, q60 = roll_q(V[k], 1440, (0.99, 0.995, 0.999, 0.40, 0.60))
    full = SINCE[k] >= 1440                                  # 직전 1440분이 모두 받은 구간 안
    for name, q in (("99", q99), ("99.5", q995), ("99.9", q999)):
        over = full & (V[k] >= q) & (V[k] > 0)
        P[(k, name)] = over
    QC[k] = full & (V[k] >= q40) & (V[k] <= q60)
    with np.errstate(invalid="ignore", divide="ignore"):
        ret1 = C[k] / np.concatenate(([np.nan], C[k][:-1])) - 1
        MOVE[k] = np.abs(ret1) <= np.maximum(0.001, TBP[k])
        rng = HI[(k, 60)] - LO[(k, 60)]
        POS[k] = np.where(rng > 0, (C[k] - LO[(k, 60)]) / rng, 0.5)
    FIRST[k] = ret1
    ex = np.zeros(N)
    for j in range(len(MONTHS)):
        a, b = max(0, MSTART[j] - 1440), MEND[j]
        seg = BT[j][a:b] - (V[k][a:b] if INB[k, j] else 0.0)
        pm = prev_mean(seg, 1440)
        s = MSTART[j] - a
        with np.errstate(invalid="ignore"):
            ex[MSTART[j]:b] = (seg[s:] >= 2 * pm[s:])
    BASK2[k] = ex.astype(bool)
    log("  %s" % COINS[k][4:])


def flat(k, w, lim):
    with np.errstate(invalid="ignore", divide="ignore"):
        return (HI[(k, w)] - LO[(k, w)]) / LO[(k, w)] <= lim


def s1_events(k, name="99.5", w=60, lim=0.01, run=1, skip_bad=False):
    over = P[(k, name)]
    prev = np.concatenate(([False], over[:-1]))
    if run == 1:
        hit = over & ~prev
    else:
        prev2 = np.concatenate(([False, False], over[:-2]))
        hit = over & prev & ~prev2
    cond = hit & flat(k, w, lim) & MOVE[k] & ELIG[k]
    if skip_bad:
        cond &= ~BAD
    return cooled(np.where(cond)[0])


def bars_events(k, Lb):
    """3·5분봉: 시계에 맞춘 봉, 직전 24시간 같은 길이 봉의 99.5 백분위를 처음 넘은 봉. 신호 시각 = 봉의 마지막 분."""
    nb = N // Lb
    val = V[k].reshape(nb, Lb).sum(1)
    (q,) = roll_q(val, 1440 // Lb, (0.995,))
    ends = np.arange(nb) * Lb + Lb - 1
    full = SINCE[k, ends] >= 1440 + Lb - 1
    over = full & (val >= q) & (val > 0)
    prev = np.concatenate(([False], over[:-1]))
    with np.errstate(invalid="ignore", divide="ignore"):
        ret = C[k, ends] / np.concatenate(([np.nan], C[k, ends][:-1])) - 1
        move = np.abs(ret) <= np.maximum(0.001, TBP[k, ends])
    cond = over & ~prev & flat(k, 60, 0.01)[ends] & move & ELIG[k, ends]
    return cooled(ends[cond])


S1 = {"주 정의": [(k, s1_events(k)) for k in S1_COINS]}
log("시나리오 1 주 정의 사건 %d (종목 %d)" % (sum(len(e) for _k, e in S1["주 정의"]), sum(1 for _k, e in S1["주 정의"] if len(e))))
S1["백분위 99"] = [(k, s1_events(k, name="99")) for k in S1_COINS]
S1["백분위 99.9"] = [(k, s1_events(k, name="99.9")) for k in S1_COINS]
S1["횡보 0.5%"] = [(k, s1_events(k, lim=0.005)) for k in S1_COINS]
S1["횡보 창 15분"] = [(k, s1_events(k, w=15)) for k in S1_COINS]
S1["횡보 창 30분"] = [(k, s1_events(k, w=30)) for k in S1_COINS]
S1["3분봉"] = [(k, bars_events(k, 3)) for k in S1_COINS]
S1["5분봉"] = [(k, bars_events(k, 5)) for k in S1_COINS]
S1["두 봉 연속"] = [(k, s1_events(k, run=2)) for k in S1_COINS]
S1["점검 직후 제외"] = [(k, s1_events(k, skip_bad=True)) for k in S1_COINS]
S1_CTRL = {}
for k, ev in S1["주 정의"]:
    cand = np.where(QC[k] & flat(k, 60, 0.01) & MOVE[k] & ELIG[k])[0]
    S1_CTRL[k] = pick_controls(k, ev, cand)

# ---------------------------------------------------------------- 시나리오 2
log("시나리오 2 지표")


def s2_scan(W=5, med_min=0.005, traded="active", want_ctrl=False):
    """→ {종목: 사건 분 배열}, (want_ctrl 이면) {종목: 대조 후보 분 배열}, 사건 때의 값 {종목: {..}}."""
    ev, cands, info = {}, {}, {}
    for j in range(len(MONTHS)):
        a, b = MSTART[j], MEND[j]
        members = [k for k in np.where(INB[:, j])[0]]
        lo = a - W
        if lo < 0:
            lo, a = 0, W
        R, ACT, NT = {}, {}, {}
        for k in members:
            with np.errstate(invalid="ignore", divide="ignore"):
                R[k] = C[k, a:b] / C[k, a - W:b - W] - 1
            cnt = np.concatenate(([0], np.cumsum(TR[k, a - W + 1:b].astype(np.int64))))
            # 신호봉을 포함한 W 개 분(e−W+1 .. e)의 거래 분 수
            NT[k] = cnt[W:] - cnt[:-W] if W > 1 else TR[k, a:b].astype(np.int64)
            NT[k] = NT[k][:b - a]
            full = SINCE[k, a:b] >= W
            ACT[k] = (NT[k] > 0) & full & np.isfinite(R[k])
        btc_ok = np.abs(R[BTC]) <= 0.003 if BTC in R else np.zeros(b - a, dtype=bool)
        for k in members:
            if k == BTC or not ELIG[k, a:b].any():
                continue
            peers = [p for p in members if p not in (k, BTC)]
            act = np.array([ACT[p] for p in peers])
            rr = np.array([R[p] for p in peers])
            cnt = act.sum(0)
            up = (act & (rr > 0)).sum(0)
            with np.errstate(invalid="ignore", divide="ignore"):
                med = np.nanmedian(np.where(act, rr, np.nan), axis=0)
                share = up / np.maximum(cnt, 1)
                me = np.abs(R[k]) <= 0.002
            need = (NT[k] >= W - 1) if traded == "active" else (NT[k] <= 1)
            base = me & need & (SINCE[k, a:b] >= W) & btc_ok & (cnt >= 12) & ELIG[k, a:b]
            cond = base & (share >= 2.0 / 3.0) & (med >= med_min)
            idx = np.where(cond)[0]
            ev.setdefault(k, []).append(idx + a)
            info.setdefault(k, []).append(np.stack([idx + a, cnt[idx], share[idx], med[idx], R[k][idx]], axis=1) if len(idx) else np.zeros((0, 5)))
            if want_ctrl:
                cands.setdefault(k, []).append(np.where(base & (np.abs(med) <= 0.001))[0] + a)
    out, tab = {}, {}
    for k in ev:
        allm = np.concatenate(ev[k])
        keep = cooled(np.sort(allm))
        out[k] = keep
        t = np.concatenate(info[k])
        order = {int(m): r for m, r in zip(t[:, 0].astype(np.int64).tolist(), t)}
        tab[k] = np.array([order[int(m)] for m in keep.tolist()]) if len(keep) else np.zeros((0, 5))
    cc = {k: np.sort(np.concatenate(v)) for k, v in cands.items()} if want_ctrl else None
    return out, cc, tab


ev2, cand2, tab2 = s2_scan(want_ctrl=True)
S2 = {"주 정의": sorted(ev2.items())}
log("시나리오 2 주 정의 사건 %d (종목 %d)" % (sum(len(e) for _k, e in S2["주 정의"]), sum(1 for _k, e in S2["주 정의"] if len(e))))
S2_CTRL = {k: pick_controls(k, e, cand2[k]) for k, e in S2["주 정의"]}
for label, kw in (("중앙값 0.3%", {"med_min": 0.003}), ("중앙값 0.4%", {"med_min": 0.004}), ("중앙값 0.6%", {"med_min": 0.006}),
                  ("돌아보기 3분", {"W": 3}), ("돌아보기 10분", {"W": 10}), ("대상 거래 1분 이하(착시 확인)", {"traded": "sparse"})):
    S2[label] = sorted(s2_scan(**kw)[0].items())


def peers_forward(k, e):
    """사건(종목 k, 분 e) 뒤 5·10·15분의 비교군 중앙값·BTC·가장 많이 오른 3종목 평균 (진입 시각 = 다음 분 시가부터, 비용 전)."""
    out = np.full((len(e), 9), np.nan)
    for i, m in enumerate(e.tolist()):
        j = int(MIDX[m])
        peers = [p for p in np.where(INB[:, j])[0] if p not in (k, BTC)]
        act = [p for p in peers if TR[p, m - 4:m + 1].any() and SINCE[p, m] >= 5 and LEFT[p, m] >= 17 and np.isfinite(C[p, m - 5])]
        if not act:
            continue
        r5 = np.array([C[p, m] / C[p, m - 5] - 1 for p in act])
        top = [act[x] for x in np.argsort(-r5)[:3]]
        for c, h in enumerate((5, 10, 15)):
            fw = np.array([C[p, m + h] / O[p, m + 1] - 1 for p in act])
            out[i, c] = np.nanmedian(fw)
            out[i, 3 + c] = C[BTC, m + h] / O[BTC, m + 1] - 1
            out[i, 6 + c] = np.nanmean([C[p, m + h] / O[p, m + 1] - 1 for p in top])
    return out


# ---------------------------------------------------------------- 표
def seg(o, which):
    return (o["e"] < CUT) if which == "TRAIN" else (o["e"] >= CUT)


HEAD = ["| 정의 | 구간 | 사건 / 날 / 종목 | 1분 | 3분 | 5분 | 10분 | 15분 | 5분 90% 구간 | 5분 승률 | 스트레스 비용 | 한 봉 늦춤 | 최다 종목 제외 | 상위 5일 제외 |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]


def line(label, which, s):
    if s["n"] == 0:
        return "| %s | %s | 0 | | | | | | | | | | | |" % (label, which)
    return "| %s | %s | %d / %d / %d | %s | %s ~ %s | %.0f%% | %s | %s | %s (%s %.0f%%) | %s |" % (
        label, which, s["n"], s["days"], s["coins"], " | ".join(pct(s["net"][h]) for h in HZ), pct(s["lo"]), pct(s["hi"]), 100 * s["win"],
        pct(s["stress"]), pct(s["late"]), pct(s["ex_coin"]), s["top_coin"], 100 * s["top_share"], pct(s["ex_top5"]))


CELLS = {"시나리오 1": [], "시나리오 2": []}


def variant_table(scn, sets, order):
    rows = []
    for label in order:
        o, cut = gather(sets[label])
        CELLS[scn].append(label)
        for which in ("TRAIN", "HOLDOUT"):
            if o is None:
                rows.append("| %s | %s | 0 | | | | | | | | | | | |" % (label, which))
            else:
                rows.append(line(label, which, stats(o, seg(o, which))))
    return rows


def split_table(scn, o, splits):
    out = ["| 나눈 기준 | 구간 | 묶음 | 사건 / 날 | 5분 순수익(일별 평균) | 5분 승률 | 5분 수익(비용 전) |", "|---|---|---|---|---|---|---|"]
    for name, parts in splits:
        CELLS[scn].append("나눔: " + name)
        for which in ("TRAIN", "HOLDOUT"):
            for label, mask in parts:
                s = stats(o, mask & seg(o, which))
                if s["n"] == 0:
                    out.append("| %s | %s | %s | 0 | | | |" % (name, which, label))
                else:
                    out.append("| %s | %s | %s | %d / %d | %s | %.0f%% | %s |" % (name, which, label, s["n"], s["days"], pct(s["mean"]), 100 * s["win"], pct(s["gross5"])))
    return out


def count_table(sets, o, ctrl):
    """신호 수(묶은 뒤), 뒤가 모자라 뺀 수, 성적에 쓴 사건 수, 진입가 미관측(다음 분에 거래 없음) 수, 대조 짝 수 — 구간별."""
    out = ["| 구간 | 신호(15분 묶음 뒤) | 뒤 16분이 받은 구간 밖이라 뺌 | 성적에 쓴 사건 | 그중 진입가 미관측(다음 분에 거래 없음 — 격자 값으로 진입) | 대조 분과 짝지은 사건 |", "|---|---|---|---|---|---|"]
    for which in ("TRAIN", "HOLDOUT"):
        raw = sum(int(((e < CUT) if which == "TRAIN" else (e >= CUT)).sum()) for _k, e in sets)
        m = seg(o, which)
        out.append("| %s | %d | %d | %d | %d | %d |" % (which, raw, raw - int(m.sum()), int(m.sum()), int((~o["traded_entry"][m]).sum()), int(np.isfinite(ctrl[m]).sum())))
    return out + [""]


def verdict_block(title, s_train, s_hold):
    checks = passed(s_hold)
    ok = all(c[2] for c in checks)
    out = ["### %s — HOLDOUT 판정: **%s**" % (title, "합격" if ok else "불합격 (종료)"), "",
           "| 합격 기준 (HOLDOUT, 주 정의) | 값 | 채움 |", "|---|---|---|"]
    out += ["| %s | %s | %s |" % (a, b, "○" if c else "✗") for a, b, c in checks]
    out += ["", "TRAIN 참고: %d건 / %d일, 5분 순수익 일별 평균 %s (90%% 구간 %s ~ %s), 대조군 대비 %s." % (
        s_train["n"], s_train["days"], pct(s_train.get("mean")), pct(s_train.get("lo")), pct(s_train.get("hi")), pct(s_train.get("vs_ctrl"))), ""]
    return out, ok


# 시나리오 1
log("시나리오 1 표")
o1, cut1 = gather(S1["주 정의"], {"pos": lambda k, e: POS[k][e], "dir": lambda k, e: FIRST[k][e], "bask": lambda k, e: BASK2[k][e],
                                 "btc5": lambda k, e: C[BTC, e] / C[BTC, e - 5] - 1, "bad": lambda k, e: BAD[e], "val": lambda k, e: V[k, e]})
ctrl1 = np.full(len(o1["e"]), np.nan)
cmin1 = np.full(len(o1["e"]), -1, dtype=np.int64)
for k, ev in S1["주 정의"]:
    sel = o1["k"] == k
    lookup = dict(zip(ev.tolist(), S1_CTRL[k].tolist()))
    cm = np.array([lookup[int(x)] for x in o1["e"][sel].tolist()], dtype=np.int64)
    cmin1[sel] = cm
    ctrl1[sel] = control_g5(k, cm)
s1_tr, s1_ho = stats(o1, seg(o1, "TRAIN"), ctrl1), stats(o1, seg(o1, "HOLDOUT"), ctrl1)
blk, ok1 = verdict_block("시나리오 1 — 횡보 중 거래 증가", s1_tr, s1_ho)
R += ["## 시나리오 1 — 횡보 중 거래 증가", ""] + blk
R += ["변동만 커지는가 (5분 수익, 비용 전, 대조군과 짝이 있는 사건만):", "",
      "| 구간 | 사건: 부호 평균 | 사건: 절대값 평균 | 대조군: 부호 평균 | 대조군: 절대값 평균 |", "|---|---|---|---|---|"]
for which, s in (("TRAIN", s1_tr), ("HOLDOUT", s1_ho)):
    R.append("| %s | %s | %s | %s | %s |" % (which, pct(s.get("ev_signed_m"), 3), pct(s.get("ev_abs_m"), 3).lstrip("+"), pct(s.get("ctrl_signed"), 3), pct(s.get("ctrl_abs"), 3).lstrip("+")))
R += ["", "신호·진입·대조 수 (평균 비용 10bp + 한 칸: HOLDOUT %s):" % pct(s1_ho.get("cost"), 3).lstrip("+"), ""] + count_table(S1["주 정의"], o1, ctrl1)
R += [
      "### 시나리오 1 — 주 정의와 보조 정의 (판정에는 주 정의의 HOLDOUT 만 쓴다)", ""] + HEAD
R += variant_table("시나리오 1", S1, ["주 정의", "백분위 99", "백분위 99.9", "횡보 0.5%", "횡보 창 15분", "횡보 창 30분", "3분봉", "5분봉", "두 봉 연속", "점검 직후 제외"])
R += ["", "수익은 다음 1분봉 시가 진입 대비이고 왕복 비용(10bp + 호가 한 칸)을 뺀 일별 평균이다.", "",
      "### 시나리오 1 — 주 정의 사건을 나눠 본 것 (설명용)", ""]
R += split_table("시나리오 1", o1, [
    ("60분 범위 안 마감 위치", [("하단 1/3", o1["pos"] < 1 / 3), ("중단", (o1["pos"] >= 1 / 3) & (o1["pos"] < 2 / 3)), ("상단 1/3", o1["pos"] >= 2 / 3)]),
    ("신호봉 방향", [("내림", o1["dir"] < 0), ("제자리", o1["dir"] == 0), ("오름", o1["dir"] > 0)]),
    ("바스켓 거래대금", [("함께 늘었다(평소의 2배 이상)", o1["bask"]), ("이 종목만", ~o1["bask"])]),
    ("BTC 직전 5분", [("오름", o1["btc5"] > 0), ("내림 또는 제자리", ~(o1["btc5"] > 0))]),
    ("진입한 분의 거래", [("거래 있음(진입가 관측)", o1["traded_entry"]), ("거래 없음(격자 값으로 진입)", ~o1["traded_entry"])])])
R += [""]

# 시나리오 2
log("시나리오 2 표")
o2, cut2 = gather(S2["주 정의"])
ctrl2 = np.full(len(o2["e"]), np.nan)
cmin2 = np.full(len(o2["e"]), -1, dtype=np.int64)
info2 = np.full((len(o2["e"]), 5), np.nan)
fwd2 = np.full((len(o2["e"]), 9), np.nan)
mult2 = np.full(len(o2["e"]), np.nan)
near1 = np.zeros(len(o2["e"]), dtype=bool)
s1ev = {k: e for k, e in S1["주 정의"]}
for k, ev in S2["주 정의"]:
    sel = o2["k"] == k
    if not sel.any():
        continue
    es = o2["e"][sel]
    lookup = dict(zip(ev.tolist(), S2_CTRL[k].tolist()))
    cm = np.array([lookup[int(x)] for x in es.tolist()], dtype=np.int64)
    cmin2[sel] = cm
    ctrl2[sel] = control_g5(k, cm)
    rows = {int(r[0]): r for r in tab2[k]}
    info2[sel] = np.array([rows[int(x)] for x in es.tolist()])
    fwd2[sel] = peers_forward(k, es)
    pm = prev_mean(V[k], 1440)
    cs = np.concatenate(([0.0], np.cumsum(V[k])))
    with np.errstate(invalid="ignore", divide="ignore"):
        mult2[sel] = (cs[es + 1] - cs[es - 4]) / (5 * pm[es])
    s1k = s1ev.get(k, np.array([], dtype=np.int64))
    near1[sel] = [bool(len(s1k)) and bool(np.any((s1k <= x) & (s1k > x - COOL))) for x in es.tolist()]
s2_tr, s2_ho = stats(o2, seg(o2, "TRAIN"), ctrl2), stats(o2, seg(o2, "HOLDOUT"), ctrl2)
blk, ok2 = verdict_block("시나리오 2 — 뒤처진 알트", s2_tr, s2_ho)
R += ["## 시나리오 2 — 뒤처진 알트", ""] + blk
R += ["같은 시각의 비교군·BTC·가장 많이 오른 3종목 (진입 시각부터의 수익, 비용 전, 사건 평균):", "",
      "| 구간 | 대상 5 / 10 / 15분 | 비교군 중앙값 5 / 10 / 15분 | BTC 5 / 10 / 15분 | 가장 많이 오른 3종목 5 / 10 / 15분 |", "|---|---|---|---|---|"]
for which in ("TRAIN", "HOLDOUT"):
    m = seg(o2, which)
    if m.any():
        R.append("| %s | %s | %s | %s | %s |" % (which, " / ".join(pct(o2["g%d" % h][m].mean()) for h in (5, 10, 15)),
                                              " / ".join(pct(np.nanmean(fwd2[m, c])) for c in (0, 1, 2)), " / ".join(pct(np.nanmean(fwd2[m, c])) for c in (3, 4, 5)),
                                              " / ".join(pct(np.nanmean(fwd2[m, c])) for c in (6, 7, 8))))
R += ["", "격차가 누구 움직임으로 좁혀졌나 (진입 뒤 5분, 대상 +0.1% 이상 = 상승, 비교군 중앙값 −0.1% 이하 = 하락):", "",
      "| 구간 | 대상 상승 | 비교군 하락 | 둘 다 | 유지 |", "|---|---|---|---|---|"]
for which in ("TRAIN", "HOLDOUT"):
    m = seg(o2, which) & np.isfinite(fwd2[:, 0])
    if m.any():
        up, dn = o2["g5"][m] >= 0.001, fwd2[m, 0] <= -0.001
        R.append("| %s | %.0f%% | %.0f%% | %.0f%% | %.0f%% |" % (which, 100 * (up & ~dn).mean(), 100 * (~up & dn).mean(), 100 * (up & dn).mean(), 100 * (~up & ~dn).mean()))
R += ["", "변동만 커지는가 (5분 수익, 비용 전, 대조군과 짝이 있는 사건만):", "",
      "| 구간 | 사건: 부호 평균 | 사건: 절대값 평균 | 대조군: 부호 평균 | 대조군: 절대값 평균 |", "|---|---|---|---|---|"]
for which, s in (("TRAIN", s2_tr), ("HOLDOUT", s2_ho)):
    R.append("| %s | %s | %s | %s | %s |" % (which, pct(s.get("ev_signed_m"), 3), pct(s.get("ev_abs_m"), 3).lstrip("+"), pct(s.get("ctrl_signed"), 3), pct(s.get("ctrl_abs"), 3).lstrip("+")))
R += ["", "신호·진입·대조 수 (평균 비용 10bp + 한 칸: HOLDOUT %s):" % pct(s2_ho.get("cost"), 3).lstrip("+"), ""] + count_table(S2["주 정의"], o2, ctrl2)
R += [
      "### 시나리오 2 — 주 정의와 보조 정의 (판정에는 주 정의의 HOLDOUT 만 쓴다)", ""] + HEAD
R += variant_table("시나리오 2", S2, ["주 정의", "중앙값 0.3%", "중앙값 0.4%", "중앙값 0.6%", "돌아보기 3분", "돌아보기 10분", "대상 거래 1분 이하(착시 확인)"])
t1, t2 = (np.nanpercentile(mult2, 100 / 3), np.nanpercentile(mult2, 200 / 3)) if np.isfinite(mult2).any() else (0, 0)
R += ["", "### 시나리오 2 — 주 정의 사건을 나눠 본 것 (설명용)", ""]
R += split_table("시나리오 2", o2, [
    ("대상 거래대금 배수(직전 5분 ÷ 평소)", [("하위 1/3 (%.2f배 미만)" % t1, mult2 < t1), ("가운데", (mult2 >= t1) & (mult2 < t2)), ("상위 1/3 (%.2f배 이상)" % t2, mult2 >= t2)]),
    ("시나리오 1 과 겹침", [("앞 15분 안에 시나리오 1 사건도 있었다", near1), ("시나리오 2 만", ~near1)]),
    ("진입한 분의 거래", [("거래 있음(진입가 관측)", o2["traded_entry"]), ("거래 없음(격자 값으로 진입)", ~o2["traded_entry"])])])
n_both = int(near1.sum())
R += ["", "겹침 4분류(주 정의 사건 수, 전체 구간): 시나리오 1 만 %d건, 시나리오 2 만 %d건, 둘 다 %d건. 어느 쪽에도 안 잡힌 분은 사건이 아니라 세지 않았다." % (
    len(o1["e"]) - n_both, len(o2["e"]) - n_both, n_both), ""]

R += ["## 훑은 칸", "",
      "- 시나리오 1: 정의 %d개(주 정의 1 + 보조 %d) + 나눠 본 기준 %d개 = %d칸 (판정의 상한 16칸)." % (
          1 + sum(1 for c in CELLS["시나리오 1"] if not c.startswith("나눔") and c != "주 정의"), sum(1 for c in CELLS["시나리오 1"] if not c.startswith("나눔") and c != "주 정의"),
          sum(1 for c in CELLS["시나리오 1"] if c.startswith("나눔")), len(CELLS["시나리오 1"])),
      "- 시나리오 2: 정의 %d개(주 정의 1 + 보조 %d) + 나눠 본 기준 %d개 = %d칸 (판정의 상한 12칸)." % (
          1 + sum(1 for c in CELLS["시나리오 2"] if not c.startswith("나눔") and c != "주 정의"), sum(1 for c in CELLS["시나리오 2"] if not c.startswith("나눔") and c != "주 정의"),
          sum(1 for c in CELLS["시나리오 2"] if c.startswith("나눔")), len(CELLS["시나리오 2"])),
      "- 한 칸마다 TRAIN·HOLDOUT 두 줄과 청산 시점 다섯 개를 함께 냈다. 판정에 쓴 것은 시나리오마다 주 정의의 HOLDOUT 5분 한 칸이다.", ""]
(OUT / "report_body.md").write_text("\n".join(R), encoding="utf-8")
(OUT / "verdict.json").write_text(json.dumps({"s1": {"pass": ok1, "train": s1_tr, "holdout": s1_ho}, "s2": {"pass": ok2, "train": s2_tr, "holdout": s2_ho}},
                                             ensure_ascii=False, indent=1, default=float) + "\n", encoding="utf-8")

# ---------------------------------------------------------------- 사건 파일
COLS = ["시나리오", "종목", "신호 시각(UTC)", "구간", "진입가", "호가 한 칸", "비용", "1분", "3분", "5분", "10분", "15분", "한 봉 늦춘 5분", "진입 분 거래 있음",
        "점검 직후", "대조 시각(UTC)", "대조 5분", "비교군 수", "오른 비율", "비교군 중앙값", "대상 직전 5분", "비교군 중앙값 뒤 5분", "BTC 뒤 5분", "많이 오른 3종목 뒤 5분"]
with open(OUT / "events.csv.gz", "wb") as rawf:
    with gzip.GzipFile(filename="", mode="wb", fileobj=rawf, mtime=0) as gz:
        w = csv.writer(io.TextIOWrapper(gz, encoding="utf-8", newline="", write_through=True), lineterminator="\n")
        w.writerow(COLS)
        f6 = lambda v: "" if not np.isfinite(v) else "%.6f" % v
        for name, o, cmin, cg in (("1", o1, cmin1, ctrl1), ("2", o2, cmin2, ctrl2)):
            order = np.lexsort((o["k"], o["e"]))
            for i in order.tolist():
                k, e = int(o["k"][i]), int(o["e"][i])
                row = [name, COINS[k][4:], when(e), "TRAIN" if e < CUT else "HOLDOUT", "%.10g" % o["entry"][i], "%.10g" % o["tick"][i], f6(o["cost"][i])]
                row += [f6(o["g%d" % h][i]) for h in HZ] + [f6(o["late5"][i]), "1" if o["traded_entry"][i] else "0", "1" if BAD[e] else "0",
                                                           when(cmin[i]) if cmin[i] >= 0 else "", f6(cg[i])]
                if name == "2":
                    row += ["%d" % info2[i, 1], f6(info2[i, 2]), f6(info2[i, 3]), f6(info2[i, 4]), f6(fwd2[i, 0]), f6(fwd2[i, 3]), f6(fwd2[i, 6])]
                else:
                    row += [""] * 7
                w.writerow(row)
np.savez(OUT / "signals.npz", **{"s1_%s" % COINS[k][4:]: e for k, e in S1["주 정의"] if len(e)}, **{"s2_%s" % COINS[k][4:]: e for k, e in S2["주 정의"] if len(e)},
         **{"c1_%s" % COINS[k][4:]: S1_CTRL[k] for k, e in S1["주 정의"] if len(e)}, **{"c2_%s" % COINS[k][4:]: S2_CTRL[k] for k, e in S2["주 정의"] if len(e)})
log("끝 — 시나리오 1 %s, 시나리오 2 %s" % ("합격" if ok1 else "불합격", "합격" if ok2 else "불합격"))
