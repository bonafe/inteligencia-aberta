"""Settings da suíte do núcleo: os de desenvolvimento mais uma extensão de teste (ADR 024).

O núcleo não traz domínio nenhum; para testar o contrato de extensões (piso, vocabulário, regras de
replicação, arquitetura) a suíte liga `tests.extensao_teste`, que só existe aqui.
"""
from .development import *  # noqa: F401,F403
from .development import INSTALLED_APPS

INSTALLED_APPS = [*INSTALLED_APPS, "tests.extensao_teste.apps.ExtensaoTesteConfig"]

# Identidades (ADR 028): liga um provedor de mentira para a suíte exercitar o cadastro social
# sem rede. Em produção, só as credenciais do `.env` ligam um provedor (config/identidades.py).
from config.identidades import apps_dos_provedores, provedores_configurados  # noqa: E402

SOCIALACCOUNT_PROVIDERS = provedores_configurados({"GOOGLE_CLIENT_ID": "id-de-teste", "GOOGLE_SECRET": "segredo-de-teste"})
INSTALLED_APPS = [*INSTALLED_APPS, *[a for a in apps_dos_provedores(SOCIALACCOUNT_PROVIDERS) if a not in INSTALLED_APPS]]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Provedor OIDC (ADR 029): chave efêmera só para a suíte; em produção vem do `.env`.
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402

IDP_OIDC_PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048).private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
).decode()
if "allauth.idp.oidc" not in INSTALLED_APPS:
    INSTALLED_APPS = [*INSTALLED_APPS, "allauth.idp.oidc"]
