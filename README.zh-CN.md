# PAOS | Personal Agent Operating System（个人智能体操作系统）

**Developer Starter Kit v0.2.0-docsync · 架构 v0.3 · Pre-alpha，仅本地模拟**

[English](README.md) · [中文架构](spec/zh/PAOS-Architecture-v0.3-zh.md) · [English Architecture](spec/en/PAOS-Architecture-v0.3-en.md) · [双语索引](BILINGUAL-INDEX.md) · [路线图](ROADMAP.md) · [证据](PROGRESS.md) · [Codex 开发](docs/CODEX-START.md)

**让个人智能体增强人的能力，让人始终掌握决定权。** 智能体正从回答走向行动；它们越能触及文件、账户、设备与日常生活，访问边界就越要清晰。PAOS 正在公开建设覆盖 Full、Edge、Micro 设备的共同操作基础：行动前明确授权，行动后留下持久证据，权限结束时能够撤销。信任要靠一道道经得起测试的边界来赢得。若你希望强大的助手服务于人，同时让数据、设备与选择始终由人掌握，欢迎加入：一起开发、测试、评审、翻译 PAOS。

**PAOS 要服务什么：** PAOS 正在建设为个人智能体与电脑、设备能力之间的可信控制层。执行操作之前，它应该能回答：是谁发起请求、这项操作能做什么、属于哪项任务、授权何时到期，以及用户是否已经撤权。我们的目标是让助手有用，同时不把所有权限一股脑交给它；PAOS 不是温度计或天气服务。

**现在已经能做什么：** Rust/SQLite 原型和 Linux 后台支持一项经过明确授权的本地模拟能力。固定返回的虚构读数 25.3°C 是测试数据，不是实物传感器测量值。它用来核对授权流程：签发授权、调用能力、保存回执、重试时不重复扣额，以及撤权后拒绝操作。目前这条调用路径还没有接入 LLM 或真实传感器。

