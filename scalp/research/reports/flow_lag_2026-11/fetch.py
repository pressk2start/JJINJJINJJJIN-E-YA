# -*- coding: utf-8 -*-
"""고문 판정 2026-11-25 ① 의 자료를 받는다 (업비트 공개 시세만).
 1) OUT/markets.json   지금 상장된 KRW 종목 (거래지원이 끝난 종목은 여기에 없다 — 받을 수 없다)
 2) OUT/daily.json     종목별 일봉 거래대금 (2025-10-01 ~ 2026-11-20, UTC 날짜)
 3) OUT/baskets.json   달마다 1일 기준 직전 30일 거래대금 상위 30종목 (스테이블 제외)
 4) OUT/m1/<종목>_<시작>_<끝>.jsonl.gz   바스켓에 든 달(과 그 전날 하루)의 1분봉. 한 줄 = [[분, 시가, 고가, 저가, 종가, 거래량, 거래대금], ...]
    2025-11-21 00:00 UTC 이전의 1분봉은 저장하지 않는다(확인용으로 남겨 둔 구간).
다시 돌리면 받은 곳부터 잇는다.  사용: fetch.py OUT [동시 수]"""
import datetime as dt
import gzip
import json
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

OUT = Path(sys.argv[1])
THREADS = int(sys.argv[2]) if len(sys.argv) > 2 else 8
UTC = dt.timezone.utc
DATA_START, DATA_END = dt.date(2025, 11, 21), dt.date(2026, 11, 21)          # 1분봉: 시작 포함, 끝 제외
DAILY_START = dt.date(2025, 10, 1)
MONTHS = [dt.date(2025, 11, 1)] + [dt.date(2025 if m == 12 else 2026, m, 1) for m in (12, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11)]
BASKET_N, LOOKBACK = 30, 30
STABLE = {"USDT", "USDC", "DAI", "TUSD", "BUSD", "USD1", "USDS", "USDE", "FDUSD", "PYUSD", "USDP", "JPYC", "EURC", "RLUSD", "USDG"}   # 법정화폐에 묶인 것. 금에 묶인 XAUT 는 스테이블로 보지 않는다
(OUT / "m1").mkdir(parents=True, exist_ok=True)
gate, nxt, count = threading.Lock(), [0.0], [0]
minute = lambda d: int(dt.datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp() // 60)
iso = lambda t: dt.datetime.fromtimestamp(t * 60, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def get(url):
    last = "?"
    for k in range(10):
        with gate:                                           # 전체 초당 8회 이하
            wait = nxt[0] - time.time()
            if wait > 0:
                time.sleep(wait)
            nxt[0] = max(time.time(), nxt[0]) + 0.125
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "candle-fetch/1.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                body, rem = r.read(), r.headers.get("Remaining-Req", "")
            if "sec=" in rem and int(rem.split("sec=")[1].split(";")[0]) <= 1:      # 한도가 거의 찼으면 잠깐 쉰다
                with gate:
                    nxt[0] = max(nxt[0], time.time() + 0.6)
            return json.loads(body)
        except urllib.error.HTTPError as exc:
            last = "HTTP %s" % exc.code
            if exc.code not in (429, 500, 502, 503, 504):
                break
        except Exception as exc:
            last = type(exc).__name__
        time.sleep(1.0 + k)
    raise RuntimeError("조회 실패 (%s) %s" % (last, url))


def load(name, make):
    f = OUT / name
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    v = make()
    f.write_text(json.dumps(v, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return v


def markets():
    got = get("https://api.upbit.com/v1/market/all?is_details=true")
    return {r["market"]: {"name": r.get("korean_name"), "event": r.get("market_event")} for r in got if r["market"].startswith("KRW-")}


def daily_one(m):
    cur, out = DATA_END, {}
    while cur > DAILY_START:
        got = get("https://api.upbit.com/v1/candles/days?market=%s&count=200&to=%s" % (m, urllib.parse.quote(cur.strftime("%Y-%m-%dT00:00:00Z"))))
        if not got:
            break
        for r in got:
            d = r["candle_date_time_utc"][:10]
            if DAILY_START.isoformat() <= d < DATA_END.isoformat():
                out[d] = r["candle_acc_trade_price"]
        cur = min(dt.date.fromisoformat(r["candle_date_time_utc"][:10]) for r in got)
        if len(got) < 200:
            break
    return m, out


def baskets(daily):
    out = {}
    for d0 in MONTHS:
        days = [(d0 - dt.timedelta(days=k)).isoformat() for k in range(1, LOOKBACK + 1)]
        val = {m: sum(v.get(d, 0.0) for d in days) for m, v in daily.items() if m[4:] not in STABLE}
        rank = sorted((m for m in val if val[m] > 0), key=lambda m: (-val[m], m))
        out[d0.strftime("%Y-%m")] = rank[:BASKET_N]
    return out


def spans(bk):
    """종목 → [(시작 분, 끝 분)] : 바스켓에 든 달과 그 전날 하루. 이어지는 달은 한 구간으로 묶는다."""
    need = {}
    for ym, ms in bk.items():
        y, mo = int(ym[:4]), int(ym[5:])
        a = dt.date(y, mo, 1)
        b = dt.date(y + (mo == 12), mo % 12 + 1, 1)
        a, b = max(a - dt.timedelta(days=1), DATA_START), min(b, DATA_END)
        if a < b:
            for m in ms:
                need.setdefault(m, []).append((minute(a), minute(b)))
    out = {}
    for m, sp in need.items():
        sp.sort()
        merged = [list(sp[0])]
        for a, b in sp[1:]:
            if a <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        out[m] = [tuple(x) for x in merged]
    return out


def one(job):
    m, t0, t1 = job
    f = OUT / "m1" / ("%s_%s_%s.jsonl.gz" % (m, iso(t0)[:10], iso(t1)[:10]))
    cur, n = t1, 0
    if f.exists():
        try:
            with gzip.open(f, "rt") as g:
                for line in g:
                    try:
                        rows = json.loads(line)
                    except ValueError:
                        continue
                    if rows:
                        cur, n = min(cur, min(r[0] for r in rows)), n + len(rows)
        except (EOFError, OSError):                          # 끊겨서 잘린 꼬리 — 읽힌 데까지 잇는다
            pass
    done = f.with_suffix(".done")
    while cur > t0 and not done.exists():
        got = get("https://api.upbit.com/v1/candles/minutes/1?market=%s&count=200&to=%s" % (m, urllib.parse.quote(iso(cur))))
        rows, oldest = [], cur
        for r in got or []:
            t = int(dt.datetime.strptime(r["candle_date_time_utc"][:16], "%Y-%m-%dT%H:%M").replace(tzinfo=UTC).timestamp() // 60)
            if t < cur:
                oldest = min(oldest, t)
                if t >= t0:                                  # 구간 앞의 봉은 저장하지 않는다
                    rows.append([t, r["opening_price"], r["high_price"], r["low_price"], r["trade_price"], r["candle_acc_trade_volume"], r["candle_acc_trade_price"]])
        if rows:
            with gzip.open(f, "at") as g:
                g.write(json.dumps(rows) + "\n")
            n += len(rows)
        with gate:
            count[0] += 1
            if count[0] % 2000 == 0:
                print("  조회 %d" % count[0], flush=True)
        if oldest >= cur or len(got or []) < 200:
            break                                            # 더 없음 (상장 전)
        cur = oldest
    done.write_text("%d\n" % n)
    print("%s %s~%s 1분봉 %d개" % (m[4:], iso(t0)[:10], iso(t1)[:10], n), flush=True)


mk = load("markets.json", markets)
print("KRW 종목 %d개" % len(mk), flush=True)


def all_daily():
    with ThreadPoolExecutor(THREADS) as ex:
        return dict(ex.map(daily_one, sorted(mk)))


daily = load("daily.json", all_daily)
bk = load("baskets.json", lambda: baskets(daily))
for ym, ms in bk.items():
    print(ym, " ".join(m[4:] for m in ms), flush=True)
jobs = [(m, a, b) for m, sp in sorted(spans(bk).items()) for a, b in sp]
print("바스켓에 한 번이라도 든 종목 %d개, 받을 구간 %d개, 종목·분 합계 %s" % (len({j[0] for j in jobs}), len(jobs), format(sum(b - a for _m, a, b in jobs), ",")), flush=True)
with ThreadPoolExecutor(THREADS) as ex:
    list(ex.map(one, sorted(jobs, key=lambda j: j[1] - j[2])))
print("끝 — 조회 %d회" % count[0], flush=True)
