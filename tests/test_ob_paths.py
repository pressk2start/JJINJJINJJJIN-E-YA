# -*- coding: utf-8 -*-
"""ob_paths(산 뒤 4시간의 기록) 검사 — 견준 결과가 따로 쓴 셈과 같은가, 적어 둔 파일만으로 같은 결과가 다시 나오는가, 다시 띄워도 이어지는가,
산 것과 사지 못한 신호를 빠짐없이 따라가는가, 사고파는 데 아무 영향이 없는가, 표와 아침 글의 수가 맞는가."""
import contextlib
import datetime
import gzip
import io
import itertools
import json
import os
import random
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "pilot"))
sys.path.insert(0, HERE)
import ob_live as ol  # noqa: E402
import ob_paths as op  # noqa: E402
import ob_pilot as ob  # noqa: E402
import test_ob_live as tl  # noqa: E402

M = "KRW-AAA"
CUTS = [0.4, 0.9, 1.0]


def head(**more):
    return dict({"id": "b1", "kind": "buy", "m": M, "t": 1000.0, "from": 0.0, "entry": 100.0, "paid": 100.0 * 1.0005, "bb": 99.9, "ba": 100.0, "ver": "v", "sig": None,
                 "t_on": None, "x": None, "at": {"mk": [None, 0.0, -0.1, 40.0]}}, **more)


def bends(ticks, entry, more):
    """꺾임을 보는 눈(Eye)을 따로 쓴 셈: 읽은 것 전체를 놓고, 꼭대기 밑에 잇따라 머문 토막마다 본다 → 읽을 때마다 꺾여 있나. 20초 넘게 못 읽은 사이는 이어진 것이 아니다."""
    px, fail = [bb for _sec, bb in ticks], "fail" in more
    cut = [i > 0 and ticks[i][0] - ticks[i - 1][0] > 20 for i in range(len(px))]
    peak = list(itertools.accumulate([sorted(px[i - 2:i + 1])[1] if i > 1 and not (cut[i] or cut[i - 1]) else 0 for i in range(len(px))] if fail else px, max))
    down = [100 * (1 - bb / top) if top else 0 for bb, top in zip(px, peak)]
    two = [top - bb >= 2 * (1 if bb >= 100 else 0.1 if bb >= 10 else 0.01) - 1e-7 for bb, top in zip(px, peak)]
    out, i = [False] * len(px), 0
    while i < len(px):
        j = i
        while j < len(px) and (px[j] < peak[j] if fail else down[j] >= 0.3 - 1e-7):
            j += 1                                                                                         # [i, j) = 잇따라 밑에 있던 토막
        s = next((k for k in range(i, j) if not fail or (peak[k] >= entry * 1.005 - 1e-7 and down[k] >= 0.3 - 1e-7 and two[k])), j)
        for k in range(s, j):
            late = ticks[k][0] - ticks[max([s] + [c for c in range(s + 1, k + 1) if cut[c]])][0] >= 60
            back = fail and not late and any(px[b] > min(px[s:b]) for b in range(s + 1, k)) and px[k] < min(px[s:k])      # 올라왔다가 그 저점 밑으로
            out[k] = late or back or (down[k] >= 0.6 - 1e-7 and (two[k] or not fail))
        i = max(j, i + 1)
    return out


def by_hand(name, more, entry, ticks, minutes, t_on, restarts=()):
    """파는 법 하나를 처음부터 끝까지 따로 쓴 셈(퍼센트로). ticks = [(초, 매수 1호가)], minutes = [(초, 신호, 점수)] → (초, 까닭, 값) 또는 None."""
    stop, base, gap = more.get("stop", 0.02) * 100, more.get("fade_min", 0.002) * 100, more.get("fade_gap", 0.003) * 100
    top = when = gauge = low = 0
    least = [min(bb for _sec, bb in ticks[:n]) if n else 1e18 for n in range(len(ticks))] if "gone" in more else None      # 그 읽기 앞까지의 가장 낮은 값
    todo, cold, bent = list(minutes), sorted(restarts), bends(ticks, entry, more) if "wait" in more else None
    for n, (sec, bb) in enumerate(ticks):
        while cold and cold[0] <= sec:
            cold.pop(0)
            t_on = None
        while todo and todo[0][0] <= sec:
            at, on, score = todo.pop(0)
            t_on = at if on else None
            if score is not None:
                gauge = 0 if score > CUTS[1] else max(0, gauge + min(1, (CUTS[0] - score) / (CUTS[1] - CUTS[0])))
                low = low + 1 if score <= CUTS[0] else 0
        if bb > top:
            top, when = bb, sec
        up, down = 100 * (bb / entry - 1), 100 * (1 - bb / top)
        strong = t_on is not None and sec - t_on <= 300 and name != "any"
        fell = down >= gap - 1e-7 if bent is None else bent[n]
        if name == "hold":
            why = "time" if sec >= 14400 else None
        elif name == "old" and up >= 2 - 1e-7:
            why = "target"
        elif up <= -stop + 1e-7:
            why = "stop"
        elif sec >= 14400:
            why = "time"
        elif up >= base - 1e-7:
            why = "turn" if name != "old" and not strong and (fell or (sec - when >= 600 and up >= base + gap - 1e-7)) else None
        elif "arm" in more and fell and not strong and 100 * (top / entry - 1) >= 0.5 - 1e-7:
            why = "turn"
        else:
            why = "weak" if (gauge >= more.get("gauge", 1e9) or low >= more.get("bad", 1e9) or (low and "soft" in more and up <= -1 + 1e-7)
                             or ("never" in more and not strong and 100 * (top / entry - 1) < 0.1 - 1e-7 and up <= -1 + 1e-7)
                             or ("gone" in more and not strong and sec >= 180 and bb < least[n] and up <= -0.7 + 1e-7)) else None
        if why:
            return sec, why, bb
    return None