PAOS v0.3 描绘的是覆盖 Full、Edge、Micro 的跨内核分布式平台。当前开发预览由可信本地操作者账户运行，Linux 原型只有一个返回虚构温度的能力。后台核验内核报告的 UID；默认配置下，同 UID 进程共享一个本地主体和文件访问边界。[PR #115](https://github.com/JayM0826/PAOS/pull/115) 已为本地模拟能力实现显式启用的双账户配置，但后台账户和 root 仍属于信任边界。生产身份管理、设备认证入网、通过 PAOS 派发硬件能力及模型连接仍在路线图中。Micro 台架已能读取仿真的 BME280 传感器，但尚未接入这条 Linux 调用流程。x86_64 和 ARM64 实验镜像已在 QEMU 中启动原型并恢复磁盘状态。[独立启动实验](distribution/README.md)

## 为什么从温度读数开始？

Linux 原型固定返回 25.3°C。它是安全、可重复的模拟能力，用来检验 PAOS 的核心职责：核对谁能为哪项任务调用哪种能力，持久记录回执，重试时不重复扣配额，撤权后拒绝访问。另一套 Micro BME280 台架则在 ESP-IDF/FreeRTOS 和 Zephyr 上检查传感器读取及 C 温度换算；目前有仿真器结果，仍在 [issue #26](https://github.com/JayM0826/PAOS/issues/26) 招募实物开发板报告。WP-020 数值换算候选现于 [PR #122](https://github.com/JayM0826/PAOS/pull/122) 开放评审，并在 [issue #105](https://github.com/JayM0826/PAOS/issues/105) 讨论；它尚未成为冻结的跨语言契约，也没有实体板结果。这套台架目前还没有接入 Linux 智能体流程。

## 当前里程碑：G1 本地信任边界

当前预 Alpha 版本运行的是已批准的首个 Linux 后台切片：通过本地 Unix 套接字核验操作系统报告的 UID；Core 每次调用都重新检查当前授权；后台只派发固定模拟能力。启动防护会拒绝权限过宽的数据库或目录，并保留被普通文件占用的套接字路径（[PR #95](https://github.com/JayM0826/PAOS/pull/95)）。本地传输失败会返回结构化错误，并提示使用相同调用 ID 和幂等键安全重试（[PR #97](https://github.com/JayM0826/PAOS/pull/97)）；权限、参数和资源错误会保留对应的 PAOS 规范错误码及可重试属性（[PR #99](https://github.com/JayM0826/PAOS/pull/99)）。相同 UID 下的进程在默认配置中仍共享一个本地主体。可选的 Linux 模拟分账户已通过 [PR #115](https://github.com/JayM0826/PAOS/pull/115) 实现。该配置只用于本地模拟；后台账户和 root 仍在信任边界内，单账户配置仍为默认。这只是 G1 的一个步骤，不是完整操作系统。89 项系统验收和 10 项语言评估仍全部为 `not_run`；进度详见[路线图](ROADMAP.md)和[开发证据](PROGRESS.md)。

## 一起把 PAOS 做出来

我们在找愿意一起打地基的小伙伴。一份可复现的测试报告、对一条权限规则的认真审查、一次消除歧义的翻译，都可以成为你的第一份贡献。

- **Rust 与 SQLite** — 从 [Linux/WSL 入门复测任务](https://github.com/JayM0826/PAOS/issues/6) 开始，也可审查依赖锁定，或验证重放、配额与撤权。
- **Linux 分账户隔离** — 欢迎复测[默认关闭的后台/客户端配置](https://github.com/JayM0826/PAOS/pull/115)并审查一次性跨账户检查；单账户仍是默认方式。
- **协议与安全评审** — 对照英文架构梳理逐方法契约。WP-002 的首轮方法评审已合入：capability.invoke（[PR #112](https://github.com/JayM0826/PAOS/pull/112)）、grant.issue（[PR #113](https://github.com/JayM0826/PAOS/pull/113)）和 grant.revoke（[PR #114](https://github.com/JayM0826/PAOS/pull/114)）。当前开放评审的[按原因划分重试语义提案 PR #120](https://github.com/JayM0826/PAOS/pull/120)补充了超时与未知结果处理；它不会冻结 wire 契约，也不修改运行时代码。欢迎到[评审任务](https://github.com/JayM0826/PAOS/issues/2)分享决策和证据。
- **组件生命周期设计** — 欢迎评审仅限设计的 [WP-013 提案 PR #14](https://github.com/JayM0826/PAOS/pull/14)。目前有两项待决定：时钟故障时，限定范围内的 `component.status` 是否仍可用；受理前 `REMOVAL_BLOCKED` 后，操作 ID 能否复用，还是须用持久墓碑标记已用。本草案没有批准任何运行时策略。
- **语言评估** — 欢迎评审 [PR #121 中的 WP-003 方案与 SQLite 对照口径](https://github.com/JayM0826/PAOS/pull/121)，或 [PR #101 的 B01 授权绑定提案](https://github.com/JayM0826/PAOS/pull/101)，并在[评审任务](https://github.com/JayM0826/PAOS/issues/89)参与讨论。B01–B10 仍为 `not_run`；目前没有基准测试获批或运行。
- **存储与恢复** — 欢迎评审 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 的可选 ext4 容量预留与恢复实现、依赖它的本地生命周期日志 [PR #125](https://github.com/JayM0826/PAOS/pull/125)，或仅讨论未知结果恢复设计的 [PR #126](https://github.com/JayM0826/PAOS/pull/126)。这些实现 PR 仍开放；#125 基于 #124，#126 未授权 outbox 运行时代码。评审 #126 时，可重点看：固定 provider ledger 应作为可选本地运行时交付还是仅用于测试、caller key 作用域及可见性、撤权线性化、可信时间与 lease/fencing 边界、历史/配额与拒绝审计上限，以及有界恢复和迁移证据。评审 #124/#125 时，可检查文件系统/设备绑定、锁覆盖范围、离线迁移、崩溃顺序及仍未证明的部分。最新测量已拆分 ext4 稳定边界上的预留释放、降级标记和审计/WAL 提交；仍需独立伙伴评估不同 ext4 配置下的峰值分配边界，当前预留/余量并未证明为通用上界。此前的[三档 ext4 追踪](https://github.com/JayM0826/PAOS/actions/runs/49606262826)每档记录 63 个阶段标记和 54 个区间；后续 [PR #128](https://github.com/JayM0826/PAOS/pull/128) 将矩阵扩展为六项：1、2、4 KiB 文件系统块，分别使用 runner 默认参数和显式 `noatime` 挂载。六项 ext4 任务及两种 Rust 架构检查均已通过 [PR CI #49646183788](https://github.com/JayM0826/PAOS/actions/runs/49646183788) 和[推送 CI #49646091578](https://github.com/JayM0826/PAOS/actions/runs/49646091578)；日志核实默认实际挂载参数为 `rw,relatime`，显式选项为 `rw,noatime`。65,536 字节预留在 1、2、4 KiB 块下分别观测为 64、32、16 个已分配块；成功恢复窗口约 24–28 KiB gross 分配。这些标记窗口观测未覆盖部分元数据/日志活动，不能证明文件系统总峰值、通用挂载建议或生产容量。最新 ENOSPC 与 CI 证据见下方 G1 更新。
- **嵌入式系统** — 欢迎评审 [PR #122 的 C Micro binary64 换算候选](https://github.com/JayM0826/PAOS/pull/122)：重点看 binary64 与十进制语义的差异、调用方 `FE_TONEAREST` 前提及目标平台假设。也欢迎评审[首台设备的安全与恢复设计 PR #25](https://github.com/JayM0826/PAOS/pull/25)，重点检查中断样本的终态处理、百分之一摄氏度线上编码、可信时间丢失和 flash 提交顺序；或提交[第一份实体传感器台架报告](https://github.com/JayM0826/PAOS/issues/26)。仿真向量不能代替实体板报告。
- **文档与本地化** — 按需求 ID 对照中英文，指出会改变实际行为的译文或术语歧义。

选一项你感兴趣的任务，在 [GitHub Issues](https://github.com/JayM0826/PAOS/issues) 简单介绍自己和想做的事。已有工作包或 REQ 编号也可以一并附上。[置顶双语招募帖](https://github.com/JayM0826/PAOS/issues/1) · [贡献指南](CONTRIBUTING.md)

## 原则

- 一份规范、Full/Edge/Micro 三规格、多内核与多硬件厂商。
- Profile、Role、Domain、Capability 正交；用户及家庭掌握数据和授权。
- 最小可信核心；可选组件支持安装和卸载；智能可替换；在线模型配合本地与分布式执行。
- 明确授权、内核强制隔离；不可信 Agent 无权自行授予权限。开放标准、实现、SDK、测试与社区治理。
- 性价比及可测事务成果优先，不追求游戏和峰值 AI TOPS。

## 目录地图

| 路径 | 用途 |
|---|---|
| `spec/en/`, `spec/zh/` | 完整 v0.3 中英文架构和指南 |
| `spec/contract.json`, `spec/schemas/`, `spec/examples/` | 唯一机器契约和虚构样例 |
| `spec/language-matrix.json`, `spec/language-evaluation.json` | 48 个模块、10 项待执行对照实验、ADR-022 |
| `spec/tests/acceptance.json` | 89 项系统 CTS 计划，全部 `not_run` |
| `spec/adr/`, `docs/` | 实施决策、原型边界、追踪、Codex 及发布指南 |
| `crates/paos-types/`, `crates/paos-policy/` | Rust 原型类型、状态转换及确定性限域授权 |
| `crates/paos-core/`, `crates/paos-cli/` | SQLite 模拟能力、任务/执行/调用、审计、重放及撤权 CLI |
| `pilot/` | 共享 SQL、虚构初始化数据、21 条策略向量 |
| `tools/` | 独立 Python oracle、SQL 冒烟、源码布局校验 |
| `adapters/`, `distribution/` | [离线助手实验](adapters/README.md)和[独立启动实验](distribution/README.md) |
| `applications/task-center/` | [离线任务中心](applications/task-center/README.md)，用于查看已保存的运行、回执和审计 |
| `platform/`, `profiles/`, `sdk/`, `components/`, `cts/` | 平台、设备配置、SDK、组件和验收 |
| `.github/` | 只读 CI、贡献模板草案 |
| `localization/` | 机器文件的双语阅读说明和 89 条 CTS 对照，不改变机器数据 |

## 快速开始

建议 Linux/WSL2、通过 rustup 使用 `rust-toolchain.toml` 的版本、C 编译器和链接器（bundled SQLite）、Python 3.11+（需 jsonschema）、Git。仅提供源码；macOS 可尝试本地模拟但尚未验证。不要部署到手机或向其他用户暴露 CLI。

静态校验及独立执行检查（不需要 Rust）：

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r spec/requirements.txt
python spec/validate.py
python tools/verify_pilot.py
python tools/verify_layout.py
python tools/verify_bilingual.py
```

具备 Rust 和依赖访问时：

```sh
cargo fmt --all -- --check
cargo test --workspace --locked
cargo build --workspace --locked
cargo clippy --workspace --all-targets --locked -- -D warnings
```

仓库已提交 `Cargo.lock`。提交 Rust 变更前运行 `cargo fmt --all`。已验证的平台和结果见[研发证据](PROGRESS.md)。

### 本地模拟生命周期

编译成功后，在私有空目录内执行。每条命令为独立进程，以检验持久化；无需模型或真实传感器。

```sh
mkdir -p .paos
chmod 700 .paos
umask 077
./target/debug/paos .paos/demo.db init
./target/debug/paos .paos/demo.db discover
./target/debug/paos .paos/demo.db grant grant:demo 300 1
./target/debug/paos .paos/demo.db invoke grant:demo req:one
./target/debug/paos .paos/demo.db invoke grant:demo req:one
./target/debug/paos .paos/demo.db status
./target/debug/paos .paos/demo.db revoke grant:demo
./target/debug/paos .paos/demo.db invoke grant:demo req:one
```

即使尚未签发授权，也能通过 `discover` 查到启用的模拟传感器及其版本。调用前仍须显式签发授权。

原型预期输出如下。首次返回 `simulated: true`、25.3 度、`replayed: false`；重复返回相同回执且 `replayed: true`，成功调用数仍为 1；撤权后重放和新调用返回 `REVOKED`。每次使用新数据库，ID 和已撤销授权不可复用；不要使用其他应用的数据库。

如果模拟调用的标准输出写入失败，CLI 会在标准错误可用时返回 `UNAVAILABLE`。调用可能已提交。原授权仍有效时，使用同一请求 ID 可取回已保存的回执。

如果只想核对已知执行是否提交，可运行 `./target/debug/paos .paos/demo.db run-status run:req:one`。本机操作者可查看执行和调用状态。查询不会返回回执、扣除配额或写入审计记录。

演示结束后，可以读出已提交的本地审计记录：

```sh
./target/debug/paos .paos/demo.db audit 0 3
```

翻页时将最后一条记录的 `seq` 作为游标。每页支持 1–100 条，记录按序号升序返回。

如需在全新数据库上复现两页审计记录，可使用独立临时库：

```sh
demo=$(mktemp -d)
chmod 700 "$demo"
umask 077
db="$demo/pilot.db"
./target/debug/paos "$db" init
./target/debug/paos "$db" discover
./target/debug/paos "$db" grant grant:onboarding 300 1
./target/debug/paos "$db" invoke grant:onboarding req:onboarding
./target/debug/paos "$db" audit 0 2
./target/debug/paos "$db" audit 2 2
```

在此全新数据库中，第一页结束于序号 2，第二页从序号 3 开始。其他情况下，请将上一页最后一条记录输出的 `seq` 传给下一页。

如需将演示域的完整审计记录导出为 JSON，可运行 `./target/debug/paos .paos/demo.db audit-export > .paos/audit-export.json`。命令可读取活动数据库，或版本标记及 SQLite 完整性检查均通过的 pilot 快照；它从单个只读 SQLite 视图逐条输出，并在导出中标明来源，不修改数据库。此本地导出仅包含原型的事件元数据和结果，不是完整的 v0.3 审计 API，也不提供防篡改摘要链。如果命令以失败状态退出，请丢弃重定向生成的文件，因为它可能只包含部分输出。

### Linux 本地后台

WP-011 实验将模拟温度能力放到独立 Linux 进程里运行。用本机操作者 CLI 管理授权，用后台客户端经专用套接字调用能力。main 分支原型核验连接进程的内核报告 UID；同一 UID 的程序被视为同一本地主体，并未彼此隔离。可选的双账户模拟配置已按 [ADR-024](spec/adr/ADR-024-separate-linux-accounts.md) 实现，见 [PR #115](https://github.com/JayM0826/PAOS/pull/115)；单账户调用仍是默认方式。[Linux 演示](docs/WP-011-LINUX-MOCK.md)

## 使用 AI 开发

在仓库根目录打开 Codex，阅读 `AGENTS.md` 和 `docs/CODEX-START.md`，从 G0/G1 开始，不要一次生成整个 OS。修改授权或持久化前阅读 `docs/PILOT-001.md` 和 `docs/TRACEABILITY.md`。PR 必须区分实测、部分覆盖及开放风险。

## 状态和许可证

v0.3 是设计草案；134 个语义 API 不等于完整 RPC IDL。89 项完整 CTS 全为 `not_run`。Rust 原型、独立 Python/SQL 检查和剩余事项见[研发证据](PROGRESS.md)。

PAOS 原创源码、架构及样例采用 [Apache License 2.0](LICENSE)。详见[发布决策](spec/adr/ADR-020-publication-license.md)及[第三方声明](NOTICE)。

## v0.3 语言战略

Rust/SQL 可信 Core、C Micro、Python 第一 Harness/Skills、TypeScript 第二 Harness/普通 UI；其他语言满足契约即可。见第 31–35 章、ADR-022。Starter Kit v0.2 为文档同步版，Rust workspace 仍为原 v0.1 pilot，未实现新 SDK 或运行时。
## G1 存储进展（2026-12-15）

获批的 Linux ext4 预留与恢复切片仍在 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 开放，运行时代码/测试头部为 [617c19f](https://github.com/JayM0826/PAOS/commit/617c19f)，双语证据/文档头部为 [d76669b](https://github.com/JayM0826/PAOS/commit/d76669bc391c1fa81c2244013b9ff620db106ce6)。代码/测试 CI [#49630887810](https://github.com/JayM0826/PAOS/actions/runs/49630887810) 已通过；当前文档头部 Rust/规范/原型 CI [#49632543980](https://github.com/JayM0826/PAOS/actions/runs/49632543980) 和双架构 QEMU [#49632544225](https://github.com/JayM0826/PAOS/actions/runs/49632544225) 也已通过。SQLITE_FULL 后会先确认事务回滚再释放预留；无法确认回滚时 fail-closed；存储锁重试最多等待一秒。

后续 [PR #128](https://github.com/JayM0826/PAOS/pull/128) 将一次性 ext4 矩阵扩展到六项：1、2、4 KiB 块大小分别使用 runner 默认参数和显式 `noatime` 挂载。六项 ext4 任务均通过；日志记录默认实际参数 `rw,relatime` 和 `rw,noatime` ([PR CI #49646183788](https://github.com/JayM0826/PAOS/actions/runs/49646183788)，[推送 CI #49646091578](https://github.com/JayM0826/PAOS/actions/runs/49646091578))。此前三档追踪 [#49606262826](https://github.com/JayM0826/PAOS/actions/runs/49606262826) 每档记录 63 个阶段标记、54 个区间且无追踪缓冲区丢失。65,536 字节预留在 1、2、4 KiB 文件系统块下分别使用 64、32、16 个块；成功恢复窗口累计观测约 24–28 KiB gross 分配。这些标记夹具观测未覆盖部分元数据和日志活动，不代表文件系统总峰值、通用挂载建议或生产容量。64 KiB 预留和 1 MiB 余量仍是候选值；相关配置下的峰值、实物断电、CTS-049 尚未获资格验证，89 项规范系统 CTS 仍全部为 not_run。执行 storage-init 前必须停止全部写入者并让数据库保持离线。

## 生命周期日志最新进展（2026-12-15）

依赖的 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 仍开放，当前双语进度头部为 [6a26a31](https://github.com/JayM0826/PAOS/commit/6a26a315e79d67d68cf8f48e57c4dc97917e6b16)，其中代码/测试头部为 [70f4568](https://github.com/JayM0826/PAOS/commit/70f456897da7993c270831e15acd0336e26976cd0)，并基于当前 ext4 头部 d76669b。独立命名的身份触发器可在重开既有 pilot-3 数据库时安装；回归会重建旧触发器，再正常重开并拒绝改写空事件流标识。代码/测试头部 PR/推送 Rust/规范/原型与双架构 QEMU 检查均通过；进度文档头部的 PR Rust/规范/原型 CI [#49655351378](https://github.com/JayM0826/PAOS/actions/runs/49655351378)、推送 CI [#49655340653](https://github.com/JayM0826/PAOS/actions/runs/49655340653) 与双架构 QEMU [#49655351554](https://github.com/JayM0826/PAOS/actions/runs/49655351554) 也已通过。活动事件读取和快照检查会核验事件 ID、日志连续性、事件类型、UTC 时间戳、关联 ID，并将对象载荷限制为 2048 个 UTF-8 字节。pilot-2 升级至 pilot-3 仍要求停止所有旧写入者，并保持数据库离线直至迁移完成。该日志仅供本地使用：没有保留策略、订阅 API、outbox worker 或外部副作用。89 项规范系统 CTS 仍全部为 not_run。

## 未知结果 outbox 设计最新进展（2026-12-15）

仅设计的 [ADR-026 / PR #126](https://github.com/JayM0826/PAOS/pull/126) 当前开放，头部为 `99587da`。双语状态、安全和存储门槛已通过 PR CI [#49482565357](https://github.com/JayM0826/PAOS/actions/runs/49482565357) 与推送 CI [#49482558901](https://github.com/JayM0826/PAOS/actions/runs/49482558901)。尚未批准任何 outbox 运行时代码；provider 行为、权限/撤权、可信时间、保留/容量、离线迁移及恢复证据仍待评审。89 项规范 CTS 仍全部为 `not_run`。
