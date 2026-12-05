"""Refaz pontos e permanências a partir dos corpos brutos guardados no Garage."""

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.federacao import blobs
from apps.localizacao import permanencias
from apps.localizacao.models import LoteRecebido, Ponto
from apps.localizacao.recebimento import gravar_pontos


class Command(BaseCommand):
    help = "Reconstrói a localização (pontos e permanências) a partir dos blobs."

    def handle(self, *args, **options):
        pessoas = set(LoteRecebido.objects.values_list("tenant_id", "usuario_id"))
        for tenant_id, usuario_id in pessoas:
            dela = {"tenant_id": tenant_id, "usuario_id": usuario_id}
            with transaction.atomic():
                Ponto.objects.filter(**dela).delete()
                for lote in LoteRecebido.objects.filter(**dela).select_related("token").order_by("recebido_em"):
                    gravar_pontos(lote, blobs.ler_blob(blobs.BUCKET_ENTRADA, lote.caminho))
                permanencias.recalcular(tenant_id, usuario_id)
                LoteRecebido.objects.filter(**dela).update(processado=True)
        self.stdout.write(f"{len(pessoas)} trilha(s) reconstruída(s)")
