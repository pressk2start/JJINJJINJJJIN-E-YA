# -*- coding: utf-8 -*-
"""실매매 탐지기 — 가상 매매로는 안 보이는 것을 실주문마다 적는다 (사용자 12/23: "실매매에서 가상으로는 보기힘든부분들을 최대한 체크").

주문을 내지 않는다: 키를 읽지 않고, 공개 시세(호가 · 체결)와 ob_live 의 상태 · 장부 파일을 읽기만 한다. 이것이 죽어도 매매는 그대로다.

산 것마다(산 뒤 ~ 판 뒤 2분) 적는 것
  사기   신호 때 값 → 보낸 순간의 값(그 사이 달아난 것) → 실제 체결가(밀린 것), 보내고 체결까지의 시간, 1호가에 있던 금액, 산 뒤 1 · 5 · 30 · 60초의 값
  들고   1초마다의 호가. 목표 · 손절에 닿은 순간과 실제로 판 순간의 차이, 5초 읽기가 놓친 목표, 꺾여서 판 것은 꼭대기에서 판 값까지
  팔기   판단 때 값 → 보낸 순간의 값 → 실제 체결가
  만약   산 뒤 목표 값에 지정가 매도를 걸어 뒀다면 / 매수 1호가에 걸어 60초를 기다렸다면 — 그 값을 '지나간' 체결이 있을 때만 됐다고 본다(줄 맨 뒤)
         파는 법은 그대로 두고 5초 대신 1초마다 봤다면(quick) — 같은 산 값에서, 둘 다 판단한 때의 매수 1호가로 잰다. 견줄 것을 모으기만 한다(제3세션 12/27)
         손절 폭을 바꿨을 때도 저마다(stops, 제3세션 12/28 "1초와 5초 호가 감시 차이를 비교한다"): 폭이 좁을수록 5초 사이에 지나쳐 버리는 몫이 큰가
  가상   같은 신호의 그림자 장부(taker) 손익과의 차이

4시간 동안 따라간 것마다(ob_paths.py — 산 것과 사지 못한 신호) 적는 것
  체결   그 앞 30분부터 4시간 뒤까지의 체결을 5초마다 [칸, 산 쪽 금액, 판 쪽 금액, 건수 둘, 가장 큰 것 둘] 로. 호가만으로는 누가 급하게 샀고 팔았는지 모른다.
         업비트가 지난 체결을 며칠만 주므로 끝나면 곧 받아 둔다(사용자 12/27 "나중에 충분히 검토가 가능하게 다방면으로")
  까닭   체결을 다 받으면 곧바로, 떨어진 까닭까지 보고 손절했으면 얼마였을지를 셈해 둔다(ob_cause.py, 제3세션 12/30). 아침 글에 붙일 줄은 09:00 의 10분 앞에 적어 둔다.
         호가를 읽는 사이사이에 조금씩 나눠 한다(chore)
  흐름   까닭에 이어, 흐름(체결 · 호가)이 꺾이고 돌아서는 것을 보고 사고팔았으면 얼마였을지도 셈해 둔다(ob_tide.py, 제3세션 12/31). 켤 때 이미 모아 둔 체결 가운데 아직 셈하지 않은 것(그 판이 오르기 앞에 산 것)도
         할 일이 없는 틈에 1초에 0.05초씩만 셈한다(older) — 서버는 CPU 를 조금씩 모아 두었다 쓰는 가장 작은 것이라 몰아서 하지 않는다
  맨 앞  흐름에 이어, 살 때 이미 힘이 빠지고 있었나(사도 덜 오르고 1호가 매수 잔량도 줄던 때인가)를 적는다(ob_front.py, 사용자 1/2). 1/1 09:00 부터의 신호이고, 이미 모아 둔 것은 위와 같이 천천히

파일(OB_PROBE_DIR): probe.jsonl(한 매매 한 줄), raw/<날짜>/<주문번호>.json.gz(호가 · 체결 원본, 30일치), flow/<날짜>/<번호>.json.gz(위의 체결, 90일치), cause.jsonl · tide.jsonl · front.jsonl(위의 까닭 · 흐름 · 맨 앞), cause.txt(셋의 아침 글)
  python3 ob_probe.py            탐지(서비스 ob-probe)
  python3 ob_probe.py --report   모은 것의 요약
종목의 방향이나 신호의 좋고 나쁨은 여기서 따지지 않는다. 집행 비용만 잰다.
"""
import argparse
import gzip
import json
import math
import os
import queue
import shutil
import signal
import sys
import threading
import time
import urllib.error
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ob_cause as oc  # noqa: E402  (떨어진 까닭까지 보고 손절했으면. 셈만 한다)
import ob_front as fr  # noqa: E402  (살 때 이미 힘이 빠지고 있었나. 셈만 한다)
import ob_paths as op  # noqa: E402  (다르게 팔았으면 얼마였을지를 내는 셈. 읽기만 한다)
import ob_pilot as ob  # noqa: E402  (공개 시세 읽기와 종목 목록만 쓴다)
import ob_tide as ot  # noqa: E402  (흐름을 보고 사고팔았으면. 셈만 한다)

