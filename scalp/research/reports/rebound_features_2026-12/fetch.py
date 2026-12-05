# -*- coding: utf-8 -*-
"""급락 반등 지표 연구(고문 판정 2026-12-04 ①)의 자료를 받는다. 공개 자료만, 키 없음.

  업비트 Historical Market Data (https://www.upbit.com/historical_data, 2026-12-04 확인)
    - 캔들 1분봉 월별 파일: crix-data.upbit.com/candle/<종목>/monthly/1m/<연>/<종목>_candle-1m_<연월>.zip  (+ .checksum = sha256)
    - 틱 체결 일별 파일:     crix-data.upbit.com/trade/<종목>/daily/<연>/<종목>_trade_<연월일>.zip       (+ .checksum)
    - 2022-05 부터. 지금 거래지원 중인 종목만 있다. 개인·비상업 용도만 허용, 가공해 제3자에게 주는 것 금지 → 원본·가공본을 저장소에 올리지 않는다.
  바이낸스 공개 파일 (data.binance.vision)
    - 현물 1분봉 월별: data/spot/monthly/klines/<기호>USDT/1m/  (2025-01 부터 시각이 마이크로초)
    - 선물 metrics 일별(5분 간격 미결제약정·롱숏 비율·taker 비율): data/futures/um/daily/metrics/<기호>/
    - 펀딩비 월별: data/futures/um/monthly/fundingRate/<기호>/

단계 (OUT 아래에 쌓는다. 다시 돌리면 받은 것은 건너뛴다):
  basket   OUT/baskets.json   — 매달 1일 직전 30일 일봉 거래대금 상위 30, 법정화폐·금 연동 제외 (판정 1번). 일봉은 DAILY(JSON)에서 읽는다.
  upbit1m  OUT/up1m/<종목>_<연월>.zip  — 바스켓에 한 번이라도 든 종목 + BTC·ETH·KRW-USDT, MONTHS 의 모든 달
  bn1m     OUT/bn1m/<기호>_<연월>.zip  — 위 종목 중 바이낸스 현물 <기호>USDT 가 있는 것
  bnsyms   OUT/bn_symbols.json — 바이낸스 현물·USDⓈ-M 선물 기호 목록 (선물은 공개 파일 목록에서)
  events   OUT/bnfut/, OUT/uptrade/ — events.csv(사건 파일)의 (종목, 날)마다 선물 metrics 일별·업비트 틱 일별, 그 전날 포함. 펀딩비는 달마다.
사용: fetch.py OUT 단계 [DAILY.json | events.csv] [시작연월 끝연월]"""
import csv
import datetime as dt
import hashlib
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

OUT, STEP = Path(sys.argv[1]), sys.argv[2]
OUT.mkdir(parents=True, exist_ok=True)
UTC = dt.timezone.utc
PEGGED = {"USDT", "USDC", "USD1", "USDS", "USDE", "PYUSD", "RLUSD", "USDG", "EURC", "JPYC", "DAI", "TUSD", "BUSD", "FDUSD", "USDP",   # 법정화폐 연동
          "XAUT", "PAXG"}                                                                                                       # 금 연동
BASKET_N, LOOKBACK = 30, 30
UP = "https://crix-data.upbit.com"
UP_LIST = "https://crix-data-api.upbit.com/api/v1/market-data/listing"
BN = "https://data.binance.vision"
lock, count = threading.Lock(), [0, 0]


