# -*- coding: utf-8 -*-
"""보고서를 묶는다: 머리말(판정표는 verdict.json 의 값으로 채운다) + study.py 의 표 + 검산 결과 + 7일 체결 진단.
사용: assemble.py OUT CODE_DIR REPORT.md"""
import hashlib
import json
import math
import sys
from pathlib import Path

OUT, CODE, DEST = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
v = json.loads((OUT / "verdict.json").read_text(encoding="utf-8"))
body = (OUT / "report_body.md").read_text(encoding="utf-8")
check = (OUT / "check.txt").read_text(encoding="utf-8").strip() if (OUT / "check.txt").exists() else ""
diag = (OUT / "diag7.md").read_text(encoding="utf-8").strip() if (OUT / "diag7.md").exists() else "## 7일 체결 진단 (판정 아님)\n\n돌리지 못했다."
bk = json.loads((CODE / "baskets.json").read_text(encoding="utf-8"))
n_coins = len({m for ms in bk.values() for m in ms})
sha = lambda name: hashlib.sha256((CODE / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:16]


def pct(x, d=2):
    return "-" if x is None or (isinstance(x, float) and math.isnan(x)) else ("%+." + str(d) + "f%%") % (100 * x)


def crit(s):
    """HOLDOUT 요약 → [(기준, 값, 채움)] — study.py 의 passed() 와 같은 순서·같은 기준."""
    if not s.get("n"):
        return [("사건 ≥ 100 이고 날 ≥ 20", "0건", False)] + [(c, "-", False) for c in ("일별 평균 > 0", "90% 구간 하한 > 0", "스트레스 비용 평균 > 0", "최다 종목 제외 > 0", "상위 5일 제외 > 0", "대조군보다 > 0")]
    ok = lambda x: x is not None and not (isinstance(x, float) and math.isnan(x)) and x > 0
    g = s.get
    return [("사건 ≥ 100 이고 날 ≥ 20", "%d건 / %d일" % (s["n"], s["days"]), s["n"] >= 100 and s["days"] >= 20),
            ("5분 순수익 일별 평균 > 0", pct(g("mean")), ok(g("mean"))),
            ("일 단위 부트스트랩 90% 구간 하한 > 0", "%s (%s ~ %s)" % (pct(g("lo")), pct(g("lo")), pct(g("hi"))), ok(g("lo"))),
            ("스트레스 비용(10bp + 두 칸) 평균 > 0", pct(g("stress")), ok(g("stress"))),
            ("최다 종목 제외 > 0", "%s (%s %.0f%% 제외)" % (pct(g("ex_coin")), s["top_coin"], 100 * s["top_share"]), ok(g("ex_coin"))),
            ("상위 5일 제외 > 0", pct(g("ex_top5")), ok(g("ex_top5"))),
            ("대조군보다 > 0", "%s (%s ~ %s, 짝 %d건)" % (pct(g("vs_ctrl")), pct(g("vs_lo")), pct(g("vs_hi")), g("ctrl_n", 0)), ok(g("vs_ctrl")))]


c1, c2 = crit(v["s1"]["holdout"]), crit(v["s2"]["holdout"])
h1, h2 = v["s1"]["holdout"], v["s2"]["holdout"]
word = lambda ok: "**합격**" if ok else "**불합격 — 종료**"
assert all(x[2] for x in c1) == bool(v["s1"]["pass"]) and all(x[2] for x in c2) == bool(v["s2"]["pass"]), "판정표가 study.py 의 판정과 다르다"
H = ["# 횡보 중 거래 증가 · 뒤처진 알트 — 사전 고정안의 한 번 판정 (2026-11-30)", "",
     "고문 판정 2026-11-25 ① 이 결과를 보기 전에 고정한 주 정의 2개를, 고문 판정 2026-11-26 ② 의 순서대로 뒤 110일(HOLDOUT)에서 **한 번** 판정했다.",
     "**연구용이다. 여기서 나온 규칙을 돈에 바로 쓰지 않는다.** 정의를 바꾼 재실행은 하지 않는다.", "",
     "## 새 판정 (HOLDOUT 2026-08-03 ~ 2026-11-20, 주 정의, 5분 보유, 왕복 비용 = 10bp + 호가 한 칸)", "",
     "| 합격 기준 | 시나리오 1 횡보 중 거래 증가 | | 시나리오 2 뒤처진 알트 | |", "|---|---|---|---|---|"]
for (a, b1, ok1), (_a, b2, ok2) in zip(c1, c2):
    H.append("| %s | %s | %s | %s | %s |" % (a, b1, "○" if ok1 else "✗", b2, "○" if ok2 else "✗"))
H += ["| **판정** | %s | | %s | |" % (word(v["s1"]["pass"]), word(v["s2"]["pass"])), "",
      "일곱 기준을 모두 채워야 합격이다. TRAIN(앞 255일) 값은 본문에 참고로 실었고 판정에 쓰지 않았다.", "",
      "- **시나리오 1.** 거래가 몰린 뒤 5분 동안 움직인 크기는 대조군보다 컸다(절대값 평균 %s 대 %s). 방향은 없었다(부호 평균 %s 대 %s). 변동만 커지고 순상승은 남지 않았다." % (
          pct(h1.get("ev_abs_m"), 3).lstrip("+"), pct(h1.get("ctrl_abs"), 3).lstrip("+"), pct(h1.get("ev_signed_m"), 3), pct(h1.get("ctrl_signed"), 3)),
      "- **시나리오 2.** 실제로 거래되고 있던 '뒤처진' 종목만 골라도, 진입 뒤 5분 수익은 비용 전 %s 로 비용(평균 %s)에 못 미쳤고 대조군과의 차이도 0 을 가르지 못했다(%s, 90%% 구간 %s ~ %s)." % (
          pct(h2.get("ev_signed_m"), 3), pct(h2.get("cost"), 3).lstrip("+"), pct(h2.get("vs_ctrl"), 3), pct(h2.get("vs_lo"), 3), pct(h2.get("vs_hi"), 3)),
      "- 두 시나리오 모두 **전진 등록하지 않는다.** 정의를 바꾼 재실행도 하지 않는다 (고문 판정 11/26 ② 7).", "",
      "## 기존 결과와 이 판정은 다른 것이다", "",
      "| | 기존 결과 (확정) | 새 판정 (이 보고서) |", "|---|---|---|",
      "| 무엇 | 사용자 최초 설계안 그대로 | 고문이 다섯 군데를 고쳐 고정한 주 정의 |",
      "| 어디 | `../vol_lag_2026-11/report.md` (커밋 0f5195a, main 에는 6fe6a14) | 이 폴더 |",
      "| 종목 | 고정 20종목 | 매달 다시 고른 거래대금 상위 30종목 중 호가 한 칸 ≤ 15bp |",
      "| 비용 | 왕복 0.20% 고정 | 10bp + 호가 한 칸 (스트레스: 두 칸) |",
      "| 판정 구간 | 1년 전체(2025-11-19 ~ 2026-11-19) | 뒤 110일만 |",
      "| 결과 | 두 시나리오 모두 기준 미달 | 위 표 |", "",
      "기존 결과의 숫자는 이 보고서에 섞지 않았다.", "",
      "## 먼저 읽을 것", "",
      "- **이미 본 구간이다.** 쓰기 세션은 기존 결과(0f5195a)에서 비슷한 정의로 2026-07-20 ~ 11-19 의 성적을 봤고, 고문도 최근 30일 자료로 그 기본 칸을 다시 계산해 봤다. "
      "주 정의는 그 전에 고문이 신호 빈도만 보고 고정했고(11/25 ①), 쓰기 세션은 판정이 비워 둔 세부를 계산 전에 적어 두었으며(11/26, `study.py` 머리말) 그 뒤 바꾸지 않았다. 그래도 새 자료와 같은 무게로 읽지 않는다.",
      "- **살아남은 종목만이다.** 지금 상장된 종목만 시세를 받을 수 있다. 그사이 거래지원이 끝난 종목(예: 2026-11-16 SOPH·ZIL)은 바스켓에 들어가지 못했다. "
      "BLUR(2026-05 바스켓)는 2026-11-30 에 거래지원이 끝나 그 뒤로는 다시 받을 수 없다 — 이 계산에는 그 전에 받은 자료가 들어 있다.",
      "- **봉 가격 기준이다.** 진입은 다음 1분봉 시가이고 실제 체결가는 확인하지 않았다. 다음 분에 거래가 없던 사건은 격자 값(직전 종가)으로 진입한 것으로 계산하고 그 수를 따로 적었다. "
      "비용의 '호가 한 칸' 은 하한이다(실제 호가 간격은 그보다 넓을 수 있다).",
      "- **앞선 연구와의 관계.** 2026-08 의 1분봉 전수 검정(`scalp/CROSS_CHECK.md`: 29종목, 191만 표본, 511칸)과 틱 주문흐름 검정(`scalp/FLOW_FINDINGS.md`: 1,500칸)은 "
      "'거래대금 급증에는 방향 정보가 없다' 고 결론 냈다. 이번에 새로 본 것은 '횡보와 거래 증가의 결합' 과 '업비트 안에서의 후행' 둘뿐이다.",
      "- **체결 구성과 호가는 과거 자료가 없다**(체결 7일, 호가 0일). 맨 아래 7일 체결 진단은 참고이고 판정이 아니다.", "",
      "## 보존 메모", "",
      "- 코드(이 폴더, sha256 앞 16자): `fetch.py` %s · `study.py` %s · `check.py` %s · `diag7.py` %s · `assemble.py` %s" % tuple(sha(n) for n in ("fetch.py", "study.py", "check.py", "diag7.py", "assemble.py")),
      "- 사건별 원자료: `events.csv.gz` (주 정의 사건 전부 — 신호 시각, 진입가, 호가 한 칸, 비용, 1·3·5·10·15분 수익, 짝지은 대조 분). 달마다의 바스켓: `baskets.json`. 지금의 공식 호가 단위: `instruments.json`.",
      "- 시세를 받지 않고 판정표만 확인하려면: `python3 -I scalp/research/reports/flow_lag_2026-11/from_csv.py scalp/research/reports/flow_lag_2026-11/events.csv.gz` — 사건 파일만으로 HOLDOUT 판정값 일곱 개가 다시 나온다(본 계산의 값과 소수 여섯 자리 안에서 같음을 확인했다).",
      "- 받은 자료: 달마다의 바스켓 %d개(2025-11 ~ 2026-11)에 한 번이라도 든 종목 %d개를 모두 받았다(조회 실패 0). 받지 못한 것은 지금 상장 목록에 없는 종목뿐이고, 그런 종목은 바스켓을 고를 때 이미 빠져 있다." % (len(bk), n_coins),
      "- 한 순서: 자료 받기 → 호가 단위 표 확인(성적을 내기 전. 이때 확인 방식을 '가장 작은 가격 차' 에서 '체결가가 칸에 맞는 비율' 로 한 번 바꿨다 — 옛 호가 단위의 주문이 드물게 체결된 값에 속았기 때문이다. 표와 정의는 그대로다) "
      "→ 가짜 자료(`gen_synth.py`)로 계산·검산 코드가 끝까지 도는지 시험 → 실제 자료로 `study.py` 1회 → `check.py` 대조 → 7일 진단. 본 계산 뒤 `study.py` 는 바꾸지 않았다.",
      "- 재현 (WORK = 아무 작업 폴더. 시세 원본 약 0.3GB 는 저장소에 없다. 거래지원이 끝난 종목은 다시 받을 수 없어 그만큼 달라진다):", "",
      "```",
      "python3 -I scalp/research/reports/flow_lag_2026-11/fetch.py WORK/data 14          # 일봉 → 달마다 바스켓 → 1분봉. 약 3시간",
      "python3 -I scalp/research/reports/flow_lag_2026-11/study.py WORK/data WORK/out ticks   # 호가 단위 표 확인만 (성적을 내기 전에)",
      "python3 -I scalp/research/reports/flow_lag_2026-11/study.py WORK/data WORK/out         # 약 10분, 메모리 8GB",
      "python3 -I scalp/research/reports/flow_lag_2026-11/check.py WORK/data WORK/out > WORK/out/check.txt",
      "python3 -I scalp/research/reports/flow_lag_2026-11/diag7.py . WORK/data WORK/out       # 돌린 날의 최근 7일 — 날마다 달라진다",
      "python3 -I scalp/research/reports/flow_lag_2026-11/assemble.py WORK/out scalp/research/reports/flow_lag_2026-11 report.md",
      "```", "",
      "`baskets.json` 을 WORK/data 에 먼저 넣어 두면 그때의 바스켓 그대로 받는다(없으면 지금의 일봉으로 다시 고른다).", "",
      "## 정의 ([판정] = 고문 판정 11/25 ① · 11/26 ②, [정함] = 판정이 비워 둔 세부를 쓰기 세션이 계산 전에 정한 것)", "",
      "| 항목 | 정의 |", "|---|---|",
      "| 자료 | 업비트 1분봉 2025-11-21 ~ 2026-11-20 (UTC). 분 격자로 펴고 무거래 분은 거래대금 0, 가격은 직전 종가 [판정]. 종목은 바스켓에 든 달과 그 전날 하루만 받았다 [정함] |",
      "| 구간 | 날 기준 앞 70% TRAIN, 뒤 30% HOLDOUT [판정] → 앞 255일(~2026-08-02), 뒤 110일(2026-08-03~) [판정 11/26 ②] |",
      "| 바스켓 | 매달 1일, 직전 30일 일봉 거래대금 상위 30종목, 스테이블 제외 [판정]. 법정화폐 연동 토큰(USDT·USDC·JPYC·EURC 등) 제외, 금 연동 XAUT 는 유지 [판정 11/26 ②]. 선정용 일봉은 2025-11-21 이전 것도 쓴다 [판정 11/26 ②] |",
      "| 매수 대상 | 바스켓 종목 중 신호 시점 호가 한 칸 ÷ 신호봉 종가 ≤ 15bp [판정]. 호가 한 칸 = 가격대별 표(공식 값 + 관측 간격으로 확인) |",
      "| 진입·청산 | 다음 1분봉 시가에 진입, h 번째 분의 종가에 청산. 주 판정 5분, 1·3·5·10·15분을 모두 적는다 [판정] |",
      "| 비용 | 왕복 = 수수료 10bp + 호가 한 칸 ÷ 진입가. 스트레스 = 10bp + 두 칸. 한 봉 늦춘 값 = 다음 봉 종가 진입 [판정]. 순수익 = 수익 − 비용 [정함] |",
      "| 통계 | 같은 시각 사건을 먼저 평균 → 날 평균. 일 단위 부트스트랩 90% 구간 [판정] (1만 번, 씨앗 20261125 [정함]) |",
      "| 시나리오 1 주 정의 | 막 닫힌 1분봉 거래대금 ≥ 직전 1440분(현재 봉 제외)의 99.5 백분위이고 직전 봉은 그 아래 / 신호봉 포함 최근 60분 (고−저)÷저 ≤ 1.0% / 신호봉 종가 등락이 max(0.1%, 한 칸) 이내 / 같은 종목 15분 묶음. BTC 포함 [판정]. 등락 = 직전 봉 종가 대비 [판정 11/26 ②] |",
      "| 시나리오 1 대조군 | 같은 종목, 같은 UTC 시, ±1일 안에서 횡보·봉 등락 조건은 같고 거래대금이 40~60 백분위인 분. 사건과 15분 이상 떨어진 것 중 가장 가까운 1개, 재사용 금지 [판정]. 구간 경계를 넘지 않는다 [판정 11/26 ②] |",
      "| 시나리오 2 주 정의 | 1분봉 마감마다: 비교군 = 바스켓에서 대상과 BTC 를 뺀 종목 중 직전 5분에 거래가 있었던 것(12개 이상일 때만) / 직전 5분 수익 > 0 인 비율 ≥ 2/3 이고 중앙값 ≥ +0.5% / 대상 직전 5분 수익 ±0.2% 이내이고 5분 중 거래 있는 분 ≥ 4 / BTC ±0.3% 이내 / 대상별 15분 묶음. BTC 는 대상에서 제외 [판정] |",
      "| 시나리오 2 대조군 | 같은 대상, 같은 UTC 시, ±1일 안에서 대상 조건은 같고 비교군 중앙값이 ±0.1% 이내인 분 [판정]. 고르는 법은 시나리오 1 과 같다 [판정 11/26 ②] |",
      "| 점검 | 거래소 점검 직후의 사건도 주 정의에 그대로 두고, 뺀 값은 보조로 낸다 [판정 11/26 ②] |",
      "| 합격 | HOLDOUT, 주 정의 1개만: 위 표의 일곱 기준 모두 [판정]. 보조 칸은 설명용이고 판정에 쓰지 않는다 |", "",
      "그 밖의 세부(백분위 계산법, 보조 칸의 정의 등)는 `study.py` 머리말에 있다.", ""]
T = ["## 별도 계산과의 대조", "",
     "`check.py` 는 `study.py` 의 배열·함수를 쓰지 않고 원자료를 한 분씩 도는 단순 계산으로 사건 시각, 대조 분, 성적을 다시 낸다.", "",
     "```", check or "(돌리지 않았다)", "```", "", diag, ""]
DEST.write_text("\n".join(H) + body.rstrip("\n") + "\n\n" + "\n".join(T), encoding="utf-8")
print("판정: 시나리오 1 %s, 시나리오 2 %s → %s (%d줄)" % ("합격" if v["s1"]["pass"] else "불합격", "합격" if v["s2"]["pass"] else "불합격", DEST, DEST.read_text(encoding="utf-8").count("\n")))
