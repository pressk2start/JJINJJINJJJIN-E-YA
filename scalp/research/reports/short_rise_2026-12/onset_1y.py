# -*- coding: utf-8 -*-
"""출발 사건의 앞뒤 — 가격이 움직이기 시작한 시간의 앞 3일을 구간별로 견준다. 고문 판정 2026-12-12 ③ F. [탐색]

제3세션의 '실제 급등에서 출발하는 연구' 를 이 꼴로 받는다. 급등한 저점에서 거꾸로 재면 저점은 지나야 알므로, 그 시간까지의 가격만으로 정해지는 '출발'(1시간에 +3% 오르며 앞 24시간 고점을 넘음)을 사건으로 잡는다.
출발 뒤 이어진 것(±5% 에서 오름 먼저)과 꺾인 것(내림 먼저)의 앞 3일을 겹치지 않는 구간으로 나눠 견주고(표 ① 거꾸로), 거기서 갈린 값으로 출발 사건을 나눠 다시 앞으로 잰다(표 ②).
여기서 나온 것을 돈에 바로 쓰지 않는다. 수익 연구가 아니다. **지금 거래되는 종목만 본 값이다(살아남은 종목).** 1년(2025-11-21 ~ 2026-11-20)은 이미 여러 번 본 구간이다.

[정함 — 고문 판정 12/12 ③ F 가 정한 것. 계산 전에 적는다]
  무리: 31 ~ 100위, 그 밖. 1 ~ 30위는 체결이 있는 칸만 참고로.
  출발 사건(그 시간까지의 가격만으로 정한다): 1시간봉에서 그 시간 종가가 앞 24시간 최고가를 넘고, 그 시간의 상승(종가 ÷ 앞 시간 종가 − 1)이 +3% 이상.
    같은 종목에서 앞 72시간 안에 출발이 없던 첫 시간. 문턱 +2% · +5% 는 건수만 적는다.
  사는 값 = 출발 시간의 종가. 결과는 뒤 6 · 24 · 72시간, 12/12 ③ C 의 문턱들(+3 · +5 · +7 · +10% 닿음, ±3 · ±5 · ±7 · ±10% 먼저 닿음), 최대 상승 · 하락(1시간봉).
  나눔(사건을 한 번 고른 뒤): 이어짐 = 뒤 72시간 ±5% 에서 오름 먼저 / 꺾임 = 내림 먼저 / 그 밖.
  앞 구간(겹치지 않게): 72 ~ 48 / 48 ~ 24 / 24 ~ 12 / 12 ~ 6 / 6 ~ 3 / 3 ~ 1시간 전 / 바로 앞 1시간 / 출발 시간.
  구간마다 재는 값:
    시간당 거래대금 ÷ 평소(출발 72시간 전까지의 앞 30일 시간당 거래대금 중앙값)
    매수 주도 몫 B ÷ (B + S), 시간당 매도 주도 금액 ÷ 평소
    구간 수익, 구간 변동폭 (최고 − 최저) ÷ 평균, 구간 저점 ÷ 앞 구간 저점 − 1
    받아냄: 시간당 매도 주도 금액 ÷ 평소 ≥ 1 인데 구간 수익 ≥ −1% (켜짐 / 꺼짐)
  표 ① 거꾸로: 이어짐 대 꺾임의 구간별 중앙값과 차이(± 는 7일 묶음, 앞 / 뒤 절반).
    출발 사건 전체 대 견줄 시각(같은 종목의 출발 168시간 전, 그 ±72시간 안에 출발이 없을 때)도 나란히.
  표 ② 앞으로: 표 ① 에서 차이가 ± 밖이고 두 절반의 부호가 같은 값만, 출발 사건을 그 값의 3분의 1씩으로 나눠 ±5% 먼저의 (오름 − 내림)을 낸다. 새 날짜 열(2026-11-21 ~ ).
  통과 기준(미리 정함. 결과를 본 뒤 바꾸지 않는다): 표 ② 에서 위 3분의 1 과 아래 3분의 1 의 차이가 10%p 이상, 두 절반 모두, 새 날짜에서 부호 같음, 3분의 1 마다 사건 100 이상.
  훑는 칸 수를 머리에 적는다. 큰 주문 · 가격대 집중은 이 PR 에서 하지 않는다.
[정함 — 쓰기 세션이 더한 것, 2026-12-12, 계산 전]
  · 1시간봉 · 무리 · 기간은 box_vol_side_1y.load 그대로다(끝 2026-12-11 23시). 출발 시간의 무리 = 그 시간의 종가 시각이나 그 앞에서 가장 가까운 4시간 판단 칸의 무리
    (판단 칸의 무리는 그 시각 앞의 자료만으로 정한 것이다). 그 칸에 무리가 없으면(상장 30일 전, 판단 기간 밖, 뒤 72시간 1시간봉 없음) 출발로 세지 않는다.
  · 출발 조건: 그 시간 종가 > 앞 24개 1시간봉의 최고가, 그 시간 종가 ≥ 앞 시간 종가 × 1.03(부동소수점 여유 TOL 포함). 거래가 없던 시간은 앞 종가로 채워져 상승 0 이다.
    띄움은 종목 단위로(무리를 가리지 않고) 앞 72시간 안에 사건이 없던 첫 시간. 사건의 날 = 출발 시간 종가 시각의 날. 앞 / 뒤 절반은 2026-06-01, 새 날짜는 2026-11-21 부터.
  · 1 ~ 30위(참고)의 1년은 그 달 바스켓 종목의 사건만 쓴다(체결이 있고 뒤를 보지 않는 기준). 통과 기준은 31 ~ 100위 · 그 밖에만 댄다.
  · 그 뒤: 사는 값 P = 출발 시간의 종가, 뒤 = 그다음 1시간봉부터 72개. 닿음 = 고가 ≥ P × (1 + x), 저가 ≤ P × (1 − x)(TOL 포함). 같은 시간에 둘 다 닿으면 '같이'(이어짐도 꺾임도 아니다).
  · 구간은 출발 시간의 봉 번호 h 로: 72 ~ 48시간 전 = 봉 h − 72 … h − 49, …, 3 ~ 1시간 전 = 봉 h − 3 · h − 2, 바로 앞 1시간 = 봉 h − 1, 출발 시간 = 봉 h.
    구간 수익 = 구간 마지막 봉 종가 ÷ 구간 바로 앞 봉 종가 − 1. 구간 변동폭 = (구간 최고가 − 최저가) ÷ 구간 종가 평균. 첫 구간(72 ~ 48)의 '앞 구간 저점' 은 96 ~ 72시간 전의 저점이다.
    평소 = 봉 h − 792 … h − 73 (720개)의 시간당 거래대금 중앙값(거래 0 인 시간도 넣는다). 평소가 0 이면 평소로 나눈 값은 없다.
    체결로 내는 값(매수 주도 몫, 매도 ÷ 평소, 받아냄)은 그 구간의 모든 시간에 체결 자료가 있어야 낸다(1시간봉 거래대금이 0 인 날은 체결 0). B + S = 0 이면 몫은 없다.
  · 표 ① 의 차이: 값마다 이어짐의 중앙값 − 꺾임의 중앙값(받아냄은 켜진 몫의 차이). ± 는 사건의 달력 7일 묶음을 400번 다시 뽑아 낸 표준편차 × 1.96(씨앗 고정). 묶음이 5개 미만이면 '-'.
    '± 밖' = |차이| > ±. '두 절반의 부호가 같은' = 앞 절반 · 뒤 절반의 차이가 1년 차이와 같은 부호(0 이 아님).
    견줄 시각 = 봉 h − 168 을 출발 시간 자리에 놓고 같은 구간을 잰 것. 그 봉의 앞뒤 72시간(봉 h − 240 … h − 96)에 출발 조건을 채운 봉이 하나도 없을 때만 쓴다(짝이 있는 사건만 견준다).
  · 표 ② : 3분의 1 의 경계는 그 무리 1년 사건의 값(값이 있는 것)의 33.3 · 66.7번째 백분위로 한 번 정하고, 절반 · 새 날짜에도 같은 경계를 쓴다. 받아냄은 켜짐 / 꺼짐으로 나눈다(위 = 켜짐, 아래 = 꺼짐).
    차이 D = 방향 × ((오름 − 내림)[위] − (오름 − 내림)[아래]), 방향 = 표 ① 에서 이어짐 쪽이 컸으면 +1, 작았으면 −1.
    통과 = D ≥ 10%p 가 두 절반 모두, 새 날짜에서 D > 0(위 · 아래에 새 날짜 사건이 있어 낼 수 있을 때. 낼 수 없으면 '보류'), 위 · 가운데 · 아래(받아냄은 켜짐 · 꺼짐)마다 1년 사건 100 이상.
    ±3 · ±7 · ±10% 의 D(1년)를 참고 열로 적는다. 표 ① 로 값을 고르고 같은 사건으로 표 ② 를 내므로 1년 안의 D 는 좋게 치우친다 — 새 날짜 열이 그 밖의 유일한 확인이다.
  · 훑는 칸: 표 ① 은 무리마다 구간 8 × 값 7 = 56칸(이어짐 대 꺾임) + 56칸(출발 대 견줄 시각), 무리 셋이면 336칸. 표 ② 는 표 ① 에서 고른 값의 수만큼(결과 글에 적는다).
[첫 결과를 본 뒤 더한 것, 2026-12-12 — 정의와 통과 기준은 그대로다]
  · 눈금 재기: 표 ① 은 값 112개(무리 둘 × 구간 8 × 값 7)를 훑어 고르고 표 ② 는 같은 사건으로 내므로, 아무 이어짐이 없어도 통과가 나올 수 있다.
    결과(±5% 먼저의 점수)를 사건끼리 섞어 값과의 이어짐을 끊고 같은 고르기 · 판정을 100번 되풀이해(그 안의 ± 는 100번 다시 뽑기), 섞은 자료에서 고른 값 · 통과가 몇 개 나오는지 적는다.
    섞는 법 둘: '열 안'(1년끼리 · 새 날짜끼리), '주 안'(같은 무리 · 같은 7일 묶음 안에서만 — 주마다의 장세가 남는 더 엄한 눈금).
  · 표 ② 의 새 날짜 차이는 소수 둘째 자리까지 적는다(0 에 가까운 값의 부호를 보이려고).
[고문 판정 12/12 ④ D · E 로 더한 것 — #659 의 첫 결과가 나온 뒤에 받았다(고문은 #659 를 보기 전에 썼다). 앞의 정의는 그대로다]
  · 밖 표본을 그 전 해(2024-11-21 ~ 2025-11-20)로 둔다. 새 날짜(2026-11-21 ~ )는 참고 열로 내린다(폭락 한 번에 좌우된다).
  · 표 ② 에서 이번 1년 기준을 넘은 값은 그 전 해에서도 같은 기준으로 본다. 1시간봉은 공개 시세로 받고, 체결이 드는 값은 그 전 해 출발 사건의 앞 72시간 파일만 받는다(받기 전에 개수를 적는다).
  · **통과 = 이번 1년 두 절반 + 그 전 해 모두에서 위 · 아래 3분의 1 의 차이가 10%p 이상**(3분의 1 마다 이번 1년 사건 100 이상은 그대로). 뒤는 6 · 24 · 72시간.
  · '목표 전 최대 하락' 을 한 열로 넣는다(④ E).
  [쓰기 세션이 더한 것, 2026-12-14, 그 전 해를 계산하기 전]
  · 그 전 해의 1시간봉은 2024-10-01 부터 받아 앞에 붙인다(h1p 단계). 종목은 지금 거래되는 종목 가운데 그때 있던 것이다(살아남은 종목). 무리 · 출발 · 띄움 · 그 뒤 · 구간 값의 정의는 이번 1년과 같다.
    1 ~ 30위는 그 전 해를 내지 않는다(참고 무리이고 바스켓이 없다).
  · 표 ② 의 3분의 1 경계는 이번 1년의 것을 그 전 해에도 그대로 쓴다(다시 정하지 않는다). 그 전 해의 차이 = 방향 × ((오름 − 내림)[위] − (오름 − 내림)[아래]).
    위 · 아래에 그 전 해 사건이 각각 30개 이상일 때만 낸다. 낼 수 없으면 '보류', 10%p 에 못 미치면 탈락이다.
  · 체결을 받는 무리: #659 에서 고른 값 가운데 체결이 드는 것은 31 ~ 100위 · 매수 주도 몫 · 6 ~ 3시간 전 하나다 → 그 전 해 31 ~ 100위 출발 사건의 앞 72시간에 드는 날의 파일만 받는다.
  · 눈금 재기도 새 기준으로 다시 한다(그 전 해의 결과는 그 전 해 안에서 섞는다).
  · 받기 전 셈(2026-12-14): 1시간봉 — 306종목 가운데 193종목에 앞쪽 1,279,419시간을 붙였다(2024-11-21 전부터 있던 종목 126). 12분.
    체결 — 그 전 해 31 ~ 100위 출발 사건 1,670개의 앞 72시간에 드는 종목 · 날 6,606개 가운데 없는 것 5,978개(157종목).
  · 목표 전 최대 하락 = 뒤 72시간 안에 +x 에 닿은 사건에서, 처음 닿은 1시간봉의 앞 봉까지의 최저가 ÷ 사는 값 − 1(첫 봉에 닿았으면 0)의 중앙값. 닿은 봉 안의 순서는 알 수 없어 넣지 않는다.
[고친 것, 2026-12-14 — #660 뒤. 고문 판정 12/14 ① 의 독립 계산과 대어 보다 찾았다. 정의와 통과 기준은 그대로다]
  · 그 전 해 사건의 체결을 새로 받은 파일(hour_flows_prior.npz)에서만 읽고, 이미 갖고 있던 628 종목 · 날(2025-10-01 뒤의 날 — hour_flows.npz · hour_flows_lift.npz 에 있다.
    need 단계가 '있는 것' 으로 세어 받지 않은 파일이다)을 읽지 않았다. 그래서 그 전 해 31 ~ 100위 출발 1,670개 가운데 6 ~ 3시간 전 매수 주도 몫이 있는 사건이 1,458개였다(고문 1,622개).
    세 파일을 다 읽게 고치니 1,622개다. 봉으로 내는 값과 이번 1년의 값은 바뀌지 않는다.
  · 그 전 해의 그 밖(100위 밖) 사건은 체결을 받지 않았으므로 체결이 드는 값(매수 주도 몫 · 매도 주도 · 받아냄)을 내지 않는다 — 갖고 있던 7주치만으로 '그 전 해' 를 내지 않으려는 것이다(#660 에서도 낼 수 없던 값이다).
[고문 판정 12/14 ② E 로 고친 것, 2026-12-15 — 정의와 차이 기준(10%p, 두 절반 + 그 전 해)은 그대로다]
  · 말: 기준을 넘은 값을 '통과' 라 부르지 않고 '차이 기준을 넘음 — 피하는 조건, 후보 아님' 으로 적는다. 넘은 값은 뒤에 꺾임이 많은 출발을 가르는 쪽이고,
    좋은 쪽도 비용을 빼면 0 아래여서 사는 조건이 아니다(고문 판정 12/14 ② C). 위에 적힌 '통과' 는 그때의 말 그대로 둔다.
  · 표 ② 에 값 있는 사건 수(값이 있는 사건 ÷ 그 무리의 사건, 이번 1년 · 그 전 해)를 적는다.
  · 검사 하나: need 단계가 '있음' 으로 뺀 날(이미 갖고 있던 흐름 파일의 날)에 걸린 사건의 체결 값이 nan 이 아니다(load_flows · cum_flows 를 따로 떼어 검사).
  · 목표 전 최대 하락은 닿은 봉의 저가를 넣지 않는다. 그래서 실제 '닿기 전 최대 하락' 보다 얕게 잡힌다(크기의 하한이다 — 첫 봉에 닿은 사건은 0 으로 센다). 봉 안의 순서는 호가 · 체결 녹화에서 본다.
사용: onset_1y.py h1p   HDIR2 HDIRP         늘린 1시간봉 폴더 → 그 전 해까지 붙인 폴더
      onset_1y.py need  DATA HDIRP OUT 1    그 전 해 출발 사건(무리 번호들, 쉼표로)의 앞 72시간 체결 가운데 없는 것 → OUT/need_onset.json
      onset_1y.py fetch DATA OUT            → DATA/uptrade_onset/
      onset_1y.py flows DATA OUT            → OUT/hour_flows_prior.npz
      onset_1y.py run   DATA HDIR2 HDIRP OUT  (OUT 에 hour_flows.npz · hour_flows_lift.npz · hour_flows_prior.npz) → OUT/onset_1y.md"""
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from accum_ticks_1y import rolling_ext, sample_days  # noqa: E402
from box_buy_event_1y import TOL, outcome, space_events  # noqa: E402
from box_vol_side_1y import GROUPS, coin_flows, load  # noqa: E402
from wide_1y import END, SPLIT, hour, prepare  # noqa: E402

