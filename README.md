# Inteligência Aberta

> Agentes de IA a serviço de cada cidadão — transformando dados públicos e privados em inteligência acionável, rastreável e ética.

[![Status](https://img.shields.io/badge/status-em%20desenvolvimento-yellow)](https://github.com/bonafe/inteligencia-aberta)
[![Licença](https://img.shields.io/badge/licença-AGPL--3.0-blue)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)

---

## Manifesto

A inteligência não pode ser privilégio.

Durante séculos, ter acesso a boas informações, assessoria jurídica, acompanhamento financeiro, orientação médica e suporte para lidar com a burocracia do Estado foi algo reservado a quem podia pagar. O cidadão comum navegou sozinho por sistemas opacos, formulários incompreensíveis e decisões que afetam sua vida sem que ninguém ao seu lado soubesse explicá-las direito.

A IA muda isso — ou deveria mudar.

Acreditamos que cada cidadão tem o direito a um agente inteligente trabalhando para ele. Um agente que entenda sua linguagem, conheça seu contexto, guarde sua história com segurança e o ajude a tomar decisões melhores sobre saúde, finanças, impostos, direitos e tudo mais que compõe uma vida em sociedade. Não uma ferramenta para especialistas. Uma extensão da capacidade humana, acessível a qualquer pessoa.

---

Agir com inteligência é diferente de ser inteligente.

Inteligência não é um traço fixo — é uma capacidade que depende de acesso. Acesso a informação confiável, a contexto relevante, a tempo para analisar, a alguém que explique o que está em jogo. Quando esses recursos existem, qualquer pessoa toma decisões melhores. Quando não existem, até os mais capazes ficam às escuras.

É por isso que a desigualdade de informação é tão grave quanto a desigualdade de renda. Saber o que assinar antes de assinar. Entender o que o médico disse antes de decidir. Compreender o que um contrato implica antes de fechar negócio. Essas capacidades definem o que uma pessoa consegue proteger — seus direitos, sua saúde, seu dinheiro, seu tempo.

Agentes de IA e modelos de linguagem mudam essa equação. Pela primeira vez, é possível ter acesso a um sistema que lê um documento complexo e o explica em linguagem simples, que encontra conexões entre informações dispersas, que responde perguntas específicas sobre situações reais — sem custo de consultoria, sem fila de espera, sem precisar saber de antemão qual especialista consultar.

Não é magia. É processamento de linguagem aplicado ao que sempre fez diferença: transformar dados brutos em compreensão, e compreensão em ação.

---

Governos têm o dever de garantir esse acesso. Assim como o Estado provê educação, saúde e infraestrutura, deve prover acesso a modelos de linguagem e agentes inteligentes como serviço público. Excluir alguém dessa tecnologia é aprofundar a desigualdade em sua forma mais perversa — a desigualdade de capacidade de entender e agir sobre o próprio mundo.

Este projeto nasce dessa convicção.

---

## O que significa "Aberta"

O nome carrega mais de uma camada — e todas são intencionais.

**Fontes abertas** é a origem técnica: dados públicos, APIs governamentais, notícias, documentos de acesso livre. É o significado mais imediato, herdado do OSINT.

**Software aberto** é o modelo de distribuição: licença AGPL-3.0, repositório público, sem caixa preta. Qualquer cidadão, prefeitura ou governo pode auditar, adaptar e redistribuir. Quem modificar e oferecer como serviço pela rede também abre o código.

**Acesso aberto** é o compromisso de interface: voz, linguagem natural, sem exigência de letramento digital. Aberto para o idoso, para quem tem deficiência visual, para o empreendedor que nunca usou uma API.

**Inteligência livre** é a dimensão mais política — e a mais honesta. No espírito do software livre (*free as in freedom*, não apenas *free as in free beer*), a proposta é que a capacidade de análise e de decisão informada não seja reservada a quem pode pagar por advogado, contador ou consultor. Inteligência como liberdade. Inteligência como direito.

As quatro dimensões coexistem e se reforçam. Cada audiência — técnica, política, cidadã — encontra um significado legítimo no mesmo nome.

---

## Visão

O **Inteligência Aberta** é uma plataforma de agentes de IA construída para devolver poder de análise e ação ao cidadão. Começa com fontes abertas — OSINT — mas vai além: o usuário pode trazer seus próprios dados sigilosos, e o sistema os guarda com segurança, nunca os expondo sem autorização explícita.

A plataforma deve ser acessível a qualquer pessoa. Isso significa que a interface não pode exigir conhecimento técnico. Conversa em linguagem natural é o padrão. Voz é um caminho natural para quem prefere falar a digitar — e essa interface, entregue como um container especializado, é parte integral da arquitetura, não um recurso secundário.

### Onde queremos chegar

- Um cidadão consegue entender sua declaração de imposto de renda conversando com o agente em voz.
- Uma pessoa idosa pergunta ao agente sobre seus direitos previdenciários e recebe uma resposta clara, no seu vocabulário.
- Um empreendedor de baixa renda obtém análise financeira do seu negócio que antes custaria uma consultoria.
- Um morador de periferia entende e acompanha processos judiciais que afetam sua comunidade.
- Dados sensíveis do usuário — documentos, contratos, histórico médico — ficam sob sua posse e controle, compartilhados apenas quando e com quem ele decidir.

Esse é o horizonte. A arquitetura técnica descrita abaixo é o caminho para chegar lá.

---

## Princípios Fundamentais

| Princípio | Descrição |
|---|---|
| **Inteligência como direito** | Todo cidadão merece um agente trabalhando para ele, independente de renda, escolaridade ou habilidade tecnológica. |
| **Dados sob controle do usuário** | O usuário decide o que guardar, o que compartilhar e com quem. Dados sigilosos nunca saem sem autorização explícita. |
| **Acesso por linguagem natural** | A interface padrão é conversa — texto ou voz. Não exigimos letramento digital para usar inteligência digital. |
| **Baseado em evidência** | Toda conclusão possui uma fonte rastreável associada. Sem fonte, sem dado. |
| **Separação de conceitos** | O sistema diferencia explicitamente: *fato*, *opinião* e *inferência da IA*. |
| **Rastreabilidade ponta a ponta** | O ciclo de vida completo de cada informação pode ser auditado. |
| **Modularidade** | Blocos independentes — cada componente pode ser atualizado ou substituído sem afetar os demais. |
| **Human-in-the-loop** | Casos sensíveis e decisões críticas sempre passam por revisão humana. |
| **Multi-tenancy por design** | Dados de diferentes usuários e organizações isolados logicamente desde a origem. |
| **Governança ética** | Conformidade com LGPD e boas práticas de inteligência. Dados sensíveis nunca trafegam para LLMs externos sem autorização explícita. |
| **Escalabilidade horizontal** | Arquitetura pronta para crescimento com adição de nós computacionais. |

---

## O que é tecnicamente

**Inteligência Aberta** é uma plataforma modular que utiliza agentes de IA para coletar, correlacionar, validar e sintetizar dados — públicos ou privados — entregando análises estruturadas com rastreabilidade completa de cada informação.

O sistema é construído sobre três pilares:

- **Agentes especializados** que dividem o trabalho investigativo (planejamento, coleta, extração, correlação, validação, análise e redação).
- **Infraestrutura em contêineres** que garante isolamento, modularidade e escalabilidade de cada componente — incluindo interfaces de voz e linguagem natural como contêineres de primeira classe.
- **Protocolo MCP** como camada de integração entre a IA e a infraestrutura — descobrindo e acionando ferramentas dinamicamente.

---

## Arquitetura

```mermaid
graph TD
    User([Cidadão]) --> |Voz / Texto / Web| Interfaces

    subgraph Interfaces [Interfaces de Acesso]
        Voice[Interface de Voz<br/>Contêiner]
        Chat[Chat em Linguagem Natural<br/>Contêiner]
        Web[Interface Web<br/>Django]
    end

    Interfaces --> Orch[Orquestrador<br/>LangGraph]
    Orch --> |Delega Tarefas| Agents[Agentes de IA<br/>LangChain]
    Agents --> |Chamada de Ferramentas| MCP[Camada MCP<br/>Model Context Protocol]
    MCP --> |Instancia / Acessa| Docker[Infraestrutura em Contêineres<br/>Docker]

    subgraph Containers [Ambiente Conteinerizado]
        DB[(Bancos de Dados)]
        Proc[Processamento & IA]
        Serv[Serviços Especializados]
    end

    Docker --> DB
    Docker --> Proc
    Docker --> Serv
```

### Agentes Especializados

O sistema opera com múltiplos agentes, cada um com responsabilidade clara dentro do ciclo de inteligência:

- **Planejador** — define a estratégia investigativa
- **Coletor** — obtém dados de fontes variadas
- **Extrator** — retira informações específicas de textos e documentos
- **Correlacionador** — encontra conexões e padrões entre dados díspares
- **Validador** — audita qualidade e veracidade das informações
- **Analista** — gera insights a partir do material coletado
- **Redator** — sintetiza resultados em linguagem natural clara

### Classificação e Confidencialidade

Todos os dados carregam metadados obrigatórios de classificação que determinam quais ferramentas, LLMs e contêineres podem ser utilizados:

```json
{
  "tenant_id": "cidadao_x",
  "classificacao": "restrito",
  "compartilhamento": ["usuario_y", "grupo_juridico"],
  "permitir_llm_externo": false
}
```

Níveis: `público` → `interno` → `restrito` → `confidencial`

Dados classificados como `restrito` ou `confidencial` só trafegam para modelos rodando localmente (on-premise), nunca para LLMs externos.

---

## Interfaces de Linguagem Natural e Voz

A interface por voz e linguagem natural não é um recurso futuro — é parte central da arquitetura desde o início. Ela existe como um contêiner independente, substituível e evoluível sem impactar os demais componentes.

A motivação é clara: tecnologia que exige habilidade tecnológica para ser usada exclui exatamente as pessoas que mais se beneficiariam dela. Uma interface de voz bem implementada permite que:

- Pessoas com baixo letramento digital interajam naturalmente com o sistema.
- Usuários com deficiência visual ou motora acessem as funcionalidades sem barreiras.
- Qualquer pessoa use o sistema da forma mais humana possível — falando.

Isso não é acessibilidade como concessão. É o design correto para uma ferramenta que se pretende universal.

---

## Stack Tecnológica

| Camada | Tecnologia |
|---|---|
| Backend Core / APIs | Python + FastAPI |
| Interface de Usuário | Django |
| Interface de Voz | Container dedicado (STT + TTS) |
| Orquestração de Agentes | LangGraph |
| Modelos e Tooling (LLM) | LangChain |
| Integração Sistêmica | MCP (Model Context Protocol) |
| Infraestrutura | Docker |
| Banco Relacional | PostgreSQL |
| Banco Vetorial (RAG) | Qdrant / pgvector |
| Banco de Grafos | Neo4j *(previsto; ainda não implementado — o grafo será uma projeção dos dados)* |
| Armazenamento de Objetos | Garage (S3 Compatible) |
| Workspaces colaborativos | Ultima Agora (web components) + `agora-sync` (Node, Yjs/CRDT) |

---

## Status do Projeto

**MVP (fase atual):** Execução local / servidor único via `docker-compose`.

**Roadmap:**
- [ ] Interface web operacional (Django)
- [ ] Orquestração básica com LangGraph
- [ ] Tools iniciais via MCP (`consultar_cnpj`, `buscar_processos`, `buscar_noticias`)
- [ ] Pipeline RAG para análise de documentos
- [ ] Multi-tenancy com isolamento por organização
- [ ] Interface de linguagem natural (chat)
- [ ] Interface de voz (container STT/TTS)
- [ ] Suporte a modelos locais (on-premise) para dados sensíveis
- [ ] Escalabilidade horizontal (Kubernetes / Docker Swarm) — *descartada na ADR 006*: o caminho é uma instância completa por máquina, ligadas por pares (abaixo)
- [ ] Federação entre instâncias — **em andamento** ([`docs/arquitetura/federacao.md`](docs/arquitetura/federacao.md)): identidade (hash, chave, IDs), alegações com evidência, espaços, motor de regras e controle de pares **já existem**; falta a replicação de dados entre instâncias (pacote offline e pull assinado)

### Várias máquinas, cada uma com a sua instância

Cada máquina roda uma instância **completa** (banco, arquivos e fila próprios). Instâncias se conhecem como **pares**, por **convite**, e só viram confiáveis depois que os administradores dos dois lados conferem a **impressão digital** uma da outra por fora do canal. O que já funciona:

- **`/cluster/pares/`** — convidar, aceitar, confirmar, mudar o tipo (`próprio` ou `terceiro`) e revogar pares. **Marcar um par como próprio dá poder** sobre os modelos do Ollama dele: só marque instâncias que você mesmo administra.
- **Linha de comando** — `par_identidade`, `par_convite`, `par_aceitar`, `par_confirmar` e `par_listar` fazem o mesmo enrolamento sem tela, para a automação (o Ansible confere a impressão digital pelo SSH e a passa em `--impressao-esperada`). Ver [`docs/operacao/escala-multimaquina.md`](docs/operacao/escala-multimaquina.md).
- **`/cluster/`** — ver as máquinas (recursos, selo **Offline**) e **instalar, remover e cancelar** modelos do Ollama, nativo ou em container, da própria máquina e dos pares próprios. Só dono e administrador agem; máquina offline tem as ações desabilitadas.
- **Classificação por domínio** — no admin do Django (app Artefatos), o modelo `RegraClassificacaoDominio` faz tudo o que vem de um site (ex.: `bancodobrasil.com.br`) nascer, no mínimo, `confidencial`.

Variáveis que importam, no `.env`: `FIELD_ENCRYPTION_KEY` (**defina antes do primeiro `up`**: cifra a chave Ed25519 da instância), `FEDERACAO_ENDPOINT_ANUNCIADO` (o endereço da VPN pelo qual os pares a alcançam) e, para o Ollama nativo, `OLLAMA_DATA_DIR_HOST`. Detalhes em [`docs/deploy.md`](docs/deploy.md) e [`docs/operacao/escala-multimaquina.md`](docs/operacao/escala-multimaquina.md). **Ainda não foi exercitado entre duas instâncias reais**, só em testes.

---

## Como Rodar o Inteligência Aberta Localmente

Para rodar o projeto na sua máquina (Modo MVP Local), você precisa ter o **Docker** e o **Docker Compose** instalados.

1. **Configure as variáveis de ambiente:**
   ```bash
   cp .env.example .env
   # Em desenvolvimento local pode manter os valores CHANGE_ME. Em produção NÃO:
   # os serviços se recusam a subir com segredo vazio ou CHANGE_ME (ver docs/deploy.md).
   ```

2. **Inicie a infraestrutura (Orquestrador, Portal, PostgreSQL, Garage, Qdrant):**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.override.yml up --build -d
   ```
   *(A flag `-d` roda o sistema em segundo plano. Retire para ver os logs no terminal).*

3. **Acessando os Serviços:**
   - **Portal Web (Django):** [http://localhost:8000](http://localhost:8000)
   - **Galeria de Capturas MHTML:** [http://localhost:8000/artifacts/gallery/](http://localhost:8000/artifacts/gallery/)
   - **Django Admin:** [http://localhost:8000/admin](http://localhost:8000/admin)
   - **Orquestrador API (Docs):** [http://localhost:8001/docs](http://localhost:8001/docs)
   - **Armazenamento S3 (Garage):** UI web em [http://localhost:3909](http://localhost:3909) (garage-webui, só dev, requer `GARAGE_ADMIN_TOKEN` no `.env`); API S3 em `localhost:3900`

4. **Crie a sua conta (a primeira vira administradora):** abra [http://localhost:8000](http://localhost:8000). Numa instância sem nenhum usuário, o portal leva direto ao cadastro, e a **primeira conta criada é a administradora**. O cadastro continua **aberto**: quem se cadastrar depois ganha uma organização só sua e não vê os dados dos outros até receber permissão. (`REGISTRO_ABERTO=false` no `.env` fecha o cadastro depois do primeiro usuário — use num servidor público; ver [`docs/deploy.md`](docs/deploy.md).)

### Ultima Agora: workspaces colaborativos (`/agora/`)

O portal inclui o **Ultima Agora**, um ambiente em que você monta o seu espaço de investigação com componentes (busca de entidades, entidade com o que as fontes *dizem*, notícias capturadas que a mencionam, tabela, grafo, notas) e os liga entre si. Funciona **offline** depois do primeiro acesso e respeita o isolamento por organização. Para **editar junto com outras pessoas em tempo real** (presença, chat), suba também o serviço opcional `agora-sync`:

```bash
docker compose -f docker-compose.yml -f docker-compose.override.yml --profile agora up --build -d
```

Sem ele, cada workspace fica só no navegador de quem o criou. Detalhes e limites em [`docs/componentes/interfaces/agora.md`](docs/componentes/interfaces/agora.md); decisões nas ADRs 013 a 016; variáveis (`AGORA_SYNC_*`) em [`docs/deploy.md`](docs/deploy.md).

### Implantação em produção

Este README descreve o modo de desenvolvimento local. Para subir uma instância em um servidor (compose de produção, HTTPS, segredos, healthchecks, Caddy no host público, primeiro boot idempotente), siga **[`docs/deploy.md`](docs/deploy.md)** — inclui um contrato resumido para automação (Ansible). Em produção **não** se usa o `docker-compose.override.yml`.

### Onde os dados são salvos? (Para Backup)

A partir da nossa arquitetura modular de volumes mapeados, **todos os dados** do sistema são salvos na sua máquina hospedeira dentro da pasta local `./data/` na raiz do projeto.

- `./data/postgres/`: Banco de dados relacional (Django/Usuários/Artefatos).
- `./data/garage/`: Arquivos binários brutos como as imagens e páginas capturadas offline (`.mhtml`).
- `./data/qdrant/`: Banco vetorial (Embeddings de inteligência artificial).
- `./data/agora-sync/`: documentos colaborativos e chat do Ultima Agora (só se você subiu o `agora-sync`).

Para **fazer um backup** seguro: Pare os containers (`docker compose down`) e copie a pasta `data/` para um HD externo ou nuvem.

### Como "zerar" o sistema para testes limpos?

Se você testou a ferramenta e quer apagar tudo para começar de novo:
```bash
# 1. Pare tudo e apague os dados (Isso apaga todos os artefatos e usuários!)
docker compose down
sudo rm -rf data/  

# 2. Suba o sistema limpo
docker compose -f docker-compose.yml -f docker-compose.override.yml up --build -d

# 3. Recrie as tabelas do banco de dados do Django
docker compose exec portal python manage.py migrate

# 4. Abra http://localhost:8000: com o banco vazio você cai direto no cadastro e a primeira
#    conta vira a administradora. (`manage.py createsuperuser` só se preferir criar por aqui.)
```

> Zerar também apaga a **chave Ed25519 da instância**: ao recriá-la (`docker compose exec portal python manage.py chave_instancia --criar`, ou no primeiro heartbeat) a instância ganha **outro `did:key`**, e os pares que a conheciam precisam ser **enrolados de novo**.

---

## Testando o fluxo completo: extensão + visualizador OSINT

A forma mais rápida de ver o sistema funcionando de ponta a ponta é usar a extensão do Chrome para capturar uma página real e depois inspecionar o resultado no visualizador Django.

### 1. Instale a extensão no Chrome

> A extensão está em `clients/browser-extension/` e é carregada em modo desenvolvedor — nenhum build necessário.

1. Abra o Chrome e acesse `chrome://extensions`.
2. Ative o interruptor **Modo do desenvolvedor** (canto superior direito).
3. Clique em **Carregar sem compactação** (*Load unpacked*).
4. Selecione a pasta `clients/browser-extension/` dentro do repositório.
5. O ícone 🔍 **Inteligência Aberta** aparecerá na barra de extensões.

> **Atenção:** Deixe os containers rodando (`docker compose up`) antes de capturar. Por padrão a extensão envia para `localhost:8001`; para capturar contra uma instância remota, preencha o campo **Instância (URL)** no popup (ver `docs/deploy.md`).

### 2. Capture uma página

1. Navegue até qualquer página pública (ex.: um portal de transparência, notícia ou site de empresa).
2. Clique no ícone da extensão na barra de ferramentas.
3. No popup, configure a captura:

   | Campo | O que fazer para o teste |
   |---|---|
   | **Classificação** | Selecione **Público** |
   | **Análise Inteligente (LLM)** | Deixe ativado para páginas não estruturadas |
   | **Identificação** (opcional) | Expanda e preencha seu UUID de usuário/organização — ou deixe em branco para usar o padrão |

4. Clique em **Capturar e Enviar**.
5. Aguarde a mensagem `✅ Capturado com sucesso!`.

O que acontece nos bastidores:
```
Extensão → POST orchestrator:8001/api/v1/capture/mhtml
  → Garage/S3 (MHTML bruto armazenado)
  → POST portal:8000/artifacts/api/v1/artefatos/
  → Celery worker: extração de texto
  → Artifact(tipo=texto) criado + linhagem registrada
```

### 3. Veja o resultado no visualizador OSINT

Acesse a galeria de capturas:

**[http://localhost:8000/artifacts/gallery/](http://localhost:8000/artifacts/gallery/)**

Você verá o artefato recém-capturado com:
- URL de origem e domínio
- Classificação de segurança aplicada
- Texto extraído do MHTML
- Linhagem (artefato pai → filho gerado pela extração)
- Metadados de auditoria (quem capturou, quando, qual processador)

Para inspecionar detalhes completos no admin Django:

**[http://localhost:8000/admin/artifacts/](http://localhost:8000/admin/artifacts/)**

> Para entrar no admin é preciso uma conta de administrador: a **primeira conta cadastrada** no portal já é uma (ou `docker compose exec portal python manage.py createsuperuser`).

---

## Documentação

A especificação arquitetural completa do projeto está disponível em [`docs/especificacao.md`](docs/especificacao.md), com o índice das decisões arquiteturais (ADR 001 a 012). Para o que foi construído em torno de federação e pares: [`docs/arquitetura/federacao.md`](docs/arquitetura/federacao.md) e as ADR [010](docs/arquitetura/decisoes/010-federacao-por-log-assinado.md), [011](docs/arquitetura/decisoes/011-politica-de-replicacao.md) e [012](docs/arquitetura/decisoes/012-controle-de-instancias-pares.md).

---

## Aviso Ético e Legal

Este projeto é desenvolvido para fins de **inteligência legítima sobre fontes abertas (OSINT)** e para **empoderamento do cidadão**. O uso desta plataforma deve respeitar integralmente:

- A **Lei Geral de Proteção de Dados (LGPD)** e demais legislações de privacidade aplicáveis.
- Os **termos de uso** de todas as fontes e APIs consultadas.
- Boas práticas de ética em coleta e análise de dados.

O uso indevido desta plataforma para vigilância ilegal, assédio ou qualquer finalidade contrária às leis vigentes é de **total responsabilidade do operador**.

---

## Licença

Distribuído sob a licença [GNU AGPL-3.0](LICENSE). © 2026 Fernando Bonafé. Versões publicadas antes da mudança continuam disponíveis sob MIT.
