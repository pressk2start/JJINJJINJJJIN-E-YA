#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""ob_live — ob_pilot 의 실주문 쪽. ob_pilot.py 가 OB_PILOT_MODE=LIVE 일 때만 불러 쓴다(그림자만 쓸 때는 이 파일을 읽지도 않는다).

왜 있나 (사용자 2026-12-18 "하게 해 줘"): 소액으로 실제로 사고팔면서 고쳐 나간다. 목적은 수익이 아니라 실제 체결을 재는 것이다 —
  체결가, 신호 때 매도 1호가 대비 미끄러짐, 주문에서 체결까지 걸린 시간, 실제 수수료, 체결 뒤의 움직임.
  첫 판은 **시장가로만 산다**(taker). 매수 호가에 걸어 두는 주문(maker)은 다음 판이다 — 일부만 체결되면 5,000원(최소 주문 금액)
  아래 조각이 남아 팔 수 없게 되는 문제를 먼저 정해야 한다. 그림자(ob_pilot)는 같은 신호로 계속 돌며 taker · maker 가상 매매를 적는다.

주문 코드는 H3 실행기(trend/h3_executor.py)의 것을 그대로 불러 쓴다: 서명, 시장가 주문, 주문 조회, 체결 집계(parse_fill),
  bot.py 확인, 텔레그램. 복제하지 않는다.

한도 (ob_pilot 의 pilot 설정과 같은 값 — 사용자 12/18 '보수적으로 시작'):
  한 번 order_krw(1만 원)어치 시장가 매수, 동시 max_open(1), UTC 하루 max_entries_per_day(10)번(보낸 매수 주문 수),
  열린 금액 ≤ budget_krw(10만 원), 그날(UTC, 09:00 KST 에 바뀜) 실현 손익 ≤ −daily_loss_cap_krw(1천 원)이면 그날은 새로 사지 않음,
  누적 실현 손익 ≤ −loss_cap_krw(5천 원)이면 멈춤(--reset-halt 로만 푼다). 호가 차이가 max_spread_pct(0.5%)를 넘으면 사지 않음.
  **손실 한도 둘은 0 이면 없는 것이다. 사용자가 12/27 에 없앴다("한도 걍 없애자") — start_live.sh 가 0 으로 적는다.** 그 한도로 이미 멈춰 있던 것도 그렇게 켜면 풀린다.
  그 뒤로는 손실 때문에 저절로 멈추지 않는다. 멈추려면 STOP 파일을 만든다.
  손익은 실제 체결(체결 금액 · 낸 수수료)로만 센다. 나오는 법은 그림자와 같다: 매수 1호가가 체결 평균가의 +target / −stop 에 닿거나
  hold_sec 이 지나면 시장가로 판다. fade_sec 을 켜면 목표에서 파는 대신 꼭대기를 따라가다 꺾이면 판다(ob_pilot 맨 위 4).

  꺾여서 판 것은, 그대로 들고 있었으면 원래 규칙(목표 · 손절 · 시간)으로 얼마에 팔렸을지를 호가로 끝까지 따라가 장부에 적는다(if_held).
  들고 있는 동안 이미 목표에 닿았던 것은 (그 뒤 손절 · 시간으로 나왔어도) 그때의 값으로 견준다. 새로 사는 것은 막지 않는다. 꼭대기를 따라가는 것이 나은지를 이 짝으로 안다 —
  합을 아침 한 줄과 --status 에 적는다.

사지 않는 때 (하나라도)
  · 멈춤 · 그날 한도 · 동시 수 · 시험 자금 · 하루 횟수 · 호가 차이
  · 상태 폴더에 STOP 파일이 있다 (사람이 만든다: touch ~/ob_pilot_state/STOP — 지우면 다시 산다. 나오는 매도는 그대로 한다)
  · 결과를 모르는 주문이 하나라도 있다
  · bot.py 가 돌고 있다 — bot.py 는 자기가 사지 않은 코인을 '유령 포지션' 으로 넘겨받아 팔기 때문이다(나오는 매도는 막지 않는다)
  · 계좌에 그 코인이 이미 DUST_KRW(1,000원)어치 이상 있다 — 시범 것이 아닌 코인과 섞지 않는다
  · 원화가 모자라다
  · 2026-12-24 00:00 UTC ~ 2027-01-14 00:00 UTC 의 기존 10종목(급락 연구의 검증 구간) — 고문이 허락하면 설정 pilot.blind_ok = true
  설정이 실주문 최대(LIVE_MAX: 1회 1만 원 · 동시 3 · 시험 자금 10만 원 · 하루 200번)를 넘으면 시작하지 않는다.

주문 안전 (H3 실행기와 같은 원칙)
  · 주문마다 새 번호(identifier)를 쓰고, 보내기 '전에' 상태 파일에 적고 저장한다. 같은 주문을 다시 보내지 않는다.
  · 보낸 뒤 체결을 조회해 반영한다. 조회로 끝난 것을 못 보면 '결과 모름' 으로 남기고 읽기마다 다시 조회한다(그동안 새로 사지 않는다).
  · 거래소가 요청을 거절(4xx)했으면 주문은 없는 것이다.
  · '없음' 이 ABSENT_NEEDED(3)번(MISS_GAP_SEC 넘게 떨어진 확인만 센다), 보낸 뒤 ABSENT_AFTER_SEC 넘어 확인되고 계좌가 맞으면
    (매수: 그 코인이 계좌에 없음, 매도: 장부 수량이 계좌에 그대로 있음) 들어가지 않은 주문으로 본다. 계좌가 안 맞으면 사람을 기다린다(알림).
  · 나오기로 정하면(목표 · 손절 · 시간) 다 팔릴 때까지 그 결정을 지킨다(exiting). 일부만 팔리거나 거절된 뒤 값이 돌아와도 남은 것을 판다(제3세션 12/18).
  · 체결을 늦게 확인한 매수의 보유 시간은 확인한 때가 아니라 주문을 보낸 때부터 센다(제3세션 12/18).
  · 다시 띄우면 결과 모르는 주문부터 조회하고, 열린 포지션의 수량을 계좌와 대조한다(장부를 자동으로 고치지 않는다 — 알린다).
  · 팔 수량은 장부 수량과 계좌의 팔 수 있는 수량 가운데 작은 것. 5,000원 아래면 팔지 못한다 → 알리고
    읽기마다 다시 확인한다(잠긴 수량이 풀리거나 값이 오르면 stuck 을 풀고 판다). 끝내 안 되면 사람이 앱에서 정리한 뒤
    --forget-live KRW-X --got 받은금액 으로 장부에서 뺀다. 받은 금액은 꼭 적는다(모르면 0). 받은 금액 − 넣은 돈을 적는 날 · 누적 손익에 더한다.
    0 으로 적으면 넣은 돈이 모두 손실로 잡힌다 — 손실 한도를 두었으면 거기 걸려 새로 사지 않는다(고문 판정 12/22 ④ B 5).
    그 종목에 결과 모르는 주문이 있으면 빼지 않는다(먼저 조회로 정리). 거래소에 없는 것이 확인된 주문이면 같이 닫는다(제3세션 12/22).
    팔 수 없다고 표시된(stuck) 것이나 거래소에 없던 매도가 남은 것만 뺀다 — 같은 정리를 두 번 쳐서 그 뒤 새로 산 것을 빼는 일이 없게(고문 판정 12/22 ⑦ D).
  · 나오는 규칙(target · stop · hold_sec)은 매수를 보낼 때 주문에 적어 그 포지션이 끝까지 쓴다. 확인 전에 설정을 바꿔 다시 띄워도 섞이지 않는다(제3세션 12/22).
  · STOP 은 계좌를 읽은 뒤, 보내기 바로 전에 한 번 더 본다(제3세션 12/22).
  · --reset-halt 는 그때부터 누적 한도를 새로 센다(전체 누적은 그대로 남는다).
  · 디스크가 차서 상태 · 장부를 못 적으면 새로 사지 않는다(산 것을 잊을 수 있다). 들고 있는 것은 그래도 판다. 알린다(2026-12-26).
  · 들고 있는 종목의 호가를 NOQUOTE_SEC 넘게 못 읽으면 알린다 — 그동안은 목표 · 손절에 닿아도 팔지 못한다(2026-12-26).

