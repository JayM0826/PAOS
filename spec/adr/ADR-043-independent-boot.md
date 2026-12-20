# ADR-043 · Independent boot and durable state / 独立启动与持久状态

2026-12-20 · Accepted for the v0.6 Alpha lab / v0.6 Alpha 实验决策 · [91–95](../../management/INTEGRATION-91-95.md)

## Decision / 决策

A PC must reach a useful local session without a development host, a peer, an account or network access. The optional standalone build boots the same Linux and Rust Core stack as the lab, with a local operator, scoped grants and receipts in RAM. An initial system reading is visible before input. Only a fresh Enter authorizes a new task. Missing input leaves a read-only display. A failed Core blocks further measurement. Poweroff remains an operator action. The panel consumes state and carries no scheduling authority.

普通电脑必须能在没有开发宿主、对端、账号或网络的情况下进入可操作的会话。独立构建复用实验版的 Linux 和 Rust Core，操作者、单次授权和回执都在内存中。输入前仅展示开机读数。每次新按回车才发起一次任务，无键盘时只读。核心故障阻止继续测量，用户仍可请求关机。面板只展示状态，无权调度。

Persistent enrollment is a separate opt-in experiment. Desktop and Edge keep distinct leaf credentials, identity bindings and ext4 stores. Pin executable media, lock the pair, check both copies, durably mark uncertainty **before** launch and publish only after both shutdown and evidence checks. The inspector opens copies without mounting them and compares the two Core histories. Conflicting or uncertain evidence requires reconciliation. Never format, retry an effect or silently restore an earlier generation.

持久登记单独启用。Desktop 与 Edge 各自持有叶凭据、身份绑定及 ext4 卷。固定启动制品摘要，锁定卷对并检查两份副本，在启动**之前**持久写入未决标志。双方关机并通过证据核查后才能发布。离线检查器免挂载读取副本，对照两端核心历史。冲突或未决须对账，禁止格式化、重放效果或静默回退代次。

Online inference remains normal under transfer consent and budget. Local inference requires suitable hardware and an explicit choice. The signed, pinned Codex CLI runs only on an opted-in development machine. A model can propose a route in the fixed test. Only deterministic PAOS policy decides what may run. No credential, account adapter or test result enters the boot image. Quota observations cannot authorize spending or establish a provider price.

常规推理仍走线上，受外发许可和预算约束。本地推理要求硬件达标且显式选择。限定版本及摘要的 Codex CLI 仅在获准的开发机运行。固定测试中模型只建议路线，实际执行权限由 PAOS 确定性策略决定。启动镜像不携带账号凭据、联验适配器或测试结果。额度观测不能授权消费，也不能推导服务商收费。

## Consequences / 影响

The independent PC image forgets its session on shutdown. The private lab assumes a trusted Linux host with owner-only files, short-lived certificates and stable storage. It cannot resist a malicious owner rolling back both volumes and metadata. The Pi and ESP probes do not join the paired session. Physical boot, hardware key custody, power cuts, unattended upgrades and an installed system remain open.

独立 PC 镜像关机后清空会话。私有实验依赖可信 Linux 宿主、仅属主可访问的文件、短期证书及稳定存储，不能防御属主恶意同时回滚两卷与元数据。树莓派和 ESP 探针尚未加入该会话。实机启动、硬件密钥托管、断电、无人值守升级及安装态系统仍待验证。
