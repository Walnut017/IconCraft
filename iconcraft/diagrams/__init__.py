"""Professional topological diagram & architecture engine (ELK.js + xyflow + D2 + Excalidraw + Mermaid)."""
from .mermaid_bridge import is_mermaid_flowchart, mermaid_to_diagram_spec
from .renderer import export_diagram, export_mermaid, render_diagram_html, render_diagram_svg
from .router import RoutedEdge, route_edges
from .schema import DIAGRAM_STYLES, DIAGRAM_TYPES, DIRECTIONS, EDGE_KINDS, NODE_ROLES, normalize_diagram_spec
from .solver import ClusterBox, DiagramLayout, NodeBox, solve_diagram

__all__ = [
    "ClusterBox",
    "DIAGRAM_STYLES",
    "DIAGRAM_TYPES",
    "DIRECTIONS",
    "DiagramLayout",
    "EDGE_KINDS",
    "NODE_ROLES",
    "NodeBox",
    "RoutedEdge",
    "export_diagram",
    "export_mermaid",
    "is_mermaid_flowchart",
    "mermaid_to_diagram_spec",
    "normalize_diagram_spec",
    "render_diagram_html",
    "render_diagram_svg",
    "route_edges",
    "solve_diagram",
]
