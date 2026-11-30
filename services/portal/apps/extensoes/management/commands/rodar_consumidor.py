"""Entrega a um consumidor de extensão as extrações válidas que já existem (ADR 023, fase 5).

    manage.py rodar_consumidor fin.movimentos --organizacao minha-org [--simular] [--limite N]

O núcleo só chama `Consumidor.ao_validar` quando uma extração válida nasce. Para quem instalou a
extensão depois, isto repete a entrega para a extração válida mais recente de cada documento cujo
schema liga o consumidor. `ao_validar` precisa ser idempotente (alegações já são, por chave); falha
em uma extração vira evento `extensao.consumidor` `falhou` e não interrompe as demais.
"""
from django.core.management.base import BaseCommand, CommandError
from django.utils.module_loading import import_string

from apps.accounts.models import Organization
from apps.artifacts.models import ExtracaoPagina
from apps.events.emit import emit
from apps.extensoes import registro


class Command(BaseCommand):
    help = "Reentrega extrações válidas existentes a um consumidor de extensão."

    def add_arguments(self, parser):
        parser.add_argument("chave", nargs="?")
        parser.add_argument("--listar", action="store_true")
        parser.add_argument("--organizacao")
        parser.add_argument("--simular", action="store_true")
        parser.add_argument("--limite", type=int, default=0, help="no máximo N por execução (0 = todas)")

    def handle(self, *args, **o):
        if o["listar"]:
            for c in registro.consumidores():
                self.stdout.write(f"{c.chave}\t{c.rotulo}")
            return
        consumidor = registro.consumidor(o["chave"] or "")
        if consumidor is None or not consumidor.ao_validar or not o["organizacao"]:
            raise CommandError("informe um consumidor instalado e --organizacao (ou --listar)")
        try:
            org = Organization.objects.get(slug=o["organizacao"])
        except Organization.DoesNotExist:
            raise CommandError("organização não encontrada") from None
        funcao = import_string(consumidor.ao_validar)
        vistos, feitos, falhas = set(), 0, 0
        extracoes = (ExtracaoPagina.objects.filter(tenant=org, status=ExtracaoPagina.Status.VALIDO)
                     .select_related("schema", "document_text").order_by("-created_at"))
        for extracao in extracoes.iterator():
            if consumidor.chave not in (extracao.schema.consumidores or []):
                continue
            if extracao.document_text_id in vistos:      # só a mais recente de cada documento
                continue
            vistos.add(extracao.document_text_id)
            if o["limite"] and feitos + falhas >= o["limite"]:
                continue
            if o["simular"]:
                feitos += 1
                continue
            try:
                funcao(extracao)
                feitos += 1
            except Exception as exc:
                falhas += 1
                emit("extensao.consumidor", "falhou", subject_type="artifact",
                     subject_id=extracao.document_text.document_id, tenant_id=extracao.tenant_id,
                     message=f"{consumidor.rotulo}: reentrega falhou: {exc}",
                     payload={"extracao_id": str(extracao.id), "consumidor": consumidor.chave})
        self.stdout.write(self.style.SUCCESS(
            f"{len(vistos)} documento(s) com extração válida; {feitos} "
            f"{'a entregar' if o['simular'] else 'entregue(s)'}, {falhas} falha(s)."))
