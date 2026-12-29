#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""ob_paths — 산 뒤 4시간을 통째로 남기고, 다르게 팔았으면 얼마였을지를 나란히 적는다.
**주문 코드가 없고, 사고파는 판단에 아무것도 돌려주지 않는다.** ob_pilot 이 읽기마다 주문을 다 낸 뒤에 부르고, 여기서 난 탈은 부르는 쪽이 잡아 알리기만 한다.

왜 있나 (사용자 2026-12-27 "기록만 하자 일단", "대신 제대로, 나중에 충분히 검토가 가능하게 다방면으로")
  이익은 얇게 끝나는데 손절은 −2% 까지 간다. +0.2% 밑에서 힘이 빠진 것을 더 일찍 정리하면 나을지 물었다. 가짜 시장으로는 가려지지 않았다 —
  손실 하나하나는 작아지지만 돌아올 것까지 팔아 합은 같거나 나빴다. 그래서 파는 법은 그대로 두고, 실제 값으로 견줄 것을 모은다.
  **2026-12-28 밤부터 실제 매매의 손절은 −1% 다**(사용자 "손절 1퍼센트로 변경". 여기 견준 것이 쌓이기 전에 실매매의 손실을 보고 정했다 — ob_ready.py 의 blind). 지금 실제로 쓰는 법은 s10 이고,
  이름에 '(지금)' 이 붙어 있다. 견주는 기준(now · BASE)은 그때까지 쓰던 법, 곧 손절 −2% 로 그대로 둔다: 앞의 기록과 재기 전에 정한 으뜸 비교가 이어지고, 바꾼 것이 나은지도 그것과 대야 안다.
  **아래에서 '지금처럼' · '지금 방식' 은 now, 곧 손절 −2% 를 말한다.** 산 것에는 그 뒤로 −1% 에 팔고 곧 다시 산 것이 더 많이 들어온다. 그것도 산 것 하나로 센다.

무엇을 따라가나: 산 때부터 PATH_SEC(4시간 — 가장 오래 들고 있는 시간)까지. 판 뒤에도 끝까지 본다.
  buy     실제로 산 것 모두
  signal  사는 신호가 켜졌는데 사지 않은 것(자리가 없다 · 한도에 닿았다 …). 매도 1호가에 산 셈으로 친다. 산 셈 친 것이 '지금처럼' 팔린 뒤에도 켜져 있으면
          새로 시작한다(실제로도 팔고 나면 다시 산다). 들고 있는 동안의 신호는 어차피 사지 않을 것이라 세지 않는다.
  머리의 late = 그 신호가 급등한 뒤의 것인가(ob_pilot): "surge" 아직 3% 넘게 위 · "after" 내려왔지만 신호가 그때 그대로 · "" 아니다. late4 = 급등을 네 시간까지 기억하면 어떤가(거르는 데는
  쓰지 않는다). skip = 규칙이 거른 것: 1 급등한 뒤라서, 2 호가 차이가 지금의 한도(max_spread_pct)보다 넓어서(처음의 한도 0.5% 안의 것만).

셈에 넣는 것 (2026-12-28 08:20 KST 에 정했다)
  START(12/28 09:00 KST)부터 산 것만. 아래의 파는 법과 가르기 가운데 여럿이 그 앞에 실제로 판 것(HOLO · ZRO · SAHARA …)을 보고 나온 생각이라, 그것들까지 넣어 좋다고 하면 안 된다.
  산 것 · 안 산 신호 · 거른 것을 섞어 적지 않는다(제3세션 12/28). 거른 것으로는 파는 법을 고르지 않는다. '더 낫다' 는 산 것과 안 산 신호를 합쳐 셈한다.
  다시 띄운 뒤 30분은 사는 신호가 켜져 있는지 **모른다**. 모르는 것은 일찍 팔 까닭으로 치지 않는다(leave). 12/28 아침까지의 판은 꺼진 것으로 쳐서, 산 지 155초에 다시 띄우면
  그대로 +0.70% 인 것을 −0.90% 로 적었다(제3세션). raw 에는 다시 띄운 곳이 적혀 있어 --replay 하면 바로잡힌다.
  4시간을 끝까지 보았고 LOST 초(2분) 넘게 끊긴 데가 없는 것만 센다(whole). 뺀 것의 수는 적는다. 처음에는 산 지 65초에 시세가 끊긴 것도 마지막에 본 값에 판 셈 치고 넣었다(제3세션 12/28 밤).

신호가 종목을 잘 고르나 (사용자 12/28 "오르지도 못할 걸 사는 것 같다", 제3세션 12/28 "가장 중요한 연구"): 손실이 시장이 함께 내려서인지, 신호가 하필 내릴 종목을 골라서인지 가른다.
  신호가 켜진 그 읽기에서 **그때 살 수 있었지만 신호가 없던 종목들**(others)의 값을 머리에 적어 두고, VS 분 뒤마다 이 종목이 움직인 %와 그 종목들이 움직인 %의 평균을 나란히 적는다(vs).
  둘 다 1호가의 가운데로 재고 비용은 빼지 않는다. 살 수 있었다 = 그 분에 직전 조건에 맞고, 급등한 뒤가 아니고, 호가 차이가 한도 안이다 — 신호만 켜졌으면 샀을 것들이다. 급락 연구의 검증
  구간에는 기존 10종목을 넣지 않는다. 산 것 · 안 산 신호 · 거른 것을 저마다 견준다.
  재기 전에 정한 것(2026-12-28 11시): 으뜸은 산 것과 안 산 신호를 합친 **30분 뒤의 차이** 하나다(연구도 30분으로 쟀다). 나머지 때와 무리는 참고다. 말하는 기준은 아래와 같다(14일 · 30번 · 오차의 세 배).
    뚜렷이 위       신호가 종목을 고른다. 다만 그 차이가 왕복 비용(0.3% 안팎)보다 커야 그것만으로 남는다.
    뚜렷이 아래     신호가 거꾸로 고른다. 14일이 지나도 0 과 가려지지 않으면 고른다는 증거가 없는 것이다. 어느 쪽이든 파는 법보다 사는 신호를 다시 보는 것이 먼저다.
  거래가 많은 것과 호가 점수 가운데 무엇이 듣는지는 판단 줄(decisions_*.jsonl)에 종목마다 분마다 남아 있어 갈라 볼 수 있다(서버에는 14일치만 있다. 지워지기 전에 내려받아야 한다).

사는 쪽도 견준다 (사용자 2026-12-27 "처음부터 사서 떨어질 확률을 낮춰야지", 12/28 "오르지도 못할 걸 사는 것 같다"): 살 때의 모습(SIDES)으로 갈라 두 물음에 따로 답한다 —
  '지금처럼' 판 한 번 평균, 그리고 산 뒤 EARLY 분 안에 떨어진 비율(+0.5% 에 한 번도 못 가 보고 −1% 로 간 것). 가르는 값은 결과를 보기 전에 정했다. **으뜸 비교는 첫 줄(급등한 뒤인가)
  하나뿐이다.** 나머지는 참고다: 여럿 가운데 하나는 우연으로도 좋아 보인다. 아침 글에는 다섯을 적는다 — 급등을 4시간 기억하면, 호가 차이 0.2%, 30분 전보다 내려 있나, 점수 1.2, 신호가 1분 더 이어지나.
  '내리던 것은 사지 않는다' 가 나을 것 같지만 닷새치 연구에서는 그렇지 않았다: 신호 앞의 한 시간 동안 오르던 것은 한 번 평균 −0.30 ± 0.10%, 내리던 것은 −0.22 ± 0.12% (records.md).
  그래서 미리 거르지 않고 재어 본다.
  up = 바로 사지 않고 **오르는 것을 보고** 산다: 신호 뒤 SEE_SEC 안에 매수 1호가가 본전(산 값 + 양쪽 수수료)에 닿을 때, 그때의 매도 1호가로. 못 닿으면 사지 않는다. 더 비싸게 사는 대신 못 오르는 것을 뺀다.
  한 번에 얼마가 아니라 모두 얼마가 되는지는 자리 셋에 차례대로 사 본다(Line): 거르지 않기 · 급등만 거르기 · 내려오는 중까지 거르기 · 네 시간까지 기억해 거르기 · 호가 차이까지 거르기. 거른 자리에
  다른 것을 사는 것까지 들어간다. 네 시간은 2026-12-27 밤 HOLO 를 급등한 지 61분 만에 산 일에서 나왔다(1년치 분봉에서 3% 뛴 뒤에 사면 한 시간 뒤 −0.39%, 여섯 시간 뒤 −1.23%). 막히는 때가
  곱절이 넘어 바로 켜지 않고 견준다. 급등한 뒤 계속 내려오는 중인가 같은 다른 가르기는 raw 의 past 로 나중에 해 볼 수 있다(제3세션 12/28).
  이 견주기의 틀(떨어진 때를 나눠 보기, 두 물음을 따로 판정하기, 양쪽 무리가 다 넉넉할 때만 말하기, 차례대로 사 보기)은 제3세션의 검토(12/27)를 따랐다.

견주는 파는 법(RULES)은 결과를 보기 전에 정했다. 다른 것도 raw 로 나중에 돌려 볼 수 있지만, **으뜸 비교는 g8 대 now 하나뿐이다** — 여럿을 늘어놓으면 그 가운데 하나는 우연으로도 좋아 보인다.
  처음의 열둘(12/27 새벽): 넷은 손실 쪽(힘 게이지 8 · 4, 나쁜 채 5분, −1% 이고 나쁨), 셋은 손절 폭, 셋은 이익 쪽, 둘은 견줄 기준이다.
  셋(f1 · low · never)은 같은 날 14시에 사용자가 물은 것이다: "0.1% 만 위여도 되지 않나", "왜 꼭대기에서 못 팔지", "−0.27% 가 꼭대기였는데 −2.18% 까지 두는 것도 이상하다".
  넷(h60 · turn · turn0 · arm)은 같은 날 저녁 사용자가 "꺾인다는 걸 감지하는 걸 얘기한 건데 단순히 0.3% 떨어지면 파는 게 맞나" 하고 물은 것이다.
  지금 것은 5초마다 읽은 값이 한 번만 0.3% 낮아도 판다 — 살 만한 종목 열에 일곱은 호가 두세 칸이다. 제3세션의 검토 두 편(12/27)이 낸 방법을 지금 것과 나란히 적는다:
    h60    0.3% 넘게 내려온 채 60초 이어질 때만 판다. 0.6% 넘게 빠지면 바로. (HOLE 초 넘게 못 읽었으면 이어졌다고 치지 않고 다시 센다)
    turn   반등이 꼭대기를 못 넘고 저점을 깨면 판다(Eye). turn0 은 같은 것을 산 값 밑에서도 — 검토 글이 어느 쪽인지 적지 않아 둘 다.
    arm    지금 것은 +0.2% 위에서만 듣기 때문에, 그 밑으로 한꺼번에 빠지면 오히려 팔지 않는다. +0.5% 를 넘었던 것은 그때도 판다.
  가짜 시장에서는 h60 · turn · turn0 이 조금 나았고(한 번에 +0.01 ~ 0.02%p, 호가 칸이 클수록 더) 셋은 비슷했다. arm 은 그대로였다. 어느 것도 혼자서 비용(한 번 0.28% 안팎)을 넘지 못했다.
  하나(gone)는 12/28 새벽에 더했다. HOLO 가 산 뒤 한 번도 못 오르고 7분 만에 −2.47% 가 된 것을 보고 사용자가 "충분히 더 빨리 손절도 가능했을 텐데" 하고 물었고, 제3세션이
  "샀던 이유가 사라졌는데도 계속 들고 있는 구조" 라고 짚었다. 그 검토의 표(3분 동안 지켜본다 · 매수세가 살아 있으면 둔다 · −0.7% 밑이고 매수세가 약하고 저점이 낮아지면 나온다)를
  그대로 옮겼다: 산 지 WATCH 초가 지났고, 사는 신호가 꺼져 있고, 산 값에서 0.7% 넘게 내려온 채 산 뒤의 가장 낮은 값을 새로 쓰면 판다.
  가짜 시장 12가지로 미리 안 것(soft · never · gone, 2026-12-28): 지는 폭은 −2.2% → −1.1 ~ −1.5% 로 줄지만 이기는 비율이 72% → 50 ~ 61% 로 떨어져, 한 번 평균은 셋 다 조금 나빴고
  (−0.02 ~ −0.05%p), 팔고 다시 사는 비용까지 넣은 하루 합은 열두 가지 모두에서 나빴다. 가짜 시장은 신호가 꺼진 뒤 정말로 더 빠지는지를 모른다 — 그것을 실제 기록으로 본다.
  일곱(be · beoff · beoff30 · below · be3 · be3off · step)은 같은 날 아침에 더했다. SAHARA 가 수수료를 빼고 +0.23%, ZRO 가 +0.26% 까지 갔다가 둘 다 −2% 손절로 끝났다. 꺾임은 0.3% 내려온
  자리가 산 값 +0.2% 위라야 들으므로, 꼭대기가 산 값 +0.5%(수수료를 빼고 +0.4%)에 못 미치면 아예 듣지 않는다(830원에 샀으면 835원은 가야 한다). 제3세션이 짚은 그 빈틈을 본전에서 막아 본다:
    be       꼭대기에서 팔았으면 수수료를 빼고 0.2% 넘게 남았던 것이 본전 밑으로 내려오면 판다. be3 은 0.3%.
    beoff    거기에 사는 신호도 꺼져 있을 때만. be3off 는 0.3%.
    beoff30  신호가 꺼진 채 본전 밑에 30초 머물렀을 때만. 그 사이 본전을 되찾거나, 신호가 다시 켜지거나 모르게 되거나, HOLE 초 넘게 못 읽었으면 다시 센다. 12/28 밤까지의 이름은 be30 이고 신호와
             상관없이 본전 밑으로 내려온 때부터 셌다: 10초부터 본전 밑이고 신호가 60초에 꺼지면 90초가 아니라 60초에 팔았다(제3세션). 그 값과 섞이지 않게 이름을 바꿨다.
    below    거기에 점수가 아래 경계 밑이고(호가가 파는 쪽) 산 뒤의 가장 낮은 값을 새로 쓸 때만.
    step     꼭대기 높이에 따라: 0.2% 에 못 갔으면 gone 처럼, 0.5% 까지는 beoff 처럼, 0.5% 를 넘었으면 0.3% · 1% 를 넘었으면 0.5% · 2% 를 넘었으면 1.0% 꺾일 때 판다(STEPS. 검토에 2% 위는
             "더 허용" 이라고만 있어 1.0% 는 쓰기 세션이 정했다).
  가짜 시장 12가지로 미리 안 것(일곱, 같은 날 08:45): 본전에서 자주 팔수록 이기는 비율이 72% → 29 ~ 67% 로 떨어져 한 번 평균은 조금 나빴고(−0.01 ~ −0.07%p), 팔고 곧 다시 사는 비용까지
  넣은 하루 합은 열두 가지 모두에서 나빴다(below 가 가장 덜, step 이 가장 많이). 위와 같은 까닭으로 실제 기록으로 본다.
  먼저 판 것은 막은 손실만 세지 않는다: 놓친 이익, 판 뒤 산 값 +0.2% 위로 돌아온 것(came), 신호가 다시 켜져 또 산 값(back)까지 적는다(sooner_text).

손절 폭 — 한 번에 잃는 돈을 줄이면(Stops. 사용자 12/28 "매도시 손실율이 너무 크다", 제3세션의 같은 날 밤 '손절 손실 축소 우선 요청')
  같은 때 같은 값에 산 것을 손절 −2%(now) · −1.5 · −1.2 · −1(12/28 밤부터 실제로 쓰는 것) · −0.8 · −0.7% 와 단계별(stage) · −1% 에 본전 지키기를 합친 것(s10be)으로 저마다 판다. **처음 판 데까지만** 본다 — 팔고 다시 사는
  효과는 바로 아래에 따로 낸다. 모두 얼마, 이길 때와 질 때, 손익비, 본전이 되려면 얼마나 이겨야 하나, 1.5% 넘게 잃은 비율, 가장 나쁜 5% 의 평균, 먼저 팔아 막은 손실과 놓친 이익, 그 뒤 산 값 +0.2%
  위로 돌아온 것을 적고, 산 것과 안 산 신호로, 그리고 꼭대기에서 팔았으면 얼마였나로(본전에도 못 간 것 · 0.2% 까지 · 0.5% 까지 · 그 위) 나눠 한 번 평균을 댄다. 비용은 다 뺀 값이다.
    stage    한 번도 본전(산 값 + 양쪽 수수료)에 못 가 봤으면 −0.8% 에, 가 봤으면 −1% 에 손절. 꼭대기에서 팔았으면 수수료를 빼고 0.2% 넘게 남았던 것은 본전 밑으로 내려오면 판다. 그 위에서는
             지금처럼 꺾이면. 신호가 켜져 있어도 손절한다.
  재기 전에 정한 것(2026-12-28 21시): 폭이 여럿이라 그 가운데 하나는 우연으로도 좋아 보인다. 그래서 이 표의 화살표만으로는 고르지 않는다. 일찍 팔면 곧 다시 사므로 돈으로 이어지는 답은 다시 사는
  것까지 넣은 하루 손익이고, 거기서도 으뜸은 하나(s10be 대 now)뿐이다. 12/30 은 중간에 들여다보는 날이지 바꾸는 날이 아니다. 여기서 무엇이 나와도 저절로 바뀌지 않는다.
  (그날 밤 사용자가 −1% 로 바꿨다. 이 표를 아직 아무도 보지 않은 때였다 — 이 표에서 고른 값이 아니다.)
  돌아온 것의 수는 참고다: 많이 돌아왔다고 일찍 판 것이 손해는 아니다. 손해인지는 막은 손실과 놓친 이익으로 안다.
  1초마다 보면 나은지는 탐지기(ob_probe 의 stops)가 산 것마다 폭마다 적는다: 폭이 좁을수록 5초 사이에 지나쳐 버리는 몫이 크다.
  12/28 밤 앞의 줄에는 −0.7 · −0.8 · −1.2% 와 단계별이 없어 이 표에서 빠진다. raw 는 남아 있어, 내려받은 PC 에서 --replay 하면 START 부터의 것이 다 들어온다.

