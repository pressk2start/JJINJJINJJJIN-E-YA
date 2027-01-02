#!/usr/bin/env python3
"""승률이 시장 전체를 얼마나 따라가나(사용자 1/2: "어제까지 승률 좋게 잘 나왔어"). [탐색]. 서버 밖에서만 돌린다.

  python3 market.py <되살린 폴더> <웃돈 연구의 작업 폴더>          작업 폴더의 price.npz = ../live_prem_2027-01/prem.py load 가 낸 1분 종가(연구 10종목은 없다)

시장 = 종목들의 가운데값이 그 시간 동안 움직인 것. 판단한 때까지 닫힌 분만 쓴다. 0 위 / 0 아래 둘로만 나누고, 결과는 지금 규칙(−1%)으로 판 손익이다.
'산 뒤' 는 까닭을 보려는 것이지 살 때 알 수 있는 값이 아니다. 창(30분 · 1 · 4 · 24시간)은 보기 전에 정했다."""
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "live_minute_2027-01")]
import minute  # noqa: E402
import peak as pk  # noqa: E402

op = pk.op
BASE = 1798329600                                                   # price.npz 의 첫 분이 열린 때
kst = lambda day, hour, mi: op.START + (day - 28) * 86400 + (hour - 9) * 3600 + mi * 60      # 12월의 날. 1/1 = 32일
RULE, NIGHT, LAST = kst(29, 7, 33), kst(31, 22, 18), kst(32, 10, 50)      # 손절 −1% 를 올린 때 · 시세 읽는 코드를 만진 첫 판(#701)의 앞 · 받은 기록의 끝


def line(path):
    r = op.load(path).row()
    return r["t"], r["m"], r["kind"] == "buy", op.brief(r, op.SELL)[4]


def closed(t):
    """t 까지 닫힌 마지막 분의 번호(분 k 는 BASE + 60(k + 1) 에 닫힌다)."""
    return np.floor((np.asarray(t, float) - BASE) / 60).astype(int) - 1


def moved(px, a, b):
    """분 a 의 끝에서 분 b 의 끝까지 종목들의 가운데값이 움직인 %. 값이 없는 때면 nan."""
    ok, out = (a >= 0) & (b < px.shape[1]), np.full(len(a), np.nan)
    if ok.any():
        out[ok] = np.nanmedian(100 * (px[:, b[ok]] / px[:, a[ok]] - 1), axis=0)
    return out


def main(folder, work):
    with Pool(4) as pool:
        rows = sorted(pool.map(line, pk.each(folder), 16))
    t, y, real = np.array([r[0] for r in rows], float), np.array([r[3] for r in rows], float), np.array([r[2] for r in rows])
    coin = np.unique([r[1] for r in rows], return_inverse=True)[1]
    z = np.load(os.path.join(work, "price.npz"))
    px = np.array([z[k] for k in z.files if k.endswith("|u") and not k.startswith("USDT|")])
    who = (("모든 신호", np.ones(len(t), bool)), ("산 것", real))
    for a, b, name in ((RULE, NIGHT, "12/29 07:33 ~ 12/31 22:18"), (NIGHT, LAST, "12/31 22:18 ~ 1/1 10:50")):
        m = moved(px, closed([a]), np.minimum(closed([b]), px.shape[1] - 1))[0]
        print("%s · 시장 %+.2f%% | %s" % (name, m, " | ".join("%s %d번 이김 %.0f%% 한 번 %+.2f%%" % (
            g, q.sum(), 100 * (y[q] > 0).mean(), y[q].mean()) for g, e in who for q in [e & (t >= a) & (t < b)])))
    k, live = closed(t), t >= RULE
    for name, m in [("산 뒤 %d시간" % h, moved(px, k, k + 60 * h)) for h in (1, 4)] + [
            ("사기 전 " + s, moved(px, k - w, k)) for s, w in (("30분", 30), ("1시간", 60), ("4시간", 240), ("24시간", 1440))]:
        said = []
        for g, e in who:
            up, dn = live & e & (m > 0), live & e & (m <= 0)
            d = minute.gap(y, up, dn, t, coin)
            said.append("%s 오름 %d번 %.0f%% ↔ 내림 %d번 %.0f%% · 손익 차이 %+.2f%%p(±%.2f)" % (
                g, up.sum(), 100 * (y[up] > 0).mean(), dn.sum(), 100 * (y[dn] > 0).mean(), d[0], 2 * d[1]))
        print("시장이 %s | %s" % (name, " | ".join(said)))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
