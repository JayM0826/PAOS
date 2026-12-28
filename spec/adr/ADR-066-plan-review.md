# ADR-066 · Reviewing one suggested operation / 审核单步操作建议

[ADR-065](ADR-065-resource-discovery.md) · [Plan / 计划](../../management/PLAN-371-380.md) · [Evidence rules / 证据规则](../../management/BATCHES.md)

Apply REQ-009, REQ-010, REQ-012 and REQ-019 to a trusted local Full domain. Preserve the canonical contracts, G/V decisions and CTS status. / 在可信本机 Full 域应用 REQ-009、REQ-010、REQ-012 与 REQ-019。保留规范契约、G/V 裁决与 CTS 状态。

## Decision / 决策

An operator can ask about a file without knowing the capability name. A model may select the wrong operation even when its reply is well formed. Keep the target and approval local. Preview one step at a time and require the operator to compare it with the original intent.

操作员可以直接询问文档，无需先知道能力名。即使格式正确，模型仍可能选错操作。目标与授权保留在本机。每次预览一步，操作员需对照原意核查。

1. **Ask / 提问** · Only the owner console can use `plan ask`. Bind the local actor generation and resource snapshot. The request text is data. This command makes no model call. / 仅所有者控制台可用 `plan ask`，绑定本地主体代次与资源快照。提问文本仅作数据，此命令不调用模型。
2. **Select / 选择** · Accept one label via `plan select`. Resolve `inspect` to `file.inspect` for the byte count, `protect` to `file.protect` for service-local write protection and `memory` to `memory.read` for available MiB. Require a matching inventory entry. An `unsupported` answer ends the proposal. Reject all other labels. / `plan select` 只接受单个标签。`inspect` 对应文件字节数，`protect` 对应服务内写保护，`memory` 对应可用内存 MiB。操作须匹配清单，`unsupported` 终止提案，其他标签均拒绝。
3. **Review / 审核** · Use `plan show` to review scope or `plan cancel` to stop a pending proposal. A valid suggestion cannot create a grant. Keep `resource grant` separate. Cancellation leaves separately issued grants intact. Use `grant revoke` to withdraw remaining uses. / 用 `plan show` 核对范围或用 `plan cancel` 终止待执行提案。有效建议也不能签发授权。`resource grant` 单独操作，取消提案不会撤销独立签发的授权，须用 `grant revoke` 撤销剩余次数。
4. **Run / 执行** · For `plan run`, recheck the live actor, capability, name, revision, time, remaining uses and revocation under the domain lock. Reject stale scope without retargeting. Reuse the single Core writer for task intent, debit and settlement. A successful proposal cannot run twice even if the grant has uses left. / `plan run` 在域锁内复核当前主体、能力、名称、版本、时间、剩余次数与撤权状态。过期范围拒绝执行，禁止暗中改换目标。任务意图、扣次与结算复用 Core 单写入路径。即使仍有余次，已成功的提案也不得重复执行。

## Boundaries and recovery / 边界与恢复

A plan ID belongs to one session. After restart inspect the existing task receipt, task access record and grant list. A new proposal requires a fresh review. Do not infer failure from a lost response. Reconcile any uncertain task before another action. Revocation cannot undo completed protection.

计划号仅在当次会话内有效。重启后核对已有任务回执、访问记录和授权清单，新提案重新审核。不能根据响应丢失推断执行失败，未决任务先核对再操作。撤权不会解除已生效的保护。

The separate online trial uses a fixed public question and tool descriptions. Check transfer scope, endpoint, rates, budget and call count before sending. Never send operator text, inventory, file names or contents from the console. Transfer only the reviewed label into the plan. A label cannot name an actor, target, grant, command or endpoint. Report externally assisted and isolated runs separately.

独立线上试验使用固定公开问题和工具说明，发送前核对外发范围、地址、费率、预算及次数。不得从控制台发送操作员文本、清单、文件名或正文。只向计划转交经审核的标签，标签不得指定主体、目标、授权、命令或服务地址。外部协助与隔离试验分列。

Process control, network operations and device actions have no executable label. Test rejection at the tool boundary. Review their identity, resource limits and recovery before adding any handler. Keep application proposals outside the authority boundary. No new public RPC or physical access.

进程控制、网络操作与设备动作没有可执行标签，须在工具边界验证拒绝。增加处理器前另审身份、资源上限与恢复。应用提案不能提供权限。不新增公共 RPC 或实机访问。
