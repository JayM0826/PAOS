# ADR-056 · One approved document task / 一次获准的文档任务

[Plan / 计划](../../management/PLAN-251-260.md) · [Shared volume / 共享卷](ADR-055-shared-volume.md) · [Service / 服务](../../distribution/unified/doc_task.py) · [Results / 实测](../../PROGRESS.md)

## Decision / 决策

Extend the shared snapshot with an `ai` record only in `PAOS-AI-260`. A trusted operator supplies a fresh dedicated 1 MiB disk, the reviewed Meter inputs and one writer at a time. The guest owns the disk while booted. The operator takes exclusive control only after shutdown. This keeps provider credentials outside the image and avoids a second source of truth for document content. The tradeoff is an operator handoff and another boot before execution. To return to `PAOS-SHARED-250`, detach the new volume and use the original matching volume. No in-place migration or downgrade.

仅在 `PAOS-AI-260` 为共享快照增加 `ai` 记录。可信操作员提供新的专用 1 MiB 磁盘和经审核的 Meter 输入，确保同一时间仅有一个写入方。运行期间由来宾独占磁盘，关机后才交给操作员独占。这样可让服务凭据留在镜像外，文档内容也只维护一份。代价是需要操作员交接，执行前还需再次启动。回到 `PAOS-SHARED-250` 时卸下新卷，使用原有匹配卷。无原地迁移或降级。

## Authority and budget / 授权与预算

Approval locks `root/demo` to the exact public text `show memory`, its SHA-256 digest and the current journal identity. The sample stays locked even after revocation or completion. F9 grants remain independent. Only the fixed classification instruction and sample may be sent for inference. The public replay uses an isolated reply. The live operator path requires separate authority for Paratera at `https://llmapi.paratera.com/v1` and the exact model `Qwen3.7-Plus`. Keep credentials out of the journal, logs and test artifacts.

批准后，`root/demo` 绑定准确公开文本 `show memory`、其 SHA-256 摘要及当前日志标识。撤销或完成后样本仍锁定。F9 授权保持独立。仅可将固定分类指令和样本用于外发推理。公开复现采用隔离回复。线上路径须另获授权，由操作员使用并行科技 `https://llmapi.paratera.com/v1` 和准确模型名 `Qwen3.7-Plus`。凭据不得进入日志盘、运行日志或测试产物。

Allow one request with at most 32 output tokens. Accept only the label `system`, 1–4096 reported input tokens and 1–32 reported output tokens. These response checks cannot enforce a monetary ceiling. Record unverified charges as unknown. Never treat a queued request, a model label or these instructions as external spending authority.

限一次请求，最多输出 32 个令牌。只接受 `system` 标签和报告的 1–4096 个输入、1–32 个输出令牌。回复校验无法保证金额上限。未经核实的费用记为未知。队列请求、模型标签及本文均不授予外部支出权限。

## Recovery / 恢复

| Task step / 任务步序 | Required behavior / 必须行为 |
|---|---|
| 1 · `approved` | G approves one fixed task. B tests a zero-call budget and must leave an empty record empty. / G 批准一次固定任务。B 测试零次预算，空记录须保持为空。 |
| 2 · `queued` | R queues the approved task. No network work on boot. / R 将已批准的任务入队，启动时不调用网络。 |
| 3 · `uncertain` | Publish before contacting the classifier. After failure the request may already have reached the provider. Stop and inspect separately. / 联系分类器前先发布。故障后请求可能已经送达，停止并单独核查。 |
| 4 · `classified` | Commit the validated label and usage. Wait for another explicit R. / 提交核验后的标签及用量，等待再次显式按 R。 |
| 5 · `executing` | Publish before invoking the guest Core session. If interrupted, leave the outcome unresolved. / 调用来宾 Core 会话前发布。中断时保留未决状态。 |
| 6 · `done` | Persist available memory in MiB after the guest checks the Core receipt. The complete receipt stays with the invocation. / 来宾核验 Core 回执后持久化可用内存读数（MiB）。完整回执仅属于该次调用。 |
| `revoked` | X stops an approved, queued or classified task. Revoking after classification retains usage and cannot undo transmission. / X 停止已批准、入队或已分类任务。分类后撤销保留用量，无法撤回已发送的数据。 |

Task steps advance separately from the shared journal generation. Never automatically retry an unresolved effect. Keep the disk for inspection. A new test requires a fresh volume and its own approval. The operator must prevent competing writers and rollback. This experiment provides no authenticated disk, billing reconciliation, distributed exactly-once guarantee or general access to user files.

任务步序与共享日志代次分别推进。未决操作不可自动重试，须保留磁盘供核查。新试验需要新卷和独立批准。操作员须防止并发写入与回滚。实验不提供磁盘认证、账单对账、分布式恰好一次保证或通用用户文件访问权。
