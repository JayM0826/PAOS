# PAOS v0.7 Alpha · 101–110 · Continuity and recovery / 连续运行与恢复

## Integration / 正式集成

2026-12-22 · [Joint acceptance #302](https://github.com/JayM0826/PAOS/issues/302) · [PR #303](https://github.com/JayM0826/PAOS/pull/303) · [ADR-046](../spec/adr/ADR-046-continuity.md) · [Run the lab / 复验](../distribution/unified/README.md)

The coordinator integrated the isolated work on `a6046933b78730906a620c82e31d09e35c6dc306` following [main CI](https://github.com/JayM0826/PAOS/actions/runs/50977605392). Keep one integration branch for the mutually dependent guest packages and their checks. Eight specialists covered 101–107 and the joint 108/109 check. The coordinator owns dispatch, image inclusion, the runner, review, evidence and merge. Dot reviews independently. Cloud runs bounded portable tests. Linux runs full coverage and private virtual trials. Disable continuous mode and BatchRelay. The historical preparation below grants no authority.

主进程在主线 CI 通过后将隔离预研接入 `a6046933b78730906a620c82e31d09e35c6dc306`。相互依赖的来宾组件和验证器在同一分支集成。八名专项分别承担 101–107 和 108/109 联验，主进程负责调度、镜像清单、启动器、审核、证据和合并。Dot 独立复核，云端执行限时短测，Linux 补齐覆盖并执行私有虚拟试验。关闭持续模式和 BatchRelay。下方预研历史不授予权限。

| Batch / 批次 | Demonstration and boundary / 演示与边界 |
|---|---|
| [101](https://github.com/JayM0826/PAOS/issues/304) | [Full startup diagnostics / Full 启动诊断](../distribution/unified/STARTUP.md) · An operator can distinguish failure before the first task. Injected rating failure stops before READY with a fixed code. / 操作者能定位首次任务前的启动故障，注入评级失败时在就绪前按固定码停止。 |
| [102](https://github.com/JayM0826/PAOS/issues/305) | [Stopped volume diagnosis / 停机卷诊断](../distribution/unified/RECONCILE.md) · Inspect both ledgers without opening a recovery path. Initial pending state blocks replay. / 停机后只读检查双端卷，首次启动未完成时禁止重放。 |
| [103](https://github.com/JayM0826/PAOS/issues/306) | [Paired validity window / 双端凭据期限](../distribution/unified/LIFETIME.md) · Refuse an insufficient certificate window before boot. No automatic renewal. / 开机前拒绝凭据余量不足的配对，未自动续签。 |
| [104](https://github.com/JayM0826/PAOS/issues/307) | [PC bundle admission / 电脑镜像准入](../distribution/unified/PC_PREFLIGHT.md) · Check a complete offline bundle before enrollment. Reject changed firmware. / 配发前核对完整制品，拒绝固件被替换的组合。 |
| [105](https://github.com/JayM0826/PAOS/issues/308) | [Edge authority after reconnect / Edge 重连授权](../distribution/unified/LINK_STATE.md) · A stale connection loses permission to display. Reconnect requires fresh authentication and a pre-write check. / 旧连接失去显示权限，重连须重新认证并在写前复查。 |
| [106](https://github.com/JayM0826/PAOS/issues/309) | [Micro restart boundary / Micro 重启边界](../distribution/unified/MICRO_RECOVERY.md) · Retire the previous channel before a new handshake. Never repeat an ambiguous action. / 新握手前废止旧连接，未决动作不得重发。 |
| [107](https://github.com/JayM0826/PAOS/issues/310) | [Full report navigation / Full 报告翻阅](../distribution/unified/HISTORY.md) · Inspect earlier reports without another task. Navigation stops at the ends. / 无需新增任务即可浏览过往报告，到达边界后停留。 |
| [108](https://github.com/JayM0826/PAOS/issues/311) | [Continuity evidence / 连续性证据](../cts/CONTINUITY.md) · Reject a substituted launch record across cold and endurance pairs. / 识别冷启动及长测间被替换的启动记录。 |
| [109](https://github.com/JayM0826/PAOS/issues/312) | [Joint bundle and pair review / 制品和卷对联验](../distribution/unified/AGREEMENT.md) · Check both stopped pairs under shared locks with a held digest. A late pending marker must fail. / 同时锁定两组停机卷，按独立摘要核对，迟到的未决标记也须阻断。 |
| [110](https://github.com/JayM0826/PAOS/issues/302) | [Joint acceptance / 联验](../distribution/unified/README.md) · One bundle, separate smoke, restart, reconnect and eight-hour pairs. / 使用同组制品，冒烟、重启、重连和八小时试验分别使用独立卷对。 |

**Budget / 预算** · At most eight concurrent assignments. One private VM lab, one 49-task endurance trial with 48 scheduled intervals of 600 s. At least 28,800 s between first and last completion with no gap above 720 s. Fresh enrollment for each independent test. Stop on an ambiguous result. Keep all attempts. No physical access, fees, real providers or user data. Repeat affected checks on clean inputs after review. / 同时最多八项派工。一套私有仿真台架，一轮 49 项长测，48 个计划间隔各 600 秒。首末完成至少相隔 28,800 秒，相邻间隔不超过 720 秒。独立测试分别配发新卷，未决即停，保留每次尝试。禁止实机、支出、真实模型及用户数据。修复后使用干净输入复验受影响范围。

**Integration gates / 集成条件** · G2/G3/G6, WP-033/060/061. See the [evidence](../PROGRESS.md) and [architecture review](../spec/adr/ADR-046-continuity.md). Distinguish synthetic fixtures, host checks, automated guest input and a physical operator. Formal CTS remains unchanged. / 证据区分合成夹具、宿主检查、来宾自动输入和真人实机操作。正式 CTS 保持原状态。

## Earlier mandate / 早期授权

On 2026-12-21 the owner authorized an early start with up to eight specialists. The coordinator opened an isolated branch from `d4d4dd1`, the product snapshot for [#299](https://github.com/JayM0826/PAOS/pull/299). The eight-hour trial had already ended before work began. No edits to that trial, its clocks, credentials or evidence. The next integration point is the exact merged main after CI. Keep the [five rules](BATCHES.md) and [architecture](../spec/adr/ADR-044-unified.md). No continuous mode or BatchRelay.

项目负责人授权在 2026-12-21 提前规划并启动，最多八个专项并行。主进程从第 100 批产品快照 `d4d4dd1` 建立独立分支，实际启动时八小时长测已结束。新工作不得改动该次试验、计时、凭据与证据。主线精确合并提交通过 CI 后再对齐复验。沿用五项交付规则及现行架构，不开持续模式，不使用 BatchRelay。

## Outcome / 目标

Full should let a person inspect what happened after an interruption. Edge should keep sampling independently and require a fresh authenticated channel for further action. Micro should expose the difference between a confirmed action and an unknown outcome. Preserve the shared Core's authorization, sequence and accounting semantics.

遇到中断时，Full 能让用户查明发生了什么，Edge 保留独立采样并要求新连接重新认证，Micro 能区分已确认与结果未知的动作。三个规格均遵守 Core 的授权、顺序和记账语义。

| Batch / 批次 | Owner and first increment / 负责人及首项实现 | Acceptance before integration / 集成门槛 |
|---|---|---|
| 101 | full80 · Full assistant diagnosis / 助理诊断 | Distinguish startup, deadline, rating and receipt errors before a claim. No secrets or retries. / 区分启动、超时、评级与回执错误，禁止泄密或重发。 |
| 102 | journal80 · Offline diagnosis of Full and Edge / 双端离线诊断 | Lock read-only, classify interrupted commits and corruption. Preserve both volumes and never authorize replay. / 只读加锁，识别中断与损坏，保留原卷，不授权重放。 |
| 103 | trust80 · Paired certificate lifetime / 双端凭据期限 | Reject rollback, expired and insufficient windows. Preserve the eight-hour minimum and budget for shutdown. / 拒绝回拨、失效与余量不足，保留八小时底线和停机余量。 |
| 104 | pc80 · Full and Edge PC candidate / 电脑候选检查 | Verify offline file integrity, role and partition layout. Reject devices, activation and unverified claims. / 核验普通文件完整性、角色和分区布局，拒绝实体设备、激活或未经验证的结论。 |
| 105 | relay80 · Edge reconnection / Edge 重连 | Disconnect retires old authority. Re-discover, authenticate, check again before output. Unknown outcomes stay blocked. / 断线废止旧权限，重新发现并认证，输出前复查，未决阻断。 |
| 106 | micro80 · Micro restart / 微型节点重启 | Require a fresh handshake and new intent. Never duplicate an uncertain command. Reject partial or stale replies. / 重新握手并要求新请求，未决指令不可重复，拒绝错帧及过期回复。 |
| 107 | guest80 · Full report history / 桌面报告历史 | Bounded navigation over validated records without extra model calls, resampling or state mutation. / 对已验证记录进行有界浏览，无推理、采样或状态变更。 |
| 108 | arm80 · Offline continuity evidence / 连续性证据 | Verify both launch sequences against the same declared build, reject malformed timelines and keep formal CTS separate. / 核对两组启动的构建声明和时序，畸形证据拒绝，正式 CTS 独立判断。 |
| 109 | Coordinator · Integration readiness / 主进程集成预检 | Bind read-only diagnostics to the same trusted pin. Explicitly name unconnected paths. Preserve offline-only and no-activation boundaries. / 将只读诊断绑定到同一可信摘要，明确未接入路径，保持离线和禁激活边界。 |
| 110 | Coordinator with independent review · Joint acceptance / 主进程及独立复核 | Rebuild and recheck the changed guest before counting any system result. Run consent, refusal, network loss, recovery, UART, cold restart and real-duration trials on matching artifacts. / 来宾变化后必须重建再验，以同组制品验证授权、拒绝、断网、恢复、串口、冷重启及真实时长。 |

## Sequence and stop rules / 顺序与停止条件

1. Develop 101–108 independently with synthetic tests. Assign reviews across file boundaries. Keep work in this branch. / 101–108 独立开发并用合成输入测试，跨模块复核，工作留在独立分支。
2. Compare against merged main. Verify that its product tree matches the staged parent before retaining results. Recheck imports, copied modules and privilege boundaries. / 对齐合并后主线，确认与准备基线的代码差异，复验导入、镜像依赖与权限。
3. Integrate 101/107 into Full, 102/103/104 into host-side checks, and 105/106 together at the Edge action boundary. Use 108 on stopped, consented disposable pairs. / 将 101 和 107 接入 Full，102–104 接入宿主核验，105 与 106 在 Edge 执行边界联调。108 仅检查停机后的获准试验卷。
4. A passing module test does not prove the boot image contains it. Record separate build, boot, recovery, device and duration evidence. Never transfer #299 results to a new manifest. / 单元通过不能证明镜像已接入。分别记录构建、启动、恢复、设备与时长，禁止将第 100 批结果转记到新清单。
5. No real accounts, paid requests, exported data, device activation or physical writes. Normal product inference uses consented and budgeted online services. Local inference requires eligibility and opt-in. A 24-hour claim requires a tested credential transition first. / 不调用真实账号或付费服务，不外发数据，不激活或写入实体设备。常规推理优先获准且满足预算的线上服务，本地须硬件达标并显式选择。24 小时验收须先验证凭据切换。

The [preparation checkpoint](PREPARATION-101-110.md) records the initial work only. / [预研检查点](PREPARATION-101-110.md)只记录早期工作。
