# ADR-065 · Discovery and scoped invocation / 资源发现与限权调用

[ADR-062](ADR-062-local-domain.md) · [ADR-064](ADR-064-resident-goals.md) · [Plan / 计划](../../management/PLAN-361-450.md)

For 361–370, apply REQ-009, REQ-010, REQ-012 and REQ-019 to a trusted local Full domain. Preserve the canonical contracts, G/V decisions and CTS status. / 第 361–370 批在可信本机 Full 域中应用 REQ-009、REQ-010、REQ-012 与 REQ-019。保留规范契约、G/V 裁决与 CTS 状态。

## Decision / 决策

The operator needs to know which document version an agent would inspect before granting access. A catalog of service names alone cannot answer that question. Keep one built-in registry for service descriptions and live discovery. Only reviewed built-ins may register here. The owner console can see private resource names. Keep this listing out of agent and public interfaces.

操作员授权前需知道智能体将检查哪一版文档。单凭服务名录无法判断。服务描述与实时发现共用内置注册表，仅允许经过评审的内置能力登记。所有者控制台可见私有资源名，禁止向智能体或公共接口开放这份清单。

* `service list` describes capability versions. `resource list` joins those capabilities to the current domain. Each row identifies a capability, name and resource version. A file has a positive version. For available memory, the empty name and zero denote an unversioned observation. Keep its existing null version in storage.
* `service list` 描述能力版本，`resource list` 将能力关联到当前域资源。每行标明能力、名称与资源版本。文件版本为正数。可用内存以空名称和零表示无版本观测，存储仍沿用原有空值。
* Treat discovery as a snapshot. On `resource grant`, check the exact current tuple under the domain lock and bind the grant to an existing actor generation, use limit and expiry. A stale selection requires fresh discovery and a new decision. Never silently retarget it.
* 发现结果仅为快照。`resource grant` 在域锁内比对当前三元组，授权绑定既有主体代次、次数和有效期。选择过时须重新发现并决策，禁止自动改指新版。
* On `resource call`, derive the operation from the stored grant. Recheck the actor, grant and live scope before dispatch. Charge the use with the task intent. Preserve the Core task and receipt for recovery. Revoke through the existing grant path. Revocation blocks further use and leaves completed effects intact.
* `resource call` 从已存授权确定操作，派发前复核主体、授权和当前范围。扣次与任务意图一起提交，保留 Core 任务与回执用于恢复。沿用既有撤权路径，阻止后续执行并保留已完成的效果。

## Consequences / 取舍

Reuse the private domain format, single writer and recovery checks. A stale selection, wrong actor or revoked grant must have no effect. An uncertain task requires reconciliation before repeating an action. Separate an authorized repeat with remaining uses from automatic replay. The external example can propose a selection from exported data. It cannot authenticate an actor, authorize itself or install a handler.

复用私有域格式、单写入者与恢复检查。版本过时、主体错误或已撤权均不得产生效果。未决任务须先核对再决定是否重复操作。区分剩余次数允许的再次调用与自动重放。仓外示例可根据导出的数据建议选择，不能认证主体、自行授权或安装处理器。

Keep the trusted console, process binding, intact private volume and clock assumptions of the local pilot. No new public RPC, arbitrary host path, network call or model credential belongs to this interface. Review future provider registration, app visibility and peer authentication separately.

沿用本机试点的可信控制台、进程绑定、私有卷完整性和时钟假设。该接口不新增公共 RPC、任意宿主路径、网络调用或模型凭据。后续服务提供方注册、应用可见范围及对端认证须另行评审。
