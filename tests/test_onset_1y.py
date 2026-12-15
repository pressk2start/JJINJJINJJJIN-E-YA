# -*- coding: utf-8 -*-
"""onset_1y.py(고문 판정 12/12 ③ F) 검사 — 출발 조건, 무리 붙이기, 구간 값, 3분의 1 나눔, 미리 정한 통과 기준, 섞어 재는 눈금."""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12"))
import onset_1y as on  # noqa: E402


class Onset(unittest.TestCase):
    def test_needs_breakout_of_prior_24h_high_and_a_3pct_hour(self):
        n = 60
        C = np.full(n, 100.0)
        H, L = C.copy(), C.copy()
        H[10] = 104.0                                                  # 앞 24시간 안의 높은 고가
        C[30], H[30], L[30] = 103.0, 103.5, 100.0                      # +3% 지만 앞 24시간 최고가(104)를 넘지 못함
        C[31], H[31], L[31] = 100.0, 103.0, 100.0
        C[40], H[40], L[40] = 103.0, 103.2, 100.0                      # 봉 10 이 24시간 밖으로 나간 뒤(앞 24봉 = 16 … 39, 최고 103.5) → 종가 103 은 못 넘음
        C[41], H[41], L[41] = 100.0, 103.0, 100.0
        C[56], H[56], L[56] = 103.6, 104.0, 100.0                      # 앞 24봉(32 … 55)의 최고 103.2 를 넘고 +3.6%
        m = on.onset_mask(H, L, C)
        self.assertEqual(list(np.flatnonzero(m)), [56])
        C2 = C.copy()
        C2[56] = 102.9                                                 # +2.9% → 3% 문턱에는 못 미치고 2% 문턱에는 든다
        self.assertFalse(on.onset_mask(H, L, C2)[56])
        self.assertFalse(on.onset_mask(H, L, C2, rise=0.02)[56])        # 2% 문턱이어도 앞 24봉의 최고가 103.2 를 넘지 못하면 출발이 아니다
        H4, C4 = np.full(n, 100.0), np.full(n, 100.0)
        C4[50], H4[50] = 102.5, 102.5                                   # +2.5%: 3% 문턱에는 못 들고 2% 문턱에는 든다
        self.assertFalse(on.onset_mask(H4, np.full(n, 100.0), C4)[50])
        self.assertTrue(on.onset_mask(H4, np.full(n, 100.0), C4, rise=0.02)[50])
        H3, C3 = np.full(n, 100.0), np.full(n, 100.0)
        C3[50], H3[50] = 103.0, 103.0                                  # 정확히 +3% (100 × 1.03 = 103.00000000000001 이어도 닿은 것으로)
        self.assertTrue(on.onset_mask(H3, np.full(n, 100.0), C3)[50])
        self.assertFalse(on.onset_mask(H3, np.full(n, 100.0), C3)[:24].any())   # 앞 24봉이 다 없으면 출발이 아니다

    def test_hour_groups_use_the_latest_decision_cell_at_or_before_the_close(self):
        t = np.array([8, 12, 16])
        g = np.array([2, 1, -1])
        hg = on.hour_groups(g, t, 20)
        self.assertEqual(list(hg[:7]), [-1] * 7)                        # 종가 시각 7 이하에는 판단 칸이 없다
        self.assertEqual((int(hg[7]), int(hg[10]), int(hg[11]), int(hg[14]), int(hg[15])), (2, 2, 1, 1, -1))   # 봉 7 의 종가 시각 = 8
        self.assertEqual(int(hg[19]), -1)                               # 마지막 판단 칸 뒤


