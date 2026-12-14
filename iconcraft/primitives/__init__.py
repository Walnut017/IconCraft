"""Vector graphic primitives for IconCraft v3.0.

Exports:
- Arrows (``arrows``): pure-Python perfect-arrows + orthogonal + tapered + gradient SVG
- Freehand (``freehand``): pressure-sensitive strokes + editorial annotations
- Parametric & Curated Shapes (``shapes``): 11 Haikei/editorial generators + vault loader
- Sketch Overlays (``rough_bridge``): global rough.js offline bridge
- Live DOM Connectors (``xarrows``): zero-framework ``<ic-arrow>`` runtime
"""
from .arrows import (
    ARROW_HEAD_STYLES,
    ARROW_LINE_STYLES,
    ARROW_TAIL_STYLES,
    ArrowGeometry,
    get_arrow,
    get_box_to_box_arrow,
    get_orthogonal_arrow,
    get_straight_arrow,
    render_arrow_svg,
    render_arrowhead_svg,
    render_tail_svg,
)
from .freehand import (
    ANNOTATION_STYLES,
    freehand_arrow,
    freehand_bracket,
    freehand_circle,
    freehand_highlighter,
    freehand_underline,
    get_stroke,
    render_freehand_svg,
    svg_path_from_stroke,
)
from .rough_bridge import (
    ROUGH_KINDS,
    render_rough_overlay,
    rough_script_tag,
)
from .shapes import (
    SHAPE_GENERATORS,
    generate_corner_frame_svg,
    generate_divider_svg,
    generate_grid_fade,
    generate_layered_waves,
    generate_low_poly_grid,
    generate_organic_blob,
    generate_paper_grain_svg,
    generate_radial_burst,
    generate_stacked_peaks,
    generate_stamp_seal_frame,
    generate_topo_contours,
    load_shape,
    load_shape_registry,
)
from .xarrows import (
    XARROW_ANCHORS,
    XARROW_PATHS,
    xarrow_tag,
    xarrows_runtime_tags,
)

__all__ = [
    "ANNOTATION_STYLES",
    "ARROW_HEAD_STYLES",
    "ARROW_LINE_STYLES",
    "ARROW_TAIL_STYLES",
    "ArrowGeometry",
    "ROUGH_KINDS",
    "SHAPE_GENERATORS",
    "XARROW_ANCHORS",
    "XARROW_PATHS",
    "freehand_arrow",
    "freehand_bracket",
    "freehand_circle",
    "freehand_highlighter",
    "freehand_underline",
    "generate_corner_frame_svg",
    "generate_divider_svg",
    "generate_grid_fade",
    "generate_layered_waves",
    "generate_low_poly_grid",
    "generate_organic_blob",
    "generate_paper_grain_svg",
    "generate_radial_burst",
    "generate_stacked_peaks",
    "generate_stamp_seal_frame",
    "generate_topo_contours",
    "get_arrow",
    "get_box_to_box_arrow",
    "get_orthogonal_arrow",
    "get_straight_arrow",
    "get_stroke",
    "load_shape",
    "load_shape_registry",
    "render_arrow_svg",
    "render_arrowhead_svg",
    "render_freehand_svg",
    "render_rough_overlay",
    "render_tail_svg",
    "rough_script_tag",
    "svg_path_from_stroke",
    "xarrow_tag",
    "xarrows_runtime_tags",
]
