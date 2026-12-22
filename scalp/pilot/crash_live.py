#!/usr/bin/env python3
"""crash_live — 큰 5종목이 급하게 빠진 뒤 60분만 들고 있는 소액 시범 (사용자 12/22 "계속할래", 고문 판정 12/22 ⑥).

호가 점수의 실매매는 비용을 못 넘어 그만 사고, 신호만 등록 후보 A-202611-02(주 대상)로 바꾼다. 주문 · 한도 · STOP · 장부는 ob_live.LiveTrader 그대로다.

  15분봉이 끝날 때마다, ETH · XRP · SOL · DOGE · ADA 가운데
    그 15분에 3% 이상 내렸고, 4시간 동안 5.92% 이상 내렸고, BTC 가 24시간 동안 1.73% 이상 내렸으면
  시장가로 사서 60분 뒤 시장가로 판다. 여럿이면 4시간 낙폭이 큰 것부터, 동시에 2종목까지. 목표 · 손절은 없다.
  전진 추적기(discover.build_trades)와 똑같이, 같은 종목의 앞선 3% 급락 뒤 4봉 동안은(그때 안 샀어도) 새 신호로 치지 않는다(counted).

알고 쓸 것
  · 과거 값은 9년 자료를 본 뒤 고른 규칙의 것이고, 앞날의 이익을 보장하지 않는다. 몇 주 ~ 몇 달 동안 신호가 없을 수 있다(정상).
  · 손절이 없다. −48% 에서만 판다: 그보다 내려가면 최소 주문 금액(5,000원) 아래라 팔 수 없다(ob_pilot.check_config 가 막는다).
  · 기존 10종목(급락 연구의 검증 구간)은 사지도 읽지도 않는다.

실행 (상태 폴더 CRASH_PILOT_STATE_DIR, 기본 ~/crash_pilot_state)
  python3 crash_live.py                          그림자(기본): 주문 없음. 지금 호가에 사고판 것으로 <상태 폴더>/shadow 에 적는다. 텔레그램 없음
  CRASH_PILOT_MODE=LIVE python3 crash_live.py    실주문. 옛 시범(ob_pilot LIVE · drop_live)이 돌고 있으면 시작하지 않는다
  python3 crash_live.py --check                  실주문을 켜기 전 점검(실제 주문 없음) → READY_OK / READY_FAIL
  python3 crash_live.py --status                 손익과, 지금 값이 사는 조건에서 얼마나 떨어져 있는지
  멈춤 풀기 · 손으로 정리한 것 빼기(서비스를 멈춘 뒤): OB_PILOT_STATE_DIR=<이 상태 폴더> python3 ob_pilot.py --reset-halt | --forget-live KRW-X --got 9800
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
PILOT = {"target": 9.0, "stop": 0.48, "hold_sec": 4 * BAR,                   # 목표 · 손절은 없음과 같게
         "max_open": 2, "max_entries_per_day": 10, "daily_loss_cap_krw": 1000, "loss_cap_krw": 5000, "order_krw": 10000, "max_spread_pct": 0.5}
SETTLE_SEC = 3                                     # 봉이 끝나고 이만큼 뒤에 읽는다
WAIT_SEC = 20                                      # 막 끝난 봉이 안 나온 종목을 이만큼까지 기다린다(그 뒤에는 나온 종목만 본다)
LATE_SEC = 60                                      # 봉이 끝나고 이보다 늦게 안 신호로는 사지 않는다
WATCH_NAME = "crash_watch.json"


def params():
    return ob.check_config({"pilot": dict(PILOT)})


# ---------------------------------------------------------------- 신호 (순수 함수)
def ret(bars, q, n):
    """봉 q 의 종가 ÷ n 봉 앞의 종가 − 1. 어느 쪽이든 그 봉이 없으면 None(discover.Bars.ret 과 같다)."""
    a, z = bars.get(q), bars.get(q - n)
    return a / z - 1 if a and z else None


def counted(b, q):
    """추적기가 봉 q 의 급락을 거래로 세는가. 한 급락을 세면 그 뒤 4봉 동안은 같은 종목의 새 급락을 세지 않는다.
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


