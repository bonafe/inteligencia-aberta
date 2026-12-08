# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Comandos de desenvolvimento

```bash
# Subir todos os serviços (modo desenvolvimento com hot-reload)
docker compose -f docker-compose.yml -f docker-compose.override.yml up

# Subir em produção (background) — SEM o override de dev (que o compose carregaria
# sozinho sem -f). Host com domínio público: acrescentar --profile publico (Caddy).
# Detalhes, segredos e contrato para automação: docs/deploy.md
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build

# Migrations e admin (após subir)
docker compose exec portal python manage.py migrate
docker compose exec portal python manage.py createsuperuser
docker compose exec portal python manage.py shell

# Recriar apenas um serviço
docker compose up --build orchestrator

# Logs em tempo real
docker compose logs -f orchestrator

# Testes
docker compose exec portal python -m pytest tests/ -q

# Diagnóstico do pipeline (ver docs/componentes/observabilidade.md)
docker compose exec portal python manage.py reprocessar_captura <artifact_id|url> --forcar
docker compose exec portal python manage.py reprocessar_incompletos --criterio dom2parser --simular
docker compose exec portal python manage.py reconstruir_projecoes
```

Nó que também é do cluster (ex.: antares): `scripts/dev.sh up -d --build` (override de dev + `docker-compose.dev.local.yml`, portas só em `BIND_ADDR`), sobre os dados da instância — sem deploy a cada mudança. Migração a partir de `/opt` em `docs/deploy.md`.

O painel ao vivo do pipeline fica em `http://localhost:8000/eventos/`.

Não existe Makefile, CI/CD, linting ou pre-commit configurados. Ao adicionar linting, usar ruff. Os testes usam pytest + pytest-django (`services/portal/pytest.ini`, suíte em `services/portal/tests/`).

## Arquitetura de serviços

Três microserviços Python + workers de processamento:

| Serviço | Stack | Porta | Papel |
|---------|-------|-------|-------|
| `portal` | Django 5.0.6 | 8000 | Interface web, modelos de dados, admin, API interna |
| `orchestrator` | FastAPI + LangGraph | 8001 | Captura MHTML, grafo de investigação, motor de política |
| `mcp` | FastAPI + httpx | 8002 | Ferramentas externas (CNPJ, processos, notícias) |
| `worker` | Celery 5.4 | — | Executa tasks assíncronas do pipeline |
| `beat` | Celery Beat | — | Agenda tasks periódicas (catch-up scan a cada 2min) |
| `agora-sync` | Node (Yjs) | 8787 | Tempo real do Ultima Agora: documentos colaborativos, presença, papéis e chat. **Opcional** (`--profile agora`; ADR 014/016) |

Em produção só portal (8000) e orchestrator (8001) publicam porta, presas a `BIND_ADDR` (padrão `127.0.0.1`); MCP, Postgres, Redis, Qdrant e Garage (S3) ficam na rede interna. As portas 8002, 5432 e 3900 só são publicadas em dev (`docker-compose.override.yml`). O `agora-sync` (8787), quando ligado, também prende a porta a `BIND_ADDR`; atrás do Caddy o navegador entra por `/agora-sync/` e a porta nem precisa ser publicada (`/agora-sync/admin/*` é bloqueado no proxy).

Infraestrutura de suporte: PostgreSQL 16-alpine (5432), Qdrant v1.9.0 (6333), Garage (armazenamento S3, imagem própria em `infra/garage/`, `GARAGE_VERSION`; 3900; substituiu o MinIO — ADR 008), Ollama opcional por nó (profile `ollama`; Macs usam o nativo — ADR 009), Redis 7-alpine (6379 — banco 0 para o Celery, banco 1 para o channel layer do painel de eventos).

O `portal` roda sob **ASGI (daphne)**, não WSGI: o painel de eventos usa WebSocket. Em desenvolvimento, `manage.py runserver` já sobe em ASGI porque `daphne` é o primeiro item de `INSTALLED_APPS`.

**Fluxo de captura MHTML (funcional):**
```
Extensão Chrome → POST orchestrator:8001/api/v1/capture/mhtml
  → Garage/S3 (armazena MHTML bruto)
  → POST portal:8000/artifacts/api/v1/artefatos/  (Django ORM → signal)
  → Celery worker: extract_text_from_mhtml
  → Artifact(tipo=texto) + ArtifactLineage criados
```

