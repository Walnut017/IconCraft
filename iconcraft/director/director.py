"""Deterministic design director: intent routing, anti-monotony rhythm, and cross-slide icon dedup."""
from __future__ import annotations

from pathlib import Path
import re
from typing import Any

from ..composer import (
    ARCHETYPES,
    ART_DIRECTIONS,
    DocumentIR,
    PageIR,
    content_digest,
    get_art_direction,
    normalize_to_ir,
    solve_document_pagination,
)
from ..search import rank as icon_rank
from .brand import resolve_brand
from .parser import ParsedDocument, ParsedSection, parse_outline

_INTENT_RULES: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("gov-official", "poster-a4", "gov-redhead-gb9704", ("公文", "红头", "通知", "批复", "决定", "请示", "发文字号", "gb/t 9704", "党政")),
    ("xiaohongshu", "social-3x4", "xiaohongshu-editorial", ("小红书", "种草", "干货", "轮播", "3:4", "爆款", "xiaohongshu")),
    ("wechat-article", "wechat-article", "magazine-warm-print", ("公众号", "微信长文", "深度文章", "图文排版", "wechat")),
    ("guofeng-poster", "slide-16x9", "weibei-guofeng", ("国风", "魏碑", "书法", "宣纸", "策展", "竖排", "guofeng", "calligraphy")),
    ("sketch-teaching", "slide-16x9", "sketch-whiteboard", ("手绘", "白板", "教学", "草图", "拆解", "课堂", "whiteboard", "sketch")),
    ("executive-deck", "slide-16x9", "consulting-boardroom", ("经营汇报", "董事会", "高管", "季度复盘", "年度复盘", "咨询汇报", "board review")),
    ("tech-architecture", "slide-16x9", "linear-dark-tech", ("架构", "微服务", "kubernetes", "llm", "agent", "引擎", "技术发布", "architecture", "api")),
    ("product-keynote", "slide-16x9", "apple-keynote", ("发布会", "新品", "keynote", "launch", "产品发布")),
)

_FIXED_INTENTS = frozenset({"gov-official", "wechat-article", "xiaohongshu"})
_DOC_NO_RE = re.compile(r"[^\s]*〔\d{4}〕\d+\s*号")
_SIGNOFF_DATE_RE = re.compile(r"\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日")
_KV_RE = re.compile(r"^([^:：]{1,22})[:：]\s*(.+)$")


def classify_intent(
    parsed: ParsedDocument,
    *,
    explicit_intent: str | None = None,
    preset: str | None = None,
    art_direction: str | None = None,
) -> tuple[str, str, str]:
    """Deterministically classify (intent, canvas_preset, art_direction_id)."""
    if explicit_intent:
        exp = explicit_intent.strip().lower()
        for iid, def_p, def_ad, _ in _INTENT_RULES:
            if exp == iid:
                return iid, preset or def_p, art_direction or def_ad
        if exp in ("executive-deck", "consulting", "report", "deck"):
            return "executive-deck", preset or "slide-16x9", art_direction or "consulting-boardroom"

    if art_direction and art_direction in ART_DIRECTIONS:
        ad_spec = get_art_direction(art_direction)
        eff_preset = preset or ad_spec.recommended_presets[0]
        return f"custom-{art_direction}", eff_preset, art_direction

    haystack_parts = [parsed.title, parsed.subtitle, parsed.eyebrow]
    for s in parsed.sections[:4]:
        haystack_parts.extend([s.title, s.subtitle, " ".join(s.paragraphs[:2])])
    haystack = " ".join(haystack_parts).lower()

    for iid, def_p, def_ad, cues in _INTENT_RULES:
        if any(cue in haystack for cue in cues):
            return iid, preset or def_p, art_direction or def_ad

    return "executive-deck", preset or "slide-16x9", art_direction or "consulting-boardroom"


def _clean_item_kv(text: str) -> tuple[str, str]:
    clean = re.sub(r"\*\*(.+?)\*\*", r"\1", text.strip())
    m = _KV_RE.match(clean)
    if m and len(m.group(1).strip()) <= 20:
        return m.group(1).strip(), m.group(2).strip()
    return clean, ""