class Rules(unittest.TestCase):
    """파는 법마다 언제 얼마에 팔렸을지."""

    def walk(self, prices, scores, step=20, **more):
        """prices(분) · scores(분 → 점수, None = 못 냄)로 4시간. 신호가 켜졌나 = 점수가 위 경계를 넘었나."""
        tr = op.Trace(head(**dict({"t": max(op.NEW.values())}, **more)))
        tr.add({"cuts": CUTS})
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
        r, seen = random.Random(7), {}
        for n in range(150):
            entry, digits = r.choice(((100.0, (1, 2, 6)), (8.0, (2, 3, 6))))                               # 한 칸이 1% 인 값과 0.125% 인 값
            px, state, often = entry, 0.0, r.random() < 0.4
            vol, ticks, minutes, restarts = r.choice((0.03, 0.08, 0.2)), [], [], []
            tr = op.Trace(head(t=max(op.NEW.values()), entry=entry, paid=entry * 1.0005, t_on=r.choice((None, 0.0, -40.0))))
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
        self.assertEqual({k: v for k, v in seen.items() if k in ("now", "old", "hold", "g8", "f1", "never", "gone")},
                         {"now": {"turn", "stop", "time"}, "old": {"target", "stop", "time"}, "hold": {"time"}, "g8": {"turn", "stop", "time", "weak"},
                          "f1": {"turn", "stop", "time"}, "never": {"turn", "stop", "time", "weak"}, "gone": {"turn", "stop", "time", "weak"}})
        self.assertIn("turn", seen["low"])
        self.assertEqual({k: seen[k] for k in op.BEND}, {k: {"turn", "stop", "time"} for k in op.BEND})

    def test_how_a_turn_is_seen(self):
        """5초마다 읽은 매수 1호가 → 몇 번째 읽기에 얼마에 파나. 산 값 1000(한 칸 1원): +0.2% = 1002, +0.5% = 1005. 끝 값이 그대로 이어진다."""
        def go(path, entry=1000.0, scores=lambda k: 0.6):
            at = lambda n: path[min(n, len(path)) - 1]
            out = self.walk(lambda m: at(round(m * 12)), scores, step=5, entry=entry, paid=entry * 1.0005).out
            return {k: (round(out[k][0] / 5), at(round(out[k][0] / 5))) if out[k][1] == "turn" else out[k][1] for k in ("now",) + op.BEND}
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
        self.assertEqual(go([1004.0] * 3 + [1000.0]), dict.fromkeys(("now",) + op.BEND, "time"))           # +0.5% 에 못 갔다
        self.assertEqual(go([33.8] * 3 + [33.6], 33.6)["turn0"], (16, 33.6))                               # 꼭 두 칸(33.8 − 0.2 = 33.599…)
        self.assertEqual(go([302.0] * 3 + [301.0], 300.0), {"now": (4, 301), "h60": (16, 301), "turn": "time", "turn0": "time", "arm": (4, 301)})   # 한 칸(0.33%)뿐이다
        self.assertEqual(go([1003.0] * 12 + top + [1002.0], scores=lambda k: 0.95 if k <= 3 else 0.6), dict.fromkeys(("now",) + op.BEND, (48, 1002)))   # 사는 신호가 꺼질 때까지 둔다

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

    def test_the_later_ones_count_only_what_was_bought_later(self):
        """12/27 낮에 판 것을 보고 나온 생각이라 그날 산 것으로는 세지 않는다. 나중에 raw 를 다시 돌려도 같고, 손으로 적어 준 것(--rule)은 모두 센다."""
        self.assertEqual(op.SINCE, datetime.datetime(2026, 12, 27, 15, tzinfo=datetime.timezone.utc).timestamp())    # 12/28 00:00 KST
        eye = {"wait": 60, "fast": 0.006}
        self.assertEqual({k: op.RULES[k][1] for k in op.NEW}, {"f1": {"fade_min": 0.001}, "low": {"fade_min": -0.02}, "never": {"never": 0.01}, "gone": {"gone": 0.007},
                                                               "h60": eye, "turn": dict(eye, fail=1), "turn0": dict(eye, fail=1, arm=0.005), "arm": {"arm": 0.005}})
        flat = lambda t: set(op.RULES) - set(self.walk(lambda m: 99.0, lambda k: 0.6, t=t).out)
        self.assertEqual([flat(op.SINCE - 1), flat(op.SINCE), flat(op.SINCE + 7199), flat(op.SINCE + 7200)], [set(op.NEW), {"gone"}, {"gone"}, set()])      # gone 은 같은 날 02시부터(HOLO 를 보고 나온 것)
        self.assertEqual(set(op.Trace(head(), {"now": op.RULES["now"], "never=0.01": op.parse_rule("never=0.01"), "never": op.RULES["never"], "gone=0.01": op.parse_rule("gone=0.01")}).rules), {"now", "never=0.01", "gone=0.01"})

    def test_how_far_it_went_and_what_came_after(self):
        path = lambda m: 100.0 - 0.1 * m if m <= 12 else 98.8 + 0.1 * (m - 12) if m <= 32 else 100.8       # 12분에 −1.2%, 32분에 +0.8%
        row = self.walk(path, lambda k: 0.6).row()
        self.assertEqual((row["worst"], row["best"], row["hole"], row["n"]), ([720, -1.2], [1920, 0.8], 20.0, 720))
        self.assertEqual(sorted(row["lv"]), ["-0.5", "-1", "0.5"])
        self.assertEqual((row["lv"]["-1"], row["lv"]["0.5"]), ([600, 0.8], [1740, 0.5]))                   # −1% 까지 갔다가 그 뒤 +0.8% 까지 돌아왔다
        self.assertEqual((row["marks"]["5"], row["marks"]["240"]), (round(100 * (99.5 * 0.9995 / 100.05 - 1), 4), round(100 * (100.8 * 0.9995 / 100.05 - 1), 4)))
        self.assertEqual(sorted(map(int, row["marks"])), list(op.MARKS))
        self.assertEqual(row["soon"], {"1": [-0.0333, -0.1], "3": [-0.0333, -0.3], "5": [-0.0333, -0.5], "15": [-0.0333, -1.2], "30": [0.6, -1.2]})      # 첫 읽기(20초)가 −0.03%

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
                out[m] = {"units": [{"bid_price": bb, "ask_price": ba, "bid_size": b, "ask_size": a}] * 15, "trade_price": bb, "trade_ts": self.clock.t - 1,
                          "acc": 1000.0 * (self.clock.t - self.T0 + 90000), "value24": 5e9}
        return out

    def run_main(self, until, patches=(), **pilot):
        """T0 부터 센 until 분까지."""
        cfg = {"version": "t", "markets": {m: self.COIN for m in self.coins if m != "KRW-BTC"}, "pilot": dict({
            "poll_sec": 20, "order_krw": 6000, "max_open": 3, "target": 0.02, "stop": 0.02, "hold_sec": 14400, "fade_sec": 600, "blind_ok": True, "max_entries_per_day": 60}, **pilot)}
        with open(os.path.join(self.dir, "score.json"), "w", encoding="utf-8") as f:
            json.dump(cfg, f)
        make = lambda params, d, version="": (ol.LiveTrader(params, self.ex, d, ol.load_state(d), notify=lambda t: self.said.append(t) or True, bot_pids=lambda: [],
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
        self.assertEqual((ticks[-1][3:7], ticks[-1][7:]), ([15.0, 15.0, 5.0, 5.0], [20000, ticks[-1][1]]))  # 호가 합, 그사이 거래대금, 마지막 체결가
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
        self.ex.fail = "timeout_after"                                                                     # 주문은 들어갔는데 답을 못 받았다 → 다음 읽기에 안다
        self.run_main(275)
        (row,) = [r for r in self.rows() if r["kind"] == "buy"]
        self.assertEqual((row["t"], self.raw(row)[1][0]["head"]["from"]), (self.T0 + 1860, 20.0))
        self.assertEqual((row["real"]["why"], row["real"]["sec"]), (row["out"]["now"][1], row["out"]["now"][0]))
        self.assertEqual([r["kind"] for r in self.rows()].count("signal"), 1)                              # 모르는 동안에는 사지 못한 신호로도 따라간다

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

    # ---------------------------------------------------------------- 매매에는 아무 영향이 없다
    def test_trading_is_the_same_whether_it_works_or_breaks(self):
        def boom(*_a, **_k):
            raise RuntimeError("기록이 고장 났다")
        self.coin(M, self.UP, strong={31})
        self.coin("KRW-BBB", [(0, 50.0), (40, 50.0), (60, 48.0), (999, 48.0)], strong=set(range(31, 36)), size=1.8)
        seen = {}
        for name, broken in (("그대로", ()), ("켤 때", ("__init__",)), ("돌 때", ("step", "close", "day_text")), ("디스크", ("disk",))):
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
        for now, want in ((self.clock.t, ([M], 1)), (1799884799.0, ([M], 1)), (1799884800.0, ([M, "KRW-DOS"], 0))):
            rows, hidden = op.read_rows(os.path.join(self.dir, "paths"), now)
            self.assertEqual((sorted(r["m"] for r in rows), hidden), (sorted(want[0]), want[1]))
            rows, hidden = op.read_rows(os.path.join(self.dir, "paths"), now, 0, op.TELL)                  # 아침 글이 읽는 꼴도 같다
            self.assertEqual((len(rows), hidden, set(rows[0]["out"])), (len(want[0]), want[1], set(op.TELL)))
        self.assertEqual(op.read_rows(os.path.join(self.dir, "paths"), 2e9, self.T0 + 1861), ([], 0))      # 60일보다 앞의 것은 세지 않는다

    def test_the_morning_message_says_what_other_ways_would_have_given(self):
        self.T0 = 1800230400.0 - 280 * 60                                                                  # 280분째에 날이 바뀐다(09:00 KST)
        self.clock.t = self.T0
        self.coin(M, self.UP, strong={31})
        self.run_main(282)
        (row,) = self.rows()
        (text,) = [x for x in self.said if "지난 하루" in x]
        self.assertIn("\n📒 산 것 1번을 다르게 팔았으면(한 번 평균)\n· 지금처럼: %+.2f%%\n· 힘이 다 빠지면: %+.2f%%\n· 손절 −1%%: %+.2f%%\n· 4시간 그냥 들고: %+.2f%%\n'힘이" % tuple(
            row["out"][k][2] for k in ("now", "g8", "s10", "hold")), text)
        less = lambda *ks: tuple(row["out"][k][2] - row["out"]["now"][2] for k in ks)
        self.assertIn("— 아직 모른다\n산 이유가 사라졌을 때 일찍 팔면 지금보다 한 번에(01/18 부터 1번, ± 는 우연으로도 나는 폭)\n· −1%% 이고 호가도 나쁘면: %+.3f%%p\n· 한 번도 본전에 못 간 것은 −1%% 에: %+.3f%%p\n"
                      "· 신호가 꺼졌고 −0.7%% 밑으로 더 내려가면: %+.3f%%p\n꺾임을" % less("soft", "never", "gone"), text)
        self.assertIn("\n꺾임을 달리 보면 지금보다 한 번에(01/18 부터 1번, ± 는 우연으로도 나는 폭)\n· 0.3%% 꺾인 채 1분 이어지면: %+.3f%%p\n· 반등에 실패하면: %+.3f%%p\n" % less("h60", "turn"), text)
        self.setUpAgain()
        self.run_main(282, patches=[mock.patch.object(op.Recorder, "day_text", mock.Mock(side_effect=KeyError("x")))])
        self.assertEqual(sum("지난 하루" in x for x in self.said), 1)                                       # 견주기가 탈 나도 아침 글은 간다


class Report(unittest.TestCase):
    """표와 글의 수."""

    def row(self, i, now, g8, kind="buy", hours=1, market=-0.1, **more):
        return dict({"id": "r%d" % i, "kind": kind, "m": M, "t": 1800000000.0 + i * hours * 3600, "at": {"mk": [None, 0, market, 50]}, "x": None, "raw": True, "hole": 20.0,
                     "out": {"now": [100.0, "turn", now], "g8": [90.0, "weak", g8]}, "real": {"sec": 100.0, "why": "turn", "net": now - 0.01}, "marks": {"5": -0.2}, "lv": {}}, **more)

    def test_the_error_counts_a_day_as_one(self):
        """같은 날 산 넷이 똑같이 움직였으면 넷이 아니라 하나로 본다."""
        ds, ts = [1.0, 1.0, -1.0, -1.0], [0.0, 86399.0, 86400.0, 90000.0]
        self.assertEqual(op.error(ds, ts), (0.0, (2 / 1.0 * (4.0 + 4.0)) ** 0.5 / 4, 2))
        self.assertEqual(op.error([1.0, 2.0], [0.0, 1.0]), (1.5, None, 1))

    def test_it_says_unknown_until_there_is_enough(self):
        up = lambda n, d, hours=24: [self.row(i, 0.0, d + (0.05 if i % 2 else -0.05), hours=hours) for i in range(n)]
        for rows, want in ((up(1, 0.3), "아직 모른다"), (up(29, 0.3), "아직 모른다"), (up(30, 0.3), "더 낫다"), (up(30, -0.3), "더 나쁘다"), (up(100, 0.01), "아직 모른다"),
                           (up(38, 0.3, 8), "아직 모른다"), (up(39, 0.3, 8), "더 낫다")):                    # 서른 번에 열나흘: 하루 셋씩이면 39번째가 14일째다
            self.assertTrue(op.verdict(op.compare(rows, "g8")).endswith("— " + want), (len(rows), want))
        self.assertAlmostEqual(op.compare(up(100, 0.01), "g8")[1], 0.05 * (100 / 99) ** 0.5 / 10)                # 차이 0.01 은 오차(0.005)의 두 배뿐이다
        self.assertEqual(op.verdict(op.compare(up(100, 0.013), "g8")), "+0.013%p(±0.015) — 아직 모른다")   # 날마다 들여다보므로 두 배 반으로는 모자라다
        self.assertEqual(op.verdict(op.compare(up(100, 0.016), "g8")), "+0.016%p(±0.015) — 더 낫다")

    def test_the_table(self):
        rows = [self.row(0, 0.5, 0.5), self.row(1, -2.0, -1.0, market=0.2), self.row(2, 0.1, 0.4, kind="signal", real=None, lv={"-1": [60, 0.3], "0.5": [90, -2]}),
                self.row(3, 0.2, 0.2, real=dict(sec=300.0, why="turn", net=0.1))]
        text = op.report(rows, 2)
        for want in ("끝난 것 4 (산 것 3 · 사지 못한 신호 1) · 01/15 ~ 01/15", "검증 구간이라 1/14 까지 빼 둔 것 2", "같은 것 2/3 · 실제 평균 -0.473%",
                     "지금처럼: 평균 -0.433% · 이김 67% · 이길 때 +0.35% · 질 때 -2.00%(가장 나쁜 것 -2.00%)\n",
                     "힘이 다 빠지면(8): 평균 -0.100% · 이김 67% · 이길 때 +0.35% · 질 때 -1.00%(가장 나쁜 것 -1.00%) · 지금보다 +0.333%p\n",
                     "■ 사지 못한 신호까지 4", "모두 4: +0.325%p", "산 때 시장이 내리고 있던 것 3: +0.100%p", "산 때 시장이 오르고 있던 것 1: +1.000%p — 아직 모른다",
                     "앞 절반 2: +0.500%p", "뒤 절반 2: +0.150%p", "+0.5% 25%", "-1% 까지 내려간 것 1(25%) — 그 뒤 +0.2% 위로 돌아온 것 100%", "5분 -0.20%"):
            self.assertIn(want, text)
        late = [rows[0], dict(rows[1], out=dict(rows[1]["out"], never=[50.0, "weak", -1.1]))]                # 뒤에 더한 법은 그것이 있는 것끼리만 댄다
        self.assertIn("  한 번도 본전에 못 간 것은 −1% 에(1번만): 평균 -1.100% · 이김 0% · 이길 때 - · 질 때 -1.10%(가장 나쁜 것 -1.10%) · 지금보다 +0.900%p", op.report(late, 0))
        bent = [self.row(0, 0.5, 0.5, far={"now": [-0.3, 1.0]}), self.row(1, -2.0, -1.0, far={"now": [-2.5, 0.2]}), self.row(2, -1.0, -1.0)]            # 12/27 까지 적은 줄에는 far 가 없다
        self.assertIn("질 때 -1.50%(가장 나쁜 것 -2.00%) · 꼭대기에서 1.40% 내려와 팔고 그 뒤 4시간까지 +0.60% 더 갔다\n", op.report(bent, 0))
        self.assertNotIn("번만", text)
        self.assertEqual(op.report([], 0), "[파는 법 견주기] 끝난 것 0 (산 것 0 · 사지 못한 신호 0)")
        other = self.row(4, 0.5, 0.5, x={"fade_sec": 0}, real={"sec": 9.0, "why": "target", "net": 1.7})
        self.assertIn("같은 것 1/1 · 실제 평균 +0.490%", op.report([rows[0], other], 0))                     # 다른 법으로 판 때의 것은 '지금처럼' 과 대지 않는다
        self.assertNotIn("■ 사지 못한 신호까지", op.report(rows[:2], 0))                                     # 산 것뿐이면 같은 표를 두 번 적지 않는다
        self.assertEqual((op.tell([]), op.tell([], 3)), ("", ""))
        self.assertEqual(op.tell(rows, 2), "\n📒 산 것 3번을 다르게 팔았으면(한 번 평균) — 1/14 까지 빼 둔 것 2\n· 지금처럼: -0.43%\n· 힘이 다 빠지면: -0.10%\n"
                         "사지 못한 신호까지 4번으로 보면 '힘이 다 빠지면' 이 '지금처럼' 보다 +0.325%p — 아직 모른다")
        self.assertTrue(op.tell([rows[2]]).startswith("\n📒 사지 못한 신호까지 1번으로 보면 '힘이 다 빠지면' 이"))
        self.assertIn("\n'힘이 다 빠지면' 이 '지금처럼' 보다 +0.500%p", op.tell(rows[:2]))
        self.assertNotIn("지금보다 한 번에", op.tell(rows, 2))
        # 뒤에 더한 법들: 그 묶음이 다 있는 것끼리, 같은 것의 차이로만. 하루 앞에 산 둘(이 법들이 없다)은 뺀다
        bend = lambda r, x: dict(h60=[9.0, "turn", net(r) + x], turn=[9.0, "turn", net(r)], turn0=[9.0, "turn", net(r) - 0.2], arm=[9.0, "turn", net(r) + 1.0])
        net, day = op.net, 86400
        more = [dict(r, t=r["t"] + d * day, out=dict(r["out"], **bend(r, 0.1 * d * d))) for d, r in ((1, rows[2]), (2, rows[3]))]
        self.assertTrue(op.tell(rows[:2] + more).endswith("\n꺾임을 달리 보면 지금보다 한 번에(01/16 부터 2번, ± 는 우연으로도 나는 폭)\n· 0.3% 꺾인 채 1분 이어지면: +0.250%p(±0.450)\n· 반등에 실패하면: +0.000%p(±0.000)\n"
                                                          "· 반등에 실패하면(산 값 밑에서도): -0.200%p(±0.000)\n· +0.5% 를 넘었던 것은 산 값 밑에서도 꺾이면: +1.000%p(±0.000)"), op.tell(rows[:2] + more))
        self.assertNotIn("일찍 팔면", op.tell(rows[:2] + more))
        soon = lambda r, x: dict(soft=[9.0, "weak", net(r) + 0.3], never=[9.0, "weak", net(r) - 0.1], **({} if x is None else {"gone": [9.0, "weak", net(r) + x]}))
        more = [dict(r, out=dict(r["out"], **soon(r, x))) for r, x in zip(more, (None, 0.5))]              # 앞의 것은 00시 ~ 02시에 산 것이라 gone 이 없다
        self.assertIn("\n산 이유가 사라졌을 때 일찍 팔면 지금보다 한 번에(01/17 부터 1번, ± 는 우연으로도 나는 폭)\n· −1% 이고 호가도 나쁘면: +0.300%p\n· 한 번도 본전에 못 간 것은 −1% 에: -0.100%p\n"
                      "· 신호가 꺼졌고 −0.7% 밑으로 더 내려가면: +0.500%p\n꺾임을 달리 보면 지금보다 한 번에(01/16 부터 2번", op.tell(rows[:2] + more))

    def test_how_many_came_back_after_going_down_one_percent(self):
        """사용자가 거듭 묻는 것: −1% 에 자르면 살릴 것을 얼마나 자르나. 들고 있는 동안 −1% 까지 간 것 가운데 이익으로 끝난 것을 센다."""
        deep = lambda sec, back=0.3: {"-1": [sec, back]}
        rows = [self.row(0, 0.5, 0.0, lv=deep(60)), self.row(1, -2.1, 0.0, lv=deep(100.0)), self.row(2, -0.4, 0.0, lv=deep(20)),
                self.row(3, 0.7, 0.0, lv=deep(100.02)),                                                    # 판(100초) 뒤에야 내려갔다
                self.row(4, 0.9, 0.0, lv={"0.5": [10, 0.1]}), self.row(5, 0.9, 0.0, kind="signal", real=None, lv=deep(60))]      # 산 것만 센다
        self.assertIn("· 4시간 그냥 들고: +0.00%\n· −1% 까지 내려간 3번 가운데 돌아와 이익으로 끝난 것 1번\n사지 못한 신호까지", op.tell([dict(r, out=dict(r["out"], s10=[1.0, "stop", -1.2], hold=[1.0, "time", 0.0])) for r in rows]))
        self.assertNotIn("까지 내려간", op.tell(rows[3:]))
        self.assertEqual([op.dipped(r) for r in rows], [True, True, True, False, False, True])
        self.assertIs(op.dipped(dict(rows[0], out={})), False)

    def test_signals_after_a_surge_are_counted_apart(self):
        """거른 것은 파는 법 견주기에 들지 않고, 급등한 뒤의 신호를 보는 자리에만 나온다. 표시(late)가 없던 때의 줄은 사는 쪽 견주기에 넣지 않는다."""
        down, up = {"-1": [60, -0.5]}, {"-1": [90, -0.5], "0.5": [60, -2]}
        at = lambda surge, chg60, on, place: {"mk": [None, 0, 0.1, 50], "surge": surge, "chg60": chg60, "on": on, "place": place}
        rows = [self.row(0, 0.5, 0.9, late="surge", lv=up, at=at(3.0, 2.0, 0, 0.9), bb=100.0, ba=100.2),
                self.row(1, -2.1, -1.0, late="", lv=down, at=at(2.9, 1.9, 58, 0.5), bb=100.0, ba=100.1),
                self.row(2, 0.3, 0.3, late="", kind="signal", real=None, at=at(0.0, -3.0, 0, 0.1), bb=100.0, ba=100.1),
                self.row(3, 0.1, 0.1),
                self.row(4, -2.3, 5.0, late="after", kind="signal", real=None, lv=down, skip=1, at=at(2.0, 4.0, 0, 1.0), bb=100.0, ba=100.1)]
        text = op.report(rows, 0)
        for want in ("끝난 것 4 (산 것 3 · 사지 못한 신호 1) · 01/15 ~ 01/15 · 따로: 급등한 뒤라 거른 신호 1\n", "모두 4: +0.375%p",
                     "떨어진 것 = 30분 안에, +0.5% 에 못 가 보고 −1% 로) — 으뜸은 첫 줄, 나머지는 참고\n"
                     "  급등한 뒤의 신호 2(거른 것 1): 평균 -0.900% · 이김 50% · 떨어진 것 50%\n"
                     "  그 밖의 신호 2: 평균 -0.900% · 이김 50% · 떨어진 것 50%\n    → 앞의 것이 평균 +0.000%p — 아직 모른다 · 떨어진 비율 +0%p — 아직 모른다\n"
                     "  그 가운데 아직 3% 넘게 위인 것 1: 평균 +0.500% · 이김 100% · 떨어진 것 0%\n  그 밖의 신호 2: 평균 -0.900%",
                     "    → 앞의 것이 평균 +1.400%p — 아직 모른다 · 떨어진 비율 -50%p — 아직 모른다\n"
                     "  그 가운데 내려왔지만 신호가 그때 그대로인 것 1(거른 것 1): 평균 -2.300% · 이김 0% · 떨어진 것 100%\n  그 밖의 신호 2: 평균 -0.900%",
                     "  한 시간 전보다 2% 넘게 오른 때 1: 평균 +0.500% · 이김 100% · 떨어진 것 0%\n  그 밖의 때 2: 평균 -0.900%",
                     "  호가 차이가 0.15% 넘을 때 1: 평균 +0.500% · 이김 100% · 떨어진 것 0%\n  0.15% 안일 때 2: 평균 -0.900%",
                     "  신호가 앞 1분에도 켜져 있었을 때 1: 평균 -2.100%", "  막 켜졌을 때 2: 평균 +0.400%", "  직전 4시간의 위쪽 절반에서 2: 평균 -0.800%", "  아래쪽 절반에서 1: 평균 +0.300%"):
            self.assertIn(want, text)
        self.assertEqual(text.count("(거른 것 "), 2)                                                        # 급등을 보지 않는 갈래에는 거른 것을 넣지 않는다
        self.assertNotIn("살 때의 모습으로", op.report([rows[3]], 0))
        self.assertNotIn("살 때의 모습으로", op.report(rows, 0, {"g8": op.RULES["g8"]}))                     # '지금처럼' 을 돌리지 않았으면 댈 것이 없다
        self.assertEqual(op.report([rows[4]], 0), "[파는 법 견주기] 끝난 것 0 (산 것 0 · 사지 못한 신호 0) · 따로: 급등한 뒤라 거른 신호 1")
        self.assertTrue(op.tell(rows).endswith("아직 모른다\n급등한 뒤의 신호 2번(안 산 것 1, 샀으면): 한 번 평균 -0.90% · 30분 안에 −1% 로 떨어진 것 50%\n"
                                               "· 그 밖의 신호 2번: -0.90% · 50% → 평균은 아직 모른다 · 떨어질 확률은 아직 모른다"))
        self.assertTrue(op.tell(rows[:1] + rows[3:4]).endswith("아직 모른다\n급등한 뒤의 신호 1번: 한 번 평균 +0.50% · 30분 안에 −1% 로 떨어진 것 0%"))      # 댈 것이 없다(표시가 없는 것은 세지 않는다)
        self.assertNotIn("급등", op.tell(rows[1:4]))
        self.assertEqual(op.tell([rows[4]]), "\n📒 급등한 뒤의 신호 1번(안 산 것 1, 샀으면): 한 번 평균 -2.30% · 30분 안에 −1% 로 떨어진 것 100%")
        with tempfile.TemporaryDirectory() as td:
            ob.append_lines(os.path.join(td, "whatif.jsonl"), rows)
            self.assertEqual(op.tell(*op.read_rows(td, 2e9, 0, op.TELL + op.SOONER + op.BEND)), op.tell(rows))      # 아침 글이 읽는 가벼운 꼴로도 같다

    def test_a_longer_memory_is_counted_among_the_others(self):
        """급등을 네 시간 기억했으면 더 걸렀을 것: 지금은 산 것(그 밖의 신호)이라, 그 가운데 몇이고 어땠는지만 따로 적는다."""
        rows = [self.row(0, -2.0, 0.0, late="surge", late4="surge", skip=1, kind="signal", real=None), self.row(1, -2.2, 0.0, late="", late4="surge", lv={"-1": [60, 0.1]}),
                self.row(2, -1.0, 0.0, late="", late4="after", kind="signal", real=None), self.row(3, 0.4, 0.0, late="", late4=""), self.row(4, 0.6, 0.0, late=""),      # 네 시간으로 재지 않던 때의 것
                self.row(5, 3.0, 0.0, late="after", late4="after")]                                        # 거르지 않던 때 산 급등한 것: 한 시간 것에만 센다
        said = op.tell(rows)
        self.assertTrue(said.endswith("\n· 그 밖의 신호 4번: -0.55% · 25% → 평균은 아직 모른다 · 떨어질 확률은 아직 모른다\n· 그 가운데 급등을 4시간 기억했으면 걸렀을 것 2번: -1.60% · 50%"), said)
        self.assertNotIn("4시간 기억", op.tell(rows[:1] + rows[3:]))
        text = op.report(rows, 0)
        self.assertIn("  네 시간까지 기억하면 더 걸리는 것 2: 평균 -1.600% · 이김 0% · 떨어진 것 50%\n  급등이 없던 신호 1: 평균 +0.400% · 이김 100% · 떨어진 것 0%\n", text)
        self.assertIn("  그 밖의 신호 4: 평균 -0.550%", text)
        with tempfile.TemporaryDirectory() as td:
            ob.append_lines(os.path.join(td, "whatif.jsonl"), rows)
            self.assertEqual(op.tell(*op.read_rows(td, 2e9, 0, op.TELL + op.SOONER + op.BEND)), said)

    def many(self, n, x, wide=0.05, hours=12, **more):
        """hours 마다 하나씩 n 개. '지금처럼' 이 x ± wide 를 번갈아 낸다."""
        return [self.row(i, x + (wide if i % 2 else -wide), 0.0, hours=hours, **more) for i in range(n)]

    def test_two_groups_are_told_apart_only_when_it_is_clear(self):
        def said(a, b):
            return op.tell(sorted(a + b, key=lambda r: r["t"])).split("→ 평균은 ")[1].split(" · 떨어질 확률은 ")
        many, late, rest = self.many, dict(late="surge", skip=1), dict(late="")
        for n, a, want in ((40, -0.6, "급등한 뒤가 나쁘다"), (40, 0.6, "급등한 뒤가 낫다"), (40, -0.03, "아직 모른다"), (40, -0.036, "급등한 뒤가 나쁘다"), (28, -0.6, "아직 모른다"), (30, -0.6, "급등한 뒤가 나쁘다")):
            self.assertEqual(said(many(n, a, **late), many(n, 0.0, **rest)), [want, "아직 모른다"], (n, a))     # 하루 둘이 서로 지우므로 남는 폭은 3 × 0.05 × √(2 ÷ 40) = 0.034. 28번은 14일이지만 서른 번이 안 된다
        # 제3세션 12/27: 한쪽이 한 번(또는 며칠)뿐이면 아무리 달라도 말하지 않는다
        for a, b in ((many(1, -2.0, **late), many(60, 0.1, **rest)), (many(60, -2.0, **late), many(1, 0.1, **rest)), (many(40, -2.0, hours=6, **late), many(60, 0.1, **rest)),
                     (many(20, -2.0, hours=24, **late), many(60, 0.1, **rest))):
            self.assertEqual(said(a, b), ["아직 모른다"] * 2, (len(a), len(b)))
        a, b = many(20, -0.6, 0.0, 24), many(20, 0.0, 0.3, 24)
        mean, se, k, n = op.apart(a, b, op.net)
        self.assertEqual((round(mean, 9), k, n), (-0.6, 20, 20))
        self.assertAlmostEqual(se, (0.135 * 2 / 20) ** 0.5)                                                # 한쪽이 흔들리지 않아도, 둘을 섞은 흔들림(0.3² ÷ 2 + 0.3²)보다 작게는 보지 않는다
        self.assertAlmostEqual(op.apart(many(20, 0.0, 0.3, 24), b, op.net)[1], (0.09 * 2 / 20) ** 0.5)
        four = lambda f: [dict(self.row(i, f(i // 4), 0.0), t=1799971200.0 + 21600 * i) for i in range(80)]      # 하루에 넷씩 스무 날
        same, flat = four(lambda day: 1.0 if day % 2 else -1.0), four(lambda day: 0.0)                      # 같은 날 넷이 함께 오르내린다: 넷을 하나로 센다
        self.assertAlmostEqual(op.apart(same, flat, op.net)[1], (20 / 19 / 20) ** 0.5)
        self.assertEqual(op.apart(same, flat[:30], op.net)[2:], (8, 30))                                   # 날 수도 번 수도 적은 쪽의 것
        self.assertEqual((op.apart([], b, op.net), op.apart(a, [], op.net), op.apart(a[:1], b[:1], op.net)[1]), (None, None, None))

    def test_the_chance_of_falling_and_the_average_are_judged_separately(self):
        """제3세션 12/27: 처음부터 떨어진 비율이 거른 쪽 0% · 그 밖 100% 인데 평균만 보고 '거르기를 잘했다' 고 했다."""
        many, down = self.many, {"-1": [600, -0.5]}
        said = lambda a, b: op.tell(sorted(a + b, key=lambda r: r["t"])).split(" → ")[1]
        late, rest = dict(late="surge", skip=1), dict(late="")
        self.assertEqual(said(many(40, -0.6, **late), many(40, 0.0, lv=down, **rest)), "평균은 급등한 뒤가 나쁘다 · 떨어질 확률은 급등한 뒤가 낮다")
        self.assertEqual(said(many(40, 0.0, lv=down, **late), many(40, 0.0, **rest)), "평균은 아직 모른다 · 떨어질 확률은 급등한 뒤가 높다")
        text = op.report(sorted(many(40, -0.6, **late) + many(40, 0.0, lv=down, **rest), key=lambda r: r["t"]), 0)
        self.assertIn("    → 앞의 것이 평균 -0.600%p(±0.204) — 더 나쁘다 · 떨어진 비율 -100%p(±34) — 더 낮다\n", text)

    def test_falling_from_the_start(self):
        for lv, want in (({}, False), ({"-1": [10, 0.1]}, True), ({"0.5": [10, 0.1]}, False), ({"-1": [10, 1.0], "0.5": [20, -1]}, True), ({"-1": [20, 1.0], "0.5": [10, -1]}, False),
                         ({"-1": [1800, 0.1]}, True), ({"-1": [1800.02, 0.1]}, False), ({"-1": [14100, 0.1]}, False)):       # 제3세션 12/27: 3시간 55분 뒤의 첫 −1% 를 '처음부터' 라 했다. 30분까지다
            self.assertIs(op.early({"lv": lv}), want, lv)
        self.assertEqual([op.early({"lv": {"-1": [200, 0.1]}}, k) for k in op.SOON], [False, False, True, True, True])

    def test_the_first_minutes_in_the_table(self):
        soon = lambda up, dn, *ks: {str(k): [up, dn] for k in ks}
        rows = [self.row(0, 0.0, 0.0, late="surge", skip=1, soon=soon(0.2, -1.0, 1, 3, 5, 15, 30), lv={"-1": [170, 0]}), self.row(1, 0.0, 0.0, late="after", soon=soon(0.4, -0.5, 3, 5)),
                self.row(2, 0.0, 0.0, late="", soon=soon(0.1, -0.1, 1)), self.row(3, 0.0, 0.0), self.row(4, 0.0, 0.0, late="")]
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
        rows = [put(0, sig(0, "A", 0, "surge", -2.0, 3.0)), put(0, sig(1, "B", 0, "", 0.5, 2.0)), put(0, sig(2, "C", 0, "", 0.4, 1.5)), put(0, sig(3, "D", 0, "", 0.3, 1.0)),       # 넷이 한꺼번에: 셋까지만
                put(5, sig(4, "A", 5, "after", -1.0)), put(9.9, sig(5, "E", 10, "", 0.2)), put(10, sig(6, "B", 10, "", 0.1)), put(11, sig(7, "A", 11, "", 0.7)),
                put(1440, sig(8, "A", 0, "", 1.0)), put(2880, sig(9, "F", 0, "surge", -3.0, skip=1)), put(3000, dict(sig(10, "G", 0, "", 9.0), late=None))]
        buy = lambda ok: [round(x, 2) for _t, x in op.lined(rows[:-1], ok)]
        self.assertEqual(buy(lambda r: True), [-2.0, 0.5, 0.4, 0.1, 0.7, 1.0, -3.0])                       # 5분의 A 는 들고 있고, 9.9분의 E 는 자리가 없고, 10분에 셋이 다 비었다
        self.assertEqual(buy(lambda r: r["late"] != "surge"), [0.5, 0.4, 0.3, 0.1, 0.7, 1.0])              # 5분의 A(내려오는 중)는 자리가 없어 못 산다
        self.assertEqual(buy(lambda r: not r["late"]), [0.5, 0.4, 0.3, 0.1, 0.7, 1.0])
        few = rows[:2] + rows[4:5] + [put(20, dict(sig(11, "H", 0, "", -0.6), late4="after")), put(21, dict(sig(12, "I", 0, "", 0.2), late4=""))]      # 자리가 남는 날: 급등한 A · B · 5분 뒤 내려오는 중인 A · 급등한 지 한 시간이 넘은 H · I
        self.assertEqual(op.lines_text(few, [])[1:], [
            "  거르지 않기: 4번 · 한 번 -0.475% · 모두 -1.9%", "  급등만 거르기(3% 안으로 내려오면 바로 산다): 4번 · 한 번 -0.225% · 모두 -0.9% · 거르지 않기보다 하루에 +1.00%p",
            "  내려오는 중까지 거르기: 3번 · 한 번 +0.033% · 모두 +0.1% · 거르지 않기보다 하루에 +2.00%p", "  네 시간까지 기억해 거르기: 2번 · 한 번 +0.350% · 모두 +0.7% · 거르지 않기보다 하루에 +2.60%p"])
        self.assertEqual(len(op.lines_text(few[3:], [])), 5)                                               # 네 시간으로만 걸리는 것이 있어도 견준다
        text = op.report(rows, 0)
        self.assertIn("■ 자리 셋에 차례대로 샀다면('지금처럼' 팔고, 같은 분에는 점수 높은 것부터. 거른 자리에 다른 것을 산 것까지)\n"
                      "  거르지 않기: 7번 · 한 번 -0.329% · 모두 -2.3%\n", text)
        d = [3.0 - -0.3, 0.0, 3.0]                                                                         # 사흘: 첫날 −0.3 → +2.0(차이 2.3), 둘째 날 같다, 셋째 날 −3.0 → 0
        d[0] = (0.5 + 0.4 + 0.3 + 0.1 + 0.7) - (-2.0 + 0.5 + 0.4 + 0.1 + 0.7)
        mean = sum(d) / 3
        se = (3 / 2 * sum((x - mean) ** 2 for x in d)) ** 0.5 / 3
        for name in ("급등만 거르기(3% 안으로 내려오면 바로 산다)", "내려오는 중까지 거르기", "네 시간까지 기억해 거르기"):
            self.assertIn("  %s: 6번 · 한 번 +0.500%% · 모두 +3.0%% · 거르지 않기보다 하루에 %+.2f%%p(±%.2f)" % (name, mean, 3 * se), text)
        self.assertNotIn("자리 셋에", op.report(rows[1:4], 0))                                             # 급등한 뒤의 신호가 하나도 없으면 셋이 같다

    def test_looking_every_second_in_the_morning_message(self):
        """탐지기(ob_probe)가 매매마다 적어 둔 quick 을 읽는다. 급락 연구의 검증 구간인 것과 60일 앞의 것은 뺀다."""
        blind, now = (("KRW-DOS",), 1798070400, 1799884800), 1799884799.0
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(op.quick_text(td, now, 0, blind), "")
            put = lambda t, d, m=M, **more: dict({"m": m, "t": t, "quick": {"net": 0.5 + d, "slow": 0.5, "sec": 9.0, "why": "turn"}}, **more)
            ob.append_lines(os.path.join(td, "probe.jsonl"), [put(now - 100, 0.3), put(now - 90000, 0.1), put(now - 200, 9.0, quick=None), {"m": M, "t": now, "failed": "rejected"},
                                                              put(1799000000.0, 9.0, "KRW-DOS"), put(5.0, 9.0)])
            with open(os.path.join(td, "probe.jsonl"), "a", encoding="utf-8") as f:
                f.write('{"m": "KRW')
            self.assertEqual(op.quick_text(td, now, 1000.0, blind), "\n들고 있는 것을 5초 대신 1초마다 봤으면 한 번에 +0.200%p(±0.300) — 아직 모른다 (2번)")
            self.assertIn("(3번)", op.quick_text(td, now, 0, blind))
            self.assertIn("(3번)", op.quick_text(td, now + 1, 1000.0, blind))                               # 1/14 이 되면 검증 구간의 것도 센다
            rec = mock.Mock(probe=td, dir=td, blind=blind)
            self.assertTrue(op.Recorder.day_text(rec, now).endswith("(2번)"))

    def test_other_ways_can_be_tried_later_from_the_files(self):
        with tempfile.TemporaryDirectory() as td:
            os.makedirs(os.path.join(td, "raw", "20270117"))
            tr = op.Trace(head(t=1800147600.0))
            lines = [{"head": tr.head}, {"cuts": CUTS}] + [x for k in range(1, 721) for x in (([{"v": [20 * k, 0, 1, 5, 0.15, 0, 0, 0], "mk": None}] if k % 3 == 0 else []) + [
                [20 * k, 99.4, 99.5, 1, 1, 1, 1, 0, None]])] + [{"sell": {"t": 1800147600.0 + 14400, "why": "time", "bb": 99.4, "funds": 5964.0, "fee": 3.0, "pnl_krw": -42.0, "closed": True}}]
            with gzip.open(os.path.join(td, "raw", "20270117", "b1.jsonl.gz"), "wt", encoding="utf-8") as f:
                f.write("".join(json.dumps(x) + "\n" for x in lines))

            def run(*args):
                with contextlib.redirect_stdout(io.StringIO()) as buf:
                    rc = op.main(["--dir", td] + list(args))
                return rc, buf.getvalue()
            self.assertEqual(run(), (0, "[파는 법 견주기] 끝난 것 0 (산 것 0 · 사지 못한 신호 0)\n"))         # whatif.jsonl 이 없다
            rc, text = run("--rule", "gauge=2,stop=0.03", "--rule", "stop=0.004")
            self.assertEqual(rc, 0)
            self.assertIn("같은 것 1/1", text)
            self.assertIn("  gauge=2,stop=0.03: 평균 -0.699%", text)
            self.assertIn("  stop=0.004: 평균 -0.699%", text)
            self.assertIn("끝난 것 1", run("--replay")[1])
            tr = op.load(os.path.join(td, "raw", "20270117", "b1.jsonl.gz"), {"a": op.parse_rule("gauge=2"), "b": op.parse_rule("stop=0.004")})
            self.assertEqual({k: v[:2] for k, v in tr.out.items()}, {"a": [240, "weak"], "b": [20, "stop"]})
            self.assertEqual(op.parse_rule("wait=120")[1], {"wait": 120.0, "fast": 1.0})                     # 적지 않으면 급히 빠져도 기다린다
            self.assertIn("  fail=1,wait=60,fast=0.006,arm=0.005: 평균 -0.699%", run("--rule", "fail=1,wait=60,fast=0.006,arm=0.005")[1])
            for bad in ("guage=2", "hold_sec=20000", "stop=x", "fail=1", "fast=0.006"):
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
        """'지금처럼' 이 실제로 쓰는 값(설정에 따로 적혀 있지 않은 것은 DEFAULTS)과 다르면 견주는 뜻이 없다."""
        self.assertEqual({k: ob.DEFAULTS[k] for k in ("fade_min", "fade_gap")}, {k: op.BASE[k] for k in ("fade_min", "fade_gap")})
        self.assertEqual((op.RULES["now"][1], op.MAIN, op.RULES[op.MAIN][1]), ({}, "g8", {"gauge": 8}))
        self.assertTrue(all(dict(op.BASE, **more)["hold_sec"] <= op.PATH_SEC for _n, more in op.RULES.values()))


if __name__ == "__main__":
    unittest.main()
