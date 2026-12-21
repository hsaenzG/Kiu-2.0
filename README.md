# Kiu 2.0

Plataforma educativa multi-cloud para aprender a construir agentes sobre infraestructura real. Kiu explica servicios de AWS, Google Cloud y Azure, los compara con documentación oficial, revisa planes de infraestructura y expone sus herramientas como servidor MCP.

Sitio: https://kiu-ai.com

## Qué puedes hacer con Kiu

- **Chat web** con login, sesiones aisladas y respuestas en streaming. Renderiza Markdown: tablas, listas, citas y bloques de código con resaltado y botón de copiar.
- **Documentación oficial en vivo** de AWS, Google Cloud y Azure, con enlaces a la fuente.
- **Búsqueda web** con citas para temas recientes (solo en el chat).
- **Revisión de planes de infraestructura**: detecta credenciales en texto plano, acceso público, `0.0.0.0/0` y permisos de administrador.
- **Servidor MCP remoto** con 7 herramientas de solo lectura. Con la sesión iniciada, el botón **Conectar por MCP** copia la URL, la configuración y tu token.
- **Alcance acotado**: Kiu responde solo sobre desarrollo de aplicaciones e infraestructura en la nube.

## Arquitectura

![Arquitectura de Kiu 2.0](docs/architecture.svg)

1. **Chat:** el navegador inicia sesión con Cognito y envía `POST /chat` con el ID token. API Gateway REST valida el token y transmite la respuesta (SSE) desde la Lambda `kiu-chat-stream`, que reserva la cuota en DynamoDB e invoca el Runtime del agente.
2. **Agente:** un Runtime de AgentCore por sesión (un microVM aislado). Strands Agents con Amazon Ergo usa el catálogo de Kiu, la documentación oficial de cada proveedor por MCP y la búsqueda web.
3. **MCP:** los clientes MCP llaman a otro Runtime (`kiu_mcp`) con el access token de Cognito. AgentCore valida el JWT.
4. **Secretos:** la API key de Google Developer Knowledge vive en Secrets Manager, cifrada con una CMK propia.

| Capa | Tecnología |
|---|---|
| Agente | Python 3.12, Strands Agents |
| Modelo | Amazon Ergo (`us.amazon.ergo-1.0`) en Bedrock |
| Hosting del agente y del MCP | Amazon Bedrock AgentCore Runtime |
| Streaming | API Gateway REST + Lambda Node.js 22 (SSE) |
| Autenticación | Amazon Cognito (SRP), JWT |
| Cuotas | DynamoDB (`ADD` atómico, plan free de 50 consultas) |
| Búsqueda web | Nova Web Grounding (solo en el chat) |
| Documentación | AWS Knowledge MCP, Microsoft Learn MCP, Google Developer Knowledge MCP |
| Frontend | React 19 + Vite, Amplify Gen 3 |
| IaC | AWS CDK v2 (Python) |
| Calidad | ruff, mypy, pytest, vitest, `node --test` |

## Stacks de CDK

| Stack | Contenido |
|---|---|
| `KiuObservability` | Log group y metric filters |
| `KiuStorage` | Tabla `kiu-sessions` y bucket de artefactos |
| `KiuAgent` | Runtime del agente, Lambda proxy (legado), DLQ, alarmas, tópico SNS con correo, secreto de Google y su CMK |
| `KiuAuth` | Cognito (pool y client) y HTTP API (legado) |
| `KiuMcp` | Servidor MCP en AgentCore con JWT de Cognito |
| `KiuStream` | API REST con streaming y Lambda `kiu-chat-stream` |
| `KiuBudget` | Presupuesto mensual de la cuenta con avisos por correo |

El HTTP API con la Lambda Python (`POST /invoke`) no soporta streaming. Sigue desplegado como legado y se puede retirar.

## Herramientas

| Herramienta | Descripción | Chat | MCP |
|---|---|---|---|
| `kiu_search_knowledge` | Busca en el catálogo aprobado de Kiu | sí | sí |
| `kiu_get_architecture` | Arquitectura documentada de un proyecto | sí | sí |
| `kiu_explain_service` | Compara un servicio entre AWS, GCP y Azure (catálogo) | sí | sí |
| `kiu_validate_plan` | Revisa un plan de infra contra reglas de seguridad y costo | sí | sí |
| `kiu_list_sources` | Proveedores registrados con versión y fecha | sí | sí |
| `kiu_docs_search` | Busca en la documentación oficial de AWS, Google Cloud o Azure | sí | sí |
| `kiu_docs_read` | Lee una página de documentación devuelta por la búsqueda | sí | sí |
| `kiu_web_search` | Búsqueda web con Nova Web Grounding | sí | no |

