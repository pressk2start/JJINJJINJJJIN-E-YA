# -*- coding: utf-8 -*-
"""신호마다의 기록을 작은 글 파일로 모아 사용자의 텔레그램으로 보낸다. 주문과 상관없다
(사용자 2027-01-01: "우리가 그동안 산 것들을 분석해서 꼭대기가 높았던 것과 아닌 것들을 분리해서 비교하든지 해서 공식을 찾아내야 될 거 같아").

왜      산 것과 안 산 신호마다 사기 30분 전부터 4시간 뒤까지의 호가 · 점수(ob_paths 의 raw)와 체결(ob_probe 의 flow)은 서버에만 있다. 거래 서버에서는 연구를 돌리지 않으므로(고문 11/16)
        서버는 모아서 보내기만 하고, 견주기는 받은 쪽에서 한다.
무엇을  op.START(12/28 09:00 KST)부터의 신호 가운데 4시간을 다 보았고 아직 보내지 않은 것. 체결이 아직 모이지 않은 것은 하루까지 기다렸다가 다음에 보낸다.
        빼는 것: 기존 10종목의 2026-12-24 ~ 2027-01-13(급락 연구의 검증 구간이라 1/14 까지) · 급등한 뒤라 거른 신호(머리의 skip 1. 사지 않는 것이다).
        손익은 들어 있지만(산 것의 판 줄) 키는 들어 있지 않다.
줄이기  한 종목의 신호들은 네 시간 반씩 겹친다. 겹치는 만큼은 같은 읽기라 한 번만 담는다. 값은 호가 그대로, 잔량의 합은 1% 칸, 체결 금액은 2% 칸, 시각은 0.1초 칸의 수로 바꾸고 앞 값과의 차이로 적는다.
        담지 않는 것: 줄마다의 거래대금(체결에 있다. 앞 줄 뒤로 거래가 있었으면 되살린 줄에 1, 없었으면 0) · 머리의 rest(견줄 종목들의 값. 그 평균은 분마다 있다) · 체결 칸의 가장 큰 한 건.
        업비트가 적어 준 호가 시각은 앞의 읽기와 달라졌는지만 적는다: 되살린 줄에는 달라진 것을 처음 본 초가 들어간다.
글 파일 한 줄에 base85 3,000바이트씩, 그 안은 bz2 로 누른 JSON 줄들이다. 글로 보내는 것은 대화에 붙일 수 있는 것이 글 파일이라서다.

쓰기
  python3 ob_pack.py                            모아서 보낸다(서비스 ob-pack. 새 판을 올릴 때 한 번 돈다)
  python3 ob_pack.py --to 폴더                   모으기만 한다
  python3 ob_pack.py --open 받은파일… --to 폴더    되살린다: 폴더/paths/raw/<날>/<번호>.jsonl.gz 와 폴더/flow/<날>/<번호>.json.gz. 지금 있는 셈 도구들(ob_paths.py --replay 와 탐지기의 두 도구 --paths --flow)이 그대로 읽는다
"""
import argparse
import base64
import bz2
import gzip
import json
import math
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ob_live as ol  # noqa: E402  (텔레그램 설정을 읽는 h3_executor · 기존 10종목)
import ob_paths as op  # noqa: E402  (언제부터의 것인가 · 4시간의 길이)
import ob_pilot as ob  # noqa: E402  (날짜)

VER = 1
BOOK, FLOW, FINE, CLOCK = 100.0, 50.0, 1e4, 10.0             # 로그의 칸: 잔량 1% · 체결 금액 2% · 사기 전의 값 0.01%, 시각의 칸: 0.1초
WAIT = 86400                                                 # 체결이 모이기를 기다리는 시간(초)
PART = 4.5e6                                                 # 한 파일에 담는 크기(누른 것, 바이트). 글로 바꾸면 1.25배가 된다
ROW = ("bid", "gap", "last", "b15", "a15", "b5", "a5", "b1", "a1", "new")
MINUTE = ("flag", "won", "score", "rb", "ra", "up", "late4", "low")
FIRST = "# 업비트 호가 시범의 기록(신호마다 사기 30분 전 ~ 4시간 뒤). 여는 법: python3 scalp/pilot/ob_pack.py --open 이파일 --to 폴더\n"


