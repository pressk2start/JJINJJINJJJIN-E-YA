# -*- coding: utf-8 -*-
"""사는 방식(buy_style_1y.py) 검사 — 15분 칸에 모은 합으로 낸 값이, 주문을 하나하나 놓고 센 값과 같은지 본다."""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12"))
import buy_style_1y as BS  # noqa: E402
from trend_1y import blocks  # noqa: E402

DAY = 86400000


def made_up(days=3, seed=7):
    """days 일의 체결을 지어낸다. → 날마다의 (시각 ms, 순번, 방향, 금액), 그리고 매수 주문 목록 (시각 ms, 금액)"""
    rng = np.random.default_rng(seed)
    per_day, buys, seq = [], [], 0
    for d in range(days):
        n = 1500
        t = np.sort(rng.integers(d * DAY, (d + 1) * DAY, n))
        side = rng.random(n) < (0.6 if d == 1 else 0.4)
        val = np.exp(rng.normal(12, 1.5, n))
        ts, sq, sd, vl = [], [], [], []
        for i in range(n):
            parts = int(rng.integers(1, 4))                # 한 주문이 체결 1 ~ 3개로 쪼개져 찍힌다
            for p in range(parts):
                seq += 1
                ts.append(int(t[i])); sq.append(seq); sd.append(bool(side[i])); vl.append(float(val[i]) / parts)
            seq += 1                                       # 다음 주문은 순번이 이어지지 않는다
        per_day.append((np.array(ts, dtype=np.int64), np.array(sq, dtype=np.int64), np.array(sd), np.array(vl)))
        buys += [(int(t[i]), float(val[i])) for i in range(n) if side[i]]
    return per_day, buys


def frame_of(per_day, st_ok=None, thr_ok=None):
    days = len(per_day)
    nmin = days * 1440
    B, S, bigB, bigS = (np.zeros(nmin) for _ in range(4))
    st = np.zeros((len(BS.STATS), days * 96))
    for d, (ts, sq, sd, vl) in enumerate(per_day):
        mn = ts // 60000
        B += np.bincount(mn[sd], weights=vl[sd], minlength=nmin)
        S += np.bincount(mn[~sd], weights=vl[~sd], minlength=nmin)
        st[:, d * 96:(d + 1) * 96] = BS.block_stats(ts, sq, sd, vl, d)
    big = 0.3
    bigB, bigS = B * big, S * big * 0.5                     # 큰 주문: 매수의 30%, 매도의 15%
    C = np.full(nmin, 100.0)
    valid = np.ones(nmin, dtype=bool)
    vbig = np.repeat(np.ones(days, dtype=bool) if thr_ok is None else np.array(thr_ok), 1440)
    bk = blocks(C, C * 1.001, C * 0.999, B, S, bigB, bigS, valid, vbig, C)
    BS.add_style(bk, st, np.ones(days, dtype=bool) if st_ok is None else np.array(st_ok))
    return bk, B, S


class BlockStats(unittest.TestCase):
    def test_orders_are_grouped_and_gaps_go_to_the_later_order(self):
        #        시각(ms)  순번 매수? 금액
        rows = [(1000, 1, True, 30.0), (1000, 2, True, 70.0),          # 한 매수 주문(100)
                (1500, 3, False, 999.0),                                # 매도 — 세지 않는다
                (61000, 4, True, 300.0),                                # 매수 주문(300), 앞 매수 주문과 60초
                (61000, 5, False, 5.0),
                (61000, 6, True, 50.0),                                 # 순번이 끊겼다 — 다른 매수 주문(50), 간격 0초
                (15 * 60000 + 500, 7, True, 200.0)]                     # 다음 15분 칸, 간격 839.5초
        ts, sq, sd, vl = (np.array(x) for x in zip(*rows))
        st = BS.block_stats(ts.astype(np.int64), sq.astype(np.int64), sd.astype(bool), vl.astype(float), 0)
        g = dict(zip(BS.STATS, st))
        self.assertEqual(g["n"][:2].tolist(), [3, 1])
        self.assertEqual(g["s"][:2].tolist(), [450.0, 200.0])
        self.assertAlmostEqual(g["q2"][0], 100.0 ** 2 + 300.0 ** 2 + 50.0 ** 2)
        self.assertEqual(g["gn"][:2].tolist(), [2, 1])                  # 그날 첫 주문에는 간격이 없다
        self.assertAlmostEqual(g["gs"][0], 60.0)
        self.assertAlmostEqual(g["gs"][1], 839.5)
        self.assertAlmostEqual(g["l1"][1], np.log10(200.0))
        self.assertEqual(float(st[:, 2:].sum()), 0.0)
        # 체결이 없거나 다른 날의 체결뿐이면 0
        self.assertEqual(float(BS.block_stats(ts.astype(np.int64), sq.astype(np.int64), sd.astype(bool), vl.astype(float), 5).sum()), 0.0)
        e = np.zeros(0)
        self.assertEqual(float(BS.block_stats(e.astype(np.int64), e.astype(np.int64), e.astype(bool), e, 0).sum()), 0.0)


