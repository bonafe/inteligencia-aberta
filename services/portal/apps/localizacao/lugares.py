"""Os nomes dos lugares e "este estabelecimento fica aqui": decisões da pessoa, guardadas como alegações
`loc:` (sem artefato). Um lugar é identificado pela coordenada (`loc:lugar/<lat>,<lon>`), nunca por UUID,
para sobreviver à reconstrução. Cada pessoa só enxerga as decisões de que é autora."""

from dataclasses import dataclass
from urllib.parse import quote, unquote

from apps.artifacts.alegacoes import EVIDENCIA_DECISAO, EvidenciaEntrada, registrar_alegacao
from apps.artifacts.models import Claim

from .permanencias import RAIO_M, distancia_m

PRODUTOR = "pessoa"
NOME = "loc:nome"
LUGAR_DO_DESCRITOR = "loc:lugarDoDescritor"
_PREFIXO = "loc:lugar/"
_DESCRITOR = "fin:descritor/"


def ref_lugar(lat: float, lon: float) -> str:
    return f"{_PREFIXO}{lat:.5f},{lon:.5f}"


def coordenada(ref: str) -> tuple[float, float] | None:
    if not ref or not ref.startswith(_PREFIXO):
        return None
    lat, lon = unquote(ref[len(_PREFIXO):]).split(",")
    return float(lat), float(lon)


@dataclass
class Lugar:
    ref: str
    lat: float
    lon: float
    nome: str = ""


def _vigentes(tenant_id, usuario_id) -> dict:
    claims = list(Claim.objects.filter(
        tenant_id=tenant_id, artefato__isnull=True, produtor=PRODUTOR, estado=Claim.Estado.ATIVA,
        autor_ref=f"urn:uuid:{usuario_id}", predicado__in=(NOME, LUGAR_DO_DESCRITOR),
    ).order_by("criada_em", "id"))
    revisadas = {c.revisa_id for c in claims}
    return {(c.sujeito_ref, c.predicado): c for c in claims if c.pk not in revisadas}


class Caderno:
    """Os lugares de uma pessoa numa organização."""

    def __init__(self, tenant, usuario):
        self.tenant, self.usuario = tenant, usuario
        self.vig = _vigentes(tenant.pk, usuario.pk)

    def lugares(self) -> list[Lugar]:
        lugares: dict[str, Lugar] = {}
        for (sujeito, predicado), c in self.vig.items():
            ref = sujeito if predicado == NOME else c.objeto_ref
            if (xy := coordenada(ref)) is None:
                continue
            lugar = lugares.setdefault(ref, Lugar(ref, *xy))
            if predicado == NOME:
                lugar.nome = c.objeto_literal
        return list(lugares.values())

    def em(self, lat: float, lon: float) -> Lugar | None:
        """O lugar já conhecido mais próximo dentro do raio."""
        perto = [(d, x.ref, x) for x in self.lugares() if (d := distancia_m(lat, lon, x.lat, x.lon)) <= RAIO_M]
        return min(perto)[2] if perto else None

    def do_descritor(self, descritor: str) -> tuple[float, float] | None:
        c = self.vig.get((_DESCRITOR + quote(descritor, safe=""), LUGAR_DO_DESCRITOR))
        return coordenada(c.objeto_ref) if c else None

    def _ref_em(self, lat, lon) -> str:
        conhecido = self.em(lat, lon)
        return conhecido.ref if conhecido else ref_lugar(lat, lon)

    def _decidir(self, sujeito, predicado, **objeto) -> None:
        atual = self.vig.get((sujeito, predicado))
        if atual is not None and all(getattr(atual, k) == v for k, v in objeto.items()):
            return
        claim, _ = registrar_alegacao(
            artefato=None, tenant=self.tenant, classificacao="confidencial", sujeito_ref=sujeito,
            predicado=predicado, autor_ref=f"urn:uuid:{self.usuario.pk}", produtor=PRODUTOR, produtor_versao="1",
            evidencias=[EvidenciaEntrada(blob_hash="", localizador_tipo=EVIDENCIA_DECISAO,
                                         localizador={"tela": "localizacao"})],
            revisa=atual, **objeto)
        self.vig[(sujeito, predicado)] = claim

    def nomear(self, lat: float, lon: float, nome: str) -> None:
        nome = " ".join(nome.split())[:200]
        if nome:
            self._decidir(self._ref_em(lat, lon), NOME, objeto_literal=nome)

    def ligar_descritor(self, descritor: str, lat: float, lon: float) -> None:
        self._decidir(_DESCRITOR + quote(descritor, safe=""), LUGAR_DO_DESCRITOR, objeto_ref=self._ref_em(lat, lon))
