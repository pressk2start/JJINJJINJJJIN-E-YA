# -*- coding: utf-8 -*-
"""호가 지표 — 고문 판정 2026-12-05 ②. 녹화 줄(ws_recorder.py 형식)과 사건 시작 분 t0 를 받아 판단 시점마다 지표를 낸다.

지표의 뜻과 번호는 plan.md 의 목록과 같다(A 스프레드, B 잔량과 쏠림, C 호가의 움직임, D 체결과 호가, E 급락 전체). 여기서는 계산 규칙만 적는다.

시각 [정함, 녹화 자료를 보기 전]
  판단 시각 d = 판단 시점 분의 끝(밀리초). 수신 시각 recv_ts ≤ d 인 줄만 쓴다. 창 W10·W60·W300 = (d − 10초·60초·300초, d].
  기준선 = 사건 분 t0 의 끝에서 30분 전 ~ 15분 전. 급락 구간 = 사건 분의 끝에서 15분 전 ~ d.
  체결과 호가를 맞출 때(취소 추정, 되채움, 충격)는 거래소 시각(timestamp)으로 차례를 정하고, d 에서 쓸 수 있는지는 수신 시각으로 정한다.
호가 상태값 [정함]
  창 안 시간가중 평균(한 줄이 다음 줄까지 유지된 시간으로 가중). 기준선 값은 1초 간격으로 읽은 값의 중앙값.
  잔량은 원화(가격 × 수량). 16 ~ 30단과 total_* 은 가격을 알 수 없어 수량(코인)으로 둔다.
  띠 x% = 중간가에서 x% 안의 호가. 15단이 띠 끝까지 못 미치면 닿는 데까지 쓰고 cov_* 열에 덮인 시간 비율을 남긴다.
품질 [정함]
  매수 1호가 ≥ 매도 1호가이거나 15단이 안 되는 줄, 수신 − 거래소 시각이 2초를 넘는 호가 줄은 버린다.
  끊김(_meta disconnect·recv_timeout·shutdown·disk_stop·setup_failed ~ 다음 connect, 또는 heartbeat 가 150초 넘게 없음)이
  기준선 시작 ~ d 사이에 걸치면 그 판단 시점은 ok = 0 으로 두고 이유를 적는다(행은 남긴다 — 분모).
  기준선에 호가 줄이 60개보다 적으면 그 사건의 '÷ 기준선' 지표는 비운다.
표준 라이브러리 + numpy 만 쓴다. 답(손익)은 여기서 만들지 않는다.

사용 (모듈):  rows = features(lines, market, [t0_min, ...])     lines = 녹화 줄(문자열 또는 dict)의 반복
사용 (명령):  ob_features.py CLIP.jsonl.gz KRW-XXX t0_min[,t0_min...] OUT.npz"""
import gzip
import json
import math
import sys

import numpy as np

NL = 15
TICKS = ((2000000, 1000.0), (1000000, 1000.0), (500000, 500.0), (100000, 100.0), (50000, 50.0), (10000, 10.0), (5000, 5.0), (1000, 1.0), (100, 1.0),
         (10, 0.1), (1, 0.01), (0.1, 0.001), (0.01, 0.0001), (0.001, 0.00001), (0.0001, 0.000001), (0.0, 0.0000001))
GAP_START = ("disconnect", "recv_timeout", "shutdown", "disk_stop", "setup_failed")
MAX_LAG_MS, HEARTBEAT_MS, MIN_BASE = 2000, 150000, 60
J_MAX = 60
NOT_TESTED = ("D13", "D14", "E2")                      # 1차 연구 지표나 다른 지표와 사실상 같다 — 계산은 하되 검정 수에서 뺀다(plan.md)
NAMES = (["A%d" % i for i in range(1, 9)] + ["B%d" % i for i in range(1, 25)] + ["C%d" % i for i in range(1, 22)]
         + ["D%d" % i for i in range(1, 15)] + ["E%d" % i for i in range(1, 12)])
AUX = ["B16_5m", "B17_5m", "B18_5m", "cov_bid_05", "cov_ask_05", "cov_bid_1", "cov_ask_1", "E4_width"]


def tick_of(p):
    p = np.asarray(p, dtype=float)
    out = np.full(p.shape, np.nan)
    for lo, t in reversed(TICKS):
        out = np.where(p >= lo, t, out)
    return out


def _div(a, b):
    with np.errstate(all="ignore"):
        r = np.asarray(a, dtype=float) / np.asarray(b, dtype=float)
    return np.where(np.isfinite(r), r, np.nan)


