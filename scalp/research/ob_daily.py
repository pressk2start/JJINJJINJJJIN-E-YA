#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""매일 호가 중간 점검 — 누적 결과를 텔레그램 한 통으로 (고문 판정 2026-12-07 ②).

하는 일 (서버, 하루 한 번)
    자르기 도구(ws_crash_clip.py)가 쌓아 둔 data/ws_clips/ 를 읽어, 탐색 구간(2026-12-03 ~ 12-23)의 급락 사건과 작은 급락에 대해
    지표 108개와 답을 계산하고(run_ob.py 의 explore_kind 를 그대로 부른다 — 12/24 본 분석과 같은 숫자), 누적 요약을 텔레그램으로 보낸다.
    지표는 구간마다 한 번만 계산해 data/ob_daily/feat/ 에 두고, 답과 가리기는 날마다 누적분 전체로 다시 낸다.
지키는 것
    - 새 지표·새 규칙을 넣지 않는다. 이 파일은 run_ob.py 의 결과를 줄여 보낼 뿐이다.
    - 12/24 00:00 UTC 이후 사건의 답(손익)은 계산도 표시도 하지 않는다(검증 구간, 1/14 에 한 번 연다). 그 사건들은 수만 센다.
    - 읽기만 한다: data/ws, data/ws_clips 는 건드리지 않는다. 쓰는 곳은 data/ob_daily/ 뿐이다(녹화기의 정리 대상 밖).
    - 실패해도 녹화기와 자르기 도구에 영향이 없다(따로 도는 프로세스). 디스크 여유가 3GB 아래면 쓰지 않고 끝낸다.
    - 실행 시간 상한(기본 20분)과 메모리 상한(기본 주소 공간 330MB, 실제 메모리로는 250MB쯤 — 서버 메모리가 416MB다)을 스스로 건다.
      시간이 모자라면 계산한 지표는 남겨 두고 다음 날 이어서 한다. 한 구간이 메모리 상한을 넘으면 그 구간만 건너뛰고 글에 수를 적는다
      (잰 값: 보통 구간 70~140MB, 4.6시간 이어진 구간 290MB — 이런 구간은 기본 상한에서 건너뛴다. 12/24 본 분석에는 들어간다).
    - 텔레그램 토큰을 로그에 찍지 않는다(tg_notify 의 출력에 토큰이 섞이면 가린다).
답에 쓰는 체결
    그날의 체결 보관 파일(data/ws_clips/trades_<날짜>.jsonl.gz)을 쓴다. 아직 그 파일이 없는 날(오늘)은 녹화 원본(data/ws/<날짜>/<시>.jsonl.gz)에서
    체결 줄과 _meta 줄만 골라 읽는다. 보유 구간이 아직 다 녹화되지 않은 판단 시점은 빠졌다가(이유 '답 없음') 다음 날 채워진다.
    녹화 원본에는 이 연구 밖의 종목(2026-12-09 부터 함께 녹화하는 9종목)도 들어 있다. 원본에서는 구간 목록(index.csv)에 있는 종목의 체결만 읽는다
    (고문 판정 12/09 ⑨ B). 답은 사건이 난 종목의 체결만 쓰므로 숫자는 달라지지 않는다 — 읽는 양과 메모리만 준다.
사용 (설치 명령은 고문이 준다)
    python3 ob_daily.py                 계산하고 텔레그램으로 보낸다
    python3 ob_daily.py --no-send       보내지 않고 화면에만
    python3 ob_daily.py --check         준비 상태만 본다(numpy, run_ob.py·ob_features.py 위치와 지문, tg_notify, 디스크, 구간 수)
