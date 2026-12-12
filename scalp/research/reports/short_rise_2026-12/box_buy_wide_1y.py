# -*- coding: utf-8 -*-
"""박스 + 매수 우위 사건 뒤 — 31위 밖(31 ~ 100위 · 그 밖), 고문 판정 2026-12-11 ⑧ B-3. [탐색]

box_buy_event_1y.py(상위 30)와 같은 사건 정의·같은 표를 31위 밖 무리에서 낸다. 31위 밖은 체결 파일이 없어 새로 받는다.
여기서 나온 것을 돈에 바로 쓰지 않는다. **지금 거래되는 종목만 본 값이다(살아남은 종목).**

[정함 — 계산 전에 적는다]
  · 무리: wide_1y.prepare 의 무리 1(31 ~ 100위)과 2(그 밖). 판단 칸·박스·평소는 box_buy_event_1y 와 같다(1시간봉).
  · 받을 체결 파일(종목·날) = 무리 1·2 의 박스 칸(창 3·7일)마다
      창의 날 + 뒤 72시간의 날 + 앞 30일(B2 문턱과 견줄 칸의 중앙값을 내는 같은 길이 창들의 날).
    고문 판정은 '박스 창의 날과 사건 뒤 72시간' 이다. B2 문턱(앞 30일 같은 길이 창의 70번째)과 견줄 칸(그 종목 중앙값)을 정의대로 내려면 앞 30일이 있어야 해서 더했다.
    1시간봉 거래대금이 0 인 날과 이미 받은 날(상위 30 의 rf/data/uptrade)은 뺀다. 받은 파일은 공식 sha256 checksum 과 맞춘다.
  · 받기 전 셈(2026-12-11): 종목 270(목록 272), 파일 76,665개. 표본 300개(16갈래)를 받아 잰 값: 파일당 0.082초 · 평균 52KB
    → 받기 약 1시간 45분 · 약 4GB. 고문의 어림(약 34,000개 · 6GB)보다 개수는 많고 크기는 작다.
  · 그 뒤 값은 체결 파일에서 만든 분 고가·저가로 본다(1시간 안 순서도 이것으로). 체결이 없는 분은 값이 없는 분으로 두고 건너뛴다.
    뒤 72시간의 날 파일이 다 있어야 사건을 센다(가격이 있는지만 본다). 168시간(참고)은 72시간 뒤를 1시간봉 고가·저가로 잇는다.
[받은 뒤 적음, 2026-12-11 — 정의는 그대로]
  · 받음: 76,002개(표본 298 + 본 받기 75,704, 5,606초 = 약 1시간 33분, 3.1GB), sha256 어긋남 0. 업비트에 파일이 없던 것 663개 — 세 종목뿐이다
    (KRW-CLEAR 398 / 398, KRW-DATA 144 / 258, KRW-MANTRA 121 / 249). 그 날들의 칸은 B1·B2 · 뒤 72시간이 없는 칸으로 빠진다.
  · 분 단위로 줄인 것: 종목·날 88,704개(목록 89,367 − 없는 663), 읽지 못한 것 0. 체결로 만든 분 고가·저가는 1시간봉의 고가·저가와,
    시간마다 금액은 1시간봉 거래대금과 시험한 8종목 64,936시간에서 모두 같았다.
사용: box_buy_wide_1y.py need DATA HDIR OUT   → OUT/need_wide.json (받을 종목·날)
      box_buy_wide_1y.py fetch DATA OUT       → DATA/uptrade_wide/<종목>_<YYYYMMDD>.zip"""
import datetime as dt
import glob
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from accum_ticks_1y import UP, _get  # noqa: E402
from box_money_hour_1y import hour_box_q3  # noqa: E402
from wide_1y import A, hour, prepare  # noqa: E402

WINDOWS = (72, 168)
TOL_MIN = 1e-6                                             # 분 고가·저가는 float32 로 줄여 둔 값이라(오차 6e-8 쯤) 문턱 비교의 여유를 그보다 크게 둔다(2026-12-12 고침)
AFTER_H = 72
HIST_H = 720
THREADS = 16


