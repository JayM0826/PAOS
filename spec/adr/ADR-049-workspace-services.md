# ADR-049 · Workspace services and host boundaries / 工作区服务与宿主边界

2026-12-23 · v0.7 Alpha · [#335](https://github.com/JayM0826/PAOS/issues/335) · [131–140](../../management/ROAD-111-150.md) · [ADR-047](ADR-047-workspace.md) · [ADR-048](ADR-048-renewal.md)

## Decision / 决策

Keep editing and app management inside Full. Keep online inference and USB candidate preparation on the trusted host, separate from the guest and from each other. Local tools must remain usable when a provider is unavailable. A displayed suggestion, a saved report and a verified image each require a separate decision before any external action.

编辑和应用管理留在 Full 内。线上推理和 USB 候选文件准备由可信宿主分别处理，与来宾隔离。服务商不可用时仍须能使用本地工具。展示建议、保存报告或核验镜像后，如需对外操作，均须另行决定。

## Workspace / 工作区

[Apps](../../distribution/unified/APP_CATALOG.md) controls five built-ins for one desktop session. Check registration on every launch path. Disabling blocks opening. Removal requires confirmation and preserves saved data. Reinstallation enables the same packaged code. Leaving the catalog cancels pending removal. A new session starts with all five enabled. Labels describe capabilities and grant no authority. No downloads, third-party manifests or dynamic code loading.

应用目录管理本次桌面会话中的五个内置应用。所有启动入口均检查登记状态。停用后无法打开，卸载须确认并保留已存数据，重装启用原有内置代码。离开目录即取消待确认的卸载。新会话默认启用全部五项。能力标签仅供说明，不授予权限。不引入下载、第三方清单或动态代码加载。

Files keeps its read-only report view. [Documents](../../distribution/unified/filestore.py) stores up to eight short texts in one private snapshot bound to the app, domain, enrollment and device. Names are local labels of one to twelve lowercase ASCII letters or digits. Never resolve them as paths. Verify the staged snapshot before replacement and block ambiguous recovery. Keep names and text out of report exports, inference and approval prompts for external actions. Use synthetic data in the lab. The volume holds plaintext.

文件页保留只读报告视图。文档应用将最多八份短文本存入单个私有快照，绑定应用、域、登记身份和设备。名称仅为一至十二位 ASCII 小写字母或数字组成的本地标签，禁止解析为路径。替换前核验暂存快照，恢复状态不明时阻断访问。报告导出、推理和外部操作授权提示均不包含文档名或正文。实验仅用合成数据，卷内为明文。

## Observation and advice / 观测与建议

The [offline exercise](../../distribution/unified/advice.py) binds a single synthetic Edge observation to the domain, enrollment, peer, session, report number, digest and monotonic sample time. Verify history and freshness before using the latest memory flag. A suggestion can be reviewed without granting device access. Require separate approval for a simulated Micro indication and recheck revocation before delivery. Check acknowledgement, readback and health against the same session and observation. No physical indicator, live UART or online provider participates in this exercise.

离线演练将单次合成 Edge 观测绑定到域、登记身份、对端、会话、报告序号、摘要和单调时钟采样时间。使用最新内存标志前核验历史与时效。查看建议无需授予设备权限。模拟 Micro 指示须独立批准，交付前复查撤权状态。确认、回读与健康信息须匹配同一会话和观测。演练不接入实体指示器、真实串口或线上服务。

The normal deployment preference remains online inference. The optional [host service](../../distribution/inference/report_service.py) previews offline. Only a normalized memory flag enters its fixed prompt. Bind approval to the exact preview, target, model and rates. Require separate transfer and spending authorization for one call. Reserve the ceiling and record intent before sending. Unknown outcomes retain the reservation for reconciliation without automatic retry. An unavailable provider does not authorize model installation or fallback. Local inference requires eligible hardware and an explicit choice.

常规部署仍优先线上推理。可选宿主服务默认离线预览，固定提示词只接收规范化内存标志。确认须绑定准确的预览、目标、模型与费率。单次调用须另获外发和支出授权，发送前预留费用上限并记录意图。结果不明时保留预留额待对账，不自动重试。服务不可用不授权安装或切换模型。本地推理须硬件达标并显式选择。

## Media and evidence / 介质与证据

[USB candidate preparation](../../distribution/unified/usb_candidate.py) exports only the pinned Full PC image into a new private directory isolated from source, bundle and lab state. Check GPT and read back the digest before publication. Keep incomplete output unpublished. This operation provides no device write, activation, signing or release authority. Record actual verification in [PROGRESS](../../PROGRESS.md). Offline doubles and file checks cannot establish live billing, hardware operation or physical boot.

USB 候选文件准备仅将已固定摘要的 Full PC 镜像导出到新建私有目录，与源码、制品及实验状态隔离。正式命名前检查 GPT 并回读核验摘要。未完成的输出不得作为成品使用。此操作不授予写设备、激活、签名或发行权限。实测另记入进展。离线替身和文件检查无法证明实际计费、硬件操作或实机启动。
