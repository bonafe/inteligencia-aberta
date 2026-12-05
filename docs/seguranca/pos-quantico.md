# Segurança pós-quântica: diagnóstico e plano

**Data:** 2026-12-04. **Código analisado:** `cb2e04a`. **Nenhum código foi alterado.**
Decisões propostas: [ADR 027](../arquitetura/decisoes/027-seguranca-pos-quantica.md).

"Medido" = testado em 2026-12-04 em contêiner ou no host de desenvolvimento, nunca numa instância em
produção. "Não verificado" = não presumir. A análise foi por busca e leitura dirigida dos módulos de
segurança, não linha a linha de todo o repositório.

## 1. Diagnóstico

O maior risco hoje (*Harvest Now, Decrypt Later*) não está no navegador, e sim **entre os nós**: o canal
da federação, o gateway de LLM e o Ollama falam HTTP, e a confidencialidade depende só da VPN. O canal
é **assinado, não cifrado**. O WireGuard troca chaves com X25519, que não é pós-quântico (eventual opção
pós-quântica da VPN em uso: não verificada).

Na borda pública, o Caddy da imagem atual já negocia `X25519MLKEM768` por padrão (medido).

## 2. Inventário criptográfico

| Uso | Onde | Mecanismo | Exposição quântica |
|---|---|---|---|
| Identidade da instância | `federacao/chaves.py`, `did.py` | Ed25519, `did:key` | falsificação futura |
| Canal entre pares | `federacao/canal.py` | assinatura Ed25519, nonce, janela, destino | falsificação; **sem cifra própria** |
| Envelope e pacote de federação | `federacao/envelope.py`, `pacote.py` | Ed25519, SHA-256, JSON canônico | falsificação; **zip sem cifra** |
| Enrolamento | `cluster/pares.py` | convite de uso único, impressão digital de 80 bits | depende de Ed25519 |
| Borda pública | `infra/caddy/Caddyfile` | TLS 1.3, certificado público | troca híbrida; certificado clássico (ECDSA no teste interno) |
| Segredos em campo | `infrastructure/crypto.py` | Fernet (AES-128-CBC + HMAC-SHA256) | baixa; não atende o requisito de 256 bits |
| Tokens | portal, orchestrator, `agora-sync` | JWT HS256 | baixa, com segredo forte |
| Serviço a serviço | MCP, ingestão, gateway LLM | token estático | baixa; vaza se o transporte for aberto |
| Conteúdo | `conteudo_hash.py`, `acervo.py` | SHA-256 | baixa |
| Impressão estrutural | `extractors/detector.py` | MD5 | uso não é de segurança |
| Rede interna | compose | HTTP, Redis sem TLS, S3 `secure=False` | rede do Docker |
| Dados em repouso | Postgres, Garage, Qdrant, Redis | **nenhuma cifra da aplicação** | quem lê o disco lê tudo |
| Senhas | Django | hasher padrão | baixa |

Saídas para terceiros (Anthropic, BrasilAPI) dependem do que o outro lado negocia; não medido.

## 3. Medições

| Teste | Resultado |
|---|---|
| `caddy:2-alpine` | Caddy 2.11.6, Go 1.26.8 |
| Handshake padrão com Caddy (`tls internal`) | `X25519MLKEM768`; cliente só com X25519 também é aceito |
| `tls { curves x25519mlkem768 }` | cliente só com X25519 é **recusado** (alerta 40) |
| Cifra | AES-128-GCM por padrão; AES-256-GCM se o cliente só oferecer essa |
| `python:3.12-slim` | Python 3.12.15, OpenSSL 3.5.7 |
| mTLS TLS 1.3 com CA e certificados ML-DSA-65 em Python | funciona; certificado folha com 5523 bytes (DER) |
| Python 3.12, grupo TLS negociado | a API `ssl` não o informa |
| `cryptography` 51.0.1 | ML-DSA-65: assinatura 3309 bytes, pública 1952 bytes |
| `node:24-alpine` | Node 24.23.0, OpenSSL 3.5.9 (handshake não testado) |
| Host de desenvolvimento | OpenSSL 3.5.5, com ML-KEM, ML-DSA e SLH-DSA |