**Fluxo de investigação:** `POST /investigar` no orchestrator → `policy_engine.check()` → grafo LangGraph (`planejador → coletor → redator`) → chamadas HTTP ao MCP → resposta em markdown. (Agentes ainda são stubs — Fase 0.)

## Estrutura de código crítica

**`services/orchestrator/policy_engine.py`** — motor de política determinístico (sem LLM). Define quatro níveis de classificação (`público`, `interno`, `restrito`, `confidencial`) com regras sobre uso de LLM externo e obrigatoriedade de auditoria. Toda decisão de acesso passa por aqui.

**`services/orchestrator/graph.py`** — grafo LangGraph com `InvestigationState` (TypedDict). Nós: `planejador`, `coletor`, `redator`. Os três agentes em `services/orchestrator/agents/` são stubs a implementar (Fase 0).

**`services/portal/apps/accounts/`** — multi-tenancy. `User` com UUID PK, `Organization` (INDIVIDUAL/TEAM/INSTITUTIONAL), `Membership` com papéis (OWNER/ADMIN/MEMBER/GUEST).

**Identidades de login** (ADR 028, `apps/accounts/{adapters,identidades,services}.py`, `config/identidades.py`, tela `/identidades/`) — django-allauth sob `/contas/`: vários e-mails verificados, entrar por código, provedores (Google, LinkedIn, Instagram, TikTok, só com as credenciais da própria instância no `.env`) e passkey, tudo na **mesma** conta. Nunca une contas sozinho por e-mail igual; `finalizar_cadastro`/`cadastro_permitido` valem para qualquer porta de entrada (senha, e-mail, provedor). `/entrar/` e `/registro/` seguem sendo as telas do portal. Provedores externos **não foram testados contra o provedor real**.

**Provedor OIDC** (ADR 029, `config/oidc.py`, `allauth.idp.oidc`, comando `oidc_cliente`) — a instância emite login para apps satélites (código de autorização com PKCE, clientes públicos, `openid profile email`); só liga com `OIDC_CHAVE_PRIVADA`; clientes só por comando (sem registro aberto), auditados. O token prova identidade e, com o escopo `entrada:<chave>` concedido, envia dados pela porta de entrada (ADR 030: `apps/extensoes/entrada_oidc.py`, `apps/accounts/oidc.py`; organização por `X-Organizacao`; CORS só para origem https registrada); ler é outro escopo (`ler:<chave>`, `GET` na mesma porta, só se a extensão declara `Entrada.entregar`); a conexão se renova por refresh rotativo e a pessoa a corta em `/dispositivos/` (ADR 031, `apps/accounts/conexoes.py`). O cliente vanilla de apps é `clients/js/entrada-cliente/` (copiado por `scripts/copiar_cliente_js.sh`; testes: `node --test`); testado com um app real só uma vez, no PlantaTerra, por HTTPS em ambiente de teste.

**Membros da organização** (`apps/accounts/membros.py`, view `membros`, rota `/membros/`) — dono/administrador adiciona uma pessoa **já cadastrada**, pelo nome de usuário, à organização e, opcionalmente, a um workspace do Agora. Sem convite por e-mail; nunca concede `owner`; não altera o papel de quem já é membro; o papel no workspace respeita o teto da organização. Antes disso a única via era o `/admin/`.

**`services/portal/apps/artifacts/`** — modelo de dados central.
- `models.py`: `Artifact` (tipos: pessoa/empresa/documento/processo/texto/fragmento), `ArtifactLineage` (rastreia pai→filho + transformação + processador), `AuditLog`, `Sharing`.
- `tasks.py`: `extract_text_from_mhtml` (Etapa 1 do pipeline), `scan_unprocessed_documents` (catch-up periódico via Beat).
- `signals.py`: `post_save` em `Artifact` dispara a task de extração automaticamente.
- `views.py`: `ArtefatoCreateAPIView` — endpoint interno `POST /artifacts/api/v1/artefatos/` usado pelo orchestrator para criar artefatos via ORM (necessário para o signal disparar).

