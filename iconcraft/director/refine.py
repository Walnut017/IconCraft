"""Surgical local IR v4 refiner enforcing Edit Locality (unchanged pages keep identical SHA-256 hashes)."""
from __future__ import annotations

import copy
import hashlib
import json
from typing import Any, Sequence

from ..composer import ARCHETYPES, DocumentIR, PageIR, content_digest, normalize_to_ir


def page_hash(page: PageIR | dict[str, Any]) -> str:
    """Compute a canonical SHA-256 hash for a single PageIR."""
    data = page.to_dict() if isinstance(page, PageIR) else dict(page)
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf8")
    return hashlib.sha256(raw).hexdigest()


def _update_node_in_list(items: list[dict[str, Any]], node_id: str, fields: dict[str, Any]) -> bool:
    for item in items:
        if not isinstance(item, dict):
            continue
        if item.get("node_id") == node_id:
            item.update(fields)
            return True
        for child_key in ("items", "blocks"):
            sub = item.get(child_key)
            if isinstance(sub, list) and _update_node_in_list(sub, node_id, fields):
                return True
    return False


def _update_node_on_page(page: PageIR, node_id: str, fields: dict[str, Any]) -> bool:
    if _update_node_in_list(page.l0_backdrop, node_id, fields):
        return True
    for slot_items in page.l1_slots.values():
        if isinstance(slot_items, list) and _update_node_in_list(slot_items, node_id, fields):
            return True
    if _update_node_in_list(page.l2_overlays, node_id, fields):
        return True
    return False


def _remove_node_in_list(items: list[dict[str, Any]], node_id: str) -> bool:
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        if item.get("node_id") == node_id:
            items.pop(i)
            return True
        for child_key in ("items", "blocks"):
            sub = item.get(child_key)
            if isinstance(sub, list) and _remove_node_in_list(sub, node_id):
                return True
    return False


def _find_page_for_node(ir: DocumentIR, node_id: str) -> PageIR | None:
    for p in ir.pages:
        probe = copy.deepcopy(p)
        if _update_node_on_page(probe, node_id, {}):
            return p
    return None


def _apply_page_patch(page: PageIR, patch: dict[str, Any]) -> None:
    if "archetype" in patch:
        new_arch = str(patch["archetype"])
        if new_arch != "legacy-stack" and new_arch not in ARCHETYPES:
            raise ValueError(f"Unknown archetype {new_arch!r}. Available: {', '.join(ARCHETYPES.keys())}")
        page.archetype = new_arch
    if "density" in patch:
        d = str(patch["density"])
        if d not in ("airy", "balanced", "compact"):
            raise ValueError(f"Invalid density {d!r}. Use 'airy', 'balanced', or 'compact'.")
        page.density = d
    if "header" in patch and isinstance(patch["header"], dict):
        merged = dict(page.header)
        merged.update({str(k): str(v) for k, v in patch["header"].items()})
        page.header = merged
    if "title" in patch:
        merged = dict(page.header)
        merged["title"] = str(patch["title"])
        page.header = merged
    if "subtitle" in patch:
        merged = dict(page.header)
        merged["subtitle"] = str(patch["subtitle"])
        page.header = merged
    if "footer" in patch:
        page.footer = str(patch["footer"])
    if "speaker_notes" in patch:
        page.speaker_notes = str(patch["speaker_notes"])
    if "options" in patch and isinstance(patch["options"], dict):
        merged_opt = dict(page.extra)
        merged_opt.update(patch["options"])
        page.extra = merged_opt
    if "add_overlay" in patch and isinstance(patch["add_overlay"], dict):
        ov = dict(patch["add_overlay"])
        ov.setdefault("node_id", f"{page.page_id}_l2_{len(page.l2_overlays):02d}")
        ov.setdefault("role", "decorative")
        page.l2_overlays.append(ov)
    if "remove_overlay" in patch:
        _remove_node_in_list(page.l2_overlays, str(patch["remove_overlay"]))
    if "add_block" in patch and isinstance(patch["add_block"], dict):
        slot = str(patch.get("slot") or "blocks")
        blk = dict(patch["add_block"])
        lst = page.l1_slots.setdefault(slot, [])
        blk.setdefault("node_id", f"{page.page_id}_{slot}_{len(lst):02d}")
        blk.setdefault("role", "content")
        lst.append(blk)
    if "remove_block" in patch:
        target_nid = str(patch["remove_block"])
        for slot_items in page.l1_slots.values():
            if isinstance(slot_items, list) and _remove_node_in_list(slot_items, target_nid):
                break


