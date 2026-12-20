# ADR-036 · Recover one approved task after a cold boot / 冷启动后取回一次已确认任务的结果

2026-12-20 · [Batches 56–60 / 第 56–60 批](../../management/INTEGRATION-46-65.md) · [Guest network / 来宾组网](ADR-034-guest-network.md) · [Inference / 推理](ADR-035-online-inference.md)

Scope / 适用范围 · Isolated QEMU experiment / 隔离仿真实验 · G1/G2/G3/G4/G6 · REQ-014/019/024/030/031/038/045/099/100/102.

## Why integrate here? / 为什么要在镜像内集成？

[Fabric](../../distribution/fabric/RUN.md) completed a fixed memory check in RAM. The [host pilot](../../distribution/inference/BRIDGE.md) exercised inference and the approval boundary separately. Running the decision on the host would leave the booted service untested. Saving a screenshot would lose the original task identity, grant state and cost.

[来宾组网实验](../../distribution/fabric/RUN.md)在内存中完成固定检查。[宿主试验](../../distribution/inference/BRIDGE.md)单独验证推理与授权边界。若决策仍由宿主执行，就无法验证启动后的系统服务。若仅保存截图，任务归属、授权状态和费用都无法核对。

## Decision / 决策

1. **Keep the existing boot paths.** Add an opt-in assistant build to the PC image builder. Desktop, Server and Edge boot the same read-only UEFI image with different roles. The Cortex-M3 boots [separate firmware](../../distribution/indicator/). The host prepares disposable media and enrollment, sends test keystrokes, controls power and observes output. Guest services own the task.
2. **Ask before acting.** Accept only `compare device memory` and `show memory usage` via the emulated USB keyboard. Enter opens a separate confirmation screen. A fresh `y` approves this task only. Discard earlier input. A label, discovery announcement or saved receipt cannot approve another task.
3. **Run the approved classifier path inside Desktop.** Bind one task to the temporary enrollment and record its start before execution. Declare the required classification and use the batch 55 evaluation, selector and ledger against a loopback HTTPS fixture. The configured `online-first` policy reaches only that fixture. Send only public evaluation prompts and the approved question. Require the `system` label. Six evaluations and one query cost 350 simulated micro-USD from a cap of 1,000. Neither the readings nor device identities go to the classifier.
4. **Compare current readings.** Recheck the grant and authenticate each peer action. Compare available KiB from Desktop, Edge and Server, breaking ties in that order. Recommend the node with the most available memory. Separately classify Edge as `LOW` below 20% available and `NORMAL` otherwise. Edge sends only the task number and classification to Micro and checks the acknowledgment. The recommendation moves no workload.
5. **Commit before display.** Use only a dedicated 32 MiB ext4 virtual state drive prepared by the host. Verify its identity before mounting. Never choose a disk by enumeration order or format one in the guest. The final task record closes the execution grant and binds the receipt to the enrollment. Check the separate SQLite budget ledger at commit and recovery. A pending task, mismatched owner, inconsistent budget or missing receipt must not cause a retry or a success display.
6. **Restore without execution.** Exercise normal shutdown and a forced emulator stop after commit but before the result frame. Cold boot Desktop alone with the original state drive. Match the enrollment by the public lab CA certificate digest. This identifies the group in the trusted experiment without authenticating a person. Show the recorded recommendation and budget without networking, model calls, new readings, Micro commands or a new grant. Check that prior execution authority stays revoked.

1. **保留原有启动路径。** PC 构建器新增显式选择的助理镜像。桌面、服务器和边缘节点从同一只读 UEFI 镜像按不同角色启动。Cortex-M3 运行[独立固件](../../distribution/indicator/)。宿主准备临时介质和登记材料，注入测试按键，控制电源并观察输出。任务由来宾服务负责。
2. **先确认再执行。** 仿真 USB 键盘仅接受 `compare device memory` 和 `show memory usage`。回车进入独立确认界面，丢弃先前输入，之后新按下的 `y` 只批准当前任务。分类标签、发现通告或已存回执均不能批准新任务。
3. **桌面来宾内执行获准的分类路径。** 单次任务绑定本轮临时登记，执行前先记录开始状态。声明必需的分类能力，在回环 HTTPS 测试服务上使用第 55 批的评测器、选择器和账本。显式配置的 `online-first` 策略仅可访问该测试服务。只发送公开评测样本和已确认问题，要求返回 `system`。六次评测和一次查询从 1,000 微美元上限中模拟扣减 350。设备读数与身份不传入分类器。
4. **比较实时读数。** 逐次检查授权并认证对端。按可用 KiB 推荐内存最多的节点，同值依次选桌面、边缘、服务器。另对 Edge 的可用比例分级，低于 20% 为 `LOW`，其余为 `NORMAL`。Edge 仅向 Micro 发送任务号和分级并核验回执。推荐不会迁移工作负载。
5. **先提交再展示。** 仅使用宿主准备的 32 MiB 专用 ext4 虚拟状态盘。挂载前核验身份，禁止按枚举顺序选盘或在来宾内格式化。最终任务记录关闭执行授权并将回执绑定到本轮登记。提交和恢复时均核对独立 SQLite 费用账本。任务未决、归属不符、账目矛盾或缺少回执时，禁止重试或显示成功。
6. **只恢复结果。** 分别验证正常关机和提交后、首个结果画面前强制中止仿真器。用原状态盘单独冷启桌面。通过实验 CA 公开证书的摘要匹配本轮设备组，此检查不认证个人身份。显示已存推荐和预算，不联网、不调用模型、不重新采样、不向 Micro 发送命令，也不新增授权。核实之前的执行权仍已撤销。

## Limits and rollback / 边界与回退

The operator, emulator and guest services are trusted. The enrollment identifies a disposable group. The host keeps the ext4 volume in an anonymous memory file for the two boots. It disappears when the last descriptor closes. The two databases have separate commit boundaries. Stop on ambiguity and retain diagnostic evidence. The cut exercises completed-record recovery only. It cannot establish physical power-loss durability, recovery of unfinished work, distributed synchronization or real model quality. Long-term identities, production storage and PC hardware acceptance remain open.

信任操作者、仿真器和来宾服务。登记仅标识临时设备组。两次启动之间，宿主用匿名内存文件维持 ext4 卷，最后一个描述符关闭后该卷即消失。两份数据库独立提交，状态存疑时停止并保留诊断证据。中止场景仅验证已完成记录的恢复，无法证明实物掉电可靠性、未完成任务恢复、分布式同步或真实模型质量。长期身份、生产存储及 PC 实机验收仍待完成。

To roll back, stop the optional build and retain its private evidence separately. Use the original offline PC or isolated Fabric build without the assistant state drive. Never import its grants or ledger into another run.

回退时停用可选助理构建，单独保留其私有证据。原离线 PC 或隔离 Fabric 构建无需挂载助理状态盘。不得将本轮授权或账本导入其他会话。
