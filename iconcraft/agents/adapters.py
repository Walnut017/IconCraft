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
            "catalog": "python3 -m iconcraft catalog <shapes|components|fonts|font-modes|themes|charts|diagrams|media|presets|arrows|annotations|agents>",
            "bundle": "python3 -m iconcraft bundle --theme <id> [--font-mode <m>] [--display-font <f>]",
            "export": "python3 -m iconcraft export --spec <file.json> --out <dir> --format html,png,pdf,pptx,wechat-html,portable-html [--pptx-mode image|editable]",
            "lint": "python3 -m iconcraft lint <file.html> [--browser] [--strict]",
            "ingest": "python3 -m iconcraft ingest <icon|shape|font|media|batch|iconify|list|remove> ...",
            "agent": "python3 -m iconcraft agent <init|status|manifest> ...",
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
    return {
        "command": sys.executable,
        "args": ["-S", "-m", "iconcraft", "mcp"],
        "env": {"PYTHONPATH": str(root)},
        "cwd": str(root),
    }


def _render_playbook_md(target_label: str) -> str:
    return (
        f"---\n"
        f"name: iconcraft\n"
        f"description: Offline-first visual design system & asset orchestrator (21k+ icons, 17 multi-style font packs, 10 WCAG AA themes, 18 shapes, 9 local textures/backdrops, 7 vector charts, 8 diagram types + Mermaid, 18 UI/prose/display components, editable DrawingML PPTX, design linter, asset ingest, and MCP server).\n"
        f"---\n\n"
        f"# IconCraft v3.0 — Agent Playbook ({target_label})\n\n"
        "Use IconCraft's **100% offline, SHA-256 locked** design system instead of hand-coding raw SVG paths, arbitrary hex colors, or external CDN URLs.\n\n"
        "## Core Workflow\n\n"
        "1. **Health & Discovery**: Run `iconcraft_doctor` (MCP) or `python3 -m iconcraft doctor`. Search across every vault with `iconcraft_search` or `python3 -m iconcraft search <query>`.\n"
        "2. **Tokens & Multi-Style Typography**: Choose one of 10 WCAG AA themes (`apple-minimal`, `linear-dark`, `vercel-noir`, `editorial-warm`, `gov-redhead`, `weibei-ink`, `glass-aurora`, `xuan-paper`, `xiaohongshu-pop`, `swiss-grid`) and 9 font modes (or override slots via `display_font`, `heading_font`, `body_font`).\n"
        "3. **Compose With Offline Assets**:\n"
        "   - **Icons**: 21,393+ cleaned `currentColor` icons (`iconcraft_icons` / `catalog icons`).\n"
        "   - **Shapes & Textures**: 18 curated SVG shapes + 11 parametric generators (`iconcraft_shape`) and 9 local backdrops/textures/photos (`iconcraft_media`).\n"
        "   - **Charts**: 7 offline SVG charts (`bar`, `line`, `donut`, `gauge`, `radar`, `heatmap`, `funnel`) via `iconcraft_chart`.\n"
        "   - **Diagrams**: 8 built-in topologies + Mermaid flowchart/sequence + plugin extensions via `iconcraft_diagram` or `{\"type\": \"diagram\", ...}` blocks inside PageSpec/DeckSpec.\n"
        "   - **Components**: 18 commercial-grade UI, prose (`gov-document`, `article`), and display components (`magic-card`, `bento-spotlight`, `stamp-title`, etc.).\n"
        "4. **Export**: Use `iconcraft_export` or `python3 -m iconcraft export --spec spec.json --out out/ --format html,png,pdf,pptx,wechat-html,portable-html --pptx-mode editable|image`.\n"
        "5. **Verify**: Always run `iconcraft_lint` (or `python3 -m iconcraft lint out/index.html --browser --strict`) and fix any `IC001`–`IC104` issues before finalizing.\n"
        "6. **Extend**: Ingest user icons, shapes, multi-weight fonts, media, or offline Iconify JSON packs via `iconcraft_ingest` or `python3 -m iconcraft ingest ...` (stored in `$ICONCRAFT_HOME` or `~/.iconcraft`).\n\n"
        "## Hard Rules\n\n"
        "- Never emit external URLs (`https://fonts.googleapis.com`, CDNs, remote `<img>` links).\n"
        "- Never hand-code complex icon `<path>` elements or uncalibrated hex text colors; resolve via `iconcraft_bundle` / `iconcraft_theme`.\n"
        "- Prefer `--pptx-mode editable` when users want selectable/editable PowerPoint slides.\n"
    )


