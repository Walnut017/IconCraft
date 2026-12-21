"""Tests for Stage 5 pure-stdlib MCP stdio server and mainstream AI agent adapters."""
from __future__ import annotations

import io
import json
from pathlib import Path
import tempfile
import unittest

from iconcraft.agents import (
    AGENT_TARGETS,
    MCP_RESOURCE_URIS,
    MCP_TOOL_NAMES,
    agent_status,
    build_capability_manifest,
    init_agent_configs,
    self_test,
    serve_stdio,
)

_REPO_ROOT = Path(__file__).resolve().parents[1]


class AgentsAndMcpTest(unittest.TestCase):
    def test_mcp_self_test_and_protocol_edge_cases(self) -> None:
        rep = self_test()
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["tools_count"], 17)
        self.assertEqual(rep["resources_count"], 10)
        self.assertEqual(rep["protocol"], "2025-06-18")

        msgs = [
            "not json {",
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"}),
            json.dumps({"jsonrpc": "2.0", "id": 3, "method": "unknown/method"}),
            json.dumps({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "no_such_tool"}}),
            json.dumps({"jsonrpc": "2.0", "id": 5, "method": "resources/read", "params": {"uri": "iconcraft://manifest"}}),
            json.dumps({"jsonrpc": "2.0", "id": 6, "method": "resources/read", "params": {"uri": "iconcraft://lint-rules"}}),
            json.dumps({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "iconcraft_media", "arguments": {"action": "list"}}}),
            json.dumps({"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "iconcraft_lint", "arguments": {"html": "<html><head></head><body><p>ok</p></body></html>"}}}),
        ]
        out = io.StringIO()
        serve_stdio(io.StringIO("\n".join(msgs) + "\n"), out)
        resps = [json.loads(ln) for ln in out.getvalue().splitlines() if ln.strip()]
        self.assertEqual(resps[0]["error"]["code"], -32700)
        self.assertEqual(resps[1]["result"]["protocolVersion"], "2024-11-05")
        self.assertEqual(resps[2]["result"], {})
        self.assertEqual(resps[3]["error"]["code"], -32601)
        self.assertEqual(resps[4]["error"]["code"], -32602)
        manifest = json.loads(resps[5]["result"]["contents"][0]["text"])
        self.assertEqual(manifest["mcp"]["tools"], list(MCP_TOOL_NAMES))
        lint_rules = json.loads(resps[6]["result"]["contents"][0]["text"])
        self.assertEqual(len(lint_rules), 24)
        media_res = json.loads(resps[7]["result"]["content"][0]["text"])
        self.assertGreaterEqual(media_res["count"], 9)
        self.assertFalse(resps[8]["result"]["isError"])

    def test_repo_agent_manifests_ready_and_portable(self) -> None:
        st = agent_status(_REPO_ROOT)
        self.assertTrue(st["all_ready"], st)
        for rel in (".mcp.json", ".codex/config.toml", ".agents/mcp_config.json", ".workbuddy/mcp.json"):
            content = (_REPO_ROOT / rel).read_text("utf8")
            self.assertNotIn("/home/", content, f"Hardcoded path leaked into {rel}")
            self.assertIn("iconcraft", content)

        mf = build_capability_manifest()
        self.assertEqual(set(mf["agent_targets"]), set(AGENT_TARGETS))
        self.assertEqual(len(mf["mcp"]["resources"]), len(MCP_RESOURCE_URIS))

    def test_init_agent_configs_idempotent_merge(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            # Pre-populate existing MCP entries that MUST NOT be clobbered
            (ws / ".mcp.json").write_text(json.dumps({"mcpServers": {"other_tool": {"command": "echo"}}}), "utf8")
            codex_dir = ws / ".codex"
            codex_dir.mkdir()
            (codex_dir / "config.toml").write_text('[mcp_servers.existing]\ncommand = "echo"\n', "utf8")

            rep = init_agent_configs("all", target_dir=ws, portable=True)
            self.assertEqual(set(rep["targets"]), set(AGENT_TARGETS))
            merged_json = json.loads((ws / ".mcp.json").read_text("utf8"))
            self.assertIn("other_tool", merged_json["mcpServers"])
            self.assertIn("iconcraft", merged_json["mcpServers"])
            self.assertNotIn("/home/", json.dumps(merged_json))

            toml_text = (codex_dir / "config.toml").read_text("utf8")
            self.assertIn("[mcp_servers.existing]", toml_text)
            self.assertIn("[mcp_servers.iconcraft]", toml_text)

            # Re-run non-portable and verify single iconcraft section (no duplicate TOML table)
            init_agent_configs("codex", target_dir=ws, portable=False)
            toml_text2 = (codex_dir / "config.toml").read_text("utf8")
            self.assertEqual(toml_text2.count("[mcp_servers.iconcraft]"), 1)
            self.assertIn("PYTHONPATH", toml_text2)
            self.assertTrue(agent_status(ws)["all_ready"])


if __name__ == "__main__":
    unittest.main()
