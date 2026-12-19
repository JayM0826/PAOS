# Integration handover / 集成交接

Date / 日期 · 2026-12-19
Branch / 分支 · `native/paos-22`
Baseline / 基线 · `7f5d8e797c559c445743c32900dcd87233291e2f`

## Scope / 范围

Batch 22 · Virtual USB cold boot / 虚拟 U 盘冷启动 · #184 · G6 WP-060/061 · G3/G5 WP-033B/053A · REQ-089–093/098/104 · ADR-028/029

UEFI x86_64 removable boot with read-only media, local display and keyboard. Add precise operation probes on both existing lab targets. / 从只读 UEFI x86_64 可移动介质启动，使用本地屏幕和键盘。两种实验架构均补充精确操作探针。

## Evidence / 证据

Batch 21 merged at `9e2120e` via #183 after two repairs and independent re-review. Probe `cb24dd5` passed two builds, USB cold boot and keyboard shutdown in run 50484461327. The final harness also requires the EFI, RAM and operator marker. / 第二十一批两轮修复后独立复审通过并合并。先导镜像通过双构建、USB 冷启动和键盘关机。最终验收增加固件、内存与用户标记校验。

## Pending and blockers / 遗留与阻塞

Check final CI and reject missing probes or altered routes. Physical startup, secure boot and CTS remain untested. / 核验最终 CI，拒绝缺探针或篡改路由。实机启动、安全启动和 CTS 均未测。

## Resume / 恢复

Use [batch rules](BATCHES.md) and [evidence](../PROGRESS.md). Direct coordination since batch 21. Leave BatchRelay stopped. / 执行批次规则，查阅开发证据。主进程在第二十一批接管，保持 BatchRelay 停止。

## Next batch / 下一批

- Batch / 批次 · 23
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Internal disk protection and rescue / 内盘保护和救援仿真
- Acceptance / 验收 · Prove no internal writes, cold reset, damaged media refusal and independent diagnostic recovery. / 验证内盘无写入、冷启动复位、损坏介质拒绝和独立诊断恢复。
- Budget / 预算 · Up to 240 minutes, 24 turns, 2 repair cycles. Cost unknown. / 最多 240 分钟、24 轮、两轮修复，成本未知。
- Architecture / 架构 · Emulated storage only. Never write physical media. / 仅限模拟存储，禁止写入实物介质。
- Evidence / 证据 · Collect block counters, disk digests, firmware records and replay tests. / 收集块设备计数、磁盘摘要、固件记录与回放测试。
- Blockers / 阻塞 · None. / 无。
- First step / 第一步 · Check main, CI and ownership. / 核对主线精确提交、CI 和文件归属。
