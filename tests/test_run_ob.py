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


def beat_lines(a, b):
    """녹화기의 하트비트(60초마다) — 이 줄이 이어져야 자료가 살아 있는 것으로 본다."""
    return [{"_meta": "heartbeat", "recv_ts": t} for t in range(a, b + 1, 60000)]


def day_beats(day):
    a = int(dt.datetime.combine(day, dt.time(), tzinfo=UTC).timestamp() * 1000)
    return beat_lines(a, a + 86400000 - 1)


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
                    rows = [ob(t, mk, 3000.0 if good else 1000.0) for t in range(end - 1830000, end + 3600000 + 1, 12000)] + beat_lines(end - 1830000, end + 3600000)
                    for m in sorted(rows, key=lambda x: x["recv_ts"]):
                        g.write(json.dumps(m, separators=(",", ":")) + "\n")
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
            for m in sorted(tlines + day_beats(day), key=lambda x: x["recv_ts"]):
                g.write(json.dumps(m, separators=(",", ":")) + "\n")
    with open(os.path.join(root, "index.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["market", "events_t0_utc", "events_r15", "start_utc", "end_utc", "lines", "trade", "orderbook", "meta", "disconnects", "first_recv_utc", "last_recv_utc", "missing_hour_files", "file"])
        w.writerows(idx)
    return n


def make_small_folder(root, first_day, days, flip=False):
    """구간마다 작은 급락 5번(150초마다 1.2% 씩 내림). 매수 잔량이 세 배인 구간은 그 뒤 오르고 나머지는 내린다(flip 이면 반대). → 구간 수"""
    idx, sid, n = [], 0, 0
    for k in range(days):
        day = first_day + dt.timedelta(days=k)
        tlines = []
        for mi_, mk in enumerate(MK):
            for hi, hour in enumerate((2, 6)):
                t0 = int(dt.datetime.combine(day, dt.time(hour), tzinfo=UTC).timestamp() // 60)
                end = (t0 + 1) * 60000
                good = (mi_ + hi + k) % 2 == 0
                name = "%s_%s.jsonl.gz" % (mk, dt.datetime.fromtimestamp(t0 * 60, tz=UTC).strftime("%Y%m%dT%H%M"))
                drops = [end + 1200000 + i * 150000 for i in range(5)]
                with gzip.open(os.path.join(root, name), "wt", encoding="utf-8") as g:
                    rows = beat_lines(end - 1830000, drops[-1] + 60000)
                    for t in range(end - 1830000, drops[-1] + 60000, 12000):
                        lvl = 1000.0 - 12.0 * sum(1 for x in drops if t >= x)
                        u = [{"bid_price": lvl - i, "ask_price": lvl + 1 + i, "bid_size": 3000.0 if good else 1000.0, "ask_size": 1000.0} for i in range(15)]
                        rows.append({"type": "orderbook", "code": mk, "timestamp": t - 5, "total_bid_size": 90000.0, "total_ask_size": 30000.0, "orderbook_units": u, "recv_ts": t})
                    for m in sorted(rows, key=lambda x: x["recv_ts"]):
                        g.write(json.dumps(m, separators=(",", ":")) + "\n")
                idx.append([mk, dt.datetime.fromtimestamp(t0 * 60, tz=UTC).strftime("%Y-%m-%d %H:%M"), "-0.04", "", "", 0, 0, 0, 0, 0, "", "", "", name])
                sid += 1
                up = good != flip
                tlines.append(tr(drops[-1] + 30000, mk, 1015.0 if up else 900.0, 1014.0 if up else 899.0, sid))
                n += 1
        with gzip.open(os.path.join(root, "trades_%s.jsonl.gz" % day.isoformat()), "wt", encoding="utf-8") as g:
            for m in sorted(tlines + day_beats(day), key=lambda x: x["recv_ts"]):
                g.write(json.dumps(m, separators=(",", ":")) + "\n")
    with open(os.path.join(root, "index.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["market", "events_t0_utc", "events_r15", "start_utc", "end_utc", "lines", "trade", "orderbook", "meta", "disconnects", "first_recv_utc", "last_recv_utc", "missing_hour_files", "file"])
        w.writerows(idx)
    return n


class SmallDrops(unittest.TestCase):
    def test_a_one_percent_drop_inside_sixty_seconds_is_found_once(self):
        F = run_ob.F
        rt = np.arange(0, 600000, 1000)
        mid = np.full(len(rt), 100.0)
        mid[100:] = 98.9                                   # 100초에 −1.1%
        mid[130:] = 97.7                                   # 30초 뒤 또 −1.2% — 앞 것에서 120초가 안 지났다
        mid[400:] = 96.5                                   # 400초에 다시 −1.2%
        self.assertEqual(F.small_drops(rt, mid), [100000, 400000])
        slow = 100.0 * (1 - 0.01 * rt / 300000.0)          # 5분에 걸쳐 1% — 60초 안으로는 0.2% 뿐
        self.assertEqual(F.small_drops(rt, slow), [])
        self.assertEqual(F.small_drops(rt, np.where(rt >= 100000, 99.05, 100.0)), [])      # −0.95% 는 아니다

    def test_small_drops_are_screened_as_their_own_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            ex, va, vb, out = (os.path.join(tmp, d) for d in ("explore", "validate", "flipped", "out"))
            for d in (ex, va, vb):
                os.makedirs(d)
            self.assertEqual(make_small_folder(ex, dt.date(2026, 12, 3), 21), 84)
            make_small_folder(va, dt.date(2026, 12, 24), 21)
            make_small_folder(vb, dt.date(2026, 12, 24), 21, flip=True)
            run_ob.print = lambda *a, **k: None
            run_ob.main(["explore", ex, out, "--kinds", "small", "--perm", "200", "--placebo", "0"])
            rep = open(os.path.join(out, "report_small.md"), encoding="utf-8").read()
            self.assertIn("사건 420건, 21일, 판단 시점 420개", rep)       # 구간마다 5번, 판단 시점은 그 순간 하나
            self.assertIn("±2% · 60분(주), ±1% · 10분(참고)", rep)
            self.assertFalse(os.path.exists(os.path.join(out, "report.md")))                 # 급락 사건 쪽은 돌리지 않았다
            cj = json.load(open(os.path.join(out, "candidates_small.json"), encoding="utf-8"))
            self.assertEqual(cj["kind"], "small")
            self.assertTrue(1 <= len(cj["candidates"]) <= 3)
            top = cj["candidates"][0]                     # 값이 둘뿐인 지표(16 ~ 30단 쏠림 등)만 토막마다 30행을 채워 통과한다
            self.assertEqual(top["x"], "x2")              # 주 답만 후보가 된다
            self.assertGreater(top["explore"]["once_mean"], 0.019)
            self.assertGreaterEqual(top["explore"]["blocks"][0], 5)
            run_ob.main(["validate", va, out, "--candidates", os.path.join(out, "candidates_small.json"), "--perm", "200"])
            self.assertIn("**합격**", open(os.path.join(out, "validate_small.md"), encoding="utf-8").read())
            run_ob.main(["validate", vb, os.path.join(tmp, "out2"), "--candidates", os.path.join(out, "candidates_small.json"), "--perm", "200"])
            self.assertNotIn("**합격**", open(os.path.join(tmp, "out2", "validate_small.md"), encoding="utf-8").read())


class Rules(unittest.TestCase):
    def test_bins_are_set_per_coin_so_a_coin_label_cannot_pass(self):
        # 종목 A 는 절반이 오르고 B·C 는 늘 내린다. 지표는 종목마다 수준만 다르고(A 10 근처, B·C 20 근처) 종목 안에서는 답과 무관하다.
        rng = np.random.default_rng(3)
        ne, nj = 60, 61
        mk = ["KRW-AAA"] * 25 + ["KRW-BBB"] * 25 + ["KRW-CCC"] * 10
        t0 = [int(dt.datetime(2026, 12, 3, tzinfo=UTC).timestamp() // 60) + 1440 * (i % 20) + i for i in range(ne)]
        x = np.array([10.0 if m == "KRW-AAA" else 20.0 for m in mk])[:, None] + rng.standard_normal((ne, nj))
        y = np.array([1.0 if m == "KRW-AAA" else -1.0 for m in mk])[:, None] * np.ones((1, nj))
        y[:25:2] = -1.0                                    # A 안에서도 절반은 내린다(지표와 무관)
        lab = np.zeros((ne, nj, 8, 2)); lab[:, :, :, 0] = y[:, :, None]
        D = {"ev": list(zip(mk, t0)), "ok": np.ones((ne, nj), dtype=bool), "lab": lab, "X": x[:, :, None]}
        run_ob.use("big")
        S = run_ob.Screen(D, int(dt.datetime(2026, 12, 3, tzinfo=UTC).timestamp() * 1000), nperm=50)
        self.assertEqual((S.coins, S.coins_out), (["KRW-AAA", "KRW-BBB"], {"KRW-CCC": 10}))      # 20건 미만인 종목은 뺀다
        pooled = S.bins(x)
        coin = S.bins(x, per_coin=True)
        self.assertLess(S.test(pooled[0], pooled[1], S.y(0))["d"], -0.4)      # 전체 경계: 값이 큰 묶음 = 종목 B → 큰 차이(가짜)
        self.assertLess(abs(S.test(coin[0], coin[1], S.y(0))["d"]), 0.1)      # 종목별 경계: 차이가 사라진다
        self.assertEqual(sorted(coin[2]), ["KRW-AAA", "KRW-BBB"])

    def test_the_answer_window_needs_heartbeats_to_its_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            day = dt.date(2026, 12, 3)
            a = int(dt.datetime.combine(day, dt.time(2), tzinfo=UTC).timestamp() * 1000)
            lines = [tr(a + 60000, "KRW-AAA", 1000.0, 999.0, 1)] + beat_lines(a - 600000, a + 3600000)     # 녹화가 03:00 에 멈췄다
            with gzip.open(os.path.join(tmp, "trades_%s.jsonl.gz" % day.isoformat()), "wt", encoding="utf-8") as g:
                g.write("".join(json.dumps(m, separators=(",", ":")) + "\n" for m in sorted(lines, key=lambda x: x["recv_ts"])))
            T = run_ob.Trades(tmp)
            self.assertEqual(len(T.window("KRW-AAA", a, a + 3600000)[0]), 1)             # 하트비트가 끝까지 이어진 구간
            self.assertIsNone(T.window("KRW-AAA", a, a + 4 * 3600000))                   # 자료가 끝난 뒤까지 걸친 구간 — '체결 없음' 으로 읽지 않는다
            self.assertIsNone(T.window("KRW-AAA", a - 3600000, a))                       # 녹화가 시작되기 전부터 걸친 구간


class TradeFile(unittest.TestCase):
    def test_the_same_trade_number_in_two_coins_is_two_trades(self):
        """체결 번호는 종목마다 따로다. 같은 종목에서 같은 번호가 다시 오면(재접속) 처음 것만, 다른 종목이면 둘 다 둔다."""
        with tempfile.TemporaryDirectory() as tmp:
            a = int(dt.datetime(2026, 12, 5, tzinfo=UTC).timestamp() * 1000)
            rows = [tr(a + 1000, "KRW-AAA", 100.0, 99.0, 7), tr(a + 1000, "KRW-BBB", 200.0, 199.0, 7),     # 번호가 같은 다른 종목
                    tr(a + 2000, "KRW-AAA", 101.0, 100.0, 8), tr(a + 2000, "KRW-AAA", 555.0, 554.0, 8),    # 같은 종목·같은 번호: 처음 것만
                    tr(a + 3000, "KRW-BBB", 201.0, 200.0, 9)]
            with gzip.open(os.path.join(tmp, "trades_2026-12-05.jsonl.gz"), "wt", encoding="utf-8") as g:
                g.write("".join(json.dumps(m) + "\n" for m in rows + day_beats(dt.date(2026, 12, 5))))
            arr = run_ob.Trades(tmp).day("2026-12-05")[0]
            self.assertEqual(arr["KRW-AAA"][1].tolist(), [100.0, 101.0])
            self.assertEqual(arr["KRW-BBB"][1].tolist(), [200.0, 201.0])
            self.assertEqual(arr["KRW-BBB"][2].tolist(), [199.0, 200.0])


class OneSecondLater(unittest.TestCase):
    def test_reference_answer_buys_from_the_book_one_second_later(self):
        """판단 0.2초 뒤 +2% 를 넘는 체결, 0.5초 뒤 호가가 1% 위로 옮겨 감, 그 뒤 내림. 주 답은 +2% 먼저, '1초 뒤 진입' 은 더 비싸게 사서 손절."""
        with tempfile.TemporaryDirectory() as tmp:
            day = dt.date(2026, 12, 3)
            t0 = int(dt.datetime.combine(day, dt.time(2), tzinfo=UTC).timestamp() // 60)
            d = (t0 + 1) * 60000
            book = lambda t, lvl: {"type": "orderbook", "code": "KRW-AAA", "timestamp": t - 5, "total_bid_size": 30000.0, "total_ask_size": 30000.0, "recv_ts": t,
                                   "orderbook_units": [{"bid_price": lvl - i, "ask_price": lvl + 1 + i, "bid_size": 1000.0, "ask_size": 1000.0} for i in range(15)]}
            rows = [book(t, 1000.0) for t in range(d - 1830000, d + 1, 12000)] + [book(t, 1010.0) for t in range(d + 500, d + 600000, 12000)]
            name = "KRW-AAA_20261203T0200.jsonl.gz"
            with gzip.open(os.path.join(tmp, name), "wt", encoding="utf-8") as g:
                g.write("".join(json.dumps(m, separators=(",", ":")) + "\n" for m in sorted(rows + beat_lines(d - 1830000, d + 600000), key=lambda x: x["recv_ts"])))
            trades = [tr(d + 200, "KRW-AAA", 1023.0, 1022.0, 1), tr(d + 5000, "KRW-AAA", 990.0, 989.0, 2)]
            with gzip.open(os.path.join(tmp, "trades_%s.jsonl.gz" % day.isoformat()), "wt", encoding="utf-8") as g:
                g.write("".join(json.dumps(m, separators=(",", ":")) + "\n" for m in sorted(trades + day_beats(day), key=lambda x: x["recv_ts"])))
            with open(os.path.join(tmp, "index.csv"), "w", encoding="utf-8", newline="") as fh:
                w = csv.writer(fh, lineterminator="\n")
                w.writerow(["market", "events_t0_utc", "events_r15", "start_utc", "end_utc", "lines", "trade", "orderbook", "meta", "disconnects", "first_recv_utc", "last_recv_utc", "missing_hour_files", "file"])
                w.writerow(["KRW-AAA", "2026-12-03 02:00", "-0.04", "", "", 0, 0, 0, 0, 0, "", "", "", name])
            run_ob.use("big")
            D = run_ob.build(tmp, os.path.join(tmp, "out"), run_ob.ms_of("2026-12-03"), run_ob.ms_of("2026-12-24"), log=lambda m: None)
            self.assertTrue(D["ok"][0, 0])
            lab = D["lab"][0, 0]
            self.assertEqual(lab.shape, (8, 2))
            self.assertEqual((int(lab[0, 0]), round(float(lab[0, 1]), 9)), (1, round(1022.0 / 1001.0 - 1, 9)))      # 주 답: 1001 에 사서 목표가 1022 에 팔림
            self.assertEqual((int(lab[6, 0]), round(float(lab[6, 1]), 9)), (-1, round(989.0 / 1011.0 - 1, 9)))     # 1초 뒤: 1011 에 사고, 그 뒤 체결만 봐서 손절
            # 예전 열 구성으로 저장해 둔 지표 파일은 다시 계산한다
            cache = os.path.join(tmp, "out", "feat", name + ".npz")
            z = dict(np.load(cache, allow_pickle=True))
            z["X"] = z["X"][:, :-1]
            np.savez(cache, **z)
            D2 = run_ob.build(tmp, os.path.join(tmp, "out"), run_ob.ms_of("2026-12-03"), run_ob.ms_of("2026-12-24"), log=lambda m: None)
            self.assertEqual(D2["X"].shape, D["X"].shape)
            np.testing.assert_array_equal(D2["lab"], D["lab"])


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
            self.assertEqual(sorted(cands[0]["coins"]), sorted(MK))           # 묶음 경계는 종목마다 따로 고정된다
            self.assertIn("전체 경계(참고)", rep)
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
                        if "_meta" in r:
                            continue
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
