"""BudgetStack: presupuesto mensual de la cuenta con alertas por correo.
El gasto variable de Kiu viene de Bedrock (modelo, busqueda web, AgentCore), Lambda, API
Gateway y DynamoDB. Con 50 consultas gratis por usuario el gasto esta acotado por usuario, pero
no en total: este presupuesto avisa antes de que se dispare.
Es un presupuesto de TODA la cuenta (no filtra por tag): los tags de asignacion de costos
requieren activarse en Billing y tardan en aparecer.
"""
from __future__ import annotations

import aws_cdk as cdk
import aws_cdk.aws_budgets as budgets
from constructs import Construct

# (tipo, porcentaje del limite). Un aviso adelantado por pronostico da margen para reaccionar.
_ALERTS = (
    ("ACTUAL", 50),
    ("ACTUAL", 80),
    ("ACTUAL", 100),
    ("FORECASTED", 100),
)
class BudgetStack(cdk.Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs: object) -> None:
        super().__init__(scope, construct_id, **kwargs)
        email = self.node.try_get_context("alarm_email")
        limit = float(self.node.try_get_context("budget_usd") or 50)
        if not email:
            raise ValueError("Falta el contexto `alarm_email` en infra/cdk.json.")
        budgets.CfnBudget(
            self,
            "MonthlyCostBudget",
            budget=budgets.CfnBudget.BudgetDataProperty(
                budget_name="kiu-monthly-cost",
                budget_type="COST",
                time_unit="MONTHLY",
                budget_limit=budgets.CfnBudget.SpendProperty(amount=limit, unit="USD"),
            ),
            notifications_with_subscribers=[
                budgets.CfnBudget.NotificationWithSubscribersProperty(
                    notification=budgets.CfnBudget.NotificationProperty(
                        notification_type=kind,
                        comparison_operator="GREATER_THAN",
                        threshold=pct,
                        threshold_type="PERCENTAGE",
                    ),
                    subscribers=[
                        budgets.CfnBudget.SubscriberProperty(subscription_type="EMAIL", address=email)
                    ],
                )
                for kind, pct in _ALERTS
            ],
        )
