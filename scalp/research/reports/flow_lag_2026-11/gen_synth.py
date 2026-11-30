# -*- coding: utf-8 -*-
"""계산·검산 코드를 시험할 가짜 자료를 만든다(실제 시세와 무관). 사용: gen_synth.py OUT"""
import datetime as dt, gzip, json, sys
from pathlib import Path
import numpy as np
OUT = Path(sys.argv[1]); (OUT / "m1").mkdir(parents=True, exist_ok=True)
UTC = dt.timezone.utc
rng = np.random.default_rng(7)
months = ["2025-11", "2025-12", "2026-01", "2026-02", "2026-03", "2026-04", "2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
use = {"2025-12": 0, "2026-01": 1, "2026-09": 2, "2026-10": 3}
coins = ["KRW-BTC"] + ["KRW-A%02d" % i for i in range(1, 17)]
baskets = {ym: [] for ym in months}
for ym, j in use.items():
    baskets[ym] = [c for c in coins if not (c == "KRW-A16" and j % 2 == 0)]     # A16 은 한 달 걸러 든다(구간이 끊긴다)
(OUT / "baskets.json").write_text(json.dumps(baskets, indent=1))
minute = lambda y, m, d=1: int(dt.datetime(y, m, d, tzinfo=UTC).timestamp() // 60)
spans = [(minute(2025, 11, 30), minute(2026, 2, 1)), (minute(2026, 8, 31), minute(2026, 11, 1))]
iso = lambda t: dt.datetime.fromtimestamp(t * 60, tz=UTC).strftime("%Y-%m-%d")
for a, b in spans:
    n = b - a
    burst = np.zeros(n)
    for s in rng.choice(n - 30, size=n // 900, replace=False):                   # 가끔 알트가 5분에 걸쳐 함께 오른다
        burst[s:s + 5] += rng.uniform(0.0012, 0.0030)
    for ci, c in enumerate(coins):
        if c == "KRW-A16":
            sub = [(minute(2026, 1, 1) - 1440, minute(2026, 2, 1))] if a < minute(2026, 6, 1) else [(minute(2026, 10, 1) - 1440, minute(2026, 11, 1))]
        else:
            sub = [(a, b)]
        for s0, s1 in sub:
            m = s1 - s0
            off = s0 - a
            base = 82000000.0 if c == "KRW-BTC" else float(rng.choice([900.0, 1500.0, 2400.0, 4200.0, 7000.0, 80.0, 30000.0, 150.0]))
            tick = 1000.0 if base > 2e6 else (10.0 if base >= 10000 else 5.0 if base >= 5000 else 1.0 if base >= 100 else 0.1)
            lag = 6 if ci in (1, 2, 3) else 0                                     # 앞의 세 알트는 늦게 따라간다
            common = np.zeros(m) if c == "KRW-BTC" else np.concatenate((np.zeros(lag), burst[off:off + m - lag]))
            ret = rng.normal(0, 0.0004 if c == "KRW-BTC" else 0.0007, m) + common
            px = base * np.exp(np.cumsum(ret))
            px = np.maximum(np.round(px / tick), 1) * tick
            vol = np.exp(rng.normal(13.0, 1.3, m)) * (1 + 40 * (rng.random(m) < 0.004))
            dead = rng.random(m) < (0.0 if c == "KRW-BTC" else 0.02 + 0.03 * (ci % 4))
            if c != "KRW-BTC":
                dead[10000:10300] = True                                          # 거래소 점검처럼 한동안 전 종목이 멈춘다
            if c == "KRW-BTC":
                dead[10000:10300] = True
            rows, page = [], []
            for i in range(m):
                if dead[i]:
                    continue
                o = px[i - 1] if i else px[i]
                hi, lo = max(o, px[i]) + tick * int(rng.random() < 0.2), min(o, px[i]) - tick * int(rng.random() < 0.2)
                page.append([s0 + i, float(o), float(hi), float(max(lo, tick)), float(px[i]), float(vol[i] / px[i]), float(vol[i])])
                if len(page) == 200:
                    rows.append(page); page = []
            if page:
                rows.append(page)
            f = OUT / "m1" / ("%s_%s_%s.jsonl.gz" % (c, iso(s0), iso(s1)))
            with gzip.open(f, "wt") as g:
                for p in rows[::-1]:
                    g.write(json.dumps(p[::-1]) + "\n")
            f.with_suffix(".done").write_text("x\n")
    print("구간", iso(a), iso(b), flush=True)
