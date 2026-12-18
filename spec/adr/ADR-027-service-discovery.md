# ADR-027 · Service discovery / 服务发现

[中文](#zh) · [English architecture §8.1](../en/PAOS-Architecture-v0.5-en.md#service-discovery) · [中文架构第 8.1 节](../zh/PAOS-Architecture-v0.5-zh.md#service-discovery) · [Examples / 示例](../proposals/wp-053-service-discovery.json)

**WP-053 · Draft for the next protocol revision.** The project owner requested a shared system interface open to third-party development. The names, payloads and permissions below are proposals. No location sensor, scan, remote directory, subscription or transaction is enabled by this document.

WP-053A · [v0.5 publication extension](ADR-029-intelligence.md) binds intelligence needs to each operation and listing revision. Lookup bodies remain unchanged.

## What belongs in PAOS

If only one map app knows how to find a print shop, another assistant cannot reuse the lookup. If Core owns the map, business database and rankings, every industry change requires a system update. Instead, PAOS mediates discovery and user consent. Independent apps and directories compete on coverage, presentation and service quality.

| User request | Lookup path | What still requires a separate decision |
| --- | --- | --- |
| Find a local PDF converter | Search visible local registrations through `capability.discover` | Read the document and invoke a compatible instance |
| Find a printer on this network | Authorized `device.discover`, then authenticate, pair where needed and discover capabilities | Share a file and start a job |
| Find a print shop within 2 km | `service.nearby` with a selected directory, area reference and radius in metres | Disclose a document, accept a quote or place an order |
| Compare online translation services | `service.search` against each directory the user allows | Send any text or accept a charge |

The proposed **system responsibility** is a common discovery interface, caller and publisher checks, permission-filtered results, provenance and revocation. Reuse the capability registry, network broker, event service and audit log. A device, capability instance and service listing keep distinct identities. A profile without a requested discovery feature returns `UNSUPPORTED`. Micro devices need no geographic index or marketplace.

**Third parties** can provide a directory adapter, publish their own authorized listings, or build clients for an existing directory. An app can supply maps, category filters, comparison and its own ranking. It must retain attribution, expiry and verification state, label paid placement separately and keep sponsorship out of organic ranking. Adapters run outside Core through reviewed, authenticated interfaces. Built-in and third-party clients follow the same permission checks. Neither an official store nor a dedicated app for each merchant is required. A provider can still require its own account for a later action.

## Proposed operations

These names describe intent. Only the two lookup bodies have a [draft shape](../proposals/wp-053-service-discovery.schema.json). Session identity, effective domain, deployment and grants come from trusted context. A request cannot assert them.

| Operation | Proposed behavior and limits |
| --- | --- |
| `service.register` | An authorized publisher creates a private listing for a provider it represents. Bind the directory, provider, revision, expiry and declared capability types. Registration gives no visibility. |
| `service.publish` | The publisher requests a specific audience for the exact revision. Validate ownership, permitted fields, publication and egress grants. A broader audience requires new approval. |
| `service.search` | Read one selected directory by category. Return a bounded page of visible candidates. No implicit device scan or location access. |
| `service.nearby` | Add a scoped area reference and a positive radius in metres. Only include matching offers within the radius. No silent switch to precise positioning or another directory. |
| `service.describe` | Resolve one visible listing revision. Return only permitted details, terms and capability references. A listing may have no callable capability. |
| `service.verify` | Report the scope, source and freshness of independent provider identity evidence. A publisher cannot set its own verification outcome. Identity evidence cannot guarantee price, stock or performance. |
| `service.subscribe` | Require separate, expiring consent for a bounded filter and delivery channel. Recheck at delivery and replay. Support cancellation and expiry through the event service. No background location tracking. |
| `service.withdraw` | Only the authorized publisher or directory administrator can withdraw a listing. Invalidate its revision, cached pages and pending deliveries. Preserve prior receipts, disputes and orders. |

Future publishing writes require a scoped operation ID, exact request binding, durable audit and idempotent receipt. A changed binding conflicts. Bind lookups to a source and opaque listing reference plus revision. Keep results from different sources distinct even when names match. Reject a superseded, expired or withdrawn selection and request a fresh choice. Delisting, uninstalling a client and cancelling an order are independent operations.

## How to read the examples

The [three exchanges](../proposals/wp-053-service-discovery.json) show two fictional lookups and a final empty page. They are local client–Core bodies. The query uses a category code and one directory reference. Applications receive an area reference through a trusted chooser. A radius is inclusive, measured from the selected area's displayed centre, which can differ from the user's position. The offline fixture assumes known distances. A live directory would need an agreed distance and uncertainty rule before rollout.

Trial bounds are 1–50,000 metres, 1–32 items per page and 96 ASCII characters per reference. The response must match the method, directory and category, stay within the requested limit and omit `next_cursor` on the last page. Treat all references as opaque. The limits do not override negotiated byte limits. The shape checker cannot establish who issued a reference, whether the area is in scope, or whether a shop exists.

## Read-only flow and privacy

1. **Choose a source.** A user selects a local or permitted external directory. For geographic queries they can select a place manually without granting sensor access. Reading current position requires separate purpose, precision and duration limits. Neither mode grants network permission.
2. **Minimize disclosure.** Core resolves an opaque, expiring area reference scoped to the caller, domain, purpose and directory. The draft permits a coarse area only. Keep the reference local. An external query requires explicit authorization for the destination, purpose, fields, precision and retention terms, even for a manual area. Send only the approved projection via `network.request`. Local-only mode never falls back to the network.
3. **Return only visible data.** Filter before ordering, counting or pagination. Hide inaccessible listings just like absent ones. A denied query returns `PERMISSION_DENIED` before contacting a source. An unavailable authorized directory returns `UNAVAILABLE`, distinct from a successful empty page. Bind opaque cursors and cached results to the caller, domain, source, query, permission epoch and expiry. Recheck every page, delivery and cache hit.
4. **Treat results as untrusted data.** Display their origin and freshness. Never execute text, follow embedded instructions or expose credentials. Verify the selected revision and bind the actual provider, capability instance, version, task, arguments and current grant before `capability.invoke`. A quote, approval, submission and reconciliation remain separate under §17. No automatic substitute or blind retry after an unknown outcome.
5. **Revoke promptly.** Invalidate local references, cached access, cursors and subscriptions when authority ends. Stop further disclosures and deliveries. Explain limits on recalling data already sent to an external provider. Audit decisions with scoped references and outcomes. Exclude raw locations, search text, documents, credentials and reusable cursors from ordinary logs.

Only Core can project `provider_identity=verified` from current independent evidence. Missing or expired evidence yields `unverified`. If an action requires verification, reject it until fresh evidence is available. An app cannot replace this decision with its own badge.

## Review and rollout

To check the proposal locally, install the repository's `spec/requirements.txt` dependencies and run `python tools/verify_wp053_proposal.py` from the repository root. The checker validates examples and bilingual references without contacting a provider.

Start with a fictional, offline directory, one manual area and two independent clients. No new mandatory package, protocol method, database migration or change to existing grants in v0.3. Existing clients continue to use `device.discover` and `capability.discover`. Before runtime admission, review provider evidence, IDL and errors, field and byte limits, quotas, retention, cancellation, lost receipts and migration. Advertise future extensions by version and feature. Fail closed on missing authority or incompatible required features.

The following are proposed behavioral checks, all **not_run**. References identify related baseline coverage. They do not change the system CTS catalog.

| Case | Setup and expected result | Related baseline |
| --- | --- | --- |
| SD-01 | With equal permissions, built-in and independent third-party clients see the same revisions, provenance and permitted requirements across all pages of a fixed query. Neither needs the other installed or receives invocation rights. Revoking one client leaves the other unchanged. | REQ-013, REQ-070, REQ-101, REQ-102 · CTS-006, CTS-079, CTS-117 |
| SD-02 | A printer advertises on the LAN. Discovery alone cannot send a document, pair it silently or convert the device into a geographic merchant. | REQ-009, REQ-022 · CTS-009, CTS-022 |
| SD-03 | With sensor access denied, choose an area and query an offline directory at 2,000 m. Include a visible shop at 2,000 m and exclude one at 2,001 m. No sensor or network call. | REQ-021, REQ-031 · CTS-031, CTS-045 |
| SD-04 | Grant location access only. An external query is denied before egress. Local-only mode never contacts a fallback directory. | REQ-031, REQ-057 · CTS-031, CTS-067 |
| SD-05 | Try a private result, cached page or cursor from a different domain. No candidate, hidden count or existence signal is disclosed. Revoke the subscription before delivery and replay. Neither delivers data. | REQ-004, REQ-009 · CTS-004, CTS-082 |
| SD-06 | An unrelated publisher tries to publish or withdraw another listing. Deny both. A valid withdrawal invalidates the selection without deleting an earlier order. | REQ-033, REQ-034 · CTS-033, CTS-034 |
| SD-07 | Two directories list the same name. One is sponsored and claims to be verified. Keep sources distinct, label sponsorship and refuse self-verification. No price or provider substitution after approval. | REQ-031, REQ-032 · CTS-032, CTS-078 |
| SD-08 | A selected listing expires or changes provider. A search-only grant cannot trigger a file upload, reservation or payment. After an ambiguous submission, reconcile before any retry. | REQ-014, REQ-032 · CTS-014, CTS-041 |

---

<a id="zh"></a>

WP-053A · [v0.5 发布扩展](ADR-029-intelligence.md#zh) 将智能需求绑定到各操作与条目版本。查询消息体保持不变。

## 中文 · 系统级服务发现与第三方应用

**WP-053 · 下一版协议草案。** 项目发起人已明确方向，系统提供公共基础能力，应用层向第三方开放。以下名称、字段和权限仍在拟议阶段。本文没有启用定位、设备扫描、外部目录、订阅或交易。

### PAOS 负责到哪里

如果只有一个地图应用知道怎样查找打印店，换一个助手就得重新接入。若核心直接维护地图、商户资料和排序，行业规则一变就得更新操作系统。因此，由 PAOS 统一处理服务发现和用户授权，各家应用及目录自主提供数据、交互和行业服务。

| 用户需求 | 查找路径 | 还需单独决定的动作 |
| --- | --- | --- |
| 找本机的 PDF 转换工具 | 通过 `capability.discover` 查询可见的本机注册项 | 读取文档并调用兼容实例 |
| 找局域网内的打印机 | 获准后用 `device.discover` 查找，再认证、按需配对并查询能力 | 共享文件和发起打印 |
| 找两公里内的打印店 | 向选定目录提交 `service.nearby` 查询，传入区域引用和以米为单位的半径 | 提交文档、接受报价或下单 |
| 比较在线翻译服务 | 在用户允许的各目录中分别执行 `service.search` | 发送原文或同意付费 |

**系统层**提供统一发现接口，核验调用者和发布者身份，按权限过滤结果，记录来源并处理撤权。复用已有的能力注册表、网络代理、事件服务和审计日志。设备、能力实例、服务条目各有独立身份。当前设备规格缺少所请求的发现功能时返回 `UNSUPPORTED`。Micro 设备无需运行地理索引或应用市场。

**第三方**可以提供目录适配器、发布自己有权代理的服务，或为已有目录开发客户端。应用可自行提供地图、分类筛选、比价及排序。展示时必须保留来源、时效和核验状态，单独标识付费推广，赞助不得影响自然排序。适配器在核心之外运行，通过经过评审的认证接口接入。内置和第三方客户端适用相同的权限检查。平台不强制使用官方商店或安装每家商户的应用。后续操作仍可能需要服务商自己的账户。

### 八项候选操作

下表描述操作语义。目前仅为两项查询提供[候选数据格式](../proposals/wp-053-service-discovery.schema.json)。会话身份、实际所属域、调用应用的部署身份和授权均取自可信上下文，不能由请求自行声明。

| 操作 | 拟议行为与约束 |
| --- | --- |
| `service.register` | 获授权的发布者为其代表的服务商创建私有条目，绑定目录、服务商、修订版、过期时间和声明的能力类型。登记后默认不可见。 |
| `service.publish` | 发布者指定具体修订版和目标受众。核对归属、可公开字段、发布和外发权限。扩大可见范围需要重新批准。 |
| `service.search` | 按类别查询一个选定目录，分批返回有权查看的候选项，不自动扫描设备或读取位置。 |
| `service.nearby` | 增加限定用途的区域引用和正整数米半径。只返回范围内符合条件的服务，不得擅自切换到精确定位或其他目录。 |
| `service.describe` | 解析一条可见服务的具体修订版，仅返回获准查看的详情、条款与能力引用。条目可以只提供信息。 |
| `service.verify` | 展示独立的服务商身份核验证据所覆盖的范围、来源和时效。发布者不能自行设置核验结果。身份核验不担保价格、库存或履约质量。 |
| `service.subscribe` | 为有限的筛选条件和投递渠道取得有期限的单独授权。投递与重放时再次核验，支持通过事件服务取消及到期终止，不持续追踪后台位置。 |
| `service.withdraw` | 只有获授权的发布者或目录管理员能撤回条目。使对应修订版、缓存页和待投递结果失效，保留历史回执、争议和订单。 |

未来涉及发布状态的写操作需具备限定作用域的操作编号、精确请求绑定、持久审计和幂等回执。不同请求复用同一编号时应报冲突。查询用来源、目录内不透明的条目引用和修订版共同标识结果。即便同名，不同来源的条目仍需区分。条目已被替换、过期或撤回时，应拒绝旧选择并请用户重新选择。下架服务、卸载客户端、取消订单各自独立。

### 如何阅读示例

[三组报文](../proposals/wp-053-service-discovery.json)展示两次虚构查询和一个空的末页，范围限于本机客户端与核心之间的报文体。查询使用类别代码和单个目录引用。应用从可信选择界面获得区域引用。以界面标明的选区中心为起点计算距离，半径包含边界，起点可能与用户所在位置不同。离线样例假设距离已知，接入真实目录前还需明确距离算法和误差规则。

暂定半径 1 至 50,000 米、每页 1 至 32 个条目、每个引用最多 96 个 ASCII 字符。响应须与请求的方法、目录和类别一致，条目数不得超过请求上限，末页省略 `next_cursor`。所有引用均不透明，以上限制仍须服从协商好的报文字节上限。格式校验无法证明引用由谁签发、区域是否已授权或商家是否真实存在。

### 一次查询如何保护用户

1. **选择来源。** 用户选择本地目录或允许访问的外部目录。按地点查找时可手动选区，无需授予传感器权限。读取当前位置需要另行限定目的、精度和时长。两种方式都不自动取得联网许可。
2. **控制外发。** 核心解析限定调用者、域、用途和目录的临时区域引用。首版候选只支持粗略区域，引用本身留在本机。即便手选区域，对外查询也需明确授权目标、目的、字段、精度和保留条件。通过 `network.request` 仅发送获准的必要信息。仅本地模式禁止联网回退。
3. **先过滤再展示。** 在排序、计数、分页前过滤不可见条目。无权查看的条目与不存在的条目表现一致。整次查询无权执行时在访问来源前返回 `PERMISSION_DENIED`。已授权目录不可用时返回 `UNAVAILABLE`，与成功查询但没有结果区分。游标和缓存绑定调用者、域、来源、查询条件、权限版本与过期时间。每次翻页、投递和读取缓存都重新核验。
4. **把结果视作外部数据。** 标明来源与时效，不执行描述中的文字或指令，不泄露凭据。调用 `capability.invoke` 前复核选定修订版，绑定实际服务商、能力实例、版本、任务、参数及有效授权。第 17 章的报价、批准、提交和对账保持分离。不自动更换服务商，结果未知时不盲目重试。
5. **及时撤权。** 授权失效时，使本机引用、缓存访问、游标和订阅失效，停止后续披露和投递。明确说明已经发给外部服务商的数据可能无法收回。审计记录保留限定范围的引用、判断和结果。普通日志不保存原始位置、搜索原文、文档、凭据或可复用游标。

只有核心能根据有效的独立证据给出 `provider_identity=verified`。证据缺失或过期时降为 `unverified`。若某操作要求身份已核验，在获得新证据前必须拒绝操作。应用自设的标识不能替代此项判断。

### 评审与实施顺序

安装仓库 `spec/requirements.txt` 中的依赖后，在仓库根目录运行 `python tools/verify_wp053_proposal.py` 即可核对示例和双语引用。该检查不会联系服务商。

先用虚构离线目录、一个手选区域及两个独立客户端进行验证。v0.3 无新增必装组件、正式协议方法、数据库迁移或既有授权变化。原客户端继续使用 `device.discover` 和 `capability.discover`。进入运行时开发前需评审服务商核验依据、接口与错误、字段与字节上限、配额、保留期限、取消、回执丢失和迁移。后续扩展按版本与功能声明协商。缺少授权或必要特性不兼容时拒绝操作。

以下行为用例均为 **not_run（未运行）**。引用现有用例说明关联范围，原有系统验收清单保持不变。

| 用例 | 设置与预期结果 | 关联基线 |
| --- | --- | --- |
| SD-01 | 内置和独立第三方客户端以相同权限查询同一固定目录。合并所有分页后，可见版本、来源与获准披露的需求一致。双方无需互相安装，也不因此获得调用权。撤销一方权限不影响另一方。 | REQ-013, REQ-070, REQ-101, REQ-102 · CTS-006, CTS-079, CTS-117 |
| SD-02 | 打印机在局域网广播。发现后不能直接传送文档、静默配对或将设备自动列为地理商家。 | REQ-009, REQ-022 · CTS-009, CTS-022 |
| SD-03 | 拒绝定位权限后手选区域，在离线目录查找 2,000 米内的服务。包含 2,000 米处的可见店铺，排除 2,001 米处的店铺。无定位或联网调用。 | REQ-021, REQ-031 · CTS-031, CTS-045 |
| SD-04 | 只允许定位时，对外查询在发送前被拒绝。仅本地模式不联系备用目录。 | REQ-031, REQ-057 · CTS-031, CTS-067 |
| SD-05 | 跨域访问私有结果、缓存页或游标时不透露候选、隐藏数量或存在性。投递和重放前撤销订阅，两次均不返回数据。 | REQ-004, REQ-009 · CTS-004, CTS-082 |
| SD-06 | 无关发布者尝试发布或撤回他人条目，两者均被拒绝。合法撤回后旧选择失效，历史订单仍保留。 | REQ-033, REQ-034 · CTS-033, CTS-034 |
| SD-07 | 两个目录有同名服务，其中一项受赞助并自称已核验。保留来源差异，标明赞助，拒绝自证。批准后不能替换价格或服务商。 | REQ-031, REQ-032 · CTS-032, CTS-078 |
| SD-08 | 所选条目过期或服务商发生变化。只有查询权限时不能上传文档、预约或付款。提交结果不明时须先对账。 | REQ-014, REQ-032 · CTS-014, CTS-041 |
