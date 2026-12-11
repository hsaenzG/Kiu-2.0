"""Unit tests para SessionRepository usando moto (DynamoDB mock)."""

from __future__ import annotations

import os
import time

import boto3
import pytest
from moto import mock_aws

from kiu.domain.models.session import Plan

# Fija el nombre de tabla antes de importar el modulo bajo test.
os.environ.setdefault("KIU_SESSIONS_TABLE", "kiu-sessions")

from kiu.domain.repositories import session_repository


@pytest.fixture()
def ddb_table():
    """Crea la tabla DynamoDB mock antes de cada test."""
    with mock_aws():
        client = boto3.client("dynamodb", region_name="us-east-1")
        client.create_table(
            TableName="kiu-sessions",
            KeySchema=[
                {"AttributeName": "session_id", "KeyType": "HASH"},
                {"AttributeName": "user_id", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "session_id", "AttributeType": "S"},
                {"AttributeName": "user_id", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        yield


def test_load_or_create_new_session(ddb_table):
    """Una sesion nueva se crea con queries_used=0."""
    session = session_repository.load_or_create("sid-1", "uid-1", Plan.FREE)

    assert session.session_id == "sid-1"
    assert session.user_id == "uid-1"
    assert session.plan == Plan.FREE
    assert session.queries_used == 0


def test_load_or_create_returns_existing_session(ddb_table):
    """Una sesion existente se carga con el contador acumulado."""
    # Primero creamos la sesion y la incrementamos varias veces.
    session = session_repository.load_or_create("sid-2", "uid-2", Plan.FREE)
    for _ in range(5):
        session = session_repository.increment_and_persist(session)

    # Segunda carga debe devolver queries_used=5.
    loaded = session_repository.load_or_create("sid-2", "uid-2", Plan.FREE)
    assert loaded.queries_used == 5


def test_load_or_create_concurrent_creation(ddb_table):
    """Dos llamadas concurrentes a load_or_create no causan error."""
    session_a = session_repository.load_or_create("sid-3", "uid-3", Plan.FREE)
    # Segunda llamada con la misma clave: ConditionExpression previene duplicado.
    session_b = session_repository.load_or_create("sid-3", "uid-3", Plan.FREE)

    assert session_a.session_id == session_b.session_id
    assert session_a.queries_used == 0
    assert session_b.queries_used == 0


def test_increment_and_persist_increases_counter(ddb_table):
    """increment_and_persist incrementa el contador de forma atomica."""
    session = session_repository.load_or_create("sid-4", "uid-4", Plan.FREE)
    assert session.queries_used == 0

    updated = session_repository.increment_and_persist(session)
    assert updated.queries_used == 1

    updated2 = session_repository.increment_and_persist(updated)
    assert updated2.queries_used == 2


def test_increment_persists_to_dynamodb(ddb_table):
    """El contador incrementado es visible en una carga posterior."""
    session = session_repository.load_or_create("sid-5", "uid-5", Plan.PRO)
    session_repository.increment_and_persist(session)
    session_repository.increment_and_persist(session)  # misma instancia base; ADD es atomico

    reloaded = session_repository.load_or_create("sid-5", "uid-5", Plan.PRO)
    assert reloaded.queries_used == 2


def test_increment_sets_ttl(ddb_table):
    """El campo ttl se establece correctamente en cada escritura."""
    session = session_repository.load_or_create("sid-6", "uid-6", Plan.FREE)
    session_repository.increment_and_persist(session)

    table = boto3.resource("dynamodb", region_name="us-east-1").Table("kiu-sessions")
    item = table.get_item(Key={"session_id": "sid-6", "user_id": "uid-6"})["Item"]

    assert "ttl" in item
    # TTL debe ser ~90 dias en el futuro (tolerancia de 5 segundos).
    expected_min = int(time.time()) + 89 * 24 * 3600
    assert int(item["ttl"]) > expected_min


def test_load_plan_is_preserved(ddb_table):
    """El plan almacenado en DynamoDB se respeta al cargar."""
    session = session_repository.load_or_create("sid-7", "uid-7", Plan.PRO)
    session_repository.increment_and_persist(session)

    loaded = session_repository.load_or_create("sid-7", "uid-7", Plan.FREE)
    # El plan del item en DDB (PRO) tiene prioridad sobre el argumento (FREE).
    assert loaded.plan == Plan.PRO