FEE = 0.0005
PRE_SEC, POST_SEC = 60, 120                     # 사기 전 · 판 뒤에 남기는 길이
BOOK_SEC, FAST_SEC, FAST_FOR = 1.0, 0.3, 10     # 호가 읽는 간격, 주문 직후 10초의 간격
DEPTH, THIN_DEPTH = 15, 5                       # 주문 앞뒤 20초는 15단, 나머지는 5단만 남긴다
MAX_PAGES = 40                                  # 체결 500개씩
DAYS_BACK = 2                                   # 체결을 이만큼 앞날까지 받는다(보유는 길어야 몇 시간이라 넉넉하다)
KEEP_DAYS, MIN_FREE_MB = 30, 1000
FLOW_FROM, FLOW_TO, FLOW_BIN = -1800, 14400, 5  # 체결 모으기: 산 때부터 센 초의 처음과 끝, 한 칸의 길이
FLOW_GAP, FLOW_PAGES, FLOW_KEEP = 0.5, 400, 90  # 한 쪽마다 쉬는 초(업비트는 1초에 10번까지 준다), 많아야 몇 쪽, 며칠 두나
TELL_SEC = 600                                  # 아침 글에 붙일 줄은 09:00 의 이만큼(초) 앞에 적어 둔다
LOOK_SEC = 0.8                                  # quick: 앞에 본 것과 이만큼은 떨어진 호가만 쓴다(주문 직후에는 0.3초마다 읽는다)
NEAR_KEEP = 600                                 # 직전 조건에서 벗어난 종목도 이만큼은 더 읽는다
TOL = 1e-9
DONE = ("done", "rejected", "absent")


def pct(a, b):
    return round(100.0 * (a / b - 1.0), 4) if a and b else None


# ---------------------------------------------------------------- 계산(파일 · 네트워크 없음)
def snap_before(snaps, t):
    """받은 시각이 t 이하인 마지막 호가. 3초보다 낡았으면 None."""
    got = None
    for s in snaps:
        if s[0] > t:
            break
        got = s
    return got if got is not None and t - got[0] <= 3.0 else None


def snap_after(snaps, t):
    for s in snaps:
        if s[0] >= t:
            return s if s[0] - t <= 5.0 else None
    return None


def mid(s):
    return (s[2][0][0] + s[2][0][2]) / 2.0 if s else None


def tick_size(snaps):
    """호가 한 칸: 보이는 값들 사이의 가장 작은 간격."""
    gaps = []
    for s in snaps[:5]:
        for i in (0, 2):
            px = [u[i] for u in s[2] if u[i] > 0]
            gaps += [abs(a - b) for a, b in zip(px, px[1:]) if a != b]
    return min(gaps) if gaps else None


def own_fill(ticks, side, qty, t_send):
    """공개 체결에서 우리 주문을 찾는다: 보낸 뒤 3초 안, 같은 쪽, 이어진 체결의 수량 합이 우리 수량과 같은 것. → (첫 ts, 끝 ts, 체결 수) 또는 None."""
    want = "BID" if side == "bid" else "ASK"
    xs = [k for k in ticks if k[3] == want and t_send - 1.0 <= k[0] <= t_send + 3.0]
    for i in range(len(xs)):
        total = 0.0
        for j in range(i, len(xs)):
            total += xs[j][2]
            if abs(total - qty) <= qty * 1e-6:
                return xs[i][0], xs[j][0], j - i + 1
            if total > qty:
                break
    return None


def leg(side, row, order, snaps, ticks):
    """주문 하나의 집행: 판단 때 값(ref) → 보낸 순간의 1호가 → 체결 평균. 모두 '우리에게 나쁜 쪽이 +' 인 %."""
    i = 2 if side == "bid" else 0                                    # 살 때는 매도 1호가, 팔 때는 매수 1호가
    sign = 1 if side == "bid" else -1
    ref, avg, t_send = row.get("ba" if side == "bid" else "bb"), row["avg"], order.get("t_send")
    at = snap_before(snaps, t_send) if t_send else None
    px = at[2][0][i] if at else None
    bad = lambda a, b: None if pct(a, b) is None else round(sign * pct(a, b), 4) + 0.0  # noqa: E731
    out = {"ref": ref, "px_send": px, "avg": avg, "slip": bad(avg, ref), "drift": bad(px, ref), "impact": bad(avg, px),
           "wait_send": round(t_send - row["t"], 3) if t_send else None, "latency": row.get("latency_sec"),
           "top_krw": round(px * at[2][0][i + 1]) if at else None, "spread": pct(at[2][0][2], at[2][0][0]) if at else None}
    mine = own_fill(ticks, side, row["qty"], t_send) if t_send else None
    if mine:
        out.update(fill_sec=round(mine[1] - t_send, 3), fills=mine[2])
    base = mid(at)
    t0 = mine[1] if mine else (t_send or row["t"])
    out["after"] = {str(k): pct(mid(snap_after(snaps, t0 + k)), base) for k in (1, 5, 30, 60)}
    return out


