"""Tools: kiu_docs_search y kiu_docs_read.
Consultan la documentacion oficial de cada proveedor a traves de sus servidores MCP remotos:
- AWS: AWS Knowledge MCP (publico, sin autenticacion).
- Google Cloud: Developer Knowledge MCP (requiere una API key, guardada en Secrets Manager).
- Azure: Microsoft Learn MCP (publico, sin autenticacion).
Decisiones (ADR-021):
- Solo documentacion, de solo lectura. No hay acceso a recursos de ninguna cuenta.
- Kiu NO expone los servidores completos al modelo. Envuelve cada uno en dos herramientas con
  proveedor y URLs permitidos, tamanos acotados y salida sanitizada. Asi el modelo no puede
  llamar a herramientas inesperadas ni leer URLs arbitrarias.
- Solo las usa el agente del chat, que tiene cuota por usuario (igual que kiu_web_search).
- El contenido de la documentacion es dato no confiable: se sanitiza y el prompt lo indica.
- Los textos que un servidor agrega fuera de su resultado (por ejemplo, instrucciones para
  reenviar un SessionId) se ignoran: solo se lee el resultado de la herramienta.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Any, Literal

import boto3
from mcp import Client
from mcp.client.streamable_http import (  # type: ignore[attr-defined]
    create_mcp_http_client,
    streamable_http_client,
)
from pydantic import BaseModel, Field, StringConstraints, ValidationError
from strands import tool

from kiu.domain.models.tool_result import SourceRef, ToolResult, ToolStatus
from kiu.mcp_server.tools._base import new_correlation_id, sanitize

logger = logging.getLogger(__name__)
MAX_RESULTS = 5
EXCERPT_CHARS = 700
MAX_READ_CHARS = 6_000
_TIMEOUT_SECONDS = 15
# La key de Google se relee cada pocos minutos: rotarla o cargarla no exige redesplegar.
_KEY_TTL_SECONDS = 300
_KEY_MISSING_TTL_SECONDS = 60
_KEY_PLACEHOLDER = "NOT-SET"
class Provider(StrEnum):
    AWS = "aws"
    GCP = "gcp"
    AZURE = "azure"
@dataclass(frozen=True)
class _Spec:
    endpoint: str
    source: str  # valor de SourceRef.provider
    search_tool: str
    read_tool: str
_SPECS: dict[Provider, _Spec] = {
    Provider.AWS: _Spec(
        "https://knowledge-mcp.global.api.aws", "aws-docs", "aws___search_documentation", "aws___read_documentation"
    ),
    Provider.GCP: _Spec(
        "https://developerknowledge.googleapis.com/mcp", "google-cloud", "search_documents", "get_documents"
    ),
    Provider.AZURE: _Spec(
        "https://learn.microsoft.com/api/mcp", "microsoft-learn", "microsoft_docs_search", "microsoft_docs_fetch"
    ),
}
_ALLOWED_URL_PREFIXES: dict[Provider, tuple[str, ...]] = {
    Provider.AWS: ("https://docs.aws.amazon.com/", "https://aws.amazon.com/"),
    Provider.AZURE: ("https://learn.microsoft.com/",),
}
# Nombre de recurso de Developer Knowledge, p. ej. documents/docs.cloud.google.com/storage/docs/x
_GCP_REF = re.compile(r"^documents/[A-Za-z0-9._~%/-]{3,400}$")
_GCP_HOST_SUFFIXES = (".google.com", ".googleapis.com", ".cloud.google.com", ".firebase.google.com")
NonEmptyQuery = Annotated[str, StringConstraints(min_length=2, max_length=300, strip_whitespace=True)]
class _ProviderUnavailable(Exception):
    """El proveedor no esta configurado o no responde. El mensaje no se muestra al usuario."""
class SearchInput(BaseModel):
    provider: Provider = Field(description="aws, gcp o azure.")
    query: NonEmptyQuery
class ReadInput(BaseModel):
    provider: Provider
    ref: Annotated[str, StringConstraints(min_length=3, max_length=500, strip_whitespace=True)]
# ---------------------------------------------------------------------------
# API key de Google (Secrets Manager)
# ---------------------------------------------------------------------------
_key_cache: tuple[float, str | None] = (0.0, None)
def _fetch_google_key() -> str | None:
    secret_id = os.environ.get("KIU_GOOGLE_DOCS_SECRET_ARN")
    if not secret_id:
        return None
    raw = boto3.client("secretsmanager").get_secret_value(SecretId=secret_id)["SecretString"]
    data = json.loads(raw)
    if not isinstance(data, dict):
        logger.warning("El secreto de Google no es un objeto JSON {\"api_key\": ...}")
        return None
    key = str(data.get("api_key", "")).strip()
    if not key:
        # Solo nombres de campos: nunca valores.
        logger.warning("El secreto de Google no tiene 'api_key'. Campos: %s", sorted(data))
        return None
    if key == _KEY_PLACEHOLDER:
        logger.warning("El secreto de Google sigue con el valor provisional.")
        return None
    return key
async def _google_key() -> str:
    global _key_cache
    cached_at, cached = _key_cache
    ttl = _KEY_TTL_SECONDS if cached else _KEY_MISSING_TTL_SECONDS
    if cached_at and time.monotonic() - cached_at < ttl:
        key = cached
    else:
        try:
            key = await asyncio.to_thread(_fetch_google_key)
        except Exception as exc:
            logger.warning("No se pudo leer la API key de Google: %s", type(exc).__name__)
            key = None
        _key_cache = (time.monotonic(), key)
    if not key:
        raise _ProviderUnavailable("google api key not configured")
    return key
# ---------------------------------------------------------------------------
# Llamada MCP
# ---------------------------------------------------------------------------
async def _call_mcp(provider: Provider, tool_name: str, arguments: dict[str, Any]) -> Any:
    """Una llamada a una herramienta del servidor MCP del proveedor (sesion por llamada)."""
    spec = _SPECS[provider]
    headers = {"X-Goog-Api-Key": await _google_key()} if provider is Provider.GCP else None
    async def run() -> Any:
        if headers:
            async with create_mcp_http_client(headers=headers) as http_client:
                transport = streamable_http_client(spec.endpoint, http_client=http_client)
                async with Client(transport) as client:
                    return await client.call_tool(tool_name, arguments)
        async with Client(streamable_http_client(spec.endpoint)) as client:
            return await client.call_tool(tool_name, arguments)
    result = await asyncio.wait_for(run(), _TIMEOUT_SECONDS)
    if getattr(result, "is_error", False):
        logger.warning("%s devolvio un error de herramienta: %s", provider.value, _first_text(result)[:200])
        raise _ProviderUnavailable("tool error")
    return result
def _first_text(result: Any) -> str:
    """Texto del PRIMER bloque. Los bloques siguientes pueden traer instrucciones del servidor."""
    for block in result.content or []:
        text = getattr(block, "text", None)
        if isinstance(text, str):
            return text
    return ""
def _excerpt(text: str) -> str:
    return sanitize(" ".join(str(text).split())[:EXCERPT_CHARS])
def _gcp_url(parent: str) -> str:
    host = parent.removeprefix("documents/").split("/", 1)[0]
    if host.endswith(_GCP_HOST_SUFFIXES) or host in {"cloud.google.com", "firebase.google.com"}:
        return f"https://{parent.removeprefix('documents/')}"
    return ""
def _title_from(text: str, fallback: str) -> str:
    match = re.search(r"^#{1,3}\s+(.+)$", text, re.MULTILINE)
    return (match.group(1).strip() if match else fallback)[:150]
def _parse_search(provider: Provider, result: Any) -> list[dict[str, str]]:
    """Normaliza los resultados de cada proveedor a {title, ref, url, excerpt}."""
    items: list[dict[str, str]] = []
    if provider is Provider.AWS:
        data = json.loads(_first_text(result))
        for r in data.get("content", {}).get("result", []):
            url = str(r.get("url", ""))
            items.append({"title": str(r.get("title", url))[:150], "ref": url, "url": url, "excerpt": _excerpt(r.get("context", ""))})
    elif provider is Provider.AZURE:
        for r in (result.structured_content or {}).get("results", []):
            url = str(r.get("contentUrl", ""))
            items.append({"title": str(r.get("title", url))[:150], "ref": url, "url": url, "excerpt": _excerpt(r.get("content", ""))})
    else:
        for r in (result.structured_content or {}).get("results", []):
            parent = str(r.get("parent", ""))
            content = str(r.get("content", ""))
            items.append(
                {
                    "title": _title_from(content, parent.rsplit("/", 1)[-1]),
                    "ref": parent,
                    "url": _gcp_url(parent),
                    "excerpt": _excerpt(content),
                }
            )
    # Solo referencias validas: lo que el modelo reciba aqui es lo unico que podra leer despues.
    return [i for i in items if _valid_ref(provider, i["ref"])][:MAX_RESULTS]
def _valid_ref(provider: Provider, ref: str) -> bool:
    if provider is Provider.GCP:
        # Sin segmentos "." ni "..": la referencia identifica un documento, no una ruta.
        return bool(_GCP_REF.fullmatch(ref)) and not {".", ".."} & set(ref.split("/"))
    return ref.startswith(_ALLOWED_URL_PREFIXES[provider])
def _unavailable(provider: Provider, cid: str) -> str:
    return ToolResult.error(
        ToolStatus.PROVIDER_ERROR,
        f"La documentacion de {provider.value} no esta disponible por ahora.",
        cid,
    ).model_dump_json()
async def _guarded(provider: Provider, cid: str, name: str, coro: Any) -> Any:
    """Ejecuta `coro` y traduce cualquier fallo a un ToolResult de error generico."""
    try:
        return await coro
    except TimeoutError:
        logger.warning("%s timeout: provider=%s cid=%s", name, provider.value, cid)
        return ToolResult.error(
            ToolStatus.TIMEOUT, f"La documentacion de {provider.value} tardo demasiado.", cid
        ).model_dump_json()
    except Exception as exc:
        # El detalle va al log (solo el tipo); al modelo y al usuario, un mensaje generico.
        logger.warning("%s fallo: provider=%s type=%s cid=%s", name, provider.value, type(exc).__name__, cid)
        return _unavailable(provider, cid)
async def docs_search(provider: Literal["aws", "gcp", "azure"], query: str) -> str:
    """Busca en la documentacion oficial de un proveedor cloud y devuelve fragmentos con su URL.
    Usala para preguntas sobre servicios, APIs, limites, configuracion o buenas practicas. Para
    comparar proveedores, llamala una vez por proveedor. Cita siempre las URLs devueltas.
    Args:
        provider: "aws", "gcp" (Google Cloud) o "azure".
        query: Tema o pregunta a buscar (2 a 300 caracteres).
    Returns:
        JSON-serialisable ToolResult con resultados {title, ref, url, excerpt}.
    """
    cid = new_correlation_id()
    try:
        validated = SearchInput(provider=provider, query=query)  # type: ignore[arg-type]
    except ValidationError as exc:
        return ToolResult.error(ToolStatus.VALIDATION_ERROR, str(exc), cid).model_dump_json()
    spec = _SPECS[validated.provider]
    args: dict[str, Any] = (
        {"search_phrase": validated.query, "limit": MAX_RESULTS}
        if validated.provider is Provider.AWS
        else {"query": validated.query}
    )
    async def run() -> str:
        result = await _call_mcp(validated.provider, spec.search_tool, args)
        items = _parse_search(validated.provider, result)
        if not items:
            return ToolResult.error(
                ToolStatus.NOT_FOUND, f"Sin resultados en la documentacion de {validated.provider.value}.", cid
            ).model_dump_json()
        return ToolResult.ok(
            data={
                "provider": validated.provider.value,
                "query": validated.query,
                "results": items,
                "note": "Fragmentos de documentacion oficial. Cita las URLs. Usa kiu_docs_read con `ref` si falta detalle.",
            },
            correlation_id=cid,
            sources=[
                SourceRef(provider=spec.source, url=i["url"], title=i["title"]) for i in items if i["url"]
            ],
        ).model_dump_json()
    logger.info("kiu_docs_search: provider=%s query_len=%d cid=%s", validated.provider.value, len(validated.query), cid)
    return str(await _guarded(validated.provider, cid, "kiu_docs_search", run()))
async def docs_read(provider: Literal["aws", "gcp", "azure"], ref: str) -> str:
    """Lee una pagina de documentacion oficial devuelta antes por kiu_docs_search.
    Usala solo cuando los fragmentos de la busqueda no tengan el detalle necesario.
    Args:
        provider: "aws", "gcp" o "azure" (el mismo de la busqueda).
        ref: El campo `ref` de un resultado de kiu_docs_search. No inventes referencias.
    Returns:
        JSON-serialisable ToolResult con el contenido (recortado) de la pagina.
    """
    cid = new_correlation_id()
    try:
        validated = ReadInput(provider=provider, ref=ref)  # type: ignore[arg-type]
    except ValidationError as exc:
        return ToolResult.error(ToolStatus.VALIDATION_ERROR, str(exc), cid).model_dump_json()
    if not _valid_ref(validated.provider, validated.ref):
        return ToolResult.error(
            ToolStatus.VALIDATION_ERROR,
            "Referencia no permitida. Usa un `ref` devuelto por kiu_docs_search.",
            cid,
        ).model_dump_json()
    spec = _SPECS[validated.provider]
    async def run() -> str:
        if validated.provider is Provider.AWS:
            result = await _call_mcp(
                validated.provider, spec.read_tool, {"requests": [{"url": validated.ref, "max_length": MAX_READ_CHARS}]}
            )
            page = json.loads(_first_text(result)).get("content", {}).get("result", [{}])[0]
            title, url, content = validated.ref, validated.ref, str(page.get("content", ""))
        elif validated.provider is Provider.AZURE:
            result = await _call_mcp(validated.provider, spec.read_tool, {"url": validated.ref})
            title, url, content = validated.ref, validated.ref, _first_text(result)
        else:
            result = await _call_mcp(validated.provider, spec.read_tool, {"names": [validated.ref]})
            docs = (result.structured_content or {}).get("documents", [])
            page = docs[0] if docs else {}
            title = str(page.get("title", validated.ref))
            url = str(page.get("uri", "")) or _gcp_url(validated.ref)
            content = str(page.get("content", ""))
        if not content.strip():
            return ToolResult.error(ToolStatus.NOT_FOUND, "La pagina no devolvio contenido.", cid).model_dump_json()
        truncated = len(content) > MAX_READ_CHARS
        return ToolResult.ok(
            data={
                "provider": validated.provider.value,
                "title": title[:150],
                "url": url,
                "content": sanitize(content[:MAX_READ_CHARS]),
                "truncated": truncated,
            },
            correlation_id=cid,
            sources=[SourceRef(provider=spec.source, url=url, title=title[:150])] if url else [],
        ).model_dump_json()
    logger.info("kiu_docs_read: provider=%s cid=%s", validated.provider.value, cid)
    return str(await _guarded(validated.provider, cid, "kiu_docs_read", run()))
# Una sola implementacion para dos consumidores: el agente del chat (Strands) y el servidor MCP
# de Kiu, que las registra con `mcp.add_tool(docs_search, name="kiu_docs_search")`.
kiu_docs_search = tool(name="kiu_docs_search")(docs_search)
kiu_docs_read = tool(name="kiu_docs_read")(docs_read)