# ---------------------------------------------------------------- 수로 바꾸기
def steps(xs):
    """앞 값과의 차이로. 모르는 것(None)은 그대로 둔다."""
    out, was = [], 0
    for x in xs:
        out.append(None if x is None else x - was)
        was = was if x is None else x
    return out


def whole(ds):
    """steps 를 되돌린다."""
    out, was = [], 0
    for d in ds:
        was += d or 0
        out.append(None if d is None else was)
    return out


def log(x, k=BOOK):
    return round(k * math.log(x)) if x is not None and x > 0 else None


def power(n, k=BOOK):
    return None if n is None else float("%.7g" % math.exp(n / k))


def times(x, k):
    return None if x is None else round(x * k)


def part_of(n, k):
    return None if n is None else n / k


def digits(xs):
    """이 값들을 정수로 만들려면 소수점 아래 몇 자리가 필요한가."""
    return max([0] + [len(("%.10f" % x).rstrip("0").split(".")[1]) for x in set(xs)])


# ---------------------------------------------------------------- 담기
class Coin(object):
    """한 종목의 하루치(신호가 난 날로). 신호를 난 차례로 add 한다 → line()."""

    def __init__(self, m):
        self.m, self.rows, self.mins, self.restarts, self.signals, self.mk, self.book = m, [], [], [], [], {}, None      # book = 앞 읽기의 호가 시각

    def add(self, lines, flow):
        """raw 한 파일의 줄들 · flow 파일(없으면 None). 앞의 신호가 이미 담은 읽기는 건너뛴다. 쓰다 만 줄도 건너뛴다."""
        head, one, sec, first = None, {"cuts": [], "vs": [], "sell": [], "rest": [], "past": []}, -1e5, None      # sec = 지금까지 본 마지막 읽기, first = 첫 읽기
        seen, told = self.rows[-1][0] if self.rows else -1e18, self.mins[-1][0] if self.mins else -1e18
        for line in lines:
            try:
                if line[:1] == "[" and head:
                    sec = float(line[1:line.index(",")])
                    first = sec if first is None else first
                    if head["t"] + sec > seen + 1:
                        self.row(head["t"] + sec, json.loads(line), head["t"])
                    continue
                x = json.loads(line)
            except ValueError:
                continue
            if not isinstance(x, dict):
                continue
            if "head" in x:
                head = dict(x["head"], rest={"담지 않음": len(x["head"].get("rest") or ())}) if x["head"].get("rest") else x["head"]
            elif "v" in x:
                at = head["t"] + x["v"][0]
                self.mk[round(at)] = x.get("mk")
                if "rest" in x:
                    one["rest"].append((round(x["v"][0] / 60.0), times(x["rest"], FINE)))
                if len(x["v"]) > 1 and at > told + 1:
                    self.minute(at, x)
            elif "restart" in x:
                if not any(abs(head["t"] + sec - t) < 1 for t in self.restarts):
                    self.restarts.append(head["t"] + sec)
            elif "cuts" in x:
                one["cuts"].append([sec, x["cuts"]])
            else:
                for k in ("past", "vs", "sell"):
                    if k in x:
                        one[k].append(x[k])
        past = [p for part in one.pop("past") for p in part]
        one.update(head=head, span=[first, sec], past=[steps([p[0] for p in past]), steps([log(p[1], FINE) for p in past])], rest=[steps(xs) for xs in zip(*one["rest"])], flow=None)
        if flow:
            cols = list(zip(*flow["bins"])) or [()] * 5
            one["flow"] = {"full": int(bool(flow["full"])), "at": steps(cols[0]), "n": cols[3:5]}
            one["flow"]["won"] = [[max(1, log(v, FLOW)) if v > 0 else 0 for v in col] for col in cols[1:3]]
        self.signals.append(one)

    def row(self, at, x, t):
        best = (x + [None] * 3)[9:12] if len(x) > 9 else [None] * 3
        book = None if best[2] is None else t + best[2]
        new = None if book is None else int(self.book is None or abs(book - self.book) > 0.01)
        self.book = book if book is not None else self.book
        self.rows.append((at, x[1], x[2], x[8] if x[7] else None) + tuple(log(v) for v in x[3:7] + best[:2]) + (new,))

    def minute(self, at, x):
        v, by = x["v"] + [None] * 8, x.get("by") or [None] * 3
        flag = bool(v[1]) + 2 * bool(v[2]) + 4 * bool(x.get("late")) + 8 * bool(x.get("hot"))
        self.mins.append((at, flag, log(v[3]), times(v[4], 1e3), times(v[5], 1e3), times(v[6], 1e3), times(by[0], FINE), by[1], times(by[2], FINE)))

    def line(self):
        rows, t0 = self.rows, self.signals[0]["head"]["t"]
        k, tenth = 10 ** digits([r[i] for r in rows for i in (1, 2, 3) if r[i]]), lambda t: round(CLOCK * (t - t0))      # noqa: E731
        cols = list(zip(*rows)) or [()] * 11
        bid, ask, last = ([times(x, k) for x in cols[i]] for i in (1, 2, 3))
        row = dict(zip(ROW, [steps(bid), steps([a - b for a, b in zip(ask, bid)]), [None if x is None else x - b for x, b in zip(last, bid)]]
                       + [steps(c) for c in cols[4:10]] + [cols[10]]), t=steps([tenth(t) for t in cols[0]]))
        mins = list(zip(*self.mins)) or [()] * 9
        return {"coin": self.m, "t0": t0, "unit": k, "row": row, "minute": dict(zip(MINUTE, [mins[1]] + [steps(c) for c in mins[2:]]), t=steps([tenth(t) for t in mins[0]])),
                "restart": [tenth(t) for t in self.restarts], "signals": self.signals}