run_ob.py 와 ob_features.py 는 이 파일과 같은 폴더나 reports/orderbook_rebound_2026-12/ 에 있어야 한다. numpy 가 필요하다."""
import argparse
import contextlib
import csv
import datetime as dt
import gc
import glob
import gzip
import hashlib
import io
import os
import resource
import shutil
import signal
import sys
import time
import traceback

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):      # numpy 가 스레드를 여럿 띄워 메모리를 잡지 않게
    os.environ.setdefault(_v, "1")

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.join(HERE, "data", "ws")
CLIPS = os.path.join(HERE, "data", "ws_clips")
OUT = os.path.join(HERE, "data", "ob_daily")
UTC = dt.timezone.utc
EXPLORE = ("2026-12-03", "2026-12-24")          # 탐색 구간. 이 뒤(검증 구간)의 답은 여기서 내지 않는다
MIN_FREE_GB = 3.0
KEEP_DAYS = 2                                    # 메모리에 두는 체결 날 수(답은 사건 날과 그다음 날만 본다)
SKIPPED = []                                     # 메모리 상한 때문에 지표를 내지 못한 구간(이번 실행)
CACHE_VER = "v3"                                 # 체결을 읽는 방식이 바뀌면 올린다(저장해 둔 배열을 다시 만든다)
R_MIN = [20]                                     # 종목마다 필요한 사건 수(run_ob.MIN_COIN_EVENTS 를 읽어 넣는다)
CODE_DIRS = (HERE, os.path.join(HERE, "reports", "orderbook_rebound_2026-12"))


class TimeUp(Exception):
    pass


def find_code():
    for d in CODE_DIRS:
        if os.path.exists(os.path.join(d, "run_ob.py")) and os.path.exists(os.path.join(d, "ob_features.py")):
            return d
    return None


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load_tg():
    for cand in (os.path.join(HERE, "..", "..", "research"), os.path.expanduser("~/bot/research")):
        if os.path.isdir(cand):
            sys.path.insert(0, os.path.abspath(cand))
    try:
        from tg_notify import send
        return send
    except Exception:
        return None


def send_message(title, body, send=None):
    """텔레그램으로 보낸다. tg_notify 가 찍는 글에 토큰이 섞이면 가린다 → 보냈으면 True."""
    send = send or load_tg()
    if send is None:
        print("[ob_daily] tg_notify 를 찾지 못함 — 화면에만 적는다\n[%s]\n%s" % (title, body))
        return False
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            ok = bool(send(title, body))
        except Exception as e:
            ok = False
            print("[ob_daily] 전송 예외: %s" % type(e).__name__)
    text = buf.getvalue()
    for key in ("TELEGRAM_TOKEN", "TG_TOKEN"):
        tok = os.getenv(key) or ""
        if tok:
            text = text.replace(tok, "***")
    if text.strip():
        print(text.strip())
    return ok


def study_markets():
    """이 연구의 종목 = 자르기 도구가 구간을 잘라 둔 종목(index.csv 의 market 열). 자르기 도구는 급락 연구의 10종목만 다루므로 그 밖의 종목은 여기 없다.
    답은 사건이 난 종목의 체결만 쓰므로 이 종목들이면 충분하다. 목록을 읽지 못하면 빈 집합(체결을 하나도 읽지 않는다)."""
    try:
        with open(os.path.join(CLIPS, "index.csv"), encoding="utf-8") as fh:
            return {(r.get("market") or "").strip() for r in csv.DictReader(fh)} - {""}
    except OSError:
        return set()


def raw_trades_file(day, dest, markets):
    """녹화 원본(data/ws/<날짜>/<시>.jsonl.gz)에서 markets 종목의 체결 줄과 _meta 줄만 골라 dest 에 쓴다 → 쓴 줄 수(폴더가 없으면 None).
    종목은 자르기 도구(ws_crash_clip.keep_trades)와 같은 방법('"code":"<종목>"' 이 줄에 있는지)으로 가린다 — 다음 날 생기는 체결 보관 파일과 같은 줄이 남는다."""
    files = sorted(glob.glob(os.path.join(WS, day, "*.jsonl.gz")))
    if not files:
        return None
    codes = tuple('"code":"%s"' % m for m in sorted(markets))
    n = 0
    with gzip.open(dest, "wt", encoding="utf-8", compresslevel=1) as w:
        for f in files:
            try:
                with gzip.open(f, "rt", encoding="utf-8", errors="replace") as g:
                    for line in g:
                        if line.startswith('{"_meta"') or ('"type":"trade"' in line and any(c in line for c in codes)):
                            w.write(line if line.endswith("\n") else line + "\n")
                            n += 1
            except (EOFError, OSError):                   # 지금 쓰고 있는 시 파일의 잘린 꼬리 — 읽힌 데까지
                pass
    return n


def patch_trades(R):
    """run_ob.Trades 를 감싼다(답을 내는 규칙은 그대로다).
    - 체결 보관 파일이 아직 없는 날은 녹화 원본에서 이 연구 종목의 체결 줄과 _meta 줄을 골라 읽는다(한 번 돌 때 한 번만).
    - 한 번 읽은 체결 보관 파일은 숫자 배열로 data/ob_daily/trades_cache/ 에 두고 다음 날부터 그것을 읽는다(파일 크기·수정 시각이 같을 때만).
    - 메모리에는 최근에 쓴 KEEP_DAYS 일만 둔다."""
    import numpy as np
    base = getattr(R, "_plain_trades", R.Trades)          # 두 번 감싸지 않는다
    R._plain_trades = base

    def load_cache(cache, key):
        try:
            z = np.load(cache, allow_pickle=False)
            if str(z["key"]) != key:
                return None
            arr = {str(m): (z["t%d" % i], z["p%d" % i], z["b%d" % i]) for i, m in enumerate(z["markets"].tolist())}
            return (arr, [tuple(x) for x in z["gaps"].tolist()], z["metas"])
        except Exception:                                 # 쓰다 만 파일 등 — 원본에서 다시 읽는다
            return None

    def save_cache(cache, key, d):
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        mk = sorted(d[0])
        blob = {"key": np.array(key), "markets": np.array(mk), "gaps": np.array(d[1], dtype=np.int64).reshape(-1, 2), "metas": d[2]}
        for i, m in enumerate(mk):
            blob["t%d" % i], blob["p%d" % i], blob["b%d" % i] = d[0][m]
        tmp = cache + ".tmp.npz"
        np.savez_compressed(tmp, **blob)                  # 하루 20MB쯤 되는 것을 줄여 둔다
        os.replace(tmp, cache)                            # 다 쓴 뒤에 이름을 바꾼다(중간에 멈춰도 반쪽 파일이 남지 않게)

    class RawTrades(base):
        shared = {}                                       # 체결 보관 파일이 있는 날 — 최근에 쓴 KEEP_DAYS 일만
        raw = {}                                          # 녹화 원본에서 읽은 날(오늘) — 이번 실행 동안 둔다

        def __init__(self, clips, official=None):
            base.__init__(self, clips, official)
            self.days = RawTrades.shared

        def day(self, name):
            if name in self.days:
                self.days[name] = self.days.pop(name)     # 방금 쓴 날을 맨 뒤로
                return self.days[name]
            if name in RawTrades.raw:
                return RawTrades.raw[name]
            path = os.path.join(self.clips, "trades_%s.jsonl.gz" % name)
            if os.path.exists(path):
                st = os.stat(path)
                key = "%s-%d-%d" % (CACHE_VER, st.st_size, st.st_mtime_ns)
                cache = os.path.join(OUT, "trades_cache", name + ".npz")
                d = load_cache(cache, key) if os.path.exists(cache) else None
                if d is None:
                    d = base.day(self, name)
                    save_cache(cache, key, d)
                self.days[name] = d
                while len(self.days) > KEEP_DAYS:
                    self.days.pop(next(iter(self.days)))
                return d
            tmp_dir = os.path.join(OUT, "raw_trades")
            os.makedirs(tmp_dir, exist_ok=True)
            dest = os.path.join(tmp_dir, "trades_%s.jsonl.gz" % name)
            try:
                if raw_trades_file(name, dest, study_markets()) is None:
                    RawTrades.raw[name] = None
                else:
                    one = base(tmp_dir)
                    RawTrades.raw[name] = base.day(one, name)
            finally:
                if os.path.exists(dest):
                    os.remove(dest)
            return RawTrades.raw[name]

    RawTrades.shared.clear()
    RawTrades.raw.clear()
    R.Trades = RawTrades


def guard_features(R):
    """한 구간이 메모리 상한에 걸리면 그 구간만 건너뛴다(그 구간 때문에 날마다 전체가 멈추지 않게). 건너뛴 구간은 글에 수를 적고,
    저장해 둔 지표 파일을 지워 다음 실행에서 다시 해 본다. 12/24 본 분석은 상한 없이 돌리므로 그 구간도 들어간다."""
    F = R.F
    plain = getattr(F, "_plain_features", F.features)
    F._plain_features = plain

    def features(lines, market, t0_list, small=False):
        try:
            return plain(lines, market, t0_list, small=small)
        except MemoryError:
            pass
        gc.collect()
        SKIPPED.append((market, min(t0_list)))
        rows = plain(iter(()), market, t0_list, small=small)      # '자료 없음' 꼴의 빈 행
        for q in rows:
            q["why"] = "메모리 상한(매일 점검에서만 뺌)"
        return rows
    F.features = features


def clean_caches():
    """쓰다 만 저장 파일(시간 상한에 걸려 멈춘 경우)을 지운다 — 다음에 다시 계산된다."""
    import numpy as np
    n = 0
    for f in glob.glob(os.path.join(OUT, "feat", "*.npz")) + glob.glob(os.path.join(OUT, "trades_cache", "*.npz")):
        try:
            if f.endswith(".tmp.npz"):
                raise ValueError
            with np.load(f, allow_pickle=True) as z:
                z.files
        except Exception:
            os.remove(f)
            n += 1
    return n


def later_events():
    """검증 구간(12/24 ~)의 사건 수 — 답은 내지 않고 수만 센다. 녹화 상태(가장 최근에 처리된 날의 끊김·빠진 시 파일)도 함께."""
    idx = os.path.join(CLIPS, "index.csv")
    n_later, last_day, disc, missing = 0, "", 0, 0
    if os.path.exists(idx):
        with open(idx, encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        for r in rows:
            for s in r["events_t0_utc"].split(";"):
                if s.strip()[:10] >= EXPLORE[1]:
                    n_later += 1
        days = sorted({r["start_utc"][:10] for r in rows if r.get("start_utc")})
        if days:
            last_day = days[-1]
            last = [r for r in rows if r["start_utc"][:10] == last_day]
            disc = sum(int(r.get("disconnects") or 0) for r in last)
            missing = sum(1 for r in last if (r.get("missing_hour_files") or "").strip())
    return n_later, last_day, disc, missing


def summarize(res, today):
    """explore_kind 가 돌려준 것 → 텔레그램 글(15줄 이내)."""
    pct = lambda v, d=2: "-" if v is None or v != v else ("%+." + str(d) + "f%%") % (100 * v)
    L = ["호가 중간 점검 %s (탐색 %s~, 정식 판정은 12/24)" % (today, EXPLORE[0][5:].replace("-", "/"))]
    big = res.get("big")
    if not big:
        L.append("급락 사건이 아직 없습니다(자르기 도구 결과를 확인).")
    else:
        S, D, rows = big["S"], big["D"], big["rows"]
        y, g = S.y(0), S.g(0)                             # 답 ±2% · 240분, 보고서 머리 표의 '전체' 줄과 같은 계산
        m = D["ok"] & (y != -9)
        L.append("급락 %d건·%d일 (쓸 수 있는 판단 시점 %s개)" % (S.NE, len(set(S.day.tolist())), format(int(D["ok"].sum()), ",")))
        if m.any():
            L.append("조건 없이 사면: +2%% 먼저 %.0f%%, -2%% 먼저 %.0f%%, 건당 %s (수수료 뒤)" % (
                100 * (y[m] == 1).mean(), 100 * (y[m] == -1).mean(), pct(float(g[m].mean()) - 0.001)))
        main = sorted((r for r in rows if r["main"]), key=lambda r: (r["p"], -abs(r["d"])))
        if not main:
            most = max([int((S.mk == m_).sum()) for m_ in set(S.mk.tolist())] or [0])
            L.append("지표 순위는 아직 낼 수 없습니다 — 종목마다 사건 %d건과 답이 쌓여야 합니다(지금 가장 많은 종목 %d건)." % (R_MIN[0], most))
        else:
            L.append("위·아래 차이가 뚜렷한 지표 3개 (종목별 경계):")
        for i, r in enumerate(main[:3], 1):
            L.append(" %d) %s·%s ±%s%% %s 차이 %s p=%.3f 토막 %d/%d 한번씩 %s" % (
                i, r["family"], r["name"], r["x"][1:], "클수록+" if r["d"] > 0 else "작을수록+", pct(r["d"], 1) + "p", r["p"], r["blocks"][0], r["blocks"][1],
                pct(r["once"][0] - 0.001)))
        L.append("통과 기준을 넘은 지표: %d개 (검정 %d개, 우연이면 %.1f개쯤)" % (len(big["passed"]), len(main), 0.01 * len(main)))
    small = res.get("small")
    if small:
        srows = sorted((r for r in small["rows"] if r["main"]), key=lambda r: (r["p"], -abs(r["d"])))
        top = srows[0] if srows else None
        L.append("작은 급락(60초 -1%%) %s건: 통과 %d개%s" % (
            format(small["S"].NE, ","), len(small["passed"]),
            ", 1위 %s 차이 %s p=%.3f" % (top["name"], pct(top["d"], 1) + "p", top["p"]) if top else ""))
    n_later, last_day, disc, missing = later_events()
    if n_later:
        L.append("검증 구간(12/24~) 사건 %d건 — 손익은 1/14에 한 번에 엽니다." % n_later)
    if SKIPPED:
        L.append("메모리 상한으로 건너뛴 구간 %d개(본 분석에는 들어갑니다)." % len(SKIPPED))
    if last_day:
        L.append("녹화(%s 처리분): 끊김 %d번, 빠진 시 파일이 있는 구간 %d개" % (last_day[5:].replace("-", "/"), disc, missing))
    L.append("하루하루 순위는 바뀝니다. 누적 숫자가 며칠째 같은 방향인지 보세요.")
    return "\n".join(L[:15])


def check():
    code = find_code()
    print("python %s" % sys.version.split()[0])
    try:
        import numpy
        print("numpy %s" % numpy.__version__)
    except Exception:
        print("numpy 없음 — 설치가 필요하다 (예: sudo apt-get install -y python3-numpy)")
    print("코드 폴더: %s" % (code or "run_ob.py·ob_features.py 를 찾지 못함"))
    for f in ("ob_daily.py", "run_ob.py", "ob_features.py"):
        p = os.path.join(HERE if f == "ob_daily.py" else (code or HERE), f)
        print("  %s %s" % (sha(p) if os.path.exists(p) else "없음".ljust(64), f))
    print("tg_notify: %s, 토큰 %s, 받는 곳 %s" % ("찾음" if load_tg() else "못 찾음", "있음" if (os.getenv("TELEGRAM_TOKEN") or os.getenv("TG_TOKEN")) else "없음",
                                           "있음" if (os.getenv("TG_CHATS") or os.getenv("TELEGRAM_CHAT_ID") or os.getenv("TG_CHAT")) else "없음"))
    base = CLIPS if os.path.isdir(CLIPS) else HERE
    print("디스크 여유 %.1fGB" % (shutil.disk_usage(base).free / 1e9))
    idx = os.path.join(CLIPS, "index.csv")
    n = sum(1 for _ in open(idx, encoding="utf-8")) - 1 if os.path.exists(idx) else 0
    print("잘라 둔 구간 %d개, 체결 보관 파일 %d개" % (n, len(glob.glob(os.path.join(CLIPS, "trades_*.jsonl.gz")))))
    return 0


def main(argv=None, send=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--no-send", action="store_true")
    ap.add_argument("--time-min", type=float, default=20.0, help="실행 시간 상한(분)")
    ap.add_argument("--mem-mb", type=int, default=330, help="메모리 상한(주소 공간, MB — 실제 메모리는 이보다 80MB쯤 적게 쓴다: 330 이면 250MB쯤). 0 = 걸지 않음")
    ap.add_argument("--perm", type=int, default=500)
    a = ap.parse_args(argv)
    if a.check:
        return check()
    t_start = time.time()
    today = dt.datetime.now(UTC).strftime("%m/%d")
    base = CLIPS if os.path.isdir(CLIPS) else HERE
    free = shutil.disk_usage(base).free / 1e9
    if free < MIN_FREE_GB:
        print("[ob_daily] 디스크 여유 %.1fGB < %.1fGB — 쓰지 않고 끝냄" % (free, MIN_FREE_GB))
        return 1
    code = find_code()
    if code is None or not os.path.exists(os.path.join(CLIPS, "index.csv")):
        msg = "호가 중간 점검 %s: %s" % (today, "run_ob.py·ob_features.py 를 찾지 못했습니다." if code is None else "자르기 도구가 만든 구간 목록(index.csv)이 아직 없습니다.")
        print(msg)
        if not a.no_send:
            send_message("호가 중간 점검", msg, send)
        return 1
    if a.mem_mb:
        resource.setrlimit(resource.RLIMIT_AS, (a.mem_mb * 1024 * 1024, a.mem_mb * 1024 * 1024))

    def on_alarm(_s, _f):
        raise TimeUp()
    signal.signal(signal.SIGALRM, on_alarm)
    signal.alarm(max(1, int(a.time_min * 60)))
    os.makedirs(OUT, exist_ok=True)
    sys.path.insert(0, code)
    try:
        import run_ob as R
        R.print = lambda *x, **k: None                    # run_ob 의 긴 보고서는 파일로만(OUT/report*.md)
        R_MIN[0] = R.MIN_COIN_EVENTS
        patch_trades(R)
        guard_features(R)
        del SKIPPED[:]
        clean_caches()
        args = argparse.Namespace(clips=CLIPS, out=OUT, start=EXPLORE[0], end=EXPLORE[1], official=None, horizon=None, perm=a.perm, placebo=0, kinds=["big", "small"])
        res = {}
        for kind in ("big", "small"):
            R.use(kind)
            try:
                res[kind] = R.explore_kind(args)
            except SystemExit:                            # 그 종류의 사건이 아직 없다
                res[kind] = None
        text = summarize(res, today)
        if SKIPPED:                                       # 건너뛴 구간의 빈 지표 파일은 남기지 않는다(다음에 다시 해 본다)
            with open(os.path.join(CLIPS, "index.csv"), encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    t0s = [s_.strip() for s_ in r["events_t0_utc"].split(";") if s_.strip()]
                    if any((r["market"], R.ms_of(t) // 60000) in SKIPPED for t in t0s):
                        f = os.path.join(OUT, "feat", r["file"] + ".npz")
                        if os.path.exists(f):
                            os.remove(f)
    except TimeUp:
        text = "호가 중간 점검 %s: 계산이 %d분 안에 끝나지 않았습니다. 계산한 지표는 남겨 두었고 내일 이어서 합니다." % (today, int(a.time_min))
    except MemoryError:
        text = "호가 중간 점검 %s: 메모리 상한(%dMB)에 걸려 멈췄습니다. 녹화와 자르기에는 영향이 없습니다." % (today, a.mem_mb)
    except Exception as e:                                # 무엇이 틀렸는지는 로그에(토큰은 여기 없다), 텔레그램에는 종류만
        traceback.print_exc(file=sys.stdout)
        text = "호가 중간 점검 %s: 계산 중 오류(%s)로 멈췄습니다. 로그를 봐야 합니다. 녹화와 자르기에는 영향이 없습니다." % (today, type(e).__name__)
    finally:
        signal.alarm(0)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    with open(os.path.join(OUT, "last_message.txt"), "w", encoding="utf-8") as fh:
        fh.write(text + "\n")
    print(text)
    print("[ob_daily] %.0f초, 최대 메모리 %.0fMB" % (time.time() - t_start, peak))
    if not a.no_send:
        send_message("호가 중간 점검", text, send)
    return 0


if __name__ == "__main__":
    sys.exit(main())
