# -*- coding: utf-8 -*-
"""큰 거래 + 좁은 가격 뒤 — 창 길이에 따라, 받아냄과 사들임에 따라 갈리나. 고문 판정 2026-12-12 ① E. [탐색]

앞선 사건 연구(box_buy_event_1y · box_buy_wide_1y, ⑧)에서 '박스 + 매수 우위 → 급등' 은 서지 않았다. 남은 관찰은 '100위 밖 · 7일 박스 · 큰 거래(방향 무관) 뒤 오름이 먼저 오는 쪽' 하나다.
고문의 독립 재현에서 그 줄은 계산이 맞았지만 비용 뒤 0 과 가려지지 않았고 새 날짜(2026-11-21 ~ 12-08)에서 뒤집혔다. 여기서는 그 관찰이 창 길이와 받아냄/사들임에 따라 갈리는지만 본다.
여기서 나온 것을 돈에 바로 쓰지 않는다. 수익 연구는 하지 않는다. **지금 거래되는 종목만 본 값이다(살아남은 종목).** 1년(2025-11-21 ~ 2026-11-20)은 이미 여러 번 본 구간이다.

[정함 — 고문 판정 12/12 ① E 가 정한 것. 계산 전에 적는다]
  물음: '큰 거래 + 좁은 가격' 뒤가 창 길이에 따라, 받아냄과 사들임에 따라 갈리나.
  무리 셋(그 시각 앞 30일 거래대금 순위 1 ~ 30 / 31 ~ 100 / 그 밖). 창 12 · 24 · 48시간 · 3일 · 7일. 판단 4시간마다. 박스 · 평소 · 72시간 띄움 · 그 뒤는 ⑧ C 그대로.
  줄: 박스 · Q3 < 1(견줄 것) / 1 ~ 2 / ≥ 2.  Q3 = 창 거래대금 ÷ 평소(창이 시작되기 전 30일 안에 다 드는 같은 길이 창들의 중앙값).
      Q3 ≥ 2 는 둘로도: 받아냄(창 순매수 비율 ≤ 그 종목 앞 30일 같은 길이 창들의 중앙값) / 사들임(> 중앙값).
  주로 보는 칸: Q3 ≥ 2 의 세 줄 × 창 5 × 무리 3 × (24 · 72시간 +5 · +10% 닿음 넷, ±5 · ±10% 먼저 닿음 둘) = 45줄 × 6 = 270칸. 열 넷(아래)까지 세면 1,080칸이다.
  열: 1년 전체 / 앞 절반 / 뒤 절반 / 새 날짜(2026-11-21 ~ 받을 수 있는 마지막 날. 1시간봉과 체결 파일을 더 받는다). 새 날짜는 12/04 폭락 주를 낀 값이다.
  통과 기준(미리 정함. 결과를 본 뒤 바꾸지 않는다):
      사건 100 이상, 두 절반 모두 ±10% 먼저의 (오름 − 내림)이 견줄 것보다 5%p 이상 크고, 새 날짜(사건 30 이상일 때)에서 그 차이의 부호가 뒤집히지 않음.
  참고 열: 박스 지속 시간(24시간 창 변동폭이 문턱 이하였던 4시간 칸이 판단 시각까지 이어진 수 × 4시간)의 중앙값, 거꾸로 보기(급등 가운데 신호가 있던 몫).
[정함 — 쓰기 세션이 더한 것, 2026-12-12, 계산 전]
  · 1시간봉: 옛 폴더(2025-10-01 ~ 2026-11-24, wide_1y.py 가 쓴 것)의 줄은 그대로 두고 그 뒤 시간만 더 받아 새 폴더에 둔다(h1x 단계). 끝 = 2026-12-12 00시(UTC) — 일별 체결 파일이 12-11 까지 있다.
    종목은 옛 폴더의 종목 그대로다(2026-12-10 에 거래되던 KRW 종목). 무리 · 판단 칸 · 사는 값은 wide_1y.prepare 를 끝만 늘려 쓴다(1년의 칸은 전과 같아야 한다 — run 이 확인해 적는다).
  · 판단 칸: 1년 = 2025-11-21 ~ 2026-11-20, 새 날짜 = 2026-11-21 ~ 뒤 72시간 1시간봉이 있는 마지막 칸(2026-12-09 00시). 앞 / 뒤 절반은 2026-06-01 로 나눈다.
  · 박스와 Q3 는 box_money_hour_1y.hour_box_q3 그대로다(창 변동폭 ≤ 그 종목 앞 180칸(30일)의 30번째 백분위, 평소 = 창 시작 전 30일 안에 다 드는 같은 길이 창들의 중앙값).
  · 띄움: 줄마다 따로, 같은 종목에서 앞 72시간 안에 그 줄의 사건이 없던 첫 칸. 1년과 새 날짜를 이어서 띄운다. 받아냄 · 사들임도 줄마다 따로 띄운다.
  · 그 뒤는 1시간봉만으로 본다 — 모든 사건에 가격이 있으므로 체결 파일이 없어 빠지는 사건이 없다(box_buy_wide_1y 는 뒤 72시간 체결 파일이 없는 사건 22 ~ 49개를 뺐다. 제3세션이 짚은 것).
    사는 값 = 판단 시각 직전 1시간봉 종가. +5 · +10% / −5 · −10% 닿음은 뒤 24 · 72시간의 고가 · 저가로, 먼저 닿음은 뒤 72시간에서 시간 단위로 본다 — 같은 시간에 둘 다 닿으면 '같이'.
  · (오름 − 내림) = ±10% 먼저 닿음의 오름 몫 − 내림 몫. '견줄 것보다 5%p 이상' = 그 줄의 (오름 − 내림) − 견줄 것(같은 무리 · 같은 창 · 같은 열의 박스 · Q3 < 1)의 (오름 − 내림) ≥ 5%p.
    새 날짜에서 '뒤집힘' = 그 차이가 0 보다 작음. 새 날짜의 그 줄 사건이 30 미만이거나 견줄 것 사건이 30 미만이면 그 조건은 보지 못한 것으로 적는다(통과 여부는 앞의 두 조건으로만, '새 날짜 미확인' 을 붙인다).
  · 받아냄 / 사들임: 창 매수 · 매도 주도 금액은 일별 체결 파일을 1시간씩 모은 것이고 창의 모든 날 파일이 있어야 한다(1시간봉 거래대금이 0 인 날은 체결 0 으로 친다).
    순매수 비율 = (B − S) ÷ (B + S). 중앙값은 4시간 칸마다 잰 같은 길이 창의 순매수 비율 앞 180칸(그 칸 제외)에서 낸다(180칸이 다 있어야). 낼 수 없는 박스 · Q3 ≥ 2 칸은 두 줄에서 빠지고 그 수를 적는다.
  · 받을 체결 파일 = 박스 · Q3 ≥ 2 인 판단 칸(세 무리, 다섯 창, 1년 + 새 날짜)의 창의 날 + 앞 30일의 날 가운데 아직 없는 것. 판단 시각에 알 수 있는 조건만으로 고른다. 받기 전에 개수를 적는다.
  · ± 는 사건을 달력 7일씩 묶어 낸 1.96 × 표준오차. 차이의 ± 는 두 쪽 것을 제곱합한 것이고, 한쪽이라도 낼 수 없으면(묶음 5개 미만) '-' 로 적는다(0 으로 치지 않는다).
  · 거꾸로 보기: 급등 = 1년의 판단 칸 가운데 뒤 72시간 최대 상승 ≥ +20% 인 칸에서 같은 종목 앞 72시간 안에 급등 칸이 없던 첫 칸. 그 칸에 박스 · Q3 ≥ 2 가 켜져 있던 몫, 그 칸을 포함한 앞 72시간 안에 켜졌던 몫, 견줄 값으로 판단 칸 전체의 같은 몫.
  · 사건이 30개보다 적은 줄 · 열의 비율은 건수만 적는다.
[첫 결과를 본 뒤 더한 것, 2026-12-12 — 정의와 통과 기준은 그대로]
  · 통과 기준 표 아래에 참고 한 줄: 참 차이가 0 일 때 두 절반이 우연히 둘 다 5%p 를 넘을 확률을 줄마다 그 줄의 ± 로 어림해 더한 수(우연으로 통과할 줄 수의 어림),
    새 날짜의 차이가 0 보다 작은 줄 수. 45줄을 한꺼번에 볼 때의 눈금으로 적는 것이고 판정을 바꾸지 않는다.
사용: box_vol_side_1y.py h1x  HDIR HDIR2 [끝날]   옛 1시간봉 폴더 → 늘린 폴더
      box_vol_side_1y.py need  DATA HDIR2 OUT      받을 종목 · 날 → OUT/need_side.json
      box_vol_side_1y.py fetch DATA OUT            → DATA/uptrade_side/
      box_vol_side_1y.py flows DATA OUT            받은 모든 체결 파일(uptrade · uptrade_wide · uptrade_side) → OUT/hour_flows.npz (시간마다 매수 · 매도 주도 금액)
      box_vol_side_1y.py run   HDIR2 OUT [HDIR]    → OUT/box_vol_side_1y.md (HDIR 를 주면 1년의 칸이 옛 1시간봉으로 낸 것과 같은지 확인해 적는다)
[#655 의 첫 결과를 본 뒤 더한 것, 2026-12-12 — 앞의 정의는 그대로다]
  · 고문 판정 12/12 ② C: 같은 종목 견줌 열 — 사건마다 같은 종목 ±45일 안의 견줄 사건(같은 무리 · 같은 창의 박스 · Q3 < 1, 둘 이상)의 평균과의 차이를 평균, 7일 묶음 ±.
    통과 기준에 한 줄: 같은 종목 견줌에서도 ±10% 먼저의 (오름 − 내림) 차이가 같은 부호(0 보다 큼). 견줄 사건은 1년 · 새 날짜를 가리지 않고 ±45일 안이면 쓴다.
  · 사용자 12/12('10% 도달은 늘 10% 를 먹으려는 것이 아니니 3 · 5 · 7% 도 같이'): 닿음과 먼저 닿음을 ±3 · ±5 · ±7 · ±10% 로 낸다. 통과 기준은 ±10% 그대로 두고,
    같은 기준을 ±3 · ±5 · ±7% 에 대 본 결과를 참고 표로 적는다(훑는 칸이 45줄 × 크기 넷으로 는다).
  · 제3세션 12/12: (1) 문턱에 정확히 닿은 경우를 놓치던 계산을 고쳤다 — box_buy_event_1y.outcome 의 여유 TOL(100 × 1.1 = 110.00000000000001 이라 110 에 닿은 것을 놓쳤다. +10% 는 값의 절반쯤에서
    놓치고 −10% 는 놓치지 않는 치우침이었다). 고치기 전후의 차이를 결과 글에 적는다. (2) Q3 ≥ 2 줄의 같은 사건을 받아냄 / 사들임 / 나눌 수 없음으로 나눈 참고 표를 더한다(줄마다 따로 띄운 줄은 그대로 둔다).
    (3) 새 날짜 사건이 30 미만이면 판정을 '보류' 로 적는다(기준의 글자는 그대로다).
[받기 전 셈, 2026-12-12] 1시간봉: 306종목에 120,474시간을 더함(끝 2026-12-11 23시). 박스 · Q3 ≥ 2 칸 20,882개, 그 창 + 앞 30일의 종목 · 날 57,204개 가운데 없는 것 1,880개(137종목)
  — 새 날짜 쪽 1,205, 1년 쪽 675(그 가운데 436개는 ⑧ B-3 때 업비트에 없다고 확인된 KRW-CLEAR · MANTRA · DATA 의 날)."""
