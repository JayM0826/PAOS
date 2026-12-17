# 机器契约双语阅读说明 | Bilingual machine-contract reference

**Only one executable contract. 仅一份可执行契约。** JSON keys, enum values, versions, IDs, hashes and signatures remain identical to the source release. These translations explain them, never grant authority or create a second schema. JSON 键、枚举、版本、ID、摘要及签名保留原样；翻译仅为阅读，不授予权限或形成第二套 Schema。

## File inventory / 文件清单

| Canonical file | English meaning | 中文说明 |
|---|---|---|
| `spec/contract.json` | Semantic API catalog, normative requirement index, profiles, state machines and guards; not finalized RPC IDL, crypto or executable policy | 语义 API 目录、需求索引、规格、状态机及转换守卫；不是完整 RPC IDL、密码协议或可执行策略。核心 Schema 0.1、扩展 Schema 0.2 不变，v0.5 增加软硬件协同和开放硬件要求。 |
| `spec/schemas/paos-core.schema.json` | v0.1 draft canonical record shapes; structural DTO only, not signature/authority/risk/live-state or interoperability validation; reserved .invalid namespace | v0.1 草案核心记录形状，仅结构 DTO，不验证签名、权限、风险、实时状态或互操作；保留 .invalid 命名空间。 |
| `spec/schemas/paos-components.schema.json` | v0.2 draft component/workload records; supplemental DTO examples, not cryptography or full runtime enforcement; deployments/jobs/removals/communication are fixture-only | v0.2 草案组件及负载记录；补充 DTO 示例，非密码机制或完整运行时执行约束；部署/作业/卸载/通信记录仅样例。 |
| `spec/examples/domain-fixture.json` | 60 fictional unsigned records, not deployable credentials or real transactions; digest convention is local JSON, not wire signing; profile/compute claims are declarations, not evidence | 60 条虚构未签名记录，非可部署凭据、隔离证明或真实交易；摘要约定仅本地 JSON，非 wire 签名；候选特性和计算任务为声明，非安全或运行证据。 |
| `spec/examples/component-fixture.json` | 5 fictional declarations/planned operations; no signed packages, real credentials/jobs, or completed removal; disabled runtime, approval-required job, planned removal, no grant issued | 5 条虚构声明/计划操作；无签名包、真实凭据/作业、已完成卸载；停用运行时、待审批作业、计划卸载，未签发 Grant。 |
| `spec/proposals/wp-033-intelligence.schema.json` | Draft rating, listing, request and decision bodies. See ADR-029 for semantic checks. | 评价、条目、请求与决策消息体草案。语义检查见 ADR-029。 |
| `spec/tests/acceptance.json` | 118 planned cases, all not_run; structural validation is not behavioral/security evidence | 118 项计划测试全 not_run；见逐条双语对照 [acceptance.zh-CN.md](acceptance.zh-CN.md)，结构检查不证明行为或安全。 |
| `spec/language-matrix.json` | 48 proposed module choices, bilingual name/rationale; trust labels are requirements, not evidence; gates are first introduction, not completion | 48 个参考语言选型，名称及理由本身已双语；信任标签是角色/要求，不证明隔离；Gate 为首次引入，不代表完成。 |
| `spec/language-evaluation.json` | 10 planned comparison tasks with bilingual task descriptions and no results | 10 项未执行对照实验，任务描述已双语，无结果。 |
| `pilot/policy-vectors.json` | 21 local mock policy vectors, not a wire protocol or signed grants; replay eligibility still needs exact durable request match | 21 条本地模拟权限向量，非 wire/签名授权；可重放仍需持久请求完全匹配。 |

Architecture chapters 03–06, 07–19 and 25–44 contain the complete paired definitions of objects, interfaces, profiles, permissions, protocol and language choices. 两套完整架构第 03–06、07–19、25–44 章包含对象、接口、规格、权限、协议、语言选择的双语定义。`requirements` in the contract already includes both `zh` and `en` for all 105 IDs. `requirements` 的 105 项原始字段已含 zh/en。

## Requirement levels / 规范等级

