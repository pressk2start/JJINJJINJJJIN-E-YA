# -*- coding: utf-8 -*-
"""가격대별 누적 거래(price_levels_1y.py, 고문 판정 12/10 ③ E) 검사 — 누적합으로 낸 값이 분을 하나하나 놓고 센 값과 같은지."""
import math
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12"))
import price_levels_1y as PL  # noqa: E402


def made_up(days=4, seed=3):
    rng = np.random.default_rng(seed)
    n = days * 1440
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.0012, n)))
    h, l = c * (1 + rng.uniform(0, 0.002, n)), c * (1 - rng.uniform(0, 0.002, n))
    b, s = rng.uniform(0, 9, n), rng.uniform(0, 9, n)
    b[rng.random(n) < 0.2] = 0.0
    return c, h, l, b, s, np.ones(n, dtype=bool)


def direct(c, h, l, b, s, t, w, p):
    """분 t 직전 w 분을 하나하나 놓고 센 값."""
    tp = (h[t - w:t] + l[t - w:t] + c[t - w:t]) / 3
    bins = np.floor(np.log(tp) / PL.LOGW).astype(int)
    tot, sell = {}, {}
    for k, vb, vs in zip(bins, b[t - w:t], s[t - w:t]):
        tot[k] = tot.get(k, 0.0) + vb + vs
        sell[k] = sell.get(k, 0.0) + vs
    T = sum(tot.values())
    now = int(math.floor(math.log(p) / PL.LOGW))
    poc = max(sorted(tot), key=lambda k: tot[k])                                   # 같으면 낮은 칸(argmax 와 같다)
    rng_sum = lambda d, lo, hi: sum(v for k, v in d.items() if lo <= k <= hi)
    lo = hi = poc
    acc = tot[poc]
    kmin, kmax = min(tot), max(tot)
    while acc < 0.7 * T:
        up = tot.get(hi + 1, 0.0) if hi + 1 <= kmax else -1.0
        dn = tot.get(lo - 1, 0.0) if lo - 1 >= kmin else -1.0
        if up < 0 and dn < 0:
            break
        if up >= dn:
            hi += 1; acc += up
        else:
            lo -= 1; acc += dn
    near = rng_sum(tot, poc - 2, poc + 2)
    return {"P1": sum(v for k, v in tot.items() if k > now) / T, "P2": rng_sum(tot, now + 1, now + 6) / T, "P2b": rng_sum(tot, now - 6, now - 1) / T, "P3": near / T,
            "P4": p / math.exp((poc + 0.5) * PL.LOGW) - 1, "P6": float(((bins >= now - 2) & (bins <= now + 2)).mean()), "P7": rng_sum(sell, poc - 2, poc + 2) / near,
            "va_hi": math.exp((hi + 1) * PL.LOGW), "va_lo": math.exp(lo * PL.LOGW), "poc": poc,
            "P8a": 1 - 2 * rng_sum(sell, now - 6, now - 1) / rng_sum(tot, now - 6, now - 1) if rng_sum(tot, now - 6, now - 1) > 0 else float("nan"),
            "P8b": 1 - 2 * rng_sum(sell, now + 1, now + 6) / rng_sum(tot, now + 1, now + 6) if rng_sum(tot, now + 1, now + 6) > 0 else float("nan")}


class Levels(unittest.TestCase):
    def test_window_values_match_a_direct_count(self):
        c, h, l, b, s, valid = made_up()
        nb = len(c) // 15
        P = np.concatenate(([np.nan], c.reshape(nb, 15)[:, -1]))
        lv = PL.levels(c, h, l, b, s, valid)
        fw = PL.window_feats(lv, P, 96)                                            # 24시간 창(검사용)
        for q in (96, 150, 233, nb):
            want = direct(c, h, l, b, s, q * 15, 1440, P[q])
            for k in ("P1", "P2", "P2b", "P3", "P4", "P6", "P7", "va_hi", "va_lo", "P8a", "P8b"):
                if math.isnan(want[k]):
                    self.assertTrue(np.isnan(fw[k][q]), msg="%s q=%d" % (k, q))
                else:
                    self.assertAlmostEqual(float(fw[k][q]), want[k], places=5, msg="%s q=%d" % (k, q))
        self.assertTrue(np.isnan(fw["P1"][95]))                                    # 창이 다 차지 않았다
        # 세 토막의 POC
        q = 200
        pocs = [direct(c, h, l, b, s, q * 15 - (2 - k) * 480, 480, P[q])["poc"] for k in range(3)]
        spread = max(pocs) - min(pocs)
        cat = 0 if spread <= 1 else (1 if pocs[0] < pocs[1] < pocs[2] else (-1 if pocs[0] > pocs[1] > pocs[2] else 2))
        self.assertEqual(int(fw["P5"][q]), cat)

    def test_missing_tick_files_blank_the_window(self):
        c, h, l, b, s, valid = made_up()
        valid[1440:2880] = False                                                   # 둘째 날은 체결 파일이 없다
        nb = len(c) // 15
        P = np.concatenate(([np.nan], c.reshape(nb, 15)[:, -1]))
        fw = PL.window_feats(PL.levels(c, h, l, b, s, valid), P, 96)
        self.assertTrue(np.isnan(fw["P3"][96 * 2 + 10]) and int(fw["P5"][96 * 2 + 10]) == -9)   # 창이 그날에 걸친다
        self.assertTrue(np.isfinite(fw["P3"][96 * 4]))                             # 마지막 날의 창은 온전하다
        self.assertIsNone(PL.levels(c, h, l, b, s, np.zeros(len(c), dtype=bool)))

    def test_value_area_grows_toward_the_heavier_side(self):
        tot = np.array([[1.0, 2.0, 10.0, 6.0, 5.0, 0.0, 1.0]], dtype=np.float32)   # POC = 2번 칸. 합 25, 70% = 17.5
        lo, hi = PL.value_area(tot, np.array([2]), np.array([25.0]))
        self.assertEqual((int(lo[0]), int(hi[0])), (2, 4))                         # 10 → +6(위) → +5(위) = 21
        tot2 = np.array([[9.0, 1.0]], dtype=np.float32)
        lo, hi = PL.value_area(tot2, np.array([0]), np.array([10.0]))
        self.assertEqual((int(lo[0]), int(hi[0])), (0, 0))                         # POC 하나로 90%


