import {
  AuthorizationError,
  OAuthAuthorizationServer,
  type AuthorizationServerBinding
} from "@cloudflare/workers-oauth-provider";
import { WorkerEntrypoint } from "cloudflare:workers";
import { createRemoteJWKSet, jwtVerify } from "jose";

interface Env {
  OAUTH_KV: KVNamespace;
  ISSUER: string;
  MCP_SERVER_URL: string;
  ACCESS_TEAM_DOMAIN: string;
  ACCESS_AUD: string;
  OWNER_EMAIL: string;
  OWNER_PRINCIPAL: string;
  CONSENT_SECRET: string;
}

const SCOPES = ["mcp:read", "mcp:write", "offline_access"];

function escapeHtml(value: string): string {
  return value.replace(/[&<>"']/g, (char) => `&#${char.charCodeAt(0)};`);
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
  return `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FOX Approval Gateway access</title><body style="font:16px system-ui;max-width:620px;margin:48px auto;padding:0 20px;background:#111;color:#eee"><h1>FOX Approval Gateway</h1><p><strong>${escapeHtml(details.clientName)}</strong> requests access.</p><p>Verified client domain: ${escapeHtml(details.clientDomain ?? "Not verified")}.</p><p>Redirect destination: <strong>${escapeHtml(details.redirectHost)}</strong>${details.redirectIsLoopback ? " (local application)" : ""}</p><form method="post" action="/authorize"><input type="hidden" name="handle" value="${escapeHtml(handle)}"><h2>Requested permissions</h2>${scopes}<p>Routine delegated permissions only. This does not grant merge, production deployment, publication, credential changes, security-setting changes, or spending authority.</p><button name="decision" value="approve" style="padding:12px 20px">Approve selected access</button> <button name="decision" value="deny" style="padding:12px 20px">Deny</button></form></body></html>`;
}

async function authenticatedOwner(request: Request, env: Env): Promise<{ email: string; sub: string }> {
  const assertion = request.headers.get("Cf-Access-Jwt-Assertion");
  if (!assertion) throw new Error("Cloudflare Access authentication is required.");
  const teamDomain = new URL(env.ACCESS_TEAM_DOMAIN).origin;
  const jwks = createRemoteJWKSet(new URL(`${teamDomain}/cdn-cgi/access/certs`));
  const { payload } = await jwtVerify(assertion, jwks, {
    issuer: teamDomain,
    audience: env.ACCESS_AUD
  });
  const email = typeof payload.email === "string" ? payload.email.toLowerCase() : "";
  if (!email || email !== env.OWNER_EMAIL.toLowerCase()) {
    throw new Error("Authenticated identity is not the configured FOX MEDIA owner.");
  }
  const sub = typeof payload.sub === "string" ? payload.sub : email;
  return { email, sub };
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
  async fetch(request: Request): Promise<Response> {
    const url = new URL(request.url);
    const authorizationServer = makeAuthorizationServer(this.env);
    if (url.pathname !== "/authorize") {
      return authorizationServer.fetch(request, this.env, this.ctx);
    }

    try {
      const owner = await authenticatedOwner(request, this.env);
      const oauth = authorizationServer.getOAuthApi(this.env);

      if (request.method === "GET") {
        const authRequest = await oauth.parseAuthRequest(request);
        const remember = { secret: this.env.CONSENT_SECRET, subject: owner.sub };
        if (await oauth.isConsentRemembered(request, authRequest, remember)) {
          const { redirectTo } = await oauth.completeAuthorization({
            request: authRequest,
            userId: owner.sub,
            metadata: { ownerPrincipal: this.env.OWNER_PRINCIPAL },
            scope: authRequest.scope.filter((scope) => SCOPES.includes(scope)),
            props: {
              userId: owner.sub,
              email: owner.email,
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
          remember: { secret: this.env.CONSENT_SECRET, subject: owner.sub }
        });
        const { redirectTo } = await oauth.completeAuthorization({
          request: approved.request,
          userId: owner.sub,
          metadata: { ownerPrincipal: this.env.OWNER_PRINCIPAL },
          scope: approved.request.scope.filter((scope) => SCOPES.includes(scope)),
          props: {
            userId: owner.sub,
            email: owner.email,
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
