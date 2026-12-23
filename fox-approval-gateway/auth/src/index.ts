import {
  AuthorizationError,
  OAuthAuthorizationServer
} from "@cloudflare/workers-oauth-provider";
import { WorkerEntrypoint } from "cloudflare:workers";

interface Env {
  OAUTH_KV: KVNamespace;
  ISSUER: string;
  MCP_SERVER_URL: string;
  GITHUB_CLIENT_ID: string;
  GITHUB_CLIENT_SECRET: string;
  OWNER_GITHUB_ID: string;
  OWNER_GITHUB_LOGIN: string;
  OWNER_PRINCIPAL: string;
  CONSENT_SECRET: string;
}

type OwnerSession = { githubId: string; login: string };
const SCOPES = ["mcp:read", "mcp:write", "offline_access"];
const CALLBACK_PATH = "/github/callback";
const SESSION_TTL_SECONDS = 8 * 60 * 60;
const STATE_TTL_SECONDS = 10 * 60;

function escapeHtml(value: string): string {
  return value.replace(/[&<>"']/g, (char) => `&#${char.charCodeAt(0)};`);
}

function randomToken(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(32));
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

function cookieValue(request: Request, name: string): string | undefined {
  const cookie = request.headers.get("Cookie") ?? "";
  for (const part of cookie.split(";")) {
    const [key, ...value] = part.trim().split("=");
    if (key === name) return value.join("=");
  }
  return undefined;
}

async function authenticatedOwner(request: Request, env: Env): Promise<OwnerSession | null> {
  const sessionId = cookieValue(request, "__Host-fox_owner_session");
  if (!sessionId || !/^[a-f0-9]{64}$/.test(sessionId)) return null;
  const raw = await env.OAUTH_KV.get(`owner-session:${sessionId}`);
  if (!raw) return null;
  try {
    const session = JSON.parse(raw) as OwnerSession;
    if (session.githubId !== env.OWNER_GITHUB_ID || session.login.toLowerCase() !== env.OWNER_GITHUB_LOGIN.toLowerCase()) return null;
    return session;
  } catch {
    return null;
  }
}

function consentPage(details: {
  clientName: string;
  clientDomain?: string;
  redirectHost: string;
  redirectIsLoopback: boolean;
  scope: string[];
}, handle: string): string {
  const scopes = details.scope.map((scope) =>
    `<label><input type="checkbox" name="scope" value="${escapeHtml(scope)}" checked> ${escapeHtml(scope)}</label>`
  ).join("<br>");
  return `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FOX Approval Gateway access</title><body style="font:16px system-ui;max-width:620px;margin:48px auto;padding:0 20px;background:#111;color:#eee"><h1>FOX Approval Gateway</h1><p>GitHub owner verified: <strong>${escapeHtml(envSafeLogin(details.clientName))}</strong> is authorizing <strong>${escapeHtml(details.clientName)}</strong>.</p><p>Verified client domain: ${escapeHtml(details.clientDomain ?? "Not verified")}.</p><p>Redirect destination: <strong>${escapeHtml(details.redirectHost)}</strong>${details.redirectIsLoopback ? " (local application)" : ""}</p><form method="post" action="/authorize"><input type="hidden" name="handle" value="${escapeHtml(handle)}"><h2>Requested permissions</h2>${scopes}<p>Routine delegated permissions only. This does not grant merge, production deployment, publication, credential changes, security-setting changes, or spending authority.</p><button name="decision" value="approve" style="padding:12px 20px">Approve selected access</button> <button name="decision" value="deny" style="padding:12px 20px">Deny</button></form></body></html>`;
}

function envSafeLogin(value: string): string {
  return value;
}

function makeAuthorizationServer(env: Env) {
  return new OAuthAuthorizationServer<Env>({
    issuer: env.ISSUER,
    resources: [env.MCP_SERVER_URL],
    scopesSupported: SCOPES,
    clientIdMetadataDocumentEnabled: true,
    clientRegistrationEndpoint: "/oauth/register"
  });
}

export default class AuthServer extends WorkerEntrypoint<Env> {
  private callbackUrl(requestUrl: URL): string {
    return `${requestUrl.origin}${CALLBACK_PATH}`;
  }

  private async beginGitHubLogin(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    const returnTo = url.searchParams.get("return_to") ?? "/authorize";
    const destination = new URL(returnTo, url.origin);
    if (destination.origin !== url.origin || destination.pathname !== "/authorize") {
      return new Response("Invalid return destination.", { status: 400 });
    }
    const state = randomToken();
    await env.OAUTH_KV.put(`github-oauth-state:${state}`, destination.pathname + destination.search, { expirationTtl: STATE_TTL_SECONDS });
    const authorize = new URL("https://github.com/login/oauth/authorize");
    authorize.searchParams.set("client_id", env.GITHUB_CLIENT_ID);
    authorize.searchParams.set("redirect_uri", this.callbackUrl(url));
    authorize.searchParams.set("scope", "read:user");
    authorize.searchParams.set("state", state);
    return Response.redirect(authorize.toString(), 302);
  }

  private async finishGitHubLogin(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    const state = url.searchParams.get("state") ?? "";
    const code = url.searchParams.get("code") ?? "";
    if (!/^[a-f0-9]{64}$/.test(state) || !code) return new Response("Invalid GitHub OAuth callback.", { status: 400 });

    const stateKey = `github-oauth-state:${state}`;
    const returnTo = await env.OAUTH_KV.get(stateKey);
    await env.OAUTH_KV.delete(stateKey);
    if (!returnTo) return new Response("OAuth state is expired or has already been used.", { status: 403 });

    const tokenResponse = await fetch("https://github.com/login/oauth/access_token", {
      method: "POST",
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      body: JSON.stringify({
        client_id: env.GITHUB_CLIENT_ID,
        client_secret: env.GITHUB_CLIENT_SECRET,
        code,
        redirect_uri: this.callbackUrl(url)
      })
    });
    if (!tokenResponse.ok) return new Response("GitHub token exchange failed.", { status: 502 });
    const tokenData = await tokenResponse.json() as { access_token?: string; error?: string };
    if (!tokenData.access_token) return new Response("GitHub did not issue an access token.", { status: 403 });

    const userResponse = await fetch("https://api.github.com/user", {
      headers: {
        Authorization: `Bearer ${tokenData.access_token}`,
        Accept: "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "FOX-Approval-Gateway"
      }
    });
    if (!userResponse.ok) return new Response("Could not verify the GitHub account.", { status: 502 });
    const githubUser = await userResponse.json() as { id?: number; login?: string };
    const githubId = String(githubUser.id ?? "");
    const login = githubUser.login ?? "";
    if (githubId !== env.OWNER_GITHUB_ID || login.toLowerCase() !== env.OWNER_GITHUB_LOGIN.toLowerCase()) {
      return new Response("This GitHub account is not authorized as the FOX MEDIA owner.", { status: 403 });
    }

    const sessionId = randomToken();
    await env.OAUTH_KV.put(`owner-session:${sessionId}`, JSON.stringify({ githubId, login }), { expirationTtl: SESSION_TTL_SECONDS });
    const headers = new Headers({ Location: new URL(returnTo, url.origin).toString() });
    headers.append("Set-Cookie", `__Host-fox_owner_session=${sessionId}; Path=/; Max-Age=${SESSION_TTL_SECONDS}; HttpOnly; Secure; SameSite=Lax`);
    return new Response(null, { status: 302, headers });
  }

  async fetch(request: Request): Promise<Response> {
    const url = new URL(request.url);
    if (url.pathname === "/github/login" && request.method === "GET") return this.beginGitHubLogin(request, this.env);
    if (url.pathname === CALLBACK_PATH && request.method === "GET") return this.finishGitHubLogin(request, this.env);
    if (url.pathname === "/github/logout" && request.method === "POST") {
      const sessionId = cookieValue(request, "__Host-fox_owner_session");
      if (sessionId) await this.env.OAUTH_KV.delete(`owner-session:${sessionId}`);
      return new Response("Signed out.", {
        status: 200,
        headers: { "Set-Cookie": "__Host-fox_owner_session=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax" }
      });
    }

    const authorizationServer = makeAuthorizationServer(this.env);
    if (url.pathname !== "/authorize") return authorizationServer.fetch(request, this.env, this.ctx);

    const owner = await authenticatedOwner(request, this.env);
    if (!owner) {
      if (request.method !== "GET") return new Response("Owner session required. Restart authorization from Claude.", { status: 401 });
      const login = new URL("/github/login", url.origin);
      login.searchParams.set("return_to", url.pathname + url.search);
      return Response.redirect(login.toString(), 302);
    }

    try {
      const oauth = authorizationServer.getOAuthApi(this.env);
      const subject = `github:${owner.githubId}`;
      if (request.method === "GET") {
        const authRequest = await oauth.parseAuthRequest(request);
        const remember = { secret: this.env.CONSENT_SECRET, subject };
        if (await oauth.isConsentRemembered(request, authRequest, remember)) {
          const { redirectTo } = await oauth.completeAuthorization({
            request: authRequest,
            userId: subject,
            metadata: { ownerPrincipal: this.env.OWNER_PRINCIPAL },
            scope: authRequest.scope.filter((scope) => SCOPES.includes(scope)),
            props: {
              userId: owner.githubId,
              githubLogin: owner.login,
              ownerPrincipal: this.env.OWNER_PRINCIPAL,
              clientId: authRequest.clientId,
              scopes: authRequest.scope.filter((scope) => SCOPES.includes(scope))
            }
          });
          return Response.redirect(redirectTo, 302);
        }
        const details = await oauth.describeConsent(authRequest);
        const consent = await oauth.beginConsent(authRequest);
        consent.headers.set("Content-Type", "text/html; charset=utf-8");
        return new Response(consentPage(details, consent.handle), { headers: consent.headers });
      }

      if (request.method === "POST") {
        const form = await request.formData();
        const handle = String(form.get("handle") ?? "");
        if (form.get("decision") !== "approve") {
          const denied = await oauth.denyConsent(request, handle);
          return new Response(null, { status: 302, headers: denied.headers });
        }
        const approved = await oauth.approveConsent(request, handle, {
          scope: form.getAll("scope").map(String).filter((scope) => SCOPES.includes(scope)),
          remember: { secret: this.env.CONSENT_SECRET, subject }
        });
        const { redirectTo } = await oauth.completeAuthorization({
          request: approved.request,
          userId: subject,
          metadata: { ownerPrincipal: this.env.OWNER_PRINCIPAL },
          scope: approved.request.scope.filter((scope) => SCOPES.includes(scope)),
          props: {
            userId: owner.githubId,
            githubLogin: owner.login,
            ownerPrincipal: this.env.OWNER_PRINCIPAL,
            clientId: approved.request.clientId,
            scopes: approved.request.scope.filter((scope) => SCOPES.includes(scope))
          }
        });
        approved.headers.set("Location", redirectTo);
        return new Response(null, { status: 302, headers: approved.headers });
      }
      return new Response("Method not allowed", { status: 405 });
    } catch (error) {
      if (error instanceof AuthorizationError && error.redirectTo) return Response.redirect(error.redirectTo, 302);
      const message = error instanceof Error ? error.message : "Authorization failed.";
      return new Response(escapeHtml(message), { status: 403, headers: { "Content-Type": "text/plain; charset=utf-8" } });
    }
  }

  validateToken(resource: string, token: string) {
    return makeAuthorizationServer(this.env).validateToken(resource, token, this.env);
  }
}