class Part(object):
    """글 파일 하나. add 로 종목의 하루치를 담고 close 하면 글이 된다."""

    def __init__(self, folder, n):
        self.path, self.ids, self.kinds, self.ts, self.mk = os.path.join(folder, "part%d" % n), [], [], [], {}
        self.f = bz2.open(self.path + ".bz2", "wt", encoding="utf-8")
        self.f.write(json.dumps({"pack": VER}) + "\n")

    def add(self, coin):
        self.f.write(json.dumps(coin.line(), ensure_ascii=False, separators=(",", ":")) + "\n")
        self.mk.update(coin.mk)
        for s in coin.signals:
            self.ids.append(s["head"]["id"])
            self.kinds.append(s["head"]["kind"])
            self.ts.append(s["head"]["t"])
        return os.path.getsize(self.path + ".bz2") >= PART

    def close(self):
        """분마다의 시장(BTC · 모든 종목의 1분 · 30분 변화 · 오른 종목의 %)은 종목과 상관없이 같아 끝에 한 번만 적는다."""
        keys = sorted(k for k, v in self.mk.items() if v)
        cols = zip(*[[times(v, k) for v, k in zip(self.mk[i], (1, FINE, FINE, 10))] for i in keys])
        self.f.write(json.dumps({"mk": [steps(keys)] + [steps(c) for c in cols]}) + "\n")
        self.f.close()
        with open(self.path + ".bz2", "rb") as f, open(self.path + ".txt", "w", encoding="utf-8", newline="\n") as out:
            out.write(FIRST)
            for piece in iter(lambda: f.read(3000), b""):
                out.write(base64.b85encode(piece).decode() + "\n")
        os.remove(self.path + ".bz2")
        return self


