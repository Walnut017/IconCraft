"""Pure-stdlib ECMA-376 strict validator for IconCraft OOXML .pptx archives."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
import posixpath
import re
from typing import Any
import xml.etree.ElementTree as ET
import zipfile

_CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
_RELS_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
_P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
_A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

_REQUIRED_PARTS: tuple[str, ...] = (
    "[Content_Types].xml",
    "_rels/.rels",
    "ppt/presentation.xml",
    "ppt/_rels/presentation.xml.rels",
    "ppt/slideMasters/slideMaster1.xml",
    "ppt/slideLayouts/slideLayout1.xml",
    "ppt/theme/theme1.xml",
)

_EXPECTED_CONTENT_TYPES: dict[str, str] = {
    "/ppt/presentation.xml": "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml",
    "/ppt/slideMasters/slideMaster1.xml": "application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml",
    "/ppt/slideLayouts/slideLayout1.xml": "application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml",
    "/ppt/theme/theme1.xml": "application/vnd.openxmlformats-officedocument.theme+xml",
}

_HEX6_RE = re.compile(r"^[0-9A-Fa-f]{6}$")
_RPR_FILL_TAGS = frozenset({
    f"{{{_A_NS}}}noFill",
    f"{{{_A_NS}}}solidFill",
    f"{{{_A_NS}}}gradFill",
    f"{{{_A_NS}}}blipFill",
    f"{{{_A_NS}}}pattFill",
    f"{{{_A_NS}}}grpFill",
})
_RPR_FONT_TAGS = frozenset({
    f"{{{_A_NS}}}latin",
    f"{{{_A_NS}}}ea",
    f"{{{_A_NS}}}cs",
})
_MASTER_ORDER = (
    f"{{{_P_NS}}}cSld",
    f"{{{_P_NS}}}clrMap",
    f"{{{_P_NS}}}sldLayoutIdLst",
    f"{{{_P_NS}}}txStyles",
)


@dataclass
class OoxmlValidationReport:
    ok: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _rels_base_dir(rels_member: str) -> str:
    """Return the owning package directory for a .rels file (e.g. ppt/slides/_rels/slide1.xml.rels -> ppt/slides)."""
    if rels_member == "_rels/.rels":
        return ""
    parent = posixpath.dirname(rels_member)
    if parent.endswith("/_rels"):
        return parent[:-6]
    if parent == "_rels":
        return ""
    return parent


def _resolve_rel_target(rels_member: str, target: str) -> str:
    cleaned = target.replace("\\", "/")
    if cleaned.startswith("/"):
        return posixpath.normpath(cleaned.lstrip("/"))
    base = _rels_base_dir(rels_member)
    joined = posixpath.join(base, cleaned) if base else cleaned
    return posixpath.normpath(joined)


def _check_rpr_order(root: ET.Element, member: str, errors: list[str]) -> None:
    for rpr in root.iter(f"{{{_A_NS}}}rPr"):
        seen_font = False
        for child in rpr:
            if child.tag in _RPR_FONT_TAGS:
                seen_font = True
            elif child.tag in _RPR_FILL_TAGS and seen_font:
                errors.append(
                    f"{member}: invalid <a:rPr> child order (fill {child.tag.split('}')[-1]} appears after font element)"
                )


def _check_hex_colors(root: ET.Element, member: str, errors: list[str]) -> None:
    for clr in root.iter(f"{{{_A_NS}}}srgbClr"):
        val = clr.attrib.get("val", "")
        if not _HEX6_RE.match(val):
            errors.append(f"{member}: invalid <a:srgbClr val={val!r}> (expected 6 hex chars without '#')")


def validate_pptx(pptx_path: Path | str) -> OoxmlValidationReport:
    """Strictly validate an OOXML .pptx archive using pure Python stdlib."""
    p = Path(pptx_path)
    errors: list[str] = []
    warnings: list[str] = []
    stats: dict[str, Any] = {"file": str(p), "entries": 0, "slides": 0, "shapes": 0, "pics": 0, "tables": 0}

    if not p.is_file():
        return OoxmlValidationReport(ok=False, errors=[f"PPTX file not found: {p}"], stats=stats)

    try:
        zf = zipfile.ZipFile(p, "r")
    except zipfile.BadZipFile as exc:
        return OoxmlValidationReport(ok=False, errors=[f"Invalid ZIP archive: {exc}"], stats=stats)

    with zf:
        names = zf.namelist()
        name_set = set(names)
        stats["entries"] = len(names)

        for req in _REQUIRED_PARTS:
            if req not in name_set:
                errors.append(f"Missing required OOXML part: {req}")

        parsed: dict[str, ET.Element] = {}
        for name in names:
            if name.endswith((".xml", ".rels")):
                try:
                    raw = zf.read(name)
                    parsed[name] = ET.fromstring(raw)
                except ET.ParseError as exc:
                    errors.append(f"{name}: XML parse error: {exc}")

        # 1. [Content_Types].xml checks
        ct_root = parsed.get("[Content_Types].xml")
        if ct_root is not None:
            overrides: dict[str, str] = {}
            for ov in ct_root.findall(f"{{{_CT_NS}}}Override"):
                pn = ov.attrib.get("PartName", "")
                ct = ov.attrib.get("ContentType", "")
                overrides[pn] = ct
                if "openxmlformats-package.slideLayout+xml" in ct:
                    errors.append(
                        f"[Content_Types].xml: wrong ContentType '{ct}' for {pn} "
                        "(must be openxmlformats-officedocument.presentationml.slideLayout+xml)"
                    )
                if "openxmlformats-package.slideMaster+xml" in ct:
                    errors.append(
                        f"[Content_Types].xml: wrong ContentType '{ct}' for {pn} "
                        "(must be openxmlformats-officedocument.presentationml.slideMaster+xml)"
                    )
            for part_name, expected_ct in _EXPECTED_CONTENT_TYPES.items():
                actual_ct = overrides.get(part_name)
                if actual_ct != expected_ct:
                    errors.append(
                        f"[Content_Types].xml: expected {part_name} -> {expected_ct!r}, got {actual_ct!r}"
                    )
            for slide_name in sorted(n for n in name_set if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)):
                pn = "/" + slide_name
                expected_slide_ct = "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"
                if overrides.get(pn) != expected_slide_ct:
                    errors.append(
                        f"[Content_Types].xml: expected {pn} -> {expected_slide_ct!r}, got {overrides.get(pn)!r}"
                    )

        # 2. Validate every .rels target exists
        for rels_name, rels_root in sorted(parsed.items()):
            if not rels_name.endswith(".rels"):
                continue
            for rel in rels_root.findall(f"{{{_RELS_NS}}}Relationship"):
                mode = rel.attrib.get("TargetMode", "")
                if mode.lower() == "external":
                    warnings.append(f"{rels_name}: external relationship target {rel.attrib.get('Target', '')!r}")
                    continue
                target = rel.attrib.get("Target", "")
                resolved = _resolve_rel_target(rels_name, target)
                if resolved not in name_set:
                    errors.append(f"{rels_name}: dangling relationship Target={target!r} (resolved {resolved!r})")

        # 3. presentation.xml checks
        pres_root = parsed.get("ppt/presentation.xml")
        if pres_root is not None:
            if pres_root.find(f"{{{_P_NS}}}defaultTextStyle") is None:
                errors.append("ppt/presentation.xml: missing <p:defaultTextStyle>")
            sld_sz = pres_root.find(f"{{{_P_NS}}}sldSz")
            if sld_sz is None:
                errors.append("ppt/presentation.xml: missing <p:sldSz>")
            else:
                try:
                    cx = int(sld_sz.attrib.get("cx", "0"))
                    cy = int(sld_sz.attrib.get("cy", "0"))
                    if cx <= 0 or cy <= 0:
                        errors.append(f"ppt/presentation.xml: non-positive sldSz ({cx}x{cy})")
                    stats["slide_size_emu"] = [cx, cy]
                except ValueError:
                    errors.append("ppt/presentation.xml: invalid integer attributes in <p:sldSz>")

        # 4. slideMaster1.xml checks
        master_root = parsed.get("ppt/slideMasters/slideMaster1.xml")
        if master_root is not None:
            if master_root.find(f"{{{_P_NS}}}clrMap") is None:
                errors.append("ppt/slideMasters/slideMaster1.xml: missing required <p:clrMap>")
            layout_lst = master_root.find(f"{{{_P_NS}}}sldLayoutIdLst")
            if layout_lst is None or layout_lst.find(f"{{{_P_NS}}}sldLayoutId") is None:
                errors.append("ppt/slideMasters/slideMaster1.xml: missing <p:sldLayoutIdLst> referencing slideLayout1")
            else:
                master_rels = parsed.get("ppt/slideMasters/_rels/slideMaster1.xml.rels")
                rel_targets = {}
                if master_rels is not None:
                    for rel in master_rels.findall(f"{{{_RELS_NS}}}Relationship"):
                        rel_targets[rel.attrib.get("Id", "")] = _resolve_rel_target(
                            "ppt/slideMasters/_rels/slideMaster1.xml.rels", rel.attrib.get("Target", "")
                        )
                linked = {
                    rel_targets.get(el.attrib.get(f"{{{_R_NS}}}id", ""), "")
                    for el in layout_lst.findall(f"{{{_P_NS}}}sldLayoutId")
                }
                if "ppt/slideLayouts/slideLayout1.xml" not in linked:
                    errors.append("ppt/slideMasters/slideMaster1.xml: <p:sldLayoutIdLst> does not reference slideLayout1.xml")
            present_order = [ch.tag for ch in master_root if ch.tag in _MASTER_ORDER]
            expected_order = [t for t in _MASTER_ORDER if t in present_order]
            if present_order != expected_order:
                errors.append(
                    f"ppt/slideMasters/slideMaster1.xml: invalid ECMA-376 child order {[t.split('}')[-1] for t in present_order]}"
                )

        # 5. Slide-level checks
        slide_names = sorted(n for n in name_set if re.fullmatch(r"ppt/slides/slide\d+\.xml", n))
        stats["slides"] = len(slide_names)
        if not slide_names:
            errors.append("Presentation contains zero slides")

        for sname in slide_names:
            sroot = parsed.get(sname)
            if sroot is None:
                continue
            if sroot.find(f"{{{_P_NS}}}clrMapOvr") is None:
                errors.append(f"{sname}: missing <p:clrMapOvr>")
            seen_ids: set[int] = set()
            for cnv in sroot.iter(f"{{{_P_NS}}}cNvPr"):
                raw_id = cnv.attrib.get("id", "")
                try:
                    nid = int(raw_id)
                except ValueError:
                    errors.append(f"{sname}: non-integer cNvPr id={raw_id!r}")
                    continue
                if nid in seen_ids:
                    errors.append(f"{sname}: duplicate shape cNvPr id={nid}")
                seen_ids.add(nid)

            sp_tree = sroot.find(f".//{{{_P_NS}}}spTree")
            if sp_tree is not None:
                for child in sp_tree:
                    local = child.tag.split("}")[-1]
                    if local in ("sp", "pic", "cxnSp"):
                        if local == "sp":
                            stats["shapes"] += 1
                        elif local == "pic":
                            stats["pics"] += 1
                        ext = child.find(f".//{{{_A_NS}}}xfrm/{{{_A_NS}}}ext")
                        if ext is not None:
                            try:
                                cx = int(ext.attrib.get("cx", "0"))
                                cy = int(ext.attrib.get("cy", "0"))
                                if cx <= 0 or cy <= 0:
                                    errors.append(f"{sname}: {local} has non-positive extent ({cx}x{cy})")
                            except ValueError:
                                errors.append(f"{sname}: {local} has invalid integer extent")
                    elif local == "graphicFrame":
                        if child.find(f".//{{{_A_NS}}}tbl") is not None:
                            stats["tables"] += 1
                        ext = child.find(f".//{{{_P_NS}}}xfrm/{{{_A_NS}}}ext")
                        if ext is not None:
                            try:
                                cx = int(ext.attrib.get("cx", "0"))
                                cy = int(ext.attrib.get("cy", "0"))
                                if cx <= 0 or cy <= 0:
                                    errors.append(f"{sname}: graphicFrame has non-positive extent ({cx}x{cy})")
                            except ValueError:
                                errors.append(f"{sname}: graphicFrame has invalid integer extent")

            _check_hex_colors(sroot, sname, errors)
            _check_rpr_order(sroot, sname, errors)

    return OoxmlValidationReport(ok=not errors, errors=errors, warnings=warnings, stats=stats)


__all__ = ["OoxmlValidationReport", "validate_pptx"]
