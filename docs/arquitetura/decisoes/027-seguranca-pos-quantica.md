# ADR 027 — Segurança pós-quântica

**Status:** proposta — 2026-12-04. Nada implementado.

## Contexto

Diagnóstico, medições e plano em [`docs/seguranca/pos-quantico.md`](../../seguranca/pos-quantico.md).

## Decisão proposta

1. **Só algoritmos NIST de bibliotecas consolidadas** (`cryptography`, OpenSSL 3.5, Go no Caddy): ML-KEM-768
   na troca híbrida, ML-DSA-65 nas assinaturas, AES-256-GCM em repouso. Sem liboqs em produção.
2. **O transporte pós-quântico fica no proxy**, não no código Python nem no JavaScript.
3. **Transporte entre nós primeiro.** Os pares passam a falar por TLS 1.3 híbrido, numa escuta separada
   da borda pública; a VPN continua, como segunda camada.
4. **Identidade não é a chave.** Identificador estável do nó e um registro assinado de chaves (entrada,
   rotação, revogação). O `did:key` Ed25519 atual segue válido como primeira chave.
5. **Assinatura dupla na transição:** envelope `v2` com Ed25519 e ML-DSA-65 independentes sobre os mesmos
   bytes, **ambas exigidas**. Não é um algoritmo composto; reavaliar quando houver padrão publicado.
6. **Certificado ML-DSA só entre nós** (controlamos os dois lados). Navegadores seguem com certificado
   convencional e troca híbrida.
7. **SHA-256 continua** como endereço de conteúdo (`ni:`); algoritmo novo entra identificado, sem recalcular
   o acervo.
8. **Agilidade pelo identificador:** toda chave, assinatura e cifrado carrega algoritmo e versão; a política
   lista o que aceita e falha fechada. Sem camada de abstração genérica antes do segundo algoritmo.

## Em aberto (decisão do dono do projeto)

- A regra de assinatura dupla (item 5) é aceitável diante do requisito de não criar combinações próprias?
- A ordem do plano (nós antes da PKI para pessoas) está certa?
- Quais ligações entre instâncias reais existem hoje e por qual VPN?
- SHA-256 (item 7) atende, apesar de a especificação priorizar SHA-384 ou maior?

## Consequências

Instâncias antigas rejeitam o envelope `v2`: a emissão em `v2` depende de o par declarar suporte, e no
perfil obrigatório não há volta ao `v1`. Cabeçalhos, certificados e pacotes ficam maiores.
