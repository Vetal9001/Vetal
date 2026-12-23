import { describe, expect, it } from "vitest";
import { evaluateApproval, POLICY_VERSION, type ApprovalInput } from "../shared/policy";

const context = {
  ownerPrincipal: "Vetal9001",
  authenticatedUser: "Vetal9001",
  clientId: "claude-connector",
  allowedRepository: "Vetal9001/Vetal",
  branchPrefix: "claude/fox-",
  now: Date.parse("2026-12-23T12:00:00.000Z")
};

const request: ApprovalInput = {
  schema_version: 1,
  request_id: "8a8b8d44-9f4d-4ed1-8c26-3e6e13c1d9a1",
  action: "create_draft_pr",
  resource: { repository: "Vetal9001/Vetal", branch: "claude/fox-feature" },
  commit_sha: "b".repeat(40),
  scope: { operation: "create draft pull request" },
  reason: "Implement an isolated feature and run tests.",
  delegation_policy_version: POLICY_VERSION
};

describe("FOX standing delegation policy", () => {
  it("allows an exact routine action in the approved repository", () => {
    const result = evaluateApproval(request, context);
    expect(result.allowed).toBe(true);
    if (result.allowed) expect(Date.parse(result.expiresAt)).toBe(context.now + 900_000);
  });

  it("denies merges, production deployment and publication", () => {
    for (const action of ["merge_draft_pr", "deploy_production", "publish_social"]) {
      expect(evaluateApproval({ ...request, action }, context).allowed).toBe(false);
    }
  });

  it("denies a different repository", () => {
    expect(evaluateApproval({
      ...request,
      resource: { repository: "attacker/other", branch: "claude/fox-x" }
    }, context).allowed).toBe(false);
  });

  it("denies an unapproved branch namespace for documentation edits", () => {
    expect(evaluateApproval({
      ...request,
      action: "edit_documentation",
      resource: { repository: "Vetal9001/Vetal", branch: "main" },
      scope: { operation: "modify documentation files", paths: ["docs/notes.md"] }
    }, context).allowed).toBe(false);
  });

  it("denies documentation edits outside Markdown/docs paths", () => {
    expect(evaluateApproval({
      ...request,
      action: "edit_documentation",
      scope: { operation: "modify documentation files", paths: ["src/index.ts"] }
    }, context).allowed).toBe(false);
  });

  it("denies operation relabelling and production scope escalation", () => {
    expect(evaluateApproval({
      ...request,
      scope: { operation: "deploy production" }
    }, context).allowed).toBe(false);
    expect(evaluateApproval({
      ...request,
      scope: { ...request.scope, environment: "Production" }
    }, context).allowed).toBe(false);
    expect(evaluateApproval({
      ...request,
      resource: { ...request.resource, environment: "unknown-env" }
    }, context).allowed).toBe(false);
  });

  it("denies identity mismatch and stale policy", () => {
    expect(evaluateApproval(request, { ...context, authenticatedUser: "intruder" }).allowed).toBe(false);
    expect(evaluateApproval({ ...request, delegation_policy_version: "old" }, context).allowed).toBe(false);
  });

  it("denies malformed SHA and malformed branch names", () => {
    expect(evaluateApproval({ ...request, commit_sha: "bad" }, context).allowed).toBe(false);
    expect(evaluateApproval({
      ...request,
      resource: { repository: "Vetal9001/Vetal", branch: "claude/fox-../main" }
    }, context).allowed).toBe(false);
  });
});
