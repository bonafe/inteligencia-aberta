#!/usr/bin/env bash
# Copia (ou confere) o cliente JS de entrada para o vendor/ de um app, de forma rastreável (P19).
# Uso: copiar_cliente_js.sh [--sem-commit] <destino>
#      copiar_cliente_js.sh --conferir <destino>
set -euo pipefail

raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
origem="clients/js/entrada-cliente"
arquivo="entrada_cliente.js"
modo=copiar
while [[ "${1:-}" == --* ]]; do
    case "$1" in
        --conferir) modo=conferir ;;
        --sem-commit) modo=sem-commit ;;
        *) echo "opção desconhecida: $1" >&2; exit 2 ;;
    esac
    shift
done
destino="${1:?uso: $0 [--conferir|--sem-commit] <destino>}"

versao="$(sed -n 's/^export const VERSION = "\(.*\)";/\1/p' "$raiz/$origem/$arquivo")"
commit="$(git -C "$raiz" log -1 --format=%h -- "$origem/$arquivo" 2>/dev/null || true)"
sujo="$(git -C "$raiz" status --porcelain -- "$origem" | wc -l)"

if [[ "$modo" == conferir ]]; then
    [[ -f "$destino/$arquivo" ]] || { echo "sem cópia em $destino" >&2; exit 1; }
    registrado="$(sed -n 's/^- Commit: `\([^`]*\)`.*/\1/p' "$destino/README.md")"
    sha_copia="$(sha256sum "$destino/$arquivo" | cut -d' ' -f1)"
    sha_readme="$(sed -n 's/^- sha256: `\(.*\)`/\1/p' "$destino/README.md")"
    [[ "$sha_copia" == "$sha_readme" ]] || { echo "A cópia foi editada aqui (sha256 não confere com o README). Corrija na origem." >&2; exit 1; }
    if [[ "$registrado" =~ ^[0-9a-f]+$ ]]; then
        git -C "$raiz" show "$registrado:$origem/$arquivo" | cmp -s - "$destino/$arquivo" || { echo "A cópia difere do commit registrado ($registrado)." >&2; exit 1; }
    fi
    if [[ -z "$(git -C "$raiz" status --porcelain -- "$origem")" ]] && ! cmp -s "$raiz/$origem/$arquivo" "$destino/$arquivo"; then
        echo "Cópia DESATUALIZADA: a origem mudou (registrado: $registrado, atual: $commit). Rode a cópia de novo." >&2; exit 1
    fi
    echo "Cópia em dia (versão $versao, commit ${registrado})."; exit 0
fi

if [[ "$sujo" != 0 && "$modo" != sem-commit ]]; then
    echo "A origem tem alterações não commitadas. Commite antes (a cópia precisa apontar para um commit) ou use --sem-commit." >&2
    exit 1
fi
[[ "$sujo" != 0 ]] && commit="sem commit (origem com alterações não commitadas)"

mkdir -p "$destino"
cp "$raiz/$origem/$arquivo" "$destino/$arquivo"
sha="$(sha256sum "$destino/$arquivo" | cut -d' ' -f1)"
cat > "$destino/README.md" <<README
# vendor/entrada-cliente

Cópia do cliente de entrada de dados (entrar por OpenID Connect com PKCE e enviar a um servidor configurado
pela pessoa). **Não edite:** a correção é feita na origem e a cópia é refeita.

- Origem: \`$origem/$arquivo\` do repositório Inteligência Aberta
- Commit: \`$commit\`
- Versão: $versao
- sha256: \`$sha\`
- Licença: MIT (a do repositório de origem)
- Conferir: \`scripts/copiar_cliente_js.sh --conferir <esta pasta>\`, na origem
- Contrato, códigos de erro e limites: README da origem (\`$origem/README.md\`)
README
echo "Copiado para $destino (versão $versao, commit $commit)."
