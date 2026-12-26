#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""ob_ready — 소액 시범을 실주문으로 켜기 전에 쓰는 두 가지. **실제 주문은 내지 않는다.** 표준 라이브러리만 쓴다.

  python3 ob_ready.py score [--blind-ok] [--force]
      점수 설정 파일(score.json)을 서버의 그림자 기록(decisions_*.jsonl)으로 만든다.
      사용자 결정(2026-12-22): 고문의 파일을 기다리지 않고 서버 기록으로 만들어 실매매를 시작한다.
      (같은 날 고문의 파일이 PC 에 있는 것을 알게 돼 그 파일을 쓴다. 이 명령은 그 파일이 없을 때의 대신이다.)
      **연구가 검증 중인 기준(12/09 ~ 12/13 녹화의 경계)이 아니다** — 정의는 같고 경계를 정한 날이 다르다. 그래서 version 을
      'server-YYYYMMDD' 로 적고, 모든 거래 줄에 그 이름이 남는다. 이 판의 성적을 연구의 밖 표본 판정에 쓰지 않는다.
        · bid_chg · ask_chg · share5 의 분위 표(101개): 그 종목의 분마다 기록 전부.
        · 점수 경계: 같은 기록에 그 분위 표를 대어 낸 점수의 33.3 · 66.7 백분위.
        · '거래 많음' 경계: 업비트 공개 30분봉(끝난 것 최근 200개, 4일 남짓)의 거래대금 66.7 백분위. 기록의 value30 을 쓰지 않는 까닭 —
          12/18 ~ 12/22 의 기록은 #664 판이 적었고, 그 판은 늦게 온 옛 응답을 큰 거래로 셀 수 있었다(제3세션 12/18, #665 에서 고침).
        · 기록이 MIN_ROWS 분보다 적은 종목은 넣지 않는다(그 종목은 값만 적고 사지 않는다).
      가격이 그 뒤 어떻게 됐는지는 세지 않는다. 12/14 ~ 12/23 은 고문의 밖 표본이라, 여기서 성적을 미리 보지 않는다. 신호 수만 적는다.
      이미 score.json 이 있으면 덮어쓰지 않는다(고문의 파일일 수 있다). --force 면 옛 파일을 score.json.bak 으로 옮기고 쓴다.
      신호가 켜진 분이 어느 종목도 MIN_SIGNAL_PCT 를 못 넘으면 만들지 않는다(켜 놓아도 사지 않을 설정이다).
      --blind-ok: 2026-12-24 ~ 2027-01-13 에도 기존 10종목을 사게 한다(급락 연구의 검증 구간). 사용자가 정했을 때만 붙인다.

  python3 ob_ready.py blind on|off
      있는 점수 설정에서 그 구간의 매매(pilot.blind_ok)만 켜고 끈다. 경계와 version 은 그대로다. 다시 띄워야 적용된다.
      사용자 결정 2026-12-22: "그 기간에도 매매". 그 기간에는 매매 규칙을 바꾸지 않는다(급락 연구의 고정된 기준과 섞이지 않게).

  python3 ob_ready.py check
      실주문이 실제로 될지 본다: 점수 설정, 키와 계좌 조회, 원화, 주문 조회 권한, **주문 테스트**(POST /v1/orders/test —
      업비트가 요청 형식과 주문 가능 여부만 검사하고 주문은 만들지 않는다), bot.py 가 도는지, STOP 파일, 멈춤, 검증 구간, 지금의 호가 차이.
      막는 것이 하나라도 있으면 까닭을 적고 READY_FAIL, 없으면 READY_OK. 키 값과 잔고 금액은 찍지 않는다.

