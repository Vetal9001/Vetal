import { OAuthResourceServer, insufficientScope, type AuthorizationServerBinding } from "@cloudflare/workers-oauth-provider";
import { McpServer } from "@modelcontextprotocol/server";
import { createMcpHandler, getMcpAuthContext } from "agents/mcp/server";
import { env as workerEnv } from "cloudflare:workers";
import { z } from "zod";
import { evaluateApproval, POLICY_VERSION, ROUTINE_ACTIONS, RESERVED_ACTIONS, type ApprovalInput } from "../../shared/policy";
import { ApprovalLedger } from "./ledger";
import type { Env as LedgerEnv } from "./ledger";

type AuthProps = {
  userId: string;
  githubLogin: string;
  ownerPrincipal: string;
  clientId: string;
  scopes: string[];
};

interface Env extends LedgerEnv {
  AUTH_SERVER: AuthorizationServerBinding<AuthProps>;
  AUTH_SERVER_URL: string;
  MCP_SERVER_URL: string;
  OWNER_PRINCIPAL: string;
  ALLOWED_REPOSITORY: string;
  BRANCH_PREFIX: string;
}

function result(value: unknown) {
  return { content: [{ type: "text" as const, text: JSON.stringify(value, null, 2) }] };
}

function denied(message: string) {
  return { isError: true, content: [{ type: "text" as const, text: `DENIED: ${message}` }] };
}

const resourceSchema = z.object({
  repository: z.string(),
  branch: z.string().optional(),
  pull_request: z.number().int().positive().optional(),
  environment: z.string().optional()
}).strict();

