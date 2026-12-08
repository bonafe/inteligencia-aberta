from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.accounts.serializers import TenantTokenObtainPairSerializer
from apps.cluster.gateway import ChatCompletionsView
from apps.extensoes import registro as extensoes
from apps.extensoes.entrada import EntradaView
from config.health import health

urlpatterns = [
    path("health", health, name="health"),
    path("admin/", admin.site.urls),
    # Gateway compatível com OpenAI pro Ollama do cluster (apps.cluster.gateway)
    # — na raiz porque é o path que clientes OpenAI-compatíveis esperam ao
    # configurar base_url=".../v1". Autenticado por Bearer (LLM_GATEWAY_TOKEN),
    # não por sessão — ver EXEMPT_PREFIXES em apps/accounts/middleware.py.
    path("v1/chat/completions", ChatCompletionsView.as_view(), name="llm_gateway_chat_completions"),
    # Emissão de JWT para clientes externos (extensão Chrome). O access token
    # carrega tenant_id/username nas claims (ver TenantTokenObtainPairSerializer).
    path(
        "api/v1/token/",
        TokenObtainPairView.as_view(serializer_class=TenantTokenObtainPairSerializer),
        name="token_obtain_pair",
    ),
    path("api/v1/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    # Documentação da API (drf-spectacular) — pública por design, ver SPECTACULAR_SETTINGS.
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    # Identidades (ADR 028): entrar por código, provedores externos, passkey, e-mails verificados.
    # As telas de entrada e cadastro do allauth ficam atrás das do portal, para as regras de
    # primeiro usuário e de REGISTRO_ABERTO valerem num lugar só.
    path("contas/login/", RedirectView.as_view(pattern_name="login", query_string=True)),
    path("contas/signup/", RedirectView.as_view(pattern_name="registro", query_string=True)),
    path("contas/", include("allauth.urls")),
    path("", include("apps.accounts.urls")),
    path("artifacts/", include("apps.artifacts.urls")),
    path("eventos/", include("apps.events.urls")),
    path("cluster/", include("apps.cluster.urls")),
    path("federacao/", include("apps.federacao.urls")),
    path("agora/", include("apps.agora.urls")),
    # Entrada de dispositivos (ADR 025): Bearer de TokenDispositivo, sem sessão.
    path("entrada/<str:chave>/", EntradaView.as_view(), name="entrada"),
    # Extensões de domínio (ADR 022), montadas pelo prefixo que cada uma declara.
    *extensoes.urlpatterns(),
]

# Provedor OpenID Connect da instância (ADR 029): só existe com OIDC_CHAVE_PRIVADA no `.env`.
# `/.well-known/openid-configuration`, `/.well-known/jwks.json` e `/identity/o/...`.
if "allauth.idp.oidc" in settings.INSTALLED_APPS:
    from apps.accounts import conexoes

    urlpatterns += [
        path("identity/o/api/token", conexoes.token),   # antes do allauth: registra a conexão (ADR 031)
        path("", include("allauth.idp.urls")),
    ]
