-- PILOT-001: local, single-writer-authority, deterministic read-only mock.
-- Not the final wire DTO schema. No secrets or remote credentials belong here.
CREATE TABLE IF NOT EXISTS metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS storage_recovery_receipts (
    generation INTEGER NOT NULL CHECK(generation >= 0),
    recovery_id TEXT NOT NULL PRIMARY KEY,
    reserve_bytes INTEGER NOT NULL CHECK(reserve_bytes > 0),
    receipt_json TEXT NOT NULL,
    timestamp INTEGER NOT NULL CHECK(timestamp >= 0)
);
CREATE TABLE IF NOT EXISTS domains (
    id TEXT PRIMARY KEY,
    issuer_id TEXT NOT NULL,
    epoch INTEGER NOT NULL CHECK(epoch > 0),
    term INTEGER NOT NULL CHECK(term > 0),
    active INTEGER NOT NULL CHECK(active IN (0,1))
);
CREATE TABLE IF NOT EXISTS principals (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK(kind IN ('user','agent','device','service')),
    active INTEGER NOT NULL CHECK(active IN (0,1))
);
CREATE TABLE IF NOT EXISTS memberships (
    domain_id TEXT NOT NULL REFERENCES domains(id),
    principal_id TEXT NOT NULL REFERENCES principals(id),
    active INTEGER NOT NULL CHECK(active IN (0,1)),
    PRIMARY KEY(domain_id,principal_id)
);
CREATE TABLE IF NOT EXISTS capabilities (
    id TEXT PRIMARY KEY,
    domain_id TEXT NOT NULL REFERENCES domains(id),
    provider_id TEXT NOT NULL REFERENCES principals(id),
    version TEXT NOT NULL,
    enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
    FOREIGN KEY(domain_id,provider_id) REFERENCES memberships(domain_id,principal_id)
);
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    domain_id TEXT NOT NULL REFERENCES domains(id),
    owner_id TEXT NOT NULL REFERENCES principals(id),
    FOREIGN KEY(domain_id,owner_id) REFERENCES memberships(domain_id,principal_id)
);
CREATE TABLE IF NOT EXISTS grants (
    id TEXT PRIMARY KEY,
    domain_id TEXT NOT NULL REFERENCES domains(id),
    issuer_id TEXT NOT NULL REFERENCES principals(id),
    subject_id TEXT NOT NULL REFERENCES principals(id),
    audience_id TEXT NOT NULL REFERENCES principals(id),
    capability_id TEXT NOT NULL REFERENCES capabilities(id),
    capability_version TEXT NOT NULL,
    task_id TEXT NOT NULL REFERENCES tasks(id),
    epoch INTEGER NOT NULL CHECK(epoch > 0),
    term INTEGER NOT NULL CHECK(term > 0),
    not_before INTEGER NOT NULL CHECK(not_before >= 0),
    expires_at INTEGER NOT NULL CHECK(expires_at > not_before),
    max_calls INTEGER NOT NULL CHECK(max_calls BETWEEN 1 AND 100),
    calls INTEGER NOT NULL DEFAULT 0 CHECK(calls >= 0 AND calls <= max_calls),
    revoked INTEGER NOT NULL DEFAULT 0 CHECK(revoked IN (0,1)),
    FOREIGN KEY(domain_id,issuer_id) REFERENCES memberships(domain_id,principal_id),
    FOREIGN KEY(domain_id,subject_id) REFERENCES memberships(domain_id,principal_id),
    FOREIGN KEY(domain_id,audience_id) REFERENCES memberships(domain_id,principal_id)
);
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES tasks(id),
    domain_id TEXT NOT NULL REFERENCES domains(id),
    status TEXT NOT NULL CHECK(status IN ('queued','running','succeeded','failed','canceled'))
);
CREATE TABLE IF NOT EXISTS invocations (
    id TEXT PRIMARY KEY,
    domain_id TEXT NOT NULL REFERENCES domains(id),
    run_id TEXT NOT NULL UNIQUE REFERENCES runs(id),
    task_id TEXT NOT NULL REFERENCES tasks(id),
    actor_id TEXT NOT NULL REFERENCES principals(id),
    grant_id TEXT NOT NULL REFERENCES grants(id),
    capability_id TEXT NOT NULL REFERENCES capabilities(id),
    capability_version TEXT NOT NULL,
    unit TEXT NOT NULL CHECK(unit = 'celsius'),
    status TEXT NOT NULL CHECK(status IN ('pending','authorized','dispatching','succeeded','failed','canceled')),
    result_json TEXT,
    CHECK((status = 'succeeded' AND result_json IS NOT NULL) OR (status <> 'succeeded' AND result_json IS NULL))
);
-- Local daemon calls add a distinct durable replay key without changing pilot-1 rows.
CREATE TABLE IF NOT EXISTS local_invocation_bindings (
    domain_id TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    invocation_id TEXT NOT NULL UNIQUE REFERENCES invocations(id),
    instance_id TEXT NOT NULL,
    arguments_digest TEXT NOT NULL,
    PRIMARY KEY(domain_id,actor_id,idempotency_key),
    FOREIGN KEY(domain_id,actor_id) REFERENCES memberships(domain_id,principal_id)
);
CREATE TABLE IF NOT EXISTS audit (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp INTEGER NOT NULL,
    actor_id TEXT NOT NULL,
    domain_id TEXT NOT NULL,
    request_id TEXT NOT NULL,
    action TEXT NOT NULL,
    outcome TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS local_plans (
    id TEXT PRIMARY KEY,
    definition TEXT NOT NULL CHECK(length(definition) BETWEEN 1 AND 32768)
);
-- Append-only at this API/SQL layer. This is not tamper-proof against a DB owner.
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit
BEGIN SELECT RAISE(ABORT,'audit is append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit
BEGIN SELECT RAISE(ABORT,'audit is append-only'); END;
