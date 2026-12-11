"""Aplicacion que corre DENTRO de Amazon Bedrock AgentCore Runtime.

AgentCore asigna un microVM dedicado a cada `runtimeSessionId`: CPU, memoria y
sistema de archivos aislados entre sesiones. Por eso el agente puede mantener su
historial de conversacion en memoria de proceso sin riesgo de que otro usuario lo
vea (ADR-016). La sesion vive hasta 2 horas o hasta que pase el timeout de
inactividad configurado en CDK.

Contrato HTTP de Runtime (lo implementa BedrockAgentCoreApp):
    GET  /ping          -> health check
    POST /invocations   -> payload JSON

Dos modos, segun el payload:
    {"message": "..."}                  -> JSON {"response": "..."}   (modo clasico)
    {"message": "...", "stream": true}  -> SSE con eventos propios    (ADR-020)

Eventos SSE (cada uno es `data: <json>`; el contrato es deliberadamente pequeno):
    {"type": "delta", "text": "..."}     fragmento de texto de la respuesta
    {"type": "tool",  "name": "..."}     el agente empezo a usar una herramienta
    {"type": "done"}                     la respuesta termino bien
    {"type": "error"}                    fallo; no incluye detalles internos

Los eventos crudos de Strands NO se reenvian: traen bloques de razonamiento cifrados, trazas y
datos internos que el cliente no debe ver.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from typing import Any

from bedrock_agentcore.runtime import BedrockAgentCoreApp

from kiu.agent.agent import get_agent

logger = logging.getLogger(__name__)

app = BedrockAgentCoreApp()


async def stream_events(message: str) -> AsyncIterator[dict[str, Any]]:
    """Convierte los eventos de Strands en el contrato SSE de Kiu."""
    announced_tools: set[str] = set()
    emitted = ""  # ultimo texto emitido; sirve para separar los turnos del agente
    try:
        async for event in get_agent().stream_async(message):
            text = event.get("data")
            if isinstance(text, str) and text:
                emitted = (emitted + text)[-2:]
                yield {"type": "delta", "text": text}
                continue

            tool = event.get("current_tool_use")
            if isinstance(tool, dict) and tool.get("name"):
                tool_id = str(tool.get("toolUseId", tool["name"]))
                if tool_id not in announced_tools:
                    announced_tools.add(tool_id)
                    # El texto previo a una herramienta y el posterior son turnos distintos
                    # del modelo: sin separador llegarian pegados ("...serverless.La consulta").
                    if emitted and emitted != "\n\n":
                        emitted = "\n\n"
                        yield {"type": "delta", "text": "\n\n"}
                    yield {"type": "tool", "name": str(tool["name"])}
        yield {"type": "done"}
    except Exception:
        # El detalle va al log del Runtime; al cliente solo le llega un error generico.
        logger.exception("Fallo durante el streaming del agente")
        yield {"type": "error"}


@app.entrypoint
def invoke(payload: dict[str, Any], context: Any = None) -> Any:
    """Responde un mensaje con el agente de esta sesion (microVM)."""
    message = str(payload.get("message", "")).strip()
    if not message:
        return {"error": "'message' field is required."}

    if payload.get("stream") is True:
        # AgentCore detecta el generador asincrono y responde como text/event-stream.
        return stream_events(message)

    result = get_agent()(message)
    return {"response": str(result)}


if __name__ == "__main__":
    app.run()
