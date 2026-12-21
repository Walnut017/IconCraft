---
name: iconcraft
description: Offline-first visual design OS for AI agents (Codex, Claude Code, Antigravity, WorkBuddy, DeepSeek, Qwen). Provides 21,393 local SVG icons, 17 Chinese/Latin font packs across 9 modes, 10 WCAG AA themes, 14 scene archetypes, 8 art directions, DTCG Brand Kits, DOM-measured editable DrawingML PPTX, WeChat 2026 adapter, bounded Auto-Heal, 24-rule layered linter, and zero-loss MCP v4 (17 tools, ResourceLink). Zero external network APIs or CDNs.
---

# IconCraft v4.0 · Agent Operating Guide

Run commands from the repository root (`python3 -m iconcraft ...`), install globally via zero-dep NPX (`npx -y github:Walnut017/IconCraft`), use the zero-loss MCP v4 server, or import `iconcraft` in Python. Always deliver assets strictly **offline** (zero `https://` CDNs, fonts, or unverified third-party assets).

## 3-Step Golden Workflow (Recommended)

1. **`iconcraft plan outline.md --brand '#006B54' --out build/ir.json`** (`iconcraft_plan` MCP): Convert Markdown/outline into Canonical IR v4 with intent routing, anti-monotony archetype rhythm, cross-slide icon deduplication, and zero-loss pagination. Returns a compact summary + `ir_handle` (`ResourceLink`).
2. **`iconcraft compose build/ir.json --out build/out --formats html png pptx --pptx-mode editable`** (`iconcraft_compose` MCP): Export, lint (24 rules + ECMA-376), and run bounded Auto-Heal (<=2 rounds with monotonic rollback & `content_digest` lock).
3. **`iconcraft refine build/ir.json --page p02 --patch '{"density":"compact"}'`** (`iconcraft_refine` MCP): Surgically patch a single page or node without mutating sibling pages (SHA-256 Edit Locality).

## Legacy / Fine-Grained 5-Step Workflow

1. **Environment Health Check**
   ```sh
   python3 -m iconcraft doctor
   ```
   Verify `lock_verified: true`, `vendor_verified: true`, `fonts: 17`, `archetypes: 14`, `art_directions: 8`, `charts: 7`, `export_presets: 7`, `lint_rules: 24`, `mcp_tools: 17`, and available renderers (`chrome` / `playwright`). Never run `pip install` or curl external assets at runtime.

2. **Search & Inspect Exact Asset IDs (Never Guess Names)**
   ```sh
   python3 -m iconcraft catalog search "<keyword>"
   python3 -m iconcraft catalog icons "<chinese-or-english-concept>"
   python3 -m iconcraft catalog describe "<resource_id>"
   ```
   Supported ID prefixes for `describe`: `shape:`, `chart:`, `preset:`, `component:`, `arrow:`, `annotation:`, `theme:`, `font:`, `mode:`, `color:`, `vendor:`, or an icon ID such as `lucide/server`.

3. **Select Cohesive Theme, Font Mode, Shapes, Charts & Components**
   - Pick a theme from `catalog themes` (light, dark, consulting, editorial, or Chinese official/ink presets) and optional `--font-mode` from `catalog font-modes`.
   - Inspect HTML templates, charts, canvas presets, and minimal CSS layers before embedding:
     ```sh
     python3 -m iconcraft catalog components --source display/magic-card
     python3 -m iconcraft catalog charts --preview bar --theme apple-minimal
     python3 -m iconcraft catalog presets
     python3 -m iconcraft catalog shapes --preview seal/zhuwen --primary "#B91C1C"
     ```

4. **Resolve Tree-Shaken Bundle or Compile Multi-Medium Artifact**
   - **CLI Bundle (custom HTML authoring)**:
     ```sh
     python3 -m iconcraft bundle --theme weibei-ink --icons lucide/cpu lucide/layers --shapes seal/zhuwen --components display/stamp-title ui/card --format head-html
     ```
   - **Unified Multi-Medium Exporter (`iconcraft export`)**:
     ```sh
     python3 -m iconcraft export spec.json --out build/out_demo \
       --formats html portable-html wechat-html png pdf pptx
     ```
   - **Python API**:
     ```python
     from iconcraft.registry import get_registry
     from iconcraft.charts import bar_chart, donut_chart
     from iconcraft.export import export_artifact

     reg = get_registry()
     bundle = reg.resolve_bundle(
         theme="apple-minimal",
         font_mode="weibei-culture",
         icons=["lucide/layers"],
         shapes=["bg/waves-hero", "seal/zhuwen"],
         components=["ui/card", "display/stamp-title"],
         include_xarrows=True,
     )
     ```

