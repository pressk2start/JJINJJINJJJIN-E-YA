# -*- coding: utf-8 -*-
"""체결만으로 되는 지표 4개를 1년 자료로 — 고문 판정 2026-12-06 ② 8.

호가 연구(reports/orderbook_rebound_2026-12/plan.md)의 지표 108개 가운데 호가 없이 체결만으로 계산되는 넷(D4 ~ D6, D12)을,
1차 연구의 급락 사건(4,917건 × 판단 시점 61개)에 공식 일별 체결 파일로 계산한다. 가리기는 screen.py 를 고치지 않고 그대로 돌린다.

[정함, 2026-12-07, 결과를 보기 전]
  정의는 호가 연구와 같다(창 길이·0.3% 를 바꾸지 않는다). 판단 시각 = 판단 분의 끝.
    한 주문 = 거래소 시각(ms)과 방향이 같고 순번이 이어진 체결들(시각, 순번 순으로 놓았을 때).
    tk_sweep_sell  최근 60초에 두 가격 이상을 먹은 매도 주도 주문 수
    tk_sweep_buy   최근 60초에 두 가격 이상을 먹은 매수 주도 주문 수
    tk_sweep_diff  tk_sweep_sell − tk_sweep_buy
    tk_buy_share_near_low  최근 300초 체결 가운데, 급락 구간(사건 분 끝의 15분 전 ~ 판단 시각)의 최저 체결가 + 0.3% 안에서 난 것의 매수 주도 금액 비중
  판단 시각까지의 체결만 쓴다. 사건 15분 전 ~ 사건 61분 뒤가 걸친 날의 체결 파일이 하나라도 없으면 그 사건의 행은 비운다.
  가리기 기준·답(±2%, ±3% 체결 답)·탐색/검증 구간·날 단위 점검은 1차 연구(screen.py) 그대로. 검정 수 = 지표 4 × 답 2 = 8.
  읽는 법: 탐색·검증 구간은 이미 본 구간이다. 통과하더라도 깨끗한 확인이 아니고, 호가 연구의 12/24 판정을 바꾸지 않는다.
사용: trade_only.py DATA OUT OUT_TK    → OUT_TK/features.npz (+ OUT 의 답 파일을 OUT_TK 에 이어 둔다). 그다음 screen.py OUT_TK labels_trade.npz"""
import datetime as dt
import io
import os
import sys
import zipfile
from multiprocessing import Pool
from pathlib import Path

import numpy as np

UTC = dt.timezone.utc
NAMES = ("tk_sweep_sell", "tk_sweep_buy", "tk_sweep_diff", "tk_buy_share_near_low")
DESC = ("최근 60초에 두 가격 이상을 먹은 매도 주도 주문 수", "최근 60초에 두 가격 이상을 먹은 매수 주도 주문 수", "tk_sweep_sell − tk_sweep_buy",
        "최근 300초 체결 중 급락 구간 최저가 + 0.3% 안에서 난 것의 매수 주도 금액 비중")
W_SWEEP, W_LOW, NEAR = 60000, 300000, 0.003


def orders(ts, side, px):
    """(시각, 순번) 순으로 놓인 체결 → 주문마다 (시각, 방향, 먹은 가격 수)."""
    new = np.ones(len(ts), dtype=bool)
    new[1:] = (ts[1:] != ts[:-1]) | (side[1:] != side[:-1])
    gid = np.cumsum(new) - 1
    o = np.lexsort((px, gid))
    g, p = gid[o], px[o]
    first = np.ones(len(g), dtype=bool)
    first[1:] = (g[1:] != g[:-1]) | (p[1:] != p[:-1])
    return ts[new], side[new], np.bincount(g[first], minlength=gid[-1] + 1 if len(gid) else 0)


def compute(ts, px, val, bid, crash_a, d_ms):
    """체결(시각 순)과 판단 시각들(ms) → 판단 시각마다 지표 4개. 창은 [판단 시각 − 길이, 판단 시각)."""
    out = np.full((len(d_ms), 4), np.nan)
    if len(ts) == 0:
        return out
    g_ts, g_side, g_npx = orders(ts, bid, px)
    cs = np.concatenate(([0], np.cumsum((~g_side) & (g_npx >= 2))))
    cb = np.concatenate(([0], np.cumsum(g_side & (g_npx >= 2))))
    hi, lo = np.searchsorted(g_ts, d_ms), np.searchsorted(g_ts, d_ms - W_SWEEP)
    out[:, 0], out[:, 1] = cs[hi] - cs[lo], cb[hi] - cb[lo]
    out[:, 2] = out[:, 0] - out[:, 1]
    qa = np.searchsorted(ts, crash_a)
    run_min = np.minimum.accumulate(px[qa:]) if qa < len(px) else np.zeros(0)
    for i, d in enumerate(d_ms):
        qd, q5 = np.searchsorted(ts, d), np.searchsorted(ts, d - W_LOW)
        if qd <= qa:
            continue
        near = px[q5:qd] <= run_min[qd - qa - 1] * (1 + NEAR)
        tot = val[q5:qd][near].sum()
        if tot > 0:
            out[i, 3] = val[q5:qd][near & bid[q5:qd]].sum() / tot
    return out


