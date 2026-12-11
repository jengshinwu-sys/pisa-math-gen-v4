#!/usr/bin/env python3
"""
make_chart.py — 統計圖出圖工具(給 D 領域「圖即題目」的素養題用)

從一份 JSON 圖表規格產生 PNG,支援:
  bar（長條圖）, grouped_bar（並排/雙長條）, line（折線圖）,
  pie（圓形圖）, hist（直方圖）

重點功能:
  - y_start: 控制縱軸起點(設成 >0 即可做「縱軸截斷」的誤導圖)
  - compare_axis: 長條圖時同時輸出「誤導版(y_start) + 誠實版(y=0)」對照
  - 自動處理繁體中文字型(系統找不到就從 github 下載並快取;再不行退回拉丁標籤)

用法:
  python make_chart.py --spec chart.json --output out.png
  python make_chart.py --spec chart.json --output out.png --quiet

JSON 規格範例(bar 誤導圖):
{
  "type": "bar",
  "title": "本市某政策支持度",
  "ylabel": "支持度 (%)",
  "categories": ["去年", "今年"],
  "series": [{"name": "支持度", "values": [42, 48]}],
  "y_start": 40,
  "percent": true,
  "annotate": true,
  "compare_axis": true
}
"""
import argparse, json, os, sys, glob, urllib.request

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

# --- 繁中字型:Noto Sans CJK TC(raw.githubusercontent,約 16MB,只下載一次)---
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
    """回傳可用的 CJK 字型家族名稱;找不到則回傳 None(呼叫端自行退回拉丁標籤)。"""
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
                print(f"[warn] 取得中文字型失敗({e});圖上中文可能變成方框,"
                      f"請改用拉丁/數字標籤或自行提供字型。", file=sys.stderr)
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


DEFAULT_COLORS = ["#4c72b0", "#dd8452", "#55a868", "#c44e52",
                  "#8172b3", "#937860", "#da8bc3", "#8c8c8c"]


def _fmt(ax, spec):
    if spec.get("percent"):
        from matplotlib.ticker import FuncFormatter
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}%"))


def _annotate_bars(ax, bars, percent):
    for b in bars:
        h = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, h, f"{h:g}%" if percent else f"{h:g}",
                ha="center", va="bottom", fontsize=9)


def _draw_bar(ax, spec, y_start):
    cats = spec["categories"]
    series = spec["series"]
    colors = spec.get("colors", DEFAULT_COLORS)
    percent = spec.get("percent", False)
    s = series[0]
    bars = ax.bar(cats, s["values"], color=colors[: len(cats)] if len(series) == 1 else colors[0],
                  width=0.55)
    if spec.get("annotate", True):
        _annotate_bars(ax, bars, percent)
    ymin = y_start if y_start is not None else 0
    ax.set_ylim(ymin, spec.get("y_end") or max(s["values"]) * (1.12 if ymin == 0 else 1) +
                (0 if ymin == 0 else 2))
    _fmt(ax, spec)
    if spec.get("ylabel"):
        ax.set_ylabel(spec["ylabel"])


def _draw_grouped_bar(ax, spec):
    import numpy as np
    cats = spec["categories"]
    series = spec["series"]
    colors = spec.get("colors", DEFAULT_COLORS)
    percent = spec.get("percent", False)
    x = np.arange(len(cats))
    n = len(series)
    w = 0.8 / n
    for i, s in enumerate(series):
        bars = ax.bar(x + (i - (n - 1) / 2) * w, s["values"], w,
                      label=s.get("name", f"series{i+1}"), color=colors[i % len(colors)])
        if spec.get("annotate", False):
            _annotate_bars(ax, bars, percent)
    ax.set_xticks(x)
    ax.set_xticklabels(cats)
    ax.set_ylim(spec.get("y_start") or 0, spec.get("y_end"))
    _fmt(ax, spec)
    if spec.get("ylabel"):
        ax.set_ylabel(spec["ylabel"])
    ax.legend()


def _draw_line(ax, spec):
    cats = spec["categories"]
    colors = spec.get("colors", DEFAULT_COLORS)
    for i, s in enumerate(spec["series"]):
        ax.plot(cats, s["values"], marker="o", color=colors[i % len(colors)],
                label=s.get("name", f"series{i+1}"))
    if spec.get("y_start") is not None or spec.get("y_end") is not None:
        ax.set_ylim(spec.get("y_start"), spec.get("y_end"))
    _fmt(ax, spec)
    if spec.get("ylabel"):
        ax.set_ylabel(spec["ylabel"])
    if len(spec["series"]) > 1:
        ax.legend()


def _draw_pie(ax, spec):
    s = spec["series"][0]
    colors = spec.get("colors", DEFAULT_COLORS)
    ax.pie(s["values"], labels=spec["categories"], autopct="%1.0f%%",
           colors=colors[: len(spec["categories"])], startangle=90)
    ax.axis("equal")


def _draw_hist(ax, spec):
    s = spec["series"][0]
    ax.hist(s["values"], bins=spec.get("bins", 10), color=spec.get("colors", DEFAULT_COLORS)[0],
            edgecolor="white")
    if spec.get("ylabel"):
        ax.set_ylabel(spec["ylabel"])
    if spec.get("xlabel"):
        ax.set_xlabel(spec["xlabel"])


def render(spec, output, quiet=False):
    ensure_cjk_font(quiet=quiet)
    typ = spec.get("type", "bar")

    if typ == "bar" and spec.get("compare_axis"):
        fig, axes = plt.subplots(1, 2, figsize=(10, 4.4))
        _draw_bar(axes[0], spec, spec.get("y_start", 0))
        axes[0].set_title(f"縱軸自 {spec.get('y_start',0):g} 起(易誤導)")
        _draw_bar(axes[1], spec, 0)
        axes[1].set_title("縱軸自 0 起(誠實)")
        if spec.get("title"):
            fig.suptitle(spec["title"], fontsize=13)
        fig.tight_layout(rect=[0, 0, 1, 0.94])
    else:
        fig, ax = plt.subplots(figsize=(6.4, 4.4))
        if typ == "bar":
            _draw_bar(ax, spec, spec.get("y_start", 0))
        elif typ == "grouped_bar":
            _draw_grouped_bar(ax, spec)
        elif typ == "line":
            _draw_line(ax, spec)
        elif typ == "pie":
            _draw_pie(ax, spec)
        elif typ == "hist":
            _draw_hist(ax, spec)
        else:
            raise SystemExit(f"未知圖表類型:{typ}")
        if spec.get("title"):
            ax.set_title(spec["title"], fontsize=13)
        if spec.get("xlabel") and typ not in ("hist",):
            ax.set_xlabel(spec["xlabel"])
        fig.tight_layout()

    fig.savefig(output, dpi=140)
    plt.close(fig)
    print(f"OK: wrote {output}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True, help="JSON 規格檔路徑,或 JSON 字串")
    ap.add_argument("--output", required=True)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    if os.path.exists(a.spec):
        spec = json.load(open(a.spec, encoding="utf-8"))
    else:
        spec = json.loads(a.spec)
    render(spec, a.output, quiet=a.quiet)


if __name__ == "__main__":
    main()