def todo(state, probe, sent, now):
    """→ ({날: {종목: [(난 때, raw 파일, flow 파일 또는 None)]}}, 빼 둔 10종목의 수, 체결을 기다리는 수)."""
    out, hidden, waiting = {}, 0, 0
    for d, _, fns in os.walk(os.path.join(state, "paths", "raw")):
        for fn in fns:
            oid, raw = fn[:-len(".jsonl.gz")], os.path.join(d, fn)
            if not fn.endswith(".jsonl.gz") or oid in sent:
                continue
            try:
                with gzip.open(raw, "rt", encoding="utf-8") as f:
                    head = json.loads(f.readline())["head"]
            except (OSError, EOFError, ValueError, KeyError, TypeError):
                continue
            flow = os.path.join(probe, "flow", os.path.basename(d), oid + ".json.gz")
            if head["t"] < op.START or head.get("skip") == 1:
                continue
            if head["m"] in ol.BLIND_MARKETS and now < ol.BLIND_UNTIL:
                hidden += 1
            elif not os.path.exists(flow) and now - os.path.getmtime(raw) < WAIT:
                waiting += 1
            else:
                out.setdefault(os.path.basename(d), {}).setdefault(head["m"], []).append((head["t"], raw, flow if os.path.exists(flow) else None))
    return out, hidden, waiting


def pack(groups, folder):
    """→ 글 파일들(Part). 한 번에 한 종목의 하루치만 풀어 둔다(서버의 메모리가 416MB 다)."""
    parts, part = [], None
    for day in sorted(groups):
        for m in sorted(groups[day]):
            coin = Coin(m)
            for _t, raw, flow in sorted(groups[day][m]):
                bins = None
                try:
                    if flow:
                        with gzip.open(flow, "rt", encoding="utf-8") as f:
                            bins = json.load(f)
                    with gzip.open(raw, "rt", encoding="utf-8") as f:
                        coin.add(f, bins)
                except (OSError, EOFError, ValueError) as exc:       # 깨진 파일 하나가 나머지를 막지 않는다
                    print("[ob_pack] 읽지 못했다: %s (%s)" % (os.path.basename(raw), type(exc).__name__), flush=True)
            if coin.signals and coin.rows:
                part = part or Part(folder, len(parts) + 1)
                if part.add(coin):
                    parts, part = parts + [part.close()], None
    return parts + ([part.close()] if part else [])


# ---------------------------------------------------------------- 되살리기
def opened(paths):
    """받은 글 파일들 → 신호 하나씩 (머리, raw 와 같은 꼴의 줄들, flow 파일과 같은 꼴 또는 None)."""
    for path in paths:
        with open(path, encoding="utf-8") as f:
            data = bz2.decompress(b"".join(base64.b85decode(line.strip()) for line in f if line.strip() and not line.startswith("# ")))
        lines = [json.loads(x) for x in data.decode("utf-8").splitlines()]
        if lines[0].get("pack") != VER:
            raise ValueError("모르는 판의 파일이다: %s" % lines[0])
        cols = [whole(c) for c in lines[-1]["mk"]]
        mk = {i: [part_of(v, k) for v, k in zip(vs, (1, FINE, FINE, 10))] for i, *vs in zip(*cols)}
        for c in lines[1:-1]:
            yield from coin_back(c, mk)


