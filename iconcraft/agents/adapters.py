"""Multi-agent adapters & portable config installers for Codex, Claude Code, Antigravity, WorkBuddy, and generic LLMs."""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys
from typing import Any

from .mcp_server import MCP_RESOURCE_URIS, MCP_TOOL_NAMES, SERVER_NAME, SERVER_VERSION

_REPO_ROOT = Path(__file__).resolve().parents[2]
AGENT_TARGETS: tuple[str, ...] = ("codex", "claude-code", "antigravity", "workbuddy", "generic")


def build_capability_manifest() -> dict[str, Any]:
    """Build a machine-readable capability manifest describing IconCraft v3.0 for any LLM or agent."""
    from ..registry import get_registry
    summary = get_registry().summary()
    return {
        "name": SERVER_NAME,
        "version": SERVER_VERSION,
        "offline": True,
        "summary": summary,
        "mcp": {
            "transport": "stdio",
            "command": "python3",
            "args": ["-S", "-m", "iconcraft", "mcp"],
            "tools": list(MCP_TOOL_NAMES),
            "resources": list(MCP_RESOURCE_URIS),
        },
        "cli_entrypoints": {
            "doctor": "python3 -m iconcraft doctor",
            "search": "python3 -m iconcraft search <query>",
            "catalog": "python3 -m iconcraft catalog <shapes|components|fonts|font-modes|themes|charts|diagrams|media|presets|arrows|annotations|archetypes|art-directions|agents>",
            "bundle": "python3 -m iconcraft bundle --theme <id> [--font-mode <m>] [--display-font <f>]",
            "plan": "python3 -m iconcraft plan <outline.md> [--intent <id>] [--brand <#HEX|id>] [--out <ir.json>]",
            "compose": "python3 -m iconcraft compose <outline.md|ir.json> --out <dir> [--formats html png pptx] [--pptx-mode editable]",
            "refine": "python3 -m iconcraft refine <ir.json> --page <p02> [--node <id>] --patch '<json>' [--out-ir <ir.json>]",
            "brand": "python3 -m iconcraft brand <init|list|show|export-dtcg|import-dtcg>",
            "export": "python3 -m iconcraft export <file.json> --out <dir> --formats html png pdf pptx wechat-html portable-html [--pptx-mode image|editable]",
            "lint": "python3 -m iconcraft lint <file> [--browser] [--wechat] [--ooxml] [--strict]",
            "ingest": "python3 -m iconcraft ingest <icon|shape|font|media|batch|iconify|list|remove> ...",
            "agent": "python3 -m iconcraft agent <init|status|manifest> ...",
            "npx_install": "npx -y github:Walnut017/IconCraft",
        },
        "agent_targets": {
            "codex": {"files": ["AGENTS.md", ".codex/config.toml", ".agents/skills/iconcraft/SKILL.md", ".agents/skills/iconcraft/agents/openai.yaml"]},
            "claude-code": {"files": ["CLAUDE.md", ".mcp.json", ".claude/skills/iconcraft/SKILL.md", ".claude-plugin/plugin.json"]},
            "antigravity": {"files": [".agents/mcp_config.json", ".agents/skills/iconcraft/SKILL.md"]},
            "workbuddy": {"files": [".workbuddy/mcp.json", ".workbuddy/skills/iconcraft/SKILL.md"]},
            "generic": {"files": ["AGENTS.md", ".agents/skills/iconcraft/SKILL.md"]},
        },
    }


def _mcp_server_entry(*, portable: bool = True, repo_root: Path | None = None) -> dict[str, Any]:
    if portable:
        return {
            "command": "python3",
            "args": ["-S", "-m", "iconcraft", "mcp"],
        }
    root = (repo_root or _REPO_ROOT).resolve()
    # Omit -S for non-portable installs so Playwright/Pillow in venv/site-packages unlock full DOM PPTX v2 & IC101-IC106 lint.
    return {
        "command": sys.executable,
        "args": ["-m", "iconcraft", "mcp"],
        "env": {
            "PYTHONPATH": str(root),
            "PYTHONUTF8": "1",
            "PYTHONIOENCODING": "utf-8",
            "PYTHONNOUSERSITE": "1",
        },
        "cwd": str(root),
    }


