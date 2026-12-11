"""Lambda proxy hacia AgentCore Runtime (ADR-016).

API Gateway (JWT authorizer de Cognito) -> esta Lambda -> AgentCore Runtime.

La Lambda NO ejecuta el agente. Solo:
  1. toma la identidad del JWT validado (nunca del body),
  2. aplica la cuota por usuario (DynamoDB),
  3. deriva un `runtimeSessionId` por usuario + conversacion y llama al Runtime,
     donde cada sesion corre en su propio microVM aislado.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext

from kiu.agent import runtime_client
from kiu.domain.models.session import Plan, Session
from kiu.domain.policies.quota_policy import assert_quota_available
from kiu.domain.policies.tool_policy import PolicyViolation
from kiu.domain.repositories import session_repository

powertools_logger = Logger(service="kiu-agent")
tracer = Tracer(service="kiu-agent")


@tracer.capture_lambda_handler
@powertools_logger.inject_lambda_context(log_event=False)
def handler(event: dict[str, Any], context: LambdaContext) -> dict[str, Any]:
    """Maneja una invocacion de `POST /invoke`.

    Cuerpo esperado: {"message": "...", "session_id": "<id de conversacion>"}.
    El `sub` del JWT llega en event.requestContext.authorizer.jwt.claims.sub.
    """
    correlation_id = str(uuid.uuid4())
    powertools_logger.append_keys(correlation_id=correlation_id)

    user_id = _extract_user_id(event)
    plan = Plan(event.get("plan", "free"))

    # Id de conversacion: lo propone el cliente, pero solo sirve para que el mismo
    # usuario retome su sesion; el id real del Runtime lo deriva el servidor.
    conversation_id = _extract_conversation_id(event)
    if conversation_id is None:
        conversation_id = str(uuid.uuid4())
    elif not runtime_client.is_valid_conversation_id(conversation_id):
        return _error_response("'session_id' is invalid.", correlation_id, status_code=400)

    # Cuota por USUARIO (no por conversacion): abrir otra conversacion no la reinicia.
    session: Session = session_repository.load_or_create(
        session_id=f"user#{user_id}",
        user_id=user_id,
        plan=plan,
    )

    try:
        assert_quota_available(session)
    except PolicyViolation as exc:
        powertools_logger.warning(
            "Quota exceeded",
            extra={"user_id": user_id, "queries_used": session.queries_used, "plan": plan},
        )
        return _error_response(str(exc), correlation_id, status_code=429)

    message = _extract_message(event)
    if not message:
        return _error_response("'message' field is required.", correlation_id, status_code=400)

    try:
        answer = runtime_client.invoke_agent(
            user_id=user_id, conversation_id=conversation_id, message=message
        )
    except Exception as exc:
        powertools_logger.exception(
            "Agent runtime invocation failed", extra={"exc_type": type(exc).__name__}
        )
        return _error_response(
            f"Agent error: {type(exc).__name__}", correlation_id, status_code=500
        )

    session_repository.increment_and_persist(session)

    return _http_response(
        200,
        {"correlation_id": correlation_id, "session_id": conversation_id, "response": answer},
    )


# ---------------------------------------------------------------------------
# Helpers privados
# ---------------------------------------------------------------------------


def _parse_body(event: dict[str, Any]) -> dict[str, Any]:
    """Body de API Gateway (JSON string) o campos al nivel raiz (invocacion directa)."""
    raw = event.get("body")
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return event


def _extract_user_id(event: dict[str, Any]) -> str:
    """`sub` del JWT validado por API Gateway; `user_id` del evento solo en invocacion directa.

    Un `user_id` dentro del body de API Gateway se ignora a proposito.
    """
    try:
        claims: dict[str, Any] = event["requestContext"]["authorizer"]["jwt"]["claims"]
        sub = claims.get("sub") or claims.get("cognito:username")
        if sub:
            return str(sub)
    except (KeyError, TypeError):
        pass
    return str(event.get("user_id", "anonymous"))


def _extract_message(event: dict[str, Any]) -> str:
    return str(_parse_body(event).get("message", "")).strip()


def _extract_conversation_id(event: dict[str, Any]) -> str | None:
    value = _parse_body(event).get("session_id")
    return None if value in (None, "") else str(value)


def _http_response(status_code: int, payload: dict[str, Any]) -> dict[str, Any]:
    """Respuesta en formato API Gateway HTTP API 2.0 (el cuerpo va en `body`)."""
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(payload, ensure_ascii=False),
    }


def _error_response(message: str, correlation_id: str, status_code: int) -> dict[str, Any]:
    return _http_response(status_code, {"correlation_id": correlation_id, "error": message})
