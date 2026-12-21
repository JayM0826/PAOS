# ADR-044 · Unified profiles and external state / 统一规格与外置状态

2026-12-21 · Accepted for v0.7 Alpha lab / 实验决策 · [Plan / 计划](../../management/INTEGRATION-96-100.md)

## Decision / 决策

Build Full, Edge and Micro together from checked components. The profile chooses the boot role. Full starts an offline RAM console when no virtual state device is present. The persistent path uses the same Full image with an explicitly prepared external ext4 volume. Edge has its own trimmed image and no GUI. Neither role reads identity, tasks or configuration via firmware injection. Firmware negotiation gates Micro output. The new profile does not replace earlier images in place.

在同一份组件注册表中构建 Full、Edge、Micro，构建规格确定角色。没有虚拟状态设备时，Full 启动离线内存桌面。同一 Full 镜像也能使用明确配发的外置 ext4 卷进入持久运行模式。Edge 使用裁剪后的无图形镜像。引导不通过固件注入身份、任务或配置。Micro 经能力协商才接收指示命令。原有镜像保留作回归，旧卷不就地转换。

Use the existing Rust Core as the owner of durable claims, task limits, ordered receipts and identity bindings. PID 1 checks the volume and starts a restricted session. The session controls service startup order, optional worker recovery and shutdown. A lost display blocks a new interactive dispatch. An expired classifier must be re-evaluated before a new claim. The local model fixture is isolated. No production credentials enter a build. Normal online inference requires transfer consent and funds. Local deployment also requires eligible hardware and explicit choice.

Rust Core 负责持久领取、任务额度、顺序回执及身份绑定。初始进程核验状态卷并启动受限会话，后者控制服务启动顺序、可选进程恢复和关机。显示不可用时阻断新的交互派发。分类器必须在领取下一项任务前完成所需复评。模型联验使用隔离替身，构建不携带生产凭据。常规线上推理须外发许可及预算，本地部署还须硬件达标和显式选择。

## Recovery and threat boundary / 恢复与信任边界

Provision a pair once in a trusted private Linux directory. Each device holds its own short-lived leaf key in plaintext. Require matching pins and fresh mutual authentication on the isolated link. A discovery advertisement grants no authority. Pair membership is provisioned in advance, and the operator separately confirms recurring comparisons. Edge can monitor local memory during absence. Micro has a dedicated trusted serial link and volatile state. It has no independent network identity.

可信 Linux 私有目录一次配发卷对，设备分别明文持有短期叶密钥。隔离链路须核验固定凭据并重新双向认证。通告不授予权限。成员预先登记，操作者另行确认重复比较。断联时 Edge 可自主检查本机内存。Micro 使用受信的专用串口及易失状态，没有独立网络身份。

Before QEMU writes either image the test harness syncs a pending marker. Clear it only after both guests stop, both volumes pass offline checks, report contents agree with Core outcomes and a new checkpoint is durable. The report and Core transactions are separate. Missing reports, interrupted writes or changed credentials block reuse. Never retry or erase a pending session automatically. This does not defend against rollback of the whole private directory or compromised host administrators. Physical power loss, installations, general file management, remote notifications and multi-user separation remain unverified.

QEMU 写入前，联验程序先同步未决标记。双端停机、两卷离线检查通过、用户报告与核心结果一致且新检查点持久化后才能清除。报告和核心分两次提交。报告缺失、写入中断或凭据变化阻断复用。禁止自动重试或擦除未决会话。此机制不抵抗整个私有目录回滚或恶意宿主管理员。物理掉电、安装、通用文件管理、远程通知与多用户隔离仍待验。
