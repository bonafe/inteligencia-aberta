/**
 * Entry client: lets a static web app (SPA) send data to a server the person configures.
 *
 * - Sign-in: OpenID Connect, authorization code with PKCE (S256), public client, no secret.
 * - Send: `POST <address>/entrada/<key>/` with `Authorization: Bearer <token>`.
 * - Send-only. It never reads anything from the server and never stores the token outside `sessionStorage`.
 * - Without a saved configuration it makes no request at all (the app works alone).
 * - No user-facing text: errors carry a stable `code` (see EntryError); the app writes the messages (i18n).
 * - No build, no dependencies. Copy it with `scripts/copiar_cliente_js.sh`; do not edit the copy.
 *
 * Usage:
 *   const client = createEntryClient({ storagePrefix: "myApp", defaultEntry: "myapp.project" });
 */

export const VERSION = "1.0.0";
export const DEFAULT_MAX_BYTES = 5 * 1024 * 1024;

/** Error with a stable `code`: no-connection, incompatible-server, unauthorized, too-large, rejected, server. */
export class EntryError extends Error {
    constructor(code, detail = "") {
        super(detail || code);
        this.code = code;
        this.detail = detail;
    }
}

function base64url(bytes) {
    return btoa(String.fromCharCode(...bytes)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

/** PKCE `code_challenge`, method S256 (RFC 7636). */
export async function challengeS256(verifier, subtle = globalThis.crypto.subtle) {
    return base64url(new Uint8Array(await subtle.digest("SHA-256", new TextEncoder().encode(verifier))));
}

/**
 * @param {object} options
 * @param {string} options.storagePrefix  storage key of the configuration; `<prefix>Token` and `<prefix>Pending` derive from it
 * @param {string} options.defaultEntry   entry key used when the person does not type one
 * @param {number} [options.maxBytes]     bigger bodies are not even sent
 * @param {object} [options.env]          for tests: { localStorage, sessionStorage, location, history, fetch, crypto }
 */
export function createEntryClient({ storagePrefix, defaultEntry, maxBytes = DEFAULT_MAX_BYTES, env = globalThis }) {
    if (!storagePrefix || !defaultEntry) throw new Error("storagePrefix and defaultEntry are required");
    const KEY_CONFIG = storagePrefix;                       // localStorage: a preference, not domain data
    const KEY_TOKEN = `${storagePrefix}Token`;              // sessionStorage: gone when the tab closes
    const KEY_PENDING = `${storagePrefix}Pending`;          // sessionStorage: sign-in in progress
    const local = () => env.localStorage;
    const session = () => env.sessionStorage;
    const random = n => base64url(env.crypto.getRandomValues(new Uint8Array(n)));

    function readConfig() {
        try {
            const config = JSON.parse(local().getItem(KEY_CONFIG) ?? "null");
            return config?.address && config?.clientId ? config : null;
        } catch {
            return null;
        }
    }

    /** Validates what the person typed. Returns `{ config }` or `{ error }` (code: invalid-address, insecure-address, missing-client-id, invalid-entry). */
    function validateConfig({ address, clientId, entry, organization }) {
        let url;
        try {
            url = new URL(String(address ?? "").trim());
        } catch {
            return { error: "invalid-address" };
        }
        const isLocal = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
        if (url.protocol !== "https:" && !(url.protocol === "http:" && isLocal)) return { error: "insecure-address" };
        const id = String(clientId ?? "").trim();
        if (!id) return { error: "missing-client-id" };
        const key = String(entry ?? "").trim() || defaultEntry;
        if (!/^[\w.-]+$/.test(key)) return { error: "invalid-entry" };
        return { config: { address: url.origin + url.pathname.replace(/\/+$/, ""), clientId: id, entry: key, organization: String(organization ?? "").trim() } };
    }

    function saveConfig(config) {
        local().setItem(KEY_CONFIG, JSON.stringify(config));
        session().removeItem(KEY_TOKEN);   // another server or app: the old token is no good
    }

    function forget() {
        local().removeItem(KEY_CONFIG);
        session().removeItem(KEY_TOKEN);
        session().removeItem(KEY_PENDING);
    }

    /** Where the server sends the person back: the app itself, without query or fragment. This must be registered on the server. */
    const returnAddress = () => env.location.origin + env.location.pathname;

    async function discover(config) {
        let response;
        try {
            response = await env.fetch(`${config.address}/.well-known/openid-configuration`);
        } catch {
            throw new EntryError("no-connection");
        }
        if (!response.ok) throw new EntryError("incompatible-server");
        const data = await response.json().catch(() => ({}));
        if (!data.authorization_endpoint || !data.token_endpoint) throw new EntryError("incompatible-server");
        return data;
    }

    /** Takes the person to the server's sign-in page. Remembers where they were (the hash) to come back. */
    async function startSignIn(config) {
        const meta = await discover(config);
        const verifier = random(48);
        const state = random(16);
        session().setItem(KEY_PENDING, JSON.stringify({ verifier, state, token: meta.token_endpoint, back: env.location.hash }));
        const query = new URLSearchParams({
            response_type: "code", client_id: config.clientId, redirect_uri: returnAddress(),
            scope: `openid entrada:${config.entry}`, state,
            code_challenge: await challengeS256(verifier, env.crypto.subtle), code_challenge_method: "S256"
        });
        env.location.assign(`${meta.authorization_endpoint}?${query}`);
    }

    /**
     * Call when the app opens: if the person just came back from the server (`?code=…&state=…`), trades the code
     * for the token and cleans the address. Without a sign-in in progress it does nothing (no request).
     * @returns {Promise<{ returned: boolean, error?: string }>} error: state-mismatch, denied, config-lost, token-rejected, token-unreachable
     */
    async function finishSignInIfReturned() {
        const query = new URLSearchParams(env.location.search);
        const pending = JSON.parse(session().getItem(KEY_PENDING) ?? "null");
        if (!pending || !(query.has("code") || query.has("error"))) return { returned: false };

        session().removeItem(KEY_PENDING);
        env.history.replaceState(null, "", returnAddress() + (pending.back || ""));   // code/state out of the address
        if (query.get("state") !== pending.state) return { returned: true, error: "state-mismatch" };
        if (query.has("error")) return { returned: true, error: "denied" };

        const config = readConfig();
        if (!config) return { returned: true, error: "config-lost" };
        try {
            const response = await env.fetch(pending.token, {
                method: "POST",
                body: new URLSearchParams({
                    grant_type: "authorization_code", code: query.get("code"), redirect_uri: returnAddress(),
                    client_id: config.clientId, code_verifier: pending.verifier
                })
            });
            const data = await response.json();
            if (!response.ok || !data.access_token) return { returned: true, error: "token-rejected" };
            session().setItem(KEY_TOKEN, JSON.stringify({ value: data.access_token, expires: Date.now() + (data.expires_in ?? 300) * 1000 - 15000 }));
            return { returned: true };
        } catch {
            // Usually the server does not allow this app's origin (CORS needs a registered https origin).
            return { returned: true, error: "token-unreachable" };
        }
    }

    function signedIn() {
        try {
            const token = JSON.parse(session().getItem(KEY_TOKEN) ?? "null");
            return Boolean(token && token.expires > Date.now());
        } catch {
            return false;
        }
    }

    const signOut = () => session().removeItem(KEY_TOKEN);

    /**
     * Sends an already reviewed body (string). Returns the server's JSON answer. Throws EntryError:
     * unauthorized (no or expired token, or 401), too-large (local limit or 413), no-connection,
     * rejected (422; `detail` = the server's reason), server (any other failure).
     */
    async function send(config, body) {
        const token = JSON.parse(session().getItem(KEY_TOKEN) ?? "null");
        if (!token || token.expires <= Date.now()) throw new EntryError("unauthorized");
        if (new Blob([body]).size > maxBytes) throw new EntryError("too-large");
        let response;
        try {
            response = await env.fetch(`${config.address}/entrada/${encodeURIComponent(config.entry)}/`, {
                method: "POST",
                headers: {
                    Authorization: `Bearer ${token.value}`, "Content-Type": "application/json",
                    ...(config.organization ? { "X-Organizacao": config.organization } : {})
                },
                body
            });
        } catch {
            throw new EntryError("no-connection");
        }
        if (response.status === 401) {
            signOut();
            throw new EntryError("unauthorized");
        }
        const data = await response.json().catch(() => ({}));
        if (response.status === 422) throw new EntryError("rejected", data.error ?? "");
        if (response.status === 413) throw new EntryError("too-large");
        if (!response.ok) throw new EntryError("server");
        return data;
    }

    return { maxBytes, defaultEntry, readConfig, validateConfig, saveConfig, forget, returnAddress, startSignIn, finishSignInIfReturned, signedIn, signOut, send };
}
