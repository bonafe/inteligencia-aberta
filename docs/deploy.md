# Implantação

Uma instância por host, cada uma com seus próprios segredos. Pensado para ser subido por automação (Ansible), mas funciona à mão com os mesmos passos.

Para um teste completo numa máquina só, da instalação ao primeiro envio de um app: [do-zero-ao-primeiro-envio.md](do-zero-ao-primeiro-envio.md).

## Subir uma instância

```bash
git clone <repo> && cd inteligencia-aberta
cp .env.example .env            # preencher segredos e variáveis de implantação (abaixo)
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.yml -f docker-compose.prod.yml ps   # tudo "healthy"
```

**Colaboração em tempo real (Ultima Agora) é opcional.** Sem ela o Agora (`/agora/`) abre e funciona, mas cada workspace fica só no navegador de quem o criou. Para ligá-la, acrescente `--profile agora` ao comando e defina as variáveis de "Ultima Agora" (abaixo); `--profile publico --profile agora` combina com o Caddy.

**Sempre com `-f ... -f docker-compose.prod.yml`.** Sem `-f`, o compose carrega o `docker-compose.override.yml` sozinho — que é o de desenvolvimento (runserver, `--reload`, volumes de código, portas abertas).

O passo `bootstrap` roda a cada `up`: aplica migrations, garante os buckets do Garage (S3), cria o superusuário inicial e gera a chave Ed25519 da instância (ver "Chave da instância", abaixo). É idempotente e o portal, o worker e o beat só sobem depois dele terminar com sucesso. Não há passo manual.

Critério de sucesso para a automação: nenhum serviço `unhealthy` e `bootstrap` como `Exited (0)` (é o esperado: roda e sai). Com `--profile agora`, o `agora-sync` também deve estar `healthy`. `worker`, `worker-ollama` e `beat` não têm healthcheck — basta estarem `Up` (o `worker-ollama` é o que instala modelos do Ollama; sem ele as instalações ficam pendentes). Verificar a aplicação com `/health` (ver o contrato abaixo).

## Contrato para automação (Ansible)

Resumo operacional para quem implanta por código. O restante deste documento explica o porquê de cada item.

**Pré-requisitos no host:** `git`, Docker Engine com o plugin `docker compose` v2.

**Passos, nesta ordem (todos idempotentes):**

1. `git clone` (ou `git pull`) do repositório.
2. Gerar o `.env` a partir de `.env.example` — **cada segredo aleatório e distinto por host** (tabela em "Segredos"). Permissão `0600`. Valores mínimos de produção:
   - `DJANGO_SETTINGS_MODULE=config.settings.production`
   - os 6 segredos, **mais `FIELD_ENCRYPTION_KEY`** (gerar uma vez por host, **preservar**, e definir **antes do primeiro `up`** — ver "Chave da instância"; trocá-la ou defini-la depois deixa a chave Ed25519 da instância ilegível)
   - **o administrador — uma decisão do dono, em duas formas** (ver "Cadastro de usuários"): **(A)** definir as três `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD` com os valores que o dono escolheu (o `bootstrap` cria o dono no primeiro boot, idempotente); ou **(B)** deixar as três **vazias**, e o primeiro cadastro em `/registro/` vira o administrador. Nos dois casos o cadastro continua **aberto** para os demais (`REGISTRO_ABERTO`; num host público, `false`)
   - `ALLOWED_HOSTS` e `CSRF_TRUSTED_ORIGINS` (os nomes pelos quais o host é acessado; origens com `https://`)
   - `TLS_MODE` (`proxy` com `tailscale serve`/Caddy na frente; `none` só se HTTP puro for decisão consciente)
   - `BIND_ADDR`, `DATA_DIR`, `INSTANCIA_NOME` (a versão não se configura: o build grava o commit do checkout)
   - LLM do nó (opcional; ver "LLM por nó e entre nós"): `OLLAMA_HOST`/`COMPOSE_PROFILES`/`OLLAMA_MODELOS` conforme o modo, e, no cluster, `LLM_GATEWAY_TOKEN` + `LLM_GATEWAY_ENDPOINT_ANUNCIADO`
   - **Ultima Agora com colaboração em tempo real** (opcional; ver "Ultima Agora"): `AGORA_SYNC_SECRET` (aleatório, ≥ 32 caracteres, **por host**), `AGORA_SYNC_URL` (o endereço **como o navegador o vê**), `AGORA_SYNC_ADMIN_URL` + `AGORA_SYNC_ADMIN_TOKEN` (≥ 16 caracteres) e `--profile agora` no comando; opcionais `CHAT_RETENTION_DAYS` e `AGORA_OFFLINE_CACHE_NIVEL`
   - host com domínio público: também `IA_DOMINIO` e `ACME_EMAIL`, e `--profile publico` no comando
   - **várias máquinas** (pares, ver "Pares"): `FEDERACAO_ENDPOINT_ANUNCIADO` (o endereço da VPN pelo qual os outros pares alcançam este host, ex.: `http://100.64.0.5:8000`) e `CLUSTER_LOCAL_APELIDO` (nome estável do host); com **Ollama nativo**, `OLLAMA_DATA_DIR_HOST` (o `~/.ollama` do host, para medir o espaço dos modelos)
3. `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build` (acrescentar `--profile publico` no host público e `--profile agora` se a colaboração em tempo real estiver ligada). **Nunca sem os dois `-f`**: sem `-f` o compose carrega o `docker-compose.override.yml`, que é de desenvolvimento.
4. Esperar e verificar (abaixo). Se `bootstrap` falhar (`docker compose ... logs bootstrap`), nada mais sobe — é a causa raiz a investigar.
5. **Parear as instâncias entre si** (só com 2+ hosts, **depois** de todos estarem saudáveis; ver "Pareamento automático" em "Pares"). Idempotente.

**Verificação de saúde:**

```bash
# Dentro do host. O header Host é necessário: o Django rejeita (400) um Host que não
# esteja em ALLOWED_HOSTS, e localhost/127.0.0.1/portal são sempre aceitos.
curl -fsS -H 'Host: localhost' http://${BIND_ADDR:-127.0.0.1}:8000/health   # portal
curl -fsS http://${BIND_ADDR:-127.0.0.1}:8001/health                         # orchestrator
```

Ambos devolvem JSON com `"status": "ok"`, `servico`, `instancia` (= `INSTANCIA_NOME`) e `versao` (o commit do checkout no momento do build, gravado na imagem em `/etc/ia-version` a partir do `.git`; mudança não commitada não aparece). O portal responde `503` se não alcança o banco. Conferir `instancia`/`versao` confirma que a instância certa subiu na versão esperada. O MCP não publica porta; sua saúde aparece em `docker compose ps`. O `agora-sync` (se ligado) responde `/health` na 8787 (`curl -fsS http://${BIND_ADDR:-127.0.0.1}:8787/health`).

**Armadilhas:**

