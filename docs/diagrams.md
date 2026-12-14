# Diagram Engine v2 (Phase 3)

IconCraft Diagram Engine v2 upgrades architectural diagrams, flowcharts, and Mermaid sources from raw SVG boxes into a dual-layer HTML/CSS + SVG rendering pipeline backed by offline layout and sketch engines.

## Aesthetic Modes (`--diagram-style`)

- **`xyflow-modern`**: Dual-layer HTML/CSS node cards with edge handle ports, multi-layer soft shadows, frosted edge label pills, and smooth Bezier / rounded orthogonal SVG paths (`r=16px`).
- **`d2-executive`**: Structured consulting and engineering architecture aesthetic with crisp cluster frames, clean orthogonal connectors, and restrained `ThemeTokens` contrast tiers.
- **`excalidraw-sketch`**: Offline `Rough.js` hand-drawn rendering with organic node outlines and sketched arrow routes themed directly from `ThemeTokens`.

## Topologies & Offline Layout Engines

Diagram Engine v2 supports `layered-arch`, `dag-flow`, `swimlane`, `flywheel`, `funnel`, `timeline`, and `hub-spoke` topologies via [`iconcraft/diagrams/solver.py`](file:///home/antigravity/Walnut017/IconCraft/iconcraft/diagrams/solver.py) and [`iconcraft/diagrams/router.py`](file:///home/antigravity/Walnut017/IconCraft/iconcraft/diagrams/router.py):

- **Offline `ELK.js` (`elkjs@0.12.2`)**: Bundled in [`iconcraft/vendor/elk.bundled.js.gz`](file:///home/antigravity/Walnut017/IconCraft/iconcraft/vendor/elk.bundled.js.gz) and SHA-256 verified at load time. Computes layered hierarchical layouts with shared cluster spacing in local Node.js, falling back to deterministic Python layout when Node.js is absent.
- **Dedicated Geometric Solvers**: Specialized layout solvers handle horizontal/vertical `swimlane` grids, polar `flywheel` rings, tapered `funnel` stages, alternating `timeline` tracks, and radial `hub-spoke` diagrams.
- **Smart Edge Routing**: Converts solver waypoints into smooth cubic Bezier curves or rounded orthogonal paths (`router.py`), routes `feedback` edges cleanly as dashed outer loops, and centers non-overlapping label pills along each segment.

## Mermaid Dual-Track Pipeline

When passing `--mermaid` or any `.mmd` file, [`iconcraft/diagrams/mermaid_bridge.py`](file:///home/antigravity/Walnut017/IconCraft/iconcraft/diagrams/mermaid_bridge.py) routes automatically between two offline tracks:

1. **Flowchart Upgrade Track**: Mermaid flowcharts/graphs (`-->`, `-.->`, `==>`, `subgraph`) are parsed into normalized `DiagramSpec` structures, enriched with bilingual semantic icon matches (`score >= 45`), and rendered with `xyflow-modern`, `d2-executive`, or `excalidraw-sketch`.
2. **Themed Runtime Track**: Non-flowchart diagrams (e.g., `sequenceDiagram`) render offline using bundled [`iconcraft/vendor/mermaid.min.js.gz`](file:///home/antigravity/Walnut017/IconCraft/iconcraft/vendor/mermaid.min.js.gz) (`mermaid@12.4.1`) with theme variables synthesized from `ThemeTokens`.

## Offline Browser & Vector Outputs

- Script-enabled local renders (`excalidraw-sketch` and Mermaid runtime) run under strict offline isolation (`allow_local_scripts=True` with `offline=True` and route blocking for all non-`file://`/`data:` URLs).
- Every `export_diagram` / `export_mermaid` run emits deterministic standalone `diagram.svg`, `diagram.html`, `diagram_meta.json`, and `ATTRIBUTION.md`, plus optional `@2x` Retina `diagram.png` (`--png`) and OOXML shape/connector `diagram.pptx` (`--pptx`).

## CLI Usage

```sh
python3 -m iconcraft diagram examples/diagram_arch.json --out build/arch --png --pptx
python3 -m iconcraft diagram examples/diagram_swimlane.json --out build/swimlane --diagram-style d2-executive --png
python3 -m iconcraft diagram examples/diagram_flowchart.mmd --out build/sketch --diagram-style excalidraw-sketch --style editorial-warm --png
python3 -m iconcraft diagram examples/diagram_sequence.mmd --out build/seq --mermaid --style linear-dark --png
```

Custom brand derivation is supported directly via `--brand "#RRGGBB"` alongside `--style` and `--title`.

## Python API

`iconcraft.diagrams` exposes `normalize_diagram_spec`, `solve_diagram`, `route_edges`, `render_diagram_svg`, `render_diagram_html`, `export_diagram`, and `export_mermaid`.
