// Tests with fakes: `node --test clients/js/entrada-cliente/` (no browser, no network).
import test from "node:test";
import assert from "node:assert/strict";
import { createEntryClient, challengeS256, EntryError } from "./entrada_cliente.js";

function memory() {
    const m = new Map();
    return { getItem: k => m.get(k) ?? null, setItem: (k, v) => m.set(k, String(v)), removeItem: k => m.delete(k) };
}

function makeEnv({ url = "https://app.example/pwa/index.html", hash = "#/projeto/1", fetch } = {}) {
    const u = new URL(url + hash);
    const env = {
        localStorage: memory(), sessionStorage: memory(), crypto: globalThis.crypto, fetch,
        location: { origin: u.origin, pathname: u.pathname, hash: u.hash, search: u.search, assigned: null, assign(a) { this.assigned = a; } },
        history: { replaced: null, replaceState(_s, _t, a) { this.replaced = a; } }
    };
    return env;
}
const json = (status, data) => ({ ok: status >= 200 && status < 300, status, json: async () => data });
const META = { authorization_endpoint: "https://s.example/o/authorize", token_endpoint: "https://s.example/o/token" };
const config = { address: "https://s.example", clientId: "abc", entry: "app.item", organization: "" };
const make = env => createEntryClient({ storagePrefix: "app", defaultEntry: "app.item", env });

test("PKCE: vetor da RFC 7636", async () => {
    assert.equal(await challengeS256("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"), "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM");
});

test("validateConfig: https, localhost, chave e normalização", () => {
    const c = make(makeEnv());
    assert.equal(c.validateConfig({ address: "nao", clientId: "x" }).error, "invalid-address");
    assert.equal(c.validateConfig({ address: "http://s.example", clientId: "x" }).error, "insecure-address");
    assert.equal(c.validateConfig({ address: "https://s.example", clientId: " " }).error, "missing-client-id");
    assert.equal(c.validateConfig({ address: "https://s.example", clientId: "x", entry: "a b" }).error, "invalid-entry");
    assert.ok(c.validateConfig({ address: "http://localhost:8000", clientId: "x" }).config);
    assert.deepEqual(c.validateConfig({ address: "https://s.example/ia/", clientId: " x " }).config,
        { address: "https://s.example/ia", clientId: "x", entry: "app.item", organization: "" });
});

test("sem configuração e sem entrada em andamento: nenhuma requisição", async () => {
    let calls = 0;
    const c = make(makeEnv({ fetch: async () => { calls++; } }));
    assert.equal(c.readConfig(), null);
    assert.deepEqual(await c.finishSignInIfReturned(), { returned: false });
    assert.equal(c.signedIn(), false);
    assert.equal(calls, 0);
});

test("entrada completa: descoberta, redirecionamento, volta e troca do código", async () => {
    const env = makeEnv({ fetch: async url => json(200, META) });
    const c = make(env);
    c.saveConfig(config);
    await c.startSignIn(config);
    const q = new URL(env.location.assigned).searchParams;
    assert.equal(q.get("code_challenge_method"), "S256");
    assert.equal(q.get("scope"), "openid entrada:app.item");
    assert.equal(q.get("redirect_uri"), "https://app.example/pwa/index.html");
    const state = q.get("state");

    // volta do servidor
    let corpo;
    const env2 = { ...env, location: { ...env.location, search: `?code=C1&state=${state}` },
        fetch: async (url, init) => { corpo = init.body; return json(200, { access_token: "T", expires_in: 3600 }); } };
    const c2 = make(env2);
    assert.deepEqual(await c2.finishSignInIfReturned(), { returned: true });
    assert.equal(env.history.replaced, "https://app.example/pwa/index.html#/projeto/1");
    assert.equal(corpo.get("code"), "C1");
    assert.equal(corpo.get("client_id"), "abc");
    assert.ok(corpo.get("code_verifier").length >= 43);
    assert.equal(c2.signedIn(), true);
});