def measure(tr, buy, sells, shadow=None):
    """한 매매 → 한 줄(dict). tr = {'id','m','x','orders','snaps','ticks','partial', …}, buy · sells = 실주문 장부의 줄."""
    snaps, ticks, x = tr["snaps"], tr["ticks"], tr.get("x") or {"target": 0.01, "stop": 0.01, "hold_sec": 1800}
    entry = buy["funds"] / buy["qty"]                                # ob_live 의 산 값(체결 평균, 수수료 빼고) — 목표 · 손절의 기준
    out = {"id": tr["id"], "m": tr["m"], "t": buy["t"], "ver": buy.get("ver"), "partial": bool(tr.get("partial")), "ticks_full": bool(tr.get("ticks_full")),
           "clock_ms": tr.get("clock_ms"), "buy": leg("bid", buy, tr["orders"].get(tr["id"], {}), snaps, ticks)}
    t_buy = tr["orders"].get(tr["id"], {}).get("t_send") or buy["t"]
    if ticks and tr.get("ticks_full") and buy.get("bb"):             # 매수 1호가에 걸어 60초
        out["bid_limit"] = {"filled": any(t_buy < k[0] <= t_buy + 60 and k[1] < buy["bb"] * (1 - TOL) for k in ticks), "saves": pct(buy["ba"], buy["bb"])}
    if not sells:
        return out
    last = sells[-1]
    qty = sum(s["qty"] for s in sells)
    real = sum(s["pnl_krw"] for s in sells) / (buy["funds"] + buy["fee"]) * 100
    out.update(why=last.get("why"), hold=last.get("hold_sec"), n_sells=len(sells), closed=bool(last.get("closed")), real=round(real, 4),
               pnl_krw=round(sum(s["pnl_krw"] for s in sells), 2), sell=leg("ask", last, tr["orders"].get(last["id"], {}), snaps, ticks))
    if buy.get("ba") and last.get("bb"):                             # 판단 때 본 값에 그대로 사고팔린 셈
        out["paper"] = round(100 * (last["bb"] * (1 - FEE) / (buy["ba"] * (1 + FEE)) - 1), 4)
        out["gap"] = round(out["real"] - out["paper"], 4)
    if shadow:
        out["shadow"] = shadow
    t_out = tr["orders"].get(last["id"], {}).get("t_send") or last["t"]
    hold = [s for s in snaps if t_buy + 0.5 < s[0] <= t_out]
    if hold:
        up, dn = entry * (1 + x["target"]) * (1 - TOL), entry * (1 - x["stop"]) * (1 + TOL)
        out["best"], out["worst"] = pct(max(s[2][0][0] for s in hold), entry), pct(min(s[2][0][0] for s in hold), entry)
        hit = {"target": [s for s in hold if s[2][0][0] >= up], "stop": [s for s in hold if s[2][0][0] <= dn]}
        out["target_seen"] = len(hit["target"])                      # 1초 호가에서 목표 위였던 횟수
        out["missed_target"] = bool(hit["target"]) and last.get("why") not in ("target", "turn") and "fade_gap" not in x      # 꺾이면 파는 매매는 목표에서 팔지 않는다
        if hit.get(last.get("why")):
            out["react_sec"] = round(t_out - hit[last["why"]][0][0], 2)
    step = tick_size(snaps)
    if ticks and tr.get("ticks_full") and step and abs(qty - buy["qty"]) <= buy["qty"] * 1e-6:   # 산 뒤 목표 값에 지정가 매도
        lim, paid = math.ceil(entry * (1 + x["target"]) / step - 1e-6) * step, (buy["funds"] + buy["fee"]) / buy["qty"]
        t_from = t_buy + (buy.get("latency_sec") or 0) + 0.5
        path = [k for k in ticks if t_from < k[0] <= t_out]
        passed = any(k[1] > lim * (1 + TOL) for k in path)
        out["ask_limit"] = {"px": round(lim, 8), "filled": passed, "touched": any(k[1] >= lim * (1 - TOL) for k in path),
                            "pnl": round(100 * (lim * (1 - FEE) / paid - 1), 4) if passed else out["real"]}
    return out


def strength(lines):
    """ob_paths 가 적은 한 매매의 줄들 → (산 때, [(산 때부터 센 초, 사는 신호가 켜져 있었나), …]). 값을 못 낸 분은 없다(그동안은 앞의 것이 이어진다). 머리 줄이 없으면 None."""
    t0, sec, out = None, 0.0, []
    for line in lines:
        try:
            x = json.loads(line)
        except ValueError:
            continue
        if isinstance(x, list):
            sec = x[0]
        elif "head" in x:
            t0 = x["head"]["t"]
            out += [(x["head"]["t_on"], True)] if x["head"].get("t_on") is not None else []
        elif len(x.get("v", ())) > 1:
            out.append((x["v"][0], bool(x["v"][1])))
        elif "restart" in x:                                         # 다시 띄운 프로그램은 앞의 힘을 모른다
            out.append((sec, False))
    return None if t0 is None else (t0, out)


def looks(tr, buy):
    """산 것을 안 뒤의 1초 호가들. 주문 직후에는 0.3초마다 읽으므로 LOOK_SEC 넘게 떨어진 것만."""
    last = tr["orders"][tr["id"]]["t_send"] + (buy.get("latency_sec") or 0)
    for s in tr["snaps"]:
        if s[0] - last >= LOOK_SEC:
            last = s[0]
            yield s


def stops(tr, buy, lines):
    """손절 폭마다(ob_paths.STOPS) 5초마다 본 것과 1초마다 본 것 → {파는 법: [5초 쪽이 판 초, 순이익 %, 1초 쪽이 판 초, 순이익 %]}. 못 내면 None.
    lines = ob_paths 가 적은 그 매매의 줄들. 둘 다 같은 셈(ob_paths.Trace)에 같은 신호를 넣고, 매수 1호가만 거기 적힌 5초마다의 것과 여기서 읽은 1초마다의 것으로 다르다.
    5초 쪽이 아직 팔지 않은 폭은 뺀다. 1초 쪽만 걸리지 않았으면 마지막에 본 값으로 친다(판 초 = None)."""
    if tr.get("partial") or not tr["orders"].get(tr["id"], {}).get("t_send"):
        return None
    slow = fast = None
    for line in lines:
        try:
            x = json.loads(line)
        except ValueError:
            continue
        if slow is None:
            if not isinstance(x, dict) or "head" not in x:
                return None
            head = {k: v for k, v in x["head"].items() if k != "again"}      # 다시 사는 것은 따라가지 않는다
            slow, fast = (op.Trace(head, {k: op.RULES[k] for k in op.STOPS}) for _ in (0, 1))
            left, sec = [[s[0] - head["t"], s[2][0][0], s[2][0][2]] for s in looks(tr, buy)], 0.0
        elif isinstance(x, list):
            slow.feed(x)
            sec = x[0]
        else:                                                        # 신호의 줄은 그 앞에 본 값들 다음에
            at = x["v"][0] if "v" in x else sec
            while left and left[0][0] < at:
                fast.feed(left.pop(0))
            slow.feed(x)
            fast.feed(x)
    for x in left if slow else ():
        fast.feed(x)
    if not (slow and fast.n):
        return None
    return {k: [slow.out[k][0], slow.out[k][2]] + ([round(fast.out[k][0], 2), fast.out[k][2]] if k in fast.out else [None, round(fast.net(fast.bb), 4)]) for k in op.STOPS if k in slow.out}


