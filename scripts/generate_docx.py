#!/usr/bin/env python3
"""
generate_docx.py — Convert PISA math literacy markdown to a styled Word document
with NATIVE Office math (OMML), not raw LaTeX text.

Usage:
    python generate_docx.py --input <path.md> --output <path.docx> --title "[題目主題]"

Designed for the pisa-math-gen skill. Reads markdown produced by Claude and emits
a teacher-friendly .docx with proper Chinese typography, headings, rubric formatting,
AND native Word math equations rendered from inline ($...$) and display ($$...$$) LaTeX.

Requires:
    - python-docx
    - lxml
    - pandoc (system binary; used for LaTeX → OMML conversion)
"""

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from copy import deepcopy
from pathlib import Path

try:
    from docx import Document
    from docx.shared import Pt, RGBColor, Cm, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    from lxml import etree
except ImportError as e:
    print(
        f"ERROR: missing dependency ({e}). "
        "Run: pip install python-docx lxml --break-system-packages",
        file=sys.stderr,
    )
    sys.exit(1)

# Geometry rendering (optional — fail gracefully if matplotlib missing)
try:
    sys.path.insert(0, str(Path(__file__).parent))
    from geometry import find_geometry_blocks, parse_geometry_block, render_png
    GEOMETRY_AVAILABLE = True
except Exception as e:
    GEOMETRY_AVAILABLE = False
    print(
        f"WARNING: geometry module unavailable ({e}). "
        "Geometry blocks will be rendered as code text.",
        file=sys.stderr,
    )


# ----- Styling constants -----
CHINESE_FONT = "Microsoft JhengHei"
LATIN_FONT = "Calibri"
TITLE_COLOR = RGBColor(0x0F, 0x4C, 0x81)
ACCENT_COLOR = RGBColor(0xE3, 0x6A, 0x10)
SUB_HEADING_COLOR = RGBColor(0x33, 0x33, 0x33)

OMML_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"


# ============================================================
# LaTeX → OMML conversion (via Pandoc)
# ============================================================

_omml_cache = {}


def _ensure_pandoc():
    if shutil.which("pandoc") is None:
        raise RuntimeError(
            "pandoc not found on PATH. Install with `apt install pandoc` or equivalent."
        )


def latex_to_omml(latex_src, display=False):
    """Convert a LaTeX math fragment to an OMML lxml element."""
    cache_key = (latex_src, display)
    if cache_key in _omml_cache:
        return deepcopy(_omml_cache[cache_key])

    _ensure_pandoc()

    md_input = f"$${latex_src}$$\n" if display else f"${latex_src}$\n"

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        in_md = tmp_path / "in.md"
        out_dx = tmp_path / "out.docx"
        in_md.write_text(md_input, encoding="utf-8")
        try:
            subprocess.run(
                ["pandoc", str(in_md), "-o", str(out_dx)],
                check=True,
                capture_output=True,
                timeout=10,
            )
        except subprocess.CalledProcessError as e:
            raise RuntimeError(
                f"pandoc failed: {e.stderr.decode('utf-8', errors='ignore')}"
            )

        with zipfile.ZipFile(out_dx) as z:
            doc_xml = z.read("word/document.xml")

    root = etree.fromstring(doc_xml)
    if display:
        node = next(root.iter(f"{{{OMML_NS}}}oMathPara"), None)
        if node is None:
            node = next(root.iter(f"{{{OMML_NS}}}oMath"), None)
    else:
        node = next(root.iter(f"{{{OMML_NS}}}oMath"), None)

    if node is None:
        raise RuntimeError(f"No OMML element found for: {latex_src!r}")

    _omml_cache[cache_key] = node
    return deepcopy(node)


# ============================================================
# Inline tokenization
# ============================================================

# Order matters: $$...$$ before $...$
INLINE_PATTERN = re.compile(
    r"(\$\$[^$]+\$\$)|(\$[^$\n]+\$)|(`[^`]+`)|(\*\*[^*]+\*\*)"
)


def tokenize_inline(text):
    tokens = []
    pos = 0
    for m in INLINE_PATTERN.finditer(text):
        if m.start() > pos:
            tokens.append(("text", text[pos:m.start()]))
        token = m.group(0)
        if token.startswith("$$"):
            tokens.append(("math_display", token[2:-2].strip()))
        elif token.startswith("$"):
            tokens.append(("math_inline", token[1:-1].strip()))
        elif token.startswith("`"):
            tokens.append(("code", token[1:-1]))
        elif token.startswith("**"):
            tokens.append(("bold", token[2:-2]))
        pos = m.end()
    if pos < len(text):
        tokens.append(("text", text[pos:]))
    return tokens


