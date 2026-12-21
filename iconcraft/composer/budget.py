"""Deterministic content budget calculator for IconCraft middle-layer layout solver."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .archetypes import get_archetype
from .ir import PageIR, _collect_block_texts
from .scale import get_canvas_scale
from .typography_guard import count_cjk_weighted_chars

_FLUID_PRESETS = frozenset({"wechat-article", "doc-a4"})


@dataclass(frozen=True)
class BudgetAssessment:
    page_id: str
    preset: str
    archetype: str
    cjk_chars: float
    cjk_cap_balanced: int
    cjk_cap_compact: int
    item_count: int
    max_items: int
    load_ratio: float
    recommended_density: str
    needs_split: bool
    is_fluid: bool
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _count_page_items(page: PageIR) -> int:
    count = 0
    for items in page.l1_slots.values():
        for node in items:
            bt = str(node.get("type", "")).lower()
            if bt in ("grid", "row"):
                count += len(node.get("items") or node.get("blocks") or ())
            elif bt in ("steps", "timeline"):
                count += len(node.get("steps") or node.get("items") or ())
            elif bt == "table":
                count += len(node.get("rows") or ())
            else:
                count += 1
    return count


def assess_page_budget(page: PageIR, preset_name: str) -> BudgetAssessment:
    """Measure weighted CJK length and item load against canvas & archetype capacity."""
    scale = get_canvas_scale(preset_name)
    is_fluid = preset_name in _FLUID_PRESETS or page.archetype in ("editorial-magazine", "gov-redhead-official")

    if page.archetype != "legacy-stack":
        arch = get_archetype(page.archetype)
        bal_cap = arch.balanced_cjk_cap
        cmp_cap = arch.compact_cjk_cap
        max_items = arch.max_items
    else:
        bal_cap = min(scale.max_cjk_chars, 520 if preset_name == "slide-16x9" else 420)
        cmp_cap = int(round(bal_cap * 1.28))
        max_items = 8

    # Cap by preset hard budget on fixed canvases
    if not is_fluid:
        bal_cap = min(bal_cap, scale.max_cjk_chars)
        cmp_cap = min(max(bal_cap, cmp_cap), int(round(scale.max_cjk_chars * 1.25)))

    texts: list[str] = []
    for items in page.l1_slots.values():
        for node in items:
            _collect_block_texts(node, texts)
    cjk_chars = round(sum(count_cjk_weighted_chars(t) for t in texts), 2)
    item_count = _count_page_items(page)

    if is_fluid:
        return BudgetAssessment(
            page_id=page.page_id,
            preset=preset_name,
            archetype=page.archetype,
            cjk_chars=cjk_chars,
            cjk_cap_balanced=bal_cap,
            cjk_cap_compact=cmp_cap,
            item_count=item_count,
            max_items=max_items,
            load_ratio=0.5,
            recommended_density=page.density,
            needs_split=False,
            is_fluid=True,
            reason="fluid-canvas",
        )

    char_ratio = cjk_chars / max(1.0, float(bal_cap))
    item_ratio = item_count / max(1.0, float(max_items))
    load_ratio = round(max(char_ratio, item_ratio), 3)

    if load_ratio <= 1.0:
        return BudgetAssessment(
            page_id=page.page_id,
            preset=preset_name,
            archetype=page.archetype,
            cjk_chars=cjk_chars,
            cjk_cap_balanced=bal_cap,
            cjk_cap_compact=cmp_cap,
            item_count=item_count,
            max_items=max_items,
            load_ratio=load_ratio,
            recommended_density=page.density if page.density == "airy" and load_ratio < 0.65 else "balanced",
            needs_split=False,
            is_fluid=False,
            reason="within-balanced-budget",
        )

    if load_ratio <= 1.35 and cjk_chars <= cmp_cap:
        return BudgetAssessment(
            page_id=page.page_id,
            preset=preset_name,
            archetype=page.archetype,
            cjk_chars=cjk_chars,
            cjk_cap_balanced=bal_cap,
            cjk_cap_compact=cmp_cap,
            item_count=item_count,
            max_items=max_items,
            load_ratio=load_ratio,
            recommended_density="compact",
            needs_split=False,
            is_fluid=False,
            reason="compact-density-fits",
        )

    return BudgetAssessment(
        page_id=page.page_id,
        preset=preset_name,
        archetype=page.archetype,
        cjk_chars=cjk_chars,
        cjk_cap_balanced=bal_cap,
        cjk_cap_compact=cmp_cap,
        item_count=item_count,
        max_items=max_items,
        load_ratio=load_ratio,
        recommended_density="compact",
        needs_split=True,
        is_fluid=False,
        reason=f"overload (chars={cjk_chars}/{bal_cap}, items={item_count}/{max_items})",
    )


__all__ = ["BudgetAssessment", "assess_page_budget"]
