#!/usr/bin/env python3
"""
make_layout.py — 半結構版面出圖工具(給素養題的「規則化格子」用)

吃一份 JSON 版面規格,吐一張 PNG。涵蓋四型:
  calendar    月曆(可整張、可留白讓學生補完;可標節日/圈日期)
  grid        直角坐標格(可放點/線段;可留白讓學生自己描點)
  numberline  數線(可標點、開/閉端點、區間 → 適合不等式)
  table       列聯表 / 雙向表(可加總計列欄;可挖空讓學生填)

共同設計:
  - 接口和 make_chart.py 一致:--spec <json> --output <png> [--quiet]
  - 中文字型沿用 make_chart.py 的策略(系統找不到就抓 Noto Sans CJK TC 並快取)
  - 每型都吃 "blank" / 留白參數,直接支援 F7「請畫出/補完」建構型形成題

用法:
  python make_layout.py --spec layout.json --output out.png

月曆範例(母親節):
  {"type":"calendar","year":2026,"month":5,"title":"2026 年 5 月",
   "highlight":[10],"marks":{"10":"母親節"},"week_start":"sun"}

座標格範例:
  {"type":"grid","xrange":[-5,5],"yrange":[-5,5],"step":1,
   "points":[{"x":2,"y":3,"label":"A"},{"x":-1,"y":-2,"label":"B"}],
   "segments":[{"from":[2,3],"to":[-1,-2]}]}

數線範例(不等式 1 ≤ x < 4):
  {"type":"numberline","min":-2,"max":6,"step":1,
   "intervals":[{"from":1,"to":4,"closed":[true,false]}]}

列聯表範例:
  {"type":"table","col_header":"性別","row_header":"選擇",
   "columns":["男","女"],"rows":["贊成","反對"],
   "data":[[20,15],[10,25]],"totals":true}
"""
import argparse, calendar, json, os, sys, glob, urllib.request

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Circle, Rectangle, FancyArrowPatch

# ---------------------------------------------------------------------------
# 繁中字型:沿用 make_chart.py 的策略
# ---------------------------------------------------------------------------
FONT_URL = ("https://raw.githubusercontent.com/googlefonts/noto-cjk/main/"
            "Sans/OTF/TraditionalChinese/NotoSansCJKtc-Regular.otf")
CACHE_DIR = os.path.expanduser("~/.cache/pisa_fonts")
CACHE_PATH = os.path.join(CACHE_DIR, "NotoSansCJKtc-Regular.otf")


def _find_system_cjk():
    pats = ["/usr/share/fonts/**/*.otf", "/usr/share/fonts/**/*.ttf",
            "/usr/share/fonts/**/*.ttc", os.path.expanduser("~/.fonts/**/*")]
    keys = ("notosanscjk", "notoserifcjk", "notosanstc", "wqy", "wenquanyi",
            "cwtex", "uming", "ukai", "droidsansfallback", "sourcehan", "genyo")
    for p in pats:
        for f in glob.glob(p, recursive=True):
            if any(k in os.path.basename(f).lower() for k in keys):
                return f
    return None


def ensure_cjk_font(quiet=False):
    path = _find_system_cjk()
    if not path and os.path.exists(CACHE_PATH):
        path = CACHE_PATH
    if not path:
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            if not quiet:
                print("下載繁中字型(Noto Sans CJK TC,約 16MB,只需一次)…", file=sys.stderr)
            urllib.request.urlretrieve(FONT_URL, CACHE_PATH)
            path = CACHE_PATH
        except Exception as e:
            if not quiet:
                print(f"[warn] 取得中文字型失敗({e});圖上中文可能變方框。", file=sys.stderr)
            return None
    try:
        font_manager.fontManager.addfont(path)
        fam = font_manager.FontProperties(fname=path).get_name()
        plt.rcParams["font.sans-serif"] = [fam]
        plt.rcParams["axes.unicode_minus"] = False
        return fam
    except Exception as e:
        if not quiet:
            print(f"[warn] 註冊字型失敗:{e}", file=sys.stderr)
        return None


# ---------------------------------------------------------------------------
# 配色
# ---------------------------------------------------------------------------
INK = "#1f2937"          # 主線/文字
GRID = "#d1d5db"         # 格線
SOFT = "#6b7280"         # 次要文字
ACCENT = "#dc2626"       # 強調(圈選/標記)
ACCENT_BG = "#fee2e2"    # 強調底色
HEAD_BG = "#e5e7eb"      # 表頭底色
SUN_C = "#dc2626"        # 週日
SAT_C = "#2563eb"        # 週六


