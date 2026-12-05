"""Cria, lista e revoga tokens de dispositivo sem tela (ADR 025).

    manage.py token_dispositivo criar --usuario ana --organizacao <slug> --escopo <chave> --nome telefone
    manage.py token_dispositivo listar
    manage.py token_dispositivo revogar --id <uuid>
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from apps.accounts import dispositivos as D
from apps.accounts.models import Organization, TokenDispositivo


class Command(BaseCommand):
    help = "Tokens de dispositivo: criar, listar, revogar."

    def add_arguments(self, parser):
        parser.add_argument("acao", choices=["criar", "listar", "revogar"])
        for nome in ("usuario", "organizacao", "escopo", "nome", "id"):
            parser.add_argument(f"--{nome}")

    def handle(self, *args, **o):
        if o["acao"] == "listar":
            for t in TokenDispositivo.objects.select_related("user", "organization"):
                estado = "revogado" if t.revogado_em else "ativo"
                self.stdout.write(f"{t.pk}  {t.user}  {t.organization.slug}  {t.escopo}  {t.nome}  {estado}")
            return
        if o["acao"] == "revogar":
            token = TokenDispositivo.objects.filter(pk=o["id"]).first() if o["id"] else None
            if token is None:
                raise CommandError("informe --id de um token existente")
            D.revogar(token, None)
            self.stdout.write("revogado")
            return
        user = get_user_model().objects.filter(username=o["usuario"]).first()
        org = Organization.objects.filter(slug=o["organizacao"]).first()
        if user is None or org is None:
            raise CommandError("informe --usuario e --organizacao (slug) existentes")
        try:
            _, segredo = D.criar(user, org, o["nome"] or "", o["escopo"] or "")
        except D.ErroDispositivo as erro:
            raise CommandError(str(erro)) from None
        self.stdout.write(segredo)
