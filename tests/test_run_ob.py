# -*- coding: utf-8 -*-
"""호가 연구를 끝까지 돌리는 명령(scalp/research/reports/orderbook_rebound_2026-12/run_ob.py) 검사 — 답 규칙과, 손으로 만든 폴더로 탐색 → 검증."""
import csv
import datetime as dt
import gzip
import importlib.util
import json
import math
import os
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("run_ob", os.path.join(HERE, "..", "scalp", "research", "reports", "orderbook_rebound_2026-12", "run_ob.py"))
run_ob = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_ob)
UTC = dt.timezone.utc
MK = ("KRW-AAA", "KRW-BBB")


def ob(ts, code, bsz, asz=1000.0):
    u = [{"bid_price": 1000.0 - i, "ask_price": 1001.0 + i, "bid_size": bsz, "ask_size": asz} for i in range(15)]
    return {"type": "orderbook", "code": code, "timestamp": ts - 5, "total_bid_size": 30 * bsz, "total_ask_size": 30 * asz, "orderbook_units": u, "recv_ts": ts}


def tr(ts, code, price, bid, sid):
    return {"type": "trade", "code": code, "timestamp": ts, "trade_timestamp": ts, "trade_price": price, "trade_volume": 1.0, "ask_bid": "BID",
            "sequential_id": sid, "best_bid_price": bid, "best_ask_price": price, "recv_ts": ts + 5}


