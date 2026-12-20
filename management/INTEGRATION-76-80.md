# Hardware and recovery · 硬件适配与自治恢复

[Start / 研发起点](https://github.com/JayM0826/PAOS/commit/54d6787164e8aa9b7a89f5a3f2511d6059bac1bf) · [Previous / 上轮](INTEGRATION-71-75.md) · [Decision / 决策](../spec/adr/ADR-040-autonomy.md) · [Protocol and reproduction / 协议与复现](../distribution/autonomy/README.md) · [Evidence / 验收](../PROGRESS.md)

| Batch / 批次 | Demonstration and gate | 演示及通过条件 |
|---|---|---|
| [76 · Full / 只读 PC 探测](https://github.com/JayM0826/PAOS/issues/270) | Boot a separate UEFI hardware probe from a virtual USB disk. Report controller and input classes without device identifiers. Fail unsupported configurations safely. | 通过虚拟 U 盘启动独立 UEFI 探测镜像，只报告控制器和输入类别，隐藏设备标识，遇不支持配置安全退出。 |
| [77 · Edge and Micro / 板级启动](https://github.com/JayM0826/PAOS/issues/271) | Boot BCM2837 Linux in a Raspberry Pi 3B emulator, and check read-only ESP32-S3 firmware on ESP-IDF and Zephyr. Keep physical qualification separate. | 仿真启动树莓派 3B 专用 Linux，在 ESP-IDF 和 Zephyr 检验 ESP32-S3 只读固件，实物资格另验。 |
| [78 · Delegation / 可信委托](https://github.com/JayM0826/PAOS/issues/272) | Use ephemeral, role-specific Ed25519 credentials in Full and Edge. Validate task, audience, expiry and deployment. Reject mutations, replay and role swaps. | Full 和 Edge 使用独立、短期 Ed25519 凭证，核验任务、受众、期限及部署绑定，拒绝改写、重放及角色混用。 |
| [79 · Edge recovery / 持久自治](https://github.com/JayM0826/PAOS/issues/273) | Keep an authenticated task record on a disposable virtual disk. Recover accepted work and committed receipts. Stop when an effect is uncertain. Test corruption and abrupt exits. | 在一次性虚拟盘保存经认证的任务状态。恢复已接收工作和已提交回执，遇执行结果不明时停止，验证损坏和中断。 |
| [80 · Joint acceptance / 三规格联验](https://github.com/JayM0826/PAOS/issues/274) | Power down Full, restart Edge, run a simulated Micro task, restart Edge again and retrieve the signed result on a fresh Full boot. Cross-review, repeat and record evidence. | Full 关机后重启 Edge，完成一次模拟 Micro 任务，再重启 Edge。重新启动 Full 取回签名结果，交叉审核、复跑并记录证据。 |

## Delivery paths / 交付路径

- **Full** · [PC probe](../hardware/probe/README.md) uses its own diagnostic kernel. [Signed Full](../distribution/autonomy/full/README.md) runs the Rust Core for one local grant and query per boot. Keep the diagnostic separate from a key-bearing guest.
- **Edge** · [Pi 3B](../hardware/armboard/README.md) tests board-specific boot and the existing ARM64 service. [Autonomy](../distribution/autonomy/edge/README.md) tests a private disk on ARM virt. Never infer persistence on the Pi from the virt result.
- **Micro** · [ESP32-S3](../distribution/triad/rtos/README.md) checks two read-only RTOS builds. The existing [MPS2](../distribution/triad/micro/README.md) firmware supplies the simulated reading and lamp acknowledgment to the private relay.

Full 的只读观察与使用密钥的 Rust Core 委托分别启动。树莓派 3B 验证板级内核和原 ARM64 服务，自治恢复用 ARM virt 的私有盘，不能据此宣称树莓派已验证持久化。ESP32-S3 通过两套 RTOS 探测，私有中继中的模拟采样和开灯回执来自原有 Cortex-M3 固件。

## Coordination and limits / 协调和边界

One coordinator, one integration branch and five linked issues. Eight workstreams share the Linux lab (8 logical CPUs, 12 GiB). PC and Pi use separate build caches with three and four kernel jobs respectively. Micro, delegation, mirror storage, Full, Edge and relay specialists own distinct paths. Reviewers swap roles for independent checks. Keep the previous recipes available for regression and rollback. Measure host and emulator runs separately. Report unavailable measurements explicitly. Stop at 80 with no continuous mode.

单一主协调、一个集成分支、五份跟踪任务。八个专项共享八逻辑处理器、12 GiB 的 Linux 实验室。PC 与树莓派分别用独立对象目录和三路、四路编译。其余六个专项负责 Micro、委托、双份存储、Full、Edge 和中继。交叉复核并保留旧配方作回归和回退。宿主测试和仿真分别计量，缺失数据单列。止于第 80 批，不启用持续模式。

G1 and partial G3/G4/G6 only. No public release, attached hardware activation, physical disk write, firmware update or model call. A physical bench requires its own target, recovery method and authorization under [WP-062](../hardware/ports/README.md). Full and Edge only trust this local experimental domain. Continue to require transfer permission and budget for online inference, hardware eligibility and opt-in for local inference.

限 G1 和部分 G3/G4/G6 证据。无公开发版、实机激活、物理写盘、固件更新或模型调用。实机另按 WP-062 明确设备、恢复方法与授权。Full、Edge 只信任本次本地实验域。常规在线推理仍需外发授权和预算，本机推理须硬件达标并主动选择。