**`services/portal/apps/events/`** — log de eventos e observabilidade (transversal aos três serviços).
- `models.py`: `PipelineEvent` (append-only, ordem total por `sequence`, correlação ponta a ponta, identidade do nó) e `PipelineRun` (projeção reconstruível, uma linha por captura).
- `emit.py`: `emit()` e o gerenciador de contexto `etapa()`. **Nunca levantam exceção** — observabilidade não pode derrubar o pipeline. Trunca payload em 8 KB e descarta chaves de conteúdo/segredo.
- `context.py`: `contextvars` de correlação — é o que permite instrumentar sem mudar assinatura de função.
- `celery_signals.py`: fila/início/fim/falha/retry de toda task, automático, propagando a correlação por header.
- `projecao.py`: `aplicar_evento()`, a única escrita em `PipelineRun`; usada tanto no caminho incremental quanto na reconstrução.
- `consumers.py`: WebSocket do painel; assina apenas os grupos das organizações do usuário.

**Pares** (`apps/cluster/pares.py`, `views_pares.py`; `Maquina` é o `Par`) — outras instâncias, por **convite com conferência da impressão digital** (sem confiar no primeiro contato); só pares `confirmado` entram no roteador de LLM. O tipo `proprio` é um **rótulo local que dá poder** sobre os modelos do Ollama: marcar exige confirmação e é auditado. Sem tela, para a automação: `manage.py par_identidade|par_convite|par_aceitar|par_confirmar|par_listar` (`management/commands/`, apoio em `_pares_cli.py`); aceitar e confirmar **exigem `--impressao-esperada`** e são idempotentes — nunca criar um caminho que confirme par sem conferir a impressão. Papéis só em `apps/accounts/permissoes.py` (`exige_admin`: OWNER/ADMIN). Canal assinado em `apps/federacao/canal.py` (`/federacao/*` é bloqueado no Caddy: VPN/LAN). Plano em `.claude/plans`/ADR de controle de instâncias.

**Controle das instâncias** (ADR 012) — `apps/federacao/canal.py` + `views_controle.py` (canal assinado `/federacao/controle/v1/`: `ping`, `estado`, comandos), `apps/cluster/pull.py` (cada instância **puxa** o estado dos pares próprios), `ollama_admin.py` (instalar/remover/listar o Ollama, só HTTP), `operacoes.py` (`OperacaoModeloOllama`: uma ativa por máquina+modelo; **máquina offline falha na hora**), `views_modelos.py` (a tela de `/cluster/`). Instalar roda no serviço `worker-ollama` (fila `ollama_admin`). **Nenhuma rota do canal repassa tráfego ao Ollama**, que segue sem autenticação e fechado. O papel que a origem afirma **não é verificável** pelo receptor: é o risco de "próprio".

**Motor de regras de replicação** (`apps/federacao/regras.py` puro, `politica.py` com o banco, model `RegraReplicacao`) — decide enviar/receber um objeto a/de um par: pisos não editáveis, regras com "negar vence" e negação por padrão; `tipo_objeto` é tipo de artefato ou tipo de dado de extensão, cujo piso sobe o nível (ADR 022). Usado pelo pacote offline (`apps/federacao/pacote.py`): exportar filtra no sentido *enviar*, importar no *receber*; a troca pela rede ainda não existe. Não toca o `policy_engine`. Regras padrão se desativam, não se apagam.

**Espaços** (`apps/federacao/espacos.py`, models `Space` e `EspacoArtefato`) — agrupam artefatos; um artefato pode estar em vários. Cada organização tem um **espaço padrão implícito, sem linha no banco** (ID derivado por `uuid5`). Por ora só estrutura: **não concedem acesso** (segue por organização) e não têm membros. Ver ADR 010/011.

**Alegações** (`apps/artifacts/alegacoes.py`, models `Claim` e `Evidence`) — o que uma fonte *diz*, separado do que o sistema *sabe*. Imutáveis, nascem sempre com evidência pelo serviço único `registrar_alegacao` (nunca criar `Claim` direto). Alegação **sem artefato** é a decisão de uma pessoa (ADR 022): `tenant` + `classificacao`, evidência `decisao` sem blob, e a decisão nova revisa a vigente (`revisa` entra na chave). Primeiro produtor: JSON-LD via `extractors/claims_extruct.py`, na etapa `extracao.alegacoes`. Ver ADR 010 e `docs/arquitetura/federacao.md`.