def parse(lines, market):
    """녹화 줄 → (호가 dict, 체결 dict, 끊김 구간 목록). 다른 종목 줄은 버린다."""
    ob = {k: [] for k in ("rt", "xt", "bp", "bs", "ap", "as", "tb", "ta")}
    tr = {k: [] for k in ("rt", "xt", "px", "vol", "side", "seq")}
    meta, seen = [], set()
    for line in lines:
        m = json.loads(line) if isinstance(line, (str, bytes)) else line
        if "_meta" in m:
            meta.append((int(m.get("recv_ts", 0)), m["_meta"], m.get("gap_since_last_disconnect_ms")))
            continue
        if m.get("code") != market:
            continue
        if m.get("type") == "orderbook":
            u = m.get("orderbook_units") or []
            if len(u) < NL or m["recv_ts"] - m["timestamp"] > MAX_LAG_MS:
                continue
            u = u[:NL]
            if u[0]["bid_price"] >= u[0]["ask_price"]:
                continue
            ob["rt"].append(m["recv_ts"]); ob["xt"].append(m["timestamp"])
            ob["bp"].append([x["bid_price"] for x in u]); ob["bs"].append([x["bid_size"] for x in u])
            ob["ap"].append([x["ask_price"] for x in u]); ob["as"].append([x["ask_size"] for x in u])
            ob["tb"].append(m.get("total_bid_size", float("nan"))); ob["ta"].append(m.get("total_ask_size", float("nan")))
        elif m.get("type") == "trade":
            sid = m.get("sequential_id")
            if sid in seen:                               # 재접속 때 다시 오는 마지막 체결
                continue
            seen.add(sid)
            tr["rt"].append(m["recv_ts"]); tr["xt"].append(m.get("trade_timestamp", m["timestamp"]))
            tr["px"].append(m["trade_price"]); tr["vol"].append(m["trade_volume"])
            tr["side"].append(1 if m["ask_bid"] == "BID" else -1); tr["seq"].append(sid or 0)
    O = {k: np.array(v, dtype=np.int64 if k in ("rt", "xt") else float) for k, v in ob.items()}
    if len(O["rt"]) == 0:
        O.update({k: np.zeros((0, NL)) for k in ("bp", "bs", "ap", "as")})
    T = {k: np.array(v, dtype=np.int64 if k in ("rt", "xt", "seq") else float) for k, v in tr.items()}
    if len(O["rt"]):
        o = np.argsort(O["rt"], kind="stable")
        O = {k: v[o] for k, v in O.items()}
    if len(T["rt"]):
        o = np.lexsort((T["seq"], T["xt"]))               # 거래소 시각, 같은 시각이면 체결 순번
        T = {k: v[o] for k, v in T.items()}
    gaps, start, last_hb = [], None, None
    for ts, kind, gap in sorted(meta, key=lambda x: x[0]):
        if last_hb is not None and ts - last_hb > HEARTBEAT_MS and start is None:
            gaps.append((last_hb, ts))
        last_hb = ts
        if kind in GAP_START and start is None:
            start = ts
        elif kind == "connect":
            a = start if start is not None else (ts - int(gap) if gap else ts)
            if a < ts:
                gaps.append((a, ts))
            start = None
    if start is not None:
        gaps.append((start, 2 ** 62))
    return O, T, gaps


class _Series:
    """수신 시각 rt 에서 값이 바뀌는 계단 함수들. 시간가중 평균·시점값·1초 격자 읽기."""

    def __init__(self, rt):
        self.rt = rt
        self.dt = np.diff(rt).astype(float) if len(rt) > 1 else np.zeros(0)
        self.cv, self.cw, self.x = {}, {}, {}

    def add(self, name, x):
        x = np.asarray(x, dtype=float)
        fin = np.isfinite(x)
        self.x[name] = x
        self.cv[name] = np.concatenate(([0.0], np.cumsum(np.where(fin[:-1], x[:-1], 0.0) * self.dt)))
        self.cw[name] = np.concatenate(([0.0], np.cumsum(fin[:-1] * self.dt)))

    def _int(self, name, t):
        k = np.searchsorted(self.rt, t, side="right") - 1
        if k < 0:
            return 0.0, 0.0
        x = self.x[name][k]
        ext = float(t - self.rt[k])
        f = math.isfinite(x)
        return self.cv[name][k] + (x * ext if f else 0.0), self.cw[name][k] + (ext if f else 0.0)

    def twa(self, name, a, b):
        va, wa = self._int(name, a)
        vb, wb = self._int(name, b)
        return (vb - va) / (wb - wa) if wb - wa > 0 else float("nan")

    def at(self, name, t):
        k = np.searchsorted(self.rt, t, side="right") - 1
        return float(self.x[name][k]) if k >= 0 else float("nan")

    def grid(self, name, a, b, step=1000):
        ts = np.arange(a + step, b + 1, step)
        k = np.searchsorted(self.rt, ts, side="right") - 1
        return np.where(k >= 0, self.x[name][np.maximum(k, 0)], np.nan)


