"""Professional topological diagram & architecture engine (ELK.js + xyflow + D2 + Excalidraw + Sequence + Mermaid)."""
from .mermaid_bridge import is_mermaid_flowchart, is_mermaid_sequence, mermaid_sequence_to_diagram_spec, mermaid_to_diagram_spec
from .registry import (
    get_diagram_style,
    get_diagram_type,
    get_node_shape,
    list_diagram_extensions,
    register_diagram_style,
    register_diagram_type,
    register_node_shape,
    registered_diagram_styles,
    registered_diagram_types,
    registered_node_shapes,
    unregister_diagram_extension,
)
from .renderer import export_diagram, export_mermaid, render_diagram_html, render_diagram_svg
from .router import RoutedEdge, route_edges
from .schema import DIAGRAM_STYLES, DIAGRAM_TYPES, DIRECTIONS, EDGE_KINDS, NODE_ROLES, NODE_SHAPES, normalize_diagram_spec
from .solver import ClusterBox, DiagramLayout, NodeBox, solve_diagram

__all__ = [
    "ClusterBox",
    "DIAGRAM_STYLES",
    "DIAGRAM_TYPES",
    "DIRECTIONS",
    "DiagramLayout",
    "EDGE_KINDS",
    "NODE_ROLES",
    "NODE_SHAPES",
    "NodeBox",
    "RoutedEdge",
    "export_diagram",
    "export_mermaid",
    "get_diagram_style",
    "get_diagram_type",
    "get_node_shape",
    "is_mermaid_flowchart",
    "is_mermaid_sequence",
    "list_diagram_extensions",
    "mermaid_sequence_to_diagram_spec",
    "mermaid_to_diagram_spec",
    "normalize_diagram_spec",
    "register_diagram_style",
    "register_diagram_type",
    "register_node_shape",
    "registered_diagram_styles",
    "registered_diagram_types",
    "registered_node_shapes",
    "render_diagram_html",
    "render_diagram_svg",
    "route_edges",
    "solve_diagram",
    "unregister_diagram_extension",
]
