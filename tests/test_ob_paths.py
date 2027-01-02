# -*- coding: utf-8 -*-
"""ob_paths(산 뒤 4시간의 기록) 검사 — 견준 결과가 따로 쓴 셈과 같은가, 적어 둔 파일만으로 같은 결과가 다시 나오는가, 다시 띄워도 이어지는가,
산 것과 사지 못한 신호를 빠짐없이 따라가는가, 사고파는 데 아무 영향이 없는가, 표와 아침 글의 수가 맞는가."""
import collections
import contextlib
import datetime
import gzip
import io
import itertools
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "pilot"))
sys.path.insert(0, HERE)
import ob_cause as oc  # noqa: E402
import ob_live as ol  # noqa: E402
import ob_paths as op  # noqa: E402
import ob_pilot as ob  # noqa: E402
import ob_tide as ot  # noqa: E402
import test_ob_live as tl  # noqa: E402

M = "KRW-AAA"
CUTS = [0.4, 0.9, 1.0]


def head(**more):
    return dict({"id": "b1", "kind": "buy", "m": M, "t": 1000.0, "from": 0.0, "entry": 100.0, "paid": 100.0 * 1.0005, "bb": 99.9, "ba": 100.0, "ver": "v", "sig": None,
                 "t_on": None, "x": None, "at": {"mk": [None, 0.0, -0.1, 40.0]}}, **more)


def with_best(body, since=-1e9):
    """raw 의 줄들 → since 초부터의 호가 줄 끝에 2026-12-31 밤의 판부터 적는 셋(1호가 잔량 둘 · 호가 시각)을 단 것. 이것이 있든 없든, 도중부터 있든 어떤 셈의 답도 같아야 한다."""
    return [x + [round(x[3] / 7.0, 4), None if x[0] % 7 < 1 else round(x[4] / 5.0, 4), round(x[0] - 1.5, 3)] if isinstance(x, list) and x[0] >= since else x for x in body]


def bends(ticks, entry, more):
    """꺾임을 보는 눈(Eye)을 따로 쓴 셈: 읽은 것 전체를 놓고, 꼭대기 밑에 잇따라 머문 토막마다 본다 → 읽을 때마다 꺾여 있나. 20초 넘게 못 읽은 사이는 이어진 것이 아니다."""
    px, fail, least = [bb for _sec, bb in ticks], "fail" in more, 0 if "deep" in more else entry * 1.005 - 1e-7
    cut = [i > 0 and ticks[i][0] - ticks[i - 1][0] > 20 for i in range(len(px))]
    peak = list(itertools.accumulate([sorted(px[i - 2:i + 1])[1] if i > 1 and not (cut[i] or cut[i - 1]) else 0 for i in range(len(px))] if fail else px, max))
    down = [100 * (1 - bb / top) if top else 0 for bb, top in zip(px, peak)]
    two = [top - bb >= 2 * (1 if bb >= 100 else 0.1 if bb >= 10 else 0.01) - 1e-7 for bb, top in zip(px, peak)]
    out, i = [False] * len(px), 0
    while i < len(px):
        j = i
        while j < len(px) and (px[j] < peak[j] if fail else down[j] >= 0.3 - 1e-7):
            j += 1                                                                                         # [i, j) = 잇따라 밑에 있던 토막
        s = next((k for k in range(i, j) if not fail or (peak[k] >= least and down[k] >= 0.3 - 1e-7 and two[k])), j)
        for k in range(s, j):
            late = ticks[k][0] - ticks[max([s] + [c for c in range(s + 1, k + 1) if cut[c]])][0] >= more["wait"]
            back = fail and not late and any(px[b] > min(px[s:b]) for b in range(s + 1, k)) and px[k] < min(px[s:k])      # 올라왔다가 그 저점 밑으로
            out[k] = late or back or (down[k] >= 0.6 - 1e-7 and (two[k] or not fail))
        i = max(j, i + 1)
    return out


def kept_at(guard, high, top, entry):
    """번 것을 지키는 값을 따로 쓴 셈: 산 값에서 몇 % 까지 내려오면 파나(수수료를 빼면 0.1 이 준다). high = 꼭대기에서 팔았으면(수수료를 뺀 %)."""
    at = [-0.2] if guard == 3 and high >= 0.2 - 1e-7 else [-1e9]
    if guard and high >= 0.5 - 1e-7:
        at.append(0.2)
    if guard in (2, 3) and high >= 1 - 1e-7:
        at.append(100 * (0.995 * (entry * 1.021 if high >= 2 - 1e-7 else top) / entry - 1))
    if guard in (2, 3) and high >= 2 - 1e-7:
        at.append(100 * (0.992 * top / entry - 1))
    return max(at)


def by_hand(name, more, entry, ticks, minutes, t_on, restarts=()):
    """파는 법 하나를 처음부터 끝까지 따로 쓴 셈(퍼센트로). ticks = [(초, 매수 1호가)], minutes = [(초, 신호, 점수)](값을 낸 분만) → (초, 까닭, 값) 또는 None."""
    stop, base, gap = more.get("stop", 0.02) * 100, more.get("fade_min", 0.002) * 100, more.get("fade_gap", 0.003) * 100
    top = when = gauge = low = 0
    plain = more.get("fade_sec") == 0                                                                      # 꺾임을 보지 않는 법
    least = list(itertools.accumulate([1e18] + [bb for _sec, bb in ticks], min))                           # 그 읽기 앞까지의 가장 낮은 값
    todo, cold, bent = list(minutes), sorted(restarts), bends(ticks, entry, more) if "wait" in more else None
    heard, dark = t_on, None                                                                               # 신호가 켜졌는지 꺼졌는지 마지막으로 안 때, 신호가 꺼진 채 본전 밑에 있기 시작한 때
    for n, (sec, bb) in enumerate(ticks):
        while cold and cold[0] <= sec:
            cold.pop(0)
            t_on = heard = None
        while todo and todo[0][0] <= sec:
            at, on, score = todo.pop(0)
            t_on, heard = at if on else None, at
            if score is not None:
                gauge = 0 if score > CUTS[1] else max(0, gauge + min(1, (CUTS[0] - score) / (CUTS[1] - CUTS[0])))
                low = low + 1 if score <= CUTS[0] else 0
        if bb > top:
            top, when = bb, sec
        up, down, high = 100 * (bb / entry - 1), 100 * (1 - bb / top), 100 * (top / entry - 1) - 0.1       # high = 꼭대기에서 팔았으면(수수료를 뺀 %)
        signal = "켜짐" if t_on is not None and sec - t_on <= 300 else "꺼짐" if heard is not None and sec - heard <= 300 else "모름"
        if up >= 0.1 - 1e-7 or signal != "꺼짐":
            dark = None
        elif dark is None or sec - (ticks[n - 1][0] if n else 0) > 20:
            dark = sec
        weak = name == "any" or signal == "꺼짐" or (signal == "모름" and up >= 0.2 - 1e-7)                # +0.2% 밑에서는 모르는 것을 꺼진 것으로 치지 않는다
        fell, still = down >= gap - 1e-7 if bent is None or "deep" in more else bent[n], sec - when >= 600 and up >= base + gap - 1e-7
        if "steps" in more:
            fell = down >= (100 * more["steps"] if high >= 2 - 1e-7 else 0.5 if high >= 1 - 1e-7 else 0.3 if high >= 0.5 - 1e-7 else 1e9) - 1e-7
        if name == "hold":
            why = "time" if sec >= 14400 else None
        elif plain and up >= 100 * more.get("target", 0.02) - 1e-7:
            why = "target"
        elif up <= -stop + 1e-7:
            why = "stop"
        elif sec >= 14400:
            why = "time"
        elif "first" in more and high < -1e-7 and up <= -100 * more["first"] + 1e-7:
            why = "stop"
        elif "mid" in more and high >= -1e-7 and up <= -100 * more["mid"] + 1e-7:
            why = "stop"
        elif up >= base - 1e-7 and not plain and weak and (fell or still):
            why = "turn"
        elif "guard" in more and up <= kept_at(more["guard"], high, top, entry) + 1e-7:                    # 신호가 켜져 있어도
            why = "keep"
        elif ("arm" in more and up < base - 1e-7 and fell and weak and high >= 0.4 - 1e-7) or ("deep" in more and weak and bent[n] and high < 100 * more.get("until", 1e9) - 1e-7):
            why = "turn"
        elif ("keep" in more and up < 0.1 - 1e-7 and high >= 100 * more["keep"] - 1e-7 and (weak or "off" not in more) and (0 if dark is None else sec - dark) >= more.get("long", 0)
              and ("dip" not in more or (low and bb < least[n]))):
            why = "even"
        elif weak and up < 0.2 - 1e-7 and (
                gauge >= more.get("gauge", 1e9) or low >= more.get("bad", 1e9) or (low and "soft" in more and up <= -1 + 1e-7) or ("never" in more and high < -1e-7 and up <= -1 + 1e-7)
                or ("gone" in more and sec >= 180 and bb < least[n] and up <= -0.7 + 1e-7)):
            why = "weak"
        else:
            why = None
        if why:
            return sec, why, bb
    return None


def again_by_hand(name, fresh, ticks, minutes, first, on, restarts):
    """판 뒤 다시 사고판 것들을 따로 쓴 셈: 살 때마다 그때를 0초로 옮겨 by_hand 에 맡긴다. ticks = [(초, 매수 1호가, 매도 1호가)], minutes = [(초, 신호, 점수, 급등한 뒤인가)], first = 처음 것을 판 (초, 순이익),
    on = 처음 신호가 사기 몇 초 앞에 켜졌나(None = 모른다)."""
    out, (sold, net), px = [], first, {sec: (bb, ask) for sec, bb, ask in ticks}
    lost = sold if net <= 0 else None
    for sec, lit, score, late in minutes:
        if sec < sold or sec >= 14400 or not lit or late or sec not in px or 100 * (px[sec][1] - px[sec][0]) / ((px[sec][0] + px[sec][1]) / 2) > 0.5:
            continue
        cold = max([x for x in restarts if x <= sec], default=None)
        known = [m for m in minutes if m[0] <= sec and (cold is None or m[0] >= cold)]                     # 다시 띄운 뒤로 값을 낸 분들
        dark = [i for i, m in enumerate(known) if not m[1]]
        run = known[dark[-1] + 1][0] if dark else known[0][0] if on is None or cold is not None else -on    # 꺼져 있던 마지막 분의 다음 분
        if fresh and lost is not None and run < lost:
            continue
        ask, later = px[sec][1], [(at - sec, bb) for at, bb, _ask in ticks if at > sec]
        end = by_hand(name, op.RULES[name][1], ask, later, [(at - sec, is_on, sc) for at, is_on, sc, _late in minutes if cold is None or at >= cold], None, [x - sec for x in restarts if x > sec])
        at, why, bb = end or ((later[-1][0], "end", later[-1][1]) if later else (0.0, "end", px[sec][0]))
        sold = round(sec + at, 2) if why != "end" else 1e9
        net = round(100 * (bb * 0.9995 / (ask * 1.0005) - 1), 4)
        out.append([sec, ask, round(sec + at, 2), why, net, run, round(score, 4)])
        lost = sold if net <= 0 else lost
    return out


BEND = ("h60", "turn", "turn0", "arm")                                                                     # 꺾임을 달리 보는 넷