5. **Run the Agent-First Visual Linter (`IC001`–`IC012` + `IC101`–`IC104`) Before Delivery**
   ```sh
   python3 -m iconcraft lint <output.html-or-dir> --strict --browser
   ```
   Fix **every** `error` and `warning` (`exit 3`) until `lint` passes cleanly with zero violations. When Chromium renders PNGs, inspect visually before finishing.

---

## Offline Design Vault Quick Reference

### 1. Themes (`catalog themes`, 10 presets)
| ID | Style & Tone | Default Font Mode |
|---|---|---|
| `apple-minimal` | Crisp light workspace (`#2563EB`) | `modern-tech` |
| `linear-dark` | Obsidian UI (`#818CF8` / `#C084FC`) | `modern-tech` |
| `editorial-warm` | Warm paper publication (`#B45309`) | `magazine-vintage` |
| `consulting-pro` | Executive navy briefing (`#1E3A8A`) | `executive-consult` |
| `xiaohongshu-pop` | Vivid consumer editorial (`#EC4899`) | `poster-impact` |
| `glass-aurora` | Translucent frosted gradient (`#0EA5E9`) | `modern-tech` |
| `gov-classic` | Restrained slate policy report (`#1E40AF`) | `gov-official` |
| `neo-brutal` | Bold dark ink geometry (`#F97316`) | `poster-impact` |
| `weibei-ink` | Xuan parchment & cinnabar cultural theme | `weibei-culture` |
| `gov-redhead` | Official Chinese red-header document (`#CC0000`) | `gov-official` |

Any brand hex can derive tokens dynamically: `catalog themes --brand "#0EA5E9" --mood consulting-pro --format css`.

### 2. Typography Modes (`catalog font-modes`, 9 modes across 17 WOFF2 font packs)
Includes variable full-weight CJK families `noto-sans-sc` (`100 900`), `noto-serif-sc` (`200 900`), and dual-weight `lxgw-wenkai` (`400` + `700`) so CJK headings/bold text render with authentic font weights without synthetic faux-bolding.
Modes: `modern-tech` · `gov-official` · `weibei-culture` (supports `supports_vertical`) · `calligraphy-editorial` · `poster-impact` · `magazine-vintage` · `executive-consult` · `sketch-whiteboard` · `mono-engineering`

### 3. Vector Primitives, Charts & Decorative Shapes
- **7 Offline Charts (`catalog charts`, `iconcraft.charts`)**: `bar` (vertical/horizontal/grouped), `line` (smooth/area), `donut`, `gauge`, `radar`, `heatmap`, `funnel` — pure ThemeTokens-bound SVG passing `validate_svg_v2` and `lint_svg --strict`.
- **18 Curated Shapes (`catalog shapes`)**: `bg/`, `accent/`, `texture/`, `divider/`, `frame/`, `seal/` (`zhuwen`, `baiwen`).
- **6 Arrow Line Styles (`catalog arrows`)**: `curved`, `straight`, `orthogonal`, `dashed`, `tapered`, `gradient` (+ `<ic-arrow>`).
- **15 Editorial Annotations (`catalog annotations`)**: 7 `perfect-freehand` brush strokes + 8 `rough.js` overlays.
- **21,393 Icons (`catalog icons`)**: `lucide`, `iconpark`, `tabler-*`, `phosphor*`, `remix-*`.

### 4. Multi-Medium Canvas Presets & Exports (`catalog presets`, `iconcraft export`)
- **7 Canvas Presets**: `slide-16x9` (`1920x1080`), `poster-a4` (`1240x1754`), `social-3x4` (`1080x1440`), `social-1x1` (`1080x1080`), `wechat-article` (`780px` fluid), `mobile-9x16` (`1080x1920`), `doc-a4` (`1240px` fluid).
- **6 Export Targets**: `html`, `portable-html` (unicode-range pruned Base64 WOFF2 single-file), `wechat-html` (css-var/color-mix evaluated + style inlined), `png`, `pdf`, `pptx` (pure-Python 16:9 OOXML multi-slide deck).