def day_tag(coin, d):
    return "%s_%s" % (coin, (dt.date(1970, 1, 1) + dt.timedelta(int(d))).strftime("%Y%m%d"))


def cell_days(a, w, after=AFTER_H, hist=HIST_H):
    """판단 시각 a(1970 부터 시간) · 창 w 시간 → 받을 날 번호들(창 + 뒤 after 시간 + 앞 hist 시간의 창들)."""
    return set(range((a - w - hist) // 24, (a - 1) // 24 + 1)) | set(range(a // 24, (a + after - 1) // 24 + 1))


def step_need(DATA, HDIR, OUT):
    d = prepare(HDIR)
    names, H, L, C, cumC, cumV, t, G = (d[k] for k in ("names", "H", "L", "C", "cumC", "cumV", "t", "G"))
    h0, nh = hour(A), H.shape[1]
    have = set(os.path.basename(p)[:-4] for p in glob.glob(str(DATA / "uptrade" / "*.zip")))
    hd = (h0 + np.arange(nh)) // 24
    need = {}
    for w in WINDOWS:
        box = hour_box_q3(H, L, C, cumC, cumV, t, w)[0]
        for i in range(len(names)):
            js = np.flatnonzero(((G[i] == 1) | (G[i] == 2)) & box[i])
            if len(js):
                s = need.setdefault(names[i], set())
                for j in js:
                    s |= cell_days(h0 + int(t[j]), w)
    out, out_all, n = {}, {}, 0
    for c, s in sorted(need.items()):
        i = names.index(c)
        dv = {}
        for k in np.flatnonzero(np.nan_to_num(np.diff(cumV[i])) > 0):
            dv[int(hd[k])] = True
        keep_all = sorted(x for x in s if dv.get(x))
        keep = [x for x in keep_all if day_tag(c, x) not in have]
        if keep_all:
            out_all[c] = keep_all
        if keep:
            out[c] = keep
            n += len(keep)
    (OUT / "need_wide.json").write_text(json.dumps(out))                      # 받을 것
    (OUT / "need_wide_all.json").write_text(json.dumps(out_all))              # 읽을 것(이미 있는 상위 30 의 파일 포함)
    print("종목 %d, 받을 파일 %d, 읽을 종목·날 %d" % (len(out), n, sum(len(v) for v in out_all.values())), flush=True)


def step_fetch(DATA, OUT, need_name="need_wide.json", dest_name="uptrade_wide"):
    need = json.loads((OUT / need_name).read_text())
    dest = DATA / dest_name
    dest.mkdir(exist_ok=True)
    jobs = [(c, day_tag(c, x)[len(c) + 1:]) for c, xs in need.items() for x in xs]
    jobs = [j for j in jobs if not (dest / ("%s_%s.zip" % j)).exists()]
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
        path = dest / ("%s_%s.zip" % (m, ymd))
        tmp = path.with_suffix(".part")
        tmp.write_bytes(body)
        tmp.rename(path)
        return "ok"

    t0 = time.time()
    with ThreadPoolExecutor(THREADS) as ex:
        for n, r in enumerate(ex.map(one, jobs)):
            cnt[r] += 1
            if n % 2000 == 0:
                print("  %d / %d %s %.0f초" % (n, len(jobs), cnt, time.time() - t0), flush=True)
    print("끝", cnt, "%.0f초" % (time.time() - t0), flush=True)


def minute_file(job):
    """(경로, 날 번호) → (시간마다 매수 주도 금액 24, 매도 주도 금액 24, 분 고가 1440, 분 저가 1440). 읽지 못하면 None. 체결 없는 분은 nan."""
    from tick_audit_1y import read_cols
    import zipfile
    path, day = job
    try:
        with zipfile.ZipFile(path) as zz:
            _, ts, vol, price, side = read_cols(zz.read(zz.namelist()[0]))
    except Exception:
        return None
    mn = ts // 60000 - day * 1440
    ok = (mn >= 0) & (mn < 1440)
    mn, val, price, bid = mn[ok], (vol * price)[ok], price[ok], (side == "BID")[ok]
    hb = np.bincount(mn // 60, weights=val * bid, minlength=24)
    hs = np.bincount(mn // 60, weights=val * ~bid, minlength=24)
    mh, ml = np.full(1440, -np.inf), np.full(1440, np.inf)
    np.maximum.at(mh, mn, price)
    np.minimum.at(ml, mn, price)
    mh[~np.isfinite(mh)], ml[~np.isfinite(ml)] = np.nan, np.nan
    return hb, hs, mh.astype(np.float32), ml.astype(np.float32)


def step_minute(DATA, OUT):
    """받을 목록(need_wide_all.json)의 종목·날을 새로 받은 것(uptrade_wide)과 상위 30 의 것(uptrade)에서 읽어 OUT/wide_ticks.npz 로."""
    from multiprocessing import Pool
    need = json.loads((OUT / "need_wide_all.json").read_text())
    coins = sorted(need)
    jobs, keys = [], []
    for ci, c in enumerate(coins):
        for x in need[c]:
            tag = day_tag(c, x)
            p = DATA / "uptrade_wide" / (tag + ".zip")
            if not p.exists():
                p = DATA / "uptrade" / (tag + ".zip")
            if p.exists():
                jobs.append((str(p), int(x)))
                keys.append((ci, int(x)))
    print("읽을 파일 %d개 (목록 %d)" % (len(jobs), sum(len(v) for v in need.values())), flush=True)
    n = len(jobs)
    hb, hs = np.zeros((n, 24)), np.zeros((n, 24))
    mh, ml = np.full((n, 1440), np.nan, dtype=np.float32), np.full((n, 1440), np.nan, dtype=np.float32)
    good = np.zeros(n, dtype=bool)
    with Pool(4) as pool:
        for k, r in enumerate(pool.imap(minute_file, jobs, chunksize=32)):
            if r is not None:
                hb[k], hs[k], mh[k], ml[k] = r
                good[k] = True
            if k % 5000 == 0:
                print("  %d / %d" % (k, n), flush=True)
    ci = np.array([k[0] for k in keys], dtype=np.int32)[good]
    dd = np.array([k[1] for k in keys], dtype=np.int32)[good]
    np.savez(OUT / "wide_ticks.npz", coins=np.array(coins), ci=ci, day=dd, hb=hb[good], hs=hs[good], mh=mh[good], ml=ml[good])
    print("끝: 읽음 %d, 못 읽음 %d" % (int(good.sum()), int((~good).sum())), flush=True)


def coin_ticks(z, rows, h0, nh):
    """wide_ticks 의 한 종목 줄들 → (시간마다 매수 주도, 매도 주도, 파일 있음)과 {날: 줄 번호}."""
    hb, hs, hv = np.zeros(nh), np.zeros(nh), np.zeros(nh, dtype=bool)
    at = {}
    for r in rows:
        dday = int(z["day"][r])
        a = dday * 24 - h0
        at[dday] = r
        if 0 <= a and a + 24 <= nh:
            hb[a:a + 24], hs[a:a + 24], hv[a:a + 24] = z["hb"][r], z["hs"][r], True
    return hb, hs, hv, at


def minute_slice(MH, ML, at, a, hours):
    """판단 시각 a(1970 부터 시간)부터 hours 시간의 분 고가·저가. 그 사이 날 파일이 하나라도 없으면 None."""
    d0, d1 = a // 24, (a + hours - 1) // 24
    if any(d not in at for d in range(d0, d1 + 1)):
        return None
    hi = np.concatenate([MH[at[d]] for d in range(d0, d1 + 1)]).astype(float)
    lo = np.concatenate([ML[at[d]] for d in range(d0, d1 + 1)]).astype(float)
    off = (a % 24) * 60
    return hi[off:off + hours * 60], lo[off:off + hours * 60]


def step_run(DATA, HDIR, OUT):
    from box_buy_event_1y import (KEYS, MAIN_H, SPACE, SURGE, TOL, outcome, space_events, window_flow, write)
    d = prepare(HDIR)
    names, H, L, C, cumC, cumV, t, day, G, P = (d[k] for k in ("names", "H", "L", "C", "cumC", "cumV", "t", "day", "G", "P"))
    h0, nh = hour(A), H.shape[1]
    zf = np.load(OUT / "wide_ticks.npz")
    z = {k: zf[k] for k in ("ci", "day", "hb", "hs")}
    MH, ML = zf["mh"], zf["ml"]
    zcoins = [str(c) for c in zf["coins"]]
    by = {}
    for r, ci in enumerate(z["ci"]):
        by.setdefault(zcoins[ci], []).append(r)
    ticks = {c: coin_ticks(z, rows, h0, nh) for c, rows in by.items()}
    print("  체결 있는 종목 %d" % len(ticks), flush=True)
    GN = {1: "31 ~ 100위", 2: "그 밖"}
    md_rows = {}
    for wn, w in (("3일", 72), ("7일", 168)):
        box_all, q3_all, val_all = hour_box_q3(H, L, C, cumC, cumV, t, w)
        for g in (1, 2):
            rows = {k: [] for k in KEYS}
            cov = {"cells": 0, "box": 0, "box_tick": 0, "no_after": 0, "ev": 0}
            surge, base_on = [], {"box": 0, "b1": 0, "b2": 0, "b1_72": 0, "b2_72": 0, "n": 0}
            for i in np.flatnonzero((G == g).any(axis=1)):
                c = names[i]
                base = G[i] == g
                box, q3, val = box_all[i], q3_all[i], val_all[i]
                if c in ticks:
                    hb, hs, hv, at = ticks[c]
                    Bt, nrt, hi, me = window_flow(hb, hs, hv, t, w)
                else:
                    at = {}
                    Bt = nrt = hi = me = np.full(len(t), np.nan)
                with np.errstate(all="ignore"):
                    q1 = Bt / (val / q3)
                tick = np.isfinite(q1) & np.isfinite(nrt)
                with np.errstate(invalid="ignore"):
                    masks = {"all": base, "box": base & box, "ctrl": base & box & tick & (q1 < 0.5) & np.isfinite(me) & (nrt <= me),
                             "b1": base & box & tick & (q1 >= 1.0), "b2": base & box & tick & np.isfinite(hi) & (nrt >= hi)}
                cov["cells"] += int(base.sum())
                cov["box"] += int(masks["box"].sum())
                cov["box_tick"] += int((masks["box"] & tick).sum())
                for key, m in masks.items():
                    for j in np.flatnonzero(space_events(m)):
                        a, tj, p = h0 + int(t[j]), int(t[j]), float(P[i, j])
                        oh = outcome(H[i], L[i], p, tj, horizons=MAIN_H + (168,), C=C[i], minfrac=0.0, per_hour=1)
                        if oh[72] is None:
                            continue
                        cov["ev"] += 1
                        if key == "all":
                            o = oh                                   # 무리 전체: 1시간봉(걸린 시간·먼저 닿음은 시간 단위, 같은 시간이면 '같이')
                        else:
                            sl = minute_slice(MH, ML, at, a, 72)
                            if sl is None:
                                cov["no_after"] += 1
                                continue
                            o = outcome(sl[0], sl[1], p, 0, horizons=MAIN_H, minfrac=0.0, tol=TOL_MIN)
                            if o[72] is None:
                                cov["no_after"] += 1
                                continue
                            for hh in MAIN_H:
                                if o[hh] is not None and oh[hh] is not None:
                                    o[hh]["end"] = oh[hh]["end"]
                            o[168] = oh[168]
                        rows[key].append((c, int(day[j]), o))
                # 거꾸로 보기(1시간봉 — 72시간 안 최대 상승은 1분봉과 같다)
                up72 = np.full(len(t), np.nan)
                for j in np.flatnonzero(base):
                    oh = outcome(H[i], L[i], float(P[i, j]), int(t[j]), horizons=(72,), minfrac=0.0, per_hour=1)
                    if oh[72] is not None:
                        up72[j] = oh[72]["up"]
                have = base & np.isfinite(up72)
                cb1, cb2 = (np.concatenate(([0], np.cumsum(masks[k]))) for k in ("b1", "b2"))
                jj = np.arange(len(t))
                lo = np.maximum(jj - SPACE, 0)
                b1_72, b2_72 = (cb1[jj + 1] - cb1[lo]) > 0, (cb2[jj + 1] - cb2[lo]) > 0
                base_on["n"] += int(have.sum())
                for k, m in (("box", masks["box"]), ("b1", masks["b1"]), ("b2", masks["b2"]), ("b1_72", b1_72), ("b2_72", b2_72)):
                    base_on[k] += int((have & m).sum())
                with np.errstate(invalid="ignore"):
                    for j in np.flatnonzero(space_events(have & (up72 >= SURGE - TOL))):
                        surge.append((bool(masks["box"][j]), bool(masks["b1"][j]), bool(masks["b2"][j]), bool(b1_72[j]), bool(b2_72[j])))
            md_rows["%s · 창 %s" % (GN[g], wn)] = (rows, cov, surge, base_on)
            print("  %s · 창 %s: %s %s" % (GN[g], wn, {k: len(v) for k, v in rows.items()}, cov), flush=True)
    order = ["%s · 창 %s" % (GN[g], wn) for g in (1, 2) for wn in ("3일", "7일")]
    write(OUT, {k: md_rows[k] for k in order}, head=HEAD, grp=None, cov_text=cov_wide, fname="box_buy_wide_1y.md")


def cov_wide(cov):
    pct = lambda v: "%.1f%%" % (100 * v) if np.isfinite(v) else "-"
    fmt = lambda v: format(v, ",")
    return ("판단 칸(띄움 전) %s칸 가운데 박스 %s칸, 그 가운데 창 전체에 체결이 있어 B1·B2 를 잴 수 있는 칸 %s (%s). "
            "뒤 72시간 체결 파일이 모자라 빠진 사건(무리 전체 줄 밖) %s." % (
                fmt(cov["cells"]), fmt(cov["box"]), fmt(cov["box_tick"]), pct(cov["box_tick"] / max(1, cov["box"])), fmt(cov["no_after"])))


HEAD = ["## 박스 + 매수 우위 사건 뒤 — 31위 밖 (고문 판정 12/11 ⑧ B-3, 2026-12-11) [탐색]", "",
        "**살아남은 종목만 본 값이다(지금 거래되는 종목).** 무리 = 그 시각 앞 30일 거래대금 순위 31 ~ 100 / 그 밖. 4시간마다 판단하고, 같은 종목에서 72시간 안에 다시 세지 않는다.",
        "정의는 계산 전에 `box_buy_wide_1y.py`·`box_buy_event_1y.py` 머리에 적었다. 사는 값은 판단 시각 직전 1시간봉 종가이고, 그 뒤 72시간은 체결 파일에서 만든 분 고가·저가로,",
        "168시간(참고)과 무리 전체 줄은 1시간봉으로 본다(무리 전체 줄의 걸린 시간·먼저 닿음·최고점 전 최저는 시간 단위이고, 같은 시간에 둘 다 닿으면 '같이' 다). ± 는 7일 묶음.", ""]


if __name__ == "__main__":
    step = sys.argv[1]
    if step == "need":
        step_need(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    elif step == "fetch":
        step_fetch(Path(sys.argv[2]), Path(sys.argv[3]))
    elif step == "minute":
        step_minute(Path(sys.argv[2]), Path(sys.argv[3]))
    elif step == "run":
        step_run(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