환경변수는 ob_pilot · ob_live 와 같다(OB_PILOT_STATE_DIR, OB_PILOT_CONFIG, OB_PILOT_ENV_FILE, OB_PILOT_*_KEY).
"""
import argparse
import datetime
import glob
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ob_pilot as ob  # noqa: E402

MIN_ROWS = 1440                    # 종목마다 적어도 하루치(분)
N_CANDLES = 200                    # 30분봉 개수(한 번에 받는 최대)
MIN_SIGNAL_PCT = 1.0
FIELDS = ("bid_chg", "ask_chg", "share5")


# ---------------------------------------------------------------- 점수 설정 만들기
def percentile(xs, q):
    """오름차순 xs 의 q(0 ~ 100) 백분위. 사이는 곧게 잇는다."""
    if not xs:
        raise ValueError("값이 없다")
    k = (len(xs) - 1) * q / 100.0
    i = int(k)
    return xs[i] if i + 1 >= len(xs) else xs[i] + (xs[i + 1] - xs[i]) * (k - i)


def read_rows(state_dir):
    """decisions_*.jsonl → {종목: [줄, …]}(시간 순, 같은 분은 하나). 깨진 줄은 건너뛴다."""
    by = {}
    for fn in sorted(glob.glob(os.path.join(state_dir, "decisions_*.jsonl"))):
        with open(fn, encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                    by.setdefault(r["m"], {})[int(r["t"]) // 60] = {k: float(r[k]) for k in FIELDS + ("value30",)}
                except (ValueError, KeyError, TypeError):
                    continue
    return {m: [rows[k] for k in sorted(rows)] for m, rows in by.items()}


def half_hour_values(market, now, get=ob.http_json):
    """끝난 30분봉 최근 N_CANDLES 개의 거래대금. 거래가 없어 봉이 빠진 자리는 0 으로 센다."""
    url = "%s/candles/minutes/30?market=%s&count=%d" % (ob.API, market, N_CANDLES)
    vals = {}
    for c in get(url):
        t = datetime.datetime.strptime(c["candle_date_time_utc"], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=datetime.timezone.utc).timestamp()
        if t + 1800 <= now:
            vals[int(t) // 1800] = float(c["candle_acc_trade_price"])
    if not vals:
        return []
    return [vals.get(k, 0.0) for k in range(min(vals), max(vals) + 1)]


def market_score(rows, half_hours):
    """한 종목의 기록과 30분 거래대금 → 설정 dict."""
    mc = {}
    for k in FIELDS:
        xs = sorted(r[k] for r in rows)
        mc[k + "_q"] = [percentile(xs, q) for q in range(101)]
    scores = sorted(ob.pct_rank(r["bid_chg"], mc["bid_chg_q"]) - ob.pct_rank(r["ask_chg"], mc["ask_chg_q"]) + ob.pct_rank(r["share5"], mc["share5_q"]) for r in rows)
    mc["score_cuts"] = [percentile(scores, 100 / 3.0), percentile(scores, 200 / 3.0)]
    mc["busy_cut"] = percentile(sorted(half_hours), 200 / 3.0)
    return mc


def build_score(state_dir, now, markets=ob.MARKETS, blind_ok=False, get=ob.http_json, sleep=time.sleep):
    """→ (설정, 종목마다의 설명 줄들). 넣을 수 있는 종목이 없으면 ValueError."""
    by = read_rows(state_dir)
    cfg = {"version": "server-" + ob.utc_day(now).replace("-", ""), "depth_unit": "size", "window_sec": ob.DEFAULTS["window_sec"], "markets": {}}
    if blind_ok:
        cfg["pilot"] = {"blind_ok": True}
    notes, most = [], 0.0
    for m in markets:
        rows = by.get(m, [])
        if len(rows) < MIN_ROWS:
            notes.append("%-13s 뺌 — 기록 %d분 (%d분 필요)" % (m, len(rows), MIN_ROWS))
            continue
        hh = half_hour_values(m, now, get)
        sleep(0.15)
        if len(hh) < N_CANDLES // 2:
            notes.append("%-13s 뺌 — 30분봉 %d개뿐" % (m, len(hh)))
            continue
        mc = market_score(rows, hh)
        cfg["markets"][m] = mc
        n = sum(1 for r in rows if (lambda s: s["tier"] == 2 and s["busy"])(ob.score_of(r, mc)))
        most = max(most, 100.0 * n / len(rows))
        notes.append("%-13s 기록 %d분 · 신호가 켜진 분 %.1f%%" % (m, len(rows), 100.0 * n / len(rows)))
    if not cfg["markets"]:
        raise ValueError("넣을 수 있는 종목이 없다 — 그림자 기록이 종목마다 하루치(%d분) 넘게 쌓여야 한다" % MIN_ROWS)
    if most < MIN_SIGNAL_PCT:
        raise ValueError("신호가 거의 켜지지 않는다(가장 많은 종목도 %.1f%%) — 이 설정으로는 사지 않는다\n%s" % (most, "\n".join(notes)))
    ob.check_config(cfg)
    return cfg, notes


def config_files(cfg_path):
    """점수 설정과, start_live.sh 가 다시 켤 때 설정을 만드는 원본(score_all10.json, 있으면). 둘을 같이 바꿔야 다음에 켤 때 되돌아가지 않는다."""
    all10 = os.path.join(os.path.dirname(cfg_path), "score_all10.json")
    return [cfg_path] + ([all10] if os.path.exists(all10) else [])


def set_blind(cfg_path, on):
    """있는 점수 설정에서 pilot.blind_ok 만 바꾼다. 설정이 없거나 틀리면 ValueError — 그때는 어느 파일도 바꾸지 않는다."""
    if not os.path.exists(cfg_path):
        raise ValueError("점수 설정 파일이 없다(%s)" % cfg_path)
    todo = []
    for path in config_files(cfg_path):
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
        cfg.setdefault("pilot", {})["blind_ok"] = bool(on)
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
        return ["점수 설정 파일이 없다(%s) — 먼저 ob_ready.py score" % cfg_path], info
    try:
        with open(cfg_path, encoding="utf-8") as f:
            cfg = json.load(f)
        params = ob.check_config(cfg)
    except ValueError as e:
        return ["점수 설정이 틀렸다: %s" % e], info
    markets = sorted(cfg.get("markets") or {})
    if not markets:
        return ["점수 설정에 종목이 없다"], info
    info.append("점수 설정 %s · 종목 %d" % (cfg.get("version", "이름 없음"), len(markets)))
    trader, why = (make or ol.make_trader)(params, state_dir, version=cfg.get("version", ""))
    if trader is None:
        return bad + [why], info
    more_bad, more = check_trader(trader, params, markets, now, fetch, bot_pids)
    return bad + more_bad, info + more


def check_trader(trader, params, markets, now, fetch=None, bot_pids=None):
    """키 · 계좌 · 주문 조회 · 주문 테스트 · 옛 봇 · STOP · 멈춤 · 검증 구간 · 호가 → (막는 것들, 알릴 것들). 신호가 무엇이든 같다(drop_live 도 쓴다)."""
    import ob_live as ol
    bad, info, state_dir, ex = [], [], trader.dir, trader.ex
    need = params["order_krw"] * (1 + ol.hx.FEE) + 10
    try:
        krw, _ = ex.account("KRW")
        info.append("키 · 계좌 조회 됨")
        if krw < need:
            bad.append("쓸 수 있는 원화가 한 번 살 금액(%.0f원)보다 적다" % need)
        else:
            info.append("원화 충분")
    except Exception as e:
        return bad + ["계좌를 읽지 못했다: %s — 키의 '자산조회' 권한과 허용 IP 를 본다" % str(e)[:120]], info
    try:
        if ex.order("obp-check-%d" % int(now)) is not None:
            bad.append("없는 주문 번호를 물었는데 주문이 나왔다 — 확인 필요")
        else:
            info.append("주문 조회 됨")
    except Exception as e:
        bad.append("주문을 조회하지 못했다: %s — 키의 '주문조회' 권한을 본다" % str(e)[:120])
    try:
        ex._call("POST", "/v1/orders/test", body={"market": markets[0], "side": "bid", "ord_type": "price", "price": str(int(params["order_krw"]))}, private=True)
        info.append("주문 테스트 통과(실제 주문 아님)")
    except Exception as e:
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
        info.append("지금 호가 차이가 커서 건너뛸 종목: %s" % (", ".join(wide) if wide else "없음"))
        if empty:
            info.append("호가를 읽지 못한 종목: %s" % ", ".join(empty))
        if len(empty) == len(markets):
            bad.append("호가를 읽은 종목이 하나도 없다")
        elif len(wide) + len(empty) == len(markets):
            bad.append("호가를 읽은 모든 종목의 호가 차이가 한도보다 크다")
    except Exception as e:
        bad.append("시세를 읽지 못했다: %s" % type(e).__name__)
    held = []
    for m in markets:
        try:
            a, b = ex.account(m.split("-")[1])
        except Exception:
            break
        u = (qs.get(m) or {}).get("units") if "qs" in locals() else None
        if u and (a + b) * float(u[0]["bid_price"]) >= ol.DUST_KRW and m not in trader.s["pos"]:
            held.append(m.split("-")[1])
    if held:
        info.append("계좌에 이미 있어 시범이 사지 않을 코인: %s" % ", ".join(held))
    return bad, info


def main(argv=None):
    ap = argparse.ArgumentParser(description="소액 시범을 켜기 전에: 점수 설정 만들기 · 점검 (실제 주문 없음)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("score")
    s.add_argument("--blind-ok", action="store_true")
    s.add_argument("--force", action="store_true")
    b = sub.add_parser("blind")
    b.add_argument("value", choices=("on", "off"))
    sub.add_parser("check")
    a = ap.parse_args(argv)
    state_dir = os.path.expanduser(os.environ.get("OB_PILOT_STATE_DIR", "~/ob_pilot_state"))
    cfg_path = os.path.expanduser(os.environ.get("OB_PILOT_CONFIG", os.path.join(state_dir, "score.json")))
    now = time.time()
    if a.cmd == "score":
        if os.path.exists(cfg_path) and not a.force:
            print("이미 점수 설정이 있다(%s) — 덮어쓰지 않는다. 바꾸려면 --force\nSCORE_FAIL" % cfg_path)
            return 2
        try:
            cfg, notes = build_score(state_dir, now, blind_ok=a.blind_ok)
        except Exception as e:
            print("점수 설정을 만들지 못했다: %s\nSCORE_FAIL" % e)
            return 2
        for path in config_files(cfg_path):
            if os.path.exists(path):
                os.replace(path, path + ".bak")
            ob.save_json(path, cfg)
        print("\n".join(notes))
        print("점수 설정 %s · 종목 %d · 12/24 ~ 1/13 매매 %s\nSCORE_OK" % (cfg["version"], len(cfg["markets"]), "함" if a.blind_ok else "안 함"))
        return 0
    if a.cmd == "blind":
        try:
            set_blind(cfg_path, a.value == "on")
        except ValueError as e:
            print("바꾸지 못했다: %s\nBLIND_FAIL" % e)
            return 2
        print("12/24 ~ 1/13 매매: %s" % ("함" if a.value == "on" else "안 함"))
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