def _walk(px, sz, krw):
    """호가를 위에서부터 먹어 krw 원어치를 채웠을 때의 평균 체결가(줄마다). 15단으로 모자라면 nan."""
    val = px * sz
    cum = np.cumsum(val, axis=1)
    prev = cum - val
    take = np.clip(krw - prev, 0.0, val)
    qty = np.where(px > 0, take / np.where(px > 0, px, 1.0), 0.0).sum(1)
    return np.where(cum[:, -1] >= krw, krw / np.where(qty > 0, qty, np.nan), np.nan)


def _prepare(O, T):
    """줄마다의 상태값, 줄 사이 변화(OFI·취소), 체결 묶음(한 주문)."""
    rt, bp, bs, ap, as_ = O["rt"], O["bp"], O["bs"], O["ap"], O["as"]
    n = len(rt)
    S = _Series(rt)
    b1, a1 = bp[:, 0], ap[:, 0]
    mid = (a1 + b1) / 2
    bv, av = bp * bs, ap * as_
    S.add("mid", mid); S.add("b1", b1); S.add("a1", a1)
    S.add("spr", (a1 - b1) / mid * 1e4)
    S.add("sprt", (a1 - b1) / tick_of(b1))
    for k in (1, 5, 15):
        sb, sa = bv[:, :k].sum(1), av[:, :k].sum(1)
        S.add("obi%d" % k, _div(sb - sa, sb + sa))
    S.add("bv15", bv.sum(1)); S.add("av15", av.sum(1))
    S.add("bv1", bv[:, 0]); S.add("av1", av[:, 0])
    for x, tag in ((0.005, "05"), (0.01, "1")):
        inb, ina = bp >= (mid * (1 - x))[:, None], ap <= (mid * (1 + x))[:, None]
        sb, sa = (bv * inb).sum(1), (av * ina).sum(1)
        S.add("obi_b" + tag, _div(sb - sa, sb + sa))
        S.add("bvb" + tag, sb); S.add("avb" + tag, sa)
        S.add("covb" + tag, (bp[:, -1] <= mid * (1 - x)).astype(float)); S.add("cova" + tag, (ap[:, -1] >= mid * (1 + x)).astype(float))
    fb, fa = O["tb"] - bs.sum(1), O["ta"] - as_.sum(1)                    # 16 ~ 30단, 수량
    S.add("obi_far", _div(fb - fa, fb + fa))
    S.add("tb", O["tb"]); S.add("ta", O["ta"])
    S.add("micro1", _div(a1 * bs[:, 0] + b1 * as_[:, 0], bs[:, 0] + as_[:, 0]) / mid * 1e4 - 1e4)
    qb5, qa5 = bs[:, :5].sum(1), as_[:, :5].sum(1)
    pb5, pa5 = _div(bv[:, :5].sum(1), qb5), _div(av[:, :5].sum(1), qa5)
    S.add("micro5", _div(pa5 * qb5 + pb5 * qa5, qb5 + qa5) / mid * 1e4 - 1e4)
    S.add("slb", _div(bv.sum(1), (mid - bp[:, -1]) / mid * 100)); S.add("sla", _div(av.sum(1), (ap[:, -1] - mid) / mid * 100))
    for krw, tag in ((1e6, ""), (5e6, "5")):
        S.add("impb" + tag, (_walk(ap, as_, krw) - mid) / mid * 1e4); S.add("imps" + tag, (mid - _walk(bp, bs, krw)) / mid * 1e4)
    r = np.arange(n)
    ib, ia = bv.argmax(1), av.argmax(1)
    S.add("bigb", _div(bv[r, ib], bv.sum(1))); S.add("bigbd", (mid - bp[r, ib]) / mid * 1e4)
    S.add("biga", _div(av[r, ia], av.sum(1))); S.add("bigad", (ap[r, ia] - mid) / mid * 1e4)
    S.add("gapb", 1 - NL / (np.round((b1 - bp[:, -1]) / tick_of(bp[:, -1])) + 1)); S.add("gapa", 1 - NL / (np.round((ap[:, -1] - a1) / tick_of(a1)) + 1))
    # ---- 줄 사이 변화: OFI (Cont·Kukanov·Stoikov, 원화), 단마다 같은 식
    ev = {"rt": rt[1:]}
    if n > 1:
        e = (np.where(bp[1:] >= bp[:-1], bv[1:], 0.0) - np.where(bp[1:] <= bp[:-1], bv[:-1], 0.0)
             - np.where(ap[1:] <= ap[:-1], av[1:], 0.0) + np.where(ap[1:] >= ap[:-1], av[:-1], 0.0))
        ev["ofi1"], ev["ofi5"], ev["ofi15"] = e[:, 0], e[:, :5].sum(1), e.sum(1)
        ev["bup"], ev["bdn"] = (b1[1:] > b1[:-1]).astype(float), (b1[1:] < b1[:-1]).astype(float)
        ev["aup"], ev["adn"] = (a1[1:] > a1[:-1]).astype(float), (a1[1:] < a1[:-1]).astype(float)
    else:
        for k in ("ofi1", "ofi5", "ofi15", "bup", "bdn", "aup", "adn"):
            ev[k] = np.zeros(0)
    # ---- 취소 추정: 줄 사이에 가격마다 줄어든 잔량에서 그 가격의 체결량을 뺀 것(원화). 거래소 시각으로 맞춘다.
    cxb, cxa = np.zeros(max(n - 1, 0)), np.zeros(max(n - 1, 0))
    xt, tx = O["xt"], T["xt"]
    lo_i = np.searchsorted(tx, xt[:-1], side="right") if n > 1 else np.zeros(0, dtype=int)
    hi_i = np.searchsorted(tx, xt[1:], side="right") if n > 1 else np.zeros(0, dtype=int)
    for i in range(n - 1):
        sold, bought = {}, {}
        for q in range(lo_i[i], hi_i[i]):
            if T["rt"][q] > rt[i + 1]:                    # 이 줄을 받을 때 아직 못 받은 체결은 쓰지 않는다(미래 값 금지)
                continue
            d_ = sold if T["side"][q] < 0 else bought
            d_[T["px"][q]] = d_.get(T["px"][q], 0.0) + T["vol"][q]
        if np.array_equal(bp[i], bp[i + 1]) and np.array_equal(bs[i], bs[i + 1]) and np.array_equal(ap[i], ap[i + 1]) and np.array_equal(as_[i], as_[i + 1]):
            continue
        now_b, now_a = dict(zip(bp[i + 1], bs[i + 1])), dict(zip(ap[i + 1], as_[i + 1]))
        lowb, higha = bp[i + 1, -1], ap[i + 1, -1]
        c = 0.0
        for p, q in zip(bp[i], bs[i]):
            if p < lowb:                                  # 새 줄의 15단 밖으로 밀려난 가격은 세지 않는다
                continue
            c += max(0.0, q - now_b.get(p, 0.0) - sold.get(p, 0.0)) * p
        cxb[i] = c
        c = 0.0
        for p, q in zip(ap[i], as_[i]):
            if p > higha:
                continue
            c += max(0.0, q - now_a.get(p, 0.0) - bought.get(p, 0.0)) * p
        cxa[i] = c
    ev["cxb"], ev["cxa"] = cxb, cxa
    ev["cum"] = {k: np.concatenate(([0.0], np.cumsum(v))) for k, v in ev.items() if k not in ("rt", "cum")}
    # ---- 체결 묶음: 같은 거래소 시각·같은 방향으로 이어진 체결 = 한 주문
    m = len(T["rt"])
    if m:
        new = np.ones(m, dtype=bool)
        new[1:] = (T["xt"][1:] != T["xt"][:-1]) | (T["side"][1:] != T["side"][:-1])
        gid = np.cumsum(new) - 1
        ng = gid[-1] + 1
        val = T["px"] * T["vol"]
        G = {"rt": np.maximum.reduceat(T["rt"], np.flatnonzero(new)), "xt": T["xt"][new], "side": T["side"][new],
             "val": np.bincount(gid, weights=val, minlength=ng),
             "npx": _npx(T["px"], gid, ng),
             "pmin": np.minimum.reduceat(T["px"], np.flatnonzero(new)), "pmax": np.maximum.reduceat(T["px"], np.flatnonzero(new))}
    else:
        G = {k: np.zeros(0) for k in ("rt", "xt", "side", "val", "npx", "pmin", "pmax")}
    T["val"] = T["px"] * T["vol"] if m else np.zeros(0)
    return S, ev, G


