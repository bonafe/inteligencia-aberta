"""Receptor de mentira para exercitar a porta de entrada de dispositivos (ADR 025)."""


def receber(token, corpo: bytes) -> tuple[int, dict]:
    return 200, {"result": "ok"}