class Intervals(unittest.TestCase):
    def test_interval_values(self):
        n = 900
        C = np.full(n, 100.0)
        H, L = C + 1.0, C - 1.0
        val = np.full(n, 10.0)
        h = 850
        C[h], H[h], L[h] = 104.0, 105.0, 100.0
        val[h] = 100.0
        L[h - 2] = 97.0                                                 # 3 ~ 1시간 전 구간의 저점
        hb, hs, hv = np.full(n, 3.0), np.full(n, 7.0), np.ones(n)
        hs[h - 1] = 30.0
        hv[h - 30] = 0                                                  # 48 ~ 24시간 전에 체결 자료가 없는 시간
        cum = lambda x: np.concatenate(([0.0], np.cumsum(x)))
        v = on.interval_values(H, L, C, val, cum(val), cum(hb), cum(hs), cum(hv), h)
        iv = {name: k for k, (name, _a, _b) in enumerate(on.IVS)}
        vi = {key: k for k, (key, _n, _kind) in enumerate(on.VALS)}
        self.assertAlmostEqual(v[iv["72 ~ 48시간 전"], vi["vol"]], 1.0)             # 평소 10
        self.assertAlmostEqual(v[iv["출발 시간"], vi["vol"]], 10.0)
        self.assertAlmostEqual(v[iv["출발 시간"], vi["ret"]], 0.04)
        self.assertAlmostEqual(v[iv["출발 시간"], vi["rng"]], 5.0 / 104.0)
        self.assertAlmostEqual(v[iv["72 ~ 48시간 전"], vi["share"]], 0.3)
        self.assertTrue(np.isnan(v[iv["48 ~ 24시간 전"], vi["share"]]))              # 체결 자료가 빠진 구간
        self.assertTrue(np.isnan(v[iv["48 ~ 24시간 전"], vi["absorb"]]))
        self.assertAlmostEqual(v[iv["48 ~ 24시간 전"], vi["vol"]], 1.0)              # 1시간봉 값은 그대로 난다
        self.assertAlmostEqual(v[iv["3 ~ 1시간 전"], vi["low"]], 97.0 / 99.0 - 1)
        self.assertAlmostEqual(v[iv["바로 앞 1시간"], vi["low"]], 99.0 / 97.0 - 1)
        self.assertAlmostEqual(v[iv["바로 앞 1시간"], vi["sell"]], 3.0)
        self.assertEqual(v[iv["바로 앞 1시간"], vi["absorb"]], 1.0)                  # 매도 주도 ÷ 평소 ≥ 1 이고 수익 0% ≥ −1%
        self.assertEqual(v[iv["72 ~ 48시간 전"], vi["absorb"]], 0.0)                 # 매도 주도 ÷ 평소 0.7
        self.assertTrue(np.isnan(on.interval_values(H, L, C, val, cum(val), cum(hb), cum(hs), cum(hv), 700)).all())   # 앞 자료(792시간)가 모자람


