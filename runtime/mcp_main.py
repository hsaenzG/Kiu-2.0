"""Entrypoint del servidor MCP de Kiu en AgentCore Runtime (protocolo MCP).

AgentCore espera el servidor MCP en 0.0.0.0:8000/mcp. Usamos modo stateless:
las herramientas de Kiu son de solo lectura y no guardan estado entre llamadas.
`make build-runtime` copia este archivo a la raiz del ZIP, junto a `kiu/`.
"""

from kiu.mcp_server.server import mcp

if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8000, stateless_http=True)
