# PILOT-001 | Local deterministic capability slice

Status: proposed implementation; source authored; Rust compile/runtime not verified in the authoring environment. This is a narrow subset of technical G1, not G1 completion or a production security boundary.

## What is implemented in Rust source

- Four workspace members: `paos-types`, `paos-policy`, `paos-core`, `paos-cli`.
- Fixed fictional domain `domain:demo`, user/operator, agent and mock sensor service; memberships and one fixed task `task:demo`. The operator's local OS account is trusted for all CLI calls. There is no actual authenticated session, separate process identity or approval UI.
- Explicit local grant issuance, bounded to one task, actor, capability version and provider; TTL 1-3600 seconds and quota 1-100 calls; durable revoke. Time uses local wall clock for demonstration, not a trusted anti-rollback clock. Grant issuance/revocation are administrative mock operations, not signed grants.
- A single built-in `cap:mock-temperature` pure function that returns a fixed 25.3 Celsius, marked simulated. Input must be exactly `celsius`; no arbitrary callable, script, filesystem, network or external device.
- Policy checks and durable quota reservation inside SQLite `BEGIN IMMEDIATE` transaction, after validating a request and looking up stored scoped grant. Replay only returns a previous successful response if current scope/authorization still permits access and the request binding matches. Quota is not charged twice. Revoked/expired grants reject replay too. All effects are pure mock; one DB transaction records the result, not a general outbox or external effect protocol.
- Run and invocation transitions follow `spec/contract.json`. The implementation uses the subset `queued -> running -> succeeded` and `pending -> authorized -> dispatching -> succeeded`. No scheduler/leases/checkpoints/remote crash recovery. SQL audit inserts include decisions and result status; malformed IDs rejected before logging; database errors and some administrative failures are not fully audited. Audit triggers prevent ordinary UPDATE/DELETE, not owner tampering.
- SQLite FK/check/unique constraints, WAL, FULL synchronous, local file reopening. No encrypted store, hardware power-loss testing or secure deletion. A foreign database is rejected; opening may still request WAL mode, so only use a dedicated development database.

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
- `cargo test --workspace --locked`: Rust unit, policy-vector, DB lifecycle, concurrency and process CLI integration tests (authored, not executed at delivery).
- Real cross-kernel, sandbox, network, power-loss and all 89 full CTS cases: not run. Do not check them off from this pilot.

---

# PILOT-001｜本地确定性能力切片（中文）

状态：提案，源码已编写，Rust 编译/运行未验证；仅 G1 狭窄子集，不代表 G1 完成或生产安全边界。

## Rust 源码内容
- 四 crate：paos-types/policy/core/cli。
- 固定虚构 domain:demo、操作者/agent/模拟传感器、成员及 task:demo。信任本机 OS 账户；无真正认证会话、独立进程身份或批准界面。
- 本地显式模拟授权，限任务、主体、能力版本、提供者；TTL 1–3600 秒，配额 1–100 次，撤权持久；本地 wall clock 非可信防回滚时钟；发放/撤权为模拟管理，非签名凭证。
- 单一内置 cap:mock-temperature 纯函数，固定 25.3 摄氏度，标为 simulated；输入必须是 celsius；无任意可调用函数/脚本/文件/网络/外部设备。
- 请求验证、查询已存授权后，在 SQLite BEGIN IMMEDIATE 内策略判断和持久配额；重放只在当前授权及绑定相符时返回旧成功结果，不重复扣额，撤权/过期也拒绝重放。纯模拟同一 DB 事务记录结果，不是通用 outbox 或外部副作用协议。
- run/invocation 遵循 contract 子集：queued→running→succeeded；pending→authorized→dispatching→succeeded。无调度/租约/检查点/远程恢复。审计含决定/结果；非法 ID 日志前拒绝，DB/部分管理失败未全审计；trigger 防普通 UPDATE/DELETE，不防 DB 所有者篡改。
- SQLite FK/check/unique、WAL、FULL synchronous、重开；无加密存储、硬件断电测试、安全删除。其他数据库拒绝，但打开时仍可能请求 WAL，只用专用开发库。

## DTO 与 wire
Request/Context/Grant/Reading/Receipt 是内部 pilot DTO。Request 不是 envelope；Context 来自固定本地 DB 和注入模拟时间，不信客户端声明；Grant 是丰富 v0.2 Grant 的单能力/任务投影。Reading 含 simulated，并非规范传感器样例契约。pilot/schema.sql 是内部方案，不得作为生产 v0.2 wire。完整 Schema 生成/转换属于 G0/G1；未知/不支持功能不开启。

## 流程和限制
可信 OS 操作者→显式模拟授权→固定 Agent 请求→DB 事务（认证上下文、范围、时间、配额、重放）→确定性读取→run/invocation/audit/回执提交→重开及复查→撤权后拒绝。
本地用户能修改 DB、源码、时钟；不能抵御同权限账户或恶意软件。单本地权威、无远端和秘密。生产需要独立 daemon/身份、受保护 IPC、真实 Grant、沙箱和 broker、真实入网、抗重放 wire、崩溃/outbox、持久审计、加密与配额。无生成/加载秘密；不要把示例 ID/密钥用于真实设备。

## 验证区分
- spec/validate.py：结构一致性，非行为 CTS。
- tools/verify_pilot.py：独立执行 21 向量、共享 SQL 约束、回滚/重开，非 Rust。
- cargo test --workspace --locked：Rust 单元、策略向量、DB、并发、CLI 进程测试，已写未运行。
- 真实跨内核/沙箱/网络/断电/89 CTS 未运行，不能用本原型勾选。
