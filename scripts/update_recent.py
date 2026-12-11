#!/usr/bin/env python3
"""Append newly-used scenario names to references/recent_settings.md and keep
only the most recent N (default 250). Newest at the bottom; re-adding an existing
scenario refreshes its recency (moves it to the end).

Call this AFTER an item set passes validation and is delivered, e.g.:
    python scripts/update_recent.py --add "劇場座位" "蠟燭工作室"
    python scripts/update_recent.py --add "劇場座位" --cap 250
"""
import argparse
from pathlib import Path

MARKER = "## RECENT"


def _split(path: Path):
    """Return (header_lines, term_lines) where term_lines are the entries under
    the RECENT marker (comments/blank lines kept out of the rolling set)."""
    if not path.exists():
        return [], []
    lines = path.read_text(encoding="utf-8").splitlines()
    header, terms, in_terms = [], [], False
    for ln in lines:
        if ln.strip().startswith(MARKER):
            in_terms = True
            header.append(ln)
            continue
        if not in_terms:
            header.append(ln)
            continue
        s = ln.strip()
        if not s or s.startswith("#"):
            continue  # drop blanks/comments inside the block on rewrite
        terms.append(s)
    return header, terms


def _roll(path: Path, additions, cap, default_header, key=None):
    """key(entry) -> dedupe key; default = whole entry. For two-column
    "情境名|迷思" entries pass key=col1 so re-using a setting refreshes it."""
    key = key or (lambda s: s)
    header, terms = _split(path)
    if not header:  # file missing → create a minimal one
        header = default_header
    for name in additions:
        name = name.strip()
        if not name:
            continue
        k = key(name)
        terms = [t for t in terms if key(t) != k]  # refresh recency by key
        terms.append(name)
    if cap > 0 and len(terms) > cap:
        terms = terms[-cap:]  # keep most-recent cap
    out = "\n".join(header).rstrip() + "\n" + "\n".join(terms) + "\n"
    path.write_text(out, encoding="utf-8")
    return len(terms)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--add", nargs="+", default=[],
                    help="one or more scenario names just used")
    ap.add_argument("--types", default="",
                    help="comma-separated type codes just used, e.g. 'F2,I3,E2'")
    ap.add_argument("--cap", type=int, default=250,
                    help="max number of recent scenarios to keep (default 250)")
    ap.add_argument("--types-cap", type=int, default=6,
                    help="max number of recent type codes to keep (default 6)")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent),
                    help="skill root (default: parent of scripts/)")
    args = ap.parse_args()

    if not args.add and not args.types:
        ap.error("give at least one of --add / --types")

    refs = Path(args.root) / "references"
    if args.add:
        n = _roll(refs / "recent_settings.md", args.add, args.cap,
                  ["# 近期已用情境(自動滾動;每筆「情境名|迷思」兩欄)", "", MARKER],
                  key=lambda s: s.split("|", 1)[0].strip())
        print(f"recent_settings.md 更新:新增 {len(args.add)} 筆,目前共 {n} 筆(上限 {args.cap})")
    if args.types:
        codes = [c.strip().upper() for c in args.types.split(",") if c.strip()]
        n = _roll(refs / "recent_types.md", codes, args.types_cap,
                  ["# 近期已用題型代碼(自動滾動;Q1=F、Q3=I、Q4=E)", "", MARKER])
        print(f"recent_types.md 更新:新增 {len(codes)} 個代碼,目前共 {n} 個(上限 {args.types_cap})")


if __name__ == "__main__":
    main()