import datetime as dt
import glob
import json
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from accum_ticks_1y import rolling_ext  # noqa: E402
from box_buy_event_1y import SPACE, TOL, outcome, space_events, week_rate, window_flow  # noqa: E402
from box_money_hour_1y import hour_box_q3  # noqa: E402
from wide_1y import A, END, SPLIT, hour, prepare  # noqa: E402

NEW_B = "2026-12-12"                                       # 늘린 1시간봉의 끝(UTC 날짜, 그 날 00시 앞까지)
WINDOWS = (("12시간", 12), ("24시간", 24), ("48시간", 48), ("3일", 72), ("7일", 168))
GROUPS = ("거래대금 1 ~ 30위", "31 ~ 100위", "그 밖")
ROWS = (("ctrl", "박스 · Q3 < 1 (견줄 것)"), ("mid", "박스 · Q3 1 ~ 2"), ("big", "박스 · Q3 ≥ 2"), ("absorb", "박스 · Q3 ≥ 2 · 받아냄"), ("buy", "박스 · Q3 ≥ 2 · 사들임"))
MAIN = ("big", "absorb", "buy")
PARTS = ("1년", "앞 절반", "뒤 절반", "새 날짜")
HIST_H, SURGE, ROW_MIN = 720, 0.20, 30
PASS_N, PASS_D, NEW_N = 100, 0.05, 30
XS = (0.03, 0.05, 0.07, 0.10)                              # 닿음 · 먼저 닿음을 보는 크기. 통과 기준은 ±10% 다
SAME_DAYS, SAME_MIN = 45, 2                                # 같은 종목 견줌: ±45일 안의 견줄 사건 둘 이상
API = "https://api.upbit.com/v1/candles/minutes/60"


