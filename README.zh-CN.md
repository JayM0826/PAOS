![PAOS](assets/brand/paos.png)

# PAOS · 个人智能体操作系统

**面向多种硬件、可独立启动的 AI 原生操作系统**

[English](README.md) · [项目主页](https://paos-project.wenzaiyin.chatgpt.site/zh.html) · [技术白皮书](docs/PAOS-BRIEF.md) · [讨论区](https://github.com/JayM0826/PAOS/discussions)

**一套系统，多种设备，共享智能。** 我们希望电脑、边缘节点和微控制器各自独立启动，在用户授权下共享能力。Full、Edge、Micro 是可裁剪的运行规格，图形界面与核心分离。PAOS 优先使用线上模型，硬件满足要求时可选择本地推理。

**v0.8 Alpha · 开发者预览**　目前建议在 QEMU 中体验。普通电脑实机兼容性、整盘断电恢复和生产级安全仍待验证。

## 启动 Full 原生桌面

来宾自行绘制画面并接收 USB 键盘输入。按 **G** 给当前应用授予五分钟读取权限，**R** 运行，**V** 撤权。用 **1** 和 **2** 在资源监视器与进程计数之间切换。默认内存会话无需宿主命令桥、网络或可写磁盘。

![QEMU 中完成授权读取后的 Full 桌面](assets/paos-full-450.png)

[净机准备](distribution/preview/CLEAN.md) · [启动说明](distribution/preview/START.md) · [验收结果与限制](management/PLAN-441-450.md)。当前为 x86-64 UEFI 私有候选，已在 QEMU 验证。下方操作台是同一镜像的独立模式。

### 启动 Full 私有预览版

[DP1 RC1 体验指南](management/DP1-DRAFT.md) · [验收与发行状态](management/PLAN-456.md)。当前仅供内部验收，尚未开放下载。

[隔离 Debian 验收与来源清单](management/PLAN-455.md)记录断网 QEMU 测试及尚未完成的发行检查。

[发行归档验收](management/PLAN-454.md)在空 Linux 用户目录下检查当前文件清单、无显示启动和独立项目创建。尚未公开分发。

[核验归档及环境](distribution/preview/START.md) 后，Windows 双击 **Start.cmd**（需 Python 启动器、Tk 和已配置的 WSL），图形 Linux 运行 `python3 -IB sdk/launch453.py`。Windows 工具栏支持导航，授权另按键确认。关机后内存变更消失。

在包内运行 `python -IB sdk/install453.py DEST`，即可将离线 SDK 和示例安装到包外新目录，无需克隆仓库。编译应用需 Rust 和 Wasm 目标。

### 在 Full 预览版中使用中文

在 Windows 查看器输入 **查看内存和进程**，点击 **预览计划**。直接使用 USB 键盘时按 **T**，输入 `neicun he jincheng` 后回车。核对两项读取范围，按 **Y** 授权一次或按 **Esc** 取消。离线词表仅支持限定查询。

![来宾桌面的内存与进程报告](assets/paos-chinese-452.png)

### 在来宾桌面输入任务

按 **T**，输入 `memory and processes` 后回车。核对两项读取操作，按一次 **Y** 执行，或按 **Esc** 取消。来宾查询已安装工具并复用 SDK 离线规则，无需模型或网络。Windows 查看器仅转发支持的按键，请输入最多 48 个英文字母和空格，并在确认前核对屏幕上的任务。

[原生验收](management/PLAN-451.md) · [结果截图](assets/paos-task-451.png)

## 用图形控制台或命令行规划任务

安装进程探针和资源监视器后，输入 `plan 查看进程数量和可用内存`。核对选中的工具，用 `next` 逐步执行已授权的操作。两个入口共用控制器，图形控制台运行在操作员电脑上，应用运行在 Full 内。

默认用中英文规则离线规划。在单独的宿主辅助线上实测中，Qwen3.7-Plus 为一个固定公开问题选择了内存查询，来宾运行已安装的监视器并在重启后保留报告。线上实测只覆盖这一项意图。

[启动指南](distribution/preview/START.md) · [线上测试开关](distribution/inference/PREVIEW_PLAN.md) · [验收记录](management/PLAN-431-440.md)

## 在同一台 Full 虚拟机中访问系统资源

运行 `tools` 查看已安装工具及其能力。可以授权应用读取单个文档，或查看进程、网卡、块设备和写入事件的汇总信息。用 `call` 验证委托调用，再撤权、重启并核对结果。离线预览由操作员发起委托，未接入外网或模型规划器。

[体验控制台](distribution/preview/START.md) · [探针源码](examples/developer430/main.rs) · [421–450 路线](management/PLAN-421-450.md)

## 在仓库外开发 PAOS 应用 · 首个开发者预览候选版

在同一台 Full x86-64 虚拟机中安装两个 Rust 应用。让文档巡检器检查一组测试文档，修改待办识别规则，再回滚。也可以授权资源监视器读取来宾 CPU、可用内存与磁盘空间，重启后比较变化。报告保留，权限随会话结束失效。

[快速启动](distribution/preview/START.md) · [开放 SDK](sdk/preview/README.md) · [应用源码](examples/developer420/README.md) · [构建与复验](management/PLAN-411-420.md) · [验收记录](https://github.com/JayM0826/PAOS/issues/503)

当前为离线源码预览。未签名 QEMU 包仅供私有验证。独立应用卷与 Wasm 工作进程通过授权快照提供资源。AI 角色验证明确委托，未调用线上模型。暂不支持任意 Linux 程序、GUI 工具包或实机安装。

### 在控制台空闲时定时观测文档 · 第 401–410 批

在 [Full 控制台](distribution/unified/AGENT_CLI.md#schedule-a-timed-observation--设定定时观测)为文档设置时间表，随后放下键盘。只要服务仍在运行，就能按时记录观测时刻、文档版本和字节数。可以暂停和恢复观察，也可以中止定时观测，再重开同一卷确认它保持中止。

每条规则最多保留 16 次观测。观测不授予权限、不调用模型、不启动任务。本预览覆盖[有界本地观测](management/PLAN-401-410.md)，持续自治仍待验证。

### 让系统记住一条文件观察规则 · 第 391–400 批

在 [Full 控制台](distribution/unified/AGENT_CLI.md#remember-a-file-watch--记住文件观察规则)为一份文档设置巡检偏好。编辑时系统生成预览。单独授权并启用一次触发后，还可以自动采样可用内存。再次编辑时，先将建议步骤与原目标对照，再决定是否批准新版。

偏好跨重启保存，单次触发随会话结束而失效。[模型建议](distribution/inference/REPLAN.md)不能直接执行任务。[范围与恢复验证](management/PLAN-391-400.md)。

### 文档改了，任务如何继续 · 第 381–390 批

[试一次巡检](distribution/unified/AGENT_CLI.md#replan-after-an-edit--编辑后重新规划)。先采样内存、测量文档，再于写保护生效前修改文档。旧检查回执留在历史中。核对新版并重新授权后，系统可在重启后完成任务，无需重复采样内存。

[仓库外审核工具](sdk/replan/README.md)可建议下一条命令，授权由操作员掌握。Full 控制台还可查询线程、网络接口和块设备数量。[范围与验收](management/PLAN-381-390.md)。

### 先看懂模型的建议，再授权执行 · 第 371–380 批

在 [Full 控制台](distribution/unified/AGENT_CLI.md#review-a-plan--审核计划)试用 `plan ask alpha note How many bytes are in this document?`。系统列出当前文档版本可用的工具。操作员转交模型建议，核对动作并单独授权。执行前可取消，重启后可查任务回执。

[线上适配器](distribution/inference/PLAN.md)只在明确批准后发送固定公开问题，来宾保持离线。[独立 Python 示例](sdk/plans/README.md)可在仓库外预览待审核命令。[范围与 A2 验收条件](management/PLAN-371-380.md)。

### 让智能体测量一份文档 · 第 361–370 批

[进入 Full 控制台](distribution/unified/AGENT_CLI.md#discover-and-delegate--发现与授权)，保存一份短文档，查看版本，授权 `alpha` 测量它。撤销剩余次数并重启后，再次调用应被拒绝，首次回执仍能查到文档字节数。

开发者只用 Python 就能[在仓库外选择资源](sdk/resources/README.md)，由操作员审核命令。目前注册表包含三项内置操作。Edge 和 Micro 分别提供[独立启动检查](distribution/unified/profile_smoke.py)。[查看至第 450 批的路线](management/PLAN-361-450.md)。

### 把目标交给常驻智能体 · 第 351–360 批

在 [Full 域版控制台](distribution/unified/AGENT_CLI.md#resident-goals--常驻服务目标)新建一份名为 `note` 的测试文档，输入 `goal submit alpha survey note`。本地规划器根据规则，为 `alpha` 推导出三个步骤，依次读取可用内存、测量文档大小、在本服务内保护该版本免受改写。提交目标只会生成计划供预览。操作员通过 `goal start` 提供授权后，后台工作线程逐步核验并记录结果。

服务保存执行进度，队列仅存在于内存。重启后，先核对回执，再用有效授权显式启动剩余步骤。如果某一步结果未决，后续执行会被阻止。三种目标（`audit`、`guard`、`survey`）均可离线运行，无需调用模型。

[第 351–400 批路线](management/PLAN-351-400.md)将任务规划、用户授权下的资源访问和中断恢复列为研发重点。按实际可观察的行为，用 A0–A5 标准评价 AI 的六个核心角色。[设计与限制](spec/adr/ADR-064-resident-goals.md) · [实测记录](PROGRESS.md)

### 在 PAOS 仓库外开发应用

将[单文件 SDK](sdk/apps/paos_app.py) 复制到空目录，用 Python 3.11 或更高版本离线构建并审查 API 1 软件包。

~~~sh
python paos_app.py build org.demo.stat 1 file.inspect --program "value 2 *" -o app.json
python paos_app.py inspect app.json
~~~

在 Full 预览版中，操作员可安装经审核的软件包，并单次批准资源读取。应用只接收一个整数，例如所选文档的字节数。Core 核验读取操作，受限 WebAssembly 解释器计算应用结果。[SDK 教程](sdk/apps/README.md) · [双启动实验](distribution/standalone/package_vm.py) · [实测与限制](https://github.com/JayM0826/PAOS/issues/488)

### 换一台电脑继续研发

用 Git 克隆项目，在 Codex 打开仓库根目录，输入 **「接管 PAOS，检查环境，汇报当前交接。」** 无需复制历史对话。安装 Python 3.11 或更高版本后，在 Windows 运行 `./bootstrap.ps1`，Linux 运行 `bash bootstrap.sh`，默认离线检查。[初始化依赖、核对 GitHub CI 和构建 Core](management/TAKEOVER.md)。

### 重启后，授权还能用几次？ · 第 331–340 批

Full 原型新增本地计算域，包含一名所有者和两个固定智能体 `alpha`、`beta`。所有者可指定文档版本、授权次数和有效期。**QEMU 两次启动已核对剩余次数和首条回执。** [实测与限制](https://github.com/JayM0826/PAOS/issues/484)。 这是使用私有 `domain.1` 卷的 QEMU 离线实验，未验证硬件身份、多用户隔离或线上推理。

1. 按[控制台教程](distribution/unified/AGENT_CLI.md)准备经审核的域版镜像并新建会话。用 `identity list` 核对身份，允许 `alpha` 检查同一份合成文档两次。
2. 先让 `beta` 尝试使用该授权，预期被拒绝且仍剩两次。再让 `alpha` 使用一次，退出并重新打开同一会话。核对首次执行的回执和剩余的一次授权。
3. 如需单独运行[两次启动自动验证](distribution/standalone/domain_vm.py)，请使用教程中的镜像和摘要，指定新的证据目录。该流程还检查次数耗尽、身份轮换及两个智能体提交的作业。

~~~sh
python3 -B -m distribution.standalone.domain_vm "$image" "$lab/domain" --sha256 "$pin"
~~~

[第 331–340 批计划与验收门槛](management/PLAN-331-340.md) · [本地授权架构](spec/adr/ADR-062-local-domain.md) · [从只读副本导入](distribution/unified/MIGRATE.md)

### 通过终端给智能体授权 · 第 321–330 批

在私有 QEMU 台架中给 Full 镜像接上独立的智能体卷，即可在没有桌面和网络的情况下使用串口终端。可以让内置代理检查文档大小、保护某个版本免受覆盖，或读取可用内存。逐项批准、重启后查回执，也可以撤销尚未使用的授权。可选图形任务面板共享同一会话。只有操作员能解除写保护。

原控制台为单用户实验，使用固定本地工作进程，原 Home 卷保持独立。该实验未接入线上模型，也未验证公共远程接口、长期智能体身份或通用文件系统访问。

[启动终端](distribution/unified/AGENT_CLI.md) · [Python SDK 预览](sdk/python/README.md) · [六条原则](spec/zh/PAOS-Architecture-v0.5-zh.md#ai-principals) · [第 321–380 批原计划](management/PLAN-321-380.md) · [实测记录](PROGRESS.md)

[![三规格仿真中重启后查看保存的内存对比](assets/paos-unified.png)](showcase/paos-qemu.mp4?raw=true)

[20 秒 QEMU 实测截图集](showcase/paos-qemu.mp4?raw=true) · [从源码构建](distribution/unified/README.md) · [参与贡献](CONTRIBUTING.md)

### 重启后，在同一块盘上接着做事 · v0.8 Beta 研发中

按 **F8** 进入文件管理，按 **N** 新建，输入文件名后按 **F6**。输入 `count files`，或输入 `cha wenjian` 后按 **Tab** 转成「查文件」。按 **F6** 保存，再按 **A** 查看任务、**G** 批准、**R** 执行。在任务面板按 **N** 新建下一项，按 **F7** 返回列表，按 **H** 打开历史，用左右键翻阅。

同一份 Full 镜像可使用临时内存会话，也可接入 Home 专用日志盘，跨重启保留文档、Meter 授权和最多 128 项任务。计数在本地完成。下方的联网分类实验需要另行配置受限网络。中文组句仅覆盖已支持的任务词汇。

[离线体验 Home](distribution/unified/HOME.md) · [第 291–320 批验收](management/PLAN-291-320.md) · [通往 v1.0 的路线](ROADMAP.md)

### 离开任务面板，等系统通知你 · 受限网络

在 Full 仿真桌面按 F8，把 `show total memory` 保存为 `demo`。按 A 查看，G 批准，R 启动，F7 返回文档。分类完成后，桌面会主动提示。按 A 重开任务，再按 R 确认，Core 才会读取内存。公开演示使用隔离 TLS 替身。

还可以分别在新卷上试用 `count files`、`count apps` 和 `show cpu count`。这些请求由 PAOS 本地处理，不领取模型凭据。经批准的内存分类由独立服务用户通过受限网络完成，桌面没有外部网络接口。

[复验主动通知](distribution/unified/EVENT-290.md) · [身份与凭据边界](spec/adr/ADR-059-event-service.md) · [实测记录](PROGRESS.md)

### 三个可核对的实验

- [系统恢复](distribution/unified/RECOVERY-240.md)　八次 Full 启动、两次强制终止。专用卷上五类合成数据同代恢复，已撤销的权限没有回来。
- [设备协同](https://github.com/JayM0826/PAOS/issues/455)　三规格回归完成 21 次启动，另一次实验验证断网重连。
- [智能任务](distribution/unified/ALPHA.md)　一次受限网络实验中，Full 通过主机转发访问 Qwen3.7-Plus，系统自行检查临时存储。

### 保存文件时突然断电，会留下什么？

[复验四次启动](distribution/unified/SHARED-250.md) · [存储设计](spec/adr/ADR-055-shared-volume.md) · [实测记录](PROGRESS.md)

在可选的 Full QEMU 实验中，F8 文档和 F9 Meter 已共用一份日志。编辑已保存的文件，在修改提交前强停虚拟机。重启后可以一起核对原文和未使用的授权。运行 Meter 并卸载后，再次打开文档。实验只用合成专用盘，旧卷仍独立。

### 重启之后，一次授权还有效吗？

[在 Full QEMU 体验 Meter](distribution/unified/METER-245.md) · [独立 Linux 样例](examples/meter245/README.md) · [第 241–260 批路线](management/PLAN-241-260.md)

在 F9 安装 Meter 后直接运行，系统会拒绝。授权一次，重启后就能通过 Core 读取可用内存。另一次实验在使用前撤权并强停虚拟机，重启后应用仍不能读取内存。这项可选实验需要一份已审核声明和专用虚拟盘。普通桌面保留内置应用目录。

<details><summary>展开历次系统演示、复验步骤和限制</summary>

## [中断后恢复](distribution/unified/RECOVERY-240.md) · 第 221–240 批

**Full 在 QEMU 中通过八次启动验证，其中两次强制终止。** QEMU 演练使用一块 1 MiB 的合成专用盘。更新中断后，核对应用声明包、委托、任务、身份和 `demo` 文本是否来自同一个已提交的版本。结果未决的任务须保持禁止重放。本次仅验证这五项的一致性，未验证全盘恢复或实机断电。

## v0.8 Alpha · [Core 应用](distribution/unified/CORE-APPS.md) · 第 201–220 批

**两个外部声明包已分别通过 Full 启动验证。** 桌面与应用现在共用 Core 内存任务和回执校验。[实测记录](PROGRESS.md) · 从本地单独交付的 PAOS-Meter 源码归档开始。选择 `meter.json` 查看可用内存，或选择 `total.json` 查看内存总量，单位均为 MiB。每份声明只请求一种 `memory.read` 读数。安装前先审阅文件，并用独立核准的 SHA-256 摘要核对原始字节。

[第 201–250 批计划](management/PLAN-201-250.md)将 Linux 操作员流程与一次性 QEMU 来宾联验分开。计划要求两份样本各启动一次 Full。每次启动后，来宾须安装声明、执行一次 Core 任务并卸载声明，之后才能发布回执。摘要匹配仅说明文件与审阅的版本一致，不能证明发布者身份或授予访问权限。运行时只解释声明。本次联验不涵盖任意第三方代码执行或来宾内持久安装。

## v0.8 Alpha · [来宾联网与系统服务](distribution/unified/ALPHA.md)

Full 在来宾内通过受限透明中继真实调用了一次 **Qwen3.7-Plus**。模型把公开样本分为 `system`，PAOS 在本地检查临时存储，返回 `ready`。宿主负责提供凭据和转发密文。[联验证据](PROGRESS.md)

[Full 来宾联验](distribution/unified/alpha_guest.py)在 QEMU 中测试一条固定的存储状态问题。[受限网络](distribution/standalone/alpha_vm.py)只提供两条私有通道，分别用于透明 TCP 转发和控制。来宾自行核验 TLS 服务端并检查自身临时存储的可用空间。此模式没有默认网关，仍不支持通用联网。[测试替身](distribution/standalone/alpha_fixture.py)返回预设分类。来宾调用真实模型前仍须单独核准数据外发和支出。

另一次启动时接入预标记的数据盘，按 **F8** 选中已保存的文档。按 **S** 启动[独立的可信统计进程](distribution/unified/app_process.py)。若统计失败，文档保持不变，按 **F7** 返回列表。此项验证仅覆盖一个内置应用，第三方应用隔离仍待验证。

[此前的宿主联验](distribution/inference/TUNNEL_TRIAL.md) · 可信宿主经显式选择的 TLS 隧道完成了一次 Qwen3.7-Plus 查询。模型识别固定问题，PAOS 在本地检查磁盘空间。该结果仅适用于宿主。

## [v0.7 Beta · 在 Full 内分析已保存的文档](distribution/unified/BETA.md)

![重启后在系统内统计已保存文档](assets/paos-beta-stats.png)

使用预标记的 QEMU 数据盘，按 **F8、W** 打开工作目录。保存短文档并关机，重启后按 **F8、W、S**。内置服务直接计算四项指标，无需导出正文。**F3** 根据来宾内存采样说明离线准入。仅接 USB 时仍用内存。实机安装和任意第三方包运行仍待建设。

## [第 141–150 批 · 独立虚拟电脑重启后打开文档](distribution/unified/INDEPENDENT.md)

![第二次启动后从本地盘重新打开文档](assets/paos-local-disk.png)

Full 从只读 USB 镜像启动。接入专用虚拟数据盘后，无需配对服务器，F8 文档即可跨关机保存。只接 USB 时仍使用内存。关机后，Linux 台架可导入合成文档并单独授权声明式文本应用读取一次。第 141–150 批未验证实机安装或真实模型推理。

## [第 131–140 批 · 创建文档与管理应用](distribution/unified/EXPERIENCE.md)

![Full 虚拟 U 盘启动后的内置应用目录，QEMU 实际画面](assets/paos-usb-apps.png)

在已登记的 Full 来宾中按 **F8**，再按 **N**。输入 `demo`，按 **F6** 创建空文档。输入 `paos`，再按 **F6** 保存正文。按 **O** 重开文档。**F5** 仍用于浏览只读报告。按 **F9** 打开[内置应用目录](distribution/unified/APP_CATALOG.md)。移除应用只影响本次会话，已存数据会保留。

[单独从虚拟 U 盘启动](distribution/unified/USB_CANDIDATE.md)后，按 **F1** 进入内存工作区，**F8** 管理文档，**F9** 管理应用。关机即清空本次会话。可选的[宿主机报告命令行工具](distribution/inference/REPORT_SERVICE.md)用一项内存标志预览请求。[离线协作演示](distribution/unified/ADVICE.md)使用合成观测与模拟设备。两者均独立于编辑器。本演示不实际外发、不产生费用、不操作实机。

## [第 121–130 批 · 重启虚拟机后重开便签](distribution/unified/PERSISTENCE.md)

在 Full 来宾按 **F2** 打开便签。看到保存控件后，按 **F6** 保存当前便签，确认出现 **Saved**。按 **F7** 可在本次会话中停用或恢复便签，保留已有内容。显示 **RAM only** 时，关机后编辑内容会丢失。按上方实验指南使用原登记卷重开已存便签。

Linux 实验环境还支持离线暂存 Full 与 Edge 的替换凭据。切换中断后须先对账才能启动。独立的[宿主机推理试用入口](distribution/inference/TRIAL_SERVICE.md)默认只为一条公开样本离线报价，不读取桌面便签或报告。第 121–130 批未验证真实推理或计费。

## [PAOS v0.7 Alpha · Full 交互桌面](distribution/unified/INTERACTIVE.md)

写一条便签，查看设备，再回到刚才的编辑位置，全程无需发起新的比较。**第 111–120 批**已将这套键盘桌面集成到统一系统的 Full 来宾中。早期 PC Live 归档包不含这套桌面。

**本机快速预览**可运行 `python -B tools/preview_desk.py`（Python 3.11 以上版本及 Tk），使用合成报告。实际仿真启动请按下方步骤操作。

1. 按[交互仿真指南](distribution/unified/INTERACTIVE.md)启动 Full。按 **F1** 打开主页，再按 **F2** 打开便签（Notes），输入 `test 123`。仅输入合成内容，有保存控件时可主动保存。
2. 按 **F3** 打开洞察（Insights）。它按固定规则汇总最近最多八份已存报告中的可用内存和低内存告警，无需调用模型。没有报告时，页面会提示暂无记录。
3. 按 **F4** 打开设备（Devices），查看已有观测。按 **F5** 打开文件（Files），用 **←** 和 **→** 翻阅较早和较新的已存报告。
4. 按 **F2** 检查便签内容和光标位置。按 **Esc** 返回主页，再按一次 **Esc** 关闭主页。

[里程碑与范围](management/ROAD-111-150.md) · [研发分工](management/WORKSTREAMS.md) · [验证记录](PROGRESS.md) · [English](README.md)

### 前期里程碑 · 三种运行规格与报告保存

不接状态盘时，Full 可以离线查看本机信息。为 Full 和 Edge 接上预先配发的虚拟盘，确认授权后按两次 **Enter**，就能得到两份可用内存对比报告。按 **9** 打开历史，按 **O** 查看更早的报告，按 **N** 查看更新的报告。翻页不会重新采样，也不消耗推理预算。按 **R** 可撤销授权。

失联后，Edge 继续检查本机状态。执行新动作前，系统会重新认证并核对权限。若上一项动作结果未明，系统会阻止重放，保留两端状态卷供[离线检查](distribution/unified/RECONCILE.md)。

![PAOS 冷重启后读取已保存的报告，Full 可用内存为 523 MiB，Edge 为 555 MiB。](assets/paos-unified.png)

一次构建生成两份 x86-64 UEFI 镜像和一份 Cortex-M3 固件。Edge 无屏运行，Micro 经专用串口协商指示能力并回读确认。当前候选制品未签名，在隔离的 QEMU 环境中使用预登记设备。内存读数来自两端来宾内核，意图分类使用 HTTPS 测试替身。实机与线上模型另行验证。

[构建与运行](distribution/unified/README.md) · [架构决策](spec/adr/ADR-046-continuity.md) · [第 101–110 批](management/INTEGRATION-101-110.md) · [证据与边界](PROGRESS.md) · [English](README.md)

### 前期独立启动原型

**[PAOS v0.6 Alpha · 从一份 U 盘镜像独立启动电脑](distribution/standalone/README.md)**

启动后，桌面直接显示可用内存和逻辑处理器数量。即使没有网络、其他设备或模型，按下回车也能发起一次新的采样，由 Rust Core 校验授权并记录回执。这份未签名的候选镜像仅在内存中运行，已通过 QEMU 仿真。

![PAOS 在 QEMU 中完成两次核心任务后的实际桌面](assets/paos-standalone.png)

[跨进程保留 Full 与 Edge 的协作状态](distribution/resident/DURABLE.md) · [离线核对两端历史](distribution/resident/INSPECT.md) · [在开发机联验模型决策](tools/codex_lab/README.md) · [硬件候选](management/INTEGRATION-91-95.md)

以上专项分别验收。独立桌面尚未接入持久用户盘，实机启动和安装仍待验证。

### 联网实验 · 前一阶段

**[PAOS v0.6 Alpha · 常驻系统原型](distribution/resident/README.md)**

Full 和 Edge 从同一份只读 UEFI 镜像启动，各自保留独立状态。Micro 启动自己的 Cortex-M3 固件。在 Full 桌面上确认一次授权，就能反复比较两台设备的可用内存，也能在任务之间撤销授权。Edge 采集本机读数，更新 Micro 指示器并回读确认。两端各自的 Rust Core 保存任务结果。

![首次比较后的 PAOS 桌面，Edge 可用内存更多，剩余任务额度 511 次。](assets/paos-resident.png)

[体验键盘操作](distribution/resident/RUN.md) · [了解系统架构](spec/adr/ADR-042-resident.md) · [测试与边界](PROGRESS.md) · [第 86–90 批](management/INTEGRATION-86-90.md) · [English](README.md)

本原型在隔离的 QEMU 环境中运行。PAOS 常规推理使用线上大模型，受数据外发授权和预算约束。本次用 HTTPS 回环服务验证一种已声明的任务意图。本地模型须硬件达标且显式启用。实机启动另行验收。

### 前期跨架构实验

**[一次光照读取，三台设备协作](distribution/link/README.md)** · Full 与 Edge 分别启动自己的 Linux 内核，通过 TCP 和 TLS 1.3 相互认证。Edge 从 Micro 模拟传感器读到 12 lux。重开身份库，仍可再次读取。轮换 Full 证书后，用旧客户端重连，更新后的 Edge 会在传感器启动前拒绝请求。

[复现五个场景](distribution/link/RELAY.md) · [准备 PC、树莓派 3B 和 ESP32-S3 台架](hardware/bench/README.md) · [第 81–85 批](management/INTEGRATION-81-85.md) · [English](README.md)

网络演示在隔离虚拟机中运行。板级候选镜像有各自的启动流程，实机兼容性另验。

**[突然断电后，任务该不该继续？](distribution/autonomy/README.md)** Full 签发照明任务后关机。Edge 重启，读取 Micro 的模拟光照值，完成任务并保存结果。Edge 再次重启后，Full 可以取回签名回执。另一轮故意扣留执行确认，Edge 会停下来等待核实，避免重复操作。

[复现 13 次来宾启动](distribution/autonomy/RELAY.md) · [UEFI 电脑探测](hardware/probe/README.md) · [树莓派 3B](hardware/armboard/README.md) · [ESP32-S3](distribution/triad/rtos/README.md) · [第 76–80 批](management/INTEGRATION-76-80.md) · [English](README.md)

板级探测和私有委托实验分别在仿真环境运行。实机兼容性仍待验证。

**[Full、Edge、Micro 三规格独立启动](distribution/triad/README.md)** · 电脑关机后，任务还能完成吗？在 QEMU 里，x86-64 Full 委托照明任务后关机。ARM64 Edge 根据 Cortex-M3 的模拟读数决定开灯，核对回执并保存结果。Full 再次启动时直接向 Edge 取回结果。一条构建命令可从源码编译两套 Linux 内核和 Micro 固件。

[按规格构建](distribution/triad/BUILD.md) · [复现七次启动](distribution/triad/RUN.md) · [用两套 RTOS 验证同一 Micro 程序](distribution/triad/rtos/README.md) · [第 71–75 批](management/INTEGRATION-71-75.md) · [English](README.md)

**[身份、隔离执行与恢复](distribution/continuity/README.md)** · 换掉一台设备后，旧凭证还能执行任务吗？在 Linux 实验中轮换证书、拒绝旧授权，在受限进程中处理测量数据，再带着一笔未决费用重启 Core。恢复后可以查看旧回执，退役设备仍然无权执行。选配 UEFI 镜像也会在离线显示结果前核对保存的信任记录。

[架构规范 §22.2](spec/zh/PAOS-Architecture-v0.5-zh.md#s22-continuity) · [升级已有数据库](docs/CORE-UPGRADE.md) · [第 66–70 批路线](management/INTEGRATION-66-70.md) · [验收记录](https://github.com/JayM0826/PAOS/issues/261) · [English](README.md)

**[通用 Core 第一阶段](docs/GENERAL-CORE.md)** · 从空白计算域开始，登记设备与服务，为一项任务授权，重启后继续订阅事件。Linux Core 可以无屏、无模型、离线运行。选配的 UEFI 镜像让桌面、边缘节点和服务器通过同一套 Rust 接口执行任务。Micro 在独立固件中处理限定指令并回执。

[十二项验收标准](spec/zh/PAOS-Architecture-v0.5-zh.md#s22-core-phase-one) · [本地复验](distribution/corelab/ACCEPTANCE.md) · [运行规格对照](distribution/corelab/PROFILES.md) · [第 61–65 批记录](https://github.com/JayM0826/PAOS/issues/255) · [English](README.md)

**[一项任务，两次启动](distribution/assistant/README.md)** · 哪台设备的可用内存最多？在 QEMU 中，桌面、边缘节点和服务器从同一份 PAOS UEFI 镜像启动。单独确认后，系统比较三台来宾的实时读数，核验 Cortex-M3 回执，再保存推荐。如果桌面在提交记录后、显示结果前突然关机，再次离线启动也能看到这次推荐和原有余额。未完成的任务不会自动重试。

[![PAOS 桌面在 QEMU 离线重启后显示保存的推荐和余额](assets/paos-assistant-recovery.png)](distribution/assistant/EVIDENCE.md)

[复现两次实验](distribution/assistant/RUN.md) · [第 56–60 批记录](https://github.com/JayM0826/PAOS/issues/249) · [至第 65 批的路线](management/INTEGRATION-46-65.md) · [English](README.md)

这份选配镜像通过仿真键盘接收两条预设问题。来宾使用隔离的 HTTPS 固定应答服务进行评测，设备读数不进入提示词。临时状态盘仅在当次实验内跨虚拟机重启保留。普通电脑实机启动、长期存储和真实模型效果仍待验证。默认 PC Live 保持离线。

**[推理策略](distribution/inference/README.md)** · 常规路径是经用户批准目的地后调用线上模型。本机推理需要用户主动选择，且硬件实测达标。Rust CPU 分类器在独立的 [Linux 实验](distribution/inference/ACCEPTANCE.md)中验证。

**[一份启动镜像，三种设备职责](distribution/fabric/README.md)** · 桌面、服务器和边缘节点在 QEMU 中独立启动，通过隔离以太网发现彼此。桌面服务核验对端身份，面板关闭期间继续执行任务，等待 Edge 转回 Cortex-M3 的回执。[复现断网恢复](distribution/fabric/RUN.md) · [第 46–65 批路线](management/INTEGRATION-46-65.md) · [验收记录](https://github.com/JayM0826/PAOS/issues/236)。

来宾网络使用操作者批准的临时身份。演示用固定阈值判断内存状态。普通电脑实机启动、持久配对与模型推理仍需分别验收。

[![QEMU 中收到 Micro 回执后的 PAOS 桌面实测画面](assets/paos-guest-task.png)](distribution/fabric/PANEL.md)

**[两台服务器，任务交给谁？](distribution/mesh/README.md)** 两台无屏 Full 服务器报告可用内存，控制器先核对服务需求，再把 Edge 样本交给其中一台。Cortex-M3 指示器确认结果。可[本地重建](distribution/local/README.md)或[复核 26 条记录](distribution/mesh/EVIDENCE.md)。本地网关之间使用双向 TLS，串口仍在受信实验环境内。

[English](README.md) · [架构规范 v0.5](spec/zh/PAOS-Architecture-v0.5-zh.md) · [硬件适配](hardware/README.md#zh) · [开发路线](ROADMAP.md) · [验证记录](PROGRESS.md) · [开发指南](docs/CODEX-START.md)

**[PAOS PC Live · x86_64](distribution/pc/README.md)** 是 v0.6 开发阶段的候选镜像，面向 QEMU 中断网的 UEFI 虚拟电脑。[构建或校验镜像](distribution/pc/LIVE.md)后，按[离线验收指南](distribution/pc/UNIFIED.md)复核无串口启动、系统状态页和本地确认。请按受测提交核对[验证记录](PROGRESS.md)。实机测试保持 `blocked / not_run`。

**[三机演示](docs/THREE-GUEST-DEMO.md)** · 在[分支预检](https://github.com/JayM0826/PAOS/actions/runs/50501583899)中，Desktop 面板先退出，Edge 随后采集自身内存，Server 离线分析。新面板显示了原 Desktop 服务保存的结果。主线最终复验见 [#206](https://github.com/JayM0826/PAOS/issues/206)。

**[构建与核验](distribution/forge/README.md)** · 运行 `python -B -m distribution.forge list` 查看[五种可选组合](distribution/forge/PROFILES.md)。可以比较 PC 磁盘、各个 Linux 角色镜像与两版 Cortex-M3 固件。精简固件保留状态指示，移除版本查询。计划列出运行规格的要求，完整合规性仍待验收。

**[三种规格，四台来宾](distribution/constellation/FOUR.md)** · 桌面发起内存检查后关闭面板。无屏节点采样，服务器本地分析，Cortex-M3 指示器只接收任务编号和分级。通过[离线回放](distribution/constellation/REPLAY.md)查看从确认回执到桌面恢复的全过程。[查看验收记录](https://github.com/JayM0826/PAOS/issues/216)。

</details>

## 《湖畔》· PAOS 概念短片

“把湖边的十二段视频，剪成三十秒。原片别上云。”

合上笔记本，家里的工作站继续剪辑。拿起手机，你可以看成片、核对费用，再收回工作站对原片的访问权限。片中展示的是未来体验设想。[查看当前原型已验证的功能](PROGRESS.md)。

[![观看《湖畔》。笔记本将剪辑任务交给家中工作站，手机接收成片。](assets/film/lakeside-preview.gif)](assets/film/lakeside.mp4?raw=true)

**[▶ 观看《湖畔》](assets/film/lakeside.mp4?raw=true)** · 50 秒 · 中文界面 · MP4，9.3 MB

## 项目愿景

[愿景](VISION.md) · [研发记忆与跨会话交接](management/README.md) · [批次里程碑与会话分工](management/BATCHES.md) · [独立审核、云端短测与 Linux 长测](management/QA.md)

PAOS 的愿景是让每个人都能自主掌控自己的计算环境，让它随着设备和技术的更替持续演进。用户更换电脑、智能助手或服务商时，可以保留个人身份、数据、记忆、数字资产和任务记录。新设备和新助手需要分别获得授权。

我们正在构建一个开放式、分布式 AI 原生操作系统。电脑、服务器、边缘设备和微控制器直接启动各自的系统镜像或固件，通过统一协议协作。系统将智能作为基础资源管理。哪些数据可以离开设备、智能体可以执行哪些操作、何时停止，都由用户决定。

通过公开的系统规范、SDK、参考实现和兼容性测试，独立团队可以将 PAOS 移植到新硬件，开发应用、提供服务并构建自己的发行版。同一查询条件下，内置和第三方客户端应按相同的授权规则获取服务信息。

我们计划先让现有兼容硬件成为个人助理机（PAD）。实机移植经验将指导开放参考整机 PAOS ONE 的设计。移动产品线的长期目标是提供可替代 Android 和 iOS 的独立平台。[查看产品路线](spec/zh/PAOS-Architecture-v0.5-zh.md#s25)。

**开发状态 · Pre-alpha**　x86_64 和 ARM64 实验镜像已在 [QEMU](distribution/README.md) 中独立启动并恢复持久化状态。实机移植仍待验收。Linux 宿主用于开发和测试，目标设备无需预装其他操作系统。

## 系统架构

| 层级 | 设计职责 |
|---|---|
| 内核与硬件适配 | 按目标选择 Linux、Zephyr 或 FreeRTOS，集成启动链、板级支持包和驱动。 |
| 统一核心 | 管理身份、授权、撤权和调用记录。资源受限的设备可采用精简实现，遵守相同的适用协议和安全要求。 |
| 系统服务 | 管理任务、存储、设备发现和跨设备通信，协调故障恢复。 |
| 智能资源与应用 | 为智能体和第三方应用提供统一接口，根据任务需求、数据权限和资源限制选择模型与执行设备。 |
| [可替换的交互界面](spec/adr/ADR-032-ui-independence.md) | 核心不依赖图形组件。GUI、CLI、智能体和第三方应用使用受控接口，任务状态由系统服务管理。 |

[Full、Edge、Micro](spec/zh/PAOS-Architecture-v0.5-zh.md#s04) 定义设备必须具备的能力。[构建目标](spec/zh/PAOS-Architecture-v0.5-zh.md#s40)决定内核、驱动和可选组件。首批实机适配目标为现有 x86_64 电脑和市售 ARM64 板卡，移植结果将指导开放参考硬件 [PAOS ONE](hardware/paos-one/README.md) 的设计。

## v0.5 架构中的原生智能服务

按架构设计，服务发布者逐项声明操作所需的智能能力。本机、个人域内其他设备和云端的模型遵循统一策略，先按授权、数据目的地、经验证的能力和预算筛选，再排序。任务复杂程度不能作为上传数据的依据。发现服务或选中方案均不授予执行权。

[智能等级评价](spec/zh/PAOS-Architecture-v0.5-zh.md#s41) · [自动调度](spec/zh/PAOS-Architecture-v0.5-zh.md#s42) · [服务声明](spec/zh/PAOS-Architecture-v0.5-zh.md#s43) · [接口协议](spec/adr/ADR-029-intelligence.md#zh) · [消息示例](spec/proposals/wp-033-exchange.json)

[离线调度原型](tools/placement/README.md#zh)在 [25 个场景](spec/proposals/wp-033-intelligence.json)中比较三项模拟配置。[服务目录](tools/service_directory/README.md)检查操作声明智能需求的五种方式。内置与第三方客户端获得同等权限后，能发现相同的服务。

安装[规范检查依赖](spec/requirements.txt)后，运行 `python -B cts/run.py intelligence`。在一项模拟实验中，编辑器请求修改代码。撤销向云端传输数据的许可后，调度器改选个人计算域内的设备。该设备也离线后，结果为 `NO_MATCH`。

[本地路由实验](docs/V06-ROUTING.md)使用六个固定样例为两种 CPU 配置评分，并可派发一次本地意图分类。得分只适用于该任务。通用模型评级、生产环境的服务发布、经身份认证的跨域派发和持久化预算预留仍待实现。

## 本地原型与设备验证

Rust/SQLite 原型运行在可信本地操作者账户下。设备认证入网和硬件能力派发仍在开发计划中。

Linux 原型固定返回 25.3°C。它是安全、可重复的模拟能力，用来检验 PAOS 的核心职责：核对谁能为哪项任务调用哪种能力，持久记录回执，重试时不重复扣配额，撤权后拒绝访问。另一套 Micro BME280 台架则在 ESP-IDF/FreeRTOS 和 Zephyr 上检查传感器读取及 C 温度换算；目前有仿真器结果，仍在 [issue #26](https://github.com/JayM0826/PAOS/issues/26) 招募实物开发板报告。[C SDK](sdk/README.md) 将 binary64 读数换算为百分之一摄氏度，主机和两套仿真目标共用 [WP-020](https://github.com/JayM0826/PAOS/issues/105) 的测试向量。台架独立于 Linux 智能体运行，跨语言兼容性和实机读数仍待验证。

### v0.6 Alpha · 截至第 20 批已有的 QEMU 实验

在 QEMU 中启动 `x86_64` 或 `aarch64` 版 PAOS 后，在[访客串口控制台](docs/V06-CONSOLE.md)逐条输入以下只读命令。这些命令会拒绝 `system extra` 这类带有多余参数的输入。

```text
system
service
status
task
```

`system` 显示访客系统的架构、UID、CPU 数量、内存和 `/state` 存储空间。`service` 列出本地服务注册信息。服务发现不检查服务健康状况，也不授予调用权限。`status` 包含授权和已撤销授权的数量。`task` 显示 `run:boot` 的状态。

可用 `ask show memory usage`（预期 `system`）或 `ask 查看任务进度`（预期 `task`）试用可选的[本地 CPU 分类器](docs/V06-INFERENCE.md)。这项实验性诊断只预测标签，不生成回答、不授权、不执行命令。回复不含原文，但串口通信可能被记录，请只用公开示例。`ask ` 后的文本按 UTF-8 编码须为 1–96 字节，不能含控制字符或全为空白。

输入 `route show memory usage` 试用[按评分选择本地模型](docs/V06-ROUTING.md)。内置的 `standard` 操作按准确率和内存要求筛选两种 CPU 配置，预期在本地分类一次，返回 `system`。再输入 `limit show memory usage`，将预算从 8192 KiB 降至 1024 KiB。两种配置都超出预算，预期返回 `NO_MATCH`，派发次数为零。两条命令沿用 `ask` 的输入规则，均不读取内存统计数据，也不授予权限。

### v0.6 · 第 31–35 批服务连续性验证

[集成计划](management/UI-31-35.md)分别验证两项实验，两者的状态均只在本次启动内保留。

- **PC Live 启动盘。** 按 `X` 重启界面，清除界面快照和待确认请求。查询服务保留本次开机的额度记录。本地模型每次开机最多启动八次，启动后即使取消也计一次，不产生货币费用。按 `Q` 关机。
- **三个 QEMU 来宾。** [脚本](docs/THREE-GUEST-DEMO.md)发送 `S` 发起任务，再发送 `X` 关闭面板。Edge 读取自身内存总量和可用量。Server 在本地识别预置内存查询意图，再按固定规则分析样本。可用比例低于 20% 为 `LOW`，其余为 `NORMAL`。按 `R` 打开新面板，查看已存结果。演示刻意等到界面退出才放行采样，便于观察后台工作。面板保持打开时，服务也能接收结果。

三个来宾直接加载内核和各自的内存根文件系统，不接网卡。实验主机仅中继固定串口消息。前端替换和崩溃另行测试。本实验不提供经认证的远程服务，也不构成实机验收。

### PC Live · 第 26–30 批离线验收

[集成计划](management/PC-26-30.md)要求对同一份只读虚拟 U 盘镜像分别做三次启动检查。按[操作指南](distribution/pc/UNIFIED.md)对照常规启动、无串口冷启动和系统页独立启动。

- 按 `4` 查看非回环网络接口数、块设备挂载数、交换项数和内存状态卷容量。按 `R` 刷新，按 `L` 切换语言，按 `T` 进入文本模式。后两项应沿用快照。按 `Q` 关机。数据不可用时不得显示为实测零值。
- 查询内存时，等确认页就绪再按 `Y`。提前排队的确认键应取消本次请求，不新增目标读取。
- 按顺序核对 `boot.log` 中的三条启动摘要，将系统页的三张截图分别与 `evidence/system.json` 和 `SHA256SUMS` 中的 SHA-256 比对。单次启动成功不能证明验收通过。

### PC Live · 第 21–25 批候选镜像复核

1. **校验镜像。** 按[使用指南](distribution/pc/LIVE.md)对照受测提交与预期镜像 SHA-256，核对 CI 归档 `pc-live-x86_64`，也可在 Linux 上复现两次构建和 QEMU 实验。失败的作业可能只上传诊断材料。
2. **对照两种内存查询入口。** 在来宾界面按 `1` 查看设备内存。按 `a` 选择“查看内存用量”，再按 `n` 取消，此时不应新增目标读取。再次按 `a`，然后按 `y` 确认。通过权限检查后，按 `1` 对照查询结果。两处应显示来自来宾 `/proc/meminfo` 的同一快照。按 `r` 刷新。无模型时仍须支持手动导航。
3. **复核故障恢复。** 检查[键盘操作与图形回退](distribution/pc/README.md)、[内盘保护与救援](distribution/pc/READINESS.md)和双架构回归。Live 会话重启后清空。[回执实验](distribution/pc/RECEIPTS.md)另行验证主机事务中断和隔离虚拟卷上的重放。

[v0.6–v1.0 路线图](docs/PAOS-LIVE-ROADMAP.md#zh)分别规定仿真、设备适配和发行条件。当前候选镜像尚未验证安装或实机支持。

## G1 本地信任边界

[第五批研发](https://github.com/JayM0826/PAOS/issues/142)在复用回执或推进计划前核对调用来源和已提交的历史，并为存储写入中断和异常快照提供[可复现测试](docs/PILOT-001.md)。Linux 后台仍按连接账户识别调用方。[应用身份提案](spec/adr/ADR-030-application-identity.md)离线验证了混合发送、连接转交和重新准入。

[镜像构建器](distribution/README.md)核对最终 ISO 内的内核和初始文件系统。[PC 候选评审](hardware/ports/README.md)在实机测试前列明启动与恢复证据缺口。[局部检查](cts/README.md)覆盖 12 个验收条目的部分行为，全部 118 项系统验收仍为 `not_run`。前五批变更范围见[集成评审](management/INTEGRATION-REVIEW.md)。

当前预 Alpha 版本运行的是已批准的首个 Linux 后台切片：通过本地 Unix 套接字核验操作系统报告的 UID；Core 每次调用都重新检查当前授权；后台只派发固定模拟能力。启动防护会拒绝权限过宽的数据库或目录，并保留被普通文件占用的套接字路径（[PR #95](https://github.com/JayM0826/PAOS/pull/95)）。本地传输失败会返回结构化错误，并提示使用相同调用 ID 和幂等键安全重试（[PR #97](https://github.com/JayM0826/PAOS/pull/97)）；权限、参数和资源错误会保留对应的 PAOS 规范错误码及可重试属性（[PR #99](https://github.com/JayM0826/PAOS/pull/99)）。相同 UID 下的进程在默认配置中仍共享一个本地主体。可选的 Linux 模拟分账户已通过 [PR #115](https://github.com/JayM0826/PAOS/pull/115) 实现。该配置只用于本地模拟；后台账户和 root 仍在信任边界内，单账户配置仍为默认。这只是 G1 的一个步骤，不是完整操作系统。118 项系统验收和 10 项语言评估仍全部为 `not_run`；进度详见[路线图](ROADMAP.md)和[开发证据](PROGRESS.md)。

## 参与开发

当前开放的贡献方向包括复现实验、审查授权规则和校对双语规范。

- **Rust 与 SQLite** — 从 [Linux/WSL 入门复测任务](https://github.com/JayM0826/PAOS/issues/6) 开始，也可审查依赖锁定，或验证重放、配额与撤权。
- **Linux 分账户隔离** — 欢迎复测[默认关闭的后台/客户端配置](https://github.com/JayM0826/PAOS/pull/115)并审查一次性跨账户检查；单账户仍是默认方式。
- **协议与安全评审** — 从英文架构梳理逐方法契约。当前 WP-002 评审覆盖 capability.invoke（[PR #112](https://github.com/JayM0826/PAOS/pull/112)）、grant.issue（[PR #113](https://github.com/JayM0826/PAOS/pull/113)）和 grant.revoke（[PR #114](https://github.com/JayM0826/PAOS/pull/114)）；欢迎到[评审任务](https://github.com/JayM0826/PAOS/issues/2)分享具体决策和证据。
- **语言评估** — 帮忙审阅 [WP-003 实验方案](https://github.com/JayM0826/PAOS/issues/89)，核对比较是否公平、可复现；基准测试须经批准后才能运行。
- **存储与恢复** — 首个 Linux ext4 容量预留实现已提交到[开放评审的 PR #124](https://github.com/JayM0826/PAOS/pull/124)，建立在[已批准设计](https://github.com/JayM0826/PAOS/pull/83)和[真实 ENOSPC 基线](https://github.com/JayM0826/PAOS/pull/118)之上。v2 持久写入意图已通过 x86_64/ARM64 Rust、ext4 与 QEMU 检查，覆盖断电后的新进程拒写，以及显式恢复后再重试（[Rust/ext4 CI](https://github.com/JayM0826/PAOS/actions/runs/49708647472)、[双架构 QEMU](https://github.com/JayM0826/PAOS/actions/runs/49708647466)）。首份[阶段标记追踪工件](https://github.com/JayM0826/PAOS/actions/runs/49588660060)记录了 63 个阶段且缓冲区无丢失；5 次预留各分配 16 个 4 KiB 块，3 个成功恢复事务窗口共观测到 20 块累计分配，单窗口最多 7 块。这只是一次性夹具观测，不构成实物断电资格、文件系统总峰值或生产预留保证。欢迎一起评审追踪数据、升级路径、预留容量与恢复流程。
- **生命周期日志** — 依赖的 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 增加本地逐运行事件日志。欢迎重点检查迁移安全、历史不完整标记、事件游标与快照连续性。pilot-2 升级到 pilot-3 前，必须停止所有旧版写入程序，并保持数据库离线，直到新版启动迁移完成；新日志机制无法隔离已经打开的 pilot-2 进程。订阅派发与外部副作用仍属后续工作。
- **嵌入式系统** — 欢迎评审 [Micro 数值契约](https://github.com/JayM0826/PAOS/issues/105)，或贡献[第一份实物传感器台架报告](https://github.com/JayM0826/PAOS/issues/26)，再一起为 FreeRTOS 或 Zephyr Micro 设计可复现测试。
- **文档与本地化** — 按需求 ID 对照中英文，指出会改变实际行为的译文或术语歧义。

选一项你感兴趣的任务，在 [GitHub Issues](https://github.com/JayM0826/PAOS/issues) 简单介绍自己和想做的事。已有工作包或 REQ 编号也可以一并附上。[置顶双语招募帖](https://github.com/JayM0826/PAOS/issues/1) · [贡献指南](CONTRIBUTING.md)

## 原则

- 一份规范、Full/Edge/Micro 三规格、多内核与多硬件厂商。
- Profile、Role、Domain、Capability 正交；用户及家庭掌握数据和授权。
- 保持可信核心精简，允许卸载可选组件、更换模型。本机、个人域内其他设备与云端的推理遵循统一策略。
- 明确授权、内核强制隔离；不可信 Agent 无权自行授予权限。开放标准、实现、SDK、测试与社区治理。
- 性价比及可测事务成果优先，不追求游戏和峰值 AI TOPS。

## 目录地图

| 路径 | 用途 |
|---|---|
| `spec/en/`, `spec/zh/` | 完整 v0.5 中英文架构和指南 |
| [服务发现草案](spec/adr/ADR-027-service-discovery.md#zh) | WP-053 提议由系统提供基础能力，向第三方开放目录、地图和搜索应用开发。[只读示例](spec/proposals/wp-053-service-discovery.json)使用虚构数据。 |
| `spec/contract.json`, `spec/schemas/`, `spec/examples/` | 唯一机器契约和虚构样例 |
| `spec/language-matrix.json`, `spec/language-evaluation.json` | 48 个模块、10 项待执行对照实验、ADR-022 |
| `spec/tests/acceptance.json` | 118 项系统 CTS 计划，全部 `not_run` |
| `spec/adr/`, `docs/` | 实施决策、原型边界、追踪、Codex 及发布指南 |
| `crates/paos-types/`, `crates/paos-policy/` | Rust 原型类型、状态转换及确定性限域授权 |
| `crates/paos-core/`, `crates/paos-cli/` | SQLite 模拟能力、任务/执行/调用、审计、重放及撤权 CLI |
| `pilot/` | 共享 SQL、虚构初始化数据、21 条策略向量 |
| `tools/` | 独立 Python oracle、SQL 冒烟、源码布局校验 |
| `adapters/`, `distribution/` | [离线助手实验](adapters/README.md)和[独立启动实验](distribution/README.md) |
| `applications/task-center/` | [离线任务中心](applications/task-center/README.md)，用于查看已保存的运行、回执和审计。默认 CLI 包含 HTML 导出，无图形 Server 构建移除此功能。 |
| `platform/`, `profiles/`, `sdk/`, `components/` | 平台、设备配置、SDK 和组件 |
| [`cts/`](cts/README.md) | Linux 重放、QEMU 启动与恢复及离线智能检查的局部证据 |
| `.github/` | 只读 CI、贡献模板草案 |
| `localization/` | 机器文件的双语阅读说明和 118 条 CTS 对照，不改变机器数据 |

## 快速开始

建议 Linux/WSL2、通过 rustup 使用 `rust-toolchain.toml` 的版本、C 编译器和链接器（bundled SQLite）、Python 3.11+（需 jsonschema）、Git。仅提供源码；macOS 可尝试本地模拟但尚未验证。不要部署到手机或向其他用户暴露 CLI。

静态校验及独立执行检查（不需要 Rust）：

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r spec/requirements.txt
python spec/validate.py
python tools/verify_pilot.py
python tools/verify_layout.py
python tools/verify_bilingual.py
```

具备 Rust 和依赖访问时：

```sh
cargo fmt --all -- --check
cargo test --workspace --locked
cargo build --workspace --locked
cargo clippy --workspace --all-targets --locked -- -D warnings
```

仓库已提交 `Cargo.lock`。提交 Rust 变更前运行 `cargo fmt --all`。已验证的平台和结果见[研发证据](PROGRESS.md)。

### 本地模拟生命周期

编译成功后，在私有空目录内执行。每条命令为独立进程，以检验持久化；无需模型或真实传感器。

```sh
mkdir -p .paos
chmod 700 .paos
umask 077
./target/debug/paos .paos/demo.db init
./target/debug/paos .paos/demo.db discover
./target/debug/paos .paos/demo.db grant grant:demo 300 1
./target/debug/paos .paos/demo.db invoke grant:demo req:one
./target/debug/paos .paos/demo.db invoke grant:demo req:one
./target/debug/paos .paos/demo.db status
./target/debug/paos .paos/demo.db revoke grant:demo
./target/debug/paos .paos/demo.db invoke grant:demo req:one
```

即使尚未签发授权，也能通过 `discover` 查到启用的模拟传感器及其版本。调用前仍须显式签发授权。

原型预期输出如下。首次返回 `simulated: true`、25.3 度、`replayed: false`；重复返回相同回执且 `replayed: true`，成功调用数仍为 1；撤权后重放和新调用返回 `REVOKED`。每次使用新数据库，ID 和已撤销授权不可复用；不要使用其他应用的数据库。

如果模拟调用的标准输出写入失败，CLI 会在标准错误可用时返回 `UNAVAILABLE`。调用可能已提交。原授权仍有效时，使用同一请求 ID 可取回已保存的回执。

如果只想核对已知执行是否提交，可运行 `./target/debug/paos .paos/demo.db run-status run:req:one`。本机操作者可查看执行和调用状态。查询不会返回回执、扣除配额或写入审计记录。

运行 `./target/debug/paos .paos/demo.db run-events run:req:one 20` 可读取本地生命周期日志。运行和调用状态与事件一同提交。旧库单独迁移前，查询返回 `VERSION_MISMATCH`。迁移后，已有运行显示 `history_complete: false`。

演示结束后，可以读出已提交的本地审计记录：

```sh
./target/debug/paos .paos/demo.db audit 0 3
```

在本例的新库中，第一页最后一条记录为 `seq=3`。运行 `./target/debug/paos .paos/demo.db audit 3 3` 可看到重放、撤权和拒绝。继续翻页时使用最后一条记录的序号，每页支持 1–100 条。[复核完整示例](tools/verify_readme_audit_pagination.py)。

[目录映射示例](docs/WP-033-DIRECTORY-BINDING.md)可离线核对服务声明。[移植准备工具](hardware/ports/README.md)核对候选板卡描述和本地镜像摘要，不写入设备。

如需将演示域的完整审计记录导出为 JSON，可运行 `./target/debug/paos .paos/demo.db audit-export > .paos/audit-export.json`。命令可读取活动数据库，或版本标记及 SQLite 完整性检查均通过的 pilot 快照；它从单个只读 SQLite 视图逐条输出，并在导出中标明来源，不修改数据库。此本地导出仅包含原型的事件元数据和结果，不是完整的 v0.5 审计 API，也不提供防篡改摘要链。如果命令以失败状态退出，请丢弃重定向生成的文件，因为它可能只包含部分输出。

### Linux 本地后台

WP-011 实验将模拟温度能力放到独立 Linux 进程里运行。用本机操作者 CLI 管理授权，用后台客户端经专用套接字调用能力。main 分支原型核验连接进程的内核报告 UID；同一 UID 的程序被视为同一本地主体，并未彼此隔离。可选的双账户模拟配置已按 [ADR-024](spec/adr/ADR-024-separate-linux-accounts.md) 实现，见 [PR #115](https://github.com/JayM0826/PAOS/pull/115)；单账户调用仍是默认方式。[Linux 演示](docs/WP-011-LINUX-MOCK.md)

## 使用 AI 开发

在仓库根目录打开 Codex，阅读 `AGENTS.md` 和 `docs/CODEX-START.md`，从 G0/G1 开始，不要一次生成整个 OS。修改授权或持久化前阅读 `docs/PILOT-001.md` 和 `docs/TRACEABILITY.md`。PR 必须区分实测、部分覆盖及开放风险。

## 状态和许可证

v0.5 是设计草案；134 个语义 API 不等于完整 RPC IDL。118 项完整 CTS 全为 `not_run`。Rust 原型、独立 Python/SQL 检查和剩余事项见[研发证据](PROGRESS.md)。

PAOS 原创源码、架构及样例采用 [Apache License 2.0](LICENSE)。详见[发布决策](spec/adr/ADR-020-publication-license.md)及[第三方声明](NOTICE)。

## v0.5 语言战略

Rust/SQL 可信 Core、C Micro、Python 第一 Harness/Skills、TypeScript 第二 Harness/普通 UI；其他语言满足契约即可。见第 31–35 章、ADR-022。架构和运行时分别维护版本。v0.5 草案沿用现有 Rust 原型和 SDK 接口。
