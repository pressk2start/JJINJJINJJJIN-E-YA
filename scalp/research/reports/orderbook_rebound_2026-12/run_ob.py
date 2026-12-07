# -*- coding: utf-8 -*-
"""호가 연구를 끝까지 돌린다 — 고문 판정 2026-12-05 ②·③. 받는 것은 '자르기 도구가 만든 폴더' 하나다.

    CLIPS/  index.csv (구간마다 한 줄), <종목>_<시각>.jsonl.gz (호가·체결·_meta), trades_<날짜>.jsonl.gz (그날 체결 줄 전부)

사용
    run_ob.py explore  CLIPS OUT [--from 2026-12-03 --to 2026-12-24] [--official DIR] [--perm 500] [--placebo 100]
    run_ob.py validate CLIPS OUT --candidates OUT/candidates.json [--from 2026-12-24 --to 2027-01-14] [--official DIR]
  explore  → OUT/report.md, OUT/screen_full.md, OUT/candidates.json(후보 최대 3개). validate → OUT/validate.md.
            작은 급락(고문 판정 12/06 ② 5)은 같은 이름에 _small 이 붙는다: report_small.md, candidates_small.json, validate_small.md.
  OUT/feat/ 에 구간마다 지표를 저장해 두고 다시 돌릴 때 건너뛴다. OUT 은 저장소 밖에 둔다(원자료·가공본은 올리지 않는다).

정의 [판정으로 정해진 것]
  사건·판단 시점: index.csv 의 사건 분 t0, 판단 시각 d = t0 분의 끝 + j 분 (j = 0 … 60). 지표는 ob_features.py (108개).
  진입가 P (③ Q5): 판단 시각의 호가에서 시장가 매수 100만 원의 평균 체결가. 15단으로 모자라면 그 판단 시점은 뺀다.
  답 (③ Q6), X = 2%·3%, 보유 240분, 체결은 trades_<날짜> 파일(거래소 시각이 d 보다 뒤인 것):
    +X: 목표가 = P × (1 + X) 이상인 첫 호가 가격. 그 가격보다 '높은' 체결이 찍히면 체결, 손익 = 목표가 ÷ P − 1.
    −X: P × (1 − X) 이하 첫 체결이 찍힌 줄의 best_bid_price 에 판다. 미도달: 240분째까지 마지막 체결 줄의 best_bid_price.
    보유 구간에 녹화 끊김이 있거나 그날 체결 파일이 없으면 공식 체결 파일(--official)로 답을 낸다(손절·미도달은 체결가 − 한 칸). 없으면 그 판단 시점은 뺀다.
    참고 답 둘: '닿으면 체결'(체결가 ≥ 목표가), 원래 식(다음 5분 안 첫 체결가에 진입, 비용 = 판단 시각 스프레드 + 0.10%).
  가리기 (12/05 ② 1d, ③ Q3, 12/06 ② 3): 묶음 경계는 종목마다 그 종목의 탐색 자료로 정한다 — 5분위(값의 종류가 6개 이하면 값 그대로).
    탐색 사건이 20건 미만인 종목은 뺀다. 잣대 = 닿은 것 중 '+X 먼저' 비율의, 종목마다의 맨 위 묶음을 모은 것 − 맨 아래 묶음을 모은 것.
    탐색 통과 = 같은 날(UTC) 안에서 사건끼리 답을 섞는 순열 p < 0.01, 그리고 3일씩 7토막 중 5토막 이상 같은 방향(토막은 두 묶음 모두 30행 이상일 때만 센다).
  후보 (③ Q2): 탐색 통과 가운데 '사건마다 한 번(가장 좋은 묶음에 처음 든 판단 시점) 산 손익의 사건 평균 − 수수료 0.10%' 가 큰 순서로, 같은 갈래에서는 하나만, 최대 3개.
  검증: 같은 방향, p < 0.05 ÷ 후보 수, 7토막 중 4토막 이상, 합격선 = 사건마다 한 번 산 손익의 사건 평균 > 0.10%. 그 묶음이 30건·5일에 못 미치면 불합격.
  작은 급락 (12/06 ② 5): 구간 안에서 중간가가 60초 안에 1% 이상 내린 첫 순간(종목당 120초에 한 번), 판단 시점은 그 순간 하나.
    답 ±2%·60분(주), ±1%·10분(참고). 진입가·목표가·손절, 통과 기준, 합격선은 위와 같다. 기준선·급락 구간은 그 순간 기준(30분 전 ~ 15분 전, 15분 전 ~ 그 순간).
[정함 — 판정이 비워 둔 것, 녹화 자료를 보기 전]
  순열 500번(씨앗 20261224). 값이 한쪽에 몰려 빈 묶음이 생기면 빈 묶음을 없앤다(1차 연구 정정과 같다).
  참고로 함께 낸다(통과 기준 아님): 전체 자료로 경계를 정한 가리기, 가짜 지표(사건마다 난수·행마다 난수·종목마다 상수)의 통과율, 종목별·기준선 스프레드 0.25% 이하/초과별 표.
  자료 끝 (12/06 ② 2): 보유 구간 내내 체결 파일의 _meta 줄(하트비트)이 150초 안쪽 간격으로 이어져야 녹화분으로 답을 낸다. 아니면 공식 체결 파일로, 그것도 없으면 뺀다.
표준 라이브러리 + numpy."""
import argparse
import csv
from array import array
import datetime as dt
import gzip
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ob_features as F  # noqa: E402

