# ADR-035 · Choose an inference provider for a status query / 为状态查询选择推理服务

2026-12-20 · [Batches 51–55 / 第 51–55 批](../../management/INTEGRATION-46-65.md) · [ADR-029](ADR-029-intelligence.md) · [ADR-034](ADR-034-guest-network.md)

Scoped to the trusted host pilot / 限于可信宿主试验 · G3 · WP-031/033A/033B · REQ-031/094–099/102–105.

## Context / 背景

The booted system already checks a fixed memory intent. We want to compare a user-selected online service and an optional local implementation on the same task. Keep this pilot outside the Core and the boot image until the service interface, permissions and recovery have been reviewed. The result is one of `system`, `service`, `task` or `unknown`. A label grants no right to read status or act.

启动后的系统已能核验固定的内存查询意图。现在要让用户选定的线上服务和可选本地实现在同一任务上接受比较。服务接口、权限和恢复机制通过评审前，试验与核心及启动镜像分离。结果限于 `system`、`service`、`task` 或 `unknown`，标签不授予读取状态或执行动作的权限。

## Decision / 决策

1. **Select a policy explicitly.** REQ-098 rules out a system default that prefers the cloud. This trial applies online preference only within a chosen policy. Require an execution grant, destination-specific transfer approval and any applicable spending grant. With no eligible plan, stop. A provider key, discovery result or task label cannot substitute for consent.
2. **Constrain the online interface.** Use a configured OpenAI-compatible HTTPS Chat Completions endpoint and model. Keep the fixed instruction separate from the query. Validate the server, bound the request and response, and require a recognized label and token usage. Refuse redirects, proxies and automatic retries. Keep queries, raw replies and credentials out of reports and error messages.
3. **Admit local execution separately.** Require opt-in and current Linux CPU and memory measurements, including applicable control-group limits. Recheck before launching the trusted Rust CLI with `intent-hex` and the `context` profile. Hardware availability alone never enables local execution. The CLI is a CPU intent classifier. Loading arbitrary models, GPU support and inference on another personal device remain open.
4. **Measure the configured path.** Use the six public [status-v1 cases](../../crates/paos-cli/src/rating.rs), three per language. Recompute English, Chinese and overall integer accuracy. Bind reports to the configuration and revision. Reject mismatches and reports aged one hour or more. A trusted local evaluator supplies the observations. Confirm independent provenance, statistical lower bounds and broader task quality separately.
5. **Choose before dispatch.** Check availability, grants, required dimensions and worst-case cost before ranking. Under the selected policy, rank eligible online options before eligible local ones. Within each group compare expected cost, ceiling and ASCII configuration ID in order. Recheck the decision before starting work. Selection alone cannot authorize transfer, spending or inference.
6. **Account for uncertainty.** Reserve the ceiling in integer micro-USD against one invocation and binding in a dedicated SQLite ledger. Cancel a reservation only before start. Mark it started before dispatch. Settle once against validated usage within the ceiling. For an uncertain outcome keep the hold across restarts. Do not resend, switch providers or release funds before reconciliation. Local estimates cannot enforce a provider's invoice.

