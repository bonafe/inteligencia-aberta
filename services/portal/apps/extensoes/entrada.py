"""`POST /entrada/<chave>/` (ADR 025): a porta única por onde aparelhos entregam dados às extensões.

Sem sessão e sem CSRF: quem autentica é o `TokenDispositivo` daquela chave, no cabeçalho
`Authorization: Bearer`. A extensão não vê credencial nem implementa autenticação.

Também aceita o token OIDC de uma pessoa com o escopo `entrada:<chave>` (ADR 030), com CORS só para as
origens https dos aplicativos registrados.
"""

import logging

from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.utils.module_loading import import_string
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from apps.accounts import dispositivos
from apps.events.emit import emit

from . import entrada_oidc, registro

logger = logging.getLogger(__name__)
CORPO_MAXIMO = 5 * 1024 * 1024


@method_decorator(csrf_exempt, name="dispatch")
class EntradaView(View):
    def _cors(self, request, chave, resposta):
        origem = request.headers.get("Origin", "")
        if origem and entrada_oidc.origem_permitida(origem, chave):
            resposta["Access-Control-Allow-Origin"] = origem
            resposta["Vary"] = "Origin"
        return resposta

    def options(self, request, chave):
        """Pré-voo do navegador: só responde às origens registradas para esta entrada."""
        resposta = JsonResponse({}, status=204 if registro.entrada(chave) else 404)
        if registro.entrada(chave) and "Access-Control-Allow-Origin" in self._cors(request, chave, resposta):
            resposta["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
            resposta["Access-Control-Allow-Headers"] = "Authorization, Content-Type, X-Organizacao"
            resposta["Access-Control-Max-Age"] = "600"
        return resposta

    def get(self, request, chave):
        """Leitura pelo app (ADR 031): só token OIDC com `ler:<chave>`, nunca o de dispositivo."""
        return self._cors(request, chave, self._entregar(request, chave))

    def _entregar(self, request, chave):
        entrada = registro.entrada(chave)
        if entrada is None or not entrada.entregar:
            return JsonResponse({"error": "esta entrada não oferece leitura"}, status=404)
        esquema, _, segredo = request.headers.get("Authorization", "").partition(" ")
        leitor = None
        if esquema.lower() == "bearer" and not segredo.strip().startswith(dispositivos.PREFIXO):
            leitor = entrada_oidc.autenticar(request, chave, leitura=True)
        if leitor is None:
            return JsonResponse({"error": "token ausente, inválido ou revogado"}, status=401)
        status, resposta = import_string(entrada.entregar)(leitor, request.GET.dict())
        resposta = JsonResponse(resposta, status=status)
        resposta["Cache-Control"] = "no-store"
        return resposta

    def post(self, request, chave):
        return self._cors(request, chave, self._receber(request, chave))

    def _receber(self, request, chave):
        entrada = registro.entrada(chave)
        if entrada is None:
            return JsonResponse({"error": "entrada desconhecida"}, status=404)
        esquema, _, segredo = request.headers.get("Authorization", "").partition(" ")
        segredo = segredo.strip()
        token = None
        if esquema.lower() == "bearer":
            if segredo.startswith(dispositivos.PREFIXO):
                token = dispositivos.autenticar(segredo, chave)
            else:
                token = entrada_oidc.autenticar(request, chave)
        if token is None:
            return JsonResponse({"error": "token ausente, inválido ou revogado"}, status=401)
        corpo = request.read(CORPO_MAXIMO + 1)
        if len(corpo) > CORPO_MAXIMO:
            return JsonResponse({"error": "corpo grande demais"}, status=413)
        try:
            status, resposta = import_string(entrada.receber)(token, corpo)
        except Exception as erro:
            # Só o tipo do erro: a mensagem pode trazer conteúdo do que foi enviado.
            logger.exception("falha na entrada %s", chave)
            emit(f"extensao.entrada.{chave}", "falhou", source="portal", tenant_id=token.organization_id,
                 user_id=token.user_id, error=type(erro).__name__)
            return JsonResponse({"error": "falha ao gravar; envie de novo"}, status=503)
        return JsonResponse(resposta, status=status)
