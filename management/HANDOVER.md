# Integration handover / 集成交接

Date / 日期 · 2026-12-19
Branch / 分支 · `native/paos-23`
Baseline / 基线 · `2223a07b8867517b61eb41d3d56862504e78a6e8`

## Scope / 范围

Batch 23 · Internal disk protection and rescue / 内盘保护和救援仿真 · #185 · G6 WP-062 · G3 WP-033A/B · REQ-089–093/094–105 · ADR-028/029

Monitor a writable disposable SATA disk until guest shutdown, require volatile reset and compare firmware entries. Test missing and damaged USB, a separate RAM rescue path and six-vector rating changes. / 监控可写虚拟 SATA 盘直至关机，检查易失复位及固件启动项。覆盖缺失和损坏介质、独立内存救援路径及六题评级变化。

## Evidence / 证据

Batch 22 merged via #188 at `02ab823`. Probe `32b6ef0` passed PC run 50486156556. The final checks strengthen marker ordering and refusal of inconsistent samples. Local PC suite ran 61 tests with six platform skips. / 第二十二批已合并，预检通过 PC 实验。最终检查加强了标记顺序与样本一致性核验，本地执行 61 项，6 项平台跳过。

## Pending and blockers / 遗留与阻塞

Direct kernel rescue tests a separate virtual path only. Physical media, independent hardware recovery and CTS remain untested. Recheck final CI. / 内核直启救援仅验证独立虚拟路径。实物介质、独立硬件救援与 CTS 未测，仍须复验最终 CI。

## Resume / 恢复

Use [batch rules](BATCHES.md) and [evidence](../PROGRESS.md). Direct coordination since batch 21. Leave BatchRelay stopped. / 执行批次规则，查阅开发证据。主进程在第二十一批接管，保持 BatchRelay 停止。

## Next batch / 下一批

- Batch / 批次 · 24
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Native graphical home and service visibility / 原生图形主页与服务可见性
- Acceptance / 验收 · Navigate guest-native bilingual pages. Require working text recovery and filtered service visibility. / 验证原生双语页面导航、文本恢复与服务可见性。
- Budget / 预算 · Up to 240 minutes, 24 turns, 2 repair cycles. Cost unknown. / 最多 240 分钟、24 轮、两轮修复，成本未知。
- Architecture / 架构 · Use a supervised framebuffer renderer and retain manual controls. / 监督帧缓冲渲染并保留手动控制。
- Evidence / 证据 · Inspect screenshots against guest values. Exercise an isolated crash image. / 对照访客数值检查截图，验证独立故障镜像。
- Blockers / 阻塞 · None. / 无。
- First step / 第一步 · Check main, CI and ownership. / 核对主线精确提交、CI 和文件归属。
