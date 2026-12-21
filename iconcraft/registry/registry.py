"""Unified offline resource scheduler & tree-shaking bundler for IconCraft v3.0.

Connects all self-contained vaults (21,393 icons, 17 font packs / 9 font modes,
10 design recipes + Open Props / Radix / Open Color tokens, 18 curated SVG shapes,
7 offline vector charts, 7 multi-medium export presets, 6 arrow renderers + DOM xarrows,
15 editorial annotations, 4 SHA-256 vendor bundles, 16 static/browser lint rules)
under a single cross-LLM discovery and bundling interface.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Sequence

from iconcraft import search as icon_search
from iconcraft.catalog import Catalog
from iconcraft.charts import CHART_KINDS, CHART_METADATA
from iconcraft.components import (
    CSS_LAYERS,
    layers_for_components,
    load_component_css,
    load_component_registry,
)
from iconcraft.export.presets import CANVAS_PRESETS
from iconcraft.fonts.vault import FontVault, get_vault
from iconcraft.lint import LINT_RULES
from iconcraft.primitives import (
    ARROW_HEAD_STYLES,
    ARROW_LINE_STYLES,
    ARROW_TAIL_STYLES,
    XARROW_PATHS,
    load_shape,
    load_shape_registry,
    rough_script_tag,
    xarrows_runtime_tags,
)
from iconcraft.tokens import primitives as token_primitives
from iconcraft.tokens import serialize as token_serialize
from iconcraft.tokens import system as token_system

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_VENDOR_MANIFEST = _REPO_ROOT / "iconcraft" / "vendor" / "manifest.json"
_VENDOR_DIR = _REPO_ROOT / "iconcraft" / "vendor"

_ARROW_METADATA: dict[str, dict[str, Any]] = {
    "curved": {
        "id": "curved",
        "title": "Curved Asymmetric Flow Arrow (perfect-arrows)",
        "tags": ["arrow", "curve", "flow", "connector", "bezier", "弧线", "箭头"],
        "supports_dom": True,
        "xarrow_path": "perfect",
        "supports_svg": True,
        "heads": list(ARROW_HEAD_STYLES),
        "tails": list(ARROW_TAIL_STYLES),
    },
    "straight": {
        "id": "straight",
        "title": "Precision Straight Vector Connector",
        "tags": ["arrow", "straight", "linear", "connector", "直线", "箭头"],
        "supports_dom": True,
        "xarrow_path": "straight",
        "supports_svg": True,
        "heads": list(ARROW_HEAD_STYLES),
        "tails": list(ARROW_TAIL_STYLES),
    },
    "orthogonal": {
        "id": "orthogonal",
        "title": "Rounded-Elbow 90-Degree Architecture Connector",
        "tags": ["arrow", "orthogonal", "elbow", "grid", "architecture", "折线", "直角"],
        "supports_dom": True,
        "xarrow_path": "grid",
        "supports_svg": True,
        "heads": list(ARROW_HEAD_STYLES),
        "tails": list(ARROW_TAIL_STYLES),
    },
    "dashed": {
        "id": "dashed",
        "title": "Dashed Dependency / Async Signal Arrow",
        "tags": ["arrow", "dashed", "async", "optional", "dependency", "虚线"],
        "supports_dom": True,
        "xarrow_path": "smooth",
        "supports_svg": True,
        "heads": list(ARROW_HEAD_STYLES),
        "tails": list(ARROW_TAIL_STYLES),
    },
    "tapered": {
        "id": "tapered",
        "title": "Calligraphic Tapered Freehand Pointer Arrow",
        "tags": ["arrow", "tapered", "freehand", "brush", "callout", "手写", "渐细"],
        "supports_dom": False,
        "xarrow_path": None,
        "supports_svg": True,
        "heads": list(ARROW_HEAD_STYLES),
        "tails": list(ARROW_TAIL_STYLES),
    },
    "gradient": {
        "id": "gradient",
        "title": "Dual-Stop Linear Gradient Data-Flow Arrow",
        "tags": ["arrow", "gradient", "flow", "pipeline", "渐变"],
        "supports_dom": True,
        "xarrow_path": "smooth",
        "supports_svg": True,
        "heads": list(ARROW_HEAD_STYLES),
        "tails": list(ARROW_TAIL_STYLES),
    },
}

_ANNOTATION_METADATA: dict[str, dict[str, Any]] = {
    "freehand-underline": {
        "id": "freehand-underline",
        "engine": "freehand",
        "title": "Organic Brush Underline",
        "tags": ["underline", "brush", "handdrawn", "emphasis", "下划线", "手绘"],
    },
    "freehand-double-underline": {
        "id": "freehand-double-underline",
        "engine": "freehand",
        "title": "Editorial Double Brush Underline",
        "tags": ["underline", "double", "editorial", "emphasis", "双下划线"],
    },
    "freehand-wave": {
        "id": "freehand-wave",
        "engine": "freehand",
        "title": "Wavy Emphasis Squiggle Underline",
        "tags": ["wave", "squiggle", "underline", "波浪线", "批注"],
    },
    "freehand-circle": {
        "id": "freehand-circle",
        "engine": "freehand",
        "title": "Hand-Circled Callout Loop",
        "tags": ["circle", "loop", "highlight", "callout", "圈选", "手绘圈"],
    },
    "freehand-highlighter": {
        "id": "freehand-highlighter",
        "engine": "freehand",
        "title": "Translucent Marker Highlighter Wash",
        "tags": ["highlighter", "marker", "wash", "荧光笔", "高亮"],
    },
    "freehand-bracket": {
        "id": "freehand-bracket",
        "engine": "freehand",
        "title": "Margin Callout Brush Bracket",
        "tags": ["bracket", "margin", "brace", "note", "花括号", "批注"],
    },
    "freehand-arrow": {
        "id": "freehand-arrow",
        "engine": "freehand",
        "title": "Hand-Sketched Pointer Annotation Arrow",
        "tags": ["arrow", "sketch", "callout", "pointer", "手绘箭头"],
    },
    "rough-rectangle": {
        "id": "rough-rectangle",
        "engine": "rough",
        "title": "Sketch-Framed Card / Box Overlay",
        "tags": ["rough", "sketch", "rectangle", "box", "frame", "草图框"],
    },
    "rough-circle": {
        "id": "rough-circle",
        "engine": "rough",
        "title": "Hand-Sketched Badge Circle",
        "tags": ["rough", "sketch", "circle", "badge", "手绘圆"],
    },
    "rough-ellipse": {
        "id": "rough-ellipse",
        "engine": "rough",
        "title": "Sketch Halo Focus Ellipse",
        "tags": ["rough", "sketch", "ellipse", "halo", "椭圆"],
    },
    "rough-line": {
        "id": "rough-line",
        "engine": "rough",
        "title": "Sketch Divider / Connector Line",
        "tags": ["rough", "sketch", "line", "divider", "草图线"],
    },
    "rough-polygon": {
        "id": "rough-polygon",
        "engine": "rough",
        "title": "Sketch Multi-Vertex Polygon / Banner",
        "tags": ["rough", "sketch", "polygon", "shape", "多边形"],
    },
    "rough-curve": {
        "id": "rough-curve",
        "engine": "rough",
        "title": "Sketch Spline Flow Curve",
        "tags": ["rough", "sketch", "curve", "spline", "曲线"],
    },
    "rough-arc": {
        "id": "rough-arc",
        "engine": "rough",
        "title": "Sketch Circular Sector / Arc Accent",
        "tags": ["rough", "sketch", "arc", "gauge", "弧线"],
    },
    "rough-arrow": {
        "id": "rough-arrow",
        "engine": "rough",
        "title": "Sketch Winged Diagram Arrow",
        "tags": ["rough", "sketch", "arrow", "diagram", "草图箭头"],
    },
}


@dataclass
class ResourceBundle:
    """Tree-shaken set of CSS, icons, shapes, components, and runtime tags for one artifact."""

    theme_name: str
    font_mode: str
    theme: token_system.ThemeTokens
    css: str
    component_css: str = ""
    component_layers: tuple[str, ...] = ()
    icons: dict[str, dict[str, Any]] = field(default_factory=dict)
    shapes: dict[str, str] = field(default_factory=dict)
    components: dict[str, dict[str, Any]] = field(default_factory=dict)
    arrows: dict[str, dict[str, Any]] = field(default_factory=dict)
    annotations: dict[str, dict[str, Any]] = field(default_factory=dict)
    vendor_tags: str = ""

    def render_head(self) -> str:
        blocks = [f"<style data-ic-bundle=\"{self.theme_name}\">\n{self.css}\n</style>"]
        if self.component_css:
            blocks.append(f"<style data-ic-components=\"{','.join(self.component_layers)}\">\n{self.component_css}\n</style>")
        if self.vendor_tags:
            blocks.append(self.vendor_tags)
        return "\n".join(blocks)

    def to_dict(self) -> dict[str, Any]:
        return {
            "theme": self.theme_name,
            "font_mode": self.font_mode,
            "css_bytes": len(self.css.encode("utf8")),
            "component_css_bytes": len(self.component_css.encode("utf8")),
            "component_layers": list(self.component_layers),
            "icons": {k: {"id": v["id"], "label": v["label"]} for k, v in self.icons.items()},
            "shapes": list(self.shapes.keys()),
            "components": list(self.components.keys()),
            "arrows": list(self.arrows.keys()),
            "annotations": list(self.annotations.keys()),
            "has_vendor_tags": bool(self.vendor_tags),
        }


class DesignRegistry:
    """Unified offline asset & primitive orchestrator."""

    def __init__(self, vault: FontVault | None = None, catalog: Catalog | None = None) -> None:
        self._vault = vault
        self._catalog = catalog
        self._shapes_reg: dict[str, Any] | None = None
        self._components_reg: dict[str, Any] | None = None
        self._vendor_reg: dict[str, Any] | None = None

    @property
    def vault(self) -> FontVault:
        if self._vault is None:
            self._vault = get_vault()
        return self._vault

    @property
    def catalog(self) -> Catalog:
        if self._catalog is None:
            self._catalog = Catalog()
        return self._catalog

    def _shapes_registry(self) -> dict[str, Any]:
        if self._shapes_reg is None:
            self._shapes_reg = load_shape_registry()
        return self._shapes_reg

    def _components_registry(self) -> dict[str, Any]:
        if self._components_reg is None:
            self._components_reg = load_component_registry()
        return self._components_reg

    def _vendor_registry(self) -> dict[str, Any]:
        if self._vendor_reg is None:
            if _VENDOR_MANIFEST.is_file():
                self._vendor_reg = json.loads(_VENDOR_MANIFEST.read_text(encoding="utf8"))
            else:
                self._vendor_reg = {}
        return self._vendor_reg

    def summary(self) -> dict[str, int]:
        from iconcraft.agents import AGENT_TARGETS, MCP_TOOL_NAMES
        from iconcraft.diagrams import list_diagram_extensions
        from iconcraft.media_vault import load_media_registry

        shapes_map = load_shape_registry(include_user=True).get("shapes", {})
        comps_map = self._components_registry().get("components", {})
        media_map = load_media_registry(include_user=True).get("media", {})
        diag_exts = list_diagram_extensions()
        scales = token_primitives.list_color_scales()
        from iconcraft.composer import ARCHETYPES, ART_DIRECTIONS
        return {
            "icons": len(self.catalog.icons),
            "icon_packs": len(self.catalog.packs),
            "fonts": len(self.vault.fonts),
            "font_modes": len(self.vault.modes),
            "themes": len(token_system.RECIPES),
            "radix_scales": len(scales["radix_scales"]),
            "open_color_hues": len(scales["open_color_hues"]),
            "shapes": len(shapes_map),
            "media": len(media_map),
            "charts": len(CHART_KINDS),
            "diagram_types": len(diag_exts["types"]),
            "export_presets": len(CANVAS_PRESETS),
            "components": len(comps_map),
            "css_layers": len(CSS_LAYERS),
            "lint_rules": len(LINT_RULES),
            "arrows": len(ARROW_LINE_STYLES),
            "xarrow_paths": len(XARROW_PATHS),
            "annotations": len(_ANNOTATION_METADATA),
            "vendor_bundles": len(self._vendor_registry()),
            "mcp_tools": len(MCP_TOOL_NAMES),
            "agent_targets": len(AGENT_TARGETS),
            "archetypes": len(ARCHETYPES),
            "art_directions": len(ART_DIRECTIONS),
        }

    def verify_all(self) -> dict[str, Any]:
        from iconcraft.media_vault import load_media_registry

        errors: list[str] = []
        vault_info: dict[str, Any] = {}
        try:
            vault_info = self.vault.verify_all()
        except Exception as exc:
            errors.append(f"design_system lock check failed: {exc}")

        vendor_ok = 0
        for name, meta in self._vendor_registry().items():
            gz_path = _VENDOR_DIR / name
            if not gz_path.is_file():
                errors.append(f"missing vendor bundle: {name}")
                continue
            raw_gz = gz_path.read_bytes()
            if len(raw_gz) != meta.get("gz_bytes"):
                errors.append(f"vendor bundle size mismatch: {name}")
                continue
            if hashlib.sha256(raw_gz).hexdigest() != meta.get("sha256"):
                errors.append(f"vendor bundle sha256 mismatch: {name}")
                continue
            vendor_ok += 1

        shapes_map = load_shape_registry(include_user=False).get("shapes", {})
        shapes_ok = 0
        for sid, smeta in shapes_map.items():
            spath = _REPO_ROOT / "design_system" / smeta["file"]
            if not spath.is_file():
                errors.append(f"missing curated shape SVG: {sid}")
                continue
            shapes_ok += 1

        media_map = load_media_registry(include_user=False).get("media", {})
        media_ok = 0
        for mid, mmeta in media_map.items():
            mpath = _REPO_ROOT / "design_system" / mmeta["file"]
            if not mpath.is_file():
                errors.append(f"missing media vault asset: {mid}")
                continue
            media_ok += 1

        comps_reg = self._components_registry()
        for layer, rel in comps_reg.get("css_layers", {}).items():
            cpath = _REPO_ROOT / "design_system" / rel
            if not cpath.is_file():
                errors.append(f"missing component CSS layer: {layer} ({rel})")
        components_ok = len(comps_reg.get("components", {}))

        stats = self.summary()
        return {
            "ok": not errors,
            "errors": errors,
            "locked_files": vault_info.get("locked_files", 0),
            "locked_fonts": vault_info.get("locked_fonts", 0),
            "vendor_bundles": vendor_ok,
            "shapes": shapes_ok,
            "media": media_ok,
            "components": components_ok,
            "summary": stats,
        }

    def list_resources(self, kind: str | None = None, *, category: str | None = None) -> dict[str, Any]:
        norm = (kind or "all").lower().rstrip("s") if kind else "all"
        out: dict[str, Any] = {}

        if norm in ("all", "shape"):
            items = list(load_shape_registry(include_user=True).get("shapes", {}).values())
            if category:
                items = [x for x in items if x.get("category") == category]
            out["shapes"] = [
                {"id": x["id"], "category": x["category"], "title": x["title"], "tags": x["tags"]}
                for x in items
            ]

        if norm in ("all", "component"):
            items = list(self._components_registry().get("components", {}).values())
            if category:
                items = [x for x in items if x.get("category") == category]
            out["components"] = [
                {
                    "id": x["id"],
                    "category": x["category"],
                    "title": x["title"],
                    "title_zh": x.get("title_zh", x["title"]),
                    "css_layers": x.get("css_layers", []),
                    "tags": x.get("tags", []),
                }
                for x in items
            ]

        if norm in ("all", "arrow"):
            out["arrows"] = list(_ARROW_METADATA.values())
            out["arrow_heads"] = list(ARROW_HEAD_STYLES)
            out["arrow_tails"] = list(ARROW_TAIL_STYLES)
            out["xarrow_paths"] = list(XARROW_PATHS)

        if norm in ("all", "annotation"):
            items = list(_ANNOTATION_METADATA.values())
            if category:
                items = [x for x in items if x.get("engine") == category]
            out["annotations"] = items

        if norm in ("all", "font"):
            fonts = self.vault.list_fonts()
            if category:
                fonts = [f for f in fonts if f.get("category") == category]
            out["fonts"] = fonts

        if norm in ("all", "font_mode", "mode"):
            out["font_modes"] = self.vault.list_modes()

        if norm in ("all", "theme", "recipe"):
            out["themes"] = [
                {
                    "id": name,
                    "brand": spec.brand,
                    "accent": spec.accent,
                    "mode": spec.mode,
                    "font_mode": spec.font_mode,
                    "neutral_hue": spec.neutral_hue,
                }
                for name, spec in token_system.RECIPES.items()
            ]

        if norm in ("all", "color"):
            out["colors"] = token_primitives.list_color_scales()

        if norm in ("all", "vendor"):
            out["vendor"] = [
                {
                    "id": k,
                    "package": v.get("package"),
                    "version": v.get("version"),
                    "license": v.get("license"),
                    "raw_bytes": v.get("raw_bytes"),
                }
                for k, v in self._vendor_registry().items()
            ]

        if norm in ("all", "icon_pack", "pack", "icon"):
            out["icon_packs"] = sorted(self.catalog.packs.keys())
            out["icon_count"] = len(self.catalog.icons)

        if norm in ("all", "chart"):
            out["charts"] = list(CHART_METADATA.values())

        if norm in ("all", "preset", "export_preset"):
            out["presets"] = [p.to_dict() for p in CANVAS_PRESETS.values()]

        if norm in ("all", "media"):
            from iconcraft.media_vault import load_media_registry
            items = list(load_media_registry(include_user=True).get("media", {}).values())
            if category:
                items = [x for x in items if x.get("category") == category]
            out["media"] = [{k: v for k, v in x.items() if not k.startswith("_")} for x in items]

        if norm in ("all", "diagram", "diagram_type"):
            from iconcraft.diagrams import list_diagram_extensions
            out["diagrams"] = list_diagram_extensions()

        if norm in ("all", "agent"):
            from iconcraft.agents import AGENT_TARGETS, MCP_TOOL_NAMES, agent_status
            out["agents"] = {"targets": list(AGENT_TARGETS), "mcp_tools": list(MCP_TOOL_NAMES), "status": agent_status()}

        if norm in ("all", "archetype"):
            from iconcraft.composer import list_archetypes
            out["archetypes"] = list_archetypes(preset=category)

        if norm in ("all", "art_direction", "art-direction"):
            from iconcraft.composer import list_art_directions
            out["art_directions"] = list_art_directions()

        return out

    def describe(self, resource_id: str) -> dict[str, Any]:
        rid = resource_id.strip()
        prefix, _, key = rid.partition(":") if ":" in rid else ("", "", rid)

        shapes_map = load_shape_registry(include_user=True).get("shapes", {})
        if (prefix in ("", "shape")) and key in shapes_map:
            meta = {k: v for k, v in shapes_map[key].items() if not k.startswith("_")}
            meta["kind"] = "shape"
            meta["python_usage"] = f'from iconcraft.primitives import load_shape; svg = load_shape("{key}", primary="#2563eb", secondary="#7c3aed")'
            return meta

        from iconcraft.media_vault import load_media_registry
        media_map = load_media_registry(include_user=True).get("media", {})
        if (prefix in ("", "media")) and key in media_map:
            meta = {k: v for k, v in media_map[key].items() if not k.startswith("_")}
            meta["kind"] = "media"
            meta["python_usage"] = f'from iconcraft.media_vault import media_img_tag; html = media_img_tag("{key}")'
            return meta

        from iconcraft.diagrams import get_diagram_type
        diag_plugin = get_diagram_type(key)
        if (prefix in ("", "diagram", "diagram_type")) and diag_plugin is not None:
            return {
                "id": diag_plugin.name,
                "kind": "diagram",
                "label_zh": diag_plugin.label_zh,
                "description": diag_plugin.description,
                "builtin": diag_plugin.builtin,
                "tags": list(diag_plugin.tags),
                "python_usage": f'from iconcraft.diagrams import solve_diagram, render_diagram_svg',
            }

        comps_map = self._components_registry().get("components", {})
        if (prefix in ("", "component")) and key in comps_map:
            meta = dict(comps_map[key])
            meta["kind"] = "component"
            return meta

        if (prefix in ("", "arrow")) and key in _ARROW_METADATA:
            meta = dict(_ARROW_METADATA[key])
            meta["kind"] = "arrow"
            meta["python_usage"] = (
                f'from iconcraft.primitives import get_box_to_box_arrow, render_arrow_svg; '
                f'svg = render_arrow_svg(get_box_to_box_arrow(0,0,120,60,240,120,120,60), line_style="{key}")'
            )
            return meta

        if (prefix in ("", "annotation")) and key in _ANNOTATION_METADATA:
            meta = dict(_ANNOTATION_METADATA[key])
            meta["kind"] = "annotation"
            meta["python_usage"] = (
                "from iconcraft.primitives import freehand_circle, render_freehand_svg"
                if meta["engine"] == "freehand"
                else f'from iconcraft.primitives import render_rough_overlay; html = render_rough_overlay(elements=[{{"kind": "{key.removeprefix("rough-")}", "target": "#box"}}])'
            )
            return meta

        if (prefix in ("", "theme")) and key in token_system.RECIPES:
            meta = asdict(token_system.RECIPES[key])
            meta["id"] = key
            meta["kind"] = "theme"
            meta["python_usage"] = f'from iconcraft.tokens.system import get_theme; t = get_theme("{key}")'
            return meta

        if (prefix in ("", "font")) and key in self.vault.fonts:
            meta = dict(self.vault.fonts[key])
            meta["id"] = key
            meta["kind"] = "font"
            meta["python_usage"] = f'from iconcraft.fonts.vault import get_vault; css = get_vault().render_font_face_css(["{key}"])'
            return meta

        if (prefix in ("", "mode", "font_mode")) and key in self.vault.modes:
            meta = dict(self.vault.modes[key])
            meta["id"] = key
            meta["kind"] = "font_mode"
            meta["python_usage"] = f'from iconcraft.fonts.vault import get_vault; spec = get_vault().resolve_mode("{key}")'
            return meta

        if (prefix in ("", "chart")) and key in CHART_METADATA:
            meta = dict(CHART_METADATA[key])
            meta["kind"] = "chart"
            meta["python_usage"] = f'from iconcraft.charts import render_chart; svg = render_chart("{key}", ..., theme="apple-minimal")'
            return meta

        if (prefix in ("", "preset", "export_preset")) and key in CANVAS_PRESETS:
            meta = CANVAS_PRESETS[key].to_dict()
            meta["id"] = key
            meta["kind"] = "preset"
            meta["python_usage"] = f'from iconcraft.export import get_preset; p = get_preset("{key}")'
            return meta

        from iconcraft.composer import ARCHETYPES, ART_DIRECTIONS
        if (prefix in ("", "archetype")) and key in ARCHETYPES:
            meta = ARCHETYPES[key].to_dict()
            meta["kind"] = "archetype"
            meta["python_usage"] = f'from iconcraft.composer import get_archetype; a = get_archetype("{key}")'
            return meta

        if (prefix in ("", "art_direction", "art-direction")) and key in ART_DIRECTIONS:
            meta = ART_DIRECTIONS[key].to_dict()
            meta["kind"] = "art_direction"
            meta["python_usage"] = f'from iconcraft.composer import get_art_direction; ad = get_art_direction("{key}")'
            return meta

        if (prefix in ("", "vendor")) and key in self._vendor_registry():
            meta = dict(self._vendor_registry()[key])
            meta["id"] = key
            meta["kind"] = "vendor"
            meta["python_usage"] = f'from iconcraft.vendor import verify_and_extract; js = verify_and_extract("{key}")'
            return meta

        scales = token_primitives.list_color_scales()
        if prefix in ("", "color") and (key in scales["radix_scales"] or key in scales["open_color_hues"]):
            out: dict[str, Any] = {"id": key, "kind": "color"}
            if key in scales["radix_scales"]:
                out["radix_light"] = token_primitives.get_radix_scale(key, dark=False)
                out["radix_dark"] = token_primitives.get_radix_scale(key, dark=True)
            if key in scales["open_color_hues"]:
                out["open_color"] = token_primitives.get_open_color(key)
            out["python_usage"] = f'from iconcraft.tokens.primitives import get_radix_scale; scale = get_radix_scale("{key}")'
            return out

        icon_key = key if key in self.catalog.icons else rid
        if icon_key in self.catalog.icons:
            rec = self.catalog.icons[icon_key]
            return {
                "id": rec.id,
                "kind": "icon",
                "label": rec.label,
                "terms": list(rec.terms),
                "svg_bytes": len(rec.svg.encode("utf8")),
                "python_usage": f'from iconcraft.catalog import Catalog; svg = Catalog().icons["{rec.id}"].svg',
            }

        raise KeyError(f"Resource not found: {resource_id!r}")

    def search(self, query: str, *, kind: str | None = None, limit: int = 12) -> dict[str, Any]:
        q = query.strip().lower()
        terms = [t for t in q.replace("-", " ").replace("_", " ").split() if t]
        norm = (kind or "all").lower().rstrip("s") if kind else "all"

        def _score(haystack: str) -> int:
            low = haystack.lower()
            if not terms:
                return 1
            pts = 0
            for t in terms:
                if t in low:
                    pts += 10
            if q in low:
                pts += 15
            return pts

        matches: list[dict[str, Any]] = []

        if norm in ("all", "shape"):
            for sid, meta in load_shape_registry(include_user=True).get("shapes", {}).items():
                text = " ".join([sid, meta.get("category", ""), meta.get("title", ""), *meta.get("tags", [])])
                sc = _score(text)
                if sc > 0:
                    matches.append({"kind": "shape", "id": sid, "title": meta["title"], "category": meta["category"], "score": sc})

        if norm in ("all", "media"):
            from iconcraft.media_vault import load_media_registry
            for mid, meta in load_media_registry(include_user=True).get("media", {}).items():
                text = " ".join([mid, meta.get("category", ""), meta.get("title", ""), *meta.get("tags", [])])
                sc = _score(text)
                if sc > 0:
                    matches.append({"kind": "media", "id": mid, "title": meta["title"], "category": meta["category"], "score": sc})

        if norm in ("all", "diagram", "diagram_type"):
            from iconcraft.diagrams import list_diagram_extensions
            for dmeta in list_diagram_extensions()["types"]:
                text = " ".join([dmeta["id"], dmeta.get("label_zh", ""), dmeta.get("description", ""), *dmeta.get("tags", [])])
                sc = _score(text)
                if sc > 0:
                    matches.append({"kind": "diagram", "id": dmeta["id"], "title": dmeta.get("label_zh", dmeta["id"]), "score": sc})

        if norm in ("all", "component"):
            for cid, meta in self._components_registry().get("components", {}).items():
                text = " ".join([cid, meta.get("category", ""), meta.get("title", ""), meta.get("title_zh", ""), *meta.get("tags", [])])
                sc = _score(text)
                if sc > 0:
                    matches.append({"kind": "component", "id": cid, "title": meta.get("title_zh", meta["title"]), "category": meta["category"], "score": sc})

        if norm in ("all", "arrow"):
            for aid, meta in _ARROW_METADATA.items():
                text = " ".join([aid, meta["title"], *meta["tags"]])
                sc = _score(text)
                if sc > 0:
                    matches.append({"kind": "arrow", "id": aid, "title": meta["title"], "score": sc})

        if norm in ("all", "annotation"):
            for nid, meta in _ANNOTATION_METADATA.items():
                text = " ".join([nid, meta["engine"], meta["title"], *meta["tags"]])
                sc = _score(text)
                if sc > 0:
                    matches.append({"kind": "annotation", "id": nid, "engine": meta["engine"], "title": meta["title"], "score": sc})

        if norm in ("all", "theme", "recipe"):
            for tid, spec in token_system.RECIPES.items():
                text = f"{tid} {spec.mode} {spec.font_mode} {spec.neutral_hue}"
                sc = _score(text)
                if sc > 0:
                    matches.append({"kind": "theme", "id": tid, "title": tid, "score": sc})

        if norm in ("all", "font_mode", "mode"):
            for mid, mspec in self.vault.modes.items():
                text = f"{mid} {mspec.get('label_zh', '')} {mspec.get('display', '')} {mspec.get('body', '')}"
                sc = _score(text)
                if sc > 0:
                    matches.append({"kind": "font_mode", "id": mid, "title": mspec.get("label_zh", mid), "score": sc})

        if norm in ("all", "font"):
            for fid, fmeta in self.vault.fonts.items():
                text = f"{fid} {fmeta.get('display_name_zh', '')} {fmeta.get('display_name_en', '')} {fmeta.get('category', '')} {' '.join(fmeta.get('recommended_for', ()))}"
                sc = _score(text)
                if sc > 0:
                    matches.append({"kind": "font", "id": fid, "title": fmeta.get("display_name_zh", fid), "score": sc})

        if norm in ("all", "chart"):
            for cid, cmeta in CHART_METADATA.items():
                text = f"{cid} chart {cmeta.get('name_zh', '')} {cmeta.get('name_en', '')} {cmeta.get('description', '')}"
                sc = _score(text)
                if sc > 0:
                    matches.append({"kind": "chart", "id": cid, "title": cmeta.get("name_zh", cid), "score": sc})

        if norm in ("all", "preset", "export_preset"):
            for pid, pmeta in CANVAS_PRESETS.items():
                text = f"{pid} preset {pmeta.label_zh} {pmeta.aspect} {pmeta.media_type} {pmeta.notes}"
                sc = _score(text)
                if sc > 0:
                    matches.append({"kind": "preset", "id": pid, "title": pmeta.label_zh, "score": sc})

        if norm in ("all", "archetype"):
            from iconcraft.composer import ARCHETYPES
            for aid, ameta in ARCHETYPES.items():
                text = f"{aid} archetype {ameta.label_zh} {ameta.description} {' '.join(ameta.tags)}"
                sc = _score(text)
                if sc > 0:
                    matches.append({"kind": "archetype", "id": aid, "title": ameta.label_zh, "score": sc})

        if norm in ("all", "art_direction", "art-direction"):
            from iconcraft.composer import ART_DIRECTIONS
            for did, dmeta in ART_DIRECTIONS.items():
                text = f"{did} art direction {dmeta.label_zh} {dmeta.description} {' '.join(dmeta.tags)}"
                sc = _score(text)
                if sc > 0:
                    matches.append({"kind": "art_direction", "id": did, "title": dmeta.label_zh, "score": sc})

        matches.sort(key=lambda x: (-x["score"], x["kind"], x["id"]))
        result: dict[str, Any] = {
            "query": query,
            "matches": matches[:limit],
            "icons": [],
        }
        if norm in ("all", "icon"):
            ranked = icon_search.rank(self.catalog, query, family="all", top=min(8, limit))
            result["icons"] = ranked.get("candidates", [])
        return result

    def resolve_bundle(
        self,
        *,
        theme: str = "apple-minimal",
        brand: str | None = None,
        font_mode: str | None = None,
        display_font: str | None = None,
        heading_font: str | None = None,
        body_font: str | None = None,
        icons: Sequence[str] = (),
        shapes: Sequence[str] = (),
        components: Sequence[str] = (),
        arrows: Sequence[str] = (),
        annotations: Sequence[str] = (),
        include_xarrows: bool = False,
        include_rough: bool = False,
        include_ui_css: bool = False,
        include_prose: bool = False,
        include_display: bool = False,
        include_primitives_css: bool = False,
        inline_vendor: bool = False,
    ) -> ResourceBundle:
        if brand:
            theme_obj = token_system.derive_theme(
                brand,
                theme,
                font_mode=font_mode,
                display_font=display_font,
                heading_font=heading_font,
                body_font=body_font,
            )
        else:
            theme_obj = token_system.get_theme(
                theme,
                font_mode=font_mode,
                display_font=display_font,
                heading_font=heading_font,
                body_font=body_font,
            )
        resolved_mode = theme_obj.font_mode
        css = token_serialize.css(
            theme_obj,
            include_primitives=include_primitives_css,
            include_fonts=True,
        )

        resolved_icons: dict[str, dict[str, Any]] = {}
        for req in icons:
            key = req.strip()
            if not key:
                continue
            if key in self.catalog.icons:
                rec = self.catalog.icons[key]
                resolved_icons[key] = {"id": rec.id, "label": rec.label, "svg": rec.svg}
            else:
                ranked = icon_search.rank(self.catalog, key, family="all", top=1)
                cands = ranked.get("candidates", [])
                if cands:
                    top_id = cands[0]["id"]
                    rec = self.catalog.icons[top_id]
                    resolved_icons[key] = {"id": rec.id, "label": rec.label, "svg": rec.svg}

        resolved_shapes: dict[str, str] = {}
        for sid in shapes:
            resolved_shapes[sid] = load_shape(
                sid,
                primary=theme_obj.brand_primary,
                secondary=theme_obj.brand_secondary,
                verify=True,
            )

        comps_map = self._components_registry().get("components", {})
        resolved_components: dict[str, dict[str, Any]] = {}
        for cid in components:
            if cid not in comps_map:
                raise KeyError(f"Unknown component {cid!r}. Available: {sorted(comps_map)}")
            resolved_components[cid] = dict(comps_map[cid])

        needed_layers = set(layers_for_components(resolved_components.keys()))
        if include_ui_css:
            needed_layers.add("ui-base")
        if include_prose:
            needed_layers.add("prose")
        if include_display:
            needed_layers.add("display")
        ordered_layers = tuple(layer for layer in CSS_LAYERS if layer in needed_layers)
        comp_css = load_component_css(ordered_layers, verify=True) if ordered_layers else ""

        resolved_arrows = {
            aid: dict(_ARROW_METADATA[aid])
            for aid in arrows
            if aid in _ARROW_METADATA
        }
        resolved_annotations = {
            nid: dict(_ANNOTATION_METADATA[nid])
            for nid in annotations
            if nid in _ANNOTATION_METADATA
        }

        tags: list[str] = []
        if include_xarrows:
            tags.append(xarrows_runtime_tags(inline=inline_vendor))
        if include_rough or any(a.get("engine") == "rough" for a in resolved_annotations.values()):
            tags.append(rough_script_tag(inline=inline_vendor))

        return ResourceBundle(
            theme_name=theme,
            font_mode=resolved_mode,
            theme=theme_obj,
            css=css,
            component_css=comp_css,
            component_layers=ordered_layers,
            icons=resolved_icons,
            shapes=resolved_shapes,
            components=resolved_components,
            arrows=resolved_arrows,
            annotations=resolved_annotations,
            vendor_tags="\n".join(tags),
        )


_DEFAULT_REGISTRY: DesignRegistry | None = None


def get_registry() -> DesignRegistry:
    global _DEFAULT_REGISTRY
    if _DEFAULT_REGISTRY is None:
        _DEFAULT_REGISTRY = DesignRegistry()
    return _DEFAULT_REGISTRY


def reset_registry() -> None:
    global _DEFAULT_REGISTRY
    _DEFAULT_REGISTRY = None


__all__ = [
    "DesignRegistry",
    "ResourceBundle",
    "get_registry",
    "reset_registry",
]
