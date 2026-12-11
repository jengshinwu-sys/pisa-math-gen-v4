#!/usr/bin/env python3
"""
geometry.py — Parse a simple geometry DSL and produce PNG diagrams via matplotlib.

The DSL is a small line-based language meant to be readable in markdown:

    ```geometry
    canvas 400x400 grid:1
    axes xrange:-3,6 yrange:-1,4
    point A at (-1, 2) labelpos:NW
    point B at (4, 1) labelpos:NE label="目的地"
    arrow from=(-1, 2) to=(-1, 0) label="向下"
    ```

Public API:
    - parse_geometry_block(text) -> list of dict commands
    - render_png(commands, out_path) -> path string (PNG file)
    - render_geometry_block_to_png(text, out_path) -> PNG path
"""

import math
import re
from io import BytesIO

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Arc, FancyArrowPatch, Circle
import matplotlib.font_manager as fm


# ===== Constants =====
DEFAULT_WIDTH = 400
DEFAULT_HEIGHT = 400
DPI = 150  # for crisp embedding in docx
STROKE_COLOR = "#1f2937"
GRID_COLOR = "#e5e7eb"
AXIS_COLOR = "#374151"
LABEL_COLOR = "#111827"
ACCENT_COLOR = "#dc2626"
POINT_SIZE = 30  # scatter marker size

# Configure matplotlib to handle CJK characters
plt.rcParams["axes.unicode_minus"] = False
# Try common Chinese fonts available across systems
for cjk_font in ["Noto Sans CJK TC", "Noto Sans TC", "Microsoft JhengHei",
                 "PingFang TC", "Heiti TC", "SimHei", "WenQuanYi Zen Hei",
                 "Noto Sans CJK SC", "Noto Sans CJK JP", "DejaVu Sans"]:
    try:
        fm.findfont(cjk_font, fallback_to_default=False)
        plt.rcParams["font.family"] = [cjk_font, "DejaVu Sans"]
        break
    except Exception:
        continue


# ===== DSL Parsing =====

def parse_kv(text):
    """Parse key=value pairs (value can be quoted or unquoted)."""
    result = {}
    pattern = re.compile(r'(\w+)\s*=\s*(?:"([^"]*)"|(\S+))')
    for m in pattern.finditer(text):
        key = m.group(1)
        val = m.group(2) if m.group(2) is not None else m.group(3)
        result[key] = val
    return result


def parse_attrs(text):
    """Parse attr:value tokens."""
    result = {}
    for m in re.finditer(r'(\w+):([^\s]+)', text):
        result[m.group(1)] = m.group(2)
    return result


def parse_xy(text):
    """Parse '(x, y)' → tuple of floats."""
    m = re.match(r'\s*\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)\s*', text)
    return (float(m.group(1)), float(m.group(2))) if m else None


