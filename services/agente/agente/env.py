"""Leitura e escrita do `.env`, mexendo só nas linhas pedidas. Escreve no próprio arquivo (preserva dono
e permissão) e nunca troca um segredo que já tem valor."""

import re
from pathlib import Path


def ler(caminho: Path) -> dict[str, str]:
    valores = {}
    if not caminho.exists():
        return valores
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$", linha)
        if not m:
            continue
        valor = m.group(2).strip()
        if len(valor) > 1 and valor[0] in "\"'" and valor[0] in valor[1:]:
            valor = valor[1:valor.index(valor[0], 1)]
        else:
            valor = re.split(r"\s+#", valor)[0].strip()
        valores[m.group(1)] = valor
    return valores


def gravar(caminho: Path, mudancas: dict[str, str]) -> None:
    if any(c in v for v in mudancas.values() for c in "\n\r\"'$\\`"):
        raise ValueError("caractere não permitido num valor do .env")
    linhas = caminho.read_text(encoding="utf-8").splitlines()
    feitas = set()
    for i, linha in enumerate(linhas):
        nome = linha.split("=", 1)[0].strip()
        if "=" in linha and nome in mudancas:
            linhas[i] = f'{nome}="{mudancas[nome]}"'
            feitas.add(nome)
    linhas += [f'{n}="{v}"' for n, v in mudancas.items() if n not in feitas]
    caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def segredo_vazio(valor: str | None) -> bool:
    return not valor or valor.startswith("CHANGE_ME")
