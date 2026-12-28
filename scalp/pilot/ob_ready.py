#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""ob_ready — 호가 실매매를 켜기 전과 돌리는 동안 쓰는 것들. **실제 주문은 내지 않는다.** 표준 라이브러리만 쓴다.

  python3 ob_ready.py baseline
      종목마다의 '평소' 를 새로 낸다 — 지금 호가가 평소보다 사자 쪽으로 기울었는지, 거래가 평소보다 붙었는지를 재는 자다.
      날마다 09:20 KST 에 ob-baseline.timer 가 부르고, start_live.sh 도 켤 때 한 번 부른다.
      **살 종목을 여기서 고르지 않는다.** 돌고 있는 ob_pilot 이 1분마다 직전의 값으로 정한다(FIT, ob_pilot 맨 위 4). 사용자 결정(2026-12-26):
      "10종목이던 20종목이던 고정하지 말고 변동되도록", "9시 기준으로 초기화되는 걸 고르는 게 아니라 직전 얼마동안 어떤 거래량 이런 걸 체크해야".
      직전 조건의 값(결과를 보기 전에 정함. 12/26 에 시간대마다 몇 종목이 맞는지만 세어 보았다 — 가운데 7, 가장 적을 때 3, 기존 10종목 빼고):
        · value24 10억 원: 하루 거래가 이보다 적으면 주문 몇 개에 호가가 흔들린다.
        · range 3%: ±2% 에 4시간 안에 닿는 일이 절반쯤 되는 움직임이다(무작위 걸음이면 고가와 저가의 차이가 2.8%). 덜 움직이면 시간만 채우고 비용만 낸다.
        · spread30 0.25%: 예전 10종목의 실매매는 살 때 평균 0.29% 였다.
      평소를 내는 종목: 원화 전 종목에서 SKIP(아래)과 유의 종목(거래지원이 끝날 수 있다)을 빼고, 우리 호가 기록이 최근 BASE_DAYS 일에 16시간 이상인 것.
      평소의 정의는 연구와 같고, 경계를 정한 날이 다르다(→ version 'auto-YYYYMMDD'):
        · bid_chg · ask_chg · share5 의 분위 표(101개), 그 표로 낸 점수의 33.3 · 66.7 백분위.
        · '거래 많음' 경계: 업비트 공개 30분봉(끝난 것 최근 200개, 4일 남짓)의 거래대금 66.7 백분위.
        · hl: 최근 4시간의 반시간마다 고가 · 저가. 막 켠 ob_pilot 도 직전 4시간의 움직임을 바로 알게 한다.
      기록은 실매매 프로그램이 전 종목에 대해 적어 둔 것이다(12/26 까지는 ob-watch 가 60종목을 따로 적었다 — 있으면 같이 쓴다). 값이 그 뒤 어떻게 됐는지는 세지 않는다.
      낼 종목이 없거나, 신호가 어느 종목에서도 MIN_SIGNAL_PCT 를 못 넘거나, 중간에 탈이 나면 쓰던 것을 그대로 둔다.
      설정의 markets · fit · version · made 만 바꾼다. 돌고 있는 ob_pilot 이 알아서 새로 읽는다. 오늘(UTC) 것이 있으면 새로 내지 않는다.
      끝으로, 평소를 내는 데 다 쓴 판단 줄(decisions_*.jsonl)을 눌러 둔다(pack) — 전 종목의 값이 분마다 있어 나중에 되짚어 볼 때 쓴다(사용자 12/27).

  python3 ob_ready.py blind on|off
      있는 점수 설정에서 그 구간의 매매(pilot.blind_ok)만 켜고 끈다. 경계와 version 은 그대로다. 다시 띄워야 적용된다.
      사용자 결정 2026-12-22: "그 기간에도 매매". 그 기간에는 매매 규칙을 바꾸지 않기로 적어 두었으나 다섯 번 바꿨다:
      12/24 ±2% · 4시간(쓰기 세션이 권함), 12/26 낮 식으면 팔기(사용자 "움직임이 둔화되면 수수료 이상의 작은 수익에서도 팔게")와 위의 직전 조건으로 종목 정하기,
      12/26 밤 식으면 팔기 대신 꼭대기를 따라가다 꺾이면 팔기(사용자 "올라가고 있다 꺾이면 팔고 … 힘이 붙으면 놔둬야지"),
      12/27 밤 급등을 뒤늦게 타지 않기: 15분 사이에 3% 넘게 뛰고 아직 그 위에 있는 종목은 새로 사지 않는다(사용자 "처음부터 사서 떨어질 확률을 낮춰야지",
      "급등하는 걸 뒤늦게 타는 건 나도 반대". 값은 1년치 분봉 연구 rise_path_1y 의 문턱 그대로다. 내려오는 중에 되사지 않기는 제3세션 12/27).
      12/28 에 두 번 고친 것은 이 넷째 규칙의 구멍이다: 다시 띄워도 그 전의 급등을 잊지 않는다(새벽), 3분마다의 줄로는 놓치던 것까지 1분마다 적어 안다(아침). 규칙의 값은 그대로다.
      12/28 밤 손절 −2% → −1%(사용자 "매도시 손실율이 너무 크다", "손절 1퍼센트로 변경"). 이것은 실매매의 손실을 보고 정한 값이다: 206번에서 절반(49%)을 이기고도 한 번 평균이 −0.53% 였고,
      AXIS 가 −2.65% 로 끝난 직후였다. 그날 아침 글의 24번에서는 −1% 쪽이 덜 잃었지만(한 번 평균 −0.62% → −0.34%) 내리던 하루뿐이고 다시 사는 비용이 빠져 있었다. 가짜 시장 12가지에서는
      그 비용까지 넣은 하루 합이 모두 나빴다. 쓰기 세션은 다음 날 아침의 표를 보고 정하자고 했고 사용자가 그 전에 바꿨다. 나은지는 이 뒤에 산 것으로 −2% 와 나란히 대어 본다(ob_paths 의 now 와 s10).
      급락 연구의 고정된 기준과 지표는 그대로다. 이 기간의 실매매 성적은 그 연구에 쓰지 않는다. 규칙의 값을 고르는 데에도 쓰지 않기로 했는데, 마지막 것(손절 −1%)은 그렇지 않다.

  python3 ob_ready.py fade on|off
      꺾이면 팔기(ob_pilot 맨 위 4)를 켜고 끈다. 끄면 +목표에서 판다. 다시 띄워야 적용되고, 그 전에 산 것은 살 때의 규칙대로 판다.

  python3 ob_ready.py check
      실주문이 실제로 될지 본다: 점수 설정, 키와 계좌 조회, 원화, 주문 조회 권한, **주문 테스트**(POST /v1/orders/test —
      업비트가 요청 형식과 주문 가능 여부만 검사하고 주문은 만들지 않는다), bot.py 가 도는지, STOP 파일, 멈춤, 검증 구간, 지금의 호가 차이.
      막는 것이 하나라도 있으면 까닭을 적고 READY_FAIL, 없으면 READY_OK. 키 값과 잔고 금액은 찍지 않는다.
      원화는 지금 있는 것에 들고 있는 것에 넣은 돈을 더해서 본다: 자리가 다 차서 원화가 없을 때도 새 판을 올릴 수 있어야 한다(12/28 아침에 이것으로 막혔다).