def parse_geometry_block(text):
    """Parse DSL text into list of command dicts."""
    commands = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r'^(\w+)\s*(.*)$', line)
        if not m:
            continue
        cmd_name, rest = m.group(1), m.group(2)

        if cmd_name == "canvas":
            size_m = re.match(r'(\d+)x(\d+)', rest)
            attrs = parse_attrs(rest)
            commands.append({
                "cmd": "canvas",
                "width": int(size_m.group(1)) if size_m else DEFAULT_WIDTH,
                "height": int(size_m.group(2)) if size_m else DEFAULT_HEIGHT,
                "grid": float(attrs.get("grid", 0)),
            })

        elif cmd_name == "axes":
            attrs = parse_attrs(rest)
            x_r = attrs.get("xrange", "").split(",") if "xrange" in attrs else []
            y_r = attrs.get("yrange", "").split(",") if "yrange" in attrs else []
            commands.append({
                "cmd": "axes",
                "xrange": (float(x_r[0]), float(x_r[1])) if len(x_r) == 2 else None,
                "yrange": (float(y_r[0]), float(y_r[1])) if len(y_r) == 2 else None,
            })

        elif cmd_name == "point":
            name_m = re.match(r'^(\w+)\s+at\s+(.+)$', rest)
            if not name_m:
                continue
            name = name_m.group(1)
            after = name_m.group(2)
            xy_m = re.match(r'(\([^)]+\))(.*)$', after)
            if not xy_m:
                continue
            xy = parse_xy(xy_m.group(1))
            attrs = parse_kv(xy_m.group(2))
            attrs2 = parse_attrs(xy_m.group(2))
            commands.append({
                "cmd": "point",
                "name": name,
                "xy": xy,
                "label": attrs.get("label", name),
                "labelpos": attrs2.get("labelpos", "NE"),
            })

        elif cmd_name == "segment":
            seg_m = re.match(r'^(\w+)-(\w+)(.*)$', rest)
            if not seg_m:
                continue
            attrs = parse_attrs(seg_m.group(3))
            attrs_kv = parse_kv(seg_m.group(3))
            commands.append({
                "cmd": "segment",
                "a": seg_m.group(1),
                "b": seg_m.group(2),
                "style": attrs.get("style", "solid"),
                "label": attrs_kv.get("label"),
                "arrow": attrs.get("arrow"),
            })

        elif cmd_name == "polygon":
            chain_m = re.match(r'^([\w\-]+)(.*)$', rest)
            if not chain_m:
                continue
            names = chain_m.group(1).split("-")
            attrs = parse_attrs(chain_m.group(2))
            commands.append({
                "cmd": "polygon",
                "names": names,
                "style": attrs.get("style", "solid"),
                "fill": attrs.get("fill", "none"),
            })

        elif cmd_name == "circle":
            attrs = parse_kv(rest)
            attrs2 = parse_attrs(rest)
            commands.append({
                "cmd": "circle",
                "center": attrs.get("center"),
                "radius": float(attrs.get("radius", 1)),
                "style": attrs2.get("style", "solid"),
            })

        elif cmd_name == "arc":
            attrs = parse_kv(rest)
            commands.append({
                "cmd": "arc",
                "center": attrs.get("center"),
                "radius": float(attrs.get("radius", 0.5)),
                "from": attrs.get("from"),
                "to": attrs.get("to"),
                "label": attrs.get("label"),
            })

        elif cmd_name == "line":
            attrs = parse_kv(rest)
            attrs2 = parse_attrs(rest)
            tr = attrs.get("through", "")
            tr_m = re.match(r'(\w+)-(\w+)', tr)
            if tr_m:
                commands.append({
                    "cmd": "line",
                    "a": tr_m.group(1),
                    "b": tr_m.group(2),
                    "style": attrs2.get("style", "solid"),
                })

        elif cmd_name == "label":
            txt_m = re.match(r'"([^"]*)"\s+at\s+(.+)$', rest)
            if not txt_m:
                continue
            xy_m = re.match(r'(\([^)]+\))(.*)$', txt_m.group(2))
            if not xy_m:
                continue
            xy = parse_xy(xy_m.group(1))
            attrs = parse_attrs(xy_m.group(2))
            commands.append({
                "cmd": "label",
                "text": txt_m.group(1),
                "xy": xy,
                "size": float(attrs.get("size", 11)),
            })

        elif cmd_name == "arrow":
            # arrow from=(x,y) to=(x,y) label="..."
            # Use specific regex since parse_kv chokes on parentheses with spaces
            from_m = re.search(r'from\s*=\s*\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)', rest)
            to_m = re.search(r'to\s*=\s*\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)', rest)
            label_m = re.search(r'label\s*=\s*"([^"]*)"', rest)
            if from_m and to_m:
                commands.append({
                    "cmd": "arrow",
                    "from": (float(from_m.group(1)), float(from_m.group(2))),
                    "to": (float(to_m.group(1)), float(to_m.group(2))),
                    "label": label_m.group(1) if label_m else None,
                })

    return commands


# ===== Rendering =====

