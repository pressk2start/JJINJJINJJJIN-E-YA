# -*- coding: utf-8 -*-
"""ob_ready 검사 — 종목마다의 평소 내기, 설정 바꾸기, 켜기 전 점검(가짜 거래소). 실제 주문을 내지 않는다."""
import datetime
import gzip
import io
import json
import os
import random
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scalp", "pilot"))
import ob_live as ol  # noqa: E402
import ob_pilot as ob  # noqa: E402
import ob_ready as rd  # noqa: E402

NOW = 1797897600.0                # 2026-12-22 00:00 UTC


def write_rows(td, markets, n=2000, value=lambda i: 1e6 * (i % 200), name="decisions_20261221.jsonl", end=NOW, every=1):
    """1분마다의 줄 n 분치. every=3 이면 직전 조건에 맞지 않은 종목처럼 3분마다의 것만."""
    rng = random.Random(3)
    os.makedirs(td, exist_ok=True)
    with open(os.path.join(td, name), "a", encoding="utf-8") as f:
        for i in range(n):
            t = int(end) - 60 * (n - i)
            for m in markets if t // 60 % every == 0 else ():
                f.write(json.dumps({"t": t, "m": m, "bb": 100, "ba": 100.1}) + "\n" if i % 50 == 0 else "")      # 막 켠 뒤 값을 못 내던 동안의 줄(1호가만)
                f.write(json.dumps({"t": t, "m": m, "bid_chg": rng.gauss(0, 0.3), "ask_chg": rng.gauss(0, 0.3), "share5": rng.random(), "value30": value(i), "bb": 100, "ba": 100.1}) + "\n")
        f.write('깨진 줄\n{"t": %d, "m": "KRW-SANC", "bid_chg": 0.1}\n' % (NOW - 180))


