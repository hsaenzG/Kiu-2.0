# Kiu 2.0

Plataforma educativa para aprender a construir agentes cloud sobre infraestructura real: serverless, MCP, observabilidad y seguridad desde el primer día.

## Stack

| Capa | Tecnología |
|---|---|
| Lenguaje | Python 3.12 |
| Framework agentic | Strands Agents Harness |
| Inferencia | Amazon Bedrock |
| Hosting | Amazon Bedrock AgentCore Runtime |
| Entrada gobernada | AgentCore Gateway |
| Contrato multicloud | MCP (AWS Docs, Google Cloud, Microsoft Learn) |
| IaC | AWS CDK v2 Python |
| Calidad | ruff · mypy · pytest · Clean Code |

## Inicio rápido

```bash
# 1. Crear entorno virtual
python3 -m venv .venv && source .venv/bin/activate

# 2. Instalar todo (src + infra + dev tools)
make install-dev

# 3. Lint + type check + tests + cdk synth
make ci
```

## Estructura

```
src/kiu/
  agent/          # Strands agent, handler Lambda, system prompt
  mcp_server/     # Servidor MCP con 5 herramientas
  domain/
    models/       # Session, ToolResult, SourceRef
    policies/     # tool_policy, quota_policy

infra/
  app.py          # CDK App entry point
  stacks/         # ObservabilityStack, StorageStack, AgentStack

tests/
  unit/           # domain + mcp_server tools
  contract/       # schema contract tests para cada herramienta
```

## Herramientas MCP disponibles

| Herramienta | Descripción |
|---|---|
| `kiu_search_knowledge` | Busca fragmentos en la base de conocimiento aprobada |
| `kiu_get_architecture` | Devuelve la arquitectura documentada de un proyecto |
| `kiu_explain_service` | Compara un servicio cloud entre AWS, GCP y Azure |
| `kiu_validate_plan` | Revisa un plan de infra contra reglas de seguridad y costo |
| `kiu_list_sources` | Lista los proveedores registrados con versión y fecha |

## Despliegue CDK

```bash
cd infra
cdk bootstrap aws://ACCOUNT/REGION
cdk deploy --all --context account=ACCOUNT --context region=REGION
```

## Variables de entorno requeridas

| Variable | Descripción |
|---|---|
| `KIU_MODEL_ID` | Bedrock model ID (default: `amazon.nova-lite-v1:0`) |
| `KIU_SESSIONS_TABLE` | Nombre de la tabla DynamoDB (inyectado por CDK) |
| `KIU_ARTEFACTS_BUCKET` | Nombre del bucket S3 (inyectado por CDK) |

Nunca pongas secretos en código ni en variables de entorno en texto plano en producción. Usa AWS Secrets Manager.

## Decisiones arquitecturales

Ver `docs/` o el vault de Obsidian: `Projects/Kiu-2.0/Decisions.md`.

## Roadmap

- **Fase 1 (actual):** agente único, 5 herramientas MCP, CDK, CI.
- **Fase 2:** plan Pro, cuotas, modelos de última generación, billing en CDK.
- **Fase 3:** conectores MCP live para AWS Docs, GCP, Microsoft Learn.
- **Fase 4:** Gateway multicloud, auth inbound/outbound, deny-by-default.