def one_event(job):
    import pandas as pd                                   # 체결 파일을 읽을 때만 필요하다(계산과 검사는 numpy 만 쓴다)
    files, crash_a, d_ms = job
    parts = []
    for f in files:
        if not os.path.exists(f):
            return None                                   # 걸친 날의 파일이 하나라도 없으면 비운다
        with zipfile.ZipFile(f) as zz:
            parts.append(pd.read_csv(io.BytesIO(zz.read(zz.namelist()[0])), usecols=["seq", "timestamp", "volume", "price", "ask_bid"]))
    df = pd.concat(parts).sort_values(["timestamp", "seq"], kind="stable")
    ts, px = df["timestamp"].to_numpy().astype(np.int64), df["price"].to_numpy().astype(float)
    return compute(ts, px, px * df["volume"].to_numpy().astype(float), (df["ask_bid"].to_numpy() == "BID"), crash_a, d_ms)


if __name__ == "__main__":
    DATA, OUT, OUT_TK = (Path(x) for x in sys.argv[1:4])
    OUT_TK.mkdir(parents=True, exist_ok=True)
    lab = np.load(OUT / "labels.npz")
    EV, T0 = lab["ev"], int(lab["t0"])
    coins = [str(c) for c in lab["coins"]]
    evi, D = lab["evi"].astype(np.int64), lab["d"].astype(np.int64)
    NE, NJ = len(EV), 61
    DG = D.reshape(NE, NJ)
    ms = lambda m: (T0 + int(m)) * 60000
    day = lambda m: dt.datetime.fromtimestamp((T0 + int(m)) * 60, tz=UTC).strftime("%Y%m%d")
    jobs = []
    for e in range(NE):
        k, t0 = int(EV[e, 0]), int(EV[e, 1])
        days = sorted({day(t0 - 15), day(t0), day(t0 + 61)})
        jobs.append(([str(DATA / "uptrade" / ("%s_%s.zip" % (coins[k], dd))) for dd in days], ms(t0 + 1) - 900000, np.array([ms(d + 1) for d in DG[e]], dtype=np.int64)))
    F = np.full((NE, NJ, 4), np.nan, dtype=np.float32)
    miss = 0
    with Pool(4) as pool:
        for e, res in enumerate(pool.imap(one_event, jobs, chunksize=16)):
            if res is None:
                miss += 1
            else:
                F[e] = res
            if e % 500 == 0:
                print("  사건 %d / %d" % (e, NE), flush=True)
    np.savez(OUT_TK / "features.npz", F=F.reshape(NE * NJ, 4), names=np.array(NAMES), groups=np.array(["⑧ 체결만"] * 4))
    for f in ("labels.npz", "labels_trade.npz"):
        dst = OUT_TK / f
        if dst.is_symlink() or dst.exists():
            dst.unlink()
        dst.symlink_to((OUT / f).resolve())
    cover = np.isfinite(F.reshape(-1, 4)).mean(0)
    md = ["## 체결만으로 되는 지표 4개 — 1년 자료 (고문 판정 12/06 ② 8)", "",
          "호가 연구의 지표 가운데 호가 없이 체결만으로 계산되는 넷이다. 정의(60초·300초·0.3%)는 호가 연구와 같고, 결과를 보기 전에 `trade_only.py` 머리에 적었다.",
          "가리기는 `screen.py` 그대로다. 탐색·검증 구간은 이미 본 구간이라 깨끗한 확인이 아니고, 호가 연구의 12/24 판정을 바꾸지 않는다.", "",
          "- 체결 파일이 없어 비운 사건: %d건 / %d건." % (miss, NE), "",
          "| 지표 | 뜻 | 값이 있는 행 | 중앙값 | 0 이 아닌 행 |", "|---|---|---|---|---|"]
    flat = F.reshape(-1, 4)
    for i, (nm, ds) in enumerate(zip(NAMES, DESC)):
        v = flat[:, i][np.isfinite(flat[:, i])]
        md.append("| `%s` | %s | %.1f%% | %.3g | %.1f%% |" % (nm, ds, 100 * cover[i], float(np.median(v)) if len(v) else float("nan"), 100 * float((v != 0).mean()) if len(v) else 0.0))
    (OUT_TK / "trade_only.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
