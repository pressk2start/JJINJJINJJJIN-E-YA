# -*- coding: utf-8 -*-
"""체결 가공 자료 점검(tick_audit_1y.py, 고문 판정 12/11 ⑧ D) 검사 — 원파일 세기와 비율 요약."""
import io
import os
import sys
import tempfile
import unittest
import zipfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "research", "reports", "short_rise_2026-12"))
import tick_audit_1y as TA  # noqa: E402

try:
    import pandas  # noqa: F401
    READERS = (False, True)                                                         # csv 모듈과 pandas 둘 다로 읽어 같은지 본다
except ImportError:
    READERS = (False,)


class ScanFile(unittest.TestCase):
    def test_counts_sides_outside_rows_and_duplicates(self):
        day0 = 20605 * 86400000                                                     # 2026-06-01 00:00 UTC (밀리초)
        rows = ["seq,timestamp,volume,price,ask_bid",
                "1,%d,2,100,BID" % (day0 + 1000),
                "2,%d,1,200,ASK" % (day0 + 60000),
                "2,%d,1,200,ASK" % (day0 + 60001),                                 # 같은 seq 가 다시
                "3,%d,1,300," % (day0 + 120000),                                   # 빈 값
                "4,%d,1,400,XYZ" % (day0 + 180000),                                # 그 밖의 값
                "5,%d,1,500,BID" % (day0 - 1000),                                  # 그 날 밖(앞날)
                "6,%d,0,600,BID" % (day0 + 240000)]                                # 수량 0
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "KRW-TEST_20260601.zip")
            with zipfile.ZipFile(p, "w") as zz:
                zz.writestr("KRW-TEST_20260601.csv", "\n".join(rows) + "\n")
            for use_pandas in READERS:
                with self.subTest(use_pandas=use_pandas):
                    x = TA.scan_file(p, use_pandas)
                    self.assertEqual((x["coin"], x["day"], x["rows"]), ("KRW-TEST", 20605, 7))
                    self.assertEqual((x["bid"], x["ask"], x["nan"], x["other"]), (3, 2, 1, 1))
                    self.assertEqual((x["outside"], x["dupseq"], x["nonpos"]), (1, 1, 1))
                    self.assertAlmostEqual(x["val"], 200 + 200 + 200 + 300 + 400 + 0)          # 그 날 안의 Σ 가격 × 수량
                    self.assertAlmostEqual(x["val_bid"], 200 + 0)                              # 그 날 안의 BID 만

    def test_unreadable_file_is_none(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "KRW-TEST_20260601.zip")
            with open(p, "wb") as f:
                f.write(b"not a zip")
            for use_pandas in READERS:
                self.assertIsNone(TA.scan_file(p, use_pandas))


class Summarize(unittest.TestCase):
    def test_percentiles_and_threshold_counts(self):
        n, p, over = TA.summarize([1.0, 1.0005, 1.02, 0.9, np.nan])
        self.assertEqual(n, 4)
        self.assertEqual(over, (2, 2, 1))                                          # > 0.1% 둘(1.0005 는 0.05%), > 1% 둘, > 5% 하나
        self.assertAlmostEqual(p[1], 1.00025)


if __name__ == "__main__":
    unittest.main()
