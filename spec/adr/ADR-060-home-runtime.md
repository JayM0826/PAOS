# ADR-060 · One Home task history across sessions / 跨会话的统一 Home 任务历史

[Plan / 计划](../../management/PLAN-291-320.md) · [Earlier boundary / 前次边界](ADR-059-event-service.md) · [Results / 实测](../../PROGRESS.md)

## Problem / 问题

A user should be able to run the same request twice deliberately, then reopen both results without executing either again. The earlier single-task volume could verify one event but could not distinguish a new request from an attempt to replay a saved one. Home separates **view**, **new draft**, **approval** and **execution**.

用户应能主动执行两次同一请求，随后查看两个结果，查看时不触发重放。过去的单任务卷可以验证一次事件，却无法同时表达新请求和历史任务的重放尝试。Home 把**查看、新建草稿、批准、执行**分开。

## Decision / 决策

| Path / 路径 | Ownership and limits / 归属及边界 |
|---|---|
| Full without a data disk / Full 无数据盘 | Use a private in-memory journal backed by a Linux `memfd`. Session state ends at shutdown. No network interface is required. / 在 Linux `memfd` 上建立私有内存日志。会话状态关机后丢失，无需网卡。 |
| Full with a data disk / Full 有数据盘 | Accept one dedicated 1 MiB virtual journal identified by `paos-home`. Keep the same disk across boots. Home requires no special DMI serial, injected app declaration or network card. / 使用标识为 `paos-home` 的单块 1 MiB 专用虚拟日志盘，重启时保留原盘。Home 无需专用 DMI 序列号、注入应用声明或网卡。 |
| Restricted network trial / 受限网络实验 | Keep the 290 transport separate from normal Home. Use the same queue with a fresh compatible journal. The isolated classifier owns the approved channel. / 290 传输与正常 Home 分开。使用相同队列和全新的兼容日志，受隔离的分类器持有获准通道。 |

The [store](../../distribution/unified/task_store.py) publishes identity, both document folders, Meter state and task records in one versioned snapshot. The desktop serializes publication. Every approved task captures its own source, folder, name, ID and action binding. History can retain text after its file is renamed or deleted. Keep the entire disk private. Do not promise secure erasure or encryption. Reject stale writers, invalid snapshots and incompatible earlier formats. Keep old disks with their matching images. Never auto-format or migrate them.

[存储模块](../../distribution/unified/task_store.py)把身份、两个文档目录、Meter 状态与任务记录发布在同一版本的快照内。桌面串行提交。每个已批准任务保存独立的来源文本、目录、名称、编号和动作绑定。源文件改名或删除后，历史仍可能保留原文。整盘须保密，不承诺安全擦除或加密。拒绝陈旧写入、无效快照及不兼容旧格式。旧盘保留匹配镜像，禁止自动格式化或迁移。

The [queue](../../distribution/unified/task_queue.py) keeps at most 128 entries. The serialized byte limit also applies. It never drops an earlier receipt to make room. A selects the latest exact match or a draft. N requests a fresh draft. H opens history. Navigation never approves or executes. A changed source cannot reuse its old authority. A completed task stays terminal. The capacity check includes the bytes needed for the active document and task data. Test the limit separately from a 100-task demonstration.

[队列](../../distribution/unified/task_queue.py)最多保留 128 条记录，另受序列化字节上限约束，不为腾出空间删除旧回执。A 选择最新的完全匹配记录或草稿，N 明确新建草稿，H 打开历史。浏览不批准或执行。来源变化后不得沿用原授权，已完成任务保持终态。容量核算包括当前文档和任务数据所占字节。上限另测，不能从百任务演示推断。

## Scheduling and recovery / 调度与恢复

Users choose which task to approve and run. At most one classification may be in flight. A separate local count can proceed while the classifier is busy. The supervisor may replace a failed worker for a new request. Preserve an unresolved effect and never spend another allowance automatically. A classification requires further user confirmation before Core execution. Local file, app and CPU counts do not invoke an inference provider. Report them separately from Core measurements.

用户选择要批准和执行的任务。同时最多进行一次分类，分类期间可执行另一个本地计数。监管进程可为新请求替换故障工作进程。保留未决操作，不自动再次消耗额度。分类后须再经用户确认才调用 Core。文件、应用及 CPU 本地计数不调用推理服务，须与 Core 采样分列。

## Language and provider boundaries / 语言与服务商边界

The limited Chinese input method and English grammar map a recognized request to one read-only action. Reject unsupported or ambiguous requests. The parser supplies no authority and performs no model inference. A disconnected device gains no eligibility for local model deployment. Keep online inference as the normal model path when the necessary transport, permission and quota are available. Local model inference requires suitable hardware and explicit selection.

限定中文输入法及英文语法将可识别请求映射到一个只读动作。拒绝不支持或歧义请求。解析器不授予权限，也不执行模型推理。断网不会使设备取得本地模型部署资格。传输、权限和额度具备时，模型推理以线上为常规路径。本地模型推理要求硬件达标并显式选择。

The separate [native transport API](../../distribution/unified/native_transport.py) accepts an operator-pinned IPv4 target and a volatile credential pipe. Verify the fixed host, certificate chain and leaf before credential use. Do not fall back to a relay on failure. Default Home does not activate this path. An isolated TLS test cannot establish public routing, real provider inference or permanent credential management.

独立的[原生传输接口](../../distribution/unified/native_transport.py)接收操作者核准的固定 IPv4 地址和临时凭据管道。使用凭据前验证固定主机、证书链和叶证书。失败时不得回退到中继。默认 Home 不激活该路径。隔离 TLS 测试不能证明公网路由、真实服务商推理或永久凭据管理。

## Verification and trade-offs / 验证与取舍

Compare normal RAM boot, persistent reboot and restricted transport separately. Check the original 100 records after adding a new one. Recovery itself must never submit work. The second boot may write the explicitly requested new result. Include corruption, stale approval, capacity, worker failure and terminal replay checks. The small journal favors inspectable recovery over unbounded storage. Disk rollback protection, general storage, production sandboxing and physical hardware qualification need separate evidence.

分别对照正常内存启动、持久化重启和受限传输。在加入新任务后核对原有 100 条记录。恢复本身不得发起任务。第二次启动允许写入用户显式要求的新结果。覆盖损坏、过期授权、容量、进程故障和终态重放。小型日志便于核验恢复，存储容量有限。整盘回滚防护、通用存储、生产级沙箱和实机认证均需另行举证。
