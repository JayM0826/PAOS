# ADR-037 · General Core for local tasks / 通用 Core 本地任务执行

2026-12-20 · G1 with G2/G3/G6 evidence / G1 及 G2、G3、G6 相关证据 · [English §22.1](../en/PAOS-Architecture-v0.5-en.md#s22-core-phase-one) · [中文 §22.1](../zh/PAOS-Architecture-v0.5-zh.md#s22-core-phase-one) · [61–65](../../management/INTEGRATION-46-65.md)

Decision for the trusted reference implementation only. The twelve criteria refine existing requirements. Public method names, schemas, error codes, formal case status and product gates stay unchanged.

本决策限受信参考实现。十二项标准细化已有需求，沿用公开方法名、数据结构、错误码、正式用例状态与产品门槛。

## Motivation / 动机

The [original local pilot](ADR-021-local-pilot.md) validates a fixed sensor and one invocation per run. The [two-boot comparison](ADR-036-boot-task.md) kept a single assistant record and a separate model ledger. Extending either schema in place would mix example permissions with new identities or tie the system to one application. Keeping two independent execution authorities also leaves room for divergent decisions after restart.

[原本地试验](ADR-021-local-pilot.md)验证固定传感器和每次运行的一条调用。[两次启动的比较实验](ADR-036-boot-task.md)另存单条助理记录与独立模型账本。直接扩展旧表会把演示权限混入新身份，或使系统绑定单一应用。并存两套执行裁决也会使重启后的决定出现分歧。

## Decision / 决策

1. **Start empty.** Add a separate [Rust Core API](../../crates/paos-core/src/system/mod.rs) and a private, line-oriented CLI for one trusted operator and one domain per SQLite store. Use `system-init` to create, `system-open` to continue and `system-read` to inspect without execution. Reject reinitialization and domain mismatch. Clients name principals and deployments within the store. Such names alone authenticate no one.
2. **Keep policy in Core.** Register a capability against a device and deployment. Require an active actor and device, a running service and a task-specific grant. Recheck authority on dispatch and in the executor before an effect. Separate service state from grant state. Stop, failure, retirement and removal invalidate affected grants. Recovery must not revive them. Retain history after removal.
3. **Journal the work.** The local API supports a single ordered execution per submitted task. Each step names a service and grant and returns its own receipt. Claim at most one step per task at a time. Different tasks can run concurrently. Run trusted handlers outside the write transaction. Commit state changes and business events together. Persist the subscriber cursor separately from delivery so an unacknowledged event may recur. Consumers must deduplicate by sequence within the store.
4. **Account before dispatch.** Bind each reservation to its account, task, step, invocation and request binding. Reserve before calling the provider. Recheck permission before sending. Settle once, keep uncertain holds and refuse completion while the step has outstanding holds. Never infer task success from a model response. A recorded in-flight step after interruption requires reconciliation before further action.
5. **Reuse the boot task.** After the operator confirms the question, the [assistant adapter](../../distribution/assistant/core.py) submits the comparison to Core. The guest performs evaluation, classification, local and peer sampling, classification of Edge pressure and confirmation of the Micro acknowledgment. The model receives only public evaluation text and the approved question. The recovery boot uses the read-only Core path to check the saved receipts, denial of further execution and balance without new provider or peer calls.

1. **空库启动。** 在 [Rust Core](../../crates/paos-core/src/system/mod.rs) 增加独立接口和逐行通信的私有命令行入口。一个受信操作者管理一个 SQLite 存储中的单个域。`system-init` 创建，`system-open` 继续操作，`system-read` 只读核查。拒绝重新初始化和域不匹配。客户端指定的主体与部署标识仅用于库内引用，不能证明身份。
2. **核心裁决。** 将能力登记到设备与部署实例。主体和设备须有效，服务须运行，还须具备绑定任务的授权。派发时及执行端产生效果前复核。服务状态与授权状态分离。停止、故障、退役与卸载使相关授权失效，恢复后不得复活旧授权。卸载保留历史。
3. **记录执行过程。** 本地接口支持每个提交任务的一次有序执行。各步骤指定服务与授权，分别记录回执。同一任务同时最多领取一个步骤，不同任务可并行。受信处理函数在写事务外执行。业务事件随状态变更提交。订阅游标与交付分别持久化，未确认事件可能重复出现，消费方按库内事件序号去重。
4. **先记账再派发。** 每笔预留绑定账户、任务、步骤、调用及请求标识。调用服务前预留，发送前复查授权。只结算一次，结果存疑时保留预留，步骤仍有未决款项时拒绝完成。模型应答不能证明任务成功。中断后仍记录为执行中的步骤，须先对账再处理。
5. **复用启动任务。** 操作者确认问题后，[助理适配器](../../distribution/assistant/core.py)通过 Core 提交比较任务。来宾负责评测、意图分类、本机和对端采样、Edge 压力分级及 Micro 回执核验。模型仅接收公开评测文本与获准问题。恢复启动通过 Core 只读入口核对原有回执、执行权失效与余额，不再请求推理服务或对端。

## Evidence and residual risk / 验证与剩余风险

| §22.1 | Check / 核查入口 | Scope still to verify / 仍待验证 |
|---|---|---|
| 1, 2, 5 | [Local CLI checks](../../distribution/corelab/check.py) · Empty store, registration, refusal / 空库、登记、拒绝 | Authenticated user sessions, device keys, grant expiry, epoch and cross-domain isolation / 用户会话认证、设备密钥、授权期限、代际与跨域隔离 |
| 3, 4, 7 | [Workers](../../crates/paos-core/src/system/scheduler.rs) · [Tasks](../../crates/paos-core/src/system/tasks.rs) · Race, order, event redelivery / 竞争、顺序、事件重读 | Recurring runs, leases across machines, remote event transport / 周期运行、跨机租约、远程事件传输 |
| 6, 8, 9 | [Registry](../../crates/paos-core/src/system/registry.rs) · [Ledger](../../crates/paos-core/src/system/ledger.rs) · Revocation, contention and restart / 撤权、竞争、重启 | Process supervision, package installation and rollback, malicious storage rollback and provider reconciliation / 进程监管、软件包安装与回滚、防恶意存储回滚、供应商对账 |
| 10, 11, 12 | [Headless build](../../tools/verify_core_headless.py) · [Guest](../../distribution/assistant/guest.py) · [Profiles](../../distribution/corelab/profiles.py) · Deterministic task and two boot paths / 确定性任务和两条启动路径 | Full profile suites, a second Micro backend, physical PC recovery, live model quality / 运行规格全套验证、第二种 Micro 后端、实机恢复、真实模型质量 |

The trust boundary covers the operator, guest account, local storage and compiled handlers. The private pipe does not isolate an untrusted client sharing that account. Domain labels and a temporary group certificate digest cannot prove personal identity. No executable plug-in, public RPC or hardware activation follows from registration. Micro retains its local firmware and safety checks. Device roles do not certify profile support. Use an approved online destination in ordinary operation. This experiment uses an isolated HTTPS responder and simulated costs. Local model inference still requires opt-in and measured capacity.

信任边界包含操作者、来宾账户、本地存储和编译进程序的处理函数。私有管道无法隔离同账户下的不可信客户端。域标签与临时组证书摘要无法证明个人身份。登记不加载可执行插件，不开放公共 RPC，也不激活硬件。Micro 保留本地固件和安全检查。设备角色不能证明运行规格合规。常规推理使用获准的线上目的地。实验仅用隔离 HTTPS 应答与模拟额度。本机模型仍须主动选用且硬件实测达标。

## Migration and rollback / 迁移与回退

Keep the old pilot and its schema available for regression. Start a fresh Core store for new work. Do not silently import an old assistant database, demo authorizations or a prior run's temporary enrollment. Preserve earlier records and use the matching reader for inspection. On rollback, stop dispatch, retain outstanding holds and evidence, and boot the earlier image with its corresponding separate storage. Reconcile uncertain effects before any new attempt.

保留旧试验及其数据结构用于回归。新任务使用新建 Core 存储。不得静默导入旧助理数据库、演示授权或上次运行的临时登记。保留早期记录，以匹配版本的读取程序核查。回退时停止派发，保留未决预留与证据，使用旧镜像及对应的独立存储启动。重新尝试前须先核对未明效果。
