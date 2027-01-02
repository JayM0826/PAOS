# PAOS development evidence and remaining work

## [456](management/PLAN-456.md) · [#521](https://github.com/JayM0826/PAOS/issues/521)

Linux 76 passed. Windows 4 targeted checks and 42 frames passed. External SDK build with prepared Wasm sysroot and linker. / Linux 76 项、Windows 专项 4 项与启动 42 帧通过。用已备 Wasm 工具链完成仓库外编译。

## [455](management/PLAN-455.md) · [#519](https://github.com/JayM0826/PAOS/issues/519)

Linux 72 passed. Windows 4 targeted checks passed after path fix. 117 packages, shared kernel, no physical tests. / Linux 72 项通过。路径修复后 Windows 专项 4 项通过。117 包隔离环境共享内核，未验实机。

## [454](management/PLAN-454.md) · [#517](https://github.com/JayM0826/PAOS/issues/517)

Linux 68 passed. Windows archive tests 5 passed and launcher 42 frames. Fresh HOME covers creation only, no new Wasm compilation of the generated project. / Linux 68 项、Windows 归档 5 项与启动 42 帧通过。空用户目录验到创建项目，本轮未编译新生成项目。

## [453](management/PLAN-453.md) · [#515](https://github.com/JayM0826/PAOS/issues/515)

Linux preview 63 passed. SDK 54 per platform, Windows skipped 4, Linux skipped 1. Windows launcher 42 frames, Linux RAM boot and external Wasm build passed. / Linux 预览测试 63 项通过。SDK 每端 54 项，Windows 跳过 4 项，Linux 跳过 1 项。Windows 启动器 42 帧、Linux 内存启动与独立 Wasm 构建通过。

## [452](management/PLAN-452.md) · [#513](https://github.com/JayM0826/PAOS/issues/513)

Linux preview 62 passed. SDK 41 per platform, Windows skipped 3, Linux skipped 1. English and Chinese QEMU passed. Windows Tk 40 frames. Independent review checked 518 combinations. / Linux 预览测试 62 项通过。SDK 每平台 41 项，Windows 跳过 3 项，Linux 跳过 1 项。双语仿真通过，Windows Tk 检查 40 帧。独立审核验证 518 种组合。

## [451](management/PLAN-451.md) · [#511](https://github.com/JayM0826/PAOS/issues/511)

Implementation 68457ba on 4ede688. Linux preview 61/61, guest two-step read and revocation, persistent two-boot and console mission passed. Windows viewer 18 frames. No external inference. / Linux 预览测试 61 项、原生双步骤读取与撤权、持久卷双启动和控制台回归通过，Windows 查看器验证 18 帧。无线上推理。

## [441–450](management/PLAN-441-450.md) · [#509](https://github.com/JayM0826/PAOS/issues/509)

Implementation 6762186 on 23482db. Native RAM, serial-free RAM, two private disk boots, Windows viewer and developer console verified on image 0a5fcfd4. Preview 59/59, PC 169/169. SDK 40 cases on each platform with one Linux GUI skip and three Windows Linux-only skips. Console sampled 101 times over 300.314 seconds plus one after reboot. No physical hardware or public release. / 原生内存、无串口内存、私有卷双启动、Windows 查看器和开发控制台在同镜像通过。预览 59 项、PC 169 项通过。SDK 双平台各 40 项，Linux 跳过一项图形测试，Windows 跳过三项 Linux 专用测试。控制台采样 101 次，重启后另 1 次。未验收实机或公开发行。

## [431–440](management/PLAN-431-440.md) · [#507](https://github.com/JayM0826/PAOS/issues/507)

Implementation a271160 on edfc800. Windows SDK 29, Linux preview 48, inference 186 passed. Two boots and 101 scheduled samples over 300.181 s, one more after reboot. See plan for the live result, scope and eight gates. No retry. / Windows SDK 29 项、Linux 预览 48 项、推理 186 项通过。300.181 秒内采样 101 次，重启另 1 次。线上结果和八项验收见计划，不重试。

## [421–430](management/PLAN-421-450.md) · [#505](https://github.com/JayM0826/PAOS/issues/505)

Implementation 199b8db on 1ed16a8. Full QEMU boot 207d3152. Linux 45 preview and 11 Core adapter tests passed. SDK 9 each on Windows and Linux. Joint test on the extracted package restored five tools and reports after reboot, dropped grants and event stream. A user file named network.json reported length and lines only. Two changed writes, two duplicate puts ignored. Existing inspector upgrade and rollback yielded 0 → 1 → 0. Stress rejected a damaged upgrade. / 同一 Full 镜像双启动恢复五个工具及报告，未恢复授权或事件流。同名文件仅报告长度和行数。两次有效写入，忽略两次重复。原有巡检器升级及回滚通过，拒绝损坏升级。

Gates 3–4 demonstrated with the exported SDK and offline guest. Gates 7–8 partial. No USB or PC qualification, live planning or public binary. Dot unavailable, local independent agent substituted. Cloud environment visible without a dispatch interface. See issue for exact CI and soak results. / 第 3、4 项有离线开发验证，第 7、8 项部分完成。未验收实机或模型规划，未公开二进制。Dot 由独立本地 Agent 替补，云环境可见但无派发入口。CI 和采样结果见跟踪记录。

## 2026-12-31 · [411–420](management/PLAN-411-420.md) · [#503](https://github.com/JayM0826/PAOS/issues/503)

Implementation `ab685e6` on `e72b8c2`. [Source and checks](management/PLAN-411-420.md) · [Security boundary](spec/adr/ADR-070-full-preview.md). User-visible change from 410: install and change third-party Rust logic without rebuilding Full. / 在第 410 批基础上，用户可安装和修改独立 Rust 应用，无需重建系统。

| Check / 检查 | Evidence / 证据 |
|---|---|
| Integration / 集成 | Linux real Rust Core and separate Wasmi child processes. 35 preview tests including simultaneous distinct PIDs, late revocation and a failed startup. / Linux 真实核心和独立进程，35 项含双进程重叠、在途撤权与启动异常。 |
| Interaction / 交互 | Two independent agent trials used RC1 and a separately supplied SDK guide. First results within 55 s and 43 s, modified tools within 92 s and 72 s. Scripted on prepared Linux, not human or empty-machine timing. / 两次独立 Agent 试用使用 RC1 与补充指南，预装环境脚本计时，不代表真人首次安装。 |
| Recovery / 恢复 | RC2 QEMU reboot restored both applications and histories but no grants. Inspector on FIXME changed 0 → 1 → 0 over update and rollback. Revocation blocked owner and delegated calls. / 双启动保留安装与报告，不恢复授权。升级和回滚改变待办识别，撤权后阻止所有者和受托调用。 |
| Reproduction / 复验 | RC2 registered nine IDs, checked a 16 MiB attachment, rejected a malformed upgrade and ran a watch. 101 monitor runs in 300.523 s, then one after reboot. / 九个标识含测试别名，16 MiB 附件仅校验，拒绝损坏升级，观察触发，五分钟 101 次及重启后一次。 |
| Dependencies / 依赖 | Linux QEMU, Rust, Python and OVMF. Windows launcher uses WSL. Local independent review substituted for unavailable Dot. No remote Codex Cloud run claimed. / Windows 通过 WSL；独立本地审核替代不可用的 Dot，不计 Codex Cloud 成绩。 |

Review found missing-scope shutdown and interrupted upload residue. Both fixed and retested. RC1 omitted the SDK guide and self-test. The private archive adds both, launch instructions and notices. Use #503 for final digest and CI. No public binary, online model, hardware, A4 or formal CTS claim. / 已修复目录不存在导致退出及中断上传残留。最终归档补齐指南、自测、启动说明与依赖声明。最终摘要与 CI 见 #503。未公开二进制、未实测模型与硬件，不授予 A4 或正式 CTS。

## 2026-12-30 · [401–410](management/PLAN-401-410.md) · [ADR-069](spec/adr/ADR-069-timed-observation.md) · [#500](https://github.com/JayM0826/PAOS/issues/500)

Implementation `d674832` · [Console](distribution/unified/AGENT_CLI.md) · [Guest check](distribution/standalone/memory_vm.py). At 400 an operator started each survey or armed one edit-triggered sample. The owner can now schedule a bounded observation of one watched document. Ticks record time, revision and byte count only. / 第 400 批由操作员逐次发起巡检或预置一次编辑采样。现可为观察规则设定有界定时观测，tick 仅记录时刻、版本与字节数。

| Gate / 节点 | Integration / 集成 | Interaction / 交互 | Recovery / 恢复 | Reproduction / 复验 | Dependencies / 依赖 |
|---|---|---|---|---|---|
| 405 L2 | Schedule fields committed with the domain write / 时间表字段随域写入提交 | Set, adjust, stop, list, show / 设定、调整、中止、查看 | Stopped or expired stays cleared; observations persist / 中止或过期保持清除，观测保留 | Real Rust Core domain tests, 20 passed / 真实核心域测试 20 项通过 | Rust 1.100.1, Mock runtime, test clock / Rust 1.100.1、替身运行时与测试时钟 |
| 410 | Resident worker under domain writer lock / 同一写锁下常驻 | 4 s idle, five records at first query / 静默 4 秒首次查询见 5 条 | Stopped watch restored, USB writes 0 / 重启保持中止，USB 零写入 | Full QEMU twice, 50 focused tests / 双启动及 50 项专项 | Offline, emulated x86-64 / 离线仿真 |

Preserved 04c08c6. Independent review reproduced a due tick racing stop and worker leakage on timer startup failure. Both corrected and rechecked in e391cdb. Also covered rollback, failed writes, pause and a new schedule after 16 samples. No activation, grant, task or network from observation. No A4, endurance or formal CTS claim. / 保留 04c08c6。独立审核复现到期采样抢先于停止及计时线程启动失败遗留工作线程，修复与复核见 e391cdb。覆盖回拨、写入异常、暂停与 16 次后重设。观测不激活设备、不授权、不派发任务、不联网。未评 A4，未做长测及正式 CTS。

Linux Rust 1.100.1 fmt, build, workspace tests and strict Clippy passed. Full image SHA-256 `c1c6e32d0ae0677dd3edfe1b9d1df6b8335b5e20015c2d7e91d51dc892831480`. Excluded interrupted low-space run. Retested extended attributes on ext4. See #500 for counts and main verification. / Linux 格式、构建、工作区测试与严格 Clippy 通过。低空间中断不计，扩展属性改用 ext4 复验。计数与主线验证见 #500。

## 2026-12-29 · [391–400](management/PLAN-391-400.md) · [ADR-068](spec/adr/ADR-068-event-memory.md) · [#498](https://github.com/JayM0826/PAOS/issues/498)

The paused run stopped with boot 12 pending. It remains separate. A clean sequence on the same build completed 21 boots and a reconnect. The host checker initially rejected a final discovery before shutdown. Fix `5cf1121` counts the two trailing discoveries separately from 16 expirations. Original logs passed with two completed tasks and exactly one intervening error. The 30,801 ms interval measures completion spacing. / 暂停时第 12 次启动未决，原卷独立保留。同构建新卷完成 21 次启动和重连。宿主检查器原先误拒停止前的发现记录，修正后将两次末尾发现与 16 次过期分列。原日志复验确认两次任务完成之间有一次错误。30,801 毫秒为两次完成的间隔。

The first extracted-package run stopped at a blank PC frame. Host fix `d5d286e` handles the capture API exception for that transient frame only. The deadline and pixel comparison are unchanged. See #498 for the fresh package run. / 首次解压复验因 PC 空白帧中断。宿主修复只处理这一瞬态截图异常，时限与像素比对不变。新包复验见 #498。

Implementation `420fbe8` · [Console](distribution/unified/AGENT_CLI.md) · [Guest check](distribution/standalone/memory_vm.py). At 390 an operator submitted the survey. A saved preference can now stage a preview on a matching file edit. / 390 由操作员提交巡检，本轮允许已保存的偏好在匹配编辑时生成预览。

| Gate / 节点 | Integration / 集成 | Interaction / 交互 | Recovery / 恢复 | Reproduction / 复验 | Dependencies / 依赖 |
|---|---|---|---|---|---|
| 395 L2 | One commit for file and preview / 文件和预览同次提交 | Set, inspect, pause, resume, forget / 设置、查询、暂停、恢复、遗忘 | Lost acknowledgement cannot replay / 丢失确认不重放 | 15 Linux domain tests / Linux 域测试 15 项 | Rust Core, test clock and private volume / Rust 核心、测试时钟与私有卷 |
| 400 Full L3 | One automatic sample, two inspections, one protection / 自动采样一次、检查两次、保护一次 | 30 + 31 console commands / 两次启动命令 | Same volume, one sample receipt after restart / 同卷重启保留一张采样回执 | Two QEMU boots, zero USB writes / 仿真双启动，USB 零写入 | UEFI, synthetic note, operator grants / 合成文档与操作员授权 |

Full USB SHA-256 `4c61f53b8277b234d13b47aca10b9a17cd7a4c14c0bcffe09c60d78f17347422`. The owner armed alpha for one memory sample on editing note. The guest measured 1270 MiB. After a five-byte inspection the document changed. The operator relayed a recheck suggestion and approved revision 3 after reboot. Fresh grants covered inspection of seven bytes and protection. Forget removed the watch while preserving receipts. Deletion is logical. The service supports eight structured watches, with no arbitrary model memory or background polling.

Full 中操作员为 alpha 启用一次编辑触发的内存采样，实测 1270 MiB。检查五字节后文档变化，操作员转交复查建议，重启后确认第 3 版，重新授权检查七字节并保护。遗忘逻辑删除偏好，保留回执。限八条结构化规则，无任意模型记忆或后台轮询。

An independent Codex model session chose recheck when inspection was permitted and stop when forbidden. Only recheck entered this guest exercise. A relayed label cannot prove model origin. Paratera was tested with isolated responses only. No A4 claim. Timed observation and measured policy adjustment are outstanding. At both gates, delegation, Core interaction and resource effects were scoped to local operator decisions. No new scheduling authority, application inference or remote memory sharing. See #498 for the separate three-profile reconnect and CI checks. No physical activation or formal CTS.

独立 Codex 模型会话在允许复查时选择 recheck，在禁止时选择 stop。来宾只接收转交的 recheck，无法自证来源。并行科技适配器仅隔离测试。未达 A4，尚缺定时观测与策略调整实测。两次评审中的委托、Core 交互及资源效果限本地操作员决策。无新增调度权限、应用推理或远程记忆共享。三规格重连及 CI 单独记录于 #498。无实机或正式 CTS。

## 2026-12-28 · [381–390](management/PLAN-381-390.md) · [ADR-067](spec/adr/ADR-067-goal-replanning.md) · [#496](https://github.com/JayM0826/PAOS/issues/496)

Implementation `d522b6a` · [Full console](distribution/unified/AGENT_CLI.md) · [Guest test](distribution/standalone/replan_vm.py). At 380 a session proposal ended on restart. Persistent goals now permit controlled revision changes. / 第 380 批的会话提案随重启结束。本轮扩展持久目标，允许经确认的版本变化。

| Gate / 节点 | Integration / 集成 | Interaction / 交互 | Recovery / 恢复 | Reproduction / 复验 | Dependencies / 依赖 |
|---|---|---|---|---|---|
| 385 L2 | Survey and package upgrade / 巡检与应用升级 | External review plus owner grants / 仓外建议与人工授权 | Three opens, no duplicate receipt / 三次开卷无重复回执 | Linux Rust Core, v1 5×2, v2 7×3 / 两版计算核对 | Private volume and isolated SDK build / 私有卷与独立 SDK 构建 |
| 390 Full L3 | One memory sample, two inspections, one protection / 一次采样、两次检查、一次保护 | 31 + 35 commands / 两次启动命令 | Same disk, active tasks 1,3,4 and historical 2 / 同卷保留历史任务 2 | Two QEMU boots, zero USB writes / 仿真双启动，USB 零写入 | UEFI, synthetic document, explicit revision and grants / 合成文档、显式版本与授权 |

Full image `b863e5ba14bcaaeeec4a86800bb243aff062f9b9e2b756f2a121ce1c372bfaf1`. A0–A3 evidence is limited to the operator-assisted rule planner. On one alpha survey of note the guest previewed three steps without effects, rejected unsupported input and enforced revocation. When revision 1 changed, the owner selected revision 2. The planner retained the 1268 MiB sample and invalidated the five-byte inspection. After restart, fresh grants allowed an eleven-byte check and protection. Editing and repeated execution failed as required. Both boots reported four service threads, one network interface and one block device. No process control or device writes through these counters.

A0–A3 证据限操作员辅助的规则规划。alpha 对 note 的同一次巡检先无副作用预览三步，拒绝不支持的输入并执行撤权。操作员确认文档变为第 2 版，规划器保留 1268 MiB 内存采样，将五字节检查归入历史。重启后用新授权核验十一字节并保护，后续编辑和重复执行均被拒绝。两次均观测服务线程四个、网络接口一个、块设备一个。计数接口不控制进程或写设备。

At both gates the operator delegates and revokes, Core records each step and the owner can stop before the next step. [Package upgrade](distribution/unified/test_replan_package.py) and [external SDK review](sdk/replan/README.md) are separate from guest evidence. No new inference scheduling, cross-device authority, independent application intelligence, live model, hardware or formal CTS evidence. See #496 for CI and joint regressions.

两次评审均由操作员委托和撤权，Core 逐步记账，下一步前可停止。应用升级与仓外 SDK 审核独立于来宾证据。无新增推理调度、跨设备授权、应用自主智能、真实模型、实机或正式 CTS 证据。CI 与联合回归见 #496。

## 2026-12-28 · [371–380](management/PLAN-371-380.md) · [ADR-066](spec/adr/ADR-066-plan-review.md) · [#494](https://github.com/JayM0826/PAOS/issues/494)

Implementation `aca8fe3` · [Console](distribution/unified/AGENT_CLI.md) · [Two boots](distribution/standalone/plan_vm.py). At 370 the operator chose the tool directly. Here an external suggestion is checked against the session inventory, then an independent operator grant. / 370 由操作员直接选工具，本轮先按会话清单校验外部建议，再核对操作员独立授权。

| Gate / 节点 | Integration / 集成 | Interaction / 交互 | Recovery / 恢复 | Reproduction / 复验 | Dependencies / 依赖 |
|---|---|---|---|---|---|
| 375 L2 | 3 tools / 三项工具 | Preview, select, cancel, grant and run / 预览、选择、取消、授权与执行 | Lost intent acknowledgement stays uncertain / 意图确认丢失后保持未决 | 9 Linux domain cases / Linux 域九项 | Rust Core, private volume, test clock / 私有卷与测试时钟 |
| 380 Full L3 | 1 inspection, 5 bytes / 检查一次，五字节 | 31 + 16 commands / 两次启动命令 | Revoked with two uses, denied again after restart, receipt restored / 剩两次撤权，重启仍拒绝并恢复回执 | Two QEMU boots, zero USB writes / 仿真双启动，USB 零写入 | UEFI, synthetic note, operator bridge / 合成文档、操作员转交 |

Full USB SHA-256 `27ff2b4f9eeb8eeecad7abd5d47f289e550ba855d681c043d86a5abe353c6a59`. In the [Full exercise](distribution/standalone/plan_vm.py), alpha received a three-use file.inspect grant on note v1 for 3600 seconds. A0 preview had no effect. A1 recorded inspect and rejected an injected unsupported proposal. A2 required explicit operator review, blocked replay and execution after cancellation and restored the receipt and denial. This rates only the assisted local path. One separate pinned TLS trial of Paratera Qwen3.7-Plus selected inspect for the fixed public byte-count question, 74 input and 1 output tokens. A one-time pricing exception applied, cost unknown. Its checked label was relayed to the guest. The guest cannot attest provenance. The model itself was not tested on an unsupported question. No autonomous guest inference or budget settlement claim.

Full 中 alpha 获得 note 第 1 版的三次检查授权，有效期 3600 秒。A0 预览无副作用，A1 记录检查建议并拒绝注入的不支持项，A2 在操作员审核后执行，阻断重放和取消后的调用，重启恢复回执与拒绝。仅评定本地辅助路径。另经固定证书的 TLS 单次调用并行科技 Qwen3.7-Plus，公开字节数问题返回 inspect，输入 74、输出 1 token。临时免核费率，金额未知。核对标签后转交来宾。来宾无法自证来源，未对该模型测试不支持问题，不声称来宾自主推理或费用结算。

Separate L2 Linux run, same source. An isolated Codex model session proposed inspect, memory, unsupported and protect. Using an external SDK preview and explicit grants, the owner measured 5 bytes and 11315 MiB, rejected transfer and protected the revision. Receipt and revocation survived reopening. Across both gates delegation, interaction and resource management changed. Online scheduling remains operator controlled. Cross-device authority and direct app inference remain unverified. No A3, new process, network or device access, hardware or formal CTS claim. See #494 for joint regressions and CI.

同源码另作 Linux L2 验证。隔离 Codex 模型会话建议检查、内存、不支持和保护。仓外 SDK 预览后独立授权，实测五字节及 11315 MiB，拒绝传输并保护该版本，重开卷后恢复回执与撤权状态。两阶段涉及委托、交互与资源管理。线上调度仍由操作员控制，跨设备授权与应用直连推理未验证。不宣称 A3、新进程或网络设备权限、实机及正式 CTS。联合回归和 CI 见 #494。

## 2026-12-28 · [361–370](management/PLAN-361-450.md) · [ADR-065](spec/adr/ADR-065-resource-discovery.md) · [#492](https://github.com/JayM0826/PAOS/issues/492)

[Full console](distribution/unified/AGENT_CLI.md) · [External example](sdk/resources/README.md) · [Reproduce](distribution/standalone/resource_vm.py). On entry the operator had to assemble grants and tasks manually. The registry now connects the operator to the same Core execution path as goals. / 原需操作员手工组合授权和任务，现通过注册表调用与目标执行相同的 Core 路径。

| Gate / 节点 | Integration / 集成 | Interaction / 交互 | Recovery / 恢复 | Reproduction / 复验 | Dependencies / 依赖 |
|---|---|---|---|---|---|
| 365 L2 | 3 built-ins, shared intent and debit / 三项内置操作，共用意图与扣次 | Owner selects version and actor / 操作员选版本与主体 | Lost acknowledgement stays uncertain / 丢失确认保持未决 | 24 Linux domain and goal cases / Linux 域和目标 24 项 | Private volume and Rust CLI / 私有卷与 Rust |
| 370 L3 Full | 1/1 inspection of five bytes / 一次检查返回五字节 | 17 + 14 console commands / 两次启动命令 | 1/1 receipt restored, revoked with two uses left, stale access denied / 回执恢复，剩两次撤权，旧版拒绝 | Two QEMU boots, zero USB writes / 仿真双启动，USB 零写入 | UEFI guest, synthetic file and trusted operator / UEFI 来宾、合成文档、可信操作员 |

Build `ac41a4f`, manifest `38eeaae537f4addf467a01078574bb9ae1d5384efd52dc21acd5a0edf067100b`. Host probe fix `9590e2a` resolves the shared memory alias before private directory checks. Edge independently reached UART wait and Micro passed v3 health. No independent peer service or hardware claim. See #492 for archive, joint tests and CI. / 构建后仅修正宿主探针共享内存路径，保留权限检查。Edge 独立到达串口等待，Micro 独立通过 v3 健康检查，未证明独立协作服务或实机兼容。归档、联合测试与 CI 见 #492。

At both gates delegation, interaction and resource control are limited to local grants, receipt lookup and bounded actions. The external example previews a command only. No new scheduling, autonomous planning, cross-device authority or app inference evidence. No AI level promotion. / 两次评估中，代理、交互与资源管理仅涉及本地授权、回执和受限操作。仓外示例只预览命令，调度、自主规划、跨设备权限与应用智能无新增证据，不上调 AI 等级。

## 2026-12-28 · [351–360](management/PLAN-351-400.md) · [ADR-064](spec/adr/ADR-064-resident-goals.md) · [#490](https://github.com/JayM0826/PAOS/issues/490)

`a58ff84` · [Run the console](distribution/unified/AGENT_CLI.md) · [VM exercise](distribution/standalone/goal_vm.py). Deterministic goal planning on Full, with a resident worker for the domain session. No general A3 or profile promotion. No live inference or formal CTS. / Full 域会话内常驻工作线程按依赖推导步骤。无通用 A3 或规格晋级，无线上推理及正式 CTS。

| Gate / 节点 | Integration / 集成 | Interaction / 交互 | Recovery / 恢复 | Reproduction / 复验 | Dependencies / 依赖 |
|---|---|---|---|---|---|
| 355 Linux L2 | 2/2 audit reads / 两项读取 | 3/3 preview, start, inspect via owner API / 操作员接口预览、启动、查看 | 1/1 reopened after completion, 1/1 stopped before start / 完成后重开及启动前中断 | Independent preview + audit 2/2 / 独立预览和审计 | Private Linux volume, Rust CLI, synthetic document and test clock / 私有卷、Rust、合成文档与测试时钟 |
| 360 Full L3 | 3/3 survey actions / 三项巡检 | 5/5 including reopen and denied repeat / 含重开与拒绝重跑 | 1/1 cold restart, 2/2 Linux lost acknowledgements / 冷重启及两项 Linux 丢失应答 | Independent survey and restore on Linux 2/2, guest evidence separate / 独立 Linux 巡检与恢复，来宾单列 | QEMU, firmware, virtual USB, serial operator and restart / 仿真、固件、虚拟介质、串口及重启 |

Full image `fcea50ce1fe88282365d9a29cb967d437602dd369daae0ad0cabc832e874fc59`. Survey sampled 1273 MiB, inspected five bytes and protected the revision. Both boots showed the same receipts and one remaining use per grant. Dot unavailable, independent agent review. Cloud 24/24 with simulated VM. See #490 for Linux series, fixes, archive and CI. / 巡检采样 1273 MiB、检查 5 字节并保护该版本。两次启动回执相同，每项授权均剩一次。Dot 不可用，独立 Agent 复核。云端 24 项通过，虚拟机使用替身。长测、修复、归档和 CI 见 #490。

## 2026-12-24 · [341–350](management/PLAN-341-350.md) · [ADR-063](spec/adr/ADR-063-app-sdk.md) · [#488](https://github.com/JayM0826/PAOS/issues/488)

Implementation `123eea2` · [SDK](sdk/README.md) · [Full serial](distribution/unified/AGENT_CLI.md). Five product measures below count scoped actions and scenarios, not test totals. Independent agent on a prepared Linux bench, two cold boots in 104.344 s, 32 + 28 commands, zero USB writes. Dot unavailable. / 下表按范围内操作及场景计数，不作测试总数。Dot 不可用，独立审核 Agent 在预置 Linux 台架上两次冷启动耗时 104.344 秒，32 + 28 条命令，USB 写入为零。

| Gate / 节点 | Integration / 集成 | Interaction / 交互 | Normal and fault recovery / 正常与异常恢复 | Independence / 独立性 | Reproduction / 复验 |
|---|---|---|---|---|---|
| 345 | 1/1 declarative Core read, local registry / 声明式 Core 读取，注册表在本地 | 5/5 serial import, list, run, history, remove / 串口导入、列出、执行、历史、移除 | 1/1 normal, 2/2 partial upload and interrupted commit / 正常 1/1，半包及提交中断 2/2 | Host Python, QEMU, serial operator / 宿主 Python、仿真及串口操作 | 2/2 SDK and lifecycle / 工具与生命周期 |
| 350 | 5/5 Core reads, arithmetic in guest / Core 读取，来宾运算 | 6/6 serial install pair, compare, resume, upgrade, rerun, remove / 串口双包安装、比较、恢复、升级、重跑、移除 | 1/1 normal, 4/4 interrupted stages with no automatic replay / 正常 1/1，四处中断均未自动重放 | Host firmware, virtual media and restart still required / 仍依赖宿主固件、虚拟介质及重启 | 2/2 two programs and upgrade / 双程序与升级 |

Five bytes gave 10 and 6 across restart, then 15 after upgrade. Rejected wrong and stale pins, added authority and execution after removal. Six history records survived. Cloud ran 45 host checks and skipped one optional V8 check covered on Windows. See #488 for exact CI, Linux and archive records. Full L3 only. No Edge/Micro package execution, publisher authentication, unrestricted Wasm, physical boot or maturity promotion. / 五字节输入在重启前后均得到 10 和 6，升级后得到 15。拒绝错误与旧摘要、升级增权及移除后运行，保留六条历史。云端通过 45 项宿主检查，可选 V8 一项由 Windows 补验。精确 CI、Linux 及归档记录见 #488。仅 Full L3，未覆盖 Edge/Micro 执行应用包、发布者认证、任意 Wasm 或实机启动，成熟度不晋级。

## 2026-12-24 · [Development bootstrap / 研发环境接管](management/TAKEOVER.md)

Tooling after 340, no product milestone change. [Review, CI and merge evidence](https://github.com/JayM0826/PAOS/issues/486). Default diagnostics stay local. An explicit public check compares clean main, the handover baseline and the latest main CI attempt. Windows Python 3.11 and Linux Python 3.13 exercised separate clones with spaces and Chinese characters, online and offline wheels, repeated setup and seven portable checks. Linux x86-64 also built the frozen Rust workspace with the existing dependency cache and ran the SDK against the Core. This did not provision a new OS, install a missing compiler or boot a guest.

第 340 批后的研发工具更新，不改变产品里程碑。[审核、CI 与合并记录](https://github.com/JayM0826/PAOS/issues/486)。默认离线，显式联网时核对干净主线、交接基线与最新主线 CI 轮次。Windows Python 3.11 与 Linux Python 3.13 使用包含空格和中文的独立检出，覆盖联网与离线包、重复初始化和七组跨平台检查。Linux x86-64 还使用已有依赖缓存冻结构建 Rust 工作区，并联验 SDK 与 Core。未从空机安装系统、补装缺失编译器或启动来宾。

Initial failures retained in #486. Windows script policy required the direct Python entry. Older bundled pip failed TLS on this machine. System pip with an explicit private target passed. Review moved network-share rejection before filesystem access and Git cleanliness before brief publication. No security policy was relaxed. No model, credentials or hardware were activated.

初次问题见 #486。Windows 脚本策略受限时使用 Python 入口，旧版 pip 的 TLS 失败改用系统 pip 指向独立环境后通过。评审后将网络共享路径拒绝提前到文件访问之前，发布摘要前先检查工作区。未放宽安全策略，未启用模型、凭据或硬件。

## 2026-12-24 · [331–340](management/PLAN-331-340.md) · [Persistent local delegation / 本地持久委托](spec/adr/ADR-062-local-domain.md)

**User change.** In Full, batch 330 needed two separate approvals for two inspections. Now one grant covers two inspections of one revision across a restart. The owner can revoke the remaining use. Beta cannot spend alpha’s grant. [Console](distribution/unified/AGENT_CLI.md) · [Import](distribution/unified/MIGRATE.md) · [Reproduction, final CI, artifact hashes and long run](https://github.com/JayM0826/PAOS/issues/484).

**用户变化**　Full 在第 330 批检查两次需要分别批准。现在一次授权可跨重启检查同一版本两次，所有者可撤销余次，beta 无法使用 alpha 的授权。上列链接提供命令、迁移和最终复验记录。

| Measure / 指标 | 335 · Full import / 导入 | 340 · Full delegation / 委托 |
|---|---|---|
| Core / 系统集成 | Offline copy, no Core effects expected. No old approvals activated. / 离线复制无需 Core 执行，旧批准均未激活。 | 4/4 completed inspections through Rust Core. The remaining draft (ID 3) was revoked. Identity checks and job scheduling are local supervisor work. / 四次检查均经 Rust Core，其余一项草稿（编号 3）撤销。身份检查与排队由本地服务负责。 |
| User access / 可用性 | 0/1 from normal UI. Operator copies a trusted file. / 常规界面 0/1，需操作员离线复制。 | 5/5 assisted steps via serial (create, delegate, execute, inspect after restart, rotate), 0/5 demonstrated on the normal desktop. / 串口辅助完成创建、授权、执行、重启核对与轮换五步，普通桌面未证明这五步。 |
| Persistence / 可靠性 | Synthetic Home and agent.2 copies reopened 2/2. Two interrupted publication stages tested 2/2. Archived the synthetic Meter uncertainty without claiming the original root cause. / 两类副本重开 2/2，发布中断两阶段 2/2。保留合成 Meter 未决状态，未归因原事故。 | Full QEMU restart 1/1. Separate Linux worker and Core kills 2/2. Unconfirmed completion remains uncertain, no automatic refund or replay. Queue records are volatile. / 仿真重启 1/1，Linux 独立进程中断 2/2。未确认完成保持未决，不退次、不重放，队列不持久。 |
| Independent reproduction / 独立复现 | Home 1/1 in the provisioned Linux lab. Seven files preserved, four active, three archived only. / 已配置台架复验 1/1，七份文件中四份可用、三份仅归档。 | SDK 1/1 with prebuilt Core. No independent clean-machine VM claim. / 使用预构建 Core 的 SDK 复验 1/1，未独立从空机复验虚拟机。 |
| Independence / 独立运行 | Linux host creates a new volume and preserves the original for rollback. / Linux 宿主建立新卷并保留原卷供回退。 | Host starts QEMU and reattaches storage. The guest handles requests and receipts offline. / 宿主启动仿真并重挂状态卷，来宾离线完成请求与回执。 |

Implementation e18d1f8. Linux SDK 11, indicator 34, standalone 223 and unified 935 passed. Indicator tests used explicit module names after discovery rejected the namespace directory. Cloud 46 + 9 offline checks. Dot unavailable, [independent agent review](management/REVIEW-331-340.md). CI dependency corrected in 6c7585b. Initial guest creation failure and concurrent peer timeouts recorded separately. L2 import and interruption checks, L3 assisted Full guest. Edge and Micro have no domain implementation at either gate, so no applicable domain operations or recovery denominator. Neither profile inherits Full results. No new live model calls, physical activation, security certification or Beta promotion.

实现 e18d1f8。Linux 上述四组共 1,203 项通过。指示器目录无法按包发现，改用逐模块运行。Cloud 离线 46 + 9 项。Dot 未连接，由独立 Agent 替补。6c7585b 修正 CI 依赖。首次来宾创建失败及并发进程超时另记。导入与中断按 L2，Full 辅助启动按 L3。两个检查点均未给 Edge、Micro 实现该域，暂无适用的域操作及恢复分母，不继承 Full 结果。无新增模型外发、实机激活、安全认证或 Beta 晋级。

## 2026-12-24 · [321–330](management/PLAN-321-380.md) · [Delegation / 智能体委托](spec/adr/ADR-061-agent-authority.md)

**What changed?** From a private serial console a user can create an object, approve a version-specific operation, refuse a repeat, check the receipt after restart and remove a service-level write lock. The same supervisor serves the optional task panel. [Commands](distribution/unified/AGENT_CLI.md) · [SDK](sdk/python/README.md) · [Final candidate evidence, limits and CI](https://github.com/JayM0826/PAOS/issues/482).

**用户增益**　通过私有串口创建文档，批准针对指定版本的操作，拒绝重复执行，重启后核对回执并解除服务级写保护。可选任务面板接入同一服务。[命令](distribution/unified/AGENT_CLI.md) · [开发接口](sdk/python/README.md) · [最终候选实测、限制和 CI](https://github.com/JayM0826/PAOS/issues/482)。

| Check / 检查点 | Evidence and limits / 证据与限制 |
|---|---|
| 325 · Integration / 系统集成 | In the first Full QEMU run two authorized reads went through the same resident Rust Core. The dedicated file store and task history remain supervisor-owned. A device principal temporarily represents one fixed worker. / 初版 Full 仿真中两次已授权读取均经过同一常驻 Rust Core，专用文件与历史由监管服务管理。一个设备主体临时代表固定代理。 |
| Usability / 用户可用性 | The first console run covered 25 + 15 commands across two boots. The independent keyboard path checked 6 frames and read back the same decisions over serial. The later build adds protection and rejects incomplete lines. / 初版控制台两次启动执行 25 + 15 条命令，独立键盘路径比对六帧并经串口回查相同决定。后续版本增加写保护并拒绝截断指令。 |
| Recovery / 持久可靠性 | On the first QEMU volume the 11-byte and 1267 MiB receipts survived restart. The third grant was revoked before use. An interrupted journal publication is rejected in module tests. No physical power-loss claim. / 初版仿真重启后保留 11 字节和 1267 MiB 两项回执，第三项授权在使用前撤销。模块验证拒绝中断发布，未测实机断电。 |
| Reproduction / 独立复现 | Cloud revision 3e629b9 passed 30 targeted checks, 8 SDK checks and 15 mocked-Core checks. Linux also ran the copied SDK against Rust Core. Local independent review replaced unavailable Dot. The reviewer identified the truncated-input risk, corrected in 4990b4e. / 云端 3e629b9 通过 30 项专项、8 项 SDK 和 15 项替身测试。Linux 另以复制到仓库外的 SDK 调用真实 Rust Core。Dot 不可用，由本地独立审核替补。审核发现的输入截断问题已在 4990b4e 修正。 |
| Independence / 独立运行 | QEMU provides firmware, USB, a premarked virtual disk and terminal. No network or model needed. No normal Home migration, public RPC, long-lived AI identity or external app sandbox. / QEMU 提供固件、USB、预置虚拟盘和终端。无需网络和模型。尚未提供 Home 迁移、公共远程接口、长期智能体身份及第三方沙箱。 |

330 · Guest and tools / 来宾与工具 `4990b4e` · Full SHA-256 `414f13d331efbe9ea5fc00d0b0c8063faf472967eef6f7f3d1e741cc35a80c29` · bundle `8aa5671b73c80b05c4b771dea5e9ade3248b54648f4e525f29e60cf87db1885b`. [Edge](distribution/unified/EDGE_BASELINE.md) uses the same image as 320. [Micro](distribution/indicator/RESOURCES.md) uses 1,375 of 65,536 code bytes. Neither static report measures peak RAM, power or physical compatibility. / Edge 与 320 的镜像一致。Micro 代码区占 1,375/65,536 字节。两份静态报告均不代表内存峰值、功耗或实物兼容性。

## 2026-12-24 · [291–320](management/PLAN-291-320.md) · [Full Home](distribution/unified/HOME.md)

**What changed for users?** The previous event trial required a fresh disk per task. The Full USB desktop now runs local tasks in RAM by default with a keyboard. One optional Home volume keeps the same identity, documents, app grant and numbered history. After a cold restart we used the original grant, checked previous results and ran a new task from a different document. No batch-specific DMI tag, injected Meter file, model key or network adapter in this scenario.

**用户现在能多做什么？** 上一轮每个任务都需要新的实验卷。现在有键盘的 Full USB 桌面默认在内存中处理本地任务。接入一块 Home 专用卷后，可保留身份、文档、应用授权和编号历史。冷重启后可使用原授权、回看结果并从另一份文档执行新任务。此场景不需要批次专用 DMI、注入 Meter 文件、模型密钥或网卡。

[Decision / 决策](spec/adr/ADR-060-home-runtime.md) · [Independent replay, final suites, sequence and CI / 独立复验、最终测试、连续启动及 CI](https://github.com/JayM0826/PAOS/issues/480). Guest / 来宾 `03c7ea8` · tools / 工具 `bf08eb3` · Full SHA-256 `e1a6d8a1ae52d7b6c88f5cfbf33e7b517f40b5221e0abd824e3b1cfa013dafa7` · bundle `5d17ef704f810f5c229dfccc58637403ff4a4fb7471987c6d211240553ecc358`.

| Review / 检查点 | Same candidate evidence and scope / 同一候选的证据及范围 |
|---|---|
| 295 | Local history, two selections and source locks. 128 records retained, number 129 rejected. / 通过本地历史、两次选择和来源锁定，保留 128 条，拒绝第 129 条。 |
| 300 | Reopened both folders and grant. Stale writer and publication failure covered in module tests. / 两个目录与授权重开，模块测试覆盖陈旧写入和发布中断。 |
| 305 | Linux child exit, cancellation and fresh requests checked with synthetic responses. Cloud exposed a readiness race in the test script. Reserve the response before signaling. After the test-only fix at `7f4220b`, 23/23 Cloud checks and 20/20 cancellation repetitions passed. / Linux 替身验证子进程退出、取消和新请求。云端发现测试脚本就绪竞态，改为先领取模拟回复再通知。仅修正测试后，云端 23 项及另 20 次取消复测全部通过。 |
| 310 | [Native API](distribution/unified/NATIVE.md) tested with loopback TLS and synthetic pipe, including peer and credential rejection. No live direct access or long-lived vault. Separate restricted guest fixture 48/1 tokens, one notification, 1463 MiB via Core, restored with zero writes. / 原生接口使用回环 TLS 和合成管道，覆盖对端及凭据拒绝。未实测公网直连或长期托管。独立受限来宾替身 48/1 令牌，通知一次，经 Core 读到 1463 MiB，恢复零写入。 |
| 315 | Equivalent Chinese and English actions and unsupported input checked. In Full RAM, Tab converted `cha wenjian` to `查文件`. Three frames, one file, zero model calls. Limited words and 22 glyphs only. / 核对中英文对应动作和不支持的输入。纯内存 Full 通过 Tab 将拼音转为「查文件」，核对三帧，计数为一，无模型调用。仅有限词表与 22 个汉字。 |

295–315 · Independent local reviewer substituted for unavailable Dot. Queue, storage, process, TLS and UI suites passed at module level. No guest score for the module-only failure cases. / Dot 不可用，由独立本地审核替补。队列、存储、进程、TLS 与界面通过模块复验，仅模块验证的故障场景不计来宾得分。

| Measure / 指标 | 320 · Full QEMU L3 |
|---|---|
| Integration / 集成 | 100 separately approved file counts and one app count, all local. One of one required Core reads via Meter with its restored grant, 1267 MiB available. Three denials. / 独立批准 100 次文件计数和一次应用计数，均本地完成。Meter 使用恢复的授权经 Core 读取可用内存 1267 MiB，1/1，另有三次预期拒绝。 |
| Usability / 可用性 | 14/14 grouped actions, 327 + 34 scripted keys, 2 + 7 checked frames. 257.189 s across two boots. / 14 组全部完成，脚本按键 327 + 34 次，核对 2 + 7 帧，两次启动共 257.189 秒。 |
| Recovery / 可靠性 | One normal restart, generation 304 → 311 after explicit new work. First 100 records unchanged, repeat refused for the task and the Meter grant. USB writes zero. No hard cut in this run. / 正常重启一次，执行新操作后第 304 代推进至 311 代。前百条不变，任务与应用授权均拒绝重放，USB 零写入。此轮未强断来宾。 |
| Reproducibility / 复现 | First independent 2 + 1 run overlapped other simulations. The counts completed but Meter remained uncertain. Original disk sealed, cause unknown. Isolated fresh volume passed in 68.655 s, restored grant used once (1264 MiB), repeat denied. / 首次独立复验与其他仿真重叠，三次计数成功，Meter 结果未决。原卷封存，原因未明。新卷独占复验通过，耗时 68.655 秒，恢复的授权使用一次（1264 MiB），再次执行被拒。 |
| Independence / 独立运行 | Host supplies QEMU, firmware, virtual media, keystrokes and restart. Dedicated 1 MiB journal. No general filesystem, hardware proof or formal CTS. / 主机提供仿真、固件、虚拟介质、按键及重启。专用日志卷 1 MiB，未验证通用文件系统、实机或正式 CTS。 |

The PC Live check initially expected the old RAM desktop. Host check `ba2e18c` now verifies the Home frames and the exact extra F9 receipt. Same Full image passed keyboard and no-keyboard boots with zero USB writes. The three-profile sequence passed 21 boots, 20 restarts and a reconnect with two tasks. / PC Live 初次检查仍预期旧内存桌面。宿主检查 `ba2e18c` 逐帧核对 Home，并严格核验新增的 F9 回执。同一 Full 镜像有键盘及无键盘启动均通过，USB 零写入。三规格仿真通过 21 次启动、20 次重启及双任务重连。

Local Linux suites on the release snapshot passed 165 inference, 199 standalone and 808 unified tests. GTK launcher tests used a mock window, as the lab has no GTK backend. / 交付快照通过 Linux 推理 165 项、独立启动 199 项、统一运行 808 项。台架无 GTK 后端，窗口启动器使用模拟窗口测试。

First candidate had a rating-stage exit during concurrent simulations, incomplete event run and a missing initialization in a test fixture. Preserve those failures separately. The replacement build passed smoke and event tests. No measured root cause for the rating exit. Edge and Micro continuity are separate from Home. No G/V promotion. / 首版并行仿真出现评级阶段退出、事件验收未完成以及测试夹具缺少初始化。单独保留失败记录，修订版通过启动和事件测试，评级退出根因未确定。Edge、Micro 连续性与 Home 分列，G/V 未晋级。

## 2026-12-24 · [281–290](management/PLAN-281-290.md) · [Event desktop / 事件驱动桌面](distribution/unified/EVENT-290.md)

[Review, sequence and CI / 评审、序列及持续集成](https://github.com/JayM0826/PAOS/issues/478) · [ADR-059](spec/adr/ADR-059-event-service.md). Full QEMU L3 only. G/V unchanged. No physical or formal CTS claim. / 仅 Full 仿真 L3，G/V 不变，无实机或正式 CTS 结论。

Guest / 来宾 `8ef8c58` · Full SHA-256 `dc5852dade70097d4f9a82d310e6468f1d57d4a9b44f535404d56e2dfe1cc52a` · bundle `6ace6ed6a1a1b29a87d2f4ac847ab64f31db1937e2d3681a4e1c51ac770310d4` · tools / 工具 `7212381`.

285 · Isolated classification, local counts and uncertain dispatch interruption. Dot unavailable. Independent local review ran 55 checks and found held-key risk. Seven console tests passed after the fix. Cloud reviewed design only. No desktop score here. / 已测隔离分类、本地计数与未决派发中断。Dot 不可用，独立本地审核完成 55 项检查，发现按键长按风险，修复后七项控制台测试通过。云端仅审设计，此节点不计桌面分。

| Measure / 指标 | 290 · Full QEMU |
|---|---|
| Integration / 集成 | Once per run, explicit confirmation after notice produced 1463 MiB via Core. Fixture 48/1 tokens. Separate operator trial via Paratera Qwen3.7-Plus, fixed public `show memory` and instruction only, 68/1, no retry, cost unknown. Provider attribution relies on the controlled channel, not the receipt alone. / 每轮通知后显式确认一次，Core 返回 1463 MiB。替身用量 48/1。并行科技单独实测一次，仅固定公开样本与指令，用量 68/1，未重试，金额未知。服务商归属依赖受控通道，回执本身无法证明。 |
| Usability / 可用性 | Both runs 12/12 actions, 37 + 7 keys, 8 + 2 frames. One unsolicited classification after F7, zero P presses versus 29 in the 280 operator trial. No latency claim. / 两轮均通过 12 项操作，按键 37 + 7 次，核对 8 + 2 帧。F7 后主动通知一次，P 键从上轮线上 29 次降至零。未评估延迟提升。 |
| Reliability / 可靠性 | Each run restarted once. Same disk digest and generation 8, writes 622592 then 0 bytes, repeat refused. Module interruptions at uncertain and executing. No guest power cut. / 各重启一次，盘摘要及第八代记录不变，写入 622592 后为零字节，重复执行被拒。模块级中断覆盖未决与执行中，无来宾强断。 |
| Reproducibility / 复现 | Independent fresh-disk replay and final checks tracked in #478. / 独立新盘复验与最终检查见 #478。 |
| Independence / 独立运行 | Desktop UID 1101 with loopback only. Classifier UID 1102 uses a short single-use lease. Lab supplies firmware, virtual media, input, restart, transport and temporary credentials. No long-term vault. / 桌面 1101 仅可回环，分类服务 1102 使用短时单次凭据。台架提供固件、虚拟介质、输入、重启、传输与临时凭据，尚无长期密钥库。 |

## 2026-12-24 · [271–280](management/PLAN-271-280.md) · [Async desktop / 异步桌面](distribution/unified/ASYNC-280.md)

[CI and regression / 集成检查与回归](https://github.com/JayM0826/PAOS/issues/476) · [ADR-058](spec/adr/ADR-058-async-task.md). Full QEMU L3 only. No change to G/V, physical hardware or formal CTS. / 仅 Full 仿真 L3。G、V 不变，无实机和正式 CTS 验证。

Guest / 来宾 `93da814` · Full SHA-256 `a1011ffade094a14689e852cda8cd5c224e427fef8f7f4a201ecd513d016e3e9` · bundle `9b0b1934f0716b0ac91598c9af3dbe526c4322d59d7b832c658a2cdc0a3e8aa4` · harness / 工具 `f08557e`.

275 · Isolated dispatch and one uncertain interruption covered. Independent local replacement for disconnected Dot ran 31 targeted checks. Cloud reviewed the design. No Core or UI score at this gate. / 已覆盖一次隔离派发和一次未决中断。Dot 未连接，本地独立审核替补完成 31 项专项检查，云端审核设计。此节点不统计 Core 或界面。

| Measure / 指标 | 280 · Full QEMU |
|---|---|
| Integration / 集成 | One confirmed Core measurement per run. Local text `show total memory` selects total. The child sends only `show memory` and the fixed instruction. Fixture 48/1 tokens. One separate Paratera Qwen3.7-Plus trial, 68/1, label system, no retries, price unknown. All three runs returned 1463 MiB. / 每轮确认后执行一次 Core 查询。本地短语选择总内存，子进程只发送固定公开样本与指令。替身用量 48/1。并行科技单独实测一次，用量 68/1，分类 system，未重试，金额未知。三轮总量均为 1463 MiB。 |
| Usability / 可用性 | 13/13 actions including F7 and A while pending. Main fixture 56 + 7 keys, 19 polls, 26 + 2 frames. Operator trial 66 + 7 keys, 29 polls, 36 + 2 frames. P collects a result manually. No latency guarantee. / 每轮十三项操作通过，等待中返回和重开。主测按键 56 + 7 次，刷新 19 次，核对 26 + 2 帧。线上按键 66 + 7 次，刷新 29 次，核对 36 + 2 帧。需手动获取结果，无延迟保证。 |
| Reliability / 可靠性 | 1/1 normal restart per run, no forwarding during recovery. Generation 8, receipt and disk digest unchanged, no recovery writes or repeated execution. Module tests cover uncertain and executing interruptions, cancellation and late results. No guest hard cut. / 每轮一次正常重启，恢复阶段无转发。第 8 代、回执和盘摘要不变，零写入且拒绝重复执行。模块覆盖未决和执行中断、取消及迟到回复。未做来宾强断。 |
| Reproduction / 复现 | 1/1 independent replay with a new disk and verified image. 29 polls and 38 frames, 250.860 s. Primary fixture 130.491 s. Load varied. / 独立复验一次，新盘与已核验镜像，刷新 29 次、核对 38 帧，耗时 250.860 秒，主测 130.491 秒，负载不同。 |
| Independence / 独立性 | The supervised classifier is a separate process under the same user. The desktop owns policy, journal and Core. QEMU supplies hardware and keyboard input. An operator forwards TLS and supplies a temporary credential after certificate checks. No permanent vault or UID sandbox. / 分类器按请求独立启动，与桌面共用用户。策略、日志及 Core 由桌面管理。QEMU 提供硬件和按键，操作者转发 TLS 并在验完证书后临时供应凭据。无长期密钥库或用户级沙箱。 |

Live attribution requires operator evidence of the fixed endpoint, certificate pin and single credential release. Both channels closed cleanly. The lab report alone leaves `online_verified=false`. Eleven English phrases are recognized locally. Only the total-memory request ran in QEMU. The other metrics use controlled readings in tests.

真实调用归属须核对操作者的固定目的地、证书指纹和单次凭据供应证据。两个通道均正常关闭，台架报告单独保留 `online_verified=false`。本地识别 11 种英文短语，QEMU 实测总量，其余两项使用受控读数测试。

## 2026-12-24 · [261–270](management/PLAN-261-270.md) · [Resident task / 常驻任务](distribution/unified/RESIDENT-270.md)

[CI, tests and timing / 集成检查、测试与耗时](https://github.com/JayM0826/PAOS/issues/474) · [ADR-057](spec/adr/ADR-057-resident-task.md). Full QEMU L3. No G/V promotion, physical activation or formal CTS run. / 仅 Full 仿真 L3。G、V 不变，未操作实机，未运行正式 CTS。

Guest / 来宾 `4ec9fb7` · Full SHA-256 `d7c1a5fba289f70fbe0405f2cbd05194016fdab6a0bd334f4f01607b2aacc591` · bundle `b1e017a5227b6f4945c931bfa1848543e40b3b0cdfdbc4726d9519b435e5280f` · harness / 工具 `79cdd4f`.

265 · One isolated TLS classification, one interrupted request retained as uncertain, one independent refusal suite. No UI or Core score at this gate. / 一次隔离 TLS 分类，一次中断保留未决状态，一套独立拒绝测试。此节点不统计界面和 Core。

| Measure / 指标 | 270 · Full QEMU |
|---|---|
| Integration / 集成 | One Core reading per run after guest HTTPS and explicit confirmation. Guest admission, claim and settlement follow `measure_once`. The fixture used 48/1 tokens. One separate operator trial of Paratera Qwen3.7-Plus used 68/1, label system, no retry, price unknown. Both measured 1289 MiB. / 每轮来宾 HTTPS 分类并显式确认后，Core 经准入、认领和结算读取一次。替身输入输出为 48/1，另测并行科技一次，68/1，分类 system，未重试，金额未知。两轮均为 1289 MiB。 |
| Usability / 可用性 | 10/10 actions per run. Six task frames before shutdown and two after restart. Across the scripted workflow including exit, 36 keys instead of the previous 42. The English panel waits for the network. / 每轮十项操作通过，关机前六帧、重启后两帧。含退出在内，脚本按键从 42 次降至 36 次。英文界面同步等待网络。 |
| Reliability / 可靠性 | 1/1 ordinary restart per run without forwarding. Generation 8, receipt and disk digest unchanged. Zero recovery writes. Replay refused. Two unresolved module states covered, no hard power cut here. / 每轮一次正常重启，恢复时无转发。第 8 代、回执与盘摘要保持不变，零写入，拒绝重放。覆盖两类模块未决状态，未做强断。 |
| Reproduction / 复现 | Independent 1/1 offline replay on a fresh volume using the verified image, 1268 MiB, 114.289 s. Primary offline 125.978 s. Different loads. / 独立复验一次，使用已核验镜像和新盘，1268 MiB、114.289 秒。主测 125.978 秒，负载不同。 |
| Independence / 独立性 | No shutdown or host journal edit before the result. PAOS owns TLS, classification validation, action and persistence. QEMU supplies firmware, devices and keys. A trusted operator forwards encrypted traffic and supplies a volatile credential over a private local channel. / 返回结果前无需关机或宿主改盘。PAOS 负责 TLS、分类校验、执行和持久化。QEMU 提供固件、设备和按键。可信操作者转发加密流量并通过私有本地通道临时供应凭据。 |

The VM report deliberately leaves `online_verified=false`. Live attribution requires separate operator evidence including the reviewed endpoint, certificate pin and one-use credential delivery. The lab receipt confirms channel completion only. The service shares the desktop process. Only the fixed public sample is eligible.

仿真报告刻意保留 `online_verified=false`。线上来源须另核操作者的目的地、证书指纹和一次凭据交付记录。台架回执仅证明通道完成。服务与桌面共用进程，只接受固定公开样本。

## 2026-12-24 · [251–260](management/PLAN-251-260.md) · [Document task / 文档任务](distribution/unified/DOC-260.md)

[Review, CI and regression / 审核、CI 与回归](https://github.com/JayM0826/PAOS/issues/472) · [ADR-056](spec/adr/ADR-056-document-task.md). Full QEMU L3 only. No G/V promotion or formal CTS run. / 仅 Full 仿真 L3。G、V 不变，未执行正式 CTS。

Guest / 来宾 `d326f36` · Full SHA-256 `52071d55394856b0f7a771f26aa20aa5db89ff8e2876db9cc8e2b5efef40a7fd` · bundle `ae3941666b5f1c25f5215430c0a5c804e09f382cd4406e6c369b638977303f38` · harness / 工具 `33177fa`.

255 · One offline dispatch, one unresolved request retained across reopen and one independently repeated negative suite. No desktop or guest restart at this gate. / 一次隔离派发，重开后保留一个未决请求，一套独立复验的拒绝测试。此节点不涉及桌面和来宾重启。

| Measure / 指标 | 260 · Observations / 观察 |
|---|---|
| Integration / 集成 | One of one planned Core reads per sequence. Fixture 1273 MiB. Separately, one Paratera Qwen3.7-Plus request, 68 input and 1 output tokens, system label, 1279 MiB. No retry. Price unknown. The guest checks grant, submission, claim and settlement in `measure_once`. The serial receipt omits Core IDs. / 每序列一次计划读数均完成。替身 1273 MiB。另测并行科技真实请求一次，输入 68、输出 1 个令牌，分类为 system，读到 1279 MiB，未重试，金额未知。来宾检查授权、提交、认领和结算，串口回执不含 Core 标识。 |
| Usability / 可用性 | 10/10 emulated actions per sequence, 5 + 2 + 2 checked frames. Missing permission, zero budget and repeat refused. / 每序列完成十项模拟操作，核对九帧，拒绝无权限、零预算与重复执行。 |
| Reliability / 可靠性 | 2/2 normal restarts per sequence. Generations 4 → 6 after broker → 8 → 8. Same receipt and disk digest, zero final writes. Both unresolved module states resisted replay in interruption tests. No guest hard cut. / 每序列两次重启恢复，代次 4 → 代理处理后 6 → 8 → 8。末次回执和盘摘要不变、零写入。模块中断两类未决状态均拒绝重放。未在该流程强制断电。 |
| Reproduction / 复现 | Independent offline replay 1/1 on the same verified image, fresh disk, 1275 MiB. A preliminary mixed-revision run stopped on a frame mismatch. The reviewed guest and harness agree. / 独立离线复现一次，同一镜像、新盘，1275 MiB。早期混用不同版本时画面校验失败，统一版本后通过。 |
| Independence / 独立性 | Partial. Linux provides QEMU, OVMF, media, keys and restarts. The guest owns approval, Core and recovery. An operator classifies between boots through a fixture or Windows client. Without that handoff the job stays queued. / 部分达成。Linux 提供模拟器、固件、介质、按键与重启。来宾管理授权、Core 和恢复。关机期间由操作者用替身或 Windows 客户端转交分类，缺失时任务停留在队列。 |

Linux · 165 inference + 157 standalone + 693 unified tests passed with warnings treated as errors. Cloud reviewed the design. Dot was unavailable, an independent local reviewer ran 25 checks and the replay. / Linux 三组测试共 1015 项通过，警告视为错误。云端审查设计，Dot 不可用，由本地独立审核者执行 25 项检查与复验。

## 2026-12-24 · [246–250](management/PLAN-246-250.md) · [F8 and F9 / 同卷复验](distribution/unified/SHARED-250.md)

[Independent runs, review, CI and timing / 独立复验、审核、CI 及计时](https://github.com/JayM0826/PAOS/issues/465) · [ADR-055](spec/adr/ADR-055-shared-volume.md). Full L3 only. No G or V promotion. 118 formal CTS not_run. / 仅 Full 仿真 L3，G、V 不变，118 项正式 CTS 未运行。

Guest / 来宾 `7be4dfb` · Full USB SHA-256 `234040ba67e564e870dd6e91fdfe62ab7d79b4dabd9c861bc3ba36c44482cd53` · bundle `035085e966e28c8b005bdcd9df211790944552ac9157d285c86034db3219e7f9` · harness / 验证工具 `cfab766`.

| Measure / 指标 | Observation / 实测 |
|---|---|
| Integration / 集成 | 1/1 planned read through the worker and Rust Core, 1282 MiB. F8 writes and F9 permission checks are local. Denied before grant, after revocation and after removal. / 计划读数一次，经解释进程与 Rust Core 执行，返回 1282 MiB。文档写入和授权检查在本地完成。授权前、撤权后、移除后均拒绝。 |
| Usability / 可用性 | 10/10 planned operations via emulated keyboard. Compared 6 + 3 + 7 + 4 frames. / 仿真按键完成十项计划操作，分四次启动核对 20 帧。 |
| Reliability / 可靠性 | 2/2 normal restarts and 1/1 forced recovery. Journal generations 4 → 4 → 8 → 8. The prepared slot held qx, the committed document remained q with its original unused grant. After removal the document remained readable with zero final writes. Work folder empty in QEMU, both populated in unit tests. / 两次正常重启和一次写入中强停均恢复。已准备的 qx 未覆盖已提交的 q，原授权仍未使用。卸载后仍能重开文档，末次零写入。仿真工作目录为空，双目录非空由单测覆盖。 |
| Reproduction / 复现 | 1/1 reproduced from a clean checkout with the supplied verified image. Primary 182.902 s, independent 160.249 s, 20 frames each. Details on [#465](https://github.com/JayM0826/PAOS/issues/465). / 独立测试者在干净检出上用提供的已校验镜像完成 1/1 项。主测 182.902 秒，独立复验 160.249 秒，各核对 20 帧。 |
| Independence / 独立性 | Host supplies image, firmware inputs and disk, drives keys, kills and restarts QEMU, and checks evidence. Guest commits and restores the snapshot offline. / 宿主提供镜像、固件输入和磁盘，发送按键、中断、重启并核对证据。来宾离线提交和恢复。 |

Edge and Micro passed joint smoke with Full (five frames, two tasks). F8 and F9 are omitted on both, so desktop measures do not apply. No physical media, model traffic, device authentication or legacy migration. / Edge、Micro 与 Full 共同通过五帧、两任务冒烟。两者裁剪 F8、F9，不适用桌面指标。无实机介质、模型外发、设备认证或旧卷迁移。

## 241–245 · [F9 Meter](distribution/unified/METER-245.md) · [Plan / 计划](management/PLAN-241-260.md)

[Final checks, reviews and timings / 最终验证、审核与效能](https://github.com/JayM0826/PAOS/issues/458) · Full L3, host L2. No G or V promotion. 118 formal CTS not_run. / Full 仿真 L3，宿主 L2，G、V 不变，118 项正式 CTS 未运行。

Guest / 来宾 `fbf5c24` · Full USB SHA-256 `0d281c65f6726c6382a012e07788a0830573c2b727a73ee806cf89e9b9aba0af` · bundle `a6659c8c7592453add4907bd0e64cb2440013e068f275748df472f8f2920414f`. Harness / 验证工具 `9c86364`.

| Measure / 指标 | Scope and observations / 范围与观察 |
|---|---|
| Integration / 集成 | 1/1 planned reading ran through the trusted worker and Rust Core. The desktop journal checks local permission and retains the result. / 唯一读数走可信解释进程与 Rust Core，桌面日志检查本地权限并保留结果。 |
| Usability / 可用性 | 6/6 keyboard operations after host setup. Install, grant, run, inspect, revoke, remove. 13 frames in four boots, 9 in a separate three-boot scenario. / 宿主准备后，安装、授权、运行、查看、撤权、卸载六项键盘操作均完成。四次启动核对 13 帧，另三次启动核对 9 帧。 |
| Reliability / 可靠性 | Normal 3/3 (two grants and removal), forced 2/2 (generation 5 revoked after use and generation 3 revoked before use). No USB writes. History remained after removal. F8 data coexistence untested. / 正常重启三次均恢复，两次撤权发布后强停均恢复，分别为使用后第 5 代及使用前第 3 代。启动盘零写入，卸载保留历史，未测 F8 共卷。 |
| Reproduction / 复现 | Independent local reviewer reproduced the host sample and default VM trial (2/2 assigned) with supplied binaries and command, 1259 MiB guest reading. No independent source rebuild or third-party field test. / 独立本地复验者用提供的二进制和命令完成宿主样例及默认仿真，来宾读数 1259 MiB。未独立从源码重建或外部实测。 |
| Independence / 独立性 | Guest executes and restores locally. Host supplies image, disk, declaration, pin, QMP keyboard, restarts and frame collection. No network. / 来宾本地执行与恢复。宿主提供镜像、磁盘、声明、摘要、按键、重启与画面采集，离线运行。 |

Edge and Micro omit Meter. Their existing smoke regression passed alongside Full (five frames and two tasks). No new app capability on these profiles. / Edge 和 Micro 裁剪 Meter，既有三规格冒烟通过五帧、两任务，未新增应用能力。

## 2026-12-23 · [221–240](management/PLAN-221-240.md) · [Recovery / 一致恢复](distribution/unified/RECOVERY-240.md)

[ADR-054](spec/adr/ADR-054-recovery.md) · [#455 final tests, review, timing and CI / 最终复验、评审、效能与 CI](https://github.com/JayM0826/PAOS/issues/455). CTS-019/049 supporting evidence only. All 118 formal CTS remain not_run. No G0–G7 or V0–V4 promotion. / 仅为 CTS-019/049 提供辅助证据，118 项正式 CTS 均未运行，G、V 等级不变。

- **Full L3** · Guest `398c712` · USB SHA-256 `a502917823dc2aaaaec90994cf722611284d12fcce3ec2ad9884e566e6e9c1d5` · Runner `9be2b2e` passed eight QEMU boots in 386 s. Two forced stops recovered generation 1 before publication and generation 2 after durable revocation. A second disk preserved the completed Core result at generation 3. / 八次启动共 386 秒，两次强制终止分别恢复发布前第 1 代和撤权持久化后第 2 代，另一块盘保留第 3 代 Core 任务结果。
- **Review / 复审** · `403264b` caps the Full meter at the configured 1536 MiB, with rejection at 1537 MiB. / 按本次虚拟机配置将可用内存上限收紧至 1536 MiB，拒绝 1537 MiB。
- **Host L2** · Review led to a high-water record, stricter marker handling, a separate byte decoder and a final live-VM check. Runner `e7510d4` passed 14 verifier tests including a clean archive extraction. / 评审后补充高水位、损坏标记拒绝、独立字节解析及终止前存活检查。解压交付包后复跑 14 项验证工具测试通过。
- **Edge / Micro** · Five frames and two tasks passed in three-profile smoke. New recovery path limited to Full. No device authentication, general filesystem recovery, hardware power test or live inference. / 三规格冒烟通过五帧、两任务。新增恢复仅限 Full，未验证设备认证、通用文件系统恢复、物理断电或线上推理。

## 2026-12-23 · Core [201–220](management/PLAN-201-250.md) · [Replay / 复验](distribution/unified/CORE-APPS.md)

[ADR-053](spec/adr/ADR-053-core-apps.md) · [#433 final review, CI and run metrics / 审核、CI 与效能](https://github.com/JayM0826/PAOS/issues/433). REQ-010, REQ-038. Partial supporting evidence only for CTS-003/013/049/115. No G0–G7 or V0–V4 promotion. All 118 formal CTS remain not_run.

- **Full L3** · `32fbcc5` · bundle `47c054f15cc8191c7dd9ef6f0b9fe06a42d008a852918b5c310bd02887f5f40a` · USB `1bd3d6cfc5af2c935564288da114b6608bb1665dba6525d292b58967d5dd0655`. Independent PAOS-Meter worktree `2033c50`. QEMU boots completed one memory task each. Available 1282 MiB and total 1464 MiB from separate boots. Each removed the installed declaration before the receipt, powered off and wrote zero USB bytes. Do not treat readings as simultaneous. / 同一镜像分别装入两个仓库外声明包，各完成一次内存任务，分别读得可用 1282、总量 1464 MiB，卸载后发布回执并关机。USB 零写入，非同一时刻采样。
- **Host L2** · The independent Python client called the public Linux operator CLI for both installed views. Both runs after removal failed as expected. The host client is not guest code. QEMU receives data only. Digest-bound delegation uses the pilot user type. No publisher authentication, persistent guest install, arbitrary binary sandbox or fleet-wide resource control. No L4 or L5 claim. / 独立客户端通过公开 Linux 命令读取两项视图，卸载后均拒绝执行。来宾只接收声明数据，摘要委托复用实验用户类型，不认证发布者，未验证跨重启安装、任意代码沙箱或全域配额，不授予 L4、L5。
- **Edge / Micro** · Three-profile virtual smoke passed five frames and two tasks. No app runtime shipped to these profiles. The scope is one shared path for desktop and external memory views. Document statistics and live inference still have separate paths. / 三规格虚拟冒烟通过 5 帧和两项任务，Edge 与 Micro 不装载本轮应用运行时。仅桌面与外部内存视图共用单步任务，文档统计、真实推理仍是独立路径。
- **Corrections / 修正** · Early host preflight rejected a noncanonical manifest path. Two image tests still assumed no firmware channel. Tests now enforce marked offline Full, negative markers and ordinary path exclusion. Rechecked lock inheritance, process group cleanup and serial EOF. / 首次非规范路径遭拒。旧启动测试未区分专用分支，已加入离线准入、负例和普通路径排除。复核继承锁、进程组清理及串口结束。

## 2026-12-23 · v0.8 Alpha · [171–200](management/PLAN-171-200.md) · [Replay / 复验](distribution/unified/ALPHA.md)

**Delivery candidate / 交付候选** · be145ec · manifest `38906d6eb5f5c1c1aeae00c35d955cbc42bb12eb21918e2c09d671f0ddaeb360` · Full USB SHA-256 `2103c4ce1225324128d0644f5805689e23a06cba1ef21284d519cabe21dd1925`. An additional archive exercise on 35744e1 under concurrent emulation reached the statistics error panel. The new child skips launcher-only imports. The three-second deadline is unchanged. See [#411](https://github.com/JayM0826/PAOS/issues/411) for candidate-specific results. Live trial and restart sequence refer to the earlier image below. Do not replay the paid request.

35744e1 压缩包在并发仿真下复验时曾出现统计错误页。新候选子进程跳过仅父进程使用的模块，三秒限制不变。分版本结果见 #411。真实调用与重启序列对应下列先前镜像，不重放付费请求。

Full, Edge, Micro · 35744e1 · manifest `042fd494c075a1f56f486689d51e445483ecb9a40fac50f4dddc7e0c50869f25`. Full USB SHA-256 `b87d3a4fb41b140b05999921a3551e523487d34b28dc08fcfa8e139dcb2df0fa`. Lab tools 8c26b3e. One shared build for gates 175, 180, 185, 190, 195 and 200. QEMU paired smoke verified five frames and two tasks. Edge and Micro retained their existing roles. No physical activation.

六个检查点共用上述三规格候选，未独立构建六次。QEMU 配对冒烟通过 5 帧、2 项任务。Edge 与 Micro 保留既有职责。未激活实机。

- **Documents / 文档** · First probe on a7583c9 reached the error panel. After removing the worker's dependency on opening /dev/null, two fresh boots took 67 s. Five frames, 20 + 6 keys, 8192 then 0 bytes written to the synthetic data disk, zero to USB. Child statistics for `hello 42` matched 8/2/1/2. Trusted worker shares UID. / 初测显示错误页。调整子进程的标准错误管道后，两次启动用时 67 秒。核对 5 帧、20 + 6 次按键，虚拟数据盘写入 8192、0 字节，USB 零写入。统计结果为 8 字符、2 词、1 行、2 数字。可信进程共享 UID。
- **Network / 网络** · A mismatched leaf pin on a7583c9 blocked credential retrieval. The final offline TLS fixture used synthetic 48/1 counts. A separate one-shot live Paratera Qwen3.7-Plus call for “Show system storage status.” returned `system`, 71 input and 1 output token, price unknown. The guest checked temporary /state, reported `ready` and DONE, then powered off. No readings sent. No retry. Trusted host provides credential and transparent forwarding, no general Internet route. / 旧候选错指纹测试未读取凭据。最终隔离替身计数 48/1。另行授权的并行科技真实请求仅一次，输入 71、输出 1 个 token，费用未知。模型返回 system，来宾检查临时 /state 并报告 ready、DONE，正常关机。未外发读数或重试。依赖可信宿主提供凭据与透明转发，无通用公网路由。
- **Review / 审核** · Eight initial assignments, two independent local reviews in place of unavailable Dot, 35 Cloud checks at 35744e1. Corrected delayed pipe EOF, late authorization and local cancellation mistaken for peer EOF. Linux rejected an early preflight, then an obsolete endurance run was stopped for a new build. Preserve both. See [#411](https://github.com/JayM0826/PAOS/issues/411) for final timings, sequence, CI and limitations. / 首轮分派八项，Dot 不可用，由本地交叉复审补位。Cloud 验证 35 项。已修复管道迟闭、迟发授权与取消误判。保留预检拒绝和被新版替代的旧序列。最终长测、CI、效能和限制见 #411。

## 2026-12-23 · v0.7 Beta · [151–170](management/PLAN-151-170.md) · [Replay / 复验](distribution/unified/BETA.md)

[ADR-051](spec/adr/ADR-051-guest-services.md) · [Exact CI, final tests, timing and review / 最终测试、效能与审核 #359](https://github.com/JayM0826/PAOS/issues/359)

3937351 built three profiles. Manifest `a6586c9c8c9294afe69c299251125ddc8d96e733ac5b60a12bc0e82974d1d5e2`. Full USB SHA-256 `714a45fa2674df2d25823e31fb368fdf4372cb6b8baeb5822858a0da0a2407e7`. QEMU x86-64 UEFI on a dedicated synthetic disk saved hello 42 in work/demo. After shutdown and a fresh boot the guest computed 8 characters, 2 words, 1 line and 2 digits. Five checked frames, 20 and 6 keys, local writes 8192 then 0 bytes, USB writes zero. A separate paired smoke matched five frames and completed both tasks. Host recovery from the stopped demo with two pinned digests produced a byte-identical new copy.

三规格构建如上。独立 Full 从只读 USB 启动，在专用模拟盘 work/demo 保存 hello 42。关机后重新启动，来宾内计算八个字符、两个词、一行、两个数字。核验五帧，两次分别发送 20 和 6 键，数据盘先写 8192 字节、后零写入，USB 零写入。配对冒烟另验五帧与两个任务。宿主核对两份摘要后从停机演示盘恢复，副本逐字节一致。

Review found stale reads, cross-mode snapshots, a missing report pin and protected target gaps. Fixed before integration. No live inference, physical boot, general file hierarchy, process isolation, raw UART attestation or formal CTS claimed.

集成前修复缓存陈旧、跨模式快照、报告摘要及恢复目标保护问题。本轮未调用真实模型，未验证实机、通用文件层级、进程隔离、原始串口认证或正式 CTS。

## 2026-12-23 · [Verified tunnel task / 代理任务联验](distribution/inference/TUNNEL_TRIAL.md) · [#357](https://github.com/JayM0826/PAOS/issues/357)

A direct lookup yielded a non-public address. The opt-in loopback tunnel verified TLS 1.3 and leaf continuity. Three separately initiated synthetic samples, no automatic retries. An initial Windows digest mismatch stopped before connection and was corrected by normalizing path separators. Low and normal memory responses did not pass the previous parser. No tasks ran for them. The normal reply matched the requested model and label and contained extra metadata. With bounded field projection the separate storage sample returned the exact Qwen3.7-Plus ID, system label and 71 input / 1 output tokens. PAOS checked the local evidence volume and recorded ready. No storage measurements were sent. Costs and earlier usage remain unknown. The old #346 result remains unresolved. The production monetary ledger and guest image were not exercised in this operator test.

直连解析为非公网地址。显式本地代理验证了 TLS 1.3 和证书连续性。三个独立合成样本均未自动重试。最初 Windows 路径摘要不一致在连接前被拒，统一路径分隔符后修复。低内存、正常内存两次响应未通过当时的解析器，未执行任务。正常内存回复的模型和标签符合预期，含额外元数据。限定字段后，独立存储查询返回准确模型 ID 与 system 标签，输入 71、输出 1 个 token。PAOS 本地检查证据卷并记录就绪，未发送磁盘数据。费用和前两次用量未知。#346 原未决结果保持不变。本次操作者联验未覆盖生产计价账本和来宾镜像。

## 2026-12-23 · [141–150](management/PLAN-141-150.md) · [Independent boot / 独立启动](distribution/unified/INDEPENDENT.md)

[ADR-050](spec/adr/ADR-050-independent-storage.md) · [Final CI, cross-review, restart evidence and timing / 最终 CI、交叉审核、重启证据与耗时 #346](https://github.com/JayM0826/PAOS/issues/346)

Linux at b0df711 built all profiles. Manifest `5a46298fb4c027231f45c7eb7f2b5a8042be7cea460b5d1dc26cba99ff3bbd10`. Full `7b13524012e4138e2b4cbd877d670b7ddbd70b49cd5a95cb5199e18cfcf152c9`. QEMU x86-64 UEFI saved and reopened demo across two powered-off sessions. Four matched frames. Local writes 8192 then zero bytes. Both USB write counts zero. Paired smoke separately matched five frames and completed two tasks. The stopped sample was imported into a new host file root. A package with different line endings was denied. The reviewed bytes counted one character, one word, one line and no digits. Three simulated receipts survived reopening. Replay was denied.

Linux 构建三规格。两次独立启动验证保存、关机、重开，四帧一致。数据盘先写 8192 字节，再次开启零写入，USB 两次零写入。配对冒烟另验五帧、两个任务。已停机的演示文件导入新的宿主文件根目录。换行格式不同的应用包被拒绝，复核版统计出一字、一词、一行、零数字。三个模拟回执重开后仍可读，拒绝重放。

Linux inference 145 passed in isolation, standalone 56 passed including the import bridge at e42d0cf. A separate authorized synthetic provider attempt returned no verified result. Follow-up DNS checks showed a non-global address, which the client rejects. Delivery and charges unconfirmed. No retry. No hardware installation, general guest file system, native package runtime, physical device actions or formal CTS claim.

隔离推理 145 项通过，独立系统含导入 56 项通过。另行授权的单次合成推理未获可验证结果，随后查到非公网解析，客户端会拒绝该地址。送达与费用未确认，未重试。未验实机安装、来宾通用文件系统、原生包执行、真实设备动作或正式 CTS。

## 2026-12-23 UTC · 131–140 · USB workspace, documents and advice / USB 工作区、文档和建议

[Plan / 计划](management/PLAN-131-140.md) · [Run / 复验](distribution/unified/EXPERIENCE.md) · [ADR-049](spec/adr/ADR-049-workspace-services.md) · [#335 · Final tests, review and timing / 最终测试、复核及效能](https://github.com/JayM0826/PAOS/issues/335)

### 131–135 · Online client, offline verification / 线上客户端、隔离验证

The trusted host at `13e87655025ee844a6068327ac4e98483e62eb44` verified a stopped pair after two boots, selected its first report and prepared a zero-call preview with synthetic rates. Only the normalized Edge memory flag entered the proposed user message. Three TLS loopback tests with a disposable issuer covered settlement, pre-send rejection, trust failure, interrupted replies and duplicate invocation. Linux inference suite 134/134. Real key access, external inference and spending were all zero. Availability, pricing and billing remain unverified.

可信宿主核验两次启动后的停机双卷，选择第一份报告，用模拟费率生成零调用预览。拟发用户消息只含归一化 Edge 内存标志。三项 TLS 回环测试使用临时实验凭据，覆盖结算、发送前拒绝、信任失败、响应中断与重复调用。Linux 推理测试 134 项通过。未读取真实密钥、调用线上模型或产生费用，实际可用性、价格与账单待验。

### 136–140 · Virtual system / 仿真系统

Manifest / 清单 `fb1f94caef7678f12d19a455bff27341d680dc64dd0e90fcc812b64a33ed9f56` · Full USB SHA-256 / 镜像摘要 `13716f7076256f333fb72ba3c2ecff4d90546242f653ca63d53584e0bba7969c`. QEMU booted the verified 192 MiB image over removable USB under x86-64 UEFI. With a keyboard, 17 keys, 12 workspace events, 11 matched workspace frames, two Core samples and guest poweroff. Without a keyboard, zero samples and a host stop. Zero writes to USB in both cases. The first preflight attempt on an earlier build used the legacy mode and correctly stopped. The final probe selected unified mode explicitly.

统一镜像经可移动 USB 在 QEMU 的 x86-64 UEFI 下启动。带键盘时 17 次按键、12 次工作区事件、11 帧工作区画面匹配、两次核心采样，来宾正常关机。无键盘时零采样，由宿主停止。两次均未写入 USB。早期制品误用旧模式被拒，最终显式使用统一模式验证。

Enrolled Full and Edge with Micro passed five smoke frames and ten showcase frames. Two separate boots saved and reopened a synthetic document, tested disable and restore, compared seven frames and matched two reports with access off. App registration is session-only. The separate observation demo used doubles for provider and indicator, including revocation before delivery. No model controls devices. No physical or Secure Boot claims, production app installation, 24-hour result or formal CTS coverage.

已登记 Full、Edge 与 Micro 通过五帧冒烟、十帧桌面演示。另两次启动保存并重开合成文档，验证停用和恢复，七帧画面与两份报告一致，访问权限关闭。应用登记仅当前会话有效。独立观测演示使用服务和指示替身，覆盖交付前撤权。模型不能控制设备。未验证实机、安全启动、生产级应用安装、24 小时连续运行或正式 CTS。

Eight local specialties began around 05:15 UTC. First integration at 05:19. Cloud at 13e8765 passed 102 Python checks and seven light checks, portable Rust 183 passed, six ignored, paos-local excluded. Linux Rust on 0017aef passed 221 with six ignored. No Rust changes since. A busy lab lock deferred one build until release. See #335 for the final Linux sequence, independent Dot substitutes and exact CI.

约 05:15 UTC 启动八项分工，05:19 首次集成。云端通过 102 项 Python、7 项轻测，便携 Rust 子集通过 183 项、忽略 6 项，未含 paos-local。Linux Rust 通过 221 项、忽略 6 项，其后 Rust 未变。一次构建等待台架锁释放后再启动。最终 Linux 序列、Dot 替补审核及 CI 见 #335。

## 2026-12-23 UTC · 121–130 · Save, renew, resume / 保存、续期、重开

[Plan / 计划](management/PLAN-121-130.md) · [ADR-048](spec/adr/ADR-048-renewal.md) · [Run / 复验](distribution/unified/PERSISTENCE.md) · [#324 · Integration and final checks / 集成与最终核验](https://github.com/JayM0826/PAOS/issues/324)

### 121–125 · Full

F6 commits one selected slot. F7 suspends or resumes Notes. A private Xvfb/Tk test on `3bdc916` saved and reopened synthetic text across two QEMU boots with two comparisons. Review found zero-task exits could strand data and scripted capture could read interactive notes. After separation in `e47f633`, a second two-boot test used 10 then 4 keys and matched the 800×600 frame with zero comparisons, grants or reports. Tests cover wrong identity, interrupted saves and simulated disk exhaustion. Storage is plaintext on private lab volumes. The host trial service only used isolated fixtures.

F6 保存当前槽，F7 停用或恢复便签。私有虚拟显示器通过 Tk 自动输入，首次双启动含两次比较。评审发现零任务退出无法续开，脚本可能截取交互便签。隔离检查点后再测两次启动，先后输入 10 键和 4 键，800×600 画面一致，无比较、授权或报告。错配身份、保存中断与模拟满盘均有测试。私有实验卷明文存储。宿主推理服务只用隔离样本。

### 126–130 · Paired renewal / 双端续期

Guest and firmware / 来宾与固件 `9149deebc901afcfa9460c1336b6893dcdc0ac03` · manifest / 清单 `cb1e6a50a316d58d3bcf416e4ce51e8558beb8b81fb9dd89fc46faad4fcb9b00`. Host / 宿主 `5bf327304732876b7721785047cca7ef764fcf2b` verified this unchanged image and repeated save → approved offline rotation → restart with two stable device IDs, both pins replaced, two reports, access off and five matching frames. 386 Linux unified tests passed. A separate stopped-pair fault after retirement at host `3bdc916` blocked launch and recovered both histories with explicit confirmation. Synthetic OpenSSL checks rejected both old leaves under the replacement CA.

宿主复核同一镜像后重跑保存、审批换证、重启。双端设备标识不变，两个卷摘要均更新，两份报告、授权关闭、五幅画面一致。Linux 统一系统测试 386 项通过。另在旧卷退役后注入中断，启动遭阻止，显式确认恢复双方历史。合成证书验证确认新 CA 拒绝两端旧证书。

On `9149dee`, smoke passed five frames and showcase passed ten. 21 launches including 20 cold restarts yielded 21 reports. Separate reconnect yielded two pairings and two reports. Combined restart/reconnect wall time 27m43s. Micro cold replacement ran separately. No hardware, 24 h continuity, live provider or formal CTS claim. The earlier mixed-source build check correctly failed. A matched rebuild passed.

同一来宾版本冒烟核对五帧、桌面演示十帧。21 次启动含 20 次冷重启，累计 21 份报告。独立重连两次配对、两份报告。重启和重连共 27 分 43 秒。Micro 冷替换另验。未验实机、24 小时连续性或线上推理，正式 CTS 仍未执行。早期源码与镜像混用被拒，统一构建后通过。

A further independent check reproduced a granted timeout exiting without revocation. Host `d76ccd9` now requests revocation on dashboard timeout, close and quit. All 36 runner tests passed. / 独立审核另复现授权超时未撤权即退出。宿主已在仪表盘超时、关窗和退出时请求撤权，运行器 36 项通过。

Eight workers assigned from 03:21 UTC, first integrated code at 03:28. Linux Rust 221 passed, six ignored. Cloud portable 183 passed, six ignored on `3bdc916`. First Cloud Python run had 91 passes, two failures and one error under a Git ancestor. Dot browser access unavailable. See #324 for independent substitutes, retests, CI and elapsed time.

03:21 UTC 起派发八项并行工作，03:28 首次集成。Linux Rust 通过 221 项、忽略 6 项，云端便携子集通过 183 项、忽略 6 项。云端首轮 Python 因临时目录上级为 Git 仓库，通过 91 项、失败 2 项、错误 1 项。Dot 浏览器入口不可用。独立替补、复验、CI 和耗时见 #324。

## 2026-12-23 UTC · 111–120 · Interactive Full desktop / 可交互 Full 桌面

[Eight workstreams / 分工](management/WORKSTREAMS.md) · [111–150 / 路线](management/ROAD-111-150.md) · [ADR-047](spec/adr/ADR-047-workspace.md) · [Reproduce / 复验](distribution/unified/INTERACTIVE.md) · [#313 · Final checks, CI and timing / 最终复核、CI 与耗时](https://github.com/JayM0826/PAOS/issues/313)

Virtual guest revision / 来宾受测提交 `eca630b21ed7227812e4f003629bfb300fb5f572` · manifest / 清单 `1c0b0555cb8a177f0c5c949861f0e36305ab9b7eb912290fd36cc0d902d77676`.
Later changes cover the host preview, CI frame checker and records. The guest, firmware, builder and launch code remain unchanged. / 后续仅涉及宿主预览、CI 画面检查与记录，来宾、固件、构建器及启动代码未变。

### 111–115 · 5/5 virtual deliveries / 五项仿真交付

[#314–318](https://github.com/JayM0826/PAOS/issues/314) · Full launches a keyboard workspace. Focus consumes typing, including command letters. Three RAM notes preserve cursor positions during navigation. The original dashboard remains available. Automated tests cover boundaries, panel loss and both display sizes. No arbitrary user files, installation or cross-reboot note persistence.

Full 可通过键盘打开桌面，应用截获文字输入及命令字母。三槽内存便签切换时保留光标，退出回原仪表盘。自动测试覆盖边界、显示丢失和两种画面尺寸。尚不提供任意文件访问、安装或跨重启便签留存。

### 116–120 · 5/5 virtual deliveries / 五项仿真交付

[#319–322](https://github.com/JayM0826/PAOS/issues/319) · #313 · Read recent reports, deterministic trends and device status. Discovery alone cannot establish trust. Micro has no direct live status in the UI. QEMU exercises all three profiles with pre-enrolled pairs, simulated keyboard input and an isolated classifier. No human or physical boot, no new long-duration claim, no live model. Formal CTS 0/118 executed, 0 physical devices tested at both checkpoints.

近期报告、规则趋势和设备观测已接入。发现不表示授信，界面没有 Micro 实时遥测。QEMU 三规格使用预登记配对、自动按键和隔离分类器。两组均未进行真人操作、实机启动、真实推理或新的耐久时长验收，正式 CTS 执行 0/118，实测设备 0 台。

| Debian 13 Linux / Linux 台架 | Result / 实测 |
| --- | --- |
| Smoke / 冒烟 | 145.938 s including build, 2 reports and 5 frame checks / 含构建，2 份报告、5 帧核验 |
| Showcase / 脚本演示 | 61.987 s, 1 task, 1 report, 21 captured frames. Checked 10 including exact Home, each typed prefix and the returned note / 1 项任务、1 份报告，采集 21 帧，核对其中 10 帧，含主页、逐字输入和返回后的便签 |
| Interactive / 模拟窗口输入 | Tk 8.6.16 on Xvfb, 91.228 s, 34 keys, 1 result, 2 denials, grant off at exit. The first harness reused timestamp zero on Esc and stopped. Preserved pending pair. New timestamps and fresh pair passed / 虚拟显示中自动输入 34 键，1 份结果、2 次拒绝，退出时已撤权。首次连续 Esc 时间戳相同被拦截，未决卷保留，改用独立时间戳与新配对通过 |
| Unified / 统一系统 | Python 3.13.5, 319/319 in 136.990 s. Rust full workspace 221 passed, 6 ignored, 0 failed. Formatting, locked build, Clippy, three TCG probes passed / 统一回归零跳过，Rust 工作区有 6 项忽略，三架构预检通过 |
| Private Cloud / 私有云 | Initial 9d60e8c portable 39.073 s, 183 Rust passed, 6 ignored, paos-local excluded. Python 64/64 in 0.515 s. Coverage overlaps Linux / 首轮短测部分覆盖，与 Linux 不累加 |

Dot browser state timed out twice. Independent replacement reviews found display loss, mixed snapshots, interactive budget exhaustion and forwarded X11 risks. Fixed and retested, with the local window limited to 100 comparisons and 200 inputs. Review results and the independent restart series are tracked on #313. / Dot 浏览器两次超时，由独立专项替补。已修复显示故障退出、混合快照、余额耗尽和 X11 转发风险，窗口限制 100 次比较及 200 次输入。复核、独立重启序列和主线结果见 #313。

### Assignment samples / 派工统计

Eight specialists assigned, maximum eight at once. Six first assignments with complete self-reported UTC endpoints (launcher 01:08:22–01:15:59, apps 01:09:12–01:11:03, visual 01:09:56–01:13:08, graphics 01:09:58–01:14:53, insights 01:10:09–01:12:27, devices 01:10:26–01:12:21) totaled 1308 assignment-seconds over 457 s. Average 2.86, six overlapped for 37 s and at least two for 341 s in this sample. Excludes notes, keyboard, subsequent reviews, Cloud and CI. No complete whole-cycle concurrency, CPU, memory peak, token or cache ratio data. Reused Cargo target. Follow-up work included independent review, display tests, roadmap and host preview.

上限八名，首轮分派八个专项。仅统计有完整自报起止的六项，457 秒内合计 1308 专项秒，平均 2.86 项在办，六项重叠 37 秒，至少两项重叠 341 秒。未计便签、键盘、后续复核、云端和 CI，不能外推全周期并发。复用 Cargo 目录，未完整采集 CPU、内存峰值、额度及缓存命中率。补派内容含独立审核、窗口验证、路线与本机预览。

## 2026-12-23 UTC · 106/110 · Fragmented fault regression / 分段故障应答回归

On `01814cf` both PR suites passed, but [push CI](https://github.com/JayM0826/PAOS/actions/runs/51201813307/job/158146497313) caught a split Micro FAULT reply during mismatched CPU test cleanup. Forced single-byte reads reproduced the failure. [Test fix](https://github.com/JayM0826/PAOS/commit/15a42589348e7bdd4b1ed223eb3d207be0d747a4) checks the exact suffix on the test tap and retains the surplus-byte check. 25 normal plus 25 fragmented cases passed in 8.677 s. Linux discovery initially skipped 17 without the CLI. With the tested CLI all 263 passed in 101.284 s, zero skips. Three CTS helper tests passed. No formal case ran. Relative to the long-run revision only one test and three records changed. Independent review confirmed unchanged image inputs, runtime and measurement tools.

旧候选两套 PR 检查通过，分支推送检查在错误 CPU 型号测试收尾时发现分段故障应答。强制逐字节读取复现。仅修改测试，精确验证剩余后缀，继续拒绝多余字节。正常和分段各 25 次均通过。Linux 初次未设命令行工具路径，跳过 17 项。指定受测工具后 263 项全部通过，另有 3 项 CTS 辅助测试通过，正式用例仍未运行。相对长测提交仅变更一份测试和三份交接记录，独立复核确认镜像输入、运行时及测量工具未变。

Initial overlap of at least two assignments ≥ 418 of 539 s (conservative bound, exact duration unknown). Previous candidate's [longest PR job](https://github.com/JayM0826/PAOS/actions/runs/51201821008) was x86_64 at 952 s. Final CI timings follow in [#303](https://github.com/JayM0826/PAOS/pull/303). / 首轮 539 秒内至少两项同时在办的保守下限为 418 秒，精确时长未知。上一候选最长 PR 作业为 x86_64，耗时 952 秒，最终耗时见合并记录。

## 2026-12-22 UTC · 101–110 · Continuity and recovery / 连续运行与恢复

[Integration and issues / 集成及任务](management/INTEGRATION-101-110.md) · [ADR-046](spec/adr/ADR-046-continuity.md) · [Reproduce / 复验](distribution/unified/README.md) · [Review and CI / 审核与验证](https://github.com/JayM0826/PAOS/pull/303)

Tested revision / 受测版本 `2e37bc275919718ecc1f456e424a3b6c5c362db6` · [Developer](https://github.com/JayM0826/PAOS/actions/runs/50991104479) 6/6 · [QEMU](https://github.com/JayM0826/PAOS/actions/runs/50991104489) 2/2.
Shared virtual build manifest / 共用仿真制品清单 SHA-256 `26bfbb757926392ac66583956217b24883107241518e3a865f08563803c0b836`.
Offline evidence / 离线证据 SHA-256 `cb42ae7f9fc9bc7221bd7d838eaa33ea4ae6b7179b16c7c7dbd50358492b2937`.

### 101–105 · 5/5 scoped targets integrated / 五项范围内目标均已集成

Full reports a fixed startup failure. On a separate injected build, a rating exception produced `ASSISTANT_EXIT_RATING` before READY, without a checkpoint. Host inspection preserved `pending_initial`. Host checks cover both stopped volumes, paired certificate lifetimes including the CA and PC bundle admission before enrollment. Edge requires fresh authority before display. Reconnect exercised two tasks and two pairings in 22.093 s, including offline rejection without replay.

Full 启动故障使用固定码。单独注入评级异常的镜像在就绪前返回 `ASSISTANT_EXIT_RATING`，未生成检查点。宿主保留首次未决状态，只读诊断停机双卷，核验双端和签发机构有效期及电脑制品准入。Edge 恢复连接须重新认证，显示前再校验。重连试验用时 22.093 秒，完成两项任务、两次配对，离线拒绝且无重放。

### 106–110 · 5/5 scoped targets integrated / 五项范围内目标均已集成

A Cortex-M3 QEMU restart probe used the pinned Micro firmware and a retained Edge indicator over simulated channels (0.310 s). A new handshake did not repeat SHOW. Full history navigation and worker/panel recovery used automated input, five frame checks, two tasks, two denials and two reports. Host checks bind every launch to the build and check both stopped pairs under locks. The continuity and agreement tools independently returned the same evidence digest.

Micro 使用固定固件在 Cortex-M3 仿真中冷重启，模拟通道保留 Edge 指示器状态，0.310 秒内验证重新握手未重复显示。Full 用自动输入和五帧核对验证历史翻阅及工作进程、面板恢复，完成两项任务、两次拒绝和两份报告。宿主逐次绑定启动制品，在锁内联验两组停机卷。连续性和联合核验返回相同证据摘要。

| Linux virtual trial / Linux 仿真 | Observed / 结果 |
| --- | --- |
| Smoke / 冒烟 | 87.285 s including build, release CLI 10.98 s / 含构建，发布模式命令行工具构建 10.98 秒 |
| Cold / 冷启动 | 1 initial + 20 restarts, 21 reports on one pair, four frame checks. Restart and reconnect sequence 1026.841 s / 同一对卷首次启动加 20 次重启，21 份报告，四帧检查。重启及重连序列共 1026.841 秒 |
| Interrupted / 中断 | Windows shutdown after 8/49 over 4201.631 s. Preserved pending pair, excluded from the result / Windows 关机中断，未决卷保留，未合并计时或重放 |
| Independent endurance / 独立长测 | Fresh pair, one boot, 49/49 tasks and 49 reports. First to last 28801.720 s ≥ 28800 s, maximum gap 612.741 s ≤ 720 s. Exit 0, PASS, both checkpoints matched / 全新卷对，一次启动，49 项全部完成并保存报告，时长和最大间隔达标，正常退出，双端检查点一致 |

Same launch and task counts as 96–100. Maximum gap fell from 648.391 to 612.741 s in these two runs. Workloads were uncontrolled. Authenticity unverified. Both checkpoints have partial system coverage, formal CTS 0/118 executed, physical tests 0 devices attempted. No credential renewal, 24 h trial, installation, power loss or live model claim. Inference used isolated doubles.

与第 96–100 批启动和任务数相同，两次观测的最大间隔缩短 35.650 秒，负载未受控，不能据此推断提速。证据来源真实性未独立验证。两组里程碑均为部分系统覆盖，正式 CTS 执行 0/118，实测设备 0 台。凭据续期、24 小时、安装、真实掉电及真实推理均待验，模型使用隔离替身。

### Verification and effort / 复核与效能

- Dot identified one P1 and two P2 findings. Dispatch after deadline, final lock coverage and outdated status were corrected. Light tests passed 7/7 twice (0.402 and 0.317 s). Cross-review also tightened pre-write UART checks and ambiguous action handling. / Dot 首轮发现一项 P1 和两项 P2，已修复超时派发、末次锁覆盖和过期说明。两轮轻测各通过 7/7。交叉复核补强串口写前检查及未决动作处理。
- Linux WSL2 Debian 13, Python 3.13.5, Rust 1.100.1, QEMU 10.0.13. Host 223/223, no skips. Rust 221 passed, 6 ignored, 0 failed. Formatting, locked build, Clippy and three TCG probes passed. / Linux 宿主 223 项全过，Rust 通过 221 项、忽略 6 项、失败 0 项，格式、锁定构建、静态检查及三项仿真预检通过。
- Private Cloud portable run 35.285 s, Python 7/7, Rust 183 passed, 6 ignored, paos-local excluded. After resolving Pillow, expanded checks passed 43/51 with 3 failures and 5 errors. Both temporary roots had a repository ancestor. Kept the volume exclusion. Same revision on Linux passed 51/51. Counts overlap. / 私有云短测部分覆盖。解决 Pillow 导入后，扩展测试仍有 3 失败、5 错误，临时目录祖先存在仓库标记，保留卷保护。Linux 同版同组 51 项全过，重合项不累加。
- Eight initial specialist assignments, self-reported UTC 06:07:40–06:16:39, 3341 assignment-seconds / 539 s = 6.20 average, peak eight for 293 s. Excludes review and follow-up. Cargo target reused. Exact CPU, memory, cache ratio and token costs unknown. / 首轮八项专项自报区间合计 3341 工作秒，539 秒内平均并发 6.20，八项重叠 293 秒。未计后续复核与补派。复用 Cargo 构建目录，CPU、内存、缓存命中率与额度消耗无精确数据。

## 2026-12-22 · [Engineering verification / 研发验证](management/QA.md)

[Review and final candidate / 审核与最终候选](https://github.com/JayM0826/PAOS/issues/300) · [ADR-045](spec/adr/ADR-045-verification.md)

At [`51a11cc`](https://github.com/JayM0826/PAOS/commit/51a11cce92533a610d37ca4426bf4434848c2d3b) Dot reported 7/7 offline service tests. The private Cloud setup ran 7/7, a qcow2 check and isolated x86 OVMF, ARM and AArch64 TCG probes. Its full Rust run reported 203 passed, 18 failed and 6 ignored. The mapped root owner fails the unchanged daemon directory checks. Setup and a restored instance are separate claims.

在 [`51a11cc`](https://github.com/JayM0826/PAOS/commit/51a11cce92533a610d37ca4426bf4434848c2d3b)，Dot 回报离线服务测试 7/7。私有云设置实例通过 7/7、qcow2 检查及隔离的 x86 OVMF、ARM 和 AArch64 TCG 探测。云端 Rust 全量复测 203 通过、18 失败、6 忽略，根目录映射属主不满足守护进程原有目录检查。设置实例与恢复实例分别记录。

[PR #301](https://github.com/JayM0826/PAOS/pull/301) records the full SHAs and independent findings. Cloud portable checks reported 183 passed and six ignored. The first candidate exposed missing Pillow in a Linux virtual environment before enrollment. A new attempt after restoring system package visibility passed. Dot requested changes to isolation, deadlines and evidence handling despite 7/7 light checks.

[PR #301](https://github.com/JayM0826/PAOS/pull/301) 记录完整提交与独立发现。云端可移植测试 183 通过、6 忽略。首个候选在配发前发现 Linux Python 虚拟环境缺少 Pillow。恢复系统包可见性后新建测试通过。Dot 轻测 7/7 通过，同时要求修正隔离、限时与证据处理。

The private Cloud setup also ran the [second candidate](https://github.com/JayM0826/PAOS/commit/5c8fe7f0daf2ccf99d7689d559ef999070da88a8) in portable mode. Python 7/7, Rust 183 passed with six ignored, qcow2 and three TCG prelaunch checks passed. Dot requested tighter deadline handling across process groups. See #300 for the final revision.

私有云设置实例在[第二个候选](https://github.com/JayM0826/PAOS/commit/5c8fe7f0daf2ccf99d7689d559ef999070da88a8)上实测可移植模式，Python 7/7，Rust 183 通过、6 忽略，qcow2 和三架构 TCG 预启动通过。Dot 要求加强跨进程组限时控制。最终版本见 #300。

Linux smoke on the baseline and reconnect at `d2ec152` used separate fresh pairs with the same manifest, two tasks and two reports per run. Linux Rust at `d2ec152` passed 221 with six ignored, including all 18 daemon cases passing. These short runs add no endurance hours or hardware claims. See #300 for the reviewed candidate and follow-up.

Linux 基线短测与 `d2ec152` 断网重连使用不同新卷对、相同制品清单，各完成两项任务并保存两份报告。Linux 在 `d2ec152` 的 Rust 测试 221 通过、6 忽略，含全部 18 项守护进程用例通过。本次短测不新增长测时长或实机结论。受审候选与后续结果见 #300。

## 2026-12-21 · v0.7 Alpha · 96–100 · Unified operation / 统一系统与持久运行

[96 · Unified builds / 统一构建](https://github.com/JayM0826/PAOS/issues/294) · [97 · Independent services / 系统服务](https://github.com/JayM0826/PAOS/issues/295) · [98 · Persistent identity and reports / 持久身份与报告](https://github.com/JayM0826/PAOS/issues/296) · [99 · Personal domain / 个人计算域](https://github.com/JayM0826/PAOS/issues/297) · [100 · Unified acceptance / 整机联验](https://github.com/JayM0826/PAOS/issues/298)

[Plan / 计划](management/INTEGRATION-96-100.md) · [Decision / 架构](spec/adr/ADR-044-unified.md) · [Run / 运行](distribution/unified/README.md) · [Review and CI / 审核与流水线](https://github.com/JayM0826/PAOS/issues/298)

**Local manifest / 本机清单** `286190592d8fb8858dad3c3528d3338f47779e35f2ea62bf1aaf9fa8b7e6ee2f`. The first and second builds were byte-identical with the same Core input. The host launcher gained stricter preflight and diagnostics after staging the images. The eight-hour process kept its original launcher throughout.

在相同核心输入下两次构建逐字节一致。制品冻结后宿主启动器加强了前置检查与诊断，八小时试验自始至终使用启动时的版本。

| Batch / 批次 | Observations in QEMU / 仿真实测 |
|---|---|
| 96 | Full and Edge use separate UEFI x86-64 images, 192 MiB each. Micro runs a 2,416 byte ARM ELF. / 两份独立 UEFI 镜像各 192 MiB，Micro 使用 2,416 字节的 ARM 固件。 |
| 97 | Two RAM boots with and without keyboard, 2 and 0 tasks, 6 frames checked and zero USB writes. Persistent mode restarted the panel and assistant independently. / 内存模式有键盘及无键盘启动分别执行 2 次与 0 次，核对 6 帧，虚拟 U 盘零写入。持久模式独立重启面板和助理。 |
| 98 | Initial boot plus 20 cold restarts on the same volumes. Every launch completed one task. Identity pins, checkpoint, 21 reports and both ledgers agreed. Four frames verified across the first restart. / 同一卷对首次启动加 20 次冷重启，每次完成一项任务。身份绑定、检查点、21 份报告与双端账本一致，跨首次重启核对 4 帧。 |
| 99 | Two comparisons and two denials around consent and revocation. After reboot the operator had to approve again. Another pair rejected a disconnected request and completed two comparisons around reconnection. / 授权与撤销前后共两次成功、两次拒绝，重启后重新确认。另一组在断联时拒绝请求，重连前后分别完成一次。 |
| 100 | 49 comparisons and reports in one uninterrupted session, first to last 28801.393 s, adjacent gaps 555.551–648.391 s. Both volumes audited after shutdown. / 未重启会话内完成 49 次比较并保存报告，首末相隔 28801.393 秒，相邻间隔 555.551–648.391 秒，关机后复核双卷。 |

**Failures and review / 故障及审核**

The first cold campaign stopped on boot 12, the second on boot 1. Both stopped before the assistant became ready after 285.31 and 353.861 s of total launcher time. The underlying exception was not retained. Preserve both pending pairs. A separate paced campaign with new volumes passed 21 launches on unchanged images. It waited at least four minutes between successful runs, avoiding scheduled endurance tasks and periods of low host throughput. Neither guest nor acceptance deadlines changed. Startup under contention remains a risk. The host now classifies these failures separately.

前两组在第 12 次和第 1 次启动时助理未就绪，整轮耗时分别为 285.31 和 353.861 秒。底层异常未保留，无法断定具体超时点。保留两组未决卷。新卷组沿用相同镜像，在成功后至少等待四分钟，错开长测任务与低吞吐时段，21 次启动全部通过。来宾与验收时限保持不变，资源争用下的启动可靠性仍需改进。宿主现可单独识别此类错误。

Review caught a stale dispatch when the display disappeared during re-evaluation. The corrected guard blocks the claim. Other fixes cover the private-directory boundary, locking and usage limits. Tests include interruptions at three write boundaries, concurrent access, missing state and single-bit corruption. No public raw logs or volumes. No physical activation or actual power cut. Credentials last one day, the harness accepts at most 32 boots per pair and the firmware trusts its private serial connection. No external model calls or quota usage were requested by this lab. Normal inference still prefers authorized online services within budget. Local needs hardware eligibility and opt-in.

独立审核发现复评中界面退出仍可能派发，已在领取前复查并回归。另修复私有目录边界、锁与额度检查。故障测试覆盖三个写入边界的进程中断、并发、卷丢失及单比特篡改。不公开原始日志或卷。未激活实机或真实断电。证书有效期一天，每对卷最多启动 32 次，固件信任专用串口。该实验未发起真实模型调用。常规推理仍优先使用外发获准且满足预算的线上服务，本地须硬件达标并显式选择。

An extended CI run exposed a fragmented Micro v2 greeting in the negative test. One-byte reads reproduced the old failure. The client rejects at the version byte. The test now accounts for the exact pending newline and still checks for any extra output. Forty firmware trials passed locally. Independent Micro review finished at 07:20:43 UTC. No firmware change.

扩展 CI 发现 Micro 旧版拒绝用例中的分段问题，单字节读取复现了原断言失败。客户端在版本号处拒绝，测试端现精确核对尚未读取的换行符，继续拒绝额外输出。40 次固件回归通过，07:20:43 UTC 完成独立复核。未更改固件。

**Measurements / 度量**

Rust 221 passed, 6 ignored, fmt and Clippy passed. Linux 547 passed on the final implementation. CTS tooling 25 passed on Windows. The [13 targeted checks](cts/UNIFIED.md) overlap the Linux suite, give partial evidence on four cases and do not change formal status. System 0/118, language 0/10 and physical 0/3 remain unqualified.

Rust 通过 221 项，按原配置忽略 6 项，格式及 Clippy 通过。最终实现的 Linux 回归通过 547 项，Windows CTS 工具测试通过 25 项。13 项定向检查与 Linux 回归有重叠，仅为四项用例提供局部证据。正式系统、语言、实机通过数仍为 0/118、0/10、0/3。

WSL, 8 logical CPUs, 12 GiB. Assembly 38.045 and 24.706 s. Cargo reported 56 fresh artifacts out of 61 in the measured build. During the repeat build ccache reported one hit from one cacheable invocation and two uncacheable calls. The 21 successful launches took 1,615.737 s excluding pauses, median 64.084 s, peak summed RSS 1,099.97 MiB. Time-weighted system CPU busy during these launches was 22.63%. In separate 15 s idle samples, QEMU Micro CPU time dropped from 15.01 to 0.00 s at 10 ms resolution with interrupt-driven sleep. No board power measurement.

WSL 分配 8 个逻辑处理器、12 GiB 内存。两次组装耗时 38.045 与 24.706 秒。Cargo 本次构建复用 56/61 个制品。复建期间 ccache 可缓存调用命中 1/1，另有 2 次不可缓存。21 次成功启动不含等待共 1,615.737 秒，中位 64.084 秒，会话合计 RSS 峰值 1,099.97 MiB，运行窗口内 WSL 整体 CPU 时间加权忙碌率 22.63%。独立的 15 秒空闲测试中，固件改用中断唤醒后，QEMU Micro 进程 CPU 时间从 15.01 秒降至 0.00 秒，分辨率 10 毫秒。未测量板级功耗。

### Engineering record · 2026-12-21 UTC / 研发记录

| Assignment / 分工 | Recorded windows / 已记录工作区间 | Review or follow-up / 复核与补派 |
|---|---|---|
| pc80 · image.sh, init.sh | 02:28:02–02:40:17 | RAM desktop, readonly boot / 内存与只读启动 |
| full80 · services.py | 02:28:19–02:34:48, 02:35:18–02:39:22 | Controller review / 控制器复核 |
| journal80 · storage, test_faults.py | 02:28:20–02:37:33, 02:40:07–02:44:01 | Crash boundaries / 中断测试 |
| trust80 · trust and guest review / 信任与来宾审核 | 02:28:26–02:36:54, 02:38:39–02:42:40 | Authorization after re-rating / 复评后授权 |
| guest80 · panel.py | 02:28:55–02:36:53 | Report page, consent / 报告与授权 |
| relay80 · network and audit review / 组网及审计复核 | 02:29:08–02:38:42, 02:40:13–02:43:26 | Transport, publication boundary / 传输及发布边界 |
| arm80 · build.py, cts/unified.py | 02:33:57–02:34:43, 02:36:26–02:37:34, 02:39:13–19, 02:39:41–42 | Build and test samples / 构建测试采样 |
| micro80 · micro/, indicator.py | 02:31:11–02:32:19, 02:34:12–02:36:50 | UART and idle sampling / 串口与空闲采样 |

In the 959 seconds from 02:28:02 through 02:44:01, recorded intervals totaled 4,496 assignment seconds. Two or more assignments overlapped for 907 seconds (94.6%). Peak 8 for 55 seconds, mean 4.69. This counts assignment windows including waits and handoffs, excludes the coordinator and omits unsampled intervals. Some specialist times are partial. Exact model computing time and the breakdown of waits are unknown. A separate read-only diagnosis by full80 ran at 03:17:12–03:18:19.

02:28:02 至 02:44:01 共 959 秒，已知派工时长合计 4,496 秒，至少两项重叠 907 秒（94.6%），峰值 8 项持续 55 秒，平均 4.69 项。区间包含等待和交接，不含主进程。部分专项只有采样区间，未采样时段、等待细分及模型实际计算时长未知。另于 03:17:12–03:18:19 补派 full80 独立只读诊断启动问题。

[Extended Linux run](https://github.com/JayM0826/PAOS/actions/runs/50750443302/job/156605908311) at `d4d4dd1` verified 21 independent launches, report continuity and a separate reconnect run. Six jobs passed in a 1,405 s span. The build used the CI toolchain. Do not attribute its run to the local manifest.

[独立 Linux 复验](https://github.com/JayM0826/PAOS/actions/runs/50750443302/job/156605908311) 在 `d4d4dd1` 完成 21 次独立启动、报告连续性核对及另一组断线重连。6 项作业全部通过，首项开始至末项结束共 1,405 秒。该环境使用 CI 工具链构建，单独计证。

## 2026-12-20 · 91–95 · Independent PC and persistent pair / 独立电脑与持久协作

[91 · Independent PC boot / 电脑独立启动](https://github.com/JayM0826/PAOS/issues/288) · [92 · Persistent pair / 跨进程持久卷](https://github.com/JayM0826/PAOS/issues/289) · [93 · Storage health / 存储核验与故障阻断](https://github.com/JayM0826/PAOS/issues/290) · [94 · Codex development adapter / Codex 研发联验](https://github.com/JayM0826/PAOS/issues/291) · [95 · Hardware and systems acceptance / 硬件适配与整机验收](https://github.com/JayM0826/PAOS/issues/292)

[Plan / 计划](management/INTEGRATION-91-95.md) · [Architecture / 架构](spec/adr/ADR-043-independent-boot.md) · [Review and CI / 审核与流水线](https://github.com/JayM0826/PAOS/issues/292)

| Experiment / 实验 | Observations / 结果 |
|---|---|
| [Full](distribution/standalone/IMAGE.md) | QEMU UEFI USB with and without a keyboard, 2 and 0 tasks, six pixel checks, zero USB writes. A third boot without a serial port also sampled and powered off. / 两次启动分别完成 2 和 0 个任务，六帧逐像素一致，USB 零写入。第三次去除串口仍能采样关机。 |
| [Full + Edge + Micro](distribution/resident/DURABLE.md) | Same two identities, 3 launcher processes, 1/0/0 new grants, 1/2/3 matched receipts. Timed launches took 169.406, 137.455 and 92.778 s. Micro starts fresh each round. / 同一对身份，三次启动只在首轮授权，双方回执累计至三条。Micro 每轮重新启动。 |
| [Storage / 存储](distribution/resident/INSPECT.md) | Two earlier trials failed before the first display acknowledgment and left dirty stores. Only the cold frame window changed from 15 to 60 s. Tests cover second-read substitution and uncertain final sync. / 两组早期试验在首帧确认前失败，未决卷保留。仅首帧等待从 15 秒调为 60 秒。覆盖二次读取变化与最终同步失败。 |
| [Boards / 板级](hardware/bench/README.md) | Pi 3B extracted kernel, DTB and initramfs in QEMU. ESP32-S3 firmware in esp-emu, 18 boots and three status checkpoints. No real firmware boot claim. / 树莓派提取载荷仿真，ESP 固件仿真 18 次启动及三个状态检查点。未验证实机固件引导。 |

One authorized Codex CLI turn exited successfully but the first parser rejected the response. Its raw output was discarded. Scores, token usage and cost remain unknown. The revised parser has only offline evidence. Do not retry without new approval.

一次获准的 Codex CLI 调用正常退出，首版解析器未接受回执，原始输出已丢弃。得分、词元和费用均未知。修订后的解析器只通过离线验证，未经新授权不得重试。

Rust checks passed with 221 tests and six ignored. The standalone PC uses volatile memory. Persistence belongs to a separate x86-64 guest experiment with private host files. Formal CTS and language evaluations remain not_run.

Rust 通过 221 项，忽略 6 项。独立电脑仅使用易失内存。持久化在另一个 x86-64 来宾实验中通过私有宿主文件完成。正式 CTS 与语言评估仍未运行。

## 2026-12-20 · 86–90 · A resident system across three profiles / 三规格常驻系统

[86 · Resident boot / 常驻运行](https://github.com/JayM0826/PAOS/issues/282) · [87 · Reopen identity and Core / 身份与核心恢复](https://github.com/JayM0826/PAOS/issues/283) · [88 · Repeated trusted collaboration / 持续可信协同](https://github.com/JayM0826/PAOS/issues/284) · [89 · Bounded model service / 受控推理服务](https://github.com/JayM0826/PAOS/issues/285) · [90 · Interactive joint acceptance / 交互联验](https://github.com/JayM0826/PAOS/issues/286)

[Plan / 计划](management/INTEGRATION-86-90.md) · [ADR-042](spec/adr/ADR-042-resident.md) · [Reproduce / 复现](distribution/resident/README.md) · [Product / 产品提交](https://github.com/JayM0826/PAOS/commit/2489b65df81a6bd1185fae9f263ceede6d83e069) · [Product CI / 构建核查](https://github.com/JayM0826/PAOS/actions/runs/50638507290) · [Final review and main CI / 审核与主线](https://github.com/JayM0826/PAOS/issues/286)

| Question / 问题 | Evidence / 证据 |
|---|---|
| What can I try? / 能试用什么 | Grant a repeated memory comparison, inspect the result, restart the assistant or panel, revoke and try again. / 授权重复内存比较、查看结果、重启助理或界面，撤销后再次尝试。 |
| What runs inside PAOS? / 系统内部运行什么 | Two UEFI Linux guests own discovery, mutual TLS, operator controls, authorization, separate Rust Core stores and feedback from a Cortex-M3. The host launches machines and drives acceptance. / 两台 UEFI Linux 来宾负责发现、双向认证、操作控制、授权、独立 Rust 核心存储和 Cortex-M3 反馈。宿主负责启动与验收。 |
| How do we know? / 如何验证 | [Serial replay checks](distribution/resident/EVIDENCE.md) and [19 pixel comparisons](distribution/resident/PANEL.md), separate budget and failure tests. / 离线核对串口序列、19 张逐像素画面，另测预算及故障。 |

| Target / 目标 | Implemented / 实现 | Integrated / 接入 | Observed / 实测 |
|---|---|---|---|
| 86 | [Resident controller / 常驻控制](distribution/resident/guest.py) | Full, Edge, Micro | Shared image, separate firmware, worker fault and panel restart, clean stop / 共享镜像、独立固件、工作进程故障、显示重启、有序停机 |
| 87 | [Identity and Core / 身份与核心](distribution/resident/CORE.md) | Full + Edge volumes / 双卷 | One approval, two distinct identities stable for 11 boots, 11 tasks. Ambiguous dispatch blocks on reopen in host tests. / 一次确认，两份标识在 11 轮启动中保持独立稳定，完成 11 次。宿主测试复核未决阻断。 |
| 88 | [Discovery and transport / 发现与传输](distribution/resident/NETWORK.md) | Private NIC + UART / 隔离网卡与串口 | Two commits separated by an offline error and a fresh request, 19.100 s apart. / 断网报错后重新发起，两次完成间隔 19.100 秒。 |
| 89 | [Assistant / 助理](distribution/resident/ASSISTANT.md) | Full worker / 桌面工作进程 | Six rating samples, 320 simulated micro-USD reserved per task, 50 settled. Two worker starts and two tasks left 9,300 of 10,000. / 六个评级样例，每笔预留 320、结算 50 模拟微美元。两次启动与两次任务后余额 9,300。 |
| 90 | [Joint acceptance / 联验](distribution/resident/RUN.md) | Same two artifacts / 同组产物 | 8 pages and one approval view, 100 consecutive tasks spanning 1800.866 s, 10 cold restarts in a separate run. / 8 个页面与独立授权页，连续 100 次任务跨越 1800.866 秒，另测 10 次冷重启。 |

Scoped implementation 5/5, integration 5/5, agreed virtual checks 5/5. Four trial modes, 14 rounds, 115 completed tasks. Two expected denials and one offline error are excluded from successes. Physical qualification 0/3. Formal CTS 0/118 and language evaluations 0/10 remain not_run.

限定范围内实现、接入及约定仿真验证各 5/5。四项联验共 14 轮，115 次完成。两次预期拒绝和一次离线错误未计入成功。实机 0/3，正式 CTS 0/118，语言评估 0/10，均未执行。

**Local evidence / 本地证据** · Debian 13.5, Linux guest 6.12.122, QEMU 10.0.13. Verified image inputs against committed guest source. These SHA-256 digests identify the local pair. CI rebuilds with its own pinned dependencies. / 本地镜像输入已与提交的来宾源码比对。以下摘要标识本次本地产物，CI 按独立锁定环境重建。

```text
ae2a10470642287db8566e4ab8613d2cf6469f242cb400a3d81fe6a0c5ffc9da  paos-live-x86_64.img
9dbb976a088672623a8fcfa28f4c4a86ed9ffbe759c6ea64b7cb4b92a6b9e996  indicator.elf
```

**Efficiency / 效能** · One coordinator, eight parallel specialists and agent cross-review. Continuous mode off. 8 logical CPUs, 12 GiB. Existing kernel and Cargo target reused. Cache hit ratio, tokens and cost unmeasured. Runner wall seconds and sampled process-group peak RSS in MiB follow. These overlap and must not be added for total elapsed time.

主进程直接管理，八个并行专项交叉复核，关闭持续模式。八个逻辑处理器、12 GiB。复用内核与 Cargo 缓存。命中率、令牌和费用未测。下表为运行器实测时间和进程组采样峰值。部分任务并行，耗时不可直接累加。

| Run / 任务 | Wall s / 秒 | Peak RSS MiB / 内存峰值 | WSL busy / 全环境繁忙 |
|---|---:|---:|---:|
| Image / 镜像 | 35.837 | 78.61 | 26.82% |
| Resident 98/98 / 新增测试 | 53.288 | 122.68 | 56.86% |
| Rust format, build, tests and Clippy / Rust 检查 | 77.800 | 808.87 | 66.51% |
| Smoke / 交互 | 108.144 | 1131.45 | 57.23% |
| Reconnect / 断线 | 121.374 | 1121.60 | 47.07% |
| Reboot / 重启 | 602.944 | 1122.82 | 43.66% |
| Soak / 长测 | 1955.940 | 1189.34 | 31.07% |

Rust 221 passed, 6 ignored. Prior suites 381 passed across inference, Assistant, Fabric, Continuity and Core lab. Link 5/5, 13 emulator starts with the original two architectures. CI repeats smoke and pixel checks. The local prebuilt kit repeated smoke in 79.804 s.

Rust 221 项通过、6 项忽略。推理、助理、Fabric、连续性和核心实验历史回归 381 项通过。原双架构 Link 五场景通过，共 13 台次仿真启动。CI 复跑交互与像素验证。本地预构建包独立重跑交互耗时 79.804 秒。

**Corrections / 修复** · Review found possible volume reinitialization, an expiring discovery lease interrupting a valid TLS session, repeated approval swallowing a revoke key and a truncated final serial line. Retested after correcting all four. During an earlier concurrent cold launch, two desktops failed before readiness and one missed its display. Two monitored attempts measured 92.31% and 89.72% WSL busy. Error details were incomplete. We added bounded diagnostics and staggered cold starts, keeping the entire timed run. The CPU correlation does not establish a unique cause.

复核修复状态卷误初始化、发现过期中断已认证连接、重复确认吞掉撤销键、忽略末尾不完整串口事件，并逐项复验。先前三组同时冷启动时，两台桌面在就绪前报错，另一次显示失败。两组采样的全环境繁忙率为 92.31% 与 89.72%。原始异常信息不完整。补充限定诊断并错峰启动后重新执行全时长测试，不能据负载相关性确定唯一根因。

**Limits / 边界** · Both large profiles are x86-64. The launcher owns disposable volumes. TLS enrollment is separate from local label rotation. The Micro UART has no independent authentication. The isolated HTTPS substitute accepts one declared intent. No external calls, physical installation, host power-loss evidence or release.

两种较大规格均使用 x86-64。启动器管理临时卷。本机标识轮换与 TLS 配发分离。Micro 串口没有独立认证。隔离 HTTPS 替身仅验证一种声明意图。没有外发、实机安装、宿主掉电证据或发版。

## 2026-12-20 · 81–85 · Physical candidates and native guest networking / 实机候选和来宾原生网络

[81 · Full](https://github.com/JayM0826/PAOS/issues/276) · [82 · Edge + Micro](https://github.com/JayM0826/PAOS/issues/277) · [83 · Identity / 身份](https://github.com/JayM0826/PAOS/issues/278) · [84 · Network / 网络](https://github.com/JayM0826/PAOS/issues/279) · [85 · Acceptance / 验收](https://github.com/JayM0826/PAOS/issues/280)

[Plan / 计划](management/INTEGRATION-81-85.md) · [Decision / 决策](spec/adr/ADR-041-link.md) · [Bench / 台架](hardware/bench/README.md) · [Guest link / 来宾网络](distribution/link/README.md)

[Base / 起点](https://github.com/JayM0826/PAOS/commit/577b08276516a64d25380f0ba1a9b6095bdccc55) · [Checkpoint / 交接基线](https://github.com/JayM0826/PAOS/commit/7421a035f36865f54004f033553f045257393c45) · [Final checks / 最终复验](https://github.com/JayM0826/PAOS/issues/280) · Pre-alpha · G1 + partial G3/G4/G6.

| Question / 问题 | Evidence / 证据 |
|---|---|
| What can I try? / 能试用什么 | Boot the PC observer, exercise keyboard controls and inspect a verified network transcript. / 启动电脑观察器、操作键盘并查看经校验的网络轨迹。 |
| What runs inside PAOS? / 哪些逻辑进入来宾 | Full and Edge run TCP and mutual TLS inside separate Linux kernels. Only an authorized read starts Micro over a private UART. / Full 与 Edge 各自运行 Linux 网络栈和双向 TLS，仅通过授权的读取会启动串口连接的 Micro。 |
| Physical passes / 实机通过 | 0. The owner selected emulation and bench preparation. No media writes or physical boots. / 零。按本轮范围完成仿真与台架准备，未写物理介质、未启动实机。 |

**Bench** · The PC observer disabled Linux networking and block devices. Late keyboard arrival reproduced a failure on the previous candidate. Delaying the read-only device filesystem mount until after input enumeration restored the controls. The Pi volume passed byte readback and a direct boot using extracted inputs, bypassing firmware. Two reviewers checked the matching vendor files against signed Debian metadata. No Pi firmware was committed. An ESP32-S3 emulator performed eight starts, including five expected denials and two matching reads after creation. A persistent public handle cannot prove key possession.

**台架** · PC 观察器关闭 Linux 网络与块设备。旧候选在键盘延迟到达时可复现失效，改为先等待输入枚举、再只读挂载设备文件系统后恢复。树莓派通过卷回读和提取内核直启，未经过厂商引导。两名 Agent 分别按 Debian 签名元数据核验配套文件，厂商二进制未入库。ESP32-S3 仿真 8 次启动，含 5 次预期拒绝、创建后两次标记匹配。持久标记不能证明密钥持有。

**Link** · [CI](https://github.com/JayM0826/PAOS/actions/runs/50628189262). Two independent CLI processes reopened the enrolled pair. Four five-scenario runs matched exactly across 52 guest boots and 136 status events. A write attempt and stale identity each failed before Micro started. Refreshing both role images restored reads. Terminal revocation prevented both exports. This is one fixed operation in an isolated network, separate from the signed task journal. No general RPC, remote discovery, real actuator or model call.

**网络** · 两次独立命令重开同一身份域。四轮五场景验证共 52 次来宾启动、136 条状态事件，轨迹逐项一致。越权写入和旧身份均在启动 Micro 前被拒。刷新双端镜像后读取恢复。撤销后禁止双端继续导出。仅在隔离网络执行固定读取，独立于签名任务日志，无通用 RPC、远程发现、实物执行器或模型调用。

**Review** · Pi and identity agents rejected nested credential paths and distinguished uncertain publication from a pre-write error. Integration tests require an explicit revoked-store exception. Guest and TLS agents reviewed role isolation and permissions. Micro and Pi checked each other's image evidence. Identity and PC rechecked the observer. Static link failures exposed missing compression libraries. Added six verified OpenSSL and compression packages for two architectures. Prior tests were rerun with the required CLI and sodium paths. Two checkout locations initially produced different guest programs. Remapping source paths in diagnostic strings gave identical outputs on the same toolchain.

**审核** · 树莓派与身份专项复核后拒绝凭据路径嵌套，区分发布后状态不明与写入前失败。集成验收仅接受明确的撤销异常。来宾与 TLS 相互检查角色和权限。Micro 与树莓派交叉复验镜像，身份与 PC 复核观察器。静态链接暴露缺失的压缩库，补齐两种架构共六份固定摘要依赖。旧测试补配 CLI 与 sodium 路径后复跑。不同源码目录最初生成不同的来宾程序，规范化诊断字符串中的目录后，同一工具链两处构建逐字节一致。

**Measurements** · Eight specialists. Linux lab, 8 logical CPUs and 12 GiB. Five compiler jobs. Initial kernel rebuild from prior objects 1,248 s. Warm rebuild 11.551 s with identical outputs. Link tests 49/49, board tests 30/30, prior autonomy and RTOS tests 56/56. Local Rust 221 passed and six skipped. Before source path normalization, one exercise took 25.526 s. Three concurrent repeats took 37.937–38.432 s each. Per-agent active overlap and compiler hit rate unavailable. Final CI timings on #280. CTS 0/118, language trials 0/10.

**效能** · 八个专项，Linux 8 逻辑核、12 GiB，五路内核编译。复用旧对象首次改配重编 1,248 秒，热缓存重建 11.551 秒，结果逐字节一致。网络测试 49/49，板级测试 30/30，原自治与 RTOS 测试 56/56。Rust 本地通过 221 项，跳过 6 项。规范化源码路径前单轮联验 25.526 秒，三轮并发复验各 37.937–38.432 秒。未采集 Agent 活跃重叠和编译缓存命中率。最终 CI 计时见任务 280。CTS 0/118、语言评估 0/10。

## 2026-12-20 · 76–80 · Board probes and autonomy / 板级探测与自治

[76 · Full / 只读 PC 探测](https://github.com/JayM0826/PAOS/issues/270) · [77 · Edge and Micro / 板级启动](https://github.com/JayM0826/PAOS/issues/271) · [78 · Delegation / 可信委托](https://github.com/JayM0826/PAOS/issues/272) · [79 · Edge recovery / 持久自治](https://github.com/JayM0826/PAOS/issues/273) · [80 · Joint acceptance / 三规格联验](https://github.com/JayM0826/PAOS/issues/274)

[Development start / 研发起点](https://github.com/JayM0826/PAOS/commit/54d6787164e8aa9b7a89f5a3f2511d6059bac1bf) · [Checkpoint baseline / 交接基线](https://github.com/JayM0826/PAOS/commit/4da89c343ade984a90662cf7dbf520b3d928c5e1) · [Final review and CI / 最终评审与复验](https://github.com/JayM0826/PAOS/issues/274) · G1, partial G3/G4/G6 · Pre-alpha.

| Question / 问题 | Result and boundary / 结果与边界 |
|---|---|
| What can the user test? / 用户可验证什么 | Observe controller classes, restart an accepted task and withhold the acknowledgment to see an uncertain result blocked. / 观察控制器类别，重启已接受任务，扣留执行确认后核验未决任务被阻断。 |
| What runs inside each guest? / 进入了哪些来宾 | Full validates local authority and signs. Edge verifies, persists a phase and restricts replay. Micro supplies a simulated reading and acknowledgment. The board probes run independently. / Full 核对本地授权并签名。Edge 验签、保存阶段并限制重放。Micro 模拟采样和回执。板级探测分开运行。 |
| Physical passes / 实机通过数 | 0. Only the host inventory was observed on actual equipment. No PAOS boot on physical hardware. / 零。实际设备上只读预检宿主硬件类别，未实机启动 PAOS。 |

[Board rehearsals / 板级实测](https://github.com/JayM0826/PAOS/actions/runs/50622153128) · [RTOS jobs / 固件验证](https://github.com/JayM0826/PAOS/actions/runs/50621559432) · [Signed recovery / 签名恢复](https://github.com/JayM0826/PAOS/actions/runs/50622356001) · [Protocol / 协议](spec/adr/ADR-040-autonomy.md)

**Measured scope** · 3/3 emulated profile roles. The PC diagnostic exercises virtual USB, framebuffer and controller classes. The Pi 3B kernel and device tree boot a probe and the prior Edge service. Two ESP32-S3 RTOS probes pass in emulation. The separate q35, virt and Cortex-M3 experiment records 13 boots, three forced Edge stops and 66 events. The lost-acknowledgment and normal cases use independent copies of one stopped state. The result is a single simulated task, with no claim of remote network trust or physical power-loss tolerance.

**实测范围** · 3/3 仿真规格。PC 诊断验证虚拟 USB、帧缓冲与控制器类别。树莓派 3B 内核和设备树分别启动探测程序与原 Edge 服务。ESP32-S3 两套 RTOS 探测在仿真中通过。独立的 q35、virt、Cortex-M3 联验记录 13 次启动、3 次强制停止 Edge 和 66 条事件。丢失确认与正常执行分支分别使用同一停机状态的独立副本。结果限单项模拟任务，远程网络信任与实物掉电仍待验。

**Review** · Independent agents reproduced an accepted early protocol line before the Micro ready banner and a cached result served after a mid-session disk change. Fixed both with regression tests. Journal provisioning now requires an owner-only directory. Cross-checks rejected 48 mismatched combinations of identities, journal keys and state. The Windows preflight emitted only fixed categories, without a hardware identifier. No device activation.

**审核** · 独立 Agent 复现 Micro 就绪前误收协议行，以及磁盘在运行中被改动后仍能查询缓存结果。两处均已修复并补回归测试。初始化日志要求仅所有者可访问的目录。交叉检查拒绝 48 组身份、日志密钥与状态错配。Windows 预检只输出固定类别，无设备标识，未激活实机。

**Efficiency** · Eight specialist roles, three PC and four Pi compiler jobs. A Linux pass of 68 checks took 68.187 s with 98.99% lab CPU busy during concurrent compilation. Prior Triad tests passed 45/45 and PC, Forge and Indicator passed 247/247. The first repeated autonomous run took 129.015 s after 12.131 s setup, with 362.43 MiB peak sampled process-group RSS. Final timings and checks on #274. Per-agent active overlap, token cost and per-run compiler cache hit rate unknown. Formal CTS 0/118, language evaluations 0/10.

**效能** · 八个专项，PC 三路、树莓派四路编译。并行编译期间 Linux 68 项检查耗时 68.187 秒，实验环境 CPU 忙碌比例 98.99%。旧三规格测试 45/45，PC、Forge 与 Indicator 回归 247/247。重复联验首轮准备 12.131 秒、执行 129.015 秒，进程组采样 RSS 峰值 362.43 MiB。最终记录见任务 274。未获得 Agent 独立活跃重叠、令牌费用与单轮编译缓存命中率。正式 CTS 0/118，语言评估 0/10。

## 2026-12-20 · 71–75 · Independent boots / 三规格独立启动

### Checkpoint after integration / 集成后交接

[Product revision / 产品提交](https://github.com/JayM0826/PAOS/commit/2030957b7d1328b0b3c86158496a06ca320d3d6a) · [PR #268](https://github.com/JayM0826/PAOS/pull/268) · [Boot](https://github.com/JayM0826/PAOS/actions/runs/50609934260) · [RTOS](https://github.com/JayM0826/PAOS/actions/runs/50609934256) · [Core](https://github.com/JayM0826/PAOS/actions/runs/50609934340)

The reviewed and merged trees match. All 16 PR checks passed. Local measurements cover eight specialist roles, six parallel Linux compilation jobs and three repeated seven-boot runs (23.120, 19.613, 21.669 seconds, median 21.669). The same 37 events appeared in each, in the unpacked bundle and in a fifth run from merged main. All 47 profile tests also passed on that revision. The seven files from individual builds matched their integrated versions byte for byte. A changed image, a rewritten manifest under the original digest and unexpected files were rejected.

受审与合并文件树一致，PR 通过 16 项检查。八个专项分工，Linux 内核六路编译。三轮七次启动联验分别耗时 23.120、19.613、21.669 秒，中位数 21.669 秒。解压包复跑和合并主线第五轮均得到相同的 37 条事件，主线本地复跑 47 项专项测试全部通过。三种规格单独构建的七个文件均与集成版逐字节相同。篡改镜像、在原摘要约束下重写清单或夹带额外文件均被拒绝。

Two assembly runs with a shared object cache took 19.884 and 10.088 seconds with identical files. This excludes kernel compilation. The lab cache snapshot showed 1,010 hits in 3,418 cacheable calls across sessions. Per-batch cache rate, exact agent overlap, tokens and cost were not measured. The initial strict handover check rejected the pre-development baseline after the squash merge. Pin the merged product before changing only these three checkpoint records.

共用对象缓存的两次组装分别用时 19.884、10.088 秒，文件相同，均不含内核首次编译。实验环境累计 3,418 次可缓存调用中命中 1,010 次，含其他会话。本轮独立命中率、Agent 精确重叠时间、令牌和费用未计量。首次严格交接检查拒绝了压缩合并前的研发起点，改用已合并产品作为基线，此后只更新三份交接记录。

[71 · Build three profiles / 统一构建](https://github.com/JayM0826/PAOS/issues/263) · [72 · Board support / 板级适配](https://github.com/JayM0826/PAOS/issues/264) · [73 · Independent runtimes / 独立运行](https://github.com/JayM0826/PAOS/issues/265) · [74 · Offline delegation / 离线委托](https://github.com/JayM0826/PAOS/issues/266) · [75 · Boot and reconcile / 联合启动与回执](https://github.com/JayM0826/PAOS/issues/267)

[Baseline / 基线](https://github.com/JayM0826/PAOS/commit/76d0379b2d3474efcf2ffb7eb4cbb4d3d79724b6) · [Source builds and seven boots / 源码构建与七次启动](https://github.com/JayM0826/PAOS/actions/runs/50607738426) · [Dual RTOS / 双 RTOS](https://github.com/JayM0826/PAOS/actions/runs/50607738431) · G1, partial G3/G4 · Pre-alpha.

| Delivery question / 交付三问 | Evidence and boundary / 证据与边界 |
|---|---|
| What can the user do now? / 用户新增能力 | Build a selected profile or all three. Power down the delegator and retrieve the result on a fresh boot. / 单选或同时构建三种规格。委托端关机，在新一次启动中取回结果。 |
| What entered the images? / 哪些能力已入镜像 | Linux 6.12.122 from source, UEFI x86-64 Full with local Core, ARM64 Edge with a fixed controller and Cortex-M3 Micro firmware. One retained RAM receipt at Edge. / 源码编译两种 Linux 6.12.122，UEFI x86-64 Full 运行本地 Core，ARM64 Edge 运行专用控制器，Cortex-M3 Micro 独立固件提供模拟能力。Edge 在内存保留一条回执。 |
| Which physical devices passed? / 哪些实机通过 | Zero, `not_run`. UART relay in QEMU. ESP32-S3 backends tested separately in emulation. / 实机为零。QEMU 串口中继，ESP32-S3 两种后端单独仿真。 |

[Plan / 分工](management/INTEGRATION-71-75.md) · [How to reproduce / 如何复现](distribution/triad/README.md) · [ADR-039](spec/adr/ADR-039-triad.md) · [Final measurements, PR and main / 最终计量、合并与主线](https://github.com/JayM0826/PAOS/issues/267)

**Integration checkpoint** · At `fbf154e`, the Linux build and boot workflow took 469 seconds including provisioning. The relay recorded 37 events in 11.688 seconds across three denial boots and four success-path boots. Micro returned 12 lux, Edge used a threshold of 30, Full fetched the confirmed result. The separate RTOS workflow took 147 seconds. The two workflows overlapped. These timings do not predict device startup.

**集成检查点** · `fbf154e` 的 Linux 构建与启动工作流含准备时间 469 秒。中继用时 11.688 秒，记录 37 个事件，含三次拒绝路径冷启动和四次正常路径启动。Micro 返回 12 勒克斯，Edge 按阈值 30 判断，Full 查询到已确认结果。双 RTOS 独立工作流用时 147 秒。两组工作流重叠运行，用时不能推断实机开机速度。

**Review and retest** · Separate agent reviews covered serial framing, display evidence, image verification, boot, shutdown and CI. [Initial firmware CI](https://github.com/JayM0826/PAOS/actions/runs/50607010319) exposed west arguments and an ESP-IDF cache permission problem. [First kernel link](https://github.com/JayM0826/PAOS/actions/runs/50607238895) required IPv4 symbols. Fixes also reject partial UART lines and false poweroffs and lock the kernel cache. A refusal test inherited a busy cache and now uses a private directory. At `672f165`, all 47 local Triad tests passed, including five viewer checks. The unchanged historical suites passed 492 tests after correcting the discovery commands. Offline Cargo passed 221 and ignored six fixture-only tests. The Rust run took 153.094 seconds with 89.81% average lab CPU busy and 803.49 MiB peak sampled process-tree RSS. Other compilers were active.

**审核与复验** · 独立 Agent 复查串口帧、显示证据、镜像校验、启动、关机与 CI。首次固件检查暴露 west 参数和 ESP-IDF 缓存权限问题，首次内核链接缺少 IPv4 符号。修复后同时拒绝残缺串口行、误判关机，内核缓存增加互斥。拒绝测试曾继承正在使用的缓存，已改为私有目录。`672f165` 本地三规格 47 项全过，含查看器 5 项。更正历史测试发现命令后，六套历史回归共 492 项通过。离线 Cargo 通过 221 项，跳过需专用环境的 6 项。Rust 测试用时 153.094 秒，期间实验环境 CPU 平均忙碌 89.81%，测试进程组采样峰值 RSS 为 803.49 MiB，同期有编译任务。

## 2026-12-20 · 66–70 · Durable identity and recovery / 持久身份与恢复

[66 · Identity / 身份](https://github.com/JayM0826/PAOS/issues/257) · [67 · Device trust / 设备信任](https://github.com/JayM0826/PAOS/issues/258) · [68 · Isolated worker / 隔离服务](https://github.com/JayM0826/PAOS/issues/259) · [69 · Storage / 存储](https://github.com/JayM0826/PAOS/issues/260) · [70 · Recovery and main CI / 恢复与主线](https://github.com/JayM0826/PAOS/issues/261)

[Baseline / 基线](https://github.com/JayM0826/PAOS/commit/a735bdfc8a6d31450e43dcbb9695d24df4144853) · [Reproduce / 复现](https://github.com/JayM0826/PAOS/blob/a735bdfc8a6d31450e43dcbb9695d24df4144853/distribution/continuity/README.md) · [ADR-038](spec/adr/ADR-038-continuity.md) · G1, partial G3/G4/G6 · Pre-alpha.

Five coordinated packages cover local authority, a fixed Linux worker and two boot scenarios. Stop at 70. Do not resume dispatch until uncertain work is reconciled. Production user enrollment, key custody and active failover remain open.

五个工作包覆盖本地授权、固定 Linux 服务和两种启动场景。第 70 批结束后停止。未决任务须先对账再处理。生产用户登记、密钥保管和可写故障切换仍待推进。

| Delivery question / 交付三问 | Evidence and boundary / 证据与边界 |
|---|---|
| What can the user do now? / 用户新增能力 | Rotate a user or device credential, suspend and retire a device, supervise a restricted measurement and inspect a prior receipt without restoring execution rights. / 可轮换用户或设备凭证、暂停与退役设备、监管受限测量服务，恢复历史回执时不恢复旧执行权。 |
| What entered the image? / 哪些能力已入镜像 | The optional UEFI image boots Core v2. Desktop observes the authenticated peer certificates and checks the enrollment anchor and recorded identities offline. User certificate admission, the isolated worker and archive tooling are separate Linux tests. / 选配 UEFI 镜像启动 v2 核心。桌面记录经过认证的对端证书，离线核对登记锚点和身份记录。用户证书准入、隔离服务与归档工具在 Linux 单独验证。 |
| Which physical devices passed? / 哪些实机通过 | Zero nominated or exercised, `not_run`. Virtual USB, three x86 guests and emulated Micro only. / 指定及实测均为零。仅虚拟 U 盘、三台 x86 来宾与仿真 Micro。 |

### Verification and limits / 验证与边界

[Plan / 计划](management/INTEGRATION-66-70.md) · [Identity / 身份](docs/IDENTITY.md) · [Store upgrade / 升级](docs/CORE-UPGRADE.md) · [Recovery / 恢复](docs/RESTART.md) · [Guest / 来宾](distribution/assistant/CORE.md) · [Partial case mapping / 局部用例追踪](docs/TRACEABILITY.md)

| Package / 工作包 | Observation / 实测 |
|---|---|
| 66 · 67 | The Linux lab used private TLS 1.3 socket pairs with separate test identities. User rotation reached epoch 2. Suspension, resumption and device rotation reached epoch 4. A prior certificate and a stale grant could not authorize new work. The operator controls both endpoints. / Linux 私有套接字使用双向 TLS 1.3，双方为独立测试身份。用户轮换到第 2 代，设备暂停、恢复和轮换到第 4 代。旧凭据和旧授权均失效。两端由同一受信操作者控制。 |
| 68 | A fixed x86-64 child filtered its own system calls before consuming input. Kernel tests denied file, socket and wrong-pipe operations. Timeout and crash paths reaped the child. The executable, loader and local operator are trusted. No arbitrary code admission. / x86-64 固定服务子进程读取输入前限制系统调用，实测拒绝文件、网络及错误管道访问，超时与崩溃后回收进程。信任程序、加载器与操作者，未开放任意程序接入。 |
| 69 | A batch 65 CLI created a real v1 fixture. Wrong owner and implicit upgrade refused. Explicit upgrade kept the completed result 7, changed RUNNING to UNKNOWN and retained 40 of 100 units. DDL fault injection rolled back recovery. A digest-checked archive permitted historical reads only. Plaintext, offline, private Linux storage up to 16 MiB for archives. / 第 65 批程序生成真实 v1 样本。错误域及隐式升级被拒绝。显式升级保留结果 7，运行中转为未知，100 单位保留 40。建表故障注入验证恢复整体回滚。归档校验后仅可读历史，限 Linux 私有存储离线明文归档，最大 16 MiB。 |
| 70 | After a median of 17, another task lost the Core process after recording a started hold. A quiescent recovery interrupted one task, revoked one grant and stopped one service. The second pass changed nothing. A new authorized measurement returned 3. Restoring a pre-retirement archive left the live device retired. / 中位数 17 提交后，另一项任务在登记已开始的预留后被强停。静止恢复中断一项任务、撤销一份授权、停止一个服务。二次恢复无变化。新授权测量返回 3。恢复退役前的归档并未激活已退役设备。 |

| QEMU boot / 仿真启动 | Available KiB, Desktop · Edge · Server / 可用内存 | Result · Events · Frames / 结果、事件、画面 | Wall / 用时 | WSL busy · session peak RSS / 忙碌率与会话峰值 |
|---|---|---|---|---|
| Normal / 正常 | 542228 · 540320 · 555164 | Server · 34 · 4 | 105.312 s | 27.13% · 1536.08 MiB |
| Cut after commit / 提交后强停 | 536328 · 544728 · 551468 | Server · 32 · 3 | 119.228 s | 30.84% · 1528.77 MiB |

Each trial observed the admitted TLS peer leaves during dispatch, received ACK 1 NORMAL from the separate Micro firmware and recovered a committed recommendation offline. Six fixture evaluations and one classification spent 350 of 1,000 simulated units. Recovery denied replay. It checked the enrollment CA and recorded identity state without fresh peer authentication. The disposable disk and temporary enrollment cannot prove durable personal pairing or resistance to complete disk replacement.

各轮派发时观察已认证对端证书，独立 Micro 固件返回 ACK 1 NORMAL，离线恢复已提交的推荐，拒绝重放。六次固定应答评测和一次分类合计模拟支出 350，余额 650。恢复核对登记 CA 和已保存的身份状态，未重新连接认证对端。临时磁盘和登记无法证明长期个人配对或整盘替换防护。

- Local UEFI image / 本地镜像 · 192 MiB · SHA-256 `acdb18f5e9e5eda1fc71059f54ee93a0083edc7b2d9525f3dcc52b1b31dbb5cd`
- Headless Core CLI / 无屏程序 · SHA-256 `7de94d0260646d2562bbacfee21b8880fa0293de3cc021909442c4a73bcae1af`
- Minimal Micro / 精简固件 · SHA-256 `fe100247e052cadce57c7ca328798aaf15a5e006f9b789ad9510d9924b32a532`

### Engineering measurements and review / 研发效能与审核

- Direct lead coordination from 07:47 UTC. Eight concurrent specialist assignments at peak within a requested maximum of twelve. Identity, TLS, worker, supervisor, snapshot, restart, boot and architecture ran across five packages with follow-up reviews until approximately 08:03 UTC. The lead integrated schema, upgrade, demo and CI. Continuous mode and BatchRelay off. Tokens, model overlap and cost unavailable.
- 主进程 07:47 UTC 开始统筹。授权最多 12 个，环境与仓库限制下并发派工峰值 8 个，身份、TLS、工作进程、监管、快照、重启、启动和架构八项并行，含交叉审核及补派至约 08:03 UTC。主进程负责存储格式、升级、演示和 CI。未开启持续模式或 BatchRelay，令牌、精确推理重叠及成本未知。
- Independent reviews reproduced two errors. An old store with a reserved journal suffix could be mistaken for a sidecar. A cancelled command could leave an unread response for the next request. Reserved paths and conflicting legacy files are now rejected. Real SQLite crash journals still recover. Cancelled streams are invalidated. Regression tests also retain caller cancellation after cleanup failure.
- 交叉复核复现两处问题。使用日志后缀的旧库可能被误当附属文件，命令取消时的残留回复可能被误用。现拒绝保留名和旧库冲突，验证真实 SQLite 热日志仍能恢复。中断管道立即作废，清理失败时仍保留调用方取消信号。
- Initial build directory and Rust test mutability and lint failures were corrected. The first concurrent emulation stopped in the fixture inference phase before the planned cut. No unique cause established. Rebuilt and ran the final guest trials one at a time without changing timeouts, authorization or accounting. Local checks used Windows Python for schema validation because the WSL interpreter lacked jsonschema.
- 首次固件输出目录、Rust 测试可变性与严格检查问题均已修正。第一轮并发仿真在模拟推理阶段提前停止，根因未唯一确定。重建后顺序完成两轮来宾验证，未调整时限、授权或记账。WSL 缺少 jsonschema，规范验证使用已安装依赖的 Windows Python。
- WSL 8 vCPU and 12,709 MiB. Rust format, build, strict Clippy and tests took 75.403 s (40.22% busy, 1,312.02 MiB peak RSS). 221 passed including 52 general Core tests, six fixture-specific tests ignored locally. Isolated CLI 22.349 s. Two image builds using the same executable took 14.504 s and 8.667 s and matched byte for byte. Shared ccache snapshot 53/55 to 54/56 eligible hits, excluding Cargo. Busy percent covers the whole subsystem. RSS sums samples in a command session. Timings overlap.
- WSL 8 核、12,709 MiB。Rust 格式、构建、严格 Clippy 与测试 75.403 秒，忙碌率 40.22%，会话 RSS 峰值 1,312.02 MiB。通过 221 项，含通用 Core 52 项，本地忽略 6 项专用环境测试。隔离命令行构建 22.349 秒，同一可执行文件两次打包分别为 14.504、8.667 秒，逐字节一致。共享 ccache 采样命中 53/55 至 54/56，不含 Cargo。忙碌率为子系统全局值，RSS 为会话内采样总和，时间窗口有重叠。
- Continuity 51, assistant 106, Core lab 14, inference 121 passed. Six legacy labs passed 492 checks with two lanes in 161.131 s. Isolated continuity scenario 1.725 s. Bilingual, layout, policy, handover, 22 CTS runner checks and nine partial observations verified. All 118 formal CTS and ten language evaluations remain `not_run`. No external inference, spending, signing, release or hardware activation.
- 连续性 51、助理 106、核心实验 14、推理 121 项通过。既有六组实验双路回归 492 项通过，用时 161.131 秒。隔离连续性演示 1.725 秒。双语、布局、策略、交接、22 项 CTS 工具测试和 9 项局部观测均已核查。118 项正式 CTS 和 10 项语言评估保持未运行。未调用外部模型、付费、签名、发行或激活硬件。

## 2026-12-20 · 61–65 · General Core phase one / 通用 Core 第一阶段

[61 · API / 接口](https://github.com/JayM0826/PAOS/issues/251) · [62 · Registry / 登记](https://github.com/JayM0826/PAOS/issues/252) · [63 · Scheduling / 调度](https://github.com/JayM0826/PAOS/issues/253) · [64 · Recovery / 恢复](https://github.com/JayM0826/PAOS/issues/254) · [65 · Image and main CI / 镜像与主线](https://github.com/JayM0826/PAOS/issues/255)

[Baseline / 基线](https://github.com/JayM0826/PAOS/commit/3ee5443a18841dc48123441eaa33e1367078de6b) · [Guide / 接口](https://github.com/JayM0826/PAOS/blob/3ee5443a18841dc48123441eaa33e1367078de6b/docs/GENERAL-CORE.md) · [ADR-037](spec/adr/ADR-037-general-core.md) · G1 with G2/G3/G6 · Pre-alpha.

All five work packages address the twelve checks in §22.1 within the trusted Linux and QEMU reference configurations. The roadmap still requires persistent identities, stronger isolation and hardware verification. Stop at 65.

五个工作包按架构 §22.1 十二项标准在受信 Linux 和 QEMU 参考配置内验收。长期身份、更强隔离与实机验证仍待推进。止于第 65 批。

| Delivery question / 交付三问 | Evidence and boundary / 证据与边界 |
|---|---|
| What can the user do now? / 用户新增能力 | Start an empty domain, authorize multiple services for a task, execute independent tasks concurrently, resume an event subscription and inspect retained holds without a display or model. / 可从空白域为一项任务授权多个服务、并行处理不同任务、续读事件并检查未结预留，无须屏幕或模型。 |
| What entered the image? / 哪些能力已入镜像 | The optional UEFI image runs the headless Rust CLI on Desktop, Server and Edge. The desktop commits a six-step task and recovers it through Core. Each peer checks its own grants. Micro runs a separate minimal ELF. PC Live stays offline. / 选配 UEFI 镜像的三个角色均运行无屏 Rust 程序，桌面通过 Core 提交并恢复六步任务，对端单独验权。Micro 使用独立精简固件。默认 PC Live 保持离线。 |
| Which physical devices passed? / 哪些实机通过 | None nominated, none tested. The USB and four devices are emulated. Hardware remains `not_run`. / 指定与实测均为零。U 盘和四台设备均为仿真，实机未运行。 |

### Evidence for §22.1 / 十二项标准的证据

[Scope / 范围](management/INTEGRATION-46-65.md) · [Mapping / 逐项追踪](docs/TRACEABILITY.md) · [Local / 本地](distribution/corelab/ACCEPTANCE.md) · [Guest / 来宾](distribution/assistant/CORE.md) · [Profiles / 运行规格](distribution/corelab/PROFILES.md). The tested executable tree matches the baseline. The last change to the guest guide describes the durability boundary. Use each CI build's own digests.

受测程序与基线一致，最后一次文档更新说明了提交持久性边界。各次 CI 构建请使用各自摘要核验。

| Batch · criteria / 批次与标准 | Observation / 实测 |
|---|---|
| 61 · 1, 10 | Empty store, owner binding, duplicate create denied. Isolated build with no UI assets. Deterministic execution without a model or peer. / 空库重开与域绑定，拒绝覆盖。独立构建无界面资源，无模型与对端也能处理确定性任务。 |
| 62 · 2, 5 | Dynamic users and devices, capability lookup, wrong deployment and revoked grants denied. A trusted local operator supplies identity. / 动态登记用户、设备、能力并查询。错误部署和撤权均拒绝。身份由受信本地操作者提供。 |
| 63 · 3, 4, 7 | Overlapping handlers, bounded workers, ordered steps, priority and FIFO, event rollback and cursor recovery. Two competing clients produced one successful claim. / 处理器并行、并发上限、多步顺序、优先级与同级先进先出、事件回滚与游标恢复。双客户端竞争只有一次领取成功。 |
| 64 · 6, 8, 9 | Trusted handler failure, recovery and uninstall. One reservation won a race. After a client kill, 30 settled, 60 held and 10 available. Twenty final runs agreed on 59 events, three completed, two cancelled and two uncertain tasks. / 受信处理器故障、恢复和卸载。争抢预算仅一次成功。终止客户端后已结 30、保留 60、可用 10。最终 20 轮均为 59 个事件，任务完成 3、取消 2、未知 2。 |
| 65 · 11, 12 | Two independent enrollments and offline recovery boots. Full and Edge consulted local Rust instances. Cortex-M3 acknowledged over UART. A separate replay tested swapped grants, repeated completion and incorrect firmware commands. / 两次独立登记并离线恢复。Full 与 Edge 查询各自的 Rust 核心。Cortex-M3 通过串口回执。另行回放验证错配授权、重复执行和固件错误命令。 |

- UEFI image / 镜像 · 192 MiB · SHA-256 `232091f2a54b5192dd92c361e3ff70a8a5cc9d6700e0e4c0672d7103cb80197b`
- Headless CLI / 无屏程序 · SHA-256 `50ff2b61e2dd28126d890cc3e6429b5cd1fec067f9d88de40a3466039de4327c`
- Minimal Cortex-M3 / 精简固件 · SHA-256 `fe100247e052cadce57c7ca328798aaf15a5e006f9b789ad9510d9924b32a532`

| Boot / 启动 | Available KiB, Desktop · Edge · Server / 可用内存 | Receipt / 回执 | Events · Frames / 事件与画面 | Wall / 耗时 | WSL busy · session RSS peak / 子系统忙碌率与会话 RSS 峰值 |
|---|---|---|---|---|---|
| Normal / 正常 | 546804 · 541948 · 556448 | NORMAL · Server | 34 · 4 | 247.287 s | 66.89% · 1535.48 MiB |
| After commit, before display / 提交后显示前强停 | 547956 · 536560 · 552432 | NORMAL · Server | 32 · 3 | 133.988 s | 48.16% · 1548.43 MiB |

Each trial used six evaluations and one classification on a guest loopback HTTPS fixture. Each spent 350 of 1,000 simulated micro-USD. The desktop recovered 650 and the original receipt offline, refusing replay. No readings went to the classifier. Online models normally require approval for destination and data, with budget. Local inference requires measured capacity and explicit selection. Neither real inference nor physical USB boot was tested.

两轮各在来宾回环 HTTPS 固定应答上做六次评测和一次分类，模拟消耗 350 微美元。桌面离线恢复原回执和余额 650，拒绝重放。分类器未收到设备读数。常规线上模型须经目的地、数据授权并满足预算，本机推理须实测达标且主动选择。真实模型与实物 U 盘启动均未测试。

### Review and engineering measurements / 审核与研发效能

- Direct coordination from 06:32 UTC. Eight concurrent assignments under a ceiling of twelve, limited to eight by the workspace. Registry, tasks, scheduler and service host, ledger, guest, profiles, black-box tests and architecture worked across five packages. Assignment window approximately 06:34–06:52 UTC including follow-up reviews. The lead owned store, events, CLI, integration, CI and handover. No exact model overlap, tokens or cost available. No BatchRelay, continuous mode or paid requests.
- 06:32 UTC 开始主进程统筹，授权上限 12，按环境上限并发派工 8 个。登记、任务、调度与托管、账本、来宾、运行规格、黑盒测试、架构八个方向跨五批协作，含交叉审核和补派的派工窗口约 06:34–06:52 UTC。主进程负责存储、事件、命令行、集成、CI 与交接。精确推理重叠、令牌和费用未知。未启用 BatchRelay 或持续模式，无付费调用。
- Independent review caught a service-stop race, raw file closes releasing SQLite locks and lost reservation acknowledgments. A first QEMU run failed between peer calls. Refresh discovery before dispatch while preserving the original expiry and authorization. No blind retry. A second preflight failed on read-only recovery after a hard stop. Restored and checked SQLite EXTRA sync for rollback journal removal. The error alone did not uniquely establish the cause. Under overlapping boots a revised trial recovered the receipt and denied replay, then timed out displaying it (229.667 s total). A fresh enrollment on the same image passed without changing any timeout. Run these scenarios serially. Build fixes included a numeric binding and module ordering. The optional tool suite lacked jsonschema on Linux and was rerun on Windows with dependencies (165 passed, two skipped).
- 交叉审核发现服务停止竞态、裸文件关闭释放 SQLite 锁和预留应答丢失误判。首次仿真在远程调用间失败，改为派发前刷新发现记录，保留原有效期和授权，不盲目重发。另一次强停后只读恢复失败。恢复 SQLite EXTRA 目录同步并校验等级。错误信息不足以唯一确定根因，修订后多组并跑时一次已恢复回执并拒绝重放，随后画面超时，整轮用时 229.667 秒。同一镜像新登记后完整通过，未放宽时限。建议顺序运行两种场景。另修正数值绑定与模块排序。Linux 补充工具测试缺少 jsonschema，改在依赖齐全的 Windows 重跑，165 项通过，2 项跳过。
- WSL 8 vCPU, 12,709 MiB. Formatting, build, strict Clippy and Rust tests took 69.138 s (79.19% busy, 1,136.08 MiB peak session RSS), 207 passed including 38 system tests, six special fixture tests ignored locally. Isolated build 6.523 s. Image builds 10.259 and 28.740 s with identical bytes from the same CLI and inputs. Shared ccache snapshot 52/54 → 53/55 hits, excluding Cargo. CPU is system-wide per window. Concurrent work contributes. RSS sums sampled processes in that session.
- WSL 配置 8 核、12,709 MiB。格式、构建、严格 Clippy 与 Rust 测试共 69.138 秒，系统忙碌率 79.19%，会话 RSS 峰值 1,136.08 MiB。通过 207 项，含新核心 38 项，本地忽略 6 项专用环境测试。独立构建 6.523 秒。同一命令行程序与输入两次打包 10.259、28.740 秒，逐字节一致。共享 ccache 采样命中从 52/54 到 53/55，不含 Cargo。忙碌率含同期其他任务，会话 RSS 为进程采样之和。
- Linux tests passed across six existing suites (492, two lanes, 135.793 s), Core lab (14), assistant (101) and inference (121). Fabric's 89 are counted once. Twenty black-box repetitions took 61.643 s. Spec, layout, bilingual, handover and policy checks passed, with 22 CTS harness tests and nine partial case observations. All 118 formal CTS and ten language evaluations stay `not_run`.
- Linux 六组既有回归 492 项，双路用时 135.793 秒。核心实验 14 项、助理 101 项、推理 121 项通过。Fabric 的 89 项只计一次。黑盒复验 20 轮用时 61.643 秒。规范、布局、双语、交接和策略检查通过，另有 CTS 工具测试 22 项及 9 项局部观测。118 项正式 CTS 与 10 项语言评估保持未运行。

The operator is trusted, handlers run in process and subscription history has no pruning policy yet. Strict priority can starve lower priorities. Cancel stale queued tasks explicitly. Unknown effects need reconciliation. No public API listener, old database migration, persistent trust, real device activation, Alpha release or cross-device exactly-once guarantee.

信任本地操作者，服务在进程内运行，尚无订阅历史清理策略。严格优先级可能导致低优先级饥饿。失效排队任务须显式取消。未知结果待对账。本轮不提供公网监听、旧库迁移、持久信任、实机激活、Alpha 发行或跨设备恰好一次保证。

## 2026-12-20 · 56–60 · One task across two boots / 一项任务，两次启动

[56 · Confirmation / 确认](https://github.com/JayM0826/PAOS/issues/245) · [57 · State / 状态](https://github.com/JayM0826/PAOS/issues/246) · [58 · Admission / 准入](https://github.com/JayM0826/PAOS/issues/247) · [59 · Comparison / 比较](https://github.com/JayM0826/PAOS/issues/248) · [60 · Recovery and main CI / 恢复与主线](https://github.com/JayM0826/PAOS/issues/249)

[Baseline / 基线](https://github.com/JayM0826/PAOS/commit/44a08ee5b8b191512ab2d4754dbb462db0704459) · [Reproduce / 复现](https://github.com/JayM0826/PAOS/blob/44a08ee5b8b191512ab2d4754dbb462db0704459/distribution/assistant/README.md) · ADR-036 · G1/G2/G3/G4/G6. Pre-alpha. Five of five scoped packages implemented and integrated in one optional x86_64 QEMU image. The default PC image remains offline. Stop at 60. Batches 61–65 are planning only.

五个限定工作包已实现并在同一选配 x86_64 仿真镜像集成，仍为 Pre-alpha。默认 PC 镜像保持离线。到第 60 批交接即停，61–65 仅作规划。

| Delivery question / 交付三问 | Evidence and boundary / 证据与边界 |
|---|---|
| What can the user do now? / 用户新增能力 | Earlier guest checks and host inference were separate. Now the automated console confirms a comparison, gets a recommendation and recovers the same committed receipt after a cold boot. A pending task cannot be replayed. / 过去来宾检查与宿主推理分开。现可在仿真控制台确认比较、查看推荐，并在冷启动后取回相同的已提交回执。未决任务不得重发。 |
| What entered the image? / 哪些能力已入镜像 | The USB boots all three roles and the offline reader. The guest owns evaluation, selection, peer calls and the ledger. The lab supplies temporary enrollment, input and an anonymous state disk. Micro uses separate firmware. / 三种角色和离线恢复共用启动盘。来宾负责评测、选择、对端调用和记账。实验提供临时登记、模拟输入和匿名状态盘，Micro 另用固件。 |
| Which physical devices passed? / 哪些实机通过 | 0 tested, 0 nominated, `not_run`. Only QEMU was authorized. No physical USB, host power loss, persistent pairing or external model trial. / 实测 0 台，指定 0 台。仅授权仿真，未操作实物 U 盘，未验收宿主掉电、长期配对或外部模型。 |

### Measured results / 实测记录

[Executable change / 受测实现](https://github.com/JayM0826/PAOS/commit/ac0fe9fbb38d6e7f1bd0c92fbdb90cd1f37db51b) · [Decisions / 决策](spec/adr/ADR-036-boot-task.md) · [Partial coverage / 局部覆盖](docs/TRACEABILITY.md). The baseline adds documentation and a captured frame only. Source and system inputs are distinct. These digests identify local outputs. Check each CI artifact against its own manifest.

基线在受测实现上仅补文档和实测截图。下列摘要对应本机构建，CI 工件按随附清单独立核对。

- 192 MiB USB · SHA-256 `c997d7e40210fe07cb068cb00fc0169b296fd9ab02564456b16d389130270760`
- Cortex-M3 minimal ELF · SHA-256 `fe100247e052cadce57c7ca328798aaf15a5e006f9b789ad9510d9924b32a532`

| Trial / 实验 | Available KiB, Desktop · Edge · Server / 可用内存 | Receipt / 回执 | Events · Frames / 事件与画面 | Time / 耗时 | WSL busy · session RSS peak / 子系统忙碌率与会话 RSS 峰值 |
|---|---|---|---|---|---|
| `compare device memory` · clean / 正常 | 542200 · 533300 · 553528 | NORMAL · Server | 34 · 4 | 87.905 s | 28.84% · 1545.19 MiB |
| `show memory usage` · post-commit cut / 提交后强停 | 547208 · 537332 · 549748 | NORMAL · Server | 32 · 3 | 84.683 s | 25.18% · 1547.59 MiB |

Both trials used fresh enrollments and seven loopback HTTPS requests each. Six public probes and one approved classification consumed 350 of 1,000 simulated micro-USD. Neither trial sent memory readings to the classifier. No paid calls, real model quality claims, rerouting of workloads or local inference fallback. The second boot replayed the ext4 journal as needed, mounted the volume read-only and displayed the saved winner and 650 balance without a NIC or peer key. A new store denied replay. The runner releases the RAM volume on exit.

两轮各用全新登记，分别完成六次公开评测和一次获准分类，均为来宾内回环 HTTPS 固定应答。每轮模拟消耗 350 微美元，余额 650。未向分类器传输内存读数，未付费调用、评估真实模型质量、迁移工作负载或回退至本机模型。恢复时按需回放 ext4 日志，再以只读方式挂载，未接网卡或对端私钥即可查看原推荐及余额。新建存储对象也拒绝重放。实验驱动退出即释放内存盘。

### Engineering and review / 研发与评审

- One lead and eight simultaneous assignments at peak, continuous mode off. Initial allocation around 04:10 UTC covered boot, runner, display, input, state, inference, verification and rules. Cross-reviews and regression were reassigned from 04:14 to 04:27 UTC. No work past batch 60. Exact agent CPU time, token usage and cost are unknown. / 主进程统筹，子 Agent 并发派工峰值八个，关闭持续模式。约 UTC 04:10 分派镜像、驱动、显示、输入、存储、推理、核验和规则，04:14 至 04:27 轮转交叉审核与回归。子任务实际 CPU 时长、令牌和费用未知，未执行第 61 批。
- 8 WSL CPUs and 12,709 MiB total RAM. Headless CLI built in 27.766 s. Rust fmt, build, clippy and tests on unchanged sources took 51.827 s, 169 passed, 6 ignored. Shared ccache rose from 51/53 to 52/54 across those builds. Two image builds took 12.187 and 10.066 s with identical bytes. Busy time covers all WSL work. RSS sums samples in the measured session and may count shared pages more than once. / WSL 八核、总内存 12,709 MiB。无屏 CLI 构建 27.766 秒。未变更 Rust 的格式、构建、静态检查和测试耗时 51.827 秒，169 通过、6 忽略。并行构建期间共享 ccache 计数从 51/53 增至 52/54。两轮镜像构建 12.187 和 10.066 秒，字节一致。忙碌率涵盖整个子系统，按会话采样汇总的 RSS 可能重复统计共享页。
- Isolated Linux passed 82 assistant tests and 121 inference tests. Six historical suites passed 492 checks in 198.792 s with three lower-priority workers overlapping emulation. Rechecked all 89 Fabric cases on the final runner with its package-specific discovery command. Windows passed the static checks, 22 CTS tooling tests and nine partial intelligence replays. All 118 formal CTS and 10 language evaluations remain `not_run`. / 隔离 Linux 上助理测试 82 项、推理测试 121 项通过。六组历史回归 492 项通过，三路低优先级进程与仿真并行，耗时 198.792 秒。最终驱动按 Fabric 专用发现命令复验其 89 项。Windows 静态检查、22 项 CTS 工具测试及九项智能局部回放通过。118 项正式 CTS 及 10 项语言评估保持未运行。
- The first UEFI attempt stopped at the CPU-specific CRC32C module. The assistant profile now selects the generic implementation. Independent review found WAL recovery side files and impossible pressure labels. Reject both before display. Recheck task approval after TLS and reject extra guest log lines. Confirmed the new build in both scenarios. A classification receipt alone cannot complete a peer operation. A lost response leaves the task blocked. / 首次启动因处理器专用 CRC32C 模块失败，助理配置改用通用实现。独立评审发现 WAL 恢复副文件及不可能的压力分级，现已拒绝。TLS 握手后复核任务授权，额外来宾日志行也无法通过。修订镜像两种场景均已复验。分类回执不能代表跨机任务成功，丢失应答的任务保持阻塞。

## 2026-12-20 · 51–55 · Approved online routing / 经授权的线上优先调度

[51 · HTTPS](https://github.com/JayM0826/PAOS/issues/239) · [52 · CPU](https://github.com/JayM0826/PAOS/issues/240) · [53 · Ratings / 评价](https://github.com/JayM0826/PAOS/issues/241) · [54 · Ledger / 预算](https://github.com/JayM0826/PAOS/issues/242) · [55 · Integration and CI / 联验与主线](https://github.com/JayM0826/PAOS/issues/243)

[Source / 源码](https://github.com/JayM0826/PAOS/commit/fae85885e8312d4ce4b2030545ee730b6b18d5f6) · [Runbook / 复现](https://github.com/JayM0826/PAOS/blob/fae85885e8312d4ce4b2030545ee730b6b18d5f6/distribution/inference/README.md) · G3 · WP-033A/B · ADR-035. The new operator pilot exercises five linked targets in isolated Linux. Choose `online-first` for approved services. Use local inference only after opt-in and measured hardware admission. Keep the PC and guest boot paths offline. External inference and formal CTS remain unverified. Stop after 55.

隔离 Linux 中完成五个工作包的联验。经特定目的地授权后，线上服务是常规推理路径。硬件满足要求并单独选择后才可本地执行。现有 PC 和来宾启动路径保持离线。真实外部推理与正式 CTS 未验收。止于第 55 批。

### Evidence and limits / 实测与边界

- Scope / 范围 · 5/5 work packages integrated in the trusted Linux pilot. 0 live model requests in this trial. No guest rollout or nominated physical device. All 118 formal CTS and 10 language evaluations remain not_run. / 五个工作包均在受信 Linux 实验中集成。本轮按隔离范围验收，真实模型推理请求为零，未部署进来宾或指定实机。正式验收状态不变。
- [Test matrix / 验收矩阵](distribution/inference/ACCEPTANCE.md) · 121 inference tests passed in the isolated namespace. 22 CTS tooling tests and the clean intelligence replay passed separately. Rust fmt, build and clippy passed. Rust tests on unchanged sources passed 169 with six ignored. Historical baseline regression ran 492 checks across six concurrent suites in 96.793 s, none skipped. / 隔离环境通过 121 项推理测试，另通过 22 项 CTS 工具测试和干净提交的智能局部回放。Rust 格式、构建和静态检查通过，未改动的 Rust 源码测试 169 项通过、6 项忽略。六路并发基线回归 492 项全过，耗时 96.793 秒。
- Six runs / 六次复验 · Median 0.770 s for loopback only and 0.895 s with the optional Rust CPU route, three trials per mode. The six public evaluation samples and one task settled 300 + 50 of 1,000 simulated micro-USD. Zero extra sends after withdrawal or duplicate attempts. Bare labels granted no reads in the PC policy harness. / 纯回环与加测本地 CPU 各三轮，中位分别为 0.770 和 0.895 秒。六次评测和一次任务合计模拟扣减 350，余额 650。撤权与重放未增加调用，单独标签不能授予 PC 读取权限。
- Resources / 资源 · One lead and eight peak assignments, approximately 03:19–03:20 UTC first dispatch, reassigned for review. Eight WSL CPUs and 12,423 MiB visible RAM. During six runs the whole subsystem sampled 23.87–35.46% busy. Test session RSS peaked at 65.45 MiB. Rust build and verification took 242.974 s. Shared ccache stayed at 51 hits from 53 cacheable calls across the Rust checks. No inference about billable time. / 主进程直管八个并发专项任务，首轮约在 UTC 03:19–03:20 派发，后续交叉复核。WSL 可见八核和 12,423 MiB 内存。六轮演示期间全子系统忙碌率 23.87%–35.46%，测试会话 RSS 采样峰值 65.45 MiB。Rust 构建验证耗时 242.974 秒，期间 ccache 计数未变，无新增命中。
- Review / 审核 · Reproduced and fixed missing evaluation permission, revocation during durable start, mixed-mode repeat sends, malformed usage or headers, invalid hardware snapshots, inconsistent ledger totals, unconfirmed commits and the temporary mount alias. Preserve unknown holds and inspect the ledger before further action. / 已复现并修复独立评测权缺失、写入开始状态时撤权、跨模式重复调用、响应异常处理、硬件快照异常、账本总额异常、提交回执不明和临时目录软链问题。结果不明时保留预留，后续先对账。

## Batch 50 · Integrated checkpoint / 第 50 批主线交接

[PR #237](https://github.com/JayM0826/PAOS/pull/237) · [Integrated source / 已集成源码](https://github.com/JayM0826/PAOS/commit/00fa786820049357caceb09cb824b72917858eff) · [Branch CI](https://github.com/JayM0826/PAOS/actions/runs/50571215702) · [PR CI](https://github.com/JayM0826/PAOS/actions/runs/50571220123) · [Main CI / 主线验证](https://github.com/JayM0826/PAOS/actions/runs/50571996522) · [Final status / 最终状态](https://github.com/JayM0826/PAOS/issues/236)

The tested branch `5ff5653`, PR merge candidate `22a8cd2` and squash commit `00fa786` share the same tree `f23439949966f64dbd1751496ea45ec6c3a12a3a`. The squash preserved files without retaining the individual branch commits as ancestors. The strict resume check rejected that earlier baseline. Use the integrated commit for the handover. This checkpoint changes records only.

受测分支、PR 待合并版本与主线压缩提交的文件树一致。压缩合并保留了文件，原分支提交未成为主线祖先。严格交接检查拒绝旧基线，因此交接改用已集成的主线提交。本次仅更新记录。

Both revised pre-merge workflows passed all six jobs, including the disrupted run with 25 checked events. Local Linux passed 89 module tests, 403 distribution regressions and 15 runner tests. Two fresh guest runs on the revised observer passed (normal 38.610 s, interrupted 30.574 s). Separately enrolling Server in another group stopped guest authentication before dispatch. The unpacked lab kit passed the link-loss check without an external network. Follow the links above for exact main outcomes. No hardware activation or formal CTS decision. Stop at 50.

修订后的两条合并前流水线各六项作业均通过，含断网场景 25 条事件。Linux 本地通过模块测试 89 项、发行回归 403 项和测试器 15 项。更新观察程序后两次完整冷启动均通过，正常 38.610 秒，断网重连 30.574 秒。将服务器登记到不同设备组后，来宾在派发前拒绝认证。解压交付包后在无外网环境再次跑通断网场景。各主线结论以上方链接为准。未激活硬件或变更正式 CTS 状态，止于第 50 批。

## 2026-12-20 · Batches 46–50 · Isolated UEFI network / 同一镜像与隔离网络联验

[46 · Runtime / 运行时](https://github.com/JayM0826/PAOS/issues/232) · [47 · Image / 镜像](https://github.com/JayM0826/PAOS/issues/233) · [48 · Discovery / 发现](https://github.com/JayM0826/PAOS/issues/234) · [49 · Admission / 准入](https://github.com/JayM0826/PAOS/issues/235) · [50 · Results and main CI / 联验及主线 CI](https://github.com/JayM0826/PAOS/issues/236)

[Plan / 路线](https://github.com/JayM0826/PAOS/blob/main/management/INTEGRATION-46-65.md) · [Reproduce / 复现](https://github.com/JayM0826/PAOS/blob/main/distribution/fabric/RUN.md) · ADR-034 · G1/G2/G3/G5/G6 · WP-011/013/021/033B/053/060/061 · implementation / 实现 `252a25cf85`.

Three x86_64 guests boot the same read-only USB disk. The operator approves one temporary group. Guest Ethernet carries discovery and authenticated service calls. Desktop requests one memory check, the CLI verifies the local route and Edge returns the indicator receipt. A new viewer renders the result. The normal and link-loss runs agreed across 23 and 25 application events respectively. The test also checks three UEFI starts, role addresses, clean exits and the pixels of both frames.

三台 x86_64 来宾从同一只读 U 盘镜像启动。操作者批准本轮临时设备组，来宾经以太网发现并认证调用。桌面发起一次内存检查，CLI 核验本地路由，Edge 返回指示器回执，新面板显示结果。正常和断网重连场景分别核对 23、25 条应用事件，另验三次 UEFI 启动、角色地址、正常退出及两帧面板像素。

No physical activation, persistent trust, real inference or interrupted-task recovery. All 118 system CTS cases and 10 language evaluations remain `not_run`. Planning ends at 65. Implementation stops at 50.

未激活实机，未验收持久信任、真实推理或执行中断恢复。118 项正式 CTS 及 10 项语言评估仍为 `not_run`。路线至第 65 批，实施止于第 50 批。

### Integrated verification follow-up / 集成复验补充

[Branch CI](https://github.com/JayM0826/PAOS/actions/runs/50570287110) passed. [PR attempt](https://github.com/JayM0826/PAOS/actions/runs/50570321514) on the same tree ended with an unclassified ValueError. This run did not retain the guest evidence needed to attribute the failure. Distinguish capture, event and final display checks, keep bounded failure evidence and resample the display only. The panel, USB, ordering and receipt criteria remain exact. The revised suite adds two tests for display refresh and a permanently wrong frame. The image and firmware inputs did not change. [Final verification](https://github.com/JayM0826/PAOS/issues/236).

分支 CI 通过，同一文件树的首次 PR 验证在末尾报 ValueError，缺少联验记录，无法确认根因。现已区分画面捕获、事件核对与最终像素检查，保留有限失败证据，仅允许重新取帧。面板、USB、事件次序与回执验收标准不变。增加延迟刷新与错误画面持续不变两项测试，镜像和固件输入均未修改。最终复验见任务 #236。

### Verification and handoff / 验证与交接

The lead integrated five dependent packages in one reviewed change so the disk never reaches main without its runtime, enrollment and tests. Separate tracking records link the baseline `e1d5f55` to 46 `c92300a`, 47 `b4bc2b2`, 48 `19a6ac4`, 49 `3da54e6`, 50 `1ccfb1b` and the port correction `252a25c`. Test the assembled tree. Intermediate commits are not standalone deliverables.

主进程将五个相互依赖的工作包放在同一变更中评审合并，避免只把镜像入口合入主线却缺少运行时、登记或测试。各批独立跟踪，基线与分项提交见上。验收针对组合后的文件树，中间提交不单独交付。

- **People and time / 分工与时间** · Five packages, peak eight specialists and one lead. Concurrent assignments covered image, discovery, trust, runner, task execution, panel, planning and independent evidence. Cross-review covered the boot and key boundary, private Ethernet, command budget, negative tests and CI. Roughly 02:03–02:24 UTC from first assignments through the first passing pair, with all eight assigned together around 02:05–02:07. These are assignment windows, not CPU time. No continuous mode or BatchRelay. Cost and token use unknown. / 五个工作包，主协调外峰值八个专项 Agent，负责镜像、发现、信任、联验、任务、面板、路线和独立取证。启动与密钥、隔离网络、调用额度、拒绝路径和 CI 均有交叉审核。上述 UTC 时间为首轮双场景通过前的近似派工区间，不能换算计算耗时。未用持续模式或 BatchRelay，费用与令牌数未知。
- **Build / 构建** · Non-root WSL Linux x86_64, 8 vCPUs, 12 GiB RAM, Debian guest kernel 6.12.122, Python 3.13.5, QEMU 10.0.13. Same local CLI as the reviewed headless baseline, default build epoch. Two builds in 7.55 s and 15.99 s under different loads, byte-identical 192 MiB disk and manifests, nine hashes rechecked. Disk SHA-256 `8cc2581aae5a34afe28df1ab812ab04c8732d44ba7f9a354f98d3f99e957233e`. Minimal Micro ELF `fe100247e052cadce57c7ca328798aaf15a5e006f9b789ad9510d9924b32a532`. Shared ccache counters moved from 32/34 to 43/45 cacheable hits/calls. No speedup inference. / WSL 普通用户使用既有无屏基线程序与默认构建纪元。不同并发负载下两次构建，镜像和清单逐字节一致，复核九项摘要。缓存为共享计数器，不能据此推算提速。
- **Normal / 正常** · 60.777 s, 563340/726560 KiB available, `ACK 1 NORMAL`. **Link interruption / 断网** · 48.685 s, 559272/726560 KiB, `ACK 1 NORMAL`. WSL CPU busy 35.96% and 35.66% during the two runs. Sampled peak sum of QEMU RSS 1338 and 1322 MiB at 0.5 s intervals. The disrupted scenario resumes on rediscovery, the control waits out its observation window. / 两轮依次实测可用内存和回执。CPU 为 WSL 整体忙碌率，内存为每半秒采样的 QEMU 常驻集总和峰值。断网场景在重新发现后即推进，正常场景等完整观察窗口。
- **Checks / 检查** · `python3 -B -m unittest discover -s distribution/fabric` 87 passed before the capture follow-up. `python3 -B distribution/local/verify.py -j 4 --fail-on-skip --json` 403 passed, 98.417 s on the development snapshot. 15 local runner tests passed. Rust workspace 169 passed, six ignored locally. Formatting, build and Clippy passed. See #236 for the integrated CI. / 补充画面测试前新增模块 87 项通过，开发阶段五组回归 403 项及本地测试器 15 项通过。Rust 工作区通过 169 项，本地忽略 6 项，格式、构建和 Clippy 通过。集成 CI 以 #236 为准。
- **Corrections / 修复** · Fixed fw_cfg role and length checks. A missing private key halted boot before services. An earlier firmware stall led to USB-only boot and disabled PXE. Firmware wrote 278 bytes to the second console. A later intermittent ACK mismatch remained unexplained after draining. Replaced that path with a named virtio port, verified by name across controller numbering. Stale PTY tests were replaced with private character-device checks. Unknown outcomes never triggered a second SHOW. / 修正固件配置角色与长度读取，缺私钥时服务启动前关机。一次固件停滞后指定仅 USB 启动并关闭 PXE。第二串口出现 278 字节启动数据，清空后仍有一次回执异常，未证实具体根因。改用按名称绑定的专用 virtio 端口，按真实控制器编号查找。更新旧伪终端测试，验证字符设备和私有权限，结果未知不重复显示。

## 2026-12-19 · Batch 45 · Schedule across four emulated peers / 四机发现、信任与调度联验

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/226) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060 · REQ-004/006/009/017/024/097–098/102 · ADR-033 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/MESH-41-45.md)

Local WSL Linux built the roles with a locally compiled headless CLI. Four QEMU guests completed the gateway exchange. The final integration test selected B with 634192 versus 632932 available KiB, verified ACK 1 NORMAL and replayed all 26 events. All 403 distribution cases passed in 57.945 s. The 15 runner tests passed separately. / 本地 Linux 使用本机编译的无屏核心构建角色，四机完成网关协作。最终集成测试中 B 可用 634192 KiB，高于 A 的 632932 KiB，B 获选。确认回执 ACK 1 NORMAL，复核 26 条事件。403 项发行测试 57.945 秒通过。另有 15 项运行器测试通过。

Implementation / 实现 `ae9d475c11`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/226). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项 CTS 与 10 项语言评估未运行。

## 2026-12-19 · Batch 44 · Resource-aware one-shot placement / 智能资源选择与单次派发

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/225) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060 · REQ-006/017/018/024/097–098/102 · ADR-033 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/MESH-41-45.md)

Local Linux passed all 39 mesh tests including 17 scheduler cases. Paired C server fixtures and actual gateway TLS switched the winner after reversing available capacity. Intelligence scores are fixed lab fixtures. No paid service or network request. / 本地 Linux 通过全部 39 项测试，含 17 项调度用例。两个 C 服务进程配合真实网关 TLS，在反转可用容量样本后切换目标。智能评分采用固定实验样本，无付费服务或外部请求。

Implementation / 实现 `b38252f922`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/225). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项 CTS 与 10 项语言评估未运行。

## 2026-12-19 · Batch 43 · Mutual TLS between local gateways / 本地网关双向认证

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/224) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060 · REQ-004/009/022–024 · ADR-033 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/MESH-41-45.md)

Linux passed 22 discovery and gateway tests with warnings as errors. Windows passed 12 transport tests. The isolated builder now explicitly supplies OpenSSL. Both gateways verify identities using temporary credentials. Physical guests and their serial segments remain unauthenticated. / 本地 Linux 以警告作错误通过 22 项发现与网关测试，Windows 通过 12 项传输测试。构建器显式安装 OpenSSL，网关双向核对临时凭据。物理设备和串口段尚未认证。

Implementation / 实现 `3af7308a11`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/224). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项 CTS 与 10 项语言评估未运行。

## 2026-12-19 · Batch 42 · Discover live peers and server capacity / 自动发现与容量采集

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/223) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060 · REQ-004/009/022–024 · ADR-033 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/MESH-41-45.md)

Local Linux passed 10 discovery and 9 guest tests and rebuilt the roles. Two simultaneous QEMU servers reported 633408 and 633412 available KiB to a registry in reverse slot order and shut down idle. The original headless and Micro checks still pass. / 本地 Linux 通过 10 项发现及 9 项来宾测试并重建角色。并发启动两台 QEMU 服务器，按反向槽位次序登记，实测可用内存分别为 633408 和 633412 KiB，随后均空闲关机。原无屏及 Micro 验证仍通过。

Implementation / 实现 `6382a0f81c`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/223). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项 CTS 与 10 项语言评估未运行。

## 2026-12-19 · Batch 41 · Parallel Linux verification / 本地 Linux 并行验证

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/222) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060 · REQ-005/006/091–093 · ADR-033 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/MESH-41-45.md)

Debian 13 on local WSL 2 ran 331 tests in four workers in 59.624 s without skips. All 15 runner tests passed. Two lab runs built three Linux roles and a trimmed Cortex-M image using a verified batch 40 headless CLI. Edge and Server booted, and ARM confirmed both statuses. Final run took 17.944 s. / 本地 WSL 2 的 Debian 13 四路并行 59.624 秒通过 331 项，无跳过。15 项运行器测试通过。两次使用已核验的第 40 批无屏 CLI 构建三个 Linux 角色与精简 ARM 固件，Edge 和 Server 启动，ARM 确认两种状态，末次用时 17.944 秒。

Implementation / 实现 `93ad02622e`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/222). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项 CTS 与 10 项语言评估未运行。

## 2026-12-19 · Batch 40 · Cooperate across x86_64 and Cortex-M / 跨 x86_64 与 Cortex-M 协同演示

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/216) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060/062 · REQ-003/005/006/014/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PROFILES-36-40.md)

On Windows, four combined suites ran 331 cases with 32 platform skips. All other cases passed. Verify ARM boots and the four-guest result at the exact merge. The three Linux guests and one Cortex-M3 use a trusted local serial relay. / Windows 四组共 331 项，32 项因平台限制跳过，其余通过。ARM 启动和四机结果须以准确合并版本复验。三台 Linux 来宾与一块 Cortex-M3 通过受信本地串口中继协作。

Implementation / 实现 `65f865af78`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/216). 118 CTS + 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未执行。

## 2026-12-19 · Batch 39 · Offline cooperation policy and receipt / 离线协同策略与执行回执

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/215) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060/062 · REQ-003/005/006/014 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PROFILES-36-40.md)

Windows Python 3.11 passed 25 focused policy and relay tests. The synthetic decision at 20% emits SHOW 1 NORMAL, and a duplicate is denied. The forthcoming four-guest run must supply a real receipt. / Windows 通过 25 项策略和中继专项测试。合成样本在可用内存恰好 20% 时发出 SHOW 1 NORMAL，重复交付遭拒。真实回执由后续四机实验提供。

Implementation / 实现 `a4a5b9b7d7`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/215). 118 CTS + 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未执行。

## 2026-12-19 · Batch 38 · Unified build and artifact verification / 统一构建入口与产物核验

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/214) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060/062 · REQ-005/006/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PROFILES-36-40.md)

Windows Python 3.11 passed 31 of 33 Forge tests with two platform skips. CI builds five plans and the trimmed Micro variant, compares PC and Linux outputs against independent builds, and checks all six records before boot. / Windows 的 33 项构建测试中 31 项通过，2 项受平台限制跳过。CI 构建五种组合及 Micro 精简版，与独立构建核对 PC 和 Linux 产物，在协同实验前检查全部六份清单。

Implementation / 实现 `fa1ea7834b`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/214). 118 CTS + 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未执行。

## 2026-12-19 · Batch 37 · Boot a Cortex-M Micro image / 构建并启动 Cortex-M Micro 固件

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/213) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060/062 · REQ-005/006/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PROFILES-36-40.md)

[First Linux run](https://github.com/JayM0826/PAOS/actions/runs/50514781307) passed 26 tests but timed out on UART. Re-arm RX before READY and repeat the emulator run. / 首次 Linux 运行通过 26 项测试，随后串口超时。就绪前重新唤醒接收端并复测。

Windows host tests passed 25 of 26 with one POSIX skip. Local Clang and LLD produced repeatable ARM images with and without the diagnostic strings. Verify both boots and denial paths in Linux CI. / Windows 本地 26 项中 25 项通过，1 项限 POSIX。Clang 和 LLD 重复构建两版 ARM 固件，验证诊断字符串随裁剪移除。两版启动与拒绝路径由 Linux CI 另验。

Implementation / 实现 `cfaebd2073`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/213). 118 CTS + 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未执行。

## 2026-12-19 · Batch 36 · Profile and build selection / 分离运行规格、硬件和界面

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/212) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060/062 · REQ-005/006/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PROFILES-36-40.md)

Windows Python 3.11 passed seven catalog tests including 72 selector combinations. Omitting Micro diagnostics retains the indicator. Removing mandatory authorization is rejected. / Windows Python 3.11 通过七项选择器测试，覆盖 72 种组合。移除 Micro 诊断保留指示器，移除必要授权校验遭拒。

Implementation / 实现 `a450add472`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/212). 118 CTS + 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未执行。

## 2026-12-19 · Batch 35 · Verify replacement, failure isolation and handover / 核验替换、故障隔离与交接

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/206) · G0/G1/G3/G4/G6 · WP-033B/053A/060/062 · REQ-003/014/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/UI-31-35.md)

[The Linux preview](https://github.com/JayM0826/PAOS/actions/runs/50503402118) passed 59 lab tests, the isolated build, role inventories and the two- and three-guest runs. One controller continued across panel failure and replacement in host tests. The QEMU walkthrough shut the panel down normally. The final build is tied to archived sources. Recheck merged evidence on [#206](https://github.com/JayM0826/PAOS/issues/206).

Linux 预检通过 59 项实验测试、隔离编译、镜像清单和双机、三机运行。宿主进程测试覆盖面板崩溃和替换，三机仿真覆盖面板正常关闭。最终构建统一采用归档源码。合并后实证见任务单。

Implementation / 实现 `92680c88e9`. [PR and main results / PR 与主线结果](https://github.com/JayM0826/PAOS/issues/206). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 34 · Finish a three-guest task with Desktop detached / 三台访客在桌面退出后完成任务

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/205) · G0/G1/G3/G4/G6 · WP-033B/053A/060/062 · REQ-003/014/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/UI-31-35.md)

[Preview 50501583899](https://github.com/JayM0826/PAOS/actions/runs/50501583899) showed the controller at PID 137 and a panel change from 138 to 139. The recorded result arrived on the same run between panel exit and restoration. All 12 archived files and four frames were checked independently. Recheck the integrated build. The lab uses an isolated relay. The demonstration deliberately withholds the sample until the panel has exited. The later batch also exercises delivery with the panel left open.

组合预检的控制器 PID 为 137，面板从 138 换到 139，面板退出后收到同一运行的结果。独立核验了 12 个归档文件与四帧画面。集成版本另验。隔离中继为演示刻意等面板退出再启动采样，下一批同时覆盖面板保持打开时交付。

Implementation / 实现 `e8aac85503`. [PR and main results / PR 与主线结果](https://github.com/JayM0826/PAOS/issues/205). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 33 · Boot two independent headless roles / 启动两个独立无屏节点

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/204) · G0/G1/G3/G4/G6 · WP-033B/053A/060/062 · REQ-003/014/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/UI-31-35.md)

Two RAM-only guests relay a live Edge sample to a bounded Server route. Review fixed abnormal node exit handling, the virtual memory bound and final serial frame ordering. A combined preview [50501583899](https://github.com/JayM0826/PAOS/actions/runs/50501583899) demonstrated cold boot. Recheck the exact integrated revision. This intermediate Server packages the regular CLI, including an unused HTML export. Batch 35 trims it.

两台内存访客转交 Edge 实时样本，由 Server 执行受限路由。评审修正了异常退出、内存上限与串口末帧时序。组合预检已演示冷启动，正式集成版本须复测。此中间版 Server 使用常规 CLI，含未调用的 HTML 导出，第 35 批裁剪。

Implementation / 实现 `3543e3a2c3`. [PR and main results / PR 与主线结果](https://github.com/JayM0826/PAOS/issues/204). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 32 · Separate the PC session from its front end / 拆分 PC 会话与前端

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/203) · G0/G1/G3/G4/G6 · WP-033B/053A/060/062 · REQ-003/014/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/UI-31-35.md)

A separate worker owns the boot allowance. Only a verified shutdown handshake ends the PC session. X replaces the front end. Review identified a renderer lifetime race and the child now checks its parent. Windows passed the focused lifecycle, display and probe tests where supported. Linux IPC and a fourth cold boot are required in CI. The separate session summary stays in the job log.

独立服务管理开机额度。仅关机握手结束 PC 会话。按 X 替换前端。评审发现渲染子进程可能残留，已增加父进程核验。本机通过适用的生命周期、画面和探针专项测试。Linux 进程通信及第四次冷启动由 CI 验证，会话摘要单列在作业日志。

Implementation / 实现 `9ad83633ef`. [PR and main results / PR 与主线结果](https://github.com/JayM0826/PAOS/issues/203). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 31 · Make the six UI independence rules testable / 确立六条界面解耦规范

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/202) · G0/G1/G3/G4/G6 · WP-033B/053A/060/062 · REQ-003/014/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/UI-31-35.md)

The two architecture editions and ADR-032 now distinguish a renderer fallback, a closed desktop, a service restart and a headless image. The specification, layout, pilot, bilingual and handover checks passed on the architecture change. Runtime verification follows in 32–35.

两版规范和 ADR-032 分列渲染回退、桌面退出、服务重启与无屏镜像。架构改动已通过规范、布局、原型、双语和交接检查。运行验收分配给第 32–35 批。

Implementation / 实现 `a92e105b35`. [PR and main results / PR 与主线结果](https://github.com/JayM0826/PAOS/issues/202). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 30 · Verify the integrated USB candidate / 统一启动盘整包复验

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/196) · G1/G3/G5/G6 · WP-060/062/033B · REQ-089–105 · ADR-031 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PC-26-30.md)

Review the same USB image across the original boot, a separate serial-free boot and the bilingual System walkthrough. Verify recovery and isolated state separately. See [the final evidence](https://github.com/JayM0826/PAOS/issues/196) after merge. No hardware is activated.

核对同一 U 盘镜像在常规启动、无串口独立启动和双语系统页演示中的证据。恢复与独立状态实验分列。合并后最终结果见任务单。未操作实机。

The preflight [50493852146](https://github.com/JayM0826/PAOS/actions/runs/50493852146) supplied 75 hashed files and 34 frames. The final offline verifier rejected changed log order and replaced screenshots. All 15 local non-Rust command groups on the same implementation passed. The guest and image inputs are unchanged since the preflight.

组合预检提供 75 项文件摘要和 34 张截图。最终离线检查已拒绝篡改的日志顺序和替换画面。同一实现通过 15 组本机非 Rust 入口检查。预检后未更改来宾和镜像构建输入。

Implementation / 实现 `303cc85077`. Final PR and main evidence belongs on the tracking issue. Only emulation is in scope. All 118 CTS and 10 language evaluations remain `not_run`. / 正式 PR 及主线实测回填任务单。仅限仿真。118 项 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 29 · Prevent premature confirmation / 防止提前确认

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/195) · G3/G5 · WP-011/033B · REQ-089–105 · ADR-031 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PC-26-30.md)

Linux terminal checks discard input already queued at the end of prompt rendering. Cancellation and the normal confirmed read remain distinct. The PTY tests passed in the combined preflight [50493150578](https://github.com/JayM0826/PAOS/actions/runs/50493150578). Terminal bytes do not identify a physical key release.

Linux 终端在确认提示绘制完成时拒绝此前排队的输入。取消与确认读取相互独立。组合预检已运行伪终端测试。仅凭终端字节无法识别实体按键松开事件。

Implementation / 实现 `86f2f352d9`. Final PR and main evidence belongs on the tracking issue. Only emulation is in scope. All 118 CTS and 10 language evaluations remain `not_run`. / 正式 PR 及主线实测回填任务单。仅限仿真。118 项 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 28 · One image with a live System page / 一张镜像中的实时系统页

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/194) · G1/G6 · WP-053A/060 · REQ-089–105 · ADR-031 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PC-26-30.md)

Use 4 for a fresh Rust observation, R to repeat it, L / T to keep the values while changing language or output mode. The integration fixed a stale command badge and bound system screenshots to their page names. Source and display are local. Interface count does not imply network connectivity.

按 4 调用 Rust 获取系统实测，R 重新采样，L 和 T 在切换语言及输出方式时复用原值。修正了命令状态显示，按页绑定截图摘要。采集和显示均在本机完成，接口数量不代表联网状态。

Implementation / 实现 `5e521a0c60`. Final PR and main evidence belongs on the tracking issue. Only emulation is in scope. All 118 CTS and 10 language evaluations remain `not_run`. / 正式 PR 及主线实测回填任务单。仅限仿真。118 项 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 27 · Read-only Rust system status / Rust 只读系统状态

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/193) · G1/G3 · WP-001/060 · REQ-089–105 · ADR-031 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PC-26-30.md)

The network and storage readers return totals only. The CLI rejects partial or invalid results before opening the pilot database. Windows GNU passed 44 CLI tests and 11 negative process checks with synthetic input. The independent reviewer checked fixed data sources, bounds and redaction. The on-screen guest invocation belongs to batch 28.

网络与存储读取器仅返回汇总值。命令在打开试点数据库前拒绝不完整或异常结果。Windows GNU 通过 44 项 CLI 测试与 11 项进程拒绝验证，使用合成输入。独立审查已核对固定来源、读入上限和脱敏。屏幕调用在第二十八批验收。

Implementation / 实现 `e41428aa2b`. Final PR and main evidence belongs on the tracking issue. Only emulation is in scope. All 118 CTS and 10 language evaluations remain `not_run`. / 正式 PR 及主线实测回填任务单。仅限仿真。118 项 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 26 · Boot without a serial port / 无串口启动

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/192) · G1/G6 · WP-060/062 · REQ-089–105 · ADR-031 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PC-26-30.md)

The earlier stop at 25 was extended through 30. The original launch required a serial device. PID 1 and the guest now have a local fallback. The serial selection tests passed, including a failed first write. The new no-UART test must find the PAOS glyphs, a fresh sample and a guest shutdown. See #187 for the accepted previous build.

原有第 25 批停止点已延至 30。旧版依赖串口，本版为初始进程和来宾加入本地回退。串口选择测试通过，包括首次写入失败。无串口实验须验证 PAOS 字形、刷新采样及来宾关机。上轮验收见 #187。

Implementation / 实现 `6038960d5f`. Final PR and main evidence belongs on the tracking issue. Only emulation is in scope. All 118 CTS and 10 language evaluations remain `not_run`. / 正式 PR 及主线实测回填任务单。仅限仿真。118 项 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Confirmed local query and Live candidate / 本机查询与 Live 候选

Batch 25 · Confirmed local query and Live candidate / 本机查询与 Live 候选 · #187 · v0.6 Alpha G1/G3/G5/G6 · WP-011/012/033A/033B/053A/062 · REQ-089–105 · ADR-021/028/029

The owner authorized 21–25 only. Direct coordination took over during 21. The eight specialist assignments reused seven early drafts. No continuous mode. The PC candidate uses a read-only USB image, a RAM session, a bilingual guest UI and one preset memory question. See [operation and verification](https://github.com/JayM0826/PAOS/blob/main/distribution/pc/LIVE.md).

所有者仅授权第二十一至二十五批。第二十一批中途由主进程接管，八名专项人员复用七份提前开发的草稿，未开启持续模式。PC 候选采用只读 U 盘镜像、内存会话、双语访客界面及一条预置内存问题。参见[操作与验收](https://github.com/JayM0826/PAOS/blob/main/distribution/pc/LIVE.md)。

Merged predecessors [#183](https://github.com/JayM0826/PAOS/pull/183), [#188](https://github.com/JayM0826/PAOS/pull/188), [#189](https://github.com/JayM0826/PAOS/pull/189) and [#190](https://github.com/JayM0826/PAOS/pull/190) through `92f234d`. [Preflight 50488254866](https://github.com/JayM0826/PAOS/actions/runs/50488254866) at `7e16c9c` passed 125 PC tests, two clean builds, UEFI USB boot, guest display checks, confirmation and manual snapshot agreement, internal disk monitoring, separate rescue, renderer failure recovery and two diagnostic boots with one disposable FAT32 state volume. A cancellation consumes one local model launch and authorizes no target read. The state fixture uses synthetic input. It neither stores the Live session nor establishes durability on hardware.

前四批已合并至 `92f234d`。预检 `7e16c9c` 通过 125 项 PC 测试、两次干净构建、UEFI 虚拟 U 盘启动、访客显示检查、确认与手动快照比对、内盘监控、独立救援、渲染故障恢复及共用一个临时 FAT32 卷的两次诊断启动。取消消耗一次本地模型调用，目标读取未获授权。状态盘实验使用合成输入，不保存 Live 会话，实机持久性未验证。

Require final PR and merged main checks including x86_64 and AArch64 labs. Verify the exact main archive against the PC job log and record the outcome on [#187](https://github.com/JayM0826/PAOS/issues/187). Physical boot, independent physical rescue, signed distribution, installation, general language understanding and production authorization remain unverified. All 118 CTS and 10 language evaluations remain not_run. Stop after 25.

须复验最终 PR、合并主线及双架构实验。按 PC 作业日志独立校验对应主线归档并在 #187 留存结果。实机启动与独立救援、签名发行、安装、通用自然语言理解及生产授权未验证。118 项系统 CTS 与 10 项语言评价仍未运行。第二十五批后停止。

### Earlier checkpoints / 历史交接

## 2026-12-19 · Native graphical home and service visibility / 原生图形主页与服务可见性

Batch 24 · Native graphical home and service visibility / 原生图形主页与服务可见性 · #186 · G1/G3/G5/G6 WP-053A/060 · REQ-031/089–093/098 · ADR-028/029

Render guest data in English and Chinese. Keep navigation, console access and caller-filtered discovery independent from model authority. / 在访客系统直接绘制中英文界面。导航、文本回退及按调用者过滤的服务发现均不依赖模型授权。

Batch 23 merged via #189 at `6b5bdeb`. The prior PC probe 50486156556 recorded zero internal writes and matching disk digests. Probe `b4aaed2` passed QMP screens and a separate renderer crash boot in 50486359599. / 第二十三批已合并，保护预检记录内盘零写入且摘要一致。图形预检通过 QMP 画面与独立渲染崩溃启动验证。

Retest the final tree in CI. Pointer input, physical display compatibility, production model authorization and CTS remain unverified. / 最终树仍须 CI 复验。指针输入、实体显示兼容性、生产模型授权和 CTS 未验证。

### Earlier checkpoints / 历史交接

## 2026-12-19 · Internal disk protection and rescue / 内盘保护和救援仿真

Batch 23 · Internal disk protection and rescue / 内盘保护和救援仿真 · #185 · G6 WP-062 · G3 WP-033A/B · REQ-089–093/094–105 · ADR-028/029

Monitor a writable disposable SATA disk until guest shutdown, require volatile reset and compare firmware entries. Test missing and damaged USB, a separate RAM rescue path and six-vector rating changes. / 监控可写虚拟 SATA 盘直至关机，检查易失复位及固件启动项。覆盖缺失和损坏介质、独立内存救援路径及六题评级变化。

Batch 22 merged via #188 at `02ab823`. Probe `32b6ef0` passed PC run 50486156556. The final checks strengthen marker ordering and refusal of inconsistent samples. Local PC suite ran 61 tests with six platform skips. / 第二十二批已合并，预检通过 PC 实验。最终检查加强了标记顺序与样本一致性核验，本地执行 61 项，6 项平台跳过。

Direct kernel rescue tests a separate virtual path only. Physical media, independent hardware recovery and CTS remain untested. Recheck final CI. / 内核直启救援仅验证独立虚拟路径。实物介质、独立硬件救援与 CTS 未测，仍须复验最终 CI。

### Earlier checkpoints / 历史交接

## 2026-12-19 · Virtual USB cold boot / 虚拟 U 盘冷启动

Batch 22 · Virtual USB cold boot / 虚拟 U 盘冷启动 · #184 · G6 WP-060/061 · G3/G5 WP-033B/053A · REQ-089–093/098/104 · ADR-028/029

UEFI x86_64 removable boot with read-only media, local display and keyboard. Add precise operation probes on both existing lab targets. / 从只读 UEFI x86_64 可移动介质启动，使用本地屏幕和键盘。两种实验架构均补充精确操作探针。

Batch 21 merged at `9e2120e` via #183 after two repairs and independent re-review. Probe `cb24dd5` passed two builds, USB cold boot and keyboard shutdown in run 50484461327. The final harness also requires the EFI, RAM and operator marker. / 第二十一批两轮修复后独立复审通过并合并。先导镜像通过双构建、USB 冷启动和键盘关机。最终验收增加固件、内存与用户标记校验。

Check final CI and reject missing probes or altered routes. Physical startup, secure boot and CTS remain untested. / 核验最终 CI，拒绝缺探针或篡改路由。实机启动、安全启动和 CTS 均未测。

### Earlier checkpoints / 历史交接

## 2026-12-19 · Batch 21 · PC Live / 第二十一批 · PC Live

Batch 21 · x86_64 UEFI PC Live · partial / 第二十一批 · 部分演示 · G6 · WP-060/061/062 · REQ-089–093 · ADR-021/028. Offline routing / 离线路由 · G3/G5/G6 · WP-033B/053A · REQ-098/104 · ADR-029.

At `8758769d61` the PC directory had build inputs and interfaces only. At `0b9cd45040`, Windows preview declares a 64 MiB tmpfs reset on boot. The C fixture accepts `12301R?Q`, visits device, tasks, services and home, reuses sample 1, refreshes to 2 and stops. Restart begins at 1. / 起点的 PC 目录仅有构建输入与接口。集成版 Windows 预览声明每次启动重置的 64 MiB 内存文件系统。C 夹具依次显示设备、任务、服务和主页，返回时复用样本 1，刷新至 2 后停止，重启从 1 开始。

Second repair · At `7800c2f` the Windows pipe fixture stayed open after `ESC ]`, 500 ms idle and `2q` until a terminator and fresh keys arrived. At `0b9cd45040` Linux waits up to 150 ms between escape bytes. The new pseudo-terminal test expects tasks and controlled shutdown after 500 ms idle without EOF. Linux recovery remains unverified. / 第二次修复 · 旧版 Windows 管道夹具收到上述序列、空闲 500 毫秒再按 `2q` 后仍等待，补发终止符并重新按键后才退出。新版 Linux 转义字节间最多等待 150 毫秒。新增伪终端测试要求空闲 500 毫秒后无需关闭输入即可查看任务并正常关机，Linux 恢复效果待验证。

Windows fixture comparison with `ESC [ 17 ~` followed by `2q` showed one unintended device read at `dd9ef73` and zero at `f434f80a7a`. The bilingual guide now uses `route_audit.py` for both lab architectures and includes its tests. / Windows 夹具输入上述转义序列后按 `2q`，修复前误读设备一次，修复后为零。双语指南现对两种实验架构均使用路由审计工具并列出测试。

- `python -B distribution/pc/target.py` · synthetic ranking, physical activation blocked / 合成排序，禁止实机激活。
- `python -B -m unittest discover -s distribution/pc` · 12 passed including missing display driver and shared rescue controller rejection. Two Linux tests skipped (static build with terminal restart, incomplete sequence recovery). / 12 项通过，含拒绝缺显示驱动及共用救援控制器。跳过两项 Linux 测试（静态构建与终端重启、残缺序列恢复）。
- `python -B -m unittest discover -s distribution/qemu -p test_route_audit.py` · 4 passed on synthetic lab records, including rejection of dispatch on refusal and divergent scores across boots. / 双架构合成记录 4 项通过，拦截拒绝回执中伪造的派发及跨启动评分不一致。

Final scope review against VISION, §1 and the PC contract found a separate removable profile and offline checks. Fixtures grant no authority. Core identity, grants, revocation, quotas, retry and recovery rules are unchanged. No shell, inference or external dispatch. / 按愿景、第 1 节和 PC 约定复核，配置独立可移除，检查离线执行。夹具不授权，核心身份、授权、撤权、配额、重试和恢复规则不变。无通用命令行、推理或外部派发。

Coordinator review, pinned Linux build, both lab regressions, real archive replay, merge and main CI remain unverified. No emulator run here. USB assembly and boot follow in 22, disk protection and rescue in 23, graphics in 24 and confirmed query in 25. Physical boot and recovery remain blocked and untested. Gates unchanged, 118 CTS and 10 language evaluations remain not_run. / 协调方评审、锁定环境 Linux 构建、双架构回归、真实归档回放、合并及主线 CI 待核。本次未运行模拟器。第 22 批组装镜像并验证 USB 启动，第 23 批验证磁盘保护与救援，第 24 批图形界面，第 25 批确认查询。实机启动和恢复受阻未测。门禁不变，118 项 CTS 与 10 项语言评估仍未运行。

Budget checked at intake, midpoint and delivery against 240 minutes, 24 turns and 2 repairs. Aggregate usage and cost unknown. Reserve review and main CI. / 接收、中途和交付时核对上限 240 分钟、24 轮、2 次修复。总用量与成本未知，预留评审与主线 CI。

## 2026-12-19 · PC Live rollout / PC Live 研发启动

Batch 20 merged via [#180](https://github.com/JayM0826/PAOS/pull/180) at `3198de3`. Main CI runs [50462659156](https://github.com/JayM0826/PAOS/actions/runs/50462659156) and [50462659111](https://github.com/JayM0826/PAOS/actions/runs/50462659111) passed. / 第二十批已合并，主线两项工作流复验通过。

The owner authorized batches 21–25 under BatchRelay v0.6. Follow the [Live roadmap](docs/PAOS-LIVE-ROADMAP.md) and [integration contract](distribution/pc/CONTRACT.md). Develop independent modules across batches with up to eight agents. Check each candidate against its actual predecessor. Review, test and merge in order. Stop after 25. No continuous mode, physical operations or public release.

所有者已授权 BatchRelay v0.6 执行第二十一至二十五批，取代此前第二十批停止安排。遵循 [Live 路线](docs/PAOS-LIVE-ROADMAP.md)和[集成约定](distribution/pc/CONTRACT.md)，最多八个 Agent 跨批次分模块并行，逐批在实际前序主线上复验、审核与合并。第二十五批后停止。不开启持续模式，不操作实物设备，不公开发行。

21 · PC profile / PC 配置 → 22 · virtual USB cold boot / 虚拟 U 盘冷启动 → 23 · protection and rescue / 保护与救援 → 24 · guest graphics / 访客图形界面 → 25 · confirmed local query / 确认后本机查询。

### Earlier record / 前序记录

## 2026-12-19 · Batch 20 local routing / 第二十批本地路由

Batch 20 · G3/G5/G6 WP-033A/B, WP-053A, WP-060 · REQ-031/034/094–105 · ADR-021/028/029 · `2cb736c4` (#178 merged) → `a7fb1743`. Local routing demonstrated on Windows and both QEMU targets. Coverage remains partial. / 第十九批已合并。第二十批已在 Windows 和双架构虚拟机演示本地路由，仅覆盖部分需求。

An interrupted module resumed successfully from receipts after three failed automated restarts. / 一项模块任务中断，自动重启三次均失败，随后依据回执成功续接。

At `973a1918`, replay accepted 49/50 with context selected and a fixture used 90. Both `status-v1` scores now require exact integers in {0, 16, 33, 50, 66, 83, 100} from floor(100 × correct / 6). On both architectures and boots, tests coordinate selection, nested profile and scratch estimate. Context passes at 33/50 and fails at 49/50 or 33/90. Compact replies with 99 or a context score of 90 also fail. / 原回放误收 49/50 的 context 选择，夹具曾用 90。两项评分现仅接受六题正确率向下取整所得的上述整数。双架构首次和恢复启动测试同步修改选择、内层配置和暂存估算，接受 33/50，拒绝 49/50、33/90 及 compact 回执中两项分别伪造为 99 或 90 的情况。

Coordinator verification only · `verify/v06-20-75b25aab` · `043b9581ba290f825ed21b142d23924fb386cd08` · prior tree `274cd8c496f2db2f9d8f92e7651c19a70f67b4eb`. Both `ci.yml` and `qemu-boot.yml` passed with live guests. Windows offline debug CLI and digest-checked archives from run `50458868861` reproduced the comparison in `docs/V06-ROUTING.md`. Only replay checks, tests and measurement docs changed afterward. / 协调方仅复核上述旧实现树，两项工作流和双架构访客实测通过。Windows 离线调试版与核验摘要后的归档经严格回放复现指南结果。后续仅修订回放校验、测试和测量文档，运行时代码未变。

Demo / 演示 · `route show memory usage` and / 与 `limit show memory usage`. Per request across two Windows runs or first and resumed boots, each rated profile scored 6/6. Every success returned `system`. All charges were zero. Limited requests stopped before scoring, with no diagnostic fallback. / Windows 两轮及各访客首次和恢复启动结果一致。下表按单次请求统计用户推理派发。两种配置评分均为六题全对，成功均返回 system，全部零扣费。受限请求在评分前拒绝，不回退到诊断推理。

| Target / 目标 | compact/context (%) | Standard 8192 KiB / 标准 | Precise 8192 KiB / 精确 | Limited 1024 KiB / 受限 |
|---|---|---|---|---|
| Windows x86_64 CLI | 100/100 | compact × 1 | context × 1 | NO_MATCH × 0 |
| QEMU x86_64 · `17298152720` | 100/100 | compact × 1 | Unprobed / 未测 | NO_MATCH × 0 |
| QEMU aarch64 · `17298012023` | 100/100 | compact × 1 | Unprobed / 未测 | NO_MATCH × 0 |

The manifest prefers compact (4096 KiB) for standard at ≥50%, then context (8192 KiB). Precise requires context at ≥66%. Estimates are admission limits. / 标准操作要求至少 50%，优先 compact，其次 context。精确操作仅接受至少 66% 的 context。内存估算仅用于准入。

Windows · `python -B -X utf8 -m unittest discover -s distribution/qemu -p test_console.py` passed 15 synthetic tests before and after checkpoint edits. / 更新记录前后，Windows 主机均通过 15 项模拟回放测试。

VISION · §1 · contract · Local operator simulation only. Scores and predictions grant no authority. Independent boot, removable profiles, identity, grants, revocation, quotas, retry and recovery remain unchanged. No WP-033 certification or gate advancement. 118 CTS and 10 language evaluations remain `not_run`. / 对照愿景、架构第 1 章及契约，仅限本机操作者模拟。评分和预测不授权。独立启动、可裁剪配置、身份、授权、撤权、配额、重试与恢复语义不变。未获评分认证，不推进门禁，118 项系统验收和 10 项语言评估仍未运行。

Batch 20 limits · 240 minutes, 24 calls, two repairs, eight concurrent agents including review. Reserve review and main verification. Cost unknown. / 第二十批上限为 240 分钟、24 次调用、两轮修复、含评审最多八人并行。预留复审及主线复验，成本未知。

Batch 20 pending · Coordinator checkpoint validation, final candidate tests, independent re-review, feature and PR CI, merge and exact main CI confirmation. Local BusyBox unavailable. Physical hardware untested. Defer authenticated registration, billing, external dispatch and durable audit replay. Stop after 20. Batch 21 requires new owner authorization. / 第二十批待协调方校验交接、测试最终候选、独立复审、分支与 PR 检查、合并及主线精确提交复验。本地缺少 BusyBox，实机未测。认证注册、计费、外部派发与持久审计回放另议。第二十批后停止，第二十一批须所有者重新授权。

## 2026-12-19 · Batch 19 local inference / 第十九批本地推理

Batch 19 · G3/G6 WP-031/033A/060 · REQ-094–096 · ADR-021/028/029 · `deb85b29` (#176, batch 18 merged) → `f6cf5840`. Optional CPU classification demonstrated locally. Guest comparison resolved for two probes only. / 第十八批已合并。第十九批已演示可选本地 CPU 分类，已补齐两条探针的访客对比证据。

Corrections · Addressed Clippy findings. Replay now rejects successful replies with `elapsed_us >= 2000000` on either boot. The second repair changed replay validation, tests and measurement docs only. / 两次修复依次处理 Clippy 问题和两秒协作期限。两次启动回放均拒绝达到或超过期限的成功回执，第二次仅改回放校验、测试与测量文档。

Run `50452285556` · `context` · 12/12 labels matched. Fit and score times cover two CLI calls or first and resumed boots. Scratch is an admission estimate. RAM use and hardware speed remain unknown. / 标签全部符合预期。拟合与评分耗时依次对应两次命令行调用或首次与恢复启动。暂存估算仅用于准入，未测实际内存或硬件性能。

| Target / 目标 | show memory usage (µs) | 查看任务进度 (µs) | Configured budget / 配置预算 (KiB) | Estimated scratch / 暂存估算 (KiB) |
| --- | --- | --- | ---: | ---: |
| Windows x86_64 CLI | system 545 / 523 | task 468 / 512 | 8192 | 8192 |
| QEMU x86_64 | system 2054 / 2152 | task 367 / 392 | 8192 | 8192 |
| QEMU aarch64 | system 3850 / 3632 | task 705 / 1150 | 8192 | 8192 |

Coordinator verification only · `verify/v06-19-b7eb8631` · `fc70c3710791e420deef495a10d4bb946c5b6061` · prior tree `12b88aa866fba38b55cc746714f48159e6427f21`. Both `ci.yml` and `qemu-boot.yml` passed with live guests. Windows debug CLI and digest-checked archive replay reproduced the comparison. / 协调方仅核验上述历史实现树。两项工作流及双架构虚拟机运行通过，Windows 调试版命令行与摘要核验后的归档回放复现了对比结果。

[Demo / 演示](docs/V06-INFERENCE.md) · The baseline lacked `intent-hex`. Run `printf %s 73686f77206d656d6f7279207573616765 | paos intent-hex` → `system`. In the guest, `ask 查看任务进度` → `task`. Empty payload or NUL → `PAOS_REPLY rejected null`. / 基线无此入口。主机查询内存、访客查询任务进度均返回预期类别，空载荷或含空字符的请求被拒绝。

42 training samples, seven per language per class. Host holdout regression covers English 3/3 and Chinese 3/3 for both compact (4096 KiB) and context (8192 KiB). Reproduce with `cargo test --locked --offline -p paos-cli intent_eval -- --nocapture`. Controls cover stop, missing model, insufficient budget and abstention. / 训练集每类每种语言七条，共 42 条。主机两配置留出回归均要求中英文各命中三条，另测停止、模型缺失、预算不足和弃判。

Windows · `python -B -X utf8 -m unittest discover -s distribution/qemu -p test_console.py` passed 14/14. Default GBK caused two read errors. Both boot fixtures accept 1,999,999 µs and reject 2,000,000 and 2,000,001 µs. / Windows 默认 GBK 读取两处出错，改用 UTF-8 后全部通过。两阶段夹具均接受期限前一微秒，拒绝恰好到期和超时一微秒。

VISION · §1 · contract · Local trusted operator only, 1–96 UTF-8 bytes, no prediction-based authority or dispatch. Independent boot, removable profiles, identity, grants, revocation, quota, retry and recovery unchanged. No ratings or gate changes. 118 CTS and 10 language evaluations remain `not_run`. / 仅限可信本机操作者，输入限 1–96 字节，预测不能授权或派发。独立启动、可裁剪配置、身份、授权、撤权、配额、重试和恢复不变。评级与门禁不变，系统验收及语言评估仍未运行。

Budget · 240 minutes, 24 calls, two corrections recorded. Reserve review and main checks within the cap. Cost unknown. / 预算 240 分钟、24 次调用，已记录两次修复，限额内预留复审及主线检查，费用未知。

Batch 19 pending · Checkpoint validation, final candidate tests, independent review, feature and PR CI, merge and exact main CI confirmation. Local BusyBox unavailable. Physical hardware untested. Batch 20 proposed only. / 第十九批待交接校验、最终候选测试、独立复审、分支与 PR 检查、合并及主线精确提交复验。本地缺少 BusyBox，实机未测。第二十批仅提案。

## 2026-12-19 · Batch 18 guest inspection / 第十八批访客查询

Batch 18 · G1/G6 WP-030/060 · `0439fef7` → `e22a4254`. Guest inspection demonstrated on both QEMU targets. Replay now rejects coordinated permission changes on either boot. The coordinator verified the implementation tree only. / 第十八批已在双架构虚拟机演示访客查询。回放现可拒绝任一启动阶段的权限同步篡改。协调方仅预验了实现树。

REQ-009/023/034/038/039/089–092 · ADR-021/028 · [Console demo / 控制台演示](docs/V06-CONSOLE.md)

Previously both new verbs fell through to rejection. On each boot enter one command per line at UID 65534. / 原版拒绝两个新命令。每次启动以 UID 65534 逐行输入。

```text
status
system extra
system
serviceX
service
status
task
```

Both malformed commands return `rejected null`. Inspect guest CPU, memory and /state capacity in KiB, local registry metadata and the run:boot task. Status stays unchanged. Discovery conveys neither health nor authority. / 两条非法命令均被拒绝并返回空值。查看访客 CPU、内存与 /state 容量（KiB）、本地注册信息及 run:boot 任务。状态不变，发现服务不证明健康或授权。

At `ab032f10`, setting `revoked_grants=1` in all four first-boot status replies before the call passed replay despite a successful call and zero revocations at shutdown. Reproduced on the x86_64 host fixture. Both phases now require initial `grants=1` and `revoked_grants=0`. The same archive failed as expected. / 原版只比较状态是否相同。首次调用前四条状态同时伪造一次撤权，虽随后调用成功且关机时撤权为零，回放仍通过。主机夹具已复现。修复后两阶段初始状态均须授权一次、撤权零次，原反例被拒绝。

Host · In `distribution/qemu`, `python -B -m unittest test_console test_inspection_evidence test_cancel_archive_truncated` passed 21 tests, including coordinated changes to either counter and truncated cancellation replies across both boots and targets. / 主机回放 21 项通过，覆盖双架构两次启动、任一计数同步篡改及取消回执截断。

Coordinator precheck · `verify/v06-18-0f60ffa7` · `d14a18d1fa8b0e90d27f954bbcff14968b7aadfa` · tree `bf59fd55f5b4fa3d23f018263949a1759f4b9e77`. Both `ci.yml` and `qemu-boot.yml` passed, including live x86_64 and aarch64 guests. This closes the emulator evidence gap. Local BusyBox unavailable. Physical hardware untested. / 协调方确认上述仅验证提交与实现树一致，两项工作流及双架构虚拟机实际启动均通过，已补齐仿真证据。本地缺少 BusyBox，实机未测。

VISION and architecture §1 review against the contract and ADRs found only fixed local inspection under the trusted operator. Independent boot, removable profiles, identity, grants, revocation, quota, retry and recovery semantics remain unchanged. No general shell, external dispatch or hardware activation. No gate promotion. All 118 CTS and 10 language evaluations remain `not_run`. / 对照愿景、架构第 1 章、契约及决策，仅增加可信本机操作者的固定查询。独立启动、可裁剪配置、身份、授权、撤权、配额、重试和恢复语义不变。不开放通用命令、外部派发或硬件激活。门禁不变，118 项系统验收与 10 项语言评估仍未运行。

Pending for batch 18 — checkpoint validation, final candidate tests, independent review, feature and PR CI, merge and exact main CI confirmation. Batch 19 remains a proposal. / 第十八批仍待交接校验、最终候选测试、独立复审、功能分支与 PR 检查、合并及主线精确提交复验。第十九批尚未启动。

## 2026-12-19 · v0.6 Alpha development plan / 研发计划

The owner authorized batches 18–20. [Batch 17](https://github.com/JayM0826/PAOS/pull/173) merged at `a03e204`, eight main jobs passed. The [new plan](management/HANDOVER.md) supersedes the earlier stop at 17. Inspect a guest system, run a trained CPU intent model, then select a rated local configuration for a declared operation. Keep scope local and record failures, model limitations and missing evidence. No changes to 118 system CTS or 10 language evaluations.

所有者批准第十八至二十批。第十七批已合并至 `a03e204`，主线八个作业通过。新计划取代此前止于第十七批的安排。依次实现访客系统查询、CPU 意图模型推理和依声明选择本地智能配置。保留本地边界，记录失败、模型局限和证据缺口。118 项系统验收及 10 项语言评估状态不变。

BatchRelay v0.5 uses dynamic scheduling, shared contracts and bounded recovery. Only trusted local commits may use the compiler cache. Compare batches 15–17 with the same development overlap, full wall time, checks and host load definitions. / BatchRelay v0.5 开启动态调度、共享契约与有界恢复。编译缓存只用于受信本地提交。沿用第十五至十七批的开发重叠、全程耗时、检查及整机负载口径对照。

## 2026-12-18 · Cancellation across boots / 跨启动取消状态

Batch 17 · `relay/batch-17-cbb3f61f96` · `cbb3f61f` → `51351859` · G3/G6 WP-030/060 · REQ-010/014/034/038 · ADR-021/028. Partial Windows host simulation. Step 2 lacked permission. After two cancellations the reboot fixture added the missing grant. Due selection stayed empty, manual resume returned `CONFLICT`, and one confirmed step and one charged call remained. / 第十七批 Windows 主机局部模拟。第二步缺少授权，两次取消后模拟重启并补齐授权。到期选择为空，手动恢复返回冲突，仍只确认一步、扣次一次。

Correction 1 · At `00718b1b`, a hard link to any of `cancel.db`, `cancel.db-wal` or `cancel.db-shm` allowed seven mock CLI calls per resume. The guest now requires each existing file to be regular with one link. All three cases stopped before any CLI call, with no reply and unchanged targets. / 首次修复。原版恢复时数据库、预写日志或共享内存文件任一存在硬链接仍会调用模拟命令七次。现要求已有文件为单链接普通文件。三种情况均在调用前停止，无回复，目标内容未变。

18 focused tests passed including second-charge rejection. Windows skipped one symlink test for lack of privilege. Independent re-review, merge, main CI and x86_64/aarch64 QEMU pending. Hardware untested. Stop after 17 pending new owner authorization. / 专项测试通过 18 项，含拒绝重复扣次。Windows 权限不足跳过一项符号链接测试。独立复审、合并、主线 CI 与双架构虚拟机验证待办。实机未测。第十七批后停止，等待所有者重新授权。

Guest regression / 访客回归 · `python -B -m unittest discover -s distribution/qemu -p "test_guest_cancel.py"` · 6 passed, 1 skipped / 通过 6 项，跳过 1 项

Before repair only, 99 passed and 4 skipped / 仅修复前全套结果，通过 99 项，跳过 4 项 · `python -B -m unittest discover -s distribution/qemu` · 223.816 s · x86_64/aarch64 synthetic records / 双架构模拟记录

Host demo, 12 passed / 主机演示，12 项通过 · `python -B -m unittest discover -s distribution/qemu -p "test_cancel*.py"`. The prior due demo covered overdue and future plans. The new fixed `cancel` probe checks both sessions and archived replies. Grants rise from 1 to 2 and audit records from 6 to 7. Runs and completed invocations stay at 1. / 原到期演示覆盖已到期和未来计划。新增固定取消探测覆盖两次会话和归档回执。授权从 1 增至 2，审计从 6 增至 7，运行和已完成调用均保持 1。

VISION, §1, contract and ADR review · Local simulation only. Independent boot, removable profiles, identity, grants, revocation, quota, retry and recovery rules unchanged. No external effects or gate advancement. 118 CTS and 10 language evaluations remain `not_run`. / 愿景、第 1 章、契约及架构决策复核。仅本地模拟，独立启动、可裁剪配置、身份、授权、撤权、配额、重试与恢复规则不变。无外部操作或门禁推进。118 项系统验收和 10 项语言评估仍未运行。

Six modules, cap eight agents, 180 minutes and 18 calls including independent review, up to two repairs and main CI. Total usage and cost unknown. / 六个模块，最多八名专项人员，180 分钟、18 次调用，含独立评审、最多两轮修复与主线复验。总用量与成本未知。

## 2026-12-18 · Overdue dispatch / 到期派发

Batch 16 · `relay/batch-16-8ecea0a004` · `8ecea0a0` → `d4d18dc1` · G3/G6 WP-030/060 · REQ-010/014/034/038 · ADR-021/028. Partial Windows host demo. Boot one staged two plans. Boot two dispatched only the overdue plan once, returned an empty retry and denied the future plan with `UNAVAILABLE`. / 第十六批 Windows 主机局部演示。首次启动暂存两个计划，第二次仅派发到期计划一次，重试为空，未来计划仍被拒绝。

Correction 1 · The malformed store fixture exposed stderr at `ec5c4535`. The corrected guest stops on CLI diagnostics or wrong exit without serial diagnostics, reply or later commands. Silent exit 1 still returns the expected future denial JSON. / 首次修复。损坏存储模拟曾泄露标准错误。修复后遇命令诊断或退出码异常即停止，串口无诊断、无回复、不再执行后续命令。正常拒绝仍以退出码 1 返回未来计划的 JSON。

81 offline tests passed, 3 Windows symlink tests skipped. Independent re-review, merge, main CI and x86_64/aarch64 QEMU pending. No physical tests. / 离线通过 81 项，Windows 跳过 3 项符号链接测试。独立复审、合并、主线 CI 和双架构虚拟机验证待办，实机未测。

Demo / 演示 · `python -B -m unittest discover -s distribution/qemu -v` · 84 tests including `GuestDue.test_two_boots`, `test_malformed_store` and `test_noisy_cli`. The baseline guest fixture rejected `due` without calls. The integrated fixture matched both staged states before dispatch. Calls, runs and completions rose from 0 to 1, audit records from 4 to 6. Wrong progress stopped dispatch. Host checks rejected replay and missing frames. Windows lacked symlink privilege for one due and two snapshot cases. / 共 84 项，含损坏存储、成功及拒绝时夹带诊断的回归测试。基线访客拒绝 due，调用为零。集成后派发前两次启动状态一致，调用、运行和完成数均从 0 到 1，审计从 4 到 6。进度异常阻止派发，主机拒绝重放和缺帧。Windows 缺少符号链接权限，跳过调度一项和快照两项。

VISION · §1 · Local contract review. One fixed verb per boot uses isolated `due.db`. Guest guards precede dispatch and the host verifies exact typed evidence. Independent boot, removable profiles, identity, grants, revocation, quota, retry and recovery rules remain unchanged. No general shell, external effects or production scheduler. Rust and live boots untested here. Gates unchanged, 118 CTS and 10 language evaluations remain `not_run`. / 愿景、架构第 1 章及本地契约复核。固定命令每次启动限用一次，使用独立数据库。访客派发前检查，主机严格核验类型和值。独立启动、可裁剪配置、身份、授权、撤权、额度、重试及恢复规则不变。无通用终端、外部副作用或生产调度。本次未测 Rust 和实际启动。不推进门槛，118 项系统验收与 10 项语言评估仍未运行。

Budget / 预算 · 180 min / 18 calls. Intake, midpoint and delivery limits reviewed. Coordinator tracks actual use and reserves independent review, at most one further repair and main CI. Cost unknown. / 180 分钟、18 次调用。立项、中途、交付核对上限，实际用量由协调方跟踪，预留独立评审、最多再修复一次及主线复验。成本未知。

## 2026-12-18 · Occupied completion path / 完成路径已占用

Batch 15 · `relay/batch-15-7176cdced5` · `7176cdce` → `6c558e8f` · G4/G6 WP-042/060 · REQ-018/034/045 · ADR-021/028. Partial Windows host demo. Resume preserved occupied `complete.sqlite` and stopped before export. / 第十五批 Windows 主机局部演示。恢复时保留已占用的完成快照，导出前停止。

17 offline tests discovered once each, 15 passed. Windows lacked permission for relative and dangling symlinks, so both skipped. Independent review, merge, main CI and x86_64/aarch64 QEMU checks pending. No physical run. / 离线发现 17 项各一次，通过 15 项。Windows 权限不足，跳过相对及悬空符号链接两项。独立评审、合并、主线 CI 和双架构虚拟机验证待办，实机未测。

Demo / 演示 · `python -B -m unittest discover -s distribution/qemu -p 'test_guest_snap*.py' -v` (76.612 s).

The 11 unchanged tests passed, including two boots with forward and reverse comparisons. Six new cases cover collisions. For empty and binary files, a populated directory and a hard link, the trace showed grant and resume, one plan reply, no snapshot export or comparison attempt and no snap or quit success. The occupied object, partial snapshot and digest stayed intact. / 原有 11 项通过，含两次启动及正反向比较。新增六项冲突测试。空文件、二进制文件、非空目录和硬链接四例均有授权、续跑和一次计划回复，无快照导出或比较尝试，无快照或退出成功帧。占用对象、部分快照及摘要完好。

VISION, §1 and contract review found only tests and guides changed before checkpointing. Independent boot, removable profiles, fixed verbs, identity, grants, revocation, quota, retry, recovery and archive validation remain unchanged. No external dispatch or gate advancement. 118 CTS and 10 evaluations remain `not_run`. / 对照愿景、第 1 章和契约，记录前仅改测试与指南。独立启动、可裁剪配置、固定操作、身份、授权、撤权、配额、重试、恢复及归档校验不变。无外部派发或门禁推进，118 项验收和 10 项评估仍未运行。

Budget checks at intake, midpoint and delivery cover one demo within 180 minutes and 18 calls. Reserve independent review, up to two repairs and main CI. Coordinator totals, tokens and cost unknown. / 接单、中途及交付核对 180 分钟、18 次调用上限，本次演示一次，预留独立评审、最多两次修复及主线 CI。协调方总用量、令牌及费用未知。

## 2026-12-18 · Build inputs and plan for batches 15–17 / 构建输入及第十五至十七批计划

[Batch 14 / 第十四批 #166](https://github.com/JayM0826/PAOS/pull/166) merged at `40c7af45`. Main passed [six CI jobs](https://github.com/JayM0826/PAOS/actions/runs/50276338350) and [both QEMU targets](https://github.com/JayM0826/PAOS/actions/runs/50276338107). / 第十四批合并后的主线通过六项常规作业与两项虚拟机启动作业。

Owner mandate under [#145](https://github.com/JayM0826/PAOS/issues/145) covers batches 15–17 only. Fresh integration per batch, versioned shared contracts, up to eight simultaneous specialists, independent review, up to two corrections. Check the 180-minute and 18-call budget at intake, midpoint and delivery including main CI. Continuous mode off. Stop after 17. Only the external instruction and approved plan govern execution. / 所有者仅授权第十五至十七批。每批独立集成，共享版本化契约，最多八名专项人员并行，独立评审，最多两轮修复。每批含主线复验限 180 分钟、18 次调用，立项、中途和交付时核对。持续模式关闭，第十七批后停止。以外部指令和核准计划为准。

| Batch / 批次 | Demonstration and rejection / 演示与拒绝条件 |
|---|---|
| 15 · G4/G6 WP-042/060 | On resume preserve an occupied completion snapshot byte-for-byte. Reject before export without a success reply. / 恢复时保留既有完成快照的每个字节，导出前拒绝且不返回成功帧。 |
| 16 · G3/G6 WP-030/060 | On reboot dispatch only the overdue local task once. Retry is empty and a future task stays blocked. / 再次启动后只执行一次已到期的本地任务，重试为空，未到期任务仍受阻。 |
| 17 · G3/G6 WP-030/060 | Keep a partly completed plan canceled across boots. Supplying the missing grant cannot restart it or consume another call. / 跨启动保留部分完成计划的取消状态，补齐授权仍无法重启计划或再次扣次。 |

[CI inputs / 构建输入](docs/CI-INPUT-CACHE.md) · `19e39bca` · G4/G6 WP-042/060 · REQ-018/034/045 · ADR-021/028. Verify public Cargo archives against the lock before use. Save only from main. Keep two independent builds and boot both target architectures. Compare verified cache hits separately from wall time and whole-host CPU. / 使用前按锁文件校验公开依赖包，仅主线写入缓存。保留独立双构建和双架构启动。分别统计核验命中、交付耗时与整机 CPU。

On Windows with Rust 1.100.1 at `40c7af45`, two consecutive `cargo build --offline --locked --workspace -j 8 --timings` invocations took 60.18 s with an empty target and 0.22 s reusing it. Binary SHA-256 matched. This local measurement excludes dependency downloads and does not estimate CI savings. Run `python -B -m unittest discover -s tools -p test_paos_input_cache.py` for input rejection tests. Verify CI hits on subsequent runs. / Windows 下使用同一源码和 Rust 1.100.1，首次空目标目录构建 60.18 秒，复用该目录后 0.22 秒。产物摘要一致。本地计时不含下载，不推断 CI 节省。执行上述测试检查异常输入，在后续真实工作流中验证命中。

Review against VISION, architecture §1 and the local contract. CI inputs do not change the independent OS image model, core, removable profiles, rights, quota, retry or revocation. Local simulation only. No external dispatch, physical board claim or gate change. All 118 CTS and 10 language evaluations remain `not_run`. / 对照愿景、架构第 1 章和本地契约。构建输入不改变独立系统镜像、核心、可裁剪配置、权限、配额、重试或撤权。仅本地模拟，无对外派发、实机结论或门槛变更。118 项系统验收和 10 项语言评估仍未运行。

## 2026-12-18 · Batch 14 partial / 第十四批局部完成

Batch 14 · `relay/batch-14-89c5d59c97` · `89c5d59c` → `39f546bf` · G4/G6 WP-042/060 · REQ-018/034/045 · ADR-021/028. Partial Windows host demonstration of snapshot continuity across two console boots. / 第十四批在 Windows 主机模拟跨两次控制台启动的快照连续性，局部完成。

Host demo / 主机演示 · `python -B -m unittest discover -s distribution/qemu -p test_console.py -k test_both_targets`

Correction 1 · With valid plan progress but only four audit records, the guest fixture at `6a1ce32b` left `complete.sqlite` behind. Before export, `snapshot-info` must now report the expected formats, integrity, watermark 5 and matching totals. Missing final or interior records and a wrong watermark stop the fixture without a complete export or success frame. / 第一次修复前，计划进度正常但仅四条审计记录时，模拟访客仍留下完成快照。现导出前核对格式、完整性、水位 5 和统计值。缺末条、中间记录或水位错误时均停止，不生成完成快照或成功帧。

Correction 2 · At `9f1ed401`, changing one audit outcome left SQLite integrity intact and count and maximum row ID at 5, yet the guest fixture created `complete.sqlite`. Boot one now saves SHA-256 in a fixed file with umask 077 and no overwrite. On resume a mismatch or missing digest stops export and suppresses snap success. This assumes a trusted local disk. Replacing both files defeats the check. / 第二次修复前，改动一条审计结果后 SQLite 完整性检查通过，条数和最大行号仍为 5，模拟访客却生成了完成快照。现首次启动以 umask 077 在固定位置保存 SHA-256 摘要，禁止覆盖。恢复时摘要不符或缺失均停止导出且不返回成功帧。依赖可信本地磁盘，无法防止两个文件同时被替换。

Base source inspection showed `snap` fell through to rejection. Synthetic x86_64 and aarch64 records now require one snapshot after each plan step. The second boot rereads the partial plan. Partial → complete passes (audit 5→9), reverse fails (9→5). Active plan status matches before and after each export and comparison sequence. / 基线源码中 snap 默认被拒。双架构模拟记录要求每次启动执行 plan 后取一次快照。第二次重读部分计划，部分到完成通过（审计 5→9），逆序拒绝（9→5），每轮快照操作前后活动计划状态一致。

`python -B -m unittest discover -s distribution/qemu -p test_guest_snap.py` passed all 11 guest fixtures. / 访客模拟测试 11 项全部通过。

Host demo passed (1). `python -B -m unittest discover -s distribution/qemu -p test_console.py -k test_snapshot_exchange_and_tampering` passed (1), rejecting missing frames and changed audit totals. `python -B -m unittest discover -s distribution/qemu -p "test_*evidence.py"` passed (8). / 主机演示通过 1 项，篡改回归通过 1 项，拒绝缺帧和审计总数变化，证据测试通过 8 项。

VISION, architecture §1, contract and ADR review · UID 65534 exports plan.db to distinct fixed files and compares read-only. No restore, snapshot execution, new authority, shell access or external effects. Independent boot, removable profiles, identity, grants, revocation, quota, retry and recovery rules unchanged. / 对照愿景、架构第 1 章、契约与决策记录，UID 65534 将计划库导出至不同固定文件并只读比较。不恢复或执行快照，不新增权限、命令行入口或外部副作用。独立启动、可移除配置、身份、授权、撤权、配额、重试及恢复规则不变。

Checkpoint budget reviewed at intake, midpoint and delivery. One writer, eight-agent cap. Coordinator tracks 180 minutes and 18 calls including one demo, independent review, up to two repairs and main CI. Both repairs used. Cost unknown. / 交接启动、中途和交付核对预算。一人编写，并发上限八个。协调方跟踪 180 分钟、18 次调用，含一次演示、独立评审、最多两次修复与主线验证。两次修复已用完，成本未知。

Independent re-review, merge and exact main CI pending. Live Rust/BusyBox and ext4 snapshot comparisons on x86_64 and aarch64 QEMU await CI. Physical hardware untested. No gate advanced. All 118 CTS and 10 language evaluations remain `not_run`. / 独立复审、合并及主线精确提交验证待办。双架构 QEMU 下真实 Rust、BusyBox 和 ext4 快照比较待 CI 验证。实机未测，门槛未推进，118 项系统验收与 10 项语言评估仍未运行。

Stop after batch 14. Batch 15 is a proposal only and requires new owner authorization. / 第十四批后停止。第十五批仅为提案，须所有者重新授权。

## 2026-12-18 · Batch 13 partial / 第十三批局部完成

Batch 13 · `relay/batch-13-fbafff793a` · `fbafff79` → `59badf45` · G3/G6 WP-030/060 · REQ-010/014/034/038 · ADR-021/028. Partial Windows host demo of fixed plan recovery across two console boots on one ext4 disk. / 第十三批在 Windows 主机模拟同一 ext4 磁盘跨两次控制台启动恢复固定计划，局部完成。

Host demo / 主机演示 · `python -B -m unittest discover -s distribution/qemu -p test_console.py -k test_both_targets`

Correction 1 · At `98c16e10`, six audit records still allowed grant:second and resume-plan in the guest fixture. Resume now requires one run and five audit records before granting. Extra audits, runs, charges or revocations stop after plan-status and status. / 第一次修复前，模拟访客在六条审计记录下仍补授权并续跑。现补授权前须有一次运行和五条审计记录。审计、运行、扣次或撤权计数异常时仅读取两项状态即停止。

The base allowlist rejected `plan`. Synthetic x86_64 and aarch64 logs now show step 2 stopped with PERMISSION_DENIED. Only grant:second is added on resume. Step 1 replays its receipt and step 2 completes. Confirmed steps go 0→1→2, plan.db calls and completed invocations 1→2, pilot calls stay at 1. / 基线拒绝 plan。双架构模拟日志显示第二步缺授权而停止。恢复时仅补第二步授权，第一步重放原回执，第二步完成。确认步数 0→1→2，独立计划库调用消耗和完成数均为 1→2，原型库消耗保持 1。

`python -B -m unittest discover -s distribution/qemu` passed 42/42 offline, including regressions covering extra arguments, repeats, revoked state, forged receipts and double charging. / 离线通过 42 项，回归测试覆盖多余参数、重复命令、已撤权状态、伪造回执和重复扣次。

VISION, architecture §1, contract and ADR review · Fixed local fixture under UID 65534, once per session. No changes to independent boot, removable profiles, identity, grants, revocation, quota, retry or recovery rules. No general shell, external dispatch or payment. / 对照愿景、架构第 1 章、契约与决策记录，固定本地模拟以 UID 65534 每会话执行一次。独立启动、可移除配置、身份、授权、撤权、配额、重试与恢复规则不变。无通用命令行、外部派发或支付。

Independent review, merge and exact main CI pending. Live Rust/BusyBox and ext4 recovery on x86_64 and aarch64 QEMU await CI. Physical hardware untested. No gate advanced. All 118 CTS and 10 language evaluations remain `not_run`. / 独立评审、合并及主线精确提交验证待办。双架构 QEMU 下真实 Rust、BusyBox 和 ext4 恢复待 CI 验证。实机未测，门槛未推进，118 项系统验收与 10 项语言评估仍未运行。

Checkpoint budget reviewed at intake, midpoint and delivery. One writer, eight-agent cap. Coordinator tracks 180 minutes and 18 calls including one demo, independent review, up to two repairs and main CI. Cost unknown. / 交接启动、中途和交付核对预算。一人编写，并发上限八个。协调方跟踪 180 分钟、18 次调用，含一次演示、独立评审、最多两次修复与主线验证。成本未知。

## 2026-12-18 · Batch 12 / 第十二批

Batch 12 · `relay/batch-12-12b987aa27` · `fe4dd06c` → `c35ca8db` · G3 WP-033B · REQ-097/099/103–105 · ADR-027/029. Partial Windows host demonstration of restricted offline editor patch history. / 第十二批在 Windows 主机局部演示离线编辑器补丁的受限结算历史。

`python -B -m tools.service_directory.settlement_demo` · The base viewer showed the decision and ceiling only. For patch-1 the original client now sees HELD → UNKNOWN → SETTLED(4500). From 12000 fictional micro-USD, available/held stayed 6000/6000 through retry and uncertainty, then 7500/0 through receipt replay. No sends or real charges. / 原视图仅展示决策及上限。原客户端现可查看同一调用从预留、未知到结算 4500 的过程。模拟总额 12000 微美元，重试和未知期间可用与预留保持 6000/6000，结算及回执重放后均为 7500/0。零发送、零实际扣费。

Windows Python 3.11.7 · `python -B -m unittest discover -s tools/placement` passed 30 and `python -B -m unittest discover -s tools/service_directory` passed 64, including 19 new regressions overall. Retry preserved the first record and handle. Reads exposed no receipt and moved no funds. Another client, ledger, invocation, forged handle and changed binding were rejected. Withdrawal preserved review but denied reuse. / 两套测试分别通过 30 和 64 项，共含新增回归 19 项。重试保留首条记录和句柄，读取不显示回执、不改变余额。拒绝其他客户端、账本、调用、伪造句柄及绑定替换。撤回后可复核但不可复用。

VISION, architecture §1, contract and ADR review · Single-process synthetic history grants no authority. Independent boot, removable profiles, identity, grants, revocation, quota, retry and recovery rules remain unchanged. No authentication, persistence, dispatch or payment. / 对照愿景、架构第 1 章、契约与决策记录，单进程模拟历史不授权。独立启动、可移除配置、身份、授权、撤权、额度、重试与恢复规则不变。不涉及认证、持久化、派发或支付。

Independent review, merge and exact main CI pending with the coordinator. QEMU and physical hardware untested. No gate advanced. All 118 CTS and 10 language evaluations remain `not_run`. / 独立评审、合并及主线精确提交验证待协调方处理。未测模拟器及实机，未推进门槛，118 项系统验收和 10 项语言评估仍未运行。

Checkpoint budget checked at intake, midpoint and delivery. Four modules, peak three workers, one checkpoint writer. Coordinator tracks totals against 180 minutes and 18 calls, reserving independent review, up to two corrections and main CI. Cost unknown. / 交接启动、中途及交付核对预算。四个模块，峰值三个并行开发会话，一名交接记录编写者。协调方按 180 分钟、18 次调用跟踪总量，预留独立评审、最多两次修复与主线验证。成本未知。

## 2026-12-18 · Delivery plan / 第十二至十四批交付计划

The owner renewed the mandate for batches 12–14 only. Each batch requires its own fresh intake, independent review, exact merge and main CI. Stop after 14. The local plan and owner instruction govern execution. This record grants no rights. / 项目所有者本次仅授权第十二至十四批。每批重新接收任务、独立评审并核验合并结果和主线 CI，第十四批结束后停止。执行依据为本地计划和所有者指令，本文不授予权限。

| Batch / 批次 | Demonstration and negative check / 演示与反例 |
|---|---|
| 12 · G3 WP-033B · REQ-103/104 | Connect a simulated reservation to the original restricted decision. Show unknown → settled, deny other clients and prevent repeat charges. / 将模拟预留绑定到原始受限决策，展示未知到已结算的变化，拒绝其他客户端访问并防止重复扣额。 |
| 13 · G3/G6 WP-030/060 · REQ-010/014/034/038 | Resume a fixed two-step local task on the same QEMU disk. Stop on a missing grant. Verify replay without duplicate quota use. / 在同一虚拟盘上重启并续跑固定两步任务，授权不足时停止，重放不重复扣额。 |
| 14 · G4/G6 WP-042/060 · REQ-018/034/045 | Compare snapshots of that task across boots. Verify history and reject reverse order without changing the active store. / 跨启动对照同一任务的快照，核对历史、拒绝倒序，保持活动存储不变。 |

BatchRelay v0.3 · Up to eight concurrent agents across roles, disjoint writers, shared context, 180 minutes and 18 model calls per batch including review and at most two repair rounds. Check the budget at intake, midpoint and before merge. Cost unknown. Continuous mode off. / 各角色合计并发最多八个，按范围分写，共享上下文。每批 180 分钟、18 次模型调用，含评审和最多两次返修。启动、中途与合并前核对预算。费用未知，持续模式关闭。

Keep the Windows harness, x86_64 and AArch64 guest evidence separate. No live AI, external effects, production identity, recovery authority, releases or gate changes. / 分别记录 Windows 测试环境和两种架构的来宾证据。不启用真实 AI 或外部副作用，不引入生产身份和恢复权限，不发布或推进门槛。

## 2026-12-18 · Batch 11 partial / 第十一批局部完成

Batch 11 · `relay/batch-11-b5161d0bfc` · `b5161d0b` → `70bee688` · G3 WP-033B · REQ-097/099/102–104 · ADR-027 and ADR-029 §6. Partial Windows host demo of synthetic editor patch consent and budget holds. / 第十一批在 Windows 主机局部演示编辑器补丁的模拟同意与额度预留。

Windows Python 3.11.7 · On the integrated revision, `python -B -m unittest tools.placement.test_placement tools.service_directory.test_selection` passed 28 unchanged cases. `python -B -m unittest discover -s tools/placement` passed 24 and `python -B -m unittest discover -s tools/service_directory` passed 51. Total 75 including 16 new regressions. / 集成版本复跑原有 28 项通过，两套测试分别通过 24 和 51 项，共 75 项，含新增回归 16 项。

`python -B -m tools.service_directory.preflight_demo` · Available/held in micro-USD went from 12000/0 to 6000/6000 under concurrent cloud holds and stayed there on retry. Unknown blocked retry and retained the hold. Settlement of 4500 released 1500. Receipt replay left 7500/0. / 可用与预留从 12000/0 变为 6000/6000，并发与重试仅预留一次。结果未知时拒绝重试并保留额度。结算 4500 释放 1500，重放回执仍为 7500/0。

Fresh directory and placement checks rejected the old cloud approval after peer reselection. Fresh approval failed at 8999 and held 9000 at 9000. Expiry and withdrawal left zero held. Invocation stayed denied. Zero sends or real charges. / 重新查询目录与调度后，改选个人域使原云端批准失效。重新批准后额度 8999 不足，9000 可足额预留。到期或撤回均无预留，调用仍被拒，零发送、零实际扣费。

VISION, architecture §1 and contract review · Separate synthetic use and spend consent grants no rights. Only ledger updates are atomic in memory. No authentication, durable intent, production settlement or exactly-once guarantee. Independent boot, removable profiles, identity, grants, revocation and production quota, retry and recovery remain unchanged. No gate advanced. / 对照愿景、架构第 1 章及契约，模拟使用与支出同意分开且不授权。仅账本更新在内存中原子执行，无认证、持久意图、生产结算或恰好一次保证。独立启动、可移除配置、身份、授权、撤权和生产配额、重试与恢复不变，未推进门槛。

Batch 11 · [PR #158](https://github.com/JayM0826/PAOS/pull/158) merged after independent AI review. [Main CI](https://github.com/JayM0826/PAOS/actions/runs/50248718860) passed six jobs at `d7889f8`. No new boot or board result. All 118 CTS and 10 language evaluations remain not_run. / 第十一批经独立 AI 评审后合并，主线该提交六项作业通过。未新增启动或实机结论，118 项系统验收与 10 项语言评估仍未运行。

## 2026-12-18 · Batch 10 partial / 第十批局部完成

Batch 10 · `relay/batch-10-fd34c8e84b` · `fd34c8e8` → `ca40486f` · G3/G5 WP-033B/053A · REQ-101–105 · ADR-027/029. Partial Windows host demo of restricted editor patch history. / 第十批在 Windows 主机局部演示编辑器补丁决策历史的受限复核。

Windows Python 3.11.7 · `python -B -m unittest discover -s tools/service_directory` passed 40 tests including 29 unchanged cases rerun separately and 11 new regressions. `python -B -m tools.service_directory.audit_demo` reproduced both choices. / 在集成版本单独复跑原有 29 项，再含新增 11 项共 40 项通过。演示复现两种选择。

Correction 1 after `380c376c` · Separate reads could hide missing or corrupt evidence for an unselected candidate. Capture and replay now validate the planner's single registry read per operation. Sequential changes to local-v1 reject bad capture or yield UNVERIFIABLE on replay. The temporary loader replacement is limited to this synchronous simulation. / 第一次修复前，分次读取可能漏检未选候选的缺失或损坏证据。现记录和复核均校验规划器当次唯一读取的数据。连续变更 local-v1 时，异常数据导致拒绝记录或复核无法验证。临时替换加载函数仅用于同步模拟。

Both clients selected cloud a-v1-fast (ceiling 6000), then personal domain a-v1-high (9000) when cloud egress closed. After withdrawal all four replays returned MATCH. Current lookup stayed denied before and after replay. Cross-client viewing failed. Changed egress or missing fixture returned UNVERIFIABLE. Zero sends. / 两个客户端均先选云端（上限 6000），禁云端外发后改选个人域（9000）。撤回后四次复核均匹配，复核前后当前查询均被拒，跨客户端不可见。外发限制变化或样本缺失均无法验证，零发送。

VISION, architecture §1 and contract review · Synthetic client checks and pinned inputs establish reproducibility only. No authentication, durable audit, new rights, invocation or billing. Independent boot, removable profiles, identity, grants, revocation, quota, retry and recovery unchanged. / 对照愿景、架构第 1 章及契约，模拟客户端与固定输入仅验证可复现性。无认证、持久审计、新授权、调用或计费。独立启动、可移除硬件配置、身份、授权、撤权、配额、重试与恢复均不变。

Checkpoint budget checked at intake, midpoint and delivery. One writer, no subagents. Within 180 minutes and 18 calls reserve independent re-review, one remaining repair and main CI. Coordinator tracks totals. Cost unknown. / 交接启动、中途、交付核对预算，单人无子代理。180 分钟和 18 次调用内预留独立复审、剩余一次修复及主线验证。协调方跟踪总量，成本未知。

Independent review and exact main CI pending. Linux/Rust, QEMU and physical hardware not run here. 118 CTS and 10 evaluations remain not_run. / 独立评审与主线精确版本 CI 待办，未运行 Linux、Rust、模拟器或实机。118 项系统验收与 10 项评估仍未运行。

## 2026-12-18 · Batch 9 partial / 第九批局部完成

Batch 9 · `relay/batch-9-3cddaccebd` · `3cddacce` → `f8585f69` · G3/G5 WP-053A/033B · REQ-009/033/034/101/102 · ADR-027 SD-01/06, ADR-029. Partial Windows host demo of rating expiry and publisher withdrawal. / 第九批在 Windows 主机局部演示评级到期与发布者撤回。

At `3cddacce`, selection at +60 returned NO_MATCH but directory description at +59 still succeeded. Now each review shares its clock with its directory. Client and publisher rewind fail. Invalid future withdrawals preserve time and pages. Omitted time follows the review clock and standalone directories retain snapshot behavior. / 基线第 60 秒无匹配后仍能回退到第 59 秒查详情。现每次评审与其目录共享独立时钟，拒绝客户端和发布者回退。无效未来撤回不改变时间或分页。省略时间沿用评审时钟，独立目录保留快照行为。

Windows Python 3.11.7 · `python -B -m unittest discover -s tools/service_directory` passed 29 tests. `python -B -m tools.service_directory` reproduced the `expiry` scenario. / 目录测试 29 项通过，演示复现到期场景。

Both clients shared one review. At +59 both paths returned SELECTED. At +60 required selection returned NO_MATCH and optional comparison returned NO_MODEL while the editor remained visible. Withdrawal that same second denied old cursors, both rechecks, description, invocation checks and mapping. Only the reader remained. Zero sends. / 双客户端共用一次评审，第 59 秒两路均选中，第 60 秒必选无匹配、可选无模型，编辑器仍可见。同秒撤回后旧游标、两路复核、详情、调用检查与映射均被拒，仅阅读器可见，零发送。

VISION and §1 review of the fixture diff found no contract, independent boot, removable profile, identity, grant, revocation, quota, retry or recovery changes. Discovery and selection grant no rights. No dispatch, billing or hardware activation. No gate advancement. / 对照愿景和第 1 章复核差异，契约、独立启动、可移除配置、身份、授权、撤权、配额、重试和恢复均未变。发现与选择不授权，不派发、不计费、不启用硬件，不推进门禁。

Independent review and exact main CI pending. Linux/Rust, QEMU and physical hardware not run here. 118 CTS and 10 evaluations remain not_run. / 独立评审与主线精确版本 CI 待办，未运行 Linux、Rust、模拟器或实机。118 项系统验收与 10 项评估仍未运行。

## 2026-12-18 · Batch 7 partial / 第七批局部完成

Deadline correction from `9757955` · A Windows Python socket pair with a three-second timeout returned EOF after a two-second delayed close, matching the daemon frame limit. Reinserting probe last raised `unexpected account sequence`. Connect and read now share a one-second monotonic deadline checked again after read. Malformed records retain order and must raise `missing current peer EOF`. Missing records are tested separately. / Windows 套接字模型复现三秒窗口接受两秒延迟关闭，重插探针误触顺序检查。连接前起算一秒，读取后复核时限。异常记录保序并核对 EOF 错误，缺失记录单测。

Windows recheck · `python -B -m unittest discover -s distribution/qemu` passed 34. Eight Git Bash syntax checks, four host checks below, diff hygiene and in-memory handover validation passed. No rustc or rustfmt here. Six native tests including delayed close and expired budget, Linux and both QEMU targets await independent review and coordinator verification. / Windows 通过 34 项测试、八项脚本语法、下列四项主机检查、差异与内存交接核验。本机无 Rust 编译及格式工具，含延迟关闭和时限耗尽的六项原生测试、Linux 与双架构模拟待独立评审和协调方验证。

Earlier review correction · At `f5e99d0`, calling `accounts.check` with the synthetic fixture accepted a missing unit and, after restoring it, UNAVAILABLE without peer closure evidence. The CI-only probe checks its credentials, connects without writing and requires EOF on a one-byte read. The immediately following authorized retry must preserve the exact Celsius receipt and counters except for one audit entry. / 评审修正前复现缺单位及补回单位后仅凭握手错误即通过。专用探针核实身份后只连接不发送，读取一字节须返回 EOF。紧接的授权重试必须保持精确摄氏回执和计数，仅增加一条审计。

Windows after correction · `python -B -m unittest discover -s distribution/qemu` passed 33, but malformed probe cases hit the order check as described above. Eight Git Bash `bash -n` checks, `git diff --check` and the four host checks below passed. Handover checked with HEAD substituted in memory only. Native rustc unavailable. Four Rust probe tests, Linux and both real QEMU runs await coordinator review. No physical tests. / 修正后 33 项离线测试通过，但探针异常用例误触顺序检查，见上文。八项语法、差异及下列四项主机检查通过。交接仅在内存替换基线复核。无本地 Rust 编译器，四项探针测试、Linux 与双架构模拟待协调方验证，未做实机测试。

Final review · VISION, §1, contract and ADR-024/025 remain compatible. The probe uses only the separate test boot. No new runtime authority, dispatch, gate or CTS changes. Intake, midpoint and delivery within the existing single-demo budget, cost unknown. / 复核愿景、架构首章、契约与决策，探针仅用于专用启动，不增加运行权限、派发或变更门禁与验收。三次预算检查均在单项演示限额内，费用未知。

From `b8bafc810370e094762a7c90f673446fb6f0c1bd` · G1/G6 WP-011/012/060 REQ-009/012/014/023. Batch 6 console used UID 65534. One [new boot](distribution/README.md) models 1101 serving 1102, rejecting 1103 in group 1200, EACCES, one charge across replay and revoked retry. / 第六批串口为单账户，本批新增一次分账户启动，验证同组拒绝、拒读、重试只扣一次及撤权拒绝。

Windows · Before edits, `python -B -m unittest discover -s distribution/qemu -p test_console.py` passed 7. After edits, `python -B -m unittest discover -s distribution/qemu` passed 31 including synthetic dual-target logs, duplicate records, changed receipts, excess charges and false denials. Git Bash `bash -n` passed on eight lab scripts. / 修改前七项串口测试通过，修改后共三十一项通过，含双架构合成日志、重复记录、回执篡改、超扣及伪拒绝。八项脚本语法通过。

VISION, architecture §1, contract and ADR-024/025 reviewed. Reuse clean_boot and read_boot. No changes to Core, recovery, optional hardware, archive requirements or formal gates. No application authentication, external effects or physical tests. Linux/Rust, Docker, both QEMU boots and main CI await coordinator review. Intake, midpoint and delivery within 180 minutes, one writer, no agents, review and main verification reserved, cost unknown. / 已复核愿景、架构首章、契约和决策，复用启动与解析逻辑。核心、恢复、可选硬件、归档和门禁不变。无应用认证、外部副作用或实机测试。Linux、容器、双架构模拟与主线 CI 待协调方核验。三次预算检查在限时内，单人无子代理，保留评审与主线复验，费用未知。

Host checks · `python -B` with `spec/validate.py`, `tools/verify_layout.py`, `tools/verify_bilingual.py` and `tools/verify_pilot.py` passed individually. Batch 8 parsed using the base SHA in memory. Coordinator replaces the marker before `python -B tools/verify_handover.py`. / 规范、布局、双语和独立原型检查分别通过。第八批摘要以基线提交在内存解析，协调方替换标记后正式验证交接。

## 2026-12-18 · Batch 6 restricted serial candidate / 第六批受限串口候选

Review correction on `256231a9c2453d11c40798c3d8712e33f6b8de93` · Before editing, an offline ICRNL model split malformed input into valid call and revoke verbs, and the actual verifier accepted REVOKED with receipt and result. After correction, the same discovery command below passed 29 tests. Git Bash ran the real parser with stubbed utilities and rejected both malformed frames per mode before quit. Both denials require the four typed daemon fields. All seven QEMU shell files passed `bash -n`. / 修改前主机模型复现回车转换导致误调用及撤权，验证器也接受携带回执和结果的拒绝。修正后下述命令通过 29 项测试。Git Bash 使用替代工具运行实际解析循环，两种模式各拒绝两条畸形输入后退出。两次拒绝严格限定守护进程四个字段及类型。七个脚本语法通过。

Integrator recheck · VISION §1 goals, contract and ADR-023/025 remain intact. Only the lab frames input and checks client errors more strictly. Automated LF cases precede the unchanged counters check. No emulator evidence yet. GitHub Linux and both QEMU runs follow review. Intake, midpoint and delivery remain within budget, cost unknown. / 集成复核愿景、架构首章、契约和既有决策，实验仅收紧分帧与错误核验。自动 LF 负例后检查计数不变。尚无模拟器实测，评审后待 Linux 和双架构 CI。三次预算检查均未超限，费用未知。

Original candidate from `bb0c3f0444e54f58a4e0f53a482761db9713dc98`. G1/G6 WP-060/011/012 · REQ-009/012/023/038/039. Before, scripted boots only. Now [one optional demo](distribution/README.md) drives the same mock through a fixed UID 65534 loop. / 以上述版本为基线，仅本地未暂存。原为脚本启动，现新增一项可选演示，以普通来宾账户通过固定指令访问同一模拟服务。

- Windows · `python -B -m unittest discover -s distribution/qemu` passed 22 before and 27 after. Synthetic x86_64/aarch64 logs model queued → saved → reboot → equal replay → REVOKED with one charge. Negative fixtures reject duplicate prompts, repeated boot IDs, altered receipts, charge or denial. Git Bash `bash -n` passed separately for boot, build, init, stage and console scripts. / Windows 主机测试由 22 项增至 27 项，均通过。双架构合成记录覆盖排队、保存、重启、相同回执和撤权拒绝，扣额一次。负例拒绝重复提示、相同启动标识及被篡改的回执、扣额或拒绝结果。五个脚本语法通过。
- `python -B` with `spec/validate.py` and `tools/verify_{layout,bilingual,pilot}.py` individually passed. Batch 7 parsed with a substitute SHA in memory. Final `python -B tools/verify_handover.py` awaits coordinator baseline. / 规范、布局、双语与独立模拟检查通过。第七批使用内存占位提交解析，正式交接待协调方填入基线后核验。
- Integrator review against VISION, §1, contract and ADR-023/025/028 · Guest packaging stays in the QEMU fixture. Direct boots reuse verified inputs, local grant checks and receipt binding. Replay adds audit rows. No Core, transport, recovery, hardware profile or archive format changes. / 集成复核愿景、架构、契约和决策。仅修改模拟夹具，复用已核验启动输入、本地授权及回执绑定，重放增加审计记录。核心、传输、恢复、硬件配置和归档格式不变。
- Partial. Linux/Rust, Docker, real serial evidence on both QEMU targets and main CI pending coordinator verification. No physical tests, application authentication, external dispatch, CTS or gate advancement. Intake, midpoint and delivery within 180 minutes, one demo, zero subagents, implementation and offline regression complete, third stream reserved for independent review and main checks. Tokens and cost unknown. / 局部完成。Linux、Rust、容器、双架构真实串口及主线 CI 待协调方验证。未做实机、应用认证或外部派发，验收及门禁不变。开始、中段、交付均在 180 分钟内，一项演示，零子代理，实施与离线回归完成，第三条工作线保留给独立评审及主线复验。用量和费用未知。

## 2026-12-18 · [Batch management and handover / 研发管理与会话交接 #145](https://github.com/JayM0826/PAOS/issues/145)

**Engineering demonstration / 研发流程演示** · From `a6952e8`, `fa35c3d` adds [three session roles, product milestones, budgets and architecture review](management/BATCHES.md). `b33f8f5` generates the [batch 6 brief](management/HANDOVER.md) from nine bilingual fields plus Git context. Previously the checker only inspected the handover structure and local links. Now CI previews the brief and tests rejection cases. / 本次明确三层会话职责、产品里程碑、预算和架构审核。原检查只核验交接结构与本地链接，现从九个字段和 Git 状态生成第六批摘要，CI 自动预览并检查拒绝路径。

- [Local commands / 复现命令](management/HANDOVER.md) · Windows, Python 3.11.7 and Git 2.24.1. All 15 tests passed. Preview selected batch 6 with eight as the ceiling. Batch 5 and live intake on a topic branch each exited 2. / Windows 环境下 15 项测试通过。预览识别第六批与并发上限八。请求第五批或在开发分支执行主线核验均按预期以 2 退出。
- Independent review reproduced acceptance of a leading-space path and a branch switch at the same commit during remote lookup. Rechecks now preserve exact paths and require clean main before and after the lookup. Tests also cover renamed files, duplicate headings, dirty state, unavailable and shifted remotes and unrelated history. / 独立审核复现前导空格路径及远端查询期间切换同提交分支的误判。现按原路径核验，并在查询前后确认主线干净。另覆盖重命名、重复标题、本地改动、远端不可达或已变化、历史分叉等情形。
- Scope / 范围 · One management change. Local execution, documentation and independent review stayed below eight simultaneous subagents. Exact cost is unknown. Product behavior, system gates and canonical tests are unchanged. The optional external coordinator was neither installed nor run. / 本次只交付一项管理改进，工具、文档与独立复核的子 Agent 并发低于八，实际费用未知。产品行为、系统阶段和正式验收未改变，未安装或运行外部调度器。
- Record candidate and actual main checks on [#145](https://github.com/JayM0826/PAOS/issues/145) and its PR. Preserve the previous checkpoint at [#144](https://github.com/JayM0826/PAOS/blob/a6952e8/management/HANDOVER.md). / 候选及实际主线的检验记录见 #145 与关联 PR，保留 #144 交接快照。

## 2026-12-18 · [CI pins / 工作流依赖 #108](https://github.com/JayM0826/PAOS/pull/108) · [Micro #122](https://github.com/JayM0826/PAOS/pull/122)

[Review #143](https://github.com/JayM0826/PAOS/pull/143) merged as `41318b2`. Both parents, the tested merge and the actual main tree were checked. [Push Linux](https://github.com/JayM0826/PAOS/actions/runs/50197840128), [push boot](https://github.com/JayM0826/PAOS/actions/runs/50197840191), [PR Linux](https://github.com/JayM0826/PAOS/actions/runs/50197843247) and [PR boot](https://github.com/JayM0826/PAOS/actions/runs/50197843177) passed 16 jobs. All 16 evidence archives were replayed. [Main Linux](https://github.com/JayM0826/PAOS/actions/runs/50199037898) and [main boot](https://github.com/JayM0826/PAOS/actions/runs/50199037822) are tracked on #142. / 已核对主线合并提交的双亲和受测文件树。分支与预合并的 16 个作业通过，16 份归档均复验。主线检查记录见 #142。

- REQ-073 · `398b607` integrates #108. The four upstream tags matched the full action commits via `git ls-remote --tags`. Existing test jobs, paths and read-only permissions were preserved. / 四个上游版本标签与完整提交一致，保留现有测试、触发路径和只读权限。
- REQ-072 · `e6248b1`, `2167c84`, `489ca1d`, `1fa2837` integrate and refine #122. Under GCC 14.2.0, compare each of 12,500 in-range half-cent values and the adjacent binary64 values on both sides to an independent oracle. Multiply once by 100, then round the magnitude using its fractional part and restore the sign. Across 37,500 inputs the earlier C code differed twice, immediately inside ±0.005. The new result matched every case. / 在 12,500 个中点及其两侧相邻浮点数上，按缩放一次后的小数部分独立复算。旧实现有两处偏差，修复后 37,500 项均吻合。
- With `-DNDEBUG`, changing the expected result for 0.125 from 13 to 15 previously succeeded. It now fails. Fast-math and finite-only builds are rejected. The shell check rejected absent, failed, duplicate and contradictory vector results. See [the review](https://github.com/JayM0826/PAOS/issues/105) for final host and emulator CI. / 关闭断言后篡改预期结果，旧版误过，新版拒绝。两种不兼容浮点选项及四种异常向量记录均被拒绝。最终主机及仿真结果见 #105。

The C conversion is local to the benches. It assumes the default non-trapping environment and nearest rounding at each call. No physical-board qualification, wire change or system CTS claim. / 本次仅确定台架 C 接口，调用时须保持默认非陷阱环境与最近舍入。未作实机认证、线协议变更或系统验收结论。

## CI action dependency pins, 2026-12-12

All external actions referenced by `.github/workflows/` now use full commit SHAs: `actions/checkout` v7.0.1 (`3d3c42e5aac5ba805825da76410c181273ba90b1`), `actions/setup-python` v7.1.0 (`6d4fd22b20465ccc0f7354476588e8df7c9ca0e0`), and `actions/setup-node` v7.2.0 (`8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce`). The existing `actions/upload-artifact` v7.0.2 pin remains unchanged. The selected upstream release commits are verified on GitHub, and their tag targets were checked directly against the official action repositories. All three PR workflows passed: [spec and Rust pilot CI](https://github.com/JayM0826/PAOS/actions/runs/49008819032), [QEMU boot lab on x86_64 and ARM64](https://github.com/JayM0826/PAOS/actions/runs/49008818956), and [Micro sensor bench builds](https://github.com/JayM0826/PAOS/actions/runs/49008819119). This records locked workflow dependencies for REQ-073. It does not pin the hosted runner image or change PAOS runtime behavior; all 89 canonical system CTS remain `not_run`. [PR #108](https://github.com/JayM0826/PAOS/pull/108)

## CI 工作流依赖固定，2026-12-12

`.github/workflows/` 中引用的外部 Actions 现在全部采用完整提交 SHA：`actions/checkout` v7.0.1（`3d3c42e5aac5ba805825da76410c181273ba90b1`）、`actions/setup-python` v7.1.0（`6d4fd22b20465ccc0f7354476588e8df7c9ca0e0`）和 `actions/setup-node` v7.2.0（`8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce`）。现有 `actions/upload-artifact` v7.0.2 固定版本保持不变。GitHub 将所选上游发布提交标记为已验证；其标签目标也已直接对照官方 Action 仓库核实。PR 三条工作流全部通过：[规范与 Rust 试点 CI](https://github.com/JayM0826/PAOS/actions/runs/49008819032)、[x86_64 与 ARM64 QEMU 启动实验](https://github.com/JayM0826/PAOS/actions/runs/49008818956)、[Micro 传感器构建](https://github.com/JayM0826/PAOS/actions/runs/49008819119)。这是 REQ-073 工作流依赖锁定证据；没有固定托管 runner 镜像，也不改变 PAOS 运行逻辑；89 项规范系统 CTS 仍全部为 `not_run`。[PR #108](https://github.com/JayM0826/PAOS/pull/108)

## WP-060 Action-pin revalidation after main sync, 2026-12-15

After synchronizing [PR #108](https://github.com/JayM0826/PAOS/pull/108) with `main` at `a9ed1b8`, code/workflow head `9402d61` preserves the current separate-account and ext4 CI jobs. All 16 external `uses:` references across the three workflows point to full 40-character commit SHAs. Each selected SHA was checked against its official action release tag with `git ls-remote`. Push Rust/spec/pilot CI [#49454010379](https://github.com/JayM0826/PAOS/actions/runs/49454010379) and QEMU [#49454010289](https://github.com/JayM0826/PAOS/actions/runs/49454010289) passed. PR Rust/spec/pilot [#49454013809](https://github.com/JayM0826/PAOS/actions/runs/49454013809), dual-architecture QEMU [#49454013816](https://github.com/JayM0826/PAOS/actions/runs/49454013816), and Micro host/ESP-IDF/Zephyr checks [#49454013829](https://github.com/JayM0826/PAOS/actions/runs/49454013829) passed. These validate the current workflows and pinned actions; all 89 canonical CTS remain `not_run`.

## WP-060 主线同步后的 Action 固定版本复核，2026-12-15

[PR #108](https://github.com/JayM0826/PAOS/pull/108) 已同步至 `main` 的 `a9ed1b8`。代码/工作流头部 `9402d61` 保留了当前的分账户后台和 ext4 CI 任务。三个工作流的 16 处外部 `uses:` 均固定为完整 40 位提交 SHA；每个 SHA 均用 `git ls-remote` 对照官方 Action 发布标签核验。推送 Rust/规范/原型 CI [#49454010379](https://github.com/JayM0826/PAOS/actions/runs/49454010379) 与 QEMU [#49454010289](https://github.com/JayM0826/PAOS/actions/runs/49454010289) 均通过。PR Rust/规范/原型 [#49454013809](https://github.com/JayM0826/PAOS/actions/runs/49454013809)、双架构 QEMU [#49454013816](https://github.com/JayM0826/PAOS/actions/runs/49454013816) 及 Micro 主机/ESP-IDF/Zephyr 检查 [#49454013829](https://github.com/JayM0826/PAOS/actions/runs/49454013829) 均通过。这证明当前工作流与 Action 固定引用通过检查；89 项规范 CTS 仍全部为 `not_run`。

## 2026-12-18 · [Integration review / 集成复核 #143](https://github.com/JayM0826/PAOS/pull/143)

[Decision and independent PRs / 决策与独立变更](management/INTEGRATION-REVIEW.md) · [Commands / 命令](management/HANDOVER.md) · [Final checks / 最终复验](https://github.com/JayM0826/PAOS/issues/142)

Specialist review of `84372f9` found two blockers despite passing CI. Core reproduced replay after a migrated nonempty daemon history lost its binding. `1a03c17` rejects replay, reads and snapshots while preserving valid legacy data. The ext4 collector could replace existing files with elevated permissions. `a8259e2` isolates the socket, drops privileges after collection and creates reports exclusively. The Linux job checks link handling and requires evidence.

专项复核在原 CI 通过后发现两项阻塞。迁移后的非空后台日志丢失绑定时仍能重放，修复后重放、读取与快照均拒绝异常记录，旧版合法数据保持兼容。ext4 采集工具原可高权限覆盖已有文件，现隔离套接字，采集完成后降权并独占创建报告。Linux 作业检查链接处理并要求归档证据。

Three regression sets failed before correction. `85374a6` retires stale offline sessions even with invalid timestamps. `45d7574` checks the complete placement decision and integer charges. `b22f833` requires a single exact GRUB selection before Linux. Windows GNU Rust passed 89 tests with two ignored, plus format, build, Clippy, scale replay and four SQLite write omissions. QEMU unit tests passed 22/22 and the stricter reader accepted both [earlier boot archives](https://github.com/JayM0826/PAOS/actions/runs/50194720665). These archives only cover the earlier commit. Check #143 for the revised head, merge tree, reviewer roles and final results.

另三组回归先复现失败再修复。时间戳无效时仍须关闭失效会话，调度须核对完整决策与整数费用，Linux 启动前只能有一条精确的 GRUB 选择记录。Windows GNU Rust 通过 89 项、忽略 2 项，格式、构建、Clippy、规模回放及四处 SQLite 写入遗漏检查通过。QEMU 单测通过 22 项，严格读取器也接受两个架构此前的启动归档。旧归档只对应旧提交。最新提交、合并文件树、复核分工和最终结果见 #143。

## 2026-12-18 · [Batch 5 / 第五批 #142](https://github.com/JayM0826/PAOS/issues/142)

[Integration review / 集成评审](management/INTEGRATION-REVIEW.md) · [Reproduce / 复现](management/HANDOVER.md) · [Requirements / 需求](docs/TRACEABILITY.md). From [#141](https://github.com/JayM0826/PAOS/pull/141) `85c5930` against main `6c895e7`. The four earlier drafts had 58 successful jobs across 15 workflows at intake. See #142 for the final push and PR revisions. / 本批从第四批候选继续，直接对照主线。接手时前四份草稿共 15 条工作流、58 个作业通过。最终推送与 PR 受测版本见 #142。

**Development CI / 研发验证** · `ea3e064` · [Linux and ext4 6/6](https://github.com/JayM0826/PAOS/actions/runs/50192705184) · [QEMU 2/2](https://github.com/JayM0826/PAOS/actions/runs/50192705012). On each Linux architecture, 118 Rust tests passed and six were ignored. The pilot charged one mock quota unit across 100 replays and denied a revoked grant. Independent downloads matched GitHub's archive hashes. Both boot archives replayed and rejected seven altered records each. CI compared actual kernel, initramfs and EFI bytes. The archives contain records and logs only. Verified six ext4 traces covering 1/2/4 KiB blocks with default mounts and `noatime`.

两个 Linux 架构各通过 118 项 Rust 测试、忽略 6 项。100 次重放只消耗一次模拟配额，撤权后拒绝调用。独立下载的归档摘要与 GitHub 记录一致。两份启动归档回放成功，每份均拒绝 7 组篡改。CI 核验了实际内核、初始文件系统和 EFI 字节，归档只能复核记录与日志。另核对三种块大小、两种挂载配置共 6 份 ext4 记录。

| Work / 工作 | Findings and evidence / 发现与证据 |
|---|---|
| WP-002/011 | 23 offline tests. An inherited or mixed writer closes the session. Reconnection needs fresh admission and cannot undo a revoked grant. Linux still verifies accounts. / 23 项离线测试。继承连接或混写使会话失效，重连须重新准入，不能恢复已撤销授权。Linux 仍按账户识别。 |
| WP-012/030/042 | Reproduced skipped writes, duplicate event keys, false simulated results, a lost daemon binding turning into direct replay and legacy labels hiding journals. Regressions now reject the damage. Exercised 12 skipped degradation and recovery writes. Four CLI fault cases reopened unchanged, then retried and replayed with one charge. Reopening restored the append-only trigger, so fixture repair repeats the isolated fault setup. / 复现并修复漏写、重复事件字段、模拟标志被改、后台绑定丢失后误走直接重放及旧标签掩盖日志。另覆盖 12 种降级与恢复漏写。四种命令行注入重开后状态不变，重试和重放只扣一次。重开会恢复只追加触发器，修复测试样本时复用隔离注入步骤。 |
| WP-012 · [Measurements / 测量](docs/PILOT-001.md) | Windows debug sample at `ea3e064`. First/last page medians in µs and one export in ms were 3295/4022 and 244 for 1 run, 3118/2576 and 522 for 100 runs. No wall-clock threshold. In a separate SQLite 3.43.1 probe, seven rows took 275 VM steps with or without 10,000 other rows. A synthetic 10,000-row target took 280,079 steps. / Windows 调试构建分别测 1 次和 100 次运行，记录首尾页中位数与单次导出耗时，不设时间门槛。独立 SQLite 探针中，目标 7 行时增加 1 万行其他记录仍为 275 步，单流合成 1 万行时为 280,079 步。 |
| WP-033A/B, WP-053A | Confirmed the nine original trials still expire. Nine separate fictional observations enable selection during a 60-second directory window. Cross-checked 6,400 standalone decisions and 512 combinations of cumulative restrictions. Six injected stale or misbound `NO_MATCH` results exposed a weak status-only assertion. The full decision is now checked. / 原九轮观测仍按时失效。另九轮模拟观测仅在目录的 60 秒窗口内可选。交叉核对 6,400 次独立决策和 512 组累积限制。原先只核对状态会漏掉六组残留或错绑字段，现已比对完整结果。 |
| WP-060/062 | [UEFI worksheet](hardware/ports/nuc11-review.json) returned the expected exit 1, 36 gaps, `blocked` and no activation. No hardware or media access beyond synthetic test files. / UEFI 样表按预期退出 1，列出 36 项缺口，保持阻塞且禁止激活。仅使用离线样例文件，没有实机探测或介质写入。 |

**Local checks / 本地验证** · Windows GNU Rust/Cargo 1.100.1 at `ea3e064` passed formatting, locked build, 88 tests and Clippy with warnings denied. Two tests were ignored. At `ea2d4c5`, Python 3.11.7 passed 11 validation scripts, 121 unit tests, README pagination and clean intelligence reporting. Six shell scripts passed syntax checks. The Windows and Linux intelligence observations matched. / Windows 通过格式、锁定构建、88 项测试及严格 Clippy，忽略 2 项。文档检查点通过 11 个校验脚本、121 项 Python 测试、README 分页和干净检出报告，6 份脚本语法合格。Windows 与 Linux 的智能调度观察结果一致。

**Limits / 边界** · No production application identity, live model or provider, real payment, physical power-loss test, board approval or release. The 118 Rust tests per Linux architecture are separate from the 118 formal system CTS. All 118 CTS and 10 language evaluations remain `not_run`. / 未实现生产应用身份，未接入真实模型、供应商或支付，未做实机断电、板卡批准或发布。各 Linux 架构的 118 项 Rust 测试与 118 项系统验收分开计数。全部系统验收和 10 项语言评估均未运行。

## 2026-12-18 · [Batch 4 / 第四批 #140](https://github.com/JayM0826/PAOS/issues/140)

Base [#139](https://github.com/JayM0826/PAOS/pull/139) at `5fa4120`. [Integration history / 集成历史](management/INTEGRATION-REVIEW.md) · [Reproduction / 复现](management/HANDOVER.md) · [Requirements / 需求](docs/TRACEABILITY.md). Check #140 for the final branch and PR checks. / 基线为第三批评审分支，最终分支和 PR 按 #140 所列受测提交核对。

At `30237be`, all six [Linux and ext4 jobs](https://github.com/JayM0826/PAOS/actions/runs/50181997632) and both [QEMU jobs](https://github.com/JayM0826/PAOS/actions/runs/50181997634) passed. Each Linux architecture reported 101 Rust tests passed and 6 ignored, 100 replays with a single charge and `REVOKED` after withdrawal. Downloaded archives matched their GitHub digests. Both boot archives passed replay and rejected altered CLI and initramfs digests separately. All six ext4 summaries were reproduced from traces for 1024, 2048 and 4096 byte blocks with default and noatime mounts.

首轮 Linux、ext4 与 QEMU 共 8 个作业通过。两种 Linux 架构分别通过 101 项 Rust 测试、忽略 6 项，重放 100 次只扣一次额度，撤权后返回 `REVOKED`。下载包摘要符合 GitHub 记录。两个架构的启动归档均能回放，分别修改程序与初始文件系统摘要时均被拒绝。按三种块大小及默认与 noatime 挂载配对，从跟踪记录复算了全部六份 ext4 摘要。

| Work / 工作 | What changed and how it was checked / 改动与验证 |
|---|---|
| WP-012/042, WP-030 | Invalid event origins and sequences block appends. A skipped mandatory SQLite insert rolls back the write or migration. A receipt bound to a daemon call cannot advance a direct named plan. / 异常起点及序号阻止追加事件，必需记录未写入时回滚操作或迁移。后台调用回执不能推进直接命名计划。 |
| WP-002/011 | [ADR-030](spec/adr/ADR-030-application-identity.md) compares admitted and current senders offline. Changed process identity returns `UNAUTHENTICATED` in the model. The existing Linux mock still permits a same-account child to use the inherited session. / 离线比对准入进程与发送进程，进程变化时模型拒绝。实际 Linux 原型仍允许同账户子进程沿用继承连接。 |
| WP-033A/B, WP-053A | Nine observations reproduce all three fictional ratings. The 25 decisions match the independent oracle. Both clients see two revisions. Revoking one client blocks its search, continuation, description and mapping independently. Directory time rejects expired ratings. / 九轮模拟观测复算三份评级，25 项选择与独立校验一致。两个客户端各见两项，撤权分别阻止搜索、翻页、详情与映射。按目录时间拒绝过期评级。 |
| WP-060/062 | One build path produces the ISO and initramfs for both architectures. The build record marks guest boot untested. A later check re-reads the live EFI bytes because two matching but incorrect digests can agree in an archive. [Physical candidates](hardware/ports/WP-062-first-board-review.md) are unselected. / 两种架构共用构建入口，单独构建标明未启动。归档内两份错误摘要可能一致，因此后续检查再读现场 EFI 字节。尚未选定实机。 |
| QA | [Partial reports](cts/README.md) link 12 definitions and require clean CI sources. Regression tests caught false positives when a denied description hid a leaked search page or a correct selection masked a wrong price or revision. / 局部报告关联 12 个条目，CI 要求干净检出。回归覆盖详情拒绝掩盖搜索泄露，以及选型正确却返回错误价格或版本的假通过。 |

Windows GNU Rust 1.100.1 passed formatting, locked build, 73 tests and Clippy with warnings denied. Two tests were ignored. At `d18c168`, Windows Python 3.11.7 passed 11 validation scripts, CLI audit pagination and 90 tests across board design (7), port preparation (5), QEMU (17), application identity (16), placement (19), service directory (9) and report generation (17). The offline report recorded a clean checkout. Six shell scripts passed syntax checks. No physical run or live provider. The 118 system CTS and 10 language evaluations remain `not_run`.

Windows Rust 格式、锁定构建、73 项测试和禁止警告的 Clippy 均通过，忽略 2 项。Python 通过 11 个校验脚本、命令行审计翻页及 90 项测试，覆盖板卡设计、移植准备、QEMU、应用身份、调度、服务目录与报告。离线报告确认干净检出，6 份脚本语法检查通过。未进行实机或在线供应商测试，118 项系统验收与 10 项语言评估均未运行。

## 2026-12-17 · [Batch 3 / 第三批 #138](https://github.com/JayM0826/PAOS/issues/138)

**Follow-up in [#139](https://github.com/JayM0826/PAOS/pull/139)** · The [first QEMU run](https://github.com/JayM0826/PAOS/actions/runs/50175919660) passed on both architectures. Its original migration digests matched the independent builds. A copy with an all-zero current CLI digest still passed the old check. `31d23e2` now checks both rebuilt executables, the boot initramfs, four ordered migration records and their current digests. All 13 QEMU unit tests passed. Both downloaded archives passed replay, and both rejected separate current CLI and initramfs digest changes. No ISO is stored in these archives.

**[评审补充](https://github.com/JayM0826/PAOS/pull/139)** · 首轮双架构 QEMU 通过。原始迁移摘要与独立构建记录一致，但在副本中将当前程序摘要替换为全零，旧检查仍通过。`31d23e2` 增加对两个重构建程序、启动初始文件系统、四条有序迁移记录及当前版本摘要的核对。13 项 QEMU 单测均通过。两份下载归档回放通过，分别修改当前程序或初始文件系统摘要时均被拒绝。归档不包含 ISO。

Base [#137](https://github.com/JayM0826/PAOS/pull/137) at `3c294a3`. [Traceability / 需求追踪](docs/TRACEABILITY.md) · [Reproduction / 复现](management/HANDOVER.md). The first [Linux and ext4 run](https://github.com/JayM0826/PAOS/actions/runs/50175919516) at `ebee424` passed all six jobs. Each Linux architecture reported 96 Rust tests passed and 6 ignored. The three ext4 block sizes ran with default and noatime mounts. / 首轮双架构 Linux 与 ext4 的 6 个作业通过。两种架构分别通过 96 项 Rust 测试、忽略 6 项。三种块大小均覆盖默认及 noatime 挂载。

| Change / 改动 | Evidence and limits / 证据与边界 |
|---|---|
| WP-011 | The child process reused its parent's connected socket under the same UID. Replay succeeded before revocation and was denied afterward. Reserved IDs and signed account strings are rejected. / 同 UID 子进程可沿用父进程连接，撤权前可重放，撤权后被拒绝。拒绝保留编号和带符号账户参数。 |
| WP-012/042 | A sequence of 2.5 could pass count and endpoint checks outside the requested page. The fix also catches missing, duplicated or misplaced creation events while accepting incomplete migrated histories. Windows GNU Rust 1.100.1 passed 68 tests, 2 ignored. Formatting, locked build and Clippy with warnings denied passed. / 原先序号 2.5 在页外可能绕过总数和首尾检查。现拒绝此类序号和缺失、重复、错位的创建事件，保留合法迁移历史。Windows 通过 68 项，忽略 2 项，格式、锁定构建与 Clippy 通过。 |
| WP-033 | [Offline planner](tools/placement/README.md) matched all 25 cases and the independent oracle. Nine selections, ten no-match, three invalid targets, two no-model decisions and one separate review. Only one rating is recalculated. / 离线调度与 25 份预期及独立校验器一致，选中 9 项、无匹配 10 项、目标无效 3 项、无需模型 2 项、单独评审 1 项。仅复算一份评级。 |
| WP-062 | Both [previous archives](https://github.com/JayM0826/PAOS/actions/runs/50124554189) replayed. Altering either UEFI boot flag failed verification. Only a [new live run](https://github.com/JayM0826/PAOS/actions/runs/50175919660) can check the EFI bytes in the ISO. / 第二批两份归档回放通过，篡改任一架构的 UEFI 启动标志均被拒绝。镜像内 EFI 字节须由现场作业核对。 |
| QA | [Partial checks](cts/README.md) cover CTS-014/038/049. Each Linux report at `ebee424` records 100 replays across restart, one charge and denial after revocation. `cbd0ca3` additionally rejects changed case definitions and rechecks the target digest. / 三项局部检查。首轮两份 Linux 报告各记录跨重启重放 100 次、扣额一次与撤权拒绝。后续提交增加用例定义变化保护和目标摘要复核。 |

Python 3.11.7 on Windows passed 11 validation scripts, 7 board design, 5 port, 13 QEMU evidence, 11 placement and 5 report tests plus CLI pagination. See #138 for final head workflows and review status. No physical device, provider dispatch or migration approval. All 118 system CTS remain `not_run`. / Windows 通过 11 个校验脚本、7 项板卡设计、5 项移植、13 项 QEMU 证据、11 项调度、5 项报告测试及 CLI 翻页检查。最终提交的工作流与评审见 #138。未开展实机或真实供应商调用，未批准生产迁移，118 项系统 CTS 仍未运行。

## 2026-12-17 · [Batch 2 / 第二批 #136](https://github.com/JayM0826/PAOS/issues/136)

The candidate combines #133, #135 including #134, and #128 above #132. All first-batch head checks were rechecked. At `179143b`, the Rust tree matched `504ddc0` and the spec matched `8c01eed`. This is a review branch. / 以 #132 为基线，复核首批分支检查并按依赖整合。新增改动前 Rust 与首批实验一致，规范与 v0.5 一致。此为候选分支。

| Area / 范围 | Reproduction and result / 复现与结果 |
|---|---|
| WP-011 | `0ff6f5e` moves the kernel peer check before allocation. The [first Linux run](https://github.com/JayM0826/PAOS/actions/runs/50123243121) passed both architectures and three paired ext4 block sizes at `5400749`. / 分配会话前核验对端账户。首轮双架构 Linux 和三组 ext4 配对测试通过。 |
| WP-012/030 | Before the fixes, a direct second step succeeded without a first step, and a later step succeeded after an earlier grant expired. `1698071` tests gaps, reopen, replay, quota and request-specific denial audits. Windows GNU Rust 1.100.1 passed 67 tests, 2 ignored. Formatting, locked build and Clippy with warnings denied passed. / 修复前复现越序和前序过期后继续执行。修复后覆盖重开、重放、扣额及按请求核对拒绝审计。Windows 通过 67 项，忽略 2 项。格式、构建、Clippy 通过。 |
| WP-033/053 | One synthetic match, 29 mismatches and 3 ambiguous tables rejected. No live provider or grants. / 虚构条目匹配 1 项，拒绝 29 项不匹配及 3 组歧义映射，未接入真实服务或授权。 |
| WP-062 | Merged archive test initially failed on a missing reserve log. Isolated the summary fixture while retaining the full QEMU workflow. Python 3.11.7 passed 11 checks, 7 board design tests, 5 port checks, 10 boot evidence tests and a separate CLI pagination smoke test. / 合并后归档单测曾缺少预留区日志，已隔离模拟输入并保留完整启动验证。通过 11 项校验、7 项设计测试、5 项移植检查、10 项启动证据测试及独立 CLI 翻页验证。 |

See [commands and branch handover / 命令与交接](management/HANDOVER.md) and #136 for the final SHA and CI links. A clean test run does not authorize a production migration. Physical evidence and all 118 system CTS remain `not_run`. / 最终提交和远端证据见任务记录。通过检查不授予生产迁移权限。未进行实机及系统 CTS 验收。
## Latest ext4-v2 lifecycle stack synchronization, 2026-12-16

PR #125 now targets PR #124 head `9ec8468` at code/test head `520a933`. This documentation-only follow-up does not change runtime code. Its Rust/spec/pilot/ext4 PR CI [#49711968805](https://github.com/JayM0826/PAOS/actions/runs/49711968805), dual-architecture QEMU PR CI [#49711968711](https://github.com/JayM0826/PAOS/actions/runs/49711968711), and matching push runs [#49711961008](https://github.com/JayM0826/PAOS/actions/runs/49711961008) and [#49711961076](https://github.com/JayM0826/PAOS/actions/runs/49711961076) all passed. The integrated branch includes the ext4 durable-intent fence and the pilot-3 lifecycle journal. The migration still requires every older writer to stop and the database to remain offline through startup migration.

PR #128 is also synchronized with PR #124 head `9ec8468` at head `c932c38`. Its ext4/Rust PR matrix [#49711970235](https://github.com/JayM0826/PAOS/actions/runs/49711970235), push Rust matrix [#49711961191](https://github.com/JayM0826/PAOS/actions/runs/49711961191), and dual-architecture QEMU push run [#49711961173](https://github.com/JayM0826/PAOS/actions/runs/49711961173) passed. PRs #124, #125 and #128 remain open and unmerged. Disposable CI evidence does not qualify physical power loss or production reserve sizing; all 89 canonical CTS remain `not_run`, and CTS-049 remains incomplete.

## 最新 ext4-v2 与生命周期日志分支同步，2026-12-16

PR #125 现以 PR #124 头部 `9ec8468` 为基线，代码/测试集成头部为 `520a933`；本次仅更新文档，不修改运行时代码。Rust/规范/原型/ext4 PR CI [#49711968805](https://github.com/JayM0826/PAOS/actions/runs/49711968805)、双架构 QEMU PR CI [#49711968711](https://github.com/JayM0826/PAOS/actions/runs/49711968711)，以及对应推送运行 [#49711961008](https://github.com/JayM0826/PAOS/actions/runs/49711961008) 和 [#49711961076](https://github.com/JayM0826/PAOS/actions/runs/49711961076) 均已通过。集成分支同时包含 ext4 持久写入意图保护与 pilot-3 生命周期日志。迁移仍要求停止所有旧版写入程序，并在启动迁移期间保持数据库离线。

PR #128 也已同步至 PR #124 头部 `9ec8468`，当前头部为 `c932c38`。其 ext4/Rust PR 矩阵 [#49711970235](https://github.com/JayM0826/PAOS/actions/runs/49711970235)、推送 Rust 矩阵 [#49711961191](https://github.com/JayM0826/PAOS/actions/runs/49711961191) 与双架构 QEMU 推送运行 [#49711961173](https://github.com/JayM0826/PAOS/actions/runs/49711961173) 均已通过。PR #124、#125 和 #128 都保持开放且未合并。这些一次性 CI 证据不构成实物断电资格验证，也不能确定生产预留容量；89 项规范 CTS 仍全部为 `not_run`，CTS-049 尚未完成。

## WP-012 synchronized ext4/lifecycle stack, 2026-12-16

The lifecycle-journal branch was eight commits behind the latest ext4 base. Merge head `8c24dc5f7f1fed51264119f0f7f7aaba09271855` now integrates PR #124 documentation head `4acd0f4f80c8a69de512016dd51056291a0b43ff` and its runtime parent; source and base code merged without conflicts. Documentation conflicts were resolved while retaining both the lifecycle identity-guard record and the ext4 fail-closed review. Independent read-only review of the integrated journal found no high-confidence blocking defect in transaction ordering, migration, bounded event paging, or snapshot validation.

Integrated Rust/spec/pilot/ext4 CI [#49680524492](https://github.com/JayM0826/PAOS/actions/runs/49680524492) passed, including x86_64/ARM64 Rust checks and the 1,024-, 2,048- and 4,096-byte ext4 fixtures. Dual-architecture QEMU [#49680524498](https://github.com/JayM0826/PAOS/actions/runs/49680524498) passed. The latest follow-up changes update documentation only; runtime evidence refers to merge head `8c24dc5`. PRs #124 and #125 remain open and unmerged. Pilot-2 to pilot-3 migration still requires all old writers stopped and the database offline until startup migration completes. This local journal adds no outbox dispatch, retention policy or quota, and does not complete REQ-045. All 89 canonical CTS remain `not_run`; CTS-049 remains incomplete.

## WP-012 ext4/生命周期日志堆叠同步，2026-12-16

生命周期日志分支比最新 ext4 基线落后 8 个提交。合并头部 `8c24dc5f7f1fed51264119f0f7f7aaba09271855` 现已纳入 PR #124 文档头部 `4acd0f4f80c8a69de512016dd51056291a0b43ff` 及其运行时代码祖先；两分支代码无冲突。文档冲突解决时同时保留了生命周期流标识守卫记录和 ext4 失败关闭自审。对整合后生命周期日志的独立只读复审，在事务顺序、迁移、有界事件分页和快照校验方面未发现高置信度阻断缺陷。

整栈 Rust/规范/原型/ext4 CI [#49680524492](https://github.com/JayM0826/PAOS/actions/runs/49680524492) 已通过，包含 x86_64/ARM64 Rust 检查和 1,024、2,048、4,096 字节 ext4 夹具；双架构 QEMU [#49680524498](https://github.com/JayM0826/PAOS/actions/runs/49680524498) 也已通过。随后更新仅涉及文档，运行时证据对应合并头部 `8c24dc5`。PR #124 和 #125 均保持开放且未合并。pilot-2 升级到 pilot-3 前仍须停止所有旧写入者，并在启动迁移结束前保持数据库离线。本地生命周期日志不包含 outbox 派发、保留策略或配额，也不代表完成 REQ-045。89 项规范 CTS 仍全部为 `not_run`；CTS-049 尚未完成。

## WP-012 paired ext4 mount-profile rerun, 2026-12-15

Self-review of all six raw trace/JSON artifacts from PR #128 run [#49646183788](https://github.com/JayM0826/PAOS/actions/runs/49646183788) found that the original independent matrix jobs used two hosted kernels (`7.0.0-1018-aws` and `7.0.0-1020-azure`), so that run could not isolate the effect of `noatime`. The workflow now runs both profiles sequentially in one job per block size. Paired PR run [#49663132243](https://github.com/JayM0826/PAOS/actions/runs/49663132243) passed all three ext4 jobs, with the Rust/spec/pilot CI also passing on x86_64 and ARM64. All six JSON summaries have 63 phase markers, 54 intervals and no trace-buffer loss; each block-size pair reports the same kernel and matching selected reserve/recovery/degraded-state phase counts. The measurement harness now requires those 63 markers and 54 intervals plus exact selected transition counts: five reserve allocations, three successful recovery commits, two injected full-write rollback attempts, and two degraded-marker-to-audit intervals. Event attribution is limited to the task that emits a phase marker; event counts may include zero-length failed allocation attempts, while block totals sum reported lengths. The observed profiles are `rw,relatime` and `rw,noatime`. Kernels were `7.0.0-1018-aws` for 1/2 KiB pairs and `7.0.0-1020-azure` for the 4 KiB pair. These disposable-fixture tracepoints do not establish total filesystem peaks, general bounds, or production reserve sizing, and matching measurements do not show that `noatime` has no general effect.

## WP-012 ext4 挂载档位配对重跑，2026-12-15

自审 PR #128 运行 [#49646183788](https://github.com/JayM0826/PAOS/actions/runs/49646183788) 的六份原始追踪/JSON 工件后发现，原先独立矩阵任务用了两个托管内核（`7.0.0-1018-aws` 和 `7.0.0-1020-azure`），因此无法单独判断 `noatime` 的影响。现改为每个块大小在同一任务顺序运行默认与 `noatime`。配对 PR 运行 [#49663132243](https://github.com/JayM0826/PAOS/actions/runs/49663132243) 的三个 ext4 任务全部通过；Rust/规范/原型 CI 在 x86_64 和 ARM64 也均通过。六份 JSON 均有 63 个阶段标记、54 个区间且追踪缓冲区无丢失；每个块大小配对使用同一内核，选取的预留/恢复/降级阶段指标相同。测量脚本现在要求上述 63 个标记和 54 个区间，并要求指定阶段转换数量准确：预留分配 5 次、成功恢复提交 3 次、注入满盘回滚尝试 2 次、降级标记到审计区间 2 次，否则失败。事件只归因于发送阶段标记的任务；分配事件计数可能包含长度为零的失败尝试，而块数汇总的是内核报告长度。实际挂载参数为 `rw,relatime` 与 `rw,noatime`；1/2 KiB 配对使用 `7.0.0-1018-aws`，4 KiB 配对使用 `7.0.0-1020-azure`。这些一次性夹具追踪点不代表文件系统总峰值、通用上界或生产预留容量；数据相同也不说明 `noatime` 一般没有影响。

## WP-012 ext4 durable write-intent and failure-cut review, 2026-12-16

PR #124 code head `4a8da556` implements `ext4-reserve-v2`. Before each protected mutation, PAOS commits `storage.write_intent=active` in a separate SQLite `synchronous=FULL` transaction under the stable lock. A successful application write clears the intent in its own commit; a confirmed rollback clears it in a separate full-sync transaction. A crash or uncertain rollback leaves it active. A fresh process therefore reports degraded and blocks writes until an operator performs explicit recovery with a fresh stable ID. The real-ext4 regression fails the other durable degradation paths and starts a new process to prove that the database intent itself still fences writes; the in-memory latch remains an additional guard for already-open Core instances.

The x86_64 and ARM64 QEMU lab now covers ENOSPC after admission intent is durable, a power cut after reserve release but before the degraded audit is recorded, and an ENOSPC pre-commit cut. The fixtures confirm that the interrupted invocation remains queued and uncharged, recovery records degradation and recovery in order, and a retry completes once. Rust/spec/pilot/ext4 [PR CI #49708647472](https://github.com/JayM0826/PAOS/actions/runs/49708647472), dual-architecture [QEMU PR CI #49708647466](https://github.com/JayM0826/PAOS/actions/runs/49708647466), Rust/spec/pilot/ext4 [push CI #49708641358](https://github.com/JayM0826/PAOS/actions/runs/49708641358), and dual-architecture [QEMU push CI #49708641456](https://github.com/JayM0826/PAOS/actions/runs/49708641456) all passed. This covers x86_64/ARM64 formatting, workspace tests/build/Clippy, and 1, 2 and 4 KiB ext4 block-size fixtures. The Windows host has no Cargo toolchain; Rust execution evidence comes from CI.

This is disposable ext4/QEMU evidence under the tested SQLite and filesystem settings. It does not qualify physical power loss or controller-cache behavior, establish production reserve/headroom sizing, or complete CTS-049. All 89 canonical system CTS remain `not_run`. Healthy v1 databases require stopping old writers and an explicit upgrade before they gain the v2 write-intent guarantee.

## WP-012 ext4 持久写入意图与故障切点复审，2026-12-16

PR #124 代码头部 `4a8da556` 实现了 `ext4-reserve-v2`。每次受保护变更前，PAOS 都会在稳定锁内先用独立的 SQLite `synchronous=FULL` 事务提交 `storage.write_intent=active`。业务写入成功时在同一提交中清除此意图；确认回滚后则另起一次 full-sync 事务清除。若进程崩溃或回滚状态不确定，意图会保持 active。新进程会将数据库报告为降级并拒绝写入，直到操作者使用新的稳定 ID 显式恢复。真实 ext4 回归会让其他持久降级路径失败，再启动没有共享内存锁存的新进程，确认数据库意图本身仍能阻断写入；进程内锁存仍用于保护已打开的 Core。

x86_64 和 ARM64 QEMU 实验现覆盖：准入意图持久化后遭遇 ENOSPC、释放预留后且记录降级审计前断电，以及提交前 ENOSPC 断电。夹具确认中断调用仍在队列中且未扣额，恢复按顺序记录降级与恢复，重试只完成一次。Rust/规范/原型/ext4 [PR CI #49708647472](https://github.com/JayM0826/PAOS/actions/runs/49708647472)、双架构 [QEMU PR CI #49708647466](https://github.com/JayM0826/PAOS/actions/runs/49708647466)、Rust/规范/原型/ext4 [push CI #49708641358](https://github.com/JayM0826/PAOS/actions/runs/49708641358) 和双架构 [QEMU push CI #49708641456](https://github.com/JayM0826/PAOS/actions/runs/49708641456) 均已通过。覆盖范围包括 x86_64/ARM64 格式、工作区测试/构建/Clippy，以及 1、2、4 KiB 块大小的 ext4 夹具。本机 Windows 没有 Cargo 工具链，Rust 执行证据来自 CI。

这些是指定 SQLite/文件系统设置下的一次性 ext4/QEMU 证据，不构成实物断电或控制器缓存资格验证，不确定生产预留/恢复余量，也不代表 CTS-049 完成。89 项规范系统 CTS 仍全部为 `not_run`。健康的 v1 数据库必须先停止旧版写入者，再显式升级，才能获得 v2 写入意图保证。

## WP-012 pilot-3 identity-guard backfill, 2026-12-15

Follow-up self-review found that replacing the body of an existing `CREATE TRIGGER IF NOT EXISTS event_streams_monotonic` does not update that trigger in databases already created by the earlier pilot-3 preview. The identity check now has its own `event_streams_identity_guard` name, so normal schema application installs it when an existing preview database is opened. A regression reconstructs the prior pilot-3 trigger, closes the database, reopens it through `Core::open_existing`, and verifies that re-keying an empty stream while advancing its sequence is rejected. An independent read-only review confirmed the schema application path and regression setup. Code/test head `70f456897da7993c270831e15acd0336e26976cd0` passed PR Rust/spec/pilot CI [#49653838293](https://github.com/JayM0826/PAOS/actions/runs/49653838293), push Rust/spec/pilot CI [#49653826416](https://github.com/JayM0826/PAOS/actions/runs/49653826416), PR dual-architecture QEMU [#49653838431](https://github.com/JayM0826/PAOS/actions/runs/49653838431), and push dual-architecture QEMU [#49653826444](https://github.com/JayM0826/PAOS/actions/runs/49653826444). This protects ordinary SQL updates on reopened pilot-3 databases; it does not prevent a database owner from removing triggers. All 89 canonical CTS remain `not_run`; CTS-049 and REQ-045 remain incomplete.

## WP-012 pilot-3 身份守卫补装，2026-12-15

后续自审发现：在原有 `CREATE TRIGGER IF NOT EXISTS event_streams_monotonic` 定义中替换触发器主体，不会更新此前已创建的 pilot-3 预览数据库里的同名触发器。现将身份检查拆为独立命名的 `event_streams_identity_guard`，正常应用 schema 并重开既有预览库时即可安装。新增回归先重建旧版 pilot-3 触发器，再关闭数据库并通过 `Core::open_existing` 正常重开，验证空日志流不能在递增序号时更换标识。独立只读复审确认了 schema 应用路径与回归场景。代码/测试头部 `70f456897da7993c270831e15acd0336e26976cd0` 已通过 PR Rust/规范/原型 CI [#49653838293](https://github.com/JayM0826/PAOS/actions/runs/49653838293)、推送 Rust/规范/原型 CI [#49653826416](https://github.com/JayM0826/PAOS/actions/runs/49653826416)、PR 双架构 QEMU [#49653838431](https://github.com/JayM0826/PAOS/actions/runs/49653838431) 与推送双架构 QEMU [#49653826444](https://github.com/JayM0826/PAOS/actions/runs/49653826444)。这保护正常重开的 pilot-3 数据库免受普通 SQL 更新破坏；无法阻止数据库所有者删除触发器。89 项规范 CTS 仍全部为 `not_run`；CTS-049 与 REQ-045 尚未完成。

## WP-012 lifecycle stream identity guard, 2026-12-15

Independent review found that the append-only event-stream trigger constrained sequence advancement and `history_complete` but did not make the stream identity immutable. An empty migrated stream could be re-keyed while its sequence advanced, leaving the run's computed source ID without a stream. The trigger now rejects changes to `domain_id` and `source_id`; a regression attempts to re-key an empty stream while incrementing its sequence and verifies that the original key and sequence remain. Code/test head `c685121185574e33747c707fe48c01765abf1d92` passed PR Rust/spec/pilot CI [#49649427488](https://github.com/JayM0826/PAOS/actions/runs/49649427488), including the regression, x86_64/ARM64 Rust checks and three ext4 block sizes; dual-architecture QEMU passed in PR run [#49649427357](https://github.com/JayM0826/PAOS/actions/runs/49649427357). Push Rust/spec/pilot CI [#49649414642](https://github.com/JayM0826/PAOS/actions/runs/49649414642) and QEMU [#49649414876](https://github.com/JayM0826/PAOS/actions/runs/49649414876) also passed. This trigger protects ordinary SQL updates, not a database owner who can remove triggers. All 89 canonical CTS remain `not_run`; CTS-049 and REQ-045 remain incomplete.

## WP-012 生命周期流标识保护，2026-12-15

独立复审发现，只追加事件流触发器虽然限制了序号递增和 `history_complete`，却没有令流标识不可变。空的迁移日志流可在序号递增时被改写来源 ID，导致运行记录计算出的来源 ID 找不到对应日志流。现由触发器拒绝修改 `domain_id/source_id`；新增回归尝试同时改写空流标识并递增序号，核实原标识与序号均保持不变。代码/测试头部 `c685121185574e33747c707fe48c01765abf1d92` 已通过 PR Rust/规范/原型 CI [#49649427488](https://github.com/JayM0826/PAOS/actions/runs/49649427488)，包括该回归、x86_64/ARM64 Rust 检查及三种 ext4 块大小；PR 双架构 QEMU [#49649427357](https://github.com/JayM0826/PAOS/actions/runs/49649427357) 通过。推送 Rust/规范/原型 CI [#49649414642](https://github.com/JayM0826/PAOS/actions/runs/49649414642) 与 QEMU [#49649414876](https://github.com/JayM0826/PAOS/actions/runs/49649414876) 也均通过。该触发器防止普通 SQL 更新破坏数据，不防拥有数据库的操作者删除触发器。89 项规范 CTS 仍全部为 `not_run`；CTS-049 与 REQ-045 尚未完成。

## WP-012 ext4 allocator trace capture, 2026-12-15

The disposable ext4 loop-device job now produces a phase-marked allocation artifact. On PR #124 code/test head `07b7a241`, Linux CI run [#49588660060](https://github.com/JayM0826/PAOS/actions/runs/49588660060) captured 63 phase markers, 3,019 target-device allocation events and 6 free events with no trace-buffer loss; the [raw trace and JSON artifact](https://github.com/JayM0826/PAOS/actions/runs/49588660060) is named `paos-ext4-allocation-observation`. Across five reserve-creation windows, each reserve allocated 16 ext4 blocks (4 KiB each, 64 KiB total). Across three successful recovery-transaction windows, gross allocations totaled 20 blocks and peaked at 7 blocks (28 KiB) in one interval. These are observations from one x86_64 GitHub-hosted runner using kernel `7.0.0-1018-aws`. They omit ext4 metadata and journal activity and do not measure total filesystem peaks, general upper bounds, or a production reserve size. The x86_64 physical-ext4 job, Rust/spec/pilot checks and dual-architecture QEMU run [#49588660073](https://github.com/JayM0826/PAOS/actions/runs/49588660073) all passed. All 89 canonical CTS remain `not_run`, and CTS-049 is incomplete.

## WP-012 ext4 分配器事件追踪，2026-12-15

一次性 ext4 loop 设备现已生成带阶段标记的分配观测文件。PR #124 代码/测试头部 `07b7a241` 的 Linux CI [运行 #49588660060](https://github.com/JayM0826/PAOS/actions/runs/49588660060) 捕获了 63 个阶段标记、3,019 个目标设备分配事件和 6 个释放事件，追踪缓冲区无丢失；[原始追踪和 JSON 文件](https://github.com/JayM0826/PAOS/actions/runs/49588660060)的工件名称为 `paos-ext4-allocation-observation`。5 个预留创建窗口中，每次预留都分配了 16 个 ext4 块（每块 4 KiB，共 64 KiB）。3 个成功恢复事务窗口累计分配 20 块，单个窗口最多 7 块（28 KiB）。这些数据来自 GitHub 托管 x86_64 runner 上的一次运行，内核为 `7.0.0-1018-aws`；它不含 ext4 元数据和日志活动，也不代表文件系统总峰值、通用上界或生产预留容量建议。x86_64 真实 ext4 夹具、Rust/规范/原型检查及双架构 QEMU [运行 #49588660073](https://github.com/JayM0826/PAOS/actions/runs/49588660073) 均已通过。89 项规范 CTS 仍全部为 `not_run`，CTS-049 尚未完成。

## WP-012 lifecycle payload read-bound review, 2026-12-15

Follow-up review found that event writes capped serialized payloads at 2048 bytes, while active-event reads and snapshot inspection validated only JSON shape. The shared lifecycle-event validator now rejects payloads above the same 2048-byte bound before parsing; the writer uses the same constant. Regressions cover both active reads and snapshot inspection. Their corruption fixtures disable SQLite CHECK constraints only on the isolated test database so the tests exercise already-persisted out-of-contract rows despite the schema's existing size constraint. Code/test head `a73ae055aa02e8b59a854b9a356b2e18f8b12bc9` passed PR Rust/spec/pilot CI [#49504073404](https://github.com/JayM0826/PAOS/actions/runs/49504073404) and dual-architecture QEMU [#49504073437](https://github.com/JayM0826/PAOS/actions/runs/49504073437); push Rust/spec/pilot CI [#49504064697](https://github.com/JayM0826/PAOS/actions/runs/49504064697) and QEMU [#49504064712](https://github.com/JayM0826/PAOS/actions/runs/49504064712) also passed. This hardens bounded local reads and snapshots only; it does not complete REQ-045, CTS-049 or any canonical system CTS. All 89 canonical CTS remain `not_run`.

## WP-012 生命周期载荷读取上限复审，2026-12-15

后续复审发现，事件写入会将序列化载荷限制在 2048 字节，但活动事件读取和快照检查此前只校验 JSON 形状。现由共用生命周期事件校验器在解析前拒绝超过同一 2048 字节上限的载荷；写入端也复用相同常量。新增回归分别覆盖活动读取和快照检查。测试夹具只在隔离测试数据库中关闭 SQLite CHECK 约束，以便模拟已持久化的超规范记录；正式 Schema 原有的大小约束不变。代码/测试头部 `a73ae055aa02e8b59a854b9a356b2e18f8b12bc9` 已通过 PR Rust/规范/原型 CI [#49504073404](https://github.com/JayM0826/PAOS/actions/runs/49504073404) 和双架构 QEMU [#49504073437](https://github.com/JayM0826/PAOS/actions/runs/49504073437)；推送 Rust/规范/原型 CI [#49504064697](https://github.com/JayM0826/PAOS/actions/runs/49504064697) 与 QEMU [#49504064712](https://github.com/JayM0826/PAOS/actions/runs/49504064712) 也已通过。本次仅加固有限本地读取与快照，不代表完成 REQ-045、CTS-049 或任何规范系统 CTS；89 项规范 CTS 仍全部为 `not_run`。

## WP-012 lifecycle event envelope validation, 2026-12-15

Independent review found that snapshot inspection checked event IDs and stream continuity but did not validate the canonical event payload and timestamp; an array payload or a 20-character invalid timestamp ending in `Z` could pass SQLite's integrity check. A shared validator now checks the pilot event-type set, RFC3339 UTC timestamps, canonical correlation IDs and object payloads on active event reads and snapshot inspection. Regressions cover malformed timestamps in active reads and both malformed timestamps and non-object payloads in snapshots. The first CI attempt caught one rustfmt-only difference; it was corrected in `8db9ec4`. Head `8db9ec4f7d0a468633f33219e24a3640453a95ff` passed PR Rust/spec/pilot CI [#49494524483](https://github.com/JayM0826/PAOS/actions/runs/49494524483), including x86_64/ARM64 workspace tests, builds and Clippy, the physical ext4 fixture, and PR dual-architecture QEMU [#49494524412](https://github.com/JayM0826/PAOS/actions/runs/49494524412). Push Rust/spec/pilot CI [#49494518394](https://github.com/JayM0826/PAOS/actions/runs/49494518394) and QEMU [#49494518437](https://github.com/JayM0826/PAOS/actions/runs/49494518437) also passed. This validates the bounded local journal and snapshot paths; it does not complete REQ-045, CTS-049, or any canonical system CTS. All 89 canonical CTS remain `not_run`.

## WP-012 生命周期事件信封校验，2026-12-15

独立复审发现，快照检查虽然核对事件 ID 与日志连续性，却没有校验规范事件载荷和时间戳；数组载荷或以 `Z` 结尾的 20 字符非法时间戳都可能通过 SQLite 完整性检查。现以共享校验器在活动事件读取和快照检查时校验原型事件类型、RFC3339 UTC 时间戳、规范关联 ID 与对象载荷。新增回归覆盖活动日志中的非法时间戳，以及快照中的非法时间戳和非对象载荷。首轮 CI 只发现一处 rustfmt 格式问题，已在 `8db9ec4` 修正。头部 `8db9ec4f7d0a468633f33219e24a3640453a95ff` 已通过 PR Rust/规范/原型 CI [#49494524483](https://github.com/JayM0826/PAOS/actions/runs/49494524483)，包含 x86_64/ARM64 工作区测试、构建与 Clippy、真实 ext4 夹具，以及 PR 双架构 QEMU [#49494524412](https://github.com/JayM0826/PAOS/actions/runs/49494524412)。推送 Rust/规范/原型 CI [#49494518394](https://github.com/JayM0826/PAOS/actions/runs/49494518394) 和 QEMU [#49494518437](https://github.com/JayM0826/PAOS/actions/runs/49494518437) 也已通过。本次只验证有限的本地日志与快照路径，不代表完成 REQ-045、CTS-049 或任何规范系统 CTS；89 项规范 CTS 仍全部为 `not_run`。

## WP-042 snapshot format downgrade validation, 2026-12-15

Self-review found that a `pilot-snapshot-2` journal could be relabeled with both `pilot-snapshot-1` and source `pilot-2`; format metadata would agree while the legacy path skipped required per-run stream coverage. Snapshot validation now requires both lifecycle-journal tables for format 2 and neither for format 1. A regression changes both labels and expects inspection to reject the mislabeled snapshot. The bilingual snapshot guide documents this boundary. This changes read-only snapshot validation/admission only; no event schema, write behavior, public wire API or CTS status changed. Snapshot IDs remain consistency identifiers, not cryptographic proof.

## WP-042 快照格式降级校验，2026-12-15

自审发现，`pilot-snapshot-2` 生命周期日志可被同时改标为 `pilot-snapshot-1` 和源库 `pilot-2`；元数据彼此一致后，旧格式路径会跳过必需的逐运行日志流覆盖检查。现要求格式 2 必须同时包含两张生命周期日志表，格式 1 必须均不包含，并新增同时篡改两个标签后应拒绝检查的回归。双语快照指南已说明这一边界。本次仅影响只读快照格式校验/准入，未修改事件 Schema、写入行为、公共 wire API 或 CTS 状态。快照 ID 仍只用于一致性核验，不是密码学证明。
## WP-012 process cut after recovery SQLITE_FULL rollback, 2026-12-15

A second recovery failure cut now kills the child after SQLite has returned `SQLITE_FULL` and the transaction has been dropped, but before the admission guard's disk-full handler can release the reserve. The parent confirms that the durable degraded latch and recreated reserve survive, the recovery receipt/audit/generation remain unchanged, and writes stay blocked. After deleting and syncing only the fixture-owned pressure file, retrying the same recovery ID commits exactly one receipt/audit, advances generation once, and replays idempotently. This is an abrupt process-kill regression on the disposable physical ext4 fixture, not a physical power-loss claim. Code/test head `8ada4f7ce0830e3336a64ba9fb438d8ca1ffa7e5` passed current-head PR Rust/spec/pilot CI [#49565940198](https://github.com/JayM0826/PAOS/actions/runs/49565940198), including the physical ext4 fixture and x86_64/ARM64 Rust checks, and dual-architecture QEMU [#49565940217](https://github.com/JayM0826/PAOS/actions/runs/49565940217). All 89 canonical system CTS remain `not_run`; CTS-049 and physical power-loss qualification remain incomplete.

## WP-012 SQLite FULL 回滚后的恢复进程中止切点，2026-12-15

新增第二个恢复失败切点：SQLite 返回 `SQLITE_FULL` 且事务已退出后，在准入守卫的满盘处理器释放预留前强制中止子进程。父测试核实持久降级锁存和已重建的预留仍在、恢复回执/审计/代次均未改变，且写入继续受阻。仅删除并同步夹具专用压力文件后，使用同一恢复 ID 重试会只提交一条回执/审计、仅推进一次代次，并可幂等重放。这是一次性真实 ext4 夹具中的进程强杀回归，不是实物断电声明。代码/测试头部 `8ada4f7ce0830e3336a64ba9fb438d8ca1ffa7e5` 已通过当前 PR Rust/规范/原型 CI [#49565940198](https://github.com/JayM0826/PAOS/actions/runs/49565940198)，包含真实 ext4 夹具及 x86_64/ARM64 Rust 检查；双架构 QEMU [#49565940217](https://github.com/JayM0826/PAOS/actions/runs/49565940217) 也已通过。89 项规范系统 CTS 仍全部为 `not_run`；CTS-049 和实物断电资格验证尚未完成。

## WP-012 recovery transaction write under real ext4 ENOSPC, 2026-12-15

Self-review found that the recovery transaction's ordinary receipt/generation/degraded/audit writes fit in the already allocated WAL, so exhausting ext4 immediately before `tx.commit()` did not reliably make the commit fail. The physical fixture now stages those recovery changes, fills only its verified ext4 loop filesystem until the pressure-file write returns real `ENOSPC`, then attempts an 8 MiB test-only metadata write with a one-page SQLite cache. The WAL write returns `SQLITE_FULL`; recovery maps it to `RESOURCE_EXHAUSTED`, drops the transaction, and verifies receipt/audit/generation rollback. The normal full-disk handler releases the reserve so the degraded marker/state remain durable and writes stay blocked. After only the fixture-owned pressure file is removed, retrying the same recovery ID recreates the reserve, advances generation once, commits one recovery receipt/audit event and replays idempotently. This specifically validates failure of an in-transaction SQLite write after production recovery changes were staged; it does not assume that the WAL commit record itself needs a new block. Code/test head `06251db` passed PR Rust/spec/pilot CI [#49549567513](https://github.com/JayM0826/PAOS/actions/runs/49549567513), including the physical ext4 fixture and x86_64/ARM64 checks, and dual-architecture QEMU [#49549567235](https://github.com/JayM0826/PAOS/actions/runs/49549567235). Documentation head `4f399a3` passed PR CI [#49551401020](https://github.com/JayM0826/PAOS/actions/runs/49551401020) and dual-architecture QEMU [#49551401008](https://github.com/JayM0826/PAOS/actions/runs/49551401008). The Windows host has no Cargo/Rust toolchain; code evidence comes from CI. This is disposable-fixture evidence, not physical power-loss qualification or full CTS-049 completion; all 89 canonical system CTS remain `not_run`.

## WP-012 真实 ext4 ENOSPC 下恢复事务写入，2026-12-15

自审发现，恢复事务中的常规回执/代次/降级/审计更新会写入已分配的 WAL，因此若只在 `tx.commit()` 前耗尽 ext4，并不能稳定令提交失败。现改为先暂存恢复变更，仅将经核验的 ext4 loop 夹具写至压力文件真实返回 `ENOSPC`，再使用一页 SQLite 缓存执行仅测试启用的 8 MiB metadata 写入。WAL 写入返回 `SQLITE_FULL`；恢复 API 映射为 `RESOURCE_EXHAUSTED`，事务退出后核实回执、审计、代次回滚。正常满盘处理器释放预留，以持久保存降级标记/状态并继续拒绝写入。仅删除夹具专用压力文件后，以同一恢复 ID 重试会重建预留、仅推进一次代次、提交一条恢复回执/审计，并可幂等重放。该用例专门验证生产恢复更新暂存后、事务内 SQLite 写入失败；不假设 WAL 提交记录本身一定需要新块。代码/测试头部 `06251db` 已通过 PR Rust/规范/原型 CI [#49549567513](https://github.com/JayM0826/PAOS/actions/runs/49549567513)，包含真实 ext4 夹具和 x86_64/ARM64 检查；双架构 QEMU [#49549567235](https://github.com/JayM0826/PAOS/actions/runs/49549567235) 也已通过。文档头部 `4f399a3` 已通过 PR CI [#49551401020](https://github.com/JayM0826/PAOS/actions/runs/49551401020) 与双架构 QEMU [#49551401008](https://github.com/JayM0826/PAOS/actions/runs/49551401008)。当前 Windows 主机没有 Cargo/Rust 工具链，代码结果来自 CI。这是一次性夹具证据，不构成实物断电资格验证或 CTS-049 完成证明；89 项规范 CTS 仍全部为 `not_run`。

## WP-012 hot rollback-journal recovery preflight review, 2026-12-15

Self-review found that the recovery path opened SQLite read-write before checking the reserve and 1 MiB headroom. SQLite can replay a hot rollback journal during that open, so a low-space attempt could write before filesystem preflight. Recovery now restores and syncs the reserve, persists the degraded latch and checks headroom under the stable lock before SQLite read-write open, then checks headroom again after SQLite may have replayed the journal. A physical ext4 regression crashes with an uncommitted hot journal, removes the reserve and fills below headroom; recovery must refuse without changing the journal and keep the reserve/latch. After space is freed, retry rolls back the journal and preserves the original payload. Self-review also caught that a changed reserve binding on a replay could create a reserve and degraded latch before SQLite returned `CONFLICT`; preflight now leaves a healthy existing marker/reserve intact until the durable receipt binding is checked. The first CI run caught rustfmt differences and this reserve-binding side effect; both were fixed in `746054a`. Code/test head `746054aa0e48876319a1df0e7c1eb4dca196b8aa` passed PR Rust/spec/pilot CI [#49487118241](https://github.com/JayM0826/PAOS/actions/runs/49487118241), including x86_64/ARM64 Rust checks and the physical ext4 fixture, and dual-architecture QEMU [#49487118222](https://github.com/JayM0826/PAOS/actions/runs/49487118222). The Windows host has no Cargo toolchain; Rust and ext4 evidence comes from CI. These are disposable-fixture results, not physical power-loss qualification; all 89 canonical CTS remain `not_run` and CTS-049 is incomplete.

## WP-012 热回滚日志恢复预检自审，2026-12-15

自审发现，恢复流程会在检查预留文件和 1 MiB 余量前以读写方式打开 SQLite。SQLite 可能在打开时回放热回滚日志，因此低空间恢复可能在文件级预检前写盘。现改为在稳定锁内先恢复并同步预留文件、持久化降级锁存、检查余量，再以读写方式打开 SQLite；日志可能回放后还会再次检查余量。真实 ext4 回归会留下未提交的热日志、移除预留文件并将文件系统填至低于余量；恢复必须拒绝执行，保持日志不变，并保留预留文件/降级锁存。释放空间后重试会回滚日志并保留原始载荷。自审还发现，重放时改用不同预留容量会在 SQLite 返回 `CONFLICT` 前新建预留并写入降级锁存；现要求健康的既有标记/预留保持不变，直到数据库核验持久回执绑定。首轮 CI 发现了 rustfmt 差异及上述预留绑定副作用，均已在 `746054a` 修正。代码/测试头部 `746054aa0e48876319a1df0e7c1eb4dca196b8aa` 已通过 PR Rust/规范/原型 CI [#49487118241](https://github.com/JayM0826/PAOS/actions/runs/49487118241)，包含 x86_64/ARM64 Rust 检查和真实 ext4 夹具；双架构 QEMU [#49487118222](https://github.com/JayM0826/PAOS/actions/runs/49487118222) 也已通过。本 Windows 主机没有 Cargo 工具链；Rust 和 ext4 结果来自 CI。这些是一次性夹具结果，不构成实物断电资格验证；89 项规范 CTS 仍全部为 `not_run`，CTS-049 尚未完成。

## WP-012 near-full ext4 pre-commit cut, 2026-12-14

Self-review found that CTS-049 had a near-full ext4/QEMU cut after commit, but its existing before-commit cut did not combine ext4 ENOSPC with the same near-full invocation. Added a disposable dual-architecture QEMU scenario that fills only its fixture-owned pressure file to actual ext4 `ENOSPC` from SQLite's commit hook, then lets the host kill the guest before the WAL commit record is written. Recovery checks that the run remains queued, no idempotency binding or quota charge survives, the prior audit remains intact, and the earlier committed receipt still replays; it then retries near full and verifies one receipt and one charge. The separate `0600` sentinel survives selective fixture cleanup. The first CI attempt caught a rustfmt-only difference, fixed in `08312ec`. The strengthened code/test head `75ca2c2`, including the post-restart prior-receipt replay, passed PR Rust/spec/pilot CI [#49406760679](https://github.com/JayM0826/PAOS/actions/runs/49406760679) on x86_64/ARM64, including the physical ext4 fixture, and PR dual-architecture QEMU [#49406760696](https://github.com/JayM0826/PAOS/actions/runs/49406760696). Push Rust/spec/pilot CI [#49406749473](https://github.com/JayM0826/PAOS/actions/runs/49406749473) and dual-architecture QEMU [#49406749486](https://github.com/JayM0826/PAOS/actions/runs/49406749486) also passed. Local shell/Python syntax, static spec/oracle/layout/bilingual checks, and `git diff --check` pass; this Windows host has no Rust toolchain. This is a virtual power cut, not physical power-loss qualification; all 89 canonical CTS remain `not_run`.

## WP-012 近满 ext4 提交前中断，2026-12-14

自审发现，CTS-049 已有近满 ext4/QEMU 的提交后中断，但既有提交前中断没有与“近满盘调用”组合。现新增一次性双架构 QEMU 场景：在 SQLite 提交钩子中，只把夹具专用压力文件写到真实 ext4 `ENOSPC`，然后由宿主在 WAL 提交记录写入前强停虚拟机。恢复检查任务仍排队、没有残留幂等绑定或配额扣减、原审计状态完整、此前已提交回执仍可重放；随后在近满盘重试，验证只生成一份回执并扣额一次。独立 `0600` 哨兵在夹具选择性清理后仍存在。首轮 CI 只发现 rustfmt 格式差异，已在 `08312ec` 修复。加强后的代码/测试头部 `75ca2c2`（含重启后重放此前回执）已通过 x86_64/ARM64 PR Rust/规范/原型 CI [#49406760679](https://github.com/JayM0826/PAOS/actions/runs/49406760679)，包含真实 ext4 夹具；PR 双架构 QEMU [#49406760696](https://github.com/JayM0826/PAOS/actions/runs/49406760696) 也通过。推送 Rust/规范/原型 CI [#49406749473](https://github.com/JayM0826/PAOS/actions/runs/49406749473) 与双架构 QEMU [#49406749486](https://github.com/JayM0826/PAOS/actions/runs/49406749486) 同样通过。本机 shell/Python 语法、规范/oracle/布局/双语静态检查和 `git diff --check` 均通过；此 Windows 主机没有 Rust 工具链。该场景是虚拟断电，不构成实物断电资格验证；89 项规范 CTS 仍全部为 `not_run`。

## WP-012 reserve-release failure review, 2026-12-14

Self-review found that `SQLITE_FULL` handling skipped both degraded-state latches when removing or syncing the reserve failed. The admission guard now attempts the degraded sidecar and SQLite degraded state independently even if reserve release fails. A disposable ext4 regression injects a reserve-removal failure, confirms the reserve remains but both latches persist, verifies later writes are denied, then recovers successfully. This injected unlink failure is not a physical disk or device fault. Code/test head `c03e4a3` passed PR Rust/spec/pilot CI [#49394974629](https://github.com/JayM0826/PAOS/actions/runs/49394974629) on x86_64/ARM64, including the physical ext4 fixture, and dual-architecture QEMU [#49394974614](https://github.com/JayM0826/PAOS/actions/runs/49394974614). Push Rust/spec/pilot CI [#49394962620](https://github.com/JayM0826/PAOS/actions/runs/49394962620) and QEMU [#49394962751](https://github.com/JayM0826/PAOS/actions/runs/49394962751) also passed. PR #125 includes this fix through a base sync; its current-head validation is recorded separately. This is bounded prototype evidence, not physical power-loss or CTS-049 completion; all 89 canonical CTS remain `not_run`.

## WP-012 预留释放失败自审，2026-12-14

自审发现：删除或同步预留文件失败时，原 `SQLITE_FULL` 处理会连降级 sidecar 和 SQLite 降级状态也一并跳过。现改为无论预留释放是否成功，都分别尝试写入降级 sidecar 和 SQLite 降级状态。一次性 ext4 回归通过注入预留删除失败，确认预留文件仍在、两个降级锁存均已持久化、后续写入被拒绝，随后可正常恢复。该注入的 unlink 失败不代表真实磁盘或硬件故障。代码/测试头部 `c03e4a3` 已通过 x86_64/ARM64 PR Rust/规范/原型 CI [#49394974629](https://github.com/JayM0826/PAOS/actions/runs/49394974629)，包含真实 ext4 夹具；双架构 QEMU [#49394974614](https://github.com/JayM0826/PAOS/actions/runs/49394974614) 也通过。推送 Rust/规范/原型 CI [#49394962620](https://github.com/JayM0826/PAOS/actions/runs/49394962620) 与 QEMU [#49394962751](https://github.com/JayM0826/PAOS/actions/runs/49394962751) 同样通过。PR #125 已同步纳入此修复，其当前头部验证另行记录。这是有限原型证据，不是实物断电或 CTS-049 完成证明；89 项规范 CTS 仍全部为 `not_run`。

The stacked PR #125 head `b0343cb` includes the fix and passed PR Rust/spec/pilot CI [#49395014634](https://github.com/JayM0826/PAOS/actions/runs/49395014634) and dual-architecture QEMU [#49395014452](https://github.com/JayM0826/PAOS/actions/runs/49395014452), as well as push CI [#49394997057](https://github.com/JayM0826/PAOS/actions/runs/49394997057) and QEMU [#49394997702](https://github.com/JayM0826/PAOS/actions/runs/49394997702).

堆叠 PR #125 头部 `b0343cb` 已包含此修复，并通过 PR Rust/规范/原型 CI [#49395014634](https://github.com/JayM0826/PAOS/actions/runs/49395014634)、双架构 QEMU [#49395014452](https://github.com/JayM0826/PAOS/actions/runs/49395014452)，以及推送 CI [#49394997057](https://github.com/JayM0826/PAOS/actions/runs/49394997057) 和 QEMU [#49394997702](https://github.com/JayM0826/PAOS/actions/runs/49394997702)。

## WP-012 lifecycle stack sync after pre-marker ext4 recovery, 2026-12-14

Merge commit `d8b9eff` synchronized lifecycle PR #125 with the approved ext4 head `47eee3d`. The only conflict was in this progress record; the resolution preserved the snapshot-durability and pre-marker-recovery entries, while ext4 test and operator-note changes merged cleanly. That synchronized head passed Rust/spec/pilot CI [#920](https://github.com/JayM0826/PAOS/actions/runs/49353721709), including x86_64/ARM64 workspace checks and the physical ext4 fixture, plus dual-architecture QEMU [#441](https://github.com/JayM0826/PAOS/actions/runs/49353721865). PR #125 remains open, unmerged and stacked on #124. All 89 canonical system CTS remain `not_run`; CTS-049, REQ-045 and physical power-loss qualification remain incomplete.

## WP-012 ext4 中断恢复后的生命周期分支同步，2026-12-14

合并提交 `d8b9eff` 将生命周期 PR #125 与已批准的 ext4 头部 `47eee3d` 同步。唯一冲突位于此进度记录；解决后保留快照耐久性和初始化标记前恢复记录，ext4 测试及运维说明则无冲突合入。该同步头部已通过 Rust/规范/原型 CI [#920](https://github.com/JayM0826/PAOS/actions/runs/49353721709)，包含 x86_64/ARM64 工作区检查和真实 ext4 夹具；双架构 QEMU 启动/持久状态 CI [#441](https://github.com/JayM0826/PAOS/actions/runs/49353721865) 也通过。PR #125 仍开放、未合并并堆叠于 #124。89 项规范系统 CTS 仍全部为 `not_run`；CTS-049、REQ-045 和实物断电资格验证仍未完成。

## WP-012 selective-reclaim sentinel review, 2026-12-14

The post-commit near-full ext4/QEMU recovery fixture now creates a separate service-owned `0600` sentinel alongside its disposable pressure file. After the abrupt VM cut, it checks the sentinel's exact content and mode, removes only `lab-owned-filler`, replays the committed receipt under near-full storage, and checks the sentinel again. The host verifier requires the preservation marker on both x86_64 and ARM64. This guards the fixture's selective cleanup; it is not a test of production user-asset reclamation. Code/test head `c633583` passed push Rust/spec/pilot CI [#49382123550](https://github.com/JayM0826/PAOS/actions/runs/49382123550), PR CI [#49382134101](https://github.com/JayM0826/PAOS/actions/runs/49382134101), push dual-architecture QEMU [#49382123557](https://github.com/JayM0826/PAOS/actions/runs/49382123557), and PR QEMU [#49382134154](https://github.com/JayM0826/PAOS/actions/runs/49382134154). Both PR QEMU logs contain `PAOS_PROTECTED_FIXTURE_FILE_PRESERVED` and pass the post-commit ext4 ENOSPC receipt-replay assertions. The dependent lifecycle branch synchronized at `fd57bb4` also passed push Rust/spec/pilot CI [#49382174999](https://github.com/JayM0826/PAOS/actions/runs/49382174999), PR CI [#49382190751](https://github.com/JayM0826/PAOS/actions/runs/49382190751), push QEMU [#49382174830](https://github.com/JayM0826/PAOS/actions/runs/49382174830), and PR QEMU [#49382190535](https://github.com/JayM0826/PAOS/actions/runs/49382190535), both architectures passing. Local Bash/Python syntax, spec, pilot-oracle, layout, bilingual and diff checks passed; the Windows host has no Rust toolchain. This remains partial CTS-049 evidence, not physical power-loss qualification; all 89 canonical system CTS remain `not_run`.

## WP-012 选择性回收哨兵复核，2026-12-14

提交后近满盘 ext4/QEMU 恢复夹具现在会在一次性压力文件旁创建一个独立的后台账户 `0600` 哨兵文件。虚拟机被强制中断后，夹具先核对哨兵的精确内容和权限，只删除 `lab-owned-filler`，再在近满盘状态重放已提交回执，并再次检查哨兵。宿主验证器要求 x86_64 和 ARM64 日志都包含保留标记。该检查只保护夹具的选择性清理，不代表验证了生产环境的用户资产回收。代码/测试头部 `c633583` 已通过推送 Rust/规范/原型 CI [#49382123550](https://github.com/JayM0826/PAOS/actions/runs/49382123550)、PR CI [#49382134101](https://github.com/JayM0826/PAOS/actions/runs/49382134101)、推送双架构 QEMU [#49382123557](https://github.com/JayM0826/PAOS/actions/runs/49382123557) 和 PR QEMU [#49382134154](https://github.com/JayM0826/PAOS/actions/runs/49382134154)。两个架构的 PR QEMU 日志都包含 `PAOS_PROTECTED_FIXTURE_FILE_PRESERVED`，并通过提交后 ext4 ENOSPC 回执重放断言。依赖此分支的生命周期日志同步头部 `fd57bb4` 也通过推送 Rust/规范/原型 CI [#49382174999](https://github.com/JayM0826/PAOS/actions/runs/49382174999)、PR CI [#49382190751](https://github.com/JayM0826/PAOS/actions/runs/49382190751)、推送 QEMU [#49382174830](https://github.com/JayM0826/PAOS/actions/runs/49382174830) 和 PR QEMU [#49382190535](https://github.com/JayM0826/PAOS/actions/runs/49382190535)，两种架构均通过。本机 Bash/Python 语法、规范、pilot oracle、布局、双语和 diff 检查均通过；此 Windows 主机没有 Rust 工具链。这仍是 CTS-049 的局部证据，不是实物断电资格验证；89 项规范系统 CTS 仍全部为 `not_run`。

## WP-012 pre-marker initialization crash recovery review, 2026-12-14

Self-review found an untested interruption point in `storage-init`: the reserve file and its directory entry could already be synced while the `initializing` marker and protected database profile were still absent. Added a deterministic crash cut at that boundary to the disposable ext4 fixture. The regression confirms that the database remains unavailable for writes, a different reserve size conflicts, and retrying with the original explicit size reuses the valid reserve and reaches `ready`. The bilingual operator note now covers this state. Code/test head `e2d6e2e` passed push Rust/spec/pilot CI [#915](https://github.com/JayM0826/PAOS/actions/runs/49350079034), PR CI [#916](https://github.com/JayM0826/PAOS/actions/runs/49350088261), push QEMU [#437](https://github.com/JayM0826/PAOS/actions/runs/49350079100), and PR QEMU [#438](https://github.com/JayM0826/PAOS/actions/runs/49350088491); both QEMU architectures passed and the physical ext4 fixture passed in each Rust run. Local spec, pilot-oracle, layout, bilingual and diff checks passed; this Windows host has no Cargo toolchain. This is disposable CI evidence, not physical power-loss qualification or CTS-049 completion. All 89 canonical system CTS remain `not_run`.

## WP-012 初始化标记前中断恢复自审，2026-12-14

自审发现 `storage-init` 有一个未覆盖的中断切点：预留文件及其目录项已同步，但 `initializing` 标记和受保护数据库配置尚不存在。现为一次性 ext4 夹具增加确定性崩溃点。回归确认数据库仍拒绝写入、不同预留容量发生冲突，使用原先明确容量重试可复用有效预留并进入 `ready`。双语运维说明已补充此状态。代码/测试头部 `e2d6e2e` 已通过推送 Rust/规范/原型 CI [#915](https://github.com/JayM0826/PAOS/actions/runs/49350079034)、PR CI [#916](https://github.com/JayM0826/PAOS/actions/runs/49350088261)、推送 QEMU [#437](https://github.com/JayM0826/PAOS/actions/runs/49350079100) 和 PR QEMU [#438](https://github.com/JayM0826/PAOS/actions/runs/49350088491)；两种 QEMU 架构均通过，两个 Rust 任务中的真实 ext4 夹具也均通过。本地规范、pilot oracle、布局、双语和 diff 检查通过；此 Windows 主机没有 Cargo 工具链。这是一次性 CI 证据，不等于实物断电资格验证或 CTS-049 完成；89 项规范系统 CTS 仍全部为 `not_run`。


## WP-042 snapshot publication durability review, 2026-12-14

Self-review found that snapshot data was synced before publication, but the destination directory entry was not. After the no-clobber hard link, Unix builds now sync the destination directory before reporting success. If that sync fails, the command returns an error and the operator guide warns that the published file may already exist. The first CI attempt caught a moved-`PathBuf` compile error; commit `f2208ae` fixed it by borrowing the path. Code/test head `f2208ae` passed push Rust/spec/pilot CI [#907](https://github.com/JayM0826/PAOS/actions/runs/49342867284), PR CI [#908](https://github.com/JayM0826/PAOS/actions/runs/49342884471), push QEMU [#432](https://github.com/JayM0826/PAOS/actions/runs/49342867257), and PR QEMU [#433](https://github.com/JayM0826/PAOS/actions/runs/49342884236); x86_64 and ARM64 QEMU boot/persistent-state checks passed. The physical ext4 fixture passed in both Rust runs. Follow-up bilingual documentation head `7a42e0a` passed push Rust/spec/pilot CI [#911](https://github.com/JayM0826/PAOS/actions/runs/49345048476), PR CI [#912](https://github.com/JayM0826/PAOS/actions/runs/49345064528), and dual-architecture PR QEMU [#435](https://github.com/JayM0826/PAOS/actions/runs/49345064376). Local spec, pilot-oracle, layout, bilingual-structure and diff checks passed; this Windows host has no Cargo toolchain. Directory sync is a Unix implementation detail; non-Unix builds make no equivalent durability claim. This remains local snapshot export, not full backup/restore or CTS-049 evidence. All 89 canonical system CTS remain `not_run`; PR #125 remains open, unmerged, mergeable and stacked on #124.

## WP-042 快照发布耐久性自审，2026-12-14

自审发现快照数据已在发布前刷盘，但目标目录项没有同步。现于不覆盖目标的硬链接发布后，在 Unix 上同步目标目录，再报告成功。若目录同步失败，命令返回错误；双语运维说明提醒操作者已发布的文件可能存在。首轮 CI 抓到 `PathBuf` 已移动导致的编译错误；提交 `f2208ae` 改为借用路径修正。代码/测试头部 `f2208ae` 已通过推送 Rust/规范/原型 CI [#907](https://github.com/JayM0826/PAOS/actions/runs/49342867284)、PR CI [#908](https://github.com/JayM0826/PAOS/actions/runs/49342884471)、推送 QEMU [#432](https://github.com/JayM0826/PAOS/actions/runs/49342867257) 和 PR QEMU [#433](https://github.com/JayM0826/PAOS/actions/runs/49342884236)；x86_64 与 ARM64 的启动/持久化检查通过。两次 Rust CI 中真实 ext4 夹具也通过。后续双语文档头部 `7a42e0a` 已通过推送 Rust/规范/原型 CI [#911](https://github.com/JayM0826/PAOS/actions/runs/49345048476)、PR CI [#912](https://github.com/JayM0826/PAOS/actions/runs/49345064528) 和双架构 PR QEMU [#435](https://github.com/JayM0826/PAOS/actions/runs/49345064376)。本地规范、pilot oracle、布局、双语结构和 diff 检查通过；此 Windows 主机没有 Cargo 工具链。目录同步仅由 Unix 实现；非 Unix 平台不宣称具有等效的耐久性保证。本工作仍只是本地快照导出，不等于完整备份/恢复或 CTS-049 证据。89 项规范系统 CTS 仍全部为 `not_run`；PR #125 仍开放、未合并、可合并并堆叠在 #124 上。

## WP-012 lifecycle branch sync after unsafe-marker review, 2026-12-14

Merge commit `bdfc45f` brings the latest approved ext4 branch head `3290ad9` into lifecycle PR #125. The only conflict was the progress record; resolution preserves the WP-042 snapshot review and the ext4 unsafe-marker recovery review. Runtime changes merged cleanly. Synchronized head push Rust/spec/pilot CI [#901](https://github.com/JayM0826/PAOS/actions/runs/49335701700) and PR CI [#902](https://github.com/JayM0826/PAOS/actions/runs/49335723636) passed on x86_64 and ARM64 with the physical ext4 fixture; push QEMU [#427](https://github.com/JayM0826/PAOS/actions/runs/49335701052) and PR QEMU [#428](https://github.com/JayM0826/PAOS/actions/runs/49335724289) passed on both architectures. PR #125 remains open, unmerged, mergeable and stacked on #124. CTS-049, REQ-045 and physical power-loss qualification remain incomplete.

## WP-012 不安全标记复审后的生命周期分支同步，2026-12-14

合并提交 `bdfc45f` 将获批 ext4 分支最新头部 `3290ad9` 纳入生命周期 PR #125。唯一冲突位于进度记录；解决时保留了 WP-042 快照自审和 ext4 异常标记恢复自审，运行时代码无冲突并自动合并。同步后的头部已在 x86_64、ARM64 通过推送 Rust/规范/原型 CI [#901](https://github.com/JayM0826/PAOS/actions/runs/49335701700) 和 PR CI [#902](https://github.com/JayM0826/PAOS/actions/runs/49335723636)，包括真实 ext4 夹具；推送 QEMU [#427](https://github.com/JayM0826/PAOS/actions/runs/49335701052) 与 PR QEMU [#428](https://github.com/JayM0826/PAOS/actions/runs/49335724289) 也已在两种架构通过。PR #125 仍开放、未合并、当前可合并并堆叠在 #124 上。CTS-049、REQ-045 和实物断电资格验证仍未完成。

## WP-042 snapshot format/source consistency self-review, 2026-12-14

The snapshot reader previously accepted a pilot-3 database relabeled as `pilot-snapshot-1`, which bypasses format-2's required lifecycle-journal validation. Snapshot inspection now checks that format 2 is paired with source `pilot-3`, and that format 1 is not paired with `pilot-3`. The prior format-1 compatibility path without source-version metadata remains supported. Tests cover both the rejected downgrade and accepted legacy snapshot. Code/test head `5f54494` passed Rust/spec/pilot CI on x86_64 and ARM64, including `cargo fmt`, workspace tests, build, Clippy, migration/rollback checks, package validation and the physical ext4 ENOSPC fixture ([push #889](https://github.com/JayM0826/PAOS/actions/runs/49325748002), [PR #890](https://github.com/JayM0826/PAOS/actions/runs/49325761737)); both new snapshot regressions passed on both architectures. PR QEMU [#418](https://github.com/JayM0826/PAOS/actions/runs/49325761973) and push QEMU [#417](https://github.com/JayM0826/PAOS/actions/runs/49325748013) passed boot and persistent-state checks on x86_64 and ARM64. This Windows host has no Cargo toolchain. The consistency check is not a cryptographic integrity proof; CTS-049 remains incomplete.

## WP-042 快照格式/源版本一致性自审，2026-12-14

此前快照读取会接受把 pilot-3 数据库改标为 `pilot-snapshot-1` 的情况，从而绕过格式 2 必须核验生命周期日志的检查。现要求格式 2 对应源库 `pilot-3`，格式 1 不得对应 `pilot-3`；没有源版本元数据的旧格式 1 兼容路径仍保留。回归用例覆盖拒绝降级标签和接受旧快照。代码/测试头部 `5f54494` 已在 x86_64 与 ARM64 通过 Rust/规范/原型 CI，包括 `cargo fmt`、工作区测试、构建、Clippy、迁移/回滚检查、Linux 安装包验证和真实 ext4 ENOSPC 夹具（[推送 #889](https://github.com/JayM0826/PAOS/actions/runs/49325748002)、[PR #890](https://github.com/JayM0826/PAOS/actions/runs/49325761737)）；新增的两个快照回归在两种架构均通过。PR QEMU [#418](https://github.com/JayM0826/PAOS/actions/runs/49325761973) 和推送 QEMU [#417](https://github.com/JayM0826/PAOS/actions/runs/49325748013) 均已在 x86_64 和 ARM64 通过启动与持久化核验。本 Windows 主机没有 Cargo 工具链。该一致性检查不构成密码学完整性证明；CTS-049 仍未完成。

## WP-042 deterministic snapshot/migration interleaving regression, 2026-12-14

Self-review closed the known regression gap in the snapshot migration fix. A new Core test opens a pilot-2 database for export, commits the pilot-2 to pilot-3 migration at a deterministic pre-`VACUUM INTO` boundary, then checks the actual exported copy is labeled `pilot-snapshot-2` / `pilot-3` and contains the lifecycle journal. The format-label finalizer is shared with the production export path. This Windows host has no Cargo toolchain, so no local Rust test result is claimed. Head `723a8b5` passed Rust/spec/pilot CI on x86_64 and ARM64 ([push #883](https://github.com/JayM0826/PAOS/actions/runs/49319064546), [PR #884](https://github.com/JayM0826/PAOS/actions/runs/49319079936)); the targeted regression passed, and the physical ext4 fixture passed. Dual-architecture QEMU also passed ([push #412](https://github.com/JayM0826/PAOS/actions/runs/49319064897), [PR #413](https://github.com/JayM0826/PAOS/actions/runs/49319079961)). The regression is not system CTS evidence, and CTS-049 remains incomplete.

## WP-042 快照/迁移确定性交错回归，2026-12-14

自审补上了快照迁移修复此前缺少的回归覆盖。新增 Core 测试先打开 pilot-2 数据库准备导出，再在确定的 `VACUUM INTO` 前切点提交 pilot-2 到 pilot-3 迁移，最后检查真实导出副本标记为 `pilot-snapshot-2` / `pilot-3`，且包含生命周期日志。生产导出也使用同一份格式标记逻辑。本 Windows 主机没有 Cargo 工具链，因此不声称本地 Rust 测试通过。头部 `723a8b5` 已在 x86_64 与 ARM64 通过 Rust/规范/原型 CI（[推送 #883](https://github.com/JayM0826/PAOS/actions/runs/49319064546)、[PR #884](https://github.com/JayM0826/PAOS/actions/runs/49319079936)）；目标回归用例和真实 ext4 夹具均通过。双架构 QEMU 也已通过（[推送 #412](https://github.com/JayM0826/PAOS/actions/runs/49319064897)、[PR #413](https://github.com/JayM0826/PAOS/actions/runs/49319079961)）。该回归不等于系统 CTS 证据；CTS-049 仍未完成。

## WP-012 fail-closed regression and lifecycle stack sync, 2026-12-14

The open lifecycle-journal PR #125 now includes the latest approved ext4 review and its deterministic Linux regression through merge commit `69ee1cb`. The regression confirms that `path_exists` returns false only for ENOENT and propagates ENOTDIR from a sidecar lookup beneath a regular file. The code/test head `2bd2099` passed PR Rust/spec/pilot CI [#872](https://github.com/JayM0826/PAOS/actions/runs/49309473514), dual-architecture QEMU [#405](https://github.com/JayM0826/PAOS/actions/runs/49309473581), push CI [#871](https://github.com/JayM0826/PAOS/actions/runs/49309458115), and push QEMU [#404](https://github.com/JayM0826/PAOS/actions/runs/49309457527). Synchronized PR #125 head `69ee1cb` passed PR Rust/spec/pilot CI [#876](https://github.com/JayM0826/PAOS/actions/runs/49311997471), dual-architecture QEMU [#408](https://github.com/JayM0826/PAOS/actions/runs/49311997268), push CI [#875](https://github.com/JayM0826/PAOS/actions/runs/49311987368), and push QEMU [#407](https://github.com/JayM0826/PAOS/actions/runs/49311987349). Local diff, bilingual and layout checks passed. Both PRs remain open and unmerged. All canonical system CTS remain `not_run`; CTS-049, REQ-045 and physical power-loss qualification are incomplete.

## WP-012 fail-closed 回归与生命周期分支同步，2026-12-14

开放中的生命周期日志 PR #125 现通过合并提交 `69ee1cb` 纳入获批的最新 ext4 复审及确定性 Linux 回归。该回归确认 `path_exists` 只有遇到 ENOENT 才返回 false；对普通文件子路径的 sidecar 查询产生 ENOTDIR 时继续传播错误。代码/测试头部 `2bd2099` 已通过 PR Rust/规范/原型 CI [#872](https://github.com/JayM0826/PAOS/actions/runs/49309473514)、双架构 QEMU [#405](https://github.com/JayM0826/PAOS/actions/runs/49309473581)、推送 CI [#871](https://github.com/JayM0826/PAOS/actions/runs/49309458115) 和推送 QEMU [#404](https://github.com/JayM0826/PAOS/actions/runs/49309457527)。同步后的 PR #125 头部 `69ee1cb` 已通过 PR Rust/规范/原型 CI [#876](https://github.com/JayM0826/PAOS/actions/runs/49311997471)、双架构 QEMU [#408](https://github.com/JayM0826/PAOS/actions/runs/49311997268)、推送 CI [#875](https://github.com/JayM0826/PAOS/actions/runs/49311987368) 和推送 QEMU [#407](https://github.com/JayM0826/PAOS/actions/runs/49311987349)。本地 diff、双语与布局检查通过。两个 PR 仍开放、未合并。规范系统 CTS 仍全部为 `not_run`；CTS-049、REQ-045 和实物断电资格验证仍未完成。

## WP-012 approved ext4 fix and lifecycle stack sync, 2026-12-14

The lifecycle-journal branch now includes the latest approved ext4 code and bilingual implementation note through merge commit `fe080b7`, preserving the WP-042 staged-snapshot format fix. Self-review retains the recovery rule that an unproven sidecar repair remains read-only and the fail-closed rule that only `ENOENT` means a missing marker. PR #125 remains open and stacked on PR #124. Current head passed PR Rust/spec/pilot CI [#868](https://github.com/JayM0826/PAOS/actions/runs/49304052029), PR dual-architecture QEMU [#402](https://github.com/JayM0826/PAOS/actions/runs/49304052150), push CI [#867](https://github.com/JayM0826/PAOS/actions/runs/49304038315) and push QEMU [#401](https://github.com/JayM0826/PAOS/actions/runs/49304038437). Local diff, bilingual and layout checks passed. No focused filesystem-error regression was added; all 89 canonical CTS remain `not_run`, and CTS-049/REQ-045 plus physical power-loss qualification remain incomplete.

## WP-012 获批 ext4 修复及生命周期分支同步，2026-12-14

生命周期日志分支现通过合并提交 `fe080b7` 纳入获批的最新 ext4 代码和双语实现说明，并保留 WP-042 从暂存副本确定快照格式的修复。自审确认：无法证明旁路标记修复成功时继续保持只读；只有 `ENOENT` 才表示标记缺失，其余查询错误均关闭写入准入。PR #125 仍开放并堆叠于 PR #124。当前头部已通过 PR Rust/规范/原型 CI [#868](https://github.com/JayM0826/PAOS/actions/runs/49304052029)、PR 双架构 QEMU [#402](https://github.com/JayM0826/PAOS/actions/runs/49304052150)、推送 CI [#867](https://github.com/JayM0826/PAOS/actions/runs/49304038315) 和推送 QEMU [#401](https://github.com/JayM0826/PAOS/actions/runs/49304038437)。本地 diff、双语及布局检查通过。本次没有增加专门覆盖文件系统错误的回归；89 项规范 CTS 仍为 `not_run`，CTS-049/REQ-045 和实物断电资格验证仍未完成。

## WP-012 committed-recovery marker metadata review, 2026-12-14

Self-review found that startup repair checked the degraded latch but could atomically replace an unsafe `.paos-storage` filesystem object after finding a valid committed recovery receipt and reserve. Startup repair now proceeds only when the storage marker is missing or is a service-owned, single-link regular file with mode `0600` on the database device. Malformed contents with safe metadata can still be repaired from the receipt; unsafe marker metadata remains read-only until operator inspection/removal and explicit recovery. The physical ext4 fixture verifies that startup and explicit recovery leave an unsafe marker untouched and deny writes, then confirms recovery after operator removal. Code/test head `e8594b1` passed Rust/spec/pilot CI on x86_64 and ARM64, including the physical ext4 fixture ([push #897](https://github.com/JayM0826/PAOS/actions/runs/49331465497), [PR #898](https://github.com/JayM0826/PAOS/actions/runs/49331480362)); dual-architecture QEMU passed ([push #424](https://github.com/JayM0826/PAOS/actions/runs/49331465491), [PR #425](https://github.com/JayM0826/PAOS/actions/runs/49331480303)). This Windows host has no Cargo toolchain; local bilingual/layout/spec/pilot checks passed. This is not physical power-loss or CTS-049 qualification.

## WP-012 已提交恢复回执与标记属性自审，2026-12-14

自审发现：启动修复在找到有效恢复回执和预留文件后，只检查了降级锁存，却可能原子替换属性不安全的 `.paos-storage` 文件对象。现仅在存储标记缺失，或它是后台账户持有、单硬链接、权限为 `0600` 且与数据库同设备的普通文件时，才允许启动修复。元数据安全但内容损坏的标记仍可凭回执修复；标记对象属性不安全则保持只读，等待操作者检查/移除并显式恢复。真实 ext4 夹具确认启动修复和显式恢复都不改动异常标记、拒绝写入，并在操作者移除标记后确认恢复成功。代码/测试头部 `e8594b1` 已在 x86_64 和 ARM64 通过 Rust/规范/原型 CI，包含真实 ext4 夹具（[推送 #897](https://github.com/JayM0826/PAOS/actions/runs/49331465497)、[PR #898](https://github.com/JayM0826/PAOS/actions/runs/49331480362)）；双架构 QEMU 也通过（[推送 #424](https://github.com/JayM0826/PAOS/actions/runs/49331465491)、[PR #425](https://github.com/JayM0826/PAOS/actions/runs/49331480303)）。本 Windows 主机没有 Cargo 工具链；本地双语/布局/规范/原型检查通过。这不是实物断电或 CTS-049 资格验证。

## WP-012 committed-recovery cleanup failure review, 2026-12-14

Independent read-only review found that `Core::open_protected` propagated errors from opportunistic sidecar repair after a recovery receipt had committed, instead of returning the documented read-only Core. It also found that opening the optional connection used to persist the database degraded latch could itself prevent that diagnostic path from succeeding. The open path now treats any unproven receipt/marker repair as unhealthy, makes the database latch best-effort, and still opens SQLite read-only so this Core instance denies writes. A second review found that `path_exists` collapsed every `lstat` error into “absent”; all sidecar lookups now distinguish `ENOENT` from other errors, so an uninspectable degraded marker cannot admit a writer. Non-`ENOENT` lookup errors fail the protected health check before read-only Core/status output, but do not admit writes. Direct `storage-status` and read-only CLI methods do not run recovery repair. A dedicated Linux unit regression now checks that a missing path returns false while `ENOTDIR` propagates as `UNSUPPORTED`. Current code/test head `2bd2099` passed Rust/spec/pilot CI [#872](https://github.com/JayM0826/PAOS/actions/runs/49309473514), dual-architecture QEMU [#405](https://github.com/JayM0826/PAOS/actions/runs/49309473581), push CI [#871](https://github.com/JayM0826/PAOS/actions/runs/49309458115), and push QEMU [#404](https://github.com/JayM0826/PAOS/actions/runs/49309457527). Local diff, bilingual and layout checks passed; this Windows host has no Cargo toolchain. CTS-049 remains incomplete.

## WP-012 恢复提交后清理失败自审，2026-12-14

独立只读复审发现，恢复回执提交后，`Core::open_protected` 若在尽力修复旁路标记时遇到错误，会直接返回错误，而不是按设计返回只读 Core；用于尽力持久化数据库降级锁存的可写连接本身也可能阻断诊断路径。现改为：无法证明回执/标记修复完成时维持未确认健康状态；数据库降级锁存尽力写入；仍尝试以只读方式打开 SQLite，使此 Core 实例拒绝写入。第二轮复审发现 `path_exists` 会把全部 `lstat` 错误折叠成“不存在”；现改为区分 `ENOENT` 与其他错误，降级锁存无法检查时关闭写入。非 `ENOENT` 查询错误会使受保护健康检查在返回只读 Core/状态前失败，但不会准入写入者。`storage-status` 和只读 CLI 方法不执行恢复修复。现增加 Linux 单元回归：缺失路径返回 false，而 `ENOTDIR` 错误继续传播为 `UNSUPPORTED`。代码/测试头部 `2bd2099` 已通过 Rust/规范/原型 CI [#872](https://github.com/JayM0826/PAOS/actions/runs/49309473514)、双架构 QEMU [#405](https://github.com/JayM0826/PAOS/actions/runs/49309473581)、推送 CI [#871](https://github.com/JayM0826/PAOS/actions/runs/49309458115) 和推送 QEMU [#404](https://github.com/JayM0826/PAOS/actions/runs/49309457527)。本地 diff、双语和布局检查通过；此 Windows 主机没有 Cargo 工具链。CTS-049 仍未完成。

## WP-012 stacked lifecycle branch synchronization, 2026-12-14

The open lifecycle-journal PR #125 was based on an earlier ext4 implementation revision. Its branch now includes the latest reviewed ext4 head `3e34f61` through synchronization commit `38b0198`, so the PR stack has one coherent parent. Rust/spec/pilot CI [#847](https://github.com/JayM0826/PAOS/actions/runs/49281319791), push CI [#846](https://github.com/JayM0826/PAOS/actions/runs/49281307345), and dual-architecture QEMU [#387](https://github.com/JayM0826/PAOS/actions/runs/49281319781) plus push QEMU [#386](https://github.com/JayM0826/PAOS/actions/runs/49281307331) all passed. The bilingual roadmap now records the current PR heads and evidence instead of stale pre-sync revisions. No lifecycle policy or runtime behavior changed; REQ-045 decisions and CTS-049 remain open.

## WP-012 堆叠生命周期分支同步，2026-12-14

开放中的生命周期日志 PR #125 原先基于较早的 ext4 实现版本。现通过同步提交 `38b0198` 将最新评审中的 ext4 头部 `3e34f61` 纳入，使两项 PR 使用一致的父分支。Rust/规范/原型 CI [#847](https://github.com/JayM0826/PAOS/actions/runs/49281319791)、推送 CI [#846](https://github.com/JayM0826/PAOS/actions/runs/49281307345)、双架构 QEMU [#387](https://github.com/JayM0826/PAOS/actions/runs/49281319781) 与推送 QEMU [#386](https://github.com/JayM0826/PAOS/actions/runs/49281307331) 均已通过。双语路线图已改为记录当前 PR 与验证证据，不再沿用同步前的旧版本。未改变生命周期策略或运行时行为；REQ-045 决策和 CTS-049 仍待完成。

## WP-042 snapshot migration race review, 2026-12-14

Independent review found that snapshot export read the source database version before `VACUUM INTO`. If a pilot-2 to pilot-3 migration committed between those operations, the staged copy could contain pilot-3 data while being labeled as a pilot-snapshot-1 export from pilot-2. The exporter now reads the version from the staged copy and derives both snapshot labels from that same consistent database image. The bilingual snapshot guide records this invariant. Code commit `534d59b` was followed by documentation/roadmap sync `16410da`; this current head passed PR Rust/spec/pilot CI [#856](https://github.com/JayM0826/PAOS/actions/runs/49295083751), dual-architecture QEMU [#391](https://github.com/JayM0826/PAOS/actions/runs/49295083828) and push CI [#855](https://github.com/JayM0826/PAOS/actions/runs/49295074154). Local diff, bilingual and layout checks passed. No dedicated interleaving regression was added for this fix, so the existing CI results do not claim to deterministically reproduce the migration race. All 89 canonical system CTS remain `not_run`; CTS-049 is incomplete.

## WP-042 快照迁移竞态自审，2026-12-14

独立复审发现：快照导出在 `VACUUM INTO` 之前读取源库版本；若 pilot-2 到 pilot-3 的迁移在这两步之间提交，暂存副本可能已包含 pilot-3 数据，却被标成来自 pilot-2 的 pilot-snapshot-1。现改为从暂存副本读取版本，并由同一份一致数据库镜像确定源库和快照格式。双语快照指南已记录该不变量。代码提交 `534d59b` 后又有文档/路线图同步提交 `16410da`；当前头部已通过 PR Rust/规范/原型 CI [#856](https://github.com/JayM0826/PAOS/actions/runs/49295083751)、双架构 QEMU [#391](https://github.com/JayM0826/PAOS/actions/runs/49295083828) 和推送 CI [#855](https://github.com/JayM0826/PAOS/actions/runs/49295074154)。本地 diff、双语和布局检查通过。本次修复没有增加专门控制迁移/快照交错的回归用例，因此现有 CI 通过不代表可确定复现该竞态。89 项规范系统 CTS 仍全部为 `not_run`；CTS-049 尚未完成。
## WP-012 protected active-transaction SQLITE_FULL regression, 2026-12-14

Independent review found that an active `SQLITE_FULL` transaction had only been observed in the standalone in-memory case; the protected ext4 path covered SQLite's automatic full-transaction rollback. The disposable ext4 fixture now opens a second protected pilot, applies a SQLite page ceiling, and forces `SQLITE_FULL` while the invocation transaction is still active. It checks that transaction drop rolls back before the admission guard releases the reserve and persists degraded state, that invocation/quota state remains unchanged, and that later writes are denied. This complements, but does not replace, the separate physical ext4 ENOSPC case. Head `214f600` passed PR Rust/spec/pilot CI [#843](https://github.com/JayM0826/PAOS/actions/runs/49278034863), push CI [#842](https://github.com/JayM0826/PAOS/actions/runs/49278027205) and QEMU [#384](https://github.com/JayM0826/PAOS/actions/runs/49278034990); the physical ext4 fixture ran on x86_64 and QEMU passed on x86_64 and ARM64. CTS-049 remains incomplete.

## WP-012 受保护 Core 活动事务 SQLITE_FULL 回归，2026-12-14

独立复核发现，活动事务中的 `SQLITE_FULL` 此前只在独立内存用例中观察；受保护 ext4 路径覆盖的是 SQLite 自动回滚整笔事务的情况。现为一次性 ext4 夹具增加第二个受保护原型数据库，设置 SQLite 页数上限，并在调用事务仍活动时触发 `SQLITE_FULL`。用例核对事务对象先回滚，随后准入锁才释放预留并持久化降级状态；调用/配额状态不变，后续写入被拒绝。此测试补充而不替代真实 ext4 ENOSPC 用例。当前头部 `214f600` 已通过 PR Rust/规范/原型 CI [#843](https://github.com/JayM0826/PAOS/actions/runs/49278034863)、推送 CI [#842](https://github.com/JayM0826/PAOS/actions/runs/49278027205) 和 QEMU [#384](https://github.com/JayM0826/PAOS/actions/runs/49278034990)；真实 ext4 夹具在 x86_64 运行，QEMU 在 x86_64 与 ARM64 通过。CTS-049 仍未完成。

## WP-012 interrupted-initialization diagnostics / WP-012 中断初始化诊断说明，2026-12-14

Independent review confirmed that an interrupted pre-profile initialization returns `UNAVAILABLE` from `storage-status` because the protected profile transaction has not committed. This is the documented retryable state: stop all legacy writers and rerun `storage-init` with the same explicit reserve size. The bilingual operator notes now state this directly; no runtime behavior changed. The initialization crash fixture already verifies that same-size retry succeeds. CTS-049 remains incomplete.

独立复审确认：配置事务提交前若初始化中断，`storage-status` 会因尚无受保护配置而返回 `UNAVAILABLE`。这是文档规定的可重试状态：停止所有旧写入进程，再用相同的明确预留容量重跑 `storage-init`。双语运维说明现已直述该行为；运行时代码未改变。现有初始化崩溃夹具已验证相同容量重试成功。CTS-049 仍未完成。

## WP-012 ext4 reserve-release power-cut evidence, 2026-12-14

The approved first ext4 slice now has a second QEMU crash case. A test-only SQLite trigger attempts a real 32 MiB write during an invocation after earlier transaction updates, with a 64 MiB ext4 guest disk held near full. The probe cuts the guest after the reserve file has been removed and its parent directory synced, but before the degraded marker or database audit is persisted. On reboot, the recovery probe verifies the queue and prior receipt, checks that the trigger table has no partial row and no idempotency binding exists, records degraded state, restores the reserve with a stable recovery ID, then retries and replays the same invocation once. This tests an abrupt virtual-machine stop at the reserve-release boundary; it is not physical power-loss qualification. Current head `b6a3ed5` passed [PR Rust/spec/pilot CI #806](https://github.com/JayM0826/PAOS/actions/runs/49255439795) and [PR QEMU #371](https://github.com/JayM0826/PAOS/actions/runs/49255439898) on x86_64 and ARM64. Local spec, pilot oracle, layout, bilingual, shell syntax and diff checks also passed. All 89 canonical system CTS remain `not_run`; CTS-049 remains incomplete.

## WP-012 ext4 预留释放断电证据，2026-12-14

已批准的 ext4 首版现新增第二个 QEMU 崩溃场景。仅用于测试的 SQLite 触发器会在调用事务已完成前序更新后，尝试真实写入 32 MiB 数据；64 MiB ext4 虚拟磁盘保持接近写满。探针精确停在预留文件删除且父目录同步之后、降级标记和数据库审计落盘之前。重启后，恢复探针核对队列与先前回执，确认触发器表没有部分数据、幂等绑定不存在，记录降级状态，以稳定恢复 ID 重建预留，再用同一请求重试并重放一次。此处验证的是预留释放边界的虚拟机突然停止，不构成实物断电认证。当前头部 `b6a3ed5` 已在 x86_64 与 ARM64 通过 [PR Rust/规范/原型 CI #806](https://github.com/JayM0826/PAOS/actions/runs/49255439795) 和 [PR QEMU #371](https://github.com/JayM0826/PAOS/actions/runs/49255439898)。本地规范、原型 oracle、布局、双语、shell 语法和 diff 检查也已通过。89 项规范系统 CTS 仍全部为 `not_run`；CTS-049 仍未完成。

## WP-012 ext4 initialization and FIFO self-review, 2026-12-14

Self-review of the approved ext4 pilot found that `Store::open` could hang while reading the SQLite application ID if the database path was replaced by a FIFO. The read now uses `O_NONBLOCK` and verifies the opened descriptor; the physical ext4 fixture has a five-second-bounded child regression. Added crash cuts after syncing the initialization marker, after the profile transaction, and after the recovery ready marker. The protected SQLite application ID now commits with the profile metadata and is restored in receipt-based recovery, preventing an interrupted initialization from being reopened as an unprotected legacy database. The ext4 fixture also retries the pre-transaction initialization cut, recovers the post-transaction cut with a stable ID, checks receipt replay, and repairs a crash after the ready marker. Runtime commit `c07f147` passed [Rust/spec/pilot CI #783](https://github.com/JayM0826/PAOS/actions/runs/49212720774) on x86_64 and ARM64, including the physical ext4 ENOSPC fixture on x86_64; [QEMU #354](https://github.com/JayM0826/PAOS/actions/runs/49212720762) passed on both architectures. The following documentation-only commit records these results. The first CI attempt caught formatting only; those rustfmt changes are in `c07f147`. This remains a first local reserve slice, not complete ext4 qualification or CTS-049. See [PR #124](https://github.com/JayM0826/PAOS/pull/124) and [WP-012 implementation notes](docs/WP-012-EXT4-RESERVE-IMPLEMENTATION.md).

## WP-012 ext4 初始化与 FIFO 自审，2026-12-14

对已批准的 ext4 原型进行自审时发现：如果数据库路径被替换为 FIFO，`Store::open` 读取 SQLite application ID 时可能一直阻塞。现改用 `O_NONBLOCK` 并核验打开后的文件描述符；真实 ext4 夹具新增五秒限时子进程回归。新增初始化标记同步后、配置事务提交后、恢复 ready 标记后的崩溃切点。受保护 SQLite application ID 现与配置元数据同事务提交，并在基于回执的恢复中补齐，避免初始化中断后数据库被重新识别为未保护旧库。ext4 夹具还覆盖事务前初始化重试、事务后使用稳定 ID 恢复、回执重放，以及 ready 标记之后崩溃的修复。运行时代码提交 `c07f147` 已在 x86_64 与 ARM64 通过 [Rust/规范/原型 CI #783](https://github.com/JayM0826/PAOS/actions/runs/49212720774)，包含 x86_64 真实 ext4 ENOSPC 夹具；[QEMU #354](https://github.com/JayM0826/PAOS/actions/runs/49212720762) 也已在两种架构通过；随后仅文档更新的提交记录了这些结果。首轮 CI 只发现格式问题，已在提交 `c07f147` 修正。该工作仍只是本地预留机制的首个切片，不代表 ext4 完整验收或 CTS-049 完成。详见 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 和 [WP-012 实现说明](docs/WP-012-EXT4-RESERVE-IMPLEMENTATION.md)。

## WP-012 malformed ext4 sidecar recovery regression, 2026-12-13

Self-review of [PR #124](https://github.com/JayM0826/PAOS/pull/124) found that malformed or unsafe sidecars must remain diagnosable as degraded read-only storage, while never admitting a writer. The Linux ext4 fixture corrupts the storage marker with invalid UTF-8, verifies read-only status and blocked writes, and exercises stable-ID recovery. It removes the reserve before opening Core so a prior durable recovery receipt cannot hide the degraded-startup path through safe automatic marker repair. A second case makes the reserve mode unsafe, verifies writes remain blocked and recovery refuses to replace it, then removes it as an explicit operator action and recovers. A further review found that opening a FIFO marker could block before file-type validation; marker reads now use `O_NONBLOCK`, and a time-bounded child regression verifies that status returns degraded instead of hanging. Independent code review found malformed recovery receipts could be replayed as success; strict deserialization now checks all bindings and rejects unknown or duplicate fields, with ext4 regressions for each case. Current-head GitHub [CI #679](https://github.com/JayM0826/PAOS/actions/runs/49170075627) passed formatting, workspace tests/build/Clippy, migration and Linux package checks on x86_64 and ARM64, spec/oracle checks, and the physical ext4 fixture on x86_64. That fixture recorded 4 MiB free before the 32 MiB failed audit write, a 128 KiB reserve, zero measured free-space delta for the bounded recovery transaction, and 1 MiB required headroom. Current-head [QEMU #286](https://github.com/JayM0826/PAOS/actions/runs/49170075624) passed on both architectures. This Windows host has no Rust toolchain, so Rust evidence comes from CI. These are regression and pilot results, not complete storage or system qualification; all 89 canonical CTS remain `not_run`, and CTS-049 is incomplete.

The latest self-review closed two more gaps: unsafe degraded-latch metadata now preserves read-only startup, while automatic receipt repair skips unsafe latches and explicit recovery refuses to replace them; protected SQLite opens now use the same canonical path as storage validation/locking, while ordinary in-memory URI paths retain their semantics. The physical ext4 fixture and current Rust/spec/pilot CI [#699](https://github.com/JayM0826/PAOS/actions/runs/49177879870) passed formatting, workspace tests/build/Clippy, migration, x86_64/ARM64 package checks and spec/pilot oracles. Runtime commit `9caf0af` passed QEMU [#302](https://github.com/JayM0826/PAOS/actions/runs/49177879903) on both architectures; documentation-only head CI [#703](https://github.com/JayM0826/PAOS/actions/runs/49178331902) also passed, and QEMU [#305](https://github.com/JayM0826/PAOS/actions/runs/49178331783) later passed on x86_64 and ARM64. All 89 canonical CTS remain `not_run`; CTS-049 remains incomplete.

## WP-012 损坏 ext4 sidecar 恢复回归，2026-12-13

对 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 的自审发现：损坏或不安全的 sidecar 必须能显示为“降级只读”，同时绝不允许写入。Linux ext4 夹具会用无效 UTF-8 破坏存储标记，检查只读状态和写入拒绝，并验证稳定 ID 恢复。测试在打开 Core 前先移除预留文件，避免已有的持久恢复回执触发安全的自动标记修复，从而掩盖降级启动路径。第二个用例把预留文件权限改为不安全状态，验证写入仍被阻止、恢复拒绝覆盖；随后由测试中的操作者显式移除该文件再恢复。进一步自审发现，FIFO 标记会在文件类型核验前阻塞打开；现已用 `O_NONBLOCK` 读取标记，并增加有时限的子进程回归，验证状态查询不会挂起而会返回降级。独立代码审查发现损坏恢复回执可能被错误重放；现在采用严格反序列化核验全部绑定，并拒绝未知字段和重复键，ext4 夹具覆盖相应回归。当前头部 GitHub [CI #679](https://github.com/JayM0826/PAOS/actions/runs/49170075627) 已通过 x86_64 与 ARM64 的格式、工作区测试/构建/Clippy、迁移和 Linux 安装包检查，以及规范/oracle 检查；x86_64 的真实 ext4 夹具也通过。该夹具记录了 32 MiB 审计失败写入前尚余 4 MiB、预留 128 KiB、恢复事务实测额外空间变化为 0、恢复要求余量 1 MiB。当前头部 [QEMU #286](https://github.com/JayM0826/PAOS/actions/runs/49170075624) 已在两个架构通过。当前 Windows 主机没有 Rust 工具链，因此 Rust 结果来自 CI。这些是回归和原型验证，不等于完整存储或系统认证；89 项规范 CTS 仍全部为 `not_run`，CTS-049 尚未完成。

最新自审又关闭了两处缺口：降级锁存权限异常时仍可只读启动；自动回执修复会跳过异常锁存，显式恢复拒绝覆盖它。受保护的 SQLite 数据库现统一使用与存储校验/加锁相同的规范路径，普通内存 URI 保留原语义。真实 ext4 夹具及当前 Rust/规范/原型 CI [#699](https://github.com/JayM0826/PAOS/actions/runs/49177879870) 已通过格式、工作区测试/构建/Clippy、迁移、x86_64/ARM64 安装包和规范/原型 oracle。运行时代码提交 `9caf0af` 的 x86_64 与 ARM64 QEMU [#302](https://github.com/JayM0826/PAOS/actions/runs/49177879903) 已通过；仅文档更新头部 CI [#703](https://github.com/JayM0826/PAOS/actions/runs/49178331902) 也已通过，QEMU [#305](https://github.com/JayM0826/PAOS/actions/runs/49178331783) 后续也在 x86_64 与 ARM64 通过。89 项规范 CTS 仍全部为 `not_run`，CTS-049 尚未完成。

## WP-012 ext4 reserve recovery after QEMU power cut, 2026-12-13

Added a reserve-enabled QEMU case alongside the existing reserve-disabled full-disk path. The guest enables `ext4-reserve-v1`, exhausts its ext4 data disk during a queued invocation, verifies `RESOURCE_EXHAUSTED` without charging quota or changing the queued run, and commits the degraded marker/audit. The host then hard-stops the VM; a second boot reopens the same disk, verifies degraded state and audit continuity, recovers with a stable ID, restores the reserve, replays the prior receipt, and completes/replays the queued call once. Rust/spec/pilot CI [#596](https://github.com/JayM0826/PAOS/actions/runs/49136619386) and QEMU boot/recovery CI [#253](https://github.com/JayM0826/PAOS/actions/runs/49136619408) passed; the new two-boot case ran on x86_64 and ARM64. Local Bash syntax, Python AST syntax and `git diff --check` passed; this Windows host cannot run the Linux QEMU guest. This is virtual power-cut evidence after the degraded marker/audit commit, not a cut inside the failing invocation/degradation sequence or physical power-loss qualification. It adds partial evidence for CTS-049/REQ-045 only; all 89 canonical CTS remain `not_run`, and CTS-049 is incomplete. See [PR #124](https://github.com/JayM0826/PAOS/pull/124) and the [QEMU test description](distribution/README.md).

## WP-012 ext4 预留在 QEMU 断电后的恢复，2026-12-13

在原有未启用预留的满盘 QEMU 用例旁，新增启用预留的场景。虚拟机启用 `ext4-reserve-v1`，在排队调用期间写满 ext4 数据盘，验证返回 `RESOURCE_EXHAUSTED`，且配额未扣减、任务仍排队，然后提交降级标记和审计。宿主强制停止虚拟机；第二次启动复用同一磁盘，核对降级状态和审计连续性，使用稳定恢复 ID 修复并恢复容量预留，重放原回执，再让排队调用只完成/重放一次。Rust/规范/原型 CI [#596](https://github.com/JayM0826/PAOS/actions/runs/49136619386) 与 QEMU 启动/恢复 CI [#253](https://github.com/JayM0826/PAOS/actions/runs/49136619408) 均通过；新增两次启动场景在 x86_64 和 ARM64 运行。当前 Windows 主机通过 Bash 语法、Python AST 语法和 `git diff --check`，无法运行 Linux QEMU 虚拟机。该证据覆盖降级标记/审计提交后的虚拟断电恢复，不代表失败调用/降级写入过程中的断电或实物断电；它只为 CTS-049/REQ-045 补充部分证据。89 项规范 CTS 仍全部为 `not_run`，CTS-049 未完成。详见 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 和 [QEMU 测试说明](distribution/README.md)。

## WP-012 ext4 independent self-review follow-up, 2026-12-13

Independent contract and storage reviews found gaps in database/ext4 device binding, initialization revalidation under the stable lock, recovery writes before reserve restoration, recovery replay headroom, changed-size recovery after a process stop, and stale profile data in a long-lived Core. The implementation now binds the database file to the verified ext4 device; rechecks initialization state after locking; keeps reserve restoration filesystem-only until headroom is verified; closes the replay headroom loophole; repairs a committed recovery from its durable receipt; and reloads the current profile under the write lock. The Linux physical fixture exercises each of these recovery cases, including a process stop after removing the final degraded marker. Pilot-1 migrations now explicitly require all old writers to be stopped; a daemon opened while degraded must restart after CLI recovery.

The ext4 implementation commit passed GitHub Actions formatting, workspace tests, build, Clippy, the physical ext4 fixture on Ubuntu x86_64, static spec/oracle checks, and QEMU startup/recovery on x86_64 and ARM64: [Rust/spec/pilot CI run #572](https://github.com/JayM0826/PAOS/actions/runs/49122152470) · [QEMU run #241](https://github.com/JayM0826/PAOS/actions/runs/49122152485). The fixture began with 4 MiB free before a 32 MiB audit write; its changed-size recovery probe reported a 128 KiB reserve, zero measured free-space delta for the bounded recovery commit after reserve preallocation, and at least 1 MiB headroom. This Windows host has no Cargo/Rust toolchain, so Rust evidence for this revision comes from CI; the local spec/oracle/layout/bilingual scripts and `git diff --check` passed. These results cover a disposable ext4 fixture and bounded process aborts, not sudden physical power loss or every ext4 mount configuration. All 89 canonical CTS remain `not_run`, and CTS-049 is incomplete. See [PR #124, open for review](https://github.com/JayM0826/PAOS/pull/124), [the bilingual implementation note](docs/WP-012-EXT4-RESERVE-IMPLEMENTATION.md), and the approved [WP-012 design](https://github.com/JayM0826/PAOS/pull/83).

## WP-012 Linux ext4 reserve implementation candidate, 2026-12-13

The first opt-in implementation candidate adds an ext4-only reserve profile, stable writer lock, degraded-state marker/audit, explicit recovery IDs, and a physical ext4 test with process-abort cuts around reserve release and recovery commit. It advances the pilot schema to `pilot-2`, so older writers reject the updated database. Windows checks pass: pinned Rust 1.100.1 formatting, all workspace tests (51 passed, 2 ignored), Clippy with warnings denied, plus spec/oracle/layout/bilingual checks. Linux CI run [#566](https://github.com/JayM0826/PAOS/actions/runs/49117918046) passed on x86_64 and ARM64, including the real ext4 loop-device fixture. It observed a 64 KiB reserve, 24 KiB recovery-transaction growth, and at least 1 MiB recovery headroom. QEMU run [#236](https://github.com/JayM0826/PAOS/actions/runs/49117918175) passed on both architectures, including migration interruption/recovery, old-binary rejection, full-disk and invocation cuts; x86_64 also passed boot-slot recovery. These are bounded CI results, not evidence for every ext4 mount configuration or sudden physical power loss. All 89 canonical system CTS remain `not_run`; CTS-049 is not complete. See [PR #124](https://github.com/JayM0826/PAOS/pull/124), [the bilingual implementation note](docs/WP-012-EXT4-RESERVE-IMPLEMENTATION.md), and the approved [WP-012 design](https://github.com/JayM0826/PAOS/pull/83).

## WP-012 Linux ext4 预留实现候选，2026-12-13

首个可选实现候选加入仅限 ext4 的容量预留、稳定写入锁、降级标记与审计、显式恢复 ID，以及覆盖预留释放和恢复提交进程中止切点的真实 ext4 测试。数据库格式同时升级到 `pilot-2`，让旧版写入程序拒绝打开更新后的数据库。Windows 检查已通过：固定版 Rust 1.100.1 格式检查、整个工作区测试（51 项通过、2 项忽略）、禁止警告的 Clippy，以及规范/oracle/布局/双语检查。Linux CI [#566](https://github.com/JayM0826/PAOS/actions/runs/49117918046) 已在 x86_64 和 ARM64 通过，包含真实 ext4 loop 设备夹具；实测预留 64 KiB、恢复事务增长 24 KiB，恢复余量至少 1 MiB。QEMU [#236](https://github.com/JayM0826/PAOS/actions/runs/49117918175) 双架构通过，覆盖迁移中断/恢复、旧版拒绝访问、磁盘写满和调用中断；x86_64 还通过启动槽恢复。上述结论仅适用于已测 CI 场景，不代表覆盖所有 ext4 挂载配置或真实物理断电。89 项规范系统 CTS 仍全部为 `not_run`；CTS-049 尚未完成。详见[PR #124](https://github.com/JayM0826/PAOS/pull/124)、[双语实现说明](docs/WP-012-EXT4-RESERVE-IMPLEMENTATION.md)及已批准的 [WP-012 设计](https://github.com/JayM0826/PAOS/pull/83)。

## 2026-12-17 · G0/G1 batch [#131](https://github.com/JayM0826/PAOS/issues/131) / 首批研发验证

Only the [#123 account documentation](https://github.com/JayM0826/PAOS/pull/123) landed on main at [6c895e7](https://github.com/JayM0826/PAOS/actions/runs/50114386530). The branches below have different bases. Counts are per revision and must not be added. / 仅分账户说明已进入主线。以下分支基线各异，各版本测试数不可累加。

| Review / 评审 | Reproducible evidence / 可复核证据 |
|---|---|
| [#132](https://github.com/JayM0826/PAOS/pull/132) · `a529e8e` | [82f0301 failed discovery](https://github.com/JayM0826/PAOS/actions/runs/50109514065/job/154502400022) with zero tests. Windows Python 3.11.7 passed 10 checks, 7 board tests and 10 synthetic QEMU evidence tests. [Linux CI](https://github.com/JayM0826/PAOS/actions/runs/50114344194) and [both QEMU boots](https://github.com/JayM0826/PAOS/actions/runs/50114342206) passed. / 修复空测试集、畸形重复摘要与离线调度样例的目的地、报价、评分及授权列表检查。通过本地 10 项校验、7 项硬件设计和 10 项离线测试，以及 Linux CI 与双架构模拟启动。 |
| [#133](https://github.com/JayM0826/PAOS/pull/133) · `3311a7e` | Windows 53 passed, 2 ignored. [Linux CI](https://github.com/JayM0826/PAOS/actions/runs/50113779437) and [QEMU](https://github.com/JayM0826/PAOS/actions/runs/50113779453) passed. Reproduced INTERNAL on a reserved run ID, then verified audited CONFLICT with unchanged state and quota. The lock probe checks expiry for a new request and replay. / Windows 通过 53 项，忽略 2 项。复现运行 ID 冲突后验证拒绝审计、状态及额度。锁内探针覆盖首调和重放到期。Linux 与模拟启动通过。 |
| [#134](https://github.com/JayM0826/PAOS/pull/134) · `69f21dc` | Windows 53 passed, 2 ignored. Fixed non-Linux compilation, Linux-only fixture guards and the in-memory path exception. [CI](https://github.com/JayM0826/PAOS/actions/runs/50115776308) passed including healthy v1 recovery rejection before explicit upgrade on disposable ext4. [QEMU run](https://github.com/JayM0826/PAOS/actions/runs/50115776498). / Windows 通过 53 项，忽略 2 项。修正跨平台编译、测试条件和内存路径处理。临时 ext4 上验证健康 v1 拒绝恢复，仍可显式升级。 |
| [#135](https://github.com/JayM0826/PAOS/pull/135) · `8fd4c9f` | Windows 63 passed, 2 ignored, including CLI dispatch and byte-identical pilot-2 after journal queries. [Linux CI](https://github.com/JayM0826/PAOS/actions/runs/50116100623) · [QEMU](https://github.com/JayM0826/PAOS/actions/runs/50116100645). / Windows 通过 63 项，忽略 2 项。覆盖 CLI 升级命令分派和日志查询后旧库字节不变。 |

Rust 1.100.1 Windows GNU, locked dependencies. See [commands / 复现命令](management/HANDOVER.md). The WP-012 boot runs were pending at checkpoint. Offline ratings use fictional endpoints. No live model, physical qualification or system CTS run. / Rust 使用锁定依赖。记录时 WP-012 启动实验待完成。离线评级使用虚构端点，未运行真实模型、实机验收或系统 CTS。

## 2026-12-17 · Engineering handover / 研发交接

[Resume guide / 恢复指南](management/README.md) · [Snapshot / 快照](management/HANDOVER.md)

Windows local checks passed for handover structure, spec, bilingual alignment, layout, pilot oracle and WP-033/053 fixtures. In-memory omission of each of the four handover headings, branch and baseline was rejected. No live system CTS or remote CI result is claimed.

Windows 本地交接结构、规范、双语对照、布局、原型参考测试与 WP-033/053 示例检查通过。内存中分别移除交接的四个章节标题、分支及基线，六项均被拒绝。未据此认定系统验收或远端 CI 通过。

## v0.5 · Native intelligence · 2026-12-17

[ADR-029](spec/adr/ADR-029-intelligence.md) connects configuration ratings, budget-aware scheduling and per-operation service declarations. §§40–44 add REQ-091–105 and CTS-102–118, including target builds and decision privacy. All 118 system cases remain `not_run`. Runtime APIs and grants are unchanged. Existing listings need reviewed declarations before automatic selection.

The platform vision covers user control and continuity across devices. Android/iOS replacement is a mobile product goal. CTS-071 separates product and port reviews. CTS-117 covers equal discovery rights. CTS-118 checks model placement across local devices, personal-domain peers and cloud providers under one policy.

## v0.5 · 原生智能 · 2026-12-17

[ADR-029](spec/adr/ADR-029-intelligence.md#zh) 串联配置评级、预算内自动调度和服务发布时的逐操作声明。第 40–44 章新增 REQ-091–105、CTS-102–118，覆盖目标构建和决策隐私。118 项系统验收均为 `not_run`。运行时 API 和授权保持不变。旧条目须经审核补充声明后方可参与自动调度。

明确跨设备延续个人计算环境、由用户掌握控制权的愿景。替代 Android/iOS 限于移动产品目标。CTS-071 区分产品与移植验收，CTS-117 验证服务发现同权，CTS-118 验证本机、个人域内其他设备与云端模型适用统一策略。

`python tools/verify_wp033_proposal.py` · 4 message bodies, 25 simulated selections and 11 invalid declarations checked offline. No real models, payments or runtime CTS. / 离线检查 4 种消息体、25 个模拟选择、11 个非法声明。未运行真实模型、支付或系统 CTS。

## v0.4 · Existing hardware first / 现有硬件优先

[Porting and evidence plan](hardware/README.md) · [适配与验收计划](hardware/README.md#zh)

WP-062 now prioritizes an existing x86_64 PC and an off-the-shelf ARM64 board. REQ-089/090 and CTS-090/100/101 separate hosted runs, independent boot and product claims. No physical device has been qualified. Next, bind both QEMU images to their targets, then record a reproducible task and recovery procedure on each physical family.

WP-062 先适配现有 x86_64 电脑与市售 ARM64 板卡。REQ-089/090 和 CTS-090/100/101 分开记录宿主运行、独立启动与整机结论。暂无通过验收的实物机型。下一步先核验两种 QEMU 镜像与目标的对应关系，再逐类记录可复现的真机任务与恢复流程。

## Architecture v0.4 · 2026-12-17 / 架构草案

[Decision](spec/adr/ADR-028-open-hardware.md) · [PAOS ONE](hardware/README.md) · [Plan / 验收计划](localization/acceptance.zh-CN.md)

Chapters 36–39 add REQ-079–090 and CTS-090–101. The v0.4 plan had 101 system cases, all `not_run`. Older entries below retain their original dates and counts. Firmware, physical controls and a production board remain untested. On Windows with Python 3.11.7 and jsonschema 4.23.0 the seven specification and pilot checks listed in [VALIDATION.txt](VALIDATION.txt) passed. The validator now compares every English and Chinese requirement to the machine contract, including the first 41.

第 36–39 章增加 REQ-079–090 与 CTS-090–101。v0.4 的 101 项系统用例均为 `not_run`，下方历史记录保留当时的数量。参考终端固件、物理控制和量产板卡尚待验证。Windows 上使用 Python 3.11.7 和 jsonschema 4.23.0 通过七项规范与原型检查。校验现在逐条比对中英文正文和机器契约，覆盖此前仅检查编号的前 41 条需求。

## WP-053 · Service discovery draft / 服务发现草案 · 2026-12-17

[ADR-027](spec/adr/ADR-027-service-discovery.md) separates PAOS discovery controls from third-party directories and applications. On Windows, `python tools/verify_wp053_proposal.py` checked both language tables, three fictional lookup exchanges and 22 invalid bodies. The eight SD scenarios remain `not_run`. No provider, device, location, payment or system CTS was exercised.

[ADR-027 中文](spec/adr/ADR-027-service-discovery.md#zh) 区分 PAOS 的发现与授权职责，以及第三方目录和应用的职责。Windows 上运行 `python tools/verify_wp053_proposal.py`，核对双语表、三组虚构查询及响应，拒绝 22 个无效报文体。八项 SD 场景仍为 `not_run`。未调用服务商、设备、定位或支付，未运行系统验收。

## WP-020 Micro binary64 conversion proposal, 2026-12-13

Self-review selected the WP-020 issue's candidate boundary: the C `double` input is the value, not decimal text. The SDK rejects builds outside binary64/double-evaluation requirements and fast-math. Each caller must ensure `FE_TONEAREST` before calling; the function does not inspect or change the active floating-point environment. Shared vectors cover exact positive/negative ties, adjacent representable values, `0.145`, endpoints and invalid samples. The host test and both emulated firmware benches run the same vectors before sensor initialization; the bilingual SDK proposal links REQ-072 and issue #105. Windows GCC lacks the UBSan runtime, so the Ubuntu CI job supplies that evidence. Micro CI [run #59](https://github.com/JayM0826/PAOS/actions/runs/49144172892) passed the UBSan host-vector test and both ESP32-S3 builds/emulations; Rust/spec CI [run #617](https://github.com/JayM0826/PAOS/actions/runs/49144172950) passed on x86_64 and ARM64. These are host/emulator results, not physical-board measurements. No system CTS status or Micro wire/authentication behavior changed. [WP-020 proposal](sdk/README.md) · [review issue #105](https://github.com/JayM0826/PAOS/issues/105)

## 2026-12-13 WP-020 Micro binary64 换算提案

自审后采用 WP-020 issue 中的候选边界：C `double` 入参本身就是数值，不按十进制文本还原。SDK 会拒绝不满足 binary64/双精度计算要求的构建，也拒绝 fast-math。每次调用前，调用方须确保 `FE_TONEAREST`；函数不会检查或更改当前浮点环境。共用向量覆盖正负精确中点、相邻可表示值、`0.145`、范围端点和无效样本。主机测试及两种仿真固件都会在初始化传感器前运行同一组向量；双语 SDK 提案关联 REQ-072 与 issue #105。Windows 上的 GCC 缺少 UBSan 运行库，因此由 Ubuntu CI 提供该项证据。Micro CI [运行 #59](https://github.com/JayM0826/PAOS/actions/runs/49144172892) 已通过 UBSan 主机向量测试，以及 ESP32-S3 的两种构建和仿真；Rust/规范 CI [运行 #617](https://github.com/JayM0826/PAOS/actions/runs/49144172950) 已在 x86_64 和 ARM64 通过。这些是主机/仿真结果，不是实体开发板实测。没有改变任何系统 CTS 状态，也没有改 Micro 线协议或认证行为。[WP-020 提案](sdk/README.md) · [评审 issue #105](https://github.com/JayM0826/PAOS/issues/105)

## WP-020 rounding-boundary follow-up, 2026-12-14

Independent review found that adding or subtracting `0.5` before truncation can misround values immediately inside the midpoint near zero: `nextafter(0.005, 0.0)` could return 1, and `nextafter(-0.005, 0.0)` could return -1, although both scaled values round to zero. The implementation now calls C `round()` after the single binary64 scale operation and adds all four signed neighbors around ±0.005 to the shared vectors. The vector harness also checks `FE_TONEAREST`; production callers retain that documented precondition. The compile diagnostic now states the numeric model it actually checks rather than claiming a complete IEC 60559 conformance proof. The strict local GCC vector build passed. Initial Micro CI [run #62](https://github.com/JayM0826/PAOS/actions/runs/49186640916) exposed that the host link command needed `-lm`; the workflow was corrected. Updated Micro CI [run #64](https://github.com/JayM0826/PAOS/actions/runs/49186937948) passed the UBSan host vectors and ESP-IDF/Zephyr ESP32-S3 builds and emulations. Rust/spec CI [run #725](https://github.com/JayM0826/PAOS/actions/runs/49186937867) passed on x86_64 and ARM64. These are host and emulator results, not physical-board measurements. No CTS status changed. [PR #122](https://github.com/JayM0826/PAOS/pull/122) · [WP-020 issue #105](https://github.com/JayM0826/PAOS/issues/105)

## WP-020 舍入边界复审，2026-12-14

独立复审发现，截断前加减 `0.5` 会把零附近、紧邻中点内侧的值误舍入：`nextafter(0.005, 0.0)` 可能返回 1，`nextafter(-0.005, 0.0)` 可能返回 -1，但这两个缩放结果都应舍入为 0。实现现改为在唯一一次 binary64 缩放后调用 C `round()`，并将 ±0.005 两侧的四个正负邻近值加入共用向量。向量 Harness 也检查 `FE_TONEAREST`；生产调用方仍须满足文档规定的前置条件。编译诊断已改为准确描述实际检查的数值模型，不再声称完整证明 IEC 60559 合规。严格 GCC 主机向量编译通过。首轮 Micro CI [运行 #62](https://github.com/JayM0826/PAOS/actions/runs/49186640916) 暴露主机链接命令缺少 `-lm`，现已修正工作流。更新后的 Micro CI [运行 #64](https://github.com/JayM0826/PAOS/actions/runs/49186937948) 已通过 UBSan 主机向量、ESP-IDF/Zephyr ESP32-S3 构建与仿真；Rust/规范 CI [运行 #725](https://github.com/JayM0826/PAOS/actions/runs/49186937867) 已在 x86_64 和 ARM64 通过。这些是主机与仿真结果，不是实体开发板实测。没有改变 CTS 状态。[PR #122](https://github.com/JayM0826/PAOS/pull/122) · [WP-020 issue #105](https://github.com/JayM0826/PAOS/issues/105)

## WP-012 physical ext4 ENOSPC baseline, 2026-12-13

[PR #118](https://github.com/JayM0826/PAOS/pull/118) adds an opt-in Linux integration probe on a disposable ext4 loop image. In [Linux pilot CI run 49096615129](https://github.com/JayM0826/PAOS/actions/runs/49096615129), the probe started the invocation with 4 MiB available, attempted a 32 MiB transactional audit write, observed `SQLITE_FULL` mapped to `RESOURCE_EXHAUSTED` with zero available bytes, and then verified rollback, unchanged status/audit, queued and unbound work, prior receipt replay, and one successful retry after releasing the filler file. This is evidence for the current SQLite rollback path only: no storage reserve, degraded mode, or power-loss policy was implemented. CTS-049 remains `not_run`.

## WP-002 three-method self-review, 2026-12-13

Self-reviews for capability.invoke, grant.issue, and grant.revoke are recorded in [PR #112](https://github.com/JayM0826/PAOS/pull/112), [PR #113](https://github.com/JayM0826/PAOS/pull/113), and [PR #114](https://github.com/JayM0826/PAOS/pull/114). They compare candidate authority, failure, retry, state, audit, and disclosure behavior with the English architecture. Self-review found that the candidate error tables do not yet define retryable for every condition; this remains a blocker before freezing the shared contract. The proposals and unresolved policy decisions are tracked in [issue #2](https://github.com/JayM0826/PAOS/issues/2). The daemon still permits only the approved mock invocation; grant issuance and revocation remain disabled. No runtime semantics changed. Previous documentation heads passed spec/pilot-oracle and Linux pilot CI on x86_64 and aarch64; see the review PRs for run links. Full-system CTS remain not_run (89 cases).

## WP-011 opt-in Linux two-account implementation, 2026-12-13

Implemented the default-off service/client account profile accepted in [ADR-024](spec/adr/ADR-024-separate-linux-accounts.md) and merged through [PR #115](https://github.com/JayM0826/PAOS/pull/115). The daemon checks the configured kernel peer UID before reading the handshake; the client pins the server UID; and the socket path requires a service-owned `02710` directory and verified `0620` socket. The same-account invocation remains the default. Disposable-account CI checks wrong-GID startup without database changes, incomplete options, preserved symlink/stale paths, wrong server UID/GID pins, database/WAL/SHM ownership and access, third-UID rejection before handshake, replay, revocation, and authorization recheck on an established session. GitHub Actions passed Rust/spec CI on x86_64 and ARM64 ([run 49090918304](https://github.com/JayM0826/PAOS/actions/runs/49090918304)) and QEMU boot/persistent-state checks on both architectures ([run 49090918287](https://github.com/JayM0826/PAOS/actions/runs/49090918287)). The service account and root remain trusted; this does not establish production isolation. This Windows host has no Rust toolchain. All 89 canonical system CTS and all 10 language-evaluation tasks remain `not_run`.

## WP-011 local message freshness and replay, 2026-12-13

ADR-025 now fixes the first Linux mock envelope window at 30 seconds old / 2 seconds future, inclusive, for both requests and responses. The daemon rejects stale/future requests before Core dispatch; the client treats stale/future responses as `UNAVAILABLE` so an unknown invocation can be retried with the same logical binding. Reconnect still relies on Core's durable idempotency and authorization recheck; transport message IDs are only unique within a session and no cross-session ledger was added. GitHub Actions passed Rust format, workspace tests, build, Clippy, migration/rollback, TypeScript and Linux bundle checks on Ubuntu 24.04 x86_64 and ARM64; spec/oracle, layout, bilingual and WP-002 structural checks passed ([CI](https://github.com/JayM0826/PAOS/actions/runs/49051370510)). New Linux regressions verified stale/future requests leave completion and quota unchanged, exact time-window boundaries, response freshness and the pre-dispatch clock-failure gate. The Windows host had no Cargo/WSL, so Rust evidence comes from CI. Pre-Core stale/future rejects are now logged as transport security events by follow-up [PR #111](https://github.com/JayM0826/PAOS/pull/111), not invocation-audit rows; REQ-034 remains partial. All 89 canonical CTS, including CTS-023, remain `not_run`. [ADR-025](spec/adr/ADR-025-local-message-freshness-and-replay.md) · [PR #110](https://github.com/JayM0826/PAOS/pull/110)

## WP-011 本地消息时效与重放，2026-12-13

ADR-025 已为首个 Linux 模拟配置确定消息时间窗口：请求与响应均接受早 30 秒至晚 2 秒的闭区间。后台在调用 Core 前拒绝过旧/超前请求；客户端将过旧/超前响应视为 `UNAVAILABLE`，以便使用相同逻辑绑定恢复未知调用。重连仍依靠 Core 持久幂等和当前授权复核；传输消息 ID 只要求单会话唯一，不增加跨会话账本。GitHub Actions 已在 Ubuntu 24.04 x86_64 与 ARM64 通过 Rust 格式、工作区测试、构建、Clippy、迁移/回滚、TypeScript 和 Linux 安装包检查；规范/oracle、布局、双语及 WP-002 结构校验通过（[CI](https://github.com/JayM0826/PAOS/actions/runs/49051370510)）。新增 Linux 回归验证了过旧/超前请求不改变完成数和配额、时效窗口边界、响应时效及派发前时钟失败门禁。当前 Windows 主机没有 Cargo/WSL，因此 Rust 证据来自 CI。Core 派发前的过旧/超前拒绝现在由后续 [PR #111](https://github.com/JayM0826/PAOS/pull/111) 作为传输安全事件记录，而非调用审计行；REQ-034 仍为部分覆盖。89 项规范 CTS（包括 CTS-023）仍全部为 `not_run`。[ADR-025](spec/adr/ADR-025-local-message-freshness-and-replay.md) · [PR #110](https://github.com/JayM0826/PAOS/pull/110)

## WP-011 transport rejection audit, 2026-12-13

The Linux mock now records authenticated, structurally valid stale/future requests as `transport.request.reject` before replying. The append-only audit entry uses Core-observed time, fixed actor/domain, the validated message ID, and `STALE`/`FUTURE`; it omits invocation fields and request content. Audit failure returns retryable `UNAVAILABLE` without dispatch. Linux regressions cover both classifications, unchanged invocation/quota state, persistence after daemon restart, visibility in the audit page/export, and injected audit-write failure. GitHub Actions passed Rust format, workspace tests, build, Clippy, migration/rollback, TypeScript and Linux bundle checks on Ubuntu 24.04 x86_64 and ARM64 ([CI](https://github.com/JayM0826/PAOS/actions/runs/49069426353)); QEMU boot/persistent-state checks passed on x86_64 and aarch64 ([QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/49069426117)). The audit file remains mutable by its owner and has no automatic retention. REQ-034 is partial, and all 89 canonical CTS remain `not_run`. [ADR-025](spec/adr/ADR-025-local-message-freshness-and-replay.md) · [PR #111](https://github.com/JayM0826/PAOS/pull/111)

## WP-011 传输拒绝审计，2026-12-13

Linux 模拟后台现在会在回复前，将已核验、结构有效但过旧/超前的请求记为 `transport.request.reject`。只追加审计记录使用 Core 读取的时间、固定主体/域、已验证消息 ID 及 `STALE`/`FUTURE` 结果，不包含调用字段或请求正文。审计失败时返回可重试 `UNAVAILABLE`，不派发请求。Linux 回归覆盖两类拒绝、调用/配额不变、后台重启后记录保留、审计分页/导出可见，以及注入审计写入失败。GitHub Actions 已在 Ubuntu 24.04 x86_64 与 ARM64 通过 Rust 格式、工作区测试、构建、Clippy、迁移/回滚、TypeScript 和 Linux 安装包检查（[CI](https://github.com/JayM0826/PAOS/actions/runs/49069426353)）；QEMU 在 x86_64 和 aarch64 的启动/状态持久化检查也已通过（[QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/49069426117)）。数据库属主仍可修改审计文件，且无自动保留策略。REQ-034 仍为部分覆盖，89 项规范 CTS 仍全部为 `not_run`。[ADR-025](spec/adr/ADR-025-local-message-freshness-and-replay.md) · [PR #111](https://github.com/JayM0826/PAOS/pull/111)

## WP-060 hosted runner provenance, 2026-12-12

The QEMU workflow now records the source commit, target/machine architecture, hosted runner OS/image identifiers, kernel, and versions for the host tools used to build and verify the ISO. The verifier checks the record, source and architecture consistency, and exact base-image/snapshot lock before accepting boot evidence. GitHub Actions passed the spec/oracle and Rust/pilot jobs on x86_64 and ARM64 and QEMU build/boot/persistent-state jobs on x86_64 and aarch64 ([Rust/pilot CI](https://github.com/JayM0826/PAOS/actions/runs/49005066580) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/49005066560)). git diff --check passed. This is per-run provenance, not a pin of the hosted runner image; all 89 canonical CTS remain not_run. [PR #107](https://github.com/JayM0826/PAOS/pull/107)

## WP-060 托管 runner 来源记录，2026-12-12

QEMU 工作流现在会记录源码提交、目标/机器架构、托管 runner 的操作系统/镜像标识、内核，以及构建和验证 ISO 所用宿主工具的版本。校验器会检查来源记录、源码与架构一致性，以及基础镜像/软件包快照锁，符合后才接受启动证据。GitHub Actions 的规范/试点校验与 Rust 任务已在 x86_64、ARM64 通过；QEMU 构建、启动和状态持久化任务已在 x86_64、aarch64 通过（[Rust/试点 CI](https://github.com/JayM0826/PAOS/actions/runs/49005066580) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/49005066560)）。git diff --check 通过。这是每次运行的环境来源记录，并未固定托管 runner 镜像；89 项规范 CTS 仍全部为 not_run。[PR #107](https://github.com/JayM0826/PAOS/pull/107)

## WP-060 pinned QEMU builder inputs, 2026-12-12

The QEMU container builder pins the multi-architecture Debian Trixie image by index digest and resolves packages from the fixed Debian snapshot 20261123T000000Z. CI records both lock inputs and the installed package versions. Snapshot downloads use HTTP because TLS certificate validation fails in the pinned builder; APT signature and package-hash verification remain enabled. GitHub Actions passed the Rust/pilot checks and the QEMU build/boot/persistent-state jobs on x86_64 and ARM64 ([Rust/pilot CI](https://github.com/JayM0826/PAOS/actions/runs/49002124694) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/49002125267)). git diff --check passed. The container inputs are pinned; the hosted runner image is still mutable. This is G6 build-input evidence, not a distributable image or full-system validation; all 89 canonical CTS remain not_run. [PR #106](https://github.com/JayM0826/PAOS/pull/106)

## WP-060 固定 QEMU 构建输入，2026-12-12

QEMU 容器构建器按多架构索引摘要固定 Debian Trixie 镜像，并从固定快照 20261123T000000Z 解析软件包。CI 同时记录锁定输入与已安装软件包版本。由于固定构建器中的 TLS 证书校验失败，快照改用 HTTP 下载；APT 签名和软件包哈希校验仍启用。GitHub Actions 的 Rust/试点检查，以及 x86_64、ARM64 的 QEMU 构建、启动和状态持久化任务均通过（[Rust/试点 CI](https://github.com/JayM0826/PAOS/actions/runs/49002124694) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/49002125267)）。git diff --check 通过。容器依赖已固定，托管 runner 镜像仍会变化。这是 G6 构建输入证据，不代表已有可分发镜像或完整系统验证；89 项规范 CTS 仍全部为 not_run。[PR #106](https://github.com/JayM0826/PAOS/pull/106)


## WP-011 local client error classification, 2026-12-12

The local operator client now classifies OS failures as `PERMISSION_DENIED`, `INVALID_ARGUMENT`, `RESOURCE_EXHAUSTED`, or `UNAVAILABLE` instead of treating every connection error as temporary unavailability. Retryability follows the selected class. A Linux-only unit regression covers these mappings. Windows x86_64 GNU / Rust 1.100.1 formatting and `git diff --check` passed; bilingual and layout checks passed. GitHub CI passed workspace tests, build, Clippy and package verification on x86_64 and ARM64; QEMU boot/persistent-state checks passed on both architectures ([Rust/pilot CI](https://github.com/JayM0826/PAOS/actions/runs/48982536222) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48982536297)). This adds partial REQ-007/009 error-semantics evidence only; all system CTS remain `not_run`.

## WP-011 structured local client failures, 2026-12-12

The Linux operator client now gives its local transport failures canonical `code`, `message`, `retryable`, and `correlation_id` fields. This covers an absent socket, an unverified peer, an incomplete handshake, a lost invocation reply, and an invalid protocol response. Retrying an uncertain invocation is explicitly tied to the same invocation ID and idempotency key. Two Linux process regressions cover a missing endpoint and a peer that closes before completing the handshake. On Windows x86_64 GNU / Rust 1.100.1, formatting, `git diff --check`, and bilingual/layout checks passed; Linux-only process tests were not run locally. GitHub CI passed workspace tests, build, Clippy, migration/rollback, TypeScript, and Linux bundle checks on x86_64 and ARM64; QEMU boot and persistent-state checks also passed on both architectures ([Rust/pilot CI](https://github.com/JayM0826/PAOS/actions/runs/48979960894) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48979960936)). This is partial REQ-009 / CTS-009 evidence only; all system CTS remain `not_run`.

## WP-011 Linux daemon startup guards, 2026-12-12

Two Linux process regressions cover the first daemon's fail-closed startup boundary: an existing non-socket file at the socket path remains byte-for-byte untouched, while a database with group/world permissions or a parent directory with exposed permissions is rejected before any socket is created. Windows formatting, `paos-local` unit tests, Clippy and `git diff --check` passed; the Linux-only process tests are not runnable on this Windows host. GitHub CI ran both new tests on Ubuntu x86_64 and ARM64; Rust, QEMU, spec and pilot-oracle checks passed. This hardens the local boundary in support of ADR-023 and is partial REQ-071 evidence only. It did not change the same-UID trust boundary or complete WP-011; the optional two-account mock profile was added later under [ADR-024](spec/adr/ADR-024-separate-linux-accounts.md) and [PR #115](https://github.com/JayM0826/PAOS/pull/115). All 89 canonical system CTS remain `not_run`. [PR #95](https://github.com/JayM0826/PAOS/pull/95) · [ADR-023](spec/adr/ADR-023-first-local-daemon.md)

## WP-001 fresh CLI lifecycle smoke, 2026-12-12

On main `84051dd`, I exercised the built CLI against a newly created local database on Windows x86_64 GNU with rustc 1.100.1. Discovery returned the mock temperature capability. An explicit grant allowed one invocation returning `simulated: true` and 25.3 °C; the same request replayed the stored receipt, and status remained at one completed invocation and one consumed call. Audit pages returned contiguous sequences 1–2 and 3–4. After revocation, another invocation returned `REVOKED` with exit code 1. This is a native Windows CLI smoke, not the Linux daemon suite or a completed CTS. All 89 canonical system CTS remain `not_run`.

## WP-001 workspace revalidation, 2026-12-12

At main commit `8828a4c`, native Windows GNU with rustc/cargo 1.100.1 passed `cargo fmt --all -- --check`, `cargo test --workspace --locked` (49 passed, 2 QEMU-only cases ignored), `cargo build --workspace --locked`, and workspace Clippy with warnings denied. The spec validator, independent Python/SQLite pilot oracle, layout verifier, and bilingual structure verifier also passed; they explicitly leave all 89 system CTS cases `not_run`. The same commit passed GitHub CI on x86_64 and ARM64, including the Rust test/build/Clippy jobs and Linux pilot bundle verification. This records a healthy starter-kit baseline, not completion of G0/G1 or the full system. [GitHub CI run](https://github.com/JayM0826/PAOS/actions/runs/48960103364)

## WP-011 idle-session shutdown, 2026-12-12

SIGINT/SIGTERM now closes accepted session sockets after stopping the listener, waking idle workers instead of making them race the same five-second timeout as the shutdown drain budget. A Linux process regression holds an authenticated session idle, sends SIGTERM, requires clean exit in under two seconds, and checks that the socket is removed. Formatting and all 11 `paos-local` unit tests passed on Windows; the Linux-only process suite is excluded there. GitHub CI passed the Linux daemon suite on x86_64 and ARM64, and the x86_64 log confirms `shutdown_closes_idle_sessions_before_the_read_timeout` passed. The spec/oracle and QEMU CI checks also passed. This does not change the same-UID trust boundary or grant rules and is lifecycle evidence only; WP-011 and all 89 system CTS remain incomplete. [PR #88](https://github.com/JayM0826/PAOS/pull/88) · [Linux Rust CI](https://github.com/JayM0826/PAOS/actions/runs/48957455191) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48957455171)

## WP-012 grant-administration denial audit, 2026-12-12

Core now commits audit outcomes for valid-ID grant issue/revoke denials, including duplicate issue (`CONFLICT`), revoking an absent grant (`NOT_FOUND`), and an inactive operator (`PERMISSION_DENIED`). A regression checks the exact events and confirms grant state is unchanged. On Windows, `cargo test -p paos-core --locked` passed 4 unit and 23 integration tests, with two QEMU-only cases ignored. `cargo test --workspace --locked` passed all active workspace suites (48 passed, 2 ignored). The Linux-only daemon process suite does not run on Windows; Linux CI remains the cross-platform check. Invalid input and storage failures can still prevent durable audit. This is partial REQ-034 evidence, not a completed system CTS.

## WP-012 complete local audit export, 2026-12-12

The CLI streams the complete demo-domain audit history as a versioned JSON document from one read-only SQLite snapshot. Streaming keeps memory use bounded by one event and does not write to the database. On Windows, `cargo test --workspace --locked` passed 48 active tests (2 QEMU-only cases ignored), workspace Clippy passed, and the specification, independent pilot oracle, layout and bilingual checks passed. GitHub CI passed the Rust suite, build, Clippy, pilot bundle and QEMU boot experiments on x86_64 and ARM64. Windows still cannot run the Linux-only daemon process integration tests. The export contains only pilot event fields; full REQ-034 access/retention controls and tamper-evident digests remain unimplemented. [PR #82](https://github.com/JayM0826/PAOS/pull/82) · [Rust/pilot CI](https://github.com/JayM0826/PAOS/actions/runs/48949987878) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48949988024)

## WP-012 audit export from validated snapshots, 2026-12-12

`audit-export` now reads either the active pilot database or a pilot snapshot after checking its version and SQLite integrity, and includes the source in its versioned JSON. The CLI regression compares the snapshot's three earlier events with the active database after revocation, which has four events. A damaged snapshot is rejected before any export bytes are written. On Windows, formatting, `cargo test --workspace --locked` (49 active tests passed, 2 QEMU-only tests ignored), build and workspace Clippy passed. Specification, independent pilot oracle, layout and bilingual static checks passed. Linux-only daemon process integration tests were not run on Windows. GitHub spec/oracle, Rust and QEMU boot checks passed on x86_64 and ARM64 ([spec/Rust CI](https://github.com/JayM0826/PAOS/actions/runs/48953208745), [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48953208756)); [PR #84](https://github.com/JayM0826/PAOS/pull/84) is merged. The 89 system CTS remain `not_run`. The export remains a local pilot format, not full REQ-034 access/retention controls or tamper evidence.

## WP-002 method review checklist, 2026-12-12

Expanded the bilingual review worksheet with five explicit decisions before freezing the shared method contract: canonical grant mapping, trusted consent evidence, the same-UID identity/storage assumption, time and retry rules, and per-method error mapping. This is review preparation only; the approved mock capability remains unchanged and grant administration stays disabled over the daemon. WP-002 verification tools pass structural checks; they do not test live identity, consent or authorization. Maintainer review remains open. [Review issue #2](https://github.com/JayM0826/PAOS/issues/2) · [Transport proposal](docs/WP-002-LOCAL-TRANSPORT-PROPOSAL.md)

## WP-030 foreground plan watcher, 2026-12-12

The operator-started `watch-due` command now checks saved plans on a bounded interval, dispatches due batches, and retries blocked plans on later passes. The Linux bundle verifier confirmed due-time enforcement, denial without a grant, a later retry after the operator supplied the grant, and safe continuation after restarting the watcher. The exact verifier passed on x86_64 and ARM64 in CI. This remains a foreground local pilot, not an installed operating-system service; the mock temperature capability is still its only operation. The 89 system CTS remain `not_run`. [PR #77](https://github.com/JayM0826/PAOS/pull/77) · [CI](https://github.com/JayM0826/PAOS/actions/runs/48930418679) · [QEMU](https://github.com/JayM0826/PAOS/actions/runs/48930418676)

## WP-042 task and run continuity before recovery

The local snapshot comparison now checks task ownership and the lifecycle of each previously recorded run. A regression using exported pilot snapshots detected a changed owner, a missing queued run, and a canceled run returned to the queue while the previously verified audit, grant, receipt and replay checks remained independent. A queued run completing between the two exports passed. This extends the read-only preflight for REQ-027 and REQ-019. [Commands and scope](docs/WP-042-LOCAL-SNAPSHOT.md)

## WP-061 interruption during inactive-slot staging

The x86_64 BIOS lab cuts power after the guest flushes the first MiB of the B initramfs to a temporary path. The verifier compares the on-disk prefix with the source, checks that no trial was armed, compares the PAOS data disk before and after the cut, and checks A's invocation, quota, revocation and audit after reboot. The existing failed and healthy trials load complete B bytes from the writable slot disk. This exercises one interruption point for CTS-035. [Change and CI evidence](https://github.com/JayM0826/PAOS/pull/56) · [Signed admission and forbidden-version review](https://github.com/JayM0826/PAOS/pull/57)

## WP-030 TypeScript client and two-way replacement

The Node.js client uses the existing native CLI in the same-account pilot. The download-bundle check exercises both Python → TypeScript → native and TypeScript → Python → native on separate databases. Each path checks a missing grant, bilingual receipt replay, exactly one quota charge and completion, complete audit history, and denial after persistent revocation. Clients are removed and the daemon restarted at each handoff. [Change and CI evidence](https://github.com/JayM0826/PAOS/pull/55). Independent Harness identities, managed runtime installation and isolation remain open. REQ-067 remains partially exercised.

## WP-030 offline Python client

The extracted Linux pilot bundle ran the Python client on x86_64 and ARM64. The test rejected an unsupported prompt locally and a missing grant in Core, then obtained the same simulated temperature receipt from English and Chinese prompts. It removed its deployed adapter, restarted the daemon and recovered the receipt with the native client. The total remained one completion and one quota charge. Revocation rejected the next call, and the audit retained all eight events. This exercises part of REQ-067 with the existing same-account operator boundary. [Linux bundle tests](https://github.com/JayM0826/PAOS/actions/runs/48720973585)

## WP-012 process interruption before SQLite commit

The Core regression forces SQLite to write uncommitted WAL frames and stops a child process in the SQLite commit callback. Reopening preserved the prior receipt, quota and audit events, and the interrupted run remained queued. Retrying committed it once, while subsequent replay used that receipt without charging quota again. The targeted test passed on Windows. This covers a local process interruption path of CTS-049. Guest-wide pre-commit power loss and interruptions under near-full storage remain separate tests.

## WP-061 healthy trial confirmation, 2026-12-11

After the failure and fallback sequence, a second B trial checked the original completed invocation, one quota charge, revocation and orderly daemon shutdown before writing its confirmation to the control disk. The next guest booted B with an empty one-time request. The control disk had the same SHA-256 before and after the default B boot, and the audit preserved every earlier event. The fixture uses distinct boot payloads built from the same pilot version. [Confirmation and reboot evidence](https://github.com/JayM0826/PAOS/actions/runs/48479432181)

## WP-061 one-time boot fallback, 2026-12-10

In x86_64 BIOS QEMU, GRUB booted A, consumed a one-time request for B and returned to A after B failed before mounting the pilot data. The state disk SHA-256 was unchanged across the failed boot. The last A boot retained the completed invocation, one quota charge and the original audit records. The already revoked grant returned `REVOKED` again. This covers boot fallback and preserved revocation in part of CTS-035. Signature verification, forbidden-version rejection, successful-slot promotion, interrupted update writes and data migration remain open. [Fallback logs and disk checksums](https://github.com/JayM0826/PAOS/actions/runs/48477514765)

## WP-060 QEMU boot lab, 2026-12-10

An ARM64 runner built two byte-identical 40,763,392-byte ARM64 ISOs. GRUB and Linux reported UEFI in both clean boots, and Linux reported `aarch64` in all four ARM64 boots. The UEFI reboot and direct-boot virtual power cut each recovered the original receipt, preserved one quota charge and denied a later request after revocation. The x86_64 BIOS, UEFI and power-cut checks passed in the same workflow. This extends partial CTS-038 and CTS-049 evidence to ARM64 QEMU. [Both architectures' logs and checksums](https://github.com/JayM0826/PAOS/actions/runs/48475718947)

One 22,243,328-byte x86_64 ISO booted twice with BIOS and twice with OVMF UEFI. The boot catalog lists both boot entries. GRUB reported the expected platform before Linux, and Linux independently confirmed firmware type. Each firmware path recovered its first receipt and retained one quota charge. The verifier also checked revocation, the audit sequence and the separate power-cut pair. The two builds had byte-identical EFI boot images, initramfs archives and full ISOs. This extends partial CTS-038 evidence. [BIOS and UEFI boot evidence](https://github.com/JayM0826/PAOS/actions/runs/48474117785)

Two locked builds in fresh Cargo output directories yielded identical PAOS executables. Two independent assembly directories then produced byte-identical initramfs and BIOS ISO files. The first ISO passed two BIOS boots and the recovery checks. The same run also passed the direct-boot virtual power-cut pair. The comparison fixed the source timestamp and used one resolved package set. [Rebuild checksums and serial logs](https://github.com/JayM0826/PAOS/actions/runs/48472539733)

The BIOS firmware booted the same 22,640,640-byte ISO twice from a virtual optical drive. The El Torito catalog reported a bootable BIOS entry, and both serial transcripts showed GRUB before the Linux boot ID. The first boot wrote the receipt to a separate ext4 disk and the second recovered it with one quota charge. The direct-boot virtual power-cut case passed in the same workflow. This adds bootable-media evidence to CTS-038. [BIOS ISO evidence](https://github.com/JayM0826/PAOS/actions/runs/48471242812)

On a fresh virtual disk, the guest returned the receipt and signaled that the daemon was still running with a nonempty SQLite WAL. The host sent SIGKILL to QEMU and checked exit status 137 before booting with the same disk. The verifier confirmed four distinct boot IDs across the clean and interrupted cases, identical receipt contents after replay, one quota charge, revocation and all six audit events. This is post-commit virtual interruption evidence for REQ-045 and part of CTS-049. Interruption before commit, near-full storage under interruption and physical power-loss testing are still open. [Virtual power-cut evidence](https://github.com/JayM0826/PAOS/actions/runs/48440037976)

QEMU 10.0.13 started two x86_64 guests with distinct Linux boot IDs using the Debian 6.12.121 cloud kernel and a BusyBox initramfs. The first boot wrote the simulated receipt to ext4 and shut down cleanly. The second boot used the same disk, recovered the identical receipt with the replay flag set, retained one completed invocation and one quota charge, and rejected the next call after revocation. The host verifier checked all six audit events. The workflow archived both serial logs and hashes for the kernel, initramfs and state disk. This is partial CTS-038 evidence for REQ-038 and REQ-039. G6 still requires a distributable image, update and rollback, abrupt power-loss recovery, ARM and security review. [Lab instructions](distribution/README.md) · [Verified run and artifact](https://github.com/JayM0826/PAOS/actions/runs/48438733830)

## Developer preview baseline, 2026-12-08

| Work | Observed result |
| --- | --- |
| WP-000 specification and localization | Four Python checks exited 0 on Windows with Python 3.11.7. The spec contains 35 chapters, 78 requirements and 89 planned system CTS. The independent executable oracle covered 21 policy vectors, SQLite constraints and 23 embedded SQL queries. |
| WP-001 Rust baseline | On `x86_64-pc-windows-gnu`, Rust/Cargo 1.100.1 and GCC 14.2.0 passed formatting, locked test and build, and Clippy with warnings denied. The checked-in toolchain and lockfile are used by Linux CI. |
| WP-001 dependency review | `rusqlite 0.41.1` and bundled `libsqlite3-sys 0.39.1` address the SQLite advisory found in the original resolution. OSV returned zero advisory matches for the 29 locked registry package versions on this date. [RustSec advisory](https://rustsec.org/advisories/RUSTSEC-2026-0459.html) |
| WP-010 PILOT-001 | 12 Rust tests passed, including 8 Core cases and a separate-process CLI case. A forced SQLite receipt-write failure rolled back the invocation, quota and audit writes. The same request succeeded after reopening the database and clearing the failure. |
| WP-010 CLI smoke | First and replay invocations each returned 25.3°C and the same run ID. Replay reported `replayed: true`. Quota exhaustion, a changed grant binding and replay after revocation exited 1 with `RESOURCE_EXHAUSTED`, `CONFLICT` and `REVOKED`. Final counters stayed at one call and one completed invocation. |
| WP-010 concurrent startup | The Windows GNU regression reproduced SQLITE_BUSY at the initial WAL mode change. With a bounded retry, both connections opened fresh SQLite files and shared the same persisted authorization and quota. |
| WP-012 local audit read | The Windows GNU CLI test reopened the database across commands and paged through grant, invocation, replay, revocation and denied events. Invalid bounds returned INVALID_ARGUMENT. |
| WP-011 first Linux daemon | The Linux integration tests exercised the actual client and private socket, kernel UID validation, invocation denial and authorized replay through the daemon. Local Windows ran 33 Core/codec/CLI tests. [Ubuntu run](https://github.com/JayM0826/PAOS/actions/runs/48203295589) · [Demo](docs/WP-011-LINUX-MOCK.md) |
| WP-012 local capability discovery | Windows GNU tests verified read-only discovery before grant issuance. Disabled records, inactive membership and mismatched provider or version are hidden. An invocation without a grant was denied. |
| WP-012 local revoke/replay and status | Windows GNU tests verified both controlled commit orders and a contended schedule, including persistent revocation and unchanged quota. Status is read-only and returns one snapshot during concurrent commits. |
| WP-012 recover a lost local reply | On Windows GNU, a read-only stdout handle reproduced a panic after SQLite had committed. The regression closes the stdout pipe reader before launch. The fixed subprocess returns `UNAVAILABLE`; reopening and retrying the same authorized invocation returns its receipt and leaves one quota charge and one completion. |
| WP-012 recover a lost revocation reply | The CLI test closes the stdout reader for the first revocation. A different process observes `REVOKED` before the original operator retries. The retry reports the revoked state and leaves one `grant.revoke` audit event. |
| WP-012 SQLite capacity failure | A page cap on a temporary file database produced `SQLITE_FULL` during invocation completion. Reopening preserved the earlier receipt and audit, with the interrupted run still queued and its key unbound. After removing the test fault, retry completed once. This exercises one local failure path of CTS-049. Host disk exhaustion and power loss remain untested. |
| WP-002 local methods | [Review draft](docs/WP-002-LOCAL-METHOD-REVIEW.md) for issuance, revocation and invocation. Seven proposed payload examples and 21 negative shapes passed schema validation. Both fictional invocation exchanges passed; eleven mismatched exchanges were rejected. The [Linux transport proposal](docs/WP-002-LOCAL-TRANSPORT-PROPOSAL.md) and authorization semantics were approved for the first mock transport only. The other method policies still await review. [Review issue](https://github.com/JayM0826/PAOS/issues/2) |

GitHub Actions on Ubuntu 24.04 passed both jobs for commit `795582e`, including all four Python checks and all four Cargo checks. [Verified Linux run](https://github.com/JayM0826/PAOS/actions/runs/48077457128) All 89 full-system CTS and all 10 language evaluations remain `not_run` in the canonical files. G0 and G1 remain in progress. The remaining roadmap includes independently isolated service/operator identities, component lifecycle and recovery, cross-kernel validation and a bootable image. [Actions](https://github.com/JayM0826/PAOS/actions) · [Roadmap](ROADMAP.md) · [Validation commands](VALIDATION.txt)

---

# PAOS 研发证据与后续工作

## 2026-12-13 WP-012 ext4 真实空间耗尽基线

[PR #118](https://github.com/JayM0826/PAOS/pull/118) 增加了显式启用的 Linux 集成验证，使用一次性 ext4 loop 镜像。在 [Linux pilot CI run 49096615129](https://github.com/JayM0826/PAOS/actions/runs/49096615129) 中，调用开始时文件系统剩余 4 MiB；审计事务尝试写入 32 MiB 数据，子进程观察到 `SQLITE_FULL` 映射为 `RESOURCE_EXHAUSTED`，当时可用空间为 0。随后验证了事务回滚、状态与审计不变、任务仍排队且未绑定、旧回执可重放，并在删除填充文件后成功重试一次。这只证明当前 SQLite 回滚路径；尚未实现存储预留、降级模式或断电恢复策略。CTS-049 仍为 `not_run`。

## 2026-12-13 WP-002 三个方法自评审

capability.invoke、grant.issue、grant.revoke 的自评审记录在 [PR #112](https://github.com/JayM0826/PAOS/pull/112)、[PR #113](https://github.com/JayM0826/PAOS/pull/113) 和 [PR #114](https://github.com/JayM0826/PAOS/pull/114)，对照英文架构梳理候选授权、失败、重试、状态、审计及信息披露规则。自审发现，候选错误表还没有为每种情况明确 retryable；冻结共享契约前必须解决这一问题。提案及待裁定的策略问题见 [issue #2](https://github.com/JayM0826/PAOS/issues/2)。后台仍只开放已批准的模拟调用，授权签发与撤销仍未开放。运行时语义没有变化。此前文档提交已通过 x86_64、aarch64 的规范/试点及 Linux 原型 CI；运行记录见相关评审 PR。完整系统 CTS 仍为 not_run（89 项）。

## 2026-12-13 WP-011 Linux 显式双账户实现

可选的后台/客户端分账户配置已按 [ADR-024](spec/adr/ADR-024-separate-linux-accounts.md) 实现并通过 [PR #115](https://github.com/JayM0826/PAOS/pull/115) 合入。后台在握手前核验内核对端 UID；客户端固定核验后台 UID；套接字目录/权限分别为后台属主 `02710` 和已核验的 `0620`。原单账户调用仍为默认方式。一次性跨账户 CI 覆盖错误 GID、账户参数、符号链接和陈旧套接字、后台 UID/GID 固定值、数据库/WAL/SHM 访问、第三 UID 拒绝、持久重放与撤权，也验证已建立会话撤权后重新检查授权。GitHub Actions 已在 x86_64 和 ARM64 通过 Rust/规范检查（[run 49090918304](https://github.com/JayM0826/PAOS/actions/runs/49090918304)），并通过两架构 QEMU 启动/状态持久化检查（[run 49090918287](https://github.com/JayM0826/PAOS/actions/runs/49090918287)）。后台账户与 root 仍在信任边界内；这不构成生产级隔离。本机 Windows 没有 Rust 工具链。89 项规范系统 CTS 和 10 项语言评估仍全部为 `not_run`。

## 2026-12-12 WP-011 本地客户端结构化传输错误

Linux 操作者客户端现在会用规范字段 `code`、`message`、`retryable` 和 `correlation_id` 报告本地传输失败，覆盖套接字缺失、对端身份未核验、握手未完成、调用回执未收到及协议响应无效。遇到结果未知时，错误会提示使用相同调用 ID 和幂等键重试。新增两项 Linux 子进程回归，覆盖端点缺失和对端在握手完成前关闭连接。Windows x86_64 GNU / Rust 1.100.1 上格式、`git diff --check`、双语及布局检查通过；Linux 专用进程测试未在本机运行。GitHub CI 的工作区测试、构建、Clippy、迁移/回滚、TypeScript 和 Linux 下载包检查在 x86_64、ARM64 均通过；两种架构的 QEMU 启动及持久状态检查也通过（[Rust/pilot CI](https://github.com/JayM0826/PAOS/actions/runs/48979960894) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48979960936)）。这仅为 REQ-009 / CTS-009 的部分证据；所有系统 CTS 仍为 `not_run`。

## 2026-12-12 WP-011 本地客户端错误分类

本地操作者客户端现在会把操作系统故障区分为 `PERMISSION_DENIED`、`INVALID_ARGUMENT`、`RESOURCE_EXHAUSTED` 或 `UNAVAILABLE`，不再把所有连接错误一律说成暂时不可用；是否可重试由错误类别决定。新增 Linux 专用单元回归检查这些映射。Windows x86_64 GNU / Rust 1.100.1 上格式与 `git diff --check` 通过，双语和布局检查通过。GitHub CI 的工作区测试、构建、Clippy 和下载包验证在 x86_64、ARM64 均通过；两种架构的 QEMU 启动及持久状态检查也通过（[Rust/pilot CI](https://github.com/JayM0826/PAOS/actions/runs/48982536222) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48982536297)）。这仅为 REQ-007/009 错误语义提供部分证据；所有系统 CTS 仍为 `not_run`。

## 2026-12-12 WP-001 全新数据库 CLI 生命周期冒烟

在 main `84051dd` 上，使用 rustc 1.100.1、x86_64 Windows GNU 对新建本地数据库运行 CLI。能力发现返回模拟温度能力；显式授权后首次调用返回 `simulated: true` 和 25.3°C。相同请求重放既有回执，状态仍为一次已完成调用、一次配额扣减。审计分页连续返回序号 1–2 和 3–4。撤权后再次调用返回 `REVOKED`，退出码为 1。这是 Windows 原生 CLI 冒烟，不等于 Linux 后台套件或完整 CTS 通过。89 项规范系统 CTS 仍全部为 `not_run`。

## 2026-12-12 WP-001 工作区复核

在 main 提交 `8828a4c` 上，Windows GNU 环境使用 rustc/cargo 1.100.1 执行格式检查、`cargo test --workspace --locked`（49 项通过，2 项 QEMU 专用用例忽略）、workspace 构建和零警告 Clippy，全部通过。规范校验、独立 Python/SQLite pilot oracle、布局检查和双语结构检查也通过；校验结果明确标记全部 89 项系统 CTS 为 `not_run`。同一提交的 GitHub CI 在 x86_64 和 ARM64 上通过 Rust 测试/构建/Clippy，以及 Linux pilot 下载包验证。这说明 Starter Kit 基线健康，不代表 G0/G1 或完整系统已完成。[GitHub CI 运行记录](https://github.com/JayM0826/PAOS/actions/runs/48960103364)

## 2026-12-12 WP-011 空闲会话退出

后台停止监听后，现在会关闭已接纳的会话套接字，唤醒空闲线程，避免它们和退出清理共用同一个五秒超时边界。新增 Linux 进程回归：保持一个已完成握手的会话空闲，发送 SIGTERM，要求两秒内正常退出，并检查套接字已清理。Windows 上格式检查和 `paos-local` 的 11 个单元测试通过；Linux 专用进程套件在 Windows 不运行。GitHub CI 的 x86_64 与 ARM64 Linux 后台套件通过，且可从 x86_64 日志确认 `shutdown_closes_idle_sessions_before_the_read_timeout` 通过。规范/oracle 和 QEMU 检查也通过。信任边界仍是同 UID，授权行为未变；这只是生命周期证据，WP-011 和 89 项完整系统 CTS 都未完成。[PR #88](https://github.com/JayM0826/PAOS/pull/88) · [Linux Rust CI](https://github.com/JayM0826/PAOS/actions/runs/48957455191) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48957455171)

## 2026-12-12 WP-012 授权管理拒绝审计

Core 现在会在同一事务中记录合法 ID 的授权签发/撤销拒绝结果，包括重复签发（`CONFLICT`）、撤销不存在的授权（`NOT_FOUND`）及操作者失效（`PERMISSION_DENIED`）。回归用例核对了审计内容，并确认授权状态没有改变。Windows 上 `cargo test -p paos-core --locked` 通过 4 个单元测试和 23 个集成测试，两个 QEMU 专用用例按条件忽略。`cargo test --workspace --locked` 的全部适用套件通过（48 通过、2 忽略）。Linux 专用后台进程集成测试不会在 Windows 上运行，Linux CI 负责对应平台验证。非法输入和存储故障仍可能无法持久写入审计。这是 REQ-034 的部分证据，不代表系统 CTS 完成。

## 2026-12-12 WP-012 本地完整审计导出

CLI 现在可从同一个只读 SQLite 快照中逐条流式导出固定演示域的完整审计记录，格式为带版本号的 JSON。Windows 上 `cargo test --workspace --locked` 活动测试 48 项通过（2 项 QEMU 用例按条件忽略），workspace Clippy 和规范、独立 pilot oracle、布局、双语检查均通过。GitHub CI 的 Rust 测试、构建、Clippy、下载包及 QEMU 启动实验在 x86_64 和 ARM64 均通过。Windows 仍无法运行 Linux 专用后台进程集成测试。导出仅含原型事件字段；完整 REQ-034 访问/保留控制和防篡改摘要尚未实现。[PR #82](https://github.com/JayM0826/PAOS/pull/82) · [Rust/pilot CI](https://github.com/JayM0826/PAOS/actions/runs/48949987878) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48949988024)

## 2026-12-12 WP-012 从已验证快照导出审计

`audit-export` 现在既能读取活动 pilot 数据库，也能读取经版本和 SQLite 完整性检查的 pilot 快照，并在带版本的 JSON 中标明来源。CLI 回归用例对比了快照中撤权前的 3 条记录与撤权后活动库中的 4 条记录；人为损坏的快照会在写出任何导出字节前被拒绝。Windows 上格式检查、`cargo test --workspace --locked`（49 项活动测试通过、2 项 QEMU 专用测试忽略）、构建和 workspace Clippy 均通过；规范、独立 pilot oracle、布局及双语静态检查也通过。Windows 未运行 Linux 专用后台进程集成测试。GitHub x86_64 和 ARM64 的规范/oracle、Rust、QEMU 启动检查均通过（[规范/Rust CI](https://github.com/JayM0826/PAOS/actions/runs/48953208745)、[QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48953208756)）；[PR #84](https://github.com/JayM0826/PAOS/pull/84) 已合并。89 项系统 CTS 仍为 `not_run`。此导出仍是本地原型格式，不是完整 REQ-034 访问/保留控制或防篡改证据。

## 2026-12-12 WP-002 方法评审清单

在双语评审工作表中明确了冻结共享方法契约前的五项决定：规范授权记录映射、可信同意证据、同 UID 身份/存储假设、时间与重试规则，以及逐方法错误码映射。这仅用于准备评审；已批准的模拟能力保持不变，后台仍不开放授权管理。WP-002 校验器只检查结构，不验证运行时身份、同意或授权。维护者评审仍待进行。[评审 Issue #2](https://github.com/JayM0826/PAOS/issues/2) · [传输提案](docs/WP-002-LOCAL-TRANSPORT-PROPOSAL.md)

## 2026-12-12 WP-030 前台计划调度

本机操作者启动的 `watch-due` 现在按有界间隔检查已保存计划、派发到期批次，并在后续轮询重试受阻计划。Linux 下载包验证覆盖到期时间、缺少授权时拒绝、操作者补齐授权后的重试，以及后台进程重启后的安全续跑。x86_64 与 ARM64 的 CI 均通过同一验证器。这仍是本地前台试点，不是已安装的操作系统服务；唯一可调用能力仍是模拟温度传感器。89 项系统 CTS 仍为 `not_run`。[PR #77](https://github.com/JayM0826/PAOS/pull/77) · [CI](https://github.com/JayM0826/PAOS/actions/runs/48930418679) · [QEMU](https://github.com/JayM0826/PAOS/actions/runs/48930418676)

## WP-042 恢复前核对任务和运行的连续性

本地快照比较现在检查任务归属和已有运行的生命周期。使用试点导出的快照回归测试，发现了任务归属改变、排队运行丢失、已取消运行退回排队三种差异。原有审计、授权、回执和重放绑定各项仍独立通过核验；在两次导出之间正常完成的排队运行也通过比较。当前覆盖 REQ-027 和 REQ-019 的本地只读预检环节。[命令与适用范围](docs/WP-042-LOCAL-SNAPSHOT.md)

## WP-061 候选槽写入中断

x86_64 BIOS 虚拟机把 B 槽 initramfs 的开头 1 MiB 写入临时路径并刷盘后，由宿主切断虚拟电源。校验程序比较落盘数据和候选镜像开头，核对试启动未设置、断电前后 PAOS 数据盘一致，以及 A 重启后的原调用、配额、撤权和审计。原有失败和健康试启动实验持续验证从可写槽磁盘加载完整 B。该实验覆盖 CTS-035 的一个中断点。[变更和 CI 证据](https://github.com/JayM0826/PAOS/pull/56) · [签名准入和禁用版本评审](https://github.com/JayM0826/PAOS/pull/57)

## WP-030 TypeScript 客户端与双向切换

Node.js 客户端沿用当前同账户原型的原生命令。下载包在两个独立数据库上分别测试 Python → TypeScript → 原生和 TypeScript → Python → 原生。两个顺序都检查缺失授权、中英文重放同一回执、仅一次配额扣减和完成、完整审计，以及持久化撤权后拒绝调用。每次交接都移除当前客户端并重启后台。[变更和 CI 证据](https://github.com/JayM0826/PAOS/pull/55)。独立 Harness 身份、受控运行时安装及隔离仍待实现。本次覆盖 REQ-067 的一部分。

## WP-030 离线 Python 客户端

解压后的 Linux 试点下载包在 x86_64 与 ARM64 上运行了 Python 客户端。实验在客户端拒绝未知问句，由 Core 拒绝缺失授权的请求，随后用中英文问句取回同一份模拟温度回执。移除本次部署的适配器并重启后台后，原生客户端仍能取回回执。成功调用和配额扣减均为一次。撤权后的请求被拒绝，审计保留八条事件。本次在现有同账户操作者范围内验证 REQ-067 的一部分。[Linux 下载包测试](https://github.com/JayM0826/PAOS/actions/runs/48720973585)

## WP-012 SQLite 提交前进程中断

核心回归测试先让 SQLite 写入未提交的 WAL 数据，再在提交回调中强制结束子进程。重开数据库后，原回执、配额及审计事件完整，受影响任务仍在队列。重试只提交一次，后续重放复用回执且不重复扣额。该用例已在 Windows 通过，覆盖 CTS-049 的本地进程中断路径。提交前整机断电和接近满盘时中断仍需单独测试。

## 2026-12-11 WP-061 健康候选槽确认

故障回退之后，第二次试启动 B 核对了原调用、一次配额扣减、撤权和后台正常退出，再把确认写入控制盘。下一次启动时，一次性请求为空，虚拟机依然默认进入 B。默认启动前后的控制盘 SHA-256 一致，审计保留了之前的所有事件。两个启动槽使用同一版本原型构建的不同启动文件。[确认与重启实测](https://github.com/JayM0826/PAOS/actions/runs/48479432181)

## 2026-12-10 WP-061 一次性试启动与回滚

在 x86_64 BIOS QEMU 中，GRUB 先启动 A，随后清除 B 的一次性启动请求并尝试启动 B。B 在挂载数据前失败，下一次启动自动回到 A。失败前后数据盘的 SHA-256 一致。最后一次启动仍保留成功调用、一次配额扣减及原有审计记录，已撤销的授权再次返回 `REVOKED`。本实验覆盖 CTS-035 中的部分启动回滚及撤权保留路径。更新签名校验、拒绝不允许的版本、候选槽转正、更新写入途中断电和数据迁移仍待验证。[回滚日志及磁盘校验和](https://github.com/JayM0826/PAOS/actions/runs/48477514765)

## 2026-12-10 WP-060 QEMU 启动实验

ARM64 构建机两次生成逐字节一致的 ARM64 ISO，每份 40,763,392 字节。两次正常启动中，GRUB 和 Linux 均报告 UEFI。四次 ARM64 启动的 Linux 均报告 `aarch64`。UEFI 重启和直接启动的虚拟断电实验都恢复了原回执，配额保持扣减一次，撤权后再次调用被拒绝。同一工作流的 x86_64 BIOS、UEFI 和虚拟断电检查也通过。这为 ARM64 QEMU 补充了 CTS-038 和 CTS-049 的部分证据。[双架构日志和校验和](https://github.com/JayM0826/PAOS/actions/runs/48475718947)

同一个 22,243,328 字节的 x86_64 ISO 分别以 BIOS 和 OVMF UEFI 启动两次，引导目录列出两个可启动项。GRUB 在 Linux 启动前报告固件类型，Linux 随后独立核实。两种固件各自恢复首次回执，并维持一次配额扣减。校验程序同时核对撤权、审计顺序及单独的虚拟断电对照。两次构建的 EFI 引导镜像、initramfs 和完整 ISO 均逐字节一致，为 CTS-038 补充证据。[BIOS 与 UEFI 实测](https://github.com/JayM0826/PAOS/actions/runs/48474117785)

两次从空 Cargo 输出目录编译，所得 PAOS 程序一致。再用两个独立工作目录组装镜像，所得 initramfs 和 BIOS ISO 均逐字节相同。第一份 ISO 两次经 BIOS 启动并通过恢复校验，同一工作流也通过直接启动的虚拟断电对照。比较使用固定源码时间戳和同一组已解析的软件包。[两次构建校验和及串口日志](https://github.com/JayM0826/PAOS/actions/runs/48472539733)

BIOS 从虚拟光驱两次引导同一个 22,640,640 字节的 ISO。El Torito 引导目录列出可启动的 BIOS 项，两次串口日志均先记录 GRUB，再记录 Linux 启动 ID。首次运行将回执写入独立的 ext4 磁盘，第二次从该盘恢复原回执，配额只扣一次。同一工作流的直接启动虚拟断电对照也通过，为 CTS-038 补充了可引导介质的证据。[BIOS ISO 实测](https://github.com/JayM0826/PAOS/actions/runs/48471242812)

在一块新建的虚拟磁盘上，虚拟机先返回回执，再在后台进程仍运行且 SQLite WAL 非空时发出就绪信号。宿主向 QEMU 发送 SIGKILL，核对退出状态 137 后用同一块磁盘启动新虚拟机。校验程序核对了正常关机和异常中断两组共四个不同的启动 ID，并确认重放回执内容一致、配额只扣一次、撤权成功及六条审计事件完整。该结果为 REQ-045 和 CTS-049 提供提交后虚拟中断的部分证据。提交前中断、接近满盘时中断及物理断电仍待测试。[虚拟断电实测](https://github.com/JayM0826/PAOS/actions/runs/48440037976)

QEMU 10.0.13 使用 Debian 6.12.121 云内核和 BusyBox initramfs 两次启动 x86_64 虚拟机，取得不同的 Linux 启动 ID。第一次启动把模拟回执写入 ext4 后正常关机。第二次复用同一磁盘，取回内容一致且标记为重放的回执，成功调用和配额扣减均维持一次，撤权后的请求被拒绝。宿主机检查程序核对了六条审计事件。工作流保存两次串口日志以及内核、initramfs 和状态磁盘的校验和。该实验为 REQ-038 和 REQ-039 提供部分 CTS-038 证据。G6 还须验证可分发镜像、更新与回滚、意外断电恢复和 ARM，并完成安全审查。[实验说明](distribution/README.md) · [实测日志和证据文件](https://github.com/JayM0826/PAOS/actions/runs/48438733830)

## 2026-12-08 开发预览基线

| 工作包 | 实测结果 |
| --- | --- |
| WP-000 规范与双语 | Windows 上用 Python 3.11.7 执行四项检查，退出码均为 0。核对 35 章、78 条需求与 89 项计划系统 CTS。独立检查覆盖 21 条策略向量、SQLite 约束及 23 条内嵌 SQL。 |
| WP-001 Rust 基线 | 在 Windows GNU 上使用 Rust/Cargo 1.100.1、GCC 14.2.0，格式、锁定测试与构建及零警告 Clippy 均通过。Linux CI 使用提交的工具链版本和锁文件。 |
| WP-001 依赖检查 | 最初解析命中 SQLite 公告，升级至 `rusqlite 0.41.1` 和自带 SQLite 的 `libsqlite3-sys 0.39.1`。当日 OSV 对锁定的 29 个注册表版本复查零命中。[RustSec 公告](https://rustsec.org/advisories/RUSTSEC-2026-0459.html) |
| WP-010 原型 | 12 项 Rust 测试通过，包括 8 项 Core 测试和 1 项 CLI 跨进程测试。模拟回执写入失败后，调用、配额及审计记录一并回滚；重开数据库并解除故障后，同一请求可成功重试。 |
| WP-010 CLI 实测 | 首次和重放都返回 25.3°C 及相同 run ID，重放标记为 `true`。耗尽、授权改绑冲突及撤权后重放退出码均为 1，分别返回 `RESOURCE_EXHAUSTED`、`CONFLICT` 和 `REVOKED`。最终配额和成功调用计数均为 1。 |
| WP-010 并发启动 | Windows GNU 测试复现了首次切换 WAL 时的 SQLITE_BUSY。加入限时重试后，两条连接能打开同一新库并读写同一份授权与配额。 |
| WP-012 本地审计读取 | Windows GNU 的 CLI 测试在不同进程中重开库，分页读回签发、调用、重放、撤权及拒绝记录。无效分页值返回 INVALID_ARGUMENT。 |
| WP-011 首个 Linux 后台 | Linux 集成测试运行真实客户端与本地套接字，核验内核 UID、拒绝未授权请求并验证后台重放。Windows 本地 33 项核心、编解码和 CLI 测试通过。[Ubuntu 实测](https://github.com/JayM0826/PAOS/actions/runs/48203295589) · [演示](docs/WP-011-LINUX-MOCK.md) |
| WP-012 本地能力发现 | Windows GNU 测试验证签发授权前可只读发现能力。停用记录、非活跃成员关系以及不匹配的提供者或版本均被过滤。无授权调用被拒绝。 |
| WP-012 撤权与重放、状态快照 | Windows GNU 测试覆盖两种受控提交顺序与一次实际竞争，核对撤权持久化及配额不变。状态查询以只读方式读取并发提交期间的同一快照。 |
| WP-012 取回丢失的本地回执 | Windows GNU 上以只读句柄模拟标准输出故障，复现了 SQLite 提交后 CLI 崩溃。跨平台回归测试在启动前关闭标准输出管道的读取端。修复后子进程返回 `UNAVAILABLE`。重开后用相同授权和请求重试，返回原回执，配额只扣一次，成功调用仍为一次。 |
| WP-012 撤权回执丢失后重试 | 命令行测试在首次撤权前关闭标准输出读取端。原操作者重试前，另一进程已收到 `REVOKED`。重试确认授权已撤销，审计中只有一条 `grant.revoke` 事件。 |
| WP-012 SQLite 容量耗尽 | 临时文件数据库设置页数上限，在写入调用完成记录时触发 `SQLITE_FULL`。重开后保留早先的回执和审计记录，中断的任务仍在队列中，其幂等键未绑定。解除测试故障后重试只完成一次。此用例覆盖 CTS-049 的一条本地失败路径；整盘耗尽和断电仍待测试。 |
| WP-002 本地方法 | 已起草[签发、撤权与调用方法](docs/WP-002-LOCAL-METHOD-REVIEW.md)。7 个候选载荷正例与 21 个反例已通过结构校验。另有两组虚构调用交换通过，11 组不匹配交换按预期拒绝。[Linux 本地传输提案](docs/WP-002-LOCAL-TRANSPORT-PROPOSAL.md)和权限语义已获准用于首个模拟调用切片。其余方法的权限仍待评审。[评审任务](https://github.com/JayM0826/PAOS/issues/2) |

Ubuntu 24.04 上提交 `795582e` 的两项工作均通过，包含四项 Python 和四项 Cargo 检查。[Linux 实测记录](https://github.com/JayM0826/PAOS/actions/runs/48077457128)。89 项完整系统 CTS 和 10 项语言评估均仍为 `not_run`。G0、G1 仍在推进。后续包含服务和操作者身份隔离、组件生命周期及恢复、跨内核验证与可启动镜像。[Actions](https://github.com/JayM0826/PAOS/actions) · [路线图](ROADMAP.md) · [验证命令](VALIDATION.txt)

## 2026-12-18 · Offline withdrawal / 离线撤回

Batch 8 candidate from `75d4a43` · G3/G5 WP-053A/033B · REQ-009/033/034/101/102 · ADR-027 SD-01/06 and ADR-029. Partial offline demonstration only. / 第八批候选，仅离线演示部分行为。

Only the independent harness publisher role may withdraw `dir:offline / listing:editor / 1` once per instance. Forged roles, wrong keys and boolean revisions preserve pages. Submission checks cannot restore rows. Client revocation remains independent. No durable ownership or historical order handling. / 每个实例仅允许测试环境独立提供的发布者角色撤下一次指定条目。伪造角色、错误键和布尔版本不改变分页。声明检查不能恢复条目，客户端独立撤权。未实现持久归属或历史订单处理。

Run `python -B -m tools.service_directory`. Both clients select cloud, then a personal-domain peer after cloud denial. Blocking both yields `NO_MATCH` for patch because local coding scores 90 against 100 required. Standalone suggest case 3 selects local under the same egress restrictions. It has no directory binding. / 两个客户端先选云端，禁云后本地重选个人域设备。禁止全部外发时，本机编码评分 90 未达补丁要求 100，无匹配。独立建议用例 3 在同样限制下选本机，无目录映射。

After withdrawal both old cursors and both pre-send reviews fail. Only the reader remains visible. Invocation checks deny both clients even before withdrawal. Zero sends by construction, no transport. / 撤回后双方旧游标和发送前复核均被拒，仅阅读器仍可见。撤回前双方也无调用权。无传输路径，零发送。

Windows host · `python -B -m unittest discover -s tools/service_directory` passed 18 before (no withdrawal), 22 after. Repeat with `-s tools/placement` for 19 passes. / Windows 主机修改前无撤回接口，目录测试由 18 增至 22 项，调度 19 项均通过。

Passed with `python -B` / 以下离线检查通过 · `spec/validate.py`, `tools/verify_pilot.py`, `tools/verify_layout.py`, `tools/verify_bilingual.py`, `tools/verify_wp033_directory.py`, `tools/verify_wp033_proposal.py`, `tools/verify_wp053_proposal.py`.

Intake, midpoint and delivery within 180 minutes. One writer and demo. Review and main CI reserved for coordinator. Cost unknown. / 启动、中途和交付均在 180 分钟内，单人写入，一次演示，预留协调方评审和主线验证。费用未知。

VISION and §1 review · No authority transfer or changes to boot, removable profiles, quota, retry, recovery or canonical contracts. / 愿景和第 1 章复核未发现权限转移，启动、可移除配置、额度、重试、恢复及规范契约不变。

Independent review and exact main CI pending. Linux/Rust, QEMU and physical hardware not run here. 118 CTS and 10 evaluations remain not_run. / 独立评审与主线精确版本 CI 待办，未运行 Linux、Rust、模拟器或实机。118 项系统验收与 10 项评估仍未运行。

## Batch 8 review correction / 第八批评审修正

G3/G5 WP-053A/033B · REQ-009/033/034/101/102 · ADR-027 SD-01/06, ADR-029

Correction to `e6efe17` · The zero-cost standalone suggestion started local. Run `python -B -m tools.service_directory` for the new `synthetic_directory_suggest` comparison. Both clients move from cloud to this device when egress closes and lose access after withdrawal. Patch still goes cloud → personal domain → NO_MATCH at coding floor 100. / 修正原独立建议因零成本直接选本机而缺少重选的问题。运行上述命令，新增的目录建议对比中双方禁外发后均从云端转到本机，撤回后均被拒。补丁编码门槛仍为 100，依次选择云端、个人域、无匹配。

Only the harness compares editor revision 1 (dev-tools r3) suggest, coding minimum 90. Local upfront cost and ceiling are fixed at 4000 fictional units for both decisions, cloud estimate 3000, cap 9000. No real cost. Only egress narrows. Each call checks visibility, expiry and the full declaration before recomputing shared-clock ratings at the same instant. Revocation, altered declarations and clock rewind fail closed. The patch-only mapping, base pricing, grants and evidence remain unchanged. Zero sends. / 仅测试环境对比编辑器版本 1（dev-tools r3）的建议操作，编码下限 90。两次本机预估费用与上限均为虚构的 4000 单位，云端预估 3000，预算 9000，不产生实际费用。仅收紧外发，每次先检查可见性、有效期与完整声明，再按同一时刻重算评分。拒绝撤权、声明篡改和时间回退。补丁专用映射、基础定价、授权与证据不变，零发送。

Windows rerun of checks 7–11 · All exited 0. Directory 25, placement 19, app identity 25, synthetic QEMU log tests 34. Linux CI pending. / Windows 复跑第 7 至 11 项均返回 0，目录 25、调度 19、应用身份 25、模拟日志 34 项通过，Linux CI 待验。

Checks 7–10 used `python -B -m unittest discover -s` with these paths in order / 第 7 至 10 项按顺序使用以下路径 · `distribution/qemu`, `tools/service_directory`, `tools/placement`, `tools/app_identity`. Check 11 / 第 11 项 · `python -B tools/verify_wp033_directory.py` (1 match, 29 mismatches and 3 ambiguous tables rejected / 1 项匹配，拒绝 29 项不匹配与 3 组歧义表)。

Intake, midpoint and delivery within budget. One demo, cost unknown. Review and main CI reserved. §1 review found no change to boot, hardware profiles, identity, quota, retries, recovery or contracts. No emulator boot, hardware run or gate advancement. / 启动、中途与交付均在预算内，一次演示，费用未知，预留评审与主线验证。第 1 章复核确认启动、硬件配置、身份、额度、重试、恢复和契约未改。未启动模拟器或实机，未推进门槛。
