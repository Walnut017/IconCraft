---
name: iconcraft
description: Offline-first visual design asset OS for AI agents (Codex, DeepSeek, Qwen, Gemini, Claude). Provides 21,393 local SVG icons, 15 full Chinese/Latin font packs across 9 typography modes, 3-tier Radix/Open-Color/Open-Props design tokens, 18 curated SVG shapes, 18 UI/Prose/Display components, live DOM connectors (ic-xarrows), freehand/rough annotations, and an automated 12-rule design linter (`iconcraft lint`). Zero external network APIs or CDNs.
---

# IconCraft v3.0 · Agent Operating Guide

Run commands from the repository root (`python3 -m iconcraft ...`) or import `iconcraft` in Python. Always deliver assets strictly **offline** (zero `https://` CDNs, fonts, or unverified third-party assets).

## Mandatory 5-Step Workflow

1. **Environment Health Check**
   ```sh
   python3 -m iconcraft doctor
   ```
   Verify `lock_verified: true`, `vendor_verified: true`, and available renderers (`chrome` / `playwright`). Never run `pip install` or curl external assets at runtime.

2. **Search & Inspect Exact Asset IDs (Never Guess Names)**
   ```sh
   python3 -m iconcraft catalog search "<keyword>"
   python3 -m iconcraft catalog icons "<chinese-or-english-concept>"
   python3 -m iconcraft catalog describe "<resource_id>"
   ```
   Supported ID prefixes for `describe`: `shape:`, `component:`, `arrow:`, `annotation:`, `theme:`, `font:`, `mode:`, `color:`, `vendor:`, or an icon ID such as `lucide/server`.

3. **Select Cohesive Theme, Font Mode, Shapes & Components**
   - Pick a theme from `catalog themes` (light, dark, consulting, editorial, or Chinese official/ink presets) and optional `--font-mode` from `catalog font-modes`.
   - Inspect HTML templates and minimal CSS layers before embedding:
     ```sh
     python3 -m iconcraft catalog components --source display/magic-card
     python3 -m iconcraft catalog shapes --preview seal/zhuwen --primary "#B91C1C"
     ```

4. **Resolve Tree-Shaken Bundle & Render**
   - **CLI (shell/any LLM)**:
     ```sh
     python3 -m iconcraft bundle --theme weibei-ink --icons lucide/cpu lucide/layers --shapes seal/zhuwen --components display/stamp-title ui/card --format head-html
     ```
   - **Python API**:
     ```python
     from iconcraft.registry import get_registry
     from iconcraft.components import render_card, render_display_title

     reg = get_registry()
     bundle = reg.resolve_bundle(
         theme="apple-minimal",
         font_mode="weibei-culture",
         icons=["lucide/layers"],
         shapes=["bg/waves-hero", "seal/zhuwen"],
         components=["ui/card", "display/stamp-title"],
         include_xarrows=True,
     )
     head_html = bundle.render_head()  # injects only fonts, CSS layers & vendor scripts needed
     ```

5. **Run the Agent-First Design Linter (`IC001`–`IC012`) Before Delivery**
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

### 2. Typography Modes (`catalog font-modes`, 9 modes across 15 WOFF2 font packs)
`modern-tech` · `gov-official` (仿宋+黑体公文) · `weibei-culture` (榜书碑刻+端楷, supports `supports_vertical`) · `calligraphy-editorial` (行书+古籍) · `poster-impact` · `magazine-vintage` · `executive-consult` · `sketch-whiteboard` · `mono-engineering`

### 3. Vector Primitives & Decorative Shapes
- **18 Curated Shapes (`catalog shapes`)**:
  - `bg/`: `waves-hero`, `waves-layered`, `peaks-hero`, `low-poly-dark`, `topo-subtle`, `grid-fade-dots`
  - `accent/`: `blob-soft`, `blob-organic`, `radial-burst`
  - `texture/`: `paper-grain`, `grid-fade-lines`
  - `divider/`: `double-hairline`, `diamond-rule`, `cloud-knot`
  - `frame/`: `corner-bracket`, `corner-huiwen`
  - `seal/`: `zhuwen` (朱文), `baiwen` (白文)
- **6 Arrow Line Styles (`catalog arrows`)**: `curved`, `straight`, `orthogonal`, `dashed`, `tapered`, `gradient` (+ 7 heads, 4 tails, and declarative `<ic-arrow path="smooth|grid|straight|perfect">` DOM connectors).
- **15 Editorial Annotations (`catalog annotations`)**: 7 `perfect-freehand` brush strokes (`underline`, `double-underline`, `wave`, `circle`, `highlighter`, `bracket`, `arrow`) + 8 selector-bound `rough.js` overlays.
- **21,393 Icons (`catalog icons`)**: `lucide`, `iconpark`, `tabler-outline`, `tabler-filled`, `phosphor`, `phosphor-regular`, `phosphor-fill`, `phosphor-thin`, `remix-line`, `remix-fill`.

### 4. Commercial Components (`catalog components`, 18 templates across 3 CSS layers)
- `ui-base` (`container`): `ui/card`, `ui/alert`, `ui/badge`, `ui/table`, `ui/steps`, `ui/callout`
- `prose` (`typography`): `prose/article`, `prose/gov-document`
- `display` (`typography`/`display`/`editorial`): `display/gradient-title`, `display/stamp-title`, `display/magic-card`, `display/bento-spotlight`, `display/metric-ticker`, `display/terminal-window`, `display/browser-frame`, `display/shiny-badge`, `editorial/comparison-matrix`, `editorial/timeline-rail`

---

## Hard Rules Enforced by `iconcraft lint` (`IC001`–`IC012`)

- **IC001 / IC002**: Never emit `http://` or `https://` URLs or CDN links (`fonts.googleapis.com`, `jsdelivr`, `unpkg`, `cdnjs`). Use local `file://` font/vendor paths injected by `DesignRegistry.resolve_bundle()`.
- **IC003 / IC010 / IC011**: Never hand-code complex `<svg>` drawings (`>4` shapes without IconCraft provenance). Always declare `x1/y1/x2/y2` on `<linearGradient>` and never include `<script>` or `on*=` inside SVG.
- **IC004 / IC005 / IC012**: Never hardcode raw hex palettes (`>3` literals) outside tokens; bind `var(--surface-bg)`, `var(--brand-primary)`, `var(--ink-primary)`. Maintain WCAG AA contrast (`>=4.5:1`).
- **IC006 / IC007**: Inside HTML `style="..."`, always wrap font families in **single quotes** (`style="font-family:'IC-lxgw-wenkai',sans-serif;"`) and use only registered `IC-*` font names.
- **IC008 / IC009**: Avoid magic `z-index >= 1000` (use `--layer-1`..`--layer-5`) and avoid unbounded fixed widths `>= 1600px` without `max-width`.