**Acervo pessoal** (`apps/artifacts/acervo.py`, comando `importar_acervo`, model `OrigemArquivo`, `Artifact.Type.FILE`) — guarda e cataloga arquivos (foto, vídeo, texto, livro, PDF, código): hash SHA-256 em streaming, blob no bucket `inteligencia-aberta-acervo` do Garage, um artefato `arquivo` por conteúdo, retomável sem reler, `.git` vira um artefato. Não dispara o pipeline de extração (o signal ignora o tipo). Fluxo B: `apps/forense/importacao.py` + `importar_caso_iped` trazem do IPED só o que um bookmark/consulta escolher (ADR 019); o IA recalcula o hash do original.

**Classificação por domínio** (`apps/artifacts/classificacao_dominio.py`, model `RegraClassificacaoDominio`) — regra "tudo de `dominio.com.br` nasce, no mínimo, nível X", aplicada na criação do artefato em `ArtefatoCreateAPIView`; só sobe o nível, casa por sufixo de rótulo, não reclassifica o existente. Não altera o `policy_engine`.

**Extensões de domínio** (ADR 022, `apps/extensoes/`) — um domínio (finanças, saúde, construção…) é uma app, **de fora deste repositório** (ADR 024), que aponta para um manifesto `Extensao` na `AppConfig` (`extensao = "apps.x.extensao.EXTENSAO"`): vocabulário próprio (`fin:`), tipos com piso de classificação, consumidores de schema de página, ações de leitura no visualizador, menu e rotas. **O núcleo nunca importa uma extensão** — descobre pelo `registro` (rotas em `config/urls.py`, menu por context processor, `SchemaPagina.consumidores`, prefixos aceitos por `registrar_alegacao`); `tests/test_arquitetura_extensoes.py` falha se o núcleo citar a extensão (módulo, namespace de URL ou prefixo de rota). A extração válida do parser de página chega à extensão por `Consumidor.ao_validar` (o núcleo chama, em `apps/extensoes/signals.py`, isolando falhas: evento `extensao.consumidor`); tipo com `eleva_fonte` sobe o documento de origem ao piso (`artifacts/elevacao.py`, único caminho para reclassificar um artefato existente: só sobe e grava `AuditLog`). Tirar a extensão de `INSTALLED_APPS` a desliga e o núcleo segue. O que a extensão faz, faz do lado dela (sinais e serviços públicos do núcleo). Referências `<prefixo>:<valor>` do vocabulário de uma extensão instalada são aceitas em sujeito e objeto. Cada `TipoDado` declara seus predicados e um **piso**: predicado de extensão não declarado é recusado por `registrar_alegacao`, a alegação nasce no mínimo no piso do tipo, `RegraReplicacao.tipo_objeto` só aceita tipo de artefato ou tipo de extensão (`politica.tipos_de_objeto`) e `politica.decidir` sobe o nível ao piso (sem tocar o `policy_engine`). **Este repositório é só o núcleo (ADR 024)**: domínio novo nunca entra em `apps/`; a extensão só importa do núcleo `apps.extensoes.nucleo` (a porta pública, nomes resolvidos na hora do uso) e `apps.extensoes.contrato`, e `test_arquitetura_extensoes.py` falha se importar outra coisa ou se viver em `apps/`. A suíte do núcleo roda com `config.settings.teste` (`--ds` no `pytest.ini`), que liga só `tests/extensao_teste` (vocabulário `tst:`). **Extensões de fora do repositório** (ADR 023): `EXTENSOES` no `.env` (entry point do grupo `inteligencia_aberta.extensoes` ou caminho de `AppConfig`; lido por `config/extensoes_externas.py`), manifesto com `requer_api`/`dependencias`, **fontes de ingestão** (`importar_fonte`), **etapas de processamento** por filtro de artefato novo (`apps/extensoes/tasks.py`, evento `extensao.etapa.<chave>`, `rodar_etapa --pendentes` por `versao` da etapa, `rodar_consumidor` para reentregar extrações já válidas; API 6 com a porta `nucleo`) e **agendamentos** do Beat, **componentes `ia-*`** (`PackUI`, registrados por `static/agora-ia/pack/extensions.js` a partir de `configuracao.packs`; precache dinâmico em `/agora/precache.json`) e **rotas de leitura** (`dominio_urls` → `/agora/api/v1/dominio/<nome>/`), exemplos em `services/portal/exemplos/`; só código confiável (roda no processo do portal). `llm_common.gerar_texto` **exige `classificacao`** e recusa provider externo para restrito/confidencial: toda chamada de LLM passa por ele.