Consequências:

- Não é preciso atualizar OpenSSL, nem usar liboqs/Open Quantum Safe.
- AES-256-GCM **não** é imposto pela configuração do Caddy (Go não permite escolher cifras do TLS 1.3).
- Python não serve para informar nem exigir o grupo por conexão: isso tem de ficar no proxy ou na
  configuração do OpenSSL (esta última não testada).

## 4. Matriz de compatibilidade

Nenhum navegador ou aparelho foi testado. A tabela vem de documentação.

| Cliente | Troca `X25519MLKEM768` | Certificado ML-DSA de CA privada |
|---|---|---|
| Chrome desktop | 131+ | 150+ segundo fonte secundária; confirmar |
| Edge | 131+ | não verificado |
| Firefox desktop / Android | 132+ / 145+ | sem suporte encontrado (fonte única) |
| Chrome Android | não verificado por versão | não verificado |
| Safari e apps no iOS/macOS | sistemas versão 26 | não verificado |
| Chrome no iOS | esperado seguir o iOS; testar | não verificado |

- ML-KEM não implica ML-DSA.
- Para a web pública, o Chrome planeja *Merkle Tree Certificates*, não X.509 com ML-DSA.
- Go 1.27 suporta ML-DSA em TLS e X.509; o Caddy em uso é Go 1.26. Suporte do Caddy: não verificado.
- `draft-ietf-tls-mldsa-06` ainda não é RFC.

