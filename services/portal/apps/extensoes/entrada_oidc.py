"""A porta `/entrada/<chave>/` também aceita o token OIDC de uma pessoa (ADR 030).

O `TokenDispositivo` (ADR 025) é para aparelho sem navegador. Um app (SPA) em que a pessoa entrou pelo
provedor OIDC da instância (ADR 029) envia com o **token dela**, desde que ela tenha concedido o escopo
`entrada:<chave>` na tela de consentimento. A extensão continua recebendo `receber(remetente, corpo)` e
não vê credencial: `Remetente` tem o mesmo formato do token de dispositivo para quem a usa.

Cada envio vale para **uma organização** da pessoa: a indicada em `X-Organizacao` (slug), ou a mais
antiga dela (a individual). Papel `guest` não envia, como no token de dispositivo.
"""

from dataclasses import dataclass

from allauth.idp.oidc.internal.oauthlib.server import get_server
from allauth.idp.oidc.internal.oauthlib.utils import extract_params, get_validator_context
from allauth.idp.oidc.internal.clientkit import is_origin_allowed
from allauth.idp.oidc.models import Client

from apps.accounts.models import Membership, Organization
from apps.accounts.permissoes import papel_do_usuario

PREFIXO_ESCOPO = "entrada:"
PREFIXO_LEITURA = "ler:"


def escopo_da_entrada(chave: str) -> str:
    return f"{PREFIXO_ESCOPO}{chave}"


def escopo_de_leitura(chave: str) -> str:
    return f"{PREFIXO_LEITURA}{chave}"


@dataclass(frozen=True)
class Remetente:
    """O que `receber` lê de quem enviou: o mesmo que de um `TokenDispositivo` (user, organization, nome)."""

    user: object
    organization: Organization
    nome: str
    escopo: str

    @property
    def user_id(self):
        return self.user.pk

    @property
    def organization_id(self):
        return self.organization.pk


def _organizacao(user, slug: str | None) -> Organization | None:
    if slug:
        org = Organization.objects.filter(slug=slug).first()
        return org if org and papel_do_usuario(user, org) not in (None, Membership.Role.GUEST) else None
    for m in Membership.objects.filter(user=user).select_related("organization").order_by("joined_at"):
        if papel_do_usuario(user, m.organization) not in (None, Membership.Role.GUEST):
            return m.organization
    return None


def autenticar(request, chave: str, leitura: bool = False) -> Remetente | None:
    """O remetente se o `Bearer` é um token OIDC válido com o escopo (de envio ou de leitura); senão `None`."""
    escopo = escopo_de_leitura(chave) if leitura else escopo_da_entrada(chave)
    valido, orequest = get_server().verify_request(*extract_params(request), scopes=[escopo])
    if not valido:
        return None
    user = orequest.user
    if user is None or not user.is_active:
        return None
    org = _organizacao(user, request.headers.get("X-Organizacao"))
    if org is None:
        return None
    token = get_validator_context().access_token
    nome = token.client.name if token is not None and token.client_id else "app"
    return Remetente(user=user, organization=org, nome=nome, escopo=chave)


def origem_permitida(origem: str, chave: str) -> bool:
    """Alguma aplicação registrada pode pedir o escopo desta entrada e declarou esta origem (https)."""
    if not origem.startswith("https://"):
        return False
    escopos = {escopo_da_entrada(chave), escopo_de_leitura(chave)}
    for cliente in Client.objects.exclude(cors_origins=""):
        if escopos & set(cliente.get_scopes()) and is_origin_allowed(origem, cliente.get_cors_origins(), cliente.allow_uri_wildcards):
            return True
    return False
