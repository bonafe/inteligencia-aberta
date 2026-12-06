"""Pontos de ligação do django-allauth com as regras da instância (ADR 028)."""

from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter

from .services import cadastro_permitido


class ContaAdapter(DefaultAccountAdapter):
    def is_open_for_signup(self, request):
        return cadastro_permitido()


class ContaSocialAdapter(DefaultSocialAccountAdapter):
    def is_open_for_signup(self, request, sociallogin):
        # Sem isto, `REGISTRO_ABERTO=false` fecharia só o formulário e deixaria o cadastro por
        # provedor aberto.
        return cadastro_permitido()
