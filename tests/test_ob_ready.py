# -*- coding: utf-8 -*-
"""ob_ready 검사 — 서버 기록으로 점수 설정 만들기, 켜기 전 점검(가짜 거래소). 실제 주문을 내지 않는다."""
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


def write_rows(td, markets, n=2000, value=lambda i: 1e6 * (i % 200)):
    rng = random.Random(3)
    with open(os.path.join(td, "decisions_20261221.jsonl"), "w", encoding="utf-8") as f:
        for i in range(n):
            for m in markets:
                f.write(json.dumps({"t": int(NOW) - 60 * (n - i), "m": m, "bid_chg": rng.gauss(0, 0.3), "ask_chg": rng.gauss(0, 0.3),
                                    "share5": rng.random(), "value30": value(i), "bb": 100, "ba": 100.1}) + "\n")
        f.write("깨진 줄\n")


def candles(url):
    """30분봉 200개: 거래대금 1, 2, …, 200(백만). 가장 최근 것은 아직 끝나지 않은 봉."""
    import datetime
    out = []
    for k in range(200):
        t = NOW - 1800 * k
        out.append({"candle_date_time_utc": datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"), "candle_acc_trade_price": 1e6 * (200 - k)})
    return out


class Score(unittest.TestCase):
    def test_percentile(self):
        self.assertEqual(rd.percentile([1.0, 2.0, 3.0], 50), 2.0)
        self.assertEqual(rd.percentile([1.0, 2.0], 25), 1.25)
        self.assertEqual(rd.percentile([5.0], 100), 5.0)

    def test_the_file_it_makes_is_accepted_and_splits_into_thirds(self):
        with tempfile.TemporaryDirectory() as td:
            write_rows(td, ["KRW-SANC", "KRW-DOS"])
            cfg, notes = rd.build_score(td, NOW, get=candles, sleep=lambda s: None)
            self.assertEqual(sorted(cfg["markets"]), ["KRW-DOS", "KRW-SANC"])
            self.assertEqual(cfg["version"], "server-20261222")
            self.assertNotIn("pilot", cfg)                                                   # 검증 구간은 따로 정했을 때만 연다
            p = ob.check_config(cfg)
            self.assertEqual((p["order_krw"], p["max_open"], p["blind_ok"]), (10000, 1, False))
            mc = cfg["markets"]["KRW-SANC"]
            self.assertEqual(len(mc["bid_chg_q"]), 101)
            tiers = [ob.score_of(r, mc)["tier"] for r in rd.read_rows(td)["KRW-SANC"]]
            for k in (0, 1, 2):
                self.assertAlmostEqual(tiers.count(k) / len(tiers), 1 / 3.0, delta=0.01)
            self.assertEqual(sum("뺌" in x for x in notes), len(ob.MARKETS) - 2)

    def test_busy_cut_comes_from_finished_candles_not_from_the_old_rows(self):
        with tempfile.TemporaryDirectory() as td:
            write_rows(td, ["KRW-SANC"], value=lambda i: 9e15)                                # #664 판이 크게 부풀린 값
            cfg, _ = rd.build_score(td, NOW, get=candles, sleep=lambda s: None)
            self.assertAlmostEqual(cfg["markets"]["KRW-SANC"]["busy_cut"], 1e6 * (1 + 198 * 2 / 3.0), delta=1)   # 끝난 봉 199개(1 ~ 199백만)의 66.7 백분위

    def test_missing_half_hours_count_as_zero(self):
        got = rd.half_hour_values("KRW-SANC", NOW, get=lambda u: [c for i, c in enumerate(candles(u)) if i not in (5, 6)])
        self.assertEqual(len(got), 199)
        self.assertEqual(got.count(0.0), 2)

    def test_too_little_history_is_refused(self):
        with tempfile.TemporaryDirectory() as td:
            write_rows(td, ["KRW-SANC"], n=100)
            with self.assertRaises(ValueError):
                rd.build_score(td, NOW, get=candles, sleep=lambda s: None)

    def test_settings_that_would_never_buy_are_refused(self):
        with tempfile.TemporaryDirectory() as td:
            write_rows(td, ["KRW-SANC"], value=lambda i: 1.0)                                 # 한 번도 '거래 많음' 이 아니다
            with self.assertRaisesRegex(ValueError, "신호가 거의"):
                rd.build_score(td, NOW, get=candles, sleep=lambda s: None)

    def test_blind_switch_changes_only_that_setting(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "score.json")
            with self.assertRaises(ValueError):
                rd.set_blind(path, True)
            write_rows(td, ["KRW-SANC"])
            cfg, _ = rd.build_score(td, NOW, get=candles, sleep=lambda s: None)
            ob.save_json(path, cfg)
            rd.set_blind(path, True)
            with open(path, encoding="utf-8") as f:
                got = json.load(f)
            self.assertTrue(ob.check_config(got)["blind_ok"])
            self.assertEqual((got["markets"], got["version"]), (cfg["markets"], cfg["version"]))
            rd.set_blind(path, False)
            with open(path, encoding="utf-8") as f:
                self.assertFalse(ob.check_config(json.load(f))["blind_ok"])

    def test_the_copy_used_at_the_next_start_changes_too(self):
        """start_live.sh 는 score_all10.json 에서 설정을 다시 만든다: score.json 만 바꾸면 다음에 켤 때 되돌아간다."""
        with tempfile.TemporaryDirectory() as td:
            path, all10 = os.path.join(td, "score.json"), os.path.join(td, "score_all10.json")
            write_rows(td, ["KRW-SANC"])
            cfg, _ = rd.build_score(td, NOW, get=candles, sleep=lambda s: None)
            for p in (path, all10):
                ob.save_json(p, cfg)
            rd.set_blind(path, True)
            for p in (path, all10):
                with open(p, encoding="utf-8") as f:
                    self.assertIs(json.load(f)["pilot"]["blind_ok"], True)
            with open(all10, "w", encoding="utf-8") as f:
                f.write('{"pilot": {"x": 1}}')
            with self.assertRaises(ValueError):                                                # 한 파일이 틀리면 어느 것도 바꾸지 않는다
                rd.set_blind(path, False)
            with open(path, encoding="utf-8") as f:
                self.assertIs(json.load(f)["pilot"]["blind_ok"], True)
            with mock.patch.object(rd, "build_score", lambda *a, **k: (dict(cfg, version="new"), [])), \
                    mock.patch.dict(os.environ, {"OB_PILOT_STATE_DIR": td}), redirect_stdout(io.StringIO()):
                self.assertEqual(rd.main(["score", "--force"]), 0)
            for p in (path, all10):
                with open(p, encoding="utf-8") as f:
                    self.assertEqual(json.load(f)["version"], "new")
                self.assertTrue(os.path.exists(p + ".bak"))

    def test_an_existing_file_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "score.json")
            with open(path, "w", encoding="utf-8") as f:
                f.write('{"version": "advisor"}')
            old = os.environ.get("OB_PILOT_STATE_DIR")
            os.environ["OB_PILOT_STATE_DIR"] = td
            try:
                with redirect_stdout(io.StringIO()) as buf:
                    rc = rd.main(["score"])
            finally:
                os.environ.pop("OB_PILOT_STATE_DIR") if old is None else os.environ.update({"OB_PILOT_STATE_DIR": old})
            self.assertEqual(rc, 2)
            self.assertIn("SCORE_FAIL", buf.getvalue())
            with open(path, encoding="utf-8") as f:
                self.assertIn("advisor", f.read())


class FakeEx(object):
    def __init__(self, krw=50000.0, coins=None, deny=None):
        self.krw, self.coins, self.deny, self.calls = krw, coins or {}, deny, []

    def account(self, cur):
        if self.deny == "account":
            raise ol.hx.H3Error("upbit GET /v1/accounts -> 401 no_authorization_ip")
        return (self.krw if cur == "KRW" else self.coins.get(cur, 0.0)), 0.0

    def order(self, identifier):
        return None

    def place(self, *a, **k):
        raise AssertionError("점검은 실제 주문을 내지 않는다")

    def _call(self, method, path, query=None, body=None, private=False):
        self.calls.append((method, path, body))
        if self.deny == "order":
            raise ol.hx.H3Error("upbit POST /v1/orders/test -> 401 out_of_scope")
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
        self.assertEqual(ex.calls[0][2], {"market": "KRW-SANC", "side": "bid", "ord_type": "price", "price": "10000"})
        text = " ".join(info)
        self.assertIn("48시간 동안만", text)
        self.assertNotIn("50000", text)                                                             # 잔고 금액은 찍지 않는다

    def test_each_blocker_is_named(self):
        cases = [("원화가", dict(ex=FakeEx(krw=5000.0))), ("허용 IP", dict(ex=FakeEx(deny="account"))), ("주문하기", dict(ex=FakeEx(deny="order"))),
                 ("옛 봇", dict(pids=(7,))), ("검증 구간", dict(now=ol.BLIND_FROM + 1)), ("모든 종목의 호가 차이", dict(ask=102.0))]
        for word, kw in cases:
            with self.subTest(word=word):
                _, bad, _ = self.run_check(**kw)
                self.assertEqual(len(bad), 1)
                self.assertIn(word, bad[0])

    def test_no_readable_quote_is_a_blocker(self):
        """제3세션 12/22 F: 모든 종목의 호가가 비어도 점검을 통과했다."""
        for bid, ask in ((0.0, 0.0), (100.0, 0.0), (100.2, 100.1)):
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


class Unit(unittest.TestCase):
    def test_service_file_runs_the_live_pilot_and_does_not_loop_forever(self):
        """고문 판정 12/18 ③ D: 서버에 만드는 systemd 파일을 저장소에 그대로 적는다."""
        with open(os.path.join(HERE, "..", "scalp", "pilot", "ob-pilot-live.service"), encoding="utf-8") as f:
            lines = f.read().splitlines()
        for want in ("Environment=OB_PILOT_MODE=LIVE", "Environment=OB_PILOT_STATE_DIR=/home/ubuntu/ob_pilot_state", "User=ubuntu", "Restart=on-failure",
                     "StartLimitBurst=5", "ExecStart=/usr/bin/python3 /home/ubuntu/ob_pilot/scalp/pilot/ob_pilot.py", "KillSignal=SIGTERM"):
            self.assertIn(want, lines)
        self.assertFalse([x for x in lines if "KEY" in x or "TOKEN" in x])                          # 비밀값을 적지 않는다


if __name__ == "__main__":
    unittest.main()
