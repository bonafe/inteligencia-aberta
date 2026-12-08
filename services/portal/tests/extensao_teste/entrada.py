"""Receptor de mentira para exercitar a porta de entrada de dispositivos (ADR 025)."""


def receber(token, corpo: bytes) -> tuple[int, dict]:
    return 200, {"result": "ok"}


def entregar(leitor, parametros: dict) -> tuple[int, dict]:
    return 200, {"usuario": leitor.user.username, "organizacao": leitor.organization.slug, "parametros": parametros}