# ---------------------------------------------------------------- 1시간봉 늘리기
def _get_json(url, tries=8):
    import urllib.error
    import urllib.request
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research-fetch/1.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(1.0 + 1.5 * k if e.code == 429 else 0.5 + k)
        except Exception:
            time.sleep(0.5 + k)
    raise RuntimeError("받기 실패 " + url)


def merge_rows(old, new, cut, end):
    """옛 줄(시 번호 < cut 만 남긴다) + 새 줄(cut ≤ 시 번호 < end). 시 번호 차례로."""
    rows = {int(r[0]): r for r in old if r[0] < cut}
    rows.update({int(r[0]): r for r in new if cut <= r[0] < end})
    return [rows[h] for h in sorted(rows)]


def step_h1x(HDIR, HDIR2, new_b=NEW_B):
    HDIR2.mkdir(parents=True, exist_ok=True)
    end = hour(new_b)
    to = dt.datetime.fromtimestamp(end * 3600, tz=dt.timezone.utc)

    def one(p):
        f = HDIR2 / p.name
        if f.exists():
            return 0
        old = json.loads(p.read_text())
        cut = (int(old[-1][0]) + 1) if old else hour("2026-11-25")
        new, cur = [], to
        while True:
            js = _get_json("%s?market=%s&count=200&to=%s" % (API, p.stem, cur.strftime("%Y-%m-%dT%H:%M:%SZ")))
            if not js:
                break
            for c in js:
                h = hour(c["candle_date_time_utc"])
                new.append([h, c["opening_price"], c["high_price"], c["low_price"], c["trade_price"], c["candle_acc_trade_price"]])
            first = min(r[0] for r in new)
            if first <= cut or len(js) < 200:
                break
            cur = dt.datetime.fromtimestamp(first * 3600, tz=dt.timezone.utc)
            time.sleep(0.12)
        rows = merge_rows(old, new, cut, end)
        f.write_text(json.dumps(rows))
        return len(rows) - sum(1 for r in old if r[0] < cut)

    files = sorted(HDIR.glob("KRW-*.json"))
    with ThreadPoolExecutor(4) as ex:
        add = list(ex.map(one, files))
    print("종목 %d, 더한 시간 %d" % (len(files), sum(add)), flush=True)


# ---------------------------------------------------------------- 받을 체결과 시간 단위로 줄이기
def day_tag(coin, d):
    return "%s_%s" % (coin, (dt.date(1970, 1, 1) + dt.timedelta(int(d))).strftime("%Y%m%d"))