# ============================================================
# Run / paragraph helpers
# ============================================================

def set_run_fonts(run, size_pt=12, bold=False, color=None):
    run.font.name = LATIN_FONT
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:eastAsia"), CHINESE_FONT)
    rFonts.set(qn("w:ascii"), LATIN_FONT)
    rFonts.set(qn("w:hAnsi"), LATIN_FONT)
    run.font.size = Pt(size_pt)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = color


def add_styled_paragraph(doc, text, *, size=12, bold=False, color=None,
                         align=None, space_after=4):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    run = p.add_run(text)
    set_run_fonts(run, size_pt=size, bold=bold, color=color)
    return p


def append_omml(paragraph, omml_element):
    """Append an OMML element to a paragraph's underlying XML."""
    paragraph._p.append(omml_element)


def emit_token(p, kind, content, *, size, base_color=None):
    """Emit a single tokenized chunk into paragraph p."""
    if kind == "text":
        if not content:
            return
        run = p.add_run(content)
        set_run_fonts(run, size_pt=size, bold=False, color=base_color)
    elif kind == "bold":
        if not content:
            return
        # Bold content may itself contain $math$; recursively tokenize.
        # Anything that's not math becomes a bold run; math becomes OMML
        # (which doesn't carry the bold flag, but still renders as math —
        # this is the desired behavior, since OMML has its own styling).
        sub_tokens = tokenize_inline(content)
        if len(sub_tokens) == 1 and sub_tokens[0][0] == "text":
            # No nested math/code — just a bold text run
            run = p.add_run(content)
            set_run_fonts(run, size_pt=size, bold=True, color=base_color)
        else:
            for sub_kind, sub_content in sub_tokens:
                if sub_kind == "text":
                    if not sub_content:
                        continue
                    run = p.add_run(sub_content)
                    set_run_fonts(run, size_pt=size, bold=True, color=base_color)
                elif sub_kind == "math_inline":
                    try:
                        append_omml(p, latex_to_omml(sub_content, display=False))
                    except Exception as exc:
                        run = p.add_run(f"${sub_content}$")
                        set_run_fonts(run, size_pt=size, bold=True)
                        run.font.name = "Cambria Math"
                        print(f"  ⚠ math fallback for {sub_content!r}: {exc}", file=sys.stderr)
                elif sub_kind == "math_display":
                    try:
                        append_omml(p, latex_to_omml(sub_content, display=True))
                    except Exception as exc:
                        run = p.add_run(f"$${sub_content}$$")
                        set_run_fonts(run, size_pt=size, bold=True)
                        run.font.name = "Cambria Math"
                elif sub_kind == "code":
                    run = p.add_run(sub_content)
                    set_run_fonts(run, size_pt=size, bold=True)
                    run.font.name = "Consolas"
    elif kind == "code":
        run = p.add_run(content)
        set_run_fonts(run, size_pt=size, bold=False)
        run.font.name = "Consolas"
    elif kind == "math_inline":
        try:
            append_omml(p, latex_to_omml(content, display=False))
        except Exception as exc:
            run = p.add_run(f"${content}$")
            set_run_fonts(run, size_pt=size)
            run.font.name = "Cambria Math"
            print(f"  ⚠ math fallback for {content!r}: {exc}", file=sys.stderr)
    elif kind == "math_display":
        try:
            append_omml(p, latex_to_omml(content, display=True))
        except Exception as exc:
            run = p.add_run(f"$${content}$$")
            set_run_fonts(run, size_pt=size)
            run.font.name = "Cambria Math"
            print(f"  ⚠ display-math fallback for {content!r}: {exc}", file=sys.stderr)


def add_paragraph_with_inline(doc, text, *, size=11, base_color=None, indent_pt=0):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(3)
    if indent_pt:
        p.paragraph_format.left_indent = Pt(indent_pt)
    for kind, content in tokenize_inline(text):
        emit_token(p, kind, content, size=size, base_color=base_color)
    return p


def add_horizontal_rule(doc):
    p = doc.add_paragraph()
    p_pr = p._p.get_or_add_pPr()
    p_bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "CCCCCC")
    p_bdr.append(bottom)
    p_pr.append(p_bdr)


