# -*- coding: utf-8 -*-
"""가리기(screen.py)의 '같은 날 안에서 섞는 순열 검정' 이 맞게 보정돼 있는지 본다 — 독립 재검(2026-12-05)에서 나온 점검.

정보가 있을 수 없는 가짜 지표를 만들어, 탐색 통과 기준(p < 0.01 이고 7개 달 중 5개 이상 같은 방향)을 넘는 비율을 센다.
검정이 맞게 보정돼 있으면 1% 이하여야 한다.
  A 시장 가짜   — (날, 30분 칸)마다 난수 하나. 같은 시각의 모든 종목이 같은 값을 쓴다(시장 지표와 같은 구조).
  B 날 옮긴 ETH — 진짜 KRW-ETH 15분 수익을, 같은 시각의 다른 날(5 ~ 44일 앞이나 뒤)에서 읽은 것.
  C 사건 난수   — 사건마다 난수 하나(61개 판단 시점이 같은 값). 대조.
  D 행 난수     — 행마다 난수. 대조.
screen.py 의 함수·묶는 법·순열을 그대로 쓴다(그 파일의 'rows = []' 앞까지를 실행한다). 답은 ±2% 만 본다.
사용: placebo.py DATA OUT [되풀이 수, 기본 200] [답 파일, 기본 labels_trade.npz]"""
import sys
from pathlib import Path

import numpy as np

DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2])
NREP = int(sys.argv[3]) if len(sys.argv) > 3 else 200
LABF = sys.argv[4] if len(sys.argv) > 4 else "labels_trade.npz"
src = (Path(__file__).parent / "screen.py").read_text(encoding="utf-8").split("\n")
cut = next(i for i, line in enumerate(src) if line.startswith("rows = []"))
ns = {"__name__": "screen_functions"}
argv, sys.argv = sys.argv, ["screen.py", str(OUT), LABF]
exec(compile("\n".join(src[:cut]), "screen.py", "exec"), ns)
sys.argv = argv
NE, NJ, EXP, T0 = ns["NE"], ns["NJ"], ns["EXP"], ns["T0"]
Yg, stat, month_dirs, PERM, bins_for, assign = ns["Y"]["x2"], ns["stat"], ns["month_dirs"], ns["PERM"], ns["bins_for"], ns["assign"]
D = ns["D"].reshape(NE, NJ)
g = np.load(DATA / "grid_up.npz")
coins = [str(c) for c in g["coins"]]
ceth = g["C"][coins.index("KRW-ETH")].copy()
N = len(ceth)
rng = np.random.default_rng(20261205)


def test(X):
    spec = bins_for(X[EXP])
    nb = len(spec[1]) + (0 if spec[0] == "cat" else 1)
    B = assign(X, spec)
    d0 = stat(B, Yg, EXP, nb)[0]
    if not np.isfinite(d0):
        return None
    null = np.array([stat(B, Yg[p], EXP, nb)[0] for p in PERM["exp"]])
    p = (1 + np.sum(np.abs(null) >= abs(d0))) / (1 + len(null))
    mh, _mt = month_dirs(B, Yg, EXP, nb, np.sign(d0))
    return p, mh


def shifted_eth():
    while True:
        s = int(rng.integers(5, 45)) * int(rng.choice([-1, 1]))
        dd = D + 1440 * s
        if dd.min() - 15 >= 0 and dd.max() < N:
            return ceth[dd] / ceth[dd - 15] - 1


slot = ((T0 + D) // 1440 - T0 // 1440) * 48 + ((T0 + D) % 1440) // 30
MAKE = (("A 시장 가짜: (날, 30분 칸)마다 난수, 모든 종목이 같은 값", lambda: rng.standard_normal(int(slot.max()) + 1)[slot]),
        ("B 날 옮긴 ETH: 진짜 ETH 15분 수익을 다른 날 같은 시각에서 읽음", shifted_eth),
        ("C 사건마다 난수 (대조)", lambda: np.repeat(rng.standard_normal(NE)[:, None], NJ, 1)),
        ("D 행마다 난수 (대조)", lambda: rng.standard_normal((NE, NJ))))
md = ["## 순열 검정의 보정 점검 — 가짜 지표 (답 ±2%%, 탐색 구간, 되풀이 %d번씩)" % NREP, "",
      "정보가 없는 가짜 지표가 탐색 통과 기준을 넘는 비율. 검정이 맞게 보정돼 있으면 1% 이하여야 한다.", "",
      "| 가짜 지표 | p < 0.01 | p < 0.05 | 탐색 통과 기준(p < 0.01, 5개 달 이상 같은 방향) |", "|---|---|---|---|"]
for name, make in MAKE:
    ps, npass, n = [], 0, 0
    for _ in range(NREP):
        r = test(np.asarray(make(), dtype=np.float64))
        if r is None:
            continue
        n += 1
        ps.append(r[0])
        npass += int(r[0] < 0.01 and r[1] >= 5)
    ps = np.array(ps)
    md.append("| %s | %.1f%% | %.1f%% | %.1f%% |" % (name, 100 * (ps < 0.01).mean(), 100 * (ps < 0.05).mean(), 100 * npass / max(1, n)))
    print(md[-1], flush=True)
(OUT / "placebo.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print("\n".join(md))