손실 쪽의 꺾임 — −1% 앞에서 알아보고 나오면(Fall. 사용자 12/29 아침 "수익이 나면 꺾임을 감지하고, 손실이 나면 꺾임을 감지하지 않습니다", 제3세션의 같은 때 요청 두 편)
  반등 실패를 보는 눈(turn · turn0)은 산 값 +0.5% 를 넘었던 것에만 뜨고, gone 은 −0.7% 밑에서만 듣고, g8 · g4 · bad5 는 값이 아니라 호가 점수를 본다. 처음부터 내리거나 본전 언저리에서 꺾인 것을 값의
  움직임으로 −1% 앞에서 알아보는 것은 low 하나뿐이었고, 그것도 −2% 손절에 붙여 댔다. 손절 −1% 는 마지막 안전장치로 두고 그 앞에서 나오는 넷을, 지금 쓰는 −1%(s10)와 나란히 적는다:
    s10fail  사용자의 표 그대로. ① 처음부터 내리는 것과 ② 본전 언저리에서 꺾인 것: 사는 신호가 꺼졌고, 꼭대기(잇따른 세 번의 가운데값)에서 0.3% 넘게 그리고 두 칸 넘게 내려왔다가 되오르다 말고 그 저점을
             깨면(상승 실패) 판다. 되오른 적 없이 0.6% 넘게 내려가도 판다. 몇 분이 지났는지는 보지 않는다. ③ 꼭대기에서 팔았으면 수수료를 빼고 0.2% 넘게 남았던 것: 본전 밑이면(s10be 와 같다). ④ 오르는 중: 지금 그대로.
    s10low   지금 이익 쪽에 쓰는 꺾임(신호가 꺼졌고 꼭대기에서 0.3%, 또는 10분째 새 고점 없음)을 산 값 밑에서도 똑같이.
    slim     제3세션의 폭: 본전에 못 가 봤으면 −0.8%, 본전 ~ +0.2% 까지 가 봤으면 −0.5%, 그 위는 본전에서, 꺾이면 지금처럼(지금의 꺾임은 꼭대기가 산 값 +0.5% 를 넘어야 들린다: '+0.5% 이상은 기존 꺾임' 과
             같은 말이라 따로 가르지 않았다). stage 는 본전에 닿은 것의 손절을 오히려 −1% 로 넓힌다(제3세션이 짚었다). 앞의 기록과 이어지게 stage 는 그대로 두고 따로 적는다.
    slimup   거기에, 꼭대기가 수수료를 빼고 1% 를 넘었으면 0.5%, 2% 를 넘었으면 0.8% 내려올 때까지 둔다(제3세션의 다른 편. 0.5% 에 못 갔으면 꺾임으로 팔지 않고 본전만 지킨다).
  재기 전에 정한 것(2026-12-29 08시, 그날의 9시 글이 오기 전): **12/29 09:00 KST 부터** 산 것만 센다(FALL_FROM). 그 앞의 MEME2 · FF · FF · VVV 네 손절을 보고 나온 생각이라, 그것들은 표에 참고로만 따로 적는다.
  으뜸은 **s10fail 과 s10 의 하루 손익 차이**(다시 사는 것까지) 하나다. 말하는 기준은 같다(14일 · 30번 · 오차의 세 배). 앞에 정한 으뜸들은 그대로다. 여기서 무엇이 나와도 저절로 바뀌지 않는다.
  너무 예민하면 돌아올 것까지 판다(사용자). 그래서 지금보다 먼저 판 것마다 막은 손실 · 놓친 이익과, 판 뒤 4시간 안에 산 값 +0.2% 위로 돌아온 수를 함께 적는다. 앞의 stage 와 s10be 도 같은 신호로
  하루에 얼마인지 적는다(제3세션).
  가짜 시장 12가지로 미리 안 것(같은 때, 지금 −1% 와 대어): 질 때의 평균은 −1.18% → −0.50 ~ −0.52% 로 반이 넘게 줄지만 이기는 비율이 53% → 19 ~ 21% 로 떨어져 한 번 평균은 조금 나빴고(−0.24% → −0.27 ~ −0.28%),
  곧 다시 사는 것까지 넣은 하루 손해는 넷 다 열두 가지 모두에서 더 컸다(한 종목 하루 −5.1% → −8.9 ~ −9.4%). 가짜 시장에서는 꺾인 뒤의 값이 앞날을 거의 말해 주지 않는다 — 실제로는 꺾인 것이 더 빠지는지를 기록으로 본다.

손익비 — 덜 잃는 법을 합치면(Ways. 사용자 12/28 "승률은 나쁘지 않은데 매도시 손실율이 너무 크다", 제3세션의 같은 날 오후 요청 두 편)
  이길 때는 조금, 질 때는 크게라서 절반을 이겨도 남지 않는다. 손절 −1% 는 지는 폭을 줄이지만 작은 이익이 손실로 바뀌는 것은 못 막고, 본전 지키기(be)는 그 반대다. 그래서 둘을 합친 것을
  지금 방식과 나란히 본다: 산 값에서 −1% 가 되는 것과 그 짝(s10be 는 be · s10beoff 는 beoff · s10beoff30 은 beoff30 · s10step 은 step) 가운데 먼저 듣는 쪽에 판다. 위의 손절 폭들도 함께 댄다.
  한 번이 아니라 **하루에** 얼마로 견준다. 일찍 팔면 곧 다시 사고 그때마다 비용을 낸다(AXIS 는 13:30 에 손절하고 13:36 에 다시 샀다). 그래서 판 뒤에도 신호를 따라 다시 사고팔기를 4시간
  끝까지 이어 가고(Chain → again), 그것들까지 자리 셋에 차례로, 실제처럼 하루 DAILY 번까지 넣는다(Line). 산 셈 친 것의 수, 이길 때와 질 때의 평균, 손익비, 본전이 되려면 얼마나 이겨야 하나,
  번 것 ÷ 잃은 것, 가장 깊은 낙폭, 나은 날의 수, 가장 많이 나은 날을 뺀 평균을 함께 적는다.
  '새 신호에만 다시 산다' 도 따로 견준다: 손해 보고 판 종목은 그 신호가 꺼졌다 새로 켜져야 다시 산다. 제3세션이 물은 것은 손절 뒤인데, 본전 밑에서 조금 잃고 판 뒤도 같은 물음이라 함께 넣었다.
  셋(FRESH)만 그렇게도 따라간다.
  재기 전에 정한 것(2026-12-28 19시 무렵): 으뜸은 **s10be 와 now 의 하루 손익 차이**(둘 다 판 뒤 바로 다시 산다) 하나다. 나머지는 참고다. 말하는 기준은 아래와 같다(14일 · 30번 · 오차의 세 배).
  30번은 신호의 수이고, 산 셈 친 것의 수는 줄마다 따로 적는다(제3세션).
  같은 날 21시에 셈 넷을 고쳤다. 제3세션이 이 판을 서버에 올리기 전에 찾았고, 이 견주기의 결과는 아직 아무도 보지 않은 때였다. ① 판 초는 둘째 자리까지, 새로 산 때는 그대로 적혀 있어, 같은
  읽기에 팔고 다시 산 것이 읽은 때의 끝자리에 따라 빠졌다(스물 가운데 열). 그것만으로 s10be 가 now 보다 낫다가 못하다로 뒤집혔다. 이제 SAME 초 안이면 같은 읽기로 보고 판 것을 먼저 친다.
  ② 4시간을 끝까지 못 본 것도 넣었다(위의 '셈에 넣는 것'). ③ 하루 200번을 지키지 않았다. ④ beoff30 의 30초를 신호가 꺼진 때부터 세지 않았다.
  이 판을 서버에 올린 뒤에 산 것만 센다(머리에 again 이 있다). 그 앞의 것에는 급등한 뒤인 분이 적혀 있지 않고, 이 생각이 나온 여섯 번(12/28 의 TAO · EGLD · AXIS …)도 그 앞의 것이다.
  그 여섯을 공개된 체결로 다시 세면 −267원이 +36 ~ +43원이 되지만, 그것을 보고 만든 규칙이라 증거가 아니다.
  가짜 시장 12가지로 미리 안 것(같은 때): (고치기 앞의 셈으로) 합친 넷은 지는 폭이 −2.2% → −0.6 ~ −0.7% 로 줄지만 이기는 비율이 72% → 26 ~ 36% 로 떨어져 한 번 평균은 −0.20% → −0.25 ~ −0.27% 이고, 다시 사는
  것까지 넣은 하루 합은 열두 가지 모두에서 지금보다 나빴다(두 배 넘게 잃었다). 새 신호에만 다시 사면 어느 방식이든 하루 합이 조금 나았다. 가짜 시장은 사는 신호가 무엇을 아는지 모른다 — 그것을
  실제 기록으로 본다. 여기서 무엇이 나와도 저절로 바뀌지 않는다.

  힘 게이지: 산 때 0. 1분마다 점수가 위 경계를 넘으면(사는 신호의 점수) 0 으로, 아니면 (아래 경계 − 점수) ÷ (위 경계 − 아래 경계) 만큼 움직인다(한 번에 +1 까지,
  0 밑으로는 안 간다). 호가가 나쁠수록 빨리 차고 좋아지면 준다. 값을 못 낸 분에는 그대로다. 차 있어도 +0.2% 위에서는 꺾이면 팔기에 맡긴다.

적는 것 (상태 폴더의 paths/ 한 곳. 이 폴더만 내려받으면 된다)
  raw/YYYYMMDD/<번호>.jsonl.gz   따라간 것 하나가 한 파일. 이것만으로 어떤 파는 법이든 처음부터 다시 돌려 볼 수 있다(--replay). 줄의 꼴:
      {"head": …}                산 값 · 산 때의 점수 · 직전 조건의 값 · 그때 시장
      {"past": [[초, 값], …]}    사기 전 네 시간의 1분마다의 값(1호가의 가운데. 초는 산 때부터라 −). 급등을 다르게 가르는 법을 나중에 해 보는 데 쓴다(12/28 아침까지의 것은 다시 띄우기 앞이 3분마다일 수 있다)
      [초, 매수 1호가, 매도 1호가, 매수 15단 합, 매도 15단 합, 매수 5단 합, 매도 5단 합, 앞 줄부터의 거래대금(못 읽었으면 null), 마지막 체결가]
                                 읽을 때마다(5초). 초는 산 때부터 센 것이라 사기 전은 −, 사기 30분 전부터 있다. 못 읽은 때는 줄이 없다.
      {"v": [초, 신호, 직전 조건, 30분 거래대금, 점수, 매수 순위, 매도 순위, 쏠림 순위], "mk": [BTC 값, 1분 변화, 30분 변화, 30분 동안 오른 종목의 %]}
                                 1분마다. 변화는 모든 종목의 가운데값(%). v 가 짧으면 그 분에 값을 못 낸 것이다. "late": 1 이 붙은 분은 신호가 켜져 있어도 급등한 뒤라 사지 않는다.
      {"vs": [분, 이 종목이 움직인 %, 견줄 종목들의 평균 %, 그 가운데 이 종목보다 덜 오른 것의 %, 그 수]}   신호 뒤 VS 분마다. 신호 때의 값은 머리에 있다: mid = 이 종목, rest = 견줄 종목들
      {"cuts": [아래 경계, 위 경계, 거래 많음 경계]}   그 종목의 경계가 바뀔 때마다 · {"sell": …} 실제로 판 줄(장부 그대로) · {"restart": 1} 프로그램을 다시 띄운 곳
  open/<번호>.jsonl              따라가는 중인 것. 다시 띄우면 이것을 처음부터 먹여 이어 간다 — 상태를 따로 두지 않는다.
  whatif.jsonl                   끝난 것마다 한 줄: 파는 법마다 [초, 까닭, 수수료 뺀 %], 꼭대기에서 얼마나 내려와 팔았고 판 뒤 4시간까지 얼마나 더 올랐나(far), 그 가운데 '지금처럼' 팔 때까지의 것(till),
                                 먼저 판 뒤 신호가 다시 켜진 첫 분(back), 같은 때 다른 종목과 견준 것(vs), 4시간을 끝까지 봤나(full)와 가장 오래 끊긴 초(hole), WAYS 와 FALL 로 판 뒤 다시 사고판 것들
                                 (again = {파는 법: [바로 다시, 새 신호에만(FRESH 에 있는 것만)]}, 하나에 [산 초, 산 값, 판 초, 까닭(end = 4시간이 다 됐다), 수수료 뺀 %, 그 신호가 켜진 초, 점수]),
                                 오르는 것을 보고 샀으면(up), 실제로 판 것, 가장 높고 낮았던 때, 몇 분 뒤의 값, 몇 분 안에 가장 높고 낮았던 값(soon), 어디까지 내려갔다 돌아왔나.
  raw 는 KEEP_DAYS 지나면 지운다(남은 디스크가 MIN_FREE_MB 의 두 배 밑이면 30일). MIN_FREE_MB 밑이면 새로 만들지 않는다. whatif.jsonl 은 지우지 않는다.

  '더 낫다 · 더 나쁘다' 는 같은 날 산 것을 한 덩이로 세어(시장을 함께 탄다) MIN_DAYS 이상이고 MIN_EACH 번 이상이고, 차이가 오차의 WIDE 배를 넘을 때만 적는다.
  날마다 들여다보면 두 배쯤은 우연으로도 자주 넘기 때문에 세 배로 한다. 두 무리를 댈 때는 날 수도 번 수도 적은 쪽으로 본다.
  기존 10종목의 2026-12-24 ~ 2027-01-13 은 급락 연구의 검증 구간이라 적기만 하고, 1/14 까지는 표와 아침 줄에서 뺀다(몇 개를 뺐는지는 적는다).

쓰기
  python3 ob_paths.py                                       지금까지 모은 것의 표
  python3 ob_paths.py --dir 받은폴더 --replay               raw 를 처음부터 다시 돌린 표. 서버에서 말고, 내려받은 PC 에서 한다(윈도우면 python). 이 파일과 ob_pilot.py 가 한 폴더에 있으면 된다
  python3 ob_paths.py --dir 받은폴더 --rule gauge=6,stop=0.015 --rule wait=120     다른 파는 법도 함께(BASE 에서 다른 값만 적는다)
