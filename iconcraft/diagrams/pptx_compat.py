"""Native editable OOXML (.pptx) exporter for DiagramSpec v2 layouts."""
from html import escape
from pathlib import Path
from xml.etree import ElementTree as ET
import zipfile

from ..tokens.color import hex_to_srgb, luminance
from ..tokens.system import derive_theme, get_theme, mix
from .router import RoutedEdge
from .solver import DiagramLayout


def _export_diagram_pptx(pptx_path: Path, layout: DiagramLayout, routed: list[RoutedEdge], spec: dict) -> None:
    brand = spec.get("brand")
    t = derive_theme(brand, spec["style"]) if brand else get_theme(spec["style"])
    dark = luminance(hex_to_srgb(t.canvas_bg)) < 0.20

    slide_w_in = 13.3333
    slide_h_in = max(7.5, round(slide_w_in * (layout.height / layout.width), 4))
    emu_per_in = 914400
    slide_cx = int(round(slide_w_in * emu_per_in))
    slide_cy = int(round(slide_h_in * emu_per_in))
    scale_emu = slide_cx / layout.width

    def e(px: float) -> int:
        return int(round(px * scale_emu))

    shapes_xml: list[str] = []
    sp_id = 2

    shapes_xml.append(
        f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="Title"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{e(52)}" y="{e(26)}"/><a:ext cx="{e(layout.width - 104)}" cy="{e(46)}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
        f'<p:txBody><a:bodyPr wrap="square"/><a:lstStyle/><a:p><a:r><a:rPr lang="zh-CN" sz="2200" b="1">'
        f'<a:solidFill><a:srgbClr val="{t.ink_primary[1:]}"/></a:solidFill></a:rPr>'
        f'<a:t>{escape(layout.title)}</a:t></a:r></a:p></p:txBody></p:sp>'
    )
    sp_id += 1

    if layout.subtitle:
        shapes_xml.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="Subtitle"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{e(52)}" y="{e(76)}"/><a:ext cx="{e(layout.width - 104)}" cy="{e(30)}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
            f'<p:txBody><a:bodyPr wrap="square"/><a:lstStyle/><a:p><a:r><a:rPr lang="zh-CN" sz="1200">'
            f'<a:solidFill><a:srgbClr val="{t.ink_secondary[1:]}"/></a:solidFill></a:rPr>'
            f'<a:t>{escape(layout.subtitle)}</a:t></a:r></a:p></p:txBody></p:sp>'
        )
        sp_id += 1

    for c in layout.clusters:
        c_fill = mix(t.canvas_bg, t.brand_primary, 0.08 if dark else 0.05)
        c_line = mix(t.canvas_bg, t.brand_primary, 0.28)
        shapes_xml.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="Cluster_{escape(c.id)}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{e(c.x)}" y="{e(c.y)}"/><a:ext cx="{e(c.w)}" cy="{e(c.h)}"/></a:xfrm>'
            f'<a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val 4000"/></a:avLst></a:prstGeom>'
            f'<a:solidFill><a:srgbClr val="{c_fill[1:]}"/></a:solidFill>'
            f'<a:ln w="12700"><a:solidFill><a:srgbClr val="{c_line[1:]}"/></a:solidFill><a:prstDash val="dash"/></a:ln></p:spPr>'
            f'<p:txBody><a:bodyPr anchor="t" lIns="140000" tIns="90000"/><a:lstStyle/><a:p><a:r><a:rPr lang="zh-CN" sz="1050" b="1">'
            f'<a:solidFill><a:srgbClr val="{t.brand_primary[1:]}"/></a:solidFill></a:rPr>'
            f'<a:t>{escape(c.label)}</a:t></a:r></a:p></p:txBody></p:sp>'
        )
        sp_id += 1

    border_hex = mix(t.surface_bg, t.ink_primary, 0.18)[1:]
    for node in layout.nodes.values():
        if node.shape == "gradient-hero" or node.role == "primary":
            fill_xml = (
                f'<a:gradFill><a:gsLst>'
                f'<a:gs pos="0"><a:srgbClr val="{t.brand_primary[1:]}"/></a:gs>'
                f'<a:gs pos="100000"><a:srgbClr val="{t.brand_secondary[1:]}"/></a:gs>'
                f'</a:gsLst><a:lin ang="2700000" scaled="1"/></a:gradFill>'
            )
            ln_hex = t.brand_primary[1:]
            title_hex = t.ink_on_accent[1:]
            sub_hex = t.ink_on_accent[1:]
        else:
            fill_xml = f'<a:solidFill><a:srgbClr val="{t.surface_bg[1:]}"/></a:solidFill>'
            ln_hex = border_hex
            title_hex = t.ink_primary[1:]
            sub_hex = t.ink_secondary[1:]

        prst_xml = (
            '<a:prstGeom prst="octagon"><a:avLst><a:gd name="adj" fmla="val 18000"/></a:avLst></a:prstGeom>'
            if node.shape == "diamond-gate"
            else (
                '<a:prstGeom prst="flowChartTerminator"><a:avLst/></a:prstGeom>'
                if node.shape == "capsule"
                else '<a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val 10000"/></a:avLst></a:prstGeom>'
            )
        )
        sub_p = (
            f'<a:p><a:r><a:rPr lang="zh-CN" sz="1000"><a:solidFill><a:srgbClr val="{sub_hex}"/></a:solidFill></a:rPr>'
            f'<a:t>{escape(node.sublabel)}</a:t></a:r></a:p>'
            if node.sublabel
            else ""
        )
        met_p = (
            f'<a:p><a:r><a:rPr lang="zh-CN" sz="950" b="1"><a:solidFill><a:srgbClr val="{title_hex}"/></a:solidFill></a:rPr>'
            f'<a:t>{escape(node.metric)}</a:t></a:r></a:p>'
            if node.metric
            else ""
        )
        shapes_xml.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="Node_{escape(node.id)}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{e(node.x)}" y="{e(node.y)}"/><a:ext cx="{e(node.w)}" cy="{e(node.h)}"/></a:xfrm>'
            f'{prst_xml}{fill_xml}<a:ln w="12700"><a:solidFill><a:srgbClr val="{ln_hex}"/></a:solidFill></a:ln></p:spPr>'
            f'<p:txBody><a:bodyPr wrap="square" anchor="ctr" lIns="110000" rIns="110000" tIns="70000" bIns="70000"/><a:lstStyle/>'
            f'<a:p><a:r><a:rPr lang="zh-CN" sz="1200" b="1"><a:solidFill><a:srgbClr val="{title_hex}"/></a:solidFill></a:rPr>'
            f'<a:t>{escape(node.label)}</a:t></a:r></a:p>{sub_p}{met_p}</p:txBody></p:sp>'
        )
        sp_id += 1

    if layout.diagram_type == "sequence" and layout.sequence_data:
        seq = layout.sequence_data
        ll_top, ll_bot = float(seq["lifeline_top"]), float(seq["lifeline_bottom"])
        for a in seq["actors"]:
            shapes_xml.append(
                f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{sp_id}" name="Lifeline_{escape(a["id"])}"/><p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr>'
                f'<p:spPr><a:xfrm><a:off x="{e(a["cx"])}" y="{e(ll_top)}"/><a:ext cx="12700" cy="{max(12700, e(ll_bot - ll_top))}"/></a:xfrm>'
                f'<a:prstGeom prst="straightConnector1"><a:avLst/></a:prstGeom>'
                f'<a:ln w="12700"><a:solidFill><a:srgbClr val="{border_hex}"/></a:solidFill><a:prstDash val="dash"/></a:ln></p:spPr></p:cxnSp>'
            )
            sp_id += 1
        for msg in seq.get("messages", []):
            sx, dx, y = float(msg["src_x"]), float(msg["dst_x"]), float(msg["arrow_y"])
            if not msg["is_self"]:
                flip_h = ' flipH="1"' if dx < sx else ""
                shapes_xml.append(
                    f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{sp_id}" name="Msg_{msg["step"]}"/><p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr>'
                    f'<p:spPr><a:xfrm{flip_h}><a:off x="{e(min(sx, dx))}" y="{e(y)}"/><a:ext cx="{max(12700, e(abs(dx - sx)))}" cy="12700"/></a:xfrm>'
                    f'<a:prstGeom prst="straightConnector1"><a:avLst/></a:prstGeom>'
                    f'<a:ln w="19050"><a:solidFill><a:srgbClr val="{t.brand_primary[1:]}"/></a:solidFill>'
                    f'{"<a:prstDash val=\"dash\"/>" if msg["kind"] == "async" else ""}<a:tailEnd type="triangle"/></a:ln></p:spPr></p:cxnSp>'
                )
                sp_id += 1
            shapes_xml.append(
                f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="MsgLbl_{msg["step"]}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
                f'<p:spPr><a:xfrm><a:off x="{e((sx + dx) / 2 - 110)}" y="{e(y - 26)}"/><a:ext cx="{e(220)}" cy="{e(22)}"/></a:xfrm>'
                f'<a:prstGeom prst="roundRect"><a:avLst/></a:prstGeom><a:solidFill><a:srgbClr val="{t.surface_elevated[1:]}"/></a:solidFill></p:spPr>'
                f'<p:txBody><a:bodyPr anchor="ctr"/><a:lstStyle/><a:p><a:pPr algn="ctr"/><a:r><a:rPr lang="zh-CN" sz="950">'
                f'<a:solidFill><a:srgbClr val="{t.ink_primary[1:]}"/></a:solidFill></a:rPr><a:t>{escape(msg["label"])}</a:t></a:r></a:p></p:txBody></p:sp>'
            )
            sp_id += 1

    for idx, edge in enumerate(routed):
        x1, y1 = edge.start
        x2, y2 = edge.end
        off_x, off_y = e(min(x1, x2)), e(min(y1, y2))
        ext_x, ext_y = max(12700, e(abs(x2 - x1))), max(12700, e(abs(y2 - y1)))
        flip_h = ' flipH="1"' if x2 < x1 else ""
        flip_v = ' flipV="1"' if y2 < y1 else ""
        ln_col = t.brand_primary[1:] if edge.kind == "primary" else (t.accent_highlight[1:] if edge.kind == "feedback" else t.ink_secondary[1:])
        dash_xml = '<a:prstDash val="dash"/>' if edge.kind in ("feedback", "dashed") else ""
        shapes_xml.append(
            f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{sp_id}" name="Edge_{idx}"/><p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr>'
            f'<p:spPr><a:xfrm{flip_h}{flip_v}><a:off x="{off_x}" y="{off_y}"/><a:ext cx="{ext_x}" cy="{ext_y}"/></a:xfrm>'
            f'<a:prstGeom prst="bentConnector3"><a:avLst/></a:prstGeom>'
            f'<a:ln w="19050"><a:solidFill><a:srgbClr val="{ln_col}"/></a:solidFill>{dash_xml}<a:tailEnd type="triangle"/></a:ln></p:spPr></p:cxnSp>'
        )
        sp_id += 1
        if edge.label and edge.label_pos:
            lx, ly = edge.label_pos
            shapes_xml.append(
                f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="EdgePill_{idx}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
                f'<p:spPr><a:xfrm><a:off x="{e(lx - edge.label_w / 2)}" y="{e(ly - edge.label_h / 2)}"/><a:ext cx="{e(edge.label_w)}" cy="{e(edge.label_h)}"/></a:xfrm>'
                f'<a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val 50000"/></a:avLst></a:prstGeom>'
                f'<a:solidFill><a:srgbClr val="{t.surface_elevated[1:]}"/></a:solidFill>'
                f'<a:ln w="9525"><a:solidFill><a:srgbClr val="{ln_col}"/></a:solidFill></a:ln></p:spPr>'
                f'<p:txBody><a:bodyPr anchor="ctr" lIns="40000" rIns="40000" tIns="20000" bIns="20000"/><a:lstStyle/>'
                f'<a:p><a:pPr algn="ctr"/><a:r><a:rPr lang="zh-CN" sz="950" b="1"><a:solidFill><a:srgbClr val="{t.ink_primary[1:]}"/></a:solidFill></a:rPr>'
                f'<a:t>{escape(edge.label)}</a:t></a:r></a:p></p:txBody></p:sp>'
            )
            sp_id += 1

    slide_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:bg><p:bgPr>'
        f'<a:solidFill><a:srgbClr val="{t.canvas_bg[1:]}"/></a:solidFill>'
        '<a:effectLst/></p:bgPr></p:bg>'
        '<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        + "".join(shapes_xml)
        + "</p:spTree></p:cSld></p:sld>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
        '<Override PartName="/ppt/slides/slide1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-package.slideLayout+xml"/>'
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-package.slideMaster+xml"/>'
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
        "</Types>"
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
        '<p:sldIdLst><p:sldId id="256" r:id="rId2"/></p:sldIdLst>'
        f'<p:sldSz cx="{slide_cx}" cy="{slide_cy}" type="screen16x9"/>'
        '<p:notesSz cx="6858000" cy="9144000"/></p:presentation>'
    )
    pres_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>'
        "</Relationships>"
    )
    slide_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        "</Relationships>"
    )
    layout_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">'
        '<p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr/></p:spTree></p:cSld></p:sldLayout>'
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
        '<p:grpSpPr/></p:spTree></p:cSld>'
        '<p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>'
    )
    master_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
        "</Relationships>"
    )
    from ..tokens.serialize import pptx_theme

    theme_xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + pptx_theme(t)

    ET.fromstring(slide_xml)
    with zipfile.ZipFile(pptx_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("ppt/presentation.xml", pres_xml)
        zf.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
        zf.writestr("ppt/slides/slide1.xml", slide_xml)
        zf.writestr("ppt/slides/_rels/slide1.xml.rels", slide_rels)
        zf.writestr("ppt/slideLayouts/slideLayout1.xml", layout_xml)
        zf.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", layout_rels)
        zf.writestr("ppt/slideMasters/slideMaster1.xml", master_xml)
        zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", master_rels)
        zf.writestr("ppt/theme/theme1.xml", theme_xml)

