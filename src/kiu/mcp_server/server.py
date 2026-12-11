"""Kiu MCP Server — exposes the 7 Kiu tools over the MCP protocol.

Local (stdio):  python -m kiu.mcp_server.server
Remoto:         AgentCore Runtime con protocolo MCP (ver `runtime/mcp_main.py`, ADR-017).
"""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer
from starlette.requests import Request
from starlette.responses import JSONResponse

from kiu.mcp_server.tools.cloud_docs import docs_read, docs_search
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
# Documentacion oficial de AWS, Google Cloud y Azure (ADR-021). No incluye kiu_web_search:
# tiene costo por uso y el MCP remoto no tiene cuota por usuario.
mcp.add_tool(docs_search, name="kiu_docs_search")
mcp.add_tool(docs_read, name="kiu_docs_read")


@mcp.custom_route("/ping", methods=["GET"])  # type: ignore[untyped-decorator]
async def ping(request: Request) -> JSONResponse:
    """Health check que AgentCore Runtime consulta en modo MCP."""
    return JSONResponse({"status": "Healthy"})


if __name__ == "__main__":
    mcp.run()
