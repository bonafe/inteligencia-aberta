"""`POST /entrada/<chave>/` (ADR 025): a porta única por onde aparelhos entregam dados às extensões.

Sem sessão e sem CSRF: quem autentica é o `TokenDispositivo` daquela chave, no cabeçalho
`Authorization: Bearer`. A extensão não vê credencial nem implementa autenticação.
"""

import logging

from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.utils.module_loading import import_string
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from apps.accounts import dispositivos
from apps.events.emit import emit

from . import registro

logger = logging.getLogger(__name__)
CORPO_MAXIMO = 5 * 1024 * 1024


@method_decorator(csrf_exempt, name="dispatch")
class EntradaView(View):
    def post(self, request, chave):
        entrada = registro.entrada(chave)
        if entrada is None:
            return JsonResponse({"error": "entrada desconhecida"}, status=404)
        esquema, _, segredo = request.headers.get("Authorization", "").partition(" ")
        token = dispositivos.autenticar(segredo.strip(), chave) if esquema.lower() == "bearer" else None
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
