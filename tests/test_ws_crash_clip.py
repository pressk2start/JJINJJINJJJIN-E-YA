# -*- coding: utf-8 -*-
"""ws_crash_clip.py — 녹화분에서 급락 구간만 잘라 보관 (고문 판정 2026-12-04 ①)."""
import csv
import datetime as dt
import gzip
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("ws_crash_clip", str(ROOT / "scalp" / "research" / "ws_crash_clip.py"))
WC = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(WC)
UTC = dt.timezone.utc
DAY = dt.date(2026, 12, 4)
A = int(dt.datetime(2026, 12, 4, tzinfo=UTC).timestamp() // 60)


def fake_candles(prices):
    """prices: {종목: {분: 종가}} → 업비트 API 흉내 (to 이전 200개, 새것부터)."""
    def get(url):
        q = dict(p.split("=", 1) for p in url.split("?", 1)[1].split("&"))
        mk = q["market"]
        to = int(dt.datetime.strptime(q["to"].replace("%3A", ":"), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC).timestamp() // 60)
        ts = sorted((t for t in prices.get(mk, {}) if t < to), reverse=True)[:200]
        return [{"candle_date_time_utc": dt.datetime.fromtimestamp(t * 60, tz=UTC).strftime("%Y-%m-%dT%H:%M:%S"), "trade_price": prices[mk][t]} for t in ts]
    return get


def steady(a, b, price=100.0):
    return {t: price for t in range(a, b)}


class Clip(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = (WC.WS, WC.CLIPS)
        WC.WS, WC.CLIPS = os.path.join(self.tmp.name, "ws"), os.path.join(self.tmp.name, "ws_clips")

    def tearDown(self):
        WC.WS, WC.CLIPS = self.old
        self.tmp.cleanup()

    def write_hour(self, hour_min, lines):
        path = WC.hour_file(hour_min)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with gzip.open(path, "at", encoding="utf-8") as g:
            for obj in lines:
                g.write(json.dumps(obj, separators=(",", ":"), ensure_ascii=False) + "\n")

    def record(self, hours, markets=("KRW-AAA", "KRW-BBB")):
        """시마다 분마다 종목별 체결·호가 한 줄씩, 시 머리에 하트비트."""
        for h in hours:
            lines = [{"_meta": "heartbeat", "recv_ts": h * 60000 + 1}]
            for m in range(h, h + 60):
                for mk in markets:
                    lines.append({"type": "trade", "code": mk, "timestamp": m * 60000, "trade_price": 1, "recv_ts": m * 60000 + 500})
                    lines.append({"type": "orderbook", "code": mk, "timestamp": m * 60000, "orderbook_units": [], "recv_ts": m * 60000 + 700})
            self.write_hour(h, lines)

    def test_a_crash_window_is_cut_with_only_that_coin_and_meta_lines(self):
        t0 = A + 10 * 60 + 5                                                  # 10:05 에 15분 −3%
        prices = {"KRW-AAA": steady(A - 60, A + 1440), "KRW-BBB": steady(A - 60, A + 1440)}
        for t in range(t0, A + 1440):
            prices["KRW-AAA"][t] = 96.0
        for t in range(t0 + 3, t0 + 50):                                       # 60분 안 재발 — 같은 사건
            prices["KRW-AAA"][t] = 92.0
        self.record(range(A + 9 * 60, A + 12 * 60, 60))
        found = WC.clip_day(DAY, ["KRW-AAA", "KRW-BBB"], get=fake_candles(prices), log=lambda s: None)
        self.assertEqual([(f["market"], [e["t0"] for e in f["events"]]) for f in found], [("KRW-AAA", [t0])])
        with gzip.open(os.path.join(WC.CLIPS, found[0]["file"]), "rt", encoding="utf-8") as g:
            rows = [json.loads(x) for x in g]
        ts = [r["recv_ts"] for r in rows]
        self.assertTrue(min(ts) >= (t0 - 30) * 60000 and max(ts) < (t0 + 91) * 60000)
        self.assertEqual({r.get("code") for r in rows if "code" in r}, {"KRW-AAA"})           # 다른 종목은 담지 않는다
        self.assertEqual(sum(1 for r in rows if r.get("type") == "trade"), 121)              # 앞 30분 + 뒤 90분 + 그 분
        self.assertEqual(sum(1 for r in rows if "_meta" in r), 2)                             # 10·11시 하트비트 (09:35 앞의 09시 하트비트는 구간 밖)
        with open(os.path.join(WC.CLIPS, "index.csv"), encoding="utf-8") as f:
            idx = list(csv.DictReader(f))
        self.assertEqual((idx[0]["market"], idx[0]["events_t0_utc"], idx[0]["trade"], idx[0]["missing_hour_files"]), ("KRW-AAA", "2026-12-04 10:05", "121", ""))
        self.assertFalse([p for p in os.listdir(WC.CLIPS) if p.endswith(".part")])

    def test_overlapping_windows_of_one_coin_are_merged_without_duplicate_lines(self):
        t1, t2 = A + 10 * 60, A + 11 * 60 + 20                                        # 80분 차이 — 뒤 90분과 앞 30분이 겹친다
        prices = {"KRW-AAA": steady(A - 60, A + 1440)}
        prices["KRW-AAA"].update({t: 96.0 for t in range(t1, t2)})
        prices["KRW-AAA"].update({t: 92.0 for t in range(t2, A + 1440)})
        self.record(range(A + 9 * 60, A + 14 * 60, 60), markets=("KRW-AAA",))
        spans = WC.clip_day(DAY, ["KRW-AAA"], get=fake_candles(prices), log=lambda s: None)
        self.assertEqual([[e["t0"] for e in sp["events"]] for sp in spans], [[t1, t2]])
        self.assertEqual((spans[0]["start"], spans[0]["end"]), (t1 - 30, t2 + 91))
        with gzip.open(os.path.join(WC.CLIPS, spans[0]["file"]), "rt", encoding="utf-8") as g:
            trades = [json.loads(x)["timestamp"] for x in g if '"type":"trade"' in x]
        self.assertEqual(len(trades), len(set(trades)))                                 # 같은 줄이 두 번 들어가지 않는다
        self.assertEqual(len(trades), (t2 + 91) - (t1 - 30))

    def test_quiet_minutes_and_thin_trading_do_not_make_a_crash(self):
        t0 = A + 300
        thin = {t: 100.0 for t in range(A - 60, A + 1440) if t % 3 == 0 or t >= t0}    # 15분 중 5분만 거래
        thin[t0] = 96.0
        self.assertEqual(WC.crashes(thin, A - 60, A + 1440, A, A + 1440), [])
        busy = steady(A - 60, A + 1440)
        busy[t0] = 97.1                                                                # −2.9% 는 급락이 아니다
        self.assertEqual(WC.crashes(busy, A - 60, A + 1440, A, A + 1440), [])
        busy[t0] = 97.0
        self.assertEqual([c[0] for c in WC.crashes(busy, A - 60, A + 1440, A, A + 1440)], [t0])

    def test_missing_hour_files_are_named_and_the_day_is_done_once(self):
        t0 = A + 23 * 60 + 40                                                          # 23:40 → 다음 날 01:10 까지
        prices = {"KRW-AAA": steady(A - 60, A + 1440)}
        prices["KRW-AAA"].update({t: 95.0 for t in range(t0, A + 1440)})
        self.record([A + 23 * 60])                                                     # 다음 날 00·01 시 파일이 없다
        now = dt.datetime(2026, 12, 5, 3, 1, tzinfo=UTC)
        self.assertEqual(WC.ready_days(dt.datetime(2026, 12, 5, 2, 59, tzinfo=UTC)), [])            # 다음 날 02시가 닫히기 전에는 하지 않는다
        self.assertEqual(WC.ready_days(now), [DAY])
        self.assertEqual(WC.main(["--markets", "KRW-AAA"], get=fake_candles(prices), now=now), 0)
        with open(os.path.join(WC.CLIPS, "index.csv"), encoding="utf-8") as f:
            idx = list(csv.DictReader(f))
        self.assertEqual(idx[0]["missing_hour_files"], "2026-12-05 00;2026-12-05 01")
        done = json.load(open(os.path.join(WC.CLIPS, "done_2026-12-04.json"), encoding="utf-8"))
        self.assertEqual((done["clips"][0]["market"], done["clips"][0]["events_t0"]), ("KRW-AAA", [t0]))
        self.assertEqual(WC.ready_days(now), [])                                       # 한 번 한 날은 다시 하지 않는다
        self.assertEqual(WC.main(["--markets", "KRW-AAA", "--day", "2026-12-04"], get=fake_candles(prices), now=now), 0)
        with open(os.path.join(WC.CLIPS, "index.csv"), encoding="utf-8") as f:
            self.assertEqual(len(list(csv.DictReader(f))), 1)

    def test_all_trade_lines_of_the_day_are_kept_even_without_a_crash(self):
        prices = {"KRW-AAA": steady(A - 60, A + 1440), "KRW-BBB": steady(A - 60, A + 1440)}        # 급락 없는 날
        self.record([A + 5 * 60, A + 6 * 60], markets=("KRW-AAA", "KRW-BBB", "KRW-ZZZ"))            # ZZZ 는 녹화 종목이 아니다
        self.record([A + 1440])                                                                     # 다음 날 00시 — 그날 파일에 들어가면 안 된다
        self.write_hour(A + 6 * 60, [{"_meta": "disconnect", "recv_ts": (A + 6 * 60 + 59) * 60000 + 900}])
        now = dt.datetime(2026, 12, 5, 3, 1, tzinfo=UTC)
        self.assertEqual(WC.main(["--markets", "KRW-AAA,KRW-BBB", "--day", "2026-12-04"], get=fake_candles(prices), now=now), 0)
        with gzip.open(os.path.join(WC.CLIPS, "trades_2026-12-04.jsonl.gz"), "rt", encoding="utf-8") as g:
            rows = [json.loads(x) for x in g]
        self.assertEqual({r.get("type") for r in rows if "code" in r}, {"trade"})                   # 호가 줄은 담지 않는다
        self.assertEqual({r["code"] for r in rows if "code" in r}, {"KRW-AAA", "KRW-BBB"})
        self.assertEqual(sum(1 for r in rows if "code" in r), 2 * 120)                               # 두 종목 × 두 시간의 분마다 한 줄
        self.assertEqual([r["_meta"] for r in rows if "_meta" in r], ["heartbeat", "heartbeat", "disconnect"])
        self.assertTrue(max(r["recv_ts"] for r in rows) < (A + 1440) * 60000)
        done = json.load(open(os.path.join(WC.CLIPS, "done_2026-12-04.json"), encoding="utf-8"))
        self.assertEqual((done["clips"], done["trades"]["file"], done["trades"]["trade"], done["trades"]["meta"]), ([], "trades_2026-12-04.jsonl.gz", 240, 3))
        self.assertEqual(len(done["trades"]["missing"]), 22)                                         # 녹화가 없던 시는 이름을 남긴다
        self.assertFalse([p for p in os.listdir(WC.CLIPS) if p.endswith(".part")])
        self.assertFalse(os.path.exists(os.path.join(WC.CLIPS, "index.csv")))                       # 급락이 없으면 구간 목록은 생기지 않는다

    def test_no_trade_file_when_nothing_was_recorded_that_day(self):
        info = WC.keep_trades(DAY, ["KRW-AAA"], log=lambda s: None)
        self.assertEqual((info["file"], len(info["missing"])), (None, 24))
        self.assertEqual(os.listdir(WC.CLIPS), [])

    def test_the_clip_folder_is_outside_what_the_recorder_purges(self):
        self.assertEqual(os.path.dirname(WC.CLIPS), os.path.dirname(WC.WS))
        self.assertNotEqual(len(os.path.basename(self.old[1])), 10)                     # 녹화기는 data/ws 안의 이름 10자 폴더만 지운다
        self.assertEqual(os.path.basename(self.old[0]), "ws")
        rec = (ROOT / "scalp" / "research" / "ws_recorder.py").read_text(encoding="utf-8")
        self.assertIn('DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ws")', rec)
        self.assertIn("len(d) == 10 and d < cutoff", rec)


if __name__ == "__main__":
    unittest.main()