### 5. Commercial Components (`catalog components`, 18 templates across 3 CSS layers)
- `ui-base`: `ui/card`, `ui/alert`, `ui/badge`, `ui/table`, `ui/steps`, `ui/callout`
- `prose`: `prose/article`, `prose/gov-document`
- `display`: `display/gradient-title`, `display/stamp-title`, `display/magic-card`, `display/bento-spotlight`, `display/metric-ticker`, `display/terminal-window`, `display/browser-frame`, `display/shiny-badge`, `editorial/comparison-matrix`, `editorial/timeline-rail`

---

## Hard Rules Enforced by `iconcraft lint` (`IC001`–`IC012` + `IC101`–`IC104`)

- **IC001 / IC002**: Never emit `http://` or `https://` URLs or CDN links (`fonts.googleapis.com`, `jsdelivr`, `unpkg`, `cdnjs`). Use local `file://` font/vendor paths injected by `DesignRegistry.resolve_bundle()` or `portable-html` data URIs.
- **IC003 / IC010 / IC011**: Never hand-code complex `<svg>` drawings (`>4` shapes without IconCraft provenance). Always declare `x1/y1/x2/y2` on `<linearGradient>` and never include `<script>` or `on*=` inside SVG.
- **IC004 / IC005 / IC012**: Never hardcode raw hex palettes (`>3` literals) outside tokens; bind `var(--surface-bg)`, `var(--brand-primary)`, `var(--ink-primary)`. Maintain WCAG AA contrast (`>=4.5:1`).
- **IC006 / IC007**: Inside HTML `style="..."`, always wrap font families in **single quotes** (`style="font-family:'IC-noto-sans-sc',sans-serif;"`) and use only registered `IC-*` font names.
- **IC008 / IC009**: Avoid magic `z-index >= 1000` (use `--layer-1`..`--layer-5`) and avoid unbounded fixed widths `>= 1600px` without `max-width`.
- **IC101 / IC102 / IC103 / IC104 (`--browser`)**: Runtime Chromium checks verify computed contrast (`IC101`), clip/horizontal overflow (`IC102`), non-overlay sibling collisions (`IC103`), and theme whitespace/accent fill budget (`IC104`).

---

## Stage 5 Extensions: Media Vault, Ingest, Diagram Plugins, Editable PPTX & MCP

- **User Asset Space & Hot-Swap Ingest (`$ICONCRAFT_HOME` / `~/.iconcraft`)**:
  ```sh
  python3 -m iconcraft ingest icon logo.svg --name brand-mark
  python3 -m iconcraft ingest shape bg.svg --name custom-wave --category bg
  python3 -m iconcraft ingest font MyFont-Bold.woff2 --id my-font
  python3 -m iconcraft ingest media texture.png --id paper-v2 --category texture
  python3 -m iconcraft ingest batch ./drop_folder --kind icon
  python3 -m iconcraft ingest iconify --file ./my_pack.json --pack-id mypack
  python3 -m iconcraft ingest list
  ```
- **Local Media & Texture Vault (`catalog media`, 9 assets)**: `texture/{linen-paper,dot-matrix-card,blueprint-grid,xuan-speckle}`, `backdrop/{aurora-mesh-light,aurora-mesh-dark,glass-prism,editorial-vignette}`, `photo/nasa-earth`. Usable via `{"type": "media", ...}` blocks or top-level `"backdrop"` in PageSpec/DeckSpec.
- **Diagram Export Bridge & Plugins (`catalog diagrams`)**: Embed `{"type": "diagram", "mermaid": "..."}` or `{"type": "diagram", "spec": {...}}` directly in PageSpec/DeckSpec. Extend via `register_diagram_type`, `register_node_shape`, and `register_diagram_style`.
- **Editable Native DrawingML PPTX & Font Slot Overrides**:
  ```sh
  python3 -m iconcraft export deck.json --out build/deck --formats html png pptx --pptx-mode editable \
    --display-font lxgw-wenkai --body-font noto-sans-sc
  ```
- **Mainstream AI Agent & MCP Server (`14` tools, `8` resources)**:
  ```sh
  python3 -m iconcraft mcp                 # Stdio JSON-RPC 2.0 MCP server (2025-03-26)
  python3 -m iconcraft mcp --self-test     # Offline loopback verification
  python3 -m iconcraft agent status        # Check Codex / Claude Code / Antigravity / WorkBuddy / Generic
  python3 -m iconcraft agent init --target all --dir /path/to/workspace [--non-portable]
  ```