def fires(coin, btc, q):
    """15분봉 종가 {봉 번호: 종가} 둘 → 막 닫힌 봉 q 에서 사는가(참/거짓). 값을 하나라도 못 구하면 거짓."""
    m15, h4, btc24 = ret(coin, q, 1), ret(coin, q, N_H4), ret(btc, q, N_D1)
    return None not in (m15, h4, btc24) and m15 <= M15 and h4 <= H4 and btc24 <= BTC24 and counted(coin, q)


def look(bars, q):
    """→ (신호 [(종목, 값), …] 4시간 낙폭이 큰 순, 지금 값 {btc24, coins})."""
    btc = bars.get(BTC) or {}
    btc24 = ret(btc, q, N_D1)
    now = {m: {"m15": ret(bars.get(m) or {}, q, 1), "h4": ret(bars.get(m) or {}, q, N_H4)} for m in COINS}
    found = [(m, dict(now[m], btc24=btc24)) for m in COINS if fires(bars.get(m) or {}, btc, q)]
    found.sort(key=lambda x: (x[1]["h4"], x[0]))
    return found, {"btc24": btc24, "coins": now}


# ---------------------------------------------------------------- 시세
def fetch_bars(market, q, get=ob.http_json):
    """봉 번호 q(끝난 봉)까지의 15분봉 종가 → {봉 번호: 종가}. 진행 중인 봉은 들어오지 않는다."""
    to = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime((q + 1) * BAR))
    out = {}
    for r in get("%s/candles/minutes/15?market=%s&count=%d&to=%s" % (ob.API, market, N_D1 + 4, urllib.parse.quote(to))):
        k = calendar.timegm(time.strptime(r["candle_date_time_utc"], "%Y-%m-%dT%H:%M:%S")) // BAR
        if k <= q:
            out[k] = float(r["trade_price"])
    return out


def top_of_book(quotes):
    """fetch_quotes 의 결과 → {종목: (매수 1호가, 매도 1호가)}. 호가가 비면 뺀다."""
    out = {}
    for m, x in quotes.items():
        u = x.get("units") or []
        if u and float(u[0]["bid_price"]) > 0:
            out[m] = (float(u[0]["bid_price"]), float(u[0]["ask_price"]))
    return out


class PaperEx(object):
    """그림자용: 거래소에 닿지 않고, 마지막에 읽은 호가(살 때 매도 1호가 · 팔 때 매수 1호가)에 전부 체결된 것으로 답한다."""

    def __init__(self):
        self.trader, self.quotes, self.done = None, {}, {}

    def account(self, currency):
        if currency == "KRW":
            return 1e9, 0.0
        pos = self.trader.s["pos"].get("KRW-" + currency)
        return (pos["qty"] if pos else 0.0), 0.0

    def place(self, market, side, identifier, krw=None, volume=None):
        bb, ba = self.quotes[market][:2]
        px, vol = (ba, krw / ba) if side == "bid" else (bb, float(volume))
        self.done[identifier] = {"uuid": "paper-" + identifier, "state": "done", "executed_volume": repr(vol), "trades_count": 1, "paid_fee": repr(vol * px * ol.hx.FEE),
                                 "trades": [{"price": repr(px), "volume": repr(vol), "funds": repr(vol * px)}]}

    def order(self, identifier):
        return self.done.get(identifier)


