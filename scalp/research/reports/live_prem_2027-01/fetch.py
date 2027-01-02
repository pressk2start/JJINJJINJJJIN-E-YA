#!/usr/bin/env python3
"""웃돈 연구(plan.md)의 공개 시세를 받는다. 키도 주문도 없다. 받은 것은 저장소에 올리지 않는다(업비트 자료는 개인 · 비상업 용도).

  python3 fetch.py live <받을 폴더> <신호 목록.json>      신호 목록 = [[종목, 초], …]. 12/27 ~ 1/1 의 그 종목들: 바이낸스 현물 1초 · 1분(없으면 선물 1분), 업비트 1분
  python3 fetch.py month <받을 폴더>                     12월의 바이낸스 현물 1분(날마다)과 업비트 1분(달마다): 현물이 있는 원화 종목 모두

다시 돌리면 받은 것은 건너뛴다. 없는 파일(404)은 <이름>.none 으로 적어 둔다. 급락 연구 열 종목은 어느 쪽에서도 받지 않는다(1/14 까지).
"""
import json
import os
import ssl
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "pilot"))
import ob_live as ol  # noqa: E402

BN, API, UP, UPI = "https://data.binance.vision/data/", "https://data-api.binance.vision/api/v3/", "https://crix-data.upbit.com/candle/", "https://api.upbit.com/v1/"
LIVE_DAYS, TAIL = ["2026-12-%d" % d for d in range(27, 32)], (1798761600, 1798768200)      # TAIL = 1/1 00:00 ~ 01:50 UTC: 날 파일이 아직 없어 조회로 받는다
MONTH_DAYS = ["2026-11-30"] + ["2026-12-%02d" % d for d in range(1, 29)]
ctx = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or ("/root/.ccr/ca-bundle.crt" if os.path.exists("/root/.ccr/ca-bundle.crt") else None))
gate, last = threading.Lock(), [0.0]


def get(url, slow=False):
    """→ 내용. 없으면(404) None. slow = 업비트 조회(초당 8번 밑으로)."""
    why = None
    for k in range(6):
        if slow:
            with gate:
                wait = last[0] + 0.13 - time.time()
                if wait > 0:
                    time.sleep(wait)
                last[0] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "*/*"}), timeout=30, context=ctx) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            why = e.code
            if e.code in (400, 404) or e.code == 403 and url.startswith(UP):      # 업비트 파일 창고는 없는 것에 403 을 준다
                return None
        except Exception as e:
            why = type(e).__name__
        time.sleep(1.0 + 2 * k)
    raise RuntimeError("받지 못함(%s) %s" % (why, url))


def save(job):
    path, url = job
    if os.path.exists(path) or os.path.exists(path + ".none"):
        return 0
    got = get(url)
    with open(path + ".tmp", "wb") as f:
        f.write(got or b"")
    os.replace(path + ".tmp", path if got is not None else path + ".none")
    return got is not None


def many(jobs, what):
    for d in {os.path.dirname(p) for p, _ in jobs}:
        os.makedirs(d, exist_ok=True)
    began = time.time()
    with ThreadPoolExecutor(12) as pool:
        n = sum(pool.map(save, jobs))
    print("%s: 받음 %d / %d · %.0f초" % (what, n, len(jobs), time.time() - began), flush=True)


def spot_symbols():
    return {s["symbol"] for s in json.loads(get(API + "ticker/price")) if s["symbol"].endswith("USDT")}


def tail(out, coin, step):
    """1/1 의 앞 시간: 바이낸스 현물의 step(1s · 1m) 봉을 조회로."""
    path = os.path.join(out, "bn" + step, "%s_tail.json" % coin)
    if os.path.exists(path):
        return
    rows, at = [], TAIL[0] * 1000
    while at < TAIL[1] * 1000:
        got = json.loads(get(API + "klines?symbol=%sUSDT&interval=%s&limit=1000&startTime=%d&endTime=%d" % (coin, step, at, TAIL[1] * 1000 - 1)) or b"[]")
        if not got:
            break
        rows += got
        at = got[-1][6] + 1
    with open(path, "w") as f:
        json.dump(rows, f)