# ============================================================
# Line classifiers
# ============================================================

def is_question_heading(line):
    return bool(re.match(r"^第[一二三四五六七八九十]+題", line.strip()))


def is_rubric_line(line):
    s = line.strip()
    if not s.startswith(("-", "*")):
        return False
    return any(k in s for k in ["滿分", "部分給分", "不給分"])


def is_section_header(line):
    s = line.strip()
    return s.startswith("【") and s.endswith("】")


# ============================================================
# Table detection and rendering
# ============================================================

def is_table_row(line):
    """A markdown table row starts and ends with a pipe (after stripping)."""
    s = line.strip()
    return s.startswith("|") and s.endswith("|") and s.count("|") >= 2


def is_table_separator(line):
    """The header separator row: | --- | --- | (cells contain only -, :, spaces)."""
    s = line.strip()
    if not is_table_row(s):
        return False
    cells = [c.strip() for c in s.strip("|").split("|")]
    if not cells:
        return False
    for c in cells:
        if not c:
            return False
        # Allowed characters: hyphen, colon, spaces (alignment markers)
        if not all(ch in "-: " for ch in c):
            return False
        if "-" not in c:
            return False
    return True


def parse_table_row(line):
    """Split '| a | b | c |' into ['a', 'b', 'c']."""
    s = line.strip()
    # Strip outer pipes, then split. Doesn't handle escaped pipes (rare in our use).
    inner = s[1:-1] if s.startswith("|") and s.endswith("|") else s
    return [cell.strip() for cell in inner.split("|")]


def detect_table_block(lines, start_idx):
    """Return (header_cells, body_rows, end_idx_exclusive) if lines[start_idx]
    starts a table; else None.

    A markdown table is:
        line N    : | header1 | header2 |
        line N+1  : | --- | --- |
        line N+2+ : | r1c1 | r1c2 |
        ...
    Continues while subsequent lines are table rows.
    """
    if start_idx + 1 >= len(lines):
        return None
    head = lines[start_idx]
    sep = lines[start_idx + 1]
    if not is_table_row(head) or not is_table_separator(sep):
        return None

    header_cells = parse_table_row(head)
    body_rows = []
    i = start_idx + 2
    while i < len(lines) and is_table_row(lines[i]):
        body_rows.append(parse_table_row(lines[i]))
        i += 1
    return header_cells, body_rows, i


def add_markdown_table(doc, header_cells, body_rows):
    """Render a markdown table as a native Word table with light styling."""
    n_cols = len(header_cells)
    # Normalize: pad short rows, truncate long rows, so column count matches header
    body_rows = [
        (row + [""] * n_cols)[:n_cols] for row in body_rows
    ]

    table = doc.add_table(rows=1 + len(body_rows), cols=n_cols)
    table.autofit = True

    # Header row
    hdr_row = table.rows[0]
    for j, cell_text in enumerate(header_cells):
        cell = hdr_row.cells[j]
        # Light blue header background
        _set_cell_shading(cell, "DCE6F1")
        para = cell.paragraphs[0]
        para.paragraph_format.space_after = Pt(0)
        # Header may itself contain inline markup (rare, but handle it)
        for kind, content in tokenize_inline(cell_text):
            emit_token(para, kind, content, size=10.5)
            # Force bold on text/bold tokens by retroactively setting
        # Simpler: force all runs in this paragraph to bold
        for run in para.runs:
            run.bold = True

    # Body rows
    for i, row in enumerate(body_rows):
        word_row = table.rows[i + 1]
        for j, cell_text in enumerate(row):
            cell = word_row.cells[j]
            para = cell.paragraphs[0]
            para.paragraph_format.space_after = Pt(0)
            for kind, content in tokenize_inline(cell_text):
                emit_token(para, kind, content, size=10.5)

    # Apply light borders to all cells
    _apply_table_borders(table)


def _set_cell_shading(cell, hex_color):
    """Set background shading on a single table cell."""
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def _apply_table_borders(table):
    """Apply thin grey borders to all sides of all cells."""
    tbl = table._tbl
    tbl_pr = tbl.find(qn("w:tblPr"))
    if tbl_pr is None:
        tbl_pr = OxmlElement("w:tblPr")
        tbl.insert(0, tbl_pr)
    tbl_borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        b = OxmlElement(f"w:{side}")
        b.set(qn("w:val"), "single")
        b.set(qn("w:sz"), "4")  # 0.5 pt
        b.set(qn("w:space"), "0")
        b.set(qn("w:color"), "BFBFBF")
        tbl_borders.append(b)
    tbl_pr.append(tbl_borders)