def _render_playbook_md(target_label: str) -> str:
    return (
        f"---\n"
        f"name: iconcraft\n"
        f"description: Offline-first visual design system & orchestrator (21k+ icons, 17 multi-style font packs, 10 WCAG AA themes, 14 archetypes, 8 art directions, 18 shapes, 9 local textures/backdrops, 7 vector charts, 8 diagram types + Mermaid, 18 components, DOM-measured editable PPTX, WeChat 2026 adapter, DTCG Brand Kit, bounded Auto-Heal, and zero-loss MCP v4).\n"
        f"---\n\n"
        f"# IconCraft v4.0 — Agent Playbook ({target_label})\n\n"
        "Use IconCraft's **100% offline, SHA-256 locked** design system instead of hand-coding raw SVG paths, arbitrary hex colors, or external CDN URLs.\n\n"
        "## 3-Step Golden Workflow (Recommended — Lowest Token Cost)\n\n"
        "1. **Plan (`iconcraft_plan` / `iconcraft plan`)**: Convert Markdown/outline/spec into Canonical Document IR v4 with intent routing, anti-monotony archetype rhythm, cross-slide icon deduplication, and zero-loss pagination. Returns a compact summary + `ir_handle` (`ResourceLink`).\n"
        "2. **Compose & Auto-Heal (`iconcraft_compose` / `iconcraft compose`)**: Pass `ir_handle` (or Markdown/IR directly) to export HTML / 2×-3× PNG / PDF / WeChat 2026 HTML / DOM-measured editable DrawingML PPTX, run all 24 lint rules + ECMA-376 validator, and execute bounded Auto-Heal (<=2 rounds with monotonic rollback & `content_digest` lock).\n"
        "3. **Surgical Refine (`iconcraft_refine` / `iconcraft refine`)**: Patch a single `page_id` or `node_id` without touching sibling pages (SHA-256 Edit Locality).\n\n"
        "## Zero-Loss MCP v4 Rules (`2025-06-18`)\n\n"
        "- Default `detail='summary'` keeps every response `< 1,500 Tokens` via `ResourceLink` dual-channel handles (`bundle_handle`, `theme_handle`, `ir_handle`).\n"
        "- Pass `detail='index'` + `offset`/`limit` to browse vaults, or `detail='full'` / `resources/read(resource_uri)` only when raw CSS/SVG source bytes are explicitly required.\n"
        "- All 21,393+ icons, 17 fonts, 18 shapes, 9 media, 18 components, 14 archetypes, and 8 art directions remain **100% lossless and reachable**.\n"
        "- Manage custom brand palettes (W3C DTCG 2025.10) with `python3 -m iconcraft brand <init|list|show|export-dtcg|import-dtcg>` or pass `brand_ref='#RRGGBB'`.\n\n"
        "## One-Command NPX Setup (Full Power)\n\n"
        "- Install globally for Codex, WorkBuddy/CodeBuddy, Claude Code, Antigravity & Cursor: `npx -y github:Walnut017/IconCraft`\n"
        "- Offline/air-gapped core: `npx -y github:Walnut017/IconCraft --offline --core-only`\n\n"
        "## Hard Rules\n\n"
        "- Never emit external URLs (`https://fonts.googleapis.com`, CDNs, remote `<img>` links).\n"
        "- Never hand-code complex icon `<path>` elements or uncalibrated hex text colors; resolve via `iconcraft_bundle` / `iconcraft_theme`.\n"
        "- Always use `--pptx-mode editable` (default in `compose`) for DOM-measured editable PowerPoint slides.\n"
        "- Always pass strict lint (`IC001`–`IC012`, `IC101`–`IC106`, `IC201`–`IC206`, ECMA-376 OOXML) before finalizing.\n"
    )


