#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""ob_cause — 떨어진 까닭까지 보고 손절했으면, 사기 직전의 모습을 보고 골라 샀으면, 지정가로 샀으면 얼마였을지를 적는다(기록만).
**주문 코드가 없고, 매매 프로그램은 이 파일을 부르지 않는다.** 탐지기(ob_probe)가 4시간이 끝난 신호마다 체결을 다 받은 뒤에 셈해 한 줄로 적고, 아침 글에 붙일 줄을 09:00 앞에 적어 둔다.

왜 있나 (제3세션 2026-12-30 낮, 그날의 9시 글을 보고)
  "손실을 절반까지 줄이는 데는 성공했지만 승률이 무너졌습니다. 반등할 종목까지 너무 많이 팔고 있습니다." 앞의 손실 쪽 넷은 값의 움직임만, g8 · g4 는 호가 점수만 보았다. 그래서 "가격 하락의 원인까지 확인하는
  손절 방식" 을 모의로 견줘 보자고 했다. 이익 쪽과 마지막 −1% 손절은 지금 그대로 둔다. 함께 낸 조건(−0.5% 손실 · 15초 지속 · 양쪽 호가 동반 하락)도 같이 잰다 — 그 조건은 이 편지에서 처음 받았다.

무엇을 재나: 산 신호와 사지 않은 신호를 산 셈 치고(ob_paths 와 같다. 급등 · 호가 차이로 거른 것은 빼고), 지금의 법(−1% · 꺾임 · 4시간)에 아래를 더해 판다. 판 뒤 신호가 켜져 있으면 다시 산다.
  cut     **내려앉으면** 바로 판다: 매수 1호가가 산 값에서 0.5% 넘게 내려왔고, 매수 1호가도 매도 1호가도 산 때보다 낮고(한쪽만 비어 생긴 틈이 아니다), 그대로 15초가 지났다. 그 사이를 못 읽었으면 다시 센다.
  cause   거기에 **무너진 표시 다섯 가운데 셋 이상**이 켜져 있을 때만 판다. 셋이 될 때까지는 지금처럼 둔다(그러다 −1% 가 되면 판다). 모두 직전 60초를 산 때와 댄다:
    bid   매수벽이 줄고 안 차오름: 매수 15단 잔량의 60초 평균이 사기 앞 60초 평균의 THIN 배 밑. 한순간이 아니라 60초의 평균이라, 줄었다가 다시 찬 것은 켜지지 않는다.
    ask   매도 물량이 쌓임: 매도 15단 잔량의 60초 평균이 사기 앞 60초 평균의 THICK 배 위(매도 1호가는 이미 산 때보다 낮다).
    hit   파는 체결이 많음: 60초 동안 판 쪽이 먼저 낸 체결 금액이 산 쪽의 HIT 배 넘고, 사기 앞 30분의 1분 평균보다도 많다.
    low   고점 · 저점이 계속 낮아짐: 잇따른 1분 셋에서 매수 1호가의 고점도 저점도 앞 1분보다 낮다. 한 번 뚝 떨어지고 멈춘 것은 켜지지 않는다.
    lone  혼자 더 내림: 산 뒤 움직인 %(1호가의 가운데)가, 산 때 함께 살 수 있었지만 신호가 없던 종목들(ob_paths 의 others)의 평균보다 LONE %p 넘게 아래.
  모르는 것(읽은 것이 LEAST 번이 안 된다 · 견줄 종목이 없다)은 켜지지 않은 것으로 친다. 그때까지 알 수 있던 것만 본다: 체결은 끝난 5초 칸만, 다른 종목은 마지막 1분의 것까지.
  실제로 쓰려면 매매 프로그램이 체결도 읽어야 한다(지금은 호가와 현재가만 읽는다).

재기 전에 정한 것(2026-12-30 14시. 이 셈의 결과는 아무도 보지 않은 때다)
  으뜸은 하나다: **표시 셋으로 지금보다 먼저 판 것들의, 그때 판 것 − 지금처럼 둔 것(한 번 평균).** 다시 사는 것까지 넣은 하루 손익, 표시마다의 차이, 끝내 −1% 에 간 비율(잃을 것을 알아보나)은 참고다.
  12/30 15:00 KST(CAUSE_FROM)부터 산 것 가운데 4시간을 끝까지 보았고 체결을 다 받았고 다른 종목의 값이 1분마다 적힌(이 판부터) 것만 센다. 말하는 기준은 ob_paths 와 같다(14일 · 30번 · 오차의 세 배).
  0.5% 와 15초는 제3세션의 것이고, 나머지는 쓰기 세션이 정했다(셋 = "동시에 나타나는지" 를 다섯의 반 넘게로 읽었다). 결과를 보고 고른 것이 아니다. THIN 과 THICK 은 잔량이 평소 얼마나 출렁이는지로만 정했다: 같은 날
  13시에 살 만한 42종목의 공개 호가를 13분 동안 읽으니, 매수가 많고 매도가 적던 때(사는 신호가 켜지는 모습)에서 8분 뒤 매수 잔량이 0.8배 밑인 것이 21%, 매도 잔량이 1.25배 위인 것이 23% 였다(아무 때나 재면
  12% · 15%). 다섯에 한 번쯤 켜지게 한 것이고, 값이 어느 쪽으로 갔는지는 보지 않았다.
  여기서 무엇이 나와도 저절로 바뀌지 않는다.

미리 아는 것
  호가 점수가 나쁜 채로 이어지면 파는 것(g8)은 12/30 아침까지 신호 580번에서 한 번 평균을 ±0.02%p 밖에 바꾸지 못했다. 새로운 것은 체결의 방향, 다른 종목과의 차이, 그리고 여럿이 함께 켜지는지다.
  −0.5% 에서 팔면 수수료와 밀린 값까지 −0.7% 안팎이다. 지금의 한 번 평균(이길 때 +0.6% · 질 때 −1.2% · 이김 52%)에서 끝내 질 것만 하나도 틀리지 않고 골라내도 본전 언저리다: 이것만으로 남지는 않는다.
  지어낸 시장으로 본 셈의 됨됨이(진짜 시세가 아니다): 방향이 없는 걸음 1,280번에서 으뜸은 −0.01%p(오차 0.03)로 0 이고 표시의 수와도 상관없었다. 절반이 잔량 · 체결과 함께 정말 무너지는 시장 1,280번에서는 +0.22%p(오차 0.02),
  무너진 표시가 셋 이상인 것에서 +0.29, 0 ~ 1개인 것에서 +0.18 이었다. 없는 것을 지어내지 않고 있으면 찾아낸다는 뜻일 뿐이다. 그런 시장에서도 다시 사는 것까지 넣은 하루 손익은 지금과 다르지 않았다.

산 직후부터 (제3세션 2026-12-30 밤, 사용자의 뜻을 다시 적어 준 글)
  "매수한 순간부터 상승할 힘이 있는지를 감시하고, 상승하지 못하면서 하락 징후가 나타나면 손실이 커지기 전에 매도하자." cause 는 −0.5% 까지 내려와 15초를 기다린 뒤에야 본다. 그 조건을 뺀 것을 따로 잰다.
  stall   산 지 SOON(15)초부터 읽을 때마다, **오르지 못하고 있고**(1호가의 가운데가 산 때보다 RISE(0.1%) 넘게 위가 아니다) 무너진 표시 다섯 가운데 **셋 이상**이 켜져 있으면 판다. 얼마나 잃고 있는지는 보지 않는다. "15초 동안
          오르지 않았다는 이유만으로 매도하지는 않습니다." 이익 쪽 · −1% · 4시간은 지금 그대로다.
    표시는 **산 뒤에 읽은 것만** 사기 앞과 댄다(산 지 1분이 안 됐으면 산 때부터 지금까지). cause 처럼 직전 60초를 그대로 보면 산 지 15초에는 그 넷 가운데 셋이 사기 앞의 것이다.
      bid · ask   산 뒤(길어야 60초)의 평균을 사기 앞 60초의 평균과 댄다. 산 지 1분까지는 YOUNG(0.93배 밑 · 1.08배 위), 그 뒤로는 위와 같다(0.8배 · 1.25배).
      hit         산 뒤(길어야 60초) 파는 체결이 사는 체결의 HIT 배 넘고, 사기 앞 30분의 같은 길이 평균보다도 많다.
      low         산 뒤(길어야 3분)에 읽은 것을 차례대로 셋으로 똑같이 나누면 토막마다 고점도 저점도 앞 토막보다 낮다. 산 지 15초면 세 번 잇달아 내린 것이다.
      lone        위와 같다. 사고 1분이 되기 앞에는 다른 종목의 값이 아직 없어 0 으로 본다.
  몇 초 만에 오르나   산 뒤 처음으로 1호가의 가운데가 산 때보다 0.1% 위 · 0.1% 아래가 된 초, 그때 팔아도 수수료를 빼고 손해가 없는 초(방향과 실제로 팔 수 있는 값을 따로 본다). 5초마다 읽으므로 더 잘게는 모른다.
          이긴 것 · 진 것은 지금의 법으로 끝까지 둔 결과로 가른다. **그 표만으로 '몇 초 안에 못 오르면 판다' 고 정하면 안 된다**: 방향이 없는 지어낸 시장에서도 이긴 것이 먼저 오른 것으로 나온다(5분 안에 오른 것이
          이긴 것의 67% ↔ 진 것의 46%). 이긴 것을 나중에 골라 놓고 거꾸로 보기 때문이다. 정할 수 있는 것은 '그때까지 못 오른 것을 지금처럼 두면 ↔ 그때 팔면' 쪽이다(그 시장에서는 둘이 같다).
  재기 전에 정한 것(2026-12-30 밤 11시 반. 산 뒤 몇 초의 값은 아무도 세어 보지 않은 때다)
    으뜸은 하나다: **stall 로 지금보다 먼저 판 것들의, 그때 판 것 − 지금처럼 둔 것(한 번 평균).** 다른 시각(5초 ~ 5분), 표시가 둘 · 넷이면, 하루 손익, 새 신호에만 다시 사기는 참고다.
    12/31 09:00 KST(SOON_FROM)부터 산 것만 센다. 빼는 것과 말하는 기준은 위와 같다. 15초는 사용자와 제3세션의 것이고(제3세션: "15초라는 숫자도 일단 가설입니다"), 0.1% 는 제3세션이 함께 준 셈(entry_timing.py)의 것이다.
    YOUNG 은 잔량만 보고 정했다: 위의 13분치 잔량에서, 매수가 많고 매도가 적던 때의 15 ~ 60초 뒤에 매수 잔량이 0.8배 밑인 것도 매도 잔량이 1.25배 위인 것도 3 ~ 4% 뿐이다 — 같은 문턱이면 첫 1분은 보지 않는 것과 같다.
    0.93배 · 1.08배면 다섯에 한 번쯤이다. 여기서 무엇이 나와도 저절로 바뀌지 않는다. 결과를 보고 15초나 셋을 바꾸면 그날부터 다시 센다.
  미리 아는 것(지어낸 시장이다. 진짜 시세가 아니다)
    방향이 없는 걸음 1,280번에서 으뜸은 −0.04%p(오차 0.04)로 0 이다. 절반이 산 지 1분 안에 잔량 · 체결과 함께 정말 무너지는 시장 1,920번에서는 +0.51%p(오차 0.02)로 cause(+0.30)보다 크다: 있으면 더 일찍 알아본다.
    **그런데도 하루 손익은 나아지지 않았다**(지금 그대로 −461원 ↔ −511원). 판 뒤에도 신호가 켜져 있으면 곧 다시 사서 하루 23번이 37번이 되고, 그때마다 호가 차이와 수수료를 또 낸다. 손해 보고 판 종목을 새 신호에만 다시 샀을 때
    그 시장의 하루가 덜 나빴다(−319원). 그래서 아침 글에도 둘을 함께 낸다: 빨리 파는 법은 어떻게 다시 사느냐와 따로 정할 수 없다.

언제 셋이 됐나 (제3세션 2026-12-31 오전 "하락 징후의 개수와 발생 시점을 함께 분석한다")
  cause 와 stall 로 먼저 판 것을 두 번 나눠 본다: 표시를 **처음 본 때에 이미 셋이던 것 ↔ 나중에 셋이 된 것**, 판 때까지 산 때보다 0.1% 위로 **한 번도 못 오르고 판 것 ↔ 올랐다 내려와서 판 것.** 처음 본 때는 cause 면 처음 내려앉은 때,
  stall 이면 산 지 15초다. 표에는 처음 내려앉은 때(산 지 1분 안 · 5분 안 · 그 뒤)와 그때 켜진 표시의 수를 함께 놓은 것도 낸다. 새 으뜸은 없다: 으뜸 둘이 어디서 나오는지 보는 것이고 모두 참고다.
  cause 쪽은 12/31 12:00 KST(NOON)부터 산 것으로만 나눈다. 이 물음이 그 앞의 것을 보고 나왔기 때문이다: 12/30 밤의 151번에서 내려앉을 때 이미 셋이던 7번은 한 번에 +0.09%p, 나중에 셋이 된 29번은 되짚어 보면 −0.12%p 였다.
  7번과 29번이면 그만한 차이(0.21%p)는 우연으로도 나온다(오차 하나가 0.33%p 쯤이다). stall 쪽은 아무도 결과를 보지 않아 SOON_FROM 부터 나눈다.

