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
-- One local event stream per run. Invocation events share their parent run stream.
-- Existing runs get a new stream at migration with history_complete=0.
CREATE TABLE IF NOT EXISTS event_streams (
    domain_id TEXT NOT NULL REFERENCES domains(id),
    source_id TEXT NOT NULL CHECK(length(source_id)=68 AND substr(source_id,1,4)='run:' AND substr(source_id,5) NOT GLOB '*[^0-9a-f]*'),
    last_sequence INTEGER NOT NULL DEFAULT 0 CHECK(last_sequence >= 0),
    history_complete INTEGER NOT NULL CHECK(history_complete IN (0,1)),
    PRIMARY KEY(domain_id,source_id)
);
CREATE TABLE IF NOT EXISTS lifecycle_events (
    id TEXT PRIMARY KEY CHECK(length(id)=70 AND substr(id,1,6)='event:' AND substr(id,7) NOT GLOB '*[^0-9a-f]*'),
    domain_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    sequence INTEGER NOT NULL CHECK(sequence > 0),
    event_type TEXT NOT NULL CHECK(event_type IN ('run.created','run.state_changed','invocation.created','invocation.state_changed')),
    occurred_at TEXT NOT NULL CHECK(length(occurred_at) = 20 AND substr(occurred_at,20,1)='Z'),
    correlation_id TEXT NOT NULL CHECK(
        length(correlation_id) BETWEEN 3 AND 128
        AND correlation_id GLOB '[a-z]*:*'
        AND substr(correlation_id,1,instr(correlation_id,':')-1) NOT GLOB '*[^a-z0-9_-]*'
        AND substr(correlation_id,instr(correlation_id,':')+1) <> ''
        AND substr(correlation_id,instr(correlation_id,':')+1) NOT GLOB '*[^A-Za-z0-9._-]*'
    ),
    payload_json TEXT NOT NULL CHECK(length(CAST(payload_json AS BLOB)) BETWEEN 2 AND 2048 AND json_valid(payload_json)),
    UNIQUE(domain_id,source_id,sequence),
    FOREIGN KEY(domain_id,source_id) REFERENCES event_streams(domain_id,source_id)
);
CREATE INDEX IF NOT EXISTS lifecycle_events_page
    ON lifecycle_events(domain_id,source_id,sequence);
CREATE TRIGGER IF NOT EXISTS lifecycle_events_sequence_guard
BEFORE INSERT ON lifecycle_events
WHEN NEW.sequence <> (SELECT last_sequence FROM event_streams
                      WHERE domain_id=NEW.domain_id AND source_id=NEW.source_id)
BEGIN SELECT RAISE(ABORT,'event sequence must match the stream head'); END;
CREATE TRIGGER IF NOT EXISTS lifecycle_events_no_update BEFORE UPDATE ON lifecycle_events
BEGIN SELECT RAISE(ABORT,'lifecycle events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS lifecycle_events_no_delete BEFORE DELETE ON lifecycle_events
BEGIN SELECT RAISE(ABORT,'lifecycle events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS event_streams_monotonic
BEFORE UPDATE ON event_streams
WHEN NEW.last_sequence <> OLD.last_sequence + 1 OR NEW.history_complete <> OLD.history_complete
BEGIN SELECT RAISE(ABORT,'event stream metadata is monotonic'); END;
-- A separately named guard also installs on existing pilot-3 databases whose
-- same-named monotonic trigger was created by an earlier candidate build.
CREATE TRIGGER IF NOT EXISTS event_streams_identity_guard
BEFORE UPDATE ON event_streams
WHEN NEW.domain_id <> OLD.domain_id OR NEW.source_id <> OLD.source_id
BEGIN SELECT RAISE(ABORT,'event stream identity is immutable'); END;
CREATE TRIGGER IF NOT EXISTS event_streams_no_delete BEFORE DELETE ON event_streams
BEGIN SELECT RAISE(ABORT,'event streams are append-only'); END;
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
