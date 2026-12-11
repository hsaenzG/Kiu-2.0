"""Aplicacion que corre DENTRO de Amazon Bedrock AgentCore Runtime.

AgentCore asigna un microVM dedicado a cada `runtimeSessionId`: CPU, memoria y
sistema de archivos aislados entre sesiones. Por eso el agente puede mantener su
historial de conversacion en memoria de proceso sin riesgo de que otro usuario lo
vea (ADR-016). La sesion vive hasta 8 horas o hasta que pase el timeout de
inactividad configurado en CDK.

Contrato HTTP de Runtime (lo implementa BedrockAgentCoreApp):
    GET  /ping          -> health check
    POST /invocations   -> payload JSON, respuesta JSON
"""

from __future__ import annotations

import logging
from typing import Any

from bedrock_agentcore.runtime import BedrockAgentCoreApp

from kiu.agent.agent import get_agent

logger = logging.getLogger(__name__)

app = BedrockAgentCoreApp()


@app.entrypoint
def invoke(payload: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """Responde un mensaje usando el agente de esta sesion (microVM)."""
    message = str(payload.get("message", "")).strip()
    if not message:
        return {"error": "'message' field is required."}

    result = get_agent()(message)
    return {"response": str(result)}


if __name__ == "__main__":
    app.run()
