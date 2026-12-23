# ADR-051 · Guest services / 来宾服务

[Plan / 计划](../../management/PLAN-151-170.md) · [Previous storage / 存储基线](ADR-050-independent-storage.md) · [Replay / 复验](../../distribution/unified/BETA.md)

## Decision / 决策

Keep the offline Full guest self-contained. On the premarked virtual disk retain the original root page. Use a separately checked page for the fixed work directory. Empty work uses the original all-zero padding. Legacy readers reject populated extensions. Never downgrade a populated disk. Preserve a separately pinned copy before changing readers.

离线 Full 自主运行。专用虚拟盘保留旧根页，固定工作目录独立分页校验。空工作页沿用全零填充。旧工具拒绝含扩展内容的盘，禁止直接降级。变更读取器前须单独保存已核验副本。

The trusted editor passes only selected saved text to the built-in reviewed text service. The embedded definition matches the reviewed LF package. The service shares a process with the UI. No package downloads, arbitrary code, process sandbox or new device permissions. Keep this convenience service out of Edge and Micro. F3 reports the latest local observation. No inference is dispatched. Online inference remains the normal policy, local models require eligible hardware and explicit selection.

可信编辑器仅向已复核的内置统计服务传入选中且已保存的正文。内嵌定义与复核过的 LF 包一致。服务与界面同进程，不下载包、不执行任意代码、不提供进程沙箱、不增加设备授权。Edge 与 Micro 不带该服务。F3 显示最近一次本机观测，未派发推理。线上仍为常规路径，本地模型须硬件达标且主动选择。

## Recovery and evidence / 恢复与证据

A sealed digest must be retained separately. Zeroing the entire work page can look like deletion. Detect corruption and reject uncertain state. Only restore a verified stopped synthetic snapshot to a new regular file. The host still performs recovery and cross-node evidence checks. Edge settlement does not independently attest raw UART frames. REQ-005/034/045/089/090 and CTS-049/090/100/101 remain separately tracked.

摘要须独立保存，工作页整页清零可能与主动删空相同。损坏或未决状态须拒绝。仅将已停机核验的合成快照恢复到新普通文件。恢复与跨节点证据核验仍在宿主执行。Edge 结算记录无法独立证明原始串口帧。上述需求及正式验收单列。