def coin_back(c, mk):
    """종목의 하루치(Coin.line) → 신호마다 opened 의 것."""
    row, minute, t0 = c["row"], c["minute"], c["t0"]
    at, bid = whole(row["t"]), whole(row["bid"])
    cols = [[x / c["unit"] for x in bid], [(b + g) / c["unit"] for b, g in zip(bid, whole(row["gap"]))]] + [[power(v) for v in whole(row[k])] for k in ROW[3:9]]
    cols.append([None if g is None else (b + g) / c["unit"] for b, g in zip(bid, row["last"])])
    rows = list(zip(at, *cols, row["new"]))
    mins = list(zip(whole(minute["t"]), minute["flag"], *(whole(minute[k]) for k in MINUTE[1:])))
    for s in c["signals"]:
        head, k0 = s["head"], round(CLOCK * (s["head"]["t"] - t0))
        body, book, (first, end) = [], None, s["span"]
        for k, *x, last, new in rows:
            sec = (k - k0) / CLOCK
            sec = next((z for z in (0.0, head["from"]) if abs(sec - z) < 0.5), sec)      # 판단한 때의 읽기와 기록을 시작한 때의 읽기는 꼭 그 초로: 칸 때문에 0.1초 늦어지면 '산 뒤' 의 것이 된다
            if first is not None and first - 1 < sec < end + 1:                          # 그 신호의 파일에 있던 첫 읽기부터 마지막 읽기까지(읽기는 5초마다라 1초는 넉넉하다)
                book = sec if new or book is None and new is not None else book
                body.append((sec, 2, [sec] + x[:6] + [int(last is not None), last] + ([] if new is None and x[6] is None and x[7] is None else x[6:] + [None if new is None else book])))
        rest = dict(zip(*(whole(xs) for xs in s["rest"]))) if s["rest"] else {}
        for k, flag, won, score, rb, ra, up, late4, low in mins:
            sec, sharp = (k - k0) / CLOCK, round(t0 + k / CLOCK)
            if head["from"] + 1 < sec < end + 1:
                v = [sec, flag & 1, flag >> 1 & 1, power(won) or 0.0]
                if score is not None:
                    v += [score / 1e3, rb / 1e3, ra / 1e3, round((score - rb + ra) / 1e3, 3)]
                x = {"v": v, "mk": next((mk[j] for j in (sharp, sharp - 1, sharp + 1) if j in mk), None)}      # 시각의 칸 때문에 1초 어긋날 수 있다
                x.update({k: 1 for k, bit in (("late", 4), ("hot", 8)) if flag & bit})
                if flag & 1:
                    x["by"] = [part_of(up, FINE), late4, part_of(low, FINE)]
                if s["rest"]:
                    x["rest"] = part_of(rest.get(round(sec / 60.0)), FINE)
                body.append((sec, 1, x))
        body += [((k - k0) / CLOCK, 3, {"restart": 1}) for k in c["restart"] if 0 <= k - k0 <= CLOCK * op.PATH_SEC]
        body += [(sec, 5, {"cuts": x}) for sec, x in s["cuts"]] + [(60.0 * x[0], 4, {"vs": x}) for x in s["vs"]] + [(x["t"] - head["t"], 4, {"sell": x}) for x in s["sell"]]
        past = [list(p) for p in zip(whole(s["past"][0]), (power(v, FINE) for v in whole(s["past"][1])))]
        flow = s["flow"] and {"id": head["id"], "m": head["m"], "t": head["t"], "full": bool(s["flow"]["full"]), "bin_sec": 5,
                              "bins": [[k] + [round(math.exp(v / FLOW)) if v else 0 for v in (a, b)] + [n, o] for k, a, b, n, o in zip(whole(s["flow"]["at"]), *s["flow"]["won"], *s["flow"]["n"])]}
        yield head, [{"head": head}, {"past": past}] + [x for _sec, _i, x in sorted(body, key=lambda b: b[:2])], flow