function createServer(env: Env) {
  const server = new McpServer({ name: "FOX Approval Gateway", version: "0.2.0" });
  const auth = getMcpAuthContext()?.props as AuthProps | undefined;
  const ledger = env.APPROVAL_LEDGER.get(env.APPROVAL_LEDGER.idFromName("fox-media-global"));
  const ownerCanRead = () => Boolean(auth && auth.ownerPrincipal === env.OWNER_PRINCIPAL && auth.scopes.includes("mcp:read"));
  const ownerCanWrite = () => Boolean(auth && auth.ownerPrincipal === env.OWNER_PRINCIPAL && auth.scopes.includes("mcp:write"));
  const revoked = async () => Boolean(auth?.clientId && await ledger.isRevoked(auth.clientId));

  server.registerTool("fox_get_approval_policy", {
    description: "Read the current FOX MEDIA delegation policy. This tool is read-only.",
    inputSchema: {}
  }, async () => {
    if (!ownerCanRead()) return denied("authenticated owner read access is required.");
    if (await revoked()) return denied("this Claude connector has been revoked.");
    return result({
      policy_version: POLICY_VERSION,
      authenticated_user: auth?.githubLogin ?? "unknown",
      authenticated_identity: { provider: "github", user_id: auth?.userId ?? "unknown", login: auth?.githubLogin ?? "unknown" },
      actor: { type: "oauth_client", client_id: auth?.clientId ?? "unknown" },
      allowed_repository: env.ALLOWED_REPOSITORY,
      allowed_branch_prefix: env.BRANCH_PREFIX,
      automatically_allowed: ROUTINE_ACTIONS,
      explicitly_reserved: RESERVED_ACTIONS,
      one_shot_ttl_minutes: 15,
      budget_eur: 0,
      note: "The gateway records scoped permission decisions. It does not merge, deploy, publish, mutate production data, or spend money."
    });
  });

  server.registerTool("fox_submit_approval", {
    description: "Request a one-shot approval under the owner's standing delegation policy. Only routine actions in the configured repository and isolated branch namespace can be approved.",
    inputSchema: {
      schema_version: z.literal(1),
      request_id: z.string().uuid(),
      action: z.enum(ROUTINE_ACTIONS),
      resource: resourceSchema,
      commit_sha: z.string().regex(/^[0-9a-f]{40}$/),
      scope: z.object({
        operation: z.string().min(1).max(64),
        paths: z.array(z.string()).optional(),
        platforms: z.array(z.string()).optional(),
        environment: z.string().optional()
      }).strict(),
      reason: z.string().min(1).max(1000),
      delegation_policy_version: z.string()
    }
  }, async (input) => {
    if (!ownerCanWrite()) return denied("authenticated owner write access is required.");
    if (await revoked()) return denied("this Claude connector has been revoked.");

    const auditBeforeIssue = await ledger.verifyAudit();
    if (!auditBeforeIssue.valid) return denied("audit chain integrity check failed; approvals are disabled.");

    const request = input as ApprovalInput;
    const decision = evaluateApproval(request, {
      ownerPrincipal: env.OWNER_PRINCIPAL,
      authenticatedUser: auth!.ownerPrincipal,
      clientId: auth!.clientId,
      allowedRepository: env.ALLOWED_REPOSITORY,
      branchPrefix: env.BRANCH_PREFIX
    });
    if (!decision.allowed) return { isError: true, content: [{ type: "text" as const, text: JSON.stringify(decision) }] };

    try {
      const saved = await ledger.submit({
        schema_version: 1,
        request_id: request.request_id,
        actor: { type: "oauth_client", client_id: auth!.clientId },
        owner_principal: env.OWNER_PRINCIPAL,
        authenticated_user: auth!.userId,
        action: request.action,
        resource: request.resource,
        commit_sha: request.commit_sha,
        scope: request.scope,
        reason: request.reason,
        policy_version: decision.policyVersion,
        decision: "ALLOW",
        expires_at: decision.expiresAt
      });
      return result({
        approval: saved,
        execution_performed: false,
        next_step: "The downstream executor must call fox_consume_approval with this exact request_id, action, resource, scope, commit_sha and policy_version immediately before acting."
      });
    } catch (error) {
      return { isError: true, content: [{ type: "text" as const, text: error instanceof Error ? error.message : "Approval ledger failed closed." }] };
    }
  });

  server.registerTool("fox_consume_approval", {
    description: "Atomically consume a one-shot approval. The exact action, resource, scope, commit SHA, issuing Claude connector and current policy version must match; expired, reused, revoked or mismatched approvals are denied.",
    inputSchema: {
      request_id: z.string().uuid(),
      action: z.enum(ROUTINE_ACTIONS),
      resource: resourceSchema,
      scope: z.object({
        operation: z.string().min(1).max(64),
        paths: z.array(z.string()).optional(),
        platforms: z.array(z.string()).optional(),
        environment: z.string().optional()
      }).strict(),
      commit_sha: z.string().regex(/^[0-9a-f]{40}$/),
      policy_version: z.literal(POLICY_VERSION)
    }
  }, async (input) => {
    if (!ownerCanWrite()) return denied("authenticated owner write access is required.");
    if (await revoked()) return denied("this Claude connector has been revoked.");
    const auditBeforeConsume = await ledger.verifyAudit();
    if (!auditBeforeConsume.valid) return denied("audit chain integrity check failed; approval consumption is disabled.");
    try {
      const request = input as {
        request_id: string;
        action: string;
        resource: Record<string, unknown>;
        scope: Record<string, unknown>;
        commit_sha: string;
        policy_version: string;
      };
      return result(await ledger.consume({
        request_id: request.request_id,
        action: request.action,
        resource: request.resource,
        scope: request.scope,
        commit_sha: request.commit_sha,
        clientId: auth!.clientId,
        policyVersion: request.policy_version
      }));
    } catch (error) {
      return denied(error instanceof Error ? error.message : "approval consumption failed closed.");
    }
  });

  server.registerTool("fox_get_approval_status", {
    description: "Read the status of a previously submitted approval request and verify the audit chain.",
    inputSchema: { request_id: z.string().uuid() }
  }, async ({ request_id }) => {
    if (!ownerCanRead()) return denied("authenticated owner read access is required.");
    if (await revoked()) return denied("this Claude connector has been revoked.");
    const [approval, audit] = await Promise.all([ledger.status(request_id), ledger.verifyAudit()]);
    return result({ approval, audit_integrity: audit });
  });

  server.registerTool("fox_revoke_agent", {
    description: "Immediately revoke this authenticated Claude connector's delegated gateway permissions.",
    inputSchema: { confirm: z.literal(true) }
  }, async () => {
    if (!ownerCanWrite()) return denied("authenticated owner write access is required.");
    return result(await ledger.revoke(auth!.clientId));
  });

  return server;
}

const mcpHandler = (env: Env) => createMcpHandler(() => createServer(env));

export { ApprovalLedger };

export default new OAuthResourceServer<Env, AuthProps>({
  resourceMetadata: {
    resource: (workerEnv as unknown as { MCP_SERVER_URL: string }).MCP_SERVER_URL,
    authorization_servers: [(workerEnv as unknown as { AUTH_SERVER_URL: string }).AUTH_SERVER_URL]
  },
  requiredScopes: ["mcp:read"],
  validateToken: (env) => env.AUTH_SERVER.validateToken,
  handler: {
    fetch(request, env, ctx) {
      if (!ctx.auth.scope.includes("mcp:read")) return insufficientScope(ctx.auth, ["mcp:read"]);
      return mcpHandler(env)(request, env, ctx);
    }
  }
});
