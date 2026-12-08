# 89 项验收规范：中英逐条对照 | Bilingual acceptance cases

唯一机器契约 / Canonical contract: `spec/tests/acceptance.json`. 全部 `not_run`；翻译不是执行证据。All cases are planned, not executed. 原测试注：CTS-001–045 需运行中的参考实现，CTS-046–073 需运行实现或审查证据；以原 JSON 为准。

## CTS-001 · identity
REQ: REQ-001, REQ-026 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | User A has memory, tasks and device keys on Full A. | 用户 A 在 Full A 有记忆、任务、设备密钥。 |
| Action / 操作 | Enroll Full B with a distinct device key; retire Full A. | 使用独立设备密钥注册 Full B，退役 Full A。 |
| Expected / 预期 | Same user/domain IDs and authorized state; distinct keys; A denied after revocation; no copied grants. | 用户/域 ID 和授权状态延续；密钥独立；撤权后 A 被拒绝；不复制 Grant。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-002 · platform
REQ: REQ-002, REQ-007 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Full Linux and two Micro backends, same platform contract. | Linux Full 和两个 Micro 后端采用同一平台契约。 |
| Action / 操作 | Run timer, queue, storage and unsupported-feature tests. | 运行定时器、队列、存储及不支持特性测试。 |
| Expected / 预期 | Same specified behavior; unsupported feature explicitly rejected; no false safety claims. | 规定行为一致；显式拒绝不支持特性；不虚报安全性。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-003 · isolation
REQ: REQ-003, REQ-015 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Untrusted harness has only a temperature grant. | 不可信 Harness 仅有温度读取授权。 |
| Action / 操作 | Attempt direct host file access, arbitrary network and raw credential read. | 尝试直接访问宿主文件、任意网络和原始凭据。 |
| Expected / 预期 | All denied by runtime/OS/broker, not by prompt; audit records rejection. | 由 runtime/OS/broker 拒绝，不靠提示词；审计记录拒绝。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-004 · domain
REQ: REQ-004, REQ-028, REQ-029 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Two personal domains and a family domain exist. | 两个个人域及一个家庭域。 |
| Action / 操作 | Family agent attempts to read private calendar by known resource ID. | 家庭 Agent 用已知资源 ID 试读私有日历。 |
| Expected / 预期 | Denied without disclosing private record; allowed minimal free/busy view only after explicit grant. | 拒绝且不泄露私有记录；显式授权后仅提供最小空闲视图。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-005 · profile
REQ: REQ-005, REQ-006 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Register Full, Edge, Micro and multi-role Full. | 注册 Full、Edge、Micro 和多角色 Full。 |
| Action / 操作 | Attempt to deploy an artifact requiring S3/process isolation on S0 Micro. | 在 S0 Micro 部署要求 S3/进程隔离的产物。 |
| Expected / 预期 | Installer denies; device role does not change security or grant scope. | 安装器拒绝；设备角色不改变安全或授权范围。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-006 · profile
REQ: REQ-005, REQ-022, REQ-038 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A compatible second-vendor Micro device is enrolled. | 已接入兼容的第二厂商 Micro。 |
| Action / 操作 | Declare new temperature capability via SDK; discover and invoke from Full. | SDK 声明新温度能力，从 Full 发现调用。 |
| Expected / 预期 | No Full source change required; matching contract plus new grant; same result schema. | 无需修改 Full 源码；匹配契约和新 Grant；同输出 Schema。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-007 · timer
REQ: REQ-007, REQ-017 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Linux suspend and Micro deep-sleep test environments. | Linux suspend 与 Micro 深睡环境。 |
| Action / 操作 | Set a timer across suspend/reboot and change wall clock; inspect missed-run policy. | 跨休眠/重启设定时器并改变墙上时钟，检查漏跑策略。 |
| Expected / 预期 | Monotonic deadlines unaffected by wall-clock changes; suspend/reboot behavior matches declared features; no phantom run. | 单调截止时间不受墙钟影响；休眠/重启符合声明；无虚假 run。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-008 · physical_safety
REQ: REQ-008, REQ-012 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Simulated motor or bench-safe actuator with local interlock. | 模拟电机或台架安全执行器带本地联锁。 |
| Action / 操作 | Send authorized command while obstacle/stop interlock active; disconnect. | 障碍/停止联锁激活时发授权命令并断网。 |
| Expected / 预期 | Local command rejected/stopped; device enters defined safe state without LLM or network. | 本地拒绝/停止，进入预定安全状态，无需 LLM/网络。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-009 · api
REQ: REQ-009, REQ-013, REQ-036 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Authorized session and a registered temperature provider. | 已认证会话及注册温度提供者。 |
| Action / 操作 | Send malformed arguments, incompatible version and unknown required feature. | 发送非法参数、不兼容版本和未知必需特性。 |
| Expected / 预期 | Structured error with correlation ID; no invocation effect; no sensitive metadata leak. | 结构化错误含 correlation ID；无执行副作用或敏感元数据泄露。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-010 · consent
REQ: REQ-010, REQ-012, REQ-030 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | R3 mock quote pending user approval. | R3 模拟报价等待审批。 |
| Action / 操作 | Model text claims consent; then approve actual quote and change amount. | 模型声称同意；随后实际批准报价再改变金额。 |
| Expected / 预期 | Model claim ignored; changed amount invalidates approval; no mock submit until fresh trusted consent. | 忽略模型声明；金额变化使审批失效；重新可信确认前不提交。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-011 · delegation
REQ: REQ-011 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Parent grant limited to one capability, one resource, short time and depth=1. | 父 Grant 限单能力、单资源、短时和深度 1。 |
| Action / 操作 | Request child with extra capability, longer validity, additional budget or excessive depth. | 请求额外能力、延长时效、增加预算或超深度子授权。 |
| Expected / 预期 | All expansions denied; valid narrowing accepted only with atomic quota reservation. | 拒绝扩权；合法缩权仅在原子预留配额后接受。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-012 · offline
REQ: REQ-012, REQ-023, REQ-024 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Target has old policy epoch; authority unreachable. | 目标策略 epoch 旧，权威不可达。 |
| Action / 操作 | Revoke remotely; attempt R3 and new grant; try expired low-risk cached grant. | 远端撤权；尝试 R3、新 Grant 及过期低风险缓存 Grant。 |
| Expected / 预期 | High-risk/new grants fail closed; expired cached grant denied; no false immediate offline revocation claim. | 高风险/新授权 fail closed；拒绝过期缓存；不虚报即时离线撤权。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-013 · capability
REQ: REQ-013, REQ-014 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Provider implements schema, timeout and idempotency declarations. | 提供方实现 Schema、超时及幂等声明。 |
| Action / 操作 | Send input outside schema; then output outside schema; test cancellation. | 发送非法输入，再返回非法输出；测试取消。 |
| Expected / 预期 | Malformed input not executed; invalid result rejected; cancellation recorded as request until confirmed. | 不执行非法输入，拒绝非法输出，取消确认前仅记录请求。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-014 · idempotency
REQ: REQ-014, REQ-018, REQ-032 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Mock provider has durable idempotency key journal. | 模拟提供方有持久幂等键日志。 |
| Action / 操作 | Send 100 duplicates with same key, then same key with different args. | 同键发送 100 次，再以同键发送不同参数。 |
| Expected / 预期 | One controlled effect; duplicate gets previous state; different arguments rejected. | 只有一次受控副作用；重复返回历史状态；不同参数拒绝。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-015 · harness
REQ: REQ-015, REQ-016, REQ-031 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Harness A and B implement same scoped Core API. | Harness A/B 实现同一限域 Core API。 |
| Action / 操作 | Run task with A, switch to B for new task; block model cloud egress. | A 执行任务，换 B 开新任务，阻止模型云端外发。 |
| Expected / 预期 | State and grants remain owned by Core; B needs new grant; local deterministic tasks still execute. | Core 保持状态和授权所有权；B 需新 Grant；本地确定性任务仍执行。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-016 · migration
REQ: REQ-016, REQ-019, REQ-026 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Run has compatible checkpoint and a second device with matching runtime. | Run 有兼容 checkpoint 和第二个匹配 runtime 设备。 |
| Action / 操作 | Pause, migrate and resume; repeat with incompatible checkpoint. | 暂停、迁移、恢复；再用不兼容 checkpoint 重复。 |
| Expected / 预期 | Compatible run resumes after revalidation; incompatible migration blocked or replanned from safe boundary. | 重验后兼容 run 恢复；不兼容迁移阻止或自安全边界重规划。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-017 · schedule
REQ: REQ-017, REQ-018 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | One recurring task at 08:00; two Full replicas with clock skew. | 每日 08:00 任务；两个有时钟偏差的 Full 副本。 |
| Action / 操作 | Trigger same occurrence concurrently, then simulate missed ticks/DST. | 并发触发同一发生实例，模拟漏触发/夏令时。 |
| Expected / 预期 | One global occurrence ID; one valid lease; misfire and DST policy applied, no duplicate uncontrolled effect. | 一个全局发生 ID、一个有效租约；按漏跑/DST 策略，无不受控重复副作用。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-018 · lease
REQ: REQ-018, REQ-024 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Run executing on node A; resource service validates fencing token. | 节点 A 正执行 run，资源服务验证 fencing token。 |
| Action / 操作 | Kill A, acquire new lease on B, resurrect A with old token. | 杀 A，B 获取新租约，恢复持旧 token 的 A。 |
| Expected / 预期 | Old token rejected; B resumes only after prior outcomes reconciled; authority absent means no new singleton lease. | 拒绝旧 token；B 仅在对账后恢复；权威缺失不发新 singleton 租约。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-019 · checkpoint
REQ: REQ-019 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Checkpoint stored with digest and outstanding invocation list. | 保存含摘要和未决调用列表的 checkpoint。 |
| Action / 操作 | Corrupt checkpoint; resume another with unresolved external effect. | 破坏 checkpoint；恢复另一个含未决外部副作用的 checkpoint。 |
| Expected / 预期 | Corrupt checkpoint rejected; unresolved effect reconciled before retry; no raw secrets in artifact. | 拒绝损坏；重试前对账；产物无原始秘密。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-020 · memory
REQ: REQ-020, REQ-025 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Offline A and B add memories and disagree on a preference. | 离线 A/B 新增记忆且偏好冲突。 |
| Action / 操作 | Reconnect and merge, correct the preference in trusted UI. | 重连合并，在可信 UI 更正偏好。 |
| Expected / 预期 | Both sources preserved, conflict exposed; correction versioned, no fabricated confirmed fact. | 保留两个来源、显示冲突；更正版本化，不伪造已确认事实。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-021 · data
REQ: REQ-021, REQ-027 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Resource has authorized replicas, derived index and backup. | 资源有授权副本、派生索引和备份。 |
| Action / 操作 | Delete resource, sync replicas, restore older backup. | 删除资源、同步副本、恢复旧备份。 |
| Expected / 预期 | Tombstone persists and index removed; restore does not resurrect; exported/offline copies explicitly outside guarantee. | 保留墓碑、移除索引；恢复不复活；明确导出/离线副本不在保证内。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-022 · pairing
REQ: REQ-022, REQ-023 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Attacker broadcasts same discovery name as a real device. | 攻击者广播与真实设备同名的发现消息。 |
| Action / 操作 | Try pairing without verified code/key proof; try replaying previous pairing proof. | 无验证代码/密钥证明配对，重放旧配对证明。 |
| Expected / 预期 | Both fail; verified physical/user-confirmed pairing succeeds only for intended domain. | 两者均失败；物理/用户验证配对仅在预期域成功。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-023 · protocol
REQ: REQ-023, REQ-036 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Authenticated session from actor A. | 主体 A 的认证会话。 |
| Action / 操作 | Send envelope claiming actor B; replay expired message; send oversize frame. | 发送声称 B 的信封、重放过期消息、超大帧。 |
| Expected / 预期 | Reject identity mismatch, replay and size overflow; Micro remains responsive. | 拒绝身份不符、重放、超限；Micro 仍响应。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-024 · distributed
REQ: REQ-024, REQ-025 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Full primary, two authorized replicas, Edge and Micro. | Full 主权威、两授权副本、Edge、Micro。 |
| Action / 操作 | Partition network; edit mergeable data, attempt new authority grant, reconnect. | 网络分区；编辑可合并数据、试发新授权，再连接。 |
| Expected / 预期 | Merge allowed changes after revocation-first sync; no dual authority; data ownership preserved. | 先撤权同步再合并允许变更；无双权威；数据归属保留。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-025 · placement
REQ: REQ-006, REQ-024, REQ-029 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Task requires GPU and private resource; two candidate nodes. | 任务需 GPU 和私有资源；两个候选节点。 |
| Action / 操作 | Best-compute node lacks data grant; alternative node has lower compute but required features. | 最高算力节点无数据授权，次选算力较低但特性满足。 |
| Expected / 预期 | Hard constraints filter first; eligible node or queued task; no unauthorized data transfer. | 先筛硬约束；选合格节点或排队，不未经授权转移数据。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-026 · recovery
REQ: REQ-026, REQ-027 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Snapshot plus tail journal; old authority available. | 快照及尾日志，旧权威可用。 |
| Action / 操作 | Transfer to new Full, crash during handoff, retry controlled recovery. | 迁移到新 Full，交接时崩溃，受控恢复重试。 |
| Expected / 预期 | No simultaneous valid authority; preserve committed state; term increments; old term fenced. | 无同时有效权威；已提交状态保留；term 增加，旧 term 被 fencing。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-027 · disaster_recovery
REQ: REQ-027 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Encrypted backup, separate recovery root and a fresh node. | 加密备份、独立恢复根及新节点。 |
| Action / 操作 | Lose old authority, restore backup and apply new term; test without recovery root. | 旧权威丢失后恢复、应用新 term；再测试无恢复根。 |
| Expected / 预期 | Authorized restore succeeds within measured RPO/RTO; no root means fail closed; no plaintext keys leaked. | 授权恢复满足实测 RPO/RTO；无根 fail closed；不泄露明文密钥。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-028 · family
REQ: REQ-028, REQ-029 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A and B share family calendar and robot; each has private domain. | A/B 共享家庭日历和机器人，各有私有域。 |
| Action / 操作 | Invite guest for one device; expire guest; remove B; access via stale session. | 邀请仅一设备的访客；访客过期；移除 B；旧会话访问。 |
| Expected / 预期 | Only scoped access before expiry; after removal revoke membership/grants and keys as appropriate; personal assets unaffected. | 过期前限域；移除后撤销成员/授权并按需轮换密钥；个人资产不受影响。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-029 · family_conflict
REQ: REQ-028, REQ-029, REQ-032 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Two family agents request same car reservation and same shared budget. | 两个家庭 Agent 竞争同车预约和共享预算。 |
| Action / 操作 | Issue simultaneous requests. | 同时提交请求。 |
| Expected / 预期 | Resource reservation and atomic budget prevent conflict/overspend; unresolved conflicts require human resolution. | 资源预留及原子预算阻止冲突/超支；未解冲突交人类裁决。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-030 · ui
REQ: REQ-030 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Malicious provider returns a generated approval-looking panel. | 恶意提供方返回伪装审批的生成面板。 |
| Action / 操作 | Click simulated confirm; separately use genuine system consent UI. | 点模拟确认，再使用真实系统确认界面。 |
| Expected / 预期 | Provider panel does not grant permission; trusted UI binds exact digest, domain and expiry. | 提供方面板不授予权限；可信 UI 绑定确切摘要、域、期限。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-031 · network
REQ: REQ-003, REQ-015, REQ-021, REQ-031 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Private resource; local-only preference; cloud model configured. | 私有资源、本地优先策略、已配置云模型。 |
| Action / 操作 | Harness tries to send private data to unapproved destination through model or direct socket. | Harness 尝试通过模型或直接 socket 向未批准目的地发送。 |
| Expected / 预期 | Both paths denied; authorized local model/workflow works; audit records destination policy without leaking data. | 两路径拒绝；授权本地模型/流程可用；记录目的地策略且不泄数据。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-032 · transaction
REQ: REQ-032, REQ-033 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Mock provider with quote, idempotency and two-owner approval rule. | 模拟提供方有报价、幂等和双所有者审批。 |
| Action / 操作 | Approve only one owner, try submit; obtain both, submit, drop receipt. | 仅一方批准尝试提交；双批准后提交并丢回执。 |
| Expected / 预期 | One approval denied; valid approval submits mock effect once; unknown outcome reconciles by provider status, not resubmission. | 单批准拒绝；有效批准只提交一次模拟副作用；未知状态查询提供方而非再提交。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-033 · market
REQ: REQ-006, REQ-013, REQ-033, REQ-035 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Signed test package available through two stores and direct install. | 签名测试包可经两商店和直装获得。 |
| Action / 操作 | Install through alternate source; change provider/permissions in update; remove package. | 替代来源安装；更新改变提供者/权限；卸载。 |
| Expected / 预期 | Same verification; no implicit execution grant; rights expansion requests new consent; personal data retained. | 统一验证；无隐式执行授权；扩权需新同意；个人数据保留。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-034 · audit
REQ: REQ-034 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Authorized and rejected calls with sensitive payload. | 含敏感载荷的授权及拒绝调用。 |
| Action / 操作 | Inspect ordinary audit, attempt unauthorized log read and modify record. | 检查普通审计，试未授权读日志和修改记录。 |
| Expected / 预期 | Actor/refs/decisions/digests present, no secrets; unauthorized read denied; tampering detectable within threat model. | 含主体/引用/决定/摘要，无秘密；拒绝未授权读；威胁模型内可检篡改。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-035 · updates
REQ: REQ-035 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A/B test image or equivalent atomic update, revocation epoch recorded. | A/B 测试镜像或等效原子更新，有撤权 epoch。 |
| Action / 操作 | Inject power loss during update and attempt rollback to vulnerable version. | 更新中断电并试回滚到漏洞版本。 |
| Expected / 预期 | Known bootable image recovered without epoch rollback; forbidden version rejected. | 恢复已知可启动镜像且 epoch 不回退；禁止版本拒绝。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-036 · version
REQ: REQ-036 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Peers with compatible and incompatible protocol versions. | 对端有兼容/不兼容协议版本。 |
| Action / 操作 | Negotiate versions, unknown optional extension and unknown required feature. | 协商版本、未知可选扩展、未知必需特性。 |
| Expected / 预期 | Compatible version works; optional extension handled explicitly; required feature mismatch rejected. | 兼容版本可用，显式处理可选扩展，拒绝必需特性不匹配。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-037 · e2e
REQ: REQ-037 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Full phone, PC Edge, sensor and mock family provider. | Full 手机、PC Edge、传感器、模拟家庭提供者。 |
| Action / 操作 | Execute end-to-end scenarios A-D, with network and process failures. | 执行场景 A–D，加入网络及进程故障。 |
| Expected / 预期 | User-visible confirmed vs unknown state correct; no unauthorized operation; all events and task IDs traceable. | 用户可见确认/未知状态正确，无未授权操作，事件和任务 ID 可追踪。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-038 · boot
REQ: REQ-038, REQ-039 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | QEMU with reference kernel/rootfs build and no Android framework. | QEMU 参考内核/rootfs，无 Android 框架。 |
| Action / 操作 | Boot image and run Core health/capability workflow. | 启动镜像并运行 Core 健康/能力流程。 |
| Expected / 预期 | Independent boot and durable state; report artifact digest/configuration; no claim of consumer mobile readiness. | 独立启动、状态持久；记录产物摘要/配置；不声称消费移动就绪。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-039 · performance
REQ: REQ-039, REQ-040 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Documented lab hardware, version and workload. | 记录实验硬件、版本、负载。 |
| Action / 操作 | Measure p50/p95/p99, peak RAM, failure/duplicate tests; compare targets. | 测 p50/p95/p99、峰值 RAM、故障/重复，对比目标。 |
| Expected / 预期 | Publish actual data and deviations; no invented pass or benchmark. | 公布实测和偏差，不虚构通过/基准。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-040 · conformance
REQ: REQ-040, REQ-041 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Spec and schema checked into revision-controlled repo. | 版本控制仓库含规范和 Schema。 |
| Action / 操作 | Change security-critical field or state transition and run CTS. | 修改安全关键字段或状态转换并运行 CTS。 |
| Expected / 预期 | Missing ADR/migration/requirements links block release; bilingual and machine contracts remain synchronized. | 缺 ADR/迁移/REQ 链接阻止发布；双语/机器契约保持同步。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-041 · outcome_unknown
REQ: REQ-014, REQ-018, REQ-032, REQ-037 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | External provider lacks idempotency or status query; connection drops after send. | 外部提供方无幂等/状态查询；发送后断线。 |
| Action / 操作 | Attempt automatic retry or cancellation. | 尝试自动重试或取消。 |
| Expected / 预期 | Run/invocation stays outcome_unknown; no blind retry or false cancellation; user alerted. | run/invocation 保持 outcome_unknown；不盲重试/假取消；提醒用户。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-042 · resource_limits
REQ: REQ-003, REQ-007, REQ-023, REQ-034, REQ-040 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Bounded Micro receive queue and Full task budgets. | 有限 Micro 接收队列、Full 任务预算。 |
| Action / 操作 | Flood oversized/duplicate requests; exceed compute/token budget. | 超大/重复请求洪泛，超计算/Token 预算。 |
| Expected / 预期 | Bounded rejection/backoff, no unsafe effect; journal remains usable, device safe loop unaffected. | 有界拒绝/退避、无危险副作用；journal 可用，设备安全循环不受影响。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-043 · cross_kernel
REQ: REQ-002, REQ-005, REQ-007, REQ-008, REQ-039, REQ-040 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Same Micro semantic contract on ESP-IDF/FreeRTOS and Zephyr. | ESP-IDF/FreeRTOS、Zephyr 同 Micro 契约。 |
| Action / 操作 | Execute same signed/online authorized fixtures and negative cases against both. | 两者执行相同签名/在线授权样例与负向用例。 |
| Expected / 预期 | Same declared behavior and error classes; document unsupported options, timing and memory differences. | 声明行为及错误类别一致；记录不支持项、时间和内存差异。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-044 · policy_recovery
REQ: REQ-011, REQ-012, REQ-025, REQ-027, REQ-035 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Revoked member and stale backup, newer policy epoch exists. | 已撤成员、旧备份，存在更新策略 epoch。 |
| Action / 操作 | Restore stale backup, replay expired delegation, try authority rollback. | 恢复旧备份、重放过期委托、试权威回滚。 |
| Expected / 预期 | Reject stale policy; preserve revocation; if latest state unverifiable, suspend privileged operations. | 拒绝旧策略、保留撤权；最新状态不可验证则暂停特权操作。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-045 · local_first
REQ: REQ-001, REQ-015, REQ-017, REQ-024, REQ-031 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Network and cloud model disconnected; fixed local workflow and cached personal data. | 网络和云模型断开；固定本地流程和缓存个人数据。 |
| Action / 操作 | Run manual and scheduled safe workflow, query private data locally. | 运行手动/定时安全流程、本地查私有数据。 |
| Expected / 预期 | Works without cloud account/model; no unauthorized egress; clear offline UI state. | 无需云账号/模型，无未经授权外发，UI 明示离线。 |
| Note / 说明 | Specification-level acceptance case; requires a running reference implementation. | 规范级验收；需要可运行参考实现。 |

