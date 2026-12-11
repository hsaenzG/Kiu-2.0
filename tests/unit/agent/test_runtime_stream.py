"""Contrato SSE del Runtime: solo eventos propios, sin datos internos de Strands."""

from __future__ import annotations

import inspect
import unittest.mock as mock
from collections.abc import AsyncIterator
from typing import Any

import pytest

from kiu.agent import runtime_app


class _FakeAgent:
    """Agente falso que emite eventos con la forma real de `Agent.stream_async`."""

    def __init__(self, events: list[dict[str, Any]], fail_after: int | None = None) -> None:
        self._events = events
        self._fail_after = fail_after

    async def stream_async(self, message: str) -> AsyncIterator[dict[str, Any]]:
        for index, event in enumerate(self._events):
            if self._fail_after is not None and index == self._fail_after:
                raise RuntimeError("detalle interno: arn:aws:secret-no-debe-salir")
            yield event


async def _collect(message: str = "hola") -> list[dict[str, Any]]:
    return [event async for event in runtime_app.stream_events(message)]


def _with_agent(agent: _FakeAgent):
    return mock.patch.object(runtime_app, "get_agent", return_value=agent)


async def test_text_chunks_become_delta_events_then_done():
    events = [
        {"event": {"messageStart": {"role": "assistant"}}},
        {"data": "Hola", "delta": {"text": "Hola"}},
        {"data": " mundo", "delta": {"text": " mundo"}},
        {"result": object()},
    ]
    with _with_agent(_FakeAgent(events)):
        out = await _collect()

    assert out == [
        {"type": "delta", "text": "Hola"},
        {"type": "delta", "text": " mundo"},
        {"type": "done"},
    ]


async def test_tool_use_is_announced_once_per_tool_call():
    call = {"toolUseId": "t1", "name": "kiu_web_search"}
    events = [
        {"current_tool_use": call, "type": "tool_use_stream", "delta": {"toolUse": {"input": '{"q'}}},
        {"current_tool_use": call, "type": "tool_use_stream", "delta": {"toolUse": {"input": 'uery"}'}}},
        {"current_tool_use": {"toolUseId": "t2", "name": "kiu_explain_service"}},
        {"data": "Listo"},
    ]
    with _with_agent(_FakeAgent(events)):
        out = await _collect()

    assert out == [
        {"type": "tool", "name": "kiu_web_search"},
        {"type": "tool", "name": "kiu_explain_service"},
        {"type": "delta", "text": "Listo"},
        {"type": "done"},
    ]


async def test_internal_strands_data_is_never_forwarded():
    secret_blob = "rsn_eyJhbGciOiJFUzI1NiJ9-bloque-cifrado"
    events = [
        {"reasoningRedactedContent": secret_blob, "reasoning": True},
        {"message": {"role": "assistant", "content": [{"reasoningContent": {"redactedContent": secret_blob}}]}},
        {"event_loop_cycle_trace": "<Trace>", "model": object(), "system_prompt": "PROMPT-INTERNO"},
        {"data": "Respuesta", "system_prompt": "PROMPT-INTERNO", "tool_config": {"x": 1}},
    ]
    with _with_agent(_FakeAgent(events)):
        out = await _collect()

    serialized = str(out)
    assert secret_blob not in serialized
    assert "PROMPT-INTERNO" not in serialized
    assert out == [{"type": "delta", "text": "Respuesta"}, {"type": "done"}]


async def test_empty_text_chunks_are_skipped():
    with _with_agent(_FakeAgent([{"data": ""}, {"data": "ok"}])):
        out = await _collect()

    assert out == [{"type": "delta", "text": "ok"}, {"type": "done"}]


async def test_failure_midstream_emits_generic_error_without_internal_details():
    events = [{"data": "Parte 1"}, {"data": "nunca llega"}]
    with _with_agent(_FakeAgent(events, fail_after=1)):
        out = await _collect()

    assert out == [{"type": "delta", "text": "Parte 1"}, {"type": "error"}]
    assert "secret" not in str(out)
    assert "arn:aws" not in str(out)


async def test_entrypoint_streams_only_when_stream_is_true():
    with _with_agent(_FakeAgent([{"data": "x"}])):
        streamed = runtime_app.invoke({"message": "hola", "stream": True})
        assert inspect.isasyncgen(streamed)
        await streamed.aclose()


@pytest.mark.parametrize("flag", [False, None, "true", 1, "yes"])
def test_entrypoint_uses_json_mode_unless_stream_is_exactly_true(flag):
    agent = mock.MagicMock(return_value="respuesta")
    payload: dict[str, Any] = {"message": "hola"}
    if flag is not None:
        payload["stream"] = flag

    with mock.patch.object(runtime_app, "get_agent", return_value=agent):
        out = runtime_app.invoke(payload)

    assert out == {"response": "respuesta"}


def test_entrypoint_rejects_empty_message_in_both_modes():
    with mock.patch.object(runtime_app, "get_agent") as get_agent:
        assert "error" in runtime_app.invoke({"message": "  ", "stream": True})
        assert "error" in runtime_app.invoke({"message": ""})

    get_agent.assert_not_called()


async def test_text_before_a_tool_call_is_separated_from_the_text_after_it():
    events = [
        {"data": "Voy a buscar."},
        {"current_tool_use": {"toolUseId": "t1", "name": "kiu_web_search"}},
        {"data": "Resultado."},
    ]
    with _with_agent(_FakeAgent(events)):
        out = await _collect()
    assert out == [
        {"type": "delta", "text": "Voy a buscar."},
        {"type": "delta", "text": "\n\n"},
        {"type": "tool", "name": "kiu_web_search"},
        {"type": "delta", "text": "Resultado."},
        {"type": "done"},
    ]
