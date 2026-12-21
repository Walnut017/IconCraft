"""IconCraft v4.0 middle-layer composition engine (IR v4, 14 archetypes, 8 art directions, scales, budget & pagination)."""
from .archetypes import (
    ARCHETYPES,
    ArchetypeSpec,
    emit_archetype_css,
    get_archetype,
    list_archetypes,
    render_archetype_body,
)
from .art_directions import (
    ART_DIRECTIONS,
    ArtDirectionSpec,
    get_art_direction,
    list_art_directions,
)
from .budget import BudgetAssessment, assess_page_budget
from .ir import (
    DocumentIR,
    IR_SCHEMA_VERSION,
    LayerNode,
    PageIR,
    content_digest,
    extract_visible_text_tokens,
    normalize_to_ir,
)
from .paginate import solve_document_pagination
from .scale import (
    CanvasTypeScale,
    VALID_DENSITIES,
    emit_canvas_scale_css,
    get_canvas_scale,
)
from .typography_guard import (
    CJK_LINE_END_FORBIDDEN,
    CJK_LINE_START_FORBIDDEN,
    balance_zh_headline,
    count_cjk_weighted_chars,
    get_single_weight_font_ids,
    has_cjk,
    is_single_weight_font,
    ooxml_ea_fallback,
    ooxml_latin_fallback,
)

__all__ = [
    "ARCHETYPES",
    "ART_DIRECTIONS",
    "ArchetypeSpec",
    "ArtDirectionSpec",
    "BudgetAssessment",
    "CJK_LINE_END_FORBIDDEN",
    "CJK_LINE_START_FORBIDDEN",
    "CanvasTypeScale",
    "DocumentIR",
    "IR_SCHEMA_VERSION",
    "LayerNode",
    "PageIR",
    "VALID_DENSITIES",
    "assess_page_budget",
    "balance_zh_headline",
    "content_digest",
    "count_cjk_weighted_chars",
    "emit_archetype_css",
    "emit_canvas_scale_css",
    "extract_visible_text_tokens",
    "get_archetype",
    "get_art_direction",
    "get_canvas_scale",
    "get_single_weight_font_ids",
    "has_cjk",
    "is_single_weight_font",
    "list_archetypes",
    "list_art_directions",
    "normalize_to_ir",
    "ooxml_ea_fallback",
    "ooxml_latin_fallback",
    "render_archetype_body",
    "solve_document_pagination",
]
