# Integration handover / 集成交接

Date / 日期 · 2026-12-20
Branch / 分支 · `native/paos-71-75`
Baseline / 基线 · `2030957b7d1328b0b3c86158496a06ca320d3d6a`

## Scope / 范围

[71–75 / 计划](INTEGRATION-71-75.md) · #263–267 · [ADR-039](../spec/adr/ADR-039-triad.md). One coordinator and eight specialist roles including independent review. No continuous mode. / 主进程统筹五批，八个专项含独立审核，关闭持续模式。

## Evidence / 证据

[Build, boot and report / 构建、启动和报告](../distribution/triad/README.md) · [Measurements / 实测](../PROGRESS.md) · [Reviewed PR and main checks / 评审与主线](https://github.com/JayM0826/PAOS/issues/267). Full powers off before the forwarded poll. Edge retains the simulated lamp receipt until Full boots and fetches it. / Full 关机后才转发采样。Edge 保留模拟灯回执，等待 Full 重启取回。

## Pending and blockers / 遗留与阻塞

Isolated UART only. Never attach the fixture to actuators or trust serial data as authority. No general KAL/HAL, physical qualification or durable Edge restart yet. Earlier [Core recovery limits](../distribution/continuity/README.md) still apply. Online inference needs transfer permission and budget. Eligible local inference is optional. All 118 formal CTS and ten language evaluations remain not_run.

仅隔离串口，禁止连接执行器或接受串口内容作为授权。通用内核及硬件抽象、实机认证、Edge 重启恢复待完成。继续遵守[现有核心恢复限制](../distribution/continuity/README.md)。默认线上推理须满足外发授权和预算，本机达标后可选。118 项正式 CTS 和十项语言评估仍未运行。

## Resume / 恢复

Use the [merged product](https://github.com/JayM0826/PAOS/pull/268) as the checkpoint baseline. Check the merged tree, exact main CI and #267. Keep historical receipts read-only. Verify the saved manifest against a separately recorded digest before repeating the seven boots. / 以合并后的产品提交为交接基线。核对合并树、主线精确提交 CI 与任务 267。历史回执只读，复跑七次启动前用另存的摘要核对清单。

## Next batch / 下一批

- Batch / 批次 · 76
- Agent limit / 子 Agent 上限 · 1
- Milestone / 里程碑 · Planning only, durable authenticated delegation / 仅规划，持久化认证委托
- Acceptance / 验收 · Recheck the three profiles and stop / 核对三规格后停止
- Budget / 预算 · No implementation authorized beyond 75 / 第 75 批以后未授权实施
- Architecture / 架构 · Separate authorization, transport and board support / 授权、传输与板级适配分离
- Evidence / 证据 · Verify main CI and issue 267 / 复核主线 CI 和任务 267
- Blockers / 阻塞 · Await a new mandate / 等待新授权
- First step / 第一步 · Read current priorities / 阅读当前优先级
