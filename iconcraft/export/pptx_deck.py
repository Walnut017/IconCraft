"""Pure-Python OOXML widescreen 16:9 multi-slide PPTX writer (stdlib zipfile only)."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape as _xml_escape
import zipfile

from ..tokens.serialize import pptx_theme
from ..tokens.system import ThemeTokens, get_theme

_SLIDE_CX = 12192000  # 13.333 inches (16:9 widescreen)
_SLIDE_CY = 6858000   # 7.5 inches


def _slide_xml(slide_idx: int, *, rel_id: str, title: str) -> str:
    safe_title = _xml_escape(title or f"Slide {slide_idx}")
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        "<p:cSld><p:spTree>"
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        "<p:pic>"
        f'<p:nvPicPr><p:cNvPr id="2" name="{safe_title}"/><p:cNvPicPr>'
        '<a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
        "<p:blipFill>"
        f'<a:blip r:embed="{rel_id}"/>'
        "<a:stretch><a:fillRect/></a:stretch>"
        "</p:blipFill>"
        "<p:spPr>"
        f'<a:xfrm><a:off x="0" y="0"/><a:ext cx="{_SLIDE_CX}" cy="{_SLIDE_CY}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        "</p:spPr>"
        "</p:pic>"
        "</p:spTree></p:cSld></p:sld>"
    )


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
        "<p:sp><p:nvSpPr><p:cNvPr id=\"2\" name=\"Notes\"/><p:cNvSpPr><a:spLocks noGrp=\"1\"/></p:cNvSpPr>"
        "<p:nvPr><p:ph type=\"body\" idx=\"1\"/></p:nvPr></p:nvSpPr><p:spPr/>"
        f'<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr lang="zh-CN"/><a:t>{safe}</a:t></a:r></a:p></p:txBody>'
        "</p:sp></p:spTree></p:cSld></p:notes>"
    )


def write_pptx_deck(
    slides: Sequence[dict[str, Any]],
    out_path: Path | str,
    *,
    theme: ThemeTokens | str | None = None,
    title: str = "IconCraft Presentation",
) -> Path:
    """Write a valid multi-slide 16:9 OOXML .pptx archive from rendered PNG slide images."""
    if not slides:
        raise ValueError("write_pptx_deck requires at least one slide")
    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    t = theme if isinstance(theme, ThemeTokens) else get_theme(theme or "apple-minimal")

    overrides: list[str] = [
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>',
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-package.slideLayout+xml"/>',
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-package.slideMaster+xml"/>',
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>',
    ]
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
        overrides.append(
            f'<Override PartName="/ppt/slides/slide{idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        )

        sxml = _slide_xml(idx, rel_id="rId2", title=sl_title)
        ET.fromstring(sxml)
        srels = [
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>',
            f'<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image{idx}.png"/>',
        ]
        if notes:
            srels.append(
                f'<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide{idx}.xml"/>'
            )
            overrides.append(
                f'<Override PartName="/ppt/notesSlides/notesSlide{idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/>'
            )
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

    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="png" ContentType="image/png"/>'
        + "".join(overrides)
        + "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
        "</Relationships>"
    )
    pres_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        f'<p:sldIdLst>{"".join(sld_ids_xml)}</p:sldIdLst>'
        f'<p:sldSz cx="{_SLIDE_CX}" cy="{_SLIDE_CY}" type="screen16x9"/>'
        '<p:notesSz cx="6858000" cy="9144000"/></p:presentation>'
    )
    pres_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(pres_rels_list)
        + "</Relationships>"
    )
    layout_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">'
        '<p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        "<p:grpSpPr/></p:spTree></p:cSld></p:sldLayout>"
    )
    layout_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
        "</Relationships>"
    )
    master_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        "<p:grpSpPr/></p:spTree></p:cSld>"
        "<p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>"
    )
    master_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
        "</Relationships>"
    )
    theme_xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + pptx_theme(t)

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

    return dest


def _hex_clean(color: str, fallback: str = "FFFFFF") -> str:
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
    border_hex: str | None = None,
    border_pt: float = 0.75,
    dashed: bool = False,
    paragraphs: Sequence[dict[str, Any]] = (),
    tx_box: bool = False,
    valign: str = "t",
    adj_radius: int | None = None,
    margin_emu: int = 91440,
) -> str:
    safe_name = _xml_escape(name[:64] or f"Shape{sp_id}")
    cx = max(12700, int(cx))
    cy = max(12700, int(cy))
    av_xml = f'<a:gd name="adj" fmla="val {adj_radius}"/>' if adj_radius is not None else ""
    fill_xml = f'<a:solidFill><a:srgbClr val="{_hex_clean(fill_hex)}"/></a:solidFill>' if fill_hex else "<a:noFill/>"
    if border_hex:
        w_emu = max(6350, int(round(border_pt * 12700)))
        dash_xml = '<a:prstDash val="dash"/>' if dashed else ""
        ln_xml = f'<a:ln w="{w_emu}"><a:solidFill><a:srgbClr val="{_hex_clean(border_hex)}"/></a:solidFill>{dash_xml}</a:ln>'
    else:
        ln_xml = "<a:ln><a:noFill/></a:ln>"

    nv_sp_pr = '<p:cNvSpPr txBox="1"/>' if tx_box else "<p:cNvSpPr/>"
    para_xml_parts: list[str] = []
    for p in paragraphs:
        align = p.get("align", "l")
        space_after = int(p.get("space_after", 0))
        p_pr = f'<a:pPr algn="{align}">' + (f'<a:spcAft><a:spcPts val="{space_after}"/></a:spcAft>' if space_after else "") + "</a:pPr>"
        runs = p.get("runs")
        if runs is None:
            runs = [{
                "text": str(p.get("text", "")),
                "size": int(p.get("size", 1100)),
                "bold": bool(p.get("bold", False)),
                "color": p.get("color", "1E293B"),
                "font": p.get("font"),
            }]
        r_parts: list[str] = []
        for r in runs:
            txt = str(r.get("text", ""))
            if not txt:
                continue
            sz = int(r.get("size", 1100))
            b_attr = ' b="1"' if r.get("bold") else ""
            col = _hex_clean(r.get("color", "1E293B"), "1E293B")
            font_xml = f'<a:latin typeface="{_xml_escape(str(r["font"]))}"/><a:ea typeface="{_xml_escape(str(r["font"]))}"/>' if r.get("font") else ""
            for line_idx, line in enumerate(txt.splitlines() or [""]):
                if line_idx > 0:
                    r_parts.append("<a:br/>")
                r_parts.append(
                    f'<a:r><a:rPr lang="zh-CN" sz="{sz}"{b_attr}>'
                    f'<a:solidFill><a:srgbClr val="{col}"/></a:solidFill>{font_xml}</a:rPr>'
                    f'<a:t>{_xml_escape(line)}</a:t></a:r>'
                )
        if not r_parts:
            r_parts.append('<a:endParaRPr lang="zh-CN"/>')
        para_xml_parts.append(f"<a:p>{p_pr}{''.join(r_parts)}</a:p>")

    tx_xml = ""
    if para_xml_parts:
        tx_xml = (
            "<p:txBody>"
            f'<a:bodyPr wrap="square" lIns="{margin_emu}" tIns="{margin_emu}" rIns="{margin_emu}" bIns="{margin_emu}" anchor="{valign}"/>'
            "<a:lstStyle/>"
            + "".join(para_xml_parts)
            + "</p:txBody>"
        )

    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="{safe_name}"/>{nv_sp_pr}<p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{int(x)}" y="{int(y)}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        f'<a:prstGeom prst="{prst}"><a:avLst>{av_xml}</a:avLst></a:prstGeom>{fill_xml}{ln_xml}</p:spPr>'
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
) -> str:
    cols = max(len(headers), max((len(r) for r in rows), default=1), 1)
    total_rows = max(1, (1 if headers else 0) + len(rows))
    col_w = max(12700, cx // cols)
    row_h = max(254000, min(520000, cy // total_rows))
    actual_cy = row_h * total_rows
    bcol = _hex_clean(t.border_hairline, "CBD5E1")
    hdr_fill = _hex_clean(t.surface_tinted, "F1F5F9")
    alt_fill = _hex_clean(t.surface_bg, "FFFFFF")
    zebra_fill = _hex_clean(t.canvas_bg, "F8FAFC")
    ink = _hex_clean(t.ink_primary, "0F172A")
    ink2 = _hex_clean(t.ink_secondary, "334155")

    def _cell(val: Any, *, fill: str, color: str, bold: bool, sz: int) -> str:
        ln = f'<a:solidFill><a:srgbClr val="{bcol}"/></a:solidFill>'
        return (
            "<a:tc>"
            f'<a:txBody><a:bodyPr wrap="square" lIns="76200" tIns="38100" rIns="76200" bIns="38100" anchor="ctr"/><a:lstStyle/>'
            f'<a:p><a:r><a:rPr lang="zh-CN" sz="{sz}"{" b=\"1\"" if bold else ""}>'
            f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill></a:rPr>'
            f'<a:t>{_xml_escape(str(val))}</a:t></a:r></a:p></a:txBody>'
            f'<a:tcPr><a:lnL w="6350">{ln}</a:lnL><a:lnR w="6350">{ln}</a:lnR>'
            f'<a:lnT w="6350">{ln}</a:lnT><a:lnB w="6350">{ln}</a:lnB>'
            f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill></a:tcPr>'
            "</a:tc>"
        )

    grid_xml = "".join(f'<a:gridCol w="{col_w}"/>' for _ in range(cols))
    tr_parts: list[str] = []
    if headers:
        cells = [_cell(headers[i] if i < len(headers) else "", fill=hdr_fill, color=ink, bold=True, sz=1000) for i in range(cols)]
        tr_parts.append(f'<a:tr h="{row_h}">{"".join(cells)}</a:tr>')
    for ri, row in enumerate(rows):
        rf = alt_fill if ri % 2 == 0 else zebra_fill
        cells = [_cell(row[i] if i < len(row) else "", fill=rf, color=ink2, bold=False, sz=950) for i in range(cols)]
        tr_parts.append(f'<a:tr h="{row_h}">{"".join(cells)}</a:tr>')

    return (
        "<p:graphicFrame>"
        f'<p:nvGraphicFramePr><p:cNvPr id="{sp_id}" name="Table{sp_id}"/><p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
        f'<p:xfrm><a:off x="{int(x)}" y="{int(y)}"/><a:ext cx="{int(col_w * cols)}" cy="{int(actual_cy)}"/></p:xfrm>'
        '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">'
        f'<a:tbl><a:tblPr firstRow="1" bandRow="1"/><a:tblGrid>{grid_xml}</a:tblGrid>{"".join(tr_parts)}</a:tbl>'
        "</a:graphicData></a:graphic></p:graphicFrame>"
    )


def _emu_pic_xml(sp_id: int, name: str, rel_id: str, x: int, y: int, cx: int, cy: int) -> str:
    return (
        "<p:pic>"
        f'<p:nvPicPr><p:cNvPr id="{sp_id}" name="{_xml_escape(name)}"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
        f'<p:blipFill><a:blip r:embed="{rel_id}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
        f'<p:spPr><a:xfrm><a:off x="{int(x)}" y="{int(y)}"/><a:ext cx="{max(12700, int(cx))}" cy="{max(12700, int(cy))}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'
    )


def _parse_col_weights(template: str, count: int) -> list[float]:
    import re as _re
    if not template or count <= 0:
        return [1.0] * max(1, count)
    # Match simple "1.2fr 1fr" or "2fr 1fr" patterns
    fr_vals = _re.findall(r"([0-9.]+)\s*fr", template)
    if len(fr_vals) == count:
        nums = [max(0.2, float(v)) for v in fr_vals]
        return nums
    return [1.0] * count


def write_editable_pptx_deck(
    spec: dict[str, Any],
    out_path: Path | str,
    *,
    asset_pngs: dict[tuple[int, str], bytes] | None = None,
    theme: ThemeTokens | str | None = None,
    title: str | None = None,
) -> Path:
    """Write a native editable DrawingML OOXML .pptx deck (text boxes, cards, KPIs, tables, notes, PNG visuals)."""
    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    t = theme if isinstance(theme, ThemeTokens) else get_theme(theme or str(spec.get("theme") or "apple-minimal"))
    doc_title = str(title or spec.get("title") or "IconCraft Presentation")
    is_deck = isinstance(spec.get("slides"), list)
    raw_slides = list(spec["slides"]) if is_deck else [spec]
    if not raw_slides:
        raise ValueError("write_editable_pptx_deck requires at least one slide or page")

    asset_map = asset_pngs or {}
    overrides: list[str] = [
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>',
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-package.slideLayout+xml"/>',
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-package.slideMaster+xml"/>',
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>',
    ]
    sld_ids_xml: list[str] = []
    pres_rels_list: list[str] = [
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>',
    ]
    archive_entries: list[tuple[str, bytes]] = []
    media_counter = 0

    px_to_emu = _SLIDE_CX / 1280.0
    margin_x = int(52 * px_to_emu)
    content_w = _SLIDE_CX - 2 * margin_x
    header_top = int(34 * px_to_emu)
    footer_y = _SLIDE_CY - int(46 * px_to_emu)

    for s_idx, sl in enumerate(raw_slides, 1):
        sl_title = str(sl.get("title") or doc_title or f"Slide {s_idx}")
        sl_eyebrow = str(sl.get("eyebrow") or spec.get("eyebrow") or "")
        sl_sub = str(sl.get("subtitle") or "")
        sl_badge = str(sl.get("badge") or (f"{s_idx:02d} / {len(raw_slides):02d}" if is_deck else ""))
        sl_footer = str(sl.get("footer") or spec.get("footer") or doc_title)
        notes = str(sl.get("notes") or "").strip()

        sp_id = 2
        shapes: list[str] = []
        srels: list[str] = [
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>',
        ]
        rel_seq = 2

        # Header
        y_cursor = header_top
        if sl_eyebrow:
            shapes.append(_emu_box_sp(
                sp_id, "Eyebrow", margin_x, y_cursor, int(content_w * 0.78), int(22 * px_to_emu),
                paragraphs=[{"text": sl_eyebrow.upper(), "size": 950, "bold": True, "color": t.ink_muted_on_canvas}],
                tx_box=True, margin_emu=0,
            ))
            sp_id += 1
            y_cursor += int(20 * px_to_emu)
        shapes.append(_emu_box_sp(
            sp_id, "Title", margin_x, y_cursor, int(content_w * 0.80), int(42 * px_to_emu),
            paragraphs=[{"text": sl_title, "size": 2400, "bold": True, "color": t.ink_primary}],
            tx_box=True, margin_emu=0,
        ))
        sp_id += 1
        y_cursor += int(42 * px_to_emu)
        if sl_sub:
            shapes.append(_emu_box_sp(
                sp_id, "Subtitle", margin_x, y_cursor, int(content_w * 0.82), int(24 * px_to_emu),
                paragraphs=[{"text": sl_sub, "size": 1150, "color": t.ink_secondary}],
                tx_box=True, margin_emu=0,
            ))
            sp_id += 1
            y_cursor += int(24 * px_to_emu)
        if sl_badge:
            bw = int(124 * px_to_emu)
            shapes.append(_emu_box_sp(
                sp_id, "Badge", _SLIDE_CX - margin_x - bw, header_top + int(8 * px_to_emu), bw, int(28 * px_to_emu),
                prst="roundRect", fill_hex=t.surface_tinted, border_hex=t.border_hairline, adj_radius=50000,
                paragraphs=[{"text": sl_badge, "size": 950, "bold": True, "color": t.brand_primary, "align": "ctr"}],
                valign="ctr", margin_emu=25400,
            ))
            sp_id += 1

        y_cursor += int(8 * px_to_emu)
        shapes.append(_emu_box_sp(
            sp_id, "HeaderRule", margin_x, y_cursor, content_w, 12700,
            fill_hex=t.border_hairline,
        ))
        sp_id += 1
        content_top = y_cursor + int(16 * px_to_emu)
        content_h = max(int(120 * px_to_emu), footer_y - int(12 * px_to_emu) - content_top)

        def _render_editable_block(block: dict[str, Any], bx: int, by: int, bw: int, bh: int, path_key: str) -> None:
            nonlocal sp_id, media_counter, rel_seq
            btype = str(block.get("type", "card")).lower()
            gap = int(block.get("gap", 16) * px_to_emu)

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
                cell_h = max(int(40 * px_to_emu), (bh - gap * (rows_n - 1)) // rows_n)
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
                    {"text": str(block.get("label", "")), "size": 1000, "bold": True, "color": t.ink_muted_on_canvas, "space_after": 600},
                    {"text": str(block.get("value", "")), "size": 2600, "bold": True, "color": t.ink_primary, "space_after": 400},
                ]
                if delta:
                    paras.append({"text": delta, "size": 1000, "bold": True, "color": dcol, "space_after": 200})
                if block.get("caption"):
                    paras.append({"text": str(block["caption"]), "size": 900, "color": t.ink_secondary})
                shapes.append(_emu_box_sp(
                    sp_id, f"KPI-{path_key}", bx, by, bw, bh,
                    prst="roundRect", fill_hex=t.surface_bg, border_hex=t.border_hairline, adj_radius=12000,
                    paragraphs=paras, valign="ctr", margin_emu=int(16 * px_to_emu),
                ))
                sp_id += 1
                return

            if btype in ("card", "magic_card", "bento_card"):
                paras = []
                if block.get("eyebrow"):
                    paras.append({"text": str(block["eyebrow"]).upper(), "size": 850, "bold": True, "color": t.brand_primary, "space_after": 300})
                if block.get("title"):
                    paras.append({"text": str(block["title"]), "size": 1350, "bold": True, "color": t.ink_primary, "space_after": 400})
                if block.get("metric"):
                    paras.append({"text": str(block["metric"]), "size": 2000, "bold": True, "color": t.brand_primary, "space_after": 300})
                if block.get("description"):
                    paras.append({"text": _strip_html(str(block["description"])), "size": 950, "color": t.ink_muted_on_canvas, "space_after": 300})
                if block.get("body"):
                    paras.append({"text": _strip_html(str(block["body"])), "size": 1050, "color": t.ink_secondary, "space_after": 300})
                if block.get("footer"):
                    paras.append({"text": str(block["footer"]), "size": 850, "color": t.ink_muted_on_canvas})
                border_c = t.brand_primary if btype == "magic_card" else t.border_hairline
                shapes.append(_emu_box_sp(
                    sp_id, f"Card-{path_key}", bx, by, bw, bh,
                    prst="roundRect", fill_hex=t.surface_bg, border_hex=border_c,
                    border_pt=1.1 if btype == "magic_card" else 0.75, adj_radius=10000,
                    paragraphs=paras if not isinstance(block.get("blocks"), list) else paras[:2],
                    margin_emu=int(16 * px_to_emu),
                ))
                sp_id += 1
                sub_blocks = block.get("blocks")
                if isinstance(sub_blocks, list) and sub_blocks:
                    sub_top = by + int(48 * px_to_emu)
                    sub_h = max(int(36 * px_to_emu), bh - int(60 * px_to_emu))
                    step_h = max(int(24 * px_to_emu), (sub_h - gap * (len(sub_blocks) - 1)) // len(sub_blocks))
                    for si, sb in enumerate(sub_blocks):
                        _render_editable_block(
                            sb, bx + int(14 * px_to_emu), sub_top + si * (step_h + gap),
                            max(12700, bw - int(28 * px_to_emu)), step_h, f"{path_key}.{si}",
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
                    paras.append({"text": str(block["title"]), "size": 1150, "bold": True, "color": t.ink_primary, "space_after": 300})
                if block.get("body"):
                    paras.append({"text": _strip_html(str(block["body"])), "size": 1000, "color": t.ink_secondary})
                shapes.append(_emu_box_sp(
                    sp_id, f"Callout-{path_key}", bx, by, bw, bh,
                    prst="roundRect", fill_hex=t.surface_tinted, border_hex=t.border_hairline, adj_radius=6000,
                    paragraphs=paras, margin_emu=int(18 * px_to_emu), valign="ctr",
                ))
                sp_id += 1
                shapes.append(_emu_box_sp(sp_id, f"Accent-{path_key}", bx, by, int(4 * px_to_emu), bh, fill_hex=accent))
                sp_id += 1
                return

            if btype == "display_title":
                paras = []
                if block.get("eyebrow"):
                    paras.append({"text": str(block["eyebrow"]).upper(), "size": 950, "bold": True, "color": t.brand_primary, "space_after": 300})
                paras.append({"text": str(block.get("text", block.get("title", ""))), "size": 2800, "bold": True, "color": t.ink_primary, "space_after": 300})
                if block.get("subtitle"):
                    paras.append({"text": str(block["subtitle"]), "size": 1250, "color": t.ink_secondary})
                shapes.append(_emu_box_sp(sp_id, f"Display-{path_key}", bx, by, bw, bh, paragraphs=paras, tx_box=True, valign="ctr"))
                sp_id += 1
                return

            if btype == "badge":
                shapes.append(_emu_box_sp(
                    sp_id, f"Badge-{path_key}", bx, by, min(bw, int(220 * px_to_emu)), min(bh, int(30 * px_to_emu)),
                    prst="roundRect", fill_hex=t.surface_tinted, border_hex=t.brand_primary, adj_radius=50000,
                    paragraphs=[{"text": str(block.get("text", "")), "size": 950, "bold": True, "color": t.brand_primary, "align": "ctr"}],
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
                row_h_s = max(int(34 * px_to_emu), (bh - gap * (len(items) - 1)) // len(items))
                for idx_s, it in enumerate(items):
                    sy = by + idx_s * (row_h_s + gap)
                    badge_sz = min(row_h_s, int(28 * px_to_emu))
                    shapes.append(_emu_box_sp(
                        sp_id, f"StepNum-{path_key}.{idx_s}", bx, sy + (row_h_s - badge_sz) // 2, badge_sz, badge_sz,
                        prst="ellipse", fill_hex=t.brand_primary,
                        paragraphs=[{"text": str(it.get("step") or it.get("date") or idx_s + 1)[:4], "size": 900, "bold": True, "color": t.ink_on_accent, "align": "ctr"}],
                        valign="ctr", margin_emu=0,
                    ))
                    sp_id += 1
                    st_text = str(it.get("title", ""))
                    sb_text = str(it.get("body", it.get("desc", "")))
                    paras = [{"text": st_text, "size": 1100, "bold": True, "color": t.ink_primary, "space_after": 150}]
                    if sb_text:
                        paras.append({"text": _strip_html(sb_text), "size": 950, "color": t.ink_secondary})
                    shapes.append(_emu_box_sp(
                        sp_id, f"StepBody-{path_key}.{idx_s}", bx + badge_sz + int(12 * px_to_emu), sy,
                        max(12700, bw - badge_sz - int(12 * px_to_emu)), row_h_s,
                        paragraphs=paras, tx_box=True, valign="ctr", margin_emu=0,
                    ))
                    sp_id += 1
                return

            if btype == "terminal":
                shapes.append(_emu_box_sp(
                    sp_id, f"Term-{path_key}", bx, by, bw, bh,
                    prst="roundRect", fill_hex="0F172A", border_hex="334155", adj_radius=8000,
                    paragraphs=[
                        {"text": str(block.get("title", "terminal")), "size": 900, "bold": True, "color": "94A3B8", "space_after": 300},
                        {"text": str(block.get("code", "")), "size": 950, "color": "E2E8F0", "font": "Consolas"},
                    ],
                    margin_emu=int(14 * px_to_emu),
                ))
                sp_id += 1
                return

            if btype in ("chart", "diagram", "shape", "media"):
                png_bytes = asset_map.get((s_idx, path_key))
                if png_bytes:
                    media_counter += 1
                    mname = f"asset{media_counter}.png"
                    rid = f"rId{rel_seq}"
                    rel_seq += 1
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
                            {"text": f"[{btype.upper()}]", "size": 950, "bold": True, "color": t.brand_primary, "align": "ctr", "space_after": 200},
                            {"text": label, "size": 1100, "color": t.ink_secondary, "align": "ctr"},
                        ],
                        valign="ctr",
                    ))
                    sp_id += 1
                return

            if btype in ("prose", "html"):
                raw_txt = _strip_html(str(block.get("html") or block.get("text") or ""))
                shapes.append(_emu_box_sp(
                    sp_id, f"Prose-{path_key}", bx, by, bw, bh,
                    paragraphs=[{"text": raw_txt, "size": 1050, "color": t.ink_primary}],
                    tx_box=True,
                ))
                sp_id += 1
                return

            # Graceful fallback for comparison / browser_frame / custom blocks
            fallback_txt = str(block.get("title") or block.get("caption") or block.get("text") or btype)
            shapes.append(_emu_box_sp(
                sp_id, f"Block-{path_key}", bx, by, bw, bh,
                prst="roundRect", fill_hex=t.surface_bg, border_hex=t.border_hairline, adj_radius=8000,
                paragraphs=[{"text": fallback_txt, "size": 1050, "color": t.ink_secondary}],
                valign="ctr",
            ))
            sp_id += 1

        blocks = list(sl.get("blocks", ()))
        if blocks:
            b_gap = int(16 * px_to_emu)
            weights: list[float] = []
            for b in blocks:
                bt = str(b.get("type", "card")).lower()
                if bt in ("chart", "diagram", "table", "media"):
                    weights.append(2.1)
                elif bt in ("grid", "row"):
                    weights.append(1.5)
                elif bt in ("badge", "callout", "alert"):
                    weights.append(0.7)
                else:
                    weights.append(1.0)
            total_wt = sum(weights)
            usable_h = max(int(60 * px_to_emu), content_h - b_gap * (len(blocks) - 1))
            cur_y = content_top
            for bi, blk in enumerate(blocks):
                bh = int(usable_h * (weights[bi] / total_wt))
                _render_editable_block(blk, margin_x, cur_y, content_w, bh, str(bi))
                cur_y += bh + b_gap

        # Footer
        shapes.append(_emu_box_sp(sp_id, "FooterRule", margin_x, footer_y, content_w, 12700, fill_hex=t.border_hairline))
        sp_id += 1
        shapes.append(_emu_box_sp(
            sp_id, "FooterLeft", margin_x, footer_y + int(6 * px_to_emu), int(content_w * 0.72), int(22 * px_to_emu),
            paragraphs=[{"text": sl_footer, "size": 850, "color": t.ink_muted_on_canvas}],
            tx_box=True, margin_emu=0,
        ))
        sp_id += 1
        shapes.append(_emu_box_sp(
            sp_id, "FooterRight", margin_x + int(content_w * 0.72), footer_y + int(6 * px_to_emu), int(content_w * 0.28), int(22 * px_to_emu),
            paragraphs=[{"text": "IconCraft v3.0 Editable OOXML", "size": 850, "color": t.ink_muted_on_canvas, "align": "r"}],
            tx_box=True, margin_emu=0,
        ))
        sp_id += 1

        pres_rid = f"rId{s_idx + 1}"
        sld_ids_xml.append(f'<p:sldId id="{255 + s_idx}" r:id="{pres_rid}"/>')
        pres_rels_list.append(
            f'<Relationship Id="{pres_rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{s_idx}.xml"/>'
        )
        overrides.append(
            f'<Override PartName="/ppt/slides/slide{s_idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        )
        if notes:
            n_rid = f"rId{rel_seq}"
            rel_seq += 1
            srels.append(
                f'<Relationship Id="{n_rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide{s_idx}.xml"/>'
            )
            overrides.append(
                f'<Override PartName="/ppt/notesSlides/notesSlide{s_idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/>'
            )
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

        bg_hex = _hex_clean(t.canvas_bg, "FFFFFF")
        sxml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            "<p:cSld>"
            f'<p:bg><p:bgPr><a:solidFill><a:srgbClr val="{bg_hex}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'
            "<p:spTree>"
            '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
            '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
            + "".join(shapes)
            + "</p:spTree></p:cSld></p:sld>"
        )
        ET.fromstring(sxml)
        srels_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(srels)
            + "</Relationships>"
        )
        archive_entries.append((f"ppt/slides/slide{s_idx}.xml", sxml.encode("utf8")))
        archive_entries.append((f"ppt/slides/_rels/slide{s_idx}.xml.rels", srels_xml.encode("utf8")))

    theme_rid = f"rId{len(raw_slides) + 2}"
    pres_rels_list.append(
        f'<Relationship Id="{theme_rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>'
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="png" ContentType="image/png"/>'
        + "".join(overrides)
        + "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
        "</Relationships>"
    )
    pres_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        f'<p:sldIdLst>{"".join(sld_ids_xml)}</p:sldIdLst>'
        f'<p:sldSz cx="{_SLIDE_CX}" cy="{_SLIDE_CY}" type="screen16x9"/>'
        '<p:notesSz cx="6858000" cy="9144000"/></p:presentation>'
    )
    pres_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(pres_rels_list)
        + "</Relationships>"
    )
    layout_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">'
        '<p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        "<p:grpSpPr/></p:spTree></p:cSld></p:sldLayout>"
    )
    layout_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
        "</Relationships>"
    )
    master_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        "<p:grpSpPr/></p:spTree></p:cSld>"
        "<p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>"
    )
    master_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
        "</Relationships>"
    )
    theme_xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + pptx_theme(t)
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
        for rel_name, raw_bytes in archive_entries:
            zf.writestr(rel_name, raw_bytes)
    return dest


__all__ = ["write_editable_pptx_deck", "write_pptx_deck"]
