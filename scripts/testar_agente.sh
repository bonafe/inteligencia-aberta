#!/usr/bin/env sh
# Testes do agente (só biblioteca padrão).
cd "$(dirname "$0")/../services/agente" && PYTHONDONTWRITEBYTECODE=1 exec python3 -m unittest discover -s tests -t . "$@"
