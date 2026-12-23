# ADR-050 · Full boot and file access / Full 启动与文件访问

[Plan / 计划](../../management/PLAN-141-150.md) · [ADR-049](ADR-049-workspace-services.md) · [Traceability / 追溯](../../docs/TRACEABILITY.md)

## Decision / 决策

Keep the USB system image read-only. Without a block controller Full stays volatile. With the enrolled network topology keep the existing paired workflow. Only an offline QEMU desktop with one marked 1 MiB virtio disk, expected identity and canonical contents may open the local F8 store. Never initialize an unknown disk. Make the storage mode visible. Limit writes to the document page and check the result after synchronization. Stop on uncertainty. This separates user data from image replacement without migrating existing volumes.

系统 USB 镜像保持只读。无块控制器的 Full 使用内存，已登记网络拓扑保留双端流程。仅离线 QEMU 桌面且唯一的 1 MiB virtio 盘标记、身份及内容均合规时打开本地 F8 存储。禁止初始化未知磁盘。界面标明存储模式，仅改写文档页，同步后回读核验。结果不确定即停。用户数据与系统镜像分离，不迁移原有卷。

## Trust and compatibility / 信任与兼容性

A virtual serial and checksum detect mistakes, not authorship. A torn page may make the entire store unreadable. Preserve the original, never repair in place. The private Linux file service uses a separate format. Import only the validated synthetic demo from a stopped session into a new root. Grant a declarative package a single path read only after separate review. No native code loading. Keep controlled directories exclusive to one trusted operator.

虚拟序列号与摘要只辅助识别错误，无法认证来源。撕裂写可能使整个文档区不可读。保留现场，不原地修复。Linux 私有文件服务采用独立格式，仅允许从已停机演示导入核验过的合成文档到新根目录。另行复核后，授予声明式应用一次指定路径的读取权。不加载原生代码。受控目录由可信操作员独占。

Online remains the usual model path. The reviewed task inbox requires settled advice, a matching ledger generation and a second human decision. A task entry grants no device control. Keep Edge/Micro receipts separate. Missing state, uncertain delivery or revocation must stop further action. Both stores can be rolled back together by their host. Keep formal REQ-005/034/045/089/090 and CTS-049/090/100/101 evidence separate.

常规推理走线上。待办要求建议已结算、账本代次一致且人工再次确认。待办不授予设备控制权，Edge/Micro 回执独立保存。状态缺失、交付未决或撤权时停止动作。宿主仍可能同时回滚两个数据库。上述需求与正式验收证据分别记录。
