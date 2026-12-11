"""SessionRepository — lectura y persistencia de sesiones en DynamoDB.

Implementa el patrón optimistic locking con ADD atómico para el contador
de cuota: evita race conditions cuando múltiples invocaciones concurrentes
del mismo usuario ocurren al mismo tiempo (Lambda escala horizontalmente).

Esquema de la tabla (kiu-sessions):
    PK: session_id (S)
    SK: user_id    (S)
    Atributos adicionales:
        plan          (S)  — "free" | "pro"
        queries_used  (N)  — contador de invocaciones consumidas
        created_at    (S)  — ISO-8601
        ttl           (N)  — epoch Unix; usado por DynamoDB TTL
"""

from __future__ import annotations

import logging
import os
import time
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import boto3
from botocore.exceptions import ClientError

from kiu.domain.models.session import Plan, Session

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table

logger = logging.getLogger(__name__)

# TTL por defecto: 90 días a partir de la última escritura.
_SESSION_TTL_DAYS = 90
# Nombre de la tabla leído del entorno; fallback para tests locales.
_TABLE_NAME = os.environ.get("KIU_SESSIONS_TABLE", "kiu-sessions")


def _get_table() -> Table:
    dynamodb = boto3.resource("dynamodb")
    return dynamodb.Table(_TABLE_NAME)  # type: ignore[return-value]


def load_or_create(session_id: str, user_id: str, plan: Plan) -> Session:
    """Carga la sesión desde DynamoDB o crea una nueva si no existe.

    Si el item ya existe, conserva el contador `queries_used` acumulado.
    Si no existe, escribe un item nuevo con contador en 0.
    """
    table = _get_table()
    try:
        response = table.get_item(
            Key={"session_id": session_id, "user_id": user_id},
            ConsistentRead=True,
        )
    except ClientError:
        logger.exception(
            "DynamoDB get_item failed: session_id=%s user_id=%s", session_id, user_id
        )
        # Si DynamoDB no está disponible, creamos una sesión en memoria
        # sin persistencia para no bloquear la invocación del agente.
        return Session(session_id=session_id, user_id=user_id, plan=plan)

    item = response.get("Item")
    if item:
        return Session(
            session_id=item["session_id"],
            user_id=item["user_id"],
            plan=Plan(item.get("plan", plan.value)),
            queries_used=int(item.get("queries_used", 0)),
            created_at=datetime.fromisoformat(
                item.get("created_at", datetime.now(UTC).isoformat())
            ),
        )

    # Sesión nueva: persiste con contador 0.
    _upsert(table, session_id, user_id, plan, queries_used=0)
    return Session(session_id=session_id, user_id=user_id, plan=plan)


def increment_and_persist(session: Session) -> Session:
    """Incrementa `queries_used` de forma atómica en DynamoDB.

    Usa ADD para hacer el incremento atómico (safe bajo concurrencia).
    Retorna una copia del Session con el nuevo contador.

    Si DynamoDB falla, loggea el error pero no bloquea la respuesta
    al usuario (el agente ya procesó la solicitud exitosamente).
    """
    table = _get_table()
    ttl = int(time.time()) + int(timedelta(days=_SESSION_TTL_DAYS).total_seconds())

    try:
        response = table.update_item(
            Key={"session_id": session.session_id, "user_id": session.user_id},
            UpdateExpression=(
                "ADD queries_used :inc "
                "SET #plan = :plan, created_at = if_not_exists(created_at, :now), #ttl = :ttl"
            ),
            ExpressionAttributeNames={"#plan": "plan", "#ttl": "ttl"},
            ExpressionAttributeValues={
                ":inc": 1,
                ":plan": session.plan.value,
                ":now": session.created_at.isoformat(),
                ":ttl": ttl,
            },
            ReturnValues="UPDATED_NEW",
        )
        new_count = int(response["Attributes"].get("queries_used", session.queries_used + 1))
        return session.model_copy(update={"queries_used": new_count})

    except ClientError:
        logger.exception(
            "DynamoDB increment failed (non-fatal): session_id=%s user_id=%s",
            session.session_id,
            session.user_id,
        )
        # Retornamos la sesión con el incremento local para no bloquear
        # la respuesta. La inconsistencia es eventual y no crítica.
        return session.increment_usage()


# ---------------------------------------------------------------------------
# Interno
# ---------------------------------------------------------------------------

def _upsert(
    table: Table,
    session_id: str,
    user_id: str,
    plan: Plan,
    queries_used: int,
) -> None:
    """Escribe o actualiza el item de sesión completo."""
    ttl = int(time.time()) + int(timedelta(days=_SESSION_TTL_DAYS).total_seconds())
    try:
        table.put_item(
            Item={
                "session_id": session_id,
                "user_id": user_id,
                "plan": plan.value,
                "queries_used": queries_used,
                "created_at": datetime.now(UTC).isoformat(),
                "ttl": ttl,
            },
            ConditionExpression="attribute_not_exists(session_id)",
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            # La sesión ya fue creada por otra invocación concurrente; es normal.
            logger.debug(
                "Session already exists (race condition resolved): session_id=%s", session_id
            )
        else:
            logger.exception("DynamoDB put_item failed: session_id=%s", session_id)
