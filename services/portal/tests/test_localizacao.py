"""Localização (ADR 025): lote do Overland → blob + pontos → permanências → cruzamento com os Gastos."""
import json
from datetime import date, datetime, timedelta, timezone as tz
from decimal import Decimal
from uuid import uuid4

import pytest
from django.core.management import call_command

from apps.accounts import dispositivos as D
from apps.accounts.models import Membership, Organization, User
from apps.artifacts.models import Artifact, AuditLog, Claim
from apps.events.models import PipelineEvent
from apps.federacao import blobs
from apps.financeiro.models import Movimento
from apps.localizacao import cruzamento, permanencias
from apps.localizacao.lugares import Caderno
from apps.localizacao.models import LoteRecebido, Permanencia, Ponto

pytestmark = pytest.mark.django_db
CHAVE = "localizacao.overland"
INICIO = datetime(2026, 3, 12, 15, 0, tzinfo=tz.utc)
PADARIA, TRABALHO = (-23.56100, -46.65600), (-23.58000, -46.68000)


@pytest.fixture
def garage(monkeypatch):
    guardado = {}
    monkeypatch.setattr(blobs, "gravar_blob", lambda b, c, dados, tipo="": guardado.__setitem__(c, dados))
    monkeypatch.setattr(blobs, "ler_blob", lambda b, c: guardado[c])
    monkeypatch.setattr(blobs, "apagar_blob", lambda b, c: guardado.pop(c))
    return guardado


def _pessoa(nome, org=None):
    user = User.objects.create_user(username=nome, password="x")
    org = org or Organization.objects.create(name=nome, slug=nome, org_type="individual", owner=user)
    Membership.objects.create(user=user, organization=org, role=Membership.Role.OWNER)
    return user, org


@pytest.fixture
def ana():
    return _pessoa("ana")


def _feature(minuto, lugar, **extra):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [lugar[1], lugar[0]]},
            "properties": {"timestamp": (INICIO + timedelta(minutes=minuto)).isoformat().replace("+00:00", "Z"),
                           "horizontal_accuracy": 10, "speed": -1, "motion": ["stationary"], **extra}}


def _dia():
    return ([_feature(m, PADARIA) for m in (0, 4, 12)] + [_feature(m, TRABALHO) for m in (40, 90, 300)])


def _enviar(client, pessoa, locais):
    _, segredo = D.criar(*pessoa, "telefone", CHAVE)
    return client.post(f"/entrada/{CHAVE}/", json.dumps({"locations": locais}), content_type="application/json",
                       HTTP_AUTHORIZATION=f"Bearer {segredo}")


def test_lote_vira_blob_e_pontos_sem_duplicar(client, garage, ana):
    locais = _dia() + [{"type": "trip", "mode": "walk"}, {"type": "Feature"}, _feature(1, (200, 0))]
    r = _enviar(client, ana, locais)
    assert r.status_code == 200 and r.json() == {"result": "ok"}
    lote = LoteRecebido.objects.get()
    assert (lote.pontos, lote.ignorados, len(garage)) == (6, 3, 1)
    assert Ponto.objects.count() == 6 and Ponto.objects.first().velocidade is None
    assert _enviar(client, ana, locais).json() == {"result": "ok"} and LoteRecebido.objects.count() == 1
    assert _enviar(client, ana, _dia()[:2]).status_code == 200 and Ponto.objects.count() == 6
    assert not Artifact.objects.exists()
    assert "23.5" not in json.dumps([e.payload for e in PipelineEvent.objects.all()])


def test_sem_gravar_nao_responde_ok(client, monkeypatch, ana):
    def fora(*a, **k):
        raise OSError("garage fora")

    monkeypatch.setattr(blobs, "gravar_blob", fora)
    assert _enviar(client, ana, _dia()).status_code == 503
    assert not LoteRecebido.objects.exists()