def load(HDIR2, new_b=NEW_B):
    d = prepare(HDIR2, b=new_b, end=new_b)
    d["h0"], d["nh"] = hour(A), d["H"].shape[1]
    d["part"] = np.where(d["day"] >= hour(END) // 24, 2, np.where(d["day"] >= hour(SPLIT) // 24, 1, 0))   # 0 앞 절반, 1 뒤 절반, 2 새 날짜
    return d


def step_need(DATA, HDIR2, OUT):
    d = load(HDIR2)
    names, H, L, C, cumC, cumV, t, G, h0, nh = (d[k] for k in ("names", "H", "L", "C", "cumC", "cumV", "t", "G", "h0", "nh"))
    have = set()
    for sub in ("uptrade", "uptrade_wide", "uptrade_side"):
        have |= set(os.path.basename(p)[:-4] for p in glob.glob(str(DATA / sub / "*.zip")))
    hd = (h0 + np.arange(nh)) // 24
    last = hour(NEW_B) // 24                                # 그 날부터는 일별 파일이 아직 없다
    need, cells = {}, 0
    for _, w in WINDOWS:
        box, q3, _v = hour_box_q3(H, L, C, cumC, cumV, t, w)
        with np.errstate(invalid="ignore"):
            m = (G >= 0) & box & (q3 >= 2)
        cells += int(m.sum())
        for i in np.flatnonzero(m.any(axis=1)):
            s = need.setdefault(names[i], set())
            for j in np.flatnonzero(m[i]):
                a = h0 + int(t[j])
                s.update(range((a - w - HIST_H) // 24, (a - 1) // 24 + 1))
    out, n, n_all = {}, 0, 0
    for c, s in sorted(need.items()):
        i = names.index(c)
        traded = set(int(x) for x in np.unique(hd[np.nan_to_num(np.diff(cumV[i])) > 0]))
        keep_all = sorted(x for x in s if x in traded and x < last)
        keep = [x for x in keep_all if day_tag(c, x) not in have]
        n_all += len(keep_all)
        if keep:
            out[c] = keep
            n += len(keep)
    (OUT / "need_side.json").write_text(json.dumps(out))
    print("박스 · Q3 ≥ 2 칸 %d, 그 창 + 앞 30일의 종목 · 날 %d, 그 가운데 받을 파일 %d (종목 %d)" % (cells, n_all, n, len(out)), flush=True)


def hour_file(job):
    """(경로, 날 번호) → (시간마다 매수 주도 금액 24, 매도 주도 금액 24). 읽지 못하면 None."""
    import zipfile
    from tick_audit_1y import read_cols
    path, day = job
    try:
        with zipfile.ZipFile(path) as zz:
            _, ts, vol, price, side = read_cols(zz.read(zz.namelist()[0]))
    except Exception:
        return None
    mn = ts // 60000 - day * 1440
    ok = (mn >= 0) & (mn < 1440)
    hh, val, bid = mn[ok] // 60, (vol * price)[ok], (side == "BID")[ok]
    return np.bincount(hh, weights=val * bid, minlength=24), np.bincount(hh, weights=val * ~bid, minlength=24)


def step_flows(DATA, OUT, subs=("uptrade", "uptrade_wide", "uptrade_side"), name="hour_flows.npz"):
    from multiprocessing import Pool
    jobs, keys, coins = [], [], {}
    for sub in subs:
        for p in sorted(glob.glob(str(DATA / sub / "*.zip"))):
            c, ymd = os.path.basename(p)[:-4].rsplit("_", 1)
            day = (dt.date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:])) - dt.date(1970, 1, 1)).days
            jobs.append((p, day))
            keys.append((coins.setdefault(c, len(coins)), day))
    n = len(jobs)
    print("읽을 파일 %d개" % n, flush=True)
    hb, hs, good = np.zeros((n, 24)), np.zeros((n, 24)), np.zeros(n, dtype=bool)
    with Pool(4) as pool:
        for k, r in enumerate(pool.imap(hour_file, jobs, chunksize=32)):
            if r is not None:
                hb[k], hs[k] = r
                good[k] = True
            if k % 10000 == 0:
                print("  %d / %d" % (k, n), flush=True)
    names = sorted(coins, key=coins.get)
    np.savez(OUT / name, coins=np.array(names), ci=np.array([k[0] for k in keys], dtype=np.int32)[good],
             day=np.array([k[1] for k in keys], dtype=np.int32)[good], hb=hb[good], hs=hs[good])
    print("끝: 읽음 %d, 못 읽음 %d" % (int(good.sum()), int((~good).sum())), flush=True)


def coin_flows(days, HB, HS, rows, h0, nh, zero_days):
    """한 종목의 (날, 시간마다 매수·매도) 줄들 → 1시간봉 칸마다 매수 주도, 매도 주도, 자료 있음. zero_days(1시간봉 거래대금이 0 인 날)는 체결 0 으로 있음."""
    hb, hs, hv = np.zeros(nh), np.zeros(nh), np.zeros(nh, dtype=bool)
    for r in rows:
        a = int(days[r]) * 24 - h0
        if 0 <= a and a + 24 <= nh:
            hb[a:a + 24], hs[a:a + 24], hv[a:a + 24] = HB[r], HS[r], True
    for dd in zero_days:
        a = int(dd) * 24 - h0
        if 0 <= a and a + 24 <= nh:
            hv[a:a + 24] = True
    return hb, hs, hv


# ---------------------------------------------------------------- 줄과 판정
def row_masks(base, box, q3, nr, med):
    """판단 칸마다의 줄(띄움 전). 받아냄 · 사들임은 순매수 비율과 그 중앙값이 있는 칸만."""
    with np.errstate(invalid="ignore"):
        big = base & box & (q3 >= 2)
        can = big & np.isfinite(nr) & np.isfinite(med)
        return {"ctrl": base & box & (q3 < 1), "mid": base & box & (q3 >= 1) & (q3 < 2), "big": big, "absorb": can & (nr <= med), "buy": can & (nr > med)}, int((big & ~can).sum())


def run_length(mask):
    """칸마다, 그 칸까지 이어진 켜진 칸의 수(그 칸이 꺼져 있으면 0)."""
    out, n = np.zeros(len(mask), dtype=np.int64), 0
    for i, v in enumerate(mask):
        n = n + 1 if v else 0
        out[i] = n
    return out


def score(e, x):
    """사건의 ±x 먼저 닿음 점수: 오름 먼저 +1, 내림 먼저 −1, 그 밖(같이 · 안 닿음) 0."""
    v = e["f"][x]
    return 1.0 if v == "up" else (-1.0 if v == "dn" else 0.0)


def first_score(ev, x):
    """사건들의 ±x 먼저 닿음 → (오름 몫, 내림 몫, 같이 몫, (오름 − 내림), 그 ±). 사건이 없으면 nan."""
    if not ev:
        return (np.nan,) * 5
    f = [e["f"][x] for e in ev]
    n = float(len(f))
    m, se = week_rate([e["day"] for e in ev], [score(e, x) for e in ev])
    return f.count("up") / n, f.count("dn") / n, f.count("same") / n, m, se


def diff_first(a, b, x):
    """두 사건 묶음의 ±x 먼저 (오름 − 내림) 차이 → (차이, ±). 한쪽이 비면 nan. ± 를 낼 수 없으면 nan 이다(0 으로 치지 않는다)."""
    if not a or not b:
        return np.nan, np.nan
    sa, sb = first_score(a, x), first_score(b, x)
    return sa[3] - sb[3], (math.sqrt(sa[4] ** 2 + sb[4] ** 2) if np.isfinite(sa[4]) and np.isfinite(sb[4]) else np.nan)


