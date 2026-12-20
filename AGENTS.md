# IconCraft v3.0 — Repository Agent Instructions

This repository is an **offline-first visual design system and asset scheduler**.
All agents (Codex, Claude Code, Antigravity, WorkBuddy, DeepSeek, Qwen) should route design work through IconCraft's local vaults and MCP server (`python3 -S -m iconcraft mcp`).

## Quick Commands

- Verify integrity & counts: `python3 -m iconcraft doctor`
- Discover resources (EN/ZH): `python3 -m iconcraft search <query>`
- List vaults: `python3 -m iconcraft catalog <shapes|components|fonts|font-modes|themes|charts|diagrams|media|presets|arrows|annotations|agents>`
- Build tree-shaken CSS/SVG bundle: `python3 -m iconcraft bundle --theme apple-minimal --font-mode modern-tech`
- Export multi-medium artifact: `python3 -m iconcraft export --spec page.json --out build/out --format html,png,pptx --pptx-mode editable`
- Strict static + browser lint: `python3 -m iconcraft lint build/out/index.html --browser --strict`
- Ingest user assets into `~/.iconcraft` (`ICONCRAFT_HOME`): `python3 -m iconcraft ingest <icon|shape|font|media|batch|iconify|list|remove>`
- MCP self-test: `python3 -m iconcraft mcp --self-test`
- Agent config status: `python3 -m iconcraft agent status`

## Invariants

- **Zero external runtime network calls** (`python3 tools/offline_check.py` must print `Blocked network events: []`).
- **Pure stdlib core**: MCP, ingest sanitizer, Iconify offline importer, editable DrawingML PPTX writer, and agent adapters must not require pip packages.
- **No hardcoded machine paths** in committed MCP manifests (use `python3 -S -m iconcraft mcp`).
- **WCAG AA `>= 4.5:1`** across all 10 theme palettes on canvas, surface, elevated, and tinted backgrounds.
- **Preserve existing comments and APIs**; isolate user asset tests with `ICONCRAFT_HOME` temp dirs.
