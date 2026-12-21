"""Deterministic balanced-load pagination solver with zero-loss content_digest invariant."""
from __future__ import annotations

import copy
import math
from typing import Any

from .budget import assess_page_budget
from .ir import DocumentIR, PageIR, _PAGINATION_SUFFIX_RE, content_digest


def _balanced_chunks(seq: list[Any], num_chunks: int) -> list[list[Any]]:
    """Split a list into k balanced contiguous chunks (e.g. 7 items -> [4, 3], never [6, 1])."""
    k = max(1, min(num_chunks, len(seq)))
    base, rem = divmod(len(seq), k)
    chunks: list[list[Any]] = []
    pos = 0
    for i in range(k):
        size = base + (1 if i < rem else 0)
        chunks.append(seq[pos : pos + size])
        pos += size
    return chunks


def _split_page_once(page: PageIR, k: int) -> list[PageIR] | None:
    """Find the dominant splittable container in a page and split into k balanced continuation pages."""
    # Priority 1: named listicle / milestones / tiles / points slots
    for slot_name in ("items", "milestones", "tiles", "points", "steps", "sections"):
        lst = page.l1_slots.get(slot_name)
        if isinstance(lst, list) and len(lst) >= 2:
            # Handle single grid node inside slot
            if len(lst) == 1 and str(lst[0].get("type", "")).lower() == "grid":
                inner = list(lst[0].get("items") or lst[0].get("blocks") or [])
                if len(inner) >= 2:
                    sub_pages = []
                    for ci, chunk in enumerate(_balanced_chunks(inner, k), 1):
                        cp = copy.deepcopy(page)
                        cp.page_id = f"{page.page_id}_p{ci}"
                        new_grid = dict(lst[0])
                        new_grid["items"] = chunk
                        cp.l1_slots[slot_name] = [new_grid]
                        cp.extra["_paginated_group"] = page.page_id
                        if ci > 1:
                            cp.extra["_continuation_of"] = page.page_id
                            cp.l0_backdrop = list(page.l0_backdrop)
                            cp.l2_overlays = []
                        sub_pages.append(cp)
                    return sub_pages
            else:
                hero_items = list(page.l1_slots.get("hero_tile") or []) if slot_name == "tiles" else []
                merge_hero = slot_name == "tiles" and len(hero_items) > 0
                combined = hero_items + list(lst) if merge_hero else list(lst)
                sub_pages = []
                for ci, chunk in enumerate(_balanced_chunks(combined, k), 1):
                    cp = copy.deepcopy(page)
                    cp.page_id = f"{page.page_id}_p{ci}"
                    if merge_hero:
                        if ci == 1:
                            cp.l1_slots["hero_tile"] = chunk[:1]
                            cp.l1_slots["tiles"] = chunk[1:]
                        else:
                            cp.l1_slots["hero_tile"] = []
                            cp.l1_slots["tiles"] = chunk
                    else:
                        cp.l1_slots[slot_name] = chunk
                    cp.extra["_paginated_group"] = page.page_id
                    if ci > 1:
                        cp.extra["_continuation_of"] = page.page_id
                        cp.l2_overlays = []
                        # Keep atomic primary visual only on first page (avoid duplicating heavy charts/diagrams)
                        keep_keys = ("primary", "visual", "diagram", "kpis") if merge_hero else ("primary", "visual", "diagram", "kpis", "hero_tile")
                        for keep_first in keep_keys:
                            if keep_first in cp.l1_slots and keep_first != slot_name:
                                cp.l1_slots[keep_first] = []
                    sub_pages.append(cp)
                return sub_pages

    # Priority 2: legacy "blocks" slot containing grid/row/table/steps/timeline or multiple blocks
    blocks = page.l1_slots.get("blocks")
    if isinstance(blocks, list) and blocks:
        for bi, blk in enumerate(blocks):
            bt = str(blk.get("type", "")).lower()
            if bt in ("grid", "row"):
                key = "items" if isinstance(blk.get("items"), list) else "blocks"
                children = list(blk.get(key) or [])
                if len(children) >= 2:
                    sub_pages = []
                    for ci, chunk in enumerate(_balanced_chunks(children, k), 1):
                        cp = copy.deepcopy(page)
                        cp.page_id = f"{page.page_id}_p{ci}"
                        new_blk = dict(blk)
                        new_blk[key] = chunk
                        new_blk["columns"] = min(int(blk.get("columns", len(chunk))), len(chunk))
                        if ci == 1:
                            new_blocks = list(blocks)
                            new_blocks[bi] = new_blk
                        else:
                            new_blocks = [new_blk]
                            cp.extra["_continuation_of"] = page.page_id
                            cp.l2_overlays = []
                        cp.l1_slots["blocks"] = new_blocks
                        cp.extra["_paginated_group"] = page.page_id
                        sub_pages.append(cp)
                    return sub_pages
            if bt == "table":
                rows = list(blk.get("rows") or [])
                if len(rows) >= 2:
                    sub_pages = []
                    for ci, chunk in enumerate(_balanced_chunks(rows, k), 1):
                        cp = copy.deepcopy(page)
                        cp.page_id = f"{page.page_id}_p{ci}"
                        new_blk = dict(blk)
                        new_blk["rows"] = chunk
                        new_blocks = list(blocks)
                        new_blocks[bi] = new_blk
                        cp.l1_slots["blocks"] = new_blocks if ci == 1 else [new_blk]
                        cp.extra["_paginated_group"] = page.page_id
                        if ci > 1:
                            cp.extra["_continuation_of"] = page.page_id
                            cp.l2_overlays = []
                        sub_pages.append(cp)
                    return sub_pages
        if len(blocks) >= 2:
            sub_pages = []
            for ci, chunk in enumerate(_balanced_chunks(blocks, k), 1):
                cp = copy.deepcopy(page)
                cp.page_id = f"{page.page_id}_p{ci}"
                cp.l1_slots["blocks"] = chunk
                cp.extra["_paginated_group"] = page.page_id
                if ci > 1:
                    cp.extra["_continuation_of"] = page.page_id
                    cp.l2_overlays = []
                sub_pages.append(cp)
            return sub_pages
    return None