# ============================================================
# Markdown walker
# ============================================================

def render_markdown_to_docx(md_text, doc, title, base_dir=None):
    add_styled_paragraph(
        doc,
        f"PISA 數學素養題:{title}",
        size=18,
        bold=True,
        color=TITLE_COLOR,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_after=12,
    )
    add_horizontal_rule(doc)

    lines = [raw.rstrip() for raw in md_text.splitlines()]
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("=== PISA") or stripped.startswith("# PISA"):
            i += 1
            continue

        if (stripped.startswith("[基本資訊]")
                or stripped.startswith("[情境選擇]")
                or stripped.startswith("[命題風格]")):
            add_paragraph_with_inline(doc, stripped, size=10, base_color=SUB_HEADING_COLOR)
            i += 1
            continue

        if not stripped:
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
            i += 1
            continue

        # Markdown table detection — must come before bullet/heading checks
        # because table separator | --- | could be misread as horizontal rule.
        table_block = detect_table_block(lines, i)
        if table_block is not None:
            header, body, end_idx = table_block
            add_markdown_table(doc, header, body)
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
            i = end_idx
            continue

        # Image embed — Markdown 圖片語法 ![alt](path.png)
        _img_m = re.match(r'^!\[[^\]]*\]\(([^)]+)\)\s*$', stripped)
        if _img_m:
            import os as _os
            img_path = _img_m.group(1).strip()
            if not _os.path.isabs(img_path) and base_dir:
                img_path = _os.path.join(str(base_dir), img_path)
            try:
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(6)
                p.paragraph_format.space_after = Pt(6)
                run = p.add_run()
                run.add_picture(img_path, width=Inches(5.5))
            except Exception as exc:
                print(f"WARNING: image embed failed ({img_path}): {exc}", file=sys.stderr)
                add_styled_paragraph(doc, f"[圖片無法嵌入:{img_path}]",
                                     size=10, color=ACCENT_COLOR)
            i += 1
            continue

        # Geometry block detection — ```geometry ... ```
        if stripped == "```geometry" or stripped.startswith("```geometry"):
            # Find the closing ```
            end_i = i + 1
            dsl_lines = []
            while end_i < len(lines) and lines[end_i].strip() != "```":
                dsl_lines.append(lines[end_i])
                end_i += 1
            dsl_text = "\n".join(dsl_lines)

            if GEOMETRY_AVAILABLE:
                try:
                    # Render to a temp PNG and embed
                    import tempfile, os
                    tmp_png = tempfile.NamedTemporaryFile(
                        suffix=".png", delete=False, dir=tempfile.gettempdir()
                    )
                    tmp_png.close()
                    commands = parse_geometry_block(dsl_text)
                    render_png(commands, tmp_png.name)

                    # Center-aligned paragraph holding the image
                    p = doc.add_paragraph()
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p.paragraph_format.space_before = Pt(6)
                    p.paragraph_format.space_after = Pt(6)
                    run = p.add_run()
                    run.add_picture(tmp_png.name, width=Inches(3.5))
                    os.unlink(tmp_png.name)
                except Exception as exc:
                    print(f"WARNING: geometry render failed: {exc}", file=sys.stderr)
                    # Fall back to showing DSL as code
                    add_styled_paragraph(
                        doc, "[幾何圖渲染失敗,以下為原始描述]",
                        size=10, color=ACCENT_COLOR
                    )
                    for dsl_line in dsl_lines:
                        p = doc.add_paragraph(dsl_line)
                        for run in p.runs:
                            run.font.name = "Consolas"
                            run.font.size = Pt(9)
            else:
                # geometry module unavailable
                add_styled_paragraph(
                    doc, "[幾何圖功能未啟用]", size=10, color=ACCENT_COLOR
                )

            i = end_i + 1  # skip past closing ```
            continue

        m_hdr = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if m_hdr:
            level = len(m_hdr.group(1))
            text = m_hdr.group(2).strip()
            if level == 1:
                add_styled_paragraph(doc, text, size=18, bold=True, color=TITLE_COLOR, space_after=8)
            elif level == 2:
                add_styled_paragraph(doc, text, size=15, bold=True, color=TITLE_COLOR, space_after=6)
            else:
                add_styled_paragraph(doc, text, size=13, bold=True, color=ACCENT_COLOR, space_after=4)
            i += 1
            continue

        if is_question_heading(stripped):
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
            add_styled_paragraph(doc, stripped, size=14, bold=True, color=ACCENT_COLOR, space_after=4)
            i += 1
            continue

        if is_section_header(stripped):
            add_styled_paragraph(doc, stripped, size=13, bold=True, color=TITLE_COLOR, space_after=4)
            i += 1
            continue

        if stripped in ("---", "***"):
            add_horizontal_rule(doc)
            i += 1
            continue

        if is_rubric_line(stripped):
            text = re.sub(r"^[-*]\s+", "", stripped)
            add_paragraph_with_inline(doc, "• " + text, size=10.5, indent_pt=14)
            i += 1
            continue

        # 錯誤路徑卡:「路徑1 · …」/「(B) … ←」是卡頭,底下的 想法/觸發/算式/結論/提示
        # 是它的子項目。Markdown 用兩格空白表達層級,但 stripped 已經把縮排吃掉了,
        # 所以在這裡依欄位名重新給出縮排——卡頭一層、子項目兩層,老師一眼看得出
        # 哪幾行屬於同一條路徑。
        # 卡頭必須帶「← 錯誤碼」或是「路徑N ·」,才不會把題目的選項列 (A)(B)(C)
        # 誤認成誘答卡而縮排、縮字級。
        m_card = re.match(r"^路徑\s*\d+\s*[·・]", stripped) or (
            re.match(r"^[(（][A-Z][)）]", stripped) and "←" in stripped)
        if m_card:
            add_paragraph_with_inline(doc, stripped, size=10.5, indent_pt=14)
            i += 1
            continue

        m_field = re.match(r"^(想法|觸發|算式|結論|提示)\s*[:：]", stripped)
        if m_field:
            add_paragraph_with_inline(doc, stripped, size=10.5, indent_pt=32)
            i += 1
            continue

        if stripped.startswith(("-", "*")):
            text = re.sub(r"^[-*]\s+", "", stripped)
            add_paragraph_with_inline(doc, "• " + text, size=11, indent_pt=14)
            i += 1
            continue

        if re.match(r"^\d+\.\s+", stripped):
            add_paragraph_with_inline(doc, stripped, size=11, indent_pt=14)
            i += 1
            continue

        # Lead-in lines: 問題: / 參考答案: / 評分規準: / etc.
        m_lead = re.match(r"^(問題|參考答案|評分規準|關鍵思考|解題目標)[:：](.*)$", stripped)
        if m_lead:
            prefix, rest = m_lead.group(1), m_lead.group(2).strip()
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(3)
            run1 = p.add_run(f"【{prefix}】 ")
            set_run_fonts(run1, size_pt=11.5, bold=True, color=ACCENT_COLOR)
            for kind, content in tokenize_inline(rest):
                emit_token(p, kind, content, size=11.5)
            i += 1
            continue

        add_paragraph_with_inline(doc, stripped, size=11)
        i += 1


