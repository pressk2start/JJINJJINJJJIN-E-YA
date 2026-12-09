# -*- coding: utf-8 -*-
"""'조용히 사 모으는 모습' 뒤에 무엇이 오나 — 업비트 체결 파일 1년치로 다시 보기 (사용자 지시 2026-12-09, 고문 12/09 ⑥ 의 후보를 다른 자료에 대어 본다).

고문이 12월 녹화분(10종목, 5일, 종목·날 13)에서 본 것: 24시간 동안 순매수가 많고 가격이 조용했던 때 뒤에는 급락이 드물고 6시간 뒤 올랐다.
같은 순매수라도 시끄러울 때는 반대였다. 급등은 내린 뒤에 시작됐고, 순매수가 많았던 쪽은 급락 전이었다.
여기서는 같은 정의를 1년치 체결(매수·매도 주도 구분이 있다)에 대어 그 모습이 다시 나오는지 본다. 호가는 없다.
탐색용이다. 통과 판정이 아니고, 여기서 나온 것을 돈에 바로 쓰지 않는다. 1년(2025-11-21 ~ 2026-11-20)의 가격은 이미 여러 번 본 구간이다.

[정함, 2026-12-09, 결과를 보기 전]
  종목·날: 그 달의 바스켓(앞 30일 거래대금 상위 30종목, 스테이블·금 연동 제외)에 든 종목의 그 달. 창과 문턱에는 그 앞 날들의 자료도 쓴다.
  판단 시점: 5분마다. 창은 [판단 시각 − W, 판단 시각), 사는 값 P 는 판단 시각 직전 분의 종가.
  순매수 비율 net = (매수 주도 금액 − 매도 주도 금액) ÷ 합. 움직인 폭 rng = (창 안 최고 − 최저) ÷ 최저.
  문턱: 날마다, 그 종목의 **앞 30일**(그날은 넣지 않는다) 5분 칸 값의 30번째·70번째 백분위. 앞 30일 가운데 값이 10일치(2,880칸)보다 적으면 그날은 뺀다.
  상태: 조용한 매집 = net ≥ 70번째 그리고 rng ≤ 30번째.  시끄러운 순매수 = net ≥ 70번째 그리고 rng ≥ 70번째.
        함께 적는 것: 순매수만(net ≥ 70번째), 조용함만(rng ≤ 30번째).
  창 W: 6·12·24시간(고문의 것)과 72시간(더함). 주는 24시간.
  그 뒤: 1·6·24시간 안에 +3% 오른 적(고가 ≥ 1.03 P), −3% 내린 적(저가 ≤ 0.97 P), 끝 가격 변화(종가 ÷ P − 1).
  셈: 칸 수와 종목·날 수를 함께 적는다. 끝 가격 변화는 '같은 날의 전체 평균과의 차이' 를 날마다 내어 그 평균과 1.96 × 표준오차를 적는다(같은 날의 시장 움직임을 뺀다).
      앞 절반(~ 2026-05-31)과 뒤 절반을 나눠 적는다.
  급등·급락 전(고문의 R11 등): 시작 = 직전 15분 저점 대비 +3%·+5%(급락은 반대, accum_1y.starts). 시작 15 ~ 19분 앞에서 끝나는 24시간 창의
      가격 위치((P − 최저) ÷ (최고 − 최저)), 순매수 비율, 받아냄(net < 0 인데 가격 변화 ≥ 0)의 비율을 급등 전·급락 전·평소로 적는다.
  훑는 칸: 상태 4 × 창 4 × 뒤 3 × (오름·내림·끝) = 144, 사건 전 3가지 × 폭 2.
[더 정함, 2026-12-09, 위 네 상태의 결과를 본 뒤 · 아래 두 상태의 결과를 보기 전]
  위 '조용한 매집' 은 먼저 때려서 사는 쪽(순매수)만 본다. 사용자가 말한 것은 지정가로 받아내며 모으는 쪽이기도 하다 — 팔자가 쏟아지는데 가격이 안 내리는 모습.
  그래서 두 상태를 더한다. 창·문턱·그 뒤·셈은 같다.
    조용히 받아냄 = net ≤ 30번째(순매도가 많다) 그리고 rng ≤ 30번째.
    받아내며 버팀 = net ≤ 30번째 그리고 창 동안의 가격 변화 ≥ 0.
  훑는 칸이 72 늘어난다.
[또 정함, 2026-12-09, 문턱 값을 뽑아 본 뒤 · 아래 두 상태의 결과를 보기 전]
  업비트의 24시간 순매수 비율은 중앙값이 −0.14 이고 0 보다 큰 때가 12% 뿐이다(먼저 때리는 쪽은 대체로 파는 쪽이다).
  그래서 '상위 30%' 의 문턱은 중앙값이 −0.09 이고, '조용한 매집' 으로 잡힌 때의 65% 는 실제로는 순매도다 — '평소보다 덜 팔렸다' 에 가깝다.
  진짜로 사는 쪽이 우세했던 때를 따로 본다. 창·그 뒤·셈은 같다.
    참 순매수·조용 = net > 0 그리고 rng ≤ 30번째.
    참 순매수 = net > 0.
  훑는 칸이 72 더 늘어난다.
사용: accum_ticks_1y.py fetch DATA [앞 날 수]          체결 파일 받기(DATA/uptrade/). 앞 날 수는 기본 33, 14일 창을 보려면 47
      accum_ticks_1y.py minute DATA OUT [앞 날 수]     종목마다 분 단위 매수·매도 주도 금액 → OUT/ticks_min.npz
      accum_ticks_1y.py run DATA OUT        → OUT/accum_ticks_1y.md"""
