# -*- coding: utf-8 -*-
"""box_buy_wide_1y.py(31위 밖, 고문 판정 12/11 ⑧ B-3) 검사 — 받을 날, 체결 파일 → 분 고가·저가, 분 이어 붙이기, 1시간봉 결과."""
import os
import sys
import tempfile
import unittest
import zipfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12"))
import box_buy_event_1y as bb  # noqa: E402
import box_buy_wide_1y as bw  # noqa: E402


class CellDays(unittest.TestCase):
    def test_window_after_and_history(self):
        a = 100 * 24 + 8                                       # 100일째 08시 판단
        s = bw.cell_days(a, 72, after=72, hist=720)
        self.assertEqual(min(s), (a - 72 - 720) // 24)          # 앞 30일 + 창
        self.assertEqual(max(s), (a + 71) // 24)                # 뒤 72시간의 마지막 시간이 든 날
        self.assertEqual(len(s), max(s) - min(s) + 1)


class MinuteFile(unittest.TestCase):
    def test_hourly_values_and_minute_high_low(self):
        day = 20605
        t0 = day * 86400000
        rows = ["seq,timestamp,volume,price,ask_bid",
                "1,%d,2,100,BID" % (t0 + 1000),                 # 0분
                "2,%d,1,105,ASK" % (t0 + 30000),                # 0분
                "3,%d,1,99,BID" % (t0 + 3600000 + 5000),        # 60분(1시)
                "4,%d,1,500,BID" % (t0 - 1000)]                 # 그 날 밖 → 뺀다
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "KRW-TEST_20260601.zip")
            with zipfile.ZipFile(p, "w") as zz:
                zz.writestr("x.csv", "\n".join(rows) + "\n")
            hb, hs, mh, ml = bw.minute_file((p, day))
        self.assertEqual((hb[0], hs[0], hb[1]), (200.0, 105.0, 99.0))
        self.assertEqual((float(mh[0]), float(ml[0]), float(mh[60])), (105.0, 100.0, 99.0))
        self.assertTrue(np.isnan(mh[1]) and np.isnan(ml[2]))    # 체결 없는 분은 nan
        self.assertEqual(hb.sum() + hs.sum(), 200 + 105 + 99)


class SliceAndHourly(unittest.TestCase):
    def test_minute_slice_spans_days_and_needs_all_files(self):
        MH = np.arange(3 * 1440, dtype=np.float32).reshape(3, 1440)
        ML = MH - 1
        at = {10: 0, 11: 1, 12: 2}
        hi, lo = bw.minute_slice(MH, ML, at, 10 * 24 + 20, 6)   # 10일 20시부터 6시간 → 11일 02시까지
        self.assertEqual(len(hi), 360)
        self.assertEqual((hi[0], hi[-1]), (20 * 60, 1440 + 2 * 60 - 1))
        self.assertIsNone(bw.minute_slice(MH, ML, {10: 0, 12: 2}, 10 * 24 + 20, 6))

    def test_outcome_on_hourly_bars_and_empty_horizon(self):
        Hh = np.array([101, 104, np.nan, 108, 100, 100], dtype=float)
        Lh = np.array([99, 96, np.nan, 100, 100, 100], dtype=float)
        o = bb.outcome(Hh, Lh, 100.0, 0, horizons=(1, 6), minfrac=0.0, per_hour=1)
        self.assertAlmostEqual(o[6]["up"], 0.08)
        self.assertAlmostEqual(o[6][("u", 0.05)], 4.0)          # 넷째 시간에 +5%
        self.assertAlmostEqual(o[6][("u", 0.03)], 2.0)
        self.assertAlmostEqual(o[6][("d", 0.03)], 2.0)
        self.assertEqual(o[6][("f", 0.05)], "up")
        e = bb.outcome(np.full(2, np.nan), np.full(2, np.nan), 100.0, 0, horizons=(1,), minfrac=0.0, per_hour=1)[1]
        self.assertEqual((e["up"], e["dn"], e[("f", 0.05)]), (0.0, 0.0, "none"))   # 체결이 없으면 사는 값에 머문 것
        self.assertIsNone(bb.outcome(np.full(60, np.nan), np.full(60, np.nan), 100.0, 0, horizons=(1,))[1])   # 1분봉(90% 조건)은 값 없음


if __name__ == "__main__":
    unittest.main()
