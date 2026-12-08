"""A porta /entrada/<chave>/ com o token OIDC de uma pessoa (ADR 030)."""
from io import StringIO
from unittest import mock
from urllib.parse import parse_qs, urlparse

import pytest
from allauth.idp.oidc.models import Client
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client as Navegador

from apps.accounts.models import Membership, Organization
from apps.accounts.services import finalizar_cadastro
from tests.test_accounts_oidc import ORIGEM, RETORNO, VERIFICADOR, _desafio

CHAVE = "teste.entrada"
ESCOPO = f"entrada:{CHAVE}"


@pytest.fixture(autouse=True)
def _limpar_cache():
    cache.clear()


@pytest.fixture
def pessoa(db):
    u = get_user_model().objects.create_user("ana", "ana@exemplo.com", "senha-forte-123", is_staff=True, is_superuser=True)
    finalizar_cadastro(u)
    return u


@pytest.fixture
def cliente(pessoa):
    out = StringIO()
    call_command("oidc_cliente", "criar", "--usuario", "ana", "--nome", "PlantaTerra", "--redirect", RETORNO,
                 "--origem", ORIGEM, "--entrada", CHAVE, stdout=out)
    return Client.objects.get(pk=out.getvalue().strip())


def _token(pessoa, cliente, escopo=f"openid {ESCOPO}") -> str:
    from tests.test_accounts_oidc import _autorizar, _trocar
    web = Navegador()
    web.force_login(pessoa)
    resp = _autorizar(web, cliente, scope=escopo)
    codigo = parse_qs(urlparse(resp["Location"]).query)["code"][0]
    return _trocar(Navegador(), cliente, codigo).json()["access_token"]


def _enviar(token, **extra):
    return Navegador().post(f"/entrada/{CHAVE}/", data=b'{"a":1}', content_type="application/json",
                            HTTP_AUTHORIZATION=f"Bearer {token}", **extra)


def test_cliente_so_pede_entrada_que_existe(pessoa):
    with pytest.raises(CommandError, match="desconhecida"):
        call_command("oidc_cliente", "criar", "--usuario", "ana", "--nome", "X", "--redirect", RETORNO, "--entrada", "nao.existe")


def test_consentimento_diz_o_que_o_app_pode(pessoa, cliente):
    from tests.test_accounts_oidc import _parametros
    web = Navegador()
    web.force_login(pessoa)
    html = web.get("/identity/o/authorize", _parametros(cliente, scope=f"openid {ESCOPO}")).content.decode()
    assert "Enviar dados de" in html and "Entrada de teste" in html and "Ler os seus dados" not in html


def test_token_com_escopo_envia_e_o_receptor_ve_pessoa_e_organizacao(pessoa, cliente):
    token = _token(pessoa, cliente)
    with mock.patch("tests.extensao_teste.entrada.receber", return_value=(200, {"result": "ok"})) as receber:
        resp = _enviar(token)
    assert resp.status_code == 200
    remetente, corpo = receber.call_args.args
    assert remetente.user == pessoa and corpo == b'{"a":1}'
    assert remetente.organization == Membership.objects.filter(user=pessoa).order_by("joined_at").first().organization
    assert remetente.nome == "PlantaTerra" and remetente.user_id == pessoa.pk


def test_token_sem_o_escopo_da_entrada_e_recusado(pessoa, cliente):
    assert _enviar(_token(pessoa, cliente, escopo="openid")).status_code == 401


def test_token_invalido_ou_ausente_e_recusado(pessoa):
    assert _enviar("lixo").status_code == 401
    assert Navegador().post(f"/entrada/{CHAVE}/", data=b"{}", content_type="application/json").status_code == 401


def test_organizacao_indicada_so_vale_se_a_pessoa_for_membro(pessoa, cliente):
    token = _token(pessoa, cliente)
    dono = get_user_model().objects.create_user("dono", "dono@exemplo.com", "senha-forte-123")
    alheia = Organization.objects.create(name="Alheia", slug="alheia", org_type="team", owner=dono)
    assert _enviar(token, HTTP_X_ORGANIZACAO="alheia").status_code == 401
    Membership.objects.create(user=pessoa, organization=alheia, role=Membership.Role.GUEST)
    assert _enviar(token, HTTP_X_ORGANIZACAO="alheia").status_code == 401   # convidado não envia
    Membership.objects.filter(user=pessoa, organization=alheia).update(role=Membership.Role.MEMBER)
    with mock.patch("tests.extensao_teste.entrada.receber", return_value=(200, {})) as receber:
        assert _enviar(token, HTTP_X_ORGANIZACAO="alheia").status_code == 200
    assert receber.call_args.args[0].organization == alheia


def test_cors_so_para_origem_https_registrada_com_o_escopo(pessoa, cliente):
    token = _token(pessoa, cliente)
    ok = _enviar(token, HTTP_ORIGIN=ORIGEM)
    assert ok.headers["Access-Control-Allow-Origin"] == ORIGEM
    assert "Access-Control-Allow-Origin" not in _enviar(token, HTTP_ORIGIN="https://mal.exemplo").headers
    assert "Access-Control-Allow-Origin" not in _enviar(token, HTTP_ORIGIN="http://localhost:8080").headers


def test_preflight_so_para_origem_registrada(pessoa, cliente):
    web = Navegador()
    ok = web.options(f"/entrada/{CHAVE}/", HTTP_ORIGIN=ORIGEM, HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
                     HTTP_ACCESS_CONTROL_REQUEST_HEADERS="authorization,x-organizacao")
    assert ok.status_code == 204 and ok.headers["Access-Control-Allow-Origin"] == ORIGEM
    assert "authorization" in ok.headers["Access-Control-Allow-Headers"].lower()
    mal = web.options(f"/entrada/{CHAVE}/", HTTP_ORIGIN="https://mal.exemplo", HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST")
    assert "Access-Control-Allow-Origin" not in mal.headers
    assert web.options("/entrada/nao.existe/", HTTP_ORIGIN=ORIGEM).status_code == 404


def test_cliente_sem_o_escopo_nao_libera_cors_na_entrada(pessoa):
    call_command("oidc_cliente", "criar", "--usuario", "ana", "--nome", "Outro", "--redirect", RETORNO, "--origem", "https://outro.exemplo")
    resp = Navegador().options(f"/entrada/{CHAVE}/", HTTP_ORIGIN="https://outro.exemplo")
    assert "Access-Control-Allow-Origin" not in resp.headers