import datetime as dt
import hashlib
import io
import json
import math
import sys
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

UTC = dt.timezone.utc
START, SPLIT, END = "2025-11-21", "2026-06-01", "2026-11-21"
PEGGED = {"USDT", "USDC", "USD1", "USDS", "USDE", "PYUSD", "RLUSD", "USDG", "EURC", "JPYC", "DAI", "TUSD", "BUSD", "FDUSD", "USDP", "XAUT", "PAXG"}
UP = "https://crix-data.upbit.com"
BLK = 5
WINDOWS = (("6시간", 72), ("12시간", 144), ("24시간", 288), ("72시간", 864))      # 5분 칸 수
HORIZONS = (("1시간", 12), ("6시간", 72), ("24시간", 288))
STATES = (("조용한 매집", "net ≥ 70 · 폭 ≤ 30"), ("시끄러운 순매수", "net ≥ 70 · 폭 ≥ 70"), ("순매수만", "net ≥ 70"), ("조용함만", "폭 ≤ 30"),
          ("조용히 받아냄", "net ≤ 30 · 폭 ≤ 30"), ("받아내며 버팀", "net ≤ 30 · 가격 변화 ≥ 0"),
          ("참 순매수·조용", "net > 0 · 폭 ≤ 30"), ("참 순매수", "net > 0"))
TRAIL_DAYS, MIN_POINTS, MOVE = 30, 2880, 0.03
mi = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() // 60)
day_iso = lambda d: (dt.date(1970, 1, 1) + dt.timedelta(days=int(d))).isoformat()


def sample_days(bk, first=START, last=END):
    """→ {종목: 판단 시점으로 쓰는 날 번호(1970-01-01 부터)들의 집합}. 그 달 바스켓에 든 종목의 그 달, 연구 기간 안."""
    a, b = mi(first) // 1440, mi(last) // 1440
    out = {}
    for d in range(a, b):
        ym = day_iso(d)[:7]
        for m in bk.get(ym, ()):
            if m[4:] not in PEGGED:
                out.setdefault(m, set()).add(d)
    return out


def rolling_ext(a, n, largest=True):
    """끝이 i 인 길이 n 창의 최대(또는 최소). i < n − 1 은 nan. (van Herk 방식: 칸 안의 앞쪽·뒤쪽 누적 극값 둘로 낸다.)"""
    a = np.asarray(a, dtype=float)
    N = len(a)
    out = np.full(N, np.nan)
    if N < n:
        return out
    fill = -np.inf if largest else np.inf
    acc = np.maximum.accumulate if largest else np.minimum.accumulate
    pick = np.maximum if largest else np.minimum
    b = np.concatenate([np.where(np.isfinite(a), a, fill), np.full((-N) % n, fill)]).reshape(-1, n)
    pre = acc(b, axis=1).ravel()
    suf = acc(b[:, ::-1], axis=1)[:, ::-1].ravel()
    i = np.arange(n - 1, N)
    v = pick(suf[i - n + 1], pre[i])
    out[n - 1:] = np.where(np.isfinite(v), v, np.nan)
    return out