def test_corpo_que_nao_e_do_overland(client, garage, ana):
    _, segredo = D.criar(*ana, "telefone", CHAVE)
    r = client.post(f"/entrada/{CHAVE}/", "[]", content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {segredo}")
    assert r.status_code == 400 and not garage


def test_calculo_ignora_salto_e_atravessa_o_silencio():
    def p(minuto, lugar, precisao=10):
        return (INICIO + timedelta(minutes=minuto), *lugar, precisao)

    grupos = permanencias.calcular([
        p(0, PADARIA), p(2, TRABALHO), p(3, PADARIA), p(4, TRABALHO, 900), p(600, PADARIA),
        p(601, TRABALHO), p(603, TRABALHO),               # menos de 5 minutos: não é permanência
    ])
    assert [(g.inicio, g.fim, g.n) for g in grupos] == [(INICIO, INICIO + timedelta(minutes=600), 3)]


def test_incremental_igual_a_reconstrucao(client, garage, ana):
    user, org = ana
    _enviar(client, ana, _dia()[:4])
    permanencias.atualizar(org.pk, user.pk)
    _enviar(client, ana, _dia()[4:])
    permanencias.atualizar(org.pk, user.pk)
    antes = list(Permanencia.objects.values_list("inicio", "fim", "pontos"))
    assert len(antes) == 2
    call_command("reconstruir_localizacao")
    assert list(Permanencia.objects.values_list("inicio", "fim", "pontos")) == antes


def test_so_o_dono_ve_e_a_tela_audita(client, garage, ana):
    user, org = ana
    bia = _pessoa("bia", org)
    _enviar(client, ana, _dia())
    client.force_login(user)
    assert "-23.56100" in client.get("/localizacao/").content.decode()
    p = Permanencia.objects.first()
    client.post("/localizacao/", {"permanencia": p.pk, "nome": "Padaria"})
    assert "Padaria" in client.get("/localizacao/").content.decode()
    assert Claim.objects.get(predicado="loc:nome").classification_level == "confidencial"
    client.force_login(bia[0])
    corpo = client.get("/localizacao/").content.decode()
    assert "-23.56100" not in corpo and "Padaria" not in corpo
    assert client.post("/localizacao/", {"permanencia": p.pk, "nome": "x"}).status_code == 404
    assert not Caderno(org, bia[0]).lugares()
    assert AuditLog.objects.filter(operation="localizacao.ver_permanencias").exists()


def _gasto(org, dia, descricao, indice):
    artefato = Artifact.objects.create(artifact_type=Artifact.Type.DOCUMENT, tenant=org,
                                       info_type=Artifact.InfoType.FACT, content={})
    return Movimento.objects.create(
        tenant=org, artefato=artefato, fonte=Movimento.Fonte.PARSER, fonte_id=uuid4(), indice=indice,
        sujeito_ref=f"s{indice}", data=dia, valor=Decimal("-12.50"), descricao=descricao,
        natureza=Movimento.Natureza.COMPRA, classification_level="restrito")


def test_cruzamento_sugere_o_lugar_ja_confirmado(client, garage, ana):
    user, org = ana
    _enviar(client, ana, _dia())
    primeiro = _gasto(org, date(2026, 3, 12), "PADARIA CENTRAL SAO PAULO BR", 1)
    outro = _gasto(org, date(2026, 3, 20), "PADARIA CENTRAL SAO PAULO BR", 2)
    client.force_login(user)
    assert client.get("/localizacao/gastos/?mes=2026-03").status_code == 200
    padaria = Permanencia.objects.order_by("inicio").first()
    client.post("/localizacao/gastos/?mes=2026-03", {"movimento": primeiro.pk, "permanencia": padaria.pk})
    linhas = {l["movimento"].pk: l for l in cruzamento.cruzar(org, user, Caderno(org, user), 2026, 3)}
    assert [c["sugerido"] for c in linhas[primeiro.pk]["candidatos"]] == [True, False]
    assert linhas[outro.pk]["conhecido"] and not linhas[outro.pk]["candidatos"]


def test_apagar_periodo(client, garage, ana):
    _enviar(client, ana, _dia())
    argumentos = ["--usuario", "ana", "--organizacao", "ana", "--de", "2026-03-12", "--ate", "2026-03-12"]
    call_command("apagar_localizacao", *argumentos)
    assert Ponto.objects.exists()
    call_command("apagar_localizacao", *argumentos, "--confirmar")
    assert not Ponto.objects.exists() and not Permanencia.objects.exists() and not garage
