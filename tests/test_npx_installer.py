"""Tests for IconCraft v4.0 zero-dependency NPX installer & full-power MCP launcher."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "bin" / "iconcraft.mjs"


def _has_node() -> bool:
    return shutil.which("node") is not None


def _run_node(args: list[str], *, env: dict[str, str], cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["node", str(BIN), *args],
        cwd=cwd,
        env=env,
        text=True,
        capture_output=True,
        check=False,
        timeout=120,
    )


def _isolated_env(fake_home: Path, ic_home: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["HOME"] = str(fake_home)
    env["USERPROFILE"] = str(fake_home)
    env["ICONCRAFT_HOME"] = str(ic_home)
    env["XDG_CONFIG_HOME"] = str(fake_home / ".config")
    return env


@unittest.skipUnless(_has_node(), "node >= 18 required for NPX installer tests")
class NpxInstallerTests(unittest.TestCase):
    def test_package_json_and_bin_contract(self) -> None:
        pkg = json.loads((ROOT / "package.json").read_text(encoding="utf8"))
        self.assertEqual(pkg["name"], "iconcraft")
        self.assertEqual(pkg["version"], "4.0.0")
        self.assertEqual(pkg["type"], "module")
        self.assertEqual(pkg["dependencies"], {})
        self.assertEqual(pkg["bin"], {"iconcraft": "./bin/iconcraft.mjs"})
        for req in ("bin/", "iconcraft/", "design_system/", "data/", "SKILL.md", "AGENTS.md", "CLAUDE.md"):
            self.assertIn(req, pkg["files"])
        self.assertTrue(BIN.is_file())
        raw = BIN.read_bytes()
        self.assertNotIn(b"\r\n", raw, "bin/iconcraft.mjs must use LF line endings")
        self.assertTrue(raw.startswith(b"#!/usr/bin/env node\n"))
        if os.name != "nt":
            self.assertTrue(BIN.stat().st_mode & stat.S_IXUSR, "bin/iconcraft.mjs must be executable")
        for p in [ROOT / "package.json", *sorted((ROOT / "bin").rglob("*.mjs"))]:
            txt = p.read_text(encoding="utf8")
            self.assertNotIn("/home/", txt)
            self.assertNotIn("/Users/", txt)

    def test_npx_install_full_agents_isolated_home_and_live_mcp_verification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_home = base / "home"
            ic_home = base / "ic_home"
            fake_home.mkdir()
            env = _isolated_env(fake_home, ic_home)

            # Pre-populate existing MCP servers & AGENTS.md instructions that MUST survive
            (fake_home / ".codex").mkdir(parents=True)
            (fake_home / ".codex" / "config.toml").write_text(
                '[mcp_servers.other_codex]\ncommand = "echo"\nargs = ["hi"]\n',
                encoding="utf8",
            )
            (fake_home / ".codex" / "AGENTS.md").write_text("# My Existing Codex Rules\nKeep me.\n", encoding="utf8")
            (fake_home / ".claude.json").write_text(
                json.dumps({"mcpServers": {"other_claude": {"command": "echo"}}}),
                encoding="utf8",
            )
            (fake_home / ".gemini" / "config").mkdir(parents=True)
            (fake_home / ".gemini" / "config" / "mcp_config.json").write_text(
                json.dumps({"mcpServers": {"other_agy": {"command": "echo"}}}),
                encoding="utf8",
            )
            # Pre-create alternate Antigravity dir to verify automatic sync
            (fake_home / ".gemini" / "antigravity").mkdir(parents=True)
            (fake_home / ".cursor").mkdir(parents=True)
            (fake_home / ".cursor" / "mcp.json").write_text(
                json.dumps({"mcpServers": {"other_cursor": {"command": "echo"}}}),
                encoding="utf8",
            )
            # Intentionally malformed JSON in WorkBuddy to verify backup + repair
            (fake_home / ".workbuddy").mkdir(parents=True)
            (fake_home / ".workbuddy" / "mcp.json").write_text("{broken json", encoding="utf8")

            res = _run_node(
                ["install", "--agents", "all", "--scope", "user", "--home", str(ic_home), "--offline", "--json"],
                env=env,
            )
            self.assertEqual(res.returncode, 0, res.stdout + "\n" + res.stderr)
            report = json.loads(res.stdout)
            self.assertTrue(report["ok"], report)
            self.assertTrue(report["verification"]["doctor"]["ok"])
            self.assertEqual(report["verification"]["doctor"]["locked_files"], 41)
            self.assertGreaterEqual(report["verification"]["doctor"]["icons"], 21393)
            self.assertTrue(report["verification"]["mcp_self_test"]["ok"])
            self.assertEqual(report["verification"]["mcp_self_test"]["protocol"], "2025-06-18")
            self.assertEqual(report["verification"]["mcp_self_test"]["tools_count"], 17)
            self.assertEqual(report["verification"]["mcp_self_test"]["resources_count"], 10)
            self.assertTrue(report["verification"]["agent_configs"]["ok"])
            self.assertGreaterEqual(len(report["backups"]), 1, "Malformed JSON should have been backed up")

            # Verify existing servers & markdown survived alongside IconCraft
            codex_toml = tomllib.loads((fake_home / ".codex" / "config.toml").read_text(encoding="utf8"))
            self.assertIn("other_codex", codex_toml["mcp_servers"])
            self.assertIn("iconcraft", codex_toml["mcp_servers"])
            ic_entry = codex_toml["mcp_servers"]["iconcraft"]
            self.assertNotIn("-S", ic_entry["args"], "Managed MCP entry must omit -S for full render power")
            self.assertEqual(ic_entry["env"]["PYTHONUTF8"], "1")
            self.assertIn("My Existing Codex Rules", (fake_home / ".codex" / "AGENTS.md").read_text(encoding="utf8"))

            for cfg_path, other_key in (
                (fake_home / ".claude.json", "other_claude"),
                (fake_home / ".gemini" / "config" / "mcp_config.json", "other_agy"),
                (fake_home / ".cursor" / "mcp.json", "other_cursor"),
            ):
                data = json.loads(cfg_path.read_text(encoding="utf8"))
                self.assertIn(other_key, data["mcpServers"])
                self.assertIn("iconcraft", data["mcpServers"])

            # WorkBuddy + CodeBuddy dual registration + alternate Antigravity dir synced
            for extra_mcp in (
                fake_home / ".workbuddy" / "mcp.json",
                fake_home / ".codebuddy" / "mcp.json",
                fake_home / ".gemini" / "antigravity" / "mcp_config.json",
            ):
                data = json.loads(extra_mcp.read_text(encoding="utf8"))
                self.assertIn("iconcraft", data["mcpServers"])

            # Live MCP handshake using the EXACT entry written into ~/.codex/config.toml
            live_env = dict(os.environ, **ic_entry["env"])
            rpc_in = "\n".join([
                json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}}),
                json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
            ]) + "\n"
            live_proc = subprocess.run(
                [ic_entry["command"], *ic_entry["args"]],
                input=rpc_in,
                env=live_env,
                text=True,
                capture_output=True,
                timeout=30,
                check=False,
            )
            self.assertEqual(live_proc.returncode, 0, live_proc.stderr)
            lines = [json.loads(ln) for ln in live_proc.stdout.splitlines() if ln.strip()]
            self.assertEqual(lines[0]["result"]["protocolVersion"], "2025-06-18")
            self.assertEqual(len(lines[1]["result"]["tools"]), 17)

            # Verify Playwright visibility matches host Python (not masked by -S)
            import importlib.util
            if importlib.util.find_spec("playwright"):
                pw_chk = subprocess.run(
                    [ic_entry["command"], "-c", "import importlib.util; print(bool(importlib.util.find_spec('playwright')))"],
                    env=live_env,
                    text=True,
                    capture_output=True,
                    check=True,
                )
                self.assertEqual(pw_chk.stdout.strip(), "True")

            # Idempotency check: re-run install and verify single TOML table and single fenced block
            res2 = _run_node(
                ["install", "--agents", "codex,workbuddy", "--scope", "user", "--home", str(ic_home), "--offline", "--json"],
                env=env,
            )
            self.assertEqual(res2.returncode, 0, res2.stdout + res2.stderr)
            raw_toml = (fake_home / ".codex" / "config.toml").read_text(encoding="utf8")
            self.assertEqual(raw_toml.count("[mcp_servers.iconcraft]"), 1)
            raw_md = (fake_home / ".codex" / "AGENTS.md").read_text(encoding="utf8")
            self.assertEqual(raw_md.count("<!-- ICONCRAFT:BEGIN -->"), 1)

            # Doctor subcommand
            doc_res = _run_node(["doctor", "--home", str(ic_home), "--json"], env=env)
            self.assertEqual(doc_res.returncode, 0, doc_res.stdout + doc_res.stderr)
            self.assertTrue(json.loads(doc_res.stdout)["ok"])

            # Safe uninstall preserves pre-existing servers AND user brand/icon vaults
            brand_keep = ic_home / "brands" / "keep.json"
            brand_keep.write_text('{"brand_id": "keep"}', encoding="utf8")
            un_res = _run_node(["uninstall", "--agents", "all", "--scope", "user", "--home", str(ic_home), "--json"], env=env)
            self.assertEqual(un_res.returncode, 0, un_res.stdout + un_res.stderr)
            self.assertTrue(brand_keep.is_file(), "User vaults must be preserved without --purge")
            codex_after = tomllib.loads((fake_home / ".codex" / "config.toml").read_text(encoding="utf8"))
            self.assertIn("other_codex", codex_after["mcp_servers"])
            self.assertNotIn("iconcraft", codex_after["mcp_servers"])
            self.assertIn("My Existing Codex Rules", (fake_home / ".codex" / "AGENTS.md").read_text(encoding="utf8"))
            self.assertNotIn("ICONCRAFT:BEGIN", (fake_home / ".codex" / "AGENTS.md").read_text(encoding="utf8"))

    def test_npx_dry_run_core_only_link_and_project_scope(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_home = base / "home"
            ic_home = base / "ic_home"
            proj = base / "project"
            fake_home.mkdir()
            proj.mkdir()
            env = _isolated_env(fake_home, ic_home)

            # Dry run touches nothing
            dr = _run_node(
                ["install", "--agents", "codex,workbuddy", "--scope", "project", "--dir", str(proj), "--home", str(ic_home), "--offline", "--dry-run", "--json"],
                env=env,
            )
            self.assertEqual(dr.returncode, 0, dr.stdout + dr.stderr)
            self.assertFalse(ic_home.exists())
            self.assertFalse((proj / ".codex").exists())

            # Real linked core-only project install
            pr = _run_node(
                ["install", "--agents", "codex,workbuddy,cursor", "--scope", "project", "--dir", str(proj), "--home", str(ic_home), "--link", "--core-only", "--offline", "--json"],
                env=env,
            )
            self.assertEqual(pr.returncode, 0, pr.stdout + pr.stderr)
            rep = json.loads(pr.stdout)
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["sync_mode"], "linked")
            self.assertTrue((proj / ".codex" / "config.toml").is_file())
            self.assertTrue((proj / ".workbuddy" / "mcp.json").is_file())
            self.assertTrue((proj / ".codebuddy" / "mcp.json").is_file())
            self.assertTrue((proj / ".cursor" / "mcp.json").is_file())
            self.assertTrue((proj / "AGENTS.md").is_file())

    def test_npx_mcp_stdio_bridge(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_home = base / "home"
            ic_home = base / "ic_home"
            fake_home.mkdir()
            env = _isolated_env(fake_home, ic_home)
            rpc_in = "\n".join([
                json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}}),
                json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"}),
            ]) + "\n"
            proc = subprocess.run(
                ["node", str(BIN), "mcp", "--home", str(ic_home)],
                cwd=ROOT,
                input=rpc_in,
                env=env,
                text=True,
                capture_output=True,
                timeout=30,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            resps = [json.loads(ln) for ln in proc.stdout.splitlines() if ln.strip()]
            self.assertEqual(len(resps), 2)
            self.assertEqual(resps[0]["result"]["protocolVersion"], "2025-06-18")
            self.assertEqual(resps[1]["result"], {})


if __name__ == "__main__":
    unittest.main()
