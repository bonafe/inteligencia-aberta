"""Provedor OpenID Connect da instância (ADR 029): a chave que assina os tokens.

A instância é o próprio emissor: só liga o provedor se tiver `OIDC_CHAVE_PRIVADA` (PEM, RSA ou EC)
no `.env`. Sem a chave, o `allauth.idp.oidc` nem entra em `INSTALLED_APPS` e as rotas não existem.
Nada de chave no repositório; cada instância gera a sua (docs/deploy.md).
"""


def chave_privada(env) -> str:
    """PEM do `.env`. Aceita `\\n` escrito como texto, porque `.env` não tem várias linhas."""
    return (env.get("OIDC_CHAVE_PRIVADA") or "").strip().replace("\\n", "\n")