| Value | English | 中文 |
|---|---|---|
| MUST | Normative required functionality, not a particular implementation | 必需功能，非指定实现 |
| SHOULD | Recommended unless justified; product baseline separately declared | 建议实现，偏离需理由；产品基线单独声明 |
| MAY | Optional; conditional security requirements remain | 可选，条件性安全要求仍生效 |
| MUST_NOT | Prohibited | 禁止 |
| CONDITIONAL_MUST | Required when the triggering feature is enabled | 启用触发特性时必需 |

## Transition guards / 状态转换守卫

| Transition | English | 中文 |
|---|---|---|
| `run.outcome_unknown->queued` | prior effects reconciled; safe retry verified; fresh authority and lease | 先前副作用已对账、安全重试已验证、新权威及租约 |
| `run.running->canceled` | no unresolved effect; cancellation verified | 无未决副作用、已确认取消 |
| `invocation.outcome_unknown->authorized` | provider proves no effect or honors same idempotency key and identical args; reauthorization required | 提供方证明无副作用，或认可相同幂等键及完全相同参数；重新授权 |
| `invocation.*->canceled` | no unresolved effect; cancellation verified | 无未决副作用、已确认取消 |
| `transaction.*->canceled` | provider confirms no unresolved charge or action | 提供方确认无未决费用或操作 |
| `transaction.quoted->approved` | current quote and required trusted approvals | 当前报价及要求的可信审批 |
| `transaction.approved->submitting` | revalidate quote, grants, membership and budget; journal before send | 复验报价、授权、成员和预算，发送前写日志 |
| `transaction.submitting->settled` | provider receipt verified | 提供方回执已验证 |
| `transaction.pending->settled` | provider receipt verified | 提供方回执已验证 |
| `transaction.outcome_unknown->settled` | provider receipt verified | 提供方回执已验证 |
| `staged->installed_disabled` | verified manifest, signature, compatibility, dependencies, durable install journal and self-test | 验证清单、签名、兼容、依赖、持久安装日志和自检 |
| `installed_disabled->active` | fresh authorization and verified active dependencies; no inherited grants | 新授权及活跃依赖验证；无继承 Grant |
| `active->draining` | durable disable/remove intent, deny new starts and unpublish | 持久停用/移除意图、拒绝新启动、取消发布 |
| `draining->disabled` | active local execution drained or safely stopped; unresolved external effects retained and independently queryable; revoke or suspend deployment-scoped grants; deny new starts | 本地执行排空或安全停止；未决外部副作用保留可独立查询；撤销/暂停部署授权、拒绝新启动 |
| `disabled->removing` | last required provider and dependency checks, durable removal intent | 检查最后必需提供者和依赖，持久移除意图 |
| `removing->removed` | deployment grants/session revocation; local execution stopped; detach refs; preserve required user data and journals; receipt | 撤销部署 Grant/会话；停止本地执行；解除引用；保留必要用户数据与日志；回执 |
| `*->quarantined` | deny new execution; isolate immediately; preserve recovery and reconciliation state | 拒绝新执行、立即隔离、保留恢复及对账状态 |
| `quarantined->installed_disabled` | reverify artifact trust, dependencies and scope; never reactivate revoked artifact | 重新验证产物信任、依赖及范围；绝不重新激活已撤销产物 |
| `blocked->removing` | blockers resolved, reconcile and revalidate plan | 解决阻塞、对账并复验计划 |
| `disabled->active` | fresh authority and dependency checks | 新权威及依赖检查 |
| `removed->*` | FORBIDDEN; create new deployment identity | 禁止；创建新部署身份 |

## Compute budget units / 计算预算单位

| Field | English | 中文 |
|---|---|---|
| `cpu_quota_millis` | 1000 = one logical CPU equivalent; not a measured speed guarantee | 1000 = 一个逻辑 CPU 等效配额，不是速度保证 |
| `cpu_time_ms` | aggregate process-tree CPU milliseconds | 进程树聚合 CPU 毫秒 |
| `wall_ms` | monotonic elapsed milliseconds | 单调经过时间（毫秒） |
| `memory_bytes` | executor-enforced memory bytes | 执行器强制的内存字节数 |
| `scratch_bytes` | scratch and output quota bytes | 临时与输出配额字节数 |
| `max_network_bytes` | total authorized network bytes; zero when network disabled | 总授权网络字节数；禁网时为零 |

