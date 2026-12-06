"""Identidades de login: quais provedores externos esta instância oferece (ADR 028).

Cada instância registra o **próprio** aplicativo no provedor e põe `<PROVEDOR>_CLIENT_ID` e
`<PROVEDOR>_SECRET` no `.env`. Sem as duas, o provedor nem entra em `INSTALLED_APPS`: não aparece
na tela de entrada e a rota dele não existe. Nada de credencial no repositório.
"""

# id do provedor no allauth → (prefixo das variáveis, rótulo, pacote do provedor)
PROVEDORES = {
    "google": ("GOOGLE", "Google", "allauth.socialaccount.providers.google"),
    "linkedin_oauth2": ("LINKEDIN", "LinkedIn", "allauth.socialaccount.providers.linkedin_oauth2"),
    "instagram": ("INSTAGRAM", "Instagram", "allauth.socialaccount.providers.instagram"),
    "tiktok": ("TIKTOK", "TikTok", "allauth.socialaccount.providers.tiktok"),
}


def provedores_configurados(env) -> dict:
    """`{id: {"APPS": [...]}}` só dos provedores com client id **e** segredo preenchidos."""
    configurados = {}
    for pid, (prefixo, _rotulo, _pacote) in PROVEDORES.items():
        client_id = (env.get(f"{prefixo}_CLIENT_ID") or "").strip()
        segredo = (env.get(f"{prefixo}_SECRET") or "").strip()
        if client_id and segredo:
            configurados[pid] = {"APPS": [{"client_id": client_id, "secret": segredo, "key": ""}]}
    return configurados


def apps_dos_provedores(configurados: dict) -> list[str]:
    return [PROVEDORES[pid][2] for pid in configurados]


def rotulo(pid: str) -> str:
    return PROVEDORES.get(pid, (None, pid.replace("_oauth2", "").title(), None))[1]