def months(a, b):
    y, m = int(a[:4]), int(a[4:])
    out = []
    while (y, m) <= (int(b[:4]), int(b[4:])):
        out.append("%04d%02d" % (y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def get(url, tries=6, raw=True):
    last = "?"
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research-fetch/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
            return body if raw else json.loads(body)
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return None                                  # 없는 파일
            last = "HTTP %s" % e.code
        except Exception as e:
            last = type(e).__name__
        time.sleep(1.0 + 2 * k)
    raise RuntimeError("받기 실패 (%s) %s" % (last, url))


def fetch_checked(url, path, checksum_url):
    """파일과 sha256 을 받아 맞으면 저장한다 → 'ok' | 'skip' | 'none' | 'bad'."""
    if path.exists() and path.stat().st_size > 0:
        return "skip"
    body = get(url)
    if body is None:
        return "none"
    ck = get(checksum_url) if checksum_url else None
    if ck is not None:
        want = ck.decode().split()[0].strip().lower()
        if hashlib.sha256(body).hexdigest() != want:
            return "bad"
    tmp = path.with_suffix(".part")
    tmp.write_bytes(body)
    tmp.rename(path)
    with lock:
        count[0] += 1
        count[1] += len(body)
        if count[0] % 200 == 0:
            print("  받음 %d개, %.0f MB" % (count[0], count[1] / 1e6), flush=True)
    return "ok"


def run(jobs, fn, threads=16):
    res = {}
    with ThreadPoolExecutor(threads) as ex:
        for k, r in zip(jobs, ex.map(fn, jobs)):
            res[r] = res.get(r, 0) + 1
    return res


def baskets(daily, first, last):
    out = {}
    for ym in months(first, last):
        d0 = dt.date(int(ym[:4]), int(ym[4:]), 1)
        days = [(d0 - dt.timedelta(days=k)).isoformat() for k in range(1, LOOKBACK + 1)]
        val = {m: sum(v.get(d, 0.0) for d in days) for m, v in daily.items() if m[4:] not in PEGGED}
        rank = sorted((m for m in val if val[m] > 0), key=lambda m: (-val[m], m))
        out["%s-%s" % (ym[:4], ym[4:])] = rank[:BASKET_N]
    return out


if STEP == "basket":
    daily = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))
    bk = baskets(daily, sys.argv[4], sys.argv[5])
    (OUT / "baskets.json").write_text(json.dumps(bk, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for ym, ms in bk.items():
        print(ym, " ".join(m[4:] for m in ms))
    print("바스켓에 한 번이라도 든 종목 %d개" % len({m for ms in bk.values() for m in ms}))

elif STEP == "upbit1m":
    bk = json.loads((OUT / "baskets.json").read_text(encoding="utf-8"))
    coins = sorted({m for ms in bk.values() for m in ms} | {"KRW-BTC", "KRW-ETH", "KRW-USDT"})
    (OUT / "up1m").mkdir(exist_ok=True)
    jobs = [(m, ym) for m in coins for ym in months(sys.argv[3], sys.argv[4])]

    def one(job):
        m, ym = job
        key = "candle/%s/monthly/1m/%s/%s_candle-1m_%s.zip" % (m, ym[:4], m, ym)
        return fetch_checked("%s/%s" % (UP, key), OUT / "up1m" / ("%s_%s.zip" % (m, ym)), "%s/%s.checksum" % (UP, key))
    print("업비트 1분봉: 종목 %d개 × %d달" % (len(coins), len(months(sys.argv[3], sys.argv[4]))), flush=True)
    print(run(jobs, one))

elif STEP == "bnsyms":
    info = get("https://data-api.binance.vision/api/v3/exchangeInfo?permissions=SPOT", raw=False)
    spot = sorted(s["symbol"] for s in info["symbols"] if s["quoteAsset"] == "USDT")
    fut, marker = [], ""
    while True:
        q = urllib.parse.urlencode({"delimiter": "/", "prefix": "data/futures/um/monthly/fundingRate/", "marker": marker})
        xml = get("https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?" + q).decode()
        got = re.findall(r"<Prefix>data/futures/um/monthly/fundingRate/([^/<]+)/</Prefix>", xml)
        fut += got
        nxt = re.search(r"<NextMarker>([^<]+)</NextMarker>", xml)
        if "<IsTruncated>true</IsTruncated>" not in xml or not nxt:
            break
        marker = nxt.group(1)
    (OUT / "bn_symbols.json").write_text(json.dumps({"spot_usdt": spot, "futures_um": sorted(set(fut))}, indent=0) + "\n", encoding="utf-8")
    print("바이낸스 현물 USDT 짝 %d개, USDⓈ-M 선물 %d개" % (len(spot), len(set(fut))))

elif STEP == "bn1m":
    bk = json.loads((OUT / "baskets.json").read_text(encoding="utf-8"))
    syms = json.loads((OUT / "bn_symbols.json").read_text(encoding="utf-8"))
    spot = set(syms["spot_usdt"])
    coins = sorted({m for ms in bk.values() for m in ms} | {"KRW-BTC", "KRW-ETH"})
    have = [m for m in coins if m[4:] + "USDT" in spot]
    (OUT / "bn1m").mkdir(exist_ok=True)
    jobs = [(m[4:] + "USDT", ym) for m in have for ym in months(sys.argv[3], sys.argv[4])]

    # [정정 2026-12-05] 월별 파일이 아직 올라오지 않은 달은 일별 파일로 받는다. 처음에는 2026-11 월별 파일이 없어(404) 그 달이 통째로 빠졌는데
    # 알아채지 못했다(없는 파일을 '상장 전' 과 구별하지 않았다). 달이 올라왔는지는 BTCUSDT 의 그 달 파일로 본다.
    def month_out(ym):
        key = "data/spot/monthly/klines/BTCUSDT/1m/BTCUSDT-1m-%s-%s.zip.CHECKSUM" % (ym[:4], ym[4:])
        return get("%s/%s" % (BN, key)) is None
    not_out = {ym for ym in months(sys.argv[3], sys.argv[4]) if month_out(ym)}

    def one(job):
        s, ym = job
        if ym in not_out:
            y, m = int(ym[:4]), int(ym[4:])
            d, got = dt.date(y, m, 1), 0
            while d.month == m:
                key = "data/spot/daily/klines/%s/1m/%s-1m-%s.zip" % (s, s, d.isoformat())
                r = fetch_checked("%s/%s" % (BN, key), OUT / "bn1m" / ("%s_%s.zip" % (s, d.strftime("%Y%m%d"))), "%s/%s.CHECKSUM" % (BN, key))
                got += r in ("ok", "skip")
                if r == "bad":
                    return "bad"
                d += dt.timedelta(days=1)
            return "daily %d일" % got
        key = "data/spot/monthly/klines/%s/1m/%s-1m-%s-%s.zip" % (s, s, ym[:4], ym[4:])
        return fetch_checked("%s/%s" % (BN, key), OUT / "bn1m" / ("%s_%s.zip" % (s, ym)), "%s/%s.CHECKSUM" % (BN, key))
    print("바이낸스 현물 1분봉: 업비트 종목 %d개 중 %d개에 USDT 짝 (없음: %s)" % (len(coins), len(have), " ".join(m[4:] for m in coins if m not in have)), flush=True)
    if not_out:
        print("  월별 파일이 아직 없는 달(일별 파일로 받는다): %s" % " ".join(sorted(not_out)), flush=True)
    print(run(jobs, one))
    for ym in months(sys.argv[3], sys.argv[4]):                      # 달마다 받은 종목 수 — 통째로 빠진 달이 있으면 여기서 보인다
        n = len({p.name.split("_")[0] for p in (OUT / "bn1m").glob("*_%s*.zip" % ym)})
        print("  %s: 종목 %d개%s" % (ym, n, "  ← 없음!" if n == 0 else ""), flush=True)

elif STEP == "events":
    syms = json.loads((OUT / "bn_symbols.json").read_text(encoding="utf-8"))
    fut = set(syms["futures_um"])
    pairs = set()
    with open(sys.argv[3], encoding="utf-8") as f:
        for r in csv.DictReader(f):
            d = dt.date.fromisoformat(r["day"])
            late = r["t0_utc"][11:] >= "18:55"                   # 판단 시점(사건 뒤 60분) + 답(240분)이 다음 날로 넘어간다 (판정 12/04 ② 2: 도달을 체결로 판정)
            for dd in (d - dt.timedelta(days=1), d) + ((d + dt.timedelta(days=1),) if late else ()):
                pairs.add((r["market"], dd.isoformat()))
    (OUT / "bnfut").mkdir(exist_ok=True)
    (OUT / "uptrade").mkdir(exist_ok=True)

    def fsym(m):
        c = m[4:]
        for s in (c + "USDT", "1000" + c + "USDT", "1000000" + c + "USDT"):
            if s in fut:
                return s
        return None

    def one_trade(job):
        m, d = job
        ymd = d.replace("-", "")
        key = "trade/%s/daily/%s/%s_trade_%s.zip" % (m, ymd[:4], m, ymd)
        return fetch_checked("%s/%s" % (UP, key), OUT / "uptrade" / ("%s_%s.zip" % (m, ymd)), "%s/%s.checksum" % (UP, key))

    def one_metrics(job):
        s, d = job
        key = "data/futures/um/daily/metrics/%s/%s-metrics-%s.zip" % (s, s, d)
        return fetch_checked("%s/%s" % (BN, key), OUT / "bnfut" / ("metrics_%s_%s.zip" % (s, d)), "%s/%s.CHECKSUM" % (BN, key))

    def one_funding(job):
        s, ym = job
        key = "data/futures/um/monthly/fundingRate/%s/%s-fundingRate-%s-%s.zip" % (s, s, ym[:4], ym[4:])
        return fetch_checked("%s/%s" % (BN, key), OUT / "bnfut" / ("funding_%s_%s.zip" % (s, ym)), "%s/%s.CHECKSUM" % (BN, key))
    mp = {m: fsym(m) for m in {m for m, _d in pairs}}
    print("사건 (종목, 날) %d쌍 · 바이낸스 선물이 있는 종목 %d / %d" % (len(pairs), sum(1 for v in mp.values() if v), len(mp)), flush=True)
    print("업비트 틱:", run(sorted(pairs), one_trade, 12), flush=True)
    print("선물 metrics:", run(sorted({(mp[m], d) for m, d in pairs if mp[m]}), one_metrics), flush=True)
    print("펀딩비:", run(sorted({(mp[m], d[:7].replace("-", "")) for m, d in pairs if mp[m]}), one_funding), flush=True)
    (OUT / "futures_map.json").write_text(json.dumps(mp, indent=0, sort_keys=True) + "\n", encoding="utf-8")
elif STEP == "futcheck":
    # 선물 기호가 업비트 종목과 같은 코인인지 확인: 그 종목의 첫 사건 날 선물 1분봉(바이낸스 공개 파일)과 업비트 1분봉을 맞춰 본다.
    # → OUT/futures_check.json {종목: 그날 김프 중앙값(업비트 ÷ (선물가 ÷ 배수 × KRW-USDT) − 1)}. 1000·1000000 접두 기호는 가격을 그 배수로 나눈다.
    import io
    import zipfile
    import numpy as np
    fm = json.loads((OUT / "futures_map.json").read_text(encoding="utf-8"))
    g = np.load(OUT / "grid_up.npz")
    gcoins, t0g, GC = [str(c) for c in g["coins"]], int(g["t0"]), g["C"]          # npz 는 꺼낼 때마다 다시 읽으므로 한 번만 꺼낸다
    ku = gcoins.index("KRW-USDT")
    first = {}
    with open(sys.argv[3], encoding="utf-8") as f:
        for r in csv.DictReader(f):
            first.setdefault(r["market"], r["day"])
    out = {}
    for m, sym in sorted(fm.items()):
        if not sym or m not in first:
            continue
        key = "data/futures/um/daily/klines/%s/1m/%s-1m-%s.zip" % (sym, sym, first[m])
        body = get("%s/%s" % (BN, key))
        if body is None:
            out[m] = None
            continue
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            lines = z.read(z.namelist()[0]).decode().splitlines()
        scale = 1e6 if sym.startswith("1000000") else (1e3 if sym.startswith("1000") else 1.0)
        k = gcoins.index(m)
        prem = []
        for ln in lines:
            p = ln.split(",")
            if not p[0].isdigit():
                continue
            ts = int(p[0])
            t = (ts // 1000 if ts > 10 ** 14 else ts) // 60000 - t0g
            if 0 <= t < GC.shape[1]:
                u, uu = GC[k, t], GC[ku, t]
                if np.isfinite(u) and np.isfinite(uu):
                    prem.append(u / (float(p[4]) / scale * uu) - 1)
        out[m] = float(np.median(prem)) if prem else None
    (OUT / "futures_check.json").write_text(json.dumps(out, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    bad = sorted(m[4:] for m, v in out.items() if v is None or abs(v) > 0.03)
    print("선물 확인 %d종목, 김프 중앙값 ±3%% 초과 또는 파일 없음: %s" % (len(out), " ".join(bad) or "없음"))

elif STEP == "listing":
    # 상장일(원화 시장 첫 일봉 날짜): 공식 일봉 월별 파일 중 가장 이른 파일의 첫 줄. → OUT/listing.json {종목: "YYYY-MM-DD"}
    import io
    import zipfile
    bk = json.loads((OUT / "baskets.json").read_text(encoding="utf-8"))
    coins = sorted({m for ms in bk.values() for m in ms} | {"KRW-BTC", "KRW-ETH"})

    def first_day(m):
        years = get("%s?%s" % (UP_LIST, urllib.parse.urlencode({"prefix": "candle/%s/monthly/day" % m})), raw=False) or []
        ys = sorted(r["key"].rsplit("/", 1)[1] for r in years if r["type"] == "DIRECTORY")
        if not ys:
            return m, None
        files = get("%s?%s" % (UP_LIST, urllib.parse.urlencode({"prefix": "candle/%s/monthly/day/%s" % (m, ys[0])})), raw=False) or []
        zs = sorted(r["key"] for r in files if r["key"].endswith(".zip"))
        if not zs:
            return m, None
        body = get("%s/%s" % (UP, zs[0]))
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            lines = z.read(z.namelist()[0]).decode().splitlines()
        return m, lines[1].split(",")[0][:10] if len(lines) > 1 else None
    with ThreadPoolExecutor(8) as ex:
        got = dict(ex.map(first_day, coins))
    if got.get("KRW-BLUR") is None:
        got["KRW-BLUR"] = None                              # 거래지원 종료로 파일 없음
    (OUT / "listing.json").write_text(json.dumps(got, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    print("상장일: %d / %d 종목 (없음: %s)" % (sum(1 for v in got.values() if v), len(got), " ".join(m[4:] for m, v in got.items() if not v)))

elif STEP == "fromrest":
    # 거래지원이 끝나 공식 파일이 지워진 종목(BLUR, 2026-11-30 종료)을, 그 전에 업비트 API 로 받아 둔 1분봉(flow_lag_2026-11/fetch.py 의 m1/*.jsonl.gz)으로
    # 같은 형식의 월별 zip 으로 바꾼다. 사용: fetch.py OUT fromrest 받아둔파일.jsonl.gz 종목
    import gzip
    import io
    import zipfile
    src, m = Path(sys.argv[3]), sys.argv[4]
    by = {}
    with gzip.open(src, "rt") as g:
        for line in g:
            for r in json.loads(line):
                d = dt.datetime.fromtimestamp(r[0] * 60, tz=UTC)
                by.setdefault(d.strftime("%Y%m"), {})[r[0]] = (d.strftime("%Y-%m-%dT%H:%M:%S"), r[1], r[2], r[3], r[4], r[6], r[5])
    (OUT / "up1m").mkdir(exist_ok=True)
    for ym, rows in sorted(by.items()):
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["date_time_utc", "open", "high", "low", "close", "acc_trade_price", "acc_trade_volume"])
        w.writerows(rows[t] for t in sorted(rows))
        with zipfile.ZipFile(OUT / "up1m" / ("%s_%s.zip" % (m, ym)), "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("%s_candle-1m_%s.csv" % (m, ym), buf.getvalue())
        print("%s %s: %d분 (업비트 API 로 받아 둔 것)" % (m, ym, len(rows)))
else:
    sys.exit("단계: basket | upbit1m | bnsyms | bn1m | events | fromrest")
print("끝", flush=True)