**Gastos e Saúde** — extensões de domínio que **não vivem aqui** (ADR 024): repositório irmão `inteligencia-aberta-extensoes` (pacotes `ia_gastos`, `ia_saude`, `ia_localizacao`, `ia_nossotreino` (treinos, medidas e fotos do NossoTreino, com vínculo professor–aluno) e `ia_plantaterra`, que importa o backup do PlantaTerra como artefatos e leva os componentes dele ao Agora; *labels* Django `financeiro`, `saude` e `localizacao`; a Localização recebe o Overland pela entrada de dispositivos e depende dos Gastos), com seus testes (`scripts/testar.sh` de lá, no container do portal) e docs. Chegam à instância pela pasta `EXTENSOES_DIR` (padrão `./extensoes`, ignorada pelo git), montada só leitura em `/opt/ia-extensoes` (no `PYTHONPATH` do portal, workers, beat e bootstrap), e são ligadas por `EXTENSOES`. Mudança no núcleo que mexa num nome da porta `nucleo` quebra esse repositório: rode a suíte de lá também.

**Entrada de dispositivos** (ADR 025; também aceita o token OIDC de uma pessoa, ADR 030) — `POST /entrada/<chave>/` (`apps/extensoes/entrada.py`) é a porta única por onde aparelhos enviam dados: Bearer de `TokenDispositivo` (`apps/accounts/dispositivos.py`, tela `/dispositivos/`; só o hash é guardado, vale para uma entrada, só envia). A extensão declara `Entrada(chave, rotulo, receber)` (API 7) e não autentica nada. O receptor é idempotente, responde sucesso só depois de gravar e guarda o corpo bruto no bucket `inteligencia-aberta-entrada`. Quem recebe é uma extensão (a Localização, `ia_localizacao`, no repositório de extensões).

**Agente da instância** (`services/agente/`, `docker-compose.agente.yml`, ADR 026) — painel web que instala do zero (só sem `.env`, contêineres nem dados; `agente/instalacao.py`), liga, desliga, reinicia e mostra logs do que roda na máquina. É **o único com o socket do Docker**; o portal não tem acesso a ele. Catálogo fechado em `agente/recursos.py` (serviço ou profile novo do compose entra ali), argumentos sem shell, nunca `down -v`, segredo existente nunca trocado, só biblioteca padrão. Testes: `scripts/testar_agente.sh`. Falta: backup/guarda e máquinas remotas.

**Parser por tipo de página** (em construção; ver `docs/componentes/pipeline/extracao-adaptativa.md`, seção própria) — `SchemaPagina` (por família domínio + caminho, não pela impressão estrutural do `URLPatternCache`, que muda a cada captura; versionado, `rascunho` até revisão; vários aprovados por família, e na captura vale o que validar) é o schema **declarado** pelo LLM a partir de uma amostra (`extractors/schema_pagina.py`, task `gerar_schema_pagina`, `views_schema.py`); lista em `/artifacts/schemas/`, revisão em `/artifacts/schemas/<id>/` (prévia na amostra; aprovar é de dono/admin, só se validar, e diz qual aprovado substitui); o parser (`extractors/parser_pagina.py`) é dado: campos únicos pelo `dom2parser.parser.scalars`, listas ligadas ao registro verificado pelas colunas, validação por obrigatórios e conferências. Na captura, `extracao_pagina.extrair_com_parser` roda o parser aprovado do tipo (sem LLM) e grava `ExtracaoPagina` (`valido`/`invalido`/`erro`) e o evento `extracao.parser_pagina`; nunca levanta. Extração válida alimenta as extensões que a consomem (`SchemaPagina.consumidores`; ex.: Gastos). Não é o reuso removido em `c6d8d1c`: schema declarado e revisado, cada execução validada.

**`services/portal/apps/federacao/`** — base da federação entre instâncias (ADR 010; só a F0 existe, o resto é desenho em `docs/arquitetura/federacao.md`). `ChaveInstancia` guarda o par Ed25519 da instância com a privada cifrada; `did.py` e `chaves.py` geram o `did:key`, assinam e verificam. `Artifact.blob_hash` (RFC 6920, `ni:`) é a identidade de conteúdo do MHTML, calculada no orchestrator (`conteudo_hash.py`, com cópia em cada serviço). Fora de `apps/cluster` de propósito: cluster é confiança única, federação não.

