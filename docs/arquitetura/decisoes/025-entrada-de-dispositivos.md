# ADR 025 — Entrada de dispositivos

**Status:** aceita — 2026-12-04.

## Contexto

Aparelhos e programas de fora (o primeiro é o Overland, que envia a localização de um iPhone) precisam
entregar dados ao Inteligência Aberta. Não têm sessão de navegador, não renovam JWT e não devem guardar a
senha de ninguém. As extensões (ADR 022/023) não tinham como receber um envio assim sem implementar a
própria autenticação.

## Decisão

1. **`TokenDispositivo`** (`apps.accounts`): longa duração, revogável, preso a um usuário, uma organização e
   **uma** entrada. Só envia; não lê nada. Guarda-se apenas o SHA-256. Criar e revogar geram `AuditLog`. Vale
   enquanto o dono estiver ativo e for membro vigente (não convidado). Tela `/dispositivos/` e
   `manage.py token_dispositivo`.
2. **`Extensao.entradas`** (`Entrada(chave, rotulo, receber)`, API de extensões 6).
3. **Uma porta só:** `POST /entrada/<chave>/`. O núcleo autentica, limita o corpo (5 MB) e chama
   `receber(token, corpo) -> (status, dict)`. Exceção vira 503 (o aparelho reenvia); o diário de eventos leva
   só o tipo do erro, nunca o conteúdo.
4. **Contrato do receptor:** idempotente; só responde sucesso depois de gravar; guarda o corpo bruto no bucket
   `inteligencia-aberta-entrada`, de onde as projeções se refazem. Envios frequentes não viram artefatos.

## Consequências

- A porta fica exposta junto do portal; a proteção é o token (256 bits aleatórios). Não há limite de taxa.
- Quem tem o token pode enviar dados falsos em nome do dono, até ser revogado.
- Isto não é a API de sincronização para apps (leitura, edição, conflitos), que continua por desenhar.

## Emenda — 2026-12-05

Pelo ADR 024, a Localização (o primeiro receptor) vive no repositório de extensões (`ia_localizacao`), não no
núcleo. Aqui ficam a porta de entrada e os tokens. A porta `apps.extensoes.nucleo` ganhou `TokenDispositivo`,
`gravar_blob`, `apagar_blob`, `BUCKET_ENTRADA` e `hash_ni`, e o contrato passou à versão 7.

## Emenda — 2026-12-06

A porta também aceita o **token OIDC de uma pessoa** com o escopo `entrada:<chave>`, para apps (SPAs) que entram pelo
provedor da instância (ADR 029/030). O token de dispositivo continua igual e sem CORS.