def quick(tr, buy, sells, power):
    """파는 법은 그대로 두고 1초마다 봤다면 → {'sec', 'why', 'net': 그때의 값에 판 순이익 %, 'slow': 실제로 판단한 값에 판 순이익 %}. 못 내면 None.
    power = strength() 의 답(힘이 붙어 있던 때). 실제로 판 뒤에도 걸리지 않으면 2분 뒤의 값으로 친다(why = 'open')."""
    x = tr.get("x")
    if not (x and tr["orders"].get(tr["id"], {}).get("t_send") and power and sells and sells[0].get("bb")) or tr.get("partial"):
        return None
    entry, paid, (t0, turns) = buy["funds"] / buy["qty"], (buy["funds"] + buy["fee"]) / buy["qty"], power
    i, on, top, t_top, got = 0, None, 0.0, 0.0, None
    for s in looks(tr, buy):
        sec, bb = s[0] - t0, s[2][0][0]
        while i < len(turns) and turns[i][0] <= sec:
            on, i = turns[i][0] if turns[i][1] else None, i + 1
        if bb > top:
            top, t_top = bb, sec
        why = ob.exit_reason(bb, entry, sec, x, top, sec - t_top, on is not None and sec - on <= ob.STRONG_SEC)
        got = {"sec": round(sec, 1), "why": why or "open", "net": round(100 * (bb * (1 - FEE) / paid - 1), 4), "slow": round(100 * (sells[0]["bb"] * (1 - FEE) / paid - 1), 4)}
        if why:
            break
    return got


def shadow_pair(rows, m, t):
    """그림자(taker) 장부에서 같은 읽기에 산 것 → {'pnl','why'} 또는 None."""
    on = False
    for e in rows:
        if e.get("m") != m:
            continue
        if e.get("ev") == "entry":
            on = abs(e["t"] - t) < 1.0
        elif e.get("ev") == "exit" and on:
            return {"pnl": e.get("pnl_pct"), "why": e.get("why")}
    return None


def thin(snaps, marks):
    """주문 앞뒤 20초는 그대로, 나머지는 THIN_DEPTH 단만."""
    return [s if any(abs(s[0] - t) <= 20 for t in marks) else [s[0], s[1], s[2][:THIN_DEPTH]] for s in snaps]


def report(rows, fails):
    """모은 줄 → 요약 글. 집행 비용만 — 어느 종목 · 신호가 좋았는지는 내지 않는다."""
    done = [r for r in rows if r.get("closed") and "real" in r]
    lines = ["[탐지] 끝난 매매 %d건 (한 줄씩 모은 것 %d)" % (len(done), len(rows))]

    def avg(f, src=done):
        v = [y for y in (f(r) for r in src) if y is not None]
        return (sum(v) / len(v), len(v)) if v else (None, 0)

    def show(name, f, unit="%", src=done, digits=3):
        a, n = avg(f, src)
        if n:
            lines.append("  %s %+.*f%s (%d건)" % (name, digits, a, unit, n) if unit == "%" else "  %s %.2f%s (%d건)" % (name, a, unit, n))

    if done:
        lines.append("■ 가상과 실제 — 한 건 평균")
        show("본 값 그대로 사고팔렸다면", lambda r: r.get("paper"))
        show("실제", lambda r: r.get("real"))
        show("차이", lambda r: r.get("gap"))
        both = [r for r in done if (r.get("shadow") or {}).get("pnl") is not None]
        show("그림자 장부(같은 신호)", lambda r: r["shadow"]["pnl"], src=both)
        show("그 건들의 실제", lambda r: r["real"], src=both)
        lines.append("■ 어디서 새나 (+ 가 우리 손해)")
        for side, nm in (("buy", "살 때"), ("sell", "팔 때")):
            show(nm + " 주문 전에 달아난 값", lambda r: r[side]["drift"])
            show(nm + " 체결되며 밀린 값", lambda r: r[side]["impact"])
            show(nm + " 매수 · 매도 1호가 차이", lambda r: r[side]["spread"])
            show(nm + " 신호 → 보냄", lambda r: r[side]["wait_send"], "초")
            show(nm + " 보냄 → 체결", lambda r: r[side].get("fill_sec"), "초")
            show(nm + " 1호가에 있던 금액", lambda r: (r[side]["top_krw"] or 0) / 1e4 if r[side]["top_krw"] is not None else None, "만 원")
        for k in ("1", "5", "30", "60"):
            show("산 뒤 %s초의 값" % k, lambda r: r["buy"]["after"].get(k))
        lines.append("■ 나올 때")
        show("닿은 뒤 팔기까지", lambda r: r.get("react_sec"), "초")
        lines.append("  목표에 닿았는데 못 판 것 %d건" % sum(1 for r in done if r.get("missed_target")))
        show("꺾여서 판 것: 꼭대기에서 판 값까지", lambda r: pct(r["sell"]["avg"], r["buy"]["avg"]) - r["best"], src=[r for r in done if r.get("why") == "turn" and "best" in r])
        lines.append("■ 이렇게 했다면 (줄 맨 뒤로 엄하게)")
        al = [r for r in done if "ask_limit" in r]
        if al:
            show("목표 값에 지정가 매도를 걸어 뒀다면", lambda r: r["ask_limit"]["pnl"], src=al)
            show("그 건들의 실제", lambda r: r["real"], src=al)
        bl = [r for r in rows if "bid_limit" in r]
        if bl:
            lines.append("  매수 1호가에 걸어 60초: %d건 중 %d건 체결" % (len(bl), sum(1 for r in bl if r["bid_limit"]["filled"])))
            show("체결됐을 때 아끼는 값", lambda r: r["bid_limit"]["saves"] if r["bid_limit"]["filled"] else None, src=bl)
        qs = [r for r in done if r.get("quick")]
        if qs:
            more = [r["quick"]["net"] - r["quick"]["slow"] for r in qs]
            show("파는 법은 그대로 두고 1초마다 봤다면", lambda r: r["quick"]["net"], src=qs)
            show("그 건들을 5초마다 본 지금", lambda r: r["quick"]["slow"], src=qs)
            lines.append("  1초마다 본 쪽이 비싸게 판 것 %d건 · 싸게 판 것 %d건" % (sum(d > 0 for d in more), sum(d < 0 for d in more)))
        ws = [r["stops"] for r in done if all(k in (r.get("stops") or ()) for k in op.STOPS)]
        if ws:
            lines.append("  손절 폭마다 한 번 평균, 5초 → 1초(%d건. 괄호는 1초 쪽이 더 비싸게 · 더 싸게 판 것)" % len(ws))
            lines += ["    %s: %+.3f%% → %+.3f%% (%d · %d)" % (name, sum(w[k][1] for w in ws) / len(ws), sum(w[k][3] for w in ws) / len(ws), sum(w[k][3] > w[k][1] for w in ws), sum(w[k][3] < w[k][1] for w in ws))
                      for k, name in op.STOPS.items()]
    lines.append("■ 탈 난 것: " + (", ".join("%s %d" % kv for kv in sorted(fails.items())) or "없음"))
    return "\n".join(lines)


