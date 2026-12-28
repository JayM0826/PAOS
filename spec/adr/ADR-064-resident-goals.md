# ADR-064 · Resident goals and delegated resources / 常驻目标与资源委托

[Architecture §1](../en/PAOS-Architecture-v0.5-en.md#ai-roles) · [架构第 1 章](../zh/PAOS-Architecture-v0.5-zh.md#ai-roles) · [ADR-062](ADR-062-local-domain.md) · [Review / 评审](../../management/BATCHES.md)

Batches 351–360 explore REQ-009, REQ-010, REQ-012 and REQ-019 within Linux Full. Canonical schemas, G/V decisions and CTS status are unchanged. No public RPC, model request or physical activation follows from this decision.

第 351–360 批在 Linux Full 范围内探索 REQ-009、REQ-010、REQ-012 与 REQ-019。规范契约、G/V 裁决、CTS 状态保持不变。本决策不启用公共 RPC、模型请求或实机操作。

## Decision / 决策

The trusted operator chooses a local agent and a named document. The resident domain service owns goal state and selects each next operation from a fixed set of rules. Derive the missing facts in dependency order. Treat a document size observation as a prerequisite for protection. Use the same Core as individual tasks and retain their receipts. This lets the operator delegate the sequence without giving an interpreter access to the filesystem.

可信操作员选定本地智能体与具名文档。常驻域服务保管目标状态，依固定规则选择下一项操作，按依赖顺序推导缺失事实。保护文档前必须先检查大小。复用单项任务的 Core 并保留回执。操作员可委托一组步骤，无需向解释器开放文件系统。

| Goal / 目标 | Ordered capabilities / 有序能力 |
|---|---|
| `audit` | `memory.read` → `file.inspect` |
| `guard` | `file.inspect` → `file.protect` |
| `survey` | `memory.read` → `file.inspect` → `file.protect` |

Memory is available MiB. Inspection returns a byte count. Protection covers the selected version in this service only. Only the operator can remove protection. A plan cannot issue a grant. Recheck the bound alpha or beta identity, epoch, capability, target, document revision where applicable, remaining uses and time at each execution. Stop on invalidation. Revocation prevents future use and cannot undo completed effects.

内存为可用 MiB，检查返回字节数，保护只适用于本服务中的选定版本。仅操作员可解除保护。计划无权签发授权。每步执行时复核所绑定的 alpha 或 beta 身份、代次、能力、目标、适用的文档版本、剩余次数和时间。失效即停止。撤权阻止后续使用，不能撤销已经发生的效果。

## Recovery and limits / 恢复与边界

Extend the private `domain.1` volume with optional goals. Read earlier volumes with no goals. Before first use keep a private offline copy for rollback because older readers may reject extended state. Reject inconsistent progress. Recover from confirmed task receipts, require explicit continuation after interruption and hold uncertain effects for reconciliation. Never infer completion from a plan or replay an ambiguous effect. A completed prefix can remain visible after a later failure. There is no multi-step atomicity guarantee.

私有 `domain.1` 卷可选扩展目标记录，读取旧卷时按无目标处理。首次使用前保留私有离线副本以供回退，旧读取器可能拒绝扩展状态。拒绝不一致进度，依据已确认的任务回执恢复，中断后显式继续，未决效果留待核对。禁止凭计划推定完成或重放不明确的效果。后续失败时已完成的前缀仍可见，不保证多步原子性。

Require success, expired or revoked grants, changed identity or document, interruption and recovery checks. Distinguish module fault injection from guest boots. The fixed planner needs no inference. Cross-device action, open-ended model planning, general A3, and an always-on model remain unverified. The resident service lifetime is bounded by the active local session.

验证成功、授权过期或撤销、身份或文档变化、中断及恢复。模块故障注入与来宾启动分别记录。固定规划器无需推理。跨设备操作、开放式模型规划、通用 A3 和模型常驻仍未验证。服务常驻的生命周期限于活动本地会话。