def solve_document_pagination(
    ir: DocumentIR,
    *,
    auto_paginate: bool = True,
) -> tuple[DocumentIR, list[dict[str, Any]]]:
    """Apply density scaling and balanced auto-pagination while strictly preserving content_digest."""
    before_digest = content_digest(ir)
    out_ir = copy.deepcopy(ir)
    log: list[dict[str, Any]] = []
    new_pages: list[PageIR] = []

    for page in out_ir.pages:
        assess = assess_page_budget(page, out_ir.canvas_preset)
        if not assess.needs_split or not auto_paginate:
            if not assess.is_fluid and assess.recommended_density == "compact" and page.density != "compact":
                page.density = "compact"
                log.append({"page_id": page.page_id, "action": "density_compact", "load_ratio": assess.load_ratio})
            new_pages.append(page)
            continue

        k = max(2, math.ceil(assess.load_ratio))
        k = min(k, 8)
        split_pages = _split_page_once(page, k)
        if not split_pages or len(split_pages) == 1:
            page.density = "compact"
            log.append({"page_id": page.page_id, "action": "unsplittable_compact", "load_ratio": assess.load_ratio})
            new_pages.append(page)
            continue

        total_parts = len(split_pages)
        base_title = _PAGINATION_SUFFIX_RE.sub("", str(page.header.get("title") or "")).strip()
        for idx, sp in enumerate(split_pages, 1):
            sp.header = dict(sp.header)
            if base_title:
                sp.header["title"] = f"{base_title}（{idx}/{total_parts}）"
            sp_assess = assess_page_budget(sp, out_ir.canvas_preset)
            if sp_assess.recommended_density == "compact":
                sp.density = "compact"
            new_pages.append(sp)
        log.append({
            "page_id": page.page_id,
            "action": "split",
            "parts": total_parts,
            "load_ratio": assess.load_ratio,
            "reason": assess.reason,
        })

    # Re-number sequential slide badges on decks that underwent splitting
    if len(new_pages) > len(out_ir.pages):
        out_ir.is_deck = True
        total_n = len(new_pages)
        for idx, p in enumerate(new_pages, 1):
            p.header = dict(p.header)
            p.header["badge"] = f"{idx:02d} / {total_n:02d}"

    out_ir.pages = new_pages
    after_digest = content_digest(out_ir)
    if after_digest != before_digest:
        raise RuntimeError(
            f"Pagination violated zero-loss content preservation invariant! ({before_digest[:12]} != {after_digest[:12]})"
        )
    return out_ir, log


__all__ = ["solve_document_pagination"]