# ---------------------------------------------------------------- 파일
def read_jsonl(path):
    out = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    return out


def count_fails(ledger):
    """실주문 장부 → {'거절': n, …}."""
    names = {"rejected": "거절", "no_fill": "체결 0", "absent": "거래소에 없던 주문", "sell_without_position": "장부에 없는 매도", "forget": "사람이 정리"}
    out = {}
    for e in ledger:
        k = names.get(e.get("ev"))
        if e.get("ev") in ("buy", "sell") and e.get("late"):
            k = "늦게 확인된 체결"
        if e.get("ev") == "sell" and e.get("closed") is False:
            k = "일부만 팔림"
        if k:
            out[k] = out.get(k, 0) + 1
    return out


def new_rows(path, at):
    """파일의 at 바이트 뒤에 새로 적힌 줄들 → (줄들, 다음에 볼 자리). 쓰다 만 끝줄은 다음에."""
    size = os.path.getsize(path) if os.path.exists(path) else 0
    if size <= at:
        return [], size
    with open(path, "rb") as f:
        f.seek(at)
        text = f.read(size - at)
    text, out = text[:text.rfind(b"\n") + 1], []
    for line in text.splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out, at + len(text)


class Watcher(threading.Thread):
    """상태 파일이 바뀔 때마다 (바뀐 시각, 내용)을 줄에 넣는다. ob_live 는 주문을 보내기 바로 앞에 상태를 저장하므로 그 시각이 곧 보낸 시각이다."""

    def __init__(self, path, out, gap=0.02):
        super().__init__(daemon=True)
        self.path, self.out, self.gap, self.last = path, out, gap, None

    def look(self):
        try:
            ns = os.stat(self.path).st_mtime_ns
            if ns == self.last:
                return
            with open(self.path, encoding="utf-8") as f:
                st, ns = json.load(f), os.fstat(f.fileno()).st_mtime_ns
        except (OSError, ValueError):                                # 바꿔 끼우는 순간 — 다음에
            return
        self.last = ns
        self.out.put((ns / 1e9, {"orders": st.get("orders") or {}, "pos": st.get("pos") or {}}))

    def run(self):
        while True:
            self.look()
            time.sleep(self.gap)


