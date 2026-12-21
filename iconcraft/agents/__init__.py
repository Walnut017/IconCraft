"""IconCraft v3.0 mainstream AI Agent compatibility & MCP server package."""
from .adapters import (
    AGENT_TARGETS,
    agent_status,
    build_capability_manifest,
    init_agent_configs,
)
from .mcp_server import (
    MCP_RESOURCE_URIS,
    MCP_TOOL_NAMES,
    SUPPORTED_PROTOCOLS,
    handle_rpc_message,
    self_test,
    serve_stdio,
)
from .resource_store import ResourceStore, get_resource_store

__all__ = [
    "AGENT_TARGETS",
    "MCP_RESOURCE_URIS",
    "MCP_TOOL_NAMES",
    "SUPPORTED_PROTOCOLS",
    "ResourceStore",
    "agent_status",
    "build_capability_manifest",
    "get_resource_store",
    "handle_rpc_message",
    "init_agent_configs",
    "self_test",
    "serve_stdio",
]