XS = (0.03, 0.05, 0.07, 0.10)
MAIN_X = 0.05
RISE, RISE_ALT = 0.03, (0.02, 0.05)
LOOK, GAP, CTRL_BACK, USUAL_N = 24, 72, 168, 720
IVS = (("72 ~ 48시간 전", 72, 48), ("48 ~ 24시간 전", 48, 24), ("24 ~ 12시간 전", 24, 12), ("12 ~ 6시간 전", 12, 6), ("6 ~ 3시간 전", 6, 3), ("3 ~ 1시간 전", 3, 1),
       ("바로 앞 1시간", 1, 0), ("출발 시간", 0, -1))                    # (이름, a, b): 봉 h − a … h − b − 1
VALS = (("vol", "시간당 거래대금 ÷ 평소", "x"), ("share", "매수 주도 몫", "s"), ("sell", "시간당 매도 주도 ÷ 평소", "x"), ("ret", "구간 수익", "%"),
        ("rng", "구간 변동폭", "%"), ("low", "구간 저점 ÷ 앞 구간 저점 − 1", "%"), ("absorb", "받아냄(켜진 몫)", "r"))
PARTS = ("1년", "앞 절반", "뒤 절반", "새 날짜")
TICK_VALS = (1, 2, 6)                                      # VALS 가운데 체결이 드는 값: 매수 주도 몫, 매도 주도 ÷ 평소, 받아냄
FLOWS_YEAR, FLOWS_PRIOR = ("hour_flows.npz", "hour_flows_lift.npz"), ("hour_flows_prior.npz",)
PRIOR_TICK_GROUPS = (1,)                                   # 그 전 해에 체결을 받은 무리(31 ~ 100위)
OVER, OVER_NOTE = "차이 기준을 넘음", "피하는 조건, 후보 아님"     # 기준을 넘은 값의 이름(고문 판정 12/14 ② E): '통과' 라 부르지 않는다
BOOT, SEED, WEEK_MIN = 400, 7, 5
PASS_D, TER_MIN, ROW_MIN, PRIOR_MIN = 0.10, 100, 30, 30
PRIOR = {"a": "2024-10-01", "b": "2025-11-25", "start": "2024-11-21", "end": "2025-11-21"}     # 그 전 해(밖 표본, 고문 판정 12/12 ④ D): 받는 구간과 판단 기간
N_PERM, BOOT_PERM, SEED_PERM = 100, 100, 11                # 눈금 재기: 섞는 횟수, 그 안에서 ± 를 내는 다시 뽑기 횟수, 씨앗


