"""Pure-Python OOXML widescreen 16:9 multi-slide PPTX writer (stdlib zipfile only).

Stage 6 upgrades:
- Shared ECMA-376 compliant package builders (zero PowerPoint Repair dialogs).
- Master DOM-measured geometry parity Path A (1px = 6350 EMU = 0.5pt on 1920x1080,
  decoupled zero-inset text boxes, alignment-aware +8% CJK / +3% Latin buffer,
  single-weight faux-bold shield, native eaVert Chinese vertical script,
  polar outer shadows, half-stroke border insets, DOM-measured native tables).
- Improved browserless fallback Path B (fixed 1920px coordinate base + autofit + ea fonts).
- Built-in pure-stdlib validate_pptx() verification gate.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Sequence
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape as _xml_escape
import zipfile

from ..composer.typography_guard import (
    has_cjk,
    is_single_weight_font,
    ooxml_ea_fallback,
    ooxml_latin_fallback,
)
from ..tokens.serialize import pptx_theme
from ..tokens.system import ThemeTokens, get_theme
from .ooxml_validator import validate_pptx

_SLIDE_CX = 12192000  # 13.333 inches (16:9 widescreen; 1920px -> exact 6350 EMU/px)
_SLIDE_CY = 6858000   # 7.5 inches (1080px -> exact 6350 EMU/px)

_CT_PRES = "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"
_CT_LAYOUT = "application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"
_CT_MASTER = "application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"
_CT_THEME = "application/vnd.openxmlformats-officedocument.theme+xml"
_CT_SLIDE = "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"
_CT_NOTES = "application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"


# ---------------------------------------------------------------------------
# Shared ECMA-376 package boilerplate builders
# ---------------------------------------------------------------------------

def _content_types_xml(overrides: Sequence[str]) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="png" ContentType="image/png"/>'
        + "".join(overrides)
        + "</Types>"
    )


def _root_rels_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
        "</Relationships>"
    )


def _presentation_xml(sld_ids_xml: Sequence[str]) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        f'<p:sldIdLst>{"".join(sld_ids_xml)}</p:sldIdLst>'
        f'<p:sldSz cx="{_SLIDE_CX}" cy="{_SLIDE_CY}" type="screen16x9"/>'
        '<p:notesSz cx="6858000" cy="9144000"/>'
        '<p:defaultTextStyle><a:defPPr><a:defRPr lang="zh-CN"/></a:defPPr></p:defaultTextStyle>'
        "</p:presentation>"
    )


def _slide_layout_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">'
        '<p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        "</p:spTree></p:cSld>"
        "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>"
        "</p:sldLayout>"
    )


def _slide_layout_rels_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
        "</Relationships>"
    )


def _slide_master_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        "</p:spTree></p:cSld>"
        '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" '
        'accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" '
        'accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
        '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>'
        "<p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles>"
        "</p:sldMaster>"
    )


def _slide_master_rels_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
        "</Relationships>"
    )


def _wrap_slide_xml(shapes: Sequence[str], *, bg_hex: str | None = None) -> str:
    bg_xml = (
        f'<p:bg><p:bgPr><a:solidFill><a:srgbClr val="{_hex_clean(bg_hex)}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'
        if bg_hex
        else ""
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        f"<p:cSld>{bg_xml}<p:spTree>"
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        + "".join(shapes)
        + "</p:spTree></p:cSld>"
        "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>"
        "</p:sld>"
    )


def _base_overrides() -> list[str]:
    return [
        f'<Override PartName="/ppt/presentation.xml" ContentType="{_CT_PRES}"/>',
        f'<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="{_CT_LAYOUT}"/>',
        f'<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="{_CT_MASTER}"/>',
        f'<Override PartName="/ppt/theme/theme1.xml" ContentType="{_CT_THEME}"/>',
    ]


def _write_archive(
    dest: Path,
    *,
    overrides: Sequence[str],
    sld_ids_xml: Sequence[str],
    pres_rels_list: Sequence[str],
    theme_obj: ThemeTokens,
    slide_entries: Sequence[tuple[str, bytes]],
    validate: bool = True,
) -> Path:
    content_types = _content_types_xml(overrides)
    root_rels = _root_rels_xml()
    pres_xml = _presentation_xml(sld_ids_xml)
    pres_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(pres_rels_list)
        + "</Relationships>"
    )
    layout_xml = _slide_layout_xml()
    layout_rels = _slide_layout_rels_xml()
    master_xml = _slide_master_xml()
    master_rels = _slide_master_rels_xml()
    theme_xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + pptx_theme(theme_obj)

    for xml_str in (content_types, root_rels, pres_xml, pres_rels, layout_xml, layout_rels, master_xml, master_rels, theme_xml):
        ET.fromstring(xml_str)

    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("ppt/presentation.xml", pres_xml)
        zf.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
        zf.writestr("ppt/slideLayouts/slideLayout1.xml", layout_xml)
        zf.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", layout_rels)
        zf.writestr("ppt/slideMasters/slideMaster1.xml", master_xml)
        zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", master_rels)
        zf.writestr("ppt/theme/theme1.xml", theme_xml)
        for rel_name, raw_bytes in slide_entries:
            zf.writestr(rel_name, raw_bytes)

    if validate:
        report = validate_pptx(dest)
        if not report.ok:
            raise RuntimeError(f"ECMA-376 validation failed for {dest}: " + "; ".join(report.errors[:8]))
    return dest


def _notes_xml(slide_idx: int, notes_text: str) -> str:
    safe = _xml_escape(notes_text)
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:notes xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        "<p:cSld><p:spTree>"
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        '<p:sp><p:nvSpPr><p:cNvPr id="2" name="Notes"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>'
        '<p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr><p:spPr/>'
        f'<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr lang="zh-CN"/><a:t>{safe}</a:t></a:r></a:p></p:txBody>'
        "</p:sp></p:spTree></p:cSld>"
        "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>"
        "</p:notes>"
    )


def _slide_image_xml(rel_id: str, title: str) -> str:
    pic = _emu_pic_xml(2, title, rel_id, 0, 0, _SLIDE_CX, _SLIDE_CY)
    return _wrap_slide_xml([pic])


def write_pptx_deck(
    slides: Sequence[dict[str, Any]],
    out_path: Path | str,
    *,
    theme: ThemeTokens | str | None = None,
    title: str = "IconCraft Presentation",
    validate: bool = True,
) -> Path:
    """Write a valid multi-slide 16:9 OOXML .pptx archive from rendered PNG slide images."""
    if not slides:
        raise ValueError("write_pptx_deck requires at least one slide")
    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    t = theme if isinstance(theme, ThemeTokens) else get_theme(theme or "apple-minimal")

    overrides = _base_overrides()
    sld_ids_xml: list[str] = []
    pres_rels_list: list[str] = [
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>',
    ]

    slide_entries: list[tuple[str, bytes]] = []
    for idx, sl in enumerate(slides, 1):
        png_p = Path(sl["png_path"])
        if not png_p.is_file():
            raise FileNotFoundError(f"Missing slide PNG image: {png_p}")
        png_bytes = png_p.read_bytes()
        sl_title = str(sl.get("title") or f"{title} - {idx}")
        notes = str(sl.get("notes") or "").strip()

        pres_rid = f"rId{idx + 1}"
        sld_ids_xml.append(f'<p:sldId id="{255 + idx}" r:id="{pres_rid}"/>')
        pres_rels_list.append(
            f'<Relationship Id="{pres_rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{idx}.xml"/>'
        )
        overrides.append(f'<Override PartName="/ppt/slides/slide{idx}.xml" ContentType="{_CT_SLIDE}"/>')

        sxml = _slide_image_xml("rId2", sl_title)
        ET.fromstring(sxml)
        srels = [
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>',
            f'<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image{idx}.png"/>',
        ]
        if notes:
            srels.append(
                f'<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide{idx}.xml"/>'
            )
            overrides.append(f'<Override PartName="/ppt/notesSlides/notesSlide{idx}.xml" ContentType="{_CT_NOTES}"/>')
            nxml = _notes_xml(idx, notes)
            nrels = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                f'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="../slides/slide{idx}.xml"/>'
                "</Relationships>"
            )
            ET.fromstring(nxml)
            slide_entries.append((f"ppt/notesSlides/notesSlide{idx}.xml", nxml.encode("utf8")))
            slide_entries.append((f"ppt/notesSlides/_rels/notesSlide{idx}.xml.rels", nrels.encode("utf8")))

        srels_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(srels)
            + "</Relationships>"
        )
        slide_entries.append((f"ppt/media/image{idx}.png", png_bytes))
        slide_entries.append((f"ppt/slides/slide{idx}.xml", sxml.encode("utf8")))
        slide_entries.append((f"ppt/slides/_rels/slide{idx}.xml.rels", srels_xml.encode("utf8")))

    theme_rid = f"rId{len(slides) + 2}"
    pres_rels_list.append(
        f'<Relationship Id="{theme_rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>'
    )
    return _write_archive(
        dest,
        overrides=overrides,
        sld_ids_xml=sld_ids_xml,
        pres_rels_list=pres_rels_list,
        theme_obj=t,
        slide_entries=slide_entries,
        validate=validate,
    )


# ---------------------------------------------------------------------------
# DrawingML primitives (ECMA-376 strict ordering)
# ---------------------------------------------------------------------------

def _hex_clean(color: str | None, fallback: str = "FFFFFF") -> str:
    raw = str(color or "").strip().lstrip("#")
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    if len(raw) >= 6 and all(ch in "0123456789abcdefABCDEF" for ch in raw[:6]):
        return raw[:6].upper()
    return fallback


def _strip_html(text: str) -> str:
    import re as _re
    cleaned = _re.sub(r"</?(?:p|div|li|br|h[1-6])\b[^>]*>", "\n", str(text or ""), flags=_re.I)
    cleaned = _re.sub(r"<[^>]+>", "", cleaned)
    lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    return "\n".join(lines)


def _outer_shadow_xml(shadow: dict[str, Any] | None, scale_emu: float) -> str:
    """Convert CSS Cartesian outer shadow into OOXML polar <a:outerShdw> (skips inset)."""
    if not shadow or shadow.get("inset"):
        return ""
    ox = float(shadow.get("ox", 0.0))
    oy = float(shadow.get("oy", 0.0))
    blur = max(0.0, float(shadow.get("blur", 0.0)))
    alpha = max(0.0, min(1.0, float(shadow.get("alpha", 0.2))))
    if blur <= 0.0 and ox == 0.0 and oy == 0.0:
        return ""
    dist = round(math.hypot(ox, oy) * scale_emu)
    blur_rad = round(blur * scale_emu)
    deg = math.degrees(math.atan2(oy, ox)) % 360.0
    direction = round(deg * 60000)
    col = _hex_clean(shadow.get("color_hex"), "0F172A")
    alpha_val = round(alpha * 100000)
    return (
        "<a:effectLst>"
        f'<a:outerShdw blurRad="{blur_rad}" dist="{dist}" dir="{direction}" algn="tl" rotWithShape="0">'
        f'<a:srgbClr val="{col}"><a:alpha val="{alpha_val}"/></a:srgbClr>'
        "</a:outerShdw></a:effectLst>"
    )


def _emu_box_sp(
    sp_id: int,
    name: str,
    x: int,
    y: int,
    cx: int,
    cy: int,
    *,
    prst: str = "rect",
    fill_hex: str | None = None,
    fill_alpha: float = 1.0,
    border_hex: str | None = None,
    border_pt: float = 0.75,
    dashed: bool = False,
    paragraphs: Sequence[dict[str, Any]] = (),
    tx_box: bool = False,
    valign: str = "t",
    adj_radius: int | None = None,
    margin_emu: int = 91440,
    margin_l: int | None = None,
    margin_t: int | None = None,
    margin_r: int | None = None,
    margin_b: int | None = None,
    autofit: bool = False,
    vert: str | None = None,
    effect_xml: str = "",
) -> str:
    safe_name = _xml_escape(name[:64] or f"Shape{sp_id}")
    x_i = int(round(x))
    y_i = int(round(y))
    cx_i = max(12700, int(round(cx)))
    cy_i = max(12700, int(round(cy)))

    av_xml = f'<a:gd name="adj" fmla="val {max(0, min(50000, int(adj_radius)))}"/>' if adj_radius is not None else ""
    if fill_hex and fill_alpha > 0.01:
        a_tag = f'<a:alpha val="{round(max(0.01, min(1.0, fill_alpha)) * 100000)}"/>' if fill_alpha < 0.995 else ""
        fill_xml = f'<a:solidFill><a:srgbClr val="{_hex_clean(fill_hex)}">{a_tag}</a:srgbClr></a:solidFill>'
    else:
        fill_xml = "<a:noFill/>"

    if border_hex and border_pt > 0:
        w_emu = max(6350, int(round(border_pt * 12700)))
        dash_xml = '<a:prstDash val="dash"/>' if dashed else ""
        ln_xml = f'<a:ln w="{w_emu}"><a:solidFill><a:srgbClr val="{_hex_clean(border_hex)}"/></a:solidFill>{dash_xml}</a:ln>'
    else:
        ln_xml = "<a:ln><a:noFill/></a:ln>"

    nv_sp_pr = '<p:cNvSpPr txBox="1"/>' if tx_box else "<p:cNvSpPr/>"
    para_xml_parts: list[str] = []
    for p in paragraphs:
        align = p.get("align", "l")
        ln_spc_pct = int(p.get("ln_spc_pct", 0))
        space_before = int(p.get("space_before", 0))
        space_after = int(p.get("space_after", 0))
        p_pr_inner = ""
        if ln_spc_pct > 0:
            p_pr_inner += f'<a:lnSpc><a:spcPct val="{ln_spc_pct}"/></a:lnSpc>'
        if space_before > 0:
            p_pr_inner += f'<a:spcBef><a:spcPts val="{space_before}"/></a:spcBef>'
        if space_after > 0:
            p_pr_inner += f'<a:spcAft><a:spcPts val="{space_after}"/></a:spcAft>'
        p_pr = f'<a:pPr algn="{align}">{p_pr_inner}</a:pPr>'

        runs = p.get("runs")
        if runs is None:
            runs = [{
                "text": str(p.get("text", "")),
                "size": int(p.get("size", 1100)),
                "bold": bool(p.get("bold", False)),
                "italic": bool(p.get("italic", False)),
                "underline": bool(p.get("underline", False)),
                "color": p.get("color", "1E293B"),
                "font": p.get("font"),
                "latin_font": p.get("latin_font"),
                "ea_font": p.get("ea_font"),
            }]
        r_parts: list[str] = []
        for r in runs:
            txt = str(r.get("text", ""))
            if not txt:
                continue
            sz = max(600, int(r.get("size", 1100)))
            font_ref = str(r.get("font") or "")
            raw_bold = bool(r.get("bold"))
            # Law #4: suppress faux-bold on single-weight FontVault CJK fonts
            eff_bold = raw_bold and (not font_ref or not is_single_weight_font(font_ref))
            b_attr = ' b="1"' if eff_bold else ""
            i_attr = ' i="1"' if r.get("italic") else ""
            u_attr = ' u="sng"' if r.get("underline") else ""
            col = _hex_clean(r.get("color", "1E293B"), "1E293B")
            latin_f = str(r.get("latin_font") or (ooxml_latin_fallback(font_ref) if font_ref else ""))
            ea_f = str(r.get("ea_font") or (ooxml_ea_fallback(font_ref) if font_ref else ""))
            # ECMA-376 <a:rPr> order: solidFill MUST precede latin/ea/cs
            font_xml = ""
            if latin_f:
                font_xml += f'<a:latin typeface="{_xml_escape(latin_f)}"/>'
            if ea_f:
                font_xml += f'<a:ea typeface="{_xml_escape(ea_f)}"/>'
            for line_idx, line in enumerate(txt.splitlines() or [""]):
                if line_idx > 0:
                    r_parts.append("<a:br/>")
                r_parts.append(
                    f'<a:r><a:rPr lang="zh-CN" sz="{sz}"{b_attr}{i_attr}{u_attr}>'
                    f'<a:solidFill><a:srgbClr val="{col}"/></a:solidFill>{font_xml}</a:rPr>'
                    f'<a:t>{_xml_escape(line)}</a:t></a:r>'
                )
        if not r_parts:
            r_parts.append('<a:endParaRPr lang="zh-CN"/>')
        para_xml_parts.append(f"<a:p>{p_pr}{''.join(r_parts)}</a:p>")

    tx_xml = ""
    if para_xml_parts:
        l_ins = margin_emu if margin_l is None else int(margin_l)
        t_ins = margin_emu if margin_t is None else int(margin_t)
        r_ins = margin_emu if margin_r is None else int(margin_r)
        b_ins = margin_emu if margin_b is None else int(margin_b)
        vert_attr = f' vert="{vert}"' if vert else ""
        fit_xml = '<a:normAutofit fontScale="92000" lnSpcReduction="10000"/>' if autofit else ""
        tx_xml = (
            "<p:txBody>"
            f'<a:bodyPr wrap="square" lIns="{l_ins}" tIns="{t_ins}" rIns="{r_ins}" bIns="{b_ins}" '
            f'anchor="{valign}"{vert_attr}>{fit_xml}</a:bodyPr>'
            "<a:lstStyle/>"
            + "".join(para_xml_parts)
            + "</p:txBody>"
        )

    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="{safe_name}"/>{nv_sp_pr}<p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{x_i}" y="{y_i}"/><a:ext cx="{cx_i}" cy="{cy_i}"/></a:xfrm>'
        f'<a:prstGeom prst="{prst}"><a:avLst>{av_xml}</a:avLst></a:prstGeom>{fill_xml}{ln_xml}{effect_xml}</p:spPr>'
        f"{tx_xml}</p:sp>"
    )


def _emu_table_xml(
    sp_id: int,
    x: int,
    y: int,
    cx: int,
    cy: int,
    headers: Sequence[Any],
    rows: Sequence[Sequence[Any]],
    t: ThemeTokens,
    *,
    col_widths_emu: Sequence[int] | None = None,
    row_heights_emu: Sequence[int] | None = None,
    cell_styles: Sequence[Sequence[dict[str, Any]]] | None = None,
) -> str:
    cols = max(len(headers), max((len(r) for r in rows), default=1), 1)
    total_rows = max(1, (1 if headers else 0) + len(rows))
    if col_widths_emu and len(col_widths_emu) == cols:
        c_ws = [max(12700, int(w)) for w in col_widths_emu]
    else:
        c_ws = [max(12700, cx // cols)] * cols
    if row_heights_emu and len(row_heights_emu) == total_rows:
        r_hs = [max(127000, int(h)) for h in row_heights_emu]
    else:
        default_rh = max(254000, min(520000, cy // total_rows))
        r_hs = [default_rh] * total_rows

    actual_cx = sum(c_ws)
    actual_cy = sum(r_hs)
    bcol = _hex_clean(t.border_hairline, "CBD5E1")
    hdr_fill = _hex_clean(t.surface_tinted, "F1F5F9")
    alt_fill = _hex_clean(t.surface_bg, "FFFFFF")
    zebra_fill = _hex_clean(t.canvas_bg, "F8FAFC")
    ink = _hex_clean(t.ink_primary, "0F172A")
    ink2 = _hex_clean(t.ink_secondary, "334155")

    def _cell(val: Any, *, fill: str, color: str, bold: bool, sz: int, align: str = "l", ea_font: str = "Microsoft YaHei") -> str:
        ln = f'<a:solidFill><a:srgbClr val="{bcol}"/></a:solidFill>'
        return (
            "<a:tc>"
            '<a:txBody><a:bodyPr wrap="square" lIns="76200" tIns="38100" rIns="76200" bIns="38100" anchor="ctr"/><a:lstStyle/>'
            f'<a:p><a:pPr algn="{align}"/><a:r><a:rPr lang="zh-CN" sz="{sz}"{" b=\"1\"" if bold else ""}>'
            f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
            f'<a:latin typeface="Arial"/><a:ea typeface="{_xml_escape(ea_font)}"/></a:rPr>'
            f'<a:t>{_xml_escape(str(val))}</a:t></a:r></a:p></a:txBody>'
            f'<a:tcPr><a:lnL w="6350">{ln}</a:lnL><a:lnR w="6350">{ln}</a:lnR>'
            f'<a:lnT w="6350">{ln}</a:lnT><a:lnB w="6350">{ln}</a:lnB>'
            f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill></a:tcPr>'
            "</a:tc>"
        )

    grid_xml = "".join(f'<a:gridCol w="{w}"/>' for w in c_ws)
    tr_parts: list[str] = []
    r_idx_cursor = 0
    if headers:
        cells = []
        for ci in range(cols):
            cs = (cell_styles[0][ci] if cell_styles and len(cell_styles) > 0 and ci < len(cell_styles[0]) else {})
            cells.append(_cell(
                headers[ci] if ci < len(headers) else "",
                fill=_hex_clean(cs.get("fill_hex"), hdr_fill),
                color=_hex_clean(cs.get("color_hex"), ink),
                bold=bool(cs.get("bold", True)),
                sz=int(cs.get("size", 1100)),
                align=str(cs.get("align", "l")),
            ))
        tr_parts.append(f'<a:tr h="{r_hs[0]}">{"".join(cells)}</a:tr>')
        r_idx_cursor = 1

    for ri, row in enumerate(rows):
        rh = r_hs[r_idx_cursor + ri] if (r_idx_cursor + ri) < len(r_hs) else r_hs[-1]
        rf_default = alt_fill if ri % 2 == 0 else zebra_fill
        cells = []
        style_row = cell_styles[r_idx_cursor + ri] if (cell_styles and (r_idx_cursor + ri) < len(cell_styles)) else None
        for ci in range(cols):
            cs = style_row[ci] if (style_row and ci < len(style_row)) else {}
            cells.append(_cell(
                row[ci] if ci < len(row) else "",
                fill=_hex_clean(cs.get("fill_hex"), rf_default),
                color=_hex_clean(cs.get("color_hex"), ink2),
                bold=bool(cs.get("bold", False)),
                sz=int(cs.get("size", 1050)),
                align=str(cs.get("align", "l")),
            ))
        tr_parts.append(f'<a:tr h="{rh}">{"".join(cells)}</a:tr>')

    return (
        "<p:graphicFrame>"
        f'<p:nvGraphicFramePr><p:cNvPr id="{sp_id}" name="Table{sp_id}"/><p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
        f'<p:xfrm><a:off x="{int(round(x))}" y="{int(round(y))}"/><a:ext cx="{max(12700, int(actual_cx))}" cy="{max(12700, int(actual_cy))}"/></p:xfrm>'
        '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">'
        f'<a:tbl><a:tblPr firstRow="1" bandRow="1"/><a:tblGrid>{grid_xml}</a:tblGrid>{"".join(tr_parts)}</a:tbl>'
        "</a:graphicData></a:graphic></p:graphicFrame>"
    )


def _emu_pic_xml(sp_id: int, name: str, rel_id: str, x: int, y: int, cx: int, cy: int) -> str:
    return (
        "<p:pic>"
        f'<p:nvPicPr><p:cNvPr id="{sp_id}" name="{_xml_escape(name[:64])}"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
        f'<p:blipFill><a:blip r:embed="{rel_id}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
        f'<p:spPr><a:xfrm><a:off x="{int(round(x))}" y="{int(round(y))}"/><a:ext cx="{max(12700, int(round(cx)))}" cy="{max(12700, int(round(cy)))}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'
    )


def _align_css_to_ooxml(align: str) -> str:
    low = str(align or "left").strip().lower()
    if low == "center":
        return "ctr"
    if low in ("right", "end"):
        return "r"
    if low == "justify":
        return "just"
    return "l"


# ---------------------------------------------------------------------------
# Path A: Master DOM-Measured Parity v2 (10 Physics Laws)
# ---------------------------------------------------------------------------

def _render_dom_slide_shapes(
    dom: dict[str, Any],
    t: ThemeTokens,
    *,
    srels: list[str],
    archive_entries: list[tuple[str, bytes]],
    media_counter_box: list[int],
    rel_seq_box: list[int],
) -> tuple[list[str], str]:
    canvas = dom.get("canvas") or {}
    cw = max(1.0, float(canvas.get("w") or 1920.0))
    ch = max(1.0, float(canvas.get("h") or 1080.0))
    # Law #1: exact integer EMU grid (1920x1080 -> 6350.0 EMU/px, 0.5pt/px)
    scale_x = _SLIDE_CX / cw
    scale_y = _SLIDE_CY / ch
    scale_avg = (scale_x + scale_y) * 0.5
    pt_per_px = (540.0 / ch)
    bg_hex = _hex_clean(canvas.get("bg_hex") or t.canvas_bg, "FFFFFF")

    shapes: list[str] = []
    sp_id = 2

    def _emit_pic(vis: dict[str, Any]) -> None:
        nonlocal sp_id
        png_bytes = vis.get("png_bytes")
        if not png_bytes:
            return
        r = vis["rect"]
        vx = round(float(r["x"]) * scale_x)
        vy = round(float(r["y"]) * scale_y)
        vw = max(12700, round(float(r["w"]) * scale_x))
        vh = max(12700, round(float(r["h"]) * scale_y))
        media_counter_box[0] += 1
        mname = f"asset{media_counter_box[0]}.png"
        rid = f"rId{rel_seq_box[0]}"
        rel_seq_box[0] += 1
        srels.append(
            f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/{mname}"/>'
        )
        archive_entries.append((f"ppt/media/{mname}", png_bytes))
        shapes.append(_emu_pic_xml(sp_id, str(vis.get("name") or f"Visual{sp_id}"), rid, vx, vy, vw, vh))
        sp_id += 1

    # L0 backdrop visuals behind shapes
    for vis in dom.get("visuals", ()):
        if vis.get("layer") == "backdrop":
            _emit_pic(vis)

    # Law #2, #6, #7: decoupled container shapes, half-stroke partial borders, polar outer shadows
    for box in dom.get("shapes", ()):
        r = box["rect"]
        bx = round(float(r["x"]) * scale_x)
        by = round(float(r["y"]) * scale_y)
        bw = max(12700, round(float(r["w"]) * scale_x))
        bh = max(12700, round(float(r["h"]) * scale_y))
        radius_px = float(box.get("border_radius_px") or 0.0)
        min_dim_px = max(1.0, min(float(r["w"]), float(r["h"])))
        if radius_px >= min_dim_px * 0.45 and abs(float(r["w"]) - float(r["h"])) <= 4:
            prst, adj = "ellipse", None
        elif radius_px > 1.0:
            prst = "roundRect"
            adj = min(50000, max(1000, round((radius_px / min_dim_px) * 100000)))
        else:
            prst, adj = "rect", None

        borders = box.get("borders") or {}
        widths = [float(borders.get(side, {}).get("w", 0.0)) for side in ("top", "right", "bottom", "left")]
        colors = [str(borders.get(side, {}).get("color", "")) for side in ("top", "right", "bottom", "left")]
        has_any = any(w >= 0.4 for w in widths)
        uniform_border = has_any and all(abs(w - widths[0]) < 0.4 for w in widths) and len(set(colors)) == 1
        uniform_hex = _hex_clean(colors[0]) if (uniform_border and colors[0]) else None
        uniform_pt = max(0.5, widths[0] * pt_per_px) if uniform_border else 0.0

        fill_hex = box.get("bg_hex")
        fill_alpha = float(box.get("bg_alpha", 1.0))
        eff_xml = _outer_shadow_xml(box.get("outer_shadow"), scale_avg)
        if fill_hex or uniform_border or eff_xml:
            shapes.append(_emu_box_sp(
                sp_id, str(box.get("name") or f"Box{sp_id}"),
                bx, by, bw, bh,
                prst=prst,
                fill_hex=fill_hex,
                fill_alpha=fill_alpha,
                border_hex=uniform_hex,
                border_pt=uniform_pt,
                adj_radius=adj,
                effect_xml=eff_xml,
            ))
            sp_id += 1

        # Law #6: partial single-side borders inset inward by half stroke width
        if has_any and not uniform_border:
            for side, sw, sc in zip(("top", "right", "bottom", "left"), widths, colors):
                if sw < 0.4 or not sc:
                    continue
                t_emu = max(6350, round(sw * scale_avg))
                half = t_emu // 2
                if side == "top":
                    lx, ly, lw, lh = bx, by + max(0, half - t_emu // 2), bw, t_emu
                elif side == "bottom":
                    lx, ly, lw, lh = bx, by + bh - t_emu, bw, t_emu
                elif side == "left":
                    lx, ly, lw, lh = bx, by, t_emu, bh
                else:
                    lx, ly, lw, lh = bx + bw - t_emu, by, t_emu, bh
                shapes.append(_emu_box_sp(
                    sp_id, f"Border-{side}-{sp_id}", lx, ly, lw, lh,
                    prst="rect", fill_hex=sc,
                ))
                sp_id += 1

    # L1 visuals (charts, diagrams, media, inline icons, optional rasterized display titles)
    for vis in dom.get("visuals", ()):
        if vis.get("layer", "content") == "content":
            _emit_pic(vis)

    # Law #9: native <a:tbl> with exact DOM-measured column widths & row heights
    for tbl in dom.get("tables", ()):
        r = tbl["rect"]
        tx = round(float(r["x"]) * scale_x)
        ty = round(float(r["y"]) * scale_y)
        tw = max(12700, round(float(r["w"]) * scale_x))
        th = max(12700, round(float(r["h"]) * scale_y))
        c_ws = [max(12700, round(float(w) * scale_x)) for w in tbl.get("col_widths_px", ())]
        r_hs = [max(127000, round(float(h) * scale_y)) for h in tbl.get("row_heights_px", ())]
        rows_data = tbl.get("rows", ())
        headers_out: list[Any] = []
        body_out: list[list[Any]] = []
        style_grid: list[list[dict[str, Any]]] = []
        for r_i, row in enumerate(rows_data):
            texts = [str(c.get("text", "")) for c in row]
            styles = [
                {
                    "fill_hex": c.get("fill_hex"),
                    "color_hex": c.get("color_hex"),
                    "bold": bool(c.get("bold")),
                    "align": _align_css_to_ooxml(str(c.get("align", "left"))),
                    "size": max(800, round(float(c.get("font_size_px", 20)) * pt_per_px * 100)),
                }
                for c in row
            ]
            if r_i == 0 and any(bool(c.get("is_header")) for c in row):
                headers_out = texts
            else:
                body_out.append(texts)
            style_grid.append(styles)
        shapes.append(_emu_table_xml(
            sp_id, tx, ty, tw, th, headers_out, body_out, t,
            col_widths_emu=c_ws or None,
            row_heights_emu=r_hs or None,
            cell_styles=style_grid or None,
        ))
        sp_id += 1

    # Law #2, #3, #4, #5, #8: decoupled zero-inset text boxes
    for txt in dom.get("texts", ()):
        r = txt["rect"]
        tx = round(float(r["x"]) * scale_x)
        ty = round(float(r["y"]) * scale_y)
        tw = max(12700, round(float(r["w"]) * scale_x))
        th = max(12700, round(float(r["h"]) * scale_y))

        raw_text = str(txt.get("text") or "")
        if not raw_text.strip():
            continue
        font_family = str(txt.get("font_family") or "")
        font_size_px = float(txt.get("font_size_px") or 24.0)
        line_height_px = float(txt.get("line_height_px") or (font_size_px * 1.25))
        lh_ratio = max(1.0, min(2.4, line_height_px / max(1.0, font_size_px)))
        ln_spc_pct = round(lh_ratio * 100000)
        align = _align_css_to_ooxml(str(txt.get("text_align") or "left"))
        writing_mode = str(txt.get("writing_mode") or "").lower()
        is_vertical_cjk = writing_mode.startswith("vertical") and has_cjk(raw_text)
        vert_attr = "eaVert" if is_vertical_cjk else None
        is_single_line = bool(txt.get("is_single_line")) and not is_vertical_cjk

        # Law #3: alignment-aware width buffer for single-line text (+8% CJK / +3% Latin)
        if is_single_line:
            pct = 0.08 if has_cjk(raw_text) else 0.03
            delta = round(tw * pct)
            if align == "ctr":
                tx = max(0, tx - delta // 2)
                tw = min(_SLIDE_CX - tx, tw + delta)
            elif align == "r":
                tx = max(0, tx - delta)
                tw = min(_SLIDE_CX - tx, tw + delta)
            else:
                tw = min(_SLIDE_CX - tx, tw + delta)

        runs_raw = txt.get("runs") or [{
            "text": raw_text,
            "bold": int(txt.get("font_weight") or 400) >= 600,
            "italic": str(txt.get("font_style") or "") == "italic",
            "underline": False,
            "color_hex": txt.get("color_hex") or t.ink_primary,
            "font_size_px": font_size_px,
            "font_family": font_family,
        }]
        runs_ooxml = []
        for rn in runs_raw:
            rtxt = str(rn.get("text") or "")
            if not rtxt:
                continue
            rfam = str(rn.get("font_family") or font_family)
            rsz = max(700, round(float(rn.get("font_size_px") or font_size_px) * pt_per_px * 100))
            runs_ooxml.append({
                "text": rtxt,
                "size": rsz,
                "bold": bool(rn.get("bold")),
                "italic": bool(rn.get("italic")),
                "underline": bool(rn.get("underline")),
                "color": _hex_clean(rn.get("color_hex") or txt.get("color_hex") or t.ink_primary),
                "font": rfam,
                "latin_font": ooxml_latin_fallback(rfam),
                "ea_font": ooxml_ea_fallback(rfam),
            })
        if not runs_ooxml:
            continue

        shapes.append(_emu_box_sp(
            sp_id, str(txt.get("node_id") or txt.get("name") or f"Text{sp_id}"),
            tx, ty, tw, th,
            paragraphs=[{"align": align, "ln_spc_pct": ln_spc_pct, "runs": runs_ooxml}],
            tx_box=True,
            valign="ctr" if is_single_line and txt.get("is_centered_badge") else "t",
            margin_l=0, margin_t=0, margin_r=0, margin_b=0,
            autofit=not is_single_line and not is_vertical_cjk,
            vert=vert_attr,
        ))
        sp_id += 1

    # L2 overlay visuals (freehand callouts, seals, xarrows) above content
    for vis in dom.get("visuals", ()):
        if vis.get("layer") == "overlay":
            _emit_pic(vis)

    return shapes, bg_hex


# ---------------------------------------------------------------------------
# Public API: write_editable_pptx_deck (Path A DOM Parity + Path B Fallback)
# ---------------------------------------------------------------------------

def _parse_col_weights(template: str, count: int) -> list[float]:
    import re as _re
    if not template or count <= 0:
        return [1.0] * max(1, count)
    fr_vals = _re.findall(r"([0-9.]+)\s*fr", template)
    if len(fr_vals) == count:
        return [max(0.2, float(v)) for v in fr_vals]
    return [1.0] * count


def _fallback_block_weight(block: dict[str, Any]) -> float:
    bt = str(block.get("type", "card")).lower()
    if bt in ("chart", "diagram", "table", "media"):
        return 2.4
    if bt in ("grid", "row"):
        children = list(block.get("items") or block.get("blocks") or ())
        if children and all(str(c.get("type", "")).lower() == "metric_card" for c in children):
            return 0.72  # realistic compact KPI row vs tall card/chart row
        if children and any(str(c.get("type", "")).lower() in ("chart", "diagram", "table", "media") for c in children):
            return 2.3
        return 1.6
    if bt in ("badge", "callout", "alert", "metric_card"):
        return 0.72
    return 1.0


def write_editable_pptx_deck(
    spec: dict[str, Any],
    out_path: Path | str,
    *,
    asset_pngs: dict[tuple[int, str], bytes] | None = None,
    dom_slides: Sequence[dict[str, Any]] | None = None,
    theme: ThemeTokens | str | None = None,
    title: str | None = None,
    validate: bool = True,
) -> Path:
    """Write a native editable DrawingML OOXML .pptx deck.

    When ``dom_slides`` (from ``composer.dom_bridge``) is supplied, uses Master
    DOM-Measured Parity v2 (zero-drift coordinates, zero-inset decoupled text,
    single-weight faux-bold shield, eaVert vertical CJK, polar outer shadows).
    Otherwise runs the improved pure-stdlib browserless fallback solver.
    """
    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    t = theme if isinstance(theme, ThemeTokens) else get_theme(theme or str(spec.get("theme") or "apple-minimal"))
    doc_title = str(title or spec.get("title") or "IconCraft Presentation")
    is_ir = isinstance(spec.get("pages"), list)
    is_deck = isinstance(spec.get("slides"), list) or is_ir
    if is_ir:
        raw_slides = list(spec["pages"])
    elif isinstance(spec.get("slides"), list):
        raw_slides = list(spec["slides"])
    else:
        raw_slides = [spec]
    if not raw_slides:
        raise ValueError("write_editable_pptx_deck requires at least one slide or page")

    asset_map = asset_pngs or {}
    overrides = _base_overrides()
    sld_ids_xml: list[str] = []
    pres_rels_list: list[str] = [
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>',
    ]
    archive_entries: list[tuple[str, bytes]] = []
    media_counter_box = [0]

    # Fixed 1920px coordinate base (matches slide-16x9 preset: exact 6350 EMU/px!)
    px_to_emu = _SLIDE_CX / 1920.0
    margin_x = int(72 * px_to_emu)
    content_w = _SLIDE_CX - 2 * margin_x
    header_top = int(48 * px_to_emu)
    footer_y = _SLIDE_CY - int(62 * px_to_emu)
    ea_body = ooxml_ea_fallback(t.font_body)
    ea_head = ooxml_ea_fallback(getattr(t, "font_heading", "") or t.font_display)
    latin_body = ooxml_latin_fallback(t.font_body)
    latin_head = ooxml_latin_fallback(getattr(t, "font_heading", "") or t.font_display)

    slide_count = len(dom_slides) if dom_slides else len(raw_slides)
    for s_idx in range(1, slide_count + 1):
        sl = raw_slides[s_idx - 1] if (s_idx - 1) < len(raw_slides) else {}
        sl_header = sl.get("header") if isinstance(sl.get("header"), dict) else {}
        sl_title = str(sl.get("title") or sl_header.get("title") or doc_title or f"Slide {s_idx}")
        notes = str(sl.get("speaker_notes") or sl.get("notes") or "").strip()

        srels: list[str] = [
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>',
        ]
        rel_seq_box = [2]

        dom_data = dom_slides[s_idx - 1] if (dom_slides and (s_idx - 1) < len(dom_slides)) else None
        if dom_data is not None:
            shapes, bg_hex = _render_dom_slide_shapes(
                dom_data, t,
                srels=srels,
                archive_entries=archive_entries,
                media_counter_box=media_counter_box,
                rel_seq_box=rel_seq_box,
            )
        else:
            # Path B: improved pure-stdlib browserless fallback
            sl_eyebrow = str(sl.get("eyebrow") or sl_header.get("eyebrow") or spec.get("eyebrow") or "")
            sl_sub = str(sl.get("subtitle") or sl_header.get("subtitle") or "")
            sl_badge = str(sl.get("badge") or sl_header.get("badge") or (f"{s_idx:02d} / {slide_count:02d}" if is_deck else ""))
            sl_footer = str(sl.get("footer") or spec.get("footer") or doc_title)
            bg_hex = _hex_clean(t.canvas_bg, "FFFFFF")
            sp_id = 2
            shapes = []

            y_cursor = header_top
            if sl_eyebrow:
                shapes.append(_emu_box_sp(
                    sp_id, "Eyebrow", margin_x, y_cursor, int(content_w * 0.78), int(26 * px_to_emu),
                    paragraphs=[{"text": sl_eyebrow.upper(), "size": 950, "bold": True, "color": t.ink_muted_on_canvas, "latin_font": latin_body, "ea_font": ea_body, "ln_spc_pct": 120000}],
                    tx_box=True, margin_emu=0,
                ))
                sp_id += 1
                y_cursor += int(26 * px_to_emu)
            shapes.append(_emu_box_sp(
                sp_id, "Title", margin_x, y_cursor, int(content_w * 0.80), int(62 * px_to_emu),
                paragraphs=[{"text": sl_title, "size": 2700, "bold": True, "color": t.ink_primary, "font": getattr(t, "font_heading", "") or t.font_display, "latin_font": latin_head, "ea_font": ea_head, "ln_spc_pct": 118000}],
                tx_box=True, margin_emu=0, autofit=True,
            ))
            sp_id += 1
            y_cursor += int(62 * px_to_emu)
            if sl_sub:
                shapes.append(_emu_box_sp(
                    sp_id, "Subtitle", margin_x, y_cursor, int(content_w * 0.82), int(34 * px_to_emu),
                    paragraphs=[{"text": sl_sub, "size": 1250, "color": t.ink_secondary, "latin_font": latin_body, "ea_font": ea_body, "ln_spc_pct": 135000}],
                    tx_box=True, margin_emu=0, autofit=True,
                ))
                sp_id += 1
                y_cursor += int(34 * px_to_emu)
            if sl_badge:
                bw_b = int(170 * px_to_emu)
                shapes.append(_emu_box_sp(
                    sp_id, "Badge", _SLIDE_CX - margin_x - bw_b, header_top + int(10 * px_to_emu), bw_b, int(40 * px_to_emu),
                    prst="roundRect", fill_hex=t.surface_tinted, border_hex=t.border_hairline, adj_radius=50000,
                    paragraphs=[{"text": sl_badge, "size": 1000, "bold": True, "color": t.brand_primary, "align": "ctr", "latin_font": latin_body, "ea_font": ea_body}],
                    valign="ctr", margin_emu=25400,
                ))
                sp_id += 1

            y_cursor += int(14 * px_to_emu)
            shapes.append(_emu_box_sp(sp_id, "HeaderRule", margin_x, y_cursor, content_w, 12700, fill_hex=t.border_hairline))
            sp_id += 1
            content_top = y_cursor + int(24 * px_to_emu)
            content_h = max(int(180 * px_to_emu), footer_y - int(20 * px_to_emu) - content_top)

            def _render_editable_block(block: dict[str, Any], bx: int, by: int, bw: int, bh: int, path_key: str) -> None:
                nonlocal sp_id
                btype = str(block.get("type", "card")).lower()
                gap = int(block.get("gap", 22) * px_to_emu)

                if btype in ("grid", "row"):
                    children = list(block.get("items") or block.get("blocks") or [])
                    if not children:
                        return
                    if btype == "row":
                        weights = _parse_col_weights(str(block.get("template", "")), len(children))
                    else:
                        cols = max(1, int(block.get("columns", len(children))))
                        weights = [1.0] * cols
                    cols_n = len(weights)
                    rows_n = (len(children) + cols_n - 1) // cols_n
                    cell_h = max(int(60 * px_to_emu), (bh - gap * (rows_n - 1)) // rows_n)
                    total_w = sum(weights)
                    usable_w = max(12700, bw - gap * (cols_n - 1))
                    for idx_c, ch in enumerate(children):
                        r_i, c_i = divmod(idx_c, cols_n)
                        cw = int(usable_w * (weights[c_i] / total_w))
                        cx_pos = bx + sum(int(usable_w * (weights[k] / total_w)) + gap for k in range(c_i))
                        cy_pos = by + r_i * (cell_h + gap)
                        _render_editable_block(ch, cx_pos, cy_pos, cw, cell_h, f"{path_key}.{idx_c}")
                    return

                if btype == "metric_card":
                    delta = str(block.get("delta", ""))
                    dv = str(block.get("delta_variant", "positive"))
                    dcol = t.semantic_positive if dv == "positive" else (t.semantic_danger if dv == "negative" else t.ink_secondary)
                    paras: list[dict[str, Any]] = [
                        {"text": str(block.get("label", "")), "size": 1050, "bold": True, "color": t.ink_muted_on_canvas, "space_after": 400, "latin_font": latin_body, "ea_font": ea_body},
                        {"text": str(block.get("value", "")), "size": 2600, "bold": True, "color": t.ink_primary, "space_after": 300, "latin_font": latin_head, "ea_font": ea_head},
                    ]
                    if delta:
                        paras.append({"text": delta, "size": 1050, "bold": True, "color": dcol, "space_after": 200, "latin_font": latin_body, "ea_font": ea_body})
                    if block.get("caption"):
                        paras.append({"text": str(block["caption"]), "size": 950, "color": t.ink_secondary, "latin_font": latin_body, "ea_font": ea_body})
                    shapes.append(_emu_box_sp(
                        sp_id, f"KPI-{path_key}", bx, by, bw, bh,
                        prst="roundRect", fill_hex=t.surface_bg, border_hex=t.border_hairline, adj_radius=12000,
                        paragraphs=paras, valign="ctr", margin_emu=int(20 * px_to_emu), autofit=True,
                    ))
                    sp_id += 1
                    return

                if btype in ("card", "magic_card", "bento_card"):
                    paras = []
                    if block.get("eyebrow"):
                        paras.append({"text": str(block["eyebrow"]).upper(), "size": 900, "bold": True, "color": t.brand_primary, "space_after": 300, "latin_font": latin_body, "ea_font": ea_body})
                    if block.get("title"):
                        paras.append({"text": str(block["title"]), "size": 1450, "bold": True, "color": t.ink_primary, "space_after": 400, "font": getattr(t, "font_heading", "") or t.font_display, "latin_font": latin_head, "ea_font": ea_head})
                    if block.get("metric"):
                        paras.append({"text": str(block["metric"]), "size": 2200, "bold": True, "color": t.brand_primary, "space_after": 300, "latin_font": latin_head, "ea_font": ea_head})
                    if block.get("description"):
                        paras.append({"text": _strip_html(str(block["description"])), "size": 1000, "color": t.ink_muted_on_canvas, "space_after": 300, "ln_spc_pct": 135000, "latin_font": latin_body, "ea_font": ea_body})
                    if block.get("body"):
                        paras.append({"text": _strip_html(str(block["body"])), "size": 1150, "color": t.ink_secondary, "space_after": 300, "ln_spc_pct": 140000, "latin_font": latin_body, "ea_font": ea_body})
                    if block.get("footer"):
                        paras.append({"text": str(block["footer"]), "size": 900, "color": t.ink_muted_on_canvas, "latin_font": latin_body, "ea_font": ea_body})
                    border_c = t.brand_primary if btype == "magic_card" else t.border_hairline
                    shapes.append(_emu_box_sp(
                        sp_id, f"Card-{path_key}", bx, by, bw, bh,
                        prst="roundRect", fill_hex=t.surface_bg, border_hex=border_c,
                        border_pt=1.1 if btype == "magic_card" else 0.75, adj_radius=10000,
                        paragraphs=paras if not isinstance(block.get("blocks"), list) else paras[:2],
                        margin_emu=int(22 * px_to_emu), autofit=True,
                    ))
                    sp_id += 1
                    sub_blocks = block.get("blocks")
                    if isinstance(sub_blocks, list) and sub_blocks:
                        sub_top = by + int(70 * px_to_emu)
                        sub_h = max(int(50 * px_to_emu), bh - int(90 * px_to_emu))
                        step_h = max(int(36 * px_to_emu), (sub_h - gap * (len(sub_blocks) - 1)) // len(sub_blocks))
                        for si, sb in enumerate(sub_blocks):
                            _render_editable_block(
                                sb, bx + int(20 * px_to_emu), sub_top + si * (step_h + gap),
                                max(12700, bw - int(40 * px_to_emu)), step_h, f"{path_key}.{si}",
                            )
                    return

                if btype in ("callout", "alert"):
                    accent = t.brand_primary
                    if block.get("variant") == "warning":
                        accent = t.semantic_warning
                    elif block.get("variant") in ("danger", "error"):
                        accent = t.semantic_danger
                    elif block.get("variant") in ("success", "positive"):
                        accent = t.semantic_positive
                    paras = []
                    if block.get("title"):
                        paras.append({"text": str(block["title"]), "size": 1250, "bold": True, "color": t.ink_primary, "space_after": 300, "latin_font": latin_head, "ea_font": ea_head})
                    if block.get("body"):
                        paras.append({"text": _strip_html(str(block["body"])), "size": 1100, "color": t.ink_secondary, "ln_spc_pct": 140000, "latin_font": latin_body, "ea_font": ea_body})
                    shapes.append(_emu_box_sp(
                        sp_id, f"Callout-{path_key}", bx, by, bw, bh,
                        prst="roundRect", fill_hex=t.surface_tinted, border_hex=t.border_hairline, adj_radius=6000,
                        paragraphs=paras, margin_emu=int(24 * px_to_emu), valign="ctr", autofit=True,
                    ))
                    sp_id += 1
                    shapes.append(_emu_box_sp(sp_id, f"Accent-{path_key}", bx, by, int(6 * px_to_emu), bh, fill_hex=accent))
                    sp_id += 1
                    return

                if btype == "display_title":
                    paras = []
                    if block.get("eyebrow"):
                        paras.append({"text": str(block["eyebrow"]).upper(), "size": 1000, "bold": True, "color": t.brand_primary, "space_after": 300, "latin_font": latin_body, "ea_font": ea_body})
                    paras.append({"text": str(block.get("text", block.get("title", ""))), "size": 3400, "bold": True, "color": t.ink_primary, "space_after": 300, "font": t.font_display, "latin_font": latin_head, "ea_font": ea_head})
                    if block.get("subtitle"):
                        paras.append({"text": str(block["subtitle"]), "size": 1400, "color": t.ink_secondary, "latin_font": latin_body, "ea_font": ea_body})
                    shapes.append(_emu_box_sp(sp_id, f"Display-{path_key}", bx, by, bw, bh, paragraphs=paras, tx_box=True, valign="ctr", autofit=True))
                    sp_id += 1
                    return

                if btype == "badge":
                    shapes.append(_emu_box_sp(
                        sp_id, f"Badge-{path_key}", bx, by, min(bw, int(300 * px_to_emu)), min(bh, int(44 * px_to_emu)),
                        prst="roundRect", fill_hex=t.surface_tinted, border_hex=t.brand_primary, adj_radius=50000,
                        paragraphs=[{"text": str(block.get("text", "")), "size": 1000, "bold": True, "color": t.brand_primary, "align": "ctr", "latin_font": latin_body, "ea_font": ea_body}],
                        valign="ctr",
                    ))
                    sp_id += 1
                    return

                if btype == "table":
                    shapes.append(_emu_table_xml(
                        sp_id, bx, by, bw, bh,
                        list(block.get("headers", ())),
                        list(block.get("rows", ())),
                        t,
                    ))
                    sp_id += 1
                    return

                if btype in ("steps", "timeline"):
                    items = list(block.get("steps") or block.get("items") or ())
                    if not items:
                        return
                    row_h_s = max(int(48 * px_to_emu), (bh - gap * (len(items) - 1)) // len(items))
                    for idx_s, it in enumerate(items):
                        sy = by + idx_s * (row_h_s + gap)
                        badge_sz = min(row_h_s, int(40 * px_to_emu))
                        shapes.append(_emu_box_sp(
                            sp_id, f"StepNum-{path_key}.{idx_s}", bx, sy + (row_h_s - badge_sz) // 2, badge_sz, badge_sz,
                            prst="ellipse", fill_hex=t.brand_primary,
                            paragraphs=[{"text": str(it.get("step") or it.get("date") or idx_s + 1)[:4], "size": 950, "bold": True, "color": t.ink_on_accent, "align": "ctr", "latin_font": latin_body, "ea_font": ea_body}],
                            valign="ctr", margin_emu=0,
                        ))
                        sp_id += 1
                        paras = [{"text": str(it.get("title", "")), "size": 1200, "bold": True, "color": t.ink_primary, "space_after": 150, "latin_font": latin_head, "ea_font": ea_head}]
                        sb_text = str(it.get("body", it.get("desc", "")))
                        if sb_text:
                            paras.append({"text": _strip_html(sb_text), "size": 1050, "color": t.ink_secondary, "ln_spc_pct": 135000, "latin_font": latin_body, "ea_font": ea_body})
                        shapes.append(_emu_box_sp(
                            sp_id, f"StepBody-{path_key}.{idx_s}", bx + badge_sz + int(18 * px_to_emu), sy,
                            max(12700, bw - badge_sz - int(18 * px_to_emu)), row_h_s,
                            paragraphs=paras, tx_box=True, valign="ctr", margin_emu=0, autofit=True,
                        ))
                        sp_id += 1
                    return

                if btype == "terminal":
                    shapes.append(_emu_box_sp(
                        sp_id, f"Term-{path_key}", bx, by, bw, bh,
                        prst="roundRect", fill_hex="0F172A", border_hex="334155", adj_radius=8000,
                        paragraphs=[
                            {"text": str(block.get("title", "terminal")), "size": 950, "bold": True, "color": "94A3B8", "space_after": 300, "latin_font": "Consolas", "ea_font": ea_body},
                            {"text": str(block.get("code", "")), "size": 1000, "color": "E2E8F0", "latin_font": "Consolas", "ea_font": ea_body},
                        ],
                        margin_emu=int(20 * px_to_emu), autofit=True,
                    ))
                    sp_id += 1
                    return

                if btype in ("chart", "diagram", "shape", "media"):
                    png_bytes = asset_map.get((s_idx, path_key))
                    if png_bytes:
                        media_counter_box[0] += 1
                        mname = f"asset{media_counter_box[0]}.png"
                        rid = f"rId{rel_seq_box[0]}"
                        rel_seq_box[0] += 1
                        srels.append(
                            f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/{mname}"/>'
                        )
                        archive_entries.append((f"ppt/media/{mname}", png_bytes))
                        shapes.append(_emu_pic_xml(sp_id, f"{btype}-{path_key}", rid, bx, by, bw, bh))
                        sp_id += 1
                    else:
                        label = str(block.get("title") or block.get("caption") or block.get("chart") or block.get("shape") or block.get("media") or btype)
                        shapes.append(_emu_box_sp(
                            sp_id, f"Visual-{path_key}", bx, by, bw, bh,
                            prst="roundRect", fill_hex=t.surface_tinted, border_hex=t.brand_primary, dashed=True, adj_radius=8000,
                            paragraphs=[
                                {"text": f"[{btype.upper()}]", "size": 1000, "bold": True, "color": t.brand_primary, "align": "ctr", "space_after": 200},
                                {"text": label, "size": 1150, "color": t.ink_secondary, "align": "ctr", "ea_font": ea_body},
                            ],
                            valign="ctr",
                        ))
                        sp_id += 1
                    return

                raw_txt = _strip_html(str(block.get("html") or block.get("text") or block.get("body") or block.get("title") or block.get("caption") or btype))
                if btype in ("prose", "html"):
                    shapes.append(_emu_box_sp(
                        sp_id, f"Prose-{path_key}", bx, by, bw, bh,
                        paragraphs=[{"text": raw_txt, "size": 1150, "color": t.ink_primary, "ln_spc_pct": 150000, "latin_font": latin_body, "ea_font": ea_body}],
                        tx_box=True, autofit=True,
                    ))
                else:
                    shapes.append(_emu_box_sp(
                        sp_id, f"Block-{path_key}", bx, by, bw, bh,
                        prst="roundRect", fill_hex=t.surface_bg, border_hex=t.border_hairline, adj_radius=8000,
                        paragraphs=[{"text": raw_txt, "size": 1100, "color": t.ink_secondary, "ea_font": ea_body}],
                        valign="ctr", autofit=True,
                    ))
                sp_id += 1

            # Collect blocks from either legacy slide["blocks"] or IR v4 page["layers"]["L1_slots"]
            blocks = list(sl.get("blocks", ()))
            if not blocks and isinstance(sl.get("layers"), dict):
                l1 = sl["layers"].get("L1_slots") or {}
                for slot_items in l1.values():
                    if isinstance(slot_items, list):
                        blocks.extend(slot_items)

            if blocks:
                b_gap = int(24 * px_to_emu)
                weights = [_fallback_block_weight(b) for b in blocks]
                total_wt = sum(weights)
                usable_h = max(int(90 * px_to_emu), content_h - b_gap * (len(blocks) - 1))
                cur_y = content_top
                for bi, blk in enumerate(blocks):
                    bh = int(usable_h * (weights[bi] / total_wt))
                    _render_editable_block(blk, margin_x, cur_y, content_w, bh, str(bi))
                    cur_y += bh + b_gap

            shapes.append(_emu_box_sp(sp_id, "FooterRule", margin_x, footer_y, content_w, 12700, fill_hex=t.border_hairline))
            sp_id += 1
            shapes.append(_emu_box_sp(
                sp_id, "FooterLeft", margin_x, footer_y + int(10 * px_to_emu), int(content_w * 0.72), int(28 * px_to_emu),
                paragraphs=[{"text": sl_footer, "size": 950, "color": t.ink_muted_on_canvas, "latin_font": latin_body, "ea_font": ea_body}],
                tx_box=True, margin_emu=0,
            ))
            sp_id += 1
            shapes.append(_emu_box_sp(
                sp_id, "FooterRight", margin_x + int(content_w * 0.72), footer_y + int(10 * px_to_emu), int(content_w * 0.28), int(28 * px_to_emu),
                paragraphs=[{"text": "IconCraft v4.0 Editable OOXML", "size": 950, "color": t.ink_muted_on_canvas, "align": "r", "latin_font": latin_body, "ea_font": ea_body}],
                tx_box=True, margin_emu=0,
            ))
            sp_id += 1

        pres_rid = f"rId{s_idx + 1}"
        sld_ids_xml.append(f'<p:sldId id="{255 + s_idx}" r:id="{pres_rid}"/>')
        pres_rels_list.append(
            f'<Relationship Id="{pres_rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{s_idx}.xml"/>'
        )
        overrides.append(f'<Override PartName="/ppt/slides/slide{s_idx}.xml" ContentType="{_CT_SLIDE}"/>')
        if notes:
            n_rid = f"rId{rel_seq_box[0]}"
            rel_seq_box[0] += 1
            srels.append(
                f'<Relationship Id="{n_rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide{s_idx}.xml"/>'
            )
            overrides.append(f'<Override PartName="/ppt/notesSlides/notesSlide{s_idx}.xml" ContentType="{_CT_NOTES}"/>')
            nxml = _notes_xml(s_idx, notes)
            nrels = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                f'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="../slides/slide{s_idx}.xml"/>'
                "</Relationships>"
            )
            ET.fromstring(nxml)
            archive_entries.append((f"ppt/notesSlides/notesSlide{s_idx}.xml", nxml.encode("utf8")))
            archive_entries.append((f"ppt/notesSlides/_rels/notesSlide{s_idx}.xml.rels", nrels.encode("utf8")))

        sxml = _wrap_slide_xml(shapes, bg_hex=bg_hex)
        ET.fromstring(sxml)
        srels_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(srels)
            + "</Relationships>"
        )
        archive_entries.append((f"ppt/slides/slide{s_idx}.xml", sxml.encode("utf8")))
        archive_entries.append((f"ppt/slides/_rels/slide{s_idx}.xml.rels", srels_xml.encode("utf8")))

    theme_rid = f"rId{slide_count + 2}"
    pres_rels_list.append(
        f'<Relationship Id="{theme_rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>'
    )
    return _write_archive(
        dest,
        overrides=overrides,
        sld_ids_xml=sld_ids_xml,
        pres_rels_list=pres_rels_list,
        theme_obj=t,
        slide_entries=archive_entries,
        validate=validate,
    )


__all__ = ["write_editable_pptx_deck", "write_pptx_deck"]
