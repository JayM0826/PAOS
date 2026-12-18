# PAOS v0.5 · 118 项验收规范中英对照 | Bilingual acceptance cases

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
REQ: REQ-042, REQ-061 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A V1 assistant prototype and a desktop port have no cellular or mobile payment evidence. | V1 助理机原型和桌面移植均无蜂窝通信或移动支付证据。 |
| Action / 操作 | Review the desktop port against its Profile and evaluate a separate claim to replace a primary phone. | 按桌面设备的运行规格评审移植，另行评估替代主力手机的主张。 |
| Expected / 预期 | Require applicable port tests only for desktop conformance. Keep the V1 assessment separate. Reject the unsupported mobile replacement claim. | 桌面合规只要求适用的移植测试，V1 单独评估。拒绝缺乏证据的移动替代主张。 |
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

## CTS-090 · profile_portability
REQ: REQ-079, REQ-005, REQ-043, REQ-066 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | An existing x86_64 PC and an off-the-shelf ARM64 board are Full candidates with the same Core interfaces. An Edge device shares one processor model. Neither candidate requires PAOS ONE hardware. | 一台现有 x86_64 电脑和一块市售 ARM64 板卡作为 Full 候选机，实现相同的核心接口。另有一台 Edge 设备采用与其中一台相同的处理器。两台候选机均无需 PAOS ONE 硬件。 |
| Action / 操作 | Verify the board support code uses the platform interfaces. Run the same local task on both Full boards, retry after restart, revoke access and retry again. Request an undeclared Full feature on Edge. | 核对板级代码是否使用平台接口。在两台 Full 候选机上执行相同的本地任务，重启后重试，撤权后再次尝试。在 Edge 上请求未声明的 Full 特性。 |
| Expected / 预期 | Each Full board retains one receipt and one quota charge and denies the revoked retry. Edge reports the unsupported feature. No board-specific code takes over policy decisions. Processor model and price confer no rights. | 每台 Full 候选机只保留一份回执且只扣一次额度，撤权后拒绝重试。Edge 明确报告不支持。板级代码不接管策略裁决，处理器型号和价格均不带来额外权限。 |

## CTS-091 · board_manifest
REQ: REQ-080, REQ-006, REQ-007, REQ-044 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Two board revisions share an architecture but differ in storage and wake wiring. Each has a manifest and board support package. | 两版主板架构相同，存储和唤醒接线不同，各有清单和板级支持包。 |
| Action / 操作 | Compare the observed hardware and image with the versioned BSP and manifest. Swap revisions, omit a required driver and declare unverified isolation. Request a capability without a grant. | 将实测硬件及镜像与版本化的板级支持包（BSP）和清单比对。再交换主板修订版、移除必需驱动、声明未经验证的隔离特性，并在没有授权时请求调用能力。 |
| Expected / 预期 | The exact match identifies supported drivers and limits. Mismatches or missing prerequisites block admission. Unverified isolation cannot be claimed. The manifest grants no execution rights. | 正确匹配时可确定适用驱动及限制。版本不符或缺少前置条件时拒绝准入，不宣称未经验证的隔离能力。清单不授予执行权。 |

## CTS-092 · reference_desktop
REQ: REQ-081, REQ-042, REQ-044, REQ-067 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A PAOS ONE desktop prototype has a compute module, carrier, external power, local storage, display, physical controls and a documented alternative module. | PAOS ONE 桌面样机配有计算模块、底板、外接电源、本地存储、显示屏和实体控件，另有文档列明的替代模块。 |
| Action / 操作 | Check each replacement against the connector, power, mechanical and software limits. Boot both compatible options offline without a model, cancel a pending read and test the recovery path. Remove a required control and repeat. | 按接插件、供电、机械和软件限制检查替代模块。在两种兼容配置下均不使用模型离线启动，取消待执行的读取并测试恢复路径。再移除一个必需控件并复测。 |
| Expected / 预期 | The interaction and cancellation work across suppliers. Restart shows no execution of the cancelled read. A missing control blocks the affected operation and the matching hardware claim. | 不同供应商的配置均能完成交互和取消，重启后确认已取消的读取未执行。缺失控件时阻止相关操作，不得宣称相应硬件能力。 |