def configure_document(doc):
    section = doc.sections[0]
    section.top_margin = Cm(2)
    section.bottom_margin = Cm(2)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.2)

    style = doc.styles["Normal"]
    style.font.name = LATIN_FONT
    style.font.size = Pt(11)
    style_elem = style.element
    rpr = style_elem.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr")
        style_elem.insert(0, rpr)
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), CHINESE_FONT)
    rfonts.set(qn("w:ascii"), LATIN_FONT)
    rfonts.set(qn("w:hAnsi"), LATIN_FONT)


def main():
    parser = argparse.ArgumentParser(
        description="Convert PISA math markdown to .docx with native Word math (OMML)"
    )
    parser.add_argument("--input", required=True, help="Path to input markdown file")
    parser.add_argument("--output", required=True, help="Path to output .docx file")
    parser.add_argument("--title", default="未命名題組", help="Document title shown at top")
    args = parser.parse_args()

    in_path = Path(args.input)
    out_path = Path(args.output)

    if not in_path.exists():
        print(f"ERROR: input file not found: {in_path}", file=sys.stderr)
        sys.exit(1)

    md_text = in_path.read_text(encoding="utf-8")

    doc = Document()
    configure_document(doc)
    render_markdown_to_docx(md_text, doc, args.title, base_dir=in_path.parent)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    print(f"OK: wrote {out_path} ({out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