test("volta com estado trocado, negada ou sem configuração", async () => {
    const env = makeEnv({ fetch: async () => json(200, META) });
    const c = make(env);
    c.saveConfig(config);
    await c.startSignIn(config);
    const state = new URL(env.location.assigned).searchParams.get("state");
    const volta = search => ({ ...env, location: { ...env.location, search } });

    const a = make(volta("?code=C&state=outro"));
    assert.equal((await a.finishSignInIfReturned()).error, "state-mismatch");

    await c.startSignIn(config);
    const s2 = new URL(env.location.assigned).searchParams.get("state");
    assert.equal((await make(volta(`?error=access_denied&state=${s2}`)).finishSignInIfReturned()).error, "denied");

    await c.startSignIn(config);
    const s3 = new URL(env.location.assigned).searchParams.get("state");
    env.localStorage.removeItem("app");
    assert.equal((await make(volta(`?code=C&state=${s3}`)).finishSignInIfReturned()).error, "config-lost");
});

test("troca do código: recusada e sem resposta (CORS)", async () => {
    for (const [fetch, esperado] of [[async () => json(400, {}), "token-rejected"], [async () => { throw new TypeError("cors"); }, "token-unreachable"]]) {
        const env = makeEnv({ fetch: async () => json(200, META) });
        const c = make(env);
        c.saveConfig(config);
        await c.startSignIn(config);
        const state = new URL(env.location.assigned).searchParams.get("state");
        const c2 = make({ ...env, fetch, location: { ...env.location, search: `?code=C&state=${state}` } });
        assert.equal((await c2.finishSignInIfReturned()).error, esperado);
        assert.equal(c2.signedIn(), false);
    }
});

test("servidor incompatível ou fora do ar na descoberta", async () => {
    const c = make(makeEnv({ fetch: async () => json(404, {}) }));
    await assert.rejects(c.startSignIn(config), e => e.code === "incompatible-server");
    const d = make(makeEnv({ fetch: async () => { throw new TypeError("rede"); } }));
    await assert.rejects(d.startSignIn(config), e => e.code === "no-connection");
});

function logado(fetch, maxBytes) {
    const env = makeEnv({ fetch });
    env.sessionStorage.setItem("appToken", JSON.stringify({ value: "TOK", expires: Date.now() + 60000 }));
    return { env, c: createEntryClient({ storagePrefix: "app", defaultEntry: "app.item", maxBytes, env }) };
}

test("send: cabeçalhos, URL e resposta", async () => {
    let visto;
    const { c } = logado(async (url, init) => { visto = { url, init }; return json(200, { resultado: 1 }); });
    assert.deepEqual(await c.send({ ...config, organization: "org-1" }, "{}"), { resultado: 1 });
    assert.equal(visto.url, "https://s.example/entrada/app.item/");
    assert.equal(visto.init.headers.Authorization, "Bearer TOK");
    assert.equal(visto.init.headers["X-Organizacao"], "org-1");
    assert.equal(visto.init.method, "POST");
});

test("send: erros por código", async () => {
    const casos = [[401, "unauthorized"], [413, "too-large"], [422, "rejected"], [500, "server"]];
    for (const [status, code] of casos) {
        const { c } = logado(async () => json(status, { error: "motivo" }));
        await assert.rejects(c.send(config, "{}"), e => e instanceof EntryError && e.code === code && (status !== 422 || e.detail === "motivo"));
    }
    const { c } = logado(async () => { throw new TypeError("x"); });
    await assert.rejects(c.send(config, "{}"), e => e.code === "no-connection");
});

test("send: 401 apaga o token; sem token ou acima do limite nem sai", async () => {
    let calls = 0;
    const { c } = logado(async () => { calls++; return json(401, {}); });
    await assert.rejects(c.send(config, "{}"));
    assert.equal(c.signedIn(), false);
    await assert.rejects(c.send(config, "{}"), e => e.code === "unauthorized");
    assert.equal(calls, 1);

    const g = logado(async () => { calls++; return json(200, {}); }, 10);
    await assert.rejects(g.c.send(config, "x".repeat(11)), e => e.code === "too-large");
    assert.equal(calls, 1);
});