def _npx(px, gid, ng):
    o = np.lexsort((px, gid))
    g, p = gid[o], px[o]
    first = np.ones(len(g), dtype=bool)
    first[1:] = (g[1:] != g[:-1]) | (p[1:] != p[:-1])
    return np.bincount(g[first], minlength=ng)


def _wsum(times, cum, a, b):
    return float(cum[np.searchsorted(times, b, side="right")] - cum[np.searchsorted(times, a, side="right")])


def _after_big_sells(S, O, G, T, a, b, d):
    """(a, b] 의 큰 매도 주문(그 구간 체결 주문 금액 상위 10%)마다: 직전 매수 1호가·잔량·스프레드·중간가, 5초·30초 뒤 되채움, 스프레드 회복 초, 5초 뒤 충격."""
    out = {"n": 0, "re5": [], "re30": [], "sec": [], "imp": []}
    in_w = (G["rt"] > a) & (G["rt"] <= b)
    if not in_w.any():
        return out
    cut = np.quantile(G["val"][in_w], 0.9)
    big = np.flatnonzero(in_w & (G["side"] < 0) & (G["val"] >= cut))
    rt, xt = O["rt"], O["xt"]
    for g in big:
        t = int(G["rt"][g])
        k0 = min(np.searchsorted(xt, G["xt"][g], side="left"), np.searchsorted(rt, t, side="right")) - 1     # 체결 직전의 호가 줄(거래소 시각, 그때까지 받은 것)
        if k0 < 0:
            continue
        p0, q0, s0, m0 = O["bp"][k0, 0], O["bs"][k0, 0], S.x["spr"][k0], S.x["mid"][k0]
        out["n"] += 1
        for h, key in ((5000, "re5"), (30000, "re30")):
            if t + h > d:
                continue
            k1, k2 = np.searchsorted(rt, t, side="right"), np.searchsorted(rt, t + h, side="right")
            ok = (O["bp"][k1:k2, 0] >= p0) & (O["bs"][k1:k2, 0] >= 0.8 * q0)
            out[key].append(float(ok.any()))
        k1, k2 = np.searchsorted(rt, t, side="right"), np.searchsorted(rt, min(t + 60000, d), side="right")
        back = np.flatnonzero(S.x["spr"][k1:k2] <= s0 + 1e-9)
        out["sec"].append((rt[k1 + back[0]] - t) / 1000.0 if len(back) else (min(t + 60000, d) - t) / 1000.0)
        if t + 5000 <= d:
            out["imp"].append((m0 - S.at("mid", t + 5000)) / m0 * 1e4)
    return out