## CTS-093 · open_design_package
REQ: REQ-082, REQ-058, REQ-059 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A reference revision publishes editable schematics, board layout, bill of materials, enclosure sources, build notes and a rights inventory covering third-party parts. | 某参考修订版公布可编辑原理图、布线文件、物料清单、外壳源文件、构建说明和涵盖第三方部件的权利清单。 |
| Action / 操作 | Regenerate manufacturing outputs and follow assembly and test instructions from a clean checkout. Check modification, fabrication and redistribution rights. Repeat with a missing source, an undocumented binary and a restricted file. | 从干净检出重新生成制造文件，按说明组装并测试。核对修改、制造和再分发权利。再分别引入缺失的源文件、未披露的二进制依赖和受限文件。 |
| Expected / 预期 | Each output traces to its revision and permitted inputs. Undisclosed gaps prevent an open-design claim. Restricted material is excluded from redistribution and its dependency and limitations are visible. | 各产物可追溯至相应修订版与获准使用的输入。存在未披露缺口时不得声称设计开放。受限材料不随包再分发，明确披露依赖关系及限制。 |

## CTS-094 · extension_lifecycle
REQ: REQ-083, REQ-008, REQ-022, REQ-050 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | An extension slot has declared power and bus limits. A read-only sensor, simulated incompatible module and replacement sensor have distinct identities. | 扩展槽声明供电与总线限制。只读传感器、模拟的不兼容模块和替代传感器具有不同身份。 |
| Action / 操作 | Check electrical, mechanical, driver and isolation constraints before activation. Admit the compatible sensor with consent, simulate removal during a read, then insert the replacement and retry with the prior grant. | 启用前核对电气、机械、驱动与隔离限制。经确认接入兼容传感器，模拟读取期间移除，再插入替代传感器并用旧授权重试。 |
| Expected / 预期 | The incompatible module stays inactive. Removal stops new calls, invalidates instance grants and preserves pending work with any uncertain outcomes recorded. The replacement requires fresh validation and authority. | 不兼容模块保持停用。移除后阻止新调用，使该实例的授权失效，保留未完成的工作并记录不确定的结果。替代传感器需要重新核验与授权。 |

## CTS-095 · owner_boot_policy
REQ: REQ-084, REQ-026, REQ-044, REQ-059 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A disposable development device has synthetic state, a vendor image, an owner-signed fork and a documented transition and recovery policy. | 可重置的开发设备上有虚构状态、厂商镜像、所有者签名的分支镜像和已说明的状态转换与恢复策略。 |
| Action / 操作 | Cancel an unlock request, then confirm it through the trusted path. Review erasure warnings, switch images and relock using the selected owner root. Try an image outside the new trust policy. | 取消一次解锁请求，再通过可信路径确认解锁。检查擦除风险提示，切换镜像并用选定的所有者信任根重锁。尝试加载新信任策略之外的镜像。 |
| Expected / 预期 | Cancellation leaves the prior state intact. Each confirmed transition displays its trust state, invalidates incompatible keys and grants and applies its declared data policy. The untrusted image is refused. The fork identifies its own origin. Relocking alone grants no official branding or certification. | 取消后原状态保持不变。每次确认转换后明确显示信任状态，使不兼容的密钥与授权失效，并执行声明的数据策略。拒绝不受信任的镜像。分支镜像注明自身来源，重锁本身不构成官方品牌许可或认证。 |

## CTS-096 · trusted_controls
REQ: REQ-085, REQ-008, REQ-030, REQ-069 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A physical prototype has an independent confirmation path, capture cutoffs, cancel and stop controls and a harmless simulated task. | 实物样机具有独立确认路径、采集切断开关、取消与停止控件以及无害模拟任务。 |
| Action / 操作 | Confirm a displayed task. Repeat with an expired prompt, a changed target and an ordinary UI acknowledgement. Exercise every fitted camera and microphone cutoff, cancel and stop while the assistant is unresponsive. | 确认界面所示的任务。分别测试提示过期、目标变更及普通界面代为确认。让助手失去响应，逐个测试已安装摄像头和麦克风的切断开关，以及取消与停止控件。 |
| Expected / 预期 | Only the fresh, unchanged task proceeds on deliberate trusted confirmation. Capture stops at each declared hardware boundary. Cancel and stop work independently of the assistant and an app cannot override them. | 只有提示未过期且内容未变的任务能在用户通过可信路径主动确认后执行。各路采集在声明的硬件边界停止。取消和停止不依赖助手，应用无法覆盖。 |

