# ADR-032 · GUI independence / 图形界面独立

2026-12-19 · Batch 31 / 第 31 批 · G0/G1/G4/G6 · WP-002/010/040/060

**Design decision.** The six principles in [§2](../en/PAOS-Architecture-v0.5-en.md#ui-independence) govern the architecture. The checks below define evidence to collect. They grant no permission and record no test verdict.

**架构决策。** [第 2 章](../zh/PAOS-Architecture-v0.5-zh.md#ui-independence)的六条原则适用于系统设计。下文规定待采集的证据，不授予权限，也不记录通过结论。

## Context and alternatives / 背景与备选方案

The [PC Live baseline](ADR-031-live-system.md) tests one local console. Its [init script](../../distribution/pc/init.sh) retries a failed guest process once and shuts down after a normal return. Retain explicit shutdown. Give an ordinary desktop a separate lifetime so that closing it can leave the computer working.

[PC Live 基线](ADR-031-live-system.md)验证单个本地控制台。[启动脚本](../../distribution/pc/init.sh)在来宾进程异常退出后重试一次，正常返回后关机。保留明确的关机操作，让普通桌面拥有独立生命周期，用户关闭桌面后计算机仍能继续工作。

Keeping a hidden desktop running consumes resources on displayless devices. A text fallback in the same executable can recover from a drawing failure but shares its process lifetime. Giving each UI its own task engine risks duplicate work and inconsistent revocation. Instead, system services own execution and records. Each ordinary UI can disconnect and later request an authorized view.

隐藏桌面仍会占用无屏设备的资源。同一程序内的文本回退能应对绘制故障，但仍与图形界面共用进程生命周期。各界面自建任务引擎容易重复执行，使撤权结果不一致。因此由系统服务管理执行和记录。普通界面可以断开，稍后按当前权限重新查询。

## Decision / 决策

- **Build.** Keep Core free of GUI dependencies at build, boot and runtime. A headless server or camera image omits GUI code, assets, private libraries and startup units. Keep required device functions such as authorized capture separate from preview. Protect the last required provider and independent trusted controls.
- **构建。** Core 在构建、启动和运行时均不依赖 GUI。无图形服务器或摄像头镜像移除 GUI 代码、资源、专用库和启动项。摄像头的授权采集与预览分开，保留设备必需功能、最后一个必需功能提供者及独立可信控制入口。
- **Calls.** GUI, CLI, AI agents and third-party apps request capabilities through the same versioned semantics. Verify the caller, deployment, domain, grant, target and budget. Recheck at execution and on each result read. Identical contracts allow different permissions. A new desktop gets its own identity and grants. No client may write authoritative records or approve its own request.
- **调用。** GUI、CLI、AI Agent 和第三方应用按同一套带版本的接口语义请求系统能力。核验调用者、部署身份、域、授权、目标与预算，执行时和每次读取结果时复核。接口一致不代表权限相同。新桌面须取得自己的身份和授权。客户端不得直接写入权威记录或批准自己的请求。
- **Lifetime.** Start services independently and isolate the replaceable GUI so that it can exit, crash and restart alone. Release its session and subscriptions. Keep Task, Run, Invocation, result and cost records with their owning services. Reopening a view queries existing state. Cancellation, revocation, emergency stop and shutdown remain distinct operations. Reject stale approvals and queued input after restart.
- **生命周期。** 服务独立启动，可替换的 GUI 在独立故障边界内运行，能单独退出、崩溃和重启。界面退出后释放其会话与订阅。任务、运行、调用、结果与费用记录仍归各自的服务管理。重新打开界面时查询已有状态。取消、撤权、急停和关机是不同操作。重启后拒绝过期确认和此前排队的输入。

## Acceptance plan / 验收设计

| Exercise / 实验 | Required evidence / 必需证据 | Reject / 拒绝情形 |
| --- | --- | --- |
| Headless / 无图形 | Check the build graph, image inventory and startup units. Boot without display hardware and exercise supported services, denial and recovery. / 核对依赖图、镜像清单和启动项。无显示设备启动，验证适用服务、拒绝和恢复。 | Hidden renderer, text fallback alone or missing authorization. / 隐藏渲染器、仅文本回退或缺少授权检查。 |
| Close and replace / 关闭与替换 | Start a task. Close the GUI, observe progress, then attach a different authorized client. Compare run identity, sample and result. / 发起任务，关闭图形界面，观察进度，再用另一已授权客户端接入。核对运行标识、样本和结果。 | Frozen work, resubmission or dependence on the original client's cache. / 任务停滞、重新提交或依赖原客户端缓存。 |
| Fault injection / 故障注入 | Terminate the GUI unexpectedly. Show that the service and guest remain the same, the task progresses and only the GUI restarts. / 强制终止 GUI，证明服务与来宾未重启、任务继续推进、仅 GUI 重新启动。 | A hidden window, a restarted service, repeated work or an extra charge. / 仅隐藏窗口、重启服务、重复执行或额外扣费。 |
| Client parity / 入口一致性 | Compare the same supported request under equivalent grants. Revoke one client's access and repeat. / 同等授权下比较各入口对相同受支持请求的处理，再单独撤销一个客户端的权限并重试。 | Extra rights for a built-in client, leaked results or acceptance of an old confirmation. / 内置客户端获得额外权限、泄露结果或接受旧确认。 |

### Three offline guests / 三个离线来宾

1. Boot three distinct QEMU instances with networking disabled. Desktop starts one memory report. Observe the interface exit while its service remains active. / 三个独立 QEMU 实例均禁用网络。Desktop 发起一次内存报告请求，确认界面已退出而服务仍在运行。
2. While the interface is absent, Edge samples its own guest memory. Server computes a deterministic result offline from that sample. A local intent classifier may see only the preset question. Keep the sample out of its input. Record the source values, units and result against the same request. / 界面退出期间，Edge 采集自身来宾内存。Server 根据该样本离线做确定性分析。本地意图分类器只允许接收预置问题，禁止将样本传给分类器。按同一请求记录源数值、单位和结果。
3. Reopen the Desktop interface and read the retained result. Compare it with the Server record and independently recompute the expected value from the Edge sample. Require one collection and one analysis. A clean exit leaves the separate crash test outstanding. / 重新打开 Desktop 界面并读取留存结果，与 Server 记录比对，再用 Edge 样本独立复算。要求只采集一次、分析一次。正常退出无法覆盖独立的崩溃测试。

Use only the lab host's fixed serial relay. Bound message sizes, order, endpoints and deadlines. The host may observe and check the exchange but cannot supply the sample or answer. Reject malformed, duplicate, stale, misrouted or unrelated records. Missing replies, timeouts and disconnected guests cannot yield a successful report. Preserve evidence of failure and avoid blind retries.

实验仅使用主机固定串口中继，限定报文长度、顺序、端点和时限。主机可观察和核查交换过程，不能代替来宾提供样本或答案。拒绝畸形、重复、过期、错发或无关记录。缺失回复、超时或来宾断开时不能报告成功。保留失败证据，禁止盲目重试。

Desktop, Edge and Server name lab duties. Record the tested revision, guest images, commands, service continuity and ordered observations. Keep separate verdicts for each exercise. The fixed messages convey no authority. This lab exposes no general RPC and cannot establish peer authentication, production isolation, durable recovery, physical readiness or Profile conformance. A deterministic computation provides no model rating.

Desktop、Edge、Server 表示实验分工。记录受测提交、来宾镜像、命令、服务连续运行证据和按顺序观察到的现象。各实验分别判定。固定消息不携带授权。实验不开放通用 RPC，无法证明对端认证、生产隔离、持久恢复、实机就绪或运行规格合规。确定性计算不能作为模型评级依据。

## Migration and rollback / 迁移与回退

Keep the existing PC Live regression suite and shutdown behavior. Move background ownership out of the UI before attaching a replacement. A legacy client lacking a compatible interface must report the feature unavailable. Revalidate access after reconnect. An unreadable or unresolved result must remain so until reconciled. To roll back the lab, rebuild the previous compatible revision and pair its image with its own verifier. Do not restore revoked grants or reuse a previous run as fresh evidence.

保留既有 PC Live 回归测试和关机行为。先将后台任务的管理职责移交服务，再接入替换界面。旧客户端缺少兼容接口时明确报告功能不可用。重新接入后复核访问权限。结果不可读或尚未确认时保留原状态，直至完成核对。实验回退时，复建上一兼容版本，使用与该镜像配套的验证器。不得恢复已撤销授权或以旧运行结果充当本次证据。

No wire, schema, method or state transition changes. External callers still require reviewed identity and transport under [ADR-030](ADR-030-application-identity.md) and §33. Related [CTS plans](../tests/acceptance.json) cover interfaces and trust (REQ-003/009/030/069–071, CTS-003/009/030/078–080), recovery and execution (REQ-014/018/053/067, CTS-014/041/061/076), and trimming (REQ-091–093, CTS-102/103). All 118 system cases and 10 language evaluations remain `not_run`.

线上协议、模式、方法及状态转换保持不变。外部调用仍须按 [ADR-030](ADR-030-application-identity.md) 和第 33 章完成身份与传输评审。相关[验收计划](../tests/acceptance.json)覆盖接口与信任、恢复与执行、镜像裁剪，编号同上。118 项系统验收和 10 项语言评估均保持 `not_run`。