UTC = dt.timezone.utc
FEE, SEED = 0.0010, 20261224
MIN_COIN_EVENTS = 20          # 탐색 사건이 이보다 적은 종목은 묶음 경계를 정할 수 없어 뺀다(판정 12/06 ② 3)
# 사건 두 가지. (가) big = 급락 사건 × 판단 시점 61개, 답 ±2%·±3% 240분(둘 다 주). (나) small = 구간 안의 작은 급락(60초에 −1%) × 판단 시점 하나,
# 답 ±2%·60분(주), ±1%·10분(참고) — 고문 판정 12/06 ② 5.  xs = (이름, X, 보유 분), main = 통과·후보에 쓰는 답의 번호
KINDS = {"big": {"nj": F.J_MAX + 1, "xs": (("x2", 0.02, 240), ("x3", 0.03, 240)), "main": (0, 1), "title": "(가) 급락 사건", "sfx": ""},
         "small": {"nj": 1, "xs": (("x2", 0.02, 60), ("x1", 0.01, 10)), "main": (0,), "title": "(나) 작은 급락 (60초에 −1%)", "sfx": "_small"}}
CFG = dict(KINDS["big"], kind="big")


def use(kind):
    CFG.clear()
    CFG.update(KINDS[kind], kind=kind)
ms_of = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() * 1000)
day_of = lambda ms: dt.datetime.fromtimestamp(ms / 1000, tz=UTC).strftime("%Y-%m-%d")