## CTS-097 · power_and_wake
REQ: REQ-086, REQ-007, REQ-017, REQ-044, REQ-062 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A metered board has a declared workload, energy and wake-latency budgets, a local timer and a separately permitted network wake source. | 接入测量仪器的板卡声明工作负载、能耗和唤醒延迟预算，具有本地定时器及另行授权的网络唤醒源。 |
| Action / 操作 | Measure idle, suspend, timed wake and task completion over repeated cycles. Disconnect networking and disable the model. Deny a wake source, miss an event and revoke a task grant before resume. | 多次测量空闲、休眠、定时唤醒及任务完成过程。断网并停用模型，拒绝一个唤醒源，模拟错过事件，在恢复前撤销任务授权。 |
| Expected / 预期 | Report energy, latency, missed events and sample count against the budgets. Local wake remains available offline. Recheck time, ownership, authority and pending results before dispatch. The revoked task stays blocked and missed work follows policy without duplication. Budget misses prevent a pass. | 对照预算报告能量、延迟、错过的事件及样本数。离线仍能本地唤醒。派发前复核时间、归属、授权和待确认结果。已撤权任务保持阻止，错过的任务按策略处理且不重复执行。超出预算不得判定通过。 |

## CTS-098 · board_image_recovery
REQ: REQ-087, REQ-035, REQ-045, REQ-048 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A disposable board has a healthy A slot, a candidate B image, a known recovery path and synthetic receipts with a revoked grant. | 可重置板卡有健康的 A 槽、待选 B 镜像、已知恢复路径以及带撤销授权的虚构回执。 |
| Action / 操作 | Try a wrong board revision, incompatible boot path or layout, insufficient recovery space, invalid signature and forbidden version. Cancel target confirmation. On an approved match interrupt staging, migration and health checks separately, then perform a clean retry. | 分别测试错误主板修订版、启动路径或布局不兼容、恢复空间不足、签名无效和禁用版本。取消目标确认。对匹配且获准的镜像分别在暂存、迁移和健康检查时中断，最后完整重试。 |
| Expected / 预期 | Rejected or unconfirmed targets receive no writes. Staging uses the inactive slot. Each failure returns to an allowed healthy slot or explicit recovery while preserving receipts, policy epochs and revocations. Only a healthy, migrated boot can become the default. | 被拒绝或未确认的目标没有写入。暂存使用非活动槽。每次失败后进入允许且健康的槽位或明确的恢复流程，保留回执、策略版本与撤权状态。只有迁移成功且健康的启动才能成为默认项。 |

## CTS-099 · build_provenance
REQ: REQ-088, REQ-058, REQ-073 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Two isolated builders share a pinned revision and recipe, locked tools, dependency digests, board description, BSP and firmware identities and a declared reproducibility boundary. | 两个隔离构建环境采用固定修订版和构建步骤、锁定工具、依赖摘要、板卡描述、板级支持包与固件标识，并明确可复现范围。 |
| Action / 操作 | Build both images, compare the declared common outputs and verify provenance. Repeat after changing a build input and after removing a dependency digest. | 分别构建镜像，对比声明可复现的产物并核对来源记录。再分别更改一个构建输入、删除一项依赖摘要后复测。 |
| Expected / 预期 | Reproducible outputs match. Signing and device-specific differences are explained without disclosing secrets. Changed or untraceable inputs invalidate prior evidence and prevent release under that identity. | 可复现产物一致，签名和设备特有差异单独说明且不泄露秘密。输入变化或不可追溯时原证据失效，不能沿用原标识发布。 |

