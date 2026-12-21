# Pilot requirements traceability

## 96–100 · [Unified operation / 统一运行](../management/INTEGRATION-96-100.md)

| Scope / 范围 | Evidence / 证据 | Open / 待验 |
|---|---|---|
| 96–97 | [Boot and recovery / 启动与恢复](../distribution/unified/README.md) | Physical targets / 物理目标 |
| 98 | [Volumes / 卷](../distribution/unified/PROVISION.md) · [Faults / 故障](../distribution/unified/FAULTS.md) | Power loss and rollback / 掉电与回滚 |
| 99–100 | [Network / 组网](../distribution/unified/NETWORK.md) · [Report / 报告](../distribution/unified/REPORTS.md) · [Partial CTS mapping / 部分用例映射](../cts/UNIFIED.md) | Enrollment and renewal / 入网与续期 |

## 91–95 · [Independent boot and persistence / 独立启动与持久化](../management/INTEGRATION-91-95.md)

| Scope / 范围 | Evidence / 证据 | Open / 待验 |
|---|---|---|
| 91, 95 · REQ-038/039/046 | [Local desktop / 本机桌面](../distribution/standalone/README.md) · [Board diagnostics / 板级诊断](../hardware/bench/README.md) | Physical boot / 实机引导 |
| 92–93 · REQ-001/019/026/045 | [Offline paired inspection / 双卷离线核验](../distribution/resident/INSPECT.md) | Power loss and rollback / 掉电及回滚 |
| 94 · Development only / 仅研发 | [Fixed cases and reference / 固定题及参考实现](../tools/codex_lab/README.md) | Provider billing and independent qualification / 服务商计费与独立评级 |

Formal CTS status unchanged. / 正式 CTS 状态不变。

## 86–90 · [Resident system / 常驻系统](../management/INTEGRATION-86-90.md)

| Scope / 范围 | Partial exercise / 局部验证 | Open / 待验 |
|---|---|---|
| 86, 90 · REQ-038/039/046 · CTS-038 | [Boot and controls / 启动与控制](../distribution/resident/RUN.md) · run repeatedly and restart workers / 连续运行及进程恢复 | Real hardware and general process isolation / 实机及通用进程隔离 |
| 87 · REQ-001/019/026/045 · CTS-001 | [Reopen / 重开](../distribution/resident/CORE.md) · bind enrollment, preserve receipts and block uncertain effects / 绑定登记、保留回执、阻断未决动作 | Power loss, rollback and hardware key custody / 掉电、防回退、硬件密钥托管 |
| 88 · REQ-010/022/023 · CTS-022/023 | [Peer / 对端](../distribution/resident/NETWORK.md) · mutual TLS, fresh command and Micro readback / 双向认证、新命令与指示回读 | Independent Micro authentication / Micro 独立认证 |
| 89 · REQ-094–098/100 · CTS-104–110 | [Model / 模型](../distribution/resident/ASSISTANT.md) · fixed-intent rating, reserve and settle / 固定意图评级、预留和结算 | Real provider, model quality and real billing / 真实供应商、模型质量与实际计费 |

[Evidence / 证据](../PROGRESS.md) · Formal cases remain not_run. / 正式用例仍未执行。

## 81–85 · [Hardware and native link / 硬件与原生网络](../management/INTEGRATION-81-85.md)

| Reference / 关联 | Partial evidence / 部分证据 | Open / 待验 |
|---|---|---|
| REQ-005, REQ-089, REQ-090 · CTS-090, CTS-100/101 | [Bench / 台架](../hardware/bench/README.md) · candidate files and virtual boot / 候选文件和仿真启动 | Physical boot and recovery / 实物启动与救援 |
| REQ-001, REQ-026 · CTS-001 | [Offline store / 离线身份库](../distribution/link/identity/README.md) · new process, rotation, provisioning refusal / 重开、轮换与拒绝配发 | Hardware custody and rollback / 硬件托管与防回退 |
| REQ-010, REQ-022, REQ-023 · CTS-022/023 | [Private link / 隔离网络](../distribution/link/README.md) · mutual TLS and one read / 双向认证与单项读取 | General authorization and Micro peer identity / 通用授权与 Micro 对端身份 |

[ADR-041](../spec/adr/ADR-041-link.md) limits these associations to future coverage. Formal CTS remain not_run. / 仅作后续覆盖关联，正式 CTS 仍未运行。

## 76–80 · Hardware and durable delegation / 硬件与持久委托

[Plan / 计划](../management/INTEGRATION-76-80.md) · [ADR-040](../spec/adr/ADR-040-autonomy.md) · [Reproduce / 复现](../distribution/autonomy/README.md) · [Results / 证据](../PROGRESS.md)

