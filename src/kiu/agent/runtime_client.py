"""Cliente de AgentCore Runtime usado por la Lambda proxy.

Seguridad (ADR-016): el `runtimeSessionId` se deriva en el servidor a partir del
`user_id` del JWT validado y del id de conversacion. El cliente nunca elige el
id de sesion de Runtime, asi que un usuario no puede apuntar al microVM de otro.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from typing import Any

import boto3
from botocore.config import Config

# Id de conversacion que envia el navegador: solo caracteres seguros.
_CONVERSATION_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")

# Debajo del timeout de API Gateway (30 s) para poder responder un error limpio.
_READ_TIMEOUT_SECONDS = 28

_client: Any = None


class AgentRuntimeError(Exception):
    """El Runtime respondio con un error o con un cuerpo inesperado."""


def is_valid_conversation_id(value: object) -> bool:
    return isinstance(value, str) and bool(_CONVERSATION_ID.fullmatch(value))


def derive_runtime_session_id(user_id: str, conversation_id: str) -> str:
    """Id de sesion de Runtime: determinista, de 68 caracteres (minimo exigido: 33).

    Depende del usuario, por lo que el mismo `conversation_id` enviado por dos
    usuarios distintos produce sesiones (microVMs) distintas.
    """
    digest = hashlib.sha256(f"{user_id}\x1f{conversation_id}".encode()).hexdigest()
    return f"kiu-{digest}"


def _runtime_client() -> Any:
    global _client
    if _client is None:
        _client = boto3.client(
            "bedrock-agentcore",
            config=Config(
                read_timeout=_READ_TIMEOUT_SECONDS,
                connect_timeout=5,
                retries={"max_attempts": 2, "mode": "standard"},
            ),
        )
    return _client


def invoke_agent(user_id: str, conversation_id: str, message: str) -> str:
    """Envia `message` al microVM de la sesion y devuelve el texto de respuesta."""
    runtime_arn = os.environ["KIU_AGENT_RUNTIME_ARN"]
    response = _runtime_client().invoke_agent_runtime(
        agentRuntimeArn=runtime_arn,
        runtimeSessionId=derive_runtime_session_id(user_id, conversation_id),
        contentType="application/json",
        accept="application/json",
        payload=json.dumps({"message": message}).encode(),
    )
    try:
        data = json.loads(response["response"].read())
    except (KeyError, ValueError) as exc:
        raise AgentRuntimeError("Respuesta invalida del Runtime.") from exc

    if not isinstance(data, dict) or "response" not in data:
        raise AgentRuntimeError("El Runtime no devolvio una respuesta.")
    return str(data["response"])