# ===========================================================================
# 1) 月曆
# ===========================================================================
def draw_calendar(spec, ax):
    year = spec["year"]
    month = spec["month"]
    week_start = spec.get("week_start", "sun").lower()
    highlight = set(spec.get("highlight", []))
    marks = {int(k): v for k, v in spec.get("marks", {}).items()}
    blank = spec.get("blank", False)            # True → 整張留白讓學生填日期
    show_days = spec.get("show_days")           # 指定只顯示某些日期(其餘留白)

    if week_start == "sun":
        cal = calendar.Calendar(firstweekday=6)   # 6 = Sunday
        headers = ["日", "一", "二", "三", "四", "五", "六"]
    else:
        cal = calendar.Calendar(firstweekday=0)   # 0 = Monday
        headers = ["一", "二", "三", "四", "五", "六", "日"]

    weeks = cal.monthdayscalendar(year, month)   # list of weeks; 0 = 非本月
    nrows = len(weeks)
    ncols = 7
    cell_w, cell_h = 1.0, 1.0

    ax.set_xlim(0, ncols)
    ax.set_ylim(0, nrows + 1)        # +1 給星期表頭
    ax.set_aspect("equal")
    ax.axis("off")

    # 星期表頭
    for c, h in enumerate(headers):
        ax.add_patch(Rectangle((c, nrows), cell_w, cell_h,
                               facecolor=HEAD_BG, edgecolor=INK, lw=1.2))
        col = SUN_C if (h == "日") else (SAT_C if h == "六" else INK)
        ax.text(c + 0.5, nrows + 0.5, h, ha="center", va="center",
                fontsize=14, color=col, fontweight="bold")

    # 日期格
    for r, week in enumerate(weeks):
        y = nrows - 1 - r   # 由上往下
        for c, day in enumerate(week):
            ax.add_patch(Rectangle((c, y), cell_w, cell_h,
                                   facecolor="white", edgecolor=INK, lw=1.0))
            if day == 0:
                continue
            visible = (not blank) and (show_days is None or day in show_days)
            # 圈選/底色
            if day in highlight:
                ax.add_patch(Rectangle((c + 0.04, y + 0.04), cell_w - 0.08,
                                       cell_h - 0.08, facecolor=ACCENT_BG,
                                       edgecolor=ACCENT, lw=2.0, zorder=2))
            if visible:
                # 日期數字依星期上色
                if week_start == "sun":
                    daycol = SUN_C if c == 0 else (SAT_C if c == 6 else INK)
                else:
                    daycol = SUN_C if c == 6 else (SAT_C if c == 5 else INK)
                ax.text(c + 0.12, y + cell_h - 0.16, str(day), ha="left",
                        va="top", fontsize=12, color=daycol, zorder=3)
                if day in marks:
                    ax.text(c + 0.5, y + 0.28, marks[day], ha="center",
                            va="center", fontsize=8.5, color=ACCENT,
                            zorder=3, wrap=True)

    title = spec.get("title", f"{year} 年 {month} 月")
    ax.set_title(title, fontsize=16, fontweight="bold", pad=12)


