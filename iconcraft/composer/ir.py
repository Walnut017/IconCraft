"""Canonical Document IR v4 (Deck State Graph) with node IDs, L0/L1/L2 layers, and content digest."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import re
from typing import Any

from .art_directions import ART_DIRECTIONS, get_art_direction

IR_SCHEMA_VERSION = "4.0"

_TEXT_FIELDS = (
    "title", "eyebrow", "subtitle", "text", "body", "description", "caption",
    "label", "value", "delta", "metric", "footer", "code", "quote", "attribution",
    "context", "org_title", "doc_number", "main_title", "date", "addressee",
    "signoff", "chapter_num", "takeaway", "hook_headline", "sub_badge", "bottom_tag",
    "badge_text", "desc", "dim_header",
)
_PAGINATION_SUFFIX_RE = re.compile(r"(?:\s*[（(]\d+\s*/\s*\d+[)）])+\s*$")
_TAG_STRIP_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


@dataclass
class LayerNode:
    node_id: str
    role: str = "content"  # background|visual|title|content|support|decorative
    kind: str = ""
    payload: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        out = dict(self.payload)
        out["node_id"] = self.node_id
        out["role"] = self.role
        if self.kind and "kind" not in out and "type" not in out:
            out["kind"] = self.kind
        return out


@dataclass
class PageIR:
    page_id: str
    archetype: str = "legacy-stack"
    pacing_role: str = "content"
    density: str = "balanced"
    header: dict[str, str] = field(default_factory=dict)
    l0_backdrop: list[dict[str, Any]] = field(default_factory=list)
    l1_slots: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    l2_overlays: list[dict[str, Any]] = field(default_factory=list)
    footer: str = ""
    speaker_notes: str = ""
    backdrop: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "page_id": self.page_id,
            "archetype": self.archetype,
            "pacing_role": self.pacing_role,
            "density": self.density,
            "header": dict(self.header),
            "layers": {
                "L0_backdrop": list(self.l0_backdrop),
                "L1_slots": {k: list(v) for k, v in self.l1_slots.items()},
                "L2_overlays": list(self.l2_overlays),
            },
            "footer": self.footer,
            "speaker_notes": self.speaker_notes,
        }
        if self.backdrop:
            out["backdrop"] = self.backdrop
        if self.extra:
            out["options"] = dict(self.extra)
        return out


@dataclass
class DocumentIR:
    schema_version: str
    doc_id: str
    title: str
    canvas_preset: str
    theme: str
    font_mode: str | None = None
    art_direction: str | None = None
    display_font: str | None = None
    heading_font: str | None = None
    body_font: str | None = None
    brand_ref: str | None = None
    backdrop: str | None = None
    eyebrow: str = ""
    footer: str = ""
    auto_paginate: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)
    pages: list[PageIR] = field(default_factory=list)
    is_deck: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "doc_id": self.doc_id,
            "title": self.title,
            "canvas_preset": self.canvas_preset,
            "theme": self.theme,
            "font_mode": self.font_mode,
            "art_direction": self.art_direction,
            "display_font": self.display_font,
            "heading_font": self.heading_font,
            "body_font": self.body_font,
            "brand_ref": self.brand_ref,
            "backdrop": self.backdrop,
            "eyebrow": self.eyebrow,
            "footer": self.footer,
            "auto_paginate": self.auto_paginate,
            "is_deck": self.is_deck,
            "metadata": dict(self.metadata),
            "pages": [p.to_dict() for p in self.pages],
        }


def _slug(val: str, fallback: str = "doc") -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(val or "").strip()).strip("-").lower()
    return s[:48] or fallback


def _assign_node_ids(items: list[dict[str, Any]], prefix: str, default_role: str = "content") -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for idx, raw in enumerate(items):
        if not isinstance(raw, dict):
            continue
        node = dict(raw)
        if not node.get("node_id"):
            node["node_id"] = f"{prefix}_{idx:02d}"
        if not node.get("role"):
            bt = str(node.get("type") or node.get("kind") or "").lower()
            if bt in ("chart", "diagram", "media", "shape"):
                node["role"] = "visual" if default_role == "content" else default_role
            elif bt in ("display_title",):
                node["role"] = "title"
            elif bt in ("callout", "alert", "badge"):
                node["role"] = "support"
            else:
                node["role"] = default_role
        for child_key in ("items", "blocks"):
            if isinstance(node.get(child_key), list):
                sub = []
                for ci, ch in enumerate(node[child_key]):
                    if isinstance(ch, dict):
                        cdict = dict(ch)
                        if not cdict.get("node_id"):
                            cdict["node_id"] = f"{node['node_id']}_{ci:02d}"
                        sub.append(cdict)
                    else:
                        sub.append(ch)
                node[child_key] = sub
        out.append(node)
    return out


def _normalize_l0_raw(raw: Any) -> list[dict[str, Any]]:
    """Accept L0_backdrop as either a list of dicts/refs or a {media, shapes} shorthand dict."""
    if not raw:
        return []
    out: list[dict[str, Any]] = []
    if isinstance(raw, dict):
        media_items = raw.get("media") or ()
        if isinstance(media_items, str):
            media_items = (media_items,)
        for m in media_items:
            if isinstance(m, dict):
                item = dict(m)
                item.setdefault("kind", "media")
                out.append(item)
            elif m:
                out.append({"kind": "media", "ref": str(m)})
        shape_items = raw.get("shapes") or ()
        if isinstance(shape_items, str):
            shape_items = (shape_items,)
        for s in shape_items:
            if isinstance(s, dict):
                item = dict(s)
                item.setdefault("kind", "shape")
                out.append(item)
            elif s:
                out.append({"kind": "shape", "ref": str(s)})
        return out
    if isinstance(raw, list):
        for entry in raw:
            if isinstance(entry, dict):
                out.append(dict(entry))
            elif isinstance(entry, str) and entry.strip():
                ref = entry.strip()
                kind = "media" if ref.startswith(("texture/", "backdrop/", "photo/")) else "shape"
                out.append({"kind": kind, "ref": ref})
    return out


def normalize_to_ir(
    spec: dict[str, Any],
    *,
    preset_override: str | None = None,
    theme_override: str | None = None,
    font_mode_override: str | None = None,
    art_direction_override: str | None = None,
) -> DocumentIR:
    """Losslessly normalize either an IR v4 dict or a legacy PageSpec/DeckSpec into DocumentIR."""
    if not isinstance(spec, dict):
        raise ValueError("spec must be a JSON object/dict")

    is_ir_v4 = spec.get("schema_version") == IR_SCHEMA_VERSION or isinstance(spec.get("pages"), list)
    if is_ir_v4:
        is_deck = bool(spec.get("is_deck", True))
        if not spec.get("is_deck") and isinstance(spec.get("pages"), list) and len(spec["pages"]) == 1:
            is_deck = False
    else:
        is_deck = isinstance(spec.get("slides"), list)

    ad_id = art_direction_override or spec.get("art_direction")
    ad = get_art_direction(str(ad_id)) if ad_id and str(ad_id) in ART_DIRECTIONS else None
    if ad_id and ad is None:
        raise ValueError(f"Unknown art_direction: {ad_id!r}")

    default_preset = (
        ad.recommended_presets[0]
        if (ad and not preset_override and not spec.get("preset") and not spec.get("canvas_preset"))
        else ("slide-16x9" if is_deck else "poster-a4")
    )
    preset = str(preset_override or spec.get("canvas_preset") or spec.get("preset") or default_preset)
    theme = str(theme_override or spec.get("theme") or (ad.theme if ad else "apple-minimal"))
    font_mode = font_mode_override or spec.get("font_mode") or (ad.font_mode if ad else None)
    backdrop = spec.get("backdrop") or (ad.default_l0_media if ad else None)
    title = str(spec.get("title") or ("IconCraft Deck" if is_deck else "IconCraft Page"))
    doc_id = str(spec.get("doc_id") or _slug(title, "ic-doc"))
    auto_paginate = bool(spec.get("auto_paginate", False))

    # Isolate metadata (audience, prompt, style hints) physically from L1 slots
    meta = dict(spec.get("metadata") or {})
    for iso_key in ("audience", "prompt", "system_prompt", "instructions", "tone"):
        if iso_key in spec and iso_key not in meta:
            meta[iso_key] = spec[iso_key]

    default_l0: list[dict[str, Any]] = []
    if ad:
        for s_i, shp in enumerate(ad.default_l0_shapes):
            default_l0.append({
                "node_id": f"ad_l0_{s_i:02d}",
                "role": "decorative",
                "kind": "shape",
                "ref": shp,
                "opacity": 0.16,
            })

    raw_pages = list(spec["pages"]) if is_ir_v4 else (list(spec["slides"]) if is_deck else [spec])
    pages: list[PageIR] = []
    for p_idx, rp in enumerate(raw_pages, 1):
        if not isinstance(rp, dict):
            continue
        pid = str(rp.get("page_id") or f"p{p_idx:02d}")
        if is_ir_v4:
            hdr_raw = rp.get("header") if isinstance(rp.get("header"), dict) else {}
            header = {
                "eyebrow": str(hdr_raw.get("eyebrow", rp.get("eyebrow", spec.get("eyebrow", "")))),
                "title": str(hdr_raw.get("title", rp.get("title", ""))),
                "subtitle": str(hdr_raw.get("subtitle", rp.get("subtitle", ""))),
                "badge": str(hdr_raw.get("badge", rp.get("badge", ""))),
            }
            layers = rp.get("layers") if isinstance(rp.get("layers"), dict) else {}
            l0_raw = _normalize_l0_raw(layers.get("L0_backdrop") or rp.get("l0_backdrop"))
            l2_raw = list(layers.get("L2_overlays") or rp.get("l2_overlays") or [])
            l1_raw = layers.get("L1_slots") or rp.get("l1_slots")
            if isinstance(l1_raw, dict):
                l1_slots = {
                    str(k): _assign_node_ids(list(v) if isinstance(v, list) else [v], f"{pid}_{k}")
                    for k, v in l1_raw.items()
                }
            elif isinstance(rp.get("blocks"), list):
                l1_slots = {"blocks": _assign_node_ids(list(rp["blocks"]), f"{pid}_b")}
            else:
                l1_slots = {}
            archetype = str(rp.get("archetype") or "legacy-stack")
            pacing_role = str(rp.get("pacing_role") or "content")
            density = str(rp.get("density") or "balanced")
            p_footer = str(rp.get("footer") if rp.get("footer") is not None else spec.get("footer", ""))
            p_notes = str(rp.get("speaker_notes") or rp.get("notes") or "")
            p_backdrop = rp.get("backdrop") or backdrop
            p_extra = dict(rp.get("options") or {})
        else:
            header = {
                "eyebrow": str(rp.get("eyebrow") or (spec.get("eyebrow", "") if is_deck else "")),
                "title": str(rp.get("title") or ""),
                "subtitle": str(rp.get("subtitle") or ""),
                "badge": str(rp.get("badge") or ""),
            }
            l0_raw = _normalize_l0_raw(rp.get("l0_backdrop"))
            l2_raw = list(rp.get("l2_overlays") or [])
            if isinstance(rp.get("l1_slots"), dict):
                l1_slots = {
                    str(k): _assign_node_ids(list(v) if isinstance(v, list) else [v], f"{pid}_{k}")
                    for k, v in rp["l1_slots"].items()
                }
            else:
                l1_slots = {"blocks": _assign_node_ids(list(rp.get("blocks") or []), f"{pid}_b")}
            archetype = str(rp.get("archetype") or "legacy-stack")
            pacing_role = str(rp.get("pacing_role") or "content")
            density = str(rp.get("density") or "balanced")
            p_footer = str(rp.get("footer") or (spec.get("footer") or (title if is_deck else "")))
            p_notes = str(rp.get("speaker_notes") or rp.get("notes") or "")
            p_backdrop = rp.get("backdrop") or backdrop
            p_extra = {
                k: rp[k]
                for k in ("flip", "vertical_title", "seal_text", "seal_svg", "chapter_num")
                if k in rp
            }

        merged_l0: list[dict[str, Any]] = []
        seen_l0: set[tuple[str, str]] = set()
        candidates_l0 = list(l0_raw)
        if archetype != "gov-redhead-official":
            candidates_l0.extend(dict(x) for x in default_l0)
        for entry in candidates_l0:
            kind_k = str(entry.get("kind") or entry.get("type") or "").lower()
            ref_k = str(entry.get("ref") or entry.get("shape") or entry.get("media") or "")
            key = (kind_k, ref_k)
            if ref_k and key in seen_l0:
                continue
            if ref_k:
                seen_l0.add(key)
            merged_l0.append(entry)
        l0_eff = _assign_node_ids(merged_l0, f"{pid}_l0", "background")
        l2_eff = _assign_node_ids(l2_raw, f"{pid}_l2", "decorative")
        # Auto-attach art direction seal on weibei-guofeng cover/poster when requested or missing? Only keep explicit L2 overlays so legacy slides stay clean.
        pages.append(
            PageIR(
                page_id=pid,
                archetype=archetype,
                pacing_role=pacing_role,
                density=density,
                header=header,
                l0_backdrop=l0_eff,
                l1_slots=l1_slots,
                l2_overlays=l2_eff,
                footer=p_footer,
                speaker_notes=p_notes,
                backdrop=str(p_backdrop) if p_backdrop else None,
                extra=p_extra,
            )
        )

    return DocumentIR(
        schema_version=IR_SCHEMA_VERSION,
        doc_id=doc_id,
        title=title,
        canvas_preset=preset,
        theme=theme,
        font_mode=str(font_mode) if font_mode else None,
        art_direction=ad.id if ad else None,
        display_font=spec.get("display_font"),
        heading_font=spec.get("heading_font"),
        body_font=spec.get("body_font"),
        brand_ref=spec.get("brand_ref"),
        backdrop=str(backdrop) if backdrop else None,
        eyebrow=str(spec.get("eyebrow") or ""),
        footer=str(spec.get("footer") or ""),
        auto_paginate=auto_paginate,
        metadata=meta,
        pages=pages,
        is_deck=is_deck,
    )


def _norm_text(s: str) -> str:
    stripped = _TAG_STRIP_RE.sub(" ", str(s or ""))
    return _WS_RE.sub(" ", stripped).strip()


def _collect_block_texts(obj: Any, out: list[str]) -> None:
    if isinstance(obj, str):
        t = _norm_text(obj)
        if t:
            out.append(t)
        return
    if isinstance(obj, list):
        for item in obj:
            _collect_block_texts(item, out)
        return
    if not isinstance(obj, dict):
        return
    # Skip non-visible structural/metadata keys
    for key in _TEXT_FIELDS:
        if key in obj and obj[key] is not None and not isinstance(obj[key], (dict, list)):
            t = _norm_text(str(obj[key]))
            if t:
                out.append(t)
    for key in ("html", "body_html"):
        if key in obj and isinstance(obj[key], str):
            t = _norm_text(obj[key])
            if t:
                out.append(t)
    for key in ("headers", "rows", "paragraphs", "steps", "items", "blocks", "columns", "points", "meta_pills"):
        if key in obj and isinstance(obj[key], list):
            # Avoid double counting numeric-only chart series dicts
            if key == "points" and obj[key] and all(isinstance(x, (int, float)) for x in obj[key]):
                continue
            _collect_block_texts(obj[key], out)


def extract_visible_text_tokens(ir_or_dict: DocumentIR | dict[str, Any]) -> list[str]:
    """Extract normalized visible L1 text tokens (ignoring pagination suffixes and badges)."""
    ir = ir_or_dict if isinstance(ir_or_dict, DocumentIR) else normalize_to_ir(ir_or_dict)
    tokens: list[str] = []
    seen_split_headers: set[tuple[str, str, str]] = set()
    for p in ir.pages:
        raw_title = _PAGINATION_SUFFIX_RE.sub("", _norm_text(p.header.get("title", "")))
        raw_sub = _norm_text(p.header.get("subtitle", ""))
        raw_eye = _norm_text(p.header.get("eyebrow", ""))
        hdr_sig = (raw_eye, raw_title, raw_sub)
        # Pagination repeats page header on continuation slides; count each logical header once
        if p.extra.get("_continuation_of"):
            pass
        elif hdr_sig not in seen_split_headers or not p.extra.get("_paginated_group"):
            seen_split_headers.add(hdr_sig)
            for piece in (raw_eye, raw_title, raw_sub):
                if piece:
                    tokens.append(piece)
        for slot_name, slot_items in p.l1_slots.items():
            # Preserve slot order cleanly
            for node in slot_items:
                _collect_block_texts(node, tokens)
    return tokens


def content_digest(ir_or_dict: DocumentIR | dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 content-preservation hash over all visible L1 text."""
    # Sort tokens only when comparing? No, keep logical multiset order-preserving canonical string
    # Using sorted multiset ensures grid/split reordering keeps identical content hash!
    tokens = sorted(extract_visible_text_tokens(ir_or_dict))
    joined = "\n".join(tokens).encode("utf8")
    return hashlib.sha256(joined).hexdigest()


__all__ = [
    "DocumentIR",
    "IR_SCHEMA_VERSION",
    "LayerNode",
    "PageIR",
    "content_digest",
    "extract_visible_text_tokens",
    "normalize_to_ir",
]