## CTS-100 · third_party_conformance
REQ: REQ-089, REQ-046, REQ-060, REQ-068 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | An existing device and a third-party port target the same Profile. Only the port advertises an optional extension. Run the same suite on the reference design when it becomes available. | 一台市售设备与一个第三方移植版本声明相同的运行规格，只有移植版本声明一项可选扩展。自有参考整机可用后再对它执行相同的测试。 |
| Action / 操作 | Run mandatory vectors and positive and negative feature tests per target. Request the missing extension on the existing device. Repeat affected tests after a port revision disables a required interface. | 每个目标分别执行必选用例和已声明特性的正反测试。在市售设备上请求缺失的扩展。移植版本停用一个必需接口后复测受影响的功能。 |
| Expected / 预期 | Evaluate each port independently against identical mandatory criteria. Missing optional features return UNSUPPORTED. A failed extension loses its claim. A revision missing a required interface cannot inherit a pass. No port depends on reference hardware availability. | 按相同的必选标准独立评估每个移植。缺失的可选特性返回 UNSUPPORTED。扩展未通过不得宣称支持。缺少必需接口的修订版不能沿用原通过结论。任何移植均无需等待参考整机上市。 |

## CTS-101 · prototype_evidence
REQ: REQ-090, REQ-039, REQ-061, REQ-063, REQ-078 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A review packet contains a manifest check, a hosted Linux run, a QEMU run, an independent PC boot log and a board report with revision-specific gaps. | 评审材料含清单检查、Linux 宿主系统内运行记录、QEMU 运行记录、电脑独立启动日志及某修订版存在证据缺口的板卡报告。 |
| Action / 操作 | Map boot, trusted input, suspend, resume, update interruption and recovery records to WP-062, WP-070 and the applicable product milestones. Try claiming independent boot from a hosted run, a physical pass from simulation, Full or product acceptance from boot alone and another revision from a bench report. | 将启动、可信输入、休眠、唤醒、更新中断及恢复记录映射到 WP-062、WP-070 和适用产品里程碑。尝试用宿主运行证明独立启动、用仿真证明实机通过、仅凭启动宣称 Full 或整机合格，或将台架结论套用到另一修订版。 |
| Expected / 预期 | Reject all four overclaims. Record the exact target, revision, method and limits. Missing physical checks stay not_run and block the corresponding claims. G0–G7 and V0–V4 retain their original meaning. | 拒绝四种越界声明。逐项记录确切目标、修订版、方法和限制。缺少的实物检查保持 not_run，阻止对应声明。G0–G7 与 V0–V4 的原义不变。 |

## CTS-102 · target.build
REQ: REQ-091, REQ-092 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Two boards share a Profile. | 两块板使用同一运行规格。 |
| Action / 操作 | Build both, then remove mandatory authorization. | 分别构建，再移除必需授权模块。 |
| Expected / 预期 | Bind each digest to its board and reject the unsafe build. | 摘要绑定各自板卡，拒绝不安全构建。 |

## CTS-103 · target.boot
REQ: REQ-092, REQ-093 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A native image and a hosted pilot are available. | 已有原生镜像与宿主原型。 |
| Action / 操作 | Boot without a host and replay offline revocation checks. | 无宿主启动并重放离线撤权检查。 |
| Expected / 预期 | Only the independent boot with matching behavior qualifies for this check. | 仅独立启动且行为一致的结果通过本项检查。 |

## CTS-104 · intelligence.rating
REQ: REQ-094, REQ-095 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Two evaluators have the same frozen suite and configuration. | 两位评价者使用相同冻结题集与配置。 |
| Action / 操作 | Reproduce the vector and change quantization. | 复算各维成绩，再更换量化方式。 |
| Expected / 预期 | Check each lower bound against the published rule. Reject reuse on the new configuration. | 按公开规则核对各维下界，拒绝在新配置复用成绩。 |

## CTS-105 · intelligence.rating
REQ: REQ-094, REQ-095 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A high overall score lacks reasoning data. | 高总分记录缺推理维度。 |
| Action / 操作 | Request reasoning and try another standard version. | 请求推理能力并尝试另一版标准。 |
| Expected / 预期 | Neither the aggregate nor the other standard satisfies the request. | 总分和不同版本均不能满足需求。 |