**Implantação** (ver `docs/deploy.md` e `docs/arquitetura/decisoes/007-implantacao-por-instancia.md`; o Agora em tempo real é opcional e tem seção própria no `deploy.md`: `--profile agora`, `AGORA_SYNC_*`, `CHAT_RETENTION_DAYS`, `AGORA_OFFLINE_CACHE_NIVEL`):
- `docker-compose.prod.yml` — restart, portas em `BIND_ADDR`, serviço `bootstrap` (one-shot) e `caddy` (profile `publico`). `infra/caddy/Caddyfile` publica só o portal, `/api/v1/capture/*` e o WebSocket `/agora-sync/*` (sem o `/admin/`).
- `config/settings/production.py` — `TLS_MODE` (`proxy`|`none`), `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`; valida segredos na subida (`config/segredos.py`, com cópias em `orchestrator/` e `mcp/`).
- `config/health.py` — `/health` do portal (checa o banco); orchestrator e mcp têm o seu. Devolvem `INSTANCIA_NOME` e a versão: o commit do checkout, gravado na imagem no build (`/etc/ia-version`, a partir do `.git` passado como `additional_contexts`), sem variável de ambiente.
- `apps/accounts/management/commands/bootstrap_instancia.py` — migrations, buckets do Garage (S3) e superusuário inicial opcional (`DJANGO_SUPERUSER_*`), idempotente.
- Registro: `/registro/` é **aberto por padrão** (ADR 007, emenda de 2026-10-04): o primeiro cadastro vira o administrador, quem vem depois ganha uma organização só sua (isolamento por organização). Sem nenhum usuário, `/entrar/` vai direto ao cadastro. `REGISTRO_ABERTO=false` é o travão opcional (fecha após o primeiro usuário). `DJANGO_SUPERUSER_*` é opcional.

**`services/portal/config/celery.py`** — app Celery do projeto. `config/__init__.py` o exporta para que `celery -A config` funcione.

**Ferramentas do MCP** (`services/mcp/ferramentas.py`, `tools/`, ADR 023) — registro: cada ferramenta é um dicionário (`id`, `parametros`, `executar`, `classificacao_maxima`, `fonte`, `timeout_s`); `GET /ferramentas` e `POST /ferramentas/<id>` (`X-Mcp-Token`), contrato de `docs/componentes/mcp.md`. O MCP recusa dado mais restrito que a `classificacao_maxima` da ferramenta (sem classificação = `confidencial`); ferramenta que manda parâmetros para fora é `publico`. Plugins por `FERRAMENTAS_MCP` (entry point `inteligencia_aberta.ferramentas` ou módulo com `FERRAMENTAS`), só código confiável. Única funcional do projeto: `consultar_cnpj` (BrasilAPI); `processos.py` e `noticias.py` são stubs. O orchestrator fala com o MCP por `mcp_cliente.py` (`policy_engine.check` antes de sair; nunca levanta) e o coletor executa o plano por ele; `/api/v1/ferramentas*` (JWT). Testes: `scripts/testar_servicos.sh` (mcp e orchestrator).

**Chat com os modelos** (`apps/agora/views_llm.py`, componente `static/agora-ia/pack/ia-llm-chat/`, ADR 020) — lista os modelos das máquinas da organização e conversa com um deles; o histórico fica só no navegador, o prompt é só o que a pessoa digita (nenhum artefato entra, por isso não passa pelo `policy_engine`; **se passar a injetar contexto, tem de passar**) e só fala com o Ollama do cluster. Não confundir com o `ultima-chat` (chat entre pessoas, ADR 016).

