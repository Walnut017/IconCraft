# IconCraft v4.0 — Repository Agent Instructions

This repository is an **offline-first visual design system, middle-layer composer, and top-layer director**.
All agents (Codex, Claude Code, Antigravity, WorkBuddy/CodeBuddy, Cursor, DeepSeek, Qwen) should route design work through IconCraft's local vaults and zero-loss MCP v4 server.

## Quick Commands

- One-command NPX full install (zero npm deps, isolated venv + Playwright/Chromium + all agent configs): `npx -y github:Walnut017/IconCraft`
- Verify integrity & counts: `python3 -m iconcraft doctor`
- **3-Step Golden Flow**:
  1. `python3 -m iconcraft plan outline.md --brand '#006B54' --out build/ir.json`
  2. `python3 -m iconcraft compose build/ir.json --out build/out --formats html png pptx --pptx-mode editable`
  3. `python3 -m iconcraft refine build/ir.json --page p02 --patch '{"density":"compact"}'`
- Brand Kits (W3C DTCG 2025.10): `python3 -m iconcraft brand <init|list|show|export-dtcg|import-dtcg>`
- Discover resources (EN/ZH): `python3 -m iconcraft search <query>`
- List vaults: `python3 -m iconcraft catalog <shapes|components|fonts|font-modes|themes|charts|diagrams|media|presets|arrows|annotations|archetypes|art-directions|agents>`
- Strict static + browser + WeChat + OOXML lint: `python3 -m iconcraft lint build/out/index.html --browser --strict` (`--wechat` / `--ooxml`)
- Ingest user assets into `~/.iconcraft` (`ICONCRAFT_HOME`): `python3 -m iconcraft ingest <icon|shape|font|media|batch|iconify|list|remove>`
- MCP self-test (17 tools, 10 resources, `2025-06-18` `ResourceLink`): `python3 -m iconcraft mcp --self-test`
- Agent config status: `python3 -m iconcraft agent status`

## Invariants

- **Zero external runtime network calls** (`python3 tools/offline_check.py` must print `Blocked network events: []`).
- **Pure stdlib core**: MCP v4, ResourceStore, director/auto-heal, Brand Kit DTCG, ingest sanitizer, Iconify offline importer, editable DrawingML PPTX writer, ECMA-376 validator, and agent adapters must not require pip packages.
- **No hardcoded machine paths** in committed MCP manifests (use `python3 -S -m iconcraft mcp`).
- **Zero-loss content preservation**: pagination & Auto-Heal must preserve `content_digest(ir)` identically.
- **WCAG AA `>= 4.5:1`** across all 10 theme palettes & derived Brand Kits.
- **Preserve existing comments and APIs**; isolate user asset/brand tests with `ICONCRAFT_HOME` temp dirs.