def _render_codex_agents_md() -> str:
    return (
        "# IconCraft v4.0 — Repository Agent Instructions\n\n"
        "This repository is an **offline-first visual design system, middle-layer composer, and top-layer director**.\n"
        "All agents (Codex, Claude Code, Antigravity, WorkBuddy/CodeBuddy, Cursor, DeepSeek, Qwen) should route design work through IconCraft's local vaults and zero-loss MCP v4 server.\n\n"
        "## Quick Commands\n\n"
        "- One-command NPX full install (zero npm deps, isolated venv + Playwright/Chromium + all agent configs): `npx -y github:Walnut017/IconCraft`\n"
        "- Verify integrity & counts: `python3 -m iconcraft doctor`\n"
        "- **3-Step Golden Flow**:\n"
        "  1. `python3 -m iconcraft plan outline.md --brand '#006B54' --out build/ir.json`\n"
        "  2. `python3 -m iconcraft compose build/ir.json --out build/out --formats html png pptx --pptx-mode editable`\n"
        "  3. `python3 -m iconcraft refine build/ir.json --page p02 --patch '{\"density\":\"compact\"}'`\n"
        "- Brand Kits (W3C DTCG 2025.10): `python3 -m iconcraft brand <init|list|show|export-dtcg|import-dtcg>`\n"
        "- Discover resources (EN/ZH): `python3 -m iconcraft search <query>`\n"
        "- List vaults: `python3 -m iconcraft catalog <shapes|components|fonts|font-modes|themes|charts|diagrams|media|presets|arrows|annotations|archetypes|art-directions|agents>`\n"
        "- Strict static + browser + WeChat + OOXML lint: `python3 -m iconcraft lint build/out/index.html --browser --strict` (`--wechat` / `--ooxml`)\n"
        "- Ingest user assets into `~/.iconcraft` (`ICONCRAFT_HOME`): `python3 -m iconcraft ingest <icon|shape|font|media|batch|iconify|list|remove>`\n"
        "- MCP self-test (17 tools, 10 resources, `2025-06-18` `ResourceLink`): `python3 -m iconcraft mcp --self-test`\n"
        "- Agent config status: `python3 -m iconcraft agent status`\n\n"
        "## Invariants\n\n"
        "- **Zero external runtime network calls** (`python3 tools/offline_check.py` must print `Blocked network events: []`).\n"
        "- **Pure stdlib core**: MCP v4, ResourceStore, director/auto-heal, Brand Kit DTCG, ingest sanitizer, Iconify offline importer, editable DrawingML PPTX writer, ECMA-376 validator, and agent adapters must not require pip packages.\n"
        "- **No hardcoded machine paths** in committed MCP manifests (use `python3 -S -m iconcraft mcp`).\n"
        "- **Zero-loss content preservation**: pagination & Auto-Heal must preserve `content_digest(ir)` identically.\n"
        "- **WCAG AA `>= 4.5:1`** across all 10 theme palettes & derived Brand Kits.\n"
        "- **Preserve existing comments and APIs**; isolate user asset/brand tests with `ICONCRAFT_HOME` temp dirs.\n"
    )


def _render_openai_yaml() -> str:
    return (
        "interface:\n"
        "  display_name: \"IconCraft v4.0\"\n"
        "  short_description: \"Offline design OS: 3-step plan/compose/refine, 21k+ icons, 17 fonts, DOM PPTX, WeChat 2026 & MCP v4\"\n"
        "  default_prompt: \"Use IconCraft's 3-step workflow (plan -> compose -> refine) to design, auto-heal, export, and lint an offline visual artifact.\"\n"
    )


def _render_claude_plugin_json() -> dict[str, Any]:
    return {
        "name": "iconcraft",
        "version": SERVER_VERSION,
        "description": "Offline-first visual design system & orchestrator (21k+ icons, 17 fonts, 14 archetypes, 8 art directions, DTCG Brand Kit, DOM-measured editable PPTX, WeChat 2026, Auto-Heal & zero-loss MCP v4).",
        "mcpServers": "./.mcp.json",
        "skills": "./.claude/skills",
    }


