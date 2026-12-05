"""Tokens de dispositivo (ADR 025): criar, revogar e autenticar. Criar e revogar são auditados."""

import hashlib
import secrets

from django.utils import timezone

from apps.artifacts.models import AuditLog
from apps.extensoes import registro

from .models import Membership, TokenDispositivo
from .permissoes import papel_do_usuario

PREFIXO = "iad_"


class ErroDispositivo(Exception):
    """Entrada recusada; a mensagem é segura para mostrar."""


def _hash(segredo: str) -> str:
    return hashlib.sha256(segredo.encode()).hexdigest()


def _pode(user, organizacao) -> bool:
    return papel_do_usuario(user, organizacao) not in (None, Membership.Role.GUEST)


def _auditar(operacao: str, token: TokenDispositivo, ator) -> None:
    AuditLog.objects.create(
        user=ator, organization=token.organization, operation=operacao, outcome="permitido",
        metadata={"token": str(token.pk), "nome": token.nome, "escopo": token.escopo},
    )


def criar(user, organizacao, nome: str, escopo: str) -> tuple[TokenDispositivo, str]:
    """Devolve `(token, segredo)`. O segredo não é guardado: só aparece agora."""
    nome = " ".join((nome or "").split())[:80]
    if not nome:
        raise ErroDispositivo("Dê um nome ao aparelho.")
    if registro.entrada(escopo) is None:
        raise ErroDispositivo("Entrada desconhecida nesta instância.")
    if not _pode(user, organizacao):
        raise ErroDispositivo("Seu papel nesta organização não permite ligar aparelhos.")
    segredo = PREFIXO + secrets.token_urlsafe(32)
    token = TokenDispositivo.objects.create(
        organization=organizacao, user=user, nome=nome, escopo=escopo, token_hash=_hash(segredo))
    _auditar("dispositivo.token_criado", token, user)
    return token, segredo


def revogar(token: TokenDispositivo, ator) -> None:
    if token.revogado_em is None:
        token.revogado_em = timezone.now()
        token.save(update_fields=["revogado_em"])
        _auditar("dispositivo.token_revogado", token, ator)


def autenticar(segredo: str, escopo: str) -> TokenDispositivo | None:
    """O token vivo desta entrada, se o dono continua ativo e membro da organização."""
    if not segredo.startswith(PREFIXO):
        return None
    token = (TokenDispositivo.objects.select_related("user", "organization")
             .filter(token_hash=_hash(segredo), escopo=escopo, revogado_em__isnull=True).first())
    if token is None or not token.user.is_active or not _pode(token.user, token.organization):
        return None
    TokenDispositivo.objects.filter(pk=token.pk).update(ultimo_uso_em=timezone.now())
    return token
