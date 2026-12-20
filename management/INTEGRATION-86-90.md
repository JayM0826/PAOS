# A resident three-profile prototype / 常驻三规格原型

[Baseline / 基线](https://github.com/JayM0826/PAOS/commit/192bc1861202fa86cdd15d79ee115c2b5729c138) · [Previous / 上轮](INTEGRATION-81-85.md) · [Rules / 规则](BATCHES.md) · [Decision / 决策](../spec/adr/ADR-042-resident.md) · [Evidence / 实测](../PROGRESS.md)

A single approved memory check previously ended the demonstration. The new target is a machine that remains ready for the next command. / 过去执行一次获准的内存检查就结束演示。新目标是系统持续运行，随时接收下一条指令。

| Batch / 批次 | Demonstration and acceptance | 演示与验收条件 |
|---|---|---|
| [86 · Resident boot / 常驻运行](https://github.com/JayM0826/PAOS/issues/282) | Keep Full and Edge running from one UEFI image and Micro in its own firmware loop. Recover a worker and stop cleanly. | 统一镜像启动 Full 和 Edge，独立固件启动 Micro。验证工作进程恢复与有序关机。 |
| [87 · Reopen identity and Core / 身份与核心恢复](https://github.com/JayM0826/PAOS/issues/283) | Ten reboots with independent volumes, stable identities, explicit rotation and no replay of uncertain operations. | 分卷重启十轮，保持身份，显式轮换，阻止未决操作重放。 |
| [88 · Repeated trusted collaboration / 持续可信协同](https://github.com/JayM0826/PAOS/issues/284) | Discover Edge, confirm or revoke on Full, verify peer channels, read live memory and check Micro acknowledgment. | 发现 Edge，在 Full 确认或撤销，核验对端、即时内存与 Micro 回执。 |
| [89 · Bounded model service / 受控推理服务](https://github.com/JayM0826/PAOS/issues/285) | Route an approved comparison to a rated isolated HTTPS fixture. Test denial and budget. No external model traffic. | 授权比较走已评级隔离 HTTPS 替身，覆盖拒绝和预算。禁止外发。 |
| [90 · Interactive joint acceptance / 交互联验](https://github.com/JayM0826/PAOS/issues/286) | Drive a detachable guest panel from real state. Exercise 100 tasks across 30 minutes, restart, historical tests and bilingual handoff. | 独立来宾界面呈现真实状态，半小时完成一百次任务，复验重启和历史测试，双语交接。 |

## Execution / 执行

The coordinator owns the controller, integration tests, records and one ordered merge on `native/paos-86-90`. Eight specialists share the target and contracts. Pair boot with identity, Core with inference, network with firmware, and panel with orchestration for independent review. Run work in parallel, then verify the same boot artifacts together. The prior mobile-board candidates and cross-architecture link remain regression targets. Continuous mode stays off.

主进程负责控制器、集成测试、记录与单次有序合并。八个专项共享目标和接口。引导与身份、核心与推理、网络与固件、界面与编排分别交叉复核。分模块并行开发后使用同组产物联验。保留前轮板级候选和跨架构通信作为回归目标。持续模式关闭。

The Linux lab has eight logical CPUs and 12 GiB RAM. Reuse the Rust target cache and verified kernel inputs. Schedule cold boots alongside the real-time run. Never count a burst as elapsed endurance. Report measured elapsed times, observation boundaries and unknowns. No external inference, physical activation, release or work beyond 90.

Linux 环境有八个逻辑处理器、12 GiB 内存。复用 Rust 编译缓存和已核验的内核输入。并行安排冷启动和实时时长测试。连续快速调用不能折抵实际运行时长。记录实测耗时、观测范围和未知项。不外发推理、不激活实机、不发布发行版，止于第 90 批。

## Integration gate / 集成门槛

Use [Resident](../distribution/resident/README.md) with two x86-64 UEFI guests and one Cortex-M3 firmware. The desktop grants a repeatable, revocable task. Edge independently authorizes each operation. Micro acknowledges and reads back its indicator state. Require a separate negative result before grant and after revocation. A worker or panel restart must preserve completed tasks. Ten cold restarts must reopen the same two volumes and continue the sequence. Require 100 acknowledgments spanning at least 1,800 seconds between first and last completion without reboot.

使用两个 x86-64 UEFI 来宾与一个 Cortex-M3 固件。桌面明确授予可撤销的重复任务权限，Edge 逐次独立授权，Micro 确认并回读指示状态。授权前、撤销后分别验证拒绝。工作进程或界面重启后已完成任务保留。十次冷重启复用两块独立状态卷并接续序号。首末完成间隔至少 1,800 秒，期间不重启并核对 100 次回执。
