"""Local media adapters. Asset paths never come from user input."""
from base64 import b64encode
from html import escape
import re

from .catalog import Problem

FONT = "Microsoft YaHei, PingFang SC, Noto Sans CJK SC, sans-serif"


def paint(icon, color):
    return icon.svg.replace("currentColor", color)


def frame(svg, x, y, size):
    # Catalog already validated square viewBoxes. Flatten for converters.
    attrs, body = svg.split(">", 1)
    m = re.search(r'viewBox="[0-9.+-]+ [0-9.+-]+ ([0-9.]+)', attrs)
    unit = float(m.group(1)) if m else 24.0
    attrs = re.sub(r' (?:width|height|viewBox|xmlns|class)="[^"]+"', "", " ".join(attrs.split()))
    return (f'<g transform="translate({x} {y}) scale({size/unit:g})"{attrs[4:]}>'
            + body.split("</svg>")[0] + "</g>")


def sheet(title, cards, color, print_mode=False, *, blind=False, columns=4):
    cols = min(columns, len(cards))
    width = 64 + cols*240
    height = 130 + 185*((len(cards)+cols-1)//cols)
    dims = (f'width="180mm" height="{180*height/width:.3f}mm"' if print_mode
            else f'width="{width}" height="{height}"')
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" {dims} viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="#fff"/>',
             f'<g font-family="{FONT}" fill="#192e40">',
             f'<text x="42" y="38" font-size="13" letter-spacing="2" fill="{color}">ICONCRAFT  /  {len(cards):02}</text>',
             f'<text x="42" y="83" font-weight="bold" font-size="{min(30,(width-84)/max(1,len(title))):.1f}">{escape(title)}</text>']
    for idx, (icon, caption) in enumerate(cards):
        x, y = 32+240*(idx % cols), 110+185*(idx//cols)
        parts += [f'<g transform="translate({x} {y})">',
                  '<path d="M10 0H230" stroke="#cad7e1"/>',
                  f'<text x="10" y="27" font-size="14" fill="{color}">{idx+1:02}</text>',
                  frame(paint(icon, color), 86, 22, 68),
                  f'<text x="120" y="125" font-size="{min(21,210/max(1,len(caption))):.1f}" text-anchor="middle">{escape(caption)}</text>']
        if not print_mode and not blind:
            parts.append(f'<text x="120" y="149" text-anchor="middle" font-size="13" fill="#53697a">{icon.id}</text>')
        parts.append('</g>')
    return ''.join(parts) + '</g></svg>\n'


def raster(svg, width):
    try:
        from resvg_py import svg_to_bytes
    except ImportError as exc:
        raise Problem("RENDERER_MISSING", "install requirements-render.txt") from exc
    return svg_to_bytes(svg_string=svg, width=width, font_family="Microsoft YaHei")


def wechat(title, cards, pngs):
    cells = []
    for (_, label), raw in zip(cards, pngs):
        image = b64encode(raw).decode("ascii")
        cells.append('<section style="display:inline-block;vertical-align:top;width:50%;margin:16px 0">'
                     f'<img width="54" height="54" alt="{escape(label)}" src="data:image/png;base64,{image}"/>'
                     f'<p style="font-size:15px;margin:6px 0;overflow-wrap:anywhere">{escape(label)}</p></section>')
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<section style="max-width:640px;margin:auto;text-align:center;font-size:0;color:#192e40">'
            f'<h2 style="font-size:19px;overflow-wrap:anywhere">{escape(title)}</h2>' + ''.join(cells) + '</section>')


def powerpoint(path, title, cards, pngs):
    try:
        from pptx import Presentation
        from pptx.util import Inches, Pt
        from pptx.dml.color import RGBColor
        from pptx.enum.text import PP_ALIGN
    except ImportError as exc:
        raise Problem("RENDERER_MISSING", "python-pptx") from exc
    from io import BytesIO
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13+1/3), Inches(7.5)
    for base in range(0, len(cards), 4):
        slide = deck.slides.add_slide(deck.slide_layouts[6])

        def text(label, left, top, width, size):
            box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(1.1))
            box.text_frame.word_wrap = True
            p = box.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            p.text = label
            p.font.name = "Microsoft YaHei"
            p.font.size = Pt(size)
            p.font.color.rgb = RGBColor.from_string("192E40")

        text(title, .66, 1, 12, min(32, 800//len(title)))
        step = 12/min(4, len(cards)-base)
        for i, (icon, label) in enumerate(cards[base:base+4]):
            left = 2/3 + step*i
            pic = slide.shapes.add_picture(BytesIO(pngs[base+i]), Inches(left+step/2-.6),
                                           Inches(3), Inches(1.2), Inches(1.2))
            pic.name = icon.id
            text(label, left, 4.6, step, min(22, int((step-.3)*70/len(label))))
    deck.save(path)
