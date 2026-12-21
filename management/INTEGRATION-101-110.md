# PAOS v0.7 Alpha · 101–110 · Continuity and recovery / 连续运行与恢复

## Mandate / 授权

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

This document scopes the early start. The status of each module is tracked in [the local checkpoint](PREPARATION-101-110.md). / 本文界定提前启动范围，各模块进展见[本地检查点](PREPARATION-101-110.md)。
