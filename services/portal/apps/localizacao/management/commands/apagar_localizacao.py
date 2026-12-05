"""Apaga a trilha de uma pessoa num período: pontos, permanências e os corpos brutos.

Apaga **lotes inteiros** que tenham algum ponto no período (o bruto não se edita), então pode ir um pouco
além das datas. Os nomes de lugares (alegações) permanecem. Sem `--confirmar`, só conta."""

from datetime import date, datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Organization
from apps.artifacts.models import AuditLog
from apps.federacao import blobs
from apps.localizacao import permanencias
from apps.localizacao.models import LoteRecebido, Ponto


class Command(BaseCommand):
    help = "Apaga a localização de um usuário num período (AAAA-MM-DD, inclusive)."

    def add_arguments(self, parser):
        parser.add_argument("--usuario", required=True)
        parser.add_argument("--organizacao", required=True, help="slug")
        parser.add_argument("--de", required=True, type=date.fromisoformat)
        parser.add_argument("--ate", required=True, type=date.fromisoformat)
        parser.add_argument("--confirmar", action="store_true")

    def handle(self, *args, **o):
        user = get_user_model().objects.filter(username=o["usuario"]).first()
        org = Organization.objects.filter(slug=o["organizacao"]).first()
        if user is None or org is None:
            raise CommandError("usuário ou organização inexistente")
        inicio = timezone.make_aware(datetime.combine(o["de"], time.min))
        fim = timezone.make_aware(datetime.combine(o["ate"] + timedelta(days=1), time.min))
        ids = (Ponto.objects.filter(tenant=org, usuario=user, instante__gte=inicio, instante__lt=fim)
               .values_list("lote_id", flat=True).distinct())
        lotes = list(LoteRecebido.objects.filter(pk__in=list(ids)))
        total = Ponto.objects.filter(lote__in=lotes).count()
        if not o["confirmar"]:
            self.stdout.write(f"seriam apagados {len(lotes)} lote(s), {total} ponto(s); repita com --confirmar")
            return
        for lote in lotes:                      # o blob primeiro: se falhar, o lote continua listado
            blobs.apagar_blob(blobs.BUCKET_ENTRADA, lote.caminho)
            lote.delete()
        with transaction.atomic():
            permanencias.recalcular(org.pk, user.pk)
            AuditLog.objects.create(user=user, organization=org, operation="localizacao.apagar", outcome="permitido",
                                    metadata={"de": str(o["de"]), "ate": str(o["ate"]), "lotes": len(lotes)})
        self.stdout.write(f"apagados {len(lotes)} lote(s), {total} ponto(s)")
