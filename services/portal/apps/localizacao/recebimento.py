"""O que o Overland envia → corpo bruto no Garage + pontos. Responde `{"result": "ok"}` (o que faz o app
apagar o lote da fila) só depois de gravar os dois; falha sobe e o núcleo devolve 503, e o app reenvia."""

import json
import math
from dataclasses import dataclass

from django.db import IntegrityError, transaction
from django.utils.dateparse import parse_datetime
from django.utils.timezone import is_aware

from apps.events.emit import emit
from apps.federacao import blobs
from config.conteudo_hash import hash_ni

from .models import LoteRecebido, Ponto

OK = {"result": "ok"}


@dataclass(frozen=True)
class PontoLido:
    aparelho: str
    instante: object
    lat: float
    lon: float
    precisao: float | None
    velocidade: float | None
    movimento: str


def _numero(valor, minimo=None) -> float | None:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
        return None
    return None if minimo is not None and valor < minimo else float(valor)


def ler_ponto(registro, aparelho_padrao: str) -> PontoLido | None:
    """Um `Feature` GeoJSON do Overland; None se não é um ponto utilizável (viagem, campo inválido)."""
    try:
        if registro.get("type") != "Feature" or registro["geometry"]["type"] != "Point":
            return None
        lon, lat = (_numero(v) for v in registro["geometry"]["coordinates"][:2])
        props = registro["properties"]
        instante = parse_datetime(props["timestamp"])
    except (AttributeError, KeyError, TypeError, ValueError):
        return None
    if lat is None or lon is None or abs(lat) > 90 or abs(lon) > 180 or instante is None or not is_aware(instante):
        return None
    movimento = props.get("motion")
    return PontoLido(
        aparelho=str(props.get("device_id") or aparelho_padrao)[:80], instante=instante, lat=lat, lon=lon,
        precisao=_numero(props.get("horizontal_accuracy"), minimo=0),
        velocidade=_numero(props.get("speed"), minimo=0),                # -1 no iOS = desconhecida
        movimento=",".join(str(m) for m in movimento)[:80] if isinstance(movimento, list) else "",
    )


def _locais(corpo: bytes) -> list | None:
    try:
        locais = json.loads(corpo)["locations"]
    except (ValueError, KeyError, TypeError):
        return None
    return locais if isinstance(locais, list) else None


def gravar_pontos(lote: LoteRecebido, corpo: bytes) -> None:
    """Projeta os pontos de um lote (usado na chegada e na reconstrução). Idempotente."""
    locais = _locais(corpo) or []
    lidos = [p for r in locais if (p := ler_ponto(r, lote.token.nome)) is not None]
    Ponto.objects.bulk_create(
        [Ponto(lote=lote, tenant_id=lote.tenant_id, usuario_id=lote.usuario_id, **p.__dict__) for p in lidos],
        ignore_conflicts=True, batch_size=1000,
    )
    lote.pontos, lote.ignorados = len(lidos), len(locais) - len(lidos)
    lote.desde = min((p.instante for p in lidos), default=None)
    lote.processado = lote.desde is None
    lote.save(update_fields=["pontos", "ignorados", "desde", "processado"])


def receber(token, corpo: bytes) -> tuple[int, dict]:
    if _locais(corpo) is None:
        return 400, {"error": "esperado um JSON com a lista `locations`"}
    resumo = hash_ni(corpo)
    mesmos = {"tenant": token.organization, "usuario": token.user, "blob_hash": resumo}
    if LoteRecebido.objects.filter(**mesmos).exists():
        return 200, OK

    caminho = f"localizacao/{token.organization_id}/{token.user_id}/{resumo.rsplit(';', 1)[-1]}.json"
    blobs.gravar_blob(blobs.BUCKET_ENTRADA, caminho, corpo, "application/json")
    try:
        with transaction.atomic():
            lote = LoteRecebido.objects.create(token=token, caminho=caminho, **mesmos)
            gravar_pontos(lote, corpo)
    except IntegrityError:
        if LoteRecebido.objects.filter(**mesmos).exists():      # o mesmo lote chegando duas vezes
            return 200, OK
        raise
    # Só contagens: coordenada nunca vai para o diário de eventos.
    emit("localizacao.lote", "ok" if lote.pontos else "vazio", source="portal", tenant_id=token.organization_id,
         user_id=token.user_id, payload={"pontos": lote.pontos, "ignorados": lote.ignorados})
    return 200, OK
