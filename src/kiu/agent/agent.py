"""Kiu Agent — single-agent implementation using Strands Agents Harness.

Architecture decision: one agent with specialized tools before any multi-agent split
(ADR-010). The agent runs inside Amazon Bedrock AgentCore Runtime.
"""

from __future__ import annotations

import logging
import os

from strands import Agent  # type: ignore[import-untyped]
from strands.models import BedrockModel  # type: ignore[import-untyped]

from kiu.agent.prompts import SYSTEM_PROMPT
from kiu.mcp_server.tools.cloud_docs import kiu_docs_read, kiu_docs_search
from kiu.mcp_server.tools.explain_service import kiu_explain_service
from kiu.mcp_server.tools.get_architecture import kiu_get_architecture
from kiu.mcp_server.tools.list_sources import kiu_list_sources
from kiu.mcp_server.tools.search_knowledge import kiu_search_knowledge
from kiu.mcp_server.tools.validate_plan import kiu_validate_plan
from kiu.mcp_server.tools.web_search import kiu_web_search

logger = logging.getLogger(__name__)


# Amazon Ergo 1.0 (ADR-019): modelo de razonamiento orientado a ingenieria de software y trabajo
# agentico. Solo se invoca por perfil de inferencia. NO acepta el parametro `temperature`:
# no lo configures en BedrockModel (Bedrock responde ValidationException).
DEFAULT_MODEL_ID = "us.amazon.ergo-1.0"


def _default_model_id() -> str:
    """Return the Bedrock model ID from the environment or fall back to a default."""
    return os.environ.get("KIU_MODEL_ID", DEFAULT_MODEL_ID)


def build_agent() -> Agent:
    """Build and return the Kiu agent with all registered tools.

    The agent is stateless at construction time; session context is injected
    per invocation via the AgentCore Runtime.
    """
    model_id = _default_model_id()
    logger.info("Building Kiu agent with model_id=%s", model_id)

    model = BedrockModel(model_id=model_id)

    return Agent(
        model=model,
        system_prompt=SYSTEM_PROMPT,
        # Sin handler de consola: el predeterminado imprime cada respuesta y AgentCore la copia a
        # CloudWatch Logs, donde puede haber datos personales.
        callback_handler=None,
        tools=[
            kiu_search_knowledge,
            kiu_get_architecture,
            kiu_explain_service,
            kiu_validate_plan,
            kiu_list_sources,
            # Solo en el chat (ADR-018): tiene costo por uso y el MCP remoto no tiene cuota.
            kiu_web_search,
            # Documentacion oficial de AWS, Google Cloud y Azure via MCP (ADR-021). Solo en el chat.
            kiu_docs_search,
            kiu_docs_read,
        ],
    )


# Module-level singleton — AgentCore Runtime reuses this across warm invocations.
_agent: Agent | None = None


def get_agent() -> Agent:
    global _agent
    if _agent is None:
        _agent = build_agent()
    return _agent
