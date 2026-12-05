#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""녹화분에서 급락 구간만 잘라 오래 보관한다 (고문 판정 2026-12-04 ①, 녹화 항목).

왜: 녹화기(ws_recorder.py)는 data/ws/<날짜>/ 를 10일 지나면 지운다(--retain-days 10). 연구에 필요한 것은 급락 앞뒤뿐이므로,
    하루에 한 번 그 구간만 잘라 data/ws_clips/ 에 압축해 둔다. 녹화기 코드는 고치지 않는다. 녹화기의 정리 작업은
    data/ws 안의 날짜 폴더(이름 10자)만 지우므로 data/ws_clips 는 지워지지 않는다.

급락 [연구 정의와 같다 — reports/rebound_features_2026-12/events.py]
    업비트 1분봉(공개 API)을 분 격자로 펴서(무거래 분은 직전 종가) 15분 수익 ≤ −3%, 직전 15분 중 10분 이상 거래,
    같은 종목 60분 안 재발은 같은 사건(시작 기준). 사건 시작 t0 기준 앞 30분 ~ 뒤 90분을 자른다.
자르는 법
    녹화 파일(data/ws/<날짜>/<시>.jsonl.gz)을 한 줄씩 읽는다(메모리를 거의 쓰지 않는다). 시 파일마다 구간 자르기에서 한 번, 체결 보관에서 한 번 읽는다.
    그 종목의 줄('"code":"<종목>"')과 _meta 줄(연결·끊김·하트비트 — 빈 구간을 가리는 데 필요)을 recv_ts(수신 시각)로 골라 담는다.
    같은 종목의 구간이 겹치거나 붙으면 하나로 합쳐 한 파일에 쓴다(같은 줄을 두 번 저장하지 않는다 — 녹화 종목은 하루 수십 번 급락한다).
    결과: data/ws_clips/<종목>_<첫 사건 YYYYMMDDTHHMM>.jsonl.gz (원래 줄 그대로) + data/ws_clips/index.csv (합친 구간마다 한 줄, 그 안의 사건 시각들)
    날마다 data/ws_clips/done_<날짜>.json 을 남겨 같은 날을 다시 하지 않는다.
그날의 체결 줄 전부 [고문 판정 2026-12-05 ③ 4]
    급락이 있든 없든, 그날(UTC 00 ~ 23시 파일)의 체결 줄(녹화 종목 전부)과 _meta 줄을 data/ws_clips/trades_<날짜>.jsonl.gz 로 따로 보관한다.
    답은 판단 시점 뒤 240분을 봐야 하는데 잘라 둔 구간은 뒤 90분뿐이다. 체결 줄에는 best_bid/ask 가 실려 있어 손절·미도달을 실제 매수 1호가로
    계산할 수 있고, 종목이 거래지원 종료돼 공식 파일이 사라져도 답을 낼 수 있다. 호가 줄은 담지 않는다(하루 수십 MB).
언제
    날 D 의 구간은 D+1 01:29 UTC 까지 걸치므로, D+1 의 02 시 파일이 생긴 뒤(= 03:00 UTC 이후)에만 D 를 처리한다.
    아직 처리하지 않은 날이 디스크에 남아 있으면 모두 처리한다(밀린 날 따라잡기). 디스크 여유가 3GB 아래면 쓰지 않는다.
사용 (서버, 하루 한 번 — 설치 명령은 고문이 준다. 배포 버튼 아님)
    python3 ws_crash_clip.py --markets KRW-PIEVERSE,KRW-SANC,...      처리할 날을 찾아 모두 처리
    python3 ws_crash_clip.py --markets ... --day 2026-12-04            그날만 (이미 했으면 건너뜀, --force 로 다시)
    python3 ws_crash_clip.py --dry-run --markets ...                   급락 목록과 자를 구간만 출력
