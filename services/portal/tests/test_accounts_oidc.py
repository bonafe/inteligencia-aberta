"""A instância como provedor OpenID Connect (ADR 029): código de autorização com PKCE."""
import base64
import hashlib
import re
from io import StringIO
from urllib.parse import parse_qs, urlparse

import pytest
from allauth.idp.oidc.models import Client
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client as Navegador

from apps.artifacts.models import AuditLog

RETORNO = "https://app.exemplo/callback.html"
ORIGEM = "https://app.exemplo"
VERIFICADOR = "v" * 50


@pytest.fixture(autouse=True)
def _limpar_cache():
    cache.clear()


@pytest.fixture
def admin(db):
    return get_user_model().objects.create_user("ana", "ana@exemplo.com", "senha-forte-123", is_staff=True, is_superuser=True)


@pytest.fixture
def cliente(admin):
    out = StringIO()
    call_command("oidc_cliente", "criar", "--usuario", "ana", "--nome", "PlantaTerra",
                 "--redirect", RETORNO, "--origem", ORIGEM, stdout=out)
    return Client.objects.get(pk=out.getvalue().strip())


def _desafio():
    return base64.urlsafe_b64encode(hashlib.sha256(VERIFICADOR.encode()).digest()).rstrip(b"=").decode()


def _parametros(cliente, **extra):
    p = {"response_type": "code", "client_id": cliente.id, "redirect_uri": RETORNO,
         "scope": "openid profile email", "state": "xyz", "code_challenge": _desafio(),
         "code_challenge_method": "S256"}
    p.update(extra)
    return p


def _autorizar(web, cliente, **extra):
    """Abre a tela de consentimento e concede; devolve a URL de retorno."""
    p = _parametros(cliente, **extra)
    tela = web.get("/identity/o/authorize", p)
    assert tela.status_code == 200
    assert "PlantaTerra" in tela.content.decode()
    campo = re.search(r'name="request"[^>]*value="([^"]+)"', tela.content.decode()) or \
        re.search(r'value="([^"]+)"[^>]*name="request"', tela.content.decode())
    import html
    resp = web.post("/identity/o/authorize?" + "&".join(f"{k}={v}" for k, v in p.items()),
                    {"request": html.unescape(campo.group(1)), "scopes": ["openid", "profile", "email"], "action": "grant"})
    return resp


def _trocar(web, cliente, codigo, verificador=VERIFICADOR):
    return web.post("/identity/o/api/token", {
        "grant_type": "authorization_code", "code": codigo, "redirect_uri": RETORNO,
        "client_id": cliente.id, "code_verifier": verificador})


def test_descoberta_e_chaves_publicas_sem_login(db):
    web = Navegador()
    conf = web.get("/.well-known/openid-configuration")
    assert conf.status_code == 200
    dados = conf.json()
    assert dados["authorization_endpoint"].endswith("/identity/o/authorize")
    assert web.get("/.well-known/jwks.json").json()["keys"]


def test_fluxo_completo_com_pkce(cliente, admin):
    web = Navegador()
    web.force_login(admin)
    resp = _autorizar(web, cliente)
    assert resp.status_code == 302 and resp["Location"].startswith(RETORNO)
    consulta = parse_qs(urlparse(resp["Location"]).query)
    assert consulta["state"] == ["xyz"]
    token = _trocar(Navegador(), cliente, consulta["code"][0])
    assert token.status_code == 200, token.content
    corpo = token.json()
    assert "id_token" in corpo and "access_token" in corpo
    # O cliente não tem a concessão refresh_token: mesmo que o servidor devolva um, ele não renova.
    renovar = Navegador().post("/identity/o/api/token", {
        "grant_type": "refresh_token", "refresh_token": corpo.get("refresh_token", "x"), "client_id": cliente.id})
    assert renovar.status_code == 400
    info = Navegador().get("/identity/o/api/userinfo", HTTP_AUTHORIZATION=f"Bearer {corpo['access_token']}")
    assert info.status_code == 200
    assert info.json()["sub"]


