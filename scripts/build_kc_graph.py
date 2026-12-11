#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_kc_graph.py — 由課程手冊參考檔建置知識成分圖 (KC graph)

輸入 (references/):
  content_links.md   288 條學習內容 + 備註 / 學習表現 / 先備 / 連結 / 後續
  error_types.md     288 條學習內容 + 官方「錯誤類型」段落 (211 條有值)
  kc_types.csv       KLI 知識成分分型 (code, kc_type, kc_type_2nd, note)

輸出:
  references/kc_graph.json

用途:
  1. 出題時只載入「主碼 + 一階鄰居」子圖,取代整份 228KB 手冊全文
  2. validate_item.py 的超綱判定 (prereq/next closure)
  3. validate_item.py 的 KLI 歷程—知識對齊判定 (kc_type)
  4. 誘答依據追溯 (errors[].id)

用法:
  python3 build_kc_graph.py                 # 建圖並寫入 references/kc_graph.json
  python3 build_kc_graph.py --check         # 只做健檢,不寫檔
  python3 build_kc_graph.py --neighborhood N-7-9 --hops 1
                                            # 印出子圖 (出題時取用)
"""

import argparse
import json
import re
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
REF = SKILL_ROOT / "references"

# 代碼形如 N-7-9、G-11A-3、F-12甲-3:領域-年級(可帶 A/B/甲/乙 分軌)-序號
CODE_RE = re.compile(r"([NSGRAFD])-(\d{1,2}[AB甲乙]?)-(\d+)")
VALID_STRANDS = set("NSGRAFD")

KC_TYPES = ("fact", "procedure", "concept", "principle")


# ---------------------------------------------------------------- utilities
def parse_code_list(s: str):
    """「N-1-2、N-1-4、D-1-1。」 → ['N-1-2','N-1-4','D-1-1']（保序避免重複）"""
    out, seen = [], set()
    for m in CODE_RE.finditer(s or ""):
        c = m.group(0)
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out


def strand_of(code):
    return code.split("-")[0]


def grade_of(code):
    """'N-7-9'→7;'G-11A-3'→11（分軌後綴不影響年級序）。"""
    return int(re.match(r"\d+", code.split("-")[1]).group(0))


# ------------------------------------------------------- parse content_links
def parse_content_links(path: Path):
    """回傳 {code: {title, note, performance, prereq, links, next}}"""
    nodes = {}
    cur = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()

        # 條目標題:**N-7-9 比與比例式:...**
        if line.startswith("**") and line.endswith("**"):
            body = line[2:-2].strip()
            m = CODE_RE.match(body)
            if not m:
                continue
            code = m.group(0)
            cur = code
            nodes[code] = {
                "code": code,
                "strand": strand_of(code),
                "grade": grade_of(code),
                "title": body[len(code):].strip(),
                "note": "",
                "performance": [],
                "prereq": [],
                "links": [],
                "next": [],
            }
            continue

        if cur is None or not line.startswith("- "):
            continue

        field = line[2:]
        if field.startswith("備註："):
            nodes[cur]["note"] = field[3:].strip()
        elif field.startswith("學習表現："):
            nodes[cur]["performance"] = [
                t.strip() for t in re.split(r"[、,，]", field[5:].strip(" 。")) if t.strip()
            ]
        elif field.startswith("先備："):
            nodes[cur]["prereq"] = parse_code_list(field)
        elif field.startswith("連結："):
            nodes[cur]["links"] = parse_code_list(field)
        elif field.startswith("後續："):
            nodes[cur]["next"] = parse_code_list(field)
    return nodes


# --------------------------------------------------------- parse error_types
SUGGEST_RE = re.compile(r"^(●\s*)?建議[：:]")


def split_errors(cell: str, code: str):
    """
    官方「錯誤類型」段落 → 逐條錯誤 [{id, summary, detail}]

    段落慣例:頂層以「1. 」「2. 」編號;次層 (1)/(2);「建議：」為教學建議,
    不列為獨立錯誤,併入該條 detail。無編號者整段視為單一錯誤 E1。
    """
    cell = (cell or "").strip()
    if not cell:
        return []
    parts = [p.strip() for p in cell.split("<br>") if p.strip()]
    if not parts:
        return []

    items, cur = [], None
    for p in parts:
        if re.match(r"^\d+[.、]\s*", p):          # 頂層編號 → 新的一條
            if cur:
                items.append(cur)
            cur = [re.sub(r"^\d+[.、]\s*", "", p)]
        else:
            if cur is None:
                cur = [p]
            else:
                cur.append(p)
    if cur:
        items.append(cur)

    out = []
    for i, chunk in enumerate(items, 1):
        detail = "<br>".join(chunk)
        # summary:第一段、去掉建議句、截短
        head = chunk[0]
        head = SUGGEST_RE.sub("", head).strip()
        head = re.sub(r"\s+", " ", head)
        if len(head) > 60:
            head = head[:58] + "…"
        out.append({"id": f"{code}-E{i}", "summary": head, "detail": detail})
    return out


def parse_error_types(path: Path):
    """回傳 {code: [error, ...]}"""
    errs = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line.startswith("|") or line.startswith("|:") or line.startswith("| 年級"):
            continue
        cols = [c.strip() for c in line.strip("|").split("|")]
        if len(cols) < 3:
            continue
        m = CODE_RE.fullmatch(cols[1])
        if not m:
            continue
        code = cols[1]
        cell = cols[3] if len(cols) >= 4 else ""
        errs[code] = split_errors(cell, code)
    return errs


# ------------------------------------------------------------ parse kc_types
def parse_kc_types(path: Path):
    """kc_types.csv: code,kc_type,kc_type_2nd,note  (逗號分隔,note 可含全形逗號)"""
    if not path.exists():
        return {}
    out = {}
    for i, raw in enumerate(path.read_text(encoding="utf-8").splitlines()):
        line = raw.rstrip()
        if not line or line.startswith("#") or line.startswith("code,"):
            continue
        cols = line.split(",", 3)
        if len(cols) < 2:
            continue
        code = cols[0].strip()
        t1 = cols[1].strip()
        t2 = cols[2].strip() if len(cols) > 2 else ""
        note = cols[3].strip() if len(cols) > 3 else ""
        if t1 and t1 not in KC_TYPES:
            print(f"  ! kc_types.csv 第 {i+1} 行:未知型別 {t1}", file=sys.stderr)
            continue
        if t2 and t2 not in KC_TYPES:
            t2 = ""
        out[code] = {"kc_type": t1, "kc_type_2nd": t2, "kc_type_note": note}
    return out


# ------------------------------------------------------------------- 建圖
def build():
    nodes = parse_content_links(REF / "content_links.md")
    errs = parse_error_types(REF / "error_types.md")
    types = parse_kc_types(REF / "kc_types.csv")

    for code, n in nodes.items():
        n["errors"] = errs.get(code, [])
        t = types.get(code, {})
        n["kc_type"] = t.get("kc_type", "")
        n["kc_type_2nd"] = t.get("kc_type_2nd", "")
        n["kc_type_note"] = t.get("kc_type_note", "")

    # 反向邊補完:A 的「後續」含 B,則 B 的 prereq_implied 加入 A
    for code, n in nodes.items():
        n["prereq_implied"] = []
    for code, n in nodes.items():
        for nxt in n["next"]:
            if nxt in nodes and code not in nodes[nxt]["prereq"]:
                nodes[nxt]["prereq_implied"].append(code)
    # 連結欄視為無向邊
    for code, n in nodes.items():
        for lk in n["links"]:
            if lk in nodes and code not in nodes[lk]["links"]:
                nodes[lk]["links"].append(code)

    graph = {
        "meta": {
            "source": "十二年國教數學領綱(107.6) + 數學領域課程手冊(112.5)",
            "nodes": len(nodes),
            "with_errors": sum(1 for n in nodes.values() if n["errors"]),
            "with_kc_type": sum(1 for n in nodes.values() if n["kc_type"]),
            "kc_types": list(KC_TYPES),
            "built_by": "build_kc_graph.py",
        },
        "nodes": nodes,
    }
    return graph


# --------------------------------------------------------------- 子圖擷取
def neighborhood(graph, code, hops=1):
    """出題時取用:主碼 + n 階鄰居的精簡子圖。"""
    nodes = graph["nodes"]
    if code not in nodes:
        raise SystemExit(f"未知代碼:{code}")
    frontier, seen = {code}, {code}
    for _ in range(hops):
        nxt = set()
        for c in frontier:
            n = nodes[c]
            nxt |= set(n["prereq"]) | set(n["links"]) | set(n["next"])
        nxt -= seen
        seen |= nxt
        frontier = nxt
    sub = {}
    for c in sorted(seen):
        if c not in nodes:
            continue
        n = nodes[c]
        sub[c] = {
            "grade": n["grade"],
            "title": n["title"][:80],
            "kc_type": n["kc_type"],
            "kc_type_2nd": n["kc_type_2nd"],
            "prereq": n["prereq"],
            "links": n["links"],
            "next": n["next"],
            "errors": [{"id": e["id"], "summary": e["summary"]} for e in n["errors"]]
            if c == code
            else [],
        }
    return {"center": code, "hops": hops, "nodes": sub}


# ------------------------------------------------------------------- 健檢
def health_report(graph):
    nodes = graph["nodes"]
    lines = []
    lines.append(f"節點數:{len(nodes)}")
    lines.append(f"有錯誤類型:{graph['meta']['with_errors']}")
    lines.append(f"有 kc_type:{graph['meta']['with_kc_type']}")

    missing_type = [c for c, n in nodes.items() if not n["kc_type"]]
    if missing_type:
        lines.append(f"! 未分型 {len(missing_type)} 條:{'、'.join(sorted(missing_type)[:12])}…")

    dangling = set()
    for c, n in nodes.items():
        for rel in ("prereq", "links", "next"):
            for t in n[rel]:
                if t not in nodes:
                    dangling.add(f"{c}--{rel}-->{t}")
    if dangling:
        lines.append(f"! 指向不存在節點的邊 {len(dangling)} 條:{list(sorted(dangling))[:6]}")

    # 年級單調性:先備應 <= 自身年級,後續應 >= 自身年級
    bad = []
    for c, n in nodes.items():
        for p in n["prereq"]:
            if p in nodes and nodes[p]["grade"] > n["grade"]:
                bad.append(f"{c}(G{n['grade']}) 先備 {p}(G{nodes[p]['grade']})")
    if bad:
        lines.append(f"! 先備年級高於自身 {len(bad)} 例:{bad[:5]}")

    jh = [c for c, n in nodes.items() if 7 <= n["grade"] <= 9]
    lines.append(f"國中段(7–9)節點:{len(jh)}")
    for t in KC_TYPES:
        k = sum(1 for c in jh if nodes[c]["kc_type"] == t)
        lines.append(f"  {t:<10} {k}")
    deg = sum(len(nodes[c]["prereq"]) + len(nodes[c]["links"]) + len(nodes[c]["next"]) for c in jh)
    lines.append(f"國中段平均度數:{deg / max(len(jh),1):.1f}")
    jh_err = sum(1 for c in jh if nodes[c]["errors"])
    lines.append(f"國中段有錯誤類型:{jh_err}/{len(jh)}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只健檢不寫檔")
    ap.add_argument("--neighborhood", metavar="CODE", help="印出該代碼的子圖 JSON")
    ap.add_argument("--hops", type=int, default=1)
    args = ap.parse_args()

    graph = build()

    if args.neighborhood:
        print(json.dumps(neighborhood(graph, args.neighborhood, args.hops),
                         ensure_ascii=False, indent=2))
        return

    print(health_report(graph))
    if args.check:
        return

    out = REF / "kc_graph.json"
    out.write_text(json.dumps(graph, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ 已寫入 {out}  ({out.stat().st_size/1024:.0f} KB)")


if __name__ == "__main__":
    main()
