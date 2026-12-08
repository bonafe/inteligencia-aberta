"""Adaptador do provedor OIDC (ADR 029/030): os escopos de envio vêm das entradas das extensões."""

from allauth.idp.oidc.adapter import DefaultOIDCAdapter

from apps.extensoes import registro
from apps.extensoes.entrada_oidc import escopo_da_entrada, escopo_de_leitura


class OIDCAdapter(DefaultOIDCAdapter):
    def get_scope_choices(self):
        """`openid/profile/email`; por entrada instalada, `entrada:<chave>` (envia) e, se ela entrega, `ler:<chave>`."""
        base = super().get_scope_choices()
        envio = [(escopo_da_entrada(e.chave), f"Enviar dados de “{e.rotulo}” para a sua conta")
                 for e in registro.entradas()]
        leitura = [(escopo_de_leitura(e.chave), f"Ler os seus dados de “{e.rotulo}” (só os deste aplicativo)")
                   for e in registro.entradas() if e.entregar]
        return base + envio + leitura
