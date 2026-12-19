# Integration handover / 集成交接

Date / 日期 · 2026-12-19
Branch / 分支 · `native/paos-24`
Baseline / 基线 · `22ae129d16a1d1ddcd43b8a0801083923637b593`

## Scope / 范围

Batch 24 · Native graphical home and service visibility / 原生图形主页与服务可见性 · #186 · G1/G3/G5/G6 WP-053A/060 · REQ-031/089–093/098 · ADR-028/029

Render guest data in English and Chinese. Keep navigation, console access and caller-filtered discovery independent from model authority. / 在访客系统直接绘制中英文界面。导航、文本回退及按调用者过滤的服务发现均不依赖模型授权。

## Evidence / 证据

Batch 23 merged via #189 at `6b5bdeb`. The prior PC probe 50486156556 recorded zero internal writes and matching disk digests. Probe `b4aaed2` passed QMP screens and a separate renderer crash boot in 50486359599. / 第二十三批已合并，保护预检记录内盘零写入且摘要一致。图形预检通过 QMP 画面与独立渲染崩溃启动验证。

## Pending and blockers / 遗留与阻塞

Retest the final tree in CI. Pointer input, physical display compatibility, production model authorization and CTS remain unverified. / 最终树仍须 CI 复验。指针输入、实体显示兼容性、生产模型授权和 CTS 未验证。

## Resume / 恢复

Use [batch rules](BATCHES.md) and [evidence](../PROGRESS.md). Direct coordination since batch 21. Leave BatchRelay stopped. / 执行批次规则，查阅开发证据。主进程在第二十一批接管，保持 BatchRelay 停止。

## Next batch / 下一批

- Batch / 批次 · 25
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Confirmed local query and Live candidate / 本机查询与 Live 候选
- Acceptance / 验收 · Check confirmed and manual snapshots, refusals, restart replay and the final disk digest. / 核对确认与手动快照、拒绝、重启回放及最终磁盘摘要。
- Budget / 预算 · Up to 240 minutes, 24 turns, 2 repair cycles. Cost unknown. / 最多 240 分钟、24 轮、两轮修复，成本未知。
- Architecture / 架构 · Keep the default image volatile. Separate the disposable virtual state test. / 正式候选仅使用内存状态，独立实验使用临时虚拟状态卷。
- Evidence / 证据 · Capture the source, guest screens, receipts, recovery and both architecture runs. / 记录来源、访客画面、回执、恢复与双架构作业。
- Blockers / 阻塞 · None. / 无。
- First step / 第一步 · Check main, CI and ownership. / 核对主线精确提交、CI 和文件归属。
