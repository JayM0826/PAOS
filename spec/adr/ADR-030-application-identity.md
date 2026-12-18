# ADR-030 | Application identity for local calls / 本地调用的应用身份

**Proposed · Owner review required / 提案 · 待负责人评审** · 2026-12-18 · G0/G1 · WP-002/011

[Architecture EN](../en/PAOS-Architecture-v0.5-en.md) · [架构中文](../zh/PAOS-Architecture-v0.5-zh.md) · [Contract / 契约](../contract.json) · [CTS candidates / 验收候选](../tests/acceptance.json)

REQ-001/009/012/014/023/034/041/047/049/050 · CTS-012/014/023/034/051/054/057/088 · `not_run`

[ADR-023](ADR-023-first-local-daemon.md) · [ADR-024](ADR-024-separate-linux-accounts.md) · [ADR-025](ADR-025-local-message-freshness-and-replay.md) · [Method review / 方法评审](../../docs/WP-002-LOCAL-METHOD-REVIEW.md)

## Observed boundary

The Linux mock checks the connecting account with `SO_PEERCRED`. Group membership permits socket access. The client checks the connected server UID. In the [inherited socket test](../../crates/paos-local/tests/local_daemon.rs), a same-UID child continued its parent's session without a handshake. It replayed a receipt before revocation and received `REVOKED` afterward. [Batch 3 evidence](../../PROGRESS.md) covers this specific handoff. Cross-account transfer and application isolation remain unverified.

Keep both existing account profiles explicitly scoped to the trusted mock. The following proposal changes no runtime, wire fields, storage, grant or permission. It covers only the fixed simulated `capability.invoke` reading. Administration, delegation, remote transport and real effects remain outside scope.

## Proposed trust sources

| Binding | Required independent source |
| --- | --- |
| User, device and domain | A trusted login and enrollment record, current domain membership and an explicit grant from its authority. A Linux UID is only an account constraint. |
| Application and release | A policy-approved package record matching the running code and publisher. A name, executable path or store listing supplies no authority. |
| Installation | A protected device-local registry binds a distinct deployment ID to that application, release, device and installation lifecycle. Installation confers no grant. |
| Harness and actor | A separately admitted Harness deployment and a server-owned mapping to an allowed actor in one domain. Model output, prompts and sender fields cannot select a more privileged actor. |
| Process | An isolated platform supervisor would have to identify the running instance across PID reuse, fork and exec, and attribute every complete message to its actual writer. |
| Session | The trusted endpoint binds that subject and process to the boot, daemon instance and connection. The client must independently verify its intended service before sending. Session possession alone is insufficient. |

### Admission, lifetime and replay

1. Default deny. Require both an admitted binding and an independent current observation for the entire message. Close on missing evidence, mixed writers, a changed process or a transferred descriptor. Inheritance, duplication and forwarding confer no delegation. A legitimate new process must obtain separate admission. A UID, PID, connection-time peer check or second read of the same socket credentials cannot establish the current writer. Where proof is unavailable, keep application admission disabled.
2. Retain ADR-025 freshness and session-local message uniqueness. Resolve route, run, task, issuer, grant and effective limits from current authority. Compare request declarations against them. At the serialized decision point, recheck membership, installation, actor, audience, capability, version, instance, scope, epoch, term, time, revocation and applicable resource, risk and budget restrictions. A restriction takes effect before the next dispatch or receipt disclosure. Unknown authority or time denies both.
3. Look up an invocation or scoped key only after authorization. Bind a receipt to the stable subject, deployment, release, Harness, grant, task, run, provider, capability instance/version, invocation, key and canonical arguments. Require current invocation and receipt access for replay. A conflicting authorized binding fails. An eligible replay consumes no additional call. A new call also needs quota. Keep transport messages, sessions and logical calls distinct.
4. Invalidate affected sessions on revocation, disablement, uninstall, upgrade, rollback or restart. Stop further use and retain user assets, audit and historical receipts under access controls. Previously disclosed data cannot be recalled. A changed release or installation requires review and fresh authorization. Never recycle deployment IDs. After restart require fresh admission and current authority including trustworthy time. An unchanged stable binding can then retry with a fresh message ID. Missing proof must never select the weaker profile.

