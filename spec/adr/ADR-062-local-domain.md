# ADR-062 · Two local agents under one authority / 统一授权下的两个本地智能体

[Architecture §1](../en/PAOS-Architecture-v0.5-en.md#ai-principals) · [架构第 1 章](../zh/PAOS-Architecture-v0.5-zh.md#ai-principals) · [ADR-061](ADR-061-agent-authority.md) · [Independent review / 独立评审](../../management/REVIEW-331-340.md)

**Scope / 范围** · Batches 331–340, Linux Full preview. This decision applies REQ-009, REQ-010, REQ-012 and REQ-018 to a trusted local experiment. It changes no canonical schema, approval rule or CTS status. CTS-010, CTS-012 and CTS-014 remain planned (`not_run`).

第 331–340 批，Linux Full 预览。将上述要求用于可信本地实验，不改变规范数据结构、审批规则及 CTS 状态。上述 CTS 仍属计划，尚未执行。

## Decision / 架构决策

Use one owner, one resident Rust Core and one private `domain.1` volume. Two local agents can prepare work concurrently. One authority serializes grants, task transitions and effects so competing requests cannot spend independent copies of a balance. A slow execution can delay both agents. Desktop restart must leave the service, Core and task IDs intact.

本地计算域由一个所有者、一个常驻 Rust Core 和一个私有 `domain.1` 卷组成。两个本地智能体可并行准备任务。统一授权服务串行处理授权、任务状态变更及实际操作，防止并发请求各自扣减一份余额。慢操作可能阻塞双方。重启桌面须保留服务、Core 和任务编号。

The [domain service](../../distribution/unified/domain_service.py) stores `schema`, `identity`, `base` (the `agent.2` state), `bindings` and an optional `legacy` archive in one snapshot. Align one binding per task. Each new task records actor, epoch and any consumed grant number. For each grant, the linked completed and uncertain tasks must account for exactly the uses spent. Validate before rebuilding the session. Rebind current drafts and approved tasks to their agents, and recreate a Core permit only for an outstanding approval.

[域服务](../../distribution/unified/domain_service.py)在同一快照保存 `schema`、`identity`、`base`（`agent.2` 状态）、`bindings` 与可选的 `legacy` 归档。绑定记录与任务逐项对应。新任务记录主体、代次及实际消费的授权编号。每条授权关联的已完成和未决任务数必须等于已扣次数。重建会话前先验证快照，将当前草稿及已批准任务重新绑定到相应智能体，仅为尚未使用的批准重建 Core 单次许可。

### Identity and Core mapping / 身份与 Core 映射

- The [identity record](../../distribution/unified/domain_identity.py) assigns distinct random 128-bit labels to the owner, `alpha` and `beta`. Labels survive reopening the same validated volume. Each agent starts at epoch 1. Rotation increments that agent's epoch and revokes its old grants, drafts and pending approvals. A new generation cannot assume an older generation's outstanding authority. A replacement deployment requires independent enrollment under ADR-061.

  [身份记录](../../distribution/unified/domain_identity.py)给所有者、`alpha` 和 `beta` 分配不同的 128 位随机标识。同一卷通过校验并重新打开后保留标识。智能体代次从 1 开始。轮换递增指定智能体的代次，撤销旧授权、草稿及待执行的批准，新代次不能继承旧代次尚未消费的权限。替换部署仍须依 ADR-061 独立注册。

- The [Core adapter](../../distribution/unified/agent_core.py) keeps `operator` as the requesting user. `bind_actor` registers each active generation as a separate session device, for example `alpha.1` and `beta.1`, with its own capability services. The local label and generation form a binding fingerprint. `bind_task` pins the task to a device before a one-use Core permit is issued. Keep the older generic `agent` route out of domain dispatch. Two device records represent two local execution targets. They establish neither physical device identity nor key possession.

  [Core 适配器](../../distribution/unified/agent_core.py)保留 `operator` 作为请求用户。`bind_actor` 将两个当前代次分别登记为会话设备，例如 `alpha.1` 与 `beta.1`，各自注册能力服务。本地标识与代次组成绑定指纹。`bind_task` 在签发 Core 单次许可前固定任务的目标设备。域内派发不得回退到旧的通用 `agent` 路径。两个设备记录表示本地执行目标，不证明物理设备身份或密钥持有权。

### Authority and execution / 授权与执行

The owner may approve a single task or issue a bounded grant. Keep up to 32 append-only grant records, each with 1–32 uses and a lifetime of 1–86,400 seconds. A number selects a record and grants no rights by itself. Recheck the agent, epoch, capability, file name and version where applicable, revocation, remaining uses and expiry under the same lock at execution. Reject at expiry and on clock rollback. Preserve the time watermark even on expiry denial. Keep revocation and rotation available during clock rollback.

所有者可批准单项任务，或签发限次限时授权。最多保留 32 条只追加的记录，每条可用 1 至 32 次，有效期 1 至 86,400 秒。编号只用于定位记录。执行时在同一把锁内复核智能体、代次、能力、适用的文件名及版本、撤销状态、剩余次数和到期时间。到期或时钟回拨时拒绝使用。因到期拒绝也须保存时间水位，回拨期间仍可撤权与轮换。

The authorization instant is admission under the writer lock after IPC. Expiry blocks new admissions, including waiting jobs. It does not abort work already admitted. The panel supports only volumes without beta task history.

准入时刻为进程回包后持写锁核准的时刻。过期将阻止新准入，包括等待中的作业。已经准入的操作不会因到期中断。任务面板仅支持无 beta 任务历史的卷。

Commit any grant debit and the task's `uncertain` intent together before execution. Require the matching Core receipt before publishing completion. An interruption can consume a use without a confirmed result. Reconcile from durable state and never replay automatically. The three local operations are `file.inspect`, `memory.read` and `file.protect`. The last applies a service-level write lock. Only the owner may remove it. None authorizes model egress.

执行前将授权扣次和任务的 `uncertain` 未决意图一并落卷。收到匹配的 Core 回执后才能发布完成状态。中断可能已扣次但没有确认结果，应依据持久记录核对，禁止自动重放。三项本地操作分别为 `file.inspect`、`memory.read` 和 `file.protect`。最后一项设置服务级写保护，仅所有者可解除。三项均不授权向模型外发数据。

### Private peers and scheduling / 私有进程通信与调度

The trusted host selects the agent before launching a [fixed worker](../../distribution/unified/domain_peer.py). Accept one matching request over a private Linux Unix-domain socket pair. Verify kernel `SCM_CREDENTIALS` against the child PID and expected UID and GID before reaping. Reject self-asserted identity, extra messages, descriptors, timeouts and abnormal exits before dispatch. The host owns consent. A worker cannot approve its own task or read another agent's work.

可信宿主在启动[固定工作进程](../../distribution/unified/domain_peer.py)前选定智能体。Linux 私有 Unix 域套接字对只接收一条匹配的请求。回收进程前用内核 `SCM_CREDENTIALS` 核对指定子进程 PID 和预期 UID、GID。遇到自报身份、多余消息、描述符、超时或异常退出时不得派发。审批由宿主控制，工作进程不能自批或读取另一智能体的任务。

The [in-memory queue](../../distribution/unified/domain_jobs.py) uses two threads, at most eight outstanding jobs including running work, and 128 records per session. Reject duplicate pending task IDs and overflow. Cancel only queued jobs. Closing stops admission, cancels queued jobs and waits for running jobs. A job ID or status cannot replace a durable task receipt. Measure peer overlap and serialized execution separately.

[内存队列](../../distribution/unified/domain_jobs.py)使用两个线程，排队和运行中合计最多八项，每会话最多 128 条记录。拒绝重复待处理任务编号和超量提交。仅排队中的作业可取消。关闭时停止接收、取消待执行作业并等待运行中的作业。作业编号或状态不能代替持久任务回执。分别测量工作进程重叠时间和串行执行时间。

### Migration and recovery / 迁移与恢复

Use the [offline importer](../../distribution/unified/domain_migrate.py) on one trusted read-only source copy and a separate private blank target. Preserve the source, validate both formats and verify the published state by reading it back. Create fresh domain identities. Never activate imported credentials, approvals or grants.

[离线导入器](../../distribution/unified/domain_migrate.py)只读取一份可信源卷副本，写入独立的私有空白目标卷。保留源卷，核验两种格式，发布后回读验证。生成新的域内身份。不得激活导入的凭据、批准或授权。

- **Home `home-v1`** · Archive the snapshot. Project compatible text into the new file list. Reserve original names, prefer the root folder on collision and assign aliases where needed. Retain incompatible content and task history in the private archive.

  **Home `home-v1`** · 归档快照，将兼容文本映射至新文件列表。预留原名，同名时根目录优先，必要时分配别名。不兼容内容和任务历史留在私有归档内。

- **Agent `agent.2`** · Preserve files, write protection and task history. Revoke imported drafts and approvals in the active copy. Do not assign old tasks to either new agent.

  **Agent `agent.2`** · 保留文件、写保护和任务历史。活动副本中的旧草稿和已批准任务转为已撤销。不得将旧任务分配给任一新智能体。

Reject aliases of the source, nonempty targets and invalid or oversized state. On interruption, verify the target independently or discard it while preserving the source. A summary exposes only format and counts. Keep the archive private because it can retain original text.

拒绝源卷别名、非空目标及无效或超限状态。中断后独立核验目标卷，或弃用目标卷并保留源卷。摘要仅显示格式与数量。归档可能含原文，须妥善保密。

## Evidence boundary / 证据边界

Exercise cross-agent denial, expiry, rotation, revocation while queued, exhaustion, interrupted writes and recovery without duplicate effects. This experiment assumes a trusted operator, intact private storage, a reliable clock and fixed local code. Malicious rollback, clock forgery, untrusted plugins, multi-user authentication, cross-device delegation, Edge and Micro each require separate evidence.

须验证跨智能体拒绝、到期、轮换、排队期间撤权、次数耗尽、写入中断及恢复后不重复执行。本实验依赖可信操作者、完好的私有存储、可靠时钟和固定本地代码。恶意回滚、时钟伪造、不受信插件、多用户认证、跨设备委托、Edge 和 Micro 均需独立举证。
