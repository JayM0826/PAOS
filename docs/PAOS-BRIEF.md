# PAOS · Technical brief / 技术白皮书

v0.8 Alpha · [Vision / 愿景](../VISION.md) · [Evidence / 实测](../PROGRESS.md) · [Discussion / 讨论](https://github.com/JayM0826/PAOS/discussions)

## What should survive a reboot? / 重启应保留什么？

A user cancels a task and edits a document. If the machine stops immediately, restoring the edited text alongside the old permission could let the cancelled task run. PAOS tests this failure as a system problem. The document, identity, application declaration, permission and task must agree on one committed version.

用户取消任务，同时修改文档。此刻如果机器停止，恢复新文本却保留旧权限，已取消的任务就可能再次运行。PAOS 把它作为系统问题来验证。文档、身份、应用声明、权限和任务必须指向同一次提交。

## Architecture / 架构

| Layer / 层次 | Responsibility / 职责 |
|---|---|
| Applications and optional UI / 应用与可选界面 | Submit intent, display outcomes and expose cancellation. / 提交意图、呈现结果、提供取消入口。 |
| Intelligence / 智能 | Select eligible services within data and budget limits. Online first, local by choice on suitable hardware. / 根据数据范围与预算选择合格服务。线上优先，硬件达标后可选本地。 |
| Core | Check authorization, track task transitions and reconcile receipts. / 检查授权、跟踪任务状态、核对回执。 |
| System services and hardware / 系统服务与硬件 | Boot, maintain storage, connect devices and adapt to hardware. / 启动、存储、组网和硬件适配。 |

Full targets general computing. Edge serves constrained devices. Micro retains a small protocol and action surface. Profiles can share behavior without shipping identical code. The graphical desktop is optional. QEMU provides the virtual hardware for these experiments.

Full 面向通用计算，Edge 面向资源受限节点，Micro 只保留精简协议与动作接口。各规格共享行为约束，按硬件裁剪实现。桌面可独立选择。本轮实验使用 QEMU 提供的虚拟硬件。

## Evidence and limits / 实验与边界

1. [Recovery / 恢复](../spec/adr/ADR-054-recovery.md) — Two slots separate preparation from publication. In eight Full boots, forced stops on opposite sides of publication returned generation 1 and generation 2. A separate volume retained a completed result at generation 3. An uncertain outcome consumes authorization and blocks automatic replay. / 双槽隔离准备和发布。八次 Full 启动中，两次强制终止分别恢复第 1 代和第 2 代。另一块卷保留第 3 代完成结果。未决任务已消耗授权，禁止自动重放。
2. [Coordination / 协同](https://github.com/JayM0826/PAOS/issues/455) — A distinct regression observed 21 boots and 20 restarts. A separate reconnect trial completed two tasks. The Full recovery experiment does not extend to Edge or Micro. / 独立回归完成 21 次启动、20 次重启。另一次重连实验完成两项任务。Full 的恢复实验未覆盖 Edge 和 Micro。
3. [Inference / 推理](../distribution/unified/ALPHA.md) — In one trial a host provided a credential and forwarded encrypted traffic. Qwen3.7-Plus classified a public question. Full checked its own temporary storage. No general Internet access was demonstrated. / 一次实验由主机提供凭据并转发加密流量。Qwen3.7-Plus 对公开问题分类，Full 自行检查临时存储。该实验未验证通用互联网接入。

## Independent replication / 独立复验

Use a normal Linux account and [build the virtual profiles](../distribution/unified/BUILD.md). Follow the [recovery procedure](../distribution/unified/RECOVERY-240.md) with a fresh synthetic volume. Compare state before and after each stop. Keep unfinished outcomes and never resubmit the original task. Share only redacted observations, commit, emulator version and reproduction steps.

使用 Linux 普通账户按构建说明准备虚拟规格，用全新合成卷执行恢复流程，比较每次中止前后的状态。保留未决结果，不重放原任务。反馈仅包含脱敏观察、提交号、仿真器版本和复验步骤。

Open questions include durable device authentication, ordinary user files, independent app isolation, physical power loss and recovery after a whole-volume rollback. No formal CTS pass is claimed. The [concept film](../assets/film/lakeside.mp4) illustrates the longer-term goal.

长期设备认证、通用用户文件、独立应用隔离、实机掉电及整卷回滚恢复仍需验证。当前未宣称通过正式 CTS。[概念片](../assets/film/lakeside.mp4)展示长期愿景。