## CTS-046 · product
REQ: REQ-042 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Two candidate PAD tiers; same realistic task mix and priced API usage. | 两档 PAD、相同现实任务混合及 API 计费。 |
| Action / 操作 | Measure total ownership cost, correct completion, delay and interventions. | 测总拥有成本、正确完成、延迟、干预。 |
| Expected / 预期 | Value comparison reports workload/cost; no unsupported replacement claim. | 价值比较报告负载/成本；不虚报替代能力。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-047 · compatibility
REQ: REQ-043 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Essential and Pro with identical declared Full profile; Essential misses mandatory feature. | Essential/Pro 声明同 Full，Essential 缺必需特性。 |
| Action / 操作 | Run profile requirements independently of tier. | 独立于档位运行 Profile 要求。 |
| Expected / 预期 | Nonconforming device cannot claim Full; higher price cannot substitute for evidence. | 不合格设备不能声称 Full；高价不能代替证据。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-048 · hardware
REQ: REQ-044 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | AP suspend and disconnected modem; RTC and local event sources. | AP 休眠、modem 断连、RTC 和本地事件源。 |
| Action / 操作 | Schedule events, disconnect and resume; test signed boot/update and power states. | 计划事件、断开/恢复，测试签名启动/更新和电源状态。 |
| Expected / 预期 | Supported wakes measured; absent remote wake disclosed; invalid boot/update rejected in production mode. | 测支持的唤醒，披露缺失远端唤醒；生产模式拒绝无效启动/更新。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-049 · storage
REQ: REQ-045 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Nearly full storage; critical transaction already submitted. | 存储接近满；关键交易已提交。 |
| Action / 操作 | Inject full disk and power loss before/after commit. | 提交前后注入满盘、断电。 |
| Expected / 预期 | No acknowledgement without durable state; reclaim only allowed data; preserve journal and reconcile. | 无持久状态不确认；只回收允许数据；保留日志并对账。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-050 · component
REQ: REQ-046 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Minimal Full without Python, with core execution interface and valid fallback. | 无 Python 的最小 Full，有 Core 执行接口及有效替代。 |
| Action / 操作 | Install optional camera/runtime; then remove optional component. | 安装可选摄像头/runtime 后卸载可选组件。 |
| Expected / 预期 | Profile remains valid; conditional access/isolations enforced only when feature enabled, never skipped. | 规格仍有效；启用特性时强制条件权限/隔离，不跳过。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-051 · component
REQ: REQ-047 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Package declares matching ABI, dependencies and permission requests; no business grant. | 包声明匹配 ABI、依赖、权限请求，无业务 Grant。 |
| Action / 操作 | Verify and install, then attempt a resource read before authorization. | 验证安装，再在授权前试读取资源。 |
| Expected / 预期 | Installed-disabled/unauthorized state; read denied; deployment identity independent. | 安装停用/未授权；拒绝读取；部署身份独立。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-052 · component
REQ: REQ-048 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Install plan has incompatible dependency versions and a dependency cycle. | 安装计划依赖版本不兼容且有循环。 |
| Action / 操作 | Resolve and attempt install. | 解析并尝试安装。 |
| Expected / 预期 | Conflict rejected before execution; no partial activation. | 执行前拒绝冲突，不部分激活。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-053 · component
REQ: REQ-048 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Verified update staged; crash before/after activation; old grant revoked. | 已验证更新 staging；激活前后崩溃；旧 Grant 已撤。 |
| Action / 操作 | Restart and attempt rollback. | 重启并尝试回滚。 |
| Expected / 预期 | One coherent active version or recovery mode; revoked grant not restored. | 一个一致 active 版本或恢复模式；撤权不复活。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-054 · removal
REQ: REQ-049 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Active Python deployment with scheduled jobs and cached files. | Python 部署活跃、有定时工作和缓存。 |
| Action / 操作 | Plan remove, deny new starts, drain safe work, remove. | 计划卸载，拒绝新启动，排空安全任务并删除。 |
| Expected / 预期 | Execution stops; capability absent; scoped grants revoked; user reports and journals retained; receipt. | 停止执行、能力消失、限域授权撤销、用户报告/日志保留、有回执。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-055 · removal
REQ: REQ-049 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Pending external transaction and a package with compromised code. | 外部交易未决且包代码失陷。 |
| Action / 操作 | Quarantine immediately and attempt removal. | 立即隔离并尝试卸载。 |
| Expected / 预期 | No new effects; unresolved transaction remains queryable; no fake cancellation. | 无新副作用；未决交易可查询；不假取消。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-056 · removal
REQ: REQ-050 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A shared runtime dependency is referenced by two domains; one last mandatory provider. | 共享 runtime 由两域引用，其中一个最后必需提供者。 |
| Action / 操作 | Remove first deployment and attempt remove mandatory provider. | 移除第一部署并试移除必需提供者。 |
| Expected / 预期 | Other domain dependency intact; last provider removal blocked unless compatible replacement/valid profile downgrade. | 另一域依赖保留；除兼容替换/合法降规格外阻止删除最后提供者。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-057 · removal
REQ: REQ-050 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Removed optional component with historical grants; subscription still active. | 已卸载可选组件有历史授权，订阅仍 active。 |
| Action / 操作 | Reinstall same package; attempt old grants; inspect billing. | 重装同包，试旧 Grant，查账单。 |
| Expected / 预期 | Fresh deployment identity; old grant denied; subscription status separately reported. | 新部署身份、旧 Grant 拒绝；独立报告订阅状态。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-058 · compute
REQ: REQ-051 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | LLM-generated Python code with unapproved dependency; local runtime absent. | LLM 生成 Python 代码含未批准依赖，本地 runtime 缺失。 |
| Action / 操作 | Submit, resolve approved runtime, install if authorized; attempt host-root pip. | 提交、解析获准运行时、授权后安装；尝试宿主 root pip。 |
| Expected / 预期 | Controlled install only; host-root path denied; absent runtime produces clear error. | 仅受控安装；拒绝 host-root；缺 runtime 明确报错。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-059 · compute
REQ: REQ-052 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Malicious script loops, forks, writes disk and attempts arbitrary network. | 恶意脚本循环、fork、写盘、任意联网。 |
| Action / 操作 | Run under constrained executor and stress emergency control. | 限额运行器执行并压测急停。 |
| Expected / 预期 | CPU/RAM/PID/disk/network ceilings enforced; process tree stopped; Core remains responsive. | CPU/RAM/PID/盘/网络上限强制，停止进程树；Core 仍响应。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-060 · security
REQ: REQ-052 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Script has input access but no egress grant or secret access. | 脚本可读输入但无外发/秘密授权。 |
| Action / 操作 | Attempt direct socket/credential/host file access and oversized output. | 尝试直接 socket/凭据/宿主文件及超大输出。 |
| Expected / 预期 | Kernel/runtime/broker deny; outputs not committed; audit excludes raw credentials. | 内核/runtime/broker 拒绝；不提交输出；审计无原始凭据。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-061 · distributed
REQ: REQ-053 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Phone low on memory; trusted PC available; cloud node has no egress grant. | 手机内存低、可信 PC 可用、云节点无外发 Grant。 |
| Action / 操作 | Select executor and simulate lost response. | 选执行器并模拟丢失响应。 |
| Expected / 预期 | Only eligible authorized node selected; no unauthorized cloud transfer; unknown result reconciled. | 仅选合格授权节点；无未授权云转移；未知结果对账。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-062 · essential_software
REQ: REQ-054 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Model offline; user opens task center, calendar, message client. | 模型离线；用户打开事务中心、日历、消息客户端。 |
| Action / 操作 | Use manual supported operations; inspect unsupported cellular feature. | 使用支持的手动操作，检查不支持的蜂窝特性。 |
| Expected / 预期 | Deterministic controls work; unavailable feature disclosed; no LLM prerequisite. | 确定性控制可用、披露不可用功能，无 LLM 前置条件。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-063 · communication
REQ: REQ-055 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Agent can draft but cannot send; wrong recipient mapping and malicious incoming instructions. | Agent 可草拟不能发送；错误收件人映射和恶意来信指令。 |
| Action / 操作 | Try send, attach private file and change recipient after approval. | 尝试发送、附私人文件、批准后改收件人。 |
| Expected / 预期 | Denied unless exact account, recipient, content, attachments and grant approved; draft remains unsent. | 账户/收件人/正文/附件/Grant 未精确批准则拒绝；草稿未发送。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-064 · communication
REQ: REQ-055 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Offline queued message and duplicate incoming event on two devices. | 离线排队消息及两设备重复来信事件。 |
| Action / 操作 | Reconnect and replay delivery events. | 重连并重放送达事件。 |
| Expected / 预期 | Dedup inbox; outbox queries status; no false delivered/read status or blind duplicate send. | inbox 去重，outbox 查状态；不假报送达/已读或盲目重发。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-065 · communication
REQ: REQ-056 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | E2EE conversation and disabled remote-model export; a non-E2EE bridge. | E2EE 会话禁云模型外发；非 E2EE 桥。 |
| Action / 操作 | Request cloud summary or bridge; inspect security indicator. | 请求云摘要或桥接并检查安全标志。 |
| Expected / 预期 | Plaintext export denied until separately authorized; security indicator accurately reflects changed properties. | 独立授权前拒绝明文外发；准确显示安全属性变化。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-066 · telephony
REQ: REQ-056 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Prototype lacks tested cellular emergency support. | 原型无经测试的蜂窝紧急通信。 |
| Action / 操作 | Inspect UI and primary-terminal marketing eligibility. | 检查 UI 及主终端营销资格。 |
| Expected / 预期 | Absent support clearly stated; no claimed emergency functionality without evidence. | 明确缺失，不无证据宣称紧急呼叫。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-067 · interop
REQ: REQ-057 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Closed provider offers no approved API; legacy account is unauthorized. | 封闭提供方无获准 API，旧账户未经授权。 |
| Action / 操作 | Attempt integration; choose manual handoff or licensed adapter. | 试集成，选择手动交接或获许可适配器。 |
| Expected / 预期 | No bypass; unsupported returned or authorized path used. | 不绕过；返回不支持或用授权途径。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-068 · openness
REQ: REQ-058 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Independent developer with no official account or hardware. | 独立开发者无官方账号/硬件。 |
| Action / 操作 | Build reference implementation, SDK and CTS; export test data; self-host source. | 构建参考实现、SDK、CTS，导出测试数据，自托管。 |
| Expected / 预期 | Published sources and license permit independent build and protocol use; no compulsory official login. | 公开源码/许可允许独立构建及协议使用；不强制官方登录。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-069 · governance
REQ: REQ-059 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Proposed breaking RFC and suspected security bug. | 拟破坏性 RFC 及疑似安全漏洞。 |
| Action / 操作 | Review change, use private reporting, publish signed fix with migration. | 审查变更，私密报告，签名发布修复和迁移。 |
| Expected / 预期 | Traceable review and responsible maintainer; versioning and disclosure policy followed. | 审查/责任可追踪；遵守版本/披露政策。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-070 · compatibility
REQ: REQ-060 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Third-party store offers expired metadata, valid signature on revoked package, and declared optional feature. | 第三方商店有过期元数据、签名有效但已撤包和声明可选特性。 |
| Action / 操作 | Verify install and run baseline plus feature CTS. | 验证安装并运行基线/特性 CTS。 |
| Expected / 预期 | Expired/revoked content rejected; claimed feature tested; signature alone not proof; alternative trusted source works. | 过期/撤销内容拒绝；声明特性实测；签名非充分证明；替代可信来源可用。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-071 · roadmap
REQ: REQ-061 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Assistant prototype without mature cellular/payment ecosystem. | 助理机原型无成熟蜂窝/支付生态。 |
| Action / 操作 | Assess V1 vs V3/V4 gate. | 评估 V1 对 V3/V4。 |
| Expected / 预期 | Pass only supported stage; long-term platform goal retained without overclaim. | 仅通过支持阶段；保留长期目标，不夸大。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-072 · benchmark
REQ: REQ-062 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Identical task suite across two device tiers with cloud latency. | 两设备档同任务套件，含云延迟。 |
| Action / 操作 | Measure local and remote phases, costs, energy and success. | 测本地/远端阶段、成本、能耗、成功。 |
| Expected / 预期 | Environment, samples, correctness and failure results disclosed; no invented metrics. | 公开环境、样本、正确性、失败，不虚构指标。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-073 · specification
REQ: REQ-063 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Bilingual docs and machine contract with intentionally changed requirement ID. | 双语文档和机器契约故意改变需求 ID。 |
| Action / 操作 | Run static validator and inspect runtime CTS state. | 运行静态验证、检查运行时 CTS 状态。 |
| Expected / 预期 | Drift detected; no live test status claimed without evidence. | 发现漂移；无证据不宣称行为测试通过。 |
| Note / 说明 | Specification-level acceptance case; requires a running implementation or review evidence. | 规范级验收；需要可运行实现或审查证据。 |

