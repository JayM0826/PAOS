# PILOT-001 | Local deterministic capability slice

Status — Local developer pilot. See [current execution evidence](../PROGRESS.md). This is a narrow subset of technical G1, not G1 completion or a production security boundary.

## What is implemented in Rust source

- Five workspace members include `paos-types`, `paos-policy`, `paos-core`, `paos-cli` and `paos-local`.
- Fixed fictional domain `domain:demo`, user/operator, agent and mock sensor service; memberships and one fixed task `task:demo`. The operator's local OS account is trusted for all CLI calls. There is no actual authenticated session, separate process identity or approval UI.
- Explicit local grant issuance, bounded to one task, actor, capability version and provider; TTL 1-3600 seconds and quota 1-100 calls; durable revoke. Time uses local wall clock for demonstration, not a trusted anti-rollback clock. Grant issuance/revocation are administrative mock operations, not signed grants.
- A single built-in `cap:mock-temperature` pure function that returns a fixed 25.3 Celsius, marked simulated. Input must be exactly `celsius`; no arbitrary callable, script, filesystem, network or external device.
- Policy checks and durable quota reservation inside SQLite `BEGIN IMMEDIATE` transaction, after validating a request and looking up stored scoped grant. Replay only returns a previous successful response if current scope/authorization still permits access and the request binding matches. Quota is not charged twice. Revoked/expired grants reject replay too. All effects are pure mock; one DB transaction records the result, not a general outbox or external effect protocol.
- Run and invocation transitions follow `spec/contract.json`. The implementation uses the subset `queued -> running -> succeeded` and `pending -> authorized -> dispatching -> succeeded`. Local saved-plan scheduling is available through `run-due` and the foreground `watch-due` command. Distributed scheduling, leases, checkpoints and remote crash recovery remain unimplemented. Audit records invocation decisions, valid-ID grant issue/revoke denials, and authenticated stale/future transport rejections under `transport.request.reject`. Transport rows retain only the server time, fixed actor/domain, validated message ID and rejection class; the request body is omitted. If the write fails, the daemon returns retryable `UNAVAILABLE` and skips dispatch. Audit triggers prevent ordinary UPDATE/DELETE, not owner tampering; no automatic retention is configured.
- The local lifecycle journal records run creation and run/invocation state changes in the same SQLite transaction as the state changes. `paos <db> run-events <run-id> <limit> [after-seq]` reads the append-only per-run stream with a resumable sequence cursor. Events use the canonical `event` envelope fields; invocations share their run's stream. IDs are deterministic over the domain, source stream and sequence; event reads and snapshot inspection recompute this binding and validate the event type, RFC3339 UTC timestamp, correlation ID and object payload. This is a consistency check, not a signature or tamper-proof audit mechanism. Migration from `pilot-2` creates empty streams for existing runs with `history_complete: false`; it does not synthesize lifecycle events from audit records. Before opening a pilot-2 database with pilot-3, stop every process that can write it and keep it offline until startup migration completes. Migration cannot fence an already-open pilot-2 writer; start the new daemon only afterward. This is an internal local journal only: there are no public event handlers, subscribers, retention policy, outbox worker or external effects. The mock's single transaction does not demonstrate persist-before-real-dispatch guarantees.
- SQLite FK/check/unique constraints, WAL, FULL synchronous, local file reopening. No encrypted store, hardware power-loss testing or secure deletion. The pilot checks the version of an existing database before enabling WAL. Use a dedicated development database.

The local operator can use `paos <db> discover` to look up the built-in simulated sensor in an initialized pilot database. Discovery shows the provider and version when the capability, domain, provider and provider membership are active. Invocation still requires a scoped grant.

Use `paos <db> status` to read counts from one SQLite snapshot. The CLI opens an existing pilot database read-only. When replay and revocation overlap, the writer transaction that commits first determines the outcome. Replay first returns the prior receipt without another quota charge. Revocation first rejects the replay. The audit sequence records this order even when wall-clock timestamps are equal.