def same_coin_diff(ev, ctrl, x, days=SAME_DAYS, kmin=SAME_MIN):
    """같은 종목 견줌: 사건마다 같은 종목 ±days 일 안의 견줄 사건(kmin 개 이상)의 점수 평균과의 차이 → (짝 지은 사건 수, 차이의 평균, 7일 묶음 ±)."""
    by = {}
    for c in ctrl:
        by.setdefault(c["coin"], []).append((c["day"], score(c, x)))
    dd, vv = [], []
    for e in ev:
        near = [s for d0, s in by.get(e["coin"], ()) if abs(d0 - e["day"]) <= days]
        if len(near) >= kmin:
            dd.append(e["day"])
            vv.append(score(e, x) - sum(near) / len(near))
    if not vv:
        return 0, np.nan, np.nan
    m, se = week_rate(dd, vv)
    return len(vv), m, se


def verdict(n_year, d_front, d_back, n_new, n_new_ctrl, d_new, d_same):
    """미리 정한 통과 기준(12/12 ① E + ② C) → 판정 글. '통과' / '보류 — …'(새 날짜 사건 30 미만이라 그 조건을 보지 못함) / '탈락 — …'."""
    why = []
    if n_year < PASS_N:
        why.append("사건 %d < %d" % (n_year, PASS_N))
    for lab, dv in (("앞 절반", d_front), ("뒤 절반", d_back)):
        if not np.isfinite(dv):
            why.append("%s 낼 수 없음" % lab)
        elif dv < PASS_D - 1e-12:
            why.append("%s %+.2f%%p < 5" % (lab, 100 * dv))
    if not np.isfinite(d_same):
        why.append("같은 종목 견줌 낼 수 없음")
    elif d_same <= 0:
        why.append("같은 종목 견줌에서 부호가 다름(%+.1f%%p)" % (100 * d_same))
    seen = n_new >= NEW_N and n_new_ctrl >= NEW_N and np.isfinite(d_new)
    if seen and d_new < 0:
        why.append("새 날짜에서 뒤집힘(%+.1f%%p)" % (100 * d_new))
    if why:
        return "탈락 — " + ", ".join(why)
    return "통과" if seen else "보류 — 앞의 조건은 충족, 새 날짜 사건 30 미만"