class Breakouts(unittest.TestCase):
    def test_first_close_outside_the_previous_range(self):
        n = 400
        P = np.full(n, 100.0)
        va_hi, va_lo = np.full(n, 102.0), np.full(n, 98.0)
        P[50:53] = 103.0                                                           # 위로 나갔다(세 칸)
        P[100] = 103.0                                                             # 50칸 뒤에 또 — 앞 24시간(96칸) 안에 위 이탈이 있었다
        P[250] = 103.0                                                             # 150칸 뒤 — 새 이탈
        P[300] = 97.0                                                              # 아래로
        va_hi[59] = np.nan                                                         # 직전 칸의 범위가 없으면 견주지 않는다
        P[60] = 103.0
        ab, be, ub, db = PL.breakouts(P, va_hi, va_lo)
        self.assertEqual(np.flatnonzero(ab).tolist(), [50, 51, 52, 100, 250])
        self.assertEqual(np.flatnonzero(ub).tolist(), [50, 250])
        self.assertEqual(np.flatnonzero(db).tolist(), [300])
        self.assertEqual(np.flatnonzero(be).tolist(), [300])
        # 범위는 직전 칸의 것과 견준다
        va_hi2 = np.full(n, 102.0); va_hi2[200] = 110.0
        P2 = np.full(n, 100.0); P2[200] = 103.0                                    # 200번 칸 자신의 범위(110)가 아니라 199번 칸의 범위(102)와 견준다
        self.assertEqual(np.flatnonzero(PL.breakouts(P2, va_hi2, va_lo)[2]).tolist(), [200])


class Loose(unittest.TestCase):
    def test_thresholds_from_a_partly_empty_history(self):
        x = np.tile(np.arange(96, dtype=float), 20)                                # 20일, 날마다 0 … 95
        x[96 * 3:96 * 12] = np.nan                                                 # 아흐레는 값이 없다
        t, ok = PL.tercile_loose(x)
        self.assertTrue((t[:96 * 19] == -1).all())                                 # 값이 960개(10일치) 모이기 전에는 문턱이 없다 — 18일째까지는 아흐레치뿐
        day = t[96 * 19:]                                                          # 19일째: 앞에 값 있는 날이 열흘
        self.assertEqual(int((day == 0).sum()), 29)                                # 30번째 백분위 28 이하: 0 … 28
        self.assertEqual(int((day == 2).sum()), 29)                                # 70번째 백분위 67 이상: 67 … 95
        self.assertEqual(int(t[96 * 5]), -1)                                       # 값이 빈 칸
        t2, _ = PL.tercile_loose(x, min_points=5000)
        self.assertTrue((t2 == -1).all())