**Ultima Agora** (`services/portal/apps/agora/`, ADR 013/014) — workspaces colaborativos. `acesso.py` calcula o **papel efetivo** (o papel na organização dá o teto; quem não é membro vigente não tem acesso), `sync.py` emite os tokens do `agora-sync` e avisa mudança de papel, `views_dominio.py` é a leitura de domínio dos componentes `ia-*` (isolada por organização; objeto sem acesso = 404). O front vive em `static/agora/` (**cópia** do projeto `ultima-agora`, gerada por `scripts/sincronizar_agora.sh`: não editar) e `static/agora-ia/` (host Django e pacote `ia-*`: este sim é do IA). Serviço de tempo real: `services/agora-sync/` (também cópia; profile `agora` do compose). Testes do front: `scripts/testar_agora_ia.sh`. **Chat** (ADR 016): vive no `agora-sync` (cópia em `services/agora-sync/`), não no Django; o portal só passa `me` ao abrir o documento (`django_host.js`). **Offline-first** (ADR 015): service worker em `/agora/sw.js`, `static/agora-ia/precache.json` (GERADO por `scripts/sincronizar_agora.sh`; o teste do front confere que está em dia), catálogo local e criação pendente em `django_host.js`, e a política de cache de dados em `offline_cache.js` (o teto é `AGORA_OFFLINE_CACHE_NIVEL`, o nível é escolha de cada pessoa em ⚙ Configurações, que também tem Sair e Limpar este dispositivo via `host.settings`; o que está acima do nível nunca é gravado).

## Convenções

- **Idioma:** domínio e nomes de negócio em português (agentes, campos, endpoints); infraestrutura e código técnico em inglês. Commits em português.
- **Python:** Python 3.12, async/await, type hints com Pydantic e TypedDict. UUIDs como PKs padrão.
- **Settings Django:** três ambientes em `services/portal/config/settings/` — `base.py`, `development.py`, `production.py`. Variável `DJANGO_SETTINGS_MODULE` controla qual usar.
- **Produção × dev:** produção é `-f docker-compose.yml -f docker-compose.prod.yml`; `docker compose up` sem `-f` carrega o override de dev (runserver, `--reload`, portas abertas). Segredos com valor `CHANGE_ME` ou vazio são recusados em produção.
- **Classificação de dados:** os quatro níveis do `policy_engine` (`público → confidencial`) determinam se LLM externo pode ser usado e se auditoria é exigida. Esse contrato não deve ser quebrado.

## Fase de desenvolvimento: compatibilidade com outras instâncias não é requisito (por ora)

O projeto ainda não está em produção e **o dono pode zerar tudo** (bancos, Garage, log) quando precisar. Enquanto ele não disser o contrário:

- **Não se preocupe com outras instâncias nem com dados já existentes.** Pode mudar formato de envelope, IDs, nomes de campo, schema e contratos entre serviços sem escrever migração de dados, backfill, camada de compatibilidade ou fallback para o formato antigo. Prefira o desenho certo a um caminho de transição.
- **Mesmo assim**, as migrations do Django continuam sendo geradas normalmente, e os serviços **da mesma instância** têm de continuar consistentes entre si (portal, orchestrator, mcp, worker).
- **Avise quando uma mudança invalidar dados existentes** (ex.: novo formato de hash ou de ID, campo obrigatório novo), numa linha no resumo, para o dono decidir se zera. Não trate isso como bloqueio nem peça confirmação antes de mudar.
- **Isto não afrouxa "O que nunca tocar"** (abaixo): `policy_engine`, `AuditLog`, UUIDs como PKs, níveis de classificação, `PipelineEvent` e a semântica de `status` seguem valendo — são contratos do próprio sistema, não de compatibilidade com terceiros.
- **Quando o dono disser que agora é preciso compatibilidade** com outras instâncias (por exemplo, antes do primeiro intercâmbio real da federação, ADR 010), esta seção deve ser removida ou revista, e as decisões "difíceis de reverter" do `docs/arquitetura/federacao.md` (seção 7) passam a valer como restrição de verdade.

## O que não pertence a este repositório: a sua rede e as suas máquinas

Este projeto é de qualquer pessoa que o implante. **Nada específico da rede do dono entra aqui:** nomes de hosts, IPs da tailnet, DIDs/impressões digitais, domínios, usuários de máquina, caminhos de home, segredos, e **provisionamento de host** (driver de GPU, toolkit de container, `systemd`/`launchd`, `pmset`, perfil de energia, `sudoers`). Isso vive na automação de quem implanta (para o dono: o repositório `../rede_papagaio`, roles Ansible). Aqui ficam só os padrões genéricos e sobrescrevíveis (compose, `.env.example`) e a documentação do **contrato** (`docs/deploy.md`: o que o projeto espera do host), nunca a receita de uma máquina específica.

