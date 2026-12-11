#!/usr/bin/env python3
"""CDK App entry point para Kiu 2.0.

Toda la infraestructura se define aqui; sin cambios manuales en consola (ADR-007).
Correr: cd infra && cdk synth --all

Stacks:
  KiuObservability  — CloudWatch log group + metric filters
  KiuStorage        — DynamoDB sessions table + S3 artefacts bucket
  KiuAgent          — AgentCore Runtime (agente, microVM por sesion) + Lambda proxy + DLQ + alarmas
  KiuAuth           — Cognito User Pool + HTTP API Gateway con JWT authorizer
  KiuMcp            — Servidor MCP en AgentCore Runtime (JWT de Cognito)
  KiuStream         — API REST + Lambda Node con response streaming (SSE)
  KiuBudget         — Presupuesto mensual de la cuenta con alertas por correo
"""

import aws_cdk as cdk
from stacks.agent_stack import AgentStack
from stacks.auth_stack import AuthStack
from stacks.budget_stack import BudgetStack
from stacks.mcp_stack import McpStack
from stacks.observability_stack import ObservabilityStack
from stacks.storage_stack import StorageStack
from stacks.stream_stack import StreamStack

app = cdk.App()

env = cdk.Environment(
    account=app.node.try_get_context("account"),
    region=app.node.try_get_context("region") or "us-east-1",
)

obs = ObservabilityStack(app, "KiuObservability", env=env)
storage = StorageStack(app, "KiuStorage", env=env)
agent = AgentStack(
    app,
    "KiuAgent",
    log_group=obs.log_group,
    sessions_table=storage.sessions_table,
    env=env,
)
auth = AuthStack(
    app,
    "KiuAuth",
    agent_fn=agent.fn,
    env=env,
)

mcp = McpStack(
    app,
    "KiuMcp",
    user_pool=auth.user_pool,
    user_pool_client=auth.user_pool_client,
    google_docs_secret=agent.google_docs_secret,
    google_docs_key=agent.google_docs_key,
    env=env,
)

stream = StreamStack(
    app,
    "KiuStream",
    user_pool=auth.user_pool,
    sessions_table=storage.sessions_table,
    runtime=agent.runtime,
    env=env,
)
BudgetStack(app, "KiuBudget", env=env)
# Dependencias explicitas de despliegue.
agent.add_stack_dependency(obs)
agent.add_stack_dependency(storage)
auth.add_stack_dependency(agent)
mcp.add_stack_dependency(auth)
stream.add_stack_dependency(auth)
stream.add_stack_dependency(agent)

# Tags globales para cost allocation (COST-1).
# Estos tags aparecen en todos los recursos de todos los stacks.
cdk.Tags.of(app).add("Project", "kiu-2.0")
cdk.Tags.of(app).add("Owner", "hazel-saenz")
cdk.Tags.of(app).add("Environment", app.node.try_get_context("environment") or "dev")
cdk.Tags.of(app).add("ManagedBy", "cdk")

app.synth()
