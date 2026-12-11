#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
update_coverage.py — 接點 F:KC × 歷程 覆蓋矩陣

recent_settings / recent_types 管的是「不要重複」;覆蓋矩陣管的是「還缺什麼」。
把已產出的題組累積成 references/coverage.md,批次出題(--batch)時據以優先挑選
「從未被詮釋/評估層次考過」的知識成分,讓題庫長出結構而不只是不重複。

用法:
    # 一組題通過驗證、交付之後記錄下來(可一次給多個檔)
    python3 scripts/update_coverage.py --record out/題組A.md out/題組B.md

    # 查缺口:國中段哪些 KC 從沒被詮釋或評估考過(批次規劃時用)
    python3 scripts/update_coverage.py --gaps --grades 7,8,9
    python3 scripts/update_coverage.py --gaps --grades 7,8,9 --strand D --limit 20

    # 看目前覆蓋摘要
    python3 scripts/update_coverage.py --summary
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kc_tools as KC  # noqa: E402

SKILL_ROOT = Path(__file__).resolve().parent.parent
COVERAGE = SKILL_ROOT / "references" / "coverage.md"

PROCESSES = ["形成", "運用", "詮釋", "評估"]
HEADER = [
    "# KC × 歷程 覆蓋矩陣(自動累積,勿手改資料列)",
    "#",
    "# 每列:代碼 | 形成 | 運用 | 詮釋 | 評估 | 合計",
    "# 計數來源 = 各題 [知識成分] 行的**主 KC**(路徑第一個代碼)。",
    "# 由 scripts/update_coverage.py --record 更新;--gaps 查缺口。",
    "",
    "## COVERAGE",
]


def read_matrix():
    counts = {}
    if not COVERAGE.exists():
        return counts
    in_block = False
    for raw in COVERAGE.read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if s.startswith("## COVERAGE"):
            in_block = True
            continue
        if not in_block or not s or s.startswith("#") or s.startswith("|:"):
            continue
        cols = [c.strip() for c in s.strip("|").split("|")]
        if len(cols) < 5 or not KC.CODE_RE.fullmatch(cols[0]):
            continue
        try:
            counts[cols[0]] = {p: int(cols[j + 1]) for j, p in enumerate(PROCESSES)}
        except ValueError:
            continue
    return counts


def write_matrix(counts):
    rows = ["| 代碼 | 形成 | 運用 | 詮釋 | 評估 | 合計 |",
            "|:---|---:|---:|---:|---:|---:|"]

    def key(c):
        n = KC.node(c)
        g = n["grade"] if n else 99
        return (g, c.split("-")[0], int(c.rsplit("-", 1)[1]))

    for c in sorted(counts, key=key):
        r = counts[c]
        tot = sum(r[p] for p in PROCESSES)
        rows.append("| {} | {} | {} | {} | {} | {} |".format(
            c, *[r[p] for p in PROCESSES], tot))
    COVERAGE.write_text("\n".join(HEADER + rows) + "\n", encoding="utf-8")


def parse_item(path: Path):
    """從一份題組 markdown 取出 [(歷程, 主KC), ...]。"""
    md = path.read_text(encoding="utf-8")
    out = []
    heads = ["第一題", "第二題", "第三題", "第四題"]
    for i, h in enumerate(heads):
        m = re.search(re.escape(h) + r"[：:](.*?)(?=" +
                      (re.escape(heads[i + 1]) if i + 1 < len(heads) else r"\Z") +
                      r")", md, re.S)
        if not m:
            continue
        block = m.group(1)
        pm = re.search(r"^\s*\[知識成分\](.*)$", block, re.M)
        if not pm:
            continue
        path_items = KC.parse_kc_path(pm.group(1))
        if path_items:
            out.append((PROCESSES[i], path_items[0]["code"]))
    return out