def make_folder(root, first_day, days, gap_day=None):
    """날마다 사건 4건(두 종목 × 02:00·06:00). 절반은 매수 잔량이 세 배이고 그 뒤 오른다, 나머지는 내린다. → 사건 수"""
    idx, n, sid = [], 0, 0
    for k in range(days):
        day = first_day + dt.timedelta(days=k)
        tlines = []
        for mi_, mk in enumerate(MK):
            for hi, hour in enumerate((2, 6)):
                t0 = int(dt.datetime.combine(day, dt.time(hour), tzinfo=UTC).timestamp() // 60)
                end = (t0 + 1) * 60000
                good = (mi_ + hi + k) % 2 == 0
                name = "%s_%s.jsonl.gz" % (mk, dt.datetime.fromtimestamp(t0 * 60, tz=UTC).strftime("%Y%m%dT%H%M"))
                with gzip.open(os.path.join(root, name), "wt", encoding="utf-8") as g:
                    for t in range(end - 1830000, end + 3600000 + 1, 12000):
                        g.write(json.dumps(ob(t, mk, 3000.0 if good else 1000.0), separators=(",", ":")) + "\n")
                idx.append([mk, dt.datetime.fromtimestamp(t0 * 60, tz=UTC).strftime("%Y-%m-%d %H:%M"), "-0.04", "", "", 0, 0, 0, 0, 0, "", "", "", name])
                after = end + 3600000 + 1000
                for price, bid in ((1040.0, 1039.0),) if good else ((975.0, 974.0),):
                    sid += 1
                    tlines.append(tr(after, mk, price, bid, sid))
                sid += 1
                tlines.append(tr(after + 60000, mk, 1001.0, 1000.0, sid))
                n += 1
        if gap_day == k:
            tlines += [{"_meta": "disconnect", "recv_ts": tlines[0]["recv_ts"] - 1000}, {"_meta": "connect", "recv_ts": tlines[0]["recv_ts"] - 500, "gap_since_last_disconnect_ms": 500}]
        with gzip.open(os.path.join(root, "trades_%s.jsonl.gz" % day.isoformat()), "wt", encoding="utf-8") as g:
            for m in sorted(tlines, key=lambda x: x["recv_ts"]):
                g.write(json.dumps(m, separators=(",", ":")) + "\n")
    with open(os.path.join(root, "index.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["market", "events_t0_utc", "events_r15", "start_utc", "end_utc", "lines", "trade", "orderbook", "meta", "disconnects", "first_recv_utc", "last_recv_utc", "missing_hour_files", "file"])
        w.writerows(idx)
    return n


class Labels(unittest.TestCase):
    def test_target_sits_on_the_tick_grid_at_or_above_the_raw_target(self):
        self.assertEqual(run_ob.target_price(1000.0, 0.02), 1020.0)
        self.assertEqual(run_ob.target_price(998.5, 0.02), 1019.0)            # 1018.47 → 한 칸(1원) 위로
        self.assertAlmostEqual(run_ob.target_price(68.0, 0.02), 69.4)         # 69.36 → 한 칸 0.1원
        self.assertAlmostEqual(run_ob.target_price(68.0, 0.03), 70.1)         # 70.04 → 70.1

    def test_a_print_at_the_target_is_not_a_fill_but_a_print_above_is(self):
        px, bid = np.array([1005.0, 1020.0, 1020.0]), np.array([1004.0, 1019.0, 1019.0])
        y, g = run_ob.label(1000.0, px, bid, 0.02)
        self.assertEqual(y, 0)                                                # 목표가와 같은 가격만 찍힘 → 미도달, 마지막 줄의 매수 1호가에 판다
        self.assertAlmostEqual(g, 1019.0 / 1000.0 - 1)
        self.assertEqual(run_ob.label(1000.0, px, bid, 0.02, touch=True)[0], 1)               # 참고 답: 닿으면 체결
        y, g = run_ob.label(1000.0, np.append(px, 1021.0), np.append(bid, 1020.0), 0.02)
        self.assertEqual((y, round(g, 9)), (1, 0.02))                         # 목표가보다 높은 체결 → 목표가에 팔림

    def test_the_stop_sells_at_the_best_bid_of_that_line(self):
        px, bid = np.array([995.0, 980.0, 1030.0]), np.array([994.0, 977.0, 1029.0])
        y, g = run_ob.label(1000.0, px, bid, 0.02)
        self.assertEqual(y, -1)                                               # 손절가(980) 이하 첫 체결이 먼저
        self.assertAlmostEqual(g, 977.0 / 1000.0 - 1)                         # 체결가가 아니라 그 줄의 매수 1호가
        self.assertEqual(run_ob.label(1000.0, px[::-1].copy(), bid[::-1].copy(), 0.02)[0], 1)  # 순서가 바뀌면 +X 먼저
        self.assertEqual(run_ob.label(1000.0, np.zeros(0), np.zeros(0), 0.02)[0], -9)
        self.assertEqual(run_ob.label(float("nan"), px, bid, 0.02)[0], -9)

    def test_first_print_reference(self):
        y, g = run_ob.label_first_print(np.array([1000.0, 1021.0]), 0.02, 0.003)
        self.assertEqual((y, round(g, 9)), (1, 0.017))
        y, g = run_ob.label_first_print(np.array([1000.0, 979.0]), 0.02, 0.003)
        self.assertEqual((y, round(g, 9)), (-1, round(-0.021 - 0.003, 9)))


class EndToEnd(unittest.TestCase):
    def test_explore_then_validate_on_a_made_up_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            ex, va, out = (os.path.join(tmp, d) for d in ("explore", "validate", "out"))
            os.makedirs(ex); os.makedirs(va)
            n1 = make_folder(ex, dt.date(2026, 12, 3), 21, gap_day=4)
            n2 = make_folder(va, dt.date(2026, 12, 24), 21)
            self.assertEqual((n1, n2), (84, 84))
            run_ob.print = lambda *a, **k: None
            run_ob.main(["explore", ex, out, "--perm", "200", "--placebo", "0"])
            rep = open(os.path.join(out, "report.md"), encoding="utf-8").read()
            self.assertIn("사건 84건, 21일", rep)
            self.assertIn("답 없음(체결 파일 없음·끊김)", rep)                 # 끊김이 걸친 날의 판단 시점은 빠지고 이유가 남는다
            cands = json.load(open(os.path.join(out, "candidates.json"), encoding="utf-8"))["candidates"]
            self.assertTrue(1 <= len(cands) <= 3)
            self.assertEqual(len({c["family"] for c in cands}), len(cands))   # 같은 갈래에서는 하나만
            top = cands[0]
            self.assertEqual(top["direction"], "클수록 +")
            self.assertGreater(top["explore"]["once_mean"], 0.02)             # 오른 사건만 고르면 목표가(+2% 남짓)에 팔린다
            self.assertLess(top["explore"]["p"], 0.01)
            self.assertGreaterEqual(top["explore"]["blocks"][0], 5)
            run_ob.main(["validate", va, out, "--candidates", os.path.join(out, "candidates.json"), "--perm", "200"])
            val = open(os.path.join(out, "validate.md"), encoding="utf-8").read()
            self.assertIn("**합격**", val)
            self.assertIn("p 기준 = 0.05 ÷ %d" % len(cands), val)
            # 답을 뒤집은 검증 폴더에서는 불합격이어야 한다
            for f in os.listdir(va):
                if f.startswith("trades_"):
                    rows = [json.loads(x) for x in gzip.open(os.path.join(va, f), "rt", encoding="utf-8")]
                    for r in rows:
                        if r["trade_price"] == 1040.0:
                            r["trade_price"], r["best_bid_price"] = 975.0, 974.0
                        elif r["trade_price"] == 975.0:
                            r["trade_price"], r["best_bid_price"] = 1040.0, 1039.0
                    with gzip.open(os.path.join(va, f), "wt", encoding="utf-8") as g:
                        g.write("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows))
            run_ob.main(["validate", va, os.path.join(tmp, "out2"), "--candidates", os.path.join(out, "candidates.json"), "--perm", "200"])
            val2 = open(os.path.join(tmp, "out2", "validate.md"), encoding="utf-8").read()
            self.assertNotIn("**합격**", val2)


if __name__ == "__main__":
    unittest.main()