def _label_offset(pos):
    """Convert N/NE/E/... label position to (dx, dy) in data space units."""
    pos = (pos or "NE").upper()
    table = {
        "N":  (0.0,  0.25),
        "NE": (0.20, 0.20),
        "E":  (0.25, 0.0),
        "SE": (0.20, -0.20),
        "S":  (0.0, -0.30),
        "SW": (-0.20, -0.20),
        "W":  (-0.25, 0.0),
        "NW": (-0.20, 0.20),
    }
    return table.get(pos, (0.20, 0.20))


def _ha_va(pos):
    """Convert position to (horizontal_alignment, vertical_alignment)."""
    pos = (pos or "NE").upper()
    ha = "left" if "E" in pos else ("right" if "W" in pos else "center")
    va = "bottom" if "N" in pos else ("top" if "S" in pos else "center")
    return ha, va


def render_to_figure(commands):
    """Build a matplotlib Figure from parsed commands."""
    # Pass 1: gather metadata
    width_px = DEFAULT_WIDTH
    height_px = DEFAULT_HEIGHT
    grid_step = 0
    has_axes = False
    xrange = None
    yrange = None
    points = {}

    for cmd in commands:
        if cmd["cmd"] == "canvas":
            width_px = cmd["width"]
            height_px = cmd["height"]
            grid_step = cmd["grid"]
        elif cmd["cmd"] == "axes":
            has_axes = True
            if cmd["xrange"]:
                xrange = cmd["xrange"]
            if cmd["yrange"]:
                yrange = cmd["yrange"]
        elif cmd["cmd"] == "point":
            points[cmd["name"]] = cmd["xy"]

    # Compute bounds from points + arrows + labels if range not set
    xs, ys = [], []
    for cmd in commands:
        if cmd["cmd"] == "point":
            xs.append(cmd["xy"][0]); ys.append(cmd["xy"][1])
        elif cmd["cmd"] == "label":
            xs.append(cmd["xy"][0]); ys.append(cmd["xy"][1])
        elif cmd["cmd"] == "arrow":
            xs.extend([cmd["from"][0], cmd["to"][0]])
            ys.extend([cmd["from"][1], cmd["to"][1]])
        elif cmd["cmd"] == "circle" and cmd["center"] in points:
            cx, cy = points[cmd["center"]]; r = cmd["radius"]
            xs.extend([cx - r, cx + r]); ys.extend([cy - r, cy + r])

    if not xs: xs = [-5, 5]
    if not ys: ys = [-5, 5]

    pad_x = max(0.5, (max(xs) - min(xs)) * 0.20)
    pad_y = max(0.5, (max(ys) - min(ys)) * 0.20)
    if xrange is None:
        xrange = (min(xs) - pad_x, max(xs) + pad_x)
    if yrange is None:
        yrange = (min(ys) - pad_y, max(ys) + pad_y)

    # Create figure with aspect ratio matching canvas
    fig_w_in = width_px / DPI
    fig_h_in = height_px / DPI
    fig, ax = plt.subplots(figsize=(fig_w_in, fig_h_in), dpi=DPI)
    ax.set_xlim(*xrange)
    ax.set_ylim(*yrange)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)

    # Pass 2: grid
    if grid_step > 0:
        x = math.ceil(xrange[0] / grid_step) * grid_step
        while x <= xrange[1] + 1e-9:
            ax.axvline(x, color=GRID_COLOR, linewidth=0.5, zorder=0)
            x += grid_step
        y = math.ceil(yrange[0] / grid_step) * grid_step
        while y <= yrange[1] + 1e-9:
            ax.axhline(y, color=GRID_COLOR, linewidth=0.5, zorder=0)
            y += grid_step

    # Pass 3: axes
    if has_axes:
        ax.annotate("", xy=(xrange[1], 0), xytext=(xrange[0], 0),
                    arrowprops=dict(arrowstyle="->", color=AXIS_COLOR, lw=1.2),
                    zorder=1)
        ax.annotate("", xy=(0, yrange[1]), xytext=(0, yrange[0]),
                    arrowprops=dict(arrowstyle="->", color=AXIS_COLOR, lw=1.2),
                    zorder=1)
        ax.text(xrange[1] - 0.15, -0.4, "x", color=AXIS_COLOR, style="italic", fontsize=12)
        ax.text(0.15, yrange[1] - 0.4, "y", color=AXIS_COLOR, style="italic", fontsize=12)
        ax.text(-0.35, -0.35, "O", color=AXIS_COLOR, style="italic", fontsize=12,
                ha="right", va="top")

    # Pass 4: other shapes
    line_style_map = {"solid": "-", "dashed": "--", "dotted": ":"}

    for cmd in commands:
        ctype = cmd["cmd"]
        if ctype in ("canvas", "axes"):
            continue

        if ctype == "polygon":
            xs2 = [points[n][0] for n in cmd["names"] if n in points]
            ys2 = [points[n][1] for n in cmd["names"] if n in points]
            if len(xs2) >= 3:
                # Close the polygon
                xs2.append(xs2[0]); ys2.append(ys2[0])
                ls = line_style_map.get(cmd["style"], "-")
                fill = cmd.get("fill", "none")
                if fill and fill != "none":
                    ax.fill(xs2, ys2, color=fill, alpha=0.3, zorder=2)
                ax.plot(xs2, ys2, linestyle=ls, color=STROKE_COLOR, linewidth=1.5, zorder=3)

        elif ctype == "segment":
            if cmd["a"] in points and cmd["b"] in points:
                p1, p2 = points[cmd["a"]], points[cmd["b"]]
                ls = line_style_map.get(cmd["style"], "-")
                if cmd.get("arrow") == "end":
                    ax.annotate("", xy=p2, xytext=p1,
                                arrowprops=dict(arrowstyle="->", color=STROKE_COLOR, lw=1.5,
                                                linestyle=ls),
                                zorder=3)
                elif cmd.get("arrow") == "both":
                    ax.annotate("", xy=p2, xytext=p1,
                                arrowprops=dict(arrowstyle="<->", color=STROKE_COLOR, lw=1.5,
                                                linestyle=ls),
                                zorder=3)
                else:
                    ax.plot([p1[0], p2[0]], [p1[1], p2[1]], linestyle=ls,
                            color=STROKE_COLOR, linewidth=1.5, zorder=3)
                if cmd.get("label"):
                    mx, my = (p1[0]+p2[0])/2, (p1[1]+p2[1])/2
                    ax.text(mx, my + 0.18, cmd["label"], color=LABEL_COLOR,
                            ha="center", va="bottom", fontsize=10, zorder=4)

        elif ctype == "line":
            if cmd["a"] in points and cmd["b"] in points:
                p1, p2 = points[cmd["a"]], points[cmd["b"]]
                # Extend to canvas edges
                dx, dy = p2[0]-p1[0], p2[1]-p1[1]
                ts = []
                if abs(dx) > 1e-9:
                    ts.extend([(xrange[0]-p1[0])/dx, (xrange[1]-p1[0])/dx])
                if abs(dy) > 1e-9:
                    ts.extend([(yrange[0]-p1[1])/dy, (yrange[1]-p1[1])/dy])
                if ts:
                    t1, t2 = min(ts), max(ts)
                    a = (p1[0]+t1*dx, p1[1]+t1*dy)
                    b = (p1[0]+t2*dx, p1[1]+t2*dy)
                    ls = line_style_map.get(cmd["style"], "-")
                    ax.plot([a[0], b[0]], [a[1], b[1]], linestyle=ls,
                            color=STROKE_COLOR, linewidth=1.5, zorder=3)

        elif ctype == "circle":
            if cmd["center"] in points:
                c = Circle(points[cmd["center"]], cmd["radius"],
                           fill=False, edgecolor=STROKE_COLOR, linewidth=1.5,
                           linestyle=line_style_map.get(cmd["style"], "-"),
                           zorder=3)
                ax.add_patch(c)

        elif ctype == "arc":
            if cmd["center"] in points and cmd["from"] in points and cmd["to"] in points:
                c = points[cmd["center"]]
                a, b = points[cmd["from"]], points[cmd["to"]]
                ang_a = math.degrees(math.atan2(a[1]-c[1], a[0]-c[0]))
                ang_b = math.degrees(math.atan2(b[1]-c[1], b[0]-c[0]))
                # Normalize to smaller arc
                diff = (ang_b - ang_a) % 360
                if diff > 180:
                    ang_a, ang_b = ang_b, ang_a
                    diff = 360 - diff
                arc = Arc(c, 2*cmd["radius"], 2*cmd["radius"],
                          theta1=ang_a, theta2=ang_a+diff,
                          color=STROKE_COLOR, linewidth=1.2, zorder=3)
                ax.add_patch(arc)
                if cmd.get("label"):
                    mid_ang = math.radians(ang_a + diff/2)
                    lr = cmd["radius"] * 1.5
                    ax.text(c[0]+lr*math.cos(mid_ang), c[1]+lr*math.sin(mid_ang),
                            cmd["label"], ha="center", va="center", fontsize=10,
                            color=LABEL_COLOR, zorder=4)

        elif ctype == "arrow":
            ax.annotate("", xy=cmd["to"], xytext=cmd["from"],
                        arrowprops=dict(arrowstyle="->", color=ACCENT_COLOR, lw=1.8),
                        zorder=3)
            if cmd.get("label"):
                mx, my = (cmd["from"][0]+cmd["to"][0])/2, (cmd["from"][1]+cmd["to"][1])/2
                ax.text(mx, my + 0.18, cmd["label"], color=ACCENT_COLOR,
                        ha="center", va="bottom", fontsize=10, fontweight="bold",
                        zorder=4)

        elif ctype == "point":
            x, y = cmd["xy"]
            ax.scatter([x], [y], s=POINT_SIZE, c=STROKE_COLOR, zorder=5)
            dx, dy = _label_offset(cmd.get("labelpos", "NE"))
            ha, va = _ha_va(cmd.get("labelpos", "NE"))
            ax.text(x+dx, y+dy, cmd["label"], color=LABEL_COLOR,
                    ha=ha, va=va, fontsize=12, fontweight="bold", zorder=5)

        elif ctype == "label":
            x, y = cmd["xy"]
            ax.text(x, y, cmd["text"], color=LABEL_COLOR,
                    ha="center", va="center", fontsize=cmd.get("size", 11),
                    zorder=4)

    fig.tight_layout(pad=0.5)
    return fig


