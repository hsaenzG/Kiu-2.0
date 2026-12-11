"""El servidor MCP debe importarse y exponer las 7 herramientas de Kiu.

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
    "kiu_docs_search",
    "kiu_docs_read",
}


async def test_server_exposes_the_seven_kiu_tools():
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

async def test_web_search_is_not_exposed_over_mcp():
    """kiu_web_search tiene costo por uso y el MCP remoto no tiene cuota por usuario (ADR-018)."""
    names = {tool.name for tool in await mcp.list_tools()}
    assert "kiu_web_search" not in names
async def test_docs_tools_restrict_the_provider_in_their_schema():
    tools = {tool.name: tool for tool in await mcp.list_tools()}
    for name in ("kiu_docs_search", "kiu_docs_read"):
        provider = tools[name].input_schema["properties"]["provider"]
        assert set(provider["enum"]) == {"aws", "gcp", "azure"}, name
async def test_docs_search_can_be_called_through_mcp(monkeypatch):
    from types import SimpleNamespace

    from kiu.mcp_server.tools import cloud_docs
    structured = {"results": [{"title": "Aurora", "content": "Aurora Serverless v2", "contentUrl": "https://learn.microsoft.com/a"}]}
    async def fake(provider, tool_name, arguments):
        return SimpleNamespace(content=[SimpleNamespace(text="{}")], structured_content=structured, is_error=False)
    monkeypatch.setattr(cloud_docs, "_call_mcp", fake)
    result = await mcp.call_tool("kiu_docs_search", {"provider": "azure", "query": "Aurora PostgreSQL Serverless"})
    payload = json.loads(result.content[0].text)
    assert payload["status"] == "ok"
    assert payload["data"]["results"][0]["url"] == "https://learn.microsoft.com/a"
