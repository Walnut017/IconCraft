"""Fault-tolerant external SVG sanitizer producing strict validate_svg_v2-compliant assets."""
from __future__ import annotations

from collections import Counter
import re
import xml.etree.ElementTree as ET

from ..catalog import NS, Problem, validate_svg_v2

_ALLOWED_TAGS_ICON = {
    "svg", "g", "path", "circle", "ellipse", "rect", "line", "polyline", "polygon",
    "defs", "clipPath", "mask", "linearGradient", "radialGradient", "stop",
}
_ALLOWED_TAGS_SHAPE = _ALLOWED_TAGS_ICON | {
    "pattern", "filter", "feGaussianBlur", "feDropShadow", "feOffset",
    "feColorMatrix", "feMerge", "feMergeNode", "feTurbulence", "feComponentTransfer", "feFuncA",
}
_ALLOWED_ATTRS = {
    "viewBox", "width", "height", "x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "r", "rx", "ry",
    "fx", "fy", "fr", "d", "points", "transform", "opacity", "fill-opacity", "stroke-opacity",
    "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-dasharray", "stroke-dashoffset",
    "stroke-miterlimit", "fill-rule", "clip-rule", "gradientUnits", "gradientTransform",
    "patternUnits", "spreadMethod", "offset", "stop-opacity", "filterUnits", "stdDeviation", "flood-opacity",
    "in", "in2", "result", "dx", "dy", "type", "values", "slope", "baseFrequency", "numOctaves",
    "stitchTiles", "seed", "marker-end", "marker-start", "maskUnits", "clipPathUnits",
    "preserveAspectRatio", "vector-effect", "id", "fill", "stroke", "color", "flood-color",
    "stop-color", "clip-path", "mask", "filter", "href", "data-ic-shape", "data-ic-asset",
    "data-ic-primitive", "data-ic-media",
}
_PAINT_ATTRS = {"fill", "stroke", "color", "flood-color", "stop-color"}
_DROP_SUBTREES = {"script", "foreignObject", "title", "desc", "metadata", "style", "iframe", "object", "embed", "image"}
_NEUTRAL_COLORS = {"#000", "#000000", "#111", "#111111", "#222", "#222222", "#333", "#333333", "black", "#1f2937", "#0f172a"}
_HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_STYLE_CLASS_RE = re.compile(r"\.([a-zA-Z0-9_-]+)\s*\{([^}]*)\}")
_SAFE_ATTR_VAL_RE = re.compile(r"^[a-zA-Z0-9 _.,%()+-]+$")
_LOCAL_URL_RE = re.compile(r"^url\(#([A-Za-z0-9_-]+)\)$")
_XLINK_HREF = "{http://www.w3.org/1999/xlink}href"
_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_NAMED_HEX = {
    "black": "#000000",
    "white": "#FFFFFF",
    "red": "#DC2626",
    "green": "#16A34A",
    "blue": "#2563EB",
    "gray": "#64748B",
    "grey": "#64748B",
    "orange": "#EA580C",
    "yellow": "#EAB308",
    "purple": "#7C3AED",
    "cyan": "#0891B2",
    "pink": "#DB2777",
}


def _normalize_hex(val: str) -> str | None:
    s = val.strip().lower()
    if s in _NAMED_HEX:
        return _NAMED_HEX[s]
    if _HEX_RE.fullmatch(s):
        if len(s) == 4:
            return "#" + "".join(c * 2 for c in s[1:]).upper()
        return s.upper()
    m = re.fullmatch(r"rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", s)
    if m:
        r, g, b = (max(0, min(255, int(m.group(i)))) for i in (1, 2, 3))
        return f"#{r:02X}{g:02X}{b:02X}"
    return None


