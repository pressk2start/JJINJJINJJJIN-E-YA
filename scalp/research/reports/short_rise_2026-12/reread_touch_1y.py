# -*- coding: utf-8 -*-
"""다시 읽기 — 이미 낸 결과 글의 표에서 '오름 닿음이 늘고 내림 닿음은 늘지 않은 줄' 을 모은다. 고문 판정 2026-12-11 ⑧ B-1. [다시 읽기, 새 계산 없음]

1년치 결과 글은 끝 가격을 앞세워 읽었다. 끝 가격 때문에 지나친 급등 예측 후보가 있는지, 표에 이미 적힌 닿음 비율로 다시 본다. 원자료는 읽지 않는다 — 결과 글(md)의 표만 읽는다.

[정함 — 고문 판정 12/11 ⑧ B-1 이 정한 것. 읽기 전에 적는다]
  지금까지 결과 글의 줄 가운데 오름 닿음과 내림 닿음이 함께 있는 줄을 모은다. 그 표의 기준 줄 대비 오름 증가 ≥ 3%p 이면서 내림 증가 ≤ 1%p 인 줄을 목록으로(파일·줄·칸·묶음 수). 없으면 '없음'.
[정함 — 쓰기 세션이 더한 것, 2026-12-11, 읽기 전]
  · 값의 두 종류를 나눈다.
      닿음 — 정해진 시간 안에 +x% 에 닿은 비율과 −x% 에 닿은 비율(서로 독립, 둘 다 늘 수 있다). 같은 크기의 +x 와 −x 를 짝짓는다(+5 와 −5, +10 과 −10, +15 와 −15).
      먼저 닿음 — +x 와 −x 가운데 먼저 닿은 쪽의 몫(네 숫자의 앞 둘, '+x / −x 먼저'). 같은 기준(≥ 3%p, ≤ 1%p)으로 따로 적는다.
  · 기준 줄 = 같은 표(무리가 나뉜 표는 같은 무리) 안에서 이름이 '바스켓 전체(기준)' > '무리 전체' > '전체' > '아무 때' 인 줄. 기준 줄이 없는 표는 건너뛰고 그 수를 적는다.
  · 열 머리로 종류를 가린다: '닿음' 이 들었거나 '+x% / −x%' 꼴이면서 '먼저'·'네 숫자' 가 없으면 닿음, '먼저' 또는 '네 숫자' 가 들었으면 먼저 닿음.
    '먼저' 열 바로 뒤의 '+x% / −x%' 열(trend_1y·buy_style_1y 의 ±3%)도 먼저 닿음이다.
  · 크기: 그 줄의 '칸'·'건수'·'종목·날'·'묶음' 열을 그대로 옮긴다. 값이 '-' 인 줄은 건너뛴다.
[고침 — 첫 결과를 본 뒤, 2026-12-11. 기준은 그대로다]
  · 크기 열이 없는 표(box_money_1y·trend_1y·buy_style_1y 의 둘째 표)는 같은 제목·같은 줄 이름의 앞 표에서 크기를 가져온다.
  · 무리별 1시간봉 표(wide_1y·wide2_1y·box_money_hour_1y)의 네 숫자는 ±15% 다(열 머리에 적혀 있지 않다).
  · rise_ladder_1y 의 사다리 표('다음 문턱 먼저')는 오름 목표가 줄마다 다른 거리(다음 문턱)라 기준 줄('아무 때', +1%)과 견줄 수 없어 뺐다. 뺀 표의 수를 적는다.
사용: reread_touch_1y.py DIR OUT   (DIR = 결과 글이 든 폴더) → OUT/reread_touch_1y.md"""
import re
import sys
from pathlib import Path

PCT = re.compile(r"([+-−]?\d+(?:\.\d+)?)%")
TOK = re.compile(r"([+−-])(\d+(?:\.\d+)?)%")
BASE = ("바스켓 전체(기준)", "무리 전체", "전체", "아무 때")
SIZE = ("칸", "건수", "종목·날", "묶음", "이어진 묶음", "묶음 수")
UP_MIN, DN_MAX = 3.0, 1.0
X_DEFAULT = {"wide_1y.md": "15", "wide2_1y.md": "15", "box_money_hour_1y.md": "15"}


