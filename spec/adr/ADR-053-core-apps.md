# ADR-053 · Declarative applications through Core / 经 Core 执行声明式应用

[Previous decision / 前序决策](ADR-052-guest-boundaries.md) · [201–220 scope / 实施范围](../../management/PLAN-201-250.md) · [Verification / 验证](../../management/QA.md)

## Decision / 决策

A trusted Linux operator may select one reviewed declaration for a memory reading. Full also supports a dedicated offline QEMU experiment with the same declaration. Keep the memory service, task checks and receipt validation in the existing Core path. A fixed interpreter gives the operator a choice of view while keeping scripts, executable paths and network destinations outside the package format. This experiment adds no native plug-in loader, public RPC or inference request.

可信 Linux 操作员可选用一份已审核的声明读取内存信息。Full 也可在专用的离线 QEMU 实验中使用同一份声明。内存服务、任务检查与回执核对沿用既有 Core 路径。固定解释器允许操作员选择视图，包格式不接受脚本、可执行路径或网络目的地。本实验不引入原生插件加载器、公共 RPC 或推理请求。

## Admission and ownership / 准入与职责

The [parser](../../distribution/unified/app_manifest.py) checks a separately approved SHA-256 digest over the exact ASCII bytes, up to 1,024 bytes. Version 1 requires exactly four fields. Reject duplicates, additional fields, unsupported types and any change to the approved bytes. The operator controls the trusted Core executable and keeps the approved digest outside the registry. A matching digest establishes byte equality only. It cannot identify a publisher, authorize execution or establish the integrity of the host.

[解析器](../../distribution/unified/app_manifest.py)对最多 1,024 字节的 ASCII 原文核对单独审定的 SHA-256 摘要。版本 1 仅接受以下四个字段，拒绝重复字段、额外字段、类型错误和任何偏离获批原文的改动。操作员负责选择可信 Core 程序，在注册表之外留存获批摘要。摘要匹配只能核对字节，不能证明发布者身份、授予执行权限或证明宿主完整性。

| Field / 字段 | Accepted value / 准入条件 |
| --- | --- |
| `api` | Integer 1 / 整数 1 |
| `id` | Three dot-separated components, each 1–16 lowercase ASCII letters / 三段英文小写字母，以点分隔，每段 1–16 个字符 |
| `capability` | `memory.read` |
| `view` | `available_mib` or `total_mib` / 可用或总内存，单位 MiB |

## Shared Core path / 共享 Core 路径

The [console](../../distribution/standalone/guest.py) and [broker](../../distribution/unified/app_broker.py) share `start_memory` and `measure_once`. The broker can serialize up to 512 requests in one private session. It registers a user principal named `app.<digest>` for the host delegation. A changed digest gets a distinct principal even if the display ID stays the same. This pilot representation does not authenticate an application. Each task `app.N` receives a separate grant `app.allow.N`. The broker submits, claims and checks the memory step before sampling. It returns the selected view only after finishing and matching the DONE receipt, step index, service and result. A failed admission or uncertain execution blocks further dispatch on that session.

[控制台](../../distribution/standalone/guest.py)与[代理](../../distribution/unified/app_broker.py)共用 `start_memory` 和 `measure_once`。代理可在一个私有会话中串行处理最多 512 次请求。它以 `app.<摘要>` 命名的用户主体表示宿主委托。即使显示标识相同，更换摘要也会产生不同主体。该实验表示法无法认证应用身份。每个任务 `app.N` 单独获得 `app.allow.N` 授权。代理先提交、领取并检查内存步骤，再采样。完成后，只有 DONE 回执、步骤序号、服务与结果均匹配，才返回所选视图。准入失败或执行结果未决时，该会话停止后续派发。

The [runtime](../../distribution/unified/app_runtime.py) creates a new temporary directory, domain and Core session for each invocation. The worker receives the manifest on stdin. It sets per-process limits on CPU time, address space, descriptors, file size and core dumps. The parent waits up to 45 seconds for exit and checks one canonical response of at most 256 bytes. Task `app.1` is local to this invocation. Comparing this string across boots cannot establish continuity or deduplication. The worker shares the caller’s UID and can reopen accessible resources. Running untrusted code would require a separate privilege boundary, authenticated identity and reviewed IPC.

[运行时](../../distribution/unified/app_runtime.py)每次调用都创建独立的临时目录、域和 Core 会话。工作进程从标准输入接收声明，并限制单进程 CPU 时间、地址空间、文件描述符、文件大小及崩溃转储。父进程最多等待 45 秒退出，核对唯一一条不超过 256 字节的规范响应。任务号 `app.1` 仅在本次调用内有效，跨启动比较该字符串无法证明连续性或去重。工作进程共享调用者的用户身份，仍可重新打开该身份有权访问的资源。运行不可信代码须另行设计权限边界、身份认证并审核进程间通信。

