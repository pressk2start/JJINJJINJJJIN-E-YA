#!/usr/bin/env python3
"""drop_live — 큰 5종목이 급하게 빠진 뒤 1시간만 들고 있는 소액 실주문 (사용자 12/22: "계속할래").

호가 점수의 실매매는 어떤 설정으로도 비용을 못 넘었다(고문 판정 12/22 ② · ③). 그래서 주문하는 부분(ob_live.LiveTrader)은 그대로 쓰고
신호만 바꾼다. 규칙은 forward/registry.json 의 A-202611-02(주 대상) 그대로이고 여기서 새로 만들거나 고친 것은 없다(검사가 등록부와 견준다):

  15분봉이 끝날 때마다, ETH · XRP · SOL · DOGE · ADA 가운데
    그 15분에 3% 이상 내렸고, 4시간 동안 5.92% 이상 내렸고, BTC 가 24시간 동안 1.73% 이상 내렸으면
  시장가로 사서 60분 뒤 시장가로 판다. 목표가도 손절도 없다(등록된 규칙에 없다).
  채점과 똑같이, 같은 종목이 앞의 1시간 안에 이미 3% 급락을 냈으면(그때 안 샀어도) 새 신호로 치지 않는다(counted).

알고 쓸 것
  · 과거 값(15분봉 9년, 비용 뒤)은 9년 자료에서 구간 230개를 본 뒤 고른 규칙의 것이다. 앞날의 이익을 보장하지 않는다.
    앞으로의 가상 채점은 아직 3건(평균 −0.73%)이다. 등록 보고서는 '여기서 나온 규칙을 돈에 바로 쓰지 않는다' 고 적었다 — 사용자가 소액으로 정했다.
  · 드물다: 동시 1종목이면 2023년 뒤로 한 해 열 번 남짓이고, 2026-06-25 ~ 12-04 처럼 다섯 달 넘게 없던 적도 있다. 안 사는 것이 정상이다(--status 로 본다).
  · 손절이 없다. 60분 안에 −20% 를 넘은 적도 있다(2023 ~ 26 의 가장 나쁜 것 −44%). 위험은 한 번 1만 원으로 묶는다.
    −45% 에서는 판다: 그보다 내려가면 최소 주문 금액(5,000원) 아래라 팔 수 없게 된다.
  · 같은 봉에 여럿이면 그 봉의 거래대금이 큰 것부터 산다(등록 보고서의 순서). 동시 1종목이라 하나만 산다.
  · 기존 10종목(급락 연구의 12/24 ~ 1/13 검증 구간)은 사지도 읽지도 않는다.

한도 · 주문 안전 · 상태 파일은 ob_live 와 같다(1회 1만 · 동시 1 · 그날 −1천 · 누적 −5천). 상태 폴더는 DROP_PILOT_STATE_DIR(기본 ~/drop_pilot_state).

실행
  python3 drop_live.py            돈다(실주문). 옛 봇(bot.py)이 돌거나 STOP 파일이 있으면 사지 않는다
  python3 drop_live.py --check    켜기 전 점검(실제 주문 없음) → READY_OK / READY_FAIL
  python3 drop_live.py --status   손익과, 지금 값이 사는 조건에서 얼마나 떨어져 있는지
  멈춤 풀기 · 손으로 정리한 것 빼기: OB_PILOT_STATE_DIR=<이 상태 폴더> python3 ob_pilot.py --reset-halt | --forget-live KRW-X --got 9800
  새로 사지 않게: 상태 폴더에 STOP 파일(touch). 들고 있는 것은 규칙대로 판다.
"""
import argparse
import calendar
import fcntl
import json
import os
import signal
import sys
import time
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import ob_live as ol  # noqa: E402
import ob_pilot as ob  # noqa: E402

RULE_ID = "A-202611-02"
BTC = "KRW-BTC"
COINS = ("KRW-ADA", "KRW-DOGE", "KRW-ETH", "KRW-SOL", "KRW-XRP")
M15, H4, BTC24 = -0.03, -0.0592, -0.0173          # 15분 · 4시간 · BTC 24시간 (이하면)
BAR = 900
N_H4, N_D1 = 16, 96                                # 15분봉 수
# 목표 없음(+900%), −45% 는 팔 수 있는 최소 금액을 지키는 값, 60분
PILOT = {"target": 9.0, "stop": 0.45, "hold_sec": 4 * BAR}
SETTLE_SEC = 3                                     # 봉이 끝나고 이만큼 뒤에 읽는다
LATE_SEC = 60                                      # 이보다 늦게 안 신호로는 사지 않는다
WAIT_SEC = 15                                      # 막 끝난 봉이 안 나온 종목을 이만큼까지 기다린다(그 뒤에는 나온 종목만 본다)
WATCH_NAME = "drop_watch.json"


def params():
    return ob.check_config({"pilot": dict(PILOT)})