The mock invoke commits the receipt before the CLI writes its response. A stdout write or flush failure makes the CLI exit unsuccessfully with `UNAVAILABLE` on stderr when available. For this pure mock, the operator can retry the identical request ID and grant. Authorization is checked again before returning the stored receipt without another quota charge. Issuance recovery and external side effects need their own reviewed rules.

The local operator can read committed demo-domain events with `paos <db> audit <after-seq> <limit>`. Start at 0 and advance to the last returned sequence number. The limit is 1–100. A page contains audit metadata and outcomes. The CLI uses a read-only SQLite connection and checks the pilot version on the existing file.

Use `paos <db-or-snapshot> audit-export` to stream the complete demo-domain event history as `paos-local-audit-export-1` JSON from one read-only SQLite view. An active pilot database must have the expected version; a snapshot must also pass SQLite's integrity check before export begins. The export labels `source` as `active` or `snapshot`. Redirect stdout to a file to retain it. The command does not modify the database. Discard the redirected file if it exits unsuccessfully because the stream may be partial. The export includes the current pilot event fields; it does not implement the complete v0.5 audit API, automatic retention or tamper-evident sequence digests.

Use `paos <db-or-snapshot> run-history <run-id> <limit> [after-seq]` to see a run status, its saved simulated reading, the recorded grant revocation state and the linked audit events. Start with no cursor, then pass the returned `next_cursor` until it is null. Each page reads one SQLite transaction. The local operator can inspect a receipt after revocation. A later invocation replay still requires current authorization. History links recorded authorization, completion, replay and cancellation events to the saved run. General audit contains denied requests, which can lack a reliable run association. `source` identifies whether the grant state comes from the active database or the [exported snapshot](WP-042-LOCAL-SNAPSHOT.md).

Use `paos <db> run-events <run-id> <limit> [after-seq]` to read lifecycle events from the active database. Each event has a per-run sequence, deterministic event ID, timestamp, correlation reference and object payload. `history_complete: false` means the database was upgraded from a version that did not keep this journal; only later events are available. This command does not read snapshots. Snapshot format 2 carries the journal and `snapshot-compare` checks that prior stream heads and event rows remain continuous. Format-1 snapshots remain inspectable as historical snapshots without lifecycle events; snapshots exported from a pre-`pilot-3` database keep format 1 and their actual source version.

## Pilot DTO and wire contract

The types `Request`, `Context`, `Grant`, `Reading`, `Receipt` are **internal pilot DTOs**. `Request` is a typed call object, not an envelope; `Context` is derived from fixed local database state and injected simulation time, not client claims; `Grant` is a single capability/task projection of the richer v0.2 grant. `Reading` intentionally includes `simulated`, and is not the spec fixture sensor output contract. `pilot/schema.sql` is a proposed internal schema. Do not serialize these records as a production v0.2 protocol. Full schema generation and conversion are G0/G1 work. Unknown/unsupported features are not enabled by this pilot.

## Flow and limits

```text
trusted OS account (CLI)
    -> explicit simulated grant
    -> fixed agent request
    -> DB transaction (auth, scope, time, quota, replay)
    -> deterministic mock read
    -> run/invocation + audit + receipt commit
    -> reopen DB and recheck grant
    -> revoke -> further requests denied
```

The local user can inspect or modify the DB, code and clock; this design does not protect against that account or malware with the same privileges. It assumes a single local authority, no remote clients and no secrets. Production design must implement a separate daemon/service identity, protected local IPC and real grants, sandboxing and brokers, authentic device enrollment, replay-resistant wire protocol, crash/outbox recovery, durable audit, data encryption and storage quotas. No secret generation or loading is present. Do not reuse example IDs/keys for real devices.

## Validation split

- `spec/validate.py`: canonical spec/fixture structural consistency, not behavioral CTS.
- `tools/verify_pilot.py`: independently evaluates 21 policy vectors and exercises shared SQL constraints and rollback/reopen; actual executable Python test, **not Rust execution**.
- `cargo test --workspace --locked`: Rust unit, policy-vector, DB lifecycle, concurrency and process CLI integration tests for the local prototype.
- Real cross-kernel, sandbox, network, power-loss and all 118 full CTS cases: not run. Do not check them off from this pilot.

