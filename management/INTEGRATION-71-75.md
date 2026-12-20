# Three independent boots · 三规格独立启动

[Baseline / 基线](https://github.com/JayM0826/PAOS/commit/76d0379b2d3474efcf2ffb7eb4cbb4d3d79724b6) · [ADR-039](../spec/adr/ADR-039-triad.md) · [Reproduce / 复现](../distribution/triad/README.md) · [Evidence / 实测](../PROGRESS.md)

## Plan and acceptance / 计划与验收

| Batch / 批次 | Observable exit condition | 验收条件 |
|---|---|---|
| [71 · Build three profiles / 统一构建](https://github.com/JayM0826/PAOS/issues/263) | From a single entry point select Full, Edge or Micro. Build Linux from source for two architectures, record configurations and bind outputs to digests. Reject drift. | 从统一入口选择规格，源码构建双架构 Linux，记录配置、产物摘要并拒绝篡改。 |
| [72 · Board support / 板级适配](https://github.com/JayM0826/PAOS/issues/264) | Bind x86 UEFI USB, ARM virt UART and MPS2 UART to explicit boot requirements. Check isolated board startup and document limits. | 明确 x86 UEFI USB、ARM virt 串口和 MPS2 串口的启动要求，实测仿真启动并标出适配边界。 |
| [73 · Independent runtimes / 独立运行](https://github.com/JayM0826/PAOS/issues/265) | Boot Full with Core, headless Edge with a bounded delegation, Micro with a fixed capability table. Refuse invalid inputs. Check RTOS ports separately. | 分别启动带 Core 的 Full、无屏委托执行 Edge、受限能力 Micro，拒绝非法输入，单独验证双 RTOS 移植。 |
| [74 · Offline delegation / 离线委托](https://github.com/JayM0826/PAOS/issues/266) | Turn Full off after acceptance. Have Edge evaluate the light threshold and check the simulated Micro receipt, deny stale or conflicting messages. | 接收委托后关闭 Full，Edge 独立判断光照阈值、复核模拟灯回执，拒绝过期或冲突消息。 |
| [75 · Boot and reconcile / 联合启动与回执](https://github.com/JayM0826/PAOS/issues/267) | Repeat a three-emulator boot with the same artifacts. Restart Full and fetch the exact retained outcome. Review failures and verify the merge. | 复用同一组产物重复三机仿真，重启 Full 后读取原结果。记录失败、审核修复并复验合并结果。 |

Use the [existing profile catalog](../distribution/forge/PROFILES.md) for older recipes. [Fabric](../distribution/fabric/README.md) exercises guest Ethernet and the previous indicator. [Continuity](../distribution/continuity/README.md) covers durable state on a separate path. Preserve those baselines. The new task is a bounded deterministic lab with a private UART relay, one delegation and no physical side effect. The first Full boot must exit before Micro takes the sample. A second boot may fetch only. The Edge process stays alive.

原有配方继续查构建目录。Fabric 保留来宾以太网和指示器实验，Continuity 独立验证持久状态。新任务在私有串口中继环境中只接受一次固定委托，无物理副作用。必须先观察到首轮 Full 退出，再向 Micro 交付采样请求。第二次启动 Full 在本次测试中只取结果，Edge 保持运行。

## Ownership and budget / 分工与预算

One coordinator owns shared documents and a single integration PR. Five linked issues share the same wire format and artifacts. Specialists own kernel, Full, Edge, Micro, two RTOS ports, builder, QEMU harness and independent review. Reassign completed roles to cross-checks. At most eight concurrent specialists, eight logical CPUs in the Linux lab, six kernel jobs by default. Reuse compiler caches. Continuous mode off. Stop at 75. Review implementation, negative paths and CI before merging. Recheck main on the merged revision.

主协调维护共享文档和一份集成 PR，五批共享消息格式与构建产物，分任务跟踪。内核、Full、Edge、Micro、双 RTOS、构建器、仿真联验和独立审核分工并行，完成后转交叉复核。最多八名并行专项，Linux 实验室八个逻辑处理器，内核默认六路编译，复用编译缓存。不开持续模式，止于第 75 批。合并前复核实现、拒绝路径和 CI，合并后复验主线。

G1 and partial G3/G4 evidence only. Record per-target boot, rejected requests, same-byte repeat, cache status and timing. Track failed CI attempts separately. No physical write, public release, live provider, formal CTS or general distributed authorization. Revert this additive path independently if an existing product path regresses.

限 G1 及部分 G3/G4 证据。分别记录各目标启动、非法请求拒绝、同产物复跑、缓存和耗时。单列 CI 失败记录。未授权实物写盘、公开发版、线上模型调用。正式 CTS 和通用分布式授权独立验收。若影响历史产品路径，可单独撤回该增量。
