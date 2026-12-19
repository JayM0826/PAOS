# One build interface, three profiles / 三种运行规格共用一个构建入口

[Roadmap / 路线](../ROADMAP.md) · [Profile definitions / 规格定义](../spec/zh/PAOS-Architecture-v0.5-zh.md#s04) · [Build requirements / 构建要求](../spec/en/PAOS-Architecture-v0.5-en.md#s40) · [ADR-032](../spec/adr/ADR-032-ui-independence.md) · [Prior run / 上轮](https://github.com/JayM0826/PAOS/issues/206#issuecomment-7870079977)

At `b1aad71`, three x86_64 guests can finish a memory check while the panel is gone. The lab has fixed images and no Micro participant. Keep that demonstration. Add a Cortex-M3 board in QEMU. Only the classification may cross its serial channel. A new panel must recover the original run after the indicator acknowledges it.

起点 `b1aad71` 已能在面板关闭后用三台 x86_64 虚拟机完成内存检查。保留这套固定镜像实验，新增一块 QEMU Cortex-M3 仿真板。只允许向该板传送任务编号和分级结果，收到指示器回执后，新面板须能恢复原任务。

| Batch / 批 | Work / 工作 | Acceptance / 验收 |
| --- | --- | --- |
| [36](https://github.com/JayM0826/PAOS/issues/212) | Profile and build selection / 分离运行规格、硬件和界面 · REQ-005/006/091–093 | List valid builds, resolve a graphical and a headless target, reject unsupported combinations and removal of required services. / 列出可用构建，解析有屏和无屏组合，拒绝错配与缺失必需服务。 |
| [37](https://github.com/JayM0826/PAOS/issues/213) | Boot a Cortex-M Micro image / 构建并启动 Cortex-M Micro 固件 · REQ-005/006/091–093 | Cross-compile an isolated bare-metal status indicator. Boot in QEMU, verify one bounded request, a negative case and a receipt. / 交叉编译独立裸机状态指示器，仿真启动并检查单次请求、拒绝与回执。 |
| [38](https://github.com/JayM0826/PAOS/issues/214) | Unified build and artifact verification / 统一构建入口与产物核验 · REQ-005/006/091–093 | Build Full and Edge Linux lab images and Micro firmware through a fixed dispatcher. Verify selection, removal, revision and file hashes. Reject substitution. / 通过固定入口构建 Full、Edge Linux 实验镜像和 Micro 固件，核对裁剪、版本及文件摘要，拒绝替换。 |
| [39](https://github.com/JayM0826/PAOS/issues/215) | Offline cooperation policy and receipt / 离线协同策略与执行回执 · REQ-003/005/006/014 | Choose a supported service by explicit local policy. Check resource limits, denial, revocation and repeated delivery. Exercise a local routing decision without external RPC. / 按本地策略选择适用服务，验证资源、拒绝、撤销和重复投递，无外部 RPC。 |
| [40](https://github.com/JayM0826/PAOS/issues/216) | Cooperate across x86_64 and Cortex-M / 跨 x86_64 与 Cortex-M 协同演示 · REQ-003/005/006/014/091–093 | Run a four-guest memory assessment with the desktop panel closed, pass only the decision to Micro, verify its receipt and restore the result. Replay the evidence and reject tampering. / 四个仿真节点在面板离线时完成内存分析，Micro 只接收判定并确认，面板恢复，回放验证并拒绝改动的记录。 |

## Architecture review / 架构审核

- **Selection.** Profiles set behavior requirements. The target chooses a hardware recipe. Role and UI are separate options. Permit only tested combinations. A build record must name its revision and bind its plan and bytes. It cannot certify conformance, provenance or authority.
- **选择。** 运行规格规定行为，目标选择硬件配置，职责与界面各自声明。只开放有依据的组合。构建记录绑定修订版、配置和产物字节。记录本身不能证明合规、可信来源或操作权限。
- **Boot.** Keep the PC UEFI image, direct-kernel Linux guests and bare-metal firmware distinct. Exclude the panel from headless nodes. Trim optional diagnostics while retaining rejection paths and the required indicator. Emulators use no real devices.
- **启动。** 区分 PC UEFI 磁盘、直启 Linux 来宾和裸机固件。无屏节点不含面板。移除可选诊断时保留指示与拒绝路径。仿真不接实体设备。
- **Delegation.** Use dedicated local pipes under one trusted operator. Bound each exchange and permit one task. Exercise refusal, revocation, uncertain delivery and replay. An inference result cannot grant permission. No public listener or remote peer identity claims.
- **委托。** 单一受信操作者使用专属本地管道。限定每次交换，只执行一个任务。检查拒绝、撤销、不确定投递与重放。推理结果不能自行授权。不开放网络监听或声称已认证远端身份。

## Integration / 集成

G0/G1/G3/G4/G6 · WP-021/022/033B/053A/060/062 · ADR-032. Baseline b1aad71 has a three-guest lab and separate image scripts. One package and one independent review plus fixes per batch. Check scope before, during and before merge. Eight agents maximum across 36–40, ordered integration. No network service, credentials, physical activation, added spending, signing, or CTS promotion. Tokens and cost unknown. Stop after 40.

起点 b1aad71 有三机实验和分散构建脚本。每批一包、独立审核与修复，立项、中期、合并前核对范围。主进程跨批直管最多 8 人，顺序合并。禁用持续模式，不开放网络服务、不使用实机或新增支出、不签名或升级 CTS 状态。费用和令牌未知。止于 40。

One tracking issue, an isolated integration worktree and a generated handover per batch. Review scope before submission, test the combined tree and merge in dependency order. On regression hold dependent work, recheck the fix or revert the reviewed PR. No database migration. Measure host samples, recorded assignments and CI windows separately. Preserve the status of 118 CTS cases and 10 language evaluations.

每批一份跟踪任务、独立集成工作树和生成的交接摘要。提交前复核范围，验证组合后的代码树，按依赖顺序合并。回归时暂停相关集成，复核修复或经审核回退对应 PR。无数据库迁移。分别统计整机采样、受派区间和 CI 时长。保留 118 项 CTS 与 10 项语言评估状态。
