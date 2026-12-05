"""Onde a pessoa parou: determinístico, sem LLM e sem serviço externo.

Pontos seguidos dentro de `RAIO_M` do centro formam uma permanência, se durarem `DURACAO_MINIMA`. O
iPhone parado quase não envia pontos, então um silêncio entre dois pontos próximos conta como "continuou
ali" (até `SILENCIO_MAXIMO`). Um único ponto fora, seguido de volta, é salto de GPS e é ignorado.
Limite conhecido: se o aparelho ficou calado até a pessoa já estar longe, a permanência termina no
último ponto recebido no lugar, antes da saída real.
"""

import math
from dataclasses import dataclass
from datetime import timedelta

from django.db import transaction
from django.db.models import Min

from .models import LoteRecebido, Permanencia, Ponto

RAIO_M = 120
PRECISAO_MAXIMA_M = 100
DURACAO_MINIMA = timedelta(minutes=5)
SILENCIO_MAXIMO = timedelta(hours=24)


def distancia_m(lat1, lon1, lat2, lon2) -> float:
    f1, f2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((f2 - f1) / 2) ** 2
         + math.cos(f1) * math.cos(f2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6_371_000 * math.asin(math.sqrt(a))


@dataclass
class _Grupo:
    inicio: object
    fim: object
    lat: float
    lon: float
    n: int = 1

    def perto(self, p) -> bool:
        return distancia_m(self.lat, self.lon, p[1], p[2]) <= RAIO_M

    def juntar(self, p) -> None:
        self.n += 1
        self.lat += (p[1] - self.lat) / self.n
        self.lon += (p[2] - self.lon) / self.n
        self.fim = p[0]


def calcular(pontos) -> list[_Grupo]:
    """`pontos`: `(instante, lat, lon, precisao)` em ordem de instante."""
    bons = [p for p in pontos if p[3] is None or p[3] <= PRECISAO_MAXIMA_M]
    grupos, atual = [], None

    def fechar():
        if atual is not None and atual.fim - atual.inicio >= DURACAO_MINIMA:
            grupos.append(atual)

    for i, p in enumerate(bons):
        if atual is not None and p[0] - atual.fim <= SILENCIO_MAXIMO:
            if atual.perto(p):
                atual.juntar(p)
                continue
            if i + 1 < len(bons) and atual.perto(bons[i + 1]):
                continue
        fechar()
        atual = _Grupo(p[0], p[0], p[1], p[2])
    fechar()
    return grupos


@transaction.atomic
def recalcular(tenant_id, usuario_id, desde=None) -> None:
    """Refaz as permanências a partir de `desde` (ou todas). Volta um silêncio máximo, e até o início da
    permanência que atravessar esse corte, para não parti-la ao meio."""
    dela = {"tenant_id": tenant_id, "usuario_id": usuario_id}
    antigas, pontos = Permanencia.objects.filter(**dela), Ponto.objects.filter(**dela)
    if desde is not None:
        corte = desde - SILENCIO_MAXIMO
        corte = min(antigas.filter(fim__gte=corte).aggregate(m=Min("inicio"))["m"] or corte, corte)
        antigas, pontos = antigas.filter(fim__gte=corte), pontos.filter(instante__gte=corte)
    antigas.delete()
    linhas = pontos.order_by("instante").values_list("instante", "lat", "lon", "precisao")
    Permanencia.objects.bulk_create(
        [Permanencia(inicio=g.inicio, fim=g.fim, lat=g.lat, lon=g.lon, pontos=g.n, **dela)
         for g in calcular(linhas.iterator())])


def atualizar(tenant_id, usuario_id) -> None:
    """Processa os lotes que chegaram desde a última vez (chamado ao abrir as telas: o recebimento
    responde rápido e não calcula nada)."""
    pendentes = LoteRecebido.objects.filter(tenant_id=tenant_id, usuario_id=usuario_id, processado=False)
    ids = list(pendentes.values_list("pk", flat=True))
    if not ids:
        return
    desde = LoteRecebido.objects.filter(pk__in=ids).aggregate(m=Min("desde"))["m"]
    with transaction.atomic():
        recalcular(tenant_id, usuario_id, desde)
        LoteRecebido.objects.filter(pk__in=ids).update(processado=True)