class Measures(unittest.TestCase):
    def test_window_values_match_a_direct_count(self):
        per_day, buys = made_up()
        bk, B, S = frame_of(per_day)
        ms = BS.measures(bk, 96)                                        # 24시간 창
        for q, d in ((192, 1), (288, 2)):                               # 판단 시각 = 둘째·셋째 날의 끝
            v = np.array([x for t, x in buys if d * DAY <= t < (d + 1) * DAY])
            t = np.array([t for t, x in buys if d * DAY <= t < (d + 1) * DAY])
            self.assertAlmostEqual(ms["m2"][q], v.std() / v.mean(), places=9)
            self.assertAlmostEqual(ms["m2b"][q], np.log10(v).std(), places=9)
            gap = np.diff(t) / 1000.0                                   # 그날 첫 주문의 간격은 없다
            self.assertAlmostEqual(ms["m3"][q], gap.std() / gap.mean(), places=9)
            self.assertAlmostEqual(ms["m3b"][q], np.log10(1 + gap).std(), places=9)
            hb = B[d * 1440:(d + 1) * 1440].reshape(24, 60).sum(1)
            hs = S[d * 1440:(d + 1) * 1440].reshape(24, 60).sum(1)
            self.assertAlmostEqual(ms["m1"][q], float((hb > hs).mean()), places=12)
            b, s = hb.sum(), hs.sum()
            self.assertAlmostEqual(ms["net"][q], (b - s) / (b + s), places=12)
            self.assertAlmostEqual(ms["big"][q], (0.3 * b - 0.15 * s) / (0.3 * b + 0.15 * s), places=9)
            self.assertAlmostEqual(ms["small"][q], (0.7 * b - 0.85 * s) / (0.7 * b + 0.85 * s), places=9)
        self.assertGreater(ms["m1"][192], ms["m1"][288])                # 둘째 날은 매수가 더 많게 지었다
        self.assertTrue(np.isnan(ms["m2"][95]))                         # 창이 다 차지 않았다
        # 판단 시각이 시간 경계가 아니어도 1시간 칸은 판단 시각에서 거꾸로 끊는다
        q = 192 + 2
        m0 = q * 15 - 1440
        hb, hs = B[m0:m0 + 1440].reshape(24, 60).sum(1), S[m0:m0 + 1440].reshape(24, 60).sum(1)
        self.assertAlmostEqual(ms["m1"][q], float((hb > hs).mean()), places=12)

    def test_what_cannot_be_measured_is_left_blank(self):
        per_day, _ = made_up()
        bk, _B, _S = frame_of(per_day, st_ok=[True, False, True], thr_ok=[True, True, False])
        ms = BS.measures(bk, 96)
        self.assertTrue(np.isnan(ms["m2"][192]) and np.isnan(ms["m3"][192]))     # 둘째 날은 주문을 읽지 못했다
        self.assertTrue(np.isfinite(ms["net"][192]) and np.isfinite(ms["m1"][192]))
        self.assertTrue(np.isfinite(ms["big"][192]))
        self.assertTrue(np.isnan(ms["big"][288]) and np.isnan(ms["small"][288]))  # 셋째 날은 큰 주문의 문턱이 없다
        self.assertTrue(np.isfinite(ms["m2"][288]))
        # 주문이 너무 적으면 고름을 내지 않는다
        few = [(ts[:40], sq[:40], sd[:40], vl[:40]) for ts, sq, sd, vl in per_day]
        bk, _B, _S = frame_of(few)
        ms = BS.measures(bk, 96)
        self.assertTrue(np.isnan(ms["m2"][192]) and np.isnan(ms["m3"][192]))


class Masks(unittest.TestCase):
    def test_named_shapes(self):
        n = 6
        T = {k: np.ones(n, dtype=int) for k in ("net", "rng", "m1", "m2", "m3", "m2b", "m3b", "big", "small")}
        OK = {k: np.ones(n, dtype=bool) for k in T}
        T["net"][:] = 2
        T["m1"][0], T["m2"][0], T["m3"][0] = 2, 0, 0                    # 0번 칸: 꾸준히
        T["m2"][1], T["m3"][1] = 2, 2                                   # 1번 칸: 몰아서
        T["big"][2], T["small"][2] = 2, 0                               # 2번 칸: 큰 주문이 산다
        T["big"][3], T["small"][3] = 0, 2                               # 3번 칸: 작은 주문이 산다
        T["m1"][4], T["m2b"][4], T["m3b"][4] = 2, 0, 0                  # 4번 칸: 꾸준히(로그 기준)
        OK["big"][5] = False                                            # 5번 칸: 큰 주문을 잴 수 없다
        T["big"][5], T["small"][5] = 2, 0
        in_s = np.ones(n, dtype=bool)
        core, mk = BS.masks_of(T, OK, in_s)
        self.assertTrue(core.all())
        self.assertEqual(np.flatnonzero(mk[("steady", 1)]).tolist(), [0])
        self.assertEqual(np.flatnonzero(mk[("burst", 1)]).tolist(), [1])
        self.assertEqual(np.flatnonzero(mk[("by_big", 1)]).tolist(), [2])
        self.assertEqual(np.flatnonzero(mk[("by_small", 1)]).tolist(), [3])
        self.assertEqual(np.flatnonzero(mk[("steady_b", 1)]).tolist(), [4])
        self.assertFalse(mk[("big", 2)][5])                             # 잴 수 없는 칸은 큰·작은 주문의 어느 묶음에도 들지 않는다
        self.assertTrue(mk[("net", 2)][5])
        # 표본 밖의 칸, 재는 것 하나가 빈 칸은 전체에서 빠진다
        in_s[0] = False
        OK["m3"][1] = False
        core, mk = BS.masks_of(T, OK, in_s)
        self.assertEqual(core.tolist(), [False, False, True, True, True, True])
        self.assertFalse(mk[("steady", 1)].any() or mk[("burst", 1)].any())


if __name__ == "__main__":
    unittest.main()