### Alternatives, migration and review

Separate UIDs help isolate accounts but cannot resolve descriptor handoff. Client-declared package IDs, process names and PID lookup alone permit impersonation or stale attribution. Per-message process evidence still cannot stop a compromised authorized application acting as a proxy. Review platform isolation, peer and service evidence, message boundaries, lifecycle races, audit retention and disclosure risks before choosing any implementation. Record minimal decision metadata and rejection class without bodies or credentials.

A future rollout requires a separately reviewed version and migration. Stop old writers, terminate sessions and preserve the legacy route and records separately. Do not infer application identity from historical UID grants or import their receipts as application authority. Obtain new grants explicitly. On rollback disable the proposed route, close sessions and retain records for inspection. Never redirect a failed application request to the UID mock. The owner must approve the trust sources, enforcement point and compatibility plan before implementation.

## 已观察到的边界

Linux 模拟后台用 `SO_PEERCRED` 核验建立连接的账户。组成员资格允许访问套接字。客户端核验已连接的服务端 UID。[套接字继承测试](../../crates/paos-local/tests/local_daemon.rs)中，同 UID 子进程无需再次握手即可沿用父进程的会话。撤权前可重放回执，撤权后收到 `REVOKED`。[第三批证据](../../PROGRESS.md)仅覆盖这类转交。跨账户转交和应用隔离尚未验证。

现有两种账户配置仍限于受信本地模拟。提案只讨论固定的 `capability.invoke` 模拟读数，不改变运行时、报文字段、存储、授权或权限。管理操作、委托、远程传输和真实副作用均不在范围内。

## 拟议的信任来源

| 绑定对象 | 必须独立取得的依据 |
| --- | --- |
| 用户、设备与域 | 受信登录与登记记录、当前域成员资格和域权威的明确授权。Linux UID 只约束账户。 |
| 应用与版本 | 策略批准的软件包记录，须与运行代码及发布者相符。名称、可执行路径和商店条目均不赋权。 |
| 安装实例 | 设备上的受保护登记表将独立部署 ID 绑定到应用、版本、设备和本次安装生命周期。安装本身不赋权。 |
| Harness 与执行主体 | 单独准入的 Harness 部署，以及服务端维护的域内主体映射。模型输出、提示词和发送者字段不能选取权限更高的主体。 |
| 进程 | 受隔离的平台监管组件须能区分 PID 复用、派生和程序替换，并确认每条完整消息的实际写入进程。 |
| 会话 | 受信端点将主体和进程绑定到本次系统启动、后台实例及连接。客户端发送前须独立核验目标服务。仅持有会话不足以获得授权。 |

### 准入、生命周期和重放

1. 默认拒绝。每条完整消息均要求已准入的绑定和独立取得的当前发送者依据。依据缺失、多个写入者混写、进程改变或描述符转交时关闭会话。继承、复制和转发均不产生委托。合法的新进程须单独准入。仅凭 UID、PID、连接时的对端检查或重复读取同一套接字凭据，无法判断当前写入者。无法可靠证明时保持应用准入关闭。
2. 保留 ADR-025 的时效和会话内消息唯一性要求。根据当前权威状态解析路由、运行、任务、签发者、授权及有效限制，再比对请求声明。在串行决策点重新检查成员资格、安装实例、执行主体、接收方、能力、版本、实例、范围、纪元、任期、时间、撤权和适用的资源、风险及预算约束。权限缩小须在下一次派发或披露回执前生效。权威状态或时间不明时两者均拒绝。
3. 通过授权检查后才按调用 ID 或限域幂等键查找记录。回执绑定稳定主体、部署、版本、Harness、授权、任务、运行、提供方、能力实例与版本、调用、幂等键及规范化参数。重放要求仍有调用权和回执读取权。已授权绑定发生冲突时拒绝。合规重放不重复扣次，新调用另须有额度。传输消息、会话和逻辑调用分别处理。
4. 撤权、停用、卸载、升级、回退或重启时使受影响会话失效。停止后续使用，按访问控制保留用户资产、审计和历史回执。已披露数据无法收回。版本或安装实例改变须重新评审和授权。不得复用部署 ID。重启后重新准入并核实现时授权和可信时间，稳定绑定未变时方可使用新消息 ID 重试。缺少证明时禁止降级。

