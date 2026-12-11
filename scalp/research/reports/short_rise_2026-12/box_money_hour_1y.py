# -*- coding: utf-8 -*-
"""1시간봉으로 본 박스 + 평소 거래대금 대비 거래대금 — 업비트 KRW 전 종목 1시간봉 1년치, 고문 판정 2026-12-11 ① C 나. [탐색]

**살아남은 종목만 본 값이다** — 업비트에서 지금 거래되는 종목만 받을 수 있어, 이 1년 사이 상장 폐지된 종목은 없다.
box_money_1y.py(가)는 상위 30 바스켓의 체결로 매수·매도를 나눠 본다. 여기서는 1시간봉이라 매수·매도 구분이 없어 거래대금(Q3)만 보되, 100위 밖까지 넓힌다.
여기서 나온 것을 돈에 바로 쓰지 않는다.

[정함 — 고문 판정 12/11 ① C 나 가 정한 것. 계산 전에 적는다]
  KRW 전 종목, 세 무리(1 ~ 30 / 31 ~ 100 / 그 밖).
  박스 = 창(3·7일) 변동폭 ≤ 그 종목 앞 30일 같은 길이 창의 30번째 백분위.
  Q3 만(1시간봉에는 매수·매도 구분이 없다): 창 거래대금 ÷ 평소 → 1 미만 / 1 ~ 2 / 2 ~ 4 / 4 이상. 원화 금액 칸 수도 같이.
  그 뒤는 라와 같다(뒤 24·72시간, +5·+15·+30%·−15% 닿음, ±15% 네 숫자, 같은 날 전 종목 대비 끝). 시장 상태(라-2)로도 나눈다.
  살아남은 종목만이라는 한계를 표 머리에 적는다.
[정함 — 쓰기 세션이 더한 것, 2026-12-11, 계산 전]
  · 자료·판단 칸(4시간마다)·무리·그 뒤를 재는 법·시장 상태·비용은 wide_1y.py·wide2_1y.py 그대로다.
  · 박스의 문턱은 wide2_1y.hour_box 와 같다: 창 변동폭 = (최고 − 최저) ÷ 평균 종가, 문턱 = 판단 칸에서 잰 같은 값의 앞 180칸(30일, 겹치는 창)의 30번째 백분위.
  · 평소 = 같은 길이 창 거래대금 가운데 지금 창과 겹치지 않는 앞 30일 것(창의 끝이 지금 창의 시작보다 앞인 4시간 칸 180개)의 중앙값. 가(box_money_1y.py)와 같은 뜻이다.
    180개가 다 있어야 낸다. (#637 은 겹치는 창으로 평소를 재고 문턱이 1 / 2 였다 — 그 표는 wide2_1y.md 에 그대로 둔다.)
  · 원화 칸 = 창 거래대금(억 원) 1 미만 / 1 ~ 5 / 5 ~ 10 / 10 ~ 30 / 30 ~ 50 / 50 ~ 100 / 100 ~ 300 / 300 이상(박스 칸 안). 칸 200개 이상·종목·날 30개 이상인 줄만 그 뒤를 적는다.
  · 줄: 무리 3 × 창 2 × (무리 전체 / 박스 전체 / Q3 넷 / 원화 여덟). 뒤 24·72시간의 +5·+15·+30·−15% 닿음, ±15% 네 숫자와 어림, 72시간 어림의 비용 뒤 값,
    끝의 같은 날 전 종목과의 차이(뒤 24·72시간, 7일 묶음 ±), 72시간 끝의 앞 절반 / 뒤 절반. Q3 1 미만 줄이 '가장 낮은 Q 칸' 이다.
  · 시장 상태별 표는 뒤 72시간만(박스 전체와 Q3 넷). 칸이 200개보다 적은 줄은 건수만 적는다.
  훑는 칸: 무리 3 × 창 2 × 14줄 × 13 + 시장 상태 4 × 무리 3 × 창 2 × 5줄 × 4 ≈ 1,600. 표만 남긴다(원자료·가공자료는 올리지 않는다).
[고침 — 고문 판정 12/11 ② C-1·C-3, 2026-12-11. 다시 돌리기 전에 적는다. 고치기 전(#640)의 표는 그 PR 의 box_money_hour_1y.md 에 있다]
  · 평소 = 창이 시작되기 전 30일 안에 다 드는 같은 길이 창들의 거래대금 중앙값: 판단 칸 j 면 끝이 j − 180 … j − (창 시간 ÷ 4) 칸인 창들(3일 창 163개, 7일 창 139개).
    그 창들이 다 있어야 낸다(지금 창과 겹치지 않는다). #640 은 끝이 지금 창 시작 앞 180칸인 창(더 먼 과거까지)을 썼다.
  · 그 밖의 정의·문턱·표는 그대로다(박스 · 거래 크기 줄을 새 평소로 다시 낸다).
사용: box_money_hour_1y.py DIR OUT   (DIR 은 wide_1y.py 와 같다) → OUT/box_money_hour_1y.md"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from box_money_1y import CD_MIN, Q3T, ROW_MIN, WON, band  # noqa: E402
from long_window_1y import tick_of  # noqa: E402
from wide2_1y import STATE_LAB, market_state, trailing_cut  # noqa: E402
from wide_1y import GROUPS, HORIZONS, STEP, X, after, day_diff, four, pm, prepare, roll, win_sum  # noqa: E402

BOX_W = (("3일", 72), ("7일", 168))
BACK, BOX_Q = 180, 30
NOTE = "**살아남은 종목만 본 값이다(상장 폐지된 종목은 없다).**"


def hour_box_q3(H, L, C, cumC, cumV, t, w, back=BACK, q=BOX_Q):
    """판단 시각 t 마다 → (box, q3, val). box 는 wide2_1y.hour_box 와 같다. val = 창 w 시간의 거래대금,
    q3 = val ÷ 평소(창이 시작되기 전 30일 안에 다 드는 같은 길이 창들의 거래대금 중앙값, usual_hour)."""
    te = np.arange(w + (t[0] - w) % STEP, t[-1] + 1, STEP)
    first = np.array([np.flatnonzero(np.isfinite(C[i]))[0] if np.isfinite(C[i]).any() else 10 ** 9 for i in range(C.shape[0])])
    with np.errstate(all="ignore"):
        rng = (roll(H, w, True, te) - roll(L, w, False, te)) / (win_sum(cumC, te, w) / w)
        val = win_sum(cumV, te, w)
    inside = (te[None, :] - w) >= first[:, None]
    rng, val = np.where(inside & np.isfinite(rng) & (rng > 0), rng, np.nan), np.where(inside, val, np.nan)
    cut = trailing_cut(rng, back, q)
    med = usual_hour(val, back, w // STEP)
    pos = (t - te[0]) // STEP
    with np.errstate(all="ignore"):
        box = np.isfinite(cut) & (rng <= cut)
        q3 = np.where(med > 0, val / med, np.nan)
    return box[:, pos], q3[:, pos], val[:, pos]


def usual_hour(val, back, s):
    """val(종목 수 × 판단 칸)의 칸 j 마다, 끝이 j − back … j − s 칸인 창들(창이 시작되기 전 back 칸 안에 다 드는 같은 길이 창)의 중앙값. 다 있어야 낸다."""
    from numpy.lib.stride_tricks import sliding_window_view
    L = back - s + 1
    out = np.full(val.shape, np.nan)
    if val.shape[1] <= back:
        return out
    for i in range(val.shape[0]):
        win = sliding_window_view(val[i], L)[:val.shape[1] - back]                     # win[k] = val[k … k + L − 1] → 칸 k + back 의 평소
        fin = np.isfinite(win).all(1)
        if fin.any():
            out[i, back:][fin] = np.median(win[fin], axis=1)
    return out


def main(DIR, OUT):
    d = prepare(DIR)
    names, C, kb, t, day, half, P, ok, G, OC = (d[k] for k in ("names", "C", "kb", "t", "day", "half", "P", "ok", "G", "OC"))
    OC5 = {hn: after(d["H"], d["L"], C, t, hh, x=0.05) for hn, hh in HORIZONS}
    e24, e72, f24, f72 = OC["24시간"]["end"], OC["72시간"]["end"], OC["24시간"]["first"], OC["72시간"]["first"]
    btc7, med7 = market_state(C, kb, G >= 0, t)
    ST = {"btc_up": btc7 > 0, "btc_dn": btc7 <= 0, "all_up": med7 > 0, "all_dn": med7 <= 0}
    with np.errstate(all="ignore"):
        cost = 0.001 + tick_of(P) / P * np.where(f72 == 1, 1.0, 2.0)
    pay = np.where(f72 == 1, X, np.where(f72 == -1, -X, e72)) - cost
    BX = {wn: hour_box_q3(d["H"], d["L"], C, d["cumC"], d["cumV"], t, wh) for wn, wh in BOX_W}
    print("  값 계산 끝", flush=True)

    def coin_days(M):
        return int(sum(len(np.unique(day[M[i]])) for i in range(M.shape[0]) if M[i].any()))

    def rows_of(base):
        out = [("무리 전체", base, None)]
        for wn, _wh in BOX_W:
            box, q3, val = BX[wn]
            bb = base & box
            out.append(("%s 박스 전체" % wn, bb, None))
            b3, bw = band(q3.ravel(), Q3T).reshape(q3.shape), band(val.ravel(), WON).reshape(val.shape)
            out += [("%s 박스 · Q3 거래대금 ÷ 평소 %s" % (wn, lab), bb & (b3 == j), None) for j, (_a, _b, lab) in enumerate(Q3T)]
            out += [("%s 박스 · 원화(창 거래대금) %s" % (wn, lab), bb & (bw == j), "won") for j, (_a, _b, lab) in enumerate(WON)]
        return out
    fo = lambda f: "-" if f is None else "%.1f%% / %.1f%% / %.0f%% / %+.2f%% → %+.2f%%" % (100 * f[0], 100 * f[1], 100 * f[2], 100 * f[3], 100 * f[4])
    hit = lambda h, M: " / ".join("%.1f%%" % (100.0 * a[M].mean()) for a in (OC5[h]["up"], OC[h]["up"], OC[h]["up2"], OC[h]["dn"]))
    md = ["## 1시간봉으로 본 박스 + 평소 거래대금 대비 거래대금 (고문 판정 12/11 ① C 나, ② C-1 고침, 2026-12-11) [탐색]", "",
          "`wide_1y.md` 와 같은 자료(KRW %d종목 1시간봉, 4시간마다 판단)다. 정의는 계산 전에 `box_money_hour_1y.py` 머리에 적었다. %s" % (len(names), NOTE),
          "박스 = 창의 (최고 − 최저) ÷ 평균이 그 종목 앞 30일 같은 길이 창 값의 30번째 백분위 이하. Q3 = 창 거래대금 ÷ 평소(창이 시작되기 전 30일 안에 다 드는 같은 길이 창들의 거래대금 중앙값).",
          "1시간봉에는 매수·매도 구분이 없다 — 매수 주도 금액으로 본 것은 `box_money_1y.md`(상위 30 바스켓)에 있다.",
          "네 숫자 = +15%% 먼저 / −15%% 먼저 / 둘 다 안 닿음 / 안 닿은 것의 끝 평균 → 맞대칭 청산 어림(비용 전). ± 는 달력 7일씩 묶은 1.96 × 표준오차(%%p)다. 칸이 %d개보다 적은 줄(원화 줄은 종목·날 %d개보다 적은 줄도)은 건수만 적었다." % (ROW_MIN, CD_MIN), "",
          "### 무리 · 박스 · 거래 크기 — %s" % NOTE, "",
          "| 무리 | 줄 | 칸 (무리 안 비율) | 종목·날 | 뒤 24시간 닿음: +5% / +15% / +30% / −15% | 뒤 72시간 닿음: +5% / +15% / +30% / −15% | 네 숫자 뒤 24시간 | 네 숫자 뒤 72시간 | 72시간 어림(비용 뒤) | 뒤 24시간 끝: 같은 날 전 종목과의 차이 | 뒤 72시간 끝: 차이 | 72시간: 앞 절반 | 뒤 절반 |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for g in range(3):
        base = ok & (G == g)
        bn = int(base.sum())
        for nm, M, kind in rows_of(base):
            n, cd = int(M.sum()), coin_days(M)
            if n < ROW_MIN or (kind == "won" and cd < CD_MIN):
                md.append("| %s | %s | %s | %s | - | - | - | - | - | - | - | - | - |" % (GROUPS[g], nm, format(n, ","), format(cd, ",")))
                continue
            md.append("| %s | %s | %s (%.1f%%) | %s | %s | %s | %s | %s | %+.2f%% | %s | %s | %s | %s |" % (
                GROUPS[g], nm, format(n, ","), 100.0 * n / max(1, bn), format(cd, ","), hit("24시간", M), hit("72시간", M), fo(four(f24[M], e24[M])), fo(four(f72[M], e72[M])),
                100 * float(np.nanmean(pay[M])), pm(day_diff(M, ok, e24, day)), pm(day_diff(M, ok, e72, day)),
                pm(day_diff(M & (half == 0)[None, :], ok, e72, day)), pm(day_diff(M & (half == 1)[None, :], ok, e72, day))))
    md.append("")
    for key, lab in STATE_LAB:
        st = ST[key][None, :]
        md += ["### 시장 상태: %s (뒤 72시간) — %s" % (lab, NOTE), "", "| 무리 · 줄 | 칸 | 네 숫자 → 어림 | 어림(비용 뒤) | 끝 가격 평균 | 끝: 같은 날 전 종목과의 차이 |", "|---|---|---|---|---|---|"]
        for g in range(3):
            for nm, M, kind in rows_of(ok & (G == g) & st):
                if kind == "won":
                    continue
                n = int(M.sum())
                if n < ROW_MIN:
                    md.append("| %s · %s | %s | - | - | - | - |" % (GROUPS[g], nm, format(n, ",")))
                    continue
                md.append("| %s · %s | %s | %s | %+.2f%% | %+.2f%% | %s |" % (GROUPS[g], nm, format(n, ","), fo(four(f72[M], e72[M])), 100 * float(np.nanmean(pay[M])),
                                                                     100 * float(np.nanmean(e72[M])), pm(day_diff(M, ok, e72, day))))
        md.append("")
    md = [x.replace("%%", "%") for x in md]
    (OUT / "box_money_hour_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
