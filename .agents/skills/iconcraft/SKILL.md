---
name: iconcraft
description: Offline-first visual design system & orchestrator (21k+ icons, 17 multi-style font packs, 10 WCAG AA themes, 14 archetypes, 8 art directions, 18 shapes, 9 local textures/backdrops, 7 vector charts, 8 diagram types + Mermaid, 18 components, DOM-measured editable PPTX, WeChat 2026 adapter, DTCG Brand Kit, bounded Auto-Heal, and zero-loss MCP v4).
---

# IconCraft v4.0 — Agent Playbook (Codex / Antigravity / Generic)

Use IconCraft's **100% offline, SHA-256 locked** design system instead of hand-coding raw SVG paths, arbitrary hex colors, or external CDN URLs.

## 3-Step Golden Workflow (Recommended — Lowest Token Cost)

1. **Plan (`iconcraft_plan` / `iconcraft plan`)**: Convert Markdown/outline/spec into Canonical Document IR v4 with intent routing, anti-monotony archetype rhythm, cross-slide icon deduplication, and zero-loss pagination. Returns a compact summary + `ir_handle` (`ResourceLink`).
2. **Compose & Auto-Heal (`iconcraft_compose` / `iconcraft compose`)**: Pass `ir_handle` (or Markdown/IR directly) to export HTML / 2×-3× PNG / PDF / WeChat 2026 HTML / DOM-measured editable DrawingML PPTX, run all 24 lint rules + ECMA-376 validator, and execute bounded Auto-Heal (<=2 rounds with monotonic rollback & `content_digest` lock).
3. **Surgical Refine (`iconcraft_refine` / `iconcraft refine`)**: Patch a single `page_id` or `node_id` without touching sibling pages (SHA-256 Edit Locality).

## Zero-Loss MCP v4 Rules (`2025-06-18`)

- Default `detail='summary'` keeps every response `< 1,500 Tokens` via `ResourceLink` dual-channel handles (`bundle_handle`, `theme_handle`, `ir_handle`).
- Pass `detail='index'` + `offset`/`limit` to browse vaults, or `detail='full'` / `resources/read(resource_uri)` only when raw CSS/SVG source bytes are explicitly required.
- All 21,393+ icons, 17 fonts, 18 shapes, 9 media, 18 components, 14 archetypes, and 8 art directions remain **100% lossless and reachable**.
- Manage custom brand palettes (W3C DTCG 2025.10) with `python3 -m iconcraft brand <init|list|show|export-dtcg|import-dtcg>` or pass `brand_ref='#RRGGBB'`.

## One-Command NPX Setup (Full Power)

- Install globally for Codex, WorkBuddy/CodeBuddy, Claude Code, Antigravity & Cursor: `npx -y github:Walnut017/IconCraft`
- Offline/air-gapped core: `npx -y github:Walnut017/IconCraft --offline --core-only`

## Hard Rules

- Never emit external URLs (`https://fonts.googleapis.com`, CDNs, remote `<img>` links).
- Never hand-code complex icon `<path>` elements or uncalibrated hex text colors; resolve via `iconcraft_bundle` / `iconcraft_theme`.
- Always use `--pptx-mode editable` (default in `compose`) for DOM-measured editable PowerPoint slides.
- Always pass strict lint (`IC001`–`IC012`, `IC101`–`IC106`, `IC201`–`IC206`, ECMA-376 OOXML) before finalizing.