def fetch_bars(market, q, get=ob.http_json):
    """봉 번호 q(끝난 봉)까지의 15분봉 → {봉 번호: (종가, 거래대금)}. 진행 중인 봉은 들어오지 않는다."""
    to = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime((q + 1) * BAR))
    out = {}
    for r in get("%s/candles/minutes/15?market=%s&count=%d&to=%s" % (ob.API, market, N_D1 + 4, urllib.parse.quote(to))):
        k = calendar.timegm(time.strptime(r["candle_date_time_utc"], "%Y-%m-%dT%H:%M:%S")) // BAR
        if k <= q:
            out[k] = (float(r["trade_price"]), float(r["candle_acc_trade_price"]))
    return out


def ret(bars, q, n):
    """봉 q 의 종가 ÷ n 봉 앞의 종가 − 1. 어느 쪽이든 그 봉이 없으면 None(discover.Bars.ret 과 같다)."""
    a, z = bars.get(q), bars.get(q - n)
    return a[0] / z[0] - 1 if a and z and z[0] else None


def counted(b, q):
    """채점 코드(discover.build_trades)가 봉 q 의 급락을 거래로 세는가. 한 급락을 세면 그 뒤 4봉 동안은 같은 종목의 새 급락을 세지 않는다.
    조건(4시간 · BTC)을 못 채운 급락도 똑같이 자리를 차지한다. 급락 뒤 5봉이 이어지지 않으면(이미 끝난 봉만 안다) 세지 않는다."""
    busy = -1
    for k in range(q - N_D1 + 1, q + 1):
        r = ret(b, k, 1)
        if k <= busy or r is None or r > M15 or any(j not in b for j in range(k + 1, min(k + 5, q) + 1)):
            continue
        busy = k + PILOT["hold_sec"] // BAR
        if k == q:
            return True
    return False


def look(bars, q):
    """→ (신호 [(종목, 값), …] 그 봉 거래대금이 큰 순, 지금 값 {btc24, coins}). 값을 하나라도 못 구한 종목은 신호가 아니다."""
    btc = ret(bars.get(BTC) or {}, q, N_D1)
    found, now = [], {}
    for m in COINS:
        b = bars.get(m) or {}
        m15, h4 = ret(b, q, 1), ret(b, q, N_H4)
        now[m] = {"m15": m15, "h4": h4}
        if None not in (btc, m15, h4) and m15 <= M15 and h4 <= H4 and btc <= BTC24 and counted(b, q):
            found.append((m, {"m15": m15, "h4": h4, "btc24": btc}, b[q][1]))
    found.sort(key=lambda x: (-x[2], x[0]))
    return [(m, sc) for m, sc, _ in found], {"btc24": btc, "coins": now}


def top_of_book(quotes):
    """fetch_quotes 의 결과 → {종목: (매수 1호가, 매도 1호가)}. 호가가 비면 뺀다."""
    out = {}
    for m, x in quotes.items():
        u = x.get("units") or []
        if u and float(u[0]["bid_price"]) > 0:
            out[m] = (float(u[0]["bid_price"]), float(u[0]["ask_price"]))
    return out