def refine_ir(
    ir_or_dict: DocumentIR | dict[str, Any],
    *,
    page_id: str | None = None,
    page_index: int | None = None,
    node_id: str | None = None,
    patch: dict[str, Any] | None = None,
    operations: Sequence[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Surgically patch a single page or node inside an IR v4 without mutating sibling pages."""
    base_ir = ir_or_dict if isinstance(ir_or_dict, DocumentIR) else normalize_to_ir(ir_or_dict)
    ir = copy.deepcopy(base_ir)
    before_hashes = {p.page_id: page_hash(p) for p in ir.pages}
    before_digest = content_digest(ir)

    eff_patch = dict(patch or {})
    doc_level_touched = False

    for doc_key in ("theme", "art_direction", "font_mode", "brand_ref", "canvas_preset"):
        if doc_key in eff_patch:
            setattr(ir, doc_key, eff_patch.pop(doc_key))
            doc_level_touched = True

    def _resolve_target_page(pid: str | None, pidx: int | None, nid: str | None) -> PageIR:
        if pid:
            for p in ir.pages:
                if p.page_id == pid:
                    return p
            raise KeyError(f"Page ID {pid!r} not found. Available: {[p.page_id for p in ir.pages]}")
        if pidx is not None:
            i = int(pidx) - 1
            if i < 0 or i >= len(ir.pages):
                raise IndexError(f"page_index {pidx} out of range (1..{len(ir.pages)})")
            return ir.pages[i]
        if nid:
            found = _find_page_for_node(ir, nid)
            if found is not None:
                return found
            raise KeyError(f"Node ID {nid!r} not found in any page.")
        raise ValueError("Specify page_id, page_index, or node_id for surgical refine.")

    target_page_ids: set[str] = set()
    if eff_patch or node_id:
        tgt = _resolve_target_page(page_id, page_index, node_id)
        target_page_ids.add(tgt.page_id)
        if node_id:
            updated = _update_node_on_page(tgt, node_id, eff_patch)
            if not updated:
                raise KeyError(f"Node ID {node_id!r} not found on page {tgt.page_id!r}.")
        elif eff_patch:
            _apply_page_patch(tgt, eff_patch)

    for op in (operations or ()):
        if not isinstance(op, dict):
            continue
        op_pid = op.get("page_id") or page_id
        op_pidx = op.get("page_index") if op.get("page_index") is not None else page_index
        op_nid = op.get("node_id")
        op_patch = dict(op.get("patch") or {})
        tgt = _resolve_target_page(op_pid, op_pidx, op_nid)
        target_page_ids.add(tgt.page_id)
        if op_nid:
            if not _update_node_on_page(tgt, str(op_nid), op_patch):
                raise KeyError(f"Node ID {op_nid!r} not found on page {tgt.page_id!r}.")
        else:
            _apply_page_patch(tgt, op_patch)

    after_hashes = {p.page_id: page_hash(p) for p in ir.pages}
    modified_pages = [pid for pid, h in after_hashes.items() if before_hashes.get(pid) != h]
    unchanged_pages = [pid for pid, h in after_hashes.items() if before_hashes.get(pid) == h]

    # Enforce strict Edit Locality invariant for targeted non-document patches
    if not doc_level_touched and target_page_ids:
        unexpected = [pid for pid in modified_pages if pid not in target_page_ids]
        if unexpected:
            raise RuntimeError(f"Edit locality violation: non-target pages modified: {unexpected}")

    return {
        "ir": ir.to_dict(),
        "modified_pages": modified_pages,
        "unchanged_pages": unchanged_pages,
        "page_hashes_before": before_hashes,
        "page_hashes_after": after_hashes,
        "content_digest_before": before_digest,
        "content_digest": content_digest(ir),
    }


__all__ = ["page_hash", "refine_ir"]
