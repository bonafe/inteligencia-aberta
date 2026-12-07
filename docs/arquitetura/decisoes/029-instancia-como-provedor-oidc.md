# ADR 029 — A instância como provedor de identidade (OpenID Connect)

**Status:** aceita — 2026-12-06. Exercitado num navegador real (login do portal, consentimento e retorno com código) e por script (token, userinfo, `id_token`); a leitura do token por uma SPA de origem `http` **falha** (ver limites). Implementado: descoberta, chaves, autorização com PKCE, token, userinfo, CORS por cliente e registro de clientes por linha de comando. **Não existe ainda** API de dados que aceite esses tokens, nem teste com um app real (PlantaTerra, Música…).

## Contexto

Os apps da rede (SPAs offline-first) precisam entrar no Inteligência Aberta sem receber a senha da pessoa e sem
reimplementar login. Hoje só há JWT por usuário e senha (`/api/v1/token/`, feito para a extensão do navegador).
Com as identidades do ADR 028, a pessoa já tem várias formas de provar quem é; falta deixar outro app usar
**qualquer uma** delas.

## Decisão

1. **`allauth.idp.oidc`** (já na dependência do ADR 028), não `django-oauth-toolkit`: reaproveita o login, a
   passkey, a reautenticação e o consentimento do allauth, sem segundo sistema de sessão.
2. **Cada instância é o seu próprio emissor** (`iss` = o endereço dela). A mesma pessoa em duas instâncias tem
   duas contas; login único entre instâncias é assunto da federação (ADR 010), não deste.
3. **Só liga com a chave da instância.** Sem `OIDC_CHAVE_PRIVADA` (PEM) no `.env`, o app nem entra em
   `INSTALLED_APPS` e as rotas não existem (`config/oidc.py`).
4. **Clientes públicos, com PKCE S256 obrigatório** (SPA não guarda segredo), só o código de autorização,
   escopos `openid profile email`, consentimento sempre exibido, redirecionamento só para URLs registradas
   (https; http só em localhost) e CORS só para as origens registradas, **que precisam ser https**. **Sem registro dinâmico aberto**
   (`IDP_OIDC_DCR_ENABLED=False`): quem administra a instância cria o cliente com
   `manage.py oidc_cliente criar|listar|remover`, e cada criação/remoção grava `AuditLog`.
5. **O token prova quem a pessoa é e não lê dados.** O único escopo além dos de identidade é o de **envio** por
   entrada (`entrada:<chave>`, ADR 030). Quando houver leitura para apps, o acesso continuará limitado pela organização e pela classificação (`policy_engine`), nunca
   pelo token sozinho.
6. **Rotas abertas ao `LoginRequiredMiddleware`:** `/.well-known/` (metadados e chaves públicas) e
   `/identity/o/` (o allauth exige a sessão em `/authorize`, preservando a consulta inteira, e autentica
   token/userinfo por conta própria).

## Alternativas

- **`django-oauth-toolkit`:** mais maduro como servidor OAuth2, mas sem OIDC completo e com sessão/consentimento
  próprios. Rejeitada.
- **Estender o JWT atual:** não resolve app de terceiro (receberia a senha). Rejeitada.
- **Registro aberto de clientes:** qualquer app se anunciaria à pessoa como legítimo. Rejeitada.

## Limites e pendências

- **CORS exige origem HTTPS.** O `oauthlib` não devolve `Access-Control-Allow-Origin` a `http://`, nem a `localhost`: uma SPA em `http://localhost:8080` faz o login (autorização e consentimento funcionam) mas **não consegue ler a resposta do token**. Descoberto no teste com navegador. Para desenvolver um app contra uma instância, sirva o app em HTTPS (ou use um proxy local com certificado confiável); `oidc_cliente` recusa `--origem` que não seja https.
- **E-mail no token só se verificado:** o claim `email` vem de `EmailAddress` verificado; conta sem e-mail verificado não o publica.
- **Refresh token:** o servidor devolve um mesmo sem o cliente ter a concessão; o teste confirma que ele **não
  renova**. O app entra de novo (a sessão da instância evita pedir senha).
- **Rotação da chave:** o allauth aceita várias chaves (`IDP_OIDC_PRIVATE_KEYS`); o procedimento de rotação não
  está documentado nem exercitado.
- **Sem tela** para administrar clientes (só comando e `/admin/`).
- **Falta HTTPS alcançável** nas instâncias para um app em GitHub Pages usar (item 2 do levantamento da rede).
- **Leitura e sincronização** (degrau 3) e o cliente vanilla reutilizável ainda não existem; o envio está no ADR 030.
