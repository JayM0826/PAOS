# Resident task ledger / 常驻任务账本

[Core design / 核心设计](../../spec/adr/ADR-037-general-core.md) · [Identity / 身份](IDENTITY.md) · [Peer protocol / 对端协议](NETWORK.md) · [Inference / 推理](ASSISTANT.md)

Desktop and Edge each own one local [Rust Core](../../crates/paos-core/src/system/mod.rs) process for the lifetime of their controller. One comparison consumes one of **512 persistent task credits on each participant**. The simulator uses the integer reservation API for these credits. They are independent of the assistant's temporary inference account and have no cash value. Micro retains a separate session counter.

桌面端和 Edge 在控制器运行期间各持有一个本地 [Rust Core](../../crates/paos-core/src/system/mod.rs) 进程。每次比较各消耗一份持久任务额度，**每端共 512 份**。仿真使用整数预留接口记账，任务额度与助理的临时推理账户分开，没有实际货币价值。Micro 使用独立的会话计数器。

## Session / 会话

The guest calls `identity.boot(role)` once before entering `with Ledger(role) as book`. [PID 1](init.sh) supplies a private role-bound volume. Only the first boot with a lone identity record can consume `RESIDENT_FRESH=1` to run `system-init`. Every later session needs the existing `core.lock` and `core.db` and uses `system-open`. Rust may recover a private rollback journal. Missing files, unsafe paths, wrong enrollment, incompatible stores or invalid receipts stop startup. Never delete an incomplete session to regain a budget.

来宾先调用一次 `identity.boot(role)`，再进入 `with Ledger(role) as book`。[初始进程](init.sh) 提供绑定角色的私有卷。仅首启且目录中只有身份记录时，才允许消费 `RESIDENT_FRESH=1` 运行 `system-init`。后续会话必须带有原先的 `core.lock` 和 `core.db`，通过 `system-open` 打开。Rust 可恢复私有回滚日志。文件缺失、路径不安全、登记不符、存储不兼容或回执无效都会阻止启动。不得删除未完成会话来恢复额度。

The domain is the SHA-256 of the exact CA PEM bytes. A separate Core anchor binds the enrollment digest, including the role, local certificate and pin manifest. Rotating the device label clears local consent and preserves that anchor. The role's single deployment provides `memory.compare` or `memory.indicate`. The operator, local account, storage and fixed callbacks are trusted. The anchor cannot authenticate a human user. Network peers still require mutual TLS and admission.

域标识为 CA 的 PEM 文件原始字节的 SHA-256。独立的 Core 锚点绑定登记摘要，覆盖角色、本机证书和固定摘要清单。轮换设备标识会清除本地授权并保留锚点。角色只登记一个服务实例，能力为 `memory.compare` 或 `memory.indicate`。实验信任操作者、本地账户、存储和固定回调。锚点无法认证自然人身份，对端仍须通过双向 TLS 和准入检查。

## Dispatch and recovery / 派发与恢复

- `book.execute(operation)` checks local consent, issues a task-specific grant, submits one step and claims it. Core reserves one credit and starts the hold before the zero-argument callback. Inside the callback use `book.authorized()` before each effect. The identity directory is locked for the operation, so the controller applies consent changes between dispatches. Only `desktop`, `edge` or `equal` can settle the hold and finish the step.
- `book.execute(operation)` 检查本地授权，签发单任务许可，提交并领取唯一步骤。调用无参数回调前，Core 预留一份额度并标记开始。回调内每次产生外部效果前调用 `book.authorized()`。执行期间锁住身份目录，控制器在两次派发之间处理授权变更。只有 `desktop`、`edge`、`equal` 三种结果可以结算并完成步骤。
- `completed`, `remaining`, `history` and `latest` describe local progress. On reopen Core checks each completed step, result and settled invocation against the role and enrollment, then checks the balance. A committed final result survives a lost reply. A missing reply alone never proves a commit. A revoked user may inspect history. Always check consent separately from `blocked`.
- `completed`、`remaining`、`history` 和 `latest` 描述本地进度。重开时根据角色与登记逐条核对已完成步骤、结果及结算调用，并检查余额。已提交的结果在回执丢失后仍能恢复，仅凭应答丢失无法判定提交。撤销授权后仍可查看历史。须分别核验授权与 `blocked`。
- After a failed dispatch, close the session. Retain both participants' records. On reopen an orphan grant is revoked, a ready task is cancelled and a running claim becomes `UNKNOWN`. These paths keep the ledger blocked. Reservations and disputed charges stay intact. Do not resend, refund or infer that an indicator change was rolled back. Compare the two ledgers and peer evidence before considering any separate recovery. This lab has no automatic reconciliation, malicious rollback protection or distributed exactly-once guarantee.
- 派发失败后关闭会话，保留双方记录。重开时撤销尚未提交任务的孤立许可，取消等待领取的任务，已领取但执行中断的任务进入 `UNKNOWN`。这些情况均保持阻断，保留预留和存疑的结算。不得重发、退款或推断指示器变化已经回滚。另行恢复前先核对双方账本和对端证据。实验尚无自动对账、防恶意回滚或分布式恰好一次保证。

## Verification / 验证

Use an unprivileged Linux account, Python 3.11+, OpenSSL 3 and the matching Rust CLI. The test skips without `PAOS_CORE_CLI`. Choose a private disk-backed temporary directory for filesystem tests. The real Core uses temporary enrollments and deterministic callbacks. The suite covers 101 tasks in one process, ten reopens with new work and a final exhaustion check at a reduced test limit. It also kills Core during a callback, loses replies at individual write boundaries and tests swapped roles and damaged receipts. These are process restarts. Guest reboot, host power loss, physical devices and formal CTS need separate evidence.

使用 Linux 普通账户、Python 3.11 及以上、OpenSSL 3 和对应版本的 Rust 命令行程序。未设置 `PAOS_CORE_CLI` 时测试会跳过。文件系统测试请选择位于磁盘上的私有临时目录。真实 Core 配合临时登记和确定性回调，验证同进程 101 次任务、十次重开后继续执行，以及测试限额调低后的最终耗尽检查。还覆盖回调期间终止核心、各写入阶段应答丢失、跨角色换库和回执损坏。此处为进程级重启。来宾重启、宿主掉电、实物设备和正式 CTS 需要单独证据。

```sh
cargo build --locked --release -p paos-cli
PAOS_CORE_CLI="${CARGO_TARGET_DIR:-$PWD/target}/release/paos" \
  python3 -B -W error -m unittest -v distribution.resident.test_core
```
