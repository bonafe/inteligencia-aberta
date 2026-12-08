# Do zero ao primeiro envio de um app

Instala uma instância numa máquina sem nada do projeto e termina com um app satélite (o PlantaTerra)
enviando um projeto a ela. É um roteiro de **teste numa máquina só**; para produção, ver [deploy.md](deploy.md).

**O que foi executado:** os passos abaixo, em 2026-12-07, num Linux com Docker Compose v5, modo "Só nesta
máquina", com o app publicado em HTTPS e um Chrome headless 158. **Não foi executado:** os outros modos de
acesso, celular, macOS, nem a seção "Desfazer".

## Antes de começar

- Docker com o plugin compose, `git` e `openssl`.
- Portas livres em `127.0.0.1`: 8000, 8001 e 8010.
- Alguns GB de disco para as imagens. Em repouso a instância usou cerca de 1 GB de memória.
- O app publicado em **HTTPS** (por exemplo, GitHub Pages). Anote o endereço exato da página.
- Se a máquina já tem uma instância, não a apague: use um clone novo e outro nome de projeto (o
  `AGENTE_PROJETO` abaixo) e **não suba as duas juntas**, porque disputam as portas.

## 1. Clonar

```bash
mkdir teste-zero && cd teste-zero
git clone <url-do-inteligencia-aberta> inteligencia-aberta
git clone <url-do-repositorio-de-extensoes> inteligencia-aberta-extensoes
cd inteligencia-aberta
```

## 2. Instalar pelo painel

```bash
AGENTE_PROJETO=ia-teste docker compose -f docker-compose.agente.yml up -d --build
docker compose -f docker-compose.agente.yml logs agente      # código de primeiro acesso
```

Em `http://127.0.0.1:8010`: informe o código, crie a senha do painel e preencha:

| Campo | Valor para este teste |
|---|---|
| Nome desta instância | `teste-zero` |
| Como ela será acessada | Só nesta máquina |
| Endereço e e-mail | vazios |
| Ultima Agora e IA local | desmarcados |

O painel mostra a máquina (CPUs, memória, disco, GPU), cria o `.env` com segredos novos e sobe a instância.
Ela está pronta quando `curl http://localhost:8000/health` responde `"status": "ok"`.

## 3. Primeiro cadastro

Em `http://localhost:8000/` (sem usuários, cai no cadastro). Quem se cadastra primeiro é o administrador.

## 4. Ligar a extensão e o login para apps

O painel **ainda não faz** este passo. Na pasta do repositório:

```bash
cat >> .env <<'FIM'
EXTENSOES_DIR=../inteligencia-aberta-extensoes
EXTENSOES=ia_plantaterra.apps.PlantaTerraConfig
FIM
printf 'OIDC_CHAVE_PRIVADA=%s\n' "$(openssl genrsa 2048 2>/dev/null | awk 'NF {printf "%s\\n", $0}')" >> .env

dc() { docker compose -p ia-teste -f docker-compose.yml -f docker-compose.prod.yml "$@"; }
dc up -d --build
curl http://localhost:8000/.well-known/openid-configuration   # tem de devolver JSON, não 404
```

Use `printf`, não `echo`: no `zsh` o `echo` quebra a chave em várias linhas e o compose deixa de ler o `.env`.

## 5. Registrar o app

```bash
dc exec portal python manage.py oidc_cliente criar --usuario SEU_USUARIO --nome PlantaTerra \
  --redirect https://usuario.github.io/plantaterra/src/html/ \
  --origem https://usuario.github.io --entrada plantaterra.projeto
```

`--redirect` é o endereço exato da página (o diálogo do app o mostra); `--origem` é só o esquema e o nome.
O comando imprime o **identificador do app**.

## 6. Enviar

No app, **no navegador da mesma máquina**: abra um projeto, ⋮ → Enviar → Para um servidor.

1. Endereço: `http://localhost:8000`. Identificador: o do passo 5. A chave de entrada já vem preenchida.
2. "Entrar no servidor". O Chrome trata a chamada de um site público para `localhost` como acesso à rede
   local e deve pedir permissão: **permita**. Sem ela o app diz "Não foi possível falar com o servidor". (No
   teste headless a permissão foi concedida por automação; a caixa de pergunta em si não foi vista.)
3. Entre, autorize ("só envia; não lê nada"), confira o resumo e envie.

O projeto aparece em `http://localhost:8000/plantaterra/`, classificado como `restrito`.

## Quando dá errado

| Sintoma | Causa provável |
|---|---|
| A descoberta devolve 404 | `OIDC_CHAVE_PRIVADA` não chegou ao portal: confira se está numa linha só e se o `up` terminou sem erro |
| "Não foi possível falar com o servidor" | permissão de rede local negada (reative nas permissões do site) ou instância parada |
| O painel recusa instalar | já há `.env`, contêineres do mesmo `AGENTE_PROJETO` ou dados em `./data` |
| Volta do login e diz que não concluiu | `--origem` ou `--redirect` diferentes do endereço do app |

## Outro aparelho (celular)

`localhost` só vale na própria máquina. De outro aparelho, a instância precisa de **HTTPS com certificado que
ele aceite**: o modo "Domínio público", ou um proxy seu. Nem toda VPN emite certificado (uma tailnet servida
por Headscale, por exemplo, não emite, e o `tailscale serve` não funciona em HTTPS). Este caminho não foi testado.

## Desfazer

Apaga **só** o teste. Confira a pasta antes: `data/` guarda o banco e os arquivos.

```bash
dc down                                              # na pasta do clone de teste
docker compose -f docker-compose.agente.yml down -v  # o painel e a senha dele
cd ../.. && sudo rm -rf teste-zero                   # os dados pertencem a usuários dos contêineres
```
