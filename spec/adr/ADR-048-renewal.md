# ADR-048 · Saved notes and paired renewal / 便签留存与双端续期

2026-12-23 · v0.7 Alpha · [#324](https://github.com/JayM0826/PAOS/issues/324) · [121–130](../../management/ROAD-111-150.md) · [ADR-047](ADR-047-workspace.md) · [ADR-046](ADR-046-continuity.md)

## Decision / 决策

Extend the Full desktop in the private Linux lab. Separate the lifetime of a saved note from that of the certificates used to connect Desktop and Edge. Preserve the logical identity and task history when replacing both endpoints’ transport credentials. Keep storage, task approval, renewal and inference under separate controls.

在 Linux 私有台架扩展 Full 桌面。已存便签的生命周期独立于桌面端与边缘端通信证书的有效期。更换双方通信凭据时保留逻辑身份和任务历史。存储、任务授权、续期与推理分别控制。

## Explicit save / 主动保存

Without an admitted store, edits remain in memory. F6 saves only the focused slot. F7 disables or restores Notes within the workspace, preserving stored data. A [snapshot](../../distribution/unified/notestore.py) binds the three slots to the app, domain, enrollment and device. It is limited to 1,024 bytes. The checksum detects corruption. The private volume contains plaintext, so use synthetic text only. Keep note contents out of reports, serial output, approval prompts and inference.

没有准入存储时，编辑仅留在内存中。F6 只保存当前槽，F7 在工作区内停用或恢复便签，保留已存数据。三个槽的快照绑定应用、域、登记身份和设备，上限 1,024 字节。校验和用于检测损坏。私有卷内为明文，仅使用合成文字。禁止将正文写入报告、串口输出、授权提示或推理输入。

Write a private temporary file, sync it, verify the bytes, replace the snapshot and sync the directory. A failed preparation leaves the previous snapshot intact. Block access on invalid identity, leftover staging data or uncertain publication. Reopen and verify before reuse. The separate save and reopen trials use a revoked checkpoint. The interactive and showcase demos retain their terminal markers.

写入私有临时文件，同步并回读核验后替换快照，再同步目录。准备阶段失败时保留上一版。身份不符、暂存残留或发布结果不明时阻断访问，重新打开并核验后才可复用。独立的保存与重开试验通过已撤销任务授权的检查点衔接。交互与固定演示仍使用各自的终态标记机制。

## Stopped pair / 停机卷对

Under the session lock, [inspect](../../distribution/unified/renewal_consent.py) both pinned volumes and take the earliest expiry of the common CA and both leaves. Allow inspection of still-valid short windows while keeping launch admission unchanged. Require revoked desktop permission and explicit local confirmation of the exact request, including scope, build, devices, volume digests, nonce and UTC window. The deadline is the earlier of certificate expiry and 300 seconds after issue. Reject rollback, stale requests and changed bindings. The fingerprint identifies the request. Operator authentication remains a lab assumption.

持会话锁核验双卷摘要，以共同 CA 和两张叶证书中最早的到期时间为准。仍有效但余量不足时可检查，启动门槛不变。续期前须撤销桌面端任务授权，并由本机操作者明确确认指定请求，涵盖范围、构建、设备、卷摘要、随机值和 UTC 时间窗。截止时间取证书到期与签发后 300 秒中的较早者。拒绝时钟回退、过期请求和绑定变化。指纹仅标识请求，台架假定本机操作者可信。

[Stage](../../distribution/unified/renewal_stage.py) a full replacement pair, verify reciprocal pins and unchanged state, and bind new transport credentials to the original enrollment. [Publish](../../distribution/unified/cutover.py) a durable intent before moving directories. Keep the retired pair private. Block launch during an unresolved change or against a retired checkpoint. Offline recovery may advance only a verified layout. Reject ambiguous combinations. New connections must authenticate again. Local retirement cannot prevent restoration of an entire host backup or revoke credentials on other machines.

暂存完整替换卷对，核验相互固定的凭据摘要和留存状态，将新通信凭据绑定到原登记身份。移动目录前持久化切换意图，私有保留退役卷对。切换未决或检查点已退役时禁止启动。离线恢复仅可推进已核验的目录布局，拒绝有歧义的组合。新连接须重新认证。本地退役机制无法防止整机备份回滚，也无法撤销其他主机上的凭据。

## Consequences / 取舍

Keep the optional [trial service](../../distribution/inference/TRIAL_SERVICE.md) separate from the desktop. Preview is offline. Online inference remains the normal deployment choice. One public sample requires independent transfer and spending approval, with no automatic retry. Local inference remains optional on eligible hardware. This decision grants no live calls. Record restart, retired-peer rejection and Micro reconnect evidence separately in [PROGRESS](../../PROGRESS.md).

可选推理联验服务与桌面隔离，默认离线预览。常规部署仍优先线上推理。单条公开样本须另获外发与支出授权，禁止自动重试。硬件满足要求时可选本地推理。本决策不授权实际调用。重启、拒绝退役对端和 Micro 重连的实测证据另记入进展。
