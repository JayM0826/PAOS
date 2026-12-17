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
- **组件生命周期设计** — 欢迎评审仅限设计的 [WP-013 提案 PR #14](https://github.com/JayM0826/PAOS/pull/14)，当前头部 `edb170b`。自审后的双语候选明确 ADR-025 时效校验与时钟故障的边界、受理前受阻后的 ID 重用、重启墓碑、使用新授权重新启用、分页计划详情、确定性影响/审计编码和配额耗尽时 fail closed。具体配额仍须测量并由负责人批准；目前没有批准运行时策略。
- **语言评估** — 欢迎评审 [PR #121 中的 WP-003 方案与 SQLite 对照口径](https://github.com/JayM0826/PAOS/pull/121)，或 [PR #101 的 B01 授权绑定提案](https://github.com/JayM0826/PAOS/pull/101)，并在[评审任务](https://github.com/JayM0826/PAOS/issues/89)参与讨论。B01–B10 仍为 `not_run`；目前没有基准测试获批或运行。
- **存储与恢复** — 欢迎评审 ext4-reserve-v2 [PR #124](https://github.com/JayM0826/PAOS/pull/124)，重点检查提交后的写入意图清理和提交结果不确定时的恢复边界。依赖的本地生命周期日志 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 与挂载档位配对测量 [PR #128](https://github.com/JayM0826/PAOS/pull/128) 已同步到 #124 头部 `b334ad8`，新基线 Rust/ext4 及相应 QEMU 检查已通过。三者仍开放、尚未合并。评审 #124/#125 时，可检查文件系统/设备绑定、锁覆盖、离线迁移、崩溃顺序及仍缺少的证据。评审 #128 时，欢迎核验配对追踪工件并报告环境、命令和发现。仅限设计的 [PR #126](https://github.com/JayM0826/PAOS/pull/126) 仍需审查 provider ledger 作用范围、caller key 可见性、撤权顺序、可信时间/fencing、配额、保留策略和恢复；它没有授权 outbox 运行时代码。64 KiB 预留和 1 MiB 余量仍是候选值：一次性追踪未覆盖部分元数据/日志活动，不能证明 ext4 总峰值、生产容量、实物断电行为或 CTS-049 完成。初始化与迁移前必须停止所有写入者，并保持数据库离线。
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
## G1 存储进展（2026-12-17）

获批的 Linux ext4-reserve-v2 切片仍在 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 开放、尚未合并，最新头部为 `b334ad8`。自审发现提交结果不确定时的缺口后，受保护应用事务期间会一直保留 `storage.write_intent=active`；只有 SQLite 报告业务事务成功，才通过独立的 FULL 同步自动提交更新清除意图。应用提交失败或结果不确定时，其他进程仍会被 active 意图挡住；若进程在两次成功提交之间退出，则须显式恢复。v1 升级仍须先停止旧写入者。Rust/规范/原型/ext4 [PR CI #50020298040](https://github.com/JayM0826/PAOS/actions/runs/50020298040) 与双架构 QEMU [#50020298055](https://github.com/JayM0826/PAOS/actions/runs/50020298055) 均通过，覆盖 1、2、4 KiB ext4 夹具。

配对测量 [PR #128](https://github.com/JayM0826/PAOS/pull/128) 仍开放，头部 `c22b72b`，已同步到 #124 头部 `b334ad8`。当前 PR Rust/规范/原型及配对 ext4 矩阵已通过 [#50024763805](https://github.com/JayM0826/PAOS/actions/runs/50024763805)；推送 Rust/规范/原型 [#50024754792](https://github.com/JayM0826/PAOS/actions/runs/50024754792) 与双架构 QEMU [#50024754606](https://github.com/JayM0826/PAOS/actions/runs/50024754606) 也通过。六份汇总报告 63 个阶段标记、54 个区间且无追踪丢失。每个块大小配对均在同一 runner/内核运行，实际挂载参数为 `rw,relatime` 和 `rw,noatime`；恢复和降级标记区间均为特定夹具中的追踪观测。由于追踪未覆盖部分 ext4 元数据/日志活动，64 KiB 预留和 1 MiB 余量仍是候选值，不能视为通用上界或生产容量。实物断电、控制器缓存行为、CTS-049 和全部 89 项规范系统 CTS 仍未获得资格验证或仍为 `not_run`。运行 `storage-init` 前必须停止所有写入者，并让数据库保持离线。

## 生命周期日志最新进展（2026-12-16）

依赖的本地生命周期日志 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 仍开放，头部 `f79bbad`（代码/测试头部 `520a933`），已同步到 #124 的 `b334ad8`。运行/调用状态转换与对应事件在同一 SQLite 事务内提交；活动读取和快照会核验事件身份、日志连续性、UTC 时间戳、关联 ID 及 2048 字节载荷上限。当前 PR Rust/规范/原型检查 [#50024714989](https://github.com/JayM0826/PAOS/actions/runs/50024714989) 和 QEMU [#50024715191](https://github.com/JayM0826/PAOS/actions/runs/50024715191) 已通过；推送 Rust/规范/原型 [#50024700390](https://github.com/JayM0826/PAOS/actions/runs/50024700390) 及 QEMU [#50024700369](https://github.com/JayM0826/PAOS/actions/runs/50024700369) 也已通过。pilot-2 升级至 pilot-3 仍要求停止所有旧写入者，并保持数据库离线直至迁移结束。该日志没有保留策略、订阅 API、outbox worker 或外部副作用；89 项规范系统 CTS 仍全部为 `not_run`。

## 未知结果 outbox 设计最新进展（2026-12-15）

仅设计的 [ADR-026 / PR #126](https://github.com/JayM0826/PAOS/pull/126) 当前开放，头部为 `99587da`。双语状态、安全和存储门槛已通过 PR CI [#49482565357](https://github.com/JayM0826/PAOS/actions/runs/49482565357) 与推送 CI [#49482558901](https://github.com/JayM0826/PAOS/actions/runs/49482558901)。尚未批准任何 outbox 运行时代码；provider 行为、权限/撤权、可信时间、保留/容量、离线迁移及恢复证据仍待评审。89 项规范 CTS 仍全部为 `not_run`。
