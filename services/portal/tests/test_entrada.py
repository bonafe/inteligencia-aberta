"""Entrada de dispositivos (ADR 025): só o token vivo, do escopo certo, de quem ainda é membro."""
import pytest

from apps.accounts import dispositivos as D
from apps.accounts.models import Membership, Organization, TokenDispositivo, User
from apps.artifacts.models import AuditLog
from apps.extensoes import entrada, registro

pytestmark = pytest.mark.django_db
CHAVE = "localizacao.overland"


@pytest.fixture
def dono():
    user = User.objects.create_user(username="ana", password="x")
    org = Organization.objects.create(name="O", slug="o", org_type="individual", owner=user)
    Membership.objects.create(user=user, organization=org, role=Membership.Role.OWNER)
    return user, org


def _enviar(client, segredo, corpo=b'{"locations": []}', chave=CHAVE):
    cabecalhos = {"HTTP_AUTHORIZATION": f"Bearer {segredo}"} if segredo else {}
    return client.post(f"/entrada/{chave}/", corpo, content_type="application/json", **cabecalhos)


def test_criar_guarda_so_o_hash_e_audita(dono):
    token, segredo = D.criar(*dono, "telefone", CHAVE)
    assert segredo not in str(TokenDispositivo.objects.values().get(pk=token.pk))
    assert D.autenticar(segredo, CHAVE).pk == token.pk
    D.revogar(token, dono[0])
    assert D.autenticar(segredo, CHAVE) is None
    assert [a.operation for a in AuditLog.objects.order_by("timestamp")] == [
        "dispositivo.token_criado", "dispositivo.token_revogado"]


def test_recusas(client, dono, monkeypatch):
    assert registro.entrada(CHAVE)
    token, segredo = D.criar(*dono, "telefone", CHAVE)
    assert _enviar(client, None).status_code == 401
    assert _enviar(client, "iad_errado").status_code == 401
    assert _enviar(client, segredo, chave="nao.existe").status_code == 404
    assert D.autenticar(segredo, "outra.entrada") is None
    monkeypatch.setattr(entrada, "CORPO_MAXIMO", 10)
    assert _enviar(client, segredo).status_code == 413
    Membership.objects.all().delete()
    assert _enviar(client, segredo).status_code == 401


def test_convidado_nao_liga_aparelho(dono):
    Membership.objects.update(role=Membership.Role.GUEST)
    with pytest.raises(D.ErroDispositivo):
        D.criar(*dono, "telefone", CHAVE)


def test_tela_mostra_o_segredo_uma_vez(client, dono):
    client.force_login(dono[0])
    r = client.post("/dispositivos/", {"nome": "telefone", "escopo": CHAVE, "organizacao": dono[1].pk})
    assert r.status_code == 200 and "iad_" in r.content.decode() and f"/entrada/{CHAVE}/" in r.content.decode()
    assert "iad_" not in client.get("/dispositivos/").content.decode()


def test_nao_se_revoga_token_alheio(client, dono):
    token, segredo = D.criar(*dono, "telefone", CHAVE)
    client.force_login(User.objects.create_user(username="bia", password="x"))
    assert client.post("/dispositivos/", {"revogar": token.pk}).status_code == 404
    assert D.autenticar(segredo, CHAVE)
