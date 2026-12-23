# Integration handover / 集成交接

Date / 日期 · 2026-12-23
Branch / 分支 · `native/integration-101-110`
Baseline / 基线 · `15a42589348e7bdd4b1ed223eb3d207be0d747a4`

## Scope / 范围

[101–110](INTEGRATION-101-110.md) · [#302](https://github.com/JayM0826/PAOS/issues/302) · [ADR-046](../spec/adr/ADR-046-continuity.md) · Eight specialists, local coordination, Dot review, Cloud checks and Linux trials. Continuous mode and BatchRelay off. / 本地主进程管理八项专项，Dot 复核、云端短测、Linux 联验。关闭持续模式和 BatchRelay。

## Evidence / 证据

Virtual run / 仿真受测 · `2e37bc275919718ecc1f456e424a3b6c5c362db6` · The handover baseline includes a later test-only fix for a split FAULT frame. Linux 263/263 passed. / 交接基线包含后续故障帧分段测试修复，Linux 263 项全过。

[Progress / 实测](../PROGRESS.md) · [CLI / 操作](../distribution/unified/README.md) · [Audit / 审计](../distribution/unified/AUDIT.md) · [Review and CI / 审核与验证](https://github.com/JayM0826/PAOS/pull/303). 21 cold launches and 21 reports, then 49/49 on a separate pair, 28801.720 s with a maximum gap of 612.741 s. Same manifest, matching offline checks. / 同一清单完成 21 次冷启动并保存 21 份报告，独立长测卷对完成 49 项任务，首末相隔 28801.720 秒，最大间隔 612.741 秒，离线核对一致。

## Pending and blockers / 遗留与阻塞

Cloud extended 43/51, Linux 51/51. Preserve the repository exclusion. The interrupted 8/49 pair remains pending. No automatic renewal, installed filesystem, physical trial or formal CTS result. Keep [#291](https://github.com/JayM0826/PAOS/issues/291) unscored. No retry without fresh approval.

云端扩展测试 43/51，Linux 同组 51/51，保留仓库目录排除策略。中断的 8/49 卷对保持未决。自动续期、安装态文件系统、实机及正式 CTS 待验。第 94 批结果未知，不计分，未经新授权不重试。

## Resume / 恢复

Verify clean main, CI and the three-record delta against the baseline. Use fresh disposable pairs for authorized trials. Inspect stopped pairs offline. Never replay a pending action or publish private volumes and traces. Online inference requires consent and budget. Local needs eligibility and opt-in.

核对干净主线、CI 及与基线间的三份记录差异。获准复验时使用新卷，停机后离线检查。禁止重放未决动作、公开私有卷或原始日志。常规线上推理须获准且满足预算，本地须硬件达标并显式选择。

## Next batch / 下一批

- Batch / 批次 · 111
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Proposed paired credential transition / 建议验证双端凭据切换
- Acceptance / 验收 · Verify expiry, interruption and recovery before longer trials / 先验证过期、中断和恢复，再延长测试
- Budget / 预算 · Await authorization beyond 110, no physical or paid runs / 第 110 批以后待授权，禁止实机与付费调用
- Architecture / 架构 · Preserve consent, identity and no replay / 保持授权、身份和未决阻断
- Evidence / 证据 · Issue 302 and exact main CI / 任务 302 与主线精确提交核验
- Blockers / 阻塞 · No verified renewal for 24 h / 24 小时试验缺少已验证的续期机制
- First step / 第一步 · Recheck main and specify failure cases on disposable pairs / 复核主线并定义一次性卷对的失败场景