class Probe(object):
    def __init__(self, live_dir, out_dir, get=ob.http_json, markets=ob.MARKETS):
        self.live, self.out, self.get, self.markets = Path(live_dir), Path(out_dir), get, list(markets)
        self.ring = {m: deque() for m in self.markets}
        self.trades, self.seen, self.first = [], {}, True
        self.next_book = self.quiet_until = self.fast_until = 0.0
        self.lag = deque(maxlen=300)                                 # 받은 시각 − 거래소 시각(ms): 시계 차이 + 오는 시간
        self.errors, self.gone = 0, False                            # gone = 없는 종목이 끼어 답을 못 받았다
        self.near = {}                                               # {종목: 직전 조건에 마지막으로 맞은 때}
        self.jobs, self.job, self.next_flow, done = deque(), None, 0.0, self.live / "paths" / "whatif.jsonl"      # 체결을 모을 것들, 지금 모으는 것
        self.jobs_at = max(0, done.stat().st_size - 2000000) if done.exists() else 0   # 여기부터 읽는다. 끝의 2MB 면 하루치가 넘는다
        self.chores, self.told = deque(), None                       # 조금씩 나눠 할 셈들(generator), 아침 글의 줄을 적어 둔 날
        self.old, self.next_old = deque([self.older(sorted((self.out / "flow").glob("[0-9]*/*.json.gz")))]), 0.0      # 할 일이 없는 틈에 할 셈들, 다음에 할 때

    def follow(self, now):
        """지금 직전 조건에 맞아 곧 살 수 있는 종목(ob_pilot 이 1분마다 적는다)을 미리 읽어 둔다 — 사기 전 1분의 호가도 남기려고.
        들락날락하는 종목은 NEAR_KEEP 동안 더 읽는다. 맞는 것이 없거나 못 읽으면 보던 것을 그대로 본다."""
        try:
            with open(self.live / (ob.STATE_FMT % ob.BOOKS[0]), encoding="utf-8") as f:
                self.near.update((m, now) for m in json.load(f).get("near") or ())
        except (OSError, ValueError):
            return
        self.near = {m: t for m, t in self.near.items() if now - t <= NEAR_KEEP}
        if self.near:
            self.markets = sorted(set(self.near) | {tr["m"] for tr in self.trades})
            self.ring = {m: self.ring.get(m) or deque() for m in self.markets}

    # ---------------------------------------------------------------- 주문 따라가기
    def on_state(self, t, st):
        for oid, o in sorted(st["orders"].items(), key=lambda kv: kv[1]["t"]):
            old = self.seen.get(oid)
            if old is None:
                self.seen[oid] = o["status"]
                if self.first:
                    continue                                         # 켜기 전의 주문
                exact = o["status"] == "sent"
                rec = {"side": o["side"], "t_sig": o["t"], "t_send": t if exact else None, "info": o.get("info") or {}}
                self.fast_until = t + FAST_FOR
                if o["side"] == "bid":
                    self.start(oid, o["m"], rec)
                else:
                    for tr in self.trades:
                        if tr["m"] == o["m"] and tr["t_end"] is None:
                            tr["orders"][oid] = rec
            elif old != o["status"]:
                self.seen[oid] = o["status"]
        if self.first:
            for m, pos in st["pos"].items():                         # 켤 때 이미 들고 있던 것: 뒷부분만 적는다
                self.start(pos.get("buy_id") or "?", m, {"side": "bid", "t_sig": pos["t_in"], "t_send": None, "info": {"x": pos.get("x")}}, partial=True)
            self.first = False
        for tr in self.trades:
            if tr["t_end"] is None and self.seen.get(tr["id"]) in DONE + (None,) and tr["m"] not in st["pos"]:
                tr["t_end"] = t                                      # 다 팔렸거나, 사지 못했다

    def start(self, oid, m, rec, partial=False):
        if m not in self.markets:                                    # 목록 밖의 종목을 샀으면 지금부터 함께 읽는다
            self.markets.append(m)
        self.trades.append({"id": oid, "m": m, "x": rec["info"].get("x"), "orders": {oid: rec}, "partial": partial, "t_end": None,
                            "snaps": list(self.ring.get(m, ())), "ticks": [], "ticks_full": False, "cursor": None, "ago": 0, "pages": 0})

    # ---------------------------------------------------------------- 공개 시세
    def fetch(self, url, now):
        """실패하면 None. 너무 많이 물었다는 답이면 60초 쉰다 — 같은 서버의 매매가 시세를 읽는 것을 막지 않게."""
        try:
            return self.get(ob.API + url)
        except Exception as exc:
            self.errors += 1
            self.gone = getattr(exc, "code", None) == 404
            self.quiet_until = now + (60 if isinstance(exc, urllib.error.HTTPError) and exc.code in (418, 429) else 2)
            return None

    def poll_book(self, now):
        fast = now < self.fast_until
        hot = sorted({tr["m"] for tr in self.trades if tr["t_end"] is None}) if fast else []
        self.next_book = now + (FAST_SEC if hot else BOOK_SEC)
        got = self.fetch("/orderbook?markets=%s&count=%d" % (",".join(hot or self.markets), DEPTH), now)
        recv = time.time()
        for b in got or []:
            try:
                m, lag = b["market"], recv * 1000 - b["timestamp"]
                snap = [round(recv, 3), b["timestamp"], [[float(u[k]) for k in ("bid_price", "bid_size", "ask_price", "ask_size")] for u in b["orderbook_units"][:DEPTH]]]
            except (KeyError, TypeError, ValueError):                # 값이 깨진 종목만 건너뛴다
                continue
            if not snap[2]:
                continue
            self.lag.append(lag)
            q = self.ring.setdefault(m, deque())
            q.append(snap)
            while q and q[0][0] < recv - PRE_SEC:
                q.popleft()
            for tr in self.trades:
                if tr["m"] == m and (tr["t_end"] is None or recv <= tr["t_end"] + POST_SEC):
                    tr["snaps"].append(snap)

    def page(self, tr, now):
        """체결 한 쪽을 뒤로 받는다 → 체결들. [] = 그 앞은 없다. None = 이번에는 없다(못 받았거나, 하루 앞으로 넘어갔다).
        업비트는 한 번에 하루(UTC) 안의 체결만 준다: 그날 것이 끝나면 빈 답이 온다 → 하루 앞(days_ago)으로 넘어간다(09:00 KST 를 걸친 매매, 2026-12-26 확인)."""
        got = self.fetch("/trades/ticks?market=%s&count=500%s%s" % (
            tr["m"], "&days_ago=%d" % tr["ago"] if tr["ago"] else "", "&cursor=%d" % tr["cursor"] if tr["cursor"] else ""), now)
        tr["pages"] += 1
        if got:
            tr["cursor"] = got[-1]["sequential_id"]
        elif got == [] and tr["ago"] < DAYS_BACK:                       # 그날 것이 끝났다(09:00 직후라 오늘 체결이 아직 없을 때도)
            tr["ago"], tr["cursor"] = tr["ago"] + 1, None
            return None
        return got

    def pull_ticks(self, tr, now):
        """끝난 매매의 체결을 한 번에 한 쪽씩 뒤로 받는다. 다 받았으면 True."""
        since = min(o["t_sig"] for o in tr["orders"].values()) - PRE_SEC
        got = self.page(tr, now)
        if got:
            tr["ticks"] += [[k["timestamp"] / 1000.0, k["trade_price"], k["trade_volume"], k["ask_bid"], k["sequential_id"]] for k in got]
            tr["ticks_full"] = tr["ticks"][-1][0] <= since
        if tr["ticks_full"] or got == [] or tr["pages"] >= MAX_PAGES:
            tr["ticks"] = sorted((k for k in tr["ticks"] if since <= k[0] <= tr["t_end"] + POST_SEC), key=lambda k: k[4])
            return True
        return False

    def flow_file(self, r):
        return self.out / "flow" / ob.utc_day(r["t"]).replace("-", "") / (r["id"] + ".json.gz")

    def flow(self, now):
        """4시간이 끝난 것(ob_paths 의 whatif.jsonl)마다 그동안의 체결을 한 쪽씩 받아 모은다. 하루 넘게 밀린 것은 받지 않는다(지금부터 거꾸로 받아야 해서 너무 많다)."""
        if now < self.next_flow:
            return
        self.next_flow = now + FLOW_GAP
        if self.job is None:
            rows, self.jobs_at = new_rows(self.live / "paths" / "whatif.jsonl", self.jobs_at)
            self.jobs += [r for r in rows if r["t"] + FLOW_TO > now - 86400 and not self.flow_file(r).exists()]
            if not self.jobs:
                self.next_flow = now + 60
                return
            r = self.jobs.popleft()
            self.job = {"id": r["id"], "m": r["m"], "t": r["t"], "bins": {}, "full": False, "cursor": None, "ago": 0, "pages": 0}
        j = self.job
        got = self.page(j, now)
        for k in got or ():
            sec, i, won = k["timestamp"] / 1000.0 - j["t"], 0 if k["ask_bid"] == "BID" else 1, k["trade_price"] * k["trade_volume"]
            if FLOW_FROM <= sec <= FLOW_TO:
                b = j["bins"].setdefault(int(sec // FLOW_BIN), [0.0, 0.0, 0, 0, 0.0, 0.0])
                b[i], b[2 + i], b[4 + i] = b[i] + won, b[2 + i] + 1, max(b[4 + i], won)
        if got:
            j["full"] = got[-1]["timestamp"] / 1000.0 - j["t"] <= FLOW_FROM
        if j["full"] or got == [] or (got is None and self.gone) or j["pages"] >= FLOW_PAGES:      # gone = 거래가 끝난 종목
            self.job, path, bins = None, self.flow_file(j), [[k] + [round(v) for v in b] for k, b in sorted(j["bins"].items())]
            self.chores += [self.study(x, j["id"], bins, j["full"]) for x in (oc, ot, fr)]
            if shutil.disk_usage(self.out).free >= MIN_FREE_MB * 1e6:
                path.parent.mkdir(parents=True, exist_ok=True)
                with gzip.open(path, "wt", encoding="utf-8") as f:
                    json.dump({"id": j["id"], "m": j["m"], "t": j["t"], "full": j["full"], "bin_sec": FLOW_BIN, "bins": bins}, f)

    def study(self, x, oid, bins, full):
        """끝난 매매 하나를 x 로 셈해 → x.ROWS 에 한 줄. chore 가 나눠서 돌린다. x = ob_cause(떨어진 까닭까지 보고 손절했으면) · ob_tide(흐름을 보고 사고팔았으면) · ob_front(살 때 이미 힘이 빠지고 있었나)."""
        for row in x.walk(self.path(oid), (oc.Flow if x is oc else ot.Tape)(bins, full)):
            if row:
                ob.append_lines(self.out / x.ROWS, [row])
            yield

    def older(self, files):
        """켤 때 이미 모아 둔 체결(files) 가운데 흐름과 맨 앞 호가를 아직 셈하지 않은 것마다 셈을 하나씩 줄(old)에 넣는다. 켠 뒤에 받는 것은 flow 가 바로 셈한다."""
        for x, since in ((ot, op.START), (fr, fr.FROM)):             # 그 앞에 산 것은 하지 않는다: 흐름은 적는 법이 달랐고, 맨 앞 호가는 1/1 09:00 부터만 센다
            done, day = set(), ob.utc_day(since).replace("-", "")
            for r in oc.each(self.out / x.ROWS):
                done.add(r and r["id"])
                yield
            self.old += [self.again(x, p, since) for p in files if p.parent.name >= day and p.name[:-len(".json.gz")] not in done]

    def again(self, x, path, since):
        """모아 둔 체결 하나(path)로 study 를."""
        with gzip.open(path, "rt", encoding="utf-8") as f:
            got = json.load(f)
        if got["t"] >= since:
            yield from self.study(x, got["id"], got["bins"], got["full"])

    def chore(self, now):
        """나눠 할 셈을 조금 더 한다(work) → 한 것이 있나."""
        day = int(now // 86400) + 1
        if self.told != day and day * 86400 - now <= TELL_SEC:       # 곧 09:00 이다
            self.told = day
            self.chores += [x.morning(self.out, day * 86400) for x in (oc, ot, fr)]
        return self.work(self.chores)

    def work(self, todo):
        """줄지어 있는 셈들을 op.SLICE 초어치만 더 한다 → 한 것이 있나. 한꺼번에 하면 그동안 1초마다의 호가를 놓친다."""
        t, some = time.perf_counter(), bool(todo)
        while todo and time.perf_counter() - t < op.SLICE:
            try:
                next(todo[0])
            except StopIteration:
                todo.popleft()
            except Exception as exc:                                 # 하나의 탈이 다른 것을 막지 않는다
                todo.popleft()
                print("[ob_probe] ✗ 까닭 · 흐름을 셈하지 못함: %s %s" % (type(exc).__name__, exc), flush=True)
        return some

    # ---------------------------------------------------------------- 마무리
    def path(self, oid):
        """ob_paths 가 적고 있는(4시간이 지났으면 눌러 담은) 그 매매의 줄들. 없으면 빈 목록."""
        folder = self.live / "paths"
        path = folder / "open" / (oid + ".jsonl")
        if not path.exists():
            path = next((folder / "raw").glob("*/%s.jsonl.gz" % oid), None)
        if path is None:
            return []
        with (gzip.open if path.suffix == ".gz" else open)(path, "rt", encoding="utf-8") as f:
            return f.readlines()

    def finish(self, tr, now):
        ledger = read_jsonl(self.live / "ledger_live.jsonl")
        buy = next((e for e in ledger if e.get("ev") == "buy" and e.get("id") == tr["id"]), None)
        tr["clock_ms"] = round(min(self.lag)) if self.lag else None
        if buy is None:                                              # 사지 못한 주문: 까닭만
            why = next((e for e in ledger if e.get("id") == tr["id"]), {})
            row = {"id": tr["id"], "m": tr["m"], "t": min(o["t_sig"] for o in tr["orders"].values()), "failed": why.get("ev") or "모름", "error": why.get("error")}
        else:
            nxt = next((e["t"] for e in ledger if e.get("ev") == "buy" and e.get("m") == tr["m"] and e["t"] > buy["t"]), 1e18)
            sells = [e for e in ledger if e.get("ev") == "sell" and e.get("m") == tr["m"] and buy["t"] < e["t"] < nxt]
            row = measure(tr, buy, sells, shadow_pair(read_jsonl(self.live / (ob.LEDGER_FMT % "taker")), tr["m"], buy["t"]))
            lines = self.path(tr["id"])
            row.update({k: v for k, v in (("quick", quick(tr, buy, sells, strength(lines))), ("stops", stops(tr, buy, lines) if sells else None)) if v})
        self.out.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(self.out).free >= MIN_FREE_MB * 1e6:
            day = self.out / "raw" / ob.utc_day(row["t"]).replace("-", "")
            day.mkdir(parents=True, exist_ok=True)
            marks = [o.get("t_send") or o["t_sig"] for o in tr["orders"].values()]
            with gzip.open(day / (tr["id"] + ".json.gz"), "wt", encoding="utf-8") as f:
                json.dump({"row": row, "orders": tr["orders"], "snaps": thin(tr["snaps"], marks), "ticks": tr["ticks"]}, f, ensure_ascii=False)
        with open(self.out / "probe.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print("[ob_probe] " + json.dumps(row, ensure_ascii=False), flush=True)

    def prune(self, now):
        for name, days in (("raw", KEEP_DAYS), ("flow", FLOW_KEEP)):
            cut = ob.utc_day(now - days * 86400).replace("-", "")
            for d in (self.out / name).glob("[0-9]*"):
                if d.name < cut:
                    shutil.rmtree(d, ignore_errors=True)

    def step(self, now):
        """한 바퀴: 호가를 읽을 때면 읽고, 끝난 매매 하나를 조금 진행한다. 그럴 일이 없으면 나눠 할 셈을 조금 하고, 그것도 없으면 4시간 경로의 체결을 한 쪽 받는다. 받을 것도 없으면 밀린 셈을 1초에 한 번."""
        if now < self.quiet_until:
            return
        if self.gone:                                                # 하나라도 없는 종목이 끼면 전부 못 읽는다 → 지금 있는 것만 남긴다
            self.gone = False
            try:
                there = set(ob.krw_markets(self.get))
                self.markets = [m for m in self.markets if m in there] or self.markets
            except Exception:                                        # 다음에 또 404 면 다시 본다
                pass
        if now >= self.next_book:
            self.poll_book(now)
        for tr in self.trades:
            if tr["t_end"] is not None and now >= tr["t_end"] + POST_SEC and now >= self.fast_until:
                if self.pull_ticks(tr, now):
                    self.trades.remove(tr)
                    try:
                        self.finish(tr, now)
                    except Exception as exc:                         # 한 건의 계산 실패가 탐지를 멈추지 않는다
                        print("[ob_probe] ✗ %s 를 적지 못함: %s %s" % (tr["id"], type(exc).__name__, exc), flush=True)
                return
        if now >= max(self.fast_until, self.quiet_until) and not self.chore(now):
            try:
                self.flow(now)
            except Exception as exc:
                self.job, self.next_flow = None, now + 60
                print("[ob_probe] ✗ 체결을 모으지 못함: %s %s" % (type(exc).__name__, exc), flush=True)
            if self.job is None and now >= self.next_old:
                self.next_old = now + 1.0
                self.work(self.old)


def main(argv=None):
    ap = argparse.ArgumentParser(description="실매매 탐지기(주문 없음)")
    ap.add_argument("--report", action="store_true", help="모은 것의 요약")
    a = ap.parse_args(argv)
    live = os.path.expanduser(os.environ.get("OB_PILOT_STATE_DIR", "~/ob_pilot_state"))
    out = os.path.expanduser(os.environ.get("OB_PROBE_DIR", "~/ob_probe_state"))
    if a.report:
        print(report(read_jsonl(os.path.join(out, "probe.jsonl")), count_fails(read_jsonl(os.path.join(live, "ledger_live.jsonl")))))
        return 0
    os.makedirs(out, exist_ok=True)
    changes, stop = queue.Queue(), {"now": False}
    for sg in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sg, lambda *_: stop.update(now=True))
    Watcher(os.path.join(live, "state_live.json"), changes).start()
    probe, beat, look = Probe(live, out), 0.0, 0.0
    probe.follow(time.time())
    print("[ob_probe] 탐지 시작(주문 없음) · 종목 %d · 호가 %.0f초마다" % (len(probe.markets), BOOK_SEC), flush=True)
    while not stop["now"]:
        while not changes.empty():
            probe.on_state(*changes.get())
        now = time.time()
        probe.step(now)
        if now - look >= 60:
            look = now
            probe.follow(now)
        if now - beat >= 3600:
            beat = now
            probe.prune(now)
            print("[ob_probe] 종목 %d · 따라가는 매매 %d · 못 읽음 %d" % (len(probe.markets), len(probe.trades), probe.errors), flush=True)
        time.sleep(0.05)
    print("[ob_probe] 끝", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
