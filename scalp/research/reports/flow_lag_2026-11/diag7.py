# -*- coding: utf-8 -*-
"""7일 체결 진단 (고문 판정 2026-11-25 ① — 판정 아님). 최근 7일의 시나리오 1 주 정의 사건마다 실제 체결을 받아
신호봉의 매수 주도 비중, 체결 건수, 가장 큰 1건의 비중, 진입 뒤 10초 동안의 매수 주도(BID) 체결 평균가와 다음 봉 시가의 차이를 낸다.
업비트는 체결 기록을 7일만 준다 — 돌린 시점의 최근 7일이고, 연구 구간(~2026-11-20) 뒤의 날이 섞인다. 판정에 쓰지 않는다.
대상 = 이번 달 바스켓 종목 가운데 지금 가격에서 호가 한 칸 ≤ 15bp 인 것 (7일 동안 가격대가 바뀐 종목은 분마다 다시 본다).
사건 정의는 study.py 의 주 정의와 같다(직전 1440분의 99.5 백분위를 처음 넘은 봉 / 60분 범위 1% 이내 / 봉 등락 max(0.1%, 한 칸) 이내 / 15분 묶음).
사용: diag7.py REPO DATA OUT"""
import datetime as dt
import importlib.util
import json
import statistics
import sys
import time
import urllib.parse
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as swv

REPO, DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
OUT.mkdir(parents=True, exist_ok=True)
spec = importlib.util.spec_from_file_location("forward_watch", str(REPO / "scalp/research/forward_watch.py"))
FW = importlib.util.module_from_spec(spec)
spec.loader.exec_module(FW)
AM = FW.AM
UTC = dt.timezone.utc
TICK_TABLE = ((2000000, 1000.0), (1000000, 1000.0), (500000, 500.0), (100000, 100.0), (50000, 50.0), (10000, 10.0), (5000, 5.0), (1000, 1.0), (100, 1.0),
              (10, 0.1), (1, 0.01), (0.1, 0.001), (0.01, 0.0001), (0.001, 0.00001), (0.0001, 0.000001), (0.0, 0.0000001))
DAYS, COOL = 7, 15


def tick_of(price):
    out = np.full(np.shape(price), np.nan)
    for lo, t in reversed(TICK_TABLE):
        out = np.where(price >= lo, t, out)
    return out


def get(url):
    time.sleep(0.25)
    return AM.http_get(url)


