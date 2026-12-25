"""Wren's bird mark, read from wren.svg, for the icon and logo scripts.

The bird is drawn without its black outline: each shape (tail, body, beak,
wing) is filled, and every line of the drawing, the eye included, becomes a
gap. Shapes are painted in the drawing's order, so later shapes cover earlier
ones exactly as in the SVG.
"""

import re
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ORDER = ["tail", "body", "beak", "eye", "wing"]
OPEN = {"eye"}                 # a line, not a filled shape
LINE = {"eye": 17}             # line widths in the SVG's units
DEFAULT_LINE = 16
# The drawing's bounds, line width included, in the SVG's units.
CX, CY, SPAN = 633, 636, 690

# Wren orange, top to bottom.
TOP, BOTTOM = (0xF2, 0x8A, 0x3C), (0xDD, 0x62, 0x1F)
MID = (0xE8, 0x76, 0x2E)
WHITE = (0xFF, 0xFF, 0xFF)


def _read():
    text = (HERE / "wren.svg").read_text(encoding="utf-8")
    found = {pid: " ".join(d.split())
             for pid, d in re.findall(r'<path id="(\w+)" d="([^"]+)"', text)}
    return [(pid, found[pid]) for pid in ORDER]


PATHS = _read()


def commands(d):
    """[(op, [floats])] for the M, C, Q, L and Z the drawing uses."""
    out = []
    for op, args in re.findall(r"([MCQLZ])([^MCQLZ]*)", d):
        out.append((op, [float(v) for v in args.replace(",", " ").split()]))
    return out


def flatten(d, steps=32):
    pts, start, cur = [], None, None
    for op, a in commands(d):
        if op == "M":
            cur = start = (a[0], a[1]); pts.append(cur)
        elif op == "L":
            cur = (a[0], a[1]); pts.append(cur)
        elif op == "C":
            p0, p1, p2, p3 = cur, (a[0], a[1]), (a[2], a[3]), (a[4], a[5])
            for i in range(1, steps + 1):
                t = i / steps; u = 1 - t
                pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                            u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
            cur = p3
        elif op == "Q":
            p0, p1, p2 = cur, (a[0], a[1]), (a[2], a[3])
            for i in range(1, steps + 1):
                t = i / steps; u = 1 - t
                pts.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                            u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
            cur = p2
        elif op == "Z":
            pts.append(start); cur = start
    return pts


def mask(size, frac, ss=4):
    """The bird as an L image of `size`, spanning `frac` of it, centred."""
    big = size * ss
    scale = big * frac / SPAN
    ox, oy = big / 2 - CX * scale, big / 2 - CY * scale
    img = Image.new("L", (big, big), 0)
    draw = ImageDraw.Draw(img)
    for pid, d in PATHS:
        pts = [(ox + x * scale, oy + y * scale) for x, y in flatten(d)]
        if pid not in OPEN:
            draw.polygon(pts, fill=255)
        w = LINE.get(pid, DEFAULT_LINE) * scale
        draw.line(pts, fill=0, width=max(1, round(w)), joint="curve")
        r = w / 2
        for x, y in (pts[0], pts[-1]):   # round ends
            draw.ellipse((x - r, y - r, x + r, y + r), fill=0)
    return img.resize((size, size), Image.LANCZOS)


def glyph(size, colour, frac=0.96):
    """The bird alone in one colour on transparent."""
    img = Image.new("RGBA", (size, size), colour + (0,))
    img.putalpha(mask(size, frac))
    return img


def gradient(size):
    grad = Image.new("RGBA", (1, size))
    for y in range(size):
        t = y / max(size - 1, 1)
        grad.putpixel((0, y), tuple(round(a + (b - a) * t) for a, b in zip(TOP, BOTTOM)) + (255,))
    return grad.resize((size, size))


def tile(size, inset=0.0, radius=134 / 512, bird=0.70, ss=4):
    """The bird on its orange tile. inset and radius are fractions of size;
    bird is the bird's share of the tile's side."""
    big = size * ss
    pad = round(big * inset)
    side = big - 2 * pad
    shape = Image.new("L", (big, big), 0)
    ImageDraw.Draw(shape).rounded_rectangle(
        (pad, pad, pad + side - 1, pad + side - 1), radius=radius * side, fill=255)
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    img.paste(gradient(big), mask=shape)
    white = Image.new("RGBA", (big, big), WHITE + (255,))
    img.paste(white, mask=mask(big, bird * side / big, ss=1))
    return img.resize((size, size), Image.LANCZOS)


