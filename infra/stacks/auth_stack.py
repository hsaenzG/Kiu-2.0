"""AuthStack — Cognito User Pool y HTTP API Gateway con JWT authorizer.

Coloca un plano de autenticación delante del Lambda del agente (SEC-1).
El user_id se extrae del JWT validado en el handler, no del body del evento.

Decisiones de diseño:
- Cognito User Pool con SRP + MFA opcional por usuario.
- HTTP API (APIGatewayv2) con JWT authorizer nativo: valida el token sin
  invocación Lambda adicional, reduciendo latencia y costo.
- Una sola ruta POST /invoke; el resto retorna 403 por defecto.
- CORS preconfigurado para permitir desarrollo local (origins en env var).
"""

from __future__ import annotations

import aws_cdk as cdk
import aws_cdk.aws_apigatewayv2 as apigwv2
import aws_cdk.aws_cognito as cognito
import aws_cdk.aws_lambda as lambda_
import aws_cdk.aws_logs as logs
from aws_cdk.aws_apigatewayv2_authorizers import HttpUserPoolAuthorizer
from aws_cdk.aws_apigatewayv2_integrations import HttpLambdaIntegration
from constructs import Construct

_DEV_ORIGINS = ["http://localhost:5173", "http://localhost:3000"]


class AuthStack(cdk.Stack):
    """Cognito User Pool + HTTP API Gateway con JWT authorizer para Kiu."""

    def _web_origins(self) -> list[str]:
        """Origenes permitidos por CORS: desarrollo local + sitios de Amplify.

        Los origenes del sitio se leen del contexto CDK `web_origins` (infra/cdk.json).
        """
        extra = self.node.try_get_context("web_origins") or []
        if isinstance(extra, str):
            extra = [o.strip() for o in extra.split(",") if o.strip()]
        return [*_DEV_ORIGINS, *extra]

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        agent_fn: lambda_.Function,
        **kwargs: object,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # -------------------------------------------------------------------
        # Cognito User Pool
        # -------------------------------------------------------------------
        self.user_pool = cognito.UserPool(
            self,
            "KiuUserPool",
            user_pool_name="kiu-users",
            # Permite a usuarios registrarse por sí mismos (fase 1 con email).
            self_sign_up_enabled=True,
            sign_in_aliases=cognito.SignInAliases(email=True, username=False),
            auto_verify=cognito.AutoVerifiedAttrs(email=True),
            standard_attributes=cognito.StandardAttributes(
                email=cognito.StandardAttribute(required=True, mutable=True),
            ),
            password_policy=cognito.PasswordPolicy(
                min_length=12,
                require_lowercase=True,
                require_uppercase=True,
                require_digits=True,
                require_symbols=True,
                temp_password_validity=cdk.Duration.days(7),
            ),
            # MFA opcional por usuario (puede activarlo desde su perfil).
            mfa=cognito.Mfa.OPTIONAL,
            mfa_second_factor=cognito.MfaSecondFactor(sms=False, otp=True),
            account_recovery=cognito.AccountRecovery.EMAIL_ONLY,
            removal_policy=cdk.RemovalPolicy.RETAIN,
            # Tokens con vigencia razonable; refresh token dura 30 días.
            user_verification=cognito.UserVerificationConfig(
                email_subject="Kiu - Verifica tu cuenta",
                email_body=(
                    "Hola, tu código de verificación para Kiu es {####}. "
                    "Caduca en 24 horas."
                ),
                email_style=cognito.VerificationEmailStyle.CODE,
            ),
        )

        # App client — sin secret para SPAs / CLI tools.
        self.user_pool_client = self.user_pool.add_client(
            "KiuWebClient",
            user_pool_client_name="kiu-web",
            auth_flows=cognito.AuthFlow(
                user_srp=True,       # flujo seguro SRP para contraseñas
                user_password=False, # deshabilita flujo de texto plano
            ),
            o_auth=cognito.OAuthSettings(
                flows=cognito.OAuthFlows(
                    authorization_code_grant=True,
                    implicit_code_grant=False,  # deprecated; usar PKCE
                ),
                scopes=[
                    cognito.OAuthScope.OPENID,
                    cognito.OAuthScope.EMAIL,
                    cognito.OAuthScope.PROFILE,
                ],
                # En producción reemplazar con el dominio real.
                callback_urls=["http://localhost:3000/callback"],
                logout_urls=["http://localhost:3000/logout"],
            ),
            access_token_validity=cdk.Duration.hours(1),
            id_token_validity=cdk.Duration.hours(1),
            refresh_token_validity=cdk.Duration.days(30),
            # Evita que el token de acceso se devuelva en la URL (implicit flow off).
            prevent_user_existence_errors=True,
        )

        # -------------------------------------------------------------------
        # HTTP API Gateway v2
        # -------------------------------------------------------------------
        # Access log group dedicado para el API (separado del log del Lambda).
        api_log_group = logs.LogGroup(
            self,
            "ApiAccessLogs",
            log_group_name="/kiu/api-access",
            retention=logs.RetentionDays.THREE_MONTHS,
            removal_policy=cdk.RemovalPolicy.RETAIN,
        )

        # JWT authorizer apunta al User Pool como issuer.
        authorizer = HttpUserPoolAuthorizer(
            "KiuJwtAuthorizer",
            self.user_pool,
            user_pool_clients=[self.user_pool_client],
        )

        # Integración Lambda -> función del agente.
        lambda_integration = HttpLambdaIntegration(
            "AgentIntegration",
            agent_fn,
        )

        self.http_api = apigwv2.HttpApi(
            self,
            "KiuHttpApi",
            api_name="kiu-api",
            description="API HTTP de Kiu con JWT authorizer de Cognito.",
            cors_preflight=apigwv2.CorsPreflightOptions(
                allow_origins=self._web_origins(),
                allow_methods=[apigwv2.CorsHttpMethod.POST, apigwv2.CorsHttpMethod.OPTIONS],
                allow_headers=["Content-Type", "Authorization"],
                max_age=cdk.Duration.hours(1),
            ),
            # Sin scopes requeridos: los access tokens de login SRP traen
            # "aws.cognito.signin.user.admin", no "openid" (solo flujo OAuth).
            # El authorizer sigue validando firma, issuer y audience.
        )

        # Ruta autenticada: POST /invoke
        self.http_api.add_routes(
            path="/invoke",
            methods=[apigwv2.HttpMethod.POST],
            integration=lambda_integration,
            authorizer=authorizer,
        )

        # Stage por defecto con access logging.
        cfn_stage = self.http_api.default_stage and self.http_api.default_stage.node.default_child
        if cfn_stage and isinstance(cfn_stage, apigwv2.CfnStage):
            cfn_stage.access_log_settings = apigwv2.CfnStage.AccessLogSettingsProperty(
                destination_arn=api_log_group.log_group_arn,
                format=(
                    '{"requestId":"$context.requestId",'
                    '"ip":"$context.identity.sourceIp",'
                    '"routeKey":"$context.routeKey",'
                    '"status":"$context.status",'
                    '"protocol":"$context.protocol",'
                    '"responseLength":"$context.responseLength",'
                    '"integrationError":"$context.integrationErrorMessage",'
                    '"authorizer":"$context.authorizer.error"}'
                ),
            )

        # -------------------------------------------------------------------
        # Outputs
        # -------------------------------------------------------------------
        cdk.CfnOutput(self, "UserPoolId", value=self.user_pool.user_pool_id)
        cdk.CfnOutput(
            self,
            "UserPoolClientId",
            value=self.user_pool_client.user_pool_client_id,
        )
        cdk.CfnOutput(
            self,
            "ApiEndpoint",
            value=self.http_api.api_endpoint,
            description="URL base del API. Invocar POST /invoke con Authorization: Bearer <token>",
        )
