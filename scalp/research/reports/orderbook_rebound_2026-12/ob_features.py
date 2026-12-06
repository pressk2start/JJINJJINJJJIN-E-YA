# -*- coding: utf-8 -*-
"""호가 지표 — 고문 판정 2026-12-05 ②·③. 녹화 줄(ws_recorder.py 형식)과 사건 시작 분 t0 를 받아 판단 시점마다 지표를 낸다.

지표 111개의 뜻은 plan.md 의 표와 같다(이름표 FINAL: 이름, 갈래, 판정 12/05 ② 목록의 번호). 여기서는 계산 규칙만 적는다.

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
WALL_X, WALL_KRW, WALL_MIN_MS = 5.0, 3e6, 2000           # 벽(고문 판정 12/06 ①): 그쪽 15단 금액 중앙값의 5배 이상이고 300만 원 이상. 2초 이상 버틴 것만 센다
J_MAX = 60
# (이름, 갈래, 판정 12/05 ② 목록의 번호 — 없으면 12/05 초안 40개에서 온 것). 갈래는 후보를 고를 때 '같은 갈래에서 하나만' 에 쓴다.
FINAL = (
    ("spr_now", "스프레드", "A1"), ("spr_ticks", "스프레드", "A3"), ("spr_1m_rel", "스프레드", "A4"), ("spr_max_rel", "스프레드", ""),
    ("spr_since_max", "스프레드", "A7"), ("spr_normal", "스프레드", ""),
    ("obi1_now", "쏠림", "B1"), ("obi5_now", "쏠림", "B2"), ("obi15_now", "쏠림", "B3"), ("obi1_1m", "쏠림", ""), ("obi5_1m", "쏠림", ""), ("obi15_1m", "쏠림", ""),
    ("obi1_chg", "쏠림", ""), ("obi5_chg", "쏠림", ""), ("obi15_chg", "쏠림", ""), ("obi_band05", "쏠림", "B4"), ("obi_band1", "쏠림", "B5"), ("obi_far", "쏠림", "B6"),
    ("bid5_left", "매수벽", ""), ("bid15_left", "매수벽", ""), ("bid5_min", "매수벽", ""), ("bid15_min", "매수벽", ""), ("bid5_back", "매수벽", ""), ("bid15_back", "매수벽", ""),
    ("bid15_recovered", "매수벽", ""), ("bid15_since_min", "매수벽", ""), ("ask15_left", "매수벽", ""), ("bid_band1_left", "매수벽", "B7·E2"),
    ("total_bid_rel", "매수벽", "B9"), ("total_ask_rel", "매수벽", "B10"),
    ("micro1_now", "미세가격", "B11"), ("micro1_1m", "미세가격", ""), ("micro5_now", "미세가격", "B12"), ("micro1_vs_last", "미세가격", ""),
    ("upd_10s", "갱신", ""), ("upd_1m", "갱신", ""), ("upd_1m_rel", "갱신", "C14"), ("bid1_moves_1m", "갱신", ""), ("ask1_moves_1m", "갱신", ""),
    ("bid1_updown", "갱신", "C12"), ("ask1_downup", "갱신", "C13"),
    ("cxl_bid_rel", "취소·주문 흐름", ""), ("cxl_ask_rel", "취소·주문 흐름", ""), ("cxl_bid_share", "취소·주문 흐름", ""), ("cxl_ask_share", "취소·주문 흐름", ""),
    ("net_bid", "취소·주문 흐름", ""), ("net_ask", "취소·주문 흐름", ""), ("ofi_1m", "취소·주문 흐름", "C2"), ("ofi_10s", "취소·주문 흐름", "C1"),
    ("ofi_5m", "취소·주문 흐름", "C3"), ("ofi15_1m", "취소·주문 흐름", "C5"),
    ("slope_bid_rel", "호가 모양", "B13"), ("slope_ask_rel", "호가 모양", "B14"), ("slope_ratio", "호가 모양", "B15"),
    ("impact_buy", "호가 모양", "B16"), ("impact_sell", "호가 모양", "B17"), ("impact_diff", "호가 모양", "B18"),
    ("wall_bid_share", "호가 모양", "B19"), ("wall_bid_dist", "호가 모양", "B20"), ("wall_ask_share", "호가 모양", "B21"), ("wall_ask_dist", "호가 모양", "B22"),
    ("gap_bid", "호가 모양", "B23"), ("gap_ask", "호가 모양", "B24"),
    ("refill_5s", "큰 매도 뒤", "C9"), ("refill_30s", "큰 매도 뒤", "C10"), ("spr_recover_sec", "큰 매도 뒤", "C11"),
    ("mid_ret_10s", "가격", "C15"), ("mid_ret_1m", "가격", "C16"), ("mid_vol_rel", "가격", "C17"), ("sec_since_low", "가격", "C18"), ("low_tests", "가격", "C19"),
    ("absorb", "체결과 호가", "D1"), ("sell_vs_depth", "체결과 호가", "D2"), ("buy_vs_depth", "체결과 호가", "D3"),
    ("sweep_sell", "체결과 호가", "D4"), ("sweep_buy", "체결과 호가", "D5"), ("sweep_diff", "체결과 호가", "D6"), ("impact_decay", "체결과 호가", "D7"),
    ("eff_spread", "체결과 호가", "D8"), ("real_spread", "체결과 호가", "D9"), ("refill_same_bid", "체결과 호가", "D10"), ("refill_same_ask", "체결과 호가", "D11"),
    ("buy_share_near_low", "체결과 호가", "D12"),
    ("swept", "급락 전체", "E1"), ("ask_above_min", "급락 전체", "E3"), ("ask_above_cov", "급락 전체", "E4"),
    ("combo_spread_depth", "급락 전체", "E7"), ("combo_impact_low", "급락 전체", "E8"),
    # 깊은 호가와 벽의 움직임 — 사용자 지시 2026-12-06 (1호가만 보지 말고 뒤쪽 호가의 변화와 가짜 벽까지), 고문 판정 12/06 ① 의 G1 ~ G16 과 합침.
    ("deep_bid_chg_1m", "깊은 호가·벽", "G1"), ("deep_bid_chg_5m", "깊은 호가·벽", "G2"), ("deep_ask_chg_1m", "깊은 호가·벽", "G3"), ("deep_ask_chg_5m", "깊은 호가·벽", "G4"),
    ("deep_chg_diff", "깊은 호가·벽", "G5"), ("far_bid_chg", "깊은 호가·벽", "G6"), ("far_ask_chg", "깊은 호가·벽", "G7"),
    ("wall_bid_n", "깊은 호가·벽", "G8"), ("wall_ask_n", "깊은 호가·벽", "G9"), ("wall_bid_cxl_n", "깊은 호가·벽", "G10"), ("wall_ask_cxl_n", "깊은 호가·벽", "G11"),
    ("wall_bid_new_n", "깊은 호가·벽", "G12"), ("wall_ask_new_n", "깊은 호가·벽", "G13"), ("wall_bid_hit_rel", "깊은 호가·벽", "G14"),
    ("wall_bid_near", "깊은 호가·벽", "G15"), ("wall_bid_near_age", "깊은 호가·벽", "G16"),
    ("obi_deep_now", "깊은 호가·벽", ""), ("cxl_deep_bid_rel", "깊은 호가·벽", ""), ("cxl_deep_ask_rel", "깊은 호가·벽", ""),
    ("net_deep_bid", "깊은 호가·벽", ""), ("net_deep_ask", "깊은 호가·벽", ""), ("wall_bid_pulled", "깊은 호가·벽", ""), ("wall_ask_pulled", "깊은 호가·벽", ""),
)
NAMES = [x[0] for x in FINAL]
FAMILY = {x[0]: x[1] for x in FINAL}
# 지표가 아닌 열: 진입가(판정 12/05 ③ Q5 — 판단 시각 호가에서 시장가 매수 100만 원의 평균 체결가)와 그때의 호가, 기준선 스프레드, 덮임, 500만 원 충격
AUX = ["entry_px", "bid1", "ask1", "tick", "spr_bp_d", "base_spr_bp", "impact_buy_5m", "impact_sell_5m", "cov_bid_05", "cov_ask_05", "cov_bid_1", "cov_ask_1", "ask_above_width"]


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
    S.add("bv15", bv.sum(1)); S.add("av15", av.sum(1)); S.add("bv5", bv[:, :5].sum(1)); S.add("av5", av[:, :5].sum(1))
    bvd, avd = bv[:, 5:].sum(1), av[:, 5:].sum(1)                        # 6 ~ 15단
    S.add("bvd", bvd); S.add("avd", avd); S.add("obid", _div(bvd - avd, bvd + avd))
    S.add("bv1", bv[:, 0]); S.add("av1", av[:, 0])
    for x, tag in ((0.005, "05"), (0.01, "1")):
        inb, ina = bp >= (mid * (1 - x))[:, None], ap <= (mid * (1 + x))[:, None]
        sb, sa = (bv * inb).sum(1), (av * ina).sum(1)
        S.add("obi_b" + tag, _div(sb - sa, sb + sa))
        S.add("bvb" + tag, sb); S.add("avb" + tag, sa)
        S.add("covb" + tag, (bp[:, -1] <= mid * (1 - x)).astype(float)); S.add("cova" + tag, (ap[:, -1] >= mid * (1 + x)).astype(float))
    fb, fa = O["tb"] - bs.sum(1), O["ta"] - as_.sum(1)                    # 16 ~ 30단, 수량
    S.add("obi_far", _div(fb - fa, fb + fa))
    S.add("farb", fb); S.add("fara", fa)
    S.add("tb", O["tb"]); S.add("ta", O["ta"])
    S.add("micro1", _div(a1 * bs[:, 0] + b1 * as_[:, 0], bs[:, 0] + as_[:, 0]) / mid * 1e4 - 1e4)
    qb5, qa5 = bs[:, :5].sum(1), as_[:, :5].sum(1)
    pb5, pa5 = _div(bv[:, :5].sum(1), qb5), _div(av[:, :5].sum(1), qa5)
    S.add("micro5", _div(pa5 * qb5 + pb5 * qa5, qb5 + qa5) / mid * 1e4 - 1e4)
    S.add("slb", _div(bv.sum(1), (mid - bp[:, -1]) / mid * 100)); S.add("sla", _div(av.sum(1), (ap[:, -1] - mid) / mid * 100))
    for krw, tag in ((1e6, ""), (5e6, "5")):
        S.add("impb" + tag, (_walk(ap, as_, krw) - mid) / mid * 1e4); S.add("imps" + tag, (mid - _walk(bp, bs, krw)) / mid * 1e4)
    S.add("entry", _walk(ap, as_, 1e6))
    r = np.arange(n)
    ib, ia = bv.argmax(1), av.argmax(1)
    S.add("bigb", _div(bv[r, ib], bv.sum(1))); S.add("bigbd", (mid - bp[r, ib]) / mid * 1e4)
    S.add("biga", _div(av[r, ia], av.sum(1))); S.add("bigad", (ap[r, ia] - mid) / mid * 1e4)
    # 벽: 그쪽 15단 금액의 중앙값 5배 이상이고 300만 원 이상인 단. 가장 컸을 때의 절반 아래로 줄면 끝난다(장부는 아래 줄 사이 변화에서).
    wmask = {"b": (bv >= WALL_X * np.median(bv, axis=1)[:, None]) & (bv >= WALL_KRW), "a": (av >= WALL_X * np.median(av, axis=1)[:, None]) & (av >= WALL_KRW)}
    S.add("wnb", wmask["b"][:, 3:].sum(1).astype(float)); S.add("wna", wmask["a"][:, 3:].sum(1).astype(float))        # 4 ~ 15단의 벽 수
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
    # ---- 취소·추가 추정(1 ~ 5단, 원화): 줄 사이에 가격마다 줄어든 잔량에서 그 가격의 체결량을 뺀 것 = 취소, 늘어난 잔량 = 추가.
    #      체결은 거래소 시각으로 맞추되, 그 줄을 받을 때까지 받은 체결만 쓴다(미래 값 금지). 15단 밖에서 들어오거나 밀려난 가격은 세지 않는다.
    m_ = max(n - 1, 0)
    cxb, cxa, adb, ada = np.zeros(m_), np.zeros(m_), np.zeros(m_), np.zeros(m_)
    deep = {k: np.zeros(m_) for k in ("cxdb", "cxda", "addb", "adda", "wcxb", "wcxa", "whitb", "whita", "wnewb", "wnewa", "wendcxb", "wendcxa")}
    # 6 ~ 15단의 취소·추가 / 벽에서 취소된 금액·체결된 금액 / 새로 생긴 벽 수 / 취소로 사라진 벽 수
    act = {"b": {}, "a": {}}                              # 살아 있는 벽 장부: 가격 → [생긴 시각, 가장 컸을 때 금액, 체결 금액, 취소 금액, '새 벽' 으로 셌는가]
    near_start = np.full(n, np.nan)                       # 1 ~ 3단에 살아 있는 매수벽이 생긴 시각(없으면 nan)

    def book_walls(i, sfx, P, V, slot):
        """줄 i 의 호가로 벽 장부를 고친다. slot = 사건을 적을 칸(줄 사이 번호), 첫 줄은 None."""
        book, now_v, t = act[sfx], dict(zip(P, V)), rt[i]
        far = (lambda p: p < P[-1]) if sfx == "b" else (lambda p: p > P[-1])
        for p in list(book):
            w = book[p]
            if far(p):                                    # 15단 밖으로 밀려 보이지 않게 됨 — 세지 않고 내려놓는다
                del book[p]
                continue
            v = now_v.get(p, 0.0)
            w[1] = max(w[1], v)
            if not w[4] and t - w[0] >= WALL_MIN_MS and slot is not None:
                deep["wnew" + sfx][slot] += 1
                w[4] = True
            if v < w[1] / 2:                              # 끝: 2초 이상 버텼고 줄어든 것이 체결보다 취소가 많으면 '취소로 사라진 벽'
                if t - w[0] >= WALL_MIN_MS and w[3] > w[2] and slot is not None:
                    deep["wendcx" + sfx][slot] += 1
                del book[p]
        for j in np.flatnonzero(wmask[sfx][i]):
            if P[j] not in book:
                book[P[j]] = [t, V[j], 0.0, 0.0, False]
        if sfx == "b":
            st = [book[p][0] for p in P[:3] if p in book]
            near_start[i] = min(st) if st else np.nan

    if n:
        book_walls(0, "b", bp[0], bv[0], None); book_walls(0, "a", ap[0], av[0], None)
    xt, tx = O["xt"], T["xt"]
    lo_i = np.searchsorted(tx, xt[:-1], side="right") if n > 1 else np.zeros(0, dtype=int)
    hi_i = np.searchsorted(tx, xt[1:], side="right") if n > 1 else np.zeros(0, dtype=int)
    for i in range(n - 1):
        same = lo_i[i] == hi_i[i] and np.array_equal(bs[i], bs[i + 1]) and np.array_equal(as_[i], as_[i + 1]) and np.array_equal(bp[i], bp[i + 1]) and np.array_equal(ap[i], ap[i + 1])
        if not same:
            sold, bought = {}, {}
            for q in range(lo_i[i], hi_i[i]):
                if T["rt"][q] > rt[i + 1]:
                    continue
                d_ = sold if T["side"][q] < 0 else bought
                d_[T["px"][q]] = d_.get(T["px"][q], 0.0) + T["vol"][q]
            for side_ in (0, 1):
                P0, Q0, P1, Q1, done = (bp[i], bs[i], bp[i + 1], bs[i + 1], sold) if side_ == 0 else (ap[i], as_[i], ap[i + 1], as_[i + 1], bought)
                now, was = dict(zip(P1, Q1)), dict(zip(P0, Q0))
                out1 = (lambda p: p < P1[-1]) if side_ == 0 else (lambda p: p > P1[-1])
                out0 = (lambda p: p < P0[-1]) if side_ == 0 else (lambda p: p > P0[-1])
                c = sum(max(0.0, q - now.get(p, 0.0) - done.get(p, 0.0)) * p for p, q in zip(P0[:5], Q0[:5]) if not out1(p))
                a = sum(max(0.0, q - was.get(p, 0.0)) * p for p, q in zip(P1[:5], Q1[:5]) if not out0(p))
                sfx = "b" if side_ == 0 else "a"
                deep["cxd" + sfx][i] = sum(max(0.0, q - now.get(p, 0.0) - done.get(p, 0.0)) * p for p, q in zip(P0[5:], Q0[5:]) if not out1(p))
                deep["add" + sfx][i] = sum(max(0.0, q - was.get(p, 0.0)) * p for p, q in zip(P1[5:], Q1[5:]) if not out0(p))
                for pw, w in act[sfx].items():            # 살아 있는 벽마다: 줄어든 양 가운데 체결분과 취소분
                    if out1(pw) or pw not in was:
                        continue
                    qw = was[pw]
                    hit_ = min(done.get(pw, 0.0), qw)
                    cx_ = max(0.0, qw - now.get(pw, 0.0) - hit_)
                    w[2] += hit_ * pw
                    w[3] += cx_ * pw
                    deep["whit" + sfx][i] += hit_ * pw
                    deep["wcx" + sfx][i] += cx_ * pw
                if side_ == 0:
                    cxb[i], adb[i] = c, a
                else:
                    cxa[i], ada[i] = c, a
        book_walls(i + 1, "b", bp[i + 1], bv[i + 1], i); book_walls(i + 1, "a", ap[i + 1], av[i + 1], i)
    S.near_start = near_start
    ev["cxb"], ev["cxa"], ev["adb"], ev["ada"] = cxb, cxa, adb, ada
    ev.update(deep)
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


SMALL_DROP, SMALL_WIN_MS, SMALL_GAP_MS = 0.01, 60000, 120000


def small_drops(rt, mid):
    """작은 급락(고문 판정 12/06 ① 2): 중간가가 최근 60초 최고보다 1% 이상 내린 첫 순간들(수신 시각 ms). 같은 종목은 120초에 한 번.
    그 순간까지 받은 호가만 본다."""
    out, dq, was, last = [], [], False, -10 ** 18          # dq = (시각, 중간가)의 내림차순 창(최근 60초의 최고를 맨 앞에)
    head = 0
    for t, m in zip(rt.tolist(), mid.tolist()):
        while len(dq) > head and dq[-1][1] <= m:
            dq.pop()
        dq.append((t, m))
        while dq[head][0] <= t - SMALL_WIN_MS:
            head += 1
        if head > 4096:
            dq, head = dq[head:], 0
        hit = m <= dq[head][1] * (1 - SMALL_DROP)
        if hit and not was and t - last >= SMALL_GAP_MS:
            out.append(int(t))
            last = t
        was = hit
    return out


def features(lines, market, t0_list, small=False):
    """→ 행(dict)의 목록. 급락 사건(kind = "big")마다 판단 시점 61개. small 이면 구간 안의 작은 급락(kind = "small")마다 판단 시점 하나를 더한다
    (판단 시각 = 그 순간, 기준선·급락 구간도 그 순간 기준). 열: market, kind, t0, j, d_ms, ok, why, NAMES, AUX."""
    O, T, gaps = parse(lines, market)
    nan = float("nan")
    if len(O["rt"]) == 0:                                 # 호가 줄이 하나도 없는 구간(녹화가 없던 시간): 행만 남긴다
        return [dict({"market": market, "kind": "big", "t0": int(t0), "j": j, "d_ms": (int(t0) + 1 + j) * 60000, "ok": 0, "why": "자료 없음"}, **{k: nan for k in NAMES + AUX})
                for t0 in t0_list for j in range(J_MAX + 1)]
    S, ev, G = _prepare(O, T)
    rt = O["rt"]
    ratio = lambda a, b: a / b if b and b > 0 and math.isfinite(a) and math.isfinite(b) else nan
    tick_at = lambda t: float(tick_of(S.at("b1", t)))
    trt, tval, tside, tpx = T["rt"], T["val"], T["side"], T["px"]
    o = np.argsort(trt, kind="stable")                    # 체결의 창 합은 수신 시각 기준
    trt_s, tpx_s, tval_s, tside_s = trt[o], tpx[o], tval[o], tside[o]
    sell_c = np.concatenate(([0.0], np.cumsum(np.where(tside_s < 0, tval_s, 0.0))))
    buy_c = np.concatenate(([0.0], np.cumsum(np.where(tside_s > 0, tval_s, 0.0))))
    go = np.argsort(G["rt"], kind="stable")
    grt, gside, gnpx = G["rt"][go], G["side"][go], G["npx"][go]
    sw_s = np.concatenate(([0.0], np.cumsum((gside < 0) & (gnpx >= 2))))
    sw_b = np.concatenate(([0.0], np.cumsum((gside > 0) & (gnpx >= 2))))
    c = ev["cum"]
    evsum = lambda key, a, b: _wsum(ev["rt"], c[key], a, b)
    rows = []
    plan = [("big", int(t0), (int(t0) + 1) * 60000, range(J_MAX + 1)) for t0 in t0_list]
    if small:
        plan += [("small", m // 60000, m, (0,)) for m in small_drops(rt, S.x["mid"])]
    for kind, t0, ev_end, js in plan:
        base_a, base_b, crash_a = ev_end - 1800000, ev_end - 900000, ev_end - 900000
        kb = (np.searchsorted(rt, base_a, side="right"), np.searchsorted(rt, base_b, side="right"))
        base_ok = kb[1] - kb[0] >= MIN_BASE
        med = lambda name: float(np.nanmedian(S.grid(name, base_a, base_b))) if base_ok else nan
        B = {k: med(k) for k in ("spr", "bvb1", "tb", "ta", "bv15", "av15", "bv5", "av5", "bvd", "avd", "slb", "sla")}
        B["l1"] = (med("bv1") + med("av1")) / 2             # 1단 평균 잔량(원화) — OFI 를 나눈다
        B["l15"] = (med("bv15") + med("av15")) / 2
        B["rate"] = (kb[1] - kb[0]) / 900.0 if base_ok else nan
        B["cxb"], B["cxa"], B["cxdb"], B["cxda"] = (evsum(k, base_a, base_b) / 15.0 if base_ok else nan for k in ("cxb", "cxa", "cxdb", "cxda"))   # 분당 평균 취소
        gm = S.grid("mid", base_a, base_b, 10000)
        with np.errstate(all="ignore"):
            B["vol"] = float(np.nanstd(np.diff(np.log(gm)))) if base_ok else nan
        absb = []
        for w in range(15):                               # 받아냄의 기준선: 60초 창 15개의 중앙값
            a, b = base_a + w * 60000, base_a + (w + 1) * 60000
            drop = max(0.0, S.at("b1", a) - S.at("b1", b)) / S.at("mid", b) * 1e4 + tick_at(b) / S.at("mid", b) * 1e4
            absb.append(_wsum(trt_s, sell_c, a, b) / drop if drop > 0 else nan)
        B["abs"] = float(np.nanmedian(absb)) if base_ok and np.isfinite(absb).any() else nan
        first5 = _after_big_sells(S, O, G, T, crash_a, crash_a + 300000, crash_a + 305000)
        for j in js:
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
            f = {"market": market, "kind": kind, "t0": int(t0), "j": j, "d_ms": d, "ok": int(not why), "why": why}
            f.update({k: nan for k in NAMES + AUX})
            rows.append(f)
            if why:
                continue
            w10, w60, w300 = d - 10000, d - 60000, d - 300000
            twa = lambda name, a=w10: S.twa(name, a, d)
            md = S.at("mid", d)
            kd = np.searchsorted(rt, d, side="right") - 1
            k1, k2 = np.searchsorted(rt, crash_a, side="right"), kd + 1
            # ---- 진입가와 그때의 호가 (지표 아님)
            f["entry_px"], f["bid1"], f["ask1"] = float(S.x["entry"][kd]), float(O["bp"][kd, 0]), float(O["ap"][kd, 0])
            f["tick"], f["spr_bp_d"], f["base_spr_bp"] = tick_at(d), float(S.x["spr"][kd]), B["spr"]
            # ---- 스프레드
            f["spr_now"], f["spr_ticks"] = twa("spr"), twa("sprt", w60)
            f["spr_1m_rel"] = ratio(twa("spr", w60), B["spr"])
            f["spr_normal"] = float(f["spr_1m_rel"] <= 1.5) if math.isfinite(f["spr_1m_rel"]) else nan
            if k2 > k1:
                seg = S.x["spr"][k1:k2]
                f["spr_since_max"] = (d - rt[k1 + int(np.nanargmax(seg))]) / 1000.0
                f["spr_max_rel"] = ratio(float(np.nanmax(seg)), B["spr"])
            # ---- 쏠림
            for n_ in (1, 5, 15):
                f["obi%d_now" % n_], f["obi%d_1m" % n_] = twa("obi%d" % n_), twa("obi%d" % n_, w60)
                f["obi%d_chg" % n_] = f["obi%d_1m" % n_] - S.twa("obi%d" % n_, d - 360000, w60)
            f["obi_band05"], f["obi_band1"], f["obi_far"] = twa("obi_b05"), twa("obi_b1"), twa("obi_far")
            # ---- 매수벽
            for n_, key in ((5, "bv5"), (15, "bv15")):
                f["bid%d_left" % n_] = ratio(twa(key), B[key])
                g_ = S.grid(key, crash_a, d)
                if base_ok and len(g_) and np.isfinite(g_).any() and B[key] > 0:
                    im = int(np.nanargmin(g_))
                    lo_ = float(g_[im]) / B[key]
                    f["bid%d_min" % n_] = lo_
                    f["bid%d_back" % n_] = (f["bid%d_left" % n_] - lo_) / (1 - lo_) if lo_ < 1 else nan
                    if n_ == 15:
                        f["bid15_since_min"] = (d - (crash_a + (im + 1) * 1000)) / 1000.0
                        f["bid15_recovered"] = float(np.nanmax(g_[im:]) >= 0.5 * B[key])
            f["ask15_left"], f["bid_band1_left"] = ratio(twa("av15"), B["av15"]), ratio(twa("bvb1"), B["bvb1"])
            f["total_bid_rel"], f["total_ask_rel"] = ratio(twa("tb"), B["tb"]), ratio(twa("ta"), B["ta"])
            # ---- 미세가격
            f["micro1_now"], f["micro1_1m"], f["micro5_now"] = twa("micro1"), twa("micro1", w60), twa("micro5")
            qd = np.searchsorted(trt_s, d, side="right")
            if qd > 0:
                f["micro1_vs_last"] = float(S.x["micro1"][kd]) - (tpx_s[qd - 1] / md - 1) * 1e4
            # ---- 갱신
            n10, n60 = (kd + 1 - np.searchsorted(rt, w, side="right") for w in (w10, w60))
            f["upd_10s"], f["upd_1m"] = n10 / 10.0, n60 / 60.0
            f["upd_1m_rel"] = ratio(f["upd_1m"], B["rate"])
            bu, bd, au, ad = (evsum(k, w60, d) for k in ("bup", "bdn", "aup", "adn"))
            f["bid1_moves_1m"], f["ask1_moves_1m"] = bu + bd, au + ad
            f["bid1_updown"] = (bu - bd) / (bu + bd) if bu + bd > 0 else 0.0
            f["ask1_downup"] = (ad - au) / (au + ad) if au + ad > 0 else 0.0
            # ---- 취소·주문 흐름
            sell60, buy60 = _wsum(trt_s, sell_c, w60, d), _wsum(trt_s, buy_c, w60, d)
            cb, ca, ab_, aa = (evsum(k, w60, d) for k in ("cxb", "cxa", "adb", "ada"))
            f["cxl_bid_rel"], f["cxl_ask_rel"] = ratio(cb, B["cxb"]), ratio(ca, B["cxa"])
            f["cxl_bid_share"] = cb / (cb + sell60) if cb + sell60 > 0 else nan
            f["cxl_ask_share"] = ca / (ca + buy60) if ca + buy60 > 0 else nan
            f["net_bid"] = (ab_ - cb) / B["bv5"] if base_ok and B["bv5"] > 0 else nan
            f["net_ask"] = (aa - ca) / B["av5"] if base_ok and B["av5"] > 0 else nan
            f["ofi_10s"], f["ofi_1m"], f["ofi_5m"] = ((evsum("ofi1", w, d) / B["l1"] if base_ok and B["l1"] > 0 else nan) for w in (w10, w60, w300))
            f["ofi15_1m"] = evsum("ofi15", w60, d) / B["l15"] if base_ok and B["l15"] > 0 else nan
            # ---- 호가 모양
            f["slope_bid_rel"], f["slope_ask_rel"] = ratio(twa("slb"), B["slb"]), ratio(twa("sla"), B["sla"])
            f["slope_ratio"] = ratio(twa("slb"), twa("sla"))
            f["impact_buy"], f["impact_sell"] = twa("impb"), twa("imps")
            f["impact_diff"] = f["impact_sell"] - f["impact_buy"]
            f["impact_buy_5m"], f["impact_sell_5m"] = twa("impb5"), twa("imps5")
            f["wall_bid_share"], f["wall_bid_dist"], f["wall_ask_share"], f["wall_ask_dist"] = (twa(k) for k in ("bigb", "bigbd", "biga", "bigad"))
            f["gap_bid"], f["gap_ask"] = twa("gapb"), twa("gapa")
            for tag in ("05", "1"):
                f["cov_bid_" + tag], f["cov_ask_" + tag] = twa("covb" + tag), twa("cova" + tag)
            # ---- 큰 매도 뒤
            big = _after_big_sells(S, O, G, T, w300, d, d)
            f["refill_5s"] = float(np.mean(big["re5"])) if big["re5"] else nan
            f["refill_30s"] = float(np.mean(big["re30"])) if big["re30"] else nan
            f["spr_recover_sec"] = float(np.median(big["sec"])) if big["sec"] else nan
            # ---- 가격
            f["mid_ret_10s"], f["mid_ret_1m"] = (md / S.at("mid", w10) - 1) * 1e4, (md / S.at("mid", w60) - 1) * 1e4
            g300 = S.grid("mid", w300, d, 10000)
            with np.errstate(all="ignore"):
                f["mid_vol_rel"] = ratio(float(np.nanstd(np.diff(np.log(g300)))), B["vol"])
            if k2 > k1:
                segb = O["bp"][k1:k2, 0]
                low = float(segb.min())
                f["sec_since_low"] = (d - rt[k1 + int(np.flatnonzero(segb == low)[0])]) / 1000.0     # 저점을 처음 찍은 때 = 마지막으로 갱신한 때
                k10 = np.searchsorted(rt, d - 600000, side="right")
                zone = (O["bp"][max(k10, k1):k2, 0] <= low + 2 * float(tick_of(low))).astype(int)
                f["low_tests"] = float(((zone[:-1] == 1) & (zone[1:] == 0)).sum()) if len(zone) > 1 else 0.0
            # ---- 체결과 호가
            drop = max(0.0, S.at("b1", w60) - S.at("b1", d)) / md * 1e4 + f["tick"] / md * 1e4
            f["absorb"] = ratio(sell60 / drop, B["abs"]) if drop > 0 else nan
            f["sell_vs_depth"], f["buy_vs_depth"] = ratio(sell60, twa("bvb1", w60)), ratio(buy60, twa("avb1", w60))
            f["sweep_sell"], f["sweep_buy"] = _wsum(grt, sw_s, w60, d), _wsum(grt, sw_b, w60, d)
            f["sweep_diff"] = f["sweep_sell"] - f["sweep_buy"]
            i_now, i_first = (float(np.median(x["imp"])) if x["imp"] else nan for x in (big, first5))
            f["impact_decay"] = i_now / i_first if i_first > 0 and math.isfinite(i_now) else nan
            q1 = np.searchsorted(trt_s, w60, side="right")
            if qd > q1:
                idx = o[q1:qd]
                kpre = np.minimum(np.searchsorted(O["xt"], T["xt"][idx], side="left"), np.searchsorted(rt, trt[idx], side="right")) - 1
                good = kpre >= 0
                mpre = S.x["mid"][np.maximum(kpre, 0)]
                eff = 2 * np.abs(tpx[idx] - mpre) / mpre * 1e4
                f["eff_spread"] = float(eff[good].mean()) if good.any() else nan
                early = good & (trt[idx] <= d - 5000)
                if early.any():
                    m5 = np.array([S.at("mid", int(t) + 5000) for t in trt[idx][early]])
                    f["real_spread"] = float((2 * tside[idx][early] * (tpx[idx][early] - m5) / mpre[early] * 1e4).mean())
            f["refill_same_bid"], f["refill_same_ask"] = _same_price_refill(O, G, w60, d, -1), _same_price_refill(O, G, w60, d, 1)
            q5, qa = np.searchsorted(trt_s, w300, side="right"), np.searchsorted(trt_s, crash_a, side="right")
            if qd > qa:
                near = tpx_s[q5:qd] <= float(tpx_s[qa:qd].min()) * 1.003
                tot = tval_s[q5:qd][near].sum()
                f["buy_share_near_low"] = float(tval_s[q5:qd][near & (tside_s[q5:qd] > 0)].sum() / tot) if tot > 0 else nan
            # ---- 급락 전체
            f["swept"] = ratio(_wsum(trt_s, sell_c, crash_a, d), B["bv15"])
            buy_pm = _wsum(trt_s, buy_c, w300, d) / 5.0
            f["ask_above_cov"] = ratio(float(S.x["avb1"][kd]), buy_pm)
            f["ask_above_min"] = f["ask_above_cov"] if S.x["cova1"][kd] >= 1 else nan
            f["ask_above_width"] = float(min(0.01, (O["ap"][kd, -1] - md) / md)) * 100
            a4, b7 = f["spr_1m_rel"], f["bid_band1_left"]
            f["combo_spread_depth"] = float(a4 <= 1.2 and b7 >= 0.8) if math.isfinite(a4) and math.isfinite(b7) else nan
            d7, c18 = f["impact_decay"], f["sec_since_low"]
            f["combo_impact_low"] = float(d7 <= 0.5 and c18 >= 60) if math.isfinite(d7) and math.isfinite(c18) else nan
            # ---- 깊은 호가(6 ~ 15단, 16 ~ 30단)와 벽의 움직임 (고문 판정 12/06 ① G1 ~ G16 + 12/06 에 먼저 넣은 것)
            ago = lambda name, back: S.twa(name, d - back - 10000, d - back)        # 그때의 10초 평균
            g = {(sd, w): ratio(twa(nm), ago(nm, w)) - 1 for sd, nm in (("bid", "bvd"), ("ask", "avd")) for w in (60000, 300000)}
            f["deep_bid_chg_1m"], f["deep_bid_chg_5m"], f["deep_ask_chg_1m"], f["deep_ask_chg_5m"] = g[("bid", 60000)], g[("bid", 300000)], g[("ask", 60000)], g[("ask", 300000)]
            f["deep_chg_diff"] = g[("bid", 60000)] - g[("ask", 60000)]
            f["far_bid_chg"], f["far_ask_chg"] = ratio(twa("farb"), ago("farb", 60000)) - 1, ratio(twa("fara"), ago("fara", 60000)) - 1
            f["wall_bid_n"], f["wall_ask_n"] = twa("wnb"), twa("wna")
            f["wall_bid_cxl_n"], f["wall_ask_cxl_n"] = evsum("wendcxb", w60, d), evsum("wendcxa", w60, d)
            f["wall_bid_new_n"], f["wall_ask_new_n"] = evsum("wnewb", w60, d), evsum("wnewa", w60, d)
            f["wall_bid_hit_rel"] = ratio(evsum("whitb", w300, d), B["bv15"])
            ns = S.near_start[kd]
            f["wall_bid_near"], f["wall_bid_near_age"] = float(ns == ns), ((d - ns) / 1000.0 if ns == ns else 0.0)
            f["obi_deep_now"] = twa("obid")
            cdb, cda, adb_, ada_ = (evsum(k, w60, d) for k in ("cxdb", "cxda", "addb", "adda"))
            f["cxl_deep_bid_rel"], f["cxl_deep_ask_rel"] = ratio(cdb, B["cxdb"]), ratio(cda, B["cxda"])
            f["net_deep_bid"] = (adb_ - cdb) / B["bvd"] if base_ok and B["bvd"] > 0 else nan
            f["net_deep_ask"] = (ada_ - cda) / B["avd"] if base_ok and B["avd"] > 0 else nan
            for key, side_nm in (("b", "bid"), ("a", "ask")):
                wc, wh = evsum("wcx" + key, w300, d), evsum("whit" + key, w300, d)
                f["wall_%s_pulled" % side_nm] = wc / (wc + wh) if wc + wh > 0 else nan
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
    np.savez(out, cols=np.array(cols), X=np.array([[r[c] for c in cols] for r in R], dtype=float), d_ms=np.array([r["d_ms"] for r in R]),
             t0=np.array([r["t0"] for r in R]), j=np.array([r["j"] for r in R]), ok=np.array([r["ok"] for r in R]), why=np.array([r["why"] for r in R]))
    print("%s: 행 %d, 쓸 수 있는 행 %d" % (market, len(R), sum(r["ok"] for r in R)))