- Um segredo vazio ou `CHANGE_ME` faz o serviço recusar a subida, com a lista de variáveis na mensagem de erro.
- `POSTGRES_PASSWORD` só vale na criação dos dados em `DATA_DIR`; trocá-lo depois não altera a senha já gravada. As chaves do Garage (`S3_*`) são reimportadas a cada boot pelo `garage`, mas o `GARAGE_RPC_SECRET` fica gravado no nó. Gere uma vez por host e preserve.
- `DJANGO_SUPERUSER_*` é **opcional** e só é lido enquanto não existe nenhum usuário; mudá-lo depois não cria nem altera ninguém.
- `/registro/` é **aberto**: o primeiro cadastro vira o administrador e quem vem depois ganha uma organização só sua. `REGISTRO_ABERTO=false` fecha o cadastro depois do primeiro usuário (ver "Cadastro de usuários").
- O projeto compose se chama `inteligencia-aberta` (fixo); dois checkouts no mesmo host colidiriam.
- Atualizar de versão é repetir os passos 1 a 4: o `bootstrap` reaplica as migrations e os dados ficam em `DATA_DIR`. **Atenção ao atualizar de uma versão anterior a 2026-10-04:** as migrations **removem** tabelas e campos antigos do cluster (`EventoReplicacao`, o token por máquina, os modos `compute`/`replica`); o serviço `worker-ollama` é novo; e as máquinas **deixam de se enxergar** até serem enroladas como pares em `/cluster/pares/` (o roteador de LLM só usa pares confirmados). Se `FIELD_ENCRYPTION_KEY` não estava definida, **defina-a antes** da primeira subida da versão nova.
- **O usuário criado pelo `bootstrap`** (opção A) é um usuário normal do portal; a senha em `DJANGO_SUPERUSER_PASSWORD` só é lida enquanto não existe usuário e **pode ser apagada do `.env` depois do primeiro boot**.

## Segredos

Cada um deve ser aleatório e **único por instância**. Em produção o processo se recusa a subir se algum estiver vazio ou com `CHANGE_ME` (a mensagem de erro lista todos os problemas de uma vez).

| Variável | Para quê |
|---|---|
| `DJANGO_SECRET_KEY` | Sessões, CSRF, assinaturas do Django |
| `JWT_SIGNING_KEY` | Assina (portal) e valida (orchestrator) os JWT da extensão — idêntico nos dois |
| `INTERNAL_API_TOKEN` | Canal serviço-a-serviço (orchestrator/MCP → portal) |
| `MCP_API_TOKEN` | Header `X-Mcp-Token` das ferramentas do MCP |
| `POSTGRES_PASSWORD` | Banco |
| `S3_SECRET_KEY` | Armazenamento de objetos (Garage): 64 hex — `openssl rand -hex 32` |
| `S3_ACCESS_KEY` | Id da chave S3: `GK` + 24 hex — `echo "GK$(openssl rand -hex 12)"` (formato exigido pelo Garage) |
| `GARAGE_RPC_SECRET` | Segredo do RPC do Garage: 64 hex — `openssl rand -hex 32` |
| `AGORA_SYNC_SECRET` | *Só com o Agora em tempo real.* HS256 compartilhado: o portal assina os tokens curtos e o `agora-sync` os valida — **idêntico nos dois**, ≥ 32 caracteres. O portal em produção recusa subir se `AGORA_SYNC_URL` está definida e o segredo é fraco; o `agora-sync` se recusa a subir com segredo ausente ou fraco |
| `AGORA_SYNC_ADMIN_TOKEN` | *Só com o Agora em tempo real.* Token do canal **portal → agora-sync** (mudança de papel valendo nas conexões abertas), ≥ 16 caracteres. Exigido quando `AGORA_SYNC_ADMIN_URL` está definida |
| `DJANGO_SUPERUSER_PASSWORD` | *Opcional.* Senha do dono criado pelo bootstrap (só é lida no primeiro boot). Sem as três variáveis `DJANGO_SUPERUSER_*`, o primeiro cadastro é o administrador |

Gerar: `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`.

`ANTHROPIC_API_KEY` é **opcional**: a stack sobe sem ela. É a chave **global** da instância; cada organização pode cadastrar a sua em Admin → *LLM providers* (tipo *Externo*, fornecedor *Anthropic*), e a da organização vence a global. As chaves cadastradas ficam cifradas no banco (Fernet) com `FIELD_ENCRYPTION_KEY`; sem ela, a cifra deriva de `DJANGO_SECRET_KEY`, e **trocar o `DJANGO_SECRET_KEY` depois torna as chaves salvas ilegíveis** (o sistema cai na chave global e registra aviso; é preciso cadastrá-las de novo). Para a automação: gere `FIELD_ENCRYPTION_KEY` uma vez por instância (`python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`), preserve-a e **inclua-a no backup** — sem ela os dados cifrados não se recuperam. Não é exigida pela validação de segredos — mas veja "Chave da instância" abaixo: a chave da federação também depende dela.

**Atenção:** `POSTGRES_PASSWORD` só vale na criação dos dados. Trocá-lo depois num `DATA_DIR` existente não altera a senha já gravada. Os formatos de `S3_ACCESS_KEY`, `S3_SECRET_KEY` e `GARAGE_RPC_SECRET` não são livres (hex de tamanho fixo): o `garage` recusa subir com outro formato, e o `token_urlsafe` indicado acima **não serve** para eles.

### Chave da instância (federação) — `FIELD_ENCRYPTION_KEY` deixa de ser opcional na prática

A primeira execução do `bootstrap` gera o par Ed25519 da instância ([ADR 010](arquitetura/decisoes/010-federacao-por-log-assinado.md)) e guarda a chave privada **cifrada no banco** (tabela `federacao_chave_instancia`) com o mesmo Fernet das chaves de LLM. O `did:key` resultante é a identidade da instância na federação; consulte-o com `docker compose exec portal python manage.py chave_instancia` (só o DID público é exibido).

Por isso, **defina `FIELD_ENCRYPTION_KEY` antes do primeiro `up`** (e preserve-a):

- Sem ela, a cifra deriva de `DJANGO_SECRET_KEY`. Se a chave da instância for criada assim e depois você definir `FIELD_ENCRYPTION_KEY` (ou trocar o `DJANGO_SECRET_KEY`), a privada fica **ilegível** — e hoje não existe comando para recifrá-la ou recriá-la sem perder o DID.
- Diferente das chaves de LLM (que se recadastram), perder a privada da instância significa **perder a identidade**: uma chave nova tem outro `did:key`, e quem já confiava no antigo precisa enrolar de novo. Nenhum par existe hoje, mas isso vale a partir do primeiro intercâmbio.
- **Backup:** `FIELD_ENCRYPTION_KEY` **e** o banco (ao menos `federacao_chave_instancia`). Um sem o outro não recupera a chave.
- Em instância que já existia antes desta mudança, o `up` (via `bootstrap`) cria a chave na primeira vez; confira com o comando acima.

### Pares (outras instâncias) — enrolamento e rede

