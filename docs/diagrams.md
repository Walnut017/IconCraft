# Diagram Engine v2 (Phase 3)

IconCraft Diagram Engine v2 upgrades architectural diagrams, flowcharts, and Mermaid sources from raw SVG boxes into a dual-layer HTML/CSS + SVG rendering pipeline backed by offline layout and sketch engines.

## Aesthetic Modes (`--diagram-style`)

- **`xyflow-modern`**: Dual-layer HTML/CSS node cards with edge handle ports, multi-layer soft shadows, frosted edge label pills, and smooth Bezier / rounded orthogonal SVG paths (`r=16px`).
- **`d2-executive`**: Structured consulting and engineering architecture aesthetic with crisp cluster frames, clean orthogonal connectors, and restrained `ThemeTokens` contrast tiers.
- **`excalidraw-sketch`**: Offline `Rough.js` hand-drawn rendering with organic node outlines and sketched arrow routes themed directly from `ThemeTokens`.

## Topologies, Polymorphic Shapes & Offline Solvers

Diagram Engine v2 supports 8 topologies (`layered-arch`, `dag-flow`, `swimlane`, `flywheel`, `funnel`, `timeline`, `hub-spoke`, and `sequence`) via [`iconcraft/diagrams/solver.py`](file:///home/antigravity/Walnut017/IconCraft/iconcraft/diagrams/solver.py) and [`iconcraft/diagrams/router.py`](file:///home/antigravity/Walnut017/IconCraft/iconcraft/diagrams/router.py):

- **Polymorphic Node Library (`NODE_SHAPES`)**: Nodes support explicit or auto-resolved shapes (`capsule`, `gradient-hero`, `split-band`, `layered-stack`, `diamond-gate`, `editorial-note`, `metric-kpi`, `glass-tile`, plus `actor` for sequence lifelines) rather than cloning a single uniform rectangle—covering HTML/CSS, SVG, PPTX, and Rough.js `excalidraw-sketch` rendering.
- **Offline `ELK.js` (`elkjs@0.12.2`)**: Bundled in [`iconcraft/vendor/elk.bundled.js.gz`](file:///home/antigravity/Walnut017/IconCraft/iconcraft/vendor/elk.bundled.js.gz) and SHA-256 verified at load time. Computes layered hierarchical layouts with shared cluster spacing in local Node.js, falling back to deterministic Python layout when Node.js is absent.
- **Integrated Geometric & Sequence Solvers**: Specialized solvers handle `swimlane` grids, integrated concentric polar `flywheel` dials (with radial spokes anchored to each stage card and tangential orbital arcs), `funnel` tiers with retention micro-bars, alternating `timeline` tracks, radial `hub-spoke` layouts, and pairwise collision-free `sequence` columns with activation span depth stacks and fragment boxes.
- **Edge Craft & Routing**: Converts solver waypoints into cubic Bezier or rounded orthogonal paths (`router.py`) with translucent primary flow auras, mid-path directional chevrons, diamond branch pips, `feedback` dashed outer loops, and non-overlapping label pills.

## Mermaid Dual-Track Pipeline

When passing `--mermaid` or any `.mmd` file, [`iconcraft/diagrams/mermaid_bridge.py`](file:///home/antigravity/Walnut017/IconCraft/iconcraft/diagrams/mermaid_bridge.py) routes automatically between two offline tracks:

1. **Native Engine Upgrade Track**: Mermaid flowcharts/graphs (`-->`, `-.->`, `==>`, `subgraph`) and `sequenceDiagram` specifications (`participant`/`actor`, `autonumber`, `activate`/`deactivate`/`+`/`-`, `alt`/`else`/`opt`/`loop`/`par`/`rect`, `Note`, sync/async/self arrows) are parsed into normalized `DiagramSpec` structures, enriched with semantic icon matches, and rendered natively with `xyflow-modern`, `d2-executive`, or `excalidraw-sketch`.
2. **Themed Runtime Track**: Other Mermaid diagrams (such as `stateDiagram-v2`, `erDiagram`, `gantt`, and `sankey`) render offline using bundled [`iconcraft/vendor/mermaid.min.js.gz`](file:///home/antigravity/Walnut017/IconCraft/iconcraft/vendor/mermaid.min.js.gz) (`mermaid@12.4.1`) with theme variables synthesized from `ThemeTokens`.

## Offline Browser & Vector Outputs

- Script-enabled local renders (`excalidraw-sketch` and Mermaid runtime) run under strict offline isolation (`allow_local_scripts=True` with `offline=True` and route blocking for all non-`file://`/`data:` URLs).
- Every `export_diagram` / `export_mermaid` run emits deterministic standalone `diagram.svg`, `diagram.html`, `diagram_meta.json`, and `ATTRIBUTION.md`, plus optional `@2x` Retina `diagram.png` (`--png`) and OOXML shape/connector `diagram.pptx` (`--pptx`).

## CLI Usage

```sh
python3 -m iconcraft diagram examples/diagram_arch.json --out build/arch --png --pptx
python3 -m iconcraft diagram examples/diagram_swimlane.json --out build/swimlane --diagram-style d2-executive --png
python3 -m iconcraft diagram examples/diagram_flowchart.mmd --out build/sketch --diagram-style excalidraw-sketch --style editorial-warm --png
python3 -m iconcraft diagram examples/diagram_sequence.mmd --out build/seq --mermaid --style apple-minimal --brand "#0EA5E9" --png
```

Custom brand derivation is supported directly via `--brand "#RRGGBB"` alongside `--style` and `--title`.

## Python API

`iconcraft.diagrams` exposes `DIAGRAM_TYPES`, `NODE_SHAPES`, `normalize_diagram_spec`, `is_mermaid_sequence`, `mermaid_sequence_to_diagram_spec`, `solve_diagram`, `route_edges`, `render_diagram_svg`, `render_diagram_html`, `export_diagram`, and `export_mermaid`.