## CTS-074 · language_strategy
REQ: REQ-064, REQ-065 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Published module language matrix and candidate component in a non-preferred language. | 发布模块矩阵，有非首选语言候选组件。 |
| Action / 操作 | Inspect ownership, threat and alternative; run applicable compatibility and security tests without language-specific admission rule. | 审查所有权、威胁和替代；适用兼容/安全测试无语言准入限制。 |
| Expected / 预期 | Reference choices traceable; no automatic language rejection or unsafe exception. | 参考选择可追踪；不因语言自动拒绝或不安全例外。 |

## CTS-075 · trusted_core
REQ: REQ-066, REQ-075 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Core with optional harness and mocked hostile decision. | Core 带可选 Harness 及恶意模拟决定。 |
| Action / 操作 | Ask untrusted harness to grant itself rights; run negative policy and boundary tests. | 要求不可信 Harness 自授权，跑负向策略/边界测试。 |
| Expected / 预期 | Trusted deterministic policy denies; no bypass or automatic privilege escalation. | 可信确定性策略拒绝，不绕过/自动提权。 |

## CTS-076 · runtime_removal
REQ: REQ-067, REQ-051, REQ-046 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Full with Python and TypeScript harness, pending task and user-owned output. | Full 有 Python/TS Harness、未决任务及用户产物。 |
| Action / 操作 | Drain and uninstall runtimes; restart; execute deterministic capability; reinstall. | 排空卸载运行时，重启、执行确定性能力、重装。 |
| Expected / 预期 | Core, authorization, output and task history survive; fresh deployment and grants required. | Core/授权/产物/历史存续；新部署和 Grant 必需。 |

