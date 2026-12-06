"""Identidades (ADR 028): várias formas de provar quem é, na mesma conta.

O cadastro social é exercitado com um `SocialLogin` montado à mão (sem rede): o que se testa é o que
o projeto decide — quem pode se cadastrar, o que o novo usuário recebe, e que nada se funde sozinho.
"""
import re

import pytest
from allauth.account.middleware import AccountMiddleware
from allauth.account.models import EmailAddress
from allauth.socialaccount.helpers import complete_social_login
from allauth.socialaccount.models import SocialAccount, SocialLogin
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.sessions.middleware import SessionMiddleware
from django.core import mail
from django.test import RequestFactory, override_settings

from apps.accounts.identidades import formas_de_entrar, listar, mascarar_email
from apps.accounts.models import Membership, Organization, User
from apps.artifacts.models import AuditLog
from config.identidades import apps_dos_provedores, provedores_configurados

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _limpar_limitador_de_taxa():
    """O allauth limita pedidos de código/e-mail pelo cache (Redis): sem limpar, um teste herda o limite do anterior."""
    from django.core.cache import cache

    cache.clear()

SENHA = "Senha-forte-123"


def _dados(nome, email=None):
    return {"username": nome, "email": email or f"{nome}@x.com", "password1": SENHA, "password2": SENHA}


def _provedor(request):
    from allauth.socialaccount.adapter import get_adapter

    return get_adapter().get_provider(request, "google")


def _login_social(uid, email, verificado=True, usuario=""):
    """Simula a volta do provedor: devolve (resposta, request)."""
    request = RequestFactory().get("/contas/google/login/callback/")
    SessionMiddleware(lambda r: None).process_request(request)
    MessageMiddleware(lambda r: None).process_request(request)
    request.session.save()
    request.user = AnonymousUser()
    conta = SocialAccount(provider="google", uid=uid, extra_data={"email": email})
    sociallogin = SocialLogin(
        user=User(username=usuario, email=email), account=conta, provider=_provedor(request),
        email_addresses=[EmailAddress(email=email, verified=verificado, primary=True)],
    )
    resposta = AccountMiddleware(lambda r: complete_social_login(r, sociallogin))(request)
    return resposta, request


# ── cadastro por e-mail ─────────────────────────────────────────────────────

def test_cadastro_por_senha_cria_o_email_como_identidade_nao_verificada_e_envia_o_link(client):
    assert client.post("/registro/", _dados("ana")).status_code == 302
    ana = User.objects.get(username="ana")
    email = EmailAddress.objects.get(user=ana)
    assert email.email == "ana@x.com" and email.primary and not email.verified
    assert len(mail.outbox) == 1 and "ana@x.com" in mail.outbox[0].to


def test_o_link_do_e_mail_verifica_a_identidade_e_fica_na_trilha_de_auditoria(client):
    client.post("/registro/", _dados("ana"))
    link = re.search(r"https?://\S+/contas/confirm-email/\S+/", mail.outbox[0].body).group(0)
    client.post(link.split("testserver")[-1])                           # confirma (POST) na própria instância
    assert EmailAddress.objects.get(user__username="ana").verified
    op = AuditLog.objects.filter(operation="identidade.email_confirmado").get()
    assert op.metadata["email"] == "a***@x.com"                         # nunca o e-mail inteiro na trilha


def test_a_trilha_nunca_guarda_o_e_mail_por_inteiro():
    assert mascarar_email("maria@exemplo.com") == "m***@exemplo.com" and mascarar_email("") == "***"


def test_a_tela_de_entrada_oferece_o_codigo_por_e_mail_e_o_cadastro_so_os_provedores_configurados(client):
    User.objects.create_user(username="alguem", password=SENHA)
    html = client.get("/entrar/").content.decode()
    assert "código enviado ao e-mail" in html and "Entrar com Google" in html
    assert "Instagram" not in html and "TikTok" not in html          # sem credencial, nem aparecem


