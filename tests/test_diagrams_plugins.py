"""Tests for Stage 5 diagram plugin registry & export compiler bridge."""
from __future__ import annotations

import re
import unittest

from iconcraft.diagrams import (
    list_diagram_extensions,
    normalize_diagram_spec,
    register_diagram_style,
    register_diagram_type,
    register_node_shape,
    render_diagram_html,
    render_diagram_svg,
    solve_diagram,
    unregister_diagram_extension,
)
from iconcraft.diagrams.router import route_edges
from iconcraft.export import compile_spec


class DiagramPluginsAndBridgeTest(unittest.TestCase):
    def test_plugin_registration_dispatch_and_cleanup(self) -> None:
        try:
            register_diagram_type(
                "custom-matrix",
                label_zh="自定义矩阵",
                description="Test plugin type",
                tags=("matrix",),
            )
            register_node_shape(
                "hex-pill",
                description="Custom hex node",
                html_renderer=lambda node, idx, **kw: f'<div class="custom-hex" data-node="{node.id}">{node.label}</div>',
            )
            register_diagram_style(
                "blueprint-test",
                description="Custom style CSS",
                css_overrides=".dg-canvas { outline: 1px dashed #2563EB; }",
            )
            exts = list_diagram_extensions()
            self.assertTrue(any(t["id"] == "custom-matrix" for t in exts["types"]))

            spec = normalize_diagram_spec({
                "schema_version": 2,
                "title": "Plugin Test",
                "style": "apple-minimal",
                "diagram_type": "custom-matrix",
                "diagram_style": "blueprint-test",
                "nodes": [
                    {"id": "a", "label": "Alpha", "shape": "hex-pill"},
                    {"id": "b", "label": "Beta"},
                ],
                "edges": [{"from": "a", "to": "b", "label": "next"}],
            })
            layout = solve_diagram(spec)
            routed = route_edges(layout)
            html_out, _, _ = render_diagram_html(spec, layout, routed)
            self.assertIn('class="custom-hex"', html_out)
            self.assertIn("outline: 1px dashed #2563EB", html_out)
            svg_out, _, _, _ = render_diagram_svg(spec, layout=layout, routed=routed)
            self.assertIn("<svg", svg_out)
        finally:
            unregister_diagram_extension("type", "custom-matrix")
            unregister_diagram_extension("shape", "hex-pill")
            unregister_diagram_extension("style", "blueprint-test")

    def test_compile_spec_bridges_multiple_diagrams_media_and_font_overrides(self) -> None:
        spec = {
            "title": "Bridge Test",
            "preset": "slide-16x9",
            "theme": "apple-minimal",
            "backdrop": "backdrop/aurora-mesh-light",
            "display_font": "lxgw-wenkai",
            "body_font": "noto-sans-sc",
            "blocks": [
                {
                    "type": "diagram",
                    "title": "Pipeline",
                    "mermaid": "flowchart LR\n  A[Ingest] --> B[Validate] --> C[Export]",
                },
                {
                    "type": "diagram",
                    "title": "Handshake",
                    "mermaid": "sequenceDiagram\n  Client->>Server: request\n  Server-->>Client: ok",
                },
                {
                    "type": "media",
                    "media": "texture/xuan-speckle",
                    "caption": "Xuan Paper Texture",
                    "height": 120,
                },
            ],
        }
        doc = compile_spec(spec)
        self.assertIn("ic-diagram-frame", doc.html)
        self.assertIn("ic-media-frame", doc.html)
        self.assertIn("data:image/svg+xml;base64,", doc.html)
        self.assertIn("IC-lxgw-wenkai", doc.html)
        # Ensure zero duplicate SVG IDs across multiple embedded diagrams
        ids = re.findall(r'\bid="([^"]+)"', doc.html)
        self.assertEqual(len(ids), len(set(ids)), f"Duplicate SVG IDs found: {len(ids) - len(set(ids))}")


if __name__ == "__main__":
    unittest.main()