## Installation, upgrade and rollback / 安装、升级与回退

The [Linux CLI](../../distribution/unified/app_tool.py) uses a [registry](../../distribution/unified/app_registry.py) with a private 0700 directory and a single 0600 `app.json`. Installation checks the bytes, syncs an anonymous file, links without replacement and syncs the directory. The CLI keeps the exclusive directory lock while running the revalidated entry. Removal rechecks the pin and removes only that entry. A busy lock denies the operation. A failed sync can leave the change visible. Stop, preserve evidence and inspect the actual entry against the retained pins before any further decision.

[Linux 命令行](../../distribution/unified/app_tool.py)使用[注册表](../../distribution/unified/app_registry.py)管理一个权限为 0700 的私有目录中的单个 0600 文件 `app.json`。安装时核对原文，同步匿名文件，以不覆盖方式建立链接，再同步目录。命令行运行已复核条目期间独占目录锁。移除前复核摘要，仅删除该条目。锁忙即拒绝操作。同步失败时改动可能已经可见，须停止并保存证据，按留存摘要核对实际条目后再作决定。

For a planned change, retain the old reviewed bytes and digest, review the candidate separately and stop current use. Remove the verified old entry, then install the candidate with its own pin. The two operations leave an interval with no installed app. To roll back, verify and remove any installed candidate, then reinstall the retained version with its approved pin. Unknown contents or uncertain writes require diagnosis. There is no automatic upgrade, fallback, migration of grants or atomic switch across versions.

计划变更时，留存旧版获批原文和摘要，独立审核候选版并停止当前使用。核验并移除旧条目，再按候选版自己的摘要安装。两次操作之间存在无应用可用的空档。回退时，若候选版已安装，先核验并移除，再按获批摘要重装留存版本。内容不明或写入未决时须先诊断。不支持自动升级、自动回退、授权迁移或跨版本原子切换。

## Full boot and evidence limits / Full 启动与证据边界

The [launcher](../../distribution/standalone/core_vm.py) checks separate image and application pins. The QEMU marker selects an offline lab mode. [PID 1](../../distribution/standalone/init.sh) copies the two bounded firmware inputs to private tmpfs and covers the firmware interface before dropping privileges. Both inputs arrive from the same trusted host. The [guest](../../distribution/unified/core_guest.py) installs, reloads and invokes the declaration as UID 1101, then attempts removal even on worker failure. It withholds success if removal fails. The host checks serial output, shutdown and read-only USB counters. An incomplete evidence file requires inspection without automatic retry. Rebuild Full with matching boot scripts, worker and registry. No existing user volume needs migration.

[启动器](../../distribution/standalone/core_vm.py)分别核对镜像摘要和应用摘要。QEMU 标记用于选择离线实验模式。[初始进程](../../distribution/standalone/init.sh)将两份限长固件输入复制到私有 tmpfs，遮蔽固件接口后降权。两份输入都来自同一可信宿主。[来宾](../../distribution/unified/core_guest.py)以 UID 1101 安装、重读并调用声明，工作进程失败时也尝试卸载。卸载失败则不报告成功。宿主核对串口输出、关机及只读 USB 计数。证据文件不完整时须核查，禁止自动重试。使用配套启动脚本、工作进程和注册表重建 Full，既有用户卷无需迁移。

Record CLI tests, real Core execution, each QEMU image and workload, failure injection and endurance results separately in [evidence](../../PROGRESS.md). A temporary registry does not establish recovery after power loss. This decision leaves persistent guest installation, desktop integration of external packages, publisher signatures, third-party isolation, Edge and Micro execution, physical devices and formal compatibility acceptance unverified. Keep [architecture review](../../management/QA.md) separate from test and merge decisions.

在[实测记录](../../PROGRESS.md)中分列命令行测试、真实 Core 执行、各 QEMU 镜像及负载、故障注入和长测结果。临时注册表无法证明断电恢复能力。本决策未验证来宾持久安装、外部包桌面接入、发布者签名、第三方隔离、Edge 和 Micro 执行、实机或正式兼容性验收。[架构评审](../../management/QA.md)与测试、合并决策分别记录。

## Lifetime / 生命周期

The guest and the operator CLI hold an exclusive registry lease through execution. Only the trusted interpreter inherits the lease descriptor. A failed or timed-out worker is observed before reaping so cleanup cannot target a recycled process group. A hard interruption of the supervisor can leave an uncertain task or temporary directory. Inspect before any new run.

来宾和操作命令在执行期间独占注册表，只有可信解释器继承锁描述符。失败或超时后先观察退出状态，再清理进程组、回收子进程，避免误用已回收的组号。监督进程意外终止可能留下未决任务或临时目录，须先检查再决定是否重开。