def test_o_login_por_codigo_so_funciona_com_e_mail_verificado(client):
    ana = User.objects.create_user(username="ana", email="ana@x.com", password=SENHA)
    EmailAddress.objects.create(user=ana, email="ana@x.com", primary=True, verified=True)
    resp = client.post("/contas/login/code/", {"email": "ana@x.com"})
    assert resp.status_code == 302 and len(mail.outbox) == 1
    codigo = re.search(r"\b([A-Z0-9]{4}-[A-Z0-9]{4})\b", mail.outbox[0].body).group(1)
    resp = client.post("/contas/login/code/confirm/", {"code": codigo})
    assert resp.status_code == 302 and client.get("/").status_code == 200   # entrou


def test_codigo_de_entrada_nao_e_enviado_a_e_mail_nao_verificado(client):
    """Sem isso, quem cadastra o e-mail alheio (cadastro aberto) receberia a pessoa na própria conta."""
    ana = User.objects.create_user(username="ana", email="ana@x.com", password=SENHA)
    EmailAddress.objects.create(user=ana, email="ana@x.com", primary=True, verified=False)
    client.post("/contas/login/code/", {"email": "ana@x.com"})
    # Só o aviso "conta desconhecida" (a resposta é a mesma de um e-mail que não existe); nenhum código.
    assert not [m for m in mail.outbox if re.search(r"\b[A-Z0-9]{4}-[A-Z0-9]{4}\b", m.body)]


# ── cadastro por provedor ───────────────────────────────────────────────────

def test_cadastro_por_provedor_cria_usuario_organizacao_e_o_primeiro_vira_administrador():
    resposta, _ = _login_social("g-1", "bia@gmail.test")
    assert resposta.status_code == 302
    bia = User.objects.get(email="bia@gmail.test")
    assert bia.is_superuser and bia.is_staff                          # primeiro da instância
    assert Membership.objects.filter(user=bia, role="owner").exists()
    assert Organization.objects.filter(owner=bia, org_type="individual").exists()
    assert SocialAccount.objects.filter(user=bia, provider="google", uid="g-1").exists()
    assert EmailAddress.objects.get(user=bia).verified               # o provedor garantiu o e-mail
    assert AuditLog.objects.filter(operation="identidade.provedor_conectado", user=bia).exists()


def test_o_segundo_usuario_por_provedor_nao_vira_administrador():
    User.objects.create_user(username="dono", password=SENHA)
    _login_social("g-2", "caio@gmail.test")
    caio = User.objects.get(email="caio@gmail.test")
    assert not caio.is_superuser and Membership.objects.filter(user=caio).exists()


def test_registro_fechado_tambem_fecha_o_cadastro_por_provedor():
    User.objects.create_user(username="dono", password=SENHA)
    with override_settings(REGISTRO_ABERTO=False):
        resposta, _ = _login_social("g-3", "duda@gmail.test")
    assert not User.objects.filter(email="duda@gmail.test").exists()
    assert not SocialAccount.objects.filter(uid="g-3").exists()


def test_provedor_nao_une_conta_por_e_mail_igual():
    dono = User.objects.create_user(username="eva", email="eva@x.com", password=SENHA)
    EmailAddress.objects.create(user=dono, email="eva@x.com", primary=True, verified=True)
    _login_social("g-4", "eva@x.com")
    assert not SocialAccount.objects.filter(user=dono).exists()      # não entrou na conta da Eva
    assert not SocialAccount.objects.filter(uid="g-4").exists()


def test_o_cadastro_por_provedor_nao_trava_com_nomes_repetidos():
    User.objects.create_user(username="fim", password=SENHA)
    Organization.objects.create(name="x", slug="fim", org_type="individual", owner=User.objects.get(username="fim"))
    outro = User.objects.create_user(username="fim2", password=SENHA)
    from apps.accounts.services import criar_organizacao_individual

    outro.username = "fim"                                            # mesmo slug de uma organização existente
    org = criar_organizacao_individual(outro)
    assert org.slug == "fim-2"


