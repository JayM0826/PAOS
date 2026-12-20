# ADR-042 · Resident system prototype / 常驻系统原型

2026-12-20 · v0.6 Alpha · [86–90](../../management/INTEGRATION-86-90.md) · [Distribution / 发行构建](../../distribution/resident/README.md)

## Decision / 决策

Keep the existing PC boot chain and the Rust Core protocol. Add a separate build selection for one immutable USB image with two boot roles. Full owns input, supervision and a replaceable framebuffer process. Edge runs without a window system. Micro uses the existing Cortex-M3 board support and a repeated event loop. A profile describes runtime responsibilities. This UEFI fixture uses x86-64 for both large roles so boot and recovery share a single artifact. The independent [x86-64 to ARM64 link](../../distribution/link/README.md) covers architecture diversity separately.

沿用 PC 启动链与 Rust Core 协议，以单独的构建选项生成一份不可变 U 盘镜像，支持两个启动角色。Full 负责输入、监管和可替换的帧缓冲显示进程。Edge 无需窗口系统。Micro 复用 Cortex-M3 板级支持并持续处理事件。运行规格描述职责。本次两个 UEFI 角色都采用 x86-64，以便用同一产物验证启动与恢复。跨架构通信继续由 x86-64 与 ARM64 独立联验覆盖。

## Ownership and recovery / 状态归属与恢复

* Each Linux role owns a private state volume and an independent Core process. The PID 1 script checks the volume and consumes the initialization marker once. The local generation can change without reissuing TLS certificates. The enrolled certificate set binds the ledger. Local rotation clears permission and preserves charged work.
* Full reads the USB keyboard. The renderer receives bounded snapshots. Only fresh confirmation on a displayed grant can authorize the declared operation. The renderer, model and discovery beacon cannot grant access. The renderer and controller share a trusted guest UID. Process separation alone does not isolate malicious code.
* Require fresh peer discovery at connection time, mutual authentication, local grants and a ledger claim before effects. A dropped outcome blocks new dispatch until reconciliation. There is no distributed atomic commit or automatic replay. A private UART carries session and sequence checks to Micro. Its acknowledgment is evidence of simulated indicator state only.
* Normal inference uses a permitted online target. The prototype has one declared operation and a loopback HTTPS substitute. An inference reservation cannot grant device permission. Task credits persist across guest restarts. The simulated model account lasts for a single desktop boot, including worker replacements. Hardware eligibility and explicit selection remain mandatory for local deployment.

每个 Linux 角色独占状态卷与 Core 进程。初始进程核验状态卷，首次建库后不可再次使用初始化标记。本机身份代次与 TLS 证书分别管理。账本绑定登记的证书集合。轮换本机标识会清除授权，保留已扣额度。

Full 直接读取 USB 键盘。显示进程只接收有界快照。授权页显示成功后，必须重新确认才能授权声明内的操作。界面、模型和设备通告都不能签发权限。显示和控制进程属于同一受信来宾账户，不提供恶意代码隔离。

连接时检查最新发现结果，再双向认证。产生效果前须通过双方授权并领取任务。回执不确定时阻断后续派发，等待核对。不提供分布式原子提交，不自动重放。Micro 专用串口检查会话与序号，回读仅证明模拟指示状态。

常规推理使用获准的线上服务。本原型仅声明一种操作，使用回环 HTTPS 替身。推理预留不授予设备权限。任务额度随来宾重启保留，模拟推理账户在桌面本次启动内有效，重启工作进程不会重置。部署本地模型仍须硬件达标且显式选择。

## Migration and rollback / 迁移与回退

The default PC image, one-shot Assistant, Link and interrupted task lab remain reproducible. Their stores have different enrollment and recovery semantics. Do not mount them as Resident state. Keep old demonstrations until an equivalent path has passed the same failure tests on its original targets. To roll back, omit the Resident selection and its disposable volumes. No Core format change or user data migration.

默认 PC 镜像、单次助理、Link 和中断任务实验保留复验。它们的登记与恢复语义不同，禁止将旧库作为常驻系统状态卷。在原目标上通过等效故障测试后再考虑淘汰旧实验。回退时停用常驻构建选项及其一次性实验卷。无需修改核心格式或迁移用户数据。
