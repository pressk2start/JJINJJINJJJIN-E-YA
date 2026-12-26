# -*- coding: utf-8 -*-
"""매일 호가 중간 점검(scalp/research/ob_daily.py) 검사 — 손으로 만든 폴더로 끝까지 돌려 글을 본다."""
import contextlib
import datetime as dt
import glob
import gzip
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_run_ob as TR  # noqa: E402  (손으로 만든 폴더를 만드는 함수를 빌려 쓴다)

spec = importlib.util.spec_from_file_location("ob_daily", os.path.join(HERE, "..", "scalp", "research", "ob_daily.py"))
OD = importlib.util.module_from_spec(spec)
spec.loader.exec_module(OD)
UTC = dt.timezone.utc


class Daily(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = (OD.WS, OD.CLIPS, OD.OUT)
        OD.WS, OD.CLIPS, OD.OUT = (os.path.join(self.tmp.name, d) for d in ("ws", "ws_clips", "ob_daily"))
        os.makedirs(OD.WS); os.makedirs(OD.CLIPS)
        self.sent = []

    def tearDown(self):
        OD.WS, OD.CLIPS, OD.OUT = self.old
        self.tmp.cleanup()

    def run_daily(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = OD.main(list(argv) + ["--perm", "50", "--mem-mb", "0"], send=lambda title, body: self.sent.append((title, body)) or True)
        return code, buf.getvalue()

    def folder(self, days=10, later_days=0):
        """탐색 구간 days 일(하루 4건) + 검증 구간 later_days 일을 한 폴더에."""
        TR.make_folder(OD.CLIPS, dt.date(2026, 12, 3), days)
        if later_days:
            extra = os.path.join(self.tmp.name, "later")
            os.makedirs(extra)
            TR.make_folder(extra, dt.date(2026, 12, 24), later_days)
            rows = open(os.path.join(extra, "index.csv"), encoding="utf-8").read().split("\n")[1:]
            with open(os.path.join(OD.CLIPS, "index.csv"), "a", encoding="utf-8") as fh:
                fh.write("\n".join(r for r in rows if r) + "\n")
            for f in glob.glob(os.path.join(extra, "*.jsonl.gz")):
                shutil.copy(f, OD.CLIPS)

    def test_the_message_is_short_and_leaves_validation_answers_unopened(self):
        self.folder(days=10, later_days=2)
        code, out = self.run_daily()
        self.assertEqual(code, 0)
        self.assertEqual(len(self.sent), 1)
        title, body = self.sent[0]
        lines = body.split("\n")
        self.assertLessEqual(len(lines), 15)
        self.assertIn("급락 40건·10일", body)                              # 탐색 구간의 사건만
        self.assertIn("조건 없이 사면: +2% 먼저 50%, -2% 먼저 50%", body)   # 절반은 오르고 절반은 내리게 만든 폴더
        self.assertIn("통과 기준을 넘은 지표:", body)
        self.assertIn("검증 구간(12/24~) 사건 8건 — 손익은 1/14에 한 번에 엽니다.", body)
        self.assertIn("하루하루 순위는 바뀝니다", lines[-1])
        self.assertEqual(sum(1 for x in lines if x.startswith(" ")), 3)   # 지표 3개
        rep = open(os.path.join(OD.OUT, "report.md"), encoding="utf-8").read()
        self.assertIn("사건 40건, 10일", rep)
        feats = os.listdir(os.path.join(OD.OUT, "feat"))
        self.assertEqual(len(feats), 40)
        self.assertFalse([f for f in feats if "_202612" in f and f.split("_")[1][:8] >= "20261224"])   # 검증 구간의 구간은 지표도 계산하지 않았다
        self.assertFalse([f for f in os.listdir(os.path.join(OD.OUT, "trades_cache")) if f >= "2026-12-24"])   # 그 날들의 체결도 읽지 않았다
        self.assertEqual(open(os.path.join(OD.OUT, "last_message.txt"), encoding="utf-8").read().strip(), body)
        self.assertIn("최대 메모리", out)
        import run_ob
        self.assertLessEqual(len(run_ob.Trades.shared), OD.KEEP_DAYS)     # 체결은 최근 며칠만 메모리에 둔다
        # 다시 돌리면 지표는 저장해 둔 것을 쓰고 같은 글이 나온다
        code, _ = self.run_daily()
        self.assertEqual(self.sent[1][1].split("\n")[1:], body.split("\n")[1:])

    def test_raw_hour_files_are_used_until_the_trade_file_exists(self):
        self.folder(days=10)
        self.run_daily("--no-send")
        want = open(os.path.join(OD.OUT, "last_message.txt"), encoding="utf-8").read()
        # 마지막 날의 체결 보관 파일을 없애고, 같은 줄을 녹화 원본 꼴(시 파일, 호가 줄이 섞여 있음)로 둔다
        last = "2026-12-12"
        path = os.path.join(OD.CLIPS, "trades_%s.jsonl.gz" % last)
        rows = [json.loads(x) for x in gzip.open(path, "rt", encoding="utf-8")]
        os.remove(path)
        os.makedirs(os.path.join(OD.WS, last))
        for h in range(24):
            a = int(dt.datetime(2026, 12, 12, h, tzinfo=UTC).timestamp() * 1000)
            part = [r for r in rows if a <= r["recv_ts"] < a + 3600000]
            part.append(TR.ob(a + 1000, "KRW-AAA", 1000.0))               # 원본에는 호가 줄도 있다 — 무시해야 한다
            with gzip.open(os.path.join(OD.WS, last, "%02d.jsonl.gz" % h), "wt", encoding="utf-8") as g:
                g.write("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in sorted(part, key=lambda r: r["recv_ts"])))
        shutil.rmtree(OD.OUT)
        self.run_daily("--no-send")
        self.assertEqual(open(os.path.join(OD.OUT, "last_message.txt"), encoding="utf-8").read(), want)
        self.assertFalse(os.listdir(os.path.join(OD.OUT, "raw_trades")))  # 임시로 쓴 파일은 지운다

    def test_raw_hour_files_give_only_the_study_coins(self):
        """녹화 원본에는 이 연구 밖의 종목도 있다(12/09 부터 19종목). 원본에서는 구간 목록에 있는 종목의 체결만 읽는다 — 글은 같다."""
        self.folder(days=10)
        self.run_daily("--no-send")
        want = open(os.path.join(OD.OUT, "last_message.txt"), encoding="utf-8").read()
        last = "2026-12-12"
        path = os.path.join(OD.CLIPS, "trades_%s.jsonl.gz" % last)
        rows = [json.loads(x) for x in gzip.open(path, "rt", encoding="utf-8")]
        os.remove(path)
        os.makedirs(os.path.join(OD.WS, last))
        n_other = 0
        for h in range(24):
            a = int(dt.datetime(2026, 12, 12, h, tzinfo=UTC).timestamp() * 1000)
            part = [r for r in rows if a <= r["recv_ts"] < a + 3600000]
            for k in range(50):                           # 연구 밖 종목의 체결: 체결 번호가 연구 종목과 겹치고, 이름이 연구 종목으로 시작하는 것도 있다
                for code in ("KRW-BTC", "KRW-AAAX"):
                    part.append(TR.tr(a + 60000 * k, code, 5.0, 4.0, 1 + k))
                    n_other += 1
            with gzip.open(os.path.join(OD.WS, last, "%02d.jsonl.gz" % h), "wt", encoding="utf-8") as g:
                g.write("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in sorted(part, key=lambda r: r["recv_ts"])))
        self.assertEqual(OD.study_markets(), set(TR.MK))
        dest = os.path.join(self.tmp.name, "picked.jsonl.gz")
        n = OD.raw_trades_file(last, dest, OD.study_markets())
        got = [json.loads(x) for x in gzip.open(dest, "rt", encoding="utf-8")]
        self.assertEqual(n, len(rows))                    # 체결 보관 파일에 있던 줄 수 그대로
        self.assertEqual({r["code"] for r in got if "code" in r}, set(TR.MK))
        self.assertEqual(OD.raw_trades_file(last, dest, set()), sum(1 for r in rows if "_meta" in r))   # 종목이 없으면 _meta 줄만
        self.assertGreater(n_other, 2000)
        shutil.rmtree(OD.OUT)
        self.run_daily("--no-send")
        self.assertEqual(open(os.path.join(OD.OUT, "last_message.txt"), encoding="utf-8").read(), want)
        import run_ob
        self.assertEqual(set(run_ob.Trades.raw[last][0]), set(TR.MK))     # 메모리에 올린 체결도 연구 종목뿐
        # 구간 목록이 없으면 체결을 하나도 읽지 않는다
        os.remove(os.path.join(OD.CLIPS, "index.csv"))
        self.assertEqual(OD.study_markets(), set())

    def test_too_few_events_gives_a_plain_line_instead_of_a_ranking(self):
        self.folder(days=3)                               # 두 종목에 6건씩 — 가리기에는 모자란다
        code, _ = self.run_daily()
        body = self.sent[0][1]
        self.assertEqual(code, 0)
        self.assertIn("급락 12건·3일", body)
        self.assertIn("지표 순위는 아직 낼 수 없습니다", body)
        self.assertIn("가장 많은 종목 6건", body)
        self.assertNotIn(" 1) ", body)

    def test_guards(self):
        # 구간 목록이 없으면 그 사실만 알린다
        code, _ = self.run_daily()
        self.assertEqual((code, len(self.sent)), (1, 1))
        self.assertIn("index.csv", self.sent[0][1])
        # 디스크 여유가 3GB 아래면 쓰지 않고 끝낸다
        self.folder(days=10)
        real = OD.shutil.disk_usage
        OD.shutil.disk_usage = lambda p: type("U", (), {"free": 1e9})()
        try:
            code, out = self.run_daily()
        finally:
            OD.shutil.disk_usage = real
        self.assertEqual(code, 1)
        self.assertFalse(os.path.exists(OD.OUT))
        self.assertEqual(len(self.sent), 1)
        # 시간이 모자라면 그 사실을 알리고, 계산한 지표는 남긴다
        code, out = self.run_daily("--time-min", "0.02")
        self.assertIn("끝나지 않았습니다", self.sent[-1][1], out)       # 12/26 자동 검사에서 한 번 ValueError 로 나왔다(143번 되풀이해도 안 나옴) — 다음에는 까닭이 남게
        self.assertTrue(os.path.isdir(os.path.join(OD.OUT, "feat")))

    def test_one_clip_over_the_memory_cap_is_skipped_not_fatal(self):
        self.folder(days=10)
        sys.path.insert(0, OD.find_code())
        import run_ob
        real = getattr(run_ob.F, "_plain_features", run_ob.F.features)
        hit = []

        def fake(lines, market, t0_list, small=False):
            if not hit:                                   # 첫 구간에서 한 번 메모리가 모자란다
                hit.append((market, min(t0_list)))
                raise MemoryError
            return real(lines, market, t0_list, small=small)
        run_ob.F._plain_features = fake
        try:
            code, _ = self.run_daily()
        finally:
            run_ob.F._plain_features = real
        body = self.sent[0][1]
        self.assertEqual(code, 0)
        self.assertIn("메모리 상한으로 건너뛴 구간 1개", body)
        self.assertIn("급락 40건·10일", body)
        self.assertLessEqual(len(body.split("\n")), 15)
        self.assertEqual(len(os.listdir(os.path.join(OD.OUT, "feat"))), 39)   # 건너뛴 구간의 빈 파일은 남기지 않는다
        code, _ = self.run_daily()                        # 다음 날에는 그 구간도 계산된다
        self.assertNotIn("건너뛴", self.sent[1][1])
        self.assertEqual(len(os.listdir(os.path.join(OD.OUT, "feat"))), 40)

    def test_half_written_files_from_a_stopped_run_are_redone(self):
        self.folder(days=10)
        self.run_daily("--no-send")
        want = open(os.path.join(OD.OUT, "last_message.txt"), encoding="utf-8").read()
        feat = sorted(glob.glob(os.path.join(OD.OUT, "feat", "*.npz")))[0]
        tc = sorted(glob.glob(os.path.join(OD.OUT, "trades_cache", "*.npz")))[0]
        for f in (feat, tc):
            raw = open(f, "rb").read()
            open(f, "wb").write(raw[:len(raw) // 2])      # 반쪽 파일
        open(os.path.join(OD.OUT, "trades_cache", "2026-12-04.npz.tmp.npz"), "wb").write(b"x")
        code, _ = self.run_daily("--no-send")
        self.assertEqual(code, 0)
        self.assertEqual(open(os.path.join(OD.OUT, "last_message.txt"), encoding="utf-8").read(), want)
        self.assertFalse(glob.glob(os.path.join(OD.OUT, "trades_cache", "*.tmp.npz")))

    def test_a_broken_clip_file_ends_in_a_short_notice(self):
        self.folder(days=10)
        victim = sorted(glob.glob(os.path.join(OD.CLIPS, "KRW-*.jsonl.gz")))[0]
        raw = open(victim, "rb").read()
        open(victim, "wb").write(raw[:len(raw) // 2])     # 반쪽 구간 파일
        code, out = self.run_daily()
        self.assertEqual(len(self.sent), 1)
        self.assertIn("계산 중 오류(", self.sent[0][1])
        self.assertIn("Traceback", out)                   # 자세한 것은 로그에

    def test_the_token_never_reaches_the_log(self):
        os.environ["TELEGRAM_TOKEN"] = "12345:SECRET-TOKEN"
        try:
            def leaky(title, body):
                print("[tg_notify] 실패: https://api.telegram.org/bot12345:SECRET-TOKEN/sendMessage")
                return False
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertFalse(OD.send_message("제목", "본문", leaky))
        finally:
            del os.environ["TELEGRAM_TOKEN"]
        self.assertNotIn("SECRET-TOKEN", buf.getvalue())
        self.assertIn("bot***/sendMessage", buf.getvalue())

    def test_check_reports_what_the_install_needs(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(OD.main(["--check"]), 0)
        out = buf.getvalue()
        for word in ("numpy ", "run_ob.py", "ob_features.py", "ob_daily.py", "tg_notify", "디스크 여유"):
            self.assertIn(word, out)


if __name__ == "__main__":
    unittest.main()