- **Domínios também não entram** (ADR 024): finanças, saúde, perícia… são extensões, cada uma no seu repositório; aqui fica o núcleo e os `exemplos/` mínimos do contrato.
- Em dúvida se algo é do projeto ou da máquina, pergunte: "outra pessoa, num host diferente, precisaria disto?". Se não, é da rede.
- Em exemplos de documentação use nomes genéricos (`no-a`, `no-b`), não os nomes reais dos hosts.
- Se uma tarefa pedir mexer numa máquina (instalar pacote, ajustar energia, parear), faça pela automação do dono e deixe o repositório limpo; não deixe scripts de nó em `scripts/` por conveniência.

## Site público (`index.html`, `jornada.html`, `diario.html`, `sobre.html`)

O site é a vitrine e **não pode afirmar mais do que o código faz**. Ao mudar o status de algo (na página inicial, na jornada ou no diário): um item só entra em *Funciona hoje* quando existe e roda; o que tem só especificação ou esqueleto (hoje: agentes Planejador/Coletor/Redator, `buscar_processos`, `buscar_noticias`, chat, voz, grafo) fica em *Planejado* ou *Em construção*, com o limite dito na própria linha. Confira contra o código, não contra o nome de uma classe ou de um arquivo. As entradas do `diario.html` levam a assinatura do dono: escreva-as como **rascunho** (comentário `RASCUNHO`) e deixe a revisão para ele.

## O que nunca tocar

- **`policy_engine.py`** — é intencionalmente determinístico. Não adicionar lógica de LLM nem condições que dependam de heurísticas. Qualquer mudança nas regras de classificação impacta auditoria, compliance e multi-tenancy.
- **`AuditLog` (artifacts/models.py)** — o modelo de auditoria não deve ter campos removidos nem registro suprimido. Toda operação auditada deve sempre criar uma entrada.
- **UUIDs como PKs** — todos os modelos usam UUID. Não trocar por inteiros sequenciais.
- **Níveis de classificação** — os quatro valores (`público`, `interno`, `restrito`, `confidencial`) são contratos de API entre serviços. Renomear quebra o orchestrator, o portal e futuramente o RAG pipeline.
- **`PipelineEvent` (events/models.py)** — append-only como o `AuditLog`: nenhum processo faz `UPDATE` ou `DELETE`. Não é substituto do `AuditLog` (aquele é trilha de compliance, este é diário operacional) — não fundir os dois. E `emit()` jamais pode passar a propagar exceção: uma falha de observabilidade não pode quebrar uma captura.
- **Semântica de `status` nos eventos** — `vazio` ("rodou e não produziu") é distinto de `falhou` ("quebrou"). Essa distinção é a razão de ser do modelo; colapsá-la devolve o sistema ao estado em que um `NULL` no banco não dizia nada.

## Documentação de referência

A pasta `docs/` contém ~2 400 linhas de especificação:

- `docs/roadmap.md` — 6 fases; fase 0 (MVP local) ainda em implementação
- `docs/arquitetura/visao-geral.md` — visão de 5 camadas e fluxos de dados
- `docs/arquitetura/decisoes/` — 16 ADRs explicando escolhas de MCP, containers, LLM local, voz, log de eventos, cluster multi-máquina, implantação por instância, armazenamento S3 (Garage), Ollama como capacidade do nó, federação por log assinado (010), política de replicação (011), controle de instâncias pares (012), o Ultima Agora (013 camada de workspaces, 014 `agora-sync`, 015 offline-first, 016 chat), movimentos de contas (021), domínios como extensões (022), extensibilidade por plugins (023), o repositório como núcleo (024), entrada de dispositivos (025) e agente da instância (026)
- `docs/componentes/agentes/` — spec detalhada de cada agente (planejador, coletor, extrator, correlacionador, validador, analista, redator)
- `docs/seguranca/classificacao.md` — regras completas do motor de política
- `docs/arquitetura/federacao.md` — **proposta em discussão** (não implementada): federação entre instâncias, espaços, JSON-LD/PROV-O, identidade, roadmap e decisões pendentes
- `docs/componentes/observabilidade.md` — log de eventos, taxonomia de `stage`/`status`, painel e reprocessamento
- `docs/deploy.md` — implantação em produção: segredos, variáveis, HTTPS, Caddy, bootstrap, contrato para automação e o Ultima Agora em tempo real (profile `agora`)
- `docs/componentes/interfaces/agora.md` — o Ultima Agora: componentes `ia-*`, API, chat, offline e operação

Antes de implementar um agente ou ferramenta nova, ler a spec correspondente em `docs/`.
