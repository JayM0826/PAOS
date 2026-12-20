# ADR-034 · Put the task in the booted system / 让启动后的系统执行协同任务

2026-12-20 · [46–50](../../management/INTEGRATION-46-65.md) · [implementation / 实现](../../distribution/fabric/README.md) · [ADR-032](ADR-032-ui-independence.md) · [ADR-033](ADR-033-lab-gateways.md)

Accepted for isolated emulation only / 仅采纳为隔离仿真决策 · G1/G2/G3/G5/G6 · REQ-004/006/009/022–024/091–093/097–098/102.

## Context / 背景

The earlier lab authenticates local gateways and chooses between two servers on the host. PC Live already assembles a UEFI disk. Running the gateway in a desktop panel would tie policy to the UI. Putting the same identity on every disk would clone authority. Preserve the existing offline PC, trimmed builds and selection tests as independent regressions.

此前由宿主认证本地网关，在两台服务器间选路。PC Live 已能组装 UEFI 磁盘。把网关放入桌面会导致策略依赖界面，把身份写进共用镜像会复制权限。保留离线 PC、裁剪构建和双服务器选路原有回归。

## Decision / 决策

1. Reuse the boot chain with an explicit lab option. One immutable USB image enters a common service under UID 1101. A role selects services and local hardware. Full Desktop uses a replaceable renderer, Full Server checks the local CLI intent and available memory, Edge reads its own memory and owns the emulator UART. The Cortex-M3 boots its own existing firmware. Sharing the disk carries unused components on headless guests. Keep separate trimmed builds.
2. The operator approves this disposable group before boot. QEMU supplies separate ephemeral credentials and an approved role graph. Each guest authenticates its direct peer via standard TLS 1.3 with chain, exact name and certificate pin checks. UDP discovery and static IPs provide candidates only. The two remote roles accept only Desktop. No network enrollment, host application relay or LAN uplink.
3. Scope each invocation to this fresh enrollment, one RAM session, task 1 and the next permitted operation. Bound lifetime, frames and resources. Check discovery freshness and grants at dispatch. Probe before sampling. Reconnect only before the work. Consume each attempt before sending or acting. Do not retry an uncertain delivery. Independently recompute the result before showing it. Exercise terminal local revocation at both ends of the server link after use.
4. Keep the lab wire private. It cannot represent general PAOS transactions, leases or persistent revocation. No external actions beyond simulated status. The host, firmware, guest OS, service, built-in CLI and renderer are trusted. The panel exits between frames and shares the service account. Neither application sandboxing nor remote attestation is established. The test orchestrator controls power, link state and capture. It cannot be treated as an untrusted hypervisor.

1. 显式选择实验构建，复用原有启动链。共用只读 U 盘镜像以 UID 1101 进入统一服务。角色选择服务和本地硬件。Full 桌面使用可替换的显示进程，Full 服务器核验本地 CLI 意图与可用内存，Edge 读取自身内存并独占仿真串口，Cortex-M3 独立启动已有固件。共用盘含无屏来宾不使用的组件，另保留独立裁剪构建。
2. 操作者在启动前批准本轮临时设备组。QEMU 分别注入短期凭据和允许通信的角色关系。来宾直接使用标准 TLS 1.3 核验信任链、精确名称与证书指纹。UDP 发现与静态 IP 只提供候选。两个远端角色只接受桌面。不开放网络登记，宿主不转发业务，不接入外部局域网。
3. 授权限定为本轮登记、一次内存会话、任务 1 和下一项获准操作。限制会话时长、帧尺寸和资源。派发时检查发现有效期与授权。采样前先探测，重连测试放在派发前。发送或执行前先占用次数，交付不明时禁止重试，显示前独立复算结果。服务器链路两端使用后分别执行本地撤权并验证拒绝。
4. 实验协议仅供内部使用，不覆盖通用事务、租约或持久撤权。只改变仿真指示状态。信任宿主、固件、来宾系统、服务、内建 CLI 与显示进程。面板在两帧之间退出，与服务共用账号，未证明应用沙箱或远程证明能力。实验工具控制启动、链路和取证，假定虚拟化环境可信。

## Migration and reversal / 迁移与回退

No change to the canonical wire, stored data, grants or CTS verdicts. Fresh enrollment per launch prevents importing a previous run as authority. An interrupted run cannot reconcile effects after a restart. Discard the disposable session and return to the offline build without the option. Future real enrollment, persistence, arbitrary devices and model inference require separate evidence and review.

正式协议、持久数据、授权与 CTS 状态均不变。每轮重新登记，旧记录不能恢复授权。中断后无法跨重启对账。丢弃临时会话，移除构建选项即可返回离线构建。真实设备配对、持久化、任意设备接入及模型推理须另行评审验收。