def candles():
    """30분봉 200개: 거래대금 1, 2, …, 200(백만), 고가 103 · 저가 100. 가장 최근 것은 아직 끝나지 않은 봉."""
    return [{"candle_date_time_utc": datetime.datetime.fromtimestamp(NOW - 1800 * k, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"),
             "candle_acc_trade_price": 1e6 * (200 - k), "high_price": 103.0, "low_price": 100.0} for k in range(200)]


def upbit(coins, warn=(), broken=(), bars=candles):
    """가짜 업비트: 있는 종목, 유의 종목, 봉이 안 오는 종목."""
    def get(url):
        if "/market/all" in url:
            return [{"market": m, "market_event": {"warning": m in warn}} for m in coins] + [{"market": "BTC-AAA"}]
        if url.split("market=")[1].split("&")[0] in broken:
            raise OSError("끊김")
        return bars()
    return get


class Baseline(unittest.TestCase):
    """종목마다의 평소. 살 종목은 고르지 않는다 — 그것은 ob_pilot 이 1분마다 직전 값으로 정한다(사용자 12/26)."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.live, self.watch = os.path.join(self.td.name, "live"), os.path.join(self.td.name, "watch")
        for d in (self.live, self.watch):
            os.mkdir(d)
        self.slept = []

    def tearDown(self):
        self.td.cleanup()

    def base(self, get):
        return rd.baseline([self.live, self.watch], NOW, get=get, sleep=self.slept.append)

    def test_percentile(self):
        self.assertEqual(rd.percentile([1.0, 2.0, 3.0], 50), 2.0)
        self.assertEqual(rd.percentile([1.0, 2.0], 25), 1.25)
        self.assertEqual(rd.percentile([5.0], 100), 5.0)

    def test_every_coin_with_a_record_gets_one_except_risky_and_large_ones(self):
        coins = ["KRW-" + c for c in "AAA BBB RISK BTC USDT".split()]
        write_rows(self.live, coins, every=3)
        write_rows(self.live, ["KRW-FEW"], n=900)                                            # 15시간치
        got, note = self.base(upbit(coins + ["KRW-FEW", "KRW-NONE"], warn=["KRW-RISK"]))
        self.assertEqual(sorted(got), ["KRW-AAA", "KRW-BBB"])
        self.assertEqual(note, "평소를 낸 종목 2개 · 우리 기록이 모자라 뺌 2 · 유의 종목이라 뺌 1 · 봉을 못 받아 뺌 0")
        write_rows(self.live, ["KRW-FEW"], n=60, end=NOW - 900 * 60, name="decisions_20261220.jsonl")
        self.assertIn("KRW-FEW", self.base(upbit(coins + ["KRW-FEW"]))[0])                   # 16시간이면 쓴다

    def test_the_pilot_never_buys_what_h3_trades(self):
        for c in ("KRW-BTC", "KRW-ETH"):
            self.assertIn(c, rd.SKIP)

    def test_the_tables_split_the_coins_own_record_into_thirds(self):
        write_rows(self.live, ["KRW-SANC", "KRW-DOS"])
        got, _ = self.base(upbit(["KRW-SANC", "KRW-DOS"]))
        ob.check_config({"markets": got, "fit": rd.FIT})
        mc = got["KRW-SANC"]
        self.assertEqual(len(mc["bid_chg_q"]), 101)
        c = rd.read_rows([self.live], {"KRW-SANC"}, NOW)["KRW-SANC"]
        rows = [dict(zip(c, v)) for v in zip(*c.values())]
        self.assertEqual((len(rows), rows[0]["value30"]), (666, 2e6))
        tiers = [ob.score_of(r, mc)["tier"] for r in rows]
        for k in (0, 1, 2):
            self.assertAlmostEqual(tiers.count(k) / len(tiers), 1 / 3.0, delta=0.01)

    def test_times_written_every_minute_do_not_count_three_times(self):
        write_rows(self.live, ["KRW-AAA"], n=600, end=NOW - 36000, value=lambda i: 1.0)      # 조건에 맞던 때(1분마다)
        write_rows(self.live, ["KRW-AAA"], n=600, every=3, value=lambda i: 2.0)              # 맞지 않던 때(3분마다)
        self.assertEqual(sorted(rd.read_rows([self.live], {"KRW-AAA"}, NOW)["KRW-AAA"]["value30"]), [1.0] * 200 + [2.0] * 200)

    def test_the_old_recorders_files_are_used_too_and_only_the_last_days_count(self):
        write_rows(self.watch, ["KRW-AAA"], n=600, end=NOW - 86400, name="decisions_20261220.jsonl")
        write_rows(self.live, ["KRW-AAA"], n=600)
        write_rows(self.live, ["KRW-AAA"], n=1500, name="decisions_20261214.jsonl", end=NOW - 7 * 86400)
        write_rows(self.live, ["KRW-AAA"], n=1500, name="decisions_20261217.jsonl", end=NOW - 5 * 86400 + 900)
        self.assertEqual(len(rd.read_rows([self.live, self.watch], {"KRW-AAA"}, NOW)["KRW-AAA"]["share5"]), 405)
        self.assertEqual(rd.read_rows(["/없는 곳"], {"KRW-AAA"}, NOW)["KRW-AAA"]["share5"].tolist(), [])

    def test_busy_cut_comes_from_finished_candles_and_silent_half_hours_are_zero(self):
        write_rows(self.live, ["KRW-SANC"], value=lambda i: 9e15)                            # #664 판이 크게 부풀린 값
        got, _ = self.base(upbit(["KRW-SANC"]))
        self.assertAlmostEqual(got["KRW-SANC"]["busy_cut"], 1e6 * (1 + 198 * 2 / 3.0), delta=1)   # 끝난 봉 199개(1 ~ 199백만)의 66.7 백분위
        got, _ = self.base(upbit(["KRW-SANC"], bars=lambda: [c for i, c in enumerate(candles()) if not 50 <= i < 149]))
        self.assertAlmostEqual(got["KRW-SANC"]["busy_cut"], 34e6, delta=1)               # 거래가 없던 반시간 99개는 0 으로 센다: 0 이 99개, 1 ~ 51, 151 ~ 199

    def test_the_last_four_hours_of_highs_and_lows_come_along(self):
        write_rows(self.live, ["KRW-SANC"])
        hl = self.base(upbit(["KRW-SANC"]))[0]["KRW-SANC"]["hl"]
        self.assertEqual(hl, [[int(NOW) // 1800 - k, 103.0, 100.0] for k in range(8, -1, -1)])     # 아직 안 끝난 봉도

    def test_a_candle_that_does_not_come_is_asked_again_and_many_mean_failure(self):
        fails = [OSError("끊김"), OSError("끊김")]

        def get(url):
            if "/candles/" in url and fails:
                raise fails.pop()
            return upbit(["KRW-SANC"])(url)
        write_rows(self.live, ["KRW-SANC"])
        self.assertEqual((list(self.base(get)[0]), self.slept), (["KRW-SANC"], [1, 5, 0.12]))
        coins = ["KRW-B%d" % i for i in range(rd.MAX_LOST + 1)]
        write_rows(self.live, coins)
        got, note = self.base(upbit(coins[1:] + ["KRW-SANC"], broken=coins[1:]))
        self.assertEqual(list(got), ["KRW-SANC"])
        self.assertTrue(note.endswith("봉을 못 받아 뺌 %d" % rd.MAX_LOST), note)
        with self.assertRaises(OSError):                                                     # 업비트가 통째로 안 되는 때다 → 30분 뒤에 다시
            self.base(upbit(coins + ["KRW-SANC"], broken=coins))

    def test_what_cannot_work_is_refused(self):
        write_rows(self.live, ["KRW-SANC"], n=900)
        with self.assertRaisesRegex(ValueError, "쓸 수 있는 종목이 없다"):
            self.base(upbit(["KRW-SANC"]))
        write_rows(self.live, ["KRW-DOS"], value=lambda i: 1.0)                              # 한 번도 '거래 많음' 이 아니다
        with self.assertRaisesRegex(ValueError, "신호가 거의"):
            self.base(upbit(["KRW-DOS"]))

    def test_the_coins_that_fit_right_now_are_shown(self):
        k = int(NOW) // 1800
        hl = lambda hi: {"hl": [[k - 3, 100.0, 100.0], [k, hi, 100.0]]}
        value = {"KRW-AAA": 1e9, "KRW-LOW": 9e8, "KRW-CALM": 1e9, "KRW-WIDE": 1e9}

        def get(url):
            if "/ticker/all" in url:
                return [{"market": m, "acc_trade_price_24h": v} for m, v in value.items()]
            if "/ticker" in url:
                return []
            return [{"market": m, "orderbook_units": [{"bid_price": 100.0, "ask_price": 100.4 if m == "KRW-WIDE" else 100.2, "bid_size": 1.0, "ask_size": 1.0}]}
                    for m in url.split("markets=")[1].split(",")]
        got = rd.near_now({"KRW-AAA": hl(103.1), "KRW-LOW": hl(103.1), "KRW-CALM": hl(102.9), "KRW-WIDE": hl(103.1), "KRW-GONE": hl(103.1)}, 14400, NOW, get)
        self.assertEqual(got, ["KRW-AAA"])


class BaselineCommand(unittest.TestCase):
    """설정 파일에 놓기: 종목의 것만 바꾸고, 하루 한 번만, 탈이 나면 쓰던 것을 그대로."""
    OLD = {"version": "server-x", "made": "", "markets": {"KRW-OLD": {"bid_chg_q": [-1, 1], "ask_chg_q": [-1, 1], "share5_q": [0, 1], "score_cuts": [0.4, 0.9], "busy_cut": 1}},
           "pilot": {"order_krw": 6000, "blind_ok": True, "target": 0.02, "stop": 0.02, "hold_sec": 14400}}

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.td.name, "score.json")
        ob.save_json(self.path, self.OLD)

    def tearDown(self):
        self.td.cleanup()

    def read(self):
        with open(self.path, encoding="utf-8") as f:
            return json.load(f)

    def run_it(self, baseline, now=NOW, near=lambda markets, hold_sec, now: ["KRW-NEW"]):
        env = {"OB_PILOT_STATE_DIR": self.td.name, "OB_WATCH_STATE_DIR": "/watch"}
        with mock.patch.object(rd, "baseline", baseline), mock.patch.object(rd, "near_now", near), mock.patch.object(rd.time, "time", lambda: now), \
                mock.patch.dict(os.environ, env), redirect_stdout(io.StringIO()) as buf:
            rc = rd.main(["baseline"])
        return rc, buf.getvalue()

    def test_old_decisions_are_packed_and_kept_for_sixty_days(self):
        """평소를 내는 데 쓰는 것(오늘과 앞의 닷새)은 그대로 두고, 더 지난 것을 눌러 담는다. 한 번에 셋까지."""
        name = lambda n: "decisions_%s.jsonl" % ob.utc_day(NOW - n * 86400).replace("-", "")
        at = lambda n: os.path.join(self.td.name, name(n))
        for n in range(12):
            with open(at(n), "w", encoding="utf-8") as f:
                f.write("%d일 전\n" % n * 1000)
        for n in (13, 14, 15, 59, 60, 61):
            with gzip.open(at(n) + ".gz", "wt", encoding="utf-8") as f:
                f.write("%d일 전\n" % n)
        have = lambda: sorted(f for f in os.listdir(self.td.name) if f.startswith("decisions"))
        rd.pack(self.td.name, NOW)
        self.assertEqual(have(), sorted([name(n) for n in range(9)] + [name(n) + ".gz" for n in (9, 10, 11, 13, 14, 15, 59, 60)]))
        rd.pack(self.td.name, NOW)
        rd.pack(self.td.name, NOW)
        self.assertEqual(have(), sorted([name(n) for n in range(7)] + [name(n) + ".gz" for n in (7, 8, 9, 10, 11, 13, 14, 15, 59, 60)]))
        with gzip.open(at(8) + ".gz", "rt", encoding="utf-8") as f:
            self.assertEqual(f.read(), "8일 전\n" * 1000)
        self.assertLess(name(rd.BASE_DAYS + 1), name(rd.BASE_DAYS))
        with mock.patch.object(rd.shutil, "disk_usage", lambda p: mock.Mock(free=9e8)):          # 디스크가 모자라면 14일
            rd.pack(self.td.name, NOW)
        self.assertEqual(have(), sorted([name(n) for n in range(7)] + [name(n) + ".gz" for n in (7, 8, 9, 10, 11, 13, 14)]))

    def test_packing_does_not_change_what_the_daily_job_gives(self):
        write_rows(self.td.name, ["KRW-AAA", "KRW-BBB"], n=9000)                                  # 엿새 남짓의 줄이 한 파일에
        before = rd.baseline([self.td.name], NOW, get=upbit(["KRW-AAA", "KRW-BBB"]), sleep=lambda s: None)
        with open(os.path.join(self.td.name, "decisions_20261215.jsonl"), "w", encoding="utf-8") as f:
            f.write("{}\n")
        rd.pack(self.td.name, NOW)
        self.assertTrue(os.path.exists(os.path.join(self.td.name, "decisions_20261215.jsonl.gz")))
        self.assertEqual(rd.baseline([self.td.name], NOW, get=upbit(["KRW-AAA", "KRW-BBB"]), sleep=lambda s: None), before)

    def test_packing_never_changes_the_result_of_the_job(self):
        ok, bad = lambda *a: ({"KRW-NEW": self.OLD["markets"]["KRW-OLD"]}, "평소를 낸 종목 1개"), mock.Mock(side_effect=ValueError("x"))
        for baseline, rc, last in ((bad, 2, "BASELINE_FAIL"), (ok, 0, "BASELINE_OK"), (bad, 0, "BASELINE_OK")):          # 못 낸 날 · 낸 날 · 이미 있는 날
            for pack in (mock.Mock(), mock.Mock(side_effect=OSError(28, "No space left on device"))):
                ob.save_json(self.path, dict(self.read(), made="" if baseline is ok else self.read()["made"]))
                with mock.patch.object(rd, "pack", pack):
                    got, out = self.run_it(baseline)
                pack.assert_called_once_with(self.td.name, NOW)
                self.assertEqual((got, [x for x in out.splitlines() if x.startswith("BASELINE")]), (rc, [last]))

    def test_only_the_coins_change_and_only_once_a_day(self):
        asked = []

        def baseline(dirs, now):
            asked.append((dirs, now))
            ob.save_json(self.path, dict(self.OLD, pilot=dict(self.OLD["pilot"], order_krw=10000)))      # 내는 사이에 누가 금액 단추를 눌렀다
            return {"KRW-NEW": self.OLD["markets"]["KRW-OLD"]}, "평소를 낸 종목 1개"
        rc, out = self.run_it(baseline)
        self.assertEqual((rc, out), (0, "평소를 낸 종목 1개\n지금 살 만한 종목 1개(NEW)\nBASELINE_OK\n"))
        self.assertEqual(asked, [([self.td.name, "/watch"], NOW)])
        want = dict(self.OLD, version="auto-20261222", made="2026-12-22", fit=rd.FIT, markets={"KRW-NEW": self.OLD["markets"]["KRW-OLD"]}, pilot=dict(self.OLD["pilot"], order_krw=10000))
        self.assertEqual(self.read(), want)
        never = lambda *a: self.fail("오늘 것이 이미 있다")
        self.assertEqual(self.run_it(never, NOW + 86399), (0, "오늘 것이 이미 있다(1종목)\nBASELINE_OK\n"))
        self.assertEqual(self.read(), want)
        rc, out = self.run_it(lambda *a: ({"KRW-NEXT": self.OLD["markets"]["KRW-OLD"]}, ""), NOW + 86400, near=never)
        self.assertEqual((rc, list(self.read()["markets"]), self.read()["version"]), (0, ["KRW-NEXT"], "auto-20261223"))
        self.assertIn("세어 보지 못했다", out)                                                    # 보여 주기가 실패해도 낸 것은 쓴다

    def test_a_failure_keeps_what_is_in_use(self):
        def broken(*a):
            raise OSError("끊김")
        for baseline in (broken, lambda *a: ({"KRW-BAD": {}}, "")):
            rc, out = self.run_it(baseline)
            self.assertEqual(rc, 2)
            self.assertIn("쓰던 것을 그대로 둔다\nBASELINE_FAIL", out)
            self.assertEqual(self.read(), self.OLD)


class Switches(unittest.TestCase):
    """blind · fade: 그 값만, 두 설정 파일을 함께."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.path, self.all10 = (os.path.join(self.td.name, n) for n in ("score.json", "score_all10.json"))
        self.cfg = {"version": "v", "markets": BaselineCommand.OLD["markets"]}

    def tearDown(self):
        self.td.cleanup()

    def pilot(self, path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)["pilot"]

    def run_cmd(self, *argv):
        with mock.patch.dict(os.environ, {"OB_PILOT_STATE_DIR": self.td.name}), redirect_stdout(io.StringIO()) as buf:
            return rd.main(list(argv)), buf.getvalue()

    def test_only_that_setting_changes(self):
        with self.assertRaises(ValueError):
            rd.set_pilot(self.path, blind_ok=True)
        self.assertEqual(self.run_cmd("fade", "on")[0], 2)
        ob.save_json(self.path, self.cfg)
        for argv, want in ((("blind", "on"), {"blind_ok": True}), (("fade", "on"), {"blind_ok": True, "fade_sec": 600}),
                           (("blind", "off"), {"blind_ok": False, "fade_sec": 600}), (("fade", "off"), {"blind_ok": False, "fade_sec": 0})):
            self.assertEqual(self.run_cmd(*argv)[0], 0)
            with open(self.path, encoding="utf-8") as f:
                self.assertEqual(json.load(f), dict(self.cfg, pilot=want))

    def test_the_copy_used_at_the_next_start_changes_too(self):
        """start_live.sh 는 score_all10.json 에서 설정을 다시 만든다: score.json 만 바꾸면 다음에 켤 때 되돌아간다."""
        for p in (self.path, self.all10):
            ob.save_json(p, self.cfg)
        self.run_cmd("fade", "off")
        rd.set_pilot(self.path, blind_ok=True)
        for p in (self.path, self.all10):
            self.assertEqual(self.pilot(p), {"blind_ok": True, "fade_sec": 0})
        with open(self.all10, "w", encoding="utf-8") as f:
            f.write('{"pilot": {"x": 1}}')
        with self.assertRaises(ValueError):                                                  # 한 파일이 틀리면 어느 것도 바꾸지 않는다
            rd.set_pilot(self.path, blind_ok=False)
        self.assertIs(self.pilot(self.path)["blind_ok"], True)


class FakeEx(object):
    def __init__(self, krw=50000.0, coins=None, deny=None):
        self.krw, self.coins, self.deny, self.calls = krw, coins or {}, deny, []

    def account(self, cur):
        if self.deny == "account":
            raise ol.hx.H3Error("upbit GET /v1/accounts -> 401 no_authorization_ip")
        return (self.krw if cur == "KRW" else self.coins.get(cur, 0.0)), 0.0

    def balances(self):
        return dict(self.coins, KRW=self.krw)

    def order(self, identifier):
        return None

    def place(self, *a, **k):
        raise AssertionError("점검은 실제 주문을 내지 않는다")

    def _call(self, method, path, query=None, body=None, private=False):
        self.calls.append((method, path, body))
        if self.deny == "order":                                             # 업비트는 권한을 먼저 보고, 돈은 그다음에 본다
            raise ol.hx.H3Error("upbit POST /v1/orders/test -> 401 out_of_scope")
        if self.krw < float(body["price"]) * 1.0005:
            raise ol.hx.H3Error("upbit POST /v1/orders/test -> 400 insufficient_funds_bid")
        return {"uuid": "t"}


class Check(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir = self.td.name
        self.path = os.path.join(self.dir, "score.json")
        self.cfg = {"version": "server-x", "markets": {"KRW-SANC": {"bid_chg_q": [-1, 1], "ask_chg_q": [-1, 1], "share5_q": [0, 1], "score_cuts": [0.4, 0.9], "busy_cut": 1}}}
        self.write()

    def tearDown(self):
        self.td.cleanup()

    def write(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.cfg, f)

    def run_check(self, ex=None, now=NOW, pids=(), bid=100.0, ask=100.1):
        ex = ex or FakeEx()
        make = lambda params, d, version="": (ol.LiveTrader(params, ex, d, ol.load_state(d)), "")
        fetch = lambda ms: {m: {"units": [{"bid_price": bid, "ask_price": ask, "bid_size": 1, "ask_size": 1}]} for m in ms}
        bad, info = rd.check_live(self.dir, self.path, now, make=make, fetch=fetch, bot_pids=lambda: list(pids))
        return ex, bad, info

    def test_everything_ready(self):
        ex, bad, info = self.run_check()
        self.assertEqual(bad, [])
        self.assertEqual([c[:2] for c in ex.calls], [("POST", "/v1/orders/test")])                  # 주문 테스트 주소로만 보낸다
        self.assertEqual(ex.calls[0][2], {"market": "KRW-BTC", "side": "bid", "ord_type": "price", "price": "10000"})
        text = " ".join(info)
        self.assertIn("48시간 동안만", text)
        self.assertNotIn("50000", text)                                                             # 잔고 금액은 찍지 않는다

    def test_it_says_how_things_are_sold(self):
        for pilot, want in (({}, "파는 때: +1% / −1% / 30분"), ({"target": 0.02, "stop": 0.02, "hold_sec": 14400, "fade_sec": 600},
                                                             "파는 때: 꼭대기에서 0.3% 꺾이면(+0.2% 위에서만 · 힘이 붙어 있으면 둔다) / −2% / 240분")):
            self.cfg["pilot"] = pilot
            self.write()
            self.assertIn(want, self.run_check()[2])

    def test_it_says_when_nothing_new_is_bought(self):
        for pilot, want in (({}, "새로 사지 않는 때: 호가 차이가 0.5% 넘을 때"),
                            ({"surge_pct": 3, "max_spread_pct": 0.3}, "새로 사지 않는 때: 호가 차이가 0.3% 넘을 때 · 15분 사이에 3% 넘게 뛰고 아직 그 위일 때(한 시간 동안. 내려왔어도 그때의 신호가 꺼졌다 다시 켜지기 전까지)")):
            self.cfg["pilot"] = pilot
            self.write()
            self.assertIn(want, self.run_check()[2])

    def test_each_blocker_is_named(self):
        cases = [("원화가", dict(ex=FakeEx(krw=5000.0))), ("허용 IP", dict(ex=FakeEx(deny="account"))), ("주문하기", dict(ex=FakeEx(deny="order"))),
                 ("옛 봇", dict(pids=(7,))), ("검증 구간", dict(now=ol.BLIND_FROM + 1)), ("모든 종목의 호가 차이", dict(ask=102.0))]
        for word, kw in cases:
            with self.subTest(word=word):
                _, bad, _ = self.run_check(**kw)
                self.assertEqual(len(bad), 1)
                self.assertIn(word, bad[0])

    def test_money_that_is_in_the_coins_it_holds_does_not_block_a_new_version(self):
        """2026-12-28 07:22: 동시 3종목이 다 차 원화가 없을 때 새 판을 올리려다 점검에서 떨어졌고, STOP 이 남아 새로 사지도 못했다."""
        def held(*costs, krw=50.0, deny=None):
            ol.save_state_file(self.dir, dict(ol.new_state(), pos={"KRW-C%d" % i: {"qty": 1.0, "cost": c, "entry": c} for i, c in enumerate(costs)}))
            _, bad, info = self.run_check(ex=FakeEx(krw=krw, deny=deny))
            return bad, " ".join(info)
        short = "쓸 수 있는 원화가 한 번 살 금액(10015원)보다 적다"
        bad, info = held(10005.0, 10005.0, 10005.0)
        self.assertEqual(bad, [])
        self.assertIn("원화가 들고 있는 3종목에 들어가 있다", info)
        self.assertIn("주문 권한 있음", info)                                                       # 돈에서 멈췄다 = 권한은 지났다
        self.assertNotIn("원화 충분", info)
        self.assertNotIn("주문 테스트 통과", info)
        self.assertEqual((held(9965.0)[0], held(9964.0)[0]), ([], [short]))                          # 다 팔아도 한 번 살 돈이 안 되면 막는다(까닭은 한 줄로)
        self.assertEqual(held()[0], [short])                                                         # 들고 있는 것이 없으면 예전처럼 막는다
        bad, info = held(krw=10015.0)
        self.assertEqual(bad, [])
        self.assertIn("원화 충분", info)
        bad, _ = held(10005.0, 10005.0, deny="order")                                                # 권한이 없는 것은 돈이 코인에 있어도 막는다
        self.assertEqual(len(bad), 1)
        self.assertIn("주문하기", bad[0])

    def test_a_money_error_with_money_in_the_account_is_still_a_blocker(self):
        ex = FakeEx()
        ex._call = mock.Mock(side_effect=ol.hx.H3Error("upbit POST /v1/orders/test -> 400 insufficient_funds_bid"))      # 계좌에는 5만 원이 있다는데 거절됐다
        _, bad, _ = self.run_check(ex=ex)
        self.assertEqual(len(bad), 1)
        self.assertIn("주문 테스트가 거절됐다", bad[0])

    def test_no_readable_quote_is_a_blocker(self):
        """제3세션 12/22 F: 모든 종목의 호가가 비어도 점검을 통과했다."""
        for bid, ask in ((0.0, 0.0), (100.0, 0.0), (100.2, 100.1), (None, 100.1), (100.0, "x")):
            with self.subTest(bid=bid, ask=ask):
                _, bad, info = self.run_check(bid=bid, ask=ask)
                self.assertEqual(bad, ["호가를 읽은 종목이 하나도 없다"])
                self.assertIn("호가를 읽지 못한 종목: SANC", " ".join(info))
        make = lambda params, d, version="": (ol.LiveTrader(params, FakeEx(), d, ol.load_state(d)), "")
        bad, _ = rd.check_live(self.dir, self.path, NOW, make=make, fetch=lambda ms: {}, bot_pids=lambda: [])
        self.assertEqual(bad, ["호가를 읽은 종목이 하나도 없다"])

    def test_stop_file_halt_and_missing_settings(self):
        open(os.path.join(self.dir, ol.STOP_NAME), "w").close()
        ol.save_state_file(self.dir, dict(ol.new_state(), halted=True))
        _, bad, _ = self.run_check()
        self.assertEqual(len(bad), 2)
        os.remove(self.path)
        _, bad, _ = self.run_check()
        self.assertIn("점수 설정 파일이 없다", bad[0])

    def test_an_old_loss_halt_does_not_block_a_start_without_loss_caps(self):
        """2026-12-27: 누적 −5천 원에 닿은 뒤라도 한도를 없앤 새 판을 올릴 수 있어야 한다. 점검은 상태 파일을 바꾸지 않는다."""
        ol.save_state_file(self.dir, dict(ol.new_state(), halted=True, cum_pnl=-5100.0))
        for caps, want in (({}, 1), ({"loss_cap_krw": 0, "daily_loss_cap_krw": 0}, 0)):
            self.cfg["pilot"] = caps
            self.write()
            _, bad, _ = self.run_check()
            self.assertEqual((len(bad), ol.load_state(self.dir)["halted"]), (want, True))

    def test_blind_window_can_be_opened_by_the_setting(self):
        self.cfg["pilot"] = {"blind_ok": True}
        self.write()
        _, bad, info = self.run_check(now=ol.BLIND_FROM + 1)
        self.assertEqual(bad, [])
        self.assertNotIn("사지 않게 돼 있다", " ".join(info))

    def test_coins_already_in_the_account_are_named(self):
        _, bad, info = self.run_check(ex=FakeEx(coins={"SANC": 50.0}))
        self.assertEqual(bad, [])
        self.assertIn("이미 있어 시범이 사지 않을 코인: SANC", " ".join(info))
        ex = FakeEx(coins={"SANC": 50.0})
        ex.balances = mock.Mock(side_effect=ol.hx.H3Error("끊김"))                                    # 알려 주기만 하는 것이라 못 읽어도 막지 않는다
        self.assertEqual(self.run_check(ex=ex)[1], [])

    def test_long_name_lists_are_cut(self):
        self.assertEqual((rd.some([]), rd.some(["A", "B"]), rd.some(["C%d" % i for i in range(12)])),
                         ("없음", "A, B", "C0, C1, C2, C3, C4, C5, C6, C7, C8, C9 … 모두 12개"))


class Unit(unittest.TestCase):
    def test_service_file_runs_the_live_pilot_and_does_not_loop_forever(self):
        """고문 판정 12/18 ③ D: 서버에 만드는 systemd 파일을 저장소에 그대로 적는다."""
        with open(os.path.join(HERE, "..", "scalp", "pilot", "ob-pilot-live.service"), encoding="utf-8") as f:
            lines = f.read().splitlines()
        for want in ("Environment=OB_PILOT_MODE=LIVE", "Environment=OB_PILOT_STATE_DIR=/home/ubuntu/ob_pilot_state", "User=ubuntu", "Restart=on-failure",
                     "StartLimitBurst=5", "ExecStart=/usr/bin/python3 /home/ubuntu/ob_pilot/scalp/pilot/ob_pilot.py", "KillSignal=SIGTERM"):
            self.assertIn(want, lines)
        self.assertFalse([x for x in lines if "KEY" in x or "TOKEN" in x])                          # 비밀값을 적지 않는다

    def test_the_daily_baseline_writes_where_the_live_pilot_reads_and_has_no_keys(self):
        d = os.path.join(HERE, "..", "scalp", "pilot")
        with open(os.path.join(d, "ob-baseline.service"), encoding="utf-8") as f:
            lines = f.read().splitlines()
        for want in ("Type=oneshot", "User=ubuntu", "Environment=OB_PILOT_STATE_DIR=/home/ubuntu/ob_pilot_state", "Environment=OB_WATCH_STATE_DIR=/home/ubuntu/ob_watch_state",
                     "ExecStart=/usr/bin/python3 /home/ubuntu/ob_pilot/scalp/pilot/ob_ready.py baseline", "InaccessiblePaths=-/home/ubuntu/bot/.env"):
            self.assertIn(want, lines)
        with open(os.path.join(d, "ob-baseline.timer"), encoding="utf-8") as f:
            self.assertEqual([x for x in f.read().splitlines() if "=" in x and not x.startswith(("#", "Description"))],
                             ["OnCalendar=*-*-* 00:20:00 UTC", "OnCalendar=*-*-* 00:50:00 UTC", "Persistent=true", "WantedBy=timers.target"])


if __name__ == "__main__":
    unittest.main()
