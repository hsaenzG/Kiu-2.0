"""El servidor MCP debe importarse y exponer las 5 herramientas de Kiu.

Regresion: con `mcp>=1.9` pip instalo mcp 2.x, donde `FastMCP` se renombro a
`MCPServer`, y el servidor dejo de arrancar sin que ningun test lo detectara.
"""

from __future__ import annotations

import json

from kiu.mcp_server.server import mcp

EXPECTED_TOOLS = {
    "kiu_search_knowledge",
    "kiu_get_architecture",
    "kiu_explain_service",
    "kiu_validate_plan",
    "kiu_list_sources",
}


async def test_server_exposes_the_five_kiu_tools():
    result = await mcp.list_tools()
    names = {tool.name for tool in result}
    assert names == EXPECTED_TOOLS


async def test_every_tool_has_a_description_and_input_schema():
    result = await mcp.list_tools()
    for tool in result:
        assert tool.description, tool.name
        assert tool.input_schema["type"] == "object", tool.name


async def test_tool_call_returns_a_tool_result_envelope():
    result = await mcp.call_tool("kiu_list_sources", {})
    payload = json.loads(result.content[0].text)
    assert payload["status"] == "ok"
    assert payload["data"]["total"] >= 3


def test_ping_health_check_for_agentcore_runtime():
    """AgentCore Runtime consulta GET /ping en modo MCP."""
    from starlette.testclient import TestClient

    client = TestClient(mcp.streamable_http_app())
    response = client.get("/ping")

    assert response.status_code == 200
    assert response.json() == {"status": "Healthy"}