class Runner(object):
    def __init__(self, trader, state_dir, bars=fetch_bars, quotes=ob.fetch_quotes, clock=time.time):
        self.tr, self.dir, self.bars, self.quotes, self.clock = trader, Path(state_dir), bars, quotes, clock
        self.done_q = None                          # 판단을 끝낸 봉
        self.n_err = 0

    def check_bar(self):
        """새로 끝난 봉이 있으면 한 번 판단한다 → 신호 목록(없으면 빈 목록) 또는 None(판단할 때가 아님 · 아직 못 읽음)."""
        now = self.clock()
        q = int(now // BAR) - 1
        if q == self.done_q or now - (q + 1) * BAR < SETTLE_SEC:
            return None
        try:
            bars = {m: self.bars(m, q) for m in (BTC,) + COINS}
        except Exception as e:                      # 다음 바퀴에 다시. LATE_SEC 를 넘기면 읽히더라도 사지 않는다
            self.n_err += 1
            if self.n_err <= 3 or self.n_err % 60 == 0:
                print("[drop_live] 봉을 못 읽음(%d번째): %s" % (self.n_err, type(e).__name__), flush=True)
            return None
        missing = [m for m, b in bars.items() if q not in b]
        now = self.clock()
        late = now - (q + 1) * BAR > LATE_SEC
        if missing and now - (q + 1) * BAR <= WAIT_SEC:
            return None
        self.done_q = q
        cands, vals = look(bars, q)
        ob.save_json(str(self.dir / WATCH_NAME), {"t": now, "q": q, "late": late, "missing": missing, "signals": [m for m, _ in cands], **vals})
        if cands:
            self.tr.log({"ev": "signal", "t": now, "q": q, "late": late, "coins": [dict(m=m, **{k: round(v, 5) for k, v in sc.items()}) for m, sc in cands]})
        return [] if late else cands

    def turn(self):
        """한 바퀴: 봉 판단 → 필요한 종목의 호가만 읽음 → 주문 정리 · 나오기 · 들어가기."""
        cands = self.check_bar()
        need = set(self.tr.s["pos"]) | {o["m"] for o in self.tr.unresolved().values()} | {m for m, _ in cands or []}
        quotes = {}
        for i in range(3 if cands else 1):          # 신호는 이 바퀴에서만 쓰므로 호가를 몇 번 더 읽어 본다
            if not need:
                break
            try:
                quotes = top_of_book(self.quotes(sorted(need)))
                break
            except Exception as e:
                print("[drop_live] 호가를 못 읽음: %s" % type(e).__name__, flush=True)
        if need or cands is not None:
            self.tr.step(self.clock(), quotes, cands or None)


def pct(v):
    return "못 읽음" if v is None else "%+.2f%%" % (100 * v)


def watch_text(state_dir, now):
    path = Path(state_dir) / WATCH_NAME
    if not path.exists():
        return "[drop_live] 아직 한 번도 판단하지 않았다(15분마다 한 번 본다)"
    with open(path, encoding="utf-8") as f:
        w = json.load(f)
    out = ["[drop_live] 마지막 판단 %s KST(%d분 전) · 신호 %s" % (
        time.strftime("%m-%d %H:%M", time.gmtime(w["t"] + 9 * 3600)), (now - w["t"]) // 60, ", ".join(m[4:] for m in w["signals"]) or "없음")]
    if now - w["t"] > 2 * BAR:
        out.append("  ⚠ 30분 넘게 판단이 없다 — 돌고 있는지 본다")
    out.append("  사는 조건(셋 다): 15분 %s 이하 · 4시간 %s 이하 · BTC 24시간 %s 이하(지금 %s)" % (pct(M15), pct(H4), pct(BTC24), pct(w["btc24"])))
    out += ["  %-5s 15분 %s · 4시간 %s" % (m[4:], pct(v["m15"]), pct(v["h4"])) for m, v in sorted(w["coins"].items())]
    out.append("  드문 신호다: 한 해 열 번 남짓. 몇 주 동안 안 사는 것이 정상이다")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="큰 5종목 급락 뒤 1시간 — 소액 실주문(규칙 %s)" % RULE_ID)
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    state_dir = os.path.expanduser(os.environ.get("DROP_PILOT_STATE_DIR", "~/drop_pilot_state"))
    os.makedirs(state_dir, exist_ok=True)
    now = time.time()
    if a.status:
        print(watch_text(state_dir, now))
        print(ol.summary(state_dir) or "[ob_live 실주문] 아직 기록 없음")
        return 0
    p = params()
    trader, why = ol.make_trader(p, state_dir, version=RULE_ID)
    if a.check:
        import ob_ready
        bad, info = ([why], []) if trader is None else ob_ready.check_trader(trader, p, list(COINS), now)
        if trader is not None:
            try:
                q = int(now // BAR) - 1
                _, vals = look({m: fetch_bars(m, q) for m in (BTC,) + COINS}, q)
                lack = [m[4:] for m, v in vals["coins"].items() if None in v.values()] + ([] if vals["btc24"] is not None else ["BTC"])
                (bad if lack else info).append("15분봉이 모자란 종목: %s" % ", ".join(lack) if lack else "15분봉 읽기 됨")
            except Exception as e:
                bad.append("15분봉을 읽지 못했다: %s" % type(e).__name__)
        for x in info:
            print("  · " + x)
        for x in bad:
            print("  ✗ " + x)
        print("READY_FAIL" if bad else "READY_OK")
        return 1 if bad else 0
    if trader is None:
        print("[drop_live] 시작하지 못한다: %s" % why, flush=True)
        return 2
    lock = open(os.path.join(state_dir, "lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("[drop_live] 같은 상태 폴더로 이미 돌고 있다. 끝낸다.", flush=True)
        return 2
    stop = {"now": False}
    for sg in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sg, lambda *_: stop.update(now=True))
    trader.s = ol.load_state(state_dir)             # 잠근 뒤의 상태로
    print("[drop_live] 실주문 · 규칙 %s · %s · 한 번 %d원 · 동시 %d · 60분 뒤 매도" % (RULE_ID, " ".join(m[4:] for m in COINS), p["order_krw"], p["max_open"]), flush=True)
    trader.startup(now)
    run = Runner(trader, state_dir)
    while not stop["now"]:
        t0 = time.time()
        try:
            run.turn()
        except Exception as e:                      # 한 번의 실패가 돌기를 멈추지 않는다(상태는 주문마다 저장됐다)
            trader.alert("step", "실주문 처리 중 오류(%s) — 다음 바퀴에 이어 간다" % type(e).__name__, t0)
        while time.time() - t0 < p["poll_sec"] and not stop["now"]:
            time.sleep(0.5)
    print("[drop_live] 끝", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