표준 라이브러리만 쓴다."""
import argparse
import csv
import datetime as dt
import gzip
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.join(HERE, "data", "ws")
CLIPS = os.path.join(HERE, "data", "ws_clips")
UTC = dt.timezone.utc
DROP, LOOK, MIN_TRADED, CLUSTER = -0.03, 15, 10, 60
BEFORE, AFTER = 30, 90                       # 분
MIN_FREE_GB = 3.0
INDEX_COLS = ["market", "events_t0_utc", "events_r15", "start_utc", "end_utc", "lines", "trade", "orderbook", "meta", "disconnects",
              "first_recv_utc", "last_recv_utc", "missing_hour_files", "file"]


def http_get(url, tries=5):
    last = "?"
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "ws-crash-clip/1.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            last = "HTTP %s" % e.code
            if e.code not in (429, 500, 502, 503, 504):
                break
        except Exception as e:
            last = type(e).__name__
        time.sleep(1.0 + k)
    raise RuntimeError("조회 실패 (%s) %s" % (last, url.split("?")[0]))


def minute(ts):
    return int(ts.timestamp() // 60)


def iso(m):
    return dt.datetime.fromtimestamp(m * 60, tz=UTC).strftime("%Y-%m-%d %H:%M")


def candles(market, a, b, get=http_get):
    """[a, b) 분의 1분봉 → {분: (종가, 거래 있음)}. 업비트 공개 API, 200개씩 과거로."""
    out, cur = {}, b
    while cur > a:
        to = dt.datetime.fromtimestamp(cur * 60, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows = get("https://api.upbit.com/v1/candles/minutes/1?market=%s&count=200&to=%s" % (market, urllib.parse.quote(to))) or []
        if not rows:
            break
        oldest = cur
        for r in rows:
            t = minute(dt.datetime.strptime(r["candle_date_time_utc"][:16], "%Y-%m-%dT%H:%M").replace(tzinfo=UTC))
            if a <= t < b:
                out[t] = float(r["trade_price"])
            oldest = min(oldest, t)
        if oldest >= cur:
            break
        cur = oldest
        time.sleep(0.15)
    return out


def crashes(closes, a, b, day_a, day_b):
    """분 격자에서 급락 사건 시작들 [(t0, r15, traded15)] — t0 가 [day_a, day_b) 인 것만."""
    last_c, grid = None, {}
    for t in range(a, b):
        if t in closes:
            last_c = closes[t]
            grid[t] = (last_c, True)
        elif last_c is not None:
            grid[t] = (last_c, False)
    out, last = [], -10 ** 9
    for t in range(day_a, day_b):
        g, g15 = grid.get(t), grid.get(t - LOOK)
        if not g or not g15:
            continue
        traded = sum(1 for s in range(t - LOOK + 1, t + 1) if grid.get(s, (0, False))[1])
        r15 = g[0] / g15[0] - 1
        if r15 <= DROP and traded >= MIN_TRADED and t - last >= CLUSTER:
            out.append((t, r15, traded))
            last = t
    return out


def hour_file(m):
    d = dt.datetime.fromtimestamp(m * 60, tz=UTC)
    return os.path.join(WS, d.strftime("%Y-%m-%d"), d.strftime("%H") + ".jsonl.gz")


def recv_ts(line):
    """줄에서 recv_ts 를 json 을 풀지 않고 꺼낸다 (녹화기는 구분자 없이 쓴다: ,"recv_ts":123)."""
    i = line.find('"recv_ts":')
    if i < 0:
        return None
    j = i + 10
    k = j
    while k < len(line) and (line[k].isdigit()):
        k += 1
    return int(line[j:k]) if k > j else None


def clip_day(day, markets, get=http_get, dry=False, log=print):
    """날 하나(UTC)를 처리한다 → 처리한 사건 목록(사전)."""
    day_a = minute(dt.datetime.combine(day, dt.time(), tzinfo=UTC))
    day_b = day_a + 1440
    found = []
    for mk in markets:
        closes = candles(mk, day_a - LOOK - 5, day_b, get=get)
        for t0, r15, traded in crashes(closes, day_a - LOOK - 5, day_b, day_a, day_b):
            found.append({"market": mk, "t0": t0, "r15": r15, "traded15": traded, "start": t0 - BEFORE, "end": t0 + AFTER + 1})
    log("%s: 급락 %d건 %s" % (day.isoformat(), len(found), " ".join("%s@%s" % (f["market"][4:], iso(f["t0"])[11:]) for f in found)))
    spans = []                                                   # 종목마다 겹치거나 붙은 구간을 합친다
    for mk in markets:
        for f in sorted((f for f in found if f["market"] == mk), key=lambda f: f["start"]):
            if spans and spans[-1]["market"] == mk and f["start"] <= spans[-1]["end"]:
                spans[-1]["end"] = max(spans[-1]["end"], f["end"])
                spans[-1]["events"].append(f)
            else:
                spans.append({"market": mk, "start": f["start"], "end": f["end"], "events": [f]})
    if dry or not found:
        for sp in spans:
            log("  자를 구간 %s %s ~ %s (사건 %d건)" % (sp["market"][4:], iso(sp["start"]), iso(sp["end"]), len(sp["events"])))
        return spans
    os.makedirs(CLIPS, exist_ok=True)
    hours = sorted({h for sp in spans for h in range((sp["start"] // 60) * 60, sp["end"], 60)})
    writers = {}
    for sp in spans:
        sp["file"] = "%s_%s.jsonl.gz" % (sp["market"], dt.datetime.fromtimestamp(sp["events"][0]["t0"] * 60, tz=UTC).strftime("%Y%m%dT%H%M"))
        sp.update({"lines": 0, "trade": 0, "orderbook": 0, "meta": 0, "disconnects": 0, "first": None, "last": None, "missing": []})
        writers[sp["file"]] = gzip.open(os.path.join(CLIPS, sp["file"] + ".part"), "wt", encoding="utf-8", compresslevel=6)
    try:
        for h in hours:
            path = hour_file(h)
            want = [sp for sp in spans if sp["start"] < h + 60 and sp["end"] > h]
            if not os.path.exists(path):
                for sp in want:
                    sp["missing"].append(iso(h)[:13])
                continue
            keys = [('"code":"%s"' % sp["market"], sp["start"] * 60000, sp["end"] * 60000, sp) for sp in want]
            with gzip.open(path, "rt", encoding="utf-8", errors="replace") as g:
                try:
                    for line in g:
                        is_meta = line.startswith('{"_meta"')
                        hit = [kk for kk in keys if is_meta or kk[0] in line]
                        if not hit:
                            continue
                        ts = recv_ts(line)
                        if ts is None:
                            continue
                        for code, a, b, sp in hit:
                            if a <= ts < b:
                                writers[sp["file"]].write(line if line.endswith("\n") else line + "\n")
                                sp["lines"] += 1
                                sp["first"] = ts if sp["first"] is None else sp["first"]
                                sp["last"] = ts
                                if is_meta:
                                    sp["meta"] += 1
                                    sp["disconnects"] += int('"_meta":"disconnect"' in line)
                                elif '"type":"trade"' in line:
                                    sp["trade"] += 1
                                elif '"type":"orderbook"' in line:
                                    sp["orderbook"] += 1
                except (EOFError, OSError):                     # 녹화 중이던 파일의 잘린 꼬리 — 읽힌 데까지
                    for sp in want:
                        sp["missing"].append(iso(h)[:13] + "(잘림)")
    finally:
        for w in writers.values():
            w.close()
    for sp in spans:
        os.replace(os.path.join(CLIPS, sp["file"] + ".part"), os.path.join(CLIPS, sp["file"]))
    idx = os.path.join(CLIPS, "index.csv")
    new = not os.path.exists(idx)
    ms = lambda x: "" if x is None else dt.datetime.fromtimestamp(x / 1000, tz=UTC).strftime("%Y-%m-%d %H:%M:%S")
    with open(idx, "a", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        if new:
            w.writerow(INDEX_COLS)
        for sp in spans:
            w.writerow([sp["market"], ";".join(iso(f["t0"]) for f in sp["events"]), ";".join("%.5f" % f["r15"] for f in sp["events"]), iso(sp["start"]),
                        iso(sp["end"]), sp["lines"], sp["trade"], sp["orderbook"], sp["meta"], sp["disconnects"], ms(sp["first"]), ms(sp["last"]),
                        ";".join(sp["missing"]), sp["file"]])
    for sp in spans:
        log("  %s %s ~ %s (사건 %d건): %d줄 (체결 %d, 호가 %d, 메타 %d, 끊김 %d)%s" % (
            sp["market"][4:], iso(sp["start"]), iso(sp["end"])[11:], len(sp["events"]), sp["lines"], sp["trade"], sp["orderbook"], sp["meta"],
            sp["disconnects"], " — 없는 시 파일: " + ", ".join(sp["missing"]) if sp["missing"] else ""))
    return spans


def keep_trades(day, markets, log=print):
    """그날(UTC)의 체결 줄(녹화 종목)과 _meta 줄을 data/ws_clips/trades_<날짜>.jsonl.gz 로 보관한다 → {file, trade, meta, missing}.
    시 파일이 하나도 없으면 파일을 만들지 않는다(file = None)."""
    day_a = minute(dt.datetime.combine(day, dt.time(), tzinfo=UTC))
    name = "trades_%s.jsonl.gz" % day.isoformat()
    info = {"file": name, "trade": 0, "meta": 0, "missing": []}
    codes = ['"code":"%s"' % m for m in markets]
    os.makedirs(CLIPS, exist_ok=True)
    part = os.path.join(CLIPS, name + ".part")
    with gzip.open(part, "wt", encoding="utf-8", compresslevel=6) as w:
        for h in range(day_a, day_a + 1440, 60):
            path = hour_file(h)
            if not os.path.exists(path):
                info["missing"].append(iso(h)[:13])
                continue
            with gzip.open(path, "rt", encoding="utf-8", errors="replace") as g:
                try:
                    for line in g:
                        if line.startswith('{"_meta"'):
                            info["meta"] += 1
                        elif '"type":"trade"' in line and any(c in line for c in codes):
                            info["trade"] += 1
                        else:
                            continue
                        w.write(line if line.endswith("\n") else line + "\n")
                except (EOFError, OSError):                     # 녹화 중이던 파일의 잘린 꼬리 — 읽힌 데까지
                    info["missing"].append(iso(h)[:13] + "(잘림)")
    if len(info["missing"]) == 24 and not info["trade"] and not info["meta"]:
        os.remove(part)
        info["file"] = None
    else:
        os.replace(part, os.path.join(CLIPS, name))
    log("%s: 체결 보관 %s — 체결 %d줄, 메타 %d줄%s" % (day.isoformat(), info["file"] or "없음(시 파일 없음)", info["trade"], info["meta"],
                                               " — 없는 시 파일 %d개" % len(info["missing"]) if info["missing"] else ""))
    return info


def ready_days(now):
    """처리할 수 있는 날: data/ws 에 있고, 아직 done 표시가 없고, 다음 날 02 시 파일이 이미 닫혔을(03:00 UTC 지남) 날."""
    if not os.path.isdir(WS):
        return []
    out = []
    for name in sorted(os.listdir(WS)):
        if len(name) != 10:
            continue
        try:
            d = dt.date.fromisoformat(name)
        except ValueError:
            continue
        if os.path.exists(os.path.join(CLIPS, "done_%s.json" % name)):
            continue
        if now >= dt.datetime.combine(d + dt.timedelta(days=1), dt.time(3), tzinfo=UTC):
            out.append(d)
    return out


def main(argv=None, get=http_get, now=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--markets", required=True, help="녹화 중인 종목들 (쉼표로)")
    ap.add_argument("--day", help="이 날(UTC, YYYY-MM-DD)만")
    ap.add_argument("--force", action="store_true", help="--day 와 함께: 이미 한 날도 다시 (index.csv 에 줄이 한 번 더 붙는다)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    markets = [m.strip() for m in a.markets.split(",") if m.strip()]
    now = now or dt.datetime.now(UTC)
    free = shutil.disk_usage(os.path.dirname(WS) if os.path.isdir(os.path.dirname(WS)) else HERE).free / 1e9
    if free < MIN_FREE_GB and not a.dry_run:
        print("디스크 여유 %.1fGB < %.1fGB — 쓰지 않고 끝냄" % (free, MIN_FREE_GB))
        return 1
    days = [dt.date.fromisoformat(a.day)] if a.day else ready_days(now)
    if a.day and os.path.exists(os.path.join(CLIPS, "done_%s.json" % a.day)) and not a.force and not a.dry_run:
        print("%s 는 이미 처리함 — 건너뜀 (--force 로 다시)" % a.day)
        return 0
    if not days:
        print("처리할 날 없음 (%s UTC)" % now.strftime("%Y-%m-%d %H:%M"))
        return 0
    for d in days:
        spans = clip_day(d, markets, get=get, dry=a.dry_run)
        if not a.dry_run:
            os.makedirs(CLIPS, exist_ok=True)
            trades = keep_trades(d, markets)
            with open(os.path.join(CLIPS, "done_%s.json" % d.isoformat()), "w", encoding="utf-8") as fh:
                json.dump({"day": d.isoformat(), "done_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "markets": markets, "trades": trades,
                           "clips": [{"market": sp["market"], "events_t0": [f["t0"] for f in sp["events"]], "file": sp.get("file"), "lines": sp.get("lines"),
                                      "missing": sp.get("missing")} for sp in spans]}, fh, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
