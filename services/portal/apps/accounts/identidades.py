"""Identidades de uma pessoa (ADR 028): o que aparece em "Minhas identidades" e a trilha de auditoria.

O django-allauth guarda e-mails (`EmailAddress`), contas de provedor (`SocialAccount`) e passkeys
(`Authenticator`). Aqui só se junta isso numa lista e se registra, no `AuditLog`, quando uma
identidade é adicionada, confirmada ou removida. Nada de segredo vai para a trilha, e o e-mail
entra mascarado.
"""

from __future__ import annotations

from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.socialaccount.models import SocialAccount

from apps.artifacts.models import AuditLog

from config.identidades import rotulo


def mascarar_email(email: str) -> str:
    local, _, dominio = (email or "").partition("@")
    return f"{local[:1]}***@{dominio}" if dominio else "***"


def listar(user) -> dict:
    """Tudo com que `user` prova quem é, em listas prontas para a tela."""
    emails = list(EmailAddress.objects.filter(user=user).order_by("-primary", "email"))
    sociais = [
        {"pk": c.pk, "provedor": c.provider, "rotulo": rotulo(c.provider), "desde": c.date_joined}
        for c in SocialAccount.objects.filter(user=user).order_by("date_joined")
    ]
    passkeys = [
        {"pk": a.pk, "nome": (a.data or {}).get("name") or "Passkey", "desde": a.created_at}
        for a in Authenticator.objects.filter(user=user, type=Authenticator.Type.WEBAUTHN)
    ]
    outros = Authenticator.objects.filter(user=user).exclude(type=Authenticator.Type.WEBAUTHN)
    return {
        "emails": emails,
        "sociais": sociais,
        "passkeys": passkeys,
        "tem_totp": outros.filter(type=Authenticator.Type.TOTP).exists(),
        "tem_senha": user.has_usable_password(),
    }


def formas_de_entrar(user) -> int:
    """Quantas maneiras de entrar a pessoa tem hoje (usada para nunca deixá-la sem nenhuma)."""
    dados = listar(user)
    return (
        int(dados["tem_senha"])
        + len(dados["sociais"])
        + len(dados["passkeys"])
        + sum(1 for e in dados["emails"] if e.verified)  # o código por e-mail só vai a endereço verificado
    )


def auditar(user, operacao: str, **detalhes) -> None:
    from .models import Membership

    org = Membership.objects.filter(user=user).order_by("joined_at").values_list("organization", flat=True).first()
    AuditLog.objects.create(
        user=user, organization_id=org, operation=f"identidade.{operacao}", outcome="permitido", metadata=detalhes,
    )


# ── ligação com os sinais do allauth ────────────────────────────────────────

def ao_cadastrar(sender, request, user, **kwargs):
    from .services import finalizar_cadastro

    finalizar_cadastro(user)
    social = kwargs.get("sociallogin")
    if social is not None:  # cadastro por provedor: o allauth só avisa `social_account_added` ao conectar
        auditar(user, "provedor_conectado", provedor=social.account.provider)


def ao_adicionar_email(sender, request, user, email_address, **kwargs):
    auditar(user, "email_adicionado", email=mascarar_email(email_address.email))


def ao_confirmar_email(sender, request, email_address, **kwargs):
    auditar(email_address.user, "email_confirmado", email=mascarar_email(email_address.email))


def ao_remover_email(sender, request, user, email_address, **kwargs):
    auditar(user, "email_removido", email=mascarar_email(email_address.email))


def ao_conectar_provedor(sender, request, sociallogin, **kwargs):
    auditar(sociallogin.user, "provedor_conectado", provedor=sociallogin.account.provider)


def ao_desconectar_provedor(sender, request, socialaccount, **kwargs):
    auditar(socialaccount.user, "provedor_desconectado", provedor=socialaccount.provider)


def ao_adicionar_autenticador(sender, request, user, authenticator, **kwargs):
    auditar(user, "autenticador_adicionado", tipo=authenticator.type)


def ao_remover_autenticador(sender, request, user, authenticator, **kwargs):
    auditar(user, "autenticador_removido", tipo=authenticator.type)


def conectar_sinais() -> None:
    from allauth.account import signals as conta
    from allauth.mfa import signals as mfa
    from allauth.socialaccount import signals as social

    conta.user_signed_up.connect(ao_cadastrar, dispatch_uid="ia_identidade_cadastro")
    conta.email_added.connect(ao_adicionar_email, dispatch_uid="ia_identidade_email_add")
    conta.email_confirmed.connect(ao_confirmar_email, dispatch_uid="ia_identidade_email_ok")
    conta.email_removed.connect(ao_remover_email, dispatch_uid="ia_identidade_email_rm")
    social.social_account_added.connect(ao_conectar_provedor, dispatch_uid="ia_identidade_social_add")
    social.social_account_removed.connect(ao_desconectar_provedor, dispatch_uid="ia_identidade_social_rm")
    mfa.authenticator_added.connect(ao_adicionar_autenticador, dispatch_uid="ia_identidade_auth_add")
    mfa.authenticator_removed.connect(ao_remover_autenticador, dispatch_uid="ia_identidade_auth_rm")
