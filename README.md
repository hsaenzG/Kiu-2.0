# Kiu 2.0

Plataforma educativa multi-cloud para aprender a construir agentes sobre infraestructura real. Kiu responde preguntas de desarrollo de aplicaciones y nube (AWS, Google Cloud, Azure), revisa planes de infraestructura y expone sus herramientas como servidor MCP.

Sitio: https://kiu-ai.com

## Arquitectura

```
Navegador (React/Vite, Amplify Gen 3)
   │  SSE con fetch + ID token de Cognito
   ▼
API Gateway REST (autorizador Cognito, response streaming)      KiuStream
   ▼
Lambda kiu-chat-stream (Node 22, ARM64)  ── cuota por usuario ──▶ DynamoDB
   ▼
AgentCore Runtime "kiu_agent" (un microVM aislado por sesión)    KiuAgent
   ▼
Strands Agent + Amazon Ergo (Bedrock) + herramientas Kiu

Clientes MCP (Kiro, etc.) ── access token ──▶ AgentCore Runtime "kiu_mcp"   KiuMcp
```

| Capa | Tecnología |
|---|---|
| Agente | Python 3.12, Strands Agents |
| Modelo | Amazon Ergo (`us.amazon.ergo-1.0`) en Bedrock |
| Hosting del agente y del MCP | Amazon Bedrock AgentCore Runtime |
| Streaming | API Gateway REST + Lambda Node.js (SSE) |
| Autenticación | Amazon Cognito (SRP), JWT |
| Cuotas | DynamoDB (`ADD` atómico, plan free de 50 consultas) |
| Búsqueda web | Nova Web Grounding (solo en el chat, no en el MCP) |
| Frontend | React 19 + Vite, Amplify Gen 3 |
| IaC | AWS CDK v2 (Python) |
| Calidad | ruff, mypy, pytest, vitest, node:test |

## Stacks de CDK

| Stack | Contenido |
|---|---|
| `KiuObservability` | Log group y metric filters |
| `KiuStorage` | Tabla `kiu-sessions` y bucket de artefactos |
| `KiuAgent` | Runtime del agente, Lambda proxy (legado), DLQ, alarmas, SNS |
| `KiuAuth` | Cognito (pool y client) y HTTP API (legado) |
| `KiuMcp` | Servidor MCP en AgentCore con JWT de Cognito |
| `KiuStream` | API REST con streaming y Lambda `kiu-chat-stream` |

El HTTP API con la Lambda Python (`POST /invoke`) no soporta streaming. Sigue desplegado como legado y se puede retirar.

## Contrato de streaming (SSE)

`POST /chat` con `Authorization: <ID token>` y cuerpo `{"message": "...", "session_id": "<opcional>"}`.

| Evento | Significado |
|---|---|
| `{"type":"meta","session_id"}` | Id de la conversación |
| `{"type":"delta","text"}` | Fragmento de texto |
| `{"type":"tool","name"}` | El agente usa una herramienta |
| `{"type":"done"}` | Fin correcto |
| `{"type":"error"}` | Fallo genérico (la consulta se reembolsa) |

Errores sin stream: 400 (entrada inválida), 401, 429 (cuota agotada), 502/503.

## Alcance del agente

El prompt restringe a Kiu a desarrollo de aplicaciones e infraestructura en la nube. Rechaza temas ajenos, juegos de rol y pedidos de revelar sus instrucciones. Los casos están en `tests/evals/`.

## Inicio rápido

```bash
python3 -m venv .venv && source .venv/bin/activate
make install-dev
make ci            # lint + tipos + tests + cdk synth
```

Evaluaciones en vivo del prompt (usan Bedrock real, tienen costo):

```bash
KIU_RUN_LIVE_EVALS=1 pytest tests/evals -v --no-cov
```

## Estructura

```
src/kiu/
  agent/          # Agente Strands, prompt, entrypoint del Runtime (SSE), proxy legado
  mcp_server/     # Servidor MCP y herramientas
  domain/         # Modelos y políticas (cuota, herramientas)
runtime/          # main.py (agente) y mcp_main.py (MCP) para AgentCore
services/chat-stream/   # Lambda Node 22 con response streaming
infra/            # CDK: app.py y stacks/
web/              # Sitio React/Vite (Amplify Gen 3)
tests/            # unit, contract y evals
```

## Herramientas