### 备选、迁移与评审

分账户有助于隔离账户，无法解决描述符转交。客户端自报包名、进程名或单靠 PID 查询会带来冒用或身份过期风险。即使能逐条确认写入进程，也无法阻止已被攻陷的获准应用代发请求。实施前须评审平台隔离、双向身份依据、消息边界、生命周期竞态、审计留存与披露风险。审计仅记录必要决策信息和拒绝类别，排除正文及凭据。

未来上线须单独评审版本和迁移方案。停止旧写入者，终止会话，单独保留原有模拟路径与记录。不得从旧 UID 授权推断应用身份或把旧回执作为应用权限，须明确重新授权。回退时关闭拟议路径、终止会话并保留记录供检查。应用请求失败后禁止改走 UID 模拟路径。负责人须在实施前批准信任来源、执行检查的位置和兼容方案。

## Offline session lifecycle / 离线会话生命周期

At `85c5930` each example supplied a fresh decision context. Restoring the original writer or clearing the supplied message history could make a rejected connection look usable again. The [serial tests](../../tools/app_identity/test_lifecycle.py) now use one `Trace` across decisions. Its initial state is disconnected. Only a separate positive admission from the fictional test environment can open a new session. Each message receives independent observations of **all** writers, plus a current authority snapshot. The request cannot supply these inputs, reopen a session or reset its history.

在 `85c5930` 中，每个样例都单独提供决策上下文。切回原写入者或清空传入的消息历史，可能使已拒绝的连接看似恢复可用。[连续测试](../../tools/app_identity/test_lifecycle.py)现在用同一条 `Trace` 串联多次决策。初始状态为未连接。仅在虚构测试环境独立给出明确准入结果后才可开启新会话。每条消息都须独立提供**全部**写入者的观察记录和现时授权快照。请求无法提供这些依据、重开会话或重置历史。

| Observation / 观察 | Decision and next state / 决策与后续状态 |
| --- | --- |
| Evidence missing, changed process, mixed writers or handoff / 写入依据缺失、进程变更、混写或转交 | `UNAUTHENTICATED`. Retire the session even if the original process returns. / 终止会话，原进程切回也不能恢复。 |
| Duplicate message ID, even after a denied call / 重用同会话消息 ID，包括此前被拒绝的调用 | `CONFLICT` and close. Retry a logical call with a fresh transport ID. / 返回冲突并关闭。重试逻辑调用须用新消息 ID。 |
| Receipt access withdrawn / 取消回执读取权限 | `PERMISSION_DENIED`. Keep the session and consume the message ID. / 拒绝披露，保留会话，该消息 ID 已用。 |
| Grant revoked / 授权已撤销 | Close and remember the domain and grant ID. An eligible caller sees `REVOKED`. An invalid writer learns no grant state. A stale grant copy cannot restore access after reconnect. / 关闭并记住域和授权 ID。身份和范围符合者收到撤权结果，错误写入者无法获知授权状态。重新连接后旧授权副本仍无效。 |
| Unavailable authority, stale epoch, expiry, explicit close or request limit / 权威状态不可用、纪元过旧、过期、显式关闭或达到请求数上限 | Retire the session. A fresh admission needs a new session ID and current checks. Only an exact authorized retry can yield `WOULD_REPLAY`. / 终止会话。再次准入须使用新会话 ID 并重验当前权限。只有绑定完全一致且仍获准的重试才可模拟重放。 |