def old_pilots(proc="/proc"):
    """돌고 있는 옛 시범의 실주문 프로세스 pid: ob_pilot.py(OB_PILOT_MODE=LIVE) · drop_live.py. 환경을 못 읽으면 실주문으로 본다."""
    pids = []
    for name in os.listdir(proc) if os.path.isdir(proc) else []:
        if not name.isdigit():
            continue
        try:
            with open(os.path.join(proc, name, "cmdline"), "rb") as f:
                args = f.read().split(b"\0")
            files = {os.path.basename(a) for a in args[:3]}
            if not files & {b"ob_pilot.py", b"drop_live.py"} or {b"--status", b"--check"} & set(args):
                continue
        except OSError:
            continue
        try:
            with open(os.path.join(proc, name, "environ"), "rb") as f:
                live = b"OB_PILOT_MODE=LIVE" in f.read().upper().split(b"\0")
        except OSError:
            live = True
        if live or b"drop_live.py" in files:
            pids.append(int(name))
    return sorted(pids)


# ---------------------------------------------------------------- 돌기
class Runner(object):
    def __init__(self, trader, bars=fetch_bars, quotes=ob.fetch_quotes, clock=time.time, rivals=old_pilots):
        self.tr, self.bars, self.quotes, self.clock, self.rivals = trader, bars, quotes, clock, rivals
        self.path = trader.dir / WATCH_NAME
        self.w = {}
        if self.path.exists():
            with open(self.path, encoding="utf-8") as f:
                self.w = json.load(f)
        self.n_err, self.daily = 0, None

    def check_bar(self):
        """새로 끝난 봉이 있으면 한 번 판단한다 → 신호 목록(없으면 빈 목록) 또는 None(판단할 때가 아님 · 아직 못 읽음)."""
        now = self.clock()
        q = int(now // BAR) - 1
        if q == self.w.get("q") or now - (q + 1) * BAR < SETTLE_SEC:
            return None
        try:
            bars = {m: self.bars(m, q) for m in (BTC,) + COINS}
        except Exception as e:                      # 다음 바퀴에 다시. LATE_SEC 를 넘기면 읽히더라도 사지 않는다
            self.n_err += 1
            if self.n_err <= 3 or self.n_err % 60 == 0:
                print("[crash_live] 봉을 못 읽음(%d번째): %s" % (self.n_err, type(e).__name__), flush=True)
            return None
        missing = [m for m, b in bars.items() if q not in b]
        now = self.clock()
        if missing and now - (q + 1) * BAR <= WAIT_SEC:
            return None
        late = now - (q + 1) * BAR > LATE_SEC
        cands, vals = look(bars, q)
        self.note(q, now, late, missing, cands, vals)
        return [] if late else cands

    def note(self, q, now, late, missing, cands, vals):
        """판단을 적고(--status 가 읽는다), UTC 하루의 마지막 봉이면 하루 한 줄을 준비한다(09:00 KST)."""
        w = self.w
        day, n_sig, n_miss = w.get("day") or ol.utc_day(q * BAR), w.get("n_sig", 0) + len(cands), w.get("n_miss", 0) + int(late)
        if w.get("q") is not None:
            n_miss += max(0, q - w["q"] - 1)        # 꺼져 있었거나 끝내 못 읽은 봉
        if cands:
            self.tr.log({"ev": "signal", "t": now, "q": q, "late": late, "coins": [dict(m=m, **{k: round(v, 5) for k, v in sc.items()}) for m, sc in cands]})
        if ol.utc_day((q + 1) * BAR) != day:
            self.daily = daily_text(n_sig, n_miss)
            day, n_sig, n_miss = ol.utc_day((q + 1) * BAR), 0, 0
        self.w = {"t": now, "q": q, "late": late, "missing": missing, "signals": [m for m, _ in cands], "day": day, "n_sig": n_sig, "n_miss": n_miss, **vals}
        ob.save_json(str(self.path), self.w)

    def turn(self):
        """한 바퀴: 봉 판단 → 필요한 종목의 호가만 읽음 → 주문 정리 · 나오기 · 들어가기."""
        cands = self.check_bar()
        if cands:
            pids = self.rivals()
            if pids:
                self.tr.alert("rival", "옛 시범의 실주문이 돌고 있어(pid %s) 사지 않는다" % pids, self.clock())
                cands = []
        need = set(self.tr.s["pos"]) | {o["m"] for o in self.tr.unresolved().values()} | {m for m, _ in cands or []}
        quotes = {}
        for _ in range(3 if cands else 1):          # 신호는 이 바퀴에서만 쓰므로 호가를 몇 번 더 읽어 본다
            if not need:
                break
            try:
                quotes = top_of_book(self.quotes(sorted(need)))
                break
            except Exception as e:
                print("[crash_live] 호가를 못 읽음: %s" % type(e).__name__, flush=True)
        if isinstance(self.tr.ex, PaperEx):
            self.tr.ex.quotes = quotes
        if need or cands is not None:
            self.tr.step(self.clock(), quotes, cands or None)
        if self.daily:                              # 알림은 주문 뒤에(전송이 늦어도 주문이 밀리지 않게)
            text, self.daily = self.daily, None
            self.tr.notify(text)

    def rest(self):
        """다음 바퀴까지 쉴 초: 열린 것이 있으면 5초, 없으면 다음 봉이 끝날 때까지."""
        now, poll = self.clock(), self.tr.p["poll_sec"]
        q = int(now // BAR) - 1
        if self.tr.s["pos"] or self.tr.unresolved():
            return poll
        if self.w.get("q") != q:                    # 아직 못 본 봉이 있다. 늦은 뒤에는 기록만 하므로 천천히
            return poll if now - (q + 1) * BAR <= LATE_SEC else 60
        return (q + 2) * BAR + SETTLE_SEC - now


def daily_text(n_sig, n_miss):
    head = "⚠ [시범] 제때 못 본 15분봉 %d개" % n_miss if n_miss else "☀️ [시범] 정상"
    return head + (", 신호 %d번" % n_sig if n_sig else ", 신호 없음")


# ---------------------------------------------------------------- 사람이 보는 것
def pct(v):
    return "못 읽음" if v is None else "%+.2f%%" % (100 * v)


def watch_text(state_dir, now):
    path = Path(state_dir) / WATCH_NAME
    if not path.exists():
        return "[crash_live] 아직 한 번도 판단하지 않았다(15분마다 한 번 본다)"
    with open(path, encoding="utf-8") as f:
        w = json.load(f)
    out = ["[crash_live] 마지막 판단 %s KST(%d분 전) · 신호 %s" % (
        time.strftime("%m-%d %H:%M", time.gmtime(w["t"] + 9 * 3600)), (now - w["t"]) // 60, ", ".join(m[4:] for m in w["signals"]) or "없음")]
    if now - w["t"] > 2 * BAR:
        out.append("  ⚠ 30분 넘게 판단이 없다 — 돌고 있는지 본다")
    out.append("  사는 조건(셋 다): 15분 %s 이하 · 4시간 %s 이하 · BTC 24시간 %s 이하(지금 %s)" % (pct(M15), pct(H4), pct(BTC24), pct(w["btc24"])))
    out += ["  %-5s 15분 %s · 4시간 %s" % (m[4:], pct(v["m15"]), pct(v["h4"])) for m, v in sorted(w["coins"].items())]
    out.append("  드문 신호다. 몇 주 ~ 몇 달 동안 안 사는 것이 정상이다")
    return "\n".join(out)


def status_text(state_dir, now):
    out = []
    for name, d in (("실주문", Path(state_dir)), ("그림자", Path(state_dir) / "shadow")):
        if (d / WATCH_NAME).exists() or (d / ol.STATE_NAME).exists():
            out.append("== %s ==\n%s\n%s" % (name, watch_text(d, now), (ol.summary(str(d)) or "아직 장부 없음").replace("[ob_live 실주문]", "[장부]")))
    return "\n".join(out) or "[crash_live] %s 에 아직 기록이 없다" % state_dir


def check(state_dir, p, now):
    """실주문을 켜기 전 점검 → (막는 것들, 알릴 것들)."""
    import ob_ready
    trader, why = ol.make_trader(p, state_dir, version=RULE_ID)
    bad, info = ([why], []) if trader is None else ob_ready.check_trader(trader, p, list(COINS), now)
    pids = old_pilots()
    if pids:
        bad.append("옛 시범의 실주문이 돌고 있다(pid %s)" % pids)
    try:
        q = int(now // BAR) - 1
        _, vals = look({m: fetch_bars(m, q) for m in (BTC,) + COINS}, q)
        lack = [m[4:] for m, v in vals["coins"].items() if None in v.values()] + ([] if vals["btc24"] is not None else ["BTC"])
        (bad if lack else info).append("15분봉이 모자란 종목: %s" % ", ".join(lack) if lack else "15분봉 읽기 됨")
    except Exception as e:
        bad.append("15분봉을 읽지 못했다: %s" % type(e).__name__)
    return bad, info


def main(argv=None):
    ap = argparse.ArgumentParser(description="큰 5종목 급락 뒤 60분 — 소액 시범(규칙 %s)" % RULE_ID)
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    state_dir = os.path.expanduser(os.environ.get("CRASH_PILOT_STATE_DIR", "~/crash_pilot_state"))
    mode = os.environ.get("CRASH_PILOT_MODE", "SHADOW").strip().upper()
    if mode not in ("SHADOW", "LIVE"):
        print("[crash_live] CRASH_PILOT_MODE=%s — SHADOW 또는 LIVE 만 안다. 아무것도 하지 않고 끝낸다." % mode, flush=True)
        return 2
    if a.status:
        print(status_text(state_dir, time.time()))
        return 0
    p = params()
    if mode == "SHADOW" and not a.check:
        state_dir = os.path.join(state_dir, "shadow")
    os.makedirs(state_dir, exist_ok=True)
    if a.check:
        bad, info = check(state_dir, p, time.time())
        for x in info:
            print("  · " + x)
        for x in bad:
            print("  ✗ " + x)
        print("READY_FAIL" if bad else "READY_OK")
        return 1 if bad else 0
    lock = open(os.path.join(state_dir, "lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("[crash_live] 같은 상태 폴더로 이미 돌고 있다. 끝낸다.", flush=True)
        return 2
    try:
        if mode == "LIVE":
            pids = old_pilots()
            trader, why = (None, "옛 시범의 실주문이 돌고 있다(pid %s)" % pids) if pids else ol.make_trader(p, state_dir, version=RULE_ID)
            if trader is None:
                print("[crash_live] 실주문을 시작하지 못한다: %s — 끝낸다." % why, flush=True)
                return 2
            run = Runner(trader)
        else:
            ex = PaperEx()
            trader = ex.trader = ol.LiveTrader(p, ex, state_dir, ol.load_state(state_dir), bot_pids=lambda: [], version=RULE_ID)
            run = Runner(trader, rivals=lambda: [])
        stop = {"now": False}
        for sg in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sg, lambda *_: stop.update(now=True))
        print("[crash_live] %s · 규칙 %s · %s · 한 번 %d원 · 동시 %d · 60분 뒤 매도" % (
            "실주문(LIVE)" if mode == "LIVE" else "그림자(주문 없음)", RULE_ID, " ".join(m[4:] for m in COINS), p["order_krw"], p["max_open"]), flush=True)
        trader.startup(time.time())
        while not stop["now"]:
            try:
                run.turn()
            except Exception as e:                  # 한 번의 실패가 돌기를 멈추지 않는다(상태는 주문마다 저장됐다)
                trader.alert("step", "주문 처리 중 오류(%s) — 다음 바퀴에 이어 간다" % type(e).__name__, time.time())
            until = time.time() + max(0.5, run.rest())
            while time.time() < until and not stop["now"]:
                time.sleep(0.5)
        print("[crash_live] 끝", flush=True)
        return 0
    finally:
        lock.close()


if __name__ == "__main__":
    sys.exit(main())