## CTS-106 · intelligence.rating
REQ: REQ-096 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | An E1 claim and independent E3 report coexist. | 自述 E1 与独立复现 E3 并存。 |
| Action / 操作 | Require E3, revoke the report and retry after expiry. | 要求 E3，撤销报告并于过期后重试。 |
| Expected / 预期 | Only the valid E3 record qualifies. Neither revocation nor expiry permits reuse. | 仅有效 E3 合格，撤销或到期后均不可复用。 |

## CTS-107 · intelligence.rating
REQ: REQ-095, REQ-096 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A trusted report is available. | 已有可信报告。 |
| Action / 操作 | Alter the dataset digest, then substitute the issuer. | 分别篡改数据集摘要、替换签发者。 |
| Expected / 预期 | Reject both changes and retain a reviewable reason. | 两次均拒绝，保留可审核原因。 |

## CTS-108 · intelligence.scheduling
REQ: REQ-097, REQ-098 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Two eligible plans tie on price. | 两个方案同价。 |
| Action / 操作 | Reverse registry order, then remove egress permission from the preferred remote plan. | 颠倒注册顺序，再撤销首选远端方案的外发许可。 |
| Expected / 预期 | Same tie winner before revocation. No data reaches the excluded endpoint. | 撤销前选择稳定，撤销后该端点收不到数据。 |

## CTS-109 · intelligence.scheduling
REQ: REQ-097 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A pinned plan has a 6000 micro-USD ceiling. | 指定方案最高收费 6000 微美元。 |
| Action / 操作 | Try budgets of 6000 and 5999, then remove the grant. | 分别设置预算 6000、5999，再撤销授权。 |
| Expected / 预期 | Only the first authorized attempt qualifies. No silent substitution. | 仅首次已授权请求合格，不得暗中替换。 |

## CTS-110 · intelligence.scheduling
REQ: REQ-098, REQ-100 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | No eligible model is available. | 没有合格模型。 |
| Action / 操作 | Try required, optional with deterministic fallback and a dynamic target above its bound. | 依次尝试必需、带确定性降级的可选和越界的动态需求。 |
| Expected / 预期 | Return NO_MATCH, NO_MODEL and INVALID_TARGET respectively without dispatch. | 分别返回 NO_MATCH、NO_MODEL、INVALID_TARGET，均不派发模型。 |

## CTS-111 · intelligence.scheduling
REQ: REQ-099 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | Two requests compete for one reservation. | 两个请求争用一份预算。 |
| Action / 操作 | Race dispatch, interrupt the winner after send and retry. Separately revoke before send. | 并发派发，发送后中断胜者并重试，另测发送前撤权。 |
| Expected / 预期 | One reservation wins. Reconcile before retry without double charging. Pre-send revocation blocks dispatch. | 仅一次预留成功，重试先核对且不重复计费。发送前撤权则阻止派发。 |

## CTS-112 · service.intelligence
REQ: REQ-100 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A publisher submits all five modes. | 发布者提交五种模式。 |
| Action / 操作 | Validate each, then omit a mode, mix fields or invert bounds. | 逐项验证，再删除模式、混用字段或颠倒上下限。 |
| Expected / 预期 | Accept the valid declarations only. Reject the whole malformed revision. | 仅接受合法声明，非法版本整体拒绝。 |

## CTS-113 · service.intelligence
REQ: REQ-101 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A private revision is approved for a narrow audience. | 私有版本仅获小范围批准。 |
| Action / 操作 | Change a threshold or audience and try publishing with old approval. | 修改门槛或受众后沿用旧批准发布。 |
| Expected / 预期 | Require fresh review. Unauthorized discovery reveals no listing or thresholds. | 须重新审核，未授权查询看不到条目或门槛。 |

