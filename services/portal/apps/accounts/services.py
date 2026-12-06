from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils.text import slugify

from .models import Membership, Organization


def cadastro_permitido() -> bool:
    """O cadastro está aberto? Vale para **qualquer** porta de entrada (senha, e-mail, provedor).

    `REGISTRO_ABERTO=false` fecha depois do primeiro usuário; sem nenhum usuário o cadastro sempre
    abre, porque é ele que cria o administrador.
    """
    return settings.REGISTRO_ABERTO or not get_user_model().objects.exists()


def _slug_livre(base: str) -> str:
    base = slugify(base) or "org"
    slug, n = base, 1
    while Organization.objects.filter(slug=slug).exists():
        n += 1
        slug = f"{base}-{n}"
    return slug


def criar_organizacao_individual(user) -> Organization:
    """Organização pessoal do usuário, com ele como dono.

    Sem organização o usuário não enxerga nenhum artefato (o isolamento de tenant
    é por Membership); por isso o registro e o bootstrap da instância passam
    ambos por aqui.
    """
    org = Organization.objects.create(
        name=user.username,
        slug=_slug_livre(user.username),
        org_type=Organization.Type.INDIVIDUAL,
        owner=user,
    )
    Membership.objects.create(user=user, organization=org, role=Membership.Role.OWNER)
    return org


def finalizar_cadastro(user) -> None:
    """O que todo usuário novo recebe, por qualquer porta de entrada. Idempotente.

    O primeiro usuário da instância vira o administrador (`is_staff` e `is_superuser`); todos têm uma
    organização só sua. Quem sobe a instância deve fazer o primeiro cadastro antes de expor a porta
    (ADR 007).
    """
    with transaction.atomic():
        if not get_user_model().objects.exclude(pk=user.pk).exists() and not user.is_superuser:
            user.is_staff = True
            user.is_superuser = True
            user.save(update_fields=["is_staff", "is_superuser"])
        if not Membership.objects.filter(user=user).exists():
            criar_organizacao_individual(user)