Para uma instância conhecer outras ([ADR 011](arquitetura/decisoes/011-politica-de-replicacao.md)), cada uma define no `.env` `FEDERACAO_ENDPOINT_ANUNCIADO` (a base por onde os pares a alcançam, em geral o IP da VPN e a porta do portal, como `http://100.64.0.5:8000`) e o enrolamento é feito em `/cluster/pares/`, por convite, com **conferência da impressão digital** pelos dois administradores (ver `docs/operacao/escala-multimaquina.md`). Para automação há comandos `par_*` (`par_identidade`, `par_convite`, `par_aceitar`, `par_confirmar`, `par_listar`), que o Ansible usa conferindo a impressão digital pelo SSH.

- **Pareamento automático (Ansible):** em vez de convidar/aceitar/confirmar pela tela, a automação usa `manage.py par_identidade`, `par_convite`, `par_aceitar`, `par_confirmar` e `par_listar` (tabela em `docs/operacao/escala-multimaquina.md`). A regra de segurança não muda: o enrolamento não confia no primeiro contato, só que a **impressão digital esperada** vem de um canal já confiável (o SSH do Ansible lê `par_identidade` de cada host) e é passada em `--impressao-esperada`; se o DID não bater, o comando recusa. Sequência por par de hosts (A, B), em malha completa: `par_listar` nos dois; se ainda não se conhecem, A roda `par_convite`, B roda `par_aceitar <código> --impressao-esperada <a de A>`; depois cada um roda `par_confirmar --did <do outro> --impressao-esperada <a do outro>`. Pré-requisitos: todos os hosts no ar com `/health` ok, `FEDERACAO_ENDPOINT_ANUNCIADO` em todos, os portais se alcançando na VPN e o relógio sincronizado (NTP, ±60 s). Os comandos agem como o dono da organização da instância (o superusuário mais antigo; o `DJANGO_SUPERUSER_*` ajuda) e **falham claramente** sem ele. `--tipo proprio` exige `--confirmo-proprio`. O código do convite é segredo de uso único (24 h): não o registre em log.
- O **Caddy bloqueia `/federacao/*`** (resposta 404): o canal entre instâncias é de VPN/LAN e viaja direto na porta do portal (`BIND_ADDR:8000`), nunca pela internet. Outros proxies na frente do portal devem bloquear esse prefixo se a URL for pública.
- As requisições entre instâncias são **assinadas** e tolerância de relógio é de ±60 s (`FEDERACAO_JANELA_RELOGIO_S`): mantenha **NTP** em todas as máquinas. Os nonces anti-replay ficam no Redis (banco 2, `CACHE_URL`).
- HTTP puro só em rede privada/VPN; fora dela o par precisa usar HTTPS (`FEDERACAO_PERMITE_HTTP_PUBLICO=true` desfaz a exigência; desaconselhado).

### Controle dos modelos do Ollama (`/cluster/`)

A instalação de modelos roda no serviço **`worker-ollama`** (fila `ollama_admin`, concorrência 2), separado do worker das extrações porque um pull leva horas. **Ele precisa estar de pé**: sem ele as operações ficam "pendentes" e falham sozinhas depois de 10 min. O `docker-compose.yml` já o define; no deploy de produção ele sobe junto (`-f docker-compose.prod.yml`).

- Os dois workers montam o **volume do Ollama somente leitura** em `/ollama-data` para medir o espaço livre dos modelos (`OLLAMA_DATA_DIR_NA_PORTAL`). O padrão é `${DATA_DIR}/ollama`, que serve ao modo **container**; no Ollama **nativo** defina `OLLAMA_DATA_DIR_HOST` com o `~/.ollama` do host (ex.: `/Users/voce/.ollama`). Sem o volume o espaço é "desconhecido" e nenhum pull é bloqueado por falta de disco.
- `OLLAMA_RESERVA_DISCO_GB` (10) é a folga mínima depois de instalar; `OLLAMA_PERMITE_REGISTRY_EXTERNO` (false) libera registries que não são o oficial.
- `OLLAMA_MODELOS` é **só a semente do primeiro `up`**: um modelo removido pela tela que esteja nessa lista volta no próximo `up`. Tire-o da lista se quiser que ele fique removido.
- O Ollama continua **sem autenticação e fechado** (`OLLAMA_BIND_ADDR=127.0.0.1`). O controle entre instâncias usa o canal assinado, nunca o Ollama direto.

## Variáveis de implantação

| Variável | Padrão | Função |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.development` | **Em produção: `config.settings.production`** |
| `INSTANCIA_NOME` | vazio | Identidade, exposta em `/health` (a versão vem do build) |
| `ALLOWED_HOSTS` | vazio | Nomes pelos quais o portal é acessado, separados por vírgula |
| `CSRF_TRUSTED_ORIGINS` | vazio | Origens com esquema (`https://…`); necessário para login/registro atrás de proxy |
| `TLS_MODE` | `proxy` | `proxy`: HTTPS terminado na frente (redirect, cookies seguros). `none`: HTTP puro |
| `SECURE_HSTS_SECONDS` | `0` | HSTS é pegajoso no navegador; ligar só com HTTPS estável |
| `REGISTRO_ABERTO` | `true` | Cadastro público, aberto em todos os ambientes; `false` fecha depois do primeiro usuário |
| `BIND_ADDR` | `127.0.0.1` | Interface onde 8000/8001 são publicadas |
| `DATA_DIR` | `./data` | Onde ficam postgres, garage, qdrant, redis (pode ser outro disco) |
| `GARAGE_VERSION` | `v2.4.1` | Versão do Garage embutida na imagem de `infra/garage/` (build-arg) |
| `COMPOSE_PROFILES` | vazio | `ollama` sobe o Ollama em container (modo `container`, ADR 009) |
| `OLLAMA_HOST` | `http://host.docker.internal:11434` | Ollama que esta instância usa: nativo (padrão), `http://ollama:11434` (container) ou vazio (sem LLM local) |
| `OLLAMA_ENDPOINT_ANUNCIADO` | = `OLLAMA_HOST` | Endpoint informado aos peers no heartbeat; precisa ser alcançável pela VPN |
| `LLM_GATEWAY_TOKEN` / `LLM_GATEWAY_ENDPOINT_ANUNCIADO` | vazio | Gateway LLM entre nós (token por cluster, endpoint por host) — ver "LLM por nó e entre nós" |
| `OLLAMA_MODELOS` | vazio | Modelos baixados no `up` pelo `ollama-pull` (separados por espaço) |
| `OLLAMA_BIND_ADDR` / `OLLAMA_PORTA` | `127.0.0.1` / `11434` | Onde o container publica o Ollama; IP da VPN para o cluster alcançá-lo |
| `GARAGE_CAPACITY` | `100GB` | Capacidade declarada do nó único; não reserva disco |
| `CORS_ALLOWED_ORIGINS` | vazio em prod | Origens web do orchestrator; a extensão não precisa |
| `AGORA_SYNC_URL` | vazio | Endereço do `agora-sync` **como o navegador o enxerga**: `wss://ia.exemplo.com.br/agora-sync` (atrás do Caddy) ou `ws://host:8787`/`wss://…` (direto). Vazio = o Agora funciona sem colaboração em tempo real |
| `AGORA_SYNC_ADMIN_URL` | vazio | Endereço do canal administrativo **como o portal o enxerga**: `http://agora-sync:8787` |
| `CHAT_RETENTION_DAYS` | `0` | Por quantos dias o `agora-sync` guarda as mensagens do chat (`0` = para sempre) |
| `AGORA_OFFLINE_CACHE_NIVEL` | `restrito` | **Teto** do nível de classificação que o navegador de cada pessoa pode guardar para trabalhar sem rede (`nenhum`, `publico`, `interno`, `restrito`, `confidencial`). Decisão de segurança: o armazenamento local do navegador **não é cifrado** |
| `DJANGO_SUPERUSER_USERNAME` / `_EMAIL` | vazio | Dono inicial opcional; sem as três, nenhum é criado e o primeiro cadastro vira o administrador |

