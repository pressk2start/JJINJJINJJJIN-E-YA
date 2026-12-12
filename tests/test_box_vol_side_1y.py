# -*- coding: utf-8 -*-
"""box_vol_side_1y.py(고문 판정 12/12 ① E) 검사 — 1시간봉 잇기, 줄 나누기, 박스 지속, 먼저 닿음 점수, 미리 정한 통과 기준."""
import os
import sys
import tempfile
import unittest
import zipfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12"))
import box_vol_side_1y as bv  # noqa: E402


class Candles(unittest.TestCase):
    def test_merge_keeps_old_rows_and_adds_only_later_hours(self):
        old = [[10, 1, 1, 1, 1, 5.0], [11, 2, 2, 2, 2, 6.0]]
        new = [[11, 9, 9, 9, 9, 9.0], [12, 3, 3, 3, 3, 7.0], [13, 4, 4, 4, 4, 8.0], [14, 5, 5, 5, 5, 9.0]]
        out = bv.merge_rows(old, new, cut=12, end=14)
        self.assertEqual([r[0] for r in out], [10, 11, 12, 13])       # 끝(14) 앞까지
        self.assertEqual(out[1], old[1])                               # 옛 줄은 그대로(새로 받은 11시로 덮지 않는다)


class Flows(unittest.TestCase):
    def test_hour_file_and_zero_days(self):
        day = 20605
        t0 = day * 86400000
        rows = ["seq,timestamp,volume,price,ask_bid",
                "1,%d,2,100,BID" % (t0 + 1000),
                "2,%d,1,105,ASK" % (t0 + 30000),
                "3,%d,1,99,BID" % (t0 + 3600000 + 5000),
                "4,%d,1,500,BID" % (t0 - 1000)]                        # 그 날 밖
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "KRW-TEST_20260601.zip")
            with zipfile.ZipFile(p, "w") as zz:
                zz.writestr("x.csv", "\n".join(rows) + "\n")
            hb, hs = bv.hour_file((p, day))
            self.assertIsNone(bv.hour_file((p + "x", day)))
        self.assertEqual((hb[0], hs[0], hb[1], hb.sum() + hs.sum()), (200.0, 105.0, 99.0, 404.0))
        h0 = day * 24 - 24
        b, s, v = bv.coin_flows(np.array([day]), hb[None, :], hs[None, :], [0], h0, 96, zero_days=[day + 1])
        self.assertEqual((b[24], s[24], b[25]), (200.0, 105.0, 99.0))
        self.assertTrue(v[24:72].all())                                # 파일이 있는 날 + 거래가 없던 날(체결 0)
        self.assertFalse(v[:24].any() or v[72:].any())


class Rows(unittest.TestCase):
    def test_row_masks_split_needs_flow(self):
        base = np.array([1, 1, 1, 1, 1, 1, 0], dtype=bool)
        box = np.array([1, 1, 1, 1, 1, 0, 1], dtype=bool)
        q3 = np.array([0.5, 1.5, 2.0, 3.0, 4.0, 5.0, 5.0])
        nr = np.array([0.0, 0.0, -0.2, 0.1, np.nan, 0.0, 0.0])
        med = np.array([0.0, 0.0, -0.1, -0.1, 0.0, 0.0, 0.0])
        m, nosplit = bv.row_masks(base, box, q3, nr, med)
        self.assertEqual(list(np.flatnonzero(m["ctrl"])), [0])
        self.assertEqual(list(np.flatnonzero(m["mid"])), [1])
        self.assertEqual(list(np.flatnonzero(m["big"])), [2, 3, 4])    # 박스가 아니거나 무리 밖이면 빠진다
        self.assertEqual(list(np.flatnonzero(m["absorb"])), [2])       # 순매수 비율 ≤ 중앙값
        self.assertEqual(list(np.flatnonzero(m["buy"])), [3])
        self.assertEqual(nosplit, 1)                                   # 순매수 비율이 없는 칸

    def test_run_length(self):
        self.assertEqual(list(bv.run_length(np.array([0, 1, 1, 0, 1, 1, 1], dtype=bool))), [0, 1, 2, 0, 1, 2, 3])


class Judging(unittest.TestCase):
    def ev(self, firsts):
        return [{"day": 20000 + 7 * k, "f": {0.10: f, 0.05: f}} for k, f in enumerate(firsts)]

    def test_first_score(self):
        up, dn, same, m, se = bv.first_score(self.ev(["up"] * 4 + ["dn"] * 2 + ["same"] + ["none"] * 3), 0.10)
        self.assertAlmostEqual(up, 0.4)
        self.assertAlmostEqual(dn, 0.2)
        self.assertAlmostEqual(same, 0.1)
        self.assertAlmostEqual(m, 0.2)                                  # 오름 − 내림
        self.assertTrue(np.isfinite(se))
        self.assertTrue(all(np.isnan(v) for v in bv.first_score([], 0.10)))

    def test_verdict_follows_the_preset_rule(self):
        self.assertEqual(bv.verdict(150, 0.06, 0.05, 40, 40, 0.01), "통과")
        self.assertTrue(bv.verdict(150, 0.06, 0.05, 10, 40, -0.30).startswith("통과(새 날짜 미확인"))   # 사건 30 미만이면 그 조건은 보지 못함
        self.assertIn("사건 99 < 100", bv.verdict(99, 0.06, 0.06, 40, 40, 0.01))
        self.assertIn("뒤 절반", bv.verdict(150, 0.06, 0.049, 40, 40, 0.01))
        self.assertIn("뒤집힘", bv.verdict(150, 0.06, 0.06, 40, 40, -0.01))
        self.assertIn("낼 수 없음", bv.verdict(150, np.nan, 0.06, 40, 40, 0.01))

    def test_part_of(self):
        ev = [{"part": 0}, {"part": 1}, {"part": 1}, {"part": 2}]
        self.assertEqual([len(bv.part_of(ev, p)) for p in range(4)], [3, 1, 2, 1])


if __name__ == "__main__":
    unittest.main()
