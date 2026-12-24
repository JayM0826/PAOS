# ADR-057 · A document task in one boot / 同次启动内的文档任务

[Plan / 计划](../../management/PLAN-261-270.md) · [Previous decision / 前次决策](ADR-056-document-task.md) · [Reproduce / 复验](../../distribution/unified/RESIDENT-270.md)

## Decision / 决策

Opt into `PAOS-AI-270` with a fresh 1 MiB disk identified as `paos-ai-270`. Reuse the [document journal](ADR-056-document-task.md). The guest alone writes it. A dedicated worker thread stays alive for the desktop session. The desktop waits for each operation, including network I/O. This serializes the grant, dispatch and local action. A stalled request can delay input. The thread shares the desktop process and its privileges.

显式启用 `PAOS-AI-270`，使用标识为 `paos-ai-270` 的全新 1 MiB 磁盘。沿用[文档日志](ADR-056-document-task.md)，仅来宾写入。专用工作线程在桌面会话期间常驻。桌面等待每项操作完成，包括网络读写。这样授权、派发和本地操作串行进行，请求阻塞时输入可能延迟。线程与桌面共用进程和权限。

The desktop grants one classification of the literal public `root/demo` text `show memory`. The service commits the queue and then consumes the attempt before network access. In this same interaction the guest validates TLS and the approved certificate digest, constructs the request, checks the response and saves the classification. Only `system` permits the next explicit local action. Core admits the memory query and the guest saves its checked result. No model text runs as code.

桌面仅授权一次分类，内容限于 `root/demo` 的固定公开文本 `show memory`。服务先提交队列，再于联网前持久扣减次数。在这次交互内，来宾验证 TLS 及批准的证书摘要、构造请求、核对回复并保存分类。仅 `system` 允许用户下一步显式发起本地操作。Core 准入内存查询，来宾保存核验后的结果。模型文本不能作为代码执行。

## Trust and recovery / 信任与恢复

The lab supplies restricted virtual networking. A private control channel delivers configuration and a volatile credential on demand. Trust the host and local channel. The relay transports TLS bytes. For the separate online trial only, target Paratera at `https://llmapi.paratera.com/v1/chat/completions` with `Qwen3.7-Plus`, one fixed classification instruction and at most 32 output tokens. Do not put credentials into images, command lines, disk state, reports or logs. An output limit does not determine the charge.

台架提供受限虚拟网络，私有控制通道按需提供配置和临时驻留内存的凭据。宿主及本地通道须可信。转发器传输 TLS 字节。单独线上试验仅访问并行科技 `https://llmapi.paratera.com/v1/chat/completions` 的 `Qwen3.7-Plus`，使用固定分类指令，最多输出 32 个令牌。凭据不得进入镜像、命令行、磁盘状态、报告或日志。输出上限不能确定费用。

Do not dispatch recovered queue entries. Preserve unresolved states without retry. Revocation before dispatch stops the request. After classification it can block execution but cannot withdraw data already sent. Retain the trusted exclusive disk assumption and the limits on rollback and cloning. To revert, power off, detach this disk and restore the original profile with its own disk. No migration, automatic upgrade or credential provisioning on hardware is implied.

不派发恢复出的队列项。未决状态保留，不重试。派发前撤权可以阻止请求，分类后撤权可以阻止执行，无法撤回已发送的数据。继续假设磁盘可信且独占，无法防止回滚和克隆。回退时先关机、卸下本盘，再用原有启动配置和配套盘。此方案不涉及迁移、自动升级或实机凭据配置。
