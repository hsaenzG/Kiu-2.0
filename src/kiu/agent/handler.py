"""Lambda / AgentCore Runtime entry point para el agente Kiu.

Cambios respecto a la versión original:
  - SEC-1: user_id se extrae del JWT validado por API Gateway
    (event.requestContext.authorizer.jwt.claims.sub), no del body.
  - REL-3: La sesión se carga desde DynamoDB antes de verificar cuota;
    el contador queries_used se incrementa de forma atómica tras cada
    invocación exitosa.
  - OPS-4: Todos los logs de error pasan por powertools_logger para
    mantener formato JSON estructurado en CloudWatch.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext

from kiu.agent.agent import get_agent
from kiu.domain.models.session import Plan, Session
from kiu.domain.policies.quota_policy import assert_quota_available
from kiu.domain.policies.tool_policy import PolicyViolation
from kiu.domain.repositories import session_repository

powertools_logger = Logger(service="kiu-agent")
tracer = Tracer(service="kiu-agent")
# logger nativo solo para compatibilidad con librerías que no conocen Powertools.
logger = logging.getLogger(__name__)


@tracer.capture_lambda_handler
@powertools_logger.inject_lambda_context(log_event=False)
def handler(event: dict[str, Any], context: LambdaContext) -> dict[str, Any]:
    """Maneja una invocación del agente Kiu.

    Cuando viene de API Gateway HTTP (el camino normal de producción),
    el JWT ya fue validado por el authorizer de Cognito antes de que
    Lambda sea invocado. El sub del token llega en:
        event["requestContext"]["authorizer"]["jwt"]["claims"]["sub"]

    Para invocaciones directas (tests de integración, scripts locales)
    se acepta user_id del body, pero SOLO si no hay contexto JWT.
    """
    correlation_id = str(uuid.uuid4())
    powertools_logger.append_keys(correlation_id=correlation_id)

    # ------------------------------------------------------------------
    # Extraer identidad del JWT (producción) o del body (desarrollo).
    # ------------------------------------------------------------------
    user_id = _extract_user_id(event)
    plan = Plan(event.get("plan", "free"))
    session_id = event.get("session_id") or str(uuid.uuid4())

    # ------------------------------------------------------------------
    # Cargar sesión desde DynamoDB (con estado real de queries_used).
    # ------------------------------------------------------------------
    session: Session = session_repository.load_or_create(
        session_id=session_id,
        user_id=user_id,
        plan=plan,
    )

    # ------------------------------------------------------------------
    # Verificar cuota antes de invocar el agente.
    # ------------------------------------------------------------------
    try:
        assert_quota_available(session)
    except PolicyViolation as exc:
        powertools_logger.warning(
            "Quota exceeded",
            extra={"user_id": user_id, "queries_used": session.queries_used, "plan": plan},
        )
        return _error_response(str(exc), correlation_id, status_code=429)

    # ------------------------------------------------------------------
    # Validar payload.
    # ------------------------------------------------------------------
    message: str = _extract_message(event)
    if not message:
        return _error_response("'message' field is required.", correlation_id, status_code=400)

    # ------------------------------------------------------------------
    # Invocar el agente.
    # ------------------------------------------------------------------
    agent = get_agent()
    try:
        result = agent(message)
    except Exception as exc:
        powertools_logger.exception(
            "Agent invocation failed",
            extra={"exc_type": type(exc).__name__},
        )
        return _error_response(
            f"Agent error: {type(exc).__name__}",
            correlation_id,
            status_code=500,
        )

    # ------------------------------------------------------------------
    # Incrementar cuota de forma atómica en DynamoDB.
    # ------------------------------------------------------------------
    session_repository.increment_and_persist(session)

    return _http_response(
        200, {"correlation_id": correlation_id, "response": str(result)}
    )


# ---------------------------------------------------------------------------
# Helpers privados
# ---------------------------------------------------------------------------

def _extract_user_id(event: dict[str, Any]) -> str:
    """Extrae el sub del JWT validado por API Gateway, o user_id del body.

    Prioridad:
      1. JWT sub de Cognito (producción via API GW con JWT authorizer).
      2. user_id del body del evento (invocaciones directas / testing).
      3. "anonymous" como fallback último.
    """
    # Ruta de API Gateway HTTP con JWT authorizer de Cognito.
    try:
        jwt_claims: dict[str, Any] = (
            event["requestContext"]["authorizer"]["jwt"]["claims"]
        )
        sub = jwt_claims.get("sub") or jwt_claims.get("cognito:username")
        if sub:
            return str(sub)
    except (KeyError, TypeError):
        pass

    # Invocación directa (testing, local dev).
    return event.get("user_id", "anonymous")


def _extract_message(event: dict[str, Any]) -> str:
    """Extrae el mensaje del body, aceptando body como JSON string o dict."""
    # API Gateway envuelve el body en una clave "body" como JSON string.
    if "body" in event and isinstance(event["body"], str):
        try:
            body = json.loads(event["body"])
            return body.get("message", "").strip()
        except json.JSONDecodeError:
            return ""

    # Invocación directa: el mensaje está al nivel raíz.
    return event.get("message", "").strip()


def _http_response(status_code: int, payload: dict[str, Any]) -> dict[str, Any]:
    """Respuesta en formato API Gateway HTTP API 2.0 (el cuerpo va en `body`)."""
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(payload, ensure_ascii=False),
    }


def _error_response(message: str, correlation_id: str, status_code: int) -> dict[str, Any]:
    return _http_response(status_code, {"correlation_id": correlation_id, "error": message})


# ---------------------------------------------------------------------------
# Helper de desarrollo local
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    query = " ".join(sys.argv[1:]) or "¿Qué es Amazon DynamoDB?"
    payload = {
        "session_id": "local-dev",
        "user_id": "developer",
        "plan": "free",
        "message": query,
    }
    print(json.dumps(handler(payload, None), ensure_ascii=False, indent=2))  # type: ignore[arg-type]