def _parse_inline_style(style_str: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for item in style_str.split(";"):
        if ":" not in item:
            continue
        k, v = item.split(":", 1)
        k = k.strip().lower()
        v = re.sub(r"\s*!important\s*$", "", v.strip(), flags=re.I)
        if k and v:
            out[k] = v
    return out


def _extract_class_styles(raw_svg: str) -> dict[str, dict[str, str]]:
    """Inline simple CSS class rules from Figma/Illustrator <style> tags before stripping <style>."""
    styles: dict[str, dict[str, str]] = {}
    for sm in re.finditer(r"(?is)<style\b[^>]*>(.*?)</style>", raw_svg):
        body = re.sub(r"/\*.*?\*/", "", sm.group(1), flags=re.S)
        for cm in _STYLE_CLASS_RE.finditer(body):
            cls_name = cm.group(1)
            decls = _parse_inline_style(cm.group(2))
            if decls:
                styles.setdefault(cls_name, {}).update(decls)
    return styles


def sanitize_svg_for_vault(
    raw_svg: str,
    *,
    mode: str = "icon",
    preserve_colors: bool = False,
    provenance_attr: tuple[str, str] | None = None,
    max_bytes: int = 500_000,
) -> tuple[str, dict]:
    """Sanitize real-world external SVG (Figma/Illustrator/Iconify/SVG repo) into strict IconCraft SVG v2.

    Returns ``(clean_svg_str, meta_dict)`` with dominant colors and normalized ``viewBox``.
    """
    if not isinstance(raw_svg, str) or not raw_svg.strip():
        raise Problem("INVALID_SVG", "empty SVG input")
    if len(raw_svg.encode("utf8")) > max_bytes:
        raise Problem("INVALID_SVG", f"SVG exceeds {max_bytes} byte limit")
    # Reject DTD/entity declarations to block XXE or billion-laughs payloads outright
    if re.search(r"<!DOCTYPE|<!ENTITY", raw_svg, re.I):
        raise Problem("INVALID_SVG", "DOCTYPE/ENTITY declarations are forbidden")

    class_styles = _extract_class_styles(raw_svg)
    cleaned_raw = re.sub(r"<\?xml.*?\?>", "", raw_svg, flags=re.S)
    cleaned_raw = re.sub(r"<!--.*?-->", "", cleaned_raw, flags=re.S).strip()
    cleaned_raw = re.sub(r"(?is)<style\b[^>]*>.*?</style>", "", cleaned_raw)
    cleaned_raw = re.sub(r"<!\[CDATA\[.*?\]\]>", "", cleaned_raw, flags=re.S)

    try:
        root = ET.fromstring(cleaned_raw)
    except ET.ParseError as exc:
        raise Problem("INVALID_SVG", f"XML parse error: {exc}") from exc

    if root.tag not in ("svg", NS + "svg"):
        raise Problem("INVALID_SVG", "Root element must be <svg>")

    allow_defs = mode != "icon" or any(
        tok in cleaned_raw for tok in ("<defs", "<clipPath", "<mask", "<linearGradient", "<radialGradient", "<filter")
    )
    allowed_tags = _ALLOWED_TAGS_ICON if mode == "icon" else _ALLOWED_TAGS_SHAPE
    color_counts: Counter[str] = Counter()
    seen_ids: set[str] = set()

    def _clean_paint(val: str, attr_name: str) -> str | None:
        v = val.strip()
        if v.lower() in ("none", "currentcolor"):
            return "none" if v.lower() == "none" else "currentColor"
        lm = _LOCAL_URL_RE.fullmatch(v)
        if lm:
            return v if allow_defs else None
        if re.search(r"https?://|url\s*\(", v, re.I):
            return None
        hex_c = _normalize_hex(v)
        if hex_c:
            if mode == "icon" and not preserve_colors:
                # Flatten solid dark/neutral fills/strokes to currentColor; keep light whites only on masks/shapes
                if v.lower() in _NEUTRAL_COLORS or attr_name in ("stroke", "fill"):
                    color_counts[hex_c] += 1
                    return "currentColor"
            color_counts[hex_c] += 1
            return hex_c
        if re.fullmatch(r"rgba?\([\d., ]+\)", v, re.ASCII):
            return v
        return None

    def _walk(el: ET.Element, depth: int = 0) -> None:
        if depth > 64:
            raise Problem("INVALID_SVG", "SVG nesting depth exceeded")
        tag = el.tag.removeprefix(NS)
        el.tag = tag
        el.tail = None
        if tag not in ("text", "tspan"):
            el.text = None

        # Merge CSS class rules & inline style="" into explicit presentation attributes
        cls_attr = el.get("class", "")
        style_decls: dict[str, str] = {}
        for cname in cls_attr.split():
            if cname in class_styles:
                style_decls.update(class_styles[cname])
        if el.get("style"):
            style_decls.update(_parse_inline_style(el.get("style", "")))

        new_attrs: dict[str, str] = {}
        for k, v in list(el.attrib.items()):
            lk = k.split("}", 1)[-1] if "}" in k and k != _XLINK_HREF else k
            if lk.lower().startswith("on"):
                continue
            if k == _XLINK_HREF or lk == "href":
                if tag in ("linearGradient", "radialGradient") and v.startswith("#") and _ID_RE.fullmatch(v[1:]):
                    new_attrs["href"] = v
                continue
            if lk in ("class", "style", "xmlns") or lk.startswith(("xmlns:", "xml:", "inkscape:", "sodipodi:")):
                continue
            if lk == "id":
                safe_id = re.sub(r"[^A-Za-z0-9_-]", "-", v).strip("-")
                if safe_id and safe_id not in seen_ids:
                    seen_ids.add(safe_id)
                    new_attrs["id"] = safe_id
                continue
            if lk in _PAINT_ATTRS:
                cv = _clean_paint(v, lk)
                if cv is not None:
                    new_attrs[lk] = cv
                continue
            if lk in _ALLOWED_ATTRS and _SAFE_ATTR_VAL_RE.fullmatch(v.strip()) and "url(" not in v.lower():
                new_attrs[lk] = v.strip()

        for sk, sv in style_decls.items():
            if sk in _PAINT_ATTRS and sk not in new_attrs:
                cv = _clean_paint(sv, sk)
                if cv is not None:
                    new_attrs[sk] = cv
            elif sk in _ALLOWED_ATTRS and sk not in new_attrs and _SAFE_ATTR_VAL_RE.fullmatch(sv) and "url(" not in sv.lower():
                new_attrs[sk] = sv

        # Guarantee explicit coordinates on <linearGradient> (IC010 compliance)
        if tag == "linearGradient":
            new_attrs.setdefault("x1", "0%")
            new_attrs.setdefault("y1", "0%")
            new_attrs.setdefault("x2", "100%")
            new_attrs.setdefault("y2", "0%")

        el.attrib.clear()
        el.attrib.update(new_attrs)

        # Recurse children, dropping disallowed or dangerous subtrees
        keep_children: list[ET.Element] = []
        for child in list(el):
            ctag = child.tag.removeprefix(NS)
            if ctag in _DROP_SUBTREES or ctag not in allowed_tags:
                continue
            _walk(child, depth + 1)
            keep_children.append(child)
        el[:] = keep_children

    _walk(root, 0)

    # Normalize viewBox (infer from width/height if missing)
    vb_raw = root.get("viewBox", "").replace(",", " ").strip()
    if vb_raw:
        parts = [float(x) for x in vb_raw.split()]
    else:
        def _num(s: str | None) -> float:
            if not s:
                return 0.0
            m = re.match(r"^\s*([0-9.]+)", s)
            return float(m.group(1)) if m else 0.0
        w = _num(root.get("width")) or 24.0
        h = _num(root.get("height")) or 24.0
        parts = [0.0, 0.0, w, h]
    if len(parts) != 4 or parts[2] <= 0 or parts[3] <= 0 or any(abs(x) >= 1e6 for x in parts):
        raise Problem("INVALID_SVG", f"Invalid SVG viewBox: {parts}")
    vb_norm = " ".join(f"{n:g}" for n in parts)
    root.set("viewBox", vb_norm)
    root.set("width", f"{parts[2]:g}")
    root.set("height", f"{parts[3]:g}")
    root.set("xmlns", NS[1:-1])

    # Drop dangling local url(#missing) / href="#missing" references so validate_svg_v2 always succeeds
    for node in root.iter():
        for k, v in list(node.attrib.items()):
            lm = _LOCAL_URL_RE.fullmatch(v)
            if lm and lm.group(1) not in seen_ids:
                del node.attrib[k]
            elif k == "href" and v.startswith("#") and v[1:] not in seen_ids:
                del node.attrib[k]

    if provenance_attr:
        root.set(provenance_attr[0], provenance_attr[1])

    # Check non-empty geometry
    shape_tags = {"path", "circle", "ellipse", "rect", "line", "polyline", "polygon"}
    if not any(el.tag in shape_tags for el in root.iter()):
        raise Problem("INVALID_SVG", "SVG contains no geometric shapes after sanitization")

    out = ET.tostring(root, encoding="unicode")
    validate_svg_v2(out, allow_defs=allow_defs)
    top_colors = [c for c, _ in color_counts.most_common(4) if c not in ("#FFFFFF", "#000000")]
    meta = {
        "viewBox": vb_norm,
        "width": parts[2],
        "height": parts[3],
        "dominant_colors": top_colors,
        "default_primary": top_colors[0] if top_colors else "#2563EB",
        "default_secondary": top_colors[1] if len(top_colors) > 1 else "#7C3AED",
        "bytes": len(out.encode("utf8")),
    }
    return out, meta


__all__ = ["sanitize_svg_for_vault"]