def features(lines, market, t0_list):
    """→ 행(dict)의 목록. 사건마다 판단 시점 61개. 열: market, t0, j, d_ms, ok, why, NAMES, AUX."""
    O, T, gaps = parse(lines, market)
    S, ev, G = _prepare(O, T)
    rt = O["rt"]
    tick1 = lambda t: float(tick_of(S.at("b1", t)))
    trt, tval, tside, tpx = T["rt"], T["val"], T["side"], T["px"]
    o = np.argsort(trt, kind="stable")                    # 체결의 창 합은 수신 시각 기준
    trt_s, sell_c, buy_c = trt[o], np.concatenate(([0.0], np.cumsum(np.where(tside[o] < 0, tval[o], 0.0)))), np.concatenate(([0.0], np.cumsum(np.where(tside[o] > 0, tval[o], 0.0))))
    tpx_s, tval_s, tside_s = tpx[o], tval[o], tside[o]
    go = np.argsort(G["rt"], kind="stable")
    grt, gside, gnpx = G["rt"][go], G["side"][go], G["npx"][go]
    sw_s, sw_b = np.concatenate(([0.0], np.cumsum((gside < 0) & (gnpx >= 2)))), np.concatenate(([0.0], np.cumsum((gside > 0) & (gnpx >= 2))))
    rows = []
    for t0 in t0_list:
        ev_end = (int(t0) + 1) * 60000
        base_a, base_b, crash_a = ev_end - 1800000, ev_end - 900000, ev_end - 900000
        kb = (np.searchsorted(rt, base_a, side="right"), np.searchsorted(rt, base_b, side="right"))
        base_ok = kb[1] - kb[0] >= MIN_BASE
        med = lambda name: float(np.nanmedian(S.grid(name, base_a, base_b))) if base_ok else float("nan")
        B = {k: med(k) for k in ("spr", "bvb1", "avb1", "tb", "ta", "bv15", "av15", "slb", "sla")}
        B["l1"] = (med("bv1") + med("av1")) / 2
        B["l5"] = (med("bv15") + med("av15")) / 2 / NL          # 단 하나의 평균 잔량(원화)으로 OFI 를 나눈다
        B["rate"] = (kb[1] - kb[0]) / 900.0
        gm = S.grid("mid", base_a, base_b, 10000)
        with np.errstate(all="ignore"):
            B["vol"] = float(np.nanstd(np.diff(np.log(gm)))) if base_ok else float("nan")
        absb = []
        for w in range(15):                               # 받아냄의 기준선: 60초 창 15개의 중앙값
            a, b = base_a + w * 60000, base_a + (w + 1) * 60000
            drop = max(0.0, S.at("b1", a) - S.at("b1", b)) / S.at("mid", b) * 1e4 + tick1(b) / S.at("mid", b) * 1e4
            absb.append(_wsum(trt_s, sell_c, a, b) / drop if drop > 0 else float("nan"))
        B["abs"] = float(np.nanmedian(absb)) if base_ok and np.isfinite(absb).any() else float("nan")
        first5 = _after_big_sells(S, O, G, T, crash_a, crash_a + 300000, crash_a + 305000)
        for j in range(J_MAX + 1):
            d = ev_end + j * 60000
            why = ""
            if len(rt) == 0 or rt[0] > base_a + 60000:
                why = "기준선 앞 자료 없음"
            elif np.searchsorted(rt, d, side="right") == 0:
                why = "자료 없음"
            for ga, gb in gaps:
                if ga < d and gb > base_a:
                    why = "끊김(기준선)" if ga < base_b else "끊김"
                    break
            row = {"market": market, "t0": int(t0), "j": j, "d_ms": d, "ok": int(not why), "why": why}
            row.update({k: float("nan") for k in NAMES + AUX})
            rows.append(row)
            if why and why != "끊김":
                continue
            w10, w60, w300 = d - 10000, d - 60000, d - 300000
            f = row
            # ---- A
            f["A1"], f["A2"] = S.twa("spr", w10, d), S.twa("spr", w60, d)
            f["A3"] = S.twa("sprt", w60, d)
            f["A4"] = f["A2"] / B["spr"] if B["spr"] > 0 else float("nan")
            f["A5"] = f["A1"] / S.twa("spr", w300, d) if S.twa("spr", w300, d) > 0 else float("nan")
            g60 = S.grid("spr", w60, d)
            f["A6"] = float(np.mean(g60 <= B["spr"] + 1e-9)) if base_ok and np.isfinite(g60).all() else float("nan")
            k1, k2 = np.searchsorted(rt, crash_a, side="right"), np.searchsorted(rt, d, side="right")
            if k2 > k1:
                seg = S.x["spr"][k1:k2]
                f["A7"] = (d - rt[k1 + int(np.nanargmax(seg))]) / 1000.0
                f["A8"] = float(np.nanmax(seg)) / B["spr"] if B["spr"] > 0 else float("nan")
            # ---- B
            for i, nm in ((1, "obi1"), (2, "obi5"), (3, "obi15"), (4, "obi_b05"), (5, "obi_b1"), (6, "obi_far")):
                f["B%d" % i] = S.twa(nm, w10, d)
            f["B7"], f["B8"] = S.twa("bvb1", w10, d) / B["bvb1"] if B["bvb1"] > 0 else float("nan"), S.twa("avb1", w10, d) / B["avb1"] if B["avb1"] > 0 else float("nan")
            f["B9"], f["B10"] = S.twa("tb", w10, d) / B["tb"] if B["tb"] > 0 else float("nan"), S.twa("ta", w10, d) / B["ta"] if B["ta"] > 0 else float("nan")
            f["B11"], f["B12"] = S.twa("micro1", w10, d), S.twa("micro5", w10, d)
            f["B13"], f["B14"] = S.twa("slb", w10, d) / B["slb"] if B["slb"] > 0 else float("nan"), S.twa("sla", w10, d) / B["sla"] if B["sla"] > 0 else float("nan")
            f["B15"] = S.twa("slb", w10, d) / S.twa("sla", w10, d) if S.twa("sla", w10, d) > 0 else float("nan")
            f["B16"], f["B17"] = S.twa("impb", w10, d), S.twa("imps", w10, d)
            f["B18"] = f["B17"] - f["B16"]
            f["B16_5m"], f["B17_5m"] = S.twa("impb5", w10, d), S.twa("imps5", w10, d)
            f["B18_5m"] = f["B17_5m"] - f["B16_5m"]
            f["B19"], f["B20"], f["B21"], f["B22"] = (S.twa(nm, w10, d) for nm in ("bigb", "bigbd", "biga", "bigad"))
            f["B23"], f["B24"] = S.twa("gapb", w10, d), S.twa("gapa", w10, d)
            for tag in ("05", "1"):
                f["cov_bid_" + tag], f["cov_ask_" + tag] = S.twa("covb" + tag, w10, d), S.twa("cova" + tag, w10, d)
            # ---- C
            c = ev["cum"]
            for i, w in ((1, w10), (2, w60), (3, w300)):
                f["C%d" % i] = _wsum(ev["rt"], c["ofi1"], w, d) / B["l1"] if B["l1"] > 0 else float("nan")
            f["C4"] = _wsum(ev["rt"], c["ofi5"], w60, d) / (5 * B["l5"]) if B["l5"] > 0 else float("nan")
            f["C5"] = _wsum(ev["rt"], c["ofi15"], w60, d) / (NL * B["l5"]) if B["l5"] > 0 else float("nan")
            sell60, buy60 = _wsum(trt_s, sell_c, w60, d), _wsum(trt_s, buy_c, w60, d)
            f["C6"] = (S.at("bv15", d) - S.at("bv15", w60) + sell60) / B["bv15"] if B["bv15"] > 0 else float("nan")
            f["C7"] = (S.at("av15", d) - S.at("av15", w60) + buy60) / B["av15"] if B["av15"] > 0 else float("nan")
            f["C8"] = f["C6"] - f["C7"]
            big = _after_big_sells(S, O, G, T, w300, d, d)
            f["C9"] = float(np.mean(big["re5"])) if big["re5"] else float("nan")
            f["C10"] = float(np.mean(big["re30"])) if big["re30"] else float("nan")
            f["C11"] = float(np.median(big["sec"])) if big["sec"] else float("nan")
            bu, bd = _wsum(ev["rt"], c["bup"], w60, d), _wsum(ev["rt"], c["bdn"], w60, d)
            au, ad = _wsum(ev["rt"], c["aup"], w60, d), _wsum(ev["rt"], c["adn"], w60, d)
            f["C12"] = (bu - bd) / (bu + bd) if bu + bd > 0 else 0.0
            f["C13"] = (ad - au) / (au + ad) if au + ad > 0 else 0.0
            n60 = np.searchsorted(rt, d, side="right") - np.searchsorted(rt, w60, side="right")
            f["C14"] = (n60 / 60.0) / B["rate"] if B["rate"] > 0 else float("nan")
            md = S.at("mid", d)
            f["C15"], f["C16"] = (md / S.at("mid", w10) - 1) * 1e4, (md / S.at("mid", w60) - 1) * 1e4
            g300 = S.grid("mid", w300, d, 10000)
            with np.errstate(all="ignore"):
                v300 = float(np.nanstd(np.diff(np.log(g300))))
            f["C17"] = v300 / B["vol"] if B["vol"] > 0 else float("nan")
            if k2 > k1:
                segb = O["bp"][k1:k2, 0]
                low = float(segb.min())
                f["C18"] = (d - rt[k1 + int(np.flatnonzero(segb == low)[0])]) / 1000.0     # 저점을 처음 찍은 때 = 마지막으로 갱신한 때
                k10 = np.searchsorted(rt, d - 600000, side="right")
                zone = (O["bp"][max(k10, k1):k2, 0] <= low + 2 * float(tick_of(low))).astype(int)
                f["C19"] = float(((zone[:-1] == 1) & (zone[1:] == 0)).sum()) if len(zone) > 1 else 0.0
                f["E6"] = (md - float(np.nanmin(S.x["mid"][k1:k2]))) / md * 1e4
            f["C20"] = _wsum(ev["rt"], c["cxb"], w60, d) / B["bv15"] if B["bv15"] > 0 else float("nan")
            f["C21"] = _wsum(ev["rt"], c["cxa"], w60, d) / B["av15"] if B["av15"] > 0 else float("nan")
            # ---- D
            drop = max(0.0, S.at("b1", w60) - S.at("b1", d)) / md * 1e4 + tick1(d) / md * 1e4
            f["D1"] = (sell60 / drop) / B["abs"] if drop > 0 and B["abs"] > 0 else float("nan")
            f["D2"] = sell60 / S.twa("bvb1", w60, d) if S.twa("bvb1", w60, d) > 0 else float("nan")
            f["D3"] = buy60 / S.twa("avb1", w60, d) if S.twa("avb1", w60, d) > 0 else float("nan")
            f["D4"], f["D5"] = _wsum(grt, sw_s, w60, d), _wsum(grt, sw_b, w60, d)
            f["D6"] = f["D4"] - f["D5"]
            i_now, i_first = (float(np.median(x["imp"])) if x["imp"] else float("nan") for x in (big, first5))
            f["D7"] = i_now / i_first if i_first > 0 and math.isfinite(i_now) else float("nan")
            q1, q2 = np.searchsorted(trt_s, w60, side="right"), np.searchsorted(trt_s, d, side="right")
            if q2 > q1:
                idx = o[q1:q2]
                kpre = np.minimum(np.searchsorted(O["xt"], T["xt"][idx], side="left"), np.searchsorted(rt, trt[idx], side="right")) - 1
                good = kpre >= 0
                mpre = S.x["mid"][np.maximum(kpre, 0)]
                eff = 2 * np.abs(tpx[idx] - mpre) / mpre * 1e4
                f["D8"] = float(eff[good].mean()) if good.any() else float("nan")
                early = good & (trt[idx] <= d - 5000)
                if early.any():
                    m5 = np.array([S.at("mid", int(t) + 5000) for t in trt[idx][early]])
                    f["D9"] = float((2 * tside[idx][early] * (tpx[idx][early] - m5) / mpre[early] * 1e4).mean())
                v, s_, p_ = tval_s[q1:q2], tside_s[q1:q2], tpx_s[q1:q2]
                cut = np.quantile(v, 0.95)
                bigv = v >= cut
                f["D13"] = float(v[bigv & (s_ > 0)].sum() / v.sum()) if v.sum() > 0 else float("nan")
                f["D14"] = float(v[bigv & (s_ < 0)].sum() / v.sum()) if v.sum() > 0 else float("nan")
            f["D10"], f["D11"] = _same_price_refill(O, G, w60, d, -1), _same_price_refill(O, G, w60, d, 1)
            q1, q2 = np.searchsorted(trt_s, w300, side="right"), np.searchsorted(trt_s, d, side="right")
            qa = np.searchsorted(trt_s, crash_a, side="right")
            if q2 > qa:
                lowp = float(tpx_s[qa:q2].min())
                near = tpx_s[q1:q2] <= lowp * 1.003
                tot = tval_s[q1:q2][near].sum()
                f["D12"] = float(tval_s[q1:q2][near & (tside_s[q1:q2] > 0)].sum() / tot) if tot > 0 else float("nan")
            # ---- E
            f["E1"] = _wsum(trt_s, sell_c, crash_a, d) / B["bv15"] if B["bv15"] > 0 else float("nan")
            f["E2"] = S.at("bvb1", d) / B["bvb1"] if B["bvb1"] > 0 else float("nan")
            buy_pm = _wsum(trt_s, buy_c, w300, d) / 5.0
            cov = S.at("cova1", d)
            f["E4"] = S.at("avb1", d) / buy_pm if buy_pm > 0 else float("nan")
            f["E3"] = f["E4"] if cov >= 1 else float("nan")
            kd = np.searchsorted(rt, d, side="right") - 1
            f["E4_width"] = float(min(0.01, (O["ap"][kd, -1] - S.x["mid"][kd]) / S.x["mid"][kd])) * 100 if kd >= 0 else float("nan")
            f["E5"] = f["B7"] / f["B8"] if f["B8"] and f["B8"] > 0 else float("nan")
            f["E7"] = float(f["A4"] <= 1.2 and f["B7"] >= 0.8) if math.isfinite(f["A4"]) and math.isfinite(f["B7"]) else float("nan")
            f["E8"] = float(f["D7"] <= 0.5 and f["C18"] >= 60) if math.isfinite(f["D7"]) and math.isfinite(f["C18"]) else float("nan")
            gdep = S.grid("bvb1", crash_a, d)
            if base_ok and len(gdep) and np.isfinite(gdep).any() and B["bvb1"] > 0:
                imin = int(np.nanargmin(gdep))
                f["E9"] = float(gdep[imin]) / B["bvb1"]
                f["E10"] = (f["B7"] - f["E9"]) / (1 - f["E9"]) if f["E9"] < 1 else float("nan")
                f["E11"] = (d - (crash_a + (imin + 1) * 1000)) / 1000.0
            if not base_ok:
                for k in ("A4", "A6", "A8", "B7", "B8", "B9", "B10", "B13", "B14", "C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C14", "C17", "C20", "C21",
                          "D1", "E1", "E2", "E5", "E7", "E9", "E10", "E11"):
                    f[k] = float("nan")
            if why:                                           # 창이나 급락 구간에 끊김이 걸친 시점: 값은 지우고 행만 남긴다
                for k in NAMES + AUX:
                    f[k] = float("nan")
    return rows


