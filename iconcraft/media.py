"""Low-level SVG glyph paint, framing, and optional resvg rasterization helpers."""
import re

from .catalog import Problem

FONT = "IC-lxgw-neoxihei, PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif"


def paint(icon, color):
    return icon.svg.replace("currentColor", color)


def frame(svg, x, y, size):
    # Catalog already validated square viewBoxes. Flatten for converters.
    attrs, body = svg.split(">", 1)
    m = re.search(r'viewBox="[0-9.+-]+ [0-9.+-]+ ([0-9.]+)', attrs)
    unit = float(m.group(1)) if m else 24.0
    attrs = re.sub(r' (?:width|height|viewBox|xmlns|class)="[^"]+"', "", " ".join(attrs.split()))
    return (
        f'<g transform="translate({x} {y}) scale({size / unit:g})"{attrs[4:]}>'
        + body.split("</svg>")[0]
        + "</g>"
    )


def raster(svg, width):
    try:
        from resvg_py import svg_to_bytes
    except ImportError as exc:
        raise Problem("RENDERER_MISSING", "install requirements-render.txt") from exc
    return svg_to_bytes(svg_string=svg, width=width, font_family="Noto Sans CJK SC")