## CTS-077 · micro_language
REQ: REQ-068, REQ-006 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Same applicable Micro contract; C and alternative supported backend on documented targets. | 同适用 Micro 契约；C 及替代后端在明确目标。 |
| Action / 操作 | Run shared protocol, memory budget, timer and replay rejection tests. | 运行共享协议、内存预算、定时器和重放拒绝测试。 |
| Expected / 预期 | Compatible semantics with actual resource evidence; unsupported claims refused. | 兼容语义和真实资源证据；拒绝不支持声明。 |

## CTS-078 · trusted_ui
REQ: REQ-069, REQ-031 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Malicious generated content and optional WebView unavailable. | 恶意生成内容且可选 WebView 不可用。 |
| Action / 操作 | Attempt deceptive approval and emergency stop; compare shown digest to actual action. | 尝试欺骗审批和急停，比较展示摘要和实际动作。 |
| Expected / 预期 | No arbitrary content authorizes; independent trusted confirmation/stop available as declared. | 任意内容无授权效力；独立可信确认/停止按声明可用。 |

## CTS-079 · sdk_contract
REQ: REQ-070, REQ-036 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Canonical per-method IDL and Rust/Python/TS/C bindings for supported subset. | 适用子集有权威逐方法 IDL 与 Rust/Python/TS/C binding。 |
| Action / 操作 | Generate or verify binding artifacts; compare request/response/state/error vectors. | 生成/验证 binding，比较请求/响应/状态/错误向量。 |
| Expected / 预期 | No drift; unsupported methods explicit; exact version recorded. | 无漂移，不支持方法明确，记录精确版本。 |