def _render_codex_agents_md() -> str:
    return (
        "# IconCraft v3.0 — Repository Agent Instructions\n\n"
        "This repository is an **offline-first visual design system and asset scheduler**.\n"
        "All agents (Codex, Claude Code, Antigravity, WorkBuddy, DeepSeek, Qwen) should route design work through IconCraft's local vaults and MCP server (`python3 -S -m iconcraft mcp`).\n\n"
        "## Quick Commands\n\n"
        "- Verify integrity & counts: `python3 -m iconcraft doctor`\n"
        "- Discover resources (EN/ZH): `python3 -m iconcraft search <query>`\n"
        "- List vaults: `python3 -m iconcraft catalog <shapes|components|fonts|font-modes|themes|charts|diagrams|media|presets|arrows|annotations|agents>`\n"
        "- Build tree-shaken CSS/SVG bundle: `python3 -m iconcraft bundle --theme apple-minimal --font-mode modern-tech`\n"
        "- Export multi-medium artifact: `python3 -m iconcraft export --spec page.json --out build/out --format html,png,pptx --pptx-mode editable`\n"
        "- Strict static + browser lint: `python3 -m iconcraft lint build/out/index.html --browser --strict`\n"
        "- Ingest user assets into `~/.iconcraft` (`ICONCRAFT_HOME`): `python3 -m iconcraft ingest <icon|shape|font|media|batch|iconify|list|remove>`\n"
        "- MCP self-test: `python3 -m iconcraft mcp --self-test`\n"
        "- Agent config status: `python3 -m iconcraft agent status`\n\n"
        "## Invariants\n\n"
        "- **Zero external runtime network calls** (`python3 tools/offline_check.py` must print `Blocked network events: []`).\n"
        "- **Pure stdlib core**: MCP, ingest sanitizer, Iconify offline importer, editable DrawingML PPTX writer, and agent adapters must not require pip packages.\n"
        "- **No hardcoded machine paths** in committed MCP manifests (use `python3 -S -m iconcraft mcp`).\n"
        "- **WCAG AA `>= 4.5:1`** across all 10 theme palettes on canvas, surface, elevated, and tinted backgrounds.\n"
        "- **Preserve existing comments and APIs**; isolate user asset tests with `ICONCRAFT_HOME` temp dirs.\n"
    )


def _render_openai_yaml() -> str:
    return (
        "interface:\n"
        "  display_name: \"IconCraft v3.0\"\n"
        "  short_description: \"Offline design system: 21k+ icons, 17 fonts, charts, diagrams, editable PPTX, and linter\"\n"
        "  default_prompt: \"Use IconCraft offline assets to design, export, and strictly lint a visual artifact.\"\n"
    )


def _render_claude_plugin_json() -> dict[str, Any]:
    return {
        "name": "iconcraft",
        "version": SERVER_VERSION,
        "description": "Offline-first visual design system & asset orchestrator (icons, multi-style fonts, WCAG AA themes, shapes, textures, charts, diagrams, editable PPTX, linter).",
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
    if "cwd" in server_entry:
        lines.append(f"cwd = {json.dumps(server_entry['cwd'])}")
    if "env" in server_entry and isinstance(server_entry["env"], dict):
        env_items = ", ".join(f"{k} = {json.dumps(v)}" for k, v in server_entry["env"].items())
        lines.append(f"env = {{ {env_items} }}")
    block = "\n".join(lines) + "\n"

    prev = path.read_text("utf8") if path.is_file() else ""
    pattern = re.compile(r"(?ms)^\[mcp_servers\.iconcraft\]\n.*?(?=^\[|\Z)")
    if pattern.search(prev):
        updated = pattern.sub(block + "\n", prev).rstrip() + "\n"
    else:
        updated = (prev.rstrip() + "\n\n" + block).lstrip()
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
