# ADR-058 · Supervised classification / 受监管的分类进程

[Plan / 计划](../../management/PLAN-271-280.md) · [Previous decision / 前次决策](ADR-057-resident-task.md) · [Reproduce / 复验](../../distribution/unified/ASYNC-280.md)

## Decision / 决策

In [270](ADR-057-resident-task.md) the desktop waited for a worker thread to finish HTTPS. For `PAOS-AI-280`, keep policy, the journal and Core calls in the desktop process. Run each approved classification in a disposable guest process. The supervisor can terminate and reap that process without restarting the desktop. The service is available throughout the desktop session. A fresh child handles only one request.

[第 270 批](ADR-057-resident-task.md)的桌面等待工作线程完成 HTTPS 请求。`PAOS-AI-280` 由桌面进程管理策略、日志和 Core 调用。每次获准的分类在来宾内单独启动一次性进程。监管方可终止并回收该进程，无需重启桌面。服务随桌面会话常驻，子进程仅处理一次请求。

Use a fresh 1 MiB journal on `paos-ai-280`. Bind the action to the volume identity and digest of the approved `root/demo` text. Validate that binding on recovery. Keep older profiles separate. There is no in-place migration. The trusted lab must prevent disk replacement, cloning or rollback.

在 `paos-ai-280` 上新建 1 MiB 日志盘。将操作与卷标识、获准的 `root/demo` 正文摘要绑定，恢复时复核。旧模式保持独立，不做原地迁移。可信台架须防止换盘、克隆或回滚。

## Request boundary / 请求边界

The local [phrase list](../../distribution/unified/doc_task.py) selects total, available or used memory. The child receives a fixed start signal. Only the fixed public sample `show memory` and classification instruction may leave the guest as model input. The child accepts only `system` and bounded usage. Its reply pipe carries a protocol tag and two token counts. Model text cannot select the action, authorize access or supply executable code. The user confirms Core execution separately.

本地[短语表](../../distribution/unified/doc_task.py)选择总内存、可用内存或已用内存。子进程接收固定启动信号，模型输入仅限公开样本 `show memory` 和固定分类指令。子进程仅接受 `system` 与范围内用量，回复管道只传协议标记和两项令牌数。模型文本不能选择操作、授权或提供可执行代码。Core 执行另由用户确认。

Commit the consumed attempt before launching the child. Allow one request and at most 32 output tokens. After TLS chain, hostname and certificate pin checks, permit a single credential release for Paratera `llmapi.paratera.com` and `Qwen3.7-Plus`. Check expiry before and after retrieval. Revocation ends local release authority. It cannot invalidate a provider key already issued. Keep credentials out of the desktop IPC, disk, logs and images.

启动子进程前先持久化已扣减的次数。限一次请求、最多输出 32 个令牌。核验 TLS 证书链、主机名和证书指纹后，仅允许向并行科技 `llmapi.paratera.com` 的 `Qwen3.7-Plus` 请求供应一次凭据。领取前后检查有效期。撤销终止本地供应权限，无法使已签发的服务商密钥失效。桌面进程间消息、磁盘、日志和镜像不得包含凭据。

## Failure and limits / 故障与限制

`pending` is a transient display over durable `uncertain`. P inspects the child result. Leaving the panel does not consume a result. Cancellation, timeout, malformed output or child failure cannot refund or retransmit an attempt. Preserve an unresolved journal for reconciliation. Record `executing` before the Core action. Do not repeat an interrupted action or an already saved result.

`pending` 是持久状态 `uncertain` 上的临时显示。按 P 检查子进程结果，离开面板不会领取结果。取消、超时、异常输出或子进程失败均不退还次数、不重发。未决日志保留备查。Core 操作前先记录 `executing`，中断或已保存的操作均不得重复执行。

The trusted child shares the desktop UID. Process separation bounds the classifier lifetime and limits inherited handles. It does not isolate hostile code. An operator provides restricted network forwarding and a private local credential channel. There is no persistent secret vault, general natural language interpreter or production key custody claim.

可信子进程与桌面共用用户标识。进程分离限制分类器存活时间和继承的句柄，无法隔离恶意代码。操作者提供受限转发及私有本地凭据通道。此方案不含持久密钥库和通用自然语言解释器，尚未验证生产级密钥托管。