test("saveConfig e forget limpam token e entrada pendente", async () => {
    const { env, c } = logado(async () => json(200, META));
    c.saveConfig(config);
    assert.equal(c.signedIn(), false);
    await c.startSignIn(config);
    c.forget();
    assert.equal(c.readConfig(), null);
    assert.equal(env.sessionStorage.getItem("appPending"), null);
});

// ---------------- conexão persistente e leitura ----------------

function persistente(fetch, token) {
    const env = makeEnv({ fetch });
    env.localStorage.setItem("appToken", JSON.stringify({ value: "VELHO", expires: Date.now() - 1, refresh: "R1",
        endpoint: "https://s.example/o/token", revoke: "https://s.example/o/revoke", clientId: "abc", ...token }));
    return { env, c: createEntryClient({ storagePrefix: "app", defaultEntry: "app.item", persistent: true, read: true, env }) };
}

test("persistente: o token vai para o localStorage, com refresh, e o escopo de leitura é pedido", async () => {
    const env = makeEnv({ fetch: async () => json(200, META) });
    const c = createEntryClient({ storagePrefix: "app", defaultEntry: "app.item", persistent: true, read: true, env });
    c.saveConfig(config);
    await c.startSignIn(config);
    const q = new URL(env.location.assigned).searchParams;
    assert.equal(q.get("scope"), "openid entrada:app.item ler:app.item");
    const volta = createEntryClient({ storagePrefix: "app", defaultEntry: "app.item", persistent: true, env: { ...env,
        location: { ...env.location, search: `?code=C&state=${q.get("state")}` },
        fetch: async () => json(200, { access_token: "A", refresh_token: "R", expires_in: 3600 }) } });
    await volta.finishSignInIfReturned();
    assert.equal(JSON.parse(env.localStorage.getItem("appToken")).refresh, "R");
    assert.equal(env.sessionStorage.getItem("appToken"), null);
});

test("acesso vencido: renova, guarda o refresh novo e envia", async () => {
    const vistos = [];
    const { env, c } = persistente(async (url, init) => {
        vistos.push([url, init]);
        return url.endsWith("/token") ? json(200, { access_token: "NOVO", refresh_token: "R2", expires_in: 3600 }) : json(200, { ok: 1 });
    });
    assert.equal(c.signedIn(), true);
    await c.send(config, "{}");
    assert.equal(vistos[0][1].body.get("refresh_token"), "R1");
    assert.equal(vistos[1][1].headers.Authorization, "Bearer NOVO");
    assert.equal(JSON.parse(env.localStorage.getItem("appToken")).refresh, "R2");
});

test("401 com acesso aparentemente válido: renova uma vez e repete; leitura leva a consulta", async () => {
    const urls = [];
    const { c } = persistente(async (url, init) => {
        urls.push(url);
        if (url.endsWith("/token")) return json(200, { access_token: "NOVO", refresh_token: "R2" });
        return init.headers.Authorization === "Bearer NOVO" ? json(200, { registros: [] }) : json(401, {});
    }, { expires: Date.now() + 60000 });
    assert.deepEqual(await c.fetchPage(config, { depois: "a|b" }), { registros: [] });
    assert.equal(urls.length, 3);
    assert.ok(urls[0].endsWith("/entrada/app.item/?depois=a%7Cb"));
});

test("renovação recusada desconecta; sem rede mantém para tentar depois", async () => {
    const a = persistente(async () => json(400, { error: "invalid_grant" }));
    await assert.rejects(a.c.send(config, "{}"), e => e.code === "unauthorized");
    assert.equal(a.c.signedIn(), false);
    const b = persistente(async () => { throw new TypeError("rede"); });
    await assert.rejects(b.c.send(config, "{}"), e => e.code === "no-connection");
    assert.equal(b.c.signedIn(), true);
});

test("sair revoga o refresh no servidor", async () => {
    let revogado;
    const { c } = persistente(async (url, init) => { revogado = [url, init.body.get("token")]; return json(200, {}); });
    await c.signOut();
    assert.deepEqual(revogado, ["https://s.example/o/revoke", "R1"]);
    assert.equal(c.signedIn(), false);
});
