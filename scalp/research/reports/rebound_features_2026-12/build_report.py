# -*- coding: utf-8 -*-
"""report.md 를 만든다: head.md(손으로 쓴 머리) + 계산 결과 표(OUT 의 *.md) + 코드 지문. screen_full*.md 도 옮긴다.
사용: build_report.py OUT [OUT_TK — trade_only.py 의 결과 폴더(있으면 '체결만으로 되는 지표 4개' 절을 붙인다)]"""
import hashlib
import sys
from pathlib import Path

OUT = Path(sys.argv[1])
TK = Path(sys.argv[2]) if len(sys.argv) > 2 else None
R = Path(__file__).parent
CODE = ["fetch.py", "grid.py", "events.py", "check.py", "labels_trade.py", "baseline.py", "features.py", "screen.py", "combine.py", "candidate.py",
        "placebo.py", "entry_side.py", "trade_only.py"]
h = lambda f: hashlib.sha256((R / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:16]
read = lambda f: (OUT / f).read_text(encoding="utf-8").rstrip("\n")
parts = [(R / "head.md").read_text(encoding="utf-8").rstrip("\n"),
         "- 코드 sha256 앞 16자: " + " · ".join("`%s` %s" % (f, h(f)) for f in CODE), ""]
for f in ("labels_trade.md", "baseline_trade.md", "screen_trade.md", "combine_trade.md", "candidate_trade.md", "placebo.md", "entry_side.md", "features.md"):
    parts += [read(f), ""]
if TK is not None and (TK / "trade_only.md").exists():     # 고문 판정 12/06 ② 8
    rd = lambda f: (TK / f).read_text(encoding="utf-8").rstrip("\n")
    parts += [rd("trade_only.md"), "",
              rd("screen_trade.md").replace("\n### ", "\n#### ").replace("## 지표 하나씩 가리기", "### 가린 결과", 1), "",
              rd("screen_full_trade.md").replace("## 지표별 표", "### 지표별 표", 1), ""]
if (OUT / "regime.md").exists():                         # '큰 상승' 연구의 regime_table.py 가 만든다(고문 판정 12/06 ② 6)
    parts += [read("regime.md"), ""]
parts += ["## 참고: 1분봉 답으로 낸 결과", "",
          "판정 ② 전에는 1분봉 고가·저가로 답을 냈다(+X 는 고가 ≥ 목표가, 같은 분 둘 다 닿으면 미상, +X 손익은 갭이면 그 분 시가). "
          "아래는 정정(2026-12-05) 때 지표 214개로 다시 낸 값이다(처음 계산은 체결 흐름 14개를 더하기 전의 200개였다). 결론은 같다.", ""]
for f in ("baseline.md", "screen.md", "candidate.md"):
    parts += [read(f).replace("\n### ", "\n#### ").replace("## ", "### ", 1), ""]
parts.append("지표별 전체 표(탐색 구간, 지표 × 답)는 `screen_full.md`(체결 답)와 `screen_full_1m.md`(1분봉 답)에 있다.")
(R / "report.md").write_text("\n".join(parts) + "\n", encoding="utf-8")
(R / "screen_full.md").write_text((OUT / "screen_full_trade.md").read_text(encoding="utf-8"), encoding="utf-8")
(R / "screen_full_1m.md").write_text((OUT / "screen_full.md").read_text(encoding="utf-8"), encoding="utf-8")
print(len((R / "report.md").read_text(encoding="utf-8").split("\n")), "줄")