---

# PILOT-001｜本地确定性能力切片（中文）

当前是 G1 范围内的本地开发原型。实测见[研发证据](../PROGRESS.md)。

## Rust 源码内容
- 工作区含五个 crate，分别为 paos-types、paos-policy、paos-core、paos-cli 和 paos-local。
- 固定虚构 domain:demo、操作者/agent/模拟传感器、成员及 task:demo。信任本机 OS 账户；无真正认证会话、独立进程身份或批准界面。
- 本地显式模拟授权，限任务、主体、能力版本、提供者；TTL 1–3600 秒，配额 1–100 次，撤权持久；本地 wall clock 非可信防回滚时钟；发放/撤权为模拟管理，非签名凭证。
- 单一内置 cap:mock-temperature 纯函数，固定 25.3 摄氏度，标为 simulated；输入必须是 celsius；无任意可调用函数/脚本/文件/网络/外部设备。
- 请求验证、查询已存授权后，在 SQLite BEGIN IMMEDIATE 内策略判断和持久配额；重放只在当前授权及绑定相符时返回旧成功结果，不重复扣额，撤权/过期也拒绝重放。纯模拟同一 DB 事务记录结果，不是通用 outbox 或外部副作用协议。
- run/invocation 遵循 contract 子集：queued→running→succeeded；pending→authorized→dispatching→succeeded。`run-due` 和前台 `watch-due` 支持本地已保存计划调度；分布式调度、租约、检查点及远程崩溃恢复仍未实现。审计记录调用决策、合法 ID 的授权签发/撤销拒绝，以及已核验连接中的过旧/超前传输拒绝（`transport.request.reject`）。传输事件仅保留服务端时间、固定主体/域、已验证消息 ID 和拒绝类别，不保存请求正文；写入失败时后台返回可重试 `UNAVAILABLE` 且不派发。trigger 防普通 UPDATE/DELETE，不防数据库所有者篡改，也没有自动保留策略。
- SQLite FK/check/unique、WAL、FULL synchronous、重开；无加密存储、硬件断电测试、安全删除。启用 WAL 前先检查已有数据库的版本。请使用专用开发库。

本机操作者可以用 `paos <db> discover` 在已初始化的演示库中查找内置模拟传感器。当能力、域、提供者及其成员关系均启用时，命令返回提供者及版本。调用仍需限域授权。

`paos <db> status` 以只读方式打开已有原型库，在同一 SQLite 快照中读取所有计数。重放和撤权并发时，以先提交的写事务为准。重放先提交则返回原回执且不重复扣额，撤权先提交则拒绝重放。时间戳相同时，仍可从审计序号核对提交顺序。

模拟调用先提交回执，再由 CLI 写出响应。标准输出写入或刷新失败时，CLI 以失败状态退出，并在标准错误可用时返回 `UNAVAILABLE`。可用相同请求 ID 与授权重试纯模拟调用，CLI 会重新核对授权，再返回原回执且不重复扣额。授权签发恢复与外部副作用需单独评审。

本机操作者可以用 `paos <db> audit <after-seq> <limit>` 分页读取已提交的演示域审计元数据与结果。从序号 0 开始，后续页传入上页末条序号。每页 1–100 条。CLI 以只读连接读取，并检查已有文件的原型版本。