1. **显式选择策略。** REQ-098 禁止系统默认优先云端。本试验仅按明确选定的策略优先考虑线上服务。须有执行授权、针对目标的传输许可及适用的费用授权。没有合格方案就停止。服务密钥、发现结果和意图标签均不代表用户同意。
2. **限制线上接口。** 使用已配置的兼容 OpenAI 的 HTTPS Chat Completions 端点和模型。固定指令与查询内容分开，验证服务器，限制请求与响应，要求有效标签和令牌用量。拒绝重定向、代理和自动重试。报告及错误信息排除查询文本、原始回复和凭据。
3. **单独核准本机执行。** 须主动启用本机推理，实测 Linux 的处理器、内存及适用的控制组限制。启动受信 Rust CLI 前复查，使用 `intent-hex` 和 `context` 配置。仅满足硬件条件不会自动启用本地执行。CLI 用 CPU 做意图分类，任意模型加载、GPU 支持及个人域中其他设备的推理仍待实现。
4. **按配置测量。** 复用六个公开的 [status-v1 用例](../../crates/paos-cli/src/rating.rs)，中英文各三项，分别复算英文、中文和整体准确率，以整数百分比表示。报告绑定配置和修订版，拒绝错配及达到一小时的报告。观测来自受信本地评价器，独立来源认证、统计下界及更广泛任务的质量仍需另验。
5. **先选路再派发。** 排序前检查可用性、授权、各维要求与最坏费用。按所选策略先考虑合格线上方案，再考虑合格本机方案。组内依次按预期费用、上限和配置标识的 ASCII 顺序排列。执行前重查决定。选中不授予传输、付费或推理权限。
6. **保留未知结果。** 独立 SQLite 账本按调用和绑定关系预留费用上限，单位为整数微美元。仅在开始前允许取消预留。派发前登记已开始，按不超上限的有效用量结算一次。结果未知时跨重启保留预留额，对账前不得重发、切换服务商或释放额度。本地估算无法约束服务商实际账单。

## Dispatch contract / 派发约定

The default `economy` order compares eligible plans by cost without a location preference. Only `Policy.ranking = "online-first"` requests online preference. The target identity covers the endpoint, model, revision, token limits, rates, CLI path and prompt template revision. A changed identity requires renewed review. Fetch the selected online credential by configuration only. Local inference needs no provider key. Reload the registry, policy and time after reserving and before starting.

默认 `economy` 策略按费用比较合格方案，不偏好特定位置。只有显式设置 `Policy.ranking = "online-first"` 才请求线上优先。目标标识覆盖端点、模型、修订版、令牌限制、费率、CLI 路径和指令模板版本。标识改变须重新审核。仅按已选线上配置取用凭据，本机推理无需服务密钥。预留后、开始前重新读取登记信息、策略和时间。

Combine input and output costs at the configured rates per thousand tokens, then round up once to whole micro-USD. The runtime uses the ceiling as its conservative cost estimate. `DENIED` means this attempt sent nothing. `UNCERTAIN` requires checking the outcome or reservation, including a failed cancellation before start. `SETTLED` requires a validated label and charge. A duplicate request cannot clear an earlier hold.

按每千令牌的配置费率合并输入与输出费用，再统一向上取整至微美元。运行时保守地用上限估算费用。`DENIED` 表示本次尝试未发送，`UNCERTAIN` 表示结果或预留状态尚待核对，包括启动前取消预留失败的情形，`SETTLED` 要求标签与费用均通过核验。重复请求不能解除此前的预留。

## Evidence and rollback / 证据与回退

The isolated HTTPS fixture answers known prompts deterministically. It exercises the adapter and scheduler without an external provider. Record CPU runs separately with the hardware result. A live result requires a confirmed endpoint and model, authorized data, reviewed retention terms, pricing, a cost ceiling and a separate observed response. Report missing prerequisites and leave the live result unverified. No real charge or formal CTS verdict is part of the isolated test.

隔离 HTTPS 测试服务按固定规则回答已知问题，可在不调用外部服务的条件下验证接口和调度。CPU 实测与硬件检查结果单独记录。真实线上结果须有已确认的端点和模型、获准传输的数据、已审核的留存条款与定价、费用上限及单独观测到的回复。缺少前提时记录缺口，线上结果保持未验证。隔离测试不产生真实费用或正式 CTS 结论。

Requiring a local model on every device would exclude constrained hardware. Embedding an online endpoint in the image would couple the release to one provider. Instead, keep the host pilot optional. To roll back, stop new invocations, retain the ledger for reconciliation and continue using the existing offline image. Review device integration, external settlement and recovery separately before expanding scope.

强制所有设备配备本地模型会排除资源受限硬件。把线上端点写入镜像会将发行版绑定到单一服务商。因此保留可选宿主试验。回退时停止新调用，保留账本以便对账，继续使用现有离线镜像。扩大范围前另行审核设备集成、外部结算与恢复。