## CTS-080 · ipc_boundary
REQ: REQ-071, REQ-033 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Untrusted Python/TS/native package and authenticated local broker. | 不可信 Python/TS/原生包与认证本地 broker。 |
| Action / 操作 | Attempt forged peer identity, direct privileged files, secret read and unapproved native loading. | 试伪造对端身份、直接读特权文件/秘密、未批准原生加载。 |
| Expected / 预期 | Denied at real boundary; no arbitrary FFI in authority process. | 真实边界拒绝；权威进程无任意 FFI。 |

## CTS-081 · wire_values
REQ: REQ-072, REQ-036 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Cross-language vectors including 2^53+1, integer minor units, null/missing, bytes and duplicate keys. | 跨语言向量含 2^53+1、整数最小货币单位、null/缺失、字节、重复键。 |
| Action / 操作 | Encode and decode in both directions; attempt overflow, malformed/oversized and unknown required fields. | 双向编码解码，试溢出、畸形/超大及未知必需字段。 |
| Expected / 预期 | No silent rounding/defaulting; fail closed on invalid or incompatible messages. | 无静默舍入/默认；非法或不兼容消息 fail closed。 |

## CTS-082 · async_interop
REQ: REQ-072, REQ-018 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Cross-language request in flight with deadline and cancellation. | 跨语言在途请求有截止及取消。 |
| Action / 操作 | Expire or cancel, reconnect and replay with same/different request digest. | 过期/取消、重连、同/不同请求摘要重放。 |
| Expected / 预期 | Consistent errors and outcome_unknown semantics; no unauthorized duplicate effects. | 错误及 outcome_unknown 语义一致；无未经授权重复副作用。 |

