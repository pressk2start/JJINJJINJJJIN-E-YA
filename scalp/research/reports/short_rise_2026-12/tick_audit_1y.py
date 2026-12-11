# -*- coding: utf-8 -*-
"""체결 가공 자료 점검 — 업비트 일별 체결 파일 · ticks_min.npz · 업비트 일봉 거래대금을 맞댄다. 고문 판정 2026-12-11 ⑧ D('⑦ B: ticks_min 대 일봉 대조를 먼저 한다'). [점검]

1년치 체결 연구(accum_ticks_1y 부터 box_money_1y 까지)는 모두 ticks_min.npz(분마다의 매수·매도 주도 금액)를 쓴다. 그 가공이 틀렸으면 모든 결과가 같이 틀린다.
여기서는 계산 결과가 아니라 자료 자체를 본다.

[정함 — 계산 전에 적는다]
  · 받은 원파일(rf/data/uptrade 의 일별 zip) 전부를 다시 읽어 센다:
      ask_bid 값의 종류와 건수(BID / ASK / 그 밖 / 빈 값), 그 날(UTC 00:00 ~ 24:00) 밖의 체결, 같은 seq 가 두 번 이상 든 줄, 가격이나 수량이 0 이하인 줄.
  · 종목·날마다 하루 거래대금을 셋으로 낸다.
      ① 원파일: 그 날 안 체결의 Σ 가격 × 수량
      ② ticks_min.npz: 그 날 1,440분의 매수 주도 + 매도 주도 금액의 합 (매수 주도만의 합도 따로: ② 매수 ÷ ① BID 금액)
      ③ 업비트 일봉(UTC 00:00 시작, 공개 시세 /v1/candles/days)의 candle_acc_trade_price
    ② ÷ ① 은 가공에서 잃거나 더한 것이 없는지, ② 매수 ÷ ① BID 는 매수·매도를 뒤바꾸지 않았는지, ① ÷ ③ 은 공식 파일이 그 날의 거래를 다 담았는지를 본다.
  · 비율마다 |비율 − 1| 이 0.1% · 1% · 5% 를 넘는 종목·날의 수와 몫, 비율의 1·50·99 백분위를 적는다. 매수 주도 몫(BID 금액 ÷ ①)의 분포도 적는다.
  · ticks_min 이 '그 날 파일 있음' 인데 ② 가 0 인 날의 수를 적는다.
  · 일봉은 종목마다 받아 OUT/days/<종목>.json 에 둔다(올리지 않는다). 종목·날별 값도 올리지 않는다 — 요약 숫자만 결과 글에 적는다.
사용: tick_audit_1y.py DATA OUT   (OUT 에 ticks_min.npz) → OUT/tick_audit_1y.md"""
import datetime as dt
import glob
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

API = "https://api.upbit.com/v1/candles/days"
TOL = (0.001, 0.01, 0.05)


def read_cols(raw, use_pandas=None):
    """CSV 바이트 → (seq, timestamp, volume, price, ask_bid) numpy 배열. ask_bid 의 빈 값은 ''. pandas 가 있으면 그것으로(빠름), 없으면 csv 모듈로 읽는다."""
    if use_pandas is None:
        try:
            import pandas  # noqa: F401
            use_pandas = True
        except ImportError:
            use_pandas = False
    if use_pandas:
        import pandas as pd
        df = pd.read_csv(io.BytesIO(raw), usecols=["seq", "timestamp", "volume", "price", "ask_bid"], dtype={"ask_bid": object}, keep_default_na=False)
        return (df["seq"].to_numpy(dtype=np.int64), df["timestamp"].to_numpy(dtype=np.int64), df["volume"].to_numpy(dtype=float),
                df["price"].to_numpy(dtype=float), df["ask_bid"].astype(str).to_numpy())
    import csv
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    return (np.array([int(r["seq"]) for r in rows], dtype=np.int64), np.array([int(r["timestamp"]) for r in rows], dtype=np.int64),
            np.array([float(r["volume"]) for r in rows]), np.array([float(r["price"]) for r in rows]), np.array([r["ask_bid"] or "" for r in rows], dtype=object))


