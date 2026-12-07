# -*- coding: utf-8 -*-
"""report.md 를 만든다: head.md + 가리기 결과((가) 급락, (나) 방아쇠) + 거꾸로 보는 표 + 장세로 나눈 기준선. 전체 표는 screen_full_*.md 로 옮긴다.
사용: build_report.py OUT(급락) OUT_TRIG(방아쇠) OUT_ZZ(지그재그)"""
import sys
from pathlib import Path

R = Path(__file__).parent
crash, trig, zz = (Path(x) for x in sys.argv[1:4])
read = lambda p: p.read_text(encoding="utf-8").rstrip("\n")
parts = [read(R / "head.md"), "", read(crash / "screen_big.md"), "", read(trig / "screen_big.md"), ""]
if (zz / "backward.md").exists():
    parts += [read(zz / "backward.md"), ""]
if (crash / "regime.md").exists():
    parts += [read(crash / "regime.md"), ""]
parts.append("지표별 전체 표(탐색 구간)는 `screen_full_crash.md`((가))와 `screen_full_trig.md`((나))에 있다.")
(R / "report.md").write_text("\n".join(parts) + "\n", encoding="utf-8")
(R / "screen_full_crash.md").write_text(read(crash / "screen_big_full.md") + "\n", encoding="utf-8")
(R / "screen_full_trig.md").write_text(read(trig / "screen_big_full.md") + "\n", encoding="utf-8")
print(len(read(R / "report.md").split("\n")), "줄")