환경변수는 ob_pilot · ob_live 와 같다(OB_PILOT_STATE_DIR, OB_PILOT_CONFIG, OB_PILOT_ENV_FILE, OB_PILOT_*_KEY). OB_WATCH_STATE_DIR = 예전 ob-watch 의 폴더.
"""
import argparse
import datetime
import glob
import gzip
import json
import os
import shutil
import sys
import time
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ob_pilot as ob  # noqa: E402

MIN_ROWS = 16 * 60 // ob.ROW_EVERY   # 종목마다 적어도 16시간치 — 오늘 오후에 처음 적기 시작한 종목도 내일 09:20 부터 쓴다
N_CANDLES = 200                    # 30분봉 개수(한 번에 받는 최대)
MIN_SIGNAL_PCT = 1.0
BASE_DAYS = 5                      # 평소를 낼 기록의 길이(일). 연구의 1차 녹화와 같다
MAX_LOST = 5                       # 봉을 끝내 못 받은 종목이 이보다 많으면 그날 일은 실패로 친다(30분 뒤에 다시 한다)
PACK_DAYS = 60                     # 눌러 둔 판단 줄을 이만큼 둔다(하루 25MB → 7MB 안팎)
FIT = {"value24": 1e9, "range": 3.0, "spread30": 0.25}   # 직전 조건(맨 위)
SKIP = frozenset("KRW-" + c for c in (
    "BTC ETH XRP SOL TRX DOGE NEAR SUI ERA "                      # 호가 신호가 보이지 않던 큰 9종목(고문 12/16 ② B). BTC · ETH 는 H3 도 같은 계좌로 사고판다
    "USDT USDC USDS USDE USD1 USDG RLUSD PYUSD EURC XAUT").split())  # 달러 · 유로 · 금을 따라가는 것
FADE_SEC = 600                     # 꺾이면 팔기를 켤 때의 값: 10분째 새 고점이 없으면 제자리로 본다(결과를 보기 전에 정함, start_live.sh 와 같다)
FIELDS = ("bid_chg", "ask_chg", "share5")


# ---------------------------------------------------------------- 종목마다의 평소
def percentile(xs, q):
    """오름차순 xs 의 q(0 ~ 100) 백분위. 사이는 곧게 잇는다."""
    if not xs:
        raise ValueError("값이 없다")
    k = (len(xs) - 1) * q / 100.0
    i = int(k)
    return xs[i] if i + 1 >= len(xs) else xs[i] + (xs[i + 1] - xs[i]) * (k - i)


def read_rows(dirs, want, now):
    """최근 BASE_DAYS 일의 판단 줄(decisions_*.jsonl) → {종목: {이름: 값들}}. 이름은 FIELDS + value30. 깨진 줄은 건너뛴다.
    ROW_EVERY 분마다의 줄만 쓴다: 직전 조건에 맞던 때만 1분마다 적혀 있어, 다 쓰면 그때가 세 배로 세어진다.
    줄이 수십만이라 줄 앞의 시각({"t": 1798300800, …)과 종목만 보고 쓸 줄만 푼다. 값은 array 에 담는다(서버의 메모리가 작다)."""
    names, since = FIELDS + ("value30",), now - BASE_DAYS * 86400
    got = {m: {k: array("d") for k in names} for m in want}
    first = "decisions_%s.jsonl" % ob.utc_day(since).replace("-", "")
    for fn in sorted(p for d in dirs for p in glob.glob(os.path.join(d, "decisions_*.jsonl")) if os.path.basename(p) >= first):
        with open(fn, encoding="utf-8") as f:
            for line in f:
                try:
                    t = int(line[6:16])
                    if t < since or t // 60 % ob.ROW_EVERY:
                        continue
                    i = line.index('"m": "') + 6
                    c = got.get(line[i:line.index('"', i)])
                    if c is None:
                        continue
                    r = json.loads(line)
                    v = [float(r[k]) for k in names]
                except (ValueError, KeyError, TypeError):
                    continue
                for k, x in zip(names, v):
                    c[k].append(x)
    return got


def half_hours(market, get=ob.http_json, sleep=time.sleep):
    """30분봉 최근 N_CANDLES 개(아직 안 끝난 것까지) → {반시간 번호: (거래대금, 고가, 저가)}. 거래가 없던 반시간은 봉이 없다. 못 받으면 쉬었다가 두 번 더 묻는다."""
    for wait in (1, 5, None):
        try:
            bars = get("%s/candles/minutes/30?market=%s&count=%d" % (ob.API, market, N_CANDLES))
            break
        except Exception:
            if wait is None:
                raise
            sleep(wait)
    at = lambda c: datetime.datetime.strptime(c["candle_date_time_utc"], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=datetime.timezone.utc).timestamp()
    return {int(at(c)) // ob.HALF: tuple(float(c[k]) for k in ("candle_acc_trade_price", "high_price", "low_price")) for c in bars}


def table(c, values):
    """한 종목의 기록(read_rows)과 30분 거래대금들 → (설정 dict, 신호가 켜졌던 분의 비율 %)."""
    mc = {}
    for k in FIELDS:
        xs = sorted(c[k])
        mc[k + "_q"] = [float("%.7g" % percentile(xs, q)) for q in range(101)]
    scores = [ob.pct_rank(b, mc["bid_chg_q"]) - ob.pct_rank(a, mc["ask_chg_q"]) + ob.pct_rank(s, mc["share5_q"]) for b, a, s in zip(*[c[k] for k in FIELDS])]
    xs = sorted(scores)
    mc["score_cuts"] = [percentile(xs, 100 / 3.0), percentile(xs, 200 / 3.0)]
    mc["busy_cut"] = percentile(sorted(values), 200 / 3.0)
    return mc, 100.0 * sum(s > mc["score_cuts"][1] and v >= mc["busy_cut"] for s, v in zip(scores, c["value30"])) / len(scores)


def baseline(dirs, now, get=ob.http_json, sleep=time.sleep):
    """→ ({종목: 설정}, 설명 한 줄). 쓸 만한 것이 없으면 ValueError."""
    risky = {x["market"]: bool((x.get("market_event") or {}).get("warning")) for x in get(ob.API + "/market/all?is_details=true") if x["market"].startswith("KRW-") and x["market"] not in SKIP}
    want = sorted(m for m, bad in risky.items() if not bad)
    rows, k_now, out, short, lost, most = read_rows(dirs, set(want), now), int(now) // ob.HALF, {}, 0, 0, 0.0
    for m in want:
        if len(rows[m]["share5"]) < MIN_ROWS:
            short += 1
            continue
        try:
            bars = half_hours(m, get, sleep)
        except Exception:
            lost += 1
            if lost > MAX_LOST:
                raise
            continue
        sleep(0.12)                                                     # 업비트는 봉을 1초에 10번까지 준다. 같은 서버의 다른 프로그램 몫을 남긴다
        done = [k for k in bars if k < k_now]
        if len(done) < N_CANDLES // 2:
            short += 1
            continue
        out[m], on = table(rows[m], [bars.get(k, (0.0,))[0] for k in range(min(done), k_now)])
        out[m]["hl"] = [[k, bars[k][1], bars[k][2]] for k in sorted(bars) if k >= k_now - 8]
        most = max(most, on)
    note = "평소를 낸 종목 %d개 · 우리 기록이 모자라 뺌 %d · 유의 종목이라 뺌 %d · 봉을 못 받아 뺌 %d" % (len(out), short, len(risky) - len(want), lost)
    if not out:
        raise ValueError("쓸 수 있는 종목이 없다 — " + note)
    if most < MIN_SIGNAL_PCT:
        raise ValueError("신호가 거의 켜지지 않는다(가장 많은 종목도 %.1f%%) — 이 설정으로는 사지 않는다" % most)
    return out, note


def pack(state_dir, now, most=3):
    """평소를 내는 데 더 쓰지 않는 날(BASE_DAYS 보다 하루 더 지난 것)의 판단 줄을 눌러 담는다. 한 번에 most 개까지. PACK_DAYS 가 지났거나, 디스크가 1GB 밑이면 14일이 지난 것부터 지운다."""
    day = lambda n: ob.utc_day(now - n * 86400).replace("-", "")
    old = [p for p in sorted(glob.glob(os.path.join(state_dir, "decisions_*.jsonl"))) if os.path.basename(p)[10:18] < day(BASE_DAYS + 1)]
    for p in old[:most]:
        with open(p, "rb") as f, gzip.open(p + ".gz.tmp", "wb", 6) as z:
            shutil.copyfileobj(f, z)
        os.replace(p + ".gz.tmp", p + ".gz")
        os.remove(p)
    cut = day(PACK_DAYS if shutil.disk_usage(state_dir).free >= 1e9 else 14)
    for p in glob.glob(os.path.join(state_dir, "decisions_*.jsonl.gz")):
        if os.path.basename(p)[10:18] < cut:
            os.remove(p)


def near_now(markets, hold_sec, now, get=ob.http_json):
    """막 낸 설정으로 지금 직전 조건에 맞는 종목들(사람이 보라고. 사는 판단은 ob_pilot 이 한다). 호가 차이는 30분의 가운데값 대신 지금 값이다."""
    value, slow, got = {x["market"]: x["acc_trade_price_24h"] for x in get(ob.API + "/ticker/all?quote_currencies=KRW")}, dict(FIT), []
    del slow["spread30"]
    for m in sorted(markets):
        s = ob.Series(0)
        s.value24 = value.get(m)
        s.seed(markets[m]["hl"])
        if s.fits(now, 0, hold_sec, slow):
            got.append(m)
    top = ob.top_of_book(ob.fetch_quotes(got, get))
    return [m for m in got if m in top and 100.0 * (top[m][1] / top[m][0] - 1) <= FIT["spread30"]]


# ---------------------------------------------------------------- 설정 바꾸기
def config_files(cfg_path):
    """점수 설정과, start_live.sh 가 다시 켤 때 설정을 만드는 원본(score_all10.json, 있으면). 둘을 같이 바꿔야 다음에 켤 때 되돌아가지 않는다."""
    all10 = os.path.join(os.path.dirname(cfg_path), "score_all10.json")
    return [cfg_path] + ([all10] if os.path.exists(all10) else [])


def set_pilot(cfg_path, **values):
    """있는 점수 설정에서 pilot 의 값만 바꾼다. 설정이 없거나 틀리면 ValueError — 그때는 어느 파일도 바꾸지 않는다."""
    if not os.path.exists(cfg_path):
        raise ValueError("점수 설정 파일이 없다(%s)" % cfg_path)
    todo = []
    for path in config_files(cfg_path):
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
        cfg.setdefault("pilot", {}).update(values)
        ob.check_config(cfg)
        todo.append((path, cfg))
    for path, cfg in todo:
        ob.save_json(path, cfg)


# ---------------------------------------------------------------- 켜기 전 점검
def check_live(state_dir, cfg_path, now, make=None, fetch=None, bot_pids=None):
    """→ (막는 것들, 알릴 것들). 실제 주문은 내지 않는다. make · fetch · bot_pids 는 검사에서 바꿔 끼운다."""
    import ob_live as ol
    bad, info = [], []
    if not os.path.exists(cfg_path):
        return ["점수 설정 파일이 없다(%s)" % cfg_path], info
    try:
        with open(cfg_path, encoding="utf-8") as f:
            cfg = json.load(f)
        params = ob.check_config(cfg)
    except ValueError as e:
        return ["점수 설정이 틀렸다: %s" % e], info
    markets = sorted(cfg.get("markets") or {})
    if not markets:
        return ["점수 설정에 종목이 없다"], info
    info.append("점수 설정 %s · 종목 %d%s" % (cfg.get("version", "이름 없음"), len(markets), " 가운데 직전 조건에 맞는 것만 산다" if cfg.get("fit") else ""))
    info.append("파는 때: %s / −%g%% / %d분" % (
        "꼭대기에서 %g%% 꺾이면(+%g%% 위에서만 · 힘이 붙어 있으면 둔다)" % (100 * params["fade_gap"], 100 * params["fade_min"]) if params["fade_sec"] else "+%g%%" % (100 * params["target"]),
        100 * params["stop"], params["hold_sec"] // 60))
    info.append("새로 사지 않는 때: 호가 차이가 %g%% 넘을 때%s" % (params["max_spread_pct"], " · 15분 사이에 %g%% 넘게 뛰고 아직 그 위일 때(한 시간 동안. 내려왔어도 그때의 신호가 꺼졌다 다시 켜지기 전까지)" % params["surge_pct"] if params["surge_pct"] else ""))
    trader, why = (make or ol.make_trader)(params, state_dir, version=cfg.get("version", ""))
    if trader is None:
        return bad + [why], info
    more_bad, more = check_trader(trader, params, markets, now, fetch, bot_pids)
    return bad + more_bad, info + more


def some(names):
    """이름들 → 글. 많으면 앞의 열 개만 적는다."""
    return ", ".join(names[:10]) + (" … 모두 %d개" % len(names) if len(names) > 10 else "") or "없음"


def check_trader(trader, params, markets, now, fetch=None, bot_pids=None):
    """키 · 계좌 · 주문 조회 · 주문 테스트 · 옛 봇 · STOP · 멈춤 · 검증 구간 · 호가 → (막는 것들, 알릴 것들). 신호가 무엇이든 같다(drop_live 도 쓴다)."""
    import ob_live as ol
    bad, info, state_dir, ex = [], [], trader.dir, trader.ex
    need, held = params["order_krw"] * (1 + ol.hx.FEE) + 10, trader.s["pos"]
    try:
        krw, _ = ex.account("KRW")
        info.append("키 · 계좌 조회 됨")
        if krw >= need:
            info.append("원화 충분")
        elif krw + sum(p["cost"] for p in held.values()) >= need:       # 돈이 코인에 들어가 있을 뿐이다. 이것으로 막으면 자리가 다 찼을 때마다 새 판을 올리지 못한다(12/28)
            info.append("원화가 들고 있는 %d종목에 들어가 있다 — 팔리면 다시 산다" % len(held))
        else:
            bad.append("쓸 수 있는 원화가 한 번 살 금액(%.0f원)보다 적다" % need)
    except Exception as e:
        return bad + ["계좌를 읽지 못했다: %s — 키의 '자산조회' 권한과 허용 IP 를 본다" % str(e)[:120]], info
    try:
        if ex.order("obp-check-%d" % int(now)) is not None:
            bad.append("없는 주문 번호를 물었는데 주문이 나왔다 — 확인 필요")
        else:
            info.append("주문 조회 됨")
    except Exception as e:
        bad.append("주문을 조회하지 못했다: %s — 키의 '주문조회' 권한을 본다" % str(e)[:120])
    try:                                                                # 키의 권한을 보는 것이라 종목은 상관없다 → 거래가 멈출 일이 없는 BTC 로
        ex._call("POST", "/v1/orders/test", body={"market": "KRW-BTC", "side": "bid", "ord_type": "price", "price": str(int(params["order_krw"]))}, private=True)
        info.append("주문 테스트 통과(실제 주문 아님)")
    except Exception as e:
        if krw < need and "insufficient_funds" in str(e):               # 권한을 지나 돈에서 멈췄다. 돈은 위에서 이미 봤다
            info.append("주문 권한 있음(원화가 모자라 주문 테스트는 거기까지)")
        else:
            bad.append("주문 테스트가 거절됐다: %s — 키의 '주문하기' 권한과 원화를 본다" % str(e)[:120])
    pids = (bot_pids or ol.hx.running_bot_pids)()
    if pids:
        bad.append("옛 봇(bot.py)이 돌고 있다 — 켜져 있으면 시범은 사지 않는다")
    if (Path(state_dir) / ol.STOP_NAME).exists():
        bad.append("STOP 파일이 있다(%s) — 지워야 산다" % (Path(state_dir) / ol.STOP_NAME))
    if trader.s["halted"]:
        bad.append("누적 손실 한도로 멈춰 있다 — 풀려면 ob_pilot.py --reset-halt")
    blind = [m for m in markets if m in ol.BLIND_MARKETS]
    if blind and not params["blind_ok"]:
        if ol.BLIND_FROM <= now < ol.BLIND_UNTIL:
            bad.append("지금은 급락 연구의 검증 구간(12/24 ~ 1/13)이라 %d종목을 사지 않는다" % len(blind))
        elif now < ol.BLIND_FROM:
            info.append("12/24 09:00 KST 부터 1/13 까지는 사지 않게 돼 있다(앞으로 %.0f시간 동안만 산다)" % ((ol.BLIND_FROM - now) / 3600.0))
    qs = {}
    try:
        qs = (fetch or ob.fetch_quotes)(markets)
        wide, empty = [], []
        for m in markets:
            u = (qs.get(m) or {}).get("units") or []
            bb, ba = (float(u[0]["bid_price"]), float(u[0]["ask_price"])) if u else (0.0, 0.0)
            if not 0 < bb < ba:
                empty.append(m.split("-")[1])
                continue
            if (ba - bb) / ((ba + bb) / 2) * 100 > params["max_spread_pct"]:
                wide.append(m.split("-")[1])
        info.append("지금 호가 차이가 커서 건너뛸 종목: %s" % some(wide))
        if empty:
            info.append("호가를 읽지 못한 종목: %s" % some(empty))
        if len(empty) == len(markets):
            bad.append("호가를 읽은 종목이 하나도 없다")
        elif len(wide) + len(empty) == len(markets):
            bad.append("호가를 읽은 모든 종목의 호가 차이가 한도보다 크다")
    except Exception as e:
        bad.append("시세를 읽지 못했다: %s" % type(e).__name__)
    try:
        have, top = ex.balances(), ob.top_of_book(qs)
    except Exception:                                                   # 알려 주기만 하는 것이다(살 때마다 ob_live 가 다시 본다)
        return bad, info
    others = [m.split("-")[1] for m in markets if m in top and m not in held and have.get(m.split("-")[1], 0.0) * top[m][0] >= ol.DUST_KRW]
    if others:
        info.append("계좌에 이미 있어 시범이 사지 않을 코인: %s" % some(others))
    return bad, info


def make_baseline(state_dir, cfg_path, now):
    """종목마다의 평소를 새로 내어 점수 설정에 놓는다 → 끝나는 번호(0 됨 · 2 못 냄)."""
    watch_dir = os.path.expanduser(os.environ.get("OB_WATCH_STATE_DIR", "~/ob_watch_state"))
    try:
        with open(cfg_path, encoding="utf-8") as f:
            cfg = json.load(f)
        if cfg.get("made") == ob.utc_day(now):
            print("오늘 것이 이미 있다(%d종목)\nBASELINE_OK" % len(cfg["markets"]))
            return 0
        markets, note = baseline([state_dir, watch_dir], now)
        with open(cfg_path, encoding="utf-8") as f:                  # 내는 사이에 금액 단추 등이 설정을 바꿨을 수 있다 → 다시 읽어 종목의 것만 바꾼다
            cfg = json.load(f)
        cfg.update(markets=markets, fit=FIT, version="auto-" + ob.utc_day(now).replace("-", ""), made=ob.utc_day(now))
        params = ob.check_config(cfg)
        ob.save_json(cfg_path, cfg)
    except Exception as e:
        print("종목마다의 평소 값을 내지 못했다(%s: %s) — 쓰던 것을 그대로 둔다\nBASELINE_FAIL" % (type(e).__name__, str(e)[:300]))
        return 2
    print(note)
    try:
        print(ob.near_text(near_now(markets, params["hold_sec"], now)))
    except Exception as e:                                           # 보여 주기만 하는 것이다
        print("지금 살 만한 종목은 세어 보지 못했다(%s)" % type(e).__name__)
    print("BASELINE_OK")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="호가 실매매: 종목마다의 평소 내기 · 설정 바꾸기 · 켜기 전 점검 (실제 주문 없음)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("baseline")
    for name in ("blind", "fade"):
        sub.add_parser(name).add_argument("value", choices=("on", "off"))
    sub.add_parser("check")
    a = ap.parse_args(argv)
    state_dir = os.path.expanduser(os.environ.get("OB_PILOT_STATE_DIR", "~/ob_pilot_state"))
    cfg_path = os.path.expanduser(os.environ.get("OB_PILOT_CONFIG", os.path.join(state_dir, "score.json")))
    now = time.time()
    if a.cmd == "baseline":
        rc = make_baseline(state_dir, cfg_path, now)
        try:
            pack(state_dir, now)
        except OSError as e:                                             # 나중에 볼 것일 뿐이다 — 평소를 낸 것은 그대로다
            print("지난 판단 줄을 눌러 두지 못했다(%s)" % type(e).__name__)
        return rc
    if a.cmd in ("blind", "fade"):
        on = a.value == "on"
        try:
            set_pilot(cfg_path, **({"blind_ok": on} if a.cmd == "blind" else {"fade_sec": FADE_SEC if on else 0}))
        except ValueError as e:
            print("바꾸지 못했다: %s\n%s_FAIL" % (e, a.cmd.upper()))
            return 2
        print("12/24 ~ 1/13 매매: %s" % ("함" if on else "안 함") if a.cmd == "blind" else "꺾이면 팔기: %s (다시 띄워야 적용된다)" % ("켬" if on else "끔"))
        return 0
    bad, info = check_live(state_dir, cfg_path, now)
    for x in info:
        print("  · " + x)
    for x in bad:
        print("  ✗ " + x)
    print("READY_FAIL" if bad else "READY_OK")
    return 2 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