def scan_file(path, use_pandas=None):
    """원파일 하나 → 센 값들(dict). 읽지 못하면 None."""
    name = os.path.basename(path)[:-4]
    coin, ymd = name.rsplit("_", 1)
    day = (dt.date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:])) - dt.date(1970, 1, 1)).days
    try:
        with zipfile.ZipFile(path) as zz:
            seq, ts, vol, price, side = read_cols(zz.read(zz.namelist()[0]), use_pandas)
    except Exception:
        return None
    mn = ts // 60000 - day * 1440
    inside = (mn >= 0) & (mn < 1440)
    val = vol * price
    bid, ask, empty = side == "BID", side == "ASK", side == ""
    return {"coin": coin, "day": day, "rows": int(len(seq)), "bid": int(bid.sum()), "ask": int(ask.sum()), "nan": int(empty.sum()),
            "other": int((~bid & ~ask & ~empty).sum()), "outside": int((~inside).sum()), "dupseq": int(len(seq) - len(np.unique(seq))),
            "nonpos": int(((vol <= 0) | (price <= 0)).sum()), "val": float(val[inside].sum()), "val_bid": float(val[inside & bid].sum())}


def fetch_days(coin, first_day, last_day, dest, pause=0.12):
    """일봉을 받아 {날 번호: 거래대금} 으로. 이미 받았으면 읽는다."""
    f = dest / (coin + ".json")
    if f.exists():
        return {int(k): v for k, v in json.loads(f.read_text()).items()}
    out, to = {}, dt.date(1970, 1, 1) + dt.timedelta(days=last_day + 1)
    while True:
        url = "%s?market=%s&count=200&to=%s" % (API, coin, urllib.parse.quote(to.isoformat() + "T00:00:00Z"))
        rows = None
        for k in range(6):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-fetch/1.0"}), timeout=60) as r:
                    rows = json.loads(r.read())
                break
            except Exception:
                time.sleep(1.0 + 2 * k)
        time.sleep(pause)
        if not rows:
            break
        for c in rows:
            d = (dt.date.fromisoformat(c["candle_date_time_utc"][:10]) - dt.date(1970, 1, 1)).days
            out[d] = float(c["candle_acc_trade_price"])
        oldest = min((dt.date.fromisoformat(c["candle_date_time_utc"][:10]) for c in rows))
        if (oldest - dt.date(1970, 1, 1)).days <= first_day or len(rows) < 200:
            break
        to = oldest
    f.write_text(json.dumps(out))
    return out


def summarize(r, tol=TOL):
    """비율 배열 → (수, 백분위 1·50·99, 문턱마다 넘는 수)"""
    r = np.asarray(r, dtype=float)
    r = r[np.isfinite(r)]
    if not len(r):
        return 0, (np.nan,) * 3, (0,) * len(tol)
    return len(r), tuple(np.percentile(r, [1, 50, 99])), tuple(int((np.abs(r - 1) > t).sum()) for t in tol)