def trailing_quantiles(x, per_day, days, lo=30, hi=70):
    """칸 값 x(날마다 per_day 칸)에서, 날 d 의 문턱 = 앞 days 일(그날 제외) 값의 lo·hi 백분위. 값이 MIN_POINTS 보다 적으면 nan. → (칸마다 lo 문턱, hi 문턱)"""
    nd = len(x) // per_day
    q_lo, q_hi = np.full(len(x), np.nan), np.full(len(x), np.nan)
    for d in range(1, nd):
        seg = x[max(0, d - days) * per_day:d * per_day]
        seg = seg[np.isfinite(seg)]
        if len(seg) >= MIN_POINTS:
            a, b = np.percentile(seg, [lo, hi])
            q_lo[d * per_day:(d + 1) * per_day], q_hi[d * per_day:(d + 1) * per_day] = a, b
    return q_lo, q_hi


def coin_frame(C, H, L, buy, sell, valid):
    """분 배열(같은 길이, 0분 = 어느 UTC 날의 00:00) → 5분 칸 q(판단 시각 = 분 5q)마다의 지표와 그 뒤.
    → dict: net·rng·pos·ret[창], up·dn·end[뒤], 모두 길이 nb + 1."""
    nb = len(C) // BLK
    r = lambda a: np.asarray(a[:nb * BLK], dtype=float).reshape(nb, BLK)
    with np.errstate(all="ignore"):
        Hb, Lb, Cb = np.nanmax(r(H), axis=1), np.nanmin(r(L), axis=1), r(C)[:, -1]
    Bb, Sb, Vb = np.nan_to_num(r(buy)).sum(1), np.nan_to_num(r(sell)).sum(1), r(valid).sum(1)
    cum = lambda a: np.concatenate(([0.0], np.cumsum(a)))
    cB, cS, cV = cum(Bb), cum(Sb), cum(Vb)
    q = np.arange(nb + 1)
    P = np.concatenate(([np.nan], Cb))                                          # P[q] = 판단 시각 직전 분의 종가
    out = {"P": P}
    for wn, n in WINDOWS:
        a = np.maximum(q - n, 0)
        ok = (q >= n) & ((cV[q] - cV[a]) == n * BLK)                             # 창의 모든 분에 체결 파일이 있다
        tot = (cB[q] - cB[a]) + (cS[q] - cS[a])
        hi = np.concatenate(([np.nan], rolling_ext(Hb, n, True)))                # 끝이 칸 q − 1 인 창
        lo = np.concatenate(([np.nan], rolling_ext(Lb, n, False)))
        with np.errstate(all="ignore"):
            out[("net", wn)] = np.where(ok & (tot > 0), ((cB[q] - cB[a]) - (cS[q] - cS[a])) / tot, np.nan)
            out[("rng", wn)] = np.where(ok, (hi - lo) / lo, np.nan)
            out[("pos", wn)] = np.where(ok & (hi > lo), (P - lo) / (hi - lo), np.nan)
            out[("ret", wn)] = np.where(ok, P / np.concatenate((np.full(n, np.nan), P[:-n])) - 1, np.nan) if nb + 1 > n else np.full(nb + 1, np.nan)
    for hn, n in HORIZONS:
        fh, fl = np.full(nb + 1, np.nan), np.full(nb + 1, np.nan)
        if nb >= n:
            fh[:nb - n + 1], fl[:nb - n + 1] = rolling_ext(Hb, n, True)[n - 1:], rolling_ext(Lb, n, False)[n - 1:]     # 칸 q … q + n − 1
        end = np.full(nb + 1, np.nan)
        end[:nb - n + 1] = Cb[n - 1:]
        with np.errstate(all="ignore"):
            out[("up", hn)] = np.where(np.isfinite(fh) & np.isfinite(P), fh >= (1 + MOVE) * P, np.nan)
            out[("dn", hn)] = np.where(np.isfinite(fl) & np.isfinite(P), fl <= (1 - MOVE) * P, np.nan)
            out[("end", hn)] = end / P - 1
    return out


