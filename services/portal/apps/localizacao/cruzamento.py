"""Gastos × permanências. O lançamento só tem **data** (sem hora): o que se oferece são os lugares em que a
pessoa esteve naquele dia, e ela diz qual foi. Compra on-line ou data de lançamento diferente da data da
compra não têm como ser percebidas aqui. Os Gastos (dependência declarada) não são alterados."""

from datetime import date, datetime, time, timedelta

from django.utils import timezone

from apps.financeiro.lancamentos import normalizar_descritor
from apps.financeiro.models import Movimento

from .models import Permanencia
from .permanencias import RAIO_M, distancia_m


def movimentos_de_consumo(tenant):
    naturezas = [n for n in Movimento.CONSUMO if n != Movimento.Natureza.ESTORNO]
    return Movimento.objects.filter(tenant=tenant, natureza__in=naturezas, data__isnull=False).order_by("-data", "indice")


def descritor_de(movimento) -> str:
    return normalizar_descritor(movimento.descricao)


def do_dia(tenant, usuario, dia: date):
    """As permanências que tocam o dia, no fuso do projeto."""
    inicio = timezone.make_aware(datetime.combine(dia, time.min))
    return Permanencia.objects.filter(tenant=tenant, usuario=usuario, inicio__lt=inicio + timedelta(days=1),
                                      fim__gte=inicio).order_by("inicio")


def cruzar(tenant, usuario, caderno, ano: int, mes: int) -> list[dict]:
    linhas, compras = [], set()
    for m in movimentos_de_consumo(tenant).filter(data__year=ano, data__month=mes):
        if m.compra_id:                         # compra parcelada aparece uma vez
            if m.compra_id in compras or (m.parcela or 1) > 1:
                continue
            compras.add(m.compra_id)
        conhecido = caderno.do_descritor(descritor_de(m))
        candidatos = []
        for p in do_dia(tenant, usuario, m.data):
            lugar = caderno.em(p.lat, p.lon)
            candidatos.append({
                "permanencia": p, "nome": lugar.nome if lugar else "",
                "sugerido": bool(conhecido) and distancia_m(p.lat, p.lon, *conhecido) <= RAIO_M,
            })
        candidatos.sort(key=lambda c: not c["sugerido"])
        linhas.append({"movimento": m, "candidatos": candidatos, "conhecido": bool(conhecido)})
    return linhas
