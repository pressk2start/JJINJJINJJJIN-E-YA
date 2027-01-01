# -*- coding: utf-8 -*-
"""ob_pack(신호들의 기록을 모아 텔레그램으로) 검사 — 줄여 담았다가 되살리면 호가는 그대로 · 잔량은 1% 안 · 시각은 0.1초 안인가, 되살린 것으로 셈해도 답이 같은가, 겹치는 읽기를 한 번만 담는가,
1/14 전의 10종목과 보낸 것을 빼는가, 토큰을 찍지 않는가, 못 보낸 것을 보낸 것으로 적지 않는가, 매매 프로그램과 떨어져 있는가."""
import contextlib
import email
import gzip
import io
import json
import math
import os
import random
import re
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
PILOT = os.path.join(HERE, "..", "scalp", "pilot")
sys.path.insert(0, PILOT)
import ob_cause as oc  # noqa: E402
import ob_live as ol  # noqa: E402
import ob_pack as pk  # noqa: E402
import ob_paths as op  # noqa: E402
import ob_tide as ot  # noqa: E402

T = op.START + 2 * 86400.0 + 40000
TOKEN = "123:secret-token"


class Market(object):
    """한 종목의 여섯 시간: 5초마다의 호가 · 잔량 · 1분마다의 점수 · 체결. 신호마다의 파일은 모두 여기서 잘라 낸다(실제 기록처럼 겹치는 읽기는 값이 같고, 읽는 시각과 시장의 값은 종목끼리 같다)."""

    def __init__(self, m, seed=1, px=1234.0, tick=1.0, hours=6.0, sizes=True):
        r, all_ = random.Random(seed), random.Random(99)
        self.m, self.rows, self.mins, self.trades, mid, self.restarts = m, [], [], [], px, []
        b, a, t, book = 5000.0, 5000.0, T - 2000 + all_.random(), 0.0
        while t < T + 3600 * hours:
            mid = max(tick * 20, mid + tick * r.choice((-1, 0, 0, 0, 1)))
            bid = round(round(mid / tick) * tick, 8)
            b, a = (max(5.0, x * math.exp(r.gauss(0, 0.05))) for x in (b, a))
            book = t - r.random() * 3 if r.random() < 0.7 else book
            row = [bid, round(bid + tick * r.choice((1, 1, 2)), 8)] + [float("%.5g" % x) for x in (b, a, b / 3, a / 3)] + [round(r.random() * 1e6) if r.random() < 0.5 else 0, bid]
            self.rows.append((t, row + ([float("%.5g" % (b / 9)), None if r.random() < 0.1 else float("%.5g" % (a / 9)), book] if sizes else [])))
            clock, mk = all_.random(), [150000000.0 + len(self.mins), round(all_.gauss(0, 0.1), 4), round(all_.gauss(0, 1), 4), round(all_.random() * 100, 1)]
            if int(t // 60) != int((t - 5) // 60):
                on = r.random() < 0.3
                sc = [round(r.random(), 5) for _ in range(3)]
                x = {"v": [int(on), 1, round(1e7 * r.random()), round(sc[0] - sc[1] + sc[2], 5)] + sc, "mk": mk, "rest": round(r.gauss(0, 1), 4)}
                x.update({"by": [round(r.gauss(0, 1), 4), int(r.random() < 0.2), round(r.gauss(0, 0.3), 4)]} if on else {}, **({"late": 1} if r.random() < 0.1 else {}))
                self.mins.append((t, x if r.random() < 0.95 else {"v": [], "mk": x["mk"]}))
            self.trades += [(t + 5 * r.random(), r.random() < 0.5, 5000 * math.exp(r.gauss(2, 1))) for _ in range(r.choice((0, 0, 1, 3)))]
            t += 5.0 + clock * 0.03

    def signal(self, k, kind="signal", wait=0, **more):
        """k 째 읽기에 난 신호 → (번호, raw 의 줄들, flow). wait = 체결을 확인해 기록을 시작하기까지의 읽기 수(머리의 from)."""
        t, (bid, ask) = self.rows[k][0], self.rows[k][1][:2]
        oid = "%s-%d-%s" % ("sig" if kind == "signal" else "obp", k, self.m[4:])
        head = dict({"id": oid, "kind": kind, "m": self.m, "t": t, "from": round(self.rows[k + wait][0] - t, 2), "entry": ask, "paid": ask * 1.0005, "bb": bid, "ba": ask, "ver": "v", "sig": {"score": 1.5, "r_bid": 0.9, "r_ask": 0.1, "r_share": 0.7},
                     "t_on": 0.0, "x": None, "late": "", "late4": "", "again": 1, "at": {"on": 0, "mk": [1.5e8, 0.0, 0.0, 50.0]}, "by": [0.1, 0, 0.0], "mid": (bid + ask) / 2, "rest": {"KRW-P": 10.0, "KRW-Q": 3.0}}, **more)
        body = [(s, 1, [s] + r[:8] + (r[8:10] + [round(r[10] - t, 3)] if len(r) > 8 else [])) for s, r in ((round(at - t, 2), r) for at, r in self.rows) if -1800 <= s <= 14404]
        body += [(s, 0, dict(x, v=[s] + x["v"])) for s, x in ((round(at - t, 2), x) for at, x in self.mins) if head["from"] < s <= 14404]
        body += [(round(at - t, 2), 2, {"restart": 1}) for at in self.restarts if at > t] + [(300.0, 3, {"vs": [5, 0.1, 0.2, 50.0, 2]})]
        if kind == "buy":
            body.append((4000.0, 3, {"sell": {"t": t + 4000.5, "id": oid, "why": "stop", "bb": bid, "avg": bid, "funds": 5900.0, "fee": 3.0, "pnl_krw": -60.5, "closed": True}}))
        bins = {}
        for at, buy, won in self.trades:
            if -1800 <= at - t <= 14400:
                b = bins.setdefault(int((at - t) // 5), [0.0, 0.0, 0, 0, 0.0, 0.0])
                b[1 - buy], b[3 - buy], b[5 - buy] = b[1 - buy] + won, b[3 - buy] + 1, max(b[5 - buy], won)
        lines = [{"head": head}, {"past": [[-60 * j, float("%.7g" % (bid * (1 + j * 1e-4)))] for j in range(240, 0, -1)]}, {"cuts": [0.2, 0.9, 100.0]}] + [x for _s, _i, x in sorted(body, key=lambda b: b[:2])]
        return oid, lines, {"id": oid, "m": self.m, "t": t, "full": True, "bin_sec": 5, "bins": [[n] + [round(v) for v in b] for n, b in sorted(bins.items())]}


def write(path, text, packed=True):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with (gzip.open if packed else open)(path, "wt", encoding="utf-8") as f:
        f.write(text)


class Base(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.dir = td.name
        self.state, self.probe, self.own, self.back = (os.path.join(self.dir, x) for x in ("state", "probe", "own", "back"))
        os.mkdir(self.own)

    def put(self, got, flow=True, more=""):
        oid, lines, bins = got
        day = pk.ob.utc_day(lines[0]["head"]["t"]).replace("-", "")
        write(os.path.join(self.state, "paths", "raw", day, oid + ".jsonl.gz"), "".join(json.dumps(x) + "\n" for x in lines) + more)
        if flow:
            write(os.path.join(self.probe, "flow", day, oid + ".json.gz"), json.dumps(bins))
        return got

    def pack(self, sent=(), now=T + 30 * 3600):
        groups, *left = pk.todo(self.state, self.probe, set(sent), now)
        return pk.pack(groups, self.own), left

    def open(self, parts):
        return list(pk.opened([p.path + ".txt" for p in parts]))


class RoundTrip(Base):
    def near(self, a, b, share):
        self.assertEqual(a is None, b is None)
        if a is not None:
            self.assertLessEqual(abs(a - b), abs(a) * share + 1e-9, (a, b))

    def same(self, lines, back, bins, flow):
        """되살린 줄이 원래 줄과 같은가: 호가 · 신호 · 그 분의 모습 · 시장은 그대로, 잔량은 0.5%, 금액은 1%, 시각은 0.1초 안."""
        self.assertEqual(back[0]["head"], dict(lines[0]["head"], rest={"담지 않음": 2}))
        for a, b in zip(lines[1]["past"], back[1]["past"]):
            self.assertEqual(a[0], b[0])
            self.near(a[1], b[1], 6e-5)
        kinds = lambda xs: ["row" if isinstance(x, list) else sorted(set(x) - {"mk", "rest", "by", "late", "hot"})[0] for x in xs]      # noqa: E731
        want = [x for x in lines[2:] if isinstance(x, list) or len(x.get("v", (0, 0))) > 1]                # 값을 못 낸 분은 담지 않는다
        self.assertEqual(kinds(want), kinds(back[2:]))
        for a, b in zip(want, back[2:]):
            if isinstance(a, list):
                self.assertLessEqual(abs(a[0] - b[0]), 0.106)
                self.assertEqual([a[0] <= x for x in (0.0, lines[0]["head"]["from"])], [b[0] <= x for x in (0.0, lines[0]["head"]["from"])])      # 판단한 때의 읽기가 '산 뒤' 로 넘어가지 않는다
                self.assertEqual((a[1:3], bool(a[7]), len(a)), (b[1:3], bool(b[7]), len(b)))
                self.assertEqual(a[8] if a[7] else None, b[8])
                for i in (3, 4, 5, 6) + ((9, 10) if len(a) > 9 else ()):
                    self.near(a[i], b[i], 0.0051)
            elif "v" in a:
                self.assertLessEqual(abs(a["v"][0] - b["v"][0]), 0.106)
                self.assertEqual((a["v"][1:3], a.get("by"), a.get("late"), a["mk"], a["rest"]), (b["v"][1:3], b.get("by"), b.get("late"), b["mk"], b["rest"]))
                self.near(a["v"][3], b["v"][3], 0.0051)
                for p, q in zip(a["v"][4:], b["v"][4:]):
                    self.assertLessEqual(abs(p - q), 0.0021)
            elif "sell" in a or "vs" in a or "restart" in a:
                self.assertEqual(a, b)
            else:
                self.assertEqual(a["cuts"], b["cuts"])
        self.assertEqual([b[0] for b in bins["bins"]], [b[0] for b in flow["bins"]])
        for a, b in zip(bins["bins"], flow["bins"]):
            self.assertEqual(a[3:5], b[3:5])
            for i in (1, 2):
                self.near(a[i], b[i], 0.0102)
        self.assertEqual([flow[k] for k in ("id", "m", "t", "full", "bin_sec")], [bins[k] for k in ("id", "m", "t", "full", "bin_sec")])

    def test_everything_comes_back(self):
        """겹치는 신호 넷(산 것 둘, 하나는 체결을 네 번째 읽기에야 확인했다) · 다른 종목 하나(값이 작고 끝의 셋이 없는 옛 꼴) · 다시 띄운 곳 하나."""
        a, b = Market("KRW-A", 1), Market("KRW-B", 2, px=0.0421, tick=0.0001, sizes=False)
        a.restarts = [a.rows[1000][0]]
        put = [self.put(x) for x in (a.signal(400), a.signal(600, "buy"), a.signal(837, "buy", wait=3), a.signal(1200), b.signal(500))]
        parts, left = self.pack()
        self.assertEqual((len(parts), left, sorted(parts[0].ids), parts[0].kinds.count("buy")), (1, [0, 0], sorted(x[0] for x in put), 2))
        got = {h["id"]: (lines, flow) for h, lines, flow in self.open(parts)}
        self.assertEqual(len(got), 5)
        for oid, lines, bins in put:
            self.same(lines, got[oid][0], bins, got[oid][1])

    def test_the_reading_at_the_decision_stays_at_the_decision(self):
        """앞 신호가 담은 읽기에서 난 신호: 시각을 0.1초 칸으로 담느라 판단한 때의 읽기가 0.1초 뒤로 밀려 '산 뒤' 의 것이 되지 않는다."""
        a = Market("KRW-A", 1)
        since = [t - a.rows[400][0] for t, _ in a.rows]
        late = [k for k in range(500, 3000) if round(10 * round(since[k], 2)) > round(10 * since[k])][:2]
        put = [self.put(x) for x in [a.signal(400)] + [a.signal(k) for k in late]]
        got = {h["id"]: (lines, flow) for h, lines, flow in self.open(self.pack()[0])}
        self.assertEqual(len(got), 3)
        for oid, lines, bins in put:
            self.assertEqual([x[0] for x in got[oid][0] if isinstance(x, list) and abs(x[0]) < 1], [0.0])
            self.same(lines, got[oid][0], bins, got[oid][1])

    def test_what_overlaps_is_written_once(self):
        a = Market("KRW-A", 3)
        for k in (400, 500, 600, 700):
            self.put(a.signal(k))
        groups, *_ = pk.todo(self.state, self.probe, set(), T + 30 * 3600)
        coin = pk.Coin("KRW-A")
        for _t, raw, flow in sorted(next(iter(groups.values()))["KRW-A"]):
            with gzip.open(raw, "rt", encoding="utf-8") as f, gzip.open(flow, "rt", encoding="utf-8") as g:
                coin.add(f, json.load(g))
        at = [r[0] for r in coin.rows]
        self.assertEqual(at, sorted(at))
        self.assertGreater(min(b - a for a, b in zip(at, at[1:])), 4.9)
        want = [t for t, _ in a.rows if a.rows[400][0] - 1800 <= t <= a.rows[700][0] + 14404]
        self.assertEqual(len(at), len(want))                                                    # 신호 넷의 길이를 더한 것이 아니라 이은 길이만큼
        mins = [r[0] for r in coin.mins]
        self.assertEqual((mins, len(set(round(t) for t in mins))), (sorted(mins), len(mins)))

    def test_the_same_answers_come_out_of_what_came_back(self):
        """파는 법마다의 답(ob_paths) · 까닭(ob_cause) · 흐름(ob_tide): 되살린 폴더를 지금 있는 셈 도구가 그대로 읽고, '지금의 법' 은 0.1초 안에서 같다."""
        for i, m in enumerate("ABC"):
            coin = Market("KRW-" + m, 10 + i, px=300.0 + 100 * i)
            for k in (400, 900):
                self.put(coin.signal(k))
        parts, _ = self.pack()
        self.assertEqual(pk.restore([p.path + ".txt" for p in parts], self.back), 6)
        day = os.listdir(os.path.join(self.back, "paths", "raw"))[0]
        for fn in os.listdir(os.path.join(self.back, "paths", "raw", day)):
            a, b = (op.load(os.path.join(root, "paths", "raw", day, fn)).row() for root in (self.state, self.back))
            self.assertEqual(a["full"] and b["full"], True)
            for k in a["out"]:
                if k in ("now", "s10", "s15", "s12", "s08", "s10be", "stage", "hold"):
                    self.assertEqual((a["out"][k][1:], abs(a["out"][k][0] - b["out"][k][0]) <= 0.106), (b["out"][k][1:], True), (fn, k))
            self.assertEqual([[(round(x[1], 6), x[3], x[4]) for x in g] for g in a["again"]["s10"]], [[(round(x[1], 6), x[3], x[4]) for x in g] for g in b["again"]["s10"]])
        for mod in (oc, ot):
            a, b = (mod.recount(os.path.join(s, "paths"), os.path.join(f, "flow")) for s, f in ((self.state, self.probe), (self.back, self.back)))
            self.assertEqual((len(a), len(b)), (6, 6))
            for x, y in zip(sorted(a, key=lambda r: r["id"]), sorted(b, key=lambda r: r["id"])):
                self.assertEqual(x["out"]["base"][1:], y["out"]["base"][1:])

    def test_broken_files_do_not_stop_the_rest(self):
        a, b = Market("KRW-A", 4), Market("KRW-B", 5)
        good = self.put(a.signal(400), more='[14405.0,12')                                     # 쓰다 만 줄
        self.put(b.signal(400))
        self.put(a.signal(600))
        day = os.path.join(self.state, "paths", "raw", os.listdir(os.path.join(self.state, "paths", "raw"))[0])
        with open(os.path.join(day, "sig-600-A.jsonl.gz"), "r+b") as f:                         # 반만 남은 파일
            f.truncate(os.path.getsize(f.name) // 2)
        with open(os.path.join(day, "sig-9-Z.jsonl.gz"), "wb") as f:
            f.write(b"not gzip")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            parts, _ = self.pack()
        self.assertEqual((sorted(parts[0].ids), out.getvalue().count("읽지 못했다")), (["sig-400-A", "sig-400-B"], 1))
        got = {h["id"]: x for h, *x in self.open(parts)}
        self.same(good[1], got[good[0]][0], good[2], got[good[0]][1])

    def test_a_signal_with_no_flow_or_no_trades(self):
        a = Market("KRW-A", 6)
        oid, lines, bins = a.signal(400)
        self.put((oid, lines, bins), flow=False)
        b = Market("KRW-B", 7)
        b.trades = []
        self.put(b.signal(400))
        for d, _, fns in os.walk(self.state):
            for fn in fns:
                os.utime(os.path.join(d, fn), (1, 1))                                           # 적은 지 하루가 넘었다
        parts, left = self.pack()
        got = {h["id"]: flow for h, _l, flow in self.open(parts)}
        self.assertEqual((left, got[oid], got["sig-400-B"]["bins"]), ([0, 0], None, []))

    def test_the_file_is_plain_text_with_a_note_on_how_to_open_it(self):
        self.put(Market("KRW-A", 8).signal(400))
        parts, _ = self.pack()
        with open(parts[0].path + ".txt", "rb") as f:
            text = f.read()
        lines = text.decode("ascii", "replace").split("\n")
        self.assertIn(b"ob_pack.py --open", text.split(b"\n")[0])
        self.assertTrue(all(len(x) <= 3750 and re.fullmatch(r"[!-~]+", x) for x in lines[1:-1]))
        self.assertEqual((lines[-1], os.listdir(self.own)), ("", ["part1.txt"]))                # 누른 것은 지운다
        with self.assertRaises(ValueError):
            with mock.patch.object(pk, "VER", 2):
                self.open(parts)

    def test_it_is_cut_into_parts_that_open_on_their_own(self):
        for i, m in enumerate("ABC"):
            self.put(Market("KRW-" + m, 20 + i).signal(400))
        with mock.patch.object(pk, "PART", 0):
            parts, _ = self.pack()
        self.assertEqual([p.ids for p in parts], [["sig-400-A"], ["sig-400-B"], ["sig-400-C"]])
        for p in parts:
            (head, lines, _flow), = self.open([p])
            self.assertEqual(head["id"], p.ids[0])
            self.assertTrue(all(x["mk"] for x in lines if isinstance(x, dict) and "v" in x))    # 시장의 값도 파일마다 들어 있다


class WhatGoes(Base):
    def ids(self, **kw):
        groups, hidden, waiting = pk.todo(self.state, self.probe, kw.get("sent", set()), kw.get("now", T + 30 * 3600))
        return sorted(os.path.basename(raw)[:-9] for d in groups.values() for xs in d.values() for _t, raw, _f in xs), hidden, waiting

    def test_the_ten_coins_wait_until_the_study_opens(self):
        """급락 연구의 검증 구간(~ 1/13)에 난 기존 10종목의 신호는 1/14 까지 나가지 않는다. 산 것도 그렇다. 수만 적는다."""
        a = Market("KRW-A", 1, hours=0.6)
        for i, m in enumerate(ol.BLIND_MARKETS):
            a.m = m
            self.put(a.signal(400 + i, "buy" if i % 2 else "signal", rest={}))
        a.m = "KRW-A"
        self.put(a.signal(450))
        self.assertEqual(self.ids(), (["sig-450-A"], 10, 0))
        self.assertEqual(self.ids(now=ol.BLIND_UNTIL - 1)[1:], (10, 0))
        got, hidden, _ = self.ids(now=ol.BLIND_UNTIL)
        self.assertEqual((len(got), hidden), (11, 0))
        late = ol.BLIND_UNTIL + 10 - a.rows[420][0]
        a.rows, a.m = [(t + late, r) for t, r in a.rows], "KRW-DOS"                             # 구간이 지난 뒤에 난 것은 처음부터 간다
        self.put(a.signal(420))
        self.assertIn("sig-420-DOS", self.ids(now=ol.BLIND_UNTIL + 90000)[0])

    def test_filtered_old_sent_and_not_ready_ones_stay(self):
        a = Market("KRW-A", 1, hours=0.6)
        self.put(a.signal(400, skip=1))                                                         # 급등한 뒤라 거른 것
        self.put(a.signal(401, skip=2))                                                         # 호가 차이로 거른 것은 간다(사는 조건을 바꿔 볼 때 쓴다)
        self.put(a.signal(402))
        self.put(a.signal(403), flow=False)                                                     # 체결이 아직 모이지 않았다
        oid, lines, bins = a.signal(404)
        lines[0]["head"]["t"] = op.START - 1.0
        self.put((oid, lines, bins))
        path = next(os.path.join(d, f) for d, _, fs in os.walk(self.state) for f in fs if f.startswith("sig-403"))
        now = os.path.getmtime(path) + 86400
        self.assertEqual(self.ids(now=now - 60), (["sig-401-A", "sig-402-A"], 0, 1))
        self.assertEqual(self.ids(now=now + 1), (["sig-401-A", "sig-402-A", "sig-403-A"], 0, 0))      # 하루를 기다려도 없으면 없이 간다
        self.assertEqual(self.ids(now=now - 60, sent={"sig-401-A"}), (["sig-402-A"], 0, 1))

    def test_nothing_recorded_yet(self):
        self.assertEqual(self.ids(), ([], 0, 0))


class Telegram(object):
    """가짜 텔레그램: 받은 것을 적어 두고, answers 를 차례로 돌려준다(다 쓰면 마지막 것)."""

    def __init__(self, *answers):
        self.got, self.answers = [], list(answers or [b'{"ok": true}'])

    def __call__(self, req, timeout=None):
        msg = email.message_from_bytes(b"Content-Type: " + req.get_header("Content-type").encode() + b"\r\n\r\n" + req.data)
        parts = {p.get_param("name", header="content-disposition"): p for p in msg.get_payload()}
        self.got.append((req.full_url, {k: p.get_payload(decode=True) for k, p in parts.items()}, parts["document"].get_filename(), timeout))
        x = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(x, Exception):
            raise x
        return io.BytesIO(x)


class Sending(Base):
    def run_main(self, tg, env_file=True, argv=(), **more):
        path = os.path.join(self.dir, "env")
        if env_file:
            write(path, "UPBIT_ACCESS_KEY=key-one\nUPBIT_SECRET_KEY=key-two\nTELEGRAM_TOKEN=%s\nTG_CHATS=11,22\n" % TOKEN, packed=False)
        env = {"OB_PILOT_STATE_DIR": self.state, "OB_PROBE_DIR": self.probe, "OB_PACK_DIR": self.own, "OB_PILOT_ENV_FILE": path, "PATH": os.environ.get("PATH", ""), **more}
        out = io.StringIO()
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(pk.urllib.request, "urlopen", tg), mock.patch.object(pk.time, "sleep"), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            rc = pk.main(list(argv))
        for secret in ("secret-token", "key-one", "key-two", "api.telegram.org"):
            self.assertNotIn(secret, out.getvalue())
        return rc, out.getvalue()

    def sent(self):
        path = os.path.join(self.own, "sent.txt")
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as f:
            return sorted(f.read().split())

    def setUp(self):
        super().setUp()
        a = Market("KRW-A", 1)
        self.lines = [self.put(a.signal(400, "buy")), self.put(a.signal(600)), self.put(Market("KRW-B", 2).signal(400))]

    def test_it_goes_to_the_same_place_as_the_notices_and_only_once(self):
        tg = Telegram()
        rc, out = self.run_main(tg)
        self.assertEqual((rc, len(tg.got)), (0, 2))
        for (url, parts, name, timeout), chat in zip(tg.got, (b"11", b"22")):
            self.assertEqual((url, parts["chat_id"], set(parts), timeout), ("https://api.telegram.org/bot%s/sendDocument" % TOKEN, chat, {"chat_id", "caption", "document"}, 300))
            self.assertRegex(name, r"^ob_records_\d{4}_\d{4}_1of1\.txt$")
            text = parts["caption"].decode("utf-8")
            self.assertIn("신호 3번(산 것 1번)", text)
            self.assertLessEqual(len(text), 1024)                                               # 텔레그램이 받는 길이
            got = os.path.join(self.dir, "got.txt")
            with open(got, "wb") as f:
                f.write(parts["document"])
            self.assertEqual(sorted(h["id"] for h, _l, _f in pk.opened([got])), ["obp-400-A", "sig-400-B", "sig-600-A"])
            for secret in (b"key-one", b"key-two", TOKEN.encode()):
                self.assertNotIn(secret, parts["document"] + parts["caption"])
        self.assertEqual((self.sent(), os.listdir(self.own)), (["obp-400-A", "sig-400-B", "sig-600-A"], ["sent.txt"]))
        self.assertIn("보낸 파일 1 / 1", out)
        rc, out = self.run_main(tg)                                                             # 보낼 것이 없으면 아무것도 보내지 않는다
        self.assertEqual((rc, len(tg.got)), (0, 2))
        self.put(Market("KRW-C", 3).signal(400))
        self.run_main(tg)
        self.assertEqual((len(tg.got), self.sent()[1:3]), (4, ["sig-400-B", "sig-400-C"]))

    def test_what_did_not_arrive_goes_again_next_time(self):
        down = urllib.error.HTTPError("https://api.telegram.org/bot%s/sendDocument" % TOKEN, 413, "too big " + TOKEN, {}, None)
        for answer in (down, TimeoutError(TOKEN), b'{"ok": false}', b"<html>"):
            tg = Telegram(answer)
            rc, out = self.run_main(tg)
            self.assertEqual((rc, len(tg.got), self.sent(), os.listdir(self.own)), (1, 6, [], []))      # 세 번씩, 두 곳에. 파일은 남기지 않는다
            self.assertIn("보낸 파일 0 / 1", out)
        tg = Telegram(down, b'{"ok": true}')                                                    # 한 곳이라도 받으면 된 것이다
        self.assertEqual((self.run_main(tg)[0], len(tg.got), len(self.sent())), (0, 2, 3))

    def test_one_part_failing_keeps_only_that_part(self):
        with mock.patch.object(pk, "PART", 0):
            tg = Telegram(*[b'{"ok": true}'] * 2 + [TimeoutError()])
            rc, _ = self.run_main(tg)
        self.assertEqual((rc, self.sent()), (1, ["obp-400-A", "sig-600-A"]))
        self.assertEqual([x[2][-8:] for x in tg.got[:3]], ["1of2.txt", "1of2.txt", "2of2.txt"])

    def test_without_settings_nothing_is_made(self):
        tg = Telegram()
        rc, out = self.run_main(tg, env_file=False)
        self.assertEqual((rc, tg.got, os.listdir(self.own)), (1, [], []))
        self.assertIn("텔레그램 설정이 없어", out)

    def test_to_a_folder_and_back_without_telegram(self):
        tg, to = Telegram(), os.path.join(self.dir, "here")
        write(os.path.join(to, "part7.txt"), "지난번에 하다 만 것", packed=False)
        write(os.path.join(to, "mine.txt"), "남의 파일", packed=False)
        rc, out = self.run_main(tg, env_file=False, argv=("--to", to))
        self.assertEqual((rc, tg.got, sorted(os.listdir(to)), self.sent()), (0, [], ["mine.txt", "part1.txt"], []))
        rc, out = self.run_main(tg, argv=("--open", os.path.join(to, "part1.txt"), "--to", self.back))
        self.assertIn("되살린 신호 3번", out)
        self.assertEqual(len([f for d, _, fs in os.walk(self.back) for f in fs]), 6)
        self.assertEqual(self.run_main(tg, argv=("--open", "x.txt"))[0], 2)


class Apart(unittest.TestCase):
    def test_the_trading_program_does_not_know_it(self):
        for fn in ("ob_live.py", "ob_pilot.py", "ob_paths.py", "ob_probe.py", "ob-pilot-live.service"):
            with open(os.path.join(PILOT, fn), encoding="utf-8") as f:
                self.assertNotIn("ob_pack", f.read(), fn)

    def test_the_service_is_slow_small_and_reads_only(self):
        with open(os.path.join(PILOT, "ob-pack.service"), encoding="utf-8") as f:
            text = f.read()
        for line in ("Type=oneshot", "User=ubuntu", "Nice=19", "CPUQuota=20%", "MemoryMax=150M", "ReadOnlyPaths=/home/ubuntu/ob_pilot_state /home/ubuntu/ob_probe_state", "Environment=OB_PACK_DIR=/home/ubuntu/ob_pack_state"):
            self.assertIn(line + "\n", text)
        self.assertNotIn("[Install]", text)                                                     # 켜질 때 저절로 돌지 않는다: 새 판을 올릴 때만
        with open(os.path.join(PILOT, "ob_pack.py"), encoding="utf-8") as f:
            code = f.read()
        for word in ("UPBIT_", "Exchange", r"\bplace\(", "/v1/"):
            self.assertIsNone(re.search(word, code), word)


if __name__ == "__main__":
    unittest.main()