El catálogo estático es pequeño a propósito (4 servicios de AWS y 6 fragmentos). Para cualquier servicio fuera de él, Kiu usa `kiu_docs_search`. `kiu_web_search` no está en el MCP porque cuesta por uso y el MCP no tiene cuota por usuario.

## Documentación oficial por proveedor

Kiu no conecta los servidores MCP completos al modelo. Los envuelve en dos herramientas con proveedor y URLs permitidos, tamaño acotado y salida saneada (ADR-021). Son de solo lectura y no dan acceso a recursos de ninguna cuenta.

| Proveedor | Servidor MCP | Autenticación |
|---|---|---|
| AWS | `https://knowledge-mcp.global.api.aws` | ninguna |
| Azure | `https://learn.microsoft.com/api/mcp` (Microsoft Learn) | ninguna |
| Google Cloud | `https://developerknowledge.googleapis.com/mcp` | API key en Secrets Manager |

Para cargar o cambiar la API key de Google (una clave de API restringida a la Developer Knowledge API, no una cuenta de servicio):

```bash
echo '{"api_key": "AIza..."}' > google-key.json
aws secretsmanager put-secret-value \
  --secret-id kiu/google-developer-knowledge-api-key \
  --secret-string file://google-key.json
rm google-key.json
```

El agente la relee cada 5 minutos, sin redesplegar. Sin key, Kiu responde con AWS y Azure y avisa que no pudo verificar Google Cloud.

## Contrato de streaming (SSE)

`POST /chat` con `Authorization: <ID token>` y cuerpo `{"message": "...", "session_id": "<opcional>"}`.

| Evento | Significado |
|---|---|
| `{"type":"meta","session_id"}` | Id de la conversación |
| `{"type":"delta","text"}` | Fragmento de texto |
| `{"type":"tool","name"}` | El agente usa una herramienta |
| `{"type":"done"}` | Fin correcto |
| `{"type":"error"}` | Fallo genérico (la consulta se reembolsa) |

Errores sin stream: 400 (entrada inválida), 401, 429 (cuota agotada), 502 y 503.

## Alcance y seguridad

- **Alcance:** el prompt limita a Kiu al desarrollo de aplicaciones y la infraestructura en la nube. Rechaza temas ajenos, juegos de rol y pedidos de revelar sus instrucciones. Los casos están en `tests/evals/`.
- **Aislamiento:** un microVM por conversación. El `runtimeSessionId` se deriva en el servidor a partir del `sub` del JWT.
- **Contenido no confiable:** la documentación y la web se tratan como datos. El chat no ejecuta HTML, bloquea imágenes de Markdown y solo enlaza `http(s)` y `mailto`.
- **Mínimo privilegio:** cada rol tiene permisos acotados a sus recursos. El rol del Runtime solo invoca Ergo y lee un secreto.
- **Secretos:** nunca en código ni en variables de entorno en texto plano.

## Operación y costos

- **Alarmas:** errores, throttles, duración y DLQ de la Lambda llegan por SNS al correo configurado en `alarm_email` (hay que confirmar la suscripción una vez).
- **Presupuesto:** `kiu-monthly-cost`, 50 USD al mes en toda la cuenta, con avisos al 50 %, 80 % y 100 % del gasto real y al 100 % del pronóstico (`budget_usd` en `infra/cdk.json`).

## Inicio rápido

```bash
python3 -m venv .venv && source .venv/bin/activate
make install-dev
make ci            # lint + tipos + tests + cdk synth
```

| Qué | Comando |
|---|---|
| Tests de Python (unit y contrato) | `pytest tests/unit tests/contract` |
| Evaluaciones en vivo del prompt (usan Bedrock real, tienen costo) | `KIU_RUN_LIVE_EVALS=1 pytest tests/evals -v --no-cov` |
| Lambda de streaming | `cd services/chat-stream && npm test` |
| Frontend | `cd web && npm test` |