def render_png(commands, out_path):
    """Render commands to a PNG file."""
    fig = render_to_figure(commands)
    fig.savefig(out_path, dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_path


def render_geometry_block_to_png(text, out_path):
    """Convenience: DSL text → PNG file."""
    commands = parse_geometry_block(text)
    return render_png(commands, out_path)


# ===== Markdown block extraction =====

GEOMETRY_BLOCK_RE = re.compile(r'```geometry\s*\n(.*?)\n```', re.DOTALL)


def find_geometry_blocks(md_text):
    """Find all ```geometry ...``` blocks.
    Returns list of (match_start, match_end, dsl_text).
    """
    return [(m.start(), m.end(), m.group(1)) for m in GEOMETRY_BLOCK_RE.finditer(md_text)]


if __name__ == "__main__":
    import sys
    test_dsl = """
    canvas 400x400 grid:1
    axes xrange:-3,6 yrange:-1,4
    point A at (-1, 2) labelpos:NW
    point B at (4, 1) labelpos:NE label="目的地"
    arrow from=(-1, 2) to=(-1, 0) label="向下"
    arrow from=(-1, 0) to=(4, 0) label="向右"
    """
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/test_geom.png"
    render_geometry_block_to_png(test_dsl, out)
    print(f"OK: wrote {out}")