## LLM por nó e entre nós (Ollama e gateway)

Tudo aqui é **opcional**: sem nada definido, a instância usa o Ollama nativo do host (`OLLAMA_HOST` padrão) e não participa de roteamento entre máquinas. Decisões em `docs/arquitetura/decisoes/009-ollama-como-capacidade-do-no.md`.

### 1. Modo do Ollama — por host

Cada host escolhe **um** modo (uma variável de inventário por host, que renderiza o `.env`):

| Modo | `.env` | Quando |
|---|---|---|
| `container` | `COMPOSE_PROFILES=ollama`, `OLLAMA_HOST=http://ollama:11434`, `OLLAMA_MODELOS="<modelos separados por espaço>"` | Linux (CPU; NVIDIA com `docker-compose.gpu.yml`, não testado) |
| `nativo` (padrão) | `OLLAMA_HOST=http://host.docker.internal:11434` | macOS: o Docker não acessa a GPU Metal; o Ollama roda no host, fora do compose |
| `nenhum` | `OLLAMA_HOST=` (vazio) | VPS pequena sem recurso para LLM; usa os peers |

- `OLLAMA_MODELOS` só vale no modo `container`: o `ollama-pull` baixa os modelos no `up` e sai (idempotente). Portal e worker não esperam por ele — baixar leva minutos.
- No modo `container`, a porta do Ollama é publicada em `OLLAMA_BIND_ADDR:OLLAMA_PORTA` (padrão `127.0.0.1:11434`). Se o Ollama nativo do host já ocupa a 11434, mude `OLLAMA_PORTA` ou pare o nativo. **Com o gateway (abaixo), mantenha `127.0.0.1`**; só use o IP da VPN se os peers ainda chamarem o Ollama direto. O Ollama não tem autenticação: nunca `0.0.0.0`.
- Não coloque `OLLAMA_HOST` no `env_file` do serviço `ollama`: lá ele é endereço de bind, e o valor do `.env` (URL de cliente) o quebra. O compose já trata isso.

### 2. Gateway entre nós — token por cluster, endpoint por host

Para os peers usarem o LLM deste nó **sem** expor o Ollama na VPN, cada nó anuncia o seu gateway (`POST /v1/chat/completions`, servido pelo portal na 8000):

| Variável | Escopo | Valor |
|---|---|---|
| `LLM_GATEWAY_TOKEN` | **por cluster** — idêntico em todos os nós | Segredo aleatório, gerado **uma vez** pela automação e distribuído (a role Ansible o cria num arquivo do controlador, fora do git, e o reutiliza em todo deploy e em todo host; um valor definido pelo operador vence). É a exceção à regra "um segredo distinto por host". Vazio = gateway desligado (404) e este nó não usa o gateway dos peers. Para trocá-lo, grave o novo valor em **todos** os hosts e recrie portal, worker e beat |
| `LLM_GATEWAY_ENDPOINT_ANUNCIADO` | **por host** | Base sem `/v1`, alcançável pelos peers na VPN: `http://<ip-vpn-do-host>:8000`. Vazio = não anuncia |
| `BIND_ADDR` | **por host** | Tem de ser o **IP da VPN** (ou uma interface que os peers alcancem) para a porta 8000 ser acessível; com o padrão `127.0.0.1` o gateway só responde localmente |
| `OLLAMA_ENDPOINT_ANUNCIADO` | por host | Só necessário enquanto algum peer ainda chamar o Ollama direto (sem gateway/token). Alcançável pela VPN; vazio = usa `OLLAMA_HOST` |

Regras de decisão para a automação:

- Um nó só **chama** o gateway de um peer se tiver `LLM_GATEWAY_TOKEN` (e o peer anunciar `gateway_endpoint`); sem isso, o roteador cai no `ollama_endpoint` direto. Para fechar o Ollama dos peers: defina o token (igual em todos) e `LLM_GATEWAY_ENDPOINT_ANUNCIADO` em **todos** os nós, depois deixe `OLLAMA_BIND_ADDR=127.0.0.1`.
- A porta 8000 em `BIND_ADDR` serve também o portal. No host com Caddy (`--profile publico`), o `infra/caddy/Caddyfile` responde `404` para `/v1/*`: o gateway **não** é publicado na internet, só fica acessível a quem alcança `BIND_ADDR:8000` (a VPN) — e ainda exige o token. Isso não vale para outros proxies: com `tailscale serve` ou outro na frente do portal, bloqueie `/v1/*` se a URL for pública.
- `gateway_endpoint` (e `ollama_endpoint`) da `Maquina` é gravado **só quando ela é criada**: autorregistro local (usa `LLM_GATEWAY_ENDPOINT_ANUNCIADO`). Mudar a variável depois **não** atualiza uma `Maquina` existente — edite no admin do portal.
- O autorregistro local coloca a máquina na organização do **administrador da instância** (o superusuário mais antigo); sem superusuário e com várias organizações, defina `CLUSTER_MACHINE_ID` (ver `docs/operacao/escala-multimaquina.md`).
- Validação: `curl -fsS -X POST -H 'Authorization: Bearer <token>' -H 'Content-Type: application/json' -d '{"model":"<modelo>","messages":[{"role":"user","content":"oi"}]}' http://<ip-vpn>:8000/v1/chat/completions` deve devolver JSON no formato OpenAI; sem o header, `401`; sem `LLM_GATEWAY_TOKEN` no nó, `404`. Este comando **não foi testado entre máquinas reais**.

## Pasta da instância (tudo num lugar só, copiável)

`scripts/instancia.sh <pasta> <comando>` mantém **segredos e dados de uma instância numa pasta**: `.env`, `dados/` (Postgres, Garage, Qdrant, Redis, IPED...) e `backups/`. Pensado para o disco grande: `scripts/instancia.sh "/media/…/ia-instancia" criar --entrada "/media/…/dados"`, depois `subir`.