사기 직전의 모습 (사용자 12/28 "오르지도 못할 걸 사는 것 같다", 제3세션 12/30 밤 "다음 연구의 최우선")
  간 것과 못 간 것이 사기 직전에 어떻게 달랐나. 제3세션이 붙인 조건 둘을 지킨다: "실제 매도 시점과 무관하게 고정된 관찰 시간으로 고점을 측정하고 미래 정보를 진입에 사용하지 않는다."
  간 것    산 뒤 4시간 안에 **−1%(손절)보다 먼저 +0.5%(수수료를 빼고)에 간 것.** 언제 팔았는지와 상관없다. −1% 에 먼저 가면 어떤 법으로 팔아도 거기서 끝나므로 그 뒤에 오른 것은 치지 않는다.
           고점만으로 가르면 그저 많이 흔들리는 종목이 간 것에 몰린다. 5 · 30 · 60 · 240분 안의 고점도 저마다 적는다(high).
  본 것    살 때 이미 읽은 것만 본다(신호를 낸 그 읽기까지, 체결은 그때까지 끝난 5초 칸까지. 체결이 늦게 확인된 매수는 확인할 때까지의 호가가 섞여 있었다 — 제3세션 2027-01-01. 이제 주문을 낸 읽기에서 끊고,
           사는 쪽의 표들은 그런 매수를 따로 센다: 같은 신호가 그 읽기에 '안 산 신호' 로도 적혀 있다). 직전 10 · 30 · 60 · 300초의 변화(값 · 매수 잔량 · 매도 잔량 · 산 쪽과 판 쪽의 체결), 매수벽이 버틴 시간, 시장과의 차이(1분 · 30분),
           호가 차이와 호가 한 칸의 크기. 잔량은 10초(두 번 읽은 것) 평균끼리 댄다.
  힘 표시 다섯   무너진 표시 다섯과 짝이 되게, 제3세션이 적어 준 것을 하나씩 옮겼다:
    stand   매수벽이 버팀: 5분 동안 매수 15단 잔량의 가장 적었던 때가 가장 많았던 때의 0.8배를 넘는다. 갑자기 생긴 벽도 무너지고 있는 벽도 아니다. 버틴 시간 = 지금부터 거꾸로, 그 폭이 지켜진 데까지.
    fill    맞고도 다시 참: 5분 동안 파는 체결이 평소(직전 30분의 평균)보다 많았는데, 매수 잔량이 5분 전보다 줄지 않았다.
    hold    받아내며 안 밀림: 1분 동안 파는 체결이 평소보다 많았는데, 매수 1호가가 1분 전보다 낮지 않다.
    eaten   매도벽이 먹힘: 매도 잔량이 5분 전보다 10% 넘게 줄었고, 그동안 산 쪽이 먼저 낸 체결이 줄어든 금액보다 많다(걷어 간 것만으로 준 것이 아니다).
    ahead   시장보다 셈: 직전 30분 동안 모든 종목의 가운데값보다 더 올랐거나 덜 내렸다.
  재기 전에 정한 것(2026-12-31 새벽 1시. 셀 것이 아직 하나도 쌓이지 않은 때다)
    으뜸은 하나다: **힘 표시가 셋 이상인 것 − 그 밖의 것, 지금의 법으로 팔았을 때의 한 번 평균(수수료를 뺀 값).** 간 것과 못 간 것의 가운데값, 표시마다의 차이, 그것만 골라 샀으면 하루에 얼마인가(다시 살 때도 본다)는 참고다.
    12/31 09:00 KST(SOON_FROM)부터 산 것만 센다. 빼는 것과 말하는 기준은 위와 같다(두 무리가 저마다 14일 · 30번).
    0.8배 · 5분 · 10% 는 잔량만 보고 정했다: 위의 13분치 잔량에서, 매수가 많고 매도가 적던 때에 5분 버틴 것이 55%, 매도 잔량이 5분 전보다 10% 넘게 준 것이 33% 였다. 값이 어디로 갔는지는 보지 않았고, 체결이 드는 셋은 얼마나
    자주 켜질지 모르는 채로 정했다. (stand 는 처음에 '지금의 0.8배 밑으로 내려간 적이 없다' 로 적었다가 지어낸 시장에서 바꿨다: 줄어드는 벽은 앞의 것이 늘 지금보다 많아서, 무너지고 있을 때 오히려 다 켜졌다.)
  읽을 때 조심할 것
    간 것과 못 간 것으로 가른 가운데값은 **살 때는 모르는 결과로 나눈 것이라 그대로는 사는 조건이 아니다.** 쓸 수 있는 것은 으뜸처럼 살 때 아는 것으로 나눠 그 뒤를 견준 것뿐이다.
    호가 차이는 저절로 다르게 나온다: 넓게 벌어진 종목은 산 순간 그만큼 밑에서 시작해 +0.5% 가 멀고 −1% 가 가깝다. 비용이지 힘이 아니라서 힘 표시에는 넣지 않았다.
    그것만 골라 사면 산 수가 줄어 비용이 준다. 아무것도 모르는 조건이라도 하루 손해는 준다(ob_paths 의 '사는 조건' 과 같다): 한 번 평균과 함께 읽는다.
    스물 몇 가지를 늘어놓았으니 한둘은 우연으로도 좋아 보인다.
  미리 아는 것
    고문이 12/16 에 닷새치 녹화로 잰 것(records.md '호가 목록 2차')에서는 다시 참도 받아냄도 오름으로 이어지지 않았고, 4시간으로 보면 오히려 덜 올랐다. 그때 본 것은 30분 ~ 12시간에 걸친 것이고 아무 때나 잰 것이다.
    여기서 보는 것은 신호가 켜진 때의 직전 5분이다: 아직 재지 않은 자리이지만, 좋게 나올 것이라고 볼 근거는 없다.
    보이는 것은 위아래 15단의 합뿐이다. 값이 움직이면 15단이 덮는 자리도 옮겨 가므로, 벽 하나가 먹혔는지 걷혔는지를 똑똑히 가르지는 못한다.
    지어낸 시장으로 본 셈의 됨됨이(진짜 시세가 아니다): 사기 앞의 모습과 뒤의 값이 상관없는 걸음 1,200번에서 으뜸은 +0.01%p(오차 0.06)로 0 이고, 표시의 수와도 상관없었다. 같은 시장에서 호가 차이는 간 것 0.16 ↔ 못 간 것 0.19% 로 갈렸다 —
    위에 적은 대로 저절로 생기는 차이다. 사기 앞에 받아내고 다시 찬 것일수록 정말 더 오르는 시장 800번에서는 으뜸이 +0.90%p(오차 0.09)였다. 있으면 찾아낸다는 뜻일 뿐이다.

호가 차이와 5분 저점을 함께 (제3세션 2026-12-31 오전 "호가 차이 0.2% 이내와 5분 저점 유지의 결합 효과도 탐색 대상으로 검토한다" → [탐색])
  tight · low 는 ob_paths 의 '사는 조건' 그대로다: 살 때의 호가 차이가 0.2% 안이다 · 직전 5분의 가장 낮은 매수 1호가가 그 앞 5분의 것보다 낮지 않다. both 는 둘 다 맞는 분에만 산다(다시 살 때도 본다). 파는 법은 지금 그대로다.
  재기 전에 정한 것(2026-12-31 11시. 둘을 겹친 것은 아무도 보지 않은 때다)
    으뜸은 하나다: **호가 차이가 맞는 신호 가운데 저점도 맞는 것 − 저점이 깨진 것, 지금의 법으로 팔았을 때의 한 번 평균.** 겹치는 것이 뜻이 있으려면 호가 차이만 볼 때보다 저점이 보태는 것이 있어야 한다.
    네 무리의 평균과, 맞는 분에만 샀으면 하루에 얼마인가는 참고다. 12/31 12:00 KST(NOON)부터 산 것만 센다. 빼는 것과 말하는 기준은 위와 같다.
  미리 아는 것
    12/31 아침까지 514번에서 호가 차이가 맞는 것은 한 번에 −0.18%(아닌 것 −0.26%), 저점이 맞는 것은 −0.19%(아닌 것 −0.30%)였다. 둘 다 오차 안이고, 저점은 앞부분(12/30 아침까지)에서는 낫지 않았다. 그 514번은 여기서 세지 않는다.
    좁은 것이 나은 까닭은 거의 비용이다: 벌어진 만큼을 사는 순간 낸다. 으뜸은 좁은 것끼리 대는 것이라 비용과 상관없다(방향이 없는 지어낸 시장 1,560번에서 +0.05%p, 오차 0.06 으로 0 이다).

산 쪽 힘이 늘고 있나 · 둘 다 어긋난 것만 거르기 (제3세션 2027-01-01 낮 → [탐색]. 1/1 아침 글의 223번에서 나온 실마리 둘을 새 날짜로만 센다)
  turn     **산 쪽 몫이 늘고 있을 때만 산다**: 직전 60초의 체결 금액 가운데 산 쪽의 몫이, 그 앞 240초의 것보다 크다. 둘 가운데 하나라도 체결이 없으면 모른다.
  either   **호가 차이가 0.2% 를 넘으면서 5분 저점도 낮아진 것만 사지 않는다.** 하나만 어긋났으면 산다. 위의 both(둘 다 맞아야 산다)와는 따로 센다. 넓은데 저점을 모르면 어긋났다고 하지 않고 산다.
  모르는 것은 견줄 때 어느 쪽에도 넣지 않고 수만 적는다. 다시 살 때도 본다. 파는 법은 지금 그대로다.
  재기 전에 정한 것(2027-01-01 낮. 이 글의 커밋이 CLUE_FROM 보다 앞이다: 세는 것은 아직 하나도 없었다)
    으뜸은 물음마다 하나, 둘이다: **늘고 있던 것 − 아닌 것(줄었거나 그대로)**, **남긴 것 − 거른 것.** 어느 것이나 처음 신호를 지금의 법으로 팔았을 때의 한 번 평균이다.
    −1% 보다 먼저 +0.5% 에 간 비율, 지금의 몇 % 만큼 사게 되나, 자리 셋에 차례로 사 본 하루(다시 산 것까지)는 함께 적는 참고다.
    1/1 15:00 KST(CLUE_FROM)부터 산 것만 센다. 빼는 것과 말하는 기준은 위와 같다.
  미리 아는 것
    12/31 14시 ~ 1/1 05시의 223번에서 1분 산 쪽 몫은 간 것 46 ↔ 못 간 것 38%, 둘 다 어긋난 73번은 한 번에 −0.81%(간 것 27%) ↔ 나머지 150번 −0.40%(간 것 45%)였다. 보고 고른 것이라 새 날짜에서는 줄어들기 쉽다.
    지금의 법은 이길 때 +0.6%, 질 때 −1.2% 안팎이라 본전이 되려면 셋에 둘은 이겨야 한다. 150번의 모습이 그대로 이어져도 손해가 주는 것이지 남는 것은 아니다.