now = int(time.time() // 60) - 3                             # 막 닫힌 봉까지
T0 = now - (DAYS + 1) * 1440 - 120
N = now - T0
iso = lambda t: dt.datetime.fromtimestamp(t * 60, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
baskets = json.loads((DATA / "baskets.json").read_text(encoding="utf-8"))
ym = dt.datetime.fromtimestamp(now * 60, tz=UTC).strftime("%Y-%m")
members = baskets[ym]
px = {r["market"]: float(r["trade_price"]) for r in get(AM.UPBIT + "/v1/ticker?markets=" + ",".join(members))}
targets = [m for m in members if float(tick_of(px[m])) / px[m] <= 0.0015]
print("이번 달(%s) 바스켓 %d종목 중 지금 호가 한 칸 ≤ 15bp: %s" % (ym, len(members), " ".join(m[4:] for m in targets)), flush=True)


def candles(m):
    rows, cur = {}, now + 1
    while cur > T0:
        got = get(AM.UPBIT + "/v1/candles/minutes/1?market=%s&count=200&to=%s" % (m, urllib.parse.quote(iso(cur))))
        if not got:
            break
        for r in got:
            t = int(dt.datetime.strptime(r["candle_date_time_utc"][:16], "%Y-%m-%dT%H:%M").replace(tzinfo=UTC).timestamp() // 60)
            rows[t] = (r["opening_price"], r["high_price"], r["low_price"], r["trade_price"], r["candle_acc_trade_price"])
        cur = min(rows)
        if len(got) < 200:
            break
    return rows


def events(rows):
    O, H, L, C = (np.full(N, np.nan) for _ in range(4))
    V = np.zeros(N)
    last = None
    for i in range(N):
        r = rows.get(T0 + i)
        if r:
            O[i], H[i], L[i], C[i], V[i] = r
            last = r[3]
        elif last is not None:
            O[i] = H[i] = L[i] = C[i] = last
    q = np.full(N, np.nan)
    q[1440:] = np.percentile(swv(V, 1440)[:-1], 99.5, axis=1)
    over = (V >= q) & (V > 0)
    prev = np.concatenate(([False], over[:-1]))
    hi, lo = np.full(N, np.nan), np.full(N, np.nan)
    hi[59:], lo[59:] = swv(H, 60).max(1), swv(L, 60).min(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        tbp = tick_of(C) / C
        ret = C / np.concatenate(([np.nan], C[:-1])) - 1
        cond = over & ~prev & ((hi - lo) / lo <= 0.01) & (np.abs(ret) <= np.maximum(0.001, tbp)) & (tbp <= 0.0015)
    cond[:N - DAYS * 1440] = False
    cond[N - 2:] = False                                     # 다음 봉이 있어야 한다
    out, lastev = [], -10 ** 9
    for i in np.where(cond)[0].tolist():
        if i - lastev >= COOL:
            out.append(i)
            lastev = i
    return out, O, C, V


rows_out = []
for m in targets:
    rows = candles(m)
    ev, O, C, V = events(rows)
    base_day = dt.datetime.fromtimestamp(max(rows) * 60, tz=UTC).date()
    print("%s 사건 %d" % (m[4:], len(ev)), flush=True)
    for i in ev:
        t = T0 + i
        try:
            tr = FW.ticks(m, t * 60000, (t + 1) * 60000 + 10000, base_day, get=get)
        except Exception as exc:
            rows_out.append({"종목": m[4:], "신호 시각(UTC)": iso(t)[:16].replace("T", " "), "오류": "%s: %s" % (type(exc).__name__, exc)})
            continue
        bar = [x for x in tr if x[0] < (t + 1) * 60000]
        nxt = [x for x in tr if x[0] >= (t + 1) * 60000]
        val = sum(p * v for _ts, p, v, _s in bar)
        row = {"종목": m[4:], "신호 시각(UTC)": iso(t)[:16].replace("T", " "), "봉 거래대금": V[i], "체결로 본 거래대금": val, "체결 건수": len(bar)}
        if bar and val > 0:
            row["매수 주도 비중"] = sum(p * v for _ts, p, v, s in bar if s == "BID") / val
            row["가장 큰 1건 비중"] = max(p * v for _ts, p, v, _s in bar) / val
        bid = [(p, v) for _ts, p, v, s in nxt if s == "BID"]
        nxt_open = O[i + 1] if (T0 + i + 1) in rows else None
        row["진입 뒤 10초 체결 건수"] = len(nxt)
        if bid and nxt_open:
            avg = sum(p * v for p, v in bid) / sum(v for _p, v in bid)
            row["진입 뒤 10초 매수 체결 평균가 − 다음 봉 시가"] = avg / nxt_open - 1
            row["호가 한 칸 ÷ 가격"] = float(tick_of(nxt_open)) / nxt_open
        row["다음 봉에 거래 있음"] = int(nxt_open is not None)
        rows_out.append(row)

(OUT / "diag7_events.json").write_text(json.dumps(rows_out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
good = [r for r in rows_out if "오류" not in r]
pct = lambda v, d=1: "-" if v is None else ("%." + str(d) + "f%%") % (100 * v)
med = lambda key, rs: statistics.median([r[key] for r in rs if key in r]) if any(key in r for r in rs) else None
bp = lambda v: "-" if v is None else "%+.1fbp" % (1e4 * v)
R = ["## 7일 체결 진단 (판정 아님)", "",
     "돌린 때 %s UTC 기준 최근 7일. 대상 %s. 사건 %d건(체결을 못 받은 것 %d건)." % (iso(now)[:16].replace("T", " "), ", ".join(m[4:] for m in targets), len(rows_out), len(rows_out) - len(good)),
     "매수 주도 = 체결 기록의 ask_bid 가 BID 인 체결(2026-08 연구에서 확인한 부호 규약). 중앙값이다.", "",
     "| 종목 | 사건 | 신호봉 체결 건수 | 매수 주도 비중 | 가장 큰 1건 비중 | 다음 봉에 거래 없음 | 진입 뒤 10초에 매수 체결 없음 | 진입 뒤 10초 매수 체결 평균가 − 다음 봉 시가 | 호가 한 칸 |", "|---|---|---|---|---|---|---|---|---|"]
for name in ["전체"] + [m[4:] for m in targets]:
    rs = [r for r in good if name == "전체" or r["종목"] == name]
    if not rs:
        continue
    key = "진입 뒤 10초 매수 체결 평균가 − 다음 봉 시가"
    R.append("| %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (
        name, len(rs), "%g" % med("체결 건수", rs), pct(med("매수 주도 비중", rs)), pct(med("가장 큰 1건 비중", rs)),
        pct(sum(1 for r in rs if not r["다음 봉에 거래 있음"]) / len(rs), 0), pct(sum(1 for r in rs if key not in r) / len(rs), 0), bp(med(key, rs)), bp(med("호가 한 칸 ÷ 가격", rs)).lstrip("+")))
hi = [r for r in good if r.get("매수 주도 비중") is not None]
if hi:
    share = [r["매수 주도 비중"] for r in hi]
    R += ["", "매수 주도 비중이 60%% 이상인 사건 %d건, 40%% 이하 %d건, 그 사이 %d건 (비중을 잴 수 있던 %d건 중)." % (
        sum(1 for s in share if s >= 0.6), sum(1 for s in share if s <= 0.4), sum(1 for s in share if 0.4 < s < 0.6), len(share))]
diff = [abs(r["체결로 본 거래대금"] / r["봉 거래대금"] - 1) for r in good if r.get("봉 거래대금")]
if diff:
    R += ["받은 체결의 거래대금 합이 봉의 거래대금과 1%% 넘게 다른 사건: %d건 (체결을 다 받았는지 보는 확인)." % sum(1 for d in diff if d > 0.01)]
R += [""]
(OUT / "diag7.md").write_text("\n".join(R), encoding="utf-8")
print("\n".join(R))