# ===========================================================================
# 2) 直角坐標格
# ===========================================================================
def draw_grid(spec, ax):
    x0, x1 = spec["xrange"]
    y0, y1 = spec["yrange"]
    step = spec.get("step", 1)
    blank = spec.get("blank", False)        # True → 不畫點/線,只給空格子
    points = [] if blank else spec.get("points", [])
    segments = [] if blank else spec.get("segments", [])

    ax.set_xlim(x0 - 0.4, x1 + 0.4)
    ax.set_ylim(y0 - 0.4, y1 + 0.4)
    ax.set_aspect("equal")

    # 細格線
    xi = x0
    while xi <= x1 + 1e-9:
        ax.plot([xi, xi], [y0, y1], color=GRID, lw=0.8, zorder=0)
        xi += step
    yi = y0
    while yi <= y1 + 1e-9:
        ax.plot([x0, x1], [yi, yi], color=GRID, lw=0.8, zorder=0)
        yi += step

    # 坐標軸
    ax.axhline(0, color=INK, lw=1.6, zorder=1)
    ax.axvline(0, color=INK, lw=1.6, zorder=1)

    # 刻度數字
    def _ticks(a, b):
        vals = []
        v = a
        while v <= b + 1e-9:
            if abs(v) > 1e-9:
                vals.append(round(v, 6))
            v += step
        return vals
    for xv in _ticks(x0, x1):
        ax.text(xv, -0.18, f"{xv:g}", ha="center", va="top", fontsize=9, color=SOFT)
    for yv in _ticks(y0, y1):
        ax.text(-0.18, yv, f"{yv:g}", ha="right", va="center", fontsize=9, color=SOFT)
    ax.text(x1 + 0.3, 0, "x", ha="left", va="center", fontsize=12, color=INK)
    ax.text(0, y1 + 0.3, "y", ha="center", va="bottom", fontsize=12, color=INK)
    ax.text(-0.18, -0.18, "O", ha="right", va="top", fontsize=11, color=INK)

    # 線段
    for seg in segments:
        (ax0, ay0), (ax1, ay1) = seg["from"], seg["to"]
        ax.plot([ax0, ax1], [ay0, ay1], color=seg.get("color", ACCENT),
                lw=2.0, zorder=3,
                linestyle="--" if seg.get("dashed") else "-")

    # 點
    for p in points:
        px, py = p["x"], p["y"]
        ax.scatter([px], [py], s=55, color=p.get("color", ACCENT),
                   zorder=4, edgecolor="white", linewidth=1)
        lbl = p.get("label")
        if lbl:
            ax.annotate(lbl, (px, py), textcoords="offset points",
                        xytext=(7, 7), fontsize=12, fontweight="bold",
                        color=INK, zorder=5)

    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    if spec.get("title"):
        ax.set_title(spec["title"], fontsize=14, fontweight="bold", pad=10)


# ===========================================================================
# 3) 數線
# ===========================================================================
def draw_numberline(spec, ax):
    lo, hi = spec["min"], spec["max"]
    step = spec.get("step", 1)
    points = spec.get("points", [])
    intervals = spec.get("intervals", [])

    pad = (hi - lo) * 0.06 + step * 0.5
    ax.set_xlim(lo - pad, hi + pad)
    ax.set_ylim(-1, 1)
    ax.axis("off")

    # 主軸(雙箭頭)
    ax.annotate("", xy=(hi + pad * 0.8, 0), xytext=(lo - pad * 0.8, 0),
                arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.8))
    ax.annotate("", xy=(lo - pad * 0.8, 0), xytext=(hi + pad * 0.8, 0),
                arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.8))

    # 刻度
    v = lo
    while v <= hi + 1e-9:
        ax.plot([v, v], [-0.07, 0.07], color=INK, lw=1.4)
        ax.text(v, -0.22, f"{v:g}", ha="center", va="top", fontsize=11, color=INK)
        v += step

    # 區間(不等式)
    for itv in intervals:
        a, b = itv["from"], itv["to"]
        closed = itv.get("closed", [True, True])
        col = itv.get("color", ACCENT)
        ax.plot([a, b], [0, 0], color=col, lw=4, solid_capstyle="butt", zorder=3)
        for x, cl in ((a, closed[0]), (b, closed[1])):
            ax.scatter([x], [0], s=90, zorder=4,
                       facecolor=(col if cl else "white"),
                       edgecolor=col, linewidth=2)

    # 標點
    for p in points:
        x = p["x"]
        col = p.get("color", ACCENT)
        filled = p.get("filled", True)
        ax.scatter([x], [0], s=90, zorder=5,
                   facecolor=(col if filled else "white"),
                   edgecolor=col, linewidth=2)
        if p.get("label"):
            ax.text(x, 0.18, p["label"], ha="center", va="bottom",
                    fontsize=12, fontweight="bold", color=INK)

    if spec.get("title"):
        ax.set_title(spec["title"], fontsize=14, fontweight="bold", pad=14)


