# 91–95 · A PC session and a persistent pair / 电脑独立会话与持久协作

2026-12-20 · v0.6 Alpha · [ADR-043](../spec/adr/ADR-043-independent-boot.md) · [Progress / 进度](../PROGRESS.md)

| Batch / 批次 | Acceptance / 验收 | Evidence / 证据 |
|---|---|---|
| [91](https://github.com/JayM0826/PAOS/issues/288) | Boot from USB with no role injection or network. Two Core receipts, two pages, one shutdown. Read-only without a keyboard. / 无角色注入和网络，从 USB 启动。两张回执、两页显示和一次关机。无键盘只读。 | [UEFI](../distribution/standalone/IMAGE.md) · [Pixels / 像素](../distribution/standalone/PANEL.md) |
| [92](https://github.com/JayM0826/PAOS/issues/289) | Three launcher processes, same roles, one grant, three completions. / 三次独立进程复用同一对身份，授权一次，完成三次。 | [Launcher / 启动器](../distribution/resident/DURABLE.md) |
| [93](https://github.com/JayM0826/PAOS/issues/290) | Check receipts and events offline. Exercise contention, substitution, interrupted publication and ambiguous shutdown. / 离线核对回执和事件，覆盖并发争用、替换、发布中断和异常退出。 | [Storage / 存储](../distribution/resident/VAULT.md) · [Inspector / 核验](../distribution/resident/INSPECT.md) |
| [94](https://github.com/JayM0826/PAOS/issues/291) | One explicitly approved public workload per claim. Record validated usage and scores or report the attempt unscored. No live CI. / 每次明确授权仅执行一个公开题组。记录通过校验的用量和得分，未通过则标为未计分。CI 禁用真实调用。 | [Codex](../tools/codex_lab/README.md) |
| [95](https://github.com/JayM0826/PAOS/issues/292) | Build three hardware candidates, check virtual behavior and review the integrated changes. / 构建三类硬件候选，仿真复验与集成审核。 | [Full](../distribution/standalone/IMAGE.md) · [Pi](../hardware/bench/pi/README.md) · [ESP](../hardware/bench/micro/README.md) |

## Execution / 执行

One coordinator owns the contract, guest controller, scoring, CI, integration and handover. Eight parallel assignments cover PC boot, panel, launcher, vault, inspector, adapter, Pi and ESP. Review crosses module boundaries. Serialize publication of state and merges. Never give a second agent a live inference ticket. Continuous mode is off.

主进程负责接口、来宾控制器、评分、CI、集成及交接。八个并行专项分别负责 PC 引导、面板、启动器、卷管理、离线核验、模型适配器、树莓派及 ESP。跨模块复核，状态提交和合并保持有序。禁止多 Agent 重复领取真实推理。持续模式关闭。

Measure elapsed times, system-wide CPU busy fraction and process-tree RSS where available. Report pull request and merged CI intervals separately using job timestamps. No estimate of agent utilization from CI overlap. Preserve failures, publish only aggregate data. Keep credentials, private stores, original model output and vendor binaries out of Git.

记录可获取的墙钟时间、系统 CPU 忙碌比例与进程树内存。按作业时间戳分别统计 PR 和合并后 CI，不能用 CI 重叠推算 Agent 利用率。保留失败证据，仅公开汇总。凭据、私有状态、原始模型输出和厂商二进制不入库。