class Judging(unittest.TestCase):
    def test_terciles_and_gap(self):
        v = np.arange(9, dtype=float)
        cuts = on.tercile_cuts(v)
        ter = on.tercile_of(np.append(v, np.nan), cuts, "x")
        self.assertEqual(list(ter), [0, 0, 0, 1, 1, 1, 2, 2, 2, -1])
        self.assertEqual(list(on.tercile_of(np.array([0.0, 1.0, np.nan]), (np.nan, np.nan), "r")), [0, 2, -1])     # 받아냄은 꺼짐 / 켜짐
        s = np.array([-1, -1, 0, 0, 0, 0, 1, 1, 1, 0], dtype=float)
        allm = np.ones(10, dtype=bool)
        self.assertAlmostEqual(on.tercile_gap(s, ter, allm, 1.0), 1.0 - (-2 / 3.0))
        self.assertAlmostEqual(on.tercile_gap(s, ter, allm, -1.0), -(1.0 - (-2 / 3.0)))                         # 이어짐 쪽이 작은 값이면 부호를 뒤집는다
        self.assertTrue(np.isnan(on.tercile_gap(s, ter, ter == 1, 1.0)))                                       # 위나 아래가 비면 낼 수 없다

    def test_center_and_plain_diff(self):
        v = np.array([1.0, 2.0, 9.0, np.nan, 4.0, 6.0])
        lab = np.array([1, 1, 1, 1, -1, -1])
        self.assertAlmostEqual(on.plain_diff(v, lab, "x"), 2.0 - 5.0)                                          # 중앙값의 차이
        self.assertAlmostEqual(on.plain_diff(np.array([1.0, 0.0, 1.0, 0.0]), np.array([1, 1, -1, -1]), "r"), 0.0)   # 받아냄은 켜진 몫의 차이
        self.assertTrue(np.isnan(on.plain_diff(v, np.zeros(6, dtype=int), "x")))

    def test_verdict_follows_the_preset_rule(self):
        """고문 판정 12/12 ③ F + ④ D: 이번 1년 두 절반과 그 전 해 모두에서 10%p 이상, 3분의 1 마다 사건 100 이상."""
        self.assertEqual(on.verdict([120, 110, 100], 0.10, 0.12, 0.10), on.OVER)
        self.assertEqual(on.OVER, "차이 기준을 넘음")                                               # 고문 판정 12/14 ② E: '통과' 라 부르지 않는다
        self.assertNotIn("통과", on.OVER + on.OVER_NOTE)
        self.assertIn("사건 99 < 100", on.verdict([120, 99, 130], 0.10, 0.12, 0.15))
        self.assertIn("앞 절반 +9.9%p < 10", on.verdict([120, 110, 100], 0.099, 0.12, 0.15))
        self.assertIn("그 전 해 +9.0%p < 10", on.verdict([120, 110, 100], 0.10, 0.12, 0.09))       # 부호가 같아도 10%p 에 못 미치면 탈락
        self.assertIn("그 전 해 -5.0%p < 10", on.verdict([120, 110, 100], 0.10, 0.12, -0.05))
        self.assertTrue(on.verdict([120, 110, 100], 0.10, 0.12, np.nan).startswith("보류"))          # 그 전 해 사건이 모자라 낼 수 없음

    def test_tercile_gap_needs_enough_events_when_asked(self):
        ter = np.array([0] * 5 + [1] * 5 + [2] * 5, dtype=np.int8)
        s = np.array([-1.0] * 5 + [0.0] * 5 + [1.0] * 5)
        allm = np.ones(15, dtype=bool)
        self.assertAlmostEqual(on.tercile_gap(s, ter, allm, 1.0, n_min=5), 2.0)
        self.assertTrue(np.isnan(on.tercile_gap(s, ter, allm, 1.0, n_min=6)))                         # 위 · 아래가 6개에 못 미침

    def test_pre_drop_before_first_touch(self):
        H = np.array([100.0, 101.0, 102.0, 105.5, 110.0])
        L = np.array([99.0, 97.0, 98.0, 101.0, 104.0])
        self.assertAlmostEqual(on.pre_drop(H, L, 100.0, 1, 0.05, n=4), 97.0 / 100.0 - 1)             # 봉 3 에서 +5% — 그 앞 봉(1 · 2)의 최저 97
        self.assertEqual(on.pre_drop(H, L, 100.0, 3, 0.05, n=2), 0.0)                                # 첫 봉에 닿음
        self.assertTrue(np.isnan(on.pre_drop(H, L, 100.0, 1, 0.20, n=4)))                            # 닿지 않음
        self.assertAlmostEqual(on.pre_drop(np.array([100.0, 105.0]), np.array([100.0, 96.0]), 100.0, 0, 0.05, n=2), 0.0)   # 정확히 +5%: 닿은 봉의 저가는 넣지 않는다

    def test_prior_year_reads_held_files_too_and_only_its_tick_group(self):
        self.assertEqual(on.flow_files_for(False), ("hour_flows.npz", "hour_flows_lift.npz"))
        for f in on.flow_files_for(False):                                                           # 이미 갖고 있던 날(2025-10-01 뒤)은 이 파일들에 있다 — 그 전 해도 읽어야 한다
            self.assertIn(f, on.flow_files_for(True))
        self.assertIn("hour_flows_prior.npz", on.flow_files_for(True))
        fv = np.ones((len(on.IVS), len(on.VALS)))
        self.assertTrue(np.isfinite(on.mask_prior_ticks(fv.copy(), 1)).all())                        # 31 ~ 100위: 체결 값 그대로
        cut = on.mask_prior_ticks(fv.copy(), 2)
        for k, v in enumerate(on.VALS):
            self.assertEqual(bool(np.isnan(cut[:, k]).all()), v[0] in ("share", "sell", "absorb"))   # 그 밖: 체결이 드는 값만 지움
            self.assertEqual(bool(np.isfinite(cut[:, k]).all()), v[0] not in ("share", "sell", "absorb"))

    def test_days_skipped_as_already_held_still_give_tick_values(self):
        """고문 판정 12/14 ② E 1: need 단계가 '있음' 으로 뺀 날(이미 갖고 있던 흐름 파일의 날)에 걸린 그 전 해 사건의 체결 값이 nan 이 아니다."""
        import tempfile
        from pathlib import Path
        d0, nh = 20000, 24 * 45                                                                    # 첫 날(1970-01-01 부터의 날 수), 45일치 1시간봉
        held, fresh = d0 + 40, d0 + 39                                                             # 갖고 있던 날 · 새로 받은 날
        coins, one = np.array(["KRW-AAA"]), np.zeros(1, dtype=np.int64)
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            np.savez(out / "hour_flows.npz", coins=coins, ci=one, day=np.array([held]), hb=np.full((1, 24), 3.0), hs=np.full((1, 24), 1.0))
            np.savez(out / "hour_flows_prior.npz", coins=coins, ci=one, day=np.array([fresh]), hb=np.full((1, 24), 1.0), hs=np.full((1, 24), 1.0))
            both = on.load_flows(out, on.flow_files_for(True))
            only_new = on.load_flows(out, on.FLOWS_PRIOR)                                           # #660 이 읽던 것
            self.assertEqual(on.load_flows(out, ("no_such_file.npz",)), {})
        self.assertEqual(sorted(r[0] for r in both["KRW-AAA"]), [fresh, held])
        Hc, Lc, Cc = np.full(nh, 101.0), np.full(nh, 99.0), np.full(nh, 100.0)
        val_h = np.ones(nh)
        cumV = np.concatenate(([0.0], np.cumsum(val_h)))
        h = 40 * 24 + 12                                                                           # 갖고 있던 날의 12시 — 6 ~ 3시간 전(봉 h − 6 … h − 4)이 그 날 안에 든다
        k = [i for i, iv in enumerate(on.IVS) if (iv[1], iv[2]) == (6, 3)][0]
        share = [v[0] for v in on.VALS].index("share")
        fv = on.interval_values(Hc, Lc, Cc, val_h, cumV, *on.cum_flows(both["KRW-AAA"], d0 * 24, nh), h)
        self.assertAlmostEqual(fv[k, share], 0.75)                                                 # 3 ÷ (3 + 1): 값이 있다
        self.assertTrue(np.isfinite(fv[k, [v[0] for v in on.VALS].index("sell")]))
        fv0 = on.interval_values(Hc, Lc, Cc, val_h, cumV, *on.cum_flows(only_new["KRW-AAA"], d0 * 24, nh), h)
        self.assertTrue(np.isnan(fv0[k, share]))                                                   # 새로 받은 파일만 읽으면 그 사건의 값이 빠진다(고친 빠뜨림)
        k24 = [i for i, iv in enumerate(on.IVS) if (iv[1], iv[2]) == (24, 12)][0]
        self.assertAlmostEqual(fv[k24, share], (12 * 1.0 + 0 * 3.0) / (12 * 2.0 + 0 * 4.0))        # 24 ~ 12시간 전은 새로 받은 날(봉 h − 24 … h − 13)에 든다: 두 파일이 이어진다

    def test_boot_pm_is_repeatable_and_needs_weeks(self):
        rng = np.random.default_rng(0)
        v = rng.normal(size=200)
        weeks = np.repeat(np.arange(20), 10)
        a = on.boot_pm(weeks, lambda ii: float(np.mean(v[ii])), n_boot=50)
        self.assertEqual(a, on.boot_pm(weeks, lambda ii: float(np.mean(v[ii])), n_boot=50))                    # 씨앗이 고정돼 같은 값
        self.assertGreater(a, 0)
        self.assertTrue(np.isnan(on.boot_pm(np.repeat(np.arange(4), 5), lambda ii: 1.0, n_boot=50)))           # 묶음 5개 미만

    def test_screen_finds_a_planted_effect_and_little_in_noise(self):
        rng = np.random.default_rng(1)
        n = 1500
        F = rng.normal(size=(n, len(on.IVS), len(on.VALS)))
        F[:, :, 6] = (F[:, :, 6] > 0).astype(float)                    # 받아냄 칸은 0 / 1
        part = np.where(np.arange(n) < 600, 0, np.where(np.arange(n) < 1200, 1, 2))
        week = np.arange(n) // 25
        noise = rng.choice([-1.0, 0.0, 1.0], size=n)
        planted = np.where(F[:, 7, 0] + 0.4 * rng.normal(size=n) > 0, 1.0, -1.0)   # 출발 시간의 거래대금이 클수록 이어진다
        Fp = rng.normal(size=(600, len(on.IVS), len(on.VALS)))           # 그 전 해: 같은 이어짐을 심은 것과 아무것도 없는 것
        Fp[:, :, 6] = (Fp[:, :, 6] > 0).astype(float)
        sp_planted = np.where(Fp[:, 7, 0] + 0.4 * rng.normal(size=600) > 0, 1.0, -1.0)
        sp_noise = rng.choice([-1.0, 0.0, 1.0], size=600)
        sel, ok, hold = on.screen_count(F, planted, part, week, n_boot=60, Fp=Fp, sp=sp_planted)
        self.assertGreaterEqual(ok, 1)                                  # 이번 1년과 그 전 해에 다 심어 둔 이어짐은 통과한다
        sel1, ok1, hold1 = on.screen_count(F, planted, part, week, n_boot=60, Fp=Fp, sp=sp_noise)
        self.assertEqual(sel1, sel)                                     # 고르기는 이번 1년만으로 한다
        self.assertLess(ok1, ok)                                        # 그 전 해에 이어짐이 없으면 통과가 준다
        sel2, ok2, hold2 = on.screen_count(F, planted, part, week, n_boot=60)
        self.assertEqual(ok2, 0)                                        # 그 전 해 자료가 없으면 통과는 없고,
        self.assertGreaterEqual(hold2, 1)                               # 이번 1년 조건을 채운 값은 보류로 남는다
        sel0, ok0, _ = on.screen_count(F, noise, part, week, n_boot=60, Fp=Fp, sp=sp_noise)
        self.assertEqual(ok0, 0)                                        # 아무 이어짐이 없으면 통과가 없다


if __name__ == "__main__":
    unittest.main()