def mac_tile(size):
    """macOS icon grid: an 824 tile on a 1024 canvas."""
    return tile(size, inset=100 / 1024, radius=0.2237)


# ---- Vector forms -------------------------------------------------------

def svg_paths(fill_attr, line_colour):
    """SVG elements drawing the bird: shapes filled, lines in line_colour."""
    out = []
    for pid, d in PATHS:
        w = LINE.get(pid, DEFAULT_LINE)
        fill = "none" if pid in OPEN else fill_attr
        out.append(f'<path d="{d}" fill="{fill}" stroke="{line_colour}" '
                   f'stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>')
    return "".join(out)


def svg_bird(colour="#fff", mask_id="wren-bird"):
    """A standalone SVG of the bird in one colour, lines as true gaps."""
    x0, y0 = CX - SPAN / 2, CY - SPAN / 2
    box = f'x="{x0}" y="{y0}" width="{SPAN}" height="{SPAN}"'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {SPAN} {SPAN}">'
            f'<defs><mask id="{mask_id}" maskUnits="userSpaceOnUse" {box}>'
            f'{svg_paths("#fff", "#000")}</mask></defs>'
            f'<rect {box} fill="{colour}" mask="url(#{mask_id})"/></svg>')


def svg_tile(size=512, radius=134 / 512, bird=0.70):
    """The bird on its orange tile as an SVG, lines in the tile's colour."""
    scale = size * bird / SPAN
    tx, ty = size / 2 - CX * scale, size / 2 - CY * scale
    hexc = lambda c: "#%02X%02X%02X" % c
    return (f'<svg width="{size // 2}" height="{size // 2}" viewBox="0 0 {size} {size}" fill="none" '
            f'xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="{hexc(TOP)}"/><stop offset="1" stop-color="{hexc(BOTTOM)}"/>'
            f'</linearGradient><mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="{size}" height="{size}">'
            f'<g transform="translate({tx:.2f} {ty:.2f}) scale({scale:.5f})">{svg_paths("#fff", "#000")}</g>'
            f'</mask></defs><rect width="{size}" height="{size}" rx="{radius * size:.0f}" fill="url(#g)"/>'
            f'<rect width="{size}" height="{size}" fill="#fff" mask="url(#m)"/></svg>\n')


def _fmt(v):
    return f"{v:.2f}f".replace(".00f", "")


def _icon_path(d, tf):
    lines = []
    for op, a in commands(d):
        p = [tf(a[i], a[i + 1]) for i in range(0, len(a), 2)]
        flat = ", ".join(f"{_fmt(x)}, {_fmt(y)}" for x, y in p)
        lines.append({"M": "MOVE_TO", "L": "LINE_TO", "C": "CUBIC_TO",
                      "Q": "QUADRATIC_TO", "Z": "CLOSE"}[op] + (f", {flat}," if p else ","))
    return lines


def vector_icon(canvas, frac, tile_argb=None):
    """Chromium .icon text. Without tile_argb: the bird alone, lines cleared.
    With it: a rounded tile in that colour, the bird in white, lines in the
    tile's colour."""
    scale = canvas * frac / SPAN
    tf = lambda x, y: (canvas / 2 + (x - CX) * scale, canvas / 2 + (y - CY) * scale)
    out = [f"// Wren's bird. Generated by wren/icon/make_logos.py from wren.svg.", "",
           f"CANVAS_DIMENSIONS, {canvas},"]
    if tile_argb:
        out += ["NEW_PATH,", "PATH_COLOR_ARGB, " + ", ".join(f"0x{c:02X}" for c in tile_argb) + ",",
                f"ROUND_RECT, 0, 0, {canvas}, {canvas}, {_fmt(canvas * 67 / 256)},"]
    for pid, d in PATHS:
        w = _fmt(LINE.get(pid, DEFAULT_LINE) * scale)
        if pid not in OPEN:
            out.append("NEW_PATH,")
            if tile_argb:
                out.append("PATH_COLOR_ARGB, 0xFF, 0xFF, 0xFF, 0xFF,")
            out += _icon_path(d, tf)
        out.append("NEW_PATH,")
        if tile_argb:
            out.append("PATH_COLOR_ARGB, " + ", ".join(f"0x{c:02X}" for c in tile_argb) + ",")
        else:
            out.append("PATH_MODE_CLEAR,")
        out += [f"STROKE, {w},"] + _icon_path(d, tf)
    if out[-1].endswith(","):
        out[-1] = out[-1][:-1]
    return "\n".join(out) + "\n"
