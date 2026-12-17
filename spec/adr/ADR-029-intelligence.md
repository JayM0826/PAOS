# ADR-029 · Native intelligence / 原生智能

[中文](#zh) · [Architecture §§41–44](../en/PAOS-Architecture-v0.5-en.md#s41) · [Schema](../proposals/wp-033-intelligence.schema.json) · [Exchange](../proposals/wp-033-exchange.json) · [Vectors](../proposals/wp-033-intelligence.json)

**Proposed for v0.5.** WP-033A/B (G3) and WP-053A (G5). These are proposed bodies for review under WP-002. No registered RPC, live ratings, inference or billing. The four example bodies are separate messages. The outer exchange file is a test container.

### One operation, three decisions

A code editor opens a file without inference, optionally offers suggestions and requires both coding and reasoning for a patch. A single app-wide model requirement would overcharge simple actions and understate the patch's needs. Rate **one configuration**, declare **one operation** at a time and select **one eligible plan** per request.

| Stage | Proposed input → output | Authority and failure |
|---|---|---|
| WP-033A · evaluation | Evaluator submits `rating` → verified registry entry keyed by configuration and standard | Verify evaluator identity, evidence provenance and immutable inputs outside the body. Quarantine unverified or inconsistent records. |
| WP-053A · registration | ADR-027 `service.register` receives the `listing` extension → private revision | Authenticate publisher and compare its identity and audience with trusted context. Reject invalid or duplicate keys before persistence. |
| WP-053A · publication | `service.publish` references the exact approved listing and revision → visible revision for the approved audience | Bind the entire operation map to the revision. Reject stale approvals. `service.describe` returns the visible subset only. |
| WP-033B · planning | Compute Manager takes `request` plus trusted context → `decision` | Check visibility before lookup. Missing, invisible and unauthorized entries share a generic denial. A decision cannot authorize dispatch. |

### Evaluation and scheduling rules

1. **Freeze the evidence.** In the fictional `fixture-v1` protocol, coding and reasoning are independent integers from 0 to 1000. For `min-of-three`, freeze the suite, rubric, seed list and inference settings. Run three complete passes. Per dimension, take the minimum of the three integer scores. Preserve all run digests for reproduction. Reject incomplete passes. This conservative minimum is not a statistical confidence interval. A real standard needs preregistered tasks, leakage controls and calibration before ratings can be advertised.
2. **Check freshness.** Use trusted Unix seconds in **[issued_at, expires_at)**. Reject an empty interval, changed configuration or revoked evidence. E1 is self-reported, E2 reproducible with artifacts, E3 independently reproduced on the same configuration. The registry verifies the tier. Anyone changing a model, quantization or other bound input needs new evidence. Never convert between standards implicitly.
3. **Read the mode.** `none` returns NO_MODEL. `optional` requires an explicit deterministic fallback. `required` has no fallback. `dynamic` requires matching dimension sets in minimum, maximum and target with minimum ≤ target ≤ maximum per dimension. Maximum bounds the requested target, not the strength of a candidate. A missing, extra or out-of-range target returns INVALID_TARGET. `embedded` returns SEPARATE_SERVICE_REVIEW for its provider, data class and price ceiling. Reject malformed declarations at registration, including inverted bounds and unknown fields.
4. **Filter before ranking.** Resolve the task, domain, actor, grants, data class, destination, budget, evidence floor, available endpoints and optional pin from trusted context. Each requested dimension must meet its threshold using the verified lower value. Apply the same checks to `local` (this device), `personal_domain` (another device in this domain) and `cloud`. The trusted policy supplies `allowed_locations`. An omitted list grants no location. Every nonlocal transfer requires consent for that endpoint, even within a domain. Task complexity never implies cloud consent. A pin narrows the eligible set. Use integer micro-USD per complete plan with 0 ≤ expected_total ≤ max_charge ≤ remaining cap. Exclude missing or unbounded prices. The offline example assumes all listed endpoints available.
5. **Choose and explain.** For local-only, allow just `local`. Under `local_first`, eligible on-device plans precede other eligible plans, with economy ordering within each group. A pin restricts the set before ranking. Use `pinned` for a valid pin, otherwise record the chosen policy as the reason. Economy order is ascending expected total, then maximum charge, then ASCII configuration ID. Return SELECTED with configuration, ceiling, reason and policy revision. If empty, return NO_MODEL only for the optional fallback, otherwise NO_MATCH. Keep exclusion reasons in restricted audit records. Do not expose hidden candidates. For the example patch, 6000 admits the fast plan, 5999 admits neither. A 9000 cap and E3 floor admit the high plan.
6. **Recheck before effect.** Bind the decision internally to the authenticated invocation, arguments, configuration, report, endpoint, quote, policy and listing revision. Recheck freshness and revocation, reserve the ceiling atomically with durable intent and require separate execution and spending grants. Invalidate stale choices. Settle once against a receipt and release the unused amount. On uncertain delivery retain the reservation and reconcile by invocation before retry. A changed destination or higher ceiling outside consent needs new approval.

**Equal access (CTS-117).** Compare the combined search and description results on a fixed snapshot under equal grants. Under equal effective grants, client branding confers no extra visibility. A new selection after revocation must repeat the destination checks (CTS-118).

**Migration.** In the draft catalog, `product_strategy.destination` now names the cross-device platform. Consumers of the earlier mobile value should use `mobile_goal`. Replace the fixture’s remote flag with an explicit location and revalidate destination grants. An old flag cannot grant access. No runtime permission or stored data migration is implied.

**Compatibility.** Keep the 134-method catalog, runtime schemas and existing grants intact. Legacy listings stay readable under existing visibility checks but cannot use automatic scheduling until republished with reviewed declarations. No implicit upgrade. Independent devices may decline unsupported features. Before enabling transport, review authenticated envelopes, replay controls, report verification and provider reconciliation under WP-002/011/012. Run `python tools/verify_wp033_proposal.py` for offline checks. CTS-104–118 remain planned.

<a id="zh"></a>
## 中文 · 按操作声明智能需求

[架构第 41–44 章](../zh/PAOS-Architecture-v0.5-zh.md#s41) · [结构](../proposals/wp-033-intelligence.schema.json) · [交互示例](../proposals/wp-033-exchange.json) · [测试向量](../proposals/wp-033-intelligence.json)

**v0.5 提案。** WP-033A/B 属于 G3，WP-053A 属于 G5。四种消息体交由 WP-002 评审。示例文件外层仅用于测试。尚未注册 RPC、评价真实模型、执行推理或计费。

编辑器打开文件无需模型，提供建议时可选增强，生成补丁则要求编程和推理同时达标。为整个应用指定一个模型会给简单操作增加成本，也难以表达复杂操作的门槛。因此按配置评价、按操作声明、按请求选择方案。

| 阶段 | 提议的输入与输出 | 权限和失败处理 |
|---|---|---|
| WP-033A · 评价 | 评价者提交 rating，注册表按配置和标准保存已验证记录 | 在消息体外核实评价者身份、证据来源与不可变输入。隔离未核实或不一致的记录。 |
| WP-053A · 注册 | ADR-027 的 service.register 接收 listing 扩展，生成私有版本 | 认证发布者，并用可信上下文核对身份及受众。持久化前拒绝非法字段或重复键。 |
| WP-053A · 发布 | service.publish 引用已审批条目及确切版本，仅向批准的受众公开 | 将完整操作映射绑定到版本。拒绝旧批准。service.describe 仅返回可见部分。 |
| WP-033B · 规划 | Compute Manager 接收 request 和可信上下文，返回 decision | 查询前核验可见性。缺失、不可见或未授权均返回同一通用拒绝。调度结果不授予派发权。 |

### 评价与调度规则

1. **冻结证据。** 虚构标准 fixture-v1 的编程和推理分数各为 0–1000 的整数。min-of-three 方法冻结题集、评分细则、种子列表与推理设置，完整运行三轮，逐维取三次整数分数的最小值。保留每轮摘要，拒绝不完整的测试。该保守值没有统计置信区间含义。真实评级对外发布前须预注册任务、防止题集泄漏并校准。
2. **核实有效性。** 采用可信 Unix 秒，签发时刻生效，到期时刻失效。拒绝空区间、配置变化或已撤销的证据。E1 为自述，E2 为有材料可复现，E3 为相同配置下的独立复现，由注册表核实等级。模型、量化或其他绑定输入发生变化须重新评价。禁止隐式换算不同标准。
3. **解析依赖。** none 返回 NO_MODEL。optional 必须声明确定性降级方式。required 不允许降级。dynamic 的最低值、最高值、请求目标须维度一致，逐维满足最低值 ≤ 目标 ≤ 最高值。最高值限制请求目标，能力更强的候选仍可入选。目标缺失、多余或越界返回 INVALID_TARGET。embedded 返回 SEPARATE_SERVICE_REVIEW，单独审查供应商、数据类别和收费上限。上下限颠倒、未知字段等非法声明在注册时拒绝。
4. **先筛选。** 由可信上下文解析任务、域、主体、授权、数据类别、目的地、预算、证据门槛、可用端点和用户指定的配置。以核实后的下界逐维达标。对 local（本机）、personal_domain（个人域内另一设备）和 cloud（云端）执行统一检查。可信策略提供 allowed_locations，缺少列表时不允许任何位置。非本机传输须取得对应端点的明确许可，同域设备也不例外。复杂任务不默认允许上云。指定模型只能缩小候选范围。每个完整方案以整数微美元计价，满足 0 ≤ 预计总价 ≤ 最高收费 ≤ 剩余预算。排除缺报价或无上限的候选。离线示例假定列出的端点均可用。
5. **再排序。** 仅本机时只允许 local。local_first 先选合格本机方案，各组内部按经济模式排序。指定配置在排序前缩小候选集合。成功选定指定配置时记录 pinned，否则记录所用排序策略。经济模式按预计总价、最高收费、配置 ID 的 ASCII 字典序依次升序排列。SELECTED 返回配置、上限、原因与策略版本。无候选时，仅可选降级返回 NO_MODEL，其余返回 NO_MATCH。淘汰原因只写受限审计记录，避免泄露隐藏候选。补丁示例中，预算 6000 可选快速方案，5999 无匹配；预算 9000 且要求 E3 时可选高能力方案。
6. **执行前复核。** 内部将决策绑定到已认证调用、参数、配置、报告、端点、报价、策略与条目版本。复查时效和撤权，以原子事务记录持久化意图并预留费用上限，另验执行与支付授权。过期决策作废。按回执结算一次并释放余额。投递结果未知则保留预留，按调用核对后再重试。目的地或费用上限超出原批准范围须重新申请。

**平等接入（CTS-117）。** 在同一快照和同等授权下，对照查询和详情的合并结果。客户端品牌不改变可见范围。撤权后重新选择必须再次核验目的地（CTS-118）。

**迁移。** 草案目录的 product_strategy.destination 改为跨设备平台目标，读取原移动目标的工具改用 mobile_goal。离线示例以明确的执行位置取代远端标志，须复核目的地授权。旧标志不能赋予访问权。此次调整不迁移运行时权限或持久化数据。

**兼容策略。** 保留 134 个语义方法、运行时结构和现有授权。旧条目沿用可见性规则，重新审核并发布声明后才允许自动调度，禁止隐式升级。设备可拒绝不支持的特性。启用传输前由 WP-002/011/012 评审认证信封、防重放、报告核验和供应商对账。运行 `python tools/verify_wp033_proposal.py` 验证离线示例。CTS-104–118 仍待执行。
