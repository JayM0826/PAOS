# PAOS v0.7 Alpha · 96–100 · Unified operation / 统一系统与持久运行

[Rules / 规则](BATCHES.md) · [Decision / 决策](../spec/adr/ADR-044-unified.md) · [Run / 运行](../distribution/unified/README.md) · [Results / 结果](../PROGRESS.md)

One coordinator integrates the work in order. Eight parallel specialists own the builder, boot path, display, provisioning, reports, networking, firmware and audit. The coordinator owns the service graph, guest session and acceptance runner. No continuous mode. The new mandate covers 96–100, overriding the earlier review-only preview. Prior open PRs are unrelated.

主进程依次集成，负责服务依赖、会话与验收启动器。八项并行任务覆盖构建、启动、桌面、卷配发、报告、组网、固件及审计。持续模式关闭。新授权覆盖 96–100，替代上一轮仅复核的交接预览，不动既有无关 PR。

| Batch / 批次 | Full | Edge | Micro | Acceptance / 验收 |
|---|---|---|---|---|
| [96](https://github.com/JayM0826/PAOS/issues/294) | UEFI desktop / 桌面 | UEFI headless / 无屏 | ARM ELF / 固件 | One checked registry, three artifacts, reject substitutions / 一份组件注册表、三份制品、拒绝替换 |
| [97](https://github.com/JayM0826/PAOS/issues/295) | Core, worker, panel / 核心、助理、面板 | Core, listener / 核心、监听器 | Capability negotiation / 能力协商 | Restart assistant and panel, retain session, test RAM fallback / 独立重启助理与面板，保留会话，测试内存启动 |
| [98](https://github.com/JayM0826/PAOS/issues/296) | Profile and reports / 配置和报告 | Identity and ledger / 身份与账本 | Volatile state / 易失状态 | At least 20 cold restarts, audit both volumes, refuse damaged or uncertain operations / 至少二十次冷重启，核验两卷，阻断损坏或未决操作 |
| [99](https://github.com/JayM0826/PAOS/issues/297) | Discover and authorize / 发现与授权 | Authenticated exchange and local health / 认证交互和自主检查 | UART feedback / 串口反馈 | Disconnect, rediscover, revoke and refuse / 断线、重发现、撤权与拒绝 |
| [100](https://github.com/JayM0826/PAOS/issues/298) | Read saved report / 回看报告 | Sample memory / 内存采样 | Apply and read back / 更新并回读 | Same build across trials, 49 tasks over at least eight real hours / 同组制品联验，至少八个真实小时内完成四十九项任务 |

Use isolated virtual devices and synthetic intent classification. No external quota, disk activation, installation or release. Full and Edge target x86-64, Micro targets the MPS2 Cortex-M3. A 24-hour extension needs a separately tested certificate renewal path. No claim for other targets.

仅在隔离虚拟设备内使用合成意图分类，不消耗外部额度、不激活实体盘、不安装或发版。两套 Linux 角色均为 x86-64，Micro 为 MPS2 Cortex-M3。24 小时扩展测试须先验证证书续期路径。本次不为其他目标背书。
