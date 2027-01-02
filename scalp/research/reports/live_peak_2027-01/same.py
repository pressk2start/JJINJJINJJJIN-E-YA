#!/usr/bin/env python3
"""판(커밋)마다 똑같은 시세를 넣어 사고파는 것이 하나라도 다른지 본다 — '기록만 하는 판' 이 정말 실매매를 바꾸지 않았나(사용자 1/2).
서버 밖에서만 돌린다. 시세는 지어낸 것이고 주문은 가짜 거래소로만 간다.

  python3 same.py <커밋> <커밋> [...]                                첫 커밋과 나머지를 견준다(씨앗 SEEDS × 빠지는 읽기 MISS, HOURS 시간씩)
  python3 same.py one <푼 폴더> <씨앗> <시간> <빠지는 비율> <낼 파일>      한 판에 한 번 흘린다(신호와 주문을 모두 적는다)

업비트의 답(호가 · 현재가)을 읽는 것부터 신호, 주문, 팔기까지 그 커밋의 코드로 돈다. 못 읽은 것(MISS)까지 넣지만 값이 깨진 답은 넣지 않는다:
그것은 #701 · #702 · #703 이 일부러 다르게 다룬다(깨진 종목만 건너뛴다)."""
import json
import math
import os
import random
import subprocess
import sys
import tempfile
from multiprocessing.pool import ThreadPool

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
NEED = ("scalp/pilot", "trend/h3_executor.py", "scalp/research/trend_paper.py")      # 그 판이 쓰는 파일
SEEDS, MISS, HOURS, COINS = (1, 2, 3), (0.0, 0.01), 5, 24
T0 = 1798329600 + 14 * 3600 + 7 * 60                               # 하루(0시 UTC · 아침 9시)가 바뀌는 것도 지나게
TICKS = ((2e6, 1000), (1e6, 500), (5e5, 100), (1e5, 50), (1e4, 10), (1e3, 1), (100, 0.1), (10, 0.01), (1, 0.001), (0, 0.0001))


