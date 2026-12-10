# -*- coding: utf-8 -*-
"""변화의 방향 계산(reports/short_rise_2026-12/trend_1y.py, 고문 판정 12/09 ⑨ 순서 가) 검사 — 세 토막의 값, 켜짐, 먼저 닿은 쪽이 손으로 센 것과 같은지."""
import importlib.util
import os
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("trend_1y", os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12", "trend_1y.py"))
TR = importlib.util.module_from_spec(spec)
spec.loader.exec_module(TR)


def make(n, seed=7):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.0009, n)))
    h, l = c * 1.0003, c * 0.9997
    b, s = rng.uniform(1e5, 9e5, n), rng.uniform(1e5, 9e5, n)
    bb, bs = b * rng.uniform(0, 0.3, n), s * rng.uniform(0, 0.3, n)
    btc = 5e7 * np.exp(np.cumsum(rng.normal(0, 0.0004, n)))
    return c, h, l, b, s, bb, bs, btc


class Segments(unittest.TestCase):
    def test_three_segments_match_a_direct_count(self):
        n = 1440 * 5
        c, h, l, b, s, bb, bs, btc = make(n)
        bk = TR.blocks(c, h, l, b, s, bb, bs, np.ones(n, dtype=bool), np.ones(n, dtype=bool), btc)
        seg = TR.segments(bk, 96)                                                  # 24시간 창, 토막 8시간
        q, m = 96 * 3 + 20, 32
        t = q * TR.BLK
        r1 = np.concatenate(([0.0], c[1:] / c[:-1] - 1))
        for k in range(3):                                                         # 0 = 앞, 2 = 뒤
            b_ = t - (2 - k) * m * TR.BLK
            a_ = b_ - m * TR.BLK
            B, S = b[a_:b_].sum(), s[a_:b_].sum()
            want = {"net": (B - S) / (B + S), "rng": (h[a_:b_].max() - l[a_:b_].min()) / c[a_:b_].mean(), "low": l[a_:b_].min(),
                    "dn_eff": np.maximum(-r1[a_:b_], 0).sum() / S, "up_eff": np.maximum(r1[a_:b_], 0).sum() / B,
                    "big_s": bs[a_:b_].sum() / S, "big_b": bb[a_:b_].sum() / B,
                    "rel": (c[b_ - 1] / c[a_ - 1] - 1) - (btc[b_ - 1] / btc[a_ - 1] - 1)}
            for name, v in want.items():
                self.assertAlmostEqual(seg[name][k][q] / v, 1.0, places=8, msg="%s 토막 %d" % (name, k))
        self.assertTrue(np.isnan(seg["net"][0][95]))                               # 창이 자료 앞으로 나가면 비운다

    def test_missing_trade_files_and_missing_big_order_lines_blank_only_what_they_touch(self):
        n = 1440 * 5
        c, h, l, b, s, bb, bs, btc = make(n)
        valid, vbig = np.ones(n, dtype=bool), np.ones(n, dtype=bool)
        vbig[1440 * 2:1440 * 3] = False                                            # 셋째 날은 큰 주문의 문턱이 없다
        seg = TR.segments(TR.blocks(c, h, l, b, s, bb, bs, valid, vbig, btc), 96)
        q = 96 * 3 + 10                                                            # 넷째 날 02:30 — 24시간 창이 셋째 날에 걸친다
        self.assertTrue(np.isnan(seg["big_s"][0][q]))
        self.assertFalse(np.isnan(seg["net"][0][q]))                               # 순매수 비율은 그대로 잴 수 있다
        fl = TR.trend_flags(seg)
        self.assertTrue(np.isnan(fl["T6"][q]))
        self.assertFalse(np.isnan(fl["T1"][q]))


class Flags(unittest.TestCase):
    def test_on_reverse_neither_and_blank(self):
        a = np.array([1.0, 3.0, 1.0, np.nan])
        b = np.array([2.0, 2.0, 2.0, 2.0])
        c = np.array([3.0, 1.0, 1.5, 3.0])
        seg = {k: (a, b, c) for k in ("net", "rng", "low", "dn_eff", "up_eff", "big_s", "big_b", "rel")}
        fl = TR.trend_flags(seg)
        np.testing.assert_array_equal(fl["T1"][:3], [1.0, -1.0, 0.0])              # T1 은 앞 < 가운데 < 뒤 가 켜짐
        np.testing.assert_array_equal(fl["T2"][:3], [-1.0, 1.0, 0.0])              # T2 는 앞 > 가운데 > 뒤 가 켜짐
        self.assertTrue(np.isnan(fl["T1"][3]))