| Herramienta | Descripción | Chat | MCP |
|---|---|---|---|
| `kiu_search_knowledge` | Busca en la base de conocimiento aprobada | sí | sí |
| `kiu_get_architecture` | Arquitectura documentada de un proyecto | sí | sí |
| `kiu_explain_service` | Compara un servicio entre AWS, GCP y Azure | sí | sí |
| `kiu_validate_plan` | Revisa un plan de infra contra reglas de seguridad y costo | sí | sí |
| `kiu_list_sources` | Proveedores registrados con versión y fecha | sí | sí |
| `kiu_web_search` | Búsqueda web con Nova Web Grounding | sí | no |
| `kiu_docs_search` | Busca en la documentación oficial de AWS, Google Cloud o Azure | sí | sí |
| `kiu_docs_read` | Lee una página de documentación devuelta por la búsqueda | sí | sí |

## Documentación oficial por proveedor (MCP)

El agente del chat consulta los servidores MCP de documentación de cada nube. Son de solo lectura y no dan acceso a recursos de ninguna cuenta. Kiu no expone los servidores completos al modelo: los envuelve en dos herramientas con proveedor y URLs permitidos, tamaño acotado y salida saneada (ADR-021).

| Proveedor | Servidor MCP | Autenticación |
|---|---|---|
| AWS | `https://knowledge-mcp.global.api.aws` | ninguna |
| Azure | `https://learn.microsoft.com/api/mcp` (Microsoft Learn) | ninguna |
| Google Cloud | `https://developerknowledge.googleapis.com/mcp` | API key en Secrets Manager |

Las dos herramientas están también en el servidor MCP de Kiu. `kiu_web_search` no, porque tiene costo por uso y el MCP no tiene cuota por usuario.

Para activar Google Cloud: habilita la Developer Knowledge API en un proyecto de Google Cloud, crea una API key restringida a esa API y guárdala (sin dejarla en el historial del shell):

```bash
aws secretsmanager put-secret-value \
  --secret-id kiu/google-developer-knowledge-api-key \
  --secret-string file://google-key.json   # {"api_key": "..."}
```

El agente relee la key cada 5 minutos, así que no hace falta redesplegar. Sin key, Kiu responde con AWS y Azure y avisa que no pudo verificar Google Cloud.

## Conectar un cliente MCP

Con sesión iniciada en el chat, el botón **Conectar por MCP** copia la URL del servidor, la configuración y tu token de acceso (dura 1 hora y no se muestra en pantalla). Pon el token en la variable `KIU_TOKEN` y usa la configuración `mcp.json` copiada.

## Despliegue

```bash
make build-runtime build-proxy build-stream
cd infra
export BUILD_RUNTIME_PKG=$(pwd)/../build/runtime_package BUILD_PROXY_PKG=$(pwd)/../build/proxy_package
cdk deploy <Stack> --exclusively --context account=ACCOUNT --context region=REGION
```

Los stacks se referencian entre sí: despliega en orden `KiuObservability`, `KiuStorage`, `KiuAgent`, `KiuAuth`, `KiuMcp`, `KiuStream`. Los orígenes CORS salen del contexto `web_origins` de `infra/cdk.json`.

Sitio web (desde `web/`, con las variables `VITE_API_URL`, `VITE_USER_POOL_ID`, `VITE_USER_POOL_CLIENT_ID`, `VITE_MCP_URL`):

```bash
npm test && npm run build
aws amplifygen3 deploy -e production
```

`VITE_API_URL` apunta al stage del API REST (`https://<id>.execute-api.<region>.amazonaws.com/v1`).

## Variables de entorno del backend

| Variable | Descripción |
|---|---|
| `KIU_MODEL_ID` | Modelo del agente (default `us.amazon.ergo-1.0`) |
| `KIU_WEB_SEARCH_MODEL_ID` | Modelo para la búsqueda web (Nova 2 Lite, perfil US) |
| `KIU_GOOGLE_DOCS_SECRET_ARN` | Secreto con la API key de Google Developer Knowledge (inyectado por CDK) |
| `KIU_SESSIONS_TABLE` | Tabla DynamoDB (inyectada por CDK) |
| `KIU_AGENT_RUNTIME_ARN` | ARN del Runtime del agente (inyectado por CDK) |
| `KIU_FREE_QUERY_LIMIT` | Límite del plan free (sale del modelo de dominio) |
| `KIU_ALLOWED_ORIGINS` | Orígenes CORS de la Lambda de streaming |

Nunca pongas secretos en código ni en variables de entorno en texto plano. Usa AWS Secrets Manager.

## Decisiones arquitecturales

Ver el vault de Obsidian: `Projects/Kiu-2.0/Decisions.md` (ADR-001 a ADR-020).

## Roadmap

- **Hecho:** agente en AgentCore Runtime, auth con Cognito, MCP remoto, sitio con streaming, Ergo, búsqueda web, alcance restringido, documentación oficial de AWS, Google Cloud y Azure vía MCP (ADR-021).
- **Siguiente:** búsqueda de recursos en vivo (solo lectura), plan Pro y billing, Gateway multicloud con auth inbound/outbound.