## CTS-114 · service.intelligence
REQ: REQ-101, REQ-102 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A legacy listing lacks declarations and a newer one is visible. | 旧条目缺声明，新条目可见。 |
| Action / 操作 | Select the legacy entry and invoke the new one with discovery permission alone. | 选择旧条目，另仅凭发现权调用新条目。 |
| Expected / 预期 | Block both. Neither missing data nor visibility grants execution. | 两次均阻止，缺失信息或可见性均不授予执行权。 |

## CTS-115 · service.intelligence
REQ: REQ-099, REQ-102 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | An embedded service discloses provider, data class and ceiling. | 内嵌服务披露供应商、数据类别与费用上限。 |
| Action / 操作 | Change provider after selection or withhold payment or egress permission. | 选择后更换供应商，或分别不授予支付、外发权限。 |
| Expected / 预期 | Require separate review and reject each unauthorized action without upload or charge. | 需单独审核，逐项拒绝未授权操作，不上传、不扣费。 |

## CTS-116 · intelligence.audit
REQ: REQ-103, REQ-104, REQ-105 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A settled decision has a restricted snapshot. | 已结算决策保有受限快照。 |
| Action / 操作 | Replay offline, try cross-domain access, then expire the snapshot. | 离线复算、跨域访问，再使快照过期。 |
| Expected / 预期 | Match the original choice and settlement without model calls or sensitive content. Deny other domains and mark expired inputs unverifiable. | 无需调用模型或读取敏感内容即可核对原选择与结算。拒绝跨域，过期输入标为无法验证。 |

## CTS-117 · service.discovery_parity
REQ: REQ-013, REQ-070, REQ-101, REQ-102 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | An independent third-party client and a built-in client have equal discovery and description permissions, no invocation grants and a fixed directory snapshot with two visible revisions and one hidden entry. | 独立第三方客户端与内置客户端具有相同的发现和详情读取权，均无调用权。固定目录快照含两个可见条目版本和一个隐藏条目。 |
| Action / 操作 | Run the same query, collect every page and describe the visible results. Compare by listing ID and revision. Attempt invocation from both clients. Revoke only the third-party discovery and description grants, then repeat the queries. | 使用相同条件查询，收集所有分页并读取可见条目详情。按条目标识和版本比对。双方尝试调用。仅撤销第三方客户端的发现和详情读取权，再次查询。 |
| Expected / 预期 | Both initially see exactly the two permitted revisions with identical source, verification state and permitted operation requirements. Ignore page order, cursors and UI ranking. Neither sees the hidden entry or can invoke. After revocation only the built-in client retains access. | 起初双方仅看到两个获准版本，来源、核验状态和获准披露的操作需求一致。忽略分页顺序、游标和界面排序。双方均看不到隐藏条目且无法调用。撤权后仅内置客户端保留访问权。 |

## CTS-118 · intelligence.placement
REQ: REQ-031, REQ-097, REQ-098, REQ-099 · Status / 状态: `not_run`

| Field / 字段 | English | 中文 |
|---|---|---|
| Setup / 前提 | A required operation has qualifying on-device, personal-domain and cloud plans in descending cost order. All fit the budget. Initially only the personal-domain endpoint has a transfer grant. | 必需推理操作有本机、个人域内另一设备和云端三个合格方案，成本依次降低，均在预算内。起初只有域内端点获准接收数据。 |
| Action / 操作 | Run local-first, then economy. Take the local model offline and enforce local-only. Pin the unapproved cloud plan. Explicitly authorize cloud transfer, select under economy and revoke it before dispatch. | 先按本机优先，再按经济模式选择。本机模型离线后限制为仅本机。随后指定未获准的云端方案。明确授权云端传输后以经济模式选择，并在派发前撤权。 |
| Expected / 预期 | Local-first selects the device and economy selects the authorized peer. Local-only and the unauthorized pin each yield NO_MATCH. Cloud becomes eligible only with explicit permission. Revocation invalidates the decision before send, with no upload or charge. Re-evaluate remaining eligible plans. | 本机优先选本机，经济模式选已授权的域内设备。仅本机和未授权的指定云端均返回 NO_MATCH。云端仅在明确授权后才有资格入选。派发前撤权使原决策失效，不上传、不扣费，重新评估其余合格方案。 |