def step_run(HDIR2, OUT, HDIR_OLD=None):
    d = load(HDIR2)
    names, H, L, C, cumC, cumV, t, day, G, P, part, h0, nh = (d[k] for k in ("names", "H", "L", "C", "cumC", "cumV", "t", "day", "G", "P", "part", "h0", "nh"))
    same_g = None
    if HDIR_OLD is not None:                               # 1년의 칸이 전과 같은지(늘린 1시간봉이 옛 칸을 바꾸지 않았는지)
        old = prepare(HDIR_OLD)
        k = int((old["day"] < hour(END) // 24).sum())       # 옛 자료의 1년 칸(그 뒤 칸은 옛 자료에서 판단 기간 밖이었다)
        same_g = bool((old["names"] == names) and (old["t"][:k] == t[:k]).all() and (old["G"][:, :k] == G[:, :k]).all()
                      and np.allclose(old["P"][:, :k], P[:, :k], equal_nan=True))
        del old
    zf = np.load(OUT / "hour_flows.npz")
    zc, zci, zday, HB, HS = [str(c) for c in zf["coins"]], zf["ci"], zf["day"], zf["hb"], zf["hs"]
    by = {}
    for r, ci in enumerate(zci):
        by.setdefault(zc[ci], []).append(r)
    hd = (h0 + np.arange(nh)) // 24
    val_h = np.nan_to_num(np.diff(cumV, axis=1))
    flows = {}
    for i, c in enumerate(names):
        if (G[i] >= 0).any():
            dsum = np.bincount(hd - hd[0], weights=val_h[i])
            zero = np.flatnonzero(dsum == 0) + hd[0]
            flows[i] = coin_flows(zday, HB, HS, by.get(c, ()), h0, nh, zero)
    print("  종목 %d, 판단 칸 %d(새 날짜 %d), 1년 칸 전과 같음: %s" % (len(flows), len(t), int((part == 2).sum()), same_g), flush=True)
    box24 = hour_box_q3(H, L, C, cumC, cumV, t, 24)[0]
    runs = {i: run_length(box24[i]) for i in flows}
    year = part < 2
    up72 = {}
    for i in flows:                                        # 거꾸로 보기에 쓰는 뒤 72시간 최대 상승(1시간봉)
        fm = rolling_ext(H[i], 72, True)
        with np.errstate(all="ignore"):
            up72[i] = fm[np.minimum(t + 71, nh - 1)] / P[i] - 1
    res = {}
    for wn, w in WINDOWS:
        box_all, q3_all, _v = hour_box_q3(H, L, C, cumC, cumV, t, w)
        fl = {i: window_flow(*flows[i], t, w) for i in flows}
        for g, gn in enumerate(GROUPS):
            rows = {k: [] for k, _ in ROWS}
            cov = {"big": 0, "nosplit": 0, "cells": 0}
            rev = {"n": 0, "at": 0, "pre": 0, "base_n": 0, "base_at": 0, "base_pre": 0}
            for i in flows:
                base = G[i] == g
                if not base.any():
                    continue
                _B, nr, _hi, med = fl[i]
                masks, nosplit = row_masks(base, box_all[i], q3_all[i], nr, med)
                cov["cells"] += int(base.sum())
                cov["big"] += int(masks["big"].sum())
                cov["nosplit"] += nosplit
                for key, m in masks.items():
                    for j in np.flatnonzero(space_events(m)):
                        o = outcome(H[i], L[i], float(P[i, j]), int(t[j]), horizons=(24, 72), minfrac=0.0, per_hour=1, ups=XS, dns=XS, firsts=XS)
                        if o[72] is None:
                            continue
                        side = "none" if not (np.isfinite(nr[j]) and np.isfinite(med[j])) else ("absorb" if nr[j] <= med[j] else "buy")
                        rows[key].append({"coin": names[i], "day": int(day[j]), "part": int(part[j]), "run": int(runs[i][j]) * 4, "side": side,
                                          "u": {(hh, x): bool(np.isfinite(o[hh][("u", x)])) for hh in (24, 72) for x in XS},
                                          "d": {(hh, x): bool(np.isfinite(o[hh][("d", x)])) for hh in (24, 72) for x in XS},
                                          "f": {x: o[72][("f", x)] for x in XS}})
                sig = masks["big"]
                cs = np.concatenate(([0], np.cumsum(sig)))
                jj = np.arange(len(t))
                pre = (cs[jj + 1] - cs[np.maximum(jj - SPACE, 0)]) > 0
                with np.errstate(invalid="ignore"):
                    yb = base & year & np.isfinite(up72[i])
                    sg = space_events(yb & (up72[i] >= SURGE - TOL))
                rev["base_n"] += int(yb.sum())
                rev["base_at"] += int((yb & sig).sum())
                rev["base_pre"] += int((yb & pre).sum())
                rev["n"] += int(sg.sum())
                rev["at"] += int((sg & sig).sum())
                rev["pre"] += int((sg & pre).sum())
            res[(g, wn)] = (rows, cov, rev)
            print("  %s · 창 %s: %s %s" % (gn, wn, {k: len(v) for k, v in rows.items()}, cov), flush=True)
    write(OUT, res, same_g, int((part == 2).sum()), t, h0)


def part_of(ev, p):
    """열(0 1년, 1 앞 절반, 2 뒤 절반, 3 새 날짜)의 사건들."""
    if p == 0:
        return [e for e in ev if e["part"] < 2]
    return [e for e in ev if e["part"] == p - 1]


def row_stats(rows, key, x):
    """한 줄의 ±x 먼저 (오름 − 내림): 열마다 견줄 것과의 차이, 사건 수, 같은 종목 견줌, 판정."""
    ds, ns, nc = [], [], []
    for p in range(4):
        a, b = part_of(rows[key], p), part_of(rows["ctrl"], p)
        ds.append(diff_first(a, b, x))
        ns.append(len(a))
        nc.append(len(b))
    same = same_coin_diff(part_of(rows[key], 0), rows["ctrl"], x)
    return ds, ns, nc, same, verdict(ns[0], ds[1][0], ds[2][0], ns[3], nc[3], ds[3][0], same[1])


def write(OUT, res, same_g, n_new_cells, t, h0):
    pct = lambda v: "%.1f%%" % (100 * v) if np.isfinite(v) else "-"
    pp = lambda v: "%+.1f" % (100 * v) if np.isfinite(v) else "-"
    pm = lambda v, s: "%s ± %s" % (pp(v), ("%.1f" % (100 * s)) if np.isfinite(s) else "-")
    fmt = lambda v: format(v, ",")
    xl = lambda x: "%d%%" % round(100 * x)
    LAB = dict(ROWS)
    last_cell = dt.datetime.fromtimestamp((h0 + int(t[-1])) * 3600, tz=dt.timezone.utc).strftime("%Y-%m-%d %H시")
    md = ["## 큰 거래 + 좁은 가격 뒤 — 창 길이 · 받아냄과 사들임 (고문 판정 12/12 ① E · ② C, 2026-12-12) [탐색]", "",
          "**살아남은 종목만 본 값이다(지금 거래되는 종목).** 정의와 통과 기준은 계산 전에 `box_vol_side_1y.py` 머리에 적었다. 수익 연구가 아니다 — 닿음과 먼저 닿음만 본다.",
          "무리 = 그 시각 앞 30일 거래대금 순위. 박스 = 창 변동폭이 그 종목 앞 30일의 30번째 백분위 이하. Q3 = 창 거래대금 ÷ 평소. 받아냄 / 사들임 = 창 순매수 비율이 그 종목 앞 30일 중앙값 이하 / 초과.",
          "4시간마다 판단, 줄마다 같은 종목 72시간 띄움, 그 뒤는 1시간봉으로만 본다(체결 파일이 없어 빠지는 사건 없음). ± 는 7일 묶음이고 낼 수 없으면 '-' 다.",
          "열: 1년(2025-11-21 ~ 2026-11-20) / 앞 절반 / 뒤 절반(2026-06-01 로 나눔) / 새 날짜(2026-11-21 ~ %s, 판단 칸 %s개). **새 날짜는 12/04 폭락 주를 낀 값이다.**" % (last_cell, fmt(n_new_cells)),
          "늘린 1시간봉에서 1년의 칸(무리 · 사는 값)이 전과 같은지: %s." % ({True: "같다", False: "**다르다**", None: "확인하지 않음"}[same_g]),
          "이 글은 #655 의 첫 결과 뒤에 다시 낸 것이다 — 문턱에 정확히 닿은 경우를 놓치던 계산을 고쳤고(아래 '고친 것'), 같은 종목 견줌(고문 판정 12/12 ② C)과 ±3 · ±5 · ±7%(사용자 12/12)를 더했다.", ""]
    # ---- 통과 기준 표
    md += ["### 통과 기준 — Q3 ≥ 2 의 세 줄 × 창 5 × 무리 3 (45줄)", "",
           "통과 = 1년 사건 100 이상, 두 절반 모두 ±10% 먼저의 (오름 − 내림)이 견줄 것(같은 무리 · 창의 박스 · Q3 < 1)보다 5%p 이상 크고, "
           "같은 종목 견줌(사건마다 같은 종목 ±45일 안의 견줄 사건 둘 이상과의 차이)에서도 같은 부호이고, 새 날짜(사건 30 이상일 때)에서 그 차이가 뒤집히지 않음. "
           "새 날짜 사건이 30 미만이면 '보류' 로 적는다.", "",
           "| 무리 | 창 | 줄 | 사건 1년 (앞 / 뒤) | (오름 − 내림) 차이 %p: 1년 | 앞 절반 | 뒤 절반 | 새 날짜 (사건 · 견줄 것 사건) | 같은 종목 견줌 (짝 지은 사건) | 판정 |", "|---|---|---|---|---|---|---|---|---|---|"]
    stats = {}
    passed, chance, new_neg, new_any, new_seen, new_flip = [], 0.0, 0, 0, 0, 0
    phi = lambda z: 0.5 * math.erfc(z / math.sqrt(2.0))      # 표준정규에서 z 보다 클 확률
    for g, gn in enumerate(GROUPS):
        for wn, _w in WINDOWS:
            rows = res[(g, wn)][0]
            for key in MAIN:
                for x in XS:
                    stats[(g, wn, key, x)] = row_stats(rows, key, x)
                ds, ns, nc, same, v = stats[(g, wn, key, 0.10)]
                if not v.startswith("탈락"):
                    passed.append((gn, wn, LAB[key], v))
                if ns[0] >= PASS_N and np.isfinite(ds[1][1]) and np.isfinite(ds[2][1]) and ds[1][1] > 0 and ds[2][1] > 0:
                    chance += phi(PASS_D / (ds[1][1] / 1.96)) * phi(PASS_D / (ds[2][1] / 1.96))
                if ns[3] > 0 and np.isfinite(ds[3][0]):
                    new_any += 1
                    new_neg += ds[3][0] < 0
                    if ns[3] >= NEW_N and nc[3] >= NEW_N:
                        new_seen += 1
                        new_flip += ds[3][0] < 0
                md.append("| %s | %s | %s | %s (%d / %d) | %s | %s | %s | %s (%d · %d) | %s (%d) | %s |" % (
                    gn, wn, LAB[key], fmt(ns[0]), ns[1], ns[2], pm(*ds[0]), pm(*ds[1]), pm(*ds[2]),
                    pm(*ds[3]) if ns[3] >= ROW_MIN and nc[3] >= ROW_MIN else pp(ds[3][0]) + " (30 미만)", ns[3], nc[3], pm(same[1], same[2]), same[0], v))
    md += ["", "통과 또는 보류인 줄: %s" % ("없음." if not passed else " / ".join("%s · %s · %s — %s" % x for x in passed)), "",
           "참고(#655 의 첫 결과를 본 뒤 더한 것, 통과 기준은 그대로): 참 차이가 0 이라고 할 때 앞 · 뒤 절반이 우연히 둘 다 5%%p 를 넘을 확률을 줄마다(사건 100 이상인 줄) 그 줄의 ± 로 어림해 더하면 %.1f줄이다"
           "(두 절반과 줄들이 서로 무관하다고 본 어림 — 줄들은 같은 사건을 나눠 가지므로 실제로는 서로 기대어 있다). "
           "새 날짜에 사건이 하나라도 있는 %d줄 가운데 차이가 0 보다 작은 줄 %d, 새 날짜 사건이 30 이상이라 조건을 볼 수 있었던 %d줄 가운데 뒤집힌 줄 %d." % (chance, new_any, new_neg, new_seen, new_flip), ""]
    # ---- 작은 목표
    md += ["### 작은 목표로도 — ±3 · ±5 · ±7% 먼저 (사용자 12/12: '늘 10% 를 먹으려는 것이 아니다'. 참고 — 통과 기준은 ±10% 그대로다)", "",
           "칸 = (오름 − 내림)의 견줄 것 대비 차이 %p: 1년 (앞 절반 / 뒤 절반 / 새 날짜) → 같은 기준을 그 크기에 대 본 결과.", "",
           "| 무리 | 창 | 줄 | ±3% | ±5% | ±7% | ±10% (위 표) |", "|---|---|---|---|---|---|---|"]
    short = lambda v: v.split(" ")[0]
    for g, gn in enumerate(GROUPS):
        for wn, _w in WINDOWS:
            for key in MAIN:
                cells = []
                for x in XS:
                    ds, ns, nc, same, v = stats[(g, wn, key, x)]
                    cells.append("%s (%s / %s / %s) → %s" % (pp(ds[0][0]), pp(ds[1][0]), pp(ds[2][0]), pp(ds[3][0]), short(v)))
                md.append("| %s | %s | %s | %s |" % (gn, wn, LAB[key], " | ".join(cells)))
    md.append("")
    for x in XS:
        ok = [(GROUPS[g], wn, LAB[key], short(stats[(g, wn, key, x)][4])) for g in range(3) for wn, _w in WINDOWS for key in MAIN if not stats[(g, wn, key, x)][4].startswith("탈락")]
        seen = [stats[(g, wn, key, x)] for g in range(3) for wn, _w in WINDOWS for key in MAIN]
        seen = [s for s in seen if s[1][3] >= NEW_N and s[2][3] >= NEW_N and np.isfinite(s[0][3][0])]
        md.append("- ±%s: 통과 %d줄, 보류 %d줄%s. 새 날짜를 볼 수 있던 %d줄 가운데 차이가 0 보다 작은 줄 %d." % (
            xl(x), sum(1 for o in ok if o[3] == "통과"), sum(1 for o in ok if o[3] == "보류"),
            (" (" + " / ".join("%s · %s · %s" % o[:3] for o in ok) + ")") if ok else "", len(seen), sum(1 for s in seen if s[0][3][0] < 0)))
    md.append("")
    # ---- 같은 사건을 나눈 것
    md += ["### 참고 — Q3 ≥ 2 의 같은 사건을 받아냄 / 사들임으로 나눈 것 (제3세션 12/12 의 지적. 1년, ±10% 먼저의 (오름 − 내림) 차이 %p)", "",
           "위의 받아냄 · 사들임 줄은 줄마다 따로 72시간을 띄워 고른 사건이라 Q3 ≥ 2 줄과 사건이 다르다. 여기서는 Q3 ≥ 2 줄의 사건을 그대로 두고 그 칸의 순매수 비율로 나눴다.", "",
           "| 무리 | 창 | Q3 ≥ 2 사건 | 받아냄: 사건 · 차이 | 사들임: 사건 · 차이 | 나눌 수 없음 |", "|---|---|---|---|---|---|"]
    for g, gn in enumerate(GROUPS):
        for wn, _w in WINDOWS:
            rows = res[(g, wn)][0]
            big, ctrl = part_of(rows["big"], 0), part_of(rows["ctrl"], 0)
            cells = []
            for sd in ("absorb", "buy"):
                ev = [e for e in big if e["side"] == sd]
                cells.append("%d · %s" % (len(ev), pm(*diff_first(ev, ctrl, 0.10)) if len(ev) >= ROW_MIN else "-"))
            md.append("| %s | %s | %s | %s | %d |" % (gn, wn, fmt(len(big)), " | ".join(cells), sum(1 for e in big if e["side"] == "none")))
    md.append("")
    # ---- 무리 · 창마다
    for g, gn in enumerate(GROUPS):
        md += ["### %s" % gn, ""]
        for wn, _w in WINDOWS:
            rows, cov, rev = res[(g, wn)]
            md += ["**창 %s** — 판단 칸 %s 가운데 박스 · Q3 ≥ 2 %s칸, 그 가운데 체결이 모자라 받아냄 / 사들임으로 나눌 수 없는 칸 %s." % (wn, fmt(cov["cells"]), fmt(cov["big"]), fmt(cov["nosplit"])), "",
                   "| 줄 | 열 | 사건 | 종목 | 상위 5종목 몫 | 72시간 오름 +3 / +5 / +7 / +10% | 72시간 내림 −3 / −5 / −7 / −10% | 24시간 오름 +3 / +5 / +7 / +10% | ±3% 먼저: 오름 / 내림 | ±5% | ±7% | ±10%: 오름 / 내림 / 같이 | 박스 지속(중앙, 시간) |",
                   "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
            for key, lab in ROWS:
                for p, pn in enumerate(PARTS):
                    ev = part_of(rows[key], p)
                    cs = {}
                    for e in ev:
                        cs[e["coin"]] = cs.get(e["coin"], 0) + 1
                    if len(ev) < ROW_MIN:
                        md.append("| %s | %s | %d건 | %d | | | | | | | | | |" % (lab, pn, len(ev), len(cs)))
                        continue
                    top5 = sum(sorted(cs.values(), reverse=True)[:5]) / float(len(ev))
                    r = lambda kind, hh: " / ".join(pct(np.mean([e[kind][(hh, x)] for e in ev])) for x in XS)
                    fs = [first_score(ev, x) for x in XS]
                    md.append("| %s | %s | %s | %d | %s | %s | %s | %s | %s | %s | %s | %s / %s / %s | %d |" % (
                        lab, pn, fmt(len(ev)), len(cs), pct(top5), r("u", 72), r("d", 72), r("u", 24),
                        "%s / %s" % (pct(fs[0][0]), pct(fs[0][1])), "%s / %s" % (pct(fs[1][0]), pct(fs[1][1])), "%s / %s" % (pct(fs[2][0]), pct(fs[2][1])),
                        pct(fs[3][0]), pct(fs[3][1]), pct(fs[3][2]), int(np.median([e["run"] for e in ev]))))
            md += ["", "견줄 것 대비 증가(%p, 1년, ± 는 7일 묶음):", "",
                   "| 줄 | 72시간 +3% | +5% | +7% | +10% | ±3% 먼저 (오름 − 내림) | ±5% | ±7% | ±10% |", "|---|---|---|---|---|---|---|---|---|"]
            ctrl = part_of(rows["ctrl"], 0)
            for key in ("mid",) + MAIN:
                ev = part_of(rows[key], 0)
                if len(ev) < ROW_MIN or len(ctrl) < ROW_MIN:
                    md.append("| %s | %d건(견줄 것 %d건) | | | | | | | |" % (LAB[key], len(ev), len(ctrl)))
                    continue
                cells = []
                for x in XS:
                    a = week_rate([e["day"] for e in ev], [e["u"][(72, x)] for e in ev])
                    b = week_rate([e["day"] for e in ctrl], [e["u"][(72, x)] for e in ctrl])
                    cells.append((a[0] - b[0], math.sqrt(a[1] ** 2 + b[1] ** 2) if np.isfinite(a[1]) and np.isfinite(b[1]) else np.nan))
                cells += [diff_first(ev, ctrl, x) for x in XS]
                md.append("| %s | %s |" % (LAB[key], " | ".join(pm(v, s) for v, s in cells)))
            md.append("")
    # ---- 거꾸로 보기
    md += ["### 참고 — 거꾸로 보기 (1년)", "",
           "급등 = 뒤 72시간 최대 상승 ≥ +20% 인 판단 칸의 첫 칸(같은 종목 72시간 띄움). 신호 = 박스 · Q3 ≥ 2.", "",
           "| 무리 | 창 | 급등 | 그 칸에 신호 | 앞 72시간 안에 신호 | 판단 칸 전체: 그 칸에 신호 | 앞 72시간 안에 신호 |", "|---|---|---|---|---|---|---|"]
    for g, gn in enumerate(GROUPS):
        for wn, _w in WINDOWS:
            rev = res[(g, wn)][2]
            n, bn = max(1, rev["n"]), max(1, rev["base_n"])
            md.append("| %s | %s | %s | %s | %s | %s | %s |" % (gn, wn, fmt(rev["n"]), pct(rev["at"] / n), pct(rev["pre"] / n), pct(rev["base_at"] / bn), pct(rev["base_pre"] / bn)))
    md.append("")
    (OUT / "box_vol_side_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:14]))


if __name__ == "__main__":
    step = sys.argv[1]
    if step == "h1x":
        step_h1x(Path(sys.argv[2]), Path(sys.argv[3]), *(sys.argv[4:5]))
    elif step == "need":
        step_need(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    elif step == "fetch":
        from box_buy_wide_1y import step_fetch
        step_fetch(Path(sys.argv[2]), Path(sys.argv[3]), need_name="need_side.json", dest_name="uptrade_side")
    elif step == "flows":
        step_flows(Path(sys.argv[2]), Path(sys.argv[3]))
    elif step == "run":
        step_run(Path(sys.argv[2]), Path(sys.argv[3]), *(Path(x) for x in sys.argv[4:5]))
