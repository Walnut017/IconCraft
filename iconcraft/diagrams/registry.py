"""Extensible plugin registry for IconCraft diagram types, node shapes, and styles."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

DiagramHtmlRenderer = Callable[..., tuple[str, set[str], bool]]
DiagramSvgRenderer = Callable[..., tuple[str, Any, list[Any], set[str]]]
DiagramSolver = Callable[[dict], Any]
NodeShapeRenderer = Callable[..., str]


@dataclass
class DiagramTypePlugin:
    name: str
    label_zh: str
    description: str
    builtin: bool = False
    solver: DiagramSolver | None = None
    html_renderer: DiagramHtmlRenderer | None = None
    svg_renderer: DiagramSvgRenderer | None = None
    tags: tuple[str, ...] = field(default_factory=tuple)


@dataclass
class NodeShapePlugin:
    name: str
    description: str
    builtin: bool = False
    html_renderer: NodeShapeRenderer | None = None


@dataclass
class DiagramStylePlugin:
    name: str
    description: str
    builtin: bool = False
    css_overrides: str = ""


_TYPES: dict[str, DiagramTypePlugin] = {}
_SHAPES: dict[str, NodeShapePlugin] = {}
_STYLES: dict[str, DiagramStylePlugin] = {}


def _bootstrap_builtins() -> None:
    if _TYPES:
        return
    builtin_types = [
        ("layered-arch", "分层架构图", "Multi-tier architecture diagram with cluster swimbands", ("arch", "layers", "架构", "分层")),
        ("swimlane", "跨职能泳道图", "Cross-functional swimlane workflow with role lanes", ("swimlane", "process", "泳道", "流程")),
        ("dag-flow", "有向无环流程图", "Directed acyclic pipeline and dependency flow", ("dag", "flowchart", "flow", "流程", "拓扑")),
        ("flywheel", "增长飞轮闭环", "Circular reinforcing flywheel loop with hub label", ("flywheel", "loop", "飞轮", "闭环")),
        ("funnel", "转化漏斗图", "Multi-stage conversion funnel with drop-off metrics", ("funnel", "conversion", "漏斗", "转化")),
        ("timeline", "里程碑时间轴", "Chronological horizontal/vertical milestone roadmap", ("timeline", "roadmap", "时间轴", "路线图")),
        ("hub-spoke", "中心辐射拓扑", "Central hub radiating to peripheral capability nodes", ("hub", "spoke", "中心", "辐射")),
        ("sequence", "时序交互图", "UML sequence diagram with lifelines, activations, and fragments", ("sequence", "uml", "时序", "交互")),
    ]
    for name, label_zh, desc, tags in builtin_types:
        _TYPES[name] = DiagramTypePlugin(name=name, label_zh=label_zh, description=desc, builtin=True, tags=tags)

    builtin_shapes = [
        ("auto", "Automatic role-matched node geometry"),
        ("capsule", "Rounded pill capsule node"),
        ("gradient-hero", "High-emphasis gradient hero node"),
        ("split-band", "Header band + content body node"),
        ("layered-stack", "Multi-sheet layered stack card"),
        ("diamond-gate", "Decision gateway diamond node"),
        ("editorial-note", "Warm editorial annotation card"),
        ("metric-kpi", "KPI metric emphasis card"),
        ("glass-tile", "Translucent frosted glass tile"),
        ("actor", "Sequence diagram participant actor card"),
    ]
    for name, desc in builtin_shapes:
        _SHAPES[name] = NodeShapePlugin(name=name, description=desc, builtin=True)

    builtin_styles = [
        ("xyflow-modern", "Crisp node-graph UI inspired by React Flow / xyflow"),
        ("d2-executive", "Clean executive architectural layout inspired by D2"),
        ("excalidraw-sketch", "Organic hand-drawn diagram style backed by Rough.js"),
    ]
    for name, desc in builtin_styles:
        _STYLES[name] = DiagramStylePlugin(name=name, description=desc, builtin=True)


def register_diagram_type(
    name: str,
    *,
    label_zh: str = "",
    description: str = "",
    solver: DiagramSolver | None = None,
    html_renderer: DiagramHtmlRenderer | None = None,
    svg_renderer: DiagramSvgRenderer | None = None,
    tags: tuple[str, ...] = (),
    overwrite: bool = False,
) -> DiagramTypePlugin:
    _bootstrap_builtins()
    key = name.strip().lower()
    if not key:
        raise ValueError("Diagram type name must be non-empty")
    if key in _TYPES and not overwrite:
        raise ValueError(f"Diagram type {key!r} is already registered (pass overwrite=True)")
    plugin = DiagramTypePlugin(
        name=key,
        label_zh=label_zh or key,
        description=description or key,
        builtin=False,
        solver=solver,
        html_renderer=html_renderer,
        svg_renderer=svg_renderer,
        tags=tuple(tags),
    )
    _TYPES[key] = plugin
    return plugin


def register_node_shape(
    name: str,
    *,
    description: str = "",
    html_renderer: NodeShapeRenderer | None = None,
    overwrite: bool = False,
) -> NodeShapePlugin:
    _bootstrap_builtins()
    key = name.strip().lower()
    if not key:
        raise ValueError("Node shape name must be non-empty")
    if key in _SHAPES and not overwrite:
        raise ValueError(f"Node shape {key!r} is already registered (pass overwrite=True)")
    plugin = NodeShapePlugin(name=key, description=description or key, builtin=False, html_renderer=html_renderer)
    _SHAPES[key] = plugin
    return plugin


def register_diagram_style(
    name: str,
    *,
    description: str = "",
    css_overrides: str = "",
    overwrite: bool = False,
) -> DiagramStylePlugin:
    _bootstrap_builtins()
    key = name.strip().lower()
    if not key:
        raise ValueError("Diagram style name must be non-empty")
    if key in _STYLES and not overwrite:
        raise ValueError(f"Diagram style {key!r} is already registered (pass overwrite=True)")
    plugin = DiagramStylePlugin(name=key, description=description or key, builtin=False, css_overrides=css_overrides)
    _STYLES[key] = plugin
    return plugin


def unregister_diagram_extension(kind: str, name: str) -> None:
    """Remove a non-builtin diagram extension (useful for tests/hot-reload)."""
    _bootstrap_builtins()
    key = name.strip().lower()
    table = {"type": _TYPES, "shape": _SHAPES, "style": _STYLES}.get(kind)
    if table is None:
        raise ValueError(f"Unknown extension kind: {kind!r}")
    existing = table.get(key)
    if existing and not existing.builtin:
        del table[key]


def get_diagram_type(name: str) -> DiagramTypePlugin | None:
    _bootstrap_builtins()
    return _TYPES.get(name)


def get_node_shape(name: str) -> NodeShapePlugin | None:
    _bootstrap_builtins()
    return _SHAPES.get(name)


def get_diagram_style(name: str) -> DiagramStylePlugin | None:
    _bootstrap_builtins()
    return _STYLES.get(name)


def registered_diagram_types() -> tuple[str, ...]:
    _bootstrap_builtins()
    return tuple(_TYPES)


def registered_node_shapes() -> tuple[str, ...]:
    _bootstrap_builtins()
    return tuple(_SHAPES)


def registered_diagram_styles() -> tuple[str, ...]:
    _bootstrap_builtins()
    return tuple(_STYLES)


def list_diagram_extensions() -> dict[str, list[dict[str, Any]]]:
    _bootstrap_builtins()
    return {
        "types": [
            {
                "id": p.name,
                "label_zh": p.label_zh,
                "description": p.description,
                "builtin": p.builtin,
                "tags": list(p.tags),
            }
            for p in _TYPES.values()
        ],
        "shapes": [
            {"id": p.name, "description": p.description, "builtin": p.builtin}
            for p in _SHAPES.values()
        ],
        "styles": [
            {"id": p.name, "description": p.description, "builtin": p.builtin}
            for p in _STYLES.values()
        ],
    }


__all__ = [
    "DiagramStylePlugin",
    "DiagramTypePlugin",
    "NodeShapePlugin",
    "get_diagram_style",
    "get_diagram_type",
    "get_node_shape",
    "list_diagram_extensions",
    "register_diagram_style",
    "register_diagram_type",
    "register_node_shape",
    "registered_diagram_styles",
    "registered_diagram_types",
    "registered_node_shapes",
    "unregister_diagram_extension",
]