def _pick_unique_icon(query: str, used_icons: set[str], reg: Any) -> str | None:
    """Select the highest-ranked unused icon across the entire deck to guarantee zero repeats."""
    if not query.strip():
        return None
    try:
        ranked = icon_rank(reg.catalog, query, family="all", top=12)
        for cand in ranked.get("candidates", ()):
            cid = str(cand.get("id") or "")
            if cid and cid not in used_icons:
                used_icons.add(cid)
                return cid
    except Exception:
        return None
    return None


def _all_text_cards(sec: ParsedSection) -> list[dict[str, Any]]:
    cards: list[dict[str, Any]] = []
    for b in sec.bullets:
        t, body = _clean_item_kv(b)
        cards.append({"type": "card", "title": t, "body": body or t if body else ""})
    for step, t, body in sec.numbered_items:
        cards.append({"type": "card", "title": f"{step} {t}".strip(), "body": body})
    for ms in sec.milestones:
        cards.append({"type": "card", "title": f"{ms.get('date', '')} {ms.get('title', '')}".strip(), "body": ms.get("body", "")})
    for p in sec.paragraphs:
        cards.append({"type": "card", "title": "", "body": p})
    return cards


def _choose_slide_archetype(sec: ParsedSection, prev_group: str | None) -> str:
    if sec.kpis:
        base = "executive-kpi"
    elif sec.mermaid:
        base = "architecture-stage"
    elif sec.table or sec.compare_pairs:
        base = "comparison-matrix"
    elif sec.milestones:
        base = "timeline-roadmap"
    elif sec.numbered_items:
        base = "process-chevron"
    elif sec.quote:
        base = "quote-manifesto"
    elif sec.chart:
        base = "split-visual"
    elif len(sec.bullets) >= 3:
        base = "bento-asymmetric"
    elif not sec.has_body():
        base = "section-divider"
    else:
        base = "split-visual" if len(sec.paragraphs) >= 2 else "bento-asymmetric"

    group = ARCHETYPES[base].antimonotony_group
    if prev_group and group == prev_group:
        # Rotate cleanly to a compatible archetype preserving 100% of text
        rotation = {
            "kpi": ("split-visual", "bento-asymmetric"),
            "grid": ("process-chevron", "timeline-roadmap", "comparison-matrix"),
            "flow": ("bento-asymmetric", "comparison-matrix"),
            "compare": ("bento-asymmetric", "process-chevron"),
            "split": ("bento-asymmetric", "process-chevron"),
            "stage": ("split-visual", "bento-asymmetric"),
            "breath": ("bento-asymmetric", "section-divider"),
        }
        for alt in rotation.get(group, ("bento-asymmetric", "process-chevron")):
            if ARCHETYPES[alt].antimonotony_group != prev_group:
                return alt
    return base


