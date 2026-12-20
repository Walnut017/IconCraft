---
name: iconcraft
description: Offline-first visual design system & asset orchestrator (21k+ icons, 17 multi-style font packs, 10 WCAG AA themes, 18 shapes, 9 local textures/backdrops, 7 vector charts, 8 diagram types + Mermaid, 18 UI/prose/display components, editable DrawingML PPTX, design linter, asset ingest, and MCP server).
---

# IconCraft v3.0 — Agent Playbook (Codex / Antigravity / Generic)

Use IconCraft's **100% offline, SHA-256 locked** design system instead of hand-coding raw SVG paths, arbitrary hex colors, or external CDN URLs.

## Core Workflow

1. **Health & Discovery**: Run `iconcraft_doctor` (MCP) or `python3 -m iconcraft doctor`. Search across every vault with `iconcraft_search` or `python3 -m iconcraft search <query>`.
2. **Tokens & Multi-Style Typography**: Choose one of 10 WCAG AA themes (`apple-minimal`, `linear-dark`, `vercel-noir`, `editorial-warm`, `gov-redhead`, `weibei-ink`, `glass-aurora`, `xuan-paper`, `xiaohongshu-pop`, `swiss-grid`) and 9 font modes (or override slots via `display_font`, `heading_font`, `body_font`).
3. **Compose With Offline Assets**:
   - **Icons**: 21,393+ cleaned `currentColor` icons (`iconcraft_icons` / `catalog icons`).
   - **Shapes & Textures**: 18 curated SVG shapes + 11 parametric generators (`iconcraft_shape`) and 9 local backdrops/textures/photos (`iconcraft_media`).
   - **Charts**: 7 offline SVG charts (`bar`, `line`, `donut`, `gauge`, `radar`, `heatmap`, `funnel`) via `iconcraft_chart`.
   - **Diagrams**: 8 built-in topologies + Mermaid flowchart/sequence + plugin extensions via `iconcraft_diagram` or `{"type": "diagram", ...}` blocks inside PageSpec/DeckSpec.
   - **Components**: 18 commercial-grade UI, prose (`gov-document`, `article`), and display components (`magic-card`, `bento-spotlight`, `stamp-title`, etc.).
4. **Export**: Use `iconcraft_export` or `python3 -m iconcraft export --spec spec.json --out out/ --format html,png,pdf,pptx,wechat-html,portable-html --pptx-mode editable|image`.
5. **Verify**: Always run `iconcraft_lint` (or `python3 -m iconcraft lint out/index.html --browser --strict`) and fix any `IC001`–`IC104` issues before finalizing.
6. **Extend**: Ingest user icons, shapes, multi-weight fonts, media, or offline Iconify JSON packs via `iconcraft_ingest` or `python3 -m iconcraft ingest ...` (stored in `$ICONCRAFT_HOME` or `~/.iconcraft`).

## Hard Rules

- Never emit external URLs (`https://fonts.googleapis.com`, CDNs, remote `<img>` links).
- Never hand-code complex icon `<path>` elements or uncalibrated hex text colors; resolve via `iconcraft_bundle` / `iconcraft_theme`.
- Prefer `--pptx-mode editable` when users want selectable/editable PowerPoint slides.