지정가로 샀으면 (쓰기 세션 2026-12-31 아침의 물음, 제3세션 그날 오전 "지정가 매수 비교는 기록으로 진행한다. 실주문 규칙에 적용하기 전 독립 검증한다")
  지금은 매도 1호가에 바로 산다: 산 순간 호가 차이만큼 밑에서 시작한다. 매수 1호가에 걸고 기다리면 그만큼 아끼지만, 오르는 것은 놓치고 내려오는 것만 체결되기 쉽다. 어느 쪽이 큰지를 잰다.
  신호가 켜져 있는 분마다 그때의 매수 1호가에 6,000원(OURS)을 걸고 WAIT(60초. 그림자의 지정가 장부, ob_pilot 의 maker 와 같다) 안에 안 되면 거둔다. 그때도 켜져 있으면 그 분의 매수 1호가에 다시 건다. 산 뒤에 파는 법은 지금 그대로다.
    limit   매도 1호가가 우리 값까지 내려왔거나 우리 값보다 싸게 체결된 것이 보였을 때만 산 것으로 친다. 우리 앞의 줄이 아무리 길었어도 체결됐을 때다 — 가장 나쁘게 본 것.
    front   우리가 줄의 맨 앞에 서 있었던 셈. 위에 더해, 매수 1호가가 우리 값인 동안 판 쪽 체결이 6,000원 쌓여도 산 것으로 친다 — 가장 좋게 본 것. 우리 앞에 줄이 얼마나 있었는지는 적혀 있지 않아 참값은 이 둘 사이로만 안다.
    chase   limit 과 같은데 60초 안에 안 되면, 그 분에도 신호가 켜져 있을 때 지금처럼 바로 산다.
  재기 전에 정한 것(2026-12-31 11시. 지금의 매수 규칙으로 잰 것은 아무도 보지 않은 때다)
    으뜸은 하나다: **신호 때 건 것이 limit 으로 체결된 것들을 그 값에 사서 지금의 법으로 판 한 번 평균 − 모든 신호를 지금처럼 바로 산 한 번 평균.** 몇 번에 한 번 체결되나, 체결된 것 · 안 된 것을 바로 샀으면, front · chase, 하루 손익은 참고다.
    12/31 12:00 KST(NOON)부터 산 것만 센다. 빼는 것과 말하는 기준은 위와 같다.
  읽을 때 조심할 것
    수수료는 그대로다(업비트 원화 마켓은 걸어 두는 쪽도 0.05%). 아낄 수 있는 것은 호가 차이뿐이다.
    체결 안 된 것은 손해도 이익도 0 이라 하루 손해는 저절로 준다. 한 번 평균과 함께 읽는다.
    5초마다 읽은 것으로만 본다: 그 사이에 우리 값 밑까지 잠깐 내려갔다 온 것은, 마지막 체결가에 걸리지 않으면 모른다. 걸어 둔 동안 자리(동시 셋)를 차지하는 것은 세지 않아 하루 손익은 조금 좋게 보인다.
  미리 아는 것
    그때의 매수 규칙과 −2% 손절로 돌던 그림자의 지정가 장부에서 12/22 에는 10번 걸어 2번 체결돼 평균 −1.16%(바로 산 것 −0.50%), 12/24 저녁에는 130번 걸어 38번 체결돼 −0.56%(바로 산 것 −0.50 ~ −0.53%)였다. 고문의 12/17 모의에서도 앞의 줄을 다 기다리면 −0.33%,
    맨 앞이면 −0.25%, 바로 사면 −0.30% 로 거의 같았다. **지금까지의 진짜 기록에서는 아낀 것이 없다.** 여기서는 지금의 매수 규칙과 −1% 손절로, 같은 신호끼리 댄다.
    지어낸 시장(1초마다 움직이는 값 · 체결 · 우리 앞의 줄까지 넣은 것, 호가 차이 0.2%. 진짜 시세가 아니다)에서 줄까지 센 참값은 limit 과 front 사이였다. 방향이 없는 걸음 1,560번에서 으뜸은 +0.13%p(오차 0.04), 참값은 +0.20, front 는 +0.23 이다:
    아무 실력이 없어도 호가 차이를 아낀 만큼은 좋게 나온다. 신호 뒤에 정말 조금씩 오르는 시장 780번에서는 으뜸이 +0.05 로 준다(오르는 것을 놓친다). 그러니 진짜 기록의 으뜸이 0.1 에도 못 미치면, 내려오는 것만 체결된 손해가 아낀 것을 먹었다고 읽는다.

쓰기 (파일은 탐지기의 폴더에 있다: cause.jsonl 하나에 한 줄, cause.txt 아침 글에 붙일 줄)
  python3 ob_cause.py                                       지금까지 적은 것의 표
  python ob_cause.py --paths 받은폴더/paths --flow 받은폴더/flow      적어 둔 호가(paths/raw)와 체결(flow)로 처음부터 다시 셈한 표. 서버에서 말고, 내려받은 PC 에서 한다. 이 파일과 ob_paths.py · ob_pilot.py 가 한 폴더에 있으면 된다.
      그 앞에 산 것(12/28 09:00 부터)도 참고로 따로 낸다. 12/30 저녁까지는 다른 종목의 값이 1 · 5 · 15 · 30 · 60 · 240분에만 적혀 있어, lone 은 그 가운데 이미 지난 마지막 것으로 본다.
  한 줄의 꼴: out = {법: [판 초, 까닭, 수수료 뺀 %]}, again = {법: [판 뒤 바로 다시 산 것들, 손해 보고 판 뒤에는 새 신호에만 다시 산 것들]}(ob_paths 와 같다), saw = 처음 내려앉은 [초, {표시: [켜졌나, 값]}],
      after = {법: 처음 판 뒤 4시간까지 가장 높았던 매수 1호가(산 값에서 %)}, flow · rest = 체결을 다 받았나 · 다른 종목의 값이 1분마다 있나,
      rise = {up · down · even: 처음 오른 · 내린 · 본전이 된 초}, when = {산 뒤 몇 초: [실제로 읽은 초, 1호가의 가운데가 산 때보다 몇 %, 그때 팔면 순이익 %, 켜진 표시의 수(15초부터)] 또는 null(모른다)},
      tries = {표시의 수: 못 오르는 동안 그만큼 켜진 첫 [초, 그때 팔면 순이익 %]}(지금의 법으로 팔리기 앞까지만),
      before = 사기 직전의 모습: chg · bid · ask = {몇 초 앞: 값의 가운데가 그때보다 몇 % · 잔량이 그때의 몇 배}, flow = {몇 초 동안: [산 쪽 원, 판 쪽 원]}, usual = 평소 1분의 [산 쪽, 판 쪽], rel = 시장과의 차이 [1분, 30분](%p),
          spread · step = 호가 차이 · 호가 한 칸(%), low5 = 5분 저점이 그 앞 5분의 것보다 몇 % 위인가, stand = 매수벽이 버틴 초(30분까지), signs = {힘 표시: [켜졌나, 값]},
      went = [처음 +0.5%(수수료를 빼고)에 간 초, 처음 −1% 에 간 초], high = {몇 분 안: 그 안의 가장 높은 매수 1호가에 팔았으면 순이익 %}, only = 힘 표시가 셋 이상일 때만 샀으면 [처음 신호가 맞았나, 그 뒤에 산 것들](ob_paths 의 buy 와 같다),
      pick = {tight · low · both · either: 위와 같다. 처음의 것은 null 이면 모른다}(살 때의 모습이 적히지 않은 앞의 판이거나 lag 가 있으면 null), turn = 산 쪽 몫이 늘고 있을 때만 샀으면(위와 같다),
      lag = 주문을 내고 몇 초 뒤에야 체결을 확인했나(제때 확인한 것에는 없다), lim = {limit · front · chase: [신호 때 건 것이 체결됐나, 산 것들]}(산 값은 건 값이다. chase 에서 바로 산 것만 매도 1호가다).
