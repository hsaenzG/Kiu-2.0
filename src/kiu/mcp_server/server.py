"""Kiu MCP Server — exposes the 5 Kiu tools over the MCP protocol.

Local (stdio):  python -m kiu.mcp_server.server
Remoto:         AgentCore Runtime con protocolo MCP (ver `runtime/mcp_main.py`, ADR-017).
"""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer
from starlette.requests import Request
from starlette.responses import JSONResponse

from kiu.mcp_server.tools.explain_service import kiu_explain_service
from kiu.mcp_server.tools.get_architecture import kiu_get_architecture
from kiu.mcp_server.tools.list_sources import kiu_list_sources
from kiu.mcp_server.tools.search_knowledge import kiu_search_knowledge
from kiu.mcp_server.tools.validate_plan import kiu_validate_plan

mcp = MCPServer(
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


@mcp.custom_route("/ping", methods=["GET"])  # type: ignore[untyped-decorator]
async def ping(request: Request) -> JSONResponse:
    """Health check que AgentCore Runtime consulta en modo MCP."""
    return JSONResponse({"status": "Healthy"})


if __name__ == "__main__":
    mcp.run()