## Language matrix / 语言矩阵

`preferred` = 首选语言 / preferred reference implementation; `alternatives` = 经条件评估的候选 / candidate implementations; `gate` = 首次引入阶段 / first introduction; `trust` = 角色及安全要求 / role and trust requirements.

| Trust label | Meaning / 含义 |
|---|---|
| `trusted` | Trusted implementation boundary / 可信实现边界 |
| `untrusted` | No independent authority / 不可信、无独立权限 |
| `mixed` | Separate trusted platform/build and isolated user paths / 可信平台或构建与隔离用户路径分开 |
| `external` | No automatic authority / 外部服务无自动权限 |
| `trusted_host` | Reviewed runtime host; guest stays untrusted / 经审查运行时 host，guest 仍不可信 |

The 48 rows in `language-matrix.json` already have paired name/rationale fields. 48 行原始名称及理由已双语；备选方案措辞如下。Alternatives glossary:

| Original | 中文 |
|---|---|
| Any conforming binding | 任意符合契约的语言绑定 |
| Audited C/C++ libraries | 经审计的 C/C++ 库 |
| C or reviewed equivalent | C 或经审查的等效实现 |
| C via narrow reviewed FFI | 通过窄且经审查的 FFI 使用 C |
| CMake / Cargo / other | CMake、Cargo 或其他构建工具 |
| Compatible reviewed runtimes | 兼容且经审查的运行时 |
| Go / Java after evidence | 有证据支持后采用 Go/Java |
| Go after evidence | 有实测证据后采用 Go |
| Go or reviewed equivalent | Go 或经审查的等效实现 |
| Hardware SDK | 硬件 SDK |
| Other SDK languages | 其他 SDK 语言 |
| Other approved DSL | 其他批准的 DSL |
| Other compatible runtime | 其他兼容运行时 |
| Other independent test tools | 其他独立测试工具 |
| Other isolated engines | 其他隔离执行引擎 |
| Other renderers | 其他渲染器 |
| Python adapters / other | Python 适配器或其他实现 |
| Qt/QML, Slint, Flutter, native | Qt/QML、Slint、Flutter 或原生 |
| Reviewed C++ | 经审查的 C++ |
| Reviewed alternatives | 经审查的替代方案 |
| Reviewed equivalent | 经审查的等效实现 |
| Reviewed native path | 经审查的原生路径 |
| Reviewed toolkit | 经审查工具包 |
| Rust / C++ / other | Rust/C++ 或其他 |
| Rust / TypeScript | Rust 或 TypeScript |
| Rust / other | Rust 或其他 |
| Rust no_std / C++ | Rust no_std 或 C++ |
| Rust where supported / C++ | 目标支持 Rust 时使用 Rust，或 C++ |
| TypeScript / Rust / other | TypeScript/Rust 或其他 |
| Vendor supported languages | 厂商支持的语言 |
| WAMR / Wasmtime candidates | WAMR/Wasmtime 候选 |

## Evaluation design / 评估设计

- Paired trials: minimum 5, recommended 10 per candidate; randomized order. 每候选至少 5 次配对试验，推荐 10 次，随机顺序。
- Same model snapshot, harness, fixtures/hidden test digest, target/build mode and time/token/tool budget. 固定模型快照、Harness、样例/隐藏测试摘要、目标/构建模式和时间/Token/工具预算。
- Separate cold/warm dependency caches; record infrastructure failures separately, record every attempt and failure, no global language ranking. 分开冷暖依赖缓存；单独记录基础设施失败、保留所有尝试及失败，不作全局语言排行。
- Targets: x86_64 Linux development baseline, representative ARM64 PAD Essential/Standard, and ESP32-S3/Zephyr-compatible Micro targets when applicable. 目标：x86_64 Linux 开发基线，代表 ARM64 的 Essential/Standard 板，适用 Micro 时 ESP32-S3/Zephyr 兼容目标。
- Hard gates: all applicable functional and negative security tests; recovery/no unapproved external effects; measured target-profile budgets; open SDK/compatibility/review. 硬门槛：适用功能及负向安全；恢复且无未授权外部副作用；可复现测量的目标规格预算；开放 SDK、兼容及审查。
- Predefine thresholds per task/profile, using provisional §§22/25/27 targets. Never invent measurements or offset failed hard gates with speed/price. 执行前按任务/规格预定阈值，复用第 22/25/27 章暂定目标；不虚构测量，不以速度或价格抵消硬门槛失败。