def _merge_json_mcp(path: Path, server_entry: dict[str, Any], *, dry_run: bool) -> str:
    existing: dict[str, Any] = {}
    if path.is_file():
        try:
            existing = json.loads(path.read_text("utf8"))
        except Exception:
            existing = {}
    servers = existing.setdefault("mcpServers", {})
    if not isinstance(servers, dict):
        servers = {}
        existing["mcpServers"] = servers
    servers[SERVER_NAME] = server_entry
    text = json.dumps(existing, indent=2, ensure_ascii=False) + "\n"
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf8", newline="\n")
    return text


def _merge_codex_toml(path: Path, server_entry: dict[str, Any], *, dry_run: bool) -> str:
    cmd = json.dumps(server_entry["command"])
    args_str = ", ".join(json.dumps(a) for a in server_entry["args"])
    lines = [
        "[mcp_servers.iconcraft]",
        f"command = {cmd}",
        f"args = [{args_str}]",
    ]
    if "cwd" in server_entry or "env" in server_entry:
        lines.append("startup_timeout_sec = 30")
    if "cwd" in server_entry:
        lines.append(f"cwd = {json.dumps(server_entry['cwd'])}")
    if "env" in server_entry and isinstance(server_entry["env"], dict):
        env_items = ", ".join(f"{k} = {json.dumps(v)}" for k, v in server_entry["env"].items())
        lines.append(f"env = {{ {env_items} }}")
    block = "\n".join(lines) + "\n"

    prev = path.read_text("utf8") if path.is_file() else ""
    out_lines: list[str] = []
    skip = False
    for raw_line in prev.splitlines():
        m = re.match(r"^\s*\[([^\]]+)\]\s*$", raw_line)
        if m:
            hdr = m.group(1).strip()
            skip = hdr == "mcp_servers.iconcraft" or hdr.startswith("mcp_servers.iconcraft.")
            if skip:
                continue
        if not skip:
            out_lines.append(raw_line)
    cleaned = "\n".join(out_lines).rstrip()
    updated = (cleaned + "\n\n" + block).lstrip() if cleaned else block
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(updated, encoding="utf8", newline="\n")
    return updated


def _write_text(path: Path, content: str, *, dry_run: bool) -> None:
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf8", newline="\n")


