# ADR-061 · Agent authority and user control / 智能体权限与用户控制

[Architecture §1](../en/PAOS-Architecture-v0.5-en.md#ai-principals) · [架构第 1 章](../zh/PAOS-Architecture-v0.5-zh.md#ai-principals)

The six principles guide the architecture. Batches 321–330 explore a trusted local single-user implementation. This decision preserves the existing requirements, schemas, CTS status and approval rules. It confers no authority.

六项原则指导架构设计。第 321–330 批探索可信、本地、单用户实现。本决策保留原有需求、数据结构、CTS 状态与审批规则，不授予权限。

## Decision / 架构决策

1. **Principal and accountability.** Give each deployed agent a distinct identity, grants, task history and enforceable resource quotas. Attribute the delegator, agent, executing service, device, harness and model separately. A replacement receives a fresh identity and needs its own grants. Core owns authorization. A model, prompt, tool or capability declaration cannot authorize an action.

   **主体与责任。** 每个部署的智能体拥有独立身份、授权、任务记录及可强制执行的资源配额。分别记录委托人、智能体、执行服务、设备、Harness 和模型。替换后的部署使用新身份，重新获取授权。Core 负责权限裁决，模型、提示词、工具或能力声明均不能授权。

2. **Resource access.** A resource is eligible for controlled exposure if the user may delegate it. Deny by default. Intersect the user's delegable rights with owner and domain policy, capability scope, consent, quotas and device safety limits. The executor checks again. Keep raw credentials, unrestricted network access and arbitrary filesystem access outside the agent runtime. Local interlocks and emergency controls take priority.

   **资源访问。** 用户有权委托的资源原则上均可通过受控能力开放。默认拒绝，取用户可委托权限、所有者与域策略、能力范围、同意范围、资源配额及设备安全限制的交集，执行端再次核验。智能体运行时不能直接接触原始凭据、无限制网络或任意文件。本地安全联锁和紧急控制优先。

3. **Service discovery.** Every system service publishes a versioned, machine-readable declaration. Include operation schemas, required grants, side effects, data classes, resource and intelligence needs, limits and failure handling. Filter discovery by principal and domain. Before dynamic invocation, verify the selected revision, inputs, executor and current authority. Missing or incompatible capabilities cannot silently fall back to broader rights.

   **服务发现。** 所有系统服务发布带版本的机器可读声明，说明操作结构、所需权限、副作用、数据分类、资源与智能需求、限制及失败处理。按主体和计算域过滤发现结果。动态调用前核验选定版本、输入、执行端和当前权限。能力缺失或不兼容时不得静默改用权限更大的路径。

4. **Shared capabilities.** Human and agent clients use the same capability, task, execution and receipt semantics. Equal effective grants imply equal visibility within the same directory snapshot. Distinct callers retain distinct permissions. Only a trusted control path may record approval for the actual action. A client cannot assume the owner role by setting request fields.

   **统一能力。** 人类与智能体共享能力、任务、执行和回执语义。在同一目录快照中，相同有效权限对应相同可见范围。各主体仍分别鉴权。只有可信控制路径可记录针对实际动作的批准。客户端不能通过请求字段冒充所有者。

5. **Bounded autonomy.** One-time, standing and cross-device delegation can avoid repeated prompts when an active grant covers the action and mandatory consent rules hold. Verify subject, audience, domain, resource version, operation, parameters, time, epoch, revocation, risk and budget on each use. Child grants narrow scope, lifetime and depth and draw from the parent budget. Cross-domain work also requires both domains and the resource owner. Material changes need fresh consent. If trust or time is uncertain, deny high-risk operations. Offline grants remain subject to §7, including restart restrictions.

   **有限自主权。** 一次性、长期和跨设备委托在有效授权覆盖实际动作且满足强制确认规则时可免重复询问。每次使用均核验主体、受众、域、资源版本、操作、参数、时间、世代、撤销状态、风险及预算。子授权收窄范围、期限和深度，共用父授权预算。跨域还须双方域及资源所有者许可。实质变化须重新确认。信任或时间不确定时拒绝高风险操作。离线授权仍受第 7 章约束，包括重启限制。

6. **Final user control.** Let users inspect, stop and revoke within the action's actual lifecycle. Journal intent before dispatch. Preserve evidence of decisions, execution and uncertain outcomes without placing prompts, secrets or raw documents in decision logs. Reconcile before retry. Revocation cannot undo completed effects or propagate instantly while disconnected. Authorize sensitive egress separately by data, destination, purpose and cost, including requests to online models. Local inference is optional on eligible hardware and grants no extra rights.

   **最终控制权。** 用户可按动作的实际生命周期检查、停止与撤销。派发前记录意图，保留决策、执行和未决结果证据，决策日志排除提示词、密钥和原始文档。重试前先核对结果。撤销不能逆转已完成的操作，断网时也无法保证即时传播。敏感外发须按数据、目的地、用途及费用单独授权，线上模型调用同样适用。硬件达标时可选用本地推理，不增加权限。

## First implementation and limits / 首轮实现与限制

- [Session Core](../../distribution/unified/agent_core.py) binds the operator as a user and uses a device principal as a temporary proxy for the agent. The operator remains the Core task actor. These per-boot bindings do not authenticate physical hardware or establish durable agent identity. The [local request channel](../../distribution/unified/agent_channel.py) runs fixed trusted code. It offers no public IPC endpoint, general sandbox or online model credentials.

  [会话核心](../../distribution/unified/agent_core.py)将操作员绑定为用户，借用设备主体临时代表智能体。Core 任务发起者仍为操作员。每次启动的绑定不能证明硬件身份或建立持久智能体身份。[本地请求通道](../../distribution/unified/agent_channel.py)运行固定可信代码，不提供公共 IPC 端点、通用沙箱或公网模型凭据。

- [Local service](../../distribution/unified/agent_service.py) offers two reads and one reversible management operation. `file.protect` commits a service-level write lock and its receipt together. Only the local operator can unlock it. `file.inspect` counts bytes of a named, version-bound file. `memory.read` reports available memory in MiB. The operator controls file writes, approval and revocation. The [SDK](../../sdk/python/README.md) can request actions, never approve them. Requests can be denied even when a client exposes a method. A shared limit of 32 files and 128 tasks does not establish per-agent quota enforcement or general provider discovery.

  [本地服务](../../distribution/unified/agent_service.py)提供两项读取和一项可逆管理操作。`file.protect` 把服务级写保护和回执一并提交，只有本机操作员可以解除保护。`file.inspect` 统计指定版本文件的字节数，`memory.read` 返回可用内存的 MiB 数。操作员控制文件写入、批准与撤销。[SDK](../../sdk/python/README.md)可请求动作，无权批准。客户端提供方法也可能被服务拒绝。32 个文件和 128 个任务属于共享上限，不能证明已实现逐智能体配额或通用服务发现。

- A [dedicated volume](../../distribution/unified/agent_store.py) preserves local task state under a trusted storage assumption. On boot the service validates the state and rebinds only outstanding one-time approvals to the new session. It records `uncertain` before invoking the handler. Missing confirmation never triggers automatic replay. Replacing a file invalidates outstanding work on the previous version. Checksums cannot prevent hostile volume rollback. Never use this experiment to justify reusing an offline grant after reboot, importing another user's state or migrating Home volumes.

  [独立卷](../../distribution/unified/agent_store.py)在存储可信的假设下保存本地任务状态。启动时服务校验状态，仅将未消费的一次性批准重新绑定至新会话。调用处理函数前先记录 `uncertain`，缺少确认时不自动重放。文件被替换后，旧版本上待处理的任务失效。校验和不能防止恶意回滚整卷。本实验不能作为重启后复用离线授权、导入他人状态或迁移 Home 卷的依据。

## Evidence still required / 待验证事项

Check denial before approval, approval through the operator only, revocation, stale versions, one-time consumption, failure before settlement and recovery without duplicate execution. Compare the same task and receipt across clients. Evaluate durable agent enrollment, independent quotas, standing and cross-device grants, revocation under partitions and protected egress separately before extending the trust boundary.

验证未批准拒绝、仅操作员批准、撤销、旧版本失效、一次性消费、结算前故障和恢复不重复执行。跨入口核对同一任务与回执。扩展信任边界前，须另行验证智能体持久注册、独立配额、长期及跨设备委托、分区撤权与受控外发。