class Touch(unittest.TestCase):
    def test_same_block_is_settled_by_the_minute_bars(self):
        n = 1440 * 2
        c = np.full(n, 100.0)
        h, l = c.copy(), c.copy()
        t = 600                                                                    # 판단 시각(15분 칸의 경계)
        l[t + 31], h[t + 38] = 94.0, 106.0                                         # 같은 15분 칸(30 ~ 44분) 안에서 내림이 먼저
        bk = TR.blocks(c, h, l, np.ones(n), np.ones(n), np.zeros(n), np.zeros(n), np.ones(n, dtype=bool), np.ones(n, dtype=bool), c)
        q = t // TR.BLK
        self.assertEqual(TR.first_touch(bk, 0.05, 24)[q], -1.0)
        h2, l2 = c.copy(), c.copy()
        h2[t + 100], l2[t + 200] = 106.0, 94.0                                     # 다른 칸: 오름이 먼저
        bk2 = TR.blocks(c, h2, l2, np.ones(n), np.ones(n), np.zeros(n), np.zeros(n), np.ones(n, dtype=bool), np.ones(n, dtype=bool), c)
        self.assertEqual(TR.first_touch(bk2, 0.05, 24)[q], 1.0)
        self.assertTrue(np.isnan(TR.first_touch(bk2, 0.05, 4)[q]))                 # 뒤 1시간에는 어느 쪽에도 닿지 않았다
        self.assertEqual(TR.first_touch(bk2, 0.05, 24)[-3], -9.0)                  # 뒤가 자료 밖이면 따로 표시한다
        oc = TR.outcomes(bk2)
        self.assertAlmostEqual(oc[("up", "6시간")][q], 0.06)
        self.assertAlmostEqual(oc[("dn", "6시간")][q], -0.06)
        self.assertAlmostEqual(oc[("end", "6시간")][q], 0.0)


class Counting(unittest.TestCase):
    """세는 법(제3세션의 #624 검토, 2026-12-10)."""

    def test_a_long_stretch_without_trades_after_the_cell_is_flagged(self):
        n = 1440 * 8
        tr = np.ones(n, dtype=bool)
        tr[5000:5000 + 800] = False                                               # 800분 동안 거래가 없다
        tr[9000:9000 + 600] = False                                               # 600분 — 문턱(720분)에 못 미친다
        nb = n // TR.BLK
        g = TR.long_gap_after(tr, nb)
        q = np.arange(nb + 1)
        a, b = q * TR.BLK, q * TR.BLK + 4320                                      # 칸 q 의 뒤 72시간 = 분 [a, b)
        first, last = 5000 + 720 - 1, 5000 + 800 - 1                              # 거래 없는 분이 720분째가 되는 분 ~ 끊김의 마지막 분
        want = (a <= last) & (b > first) & (b <= n)                               # 끊김이 판단 시각 전에 시작됐어도, 뒤 72시간에 그런 분이 하나라도 있으면
        self.assertEqual(g.tolist(), want.tolist())
        self.assertFalse(g[-1])                                                   # 뒤가 자료 밖이면 표시하지 않는다(그 칸은 어차피 답이 없다)
        self.assertFalse(TR.long_gap_after(np.ones(n, dtype=bool), nb).any())

    def test_halves_leave_out_the_days_whose_outcome_crosses_the_boundary(self):
        base, acc = TR.Acc(), TR.Acc()
        for d in range(90, 111):
            base.day["24시간"][d] = [0.0, 10]
            acc.day["24시간"][d] = [0.01 * 4 if d < 100 else 0.03 * 4, 4]          # 앞 절반의 날은 +1%, 뒤 절반의 날은 +3%
        acc.day["24시간"][97] = [0.50 * 4, 4]                                      # 경계(100) 앞 사흘 안의 날: 그 뒤가 뒤 절반에 걸친다
        front = TR.day_values(acc, base, "24시간", 100, 0)
        back = TR.day_values(acc, base, "24시간", 100, 1)
        self.assertEqual([d for d, _ in front], list(range(90, 97)))               # 97·98·99 는 어느 절반에도 없다
        self.assertEqual([d for d, _ in back], list(range(100, 111)))
        self.assertEqual(len(TR.day_values(acc, base, "24시간")), 21)              # 전체에는 그대로 있다
        self.assertTrue(all(abs(y - 0.01) < 1e-12 for _, y in front))
        acc.day["24시간"][95] = [0.9, 3]                                           # 칸이 4개보다 적은 날은 세지 않는다
        self.assertNotIn(95, [d for d, _ in TR.day_values(acc, base, "24시간")])

    def test_week_blocks_widen_the_error_bar_when_neighbouring_days_move_together(self):
        days = list(range(700, 770))                                               # 10주
        alike = [(d, 0.01 if (d // 7) % 2 else -0.01) for d in days]               # 같은 주 안의 날은 값이 같다
        mixed = [(d, 0.01 if d % 2 else -0.01) for d in days]                      # 날마다 뒤바뀐다
        y = np.array([v for _, v in alike])
        plain = 1.96 * y.std(ddof=1) / np.sqrt(len(y))
        self.assertGreater(TR.week_ci(alike), 2.0 * plain)                         # 이웃한 날이 닮았으면 넓어진다
        self.assertLess(TR.week_ci(mixed), plain)                                  # 주 안에서 지워지면 좁아진다
        g = np.array([d // 7 for d in days])
        sums = np.array([(y - y.mean())[g == k].sum() for k in np.unique(g)])
        want = 1.96 * np.sqrt(len(sums) / (len(sums) - 1.0) * (sums ** 2).sum()) / len(y)
        self.assertAlmostEqual(TR.week_ci(alike), want)
        self.assertTrue(np.isnan(TR.week_ci(alike[:9])))                           # 날이 너무 적으면 내지 않는다
        self.assertTrue(np.isnan(TR.week_ci([(d, 0.01) for d in range(700, 714)])))  # 묶음이 5개보다 적어도


if __name__ == "__main__":
    unittest.main()