def flow_files_for(prior):
    """사건의 체결을 읽을 파일들. 그 전 해도 이미 갖고 있던 파일(2025-10-01 뒤의 날)을 함께 읽는다 — need 단계가 '있는 것' 으로 센 파일이다."""
    return FLOWS_PRIOR + FLOWS_YEAR if prior else FLOWS_YEAR


def load_flows(OUT, files):
    """OUT 의 흐름 파일들 → {종목: [(날, 시간마다 매수 주도 24, 시간마다 매도 주도 24), …]}. 없는 파일은 건너뛴다."""
    by = {}
    for f in files:
        if not (Path(OUT) / f).exists():
            continue
        z = np.load(Path(OUT) / f)
        zc, zci, zday, HB, HS = [str(c) for c in z["coins"]], z["ci"], z["day"], z["hb"], z["hs"]
        for r, ci in enumerate(zci):
            by.setdefault(zc[ci], []).append((int(zday[r]), HB[r], HS[r]))
    return by


def cum_flows(rows, h0, nh, zero_days=()):
    """한 종목의 줄들 → 1시간봉 칸마다의 누적(매수 주도, 매도 주도, 자료 있는 칸 수). 앞에 0 을 붙여 길이 nh + 1."""
    fl = coin_flows(np.array([r[0] for r in rows], dtype=np.int64), np.array([r[1] for r in rows]) if len(rows) else np.zeros((0, 24)),
                    np.array([r[2] for r in rows]) if len(rows) else np.zeros((0, 24)), range(len(rows)), h0, nh, zero_days)
    return tuple(np.concatenate(([0.0], np.cumsum(x))) for x in (fl[0], fl[1], fl[2].astype(float)))


def mask_prior_ticks(fv, g):
    """그 전 해 사건의 구간 값에서, 체결을 받지 않은 무리의 체결 값은 지운다(갖고 있던 몇 주치만으로 '그 전 해' 를 내지 않는다)."""
    if int(g) not in PRIOR_TICK_GROUPS:
        fv[:, list(TICK_VALS)] = np.nan
    return fv


# ---------------------------------------------------------------- 그 전 해 1시간봉 받기
def step_h1p(HDIR2, HDIRP, a=PRIOR["a"]):
    """늘린 1시간봉 폴더(2025-10-01 ~ )의 종목마다 그 앞(a ~ 첫 봉)의 1시간봉을 공개 시세에서 받아 붙인다 → HDIRP. 있는 줄은 그대로 둔다."""
    import datetime as dt
    import time
    from concurrent.futures import ThreadPoolExecutor
    from box_vol_side_1y import API, _get_json
    HDIRP.mkdir(parents=True, exist_ok=True)
    a_h = hour(a)

    def one(p):
        f = HDIRP / p.name
        if f.exists():
            return 0
        old = json.loads(p.read_text())
        if not old:
            f.write_text("[]")
            return 0
        cut = int(old[0][0])                                             # 이 시 번호 앞만 새로 받는다
        new, cur = {}, dt.datetime.fromtimestamp(cut * 3600, tz=dt.timezone.utc)
        while cut > a_h:
            js = _get_json("%s?market=%s&count=200&to=%s" % (API, p.stem, cur.strftime("%Y-%m-%dT%H:%M:%SZ")))
            if not js:
                break
            for c in js:
                h = hour(c["candle_date_time_utc"])
                if a_h <= h < cut:
                    new[h] = [h, c["opening_price"], c["high_price"], c["low_price"], c["trade_price"], c["candle_acc_trade_price"]]
            first = min(hour(c["candle_date_time_utc"]) for c in js)
            if first <= a_h or len(js) < 200:
                break
            cur = dt.datetime.fromtimestamp(first * 3600, tz=dt.timezone.utc)
            time.sleep(0.12)
        f.write_text(json.dumps([new[h] for h in sorted(new)] + old))
        return len(new)

    files = sorted(HDIR2.glob("KRW-*.json"))
    with ThreadPoolExecutor(4) as ex:
        add = list(ex.map(one, files))
    print("종목 %d, 앞에 더한 시간 %d (앞 자료가 있는 종목 %d)" % (len(files), sum(add), sum(1 for x in add if x > 0)), flush=True)