[REQ-005](../spec/en/PAOS-Architecture-v0.5-en.md#s04) separates deployment profiles from roles and boards. See [hardware](../hardware/README.md) for three independent probe paths. The signed simulation covers one task with fixed audience and time bounds. A separate Micro UART remains trusted. Stopping and reloading a virtual disk tests the stored phase. It cannot establish board-level power-loss guarantees. All formal CTS remain not_run.

[REQ-005](../spec/zh/PAOS-Architecture-v0.5-zh.md#s04) 区分运行规格、设备职责与板型。三条独立探测路径见[硬件目录](../hardware/README.md)。签名实验限定一个任务的受众与有效期。Micro 串口单独受信。停止来宾并重新载入虚拟磁盘可检查持久阶段，无法替代板级掉电测试。正式 CTS 保持未运行。

## 71–75 · Profile and board selection / 规格与板型

[REQ-005](../spec/en/PAOS-Architecture-v0.5-en.md#s04) · [规格、角色与能力](../spec/zh/PAOS-Architecture-v0.5-zh.md#s04) · [ADR-039](../spec/adr/ADR-039-triad.md) · [Plan / 计划](../management/INTEGRATION-71-75.md) · [Results / 结果](../PROGRESS.md)

[Build](../distribution/triad/build.py) checks the selected board, image structure and recipe digests. [Run](../distribution/triad/run.py) checks denial on three cold boots and handoff on four more. [RTOS](../distribution/triad/rtos/README.md) checks the same Micro dispatch on two additional backends separately. Formal CTS remain not_run.

构建器核对板级目标、镜像结构及构建配方摘要。联验分别冷启动三次检查拒绝路径，再启动四次验证委托与取回。双 RTOS 单独验证同一套 Micro 指令分发。正式 CTS 状态保持未运行。

## 66–70 · Authority and recovery / 授权与恢复

[§22.2](../spec/en/PAOS-Architecture-v0.5-en.md#s22-continuity) · [第 22.2 节](../spec/zh/PAOS-Architecture-v0.5-zh.md#s22-continuity) · [ADR-038](../spec/adr/ADR-038-continuity.md) · [Reproduction / 复现](../management/INTEGRATION-66-70.md) · [Results / 实测](../PROGRESS.md)

Compare only the listed observations with the [canonical cases](../spec/tests/acceptance.json). The case IDs identify related targets for [partial evidence](../cts/README.md). All 118 CTS and 10 language evaluations remain `not_run`.

仅将下列观测与[正式用例](../spec/tests/acceptance.json)比对。用例编号供[局部证据](../cts/README.md)关联。118 项正式 CTS 与 10 项语言评估均保持 `not_run`。

| Batch / 批次 | REQ and candidate CTS / 需求与候选用例 | Setup, action and expected observation / 前提、动作与预期 | Missing for the full case / 完整用例缺口 |
|---|---|---|---|
| 66 | REQ-001, REQ-026 · CTS-001 | [Identities](../crates/paos-core/src/system/identity.rs) · Rotate a bound principal and retire a device. Reject the previous binding and grants. / 轮换已绑定主体并退役设备，拒绝旧绑定和旧授权。 | Transfer between two Full devices with retained user assets / 双 Full 设备迁移与用户资产保留 |
| 67 | REQ-010, REQ-022, REQ-023 · CTS-022, CTS-023 | [TLS](../distribution/continuity/test_trust.py) · [Grants](../crates/paos-core/src/system/registry.rs) · Authenticate lab credentials, substitute a different principal's evidence and require denial. / 认证实验凭据，换用其他主体的证据，要求拒绝授权。 | User-confirmed pairing, replay and protocol envelope tests / 用户确认配对、重放及协议消息封装测试 |
| 68 | REQ-003, REQ-052, REQ-071 · CTS-003, CTS-059, CTS-060 | [Worker](../distribution/continuity/test_worker.py) · [Supervisor](../distribution/continuity/test_supervisor.py) · Probe forbidden system calls and interrupt a claimed task. Expect no successful receipt on failure. / 探测被禁系统调用，中断已领取任务，失败时不得写成功回执。 | Hostile harnesses, credential audit and emergency control under load / 恶意 Harness、凭据审计与压力下的急停 |
| 69 | REQ-019, REQ-027, REQ-045 · CTS-019, CTS-027, CTS-044 | [Store](../crates/paos-core/src/system/store.rs) · [Snapshot](../distribution/continuity/test_snapshot.py) · Upgrade v1 while stopped. Reject a wrong archive digest and refuse writable open after valid restore. / 停写后升级 v1。拒绝错误归档摘要，正确恢复后仍禁止读写开库。 | Encrypted restore, independent recovery root, latest policy and journal replay / 加密恢复、独立恢复根、最新策略与日志重放 |
| 70 | REQ-019, REQ-099 · CTS-019, CTS-041, CTS-111 | [Restart](../crates/paos-core/src/system/restart.rs) · Recover a running task twice. Require one transition to `UNKNOWN`, an unchanged hold and no blind retry. / 对运行中的任务连续恢复两次，仅一次转为结果未知，保留预留额且不盲目重试。 | Actual post-send disconnect, provider reconciliation and user notice / 真实发送后断链、供应商对账及用户通知 |
| 70 | REQ-038, REQ-039 · CTS-038 | [Guest](../distribution/assistant/test_guest.py) · [Recordings](../distribution/assistant/EVIDENCE.md) · Interrupt after commit. Boot offline and verify the same receipt against the retained lab enrollment. Reject archives. / 提交后强停，离线启动并依据原实验登记核对同一回执，拒绝归档。 | Full boot and health suite with independently reviewed build evidence / 完整启动及健康检查与独立复核的构建证据 |

## 61–65 · General Core / 通用 Core

[§22.1](../spec/en/PAOS-Architecture-v0.5-en.md#s22-core-phase-one) · [第 22.1 节](../spec/zh/PAOS-Architecture-v0.5-zh.md#s22-core-phase-one) · [ADR-037](../spec/adr/ADR-037-general-core.md) · [Run checks / 复核步骤](../distribution/README.md#core-lab) · [Results / 实测记录](../PROGRESS.md)

Use the row numbers from §22.1. The checks cover specific behaviors of the trusted Linux reference implementation. Record the revision and actual results separately. All 118 formal CTS cases retain `not_run`.

沿用第 22.1 节的序号。下表仅核验受信 Linux 参考实现中的具体行为。另行记录受测提交与实测结果。118 项正式 CTS 用例均保持 `not_run`。

| §22.1 | Batch / 批次 | Requirements / 需求 | Check / 验证 | Outside this evidence / 证据未覆盖 |
|---|---|---|---|---|
| 1 | 61 | REQ-038, REQ-045 | [Store](../crates/paos-core/src/system/mod.rs) · [CLI](../distribution/corelab/check.py) · Check empty counts, reopen and reject initialization over live data / 核对空库计数、重开和拒绝覆盖已有数据 | Migration from a pilot database / 旧原型数据库迁移 |
| 2 | 62 | REQ-001, REQ-009, REQ-013 | [Registry](../crates/paos-core/src/system/registry.rs) · Enroll users and devices, list deployments, reject duplicates and retired devices / 登记用户和设备，列出部署，拒绝重复登记与已退役设备 | Personal identity proof and remote enrollment / 个人身份核验与远程登记 |
| 3 | 63 | REQ-017, REQ-018 | [Pool](../crates/paos-core/src/system/scheduler.rs) · [Race](../distribution/corelab/check.py) · Overlap two callbacks, limit work, verify priority and FIFO, admit one competing claim / 两个回调重叠执行，限制派发量，核对优先级及同级先入先出，竞争领取时仅一次成功 | Fairness under continuous load / 持续负载下的公平性 |
| 4 | 63 | REQ-014, REQ-018, REQ-019 | [Steps](../crates/paos-core/src/system/tasks.rs) · Recover sample and analysis receipts in order, reject skipped or completed steps / 依次恢复采样与分析回执，拒绝跳步或重复执行 | Distributed atomic commit / 跨设备原子提交 |
| 5 | 62 | REQ-003, REQ-004, REQ-010 | [Grants](../crates/paos-core/src/system/registry.rs) · [Peer](../distribution/assistant/test_peer_core.py) · Deny wrong bindings and revoked calls, recheck before UART output / 拒绝绑定错误和已撤权调用，串口输出前复核 | An untrusted handler that bypasses checks / 绕过检查的不受信处理器 |
| 6 | 64 | REQ-031, REQ-099, REQ-102 | [Ledger](../crates/paos-core/src/system/ledger.rs) · [Adapter](../distribution/assistant/core.py) · Race reservations, settle once and retain outstanding liability across restart / 并发预留，结算一次，重启保留未决费用 | Reconciliation with a live provider / 与真实服务商对账 |
| 7 | 63 | REQ-017, REQ-034, REQ-045 | [Events](../crates/paos-core/src/system/events.rs) · [CLI](../distribution/corelab/check.py) · Resume polling from an acknowledged sequence, repeat unacknowledged events, roll back failed writes / 从已确认序号恢复轮询，重新读取未确认事件，失败写入回滚 | Replication and exactly-once delivery / 事件复制与恰好一次送达 |
| 8 | 64 | REQ-047, REQ-049, REQ-050 | [Host](../crates/paos-core/src/system/host.rs) · [Registry](../crates/paos-core/src/system/registry.rs) · Acquire and release a trusted handler, fail, recover with a fresh grant, uninstall and retain receipts / 受信进程内处理器申请与释放资源，故障后凭新授权恢复，卸载后保留回执 | Independent process supervision or third-party code isolation / 独立进程监管或第三方代码隔离 |
| 9 | 64 | REQ-019, REQ-045 | [Restart](../distribution/corelab/check.py) · Reject a different domain and work replay after client loss. Retain the unresolved hold / 拒绝跨域访问和客户端丢失后的重派，保留未决预留 | Recovery after physical media failure / 物理介质损坏后的恢复 |
| 10 | 61 | REQ-038, REQ-046, REQ-066 | [Build](../tools/verify_core_headless.py) · [CLI](../distribution/corelab/check.py) · Exercise deterministic steps and revocation on the isolated build without a UI, model or network service / 在无界面、模型或网络服务的隔离构建上验证确定性步骤与撤权 | Booting this build on bare hardware / 该构建直接启动实机 |
| 11 | 65 | REQ-015, REQ-030, REQ-037, REQ-099 | [Guest](../distribution/assistant/CORE.md) · [Recordings](../distribution/assistant/EVIDENCE.md) · Check approval, simulated model charges, peer steps, Micro acknowledgment and offline restore after commit / 核查确认、模拟模型记账、对端步骤、Micro 回执及提交后的离线恢复 | Paid inference and pre-commit device failure / 付费推理与提交前设备故障 |
| 12 | 65 | REQ-005, REQ-068, REQ-089, REQ-092 | [Profiles](../distribution/corelab/profiles.py) · Compare two recordings against new local tasks. Reject swapped grants and duplicate Micro output in a native C harness / 用两个新建本地任务比对两组记录，拒绝错配授权，在本机 C 测试程序中拒绝 Micro 重复输出 | Independent profile certification, a second Micro backend and physical devices / 独立运行规格认证、第二种 Micro 后端和实机 |

## 56–60 · Booted assistant / 启动后的助理任务

[ADR-036](../spec/adr/ADR-036-boot-task.md) · [Acceptance targets / 验收目标](../management/INTEGRATION-46-65.md) · [Results / 实测](../PROGRESS.md). The table maps checks to parts of the [formal cases](../spec/tests/acceptance.json). All 118 system cases remain `not_run`. / 下表列出各项检查与正式用例的局部对应关系。118 项系统用例均保持 `not_run`。

| Batch / 批次 | Related cases / 关联用例 | Check in scope / 本轮检查 | Missing evidence / 尚缺证据 |
| --- | --- | --- | --- |
| [56](https://github.com/JayM0826/PAOS/issues/245) | CTS-030 · REQ-030 | [Keyboard](../distribution/assistant/test_keyboard.py) · Require separate confirmation, reject buffered approval / 独立确认，拒绝预存按键 | Trusted UI binding the exact action digest, domain and expiry / 可信界面绑定动作摘要、域和有效期 |
| [57](https://github.com/JayM0826/PAOS/issues/246) | CTS-019 · REQ-019 | [State](../distribution/assistant/test_state.py) · Reject incomplete or foreign receipts / 拒绝未完成或归属不符的回执 | Reconciliation of pending external outcomes / 未决外部执行结果对账 |
| [58](https://github.com/JayM0826/PAOS/issues/247) | CTS-111 · REQ-099 | [Inference](../distribution/assistant/test_intelligence.py) · Recheck permission and account for each loopback call / 逐次复核授权并记录回环费用 | Competing live requests and reconciliation before retry / 真实请求竞争与重试前对账 |
| [59](https://github.com/JayM0826/PAOS/issues/248) | CTS-112/115 · REQ-100/099/102 | [Operation](../distribution/assistant/intelligence.py) · Two required commands, one permitted test endpoint / 两个必需分类的操作，单一授权测试端点 | All five dependency modes, published revisions and provider changes / 五类依赖模式、发布版本与服务商变更 |
| [60](https://github.com/JayM0826/PAOS/issues/249) | CTS-038/049 · REQ-038/039/045 | [Evidence](../distribution/assistant/evidence.py) · Check a cold boot after a committed result / 核验提交结果后的冷启动 | Reference system health, full storage, pre-commit failure and physical recovery / 参考系统健康流程、空间耗尽、提交前故障和实物恢复 |

## Earlier pilots / 先前原型

[Batches 51–55 / 第 51–55 批](../distribution/inference/ACCEPTANCE.md) · [ADR-035](../spec/adr/ADR-035-online-inference.md) · G3 · WP-031/033A/033B. The host pilot maps each check to its remaining acceptance work. Isolated protocol checks cannot establish live provider performance. / 宿主试验逐项记录验证范围与验收缺口。隔离协议测试无法证明线上服务表现。

| Pilot path / 试验路径 | Related REQ / 关联需求 | Partial checks only / 仅局部验证 |
| --- | --- | --- |
| HTTPS and optional CPU / HTTPS 与可选 CPU | REQ-003/015/021/031/097–099 | CTS-031, CTS-118 · Destination approval and local admission / 目标授权与本机准入 |
| Ratings and selection / 评级与选路 | REQ-094–098/100 | CTS-104–110 · Accuracy, freshness and deterministic ordering / 准确率、时效与确定性排序 |
| Reservation, dispatch and audit / 预留、派发与审计 | REQ-099/102–105 | CTS-111, CTS-115, CTS-116 · Holds, revocation and redaction / 保留额度、撤权与脱敏 |

[Guest networking / 来宾组网](../spec/adr/ADR-034-guest-network.md) · [46–50 checks and open CTS evidence / 第 46–50 批验证与正式验收缺口](../management/INTEGRATION-46-65.md) · G1/G2/G3/G5/G6 · WP-011/013/021/033B/053/060/061. Isolated UEFI guests and emulated UART only. / 仅覆盖隔离 UEFI 来宾及仿真串口。

[GUI independence / 图形界面独立](../spec/adr/ADR-032-ui-independence.md) · G0/G1/G4/G6 · REQ-003/009/014/018/030/053/067/069–071/091–093 · CTS-003/009/014/030/041/061/076/078–080/102/103. Headless builds, UI replacement, crash isolation and the three-guest serial lab are distinct acceptance targets. No CTS status changes. / 无图形构建、界面替换、崩溃隔离和三来宾串口实验分别验收。系统 CTS 状态不变。

[PC Live 26–30](../management/PC-26-30.md) · REQ-089–093, REQ-097–105 · G1/G3/G5/G6 · ADR-021/028/029/031. Emulation contributes partial evidence only. / PC 仿真仅提供局部证据，系统 CTS 仍未运行。

Canonical requirements and tests live in `spec/contract.json` and `spec/tests/acceptance.json`. The pilot uses extra local IDs; mappings below indicate **partial relevance**, not completed REQ or CTS. All canonical tests remain `not_run`. A real CTS result must include environment, target, revision, output and reviewer.

| Pilot work | Source | REQ links | Test evidence target | Current status |
| --- | --- | --- | --- | --- |
| Named plan admission | [Core](../crates/paos-core/src/plans.rs), [reopen test](../crates/paos-core/tests/pilot.rs) | REQ-010/012/014/017/034 | Reject gaps before dispatch. Recheck prior grants without charging them. Audit expired and revoked attempts on a new step and replay. | Local simulation, partial only |
| Linux peer admission | [Daemon](../crates/paos-local/src/linux.rs) | REQ-009/012/023 | Reject an unexpected UID before creating a session and allow a subsequent matching UID. | Kernel account only |
| Domain/actor/issuer/audience/task binding | `paos-policy`, `paos-core` | REQ-004, REQ-009, REQ-010, REQ-011 | shared vectors P01-P09, P16; CTS-004/009/011 only partial, no real auth/delegation | oracle and Rust vectors passed |
| Version/epoch/term/expiry/revocation | `paos-policy`, `paos-core` | REQ-010, REQ-012, REQ-036 | P10-P15, P19; CTS-012 partial; no offline signature | oracle and Rust vectors passed |
| Request validation / quota | `paos-types`, `paos-policy`, SQL | REQ-013, REQ-014, REQ-038 | P17-P21; CTS-013/014 partial | oracle, SQL and Rust passed |
| Run/invocation state / durable read mock | `paos-types`, `paos-core`, `pilot/schema.sql` | REQ-017, REQ-018, REQ-019, REQ-034, REQ-038 | Rust transition, reopen and concurrency tests; CTS-014/017-019 only partial | SQL and Rust replay, rollback, reopen and concurrency passed |
| CLI across processes and revoke | `paos-cli/tests/cli.rs` | REQ-010, REQ-034, REQ-038 | Rust CLI process smoke | passed |
| Concurrent SQLite first-open | `paos-core/tests/pilot.rs` | REQ-038 | Race two connections on a fresh database and exercise grant, invocation and persisted quota; CTS-038 partial | Windows Rust passed |
| Local capability discovery | `paos-core/tests/pilot.rs`, `paos-cli/tests/cli.rs` | REQ-009, REQ-013, REQ-038 | Fixed demo capability filters and invocation denial without a grant; system CTS pending | Windows Rust passed |
| Local audit inspection/export | `paos-core`, `paos-cli/tests/cli.rs` | REQ-034, REQ-038 | Cross-process pagination plus streamed, single-snapshot JSON export from active DB or version/integrity-checked snapshot, with a source marker; damaged snapshot rejected before output; CTS-034 partial, without full access/retention controls or tamper evidence | Windows format/test (49 passed, 2 ignored)/build/Clippy passed; static validators passed; x86_64/ARM64 Rust, spec and QEMU CI passed ([PR #84](https://github.com/JayM0826/PAOS/pull/84)) |
| Grant administration denial audit | `paos-core/tests/pilot.rs` | REQ-034 | Valid-ID issue conflicts and revoke denials are logged in the same transaction; grant state remains unchanged | Windows workspace passed; malformed input and storage failures may remain unaudited |
| Local revoke/replay ordering | `paos-core/tests/pilot.rs` | REQ-012, REQ-014, REQ-034 | Controlled orders and contention, audit sequence, quota and reopen; CTS-012/014/034 partial | Windows Rust passed |
| Status read snapshot | `paos-core/tests/pilot.rs`, `paos-cli/tests/cli.rs` | REQ-018, REQ-038 | Counter consistency while invocations commit; rejects an uninitialized file without writing | Windows Rust passed |
| Lost local invocation reply | `paos-cli/tests/cli.rs` | REQ-014, REQ-034, REQ-038 | Subprocess stdout write failure after commit, replay on reopen, one quota charge and ordered audit; CTS-014/034 partial | Windows Rust passed |
| First Linux local daemon | `crates/paos-local`, `paos-core` | REQ-009, REQ-012, REQ-014, REQ-023, REQ-034, REQ-038, REQ-070–072 | Actual client and owner-only Unix socket, kernel UID, request validation, inclusive 30-second age / 2-second future checks on requests and responses, durable logical receipt replay; authenticated stale/future rejects append a body-free `transport.request.reject` event before replying, and audit-write failure prevents dispatch; CTS-009/012/014/023/034/079–082 partial | Ubuntu 24.04 x86_64 and ARM64 CI passed workspace format/test/build/Clippy and Linux integration coverage for stale/future event classification and persistence, no invocation/quota change, audit-page/export visibility, audit-write failure closed as retryable `UNAVAILABLE`, clock-failure dispatch gate, and reconnect replay. No persistent cross-session transport-ID ledger; audit remains mutable by the DB owner and has no automatic retention. Full CTS remain `not_run`; see ADR-025 and [PR #110](https://github.com/JayM0826/PAOS/pull/110), [PR #111](https://github.com/JayM0826/PAOS/pull/111). |
| Local client transport errors | `crates/paos-local/src/linux.rs`, `crates/paos-local/tests/local_daemon.rs` | REQ-007, REQ-009 | Missing endpoint, incomplete handshake and lost reply produce bounded structured errors with code, retryability and correlation ID; CTS-009 partial, system CTS remain `not_run` | Error classification unit test and both Linux process regressions passed in Ubuntu x86_64 and ARM64 CI ([PR #99](https://github.com/JayM0826/PAOS/pull/99)) |
| Linux daemon startup guards | `crates/paos-local/tests/local_daemon.rs` | REQ-071 | Preserve an occupied non-socket path byte-for-byte; reject exposed database or parent-directory permissions before socket creation; supports ADR-023 boundary only, CTS-079–082 remain `not_run` | Both Linux process tests passed in Ubuntu x86_64 and ARM64 CI ([PR #95](https://github.com/JayM0826/PAOS/pull/95)) |
| Interrupted writer admission | `crates/paos-local/tests/local_daemon.rs` | REQ-014, REQ-034, REQ-038 | Kill the admitted daemon before SQLite grants the writer. Reopen the same store and retry with one completion and quota charge. | Linux process integration |
| 100 mock invocations replayed | `crates/paos-local/tests/local_daemon.rs` | REQ-014, REQ-018, REQ-034 | Verify 100 identical retries over multiple sessions and a daemon restart, one charge, ordered audit and rejection after rebinding the run. The only supported argument is Celsius, so a different unit is rejected before dispatch. CTS-014 partial. | Linux process integration |
| Contract and layout | `spec/validate.py`, `tools/verify_layout.py` | REQ-039, REQ-040, REQ-041, REQ-063, REQ-078 | both localized doc IDs, 65 fixtures, 118 planned CTS, manifest/include consistency | static only |

The pilot does not implement identity enrollment, full grant delegation, secure sandbox, device/network, durable distributed journal, component lifecycle, storage governance or production security. A successful mock does not prove full requirements. Before expanding work, extract exact per-method IDL, full DTO conversion rules, authorization matrix and failure/recovery tests; link new cases to canonical CTS without changing statuses prematurely.

## v0.3 planned language work

| Work | Requirements | Planned tests | Status |
|---|---|---|---|
| ADR-022 + module matrix | REQ-064–069 | CTS-074–078 | Design only |
| Canonical IDL/SDK, IPC/FFI and wire values | REQ-070–072 | CTS-079–082 | Not implemented |
| Toolchain and AI engineering checks | REQ-073–075 | CTS-083–085 | Windows Rust baseline verified; system CTS planned |
| Matched evaluation, migration and evidence | REQ-076–078 | CTS-086–089 | Not run; static structure only |

---

# 原型需求追踪（中文）

规范需求及用例位于 contract 和 acceptance。pilot 局部 ID 仅表示部分关联，不等于 REQ/CTS 完成；118 CTS 全 not_run，真实结果须有环境、目标、版本、输出及审查者。

| 原型工作 | 来源 | REQ | 证据目标 | 当前 |
|---|---|---|---|---|
| 命名计划准入 | [核心](../crates/paos-core/src/plans.rs)、[重开测试](../crates/paos-core/tests/pilot.rs) | 010/012/014/017/034 | 拒绝越序。重验前序授权且不重复扣额。新步骤与重放的授权到期、撤销均记录拒绝审计。 | 仅本地模拟，部分覆盖 |
| Linux 对端准入 | [后台](../crates/paos-local/src/linux.rs) | 009/012/023 | 创建会话前拒绝错误 UID，后续匹配 UID 仍可接入。 | 仅内核账户 |
| 域/主体/签发/受众/任务绑定 | policy/core | 004,009–011 | P01–09/P16；CTS-004/009/011 部分，无真实认证/委托 | oracle 和 Rust 向量通过 |
| 版本/epoch/term/过期/撤权 | policy/core | 010,012,036 | P10–15/P19；CTS-012 部分，无离线签名 | oracle 和 Rust 向量通过 |
| 请求验证/配额 | types/policy/SQL | 013,014,038 | P17–21；CTS-013/014 部分 | oracle、SQL 和 Rust 通过 |
| run/invocation/持久模拟读取 | types/core/schema.sql | 017–019,034,038 | Rust 转换、重开/并发；CTS-014/017–019 部分 | SQL 与 Rust 重放、回滚、重开及并发通过 |
| CLI 跨进程与撤权 | paos-cli/tests/cli.rs | 010,034,038 | CLI 冒烟 | 通过 |
| SQLite 并发首次打开 | paos-core/tests/pilot.rs | 038 | 两连接竞争新库，验证授权、调用及持久配额；CTS-038 部分 | Windows Rust 通过 |
| 本地能力发现 | paos-core/tests/pilot.rs、paos-cli/tests/cli.rs | 009、013、038 | 模拟能力状态过滤及无授权调用拒绝；系统 CTS 待执行 | Windows Rust 通过 |
| 本地审计查阅/导出 | paos-core、paos-cli/tests/cli.rs | 034、038 | 跨进程分页及同一快照流式导出已提交记录；支持版本及完整性检查通过的活动库/快照并标明来源；损坏快照在输出前拒绝；CTS-034 部分，尚无完整访问/保留控制或防篡改证据 | Windows 格式/测试（49 通过、2 忽略）/构建/Clippy 通过；静态检查通过；PR #84 的 GitHub x86_64/ARM64 Rust、规范和 QEMU 检查通过 |
| 授权管理拒绝审计 | paos-core/tests/pilot.rs | 034 | 合法 ID 的签发冲突和撤销拒绝在同一事务中留痕，授权状态不变 | Windows workspace 通过；非法输入和存储故障仍可能没有审计 |
| 本地撤权与重放顺序 | paos-core/tests/pilot.rs | 012、014、034 | 两种提交顺序与并发、审计序号、配额和重开；CTS-012/014/034 部分 | Windows Rust 通过 |
| 状态快照 | paos-core/tests/pilot.rs、paos-cli/tests/cli.rs | 018、038 | 调用提交期间检查计数一致性，拒绝未初始化文件且不写入 | Windows Rust 通过 |
| 本地调用应答丢失 | paos-cli/tests/cli.rs | 014、034、038 | 子进程提交后标准输出故障，重开恢复回执，配额只扣一次，审计有序；CTS-014/034 部分 | Windows Rust 通过 |
| 首个 Linux 本地后台 | crates/paos-local、paos-core | 009、012、014、023、034、038、070–072 | 真实客户端和属主套接字、内核 UID、请求校验、请求/响应时效窗口（早 30 秒/晚 2 秒，含边界）、持久逻辑回执重放；已核验的过旧/超前请求在回复前写入不含正文的 `transport.request.reject` 事件，审计写入失败时禁止派发；CTS-009/012/014/023/034/079–082 部分 | Ubuntu 24.04 x86_64 与 ARM64 CI 的工作区格式/测试/构建/Clippy 及 Linux 集成测试覆盖了时效事件分类和持久化、不改变调用/配额、审计分页/导出可见、审计写入失败时返回可重试 `UNAVAILABLE` 且不派发、时钟失败派发门禁和重连重放。无跨会话持久传输 ID 账本；数据库属主仍可修改审计，无自动保留策略。完整 CTS 仍为 `not_run`；见 ADR-025、[PR #110](https://github.com/JayM0826/PAOS/pull/110) 和 [PR #111](https://github.com/JayM0826/PAOS/pull/111)。 |
| 本地客户端传输错误 | crates/paos-local/src/linux.rs、crates/paos-local/tests/local_daemon.rs | 007、009 | 端点缺失、握手未完成及回执丢失时，返回有界结构化错误，含 code、可重试性和关联 ID；仅为 CTS-009 部分证据，系统 CTS 仍为 `not_run` | 错误分类单元测试及两项 Linux 进程回归已在 Ubuntu x86_64 和 ARM64 CI 通过（[PR #99](https://github.com/JayM0826/PAOS/pull/99)） |
| Linux 后台启动防护 | crates/paos-local/tests/local_daemon.rs | 071 | 保持已占用的非套接字路径逐字节不变；数据库或父目录权限过宽时，在创建套接字前拒绝启动；仅为 ADR-023 边界提供支持，CTS-079–082 仍为 `not_run` | 两项 Linux 进程测试已在 Ubuntu x86_64 和 ARM64 CI 通过（[PR #95](https://github.com/JayM0826/PAOS/pull/95)） |
| 等待写锁期间退出 | crates/paos-local/tests/local_daemon.rs | 014、034、038 | SQLite 授予写锁前终止已受理请求的后台，重开原库后重试，只完成和扣额一次 | Linux 子进程集成测试 |
| 套接字回执丢失 | crates/paos-local/tests/local_daemon.rs | 014、034、038 | 客户端停收后调用仍提交，重启后台再重试可重放回执，配额只扣一次，审计有序 | Linux 子进程集成测试 |
| 模拟调用重放 100 次 | crates/paos-local/tests/local_daemon.rs | 014、018、034 | 跨多个会话及后台重启重放 100 次，验证只扣一次配额、审计有序、改绑执行被拒绝。当前唯一支持的参数是摄氏度，其他单位在派发前被拒绝。CTS-014 部分 | Linux 子进程集成测试 |
| Storage capacity and crash recovery / 存储容量与崩溃恢复 | `crates/paos-core/src/capacity_tests.rs`, `distribution/qemu` | REQ-014, REQ-034, REQ-045 | Physical ext4 cases verify rollback and one-charge retry. Recovery-write failure cuts stage receipt/generation/degraded/audit changes, exhaust the disposable filesystem to real `ENOSPC`, force SQLite WAL `SQLITE_FULL`, and verify rollback plus reserve/degraded-state handling. A second child is killed after rollback but before the admission guard handles disk-full; after restart the durable degraded latch/reserve remain, writes stay blocked, and same-ID retry commits one receipt/audit and advances generation once. Code/test head `8ada4f7` passed Rust/spec/pilot PR [#49565940198](https://github.com/JayM0826/PAOS/actions/runs/49565940198), including x86_64/ARM64 Rust checks and the physical ext4 fixture, and dual-architecture QEMU [#49565940217](https://github.com/JayM0826/PAOS/actions/runs/49565940217). Earlier near-full post-commit and pre-commit QEMU cuts [#49406760696](https://github.com/JayM0826/PAOS/actions/runs/49406760696) verify queue/audit/quota persistence, prior-receipt replay, selective pressure-file reclamation and one-charge retry. This is partial CTS-049 process/QEMU-fixture evidence, not physical power-loss qualification; all canonical CTS remain `not_run`, and the test sentinel protects fixture cleanup rather than production user-asset reclamation. | Local database, disposable physical ext4 fixture and dual-architecture QEMU; Rust/spec checks, ext4 fixture and QEMU passed / 本地数据库、一次性真实 ext4 夹具与双架构 QEMU；Rust/规范检查、ext4 夹具与 QEMU 均通过 |
| 契约/布局 | validate.py/verify_layout.py | 039–041,063,078 | 双语 ID、65 样例、118 CTS、manifest/include | 静态 |

原型没有真实身份、完整授权委托、沙箱、设备/网络、分布式日志、组件生命周期、存储治理或生产安全。扩大范围前提取逐方法 IDL、DTO 转换、权限矩阵、失败恢复测试并关联 CTS，不提前改状态。

v0.3 语言任务：ADR-022 与矩阵 REQ-064–069/CTS-074–078（设计）；IDL/SDK、IPC/FFI、wire 数值 REQ-070–072/CTS-079–082（未实现）；工具链/AI 质量 REQ-073–075/CTS-083–085（Windows Rust 基线通过，系统 CTS 仍待执行）；对照实验/迁移/证据 REQ-076–078/CTS-086–089（未运行，仅静态）。

## Open hardware / 开放硬件

[ADR-028](../spec/adr/ADR-028-open-hardware.md) · [PAOS ONE](../hardware/README.md) · [Cases / 用例](../localization/acceptance.zh-CN.md)

| Scope / 范围 | Requirements / 需求 | Planned cases / 验收计划 | Status / 状态 |
| --- | --- | --- | --- |
| Core and board contract / 核心与板卡契约 | REQ-079–081 | CTS-090–092 | not_run |
| Editable design, extensions, owner control / 可编辑设计、扩展、所有者控制 | REQ-082–084 | CTS-093–095 | not_run |
| Physical controls, power and rollback / 物理控制、功耗与回退 | REQ-085–087 | CTS-096–098 | not_run |
| Reproducibility and independent ports / 复现与独立移植 | REQ-088–090 | CTS-099–101 | not_run |

## v0.5 · Independent builds and native intelligence / 独立构建与原生智能

| Work / 任务 | Requirements / 需求 | Acceptance / 验收 | Status / 状态 |
|---|---|---|---|
| G2/G6 · Target builds / 目标构建 | REQ-091–093 | CTS-102–103 | not_run |
| Platform and mobile scope / 平台与移动产品范围 | REQ-042, REQ-061 | CTS-071 | not_run |
| WP-033A · Rating / 智能评价 | REQ-094–096 | CTS-104–107 | not_run |
| WP-033B · Scheduling / 自动调度 | REQ-031, REQ-097–099 | CTS-108–111, CTS-118 | not_run |
| WP-053A · Publication / 服务发布 | REQ-013, REQ-070, REQ-100–102 | CTS-112–115, CTS-117 (SD-01) | not_run |
| G3/G5 · Decision audit / 决策审计 | REQ-103–105 | CTS-116 | not_run |

[ADR-029](../spec/adr/ADR-029-intelligence.md) · [Offline selection checks / 离线调度检查](../tools/verify_wp033_proposal.py) · [Discovery comparison / 发现结果比对](../tools/verify_wp053_proposal.py)

## Batch 3 evidence boundaries / 第三批证据边界

| Implementation / 实现 | Requirements / 需求 | Checks and limits / 检查与边界 |
|---|---|---|
| [WP-011](WP-011-LINUX-MOCK.md) · ADR-023/024/025 | REQ-009/012/023 | Reject malformed or reserved account IDs. An inherited socket still uses the connected principal. Replay after revocation fails. No application identity. / 拒绝格式错误或保留的账户编号。继承连接仍沿用原连接主体，撤权后无法重放，尚未识别应用身份。 |
| [WP-012/042](PILOT-001.md) · ADR-021 | REQ-018/034/045 | A fractional sequence or invalid first event blocks paged reads and snapshot publication. Preserve incomplete migrated streams. No recovery authority. / 非整数序号或非法起始事件阻止分页读取和快照发布。保留不完整的迁移流，未授予恢复权限。 |
| [WP-033A/B](../tools/placement/README.md) · ADR-029 | REQ-094–098, REQ-100–102 | Recompute one rating, read declarations and compare 25 selections with an independent oracle. No authenticated evaluator, live publication, transfer or settlement. / 复算一份评级、读取声明，独立比对 25 个决策。没有认证评价者、真实发布、传输或结算。 |
| [Linux pilot / Linux 原型](../cts/run.py) · ADR-021/023 | REQ-014/018/032 | CTS-014 partial. 100 replays, one mock completion, unit rejection at input, conflict and revocation. / 局部检查，重放 100 次、一次模拟完成、输入拒绝不支持的单位、绑定冲突及撤权。 |
| [WP-062 lab / 启动实验](../distribution/README.md) · [Evidence / 证据](../cts/README.md) | REQ-038/039/045 | CTS-038/049 partial. Bind the boot catalog and EFI region to the live ISO. Recheck recovery under capacity and commit interruptions. QEMU only. / 局部检查，核对现场镜像启动目录和 EFI 区域，验证空间耗尽及提交中断下的恢复。仅限 QEMU。 |

Reports are linked from [#138](https://github.com/JayM0826/PAOS/issues/138). The catalog remains unchanged. / 报告入口见任务记录，验收目录保持不变。

## Batch 4 evidence boundaries / 第四批证据边界

[Issue #140 / 任务](https://github.com/JayM0826/PAOS/issues/140) · [Reproduction / 复现](../cts/README.md) · [Progress / 进度](../PROGRESS.md)

| Work / 工作 | Requirements / 需求 | Evidence and limits / 证据与限制 |
|---|---|---|
| G0/G1 · WP-002/011 · [ADR-030](../spec/adr/ADR-030-application-identity.md) | REQ-009/012/014/023/034 | [Offline model](../tools/app_identity/model.py) compares the admitted and sending processes. The Linux mock still relies on the connecting account. No new runtime identity. / 离线比对准入进程与发送进程。Linux 模拟后台仍按连接账户识别，未新增运行时身份。 |
| G3 · WP-030 · [Plan receipts / 计划回执](WP-030-LOCAL-PLANS.md) | REQ-010/012/014/017/034 | The next step rejects a matching receipt bound to the daemon. The direct plan still works. / 后续步骤拒绝把标识相同的后台回执视为前序完成。直接计划仍能执行。 |
| G1/G4 · WP-012/042 · [Journal / 日志](../crates/paos-core/src/history.rs) · ADR-021 | REQ-018/034/045 | Validate the affected stream inside the writer transaction. A skipped mandatory insert aborts local writes or migration. This cannot authenticate an arbitrary database. / 写事务内检查受影响的流，必需记录未插入时中止本地写入或迁移。无法认证任意数据库。 |
| G3 · WP-033A/B · [Planner / 调度](../tools/placement/README.md) · ADR-029 | REQ-031/094–100 | CTS-104–107/110/118 partial. Recompute all three ratings, compare the 25 cases and re-evaluate transfer eligibility. No real model or spending. / 局部检查复算三份评级、比对 25 个场景并重评外发资格。未接入真实模型或费用。 |
| G5 · WP-053A · [Directory / 目录](../tools/service_directory/README.md) · ADR-027/029 | REQ-013/070/100–102 | CTS-112/113/117 partial. Five declarations, stale approval, equal pages, redacted details and client-specific revocation. The directory time cannot refresh expired ratings. / 局部检查五种声明、失效的批准、同权分页、受限详情与分客户端撤权。目录时间不能刷新过期评级。 |
| G6 · WP-060/062 · [Build / 构建](../distribution/README.md) · [Candidates / 候选](../hardware/ports/WP-062-first-board-review.md) · ADR-028 | REQ-038/039/045/089/090 | CTS-038/049 partial. Recheck the live ISO, EFI region, initramfs and archive. No physical CTS-100/101 evidence or board approval. / 局部核验现场 ISO、EFI 区域、初始文件系统与归档。没有 CTS-100/101 实机证据或板卡批准。 |

The [runner](../cts/run.py) now covers parts of 12 definitions including CTS-014. All 118 catalog entries remain `not_run`. / [运行器](../cts/run.py)现已覆盖包括 CTS-014 在内的 12 个条目的部分行为。全部 118 项系统验收仍未运行。

## Batch 5 evidence boundaries / 第五批证据边界

[Issue #142 / 任务](https://github.com/JayM0826/PAOS/issues/142) · [Integration review / 集成评审](../management/INTEGRATION-REVIEW.md) · [Evidence / 证据](../PROGRESS.md)

| Work / 工作 | Requirements / 需求 | Evidence and limits / 证据与限制 |
|---|---|---|
| G0/G1 · WP-002/011 · [ADR-030](../spec/adr/ADR-030-application-identity.md) | REQ-009/012/014/023/034 | [Offline session tests](../tools/app_identity/test_lifecycle.py) reject mixed writers, transferred sessions and revoked grants. CTS-014 still covers a Linux account and one mock. / 离线测试拒绝混合发送者、转交会话与已撤销授权。CTS-014 局部证据仍仅涉及 Linux 账户和固定模拟能力。 |
| G1/G4 · WP-012/042 · [ADR-021](../spec/adr/ADR-021-local-pilot.md) | REQ-018/034/045 | [Journal and receipt checks](../crates/paos-core/tests/journal_integrity.rs), [recovery](../crates/paos-core/src/storage.rs) and [scale probes](PILOT-001.md). CTS-049 partial. A trusted source and stopped old writers are still needed. / 检查日志与回执、恢复写入和不同规模下的开销。CTS-049 仅有局部证据，仍须信任来源并停止旧写入者。 |
| G3 · WP-030 · [Plans / 计划](WP-030-LOCAL-PLANS.md) | REQ-010/012/014/017/034 | No advancement after a damaged receipt or journal. Prior grants are checked first. No external effects. / 前序回执或日志损坏会阻止推进。先重验授权，未接入外部执行。 |
| G3/G5 · WP-033A/B, WP-053A · [ADR-027](../spec/adr/ADR-027-service-discovery.md) · [ADR-029](../spec/adr/ADR-029-intelligence.md) | REQ-013/031/070/094–102 | [Separate rating sets and directory checks](WP-033-DIRECTORY-BINDING.md). CTS-104–107/110/112/113/117/118 partial. Simulated re-selection and revocation confer no invocation right. / 分离两组评级并核对目录。九项局部证据只覆盖模拟重选与撤权等行为，选型不授予调用权限。 |
| G6 · WP-060/062 · [ADR-028](../spec/adr/ADR-028-open-hardware.md) | REQ-038/039/045/089/090 | Live ISO payloads and guest kernel identity in [QEMU](../distribution/README.md), CTS-038/049 partial. The [UEFI review](../hardware/ports/README.md) cannot approve activation or satisfy CTS-100/101. / QEMU 现场核对启动文件和来宾内核版本。UEFI 材料检查无法批准实机激活或完成 CTS-100/101。 |

The [runner](../cts/README.md) still exercises parts of 12 definitions. All 118 system cases and all 10 language evaluations remain `not_run`. / [运行器](../cts/README.md)仍只检查 12 条定义的部分行为。118 项系统验收和 10 项语言评估均保留未运行状态。

## [Withdrawal / 撤回](WP-053-SERVICE-DISCOVERY.md)

Batch 8 candidate from `75d4a43` · G3/G5 WP-053A/033B · REQ-009/033/034/101/102 · ADR-027 SD-01/06 and ADR-029. Partial offline demonstration only. / 第八批候选，仅离线演示部分行为。

Only the independent harness publisher role may withdraw `dir:offline / listing:editor / 1` once per instance. Forged roles, wrong keys and boolean revisions preserve pages. Submission checks cannot restore rows. Client revocation remains independent. No durable ownership or historical order handling. / 每个实例仅允许测试环境独立提供的发布者角色撤下一次指定条目。伪造角色、错误键和布尔版本不改变分页。声明检查不能恢复条目，客户端独立撤权。未实现持久归属或历史订单处理。

## Synthetic directory suggestion / 合成目录建议对比

Correction to `e6efe17` · The zero-cost standalone suggestion started local. Run `python -B -m tools.service_directory` for the new `synthetic_directory_suggest` comparison. Both clients move from cloud to this device when egress closes and lose access after withdrawal. Patch still goes cloud → personal domain → NO_MATCH at coding floor 100. / 修正原独立建议因零成本直接选本机而缺少重选的问题。运行上述命令，新增的目录建议对比中双方禁外发后均从云端转到本机，撤回后均被拒。补丁编码门槛仍为 100，依次选择云端、个人域、无匹配。

Only the harness compares editor revision 1 (dev-tools r3) suggest, coding minimum 90. Local upfront cost and ceiling are fixed at 4000 fictional units for both decisions, cloud estimate 3000, cap 9000. No real cost. Only egress narrows. Each call checks visibility, expiry and the full declaration before recomputing shared-clock ratings at the same instant. Revocation, altered declarations and clock rewind fail closed. The patch-only mapping, base pricing, grants and evidence remain unchanged. Zero sends. / 仅测试环境对比编辑器版本 1（dev-tools r3）的建议操作，编码下限 90。两次本机预估费用与上限均为虚构的 4000 单位，云端预估 3000，预算 9000，不产生实际费用。仅收紧外发，每次先检查可见性、有效期与完整声明，再按同一时刻重算评分。拒绝撤权、声明篡改和时间回退。补丁专用映射、基础定价、授权与证据不变，零发送。