def main(DATA, OUT):
    from multiprocessing import Pool
    files = sorted(glob.glob(str(DATA / "uptrade" / "*.zip")))
    print("파일 %d개" % len(files), flush=True)
    res, bad = [], 0
    with Pool(4) as pool:
        for n, x in enumerate(pool.imap_unordered(scan_file, files, chunksize=16)):
            if x is None:
                bad += 1
            else:
                res.append(x)
            if n % 2000 == 0:
                print("  %d / %d" % (n, len(files)), flush=True)
    z = np.load(OUT / "ticks_min.npz")
    coins, d0 = [str(c) for c in z["coins"]], int(z["day0"])
    BUY, SELL, HAVE = z["buy"], z["sell"], z["have"]
    ck = {c: i for i, c in enumerate(coins)}
    tm, tb = {}, {}
    for x in res:
        k = ck.get(x["coin"])
        dd = x["day"] - d0
        if k is not None and 0 <= dd < HAVE.shape[1]:
            tb[(x["coin"], x["day"])] = float(BUY[k, dd * 1440:(dd + 1) * 1440].sum(dtype=np.float64))
            tm[(x["coin"], x["day"])] = tb[(x["coin"], x["day"])] + float(SELL[k, dd * 1440:(dd + 1) * 1440].sum(dtype=np.float64))
    have_zero = sum(1 for k in range(HAVE.shape[0]) for dd in np.flatnonzero(HAVE[k]) if BUY[k, dd * 1440:(dd + 1) * 1440].sum() + SELL[k, dd * 1440:(dd + 1) * 1440].sum() == 0)
    print("  ticks_min 맞대기 끝", flush=True)
    (OUT / "days").mkdir(parents=True, exist_ok=True)
    day_val = {}
    by_coin = {}
    for x in res:
        by_coin.setdefault(x["coin"], []).append(x["day"])
    for i, (c, ds) in enumerate(sorted(by_coin.items())):
        day_val[c] = fetch_days(c, min(ds), max(ds), OUT / "days")
        if i % 25 == 0:
            print("  일봉 %d / %d" % (i, len(by_coin)), flush=True)
    r21 = [tm[(x["coin"], x["day"])] / x["val"] for x in res if (x["coin"], x["day"]) in tm and x["val"] > 0]
    r21b = [tb[(x["coin"], x["day"])] / x["val_bid"] for x in res if (x["coin"], x["day"]) in tb and x["val_bid"] > 0]
    r13 = [x["val"] / day_val[x["coin"]][x["day"]] for x in res if x["day"] in day_val.get(x["coin"], {}) and day_val[x["coin"]][x["day"]] > 0]
    no_day = sum(1 for x in res if x["day"] not in day_val.get(x["coin"], {}))
    share = [x["val_bid"] / x["val"] for x in res if x["val"] > 0]
    tot = {k: sum(x[k] for x in res) for k in ("rows", "bid", "ask", "nan", "other", "outside", "dupseq", "nonpos")}
    fmt = lambda v: format(v, ",")
    md = ["## 체결 가공 자료 점검 — 원파일 · ticks_min · 업비트 일봉 (고문 판정 12/11 ⑧ D, 2026-12-11) [점검]", "",
          "정의는 계산 전에 `tick_audit_1y.py` 머리에 적었다. 종목·날별 값은 올리지 않고 요약만 적는다.", "",
          "### 원파일", "",
          "| 무엇 | 수 |", "|---|---|",
          "| 읽은 파일(종목·날) | %s (읽지 못한 것 %d) |" % (fmt(len(res)), bad),
          "| 체결 줄 | %s |" % fmt(tot["rows"]),
          "| ask_bid = BID / ASK | %s / %s |" % (fmt(tot["bid"]), fmt(tot["ask"])),
          "| ask_bid 가 그 밖의 값 / 빈 값 | %s / %s |" % (fmt(tot["other"]), fmt(tot["nan"])),
          "| 그 날(UTC) 밖의 체결 | %s |" % fmt(tot["outside"]),
          "| 같은 seq 가 다시 나온 줄 | %s |" % fmt(tot["dupseq"]),
          "| 가격·수량이 0 이하 | %s |" % fmt(tot["nonpos"]),
          "| ticks_min 이 '파일 있음' 인데 그 날 금액이 0 | %s |" % fmt(have_zero), "",
          "### 하루 거래대금 맞대기", "",
          "| 비율 | 종목·날 | 1 / 50 / 99 백분위 | |비율 − 1| > 0.1% | > 1% | > 5% |", "|---|---|---|---|---|---|"]
    for lab, r in (("② ticks_min ÷ ① 원파일", r21), ("② ticks_min 매수 주도 ÷ ① 원파일 BID", r21b), ("① 원파일 ÷ ③ 업비트 일봉", r13)):
        n, p, over = summarize(r)
        md.append("| %s | %s | %.5f / %.5f / %.5f | %s (%.2f%%) | %s (%.2f%%) | %s (%.2f%%) |" % (
            lab, fmt(n), p[0], p[1], p[2], fmt(over[0]), 100.0 * over[0] / max(1, n), fmt(over[1]), 100.0 * over[1] / max(1, n), fmt(over[2]), 100.0 * over[2] / max(1, n)))
    sp = np.percentile(share, [5, 50, 95]) if share else [np.nan] * 3
    md += ["", "일봉이 없는 종목·날 %s개(맞대기에서 빠짐). 매수 주도 몫(BID 금액 ÷ 그 날 거래대금)은 5 / 50 / 95 백분위 %.3f / %.3f / %.3f 다." % (fmt(no_day), sp[0], sp[1], sp[2]), ""]
    (OUT / "tick_audit_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