def states(fr, wn, per_day):
    """→ {상태 이름: 칸마다 참·거짓}, 문턱이 없는 칸은 모두 거짓. 그리고 쓸 수 있는 칸(문턱과 지표가 다 있음)."""
    net, rng, ret = fr[("net", wn)], fr[("rng", wn)], fr[("ret", wn)]
    n_lo, n_hi = trailing_quantiles(net[:-1], per_day, TRAIL_DAYS)
    r_lo, r_hi = trailing_quantiles(rng[:-1], per_day, TRAIL_DAYS)
    pad = lambda a: np.concatenate((a, [np.nan]))
    n_lo, n_hi, r_lo, r_hi = pad(n_lo), pad(n_hi), pad(r_lo), pad(r_hi)
    ok = np.isfinite(net) & np.isfinite(rng) & np.isfinite(n_hi) & np.isfinite(r_lo)
    with np.errstate(invalid="ignore"):
        buy, quiet, loud = ok & (net >= n_hi), ok & (rng <= r_lo), ok & (rng >= r_hi)
        sold = ok & (net <= n_lo)
        held = sold & np.isfinite(ret) & (ret >= 0)
        real = ok & (net > 0)
    return {"조용한 매집": buy & quiet, "시끄러운 순매수": buy & loud, "순매수만": buy, "조용함만": quiet, "조용히 받아냄": sold & quiet, "받아내며 버팀": held,
            "참 순매수·조용": real & quiet, "참 순매수": real}, ok


# ---------------------------------------------------------------- 받기와 분 단위로 줄이기
def _get(url, tries=6):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research-fetch/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return None
        except Exception:
            pass
        time.sleep(1.0 + 2 * k)
    raise RuntimeError("받기 실패 " + url)


