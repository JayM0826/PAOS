# ADR-070 · Full application snapshots / Full 应用快照

[Preview scope / 预览范围](../../management/PLAN-411-420.md) · [API 1](ADR-063-app-sdk.md) · [Runner](../../runtime/paos-runner/README.md)

## Decision / 决策

The Linux Full developer profile adds PAOS2 packages in an opt-in virtual machine. Keep API 1 intact. Do not convert old grants, journals or applications. A new private ext4 application volume holds modules, documents and reports. There is no automatic formatting, physical installation, NIC or shared host folder. Keep the developer console separate from the desktop. No changes to Edge or Micro capabilities or formal CTS status.

Linux Full 开发规格为显式选择的虚拟机增加 PAOS2 包。保留 API 1，不迁移旧授权、日志和应用。模块、文档和报告位于全新私有 ext4 应用卷。无自动格式化、实机安装、网卡或共享宿主目录。开发控制台与桌面分离。Edge、Micro 能力及正式 CTS 状态不变。

## Boundary / 边界

One trusted operator controls a local virtio port. The guest verifies the package bytes against an independently reviewed SHA-256, registers a unique tool name and binds one capability to its digest. A separate Rust Core per boot registers a package principal and service, checks a task-specific grant and records the snapshot byte count. A Core receipt acknowledges a snapshot only. Execution and durable report publication have separate outcomes. Task IDs and grants are session-local.

本地 virtio 端口由单一可信操作员控制。来宾核对独立审阅的包摘要，登记唯一工具名，把一项能力绑定到包摘要。每次启动的 Rust Core 按包登记主体和服务、校验任务授权并记录快照字节数。Core 回执只对应取快照。执行与持久化发布各有结果。任务编号与授权仅在本次会话有效。

The broker checks grants at capture and before committing reports. AI tool dispatch through invoke also requires a matching owner grant. No model or tool output can mint authority. The operator represents the delegated request in this preview. Removing authority blocks later reads and invalidates in-flight commits. Previously delivered bytes cannot be recalled. Revocation does not erase a report. Reports belong to a package digest; use forget before removal. A trusted volume is assumed. Malicious whole-volume rollback and secure erasure are out of scope.

代理在采集与报告提交前检查授权。通过 invoke 调用工具还需匹配的所有者授权。模型或工具输出无权自行授权。预览中由操作员转交委托请求。撤权阻止后续读取与在途提交，无法收回已交付字节。撤权不删除报告，报告按包摘要隔离，卸载前可执行 forget。卷需可信，不防整卷恶意回滚，不承诺物理擦除。

## Runtime and tradeoffs / 运行与取舍

Use one Wasmi interpreter process per job. Compile Rust to wasm32-unknown-unknown. Expose typed UTF-8 snapshots, no imports, WASI, network, device handles or general native-code execution. The SDK and controller implement the versioned interface described in the [SDK guide](../../sdk/preview/README.md). This reduces ambient access and dependency size at the cost of portability for applications expecting operating system calls. The interpreter and supervisor are trusted components under the same unprivileged guest account. Isolation does not protect against an interpreter escape.

每项作业独立启动 Wasmi 解释进程。Rust 目标为 wasm32-unknown-unknown。提供有类型的 UTF-8 快照，不开放导入函数、WASI、网络、设备句柄或任意原生代码执行。接口见 SDK 指南。减少隐式权限与依赖的代价是依赖系统调用的程序需要改写。解释器与监管服务同属来宾非特权账号，属于可信组件，不能防御解释器逃逸。

Four concurrent workers, one per application. Keep 64 recent task summaries. No silent retry on faults. The control path rejects an overlapping watch edit and disarms the watch while retaining the document mutation. A document snapshot covers at most 128 files and 512 KiB of UTF-8 text. A report is at most 256 KiB; eight reports per digest are retained. The default package store is 64 MiB including rollback content. A module is at most 8 MiB and has 32 MiB of linear memory. Attachment bytes are stored and checked but unavailable to the program. See [package recovery](../../distribution/preview/PACKAGES.md). These are preview budgets, not cross-profile limits.

同时最多四个工作进程，每应用一个。保留最近 64 条任务摘要。故障不静默重试。观察任务期间再次编辑会保存文档，但可能停止订阅，需检查任务。一个文档集合最多 128 份、正文合计 512 KiB。单份报告最多 256 KiB，每摘要保留八条。默认包存储含回滚共 64 MiB，单模块最多 8 MiB，线性内存最多 32 MiB。附件只存储校验，程序不能读取。恢复规则见包管理说明。以上为预览预算，不作为跨规格统一限制。
