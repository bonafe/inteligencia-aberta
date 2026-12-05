"""`python -m agente` serve o painel; `python -m agente aplicar <arquivo.json>` faz o mesmo sem cliques:

    {"instalacao": {"nome": "no-a", "acesso": "local", "agora": true},
     "recursos": {"agora": {"ligado": true, "variaveis": {"AGORA_SYNC_URL": "wss://…"}}, "iped": {"ligado": false}}}

`instalacao` só vale enquanto não há `.env` (aplicar de novo não a refaz).
"""

import json
import os
import sys
from pathlib import Path

from . import instalacao
from .instancia import Instancia, Recusado
from .seguranca import Acesso
from .web import criar_servidor


def aplicar(instancia: Instancia, arquivo: Path) -> int:
    try:
        documento = json.loads(arquivo.read_text(encoding="utf-8"))
        if "instalacao" in documento and not instancia.env.exists():
            variaveis, resumo = instalacao.planejar(instancia.maquina(), documento["instalacao"])
            instalacao.criar_env(instancia, variaveis)
            instancia.subir()
            print(f"instalado: {resumo['url']}")        # a senha, se houver, fica só no .env
        pedidos = documento.get("recursos", {})
        ativos = instancia.perfis_ativos()
        for chave, pedido in pedidos.items():
            if pedido["ligado"]:
                instancia.ligar(chave, pedido.get("variaveis"))
            elif chave in ativos:
                instancia.desligar(chave)
            print(f"{chave}: {'ligado' if pedido['ligado'] else 'desligado'}")
    except (Recusado, ValueError, KeyError, OSError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


def main() -> int:
    instancia = Instancia(Path(os.environ["IA_REPO"]), os.environ.get("AGENTE_PROJETO") or "inteligencia-aberta",
                          os.environ.get("AGENTE_MODO") or "producao",
                          dados=os.environ.get("AGENTE_DATA_DIR") or None)
    if sys.argv[1:2] == ["aplicar"] and len(sys.argv) == 3:
        return aplicar(instancia, Path(sys.argv[2]))
    acesso = Acesso(Path(os.environ.get("AGENTE_ESTADO", "/estado")))
    hosts = {"localhost", "127.0.0.1", "::1"}
    hosts |= {h.strip() for h in os.environ.get("AGENTE_HOSTS", "").split(",") if h.strip()}
    if (bind := os.environ.get("AGENTE_BIND_ADDR", "")) not in ("", "0.0.0.0"):
        hosts.add(bind)
    if acesso.codigo:
        print(f"Código de primeiro acesso: {acesso.codigo}", flush=True)
    criar_servidor(("0.0.0.0", 8010), instancia, acesso, hosts).serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