Fontes: [Apple](https://support.apple.com/en-us/122756),
[Go 1.27](https://go.dev/doc/go1.27),
[draft ML-DSA no TLS](https://datatracker.ietf.org/doc/draft-ietf-tls-mldsa/),
[Cloudflare, suporte a PQC](https://developers.cloudflare.com/ssl/post-quantum-cryptography/pqc-support/index.md),
[Chrome CQRP](https://googlechrome.github.io/chromerootprogram/cqrp/testing/),
[ML-DSA, estado](https://h2security.io/secure/ml-dsa-certificates/).

## 5. Componentes

**Reaproveitar:** `canal.py` (anti-replay, destino assinado, resposta assinada), o enrolamento sem
confiança no primeiro contato, `envelope.py` (já versionado e com `must_understand`), `ChaveInstancia`
(já tem estados), o motor de regras de replicação, `AuditLog`, o Caddy e `manage.py par_*`.

**Modificar:**

| Componente | Por quê |
|---|---|
| `did.py`, `Maquina.did`, `ChaveInstancia.did` | só Ed25519; `max_length=100` não comporta chave ML-DSA codificada |
| `envelope.py` | só aceita prefixo `ed25519:` e o conjunto exato de campos: precisa de `v=2` |
| `canal.py` | algoritmo implícito; falta identificá-lo e versionar (`ia-ctrl-v2`); testar o limite de cabeçalho com assinatura de ~4,4 KB em base64 |
| `chaves.py` | não há rotação nem registro de continuidade |
| `endpoints.py` | permite HTTP em rede privada; o perfil obrigatório tem de recusar |
| `infrastructure/crypto.py` | Fernet, e chave derivada de `SECRET_KEY` na ausência de `FIELD_ENCRYPTION_KEY` |
| compose e Caddyfile | tags flutuantes; não há escuta TLS para os pares (`/federacao/*` e `/v1/*` são bloqueados no proxy, de propósito) |

**Não existe ainda:** PKI, descoberta de nós, identidade de usuário com chave própria, cifra de dados,
tela de segurança. A replicação automática também não: o motor de regras não está ligado a envio.

## 6. Bibliotecas

| Biblioteca | Versão | Uso |
|---|---|---|
| `cryptography` | fixar `==51.0.1` (hoje `>=42.0`) | ML-DSA, ML-KEM, X.509 |
| OpenSSL (imagem Debian) | 3.5.x | TLS e mTLS |
| Caddy | fixar 2.11.6 por digest | borda e escuta dos pares |

Não usar liboqs em produção. HPKE pós-quântico para cifrar a um destinatário: verificar estado do padrão
e da biblioteca antes da fase 5.

## 7. Modelo de ameaças

| Ameaça | Hoje | Resposta |
|---|---|---|
| Captura agora, decifra depois | alta entre nós | fase 1 |
| Intermediário entre pares | assinatura impede alteração, não leitura | fase 1 |
| Replay | nonce, janela e destino | manter |
| Downgrade | sem política | fases 1 e 6 |
| Roubo da chave da instância | assina por todos os usuários; sem rotação | fase 2 |
| Comprometimento de CA privada | não há CA | raiz fora dos nós, `nameConstraints`, validade curta |
| Personificação de nó | enrolamento com impressão digital | manter; ampliar a impressão para 128 bits ou mais |
| Replicação não autorizada | negação por padrão (não ligada) | aplicar ao ligar o envio |
| Vazamento de backup ou pacote | texto claro | fase 5 |
| Gateway comprometido | vê tudo o que termina nele | não dar chaves de dados a quem só encaminha |
| Adulteração de histórico | eventos assinados e encadeados | contra-assinar o histórico com ML-DSA (fase 3) |
| Dependências | `>=`, tags flutuantes | fixar versões e digests |
| Dispositivo final comprometido | fora do alcance da PQC | documentar |

## 8. Plano incremental

A ordem difere da proposta original: o transporte entre nós vem antes da PKI para pessoas, porque é onde
há captura útil hoje. Assinatura não sofre captura retroativa.

| Fase | Entrega | Pronto quando |
|---|---|---|
| 0 | Fixar versões; teste que registra o grupo negociado em cada ligação | teste reproduzível no repositório |
| 1 | Borda com política `compatibilidade`/`híbrido`/`obrigatório`; escuta TLS híbrida entre pares | cliente clássico recusado no obrigatório; par sem HTTP |
| 2 | Identidade estável do nó separada das chaves; rotação e revogação; canal `v2` | rotacionar sem novo enrolamento |
| 3 | Envelope `v2` com ML-DSA-65; contra-assinatura do histórico | adulteração detectada; `v1` ainda verifica |
| 4 | CA privada por instalação (raiz offline, intermediária no nó) e mTLS ML-DSA entre pares | emissão, renovação e revogação testadas |
| 5 | AES-256-GCM em campos e pacotes; envelope encryption para o destinatário | pacote ilegível fora do destino |
| 6 | Tela de segurança por camada; interoperabilidade e desempenho | critérios 1 a 13 com teste ou limite declarado |

Certificados ML-DSA **para navegadores** ficam como modo experimental até haver teste em aparelhos.

## 9. Testes

- Handshake por ligação com `openssl s_client` (grupo, cifra, tipo de assinatura), incluindo a recusa.
- Vetores do FIPS 203/204 pela biblioteca; compatibilidade de envelopes `v1`.
- Duas instâncias: enrolamento, rotação, revogação, downgrade forçado, replay.
- Roteiro manual por navegador e aparelho da seção 4.
- Em máquina de 1 GiB: memória, CPU, tempo de handshake e bytes transmitidos (nada medido ainda).
- Regressão: suítes do portal, `agora-sync`, MCP e orchestrator.

## 10. Riscos e limitações

- Perfil `obrigatório` na borda corta clientes antigos e talvez a extensão ou integrações.
- Raiz privada instalada num aparelho é um poder grande; nem toda plataforma respeita restrições de nome.
- Chaves no servidor continuam fazendo da instância a raiz de confiança (ADR 010).
- Cifra de ponta a ponta conflita com extração, busca e agentes; fica fora até haver decisão por tipo de dado.
- Revogar não recolhe cópias já decifradas.