파일 (ob_pilot 과 같은 상태 폴더): state_live.json, ledger_live.jsonl(사건 한 줄씩: buy · sell · no_fill · absent · rejected · day_halt · halt · forget).
키: OB_PILOT_ACCESS_KEY · OB_PILOT_SECRET_KEY, 없으면 UPBIT_ACCESS_KEY · UPBIT_SECRET_KEY. 환경변수에 없으면 OB_PILOT_ENV_FILE
  (기본 /home/ubuntu/bot/.env)에서 읽는다. 키 값은 어디에도 찍지 않는다. 텔레그램은 H3 와 같은 변수(TELEGRAM_TOKEN · TG_CHATS 등).
"""
import bisect
import json
import math
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _h3_dir():
    """h3_executor.py 가 있는 폴더: OB_PILOT_H3_DIR → 저장소 안(../../trend) → 서버의 봇 폴더. 저장소 밖에 따로 내려받아 둔 경우에도 찾게."""
    for d in (os.environ.get("OB_PILOT_H3_DIR") or "", str(HERE.parents[1] / "trend"), "/home/ubuntu/bot/trend"):
        if d and os.path.exists(os.path.join(d, "h3_executor.py")):
            return d
    raise ImportError("h3_executor.py 를 찾지 못했다 — OB_PILOT_H3_DIR 로 그 폴더를 알려 준다")


sys.path.insert(0, _h3_dir())
import h3_executor as hx  # noqa: E402  (주문 · 서명 · 체결 집계 · bot.py 확인 · 텔레그램)

STATE_NAME, LEDGER_NAME, STOP_NAME = "state_live.json", "ledger_live.jsonl", "STOP"
ABSENT_NEEDED, ABSENT_AFTER_SEC, MISS_GAP_SEC = 3, 60, 15
CONFIRM_TRIES, CONFIRM_GAP = 10, 0.5            # 보낸 직후 체결 조회: 0.5초 간격 10번
DUST_KRW = 1000
ALERT_GAP_SEC = 3600
SELL_RETRY_SEC = 60                             # 매도가 거절 · 체결 0 으로 끝나면 이만큼 뒤에 새 번호로 다시
NOQUOTE_SEC = 300                               # 들고 있는 종목의 호가를 이만큼 못 읽으면 알린다
TG_MOST = 4000                                  # 텔레그램이 한 번에 받는 길이는 4,096자인데 그림 글자는 두 자로 센다
TOL = 1e-9                                      # 문턱 비교의 상대 여유(ob_pilot 과 같다 — 정확히 +1% 에 닿은 것을 놓치지 않게)
LIVE_MAX = {"order_krw": 10000, "max_open": 3, "budget_krw": 100000, "max_entries_per_day": 200}     # 실주문이 따로 지키는 최대(ob_pilot.HARD_MAX 와 같아야 한다 — 검사)
BLIND_MARKETS = ("KRW-PIEVERSE", "KRW-SANC", "KRW-EUL", "KRW-O", "KRW-CASHCAT", "KRW-VANA", "KRW-CP", "KRW-DOS", "KRW-BARD", "KRW-TRUMP")
BLIND_FROM, BLIND_UNTIL = 1798070400, 1799884800   # 2026-12-24 00:00 UTC ~ 2027-01-14 00:00 UTC: 기존 10종목의 급락 연구 검증 구간(고문 12/09 ⑨ B).
                                                   # 이 동안 이 종목들은 사지 않는다 — 고문이 허락하면 설정의 pilot.blind_ok = true
WHY = {"target": "목표", "stop": "손절", "time": "시간", "turn": "꺾임", "fade": "식음"}                  # 식음 = 12/26 밤까지의 규칙
PEAKS = (0.0, 0.2, 0.5, 1.0, 2.0)                # 끝난 매매를 산 뒤의 꼭대기(거기서 팔았으면 수수료를 빼고 몇 %)로 나누는 값. 4시간의 기록에서 쓰는 것과 같다(검사로 지킨다)
PEAK_NAMES = ("본전에도 못 간 것", "0 ~ 0.2%", "0.2 ~ 0.5%", "0.5 ~ 1%", "1 ~ 2%", "2% 넘게")
GLOBAL_SKIPS = ("halted", "day_cap", "max_open", "budget", "day_entries", "unresolved", "stop_file", "bot_running", "account_error")


def exit_reason(bb, entry, held_sec, p, top=0.0, still_sec=0.0, strong=False):
    """ob_pilot.exit_reason 과 같다(검사로 지킨다): 'target' | 'stop' | 'time' | 'turn' | None."""
    turn = p.get("fade_sec")
    if not turn and bb >= entry * (1 + p["target"]) * (1 - TOL):
        return "target"
    if bb <= entry * (1 - p["stop"]) * (1 + TOL):
        return "stop"
    if held_sec >= p["hold_sec"]:
        return "time"
    if turn and not strong and bb >= entry * (1 + p["fade_min"]) * (1 - TOL):
        gap = p.get("fade_gap", 0.003)
        if bb <= top * (1 - gap) * (1 + TOL) or (still_sec >= turn and bb >= entry * (1 + p["fade_min"] + gap) * (1 - TOL)):
            return "turn"
    return None


def over_limits(params):
    """실주문이 따로 지키는 최대를 넘는 설정 이름들."""
    return sorted(k for k, cap in LIVE_MAX.items() if not params.get(k, 0) <= cap)


def utc_day(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def confirmed_absent(rec, now):
    """거래소에 없는 것이 띄엄띄엄 여러 번, 보낸 뒤 넉넉히 지나 확인됐나."""
    return len(rec["misses"]) >= ABSENT_NEEDED and now - rec["t"] >= ABSENT_AFTER_SEC


def new_state():
    return {"version": 1, "pos": {}, "orders": {}, "seq": 0, "cum_pnl": 0.0, "cum_base": 0.0, "halted": False, "day": "", "day_pnl": 0.0,
            "day_entries": 0, "day_halted": "", "alerts": {}, "skips": {}, "n_buys": 0, "n_sells": 0,
            "ghosts": {}, "turn": {"n": 0, "real": 0.0, "held": 0.0}}       # 꼭대기를 따라간 것: 견주는 중인 것, 끝난 것의 합(실제 · 예전 규칙이면)


def load_state(state_dir):
    path = Path(state_dir) / STATE_NAME
    if path.exists():
        with open(path, encoding="utf-8") as f:
            st = json.load(f)
        for k, v in new_state().items():
            st.setdefault(k, v)
        return st
    return new_state()


class LiveTrader(object):
    """실주문. step(now, quotes, cands) 를 읽기마다 부른다. quotes = {종목: (매수 1호가, 매도 1호가, …)}, cands = 그 분의 신호
    [(종목, 점수 dict), …](점수 높은 순) 또는 None(이번 읽기는 판단하는 분이 아니다)."""

    def __init__(self, params, exchange, state_dir, state=None, notify=None, bot_pids=None, sleep=time.sleep, version=""):
        self.p, self.ex, self.dir = params, exchange, Path(state_dir)
        self.s = state if state is not None else new_state()
        self.notify = notify or (lambda text: True)
        self.bot_pids = bot_pids or hx.running_bot_pids
        self.sleep = sleep
        self.ver = str(version)
        self.max_spread = float(params.get("max_spread_pct", 0.5)) / 100.0
        if params.get("loss_cap_krw") == 0:                              # 누적 한도를 없앴다 → 그 한도로 멈춰 있던 것을 푼다
            self.s["halted"] = False

    # ---------------------------------------------------------------- 파일 · 알림
    def save(self):
        tmp = self.dir / (STATE_NAME + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.s, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.dir / STATE_NAME)

    def keep(self, now):
        """저장. 못 적어도 돌기는 이어 간다(파는 일이 막히지 않게) → 적었나."""
        try:
            self.save()
            return True
        except OSError as exc:
            self.disk_trouble(exc, now)
            return False

    def disk_trouble(self, exc, now):
        self.alert("disk", "서버에 기록을 적지 못했다(%s, 디스크가 찼을 수 있다) — 그동안 새로 사지 않는다. 들고 있는 것은 판다" % type(exc).__name__, now)

    def log(self, row):
        row = dict(row)
        row.setdefault("ver", self.ver)
        print("[ob_live] " + json.dumps(row, ensure_ascii=False), flush=True)
        try:
            with open(self.dir / LEDGER_NAME, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError as exc:
            self.disk_trouble(exc, row["t"])

    def alert(self, key, text, now, gap=ALERT_GAP_SEC):
        """같은 key 의 알림은 gap 초에 한 번. key 가 여럿이면 하나라도 때가 됐을 때 보낸다. 전달됐을 때만 '알렸음' 으로 적는다."""
        keys = [key] if isinstance(key, str) else list(key)
        print("[ob_live] ⚠ " + text, flush=True)
        if all(now - self.s["alerts"].get(k, -1e18) < gap for k in keys):
            return
        if self.notify("⚠ [시범] " + text):
            self.s["alerts"].update({k: now for k in keys})

    def day_text(self):
        """끝난 하루(UTC) 한 줄. 날이 바뀐 첫 읽기(09:00 KST)에 보낸다 — 아침에 이 줄이 안 오면 프로그램이 멎은 것이다."""
        s = self.s
        return "☀️ [시범] 지난 하루 매수 %d번 · 손익 %+.0f원 · 누적 %+.0f원 · 들고 있는 것 %s%s%s" % (
            s["day_entries"], s["day_pnl"], s["cum_pnl"], " ".join(m.split("-", 1)[-1] for m in sorted(s["pos"])) or "없음", turn_text(s),
            " · 누적 손실 한도로 멈춰 있음" if s["halted"] else self.stop_text())

    def stop_text(self):
        return " · STOP 파일이 있어 새로 사지 않음" if (self.dir / STOP_NAME).exists() else ""

    def peaks_text(self, now, start=False):
        """알림에 붙이는 성적과 표. 탈이 나도 알림과 매매는 그대로 간다. 시작 알림에는 성적이 한 줄 더 있다(아침 글은 텔레그램이 한 번에 받는 길이에 가깝다)."""
        try:
            return record_text(self.dir, start, self.p.get("stop")) + peaks_text(self.dir, now, self.p.get("stop"))
        except Exception as e:
            return "\n📈 꼭대기로 나눈 표를 만들지 못했다(%s)" % type(e).__name__

    # ---------------------------------------------------------------- 하루 · 한도
    def roll_day(self, now):
        day = utc_day(now)
        if day != self.s["day"]:
            self.s["day"], self.s["day_pnl"], self.s["day_entries"] = day, 0.0, 0

    def over_total_cap(self):
        """마지막으로 푼 때(cum_base)부터의 누적 실현 손익이 한도에 닿았나. 한도 0 = 없음."""
        return 0 < self.p["loss_cap_krw"] <= self.s["cum_base"] - self.s["cum_pnl"]

    def over_day_cap(self):
        """그날 실현 손익이 한도에 닿았나. 한도 0 = 없음."""
        return 0 < self.p["daily_loss_cap_krw"] <= -self.s["day_pnl"]

    def unresolved(self):
        return {oid: o for oid, o in self.s["orders"].items() if o["status"] in ("sent", "unknown")}

    def can_buy(self, now, market, quotes):
        """→ (사도 되나, 안 되면 그 까닭). 계좌 조회는 앞의 조건을 다 넘은 뒤에만 한다."""
        p, s = self.p, self.s
        n_open = len(s["pos"])
        if s["halted"] or self.over_total_cap():
            return False, "halted"
        if self.over_day_cap():
            return False, "day_cap"
        if n_open >= p["max_open"]:
            return False, "max_open"
        if (n_open + 1) * p["order_krw"] > p["budget_krw"]:
            return False, "budget"
        if s["day_entries"] >= p["max_entries_per_day"]:
            return False, "day_entries"
        if self.unresolved():
            return False, "unresolved"
        if (self.dir / STOP_NAME).exists():
            return False, "stop_file"
        pids = self.bot_pids()
        if pids:
            self.alert("bot", "bot.py 가 돌고 있어(pid %s) 사지 않는다 — 시범이 산 코인을 봇이 넘겨받아 판다. 끄려면: sudo systemctl stop upbit-bot" % pids, now)
            return False, "bot_running"
        if market in BLIND_MARKETS and BLIND_FROM <= now < BLIND_UNTIL and not p.get("blind_ok"):
            return False, "blind"
        q = quotes.get(market)
        if not q:
            return False, "no_quote"
        bb, ba = q[0], q[1]
        if not (0 < bb < ba) or (ba - bb) / ((ba + bb) / 2.0) > self.max_spread:
            return False, "spread"
        try:
            krw, _ = self.ex.account("KRW")
            cbal, clock = self.ex.account(market.split("-", 1)[1])
        except Exception as exc:
            self.alert("account", "계좌를 못 읽음(%s) — 사지 않는다" % type(exc).__name__, now)
            return False, "account_error"
        if (cbal + clock) * ba >= DUST_KRW:
            return False, "holds_coin"
        if krw < p["order_krw"] * (1 + hx.FEE) + 10:
            self.alert("krw", "원화가 모자라 사지 않는다(필요 %.0f원)" % (p["order_krw"] * (1 + hx.FEE)), now)
            return False, "krw"
        if (self.dir / STOP_NAME).exists():                             # 계좌를 읽는 사이에 STOP 을 만들었으면 보내지 않는다
            return False, "stop_file"
        return True, ""

    # ---------------------------------------------------------------- 주문
    def new_id(self, now, market, side):
        self.s["seq"] += 1
        return "obp-%s-%s-%s-%d" % (time.strftime("%y%m%d%H%M%S", time.gmtime(now)), market.split("-", 1)[-1], "b" if side == "bid" else "s", self.s["seq"])

    def send(self, now, market, side, krw=None, volume=None, info=None):
        """주문 하나: 번호를 적고 저장 → 보냄(한 번) → 체결 확인. → 반영한 체결 dict 또는 None(체결 없음 · 거절 · 결과 모름)."""
        oid = self.new_id(now, market, side)
        rec = {"m": market, "side": side, "t": now, "status": "sent", "krw": krw, "volume": volume, "misses": [], "info": info or {}}
        self.s["orders"][oid] = rec
        self.s["day_entries"] += side == "bid"
        if not self.keep(now) and side == "bid":                        # 보내기 전에 적는다. 못 적었으면 사지 않는다(꺼졌다 켜지면 산 것을 모른다)
            del self.s["orders"][oid]
            self.s["day_entries"] -= 1
            return None
        t_place = time.time()
        try:
            if side == "bid":
                self.ex.place(market, "bid", oid, krw=krw)
            else:
                self.ex.place(market, "ask", oid, volume=volume)
        except Exception as exc:                                       # 시간 초과 등은 들어갔는지 모른다 → 조회로 확인, 다시 보내지 않는다
            code = getattr(exc, "code", None) or 0
            if isinstance(exc, hx.H3Error) and 400 <= code < 500:
                rec["status"], rec["error"] = "rejected", str(exc)[:200]
                self.log({"ev": "rejected", "m": market, "side": side, "t": now, "id": oid, "error": rec["error"]})
                self.backoff(market, side, now)
                self.keep(now)
                self.alert("rejected_%s_%s" % (market, side), "%s %s 주문을 거래소가 거절: %s" % (market, side, rec["error"][:120]), now, gap=600)
                return None
            rec["status"], rec["error"] = "unknown", type(exc).__name__
            self.keep(now)
            self.alert("unknown", "%s %s 주문 결과 모름(%s) — 조회로 확인한다. 그동안 새로 사지 않는다" % (market, side, type(exc).__name__), now, gap=0)
            return None
        return self.confirm(oid, now, t_place)

    def backoff(self, market, side, now):
        """매도가 거절 · 체결 0 이면 SELL_RETRY_SEC 뒤에 다시 판다(읽기마다 다시 보내지 않게)."""
        pos = self.s["pos"].get(market)
        if side == "ask" and pos is not None:
            pos["retry_after"] = now + SELL_RETRY_SEC

    def confirm(self, oid, now, t_place=None):
        rec = self.s["orders"][oid]
        order = None
        for i in range(CONFIRM_TRIES):
            try:
                order = self.ex.order(oid)
            except Exception:
                order = None
            if order is not None and order.get("state") in ("done", "cancel"):
                break
            if i < CONFIRM_TRIES - 1:
                self.sleep(CONFIRM_GAP)
        if order is None or order.get("state") not in ("done", "cancel"):
            rec["status"] = "unknown"
            self.keep(now)
            self.alert("unknown", "%s %s 주문 %s 가 아직 끝나지 않았다 — 다음 읽기에 다시 조회한다" % (rec["m"], rec["side"], oid), now, gap=0)
            return None
        return self.finish(oid, order, now, t_place)

    def finish(self, oid, order, now, t_place=None, late=False):
        rec = self.s["orders"][oid]
        try:
            fill = hx.parse_fill(order)
        except hx.H3Error as exc:                                       # 끝났다는데 체결 내역이 아직 덜 붙었다 → 다음에 다시
            rec["status"] = "unknown"
            self.keep(now)
            self.alert("partial_trades", str(exc)[:160], now)
            return None
        rec["status"], rec["uuid"] = "done", fill["uuid"]
        rec["fill"] = {k: fill[k] for k in ("volume", "funds", "fee", "avg")}
        if t_place is not None:
            rec["latency_sec"] = round(time.time() - t_place, 3)
        if fill["volume"] <= 0:
            self.log({"ev": "no_fill", "m": rec["m"], "side": rec["side"], "t": now, "id": oid, "state": fill["state"]})
            self.backoff(rec["m"], rec["side"], now)
            self.keep(now)
            return None
        self.apply(oid, rec, fill, now, late)
        self.keep(now)
        return fill

    def apply(self, oid, rec, fill, now, late=False):
        m, info = rec["m"], rec["info"]
        vol, funds, fee = fill["volume"], fill["funds"], fill["fee"]
        if rec["side"] == "bid":
            pos = self.s["pos"].get(m)
            if pos:                                                     # 있으면 안 되지만(같은 종목은 하나), 체결은 잃지 않는다
                pos["qty"] += vol
                pos["cost"] += funds + fee
                pos["entry"] = (pos["cost"]) / pos["qty"]
            else:
                self.s["pos"][m] = {"qty": vol, "cost": funds + fee, "entry": funds / vol, "t_in": rec["t"], "buy_id": oid,
                                    "x": info.get("x"), "sig": info.get("sig"), "ver": info.get("ver", self.ver)}
            self.s["n_buys"] += 1
            ba = info.get("ba")
            self.log({"ev": "buy", "m": m, "t": now, "id": oid, "late": late, "qty": vol, "funds": round(funds, 4), "fee": round(fee, 4),
                      "avg": funds / vol, "bb": info.get("bb"), "ba": ba, "slip_pct": round(100 * (funds / vol / ba - 1), 4) if ba else None,
                      "latency_sec": rec.get("latency_sec"), "sig": info.get("sig"), "ver": info.get("ver", self.ver)})
            self.keep(now)                                              # 알림(길면 십여 초)보다 먼저: 그 사이에 꺼지면 같은 체결을 장부에 두 번 적는다
            self.notify("🟢 [시범] %s 매수 %.0f원 (평균 %s, 수수료 %.1f원)%s" % (m, funds, ("%.8g" % (funds / vol)), fee, " — 늦게 확인한 체결" if late else ""))
            return
        pos = self.s["pos"].get(m)
        if not pos:
            self.log({"ev": "sell_without_position", "m": m, "t": now, "id": oid, "qty": vol, "funds": funds})
            self.alert("orphan_sell", "%s 매도 체결이 있는데 장부에 포지션이 없다 — 확인 필요" % m, now, gap=0)
            return
        frac = min(1.0, vol / pos["qty"]) if pos["qty"] > 0 else 1.0
        cost_part = pos["cost"] * frac
        pnl = (funds - fee) - cost_part
        pos["qty"] = max(0.0, pos["qty"] - vol)
        pos["cost"] = max(0.0, pos["cost"] - cost_part)
        done = frac >= 1.0 - 1e-9 or pos["qty"] * (funds / vol) < 1.0
        if done:
            del self.s["pos"][m]
        self.s["cum_pnl"] += pnl
        self.s["day_pnl"] += pnl
        self.s["n_sells"] += 1
        bb, top = info.get("bb"), pos.get("top")
        self.log({"ev": "sell", "m": m, "t": now, "id": oid, "late": late, "why": info.get("why"), "qty": vol, "funds": round(funds, 4), "fee": round(fee, 4),
                  "avg": funds / vol, "bb": bb, "top": top, "slip_pct": round(100 * (funds / vol / bb - 1), 4) if bb else None, "pnl_krw": round(pnl, 2),
                  "pnl_pct": round(100 * pnl / cost_part, 4) if cost_part > 0 else None, "hold_sec": round(now - pos["t_in"], 1), "closed": done,
                  "latency_sec": rec.get("latency_sec"), "stop": (pos.get("x") or self.p).get("stop"), "ver": pos.get("ver", self.ver)})
        if info.get("why") == "turn" or pos.get("hit"):
            x = pos.get("x") or self.p
            self.s["ghosts"][oid] = {"m": m, "entry": pos["entry"], "t_in": pos["t_in"], "x": {k: x[k] for k in ("target", "stop", "hold_sec")},
                                     "qty": vol, "cost": cost_part, "pnl": pnl, "hit": pos.get("hit"), "why": info.get("why"), "ver": pos.get("ver", self.ver)}
        day_over = self.over_day_cap() and self.s["day_halted"] != self.s["day"]
        if day_over:
            self.s["day_halted"] = self.s["day"]
            self.log({"ev": "day_halt", "t": now, "day": self.s["day"], "day_pnl": round(self.s["day_pnl"], 2)})
        all_over = not self.s["halted"] and self.over_total_cap()
        if all_over:
            self.s["halted"] = True
            self.log({"ev": "halt", "t": now, "cum_pnl": round(self.s["cum_pnl"], 2)})
        self.keep(now)                                                  # 여기까지 적은 뒤에 알린다(위와 같은 까닭)
        peak = " · 꼭대기였으면 %+.2f%%" % (100 * (vol * top * (1 - hx.FEE) / cost_part - 1)) if top and bb and top > bb and cost_part > 0 else ""
        slid = " · 팔기로 한 때의 값이면 %+.2f%%" % (100 * (vol * bb * (1 - hx.FEE) / cost_part - 1)) if bb and cost_part > 0 and abs(funds / vol / bb - 1) > 1e-6 else ""      # 팔리는 사이 밀린 몫
        self.notify("%s [시범] %s 매도(%s)%s %+.0f원 (수수료 뺀 값%s)\n%s누적 %+.0f원" % (
            "🔵" if pnl >= 0 else "🔴", m, WHY.get(info.get("why"), info.get("why")), " %+.2f%%" % (100 * pnl / cost_part) if cost_part > 0 else "", pnl,
            peak + slid, tally_text(self.dir, self.p.get("stop")), self.s["cum_pnl"]))
        if not done:
            self.alert("partial_sell", "%s 일부만 팔렸다 — 남은 %.8g 는 다음 읽기에 다시 판다" % (m, pos["qty"]), now, gap=0)
        if day_over:
            self.alert("day_halt", "그날 손실 한도(−%d원)에 닿아 새로 사지 않는다. 그날 %+.0f원. 다음 아침 9시(KST)부터 다시 산다" % (self.p["daily_loss_cap_krw"], self.s["day_pnl"]), now, gap=0)
        if all_over:
            self.alert("halt", "누적 손실 한도(−%d원)에 닿아 멈췄다. 누적 %+.0f원. 다시 하려면 --reset-halt" % (self.p["loss_cap_krw"], self.s["cum_pnl"]), now, gap=0)

    # ---------------------------------------------------------------- 결과 모르는 주문
    def account_agrees(self, rec, quotes):
        """'없음' 이 확인된 주문을 '들어가지 않음' 으로 볼 수 있게 계좌가 맞는가."""
        m = rec["m"]
        cbal, clock = self.ex.account(m.split("-", 1)[1])
        held = cbal + clock
        if rec["side"] == "bid":
            q = quotes.get(m)
            px = q[1] if q else (rec["info"].get("ba") or 0)
            pos = self.s["pos"].get(m)
            return (held - (pos["qty"] if pos else 0.0)) * px < DUST_KRW
        pos = self.s["pos"].get(m)
        return pos is not None and held >= pos["qty"] * 0.999

    def settle(self, now, quotes):
        for oid, rec in sorted(self.unresolved().items(), key=lambda kv: kv[1]["t"]):
            try:
                order = self.ex.order(oid)
            except Exception as exc:
                self.alert("query", "주문 %s 조회 실패(%s) — 다음 읽기에 다시" % (oid, type(exc).__name__), now)
                continue
            if order is None:
                if not rec["misses"] or now - rec["misses"][-1] >= MISS_GAP_SEC:
                    rec["misses"].append(now)
                if confirmed_absent(rec, now):
                    try:
                        ok = self.account_agrees(rec, quotes)
                    except Exception as exc:
                        self.alert("account", "계좌를 못 읽음(%s) — 주문 %s 정리를 미룬다" % (type(exc).__name__, oid), now)
                        continue
                    if ok:
                        rec["status"] = "absent"
                        self.log({"ev": "absent", "m": rec["m"], "side": rec["side"], "t": now, "id": oid, "misses": len(rec["misses"])})
                    else:
                        self.alert("absent_mismatch_" + oid, "주문 %s 가 거래소에 없는데 계좌가 장부와 안 맞는다 — 사람이 확인해야 한다(새로 사지 않는다)" % oid, now)
                continue
            if order.get("state") not in ("done", "cancel"):
                continue
            self.finish(oid, order, now, late=True)

    # ---------------------------------------------------------------- 나오기 · 들어가기
    def exits(self, now, quotes, strong=()):
        p = self.p
        selling = {o["m"] for o in self.unresolved().values() if o["side"] == "ask"}
        for m in sorted(self.s["pos"]):
            pos = self.s["pos"].get(m)
            if pos is None or m in selling or now < pos.get("retry_after", 0):
                continue
            x = pos.get("x") or p                                           # 살 때의 나오는 규칙(12/22 전의 포지션에는 없다)
            q = quotes.get(m)
            if not q:
                blind = now - pos.setdefault("t_quote", now)
                if blind > NOQUOTE_SEC:
                    self.alert("noquote_" + m, "%s 호가를 %d분째 못 읽는다 — 그동안은 값이 어떻게 움직여도 팔지 못한다. 읽히면 규칙대로 판다" % (m, blind // 60), now)
                continue
            pos["t_quote"] = now
            bb = q[0]
            if bb > pos.get("top", 0.0):
                pos["top"], pos["t_top"] = bb, now
            if x.get("fade_sec") and "hit" not in pos and not pos.get("exiting") and bb >= pos["entry"] * (1 + x["target"]) * (1 - TOL):
                pos["hit"] = [now, bb]                                      # 꺾이면 팔기를 쓰지 않았으면 여기서 팔렸다(견줄 때만 쓴다)
            why = pos.get("exiting") or exit_reason(bb, pos["entry"], now - pos["t_in"], x, pos["top"], now - pos["t_top"], m in strong)
            if why is None:
                continue
            if why != "turn":                                               # 한 번 정하면 다 팔릴 때까지 지킨다. 꺾임만은 이익일 때 파는 것이라, 못 팔았으면 다음 읽기의 값으로 다시 정한다
                pos["exiting"] = why
            try:
                cbal, _ = self.ex.account(m.split("-", 1)[1])
            except Exception as exc:
                self.alert("account", "계좌를 못 읽음(%s) — %s 매도를 다음 읽기로 미룬다" % (type(exc).__name__, m), now)
                continue
            vol = min(pos["qty"], cbal)
            if cbal < pos["qty"] * 0.999:
                self.alert("short_" + m, "%s 계좌의 팔 수 있는 수량 %.8g 가 장부 %.8g 보다 적다 — 있는 만큼 판다" % (m, cbal, pos["qty"]), now)
            if vol * bb < hx.MIN_ORDER_KRW:
                first = not pos.get("stuck")
                pos["stuck"] = True
                self.keep(now)
                self.alert("stuck_" + m, "%s 를 지금 팔 수 없다(%.8g × %s < 5,000원) — 읽기마다 다시 본다. 계속되면 앱에서 정리한 뒤 --forget-live %s" % (
                    m, vol, bb, m), now, gap=0 if first else ALERT_GAP_SEC)
                continue
            pos.pop("stuck", None)
            self.send(now, m, "ask", volume=vol, info={"why": why, "bb": bb, "ba": q[1]})

    def compare(self, now, quotes):
        """꺾여서 판 것을 그대로 들고 있었으면 어땠나 — 원래 규칙으로 팔렸을 때 장부에 한 줄. 끝까지 호가를 못 읽었으면 견주지 않고 잊는다."""
        for oid, g in sorted(self.s["ghosts"].items()):
            q = quotes.get(g["m"])
            t, bb = g.get("hit") or (now, q[0] if q else None)              # 들고 있는 동안 이미 목표에 닿았으면 그때의 값으로
            held = t - g["t_in"]
            why = exit_reason(bb, g["entry"], held, g["x"]) if bb else None
            if why is None and held < g["x"]["hold_sec"] + NOQUOTE_SEC:
                continue
            del self.s["ghosts"][oid]
            if why is None:
                continue
            pnl, f = g["qty"] * bb * (1 - hx.FEE) - g["cost"], self.s["turn"]
            if "hit" in g:                                                  # 없으면 12/26 밤까지의 규칙(식음)으로 판 것이다 — 장부에만 적고 합에는 넣지 않는다
                f["n"], f["real"], f["held"] = f["n"] + 1, f["real"] + g["pnl"], f["held"] + pnl
            self.log({"ev": "if_held", "m": g["m"], "t": now, "id": oid, "why": why, "pnl_krw": round(pnl, 2), "real_krw": round(g["pnl"], 2), "hold_sec": round(held, 1),
                      "sold": g.get("why", "fade"), "ver": g.get("ver", "")})   # sold = 실제로 나온 까닭, ver = 살 때의 설정(12/26 밤 전에 판 것에는 적혀 있지 않다)

    def entries(self, now, quotes, cands):
        if not cands:
            return
        for m, sc in cands:
            ok, why = self.can_buy(now, m, quotes)
            if not ok:
                self.s["skips"][why] = self.s["skips"].get(why, 0) + 1
                if why in GLOBAL_SKIPS:
                    break
                continue
            bb, ba = quotes[m][0], quotes[m][1]
            sig = {k: round(float(sc[k]), 4) for k in ("score", "r_bid", "r_ask", "r_share", "m15", "h4", "btc24") if k in sc}
            self.send(now, m, "bid", krw=self.p["order_krw"], info={
                "sig": sig, "bb": bb, "ba": ba, "ver": self.ver, "x": {k: self.p[k] for k in ("target", "stop", "hold_sec") + (("fade_sec", "fade_min", "fade_gap") if self.p.get("fade_sec") else ())}})

    def step(self, now, quotes, cands, strong=()):
        """strong = 사는 신호가 켜져 있는 종목들(힘이 붙어 있다 — 꺾이면 팔기에만 쓴다)."""
        self.roll_day(now)
        try:
            self.settle(now, quotes)
        except Exception as exc:                                        # 한 주문의 확인이 탈 나도 다른 것을 파는 일은 한다(그 주문이 남아 있는 동안은 사지 않는다)
            self.alert("settle", "앞 주문을 확인하는 중 오류(%s) — 그동안 새로 사지 않는다. 다른 들고 있는 것은 판다" % type(exc).__name__, now)
        self.exits(now, quotes, strong)
        self.compare(now, quotes)
        if cands is not None:
            self.entries(now, quotes, cands)
        self.keep(now)

    def startup(self, now, note=""):
        """다시 띄웠을 때: 결과 모르는 주문부터 조회하고, 열린 포지션 수량을 계좌와 대조한다(고치지 않고 알린다). note = 시작 알림 끝에 붙일 글."""
        self.roll_day(now)
        self.settle(now, {})
        for m, pos in sorted(self.s["pos"].items()):
            try:
                cbal, clock = self.ex.account(m.split("-", 1)[1])
            except Exception as exc:
                self.alert("account", "계좌를 못 읽음(%s) — 대조를 다음으로 미룬다" % type(exc).__name__, now)
                break
            if cbal + clock < pos["qty"] * 0.999:
                self.alert("reconcile_" + m, "%s 장부 %.8g 인데 계좌에 %.8g 뿐이다 — 밖에서 팔렸는지 확인" % (m, pos["qty"], cbal + clock), now, gap=0)
        self.keep(now)
        caps = " · ".join(text % self.p[k] for k, text in (("daily_loss_cap_krw", "그날 −%d원 멈춤"), ("loss_cap_krw", "누적 −%d원 멈춤")) if self.p[k]) or "손실 한도 없음"
        self.notify("▶️ [시범] 실주문 시작 · 한 번 %d원 · 동시 %d · 하루 %d번 · %s · 누적 %+.0f원 · 열린 것 %d · 손절 −%g%%%s%s%s%s" % (
            self.p["order_krw"], self.p["max_open"], self.p["max_entries_per_day"], caps,
            self.s["cum_pnl"], len(self.s["pos"]), 100 * self.p["stop"], " · 꼭대기에서 %g%% 꺾이면 판다" % (100 * self.p["fade_gap"]) if self.p.get("fade_sec") else "", note, self.stop_text(), self.peaks_text(now, True)))


def turn_text(s):
    """꼭대기를 따라간 것(꺾여서 판 것 + 목표를 지나 따라가다 손절 · 시간으로 나온 것)과, 예전 규칙이면 어땠을지의 합. 아직 없으면 빈 글."""
    f = s["turn"]
    return " · 지금까지 꼭대기를 따라간 것 %d번 %+.0f원(예전처럼 목표나 손절에 팔았으면 %+.0f원)" % (f["n"], f["real"], f["held"]) if f["n"] else ""


# ---------------------------------------------------------------- 만들기 · 사람이 쓰는 것
def in_parts(send):
    """긴 알림은 나눠 보낸다: TG_MOST 를 넘으면 텔레그램이 통째로 받지 않는다(아침 글이 그만큼 길 수 있다). 되도록 ▶ 로 시작하는 줄 앞에서, 아니면 줄이 끝나는 데서 끊는다. → 다 전해졌나."""
    def say(text):
        done = True
        while text:
            cut = len(text) if len(text) <= TG_MOST else next((at for at in (text.rfind(mark, 1, TG_MOST) for mark in ("\n▶", "\n")) if at > 0), TG_MOST)
            done = send(text[:cut]) and done
            text = text[cut:].lstrip("\n")
        return done
    return say


def make_trader(params, state_dir, version="", environ=None, exchange=None, bot_pids=None, sleep=time.sleep):
    """→ (LiveTrader, "") 또는 (None, 까닭). 키는 환경변수 → OB_PILOT_ENV_FILE 순으로 찾는다. 값은 찍지 않는다."""
    bad = over_limits(params)
    if bad:
        return None, "실주문 최대를 넘는 설정: %s (1회 1만 원 · 동시 3 · 시험 자금 10만 원 · 하루 200번까지)" % ", ".join(bad)
    env = dict(os.environ if environ is None else environ)
    hx.load_env_file(env.get("OB_PILOT_ENV_FILE") or "/home/ubuntu/bot/.env", env)
    if exchange is None:
        access = env.get("OB_PILOT_ACCESS_KEY") or env.get("UPBIT_ACCESS_KEY") or ""
        secret = env.get("OB_PILOT_SECRET_KEY") or env.get("UPBIT_SECRET_KEY") or ""
        if not (access and secret):
            return None, "업비트 API 키가 없다(OB_PILOT_ACCESS_KEY · OB_PILOT_SECRET_KEY, 또는 봇 .env 의 UPBIT_ACCESS_KEY · UPBIT_SECRET_KEY)"
        exchange = hx.Upbit(access, secret)
    token, chats = hx.telegram_settings(env)
    return LiveTrader(params, exchange, state_dir, load_state(state_dir), notify=in_parts(hx.telegram_to(token, chats)), bot_pids=bot_pids,
                      sleep=sleep, version=version), ""


def save_state_file(state_dir, st):
    LiveTrader({}, None, state_dir, st).save()


def _append(state_dir, row):
    with open(Path(state_dir) / LEDGER_NAME, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def reset_halt(state_dir, now=None):
    """멈춤을 풀고 누적 한도를 지금부터 새로 센다. 전체 누적 손익은 그대로 둔다. → 전체 누적 손익."""
    st = load_state(state_dir)
    st["halted"], st["cum_base"] = False, st["cum_pnl"]
    save_state_file(state_dir, st)
    _append(state_dir, {"ev": "reset_halt", "t": now or time.time(), "cum_pnl": round(st["cum_pnl"], 2)})
    return st["cum_pnl"]


def forget(state_dir, market, got, now=None):
    """사람이 앱에서 정리한 포지션을 장부에서 뺀다(주문은 내지 않는다). → 장부 줄(dict) 또는 None(그 종목이 장부에 없음).
    got = 앱에서 팔아 받은 원화(모르면 0): 손익(got − cost)을 적는 날(UTC) · 누적에 더한다.
    got 이 0 이상의 수가 아니거나, 그 종목에 결과 모르는 주문이 있거나, 팔 수 있는 것(stuck 도 아니고 거래소에 없던 주문도 없음)이면 ValueError — 아무것도 바꾸지 않는다."""
    now = now or time.time()
    if got is None or not (math.isfinite(got) and got >= 0):
        raise ValueError("--got 에 앱에서 팔아 받은 원화를 0 이상의 수로 적어야 한다(모르면 0)")
    st = load_state(state_dir)
    tr = LiveTrader({}, None, state_dir, st)
    if market not in st["pos"]:
        return None
    mine = [o for o in tr.unresolved().values() if o["m"] == market]
    if any(not confirmed_absent(o, now) for o in mine):
        raise ValueError("%s 에 결과 모르는 주문이 있다 — 시범을 켜 두면 조회로 정리된다. 그 뒤에 다시" % market)
    if not (st["pos"][market].get("stuck") or mine):
        raise ValueError("%s 는 '팔 수 없다' 고 알린 것이 아니다 — 시범이 규칙대로 판다. 앱에서 이미 팔았으면 그 알림이 온 뒤에 다시" % market)
    for o in mine:
        o["status"] = "absent"
    tr.roll_day(now)                                                    # 날이 바뀐 뒤에 적으면 오늘 손익으로 센다(그날 한도가 걸리게)
    pos = st["pos"].pop(market)
    pnl = float(got) - pos["cost"]
    st["cum_pnl"] += pnl
    st["day_pnl"] += pnl
    row = {"ev": "forget", "m": market, "t": now, "buy_id": pos.get("buy_id"), "qty": pos["qty"], "cost": pos["cost"], "got": float(got), "pnl_krw": round(pnl, 2)}
    tr.save()
    _append(state_dir, row)
    return row


def finished(state_dir):
    """실주문 장부에서 끝난 매매를 하나씩 → (마지막 매도 줄, 손익, 넣은 돈). 나눠 팔린 것은 다 팔렸을 때 한 건으로 센다. 사람이 앱에서 정리한 것(forget)은 세지 않는다."""
    part, path = {}, Path(state_dir) / LEDGER_NAME
    if not path.exists():
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                e = json.loads(line)
                if e.get("ev") == "forget":
                    part.pop(e["m"], None)
                if e.get("ev") != "sell":
                    continue
                pnl, cost = part.pop(e["m"], (0.0, 0.0))
                pnl, cost = pnl + e["pnl_krw"], cost + e["funds"] - e["fee"] - e["pnl_krw"]
            except (ValueError, KeyError, TypeError, AttributeError):           # 쓰다 만 줄
                continue
            if not e.get("closed", True):
                part[e["m"]] = (pnl, cost)
            elif cost > 0:
                yield e, pnl, cost


def tally(state_dir, stop=None):
    """→ (건수, 이긴 건수, 한 건 수익률의 평균 %, 이긴 것들의 평균 %, 진 것들의 평균 %). 수수료를 뺀 값이고, 0 은 진 것으로 센다. 없는 것의 평균은 0. stop 을 주면 그 손절 폭으로 산 것만."""
    got = [100 * pnl / cost for e, pnl, cost in finished(state_dir) if stop is None or e.get("stop") == stop]
    up, dn = [x for x in got if x > 0], [x for x in got if x <= 0]
    return (len(got), len(up)) + tuple(sum(xs) / len(xs) if xs else 0.0 for xs in (got, up, dn))


def odds(got):
    """끝난 차례로 [(수익률 %, 손익 원)] → 이긴 비율, 이길 때와 질 때의 평균, 본전이 되려면 얼마나 이겨야 하나, 번 것과 잃은 것의 합, 가장 깊은 낙폭(제3세션 12/28: 자주 이겨도 질 때 크게 지면 남지 않는다)."""
    up, dn, now, high, deep = [x for x in got if x[0] > 0], [x for x in got if x[0] <= 0], 0.0, 0.0, 0.0
    for _x, pnl in got:
        now += pnl
        high = max(high, now)
        deep = max(deep, high - now)
    win, loss = (abs(sum(x for x, _p in xs) / len(xs)) if xs else 0.0 for xs in (up, dn))
    out = ["이김 %.0f%%" % (100.0 * len(up) / len(got)) + ("(본전은 %.0f%%부터)" % (100.0 * loss / (win + loss)) if win and loss else "")]
    out += (["이길 때 %+.2f%%" % win] if up else []) + (["질 때 %+.2f%%" % (0.0 - loss)] if dn else []) + (["손익비 %.2f" % (win / loss)] if win and loss else [])
    return " · ".join(out + ["번 것 %+.0f원" % sum(p for _x, p in up), "잃은 것 %+.0f원" % sum(p for _x, p in dn), "가장 깊은 낙폭 %.0f원" % (0.0 - deep)])


def record_text(state_dir, start=True, stop=None):
    """끝난 매매 모두의 성적. start 면 그 가운데 꺾이면 팔기부터의 것(장부에 꼭대기가 적힌 것)도 한 줄 더. stop = 지금의 손절 폭: 그 폭으로 산 것만의 성적도 한 줄(그 폭으로 바꾼 뒤 덜 잃는지 보게). 없으면 빈 글."""
    got = [(100 * pnl / cost, pnl, e.get("top"), e.get("stop")) for e, pnl, cost in finished(state_dir)]
    new, same = [x for x in got if x[2]], [x for x in got if x[3] == stop]
    parts = [("📊 실제로 끝난", got)] + ([("· 그 가운데 꺾이면 팔기부터", new)] if start and len(new) < len(got) else []) + ([("· 그 가운데 손절 −%g%%로 산" % (100 * stop), same)] if stop and len(same) < len(got) else [])
    return "".join("\n%s %d건: %s" % (name, len(xs), odds([x[:2] for x in xs])) for name, xs in parts if xs)


def peaks_text(state_dir, now, stop=None):
    """끝난 매매를 산 뒤의 꼭대기로 나눈 글(제3세션 12/28: 올라가 본 적이 있는 것과 처음부터 내린 것을 나눠 본다). 장부에 꼭대기(top)가 적힌 것 — 꺾이면 팔기부터 — 만 센다.
    기존 10종목의 급락 연구 검증 구간인 것은 그 구간이 끝날 때까지 빼고, 몇 건인지만 적는다. 셀 것이 없으면 빈 글.
    stop = 지금의 손절 폭: 본전에도 못 간 것의 비율을 그 폭으로 산 것과 그 앞의 것으로 나눠 한 줄 더(제3세션 12/29). 손절이 좁으면 본전에 닿기 전에 잘려
    사는 것이 그대로여도 는다(가짜 시장 넷을 합쳐 −2% 때 7% → −1% 때 31%). 사는 쪽이 나아졌는지는 이 비율이 아니라, 파는 법과 상관없이 재는 4시간의 기록(ob_paths)으로 본다."""
    got, hidden, never = [[] for _ in PEAK_NAMES], 0, {}
    for e, pnl, cost in finished(state_dir):
        if not e.get("top"):
            continue
        if e["m"] in BLIND_MARKETS and BLIND_FROM <= e["t"] - e["hold_sec"] < BLIND_UNTIL and now < BLIND_UNTIL:
            hidden += 1
            continue
        peak = 100 * (e["qty"] * e["top"] * (1 - hx.FEE) / (e["funds"] - e["fee"] - e["pnl_krw"]) - 1)
        k = bisect.bisect_right(PEAKS, peak + 0.0025)
        got[k].append((100 * pnl / cost, pnl, e.get("why") == "stop"))
        never.setdefault(e.get("stop") == stop, []).append(k == 0)
    out = []
    for name, xs in zip(PEAK_NAMES, got):
        if xs:
            cut = [pnl for _x, pnl, stopped in xs if stopped]
            out.append("\n· %s: %d건 · 평균 %+.2f%% · %+.0f원%s" % (name, len(xs), sum(x for x, _p, _s in xs) / len(xs), sum(p for _x, p, _s in xs),
                                                            " (손절 %d건 %+.0f원)" % (len(cut), sum(cut)) if cut else ""))
    if stop and len(never) == 2:
        out.append("\n· 본전에도 못 간 비율: 손절 −%g%%로 산 것 %s · 그 앞의 것 %s (손절이 좁으면 저절로 는다)" % ((100 * stop,) + tuple("%.0f%%(%d/%d)" % (100.0 * sum(never[x]) / len(never[x]), sum(never[x]), len(never[x])) for x in (True, False))))
    return "\n📈 산 뒤 꼭대기에서 팔았으면 얼마였나로 나눈 것(꺾이면 팔기부터 %d건%s) → 실제로 끝난 값%s" % (
        sum(map(len, got)), " · 1/14 까지 빼 둔 것 %d" % hidden if hidden else "", "".join(out)) if out or hidden else ""


def tally_text(state_dir, stop=None):
    """매도 알림에 붙이는 지금까지의 성적. 장부를 못 읽으면 빈 글 — 알림이 파는 일을 막지 않는다.
    stop = 지금의 손절 폭: 그 폭으로 산 것만의 성적을 앞에 한 줄 더(제3세션 12/29: 앞의 227건과 섞으면 바꾼 뒤 나아졌는지 알 수 없다). 모두 그 폭이거나 하나도 없으면 적지 않는다."""
    try:
        every, same = tally(state_dir), tally(state_dir, stop) if stop else (0,)
    except (OSError, ValueError):
        return ""
    said = lambda n, won, avg, win, loss: "%d건 중 %d건 이김(%.0f%%) · 평균 %+.2f%%%s" % (n, won, 100.0 * won / n, avg, "(이길 때 %+.2f · 질 때 %+.2f)" % (win, loss) if 0 < won < n else "")      # noqa: E731
    return ("손절 −%g%%로 산 것 %s\n" % (100 * stop, said(*same)) if 0 < same[0] < every[0] else "") + "지금까지 %s · " % said(*every) if every[0] else ""


def summary(state_dir):
    """실주문 장부 → 요약 글. 실주문 상태가 없으면 빈 글."""
    path = Path(state_dir) / STATE_NAME
    if not path.exists():
        return ""
    st = load_state(state_dir)
    buys, sells = [], []
    led = Path(state_dir) / LEDGER_NAME
    if led.exists():
        with open(led, encoding="utf-8") as f:
            for line in f:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                (buys if e.get("ev") == "buy" else sells if e.get("ev") == "sell" else []).append(e)
    out = ["[ob_live 실주문] 누적 %+.0f원 · 그날(%s) %+.0f원 · 누적 한도로 멈춤 %s · STOP 파일 %s · 열린 것 %d · 결과 모르는 주문 %d · 산 것 %d · 판 것 %d" % (
        st["cum_pnl"], st["day"] or "-", st["day_pnl"], "예" if st["halted"] else "아니오", "있음(새로 사지 않음)" if (Path(state_dir) / STOP_NAME).exists() else "없음", len(st["pos"]),
        sum(1 for o in st["orders"].values() if o["status"] in ("sent", "unknown")), st["n_buys"], st["n_sells"])]
    if buys:
        sl = [b["slip_pct"] for b in buys if b.get("slip_pct") is not None]
        la = [b["latency_sec"] for b in buys if b.get("latency_sec") is not None]
        out.append("  매수 미끄러짐(신호 때 매도 1호가 대비) 평균 %+.3f%% · 체결까지 평균 %.2f초" % (sum(sl) / len(sl) if sl else 0.0, sum(la) / len(la) if la else 0.0))
    if sells:
        n, won, avg, win, loss = tally(state_dir)
        out.append("  매도 %d번: 끝난 %d건 중 %d건 이김 · 평균 %+.3f%% · 이길 때 %+.3f%% · 질 때 %+.3f%% · 합 %+.0f원 · %s%s" % (
            len(sells), n, won, avg, win, loss, sum(e.get("pnl_krw") or 0 for e in sells),
            " / ".join("%s %d" % (nm, sum(1 for e in sells if e.get("why") == k)) for k, nm in WHY.items()), turn_text(st)))
    if st["skips"]:
        out.append("  안 산 까닭(분 단위 신호 수): " + ", ".join("%s %d" % kv for kv in sorted(st["skips"].items(), key=lambda kv: -kv[1])))
    return "\n".join(out)