# ── juntar identidades à mesma conta ────────────────────────────────────────

def test_a_tela_de_identidades_lista_tudo_e_pede_outra_forma_quando_ha_so_uma(client):
    client.post("/registro/", _dados("gil"))
    html = client.get("/identidades/").content.decode()
    assert "gil@x.com" in html and "não verificado" in html
    gil = User.objects.get(username="gil")
    assert formas_de_entrar(gil) == 1                                # só a senha (e-mail não verificado não conta)


def test_formas_de_entrar_conta_senha_provedor_passkey_e_email_verificado():
    u = User.objects.create_user(username="hana", password=SENHA)
    assert formas_de_entrar(u) == 1
    EmailAddress.objects.create(user=u, email="h@x.com", primary=True, verified=True)
    SocialAccount.objects.create(user=u, provider="google", uid="g-9")
    assert formas_de_entrar(u) == 3
    u2 = User.objects.create(username="ines")                        # sem senha utilizável
    u2.set_unusable_password(); u2.save()
    SocialAccount.objects.create(user=u2, provider="google", uid="g-10")
    assert listar(u2)["tem_senha"] is False and formas_de_entrar(u2) == 1


def test_provedor_so_entra_na_instancia_com_client_id_e_segredo():
    assert provedores_configurados({}) == {}
    assert provedores_configurados({"GOOGLE_CLIENT_ID": "a"}) == {}
    cfg = provedores_configurados({"GOOGLE_CLIENT_ID": "a", "GOOGLE_SECRET": "b", "TIKTOK_CLIENT_ID": "c"})
    assert list(cfg) == ["google"] and apps_dos_provedores(cfg) == ["allauth.socialaccount.providers.google"]


def test_conectar_um_provedor_a_conta_logada_vincula_sem_criar_outro_usuario(client):
    client.post("/registro/", _dados("jo"))
    jo = User.objects.get(username="jo")
    request = RequestFactory().get("/")
    SessionMiddleware(lambda r: None).process_request(request)
    MessageMiddleware(lambda r: None).process_request(request)
    request.session.save()
    request.user = jo
    conta = SocialAccount(provider="google", uid="g-jo", extra_data={})
    sl = SocialLogin(user=jo, account=conta, provider=_provedor(request), email_addresses=[])
    sl.connect(request, jo)
    assert SocialAccount.objects.filter(user=jo, uid="g-jo").exists()
    assert User.objects.count() == 1                                  # o mesmo usuário, mais uma identidade


# ── a gestão pede prova de novo ─────────────────────────────────────────────

def test_gerir_e_mails_exige_autenticar_de_novo(client):
    client.post("/registro/", _dados("kai"))
    resp = client.post("/contas/email/", {"action_add": "", "email": "kai2@x.com"})
    assert resp.status_code == 302 and "reauthenticate" in resp["Location"]
    assert not EmailAddress.objects.filter(email="kai2@x.com").exists()


def test_a_rota_de_entrada_do_allauth_cai_nas_telas_do_portal(client):
    User.objects.create_user(username="alguem", password=SENHA)
    assert client.get("/contas/login/")["Location"] == "/entrar/"
    assert client.get("/contas/signup/")["Location"] == "/registro/"


def test_as_telas_do_allauth_abrem_dentro_do_layout_do_portal(client):
    client.post("/registro/", _dados("lia"))
    for url in ("/identidades/", "/contas/email/", "/contas/3rdparty/", "/contas/password/set/",
                "/contas/2fa/", "/contas/login/code/"):
        resp = client.get(url, follow=True)
        assert resp.status_code == 200, url
        assert "Inteligência Aberta" in resp.content.decode(), url      # herdou o base.html do portal


def test_a_tela_de_entrada_mostra_passkey(client):
    User.objects.create_user(username="alguem", password=SENHA)
    html = client.get("/entrar/").content.decode()
    assert 'id="passkey_login"' in html and 'id="mfa_login"' in html