"""
import argparse
import array
import bisect
import datetime
import gzip
import heapq
import json
import math
import os
import shutil
import sys
import time
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import fcntl  # noqa: F401
except ImportError:                # 윈도우에는 없다. ob_pilot 이 매매를 하나만 띄우는 데 쓰는 것이라, 내려받은 PC 에서 표를 내는 데는 빈 것이면 된다
    sys.modules["fcntl"] = types.ModuleType("fcntl")
import ob_pilot as ob  # noqa: E402  (점수 · 파는 규칙을 그대로 불러 쓴다)

PATH_SEC = 14400                   # 산 뒤 따라가는 시간
LATE_SEC = 600                     # 그때까지 다 팔리지 않았거나 호가가 안 읽히면 이만큼 더 기다린다
MAX_OPEN = 100                     # 함께 따라가는 수가 이만큼이면 사지 않은 신호는 새로 시작하지 않는다(산 것은 늘 따라간다)
KEEP_DAYS, MIN_FREE_MB = 90, 1000  # 하나에 60KB 안팎, 하루 200 ~ 400개면 하루 20MB 안팎
MIN_DAYS, MIN_EACH, WIDE = 14, 30, 3                         # 차이가 있다고 말하려면(맨 위)
HOLE = ob.DEFAULTS["gap_tol_sec"]  # 읽기가 이보다 오래(초) 끊겼으면 이어진 것으로 치지 않는다
LOST = 120                         # 4시간 가운데 한 번이라도 이보다 오래(초) 끊겼으면 견주는 데 쓰지 않는다(whole)
SAME = 1.0                         # 이만큼(초) 안이면 같은 읽기다: 초는 둘째 자리까지만 적고(60.004 와 60.00), 읽기는 5초마다다
DAILY = ob.HARD_MAX["max_entries_per_day"]                   # 하루(09:00 KST 부터)에 살 수 있는 수. 차례대로 사 보는 셈(Line)도 실제 매매처럼 지킨다
TELL_DAYS = 30                     # 아침 글은 이만큼의 것으로 센다: 만드는 몇 초 동안은 팔지도 못한다(09:00 이다). 처음부터 다 센 것은 PC 에서 표로 본다
FEE = ob.DEFAULTS["fee"]
MARKS = (1, 3, 5, 10, 20, 30, 60, 120, 180, 240)             # 산 뒤 몇 분의 값을 적나
VS, VS_TELL, VS_MAIN, VS_LEAST = (1, 5, 15, 30, 60, 240), (5, 30, 240), 30, 3      # 신호 뒤 몇 분에 다른 종목과 견주나 · 아침 글에 적는 것 · 으뜸 · 견줄 종목이 이보다 적으면 세지 않는다
SOON, EARLY = (1, 3, 5, 15, 30), 30                          # 산 뒤 몇 분 안에 가장 높고 낮았던 값을 적나. '처음부터 떨어졌다' 는 EARLY 분 안의 것만(사는 신호를 고른 길이다)
LEVELS = (-3, -2, -1.5, -1, -0.5, 0.5, 1, 2, 3, 5)           # 산 값에서 이만큼(%) 간 적이 있나
BASE = {"target": 0.02, "stop": 0.02, "hold_sec": PATH_SEC, "fade_sec": 600, "fade_min": 0.002, "fade_gap": 0.003}       # 견주는 기준: 2026-12-28 밤까지 실제로 쓰던 파는 법(#681)
RULES = {                                                    # {이름: (읽을 이름, BASE 에서 다른 것)}
    "now": ("손절 −2%(12/28 까지)", {}),
    "g8": ("힘이 다 빠지면", {"gauge": 8}),
    "g4": ("힘이 반쯤 빠지면", {"gauge": 4}),
    "bad5": ("호가가 나쁜 채 5분이면", {"bad": 5}),
    "soft": ("−1% 이고 호가도 나쁘면", {"soft": 0.01}),
    "s07": ("손절 −0.7%", {"stop": 0.007}),
    "s08": ("손절 −0.8%", {"stop": 0.008}),
    "s10": ("손절 −1%(지금)", {"stop": 0.01}),                                # 12/28 밤부터 실제로 쓰는 것. 실제로 켜는 값(start_live.sh)과 같은지는 검사로 지킨다
    "s12": ("손절 −1.2%", {"stop": 0.012}),
    "s15": ("손절 −1.5%", {"stop": 0.015}),
    "s30": ("손절 −3%", {"stop": 0.03}),
    "any": ("힘이 붙어 있어도 꺾이면", {"any": 1}),
    "w5": ("+0.5% 위에서 0.5% 꺾이면", {"fade_min": 0.005, "fade_gap": 0.005}),
    "w10": ("+1% 위에서 0.5% 꺾이면", {"fade_min": 0.01, "fade_gap": 0.005}),
    "f1": ("+0.1% 위에서 0.3% 꺾이면", {"fade_min": 0.001}),                 # 0.1% = 양쪽 수수료, 곧 본전
    "low": ("꺾이면 산 값 밑에서도", {"fade_min": -0.02}),                    # 10분째 제자리인 것도
    "never": ("한 번도 본전에 못 간 것은 −1% 에", {"never": 0.01}),
    "gone": ("신호가 꺼졌고 −0.7% 밑으로 더 내려가면", {"gone": 0.007}),
    "be": ("+0.2% 갔다가 본전 밑이면", {"keep": 0.002}),                      # 갔다 = 꼭대기에서 팔았으면 수수료를 빼고도 그만큼 남았다
    "beoff": ("+0.2% 갔다가 본전 밑이고 신호도 꺼졌으면", {"keep": 0.002, "off": 1}),
    "beoff30": ("+0.2% 갔다가 신호가 꺼진 채 본전 밑 30초면", {"keep": 0.002, "off": 1, "long": 30}),
    "below": ("+0.2% 갔다가 본전 밑에서 호가도 나쁘고 저점을 새로 쓰면", {"keep": 0.002, "off": 1, "dip": 1}),
    "be3": ("+0.3% 갔다가 본전 밑이면", {"keep": 0.003}),
    "be3off": ("+0.3% 갔다가 본전 밑이고 신호도 꺼졌으면", {"keep": 0.003, "off": 1}),
    "step": ("꼭대기 높이에 따라 단계별로", {"keep": 0.002, "off": 1, "gone": 0.007, "steps": 0.01}),
    "stage": ("손절을 단계별로", {"first": 0.008, "stop": 0.01, "keep": 0.002}),              # 본전에 못 가 봤으면 −0.8%, 가 봤으면 −1%, +0.2% 를 넘었으면 본전
    "s10be": ("손절 −1% + 본전 지키기", {"stop": 0.01, "keep": 0.002}),       # 아래 넷 = s10 과 be · beoff · beoff30 · step 을 합친 것
    "s10beoff": ("손절 −1% + 신호가 꺼졌을 때만 본전 지키기", {"stop": 0.01, "keep": 0.002, "off": 1}),
    "s10beoff30": ("손절 −1% + 신호가 꺼진 채 30초면 본전 지키기", {"stop": 0.01, "keep": 0.002, "off": 1, "long": 30}),
    "s10step": ("손절 −1% + 꼭대기 높이에 따라 단계별로", {"stop": 0.01, "keep": 0.002, "off": 1, "gone": 0.007, "steps": 0.01}),
    "s10fail": ("손절 −1% + 상승 실패 감지", {"stop": 0.01, "keep": 0.002, "fail": 1, "wait": 1e9, "fast": 0.006, "deep": 1}),      # 아래 넷 = 손실 쪽에서도 꺾임을 보는 것(맨 위 '손실 쪽의 꺾임')
    "s10low": ("손절 −1% + 지금의 꺾임을 산 값 밑에서도", {"stop": 0.01, "fade_min": -0.02}),
    "slim": ("오를수록 손절을 좁게", {"first": 0.008, "mid": 0.005, "stop": 0.01, "keep": 0.002}),
    "slimup": ("오를수록 손절을 좁게 + 많이 오른 것은 더 놔두기", {"first": 0.008, "mid": 0.005, "stop": 0.01, "keep": 0.002, "steps": 0.008}),
    "h60": ("0.3% 꺾인 채 1분 이어지면", {"wait": 60, "fast": 0.006}),
    "turn": ("반등에 실패하면", {"fail": 1, "wait": 60, "fast": 0.006}),
    "turn0": ("반등에 실패하면(산 값 밑에서도)", {"fail": 1, "wait": 60, "fast": 0.006, "arm": 0.005}),
    "arm": ("+0.5% 를 넘었던 것은 산 값 밑에서도 꺾이면", {"arm": 0.005}),
    "old": ("예전처럼 +2% 에", {"fade_sec": 0}),
    "hold": ("4시간 그냥 들고", {"fade_sec": 0, "target": 99.0, "stop": 0.99}),
}
MAIN = "g8"                                                  # 으뜸 비교: 이것 대 now
WON, BAD = 60.0, -1.5                                        # 1% 가 몇 원인가(한 번에 6,000원씩 산 셈) · 크게 잃은 것 = 수수료를 빼고 이만큼(%) 밑
STOPS = {"now": "−2%(12/28 까지)", "s15": "−1.5%", "s12": "−1.2%", "s10": "−1%(지금)", "s08": "−0.8%", "s07": "−0.7%", "stage": "단계별", "s10be": "−1% + 본전 지키기"}      # 손절 폭마다, 처음 산 것만(맨 위 '손절 폭')
WAYS = dict(STOPS, be="본전 지키기만", s10beoff="−1% + 본전(신호가 꺼졌을 때만)", s10beoff30="−1% + 본전(꺼진 채 30초면)", s10step="−1% + 꼭대기 높이에 따라")      # 다시 사는 것까지 끝까지 따라가는 것(맨 위 '손익비')
BOTH, FRESH = "s10be", ("now", "s10be", "stage")             # WAYS 의 으뜸(대 now) · 새 신호에만 다시 사는 것도 함께 따라가는 것
FALL = {"s10": "−1%만(지금)", "s10fail": "상승 실패 감지", "s10low": "지금의 꺾임을 손실 쪽에도", "slim": "오를수록 손절을 좁게", "slimup": "거기에, 많이 오른 것은 더 놔두기"}      # 맨 위 '손실 쪽의 꺾임'. 첫 것이 견주는 기준 = 지금 실제로 쓰는 법
CHAINS = tuple(dict(WAYS, **FALL))                           # 판 뒤 다시 사는 것까지 따라가는 것 모두
STEPS = ((0.02, None), (0.01, 0.005), (0.005, 0.003))        # steps: 꼭대기가 수수료를 빼고 이만큼 넘었으면, 이만큼(None = 파는 법마다 적힌 steps) 꺾일 때 판다. 그 밑에서는 본전만 지킨다
START = 1798416000                                           # 12/28 09:00 KST. 이때부터 산 것으로만 센다(맨 위)
FALL_FROM = START + 86400                                    # 12/29 09:00 KST. FALL 은 이때부터 산 것으로만 센다
WATCH = 180                                                  # gone: 산 뒤 이만큼(초)은 지켜보기만 한다
SEE_SEC = 300                                                # '오르는 것을 보고 산다' 가 기다리는 시간
MORE = ("gauge", "bad", "soft", "never", "gone", "first", "mid", "keep", "off", "long", "dip", "steps", "any", "wait", "fast", "fail", "arm", "deep")       # BASE 에 없지만 --rule 로 적을 수 있는 이름
TELL = (MAIN, "gone", "f1", "low", "be", "beoff", "beoff30", "below", "be3", "be3off", "step", "arm", "h60", "turn")       # 아침 글의 '그 밖의 파는 법'. 나머지는 표에
KINDS = ("산 것", "안 산 신호", "급등해서 거른 것", "호가 차이로 거른 것")      # 뒤의 둘 = 머리의 skip 1 · 2
SIDES = (                                                    # 살 때의 모습으로 가르기: (이런 것, 그 밖, 값, 경계, 함께 세는 거른 것, 아침 글에 적나). 값이 경계 이상이면 이런 것
    ("급등한 뒤", "그 밖", lambda r: {"": 0, "surge": 1, "after": 1}.get(r.get("late")), 1, 1, False),     # 아침 글에서는 '급등해서 거른 것' 줄에 붙인다
    ("그 가운데 아직 3% 넘게 위", "그 밖", lambda r: {"": 0, "surge": 1}.get(r.get("late")), 1, 1, False),
    ("그 가운데 내려왔지만 신호가 그때 그대로", "그 밖", lambda r: {"": 0, "after": 1}.get(r.get("late")), 1, 1, False),
    ("급등을 4시간 기억하면 더 걸리는 것", "급등이 없던 것", lambda r: None if r.get("late") != "" or r.get("late4") is None else float(bool(r["late4"])), 1, 0, True),
    ("호가 차이 0.2% 넘음", "0.2% 안", lambda r: wide(r), 0.2, 2, True),
    ("30분 전보다 내려 있음", "올라 있음", lambda r: None if r["at"].get("chg30") is None else -r["at"]["chg30"], 1e-9, 0, True),
    ("신호 점수가 아주 높음(1.2 넘음)", "그보다 낮음", lambda r: (r.get("sig") or {}).get("score"), 1.2, 0, True),
    ("신호가 1분 더 이어짐", "막 켜짐", lambda r: r["at"].get("on"), 30, 0, True),                            # 1분에 한 번 보지만 5초 간격으로 읽어 58초일 때도 있다
    ("한 시간 전보다 2% 넘게 오름", "그 밖", lambda r: r["at"].get("chg60"), 2.0, 0, False),
    ("직전 4시간의 위쪽 절반", "아래쪽 절반", lambda r: r["at"].get("place"), 0.5, 0, False))
SHORT = " · 끝까지 못 봤거나 2분 넘게 끊겨 뺀 것 %d"
PEAKS = (0.0, 0.2, 0.5, 1.0, 2.0)                            # 꼭대기(수수료를 뺀 %)를 가르는 값(제3세션 12/28). 0.0025 의 여유 = 파는 법의 '산 값 +0.1% + 얼마' 와 같은 데서 갈리게
PEAK_NAMES = ("본전에도 못 간 것", "0 ~ 0.2%", "0.2 ~ 0.5%", "0.5 ~ 1%", "1 ~ 2%", "2% 넘게")


# ---------------------------------------------------------------- 계산(파일 · 네트워크 없음)
def step_of(px):
    """업비트 원화 호가 한 칸(2026-12-27 전 종목 호가창과 맞춰 봤다. USDT · USDC 만 다르고, 둘은 사지 않는다)."""
    for least, one in ((1e6, 1000), (5e5, 500), (1e5, 100), (5e4, 50), (1e4, 10), (5e3, 5), (100, 1)):
        if px >= least:
            return one
    return 10.0 ** (math.floor(math.log10(px)) - 2)


class Eye(object):
    """꺾임을 알아보는 눈. wait 이 있는 파는 법마다 하나씩 두고 읽을 때마다 보여 준다(see) → 지금 꺾여 있나. 힘과 +0.2% 바닥은 leave 가 본다.
    기다리기(h60): 꼭대기에서 fade_gap 넘게 내려온 채 wait 초가 지났다. 그 안으로 다시 올라오면 처음부터 센다.
    반등 실패(turn): 꼭대기 = 잇따른 세 번의 가운데값 가운데 가장 높았던 것(한 번 튄 값은 꼭대기가 아니다). 그것이 fade_min + fade_gap(+0.5%) 위일 때, fade_gap 넘게 그리고 두 칸 넘게
      내려오면 지켜본다. 꼭대기를 되찾으면 처음부터. 저점에서 한 칸이라도 올라왔다가 그 저점을 깨거나, wait 초 안에 꼭대기를 못 찾으면 꺾인 것이다.
    둘 다 fast 만큼(turn 은 두 칸 넘게도) 빠지면 기다리지 않는다. HOLE 초 넘게 못 읽었으면 그 사이를 모르므로 wait 은 지금부터 다시 센다(제3세션 12/27).
    deep = 꼭대기가 어디든 본다(산 뒤 한 번도 못 오른 것까지)."""

    def __init__(self, r, entry):
        self.r, self.least = r, 0.0 if r.get("deep") else entry * (1 + r["fade_min"] + r["fade_gap"]) * (1 - ob.TOL)
        self.last, self.top, self.t0, self.low, self.up = [], 0.0, None, 0.0, False      # t0 = 지켜보기 시작한 초, low = 그 뒤의 저점, up = 저점에서 올라온 적이 있다
        self.prev = None                                     # 앞에 읽은 초

    def see(self, sec, bb):
        r, fell = self.r, lambda gap: bb <= self.top * (1 - gap) * (1 + ob.TOL)      # noqa: E731
        blind, self.prev = self.prev is not None and sec - self.prev > HOLE, sec
        if blind:
            self.last, self.t0 = [], None if self.t0 is None else sec
        if not r.get("fail"):
            self.top = max(self.top, bb)
            self.t0 = None if not fell(r["fade_gap"]) else sec if self.t0 is None else self.t0
            return self.t0 is not None and (sec - self.t0 >= r["wait"] or fell(r["fast"]))
        self.last = (self.last + [bb])[-3:]
        if self.t0 is not None and bb >= self.top * (1 - ob.TOL):
            self.t0 = None
        if len(self.last) == 3:
            self.top = max(self.top, sorted(self.last)[1])
        two, broke = bb <= (self.top - 2 * step_of(bb)) * (1 + ob.TOL), False
        if self.t0 is None:
            if self.top < self.least or not two or not fell(r["fade_gap"]):
                return False
            self.t0, self.low, self.up = sec, bb, False
        elif bb < self.low:
            self.low, broke = bb, self.up
        elif bb > self.low:
            self.up = True
        return broke or sec - self.t0 >= r["wait"] or (two and fell(r["fast"]))


def leave(r, bb, entry, held, top, still, strong, off, g, bad, seen=None, lower=False, under=0.0):
    """파는 법 r 이면 지금 파나 → 까닭 또는 None. 손절 · 시간 · 꺾임은 실제로 쓰는 ob_pilot.exit_reason 그대로이고, 그보다 일찍 파는 것만 여기서 더한다.
    strong = 사는 신호가 켜져 있다, off = 꺼진 것을 안다. 둘 다 아니면 **모르는 것**이다(다시 띄운 뒤 30분, 값을 STRONG_SEC 넘게 못 냈을 때): +0.2% 위에서는 실제 매매처럼
      힘이 없는 것으로 보지만, 그 밑에서는 일찍 팔 까닭으로 치지 않는다(제3세션 12/28: 산 지 155초에 다시 띄우자 켜져 있던 신호를 꺼졌다고 보고 +0.70% 가 −0.90% 로 적혔다).
    g = 힘 게이지, bad = 점수가 아래 경계 밑인 채로 이어진 분. never 는 산 뒤 한 번도 본전(산 값 + 양쪽 수수료)에 못 간 것에만 듣는다. lower = 산 뒤의 가장 낮은 값을 지금 새로 썼나(gone).
    seen = 눈(Eye)이 있는 파는 법에서 지금 꺾여 있나(None = 눈이 없다). arm 은 한 번 그만큼 올랐던 것이면 fade_min 밑에서도 꺾임으로 판다.
    under = 본전 밑이고 신호도 꺼진 것을 안 채로 몇 초째인가(keep 과 long). dip = 거기에 더해 점수도 아래 경계 밑이고 산 뒤의 가장 낮은 값을 새로 쓸 때. steps = 꺾임의 폭을 꼭대기 높이로 정한다(STEPS).
    first = 산 뒤 한 번도 본전에 못 간 동안의 손절 폭(신호가 켜져 있어도 듣는다), mid = 가 본 뒤의 것. 없으면 stop 하나다.
    deep = 눈은 fade_min 밑에서만 더 보는 것이다: 그 위의 꺾임은 지금처럼 꼭대기에서 fade_gap 이다."""
    strong = not r.get("any") and (strong or not (off or bb >= entry * (1 + BASE["fade_min"]) * (1 - ob.TOL)))
    why = ob.exit_reason(bb, entry, held, r, top if seen is None or r.get("deep") else bb, still, strong)      # 눈이 있으면 꺾임은 눈이 정한다(꼭대기 = 지금이면 꺾임이 아니다)
    if why == "turn" and r.get("steps") and not (still >= r["fade_sec"] and bb >= entry * (1 + r["fade_min"] + r["fade_gap"]) * (1 - ob.TOL)):      # 10분째 새 고점이 없어 파는 것은 그대로 둔다
        gap = next((gap or r["steps"] for least, gap in STEPS if top >= entry * (1 + 2 * FEE + least) * (1 - ob.TOL)), 1.0)
        why = why if bb <= top * (1 - gap) * (1 + ob.TOL) else None
    even = entry * (1 + 2 * FEE) * (1 - ob.TOL)
    if why or bb <= entry * (1 - r.get("first" if top < even else "mid", 1.0)) * (1 + ob.TOL):
        return why or "stop"
    if not strong and (seen if seen is not None else "arm" in r and bb <= top * (1 - r["fade_gap"]) * (1 + ob.TOL)):
        if r.get("deep") or bb >= entry * (1 + r["fade_min"]) * (1 - ob.TOL) or top >= entry * (1 + r.get("arm", 1e9)) * (1 - ob.TOL):
            return "turn"
    if bb < even and top >= entry * (1 + 2 * FEE + r.get("keep", 1e9)) * (1 - ob.TOL):
        if not (strong and r.get("off")) and under >= r.get("long", 0) and (not r.get("dip") or (bad and lower)):
            return "even"
    if not strong and bb < entry * (1 + r["fade_min"]) * (1 - ob.TOL) and (
            g >= r.get("gauge", 1e9) or bad >= r.get("bad", 1e9) or (bad and bb <= entry * (1 - r.get("soft", 1.0)) * (1 + ob.TOL))
            or (top < even and bb <= entry * (1 - r.get("never", 1.0)) * (1 + ob.TOL))
            or (lower and held >= WATCH and bb <= entry * (1 - r.get("gone", 1.0)) * (1 + ob.TOL))):
        return "weak"
    return None


def began(t, sec, on, blind):
    """on 인 채로 이어진 첫 초(t = 앞의 답). on 이 아니면 None, 그 사이를 못 읽었으면 지금부터 다시 센다."""
    return None if not on else sec if t is None or blind else t


class Chain(object):
    """파는 법 r 로 판 뒤에도 신호를 따라 다시 사고팔기를 4시간 끝까지 이어 간 것(맨 위 '손익비'). 살 때마다 산 값 · 꼭대기 · 저점을 새로 센다.
    신호가 켜져 있는 분의 매도 1호가에 산다. 판 그 읽기에도 켜져 있으면 바로 산다(실제 매매도 팔고 나서 사는 차례다). fresh = 손해 보고 판 뒤에는 그 신호가 꺼졌다 새로 켜져야 산다.
    점수를 보는 파는 법은 여기서 볼 수 없다(CHAINS 에는 없다). 눈(Eye)은 살 때마다 새로 뜬다."""

    def __init__(self, r, fresh):
        self.r, self.fresh, self.leg, self.lost, self.got = r, fresh, None, None, []      # leg = 다시 사서 들고 있는 것, lost = 마지막으로 손해 보고 판 초, got = 판 것마다 row 의 again 한 줄

    def tick(self, sec, bb, ask, blind, strong, off, sig):
        """처음 것을 판 읽기부터 부른다. sig = 지금 살 수 있는 신호의 (점수, 켜진 초), 없으면 None."""
        g = self.leg
        if g:
            lower = bb < g["low"]
            if bb > g["top"]:
                g["top"], g["t_top"] = bb, sec
            g["low"] = min(g["low"], bb)
            g["dark"] = began(g["dark"], sec, off and bb < g["ask"] * (1 + 2 * FEE) * (1 - ob.TOL), blind)
            why = leave(self.r, bb, g["ask"], sec - g["sec"], g["top"], sec - g["t_top"], strong, off, 0.0, 0, g["eye"] and g["eye"].see(sec, bb), lower, 0.0 if g["dark"] is None else sec - g["dark"])
            if why:
                self.got.append(self.line(sec, why, bb))
                self.leg = None
                self.sold(sec, self.got[-1][4])
        if sig and self.leg is None and sec < PATH_SEC and not (self.fresh and sig[1] < self.lost):
            self.leg = {"sec": sec, "ask": ask, "top": 0.0, "t_top": sec, "low": 1e18, "dark": None, "sig": sig, "eye": Eye(self.r, ask) if self.r.get("wait") else None}

    def sold(self, sec, net):
        self.lost = sec if net <= 0 else -1e18               # 이익에 팔았으면 막을 것이 없다

    def line(self, sec, why, bb):
        g = self.leg
        return [g["sec"], g["ask"], sec, why, round(100.0 * (bb * (1 - FEE) / (g["ask"] * (1 + FEE)) - 1), 4), g["sig"][1], g["sig"][0]]


class Trace(object):
    """산 것 하나의 4시간. 적는 줄을 그대로 차례로 먹는다(feed) → 파는 법마다 언제 얼마에 팔렸을지가 나온다.
    적으면서 낸 결과와, 적어 둔 파일을 나중에 다시 먹여 낸 결과가 같다 — 그래서 다시 띄울 때도 파일만 다시 먹인다."""

    def __init__(self, head, rules=None):
        self.head, self.lines, self.raw = head, [], True     # lines = 아직 파일에 안 쓴 줄, raw = 파일에 적고 있나
        self.rules = {k: dict(BASE, **more) for k, (_name, more) in (rules or RULES).items()}
        self.eyes = {k: Eye(r, head["entry"]) for k, r in self.rules.items() if r.get("wait")}
        self.cuts, self.g, self.bad = None, 0.0, 0
        self.t_on = self.t_val = head.get("t_on")            # 사는 신호가 켜져 있던 마지막 분, 값을 낸 마지막 분. None = 모른다
        self.top, self.low, self.t_top, self.t_low = 0.0, 1e18, 0.0, 0.0
        self.last, self.hole, self.n, self.minutes, self.full = head["from"], 0.0, 0, 0, False
        self.out, self.far, self.marks, self.lv, self.k = {}, {}, {}, {}, 0      # far = {파는 법: [그때까지의 꼭대기, 판 뒤 가장 높았던 값, 판 값]}
        self.real, self.closed, self.cumv = None, False, None
        self.soon, self.j = {}, 0                            # {분: [그 안에 가장 높았던 값, 가장 낮았던 값](산 값에서 %)}
        self.t_dark, self.back, self.up = None, {}, None     # t_dark = 본전 밑이고 신호도 꺼져 있는 것이 시작된 때, back = {'지금처럼' 보다 먼저 판 법: 그 뒤 사는 신호가 처음 켜져 있던 [초, 매도 1호가]}, up = 오르는 것을 보고 산 것
        on = head.get("at", {}).get("on")
        self.run, self.sig = None if on is None else round(head["from"] - on, 2), None      # run = 지금 신호가 켜진 초(꺼져 있거나 모르면 None), sig = 살 수 있는 신호가 켜져 있던 마지막 분의 (초, 점수)
        self.again = {(k, fresh): Chain(self.rules[k], fresh) for k in CHAINS if k in self.rules and "again" in head for fresh in ((False, True) if k in FRESH else (False,))}
        self.till, self.vs = {}, {}                          # till = {'지금처럼' 보다 먼저 판 법: 판 뒤 '지금처럼' 팔 때까지 가장 높았던 값}, vs = {분: 같은 때 다른 종목과 견준 것}

    def add(self, x):
        self.lines.append(json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n")
        self.feed(x)

    def feed(self, x):
        if isinstance(x, list):
            self.tick(x)
        elif "v" in x:
            self.minute(x["v"], x.get("late"))
        elif "cuts" in x:
            self.cuts = x["cuts"]
        elif "vs" in x:
            self.vs[str(x["vs"][0])] = x["vs"][1:]
        elif "sell" in x:
            self.sell(x["sell"])
        elif "restart" in x:
            self.t_on = self.t_val = self.run = None         # 다시 띄운 프로그램은 앞의 힘을 모른다(실제 매매도 그렇다)

    def net(self, bb):
        """매수 1호가 bb 에 팔면 낸 돈의 몇 %(양쪽 수수료를 뺀 값)."""
        return 100.0 * (bb * (1 - FEE) / self.head["paid"] - 1)

    def pct(self, px):
        """산 값에서 몇 % 위인가(수수료를 빼지 않은 값)."""
        return round(100.0 * (px / self.head["entry"] - 1), 4)

    def minute(self, v, late=None):
        if len(v) < 2:                                       # 그 분에 값을 못 냈다
            return
        self.minutes += 1
        self.t_val, self.t_on = v[0], v[0] if v[1] else None
        self.run = None if not v[1] else v[0] if self.run is None else self.run
        self.sig = (v[0], round(v[4], 4)) if v[1] and not late and len(v) > 4 else None
        if len(v) > 4:
            (lo, hi), sc = self.cuts[:2], v[4]
            self.g = 0.0 if sc > hi else max(0.0, self.g + min(1.0, (lo - sc) / max(hi - lo, 1e-9)))
            self.bad = self.bad + 1 if sc <= lo else 0

    def tick(self, x):
        sec, bb, entry = x[0], x[1], self.head["entry"]
        if sec <= self.head["from"] or self.full:            # 사기 전의 것은 적어 두기만 한다
            return
        while self.j < len(SOON) and sec > 60 * SOON[self.j]:      # 지금 것을 넣기 전 = 그때까지의 것. 처음이나 그 언저리를 못 읽었으면 적지 않는다
            if self.n and max(self.head["from"], 60 * SOON[self.j] - self.last) <= HOLE:
                self.soon[str(SOON[self.j])] = [self.pct(self.top), self.pct(self.low)]
            self.j += 1
        blind = sec - self.last > HOLE
        self.hole, self.last, self.n = max(self.hole, sec - self.last), sec, self.n + 1
        lower = bb < self.low
        if bb > self.top:
            self.top, self.t_top = bb, sec
        if lower:
            self.low, self.t_low = bb, sec
        strong, known = (t is not None and sec - t <= ob.STRONG_SEC for t in (self.t_on, self.t_val))
        off = known and not strong
        self.t_dark = began(self.t_dark, sec, off and bb < entry * (1 + 2 * FEE) * (1 - ob.TOL), blind)
        for k, r in self.rules.items():
            if k in self.out:
                self.far[k][1] = max(self.far[k][1], bb)
                if self.t_on == sec and "now" not in self.out:
                    self.back.setdefault(k, [sec, x[2]])
                continue
            why = leave(r, bb, entry, sec, self.top, sec - self.t_top, strong, off, self.g, self.bad, self.eyes[k].see(sec, bb) if k in self.eyes else None, lower,
                        0.0 if self.t_dark is None else sec - self.t_dark)
            if why:
                self.out[k], self.far[k] = [sec, why, round(self.net(bb), 4)], [self.top, bb, bb]
                if k == "now":
                    self.till = {j: max(f[1], bb) for j, f in self.far.items() if j != k}
        self.bb = bb
        sig = (self.sig[1], self.run) if self.sig and self.sig[0] == sec and 200.0 * (x[2] - bb) / (x[2] + bb) <= ob.DEFAULTS["max_spread_pct"] else None
        for (k, _fresh), c in self.again.items():
            if k in self.out:
                if c.lost is None:
                    c.sold(*self.out[k][::2])
                c.tick(sec, bb, x[2], blind, strong, off, sig)
        self.watch(sec, bb, x[2], strong)
        up = round(100.0 * (bb / entry - 1), 4)
        for k in LEVELS:                                     # 거기까지 처음 간 때와, 그 뒤 4시간 안에 가장 좋았던(올랐던 것은 가장 나빴던) 값
            was = self.lv.get(str(k))
            if was:
                was[1] = max(was[1], up) if k < 0 else min(was[1], up)
            elif up <= k if k < 0 else up >= k:
                self.lv[str(k)] = [sec, up]
        while self.k < len(MARKS) and sec >= 60 * MARKS[self.k]:
            if sec - 60 * MARKS[self.k] <= 60:
                self.marks[str(MARKS[self.k])] = round(self.net(bb), 4)
            self.k += 1
        self.full = sec >= PATH_SEC

    def versus(self, sec, mids):
        """신호 뒤 sec 초에 부른다. mids = 지금 모든 종목의 1호가 가운데 → 적을 줄 {"vs": …}, 견줄 때가 아니면 None. 그 분을 못 읽었으면 다음 분의 것으로 한다."""
        rest, k = self.head.get("rest"), int(round(sec / 60.0))
        h = next((h for h in VS if h <= k <= h + 1 and str(h) not in self.vs), None)
        if not rest or h is None or self.head["m"] not in mids:
            return None
        went = lambda m, px: round(100.0 * (mids[m] / px - 1), 6)      # noqa: E731
        own, xs = went(self.head["m"], self.head["mid"]), [went(m, px) for m, px in rest.items() if m in mids]
        return {"vs": [h, round(own, 4), round(average(xs), 4), round(100.0 * average([(x < own) + 0.5 * (x == own) for x in xs]), 1), len(xs)]} if xs else None

    def watch(self, sec, bb, ba, strong):
        """바로 사지 않고 오르는 것을 보고 샀으면: 신호 뒤 SEE_SEC 안에 매수 1호가가 (바로 샀을 때의) 본전에 닿는 첫 읽기에 그때의 매도 1호가로 산 셈 치고, 지금 파는 법으로 판다.
        4시간은 신호부터 센다(그 뒤의 값은 적혀 있지 않다)."""
        u = self.up
        if u is None:
            if sec <= SEE_SEC and bb >= self.head["entry"] * (1 + 2 * FEE) * (1 - ob.TOL):
                self.up = {"sec": sec, "entry": ba, "top": 0.0, "t_top": sec, "fell": None, "out": None}
            return
        up, held = bb / u["entry"] - 1, sec - u["sec"]
        if u["fell"] is None and (up >= 0.005 - ob.TOL or up <= -0.01 + ob.TOL or held > 60 * EARLY):
            u["fell"] = int(up <= -0.01 + ob.TOL and held <= 60 * EARLY)
        if u["out"] is None:
            if bb > u["top"]:
                u["top"], u["t_top"] = bb, sec
            why = ob.exit_reason(bb, u["entry"], sec, BASE, u["top"], sec - u["t_top"], strong)
            if why:
                u["out"] = [sec, why, round(100.0 * (bb * (1 - FEE) / (u["entry"] * (1 + FEE)) - 1), 4)]

    def sell(self, e):
        """실제로 판 줄. 나눠 팔렸으면 더한다."""
        r = self.real or {"krw": 0.0, "cost": 0.0}
        r["krw"], r["cost"] = r["krw"] + e["pnl_krw"], r["cost"] + e["funds"] - e["fee"] - e["pnl_krw"]
        r.update(sec=round(e["t"] - self.head["t"], 2), why=e.get("why"), bb=e.get("bb"))
        self.real, self.closed = r, bool(e.get("closed", True))

    def row(self):
        """끝난 것의 한 줄."""
        out = {k: v for k, v in self.head.items() if k not in ("from", "t_on", "mid", "rest", "again")}
        out.update(out=self.out, far={k: [round(100.0 * (at / top - 1), 4), round(100.0 * (after / at - 1), 4)] for k, (top, after, at) in self.far.items()},
                   best=[self.t_top, self.pct(self.top)] if self.n else None, worst=[self.t_low, self.pct(self.low)] if self.n else None,
                   marks=self.marks, soon=self.soon, lv=self.lv, n=self.n, minutes=self.minutes, hole=round(self.hole, 1), full=self.full, raw=self.raw,
                   back=self.back, till={k: round(100.0 * (v / self.far[k][2] - 1), 4) for k, v in self.till.items()})
        if self.again:
            out["again"] = {}
            for (k, _fresh), c in self.again.items():        # [바로 다시, 새 신호에만(FRESH 에 있는 것만)]
                out["again"].setdefault(k, []).append(c.got + ([c.line(self.last, "end", self.bb)] if c.leg else []))
        if self.head.get("rest"):
            out["vs"] = self.vs
        if not self.up or self.up["out"]:                    # 끝까지 못 본 것이면 적지 않는다
            out["up"] = self.up and {k: self.up[k] for k in ("sec", "entry", "fell", "out")}
        if self.head["kind"] == "buy":
            r = self.real
            out["real"] = {"sec": r["sec"], "why": r["why"], "net": round(100.0 * r["krw"] / r["cost"], 4), "krw": round(r["krw"], 2), "bb": r["bb"]} if r and self.closed else None
        return out


def load(path, rules=None):
    """적어 둔 파일 하나를 처음부터 먹인다 → Trace, 머리 줄이 없으면 None. 쓰다 만 줄은 건너뛴다."""
    tr = None
    with (gzip.open if path.endswith(".gz") else open)(path, "rt", encoding="utf-8") as f:
        for line in f:
            try:
                x = json.loads(line)
            except ValueError:
                continue
            if tr is not None:
                tr.feed(x)
            elif isinstance(x, dict) and "head" in x:
                tr = Trace(x["head"], rules)
            else:
                return None
    return tr


def back(s, ts, slack):
    """시각이 ts 이하인 표본 가운데 가장 늦은 것을 뒤에서부터 찾는다. slack 초보다 더 앞의 것뿐이면 None."""
    for raw in reversed(s.q):
        r = ob.SAMPLE.unpack(raw)
        if r[0] <= ts:
            return r if ts - r[0] <= slack else None
    return None


def middle(xs):
    return sorted(xs)[len(xs) // 2] if xs else None


# ---------------------------------------------------------------- 모으기
class Recorder(object):
    """읽기마다 step 을 한 번(주문 뒤에). 실제로 사고판 것은 실주문 장부에 새로 적힌 줄로 안다."""

    def __init__(self, state_dir):
        import ob_live as ol
        self.dir, self.ledger = os.path.join(state_dir, "paths"), os.path.join(state_dir, ol.LEDGER_NAME)
        self.blind = (ol.BLIND_MARKETS, ol.BLIND_FROM, ol.BLIND_UNTIL)
        self.at = os.path.getsize(self.ledger) if os.path.exists(self.ledger) else 0      # 켜기 전의 줄은 보지 않는다
        self.open, d = {}, os.path.join(self.dir, "open")    # {번호: Trace}
        self.todo = sorted(os.listdir(d)) if os.path.isdir(d) else []            # 앞 프로그램이 따라가던 것들. 읽는 것은 처음 부를 때부터 — 파는 일이 먼저다
        self.t_flush, self.seen, self.rest = 0.0, (None, None), (None, None)      # seen = (시각, 그때의 market), rest = (시각, 그때의 others)
        self.probe = os.path.expanduser(os.environ.get("OB_PROBE_DIR", "~/ob_probe_state"))      # 탐지기가 매매마다 적는 줄(1초마다 봤다면). 읽기만 한다

    def file(self, tr):
        return os.path.join(self.dir, "open", tr.head["id"] + ".jsonl")

    def step(self, now, lead, cands, held):
        """lead = 신호를 내는 ob_pilot.Pilot(보기만 한다), cands = 그 분의 신호 또는 None(판단하는 분이 아니다), held = 실주문의 들고 있는 것."""
        if self.todo:
            self.resume()
            if self.todo:                                    # 다 되살린 다음에 이어 간다(그동안 사고판 것은 장부에 남아 있다)
                return
        if cands is not None:                                # 실제 매매와 같은 차례: 그 분의 점수를 먼저, 그 다음에 지금 값
            self.minute(now, lead)
        for tr in self.open.values():
            s = lead.series.get(tr.head["m"])
            if s is not None and s.t_last == now:
                tr.add(self.sample(tr, ob.SAMPLE.unpack(s.q[-1]), lead.last_quotes.get(tr.head["m"])))
        if self.begin(now, lead, cands or (), held, lead.last_skips if cands is not None else ()) or now - self.t_flush >= 55:
            self.t_flush = now
            self.flush()
        self.finish(now)

    def news(self):
        """실주문 장부에 새로 적힌 줄들(다 적힌 줄까지만)."""
        size = os.path.getsize(self.ledger) if os.path.exists(self.ledger) else 0
        if size <= self.at:
            self.at = size
            return []
        with open(self.ledger, "rb") as f:
            f.seek(self.at)
            text = f.read(size - self.at)
        text = text[:text.rfind(b"\n") + 1]
        self.at += len(text)
        out = []
        for line in text.splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
        return [e for e in out if isinstance(e, dict)]

    def sold(self, e):
        mine = [tr for tr in self.open.values() if tr.head["kind"] == "buy" and tr.head["m"] == e.get("m") and not tr.closed]
        if not mine:
            return                                           # 이 기록을 켜기 전에 산 것
        tr = max(mine, key=lambda tr: tr.head["t"])
        if e["ev"] == "sell":
            tr.add({"sell": {k: e.get(k) for k in ("t", "id", "why", "bb", "avg", "funds", "fee", "pnl_krw", "closed", "late")}})
        else:                                                # 사람이 앱에서 정리한 것: 얼마에 팔렸는지 견줄 수 없다
            tr.closed = True

    def sample(self, tr, r, q):
        """표본(ob_pilot.SAMPLE) → 적는 줄."""
        dv = None
        if r[8]:
            dv, tr.cumv = 0 if tr.cumv is None else round(r[7] - tr.cumv), r[7]
        return [round(r[0] - tr.head["t"], 2), r[5], r[6]] + [float("%.5g" % v) for v in r[1:5]] + [dv, q[2] if q else None]

    def market(self, now, lead):
        """→ ([BTC 값, 모든 종목의 1분 · 30분 변화의 가운데값(%), 30분 동안 오른 종목의 %], {종목: 30분 변화 %}). 같은 읽기에서는 한 번만 센다."""
        if self.seen[0] == now:
            return self.seen[1]
        mid, slack = (lambda r: (r[5] + r[6]) / 2.0), lead.p["gap_tol_sec"]
        one, half, btc = [], {}, None
        for m, s in lead.series.items():
            if s.t_last != now or not s.q:
                continue
            cur, a, b = mid(ob.SAMPLE.unpack(s.q[-1])), back(s, now - 60 + 1, slack), s.at_or_before(now - lead.p["window_sec"])
            if m == "KRW-BTC":
                btc = cur
            if a:
                one.append(100.0 * (cur / mid(a) - 1))
            if b and now - lead.p["window_sec"] - b[0] <= slack:
                half[m] = 100.0 * (cur / mid(b) - 1)
        r4 = lambda x: None if x is None else round(x, 4)    # noqa: E731
        self.seen = now, ([btc, r4(middle(one)), r4(middle(half.values())), round(100.0 * sum(x > 0 for x in half.values()) / len(half), 1) if half else None], half)
        return self.seen[1]

    def others(self, now, lead):
        """지금 살 수 있지만 사는 신호가 없는 종목들 → {종목: 1호가의 가운데}(맨 위 '신호가 종목을 잘 고르나'). 급등한 뒤이거나 호가 차이가 한도를 넘는 것은 신호가 켜져도 사지 않으므로 뺀다."""
        if self.rest[0] != now:
            out, p, hide = {}, lead.p, self.blind[0] if self.blind[1] <= now < self.blind[2] else ()
            for m in lead.near:
                s, q = lead.series.get(m), lead.last_quotes.get(m)
                if s is not None and q and m not in lead.t_on and m not in hide and 200.0 * (q[1] - q[0]) / (q[1] + q[0]) <= p["max_spread_pct"] and s.surge() + 100 * ob.TOL < (p["surge_pct"] or ob.SURGE_PCT):
                    out[m] = (q[0] + q[1]) / 2.0
            self.rest = now, out
        return self.rest[1]

    def minute(self, now, lead):
        if not self.open:
            return
        mids = {m: (q[0] + q[1]) / 2.0 for m, q in lead.last_quotes.items()}
        (mk, _), near, p, seen = self.market(now, lead), set(lead.near), lead.p, {}      # seen = {종목: (경계, 값들)}. 한 종목을 여럿 따라갈 수도 있어 한 번만 센다
        for tr in self.open.values():
            m = tr.head["m"]
            if m not in seen:
                s, mc, v, cuts = lead.series.get(m), lead.mcfg.get(m), [], None
                f = s.features(now, p["window_sec"], p["gap_tol_sec"]) if s is not None else None
                if f:
                    v = [int(lead.t_on.get(m) == now), int(m in near), round(f["value30"])]
                    if mc:
                        cuts, sc = list(mc["score_cuts"]) + [mc["busy_cut"]], ob.score_of(f, mc)
                        v += [round(sc[k], 5) for k in ("score", "r_bid", "r_ask", "r_share")]
                seen[m] = cuts, v
            cuts, v = seen[m]
            if cuts and cuts != tr.cuts:
                tr.add({"cuts": cuts})
            tr.add(dict({"v": [round(now - tr.head["t"], 2)] + v, "mk": mk}, **({"late": 1} if p["surge_pct"] and m in lead.late else {})))
            line = tr.versus(now - tr.head["t"], mids)
            if line:
                tr.add(line)

    def begin(self, now, lead, cands, held, skips):
        """장부에 새로 적힌 것(산 것 · 판 것)을 적힌 차례대로 옮기고, 사지 못한 신호와 거른 신호(skips)를 시작한다 → 새로 적힌 것이 있나."""
        rank, n, news = {m: i + 1 for i, (m, _sc) in enumerate(cands)}, len(self.open), self.news()
        for e in news:
            if e.get("ev") in ("sell", "forget"):
                self.sold(e)
            elif e.get("ev") == "buy" and e["id"] not in self.open:
                pos = held.get(e["m"]) or {}
                mine = pos.get("buy_id") == e["id"]
                self.start(now, lead, "buy", e["id"], e["m"], pos["t_in"] if mine else e["t"], e["avg"], (e["funds"] + e["fee"]) / e["qty"],
                           (e.get("bb"), e.get("ba")), e.get("sig"), (rank.get(e["m"]), len(cands)), pos.get("x") if mine else None)
        busy = {(h["m"], h.get("late", ""), bool(h.get("late4", h.get("late"))), h.get("skip") == 2) for h in (tr.head for tr in self.open.values() if "now" not in tr.out)}
        for late, sigs in ((0, cands), (1, skips)):                      # busy = 산 셈 치고 아직 들고 있는 것. 급등한 뒤의 것 · 호가 차이로 거른 것은 따로 센다
            for m, sc in sigs:
                bb, ba = lead.last_quotes[m][:2]
                pct = 100.0 * (ba - bb) / ((ba + bb) / 2)
                skip = late or 2 * (pct > lead.p["max_spread_pct"])
                if (m, lead.late.get(m, ""), m in lead.late4, skip == 2) not in busy and m not in held and len(self.open) < MAX_OPEN and pct <= ob.DEFAULTS["max_spread_pct"]:
                    self.start(now, lead, "signal", "sig-%s-%s" % (time.strftime("%y%m%d%H%M%S", time.gmtime(now)), m.split("-", 1)[-1]), m, now, ba, ba * (1 + FEE),
                               (bb, ba), {k: round(sc[k], 4) for k in ("score", "r_bid", "r_ask", "r_share")}, (rank.get(m), len(cands)), None, skip, lead.p["max_open"] - len(held))
        return bool(news) or len(self.open) > n

    def start(self, now, lead, kind, oid, m, t_in, entry, paid, quote, sig, rank, x, skip=0, room=None):
        s, p, (mk, half) = lead.series[m], lead.p, self.market(now, lead)
        rows = list(s.rows())
        wide = middle([r[6] / r[5] for r in rows if r[0] >= now - p["window_sec"]])
        ends = [v for k, v in s.hl.items() if k >= int(now // ob.HALF) - int(p["hold_sec"] // ob.HALF)]
        hi, lo = (max(v[0] for v in ends), min(v[1] for v in ends)) if ends else (0.0, 0.0)
        rose, burst, burst4 = s.rise(), s.surge(), s.surge(ob.LONG_SEC)
        head = {"id": oid, "kind": kind, "m": m, "t": t_in, "from": round(now - t_in, 2), "entry": entry, "paid": paid, "bb": quote[0], "ba": quote[1], "ver": lead.ver, "sig": sig,
                "t_on": round(lead.t_on[m] - t_in, 2) if m in lead.t_on else None, "unit": p["depth_unit"], "x": x, "late": lead.late.get(m, ""), "late4": lead.late4.get(m, ""), "again": 1,
                "at": {"rank": rank[0], "signals": rank[1], "room": room,                                      # room = 사지 못한 신호: 그때 빈 자리가 몇이었나
                       "value24": s.value24, "range": round(s.swing(now, p["hold_sec"]), 3), "spread30": round(100.0 * (wide - 1), 4) if wide else None,
                       "place": round((rows[-1][5] - lo) / (hi - lo), 3) if hi > lo and rows else None,        # 직전 4시간의 가장 낮은 값 0 ~ 가장 높은 값 1
                       "chg30": round(half[m], 4) if m in half else None, "chg60": None if rose is None else round(rose, 4),
                       "surge": None if burst is None else round(burst, 4),                                   # 직전 한 시간 안에 15분 사이 뛴 폭 가운데 남아 있는 것(%)
                       "surge4": None if burst4 is None else round(burst4, 4),                                # 직전 네 시간으로 재면
                       "on": round(now - lead.t_from[m]) if m in lead.t_from else None,                        # 사는 신호가 끊기지 않고 켜져 있은 지 몇 초
                       "btc30": round(half["KRW-BTC"], 4) if "KRW-BTC" in half else None, "mk": mk}}
        if skip:
            head["skip"] = skip
        q, rest = lead.last_quotes.get(m), {k: v for k, v in self.others(now, lead).items() if k != m}
        if q and rest:
            head.update(mid=(q[0] + q[1]) / 2.0, rest=rest)
        if m in self.blind[0] and self.blind[1] <= t_in < self.blind[2]:
            head["blind_until"] = self.blind[2]
        os.makedirs(os.path.join(self.dir, "open"), exist_ok=True)
        tr = self.open[oid] = Trace(head)
        tr.raw = shutil.disk_usage(self.dir).free >= MIN_FREE_MB * 1e6
        tr.lines.append(json.dumps({"head": head}, ensure_ascii=False) + "\n")
        tr.add({"past": [[round(t - t_in), float("%.7g" % v)] for t, v in zip(s.mt, s.mv)]})
        if m in lead.mcfg:
            tr.add({"cuts": list(lead.mcfg[m]["score_cuts"]) + [lead.mcfg[m]["busy_cut"]]})
        for r in rows:
            tr.add(self.sample(tr, r, lead.last_quotes.get(m) if r[0] == now else None))

    # ---------------------------------------------------------------- 파일
    def flush(self):
        """모아 둔 줄을 파일에. 못 쓴 것은 그 뒤로 파일에 적지 않는다(견주기는 이어 간다)."""
        bad = None
        for tr in self.open.values():
            text, tr.lines = "".join(tr.lines), []
            if text and tr.raw:
                try:
                    with open(self.file(tr), "a", encoding="utf-8") as f:
                        f.write(text)
                except OSError as e:
                    bad, tr.raw = e, False
        if bad:
            raise bad

    def resume(self):
        """다시 띄웠다: 따라가던 것들을 파일에서 되살린다. 한 번에 1초어치까지(파는 일을 오래 막지 않게). 읽지 못하는 파일은 그대로 두고 넘어간다."""
        t = time.perf_counter()
        while self.todo and time.perf_counter() - t < 1:
            tr = load(os.path.join(self.dir, "open", self.todo.pop(0)))
            if tr is not None:
                tr.lines.append("\n")                        # 앞 프로그램이 줄을 쓰다 만 채 꺼졌을 수 있다
                tr.add({"restart": 1})
                self.open[tr.head["id"]] = tr

    def finish(self, now):
        """다 본 것을 눌러 담고 한 줄로 적는다. 한 번에 하나만(눌러 담는 데 수십 ms 걸린다). 하다가 탈이 나면 open/ 에 남아 다음에 띄울 때 다시 한다."""
        for oid, tr in self.open.items():
            if now - tr.head["t"] >= PATH_SEC + LATE_SEC or (tr.full and (tr.closed or tr.head["kind"] != "buy")):
                self.flush()
                del self.open[oid]
                path, days = self.file(tr), os.path.join(self.dir, "raw")
                if os.path.exists(path):
                    day = os.path.join(days, ob.utc_day(tr.head["t"]).replace("-", ""))
                    os.makedirs(day, exist_ok=True)
                    to = os.path.join(day, os.path.basename(path) + ".gz")
                    with open(path, "rb") as f, gzip.open(to + ".tmp", "wb", 6) as z:
                        shutil.copyfileobj(f, z)
                    os.replace(to + ".tmp", to)
                ob.append_lines(os.path.join(self.dir, "whatif.jsonl"), [tr.row()])
                if os.path.exists(path):
                    os.remove(path)
                cut = ob.utc_day(now - 86400 * (KEEP_DAYS if shutil.disk_usage(self.dir).free >= 2 * MIN_FREE_MB * 1e6 else 30)).replace("-", "")
                for d in os.listdir(days) if os.path.isdir(days) else ():
                    if d.isdigit() and d < cut:
                        shutil.rmtree(os.path.join(days, d), ignore_errors=True)
                return

    def close(self):
        if self.open:
            self.flush()

    def day_text(self, now):
        """아침 알림에 붙이는 줄. 끝난 것이 없으면 빈 글."""
        since = now - TELL_DAYS * 86400
        return tell(each(self.dir, since), now, quick_lines(self.probe, now, since, self.blind))


# ---------------------------------------------------------------- 보기
def each(folder, since=0):
    """whatif.jsonl 의 줄을 하나씩: START 와 since 부터 산 것만, 같은 번호는 한 번만(적자마자 꺼졌다 켜지면 두 번 적힌다)."""
    path, seen, since = os.path.join(folder, "whatif.jsonl"), set(), max(since, START)
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            at = line.find('"t": ')                          # 앞의 것은 산 때만 보고 넘긴다(다 풀면 느리다)
            try:
                if float(line[at + 5:line.find(",", at)]) < since:
                    continue
                r = json.loads(line)
                if r["id"] in seen:
                    continue
                seen.add(r["id"])
            except (ValueError, KeyError, TypeError):
                continue
            yield r


def visible(rows, now):
    """→ (START 부터 산 것들을 산 차례로, 급락 연구의 검증 구간이라 아직 뺀 수)."""
    rows = sorted((r for r in rows if r["t"] >= START), key=lambda r: r["t"])
    got = [r for r in rows if r.get("blind_until", 0) <= now]
    return got, len(rows) - len(got)


def whole(r):
    """4시간을 끝까지, LOST 초 넘게 끊긴 데 없이 보았나. 아니면 견주는 데 쓰지 않는다: 아직 안 팔린 것이 마지막에 읽은 값에 팔린 셈이 된다(제3세션 12/28).
    12/28 밤까지의 판이 적은 줄에는 full 이 없다. 4시간을 그냥 드는 것(hold)이 끝났으면 끝까지 본 것이다."""
    return bool(r.get("full", "hold" in r["out"])) and r["hole"] <= LOST


class Pile(object):
    """값들을 날마다(09:00 KST 부터)의 수 · 합 · 제곱합으로만 들고 있는다: 한 달치를 하나하나 들고 있으면 서버의 메모리(416MB)가 모자란다."""

    def __init__(self, pairs=()):
        self.by = {}
        for t, x in pairs:
            self.add(t, x)

    def add(self, t, x):
        d = self.by.setdefault(int(t // 86400), [0, 0.0, 0.0])
        d[0], d[1], d[2] = d[0] + 1, d[1] + x, d[2] + x * x

    def __len__(self):
        return sum(d[0] for d in self.by.values())

    def total(self, i=1):
        return sum(d[i] for d in self.by.values())

    def mean(self):
        return self.total() / len(self)

    def error(self):
        """→ (평균, 표준오차, 날 수). 같은 날 산 것들은 시장을 함께 타므로 한 덩이로 센다 — 따로 세면 오차가 실제보다 작게 나온다."""
        n, mean, k = len(self), self.mean(), len(self.by)
        return mean, (k / (k - 1.0) * sum((d[1] - d[0] * mean) ** 2 for d in self.by.values())) ** 0.5 / n if k > 1 else None, k


class Score(object):
    """판 차례로 하나씩 더한(add) 성적: 몇 번 · 이긴 수 · 번 것과 잃은 것의 합 · 가장 깊은 낙폭 · 날마다의 합. 모두 수수료를 뺀 %이고, 0 은 진 것으로 센다."""

    def __init__(self, xs=()):
        self.n, self.won, self.up, self.dn, self.high, self.deep, self.by = 0, 0, 0.0, 0.0, 0.0, 0.0, {}
        for t, x in xs:
            self.add(t, x)

    def add(self, t, x):
        self.n, self.won, self.up, self.dn = self.n + 1, self.won + (x > 0), self.up + max(x, 0.0), self.dn - min(x, 0.0)
        self.high = max(self.high, self.up - self.dn)
        self.deep = max(self.deep, self.high - self.up + self.dn)
        self.by[int(t // 86400)] = self.by.get(int(t // 86400), 0.0) + x

    def odds(self, full=True):
        """'이김 46%(본전은 70%부터) · 이길 때 +0.80% · 질 때 -1.90% · 손익비 0.42 · 번 것 ÷ 잃은 것 0.36'. 이긴 것이나 진 것이 없으면 댈 수 없는 것은 뺀다. full 이 아니면 끝의 것도 뺀다."""
        win, loss = self.up / self.won if self.won else None, self.dn / (self.n - self.won) if self.n > self.won else None
        both = win and loss
        return " · ".join(["이김 %.0f%%" % (100.0 * self.won / self.n) + ("(본전은 %.0f%%부터)" % (100.0 * loss / (win + loss)) if both else "")]
                          + (["이길 때 %+.2f%%" % win] if win else []) + (["질 때 %+.2f%%" % (0.0 - loss)] if loss is not None else [])
                          + (["손익비 %.2f" % (win / loss)] + ["번 것 ÷ 잃은 것 %.2f" % (self.up / self.dn)] * full if both else []))


def pile(rows, value):
    return Pile((r["t"], value(r)) for r in rows)


def compare(rows, k):
    """→ (평균, 표준오차, 날 수, 쌍의 수): 파는 법 k − 지금처럼, 한 번에 몇 %p. 견줄 것이 없으면 None."""
    p = pile([r for r in rows if k in r["out"] and "now" in r["out"]], lambda r: r["out"][k][2] - net(r))
    return p.error() + (len(p),) if len(p) else None


def early(r, minutes=EARLY):
    """처음부터 떨어졌나: 산 값에서 +0.5% 에 한 번도 못 가 보고 −1% 로 갔다, 산 뒤 minutes 분 안에."""
    down, up = r["lv"].get("-1"), r["lv"].get("0.5")
    return down is not None and down[0] <= 60 * minutes and (up is None or down[0] < up[0])


def net(r):
    return r["out"]["now"][2]


def fell(r):
    return 100.0 * early(r)


def wide(r):
    """신호 때의 호가 차이(%)."""
    return 200.0 * (r["ba"] - r["bb"]) / (r["ba"] + r["bb"]) if r.get("bb") and r.get("ba") else None


def price(r, got):
    """수수료를 뺀 %(got) → 그때의 매수 1호가."""
    return r["paid"] * (1 + got / 100.0) / (1 - FEE)


def sooner(r, k):
    """파는 법 k 가 '지금처럼' 보다 먼저 팔았나."""
    return k in r["out"] and r["out"][k][0] < r["out"]["now"][0]


def came(r, k):
    """k 로 먼저 판 뒤 매수 1호가가 산 값 +0.2% 위로(판 값보다도 위로) 돌아왔나 → "held" 지금 방식이 아직 들고 있을 때 · "gone" 지금 방식도 이미 판 뒤에야(4시간 안에) · "" 돌아오지 않았다 ·
    None 언제인지 모른다(12/28 낮까지의 판이 적은 줄에는 till 이 없다. raw 로 다시 돌리면 안다). 많이 돌아왔다고 일찍 판 것이 손해인 것은 아니다: 손해인지는 두 값의 차이로만 안다."""
    over = lambda up: up > 0 and price(r, r["out"][k][2]) * (1 + up / 100.0) >= r["entry"] * 1.002 * (1 - 1e-5)      # noqa: E731
    return "" if not over(r["far"][k][1]) else None if k not in r.get("till", ()) else "held" if over(r["till"][k]) else "gone"


def rebuy(r, k):
    """k 로 먼저 판 뒤 '지금처럼' 팔 때까지 사는 신호가 다시 켜졌으면, 그때의 매도 1호가에 또 사서 '지금처럼' 팔 때 함께 판 셈 → (처음 산 때부터 몇 초에, 순이익 %). 없으면 None."""
    at = r.get("back", {}).get(k)
    return at and (at[0], 100.0 * (price(r, net(r)) * (1 - FEE) / (at[1] * (1 + FEE)) - 1))


def peak(r):
    """'지금처럼' 팔 때까지의 꼭대기에서 팔았으면 수수료를 빼고 몇 %."""
    return 100.0 * (price(r, net(r)) / (1 + r["far"]["now"][0] / 100.0) * (1 - FEE) / r["paid"] - 1)


def apart(a, b):
    """서로 다른 두 무리(Pile)의 평균 차이 a − b → compare 와 같은 꼴. 한쪽이라도 비었으면 None.
    같은 날 산 것은 한 덩이로 세고, 날 수와 번 수는 적은 쪽의 것이다. 한쪽이 몇 번뿐이면 그쪽은 흔들리지 않는 것처럼 보이므로(한 번이면 0)
    둘을 섞어 낸 흔들림보다 작게는 보지 않는다(제3세션 12/27: 1번 대 14번으로 '거르기를 잘했다' 가 나왔다)."""
    n, m = len(a), len(b)
    if not n or not m:
        return None
    by, k = {}, min(len(a.by), len(b.by))
    for p, sign in ((a, 1.0), (b, -1.0)):
        for day, d in p.by.items():
            by[day] = by.get(day, 0.0) + sign * (d[1] - d[0] * p.mean()) / len(p)
    least = ((a.total(2) + b.total(2)) / (n + m) - ((a.total() + b.total()) / (n + m)) ** 2) * (1.0 / n + 1.0 / m)
    return a.mean() - b.mean(), max(k / (k - 1.0) * sum(v * v for v in by.values()), least) ** 0.5 if k > 1 else None, k, min(n, m)


def spread(c, digits=3):
    """→ '+0.123%p(±0.456)'. ± = 우연으로도 나는 폭."""
    return "%+.*f%%p%s" % (digits, c[0], "(±%.*f)" % (digits, WIDE * c[1]) if c[1] is not None else "")


def sure(c):
    """차이가 있다고 말해도 되면 그 부호(1 · −1), 아직 모르면 0(맨 위의 MIN_DAYS · MIN_EACH · WIDE)."""
    mean, se, k, n = c
    return 0 if se is None or k < MIN_DAYS or n < MIN_EACH or abs(mean) <= WIDE * se else 1 if mean > 0 else -1


def verdict(c, up="더 낫다", down="더 나쁘다", digits=3):
    return "%s — %s" % (spread(c, digits), ("아직 모른다", up, down)[sure(c)])


def day_of(r):
    return datetime.datetime.fromtimestamp(r["t"] + 9 * 3600, datetime.timezone.utc).strftime("%m/%d")


def average(xs):
    return sum(xs) / len(xs) if xs else None


def won(x):
    """한 번에 6,000원씩 샀을 때 x % 가 몇 원인가."""
    return "%+.0f원" % (WON * x + 0.0)


def split(rows):
    """→ (거르지 않은 것, 거른 것). 파는 법은 앞의 것으로만 견준다 — 사지 않을 것으로 파는 법을 고르지 않게."""
    return [r for r in rows if not r.get("skip")], [r for r in rows if r.get("skip")]


def kind_of(r):
    return KINDS[1 + r["skip"]] if r.get("skip") else KINDS[r["kind"] != "buy"]


class Versus(object):
    """신호가 고른 종목 ↔ 같은 때 살 수 있었지만 신호가 없던 종목들(맨 위 '신호가 종목을 잘 고르나'). 하나씩 더하고(add) 글로 낸다(lines)."""

    def __init__(self):
        self.by = {}                                         # {(무리, 분): [이 종목이 움직인 %, 다른 종목들의 평균, 둘의 차이, 덜 오른 다른 종목의 %]}

    def add(self, r):
        for h, (own, rest, less, n) in r.get("vs", {}).items():
            for who in ((kind_of(r),) if r.get("skip") else (kind_of(r), "모두")) if n >= VS_LEAST else ():
                for p, x in zip(self.by.setdefault((who, int(h)), (Pile(), Pile(), Pile(), Pile())), (own, rest, own - rest, less)):
                    p.add(r["t"], x)

    def lines(self, full=False):
        """full = 표(때마다의 차이까지). 아니면 아침 글."""
        out, span = [], lambda h: "%d분" % h if h < 60 else "%d시간" % (h // 60)      # noqa: E731
        for who in KINDS + ("모두",):
            part = [(h, self.by[who, h]) for h in (VS if full else VS_TELL) if (who, h) in self.by]
            if part and who != "모두":
                out.append("%s %s %d번: %s" % (" " if full else "·", who, max(len(p[0]) for _h, p in part), " · ".join("%s %+.2f ↔ %+.2f" % (span(h), p[0].mean(), p[1].mean()) for h, p in part)))
            elif part:
                out += ["%s 산 것과 안 산 신호를 합쳐 %s 뒤: 신호 쪽이 %s · 다른 종목의 %.0f%% 보다 나았다" % (
                    " " if full else "·", span(h), verdict(p[2].error() + (len(p[2]),), "신호가 잘 고른다", "신호가 거꾸로 고른다", 2), p[3].mean()) for h, p in part if full or h == VS_MAIN]
        return ["%s 신호가 종목을 잘 고르나: 신호 뒤 값이 움직인 %% ↔ 같은 때 살 수 있었지만 신호가 없던 종목들의 평균(비용 빼기 전)" % ("■" if full else "▶")] + out if out else []


class Tally(Score):
    """처음 산 것만 놓고 본 성적(Stops): Score 에, 크게 잃은 비율과 가장 나쁜 5% 를 내려고 값을 다 들고 있는다. less · lost · back = '지금처럼' 보다 먼저 판 것이 막은 손실 · 놓친 이익(%p)과 그 뒤 돌아왔나(came)."""

    def __init__(self):
        Score.__init__(self)
        self.all, self.less, self.lost, self.back = array.array("d"), 0.0, 0.0, []

    def put(self, t, x, more, back):
        """more = 먼저 판 것이면 '지금처럼' 과의 차이, 아니면 None."""
        self.add(t, x)
        self.all.append(x)
        if more is not None:
            self.less, self.lost = self.less + max(more, 0.0), self.lost + min(more, 0.0)
            self.back.append(back)

    def mean(self):
        return (self.up - self.dn) / self.n

    def text(self):
        """'모두 -120원 · 이김 …(odds) · 1.5% 넘게 잃은 것 12% · 가장 나쁜 5% 평균 -2.31%'."""
        return "모두 %s · %s · %g%% 넘게 잃은 것 %.0f%% · 가장 나쁜 5%% 평균 %+.2f%%" % (
            won(self.up - self.dn), self.odds(False), -BAD, 100.0 * sum(x <= BAD for x in self.all) / self.n, average(heapq.nsmallest(-(-self.n // 20), self.all)))


class Stops(object):
    """손절 폭마다, 같은 때 산 것을 **처음 판 데까지만** 견준 것(맨 위 '손절 폭'). 산 것과 안 산 신호를 하나씩 더하고(add) 글로 낸다(lines)."""

    def __init__(self):
        self.by, self.gap = {}, {k: Pile() for k in STOPS}   # {(무리, 파는 법): Tally}, {파는 법: 지금과의 차이}

    def add(self, r):
        if not whole(r) or not all(k in r["out"] for k in STOPS):      # 12/28 밤까지의 판은 적지 않은 폭이 있다(raw 를 --replay 하면 들어온다)
            return
        now, who = net(r), ("모두", kind_of(r), min(bisect.bisect_right(PEAKS, peak(r) + 0.0025), 3))
        for k in STOPS:
            x, first = r["out"][k][2], k != "now" and sooner(r, k)
            back = came(r, k) if first else ""
            for key in ((w, k) for w in who):
                if key not in self.by:
                    self.by[key] = Tally()
                self.by[key].put(r["t"], x, x - now if first else None, back)
            self.gap[k].add(r["t"], x - now)

    def sign(self, k):
        return sure(self.gap[k].error() + (len(self.gap[k]),)) if self.by else 0

    def lines(self, full=False):
        """full = 표(무리마다 다). 아니면 아침 글."""
        if not self.by:
            return []
        parts = [(who, name) for who, name in [(kind, kind) for kind in KINDS[:2]] + [(i, "꼭대기가 " + name) for i, name in enumerate(PEAK_NAMES[:3] + ("0.5% 넘게",))] if (who, "now") in self.by]
        out = ["%s 손절 폭마다: 산 것과 안 산 신호 %d번을 같은 때 6,000원씩 사서 처음 판 데까지만(막은 손실 · 놓친 이익은 −2%%와 댄 것. 다시 산 것은 아래에 따로)" % ("■" if full else "▶", self.by["모두", "now"].n)]
        for who, name in [("모두", "")] + parts * full:
            out += ["  [%s %d번]" % (name, self.by[who, "now"].n)] if name else []
            for k, stop in STOPS.items():
                a = self.by[who, k]
                out.append("%s %s: %s%s%s" % (" " if full else "·", stop, a.text(), "" if k == "now" else " · 막은 손실 %s · 놓친 이익 %s · 돌아온 것 %s" % (
                    won(a.less), won(a.lost), back_text(a.back) if full else "%d번" % sum(x != "" for x in a.back)), "" if name else ("", " → 더 낫다", " → 더 나쁘다")[self.sign(k)]))
                if full and not name and k != "now":
                    out[-1] += " · −2%보다 한 번에 " + spread(self.gap[k].error())
        if not full:
            out.append("나눠 보면 한 번 평균 %")
            out += ["· %s(%d번): %s" % (name, self.by[who, "now"].n, " · ".join("%s %+.2f" % (stop, self.by[who, k].mean()) for k, stop in STOPS.items())) for who, name in parts]
        return out


class Ways(object):
    """덜 잃는 법(WAYS)을 판 뒤 다시 사는 것까지 넣어 차례로 사고판 성적으로 견준 것(맨 위 '손익비'). 다시 사고판 것까지 적힌 줄을 하나씩 더하고(add) 글로 낸다(lines).
    full = 표. 아침 글에서는 STOPS 밖의 것과 새 신호에만 다시 사는 것은 하루 얼마인지만 적는다."""
    ways, base, main, fresh, than = WAYS, "now", BOTH, FRESH, "−2%보다"      # 견주는 것들 · 기준 · 으뜸 · 새 신호에만 다시 사는 것도 보는 것 · 기준을 부르는 말

    def __init__(self, full=False):
        self.full, self.n, self.days = full, 0, set()
        self.line = {(k, fresh): Line(fresh=fresh) for k in self.ways for fresh in ((False, True) if k in self.fresh else (False,))}

    def add(self, r):
        if not whole(r) or not all(k in r["out"] and k in r.get("again", ()) for k in self.ways):
            return
        self.n += 1
        self.days.add(int(r["t"] // 86400))
        for (k, fresh), line in self.line.items():
            line.add(brief(r, k, fresh))

    def better(self, k, fresh=False):
        """기준(판 뒤 바로 다시 산다) 대신 k 였으면 → 날마다 몇 % 나았나(산 것이 없는 날은 0)."""
        now, way = (self.line[x].done().by for x in ((self.base, False), (k, fresh)))
        return [(86400.0 * d, way.get(d, 0.0) - now.get(d, 0.0)) for d in sorted(self.days)]

    def judge(self, k, fresh=False):
        """→ compare 와 같은 꼴. 번 수는 신호의 수다(다시 산 것은 세지 않는다)."""
        return Pile(self.better(k, fresh)).error() + (self.n,)

    def sign(self):
        return sure(self.judge(self.main)) if self.n else 0

    def daily(self, k, fresh=False):
        a = self.line[k, fresh].done()
        return won((a.up - a.dn) / len(self.days))

    def gain(self, k, fresh=False, all_of_it=True):
        """'−2%보다 하루 -11원(±42) · 나은 날 4/20 · 가장 많이 나은 날을 빼면 -15원'."""
        more, (mean, se, days, _n) = [x for _t, x in self.better(k, fresh)], self.judge(k, fresh)
        return "%s 하루 %s%s · 나은 날 %d/%d%s" % (self.than, won(mean), "(±%.0f)" % (WON * WIDE * se) if se is not None and all_of_it else "", sum(x > 1e-9 for x in more), days,
                                               " · 가장 많이 나은 날을 빼면 %s" % won((sum(more) - max(more)) / (days - 1)) if days > 1 and all_of_it else "")

    def top_line(self, dot):
        return "%s 으뜸 '%s': %s%s" % (dot, self.ways[self.main], self.gain(self.main), ("", " → 더 낫다", " → 더 나쁘다")[self.sign()])

    def lines(self):
        if not self.n:
            return []
        full, dot = self.full, " " if self.full else "·"
        out = ["%s 다시 사는 것까지 넣으면: 신호 %d번을 자리 셋에 차례로, 하루 %d번까지" % ("■" if full else "▶", self.n, DAILY)]
        for k, name in (WAYS if full else STOPS).items():
            for fresh in (False, True)[:1 + (full and k in FRESH)]:
                a, same = self.line[k, fresh].done(), k == "now" and not fresh
                out.append("%s %s%s: 하루 %s%s · 산 것 %d번 · %s · 가장 깊은 낙폭 %s" % (dot, name, " · 손해 보고 판 종목은 새 신호에만 다시" if fresh else "", self.daily(k, fresh),
                                                                        "" if same else "(%s)" % self.gain(k, fresh, full), a.n, a.odds(full), won(-a.deep)))
        if full:
            out.append("  날마다(%s)" % " / ".join(STOPS.values()))
            out += ["  %s: %s" % (day_of({"t": 86400 * d}), " / ".join("%+.0f" % (WON * self.line[k, False].done().by.get(d, 0.0) + 0.0) for k in STOPS)) for d in sorted(self.days)]
        else:
            out.append("· 그 밖의 것은 하루에: " + " · ".join("%s %s" % (name, self.daily(k)) for k, name in WAYS.items() if k not in STOPS))
            out.append("· 손해 보고 판 종목을 새 신호에만 다시 사면 하루에: " + " · ".join("%s %s" % (WAYS[k], self.daily(k, True)) for k in FRESH))
        return out + [self.top_line(dot)]


class Fall(Ways):
    """손실 쪽에서도 꺾임을 보는 법(FALL)을 지금 쓰는 −1% 와, 판 뒤 다시 사는 것까지 넣어 견준 것(맨 위 '손실 쪽의 꺾임'). FALL_FROM 부터 산 것만 센다. old = 그 앞의 것만(표에 참고로 적는다).
    early = {파는 법: [지금보다 먼저 판 수, 막은 손실 %p, 놓친 이익 %p, 그 뒤 4시간 안에 산 값 +0.2% 위로 돌아온 수]}. 처음 산 것만 놓고 센다."""
    ways, base, main, fresh, than = dict(FALL, **{k: WAYS[k] for k in ("stage", "s10be")}), "s10", "s10fail", (), "지금보다"      # 뒤의 둘 = 앞의 법. 앞의 표는 12/28 부터 세므로 여기서 같은 신호로 한 번 더 센다

    def __init__(self, full=False, old=False):
        Ways.__init__(self, full)
        self.old, self.early = old, {k: [0, 0.0, 0.0, 0] for k in FALL}

    def add(self, r):
        n = self.n
        if (r["t"] < FALL_FROM) == self.old:
            Ways.add(self, r)
        for k, e in self.early.items() if self.n > n else ():
            (sec, _why, x), (at, _why, now) = r["out"][k], r["out"][self.base]
            if sec < at:
                e[:] = e[0] + 1, e[1] + max(x - now, 0.0), e[2] + min(x - now, 0.0), e[3] + (came(r, k) != "")

    def lines(self):
        if not self.n:
            return []
        dot = " " if self.full else "·"
        out = ["%s %s손실 쪽에서도 꺾임을 보면(어느 것이든 −1%% 에는 판다): %s 산 신호 %d번을 자리 셋에 차례로, 다시 산 것까지" % (
            "■" if self.full else "▶", "(참고 — 이 생각이 나온 날이라 증거로 치지 않는다) " if self.old else "", ("%s 9시 앞에" if self.old else "%s 9시부터") % day_of({"t": FALL_FROM}), self.n)]
        for k, name in FALL.items():
            a, (n, less, lost, back) = self.line[k, False].done(), self.early[k]
            out.append("%s %s: 하루 %s%s · 산 것 %d번 · %s · 가장 깊은 낙폭 %s%s" % (dot, name, self.daily(k), "" if k == self.base else "(%s)" % self.gain(k, False, self.full), a.n, a.odds(self.full), won(-a.deep),
                                                                       "" if k == self.base else " · 지금보다 먼저 판 것 %d(막은 손실 %s · 놓친 이익 %s · 돌아온 것 %d)" % (n, won(less), won(lost), back)))
        out.append("%s 같은 신호를 앞의 법으로 팔았으면 하루에: %s" % (dot, " · ".join("%s %s" % (name, self.daily(k)) for k, name in self.ways.items() if k not in FALL)))
        return out + [self.top_line(dot)]


def tell(rows, now, quick=()):
    """아침 글. rows 는 하나씩 한 번만 훑는다. 산 것 · 안 산 신호 · 거른 신호를 섞지 않는다(제3세션 12/28). quick = 1초마다 봤으면(quick_lines). 끝난 것이 없으면 그것만."""
    seen, hidden, short, vs, stops, ways, fall = {}, 0, 0, Versus(), Stops(), Ways(), Fall()

    def put(t, x, *key):
        seen.setdefault(key, Pile()).add(t, x)
    for r in rows:
        if r.get("blind_until", 0) > now:
            hidden += 1
            continue
        if not whole(r):
            short += 1
            continue
        if "now" not in r["out"]:
            continue
        t, kind, got, skip = r["t"], kind_of(r), net(r), r.get("skip")
        for key in [(kind,)] + [(i, v >= x[3]) for i, x in enumerate(SIDES) if x[5] or not i for v in [x[2](r) if skip in (None, x[4]) else None] if v is not None]:
            put(t, got, *key + ("net",))
            put(t, fell(r), *key + ("fell",))
        vs.add(r)
        if skip:                                             # 파는 법은 사지 않을 것으로 고르지 않는다
            continue
        stops.add(r)
        ways.add(r)
        fall.add(r)
        for k in TELL:
            if k in r["out"]:
                put(t, r["out"][k][2] - got, kind, k)
                put(t, r["out"][k][2] - got, "모두", k)
        if "up" in r:
            put(t, 0.0, "본 것")
            if r["up"]:
                put(t, r["up"]["out"][2], "up", "net")
                put(t, 100.0 * r["up"]["fell"], "up", "fell")
        if sooner(r, "be"):
            put(t, r["out"]["be"][2] - got, "be", r["out"]["be"][2] > got)
    first = "📒 산 뒤 4시간을 끝까지 본 것끼리 견주기(%s 부터)%s%s" % (day_of({"t": START}), " — 1/14 까지 빼 둔 것 %d" % hidden if hidden else "", SHORT % short if short else "")
    if not seen:                                             # 다 빠졌으면 그렇다고 적는다(말없이 비면 고장인지 모른다)
        return "".join("\n" + x for x in ([first + " — 견줄 것이 남지 않았다"] if short else []) + list(quick))
    look = lambda *key: "%d번 %+.2f%% · %.0f%%" % (len(seen[key + ("net",)]), seen[key + ("net",)].mean(), seen[key + ("fell",)].mean())      # noqa: E731
    parts, sells = [i for i in range(len(SIDES)) if (i, True, "net") in seen and (i, False, "net") in seen], [k for k in TELL if ("모두", k) in seen]
    signs = {(i, x): sure(apart(seen[i, True, x], seen[i, False, x])) for i in parts for x in ("net", "fell")}      # 우연이 아니라고 말해도 되는 것만 0 이 아니다
    signs.update({k: sure(seen["모두", k].error() + (len(seen["모두", k]),)) for k in sells})

    def said(i, name="앞의 것이"):
        words = [w for w in (("", "더 낫다", "더 나쁘다")[signs.get((i, "net"), 0)], ("", "더 잘 떨어진다", "덜 떨어진다")[signs.get((i, "fell"), 0)]) if w]
        return " → %s %s" % (name, " · ".join(words)) if words else ""
    out = [first] + fall.lines() + stops.lines() + list(quick) + ways.lines() + vs.lines()
    out.append("▶ 사는 쪽: 손절 −2%%로 팔았을 때 한 번 평균 · %d분 안에 −1%% 로 떨어진 비율" % EARLY)
    out += ["· %s %s%s" % (kind, look(kind), said(0, "위의 것보다") if kind == KINDS[2] else "") for kind in KINDS if (kind, "net") in seen]
    if any(parts):                                           # 0 = 급등(바로 위의 줄)
        out.append("산 것과 안 산 신호를 나눠 보면")
        out += ["· %s %s ↔ %s %s%s" % (SIDES[i][0], look(i, True), SIDES[i][1], look(i, False), said(i)) for i in parts if i]
    if ("up", "net") in seen:
        out.append("· %d분 안에 본전까지 오르는 것을 보고 샀으면: %d번 가운데 %s" % (SEE_SEC // 60, len(seen["본 것",]), look("up")))
    if sells:                                                # 으뜸과, 말해도 되는 것만 한 줄씩
        who, rest = [kind for kind in KINDS[:2] if (kind, "net") in seen], [seen["모두", k].mean() for k in sells if k != MAIN and not signs[k]]
        out.append("▶ 그 밖의 파는 법: 손절 −2%%에 더하면 한 번에 몇 %%p (%s)" % " / ".join(who))
        out += ["· %s: %s%s" % (RULES[k][0], " / ".join("%+.2f" % seen[kind, k].mean() if (kind, k) in seen else "-" for kind in who), ("", " → 더 낫다", " → 더 나쁘다")[signs[k]]) for k in sells if k == MAIN or signs[k]]
        out += ["· 나머지 %d가지는 아직 모른다(%+.2f ~ %+.2f)" % (len(rest), min(rest), max(rest))] if rest else []
    less, more = (seen.get(("be", x), Pile()) for x in (True, False))
    if len(less) + len(more):
        out.append("+0.2%% 갔다가 본전 밑으로 온 %d번을 바로 팔았으면: 막은 손실 %s · 놓친 이익 %s" % (len(less) + len(more), won(less.total()), won(more.total())))
    out.append("화살표는 산 것과 안 산 신호를 합쳐 셈한 것이고, 없는 것은 아직 모른다" if any(signs.values()) or any(map(stops.sign, STOPS)) or ways.sign() or fall.sign()
               else "아직은 다 우연일 수 있다(%d일 · %d번을 넘고, 차이가 우연으로 나는 폭보다 커야 말한다)" % (MIN_DAYS, MIN_EACH))
    return "\n" + "\n".join(out)


def quick_lines(folder, now, since, blind):
    """아침 글: 같은 파는 법을 1초마다 봤다면(탐지기 ob_probe 가 매매마다 적어 둔 quick · stops). blind = 급락 연구의 (종목들, 처음, 끝). 적힌 것이 없으면 빈 목록."""
    rows, by, path = [], {}, os.path.join(folder, "probe.jsonl")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                    if r["t"] < since or r["m"] in blind[0] and blind[1] <= r["t"] < blind[2] and now < blind[2]:
                        continue
                    if r.get("quick"):
                        rows.append((r["t"], r["quick"]["net"] - r["quick"]["slow"]))
                    if all(k in r.get("stops", ()) for k in STOPS):      # 폭마다 같은 매매들로 견준다
                        for k in STOPS:
                            by.setdefault(k, []).append((r["stops"][k][1], r["stops"][k][3]))
                except (ValueError, KeyError, TypeError):
                    continue
    out = ["▶ 들고 있는 것을 5초 대신 1초마다 봤으면 한 번에 %s (%d번)" % (verdict(Pile(rows).error() + (len(rows),)), len(rows))] if rows else []
    return out + (["· 손절 폭마다 한 번 평균, 5초 → 1초(산 것 %d번): " % len(by["now"]) + " · ".join("%s %+.2f → %+.2f" % ((name,) + tuple(average(xs) for xs in zip(*by[k]))) for k, name in STOPS.items())] if by else [])


def table(rows, rules):
    lines = []
    for k, (name, _more) in rules.items():
        xs = [r["out"][k][2] for r in rows if k in r["out"]]
        if not xs:
            continue
        s, c, far = Score((0.0, x) for x in xs), compare(rows, k), [r["far"][k] for r in rows if k in r["out"]]
        lines.append("  %s%s: 평균 %+.3f%% · %s · 가장 나쁜 것 %+.2f%% · 꼭대기에서 %.2f%% 내려와 팔고 그 뒤 4시간까지 %+.2f%% 더 갔다%s" % (
            name, "" if len(xs) == len(rows) else "(%d번만)" % len(xs), average(xs), s.odds(), min(xs),
            -average([x[0] for x in far]), average([x[1] for x in far]), "" if k == "now" or not c else " · −2%보다 " + spread(c)))
    return lines


def back_text(back):
    """came 들 → '−2%로는 아직 들고 있을 때 1 · 이미 판 뒤 2'."""
    return "−2%%로는 아직 들고 있을 때 %d · 이미 판 뒤 %d" % (back.count("held"), back.count("gone")) + (" · 언제인지 모르는 것 %d" % back.count(None) if None in back else "")


def sooner_text(rows, rules):
    """지금보다 먼저 판 것들: 막은 손실과 놓친 이익, 판 뒤 다시 올랐나, 신호가 다시 켜져 또 샀으면 그 값까지(제3세션 12/28)."""
    out = []
    for k, (name, _more) in rules.items():
        xs = [r for r in rows if k in r["out"] and "now" in r["out"]]
        cut = [r for r in xs if sooner(r, k)]
        if not cut:
            continue
        gap, back = [r["out"][k][2] - net(r) for r in cut], [came(r, k) for r in cut]
        less, more = [x for x in gap if x > 0], [x for x in gap if x < 0]
        p = pile(xs, lambda r: r["out"][k][2] - net(r) + (rebuy(r, k) or (0, 0.0))[1])
        out.append("  %s: 먼저 판 것 %d — 덜 잃은 것 %d(모두 %+.2f%%p) · 덜 번 것 %d(모두 %+.2f%%p) · 신호가 다시 켜진 것 %d. 또 산 것까지 넣으면 −2%%보다 %s · 산 값 +0.2%% 위로 돌아온 것 %s" % (
            name, len(cut), len(less), sum(less), len(more), sum(more), sum(k in r.get("back", ()) for r in cut), spread(p.error() + (len(p),)), back_text(back)))
    return ["■ −2%보다 먼저 판 것"] + out if out else []


def peaks_text(rows):
    """'지금처럼' 팔 때까지 꼭대기가 어디까지 갔나로 나눠 본 줄들(제3세션 12/28). 실제로 산 것의 돈은 실매매 장부로 센다(ob_live.peaks)."""
    out, rows = [], [r for r in rows if "now" in r["out"]]
    for i, name in enumerate(PEAK_NAMES):
        xs = [r for r in rows if bisect.bisect_right(PEAKS, peak(r) + 0.0025) == i]
        if xs:
            stop, back = sum(r["out"]["now"][1] == "stop" for r in xs), [r for r in xs if r["out"].get("be", ("", ""))[1] == "even"]
            out.append("  %s %d: 평균 %+.3f%% · 손절 %d%s" % (name, len(xs), average([net(r) for r in xs]), stop, " · 본전 밑으로 내려온 것 %d 가운데 +0.2%% 위로 돌아온 것 %s" % (
                len(back), back_text([came(r, "be") for r in back])) if back else ""))
    return ["■ 꼭대기에서 팔았으면 얼마였나(수수료를 뺀 값)로 나누면 — '%s' 로 판 결과" % RULES["now"][0]] + out if out else []


def sides(rows, aside):
    """살 때의 모습으로 갈라 본 줄들. 거른 것은 저마다 그것을 보는 갈래에만 들어간다."""
    out = []
    for name, other, value, edge, skip, _shown in SIDES:
        both = ([], [])
        for r in rows + [r for r in aside if r["skip"] == skip]:
            v = value(r) if "now" in r["out"] else None
            if v is not None:
                both[v < edge].append(r)
        if both[0] and both[1]:
            for text, xs in ((name, both[0]), (other, both[1])):
                n = sum(bool(r.get("skip")) for r in xs)
                out.append("  %s %d%s: 평균 %+.3f%% · 이김 %.0f%% · 떨어진 것 %.0f%%" % (text, len(xs), "(거른 것 %d)" % n if n else "", average([net(r) for r in xs]),
                                                                          100.0 * average([net(r) > 0 for r in xs]), average([fell(r) for r in xs])))
            out.append("    → 앞의 것이 평균 %s · 떨어진 비율 %s" % (verdict(apart(*(pile(xs, net) for xs in both))), verdict(apart(*(pile(xs, fell) for xs in both)), "더 높다", "더 낮다", 0)))
    seen = [r for r in rows if "up" in r and "now" in r["out"]]
    up = [r["up"] for r in seen if r["up"]]
    if up:
        out.append("  바로 사지 않고, 신호 뒤 %d분 안에 매수 1호가가 본전에 닿을 때 샀으면: %d번 가운데 %d번 · 평균 %+.3f%% · 떨어진 것 %.0f%% (그 신호들을 바로 샀으면 평균 %+.3f%% · 떨어진 것 %.0f%%)" % (
            SEE_SEC // 60, len(seen), len(up), average([u["out"][2] for u in up]), 100.0 * average([u["fell"] for u in up]), average([net(r) for r in seen if r["up"]]), average([fell(r) for r in seen if r["up"]])))
    return ["■ 살 때의 모습으로 나눠 보면('%s' 로 팔았을 때. 떨어진 것 = %d분 안에, +0.5%% 에 못 가 보고 −1%% 로) — 으뜸은 첫 줄, 나머지는 참고" % (RULES["now"][0], EARLY)] + out if out else []


def soon_text(rows, aside):
    """산 뒤 몇 분 안에 어디까지 갔나. 적기 시작한 뒤의 것만."""
    out = []
    for name, xs in (("급등한 뒤의 신호", [r for r in rows + aside if r.get("late")]), ("그 밖의 신호", [r for r in rows if r.get("late") == ""])):
        part = [(k, [r for r in xs if str(k) in r.get("soon", ())]) for k in SOON]
        if any(ys for _k, ys in part):
            out.append("  %s %d: " % (name, len(xs)) + " · ".join("%d분 %+.2f/%+.2f%%(%.0f%%)" % (k, average([r["soon"][str(k)][0] for r in ys]), average([r["soon"][str(k)][1] for r in ys]),
                                                                                       100.0 * average([early(r, k) for r in ys])) for k, ys in part if ys))
    return ["■ 산 뒤 그때까지 가장 높았던 값/가장 낮았던 값의 평균(괄호는 +0.5% 에 못 가 보고 −1% 로 떨어진 것)"] + out if out else []


def brief(r, k="now", fresh=None):
    """Line 이 쓰는 것만 → (산 때, 종목, 점수, 파는 때, 순이익 %, 그 신호가 켜진 때, 다시 산 것마다 (산 때, 점수, 파는 때, 순이익 %, 켜진 때)). k = 파는 법.
    fresh = 판 뒤 다시 산 것: None 넣지 않는다 · False 신호가 켜져 있으면 바로 · True 손해 보고 판 뒤에는 새 신호에만.
    again 이 없는 줄(12/28 저녁까지의 판이 적은 것)이면, 먼저 판 법이 처음 다시 산 것 하나만 '지금처럼' 팔 때 함께 판 셈으로 넣는다(rebuy)."""
    t, on, more = r["t"], r["at"].get("on"), []
    if fresh is not None and k in r.get("again", ()):
        more = [(t + sec, score, t + end, got, t + run) for sec, _ask, end, _why, got, run, score in r["again"][k][fresh]]
    elif fresh is not None and sooner(r, k) and rebuy(r, k):
        sec, got = rebuy(r, k)
        more = [(t + sec, 0.0, t + r["out"]["now"][0], got, t + sec)]
    return t, r["m"], (r.get("sig") or {}).get("score") or 0.0, t + r["out"][k][0], r["out"][k][2], t - (on or 0.0), more


class Line(object):
    """차례대로 산 셈: 자리가 비었고 그 종목을 들고 있지 않을 때만, 같은 분에는 점수 높은 것부터. brief 를 하나씩 더하면(add) done 이 성적(Score)을 낸다.
    판 뒤 다시 산 것들도 저마다 제때 차례에 넣는다(처음 것을 자리가 없어 못 샀으면 넣지 않는다). 한 신호에서 이어진 것이라 날은 처음 산 때로 센다(09:00 을 넘겨 또 샀어도 같은 날의 것이다).
    같은 종목의 같은 때 것이 둘이면(앞의 것이 다시 산 것과, 그때 새로 적기 시작한 것) 뒤에 적기 시작한 것을 쓴다 — 더 뒤까지 적혀 있다. fresh = 손해 보고 판 종목은 그 뒤에 켜진 신호에만 다시 산다.
    같은 읽기에 판 것과 산 것은 판 것이 먼저다(실제 매매가 그렇다). 판 초는 둘째 자리까지만 적혀 있어 SAME 초의 여유를 둔다 — 처음에는 여유가 없어 다시 산 것의 절반을 빠뜨렸다(제3세션 12/28).
    하루(09:00 KST 부터)에 DAILY 번까지만 산다. 처음 산 것도 다시 산 것도 센다.
    신호가 켜진 처음만 적혀 있어, 자리가 나기를 기다렸다 산 것은 세지 못한다(견주는 것이 다 그렇다).
    끝난 차례로 적혀 있어 산 차례와 조금 어긋난다: 하루치만 들고 있다가 차례를 맞춘다(한 달치를 다 들고 있으면 서버의 메모리를 20MB 쯤 더 쓴다)."""

    def __init__(self, slots=3, fresh=False):
        self.slots, self.fresh, self.held, self.lost, self.line, self.n = slots, fresh, {}, {}, [], 0      # held = {종목: (파는 때, 날을 세는 때, 순이익 %)}, lost = {종목: 마지막으로 손해 보고 판 때}, line = 아직 차례가 안 온 것들
        self.today, self.count = None, 0                     # 그날 산 수
        self.score, self.got = Score(), None                 # got = [] 로 두면 산 것을 산 차례로 적는다(적지 않으면 None)

    def put(self, m, t, day, score, end, x, run, more=()):
        self.n += 1
        heapq.heappush(self.line, (int((t + SAME) // 60), m, day, self.n, score, t, end, x, run, more))

    def add(self, one):
        t, m, score, end, x, run, more = one
        self.put(m, t, t, score, end, x, run, more)
        self.run(t / 60 - 1440)

    def run(self, until):
        while self.line and self.line[0][0] < until:
            now = [heapq.heappop(self.line)]
            while self.line and self.line[0][0] == now[0][0]:
                now.append(heapq.heappop(self.line))
            if len(now) > 1:                                 # 같은 종목이 둘이면 뒤에 적기 시작한 것이 남는다
                now = sorted({one[1]: one for one in now}.values(), key=lambda one: -one[4])
            for _, m, day, _, _score, t, end, x, run, more in now:
                self.sell(t + SAME)
                if int((t + SAME) // 86400) != self.today:
                    self.today, self.count = int((t + SAME) // 86400), 0
                if m not in self.held:
                    if len(self.held) >= self.slots or self.count >= DAILY:
                        continue
                    if not self.fresh or run >= self.lost.get(m, 0.0) - SAME:
                        self.held[m], self.count = (end, day, x), self.count + 1
                        if self.got is not None:
                            self.got.append((day, x))
                for sec, score, end, x, run in more:
                    self.put(m, sec, day, score, end, x, run)

    def sell(self, t):
        """t 까지 판 것을 판 차례로 성적에 넣는다."""
        for end, m, day, x in sorted((v[0], m) + v[1:] for m, v in self.held.items() if v[0] <= t):
            del self.held[m]
            self.score.add(day, x)
            if x <= 0:
                self.lost[m] = end

    def done(self):
        self.run(float("inf"))
        self.sell(float("inf"))
        return self.score


def lined(xs, slots=3, fresh=False):
    """→ 산 것마다 (날을 세는 때, 순이익 %), 산 차례로."""
    line = Line(slots, fresh)
    line.got = []
    for x in xs:
        line.add(x)
    line.done()
    return line.got


def by_day(got, days):
    """→ {날: 순이익 % 의 합}. 산 것이 없는 날도 0 으로 둔다."""
    out = dict.fromkeys(days, 0.0)
    for t, x in got:
        out[int(t // 86400)] += x
    return out


def lines_text(rows, aside):
    """거르지 않기 · 급등만 거르기 · 내려오는 중까지 거르기 · 네 시간까지 기억해 거르기 · 호가 차이까지 거르기를 저마다 처음부터 끝까지 사 본 셈."""
    known, out, first = [r for r in rows + aside if r.get("late") is not None and "now" in r["out"]], [], None
    for name, ok in (("거르지 않기", lambda r: True), ("급등만 거르기(3% 안으로 내려오면 바로 산다)", lambda r: r["late"] != "surge"), ("내려오는 중까지 거르기", lambda r: not r["late"]),
                     ("네 시간까지 기억해 거르기", lambda r: not (r["late"] or r.get("late4"))), ("내려오는 중까지, 그리고 호가 차이 0.2% 넘는 것도 거르기", lambda r: not r["late"] and (wide(r) or 0) <= 0.2))[:5 if known else 0]:
        got = lined(brief(r) for r in known if ok(r))
        by = by_day(got, {int(r["t"] // 86400) for r in known})
        first = first or by
        c = Pile((86400.0 * d, by[d] - first[d]) for d in by).error()
        out.append("  %s: %d번 · 한 번 %+.3f%% · 모두 %+.1f%%%s" % (name, len(got), average([x for _t, x in got]) or 0.0, sum(x for _t, x in got), "" if by is first else " · 거르지 않기보다 하루에 " + spread(c, 2)))
    return ["■ 자리 셋에 차례대로 샀다면('%s' 로 팔고, 같은 분에는 점수 높은 것부터. 거른 자리에 다른 것을 산 것까지)" % RULES["now"][0]] + out if out else []


def report(rows, hidden, rules=None):
    """모은 것 → 요약 글."""
    rules, short, (rows, aside) = rules or RULES, sum(not whole(r) for r in rows), split([r for r in rows if whole(r)])
    mine = [r for r in rows if r["kind"] == "buy"]
    out = ["[파는 법 견주기] 끝난 것 %d (산 것 %d · 사지 못한 신호 %d)%s%s" % (len(rows), len(mine), len(rows) - len(mine), " · %s ~ %s" % (day_of(rows[0]), day_of(rows[-1])) if rows else "",
                                                                 " · 따로: 거른 신호 %d" % len(aside) if aside else "")]
    if hidden:
        out.append("  급락 연구의 검증 구간이라 1/14 까지 빼 둔 것 %d" % hidden)
    if short:
        out.append(" " + SHORT[2:] % short)
    if not rows:
        return "\n".join(out)
    done = [(r, k) for r in mine if r.get("real") for k, (_name, more) in rules.items() if k in r["out"] and dict(BASE, **more) == (r.get("x") or BASE)]      # k = 그것을 살 때 실제로 쓰던 법
    if done:
        same = [k for r, k in done if r["real"]["why"] == r["out"][k][1] and abs(r["real"]["sec"] - r["out"][k][0]) < 1]
        out.append("  적은 것이 맞나 — 실제로 판 때 · 까닭이 그것을 살 때의 법으로 적은 것과 같은 것: %s · 실제 평균 %+.3f%%" % (
            " · ".join("%s %d/%d" % (rules[k][0], same.count(k), n) for k in rules for n in [sum(j == k for _r, j in done)] if n), average([r["real"]["net"] for r, _k in done])))
    vs, stops, more = Versus(), Stops(), (Fall(True), Fall(True, True), Ways(True))
    for r in rows + aside:
        vs.add(r)
        if not r.get("skip"):
            for x in (stops,) + more:
                x.add(r)
    out += more[0].lines() + more[1].lines() + stops.lines(True) + more[2].lines() + vs.lines(True)
    for name, part in (("산 것", mine), ("사지 못한 신호", [r for r in rows if r["kind"] != "buy"])):
        if part:
            out += ["■ %s %d — 수수료를 뺀 값, ± 는 우연으로도 나는 폭" % (name, len(part))] + table(part, rules) + ([] if "now" not in rules else peaks_text(part) + sooner_text(part, rules))
    out.append("■ 으뜸 비교('%s' − '%s')를 나눠 보면" % (RULES[MAIN][0], RULES["now"][0]))
    half = len(rows) // 2
    for name, part in (("모두", rows), ("산 때 시장이 내리고 있던 것", [r for r in rows if (r["at"]["mk"][2] or 0) < 0]), ("산 때 시장이 오르고 있던 것", [r for r in rows if (r["at"]["mk"][2] or 0) > 0]),
                       ("앞 절반", rows[:half]), ("뒤 절반", rows[half:])):
        c = compare(part, MAIN)
        if c:
            out.append("  %s %d: %s" % (name, c[3], verdict(c)))
    if "now" in rules:
        out += sides(rows, aside) + lines_text(rows, aside) + soon_text(rows, aside)
    out.append("■ 4시간 동안 어디까지 갔나(산 값에서, 수수료 빼기 전)")
    out.append("  오른 쪽: " + " · ".join("+%g%% %.0f%%" % (k, 100.0 * sum(str(k) in r["lv"] for r in rows) / len(rows)) for k in LEVELS if k > 0))
    for k in LEVELS[::-1]:
        hit = [r["lv"][str(k)] for r in rows if str(k) in r["lv"]]
        if k < 0 and hit:
            out.append("  %g%% 까지 내려간 것 %d(%.0f%%) — 그 뒤 +0.2%% 위로 돌아온 것 %.0f%%" % (k, len(hit), 100.0 * len(hit) / len(rows), 100.0 * sum(x[1] >= 0.2 for x in hit) / len(hit)))
    out.append("  그냥 들고 있었으면(한 번 평균): " + " · ".join("%d분 %+.2f%%" % (k, average([r["marks"][str(k)] for r in rows if str(k) in r["marks"]]))
                                                   for k in MARKS if any(str(k) in r["marks"] for r in rows)))
    out.append("  raw 가 다 있지 않은 것 %d" % sum(not r["raw"] for r in rows))
    return "\n".join(out)


def parse_rule(text):
    """'gauge=6,stop=0.015' → (읽을 이름, 다른 것)."""
    more = {}
    for part in text.split(","):
        k, _, v = part.partition("=")
        if k not in tuple(BASE) + MORE:
            raise ValueError("모르는 이름 %r — %s" % (k, " · ".join(tuple(BASE) + MORE)))
        more[k] = float(v)
    if more.get("hold_sec", 0) > PATH_SEC:
        raise ValueError("%d초까지만 적혀 있다" % PATH_SEC)
    if (more.get("fail") or "fast" in more or more.get("deep")) and not more.get("wait"):
        raise ValueError("fail · fast · deep 은 wait(초)와 함께 적는다")
    if more.get("wait"):
        more.setdefault("fast", 1.0)                      # 적지 않으면 급히 빠져도 기다린다
    return text, more


def main(argv=None):
    ap = argparse.ArgumentParser(description="산 뒤 4시간의 기록으로 파는 법을 견준다(주문 없음)")
    ap.add_argument("--dir", default=os.path.join(os.path.expanduser(os.environ.get("OB_PILOT_STATE_DIR", "~/ob_pilot_state")), "paths"))
    ap.add_argument("--replay", action="store_true", help="raw 를 처음부터 다시 돌린다")
    ap.add_argument("--rule", action="append", default=[], help="다시 돌려 볼 파는 법, 예: gauge=6,stop=0.015 (여러 번 적을 수 있다)")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")          # 윈도우에서 표를 파일이나 다른 프로그램으로 받으면 cp949 라 '−' 에서 멈춘다
    try:
        rules = dict(RULES, **{t: parse_rule(t) for t in a.rule})
    except ValueError as e:
        print("파는 법을 읽지 못했다: %s" % e)
        return 2
    if a.replay or a.rule:
        got = [load(os.path.join(d, fn), rules) for d, _, fns in os.walk(os.path.join(a.dir, "raw")) for fn in sorted(fns) if fn.endswith(".gz")]
        rows, hidden = visible([tr.row() for tr in got if tr is not None], time.time())
    else:
        rows, hidden = visible(each(a.dir), time.time())
    print(report(rows, hidden, rules))
    return 0


if __name__ == "__main__":
    sys.exit(main())