class BoxSize(unittest.TestCase):
    def test_first_breakout_and_one_box_per_breakout(self):
        n = 40
        ub, db = np.zeros(n, dtype=bool), np.zeros(n, dtype=bool)
        ub[12], db[20], ub[35] = True, True, True
        cells = np.array([3, 5, 12, 15, 30])
        dt, side, e = PL.first_breakout(cells, ub, db, 8)
        self.assertEqual(e.tolist(), [12, 12, 20, 20, 35])                         # 그 칸 자체는 보지 않는다(12번 칸의 첫 이탈은 20번)
        self.assertEqual(dt.tolist(), [9, 7, 8, 5, 5])
        self.assertEqual(side.tolist(), [0, 1, -1, -1, 1])                         # 3번 칸은 8칸 안에 없다
        ev, frm, sd = PL.assign_events(e, side)
        self.assertEqual(ev.tolist(), [12, 20, 35])
        self.assertEqual(frm.tolist(), [1, 3, 4])                                  # 20번 이탈은 가장 늦은 박스 칸(15번)에만 준다
        self.assertEqual(sd.tolist(), [1, -1, 1])
        self.assertEqual(PL.next_event(np.zeros(5, dtype=bool)).tolist(), [10 ** 9] * 5)

    def test_box_amounts_match_direct_count(self):
        c, h, l, b, s, valid = made_up(days=3)
        lv = PL.levels(c, h, l, b, s, valid)
        P = np.concatenate(([np.nan], c[:lv["nb"] * 15].reshape(lv["nb"], 15)[:, -1]))
        f = PL.window_feats(lv, P, 96)
        for q in (120, 200, 287):
            t, w = q * 15, 96 * 15
            tp = (h[t - w:t] + l[t - w:t] + c[t - w:t]) / 3
            bins = np.floor(np.log(tp) / PL.LOGW).astype(int)
            tot = {}
            for k, vb, vs in zip(bins, b[t - w:t], s[t - w:t]):
                tot[k] = tot.get(k, 0.0) + vb + vs
            poc = max(sorted(tot), key=lambda k: tot[k])
            near = (bins >= poc - 2) & (bins <= poc + 2)
            for got, want in ((f["A10t"][q], (b[t - w:t][near] + s[t - w:t][near]).sum()), (f["A10s"][q], s[t - w:t][near].sum()), (f["WT"][q], (b[t - w:t] + s[t - w:t]).sum())):
                self.assertLess(abs(got - want), 1e-6 * want)                      # 가격 칸 표는 float32 로 쌓는다


class P10Tables(unittest.TestCase):
    def test_tables_render_both_full_and_small_rows(self):
        def acc(n, days):
            a = PL.Acc()
            a.n, a.cd = n, {(0, d) for d in range(days)}
            for h, _n in PL.HORIZONS:
                a.day[h] = {d: [0.01 * (d % 3), 20] for d in range(days)}
            return a
        base = acc(5000, 40)
        for h, _n in PL.HORIZONS:
            base.day[h] = {d: [0.0, 100] for d in range(40)}
        four = PL.Four()
        four.c, four.e = [100, 120, 80], -0.5
        big = (acc(400, 40), four, four, [150, 130, 120], {1: np.arange(40), -1: np.arange(35)}, acc(60, 40), acc(40, 40))
        small = (acc(50, 5), PL.Four(), PL.Four(), [20, 10, 5], {1: np.arange(3), -1: np.arange(2)}, acc(2, 2), acc(1, 1))
        cuts = {"b": np.array([1.5e8, 6e8]), "s": np.array([2e7, 9e7]), "t": np.array([3e8, 1.2e9]), "u": np.array([0.04, 0.12])}
        rows = [(("box", None, None),) + big, (("b", "rel", 2),) + big, (("t", "abs", 0),) + small, (("u", "abs", 2),) + big]
        md = PL.p10_tables("3일", rows, cuts, base, 20)
        text = "\n".join(md)
        self.assertIn("박스 매집형 전체", text)
        self.assertIn("매수 주도 금액 ÷ 평소 — 2배 이상", text)
        self.assertIn("합계 금액 — 하(≤ 3.0억 원)", text)
        self.assertIn("매수 주도 ÷ 평소 창 거래대금 — 상(≥ 0.120배)", text)
        self.assertIn("38% / 32% / 30%", text)                                    # 첫 이탈 위 / 아래 / 없음(130 ÷ 400 = 32.5% → 32%)
        self.assertIn("4.9시간 / 4.2시간", text)                                  # 걸린 칸의 중앙 19.5 · 17 → 시간
        self.assertEqual(PL.won(5e7), "5,000만 원")


class Events(unittest.TestCase):
    def test_sparse_events_are_averaged_per_event_against_the_same_day(self):
        from trend_1y import Acc
        base, ev = Acc(), Acc()
        for d in range(700, 760):
            base.day["24시간"][d] = [0.01 * 50, 50]                                 # 같은 날 전체의 평균 +1%
        for d in range(700, 760, 2):
            ev.day["24시간"][d] = [0.04, 1]                                         # 하루에 사건 하나, 끝 +4% → 차이 +3%
        ev.day["24시간"][701] = [0.01 * 3, 3]                                       # 어느 날은 사건 셋, 끝 +1% → 차이 0%
        got = PL.ev_vs_base(ev, base)
        self.assertTrue(got.startswith("+2.73%"))                                   # (30 × 3% + 3 × 0%) ÷ 33 — 사건 수로 고르게
        self.assertEqual(PL.ev_vs_base(ev, base, min_events=40), "-")              # 사건이 모자라면 적지 않는다
        self.assertTrue(PL.ev_vs_base(ev, base, "24시간", 730, 1, min_events=10).startswith("+3.00%"))   # 뒤 절반(730일부터)에는 +3% 짜리 15건만 있다
        self.assertEqual(PL.ev_vs_base(ev, base, "24시간", 730, 0, min_events=10).split(" ")[0], "+2.47%")   # 앞 절반: 경계 앞 사흘(727 ~ 729)을 빼면 (14 × 3% + 3 × 0%) ÷ 17


if __name__ == "__main__":
    unittest.main()
