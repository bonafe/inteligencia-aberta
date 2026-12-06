"""Registra, lista e remove aplicativos (clientes) que entram pelo provedor OIDC da instância (ADR 029).

    manage.py oidc_cliente criar --usuario ana --nome "PlantaTerra" \\
        --redirect https://app.exemplo/callback.html --origem https://app.exemplo
    manage.py oidc_cliente listar
    manage.py oidc_cliente remover --id <client_id>

O cliente é **público** (SPA, sem segredo): código de autorização com PKCE S256, escopos
`openid profile email`, sem refresh token e sem pular a tela de consentimento. Só quem administra a
instância roda isto; não há registro aberto.
"""

from allauth.idp.oidc.models import Client
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.identidades import auditar


def _https_ou_local(url: str) -> bool:
    return url.startswith("https://") or url.startswith(("http://localhost", "http://127.0.0.1"))


class Command(BaseCommand):
    help = "Aplicativos que entram pelo provedor OIDC: criar, listar, remover."

    def add_arguments(self, parser):
        parser.add_argument("acao", choices=["criar", "listar", "remover"])
        parser.add_argument("--usuario")
        parser.add_argument("--nome")
        parser.add_argument("--id")
        parser.add_argument("--redirect", action="append", default=[], help="URL de retorno (repita para várias)")
        parser.add_argument("--origem", action="append", default=[], help="origem do app para CORS (repita)")

    def handle(self, *args, **o):
        if o["acao"] == "listar":
            for c in Client.objects.order_by("created_at"):
                self.stdout.write(f"{c.id}  {c.name}  {','.join(c.get_redirect_uris())}")
            return
        if o["acao"] == "remover":
            cliente = Client.objects.filter(pk=o["id"]).first() if o["id"] else None
            if cliente is None:
                raise CommandError("informe --id de um cliente existente")
            if cliente.owner:
                auditar(cliente.owner, "cliente_oidc_removido", cliente=cliente.name)
            cliente.delete()
            self.stdout.write("removido")
            return
        user = get_user_model().objects.filter(username=o["usuario"]).first()
        if user is None or not (user.is_superuser or user.is_staff):
            raise CommandError("informe --usuario de quem administra a instância")
        if not o["nome"] or not o["redirect"]:
            raise CommandError("informe --nome e ao menos um --redirect")
        for url in o["redirect"]:
            if not _https_ou_local(url):
                raise CommandError(f"{url}: use https (http só em localhost)")
        for url in o["origem"]:
            # O oauthlib só devolve CORS a origem HTTPS: um app em http://localhost não consegue
            # ler a resposta do token. Melhor recusar aqui do que registrar algo que não funciona.
            if not url.startswith("https://"):
                raise CommandError(f"{url}: a origem de CORS precisa ser https (o provedor não libera CORS a http, nem em localhost)")
        cliente = Client(
            name=o["nome"], owner=user, type=Client.Type.PUBLIC,
            scopes="openid\nprofile\nemail", default_scopes="openid",
            grant_types=Client.GrantType.AUTHORIZATION_CODE, skip_consent=False,
        )
        cliente.set_redirect_uris(o["redirect"])
        cliente.cors_origins = "\n".join(o["origem"])
        cliente.save()
        auditar(user, "cliente_oidc_criado", cliente=cliente.name)
        self.stdout.write(cliente.id)