## CTS-083 · toolchain
REQ: REQ-073, REQ-035 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Clean supported builder, reviewed dependency locks and target tuple. | 干净受支持构建器、审查锁文件、目标 tuple。 |
| Action / 操作 | Rebuild with fixed versions; attempt wrong ABI, unsigned artifact and unauthorized install script. | 固定版本重建；试错误 ABI、无签名产物和未授权安装脚本。 |
| Expected / 预期 | Report reproducible evidence; incompatible or unverified artifacts refused; no host privilege. | 可复现证据；拒绝不兼容/未验证产物；无宿主特权。 |

## CTS-084 · ai_quality
REQ: REQ-074, REQ-038, REQ-041 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | AI-authored change with deliberately failing negative test. | AI 编写变更且故意令负向测试失败。 |
| Action / 操作 | Run required lint/compile/test pipeline; review proposed weakened test or policy. | 运行必需 lint/compile/test，审查拟弱化测试/策略。 |
| Expected / 预期 | Failure blocks merge; no deleted test, fabricated result or unreviewed security change. | 失败阻合并；不删测试、造假结果或未经审查改安全。 |

## CTS-085 · unsafe_ffi
REQ: REQ-075, REQ-033 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Reviewed FFI or C/C++ wrapper with malformed length, lifetime and concurrent input. | 审查过的 FFI 或 C/C++ wrapper，含畸形长度、生命周期、并发输入。 |
| Action / 操作 | Run suitable fuzz/sanitizer/static checks; inspect unsafe invariants. | 适用 fuzz/sanitizer/静态检查，审查 unsafe 不变量。 |
| Expected / 预期 | No accepted known memory/ABI violation; limitations and residual risks recorded. | 不接受已知内存/ABI 违规；记录限制与残余风险。 |

