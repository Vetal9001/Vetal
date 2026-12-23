import { DurableObject } from "cloudflare:workers";

export interface ApprovalRecord {
  schema_version: 1;
  request_id: string;
  actor: { type: "oauth_client"; client_id: string };
  owner_principal: string;
  authenticated_user: string;
  action: string;
  resource: Record<string, unknown>;
  commit_sha: string;
  scope: Record<string, unknown>;
  reason: string;
  policy_version: string;
  decision: "ALLOW";
  issued_at: string;
  expires_at: string;
  nonce: string;
  sequence: number;
  previous_record_hash: string;
  record_hash: string;
}

type AuditEntry = {
  event_type: string;
  request_id: string;
  sequence: number;
  issued_at: string;
  previous_record_hash: string;
  record_hash: string;
  [key: string]: unknown;
};

export type ApprovalSubmission = Omit<ApprovalRecord, "nonce" | "issued_at" | "sequence" | "previous_record_hash" | "record_hash">;

export interface Env {
  APPROVAL_LEDGER: DurableObjectNamespace<ApprovalLedger>;
}

async function sha256(value: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value && typeof value === "object") {
    const object = value as Record<string, unknown>;
    return `{${Object.keys(object).sort().map((key) => `${JSON.stringify(key)}:${canonical(object[key])}`).join(",")}}`;
  }
  const encoded = JSON.stringify(value);
  if (encoded === undefined) throw new TypeError("Audit records must contain JSON values only.");
  return encoded;
}

export class ApprovalLedger extends DurableObject<Env> {
  async submit(record: ApprovalSubmission) {
    return this.ctx.storage.transaction(async (txn) => {
      const key = `approval:${record.request_id}`;
      const existing = await txn.get<ApprovalRecord>(key);
      if (existing) {
        const priorInput = Object.fromEntries(Object.keys(record).map((field) => [field, (existing as unknown as Record<string, unknown>)[field]]));
        if (canonical(priorInput) !== canonical(record)) throw new Error("request_id already exists with different content");
        return { ...existing, idempotent_replay: true };
      }

      const sequence = ((await txn.get<number>("audit:sequence")) ?? 0) + 1;
      const previous = (await txn.get<string>("audit:last")) ?? "GENESIS";
      const unsigned = {
        ...record,
        nonce: crypto.randomUUID(),
        event_type: "approval_issued",
        sequence,
        previous_record_hash: previous,
        issued_at: new Date().toISOString()
      };
      const recordHash = await sha256(canonical(unsigned));
      const saved = { ...unsigned, record_hash: recordHash };
      await txn.put(key, saved);
      await txn.put(`audit:record:${sequence.toString().padStart(12, "0")}`, saved);
      await txn.put("audit:sequence", sequence);
      await txn.put("audit:last", recordHash);
      return { ...saved, idempotent_replay: false };
    });
  }

  async consume(input: { request_id: string; action: string; resource: Record<string, unknown>; scope: Record<string, unknown>; commit_sha: string; clientId: string; policyVersion: string }) {
    return this.ctx.storage.transaction(async (txn) => {
      const approval = await txn.get<ApprovalRecord>(`approval:${input.request_id}`);
      if (!approval) throw new Error("approval request not found");
      if (Date.parse(approval.expires_at) <= Date.now()) throw new Error("approval expired");
      if (approval.actor.client_id !== input.clientId) throw new Error("approval belongs to a different authenticated Claude connector");
      if (approval.policy_version !== input.policyVersion) throw new Error("approval was issued under a stale delegation policy");
      if (approval.action !== input.action || approval.commit_sha !== input.commit_sha ||
          canonical(approval.resource) !== canonical(input.resource) ||
          canonical(approval.scope) !== canonical(input.scope)) {
        throw new Error("approval scope does not exactly match the requested action, resource, scope and commit SHA");
      }
      if (await txn.get(`approval:consumed:${input.request_id}`)) throw new Error("approval has already been consumed");

      const sequence = ((await txn.get<number>("audit:sequence")) ?? 0) + 1;
      const previous = (await txn.get<string>("audit:last")) ?? "GENESIS";
      const unsigned = {
        event_type: "approval_consumed",
        request_id: input.request_id,
        action: input.action,
        resource: input.resource,
        scope: input.scope,
        commit_sha: input.commit_sha,
        sequence,
        previous_record_hash: previous,
        issued_at: new Date().toISOString()
      };
      const recordHash = await sha256(canonical(unsigned));
      const event = { ...unsigned, record_hash: recordHash };
      await txn.put(`approval:consumed:${input.request_id}`, event);
      await txn.put(`audit:record:${sequence.toString().padStart(12, "0")}`, event);
      await txn.put("audit:sequence", sequence);
      await txn.put("audit:last", recordHash);
      return { consumed: true, approval, consumption_record_hash: recordHash };
    });
  }

  async status(requestId: string) {
    const record = await this.ctx.storage.get<ApprovalRecord>(`approval:${requestId}`);
    if (!record) return null;
    const consumed = await this.ctx.storage.get(`approval:consumed:${requestId}`);
    return {
      ...record,
      decision: Date.parse(record.expires_at) <= Date.now() ? "EXPIRED" : consumed ? "CONSUMED" : "ALLOW"
    };
  }

  async verifyAudit() {
    const records = await this.ctx.storage.list<AuditEntry>({ prefix: "audit:record:" });
    let previous = "GENESIS";
    let count = 0;
    for (const record of records.values()) {
      const { record_hash, ...unsigned } = record;
      if (record.previous_record_hash !== previous || await sha256(canonical(unsigned)) !== record_hash) {
        return { valid: false, records_checked: count + 1, last_hash: previous };
      }
      previous = record_hash;
      count += 1;
    }
    const storedLast = (await this.ctx.storage.get<string>("audit:last")) ?? "GENESIS";
    return { valid: storedLast === previous, records_checked: count, last_hash: previous };
  }

  async revoke(clientId: string) {
    return this.ctx.storage.transaction(async (txn) => {
      const key = `revoked:${clientId}`;
      const prior = await txn.get<{ revoked_at: string; client_id: string }>(key);
      if (prior) return { revoked: true, client_id: clientId, already_revoked: true };
      const sequence = ((await txn.get<number>("audit:sequence")) ?? 0) + 1;
      const previous = (await txn.get<string>("audit:last")) ?? "GENESIS";
      const unsigned = {
        event_type: "agent_revoked",
        request_id: `revoke:${clientId}`,
        client_id: clientId,
        sequence,
        previous_record_hash: previous,
        issued_at: new Date().toISOString()
      };
      const recordHash = await sha256(canonical(unsigned));
      const event = { ...unsigned, record_hash: recordHash };
      await txn.put(key, { revoked_at: unsigned.issued_at, client_id: clientId });
      await txn.put(`audit:record:${sequence.toString().padStart(12, "0")}`, event);
      await txn.put("audit:sequence", sequence);
      await txn.put("audit:last", recordHash);
      return { revoked: true, client_id: clientId, already_revoked: false };
    });
  }

  async isRevoked(clientId: string): Promise<boolean> {
    return (await this.ctx.storage.get(`revoked:${clientId}`)) !== undefined;
  }
}