def test_sem_pkce_ou_com_verificador_errado_nao_troca(cliente, admin):
    web = Navegador()
    web.force_login(admin)
    sem = web.get("/identity/o/authorize", {k: v for k, v in _parametros(cliente).items() if not k.startswith("code_")})
    assert sem.status_code == 302 and "error=" in sem["Location"]   # PKCE é obrigatório
    consulta = parse_qs(urlparse(_autorizar(web, cliente)["Location"]).query)
    assert _trocar(Navegador(), cliente, consulta["code"][0], verificador="outro" * 12).status_code == 400


def test_redirect_nao_registrado_e_recusado(cliente, admin):
    web = Navegador()
    web.force_login(admin)
    resp = web.get("/identity/o/authorize", _parametros(cliente, redirect_uri="https://mal.exemplo/cb"))
    assert resp.status_code != 302 or not resp["Location"].startswith("https://mal.exemplo")


def test_quem_nao_entrou_vai_ao_login_do_portal_com_a_consulta_inteira(cliente):
    resp = Navegador().get("/identity/o/authorize", _parametros(cliente))
    assert resp.status_code == 302
    assert resp["Location"].startswith("/entrar/")
    assert "client_id" in resp["Location"] and "code_challenge" in resp["Location"]


def test_negar_o_consentimento_volta_com_erro(cliente, admin):
    web = Navegador()
    web.force_login(admin)
    p = _parametros(cliente)
    tela = web.get("/identity/o/authorize", p).content.decode()
    import html
    req = html.unescape(re.search(r'name="request"[^>]*value="([^"]+)"', tela).group(1)
                        if 'name="request"' in tela and re.search(r'name="request"[^>]*value="([^"]+)"', tela)
                        else re.search(r'value="([^"]+)"[^>]*name="request"', tela).group(1))
    resp = web.post("/identity/o/authorize?" + "&".join(f"{k}={v}" for k, v in p.items()), {"request": req, "action": "deny"})
    assert "error=access_denied" in resp["Location"]


def test_cors_so_para_a_origem_do_cliente(cliente, admin):
    web = Navegador()
    web.force_login(admin)
    consulta = parse_qs(urlparse(_autorizar(web, cliente)["Location"]).query)
    ok = Navegador().post("/identity/o/api/token", {
        "grant_type": "authorization_code", "code": consulta["code"][0], "redirect_uri": RETORNO,
        "client_id": cliente.id, "code_verifier": VERIFICADOR}, HTTP_ORIGIN=ORIGEM)
    assert ok.headers.get("Access-Control-Allow-Origin") == ORIGEM
    mal = Navegador().options("/identity/o/api/token", HTTP_ORIGIN="https://mal.exemplo",
                              HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST")
    assert mal.headers.get("Access-Control-Allow-Origin") != "https://mal.exemplo"


def test_comando_cria_publico_audita_e_exige_admin(cliente, admin):
    assert cliente.type == Client.Type.PUBLIC and cliente.owner == admin
    assert not cliente.skip_consent
    assert cliente.get_scopes() == ["openid", "profile", "email"]
    assert AuditLog.objects.filter(operation="identidade.cliente_oidc_criado", user=admin).exists()
    get_user_model().objects.create_user("beto", "b@exemplo.com", "senha-forte-123")
    with pytest.raises(CommandError):
        call_command("oidc_cliente", "criar", "--usuario", "beto", "--nome", "X", "--redirect", RETORNO)
    with pytest.raises(CommandError):
        call_command("oidc_cliente", "criar", "--usuario", "ana", "--nome", "X", "--redirect", "http://inseguro.exemplo/cb")


def test_origem_http_e_recusada_porque_o_provedor_nao_libera_cors(admin):
    with pytest.raises(CommandError, match="https"):
        call_command("oidc_cliente", "criar", "--usuario", "ana", "--nome", "X",
                     "--redirect", "http://localhost:8080/cb", "--origem", "http://localhost:8080")


def test_remover_cliente(cliente):
    call_command("oidc_cliente", "remover", "--id", cliente.id)
    assert not Client.objects.filter(pk=cliente.pk).exists()
    assert AuditLog.objects.filter(operation="identidade.cliente_oidc_removido").exists()


def test_sem_chave_o_provedor_nao_existe():
    from config.oidc import chave_privada
    assert chave_privada({}) == ""
    assert chave_privada({"OIDC_CHAVE_PRIVADA": "-----BEGIN-----\\nabc\\n-----END-----"}).count("\n") == 2