- `criar [--entrada <pasta>] [--migrar-de ./data] [--env-de <.env>]`: cria a pasta e a marca `.ia-instancia`, copia o `.env` (permissão 600) e fixa `DATA_DIR`; `--migrar-de` leva os dados antigos preservando os donos (uid do Postgres etc.).
- `subir`/`parar`/`estado`: o compose com `--env-file <pasta>/.env`; `--prod` usa o `docker-compose.prod.yml`. `COMPOSE_PROFILES=iped` no `.env` liga o IPED.
- `backup [--completo]`: **para os serviços**, copia `dados/` preservando donos (via contêiner root descartável) e o `.env` para `backups/<data>/`, e religa o que estava rodando. Sem `--completo` ficam de fora o que se refaz: Ollama, caches, Redis e os casos/temporários do IPED.
- `restaurar <backup> [--forcar]`: refaz a pasta a partir de um backup; **copiar a pasta inteira com os serviços parados e rodar `subir` apontando para a cópia** também restaura (o `subir` reescreve `DATA_DIR` com o caminho novo).
- **Salvaguardas:** recusa uma pasta no disco do sistema (`/`) e uma pasta sem a marca — se o disco grande não estiver montado, o Docker não cria os dados no disco errado.
- **A pasta carrega a identidade da instância** (a chave `did:key` está no banco) e os segredos, inclusive `FIELD_ENCRYPTION_KEY`. Não suba a mesma pasta em duas máquinas ao mesmo tempo: para outra máquina, crie uma instância nova e enrole-a como par. O backup contém segredos: guarde-o como tal.

## IPED (processamento forense, opcional)

Perfil `iped` do compose (ADR 019): `docker compose ... --profile iped up -d --build`. Sobem o `iped` (sem rede, entrada somente leitura) e o `worker-iped` (fila `iped`, concorrência 1). **Nenhum dos dois toca o Docker**: o portal escreve um pedido no volume `/trabalho` e o `iped` lê, executa e grava o estado.

- `IPED_ENTRADA_HOST`: pasta do host com as evidências (montada em `/entrada:ro`). Só o que está dentro dela pode ser processado; o caminho do pedido é **relativo** a ela, e `..`, caminhos absolutos e links que fogem são recusados.
- Pedir (dentro do `worker-iped`, que é quem enxerga `/entrada`; no `portal` dá "raiz não permitida"): `docker compose exec worker-iped python manage.py processar_iped --organizacao <slug> --relativo caso1 --perfil fastmode`; acompanhar com `--status <id>`; cancelar com `--cancelar <id>`. O caso fica em `${DATA_DIR}/iped/saida/<id>`.
- A imagem do IPED é a da **comunidade** (`ipeddocker/iped:processor`, não é do projeto IPED; na validação trazia a 4.4.0-SNAPSHOT); **fixe por digest** antes de produção. É grande (~6,6 GB em disco) e **cada caso gerado carrega a própria instalação do IPED (~750 MB)**. O contêiner roda sem rede, sem root e com raiz somente leitura; o `/tmp` dele é uma pasta **em disco** (`dados/iped/tmp`, não RAM) e precisa permitir execução (o Java carrega bibliotecas nativas de lá). Limite de memória padrão: 8 GB (`IPED_MEM_LIMIT`).
- **Crie as pastas antes de subir** (`mkdir -p ${DATA_DIR}/iped/{trabalho,saida,tmp,home}`): se o Docker as criar, nascem do `root` e o `iped` (uid 1000) não consegue gravar o pedido (`mkdir: Permission denied`).
- **Importar o que interessa para o acervo** (Fluxo B, ADR 019): com o caso concluído, escolha **um bookmark ou uma consulta** (não existe "o caso inteiro") e rode no `worker-iped`: `python manage.py importar_caso_iped <id> --consulta 'category:"Other Images"' --simular` (tire o `--simular` para gravar). O IA lê o arquivo **original** em `/entrada`, calcula o próprio SHA-256, guarda no Garage e registra a proveniência do IPED. Itens dentro de zips/e-mails e apagados/recuperados ainda não entram.
- **Dado forense nasce sensível**: o nível padrão da importação é `restrito` (`--nivel` para mudar).
- Um IPED **nativo** no host funciona igual: rode `infra/iped/runner.sh` lá com `IPED_TRABALHO`, `IPED_ENTRADA`, `IPED_SAIDA` e `IPED_DIR` apontando para as mesmas pastas.

## Acervo pessoal (guardar e catalogar arquivos)

Fluxo A: `docker compose run --rm -v /meus/dados:/acervo:ro portal python manage.py importar_acervo /acervo --organizacao <slug> [--simular] [--nivel restrito] [--sem-projetos]`.
Cada arquivo vai para o bucket `inteligencia-aberta-acervo` do Garage, nomeado pelo SHA-256 (`sha256/ab/cd/<hash>`), e vira um artefato `arquivo` (um por conteúdo; o mesmo conteúdo em vários lugares ganha uma origem por lugar). **Retomável**: o que já foi importado e não mudou (tamanho e mtime) é pulado sem reler. Pasta com `.git` vira **um** artefato (tar do projeto inteiro). Links simbólicos não são seguidos. O bucket é criado pelo `bootstrap_instancia`. **Planeje o disco e a réplica do Garage**: ele passa a ser o cofre dos originais.

## Ultima Agora (colaboração em tempo real)

O Agora (`/agora/`, ADR 013) é parte do portal e **não exige nada além do que o portal já tem**: abre, cria workspaces e funciona **offline** (service worker, ADR 015). O `agora-sync` (ADR 014 e 016) é o serviço **opcional** que acrescenta edição simultânea, presença, mudança de papel valendo na hora e o **chat** dos workspaces. Ele é um contêiner Node próprio (profile `agora`); o portal continua dono de autenticação e autorização — o `agora-sync` só valida o token curto que o portal emite e não conhece usuários nem organizações.

**Para ligar:**

```bash
# .env (gerar o segredo e o token: um por host, aleatórios)
#   AGORA_SYNC_SECRET=$(python3 -c "import secrets; print(secrets.token_urlsafe(48))")
#   AGORA_SYNC_ADMIN_TOKEN=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
#   AGORA_SYNC_ADMIN_URL=http://agora-sync:8787
#   AGORA_SYNC_URL=wss://ia.exemplo.com.br/agora-sync        # com Caddy (ver abaixo)
docker compose -f docker-compose.yml -f docker-compose.prod.yml --profile agora up -d --build
```

- **Com Caddy** (`--profile publico`): o navegador entra por `/agora-sync/` (WebSocket, `wss`) e a porta 8787 nem precisa ser publicada. O `infra/caddy/Caddyfile` já bloqueia `/agora-sync/admin/*` (canal serviço-a-serviço, com token): **nunca** exponha esse caminho.
- **Sem Caddy** (`tailscale serve`, host só na tailnet): o `agora-sync` publica `8787` em `BIND_ADDR`; sirva essa porta com TLS (`tailscale serve --bg --https=8787 http://127.0.0.1:8787`, comando **não testado** — conferir a sintaxe instalada) e aponte `AGORA_SYNC_URL` para `wss://<host>.<tailnet>.ts.net:8787`. Sem TLS, o navegador recusa `ws://` a partir de uma página `https://`.
- **Sem o profile:** `AGORA_SYNC_URL` vazia. O endpoint de token responde `503` e cada workspace fica só no navegador. Não há mais nada a configurar.
- **Dados:** o `agora-sync` grava os documentos e o log do chat em `${DATA_DIR}/agora-sync/` (entra no backup, ver "Volumes").
- **Offline e classificação:** `AGORA_OFFLINE_CACHE_NIVEL` é o teto do que cada navegador guarda; cada pessoa escolhe o próprio nível, até o teto, em ⚙ Configurações. Num ambiente com dados `confidencial`, **reduza o teto** (`interno`, `publico` ou `nenhum`): o que fica guardado viaja com o dispositivo.
- **O front do Agora é cópia:** `services/portal/static/agora/` e `services/agora-sync/` vêm do projeto `ultima-agora` por `scripts/sincronizar_agora.sh`. Não se edita a cópia. O pré-cache do service worker (`static/agora-ia/precache.json`) é **gerado** por esse mesmo script: ao atualizar o front, rode-o e commite o resultado, senão o offline serve versão velha.