class Coin(object):
    """값 · 출렁임 · 거래대금 · 호가 잔량이 저마다 움직이는 지어낸 종목."""

    def __init__(self, i, rnd):
        self.m, self.r = "KRW-C%02d" % i, rnd
        self.p = rnd.choice([3.2, 7.7, 21.5, 48.3, 77.0, 160.0, 420.0, 830.0, 1400.0, 2600.0, 5200.0, 15000.0]) * rnd.uniform(0.9, 1.1)
        self.vol, self.drift, self.lb, self.la, self.top = rnd.uniform(0.0004, 0.0011), 0.0, 0.0, 0.0, 0.33
        self.rate, self.acc, self.day, self.busy = rnd.uniform(4e5, 3e6), rnd.uniform(1e9, 5e9), None, 1.0
        self.wide = rnd.choice([1, 1, 1, 2])

    def step(self, t):
        r = self.r
        self.drift = 0.985 * self.drift + r.gauss(0, 0.00009)
        self.busy = math.exp(0.995 * math.log(self.busy) + r.gauss(0, 0.09))
        self.p *= math.exp(r.gauss(self.drift, self.vol * math.sqrt(self.busy)))
        self.lb, self.la = 0.997 * self.lb + r.gauss(0, 0.04) + 12 * self.drift, 0.997 * self.la + r.gauss(0, 0.04) - 12 * self.drift
        self.top = min(0.9, max(0.05, 0.99 * self.top + 0.0033 + r.gauss(0, 0.02)))
        if int(t // 86400) != self.day:
            self.acc, self.day = self.acc if self.day is None else 0.0, int(t // 86400)
        self.acc += self.rate * self.busy * r.random()
        k = next(s for lo, s in TICKS if self.p >= lo)
        bb = math.floor(self.p / k) * k
        ba = bb + self.wide * k
        bid, ask = 1e5 * math.exp(self.lb) / self.p, 1e5 * math.exp(self.la) / self.p
        units = [{"bid_price": round(bb - i * k, 8), "bid_size": bid * (self.top / 5 if i < 5 else (1 - self.top) / 10),
                  "ask_price": round(ba + i * k, 8), "ask_size": ask / 15} for i in range(15)]
        return units, round(bb if r.random() < 0.5 else ba, 8)


class Exchange(object):
    """시장가만 바로 체결하는 가짜 거래소. 낸 주문을 log 에 적는다."""

    def __init__(self, krw=90000.0):
        self.bal, self.orders, self.px, self.log, self.t = {"KRW": krw}, {}, {}, [], 0

    def place(self, market, side, identifier, krw=None, volume=None):
        cur, (bb, ba) = market.split("-")[1], self.px[market]
        px = ba if side == "bid" else bb
        vol = float(krw) / px if side == "bid" else float(volume)
        funds = vol * px
        sign = 1 if side == "bid" else -1
        self.bal["KRW"] -= sign * funds + funds * 0.0005
        self.bal[cur] = self.bal.get(cur, 0.0) + sign * vol
        self.log.append([round(self.t, 1), market, side, px])
        self.orders[identifier] = {"uuid": "u" + identifier, "state": "cancel" if side == "bid" else "done", "executed_volume": repr(vol), "trades_count": 1,
                                   "paid_fee": repr(funds * 0.0005), "trades": [{"price": repr(px), "volume": repr(vol), "funds": repr(funds)}]}
        return {"uuid": "u" + identifier}

    def order(self, identifier):
        return self.orders.get(identifier)

    def account(self, currency):
        return self.bal.get(currency, 0.0), 0.0


def one(root, seed, hours, miss, out):
    sys.dont_write_bytecode = True
    os.environ["OB_PILOT_H3_DIR"] = os.path.join(root, "trend")
    sys.path.insert(0, os.path.join(root, "scalp", "pilot"))
    import ob_live as ol
    import ob_pilot as ob
    for mod in (ob, ol, ol.hx):
        assert os.path.abspath(mod.__file__).startswith(os.path.abspath(root) + os.sep), mod.__file__
    rnd = random.Random(seed)
    coins = [Coin(i, rnd) for i in range(COINS)]
    ms = [c.m for c in coins]
    p = dict(ob.DEFAULTS, order_krw=6000, max_open=3, loss_cap_krw=0, daily_loss_cap_krw=0, max_entries_per_day=200,      # 실매매의 설정과 같게
             target=0.02, stop=0.01, hold_sec=14400, fade_sec=600, surge_pct=3.0, max_spread_pct=0.5)
    line = lambda lo, hi: [lo + (hi - lo) * i / 20.0 for i in range(21)]
    cfg = {m: {"bid_chg_q": line(-0.6, 0.9), "ask_chg_q": line(-0.6, 0.9), "share5_q": line(0.1, 0.6), "score_cuts": [0.5, 0.95], "busy_cut": 1.5e8} for m in ms}
    lead = ob.Pilot(p, cfg, ms, style="taker", fit={"value24": 1e9, "range": 3.0, "spread30": 0.6})
    ex, sig = Exchange(), []
    with tempfile.TemporaryDirectory() as folder:
        trader = ol.LiveTrader(p, ex, folder, notify=lambda s: True, bot_pids=lambda: [], sleep=lambda s: None)
        for i in range(int(hours * 720)):
            t = ex.t = T0 + 5.0 * i
            books, prices = [], []
            for c in coins:
                units, last = c.step(t)
                u = rnd.random()
                ex.px[c.m] = units[0]["bid_price"], units[0]["ask_price"]
                if u >= miss:                                      # 아니면 이 종목의 호가가 이번에 오지 않았다
                    books.append({"market": c.m, "timestamp": int(1000 * t), "orderbook_units": units})
                    if u >= 2 * miss:                              # 아니면 현재가만 오지 않았다
                        prices.append({"market": c.m, "trade_price": last, "trade_timestamp": int(1000 * (t - 0.7)), "acc_trade_price": c.acc, "acc_trade_price_24h": 3e9})
            quotes = ob.fetch_quotes(ms, get=lambda url, timeout=6: json.loads(json.dumps(books if "orderbook" in url else prices)))
            lead.on_poll(t, quotes)
            cands = lead.last_cands if lead.decided else None
            sig += [[round(t, 1), m, round(sc["score"], 9)] for m, sc in cands or []]
            trader.step(t, lead.last_quotes, cands, lead.strong(t))
    with open(out, "w") as f:
        json.dump({"signals": sig, "orders": ex.log, "krw": round(ex.bal["KRW"], 6)}, f)


def run(root, seed, hours, miss, out):
    """다른 판의 모듈이 섞이지 않게 따로 띄워 돌린다."""
    got = subprocess.run([sys.executable, os.path.abspath(__file__), "one", root, str(seed), str(hours), str(miss), out], capture_output=True, text=True)
    if got.returncode:
        raise RuntimeError(got.stderr[-600:])
    with open(out) as f:
        return json.load(f)


def differ(a, b):
    """두 번 흘린 것이 몇 곳에서 다른가(신호, 주문). 둘 다 0 이고 남은 원화까지 같아야 같은 것이다."""
    return tuple(sum(x != y for x, y in zip(a[k], b[k])) + abs(len(a[k]) - len(b[k])) for k in ("signals", "orders")) + (a["krw"] != b["krw"],)


def main(commits):
    with tempfile.TemporaryDirectory() as work:
        for c in commits:
            os.makedirs(os.path.join(work, c))
            pack = subprocess.run(["git", "-C", ROOT, "archive", c, *NEED], capture_output=True, check=True).stdout
            subprocess.run(["tar", "-x", "-C", os.path.join(work, c)], input=pack, check=True)
        jobs = [(c, seed, miss) for miss in MISS for seed in SEEDS for c in commits]
        with ThreadPool(4) as pool:
            got = dict(zip(jobs, pool.map(lambda j: run(os.path.join(work, j[0]), j[1], HOURS, j[2], os.path.join(work, "%s_%d_%g.json" % j)), jobs, 1)))
    bad = total = 0
    for miss in MISS:
        for seed in SEEDS:
            a = got[commits[0], seed, miss]
            total += len(a["orders"])
            for c in commits[1:]:
                n_sig, n_ord, won = differ(a, got[c, seed, miss])
                bad += bool(n_sig or n_ord or won)
                print("씨앗 %d · 못 읽음 %g%%: 신호 %d · 주문 %d | %s 와 다른 신호 %d · 다른 주문 %d%s" % (
                    seed, 100 * miss, len(a["signals"]), len(a["orders"]), c, n_sig, n_ord, " · 남은 원화가 다르다" if won else ""))
    print("%s: 주문 %d개가 %s" % (" · ".join(commits), total, "다른 곳이 있다(위)" if bad else "모두 같다"))
    return 1 if bad else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["one"] and len(sys.argv) == 7:
        one(sys.argv[2], int(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5]), sys.argv[6])
    elif len(sys.argv) > 2:
        sys.exit(main(sys.argv[1:]))
    else:
        sys.exit(__doc__)