def needed_days(bk, listing, back=33):
    """판단에 쓰는 날 + 그 앞 back 일(창과 문턱 30일. 72시간 창이면 33, 14일 창이면 47) + 뒤 1일. 상장 전은 뺀다."""
    out = {}
    for m, ds in sample_days(bk).items():
        first = mi(listing.get(m) or "2000-01-01") // 1440
        need = set()
        for d in ds:
            need.update(range(d - back, d + 2))
        out[m] = sorted(x for x in need if x >= first and x < mi(END) // 1440 + 1)
    return out


def step_fetch(DATA, back=33):
    bk = json.loads((DATA / "baskets.json").read_text(encoding="utf-8"))
    listing = json.loads((DATA / "listing.json").read_text(encoding="utf-8"))
    (DATA / "uptrade").mkdir(exist_ok=True)
    jobs = [(m, day_iso(d).replace("-", "")) for m, ds in needed_days(bk, listing, back).items() for d in ds]
    jobs = [j for j in jobs if not (DATA / "uptrade" / ("%s_%s.zip" % j)).exists()]
    print("받을 파일 %d개" % len(jobs), flush=True)
    cnt = {"ok": 0, "none": 0, "bad": 0}

    def one(job):
        m, ymd = job
        key = "trade/%s/daily/%s/%s_trade_%s.zip" % (m, ymd[:4], m, ymd)
        body = _get("%s/%s" % (UP, key))
        if body is None:
            return "none"
        ck = _get("%s/%s.checksum" % (UP, key))
        if ck is not None and hashlib.sha256(body).hexdigest() != ck.decode().split()[0].strip().lower():
            return "bad"
        path = DATA / "uptrade" / ("%s_%s.zip" % (m, ymd))
        tmp = path.with_suffix(".part")
        tmp.write_bytes(body)
        tmp.rename(path)
        return "ok"

    with ThreadPoolExecutor(16) as ex:
        for n, r in enumerate(ex.map(one, jobs)):
            cnt[r] += 1
            if n % 500 == 0:
                print("  %d / %d %s" % (n, len(jobs), cnt), flush=True)
    print("끝", cnt, flush=True)


def _minute_job(job):
    import pandas as pd
    path, day0 = job
    try:
        with zipfile.ZipFile(path) as zz:
            df = pd.read_csv(io.BytesIO(zz.read(zz.namelist()[0])), usecols=["timestamp", "volume", "price", "ask_bid"])
    except Exception:
        return None
    mn = (df["timestamp"].to_numpy().astype(np.int64) // 60000 - day0 * 1440)
    ok = (mn >= 0) & (mn < 1440)
    val = (df["volume"].to_numpy() * df["price"].to_numpy())[ok]
    bid = (df["ask_bid"].to_numpy() == "BID")[ok]
    return (np.bincount(mn[ok], weights=val * bid, minlength=1440).astype(np.float32), np.bincount(mn[ok], weights=val * ~bid, minlength=1440).astype(np.float32))


def step_minute(DATA, OUT, back=33):
    from multiprocessing import Pool
    bk = json.loads((DATA / "baskets.json").read_text(encoding="utf-8"))
    listing = json.loads((DATA / "listing.json").read_text(encoding="utf-8"))
    need = needed_days(bk, listing, back)
    coins = sorted(need)
    d0, d1 = min(min(v) for v in need.values()), max(max(v) for v in need.values()) + 1
    nd = d1 - d0
    buy = np.zeros((len(coins), nd * 1440), dtype=np.float32)
    sell = np.zeros((len(coins), nd * 1440), dtype=np.float32)
    have = np.zeros((len(coins), nd), dtype=bool)
    jobs, where = [], []
    for k, m in enumerate(coins):
        for d in need[m]:
            p = DATA / "uptrade" / ("%s_%s.zip" % (m, day_iso(d).replace("-", "")))
            if p.exists():
                jobs.append((str(p), d))
                where.append((k, d - d0))
    print("읽을 파일 %d개" % len(jobs), flush=True)
    with Pool(4) as pool:
        for n, ((k, dd), res) in enumerate(zip(where, pool.imap(_minute_job, jobs, chunksize=32))):
            if res is not None:
                buy[k, dd * 1440:(dd + 1) * 1440], sell[k, dd * 1440:(dd + 1) * 1440] = res
                have[k, dd] = True
            if n % 2000 == 0:
                print("  %d / %d" % (n, len(jobs)), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez(OUT / "ticks_min.npz", buy=buy, sell=sell, have=have, coins=np.array(coins), day0=d0)
    print("종목 %d, 날 %d, 파일이 있는 종목·날 %d" % (len(coins), nd, int(have.sum())))


# ---------------------------------------------------------------- 분석
def pct(v, d=2):
    return "-" if v is None or not np.isfinite(v) else ("%+." + str(d) + "f%%") % (100 * v)


def step_run(DATA, OUT):
    sys.path.insert(0, str(Path(__file__).parent))
    from accum_1y import starts
    z, u = np.load(OUT / "ticks_min.npz"), np.load(DATA / "grid_up.npz")
    coins, d0 = [str(c) for c in z["coins"]], int(z["day0"])
    BUY, SELL, HAVE = z["buy"], z["sell"], z["have"]
    ucoins, T0 = [str(c) for c in u["coins"]], int(u["t0"])
    UC, UH, UL, UTR = u["C"], u["H"], u["L"], u["TR"]
    bk = json.loads((DATA / "baskets.json").read_text(encoding="utf-8"))
    samp = sample_days(bk)
    off = d0 * 1440 - T0                                                         # 체결 배열의 0분 = 가격 격자의 off 분
    assert off >= 0 and off % 1440 == 0
    nmin = min(BUY.shape[1], UC.shape[1] - off)
    per_day = 1440 // BLK
    split_q = (mi(SPLIT) - d0 * 1440) // BLK
    # 모으는 것: 상태·창·뒤마다 (칸 수, 종목·날 집합, 오름 합, 내림 합, 끝 합), 날마다의 끝 평균
    keys = [(s, w, h) for s, _ in STATES + (("전체", ""),) for w, _n in WINDOWS for h, _hn in HORIZONS]
    AGG = {(k, half): [0, set(), 0.0, 0.0, 0.0] for k in keys for half in (0, 1)}
    DAY = {(s, w, h): {} for s, _ in STATES for w, _n in WINDOWS for h, _hn in HORIZONS}      # 날 → [상태 끝 합, 수, 전체 끝 합, 수]
    EV = {(x, up, half): [] for x in (0.03, 0.05) for up in (True, False) for half in (0, 1)}   # (pos, net, 받아냄)
    BASE = {half: [0, 0.0, 0.0, 0] for half in (0, 1)}                                          # 평소: 칸 수, pos 합, net 합, 받아냄 수
    for k, m in enumerate(coins):
        ku = ucoins.index(m)
        C, H, L = UC[ku, off:off + nmin], UH[ku, off:off + nmin], UL[ku, off:off + nmin]
        valid = np.repeat(HAVE[k], 1440)[:nmin]
        fr = coin_frame(C, H, L, BUY[k, :nmin], SELL[k, :nmin], valid)
        nb = nmin // BLK
        qday = (np.arange(nb + 1) * BLK) // 1440 + d0
        in_s = np.isin(qday, np.fromiter(samp.get(m, ()), dtype=np.int64))
        half = (np.arange(nb + 1) >= split_q).astype(int)
        for wn, _n in WINDOWS:
            st, ok = states(fr, wn, per_day)
            st["전체"] = ok
            for hn, _hn in HORIZONS:
                up, dn, end = fr[("up", hn)], fr[("dn", hn)], fr[("end", hn)]
                good = in_s & ok & np.isfinite(end) & np.isfinite(up)
                for sname, mask in st.items():
                    for hf in (0, 1):
                        mm = good & mask & (half == hf)
                        if not mm.any():
                            continue
                        a = AGG[((sname, wn, hn), hf)]
                        a[0] += int(mm.sum()); a[1].update((k, int(d)) for d in np.unique(qday[mm]))
                        a[2] += float(up[mm].sum()); a[3] += float(dn[mm].sum()); a[4] += float(end[mm].sum())
                for sname, _ in STATES:
                    mm = good & st[sname]
                    if mm.any():
                        dd = DAY[(sname, wn, hn)]
                        for d in np.unique(qday[mm]):
                            x = dd.setdefault(int(d), [0.0, 0, 0.0, 0])
                            sel = mm & (qday == d)
                            x[0] += float(end[sel].sum()); x[1] += int(sel.sum())
                allm = good
                for d in np.unique(qday[allm]):
                    sel = allm & (qday == d)
                    s_, n_ = float(end[sel].sum()), int(sel.sum())
                    for sname, _ in STATES:
                        x = DAY[(sname, wn, hn)].setdefault(int(d), [0.0, 0, 0.0, 0])
                        x[2] += s_; x[3] += n_
        # 급등·급락 전(24시간 창, 시작 15 ~ 19분 앞에서 끝남)
        pos, net, ret = fr[("pos", "24시간")], fr[("net", "24시간")], fr[("ret", "24시간")]
        okb = in_s & np.isfinite(pos) & np.isfinite(net) & np.isfinite(ret)
        for hf in (0, 1):
            mm = okb & (half == hf)
            b = BASE[hf]
            b[0] += int(mm.sum()); b[1] += float(pos[mm].sum()); b[2] += float(net[mm].sum()); b[3] += int(((net[mm] < 0) & (ret[mm] >= 0)).sum())
        tr = UTR[ku, off:off + nmin]
        for x in (0.03, 0.05):
            for up in (True, False):
                for t in starts(C, tr, x, up):
                    qe = (t - 15) // BLK
                    if 0 <= qe <= nb and okb[qe]:
                        EV[(x, up, int(half[qe]))].append((pos[qe], net[qe], float(net[qe] < 0 and ret[qe] >= 0)))
        if k % 20 == 0:
            print("  종목 %d / %d" % (k + 1, len(coins)), flush=True)
    md = ["## '조용히 사 모으는 모습' 뒤 — 업비트 체결 1년치 (2026-12-09, 탐색용)", "",
          "호가는 없고 체결(매수·매도 주도 구분)과 1분봉이다. 정의는 고문 12/09 ⑥ 의 것을 옮겼고, 문턱만 '그 종목의 앞 30일' 로 정해 결과를 보기 전에 `accum_ticks_1y.py` 머리에 적었다.",
          "칸은 5분마다의 판단 시점이다. 칸이 많아도 따로 선 표본은 종목·날 수만큼이다.", ""]
    for wn, _n in WINDOWS:
        md += ["### 창 %s" % wn, "", "| 상태 | 반 | 칸 | 종목·날 | 뒤 1시간: +3% / −3% / 끝 | 뒤 6시간 | 뒤 24시간 |", "|---|---|---|---|---|---|---|"]
        for sname, _d in (("전체", ""),) + STATES:
            for hf, hname in ((0, "앞"), (1, "뒤")):
                cells = []
                a0 = AGG[((sname, wn, "6시간"), hf)]
                for hn, _hn in HORIZONS:
                    a = AGG[((sname, wn, hn), hf)]
                    cells.append("%.1f%% / %.1f%% / %s" % (100 * a[2] / a[0], 100 * a[3] / a[0], pct(a[4] / a[0])) if a[0] else "-")
                md.append("| %s | %s | %s | %s | %s |" % (sname, hname, format(a0[0], ","), format(len(a0[1]), ","), " | ".join(cells)))
        md.append("")
    md += ["### 끝 가격 변화가 같은 날의 전체 평균과 얼마나 다른가 (날마다 낸 차이의 평균 ± 1.96 × 표준오차, 날 수)", "",
           "| 상태 | 창 | 뒤 1시간 | 뒤 6시간 | 뒤 24시간 |", "|---|---|---|---|---|"]
    for sname, _d in STATES:
        for wn, _n in WINDOWS:
            cells = []
            for hn, _hn in HORIZONS:
                v = np.array([x[0] / x[1] - x[2] / x[3] for x in DAY[(sname, wn, hn)].values() if x[1] >= 12 and x[3] > 0])
                cells.append("%s ± %.2f%%p (%d일)" % (pct(v.mean()), 100 * 1.96 * v.std(ddof=1) / math.sqrt(len(v)), len(v)) if len(v) >= 10 else "-")
            md.append("| %s | %s | %s |" % (sname, wn, " | ".join(cells)))
    md += ["", "### 급등·급락이 시작되기 전 24시간 (시작 15 ~ 19분 앞까지)", "",
           "가격 위치 = 24시간 범위에서 어디쯤인가(0 = 맨 아래, 1 = 맨 위). 받아냄 = 순매도인데 가격은 안 내린 경우의 비율. 칸은 앞 절반 / 뒤 절반.", "",
           "| | 건수 | 가격 위치 | 순매수 비율 | 받아냄 |", "|---|---|---|---|---|"]
    row = lambda name, e0, e1: "| %s | %d / %d | %.2f / %.2f | %+.3f / %+.3f | %.0f%% / %.0f%% |" % (
        name, len(e0), len(e1), np.mean([x[0] for x in e0]), np.mean([x[0] for x in e1]), np.mean([x[1] for x in e0]), np.mean([x[1] for x in e1]),
        100 * np.mean([x[2] for x in e0]), 100 * np.mean([x[2] for x in e1]))
    for x in (0.03, 0.05):
        md.append(row("+%d%% 급등 전" % round(100 * x), EV[(x, True, 0)], EV[(x, True, 1)]))
        md.append(row("−%d%% 급락 전" % round(100 * x), EV[(x, False, 0)], EV[(x, False, 1)]))
    b0, b1 = BASE[0], BASE[1]
    md.append("| 평소(모든 칸) | %s / %s | %.2f / %.2f | %+.3f / %+.3f | %.0f%% / %.0f%% |" % (
        format(b0[0], ","), format(b1[0], ","), b0[1] / b0[0], b1[1] / b1[0], b0[2] / b0[0], b1[2] / b1[0], 100 * b0[3] / b0[0], 100 * b1[3] / b1[0]))
    md.append("")
    (OUT / "accum_ticks_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    step, DATA = sys.argv[1], Path(sys.argv[2])
    if step == "fetch":
        step_fetch(DATA, int(sys.argv[3]) if len(sys.argv) > 3 else 33)
    elif step == "minute":
        step_minute(DATA, Path(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 33)
    else:
        step_run(DATA, Path(sys.argv[3]))
