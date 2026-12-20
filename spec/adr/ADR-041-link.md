# ADR-041 · Authenticate a read across two guest kernels / 双来宾内核间的认证读取

[81–85](../../management/INTEGRATION-81-85.md) · [Reproduce / 复验](../../distribution/link/README.md) · [Bench / 台架](../../hardware/bench/README.md) · [Prior delegation / 前序委托](ADR-040-autonomy.md)

## Boundary / 边界

A boot candidate, a device identity and an authorization answer three different questions. Can this image start on a board? Which peer holds the expected credential? What operation is permitted? A successful answer to one cannot substitute for the others.

启动候选、设备身份和授权分别回答三个问题。镜像能否在目标板启动？对端是否持有预期凭据？本次允许什么操作？三者分别验收。

## Decision / 决策

- Keep board recovery independent. The PC diagnostic runs without Linux block or network support. The Pi image builder requires separate board and vendor file pins. The ESP flash experiment persists a public token only. None can authorize a network peer.
- Keep a reusable private lab domain on the build host. A private authority signs distinct Full and Edge leaves. Export only the selected key, its certificate, the CA certificate and the peer certificate digest into a temporary role image. Read verified inputs from a pinned manifest. The enrollment host is trusted and retains both keys. This demonstrates offline provisioning across launches. It provides no hardware key custody.
- Use guest TCP and TLS 1.3 with mutual authentication. Restrict both directions by CA, certificate validity, role, exact name, usage and peer digest. Only the authorized client may request one fixed simulated reading. Edge sends application readiness after peer checks. A write request receives a denial before any Micro boot. The Cortex-M3 link remains a private UART with no independently authenticated Micro peer.
- Rebuild both role images after rotating Full. The updated Edge pin rejects the previous Full leaf. Revocation blocks further provisioning from the local domain. It does not terminate a live connection or invalidate a pair of old private snapshots. Reconcile a publication whose directory sync failed before any retry. Restoring a consistent old domain remains possible.

板级恢复路径独立。PC 诊断内核不启用 Linux 块设备与网络层。树莓派组装分别校验板级和厂商输入。ESP 闪存实验只保存公开标记。这些记录均不能赋予网络访问权。

可信构建机保存可重开的实验域，由私有 CA 分别签发 Full、Edge 叶证书。每次从固定摘要的构建输入生成私有镜像，只注入本端密钥与证书、CA 证书和对端叶证书摘要。配发端持有两套密钥，尚无硬件密钥托管。

来宾内运行 TCP 和双向认证 TLS 1.3。双方核对信任链、时间、角色、精确名称、用途及证书摘要。Edge 完成对端验证后通知就绪。授权客户端只可请求一次固定模拟读数，写请求在 Micro 启动前被拒绝。Cortex-M3 的私有串口仍依赖隔离环境，未独立认证 Micro。

轮换 Full 后重新生成双端镜像，更新过的 Edge 拒绝旧 Full。撤销会阻止从本地身份库继续配发，无法立即终止已连接会话或禁止整套旧镜像互通。若替换后目录同步失败，应先核查落盘状态再决定是否重试。整库同步回退仍未解决。

## Alternatives and migration / 取舍与迁移

Host TLS termination would leave the guest boundary untested. Reusing one private image would couple identity to a distributable artifact. Both are excluded. The experiment has no public listener, discovery service, general RPC, arbitrary command execution or payment path. It uses a fixed allowlist and no general-purpose Core grant. Keep the earlier signed journal and Rust Core checks as separate evidence. Reverting this change requires no Core database migration. Retire private snapshots separately.

宿主终止 TLS 无法验证来宾内的通信边界，共用私有镜像会把设备密钥绑定到交付制品，故此处不采用。实验不开放外部监听、通用 RPC、自动发现、任意指令或支付。固定白名单仅覆盖单项读取，未接入通用 Core 授权。此前的签名日志与 Rust Core 校验单独保留。回退无需迁移 Core 数据库，私有快照需另行退役。