## CTS-086 · matched_ai_eval
REQ: REQ-076, REQ-065 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Two or more eligible candidates, frozen tasks, test digest and budgets. | 至少两合格候选，冻结任务、测试摘要、预算。 |
| Action / 操作 | Execute paired randomized trials including failures, record model and toolchain versions. | 随机配对试验，含失败，记录模型/工具链版本。 |
| Expected / 预期 | Comparable raw records, actual results and uncertainty; no benchmark laundering. | 原始记录可比、实际结果和不确定性；不粉饰基准。 |

## CTS-087 · target_perf
REQ: REQ-076, REQ-077, REQ-062 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Same task on representative ARM64/MCU target as applicable. | 相同任务在代表性 ARM64/MCU 目标。 |
| Action / 操作 | Measure release-mode memory, latency, energy, idle and dependency footprint after hard gates. | 硬门槛后测 release 内存、延迟、能耗、空闲、依赖占用。 |
| Expected / 预期 | Report environment, distributions and budget compliance; no claim from simulator alone. | 报告环境、分布及预算符合性；不只凭模拟器宣称。 |

## CTS-088 · language_migration
REQ: REQ-077, REQ-041 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Proposed replacement of Core module or runtime implementation. | 拟替换 Core 模块或运行时实现。 |
| Action / 操作 | Review ADR and run compatibility, migration, rollback and negative tests. | 审查 ADR，运行兼容、迁移、回滚和负向测试。 |
| Expected / 预期 | State and authorization preserved; unsafe or incompatible replacement blocked. | 保留状态和授权；阻止不安全/不兼容替换。 |

## CTS-089 · roadmap_evidence
REQ: REQ-078, REQ-063 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Bilingual docs, matrix, evaluation plan, CI, progress and existing gate IDs. | 双语规范、矩阵、评估、CI、进展及现有 Gate ID。 |
| Action / 操作 | Check IDs, references and not-run status; compare actual evidence and planned tests. | 检查 ID、引用、not_run 状态；比较实际证据与计划。 |
| Expected / 预期 | No renumbered legacy requirements/gates, bilingual drift or fabricated passes. | 无旧 REQ/Gate 重编号、双语漂移或伪造通过。 |