def num(s):
    return float(s.replace("−", "-"))


def tables(text):
    """md → [(머리 줄 번호, 제목, 머리 열들, [(줄 번호, 칸들)])]"""
    out, head, cur, title = [], None, None, ""
    for i, ln in enumerate(text.splitlines(), 1):
        if ln.startswith("#"):
            title = ln.lstrip("#").strip()
        if ln.startswith("|"):
            if ln.startswith("|---"):
                continue
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            if cur is None:
                cur, head = [], (i, title, cells)
            else:
                cur.append((i, cells))
        elif cur is not None:
            out.append(head + (cur,))
            cur = None
    if cur is not None:
        out.append(head + (cur,))
    return out


def kinds(header):
    """열마다 (종류, 짝들). 종류: 'touch' · 'first' · None. 짝 = [(크기, 오름 자리, 내림 자리, 열 번호들)]"""
    out = [None] * len(header)
    for j, h in enumerate(header):
        first = ("먼저" in h) or ("네 숫자" in h)
        toks = TOK.findall(h)
        if first:
            k = re.search(r"±(\d+)%", h) or re.search(r"\+(\d+)%", h) or re.search(r"(\d+)%", h)
            out[j] = ("first", [(k.group(1) if k else "?", 0, 1, (j,))])
        elif toks and ("닿음" in h or re.fullmatch(r".*\+(\d+)% / −\1%.*", h)):
            prev_first = j > 0 and out[j - 1] is not None and out[j - 1][0] == "first"
            if prev_first and "닿음" not in h:
                k = re.search(r"\+(\d+)%", h)
                out[j] = ("first", [(k.group(1), 0, 1, (j,))])
                continue
            sign = [(s, v) for s, v in toks]
            ups = {v: n for n, (s, v) in enumerate(sign) if s == "+"}
            dns = {v: n for n, (s, v) in enumerate(sign) if s in "−-"}
            nxt = header[j + 1] if j + 1 < len(header) else ""
            if not dns and nxt.startswith("−"):                                  # box_money: 내림이 다음 열에
                dn2 = {v: n for n, (s, v) in enumerate(TOK.findall(nxt))}
                out[j] = ("touch", [(v, ups[v], dn2[v], (j, j + 1)) for v in ups if v in dn2])
            else:
                out[j] = ("touch", [(v, ups[v], dns[v], (j,)) for v in ups if v in dns])
    return out


def split_label(header, cells):
    """(무리, 이름)"""
    if header[0] == "무리" and len(cells) > 1:
        return cells[0], cells[1]
    if header[0].startswith("무리 · ") and " · " in cells[0]:
        g, n = cells[0].split(" · ", 1)
        return g, n
    return "", cells[0]


def values(cells, cols, iu, idn):
    """(오름, 내림) %, 없으면 None"""
    if len(cols) == 1:
        v = PCT.findall(cells[cols[0]])
        if len(v) <= max(iu, idn):
            return None
        return num(v[iu]), num(v[idn])
    a, b = PCT.findall(cells[cols[0]]), PCT.findall(cells[cols[1]])
    if len(a) <= iu or len(b) <= idn:
        return None
    return num(a[iu]), num(b[idn])