| Metric | 中文 |
|---|---|
| first_pass_rate | 首次通过率 |
| final_pass_rate | 最终通过率 |
| human_fix_minutes | 人工修复分钟数 |
| wall_minutes | 总经过时间（分钟） |
| input_output_tokens | 输入输出 Token |
| api_cost | API 成本 |
| compile_test_cycles | 编译测试循环次数 |
| dependency_footprint_bytes | 依赖占用字节数 |
| peak_rss_bytes | 峰值常驻内存字节数 |
| binary_image_bytes | 二进制/镜像字节数 |
| p50_p95_p99_latency_ms | p50/p95/p99 延迟毫秒 |
| throughput | 吞吐量 |
| energy_joules_per_task | 单任务能耗（焦耳） |
| idle_power_mw | 空闲功耗（毫瓦） |
| crash_recovery_results | 崩溃恢复结果 |
| security_failures | 安全失败 |
| maintainer_review_notes | 维护者审查记录 |

## Fixture text / 示例自然语言字段

Canonical fixture values must not be rewritten: changing the string can change a digest. 原样保留字段值，否则可能改变摘要。

| English original | 中文读法 |
|---|---|
| Example Adult A / B | 示例成年用户 A/B |
| Family Agent | 家庭 Agent |
| Personal Agent A | 个人 Agent A |
| Full phone A / B | Full 手机 A/B |
| Full workstation | Full 工作站 |
| Edge robot | Edge 机器人 |
| Micro temperature sensor | Micro 温度传感器 |
| Mock travel provider | 模拟旅行服务商 |
| Personal A / B | 个人域 A/B |
| Prefers tea (fictional fixture) | 偏爱茶（虚构样例） |
| Read family room temperature | 读取家庭房间温度 |
| Simulate a family reservation | 模拟家庭预约 |
| Example only; no actual license | 仅示例，无实际许可 |
| Fictional spreadsheet analysis | 虚构电子表格分析 |
| Fictional isolated runtime | 虚构隔离运行时 |

## Policy vector index / 策略向量索引

| Vector suffix | Meaning / 中文 | Expected |
|---|---|---|
| P01-allow | Valid grant / 正常授权 | ALLOW |
| P02-actor | Actor mismatch / 主体不符 | UNAUTHENTICATED |
| P03-domain | Wrong domain / 域不符 | PERMISSION_DENIED |
| P04-grant-id | Grant ID mismatch / 授权 ID 不符 | PERMISSION_DENIED |
| P05-audience | Wrong audience / 受众不符 | PERMISSION_DENIED |
| P06-issuer | Wrong issuer / 签发者不符 | PERMISSION_DENIED |
| P07-subject | Wrong subject / 被授权主体不符 | PERMISSION_DENIED |
| P08-task | Wrong task / 任务不符 | PERMISSION_DENIED |
| P09-capability | Wrong capability / 能力不符 | PERMISSION_DENIED |
| P10-version | Version mismatch / 版本不符 | VERSION_MISMATCH |
| P11-revoked | Revoked grant / 已撤权 | REVOKED |
| P12-epoch | Stale epoch / 策略纪元过旧 | STALE_EPOCH |
| P13-term | Stale term / 权威任期过旧 | STALE_EPOCH |
| P14-expired | Expired / 过期 | EXPIRED |
| P15-not-before | Not valid yet / 尚未生效 | EXPIRED |
| P16-inactive | Inactive context / 上下文未激活 | PERMISSION_DENIED |
| P17-quota | Quota exhausted / 配额耗尽 | RESOURCE_EXHAUSTED |
| P18-replay-eligibility | Eligible for replay check / 可进入重放检查 | ALLOW |
| P19-replay-revoked | Revoked replay / 撤权后重放 | REVOKED |
| P20-invalid-unit | Wrong unit / 非法单位 | INVALID_ARGUMENT |
| P21-invalid-id | Wrong ID / 非法 ID | INVALID_ARGUMENT |