class Rules(unittest.TestCase):
    """파는 법마다 언제 얼마에 팔렸을지."""

    def walk(self, prices, scores, step=20, off=False, **more):
        """prices(분) · scores(분 → 점수, None = 못 냄)로 4시간. 신호가 켜졌나 = 점수가 위 경계를 넘었나. 첫 1분은 신호를 모른다(off = 꺼진 것을 안다)."""
        tr = op.Trace(head(**more))
        tr.add({"cuts": CUTS})
        if off:
            tr.add({"v": [0.0, 0, 1, 5], "mk": None})
        for sec in range(step, 14400 + step, step):
            if sec % 60 == 0:
                sc = scores(sec // 60)
                tr.add({"v": [sec] + ([int(sc > CUTS[1]), 1, 5, sc, 0.5, 0.5, 0.5] if sc is not None else []), "mk": None})
            bb = prices(sec / 60.0)
            tr.add([sec, bb, bb + 0.1, 1.0, 1.0, 1.0, 1.0, 0, None])
        return tr

    def test_the_strength_gauge_fills_drains_and_empties(self):
        """값은 −0.5% 에 머문다. 경계 0.4 · 0.9: 점수 −0.1 이면 1분에 한 칸, 0.15 면 반 칸, 0.65 면 반 칸 줄고, 0.9 를 넘으면 0."""
        still = lambda minute: 99.5
        for scores, want in ((lambda k: -0.1, {"g4": 240, "bad5": 300, "g8": 480}),
                             (lambda k: -9.0, {"g4": 240, "bad5": 300, "g8": 480}),                       # 아무리 나빠도 한 번에 한 칸
                             (lambda k: 0.15, {"bad5": 300, "g4": 480, "g8": 960}),
                             (lambda k: 0.65 if k == 4 else -0.1, {"g4": 360, "bad5": 540, "g8": 600}),       # 3 → 2.5 → 3.5 → 4.5
                             (lambda k: 0.95 if k == 4 else -0.1, {"g4": 480, "bad5": 540, "g8": 720}),       # 다시 처음부터
                             (lambda k: None if k in (3, 4, 5) else -0.1, {"g4": 420, "bad5": 480, "g8": 660}),   # 값을 못 낸 분은 건너뛴다
                             (lambda k: 0.65, {"g4": 14400, "bad5": 14400, "g8": 14400})):
            out = self.walk(still, scores).out
            self.assertEqual({k: out[k][0] for k in want}, want)
            self.assertEqual({out[k][1] for k in want}, {"weak"} if want["g4"] < 14400 else {"time"})
            self.assertEqual(out["now"][:2], [14400, "time"])                                              # 지금 규칙은 손절도 이익도 아니면 그대로 둔다

    def test_a_weak_coin_in_profit_is_left_to_the_turn_rule(self):
        out = self.walk(lambda m: 100.3 if m < 30 else 99.9, lambda k: -1.0).out                           # +0.3%: 게이지가 다 차도 꺾이기 전에는 두고, 이익이 아니게 되면 바로
        self.assertEqual((out["g8"][:2], out["g4"][:2], out["now"][:2]), ([1800, "weak"], [1800, "weak"], [14400, "time"]))

    def test_one_percent_down_with_a_bad_book(self):
        out = self.walk(lambda m: 99.0 if m >= 10 else 99.5, lambda k: 0.2 if k >= 30 else 0.6).out
        self.assertEqual((out["soft"][:2], out["s10"][:2]), ([1800, "weak"], [600, "stop"]))
        self.assertEqual(self.walk(lambda m: 99.01, lambda k: 0.2).out["soft"][1], "time")                 # −0.99% 는 아니다

    def test_every_rule_matches_a_separate_calculation(self):
        r, seen, waited, twice = random.Random(7), {}, set(), 0
        for n in range(150):
            entry, digits = r.choice(((100.0, (1, 2, 6)), (8.0, (2, 3, 6))))                               # 한 칸이 1% 인 값과 0.125% 인 값
            px, state, often = entry, 0.0, r.random() < 0.4
            vol, ticks, minutes, restarts = r.choice((0.03, 0.08, 0.2)), [], [], []
            tr = op.Trace(head(entry=entry, paid=entry * 1.0005, t_on=r.choice((None, 0.0, -40.0))))
            tr.add({"cuts": CUTS})
            t_on, sec = tr.head["t_on"], 0.0
            while sec < 14400:
                sec = round(sec + (r.choice((5.0, 5.02)) if often and sec < 2400 else r.choice((19.0, 19.03, 45.0 if r.random() < 0.9 else 600.0))), 2)
                if r.random() < 0.01:
                    restarts.append(sec)
                    tr.add({"restart": 1})
                state = 0.9 * state + r.gauss(0, 0.4)
                if r.random() < 0.6:
                    sc = None if r.random() < 0.1 else round(0.6 + state, 5)
                    on = sc is not None and sc > CUTS[1] and r.random() < 0.7
                    minutes.append((sec, on, sc))
                    tr.add({"v": [sec, int(on), 1, 5] + ([sc, 0.5, 0.5, 0.5] if sc is not None else []), "mk": None})
                elif r.random() < 0.1:
                    tr.add({"v": [sec], "mk": None})
                px = round(px * (1 + r.gauss(0, vol) / 100), r.choice(digits))
                ticks.append((sec, px))
                tr.add([sec, px, px + 0.1, 1.0, 1.0, 1.0, 1.0, 0, None])
            for k, (_name, more) in op.RULES.items():
                want = by_hand(k, more, entry, ticks, minutes, t_on, restarts)
                self.assertEqual(tr.out[k], [want[0], want[1], round(100 * (want[2] * 0.9995 / (entry * 1.0005) - 1), 4)], (n, k))
                self.assertEqual(tr.row()["far"][k], [round(100 * (want[2] / max(bb for sec, bb in ticks if sec <= want[0]) - 1), 4),
                                                      round(100 * (max(bb for sec, bb in ticks if sec >= want[0]) / want[2] - 1), 4)], (n, k))
                seen.setdefault(k, set()).add(want[1])
                again = [[s, dict(ticks)[s] + 0.1] for s, on, _sc in minutes if on and want[0] < s < tr.out["now"][0]]      # 먼저 판 뒤 '지금처럼' 팔 때까지 신호가 켜져 있던 첫 분의 매도 1호가
                self.assertEqual(tr.back.get(k), again[0] if again else None, (n, k))
                twice += bool(again)
            i = next((i for i, (sec, px) in enumerate(ticks) if sec <= 300 and px >= entry * 1.001 - 1e-9), None)      # 5분 안에 본전에 닿은 첫 읽기에 매도 1호가로 산 셈
            up = tr.row()["up"]
            self.assertEqual(up is None, i is None, n)
            if up:
                cost, rest = ticks[i][1] + 0.1, ticks[i + 1:]
                want = by_hand("now", {}, cost, rest, minutes, t_on, restarts)
                half = [100 * (px / cost - 1) for sec, px in rest if sec - ticks[i][0] <= 1800]
                turn = next((x for x in half if x >= 0.5 - 1e-7 or x <= -1 + 1e-7), 0)
                self.assertEqual(up, {"sec": ticks[i][0], "entry": cost, "fell": int(turn < 0), "out": [want[0], want[1], round(100 * (want[2] * 0.9995 / (cost * 1.0005) - 1), 4)]}, n)
                waited.add((want[1], turn < 0))
        self.assertGreater(twice, 500)
        self.assertLessEqual({("turn", False), ("turn", True), ("stop", True)}, waited)
        three = {"turn", "stop", "time"}
        self.assertEqual({k: v for k, v in seen.items() if k in ("now", "old", "hold", "g8", "f1", "never", "gone", "step")},
                         {"now": three, "old": {"target", "stop", "time"}, "hold": {"time"}, "g8": three | {"weak"}, "f1": three, "never": three | {"weak"}, "gone": three | {"weak"},
                          "step": three | {"weak", "even"}})
        for k in ("be", "beoff", "beoff30", "below", "be3", "be3off", "s10be", "s10beoff", "s10beoff30", "stage", "slim", "slimup", "k5"):
            self.assertEqual(seen[k], three | {"even"}, k)
        self.assertEqual([seen[k] - {"time"} for k in ("k5p", "climb", "ladder")], [{"turn", "stop", "keep"}] * 3)
        self.assertEqual([seen[k] - {"time"} for k in ("s10fail", "s10low")], [{"turn", "stop", "even"}, {"turn"}])      # 4시간을 넘기는 것이 드물다
        self.assertEqual(seen["s10step"], three | {"weak", "even"})
        self.assertIn("turn", seen["low"])
        self.assertEqual({k: seen[k] for k in BEND}, {k: {"turn", "stop", "time"} for k in BEND})

    def test_selling_and_buying_again_is_followed_to_the_end(self):
        """제3세션 12/28 "재매수까지 반영한다": 판 뒤에도 신호를 따라 다시 사고판 것들이, 살 때마다 처음부터 따로 센 것과 같다. 손해 보고 판 뒤에는 새로 켜진 신호만 보는 것까지."""
        r, seen, differ = random.Random(11), collections.Counter(), 0
        for n in range(70):
            on, vol, px, state, sec = r.choice((None, 0, 60)), r.choice((0.05, 0.1, 0.2)), 100.0, 0.5, 0.0
            ticks, minutes, restarts = [], [], []
            tr = op.Trace(head(t_on=0.0, again=1, at={"mk": [None, 0.0, -0.1, 40.0], "on": on}))
            tr.add({"cuts": CUTS})
            while sec < 14400:
                sec = round(sec + r.choice((19.0, 19.03, 20.0, 45.0 if r.random() < 0.9 else 600.0)), 2)
                if r.random() < 0.004:
                    restarts.append(sec)
                    tr.add({"restart": 1})
                state = 0.96 * state + r.gauss(0, 0.2)
                if r.random() < 0.5:
                    sc = round(0.7 + state, 5)
                    late = sc > CUTS[1] and r.random() < 0.2
                    minutes.append((sec, sc > CUTS[1], sc, late))
                    tr.add(dict({"v": [sec, int(sc > CUTS[1]), 1, 5, sc, 0.5, 0.5, 0.5], "mk": None}, **({"late": 1} if late else {})))
                    if r.random() < 0.05:                                                                  # 그 분의 호가는 못 읽었다
                        continue
                px = round(px * (1 + r.gauss(0, vol) / 100), 2)
                ask = round(px + r.choice((0.1, 0.1, 0.1, 0.6)), 2)                                        # 0.6% 는 살 수 있는 한도 밖이다
                ticks.append((sec, px, ask))
                tr.add([sec, px, ask, 1.0, 1.0, 1.0, 1.0, 0, None])
            row = tr.row()
            self.assertEqual({k: len(x) for k, x in row["again"].items()}, {k: 1 + (k in op.FRESH) for k in op.CHAINS})
            self.assertNotIn("buy", row)                                                                   # 사는 조건이 볼 것(by)이 적히기 전의 것은 견줄 수 없다
            for k in op.CHAINS:
                for fresh in (False, True)[:1 + (k in op.FRESH)]:
                    want = again_by_hand(k, fresh, ticks, minutes, row["out"][k][::2], on, restarts) if k in row["out"] else []
                    self.assertEqual(row["again"][k][fresh], want, (n, k, fresh))
                    seen.update((k, x[3]) for x in want)
                differ += row["again"][k][0] != row["again"][k][-1]
        self.assertEqual({k: {why for name, why in seen if name == k} for k in op.CHAINS}, dict({k: {"stop", "turn", "end"} | ({"even"} if "keep" in op.RULES[k][1] else {"keep"} if "guard" in op.RULES[k][1] else set()) for k in op.CHAINS},
                                                                                                s10step={"stop", "turn", "even", "end", "weak"}))
        self.assertGreater(min(seen[k, "turn"] + seen[k, "stop"] for k in op.CHAINS), 50)
        self.assertGreater(differ, 60)
        for minute, want in ((239, [[14340.0, 98.1, 14400.0, "end", round(100 * (98.0 * 0.9995 / (98.1 * 1.0005) - 1), 4), 14340.0, 1.5]]), (240, [])):      # 4시간이 되는 그 읽기에는 사지 않는다
            tr = op.Trace(head(t_on=0.0, again=1))
            tr.add({"cuts": CUTS})
            for k in range(1, 241):
                tr.add({"v": [60.0 * k, int(k >= minute), 1, 5, 1.5 if k >= minute else 0.6, 0.5, 0.5, 0.5], "mk": None})
                tr.add([60.0 * k, 98.0, 98.1, 1.0, 1.0, 1.0, 1.0, 0, None])
            self.assertEqual(tr.row()["again"], {k: [want] * (1 + (k in op.FRESH)) for k in op.CHAINS})
        self.assertNotIn("again", op.Trace(head(again=1), {"old": op.RULES["old"]}).row())                 # 따라갈 것이 없으면 머리의 표시도 옮기지 않는다
        self.assertNotIn("again", op.Trace(head()).row())                                                  # 앞 판이 적기 시작한 것은 급등한 뒤인 분이 적혀 있지 않아 이어 가지 않는다

    def test_buying_under_a_condition_is_followed_from_the_first_signal(self):
        """제3세션 12/29 "즉시 매수와 1·3·5분 지연 매수", "세 조건을 동시에 적용한 결과": 처음 신호가 조건에 안 맞으면 맞는 분에 사고, 다시 살 때도 맞아야 사고, 몇 분 뒤에 사는 것까지 — 분마다 따로 센 것과 같다."""
        r, seen = random.Random(23), collections.Counter()
        for n in range(90):
            on, vol, px, state, sec = r.choice((None, 0, 60, 200, 400)), r.choice((0.05, 0.1, 0.2)), 100.0, 0.9, 0.0
            look = lambda: [r.choice((None, -0.5, 0.0, 0.4)), int(r.random() < 0.3), r.choice((None, -0.2, 0.0, 0.1))]
            by0, pct0 = look(), r.choice((0.1, 0.3))
            tr = op.Trace(head(kind="signal", t_on=0.0, again=1, bb=round(100 - pct0, 2), by=by0, sig={"score": 1.25}, at={"mk": [None, 0.0, -0.1, 40.0], "on": on}))
            tr.add({"cuts": CUTS})
            ticks, minutes, restarts = [], [], []
            while sec < 14400:
                sec = round(sec + r.choice((57.0, 60.0, 63.0)), 2) if r.random() < 0.9 else round(sec + 20.0, 2)      # 거의 읽기마다 한 분
                if r.random() < 0.004:
                    restarts.append(sec)
                    tr.add({"restart": 1})
                state = 0.8 * state + r.gauss(0, 0.45)
                if r.random() < 0.95:
                    lit, late, hot, ok = 0.7 + state > CUTS[1], r.random() < 0.1, r.random() < 0.1, r.random() < 0.9
                    late, hot, ok = lit and late, hot and not lit, ok or lit                                # 급등한 뒤(신호가 켜진 분) · 신호는 꺼졌지만 급등한 채 · 직전 조건에 맞나
                    by = look() if lit else None
                    minutes.append((sec, lit, round(0.7 + state, 5), late, hot, ok, by))
                    tr.add(dict({"v": [sec, int(lit), int(ok), 5, round(0.7 + state, 5), 0.5, 0.5, 0.5], "mk": None}, **{k: v for k, v in (("late", int(late)), ("hot", int(hot)), ("by", by)) if v}))
                    if r.random() < 0.05:
                        continue
                px = round(px * (1 + r.gauss(0, vol) / 100), 2)
                ask = round(px + r.choice((0.1, 0.1, 0.3, 0.6)), 2)
                ticks.append((sec, px, ask))
                tr.add([sec, px, ask, 1.0, 1.0, 1.0, 1.0, 0, None])
            row, quote = tr.row(), {t: (bb, ask) for t, bb, ask in ticks}
            pct = lambda t: 100 * (quote[t][1] - quote[t][0]) / (sum(quote[t]) / 2)
            runs, prev = {}, 0.0 if on is None else -on                                                     # {분: 그때 켜져 있는 신호가 켜진 초}
            for i, m in enumerate(minutes):
                cold = any((minutes[i - 1][0] if i else 0) < x <= m[0] for x in restarts)
                prev = None if not m[1] else m[0] if cold or prev is None or (not i and on is None) else prev
                runs[m[0]] = prev
            fits = lambda k, by, p: all({"up": by[0] is not None and by[0] >= 0, "calm": not by[1], "tight": p <= 0.2, "low": by[2] is not None and by[2] >= 0}[c] for c in op.BUYS[k][1])
            self.assertEqual(list(row["buy"]), list(op.BUYS))
            fair = {m[0] for m in minutes if m[0] in quote and pct(m[0]) <= 0.5}
            good = [m for m in minutes if m[1] and not m[3] and m[0] in fair]                               # 켜져 있는 신호로 살 수 있던 분
            start = 0.0 if on is None else -on
            for k, (_name, _need, wait, still) in op.BUYS.items():
                first = fits(k, by0, op.wide(row)) and (on or 0) >= 60 * wait - 10
                known, due = {} if first else {start: (0.0, 1.25)}, {}                                      # known = {신호가 켜진 초: (그것을 본 초, 점수)}, due = {그 뒤 wait 분이 지나 사는 분: (점수, 켜진 초)}
                for m in good:
                    if runs[m[0]] != start:
                        known.setdefault(runs[m[0]], (m[0], m[2]))
                for run, (at, score) in known.items() if wait and not still else ():
                    for m in minutes:
                        if max(at, run + 60 * wait - 10) <= m[0] <= run + 60 * wait + 70 and m[0] in fair and m[5] and not m[3] and not m[4]:      # 살 수 없는 분이면 한 분만 더 본다
                            due.setdefault(m[0], (score, run))
                            break
                sold, net, legs = (row["out"]["s10"][0], row["out"]["s10"][2], []) if first else (0.0, 1.0, [])
                lost = sold if net <= 0 else -1e18
                for m in minutes:
                    t, buy = m[0], None
                    if t < sold or t >= 14400:
                        continue
                    if m in good and t - runs[t] >= 60 * wait - 10 and (wait or fits(k, m[6], pct(t))) and not (k == "fresh" and runs[t] < lost):
                        buy = m[2], runs[t]
                    buy = buy or due.get(t)
                    if not buy:
                        continue
                    ask, after = quote[t][1], [(x - t, bb) for x, bb, _ask in ticks if x > t]
                    cold = max([x for x in restarts if x <= t], default=None)
                    end = by_hand("s10", op.RULES["s10"][1], ask, after, [(x[0] - t, x[1], x[2]) for x in minutes if cold is None or x[0] >= cold], None, [x - t for x in restarts if x > t])
                    dt, why, bb = end or ((after[-1][0], "end", after[-1][1]) if after else (0.0, "end", quote[t][0]))
                    sold, net = round(t + dt, 2) if why != "end" else 1e9, round(100 * (bb * 0.9995 / (ask * 1.0005) - 1), 4)
                    legs.append([t, ask, round(t + dt, 2), why, net, buy[1], round(buy[0], 4)])
                    lost = sold if net <= 0 else lost
                    seen[k, "켜진 채" if m in good else "꺼진 뒤"] += 1
                self.assertEqual(row["buy"][k], [int(first), legs], (n, k))
                seen[k, "처음" if first else "나중"] += 1
        self.assertGreater(min(seen[k, "켜진 채"] for k in op.BUYS), 100, seen)
        self.assertEqual({k for k in op.BUYS if seen[k, "꺼진 뒤"]}, {"w1", "w3", "w5"})
        self.assertGreater(min(seen[k, "꺼진 뒤"] for k in ("w1", "w3", "w5")), 50, seen)
        self.assertEqual({k for k in op.BUYS if not seen[k, "나중"]}, {"fresh"})

    def test_both_together_sell_at_whichever_comes_first(self):
        """합친 넷 = 산 값에서 −1% 가 되는 것과 그 짝(be · beoff · beoff30 · step) 가운데 먼저. 둘 다 같은 때면 까닭은 손절이다."""
        r, first = random.Random(3), collections.Counter()
        for n in range(120):
            px, path = 100.0, []
            for _ in range(721):
                px = round(px * (1 + r.gauss(0, 0.12) / 100), 2)
                path.append(px)
            scores = [r.choice((0.2, 0.6, 0.95)) for _ in range(241)]
            out = self.walk(lambda m: path[round(m * 3)], lambda k: scores[k]).out
            stop = next(([20 * i, "stop", round(100 * (bb * 0.9995 / 100.05 - 1), 4)] for i, bb in enumerate(path) if i and bb <= 99.0), [1e9])
            for both, one in (("s10be", "be"), ("s10beoff", "beoff"), ("s10beoff30", "beoff30"), ("s10step", "step")):
                self.assertEqual(out[both], stop if stop[0] <= out[one][0] else out[one], (n, both))
                first[both, "stop" if stop[0] <= out[one][0] else out[one][1]] += 1
        self.assertGreater(min(first["s10" + one, why] for one in ("be", "beoff", "beoff30", "step") for why in ("stop", "even", "turn")), 5, first)

    def test_how_a_turn_is_seen(self):
        """5초마다 읽은 매수 1호가 → 몇 번째 읽기에 얼마에 파나. 산 값 1000(한 칸 1원): +0.2% = 1002, +0.5% = 1005. 끝 값이 그대로 이어진다."""
        def go(path, entry=1000.0, scores=lambda k: 0.6):
            at = lambda n: path[min(n, len(path)) - 1]
            out = self.walk(lambda m: at(round(m * 12)), scores, step=5, off=True, entry=entry, paid=entry * 1.0005).out
            return {k: (round(out[k][0] / 5), at(round(out[k][0] / 5))) if out[k][1] == "turn" else out[k][1] for k in ("now",) + BEND}
        top = [1007.0] * 3
        self.assertEqual(go([1003.0] + top + [1003.0, 1006.0, 1007.0, 1008.0]),                            # 한 번 깜빡였다. 나머지는 10분째 새 고점이 없을 때
                         {"now": (5, 1003), "h60": (128, 1008), "turn": (128, 1008), "turn0": (128, 1008), "arm": (5, 1003)})
        self.assertEqual(go(top + [1003.0]), {"now": (4, 1003), "h60": (16, 1003), "turn": (16, 1003), "turn0": (16, 1003), "arm": (4, 1003)})      # 60초 동안 못 돌아왔다
        self.assertEqual(go(top + [1003.0, 1005.0, 1002.0]),                                               # 올라오다 말고 저점을 깼다. 1005 는 0.3% 안이라 h60 은 다시 센다
                         {"now": (4, 1003), "h60": (18, 1002), "turn": (6, 1002), "turn0": (6, 1002), "arm": (4, 1003)})
        self.assertEqual(go(top + [1003.0, 1002.0, 1003.0, 1002.0, 1001.0])["turn0"], (8, 1001))           # 올라온 적 없이 더 내린 것 · 저점에 다시 닿은 것은 깬 것이 아니다
        up = top + [1003.0, 1005.0, 1007.0, 1010.0, 1010.0, 1010.0, 1006.0, 1008.0, 1005.0]                # 꼭대기를 되찾으면 처음부터, 다음 꼭대기에서 실패하면 판다
        self.assertEqual({k: go(up)[k] for k in ("now", "turn", "turn0")}, {"now": (4, 1003), "turn": (12, 1005), "turn0": (12, 1005)})
        self.assertEqual(go(top + [1003.0, 1005.0, 1007.0, 1010.0, 1010.0, 1010.0, 1006.0, 1005.0])["turn"], (22, 1005))        # 앞 꼭대기에서 올라왔던 것은 잊는다: 새로 꺾인 뒤로는 올라온 적이 없다
        self.assertEqual(go(top + [1001.0]), {"now": "time", "h60": "time", "turn": "time", "turn0": (16, 1001), "arm": (4, 1001)})                 # +0.2% 밑으로 한꺼번에
        self.assertEqual(go(top + [1000.0]), {"now": "time", "h60": "time", "turn": "time", "turn0": (4, 1000), "arm": (4, 1000)})                  # 0.6% 넘게 빠졌다
        self.assertEqual({k: go([1010.0] * 3 + [1003.0])[k] for k in ("h60", "turn")}, {"h60": (4, 1003), "turn": (4, 1003)})
        self.assertEqual(go([1001.0, 1001.0, 1020.0, 1001.0]), {"now": "time", "h60": "time", "turn": "time", "turn0": "time", "arm": (4, 1001)})   # 한 번 튄 값은 꼭대기가 아니다
        self.assertEqual(go([1004.0] * 3 + [1000.0]), dict.fromkeys(("now",) + BEND, "time"))           # +0.5% 에 못 갔다
        self.assertEqual(go([33.8] * 3 + [33.6], 33.6)["turn0"], (16, 33.6))                               # 꼭 두 칸(33.8 − 0.2 = 33.599…)
        self.assertEqual(go([302.0] * 3 + [301.0], 300.0), {"now": (4, 301), "h60": (16, 301), "turn": "time", "turn0": "time", "arm": (4, 301)})   # 한 칸(0.33%)뿐이다
        self.assertEqual(go([1003.0] * 12 + top + [1002.0], scores=lambda k: 0.95 if k <= 3 else 0.6), dict.fromkeys(("now",) + BEND, (48, 1002)))   # 사는 신호가 꺼질 때까지 둔다

    def test_what_was_not_read_is_not_counted_as_time_below(self):
        """제3세션 12/27: 꺾인 값을 두 번 읽었을 뿐인데 사이가 65초 비어 '1분 이어졌다' 로 쳤다. 20초 넘게 비면 비고 난 뒤부터 다시 센다."""
        def go(name, *seen):
            eye = op.Eye(dict(op.BASE, **op.RULES[name][1]), 1000.0)
            return [eye.see(sec, bb) for sec, bb in seen]
        top, low = [(5, 1007.0), (10, 1007.0), (15, 1007.0)], [(20, 1003.0)]
        after = [(85 + 5 * k, 1003.0) for k in range(13)]                                                  # 85 ~ 145초
        for name in ("h60", "turn", "turn0"):
            self.assertEqual(go(name, *top + low + after), [False] * 16 + [True], name)
            self.assertEqual(go(name, *top + low + [(40, 1003.0), (60, 1003.0), (80, 1003.0)]), [False] * 6 + [True], name)       # 꼭 20초는 빈 것이 아니다
            self.assertEqual(go(name, *top + low + [(85, 1000.0)]), [False] * 4 + [True], name)            # 0.6% 넘게 빠졌으면 기다리지 않는다
        self.assertEqual(go("turn", *top + low + [(25, 1005.0), (85, 1002.0)]), [False] * 5 + [True])      # 올라왔다가 저점을 깬 것은 비었어도 사실이다
        self.assertEqual(go("turn", (5, 1007.0), (10, 1007.0), (75, 1003.0), (80, 1003.0), (85, 1000.0)), [False] * 5)            # 빈 자리를 건너 세 번을 잇지 않는다: 1007 은 아직 꼭대기가 아니다
        self.assertEqual(go("turn", (5, 1007.0), (75, 1007.0), (80, 1007.0), (85, 1007.0), (90, 1000.0)), [False] * 4 + [True])

    def test_the_size_of_one_step(self):
        for px, want in ((1234000, 1000), (600000, 500), (249000, 100), (70000, 50), (31190, 10), (6200, 5), (3119, 1), (895, 1), (100, 1), (99.9, 0.1), (10, 0.1), (5.88, 0.01), (1, 0.01),
                         (0.987, 0.001), (0.0123, 0.0001)):
            self.assertAlmostEqual(op.step_of(px), want, places=9, msg=px)

    def test_the_three_asked_about_on_the_day_it_started(self):
        """2026-12-27 SAHARA 둘. 5.88 에 사서 5.90(+0.34%)까지 간 것과, 5.76 에 사서 5.75 를 넘지 못한 것. 둘 다 그대로 내려와 −2% 에 끝났다."""
        def go(entry, path, scores=lambda k: 0.6):
            out = self.walk(lambda m: path[min(int(m), len(path) - 1)], scores, entry=entry, paid=entry * 1.0005).out
            return {k: [out[k][0] // 60, out[k][1]] for k in ("now", "f1", "low", "never")}
        up = go(5.88, [5.87, 5.90, 5.89, 5.88, 5.87, 5.82, 5.80, 5.76, 5.70])
        self.assertEqual(up, {"now": [7, "stop"], "f1": [7, "stop"], "low": [3, "turn"], "never": [7, "stop"]})     # 본전에는 갔던 것이라 never 는 듣지 않는다
        down = go(5.76, [5.74, 5.75, 5.74, 5.73, 5.72, 5.71, 5.70, 5.66, 5.64, 5.60])
        self.assertEqual(down, {"now": [8, "stop"], "f1": [8, "stop"], "low": [3, "turn"], "never": [6, "weak"]})    # 5.70 = −1.04%
        thin = go(100.0, [100.0, 100.42, 100.11, 100.05, 99.5, 98.9, 97.9])
        self.assertEqual(thin, {"now": [6, "stop"], "f1": [2, "turn"], "low": [2, "turn"], "never": [6, "stop"]})    # +0.1% 와 +0.2% 사이에서 꺾인 것만 f1 이 다르다

    def test_never_reached_break_even(self):
        for top, want in ((100.09, "weak"), (100.1, "stop"), (100.3, "stop")):                                       # 본전 = +0.1%(양쪽 수수료)
            self.assertEqual(self.walk(lambda m: top if m < 1 else 99.0 if m < 30 else 97.0, lambda k: 0.6).out["never"][1], want)
        for bb, want in ((99.0, "weak"), (99.01, "time")):
            self.assertEqual(self.walk(lambda m: bb, lambda k: 0.6).out["never"][1], want)
        out = self.walk(lambda m: 99.5 if m < 2 else 99.0, lambda k: 0.95 if k <= 20 else 0.6).out                   # 사는 신호가 켜져 있는 동안은 둔다(21분째에 꺼진다)
        self.assertEqual((out["never"][:2], out["low"][:2]), ([1260, "weak"], [1260, "turn"]))

    def test_the_reason_for_buying_is_gone(self):
        """제3세션 12/28: 산 지 3분이 지났고, 사는 신호가 꺼졌고, −0.7% 밑에서 산 뒤의 가장 낮은 값을 새로 쓰면 판다."""
        go = lambda path, scores=lambda k: 0.6, **more: self.walk(path, scores, **more).out["gone"][:2]
        self.assertEqual(go(lambda m: 100.0 if m < 10 else 99.31 if m < 20 else 99.3 if m < 30 else 99.2), [1200, "weak"])          # 99.31 = −0.69%
        self.assertEqual([go(lambda m: 99.8 if m < k else 99.1) for k in (0, 2.6, 3, 5)], [[14400, "time"], [14400, "time"], [180, "weak"], [300, "weak"]])      # 3분 앞에 떨어져 그대로 머문 것은 새로 낮아진 것이 아니다
        self.assertEqual(go(lambda m: 99.0 if m < 1 else 99.9 if m < 20 else 99.05 if m < 30 else 98.9), [1800, "weak"])            # 되튀었다가 다시 내려와도, 앞의 저점(99.0)을 깨야 판다
        falls = lambda m: 100.0 - 0.1 * m                                                                                          # 신호가 12분째까지 켜져 있다(13분에 꺼졌다고 안다): 그동안은 둔다
        self.assertEqual((go(falls), go(falls, lambda k: 0.95 if k <= 12 else 0.6)), ([420, "weak"], [780, "weak"]))
        self.assertEqual(go(lambda m: 101.0 if m < 5 else 99.3), [300, "weak"])                                # 한 번 올랐던 것이라도 듣는다(never 와 다른 점)
        holo = [50.5, 50.4, 50.2, 50.0, 49.8, 49.6, 49.4, 49.3]                                                                    # 2026-12-27 밤 HOLO 와 비슷한 길
        out = self.walk(lambda m: holo[min(int(m), 7)], lambda k: 0.6, entry=50.5, paid=50.5 * 1.0005).out
        self.assertEqual([out[k][:2] for k in ("now", "s10", "never", "gone")], [[360, "stop"], [240, "stop"], [240, "weak"], [180, "weak"]])

    # ---------------------------------------------------------------- 본전 지키기 (제3세션 12/28)
    KEEP = ("be", "beoff", "beoff30", "below", "be3", "be3off", "step")

    def test_what_was_up_and_came_back_to_even(self):
        """본전 = 산 값 +0.1%(양쪽 수수료). 꼭대기에서 팔았으면 0.2%(또는 0.3%) 남았던 것 = 산 값 +0.3%(+0.4%)까지 간 것."""
        def go(path, scores=lambda k: 0.6, step=5, **more):
            """5초마다 읽은 값. 끝 값이 그대로 이어진다 → {파는 법: 몇 번째 읽기에 본전 밑이라 팔았나, 아니면 까닭}."""
            at = lambda n: path[min(n, len(path)) - 1]
            out = self.walk(lambda m: at(round(m * 12)), scores, step=step, **more).out
            return {k: round(out[k][0] / 5) if out[k][1] == "even" else out[k][1] for k in self.KEEP}
        never = dict.fromkeys(self.KEEP, "time")
        # 신호는 1분째(12번째 읽기)에 꺼졌다고 안다. 30초 = 꺼진 것을 안 뒤로 여섯 번. 점수가 아래 경계 밑이고 산 뒤의 가장 낮은 값을 새로 쓰는 것은 13번째부터
        self.assertEqual(go([100.4, 100.1] + [100.0] * 9 + [99.95, 99.9], lambda k: 0.2), {"be": 3, "beoff": 12, "beoff30": 18, "below": 12, "be3": 3, "be3off": 12, "step": 12})
        self.assertEqual(go([100.4, 100.1] + [100.0] * 11 + [99.95], lambda k: 0.2)["below"], 14)          # 저점을 새로 쓸 때까지
        self.assertEqual(go([100.4, 100.1] + [100.0] * 9 + [99.95, 99.9])["below"], "time")                # 점수가 아래 경계보다 위다
        self.assertEqual(go([100.4] * 12 + [100.05] * 3 + [100.1] + [100.05])["beoff30"], 23)                 # 13번째에 내려왔다가 16번째에 본전을 되찾았다: 17번째부터 다시 30초
        self.assertEqual({k: v for k, v in go([100.3] * 12 + [100.05]).items() if v != "time"}, {"be": 13, "beoff": 13, "beoff30": 19, "step": 13})      # +0.3% 까지만 갔다
        self.assertEqual(go([100.29] * 12 + [100.05]), never)                                              # 꼭대기가 모자라다
        self.assertEqual(go([100.4] * 12 + [100.1]), never)                                                # 본전에 꼭 닿은 것은 밑이 아니다
        on = go([100.4] * 12 + [100.05], lambda k: 0.95 if k <= 20 else 0.6)                               # 20분째까지 켜져 있다가 21분째(252번째)에 꺼진 것을 안다
        self.assertEqual(on, {"be": 13, "beoff": 252, "beoff30": 258, "below": "time", "be3": 13, "be3off": 252, "step": 252})
        sahara = go([5.78, 5.80, 5.79, 5.78, 5.77, 5.75, 5.70, 5.67], entry=5.78, paid=5.78 * 1.0005, scores=lambda k: 0.2)      # +0.35% 까지 갔다가 −1.9% 까지. 한 칸이 0.17%
        self.assertEqual((sahara["be"], sahara["be3"]), (4, "time"))                                       # 수수료를 빼면 +0.25% 라 +0.3% 짜리는 듣지 않는다

    def test_thirty_seconds_are_counted_from_when_the_signal_is_known_to_be_off(self):
        """제3세션 12/28 밤: 본전 밑에 10초부터 있었고 신호는 60초에 꺼졌다. '신호가 꺼진 채 30초' 면 90초인데 60초에 판 것으로 적었다. 신호가 다시 켜지거나, 모르게 되거나, 못 읽은 사이가 있으면 다시 센다."""
        def go(lit, skip=(), more=()):
            """lit = {초: 신호가 켜졌나}. 5초에 +0.5%, 10초부터 본전 밑."""
            tr = op.Trace(head(t_on=0.0, again=1, at={"mk": [None, 0.0, 0.0, 0.0], "on": 0}))
            tr.add({"cuts": CUTS})
            for sec in range(5, 900, 5):
                if sec in lit:
                    tr.add({"v": [float(sec)] + ([int(lit[sec]), 1, 5, 1.5 if lit[sec] else 0.6, 0.5, 0.5, 0.5] if lit[sec] is not None else []), "mk": None})
                if sec in more:
                    tr.add({"restart": 1})
                if sec not in skip:
                    tr.add([float(sec), 100.5 if sec == 5 else 100.05, 100.1, 1.0, 1.0, 1.0, 1.0, 0, None])
            self.assertEqual(tr.out["beoff30"], tr.out["s10beoff30"])
            return tr.out["beoff30"][:2], tr.out["beoff"][0]
        self.assertEqual(go({60: False}), ([90.0, "even"], 60.0))
        self.assertEqual(go({60: False, 75: True, 120: False}), ([150.0, "even"], 60.0))                   # 다시 켜졌다가 꺼졌다
        self.assertEqual(go({60: False}, skip=range(70, 95, 5)), ([125.0, "even"], 60.0))                  # 65초 다음이 95초다: 그 사이를 모르므로 95초부터
        self.assertEqual(go({60: False}, skip=range(70, 85, 5)), ([90.0, "even"], 60.0))                   # 꼭 20초는 이어진 것이다
        self.assertEqual(go({60: False, 200: False}, more=(75,)), ([230.0, "even"], 60.0))                 # 다시 띄워 신호를 모르게 됐다

    def test_stops_of_every_width(self):
        """저마다 산 값에서 꼭 그만큼 내려온 읽기에 판다. 신호가 켜져 있어도."""
        for k, width in (("s07", 0.7), ("s08", 0.8), ("s10", 1.0), ("s12", 1.2), ("s15", 1.5), ("now", 2.0)):
            for down, want in ((width, [600, "stop"]), (width - 0.01, [14400, "time"])):
                self.assertEqual(self.walk(lambda m: 100.3 if m < 10 else round(100.0 - down, 2), lambda n: 0.95).out[k][:2], want, (k, down))
        self.assertEqual(list(op.STOPS), ["now", "s15", "s12", "s10", "s08", "s07", "stage", "s10be"])
        self.assertEqual([op.STOPS[k] for k in ("s07", "s08", "s10", "s12", "s15")], [op.RULES[k][0].split(" ")[1] for k in ("s07", "s08", "s10", "s12", "s15")])      # 적힌 폭과 쓰는 폭

    def test_a_stop_that_widens_once_break_even_was_reached(self):
        """제3세션 12/28 밤의 단계별: 본전(산 값 +0.1%)에 못 가 봤으면 −0.8%, 가 봤으면 −1%, 수수료를 빼고 +0.2% 넘게 갔으면(산 값 +0.3%) 본전에서. 꺾이면 파는 것은 그대로다."""
        go = lambda *path, on=0.95: self.walk(lambda m: path[min(int(m) // 10, len(path) - 1)], lambda k: on).out["stage"][:2]
        self.assertEqual([go(99.5, 99.21), go(99.5, 99.2), go(100.09, 99.2), go(100.1, 99.2), go(100.1, 99.01), go(100.1, 99.0), go(100.29, 99.2)],
                         [[14400, "time"], [600, "stop"], [600, "stop"], [14400, "time"], [14400, "time"], [600, "stop"], [14400, "time"]])
        self.assertEqual([go(100.3, 100.1, 100.09), go(100.3, 99.0), go(100.3, 98.0)], [[1200, "even"], [600, "stop"], [600, "stop"]])      # 신호가 켜져 있어도 본전에서
        self.assertEqual([go(101.0, 100.6), go(101.0, 100.6, on=0.6)], [[14400, "time"], [600, "turn"]])   # +0.2% 위에서는 지금처럼: 신호가 켜져 있으면 두고, 꺼졌으면 0.3% 꺾일 때

    def seen(self, path, scores=lambda k: 0.6, off=True, **more):
        """5초마다 읽은 매수 1호가(산 값 100, 한 칸 0.1 원 꼴의 값으로 적는다. 끝 값이 그대로 이어진다) → {파는 법: (몇 번째 읽기에, 얼마에, 까닭)}. 4시간이 다 돼 판 것은 까닭만."""
        at = lambda n: path[min(n, len(path)) - 1]
        out = self.walk(lambda m: at(round(m * 12)), scores, step=5, off=off, **more).out
        return {k: (round(v[0] / 5), at(round(v[0] / 5)), v[1]) if v[1] != "time" else "time" for k, v in out.items()}

    def test_a_turn_is_seen_below_the_price_paid_too(self):
        """사용자 12/29 "손실이 나면 꺾임을 감지하지 않습니다": 처음부터 내리거나 본전 언저리에서 꺾인 것은, 신호가 꺼진 채 꼭대기에서 0.3% 넘게(두 칸 넘게) 내려왔다가 되오르다 말고 저점을 깨면 판다.
        되오른 적 없이 0.6% 넘게 빠져도. 몇 분이 지났는지는 보지 않는다. 위쪽은 지금처럼, +0.2% 를 넘었던 것은 본전에서, 신호가 켜져 있어도 −1% 에는."""
        go = lambda path, **more: self.seen([round(x * 10, 1) for x in path], entry=1000.0, paid=1000.5, **more)["s10fail"]      # 한 칸 1원 = 0.1%
        top = [99.9] * 3                                                                                    # 산 뒤 한 번도 산 값에 못 갔다
        self.assertEqual(go(top + [99.6, 99.7, 99.5]), (6, 995.0, "turn"))                                  # 되오르다 말고 저점을 깼다
        self.assertEqual(go(top + [99.6, 99.7, 99.6, 99.7, 99.6]), "time")                                  # 저점에 다시 닿은 것은 깬 것이 아니다. 몇 분이 지나도 그대로 둔다
        self.assertEqual(go(top + [99.6, 99.5, 99.4]), "time")                                              # 되오른 적이 없고, 0.6% 까지는 안 빠졌다
        self.assertEqual(go(top + [99.6, 99.5, 99.4, 99.3]), (7, 993.0, "turn"))                            # 되오른 적 없이 0.6% 넘게
        self.assertEqual(go(top + [99.7, 99.8, 99.65]), "time")                                             # 0.25% 는 꺾인 것이 아니다
        self.assertEqual(go(top + [99.6, 99.7, 99.9, 99.6, 99.5]), "time")                                  # 꼭대기를 되찾으면 처음부터: 새로 꺾인 뒤로는 되오른 적이 없다
        self.assertEqual(go(top + [99.6, 99.7, 99.9, 99.6, 99.7, 99.5]), (9, 995.0, "turn"))
        self.assertEqual(go([100.0] + [100.1] * 3 + [99.7, 99.8, 99.6]), (7, 996.0, "turn"))                # 본전(+0.1%)까지는 갔던 것도 같다
        self.assertEqual(go([100.3] * 3 + [100.1, 100.0]), (5, 1000.0, "even"))                             # 수수료를 빼고 +0.2% 를 넘었던 것은 본전 밑이면 바로
        self.assertEqual(go([100.7] * 3 + [100.3]), (4, 1003.0, "turn"))                                    # +0.2% 위에서는 지금처럼 꼭대기에서 0.3%
        lit = {"scores": lambda k: 0.95 if k <= 20 else 0.6, "off": False, "t_on": 0.0}                     # 20분째까지 신호가 켜져 있다가 21분째(252번째)에 꺼진 것을 안다
        self.assertEqual(go(top + [99.6, 99.7, 99.5], **lit), "time")                                       # 켜져 있는 동안은 두고, 꺼진 뒤 저점을 새로 깬 것이 없으면 그대로다
        self.assertEqual(go(top + [99.6, 99.7, 99.3], **lit), (252, 993.0, "turn"))                         # 꺼졌을 때도 0.6% 넘게 빠져 있다
        self.assertEqual(go(top + [99.6, 99.7, 99.0], **lit), (6, 990.0, "stop"))                           # −1% 는 켜져 있어도
        self.assertEqual(go(top + [99.6, 99.7, 99.5], off=False), "time")                                   # 신호를 아직 모른다(첫 1분): 일찍 팔 까닭이 아니다
        self.assertEqual(go(top + [99.6, 99.7, 99.3], off=False), (12, 993.0, "turn"))                      # 1분째에 꺼진 것을 안다
        coarse = self.seen([11.9] * 3 + [11.8, 11.9, 11.8, 11.7], entry=12.0, paid=12.0 * 1.0005)           # 한 칸이 0.83%: 두 칸(1.7%)이 되기 전에 −1% 가 먼저다
        self.assertEqual((coarse["s10fail"], coarse["s10low"]), ((4, 11.8, "stop"), (4, 11.8, "stop")))
        self.assertEqual(self.seen([33.8, 33.8, 33.8, 33.7, 33.8, 33.7, 33.6], entry=33.8, paid=33.8 * 1.0005)["s10fail"], "time")      # 한 칸이 0.3%: 두 칸 내려온 첫 읽기부터 지켜본다
        for k in ("turn", "turn0", "gone", "never"):                                                        # 앞의 것들은 이런 꺾임을 보지 못했다
            self.assertEqual(self.seen([x * 10 for x in top + [99.6, 99.7, 99.5]], entry=1000.0, paid=1000.5)[k], "time", k)

    def test_the_turn_used_for_profits_used_for_losses(self):
        """지금 이익 쪽에 쓰는 꺾임(신호가 꺼진 채 꼭대기에서 0.3%, 또는 10분째 새 고점 없음)을 산 값 밑에서도 똑같이. 손절은 −1%."""
        go = lambda path, **more: self.seen([round(x * 10, 1) for x in path], entry=1000.0, paid=1000.5, **more)
        got = go([99.9, 99.9, 99.6])
        self.assertEqual((got["s10low"], got["low"], got["s10"]), ((3, 996.0, "turn"), (3, 996.0, "turn"), "time"))
        self.assertEqual(go([99.9, 99.9, 99.7])["s10low"], (121, 997.0, "turn"))                            # 첫 읽기부터 10분
        self.assertEqual(go([99.9, 99.6], scores=lambda k: 0.95, off=False)["s10low"], "time")
        got = go([99.9, 98.9], scores=lambda k: 0.95, off=False)
        self.assertEqual((got["s10low"], got["low"]), ((2, 989.0, "stop"), "time"))
        self.assertEqual(go([99.9, 99.6], off=False)["s10low"], (12, 996.0, "turn"))                        # 1분째에 꺼진 것을 안다

    def test_the_higher_it_went_the_closer_the_stop(self):
        """제3세션 12/29: 꼭대기에서 팔았으면(수수료를 뺀 값) 0% 밑 → −0.8%, 0 ~ 0.2% → −0.5%, 0.2% 넘게 → 본전, 꺾이면 지금처럼. stage 는 본전에 닿으면 −1% 로 오히려 넓어졌다. 신호가 켜져 있어도 듣는다."""
        def go(top, then, on=0.95):
            out = self.walk(lambda m: top if m < 10 else then, lambda k: on).out
            return [out[k][1] if out[k][0] == 600 else out[k][0] for k in ("slim", "stage")]
        self.assertEqual([go(100.09, 99.21), go(100.09, 99.2)], [[14400, 14400], ["stop", "stop"]])
        self.assertEqual([go(100.1, 99.51), go(100.1, 99.5), go(100.29, 99.5), go(100.29, 99.51)], [[14400, 14400], ["stop", 14400], ["stop", 14400], [14400, 14400]])
        self.assertEqual([go(100.3, 100.1), go(100.3, 100.09)], [[14400, 14400], ["even", "even"]])
        self.assertEqual([go(101.0, 100.6), go(101.0, 100.6, 0.6)], [[14400, 14400], ["turn", "turn"]])

    def test_a_coin_that_rose_far_is_given_more_room(self):
        """제3세션 12/29: 수수료를 뺀 꼭대기 0.5 ~ 1% → 0.3%, 1 ~ 2% → 0.5%, 2% 넘게 → 0.8% 내려오면. step 은 2% 위에서 1.0% 다. 0.5% 에 못 갔으면 본전만 지킨다."""
        go = lambda top, then: [x if x == "time" else x[0] for x in (self.seen([top] * 3 + [then])[k] for k in ("slimup", "slim", "step"))]      # 몇 번째 읽기에. 121 = 10분째 새 고점이 없어서
        self.assertEqual([go(102.1, x) for x in (101.29, 101.28, 101.07)], [[121, 4, 121], [4, 4, 121], [4, 4, 4]])      # 0.79% · 0.80% · 1.01%
        self.assertEqual([go(101.1, x) for x in (100.6, 100.59)], [[121, 4, 121], [4, 4, 4]])               # 0.49% · 0.50%
        self.assertEqual([go(100.6, x) for x in (100.31, 100.29)], [["time"] * 3, [4, 4, 4]])               # 0.29% · 0.31%
        self.assertEqual(go(100.55, 100.22), ["time", 4, "time"])                                           # +0.45%: slim 은 지금처럼 0.3% 에 팔고, 나머지 둘은 본전까지 둔다

    def test_what_was_earned_is_kept_while_the_signal_is_on(self):
        """제3세션 12/29 낮: +0.5% 에 닿은 뒤 본전(k5) · +0.1%(k5p) · 거기에 +1% 부터는 꼭대기를 따라가며(climb) · 높이마다 정한 값(ladder). 신호가 켜져 있어도 듣고, 어느 것이나 −1% 에는 판다. 산 값 100, 수수료를 빼면 0.1 이 준다."""
        down = [100.9 - 0.1 * i for i in range(20)]                                                         # 꼭대기에서 한 칸씩 99.0 까지
        def go(top, scores=lambda k: 0.95, off=False):
            got = self.seen([1000.0] + [round(10 * x, 1) for x in [top] * 3 + [101.6] * (top > 101.6) + [101.5] * (top > 101.5) + [101.0] * (top > 101.0) + [x for x in down if x < top - 1e-9]],
                            scores, off, entry=1000.0, paid=1000.5, t_on=None if off else 0.0)
            return [(got[k][1], got[k][2]) for k in ("s10", "k5", "k5p", "climb", "ladder")]
        stop, even, keep = (990.0, "stop"), (1000.0, "even"), lambda px: (px, "keep")
        self.assertEqual(go(100.2), [stop] * 5)                                                             # +0.1%: 지킬 것이 없다
        self.assertEqual(go(100.5), [stop] * 4 + [keep(998.0)])                                             # +0.4%: 표만 −0.3% 에
        self.assertEqual(go(100.6), [stop, even] + [keep(1002.0)] * 3)                                      # +0.5%
        self.assertEqual(go(101.0), [stop, even] + [keep(1002.0)] * 3)                                      # +0.9%
        self.assertEqual(go(101.1), [stop, even, keep(1002.0)] + [keep(1005.0)] * 2)                        # +1.0%: 꼭대기에서 0.5%(100.59)
        self.assertEqual(go(102.1), [stop, even, keep(1002.0)] + [keep(1015.0)] * 2)                        # +2.0%: 0.8% 는 101.28 이지만 앞 칸의 끝(101.59)을 지킨다
        self.assertEqual(go(100.7, lambda k: 0.6, True), [(1003.0, "turn")] * 4 + [keep(1002.0)])           # 신호가 꺼져 있으면 지금처럼 꺾임에 먼저 판다. 표만 꺾임을 듣지 않는다
        eye = lambda top, *then: self.seen([round(10 * x, 1) for x in [top] * 3 + list(then)], entry=1000.0, paid=1000.5)["ladder"]
        self.assertEqual(eye(100.2, 99.8, 99.9, 99.7), (6, 997.0, "turn"))                                  # +0.2% 에 못 간 것만 상승 실패 감지로 판다: 되오르다 말고 저점을 깼다
        self.assertEqual(eye(100.4, 100.0, 100.1, 99.9, 99.8), (7, 998.0, "keep"))                          # 갔던 것은 저점을 깨도 정한 값(−0.3%)까지 둔다

    def test_not_knowing_the_signal_is_no_reason_to_sell_early(self):
        """제3세션 12/28: 산 지 155초에 다시 띄우자 켜져 있던 신호를 꺼졌다고 보아, 그대로면 +0.70% 인 것을 −0.90% 에 판 것으로 적었다. 모르는 동안은 일찍 팔지 않고, 꺼진 것을 알면 판다."""
        def go(restart, known=None, scores=lambda k: 0.95):
            """3분째까지 100, 거기서 1분에 0.4% 씩 7분째 98.4 까지 내렸다가 30분째 101. restart 초에 다시 띄우고, known 분째부터 다시 값을 낸다."""
            tr = op.Trace(head(t_on=0.0))
            tr.add({"cuts": CUTS})
            for sec in range(5, 14405, 5):
                minute = sec / 60.0
                if sec == restart:
                    tr.add({"restart": 1})
                if sec % 60 == 0:
                    tr.add({"v": [sec] + ([int(scores(minute) > CUTS[1]), 1, 5, scores(minute), 0.5, 0.5, 0.5] if not restart or sec < restart or minute >= known else []), "mk": None})
                bb = 100.4 if minute < 1 else 100.0 if minute < 3 else max(98.4, 100.0 - 0.4 * (minute - 3)) if minute < 10 else min(101.0, 98.4 + 0.13 * (minute - 10))
                tr.add([sec, round(bb, 4), round(bb, 4) + 0.1, 1.0, 1.0, 1.0, 1.0, 0, None])
            return {k: v[:2] for k, v in tr.out.items() if k not in ("be", "be3") and "stop" not in op.RULES[k][1]}      # 신호를 묻지 않고 파는 것들은 뺀다
        early = {k for k, (_n, more) in op.RULES.items() if set(more) & {"gauge", "bad", "soft", "never", "gone", "keep", "arm", "off"}} | {"f1"}
        whole = go(None)
        self.assertEqual({k: whole[k] for k in early if k in whole}, {k: whole["now"] for k in early if k in whole})      # 신호가 내내 켜져 있으면 모두 '지금처럼' 과 같다
        for restart in (155, 200, 400):
            out = go(restart, 35)
            self.assertEqual({k: v for k, v in out.items() if k in early}, {k: whole["now"] for k in early if k in whole}, restart)
            self.assertEqual(out["low"], [1435, "turn"])                                                   # +0.2% 위로 돌아온 첫 읽기. 거기서는 실제 매매처럼 모르는 것을 힘이 없는 것으로 본다
        off = go(155, 5, lambda minute: 0.95 if minute < 5 else 0.2)                                       # 5분째에 다시 값을 내니 꺼져 있다: 그때부터는 안다
        self.assertEqual((off["gone"], off["soft"], off["beoff"]), ([300, "weak"], [330, "weak"], [300, "even"]))
        self.assertEqual((off["never"], off["now"]), ([2400, "turn"], [2400, "turn"]))                     # 본전 위에 가 본 것이라 never 는 듣지 않는다
        self.assertGreater(off["g4"][0], 300)

    def test_step_by_step(self):
        """꼭대기가 (수수료를 뺀) 0.5% 를 넘어야 꺾임으로 팔고, 높을수록 더 내려올 때까지 둔다. 새 고점이 10분째 없어 파는 것은 지금 그대로."""
        go = lambda path: [round(v) if isinstance(v, float) else v for v in self.walk(lambda m: path[min(int(m), len(path) - 1)], lambda k: 0.6).out["step"][:2]]
        self.assertEqual(go([100.5, 100.5, 100.2]), [14400, "time"])                                       # +0.4%: 0.3% 꺾여도 본전 위면 둔다
        self.assertEqual(go([100.5, 100.5, 100.05]), [120, "even"])
        self.assertEqual(go([100.6, 100.6, 100.29]), [120, "turn"])                                         # +0.5% → 0.3%
        self.assertEqual((go([101.1, 101.1, 100.7]), go([101.1, 101.1, 100.7, 100.59])), ([620, "turn"], [180, "turn"]))             # +1% → 0.5%. 앞의 것은 첫 읽기(20초)부터 10분이 지난 뒤에
        self.assertEqual((go([102.1, 102.1, 101.2, 101.07]), go([102.1, 102.1, 101.2])), ([180, "turn"], [620, "turn"]))              # +2% → 1.0%
        self.assertEqual(go([99.9, 99.8, 99.7, 99.6, 99.3, 99.2]), [240, "weak"])                          # 본전에도 못 간 것은 gone 처럼

    def test_buying_only_what_is_seen_to_rise(self):
        """신호 뒤 5분 안에 매수 1호가가 본전(산 값 +0.1%)에 닿으면 그때의 매도 1호가에 산다. 못 닿으면 사지 않은 것(None), 끝까지 못 본 것이면 적지 않는다."""
        def go(prices, last=14400):
            tr = op.Trace(head())
            for sec in range(5, last + 1, 5):
                tr.add([sec, prices(sec), round(prices(sec) + 0.05, 2), 1.0, 1.0, 1.0, 1.0, 0, None])
            return tr.row().get("up", "없다")
        at = lambda n: lambda sec: 100.0 if sec < n else 100.1 if sec < n + 60 else 97.0
        net = round(100 * (97.0 * 0.9995 / (100.15 * 1.0005) - 1), 4)
        self.assertEqual(go(at(300)), {"sec": 300, "entry": 100.15, "fell": 1, "out": [360, "stop", net]})
        self.assertIsNone(go(at(305)))
        self.assertIsNone(go(lambda sec: 100.09))
        self.assertEqual(go(lambda sec: 100.0 if sec < 60 else 100.2)["out"][:2], [14400, "time"])         # 4시간은 신호부터 센다
        self.assertEqual(go(lambda sec: 100.0 if sec < 60 else 100.2, 7200), "없다")
        self.assertEqual([go(lambda sec: 100.1 if sec < n else 97.0)["fell"] for n in (1805, 1810)], [1, 0])         # 5초에 샀다. '떨어졌다' 는 30분 안의 것만

    def test_only_what_was_bought_after_the_rules_were_set_is_counted(self):
        """파는 법들 가운데 여럿이 12/27 · 12/28 아침에 판 것(SAHARA · HOLO · ZRO)을 보고 나온 생각이라, 그 뒤 12/28 09:00(KST)부터 산 것으로만 센다. raw 를 다시 돌려도 같다."""
        self.assertEqual(op.START, datetime.datetime(2026, 12, 28, tzinfo=datetime.timezone.utc).timestamp())
        rows = [{"id": "a%d" % i, "t": t, "m": M} for i, t in enumerate((op.START - 0.1, op.START, op.START + 5, 5.0))]
        self.assertEqual(op.visible(rows[::-1], 0), (rows[1:3], 0))
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(list(op.each(td)), [])
            ob.append_lines(os.path.join(td, "whatif.jsonl"), rows + rows[2:3])                            # 같은 번호는 한 번만
            with open(os.path.join(td, "whatif.jsonl"), "a", encoding="utf-8") as f:
                f.write('{"id": "x"}\n[]\n\n{"id": "y", "t": 1.9e9, "k": \n{"t": 1.9e9, "m": 1}\n{"id": "z", "t": 1.9e9, "m": 1}\n{"id": "w", "t": 19')
            self.assertEqual([r["id"] for r in op.each(td)], ["a1", "a2", "z"])
            self.assertEqual([r["id"] for r in op.each(td, op.START + 5)], ["a2", "z"])

    def test_how_far_it_went_and_what_came_after(self):
        path = lambda m: 100.0 - 0.1 * m if m <= 12 else 98.8 + 0.1 * (m - 12) if m <= 32 else 100.8       # 12분에 −1.2%, 32분에 +0.8%
        row = self.walk(path, lambda k: 0.6).row()
        self.assertEqual((row["worst"], row["best"], row["hole"], row["n"]), ([720, -1.2], [1920, 0.8], 20.0, 720))
        self.assertEqual(sorted(row["lv"]), ["-0.5", "-1", "0.5"])
        self.assertEqual((row["lv"]["-1"], row["lv"]["0.5"]), ([600, 0.8], [1740, 0.5]))                   # −1% 까지 갔다가 그 뒤 +0.8% 까지 돌아왔다
        self.assertEqual((row["marks"]["5"], row["marks"]["240"]), (round(100 * (99.5 * 0.9995 / 100.05 - 1), 4), round(100 * (100.8 * 0.9995 / 100.05 - 1), 4)))
        self.assertEqual(sorted(map(int, row["marks"])), list(op.MARKS))
        self.assertEqual(row["soon"], {"1": [-0.0333, -0.1], "3": [-0.0333, -0.3], "5": [-0.0333, -0.5], "15": [-0.0333, -1.2], "30": [0.6, -1.2]})      # 첫 읽기(20초)가 −0.03%

    def test_a_return_after_both_had_sold_is_told_apart(self):
        """제3세션 12/28 이 넣어 본 값들(1,000원에 산 것): 지금 방식도 980원에 이미 판 뒤에 오른 것까지 '다시 올랐다' 로 셌고, 998원에 머문 것은 지금 방식이 나은데 세지 않았다."""
        def go(*prices, last=None):
            tr = op.Trace(head(entry=1000.0, paid=1000.5, bb=999.0, ba=1000.0))
            for sec in range(5, 14405, 5):                                                                 # 5분에 하나씩, 마지막 값은 4시간까지
                bb = float(last if last and sec == 14400 else prices[min(sec // 300, len(prices) - 1)])
                tr.add([sec, bb, bb + 1, 1.0, 1.0, 1.0, 1.0, 0, None])
            return tr.row()
        for prices, cut, now, want in (((1000, 990, 980, 1002), -1.1, -2.1, "gone"), ((1000, 990, 998), -1.1, -0.3, ""), ((1000, 990, 980, 1005), -1.1, -2.1, "gone"), ((1000, 990, 980, 985), -1.1, -2.1, ""),
                                       ((1000, 990, 1005, 1000), -1.1, -0.1, "held"), ((1000, 990, 1002, 980), -1.1, -2.1, "held"), ((1000, 990, 1001, 980, 1001), -1.1, -2.1, ""),
                                       ((1000, 1009, 990, 980), -1.1, -2.1, "")):                          # 끝의 것: 일찍 팔기 전에 높았던 것은 돌아온 것이 아니다
            r = go(*prices)
            self.assertEqual((round(r["out"]["s10"][2], 2), round(r["out"]["now"][2], 2), op.came(r, "s10")), (cut, now, want), prices)
            old = {k: v for k, v in r.items() if k != "till"}                                              # 앞 판이 적은 줄: 돌아온 적이 있으면 언제인지 모른다
            self.assertEqual(op.came(old, "s10"), None if want else "", prices)
        r = go(1000, 990, last=1003)                                                                       # 지금 방식이 4시간이 되어 파는 바로 그 읽기에 돌아왔다
        self.assertEqual((r["out"]["now"][1], op.came(r, "s10"), r["till"]["s10"]), ("time", "held", round(100 * (1003 / 990 - 1), 4)))
        self.assertEqual((go(1000, 980)["till"], sorted(k for k in r["till"] if k not in r["out"] or r["out"][k][0] >= r["out"]["now"][0])), ({}, []))      # 먼저 판 것만 적는다

    def test_it_says_why_it_was_not_sold_at_the_turn(self):
        """HYPER(12/29): +0.72% 까지 갔다가 −1.33% 에 끝났다. 신호가 켜져 있어 둔 것인가(kept 1), 파는 자리(꼭대기에서 0.3% 아래 ~ 산 값 +0.2%)를 5초 사이에 지나친 것인가(0)."""
        climb = lambda *after: (lambda m: 100.0 + 0.1 * m if m <= 10 else after[min(int(m) - 10, len(after) - 1)])      # 10분에 +1%. 그 뒤로는 1분마다의 값
        go = lambda path, on: self.walk(path, lambda k: 1.4 if on[0] <= k <= on[1] else 0.6, off=True).row()
        slow, jump, again = climb(100.6, 100.6, 100.6, 100.6, 100.6, 99.9, 98.5), climb(99.9, 98.5), climb(100.6, 100.9, 99.9, 98.5)
        for path, on, why, kept in ((slow, (1, 99), "stop", 1), (jump, (1, 99), "stop", 0), (jump, (0, 0), "stop", 0), (slow, (0, 0), "turn", 0), (slow, (1, 11), "turn", 1),      # 끝의 것: 두었다가 힘이 빠져 판 것
                                    (again, (1, 99), "stop", 0)):                                           # 되올라 꼭대기 언저리로 갔다가 지나쳤다
            row = go(path, on)
            self.assertEqual((row["out"]["s10"][1], row["kept"]), (why, kept), (on, why, kept))
        self.assertNotIn("kept", op.Trace(head()).row())                                                   # 아직 팔지 않았다

    def test_beside_the_other_coins_at_the_same_moment(self):
        """신호 뒤 1 · 5 · 15 · 30 · 60 · 240분에 이 종목과 그때 적어 둔 종목들이 저마다 몇 % 움직였나. 그 분을 못 읽었으면 다음 분의 것으로, 그것도 못 읽었으면 적지 않는다."""
        new = lambda **more: op.Trace(head(**dict({"mid": 100.0, "rest": {"KRW-B": 50.0, "KRW-C": 10.0, "KRW-D": 2.0, "KRW-E": 1.0}}, **more)))
        mids = {M: 101.0, "KRW-B": 50.0, "KRW-C": 10.1, "KRW-D": 2.06, "KRW-Z": 9.0}                        # +1%. 다른 것은 0 · +1(같다) · +3%, E 는 지금 못 읽었다
        self.assertEqual(new().versus(58.0, mids), {"vs": [1, 1.0, 1.3333, 50.0, 3]})
        tr, got = new(), []
        for minute in range(0, 245):
            line = tr.versus(60.0 * minute + (3.0 if minute % 2 else -3.0), mids if minute not in (15, 30, 31) else {})
            if line:
                tr.add(line)
                got.append((minute, line["vs"][0]))
        self.assertEqual((got, sorted(map(int, tr.vs))), ([(1, 1), (5, 5), (16, 15), (60, 60), (240, 240)], [1, 5, 15, 60, 240]))
        self.assertEqual((tr.vs["60"], tr.row()["vs"], op.VS), ([1.0, 1.3333, 50.0, 3], tr.vs, (1, 5, 15, 30, 60, 240)))
        self.assertEqual([k for k in ("mid", "rest") if k in tr.row()], [])                                 # 끝난 줄에는 견준 것만 남긴다
        for tr in (new(rest={}), new(rest={"KRW-Q": 1.0}), new(m="KRW-Q"), op.Trace(head())):               # 견줄 것이 없거나, 지금 못 읽었거나, 이 종목을 못 읽었거나, 앞 판의 것
            self.assertIsNone(tr.versus(60.0, mids))
        self.assertNotIn("vs", op.Trace(head()).row())

    def test_what_happened_in_the_first_minutes(self):
        """그 분까지의 가장 높은 값 · 가장 낮은 값(산 값에서 %). 그 분에 꼭 맞춘 읽기까지 넣고, 언저리를 못 읽었으면 적지 않는다."""
        def go(ticks, **more):
            tr = op.Trace(head(**more))
            for sec, bb in ticks:
                tr.add([sec, bb, bb + 0.1, 1.0, 1.0, 1.0, 1.0, 0, None])
            return tr.soon
        every = lambda upto, bb: [(sec, bb(sec)) for sec in range(5, upto + 5, 5)]
        self.assertEqual(go(every(180, lambda s: 101.0 if s == 60 else 98.0 if s == 65 else 100.0)), {"1": [1.0, 0.0]})       # 3분은 아직 지나지 않았다
        self.assertEqual(go(every(185, lambda s: 101.0 if s == 60 else 98.0 if s == 65 else 100.0)), {"1": [1.0, 0.0], "3": [1.0, -2.0]})
        self.assertEqual(go([x for x in every(400, lambda s: 99.5) if not 35 <= x[0] <= 100]), {"3": [-0.5, -0.5], "5": [-0.5, -0.5]})       # 30초 뒤로 비었다
        self.assertEqual(go([x for x in every(400, lambda s: 99.5) if not 45 <= x[0] <= 100]), {"1": [-0.5, -0.5], "3": [-0.5, -0.5], "5": [-0.5, -0.5]})
        self.assertEqual((go(every(400, lambda s: 99.5), **{"from": 21.0}), sorted(go(every(400, lambda s: 99.5), **{"from": 20.0}))), ({}, ["1", "3", "5"]))      # 산 뒤 처음을 못 봤다
        self.assertEqual(go([(2000.0, 99.0)]), {})

    def test_a_sale_in_pieces_is_one_and_one_not_finished_is_none(self):
        tr = op.Trace(head())
        part = {"t": 1100.0, "why": "stop", "bb": 98.0, "funds": 5000.0, "fee": 2.5, "pnl_krw": -102.5, "closed": False}
        tr.add({"sell": part})
        self.assertIsNone(tr.row()["real"])
        tr.add({"sell": dict(part, t=1160.0, funds=4000.0, fee=2.0, pnl_krw=-502.0, closed=True, bb=97.0)})
        self.assertEqual(tr.row()["real"], {"sec": 160.0, "why": "stop", "net": round(100 * -604.5 / 9600.0, 4), "krw": -604.5, "bb": 97.0})
        self.assertNotIn("real", op.Trace(head(kind="signal")).row())


class Ex(tl.FakeEx):
    """그 순간의 1호가에 체결되는 가짜 거래소."""

    def __init__(self, world):
        super().__init__(krw=1e6)
        self.world = world

    def place(self, market, side, identifier, krw=None, volume=None):
        self.px[market] = self.world.now(market)[side == "bid"]
        return super().place(market, side, identifier, krw=krw, volume=volume)


class World(unittest.TestCase):
    """ob_pilot.main 을 가짜 시계 · 시세 · 거래소로 통째로 돌린다. 20초마다 읽는다."""
    T0 = 1800147600.0                                                                                      # 2027-01-17 01:00 UTC(급락 연구의 검증 구간 뒤)
    COIN = {"bid_chg_q": [-1.0, 1.0], "ask_chg_q": [-1.0, 1.0], "share5_q": [0.0, 1.0], "score_cuts": CUTS[:2], "busy_cut": CUTS[2]}
    CUT = "[1234.5,100."                                                                                   # 쓰다 만 줄
    UP = [(31, 100.0), (43, 101.2), (60, 99.5), (999, 99.5)]                                               # 31분에 사서 +1.1% 까지 갔다가 내려와 −0.6% 에 머문다

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir, self.said, self.coins, self.quotes, self.lost = self.td.name, [], {}, [], set()
        self.clock, self.ex = tl.Clock(self.T0), Ex(self)
        self.coin("KRW-BTC", [(0, 1000.0), (999, 1000.0)])

    def tearDown(self):
        self.td.cleanup()

    def coin(self, m, points, strong=(), weak=(), size=2.0):
        """points = [(분, 매수 1호가)] 를 곧게 잇는다. strong · weak = 매수 쪽으로 · 매도 쪽으로 기운 분들."""
        def at(minute):
            lo = max((p for p in points if p[0] <= minute), default=points[0])
            hi = min((p for p in points if p[0] >= minute), default=points[-1])
            bb = lo[1] if hi[0] == lo[0] else lo[1] + (hi[1] - lo[1]) * (minute - lo[0]) / (hi[0] - lo[0])
            s = (size, 0.5) if int(minute) in strong else (0.5, size) if int(minute) in weak else (1.0, 1.0)
            return (round(bb, 1), round(bb, 1) + 0.1) + s
        self.coins[m] = at

    def now(self, m):
        return self.coins[m]((self.clock.t - self.T0) / 60.0)

    def fetch(self, markets):
        out = {}
        for m in markets:
            if m in self.coins and (m, int(self.clock.t - self.T0) // 60) not in self.lost:
                bb, ba, b, a = self.now(m)
                self.quotes.append((self.clock.t, m, bb))
                out[m] = {"units": [{"bid_price": bb, "ask_price": ba, "bid_size": b, "ask_size": a}] * 15, "ts": int(self.clock.t * 1000) - 300, "trade_price": bb, "trade_ts": self.clock.t - 1,
                          "acc": 1000.0 * (self.clock.t - self.T0 + 90000), "value24": 5e9}
        return out

    def run_main(self, until, patches=(), **pilot):
        """T0 부터 센 until 분까지."""
        cfg = {"version": "t", "markets": {m: self.COIN for m in self.coins if m != "KRW-BTC"}, "pilot": dict({
            "poll_sec": 20, "order_krw": 6000, "max_open": 3, "target": 0.02, "stop": 0.02, "hold_sec": 14400, "fade_sec": 600, "blind_ok": True, "max_entries_per_day": 60}, **pilot)}
        with open(os.path.join(self.dir, "score.json"), "w", encoding="utf-8") as f:
            json.dump(cfg, f)
        make = lambda params, d, version="": (ol.LiveTrader(params, self.ex, d, ol.load_state(d), notify=ol.in_parts(lambda t: self.said.append(t) or True), bot_pids=lambda: [],
                                                            sleep=self.clock.sleep, version=version), "")
        with contextlib.ExitStack() as stack, contextlib.redirect_stdout(io.StringIO()) as buf:
            for x in (mock.patch.object(ol, "make_trader", make), mock.patch.object(ob, "fetch_quotes", self.fetch), mock.patch.object(ob, "time", self.clock),
                      mock.patch.object(ol, "time", self.clock), mock.patch.object(os, "fsync", lambda fd: None),
                      mock.patch.dict(os.environ, {"OB_PILOT_MODE": "LIVE", "OB_PILOT_STATE_DIR": self.dir, "OB_PROBE_DIR": os.path.join(self.dir, "probe")})) + tuple(patches):
                stack.enter_context(x)
            self.assertEqual(ob.main(["--max-polls", str(round((until * 60 - (self.clock.t - self.T0)) / 20)), "--markets", "KRW-BTC"]), 0)
        return buf.getvalue()

    def rows(self, name="paths/whatif.jsonl"):
        path = os.path.join(self.dir, name)
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as f:
            return [json.loads(x) for x in f]

    def files(self, sub):
        return sorted(fn for _d, _, fns in os.walk(os.path.join(self.dir, "paths", sub)) for fn in fns)

    def raw(self, row):
        path = os.path.join(self.dir, "paths", "raw", ob.utc_day(row["t"]).replace("-", ""), row["id"] + ".jsonl.gz")
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return path, [json.loads(x) for x in f if x.strip() and x != self.CUT + "\n"]

    # ---------------------------------------------------------------- 무엇을 따라가나
    def test_what_was_bought_is_followed_for_four_hours_even_after_the_sale(self):
        self.coin(M, self.UP, strong={31})
        self.run_main(275)
        buy, sell = [e for e in self.rows(ol.LEDGER_NAME) if e["ev"] in ("buy", "sell")]
        (row,) = self.rows()
        self.assertEqual((row["id"], row["kind"], row["m"], row["t"], row["entry"]), (buy["id"], "buy", M, self.T0 + 1860, buy["avg"]))
        self.assertAlmostEqual(row["paid"], buy["avg"] * 1.0005, places=6)
        self.assertEqual(row["real"], {"sec": sell["hold_sec"], "why": "turn", "net": sell["pnl_pct"], "krw": sell["pnl_krw"], "bb": sell["bb"]})
        self.assertEqual((row["out"]["now"][:2], row["n"], row["hole"], row["raw"]), ([sell["hold_sec"], "turn"], 720, 20.0, True))
        self.assertAlmostEqual(row["out"]["now"][2], sell["pnl_pct"], places=2)
        self.assertEqual([row["out"][k][1] for k in ("old", "hold", "s30")], ["time", "time", "turn"])
        at = row["at"]
        self.assertEqual((at["rank"], at["signals"], at["value24"], at["mk"][0], at["spread30"], row["sig"]["score"]), (1, 1, 5e9, 1000.05, 0.1, 1.55))
        self.assertEqual((self.files("open"), self.files("raw")), ([], [row["id"] + ".jsonl.gz"]))         # 다 본 것만 눌러 담는다
        self.assertEqual(row["x"], op.BASE)

    def test_the_file_alone_gives_the_same_answers(self):
        self.coin(M, [(0, 100.0), (31, 100.0), (45, 99.6), (999, 99.6)], strong={31}, weak=set(range(50, 70)))
        self.lost = {(M, 100), (M, 101), (M, 102)}                                                         # 3분 동안 못 읽었다
        self.run_main(275)
        (row,) = self.rows()
        path, lines = self.raw(row)
        self.assertEqual(op.load(path).row(), row)
        ticks = [x for x in lines if isinstance(x, list)]
        self.assertEqual((ticks[0][0], [x[0] for x in ticks if x[0] >= 0][:2]), (-1860.0, [0.0, 20.0]))    # 사기 30분 전부터
        self.assertEqual([(t, bb) for t, m, bb in self.quotes if m == M and t <= row["t"] + 14400], [(row["t"] + x[0], x[1]) for x in ticks if x[0] <= 14400])
        self.assertEqual((ticks[-1][3:7], ticks[-1][7:9]), ([15.0, 15.0, 5.0, 5.0], [20000, ticks[-1][1]]))  # 호가 합, 그사이 거래대금, 마지막 체결가
        self.assertEqual(ticks[-1][9:], [1.0, 1.0, round(ticks[-1][0] - 0.3, 3)])                          # 1호가 잔량 둘, 업비트가 적어 준 시각(산 때부터의 초)
        values = [x["v"] for x in lines if isinstance(x, dict) and "v" in x and x["v"][0] < 14400]
        self.assertEqual([round(self.T0 / 60 % 1 + (row["t"] - self.T0 + v[0]) / 60) for v in values if len(v) == 1], [101, 102, 131, 132])   # 값이 20초 넘게 낡았거나, 30분 앞의 값이 없는 분
        self.assertEqual(len(values), 239)
        minutes = [(v[0], v[1], v[4]) for v in values if len(v) > 4]
        for k, (_name, more) in op.RULES.items():
            want = by_hand(k, more, row["entry"], [(x[0], x[1]) for x in ticks if x[0] > 0], minutes, 0.0)
            self.assertEqual(row["out"][k][:2], [want[0], want[1]], k)
        self.assertEqual((row["out"]["g8"][:2], row["out"]["now"][1], row["hole"]), ([(57 - 31) * 60, "weak"], "time", 200.0))       # 50분부터 1분에 한 칸

    def test_a_signal_without_room_is_followed_as_if_bought_at_the_ask(self):
        self.coin(M, self.UP, strong=set(range(31, 36)))
        self.coin("KRW-BBB", [(0, 50.0), (999, 50.0)], strong=set(range(31, 36)), size=1.8)
        self.run_main(275, max_open=1)
        a, b = sorted(self.rows(), key=lambda r: r["m"])
        self.assertEqual([(r["kind"], r["m"], r["t"] - self.T0, r["at"]["rank"], r["at"]["signals"]) for r in (a, b)], [("buy", M, 1860, 1, 2), ("signal", "KRW-BBB", 1860, 2, 2)])
        self.assertEqual((b["entry"], b["paid"], b["id"]), (50.1, 50.1 * 1.0005, "sig-270117013100-BBB"))
        self.assertNotIn("real", b)
        self.assertAlmostEqual(b["out"]["hold"][2], 100 * (50.0 * 0.9995 / (50.1 * 1.0005) - 1), places=3)
        self.assertEqual(len([e for e in self.rows(ol.LEDGER_NAME) if e["ev"] == "buy"]), 1)

    # ---------------------------------------------------------------- 1호가 잔량 둘과 업비트가 적어 준 호가 시각(제3세션 2026-12-31 밤)
    def best(self, seen, ts=lambda t, k: int(t * 1000) - 37 * (k % 90)):
        """1호가 잔량이 읽을 때마다, 다른 단과도 다른 시세. seen = {(종목, 읽은 때): (매수 1호가 잔량, 매도 1호가 잔량, 업비트의 시각 1/1000초)} 에 준 그대로를 남긴다."""
        def fetch(markets):
            out = self.fetch(markets)
            for m, q in out.items():
                k = len(seen)
                top = dict(q["units"][0], bid_size=q["units"][0]["bid_size"] * (1 + 0.00123456789 * (k % 97)), ask_size=q["units"][0]["ask_size"] * (1 + 0.00098765432 * (k % 89)))
                q["units"], q["ts"] = [top] + q["units"][1:], ts(self.clock.t, k)
                seen[m, self.clock.t] = top["bid_size"], top["ask_size"], q["ts"]
            return out
        return mock.patch.object(ob, "fetch_quotes", fetch)

    def test_every_line_ends_with_the_best_sizes_and_the_time_of_the_book(self):
        """사기 30분 전부터 4시간 뒤까지, 산 것도 사지 못한 신호도, 모든 호가 줄의 끝에 그 읽기의 1호가 잔량 둘과 업비트가 적어 준 시각이 있다. 뒤섞인 것도 빠진 것도 없다."""
        self.coin(M, self.UP, strong={31})
        self.coin("KRW-BBB", [(0, 50.0), (999, 50.0)], strong={31}, size=1.8)
        self.lost = {(M, 100), ("KRW-BBB", 15)}
        seen, five = {}, lambda v: float("%.5g" % v)
        self.run_main(275, max_open=1, patches=[self.best(seen)])
        rows = self.rows()
        self.assertEqual(sorted((r["kind"], r["m"]) for r in rows), [("buy", M), ("signal", "KRW-BBB")])
        for row in rows:
            ticks = [x for x in self.raw(row)[1] if isinstance(x, list)]
            self.assertEqual([row["t"] + x[0] for x in ticks], [t for m, t in seen if m == row["m"] and t <= row["t"] + ticks[-1][0]])      # 읽은 때마다 한 줄
            self.assertEqual((ticks[0][0], ticks[-1][0] >= 14400), (-1860.0, True))
            for x in ticks:
                bid, ask, ts = seen[row["m"], row["t"] + x[0]]
                self.assertEqual(x[9:], [five(bid), five(ask), round(ts / 1000.0 - row["t"], 3)], (row["m"], x))
        self.assertEqual(op.load(self.raw(rows[0])[0]).row(), rows[0])

    def test_nothing_else_changes_when_the_time_of_the_book_is_missing(self):
        """업비트가 시각을 주지 않거나 이상하게 주어도 그 자리만 비고, 나머지는 줄마다 같다. 사고판 것도 낸 답도 같다."""
        self.coin(M, self.UP, strong={31})
        got = []
        for ts in (lambda t, k: int(t * 1000) - 300, lambda t, k: None, lambda t, k: ("x", 0, float("inf"), int(t * 1000) + 3600000)[k % 4]):
            self.setUpAgain() if got else None
            self.run_main(275, patches=[self.best({}, ts)])
            (row,) = self.rows()
            lines = self.raw(row)[1]
            ends = {type(x[11]) for x in lines if isinstance(x, list)}
            got.append((ends, [x[:11] if isinstance(x, list) else x for x in lines], row, self.ex.placed, [e for e in self.rows(ol.LEDGER_NAME)]))
        self.assertEqual([x[0] for x in got], [{float}, {type(None)}, {type(None)}])
        self.assertEqual((got[1][1:], got[2][1:]), (got[0][1:], got[0][1:]))

    def test_what_an_older_version_was_writing_is_carried_on(self):
        """다시 띄우면 앞의 판이 쓰던 파일(호가 줄이 아홉에서 끝난다)에 이어 적는다. 한 파일에 두 꼴이 섞여도 답은 같다."""
        self.coin(M, self.UP, strong={31})
        got = []
        for old in (False, True):
            self.setUpAgain() if got else None
            self.run_main(100)
            (name,) = self.files("open")
            path = os.path.join(self.dir, "paths", "open", name)
            with open(path, encoding="utf-8") as f:
                before = [json.loads(x) for x in f if x.strip()]
            if old:
                with open(path, "w", encoding="utf-8") as f:
                    f.writelines(json.dumps(x[:9] if isinstance(x, list) else x) + "\n" for x in before)
            self.run_main(275)
            (row,) = self.rows()
            path, lines = self.raw(row)
            n, longs = sum(isinstance(x, list) for x in before), [len(x) for x in lines if isinstance(x, list)]
            self.assertEqual((longs, n), ([9 if old else 12] * n + [12] * (len(longs) - n), 300))
            self.assertEqual(op.load(path).row(), row)
            got.append(row)
        self.assertEqual(got[0], got[1])

    def test_sizes_are_kept_as_long_as_the_samples(self):
        """잔량은 신호를 내는 표본과 같은 때의 것을 같은 만큼만 둔다. 못 읽은 때는 건너뛰고, 더 읽지 않는 종목의 것은 버리고, 표본에는 아무것도 더하지 않는다."""
        ms = [M, "KRW-BBB", "KRW-CCC"]
        for m in ms:
            self.coin(m, [(0, 100.0), (999, 101.0)])
        lead, rec = ob.Pilot(dict(ob.DEFAULTS), {}, ms), op.Recorder(self.dir)
        rec.todo, rec.resume = ["아직 되살리지 못한 것"], lambda: None                                      # 다시 띄워 앞의 것을 되살리는 동안에도 빠뜨리지 않는다
        self.lost = {("KRW-BBB", k) for k in range(20, 45)}
        for k in range(200):
            self.clock.t = self.T0 + 20 * k + 0.0137 * (k % 11) * (k < 100)                                # 뒤의 것은 꼭 20초마다: 남기는 끝(1940초 앞)의 것까지 표본과 같아야 한다
            quotes = self.fetch(ms)
            lead.on_poll(self.clock.t, quotes)
            packed = {m: list(s.q) for m, s in lead.series.items()}
            rec.step(self.clock.t, lead, None, {}, quotes)
            self.assertEqual(packed, {m: list(s.q) for m, s in lead.series.items()})
            if k == 150:
                lead.follow(ms[:2], {}, "t", self.clock.t)
        self.assertEqual({m: list(got[::4]) for m, got in rec.best.items()}, {m: [r[0] for r in lead.series[m].rows()] for m in ms[:2]})
        self.assertEqual([len(rec.best[m]) // 4 for m in ms[:2]], [int(lead.keep // 20) + 1, 65])      # BBB 는 45분(135째 읽기)부터의 것만 남았다
        self.assertEqual(list(rec.best[M][-3:]), [1.0, 1.0, (int(self.clock.t * 1000) - 300) / 1000.0])

    def test_what_cannot_be_read_is_left_empty(self):
        size = lambda b, a, ts=1799999999000: {"units": [{"bid_size": b, "ask_size": a}, {"bid_size": 7, "ask_size": 7}], "ts": ts}
        now, nan, inf = 1800000000.0, float("nan"), float("inf")
        for q, want in (({}, (None, None, None)), ({"units": [], "ts": 1799999999250}, (None, None, now - 0.75)), ({"units": None, "ts": None}, (None, None, None)), (size("2.5", None, "x"), (2.5, None, None)),
                        (size(3, 4.5), (3.0, 4.5, now - 1)), (size(0, -1), (None, None, now - 1)), (size(nan, inf), (None, None, now - 1)), (size(-inf, 1e-8), (None, 1e-8, now - 1)),
                        (size(1, 1, (now + 60) * 1000), (1.0, 1.0, now + 60)), (size(1, 1, (now + 60.001) * 1000), (1.0, 1.0, None)),                 # 우리 시계가 조금 늦은 것까지만
                        (size(1, 1, (now - 86400) * 1000), (1.0, 1.0, now - 86400)), (size(1, 1, (now - 86401) * 1000), (1.0, 1.0, None)),
                        (size(1, 1, 0), (1.0, 1.0, None)), (size(1, 1, inf), (1.0, 1.0, None)), (size(1, 1, nan), (1.0, 1.0, None)), (size(1, 1, -5), (1.0, 1.0, None)), (size(1, 1, now), (1.0, 1.0, None))):
            self.assertEqual(tuple(None if v != v else v for v in op.best_of(q, now)), want, q)
        rec, tr = op.Recorder(self.dir), op.Trace(head())
        line = rec.sample(tr, (tr.head["t"] + 5.004, 1.0, 2.0, 3.0, 4.0, 99.9, 100.0, 7.0, True), None, None)
        self.assertEqual((line, "NaN" in json.dumps(line)), ([5.0, 99.9, 100.0, 1.0, 2.0, 3.0, 4.0, 0, None, None, None, None], False))

    # ---------------------------------------------------------------- 값이 깨져 온 종목(제3세션 2026-12-31 밤)
    def with_broken(self, m, key, value, since, until):
        """since ~ until 분에는 m 의 매수 · 매도 1호가 가운데 한 칸이 깨져 온다."""
        def fetch(markets):
            out = self.fetch(markets)
            if m in out and since <= (self.clock.t - self.T0) / 60 < until:
                out[m]["units"] = [dict(out[m]["units"][0], **{key: value})] + out[m]["units"][1:]
            return out
        return mock.patch.object(ob, "fetch_quotes", fetch)

    def test_a_broken_coin_stops_nothing(self):
        """들고 있는 동안 다른 종목의 값이 깨져 와도 그대로 팔고 그대로 적는다. 예전에는 잔량이 깨지면 아무것도 사지 못했고, 1호가가 깨지면 프로그램이 멈춰 아무것도 팔지 못했다."""
        self.coin(M, [(0, 100.0), (31, 100.0), (45, 97.0), (999, 97.0)], strong={31, 50})
        self.coin("KRW-BBB", [(0, 50.0), (999, 50.0)], strong={50})
        got = []
        for key, value in ((None, None), ("bid_size", None), ("ask_size", "x"), ("bid_price", None), ("ask_price", float("inf"))):
            self.setUpAgain() if got else None
            self.run_main(60, patches=[self.with_broken("KRW-BBB", key, value, 20, 999)] if key else [])
            led = [(e["ev"], e["m"], e["t"], e.get("why"), e.get("pnl_pct")) for e in self.rows(ol.LEDGER_NAME) if e["ev"] in ("buy", "sell")]
            with open(os.path.join(self.dir, "paths", "open", self.files("open")[0]), encoding="utf-8") as f:
                lines = [x for x in map(json.loads, f) if isinstance(x, list)]
            got.append(([x for x in led if x[1] == M], lines))
            self.assertEqual([x[:2] for x in led if x[1] != M], [] if key else [("buy", "KRW-BBB")])              # 깨진 종목은 신호가 켜져도 사지 않는다
            self.assertEqual([x for x in self.said if "깨져" in x], ["⚠ [시범] 호가 값이 깨져 온 종목 1개(BBB) — 그동안 그 종목은 새로 사지 않는다. 들고 있는 것은 1호가가 읽히면 판다"] if key else [])
            self.assertEqual([x for x in self.said if "오류" in x or "못했다" in x], [])
            self.assertEqual(got[-1], got[0], key)
        self.assertEqual([(x[0], x[3]) for x in got[0][0]], [("buy", None), ("sell", "stop"), ("buy", None)])

    def test_a_signal_seen_only_in_the_sample_before_is_written_as_unknown(self):
        """분마다 판단하는 읽기에서만 잔량이 빠져 앞 표본으로 값이 나온다. 실제 매매는 그것으로 '힘이 붙어 있다' 를 새로 적지 않으므로(제3세션 1/1) 기록도 모르는 분으로 적는다: 마지막으로 제대로 본 31분부터 5분이 넘으면 꺾임에 팔고,
        기록이 낸 답도, 적은 파일만 다시 돌린 답도 그것과 같다. 예전에는 둘 다 신호가 꺼진 뒤(45분)까지 들고 있었다."""
        self.coin(M, [(0, 100.0), (31, 100.0), (33, 101.2), (34, 101.2), (35, 100.8), (999, 100.8)], strong=set(range(31, 41)))
        self.coin("KRW-BBB", [(0, 50.0), (999, 50.0)], strong={30})                                        # M 을 산 읽기(31분)에 앞 표본으로만 신호가 켜져 있다: 사지도 않고, '신호 없이 살 수 있던 종목' 으로 견주지도 않는다
        self.coin("KRW-CCC", [(0, 300.0), (999, 300.0)])

        def fetch(markets):
            out, sec = self.fetch(markets), self.clock.t - self.T0
            for m, since, until in ((M, 32 * 60, 1e9), ("KRW-BBB", 30 * 60, 31 * 60)):
                if m in out and since <= sec <= until and sec % 60 == 0:
                    out[m]["units"] = [dict(out[m]["units"][0], bid_size=None)] + out[m]["units"][1:]
            return out
        self.run_main(275, patches=[mock.patch.object(ob, "fetch_quotes", fetch)])
        (row,) = self.rows()
        self.assertEqual((row["real"]["why"], row["real"]["sec"], row["out"]["now"][:2]), ("turn", ob.STRONG_SEC + 20.0, [ob.STRONG_SEC + 20.0, "turn"]))
        path, lines = self.raw(row)
        self.assertEqual({round(x["v"][0] / 60) + 31: len(x["v"]) for x in lines if isinstance(x, dict) and "v" in x and x["v"][0] <= 720}, {m: 1 if m < 42 else 8 for m in range(32, 44)})      # 42분부터는 앞 표본에서도 신호가 꺼져 있다: 꺼진 것은 안다
        self.assertEqual((op.load(path).row(), sorted(lines[0]["head"]["rest"])), (row, ["KRW-CCC"]))

    def test_what_is_held_is_sold_as_soon_as_its_price_can_be_read(self):
        self.coin(M, [(0, 100.0), (31, 100.0), (45, 97.0), (999, 97.0)], strong={31})
        got = {}
        for key, value in ((None, None), ("bid_size", None), ("ask_size", float("nan")), ("bid_price", None), ("ask_price", "x")):
            self.setUpAgain() if got else None
            self.run_main(275, patches=[self.with_broken(M, key, value, 33, 50)] if key else [])
            (sell,), (row,) = [e for e in self.rows(ol.LEDGER_NAME) if e["ev"] == "sell"], self.rows()
            got[key] = (sell["why"], sell["t"], sell["pnl_pct"])
            self.assertEqual([x for x in self.said if "오류" in x or "못했다" in x], [])
            self.assertEqual(row["hole"], 20.0 if key is None else 1040.0)                                          # 깨진 동안의 줄은 없다
        self.assertEqual((got["bid_size"], got["ask_size"]), (got[None], got[None]))                                # 잔량만 깨졌으면 제때 판다
        for key in ("bid_price", "ask_price"):
            self.assertEqual((got[key][0], got[key][1]), ("stop", self.T0 + 50 * 60))
            self.assertLess(got[key][2], got[None][2])

    # ---------------------------------------------------------------- 급등한 뒤 거르기
    def buys(self):
        return [((e["t"] - self.T0) / 60, e["m"]) for e in self.rows(ol.LEDGER_NAME) if e["ev"] == "buy"]

    def test_a_coin_that_has_just_surged_is_not_bought_but_followed(self):
        """25 ~ 31분에 +3.6% 뛰어 거르고 산 셈으로 따라간다. 40분에 +2.6% 로 내려오자 바로 산다. 규칙을 끄면 31분에 산다."""
        self.coin(M, [(0, 100.0), (25, 100.0), (31, 103.6), (33, 103.6), (40, 102.6), (60, 100.0), (999, 100.0)], strong={31, 32, 40})
        self.run_main(285, surge_pct=3)
        self.assertEqual(self.buys(), [(40.0, M)])
        self.assertEqual(sorted((r["kind"], r["late"], r.get("skip"), (r["t"] - self.T0) / 60) for r in self.rows()), [("buy", "", None, 40.0), ("signal", "surge", 1, 31.0)])
        skip, buy = sorted(self.rows(), key=lambda r: r["t"])
        ask = 103.6 + 0.1
        self.assertEqual((skip["entry"], skip["paid"], skip["at"]["rank"], skip["at"]["signals"], skip["at"]["on"]), (ask, ask * 1.0005, None, 0, 0))
        up = lambda px: round(100 * ((px + 0.05) / 100.05 - 1), 4)
        self.assertEqual((skip["at"]["surge"], buy["at"]["surge"], skip["at"]["chg60"], buy["at"]["chg60"], buy["at"]["on"]), (up(103.6), up(102.6), up(103.6), up(102.6), 0))
        self.assertEqual((skip["out"]["now"][1], op.early(skip), op.load(self.raw(skip)[0]).row()), ("stop", True, skip))      # 적은 파일만으로 같은 결과
        self.assertTrue(buy["ver"].endswith("+turn+surge3"), buy["ver"])
        self.assertIn(" · 15분에 3% 넘게 뛴 것은 뒤늦게 사지 않는다", self.said[0])
        self.setUpAgain()
        self.run_main(285)
        self.assertEqual((self.buys()[0], [(r["kind"], r["late"], r.get("skip")) for r in self.rows()]), ((31.0, M), [("buy", "surge", None)]))      # 거르지 않아도 급등한 뒤의 것이라는 표시는 남는다
        self.assertNotIn("뒤늦게", self.said[0])

    def test_it_is_not_bought_while_it_falls_back(self):
        """제3세션 12/27: 31분에 +5% 뛰고 신호가 켜진 채로 +4 → +3 → +2.9% … 로 떨어진다. 거르면 내려오는 동안 사지 않고, 신호가 꺼졌다 켜져야(41분) 산다. 거른 둘은 따로 적는다.
        거르지 않으면 31분에 사서 손절되고, 떨어지는 도중(34분)에 또 산다."""
        self.coin(M, [(0, 100.0), (30.9, 100.0), (31, 105.0), (32, 104.2), (33, 103.2), (34, 102.8), (40, 101.0), (999, 101.0)], strong=set(range(31, 40)) | {41})
        self.run_main(45, surge_pct=3)
        self.assertEqual(self.buys(), [(41.0, M)])
        heads = lambda: sorted((round((h["t"] - self.T0) / 60, 2), h["kind"], h["late"], h.get("skip"), h["at"]["room"], h["at"]["on"]) for h in (
            op.load(os.path.join(self.dir, "paths", "open", fn)).head for fn in self.files("open")))
        self.assertEqual(heads(), [(31.0, "signal", "surge", 1, 3, 0), (34.0, "signal", "after", 1, 3, 180), (41.0, "buy", "", None, None, 0)])
        self.assertEqual([(r["t"] - self.T0) / 60 for r in self.rows("decisions_%s.jsonl" % ob.utc_day(self.T0).replace("-", "")) if r.get("late") == "after"], [34.0, 35.0, 36.0, 37.0, 38.0, 39.0])
        self.setUpAgain()
        self.run_main(45)
        self.assertEqual((self.buys(), heads()), ([(31.0, M), (34.0, M)], [(31.0, "buy", "surge", None, None, 0), (34.0, "buy", "after", None, None, 180)]))

    def test_a_signal_sold_on_paper_starts_again(self):
        """자리가 없어 못 산 BBB: 산 셈 친 것이 손절된 뒤에도 신호가 켜져 있으면 다시 산 셈 친다. 들고 있는 셈인 동안에는 새로 시작하지 않는다."""
        self.coin(M, self.UP, strong={31})
        self.coin("KRW-BBB", [(0, 50.0), (33, 50.0), (34, 48.0), (999, 48.0)], strong=set(range(31, 38)), size=1.8)
        self.run_main(330, max_open=1)
        got = sorted((r["t"] - self.T0) / 60 for r in self.rows() if r["m"] == "KRW-BBB")
        self.assertEqual(got, [31.0, 34.0])
        first = next(r for r in self.rows() if r["m"] == "KRW-BBB" and r["t"] == self.T0 + 31 * 60)
        self.assertEqual((first["out"]["now"][1], 120 < first["out"]["now"][0] < 180, first["at"]["room"]), ("stop", True, 0))

    def test_what_is_bought_again_is_followed_from_what_the_program_writes(self):
        """31분에 사서 34분에 손절되고, 신호가 그대로라 그 읽기에 또 산다(실제로도 그렇게 산다). 46분쯤 꺾여 팔고, 60분부터 4% 뛴 뒤의 신호(67 · 68분)에는 사지 않고, 180분의 새 신호에 산다.
        첫 기록이 이어 간 것이 실제로 새로 산 것의 기록과 같다. 손해 보고 판 뒤 새 신호에만 다시 사면 180분의 것뿐이다. 사이에 프로그램을 다시 띄워도 같다."""
        path = [(0, 100.0), (33, 100.0), (34, 97.5), (44, 98.5), (47, 97.9), (60, 98.0), (65, 102.0), (999, 102.0)]
        seen = []
        for stops in ((), (100,)):
            self.setUpAgain() if seen else None
            self.coin(M, path, strong=set(range(31, 37)) | {67, 68, 180, 181})
            for until in stops + (480,):
                self.run_main(until, surge_pct=3)
            self.assertEqual(self.buys(), [(31.0, M), (34.0, M), (180.0, M)])
            a, b, late, c = sorted(self.rows(), key=lambda r: r["t"])
            self.assertEqual([(r["t"] - self.T0) / 60 for r in (a, b, late, c)], [31.0, 34.0, 67.0, 180.0])
            self.assertEqual((a["out"]["now"][:2], b["out"]["now"][1], late["skip"]), ([180.0, "stop"], "turn", 1))
            first, last = a["again"]["now"][0]
            self.assertEqual(first, [180.0, b["entry"], 180.0 + b["out"]["now"][0], "turn", b["out"]["now"][2], 0.0, b["sig"]["score"]])
            self.assertEqual(last, [8940.0, c["entry"], 14400.0, "end", round(100 * (102.0 * 0.9995 / (102.1 * 1.0005) - 1), 4), 8940.0, c["sig"]["score"]])
            self.assertEqual(a["again"]["now"][1], [last])                                                 # 손절된 그 신호에는 다시 사지 않는다
            self.assertEqual([x[0] for x in b["again"]["now"][0]], [8760.0])
            path_a, lines = self.raw(a)
            self.assertEqual([round((a["t"] - self.T0 + x["v"][0]) / 60) for x in lines if isinstance(x, dict) and x.get("late")], [67, 68])
            self.assertEqual((lines[0]["head"]["again"], op.load(path_a).row()), (1, a))                   # 적은 파일만으로 같은 결과
            self.assertEqual(tuple(a["again"]), op.CHAINS)
            seen.append([r["again"] for r in (a, b, c)])
        self.assertEqual(seen[0], seen[1])
        self.setUpAgain()                                                                                  # 거르지 않으면 급등한 뒤에도 산다: 그 분들에 표시가 없다
        self.coin(M, path, strong=set(range(31, 37)) | {67, 68})
        self.run_main(290)
        a = min(self.rows(), key=lambda r: r["t"])
        self.assertEqual(([x[0] for x in a["again"]["now"][0]], any(isinstance(x, dict) and "late" in x for x in self.raw(a)[1])), ([180.0, 2160.0], False))

    def test_the_conditions_to_buy_are_followed_from_what_the_program_writes(self):
        """31분의 신호는 30분 전보다 내려 있고 저점도 낮아지는 중이다. 50분에는 저점이 멎었고, 70분에는 30분 전과 같은 값이다. 93분쯤 모두 −1% 에 팔리고 140분의 신호에 다시 산다.
        조건마다 처음 맞는 분에 사고, '몇 분 뒤에' 는 신호가 꺼졌어도 그 분에 산다. 프로그램을 다시 띄워도, 적은 파일만으로 다시 돌려도 같다."""
        path = [(0, 101.0), (31, 100.0), (90, 100.0), (95, 98.5), (999, 98.5)]
        want = {"up": (0, [70, 140]), "calm": (1, [140]), "tight": (1, [140]), "low": (0, [50, 140]), "two": (0, [70, 140]), "three": (0, [70, 140]), "four": (0, [70, 140]), "fresh": (1, [140]),
                "w1": (0, [32, 141]), "w3": (0, [34, 143]), "w5": (0, [36, 145]), "s1": (0, [51]), "s3": (0, []), "s5": (0, [])}
        seen = []
        for stops in ((), (100,)):
            self.setUpAgain() if seen else None
            self.coin(M, path, strong={31, 50, 51, 70, 140})
            for until in stops + (275,):
                self.run_main(until)
            (row,) = self.rows()
            at = {round((t - self.T0) / 60, 2): (bb, round(bb + 0.1, 1)) for t, m, bb in self.quotes if m == M}
            self.assertEqual({k: (first, [round((row["t"] - self.T0 + leg[0]) / 60, 2) for leg in legs]) for k, (first, legs) in row["buy"].items()}, want)
            for k, (first, legs) in row["buy"].items():
                for n, (sec, ask, out, why, net, run, score) in enumerate(legs):
                    t = round((row["t"] - self.T0 + sec) / 60, 2)
                    end = next((x for x in sorted(at) if x > t and at[x][0] <= ask * 0.99 + 1e-9), 271.0)
                    self.assertEqual((ask, round(31 + out / 60, 2), why), (at[t][1], end, "stop" if end < 271 else "end"), (k, t))
                    self.assertAlmostEqual(net, 100 * (at[end][0] * 0.9995 / (ask * 1.0005) - 1), places=3)
                    lit = t if k not in op.BUYS or not op.BUYS[k][2] else {32: 31, 34: 31, 36: 31, 51: 50}.get(t, 140)      # 신호가 켜진 분
                    self.assertEqual((round(31 + run / 60, 2), score > 1), (lit, True), (k, t))
            path_of, lines = self.raw(row)
            self.assertEqual(op.load(path_of).row(), row)                                                  # 적은 파일만으로 같은 결과
            looks = {round((row["t"] - self.T0 + x["v"][0]) / 60): x["by"] for x in lines if isinstance(x, dict) and "by" in x}
            mid = lambda t: at[t][0] + 0.05
            low = lambda a, b: min(v[0] for x, v in at.items() if a < x <= b)
            by = lambda t: [round(100 * (mid(t) / mid(t - 30) - 1), 4), 0, round(100 * (low(t - 5, t) / low(t - 10, t - 5) - 1), 4)]
            self.assertEqual((looks, lines[0]["head"]["by"]), ({t: by(t) for t in (50, 51, 70, 140)}, by(31)))      # 신호가 켜져 있던 분에만 적는다
            self.assertEqual((by(31)[0] < 0, by(31)[2] < 0, by(50)[0] < 0, by(50)[2], by(70)), (True, True, True, 0.0, [0.0, 0, 0.0]))
            seen.append(row["buy"])
        self.assertEqual(*seen)

    def test_the_low_of_the_last_minutes(self):
        """5분 저점: 직전 5분의 가장 낮은 매수 1호가가 그 앞 5분의 것보다 몇 % 위인가. 10분 넘게 읽었고 두 토막에 다 읽은 것이 있어야 낸다."""
        def go(*read):
            s = ob.Series(3600)
            for ago, bb in read:
                s.add(9000.0 - ago, (1.0, 1.0, 1.0, 1.0, bb, bb + 0.1), None)
            return op.lower(s, 9000.0)
        self.assertEqual(go((600, 90.0), (599, 100.0), (300, 99.0), (299, 99.5), (100, 99.4), (0, 99.9)), round(100 * (99.4 / 99.0 - 1), 4))
        self.assertEqual(go((600, 90.0), (300, 99.0), (0, 98.0)), round(100 * (98.0 / 99.0 - 1), 4))
        for read in (((599, 99.0), (0, 99.0)), ((700, 99.0), (0, 99.0)), ((700, 99.0), (400, 99.0)), ((700, 99.0),), ()):      # 10분이 안 됐다 · 앞 토막이 비었다 · 지금 토막이 비었다
            self.assertIsNone(go(*read), read)

    def test_waiting_a_few_minutes_does_not_buy_into_a_surge(self):
        """25 ~ 31분에 +3.6% 뛰었다. 31 · 32분의 신호에는 사지 않고, 신호가 꺼진 33 ~ 36분에도 아직 3% 넘게 위라 '몇 분 뒤에' 도 사지 않는다. 37분에는 5분 뒤의 것이, 41분에는 40분 신호의 1분 뒤 것이 산다."""
        self.coin(M, [(0, 100.0), (25, 100.0), (31, 103.6), (33, 103.6), (40, 102.6), (60, 102.6), (999, 102.6)], strong={31, 32, 40})
        self.run_main(285, surge_pct=3)
        skip = min(self.rows(), key=lambda r: r["t"])
        minute = lambda x: round((skip["t"] - self.T0 + x) / 60)
        path, lines = self.raw(skip)
        marks = {name: [minute(x["v"][0]) for x in lines if isinstance(x, dict) and x.get(name)] for name in ("late", "hot", "by")}
        self.assertEqual((marks, lines[0]["head"]["by"][1]), ({"late": [32], "hot": [33, 34, 35, 36], "by": [32, 40]}, 1))      # 31분의 것은 머리에
        self.assertEqual([x["by"][1] for x in lines if isinstance(x, dict) and "by" in x], [1, 0])           # 40분의 것은 3% 안으로 내려온 뒤의 새 신호라 급등한 뒤가 아니다
        self.assertEqual({k: (first, [minute(leg[0]) for leg in legs]) for k, (first, legs) in skip["buy"].items() if k in ("calm", "tight", "w1", "w3", "w5", "s1")},
                         {"calm": (0, [40]), "tight": (1, [40]), "w1": (0, [41]), "w3": (0, [43]), "w5": (0, [37]), "s1": (0, [])})      # 31분에 103.7 에 산 셈 친 것은 40분의 102.6 에 −1% 로 팔리고, 그 읽기의 새 신호에 다시 산다
        self.assertEqual(op.load(path).row(), skip)
        self.setUpAgain()                                                                                  # 거르지 않으면 적지도 않는다
        self.run_main(285)
        self.assertEqual([x for x in self.raw(min(self.rows(), key=lambda r: r["t"]))[1] if isinstance(x, dict) and ("late" in x or "hot" in x)], [])

    def test_a_slow_climb_is_bought_however_far_it_has_come(self):
        """사용자 12/27 "한 시간 전보다 2% 올랐다고 안 사는 건 아닌 것 같아": 한 시간에 +7% 라도 15분에 +2% 안이면 산다."""
        self.coin(M, [(0, 100.0), (61, 107.0), (999, 107.0)], strong={61})
        self.run_main(65, surge_pct=3)
        self.assertEqual(self.buys(), [(61.0, M)])
        at = op.load(os.path.join(self.dir, "paths", "open", self.files("open")[0])).head["at"]
        self.assertTrue(6.8 < at["chg60"] < 7 and 1.5 < at["surge"] < 2, at)

    def test_an_hour_later_it_is_no_longer_late(self):
        """30분에 4% 뛰어 그대로 머문다. 뛰기 바로 앞(29분)에서 한 시간이 지난 뒤(90분부터) 새로 켜진 신호면 산다. 89분에 켜진 것이 이어진 것은 아직 그때의 신호다."""
        self.coin(M, [(0, 100.0), (29.9, 100.0), (30, 104.0), (999, 104.0)], strong={58, 89, 90, 92})
        self.run_main(95, surge_pct=3)
        self.assertEqual(self.buys(), [(92.0, M)])
        heads = [op.load(os.path.join(self.dir, "paths", "open", fn)).head for fn in self.files("open")]
        self.assertEqual([(h["late"], h.get("skip"), (h["t"] - self.T0) / 60) for h in heads], [("", None, 92.0), ("surge", 1, 58.0), ("after", 1, 90.0)])      # 58분에 산 셈 친 것을 아직 들고 있는 셈이라 89분에는 새로 시작하지 않는다
        self.assertEqual([h["by"][1] for h in heads], [1, 1, 1])                                            # 사는 조건 calm 은 네 시간까지 기억한다: 92분에 산 것도 급등한 뒤다

    def test_not_bought_again_after_a_winner_is_still_written_down(self):
        """31분에 사서 +5% 넘게 뛰었다가 꺾여 팔았다. 바로 신호가 켜지지만 뛴 뒤라 다시 사지 않는다. 산 것을 아직 따라가는 중이어도 거른 것은 따로 시작한다."""
        self.coin(M, [(0, 100.0), (31, 100.0), (45, 105.6), (47, 105.0), (60, 105.0), (80, 106.0), (999, 106.0)], strong={31, 50, 55})
        self.run_main(300, surge_pct=3)
        self.assertEqual(self.buys(), [(31.0, M)])
        got = sorted(self.rows(), key=lambda r: r["t"])
        self.assertEqual([(r["kind"], r["late"], r.get("skip"), (r["t"] - self.T0) / 60) for r in got], [("buy", "", None, 31.0), ("signal", "surge", 1, 50.0)])
        self.assertEqual((got[0]["real"]["why"], op.early(got[1])), ("turn", False))

    def test_the_rule_does_not_change_how_a_held_coin_is_sold(self):
        """31분에 산 것이 신호가 켜진 채로 +6% 까지 뛴다: 규칙이 있든 없든 같은 때 같은 값에 판다."""
        seen = []
        for limit in (3, 0):
            self.setUpAgain() if seen else None
            self.coin(M, [(0, 100.0), (31, 100.0), (50, 106.0), (54, 105.4), (60, 105.4), (999, 105.4)], strong=set(range(31, 53)))
            self.run_main(70, surge_pct=limit)
            seen.append([(e["ev"], e["t"], e.get("why"), e.get("bb"), e["qty"]) for e in self.rows(ol.LEDGER_NAME) if e["ev"] in ("buy", "sell")])
            self.assertEqual(self.files("open"), [self.rows(ol.LEDGER_NAME)[0]["id"] + ".jsonl"])          # 들고 있는 동안의 신호는 어차피 사지 않는다 → 거른 것으로 세지 않는다
        self.assertEqual(seen[0], seen[1])
        self.assertEqual([(x[0], (x[1] - self.T0) / 60, x[2]) for x in seen[0]], [("buy", 31.0, None), ("sell", 53.0, "turn")])      # 52분째까지 신호가 켜져 있어 꺾였어도 두었다

    def test_a_skipped_signal_counts_only_in_its_own_minute(self):
        """52분에 켜진 신호는 들고 있어서 세지 않았다. 그 분 안에 손절돼도 지나간 신호로 뒤늦게 따라가지 않는다(실제로도 다음 분의 판단에서야 다시 산다)."""
        self.coin(M, [(0, 100.0), (31, 100.0), (50, 106.0), (52, 106.0), (52.4, 97.0), (999, 97.0)], strong={31, 52})
        self.run_main(56, surge_pct=3)
        led = [e for e in self.rows(ol.LEDGER_NAME) if e["ev"] in ("buy", "sell")]
        self.assertEqual([(e["ev"], int((e["t"] - self.T0) / 60), e.get("why")) for e in led], [("buy", 31, None), ("sell", 52, "stop")])
        self.assertEqual(self.files("open"), [led[0]["id"] + ".jsonl"])

    def heads(self):
        return sorted(((h["t"] - self.T0) / 60, h["kind"], h["late"], h["late4"], h.get("skip")) for h in (op.load(os.path.join(self.dir, "paths", "open", fn)).head for fn in self.files("open")))

    def test_a_surge_before_the_start_is_known(self):
        """20분에 뛴 뒤 40분에 다시 띄웠다(2026-12-27 밤 HOLO 가 이래서 샀다): 앞의 값을 적어 둔 줄에서 되읽는다 → 한 시간이 지나기 전(71분)에는 사지 않고, 지난 뒤(85분) 새로 켜진 신호면 산다."""
        path = [(0, 100.0), (20, 100.0), (21, 104.0), (999, 104.0)]
        self.coin(M, path, strong={35, 71, 85})
        self.run_main(40, surge_pct=3)
        self.assertEqual((self.buys(), len(self.files("open"))), ([], 1))
        self.assertIn(" · 15분에 3% 넘게 뛴 것은 뒤늦게 사지 않는다(켜기 전의 급등은 모른다)", self.said[0])                       # 맨 처음 켰을 때
        n = len(self.said)
        self.run_main(90, surge_pct=3)
        self.assertEqual(self.buys(), [(85.0, M)])
        self.assertIn("뒤늦게 사지 않는다(켜기 전의 급등도 안다: 2종목)", self.said[n])
        self.assertEqual(self.heads(), [(35.0, "signal", "surge", "surge", 1), (85.0, "buy", "", "surge", None)])                   # 네 시간까지 기억했으면 이것도 걸렀다는 표시가 남는다
        buy = op.load(os.path.join(self.dir, "paths", "open", self.rows(ol.LEDGER_NAME)[0]["id"] + ".jsonl")).head
        self.assertEqual((buy["at"]["surge"], buy["at"]["surge4"]), (0.0, round(100 * (104.05 / 100.05 - 1), 4)))
        with open(os.path.join(self.dir, "paths", "open", buy["id"] + ".jsonl"), encoding="utf-8") as f:
            past = dict(next(x["past"] for x in map(json.loads, f) if isinstance(x, dict) and "past" in x))
        self.assertEqual((past[-85 * 60], past[-67 * 60], past[-64 * 60], past[-50 * 60], past[0]), (100.05, 100.05, 104.05, 104.05, 104.05))      # 꺼지기 전의 것부터 살 때까지
        self.setUpAgain()                                                                                  # 되읽지 못해도 사고파는 일은 이어 간다. 알림이 간다
        self.coin(M, path, strong={35, 71, 85})
        self.run_main(40, surge_pct=3)
        with mock.patch.object(ob, "read_back", mock.Mock(side_effect=OSError("x"))):
            self.run_main(90, surge_pct=3)
        self.assertEqual(self.buys(), [(71.0, M)])
        self.assertEqual(sum("켜기 전의 값을 되읽지 못했다" in x for x in self.said), 1)

    def test_a_restart_while_a_signal_is_held_back(self):
        """31분에 +4% 뛰어 거르던 신호가 켜진 채로 +1% 까지 내려왔다. 40분에 다시 띄워 70분에 처음 값을 내니 신호가 켜져 있다: 그때의 신호가 꺼진 적이 있는지 모른다 → 사지 않는다.
        꺼진 것을 본 뒤 새로 켜지면(77분) 산다. 52분에 또 띄워도 마찬가지로 82분의 것은 거르고 86분에 산다. 끄지 않았으면 40분에 꺼진 것을 보았으니 70분에 산다."""
        for stops, want in (((40,), 77.0), ((40, 52), 86.0), ((), 70.0)):
            self.setUpAgain()
            self.coin(M, [(0, 100.0), (30.9, 100.0), (31, 104.0), (39, 101.0), (999, 101.0)], strong=set(range(31, 40)) | {70, 71, 72, 73, 77, 82, 83, 86})
            for t in stops + (90,):
                self.run_main(t, surge_pct=3)
            self.assertEqual(self.buys(), [(want, M)], stops)
            for book, ev in (("taker", "entry"), ("maker", "maker_put")):                                  # 가상 매매의 두 장부도 같다
                self.assertEqual([(e["t"] - self.T0) / 60 for e in self.rows("ledger_shadow_%s.jsonl" % book) if e["ev"] == ev][:1], [want], (book, stops))

    def test_what_the_version_before_was_following_is_not_started_again(self):
        """12/28 새벽까지의 판이 적던 것에는 네 시간 표시(late4)가 없다: 한 시간 것과 같은 것으로 친다."""
        self.coin(M, [(0, 100.0), (30.9, 100.0), (31, 104.0), (999, 104.0)], strong={31, 70, 101})
        self.run_main(40, surge_pct=3)
        path = os.path.join(self.dir, "paths", "open", self.files("open")[0])
        with open(path, encoding="utf-8") as f:
            head, *rest = f.readlines()
        self.assertIn(', "late4": "surge"', head)
        with open(path, "w", encoding="utf-8") as f:
            f.writelines([head.replace(', "late4": "surge"', "")] + [x for x in rest if '"past"' not in x])
        self.run_main(110, surge_pct=3)
        heads = [op.load(os.path.join(self.dir, "paths", "open", fn)).head for fn in self.files("open")]
        self.assertEqual(sorted(((h["t"] - self.T0) / 60, h["kind"], h["late"], h.get("late4")) for h in heads), [(31.0, "signal", "surge", None), (101.0, "buy", "", "surge")])      # 70분의 것은 새로 시작하지 않는다

    def test_a_surge_between_two_restarts(self):
        """40분에 띄우고 55분에 또 띄웠다. 그 사이(45분)의 급등은 값을 못 내던 동안의 1호가만으로 안다."""
        self.coin(M, [(0, 100.0), (44.9, 100.0), (45, 105.0), (999, 105.0)], strong={90})
        for t in (40, 55, 95):
            self.run_main(t, surge_pct=3)
        self.assertEqual((self.buys(), self.heads()), ([], [(90.0, "signal", "surge", "surge", 1)]))

    def test_a_dip_and_a_jump_within_three_minutes_are_remembered(self):
        """제3세션 12/28: 값을 못 내던 동안의 1호가를 3분에 한 번만 적어, 그 사이에 내려갔다 뛴 것(22분에 96)을 다시 켠 뒤에는 몰랐다. 껐다 켜든 아니든 71분에는 사지 않고 한 시간이 지난 뒤에 산다."""
        for stops in ((), (40,), (30, 38)):
            self.setUpAgain()
            self.coin(M, [(0, 100.0), (21, 100.0), (22, 96.0), (23, 100.0), (999, 100.0)], strong={71, 100})
            for t in stops + (105,):
                self.run_main(t, surge_pct=3)
            self.assertEqual(self.buys(), [(100.0, M)], stops)

    def test_what_a_longer_memory_would_hold_back_is_followed_apart(self):
        """20분에 뛴 것. 100분의 신호는 급등(네 시간)이라는 표시로, 네 시간이 지난 270분의 것은 표시 없이 시작한다. 앞의 것이 아직 산 셈으로 들려 있어도 뒤의 것은 따로 센다."""
        self.coin(M, [(0, 100.0), (20, 100.0), (21, 104.0), (999, 104.0)], strong={100, 110, 270})
        self.coin("KRW-BBB", [(0, 50.0), (999, 50.0)], strong={90}, size=1.8)
        self.run_main(275, surge_pct=3, max_open=1)
        self.assertEqual([x for x in self.heads() if x[1] == "signal"], [(100.0, "signal", "", "surge", None), (270.0, "signal", "", "", None)])

    def test_a_followed_coin_does_not_start_again_but_a_real_buy_always_does(self):
        """BBB 는 자리가 없어 못 샀다가(31분) AAA 가 팔린 뒤에 산다. 신호가 켜진 내내 새로 시작하지는 않는다."""
        self.coin(M, self.UP, strong={31})
        self.coin("KRW-BBB", [(0, 50.0), (999, 50.0)], strong=set(range(31, 56)), size=1.8)
        self.run_main(330, max_open=1)
        got = [(r["kind"], r["m"]) for r in self.rows()]
        self.assertEqual(sorted(got), [("buy", M), ("buy", "KRW-BBB"), ("signal", "KRW-BBB")])
        sold = [e for e in self.rows(ol.LEDGER_NAME) if e["ev"] == "sell"]
        self.assertEqual({r["m"]: r["real"]["why"] for r in self.rows() if r["kind"] == "buy"}, {e["m"]: e["why"] for e in sold})

    def test_a_wide_book_is_not_a_signal_we_could_have_bought(self):
        self.coin(M, [(0, 10.0), (999, 10.0)], strong={31})                                                # 호가 차이 1%
        self.run_main(40)
        self.assertEqual((self.rows(ol.LEDGER_NAME), self.files("open")), ([], []))

    def beside(self, row, others):
        """따로 쓴 셈: 받은 호가만으로, 분마다의 첫 읽기 가운데 신호 뒤 h 분(30초 앞부터 90초 뒤까지)에 드는 첫 것에서 이 종목과 others 가 신호 때보다 몇 % 위인가."""
        mid, first, out = {(t, m): bb + 0.05 for t, m, bb in self.quotes}, {}, {}
        for t, _m, _bb in self.quotes:
            first.setdefault(t // 60, t)
        for h in (1, 5, 15, 30, 60, 240):
            for t in sorted(first.values()):
                if -30 <= t - row["t"] - 60 * h < 90 and (t, row["m"]) in mid:
                    went = {m: round(100 * (mid[t, m] / mid[row["t"], m] - 1), 6) for m in [row["m"]] + others if (t, m) in mid}
                    own, xs = went.pop(row["m"]), list(went.values())
                    out[str(h)] = [round(own, 4), round(sum(xs) / len(xs), 4), round(100 * sum(1 if x < own else 0.5 if x == own else 0 for x in xs) / len(xs), 1), len(xs)]
                    break
        return out

    def every_minute(self, row, others):
        """따로 쓴 셈: 신호 뒤 분마다의 첫 읽기에서 others 가 신호 때보다 몇 % 위인가의 평균 → [(초, 평균)]. 아무것도 못 읽은 분은 없다."""
        mid, first, reads = {(t, m): bb + 0.05 for t, m, bb in self.quotes}, {}, sorted({t for t, _m, _bb in self.quotes})
        for t in reads:
            first.setdefault(t // 60, t)
        end = min(t for t in reads if t >= row["t"] + 14400)
        went = {t: [100 * (mid[t, m] / mid[row["t"], m] - 1) for m in others if (t, m) in mid] for t in sorted(first.values()) if row["t"] < t <= end}
        return [(round(t - row["t"], 2), round(sum(xs) / len(xs), 4)) for t, xs in went.items()]

    def test_a_signal_is_set_beside_what_could_have_been_bought_without_one(self):
        """제3세션 12/28 "가장 중요한 연구": 산 것 · 안 산 신호 · 급등해서 거른 것을, 같은 때 살 수 있었지만 신호가 없던 종목들과 견준다. 그 종목들에 신호가 켜진 것 · 급등한 뒤인 것 · 호가 차이가 넓은 것 · 지금 못 읽은 것 ·
        점수 설정이 없는 것(BTC)은 넣지 않는다."""
        self.coin(M, self.UP, strong={31})
        self.coin("KRW-SIG", [(0, 80.0), (31, 80.0), (200, 90.0), (999, 90.0)], strong={31}, size=1.8)       # 자리가 없어 못 산 신호
        self.coin("KRW-HOT", [(0, 50.0), (20, 50.0), (25, 52.0), (999, 49.0)], strong={31}, size=1.9)        # 급등해서 거른 것
        self.coin("KRW-UPP", [(0, 50.0), (31, 50.0), (271, 60.0), (999, 60.0)])
        self.coin("KRW-DWN", [(0, 300.0), (999, 200.0)])
        self.coin("KRW-SAM", [(0, 70.0), (999, 70.0)], weak={31})
        self.coin("KRW-JMP", [(0, 50.0), (20, 50.0), (25, 52.0), (999, 52.0)])                              # 신호 없이 급등한 것
        self.coin("KRW-WID", [(0, 10.0), (999, 10.0)])                                                      # 호가 차이 1%
        self.coin("KRW-LST", [(0, 90.0), (999, 90.0)])
        self.lost = {("KRW-LST", 31), ("KRW-DWN", 46)} | {(m, 61) for m in self.coins}                       # 신호가 켜진 분 · 15분 뒤에 한 종목 · 30분 뒤에는 아무것도 못 읽었다
        self.run_main(275, max_open=1, surge_pct=3)
        rows, others = {r["m"]: r for r in self.rows()}, ["KRW-DWN", "KRW-SAM", "KRW-UPP"]
        self.assertEqual({m: (r["kind"], r.get("skip")) for m, r in rows.items()}, {M: ("buy", None), "KRW-SIG": ("signal", None), "KRW-HOT": ("signal", 1)})
        for m, row in rows.items():
            path, lines = self.raw(row)
            self.assertEqual((sorted(lines[0]["head"]["rest"]), lines[0]["head"]["mid"]), (others, {t: bb + 0.05 for t, one, bb in self.quotes if one == m}[row["t"]]))
            self.assertEqual((row["vs"], sorted(map(int, row["vs"])), [row["vs"][k][3] for k in ("5", "15")]), (self.beside(row, others), [1, 5, 15, 30, 60, 240], [3, 2]), m)
            went = [(x["v"][0], x["rest"]) for x in lines if isinstance(x, dict) and "v" in x]
            self.assertEqual((went, len(went)), (sorted(self.every_minute(row, others) + [(1800.0, None)]), 240), m)      # 1분마다의 평균도 적는다. 30분 뒤에는 아무것도 못 읽었다
            self.assertEqual(op.load(path).row(), row)
        self.assertEqual((rows["KRW-SIG"]["vs"]["240"][2], rows[M]["vs"]["240"][2]), (66.7, 33.3))           # SIG +12.5% 는 셋 가운데 UPP(+20%)에만 졌고, M −0.5% 는 DWN(−8%)만 이겼다

    def test_each_signal_is_set_beside_its_own_moment(self):
        """두 신호가 다른 때 켜졌으면 저마다 그때의 값에서 잰다. 앞에서 신호가 켜졌던 종목도 꺼진 뒤에는 견줄 종목이다."""
        self.coin(M, self.UP, strong={31})
        self.coin("KRW-SIG", [(0, 80.0), (999, 85.0)], strong={52})
        self.coin("KRW-UPP", [(0, 50.0), (31, 50.0), (271, 60.0), (999, 60.0)])
        self.run_main(300)
        a, b = sorted(self.rows(), key=lambda r: r["t"])
        self.assertEqual([(r["m"], (r["t"] - self.T0) / 60, sorted(self.raw(r)[1][0]["head"]["rest"])) for r in (a, b)], [(M, 31, ["KRW-SIG", "KRW-UPP"]), ("KRW-SIG", 52, [M, "KRW-UPP"])])
        self.assertEqual((a["vs"], b["vs"]), (self.beside(a, ["KRW-SIG", "KRW-UPP"]), self.beside(b, [M, "KRW-UPP"])))

    def test_the_other_coins_are_still_compared_after_a_restart(self):
        self.coin(M, self.UP, strong={31})
        self.coin("KRW-UPP", [(0, 50.0), (31, 50.0), (271, 60.0), (999, 60.0)])
        self.coin("KRW-SAM", [(0, 70.0), (999, 70.0)])
        self.run_main(44.5)
        self.clock.t += 210                                                                                 # 48분까지 꺼져 있었다: 15분 뒤(46분)와 그다음 분을 놓쳤다. 다시 켠 뒤로는 읽는 초가 10초 밀린다
        self.run_main(275)
        (row,) = self.rows()
        want = self.beside(row, ["KRW-UPP", "KRW-SAM"])
        self.assertEqual((row["vs"], sorted(map(int, row["vs"]))), (want, [1, 5, 30, 60, 240]))
        self.assertEqual([(x["v"][0], x["rest"]) for x in self.raw(row)[1] if isinstance(x, dict) and "v" in x], self.every_minute(row, ["KRW-UPP", "KRW-SAM"]))      # 다시 켜도 신호 때의 값에서 잰다
        self.assertEqual(op.load(self.raw(row)[0]).row(), row)

    def test_the_ten_coins_under_study_are_left_out_until_the_study_ends(self):
        """기존 10종목의 2026-12-24 ~ 2027-01-13 은 급락 연구의 검증 구간이다: 평균에 섞여도 그 값이 새어 나온다."""
        for t0, want in ((1798938000.0, ["KRW-SAM"]), (1799884800.0 - 32 * 60, ["KRW-SAM"]), (1799884800.0 - 31 * 60, ["KRW-DOS", "KRW-SAM"])):
            self.setUpAgain()
            self.T0 = self.clock.t = t0
            self.coin(M, self.UP, strong={31})
            self.coin("KRW-DOS", [(0, 50.0), (999, 50.0)])
            self.coin("KRW-SAM", [(0, 70.0), (999, 70.0)])
            self.run_main(33)
            (name,) = self.files("open")
            tr = op.load(os.path.join(self.dir, "paths", "open", name))
            self.assertEqual((sorted(tr.head["rest"]), tr.head["t"] - t0), (want, 1860.0))

    def test_the_program_can_be_restarted_in_the_middle(self):
        self.coin(M, [(0, 100.0), (31, 100.0), (43, 101.2), (50, 101.0), (110, 101.0), (120, 99.0), (999, 99.0)], strong={31} | set(range(40, 61)))
        self.run_main(60.5)
        self.assertEqual([e["ev"] for e in self.rows(ol.LEDGER_NAME) if e["ev"] in ("buy", "sell")], ["buy"])      # 신호가 켜져 있어 아직 들고 있다
        self.assertEqual(self.files("open"), [e["id"] + ".jsonl" for e in self.rows(ol.LEDGER_NAME) if e["ev"] == "buy"])
        with open(os.path.join(self.dir, "paths", "open", self.files("open")[0]), "a", encoding="utf-8") as f:
            f.write(self.CUT)
        self.clock.t += 150
        self.run_main(275)
        (row,) = self.rows()
        path, lines = self.raw(row)
        self.assertEqual((op.load(path).row(), row["hole"], sum("restart" in x for x in lines if isinstance(x, dict))), (row, 150.0, 1))
        first = min(t for t, m, _ in self.quotes if m == M and t > self.T0 + 60.5 * 60) - row["t"]
        ticks = [(round(t - row["t"], 2), bb) for t, m, bb in self.quotes if m == M and t > row["t"]]
        minutes = [(x["v"][0], x["v"][1], x["v"][4]) for x in lines if isinstance(x, dict) and "v" in x and len(x["v"]) > 4]
        for k, (_name, more) in op.RULES.items():
            want = by_hand(k, more, row["entry"], ticks, minutes, 0.0, [first])
            self.assertEqual(row["out"][k][:2], [want[0], want[1]], k)
        self.assertEqual((row["real"]["why"], row["real"]["sec"]), (row["out"]["now"][1], row["out"]["now"][0]))      # 힘을 잊은 뒤 실제로 판 때와도 같다
        self.assertEqual((row["out"]["now"][:2], row["out"]["any"][0] < first), ([first, "turn"], True))

    def test_a_fill_known_late_and_sold_at_once_keeps_its_result(self):
        """답을 못 받은 매수를 다음 읽기에 알았는데 그새 −2% 밑이라 그 자리에서 팔았다: 장부에 산 줄과 판 줄이 한꺼번에 적힌다."""
        self.coin(M, [(0, 100.0), (31, 100.0), (31.2, 97.0), (999, 97.0)], strong={31})
        self.ex.fail = "timeout_after"
        self.run_main(280)
        self.assertEqual([(e["ev"], e["t"] - self.T0) for e in self.rows(ol.LEDGER_NAME) if e["ev"] in ("buy", "sell")], [("buy", 1880.0), ("sell", 1880.0)])
        (row,) = [r for r in self.rows() if r["kind"] == "buy"]
        self.assertEqual((row["real"]["why"], row["real"]["sec"], row["out"]["now"][1]), ("stop", 0.0, "stop"))

    def test_sold_and_bought_again_in_the_same_pass(self):
        """손절한 바로 그 읽기에 신호가 켜져 다시 샀다: 판 것은 앞의 것이고, 새로 산 것은 따로 따라간다."""
        self.coin(M, [(0, 100.0), (31, 100.0), (39.9, 100.0), (40, 97.0), (60, 97.0), (61, 94.0), (999, 94.0)], strong={31, 40})
        self.run_main(300)
        led = [e for e in self.rows(ol.LEDGER_NAME) if e["ev"] in ("buy", "sell")]
        self.assertEqual([(e["ev"], (e["t"] - self.T0) / 60) for e in led[:3]], [("buy", 31.0), ("sell", 40.0), ("buy", 40.0)])
        got = {r["id"]: r["real"] for r in self.rows()}
        self.assertEqual([(got[e["id"]]["why"], got[e["id"]]["krw"]) for e in led if e["ev"] == "buy"], [(e["why"], e["pnl_krw"]) for e in led if e["ev"] == "sell"])

    def test_a_fill_confirmed_late_counts_from_the_order(self):
        self.coin(M, self.UP, strong={31})
        self.coin("KRW-CCC", [(0, 60.0), (31.1, 60.0), (31.3, 60.0), (999, 60.0)])
        self.ex.fail = "timeout_after"                                                                     # 주문은 들어갔는데 답을 못 받았다 → 다음 읽기에 안다
        self.run_main(275)
        (row,) = [r for r in self.rows() if r["kind"] == "buy"]
        self.assertEqual((row["t"], self.raw(row)[1][0]["head"]["from"]), (self.T0 + 1860, 20.0))
        self.assertEqual((self.raw(row)[1][0]["head"]["mid"], self.raw(row)[1][0]["head"]["rest"], row["vs"]["1"][3]), (100.05, {"KRW-CCC": 60.05}, 1))      # 값은 알게 된 그 읽기의 것
        self.assertEqual((row["real"]["why"], row["real"]["sec"]), (row["out"]["now"][1], row["out"]["now"][0]))
        self.assertEqual([r["kind"] for r in self.rows()].count("signal"), 1)                              # 모르는 동안에는 사지 못한 신호로도 따라간다
        (twin,) = [r for r in self.rows() if r["kind"] == "signal"]                                         # 살 때의 모습으로 가르는 표는 이쪽만 센다: 산 쪽의 머리에 적힌 모습은 20초 뒤의 것이다(제3세션 1/1)
        self.assertEqual((row["lag"], "buy" in row, "lag" in twin, twin["t"], sorted(twin["buy"])), (20.0, False, False, row["t"], sorted(op.BUYS)))
        self.assertEqual(op.load(self.raw(row)[0]).row(), row)
        text = op.tell([row, twin], self.T0 + 86400)
        self.assertIn("▶ 사는 조건을 더하면(어느 것이든 지금처럼 판다): 12/29 15시부터 신호 1번. ", text)
        self.assertIn("다시 산 것까지 하루에 · 늦게 확인돼 뺀 것 1\n", text)

    def test_what_was_bought_is_not_compared_with_itself(self):
        """산 것을 2분 뒤에야 알았고 그때는 신호가 꺼져 있다: 그 종목도 '신호 없이 살 수 있는 것' 이지만 자기 자신과 견주면 안 된다."""
        self.coin(M, self.UP, strong={31})
        self.coin("KRW-CCC", [(0, 60.0), (999, 60.0)])
        self.ex.fail, order = "timeout_after", self.ex.order

        def late(identifier):
            if self.clock.t < self.T0 + 33 * 60:
                raise OSError("timed out")
            return order(identifier)
        self.ex.order = late
        self.run_main(275)
        (row,) = [r for r in self.rows() if r["kind"] == "buy"]
        head = self.raw(row)[1][0]["head"]
        self.assertEqual((head["from"], sorted(head["rest"]), row["vs"]["5"][3], sorted(map(int, row["vs"]))), (120.0, ["KRW-CCC"], 1, [5, 15, 30, 60, 240]))      # 1분 뒤는 이미 지났다

    def test_what_a_person_cleared_has_no_real_result(self):
        self.coin(M, [(0, 100.0), (999, 100.0)], strong={31})
        self.run_main(40)
        tr = ol.LiveTrader(dict(ob.DEFAULTS), self.ex, self.dir, ol.load_state(self.dir))
        tr.s["pos"][M]["stuck"] = True
        tr.save()
        real = ob.Pilot.on_poll

        def on_poll(me, now, quotes):                                                                      # 돌고 있는 동안 다른 창에서 정리했다
            if me.style == "taker" and now == self.T0 + 45 * 60:
                self.assertIsNotNone(ol.forget(self.dir, M, 5900.0, now=now))
            return real(me, now, quotes)
        self.run_main(280, patches=[mock.patch.object(ob.Pilot, "on_poll", on_poll)])
        (row,) = self.rows()
        self.assertEqual((row["real"], row["out"]["hold"][1]), (None, "time"))

    # ---------------------------------------------------------------- 매수를 쉬는 동안('매수 쉬기' 버튼 = STOP 파일)에도 기록은 이어진다
    def test_with_buying_paused_every_signal_is_still_recorded(self):
        self.coin(M, self.UP, strong={31, 70, 71})
        self.coin("KRW-BBB", [(0, 80.0), (999, 85.0)], strong={52})
        stop = os.path.join(self.dir, ol.STOP_NAME)
        with open(stop, "w", encoding="utf-8") as f:
            f.write("button\n")
        self.run_main(320)
        self.assertEqual((self.rows(ol.LEDGER_NAME), os.path.exists(stop)), ([], True))                     # 한 번도 사지 않았다
        rows = sorted(self.rows(), key=lambda r: r["t"])
        self.assertEqual([(r["kind"], r["m"], (r["t"] - self.T0) / 60, r["full"]) for r in rows], [("signal", M, 31, True), ("signal", "KRW-BBB", 52, True), ("signal", M, 70, True)])
        self.assertEqual((sorted(rows[0]["out"]), sorted(rows[0]["again"])), (sorted(op.RULES), sorted(op.CHAINS)))      # 파는 법도 다시 사는 것도 그대로 견준다
        self.assertGreater(len(rows[0]["again"]["s10"][0]), 0)

    def test_what_is_held_when_buying_is_paused_is_sold_as_usual(self):
        """돌고 있는 동안 '매수 쉬기' 를 누르고(40분) '다시 사기' 를 눌렀다(85분). 다시 켜지 않으므로 그다음 신호부터 곧바로 산다."""
        self.coin(M, self.UP, strong={31})
        self.coin("KRW-BBB", [(0, 80.0), (999, 85.0)], strong={52})
        self.coin("KRW-CCC", [(0, 60.0), (999, 60.0)], strong={90})
        stop = os.path.join(self.dir, ol.STOP_NAME)

        def fetch(markets):
            minute = (self.clock.t - self.T0) / 60
            if minute == 40:
                with open(stop, "w", encoding="utf-8") as f:
                    f.write("button\n")
            elif minute == 85:
                os.remove(stop)
            return self.fetch(markets)
        self.run_main(300, patches=[mock.patch.object(ob, "fetch_quotes", fetch)])
        led = [(e["ev"], e["m"], e.get("why")) for e in self.rows(ol.LEDGER_NAME) if e["ev"] in ("buy", "sell") and e["t"] < self.T0 + 95 * 60]
        self.assertEqual([x[:2] for x in led], [("buy", M), ("sell", M), ("buy", "KRW-CCC")])
        self.assertIn(led[1][2], ("turn", "stop"))
        self.assertEqual(sorted((r["kind"], r["m"]) for r in self.rows()), [("buy", M), ("signal", "KRW-BBB")])      # 쉬는 동안의 신호도 끝까지 적었다(CCC 는 아직 4시간이 안 됐다)

    # ---------------------------------------------------------------- 매매에는 아무 영향이 없다
    def test_trading_is_the_same_whether_it_works_or_breaks(self):
        def boom(*_a, **_k):
            raise RuntimeError("기록이 고장 났다")
        self.coin(M, self.UP, strong={31})
        self.coin("KRW-BBB", [(0, 50.0), (40, 50.0), (60, 48.0), (999, 48.0)], strong=set(range(31, 36)), size=1.8)
        seen = {}
        for name, broken in (("그대로", ()), ("켤 때", ("__init__",)), ("돌 때", ("step", "close", "day_text")), ("잔량", ("remember",)), ("디스크", ("disk",))):
            self.td.cleanup()
            self.setUpAgain()
            patches = [mock.patch.object(op.Recorder, k, boom) for k in broken if k != "disk"]
            if "disk" in broken:
                patches.append(mock.patch.object(op, "open", mock.Mock(side_effect=OSError(28, "No space left on device")), create=True))
            self.run_main(300, patches=patches)
            led = [{k: v for k, v in e.items()} for e in self.rows(ol.LEDGER_NAME)]
            seen[name] = (self.ex.placed, led, [x for x in self.said if not x.startswith("⚠")])
            self.assertEqual(any("매매는 그대로다" in x for x in self.said), bool(broken), name)
            self.assertLess(sum("⚠" in x for x in self.said), 4, name)                                     # 같은 탈을 읽기마다 알리지 않는다
        self.assertEqual(len(seen["그대로"][0]), 4)
        for name in seen:
            self.assertEqual(seen[name], seen["그대로"], name)

    def setUpAgain(self):
        coins = self.coins
        self.setUp()
        self.coins = coins

    def test_what_was_done_before_it_was_on_is_left_alone(self):
        self.coin(M, self.UP, strong={31})
        self.run_main(275)
        self.run_main(300)
        self.assertEqual((len(self.rows()), self.files("open")), (1, []))

    def test_a_sudden_stop_loses_a_minute_at_most(self):
        self.coin(M, self.UP, strong={31})
        self.run_main(60, patches=[mock.patch.object(op.Recorder, "close", lambda me: None)])
        with open(os.path.join(self.dir, "paths", "open", self.files("open")[0]), encoding="utf-8") as f:
            last = [x for x in map(json.loads, f) if isinstance(x, list)][-1]
        self.assertGreaterEqual(last[0], (60 - 31 - 1) * 60 - 20)

    def test_a_sale_belongs_to_the_latest_buy_still_open(self):
        rec = op.Recorder(self.dir)
        rec.open = {i: op.Trace(head(id=i, t=t)) for i, t in (("a", 1000.0), ("b", 3000.0), ("c", 2000.0))}
        e = {"ev": "sell", "m": M, "t": 4000.0, "why": "stop", "bb": 98.0, "funds": 5000.0, "fee": 2.5, "pnl_krw": -102.5, "closed": True}
        for want in ("b", "bc", "abc", "abc"):
            rec.sold(e)
            self.assertEqual("".join(sorted(i for i in rec.open if rec.open[i].closed)), want)
        self.assertEqual(rec.open["b"].row()["real"]["krw"], -102.5)

    def test_a_half_written_ledger_line_waits_until_it_is_whole(self):
        rec = op.Recorder(self.dir)
        with open(os.path.join(self.dir, ol.LEDGER_NAME), "a", encoding="utf-8") as f:
            f.write('{"ev": "x"}\n{"ev": ')
            f.flush()
            self.assertEqual(rec.news(), [{"ev": "x"}])
            f.write('"y"}\n')
            f.flush()
            self.assertEqual((rec.news(), rec.news()), ([{"ev": "y"}], []))

    def test_a_sale_that_comes_after_the_four_hours_is_waited_for(self):
        """4시간이 되어 팔려는데 거절당해 늦게 팔았다: 기다려 실제 결과를 적되, 그 뒤의 값으로 '어디까지 갔나' 를 늘리지 않는다."""
        self.coin(M, [(0, 100.0), (31, 100.0), (271, 100.0), (271.3, 104.0), (999, 104.0)], strong={31})
        tries = []

        def refuse(oid):
            if "-b-" not in oid and len(tries) < 2:
                tries.append(oid)
                self.ex.fail = "reject"
        self.ex.on_place = refuse
        self.run_main(281)
        (row,) = self.rows()
        self.assertEqual((len(tries), row["out"]["now"][:2], row["real"]["why"], row["n"]), (2, [14400.0, "time"], "time", 720))
        self.assertTrue(14400 < row["real"]["sec"] < 15000)
        self.assertLess(row["best"][1], 0.1)

    def test_many_open_files_are_read_a_second_at_a_time(self):
        """되살리는 데 오래 걸려도 파는 일을 막지 않는다: 1초마다 끊고, 그동안 판 것은 장부에서 나중에 읽는다."""
        self.coin(M, [(0, 100.0), (31, 100.0), (80.4, 100.0), (81, 97.0), (999, 97.0)], strong={31})
        self.run_main(80.5)
        name = self.files("open")[0]
        with open(os.path.join(self.dir, "paths", "open", name), encoding="utf-8") as f:
            text = f.read()
        for i in range(3):                                                                                 # 앞서 읽힐 것들(이름이 앞이다)
            with open(os.path.join(self.dir, "paths", "open", "a%d.jsonl" % i), "w", encoding="utf-8") as f:
                f.write(text.replace('"id": "%s"' % name[:-6], '"id": "a%d"' % i).replace('"m": "%s"' % M, '"m": "KRW-BTC"'))
        with open(os.path.join(self.dir, "paths", "open", "a3.jsonl"), "w", encoding="utf-8") as f:
            f.write('{"head": {"id": "a3"}}\n')                                                            # 읽지 못하는 파일: 넘어간다
        self.clock.t += 60
        spent, when, load = itertools.count(0, 0.6), [], op.load
        self.run_main(290, patches=[mock.patch.object(op, "time", mock.Mock(wraps=op.time, perf_counter=lambda: next(spent))),             # 볼 때마다 0.6초가 지나 있다 → 한 번에 하나씩
                                    mock.patch.object(op, "load", lambda path: when.append(self.clock.t) or load(path))])
        self.assertEqual([t - when[0] for t in when], [0, 20, 40, 60, 80])
        self.assertEqual(self.files("open"), ["a3.jsonl"])
        (row,) = [r for r in self.rows() if r["id"] == name[:-6]]
        sold = [e for e in self.rows(ol.LEDGER_NAME) if e["ev"] == "sell"][0]
        self.assertEqual((row["real"]["why"], row["real"]["sec"], sold["t"]), ("stop", sold["hold_sec"], self.T0 + 4820 + 60))             # 다시 켜진 첫 읽기에 팔았다
        self.assertEqual(len(self.rows()), 4)
        self.assertEqual(sum("남기지 못했다" in x for x in self.said), 1)

    def test_what_could_not_be_finished_is_done_after_the_next_start(self):
        self.coin(M, self.UP, strong={31})
        self.run_main(274, patches=[mock.patch.object(op.gzip, "open", mock.Mock(side_effect=OSError(5, "I/O error")))])
        self.assertEqual((self.rows(), len(self.files("open"))), ([], 1))
        self.run_main(276)
        (row,) = self.rows()
        self.assertEqual((self.files("open"), self.files("raw"), row["real"]["why"], row["out"]["now"][1]), ([], [row["id"] + ".jsonl.gz"], "turn", "turn"))

    def test_a_disk_that_fills_up_stops_the_file_not_the_comparison(self):
        self.coin(M, self.UP, strong={31})
        self.run_main(275)
        (want,) = self.rows()
        self.setUpAgain()
        real, tried = open, []

        def full(path, mode="r", **more):
            if mode == "a" and self.clock.t > self.T0 + 40 * 60:
                tried.append(self.clock.t)
                raise OSError(28, "No space left on device")
            return real(path, mode, **more)
        self.run_main(275, patches=[mock.patch.object(op, "open", full, create=True)])
        (row,) = self.rows()
        self.assertEqual((dict(row, raw=True), row["raw"]), (want, False))
        self.assertEqual((len(tried), sum("남기지 못했다" in x for x in self.said)), (1, 1))                  # 못 쓴 파일에는 다시 쓰지 않고, 한 번 알린다

    def test_a_low_disk_keeps_only_the_answers(self):
        self.coin(M, self.UP, strong={31})
        self.run_main(275, patches=[mock.patch.object(op.shutil, "disk_usage", lambda p: mock.Mock(free=5e8))])
        (row,) = self.rows()
        self.assertEqual((self.files("raw"), self.files("open"), row["raw"], row["real"]["why"]), ([], [], False, "turn"))

    def test_old_files_are_removed_and_the_answers_stay(self):
        """90일. 디스크가 2GB 밑이면 30일."""
        for free, left in ((5e9, ["20261019", "20261217", "20261218", "20270117"]), (1.5e9, ["20261218", "20270117"])):
            self.setUpAgain()
            self.coin(M, self.UP, strong={31})
            for day in ("20261018", "20261019", "20261217", "20261218"):
                os.makedirs(os.path.join(self.dir, "paths", "raw", day))
                open(os.path.join(self.dir, "paths", "raw", day, "x.jsonl.gz"), "w").close()
            self.run_main(275, patches=[mock.patch.object(op.shutil, "disk_usage", lambda p: mock.Mock(free=free))])
            self.assertEqual((sorted(os.listdir(os.path.join(self.dir, "paths", "raw"))), len(self.rows())), (left, 1))

    # ---------------------------------------------------------------- 급락 연구의 검증 구간, 아침 글
    def test_the_research_window_is_recorded_but_not_shown_until_it_ends(self):
        self.T0 = 1798938000.0                                                                             # 2027-01-03 01:00 UTC
        self.clock.t = self.T0
        self.coin("KRW-DOS", self.UP, strong={31})
        self.coin(M, self.UP, strong={31})
        self.run_main(275)
        self.assertEqual({r["m"]: r.get("blind_until") for r in self.rows()}, {"KRW-DOS": 1799884800, M: None})
        folder = os.path.join(self.dir, "paths")
        for now, want in ((self.clock.t, ([M], 1)), (1799884799.0, ([M], 1)), (1799884800.0, (["KRW-DOS", M], 0))):
            rows, hidden = op.visible(op.each(folder), now)
            self.assertEqual((sorted(r["m"] for r in rows), hidden), (sorted(want[0]), want[1]))
            text = op.tell(op.each(folder), now)                                                           # 아침 글도 같다
            self.assertEqual(("\n· 산 것 %d번 " % len(want[0]) in text, text.count("빼 둔 것 1")), (True, want[1]))
        self.assertEqual(list(op.each(folder, self.T0 + 1861)), [])                                        # 아침 글은 그때보다 앞의 것은 세지 않는다

    def test_the_morning_message_says_what_other_ways_would_have_given(self):
        self.T0 = 1800230400.0 - 280 * 60                                                                  # 280분째에 날이 바뀐다(09:00 KST)
        self.clock.t = self.T0
        self.coin(M, [(31, 100.0), (43, 101.1), (60, 99.5), (999, 99.5)], strong={31})
        self.coin("KRW-BBB", [(0, 50.0), (999, 50.0)])                                                      # 같은 때 살 수 있던 다른 종목 셋: 그대로 · 내린 것 · 오른 것
        self.coin("KRW-CCC", [(0, 300.0), (31, 300.0), (271, 280.0), (999, 280.0)])
        self.coin("KRW-DDD", [(0, 200.0), (31, 200.0), (271, 220.0), (999, 220.0)])
        self.run_main(282)
        (row,) = self.rows()
        (at,) = [i for i, x in enumerate(self.said) if "지난 하루" in x]
        text = "\n".join(x for x in self.said[at:] if x[0] in "☀▶")                                         # 길면 ▶ 앞에서 끊어 두 번에 보낸다
        now, less = row["out"]["now"][2], lambda k: row["out"][k][2] - row["out"]["now"][2]
        real, top = [e for e in self.rows(ol.LEDGER_NAME) if e["ev"] == "sell"][0], 101.1
        cost = real["funds"] - real["fee"] - real["pnl_krw"]
        self.assertIn("\n📈 산 뒤 꼭대기에서 팔았으면 얼마였나로 나눈 것(꺾이면 팔기부터 1건) → 실제로 끝난 값\n· 0.5 ~ 1%%: 1건 · 평균 %+.2f%% · %+.0f원\n📒 산 뒤 4시간을" % (100 * real["pnl_krw"] / cost, real["pnl_krw"]), text)
        self.assertEqual((real["top"], 0.5 < 100 * (top * 0.9995 / row["paid"] - 1) < 1), (top, True))
        for k, name in op.STOPS.items():                                                                    # 처음 판 데까지 | 자리 셋에 차례로, 다시 사기 앞뒤
            self.assertIn("\n· %s: 모두 %+.0f원 · 이김 100%% · 이길 때 %+.2f%%%s | 하루 %+.0f원, 다시 산 것까지 %+.0f원(모두 1번)\n" % (
                name, 60 * now, now, "" if k == "now" else " · 막은 손실 +0원 · 놓친 이익 +0원 · 돌아온 것 0번", 60 * now, 60 * now), text)
        table = row["out"]["ladder"]                                                                        # 꺾임 대신 정해 둔 값(+0.1%)에: 이것만 다르다
        self.assertEqual((table[1], 0.05 < table[2] < 0.11, now > 0.4), ("keep", True, True))
        for ways in (op.FALL, op.KEEP):
            for k, name in ways.items():
                got = row["out"][k][2]
                self.assertIn("\n· %s: 하루 %+.0f원%s · 산 것 모두 1번 · 이김 100%% · 이길 때 %+.2f%%%s\n" % (
                    name, 60 * got, "" if k == "s10" else "(지금보다 하루 %+.0f원 · 나은 날 0/1)" % (60 * (got - now) + 0.0), got, "" if k == "s10" else " · 지금보다 먼저 판 것 0(막은 손실 +0원 · 놓친 이익 +0원 · 돌아온 것 0)"), text)
        one = lambda k: (lambda xs: "%+.0f원(모두 %d번 · 한 번 %+.2f%%)" % (60 * sum(xs), len(xs), sum(xs) / len(xs)))([now] * row["buy"][k][0] + [leg[4] for leg in row["buy"][k][1]])      # 신호가 31분 한 번뿐이라 처음 산 것이거나, 몇 분 뒤에 산 것이다
        self.assertEqual({k: (first, [round((row["t"] + leg[0] - self.T0) / 60) for leg in legs]) for k, (first, legs) in row["buy"].items()},
                         dict({k: (1, []) for k in op.BUYS}, w1=(0, [32]), w3=(0, [34]), w5=(0, [36]), s1=(0, []), s3=(0, []), s5=(0, [])))
        self.assertIn("(12/28 부터)\n▶ 사는 조건을 더하면(어느 것이든 지금처럼 판다): 12/29 15시부터 신호 1번. 맞는 것 ↔ 아닌 것의 한 번 평균 · 30분 안에 −1% 로 떨어진 비율 | 그것만 자리 셋에 차례로 사면, 다시 산 것까지 하루에\n"
                      + "".join("· %s: 1번 %+.2f%% · 0%%%s | %s\n" % (name, now, "" if k == "now" else " ↔ 없음", one(k if k != "now" else "up")) for k, name in [("now", "지금 그대로")] + [(k, v[0]) for k, v in op.BUYS.items() if v[1]])
                      + "· 손해 보고 판 종목은 새 신호에만 다시: %s\n· 신호 1분 뒤에: %s / 3분 뒤에: %s / 5분 뒤에: %s\n" % tuple(map(one, ("fresh", "w1", "w3", "w5")))
                      + "· 1분 뒤에도 켜져 있으면: +0원(모두 0번) / 3분 뒤에도: +0원(모두 0번) / 5분 뒤에도: +0원(모두 0번)\n▶ 번 것을 지키면 — 신호가 켜져 있어도 판다(어느 것이든 −1% 에는 판다): 12/29 15시부터 산 신호 1번을", text)
        self.assertIn("\n· 지금의 법으로 +0.5% 넘게 갔다가 잃고 끝난 것 0번(산 것 0) +0원: 꺾였을 때 신호가 켜져 있어 둔 것 0 · 파는 자리(+0.2% 위)를 한 번에 지나친 것 0\n· 으뜸 '거기에, +1%부터는 꼭대기를 따라가며': 지금보다 하루 +0원 · 나은 날 0/1\n"
                      "▶ 손실 쪽에서도 꺾임을 보면(어느 것이든 −1% 에는 판다): 12/29 9시부터 산 신호 1번을", text)
        self.assertIn("\n· 같은 신호를 앞의 법으로 팔았으면 하루에: 단계별 %+.0f원 · −1%% + 본전 지키기 %+.0f원\n" % (60 * now, 60 * now), text)
        self.assertIn("\n· 으뜸 '상승 실패 감지': 지금보다 하루 +0원 · 나은 날 0/1\n▶ 손절 폭마다: 산 것과 안 산 신호 1번을 같은 때 6,000원씩 사서 처음 판 데까지(막은", text)
        self.assertIn("원, 다시 산 것까지 %+.0f원(모두 1번)\n· 으뜸 '−1%% + 본전 지키기': −2%%보다 하루 +0원 · 나은 날 0/1\n▶ 신호가" % (60 * now), text)
        h = {k: v[:2] for k, v in row["vs"].items()}
        self.assertIn("나은 날 0/1\n▶ 신호가 종목을 잘 고르나: 신호 뒤 값이 움직인 % ↔ 같은 때 살 수 있었지만 신호가 없던 종목들의 평균(비용 빼기 전)\n"
                      + "· 산 것 1번: 5분 %+.2f ↔ %+.2f · 30분 %+.2f ↔ %+.2f · 4시간 %+.2f ↔ %+.2f\n" % tuple(h["5"] + h["30"] + h["240"])
                      + "· 산 것과 안 산 신호를 합쳐 30분 뒤: 신호 쪽이 %+.2f%%p — 아직 모른다 · 다른 종목의 33%% 보다 나았다\n▶ 사는 쪽" % (h["30"][0] - h["30"][1]), text)
        rest = [less(k) for k in op.TELL if k != op.MAIN]
        self.assertIn("\n· 산 것 1번 %+.2f%% · 0%%\n· 5분 안에 본전까지 오르는 것을 보고 샀으면: 1번 가운데 1번 %+.2f%% · 0%%\n▶ 그 밖의 파는 법: 손절 −2%%에 더하면 한 번에 몇 %%p (산 것)\n· 힘이 다 빠지면: %+.2f\n"
                      "· 나머지 %d가지는 아직 모른다(%+.2f ~ %+.2f)\n" % (now, row["up"]["out"][2], less("g8"), len(rest), min(rest), max(rest)), text)
        self.setUpAgain()
        self.run_main(282, patches=[mock.patch.object(op.Recorder, "day_text", mock.Mock(side_effect=KeyError("x")))])
        self.assertEqual(sum("지난 하루" in x for x in self.said), 1)                                       # 견주기가 탈 나도 아침 글은 간다

    def test_the_whole_morning_message_fits(self):
        """텔레그램은 한 번에 4,096자까지만 받는다(그림 글자는 두 자). 모든 줄이 다 나오고 수가 이렇게 클 때도 세 번이면 다 간다(12/31 의 진짜 글에 그 뒤의 새 줄들을 더해도 세 번이다). 끊는 데는 ▶ 앞이다."""
        self.T0 = 1800230400.0 - 60
        self.clock.t = self.T0
        self.coin(M, self.UP)
        r, rows, sold, make = random.Random(1), [], [], Report("test_the_table")
        for i in range(3000):
            net = r.choice((-2.13, -0.51, 0.24, 1.38))
            row = make.row(0, net, kind="buy" if i % 3 == 0 else "signal", late=r.choice(("", "", "surge")), late4=r.choice(("", "surge")), lv={"-1": [60, 0.3]} if net < -1 else {}, bb=r.choice((99.9, 99.7)),
                           up=r.choice((None, {"sec": 9, "entry": 100.1, "fell": 1, "out": [100.0, "turn", net]})), sig={"score": r.choice((1.0, 1.3))})
            row.update(id="r%d" % i, t=self.T0 - 14400 - 86400 * (i % 20) - i % 7, at=dict(row["at"], chg30=r.choice((-1.0, 1.0)), on=r.choice((0, 60)), chg60=1.0, place=0.4))
            if row["late"] and row["kind"] == "signal":
                row["skip"] = 1
            elif row["kind"] == "signal" and i % 4 == 0:
                row["skip"] = 2
            for k in op.RULES:
                if k != "now":
                    row["out"][k], row["far"][k] = [90.0, "even", net + r.uniform(-0.2, -0.1)], [-0.4, 3.0]
            row["vs"] = {str(h): [r.uniform(-12, -11), r.uniform(-12, -11), 47.0, 9] for h in op.VS}
            row["again"] = {k: [[[200.0, 100.0, 5000.0, "stop", r.choice((-1.13, 0.4)), 200.0, 1.1]]] * (1 + (k in op.FRESH)) for k in op.CHAINS}
            row["buy"], row["kept"] = {k: [int(r.random() < 0.7), row["again"]["s10"][0]] for k in op.BUYS}, i % 2
            if i % 3:
                row["till"] = {k: r.choice((0.0, 3.0)) for k in op.RULES if k != "now"}
            rows.append(row)
        for i in range(3000):
            top, pnl = r.choice((99.9, 100.2, 100.4, 100.8, 101.5, 103.0)), r.uniform(-130, 100)
            sold.append({"ev": "sell", "t": self.T0 - 90000 - 600 * i, "m": "KRW-DOS" if i % 5 == 0 else M, "funds": 6000.0 + pnl + 3, "fee": 3.0, "pnl_krw": pnl, "qty": 60.0, "top": top if i < 2000 else None, "hold_sec": 600.0,
                         "why": "stop" if pnl < -80 else "turn", "closed": True, "stop": 0.02 if i % 2 else 0.01})
        for d in ("paths", "probe"):
            os.makedirs(os.path.join(self.dir, d))
        ob.append_lines(os.path.join(self.dir, "paths", "whatif.jsonl"), rows)
        ob.append_lines(os.path.join(self.dir, ol.LEDGER_NAME), sold)
        ob.append_lines(os.path.join(self.dir, "probe", "probe.jsonl"), [{"m": M, "t": self.T0 - 9000, "quick": {"net": 0.5, "slow": 0.4, "sec": 9.0, "why": "turn"}, "stops": {k: [9.0, -1.0, 8.0, -0.9] for k in op.STOPS}}])
        import test_ob_front as tf                           # 저쪽이 이 파일을 부르므로 여기서 부른다
        import test_ob_tide as tt
        sums, tide = [x(self.T0 + 60) for x in oc.PARTS], []
        spans = ("10", "30", "60", "300")
        for i in range(3000):
            out = {k: [9.0 + 991.0 * (k == "base"), k if k == "stall" else "cause" if k != "base" else "stop", r.uniform(-1.4, -1.0) if k != "base" or i % 2 else 0.6] for k in oc.NEEDS}
            row = ({"id": "c%d" % i, "kind": "signal", "m": "KRW-C%d" % (i % 40), "t": self.T0 - 14400 - 86400 * (i % 16) - i % 7, "at": {"on": 0}, "sig": {"score": 1.0}, "full": i % 50 > 0, "hole": 5.0, "flow": i % 60 > 0, "rest": 1,
                        "blind_until": 9e9 if i % 40 == 1 else 0, "out": out, "again": {k: [[[2000.0, 100.0, 5000.0, "stop", -1.13, 2000.0, 1.1]], []] for k in oc.NEEDS}, "saw": [9.0, {k: [int(r.random() < 0.5), None] for k in oc.SIGNS}],
                    "after": {k: 0.3 for k in ("cut", "cause", "stall")}, "rise": {"up": 20.0} if i % 3 else {}, "when": {"15": [15.0, -0.1, r.uniform(-1.4, -1.0), 3]}, "tries": {"2": [15.0, -1.2]},
                    "before": {"chg": dict.fromkeys(spans, r.uniform(-12, -11)), "bid": dict.fromkeys(spans, 11.1), "ask": dict.fromkeys(spans, 0.11), "flow": dict.fromkeys(spans, [9e6, 8e6]), "usual": [9, 9], "rel": [-11.1, r.uniform(-12, -11)],
                               "spread": 0.49, "step": 0.11, "low5": r.choice((-0.1, 0.1, None)), "stand": r.uniform(1700, 1800), "signs": {k: [int(r.random() < 0.5), 1.0] for k in oc.FORCE}},
                    "went": [20.0 if i % 2 else None, 30.0], "high": {"240": 1.0}, "only": [1, [[2000.0, 100.0, 5000.0, "stop", -1.13, 2000.0, 1.1]]], "turn": [r.choice((0, 1, 1, None)), [[2000.0, 100.0, 5000.0, "stop", -1.13, 2000.0, 1.1]]],
                    "pick": {k: [int(r.random() < 0.5), [[2000.0, 100.0, 5000.0, "stop", -1.13, 2000.0, 1.1]]] for k in oc.PICKS},
                    "lim": {k: [i % 2, [[20.0, 99.9, 5000.0, "stop", r.uniform(-1.4, -1.0), 0.0, 1.1]] * (i % 3 + 1)] for k in oc.LIMITS}})
            row["out"]["stall"][0] = 15.0 + 9.0 * (i % 4 > 0)
            for x in sums:
                x.add(row)
            nets = {k: r.uniform(-1.4, -1.0) if r.random() < 0.9 else None for k in "abcd"}
            tide.append(tt.one(i, base=(1000.0, "stop", r.choice((-1.13, 0.6))), strong=i % 2, mirror=i % 7, again=(-1.13,), turned=(int(i % 7 > 3), (-1.13, 0.4)), id="d%d" % i, full=i % 50 > 0,
                               t=op.START + 600.0 * i if i % 3 == 0 and i < 1500 else ot.TIDE_FROM + 86400.0 * (i % 16) + i, **nets))
            tide[-1]["out"].update(a60=[9.0, "flow", -1.21], a30=[9.0, "flow", -1.21])
        ob.save_json(os.path.join(self.dir, "probe", oc.TEXT), {"day": int((self.T0 + 60) // 86400), "lines": [line for x in sums for line in x.lines()]})
        ob.append_lines(os.path.join(self.dir, "probe", ot.ROWS), tide)
        ob.append_lines(os.path.join(self.dir, "probe", tf.fr.ROWS), [tf.one(i, i % 16, r.choice((0, 0, 1, None)), r.uniform(-1.4, -1.0), (-1.13,), tired=r.choice((0, 1, None)), lean=r.choice((0, 1, None))) for i in range(3000)])
        for x in (ot, tf.fr):                                # 탐지기가 까닭에 이어 흐름의 줄과 맨 앞 호가의 줄을 더 적는다
            for _ in x.morning(os.path.join(self.dir, "probe"), self.T0 + 60):
                pass
        self.run_main(3)
        (at,) = [i for i, x in enumerate(self.said) if "지난 하루" in x]
        parts = [x for x in self.said[at:] if x[0] in "☀▶"]
        self.assertEqual((len(parts), [x[0] for x in parts], parts[1][:3] != "▶️ "), (3, ["☀", "▶", "▶"], True))
        self.assertLess(max(len(x.encode("utf-16-le")) // 2 for x in parts), 4096)
        text = "\n".join(parts)
        for want in ["📊 실제로 끝난 3000건", "· 그 가운데 손절 −2%로 산 1500건: ", "· 본전에도 못 간 비율: 손절 −2%로 산 것 ", "▶ 사는 조건을 더하면", "으뜸 '앞의 셋 다': 맞는 것이", "▶ 번 것을 지키면", "· 지금의 법으로 +0.5% 넘게 갔다가 잃고 끝난 것 ", "으뜸 '거기에, +1%부터는", "▶ 손실 쪽에서도 꺾임을 보면", "· 같은 신호를 앞의 법으로 팔았으면 하루에: 단계별",
                     "으뜸 '상승 실패 감지'", "▶ 손절 폭마다: ", " | 하루 ", "으뜸 '−1% + 본전 지키기'", "📈", "📒", "들고 있는 것을 5초 대신", "5초 → 1초", "화살표는",
                     "+0.2% 갔다가 본전 밑으로 온", "▶ 신호가 종목을", "합쳐 30분 뒤", "나은 날", "돌아온 것", "▶ 사기 직전의 모습: ", "힘 표시(매수벽 버팀 · ", "으뜸 '셋 이상이면 산다': ", "▶ 1/1에 더한 사는 조건 둘: ", "으뜸 '산 쪽 몫이 늘고 있을 때만 산다': 늘고 있던 것 ", "으뜸 '호가 차이도 넓고 5분 저점도 낮아진 것만 안 산다': 남긴 것 ", "▶ 떨어진 까닭까지 보고 손절하면", "으뜸 '표시 셋 이상이면 판다'", "▶ 산 직후부터 보면: ", "· 15초까지 못 오른 것 ", "표시가 셋이면 판다'(−0.5%를 안 기다림): 먼저 판 ",
                     " | 12/31 12시부터 내려앉은 때에 이미 셋 ", " | 15초에 이미 셋 ", " | 한 번도 못 오르고 ", "▶ 호가 차이 0.2% 안과 5분 저점 유지를 함께 보면: ", "으뜸 '호가 차이가 맞을 때 저점도 맞으면': 깨진 것보다 ", "▶ 지정가로 샀으면(", "으뜸 '지정가로 산 것 − 모두 바로 산 것': 한 번에 ",
                     "▶ 살 때 이미 힘이 빠지고 있었나(사도 덜 오르고 맨 앞 매수 잔량도 줄던 때): ", "↔ 아닌 때 ", " | 하나씩: 덜 오름 ", " · 그런 때는 안 사면 ",
                     "▶ 흐름(체결 · 호가)을 보고 사고팔면: ", "으뜸 'A 꺾이면 먼저 팔기': 먼저 판 ", "으뜸 '흐름이 돌아선 분에만 사기': 한 번에 ", "· (참고) 12/28 9시 ~ 01/01 9시의 "] + ["· " + x for x in op.KINDS + op.PEAK_NAMES] + [
                         "· %s: " % op.RULES[k][0] for k in op.TELL] + ["· %s: 모두" % x for x in op.STOPS.values()] + ["· %s: 하루" % x for x in tuple(op.FALL.values()) + tuple(op.KEEP.values())] + ["· %s: " % x[0] for x in op.BUYS.values() if x[1]] + [" %s: " % x[0] for x in op.BUYS.values()] + ["· " + x[0] for x in op.SIDES if x[5]]:
            self.assertIn(want, text)

    def test_the_morning_message_is_counted_a_little_at_a_time(self):
        """한 달치를 09:00 에 한꺼번에 세면 그동안 팔지 못한다. 08:00 부터 읽을 때마다 SLICE 초어치씩 세어 두어도, 그 사이에 끝난 것까지 한꺼번에 센 것과 같은 글이 나온다."""
        day, make = 1800230400.0, Report("test_the_table")
        rows = [dict(make.row(i, (0.5, -1.2, 0.1)[i % 3], kind="buy" if i % 2 else "signal"), id="r%d" % i, t=day - 86400 * (i % 9) - 20000 - i) for i in range(14)]
        path = os.path.join(self.dir, "paths", "whatif.jsonl")
        os.makedirs(os.path.dirname(path))
        rec, counted = op.Recorder(self.dir), []

        def look(t):
            with mock.patch.object(op.Morning, "add", autospec=True, side_effect=op.Morning.add) as add, mock.patch.object(op, "SLICE", 0.0):      # 0 = 한 번에 한 줄
                rec.ahead(t)
            counted.append(add.call_count)
        look(day - op.AHEAD - 5)
        self.assertEqual((counted, rec.early), ([0], (None, None, None)))                                  # 아직 때가 아니다
        look(day - 3600)                                                                                    # 적힌 것이 하나도 없던 때
        ob.append_lines(path, [dict(rows[0], id="old", t=day - op.TELL_DAYS * 86400 - 1)] + rows[:4] + rows[:1] + rows[4:5])
        for n in range(9):
            look(day - 3500 + 5 * n)
        self.assertEqual(counted, [0, 0, 0, 1, 1, 1, 1, 0, 1, 0, 0])                                       # 한 달 앞의 것과 두 번 적힌 것은 넘긴다
        ob.append_lines(path, rows[5:9])                                                                    # 그 사이에 끝난 것
        look(day - 3000)
        self.assertEqual(counted[11:], [1])
        ob.append_lines(path, rows[9:])                                                                     # 다 세지 못한 채 09:00 이 됐다
        whole = op.tell(op.each(os.path.join(self.dir, "paths"), day + 3 - op.TELL_DAYS * 86400), day + 3)
        self.assertIn("\n· 산 것 7번 ", whole)
        with mock.patch.object(op, "tell", mock.Mock(side_effect=AssertionError("처음부터 다시 셌다"))):
            self.assertEqual(rec.day_text(day + 3), whole)
        self.assertEqual((rec.early, rec.day_text(day + 4)), ((None, None, None), whole))                  # 세어 둔 것은 한 번만 쓴다. 없으면(09:00 뒤에 띄웠으면) 처음부터 센다
        ob.append_lines(path, [dict(rows[0], id="blind", blind_until=day + 9)])                             # 이튿날이면 보아도 되는 것
        whole = op.tell(op.each(os.path.join(self.dir, "paths")), day + 3)
        self.assertIn("빼 둔 것 1", whole)
        rec.ahead(day - 60)
        self.assertEqual(rec.day_text(day + 86400 + 3), op.tell(op.each(os.path.join(self.dir, "paths")), day + 86400 + 3))      # 그 아침을 놓쳤으면 쓰지 않는다
        rec.ahead(day - 60)
        rec.ahead(day + 86400 - 60)                                                                         # 놓친 채로 이튿날 08시대가 되면 그날 것을 새로 세어 둔다
        want = op.tell(op.each(os.path.join(self.dir, "paths")), day + 86400 + 3)
        with mock.patch.object(op, "tell", mock.Mock(side_effect=AssertionError("처음부터 다시 셌다"))):
            self.assertEqual(rec.day_text(day + 86400 + 3), want)
        with mock.patch.object(op.Morning, "add", autospec=True, side_effect=[None] * 5 + [KeyError("x")]), mock.patch.object(op, "SLICE", 9.0), self.assertRaises(KeyError):
            rec.ahead(day - 50)
        self.assertEqual((rec.early[0], rec.early[2]), (day, None))                                        # 탈이 났으면 그날은 더 세지 않고(읽기마다 알리지 않게) 09:00 에 처음부터
        rec.ahead(day - 45)
        self.assertEqual(rec.day_text(day + 3), whole)

    def test_a_book_wider_than_the_limit_is_followed_apart(self):
        """호가 차이의 한도를 0.15% 로 조이면: 그보다 넓은 것은 사지 않되 거른 것(skip 2)으로 따라간다. 자리가 없어 못 산 것과 섞이지 않는다. 처음의 한도 0.5% 도 넘으면 적지 않는다."""
        self.coin("KRW-WID", [(0, 50.0), (999, 50.0)], strong={31, 32}, size=2.4)                          # 0.2%. 점수가 가장 높아 맨 앞에 온다
        self.coin("KRW-BAD", [(0, 10.0), (999, 10.0)], strong={31}, size=2.4)                              # 1%
        self.coin(M, [(0, 100.0), (999, 100.0)], strong={31}, size=2.2)
        self.coin("KRW-BBB", [(0, 100.0), (999, 100.0)], strong={31}, size=2.0)
        self.run_main(40, max_open=1, max_spread_pct=0.15)
        heads = [op.load(os.path.join(self.dir, "paths", "open", fn)).head for fn in self.files("open")]
        self.assertEqual(self.buys(), [(31.0, M)])
        self.assertEqual(sorted((h["m"], h["kind"], h.get("skip"), h["t"] - self.T0) for h in heads), [(M, "buy", None, 1860.0), ("KRW-BBB", "signal", None, 1860.0), ("KRW-WID", "signal", 2, 1860.0)])


def said(rows, now=2e9):
    return op.tell(rows, now)


class Report(unittest.TestCase):
    """표와 글의 수."""

    def row(self, i, now, g8=0.0, kind="buy", hours=1, market=-0.1, bb=99.9, **more):
        """100 에 산 것. '지금처럼' 은 100초에 꼭대기에서 0.3% 내려와 팔았고 그 뒤 1% 더 갔다. g8 은 90초에."""
        out = {"id": "r%d" % i, "kind": kind, "m": M, "t": 1800000000.0 + i * hours * 3600, "entry": 100.0, "paid": 100.05, "bb": bb, "ba": 100.0, "at": {"mk": [None, 0, market, 50]}, "x": None,
               "raw": True, "hole": 20.0, "full": True, "out": {"now": [100.0, "turn", now], "g8": [90.0, "weak", g8]}, "far": {"now": [-0.3, 1.0], "g8": [-0.2, 0.0]},
               "marks": {"5": -0.2}, "lv": {}, "soon": {}, "back": {}, "late": "", "up": None}
        if kind == "buy":
            out["real"] = {"sec": 100.0, "why": "turn", "net": now - 0.01}
        return dict(out, **more)

    def test_the_error_counts_a_day_as_one(self):
        """같은 날 산 넷이 똑같이 움직였으면 넷이 아니라 하나로 본다."""
        p = op.Pile([(0.0, 1.0), (86399.0, 1.0), (86400.0, -1.0), (90000.0, -1.0)])
        self.assertEqual((len(p), p.total(), p.total(2), p.mean(), p.error()), (4, 0.0, 4.0, 0.0, (0.0, (2 / 1.0 * (4.0 + 4.0)) ** 0.5 / 4, 2)))
        self.assertEqual(op.Pile([(0.0, 1.0), (1.0, 2.0)]).error(), (1.5, None, 1))
        self.assertEqual(len(op.Pile()), 0)

    def test_it_says_unknown_until_there_is_enough(self):
        up = lambda n, d, hours=24: [self.row(i, 0.0, d + (0.05 if i % 2 else -0.05), hours=hours) for i in range(n)]
        for rows, want in ((up(1, 0.3), "아직 모른다"), (up(29, 0.3), "아직 모른다"), (up(30, 0.3), "더 낫다"), (up(30, -0.3), "더 나쁘다"), (up(100, 0.01), "아직 모른다"),
                           (up(38, 0.3, 8), "아직 모른다"), (up(39, 0.3, 8), "더 낫다")):                    # 서른 번에 열나흘: 하루 셋씩이면 39번째가 14일째다
            self.assertTrue(op.verdict(op.compare(rows, "g8")).endswith("— " + want), (len(rows), want))
        self.assertAlmostEqual(op.compare(up(100, 0.01), "g8")[1], 0.05 * (100 / 99) ** 0.5 / 10)                # 차이 0.01 은 오차(0.005)의 두 배뿐이다
        self.assertEqual(op.verdict(op.compare(up(100, 0.013), "g8")), "+0.013%p(±0.015) — 아직 모른다")   # 날마다 들여다보므로 두 배 반으로는 모자라다
        self.assertEqual(op.verdict(op.compare(up(100, 0.016), "g8")), "+0.016%p(±0.015) — 더 낫다")

    def some(self):
        """산 것 셋, 안 산 신호 하나, 급등해서 거른 것 하나, 호가 차이로 거른 것 하나. 둘은 '+0.2% 갔다가 본전 밑이면' 이 먼저 팔았다."""
        cut = lambda r: dict(r, out=dict(r["out"], be=[50.0, "even", -0.1]), far=dict(r["far"], be=[-0.4, 0.5]))
        up = lambda fell, net: {"sec": 60, "entry": 100.2, "fell": fell, "out": [100.0, "turn", net]}
        return [self.row(0, 0.5, 0.5, up=up(0, 0.2)), cut(self.row(1, -2.1, -1.0, lv={"-1": [60, 0.3]}, up=up(1, -2.2), market=0.2)), cut(self.row(2, 0.1, 0.4, kind="signal")),
                self.row(3, 0.2, 0.2, real=dict(sec=300.0, why="turn", net=0.1)), self.row(4, -2.3, 9.0, kind="signal", late="surge", skip=1, lv={"-1": [60, 0.3]}),
                self.row(5, -0.4, 9.0, kind="signal", skip=2, bb=99.6)]

    def test_what_was_bought_and_what_was_not_are_told_apart(self):
        """제3세션 12/28: 아침 글이 산 것과 안 산 신호를 섞어 셌다. 저마다 따로 적고, 거른 것은 사는 쪽에만 나온다."""
        rows = self.some()
        text = ("\n📒 산 뒤 4시간을 끝까지 본 것끼리 견주기(12/28 부터)\n▶ 사는 쪽: 손절 −2%로 팔았을 때 한 번 평균 · 30분 안에 −1% 로 떨어진 비율\n"
                "· 산 것 3번 -0.47% · 33%\n· 안 산 신호 1번 +0.10% · 0%\n· 급등해서 거른 것 1번 -2.30% · 100%\n· 호가 차이로 거른 것 1번 -0.40% · 0%\n"
                "· 5분 안에 본전까지 오르는 것을 보고 샀으면: 4번 가운데 2번 -1.00% · 50%\n"
                "▶ 그 밖의 파는 법: 손절 −2%에 더하면 한 번에 몇 %p (산 것 / 안 산 신호)\n"
                "· 힘이 다 빠지면: +0.37 / +0.30\n· 나머지 1가지는 아직 모른다(+0.90 ~ +0.90)\n"
                "+0.2% 갔다가 본전 밑으로 온 2번을 바로 팔았으면: 막은 손실 +120원 · 놓친 이익 -12원\n"
                "아직은 다 우연일 수 있다(14일 · 30번을 넘고, 차이가 우연으로 나는 폭보다 커야 말한다)")
        self.assertEqual(said(rows), text)
        self.assertEqual(said([dict(rows[0], blind_until=1799884800), rows[2]], 1799884799.0).split("\n")[1], "📒 산 뒤 4시간을 끝까지 본 것끼리 견주기(12/28 부터) — 1/14 까지 빼 둔 것 1")
        only = said(rows[2:3])
        self.assertIn("· 안 산 신호 1번 +0.10% · 0%\n▶ 그 밖의 파는 법: 손절 −2%에 더하면 한 번에 몇 %p (안 산 신호)\n", only)
        self.assertIn("\n· 힘이 다 빠지면: +0.30\n", only)
        self.assertIn("\n· 힘이 다 빠지면: +0.00 / +0.30\n· 나머지 1가지는 아직 모른다(-0.20 ~ -0.20)\n", said(rows[:1] + rows[2:3]))
        self.assertNotIn("파는 법", said(rows[4:]))                                                        # 거른 것뿐이면 파는 법을 견주지 않는다
        self.assertEqual((said([]), said([dict(rows[0], blind_until=2.1e9)]), said([dict(rows[0], out={})])), ("", "", ""))
        with tempfile.TemporaryDirectory() as td:
            ob.append_lines(os.path.join(td, "whatif.jsonl"), rows)
            self.assertEqual(op.tell(op.each(td), 2e9), text)                                              # 파일에서 하나씩 읽어도 같다

    def test_the_table(self):
        rows = self.some()
        text = op.report(rows, 2)
        for want in ("끝난 것 4 (산 것 3 · 사지 못한 신호 1) · 01/15 ~ 01/15 · 따로: 거른 신호 2\n  급락 연구의 검증 구간이라 1/14 까지 빼 둔 것 2\n", "그것을 살 때의 법으로 적은 것과 같은 것: 손절 −2%(12/28 까지) 2/3 · 실제 평균 -0.507%\n",
                     "■ 산 것 3 — 수수료를 뺀 값, ± 는 우연으로도 나는 폭\n"
                     "  손절 −2%(12/28 까지): 평균 -0.467% · 이김 67%(본전은 86%부터) · 이길 때 +0.35% · 질 때 -2.10% · 손익비 0.17 · 번 것 ÷ 잃은 것 0.33 · 가장 나쁜 것 -2.10% · 꼭대기에서 0.30% 내려와 팔고 그 뒤 4시간까지 +1.00% 더 갔다\n"
                     "  힘이 다 빠지면: 평균 -0.100% · 이김 67%(본전은 74%부터) · 이길 때 +0.35% · 질 때 -1.00% · 손익비 0.35 · 번 것 ÷ 잃은 것 0.70 · 가장 나쁜 것 -1.00% · 꼭대기에서 0.20% 내려와 팔고 그 뒤 4시간까지 +0.00% 더 갔다 · −2%보다 +0.367%p\n"
                     "  +0.2% 갔다가 본전 밑이면(1번만): 평균 -0.100% · 이김 0% · 질 때 -0.10% · 가장 나쁜 것 -0.10% · 꼭대기에서 0.40% 내려와 팔고 그 뒤 4시간까지 +0.50% 더 갔다 · −2%보다 +2.000%p\n",
                     "■ 사지 못한 신호 1 — 수수료를 뺀 값, ± 는 우연으로도 나는 폭\n  손절 −2%(12/28 까지): 평균 +0.100%",
                     "모두 4: +0.350%p — 아직 모른다", "산 때 시장이 내리고 있던 것 3: +0.100%p", "산 때 시장이 오르고 있던 것 1: +1.100%p", "앞 절반 2: +0.550%p", "뒤 절반 2: +0.150%p",
                     "+0.5% 0%", "-1% 까지 내려간 것 1(25%) — 그 뒤 +0.2% 위로 돌아온 것 100%", "5분 -0.20%"):
            self.assertIn(want, text)
        self.assertEqual(op.report([], 0), "[파는 법 견주기] 끝난 것 0 (산 것 0 · 사지 못한 신호 0)")
        self.assertEqual(op.report(rows[4:], 0), "[파는 법 견주기] 끝난 것 0 (산 것 0 · 사지 못한 신호 0) · 따로: 거른 신호 2")
        other = self.row(4, 0.5, 0.5, x={"fade_sec": 0}, real={"sec": 9.0, "why": "target", "net": 1.7})
        self.assertIn("같은 것: 손절 −2%(12/28 까지) 1/1 · 실제 평균 +0.490%", op.report([rows[0], other], 0))       # 견주지 않는 법으로 판 때의 것은 어느 것과도 대지 않는다
        new = [dict(self.row(i, -2.1, x=dict(op.BASE, stop=0.01), real={"sec": sec, "why": "stop", "net": -1.21}), id="n%d" % i) for i, sec in enumerate((30.0, 30.4, 300.0))]
        for r in new:                                                                                      # 12/28 밤부터 산 것은 −1% 의 것과 댄다: 셋째는 −2% 로 적은 때(300초)에 팔았으니 다르다
            r["out"]["s10"], r["far"]["s10"] = [30.0, "stop", -1.2], [-1.0, 0.5]
        self.assertIn("같은 것: 손절 −2%(12/28 까지) 1/1 · 손절 −1%(지금) 2/3 · 실제 평균 -0.785%\n", op.report([rows[0]] + new, 0))
        self.assertNotIn("적은 것이 맞나", op.report([dict(r, out={"now": r["out"]["now"]}, far={"now": r["far"]["now"]}) for r in new], 0))      # 그 법을 적지 않은 줄은 댈 수 없다
        self.assertNotIn("■ 사지 못한 신호", op.report(rows[:2], 0))

    def test_what_was_kept_and_what_was_missed_by_selling_early(self):
        """제3세션 12/28: 막은 손실과 놓친 이익의 합, 다시 산 비용, 판 뒤 산 값 위로 돌아온 것(손절 −2% 로는 아직 들고 있을 때 · 이미 판 뒤)까지."""
        rows = self.some()
        rows[1]["back"], rows[1]["till"], rows[2]["till"] = {"be": [70, 100.1]}, {"be": 0.0}, {"be": 0.4}   # −0.1% 에 판 뒤 신호가 다시 켜져 100.1 에 또 샀다가 '지금처럼' 팔 때(−2.1%) 함께 판다
        text = op.report(rows, 0)
        px = 100.05 * 0.979 / 0.9995                                                                       # '지금처럼' 판 값
        self.assertIn("  +0.2%% 갔다가 본전 밑이면: 먼저 판 것 1 — 덜 잃은 것 1(모두 +2.00%%p) · 덜 번 것 0(모두 +0.00%%p) · 신호가 다시 켜진 것 1. 또 산 것까지 넣으면 −2%%보다 %+.3f%%p · "
                      "산 값 +0.2%% 위로 돌아온 것 −2%%로는 아직 들고 있을 때 0 · 이미 판 뒤 1\n" % (2.0 + 100 * (px * 0.9995 / (100.1 * 1.0005) - 1)), text)
        self.assertIn("  +0.2% 갔다가 본전 밑이면: 먼저 판 것 1 — 덜 잃은 것 0(모두 +0.00%p) · 덜 번 것 1(모두 -0.20%p) · 신호가 다시 켜진 것 0. 또 산 것까지 넣으면 −2%보다 -0.200%p · "
                      "산 값 +0.2% 위로 돌아온 것 −2%로는 아직 들고 있을 때 1 · 이미 판 뒤 0\n", text)
        two = [dict(self.row(i, -2.0), out={"now": [100.0, "stop", -2.0], "be": [50.0, "even", x]}, far={"now": [-2.0, 0.0], "be": [-0.4, 0.0]}) for i, x in enumerate((-0.1, -0.3, -2.5))]
        self.assertIn("먼저 판 것 3 — 덜 잃은 것 2(모두 +3.60%p) · 덜 번 것 1(모두 -0.50%p) · ", op.report(two, 0))      # 합이다(평균이 아니다)
        late = self.row(0, 0.5)
        late["out"]["be"], late["far"]["be"] = [100.0, "turn", 0.5], [-0.3, 1.0]                          # 같은 때 판 것은 먼저 판 것이 아니다
        self.assertNotIn("본전 밑이면: 먼저", op.report([late], 0))
        near = self.row(0, -2.0)
        for net, more, want in ((-0.1, 0.19, False), (-0.1, 0.2, True), (0.3, 0.0, False), (0.3, 0.01, True)):      # 산 값 +0.2% 에 닿았나. 판 값에서 더 오른 적이 없으면 다시 오른 것이 아니다
            near["out"]["be"], near["far"]["be"] = [50.0, "even", net], [-0.4, more]
            self.assertIs(op.came(near, "be"), None if want else "", (net, more))                          # till 이 없으면 언제인지 모른다
            for till, when in ((0.0, "gone"), (more, "held"), (more - 0.01, "gone")):
                self.assertEqual(op.came(dict(near, till={"be": till}), "be"), when if want else "", (net, more, till))

    def test_how_high_it_had_been(self):
        """제3세션 12/28: 산 뒤의 꼭대기(거기서 팔았으면 수수료를 빼고 몇 %)로 나눈다. 가르는 값에 꼭 닿은 것은 위 칸이다."""
        self.assertEqual((op.PEAKS, op.PEAK_NAMES), (ol.PEAKS, ol.PEAK_NAMES))                             # 매매 알림의 것과 같다
        rows = []
        for top, sold, why in ((99.9, 98.0, "stop"), (100.05, 98.0, "stop"), (100.3, 98.0, "stop"), (100.35, 100.4, "turn"), (100.6, 98.0, "stop"), (101.1, 100.8, "turn"), (103.0, 102.6, "turn")):
            r = self.row(len(rows), 100 * (sold * 0.9995 / 100.05 - 1))
            r["out"]["now"][1], r["far"]["now"] = why, [round(100 * (sold / top - 1), 4), 0.0]
            rows.append(r)
        self.assertEqual([round(op.peak(r), 2) for r in rows], [round(100 * (t * 0.9995 / 100.05 - 1), 2) for t in (99.9, 100.05, 100.3, 100.35, 100.6, 101.1, 103.0)])
        for i, till in ((0, {"be": 0.5}), (1, {"be": 0.1})):
            rows[i]["out"]["be"], rows[i]["far"]["be"], rows[i]["till"] = [50.0, "even", -0.1], [-0.2, 0.5], till
        lines = op.peaks_text(rows)
        net = lambda sold: 100 * (sold * 0.9995 / 100.05 - 1)
        self.assertEqual(lines, ["■ 꼭대기에서 팔았으면 얼마였나(수수료를 뺀 값)로 나누면 — '손절 −2%(12/28 까지)' 로 판 결과",
                                 "  본전에도 못 간 것 2: 평균 %+.3f%% · 손절 2 · 본전 밑으로 내려온 것 2 가운데 +0.2%% 위로 돌아온 것 −2%%로는 아직 들고 있을 때 1 · 이미 판 뒤 1" % net(98.0),
                                 "  0.2 ~ 0.5%% 2: 평균 %+.3f%% · 손절 1" % ((net(98.0) + net(100.4)) / 2), "  0.5 ~ 1%% 1: 평균 %+.3f%% · 손절 1" % net(98.0),
                                 "  1 ~ 2%% 1: 평균 %+.3f%% · 손절 0" % net(100.8), "  2%% 넘게 1: 평균 %+.3f%% · 손절 0" % net(102.6)])
        self.assertEqual(op.peaks_text([dict(rows[0], out={})]), [])
        r = self.row(0, 0.0)
        for up, i in ((0.09, 0), (0.1, 1), (0.29, 1), (0.3, 2), (0.6, 3), (1.1, 4), (2.09, 4), (2.1, 5)):   # 산 값에서 +0.3% = 수수료를 빼고 0.2%
            r["far"]["now"][0] = round(100 * (op.price(r, 0.0) / (100 + up) - 1), 6)
            self.assertIn(op.PEAK_NAMES[i], op.peaks_text([r])[1], up)

    def test_the_ways_to_buy_less_are_counted_side_by_side(self):
        """거른 것은 저마다 그것을 보는 갈래에만 들어간다: 급등한 뒤인가에는 급등해서 거른 것이, 호가 차이에는 호가 차이로 거른 것이. 표시(late)가 없던 때의 줄은 급등을 보는 갈래에 넣지 않는다."""
        down, up = {"-1": [60, -0.5]}, {"-1": [90, -0.5], "0.5": [60, -2]}
        at = lambda chg60, on, place, chg30: {"mk": [None, 0, 0.1, 50], "chg60": chg60, "on": on, "place": place, "chg30": chg30}
        rows = [self.row(0, 0.5, late="surge", lv=up, at=at(2.0, 0, 0.9, 1.0), bb=99.7, sig={"score": 1.21}), self.row(1, -2.1, lv=down, at=at(1.9, 58, 0.5, -0.1), sig={"score": 1.2}),
                self.row(2, 0.3, kind="signal", at=at(-3.0, 0, 0.1, 0.0), sig={"score": 0.9}), self.row(3, 0.1, late=None, bb=None),
                self.row(4, -2.3, late="after", kind="signal", lv=down, skip=1, at=at(4.0, 0, 1.0, 3.0), bb=99.0), self.row(5, -0.9, kind="signal", skip=2, at=at(4.0, 0, 1.0, 3.0), bb=99.6)]
        text = op.report(rows, 0)
        for want in ("떨어진 것 = 30분 안에, +0.5% 에 못 가 보고 −1% 로) — 으뜸은 첫 줄, 나머지는 참고\n  급등한 뒤 2(거른 것 1): 평균 -0.900% · 이김 50% · 떨어진 것 50%\n"
                     "  그 밖 2: 평균 -0.900% · 이김 50% · 떨어진 것 50%\n    → 앞의 것이 평균 +0.000%p — 아직 모른다 · 떨어진 비율 +0%p — 아직 모른다\n"
                     "  그 가운데 아직 3% 넘게 위 1: 평균 +0.500% · 이김 100% · 떨어진 것 0%\n  그 밖 2: 평균 -0.900%",
                     "    → 앞의 것이 평균 +1.400%p — 아직 모른다 · 떨어진 비율 -50%p — 아직 모른다\n  그 가운데 내려왔지만 신호가 그때 그대로 1(거른 것 1): 평균 -2.300% · 이김 0% · 떨어진 것 100%\n  그 밖 2: 평균 -0.900%",
                     "  호가 차이 0.2% 넘음 2(거른 것 1): 평균 -0.200% · 이김 50% · 떨어진 것 0%\n  0.2% 안 2: 평균 -0.900%",
                     "  30분 전보다 내려 있음 1: 평균 -2.100% · 이김 0% · 떨어진 것 100%\n  올라 있음 2: 평균 +0.400%", "  신호 점수가 아주 높음(1.2 넘음) 2: 평균 -0.800% · 이김 50%",
                     "  신호가 1분 더 이어짐 1: 평균 -2.100%", "  막 켜짐 2: 평균 +0.400%", "  한 시간 전보다 2% 넘게 오름 1: 평균 +0.500% · 이김 100% · 떨어진 것 0%\n  그 밖 2: 평균 -0.900%",
                     "  직전 4시간의 위쪽 절반 2: 평균 -0.800%", "  아래쪽 절반 1: 평균 +0.300%"):
            self.assertIn(want, text)
        self.assertEqual(text.count("(거른 것 "), 3)
        self.assertNotIn("살 때의 모습으로", op.report([rows[3]], 0))
        self.assertNotIn("살 때의 모습으로", op.report([dict(r, out={"g8": r["out"]["g8"]}) for r in rows], 0, {"g8": op.RULES["g8"]}))      # '지금처럼' 을 돌리지 않았으면 댈 것이 없다
        text = said(rows)
        self.assertIn("· 급등해서 거른 것 1번 -2.30% · 100%\n· 호가 차이로 거른 것 1번 -0.90% · 0%\n산 것과 안 산 신호를 나눠 보면\n· 신호 점수가 아주 높음(1.2 넘음) 2번 -0.80% · 50% ↔ 그보다 낮음 1번 +0.30% · 0%\n"
                      "· 신호가 1분 더 이어짐 1번 -2.10% · 100% ↔ 막 켜짐 2번 +0.40% · 0%\n", text)
        for name in ("한 시간 전보다", "4시간 기억하면", "0.2% 넘음", "30분 전보다"):                       # 아침 글에는 둘만. 뒤의 셋은 '사는 조건' 이 지금의 손절(−1%)로 낸다
            self.assertNotIn(name, text)

    def test_what_a_longer_memory_would_hold_back_is_shown_even_when_nothing_was(self):
        """제3세션 12/28: 한 시간 필터가 거른 것이 0 이면 네 시간 기억이 더 거를 것도 안 나왔다. 12/29 부터 아침 글에는 '사는 조건' 의 '4시간 안에 급등한 뒤가 아닌 것' 으로 늘 나오고, 이 가르기는 표에만 있다."""
        rows = [self.row(0, -2.2, late4="surge", lv={"-1": [60, 0.1]}), self.row(1, -1.0, late4="after", kind="signal"), self.row(2, 0.4, late4=""), self.row(3, 0.6)]      # 끝의 것은 네 시간으로 재지 않던 때의 것
        more = rows + [self.row(4, 3.0, late="after", late4="after"), self.row(5, -2.0, late="surge", late4="surge", skip=1, kind="signal")]      # 한 시간으로도 급등한 뒤인 것은 세지 않는다
        for some in (rows, more):
            self.assertIn("  급등을 4시간 기억하면 더 걸리는 것 2: 평균 -1.600% · 이김 0% · 떨어진 것 50%\n  급등이 없던 것 1: 평균 +0.400% · 이김 100% · 떨어진 것 0%\n", op.report(some, 0))

    def test_waiting_to_see_it_rise(self):
        up = lambda net, fell=0: {"sec": 60, "entry": 100.2, "fell": fell, "out": [100.0, "turn", net]}
        rows = [self.row(0, 0.5, up=up(0.2)), self.row(1, -2.1, up=up(-2.2, 1), lv={"-1": [60, 0]}), self.row(2, -2.2, lv={"-1": [60, 0]}), self.row(3, -2.0, up=up(9.0), kind="signal", skip=1)]
        old = self.row(4, 1.0)
        del old["up"]                                                                                      # 이것을 재지 않던 때의 줄은 셈에 넣지 않는다
        self.assertIn("\n· 5분 안에 본전까지 오르는 것을 보고 샀으면: 3번 가운데 2번 -1.00% · 50%\n", said(rows + [old]))
        self.assertIn("본전에 닿을 때 샀으면: 3번 가운데 2번 · 평균 -1.000% · 떨어진 것 50% (그 신호들을 바로 샀으면 평균 -0.800% · 떨어진 것 50%)", op.report(rows + [old], 0))
        self.assertNotIn("오르는 것을 보고", said(rows[2:3] + [old]))

    def many(self, n, x, wide=0.05, hours=12, **more):
        """hours 마다 하나씩 n 개. '지금처럼' 이 x ± wide 를 번갈아 낸다."""
        return [self.row(i, x + (wide if i % 2 else -wide), 0.0, hours=hours, **more) for i in range(n)]

    def test_two_groups_are_told_apart_only_when_it_is_clear(self):
        def told(a, b):
            """급등해서 거른 것의 줄 끝."""
            (line,) = [x for x in said(sorted(a + b, key=lambda r: r["t"])).split("\n") if x.startswith("· 급등해서 거른 것")]
            return line.partition(" → ")[2]
        many, late, bad, good = self.many, dict(late="surge", skip=1, kind="signal"), "위의 것보다 더 나쁘다", "위의 것보다 더 낫다"
        for n, a, want in ((40, -0.6, bad), (40, 0.6, good), (40, -0.03, ""), (40, -0.036, bad), (28, -0.6, ""), (30, -0.6, bad)):
            self.assertEqual(told(many(n, a, **late), many(n, 0.0)), want, (n, a))                         # 하루 둘이 서로 지우므로 남는 폭은 3 × 0.05 × √(2 ÷ 40) = 0.034. 28번은 14일이지만 서른 번이 안 된다
        # 제3세션 12/27: 한쪽이 한 번(또는 며칠)뿐이면 아무리 달라도 말하지 않는다
        for a, b in ((many(1, -2.0, **late), many(60, 0.1)), (many(60, -2.0, **late), many(1, 0.1)), (many(40, -2.0, hours=6, **late), many(60, 0.1)), (many(20, -2.0, hours=24, **late), many(60, 0.1))):
            self.assertEqual(told(a, b), "", (len(a), len(b)))
        apart = lambda a, b: op.apart(op.pile(a, op.net), op.pile(b, op.net))
        a, b = many(20, -0.6, 0.0, 24), many(20, 0.0, 0.3, 24)
        mean, se, k, n = apart(a, b)
        self.assertEqual((round(mean, 9), k, n), (-0.6, 20, 20))
        self.assertAlmostEqual(se, (0.135 * 2 / 20) ** 0.5)                                                # 한쪽이 흔들리지 않아도, 둘을 섞은 흔들림(0.3² ÷ 2 + 0.3²)보다 작게는 보지 않는다
        self.assertAlmostEqual(apart(many(20, 0.0, 0.3, 24), b)[1], (0.09 * 2 / 20) ** 0.5)
        four = lambda f: [dict(self.row(i, f(i // 4)), t=1799971200.0 + 21600 * i) for i in range(80)]    # 하루에 넷씩 스무 날
        same, flat = four(lambda day: 1.0 if day % 2 else -1.0), four(lambda day: 0.0)                      # 같은 날 넷이 함께 오르내린다: 넷을 하나로 센다
        self.assertAlmostEqual(apart(same, flat)[1], (20 / 19 / 20) ** 0.5)
        self.assertEqual(apart(same, flat[:30])[2:], (8, 30))                                              # 날 수도 번 수도 적은 쪽의 것
        self.assertEqual((apart([], b), apart(a, []), apart(a[:1], b[:1])[1]), (None, None, None))

    def test_the_chance_of_falling_and_the_average_are_judged_separately(self):
        """제3세션 12/27: 처음부터 떨어진 비율이 거른 쪽 0% · 그 밖 100% 인데 평균만 보고 '거르기를 잘했다' 고 했다."""
        many, down, late = self.many, {"-1": [600, -0.5]}, dict(late="surge", skip=1, kind="signal")
        both = lambda a, b: sorted(a + b, key=lambda r: r["t"])
        self.assertIn("· 급등해서 거른 것 40번 -0.60% · 0% → 위의 것보다 더 나쁘다 · 덜 떨어진다\n", said(both(many(40, -0.6, **late), many(40, 0.0, lv=down))))
        text = said(both(many(40, 0.0, lv=down, **late), many(40, 0.0)))
        self.assertIn("· 급등해서 거른 것 40번 +0.00% · 100% → 위의 것보다 더 잘 떨어진다\n", text)
        self.assertTrue(text.endswith("\n화살표는 산 것과 안 산 신호를 합쳐 셈한 것이고, 없는 것은 아직 모른다"), text)
        self.assertIn("    → 앞의 것이 평균 -0.600%p(±0.204) — 더 나쁘다 · 떨어진 비율 -100%p(±34) — 더 낮다\n", op.report(both(many(40, -0.6, **late), many(40, 0.0, lv=down)), 0))
        high = both(many(40, -0.6, sig={"score": 1.3}), many(40, 0.0, sig={"score": 1.0}))                 # 산 것 가운데서도: 점수가 높은 것이 확실히 나쁘면 그렇게 적는다
        self.assertIn("· 신호 점수가 아주 높음(1.2 넘음) 40번 -0.60% · 0% ↔ 그보다 낮음 40번 +0.00% · 0% → 앞의 것이 더 나쁘다\n", said(high))

    def test_a_way_of_selling_gets_an_arrow_only_when_it_is_clear(self):
        better = lambda n, d, hours=24, **more: [self.row(i, 0.0, d + (0.05 if i % 2 else -0.05), hours=hours, kind="signal" if i % 3 else "buy", **more) for i in range(n)]
        for n, d, want in ((30, 0.3, " → 더 낫다"), (30, -0.3, " → 더 나쁘다"), (29, 0.3, ""), (100, 0.013, ""), (100, 0.016, " → 더 낫다")):
            (line,) = [x for x in said(better(n, d)).split("\n") if x.startswith("· 힘이 다 빠지면")]
            self.assertEqual("".join(line.partition(" → ")[1:]), want, (n, d))                             # 산 것 열과 안 산 신호 스물을 합쳐 서른이다
        rows = [dict(r, out=dict(r["out"], f1=[9.0, "x", 0.3 if i % 2 else 0.4], gone=[9.0, "x", 1.0 if i % 2 else -1.1], low=[9.0, "x", 0.03 if i % 2 else -0.05]),
                     far=dict(r["far"], f1=[0.0, 0.0], gone=[0.0, 0.0], low=[0.0, 0.0])) for i, r in enumerate(better(40, 0.0))]
        self.assertIn("\n· 힘이 다 빠지면: +0.00 / +0.00\n· +0.1% 위에서 0.3% 꺾이면: +0.35 / +0.35 → 더 낫다\n· 나머지 2가지는 아직 모른다(-0.05 ~ -0.01)\n", said(rows))      # 으뜸과 말해도 되는 것만 한 줄씩

    def test_falling_from_the_start(self):
        for lv, want in (({}, False), ({"-1": [10, 0.1]}, True), ({"0.5": [10, 0.1]}, False), ({"-1": [10, 1.0], "0.5": [20, -1]}, True), ({"-1": [20, 1.0], "0.5": [10, -1]}, False),
                         ({"-1": [1800, 0.1]}, True), ({"-1": [1800.02, 0.1]}, False), ({"-1": [14100, 0.1]}, False)):       # 제3세션 12/27: 3시간 55분 뒤의 첫 −1% 를 '처음부터' 라 했다. 30분까지다
            self.assertIs(op.early({"lv": lv}), want, lv)
        self.assertEqual([op.early({"lv": {"-1": [200, 0.1]}}, k) for k in op.SOON], [False, False, True, True, True])

    def test_the_first_minutes_in_the_table(self):
        soon = lambda up, dn, *ks: {str(k): [up, dn] for k in ks}
        rows = [self.row(0, 0.0, late="surge", skip=1, soon=soon(0.2, -1.0, 1, 3, 5, 15, 30), lv={"-1": [170, 0]}), self.row(1, 0.0, late="after", soon=soon(0.4, -0.5, 3, 5)),
                self.row(2, 0.0, soon=soon(0.1, -0.1, 1)), self.row(3, 0.0, late=None), self.row(4, 0.0)]
        self.assertIn("■ 산 뒤 그때까지 가장 높았던 값/가장 낮았던 값의 평균(괄호는 +0.5% 에 못 가 보고 −1% 로 떨어진 것)\n"
                      "  급등한 뒤의 신호 2: 1분 +0.20/-1.00%(0%) · 3분 +0.30/-0.75%(50%) · 5분 +0.30/-0.75%(50%) · 15분 +0.20/-1.00%(100%) · 30분 +0.20/-1.00%(100%)\n"
                      "  그 밖의 신호 2: 1분 +0.10/-0.10%(0%)", op.report(rows, 0))
        self.assertNotIn("산 뒤 그때까지", op.report(rows[3:], 0))

    def test_buying_in_turn_with_three_places(self):
        """거르지 않기 · 급등만 거르기 · 내려오는 중까지 거르기 · 네 시간까지 기억해 거르기를 저마다 자리 셋에 차례대로 사 본다(제3세션 12/27 · 12/28). 거른 자리에는 다른 것이 들어간다."""
        def sig(i, m, minute, late, net, score=1.0, held=600.0, **more):
            return self.row(i, net, 0.0, kind="signal", real=None, late=late, m="KRW-" + m, sig={"score": score}, **dict({"out": {"now": [held, "turn", net]}}, **more))
        t0 = 1800000000.0
        put = lambda minute, r: dict(r, t=t0 + 60 * minute)
        rows = [put(0, sig(0, "A", 0, "surge", -2.0, 3.0)), put(0, sig(1, "B", 0, "", 0.5, 2.0, bb=99.75)), put(0, sig(2, "C", 0, "", 0.4, 1.5)), put(0, sig(3, "D", 0, "", 0.3, 1.0)),       # 넷이 한꺼번에: 셋까지만
                put(5, sig(4, "A", 5, "after", -1.0)), put(9.9, sig(5, "E", 10, "", 0.2)), put(10, sig(6, "B", 10, "", 0.1)), put(11, sig(7, "A", 11, "", 0.7)),
                put(1440, sig(8, "A", 0, "", 1.0)), put(2880, sig(9, "F", 0, "surge", -3.0, skip=1)), put(3000, dict(sig(10, "G", 0, "", 9.0), late=None))]
        buy = lambda ok: [round(x, 2) for _t, x in op.lined([op.brief(r) for r in rows[:-1] if ok(r)])]
        self.assertEqual(buy(lambda r: True), [-2.0, 0.5, 0.4, 0.1, 0.7, 1.0, -3.0])                       # 5분의 A 는 들고 있고, 9.9분의 E 는 자리가 없고, 10분에 셋이 다 비었다
        self.assertEqual(buy(lambda r: r["late"] != "surge"), [0.5, 0.4, 0.3, 0.1, 0.7, 1.0])              # 5분의 A(내려오는 중)는 자리가 없어 못 산다
        self.assertEqual(buy(lambda r: not r["late"]), [0.5, 0.4, 0.3, 0.1, 0.7, 1.0])
        few = rows[:2] + rows[4:5] + [put(20, dict(sig(11, "H", 0, "", -0.6), late4="after")), put(21, dict(sig(12, "I", 0, "", 0.2), late4=""))]      # 자리가 남는 날: 급등한 A · B · 5분 뒤 내려오는 중인 A · 급등한 지 한 시간이 넘은 H · I
        self.assertEqual(op.lines_text(few, [])[1:], [
            "  거르지 않기: 4번 · 한 번 -0.475% · 모두 -1.9%", "  급등만 거르기(3% 안으로 내려오면 바로 산다): 4번 · 한 번 -0.225% · 모두 -0.9% · 거르지 않기보다 하루에 +1.00%p",
            "  내려오는 중까지 거르기: 3번 · 한 번 +0.033% · 모두 +0.1% · 거르지 않기보다 하루에 +2.00%p", "  네 시간까지 기억해 거르기: 2번 · 한 번 +0.350% · 모두 +0.7% · 거르지 않기보다 하루에 +2.60%p",
            "  내려오는 중까지, 그리고 호가 차이 0.2% 넘는 것도 거르기: 2번 · 한 번 -0.200% · 모두 -0.4% · 거르지 않기보다 하루에 +1.50%p"])
        text = op.report(rows, 0)
        self.assertIn("■ 자리 셋에 차례대로 샀다면('손절 −2%(12/28 까지)' 로 팔고, 같은 분에는 점수 높은 것부터. 거른 자리에 다른 것을 산 것까지)\n"
                      "  거르지 않기: 7번 · 한 번 -0.329% · 모두 -2.3%\n", text)
        d = [3.0 - -0.3, 0.0, 3.0]                                                                         # 사흘: 첫날 −0.3 → +2.0(차이 2.3), 둘째 날 같다, 셋째 날 −3.0 → 0
        d[0] = (0.5 + 0.4 + 0.3 + 0.1 + 0.7) - (-2.0 + 0.5 + 0.4 + 0.1 + 0.7)
        mean = sum(d) / 3
        se = (3 / 2 * sum((x - mean) ** 2 for x in d)) ** 0.5 / 3
        for name in ("급등만 거르기(3% 안으로 내려오면 바로 산다)", "내려오는 중까지 거르기", "네 시간까지 기억해 거르기"):
            self.assertIn("  %s: 6번 · 한 번 +0.500%% · 모두 +3.0%% · 거르지 않기보다 하루에 %+.2f%%p(±%.2f)" % (name, mean, 3 * se), text)
        self.assertNotIn("자리 셋에", op.report([rows[-1]], 0))                                            # 급등한 뒤인지 모르는 것뿐이면 댈 것이 없다

    def test_selling_early_frees_a_place_and_buys_again(self):
        """일찍 파는 법으로 차례대로 산 셈: 빈 자리에 다른 것을 사고, 신호가 다시 켜진 첫 분에 같은 것을 또 사서 '지금처럼' 팔 때 함께 판다."""
        t0 = 1800057600.0
        def one(m, minute, now, cut, score=1.0, back=None):
            """now · cut = (파는 분, 순이익 %), back = (다시 켜진 분, 그때의 매도 1호가)."""
            return dict(self.row(0, 0.0), id=m, m=m, t=t0 + 60 * minute, sig={"score": score}, back={"s10": [60 * (back[0] - minute), back[1]]} if back else {},
                        out={"now": [60 * (now[0] - minute), "stop", now[1]], "s10": [60 * (cut[0] - minute), "stop", cut[1]]})
        rows = [one("A", 0, (60, -2.1), (20, -1.1), back=(25, 99.0)), one("B", 10, (30, 0.5), (30, 0.5)), one("C", 25, (90, 1.2), (90, 1.2)), one("A", 60, (70, 0.3), (70, 0.3)),
                one("B", 61, (80, -2.1), (75, -1.1), back=(76, 100.0))]
        twice, more = (100 * (100.05 * (1 - 0.021) / (px * 1.0005) - 1) for px in (99.0, 100.0))             # 99.0 · 100.0 에 또 사서, 처음 것이 −2.1% 가 되는 값에 팔았다
        go = lambda k, slots: [(int(t - t0) // 60, round(x, 4)) for t, x in op.lined([op.brief(r, k, False) for r in rows], slots)]
        self.assertEqual(go("now", 1), [(0, -2.1), (60, 0.3)])                                              # 자리 하나: A 를 들고 있는 동안 B · C 를 못 산다. 60분에는 판 바로 그때 다시 산다
        self.assertEqual(go("s10", 1), [(0, -1.1), (25, 1.2)])                                              # 20분에 자리가 나서 25분에 C 를 산다. 같은 분의 A 는 다시 살 자리가 없다(새 신호가 먼저)
        self.assertEqual(go("now", 2), [(0, -2.1), (10, 0.5), (60, 0.3), (61, -2.1)])                       # 25분의 C 는 자리가 없다
        self.assertEqual(go("s10", 2), [(0, -1.1), (10, 0.5), (25, 1.2), (60, 0.3)])                        # A 를 다시 사려 할 때(25분) B 와 새로 산 C 가 자리를 채웠다
        self.assertEqual(go("s10", 3), [(0, -1.1), (10, 0.5), (25, 1.2), (0, round(twice, 4)), (60, 0.3), (61, -1.1), (61, round(more, 4))])      # 또 산 것의 때는 처음 산 때
        self.assertEqual([op.brief(*x)[6] for x in ((rows[1], "s10", False), (rows[0], "now", False), (rows[0], "s10"), (rows[0], "s10", False))], [[], [], [], [(t0 + 1500, 0.0, t0 + 3600, twice, t0 + 1500)]])
        self.assertEqual(op.lined([]), [])
        mixed = [op.brief(r, "s10", False) for r in (rows[1], rows[0], rows[4], rows[2], rows[3])]          # 끝난 차례로 적혀 있어 산 차례와 다를 수 있다
        self.assertEqual(op.lined(mixed), op.lined([op.brief(r, "s10", False) for r in rows]))

    def test_buying_again_as_it_was_followed(self):
        """끝까지 따라가 적은 것(again)이면 그것들을 저마다 제때 차례에 넣는다. 0분에 산 A 를 10분에 팔고 12 · 40분에, 45분에 새로 적기 시작한 A 는 그때 또 산 것과 같은 것이다."""
        t0 = 1800057600.0
        leg = lambda at, end, net, run, score=1.0: [60 * at, 100.0, 60 * end, "x", net, 60 * run, score]
        def one(m, minute, end, net, legs, fresh, score=1.0, on=0):
            row = dict(self.row(0, 0.0), id=m, m=m, t=t0 + 60 * minute, sig={"score": score}, out={"now": [60 * end, "x", net]}, again={"now": [legs, fresh]})
            return dict(row, at=dict(row["at"], on=60 * on))
        a = one("A", 0, 10, -1.1, [leg(12, 30, -0.2, 0), leg(45, 240, 0.9, 44)], [leg(44, 240, 0.7, 44)])
        b = one("A", 45, 100, 0.6, [leg(110, 120, 0.3, 105)], [leg(110, 120, 0.4, 105)], on=1)              # 145분에 팔고 155분에 또 산다. 그 신호는 150분에 켜졌다
        go = lambda rows, slots=3, fresh=False: [round(x, 2) for _t, x in op.lined([op.brief(r, "now", fresh) for r in rows], slots, fresh)]
        self.assertEqual(go([a]), [-1.1, -0.2, 0.9])
        self.assertEqual(go([a, b]), [-1.1, -0.2, 0.6, 0.3])                                                # 45분의 둘은 하나다. 뒤에 적기 시작한 것을 쓴다(앞의 것은 240분까지밖에 못 봤다)
        self.assertEqual(go([a, b], fresh=True), [-1.1, 0.7])                                               # 손해 보고 판 뒤 새로 켜진 신호(44분)에. 45분의 것은 그때 들고 있어 사지 않는다
        self.assertEqual(go([dict(b, at=dict(b["at"], on=60 * 40)), a], fresh=True), [-1.1, 0.7])
        self.assertEqual(go([one("A", 0, 10, -1.1, [], []), dict(b, at=dict(b["at"], on=60 * 40))], fresh=True), [-1.1, 0.4])      # 5분에 켜진 신호 그대로라 45분에는 사지 않고, 새로 켜진 것에 산다
        self.assertEqual(go([one("A", 0, 10, 0.5, [], []), dict(b, at=dict(b["at"], on=60 * 40))], fresh=True), [0.5, 0.6, 0.4])   # 이익에 판 뒤에는 그대로 산다
        e, f = one("A", 0, 10, 0.5, [leg(30, 60, 0.4, 5)], [leg(30, 60, 0.4, 5)]), one("A", 12, 8, -1.0, [], [])
        self.assertEqual([go([e, f], fresh=x) for x in (False, True)], [[0.5, -1.0, 0.4], [0.5, -1.0]])      # 30분에 다시 살 것도 20분에 손해 보고 팔기 전(5분)에 켜진 신호면 사지 않는다
        c, d = one("C", 0, 11, 0.1, [], [], score=2.0), one("D", 12, 20, 0.2, [], [], score=2.0)
        self.assertEqual(go([c, a, d], 2), [0.1, -1.1, 0.2, -0.2, 0.9])                                     # 12분: 새 신호 D 의 점수가 높지만 자리가 둘이라 A 도 다시 산다
        self.assertEqual(go([a, d], 1), [-1.1, 0.2, 0.9])                                                   # 자리 하나면 D 가 먼저다
        self.assertEqual(go([c, a], 1), [0.1])                                                              # 처음 것을 자리가 없어 못 샀으면 그 뒤의 것도 넣지 않는다

    def test_a_sale_comes_before_a_purchase_in_the_same_reading(self):
        """제3세션 12/28 밤: 판 초는 둘째 자리까지만, 새로 산 때는 그대로 적혀 있어서, 같은 읽기에 판 것이 아직 들고 있는 것으로 보였다(60.004초는 되고 60.006초는 안 되고).
        읽은 때가 어떻든 판 것이 먼저다: 같은 종목을 다시 사고, 빈 자리에 다른 종목을 산다. 다음 읽기에 팔 것은 아직 들고 있는 것이다."""
        t0 = 1800057600.0
        for i in range(40):
            at = 60.0 + 0.0005 * i
            sec = round(at, 2)                                                                              # 기록에 남는 초
            one = lambda m, t, end, net, again: dict(self.row(0, 0.0), id=m, m=m, t=t, out={"now": [end, "x", net]}, again={"now": [again, again]})
            a = one("A", t0, sec, -2.2, [[sec, 98.0, 9000.0, "x", 0.9, sec, 1.0]])                         # 팔고 그 읽기에 다시 샀다
            b, c = one("A", t0 + at, 5000.0, 0.7, []), one("B", t0 + at, 5000.0, 0.4, [])                  # 그때 새로 적기 시작한 A 와 B
            go = lambda rows, slots=3: [x for _t, x in op.lined([op.brief(r, "now", False) for r in rows], slots)]
            self.assertEqual((go([a, b]), go([a, c], 1), go([a, b, c], 1), go([a])), ([-2.2, 0.7], [-2.2, 0.9], [-2.2, 0.7], [-2.2, 0.9]), at)
            self.assertEqual(go([dict(a, again={"now": [[], []]}), c], 1), [-2.2, 0.4], at)
            self.assertEqual(go([dict(a, out={"now": [round(sec + 5, 2), "x", -2.2]}, again={"now": [[], []]}), c], 1), [-2.2], at)

    def test_no_more_than_the_daily_limit(self):
        """제3세션 12/28 밤: 201번째도 샀다. 실제 매매처럼 하루(09:00 KST 부터)에 200번까지만 — 처음 산 것도 다시 산 것도 센다."""
        self.assertEqual((op.DAILY, op.DAILY), (ol.LIVE_MAX["max_entries_per_day"], ob.HARD_MAX["max_entries_per_day"]))
        t0 = 1800057600.0                                                                                   # 1/16 09:00 KST
        def go(n, gap, legs=0, start=t0):
            """gap 초마다 하나씩 n 개, 저마다 10초 뒤에 팔고 legs 번 다시 산다."""
            xs = [(start + gap * i, "C%d" % i, 1.0, start + gap * i + 10, 1.0, 0.0, [(start + gap * i + 60 * (k + 1), 1.0, start + gap * i + 60 * (k + 1) + 10, 1.0, 0.0) for k in range(legs)]) for i in range(n)]
            return len(op.lined(xs))
        self.assertEqual([go(n, 300) for n in (199, 200, 201, 260)], [199, 200, 200, 200])
        self.assertEqual([go(n, 600, legs=1) for n in (99, 100, 101, 130)], [198, 200, 200, 200])           # 다시 산 것도 한 번이다
        self.assertEqual(go(400, 300), 200 + 112)                                                           # 288번째부터는 다음 날이라 다시 처음부터 센다
        self.assertEqual((go(220, 60, start=t0 - 60 * 210 + 0.004), go(220, 60, start=t0 - 60 * 210 - 0.004)), (210, 210))      # 200번, 그리고 09:00 의 읽기부터 열 번
        with mock.patch.object(op, "DAILY", 2):                                                             # 09:00 을 넘겨 다시 산 것은 넘긴 날의 한 번이다(성적을 세는 날은 처음 산 때지만)
            xs = [(t0 - 60, "A", 1.0, t0 - 50, 1.0, 0.0, [(t0 + 60, 1.0, t0 + 70, 1.0, 0.0)])] + [(t0 + 120 * k, "C%d" % k, 1.0, t0 + 120 * k + 10, 1.0, 0.0, []) for k in (1, 2, 3)]
            self.assertEqual([t - t0 for t, _x in op.lined(xs)], [-60, -60, 120])

    def test_buying_in_turn_holds_only_a_day_in_memory(self):
        """두 달치를 하나하나 들고 있지 않는다. 그래도 다 늘어놓고 한꺼번에 센 것과 같다: 산 차례 · 이긴 수 · 번 것과 잃은 것 · 낙폭 · 날마다의 합. 하루 한도에 닿아도."""
        for fresh, cap in ((False, 200), (True, 200), (False, 20)):
            self.enterContext(mock.patch.object(op, "DAILY", cap))
            rng, line, most, xs = random.Random(5), op.Line(fresh=fresh), 0, []
            for i in range(3000):                                                                           # 하루 50 개쯤, 두 달. 반은 판 뒤 하나나 둘을 다시 샀다
                t = 1800057600.0 + i * 1728 + rng.uniform(0, 600)
                end = t + rng.uniform(5, 5000)
                more, at = [], end
                for _ in range(rng.choice((0, 0, 1, 2))):
                    at += rng.uniform(0, 3000)
                    more.append((at, rng.choice((0.0, 0.5, 1.0)), at + rng.uniform(5, 4000), rng.gauss(-0.2, 1), at - rng.choice((0, 60, 6000))))
                    at = more[-1][2]
                m = "C%d" % rng.randrange(12)
                if more and rng.random() < 0.3:                                                             # 다시 산 바로 그때 새로 적기 시작한 것도 있다
                    k = more[0]
                    xs.append((k[0], m, k[1], k[0] + rng.uniform(5, 9000), rng.gauss(-0.2, 1), k[4], []))
                xs.append((t, m, rng.choice((0.0, 0.5, 1.0)), end, rng.gauss(-0.2, 1), t - rng.choice((0, 60, 6000)), more))
            line.got = []
            for x in xs:
                line.add(x)
                most = max(most, len(line.line))
            todo, held, lost, got, sold, days = collections.defaultdict(list), {}, {}, [], [], collections.Counter()      # 따로 쓴 셈
            for i, (t, m, score, end, x, run, more) in enumerate(xs):
                todo[(t + 1) // 60].append((t, i, m, score, t, end, x, run, more))
            while todo:
                now, pick = todo.pop(min(todo)), {}
                for one in sorted(now):
                    pick[one[2]] = one                                                                      # 늦게 적기 시작한 것이 남는다
                for day, i, m, score, t, end, x, run, more in sorted(pick.values(), key=lambda one: (-one[3], one[2])):
                    for name in [name for name in held if held[name][0] <= t + 1]:
                        until, was = held.pop(name)
                        lost.update({name: until} if was <= 0 else {})
                    if m in held or (len(held) < 3 and days[(t + 1) // 86400] < cap):
                        if m not in held and not (fresh and m in lost and run < lost[m] - 1):
                            days[(t + 1) // 86400] += 1
                            held[m] = end, x
                            got.append((day, x))
                            sold.append((end, m, day, x))
                        for at, sc, until, y, on in more:
                            todo[(at + 1) // 60].append((day, i, m, sc, at, until, y, on, ()))
            score = line.done()
            self.assertEqual(line.got, got)
            sold = [(day, x) for _end, _m, day, x in sorted(sold)]
            total = [0.0] + list(itertools.accumulate(x for _day, x in sold))
            self.assertEqual((score.n, score.won), (len(sold), sum(x > 0 for _d, x in sold)))
            for have, want in ((score.up, sum(x for _d, x in sold if x > 0)), (score.dn, -sum(x for _d, x in sold if x < 0)), (score.deep, max(top - x for top, x in zip(itertools.accumulate(total, max), total)))):
                self.assertAlmostEqual(have, want, places=6)
            for day in {int(d // 86400) for d, _x in sold}:
                self.assertAlmostEqual(score.by[day], sum(x for d, x in sold if int(d // 86400) == day), places=6)
            self.assertEqual((most < 250, len(got) > 1000, set(lost) == {"C%d" % i for i in range(12)}, max(days.values()) == cap), (True, True, True, cap == 20), most)

    def test_a_path_not_seen_to_the_end_is_left_out(self):
        """제3세션 12/28 밤: 65초에 시세가 끊긴 것을 마지막에 읽은 값에 판 셈 치고 견주기에 넣었다. 4시간을 끝까지, 2분 넘게 끊기지 않고 본 것만 세고 몇을 뺐는지 적는다."""
        old = {k: v for k, v in self.row(0, 0.5).items() if k != "full"}                                    # 앞 판의 줄: 4시간을 그냥 드는 것이 끝났으면 끝까지 본 것이다
        held = dict(old, out=dict(old["out"], hold=[14400.0, "time", 0.1]))
        for r, want in ((self.row(0, 0.5), True), (self.row(0, 0.5, full=False), False), (self.row(0, 0.5, hole=120.0), True), (self.row(0, 0.5, hole=120.1), False), (old, False), (held, True), (dict(held, hole=300.0), False)):
            self.assertIs(op.whole(r), want)
        rows, cut = self.some(), [self.row(6, 9.0, full=False), self.row(7, 9.0, hole=500.0, kind="signal")]
        self.assertEqual(said(rows + cut), said(rows).replace("(12/28 부터)", "(12/28 부터) · 끝까지 못 봤거나 2분 넘게 끊겨 뺀 것 2"))
        self.assertEqual(op.report(rows + cut, 2), op.report(rows, 2).replace("빼 둔 것 2\n", "빼 둔 것 2\n  끝까지 못 봤거나 2분 넘게 끊겨 뺀 것 2\n"))
        empty = "\n📒 산 뒤 4시간을 끝까지 본 것끼리 견주기(12/28 부터) · 끝까지 못 봤거나 2분 넘게 끊겨 뺀 것 %d — 견줄 것이 남지 않았다"      # 말없이 비면 고장인지 모른다
        self.assertEqual((said(cut), said([])), (empty % 2, ""))
        tr = op.Trace(head(t=1800057600.0, t_on=0.0, again=1, at={"mk": [None, 0.0, 0.0, 0.0], "on": 0}))
        tr.add({"cuts": CUTS})
        for sec, bb in [(5.0 * k, 99.9) for k in range(1, 12)] + [(60.0, 97.9), (65.0, 98.4)]:             # 60초에 손절하고 바로 또 샀는데 65초부터 값이 없다
            if sec == 60:
                tr.add({"v": [60.0, 1, 1, 5, 1.5, 0.5, 0.5, 0.5], "mk": None})
            tr.add([sec, bb, bb + 0.05, 1.0, 1.0, 1.0, 1.0, 0, None])
        row = tr.row()
        self.assertEqual((row["full"], row["again"]["now"][0][0][2:4], op.whole(row), said([row])), (False, [65.0, "end"], False, empty % 1))
        for r, want in ((self.row(0, 0.5), 1), (self.row(0, 0.5, full=False), 0), (self.row(0, 0.5, hole=500.0), 0)):                     # 표마다도 스스로 거른다
            stops, ways = op.Stops(), op.Ways()
            r = dict(r, out=dict({k: r["out"]["now"] for k in op.WAYS}), again={k: [[], []] for k in op.WAYS})
            stops.add(r)
            ways.add(r)
            self.assertEqual((stops.by["모두", "now"].n if stops.by else 0, ways.n), (want, want))

    def test_every_stop_width_on_what_was_bought_first(self):
        """제3세션 12/28 밤의 표: 같은 때 산 것을 폭마다 판다. 모두 얼마 · 이길 때와 질 때 · 손익비 · 본전 승률 · 1.5% 넘게 잃은 것 · 가장 나쁜 5% · 막은 손실과 놓친 이익 · 그 뒤 돌아온 것. 꼭대기로 넷.
        아침 글에는 폭마다 한 줄: 처음 판 데까지와, 같은 신호를 자리 셋에 차례로 산 하루 — 다시 산 것을 빼고, 또 넣고(제3세션 12/29 "재매수 전후의 순손익 차이도 별도로")."""
        def one(i, kind, top, now, cut, **more):
            """top = 꼭대기(산 값에서 %), now = '지금처럼' 판 (분, 순이익 %), cut = {파는 법: (분, 순이익 %, 그 뒤 더 오른 것 %, 있으면 그 가운데 '지금처럼' 팔 때까지 오른 것 %)}. 적지 않은 것은 지금과 같은 때 팔았다: 그 뒤에 올랐어도 '돌아온 것' 이 아니다."""
            outs, legs = {k: cut.get(k, now + (3.0,)) for k in op.WAYS}, [[2700.0, 100.0, 3300.0, "x", -0.3, 2700.0, 1.0]] if i == 0 and cut else []      # 첫 것은 45분에 켜진 새 신호에 다시 사서 −0.3% 에 팔았다
            r = dict(self.row(i, now[1], kind=kind, **more), m="KRW-%d" % i, again={k: [legs if k in cut else []] * (1 + (k in op.FRESH)) for k in op.WAYS}, out={k: [60.0 * x[0], "x", x[1]] for k, x in outs.items()}, far={k: [-1.0, x[2]] for k, x in outs.items()}, till={k: x[-1] for k, x in cut.items()})
            r["far"]["now"] = [100 * (100.05 * (1 + now[1] / 100) / 0.9995 / (100 + top) - 1), 0.0]
            return r
        rows = [one(0, "buy", -0.2, (60, -2.2), {"s15": (40, -1.7, 0.1), "s12": (30, -1.4, 0.1), "s10": (25, -1.2, 0.1), "s08": (20, -1.0, 0.1), "s07": (18, -0.9, 0.1), "stage": (20, -1.0, 0.1), "s10be": (25, -1.2, 0.1)}),
                one(1, "signal", 0.2, (50, -2.1), {"s15": (40, -1.6, 0.0), "s12": (30, -1.3, 0.0), "s10": (25, -1.1, 0.0), "s08": (20, -0.9, 0.0), "s07": (18, -0.8, 0.0), "stage": (25, -1.1, 0.0), "s10be": (25, -1.1, 0.0)}),
                one(2, "signal", 0.45, (90, 0.1), {"s07": (10, -0.8, 1.3, 0.2), "stage": (30, -0.05, 0.4), "s10be": (30, -0.05, 0.4)}),
                one(3, "buy", 1.5, (100, 1.1), {"s10": (5, -1.1, 2.5), "s08": (4, -0.9, 2.3), "s07": (3, -0.8, 2.2), "stage": (4, -0.9, 2.3), "s10be": (5, -1.1, 2.5)}),
                one(4, "signal", 1.5, (9, 9.0), {}, late="surge", skip=1)]                                  # 거른 것은 세지 않는다
        few = one(5, "buy", 1.5, (9, 9.0), {})
        del few["out"]["s07"]                                                                               # 앞 판의 줄에는 이 폭이 없다: 같은 것들로 견주려고 통째로 뺀다
        now, tail = "모두 -186원 · 이김 50%(본전은 78%부터) · 이길 때 +0.60% · 질 때 -2.15% · 손익비 0.28", " · 1.5%% 넘게 잃은 것 %d%% · 가장 나쁜 5%% 평균 %.2f%%"
        s15, up15 = "모두 -126원 · 이김 50%(본전은 73%부터) · 이길 때 +0.60% · 질 때 -1.65% · 손익비 0.36", " · 막은 손실 +60원 · 놓친 이익 +0원 · 돌아온 것 "
        s10, up10 = "모두 -198원 · 이김 25%(본전은 92%부터) · 이길 때 +0.10% · 질 때 -1.13% · 손익비 0.09", " · 막은 손실 +120원 · 놓친 이익 -132원 · 돌아온 것 "
        s07, up07 = "모두 -198원 · 이김 0% · 질 때 -0.82%", " · 막은 손실 +156원 · 놓친 이익 -168원 · 돌아온 것 "
        stage, up_stage = "모두 -183원 · 이김 0% · 질 때 -0.76%", " · 막은 손실 +132원 · 놓친 이익 -129원 · 돌아온 것 "
        brief = lambda x: re.sub(r"\(본전은 \d+%부터\)| · 손익비 [\d.]+", "", x)                              # 아침 글에는 이김 · 이길 때 · 질 때만
        text = said(rows + [few])
        self.assertIn("(12/28 부터)\n▶ 손절 폭마다: 산 것과 안 산 신호 4번을 같은 때 6,000원씩 사서 처음 판 데까지(막은 손실 · 놓친 이익은 −2%%와 댄 것) | 같은 신호를 자리 셋에 차례로, 하루 200번까지 사면\n"
                      "· −2%%(12/28 까지): %s | 하루 -186원, 다시 산 것까지 -186원(모두 4번)\n· −1.5%%: %s%s0번 | 하루 -126원, 다시 산 것까지 -144원(모두 5번)\n· −1.2%%: 모두 -90원 · " % (brief(now), brief(s15), up15), text)
        for want in ("원, 다시 산 것까지 -108원(모두 5번)\n· −1%%(지금): %s%s1번 | 하루 -198원, 다시 산 것까지 -216원(모두 5번)\n· −0.8%%: 모두 -162원 · " % (brief(s10), up10),
                     "\n· −0.7%%: %s%s2번 | 하루 -198원, 다시 산 것까지 -216원(모두 5번)\n· 단계별: %s%s2번 | 하루 -183원, 다시 산 것까지 -201원(모두 5번)\n· −1%% + 본전 지키기: 모두 -207원 · " % (brief(s07), up07, brief(stage), up_stage),      # +0.45% 까지 갔던 것이 −0.7% 에 팔린 뒤 돌아왔다
                     "원, 다시 산 것까지 -225원(모두 5번)\n· 으뜸 '−1% + 본전 지키기': −2%보다 하루 -39원 · 나은 날 0/1\n▶ 사는 쪽"):
            self.assertIn(want, text)
        table = op.report(rows + [few], 0)
        for want in ("\n■ 손절 폭마다: 산 것과 안 산 신호 4번을 같은 때 6,000원씩 사서 처음 판 데까지만(막은 손실 · 놓친 이익은 −2%%와 댄 것. 다시 산 것은 아래에 따로)\n  −2%%(12/28 까지): %s%s\n  −1.5%%: %s%s%s−2%%로는 아직 들고 있을 때 0 · 이미 판 뒤 0 · −2%%보다 한 번에 +0.250%%p\n" % (
                         now, tail % (50, -2.2), s15, tail % (50, -1.7), up15),
                     "\n  −0.7%%: %s%s%s−2%%로는 아직 들고 있을 때 1 · 이미 판 뒤 1 · −2%%보다 한 번에 " % (s07, tail % (0, -0.9), up07), "\n  −1%%(지금): %s%s%s" % (s10, tail % (0, -1.2), up10), "\n  단계별: %s%s%s" % (stage, tail % (0, -1.1), up_stage),
                     "\n  [산 것 2번]\n  −2%(12/28 까지): 모두 -66원 · 이김 50%(본전은 67%부터) · ", "\n  [안 산 신호 2번]\n", "\n  [꼭대기가 본전에도 못 간 것 1번]\n  −2%(12/28 까지): 모두 -132원 · 이김 0% · 질 때 -2.20% · 1.5% 넘게 잃은 것 100% · ",
                     "\n  [꼭대기가 0 ~ 0.2% 1번]\n  −2%(12/28 까지): 모두 -126원 · ", "\n  [꼭대기가 0.2 ~ 0.5% 1번]\n  −2%(12/28 까지): 모두 +6원 · ",
                     "\n  [꼭대기가 0.5% 넘게 1번]\n  −2%(12/28 까지): 모두 +66원 · 이김 100% · 이길 때 +1.10% · 1.5% 넘게 잃은 것 0% · 가장 나쁜 5% 평균 +1.10%\n"):
            self.assertIn(want, table)
        self.assertNotIn("손절 폭마다", said(rows[4:] + [few]) + op.report(rows[4:] + [few], 0))              # 셀 것이 없으면 적지 않는다
        self.assertNotIn("0.5% 넘게 ", op.report(rows[:3], 0).partition("다시 사는 것까지")[0])           # 없는 무리는 적지 않는다
        for top, name in ((0.09, "본전에도 못 간 것"), (0.1, "0 ~ 0.2%"), (0.29, "0 ~ 0.2%"), (0.3, "0.2 ~ 0.5%"), (0.59, "0.2 ~ 0.5%"), (0.6, "0.5% 넘게"), (9.0, "0.5% 넘게")):      # 수수료 0.1%. 딱 닿은 것은 위의 무리다
            self.assertIn("\n  [꼭대기가 %s 1번]\n" % name, op.report([one(0, "buy", top, (60, -0.5), {})], 0))
        low = [one(i, "buy", -0.1, (60, -2.0 - 0.01 * i), {"s10": (9, -1.499 if i else -1.5, 0.0)}) for i in range(41)]      # 마흔하나의 5% 는 셋(올림): −2.40 · −2.39 · −2.38
        text = op.report(low, 0)
        self.assertIn(" · 1.5% 넘게 잃은 것 100% · 가장 나쁜 5% 평균 -2.39%\n", text)
        self.assertIn("· 1.5% 넘게 잃은 것 2% · 가장 나쁜 5% 평균 -1.50% · 막은 손실", text)                 # 꼭 −1.5% 는 센다
        many = lambda n, d: [one(24 * i, "signal" if i % 3 else "buy", 0.2, (60, -2.0), {"s10": (20, -2.0 + d + (0.05 if i % 2 else -0.05), 0.0)}) for i in range(n)]
        for n, d, want in ((30, 0.5, " → 더 낫다"), (30, -0.5, " → 더 나쁘다"), (29, 0.5, "")):
            text = said(many(n, d))
            self.assertEqual([x.partition("번) → ")[2] for x in text.split("\n") if x.startswith("· −") and " | 하루" in x], ["", "", "", want[3:], "", "", ""], (n, d))      # 그 폭에만
            self.assertEqual(text.endswith("없는 것은 아직 모른다"), bool(want))
            self.assertEqual([x[:7] for x in op.report(many(n, d), 0).split("\n■")[1].split("\n") if "이미 판 뒤 0 → " in x], ["  −1%(지"] * bool(want))      # 표의 묶음마다에는 붙이지 않는다

    def test_a_day_without_a_purchase_counts(self):
        """첫날 끝에 손해 보고 판 A 의 신호가 다음 날까지 켜져 있다: 새 신호에만 다시 사면 다음 날은 산 것이 없는 날(0)로 센다."""
        t0 = 1800057600.0 + 86400 - 600                                                                     # 하루가 바뀌기 10분 전
        def one(i, t, on, now, both, legs):
            row = dict(self.row(i, 0.0), t=t, m="A", id="r%d" % i, out={k: [60.0, "x", now if k in ("now", "be") else both] for k in op.WAYS}, far={k: [-0.3, 0.0] for k in op.WAYS}, again={k: [legs, []] for k in op.WAYS})
            return dict(row, at=dict(row["at"], on=on))
        leg = [120.0, 100.0, 180.0, "x", -0.5, 0.0, 1.0]
        ways = op.Ways(True)
        for r in (one(0, t0, 0, -2.0, -1.0, [leg]), one(1, t0 + 900, 900, 0.8, 0.6, [])):
            ways.add(r)
        self.assertEqual([[round(x, 6) for _t, x in ways.better(*k)] for k in (("s10be",), ("s10be", True), ("now", True))], [[1.0, -0.2], [1.5, -0.8], [0.5, -0.8]])
        self.assertIn("  −1%(지금): 하루 -27원(−2%보다 하루 +24원(±108) · 나은 날 1/2 · 가장 많이 나은 날을 빼면 -12원) · 산 것 모두 3번", "\n".join(ways.lines()))      # (−2.5 +0.8)/2 → (−1.5 +0.6)/2

    def test_a_score_by_hand(self):
        """판 차례로 +1 · 0 · −3 · (다음 날) +1.5: 0 은 이긴 것이 아니다."""
        s = op.Score([(0.0, 1.0), (10.0, 0.0), (20.0, -3.0), (86400.0, 1.5)])
        self.assertEqual((s.n, s.won, s.up, s.dn, s.deep, s.by), (4, 2, 2.5, 3.0, 3.0, {0: -2.0, 1: 1.5}))
        self.assertEqual(s.odds(), "이김 50%(본전은 55%부터) · 이길 때 +1.25% · 질 때 -1.50% · 손익비 0.83 · 번 것 ÷ 잃은 것 0.83")
        self.assertEqual(op.Score((0.0, x) for x in (-1.0, 3.0)).odds(0), "이김 50% · 이길 때 +3.00% · 질 때 -1.00%")
        self.assertEqual([op.Score((0.0, x) for x in xs).odds(1) for xs in ((1.0, 2.0), (0.0,), (-1.0, 3.0))],
                         ["이김 100% · 이길 때 +1.50%", "이김 0% · 질 때 +0.00%", "이김 50%(본전은 25%부터) · 이길 때 +3.00% · 질 때 -1.00% · 손익비 3.00"])

    def test_the_ways_to_lose_less_and_both_together(self):
        """제3세션 12/28 오후와 밤의 표: 하루 손익 · 산 것의 수 · 이김 · 이길 때와 질 때 · 손익비 · 본전이 되려면 · 번 것 ÷ 잃은 것 · 낙폭. 다시 산 것까지 차례로, 손해 보고 판 뒤 새 신호에만 다시 산 것은 따로."""
        t0 = 1800057600.0                                                                                   # 1/16 09:00 KST
        leg = lambda at, end, net, run: [60.0 * at, 100.0, 60.0 * end, "x", net, 60.0 * run, 1.0]
        def one(i, minute, m, now, both, kind="buy", legs=((), ()), **more):
            """now · both = (파는 분, 순이익 %). 본전 지키기만 한 것은 '지금처럼', 나머지는 both 와 같다."""
            outs = {k: [60 * x[0], "x", x[1]] for k in op.WAYS for x in [now if k in ("now", "be") else both]}
            row = dict(self.row(i, 0.0, kind=kind, **more), t=t0 + 60 * minute, m=m, out=outs, far={k: [-0.3, 0.0] for k in outs},
                       again={k: ([[], []] if k in ("now", "be") else [list(x) for x in legs])[:1 + (k in op.FRESH)] for k in op.WAYS})
            return dict(row, at=dict(row["at"], on=0))
        rows = [one(0, 0, "A", (60, -2.1), (20, -1.1), legs=([leg(25, 40, -0.3, 0)], [])), one(1, 5, "B", (30, 0.5), (10, -0.1), "signal"), one(2, 1440, "C", (50, -2.1), (15, -0.1)),
                {k: v for k, v in one(3, 1500, "D", (9, 9.0), (9, 9.0)).items() if k != "again"},           # 이 판 앞에 적기 시작한 것
                one(4, 1510, "E", (9, 9.0), (9, 9.0), "signal", late="surge", skip=1)]                      # 거른 것
        best = "으뜸 '−1% + 본전 지키기': −2%보다 하루 +63원(±171) · 나은 날 2/2 · 가장 많이 나은 날을 빼면 +6원"      # +0.1 · +2.0
        text = said(rows)                                                                                   # 처음 판 데까지: −2.1 +0.5 −2.1 = −222원 ↔ −1.1 −0.1 −0.1 = −78원. 하루로는 반
        self.assertIn(" 사면\n" + "".join("· %s: %s\n" % (name, "모두 -222원 · 이김 33% · 이길 때 +0.50% · 질 때 -2.10% | 하루 -111원, 다시 산 것까지 -111원(모두 3번)" if k == "now" else
                                                      "모두 -78원 · 이김 0% · 질 때 -0.43% · 막은 손실 +180원 · 놓친 이익 -36원 · 돌아온 것 0번 | 하루 -39원, 다시 산 것까지 -48원(모두 4번)") for k, name in op.STOPS.items())
                      + "· " + best + "\n▶ 사는 쪽", text)
        table = op.report(rows, 0)
        self.assertIn("\n■ 다시 사는 것까지 넣으면: 신호 3번을 자리 셋에 차례로, 하루 200번까지\n"
                      "  −2%(12/28 까지): 하루 -111원 · 산 것 모두 3번 · 이김 33%(본전은 81%부터) · 이길 때 +0.50% · 질 때 -2.10% · 손익비 0.24 · 번 것 ÷ 잃은 것 0.12 · 가장 깊은 낙폭 -252원 · 다시 산 것을 빼면 하루 -111원\n"      # 30분에 +0.5 가 가장 높았고 거기서 −3.7 까지
                      "  −2%(12/28 까지) · 손해 보고 판 종목은 새 신호에만 다시: 하루 -111원(−2%보다 하루 +0원(±0) · 나은 날 0/2 · 가장 많이 나은 날을 빼면 +0원) · 산 것 모두 3번 · 이김 33%", table)
        for want in ("\n  −1%(지금): 하루 -48원(−2%보다 하루 +63원(±171) · 나은 날 2/2 · 가장 많이 나은 날을 빼면 +6원) · 산 것 모두 4번 · 이김 0% · 질 때 -0.40% · 가장 깊은 낙폭 -96원 · 다시 산 것을 빼면 하루 -39원\n  −0.8%: ",      # −1.1 − 0.1 − 0.3 · −0.1
                     "\n  −1% + 본전 지키기 · 손해 보고 판 종목은 새 신호에만 다시: 하루 -39원(−2%보다 하루 +72원(±144) · 나은 날 2/2 · 가장 많이 나은 날을 빼면 +24원) · 산 것 모두 3번 · 이김 0% · 질 때 -0.43% · 가장 깊은 낙폭 -78원\n",
                     "\n  −1% + 꼭대기 높이에 따라: 하루 -48원(", "\n  날마다(−2%(12/28 까지) / −1.5% / −1.2% / −1%(지금) / −0.8% / −0.7% / 단계별 / −1% + 본전 지키기)\n  01/16: -96" + " / -90" * 7 + "\n  01/17: -126" + " / -6" * 7 + "\n  " + best + "\n"):
            self.assertIn(want, table)
        self.assertNotIn("다시 사는 것까지", op.report(rows[3:], 0))                                         # 셀 것이 없으면 적지 않는다
        self.assertNotIn("손절 폭마다", said(rows[3:]))
        self.assertIn("으뜸 '−1% + 본전 지키기': −2%보다 하루 +6원 · 나은 날 1/1\n", said(rows[:2]))          # 하루뿐이면 폭도, 뺄 날도 없다
        many = lambda n, d: [one(i, 1440 * i, "A", (60, -2.0), (20, -2.0 + d + (0.05 if i % 2 else -0.05)), "signal" if i % 3 else "buy") for i in range(n)]
        for n, d, want in ((30, 0.5, " → 더 낫다"), (30, -0.5, " → 더 나쁘다"), (29, 0.5, "")):
            text = said(many(n, d))
            line = next(x for x in text.split("\n") if x.startswith("· 으뜸 '"))
            self.assertEqual((line.endswith("원" + want), "더" in line), (True, bool(want)), line)
            self.assertEqual(text.endswith("없는 것은 아직 모른다"), bool(want))
        text = said([dict(r, out={k: r["out"]["s10be" if k == "s10be" else "now"] for k in op.WAYS}) for r in many(30, 0.5)])      # 으뜸 하나만 다르다
        self.assertEqual(([x[:12] for x in text.split("\n") if "→ 더 낫다" in x], text.endswith("없는 것은 아직 모른다")), (["· −1% + 본전 지", "· 으뜸 '−1% + "], True), text)
        same = [dict(r, out={k: r["out"]["now"] for k in op.WAYS}, again={k: [[[3660.0, 100.0, 3720.0, "x", 0.5, 0.0, 1.0]] if k == "s10be" else [], []] for k in op.WAYS}) for r in many(30, 0.5)]      # 처음 판 데까지는 같고 다시 산 것만 다르다
        text = said(same)
        self.assertEqual(([x[:12] for x in text.split("\n") if "→ 더 낫다" in x], text.endswith("없는 것은 아직 모른다")), (["· 으뜸 '−1% + "], True), text)

    def test_the_turn_seen_on_the_losing_side(self):
        """사용자 12/29 · 제3세션: 지금 쓰는 −1% 를 기준으로, 다시 산 것까지 하루에 얼마 · 먼저 팔아 막은 손실 · 놓친 이익 · 판 뒤 돌아온 것. 12/29 09:00 부터 산 것만 세고, 그 앞의 것은 표에 참고로 따로 적는다."""
        t0 = float(op.FALL_FROM)
        self.assertEqual((t0 % 86400, op.day_of({"t": t0}), op.FALL["s10"], op.Fall.base, op.Fall.main), (0, "12/29", op.STOPS["s10"].replace("(", "만("), "s10", "s10fail"))
        self.assertEqual((set(op.FALL) - set(op.WAYS), set(op.Fall.ways) - set(op.FALL)), ({"s10fail", "s10low", "slim", "slimup"}, {"stage", "s10be"}))
        leg = lambda at, end, net: [60.0 * at, 100.0, 60.0 * end, "x", net, 0.0, 1.0]
        def one(i, t, m, now, more, legs={}, kind="buy", **x):
            """now = −1% 로 판 (분, 순이익 %), more = {파는 법: (분, 순이익 %, 그 뒤 더 오른 것 %)}. 적지 않은 것은 −1% 와 같다."""
            outs = {k: more.get(k, now + (0.0,)) for k in op.CHAINS}
            row = dict(self.row(i, 0.0, kind=kind, **x), t=t, m=m, out={k: [60.0 * v[0], "x", v[1]] for k, v in outs.items()}, far={k: [-0.3, v[2]] for k, v in outs.items()}, till={},
                       again={k: [list(legs.get(k, ()))] * (1 + (k in op.FRESH)) for k in op.CHAINS})
            return dict(row, at=dict(row["at"], on=0))
        rows = [one(0, t0, "A", (60, -1.2), {"s10fail": (20, -0.6, 0.1), "s10low": (10, -0.5, 1.5), "stage": (50, -1.0, 0.0), "s10be": (55, -0.2, 0.0)}, {"s10fail": [leg(25, 40, -0.4)]}),      # 먼저 판 것 둘. 뒤의 것은 그 뒤 산 값 +0.2% 위로 돌아왔다(−0.5% 에서 +1.5%)
                one(1, t0 + 300, "B", (50, 0.6), {"s10fail": (30, -0.4, 1.4), "slim": (5, -0.7, 0.2)}, kind="signal"),
                one(2, t0 + 86400, "C", (50, -1.2), {"s10fail": (70, 0.3, 0.0), "slimup": (45, -0.1, 0.0)})]                                      # 더 늦게 판 것은 '먼저 판 것' 이 아니다
        skipped, early = one(3, t0 + 600, "E", (9, 9.0), {}, late="surge", skip=1), one(4, t0 - 1, "F", (9, -9.0), {})      # 거른 것 · 그 앞에 산 것
        old = one(5, t0 + 700, "G", (9, 9.0), {})
        for k in op.FALL:                                                                                   # 이 판 앞에 끝난 줄에는 새 법이 없다
            if k not in op.WAYS:
                del old["out"][k], old["again"][k]
        want = ["손실 쪽에서도 꺾임을 보면(어느 것이든 −1% 에는 판다): 12/29 9시부터 산 신호 3번을 자리 셋에 차례로, 다시 산 것까지",
                "−1%만(지금): 하루 -54원 · 산 것 모두 3번 · 이김 33% · 이길 때 +0.60% · 질 때 -1.20%",      # 판 차례로 +0.6 −1.2 │ −1.2 → 이틀에 −1.8%
                "상승 실패 감지: 하루 -33원(지금보다 하루 +21원 · 나은 날 1/2) · 산 것 모두 4번 · 이김 25% · 이길 때 +0.30% · 질 때 -0.47% · 지금보다 먼저 판 것 2(막은 손실 +36원 · 놓친 이익 -60원 · 돌아온 것 1)",
                "지금의 꺾임을 손실 쪽에도: 하루 -33원(지금보다 하루 +21원 · 나은 날 1/2) · 산 것 모두 3번 · 이김 33% · 이길 때 +0.60% · 질 때 -0.85% · 지금보다 먼저 판 것 1(막은 손실 +42원 · 놓친 이익 +0원 · 돌아온 것 1)",
                "오를수록 손절을 좁게: 하루 -93원(지금보다 하루 -39원 · 나은 날 0/2) · 산 것 모두 3번 · 이김 0% · 질 때 -1.03% · 지금보다 먼저 판 것 1(막은 손실 +0원 · 놓친 이익 -78원 · 돌아온 것 0)",
                "거기에, 많이 오른 것은 더 놔두기: 하루 -21원(지금보다 하루 +33원 · 나은 날 1/2) · 산 것 모두 3번 · 이김 33% · 이길 때 +0.60% · 질 때 -0.65% · 지금보다 먼저 판 것 1(막은 손실 +66원 · 놓친 이익 +0원 · 돌아온 것 0)",
                "같은 신호를 앞의 법으로 팔았으면 하루에: 단계별 -48원 · −1% + 본전 지키기 -24원"]
        best = "으뜸 '상승 실패 감지': 지금보다 하루 +21원"
        text = said(rows + [skipped, early, old])
        self.assertIn("\n▶ " + "\n· ".join(want) + "\n· " + best, text)
        self.assertEqual(text.count("손실 쪽에서도"), 1)                                                   # 아침 글에는 앞의 것을 적지 않는다
        self.assertIn("▶ 손절 폭마다: 산 것과 안 산 신호 5번을 ", text)                                    # 앞의 표는 새 법이 없는 줄도 그대로 센다
        table = op.report(sorted(rows + [skipped, early, old], key=lambda r: r["t"]), 0)
        self.assertIn("\n■ %s\n  %s\n  상승 실패 감지: 하루 -33원(지금보다 하루 +21원(±" % (want[0], "−1%만(지금): 하루 -54원 · 산 것 모두 3번 · 이김 33%(본전은 67%부터) · 이길 때 +0.60% · 질 때 -1.20% · 손익비 0.50 · 번 것 ÷ 잃은 것 0.25 · 가장 깊은 낙폭 -144원"), table)      # 판 차례로 +0.6 −1.2 │ −1.2
        self.assertIn("\n■ (참고 — 이 생각이 나온 날이라 증거로 치지 않는다) 손실 쪽에서도 꺾임을 보면(어느 것이든 −1% 에는 판다): 12/29 9시 앞에 산 신호 1번을 자리 셋에 차례로, 다시 산 것까지\n  −1%만(지금): 하루 -540원 · 산 것 모두 1번", table)
        self.assertNotIn("손실 쪽에서도", said([early, old, skipped]) + op.report([skipped, old], 0))      # 셀 것이 없으면 적지 않는다
        many = lambda n, d: [one(i, t0 + 86400 * i, "A", (60, -1.0), {"s10fail": (20, -1.0 + d + (0.05 if i % 2 else -0.05), 0.0)}, kind="signal" if i % 3 else "buy") for i in range(n)]
        for n, d, arrow in ((30, 0.5, " → 더 낫다"), (30, -0.5, " → 더 나쁘다"), (29, 0.5, "")):
            text = said(many(n, d))
            self.assertEqual(([x for x in text.split("\n") if "→" in x and "초" not in x and "뒤" not in x and x.endswith((" 낫다", " 나쁘다"))] != [], text.endswith("없는 것은 아직 모른다")), (bool(arrow), bool(arrow)), (n, d))
            line = next(x for x in text.split("\n") if x.startswith("· 으뜸 '상승 실패 감지'"))
            self.assertTrue(line.endswith("원" + arrow), line)
        lost = op.Fall()
        for r in (dict(rows[0], full=False), dict(rows[0], hole=500.0)):                                    # 끝까지 못 본 것은 스스로 거른다
            lost.add(r)
        self.assertEqual((lost.n, lost.lines(), lost.early["s10fail"]), (0, [], [0, 0.0, 0.0, 0]))

    def test_what_was_earned_is_kept(self):
        """제3세션 12/29 "+0.5% 이상 갔다가 손실로 끝난 거래" · "번 것을 모두 반납하지 않게": 12/29 15:00 부터 산 것만, 지금 쓰는 −1% 를 기준으로 하루에 얼마. 그렇게 끝난 것의 수와, 둔 까닭(신호가 켜져 있었나)까지."""
        t0 = float(op.NEW_FROM)
        self.assertEqual((op.since_text(t0), op.since_text(op.FALL_FROM), t0 - op.START), ("12/29 15시", "12/29 9시", 30 * 3600))
        self.assertEqual((op.KEEP["s10"], op.Keep.base, op.Keep.main, set(op.KEEP) - set(op.CHAINS), set(op.KEEP) & set(op.WAYS)), (op.FALL["s10"], "s10", "climb", set(), {"s10"}))
        def one(i, t, now, top, more={}, legs={}, kind="buy", **x):
            """now = −1% 로 판 (분, 순이익 %), top = 그때까지의 꼭대기에서 팔았으면 몇 %, more = {파는 법: (분, 순이익 %, 그 뒤 더 오른 것 %)}. 적지 않은 것은 −1% 와 같다."""
            outs = {k: more.get(k, now + (0.0,)) for k in op.CHAINS}
            far = {k: [100 * ((100 + v[1]) / (100 + top) - 1) if k == "s10" else -0.3, v[2]] for k, v in outs.items()}
            return dict(self.row(i, 0.0, kind=kind, **x), t=t, m="KRW-%d" % i, out={k: [60.0 * v[0], "x", v[1]] for k, v in outs.items()}, far=far, till={}, again={k: [list(legs.get(k, ()))] * (1 + (k in op.FRESH)) for k in op.CHAINS})
        leg = [3000.0, 100.0, 3600.0, "x", -0.4, 3000.0, 1.0]
        rows = [one(0, t0, (40, -1.3), 0.7, {"k5": (30, -0.1, 1.5), "k5p": (29, 0.1, 0.0), "climb": (29, 0.1, 0.0), "ladder": (29, 0.1, 0.0)}, {"climb": [leg]}, kept=1),
                one(1, t0 + 60, (50, -1.2), 0.5, {"climb": (20, 0.0, 0.0)}, kind="signal", kept=0), one(2, t0 + 86400, (60, 0.9), 1.6, {"climb": (55, 1.0, 0.0), "ladder": (30, 0.5, 0.0)}, kept=0),
                one(3, t0 + 86460, (30, -1.1), 0.49, kind="signal", kept=1),                                # 딱 0.5% 에 못 갔다(0.0025 의 여유 밖)
                one(4, t0 + 120, (9, -1.5), 0.9, late="surge", skip=1, kept=1), one(5, t0 - 1, (9, -1.4), 0.8, kept=1)]      # 거른 것 · 그 앞에 산 것
        want = ["번 것을 지키면 — 신호가 켜져 있어도 판다(어느 것이든 −1% 에는 판다): 12/29 15시부터 산 신호 4번을 자리 셋에 차례로, 다시 산 것까지",
                "−1%만(지금): 하루 -81원 · 산 것 모두 4번 · 이김 25% · 이길 때 +0.90% · 질 때 -1.20%",      # 이틀에 −1.3 −1.2 −1.1 +0.9
                "+0.5% 갔으면 본전은: 하루 -45원(지금보다 하루 +36원 · 나은 날 1/2) · 산 것 모두 4번 · 이김 25% · 이길 때 +0.90% · 질 때 -0.80% · 지금보다 먼저 판 것 1(막은 손실 +72원 · 놓친 이익 +0원 · 돌아온 것 1)",
                "+0.5% 갔으면 +0.1%는: 하루 -39원(지금보다 하루 +42원 · 나은 날 1/2) · 산 것 모두 4번 · 이김 50% · 이길 때 +0.50% · 질 때 -1.15% · 지금보다 먼저 판 것 1(막은 손실 +84원 · 놓친 이익 +0원 · 돌아온 것 0)",
                "거기에, +1%부터는 꼭대기를 따라가며: 하루 -12원(지금보다 하루 +69원 · 나은 날 2/2) · 산 것 모두 5번 · 이김 40% · 이길 때 +0.55% · 질 때 -0.50% · 지금보다 먼저 판 것 3(막은 손실 +162원 · 놓친 이익 +0원 · 돌아온 것 0)",
                "높이마다 정해 둔 값에(꺾임 대신): 하루 -51원(지금보다 하루 +30원 · 나은 날 1/2) · 산 것 모두 4번 · 이김 50% · 이길 때 +0.30% · 질 때 -1.15% · 지금보다 먼저 판 것 2(막은 손실 +84원 · 놓친 이익 -24원 · 돌아온 것 0)",
                "지금의 법으로 +0.5% 넘게 갔다가 잃고 끝난 것 2번(산 것 1) -150원: 꺾였을 때 신호가 켜져 있어 둔 것 1 · 파는 자리(+0.2% 위)를 한 번에 지나친 것 1"]
        text = said(rows)
        self.assertIn("(12/28 부터)\n▶ " + "\n· ".join(want) + "\n· 으뜸 '거기에, +1%부터는 꼭대기를 따라가며': 지금보다 하루 +69원(±189) · 나은 날 2/2 · 가장 많이 나은 날을 빼면 +6원\n▶ 손실 쪽에서도", text)      # 첫날 +2.2 · 이튿날 +0.1
        self.assertEqual(text.count("번 것을 지키면"), 1)                                                   # 아침 글에는 앞의 것을 적지 않는다
        table = op.report(sorted(rows, key=lambda r: r["t"]), 0)
        self.assertIn("\n■ %s\n  %s\n" % (want[0], "−1%만(지금): 하루 -81원 · 산 것 모두 4번 · 이김 25%(본전은 57%부터) · 이길 때 +0.90% · 질 때 -1.20% · 손익비 0.75 · 번 것 ÷ 잃은 것 0.25 · 가장 깊은 낙폭 -216원"), table)      # 판 차례로 −1.3 −1.2 │ −1.1 +0.9
        for k, deep in (("k5", 144), ("k5p", 138), ("climb", 90), ("ladder", 108)):                         # climb: 0 +0.1 −0.4 │ −1.1 +1.0
            (line,) = [x for x in table.split("(참고")[0].split("\n") if x.startswith("  %s: 하루" % op.KEEP[k])]
            self.assertIn(" · 가장 깊은 낙폭 -%d원 · 지금보다" % deep, line)
        self.assertIn("\n■ (참고 — 이 생각이 나온 날이라 증거로 치지 않는다) 번 것을 지키면 — 신호가 켜져 있어도 판다(어느 것이든 −1% 에는 판다): 12/29 15시 앞에 산 신호 1번을 자리 셋에 차례로, 다시 산 것까지\n  −1%만(지금): 하루 -84원 · 산 것 모두 1번", table)
        self.assertNotIn("번 것을 지키면", said(rows[4:]) + op.report(rows[4:5], 0))                         # 셀 것이 없으면 적지 않는다
        old = one(6, t0 + 60, (9, 9.0), 9.5)
        del old["out"]["climb"], old["again"]["climb"]                                                      # 이 판 앞에 끝난 줄에는 새 법이 없다
        self.assertEqual(said(rows + [old]).split("▶")[1], text.split("▶")[1])
        many = lambda n, d: [one(i, t0 + 86400 * i, (60, -1.0), 0.1, {"climb": (20, -1.0 + d + (0.05 if i % 2 else -0.05), 0.0)}, kind="signal" if i % 3 else "buy") for i in range(n)]
        for n, d, arrow in ((30, 0.5, " → 더 낫다"), (30, -0.5, " → 더 나쁘다"), (29, 0.5, "")):
            text = said(many(n, d))
            line = next(x for x in text.split("\n") if x.startswith("· 으뜸 '거기에, +1%"))
            self.assertEqual((line.endswith("원" + arrow), "더" in line.rpartition("원")[2], text.endswith("없는 것은 아직 모른다")), (True, bool(arrow), bool(arrow)), line)

    def test_the_level_that_is_kept_never_goes_down(self):
        """제3세션 12/29 의 표: +0.2 ~ 0.5% → −0.3%, 0.5 ~ 1% → +0.1%, 1 ~ 2% → 꼭대기에서 −0.5%, 2% 위 → 꼭대기에서 −0.8%, "기준을 다시 낮추지 않는 방식". 산 값 100, 수수료를 빼면 0.1 이 준다."""
        at = lambda k, *tops: [round(op.guarded(op.RULES[k][1], 100.0, 100.1 + x), 4) for x in tops]      # x = 꼭대기에서 팔았으면 몇 %
        self.assertEqual(at("ladder", 0.19, 0.2, 0.49, 0.5, 0.99), [0.0, 99.8, 99.8, 100.2, 100.2])
        self.assertEqual(at("climb", 0.49, 0.5, 0.99), [0.0, 100.2, 100.2])
        for k in ("climb", "ladder"):
            self.assertEqual(at(k, 1.0, 1.5, 2.0, 2.2, 2.31, 5.0), [round(x, 4) for x in (101.1 * 0.995, 101.6 * 0.995, 102.1 * 0.995, 102.1 * 0.995, 102.41 * 0.992, 105.1 * 0.992)])      # 2% 를 막 넘으면 앞 칸의 끝이 더 높다
        self.assertEqual(at("k5p", 0.49, 0.5, 9.0), [0.0, 100.2, 100.2])
        for k in ("k5p", "climb", "ladder"):
            levels = at(k, *(x / 100 for x in range(0, 600)))
            self.assertEqual(levels, sorted(levels), k)

    def test_buying_only_what_meets_a_condition(self):
        """제3세션 12/29 "조건을 하나씩 더해 지금과 비교": 처음 신호가 맞은 것 ↔ 아닌 것의 한 번 평균과 떨어진 비율, 그것만 자리 셋에 차례로 샀으면 하루에 얼마(다시 산 것까지). 어느 것이나 지금 쓰는 −1% 로 판다.
        처음 신호가 안 맞았는데 나중에 맞아서 산 것은 그때 산 것으로 센다."""
        t0 = float(op.NEW_FROM)
        self.assertEqual((op.SELL, op.BUYS["two"][1], op.BUYS["three"][1], op.BUYS["four"][1], op.Buys.main), ("s10", ("up", "calm"), ("up", "calm", "tight"), ("up", "calm", "tight", "low"), "three"))
        self.assertEqual([op.FITS["tight"]([None, 1, None], pct) for pct in (0.2, 0.2002)], [True, False])      # 딱 0.2%(999 · 1,001원)는 맞는다
        def one(i, t, x, fits, later={}, kind="buy", again=(), **more):
            """x = 처음 산 것을 −1% 로 판 순이익(%, 30분에), fits = 처음 신호가 맞은 조건들, later = {조건: 그 뒤 산 것들}. 적지 않은 것은 처음 신호가 맞았으면 again(지금처럼 다시 산 것)과 같다."""
            row = dict(self.row(i, 5.0, 5.0, kind=kind, **more), t=t, m="KRW-%d" % i, again={"s10": [list(again)]}, buy={k: [int(k in fits), list(later.get(k, again if k in fits else ()))] for k in op.BUYS})
            row["out"]["s10"], row["far"]["s10"] = [1800.0, "x", x], [-0.3, 0.0]
            return row
        every, leg = tuple(op.BUYS), lambda at, out, x: [60.0 * at, 100.0, 60.0 * out, "x", x, 60.0 * at, 1.0]
        rows = [one(0, t0, 0.6, every, again=[leg(40, 50, -0.4)], later={"tight": [], "three": [], "fresh": [leg(40, 50, -0.4)]}),      # 다시 살 때는 호가 차이가 벌어져 있었다
                one(1, t0 + 60, -1.2, ("up", "fresh", "s1"), {"three": [leg(20, 30, 0.5)], "w5": [leg(5, 25, -1.0)]}, kind="signal", lv={"-1": [600, 0.0]}),      # 셋 다 맞은 것은 20분 뒤
                one(2, t0 + 86400, -1.2, ("calm", "tight", "fresh"), {}, lv={"-1": [600, 0.0]}),
                one(3, t0 + 61, 9.0, every, late="surge", skip=1), one(4, t0 - 1, 9.0, every), one(8, t0 + 62, 9.0, every)]      # 거른 것 · 15시 앞에 산 것 · 이 판을 올리기 전에 산 것
        del rows[5]["buy"]
        text = said(rows)
        for want in ("(12/28 부터)\n▶ 사는 조건을 더하면(어느 것이든 지금처럼 판다): 12/29 15시부터 신호 3번. 맞는 것 ↔ 아닌 것의 한 번 평균 · 30분 안에 −1% 로 떨어진 비율 | 그것만 자리 셋에 차례로 사면, 다시 산 것까지 하루에\n"
                     "· 지금 그대로: 3번 -0.60% · 67% | -66원(모두 4번 · 한 번 -0.55%)\n"                         # +0.6 −0.4 −1.2 │ −1.2 → 이틀에 −2.2
                     "· 30분 전보다 내려 있지 않은 것: 2번 -0.30% · 50% ↔ 1번 -1.20% · 100% | -30원(모두 3번 · 한 번 -0.33%)\n"
                     "· 4시간 안에 급등한 뒤가 아닌 것: 2번 -0.30% · 50% ↔ 1번 -1.20% · 100% | -30원(모두 3번 · 한 번 -0.33%)\n· 호가 차이 0.2% 안: 2번 -0.30% · 50% ↔ 1번 -1.20% · 100% | -18원(모두 2번 · 한 번 -0.30%)\n",
                     "\n· 앞의 셋 다: 1번 +0.60% · 0% ↔ 2번 -1.20% · 100% | +33원(모두 2번 · 한 번 +0.55%)\n",      # 20분 뒤에 산 +0.5 까지
                     "\n· 손해 보고 판 종목은 새 신호에만 다시: -66원(모두 4번 · 한 번 -0.55%)\n· 신호 1분 뒤에: +6원(모두 2번 · 한 번 +0.10%) / 3분 뒤에: +6원(모두 2번 · 한 번 +0.10%) / 5분 뒤에: -24원(모두 3번 · 한 번 -0.27%)\n"
                     "· 1분 뒤에도 켜져 있으면: -30원(모두 3번 · 한 번 -0.33%) / 3분 뒤에도: +6원(모두 2번 · 한 번 +0.10%) / 5분 뒤에도: +6원(모두 2번 · 한 번 +0.10%)\n"
                     "· 으뜸 '앞의 셋 다': 맞는 것이 아닌 것보다 한 번에 +1.800%p — 아직 모른다\n"):
            self.assertIn(want, text)
        table = op.report(sorted(rows, key=lambda r: r["t"]), 0)
        self.assertIn("\n■ 사는 조건을 더하면(", table)
        self.assertIn("\n  앞의 셋 다: 1번 +0.60% · 0% ↔ 2번 -1.20% · 100% | +33원(모두 2번 · 한 번 +0.55%)\n", table)
        self.assertIn("\n  지금보다 하루에(앞의 셋 다) 지금보다 하루 +99원(±81) · 나은 날 2/2 · 가장 많이 나은 날을 빼면 +72원\n", table)      # 첫날 −1.0 → +1.1, 이튿날 −1.2 → 0
        self.assertNotIn("사는 조건을 더하면", said(rows[3:]) + op.report(rows[3:], 0))                      # 셀 것이 없으면 적지 않는다
        lonely = said(rows[:1])                                                                             # 한쪽이 없으면 견주지 않는다
        self.assertIn("\n· 앞의 셋 다: 1번 +0.60% · 0% ↔ 없음 | +36원(모두 1번 · 한 번 +0.60%)\n", lonely)
        self.assertNotIn("으뜸 '앞의 셋 다'", lonely)
        self.assertIn(" ↔ 1번 -1.20% · 100% | +0원(모두 0번)\n", said(rows[2:3]))                                # 맞는 것이 하나도 없어 사지 않았다
        dawn = one(5, 1798588800.0 - 600, -1.2, (), {"three": [leg(20, 30, 0.5)]})                          # 08:50 의 신호를 09:10 에 샀다: 신호가 켜진 날의 것으로 센다
        self.assertIn("\n· 앞의 셋 다: 없음 ↔ 1번 -1.20% · 0% | +30원(모두 1번 · 한 번 +0.50%)\n", said([dawn]))
        self.assertIn("\n  지금보다 하루에(앞의 셋 다) 지금보다 하루 +102원 · 나은 날 1/1\n", op.report([dawn], 0))      # −1.2 → +0.5
        still = [one(6, t0, -1.2, every), dict(one(7, t0 + 2400, -1.0, every), m="KRW-6", at={"on": 1200.0, "mk": [None, 0, 0, 50]})]      # 30분에 손해 보고 판 종목을 40분에 또 산 것: 그 신호는 20분부터 켜져 있던 것이다
        self.assertIn("\n· 지금 그대로: 2번 -1.10% · 0% | -132원(모두 2번 · 한 번 -1.10%)\n", said(still))
        self.assertIn("\n· 손해 보고 판 종목은 새 신호에만 다시: -72원(모두 1번 · 한 번 -1.20%)\n", said(still))
        self.assertIn("\n· 손해 보고 판 종목은 새 신호에만 다시: -132원(모두 2번 · 한 번 -1.10%)\n", said([still[0], dict(still[1], at={"on": 300.0, "mk": [None, 0, 0, 50]})]))      # 판 뒤에 새로 켜진 것이면 산다
        many = lambda n, d: [one(i, t0 + 43200 * i, (d if i % 2 else 0.0) + (0.05 if i % 4 > 1 else -0.05), every if i % 2 else (), kind="signal" if i % 3 else "buy") for i in range(n)]
        for n, d, word in ((60, 0.5, "더 낫다"), (60, -0.5, "더 나쁘다"), (58, 0.5, "아직 모른다")):         # 적은 쪽이 서른 번은 되어야 한다
            text = said(many(n, d))
            self.assertTrue(next(x for x in text.split("\n") if x.startswith("· 으뜸 '앞의 셋")).endswith("— " + word), (n, d))
            self.assertEqual(text.endswith("없는 것은 아직 모른다"), word != "아직 모른다")

    def test_not_knowing_is_not_the_same_as_not_meeting_it(self):
        """제3세션 1/1: 5분 저점을 못 낸 신호가 '저점이 낮아진 것' 으로 세어졌다. 모르면 사지 않지만 어긋난 쪽에는 넣지 않는다. 어긋난 것이 하나라도 있으면 나머지를 몰라도 어긋난 것이다."""
        for need, by, pct, want in ((("low",), [0.1, 0, 0.0], 0.1, 1), (("low",), [0.1, 0, -0.01], 0.1, 0), (("low",), [0.1, 0, None], 0.1, None), (("up",), [None, 0, 0.1], 0.1, None), (("up",), [0.0, 0, None], 0.1, 1),
                                    (("up",), [-0.1, 0, None], 0.1, 0), (("calm",), [None, 1, None], 0.1, 0), (("calm",), [None, 0, None], 0.1, 1), (("tight",), [None, 0, None], 0.3, 0), (("tight",), [None, 0, None], 0.2, 1),
                                    (op.BUYS["four"][1], [0.1, 0, None], 0.1, None), (op.BUYS["four"][1], [0.1, 0, None], 0.3, 0), (op.BUYS["four"][1], [None, 1, 0.1], 0.1, 0), (op.BUYS["four"][1], [0.1, 0, 0.1], 0.1, 1), ((), [None, 1, None], 9.0, 1)):
            self.assertEqual(op.fits(need, by, pct), want, (need, by, pct))
        t0 = float(op.NEW_FROM)
        rows = [dict(self.row(i, x, kind="signal"), t=t0 + 60 * i, m="KRW-%d" % i, by=by, at={"mk": [None, 0, -0.1, 50], "chg30": -1.0}, again={"s10": [[]]}, buy={k: [int(k not in ("up", "two", "three", "low", "four") or ok), []] for k in op.BUYS})
                for i, (x, by, ok) in enumerate(((0.6, [0.1, 0, 0.1], 1), (-1.2, [-0.1, 0, -0.1], 0), (-1.2, [None, 0, None], 0), (-1.2, [None, 0, None], 0)))]
        for r, x in zip(rows, (0.6, -1.2, -1.2, -1.2)):
            r["out"]["s10"], r["far"]["s10"] = [1800.0, "x", x], [-0.3, 0.0]
        late = dict(rows[1], id="late", lag=20.0)
        del late["buy"]
        text, table = said(rows + [late]), op.report(rows + [late], 0)
        self.assertIn("신호 4번. 맞는 것 ↔ 아닌 것의 한 번 평균 · 30분 안에 −1% 로 떨어진 비율 | 그것만 자리 셋에 차례로 사면, 다시 산 것까지 하루에 · 늦게 확인돼 뺀 것 1\n· 지금 그대로: 4번 -0.75% · 0% | ", text)
        for k in ("up", "low"):
            self.assertIn("\n· %s: 1번 +0.60%% · 0%% ↔ 1번 -1.20%% · 0%% · 모름 2번 | +36원(모두 1번 · 한 번 +0.60%%)\n" % op.BUYS[k][0], text)      # 모르는 둘은 사지도 않는다
        self.assertIn("\n· %s: 4번 -0.75%% · 0%% ↔ 없음 | " % op.BUYS["calm"][0], text)
        self.assertIn("\n■ 사는 조건을 더하면(", table)
        self.assertEqual((table.count(" · 모름 2번 | "), table.count("늦게 확인돼 뺀 것 1")), (5, 1))
        rows += [dict(rows[0], id="up%d" % i, t=rows[0]["t"] + 600 + i, at=dict(rows[0]["at"], chg30=1.0, mk=[None, 0.0, 0.5, 60.0])) for i in range(2)]
        late = dict(rows[1], id="late", lag=20.0, at=dict(rows[1]["at"], chg30=1.0, mk=[None, 0.0, 0.5, 60.0]))
        split = lambda rows: [x for x in op.report(rows, 0).split("\n") if "산 때 시장이" in x or x.startswith(("  30분 전보다 내려 있음", "  올라 있음"))]
        self.assertEqual([x[2:].split(":")[0] for x in split(rows)], ["산 때 시장이 내리고 있던 것 4", "산 때 시장이 오르고 있던 것 2", "30분 전보다 내려 있음 4", "올라 있음 2"])
        self.assertEqual(split(rows + [late]), split(rows))                                                 # 산 때의 모습으로 가른 표에도 넣지 않는다
        rows = [dict(r, sig={"score": 1.0 + 0.5 * (i % 2)}, at=dict(r["at"], on=60 * (i % 2))) for i, r in enumerate(rows)]
        split = lambda rows: [x for x in said(rows).split("\n") if " ↔ " in x and x.startswith(("· 신호 점수가", "· 신호가 1분 더"))]
        self.assertEqual((len(split(rows)), split(rows + [dict(rows[1], id="late", lag=20.0)])), (2, split(rows)))      # 아침 글의 둘도
        self.assertEqual([op.brief(dict(late, at=dict(late["at"], on=on)))[5] - late["t"] for on in (None, 0.0, 20.0, 80.0)], [0.0, 0.0, 0.0, -60.0])      # 신호가 켜진 지 몇 초(on)는 20초 뒤에 잰 것이다

    def test_what_was_bought_later_is_counted_as_bought_then(self):
        """처음 신호가 조건에 안 맞아 나중에 산 것(chosen)은 산 때 · 값 · 점수가 그때의 것이고, 날은 신호가 처음 켜진 때로 센다(지금과 같은 날끼리 댄다)."""
        r = dict(self.row(0, 0.0), sig={"score": 1.3}, buy={"up": [0, [[600.0, 101.0, 900.0, "stop", -1.1, 540.0, 1.2], [1200.0, 99.0, 1500.0, "turn", 0.4, 1200.0, 1.4]]], "calm": [1, []], "tight": [0, []]})
        r["out"]["s10"] = [300.0, "stop", -1.2]
        t = r["t"]
        self.assertEqual(op.chosen(r, "up"), (t + 600, M, 1.2, t + 900, -1.1, t + 540, [(t + 1200, 1.4, t + 1500, 0.4, t + 1200)]))
        self.assertEqual((op.chosen(r, "calm"), op.chosen(r, "tight")), ((t, M, 1.3, t + 300, -1.2, t, []), None))
        line = op.Line()
        line.add(op.chosen(dict(r, t=1800057600.0 - 700), "up"), 1800057600.0 - 700)                        # 09:00 에 100초 못 미쳐 사서, 넘겨서 판 것과 그 뒤 또 산 것
        self.assertEqual({k: round(v, 4) for k, v in line.done().by.items()}, {1800057600 // 86400 - 1: -0.7})

    def test_what_the_signal_picked_beside_the_others(self):
        """으뜸 = 산 것과 안 산 신호를 합친 30분 뒤의 차이. 거른 것은 따로만 적고, 견줄 종목이 셋보다 적었던 것은 세지 않는다."""
        vs = lambda *xs: {str(h): x for h, x in zip((1, 5, 15, 30, 60, 240), xs) if x}
        rows = [self.row(0, 0.0, vs=vs([0.0, 0.1, 40.0, 9], [0.1, -0.1, 60.0, 9], None, [-0.5, -1.2, 80.0, 9], [-0.6, -1.0, 70.0, 8], [-1.0, -3.0, 90.0, 9])),
                self.row(1, 0.0, vs=vs(None, [0.3, -0.3, 70.0, 3], None, [-0.7, 0.4, 10.0, 3])), self.row(2, 0.0, kind="signal", vs=vs(None, None, None, [-0.6, 0.2, 30.0, 12])),
                self.row(3, 0.0, kind="signal", vs=vs(None, None, None, [9.0, 0.0, 100.0, 2])), self.row(4, 0.0), self.row(5, 0.0, kind="signal", late="surge", skip=1, vs=vs(None, None, None, [-2.0, 0.0, 0.0, 9]))]
        head = "신호가 종목을 잘 고르나: 신호 뒤 값이 움직인 % ↔ 같은 때 살 수 있었지만 신호가 없던 종목들의 평균(비용 빼기 전)\n"
        self.assertIn("(12/28 부터)\n▶ " + head + "· 산 것 2번: 5분 +0.20 ↔ -0.20 · 30분 -0.60 ↔ -0.40 · 4시간 -1.00 ↔ -3.00\n· 안 산 신호 1번: 30분 -0.60 ↔ +0.20\n· 급등해서 거른 것 1번: 30분 -2.00 ↔ +0.00\n"
                      "· 산 것과 안 산 신호를 합쳐 30분 뒤: 신호 쪽이 -0.40%p — 아직 모른다 · 다른 종목의 40% 보다 나았다\n▶ 사는 쪽", said(rows))      # (0.7 − 1.1 − 0.8) ÷ 3
        self.assertIn("\n■ " + head + "  산 것 2번: 1분 +0.00 ↔ +0.10 · 5분 +0.20 ↔ -0.20 · 30분 -0.60 ↔ -0.40 · 1시간 -0.60 ↔ -1.00 · 4시간 -1.00 ↔ -3.00\n  안 산 신호 1번: 30분 -0.60 ↔ +0.20\n"
                      "  급등해서 거른 것 1번: 30분 -2.00 ↔ +0.00\n  산 것과 안 산 신호를 합쳐 1분 뒤: 신호 쪽이 -0.10%p — 아직 모른다 · 다른 종목의 40% 보다 나았다\n"
                      "  산 것과 안 산 신호를 합쳐 5분 뒤: 신호 쪽이 +0.40%p — 아직 모른다 · 다른 종목의 65% 보다 나았다\n  산 것과 안 산 신호를 합쳐 30분 뒤", op.report(rows, 0))
        self.assertEqual((op.VS_MAIN, op.VS_TELL, op.VS_LEAST), (30, (5, 30, 240), 3))
        self.assertNotIn("신호가 종목을 잘 고르나", said(rows[3:5]) + op.report(rows[3:5], 0))                # 견줄 종목이 둘뿐이던 것 · 앞 판의 줄
        only = said(rows[5:])
        self.assertIn("· 급등해서 거른 것 1번: 30분 -2.00 ↔ +0.00\n▶ 사는 쪽", only)                       # 거른 것뿐이면 으뜸은 말하지 않는다
        for n, d, want in ((40, 0.6, "신호가 잘 고른다"), (40, -0.6, "신호가 거꾸로 고른다"), (28, 0.6, "아직 모른다"), (40, 0.02, "아직 모른다")):
            text = said([self.row(i, 0.0, hours=12, vs={"30": [d + (0.05 if i // 2 % 2 else -0.05), 0.0, 50.0, 9]}) for i in range(n)])      # 하루에 둘씩, 날마다 ±0.05
            self.assertIn(" — %s · 다른 종목의 50%% 보다" % want, text, (n, d))

    def test_looking_every_second_in_the_morning_message(self):
        """탐지기(ob_probe)가 매매마다 적어 둔 quick 과 stops 를 읽는다. 급락 연구의 검증 구간인 것과 TELL_DAYS 앞의 것은 뺀다."""
        blind, now = (("KRW-DOS",), 1798070400, 1799884800), 1799884799.0
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(op.quick_lines(td, now, 0, blind), [])
            wide = lambda slow, fast, **more: dict({k: [9.0, slow, 8.0, fast] for k in op.STOPS}, **more)
            put = lambda t, d, m=M, **more: dict({"m": m, "t": t, "quick": {"net": 0.5 + d, "slow": 0.5, "sec": 9.0, "why": "turn"}}, **more)
            ob.append_lines(os.path.join(td, "probe.jsonl"), [put(now - 100, 0.3), put(now - 90000, 0.1), put(now - 200, 9.0, quick=None), {"m": M, "t": now, "failed": "rejected"},
                                                              put(1799000000.0, 9.0, "KRW-DOS", stops=wide(9.0, 9.0)), put(5.0, 9.0)])
            with open(os.path.join(td, "probe.jsonl"), "a", encoding="utf-8") as f:
                f.write('{"m": "KRW')
            line = "▶ 들고 있는 것을 5초 대신 1초마다 봤으면 한 번에 +0.200%p(±0.300) — 아직 모른다 (2번)"
            self.assertEqual(op.quick_lines(td, now, 1000.0, blind), [line])
            self.assertIn("(3번)", op.quick_lines(td, now, 0, blind)[0])
            self.assertEqual(op.quick_lines(td, now + 1, 1000.0, blind)[1][:30], "· 손절 폭마다 한 번 평균, 5초 → 1초(산 것 1번)"[:30])      # 1/14 이 되면 검증 구간의 것도 센다
            rec = mock.Mock(probe=td, dir=td, blind=blind, early=(None, None, None))
            self.assertEqual(op.Recorder.day_text(rec, now), "\n" + line)                                  # 끝난 기록이 없어도 이것은 적는다
            ob.append_lines(os.path.join(td, "probe.jsonl"), ["", put(now - 50, 0.2, stops=wide(-1.0, -0.8, s07=[3.0, -0.9, None, -0.5])), put(now - 40, 0.2, quick=None, stops=wide(-2.0, -1.5)),
                                                              put(now - 30, 0.2, stops={k: v for k, v in wide(5.0, 5.0).items() if k != "stage"})])      # 한 폭이라도 없으면 뺀다: 같은 매매들로 견준다
            self.assertEqual(op.quick_lines(td, now, 1000.0, blind)[1], "· 손절 폭마다 한 번 평균, 5초 → 1초(산 것 2번): −2%(12/28 까지) -1.50 → -1.15 · −1.5% -1.50 → -1.15 · −1.2% -1.50 → -1.15 · "
                             "−1%(지금) -1.50 → -1.15 · −0.8% -1.50 → -1.15 · −0.7% -1.45 → -1.00 · 단계별 -1.50 → -1.15 · −1% + 본전 지키기 -1.50 → -1.15")
            ob.append_lines(os.path.join(td, "whatif.jsonl"), [dict(r, t=now - 86400 + i) for i, r in enumerate(self.some()[:2])])
            self.assertIn("(12/28 부터)\n▶ 들고 있는 것을 5초 대신", op.Recorder.day_text(rec, now))

    def test_the_lines_about_the_cause_are_carried_over(self):
        """탐지기가 09:00 앞에 적어 둔 줄(ob_cause.py)을 그대로 붙인다. 적은 적이 없으면 아무 말도 없고, 오늘 것이 아니거나 읽을 수 없으면 그렇다고 한 줄."""
        now, none = 1799971200.0 + 3, ["▶ 떨어진 까닭까지 보고 손절하면: 탐지기가 오늘 것을 적지 못했다"]
        with tempfile.TemporaryDirectory() as td:
            path, rec = os.path.join(td, "cause.txt"), mock.Mock(probe=td, dir=td, blind=((), 0, 0), early=(None, None, None))
            self.assertEqual((op.cause_lines(td, now), op.Recorder.day_text(rec, now)), ([], ""))
            for x, want in (({"day": 20833, "lines": ["▶ 하나", "· 둘"]}, ["▶ 하나", "· 둘"]), ({"day": 20833, "lines": []}, []), ({"day": 20832, "lines": ["▶ 하나"]}, none), ({"lines": ["▶ 하나"]}, none), ([], none), ("", none)):
                ob.save_json(path, x)
                self.assertEqual((op.cause_lines(td, now), op.Recorder.day_text(rec, now)), (want, "".join("\n" + line for line in want)), x)
            with open(path, "w", encoding="utf-8") as f:
                f.write('{"day": 208')
            self.assertEqual(op.cause_lines(td, now), none)

    def one_file(self, td):
        """사서 4시간 내내 −0.6% 에 머문 것 하나의 파일."""
        os.makedirs(os.path.join(td, "raw", "20270117"))
        tr = op.Trace(head(t=1800147600.0))
        lines = [{"head": tr.head}, {"cuts": CUTS}] + [x for k in range(1, 721) for x in (([{"v": [20 * k, 0, 1, 5, 0.15, 0, 0, 0], "mk": None}] if k % 3 == 0 else []) + [
            [20 * k, 99.4, 99.5, 1, 1, 1, 1, 0, None]])] + [{"sell": {"t": 1800147600.0 + 14400, "why": "time", "bb": 99.4, "funds": 5964.0, "fee": 3.0, "pnl_krw": -42.0, "closed": True}}]
        with gzip.open(os.path.join(td, "raw", "20270117", "b1.jsonl.gz"), "wt", encoding="utf-8") as f:
            f.write("".join(json.dumps(x) + "\n" for x in lines))

    def test_it_runs_on_a_windows_pc(self):
        """내려받은 기록은 윈도우 PC 에서 다시 센다. 거기에는 fcntl 이 없고, 표를 파일이나 다른 프로그램으로 받으면 글자표가 cp949 다. 두 파일만 옮겨도 된다."""
        windows = "\n".join(("import runpy, sys", "class No(object):", "    def find_spec(self, name, path=None, target=None):", "        if name == 'fcntl': raise ModuleNotFoundError(name)",
                             "sys.meta_path.insert(0, No())", "sys.modules.pop('fcntl', None)", "sys.argv = sys.argv[1:]", "runpy.run_path(sys.argv[0], run_name='__main__')"))
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as code:
            self.one_file(td)
            for name in ("ob_paths.py", "ob_pilot.py"):
                shutil.copy(os.path.join(HERE, "..", "scalp", "pilot", name), code)
            got = subprocess.run([sys.executable, "-c", windows, os.path.join(code, "ob_paths.py"), "--dir", td, "--replay"], capture_output=True, timeout=100,
                                 env=dict(os.environ, PYTHONIOENCODING="cp949"))
            self.assertEqual((got.returncode, got.stderr), (0, b""))
            text = got.stdout.decode("utf-8")
            self.assertIn("■ 손절 폭마다: 산 것과 안 산 신호 1번을", text)
            self.assertIn("  −2%(12/28 까지): 모두 -42원", text)

    def test_other_ways_can_be_tried_later_from_the_files(self):
        with tempfile.TemporaryDirectory() as td:
            self.one_file(td)

            def run(*args):
                with contextlib.redirect_stdout(io.StringIO()) as buf:
                    rc = op.main(["--dir", td] + list(args))
                return rc, buf.getvalue()
            self.assertEqual(run(), (0, "[파는 법 견주기] 끝난 것 0 (산 것 0 · 사지 못한 신호 0)\n"))         # whatif.jsonl 이 없다
            rc, text = run("--rule", "gauge=2,stop=0.03", "--rule", "stop=0.004")
            self.assertEqual(rc, 0)
            self.assertIn("같은 것: 손절 −2%(12/28 까지) 1/1 · ", text)
            self.assertIn("  gauge=2,stop=0.03: 평균 -0.699%", text)
            self.assertIn("  stop=0.004: 평균 -0.699%", text)
            self.assertIn("끝난 것 1", run("--replay")[1])
            tr = op.load(os.path.join(td, "raw", "20270117", "b1.jsonl.gz"), {"a": op.parse_rule("gauge=2"), "b": op.parse_rule("stop=0.004")})
            self.assertEqual({k: v[:2] for k, v in tr.out.items()}, {"a": [240, "weak"], "b": [20, "stop"]})
            self.assertEqual(op.parse_rule("wait=120")[1], {"wait": 120.0, "fast": 1.0})                     # 적지 않으면 급히 빠져도 기다린다
            self.assertIn("  fail=1,wait=60,fast=0.006,arm=0.005: 평균 -0.699%", run("--rule", "fail=1,wait=60,fast=0.006,arm=0.005")[1])
            self.assertEqual({k for _name, more in op.RULES.values() for k in more} - set(op.BASE) - set(op.MORE), set())      # 적는 법에 쓰는 이름은 모두 --rule 로도 적을 수 있다
            for k in op.FALL:                                                                               # 손실 쪽의 꺾임도 숫자를 바꿔 가며 다시 돌려 볼 수 있다
                self.assertEqual(op.parse_rule(",".join("%s=%r" % x for x in op.RULES[k][1].items()))[1], op.RULES[k][1])
            for bad in ("guage=2", "hold_sec=20000", "stop=x", "fail=1", "fast=0.006", "deep=1"):
                self.assertEqual(run("--rule", bad)[0], 2)


class Apart(unittest.TestCase):
    def test_it_cannot_order_and_is_not_asked_anything(self):
        """주문할 길이 없고, 파는 쪽(ob_live)은 이 파일을 모른다."""
        with open(op.__file__, encoding="utf-8") as f:
            src = f.read()
        for bad in ("h3_executor", "make_trader", "LiveTrader", "ACCESS_KEY", ".place(", "urlopen", "http_json"):
            self.assertNotIn(bad, src)
        with open(ol.__file__, encoding="utf-8") as f:
            self.assertNotIn("ob_paths", f.read())
        with open(ob.__file__, encoding="utf-8") as f:
            src = f.read()
        self.assertEqual((src.count("paths.step("), src.count("paths.day_text("), src.count("paths.close()"), src.count("ob_paths.Recorder(")), (1, 1, 1, 1))
        self.assertLess(src.index("trader.step("), src.index("paths.step("))

    def test_the_rule_in_use_is_the_one_compared_against(self):
        """견주는 기준(now)은 12/28 밤까지 쓰던 손절 −2% 그대로이고, 이름에 '(지금)' 이 붙은 것이 실제로 쓰는 −1% 다(켜는 값과 같은지는 tests/test_start_live.py). 설정에 따로 적혀 있지 않은 것은 DEFAULTS 와 같아야 한다."""
        self.assertEqual((op.BASE["stop"], [k for k, (name, _m) in op.RULES.items() if "(지금)" in name], [k for k, name in op.STOPS.items() if "(지금)" in name], op.RULES["s10"][1]), (0.02, ["s10"], ["s10"], {"stop": 0.01}))
        self.assertEqual({k: ob.DEFAULTS[k] for k in ("fade_min", "fade_gap")}, {k: op.BASE[k] for k in ("fade_min", "fade_gap")})
        self.assertEqual((op.RULES["now"][1], op.MAIN, op.RULES[op.MAIN][1]), ({}, "g8", {"gauge": 8}))
        self.assertTrue(all(dict(op.BASE, **more)["hold_sec"] <= op.PATH_SEC for _n, more in op.RULES.values()))


if __name__ == "__main__":
    unittest.main()