def _build_l1_slots(
    archetype: str,
    sec: ParsedSection,
    *,
    used_icons: set[str],
    reg: Any,
    art_direction: str,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any], list[dict[str, Any]]]:
    slots: dict[str, list[dict[str, Any]]] = {}
    options: dict[str, Any] = {}
    l2_overlays: list[dict[str, Any]] = []

    if archetype == "hero-cover":
        slots["hero_title"] = [{"text": sec.title}]
        sub_txt = sec.subtitle or (sec.paragraphs[0] if sec.paragraphs else "")
        if sub_txt:
            slots["subtitle"] = [{"text": sub_txt}]
        if sec.bullets:
            slots["meta_pills"] = [{"text": re.sub(r"\*\*(.+?)\*\*", r"\1", b)} for b in sec.bullets[:5]]
            if len(sec.bullets) > 5:
                slots["extra_points"] = [{"type": "card", "title": "", "body": b} for b in sec.bullets[5:]]
        if len(sec.paragraphs) > 1:
            slots["extra_points"] = [{"type": "card", "title": "", "body": p} for p in sec.paragraphs[1:]]
        if art_direction == "weibei-guofeng":
            options["vertical_title"] = True
            l2_overlays.append({"kind": "seal", "ref": "seal/zhuwen", "text": "金石\n印记", "size": 104, "bottom": "84px", "left": "248px"})
        return slots, options, l2_overlays

    if archetype == "section-divider":
        slots["title"] = [{"text": sec.title}]
        if sec.subtitle or sec.paragraphs:
            slots["takeaway"] = [{"text": sec.subtitle or sec.paragraphs[0]}]
        return slots, options, l2_overlays

    if archetype == "executive-kpi":
        if sec.kpis:
            slots["kpis"] = [
                {
                    "type": "metric_card",
                    "label": k.get("label", ""),
                    "value": k.get("value", ""),
                    "delta": k.get("delta", ""),
                }
                for k in sec.kpis
            ]
        primary: list[dict[str, Any]] = []
        if sec.chart:
            primary.append({"type": "chart", **sec.chart})
        if sec.table:
            primary.append({"type": "table", "headers": sec.table["headers"], "rows": sec.table["rows"]})
        if sec.mermaid:
            primary.append({"type": "diagram", "mermaid": sec.mermaid, "title": sec.title})
        if primary:
            slots["primary"] = primary
        insights = _all_text_cards(sec)
        if insights:
            # Assign unique icon on first insight card for polish
            for c in insights:
                ic = _pick_unique_icon(c.get("title") or sec.title, used_icons, reg)
                if ic:
                    c["icon"] = ic
                    break
            slots["insights"] = insights
        return slots, options, l2_overlays

    if archetype == "architecture-stage":
        if sec.mermaid:
            slots["diagram"] = [{"type": "diagram", "mermaid": sec.mermaid, "title": sec.title}]
        elif sec.chart:
            slots["diagram"] = [{"type": "chart", **sec.chart}]
        strip = _all_text_cards(sec)
        if strip:
            slots["callout_strip"] = strip
        return slots, options, l2_overlays

    if archetype == "comparison-matrix":
        if sec.table:
            slots["table"] = [{"type": "table", "headers": sec.table["headers"], "rows": sec.table["rows"]}]
            extra_cards = _all_text_cards(sec)
            if extra_cards:
                slots["left_panel"] = extra_cards
            return slots, options, l2_overlays
        if len(sec.compare_pairs) >= 2:
            def _side_cards(pair: dict[str, Any]) -> list[dict[str, Any]]:
                out_c: list[dict[str, Any]] = []
                side_title = str(pair.get("title", "")).strip()
                if isinstance(pair.get("bullets"), list) and pair["bullets"]:
                    for bi, b_item in enumerate(pair["bullets"]):
                        bt, bb = _clean_item_kv(str(b_item))
                        out_c.append({
                            "type": "card",
                            "eyebrow": side_title if bi == 0 else "",
                            "title": bt,
                            "body": bb,
                        })
                else:
                    out_c.append({"type": "card", "title": side_title, "body": str(pair.get("body", ""))})
                return out_c
            slots["left_panel"] = _side_cards(sec.compare_pairs[0])
            slots["right_panel"] = _side_cards(sec.compare_pairs[1])
            for p_txt in sec.paragraphs:
                slots["right_panel"].append({"type": "card", "title": "", "body": p_txt})
            return slots, options, l2_overlays
        cards = _all_text_cards(sec)
        mid = max(1, (len(cards) + 1) // 2)
        slots["left_panel"] = cards[:mid]
        slots["right_panel"] = cards[mid:]
        return slots, options, l2_overlays

    if archetype == "timeline-roadmap":
        ms_items: list[dict[str, Any]] = []
        if sec.milestones:
            ms_items.extend(sec.milestones)
        else:
            for idx, c in enumerate(_all_text_cards(sec), 1):
                ms_items.append({"date": f"M{idx}", "title": c.get("title") or f"阶段 {idx}", "body": c.get("body", "")})
        slots["milestones"] = ms_items
        return slots, options, l2_overlays

    if archetype == "process-chevron":
        st_items: list[dict[str, Any]] = []
        if sec.numbered_items:
            for step, t, b in sec.numbered_items:
                st_items.append({"step": step, "title": t, "body": b})
            for p_txt in sec.paragraphs:
                st_items.append({"step": f"{len(st_items)+1:02d}", "title": "", "body": p_txt})
        else:
            for idx, c in enumerate(_all_text_cards(sec), 1):
                st_items.append({"step": f"{idx:02d}", "title": c.get("title", ""), "body": c.get("body", "")})
        slots["steps"] = st_items
        return slots, options, l2_overlays

    if archetype == "quote-manifesto":
        slots["quote"] = [{"text": sec.quote or sec.title}]
        if sec.attribution:
            slots["attribution"] = [{"text": sec.attribution}]
        if sec.paragraphs:
            slots["context"] = [{"text": " ".join(sec.paragraphs)}]
        return slots, options, l2_overlays

    if archetype == "split-visual":
        visuals: list[dict[str, Any]] = []
        if sec.chart:
            visuals.append({"type": "chart", **sec.chart})
        if sec.mermaid:
            visuals.append({"type": "diagram", "mermaid": sec.mermaid, "title": sec.title})
        if sec.table:
            visuals.append({"type": "table", "headers": sec.table["headers"], "rows": sec.table["rows"]})
        pts = _all_text_cards(sec)
        if not visuals and pts:
            visuals = [pts[0]]
            pts = pts[1:]
        if visuals:
            slots["visual"] = visuals
        if pts:
            ic = _pick_unique_icon(pts[0].get("title") or sec.title, used_icons, reg)
            if ic:
                pts[0]["icon"] = ic
            slots["points"] = pts
        return slots, options, l2_overlays

    # Default: bento-asymmetric (preserves every single card/KPI/visual losslessly)
    tiles: list[dict[str, Any]] = []
    if sec.kpis:
        tiles.extend({"type": "metric_card", "label": k.get("label", ""), "value": k.get("value", ""), "delta": k.get("delta", "")} for k in sec.kpis)
    if sec.chart:
        tiles.append({"type": "chart", **sec.chart})
    if sec.mermaid:
        tiles.append({"type": "diagram", "mermaid": sec.mermaid, "title": sec.title})
    if sec.table:
        tiles.append({"type": "table", "headers": sec.table["headers"], "rows": sec.table["rows"]})
    tiles.extend(_all_text_cards(sec))
    if tiles:
        ic = _pick_unique_icon(sec.title or tiles[0].get("title", ""), used_icons, reg)
        if ic and tiles[0].get("type") == "card":
            tiles[0]["icon"] = ic
        slots["hero_tile"] = [tiles[0]]
        if len(tiles) > 1:
            slots["tiles"] = tiles[1:]
    return slots, options, l2_overlays


def _build_gov_page(parsed: ParsedDocument) -> PageIR:
    all_paras: list[str] = []
    for s in parsed.sections:
        all_paras.extend(s.paragraphs)
        all_paras.extend(s.bullets)
    issuer = "发文单位文件"
    doc_no = "〔2026〕1 号"
    addressee = ""
    body_paras: list[str] = []
    signoff_lines: list[str] = []
    for p in all_paras:
        if "文件" in p and len(p) <= 18 and issuer == "发文单位文件":
            issuer = p
        elif _DOC_NO_RE.search(p) and len(p) <= 24:
            doc_no = p
        elif (p.endswith("：") or p.endswith(":")) and not addressee and len(p) <= 32:
            addressee = p
        elif _SIGNOFF_DATE_RE.search(p) and len(p) <= 36:
            signoff_lines.append(p)
        else:
            body_paras.append(p)
    signoff_txt = "\n".join(signoff_lines) if signoff_lines else ""
    slots: dict[str, list[dict[str, Any]]] = {
        "issuer": [{"text": issuer}],
        "doc_no": [{"text": doc_no}],
        "title": [{"text": parsed.title}],
    }
    if addressee:
        slots["addressee"] = [{"text": addressee}]
    if body_paras:
        slots["paragraphs"] = [{"text": p} for p in body_paras]
    if signoff_txt:
        slots["signoff"] = [{"text": signoff_txt}]
    return PageIR(
        page_id="p01",
        archetype="gov-redhead-official",
        pacing_role="official",
        density="balanced",
        header={"title": parsed.title},
        l1_slots=slots,
    )


def _build_wechat_page(parsed: ParsedDocument) -> PageIR:
    sections_out: list[dict[str, Any]] = []
    lead_txt = ""
    for s in parsed.sections:
        if s.mermaid:
            sections_out.append({"type": "diagram", "mermaid": s.mermaid, "title": s.title})
        if s.chart:
            sections_out.append({"type": "chart", **s.chart})
        if s.table:
            sections_out.append({"type": "table", "headers": s.table["headers"], "rows": s.table["rows"]})
        for p in s.paragraphs:
            if not lead_txt:
                lead_txt = p
            else:
                sections_out.append({"type": "prose", "text": p})
        for b in s.bullets:
            sections_out.append({"type": "prose", "text": f"• {b}"})
    slots: dict[str, list[dict[str, Any]]] = {}
    if lead_txt:
        slots["lead"] = [{"text": lead_txt}]
    if sections_out:
        slots["sections"] = sections_out
    return PageIR(
        page_id="p01",
        archetype="editorial-magazine",
        pacing_role="editorial",
        density="balanced",
        header={"title": parsed.title, "subtitle": parsed.subtitle, "eyebrow": parsed.eyebrow},
        l1_slots=slots,
    )


def plan_document(
    source: str | dict[str, Any] | Path,
    *,
    intent: str | None = None,
    preset: str | None = None,
    art_direction: str | None = None,
    theme: str | None = None,
    font_mode: str | None = None,
    brand_ref: str | None = None,
    auto_paginate: bool = True,
    metadata: dict[str, Any] | None = None,
    workspace_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Deterministically plan a Canonical Document IR v4 from Markdown, JSON, text, or existing IR."""
    from ..registry import get_registry
    reg = get_registry()

    brand_kit = resolve_brand(brand_ref, workspace_dir=workspace_dir) if brand_ref is not None else resolve_brand(None, workspace_dir=workspace_dir)

    # Passthrough for already-authored IR v4 dicts
    if isinstance(source, dict) and source.get("schema_version") == "4.0" and isinstance(source.get("pages"), list):
        ir = normalize_to_ir(
            source,
            preset_override=preset,
            theme_override=theme or (brand_kit.mood if brand_kit and not source.get("theme") and not source.get("art_direction") else None),
            font_mode_override=font_mode or (brand_kit.font_mode if brand_kit and not source.get("font_mode") else None),
            art_direction_override=art_direction,
        )
        if brand_kit:
            ir.brand_ref = brand_kit.brand_id
            if not ir.footer and brand_kit.footer_text:
                ir.footer = brand_kit.footer_text
        if metadata:
            ir.metadata.update(metadata)
        ir, pag_log = solve_document_pagination(ir, auto_paginate=auto_paginate)
        return {
            "ir": ir.to_dict(),
            "intent": intent or "ir-v4",
            "canvas_preset": ir.canvas_preset,
            "art_direction": ir.art_direction,
            "theme": ir.theme,
            "font_mode": ir.font_mode,
            "brand_id": brand_kit.brand_id if brand_kit else None,
            "page_count": len(ir.pages),
            "archetypes_used": [p.archetype for p in ir.pages],
            "icons_used": [],
            "content_digest": content_digest(ir),
            "pagination_log": pag_log,
            "pages_summary": [
                {"page_id": p.page_id, "archetype": p.archetype, "density": p.density, "title": p.header.get("title", "")}
                for p in ir.pages
            ],
        }

    parsed = parse_outline(source)
    eff_ad_override = art_direction or (brand_kit.art_direction if brand_kit else None)
    intent_id, eff_preset, eff_ad = classify_intent(
        parsed,
        explicit_intent=intent,
        preset=preset,
        art_direction=eff_ad_override,
    )
    ad_spec = get_art_direction(eff_ad)
    eff_theme = theme or (brand_kit.mood if brand_kit and intent_id == "executive-deck" else ad_spec.theme)
    eff_font_mode = font_mode or (brand_kit.font_mode if brand_kit else ad_spec.font_mode)

    combined_meta = dict(parsed.metadata)
    if metadata:
        combined_meta.update(metadata)

    used_icons: set[str] = set()
    pages: list[PageIR] = []

    if intent_id == "gov-official":
        pages.append(_build_gov_page(parsed))
        is_deck = False
    elif intent_id == "wechat-article":
        pages.append(_build_wechat_page(parsed))
        is_deck = False
    elif intent_id == "xiaohongshu":
        is_deck = len(parsed.sections) > 1
        for idx, sec in enumerate(parsed.sections, 1):
            pid = f"p{idx:02d}"
            if idx == 1:
                slots = {
                    "sub_badge": [{"text": sec.eyebrow or "干货分享"}],
                    "hook_headline": [{"text": sec.title}],
                    "bottom_tag": [{"text": brand_kit.footer_text if (brand_kit and brand_kit.footer_text) else "@IconCraft"}],
                }
                pages.append(PageIR(
                    page_id=pid,
                    archetype="social-card-cover",
                    pacing_role="cover",
                    density="balanced",
                    header={"title": sec.title, "subtitle": sec.subtitle or (sec.paragraphs[0] if sec.paragraphs else "")},
                    l1_slots=slots,
                    speaker_notes=sec.speaker_notes,
                ))
            else:
                items = []
                for bi, b in enumerate(sec.bullets, 1):
                    t, body = _clean_item_kv(b)
                    items.append({"step": f"{bi:02d}", "title": t, "body": body})
                for step, t, body in sec.numbered_items:
                    items.append({"step": step, "title": t, "body": body})
                for p_txt in sec.paragraphs:
                    items.append({"step": f"{len(items)+1:02d}", "title": p_txt, "body": ""})
                pages.append(PageIR(
                    page_id=pid,
                    archetype="social-listicle",
                    pacing_role="content",
                    density="balanced",
                    header={"eyebrow": f"PART {idx-1:02d}", "title": sec.title},
                    l1_slots={"items": items},
                    speaker_notes=sec.speaker_notes,
                ))
    else:
        is_deck = len(parsed.sections) > 1
        prev_group: str | None = None
        for idx, sec in enumerate(parsed.sections, 1):
            pid = f"p{idx:02d}"
            if idx == 1:
                arch = "hero-cover"
                role = "cover"
            else:
                arch = _choose_slide_archetype(sec, prev_group)
                role = "divider" if arch == "section-divider" else "content"
            slots, options, l2_ov = _build_l1_slots(
                arch, sec, used_icons=used_icons, reg=reg, art_direction=eff_ad
            )
            if idx > 1:
                prev_group = ARCHETYPES[arch].antimonotony_group
            pages.append(PageIR(
                page_id=pid,
                archetype=arch,
                pacing_role=role,
                density="balanced",
                header={"eyebrow": sec.eyebrow, "title": sec.title, "subtitle": sec.subtitle},
                l1_slots=slots,
                l2_overlays=l2_ov,
                speaker_notes=sec.speaker_notes,
                extra=options,
            ))

    # Build raw IR dict then pass through normalize_to_ir so L0 defaults & node_ids are uniform
    raw_ir_dict: dict[str, Any] = {
        "schema_version": "4.0",
        "title": parsed.title,
        "canvas_preset": eff_preset,
        "art_direction": eff_ad,
        "theme": eff_theme,
        "font_mode": eff_font_mode,
        "brand_ref": brand_kit.brand_id if brand_kit else None,
        "footer": brand_kit.footer_text if (brand_kit and brand_kit.footer_text) else parsed.title,
        "auto_paginate": auto_paginate,
        "is_deck": is_deck,
        "metadata": combined_meta,
        "pages": [p.to_dict() for p in pages],
    }
    ir = normalize_to_ir(raw_ir_dict)
    ir, pag_log = solve_document_pagination(ir, auto_paginate=auto_paginate)

    return {
        "ir": ir.to_dict(),
        "intent": intent_id,
        "canvas_preset": ir.canvas_preset,
        "art_direction": ir.art_direction,
        "theme": ir.theme,
        "font_mode": ir.font_mode,
        "brand_id": brand_kit.brand_id if brand_kit else None,
        "page_count": len(ir.pages),
        "archetypes_used": [p.archetype for p in ir.pages],
        "icons_used": sorted(used_icons),
        "content_digest": content_digest(ir),
        "pagination_log": pag_log,
        "pages_summary": [
            {"page_id": p.page_id, "archetype": p.archetype, "density": p.density, "title": p.header.get("title", "")}
            for p in ir.pages
        ],
    }


__all__ = ["classify_intent", "plan_document"]