def scan(path):
    text = path.read_text(encoding="utf-8")
    hits, checked, skipped, ladder = [], 0, 0, 0
    sizes = {}
    for hline, title, header, rows in tables(text):
        size_cols = [j for j, h in enumerate(header) if any(h.startswith(s) for s in SIZE)]
        if size_cols:
            for _ln, cells in rows:
                if len(cells) == len(header):
                    g, name = split_label(header, cells)
                    sizes[(title, g, name)] = "; ".join("%s %s" % (header[c], cells[c]) for c in size_cols)
        if any("다음 문턱" in h for h in header):
            ladder += 1
            continue
        ks = kinds(header)
        if not any(ks):
            continue
        groups = {}
        for ln, cells in rows:
            if len(cells) != len(header):
                continue
            g, name = split_label(header, cells)
            groups.setdefault(g, []).append((ln, name, cells))
        for g, rs in groups.items():
            base = None
            for b in BASE:
                base = next((r for r in rs if r[1] == b or r[1].startswith(b + " ")), None)
                if base:
                    break
            if base is None:
                skipped += 1
                continue
            size_cols = [j for j, h in enumerate(header) if any(h.startswith(s) for s in SIZE)]
            for j, k in enumerate(ks):
                if not k:
                    continue
                kind, pairs = k
                for x, iu, idn, cols in pairs:
                    x = X_DEFAULT.get(path.name, x) if x in ("?",) or ("네 숫자" in header[j] and "±" not in header[j]) else x
                    bv = values(base[2], cols, iu, idn)
                    if bv is None:
                        continue
                    for ln, name, cells in rs:
                        if ln == base[0]:
                            continue
                        v = values(cells, cols, iu, idn)
                        if v is None:
                            continue
                        checked += 1
                        du, dd = v[0] - bv[0], v[1] - bv[1]
                        if du >= UP_MIN and dd <= DN_MAX:
                            hits.append({"file": path.name, "line": ln, "title": title, "group": g, "name": name, "kind": kind, "x": x,
                                         "col": " + ".join(header[c] for c in cols), "base": bv, "row": v, "du": du, "dd": dd,
                                         "size": ("; ".join("%s %s" % (header[c], cells[c]) for c in size_cols)) or sizes.get((title, g, name), "")})
    return hits, checked, skipped, ladder


def main(DIR, OUT):
    files = sorted(p for p in DIR.glob("*_1y*.md") if "reread" not in p.name and not p.name.endswith("_630.md"))
    allh, tot_c, tot_s, tot_l = [], 0, 0, 0
    for p in files:
        h, c, s, lad = scan(p)
        allh += h
        tot_c += c
        tot_s += s
        tot_l += lad
    md = ["## 다시 읽기 — 오름 닿음은 늘고 내림 닿음은 늘지 않은 줄 (고문 판정 12/11 ⑧ B-1, 2026-12-11) [다시 읽기]", "",
          "이미 낸 결과 글 %d개의 표만 읽었다(새 계산 없음). 기준은 고문이 정했다: 그 표의 기준 줄 대비 오름 증가 ≥ %.0f%%p 이면서 내림 증가 ≤ %.0f%%p. 정의는 `reread_touch_1y.py` 머리에 있다." % (len(files), UP_MIN, DN_MAX),
          "견준 줄·짝 %s개, 기준 줄이 없어 건너뛴 표(무리) %d개, 견줄 수 없어 뺀 사다리 표 %d개. **어느 줄도 따로 검증된 것이 아니다** — 결과를 다 본 뒤 고르는 목록이라 우연으로도 나온다." % (format(tot_c, ","), tot_s, tot_l), ""]
    for kind, lab in (("touch", "닿음(정해진 시간 안에 +x · −x 에 닿은 비율)"), ("first", "먼저 닿음(+x 와 −x 가운데 먼저 닿은 쪽의 몫)")):
        hs = [h for h in allh if h["kind"] == kind]
        md += ["### %s — %d줄" % (lab, len(hs)), ""]
        if not hs:
            md += ["없음.", ""]
            continue
        md += ["| 파일 · 줄 | 표 | 줄 이름 | 열 (±x) | 기준: 오름 / 내림 | 그 줄: 오름 / 내림 | 오름 증가 / 내림 증가 | 크기 |", "|---|---|---|---|---|---|---|---|"]
        for h in sorted(hs, key=lambda h: (h["file"], h["line"])):
            md.append("| `%s` %d | %s | %s%s | %s (±%s%%) | %.1f%% / %.1f%% | %.1f%% / %.1f%% | %+.1f%%p / %+.1f%%p | %s |" % (
                h["file"], h["line"], h["title"][:40], (h["group"] + " · ") if h["group"] else "", h["name"][:60], h["col"][:40], h["x"],
                h["base"][0], h["base"][1], h["row"][0], h["row"][1], h["du"], h["dd"], h["size"][:80]))
        md.append("")
    (OUT / "reread_touch_1y.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