Each trace admits at most 16 sessions and retains every accepted session ID. Each session tracks up to 16 message IDs and contributes at most one revocation before closing. Exhaustion stops admission without evicting prior decisions. The session-count bound applies only to this offline exercise. A new trace is a separate experiment. The harness supplies fictional writer observations and current records including prior receipts. It does not authenticate a process, detect descriptor transfer, observe concurrent writes or persist revocations across experiments.

每条轨迹至多接纳 16 个会话，保留所有已接纳会话的 ID。每个会话跟踪至多 16 个消息 ID，记录一项撤权后即关闭。容量用尽时停止准入，保留既有决策。会话总数上限仅适用于离线实验。新建轨迹代表独立实验。测试环境提供虚构的写入者观察和包含历史回执的当前记录。工具不认证进程、不检测真实描述符转交、不观测并发写入，也不跨实验持久化撤权状态。

## Offline review / 离线复核

```sh
python -B -m tools.app_identity
python -B -m unittest discover -s tools/app_identity
```

The fixture loader rejects duplicate JSON keys. Following the [local protocol](../../crates/paos-local/src/protocol.rs) and [WP-002 body](../proposals/wp-002-local-methods.schema.json), envelope IDs use ASCII `kind:value` up to 128 bytes. Correlation IDs also meet the 96-byte local limit. The six body IDs accept 1–96 local ID characters. The version syntax permits up to 64 bytes. Both first calls and retries are limited to `principal:mock-sensor`, `instance:mock-temperature`, `cap:mock-temperature` version `1.0.0` and Celsius. Matching claims and records cannot expand this target. The client's nonce contributes to the message and correlation IDs. There is no separate nonce field. The model checks every prior message ID in the supplied session and allows at most 16 requests per session.

样例加载器拒绝重复的 JSON 键。依照[本地协议](../../crates/paos-local/src/protocol.rs)和 [WP-002 请求体](../proposals/wp-002-local-methods.schema.json)，信封标识符使用 ASCII `kind:value`，最长 128 字节。关联 ID 还须满足本地 96 字节上限。请求体的六项标识符允许 1 至 96 个本地 ID 字符，版本格式最长 64 字节。首调和重试均仅限 `principal:mock-sensor` 提供的 `instance:mock-temperature` 实例、`cap:mock-temperature` 能力、`1.0.0` 版本及摄氏读数。即使自报声明与记录一致也不能扩大此范围。客户端用 nonce 生成消息 ID 和关联 ID，报文没有单独的 nonce 字段。模型检查给定会话中全部已用消息 ID，每个会话最多接受 16 次请求。

The [model](../../tools/app_identity/model.py) uses the [WP-002 request](../proposals/wp-002-envelope-examples.json) and independent fictional records. Each case supplies one immutable decision context. `current` summarizes the assumed platform and policy checks. The examples use whole UTC seconds and one fixed argument object. `WOULD_INVOKE` and `WOULD_REPLAY` describe hypothetical outcomes only. There is no credential verification, platform measurement, persistence, quota mutation, dispatch, audit write or CTS execution.

[模型](../../tools/app_identity/model.py)使用 [WP-002 请求](../proposals/wp-002-envelope-examples.json)与独立的虚构记录。每个样例提供一次决策的不可变上下文。`current` 概括假定已完成的平台与策略检查。样例只使用 UTC 整秒和一种固定参数对象。`WOULD_INVOKE` 与 `WOULD_REPLAY` 只表示假设结果。模型不验证凭据、不测量平台、不持久化、不扣费、不派发、不写审计，也不执行 CTS。