def cmd_record(files):
    counts = read_matrix()
    added = 0
    for f in files:
        p = Path(f)
        if not p.exists():
            print(f"  ! 找不到 {p}", file=sys.stderr)
            continue
        pairs = parse_item(p)
        if not pairs:
            print(f"  ! {p.name} 未解析到 [知識成分] 行,略過", file=sys.stderr)
            continue
        for proc, code in pairs:
            row = counts.setdefault(code, {p_: 0 for p_ in PROCESSES})
            row[proc] += 1
            added += 1
        print(f"  ✓ {p.name}:" + "、".join(f"{a}={b}" for a, b in pairs))
    write_matrix(counts)
    print(f"coverage.md 更新:新增 {added} 筆計數,目前涵蓋 {len(counts)} 個 KC")


def cmd_gaps(grades, strand, limit, process_filter):
    g = KC.load_graph()
    if not g:
        sys.exit("找不到 kc_graph.json,請先執行 build_kc_graph.py")
    counts = read_matrix()
    rows = []
    for code, n in g["nodes"].items():
        if grades and n["grade"] not in grades:
            continue
        if strand and n["strand"] != strand:
            continue
        c = counts.get(code, {p: 0 for p in PROCESSES})
        deep = c["詮釋"] + c["評估"]
        if process_filter == "deep" and deep > 0:
            continue
        if process_filter == "any" and sum(c.values()) > 0:
            continue
        rows.append((deep, sum(c.values()), code, n))
    rows.sort(key=lambda r: (r[0], r[1], r[3]["grade"], r[2]))
    label = "從未被詮釋/評估考過" if process_filter == "deep" else "完全沒出過"
    print(f"# 覆蓋缺口({label}) — 共 {len(rows)} 個 KC\n")
    print("| 代碼 | 年級 | kc_type | 條目 |")
    print("|:---|---:|:---|:---|")
    for deep, tot, code, n in rows[:limit]:
        # KLI:concept/principle 型最適合承載詮釋/評估核心,排在前面提示
        star = "★" if n["kc_type"] in ("concept", "principle") else " "
        print(f"| {star}{code} | {n['grade']} | {n['kc_type']} | {n['title'][:42]} |")
    if len(rows) > limit:
        print(f"\n(另有 {len(rows)-limit} 筆未列出,用 --limit 調整)")
    print("\n★ = KLI 分型為 concept/principle,最適合當詮釋/評估的核心 KC")


def cmd_summary(grades):
    counts = read_matrix()
    g = KC.load_graph()
    total = len([c for c, n in (g or {"nodes": {}})["nodes"].items()
                 if not grades or n["grade"] in grades])
    touched = [c for c in counts if not grades or (KC.node(c) and KC.node(c)["grade"] in grades)]
    deep = [c for c in touched if counts[c]["詮釋"] + counts[c]["評估"] > 0]
    print(f"範圍內 KC 總數:{total}")
    print(f"出過題的 KC  :{len(touched)}  ({len(touched)/max(total,1)*100:.0f}%)")
    print(f"考過詮釋/評估:{len(deep)}  ({len(deep)/max(total,1)*100:.0f}%)")
    per = {p: sum(counts[c][p] for c in touched) for p in PROCESSES}
    print("各歷程題數  :" + "、".join(f"{p} {per[p]}" for p in PROCESSES))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", nargs="+", metavar="ITEM.md")
    ap.add_argument("--gaps", action="store_true")
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--grades", default="7,8,9")
    ap.add_argument("--strand", default="")
    ap.add_argument("--limit", type=int, default=30)
    ap.add_argument("--scope", choices=["deep", "any"], default="deep",
                    help="deep=沒被詮釋/評估考過(預設);any=完全沒出過")
    a = ap.parse_args()

    grades = {int(x) for x in a.grades.split(",") if x.strip().isdigit()} if a.grades else set()

    if a.record:
        cmd_record(a.record)
    elif a.gaps:
        cmd_gaps(grades, a.strand.strip().upper(), a.limit, a.scope)
    elif a.summary:
        cmd_summary(grades)
    else:
        ap.error("請擇一:--record / --gaps / --summary")


if __name__ == "__main__":
    main()
