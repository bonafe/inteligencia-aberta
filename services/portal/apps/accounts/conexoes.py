"""Apps conectados (ADR 031): a conexão durável de um aparelho e como derrubá-la.

Um app em que a pessoa entrou pelo provedor OIDC recebe um *refresh token*, trocado a cada renovação.
Aqui se registra, por concessão (um login num aparelho), de que app e de que navegador ela é, para a
pessoa ver e desconectar. Se um refresh token **já trocado** reaparece, alguém tem uma cópia dele: a
conexão inteira cai. Os tokens em si são do django-allauth, que os guarda só em hash e já os invalida
quando a senha muda.
"""

from allauth.idp.oidc.adapter import get_adapter
from allauth.idp.oidc.models import Client, Token
from allauth.idp.oidc.views import token as token_do_allauth
from django.contrib.sessions.models import Session
from django.db import transaction
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from .identidades import auditar
from .models import ConexaoApp

#: Quantos refresh tokens antigos de uma conexão se reconhecem como reuso.
USADOS_GUARDADOS = 200


def _apagar_tokens(conexao: ConexaoApp) -> None:
    Token.objects.filter(user=conexao.user, client_id=conexao.cliente_id, data__grant_id=conexao.grant_id).delete()


def desconectar(conexao: ConexaoApp, motivo: str = "pela pessoa") -> None:
    _apagar_tokens(conexao)
    auditar(conexao.user, "app_desconectado", cliente=conexao.cliente_nome, motivo=motivo)
    conexao.delete()


def sair_de_tudo(user, sessao_atual: str | None = None) -> None:
    """Desconecta todos os apps e encerra as outras sessões do portal. Não revoga tokens de dispositivo."""
    Token.objects.filter(user=user).delete()
    ConexaoApp.objects.filter(user=user).delete()
    for sessao in Session.objects.filter(expire_date__gt=timezone.now()).iterator():
        if sessao.session_key != sessao_atual and sessao.get_decoded().get("_auth_user_id") == str(user.pk):
            sessao.delete()
    auditar(user, "saiu_de_todos_os_dispositivos")


def listar(user) -> list[dict]:
    """As conexões que ainda têm refresh token válido; as mortas são apagadas."""
    saida = []
    for conexao in ConexaoApp.objects.filter(user=user).order_by("-usada_em"):
        rt = Token.objects.filter(user=user, type=Token.Type.REFRESH_TOKEN, data__grant_id=conexao.grant_id).first()
        if rt is None or not rt.is_valid():
            conexao.delete()
            continue
        escopos = rt.get_scopes()
        pode = [verbo for verbo, prefixo in (("enviar", "entrada:"), ("ler", "ler:"))
                if any(e.startswith(prefixo) for e in escopos)]
        saida.append({"conexao": conexao, "escopos": escopos, "pode": " e ".join(pode) or "só identificar você"})
    return saida


@csrf_exempt
def token(request):
    """O endpoint de token do allauth, com o registro da conexão e a detecção de reuso."""
    usado = ""
    if request.method == "POST" and request.POST.get("grant_type") == "refresh_token" and request.POST.get("refresh_token"):
        usado = get_adapter().hash_token(request.POST["refresh_token"])
        reuso = ConexaoApp.objects.filter(usados__contains=[usado]).first()
        if reuso is not None:
            with transaction.atomic():
                desconectar(reuso, motivo="refresh token antigo reapresentado")
    resposta = token_do_allauth(request)
    if request.method == "POST" and resposta.status_code == 200:
        _registrar(request, resposta, usado)
    elif request.method == "POST":
        _cors_na_recusa(request, resposta)
    return resposta


def _cors_na_recusa(request, resposta) -> None:
    """O allauth recusa sem CORS: o navegador esconde a resposta e o app toma uma conexão revogada por falta
    de rede. Só a origem registrada para o próprio cliente recebe o cabeçalho."""
    origem = request.headers.get("Origin", "")
    cliente = Client.objects.filter(pk=request.POST.get("client_id", "")).first() if origem else None
    if cliente is not None and origem in cliente.get_cors_origins():
        resposta["Access-Control-Allow-Origin"] = origem
        resposta["Vary"] = "Origin"


def _registrar(request, resposta, usado: str) -> None:
    import json

    novo = json.loads(resposta.content).get("refresh_token")
    if not novo:
        return
    rt = Token.objects.filter(type=Token.Type.REFRESH_TOKEN, hash=get_adapter().hash_token(novo)).select_related("client").first()
    grant = rt.get_grant_id() if rt else None
    cliente: Client | None = rt.client if rt else None
    if not grant or cliente is None or rt.user_id is None or Client.GrantType.REFRESH_TOKEN not in cliente.get_grant_types():
        return
    conexao, criada = ConexaoApp.objects.get_or_create(grant_id=grant, defaults={
        "user_id": rt.user_id, "cliente_id": cliente.pk, "cliente_nome": cliente.name,
        "agente": request.headers.get("User-Agent", "")[:200]})
    if usado:
        conexao.usados = [*conexao.usados, usado][-USADOS_GUARDADOS:]
    conexao.usada_em = timezone.now()
    conexao.save()
    if criada:
        auditar(conexao.user, "app_conectado", cliente=cliente.name)