## GPU e energia no nó (Ollama)

O Ollama descarrega o modelo após `OLLAMA_KEEP_ALIVE` (padrão `5m`), o que libera a VRAM e deixa a GPU em
repouso; `OLLAMA_FLASH_ATTENTION=1` e `OLLAMA_KV_CACHE_TYPE=q8_0` reduzem memória e aceleram contextos longos.
Os três têm padrão no compose e se sobrescrevem no `.env`.

Com GPU NVIDIA no Linux, `scripts/dev.sh` inclui o `docker-compose.gpu.yml` sozinho quando o Docker tem o
runtime `nvidia` (`USAR_GPU=1` força, `USAR_GPU=0` desliga). Isso exige o módulo do driver **do kernel em uso** e o
NVIDIA Container Toolkit no host; sem o módulo carregado o modelo roda em CPU, sem aviso. Confira com
`docker compose exec ollama nvidia-smi` e `ollama ps` (`PROCESSOR 100% GPU`). Preparar o host (driver, toolkit,
perfil de energia, `pmset` no Mac) é provisionamento de máquina, não do projeto: fica na automação de quem implanta.

## Extensões de fora do repositório

O projeto traz só o núcleo (ADR 024). Os domínios (Gastos, Saúde…) são extensões, cada uma no seu
repositório, e quem administra a instância as liga sem editar `settings`:

1. **Ponha os pacotes na pasta de extensões**: `EXTENSOES_DIR` (padrão `./extensoes`, ignorada pelo git), montada
   só leitura em `/opt/ia-extensoes`, que está no `PYTHONPATH` do portal, dos workers, do beat e do `bootstrap`.
   Por exemplo, um clone de um repositório de extensões ao lado deste, com `EXTENSOES_DIR=../meu-repo-de-extensoes`.
2. **Ligue pelo nome**: `EXTENSOES=<nome>[,<nome>…]` no `.env`, onde cada nome é o caminho pontuado da `AppConfig`
   (`ia_gastos.apps.GastosConfig`) ou o *entry point* de um pacote instalado com `pip` na imagem (grupo
   `inteligencia_aberta.extensoes`; extensão com dependência `pip` própria pede imagem derivada).
   **Estar na pasta não liga**: só o que é nomeado entra. Reinicie
portal, workers e beat depois de mudar (todos carregam os mesmos apps), e rode as migrations se a extensão
tiver modelos (o `bootstrap` já as aplica em todo `up`). A extensão roda no processo do portal com acesso
total: **instale só código confiável**. O modelo mínimo está em `services/portal/exemplos/`.

Uma extensão também pode trazer **fontes de ingestão** (`manage.py importar_fonte --listar`), **etapas de processamento** que rodam
para cada artefato novo (`manage.py rodar_etapa --listar`, e `rodar_etapa <chave> --organizacao … [--pendentes] [--limite N]` para os que já existem: `--pendentes` pula o que já terminou na versão atual da etapa; `rodar_consumidor <chave> --organizacao …` reentrega ao consumidor as extrações de página válidas já existentes) e
**agendamentos** do Beat, e **componentes e rotas de leitura** para o Ultima Agora (aparecem na próxima abertura do Agora; o service worker troca o cache sozinho). Uma etapa que declara uma `fila` própria (por exemplo uma que usa GPU) só roda se houver um worker
escutando essa fila (`celery -A config worker -Q <fila>`): subi-lo, e dar a ele a GPU, é de quem implanta.

## Ferramentas de plugin no MCP

Ferramentas do MCP de fora do projeto se ligam com `FERRAMENTAS_MCP=<nome>[,<nome>…]` no `.env` do serviço `mcp`: o nome de um *entry point* do grupo `inteligencia_aberta.ferramentas` (pacote instalado na imagem do MCP com `pip`) ou um módulo importável (pasta montada no `PYTHONPATH`) que expõe `FERRAMENTAS`. Reinicie o `mcp`. Ela roda **no processo do MCP**: só código confiável. Uma ferramenta que manda os parâmetros para fora declara `classificacao_maxima: publico` (o MCP recusa dado mais restrito). Veja `services/mcp/exemplos/`.

## Portas, rede e HTTPS

Em produção só o **portal (8000)** e o **orchestrator (8001)** publicam porta, e só em `BIND_ADDR`. MCP, Postgres, Redis, Qdrant e Garage ficam na rede interna do compose. Com `--profile agora`, o **`agora-sync` (8787)** também publica porta em `BIND_ADDR` (necessária só sem Caddy; ver "Ultima Agora").

**Host só na tailnet:** manter `BIND_ADDR=127.0.0.1` e terminar o TLS com o Tailscale (comandos **não testados** — conferir a sintaxe na versão instalada de `tailscale serve`):

```bash
tailscale serve --bg --https=443 --set-path=/api/v1/capture http://127.0.0.1:8001/api/v1/capture
tailscale serve --bg --https=443 http://127.0.0.1:8000
```

e `ALLOWED_HOSTS=<host>.<tailnet>.ts.net`, `CSRF_TRUSTED_ORIGINS=https://<host>.<tailnet>.ts.net`, `TLS_MODE=proxy`. (A rota de captura precisa ir para o orchestrator, não para o portal.)

**Host com IP público e domínio:** Caddy no próprio compose, pelo profile `publico`:

```bash
# .env: IA_DOMINIO=ia.exemplo.com.br  ACME_EMAIL=voce@exemplo.com.br
#       ALLOWED_HOSTS=ia.exemplo.com.br  CSRF_TRUSTED_ORIGINS=https://ia.exemplo.com.br
docker compose -f docker-compose.yml -f docker-compose.prod.yml --profile publico up -d --build
```

