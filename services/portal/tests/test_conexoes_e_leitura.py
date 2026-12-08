"""Conexão durável dos apps (refresh rotativo, reuso, desconectar) e leitura por `ler:<chave>` (ADR 031)."""
from io import StringIO
from urllib.parse import parse_qs, urlparse

import pytest
from allauth.idp.oidc.models import Client, Token
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client as Navegador

from apps.accounts.models import ConexaoApp
from apps.accounts.services import finalizar_cadastro
from tests.test_accounts_oidc import ORIGEM, RETORNO, _autorizar, _trocar

CHAVE = "teste.entrada"
SENHA = "senha-forte-123"


@pytest.fixture(autouse=True)
def _limpar_cache():
    cache.clear()


@pytest.fixture
def pessoa(db):
    u = get_user_model().objects.create_user("ana", "ana@exemplo.com", SENHA, is_staff=True, is_superuser=True)
    finalizar_cadastro(u)
    return u


@pytest.fixture
def cliente(pessoa):
    out = StringIO()
    call_command("oidc_cliente", "criar", "--usuario", "ana", "--nome", "PlantaTerra", "--redirect", RETORNO,
                 "--origem", ORIGEM, "--entrada", CHAVE, "--ler", CHAVE, stdout=out)
    return Client.objects.get(pk=out.getvalue().strip())


def _conectar(pessoa, cliente, escopo=f"openid entrada:{CHAVE} ler:{CHAVE}") -> dict:
    web = Navegador()
    web.force_login(pessoa)
    resp = _autorizar(web, cliente, scope=escopo)
    codigo = parse_qs(urlparse(resp["Location"]).query)["code"][0]
    return _trocar(Navegador(), cliente, codigo).json()


def _renovar(cliente, refresh):
    return Navegador().post("/identity/o/api/token", {"grant_type": "refresh_token", "refresh_token": refresh,
                                                      "client_id": cliente.id})


def _ler(token, **parametros):
    return Navegador().get(f"/entrada/{CHAVE}/", parametros, HTTP_AUTHORIZATION=f"Bearer {token}", HTTP_ORIGIN=ORIGEM)


def test_renovacao_troca_o_refresh_e_mantem_uma_so_conexao(pessoa, cliente):
    dados = _conectar(pessoa, cliente)
    novo = _renovar(cliente, dados["refresh_token"])
    assert novo.status_code == 200
    assert novo.json()["refresh_token"] != dados["refresh_token"]
    assert _ler(novo.json()["access_token"]).status_code == 200
    assert ConexaoApp.objects.filter(user=pessoa).count() == 1


def test_refresh_antigo_reapresentado_derruba_a_conexao(pessoa, cliente):
    dados = _conectar(pessoa, cliente)
    novo = _renovar(cliente, dados["refresh_token"]).json()
    assert _renovar(cliente, dados["refresh_token"]).status_code >= 400
    assert _renovar(cliente, novo["refresh_token"]).status_code >= 400
    assert _ler(novo["access_token"]).status_code == 401
    assert not ConexaoApp.objects.filter(user=pessoa).exists()


def test_trocar_a_senha_derruba_os_apps(pessoa, cliente):
    dados = _conectar(pessoa, cliente)
    pessoa.set_password("outra-senha-forte-456")
    pessoa.save()
    assert _ler(dados["access_token"]).status_code == 401
    assert _renovar(cliente, dados["refresh_token"]).status_code >= 400


def test_desconectar_um_aparelho_nao_derruba_o_outro(pessoa, cliente):
    um, outro = _conectar(pessoa, cliente), _conectar(pessoa, cliente)
    web = Navegador()
    web.force_login(pessoa)
    assert web.get("/dispositivos/").content.decode().count('name="desconectar"') == 2
    primeira = ConexaoApp.objects.order_by("criada_em").first()
    web.post("/dispositivos/", {"desconectar": str(primeira.pk)})
    assert _ler(um["access_token"]).status_code == 401
    assert _ler(outro["access_token"]).status_code == 200


def test_sair_de_todos_os_dispositivos(pessoa, cliente):
    dados = _conectar(pessoa, cliente)
    outro_navegador, este = Navegador(), Navegador()
    outro_navegador.login(username="ana", password=SENHA)
    este.login(username="ana", password=SENHA)
    este.post("/dispositivos/", {"sair_de_tudo": "1"})
    assert _ler(dados["access_token"]).status_code == 401
    assert not Token.objects.filter(user=pessoa).exists()
    assert este.get("/dispositivos/").status_code == 200
    assert outro_navegador.get("/dispositivos/").status_code == 302


def test_so_a_conexao_da_propria_pessoa_se_desconecta(pessoa, cliente):
    _conectar(pessoa, cliente)
    intruso = get_user_model().objects.create_user("bia", "bia@exemplo.com", SENHA)
    finalizar_cadastro(intruso)
    web = Navegador()
    web.force_login(intruso)
    assert web.post("/dispositivos/", {"desconectar": str(ConexaoApp.objects.get().pk)}).status_code == 404


def test_leitura_exige_o_escopo_de_ler_e_responde_cors(pessoa, cliente):
    so_envia = _conectar(pessoa, cliente, escopo=f"openid entrada:{CHAVE}")["access_token"]
    assert _ler(so_envia).status_code == 401
    resp = _ler(_conectar(pessoa, cliente)["access_token"], depois="x")
    assert resp.status_code == 200
    assert resp.json()["usuario"] == "ana" and resp.json()["parametros"] == {"depois": "x"}
    assert resp["Access-Control-Allow-Origin"] == ORIGEM
    assert resp["Cache-Control"] == "no-store"


def test_recusa_do_token_tem_cors_so_para_a_origem_do_cliente(pessoa, cliente):
    """Sem o cabeçalho o app no navegador não distingue "foi desconectado" de "sem rede"."""
    def _pedir(origem):
        return Navegador().post("/identity/o/api/token", {"grant_type": "refresh_token", "refresh_token": "nao-existe",
                                "client_id": cliente.pk}, HTTP_ORIGIN=origem)

    origem = cliente.get_cors_origins()[0]
    assert _pedir(origem).status_code == 400
    assert _pedir(origem)["Access-Control-Allow-Origin"] == origem
    assert "Access-Control-Allow-Origin" not in _pedir("https://outro.exemplo")