# ===========================================================================
# 4) 列聯表 / 雙向表
# ===========================================================================
def draw_table(spec, ax):
    columns = list(spec["columns"])
    rows = list(spec["rows"])
    data = [list(r) for r in spec["data"]]
    totals = spec.get("totals", False)
    blanks = {tuple(b) for b in spec.get("blanks", [])}   # (row_idx, col_idx) 資料區挖空
    col_header = spec.get("col_header", "")
    row_header = spec.get("row_header", "")

    body_cols = list(columns)
    if totals:
        body_cols = columns + ["總計"]
        data = [r + [sum(r)] for r in data]
        col_sums = [sum(data[i][j] for i in range(len(rows))) for j in range(len(body_cols))]
        data = data + [col_sums]
        disp_rows = rows + ["總計"]
    else:
        disp_rows = rows

    ncols = 1 + len(body_cols)   # 左欄(列名)+ 資料欄
    nrows = 1 + len(disp_rows)   # 表頭 + 資料列
    cw, ch = 1.0, 0.62

    ax.set_xlim(0, ncols)
    ax.set_ylim(0, nrows * ch)   # 列距 = 格高,邊框連續無縫
    ax.set_aspect("auto")
    ax.axis("off")

    def cell(col, row_k, text, bg="white", bold=False, color=INK, fs=12):
        # row_k: 0 = 表頭列,1.. = 資料列(由上往下)
        cx = col * cw
        ry = (nrows - 1 - row_k) * ch
        ax.add_patch(Rectangle((cx, ry), cw, ch, facecolor=bg,
                               edgecolor=INK, lw=1.1))
        if text != "":
            ax.text(cx + cw / 2, ry + ch / 2, str(text), ha="center",
                    va="center", fontsize=fs, color=color,
                    fontweight="bold" if bold else "normal")

    # 左上角(可放 列名＼欄名)
    corner = f"{row_header}＼{col_header}" if (col_header or row_header) else ""
    cell(0, 0, corner, bg=HEAD_BG, bold=True, fs=10.5)
    # 欄表頭
    for j, c in enumerate(body_cols):
        cell(1 + j, 0, c, bg=HEAD_BG, bold=True)
    # 資料列
    for i, rname in enumerate(disp_rows):
        is_total_row = totals and i == len(disp_rows) - 1
        cell(0, 1 + i, rname, bg=HEAD_BG, bold=True)
        for j in range(len(body_cols)):
            is_total_col = totals and j == len(body_cols) - 1
            val = "" if (i, j) in blanks else data[i][j]
            bg = "#f3f4f6" if (is_total_row or is_total_col) else "white"
            cell(1 + j, 1 + i, val, bg=bg,
                 bold=(is_total_row or is_total_col))

    if spec.get("title"):
        ax.set_title(spec["title"], fontsize=14, fontweight="bold", pad=12)


# ===========================================================================
# 派發
# ===========================================================================
DRAWERS = {
    "calendar": draw_calendar,
    "grid": draw_grid,
    "numberline": draw_numberline,
    "table": draw_table,
}

# 各型建議畫布尺寸(吋)
def _figsize(spec):
    t = spec["type"]
    if t == "calendar":
        return (7.2, 6.4)
    if t == "grid":
        xr = spec["xrange"]; yr = spec["yrange"]
        span = max(xr[1] - xr[0], yr[1] - yr[0])
        s = max(4.5, min(8.0, span * 0.55))
        return (s, s)
    if t == "numberline":
        return (8.0, 1.8)
    if t == "table":
        ncols = 1 + len(spec["columns"]) + (1 if spec.get("totals") else 0)
        nrows = 1 + len(spec["rows"]) + (1 if spec.get("totals") else 0)
        return (max(4.5, ncols * 1.25), max(2.0, nrows * 0.62 + 0.8))
    return (6, 6)


def render(spec, out_path, quiet=False):
    ensure_cjk_font(quiet=quiet)
    t = spec.get("type")
    if t not in DRAWERS:
        raise ValueError(f"未知的 type: {t!r};支援:{list(DRAWERS)}")
    fig, ax = plt.subplots(figsize=_figsize(spec))
    DRAWERS[t](spec, ax)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_path


def main():
    ap = argparse.ArgumentParser(description="半結構版面出圖:月曆/座標格/數線/列聯表")
    ap.add_argument("--spec", required=True, help="JSON 規格檔路徑")
    ap.add_argument("--output", required=True, help="輸出 PNG 路徑")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    path = render(spec, args.output, quiet=args.quiet)
    if not args.quiet:
        print(f"已輸出:{path}")


if __name__ == "__main__":
    main()
