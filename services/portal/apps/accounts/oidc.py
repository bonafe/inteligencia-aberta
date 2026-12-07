"""Adaptador do provedor OIDC (ADR 029/030): os escopos de envio vêm das entradas das extensões."""

from allauth.idp.oidc.adapter import DefaultOIDCAdapter

from apps.extensoes import registro
from apps.extensoes.entrada_oidc import escopo_da_entrada


class OIDCAdapter(DefaultOIDCAdapter):
    def get_scope_choices(self):
        """`openid/profile/email` e, para cada entrada instalada, `entrada:<chave>` (só envia, nunca lê)."""
        base = super().get_scope_choices()
        return base + [(escopo_da_entrada(e.chave), f"Enviar dados de “{e.rotulo}” para a sua conta (só envia; não lê nada)")
                       for e in registro.entradas()]