def _same_price_refill(O, G, a, b, side):
    """(a, b] 에서 1호가의 일부만 먹은 주문(side −1 = 매도 주문이 매수 1호가를) 가운데, 5초 안에 같은 가격의 잔량이 다시 늘어난 비율."""
    rt, xt = O["rt"], O["xt"]
    px, sz = (O["bp"][:, 0], O["bs"][:, 0]) if side < 0 else (O["ap"][:, 0], O["as"][:, 0])
    n = hit = 0
    for g in np.flatnonzero((G["rt"] > a) & (G["rt"] <= b - 5000) & (G["side"] == side) & (G["npx"] == 1)):
        k1 = min(np.searchsorted(xt, G["xt"][g], side="left"), np.searchsorted(rt, G["rt"][g], side="right"))
        k0 = k1 - 1
        if k0 < 0 or k1 >= len(rt) or rt[k1] > b or px[k0] != G["pmin"][g] or px[k1] != px[k0]:
            continue                                      # 1호가에서 난 체결이 아니거나 그 가격이 다 팔렸다
        n += 1
        k2 = np.searchsorted(rt, min(rt[k1] + 5000, b), side="right")
        same = px[k1:k2] == px[k0]
        hit += int((same & (sz[k1:k2] > sz[k1] + 1e-12)).any())
    return hit / n if n else float("nan")


if __name__ == "__main__":
    clip, market, t0s, out = sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3].split(",")], sys.argv[4]
    with gzip.open(clip, "rt", encoding="utf-8") as fh:
        R = features(fh, market, t0s)
    cols = NAMES + AUX
    np.savez(out, cols=np.array(cols), X=np.array([[r[c] for c in cols] for r in R], dtype=float),
             t0=np.array([r["t0"] for r in R]), j=np.array([r["j"] for r in R]), ok=np.array([r["ok"] for r in R]), why=np.array([r["why"] for r in R]))
    print("%s: 행 %d, 쓸 수 있는 행 %d" % (market, len(R), sum(r["ok"] for r in R)))