本地生命周期日志会与运行和调用状态在同一 SQLite 事务中记录执行创建、执行状态转换及调用状态转换。可以用 `paos <db> run-events <run-id> <limit> [after-seq]` 按执行读取只追加事件，并通过序号游标继续翻页。事件使用规范 `event` 信封字段；调用事件与所属执行共用一个流。事件 ID 由域、来源流和序号确定生成；读取事件和检查快照时都会重算此绑定，并校验事件类型、RFC3339 UTC 时间戳、关联 ID 和对象载荷。这只是数据一致性检查，不是签名或防篡改审计机制。从 `pilot-2` 迁移时，会为已有执行建立空日志流并标记 `history_complete: false`，不会根据审计记录伪造生命周期事件。用 pilot-3 打开 pilot-2 数据库前，必须停止所有可能写入该库的进程，并保持离线直到启动迁移完成。迁移无法隔离已经打开的 pilot-2 写入程序；完成后再启动新版后台。这只是内部本地日志：没有公开事件处理器、订阅方、保留策略、outbox 后台或外部副作用。纯模拟的一体事务也不能证明真实派发前持久化保障。

使用 `paos <db-or-snapshot> audit-export` 可将完整演示域事件历史逐条导出为 `paos-local-audit-export-1` JSON，读取自同一个只读 SQLite 视图。活动 pilot 数据库必须具有预期版本；快照还必须通过 SQLite 完整性检查，之后才开始导出。导出中的 `source` 标明来源为 `active` 或 `snapshot`。可将标准输出重定向到文件；命令不会修改数据库。如果命令失败退出，请丢弃重定向文件，因为输出可能不完整。导出包含当前原型事件字段；完整 v0.5 审计 API、自动保留和防篡改顺序摘要仍未实现。

使用 `paos <db-or-snapshot> run-history <run-id> <limit> [after-seq]` 查看运行状态、保存的模拟读数、记录中的撤权状态及关联审计。首次查询省略游标，之后传入上一页的 `next_cursor`，直到它为 null。每页在同一个 SQLite 事务内读取。撤权后，本机操作者仍可查看历史回执。重放调用仍须通过当前授权检查。运行历史关联已记录的授权、完成、重放和取消事件。拒绝请求可能缺少可靠的运行关联，可在通用审计中查看。`source` 标明撤权状态来自活动库还是[导出的快照](WP-042-LOCAL-SNAPSHOT.md)。

使用 `paos <db> run-events <run-id> <limit> [after-seq]` 从活动数据库读取生命周期事件。每条记录包含执行内序号、确定性事件 ID、时间、关联引用和对象 payload。`history_complete: false` 表示数据库从没有此日志的版本升级而来，只能读取升级后的事件。本命令不读取快照。快照格式 2 会携带日志，`snapshot-compare` 检查已有事件流头及事件行是否连续保留。格式 1 的旧快照仍可检查，但不含生命周期日志；从 `pilot-3` 之前的数据库导出的新快照也继续使用格式 1，并保留实际源库版本号。

## DTO 与 wire
Request/Context/Grant/Reading/Receipt 是内部 pilot DTO。Request 不是 envelope；Context 来自固定本地 DB 和注入模拟时间，不信客户端声明；Grant 是丰富 v0.2 Grant 的单能力/任务投影。Reading 含 simulated，并非规范传感器样例契约。pilot/schema.sql 是内部方案，不得作为生产 v0.2 wire。完整 Schema 生成/转换属于 G0/G1；未知/不支持功能不开启。

## 流程和限制
可信 OS 操作者→显式模拟授权→固定 Agent 请求→DB 事务（认证上下文、范围、时间、配额、重放）→确定性读取→run/invocation/audit/回执提交→重开及复查→撤权后拒绝。
本地用户能修改 DB、源码、时钟；不能抵御同权限账户或恶意软件。单本地权威、无远端和秘密。生产需要独立 daemon/身份、受保护 IPC、真实 Grant、沙箱和 broker、真实入网、抗重放 wire、崩溃/outbox、持久审计、加密与配额。无生成/加载秘密；不要把示例 ID/密钥用于真实设备。

## 验证区分
- spec/validate.py：结构一致性，非行为 CTS。
- tools/verify_pilot.py：独立执行 21 向量、共享 SQL 约束、回滚/重开，非 Rust。
- cargo test --workspace --locked：Rust 原型的单元、策略向量、数据库、并发和 CLI 进程测试。
- 真实跨内核/沙箱/网络/断电/118 CTS 未运行，不能用本原型勾选。