"""
import argparse
import array
import bisect
import gzip
import json
import os
import sys
import time
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ob_paths as op  # noqa: E402  (4시간을 다시 먹이는 셈 · 파는 법 · 자리 셋에 차례로 사 보기를 그대로 쓴다)

ob = op.ob
CAUSE_FROM = op.START + 2 * 86400 + 6 * 3600                 # 12/30 15:00 KST. 이때부터 산 것으로만 센다(맨 위)
DROP, HOLD, NEED = 0.005, 15, 3                              # 내려앉았다 = 산 값에서 이만큼 밑 · 이만큼(초) 이어짐. 표시가 이만큼 켜지면 판다
WIN, LEAST, BIN = 60, 6, 5                                   # 표시가 보는 길이(초) · 그 안에 읽은 것이 이보다 적으면 모른다 · 체결 한 칸(초, ob_probe 의 FLOW_BIN)
THIN, THICK, HIT, LONE = 0.8, 1.25, 2.0, -0.5                # 표시의 문턱(맨 위)
FRESH_SEC = 75                                               # 다른 종목의 값이 이보다 오래(초) 됐으면 모른다
SIGNS = {"bid": "매수벽이 줄고 안 차오름", "ask": "매도 물량이 쌓임", "hit": "파는 체결이 많음", "low": "고점 · 저점이 계속 낮아짐", "lone": "혼자 더 내림"}
WAYS = {"base": "지금 그대로", "cut": "내려앉으면 바로", "cause": "표시가 셋 이상이면"}
SOON_FROM = CAUSE_FROM + 18 * 3600                           # 12/31 09:00 KST. 산 직후부터 보는 것(stall)과 몇 초 만에 오르나는 이때부터 산 것으로만 센다(맨 위 '산 직후부터')
SOON, RISE, YOUNG = 15, 0.001, (0.93, 1.08)                  # 산 지 이만큼(초)부터 본다 · 1호가의 가운데가 산 때보다 이만큼 위면 올랐다고 친다 · 산 지 1분까지의 THIN 과 THICK
TIMES = (5, 10, 15, 30, 60, 120, 300)                        # 산 뒤 몇 초의 모습을 적나
SOON_WAYS = {"base": "지금 그대로", "stall": "못 오르는데 표시가 셋이면"}
COURSES = ("처음부터 오름(15초 안)", "내렸다가 오름", "제자리 있다가 오름", "5분 안에 못 오르고 내림", "5분 동안 제자리")
NEEDS = {"base": None, "cut": 0, "cause": NEED, "stall": NEED}
SPANS, AVG = (10, 30, 60, 300), 10                           # 사기 몇 초 앞과 대나 · 잔량은 이만큼(초)의 평균끼리(맨 위 '사기 직전의 모습')
STAND, WALL, EATEN = 300, 0.8, 0.9                           # 매수벽이 이만큼(초) 버텼나 · 가장 적었던 때가 가장 많았던 때의 이만큼(배)은 돼야 버틴 것이다 · 매도 잔량이 5분 전의 몇 배 밑이면 줄었다고 치나
GOAL, HIGHS = 0.5, (5, 30, 60, 240)                          # 간 것 = 수수료를 빼고 이만큼(%) · 고점을 재는 길이(분)
NOON = CAUSE_FROM + 21 * 3600                                # 12/31 12:00 KST. 언제 셋이 됐나(cause) · 호가 차이와 저점(Pair) · 지정가(Limit)는 이때부터 산 것으로만 센다
PAIR = {"tight": ("tight",), "low": ("low",), "both": ("tight", "low")}      # 사는 조건: 저마다 맞아야 하는 것(ob_paths 의 FITS)
PICKS = tuple(PAIR) + ("either",)                            # 거기에, 둘 다 어긋난 것만 안 사기
CLUE_FROM = NOON + 27 * 3600                                 # 1/1 15:00 KST. 산 쪽 몫이 늘고 있을 때만(turn)과 둘 다 어긋난 것만 거르기(either)는 이때부터 산 것으로만 센다
LIMITS = ("limit", "front", "chase")                         # 지정가로 사는 법(맨 위 '지정가로 샀으면')
WAIT, OURS = ob.DEFAULTS["maker_wait_sec"], 6000.0           # 걸어 두고 기다리는 시간(초. 그림자의 지정가 장부와 같다) · 우리 주문 하나(원)
FORCE = {"stand": "매수벽 버팀", "fill": "맞고도 다시 참", "hold": "받아내며 안 밀림", "eaten": "매도벽 먹힘", "ahead": "시장보다 셈"}
ROWS, TEXT = "cause.jsonl", "cause.txt"                      # 탐지기의 폴더에 적는 것
GROUPS = ("0 ~ 1개", "2개", "3개 이상")
STAGES = ("산 지 1분 안에", "5분 안에", "그 뒤에")


# ---------------------------------------------------------------- 계산(파일 · 네트워크 없음)
class Flow(object):
    """그동안의 체결: bins = 5초 칸마다 [칸, 산 쪽 금액, 판 쪽 금액, …](ob_probe 의 flow 파일), full = 사기 30분 앞까지 다 받았나."""

    def __init__(self, bins, full):
        self.at, self.sums, self.full = [b[0] for b in bins], [(0.0, 0.0)], bool(full)
        for b in bins:
            self.sums.append((self.sums[-1][0] + b[1], self.sums[-1][1] + b[2]))

    def upto(self, sec, span):
        """sec 초까지 끝난 칸들 가운데 직전 span 초어치의 (산 쪽, 판 쪽) 금액."""
        end = int(sec // BIN)
        a, b = (self.sums[bisect.bisect_left(self.at, k)] for k in (end - span // BIN, end))
        return b[0] - a[0], b[1] - a[1]

    def sold(self, sec):
        """처음부터 sec 초까지 끝난 칸들의 판 쪽 금액."""
        return self.sums[bisect.bisect_left(self.at, int(sec // BIN))][1]


def count(saw):
    """켜진 표시의 수. 모르는 것은 켜지지 않은 것이다."""
    return sum(bool(on) for on, _value in saw.values())


class Run(op.Chain):
    """처음 산 것부터 4시간 끝까지, 지금의 법으로 팔고 다시 사기를 이어 간 것. k = 거기에 더하는 법(NEEDS). need = 볼 때가 됐을 때 켜져 있어야 파는 표시의 수, None 이면 보지 않는다(지금 그대로)."""

    def __init__(self, look, k, fresh):
        op.Chain.__init__(self, look.rules["base"], fresh)
        h = look.head
        self.look, self.k, self.need, self.lost = look, k, NEEDS[k], -1e18
        self.leg = {"sec": 0.0, "ask": h["entry"], "top": 0.0, "t_top": 0.0, "low": 1e18, "dark": None, "sig": ((h.get("sig") or {}).get("score") or 0.0, look.run or 0.0), "eye": None, "paid": h["paid"]}

    def tick(self, sec, bb, ask, blind, strong, off, sig):
        op.Chain.tick(self, sec, bb, ask, blind, strong, off, None)      # 지금의 법으로 팔 때면 판다
        if self.leg and self.need is not None and (self.look.stuck(self.leg, sec, bb, ask) if self.k == "stall" else self.look.falling(self.leg, sec, bb, ask, blind)):
            saw = self.look.signs(self.leg["mark"], sec, bb, ask, self.leg["sec"] if self.k == "stall" else None)
            if count(saw) >= self.need:
                if not self.need and not self.got and not self.fresh:      # 처음 산 것이 처음 내려앉은 때의 모습
                    self.look.saw = [sec, saw]
                self.got.append(self.line(sec, "stall" if self.k == "stall" else "cause", bb))
                self.leg = None
                self.sold(sec, self.got[-1][4])
        if self.leg is None:
            op.Chain.tick(self, sec, bb, ask, blind, strong, off, sig)     # 신호가 켜져 있으면 다시 산다
            if self.leg:
                self.leg["mark"] = self.look.mark(sec, sec, bb, ask)

    def line(self, sec, why, bb):
        got = op.Chain.line(self, sec, why, bb)
        if "paid" in self.leg:                               # 처음 산 것은 실제로 낸 돈으로
            got[4] = round(self.look.net(bb), 4)
        return got


class Only(Run):
    """조건에 맞는 분에만 산 셈. fits(초, 매수 1호가, 매도 1호가) = 그 분에 맞나. 파는 법은 지금 그대로다. 처음 신호가 안 맞으면(first) 1분마다 보다가 맞는 분에 산다. 다시 살 때도 본다."""

    def __init__(self, look, fits):
        Run.__init__(self, look, "base", False)
        self.fits, self.first = fits, True

    def tick(self, sec, bb, ask, blind, strong, off, sig):
        Run.tick(self, sec, bb, ask, blind, strong, off, sig if sig and self.fits(sec, bb, ask) else None)


class Rest(Run):
    """매수 1호가에 걸어 두고 산 셈(맨 위 '지정가로 샀으면'). way = LIMITS 의 이름. 신호가 켜져 있는 분마다 그때의 매수 1호가에 걸고, WAIT 초 안에 안 되면 거둔다. 파는 법은 지금 그대로다."""

    def __init__(self, look, way):
        Run.__init__(self, look, "base", False)
        h, sig, self.leg = look.head, self.leg["sig"], None
        self.way, self.first, self.order = way, 0, self.put(h["from"], h.get("bb") or h["entry"], sig, 1)      # first = 처음 건 것이 체결됐나

    def put(self, sec, bb, sig, first=0):
        """sec 초에 매수 1호가 bb 에 건 주문. bb = 앞에 읽은 매수 1호가, sold = 그때까지 판 쪽 체결(건 때와 가장 가까운 칸부터 센다), hit = 그동안 우리 값에 나온 판 쪽 체결(원)."""
        return {"sec": sec, "limit": bb, "sig": sig, "first": first, "bb": bb, "sold": self.look.flow.sold(sec + BIN / 2.0), "hit": 0.0}

    def filled(self, sec, bb, ask):
        """걸어 둔 것이 이 읽기까지 체결됐나. 기다리는 시간이 지난 뒤에 읽은 것으로는 치지 않는다(그림자의 지정가 장부와 같다)."""
        od, x = self.order, self.look.past[-1]
        if sec - od["sec"] > WAIT + op.SAME:
            return False
        if ask <= od["limit"] * (1 + ob.TOL) or (x[7] and x[8] is not None and x[8] < od["limit"] * (1 - ob.TOL)):
            return True                                      # 값이 우리 값을 지나갔다
        sold = max(od["sold"], self.look.flow.sold(sec))
        if min(bb, od["bb"]) <= od["limit"] * (1 + ob.TOL):  # 그 사이의 매수 1호가가 우리 값이거나 그 밑이었다: 판 쪽 체결은 우리 값에 나왔다
            od["hit"] += sold - od["sold"]
        od["sold"], od["bb"] = sold, bb
        return self.way == "front" and od["hit"] >= OURS

    def tick(self, sec, bb, ask, blind, strong, off, sig):
        od, now = self.order, None
        if od and self.filled(sec, bb, ask):
            self.first, self.order = self.first or od["first"], None
            self.leg = {"sec": sec, "ask": od["limit"], "top": 0.0, "t_top": sec, "low": 1e18, "dark": None, "sig": od["sig"], "eye": None}
        elif od and sec - od["sec"] >= WAIT - op.SAME:
            self.order, now = None, sig if self.way == "chase" else None      # chase = 안 됐으면, 그 분에도 신호가 켜져 있을 때 바로 산다
        op.Chain.tick(self, sec, bb, ask, blind, strong, off, now)      # 지금의 법으로 판다. 산 그 읽기에도 본다: 값이 지나가 버렸으면 바로 손절이다
        if sig and self.leg is None and self.order is None:
            self.order = self.put(sec, bb, sig)


def suits(k, by, bb, ba):
    """사는 조건 k(PICKS)에 맞나 → 1 · 0 · None(모른다. 살 때는 맞지 않은 것으로 친다). by = 그 분의 모습(ob_paths 의 FITS 가 보는 것). 적혀 있지 않으면 0."""
    if not by:
        return 0
    got = {x: op.fits(PAIR[x], by, 200.0 * (ba - bb) / (ba + bb)) for x in PAIR}
    return int(got["tight"] != 0 or got["low"] != 0) if k == "either" else got[k]


def swing(one, five):
    """산 쪽 몫이 얼마나 늘었나(%p): 직전 1분의 체결 금액 가운데 산 쪽의 몫 − 그 앞 4분의 것. one · five = 직전 1분 · 5분의 (산 쪽, 판 쪽) 금액. 둘 가운데 하나라도 체결이 없으면 None."""
    old = five[0] - one[0], five[1] - one[1]
    return 100.0 * (one[0] / sum(one) - old[0] / sum(old)) if sum(one) > 0 and sum(old) > 0 else None


def gains(b):
    """사기 직전의 모습(before)에서 산 쪽 몫이 늘고 있었나 → 1 · 0 · None(모른다)."""
    x = swing(b["flow"][str(WIN)], b["flow"][str(5 * WIN)])
    return None if x is None else int(x > 0)


def ahead(by, mk):
    """그 분에 이 종목의 30분 변화가 모든 종목의 가운데값보다 몇 %p 위인가. by · mk = ob_paths 가 그 분에 적은 것. 모르면 None."""
    return None if not by or by[0] is None or not mk or mk[2] is None else by[0] - mk[2]


def rose(k, bb, ba):
    """산 때의 모습 k 보다 올라 있나: 1호가의 가운데가 RISE 넘게 위인가. 매수 1호가만 보면 산 순간부터 호가 차이만큼 내린 것이 된다."""
    return (bb + ba) / (k["bb"] + k["ba"]) - 1 >= RISE * (1 - 1e-6)


class Look(op.Trace):
    """적어 둔 4시간(ob_paths 의 raw 한 파일)과 그동안의 체결을 처음부터 먹인다 → 법마다 언제 얼마에 팔렸을지와, 내려앉았을 때의 표시들."""

    def __init__(self, head, flow):
        op.Trace.__init__(self, dict(head), {"base": op.RULES[op.SELL]})
        self.flow, self.q, self.saw, self.after = flow, deque(), None, {}      # q = 직전 3분의 줄, saw · after = row 에 적는 것
        self.went, self.fine = (0.0, 0.0), None              # went = 다른 종목들이 산 뒤 움직인 평균의 마지막 (초, %), fine = 그것을 1분마다 적은 판인가(None = 아직 모른다)
        self.first, self.rise, self.when, self.tries = None, {}, {}, {}      # first = 처음 산 때의 모습(mark), 나머지는 row 에 적는 것(맨 위 '몇 초 만에')
        self.past, self.before, self.lead = deque(), None, None      # past = 산 때까지의 줄 모두, 그 뒤로는 5분 남짓. before = 사기 직전의 모습(row 에 적는다), lead = 마지막 분의 ahead
        self.goal, self.high = None, {}                      # 처음 +GOAL% 에 간 초 · {몇 분 안: 고점}
        self.out["runs"] = None                              # Trace.tick 이 판 뒤의 것들(again)에게 하듯 읽을 때마다 불러 준다
        self.again = {("runs", (k, fresh)): Run(self, k, fresh) for k in NEEDS for fresh in (False, True)}
        self.only = Only(self, lambda sec, bb, ba: count(self.force(sec, sec, bb, ba, self.lead)) >= NEED)
        self.pairs = {k: Only(self, lambda _sec, bb, ba, k=k: suits(k, self.by, bb, ba)) for k in PICKS}
        self.turn = Only(self, lambda sec, _bb, _ba: (swing(flow.upto(sec, WIN), flow.upto(sec, 5 * WIN)) or 0.0) > 0)
        self.rests = {k: Rest(self, k) for k in LIMITS}
        self.again.update({("runs", k): c for k, c in dict(self.pairs, only=self.only, turn=self.turn, **self.rests).items()})

    def feed(self, x):
        if isinstance(x, dict):
            if "v" in x:
                self.fine = "rest" in x if self.fine is None else self.fine
                if x.get("rest") is not None:
                    self.went = (x["v"][0], x["rest"])
                self.lead = ahead(x.get("by"), x.get("mk"))
            elif "vs" in x and not self.fine:                # 앞의 판에는 이것뿐이다. 언제 것인지는 따지지 않는다(others_went)
                self.went = (0.0, x["vs"][2])
        op.Trace.feed(self, x)

    def tick(self, x):
        if self.full:
            return
        h = self.head
        bb, ba = h.get("bb") or h["entry"], h.get("ba") or h["entry"]
        if self.before is None and x[0] > 0:                 # 주문을 낸 뒤 처음 읽은 것이다. 사기 직전의 모습은 그 앞의 것으로만 본다
            self.before = self.just(bb, ba)
        if not self.n and x[0] > h["from"]:                  # 산 것을 안 뒤 처음 읽은 것이다. 산 때의 모습(그 뒤와 댈 것)은 그 앞의 것으로 본다
            self.first = self.mark(0.0, h["from"], bb, ba)
            self.only.first, self.turn.first = count(self.before["signs"]) >= NEED, gains(self.before)
            for k, c in self.pairs.items():
                c.first = suits(k, h.get("by"), bb, ba)
            for c in self.again.values():
                if isinstance(c, Only) and not c.first:      # 아직 사지 않은 것이다
                    c.leg = None
                if c.leg:
                    c.leg["mark"] = dict(self.first)
        self.q.append(x)
        self.past.append(x)
        while self.q[0][0] <= x[0] - 3 * WIN:
            self.q.popleft()
        while self.n and self.past[0][0] < x[0] - STAND - 2 * AVG:
            self.past.popleft()
        op.Trace.tick(self, x)
        for k in ("cut", "cause", "stall"):
            if self.n and self.again["runs", (k, False)].got:
                self.after[k] = max(self.after.get(k, -100.0), self.pct(x[1]))
        if self.n:
            self.follow(*x[:3])

    def follow(self, sec, bb, ba):
        """산 뒤 읽을 때마다: 처음 오른 · 내린 · 본전이 된 초(rise), TIMES 마다의 모습(when), 못 오르는 동안 표시가 둘 · 셋 · 넷이 된 첫 때(tries)."""
        k, net = self.first, round(self.net(bb), 4)
        way = (bb + ba) / (k["bb"] + k["ba"]) - 1
        for name, on in (("up", rose(k, bb, ba)), ("down", way <= -RISE * (1 - 1e-6)), ("even", net >= 0)):
            if on:
                self.rise.setdefault(name, sec)
        if self.goal is None and net >= GOAL - 0.0025:       # 0.0025 의 여유는 ob_paths 의 꼭대기 표(PEAKS)와 같다
            self.goal = sec
        for t in HIGHS:
            if sec <= 60 * t + op.SAME:
                self.high[str(t)] = max(self.high.get(str(t), -100.0), net)
        for t in TIMES:                                      # 그때까지 읽은 것이 모자라거나 한참 늦게 읽었으면 모른다
            if sec >= t - op.SAME and str(t) not in self.when:
                self.when[str(t)] = [sec, round(100.0 * way, 4), net, count(self.signs(k, sec, bb, ba, 0.0)) if t >= SOON else None] if self.n * BIN >= 0.8 * t and sec <= t + BIN + op.SAME else None
        if "base" not in self.out and len(self.tries) < 3 and self.stuck({"mark": k, "sec": 0.0}, sec, bb, ba):
            n = count(self.signs(k, sec, bb, ba, 0.0))
            for j in range(2, min(n, 4) + 1):
                self.tries.setdefault(str(j), [sec, net])

    def mean(self, i, sec):
        """직전 WIN 초의 줄들에서 i 째 값의 평균. 읽은 것이 모자라면 None."""
        xs = [x[i] for x in self.q if sec - WIN < x[0] <= sec]
        return sum(xs) / len(xs) if len(xs) >= LEAST else None

    def others_went(self, sec):
        """다른 종목들이 산 뒤 움직인 % 의 평균. 견줄 종목이 없거나 낡았으면 None. 앞의 판이 적은 것에는 때마다의 것밖에 없어 낡아도 쓴다(맨 위 '쓰기')."""
        return self.went[1] if self.head.get("rest") and (not self.fine or sec - self.went[0] <= FRESH_SEC) else None

    def mark(self, sec, end, bb, ba):
        """산 때의 모습. end = 잔량을 어디까지 볼까(처음 산 것은 산 초와 적기 시작한 초가 조금 다르다). 그 뒤에 읽은 것이 산 뒤의 것이다. t0 = 내려앉기 시작한 초."""
        return {"bb": bb, "ba": ba, "bid": self.mean(3, end), "ask": self.mean(4, end), "sold": self.flow.upto(sec, 1800)[1] / 30.0, "went": self.others_went(sec), "end": end, "t0": None}

    def falling(self, leg, sec, bb, ba, blind):
        k = leg["mark"]
        k["t0"] = op.began(k["t0"], sec, bb <= leg["ask"] * (1 - DROP) * (1 + ob.TOL) and bb < k["bb"] and ba < k["ba"], blind)
        return k["t0"] is not None and sec - k["t0"] >= HOLD - op.SAME

    def stuck(self, leg, sec, bb, ba):
        """산 지 SOON 초가 지났는데 오르지 못하고 있나."""
        return sec - leg["sec"] >= SOON - op.SAME and not rose(leg["mark"], bb, ba)

    def since(self, k, sec, bought):
        """산 뒤에 읽은 것만으로 → (매수 잔량의 평균, 매도 잔량의 평균, 고점 · 저점을 견줄 세 토막, 체결을 볼 길이(초)). 산 지 1분(토막은 3분)이 안 됐으면 산 때부터 지금까지다. 읽은 것이 있어야 할 것의 반이 안 되거나 셋이 안 되면 None."""
        xs, age = [x for x in self.q if x[0] > k["end"]], sec - bought
        near, third = [x for x in xs if x[0] > sec - WIN], len(xs) // 3
        some = len(near) >= max(3, min(WIN, age) / (2.0 * BIN))
        part = [[x[1] for x in xs[len(xs) - third * (j + 1):len(xs) - third * j]] for j in (2, 1, 0)] if len(xs) >= max(3, min(3 * WIN, age) / (2.0 * BIN)) else None
        return [sum(x[i] for x in near) / len(near) if some else None for i in (3, 4)] + [part, BIN * min(WIN // BIN, int(sec // BIN) + int(-bought // BIN))]

    def signs(self, k, sec, bb, ba, bought=None):
        """→ {표시: [켜졌나(1 · 0 · None = 모른다), 값]}. k = 산 때의 모습. bought = 산 초: 적으면 산 뒤에 읽은 것만으로 본다(stall), 없으면 직전 60초를 그대로 본다(cut · cause)."""
        out, ratio, thin, thick = {}, lambda a, b: round(a / b, 3) if a is not None and b else None, THIN, THICK
        if bought is None:
            bid, ask, span = self.mean(3, sec), self.mean(4, sec), WIN
            part = [[x[1] for x in self.q if sec - WIN * (j + 1) < x[0] <= sec - WIN * j] for j in (2, 1, 0)]
            part = part if min(map(len, part)) >= LEAST else None
        else:
            bid, ask, part, span = self.since(k, sec, bought)
            thin, thick = YOUNG if sec - bought <= WIN + op.SAME else (THIN, THICK)
        bid, ask, usual = ratio(bid, k["bid"]), ratio(ask, k["ask"]), k["sold"] * span / WIN
        out["bid"] = [None if bid is None else int(bid <= thin), bid]
        out["ask"] = [None if ask is None else int(ask >= thick), ask]
        got, sold = self.flow.upto(sec, span)
        out["hit"] = [int(sold >= HIT * got and sold > usual) if self.flow.full and span > 0 else None, [round(got), round(sold), round(usual)]]
        out["low"] = [None if part is None else int(all(f(a) > f(b) for f in (max, min) for a, b in zip(part, part[1:]))), None]
        went, lone = self.others_went(sec), None
        if went is not None and k["went"] is not None:       # 둘 다 처음 산 때부터의 % 라, 다시 산 것은 그때의 것으로 나눈다
            lone = round(100.0 * ((bb + ba) / (k["bb"] + k["ba"]) - (1 + went / 100.0) / (1 + k["went"] / 100.0)), 4)
        out["lone"] = [None if lone is None else int(lone <= LONE), lone]
        return out

    def book(self, i, end, ago):
        """end 초에서 ago 초 앞까지 AVG 초 동안 읽은 줄들의 i 째 값(잔량) 평균. 읽은 것이 없으면 None."""
        xs = [x[i] for x in self.past if end - ago - AVG < x[0] <= end - ago]
        return sum(xs) / len(xs) if xs else None

    def then(self, end, ago):
        """end 초에서 ago 초 앞에 읽은 줄. 그 언저리(AVG 초)에 읽은 것이 없으면 None."""
        x = next((x for x in reversed(self.past) if x[0] <= end - ago + op.SAME), None)
        return x if x and x[0] > end - ago - AVG else None

    def stand(self, end):
        """매수벽이 버틴 초: end 에서 거꾸로, 매수 잔량의 가장 적었던 때가 가장 많았던 때의 WALL 배를 넘는 데까지. 못 읽은 데(op.HOLE 넘게)가 있으면 거기까지다."""
        at, lo, hi = end, 1e18, 0.0
        for x in reversed(self.past):
            lo, hi = min(lo, x[3]), max(hi, x[3])
            if at - x[0] > op.HOLE or lo < WALL * hi:
                break
            at = x[0]
        return end - at

    def force(self, sec, end, bb, ba, rel):
        """→ {힘 표시: [켜졌나(1 · 0 · None = 모른다), 값]}. sec = 사는 초(체결은 그때까지 끝난 칸만), end = 그때 마지막으로 읽은 초, rel = 30분 동안 시장보다 몇 %p 더 올랐나."""
        out, px = {}, 1.0 if self.head.get("unit") == "krw" else (bb + ba) / 2.0
        (bid, ask), (bid5, ask5) = [[self.book(i, end, ago) for i in (3, 4)] for ago in (0, 300)]
        (buy, hit), one, usual, was, stand = self.flow.upto(sec, 300), self.flow.upto(sec, WIN)[1], self.flow.upto(sec, 1800)[1] / 30.0, self.then(end, WIN), self.stand(end)
        full, known = self.flow.full, None not in (bid, bid5, ask, ask5)
        out["stand"] = [int(stand >= STAND - op.SAME), round(stand, 1)]
        out["fill"] = [int(hit > 5 * usual and bid >= bid5) if full and known else None, round(1 + (bid - bid5) * px / hit, 3) if known and hit else None]      # 값 = 다시 찬 것이 맞은 것의 몇 배
        out["hold"] = [int(one > usual and bb >= was[1] * (1 - ob.TOL)) if full and was else None, round(one / usual, 3) if usual else None]      # 평소의 몇 배를 받아냈나
        gone = (ask5 - ask) * px if known else 0.0           # 줄어든 매도 물량(원)
        out["eaten"] = [int(ask <= EATEN * ask5 and buy > gone) if full and known else None, round(buy / gone, 3) if gone > 0 else None]      # 산 쪽 체결이 줄어든 것의 몇 배
        out["ahead"] = [None if rel is None else int(rel > 0), None if rel is None else round(rel, 4)]
        return out

    def just(self, bb, ba):
        """처음 산 때의 before(맨 위 '한 줄의 꼴'). 주문을 낸 뒤 처음 읽은 줄을 넣기 앞에 부른다: past 에는 살 때 이미 읽은 것만 있다. 늦게 확인된 매수는 머리의 모습이 그 뒤의 것이라 모른다로 둔다."""
        h, end, r4 = self.head, 0.0, lambda x: None if x is None else round(x, 4)      # noqa: E731
        by, mk = (None, None) if op.lag(h) else (h.get("by"), h.get("at", {}).get("mk"))
        mk = mk or [None] * 4
        was, rel = {t: self.then(end, t) for t in SPANS}, ahead(by, mk)
        times = lambda i: {str(t): r4(a / b if a is not None and b else None) for t in SPANS for a, b in [(self.book(i, end, 0), self.book(i, end, t))]}      # noqa: E731
        chg = {str(t): x and round(100.0 * ((bb + ba) / (x[1] + x[2]) - 1), 4) for t, x in was.items()}
        return {"chg": chg, "bid": times(3), "ask": times(4), "flow": {str(t): [round(v) for v in self.flow.upto(0.0, t)] for t in SPANS}, "usual": [round(v / 30.0) for v in self.flow.upto(0.0, 1800)],
                "rel": [None if None in (chg["60"], mk[1]) else r4(chg["60"] - mk[1]), r4(rel)], "spread": r4(200.0 * (ba - bb) / (bb + ba)), "step": r4(100.0 * op.step_of(ba) / ba), "low5": (by or [None] * 3)[2],
                "stand": round(self.stand(end), 1), "signs": self.force(0.0, end, bb, ba, rel)}

    def row(self):
        """끝난 것의 한 줄(맨 위 '한 줄의 꼴')."""
        h, legs, late = self.head, {k: self.legs(c) for (_runs, k), c in self.again.items()}, op.lag(self.head)
        out = {k: h[k] for k in ("id", "kind", "m", "t", "blind_until") if k in h}
        out.update(at={"on": h.get("at", {}).get("on")}, sig={"score": (h.get("sig") or {}).get("score")}, full=self.full, hole=round(self.hole, 1), flow=int(self.flow.full), rest=int(bool(self.fine)),
                   out={k: legs[k, False][0][2:5] for k in NEEDS}, again={k: [legs[k, False][1:], legs[k, True][1:]] for k in NEEDS}, saw=self.saw, after=self.after,
                   rise=self.rise, when=self.when, tries=self.tries, before=self.before, went=[self.goal, (self.lv.get("-1") or [None])[0]], high=self.high,
                   only=[int(self.only.first), legs["only"][self.only.first:]], turn=[self.turn.first, legs["turn"][self.turn.first:]],
                   pick={k: [c.first, legs[k][c.first:]] for k, c in self.pairs.items()} if h.get("by") and not late else None, lim={k: [c.first, legs[k]] for k, c in self.rests.items()})
        return dict(out, lag=late) if late else out


def walk(lines, flow):
    """raw 의 줄들을 하나씩 먹인다. 조금씩 나눠 할 수 있게 사이사이 None 을 내고, 끝에 한 줄(row)을 낸다. 거른 신호(skip)이거나, 머리 줄이 없거나, 산 뒤에 읽은 것이 없으면 내지 않는다."""
    look = None
    for n, line in enumerate(lines):
        try:
            x = json.loads(line)
        except ValueError:                                   # 쓰다 만 줄
            continue
        if look is not None:
            look.feed(x)
        elif isinstance(x, dict) and "head" in x and not x["head"].get("skip"):
            look = Look(x["head"], flow)
        else:
            return
        if n % 50 == 0:
            yield None
    if look is not None and look.n:
        yield look.row()


class Table(op.Ways):
    """적은 줄을 하나씩 더해(add) 글로 낸다(text). since ~ until 에 산 것만. loose = 다른 종목의 값이 1분마다 없는 것도 넣는다(참고로만 보는 앞의 것)."""
    ways, base, main, fresh, than = WAYS, "base", "cause", tuple(WAYS), "지금보다"
    lack = "체결 · 다른 종목 값이 모자라 뺀 것"
    turn_from, look_at = NOON, "내려앉은 때"                 # 언제 셋이 됐나(맨 위)를 이때부터 산 것으로 센다 · 표시를 처음 보는 때

    def __init__(self, now, since=CAUSE_FROM, until=1e18, loose=False):
        op.Ways.__init__(self, True)
        self.now, self.since, self.until, self.loose, self.start = now, since, until, loose, 1e18      # start = 센 것 가운데 가장 먼저 산 때
        self.hidden, self.short, self.part, self.late, self.piles, self.back, self.kinds = 0, 0, 0, 0, {}, [0, 0], [0, 0]      # late = 늦게 확인돼 뺀 것(사는 쪽의 표만), back = [표시 셋으로 먼저 판 것, 그 뒤 산 값 +0.2% 위로 돌아온 것]

    def drop(self, key, t, *xs):
        """piles = {무리: 재는 것마다의 더미}."""
        for p, x in zip(self.piles.setdefault(key, [op.Pile() for _x in xs]), xs):
            p.add(t, x)

    def put(self, key, r, k):
        """법 k − 지금처럼, 지금처럼 두면 끝내 −1% 에 손절되나(100 · 0)."""
        base = r["out"]["base"]
        self.drop(key, r["t"], r["out"][k][2] - base[2], 100.0 * (base[1] == "stop"))

    def add(self, r):
        if not self.since <= r["t"] < self.until:
            return
        if r.get("blind_until", 0) > self.now:               # 급락 연구의 검증 구간
            self.hidden += 1
        elif not op.whole(r):
            self.short += 1
        elif not r["flow"] or not (r["rest"] or self.loose) or not self.has(r):      # 끝의 것 = 그것을 세기 앞의 판이 적은 줄
            self.part += 1
        else:
            self.take(r)
            self.kinds[r["kind"] != "buy"] += 1
            self.start = min(self.start, r["t"])
            self.count(r)
            if r["out"][self.main][1] == self.main:          # 으뜸인 법이 지금보다 먼저 판 것
                self.put(("으뜸",), r, self.main)
                self.back = [self.back[0] + 1, self.back[1] + (r["after"][self.main] >= 0.2 - 1e-6)]
                if r["t"] >= self.turn_from:
                    self.put(("셋", int(self.at_once(r))), r, self.main)
                    self.put(("올랐다", int(r["rise"].get("up", 1e18) < r["out"][self.main][0])), r, self.main)

    def at_once(self, r):
        """표시를 처음 본 때(cause = 처음 내려앉은 때)에 이미 셋이었나."""
        return count(r["saw"][1]) >= NEED

    def turns(self):
        """으뜸 줄의 끝에: 으뜸인 법으로 먼저 판 것을 두 번 나눈 것(맨 위 '언제 셋이 됐나'). 없으면 빈 글."""
        if not any(("셋", x) in self.piles for x in (0, 1)):
            return ""
        show = lambda *key: "%+.2f(%d)" % (self.piles[key][0].mean(), len(self.piles[key][0])) if key in self.piles else "-"      # noqa: E731
        return " | %s%s에 이미 셋 %s · 나중에 셋 %s | 한 번도 못 오르고 %s · 올랐다 내려와서 %s" % (
            op.since_text(self.turn_from) + "부터 " if self.turn_from > self.since else "", self.look_at, show("셋", 1), show("셋", 0), show("올랐다", 0), show("올랐다", 1))

    def has(self, r):
        return self.main in r["out"]

    def take(self, r):
        op.Ways.add(self, r)

    def count(self, r):
        if r["saw"]:
            on, n = {k: x[0] for k, x in r["saw"][1].items()}, count(r["saw"][1])
            for key in [("모두",), ("수", group(n)), ("때", stage(r["saw"][0]), group(n))] + [(k, x) for k, x in on.items() if x is not None]:
                self.put(key, r, "cut")

    def head_line(self):
        """으뜸(맨 위): compare 와 같은 꼴. 아직 없으면 None."""
        p = self.piles.get(("으뜸",), (None,))[0]
        return p and p.error() + (len(p),)

    def left(self):
        return "".join(" · %s %d" % x for x in (("1/14 까지 빼 둔 것", self.hidden), ("끝까지 못 본 것", self.short), (self.lack, self.part), ("늦게 확인된 매수", self.late)) if x[1])

    def slots(self, fresh=False):
        """자리 셋에 차례로, 다시 산 것까지 하루에 얼마인가를 법마다."""
        return " · ".join("%s %s(모두 %d번)" % (name, self.daily(k, fresh), self.line[k, fresh].done().n) for k, name in self.ways.items())

    def deep(self, *ways):
        """표에만: 법마다 지금 그대로와의 하루 차이와 성적."""
        return ["  %s%s: %s · %s" % (self.ways[k], " · 새 신호에만" if fresh else "", self.gain(k, fresh), self.line[k, fresh].done().odds()) for k in ways for fresh in (False, True)] + [
            "  지금 그대로: %s" % self.line["base", False].done().odds()]

    def lines(self, full=False):
        """full = 표. 아니면 아침 글 — 이미 길어서 꼭 볼 것만 넣는다(표시마다의 것과 '새 신호에만' 은 표에만 있다)."""
        dot, out = " " if full else "·", []
        look = lambda key: "%+.2f(%d · %.0f%%)" % (self.piles[key][0].mean(), len(self.piles[key][0]), self.piles[key][1].mean()) if key in self.piles else "-"      # noqa: E731
        left = self.left()
        title = "%s 떨어진 까닭까지 보고 손절하면(이익 쪽과 −1%%는 지금 그대로): %s부터의 신호 %d번" % ("■" if full else "▶", op.since_text(self.start if self.n else self.since), self.n)
        if not self.n:
            return [title + left] if left else []
        fell = self.piles.get(("모두",), ((),))[0]
        out.append(title + ("(산 것 %d · 안 산 신호 %d)" % tuple(self.kinds) if full else "") + " 가운데 −%g%% 밑에 %d초 내려앉은 것 %d번" % (100 * DROP, HOLD, len(fell)) + left)
        if fell:
            out.append("%s 그때 판 것 − 지금처럼 둔 것, 한 번에 %%p(번 수 · 지금처럼 두면 끝내 −1%%에 간 것): 모두 %s · 무너진 표시 " % (dot, look(("모두",))) + " · ".join("%s %s" % (name, look(("수", i))) for i, name in enumerate(GROUPS)))
        if fell and full:
            out += ["  %s: 켜졌을 때 %s ↔ 아닐 때 %s" % (name, look((k, 1)), look((k, 0))) for k, name in SIGNS.items()]
            out += ["  %s 내려앉은 것의 무너진 표시: %s" % (when, " · ".join("%s %s" % (name, look(("때", i, j))) for j, name in enumerate(GROUPS))) for i, when in enumerate(STAGES)]
        for fresh, name in ((False, "다시 산 것까지"), (True, "손해 보고 판 종목은 새 신호에만 다시"))[:1 + full]:
            out.append("%s 자리 셋에 차례로, %s 하루에: " % (dot, name) + self.slots(fresh))
        if full:
            out += self.deep("cut", "cause")
        c = self.head_line()
        if c:
            out.append("%s 으뜸 '표시 셋 이상이면 판다': 먼저 판 %d번, 한 번에 %s · 그 뒤 산 값 +0.2%% 위로 돌아온 것 %d%s" % (dot, self.back[0], op.verdict(c), self.back[1], self.turns()))
        return out


def stage(sec):
    """산 뒤 몇 초 → STAGES 의 차례."""
    return 0 if sec <= WIN + op.SAME else 1 if sec <= 5 * WIN + op.SAME else 2


def group(n):
    """표시의 수 → GROUPS 의 차례."""
    return 0 if n < 2 else 1 if n < NEED else 2


def course(rise):
    """산 뒤 5분의 첫 움직임 → COURSES 의 차례."""
    up, down = (x if x <= TIMES[-1] + op.SAME else 1e18 for x in (rise.get(k, 1e18) for k in ("up", "down")))
    if up > 1e17:
        return 3 if down < 1e17 else 4
    return 1 if down < up else 0 if up <= SOON + op.SAME else 2


def clock(sec):
    return "%d초" % sec if sec < 60 else "%d분" % (sec // 60)


class Soon(Table):
    """산 직후부터 본 것(맨 위 '산 직후부터' · '몇 초 만에'): 언제 오르기 시작하나, 그때까지 못 오른 것은 끝내 어찌 되나, 못 오르는 동안 표시가 셋이면 바로 팔았으면."""
    ways, main, fresh = SOON_WAYS, "stall", tuple(SOON_WAYS)
    lack = "체결 · 다른 종목 값이 모자라거나 앞의 판이 적어 뺀 것"
    turn_from, look_at = 0.0, "%d초" % SOON

    def __init__(self, now, since=SOON_FROM, until=1e18, loose=False):
        Table.__init__(self, now, since, until, loose)
        self.ends, self.by = [0, 0], {}                      # ends = 지금의 법으로 [진 것, 이긴 것], by = {(up · down · even, 몇 초, 이겼나): 그 안에 거기에 간 수}

    def count(self, r):
        t, (end, _why, net), rise, sold = r["t"], r["out"]["base"], r["rise"], r["out"]["stall"]
        win = net > 0
        self.ends[win] += 1
        for what, sec in rise.items():
            for i in TIMES:
                if sec <= i + op.SAME:
                    self.by[what, i, win] = self.by.get((what, i, win), 0) + 1
        self.drop(("길", course(rise)), t, net, 100.0 * win)
        for i in TIMES:
            at = r["when"].get(str(i))
            if i >= SOON and at and end > at[0] and rise.get("up", 1e18) > at[0]:      # 그때까지 못 올랐고, 지금의 법으로는 아직 들고 있다
                for key in (("못", i), ("못", i, group(at[3]))):
                    self.drop(key, t, net, 100.0 * win, at[2], at[2] - net)
        for n, (_sec, got) in r["tries"].items():
            self.drop(("표시", int(n)), t, got - net)
        if sold[1] == "stall":
            self.drop(("때", stage(sold[0])), t, sold[2] - net)

    def at_once(self, r):
        return r["out"]["stall"][0] < SOON + BIN

    def share(self, what, win, times):
        """진(이긴) 것 가운데 몇 초 안에 거기에 간 것의 %."""
        return " · ".join("%.0f" % (100.0 * self.by.get((what, i, win), 0) / self.ends[win]) for i in times) + "%" if self.ends[win] else "-"

    def slow(self, *key):
        """그때까지 못 오른 것: 지금처럼 두면 ↔ 그때 팔면."""
        if key not in self.piles:
            return "-"
        kept, win, then, _more = self.piles[key]
        return "%d번: 지금처럼 두면 이김 %.0f%% · 한 번 %+.2f%% ↔ 그때 팔면 %+.2f%%" % (len(kept), win.mean(), kept.mean(), then.mean())

    def lines(self, full=False):
        dot, times = (" ", TIMES) if full else ("·", (SOON, 60, 300))
        head = "%s 산 직후부터 보면: %s부터의 신호 %d번" % ("■" if full else "▶", op.since_text(self.start if self.n else self.since), self.n)
        if not self.n:
            return [head + self.left()] if self.left() else []
        within = lambda what: "%s 안: 끝내 이긴 %d번의 %s ↔ 진 %d번의 %s" % (" · ".join(map(clock, times)), self.ends[1], self.share(what, 1, times), self.ends[0], self.share(what, 0, times))      # noqa: E731
        diff = lambda *key: "%s(%d)" % (op.spread(self.piles[key][0].error(), 2), len(self.piles[key][0])) if key in self.piles else "-"      # noqa: E731
        if full:
            out = [head + "(산 것 %d · 안 산 신호 %d)" % tuple(self.kinds) + self.left()]
            out += ["  %s %s" % (name, within(what)) for what, name in (("up", "산 뒤 0.1% 오르기까지(1호가의 가운데)"), ("down", "산 뒤 0.1% 내리기까지(1호가의 가운데)"), ("even", "산 뒤 본전이 되기까지(매수 1호가에 팔고 수수료를 빼도 손해가 없다)"))]
            out += ["  %s: %d번 · 끝내 이김 %.0f%% · 한 번 %+.2f%%" % (name, len(self.piles["길", i][0]), self.piles["길", i][1].mean(), self.piles["길", i][0].mean()) for i, name in enumerate(COURSES) if ("길", i) in self.piles]
            for i in TIMES[2:]:
                out.append("  %s까지 못 오른 것 %s" % (clock(i), self.slow("못", i)) + (" · 차이 %s" % op.spread(self.piles["못", i][3].error()) if ("못", i) in self.piles else ""))
                out += ["    그때 켜진 표시 %s %s" % (name, self.slow("못", i, j)) for j, name in enumerate(GROUPS) if ("못", i, j) in self.piles]
            out.append("  못 오르는 동안 표시가 이만큼 켜진 첫 때 판 것 − 지금처럼 둔 것: " + " · ".join("%d개 %s" % (n, diff("표시", n)) for n in (2, 3, 4)))
            out.append("  셋에 판 것을 나눠 보면: %s / 15초에 이미 셋 %s · 나중에 셋 %s / 한 번도 못 오른 것 %s · 올랐다 내려온 것 %s" % (
                (" · ".join("%s %s" % (name, diff("때", i)) for i, name in enumerate(STAGES)),) + tuple(diff(*key) for key in (("셋", 1), ("셋", 0), ("올랐다", 0), ("올랐다", 1)))))
            out += ["  자리 셋에 차례로, %s 하루에: %s" % (name, self.slots(fresh)) for fresh, name in ((False, "다시 산 것까지"), (True, "손해 보고 판 종목은 새 신호에만 다시"))] + self.deep("stall")
        else:
            gone = self.hidden + self.short + self.part      # 까닭마다의 수는 표와, 바로 위의 '떨어진 까닭' 줄에 있다(거의 같은 신호들이다)
            out = [head + (" · 뺀 것 %d" % gone if gone else "") + ". 산 뒤 0.1% 오르기까지 " + within("up"), "· 15초까지 못 오른 것 " + self.slow("못", SOON)]
        c = self.head_line()
        if c:
            out.append("%s 으뜸 '못 오르는데 표시가 셋이면 판다'(−0.5%%를 안 기다림): 먼저 판 %d번(1분 안 %d), 한 번에 %s · %s돌아온 것 %d%s" % (
                dot, self.back[0], len(self.piles.get(("때", 0), ((),))[0]), op.verdict(c), "그 뒤 산 값 +0.2% 위로 " if full else "", self.back[1],
                "" if full else " · 하루 %s(새 신호에만 다시 사면 %s · 지금 그대로 %s)" % (self.daily("stall"), self.daily("stall", True), self.daily("base")) + self.turns()))
        return out


def reached(r):
    """간 것인가: 산 뒤 4시간 안에 −1% 보다 먼저 +GOAL%(수수료를 빼고)에."""
    up, down = r["went"]
    return up is not None and (down is None or up < down)


def picked(r, buy, k):
    """buy 의 k 처럼 산 셈([처음 신호에 지금 그대로 샀나, 그 밖에 산 것들]) → op.brief 와 같은 꼴. 한 번도 사지 않았으면 None."""
    return op.chosen(dict(r, buy=buy, out={op.SELL: r["out"]["base"]}), k)


def part(b, t):
    """t 초 동안의 체결 가운데 산 쪽의 몫 %. 체결이 없었으면 None."""
    buy, sell = b["flow"][str(t)]
    return 100.0 * buy / (buy + sell) if buy + sell else None


MEASURES = {                                                 # {이름: (읽을 이름, 단위, 자릿수, before 에서 꺼내는 법)}. 표에 이 차례로 낸다
    "stand": ("매수벽이 버틴 시간", "분", 1, lambda b: b["stand"] / 60.0),
    "fill": ("5분 동안 다시 찬 매수 물량이 맞은 것의", "배", 2, lambda b: b["signs"]["fill"][1]),
    "hold": ("1분 동안 판 쪽 체결이 평소의", "배", 2, lambda b: b["signs"]["hold"][1]),
    "eaten": ("5분 동안 산 쪽 체결이 줄어든 매도 물량의", "배", 2, lambda b: b["signs"]["eaten"][1]),
    "rel60": ("시장과 댄 1분 움직임", "%p", 2, lambda b: b["rel"][0]),
    "rel1800": ("시장과 댄 30분 움직임", "%p", 2, lambda b: b["rel"][1]),
    "spread": ("호가 차이", "%", 2, lambda b: b["spread"]),
    "step": ("호가 한 칸", "%", 2, lambda b: b["step"]),
    "wide": ("호가 차이가 몇 칸", "칸", 1, lambda b: b["spread"] / b["step"]),
    "swing": ("산 쪽 몫의 움직임(1분 − 그 앞 4분)", "%p", 0, lambda b: swing(b["flow"]["60"], b["flow"]["300"])),
    "low5": ("5분 저점이 그 앞 5분의 것보다", "%", 2, lambda b: b.get("low5")),
}
for _t in SPANS:
    MEASURES.update({
        "chg%d" % _t: ("%s 움직임" % clock(_t), "%", 2, lambda b, t=_t: b["chg"][str(t)]),
        "bid%d" % _t: ("매수 잔량이 %s 전의" % clock(_t), "배", 2, lambda b, t=_t: b["bid"][str(t)]),
        "ask%d" % _t: ("매도 잔량이 %s 전의" % clock(_t), "배", 2, lambda b, t=_t: b["ask"][str(t)]),
        "part%d" % _t: ("%s 동안 산 쪽 몫" % clock(_t), "%", 0, lambda b, t=_t: part(b, t))})
TELL = ("stand", "part60", "chg300", "rel1800", "spread")    # 아침 글에 적는 것


class Choice(Table):
    """사는 쪽을 바꿔 본 표들(Before · Pair · Limit)의 바탕: 지금 그대로 산 것과 저마다의 법(ways)으로 산 것을 자리 셋에 차례로 사 본다. field = 그 표가 읽는 자리(앞의 판이 적은 줄에는 없다), day(법) = '-300원(20번 · 한 번 -0.25%)'."""
    main, fresh = "base", ()
    lack, day = Soon.lack, op.Buys.day

    def __init__(self, now, since=NOON, until=1e18, loose=False):
        Table.__init__(self, now, since, until, loose)

    def add(self, r):
        if "lag" in r:                                       # 살 때의 모습을 제때 적지 못했다. 같은 신호가 '안 산 신호' 로도 적혀 있다(ob_paths 의 lag)
            self.late += self.since <= r["t"] < self.until
        else:
            Table.add(self, r)

    def has(self, r):
        return bool(r.get(self.field))

    def bought(self, r, k):
        return picked(r, r[self.field], k)

    def take(self, r):
        self.n += 1
        self.days.add(int(r["t"] // 86400))
        for k in self.ways:
            one = op.brief(r, "base", False) if k == "base" else self.bought(r, k)
            if one:
                self.line[k, False].add(one, r["t"])

    def head(self, full, what):
        """첫 줄의 앞쪽: 언제부터의 신호 몇 번을 셌고 무엇을 뺐나."""
        gone, more = self.hidden + self.short + self.part + self.late, self.left()
        if self.n:
            more = "(산 것 %d · 안 산 신호 %d)" % tuple(self.kinds) + more if full else " · 뺀 것 %d" % gone if gone else ""
        return "%s %s: %s부터의 신호 %d번%s" % ("■" if full else "▶", what, op.since_text(self.start if self.n else self.since), self.n, more)

    def side(self, *key):
        if key not in self.piles:
            return "-"
        net, went = self.piles[key][:2]
        return "%+.2f%%(%d번 · 간 것 %.0f%%)" % (net.mean(), len(net), went.mean())


class Before(Choice):
    """사기 직전의 모습(맨 위 '사기 직전의 모습'): 간 것과 못 간 것의 가운데값, 힘 표시의 수와 표시마다의 한 번 평균, 셋 이상일 때만 샀으면 하루에 얼마인가."""
    ways, field = {"base": "지금 그대로", "only": "힘 표시가 셋 이상일 때만"}, "before"

    def __init__(self, now, since=SOON_FROM, until=1e18, loose=False):
        Choice.__init__(self, now, since, until, loose)
        self.t, self.net, self.went = (array.array("d") for _ in range(3))
        self.xs = {k: array.array("d") for k in MEASURES}    # 모르는 것은 nan

    def bought(self, r, k):
        return picked(r, r, k)

    def count(self, r):
        b, t, net, went = r["before"], r["t"], r["out"]["base"][2], reached(r)
        n = count(b["signs"])
        for xs, x in ((self.t, t), (self.net, net), (self.went, went)):
            xs.append(x)
        for k, (_name, _unit, _digits, get) in MEASURES.items():
            x = get(b)
            self.xs[k].append(float("nan") if x is None else x)
        for key in [("힘", n >= NEED), ("수", group(n))] + [(k, on) for k, (on, _value) in b["signs"].items() if on is not None]:
            self.drop(key, t, net, 100.0 * went)
        for key in (("고점",), ("고점", n >= NEED)):
            self.drop(key, t, *[100.0 * (r["high"].get(str(m), -100.0) >= GOAL - 0.0025) for m in HIGHS])

    def head_line(self):
        """으뜸(맨 위): 힘 표시가 셋 이상인 것 − 그 밖의 것."""
        a, b = (self.piles.get(("힘", x), (op.Pile(),))[0] for x in (True, False))
        return op.apart(a, b)

    def middle(self, k, went):
        """재는 것 k 의 가운데값: 간 것(1) · 못 간 것(0). 하나도 없으면 None."""
        xs = sorted(x for x, w in zip(self.xs[k], self.went) if w == went and x == x)
        return (xs[len(xs) // 2] + xs[(len(xs) - 1) // 2]) / 2.0 if xs else None

    def both(self, k):
        """'매수벽이 버틴 시간 7.2 ↔ 5.1분'."""
        name, unit, digits, _get = MEASURES[k]
        show = "%+.*f" if "움직임" in name or "저점" in name else "%.*f"
        return "%s %s%s" % (name, " ↔ ".join("-" if x is None else show % (digits, round(x, digits) + 0.0) for x in (self.middle(k, 1), self.middle(k, 0))), unit)

    def halves(self, k):
        """k 가 큰 절반 − 작은 절반의 한 번 평균(%p). 가를 수 없으면 None."""
        known = sorted(x for x in self.xs[k] if x == x)
        if not known:
            return None
        cut, sides = known[len(known) // 2], (op.Pile(), op.Pile())
        for x, t, net in zip(self.xs[k], self.t, self.net):
            if x == x:
                sides[x >= cut].add(t, net)
        return op.apart(sides[1], sides[0])

    def lines(self, full=False):
        dot, head = " " if full else "·", self.head(full, "사기 직전의 모습")
        if not self.n:
            return [head] if self.left() else []
        ups = int(sum(self.went))
        who = "−1%%보다 먼저 +%g%%(수수료 빼고)에 간 %d번 ↔ 못 간 %d번" % (GOAL, ups, self.n - ups)
        if full:
            out = [head, "  산 뒤 4시간 안에 %s의 가운데값 · 그 값이 큰 절반 − 작은 절반의 한 번 평균(지금의 법으로 팔았을 때)" % who]
            for k in MEASURES:
                c = self.halves(k)
                out.append("  %s%s" % (self.both(k), " · " + op.spread(c, 2) if c else ""))
            high = lambda *key: " · ".join("%.0f" % p.mean() for p in self.piles[key]) + "%" if key in self.piles else "-"      # noqa: E731
            out.append("  −1%% 를 먼저 갔는지 따지지 않고 %s분 안의 고점이 +%g%%(수수료 빼고)를 넘은 것: 모두 %s | 힘 표시 셋 이상 %s ↔ 그 밖 %s" % (" · ".join(map(str, HIGHS)), GOAL, high("고점"), high("고점", True), high("고점", False)))
            out += ["  힘 표시 '%s': 켜졌을 때 %s ↔ 아닐 때 %s" % (name, self.side(k, 1), self.side(k, 0)) for k, name in FORCE.items()]
        else:
            out = [head + ". " + who + "의 가운데값: " + " · ".join(map(self.both, TELL))]
        out.append("%s 힘 표시(%s) " % (dot, " · ".join(FORCE.values())) + " · ".join("%s %s" % (name, self.side("수", i)) for i, name in enumerate(GROUPS)))
        c = self.head_line()
        out.append("%s 으뜸 '셋 이상이면 산다': %s그것만 사면 하루 %s ↔ 지금 그대로 %s" % (dot, "그 밖의 것보다 한 번에 %s · " % op.verdict(c) if c else "", self.day("only"), self.day("base")))
        return out + (["  지금 그대로와 대면: %s" % self.gain("only")] if full else [])


class Pair(Choice):
    """호가 차이 0.2% 안과 5분 저점을 함께(맨 위 '호가 차이와 5분 저점을 함께'): 처음 신호를 넷으로 나눈 한 번 평균과, 맞는 분에만 샀으면 하루에 얼마인가."""
    ways, field = {"base": "지금 그대로", "both": "둘 다", "tight": "호가 차이만 보면", "low": "저점만 보면"}, "pick"
    FOUR = {(1, 1): "둘 다 맞음", (1, 0): "호가 차이만", (0, 1): "저점만", (0, 0): "둘 다 아님"}

    def count(self, r):
        self.drop(tight_low(r), r["t"], r["out"]["base"][2], 100.0 * reached(r))

    def head_line(self):
        """으뜸(맨 위): 호가 차이가 맞는 것 가운데 저점도 맞는 것 − 깨진 것."""
        return op.apart(*(self.piles.get(key, (op.Pile(),))[0] for key in ((1, 1), (1, 0))))

    def lines(self, full=False):
        dot, head = " " if full else "·", self.head(full, "호가 차이 %g%% 안과 5분 저점 유지를 함께 보면" % op.TIGHT)
        if not self.n:
            return [head] if self.left() else []
        c, dim = self.head_line(), sum(len(p[0]) for key, p in self.piles.items() if key[1] is None)
        out = [head + ". 처음 신호의 한 번 평균: " + " · ".join("%s %s" % (name, self.side(*key)) for key, name in self.FOUR.items()) + (" · 저점을 모르는 것 %d번" % dim if dim else ""),
               "%s 으뜸 '호가 차이가 맞을 때 저점도 맞으면': %s그것만 사면 하루 %s ↔ 지금 그대로 %s" % (
                   dot, "깨진 것보다 한 번에 %s · " % op.verdict(c) if c else "", " · ".join("%s %s" % (name, self.day(k)) for k, name in self.ways.items() if k != "base"), self.day("base"))]
        return out + (["  지금 그대로와 대면(%s): %s · %s" % (name, self.gain(k), self.line[k, False].done().odds()) for k, name in self.ways.items() if k != "base" and self.line[k, False].done().n] if full else [])


def tight_low(r):
    """처음 신호의 (호가 차이가 맞나, 5분 저점이 맞나). 저점을 모르면 None: 앞의 판은 어긋난 것(0)으로 적었다(제3세션 2027-01-01)."""
    return r["pick"]["tight"][0], None if r["before"].get("low5", 0) is None else r["pick"]["low"][0]


class Clue(Choice):
    """산 쪽 몫이 늘고 있을 때만 사면, 호가 차이와 저점이 둘 다 어긋난 것만 안 사면(맨 위 '산 쪽 힘이 늘고 있나'): 처음 신호를 둘로 나눈 한 번 평균과, 그렇게만 샀으면 하루에 얼마인가."""
    ways, field = {"base": "지금 그대로", "turn": "산 쪽 몫이 늘고 있을 때만 산다", "either": "호가 차이도 넓고 5분 저점도 낮아진 것만 안 산다"}, "turn"
    TWO = {"turn": ("늘고 있던 것", "아닌 것"), "either": ("남긴 것", "거른 것")}

    def __init__(self, now, since=CLUE_FROM, until=1e18, loose=False):
        Choice.__init__(self, now, since, until, loose)

    def has(self, r):
        return bool(r.get("turn") and r.get("pick"))

    def bought(self, r, k):
        return picked(r, dict(r["pick"], turn=r["turn"]), k)

    def count(self, r):
        tight, low = tight_low(r)
        for key in (("turn", gains(r["before"])), ("either", None if not tight and low is None else int(bool(tight or low)))):
            self.drop(key, r["t"], r["out"]["base"][2], 100.0 * reached(r))

    def head_line(self, k):
        """으뜸(맨 위): 그 조건에 맞는 것 − 아닌 것."""
        return op.apart(*(self.piles.get((k, x), (op.Pile(),))[0] for x in (1, 0)))

    def lines(self, full=False):
        dot, head = " " if full else "·", self.head(full, "1/1에 더한 사는 조건 둘")
        if not self.n:
            return [head] if self.left() else []
        out, now = [head + ". 지금 그대로 하루 " + self.day("base")], self.line["base", False].done().n
        for k, sides in self.TWO.items():
            c, dim = self.head_line(k), self.piles.get((k, None), ((),))[0]
            out.append("%s 으뜸 '%s': %s%s%s | 하루 %s, 지금의 %.0f%%만큼 산다" % (dot, self.ways[k], " ↔ ".join("%s %s" % (name, self.side(k, x)) for name, x in zip(sides, (1, 0))),
                                                                   " · 모르는 것 %d번" % len(dim) if dim else "", ", 한 번에 " + op.verdict(c) if c else "", self.day(k), 100.0 * self.line[k, False].done().n / now))
            out += ["  지금 그대로와 대면: %s · %s" % (self.gain(k), self.line[k, False].done().odds())] if full and self.line[k, False].done().n else []
        return out


class Limit(Choice):
    """지정가로 샀으면(맨 위): 신호마다 처음 건 것이 체결됐나, 그 값에 산 것 ↔ 바로 샀을 때, 체결 안 된 것을 바로 샀으면, 하루에 얼마인가."""
    ways, field = {"base": "지금 그대로", "limit": "지정가만", "chase": "안 되면 바로 사기", "front": "줄 맨 앞이었으면"}, "lim"

    def bought(self, r, k):
        return picked(r, {k: [0, r["lim"][k][1]]}, k)

    def count(self, r):
        now, went = r["out"]["base"][2], 100.0 * reached(r)
        self.drop(("모두",), r["t"], now)
        for k in ("limit", "front"):
            first, legs = r["lim"][k]
            if first:                                        # 처음 건 것이 체결됐다: [바로 샀으면, 간 것, 지정가로 산 것, 그 차이]
                self.drop((k, 1), r["t"], now, went, legs[0][4], legs[0][4] - now)
            else:
                self.drop((k, 0), r["t"], now, went)

    def head_line(self):
        """으뜸(맨 위): 처음 건 것이 체결된 것들(지정가로 산 값으로) − 모든 신호를 지금처럼 바로 산 것. 체결된 것이 없으면 None."""
        return op.apart(self.piles[LIMITS[0], 1][2], self.piles["모두", ][0]) if (LIMITS[0], 1) in self.piles else None

    def told(self, k):
        """'체결 45번(30%): 그 값에 산 것 -0.31% ↔ 그것들을 바로 샀으면 -0.55% · 체결 안 된 것을 바로 샀으면 -0.09%'."""
        hit, miss = (self.piles.get((k, x)) for x in (1, 0))
        n = len(hit[0]) if hit else 0
        return "체결 %d번(%.0f%%)%s%s" % (n, 100.0 * n / self.n, ": 그 값에 산 것 %+.2f%% ↔ 그것들을 바로 샀으면 %+.2f%%" % (hit[2].mean(), hit[0].mean()) if hit else "", " · 체결 안 된 것을 바로 샀으면 %+.2f%%" % miss[0].mean() if miss else "")

    def lines(self, full=False):
        dot, head = " " if full else "·", self.head(full, "지정가로 샀으면(신호 때의 매수 1호가에 걸어 %d초, 안 되면 안 산다)" % WAIT)
        if not self.n:
            return [head] if self.left() else []
        c, front = self.head_line(), self.piles.get(("front", 1))
        if full:
            out = [head] + ["  %s — %s" % (name, self.told(k)) + (" · 아낀 것 %s · 간 것 %.0f%% ↔ %s" % (op.spread(self.piles[k, 1][3].error()), self.piles[k, 1][1].mean(), "%.0f%%" % self.piles[k, 0][1].mean() if (k, 0) in self.piles else "-") if (k, 1) in self.piles else "")
                            for k, name in (("limit", "값이 지나갔을 때만 산 것으로 치면(가장 나쁘게 본 것)"), ("front", "줄 맨 앞에 서 있었으면(가장 좋게 본 것)"))]
        else:
            out = [head + ". " + self.told("limit")]
        out.append("%s 하루에(다시 산 것까지): %s" % (dot, " · ".join("%s %s" % (name, self.day(k)) for k, name in self.ways.items())))
        if full:
            out += ["  지금 그대로와 대면(%s): %s · %s" % (name, self.gain(k), self.line[k, False].done().odds()) for k, name in self.ways.items() if k != "base" and self.line[k, False].done().n]
        if c:
            out.append("%s 으뜸 '지정가로 산 것 − 모두 바로 산 것': 한 번에 %s%s" % (dot, op.verdict(c), " · 줄 맨 앞이었으면(가장 좋게 본 것) %d번에 %+.2f%%" % (len(front[2]), front[2].mean()) if front and not full else ""))
        return out


PARTS = (Before, Clue, Pair, Limit, Table, Soon)             # 아침 글과 표에 내는 차례


# ---------------------------------------------------------------- 파일
def each(path, since=0.0):
    """cause.jsonl 의 줄을 하나씩, 같은 번호는 한 번만. 건너뛴 줄에는 None 을 낸다(부르는 쪽이 조금씩 나눠 읽을 수 있게)."""
    seen = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                r = None
                try:
                    x = json.loads(line)
                    if x["t"] >= since and x["id"] not in seen:
                        seen.add(x["id"])
                        r = x
                except (ValueError, KeyError, TypeError):
                    pass
                yield r


def morning(folder, at):
    """at(다음 09:00)의 아침 글에 붙일 줄들을 cause.txt 에 적어 둔다. 한 줄 더할 때마다 쉰다(yield) — 부르는 쪽이 나눠 한다."""
    sums = [x(at) for x in PARTS]
    for r in each(os.path.join(folder, ROWS), at - op.TELL_DAYS * 86400):
        for x in sums if r else ():
            x.add(r)
        yield
    lines = []
    for x in sums:
        lines += x.lines()
        yield
    ob.save_json(os.path.join(folder, TEXT), {"day": int(at // 86400), "lines": lines})


def recount(paths, flows):
    """받은 raw 와 flow 로 처음부터 다시 셈한 줄들, 산 차례로."""
    raw = {fn[:-len(".jsonl.gz")]: os.path.join(d, fn) for d, _, fns in os.walk(paths) for fn in fns if fn.endswith(".jsonl.gz")}
    out = []
    for d, _, fns in os.walk(flows):
        for fn in fns:
            oid = fn[:-len(".json.gz")]
            if fn.endswith(".json.gz") and oid in raw:
                with gzip.open(os.path.join(d, fn), "rt", encoding="utf-8") as f:
                    x = json.load(f)
                with gzip.open(raw[oid], "rt", encoding="utf-8") as f:
                    out += [r for r in walk(f, Flow(x["bins"], x["full"])) if r]
    return sorted(out, key=lambda r: r["t"])


def report(rows, now):
    """표: 세는 것과, 그 앞에 산 것은 참고로."""
    since = {Table: CAUSE_FROM, Before: SOON_FROM, Soon: SOON_FROM, Pair: NOON, Limit: NOON, Clue: CLUE_FROM}
    sums = [x(now) for x in PARTS] + [x(now, op.START, since[x], True) for x in PARTS]
    for r in rows:
        for x in sums:
            x.add(r)
    out, was = [], {}
    for x in sums[:len(PARTS)]:
        out += x.lines(True) or ["%s부터 산 것 가운데 다 본 것이 아직 없다" % op.since_text(since[type(x)])] * (type(x) in (Table, Soon))
    for x in sums[len(PARTS):]:
        was.setdefault(since[type(x)], []).extend(x.lines(True) if x.n else [])
    for t in sorted(was):
        if was[t]:
            out += ["", "(참고 — %s 앞에 산 것. 이 생각이 나온 뒤에 셈했지만, 그때의 9시 글들을 본 뒤라 증거로 치지 않는다)" % op.since_text(t)] + was[t]
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="떨어진 까닭까지 보고 손절했으면(주문 없음)")
    ap.add_argument("--dir", default=os.path.expanduser(os.environ.get("OB_PROBE_DIR", "~/ob_probe_state")), help="cause.jsonl 이 있는 폴더")
    ap.add_argument("--paths", help="받은 paths 폴더(raw 가 들어 있다). --flow 와 함께 적으면 처음부터 다시 셈한다")
    ap.add_argument("--flow", help="받은 flow 폴더")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")             # 윈도우에서 표를 파일로 받으면 cp949 라 '−' 에서 멈춘다
    if bool(a.paths) != bool(a.flow):
        print("--paths 와 --flow 는 함께 적는다")
        return 2
    print(report(recount(a.paths, a.flow) if a.paths else filter(None, each(os.path.join(a.dir, ROWS))), time.time()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
