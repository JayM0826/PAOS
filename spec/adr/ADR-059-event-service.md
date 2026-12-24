# ADR-059 · Classification events and service identity / 分类事件与服务身份

[Plan / 计划](../../management/PLAN-281-290.md) · [Previous decision / 前次决策](ADR-058-async-task.md) · [Run / 复验](../../distribution/unified/EVENT-290.md)

## Decision / 决策

The [280 workflow](ADR-058-async-task.md) required a manual refresh and shared a user identity. In the opt-in `PAOS-AI-290` Full QEMU profile the desktop listens for keyboard input and service completion. Deliver the result to the existing view without changing focus. A classification authorizes no action. The user must reopen the result and explicitly confirm the Core measurement when working elsewhere.

[第 280 批](ADR-058-async-task.md)需要手动刷新，分类器与桌面共用身份。在显式启用的 Full QEMU 配置 `PAOS-AI-290` 中，桌面同时监听键盘输入和服务完成事件。通知送至当前视图，保留焦点。分类本身不授予操作权限。用户在其他视图收到通知后须重开结果，显式确认 Core 采样。

| Owner / 归属 | Authority / 权限 |
|---|---|
| Guest launcher / 来宾启动器 | Start two fixed programs with a private Unix socket pair. Clear supplementary groups and the capability bounding set. Deny new privileges. Refuse startup if desktop network isolation fails. / 经私有 Unix 套接字对连接两个固定程序。清空附加组和能力边界集，禁止提升权限。桌面网络隔离失败时拒绝启动。 |
| Desktop · UID/GID 1101 / 桌面 | Own the user journal, display, input, policy and Core session in a separate network namespace without the forwarding interface. / 在无转发网卡的独立网络命名空间内管理用户日志、显示、输入、策略与 Core 会话。 |
| Classifier · UID/GID 1102 / 分类器 | Retain the restricted link. Check denial of access to the journal disk, framebuffer and desktop state. Receive a fixed start signal. Return a bounded classification and usage packet. Never transfer document text or credentials through desktop IPC. / 保留受限链路。核对日志盘、帧缓冲和桌面状态的访问拒绝。仅接收固定启动信号，返回有界分类与用量数据。桌面进程间通道不传文档正文或凭据。 |

## Authorization and failure / 授权与故障

Use a fresh 1 MiB volume with serial `paos-ai-290`. Bind the approved operation to the volume identity and exact source. Reject old data formats. Keep prior volumes for their original profiles. No in-place migration. Prevent replacement, cloning and rollback in the trusted lab.

使用序列号为 `paos-ai-290` 的全新 1 MiB 卷。将获准操作绑定到卷身份和原文，拒绝旧格式数据。旧卷仅供原配置使用，不做原地迁移。可信台架须防止换盘、克隆和回滚。

For a memory query consume the attempt durably before signaling the classifier. The guest sends only `show memory` and the fixed instruction. Bind the 25-second credential lease to the service process, identity, approved endpoint, model and certificate pin. Verify TLS before fetching. Spend the lease before release and reject expired or revoked leases. Permit one request and at most 32 output tokens. The trusted operator still controls forwarding and the volatile credential source. No persistent vault or service-wide proof of identity is implied.

内存查询在通知分类器前持久扣减次数。来宾仅外发 `show memory` 和固定指令。25 秒凭据租约绑定服务进程、身份、核准的目的地、模型和证书指纹。先验 TLS，获取凭据前消耗租约，拒绝已过期或撤销的租约。只允许一次请求，最多输出 32 个令牌。可信操作者仍控制转发和临时凭据来源，不代表已建成持久密钥库或全系统身份认证。

File, application and CPU counts are local operations with explicit user approval. They require neither a model nor a credential. Keep model output separate from local intent selection. A cancellation may follow a network send. Discard late replies and preserve ambiguous outcomes for reconciliation. Never automatically replay a consumed request or interrupted execution. This design assumes trusted programs in a virtual lab. It does not isolate arbitrary third-party code.

文件、应用和 CPU 计数经用户显式批准后在本地执行，无需模型或凭据。本地意图选择与模型输出分离。取消时请求可能已发出。丢弃迟到回复，保留未决结果以便核对。已扣减请求及中断执行均不自动重放。设计假定仿真台架内程序可信，未对任意第三方代码提供隔离保证。
