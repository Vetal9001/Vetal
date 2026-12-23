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
  sequence: number;
  previous_record_hash: string;
  record_hash: string;
}

export type ApprovalSubmission = Omit<ApprovalRecord, "issued_at" | "sequence" | "previous_record_hash" | "record_hash">;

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
  return JSON.stringify(value);
}

export class ApprovalLedger extends DurableObject<Env> {
  async submit(record: ApprovalSubmission) {
    return this.ctx.storage.transaction(async (txn) => {
      const key = `approval:${record.request_id}`;
      const existing = await txn.get<ApprovalRecord>(key);
      if (existing) {
        const priorInput = Object.fromEntries(Object.keys(record).map((field) => [field, (existing as unknown as Record<string, unknown>)[field]]));
        if (canonical(priorInput) !== canonical(record)) {
          throw new Error("request_id already exists with different content");
        }
        return { ...existing, idempotent_replay: true };
      }

      const sequence = ((await txn.get<number>("audit:sequence")) ?? 0) + 1;
      const previous = (await txn.get<string>("audit:last")) ?? "GENESIS";
      const unsigned = {
        ...record,
        sequence,
        previous_record_hash: previous,
        issued_at: new Date().toISOString()
      };
      const recordHash = await sha256(canonical(unsigned));
      const saved: ApprovalRecord = { ...unsigned, record_hash: recordHash };
      await txn.put(key, saved);
      await txn.put(`audit:record:${sequence.toString().padStart(12, "0")}`, saved);
      await txn.put("audit:sequence", sequence);
      await txn.put("audit:last", recordHash);
      return { ...saved, idempotent_replay: false };
    });
  }

  async status(requestId: string) {
    const record = await this.ctx.storage.get<ApprovalRecord>(`approval:${requestId}`);
    if (!record) return null;
    if (Date.parse(record.expires_at) <= Date.now()) return { ...record, decision: "EXPIRED" as const };
    return record;
  }

  async verifyAudit() {
    const records = await this.ctx.storage.list<ApprovalRecord>({ prefix: "audit:record:" });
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
    await this.ctx.storage.put(`revoked:${clientId}`, {
      revoked_at: new Date().toISOString(),
      client_id: clientId
    });
    return { revoked: true, client_id: clientId };
  }

  async isRevoked(clientId: string): Promise<boolean> {
    return (await this.ctx.storage.get(`revoked:${clientId}`)) !== undefined;
  }
}
