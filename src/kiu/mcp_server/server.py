"""Kiu MCP Server — exposes the 5 Kiu tools over the MCP protocol.

Run locally:
    python -m kiu.mcp_server.server

The server can be registered as an MCP target in AgentCore Gateway
or used directly by any MCP-compatible client (Kiro IDE, Claude Desktop, etc.).
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP  # type: ignore[import-untyped]

from kiu.mcp_server.tools.explain_service import kiu_explain_service
from kiu.mcp_server.tools.get_architecture import kiu_get_architecture
from kiu.mcp_server.tools.list_sources import kiu_list_sources
from kiu.mcp_server.tools.search_knowledge import kiu_search_knowledge
from kiu.mcp_server.tools.validate_plan import kiu_validate_plan

mcp = FastMCP(
    "Kiu",
    description=(
        "Kiu MCP server — search cloud documentation, explain services, "
        "validate infrastructure plans, and explore Kiu architecture."
    ),
)

mcp.add_tool(kiu_search_knowledge)
mcp.add_tool(kiu_get_architecture)
mcp.add_tool(kiu_explain_service)
mcp.add_tool(kiu_validate_plan)
mcp.add_tool(kiu_list_sources)

if __name__ == "__main__":
    mcp.run()
