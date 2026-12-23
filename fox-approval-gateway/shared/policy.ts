export const POLICY_VERSION = "fox-delegation-v1";

export const ROUTINE_ACTIONS = [
  "inspect_repository",
  "run_tests",
  "edit_documentation",
  "create_isolated_branch",
  "create_draft_pr",
  "rerun_ci"
] as const;

export const RESERVED_ACTIONS = [
  "merge_draft_pr",
  "publish_release",
  "deploy_production",
  "mutate_production_d1",
  "publish_social",
  "change_credentials",
  "change_repository_security",
  "spend_money"
] as const;

export type RoutineAction = (typeof ROUTINE_ACTIONS)[number];

export interface ApprovalInput {
  schema_version: 1;
  request_id: string;
  action: string;
  resource: {
    repository: string;
    branch?: string;
    pull_request?: number;
    environment?: string;
  };
  commit_sha: string;
  scope: {
    operation: string;
    paths?: string[];
    platforms?: string[];
    environment?: string;
  };
  reason: string;
  delegation_policy_version: string;
}

export interface PolicyContext {
  ownerPrincipal: string;
  authenticatedUser: string;
  clientId: string;
  allowedRepository: string;
  branchPrefix: string;
  now?: number;
}

export type PolicyDecision =
  | { allowed: true; expiresAt: string; policyVersion: string; rationale: string }
  | { allowed: false; policyVersion: string; rationale: string };

export function evaluateApproval(input: ApprovalInput, context: PolicyContext): PolicyDecision {
  const deny = (rationale: string): PolicyDecision => ({
    allowed: false,
    policyVersion: POLICY_VERSION,
    rationale
  });

  if (context.authenticatedUser.toLowerCase() !== context.ownerPrincipal.toLowerCase()) {
    return deny("Authenticated identity is not the configured owner.");
  }
  if (input.resource.repository !== context.allowedRepository) {
    return deny("Repository is outside the standing delegation allowlist.");
  }
  if (input.delegation_policy_version !== POLICY_VERSION) {
    return deny("Delegation policy version is stale or unknown.");
  }
  if (!ROUTINE_ACTIONS.includes(input.action as RoutineAction)) {
    return deny("Action is reserved or not explicitly included in routine delegation.");
  }
  if (["create_isolated_branch", "edit_documentation", "create_draft_pr"].includes(input.action)) {
    const branch = input.resource.branch ?? "";
    if (!branch.startsWith(context.branchPrefix)) {
      return deny("Branch is outside the isolated delegated branch namespace.");
    }
  }
  if (input.resource.environment && input.resource.environment.toLowerCase() === "production") {
    return deny("Production resources are never covered by routine delegation.");
  }
  if (!/^[0-9a-f]{40}$/.test(input.commit_sha)) {
    return deny("A full immutable commit SHA is required.");
  }
  if (!input.scope.operation.trim() || !input.reason.trim()) {
    return deny("Exact operation and reason are required.");
  }

  const expiresAt = new Date((context.now ?? Date.now()) + 15 * 60 * 1000).toISOString();
  return {
    allowed: true,
    expiresAt,
    policyVersion: POLICY_VERSION,
    rationale: "Allowed by the narrow routine delegation policy; no merge, publication, production, credential, security, or spending authority is granted."
  };
}