def live(out, signals):
    with open(signals) as f:
        coins = sorted({m.split("-", 1)[1] for m, _t in json.load(f)})
    assert not {"KRW-" + c for c in coins} & set(ol.BLIND_MARKETS), "급락 연구 열 종목은 받지 않는다"
    have = spot_symbols()
    spot = {c for c in coins if c + "USDT" in have}
    bn = lambda kind, c, step, d: BN + "%s/daily/klines/%sUSDT/%s/%sUSDT-%s-%s.zip" % (kind, c, step, c, step, d)      # noqa: E731
    at = lambda *p: os.path.join(out, *p)      # noqa: E731
    many([(at("bn1s", "%s_%s.zip" % (c, d)), bn("spot", c, "1s", d)) for c in spot for d in LIVE_DAYS[1:]], "바이낸스 현물 1초")
    many([(at("bn1m", "%s_%s.zip" % (c, d)), bn("spot", c, "1m", d)) for c in spot for d in LIVE_DAYS], "바이낸스 현물 1분")
    spot = {c for c in spot if any(os.path.exists(at("bn1m", "%s_%s.zip" % (c, d))) for d in LIVE_DAYS)}      # 이름은 남아 있어도 거래가 끝난 것은 뺀다
    many([(at("perp1m", "%s_%s.zip" % (c, d)), bn("futures/um", c, "1m", d)) for c in coins if c not in spot for d in LIVE_DAYS], "바이낸스 선물 1분")
    many([(at("up1m", "%s_%s.zip" % (c, d)), UP + "KRW-%s/daily/1m/2026/KRW-%s_candle-1m_%s.zip" % (c, c, d.replace("-", ""))) for c in coins + ["USDT"] for d in LIVE_DAYS], "업비트 1분")
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda job: tail(out, *job), [(c, s) for c in sorted(spot) for s in ("1s", "1m")]))
    for c in coins + ["USDT"]:
        path = at("up1m", "%s_tail.json" % c)
        if not os.path.exists(path):
            got = get(UPI + "candles/minutes/1?market=KRW-%s&count=110&to=2027-01-01T01:50:00Z" % c, slow=True)
            with open(path, "wb") as f:
                f.write(got or b"[]")
    with open(at("coins.json"), "w") as f:
        json.dump({"spot": sorted(spot), "perp": sorted({p.split("_")[0] for p in os.listdir(at("perp1m")) if p.endswith(".zip")}) if os.path.isdir(at("perp1m")) else [], "all": coins}, f)


def month(out):
    have = spot_symbols()
    listed = [x["market"] for x in json.loads(get(UPI + "market/all", slow=True)) if x["market"].startswith("KRW-")]
    coins = sorted(m[4:] for m in listed if m[4:] + "USDT" in have and m not in ol.BLIND_MARKETS)
    at = lambda *p: os.path.join(out, *p)      # noqa: E731
    many([(at("up1m", "%s_%s.zip" % (c, ym)), UP + "KRW-%s/monthly/1m/2026/KRW-%s_candle-1m_%s.zip" % (c, c, ym)) for c in coins + ["USDT"] for ym in ("202611", "202612")], "업비트 1분(달)")
    many([(at("bn1m", "%s_%s.zip" % (c, d)), BN + "spot/daily/klines/%sUSDT/1m/%sUSDT-1m-%s.zip" % (c, c, d)) for c in coins for d in MONTH_DAYS], "바이낸스 현물 1분(날)")
    with open(at("coins.json"), "w") as f:
        json.dump({"spot": coins, "listed": len(listed)}, f)


if __name__ == "__main__":
    {"live": live, "month": month}[sys.argv[1]](*sys.argv[2:])
