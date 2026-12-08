# entrada-cliente

Módulo vanilla (ES module, sem build nem dependências) para um app estático (SPA) **enviar dados** a um
servidor que a pessoa configura. É a origem de uma cópia rastreável (premissa P19): o app copia com
`scripts/copiar_cliente_js.sh` para o seu `vendor/` e **não edita a cópia**; correção se faz aqui.

## O que faz

- **Entrar:** OpenID Connect, código de autorização com PKCE S256, cliente público (sem segredo). O servidor
  descobre-se por `<endereço>/.well-known/openid-configuration`; escopo pedido: `openid entrada:<chave>`.
- **Enviar:** `POST <endereço>/entrada/<chave>/` com `Authorization: Bearer`, corpo JSON já conferido pela
  pessoa; `X-Organizacao` opcional. Contrato do servidor: ADR 025 e 030.
- **Guardar:** a configuração em `localStorage` (preferência); o token e a entrada em andamento em
  `sessionStorage` (somem ao fechar a aba). Nunca no IndexedDB.

## Conexão persistente e leitura (opcionais)

- `persistent: true`: o token e o *refresh token* ficam no `localStorage`; o acesso se renova sozinho, uma aba
  por vez (Web Locks). O refresh é trocado a cada uso e reapresentar um antigo desconecta o aparelho; se a
  resposta de uma renovação se perder na rede, a pessoa terá de entrar de novo. `signOut()` revoga no servidor.
- `read: true`: pede também `ler:<chave>`; `fetchPage(config, parametros)` faz o `GET` na mesma porta.
- **Um token guardado assim é legível por qualquer script da mesma origem.** Não carregue scripts de terceiros
  numa página com conexão persistente.

## O que não faz

- Por padrão não lê nada e não renova o token (vale cerca de 1 hora). Não tem fila offline.
- Sem configuração salva e sem entrada em andamento **não faz nenhuma requisição**.
- Não tem texto para a pessoa: os erros têm um `code` estável e o app escreve as mensagens (i18n).
- Não decide o que enviar nem monta o corpo: isso é do domínio do app.

## Uso

```js
import { createEntryClient } from "./vendor/entrada-cliente/entrada_cliente.js";

const client = createEntryClient({ storagePrefix: "meuApp", defaultEntry: "meuapp.item" });

// ao abrir o app, antes de desenhar a rota:
const volta = await client.finishSignInIfReturned();   // { returned, error? }

const { config, error } = client.validateConfig({ address, clientId, entry, organization });
if (config) client.saveConfig(config);
await client.startSignIn(client.readConfig());          // leva à tela do servidor
client.signedIn();                                      // há token válido?
await client.send(client.readConfig(), JSON.stringify(corpo));
```

Códigos: `validateConfig` → `invalid-address`, `insecure-address`, `missing-client-id`, `invalid-entry`;
`startSignIn` → `EntryError` `no-connection`, `incompatible-server`; `finishSignInIfReturned` →
`state-mismatch`, `denied`, `config-lost`, `token-rejected`, `token-unreachable`; `send` → `EntryError`
`unauthorized`, `too-large`, `no-connection`, `rejected` (`detail` traz o motivo do servidor), `server`.

## Para quem cuida do servidor

- O app precisa estar **registrado** como cliente (`manage.py oidc_cliente criar`), com o endereço de
  retorno exato (`origin + pathname` da página) e a **origem https** (sem ela o navegador não deixa o app ler
  a resposta do token; em `http://localhost` o login funciona, a troca do código não).
- O servidor vê o endereço do app e o que a pessoa envia. Nada sai antes de a pessoa mandar.

## Testes

```bash
node --test clients/js/entrada-cliente/entrada_cliente.test.mjs
```

Usam objetos falsos no lugar de `localStorage`, `fetch` e `location`; não tocam rede nem navegador. **Não
substituem** um teste com um servidor real (foi feito uma vez, por HTTPS, no PlantaTerra).

## Copiar para um app

```bash
scripts/copiar_cliente_js.sh ../meu-app/src/html/vendor/entrada-cliente            # copia
scripts/copiar_cliente_js.sh --conferir ../meu-app/src/html/vendor/entrada-cliente # acusa cópia editada ou antiga
```

A cópia leva um `README.md` com origem, commit, versão, sha256 e licença (MIT, a deste repositório).
O script recusa copiar de uma árvore com alterações não commitadas, a não ser com `--sem-commit` (a cópia
então diz que o commit não existe).