O Caddy obtém o certificado (Let's Encrypt; portas 80/443 abertas para a internet) e publica **apenas** o portal, `/api/v1/capture/*` e, para o Agora em tempo real, o WebSocket `/agora-sync/*`. Os canais serviço-a-serviço (`/artifacts/api/v1/artefatos/`, `/eventos/api/v1/ingest/`) são bloqueados no proxy com 404. Ver `infra/caddy/Caddyfile`.

## Entrada de dispositivos

`POST /entrada/<chave>/` (ADR 025) recebe dados de aparelhos, com token próprio. O projeto espera do host que o aparelho **alcance o portal** (por domínio público ou VPN), de preferência por HTTPS: o token vai no cabeçalho. O Caddy já publica o caminho, limitado a 5 MB; o host precisa estar em `ALLOWED_HOSTS`. Numa instância existente, atualizar exige reconstruir as imagens e rodar o `bootstrap` (migrations e o bucket `inteligencia-aberta-entrada`, que entra no backup junto do Garage).

## Painel da instância (agente)

Opcional (ADR 026). Instala e controla, pelo navegador, o que roda **nesta máquina**. Precisa só de Docker com o plugin compose e do repositório clonado. Da raiz dele:

```bash
docker compose -f docker-compose.agente.yml up -d --build
docker compose -f docker-compose.agente.yml logs agente   # código de primeiro acesso
```

Abra `http://127.0.0.1:8010`. **Quem entra no painel controla a máquina** (ele tem o socket do Docker) e não há TLS próprio: mantenha em loopback (acesso remoto por túnel SSH, `ssh -L 8010:127.0.0.1:8010 <host>`) ou na VPN. Variáveis, no ambiente do comando: `AGENTE_BIND_ADDR`, `AGENTE_PORTA`, `AGENTE_HOSTS` (nomes extras pelos quais o painel é acessado, separados por vírgula), `AGENTE_MODO` (`producao`, padrão, ou `desenvolvimento`; só vale quando não há instância criada para copiar os arquivos) e `AGENTE_PROJETO`.

**Instalação do zero:** sem `.env`, o painel mostra a máquina (CPUs, memória, disco, GPU), sugere o que ligar e cria o `.env` (permissão `0600`) com segredos novos, inclusive `FIELD_ENCRYPTION_KEY`; depois sobe a instância de produção. As formas de acesso: só nesta máquina (HTTP em loopback), rede privada/VPN (HTTP no IP privado informado), HTTPS por um proxy seu (que aponte para `127.0.0.1:8000`; com o Agora, também encaminhe `/agora-sync/` para a 8787, removendo o prefixo) e domínio público (Caddy; o cadastro fica fechado e o usuário `admin` nasce com senha gerada, mostrada uma vez no painel). Os dados vão para `./data`; para outra pasta, defina `AGENTE_DATA_DIR` (caminho absoluto) **ao subir o agente**. Ele recusa instalar se já houver `.env`, contêineres do projeto ou dados de banco/armazenamento. **Guarde uma cópia do `.env` fora da máquina.**

O agente só altera uma instância que use o `.env` da raiz do repositório. Para a automação, sem tela: `docker compose -f docker-compose.agente.yml exec agente python3 -m agente aplicar <arquivo.json>` (o arquivo precisa estar visível no contêiner, por exemplo dentro do repositório; uma chave `instalacao` com `nome`, `acesso`, `endereco`, `email`, `agora`, `ollama` e `modelos` instala quando ainda não há `.env`). Testes: `scripts/testar_agente.sh`.

## Relação com o cluster

Este documento trata **uma instância completa por host** (stack inteira, dados próprios) — é o único arranjo suportado. O `apps/cluster` (ADR-006, ADR-009, `docs/operacao/escala-multimaquina.md`) é só uma camada por cima: heartbeat e roteamento de LLM entre as máquinas. Replicar **dados** entre instâncias é a federação (ADR-010, ainda em construção).

- Variáveis `CLUSTER_*`, `LLM_GATEWAY_*` e `OLLAMA_*` do `.env.example` pertencem ao cluster e são **opcionais**: vazias, o recurso fica desligado. `LLM_GATEWAY_TOKEN`, quando usado, é segredo (aleatório, **por cluster** — igual nos nós que se falam, ao contrário dos segredos da instância); a validação de segredos de produção não o exige.
- A topologia em que várias máquinas compartilham um banco (modo `compute`, `docker-compose.worker-node.yml`, `docker-compose.no-infraestrutura.yml`, `CLUSTER_VPN_BIND_IP`, `CLUSTER_JOIN_SECRET`) foi **removida**; não há mais nada a configurar para isso.

## Volumes

Tudo em `${DATA_DIR}`: `postgres/`, `garage/` (`meta/` e `data/`), `qdrant/`, `redis/`, `caddy/` (certificados), `fastembed-cache/` e, com o Agora em tempo real, `agora-sync/` (documentos colaborativos e log do chat). Backup e restore ainda não têm script; até lá, parar a stack e copiar o diretório (`docker compose ... stop`).

## Cadastro de usuários

O **cadastro é aberto**. O **primeiro** usuário a se cadastrar vira o administrador da instância; numa instância sem nenhum usuário, `/entrar/` e qualquer página levam direto ao cadastro, que avisa disso. Quem se cadastra **depois** ganha uma conta e uma organização só sua e **não vê os dados dos outros** até receber permissão.

- **Faça o primeiro cadastro antes de expor a porta.** Quem abrir a instância primeiro vira o administrador (o `bootstrap` **não** cria o dono quando `DJANGO_SUPERUSER_*` não estão definidas).
- **Se você quer outro dono que não o primeiro cadastro**, defina as três `DJANGO_SUPERUSER_*` antes do primeiro `up`: o bootstrap cria o dono. A role de deploy do ambiente da rede (fora deste repositório) pode preenchê-las — se você quer ser o primeiro cadastro, ela **não** deve fazê-lo.
- **Cadastro aberto significa que qualquer pessoa que alcance a porta cria conta e organização** e passa a usar armazenamento e processamento (e o LLM, se houver uma chave global em `ANTHROPIC_API_KEY` e o usuário marcar o dado como público e permitir LLM externo; o padrão `restrito` bloqueia). Na tailnet isso é contido; **num host público, defina `REGISTRO_ABERTO=false`**: o cadastro fecha (403) assim que existe o primeiro usuário, e novos usuários passam a ser criados em `/admin/`.
- **Pôr duas pessoas na mesma organização** (para compartilharem workspaces do Agora e os dados da organização): a segunda pessoa se cadastra em `/registro/` (ou o administrador cria a conta em `/admin/`, se o cadastro estiver fechado) e o dono/administrador da organização a adiciona em **`/membros/`** pelo nome de usuário, com o papel na organização e, se quiser, um workspace. Sem convite por e-mail. Remover ou rebaixar membro continua no `/admin/` (Memberships).
- **Instância que já tem um usuário que não deveria existir** (por exemplo um dono criado pelo bootstrap): ou se entra com ele e se cria o resto, ou se apaga esse usuário (`docker compose exec portal python manage.py shell`, `User.objects.get(username="...").delete()` — **apaga também a organização e os dados dele**) e o próximo cadastro vira o administrador; ou se promove a conta certa: `User.objects.filter(username="...").update(is_staff=True, is_superuser=True)`.

## Identidades de login (e-mail, provedores, passkey)

Cada pessoa pode juntar **várias identidades à mesma conta** e entrar por qualquer uma (ADR 028; tela `/identidades/`). Tudo é opcional e desligado por padrão, exceto o e-mail.

- **E-mail.** Sem `EMAIL_HOST` a instância não envia nada: links de confirmação e códigos de entrada saem **só no log do portal** (`docker compose logs portal`). A tela de identidades avisa disso. Com SMTP (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL`) a pessoa recebe o link de confirmação ao se cadastrar e pode **entrar com um código enviado ao e-mail** (só a endereços verificados). O cadastro por senha continua entrando sem confirmar o e-mail, para a instância funcionar sem SMTP.
- **Provedores (Google, LinkedIn, Instagram, TikTok).** Cada instância registra o **próprio aplicativo** no provedor e define `<PROVEDOR>_CLIENT_ID` e `<PROVEDOR>_SECRET` no `.env`; a URL de retorno é `https://SEU-DOMINIO/contas/<provedor>/login/callback/` (`google`, `linkedin_oauth2`, `instagram`, `tiktok`). Sem as duas variáveis o provedor nem existe. Entrar por um provedor avisa a ele que a pessoa usa esta instância; guardamos só a prova de identidade, **não** o token de acesso. **Limite honesto:** só o Google e o LinkedIn estão exercitados como padrão estável; o login do Instagram passa pela Meta (revisão de aplicativo) e o do TikTok pelo Login Kit, e ambos mudam com frequência — confira no provedor antes de prometer a alguém.
- **Passkey.** Entrar com a biometria do aparelho; exige HTTPS (ou `localhost`). Cadastra-se em `/identidades/` → passkeys.
- **Nada se une sozinho.** Se o e-mail do provedor já existe em outra conta, a pessoa **não** entra nela: entra pela conta original e conecta o provedor em `/identidades/`. `REGISTRO_ABERTO=false` fecha também o cadastro por provedor.
- **Extensão do navegador** ainda autentica por usuário e senha (`/api/v1/token/`): quem entrou só por provedor precisa **definir uma senha** em `/identidades/`.

## Provedor de identidade (OpenID Connect) para apps satélites

A instância pode ser o **emissor de login** de apps como o PlantaTerra (ADR 029): o app manda a pessoa entrar aqui, por qualquer identidade dela, e recebe de volta a prova de quem é. **Desligado por padrão**; liga com uma chave própria da instância:

```bash
openssl genrsa 2048 | awk 'NF {printf "%s\\n", $0}'    # copie a saída para o .env (não use `echo $(...)`: no zsh quebra a linha). Uma linha só, com \n escrito; ponha em OIDC_CHAVE_PRIVADA no .env
```

Depois de `up -d --build`, a descoberta fica em `https://SEU-DOMINIO/.well-known/openid-configuration`. Registre cada app (cliente público, PKCE obrigatório, só `openid profile email`):

```bash
docker compose exec portal python manage.py oidc_cliente criar --usuario ADMIN --nome "PlantaTerra" \
    --redirect https://app.exemplo/callback.html --origem https://app.exemplo --entrada plantaterra.projeto   # origem sempre https; --entrada: o que o app pode enviar; --ler <chave>: o que pode ler
docker compose exec portal python manage.py oidc_cliente listar
```

O endereço da instância é o emissor (`iss`): mudar o domínio invalida o que os apps guardaram. **Limites honestos:** o token prova identidade e, **só se a pessoa conceder** o escopo `entrada:<chave>` (registre o app com `--entrada <chave>`), permite **enviar** dados pela porta `/entrada/<chave>/` (ADR 030); ler exige o escopo `ler:<chave>` (`--ler`), só em entradas que oferecem leitura; o app se mantém conectado por refresh token rotativo (90 dias sem uso) e a pessoa o desconecta em `/dispositivos/` (ADR 031; clientes registrados antes precisam ser registrados de novo); um app só lê o token se a **origem dele for https** (o provedor não libera CORS a `http`, nem a `localhost`) e só alcança a instância por HTTPS a partir de página HTTPS; testado com um app real só em ambiente de teste; guarde a chave como um segredo (quem a tem forja logins).

## Extensão do Chrome

No popup, campo **Instância (URL)**: `https://ia.exemplo.com.br`. Vazio = ambiente local (`localhost`). O Chrome pede permissão para o domínio no login.

## Atualizar de versão

```bash
git pull
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

O `bootstrap` reaplica as migrations. Os serviços cujas imagens mudaram são recriados; os dados ficam em `DATA_DIR`. Se o Agora em tempo real está ligado, repita `--profile agora` no comando (sem o profile o `up` não recria nem derruba o `agora-sync`). A migration do app `agora` (workspaces e papéis) é aplicada pelo `bootstrap`.

## Ainda não coberto

Backup/restore automatizado, imagens publicadas em registry (hoje cada host faz `build`), storage S3 e Postgres externos, reserva de GPU, rate limit na borda.

## Desenvolvimento na mesma máquina do cluster

Para desenvolver num nó que **já é do cluster** (as máquinas e os pares vivem no banco da instância), não se faz deploy a cada mudança: o nó roda **do checkout**, com o código montado por volume (`runserver`/`--reload`), sobre os mesmos dados. Quem roda de verdade (os outros nós) segue pelo Ansible.

```bash
scripts/dev.sh up -d --build          # sobe (perfis agora e ollama por padrão)
scripts/dev.sh logs -f portal
scripts/dev.sh restart worker         # só ao mudar uma task do Celery
scripts/dev.sh exec portal python manage.py migrate
```

`scripts/dev.sh` junta `docker-compose.yml`, o override de dev e `docker-compose.dev.local.yml` (portas só em `BIND_ADDR`, nunca em todas as interfaces; settings de desenvolvimento). **Nunca** misture com `docker-compose.prod.yml` no mesmo projeto: dois conjuntos de segredos recriando serviços do mesmo projeto é o que quebra a instância.

### Migrar um nó que roda de `/opt/inteligencia-aberta` para o checkout

Os dados ficam onde estão (`DATA_DIR=/opt/inteligencia-aberta/data`); só muda de onde o compose sobe.

```bash
# 1. parar a stack atual (pelo nome do projeto; não precisa ler os arquivos de /opt)
docker compose -p inteligencia-aberta down --remove-orphans

# 2. no checkout: guardar o .env de dev e usar o da instância (mesmos segredos do banco, JWT, S3…)
cd ~/git/inteligencia-aberta
cp .env .env.dev-antigo
sudo install -m 600 -o "$USER" -g "$USER" /opt/inteligencia-aberta/.env .env
sed -i '/^DATA_DIR=/d' .env && echo 'DATA_DIR=/opt/inteligencia-aberta/data' >> .env
grep -q '^BIND_ADDR=' .env || echo 'BIND_ADDR=100.64.0.6' >> .env   # IP da tailnet deste nó

# 3. subir do checkout e conferir
scripts/dev.sh up -d --build
scripts/dev.sh exec portal python manage.py migrate
scripts/dev.sh ps
curl -s http://100.64.0.6:8000/health http://100.64.0.6:8001/health
```

- Tirar o nó do inventário do Ansible (ou não rodar o play nele): senão o próximo deploy sobe a stack de `/opt` de novo, na mesma porta e nos mesmos dados.
- Para voltar atrás: `scripts/dev.sh down` e subir a stack de `/opt` como antes (com `sudo`, no diretório dela).