## Journal inspection / 日志查询

`run-events` opens a read-only connection. Older databases return `VERSION_MISMATCH` until migrated separately. The operator command `storage-upgrade` remains a separate action for a healthy Linux ext4 v1 reserve after stopping old writers.

Each page checks the entire run, including rows outside the requested page. The reader checks integer sequences, derived event IDs, invocation ownership, the creating route, exact payload fields, transitions and the terminal state. Duplicate JSON keys fail. A complete stream has one creation event. The pilot records one event when queued, two when canceled or seven on success. A migrated run can start empty. Later transitions omit the creation event, so its history stays incomplete. A legacy label cannot hide populated journal tables.

Under the write lock, Core checks the committed state before consuming a prepared run, canceling or replaying. During a transition, state may briefly lead the log, so each append checks the head, sequence and origin. A new run cannot adopt orphan events. Migration rejects populated journal tables. A skipped mandatory write rolls the transaction back, including staged quota, binding, audit and recovery rows. Current grants are checked before reusing a receipt. The only valid completed result is the fixed simulated 25.3 °C reading. Corruption returns `INTERNAL` without automatic repair. These checks cannot detect a coordinated rewrite of all evidence.

`run-events` 使用只读连接。旧库单独迁移前返回 `VERSION_MISMATCH`。停止旧写入者后，管理员可对健康的 Linux ext4 v1 预留区单独执行 `storage-upgrade`。

每次分页都检查整条运行日志，包括本页以外的记录。核对整数序号、派生事件 ID、调用归属、创建入口、精确的载荷字段、状态转换和终态。JSON 重复键会被拒绝。完整日志只有一条创建事件。试点在排队、取消和成功时分别累计 1、2、7 条事件。迁移运行可以从空日志开始，后续转换缺少创建事件，历史保持不完整。已有日志数据无法通过旧版本标签隐藏。

Core 在使用预建运行、取消或重放前，持有写锁校验已提交状态。状态转换中，状态表可能暂时先于日志更新，每次追加均核对流头、序号与起点。新运行不能接收孤立事件，旧库迁移拒绝已有数据的日志表。必需写入被跳过会使事务回滚，包括暂存的配额、绑定、审计与恢复记录。复用回执前重新检查当前授权。唯一有效的完成结果为固定的模拟 25.3 °C 读数。数据损坏返回 `INTERNAL`，不自动修复。若所有证据同时被一致改写，这些检查无法识别。

## Measuring history / 日志测量

```sh
cargo test --locked -p paos-core --test history_scale -- --nocapture
python -B tools/measure_journal.py
```

The [Rust test](../crates/paos-core/tests/history_scale.rs) reads the same run before and after 99 other mock calls. For the first and last page it warms up five times and reports the median of 31 reads plus a single export at each size. It checks replay, quota, paging and snapshot continuity without timing thresholds.

The [SQLite probe](../tools/measure_journal.py) extracts the structural write query from the Rust source and loads the pilot schema in memory. It reports the query plan, virtual machine steps and the median of 21 samples after three warmups. It compares seven rows with and without 10,000 unrelated rows, then grows one synthetic stream to 10,000. These artificial rows cannot pass the committed pilot lifecycle checks. Record the SQLite version when comparing measurements.

[Rust 测试](../crates/paos-core/tests/history_scale.rs)在增加 99 次其他模拟调用前后读取同一运行。首页、末页各预热 5 次，记录 31 次读取的中位数和每种规模下的一次导出耗时。测试核对重放、配额、分页与快照连续性，耗时不设通过门槛。

[SQLite 测量脚本](../tools/measure_journal.py)从 Rust 源码提取写入时的结构检查查询，在内存中加载试点数据库结构。脚本输出查询计划、虚拟机步数，以及预热 3 次后 21 次采样的中位数。先比较目标流固定 7 行、有无 1 万行无关数据的情况，再将单条合成流扩至 1 万行。这些人工记录不符合试点已提交的生命周期规则。比较结果时请同时记录 SQLite 版本。