def restore(paths, folder):
    """→ 되살린 신호의 수."""
    n = 0
    for head, lines, flow in opened(paths):
        day, name = ob.utc_day(head["t"]).replace("-", ""), os.path.basename(head["id"])
        for where, text in (("paths/raw/%s/%s.jsonl.gz" % (day, name), "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines)),
                            ("flow/%s/%s.json.gz" % (day, name), flow and json.dumps(flow))):
            if text:
                path = os.path.join(folder, where)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with gzip.open(path, "wt", encoding="utf-8", compresslevel=1) as f:
                    f.write(text)
        n += 1
    return n


# ---------------------------------------------------------------- 보내기
def post(token, chat, path, name, caption):
    """→ 전달됐는가. 탈이 나도 까닭의 이름만 찍는다(주소에 토큰이 들어 있다)."""
    mark = "ob-pack-%d" % time.time_ns()
    body = "".join('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (mark, k, v) for k, v in (("chat_id", chat), ("caption", caption)))
    body += '--%s\r\nContent-Disposition: form-data; name="document"; filename="%s"\r\nContent-Type: text/plain\r\n\r\n' % (mark, name)
    try:
        with open(path, "rb") as f:
            data = body.encode() + f.read() + ("\r\n--%s--\r\n" % mark).encode()
        req = urllib.request.Request("https://api.telegram.org/bot%s/sendDocument" % token, data=data, headers={"Content-Type": "multipart/form-data; boundary=" + mark})
        return json.loads(urllib.request.urlopen(req, timeout=300).read().decode("utf-8", "replace")).get("ok") is True
    except Exception as exc:
        print("[ob_pack] 텔레그램으로 보내지 못했다: %s" % type(exc).__name__, flush=True)
        return False


def tell(part, i, n):
    when = lambda t: time.strftime("%m/%d %H시", time.gmtime(t + 9 * 3600))      # noqa: E731
    return ("[호가 시범] 신호들의 기록 %d/%d · %s ~ %s · 신호 %d번(산 것 %d번). 클로드 대화에 이 파일을 붙이면, 꼭대기가 높았던 것과 못 간 것이 살 때 어떻게 달랐는지 견준다. 키는 들어 있지 않다"
            % (i, n, when(min(part.ts)), when(max(part.ts)), len(part.ids), part.kinds.count("buy")))


def send(parts, token, chats, note):
    """하나씩 보낸다. 받은 곳이 하나라도 있으면 그 번호들을 note 에 적어 다시 보내지 않는다 → 보낸 파일의 수."""
    done = 0
    for i, part in enumerate(parts, 1):
        name = "ob_records_%s_%dof%d.txt" % (time.strftime("%m%d_%H%M", time.gmtime(max(part.ts) + 9 * 3600)), i, len(parts))
        for gap in (20, 60, 0):
            if any([post(token, chat, part.path + ".txt", name, tell(part, i, len(parts))) for chat in chats]):
                done += 1
                with open(note, "a", encoding="utf-8") as f:
                    f.write("".join(x + "\n" for x in part.ids))
                break
            time.sleep(gap)
    return done


def main(argv=None):
    ap = argparse.ArgumentParser(description="신호마다의 기록을 모아 사용자의 텔레그램으로 보낸다(주문 없음)")
    ap.add_argument("--open", nargs="+", metavar="파일", help="받은 글 파일들을 되살린다")
    ap.add_argument("--to", metavar="폴더", help="보내지 않고 이 폴더에 둔다")
    a = ap.parse_args(argv)
    if a.open:
        if not a.to:
            print("--to 로 되살릴 폴더를 적는다")
            return 2
        print("되살린 신호 %d번 → %s" % (restore(a.open, a.to), a.to))
        return 0
    home = lambda key, name: os.path.expanduser(os.environ.get(key) or "~/" + name)      # noqa: E731
    state, probe, own = home("OB_PILOT_STATE_DIR", "ob_pilot_state"), home("OB_PROBE_DIR", "ob_probe_state"), home("OB_PACK_DIR", "ob_pack_state")
    folder, note = a.to or own, os.path.join(own, "sent.txt")
    env = dict(os.environ)
    if not a.to:
        ol.hx.load_env_file(env.get("OB_PILOT_ENV_FILE") or "/home/ubuntu/bot/.env", env)
    token, chats = ol.hx.telegram_settings(env)
    del env
    if not a.to and not (token and chats):
        print("[ob_pack] 텔레그램 설정이 없어 보내지 못한다")
        return 1
    os.makedirs(folder, exist_ok=True)
    for fn in os.listdir(folder):                            # 지난번에 하다 만 것
        if fn.startswith("part") and fn.endswith((".txt", ".bz2")):
            os.remove(os.path.join(folder, fn))
    sent = set()
    if not a.to and os.path.exists(note):
        with open(note, encoding="utf-8") as f:
            sent = set(f.read().split())
    groups, hidden, waiting = todo(state, probe, sent, time.time())
    parts = pack(groups, folder)
    print("[ob_pack] 신호 %d번(산 것 %d번) · 파일 %d개 %.1fMB · 1/14 까지 빼 둔 10종목 %d번 · 체결을 기다리는 것 %d번" % (
        sum(len(p.ids) for p in parts), sum(p.kinds.count("buy") for p in parts), len(parts), sum(os.path.getsize(p.path + ".txt") for p in parts) / 1e6, hidden, waiting), flush=True)
    if a.to or not parts:
        return 0
    done = send(parts, token, chats, note)
    for p in parts:
        os.remove(p.path + ".txt")
    print("[ob_pack] 보낸 파일 %d / %d" % (done, len(parts)), flush=True)
    return 0 if done == len(parts) else 1


if __name__ == "__main__":
    sys.exit(main())