El CI de GitHub Actions ejecuta ruff, mypy, los tests de Python y `cdk synth` (construye antes los paquetes del Runtime, del proxy y de la Lambda de streaming).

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
docs/             # architecture.svg
tests/            # unit, contract y evals
```

## Conectar un cliente MCP

Con sesión iniciada en el chat, el botón **Conectar por MCP** tiene dos caminos (el token dura 1 hora y nunca se muestra en pantalla):

1. **Copiar configuración con mi token** (recomendado): pega el resultado en tu `mcp.json` (Kiro: `.kiro/settings/mcp.json`) y reinicia el servidor MCP en el editor.
2. **Copiar configuración con variable**: define `KIU_TOKEN` en el entorno donde se abre el editor.

```json
{
  "mcpServers": {
    "kiu": {
      "url": "<URL del servidor MCP>",
      "headers": { "Authorization": "Bearer ${KIU_TOKEN}" }
    }
  }
}
```

### Solución de problemas

| Síntoma | Causa | Solución |
|---|---|---|
| `Incompatible auth server: does not support dynamic client registration` | El cliente no envió el header `Authorization`. AgentCore responde 401 con `WWW-Authenticate: ... resource_metadata`, y el cliente intenta OAuth, que Cognito no soporta. Pasa sobre todo cuando `${KIU_TOKEN}` no existe en el entorno del editor (las apps de escritorio no heredan las variables de la terminal). | Usa la configuración con el token incluido, o abre el editor desde una terminal donde `KIU_TOKEN` esté definido. |
| 403 `Failed to parse token` | El header existe pero el token es inválido o quedó con el texto literal `${KIU_TOKEN}`. | Copia un token nuevo. |
| 401 o 403 después de un rato | El token venció (1 hora). | Copia uno nuevo y reinicia el servidor MCP. |
| `404` con «No endpoint or agent found with qualifier 'DEFAULT'» | La URL no corresponde a un runtime: ARN con el id o la cuenta equivocados, o copiado a mano con errores. El mensaje es el mismo con o sin `?qualifier=`. | Copia la URL con el botón **Copiar URL** del chat (no la escribas a mano). Compruébala con la prueba rápida de abajo. |
| `405` «SSE error: Non-200 status code (405)» | El servidor MCP es de solo `POST` (Streamable HTTP sin estado) y rechaza cualquier `GET` con 405, antes de autenticar. El cliente cayó al transporte SSE, lo que puede ocultar el error real de la petición `POST` anterior (por ejemplo un token vacío o vencido, que da 403). | Verifica URL y token con la prueba rápida. Si da 200, el servidor está bien y el problema está en la configuración del cliente (usa la configuración con el token incluido). |

### Prueba rápida de conexión

Separa los problemas de URL, token y cliente sin depender del editor. Define `KIU_MCP_URL` (botón **Copiar URL**) y `KIU_TOKEN` (botón **Copiar solo el token**) y ejecuta:

```bash
curl -s -o /dev/null -w "%{http_code}\n" -X POST "$KIU_MCP_URL" \
  -H "Authorization: Bearer $KIU_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"curl","version":"1"}}}'
```

| Código | Significa |
|---|---|
| `200` | URL y token correctos. Si tu editor falla, el problema está en su configuración. |
| `401` | No se envió el header `Authorization` (el cliente intentará OAuth). |
| `403` | Token vacío, inválido o vencido. |
| `404` | La URL no corresponde a un runtime (ARN o qualifier incorrectos). |
| `405` | Se usó `GET`. El servidor solo acepta `POST`: es lo esperado. |

El inicio de sesión automático (OAuth) desde clientes MCP está en el roadmap: Cognito no admite el registro dinámico de clientes que esos clientes esperan.

## Despliegue

```bash
make build-runtime build-proxy build-stream
cd infra
export BUILD_RUNTIME_PKG=$(pwd)/../build/runtime_package BUILD_PROXY_PKG=$(pwd)/../build/proxy_package
cdk deploy <Stack> --exclusively --context account=ACCOUNT --context region=REGION
```

Los stacks se referencian entre sí: despliega en orden `KiuObservability`, `KiuStorage`, `KiuAgent`, `KiuAuth`, `KiuMcp`, `KiuStream`, `KiuBudget`. Los orígenes CORS, el correo de alarmas y el presupuesto salen del contexto de `infra/cdk.json` (`web_origins`, `alarm_email`, `budget_usd`).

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

## Decisiones arquitecturales

Ver el vault de Obsidian: `Projects/Kiu-2.0/Decisions.md` (ADR-001 a ADR-021).

## Roadmap

- **Hecho:** agente en AgentCore Runtime, auth con Cognito, MCP remoto, sitio con streaming y Markdown, Ergo, búsqueda web, alcance restringido, documentación oficial de AWS, Google Cloud y Azure vía MCP, alarmas por correo y presupuesto.
- **Siguiente:** búsqueda de recursos en vivo (solo lectura), límites por usuario también en el MCP, plan Pro y billing.
- **Después:** OAuth para clientes MCP (sin copiar el token), Gateway multicloud con auth inbound/outbound y aprobación humana antes de cualquier acción que modifique recursos.
