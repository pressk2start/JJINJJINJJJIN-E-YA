"""바이낸스 값과 견준 웃돈(scalp/research/reports/live_prem_2027-01/prem.py): 판단한 때에 알 수 있던 값만 쓰는지."""
import math
import os
import sys

import pytest

np = pytest.importorskip("numpy")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scalp", "research", "reports", "live_prem_2027-01"))
import prem  # noqa: E402

N1, N60 = prem.END - prem.SEC0, (prem.END - prem.BASE) // 60


def world(up=1000.0, far=1.0, usd=1000.0, **more):
    """업비트 up 원 · 바이낸스 far 달러 · 환율 usd 로 멈춰 있는 시장. 거래는 늘 있다."""
    one = {"s": np.full(N1, far), "sv": np.arange(N1 + 1.0), "m": np.full(N60, far), "mv": np.arange(N60 + 1.0), "u": np.full(N60, up), "uv": np.arange(N60 + 1.0)}
    one.update(more)
    return dict({"A|" + k: v for k, v in one.items() if v is not None}, **{"USDT|u": np.full(N60, usd)})


def test_premium_is_upbit_over_binance_in_won():
    p = prem.Prices(world())
    t = prem.SEC0 + 5000.4
    assert p.prem("A", t, 1000.0) == pytest.approx(0.0) and p.prem("A", t, 1010.0) == pytest.approx(1.0) and p.prem("A", t, 990.0) == pytest.approx(-1.0)
    assert math.isnan(p.prem("B", t, 1000.0)) and not p.has("B")


def test_only_bars_closed_a_second_before_are_used():
    s = np.full(N1, 1.0)
    s[100:] = 2.0                                            # 100번째 봉은 SEC0 + 101 초에 닫힌다
    p = prem.Prices(world(s=s))
    assert p.abroad("A", prem.SEC0 + 101.9) == 1.0           # 닫힌 지 1초가 안 됐다
    assert p.abroad("A", prem.SEC0 + 102.0) == 2.0
    m = np.full(N60, 1.0)
    k = (prem.SEC0 - prem.BASE) // 60 + 10
    m[k:k + 5] = 2.0                                         # 선물만 있는 종목: 분봉이 닫혀야 안다
    p = prem.Prices(world(s=None, sv=None, m=m))
    assert p.abroad("A", prem.BASE + 60 * (k + 1) - 0.1) == 1.0 and p.abroad("A", prem.BASE + 60 * (k + 1)) == 2.0


def test_usd_and_the_past_use_closed_minutes_only():
    data, k = world(), (prem.SEC0 - prem.BASE) // 60 + 30
    data["USDT|u"][k:k + 5] = 500.0
    p = prem.Prices(data)
    assert p.prem("A", prem.BASE + 60 * (k + 1) - 1, 1000.0) == pytest.approx(0.0) and p.prem("A", prem.BASE + 60 * (k + 1), 1000.0) == pytest.approx(100.0)
    u = np.full(N60, 1000.0)
    u[k:k + 100] = 1020.0
    p = prem.Prices(world(u=u))
    assert p.past("A", prem.BASE + 60 * (k + 1) - 1) == (pytest.approx(0.0), pytest.approx(0.0))
    assert p.past("A", prem.BASE + 60 * (k + 1)) == (pytest.approx(0.0), pytest.approx(2.0))      # 15분 변화에만 보인다
    assert p.past("A", prem.BASE + 60 * (k + 16))[1] == pytest.approx(0.0)


def test_unknown_when_binance_did_not_trade_for_five_minutes():
    sv = np.arange(N1 + 1.0)
    sv[1001:] = sv[1000]                                     # 1000번째 봉부터 거래가 없다
    p = prem.Prices(world(sv=sv))
    t = prem.SEC0 + 1000 + prem.STALE
    assert p.abroad("A", t) == 1.0 and math.isnan(p.abroad("A", t + 5))


def test_another_coin_with_the_same_name_is_left_out():
    p = prem.Prices(world(up=1040.0))
    assert p.odd == {"A"} and not p.has("A") and math.isnan(p.prem("A", prem.SEC0 + 5000, 1040.0))


def test_fill_carries_the_last_price_and_keeps_gaps_before_the_first():
    px, won = prem.fill(np.array([120.0, 300.0]), np.array([5.0, 7.0]), np.array([10.0, 20.0]), 0, 60, 7)
    assert np.isnan(px[:2]).all() and px[2:].tolist() == [5.0, 5.0, 5.0, 7.0, 7.0] and won.tolist() == [0, 0, 10.0, 0, 0, 20.0, 0]