def init_agent_configs(
    target: str = "all",
    *,
    scope: str = "project",
    target_dir: Path | str | None = None,
    with_mcp: bool = True,
    dry_run: bool = False,
    portable: bool = True,
) -> dict[str, Any]:
    """Generate or idempotently merge agent instructions, skills, and MCP configs for mainstream agents."""
    norm_target = target.strip().lower()
    if norm_target == "all":
        targets = list(AGENT_TARGETS)
    elif norm_target in AGENT_TARGETS:
        targets = [norm_target]
    else:
        raise ValueError(f"Unknown agent target {target!r}. Valid: {', '.join(AGENT_TARGETS)}, all")

    if scope not in ("project", "user"):
        raise ValueError("scope must be 'project' or 'user'")

    if target_dir is not None:
        base = Path(target_dir).expanduser().resolve()
    elif scope == "user":
        base = Path.home()
    else:
        base = _REPO_ROOT

    entry = _mcp_server_entry(portable=portable, repo_root=_REPO_ROOT)
    written: list[str] = []

    def _mark(p: Path) -> None:
        s = str(p)
        if s not in written:
            written.append(s)

    if "codex" in targets or "generic" in targets:
        agents_md = base / "AGENTS.md"
        _write_text(agents_md, _render_codex_agents_md(), dry_run=dry_run)
        _mark(agents_md)
        sk = base / ".agents" / "skills" / "iconcraft" / "SKILL.md"
        _write_text(sk, _render_playbook_md("Codex / Antigravity / Generic"), dry_run=dry_run)
        _mark(sk)

    if "codex" in targets:
        oy = base / ".agents" / "skills" / "iconcraft" / "agents" / "openai.yaml"
        _write_text(oy, _render_openai_yaml(), dry_run=dry_run)
        _mark(oy)
        if with_mcp:
            toml_p = base / ".codex" / "config.toml"
            _merge_codex_toml(toml_p, entry, dry_run=dry_run)
            _mark(toml_p)

    if "claude-code" in targets:
        cm = base / "CLAUDE.md"
        _write_text(cm, _render_codex_agents_md(), dry_run=dry_run)
        _mark(cm)
        csk = base / ".claude" / "skills" / "iconcraft" / "SKILL.md"
        _write_text(csk, _render_playbook_md("Claude Code"), dry_run=dry_run)
        _mark(csk)
        if scope == "project":
            pl = base / ".claude-plugin" / "plugin.json"
            _write_text(pl, json.dumps(_render_claude_plugin_json(), indent=2, ensure_ascii=False) + "\n", dry_run=dry_run)
            _mark(pl)
        if with_mcp:
            mcp_p = base / (".claude.json" if scope == "user" else ".mcp.json")
            _merge_json_mcp(mcp_p, entry, dry_run=dry_run)
            _mark(mcp_p)

    if "antigravity" in targets:
        ask = base / ".agents" / "skills" / "iconcraft" / "SKILL.md"
        _write_text(ask, _render_playbook_md("Codex / Antigravity / Generic"), dry_run=dry_run)
        _mark(ask)
        if with_mcp:
            mcp_p = (base / ".gemini" / "config" / "mcp_config.json") if scope == "user" else (base / ".agents" / "mcp_config.json")
            _merge_json_mcp(mcp_p, entry, dry_run=dry_run)
            _mark(mcp_p)

    if "workbuddy" in targets:
        wsk = base / ".workbuddy" / "skills" / "iconcraft" / "SKILL.md"
        _write_text(wsk, _render_playbook_md("WorkBuddy"), dry_run=dry_run)
        _mark(wsk)
        if with_mcp:
            wmcp = base / ".workbuddy" / "mcp.json"
            _merge_json_mcp(wmcp, entry, dry_run=dry_run)
            _mark(wmcp)

    return {
        "targets": targets,
        "scope": scope,
        "base_dir": str(base),
        "portable": portable,
        "dry_run": dry_run,
        "with_mcp": with_mcp,
        "files": written,
    }


def agent_status(root: Path | str | None = None) -> dict[str, Any]:
    """Inspect presence and validity of agent integration manifests inside a repository or workspace."""
    base = Path(root) if root else _REPO_ROOT
    expected: dict[str, list[str]] = {
        "codex": ["AGENTS.md", ".codex/config.toml", ".agents/skills/iconcraft/SKILL.md", ".agents/skills/iconcraft/agents/openai.yaml"],
        "claude-code": ["CLAUDE.md", ".mcp.json", ".claude/skills/iconcraft/SKILL.md", ".claude-plugin/plugin.json"],
        "antigravity": [".agents/mcp_config.json", ".agents/skills/iconcraft/SKILL.md"],
        "workbuddy": [".workbuddy/mcp.json", ".workbuddy/skills/iconcraft/SKILL.md"],
        "generic": ["AGENTS.md", ".agents/skills/iconcraft/SKILL.md"],
    }
    report: dict[str, Any] = {"base_dir": str(base), "targets": {}, "all_ready": True}
    for name, rels in expected.items():
        checks: dict[str, bool] = {}
        for rel in rels:
            p = base / rel
            ok = p.is_file()
            if ok and p.suffix == ".json":
                try:
                    data = json.loads(p.read_text("utf8"))
                    if "mcp" in p.name:
                        ok = SERVER_NAME in data.get("mcpServers", {})
                except Exception:
                    ok = False
            elif ok and p.suffix == ".toml":
                ok = "[mcp_servers.iconcraft]" in p.read_text("utf8")
            checks[rel] = ok
        target_ok = all(checks.values())
        report["targets"][name] = {"ready": target_ok, "files": checks}
        if not target_ok:
            report["all_ready"] = False
    return report


__all__ = [
    "AGENT_TARGETS",
    "agent_status",
    "build_capability_manifest",
    "init_agent_configs",
]