# ---------------------------------------------------------------- 체결 파일과 답
class Trades:
    """trades_<날짜>.jsonl.gz 를 날마다 한 번 읽어 종목별 배열로 둔다. 끊김 구간도 같이."""

    def __init__(self, clips, official=None):
        self.clips, self.official, self.days, self.off = clips, official, {}, {}

    def day(self, name):
        if name not in self.days:
            path = os.path.join(self.clips, "trades_%s.jsonl.gz" % name)
            if not os.path.exists(path):
                self.days[name] = None
            else:
                per, metas = {}, []
                with gzip.open(path, "rt", encoding="utf-8") as fh:
                    for line in fh:
                        m = json.loads(line)
                        if "_meta" in m:
                            metas.append(m)
                            continue
                        if m.get("type") != "trade":
                            continue
                        a = per.setdefault(m["code"], (array("q"), array("q"), array("d"), array("d")))
                        a[0].append(m.get("trade_timestamp", m["timestamp"])); a[1].append(m.get("sequential_id") or 0)
                        a[2].append(m["trade_price"]); a[3].append(m.get("best_bid_price", float("nan")))
                arr = {}
                for k, (t_, q_, p_, b_) in per.items():
                    t_, q_, p_, b_ = np.array(t_, dtype=np.int64), np.array(q_, dtype=np.int64), np.array(p_), np.array(b_)
                    # 같은 체결이 두 번 온 것(재접속 때)은 처음 것만 둔다. 체결 번호는 종목마다 따로 매겨지므로 종목 안에서만 견준다
                    # (종목을 가리지 않고 견주면 번호가 우연히 같은 다른 종목의 체결이 빠진다 — 실제 표본에서 체결의 0.46%). 번호 없는 줄은 그대로 둔다.
                    keep = q_ == 0
                    keep[np.unique(q_, return_index=True)[1]] = True
                    t_, q_, p_, b_ = t_[keep], q_[keep], p_[keep], b_[keep]
                    o = np.lexsort((q_, t_))               # 거래소 시각, 같은 시각이면 체결 순번
                    arr[k] = (t_[o], p_[o], b_[o])
                pr = F.parse(metas, "")
                self.days[name] = (arr, pr[2], pr[3])
        return self.days[name]

    def window(self, market, a, b):
        """(a, b] 의 체결 (시각, 가격, 그 줄의 매수 1호가). 그 사이 날 파일이 없거나 끊김이 걸치면 None."""
        names = sorted({day_of(a + 1), day_of(b)} | {day_of(t) for t in range(a + 1, b, 86400000)})
        ts, px, bid, beats = [], [], [], []
        for nm in names:
            d = self.day(nm)
            if d is None or any(ga < b and gb > a for ga, gb in d[1]):
                return None
            beats.append(d[2])
            if market in d[0]:
                t, p, q = d[0][market]
                k1, k2 = np.searchsorted(t, a, side="right"), np.searchsorted(t, b, side="right")
                ts.append(t[k1:k2]); px.append(p[k1:k2]); bid.append(q[k1:k2])
        cat = lambda v: np.concatenate(v) if v else np.zeros(0)
        hb = np.sort(cat(beats))                          # 보유 구간 내내 하트비트가 150초 안쪽 간격으로 이어져야 한다(자료가 끝난 뒤를 '체결 없음' 으로 읽지 않게)
        hb = hb[(hb > a - F.HEARTBEAT_MS) & (hb <= b)]
        if len(hb) == 0 or hb[0] > a + F.HEARTBEAT_MS or hb[-1] <= b - F.HEARTBEAT_MS or (len(hb) > 1 and np.diff(hb).max() > F.HEARTBEAT_MS):
            return None
        return cat(ts), cat(px), cat(bid)

    def official_window(self, market, a, b):
        """공식 일별 체결 파일(<종목>_<YYYYMMDD>.zip, 열 timestamp·price·seq)에서 (a, b] 의 체결. 손절·미도달 가격은 체결가 − 한 칸으로 본다."""
        if not self.official:
            return None
        import io
        import zipfile
        ts, px = [], []
        for nm in sorted({day_of(a + 1), day_of(b)} | {day_of(t) for t in range(a + 1, b, 86400000)}):
            key = (market, nm)
            if key not in self.off:
                path = os.path.join(self.official, "%s_%s.zip" % (market, nm.replace("-", "")))
                if not os.path.exists(path):
                    self.off[key] = None
                else:
                    with zipfile.ZipFile(path) as z:
                        rows = list(csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8")))
                    v = np.array(sorted((int(r["timestamp"]), int(r.get("seq") or 0), float(r["price"])) for r in rows), dtype=float)
                    self.off[key] = (v[:, 0].astype(np.int64), v[:, 2]) if len(v) else (np.zeros(0, dtype=np.int64), np.zeros(0))
            if self.off[key] is None:
                return None
            t, p = self.off[key]
            k1, k2 = np.searchsorted(t, a, side="right"), np.searchsorted(t, b, side="right")
            ts.append(t[k1:k2]); px.append(p[k1:k2])
        p = np.concatenate(px)
        return np.concatenate(ts), p, p - F.tick_of(p)


def target_price(P, X):
    """P × (1 + X) 이상인 첫 호가 가격."""
    raw = P * (1 + X)
    tick = float(F.tick_of(raw))
    return math.ceil(raw / tick - 1e-9) * tick


def label(P, px, bid, X, touch=False):
    """진입가 P, 보유 구간의 체결(가격, 그 줄의 매수 1호가) → (답 +1/−1/0, 손익). 체결이 하나도 없으면 (−9, nan)."""
    if not math.isfinite(P) or len(px) == 0:
        return -9, float("nan")
    tp = target_price(P, X)
    up = np.flatnonzero(px >= tp if touch else px > tp)
    dn = np.flatnonzero(px <= P * (1 - X))
    iu, idn = (up[0] if len(up) else 10 ** 9), (dn[0] if len(dn) else 10 ** 9)
    if iu < idn:
        return 1, tp / P - 1
    if idn < 10 ** 9:
        return -1, bid[idn] / P - 1
    return 0, bid[-1] / P - 1


def label_first_print(px, X, cost):
    """원래 식(참고): 첫 체결가에 사고 목표가 초과 체결·손절가 이하 첫 체결가·미도달은 마지막 체결가, 비용을 뺀 손익."""
    if len(px) == 0:
        return -9, float("nan")
    P = px[0]
    up, dn = np.flatnonzero(px[1:] > P * (1 + X)), np.flatnonzero(px[1:] <= P * (1 - X))
    iu, idn = (up[0] if len(up) else 10 ** 9), (dn[0] if len(dn) else 10 ** 9)
    if iu < idn:
        return 1, X - cost
    if idn < 10 ** 9:
        return -1, px[1:][idn] / P - 1 - cost
    return 0, px[-1] / P - 1 - cost


# ---------------------------------------------------------------- 지표 + 답을 모은다
def build(clips, out, a_ms, b_ms, official=None, horizon=None, log=None):
    """index.csv 의 구간마다 지표와 답을 내 사건 × 판단 시점 배열로 돌려준다(사건 시작이 [a_ms, b_ms) 인 것). 사건 종류는 CFG["kind"].
    horizon 을 주면 보유 분을 그 값으로 줄인다(시험용)."""
    NJ, XS, kind = CFG["nj"], CFG["xs"], CFG["kind"]
    log = log or (lambda msg: print(msg, flush=True))
    os.makedirs(os.path.join(out, "feat"), exist_ok=True)
    with open(os.path.join(clips, "index.csv"), encoding="utf-8") as fh:
        idx = list(csv.DictReader(fh))
    T = Trades(clips, official)
    cols = F.NAMES + F.AUX
    EV, X, OK, WHY, LAB, seen = [], [], [], [], [], set()
    for n_, r in enumerate(idx):
        t0s = [ms_of(s.strip()) // 60000 for s in r["events_t0_utc"].split(";") if s.strip()]
        t0s = [t for t in t0s if a_ms <= t * 60000 < b_ms and (r["market"], t) not in seen]
        if not t0s:
            continue
        seen.update((r["market"], t) for t in t0s)
        cache = os.path.join(out, "feat", r["file"] + ".npz")
        z = np.load(cache, allow_pickle=True) if os.path.exists(cache) else None
        if z is not None and ("kind" not in z.files or sorted(z["t0s"].tolist()) != sorted(t0s) or z["X"].ndim != 2 or z["X"].shape[1] != len(cols)):
            z = None                                      # 다른 사건 목록이나 예전 열 구성으로 저장한 것 — 다시 계산한다
        if z is not None:
            rows_x, rows_ok, rows_why, rows_t0, rows_d, rows_k = z["X"], z["ok"], z["why"], z["t0"], z["d_ms"], z["kind"]
        else:
            with gzip.open(os.path.join(clips, r["file"]), "rt", encoding="utf-8") as fh:
                R = F.features(fh, r["market"], t0s, small=True)
            rows_x = np.array([[q[c] for c in cols] for q in R], dtype=float)
            rows_ok, rows_why = np.array([q["ok"] for q in R]), np.array([q["why"] for q in R])
            rows_t0, rows_d, rows_k = np.array([q["t0"] for q in R]), np.array([q["d_ms"] for q in R]), np.array([q["kind"] for q in R])
            np.savez(cache, X=rows_x, ok=rows_ok, why=rows_why, t0=rows_t0, d_ms=rows_d, kind=rows_k, t0s=np.array(t0s))
        ie, ie1, isp = cols.index("entry_px"), cols.index("entry_px_1s"), cols.index("spr_bp_d")
        if kind == "big":
            groups = [(t0, (rows_k == "big") & (rows_t0 == t0)) for t0 in t0s]
        else:                                             # 작은 급락은 순간마다 사건 하나(그 순간이 기간 안이고 처음 본 것)
            groups = [(int(dm) // 60000, (rows_k == "small") & (rows_d == dm)) for dm in rows_d[rows_k == "small"].tolist()
                      if a_ms <= dm < b_ms and (r["market"], "s", int(dm)) not in seen and not seen.add((r["market"], "s", int(dm)))]
        for t0, m in groups:
            x, ok, why, dms = rows_x[m], rows_ok[m].copy(), rows_why[m].astype(object), rows_d[m]
            lab = np.full((NJ, 8, 2), np.nan)              # [j, (주 x2, 주 x3, 닿으면 x2, 닿으면 x3, 원래 식 x2, 원래 식 x3, 1초 뒤 x2, 1초 뒤 x3), (답, 손익)]
            lab[:, :, 0] = -9
            for j in range(NJ):
                if not ok[j]:
                    continue
                P = x[j, ie]
                if not math.isfinite(P):
                    ok[j], why[j] = 0, "진입 불가(15단으로 100만 원이 안 됨)"
                    continue
                d, used = int(dms[j]), "녹화"
                hors = [min(h_, horizon) if horizon else h_ for _x, _v, h_ in XS]
                w = T.window(r["market"], d, d + max(hors) * 60000)
                if w is None:
                    w, used = T.official_window(r["market"], d, d + max(hors) * 60000), "공식"
                if w is None or len(w[0]) == 0:
                    ok[j], why[j] = 0, "답 없음(체결 파일 없음·끊김)" if w is None else "답 없음(보유 구간에 체결 없음)"
                    continue
                if used == "공식":
                    why[j] = "답을 공식 체결 파일로 냄"
                ts, px, bid = w
                first5 = px[ts <= d + 300000]
                for i, (_x, Xv, _h) in enumerate(XS):
                    cut = ts <= d + hors[i] * 60000
                    lab[j, i] = label(P, px[cut], bid[cut], Xv)
                    lab[j, 2 + i] = label(P, px[cut], bid[cut], Xv, touch=True)
                    lab[j, 4 + i] = label_first_print(px[cut], Xv, x[j, isp] / 1e4 + FEE) if len(first5) else (-9, float("nan"))
                    late = cut & (ts > d + 1000)          # 참고: 1초 뒤의 호가에서 사고, 그 뒤의 체결만 본다(보유 구간의 끝은 같다)
                    lab[j, 6 + i] = label(x[j, ie1], px[late], bid[late], Xv)
            EV.append((r["market"], t0)); X.append(x); OK.append(ok); WHY.append(why); LAB.append(lab)
        if n_ % 20 == 0:
            log("  구간 %d / %d, 사건 %d건" % (n_ + 1, len(idx), len(EV)))
    if not EV:
        return None
    return {"ev": EV, "X": np.array(X), "ok": np.array(OK).astype(bool), "why": np.array(WHY, dtype=object), "lab": np.array(LAB), "cols": cols}


# ---------------------------------------------------------------- 가리기
def bins_for(v):
    v = v[np.isfinite(v)]
    u = np.unique(v)
    if len(u) < 2:
        return None
    return ("cat", u) if len(u) <= 6 else ("q", np.unique(np.quantile(v, [0.2, 0.4, 0.6, 0.8])))


def assign(x, spec, fit_mask=None, used=None):
    """값 → 묶음 번호(없으면 −1). 탐색 구간(fit_mask)에서 빈 묶음은 없애고 번호를 당긴다 → (묶음, 묶음 수, 남긴 원래 묶음 번호).
    검증에서는 탐색 때 남긴 번호(used)를 그대로 준다 — 탐색에 없던 묶음에 드는 행은 뺀다."""
    kind, e = spec
    B = np.full(x.shape, -1, dtype=np.int64)
    fin = np.isfinite(x)
    if kind == "cat":
        B[fin] = np.searchsorted(e, x[fin])
        B[fin & ~np.isin(x, e)] = -1
    else:
        B[fin] = np.searchsorted(e, x[fin], side="right")
    if used is None:
        used = np.unique(B[fit_mask & (B >= 0)])
    used = np.asarray(used, dtype=np.int64)
    okb = B >= 0
    pos = np.searchsorted(used, B[okb])
    hit = (pos < len(used)) & (used[np.minimum(pos, max(len(used) - 1, 0))] == B[okb]) if len(used) else np.zeros(okb.sum(), dtype=bool)
    Bn = np.full(x.shape, -1, dtype=np.int64)
    Bn[okb] = np.where(hit, pos, -1)
    return Bn, len(used), used


def stat(B, Y, nb, mask=None):
    m = (B >= 0) & ((Y == 1) | (Y == -1))
    if mask is not None:
        m &= mask
    n = np.bincount(B[m], minlength=nb)
    s = np.bincount(B[m], weights=(Y[m] == 1).astype(float), minlength=nb)
    with np.errstate(all="ignore"):
        r = s / n
    return r[nb - 1] - r[0], r, n


class Screen:
    def __init__(self, D, start_ms, nperm=500):
        self.D, self.NE = D, len(D["ev"])
        t0 = np.array([t for _m, t in D["ev"]], dtype=np.int64) * 60000
        self.day = t0 // 86400000
        self.block = np.clip((t0 - start_ms) // (3 * 86400000), 0, 6)
        self.mk = np.array([m for m, _t in D["ev"]])
        rng = np.random.default_rng(SEED)
        self.perms = []
        groups = [np.flatnonzero(self.day == d) for d in np.unique(self.day)]
        for _ in range(nperm):
            p = np.arange(self.NE)
            for g in groups:
                if len(g) > 1:
                    p[g] = g[rng.permutation(len(g))]
            self.perms.append(p)
        self.rowmask = D["ok"]
        cnt = {m: int((self.mk == m).sum()) for m in np.unique(self.mk)}
        self.coins = sorted(m for m, c in cnt.items() if c >= MIN_COIN_EVENTS)          # 묶음 경계를 따로 정할 수 있는 종목
        self.coins_out = {m: c for m, c in cnt.items() if c < MIN_COIN_EVENTS}

    def y(self, i):
        return np.nan_to_num(np.where(self.rowmask, self.D["lab"][:, :, i, 0], -9), nan=-9).astype(np.int64)

    def g(self, i):
        return np.where(self.rowmask, self.D["lab"][:, :, i, 1], np.nan)

    def bins(self, x, per_coin=False):
        """묶음 번호와 묶음 수. per_coin 이면 경계를 종목마다 그 종목의 자료로 정하고 종목마다 맨 아래(0)·맨 위(1) 묶음만 남긴다 — 통과 기준(판정 12/06 ② 3).
        per_coin 이 아니면 전체 자료로 정한 경계(참고)."""
        x = np.round(x, 9)                                # 계산 끝자리의 흔들림이 값의 종류를 늘리지 않게 한다(값이 몇 개뿐인 지표)
        if not per_coin:
            spec = bins_for(x[self.rowmask])
            if spec is None:
                return None
            B, nb, used = assign(x, spec, self.rowmask)
            return (B, nb, spec, used) if nb >= 2 else None
        B = np.full(x.shape, -1, dtype=np.int64)
        specs = {}
        for m in self.coins:
            em = (self.mk == m)[:, None] & self.rowmask
            spec = bins_for(x[em])
            if spec is None:
                continue
            b, nb, used = assign(np.where(em, x, np.nan), spec, em)
            if nb >= 2:
                B[em & (b == 0)], B[em & (b == nb - 1)] = 0, 1
                specs[m] = {"kind": spec[0], "edges": spec[1].tolist(), "used": used.tolist(), "nb": nb}
        return (B, 2, specs, None) if specs else None

    def test(self, B, nb, Y, p_only=False):
        d0, r0, n0 = stat(B, Y, nb)
        if not np.isfinite(d0):
            return None
        null = np.array([stat(B, Y[p], nb)[0] for p in self.perms])
        p = (1 + np.sum(np.abs(null) >= abs(d0))) / (1 + len(self.perms))
        if p_only:
            return p
        same = tot = 0
        for b in range(7):
            bm = (self.block == b)[:, None] & np.ones_like(B, dtype=bool)
            d, _r, n = stat(B, Y, nb, bm)
            if np.isfinite(d) and n[0] >= 30 and n[nb - 1] >= 30:
                tot += 1
                same += int(np.sign(d) == np.sign(d0))
        return {"d": float(d0), "r": r0, "n": n0, "p": float(p), "blocks": (same, tot)}

    def once(self, B, best, G):
        """사건마다 한 번: 그 묶음에 처음 든 판단 시점의 손익 → (사건 평균, 사건 수, 날 수, 날짜별 평균)."""
        hit = (B == best) & np.isfinite(G)
        ev = np.flatnonzero(hit.any(1))
        if len(ev) == 0:
            return float("nan"), 0, 0, float("nan")
        g = G[ev, hit[ev].argmax(1)]
        days = self.day[ev]
        u, inv = np.unique(days, return_inverse=True)
        return float(g.mean()), len(ev), len(u), float((np.bincount(inv, weights=g) / np.bincount(inv)).mean())


def coin_bins(S, x, specs):
    """탐색 때 종목마다 정한 경계 그대로 묶는다(검증용) → 맨 아래 0, 맨 위 1, 나머지 −1."""
    x = np.round(x, 9)
    B = np.full(x.shape, -1, dtype=np.int64)
    for m, sp in specs.items():
        em = (S.mk == m)[:, None] & S.rowmask
        b, nb, _u = assign(np.where(em, x, np.nan), (sp["kind"], np.array(sp["edges"], dtype=float)), used=sp["used"])
        B[em & (b == 0)], B[em & (b == nb - 1)] = 0, 1
    return B


def pct(v, d=2):
    return "-" if v is None or not np.isfinite(v) else ("%+." + str(d) + "f%%") % (100 * v)


def head_tables(S, D):
    """보고서 머리(판정 12/05 ② 3): 사건 수·날 수, 종목별 사건 수, 뺀 판단 시점 수와 이유, 조건 없는 기준선(답 3종)."""
    NJ, XS = CFG["nj"], CFG["xs"]
    md = ["- 사건 %d건, %d일, 판단 시점 %d개 가운데 쓸 수 있는 것 %d개." % (S.NE, len(np.unique(S.day)), S.NE * NJ, int(D["ok"].sum())), "",
          "| 뺀 이유 | 판단 시점 |", "|---|---|"]
    why = D["why"][~D["ok"]]
    for w in sorted(set(why.tolist())):
        md.append("| %s | %d |" % (w or "(이유 없음)", int((why == w).sum())))
    note = D["why"][D["ok"]]
    md += ["", "답을 공식 체결 파일로 낸 판단 시점: %d개." % int((note == "답을 공식 체결 파일로 냄").sum()), "",
           "| 묶음 | 사건 | 판단 시점 | 답 | +X 먼저 | −X 먼저 | 미도달 | 닿은 것 중 +X 먼저 | 손익 평균(수수료 전) | '닿으면 체결' 손익 | 원래 식 손익(비용 뒤) | 1초 뒤 진입 손익(수수료 전) |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    ispr = D["cols"].index("base_spr_bp")
    with np.errstate(all="ignore"):
        ev_spr = np.nanmedian(np.where(D["ok"], D["X"][:, :, ispr], np.nan), axis=1)
    groups = [("전체", np.ones(S.NE, dtype=bool))] + [(m[4:], S.mk == m) for m in sorted(set(S.mk.tolist()))]
    groups += [("기준선 스프레드 0.25% 이하", ev_spr <= 25.0), ("기준선 스프레드 0.25% 초과", ev_spr > 25.0)]
    for name, em in groups:
        for i, (xn, _v, hor) in enumerate(XS):
            m = em[:, None] & D["ok"] & (S.y(i) != -9)
            if not m.any():
                continue
            y = S.y(i)[m]
            res = (y == 1).sum() + (y == -1).sum()
            with np.errstate(all="ignore"):
                late = float(np.nanmean(S.g(6 + i)[m])) if np.isfinite(S.g(6 + i)[m]).any() else float("nan")
            md.append("| %s | %d | %d | ±%s%% · %d분 | %.1f%% | %.1f%% | %.1f%% | %.1f%% | %s | %s | %s | %s |" % (
                name, int(em.sum()), int(m.sum()), xn[1:], hor, 100 * (y == 1).mean(), 100 * (y == -1).mean(), 100 * (y == 0).mean(), 100 * (y == 1).sum() / max(1, res),
                pct(np.nanmean(S.g(i)[m])), pct(np.nanmean(S.g(2 + i)[m])), pct(np.nanmean(S.g(4 + i)[m])), pct(late)))
    return md


def explore(args):
    for kind in args.kinds:
        use(kind)
        explore_kind(args)


def explore_kind(args):
    a, b = ms_of(args.start), ms_of(args.end)
    XS, sfx = CFG["xs"], CFG["sfx"]
    D = build(args.clips, args.out, a, b, args.official, args.horizon)
    if D is None:
        if CFG["kind"] == "big":
            sys.exit("사건이 없다 (index.csv 와 기간을 확인)")
        print("%s: 사건이 없다" % CFG["title"])
        return
    S = Screen(D, a, args.perm)
    names = F.NAMES
    rows, skipped = [], []
    for fi, nm in enumerate(names):
        x = D["X"][:, :, fi]
        bc = S.bins(x, per_coin=True)                     # 통과 기준: 종목별 경계
        bn = S.bins(x)                                    # 참고: 전체 경계
        if bc is None:
            skipped.append(nm)
            continue
        B, nb, specs, _u = bc
        for i, (xn, _v, _h) in enumerate(XS):
            t = S.test(B, nb, S.y(i))
            if t is None:
                skipped.append("%s(%s)" % (nm, xn))
                continue
            best = 1 if t["d"] > 0 else 0
            t.update({"main": i in CFG["main"], "name": nm, "x": xn, "coins": specs, "best": best, "family": F.FAMILY[nm],
                      "pass": bool(i in CFG["main"] and t["p"] < 0.01 and t["blocks"][0] >= 5), "once": S.once(B, best, S.g(i))})
            tp = S.test(bn[0], bn[1], S.y(i)) if bn is not None else None
            t["pooled"] = (tp["d"], tp["p"], tp["blocks"]) if tp else None
            rows.append(t)
    passed = sorted((r for r in rows if r["pass"]), key=lambda r: -(r["once"][0] - FEE) if np.isfinite(r["once"][0]) else 1e9)
    cands, fams = [], set()
    for r in passed:
        if r["family"] in fams or not np.isfinite(r["once"][0]) or len(cands) >= 3:
            continue
        fams.add(r["family"])
        cands.append({k: r[k] for k in ("name", "x", "coins", "best", "family")} | {"direction": "클수록 +" if r["d"] > 0 else "작을수록 +",
                     "explore": {"d": r["d"], "p": r["p"], "blocks": list(r["blocks"]), "once_mean": r["once"][0], "events": r["once"][1], "days": r["once"][2]}})
    with open(os.path.join(args.out, "candidates%s.json" % sfx), "w", encoding="utf-8") as fh:
        json.dump({"kind": CFG["kind"], "period": [args.start, args.end], "candidates": cands}, fh, ensure_ascii=False, indent=1)
    n_main = sum(1 for r in rows if r["main"])
    md = ["# 호가 연구 — 탐색, %s (%s ~ %s)" % (CFG["title"], args.start, args.end), "",
          "- 답: %s." % ", ".join("±%s%% · %d분(%s)" % (xn[1:], h, "주" if i in CFG["main"] else "참고") for i, (xn, _v, h) in enumerate(XS)),
          "- 묶음 경계는 종목마다 그 종목의 탐색 자료로 정했다(5분위, 값의 종류가 6개 이하면 값 그대로). 종목마다 맨 위 묶음끼리, 맨 아래 묶음끼리 모아 견준다.",
          "- 탐색 사건이 %d건 미만이라 뺀 종목: %s." % (MIN_COIN_EVENTS, ", ".join("%s(%d건)" % (m[4:], c) for m, c in sorted(S.coins_out.items())) or "없음"),
          "- 지표 %d개 × 주 답 %d개 가운데 검정한 것 %d개. 우연히 탐색을 통과할 기대 수는 많아야 %.1f개(순열 검정이 맞게 보정돼 있을 때 — 아래 가짜 지표 점검)." % (len(names), len(CFG["main"]), n_main, 0.01 * n_main),
          "- 검정하지 못한 것: %s." % (", ".join("`%s`" % s_ for s_ in skipped) or "없음"),
          "- 탐색 통과 %d개. 후보 %d개(같은 갈래에서 하나씩, 최대 3개) → `candidates%s.json`." % (len(passed), len(cands), sfx)]
    md += head_tables(S, D)
    md += ["", "## 탐색을 통과한 지표", "", "'사건마다 한 번' = 가장 좋은 묶음에 처음 든 판단 시점에 한 번 산 손익(스프레드 포함, 수수료 0.10% 전). 전체 경계는 참고(통과 기준 아님).", "",
           "| 지표 | 갈래 | 답 | 방향 | 맨 아래 → 맨 위 '+X 먼저' | p | 토막 | 사건마다 한 번: 사건 평균 / 날짜별 평균 | 사건 / 날 | 전체 경계(참고): 차이 (p, 토막) | 후보 |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    pick = {(c["name"], c["x"]) for c in cands}
    for r in passed:
        co = r["pooled"]
        md.append("| `%s` | %s | ±%s%% | %s | %.1f%% → %.1f%% | %.3f | %d/%d | %s / %s | %d / %d | %s | %s |" % (
            r["name"], r["family"], r["x"][1:], "클수록 +" if r["d"] > 0 else "작을수록 +", 100 * r["r"][0], 100 * r["r"][-1], r["p"], *r["blocks"],
            pct(r["once"][0]), pct(r["once"][3]), r["once"][1], r["once"][2], "%s (%.3f, %d/%d)" % (pct(co[0], 1), co[1], *co[2]) if co else "-",
            "후보" if (r["name"], r["x"]) in pick else ""))
    if not passed:
        md.append("| 없음 | | | | | | | | | | |")
    md += ["", "합격선(검증에서): 사건마다 한 번 산 손익의 사건 평균 > 수수료 0.10%.", ""]
    if args.placebo:
        md += placebo(S, args.placebo)
    with open(os.path.join(args.out, "report%s.md" % sfx), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    full = ["| 지표 | 갈래 | 답 | 종목별 경계: 맨 아래 → 맨 위 '+X 먼저' | 위 − 아래 | p | 토막 | 사건마다 한 번 | 전체 경계(참고): 차이, p | 통과 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        co = r["pooled"]
        full.append("| `%s` | %s | ±%s%% | %.1f%% → %.1f%% | %s | %.3f | %d/%d | %s | %s | %s |" % (
            r["name"], r["family"], r["x"][1:], 100 * r["r"][0], 100 * r["r"][-1], pct(r["d"], 1), r["p"], *r["blocks"], pct(r["once"][0]),
            "%s, %.3f" % (pct(co[0], 1), co[1]) if co else "-", "통과" if r["pass"] else ("" if r["main"] else "(참고 답)")))
    with open(os.path.join(args.out, "screen_full%s.md" % sfx), "w", encoding="utf-8") as fh:
        fh.write("\n".join(full) + "\n")
    print("\n".join(md))
    return {"S": S, "D": D, "rows": rows, "passed": passed, "cands": cands, "skipped": skipped}


def placebo(S, reps):
    """가짜 지표(정보 없음)가 탐색 통과 기준을 넘는 비율. 답은 ±2%."""
    rng = np.random.default_rng(SEED + 1)
    NJ = CFG["nj"]
    md = ["## 가짜 지표 점검 (답 ±2%%, 되풀이 %d번씩)" % reps, "", "정보가 없는 지표가 탐색 통과 기준을 넘는 비율. 순열 검정이 맞게 보정돼 있으면 1% 이하여야 한다.", "",
          "| 가짜 지표 | p < 0.01 | 탐색 통과 기준 |", "|---|---|---|"]
    Y = S.y(0)
    for name, make in (("사건마다 난수", lambda: np.repeat(rng.standard_normal(S.NE)[:, None], NJ, 1)), ("행마다 난수", lambda: rng.standard_normal((S.NE, NJ))),
                       ("종목마다 상수 + 행 난수", lambda: np.repeat(np.searchsorted(np.unique(S.mk), S.mk).astype(float)[:, None], NJ, 1) + rng.standard_normal((S.NE, NJ)))):
        n = p01 = ok = 0
        for _ in range(reps):
            bn = S.bins(make(), per_coin=True)
            t = S.test(bn[0], bn[1], Y) if bn else None
            if t is None:
                continue
            n += 1
            p01 += t["p"] < 0.01
            ok += t["p"] < 0.01 and t["blocks"][0] >= 5
        md.append("| %s | %.1f%% | %.1f%% |" % (name, 100 * p01 / max(1, n), 100 * ok / max(1, n)))
    return md + [""]


def validate(args):
    a, b = ms_of(args.start), ms_of(args.end)
    with open(args.candidates, encoding="utf-8") as fh:
        cj = json.load(fh)
    cands = cj["candidates"]
    use(cj.get("kind", "big"))
    XS = CFG["xs"]
    D = build(args.clips, args.out, a, b, args.official, args.horizon)
    if D is None:
        sys.exit("사건이 없다 (index.csv 와 기간을 확인)")
    S = Screen(D, a, args.perm)
    k = max(1, len(cands))
    md = ["# 호가 연구 — 검증, %s (%s ~ %s)" % (CFG["title"], args.start, args.end), "", "- 후보 %d개. p 기준 = 0.05 ÷ %d = %.4f." % (len(cands), k, 0.05 / k)]
    md += head_tables(S, D)
    md += ["", "| 후보 | 답 | 방향 | 맨 아래 → 맨 위 '+X 먼저' | p | 토막 | 사건마다 한 번: 사건 평균 | 사건 / 날 | 판정 |", "|---|---|---|---|---|---|---|---|---|"]
    for c in cands:
        i = [x for x, _v, _h in XS].index(c["x"])
        B = coin_bins(S, D["X"][:, :, F.NAMES.index(c["name"])], c["coins"])          # 탐색 때 종목마다 정한 경계 그대로
        t = S.test(B, 2, S.y(i))
        sign = 1 if c["direction"].startswith("클") else -1
        once = S.once(B, c["best"], S.g(i))
        ok = bool(t and np.sign(t["d"]) == sign and t["p"] < 0.05 / k and t["blocks"][0] >= 4 and once[1] >= 30 and once[2] >= 5 and once[0] > FEE)
        md.append("| `%s` | ±%s%% | %s | %s | %s | %s | %s | %d / %d | %s |" % (
            c["name"], c["x"][1:], c["direction"], "%.1f%% → %.1f%%" % (100 * t["r"][0], 100 * t["r"][-1]) if t else "-", "%.4f" % t["p"] if t else "-",
            "%d/%d" % t["blocks"] if t else "-", pct(once[0]), once[1], once[2], "**합격**" if ok else "불합격"))
    md += ["", "합격 = 탐색과 같은 방향, p < 0.05 ÷ 후보 수, 7토막 중 4토막 이상, 사건마다 한 번 산 손익의 사건 평균 > 0.10%, 그 묶음 30건·5일 이상."]
    with open(os.path.join(args.out, "validate%s.md" % CFG["sfx"]), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print("\n".join(md))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("explore", "validate"))
    ap.add_argument("clips")
    ap.add_argument("out")
    ap.add_argument("--from", dest="start")
    ap.add_argument("--to", dest="end")
    ap.add_argument("--official")
    ap.add_argument("--candidates")
    ap.add_argument("--perm", type=int, default=500)
    ap.add_argument("--placebo", type=int, default=100)
    ap.add_argument("--horizon", type=int, default=None, help="보유 분을 이 값으로 줄인다. 시험할 때만")
    ap.add_argument("--kinds", default="big,small", help="explore 에서 볼 사건 종류(쉼표로): big = 급락 사건, small = 작은 급락")
    a = ap.parse_args(argv)
    a.start = a.start or ("2026-12-03" if a.mode == "explore" else "2026-12-24")
    a.end = a.end or ("2026-12-24" if a.mode == "explore" else "2027-01-14")
    a.kinds = [k for k in a.kinds.split(",") if k in KINDS]
    os.makedirs(a.out, exist_ok=True)
    (explore if a.mode == "explore" else validate)(a)


if __name__ == "__main__":
    main()