# ---------------------------------------------------------------- 출발과 구간 값
def onset_mask(H, L, C, rise=RISE, look=LOOK):
    """1시간봉(한 종목) → 봉마다 '출발 조건'(그 봉 종가 > 앞 look 봉의 최고가, 종가 ≥ 앞 봉 종가 × (1 + rise)). 자료가 모자란 봉은 거짓."""
    n = len(C)
    out = np.zeros(n, dtype=bool)
    if n <= look:
        return out
    prev = np.full(n, np.nan)
    prev[look:] = rolling_ext(H, look, True)[look - 1:n - 1]         # 봉 h 의 앞 look 봉(h − look … h − 1)의 최고가
    pc = np.concatenate(([np.nan], C[:-1]))
    with np.errstate(invalid="ignore"):
        out = np.isfinite(prev) & np.isfinite(pc) & (C > prev) & (C >= pc * (1 + rise) * (1 - TOL))
    return out


def hour_groups(G_i, t, nh):
    """판단 칸마다의 무리(한 종목) → 1시간봉마다, 그 봉의 종가 시각이나 그 앞에서 가장 가까운 판단 칸의 무리. 없으면 −1."""
    hh = np.arange(nh)
    step = int(t[1] - t[0])
    j = ((hh + 1) // step * step - int(t[0])) // step
    ok = (j >= 0) & (j < len(t))
    return np.where(ok, G_i[np.clip(j, 0, len(t) - 1)], -1)


def interval_values(Hc, Lc, Cc, val_h, cumV, cb, cs, cv, h):
    """출발 시간의 봉 번호 h → (구간 8 × 값 7) 배열. 낼 수 없는 값은 nan. 받아냄은 1 / 0."""
    out = np.full((len(IVS), len(VALS)), np.nan)
    if h - 72 - USUAL_N < 0 or h - 96 < 0 or h >= len(Cc):
        return out
    usual = float(np.median(val_h[h - 72 - USUAL_N:h - 72]))
    prev_low = float(np.min(Lc[h - 96:h - 72]))
    for k, (_n, a, b) in enumerate(IVS):
        s, e = h - a, h - b
        hours = e - s
        hi, lo, cm = float(np.max(Hc[s:e])), float(np.min(Lc[s:e])), float(np.mean(Cc[s:e]))
        ret = Cc[e - 1] / Cc[s - 1] - 1 if Cc[s - 1] > 0 else np.nan
        out[k, 3] = ret
        out[k, 4] = (hi - lo) / cm if cm > 0 else np.nan
        out[k, 5] = lo / prev_low - 1 if prev_low > 0 else np.nan
        prev_low = lo
        if usual > 0:
            out[k, 0] = (cumV[e] - cumV[s]) / hours / usual
        if (cv[e] - cv[s]) == hours:
            B, S = cb[e] - cb[s], cs[e] - cs[s]
            if B + S > 0:
                out[k, 1] = B / (B + S)
            if usual > 0:
                out[k, 2] = S / hours / usual
                if np.isfinite(ret):
                    out[k, 6] = 1.0 if (out[k, 2] >= 1.0 and ret >= -0.01) else 0.0
    return out


# ---------------------------------------------------------------- 견주기
def boot_pm(weeks, fn, n_boot=BOOT, seed=SEED):
    """사건의 7일 묶음을 되풀이해 뽑아 fn(뽑힌 사건 번호들)의 표준편차 × 1.96. 묶음이 WEEK_MIN 개 미만이거나 절반 넘게 낼 수 없으면 nan."""
    uw = np.unique(weeks)
    if len(uw) < WEEK_MIN:
        return np.nan
    by = [np.flatnonzero(weeks == w) for w in uw]
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        ii = np.concatenate([by[k] for k in rng.integers(0, len(uw), len(uw))])
        v = fn(ii)
        if np.isfinite(v):
            vals.append(v)
    return 1.96 * float(np.std(vals)) if len(vals) >= n_boot // 2 else np.nan


def center(v, kind):
    """값들의 가운데: 받아냄('r')은 켜진 몫(평균), 그 밖은 중앙값. 값이 없으면 nan."""
    v = v[np.isfinite(v)]
    if not len(v):
        return np.nan
    return float(np.mean(v)) if kind == "r" else float(np.median(v))


def two_diff(v, lab, weeks, kind, a=1, b=-1, n_boot=BOOT):
    """lab 이 a 인 사건과 b 인 사건의 가운데 값 차이 → (a 쪽, b 쪽, 차이, ±, a 쪽 수, b 쪽 수)."""
    fa, fb = np.isfinite(v) & (lab == a), np.isfinite(v) & (lab == b)
    ca, cb_ = center(v[fa], kind), center(v[fb], kind)
    d = ca - cb_ if np.isfinite(ca) and np.isfinite(cb_) else np.nan
    pm = boot_pm(weeks, lambda ii: center(v[ii][lab[ii] == a], kind) - center(v[ii][lab[ii] == b], kind), n_boot=n_boot) if np.isfinite(d) else np.nan
    return ca, cb_, d, pm, int(fa.sum()), int(fb.sum())


def plain_diff(v, lab, kind, a=1, b=-1):
    """lab 이 a 인 사건과 b 인 사건의 가운데 값 차이(± 없이)."""
    ca, cb_ = center(v[lab == a], kind), center(v[lab == b], kind)
    return ca - cb_ if np.isfinite(ca) and np.isfinite(cb_) else np.nan


def tercile_cuts(v):
    """값이 있는 것의 33.3 · 66.7번째 백분위."""
    v = v[np.isfinite(v)]
    return (float(np.percentile(v, 100 / 3.0)), float(np.percentile(v, 200 / 3.0))) if len(v) >= 3 else (np.nan, np.nan)


def tercile_of(v, cuts, kind):
    """값 → 0 아래 / 1 가운데 / 2 위(받아냄은 0 꺼짐 / 2 켜짐), 값이 없으면 −1."""
    c = np.full(len(v), -1, dtype=np.int8)
    ok = np.isfinite(v)
    if kind == "r":
        c[ok & (v < 0.5)] = 0
        c[ok & (v >= 0.5)] = 2
        return c
    with np.errstate(invalid="ignore"):
        c[ok] = 1
        c[ok & (v <= cuts[0])] = 0
        c[ok & (v > cuts[1])] = 2
    return c


def verdict(n_bins, d_front, d_back, d_prior):
    """미리 정한 차이 기준(12/12 ③ F + ④ D) → OVER('차이 기준을 넘음') / '보류 — …' / '탈락 — …'. 넘었다고 사는 조건이 되는 것은 아니다(12/14 ② E).
    n_bins = 3분의 1 마다의 이번 1년 사건 수, d· = 방향을 맞춘 (위 − 아래) 차이(앞 절반, 뒤 절반, 그 전 해. 그 전 해를 낼 수 없으면 nan)."""
    why = []
    if min(n_bins) < TER_MIN:
        why.append("사건 %d < %d" % (min(n_bins), TER_MIN))
    for lab, dv in (("앞 절반", d_front), ("뒤 절반", d_back)):
        if not np.isfinite(dv):
            why.append("%s 낼 수 없음" % lab)
        elif dv < PASS_D - 1e-12:
            why.append("%s %+.1f%%p < 10" % (lab, 100 * dv))
    seen = np.isfinite(d_prior)
    if seen and d_prior < PASS_D - 1e-12:
        why.append("그 전 해 %+.1f%%p < 10" % (100 * d_prior))
    if why:
        return "탈락 — " + ", ".join(why)
    return OVER if seen else "보류 — 그 전 해 값을 낼 수 없음"


def tercile_gap(s, ter, mask, sgn, n_min=1):
    """mask 인 사건에서 방향을 맞춘 (위 3분의 1 의 평균 점수 − 아래 3분의 1 의 평균 점수). 어느 한쪽이 n_min 개보다 적으면 nan."""
    up, lo = mask & (ter == 2), mask & (ter == 0)
    if up.sum() < n_min or lo.sum() < n_min:
        return np.nan
    return sgn * (float(s[up].mean()) - float(s[lo].mean()))


def screen_count(Fg, s5, part, week, n_boot=BOOT, Fp=None, sp=None):
    """한 무리의 사건들(값 Fg: 사건 × 구간 × 값, ±5% 점수 s5, 열 part, 7일 묶음 week)에 표 ① 의 고르기와 표 ② 의 차이 기준을 그대로 댄 것 → (고른 값 수, 기준을 넘은 수, 보류 수).
    Fp · sp = 그 전 해 사건의 값과 점수(없으면 그 전 해 조건은 '낼 수 없음' 이 되어 보류로 센다)."""
    lab = s5.astype(np.int64)
    y = part < 2
    n_sel = n_pass = n_hold = 0
    for vi, (_k, _n, kind) in enumerate(VALS):
        for ki in range(len(IVS)):
            v = Fg[:, ki, vi]
            dv, pm = two_diff(v[y], lab[y], week[y], kind, n_boot=n_boot)[2:4]
            if not (np.isfinite(dv) and np.isfinite(pm) and abs(dv) > pm):
                continue
            hv = [plain_diff(v[y & (part == hp)], lab[y & (part == hp)], kind) for hp in (0, 1)]
            if not all(np.isfinite(x) and x != 0 and (x > 0) == (dv > 0) for x in hv):
                continue
            n_sel += 1
            sgn = 1.0 if dv > 0 else -1.0
            cuts = tercile_cuts(v[y])
            ter = tercile_of(v, cuts, kind)
            nb3 = [int((y & (ter == b)).sum()) for b in ((0, 2) if kind == "r" else (0, 1, 2))]
            d_prior = np.nan
            if Fp is not None and len(Fp):
                tp = tercile_of(Fp[:, ki, vi], cuts, kind)
                d_prior = tercile_gap(sp, tp, np.ones(len(sp), dtype=bool), sgn, n_min=PRIOR_MIN)
            vd = verdict(nb3, tercile_gap(s5, ter, part == 0, sgn), tercile_gap(s5, ter, part == 1, sgn), d_prior)
            n_pass += vd == OVER
            n_hold += vd.startswith("보류")
    return n_sel, n_pass, n_hold


def shuffle_calibration(F, s5, E, Fp, sp, Ep, groups=(1, 2), n_perm=N_PERM, n_boot=BOOT_PERM, seed=SEED_PERM):
    """결과(±5% 점수)를 사건끼리 섞어 값과의 이어짐을 끊고 같은 절차를 되풀이 → {섞는 법: [(고른 값 수, 기준을 넘은 수, 보류 수), …]}.
    '열 안' = 이번 1년끼리 · 새 날짜끼리 · 그 전 해끼리 섞는다. '주 안' = 같은 무리 · 같은 7일 묶음 안에서만 섞는다(주마다의 장세는 그대로 남는다 — 더 엄한 눈금)."""
    rng = np.random.default_rng(seed)
    out = {"열 안": [], "주 안": []}
    for mode in out:
        for _ in range(n_perm):
            tot = np.zeros(3, dtype=np.int64)
            for g in groups:
                idx, ip = np.flatnonzero(E["g"] == g), np.flatnonzero(Ep["g"] == g)
                s, prt, wk = s5[idx].copy(), E["part"][idx], E["week"][idx]
                s_p, wk_p = sp[ip].copy(), Ep["week"][ip]
                for m in ([prt < 2, prt == 2] if mode == "열 안" else [wk == w for w in np.unique(wk)]):
                    s[m] = rng.permutation(s[m])
                for m in ([np.ones(len(ip), dtype=bool)] if mode == "열 안" else [wk_p == w for w in np.unique(wk_p)]):
                    s_p[m] = rng.permutation(s_p[m])
                tot += np.array(screen_count(F[idx], s, prt, wk, n_boot, Fp[ip], s_p))
            out[mode].append(tuple(int(x) for x in tot))
    return out


def score_of(first):
    return 1.0 if first == "up" else (-1.0 if first == "dn" else 0.0)


def pre_drop(Hc, Lc, P, start, x, n=72):
    """사는 값 P, 뒤 n 봉(start 부터)에서 +x 에 처음 닿은 봉의 앞 봉까지의 최저가 ÷ P − 1. 첫 봉에 닿았으면 0, 닿지 않았으면 nan."""
    hit = np.flatnonzero(Hc[start:start + n] >= P * (1 + x) * (1 - TOL))
    if not len(hit):
        return np.nan
    k = int(hit[0])
    return 0.0 if k == 0 else float(np.min(Lc[start:start + k])) / P - 1


# ---------------------------------------------------------------- 계산
def collect(DATA, HDIR, OUT, prior=False):
    """출발 사건을 모은다. prior = True 면 그 전 해(PRIOR): 1 ~ 30위는 내지 않고, 체결이 드는 값은 31 ~ 100위 사건만 낸다. 열(part)은 3 으로 적는다."""
    if prior:
        d = prepare(HDIR, a=PRIOR["a"], b=PRIOR["b"], start=PRIOR["start"], end=PRIOR["end"])
        h0, nh = hour(PRIOR["a"]), d["H"].shape[1]
        flow_files, samp = flow_files_for(True), {}
    else:
        d = load(HDIR)
        h0, nh = d["h0"], d["nh"]
        flow_files = flow_files_for(False)
        samp = sample_days(json.loads((DATA / "baskets.json").read_text(encoding="utf-8")))
    names, H, L, C, cumV, t, G = (d[k] for k in ("names", "H", "L", "C", "cumV", "t", "G"))
    by = load_flows(OUT, flow_files)
    hd = (h0 + np.arange(nh)) // 24
    day_end, day_split = hour(END) // 24, hour(SPLIT) // 24
    ev = {k: [] for k in ("coin", "h", "g", "part", "day")}
    feats, ctrl, outs = [], [], []
    alt = {r: np.zeros(3, dtype=np.int64) for r in RISE_ALT}
    for i, c in enumerate(names):
        if not (G[i] >= 0).any():
            continue
        Gh = hour_groups(G[i], t, nh)
        dayh = (h0 + np.arange(nh) + 1) // 24
        if prior:
            elig = Gh >= 1                                              # 그 전 해: 31 ~ 100위 · 그 밖만
        else:
            elig = Gh >= 0
            bk = np.isin(dayh, np.fromiter(samp.get(c, ()), dtype=np.int64))
            elig &= ~((Gh == 0) & (dayh < day_end)) | bk                 # 1 ~ 30위의 1년은 바스켓 종목만
        raw = onset_mask(H[i], L[i], C[i])
        for r in RISE_ALT:                                              # 다른 문턱은 건수만
            m = space_events(onset_mask(H[i], L[i], C[i], rise=r) & elig, gap=GAP)
            for g in range(3):
                alt[r][g] += int((m & (Gh == g) & ((dayh < day_end) | prior)).sum())
        hs_ev = np.flatnonzero(space_events(raw & elig, gap=GAP))
        if not len(hs_ev):
            continue
        val_h = np.nan_to_num(np.diff(cumV[i]))
        rows = by.get(c, ())
        zero = np.flatnonzero(np.bincount(hd - hd[0], weights=val_h) == 0) + hd[0]
        cb, cs, cv = cum_flows(rows, h0, nh, zero)
        craw = np.concatenate(([0], np.cumsum(raw)))
        for h in hs_ev:
            h = int(h)
            P = float(C[i, h])
            o = outcome(H[i], L[i], P, h + 1, horizons=(6, 24, 72), minfrac=0.0, per_hour=1, ups=XS, dns=XS, firsts=XS)
            if o[72] is None:
                continue
            ev["coin"].append(i)
            ev["h"].append(h)
            ev["g"].append(int(Gh[h]))
            ev["day"].append(int(dayh[h]))
            ev["part"].append(3 if prior else (2 if dayh[h] >= day_end else (1 if dayh[h] >= day_split else 0)))
            fv = interval_values(H[i], L[i], C[i], val_h, cumV[i], cb, cs, cv, h)
            feats.append(mask_prior_ticks(fv, Gh[h]) if prior else fv)
            hc = h - CTRL_BACK
            if hc - GAP >= 0 and (craw[hc + GAP + 1] - craw[hc - GAP]) == 0:
                ctrl.append(interval_values(H[i], L[i], C[i], val_h, cumV[i], cb, cs, cv, hc))
            else:
                ctrl.append(np.full((len(IVS), len(VALS)), np.nan))
            outs.append({"up": o[72]["up"], "dn": o[72]["dn"], "f": {x: o[72][("f", x)] for x in XS},
                         "u": {(hh, x): bool(np.isfinite(o[hh][("u", x)])) for hh in (6, 24, 72) for x in XS},
                         "d": {(hh, x): bool(np.isfinite(o[hh][("d", x)])) for hh in (6, 24, 72) for x in XS},
                         "pre": {x: pre_drop(H[i], L[i], P, h + 1, x) for x in XS}})
    E = {k: np.array(v) for k, v in ev.items()}
    E["week"] = E["day"] // 7
    E["h0"] = h0
    cells = [int((G == g).sum()) for g in range(3)]
    return names, E, np.array(feats), np.array(ctrl), outs, alt, cells


def step_need(DATA, HDIRP, OUT, groups):
    """그 전 해 출발 사건(주어진 무리)의 앞 72시간에 드는 날의 체결 파일 가운데 없는 것 → OUT/need_onset.json."""
    import glob
    import os
    from box_vol_side_1y import day_tag
    names, E, _F, _Fc, _outs, _alt, _cells = collect(DATA, HDIRP, OUT, prior=True)
    have = set()
    for sub in ("uptrade", "uptrade_wide", "uptrade_side", "uptrade_lift", "uptrade_onset"):
        have |= set(os.path.basename(p)[:-4] for p in glob.glob(str(DATA / sub / "*.zip")))
    need, n_ev = {}, 0
    for i, h, g in zip(E["coin"], E["h"], E["g"]):
        if int(g) not in groups:
            continue
        n_ev += 1
        a = E["h0"] + int(h)
        need.setdefault(names[int(i)], set()).update(range((a - 72) // 24, a // 24 + 1))
    out, n_all, n = {}, 0, 0
    for c, s in sorted(need.items()):
        keep = sorted(x for x in s if day_tag(c, x) not in have)
        n_all += len(s)
        if keep:
            out[c] = keep
            n += len(keep)
    (OUT / "need_onset.json").write_text(json.dumps(out))
    print("그 전 해 출발 사건 %d개(무리 %s)의 앞 72시간 종목 · 날 %d, 그 가운데 받을 파일 %d (종목 %d)" % (n_ev, sorted(groups), n_all, n, len(out)), flush=True)


def main(DATA, HDIR2, HDIRP, OUT):
    names, E, F, Fc, outs, alt, _cells = collect(DATA, HDIR2, OUT)
    _np, Ep, Fp, _Fcp, outs_p, alt_p, cells_p = collect(DATA, HDIRP, OUT, prior=True)
    n = len(outs)
    print("  사건 %d (무리 %s), 그 전 해 %d (무리 %s, 판단 칸 %s)" % (n, [int((E["g"] == g).sum()) for g in range(3)], len(outs_p), [int((Ep["g"] == g).sum()) for g in range(3)], cells_p), flush=True)
    sc = {x: np.array([score_of(o["f"][x]) for o in outs]) for x in XS}
    scp = {x: np.array([score_of(o["f"][x]) for o in outs_p]) for x in XS}
    lab = sc[MAIN_X].astype(np.int64)                                    # +1 이어짐, −1 꺾임, 0 그 밖
    year = E["part"] < 2
    pct = lambda v: "%.1f%%" % (100 * v) if np.isfinite(v) else "-"
    pp = lambda v: "%+.1f" % (100 * v) if np.isfinite(v) else "-"
    ppm = lambda v, e: "%s ± %s" % (pp(v), ("%.1f" % (100 * e)) if np.isfinite(e) else "-")
    fmt = lambda v: format(v, ",")

    def show(v, kind, signed=False):
        if not np.isfinite(v):
            return "-"
        if kind == "x":
            return ("%+.2f" if signed else "%.2f") % v
        if kind == "s":
            return ("%+.3f" if signed else "%.3f") % v
        return ("%+.2f%%" if signed else "%.2f%%") % (100 * v) if kind == "%" else ("%+.1f%%p" if signed else "%.1f%%") % (100 * v)

    md = ["## 출발 사건의 앞뒤 — 가격이 움직이기 시작한 시간의 앞 3일 (고문 판정 12/12 ③ F · ④ D · 12/14 ② E, 2026-12-15) [탐색]", "",
          "**살아남은 종목만 본 값이다(지금 거래되는 종목).** 정의와 차이 기준은 계산 전에 `onset_1y.py` 머리에 적었다. 수익 연구가 아니다.",
          "출발 = 1시간봉 종가가 앞 24시간 최고가를 넘고 그 시간에 +3% 이상 오른 시간(같은 종목 72시간 띄움). 사는 값은 그 시간의 종가, 그 뒤는 1시간봉으로 본다.",
          "이어짐 = 뒤 72시간 ±5% 에서 오름 먼저, 꺾임 = 내림 먼저. 열: 이번 1년(2025-11-21 ~ 2026-11-20) / 앞 절반 / 뒤 절반(2026-06-01) / **그 전 해(2024-11-21 ~ 2025-11-20, 밖 표본)** / 새 날짜(2026-11-21 ~ , 참고 — 12/04 폭락 주를 낀 3주).",
          "± 는 사건의 7일 묶음을 400번 다시 뽑아 낸 것이다. 1 ~ 30위는 참고다(이번 1년은 그 달 바스켓 종목만, 그 전 해는 내지 않는다).",
          "문턱을 달리한 출발의 건수(이번 1년, 1 ~ 30위 / 31 ~ 100위 / 그 밖): " + " · ".join("+%d%% %s" % (round(100 * r), " / ".join(fmt(int(x)) for x in alt[r])) for r in RISE_ALT)
          + " · +3%% %s." % " / ".join(fmt(int((year & (E["g"] == g)).sum())) for g in range(3)),
          "그 전 해: 판단 칸 31 ~ 100위 %s · 그 밖 %s, 출발 사건 %s · %s (문턱 +2%% %s · %s, +5%% %s · %s)." % (
              fmt(cells_p[1]), fmt(cells_p[2]), fmt(int((Ep["g"] == 1).sum())), fmt(int((Ep["g"] == 2).sum())),
              fmt(int(alt_p[0.02][1])), fmt(int(alt_p[0.02][2])), fmt(int(alt_p[0.05][1])), fmt(int(alt_p[0.05][2]))), ""]
    n_head = len(md)
    summary, passed = [], []
    for g in (1, 2, 0):
        gm, gp = E["g"] == g, Ep["g"] == g
        md += ["### %s%s" % (GROUPS[g], " (참고)" if g == 0 else ""), "",
               "**출발 뒤**", "",
               "| 열 | 사건 | 종목 | 상위 5종목 몫 | 이어짐 / 꺾임 / 그 밖 | 뒤 6시간 +3 / +5 / +7 / +10% | 24시간 | 72시간 | 72시간 내림 −3 / −5 / −7 / −10% | ±3% 먼저: 오름 / 내림 | ±7% | ±10% | 72시간 최대 상승 · 하락(중앙) | +3 / +5 / +7 / +10% 에 닿기 전 최대 하락(중앙) |",
               "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        blocks = [(PARTS[p], np.flatnonzero(gm & (year if p == 0 else (E["part"] == p - 1))), outs, sc, E) for p in range(3)]
        blocks += [("그 전 해", np.flatnonzero(gp), outs_p, scp, Ep), ("새 날짜(참고)", np.flatnonzero(gm & (E["part"] == 2)), outs, sc, E)]
        for pn, idx, oo, ss, EE in blocks:
            if len(idx) < ROW_MIN:
                md.append("| %s | %d건 | | | | | | | | | | | | |" % (pn, len(idx)))
                continue
            cs_ = np.bincount(EE["coin"][idx])
            top5 = np.sort(cs_)[::-1][:5].sum() / float(len(idx))
            r = lambda kind, hh: " / ".join(pct(np.mean([oo[q][kind][(hh, x)] for q in idx])) for x in XS)
            fr = lambda x: "%s / %s" % (pct(np.mean(ss[x][idx] > 0)), pct(np.mean(ss[x][idx] < 0)))
            l5 = ss[MAIN_X][idx]
            pre = " / ".join(pct(np.nanmedian([oo[q]["pre"][x] for q in idx])) for x in XS)
            md.append("| %s | %s | %d | %s | %s / %s / %s | %s | %s | %s | %s | %s | %s | %s | %s · %s | %s |" % (
                pn, fmt(len(idx)), int((cs_ > 0).sum()), pct(top5), pct(np.mean(l5 > 0)), pct(np.mean(l5 < 0)), pct(np.mean(l5 == 0)),
                r("u", 6), r("u", 24), r("u", 72), r("d", 72), fr(0.03), fr(0.07), fr(0.10),
                pct(np.median([oo[q]["up"] for q in idx])), pct(np.median([oo[q]["dn"] for q in idx])), pre))
        # ---- 표 ①
        iy = np.flatnonzero(gm & year)
        wk = E["week"][iy]
        md += ["", "**표 ① 거꾸로 — 이어짐 대 꺾임, 출발 대 견줄 시각 (이번 1년)**", "",
               "| 값 | 구간 | 이어짐 (수) | 꺾임 (수) | 차이 ± | 앞 절반 · 뒤 절반의 차이 | 표 ② 로 | 출발 전체 | 견줄 시각 (짝 수) | 차이 ± |", "|---|---|---|---|---|---|---|---|---|---|"]
        picked = []
        for vi, (vk, vn, kind) in enumerate(VALS):
            for ki, (kn, _a, _b) in enumerate(IVS):
                v = F[iy, ki, vi]
                ca, cb_, dv, pm, na, nb = two_diff(v, lab[iy], wk, kind)
                halves = []
                for hp in (0, 1):
                    mh = E["part"][iy] == hp
                    halves.append(plain_diff(v[mh], lab[iy][mh], kind) if mh.any() else np.nan)
                sel = np.isfinite(dv) and np.isfinite(pm) and abs(dv) > pm and all(np.isfinite(x) and x != 0 and (x > 0) == (dv > 0) for x in halves)
                if sel:
                    picked.append((vi, ki, 1.0 if dv > 0 else -1.0, dv, pm))
                vc = Fc[iy, ki, vi]
                pair = np.isfinite(v) & np.isfinite(vc)
                ea, ec = center(v[pair], kind), center(vc[pair], kind)
                dc = ea - ec if pair.any() else np.nan
                pmc = boot_pm(wk[pair], lambda ii: center(v[pair][ii], kind) - center(vc[pair][ii], kind)) if pair.sum() >= ROW_MIN else np.nan
                md.append("| %s | %s | %s (%d) | %s (%d) | %s ± %s | %s · %s | %s | %s | %s (%d) | %s ± %s |" % (
                    vn, kn, show(ca, kind), na, show(cb_, kind), nb, show(dv, kind, True), show(pm, kind).lstrip("+") if np.isfinite(pm) else "-",
                    show(halves[0], kind, True), show(halves[1], kind, True), "○" if sel else "", show(ea, kind), show(ec, kind), int(pair.sum()),
                    show(dc, kind, True), show(pmc, kind) if np.isfinite(pmc) else "-"))
        # ---- 표 ②
        md += ["", "**표 ② 앞으로 — 표 ① 에서 고른 값(%d개)으로 출발 사건을 3분의 1씩 나눠 ±5%% 먼저의 (오름 − 내림). 경계는 이번 1년의 것을 그 전 해 · 새 날짜에도 그대로 쓴다**" % len(picked), ""]
        if not picked:
            md += ["고른 값이 없다.", ""]
        else:
            md += ["| 값 · 구간 | 이어짐 쪽이 | 경계 | 값 있는 사건 ÷ 사건: 이번 1년 · 그 전 해 | 아래 / 가운데 / 위: 사건 · (오름 − 내림) (이번 1년) | 방향 맞춘 (위 − 아래) %p: 이번 1년 ± | 앞 절반 | 뒤 절반 | **그 전 해** (아래 / 가운데 / 위: 사건 · 값) | 새 날짜(참고) (위 · 아래 사건) | ±3 / ±7 / ±10%: 이번 1년 → 그 전 해 | 판정 |",
                   "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        ia, ipr = np.flatnonzero(gm), np.flatnonzero(gp)
        for vi, ki, sgn, dv, pm in picked:
            vk, vn, kind = VALS[vi]
            v_all = F[ia, ki, vi]
            cuts = tercile_cuts(F[iy, ki, vi])
            ter = tercile_of(v_all, cuts, kind)
            prt = E["part"][ia]
            wka = E["week"][ia]
            s_all = sc[MAIN_X][ia]
            my = prt < 2
            nb3 = [int((my & (ter == b)).sum()) for b in ((0, 2) if kind == "r" else (0, 1, 2))]
            d1 = tercile_gap(s_all, ter, my, sgn)
            sub = np.flatnonzero(my)
            p1 = boot_pm(wka[sub], lambda ii: tercile_gap(s_all[sub][ii], ter[sub][ii], np.ones(len(ii), dtype=bool), sgn))
            df, db, dn = tercile_gap(s_all, ter, prt == 0, sgn), tercile_gap(s_all, ter, prt == 1, sgn), tercile_gap(s_all, ter, prt == 2, sgn)
            tp = tercile_of(Fp[ipr, ki, vi], cuts, kind) if len(ipr) else np.zeros(0, dtype=np.int8)
            allp = np.ones(len(ipr), dtype=bool)
            dpr = tercile_gap(scp[MAIN_X][ipr], tp, allp, sgn, n_min=PRIOR_MIN) if len(ipr) else np.nan
            vd = verdict(nb3, df, db, dpr) if g != 0 else "참고(1 ~ 30위)"
            cells = " / ".join("%d · %s" % (int((my & (ter == b)).sum()), pp(float(s_all[my & (ter == b)].mean())) if (my & (ter == b)).any() else "-") for b in (0, 1, 2))
            cells_p = " / ".join("%d · %s" % (int((tp == b).sum()), pp(float(scp[MAIN_X][ipr][tp == b].mean())) if (tp == b).any() else "-") for b in (0, 1, 2)) if len(ipr) else "-"
            other = " / ".join("%s → %s" % (pp(tercile_gap(sc[x][ia], ter, my, sgn)), pp(tercile_gap(scp[x][ipr], tp, allp, sgn, n_min=PRIOR_MIN)) if len(ipr) else "-") for x in (0.03, 0.07, 0.10))
            have = "%s ÷ %s · %s" % (fmt(int(np.isfinite(v_all[my]).sum())), fmt(int(my.sum())),
                                     ("%s ÷ %s" % (fmt(int(np.isfinite(Fp[ipr, ki, vi]).sum())), fmt(len(ipr)))) if len(ipr) else "-")
            shown = (OVER + " — " + OVER_NOTE) if vd == OVER else vd
            md.append("| %s · %s | %s | %s | %s | %s | %s | %s | %s | **%s** (%s) | %s (%d · %d) | %s | %s |" % (
                vn, IVS[ki][0], "큼" if sgn > 0 else "작음", "켜짐 / 꺼짐" if kind == "r" else "%s · %s" % (show(cuts[0], kind), show(cuts[1], kind)), have, cells,
                ppm(d1, p1), pp(df), pp(db), pp(dpr), cells_p, ("%+.2f" % (100 * dn)) if np.isfinite(dn) else "-", int(((prt == 2) & (ter == 2)).sum()), int(((prt == 2) & (ter == 0)).sum()),
                other, shown))
            if g != 0:
                summary.append((GROUPS[g], vn, IVS[ki][0], vd))
                if vd == OVER:
                    passed.append((g, vi, ki, sgn, cuts))
        md.append("")
    ok = [s for s in summary if not s[3].startswith("탈락")]
    n_pass = sum(1 for s in ok if s[3] == OVER)
    head = ["### 미리 정한 차이 기준에 댄 결과 (31 ~ 100위 · 그 밖)", "",
            "차이 기준(고문 판정 12/12 ③ F + ④ D) = 표 ② 에서 방향을 맞춘 (위 − 아래 3분의 1)의 차이가 이번 1년 두 절반과 그 전 해 모두에서 10%p 이상, 3분의 1 마다 이번 1년 사건 100 이상. 새 날짜는 참고 열이다.",
            "**기준을 넘은 값은 사는 조건이 아니다.** 뒤에 꺾임이 많은 출발을 가르는 쪽이라 '피하는 조건' 으로만 적고 규칙 후보로 올리지 않는다(고문 판정 12/14 ② C · E).", "",
            "표 ① 에서 고른 값 %d개 가운데 차이 기준을 넘은 것 %d, 보류 %d. %s" % (len(summary), n_pass, sum(1 for s in ok if s[3].startswith("보류")),
                                                        ("→ " + " / ".join("%s · %s · %s — %s" % s for s in ok)) if ok else ""),
            "고른 값마다: " + (" / ".join("%s · %s · %s — %s" % s for s in summary) if summary else "없음") + ".", ""]
    chk = np.zeros(3, dtype=np.int64)
    for g in (1, 2):
        idx, ip = np.flatnonzero(E["g"] == g), np.flatnonzero(Ep["g"] == g)
        chk += np.array(screen_count(F[idx], sc[MAIN_X][idx], E["part"][idx], E["week"][idx], BOOT, Fp[ip], scp[MAIN_X][ip]))
    cal = shuffle_calibration(F, sc[MAIN_X], E, Fp, scp[MAIN_X], Ep)
    head += ["**눈금 — 결과를 섞어 같은 절차를 되풀이한 것(기준은 그대로).** 값 112개(무리 둘 × 구간 8 × 값 7)를 훑어 고르고 같은 사건으로 표 ② 를 내므로, 아무 이어짐이 없어도 고른 값은 나온다.",
             "결과(±5%% 먼저의 점수)를 사건끼리 섞어 값과의 이어짐을 끊고 고르기 · 판정을 %d번 되풀이했다(그 안의 ± 는 %d번 다시 뽑기). 섞지 않은 것을 같은 함수로 세면 고른 값 %d · 기준을 넘음 %d · 보류 %d 다." % (
                 N_PERM, BOOT_PERM, chk[0], chk[1], chk[2]), "",
             "| 섞는 법 | 고른 값 수(평균) | 기준을 넘은 수(평균) | 기준을 넘은 것이 하나라도 나온 횟수 |", "|---|---|---|---|"]
    for mode, rows in cal.items():
        a = np.array(rows)
        head.append("| %s | %.1f | %.2f | %d / %d |" % (mode, a[:, 0].mean(), a[:, 1].mean(), int((a[:, 1] >= 1).sum()), len(a)))
    head += ["", "'열 안' 은 이번 1년끼리 · 새 날짜끼리 · 그 전 해끼리 섞은 것, '주 안' 은 같은 무리 · 같은 7일 묶음 안에서만 섞은 것이다(주마다의 장세가 남으므로 더 엄하다).", ""]
    if passed:                                                          # 기준을 넘은 값을 다른 무리에 같은 경계로 대 본다(참고)
        head += ["**참고 — 기준을 넘은 값을 다른 무리에 같은 경계로 대 본 것(결과를 본 뒤 더한 것).** 방향 맞춘 (위 − 아래) %p, ±5% 먼저.", "",
                 "| 값 · 구간 (기준을 넘은 무리) | 대 본 무리 | 이번 1년: 아래 / 가운데 / 위 사건 · (오름 − 내림) | 이번 1년 | 앞 절반 | 뒤 절반 | 그 전 해 (아래 / 가운데 / 위: 사건 · 값) |", "|---|---|---|---|---|---|---|"]
        for g, vi, ki, sgn, cuts in passed:
            kind = VALS[vi][2]
            for g2 in (1, 2):
                if g2 == g:
                    continue
                ia, ipr = np.flatnonzero(E["g"] == g2), np.flatnonzero(Ep["g"] == g2)
                ter, tp = tercile_of(F[ia, ki, vi], cuts, kind), tercile_of(Fp[ipr, ki, vi], cuts, kind)
                s_all, s_p, prt = sc[MAIN_X][ia], scp[MAIN_X][ipr], E["part"][ia]
                my = prt < 2
                c1 = " / ".join("%d · %s" % (int((my & (ter == b)).sum()), pp(float(s_all[my & (ter == b)].mean())) if (my & (ter == b)).any() else "-") for b in (0, 1, 2))
                c2 = " / ".join("%d · %s" % (int((tp == b).sum()), pp(float(s_p[tp == b].mean())) if (tp == b).any() else "-") for b in (0, 1, 2))
                head.append("| %s · %s (%s) | %s | %s | %s | %s | %s | %s (%s) |" % (
                    VALS[vi][1], IVS[ki][0], GROUPS[g], GROUPS[g2], c1, pp(tercile_gap(s_all, ter, my, sgn)), pp(tercile_gap(s_all, ter, prt == 0, sgn)), pp(tercile_gap(s_all, ter, prt == 1, sgn)),
                    pp(tercile_gap(s_p, tp, np.ones(len(ipr), dtype=bool), sgn, n_min=PRIOR_MIN)), c2))
        head.append("")
    md = md[:n_head] + head + md[n_head:]
    (OUT / "onset_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:16]))


if __name__ == "__main__":
    step = sys.argv[1]
    if step == "h1p":
        step_h1p(Path(sys.argv[2]), Path(sys.argv[3]))
    elif step == "need":
        step_need(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]), set(int(x) for x in sys.argv[5].split(",")))
    elif step == "fetch":
        from box_buy_wide_1y import step_fetch
        step_fetch(Path(sys.argv[2]), Path(sys.argv[3]), need_name="need_onset.json", dest_name="uptrade_onset")
    elif step == "flows":
        from box_vol_side_1y import step_flows
        step_flows(Path(sys.argv[2]), Path(sys.argv[3]), subs=("uptrade_onset",), name="hour_flows_prior.npz")
    elif step == "run":
        main(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]), Path(sys.argv[5]))
