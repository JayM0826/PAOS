---
spec_id: PAOS-ARCH
version: "0.5.0-draft"
language: zh
date: 2026-12-17
status: proposed
schema_version: "0.1"
extension_schema_version: "0.2"
---

# PAOS 架构与系统规范 v0.5

Personal Agent Operating System | 架构设计草案

规范用语：MUST = 必须，MUST NOT = 禁止，SHOULD = 建议，MAY = 可选。`REQ-*` 为可追踪需求。未明确为 MUST 的示例技术选型属于提案。

## 目录

- [01 愿景、范围与非目标](#s01)
- [02 架构与可信边界](#s02)
- [03 统一对象模型与术语](#s03)
- [04 运行规格、设备角色与兼容性](#s04)
- [05 跨内核平台接口与启动](#s05)
- [06 系统服务与接口清单](#s06)
- [07 身份、信任与权限裁决](#s07)
- [08 能力规范、能力包与服务发现](#s08)
- [09 可替换 Harness、模型、Skills 与执行环境](#s09)
- [10 任务、事件、调度与故障恢复](#s10)
- [11 个人资源、记忆和数据主权](#s11)
- [12 设备发现、入网、通信与能力扩展](#s12)
- [13 分布式个人计算域与状态一致性](#s13)
- [14 设备更换、身份恢复与灾难恢复](#s14)
- [15 家庭组、团队域与跨域协作](#s15)
- [16 交互、体验与可信用户控制](#s16)
- [17 服务商店、交易与商业生态](#s17)
- [18 安全威胁模型、审计与更新](#s18)
- [19 协议版本、消息与错误契约](#s19)
- [20 端到端典型场景与故障路径](#s20)
- [21 参考实现、代码布局与开发顺序](#s21)
- [22 路线图、验收标准与指标](#s22)
- [23 架构决策记录与开放问题](#s23)
- [24 参考架构、AI 协作规范与交付索引](#s24)

- [25 产品战略、硬件分档与存储设计](#s25)
- [26 最小核心、组件标准、安装与卸载](#s26)
- [27 本地代码执行、资源预算与分布式计算](#s27)
- [28 AI 原生通信、基础软件与过渡生态](#s28)
- [29 开放社区、开放标准、兼容认证和商业生态](#s29)
- [30 v0.2 整体交付策略、风险与研发优先级](#s30)
- [31 语言与运行时战略：AI 时代的选型原则](#s31)
- [32 逐模块语言选型与部署边界](#s32)
- [33 跨语言契约、SDK 与执行隔离](#s33)
- [34 AI 辅助工程、工具链与开放社区质量门槛](#s34)
- [35 语言评估、硬件基准与研发落地](#s35)
- [36 软硬件协同设计](#s36)
- [37 开放硬件、扩展与所有者控制](#s37)
- [38 可信交互、功耗与系统镜像](#s38)
- [39 可复现构建与硬件验收](#s39)
- [40 设备构建与共享运行规格](#s40)
- [41 智能等级评价与证据](#s41)
- [42 智能资源自动调度](#s42)
- [43 服务发布时的智能需求声明](#s43)
- [44 调度证据与隐私](#s44)

> **产品范围。** PAOS 面向多种硬件，首款产品是个人助理机。第 25–30 章定义产品阶段、可选组件生命周期和开放生态。

> **v0.3 语言战略增补：Rust/SQL 可信参考 Core、Python 优先智能与事务自动化、TypeScript 普通 UI/第二 Harness、C Micro；C++/Go 等按需引入。所有语言选择是参考实现决策，开放协议不限定语言。§31–35 与 ADR-022 规定 48 个模块的选型、跨语言契约、AI 质量门槛及实测方法。旧版约束及 Gate 编号保留，文中 v0.2 的历史基线不表示权限放宽；v0.3 不改变旧运行时 Schema 或 wire/API。**

> **v0.4 · 先让手边的设备用上 PAOS。** 优先适配现有电脑和开发板，根据实测瓶颈设计我们自己的开放式软硬件一体化终端 PAOS ONE。[硬件路线](#s36)。

> **v0.5 · 原生智能。** 评价模型配置，在授权范围内调度，按操作发布智能需求。[协议](../adr/ADR-029-intelligence.md#zh)

<a id="s01"></a>
## 01. 愿景、范围与非目标

### 项目愿景

PAOS（Personal Agent Operating System）希望每个人都能长期掌握自己的计算环境，让它跨越设备和产品的生命周期。更换硬件、模型、智能体运行框架、服务商或应用商店后，用户仍能延续个人身份，保留记忆、数字资产、任务历史和历次授权记录。新设备和新组件使用各自的身份并重新获得授权，恢复数据时必须尊重已经生效的撤权决定。

### 系统范围

PAOS 是开放式、分布式 AI 原生操作系统。每台受支持的设备直接启动 PAOS 镜像或固件。不同节点可以采用不同内核和组件组合，依靠统一的身份、任务与能力协议在授权域内协作。任务可以由一台设备发起、交给另一台设备计算，再由第三台设备呈现结果。用户决定共享哪些数据、委托哪些操作，并可要求停止。

智能是系统管理的基础资源。服务按操作声明需求，PAOS 比较经过验证的模型配置，在用户授权和预算范围内调度。开放协议、SDK、参考实现、数据导出格式和兼容性测试支持独立团队开发硬件移植、应用、服务目录和发行版。第 40–44 章规定构建、调度、发布与证据要求。

**[REQ-001]** 系统 MUST 将用户身份与设备、模型、Harness、商店身份分离；替换任何可替换组件不得自动转移、扩大权限或抹去用户状态。

**[REQ-002]** 系统 MUST 复用成熟内核的进程、内存、调度、网络、驱动与安全机制；上层 API 与业务语义自主定义。只有经过测量证明现有内核不能满足要求时，才提议内核扩展。

### 设计原则

| 原则 | 工程含义 |
|---|---|
| Intent-first | 将用户目标转成可审计任务及结构化授权，而非把自然语言当作权限 |
| Capability-first | 服务、硬件、软件统一描述可调用能力；视觉体验仍可拥有专用 UI |
| Local-first | 默认本地保存状态及确定性执行；网络与云端是显式依赖，不是整个系统的生命线 |
| Protocol-first | 规范先于实现；稳定语义、版本和测试形成生态契约 |
| Replaceable Intelligence | 模型、Harness、Skill 可独立替换，不掌握最终权限 |
| Distributed-native | 设备是节点，用户状态与硬件生命周期解耦 |
| User Sovereignty | 用户掌握数据出口、恢复、删除、分享、凭据使用和交易确认 |
| Open Ecosystem | 允许多个商店、厂商及直接接入；商店不是系统授权者 |
| Safety by construction | 安全检查在可信系统及设备执行端；不能用提示词替代隔离 |
| Transaction-first | 事务生命周期、可靠执行和用户价值优先于娱乐跑分 |
| Minimal Core, Extensible Everything | 核心能力必须；具体实现可替换；动态可选组件可安装、停用、卸载 |
| Open-by-design | 公开规范、参考代码、SDK、CTS 和数据格式，支持社区及多商店 |
| Policy-based inference | 本机、个人域内其他设备与云端模型适用统一策略。授权、状态管理和确定性执行不依赖模型在线。 |
| [图形界面独立](#ui-independence) | Core 可在无图形环境下运行。用户关闭、更换或重启桌面时，已获授权的服务和任务继续运行。 |

非目标：v0.2 不开发新 CPU/内核，不宣称支持全部 Android/iOS 软件，不追求全部设备运行同一二进制，不实现跨设备透明共享物理内存，不让 LLM 进入硬实时控制循环，不提供通用自动付款、门锁或车辆控制，不承诺完全去中心化共识或任意断网下即时撤销。本文是研发草案，不是生产安全认证、法律合规认证或既有产品说明。


<a id="ai-principals"></a>
### AI 原生架构的六项原则

以下原则说明第 2、6–10、16、27、41–44 章如何共同约束智能体。这里的 AI 主体指代表用户承担任务的智能体。模型提供推理结果，Core 裁决权限，执行端复核。

1. **AI 是 PAOS 的一等系统主体，拥有独立身份、权限、任务和资源配额。** 单独记录委托人、智能体、设备、Harness 与执行服务。模型输出不能签发授权。
2. **所有系统资源原则上均可向 AI 开放，在用户有权委托的范围内按授权访问。** 每项资源通过受控能力开放。默认拒绝，委托不能突破所有者、计算域、设备安全或资源上限。
3. **所有系统服务必须提供机器可读的能力声明，支持 AI 自动发现和动态调用。** 发现仅返回获准可见的操作及约束。调用前另行校验参数、版本、授权和预算。
4. **AI 与人类共享统一的系统能力体系，避免为 AI 重复建设专用功能。** 各入口复用同一服务、任务、执行与回执语义。不同主体分别鉴权，可信审批独立于普通交互入口。
5. **支持一次性、长期及跨设备的自主委托，已授权范围内无需重复确认。** 每次执行仍复核授权。仅当现有授权完整覆盖实际动作且满足强制确认规则时才能直接执行。范围变化、过期或撤销即停止使用原授权。
6. **用户始终拥有最终控制权，授权可撤销，执行可审计，敏感数据外发独立控制。** 读取许可不包含向模型发送数据的许可。用户可核对任务、撤销后续授权并追查未决结果。

[ADR-061](../adr/ADR-061-agent-authority.md) 将首轮可信本地预览限定为一个智能体，对 `file.inspect`、`memory.read` 和 `file.protect` 实行逐任务一次性批准。仅操作员可以解除写保护。

[ADR-062](../adr/ADR-062-local-domain.md) 定义 `domain.1` 实验。两个本地智能体跨启动保留不同身份，在同一 Rust Core 内映射为独立会话设备。所有者控制身份轮换及限次限时授权。排队后执行时重新核验权限。离线导入保留历史，不转移授权。硬件身份与跨设备委托仍需独立举证。

[ADR-063](../adr/ADR-063-app-sdk.md) 定义 Full 预览应用包。每次运行由所有者选定已审核的包，通过 Core 批准一次本地读取。可选的受限 WebAssembly 表达式仅接收整数读数。移除后禁止新启动，保留历史。包摘要用于核对已审核字节，不能认证发布者。

### AI 六个核心角色与 A0–A5 自主能力等级

<a id="ai-roles"></a>

角色描述系统职责，不产生权限。用户委托目标，Core 强制执行边界，执行端逐项复核。推理不可用时，内核仍维持调度、内存保护及安全运行。

1. **用户的数字代理人。** 以可撤销的独立身份行动，展示委托人、目的、范围和回执。授权结束即停止使用。
2. **统一交互入口。** 将语音、桌面、CLI 或应用提出的目标转换为同一套可检查任务。审批独立于输入渠道。
3. **系统资源的智能管理者。** 依策略观测和调整已开放的进程、算力、存储、网络、电源及外设。验证效果，保留用户接管能力。
4. **智能计算资源的调度中心。** 按服务需求、配置评级、数据去向、预算及延迟选择方案。通常选择已获授权的线上模型，本地推理须硬件达标并显式选择，断网不改变资格。
5. **跨设备智能协调者。** 在可信域内发现、授权并协调 Full、Edge 和 Micro 的能力。各执行设备保留本地安全控制，中断后核对结果。
6. **第三方应用的公共智能基础设施。** 向第三方提供独立于供应商的需求声明、审批、计量和回执接口。应用不继承系统授权或供应商密钥。

按具名场景、同一构建和运行规格评价。每级须提供本级及同一路径上所有较低等级的证据，显式列出缺项。不同构建上的独立演示不能拼成集成等级。

| 等级 | 可观察的验收条件 |
|---|---|
| A0 · 对话助手 | 回答请求且不触发系统操作。 |
| A1 · 系统助手 | 理解支持的意图，展示拟执行的操作，拒绝不支持的请求。 |
| A2 · 授权执行者 | 绑定智能体、资源和有界授权，验证执行成功、撤权后拒绝及带回执恢复。 |
| A3 · 自主任务执行者 | 从目标推导多步计划，依赖变化后安全重规划，核验目标并在恢复时避免重复效果。 |
| A4 · 系统智能管理者 | 在声明的时长内监测变化，按策略调整资源，量化收益，接受中止并验证安全恢复。 |
| A5 · 分布式智能操作系统 | 跨独立启动的多种规格持续完成长期目标，各设备分别落实委托，网络分区后恢复并核对结果，避免重复效果。 |

[ADR-064](../adr/ADR-064-resident-goals.md) 限定首轮 Full 规划实验。固定词汇和有序步骤本身不足以证明 A3。自主能力等级描述系统行为，与第 41–44 章的模型评级及证据质量分列。

### 产品战略与开放性

首款产品让用户把已有的兼容设备用作个人助理机，与现有手机并存。以实际完成的任务、总体成本、可靠性和体验衡量价值。跨硬件实测结果指导开放参考整机 PAOS ONE 的设计。移动产品线的长期目标是提供可替代 Android 和 iOS 的独立平台，其他移植按各自的运行规格和硬件条件验收。详见第 25、29–30、36–40 章。

<a id="s02"></a>
## 02. 架构与可信边界

```text
 Personal / Family / Team domains
 GUI / CLI / AI agents / third-party apps      Trusted controls
 Harnesses / Models / Skills / Workflows              |
         |                                           |
 PAOS SDK / Runtime API                      Consent and stop
         |  Requests only                            |
 +-------v-------------------------------------------v--------+
 | PAOS Core: Identity, Domain, Authority, Capability, Task,   |
 | Scheduler, Event, Resource, Memory, Runtime, Device,        |
 | Network Broker, Transaction, Audit                         |
 | Distributed services: discovery, sync, lease, recovery     |
 +-------+--------------------------+-------------------------+
         |                          | verified remote channel
 Platform Interface                 +---- Edge / Micro / Full
 KAL / HAL / RAL / TAL / SAL                     remote service adapter
         |
 Linux / Zephyr / FreeRTOS / other supported kernels
         |
 Hardware
```

逻辑上分为基础设施、Core、智能/交互、Marketplace、外部服务生态；Marketplace 与 Harness 均通过 Core 接入，不在每次调用的强制路径上。分布式框架与 Core 横向协作，非必须独立进程。Full/Edge/Micro 是部署规格，不是软件层。所有节点支持相应规范子集，不必共享源码。

**[REQ-003]** Core 是权限裁决和持久状态的可信边界。所有不可信运行时、插件、远程服务、模型输出与工具结果 MUST 经受控接口执行；不得获得宿主 root、任意网络、未授权文件或原始凭据。无法提供隔离的节点不得加载不可信第三方程序。

可信计算基（TCB）：硬件根/启动链（如果存在）、内核与安全配置、平台适配器、最小 Core 授权/凭据/运行时控制服务、可信同意 UI、对应远端验证器。信任是按域与能力限定，不是「某厂商签名=全可信」。存储服务或中继不因保存密文而获得明文权限。设备被 root 或供应链被攻破是残余风险，不能靠逻辑协议消除。

<a id="ui-independence"></a>
### 图形界面独立

以下六条原则适用于每种运行规格声明的能力范围。普通界面是客户端，Core 掌握授权与任务记录。图中箭头表示对 Core 的调用，Core 可在普通客户端和智能体启动前运行。

| 原则 | 必需行为 | 验收反例 |
| --- | --- | --- |
| 1. 系统核心零 GUI 依赖 | 所有核心功能 MUST 能在没有显示设备、图形会话或 GUI 库的环境下构建、启动和运行。 | 调度器引入渲染库或等待桌面登录。 |
| 2. 系统服务独立运行 | 系统服务 MUST 独立于界面运行。关闭界面后，系统服务和已获授权的后台任务 MUST 继续运行。 | 关闭最后一个窗口导致服务停止、任务取消或节点关机。 |
| 3. 统一系统接口 | GUI、CLI、AI Agent 和第三方应用 MUST 通过统一受控的能力接口调用系统功能，遵循相同的授权规则（第 6、7、33 章）。 | 内置桌面直接写入任务记录，或把模型回复视作用户同意。 |
| 4. 图形界面可替换 | 不同桌面环境和针对不同设备设计的界面 MUST 能接入同一组服务，无需修改 Core，也不得继承原客户端授权。 | 替换界面后必须依赖原桌面的私有状态才能找回任务。 |
| 5. 图形界面可裁剪 | 构建服务器、摄像头等镜像时，MUST 能完全移除图形界面、图形专用依赖和对应启动项（第 40 章）。 | 声称无图形的镜像仍依赖后台运行的图形合成器。 |
| 6. 界面故障隔离 | 图形界面崩溃后 MUST 能单独重启，系统和已获授权的后台任务继续运行。 | 恢复界面时重启整个来宾，或重新提交已经完成的调用。 |

可信确认和急停通道独立于普通 GUI。按设备条件提供可信替代入口。无法取得必要确认时，应等待或拒绝操作。可信显示失效时，撤销该显示上待确认的请求（第 38 章）。关闭客户端不能延长授权、绕过撤权或阻止安全停机。

### 自主与复用边界

自主掌握规范、对象及状态机、授权语义、SDK、用户数据模型、兼容测试、系统服务参考实现；复用内核、加密库、文件系统、驱动、编译器、数据库和合规支付渠道。具体实现可重写，但规范变更要兼容升级、迁移和回归测试。Core 不绑定 LLM；任一新模型均通过 Model Interface 接入。


Core 新增受信 Component Manager（部署生命周期）、Compute Manager（计算调度和预算）、Storage Manager（配额和持久性）接口；具体解释器、通信客户端、商店、索引器、普通体验 UI、模型及 Harness 均为可替换组件，不进入最小 TCB；可信审批/急停 UI 的安全路径仍属于 TCB。SAL 为安全接口族，实际强制由内核/运行时/硬件完成。安全核心与其服务实现可审查、可受控升级，不允许动态组件越过边界。

<a id="s03"></a>
## 03. 统一对象模型与术语

对象是协议的一等实体，而非特定数据库表。字段名称使用英文，ID 稳定、不可重用、与设备名称/公钥解耦；所有域内对象带 `domain_id`，时间使用 RFC 3339 UTC（周期计划另带 IANA 时区）。跨域引用使用 `(domain_id, object_id)`；不能仅凭知道 ID 获得访问权。货币金额用最小货币单位整数和 ISO 4217 货币代码；不允许以浮点数存账。

| 对象（kind） | 语义、所有者与关键关联 |
|---|---|
| principal | 行动主体；user / agent / device / service；每个主体独立认证，Agent 可代表用户但不能等同用户 |
| domain | 信任、协作与数据作用域；personal / family / team / temporary；独立治理和密钥 |
| membership | principal 与 domain 的成员关系、角色、状态；成员身份不等于资源授权 |
| device | 节点身份、Profile、Role、能力及验证特性；可服务多个域 |
| capability | 提供者、能力名、版本、输入输出契约、执行与副作用、资源/安全需求 |
| grant | 签发者、被授予者、目标设备/服务、能力与资源范围、约束、有效期、委托链、epoch |
| resource | 域内资源元数据、内容引用、所有权、敏感度、版本、保留策略 |
| memory | 记忆资源的结构化记录：事实/偏好/摘要、来源、置信度、有效期；派生数据不是真实事实 |
| task | 用户目标与计划定义、调度规则、预算、所有者；可产生多次 run |
| run | 一次任务执行实例；绑定 Harness、状态、节点、租约、检查点 |
| invocation | 一次具体能力调用；绑定 run、参数摘要、授权、幂等键、状态 |
| event | 具有来源、事件类型、时间、序号与关联 ID 的事件；不是授权 |
| checkpoint | 任务可移植状态引用、版本、摘要、恢复兼容性 |
| transaction | 报价、授权、提交、提供方回执、费用与对账状态 |
| package | 能力包元数据、签名/摘要、依赖与部署要求 |
| envelope | 通信消息外壳；请求/响应/事件；不是用户身份证明 |

**[REQ-004]** 所有读取、写入、发现及订阅 MUST 检查域和调用主体；跨域动作需要目标域明确许可，并保留原始资源归属。身份认证和授权必须独立判断。

对象关系：`domain -> membership -> principal`；`device -> principal`；`capability -> provider`；`task -> run -> invocation -> event`；`grant -> issuer + subject + audience + capability + resource`；`checkpoint -> run + resource`；`transaction -> invocation`。拥有资源、使用资源、复制资源、对资源委托是独立权限。

机器可读记录定义见 `schemas/paos-core.schema.json`，示例见 `examples/domain-fixture.json`。Schema 仅定义结构；签名、实时授权、跨记录引用、状态转移等仍由可信实现验证。文档与 Schema 不一致视为缺陷，不能由 Agent 自行选边。


新增的 `component_manifest`、`deployment`、`removal_plan`、`compute_job`、`communication_policy` 为 0.2 补充记录，详见 §26–28 和 `schemas/paos-components.schema.json`。既有 16 类 core record 形状仍为 schema 0.1；架构/运行规格版本与记录版本独立。

<a id="s04"></a>
## 04. 运行规格、设备角色与兼容性

**[REQ-005]** Profile 定义设备必需服务，Role 定义被安排的职责，Domain 定义信任范围，Capability 定义实际能力；四者必须正交。Full 不是天然权威，Micro 也不等于不安全；验证过的特性和本地安全条件决定能否执行任务。

| 功能 | Full | Edge | Micro |
|---|---|---|---|
| 设备身份、受保护凭据、配对 | 必须 | 必须 | 必须（可受信网关代理传输，身份仍独立） |
| 授权验证、撤销处理、防重放 | 必须 | 必须 | 必须（有限作用域） |
| 能力声明、执行、返回与错误 | 必须 | 必须 | 必须 |
| 事件发布及订阅 | 必须 | 必须 | 按能力声明 |
| 完整 Domain、Membership、权限管理 | 必须 | 受限验证与委托 | 不要求 |
| 完整任务定义、调度、记录 | 必须 | 本地任务/恢复必须 | 单次调用；可选简单定时 |
| 个人资源与记忆管理 | 必须 | 授权访问/局部存储 | 不要求 |
| 本地可替换 Harness、Model 接口 | 必须有接口 | 可选 | 不要求 |
| 运行时隔离 | 必须（按安全等级） | 按执行类型必须 | 固件安全边界；不强制通用沙箱 |
| 交易协议 | 必须有授权接口 | 可选 | 不要求 |
| 用户交互 | 支持远程或本机可信确认 | 可选 | 可选 |
| 安全更新、版本与故障状态 | 必须 | 必须 | 必须有受控更新途径；OTA 可选 |

Full 参考实现：Linux ARM64/x86_64，完整 Core、SDK、分布式服务、可替换 Harness、确定性工作流、可信审批界面。Edge：Linux/Zephyr 等，接收完整委托任务、局部工作流、持久化最小状态、可选轻量模型、局部设备协调、断网执行。Micro：ESP-IDF/FreeRTOS、Zephyr 或裸机，预置固件、命令分发、事件与安全联锁，不要求加载任意程序。

Role：authority（指定域唯一在线权威，未来可用共识组）、execution（计算）、storage（数据副本）、interaction（交互）、capability（硬件/服务能力）。设备角色按域绑定，一个节点可多角色；授予角色与授予具体动作权限分离。例：手机 Full/authority+interaction；PC Full/execution+storage；机器人 Edge/execution+capability；温度传感器 Micro/capability。

**[REQ-006]** Capability Package 与设备必须双向声明 `requires/provides`；安装器和调度器 MUST 通过版本、特性、安全等级、资源上限与签名状态匹配后才执行；不支持的功能返回 `UNSUPPORTED`，不得静默降级安全。

建议安全等级（设计草案）：S0 仅受信固件；S1 受限命令或固定工作流；S2 经验证的受限字节码沙箱；S3 强制隔离的第三方运行时。等级不是内核名称或硬件认证，须有证据；允许设备只支持部分特性。启动时间、内存预算、功耗的数字要经实测，而非从 Profile 推断。


### 必须/可选特性扩展

Full 新增 `component.manage`, `component.remove`, `compute.interface`, `storage.quota`, `emergency.stop`, `data.egress_control` 为必需功能/接口；具体 Python/JS/WASM、浏览器、默认 Harness、模型、图形 UI 和原生通信实现是可替换组件。Edge 动态安装时必须同时支持停用/卸载与隔离；Micro 固件更新与功能禁用不等于动态卸载。产品档位和 Profile 无关，详见 §25–26。

<a id="s05"></a>
## 05. 跨内核平台接口与启动

跨内核四层：L1 协议互通（必需）；L2 同一规格行为/API 兼容（重点）；L3 可移植源码（目标，依赖语言和平台特性）；L4 运行包兼容（仅匹配 WASM/ABI/宿主接口时）。不以 Linux POSIX 全集为 Micro 的硬要求。

| 抽象层 | 统一接口 | Linux 参考后端 | RTOS/裸机参考后端 |
|---|---|---|---|
| KAL | clock, timer, task/thread, queue, lock, storage, entropy, power | clock_gettime/timerfd、pthreads、文件系统、getrandom | RTOS tick/定时器、队列、Flash/NVS、芯片熵源 |
| HAL | device.enumerate, sensor.read, actuator.set, display/audio, wake | 内核驱动、ALSA、V4L2、设备文件等 | ESP-IDF/Zephyr driver API、GPIO、I2C、SPI、UART |
| RAL | runtime.launch, limit, stop, checkpoint, host imports | 低权限进程、namespace/cgroup/seccomp、WASM | 预置固件、受限工作流、可选 WAMR/MPU |
| TAL | connect, authenticate, send, receive, stream, close | Unix socket、TLS 网络 | Wi-Fi TLS、BLE/网关、CAN/UART 适配 |
| SAL | security.probe/isolate/seal/sign/verify/attest/restrict/revoke/destroy | MMU、内核访问控制、TPM/TEE（若验证）、密钥代理 | MPU/特权模式/安全元件（按平台实证）、可信固件；不支持则拒绝 |

**[REQ-007]** Platform Interface MUST 明确时钟与错误语义：单调时钟用于运行期限，UTC 用于跨节点时间，休眠计时能力单独声明；不保证任意平台的硬实时回调或断电持久化。返回 `UNSUPPORTED` / `UNAVAILABLE` / `RESOURCE_EXHAUSTED` 区分原因。不能用空实现伪装安全能力。

接口样例（伪 IDL）：`clock.monotonic_ms() -> u64`、`clock.utc_now() -> timestamp+uncertainty`、`timer.arm(deadline_mono, wake_policy) -> timer_id`、`storage.commit(batch) -> durable_receipt`、`runtime.launch(artifact, isolation, limits) -> handle`、`transport.open(peer, domain, auth) -> session`。每个后端定义最大消息、阻塞/非阻塞、调用上下文、取消、时钟精度、错误及资源释放；Micro ISR 只排队，由任务上下文处理，禁止网络调用阻塞硬件实时回路。

**[REQ-008]** PAOS MUST 将非实时 Agent 决策与硬实时设备控制隔离；本地安全联锁、紧急停止、看门狗与速率/范围限制可拒绝已获授权的命令。远程超时、重启或断连时进入设备预定义安全状态，而非一律断电或保持最后输出。

### 独立发行版与设备启动

原型先 Linux 主机用户态 daemon；随后在 QEMU 构建独立镜像：固件/bootloader -> Linux kernel -> initramfs/rootfs -> PID 1/init -> Core -> 权威/状态恢复 -> Broker -> 交互与 Harness。采用 Buildroot 或 Yocto 候选工具链，BusyBox/systemd 选择待 ADR 确定；x86_64 实体电脑和 ARM64 实物板卡都是适配目标，ARM64 同时保留为移动端候选。独立发行版不依赖 Android Framework/iOS。量产仍需 BSP、modem、GPU/NPU、ISP、音频、显示、功耗、secure boot 与 A/B OTA，不能仅靠 KAL 获得这些驱动。Micro 由 boot ROM/bootloader 启动链接好的固件与 RTOS，PAOS Micro SDK 在固件中运行。

跨内核验收不是只连通两块不同板子；同一 Micro Profile 需在 FreeRTOS 与 Zephyr（兼容板或模拟器）通过共同 CTS，区分网络互通和后端语义兼容。


<a id="s06"></a>
## 06. 系统服务与接口清单

下列是逻辑服务；原型可合并为模块化单体 Core，隔离执行器和凭据代理。数据只能经拥有者服务更新，服务间请求携带主体、域、任务/调用 ID 与经过验证的授权上下文。实现中每个方法的完整输入输出 IDL、授权矩阵和并发语义需在接口 ADR 中冻结。

| 服务 | 权威数据 | 主要 API（语义接口） |
|---|---|---|
| Identity | principal、设备公钥与状态 | identity.resolve, identity.enroll, identity.rotate, identity.revoke |
| Domain / Membership | 域、成员、治理策略 | domain.create, domain.invite, domain.accept, domain.leave, domain.policy.update |
| Authority | grants、审批、policy epoch | grant.request, grant.issue, grant.validate, grant.delegate, grant.revoke |
| Capability | 已验证 manifest、版本、实例 | capability.register, capability.discover, capability.invoke, capability.status, capability.cancel |
| Task | task/run/invocation/checkpoint 元数据 | task.create, task.start, task.pause, task.resume, task.cancel, task.status |
| Scheduler | trigger、下次到期、执行租约 | schedule.put, schedule.remove, schedule.next, lease.acquire, lease.renew, lease.release |
| Event | 有界事件日志、订阅游标 | event.publish, event.subscribe, event.ack, event.replay |
| Resource | 所有权、引用、版本、保留策略 | resource.read, resource.write, resource.share, resource.export, resource.delete |
| Memory | 记忆记录、来源与索引 | memory.query, memory.propose, memory.commit, memory.correct, memory.forget |
| Runtime | Harness/Skill 注册、沙箱状态 | runtime.install, runtime.start, runtime.stop, runtime.switch, model.infer |
| Device / Distributed Resource | 节点、特性、健康与资源容量 | device.discover, device.pair, device.status, device.unpair, placement.select |
| Network/Credential Broker | 网络政策、凭据引用、使用审计 | network.request, credential.use, credential.revoke |
| Transaction | 报价、授权、回执、对账 | transaction.quote, transaction.approve, transaction.submit, transaction.status, transaction.refund |
| Audit | 有界不可随意改写日志、审计查询 | audit.append, audit.query, audit.export |
| Distribution / Update | 安装包、签名、版本与迁移 | package.verify, package.install, package.update, package.remove |
| Sync / Recovery | 副本、同步游标、备份清单 | sync.exchange, backup.create, backup.restore, authority.transfer |

**[REQ-009]** API 调用 MUST 通过认证会话、域和授权验证；注册与发现不赋予调用权。错误统一为结构化 `code, message, retryable, correlation_id`，不泄露他人资源是否存在。所有副作用通过 Invocation/Transaction journal 记录；调用者不能直接写任务成功状态。

物理部署：Full 上最小可信 `paos-core` 维护 DB 与授权；`paos-runner` 以低权限隔离执行；`paos-net` 代理出站及凭据使用；`paos-sync` 与远端节点连接但按域隔离；`paos-consent` 提供可信确认；其余功能可按性能拆进程。Micro 使用静态 C dispatch table 和环形事件缓冲；Edge 以本地运行服务执行委托计划。服务健康探针只暴露最小诊断，故障恢复从 journal 重建状态。

API catalog 与对象 Schema 附于本包；它是语义目录，不是已经可调用的服务器或完整 OpenAPI 定义。


### 新增服务族（语义 API）

| 服务 | 权威状态/职责 | 接口族 |
|---|---|---|
| Component Manager | deployment、依赖、启停/卸载 journal | `component.*`（§26） |
| Compute Manager | job、运行预算、放置 | `compute.*`（§27） |
| Storage Manager | 配额、恢复预留、分层和回收 | `storage.*`（§25） |
| Communication | 账号适配、消息/草稿/送达（可选） | `contact.*`, `message.*`, `call.*`, `calendar.*`（§28） |
| Security / SAL | 受保护密钥、平台证据、隔离与急停 | `security.*`（§18） |

`package.remove` 不得绕过 `component.plan_remove` / `component.remove`；`runtime.install` 必须走 Component Manager。核心 API 语义目录见 `contract.json`。

<a id="s07"></a>
## 07. 身份、信任与权限裁决

用户 ID 是稳定逻辑标识，不是账号供应商、设备序列号或某个永久公钥。用户有恢复根凭据；每个设备/Agent/服务有独立密钥及身份记录。设备密钥优先存硬件安全区（若有），不可直接跨设备复制。初版每个域有一个在线权威节点，使用单调 `policy_epoch` 标识当前策略，权威变更还更新 `authority_term`。角色只是管理权限集合；实际调用使用细粒度 Grant。

**[REQ-010]** 默认拒绝。授权裁决由 Core 和目标执行端共同执行。自然语言、模型输出、能力描述、事件内容、商店签名都不能赋予权限。用户同意须经可信 UI 或预先设定的明确规则，绑定实际动作、参数、资源、域、服务商、费用与期限。审批后实质参数改变必须重新确认。

Grant 关键字段：`issuer_id, subject_id, audience_id, domain_id, capability_ids, resource_ids, constraints, not_before, expires_at, policy_epoch, parent_grant_id, delegation_depth`。`audience_id` 为目标设备/服务 principal；`capability_ids` 为具体实例 ID，不使用无限制通配符；资源列表为空表示无资源读取权限；限制包含最大调用数、出口目标、预算（最小货币单位+币种）、地理/设备范围、是否允许离线/委托等。授权凭据可引用签发记录，但 ID 本身不具备授权性。初版在线查询权威状态，离线凭据要经过签名与防重放验证才能启用。

**[REQ-011]** 子授权 MUST 是父授权的可验证子集：主体/受众适用、能力与资源缩小、约束取交集、期限不延长、深度减一，预算由权威原子预留而非复制；目标端验证链与撤销状态。无可信时钟、无有效父链或无法判断风险时拒绝。跨域委托需双方域政策及资源所有者授权；不自动信任另一域的管理员。

授权流程：认证会话 -> 确认调用者/域/成员状态 -> 查询 capability 与版本 -> 验证 Grant 的 issuer、subject、audience、范围、时效、epoch 与委托链 -> 校验参数/资源流向/安全等级 -> 风险审批和配额预留 -> 创建调用 journal -> 本地或远端再次校验 -> 执行 -> 回执/审计。检查与实际执行之间用短期授权、原子资源预留、版本锁或目标端重检缓解 TOCTOU。

| 风险 | 示例 | 默认策略 |
|---|---|---|
| R0 低风险 | 非敏感温度查询、确定性计算 | 有限常驻授权，可短期离线 |
| R1 一般副作用 | 写入个人草稿、普通台灯状态 | 限定范围、可撤销、明确速率；视情离线 |
| R2 敏感 | 摄像头/私人数据访问、对外发送、共享数据变更 | 明确授权、数据最小化，在线确认或经严格评估的短期委托 |
| R3 高风险 | 支付、不可逆删除、门锁/安全关键设备 | 在线权威与可信确认，设备本地联锁，v0.2 仅模拟交易和拒绝测试 |

风险由政策结合实际数据与副作用决定，不由 Provider 自己声明的风险级别决定。**[REQ-012]** 高风险操作和新的高权限授予 MUST fail closed；断网撤销不可即时传播，因此低风险离线 Grant 必须短时、有限次数/范围，权威恢复后对账；离线期间不承诺全局立即撤销。若设备无可信计时能力，重启后离线 Grant 不复用。成员退出、设备丢失或密钥泄露时撤销成员/设备凭据、更新 epoch、轮换受影响密钥、终止后续会话；已泄露的明文无法远程收回。


<a id="s08"></a>
## 08. 能力规范、能力包与服务发现

Capability 不是简单的函数名称，而是一个有提供者、语义版本、参数契约、效果和责任边界的可执行承诺。能力类型名采用反向域/命名空间（例如 `org.paos.device.temperature.read`），`id` 标识特定提供者实例。对同一类型可存在多个版本和多家厂商。Discovery 返回有权看到的候选项，调度器根据匹配、安全、费用、在线性、偏好及明确来源选择；不默认采纳商店排序。

**[REQ-013]** 每项能力 MUST 声明输入/输出 JSON Schema、执行模式（sync/async/stream）、副作用、数据分类、最低安全等级、资源/特性要求、所需授权、超时、幂等性、取消/恢复支持、事件以及提供者/版本。声明仅作为候选信息，安装与调用端验证真实效果。输入输出均校验，限制长度、资源数、流量与递归。对未知必需字段或版本不兼容拒绝。

能力包建议 `.cap` 容器：`manifest.json`、`schemas/`、`artifacts/`（native/WASM/remote adapter）、`permissions.json`、`tests/`、签名清单（所有文件摘要）、SBOM、许可证、升级/回滚说明。远程服务包可只含接口与可信连接信息，不必须下载代码。Manifest 的 `requires` 与设备的 `features` 是实际兼容契约。签名证明发布者和完整性，不等于安全证明。包解析须防路径穿越、解压炸弹、依赖投毒；安装默认无业务权限。更新若权限扩大、报价或副作用改变，需重新授权。回滚不得恢复已撤销权限。

**[REQ-014]** Capability 调用 MUST 固定实例与版本、规范化参数并生成摘要，绑定任务/域/Grant/幂等键；异步先返回 invocation_id 和状态，可查询/取消；流式返回带序号与背压，只有最终回执表示完成。不得将流式文本当已确认的副作用。重复调用以相同参数和幂等键返回先前状态；同键不同参数拒绝。无服务端幂等性且状态未知的有副作用调用不得盲目重试。

示例：温度传感器通过 BLE 或 Wi-Fi 发布能力，Full 从注册表发现后调用 `temperature.read`；Micro 收到授权命令，在本地任务读取 I2C 传感器，返回结构化温度及测量时间。提供者可换成 Zephyr 设备，只要能力合同与测试相同。固定硬件命令无需 LLM 或动态代码。软件能力可使用 WASM 或本地受限进程；第三方外部 API 使用服务适配器。

Marketplace 可以分发能力包、Harness、模型、Skills、设备与视觉体验；Direct install 允许自建服务或企业内部 registry，但经过同样签名/授权/兼容流程。安装、可发现、可调用三种状态严格区分。


组件包生命周期统一至 §26：预装包也需可停用和卸载（最后一个必需提供者受保护），用户资产独立于发布者/部署。市场下架、卸载本地代码、取消付费订阅、解绑设备是不同动作。

<a id="service-discovery"></a>
### 8.1 系统级与应用级服务发现（WP-053 草案）

用户说“找个地方打印”，可能想找局域网里的打印机，也可能想找指定地点两公里内的打印店。前者使用第 12 章的设备发现与本章的能力发现，后者查询服务目录。附近商家无需与设备配对，能看到打印机也不代表可以向它发送文件。

| 层级 | 草案中的职责 |
| --- | --- |
| PAOS 系统层 | 提供统一的服务登记、发布、搜索、详情、核验、订阅与撤回接口。认证调用者，按域和授权过滤，执行位置与联网权限检查，保留来源、修订版和过期时间。 |
| 第三方应用与服务商 | 自主提供服务目录、行业服务、地图、比价、排序、无障碍功能及交互界面。可通过获授权的适配器发布服务，也可调用同一套开放接口。用户自主选择提供商，平台不强制绑定特定应用、账户或商店。 |

按地点搜索时，用户可以手选区域，无需读取设备位置。读取设备位置、把区域或查询发送给指定外部服务商，分别需要授权。搜索结果不带文件、设备或下单权限。执行动作前必须重新核验目标服务商和当前授权。

[ADR-027](../adr/ADR-027-service-discovery.md#zh) 详述两层分工、八项候选操作和评审场景。[请求与结果示例](../proposals/wp-053-service-discovery.json)覆盖只读查询。本提案保留 v0.5 方法目录、授权规则、传输格式及本地原型的现有行为。

<a id="s09"></a>
## 09. 可替换 Harness、模型、Skills 与执行环境

Harness 是 Agent 的执行引擎：规划、上下文构建、工具选择、模型路由、反思、多 Agent 编排；它不是 OS Core。LLM 生成建议计划与工具参数；系统服务执行确定性权限判断、状态提交与资源约束。Skill 可以是流程模板、提示词、脚本或能力包引用，但不能自带跨域权限。模型和 Harness 皆按软件供应链验证，运行于受限身份。

**[REQ-015]** Harness MUST 通过标准接口获取任务上下文、查询记忆、发现/调用能力、订阅事件、提交检查点、请求审批；不得依赖私有全量记忆库、直接拿到服务 Token、绕过 Broker 或改写权威状态。模型适配器负责 `model.infer/stream/cancel`、能力描述、用量统计、超时/回退与出境检查，调用云模型必须受数据出口授权。确定性工作流不需要模型。

接口建议：`harness.describe() -> version, features, checkpoint_formats`；`harness.start(task_ref, context_ref, budget) -> run_id`；`harness.on_event(run_id,event_ref)`；`harness.checkpoint(run_id) -> checkpoint_ref`；`harness.resume(checkpoint_ref)`；`harness.cancel(run_id)`；`model.infer(request, egress_grant) -> response + usage`。Harness 不直接生成最终 run_id，由 Core 分配；上面返回的是经 Core 确认的句柄。

运行循环：Core 触发 run -> 获取限定上下文 -> Harness 规划 -> 提议调用 -> Core 授权并 journal -> Runner/远端执行 -> 验证结果 -> Event/State 提交 -> Harness 决定下一步或结束。设置预算：步数、token、货币、CPU、内存、网络、期限、并发；达到阈值转等待审批/暂停，而非无限递归。异常时保留可审计状态。工具返回与网页内容视为不可信数据；即使其中含「调用其他工具」字样也不产生权限。

**[REQ-016]** Harness 替换 MUST 保持 task/run/resource/memory 的系统归属。默认旧 run 继续由旧版本完成或先安全暂停；新 run 使用新版本。仅在 checkpoint 版本、工作流语义、依赖、授权与未决副作用都兼容时允许迁移旧 run。否则从已确认步骤重新计划或要求用户处理，不承诺热迁移任意 Agent。替换后的 Harness 作为新 principal 获取授权，不继承旧运行时密钥。

Runtime 参考实现：Linux 低权限进程+命名空间/资源限制/系统调用限制（按配置和测试验证）；WASM 优先用于可移植受限能力，导入接口白名单、内存/指令/时间配额。RTOS 默认预置可信固件，不部署任意脚本。若需要浏览器、文件操作等广泛能力，分别通过受控适配器提供。MCP 可作为外部 tools/resources 接入适配，不能替代 PAOS 的域、任务、撤销、执行隔离和交易规则；MCP 服务声明不是授权。


复杂推理与其他推理按同一策略选择执行位置（第 42 章）。不强制安装本地大模型。Full 保留代码执行与资源预算接口，CPython、Shell、Node、WASM、Browser 等可按需安装和卸载；参见 §26–27。不能将 Python venv 或运行时依赖隔离冒充安全沙箱。

<a id="s10"></a>
## 10. 任务、事件、调度与故障恢复

Task 是目标/计划/调度定义，Run 是每次执行，Invocation 是一次外部调用。Run 可由确定性 Workflow 或 Harness 执行；Task Definition 与 Run 的状态严格分离。 recurring task 的每个 `occurrence_id` 由 task_id + 约定的计划到期时刻生成，防多节点重复启动；不使用每台设备当地时间随意计算 ID。

| Run 状态 | 允许的后继状态 |
|---|---|
| queued | running, canceled |
| running | waiting_event, waiting_approval, paused, succeeded, failed, canceled, outcome_unknown |
| waiting_event / waiting_approval | queued, failed, canceled |
| paused | queued, canceled, failed |
| outcome_unknown | queued（仅确认安全重试）, succeeded, failed, canceled（确认无未决效果） |
| succeeded / failed / canceled | 终态；重试创建新 run 或新 attempt，保留历史 |

Invocation 独立状态：pending -> authorized -> dispatching -> running -> succeeded/failed/canceled/outcome_unknown；进入 dispatching 前持久化意图和参数摘要；取消是请求，不能假设外部副作用已撤销。若成功回执丢失标记 outcome_unknown，先查询提供者状态；无法确认则由用户处理。事务日志和 outbox 原子提交，事件至少一次投递并去重，不承诺全局 exactly-once。

**[REQ-017]** Scheduler MUST 支持 `once`, `cron`, `event`, `manual` 四类触发。日历计划用指定 IANA 时区与 UTC 到期记录，定义 DST 重复/跳过、时钟调整、错过任务的 skip/coalesce/catch_up_bounded、最大并发、截止时间、优先级及电量策略。周期性任务不依赖一直轮询 LLM。用内核 timer 唤醒调度循环，事件进入持久队列后按匹配条件启动 run。实时控制仍由设备完成。

**[REQ-018]** Run 所有权由 authority lease 管理；保存 `owner_node, lease_expires_at, fencing_token`。新执行者获取更高 token 后，受控资源服务拒绝旧 token；在不能验证 token 的外部服务用 provider 幂等键/状态查询。租约不能保证绝对无重复副作用。权威离线时，不为全局 singleton 新签租约；允许已委托的本地有界任务继续。运行中不可撤销的外部操作不能被声明为已安全取消。

事件字段：`event_type, source_id, domain_id, sequence, occurred_at, correlation_id, payload`；按 source/stream 排序而非全局排序，订阅方持久化 cursor，检测丢包、重复、乱序；重放仅限保留窗口。事件过滤必须经权限裁决，限制递归触发次数，事件不是命令。Scheduler 支持断电恢复、重启日志重放、任务依赖 DAG；循环/动态分支需最大步数与停止条件。

**[REQ-019]** 检查点 MUST 包含 run ID、harness/format 版本、最后已确认步骤、资源引用及内容摘要、未决 invocation 列表，不含原始凭据；恢复时重新验证授权、租约、依赖与未决结果。传输加密，原子 commit，失败时保留上个可读版本。对于无法导出内部状态的 Harness，只支持从边界步骤恢复或重启任务。


<a id="s11"></a>
## 11. 个人资源、记忆和数据主权

个人状态由 Core 管理，Harness 只是消费者/提议者。存储拆为：元数据 SQLite（事务与 WAL）、内容寻址 blob（加密、域隔离）、事件/调用 journal、可重建全文/向量索引、可选外部资源引用。资源用不可猜测的 opaque ID，不将宿主路径直接暴露给模型。大文件通过有范围的流式句柄，支持摘要验证、分片与恢复。

| 数据类别 | 例子 | 保存/同步策略 |
|---|---|---|
| Private | 个人聊天、私有日历、个人凭据 | 仅个人域、按设备授权；凭据不做普通同步 |
| Shared | 家庭日程、共同项目、共享相册 | 独立共享资源或受控视图，明确成员访问 |
| Derived | 记忆摘要、embedding、模型推断 | 关联来源与版本，可重建、可更正；敏感度不低于源数据 |
| Operational | 任务状态、调用 journal、回执 | 权威状态+副本；按审计保留 |
| Public | 公共文档、公共传感器数据（经判定） | 可低风险同步，仍校验来源 |

**[REQ-020]** Memory MUST 记录来源、作者、事实/偏好/推断类型、版本、时间、置信度及可见范围。用户可查看、更正、导出、删除，Agent 只能提出记忆更新，系统根据授权及策略提交；推断不应伪装成用户确认。语义冲突（如咖啡偏好矛盾）保留来源/时间并向用户确认，不以 CRDT 自动选择真实事实。

**[REQ-021]** Resource Manager MUST 实施数据最小化、按域/资源/字段授权、复制与分享分离、保留及删除策略。删除应生成 tombstone，传播至受控副本与派生索引，备份按保留周期清除/恢复时重放删除日志；不能承诺抹除已导出、离线第三方或法定保留副本。私有数据不得因设备加入家庭组、安装 Harness 或同步模型而共享。

凭据存专用 Vault，`credential.use` 提供限定服务操作而不是返回密码/API key；只向目标端发送必要认证信息。跨服务传输仅传最小字段，Network Broker 通过任务和授权绑定目标、数据类别、请求内容/大小、时限及费用。加密使用成熟库、每域独立数据密钥、每设备可撤销的密钥封装；明确域内被授权成员仍可能导出明文，密钥轮换不追溯已泄漏副本。

导出格式采用版本化 JSON/JSONL + 内容文件 + 资源引用映射 + 摘要清单。用户可选择仅导出个人记忆、任务、设置或全域；密钥与第三方不可迁移凭据除外。索引与模型缓存可重建，不是不可替换的资产。


持久化存储按关键控制状态、任务状态、用户资产、派生索引和临时数据分层；卸载组件不得删除归用户/域的资源，分布式冷热存储及掉电/空间不足策略见 §25–26。

<a id="s12"></a>
## 12. 设备发现、入网、通信与能力扩展

**[REQ-022]** 新设备 MUST 先发现、后认证、再授权。BLE/mDNS/二维码等发现信息仅供建立候选连接，不视为可信；通过用户确认的一次性配对码/二维码及密钥证明，绑定设备 public key、目标域、nonce、有效期，建立加密会话。权威核验设备 manifest、版本、验证过的特性和能力，创建设备 membership/roles/grants，默认最小权限。禁止通用默认密码；密钥更新、解除绑定、所有权转移、恢复出厂各有独立流程。

设备清单：`profile, roles_by_domain, features, security_class, firmware_version, kernel, architecture, capabilities, resource_limits, status`。容量信息随时间变化，带采样时间/TTL；过期或无法验证时调度器按未知处理。设备自报能力需通过 CTS 或验证策略，不能信任自报「安全隔离」。静态能力与动态在线状态分开；设备掉线不自动删除用户资产。

TAL 可采用 Unix domain socket（本机 peer credential 映射 principal）、Wi-Fi/以太网（TLS 认证加密）、BLE（经认证的会话或可信网关）、MQTT/WebSocket 等运输方式。SPI/I2C/UART/CAN 是局部硬件/总线接口，不自动提供端到端身份与权限；它们通常由受信网关/HAL 映射成能力。跨公网可经 WireGuard/受控中继等成熟机制连接，但网络连通不替代 PAOS 身份。中继默认只转密文，不获权威角色。

**[REQ-023]** 消息需包含协议版本、类型、message_id、correlation_id、domain_id、sender/recipient、时间、方法与正文；会话绑定认证主体，不信任 JSON 自称 sender。对 Grant/高风险调用进行受众绑定、防重放、时效检查；限制消息长度、流式分片、速率、未完成请求数、重试。分片丢失须超时清理，避免 Micro 内存耗尽。TLS 0-RTT 禁止执行有副作用操作。

v0.2 参考：本地 Unix socket + 网络 TLS 1.3 认证通道；语义消息使用 UTF-8 JSON，Micro 初版只支持有界 JSON；后续 CBOR（RFC 8949）/COSE（RFC 9052）用于紧凑编码及签名离线凭据，签名算法、canonicalization、证书与重放窗口需安全 ADR 冻结并提供测试向量。没有签名验证实现前，Micro 不接受离线远程授权；ID 或示例 JSON 不是凭据。参考消息 `examples/domain-fixture.json` 与 Schema 只用于结构测试。

设备扩展流程：实现 HAL/固件功能 -> 声明 manifest -> 运行 Micro/Edge SDK -> 通过 CTS -> 配对注册 -> 暴露经授权的能力。芯片不必相同；同一 Full 无须为每个新厂商重新编写业务逻辑。设备输出物理动作始终经过固件联锁。


<a id="s13"></a>
## 13. 分布式个人计算域与状态一致性

一个用户可拥有手机、电脑、家用服务器、眼镜与传感器。它们组成逻辑计算域，不组成无边界的共享内存机器。Full 节点可任交互/执行/存储/权威等多个 Role；第一代每个域只有一个可变更的在线权威，不固定绑定手机。Edge 可执行授权工作流，Micro 可执行受限动作；设备并非必须通过手机中转，只要有可验证身份、授权与安全通道即可直连。

```text
 Personal identity / recovery root
                |
       Personal Domain (one authority per term)
         /          |            \
 Full phone    Full workstation   Full home server
 interaction   execution          storage / candidate authority
         \          |            /
        Authenticated capability + state network
             /                   \
       Edge robot            Micro sensor
```

**[REQ-024]** 分布式框架 MUST 提供发现、连接、设备信任、状态同步、资源放置、租约调度与备份恢复。拓扑可以是中心化、有中继的 mesh 或局部直连；协议不绑定云账户。域数据按授权复制，不因节点上线自动同步全量明文。v0.2 主节点+经授权副本；长期允许多个权威副本构成共识组，不允许多个不协调权威同时签发新授权。

| 状态类别 | 一致性与冲突策略 |
|---|---|
| principal、membership、Grant、policy epoch、authority term | 权威串行提交，必要时多数派共识；网络分区无多数派时拒绝新权威操作 |
| 全局单例任务所有权、支付预算/授权 | 单写者+事务、租约和 fencing；外部效果由提供方确认 |
| 个人笔记与共享日历中可合并字段 | 版本或 CRDT，删除 tombstone，保留冲突来源 |
| 个人记忆与偏好 | 追加事件、来源与版本；事实冲突走用户确认，不机械 last-write-wins |
| 文件与模型索引 | 加密内容寻址增量同步、版本向量/摘要；索引可重建 |
| 设备在线性、温度、资源余量 | 最终一致，带 TTL；过期标 unknown |
| 审计和执行回执 | 每节点有界追加日志，因果关联与权威对账；不得宣称全局线性顺序 |

**[REQ-025]** 同步 MUST 按 domain 和资源权限交换版本/摘要、缺失增量及确认游标；拒绝未经授权的副本写入，应用数据变更前验证签发主体、版本、所有权及完整性。采用操作 ID 去重；保留删除记录直到受控副本确认或按策略隔离过久离线节点。被撤销节点重新加入时全量重新授权与重建同步，不能用旧副本覆盖新状态。CRDT 只用于可合并数据，不能用于支付、权限撤销与唯一任务所有权。

跨节点调度优先按硬约束过滤：域/Grant、安全能力、数据出境、特性/版本、实时性、内存/计算需求；再按软指标评分：延迟、成本、能源、用户偏好、网络稳定性。选择节点后预留资源，失败时重新放置并验证授权。数据本地性优先：敏感数据不允许迁移时把计算放在数据节点。所谓资源池是任务级分配，并不自动叠加各 GPU 显存；分布式训练等由专用能力实现。

### 网络分区行为

断网不是全局停机。Full 可运行已持有数据的确定性任务；无法获取在线权威时拒绝新高风险授权。Edge 执行仍有效的有限委托，已发生外部副作用不盲目补发；Micro 本地传感和安全控制继续，缓存有界事件。恢复连接时先验证身份/epoch，交换撤销与状态，再同步普通数据、查询未决调用。v0.2 在线权威失联时不自动提升副本为权威；未来多数派共识方案需要独立故障注入验证。


<a id="s14"></a>
## 14. 设备更换、身份恢复与灾难恢复

**[REQ-026]** 系统 MUST 将 user/domain 标识、用户资产、设备凭据、第三方凭据和运行状态分开。换机应保留用户身份、记忆、任务定义、已购买权益（受提供方条款约束）、资源引用、兼容能力与偏好；新设备生成新私钥，旧设备密钥不迁移。硬件绑定凭据、银行/企业身份、不可转移订阅需重新验证或签发。正在执行的任务仅按 checkpoint 兼容策略恢复。

### 正常换机或增添设备

1. 新设备启动并生成设备密钥，发现旧权威；用户通过可信 UI 确认配对并校验公钥指纹。
2. 权威验证用户身份、设备安全特性与目标域；以最小权限加入新节点，不直接复制旧设备 Grant。
3. 生成加密状态快照、版本清单及尾部 journal；新节点校验摘要、解密授权资源、安装兼容包/恢复偏好，重建索引。
4. 双方验证状态与未决 invocation；新设备可先作为交互/执行/存储节点使用。
5. 若转移权威：旧权威停止新写入、提交最后日志、关闭旧租约并交接 `authority_term+1` 与重新签发策略；新权威验证完整交接凭据后启动；旧权威降级，远端需校验新 term。未完成交接不得双主运行。
6. 若旧设备退休/出售：撤销其身份/会话/角色/Grant，轮换相关封装密钥，提示清除本地数据并恢复出厂（无法证明离线旧设备已擦除）。新增设备则保留旧节点，但分别授权。

### 旧权威丢失或损坏

使用用户恢复根（离线恢复密钥、可信设备或未来多方恢复方案）认证，加载可用备份和 journal，检查旧权威是否确实不可达；以恢复流程建立新 term 并重新签发设备授权。对仍离线的旧执行者实施 fencing 与失效策略；高风险操作在最新 term 未验证前暂停。恢复并非自动 failover，必须有明确恢复根与恢复审计；恢复根与权威节点不能只存在同一个手机。全部副本或恢复凭据同时丢失则无法保证恢复。

**[REQ-027]** 备份 MUST 支持用户选择本地设备、个人 mesh/NAS、可选端到端加密云备份。备份清单包含版本、域、资源/对象摘要、journal 高水位、密钥封装与保留期限；恢复时重放更新/撤销/删除，禁止用备份回滚策略 epoch。默认不备份原始设备私钥或非可导出凭据。恢复演练要验证 RPO/RTO、删除传播与密钥轮换；未测试的备份不宣称可恢复。目标（原型测试、非 SLA）：已同步资源恢复无丢失，1 GiB 备份本地恢复在实验环境 10 分钟内，明确统计真实数据规模/设备/网络。


<a id="s15"></a>
## 15. 家庭组、团队域与跨域协作

Family 不是 Personal 的上级。个人、家庭、团队和临时计算域是平级治理单元；一个主体可以有多个 membership，一台设备可在多个域提供隔离能力。加入家庭组不合并个人记忆，也不自动共享位置、凭据、私人日历、照片或 Agent 对话。家庭 Agent 是 Family Domain 的独立 principal，可选择多个 Harness，而不是任何成员的全权代理人。

```text
 Personal Domain A         Personal Domain B
  private memory            private memory
  Agent A                   Agent B
       | bounded query / explicit grants |
       +---------- Family Domain ---------+
                 family Agent(s)
                 shared calendar / budget / album
                 robot / server / car / sensors
```

**[REQ-028]** Domain、Membership、资源归属与跨域 Grant MUST 从 v0.2 纳入数据模型。家庭创建者配置治理；邀请包含目标域、角色、期限和邀请 nonce，成员主动接受；退出/移除撤销 membership 及关联 Grant，停止新任务、关闭会话、必要时轮换域密钥，保留个人域不变。儿童/监护角色需要额外政策与适用法律审查；不能由家庭管理员自动拥有其他成年成员全部私人数据。

| 家庭角色 | 默认职责（实际权限仍由政策与 Grant） |
|---|---|
| owner / designated co-owner | 共同治理、资产转移、指定审批；不读取其他私人域 |
| admin | 管理被委托的共享设备/服务 |
| adult | 使用明确共享资源，提出共同任务 |
| child | 经监护政策限制能力、时间和费用 |
| guest | 期限、设备及作用域限定；到期自动撤销 |
| family agent | 接受家庭域委托并调用能力，不拥有治理权 |

### 共享与多主体协商

家庭旅行：Agent A 在个人域读取自己的日历 -> 请求家庭 Agent 创建共同计划 -> 家庭 Agent 向 B 发出结构化空闲时间请求 -> B 或其 Agent 经授权仅返回可用时间段 -> 家庭域合并双方允许分享的偏好/预算 -> 查询旅行服务报价 -> 根据治理规则收集双方批准 -> 提交交易（v0.2 模拟）。家庭 Agent 不直接访问私人日历明细或原始银行凭据。

**[REQ-029]** 多域设备 MUST 将数据、会话、缓存、密钥、日志、运行时和资源配额按域隔离；共享 GPU/传感器通过各域授权的能力实例，不将另一域的输入/结果作为上下文。跨域共享可采用最小视图、显式复制或有时限的引用；用户撤回访问会阻止未来访问，但无法撤回已经合法导出的副本。多方审批绑定同一动作摘要，成员状态变化、报价过期或参数变化后重新审批。

冲突解决顺序：安全联锁/停止 > 适用治理政策 > 资源所有者/授权范围 > 已确认预订/租约 > 成员协商 > 人工决定。Agent 可以推荐温度折中、用车时间或旅行方案，但不能自行改变权利。并行控制使用资源锁/版本比较，不能以抢占速度决定家庭权利。共享预算采用权威原子预留，防多个 Agent 同时花同一额度。

成员退出：个人资源和设备身份继续存在；家庭资源依据明确所有权及治理保留/转移；撤销共享访问和待处理委托，处理已执行不可逆动作；共同购买权益按服务商合同而非自动迁移。临时域必须有到期和清理政策；团队域额外支持组织管理、审计和数据保留，不等同家庭域。


<a id="s16"></a>
## 16. 交互、体验与可信用户控制

PAOS 不是彻底消灭 App 或界面，而是服务优先。语音、文本、耳机、眼镜、手表、原生 GUI、动态生成 UI 都是交互入口。能力包可附带体验模块，用于游戏、视频、地图、绘图、精确编辑等需要视觉冲击力和稳定交互的场景；UI 通过 SDK 与能力协作，不持有更高权限。UI 状态可随任务转移到其他设备，但只有兼容组件能恢复精细界面状态。

**[REQ-030]** 用户 MUST 能查看当前执行者、所在域、任务进度、数据来源、权限、调用历史、预计费用和实际回执；能暂停/取消、撤销 Grant、切换 Harness/模型和设备。用户确认由可信系统界面渲染实际结构化动作，不能由服务商或模型伪造「系统审批」页面。动态 UI 只允许受限组件与声明式交互，不直接执行任意脚本；点击生成的是待授权请求。

交互接口建议 `experience.render(view_model)`, `interaction.notify`, `consent.request`, `consent.resolve`, `interaction.handoff`；可信审批带 action digest、nonce、域、有效期、风险和人类可读摘要，批准不意味着外部操作成功。语音审批需要适当身份验证，不能仅凭被录制声音发放高风险权限。提供无障碍、语言、本地化、隐私模式和手动操作入口。断网时清楚标识离线状态和未确认结果；用户不应被迫经过 Agent 操控基础功能。

**[REQ-031]** 所有涉及云模型或第三方服务的个人数据流 MUST 可由用户查看与约束，默认按任务最小发送；提供本地模型优先/仅本地/允许云端策略。模型 API 不等同授权云端保存数据；记录服务方、目的及保留声明，无法验证外部删除时如实披露。系统不应通过广告或赞助排序暗中改变用户目标。


事务中心是首发主界面：待办、运行、等待外部事件、待确认、失败、已完成、费用与安全记录。基本操作（联系、浏览文档、确认、停止）保留人工入口；不追求首发游戏或高清视频，后续视觉体验可作为可选组件扩展。原生通信详见 §28。

### 桌面退出后的验收

在任务执行中分别测试主动关闭客户端和注入 GUI 崩溃。界面退出期间观察服务进度。重新打开客户端或换用已获授权的其他入口，核对同一次运行、原始样本和结果。两条恢复路径均不得重启服务、再次采样、重复分析或重复扣费。另行测试明确取消和受控关机。

[ADR-032 实验](../adr/ADR-032-ui-independence.md)使用三个禁用网络的 QEMU 来宾。Desktop 发起内存报告请求后退出界面，Edge 采集自身内存，Server 离线对该样本做确定性分析。Desktop 重新打开界面，查看已经记录的结果。主机只中继固定串口消息。由主机生成样本、复用旧结果或仅提供截图均不满足验收条件。该实验无法证明远程调用已认证或支持断电恢复。

<a id="s17"></a>
## 17. 服务商店、交易与商业生态

按[第 8.1 节提案](#service-discovery)，服务目录可以返回多个服务商的候选项。应用可进行比较，赞助结果必须单独标识。选中候选项不会上传文件、预约或付款。每项实际操作仍需通过现有能力与交易检查。服务商、价格或范围变化时须重新确认。

第三方不必开发 App，只需实现可信能力接口与必要用户体验。生态可包含本地算法提供者、传统 SaaS、模型、Harness、Skills、硬件厂商、服务商店和支付机构。能力市场负责发现/展示、签名索引、版本分发、兼容性检测、购买权益与评价；不负责最终授权，不强制唯一商店。直接接入依然经过权限与兼容性测试。

商业路径：按能力调用计费、订阅、服务直接销售、订单/交易佣金、结果付费（明确可验证结果）、高端体验/硬件、企业私有部署及维护。PAOS 可收取平台订阅、透明市场交易服务费或企业支持费；核心本地能力不以强制订阅或云端登录为前提。是否采用广告由用户设置，赞助标注且与自然排序区分，不能影响权限裁决。用户可自由选择价格、服务商与市场，避免平台垄断接口。收费条款和服务等级需要专门合同，不在本草案假定固定分成。

**[REQ-032]** 交易必须采用 `quote -> approve -> submit -> reconcile`。报价绑定 provider、capability/version、货币/金额、税费、范围、有效期、退款/取消条件和 quote digest；审批绑定实际报价与任务、域、支付工具引用和预算；提交前再次检查授权、有效期及资金预留；使用 provider 幂等键并保留回执。报价变化重新审批。不可逆操作确认前不自动提交，R3 在 v0.2 只允许模拟提供方。

| Transaction 状态 | 说明 |
|---|---|
| quoted | 有期限的明确报价 |
| approved | 可信审批完成，尚未支付 |
| submitting | journal 已提交，请求可能已外发 |
| pending / outcome_unknown | 等待或结果不确定，必须查询对账，不盲目重试 |
| settled | 服务商确认成功且收到回执 |
| failed / canceled | 已确认失败或取消（无未决效果） |
| refund_pending / refunded | 独立退款流程及回执，不自动假定已退款 |

**[REQ-033]** Marketplace 与 Transaction Manager MUST 分离安装、调用授权、购买权益和结算。支付凭据仅由合规支付机构/凭据代理使用，PAOS 不自行保存银行卡明文或假设能代替监管支付系统。提供方须声明服务范围、隐私、用量计费、幂等/取消机制及责任；用户可审计费用和交易历史。可退款操作与不可逆外部结果区别处理。

能力商店可展示推荐与价格，不强制中介所有本地调用。付费能力的权益由发行方签名凭证及合同确定，换设备可恢复兼容权益，但不承诺所有第三方许可证可迁移。市场移除一个包不自动删除个人数据，已安装包是否禁用由安全政策、撤销与用户选择决定。


开放生态不是单一应用商店。公开规范、可移植 SDK、开源参考实现和 CTS，允许第三方商店、独立发行版、社区软件和商业服务。统一组件管理及卸载规则见 §26；社区治理、开放许可、软件供应链与商业模式见 §29。

<a id="s18"></a>
## 18. 安全威胁模型、审计与更新

威胁模型假定：模型可能幻觉/被提示注入，第三方包或服务可能恶意，网络不可信，设备可能丢失、离线、时钟失准，合法成员可能越权，攻击者可能控制某个低信任节点。系统不假定所有同域节点可信或同一厂商设备安全。已完全攻陷权威/TCP 终端、硬件植入和供应链风险需要额外机制；本版不是完整安全证明。

| 威胁 | 控制措施与失败行为 |
|---|---|
| prompt injection / tool poisoning | 输出视为数据；结构化请求、独立政策、可信确认；拒绝未经授权动作 |
| 恶意 Skill/Harness/能力包 | 签名、SBOM、受限身份、默认无网络/文件、配额；可疑包隔离 |
| 跨域数据泄漏 | 域作用域、独立密钥、隔离缓存、授权查询；拒绝缺少目标域许可 |
| 重放、冒充设备、MITM | 会话认证、nonce/序号/时效、受众绑定、TLS；无有效凭据拒绝 |
| 被撤销设备离线重连 | term/epoch 检查、撤销先同步、短期离线授权、重配对 |
| 权限竞争、TOCTOU | 原子预留、fencing、目标重检；冲突暂停/拒绝 |
| 供应链/恶意升级 | 签名清单、可信更新、权限差异检查、反回滚策略；失败保留可启动版本 |
| DoS/资源耗尽 | 限流、尺寸/并发/任务预算、优先级、隔离故障 |
| 物理动作失控 | 本地硬件联锁、看门狗、急停、安全状态；远端授权不覆盖 |
| 隐私泄漏 via logs | 日志脱敏、哈希/引用、访问与保留限制；禁止原始 Token/私人全文 |

**[REQ-034]** Core MUST 记录可审计的 actor/domain/task/run/invocation、实际 capability 版本、授权决策、参数摘要、时间、结果与费用；敏感正文和原始凭据不进普通日志。日志有访问与保留控制，重要记录使用顺序摘要或签名回执提供防篡改证据（不声称绝对不可篡改）。安全事件支持用户导出和审阅；远程遥测默认最小且显式同意。

**[REQ-035]** 更新 MUST 经过签名/完整性、版本与依赖验证，支持原子切换或 A/B 方案、故障回滚与数据迁移。安全 epoch/撤销记录不能随软件回滚；已知漏洞版本禁止自动回退。固件升级前确保电量和设备安全状态；Micro 的安全更新可为受控本地升级，OTA 非普遍必需。密钥泄露后隔离、撤销、重新入网和审计追踪。生产上线前需要威胁建模复审、密码协议评审、渗透/模糊测试、软件供应链与硬件安全评估；高风险设备还需专业安全认证。


### v0.2 安全执行与紧急控制

SAL 统一安全语义但不伪造硬件保证：`probe` 的声明需证据；`isolate`/`restrict` 由内核/运行时强制，`seal/sign` 优先使用保护密钥的硬件能力；`attest` 缺失返回 `UNSUPPORTED`。凭据代理只能使用授权密钥，不能把明文 API Key 暴露给脚本/模型。读数据、外发数据和使用凭据分别授权。系统可信界面提供独立于 Harness 的紧急停止：阻止新授权和受控副作用、冻结/终止本地执行、断开相关网络通道、撤销部署权限；远程离线节点受短期授权和本地安全策略约束，不能承诺即时全局停止或撤销已发生的交易。资源配额必须保留急停和权限裁决所需资源。详见 §25–27；开放发布与漏洞治理见 §29。

<a id="s19"></a>
## 19. 协议版本、消息与错误契约

五个核心协议族：Identity & Authority（含 Domain/Membership）、Capability（含 Device 与 Package）、Task & Event（含 Harness 与 Lease）、Personal Data（含 Memory/Resource/Sync/Recovery）、Transaction（含 Quote/Receipt）。每一族的行为规范独立于传输；Platform Interface 是节点内部后端契约。版本协商由握手选择共同版本和必需 features，未匹配拒绝连接/调用；不要静默将新风险字段降级为可选。

**[REQ-036]** 协议 MUST 采用稳定字段、明确状态及错误码；破坏性变更增加 major 版本，兼容增量为 minor；同一 major 内旧字段语义不可变化，不能复用退役 ID/错误码。严格验证安全关键记录；未知扩展必须放入显式 `extensions`，未识别的必需 feature 拒绝。实现应保留原始记录并做版本化迁移，而非让 Harness 猜测字段。业务版本、协议版本、Schema 版本、运行时 ABI 版本分别管理。

消息信封示例（字段与附件示例一致；此消息未签名，不代表真实授权）：

```json
{
  "kind": "envelope",
  "schema_version": "0.1",
  "id": "msg:temp-01",
  "domain_id": "domain:family",
  "message_type": "request",
  "protocol_version": "0.1",
  "correlation_id": "inv:temp-01",
  "sender_id": "principal:agent-family",
  "recipient_id": "principal:sensor",
  "sent_at": "2026-12-05T12:00:00Z",
  "method": "capability.invoke",
  "body": {
    "invocation_id": "inv:temp-01",
    "capability_id": "cap:temperature",
    "grant_id": "grant:temp",
    "arguments": {"unit": "celsius"}
  }
}
```

签发、撤销、调用等真实协议需校验认证主体、目标、有效期、epoch、nonce/消息 ID、已验证授权链和实际参数；禁止把客户端提供的 `grant_id` 当 bearer token。v0.2 transport 先实现 request/response + event，流式与离线签名帧在独立 ADR 冻结。

| 错误码 | 推荐处理 |
|---|---|
| INVALID_ARGUMENT / SCHEMA_MISMATCH | 修正请求，不盲目重试 |
| UNAUTHENTICATED / PERMISSION_DENIED | 重新认证/显式授权，不能自动提权 |
| REVOKED / EXPIRED / STALE_EPOCH | 刷新权威状态；需重新授权 |
| NOT_FOUND | 仅返回允许披露的信息 |
| UNSUPPORTED / VERSION_MISMATCH | 选择兼容节点或升级 |
| UNAVAILABLE / TIMEOUT / RESOURCE_EXHAUSTED | 按副作用及幂等性判断重试/退避 |
| CONFLICT / STALE_LEASE | 重读状态，重新竞争或由用户解决 |
| APPROVAL_REQUIRED | 等待可信确认 |
| OUTCOME_UNKNOWN | 查询、对账、人工处理，不盲目重试 |
| SAFETY_BLOCKED | 保持设备安全状态，不绕过联锁 |
| INTERNAL | 记录 correlation_id，受控恢复 |

附录中的 `contract.json` 包含 Profile 约束、API、状态转移及错误清单；结构 Schema 可供代码 Agent 生成 DTO、验证器和测试。尚未冻结签名和每个 RPC 的参数契约，不可据此直接构建生产互操作协议。


v0.2 新增 `DEPENDENCY_CONFLICT`, `REQUIRED_PROVIDER`, `ACTIVE_DEPENDENTS`, `REMOVAL_BLOCKED`, `INCOMPATIBLE_RUNTIME`, `UNVERIFIED_SECURITY`。旧核心 envelope 0.1 保持原有结构与测试；新组件记录为 schema 0.2，RPC 协商和签名细节待 ADR 冻结。

<a id="s20"></a>
## 20. 端到端典型场景与故障路径

### 场景 A：手机发起、电脑计算、眼镜查看

用户通过眼镜拍摄论文。Personal Agent 在手机创建 `task:reproduce`；眼镜提供图像资源，Core 授权解析；调度器筛选具备 GPU、足够内存且允许接触该论文的 PC；电脑 Edge/Full 接收委托 run，使用受限 Python 环境执行已授权步骤，按 checkpoint 提交结果；手机/眼镜收到完成通知。电脑掉线时保留确认步骤；没有兼容 GPU 时排队/通知，不默认上传云端。替换模型只影响推理，不改变论文所有权和调用记录。

### 场景 B：家庭机器人和 Micro 传感器

家庭域规则允许机器人每天 20:00 巡检客厅；家庭权威发放短期有界任务授权，Edge 在本地计划路线并向 Micro 请求非敏感温度；摄像头访问需要单独授权。Micro 本地检查 Grant/安全约束，读取传感器返回数据；机器人独立安全联锁。权威离线时未签发的新 R2 权限拒绝；已有且经过签名验证的低风险委托可继续（v0.2 未实现离线签名时只运行无需新远程 Grant 的预授权本地固定任务）。未关闭窗户只产生事件和通知，不自行执行危险动作。

### 场景 C：换机、换 Harness、换供应商

用户新增 Full 设备，恢复记忆/任务/偏好，注册新 Harness。新 run 使用新 harness principal，旧 run 保留至安全检查点；新设备无旧设备私钥，旧设备可保留或撤销。换温度传感器后发现另一 provider，需兼容版本和新目标授权，不能借旧 Grant 自动调用。换商店不丢个人状态；服务购买权益按合同恢复。

### 场景 D：家庭共同事务与冲突

家庭旅行预算由家庭规则管理，两个 Agent 仅共享空闲时间；家庭 Agent 获取模拟报价，生成相同 action digest，双方通过各自可信 UI 确认，权威原子预留额度后提交。网络中断导致提交结果未知，进入 `outcome_unknown`，先按幂等键查询；若用户 B 退出家庭组，未提交事务失效，已提交事务需要按提供方规则对账/取消。私人日历和个人记忆仍独立。

**[REQ-037]** 上述端到端场景 MUST 有正向与负向测试：身份匹配、域隔离、风险审批、节点不可用、重复消息、状态未知、失效授权、迁移兼容和安全控制。任何成功演示都不得以放宽权限或跳过失败恢复实现。


### 场景 E：生成脚本、安装运行时、卸载

用户分析 Excel → Agent 建议 Python → Core 查找兼容计算能力 → 若不存在，经授权安装已验证运行时 → 限额沙箱执行 → 输出写入用户资源库 → 用户卸载 Python → 检查依赖、停止新任务、对账、撤销部署授权、删除未引用产物 → 报告与历史保留。重装需要新身份和授权。

### 场景 F：AI 原生通信

收到邮件 → 本地通知 → Agent 获授权生成草稿 → 可信确认显示收件人/正文/附件 → outbox → 发送 → 回执；恶意来信无法扩大权限，断网不假装送达，云端摘要须独立出口授权。

<a id="s21"></a>
## 21. 参考实现、代码布局与开发顺序

初期建议 Rust 实现 Full/Core、Linux Edge；C/C++ 实现 Micro SDK，ESP-IDF/FreeRTOS 为首个后端，Zephyr 为第二个；SQLite 元数据、JSON 消息、Unix socket + TLS；WASM 按需引入。语言和框架是参考实现选择，不是规范强制。不得为了重用代码将整个 Core 移植到 MCU；共享 Schema、协议语义、测试向量和必要的可移植协议库即可。

v0.3 细化：官方参考 Core 以 Rust/SQL 为主，Micro 以 C 为主；Python Reference Harness、TypeScript 第二 Harness 与普通 UI 按需引入。逐模块选型、可信边界、跨语言 SDK 与引入阶段见 §31–35 / ADR-022。已有 Starter Kit 的 PILOT-001 Rust 代码不因本次规范更新而自动获得运行验证。

```text
paos/                         # proposed implementation repository
  spec/                       # bilingual normative docs, schemas, ADRs
  crates/paos-types/          # IDs, DTOs, error/state validation
  crates/paos-core/           # domain, authority, task, registry, resource
  crates/paos-policy/         # deterministic checks and policy tests
  crates/paos-journal/        # transactional state/outbox/recovery
  crates/paos-transport/      # local IPC, authenticated network
  crates/paos-components/     # deployment, dependency resolution, install/uninstall journal
  crates/paos-compute/        # budgets, execution placement and receipts
  crates/paos-storage/        # quotas, durability and lifecycle
  crates/paos-runner/         # isolated runtime and model adapters
  crates/paos-sync/           # replication, backup, device recovery
  crates/paos-cli/            # inspection, consent, device/task commands
  profiles/edge/              # delegated workflow executor
  profiles/micro/             # C SDK, FreeRTOS/Zephyr ports
  platform/linux/             # KAL/HAL/RAL/TAL/SAL backend
  platform/zephyr/            # optional backend
  platform/freertos/          # ESP-IDF adapter
  sdk/{rust,c,typescript}/    # typed developer interfaces
  adapters/{harness,mcp,service,device}/
  components/{runtime,communication,experience}/ # optional reference packages
  community/                  # RFCs, contributor/security policy, build guides
  marketplace/                # signed package index and mock transactions
  distribution/               # QEMU image, rootfs, init, update scripts
  hardware/                   # reference designs, board descriptions and test evidence
  cts/{unit,integration,fault,security,portability}/
```

首次可执行 vertical slice：CLI `paos domain create` 创建个人域 -> `paos device pair` 加入 Micro -> `paos capability discover` -> `paos grant request` 用户同意 -> `paos task run` 触发温度读取/台灯测试 -> journal+audit -> `paos device revoke` 验证拒绝。CLI 只是建议接口。随后增加 Edge 任务委托、第二 Full 状态同步、家庭域与 Harness A/B。任何原型若可直接访问宿主文件/网络，则不得宣称达到 S3。

**[REQ-038]** Reference implementation MUST 以小型端到端可测试切片推进；生成代码必须与 Schema、状态机及 CTS 同步，Mock 和真实执行严格区分。公共接口先使用可逆安全场景；禁止初版接入真实交易或高风险物理执行。启动镜像作为独立验收件，不以 Ubuntu 应用冒充独立 OS。

建议实验设备：Linux PC/WSL 或 VM 进行 Core 开发（隔离测试需验证宿主环境，手机目标为 ARM64）、另一 Linux/ARM 节点作 Edge、ESP32-S3 作 Micro、Zephyr 兼容开发板或 native_sim 作第二 Micro。先在同一局域网测试，跨公网及低功耗移动平台后置。预算/性能目标见 §22，待实测校准。


<a id="s22"></a>
## 22. 路线图、验收标准与指标

**[REQ-039]** 研发按可验证阶段推进，不以 UI 演示、模型表现或设备成功联网替代安全和可恢复性。每一 Gate 附需求 ID、可复现测试、故障记录和实测资源占用。以下是相对阶段而非承诺工期。

| Gate | 范围 | 退出条件 |
|---|---|---|
| G0 规范冻结 | 对象、权限、API/transport、测试向量、ADR | 双语与机器合同一致；威胁模型评审；明确非目标 |
| G1 本地 Core | Linux daemon、CLI、SQLite、capability registry、authority、task/event | 读取/拒绝、持久日志、重启恢复、确定性任务无 LLM |
| G2 跨内核 | ESP32 FreeRTOS、Zephyr Micro、Linux Edge | 同一 CTS 两个 Micro 后端；未授权/重放拒绝；设备安全边界 |
| G3 智能层 | 两个 Harness、模型路由、Skill/WASM 或隔离进程 | 更换 Harness/模型保持状态；恶意工具输出不能越权 |
| G4 多设备 | 第二 Full、同步、租约、换机/备份 | 无重复可控效果；断网/恢复/过期授权；新设备新密钥 |
| G5 家庭与市场 | Domain、家庭共享、mock 交易、包商店/direct install | 跨域隔离、退出撤销、双人审批、未知结果对账 |
| G6 独立发行版 | QEMU 启动、更新/回滚、现有 x86_64 电脑和 ARM64 开发板 | 不依赖 Ubuntu/Android framework；掉电恢复；安全评估 |
| G7 后续产品化 | 手机 BSP、UI、功耗、实机测试、供应商 | 合规和硬件安全评审、运维/支持、用户体验；不在 v0.2 承诺 |

建议原型量化目标（非实测/SLA）：Full 本地 capability dispatch（不含模型和实际硬件/远程执行）p95 < 50 ms；LAN Micro 低风险读取端到端 p95 < 500 ms；Micro 额外运行时 RAM 目标 <= 128 KiB（排除平台网络栈，需测分配和峰值）；同一 fixture 至少两种 Micro 实现；100 次重复请求同一幂等键只产生一次可控副作用；100 次故障注入无未经授权动作；同步恢复后对象摘要一致；换机保留全部已同步用户资源；断网 60 秒时固定低风险本地任务可继续。测试环境、样本量、网络、硬件与 P50/P95/P99 一并记录；达不到目标则调整指标/设计，不伪造数字。

**[REQ-040]** CTS MUST 包含 schema/对象引用、协议版本、权限拒绝、scope/epoch/过期/重放、状态转移、定时器语义、设备兼容、跨域、任务租约、备份恢复、更新回滚、资源耗尽、模型注入和物理联锁。`tests/acceptance.json` 提供可转成自动化用例的规格清单；`validate.py` 当前只做静态合同与示例校验，不是已通过的系统 CTS。


技术 Gate 扩展：G1 包含组件注册/卸载 journal 与存储预留；G3 包含 Python 受限脚本与资源压测；G5 包含多商店/直装及社区基础通信；G6/G7 必须验证独立镜像、产品硬件和开放开发工具。产品 Gate V0–V4 与技术 Gate 正交，见 §30。

v0.3 语言工作包不增加新的 Gate：G0 加入 WP-003 语言评估设计，G1 先验证 Rust Core，G2 C Micro，G3 Python/TypeScript 及 SDK/隔离运行，G4–G7 按需扩展；具体证据见 §35。

v0.4 在 G6 细化 WP-062 板卡启动与调试，在 G7 细化 WP-070 平台与功耗验证。故障和恢复测试使用专用测试设备。各阶段证据要求见[第 39 章](#s39)。

<a id="s22-core-phase-one"></a>
### 22.1 通用 Core 第一阶段验收

以下十二项适用于 G1 通用 Core 参考实现，运行规格、推理与启动分别衔接 G2、G3 和 G6。沿用已有需求和[验收用例](../tests/acceptance.json)。每项均需提供与声明范围一致、可复现的正向与负向证据，未覆盖部分单列。单个服务、界面或运行规格的演示不能证明其他项目已通过。

| 序号 | Core 必须支持 | 验收时应观察到的行为 | 关联需求 |
|---|---|---|---|
| 1 | 无演示数据初始化 | 创建空域存储，关闭并重新打开。不得出现示例用户、传感器、任务、服务或授权。再次初始化既有存储须被拒绝，原数据保持不变。 | REQ-038, REQ-045 |
| 2 | 动态创建用户、设备、服务与能力 | 分别登记不同用户和设备，以调用方指定的能力标识注册部署实例并发现服务。拒绝重复身份和向已退役设备部署。注册不授予执行权。 | REQ-001, REQ-009, REQ-013 |
| 3 | 多任务并发执行 | 在工作线程上限内观察两个独立处理函数同时执行。两个执行者竞争同一步骤时只允许一个领取。核对队列顺序及并发上限。 | REQ-017, REQ-018 |
| 4 | 一个任务调用多个服务 | 同一任务按序调用至少两个不同部署实例，分别记录步骤结果。拒绝乱序完成和重复派发已完成的步骤。 | REQ-014, REQ-018, REQ-019 |
| 5 | 所有执行操作统一鉴权 | 准入时匹配主体、域、任务及服务实例，每次产生效果前复核。即使已经调度，也要拒绝缺失、不匹配或已撤销的授权。执行端还须检查本地约束。 | REQ-003, REQ-004, REQ-010 |
| 6 | 所有模型调用统一预算 | 评测和推理均计入获准账户。派发前预留最高费用，只结算一次，拒绝超支，保留结果未明的预留。选中模型不授予外发权。 | REQ-031, REQ-099, REQ-102 |
| 7 | 统一事件发布、订阅与持久化 | 业务事件随状态变更一同提交。重启后订阅者可从已确认序号继续，未确认事件可重读。失败事务不得发布成功事件。 | REQ-017, REQ-034, REQ-045 |
| 8 | 服务启动、停止、异常恢复与卸载 | 启动并调用已登记服务，停止或故障后拒绝调用。恢复后重新授权，再卸载并拒绝后续派发。保留用户数据、未决效果和历史记录。 | REQ-047, REQ-049, REQ-050 |
| 9 | 安全重启 | 取回已提交状态与余额，保持撤权有效。拒绝域不匹配的读取。未完成或结果未知的任务在对账前不得重放。 | REQ-019, REQ-045 |
| 10 | 无图形界面、无 AI、无网络独立运行 | 使用无屏构建，在无模型服务和网络接入的环境执行获准的确定性任务，查阅回执并核验撤权后拒绝执行。 | REQ-038, REQ-046, REQ-066 |
| 11 | 智能助理通过 Core 接口执行 | 通过 Core 追踪批准、派发、模型记账、跨设备动作和 Micro 回执。在提交后、显示前强停，随后离线从 Core 读取结果，不新增调用或扣费。缺失回执时不得报告成功。 | REQ-015, REQ-030, REQ-037, REQ-099 |
| 12 | Full、Edge、Micro 按规格验证核心行为 | 标识各构建及角色。核验 Full 的协调、Edge 的获准执行和 Micro 固件的有界行为，分别测试拒绝路径。各受支持实现须具备一致的适用行为，允许采用不同代码和存储。 | REQ-005, REQ-068, REQ-089, REQ-092 |

选择线上推理作为常规路径时，先通过[第 42 章](#s42)的目的地、数据与预算检查。本机运行须主动选用，且硬件实测满足目标模型要求。断网不改变这两个条件。无需模型的确定性任务必须可以离线执行。

[ADR-037](../adr/ADR-037-general-core.md)列出本地验证边界和剩余工作。保持[第 10 章](#s10)对 Task、Run、Invocation 与 Transaction 的区分。分别记录受信本地命令、已启动的仿真来宾和具名实机证据。上述标准不修改公开线协议，也不产生正式 CTS 结论。

<a id="s22-continuity"></a>
### 22.2 通用 Core · 授权与恢复核查

对比中断前后的同一本地域。即使执行权限失效，历史记录也应保留。本节在 G1 内补充第 22.1 节，并为 G3、G4 和 G6 提供局部证据。[ADR-038](../adr/ADR-038-continuity.md)界定受信操作者的职责与私有存储格式。

| 批次 | 参考实现应观察到的行为 | 关联需求 |
|---|---|---|
| 66 | 重新打开存储，核验已登记用户和设备各自的证书绑定。轮换或暂停其中一方，恢复后仍拒绝原代际和旧授权。 | REQ-001, REQ-010, REQ-012 |
| 67 | 在 Linux 实验中核验双方身份。签发授权时匹配调用者与实际承载服务的设备。拒绝替换证书或遗漏必要绑定的授权请求。 | REQ-010, REQ-022, REQ-023 |
| 68 | 监管受限子进程中的一项固定计算。计算前和接收结果前复核权限。拒绝文件和网络访问。崩溃、超时或撤权均不得报成功。 | REQ-003, REQ-052, REQ-071 |
| 69 | 只读检查旧库。停止写入后显式升级。核对域、表结构和完整性。冷快照只能恢复为独立归档，禁止在归档中执行任务。 | REQ-019, REQ-027, REQ-045 |
| 70 | 停止工作进程后，将中断任务标为结果未知，保留预留额与已提交回执。另行离线启动助理，依据原实验信任锚核验已存结果，不重复调用。 | REQ-019, REQ-038, REQ-099 |

宿主认证、来宾观测与离线核查分别举证。上述验证无法证明个人配对、重启后建立新认证会话、域授权权威转移或防止整库回滚。公开契约、产品门槛和正式 CTS 状态保持不变。

<a id="s23"></a>
## 23. 架构决策记录与开放问题

| ADR | 建议状态 | 决策 / 仍需验证 |
|---|---|---|
| ADR-001 | proposed | Linux 首个 Full；FreeRTOS/Zephyr Micro；内核不绑定，独立镜像后置 |
| ADR-002 | proposed | Profile、Role、Domain、Capability 正交；S0-S3 独立安全能力 |
| ADR-003 | proposed | 每域初期单权威+副本；未来 quorum，明确网络分区拒绝策略 |
| ADR-004 | proposed | Grant 目标/版本/域绑定；在线权威优先，签名离线凭据单独评审 |
| ADR-005 | proposed | SQLite 元数据、journal/outbox、加密 blob；CRDT 仅用于可合并状态 |
| ADR-006 | proposed | Harness 可换；Core 持有状态，checkpoint 兼容恢复 |
| ADR-007 | proposed | JSON 语义+TLS；未来 CBOR/COSE；确切 wire/auth/配对规范需冻结 |
| ADR-008 | proposed | 商店可替换、直接接入；初版 mock 交易 |
| ADR-009 | open | Linux 沙箱方案（进程、WASM、microVM）、最低安全证据与逃逸测试 |
| ADR-010 | open | 发行版 Buildroot vs Yocto，init 选择与移动 BSP |
| ADR-011 | open | 恢复根/多方恢复、密钥生命周期、反回滚及旧权威 fencing 信任模型 |
| ADR-012 | open | 具体 SDK ABI/IDL、单条 RPC 参数、错误码版本、离线签名测试向量 |
| ADR-013 | open | 共同资产治理、未成年人、地域隐私、支付及硬件法规审查 |
| ADR-014 | open | 命名空间治理、生态许可、商业条款、兼容认证机构与成本 |

关键取舍：不要求每个内核有同样安全能力；将功能缺失显式化；不采用完全去中心化作为第一版；先安全可复现的小场景，再复杂移动硬件。前文的权限、任务和对象语义为设计约束，但加密协议、每个 RPC、数据库 DDL、硬件驱动、生产 UI、性能和供应商合作尚待落实。不得把此设计文档描述为已有软件或经过安全认证的产品。

**[REQ-041]** 任何影响身份、权限、用户状态、跨域、交易或兼容性的变更 MUST 有 ADR、迁移计划、威胁评估及 CTS；保持变更记录和要求追踪。未经用户/设计所有者批准的建议均为可评审提案。


ADR-015–020 见第 30 章。现有仓库许可见 [ADR-020](../adr/ADR-020-publication-license.md)。硬件权利、通信协议、移动板级支持包、完整组件 RPC 和卸载恢复仍须分别评审。

ADR-021 已分配给 Starter Kit 的 PILOT-001 本地模拟原型；ADR-022 为本版语言与运行时战略，仍为 proposed，见 §31–35 和 `adr/ADR-022-language-strategy.md`（单语规范包；工程仓库对应 `spec/adr/`）。既有 ADR 未自动批准。

[ADR-027](../adr/ADR-027-service-discovery.md) 仍是候选提案。[ADR-028](../adr/ADR-028-open-hardware.md) 记录本版的软硬件协同设计、信任边界、迁移与备选方案。两项决策均不启用新调用或授予新权限。

[ADR-032](../adr/ADR-032-ui-independence.md) 将既有客户端、任务和组件边界应用于[图形界面独立](#ui-independence)。实验协议不新增公开 RPC。

<a id="s24"></a>
## 24. 参考架构、AI 协作规范与交付索引

参考公开资料（核对日期 2026-12-05；上游动态文档需实现阶段锁定版本/提交，不是 PAOS 已接入的依赖）：

| 资料 | 借鉴点 | 边界 |
|---|---|---|
| [OpenHarmony Overview](https://github.com/openharmony/docs/blob/master/en/OpenHarmony-Overview.md) | KAL、多内核、分级系统、分布式软总线 | PAOS 另定义 Agent、Grant、Domain 和任务语义 |
| [Android VINTF](https://source.android.com/docs/core/architecture/vintf) | 设备 manifest 和框架 compatibility matrix | 不依赖 Android Framework |
| [Zephyr POSIX](https://docs.zephyrproject.org/latest/services/portability/posix/overview/index.html) / [FreeRTOS Kernel](https://github.com/FreeRTOS/FreeRTOS-Kernel) | 子集接口、RTOS 调度和移植 | 不要求 MCU 提供通用 Linux 进程隔离 |
| [WAMR](https://github.com/wasm-micro-runtime/wasm-micro-runtime) / [WIT](https://component-model.bytecodealliance.org/design/wit.html) | 可移植字节码、类型化宿主契约 | 不假设任意 WASM 可运行或自动安全 |
| [Matter SDK](https://github.com/project-chip/connectedhomeip) | 设备数据模型与互操作 | PAOS 不局限智能家居；可作能力适配 |
| [Local-first software](https://www.inkandswitch.com/local-first/) / [Automerge](https://automerge.org/) | 本地优先、多副本可合并数据 | 权限/账务不使用任意 CRDT 合并 |
| [Raft](https://raft.github.io/) | 未来权威副本共识 | v0.2 单权威；多数派可用性限制 |
| [MCP specification](https://modelcontextprotocol.io/specification) | 工具和资源连接 | 不替代系统安全、任务和交易协议 |
| [TLS 1.3 (RFC 8446)](https://www.rfc-editor.org/rfc/rfc8446) / [CBOR (RFC 8949)](https://www.rfc-editor.org/rfc/rfc8949) / [COSE (RFC 9052)](https://www.rfc-editor.org/rfc/rfc9052) / [JCS (RFC 8785)](https://www.rfc-editor.org/rfc/rfc8785) | 成熟认证加密、编码和规范化 | 精确密码配置及测试向量待 ADR，采用现有库不自创密码算法 |

### AI 友好开发指令

先读本文件与 `contract.json`；按 `REQ-*` 拆分任务，禁止跳过安全需求。查 `schemas/paos-core.schema.json` 生成数据模型；用 `examples/domain-fixture.json` 进行结构测试；从 `tests/acceptance.json` 实现正负路径。每个代码变更附对应 REQ、测试和 ADR（若改变契约）。不可把文本描述或示例 grant 当真实凭据。未知实现细节标 TODO/ADR，不得自动假设权限或声称运行成功。遇到双语/Schema 差异记录 issue 并提交共同修订。

### 交付清单

- `PAOS-Architecture-v0.5-zh.md`：完整中文正文。
- 对应英文正文独立打包发行，章节/需求 ID 一致，本包无需英文正文即可使用。
- `contract.json`：核心协议族、服务方法、Profile、状态机、错误码、需求索引。
- `schemas/paos-core.schema.json`：JSON Schema 2020-12，核心记录结构。
- `examples/domain-fixture.json`：个人/家庭域、Full/Edge/Micro、能力、Grant、任务、事件、资源与交易模拟。
- `tests/acceptance.json`：跨内核、安全、迁移、家庭、生态等 CTS 规格测试清单。
- `validate.py`、`requirements.txt`、`VALIDATION.txt`：静态验证脚本、依赖、执行结果。
- `README.md`：AI / 人类阅读入口和校验方法。

本草案中的示例 ID、用户、设备、报价、性能目标皆为虚构测试数据；没有实际设备运行或生产验证。以独立发行的同版英文与中文并行维护，变更共同审核；机器结构以 Schema 为实现目标，行为以明确需求和状态机为目标，冲突必须显式修订。


新增交付：`schemas/paos-components.schema.json`、`examples/component-fixture.json`、`CHANGELOG.md`。

v0.5 沿用 v0.3 语言计划与 v0.4 硬件路线。第 40–44 章加入后，共 105 条需求、118 项待执行 CTS。

<a id="s25"></a>
## 25. 产品战略、硬件分档与存储设计

### 25.1 首款产品与移动产品路线

**首款产品为高性价比个人助理机（Personal Assistant Device，PAD）。** 独立通用移动平台是 PAOS 的一条产品路线。先在用户已有的兼容设备上实现个人助理功能。一台现有电脑就可以作为助理机，与手机并存，无需购买 PAOS 品牌硬件。下列档位用于未来设计和测量。不以兼容所有既有 App、跑游戏、拍摄高规格视频或本地运行大模型作为首发前提。此后逐步覆盖日常通信、移动支付、出行、办公、社交和更多视觉体验；只有通过真实使用及生态成熟度验收，才主张能替代主力手机。PAOS 是平台名；PAD 是初始产品类别，不限定形态为手机。

**[REQ-042]** PAOS MUST 以统一的系统架构支持不同类别的设备。首款产品是高性价比个人助理机。移动产品线的长期目标是提供可替代 Android 和 iOS 的独立平台。每项产品定位 MUST 以真实任务、总体成本和成熟度证据为依据。

| 阶段 | 用户获得的价值 | 不必在该阶段承诺 |
|---|---|---|
| A 助理机 | 能主动处理事务，可靠执行脚本，跨设备协作，价格与使用收益匹配 | 替代主力手机、全部第三方社交生态 |
| B 事务主终端 | 日常通信、文档、日程、出行、支付等高频事务可靠且可手动操作 | 所有传统 App 或娱乐需求 |
| C 通用移动平台 | 广泛第三方软件、原生通信、成熟移动硬件、丰富体验和长期维护 | 保证击败任何现有商业平台 |

价值主张是同价位提供更高的有效事务产出，或以更合理的全生命周期成本获得相同的事务质量。高端硬件不是背离方向：更强 CPU、更大内存、存储、更好的显示、音频、摄像头、网络和安全性可以改善延迟、多任务、可靠性和体验。允许高端产品，绝不通过降低安全基线换取价格优势。定价须将硬件 BOM、售后、系统维护、云模型 token、服务费用、网络费用一起核算；不预设最低价或补贴模式。

### 25.2 产品档位与系统规格分离

**[REQ-043]** 产品档位 MUST 与 Profile、Role、Domain、Capability 分离；硬件性能和售价可以分档，但任何标称合规的设备都必须满足对应规格与安全基线。

| 参考产品档位 | 目标工作负载 | RAM 候选 | 本地持久存储候选 | CPU 候选 |
|---|---|---:|---:|---|
| PAD Essential（入门高性价比） | 消息、日程、轻量脚本、单任务为主 | 4–6 GB | 64–128 GB | 成熟低功耗 ARM64，具备 MMU |
| PAD Standard（主推） | Python/表格/PDF、常用事务、多任务 | 8 GB | 256 GB | 成熟 6–8 核 ARM64，注重单核和能效 |
| PAD Pro（高体验） | 多 Harness/浏览器、复杂文档、本地轻量模型 | 12–16 GB | 512 GB 或以上 | 更强 CPU、内存带宽与持续散热 |
| Home/Workstation | 家庭共享存储、长任务、专业计算 | 按负载扩展 | SSD/NAS 按需求扩展 | ARM64/x86_64，GPU 可选 |

数值是待实测的参考档，而不是 Full 的规范下限或最终 BOM；Essential 只有通过完整 Full 核心 CTS 和相应产品基线才可使用 Full 标识。Profile/Role/Domain/Capability 继续正交；产品档位不能替代安全证据和实际特性声明。8 GB/256 GB 是首选验证点，不把所有用户强制绑定此配置。计算或存储不足可委托授权设备，也必须支持无其他设备时的本地基础事务。

| 硬件特性 | 优先级 / 决策 |
|---|---|
| 可自主签名启动、长期可维护 BSP、Linux 驱动、电源管理 | 选型硬门槛；先证实可启动和休眠，再比较跑分 |
| CPU、RAM、存储持久化、硬件信任根、MMU、受保护密钥 | 生产级 Full 核心；按 workload 与安全配置验证 |
| 网络（Wi-Fi、可选蜂窝、BLE）、RTC、低功耗事件唤醒 | 高优先级；通信中断必须可恢复；蜂窝不是所有 Full 节点必需 |
| 屏幕、麦克风、摄像头、音频、触控、物理停止/隐私开关 | 助理机产品基线按形态定义；可信确认必须可用，摄像头和屏幕不是所有 Full 的必需硬件 |
| NPU/GPU/高刷/高清视频/高性能游戏 | 初期不以此为竞争重点；SoC 集成部件可保留；后续按需扩展 |
| Always-on MCU/DSP | 优先复用 SoC 现有模块；独立 MCU 可选。只做获授权的唤醒/监听/控制，不能保管用户全量数据 |

**[REQ-044]** 生产级设备 MUST 验证可维护启动链、硬件安全、实际休眠/唤醒、关键驱动及更新路径；后台任务不得依赖永久运行的模型或未经验证的低功耗网络唤醒。

生产设备的安全根、启动链、更新支持期限、驱动可维护性与功耗纳入供应商验收；不开启 Secure Boot 的实验板不能宣称生产级。开发阶段允许用户自主刷写，重新锁定时支持经确认的用户/组织信任根、隔离密钥和清晰的信任状态。解锁/重锁不得悄悄保留不兼容安全状态；恢复流程必须说明数据擦除和风险。AP 休眠不保证所有网络连接在线：定时、低功耗设备事件、受信中继、授权远端执行是不同唤醒路径，断网时仅保证本地能力。原 5000 mAh / 3.85 V、2–3 天续航仅为原型目标：19.25 Wh 标称电量对应平均约 267–401 mW，实际需扣除转换和剩余电量。基于实测事务脚本而非跑分宣传。

### 25.3 存储为事务状态而不是娱乐内容设计

**[REQ-045]** 关键授权、交易和生命周期 journal MUST 在确认前持久化；存储配额、恢复空间、加密、故障恢复和用户资产分层必须明确，容量不足不得破坏关键状态。

单块成熟 UFS（或经过验证的 eMMC）+ 逻辑隔离是移动终端初始方案，不强制两块大容量 Flash；安全元件管理密钥，MCU 自有 Flash 保存最小固件和唤醒计划。固定系统恢复分区与 A/B 镜像、加密用户数据区、版本化包内容仓、每任务临时区、预留恢复/日志空间。Home/专业节点可用 NVMe/NAS。microSD、USB、远程存储可扩展非核心资源；不把不可用的外接盘设为唯一授权数据库。优先评估随机 IO、寿命、掉电持久化、温度、错误率和健康告警。

| 数据类别 | 示例 | 持久性与淘汰 |
|---|---|---|
| D0 关键控制状态 | identity、epoch、grant、已提交交易/outbox、卸载日志 | 先持久化后确认；不可为缓存腾空间而丢弃；失败时 fail closed |
| D1 任务状态 | checkpoint、事件游标、运行预算 | 关键步骤提交；可恢复、按政策保留 |
| D2 用户资产 | 记忆原文、文档、聊天、报告 | 归用户/域，端到端备份可选；用户可导出/删除，非组件私产 |
| D3 派生数据 | 搜索索引、embedding、缩略图 | 标注源版本，可重建，可回收 |
| D4 临时数据 | 运行缓存、下载、沙箱临时文件 | 按配额/TTL 清理，执行中不得破坏必要状态 |

D0–D4 为本节持久性类别，不等同 §18 敏感度。采用 SQLite WAL/可靠同步候选实现，但数据库承诺受实际 Flash/文件系统语义约束。执行有副作用事务前预留日志空间；磁盘不足时先清理 D3/D4，暂停新事务而非删除 D0。验证随机掉电、存储满、升级失败、索引损坏、恢复/删除传播。内容寻址与去重仅在授权边界内做，避免跨域内容存在性泄漏。热存储在终端，温存储在个人 PC/Home，冷存储在 NAS/用户选择的端到端加密备份；用资源引用与授权查询，不强制全量复制。同步不是备份，关键资产需要版本化恢复演练。

### 25.4 事务衡量标准

PTB（PAOS Transaction Benchmark）按真实事务组合测量：轻量日程/消息、10 万行表格、普通 PDF/OCR、文件整理、联网服务、长时间等待事件、换机/断电恢复。分别记录本地执行时间、模型与网络等待、CPU 秒、峰值 RSS、写入量、Wh、token 与实际费用、用户干预次数、成功且无错误副作用率。比较不同档位在同等正确性、权限与工作负载下的成本和体验；指标门槛待设备样机与用户研究冻结。关键控制与紧急停止必须在压力负载下保持可用。


<a id="s26"></a>
## 26. 最小核心、组件标准、安装与卸载

### 26.1 三种要求不是三种不可变软件

| 级别 | 定义 | 生命周期规则 |
|---|---|---|
| MUST（系统规格必须能力） | Profile 所需功能/契约，例如身份、授权、可信更新和任务状态 | 可用兼容实现原子替换；不可删除最后一个可用实现而破坏规格或恢复能力 |
| SHOULD（参考发行版/产品推荐） | 默认 Harness、轻量 GUI、通信或 Python，可针对 PAD 产品配置设为交付要求 | 默认安装可卸载；用户可以回退到较小产品功能集，界面清楚说明影响 |
| MAY（可选） | Browser、向量索引、本地 LLM、专业组件 | 可独立安装、停用、更新、卸载、重装；按需授权 |
| MUST NOT（禁止行为） | 未授权执行、静默扩大权限、绕过沙箱、伪造安全能力 | 不能借助可选模块、开发模式、商店切换而解除 |

**[REQ-046]** 每项平台及产品功能 MUST 分类为 MUST/SHOULD/MAY/MUST NOT 或明确的条件性 MUST；预装、必须提供接口、必须具备功能和具体实现不可混淆。

必须接口不等于必须实现某个品牌/语言/数据库/商店，也不等于默认预装。Full 必须提供安全执行及组件管理接口和至少可用的确定性核心事务路径；具体 Harness、模型、解释器和第三方服务可卸载或更换。助理机出厂产品必须有可用交互与 Agent 参考实现，但用户可以卸载它并选择替代，或明确接受停用智能功能后仅保留基础 Core。一个 Profile 的能力必需性与产品 SKU、用户安装状态分别记录。条件性必须：如启用摄像头必须有权限控制；启用远程模型必须有出口授权；启用第三方代码必须有实际隔离与预算；启用付费服务必须有价格与交易确认。Micro 若不支持动态组件，只提供受控固件更新/功能禁用/设备解绑，不承诺删除固件内部任意模块。

### 26.2 Component Manager 与统一清单

**[REQ-047]** 组件 MUST 区分发布产物和部署实例；声明依赖、版本、ABI、提供/要求特性、权限、资源、签名与许可证；安装不赋予业务权限。

Component Manager 拥有部署记录和依赖图；Capability Manager 拥有已发布能力；Runtime Manager 拥有执行实例；Authority 拥有授权；Resource Manager 拥有用户资产。组件发行包 `package`（内容与发布者不变）与 `deployment`（节点、域/授权、状态、活动版本、引用、安装操作日志）分离。发布包也能是无代码的远程适配器或固件；同一包可部署多次，不能混用其身份/授权。新组件清单参见 `schemas/paos-components.schema.json`；它补充 core DTO，而不是重写已有 package 记录。

| 组件类型 | 示例 | 信任与运行方式 |
|---|---|---|
| core_provider | 存储/平台后端、系统可信服务实现 | TCB 特殊发布轨道；严格审查、维护模式、A/B 与状态迁移 |
| runtime | Python、WASM、Node、浏览器 | 受验证宿主、受限进程、按任务隔离 |
| harness / model_adapter / skill | Agent 引擎、模型连接器、工作流 | 新身份；独立业务授权，不能改安全政策 |
| capability / service_adapter | 文档处理、API 服务 | 本地/远程执行；授权绑定提供者、版本、域 |
| experience / communication | UI、邮件、消息服务 | 受控 UI、会话、数据权限及可信确认 |
| device_adapter / firmware | 传感器、协议端口 | 设备兼容与信任证据；硬件安全联锁 |
| store / index / storage_provider | 软件分发、检索、备份 | 可替换；存储受数据归属、加密和导出约束 |

清单必须含 `component_id`、版本、发布者、产物摘要、类型、目标 Profile/架构/ABI、`provides/requires`、依赖范围及固定解析结果、权限请求、CPU/RAM/磁盘需求、安全特性、签名/SBOM/许可证引用、数据迁移版本、撤销与卸载钩子声明。Manifest 声明是输入，不是授权或可信证明。动态执行卸载/安装钩子按普通不可信代码隔离，Core 不以 root 运行社区包的任意脚本。首次安装、首次业务授权与启用分开。运行中绑定具体产物摘要和 deployment ID，不允许同名替换劫持旧授权。

### 26.3 安装与升级事务

**[REQ-048]** 组件安装与更新 MUST 经过计划、验证、暂存、原子激活、失败恢复；版本和依赖固定，扩权重新批准，回滚不得恢复失效授权。

安装流程：发现候选（本地、社区商店、直连仓库）→解析依赖和平台匹配→展示安装/权限/价格/磁盘计划→用户或已授权规则批准→下载并核对可信元数据、签名、摘要、版本和撤销→暂存→受限自检→原子注册版本→默认未授权→显式启用及授予所需业务权限。依赖图必须无环或有明确支持的可验证循环方案；初版拒绝循环，版本冲突返回 `DEPENDENCY_CONFLICT`；不同域/ABI 可隔离并存。记录下载缓存和共享依赖引用计数，崩溃恢复只重放未完成部署日志，不向用户宣称未知操作已成功。

升级使用先暂存/验证/迁移再激活的过程；运行任务固定原版本，安全更新可强制隔离旧版并迁移或暂停。兼容性变化须重新规划任务；新权限须重新授权。回滚不得恢复已撤销的 Grant、密钥、身份或旧 policy epoch；已知撤销版本不允许重新启用，数据格式不向后兼容时从已验证快照恢复并保留后续事务。Core provider 替换须有兼容的备用/恢复路径，不走普通不可信组件的安装权限。

### 26.4 卸载必须是一等系统操作

**[REQ-049]** 所有动态可选组件 MUST 支持用户可见的停用和卸载。卸载须拒绝新调用、处理依赖及未决任务、撤销部署授权、终止运行、回收无引用产物；默认保留用户数据和关键审计。

用户可列出所有安装项（含预装、依赖、存储占用、权限、任务引用和来源），发起 `component.plan_remove` 预览影响并选择停用、卸载、清理孤儿依赖或导出后删除用户数据。卸载流程如下：

```text
plan_remove -> check required providers/dependents/active runs
 -> choose substitute | drain | migrate | cancel safe work | block
 -> durable removal intent -> deny new starts + unpublish capability
 -> reconcile pending effects + close subscriptions/leases/sessions
 -> revoke component-scoped grants/credentials -> terminate isolated processes
 -> detach deployment -> decrement dependency references
 -> delete unreferenced executable/cache/sandbox data -> removal receipt
```

运行任务、定时任务和未完成交易不允许静默消失。对于未知外部结果，保留独立于组件的 journal 和查询能力，不能为卸载而标记成功/取消。若无法安全清理，进入 `blocked` 并说明原因；安全事件允许立即隔离组件且保留对账数据。普通用户移除一个域的部署不能删除其他域仍引用的共享代码或资产。卸载不可逆数据删除必须有独立确认；默认保留用户资源、记忆、报告、授权历史、必要交易/审计记录，剥离活跃权限，供新组件在重新授权后访问。清理缓存和组件私有临时数据不等于删除用户资产。软件卸载≠取消服务订阅≠撤销外部账号≠设备解绑≠删除全部历史，必须提供独立流程及外部结果回执。

**[REQ-050]** 卸载 MUST 可审计且可恢复；不得删除最后一个必需提供者、误删其他域的共享依赖或掩盖未知外部效果。重装使用新部署身份及新授权。订阅取消、数据删除、设备解绑必须独立。

停用与卸载不同：停用立即阻止新调用并撤回或冻结部署作用域授权，保留可重新启用的产物与配置；重新启用仍需按当前策略重新验证及授权。

部署状态：`staged -> installed_disabled -> active -> draining -> disabled -> removing -> removed`。故障可进 `quarantined` 或 `blocked`，恢复必须重验签名、依赖和权限。`removed` 为该 deployment 终态；重装创建新 ID/新身份，不自动复用历史权限。系统崩溃后以部署 journal 恢复，禁止在卸载开始后通过旧注册表发现/启动。是否已取消正在执行的外部操作必须由执行者/服务商确认。组件仍需必要资源但用户要求卸载时，阻塞/替换/停止依赖三选一并解释；最后一个 MUST 提供者无法直接卸载，用户可以换成合规实现或明确降级到另一个合法 Profile，但不能欺骗 CTS。卸载后磁盘实际释放量应可见；共享依赖可能仍被保留。

### 26.5 必须项/可选项与商店解耦

Component Manager 的候选 API：`component.list`, `component.resolve`, `component.plan_install`, `component.install`, `component.enable`, `component.disable`, `component.plan_remove`, `component.remove`, `component.update`, `component.rollback`, `component.gc`, `component.status`。底层 `package.*` 管理产物和校验，不允许绕过 deployment 生命周期。允许多商店、用户配置签名源、局域网仓库、离线签名包和源码自构建；不能以没有官方账号作为本地运行或卸载的阻碍。详细规范在 §29。


<a id="s27"></a>
## 27. 本地代码执行、资源预算与分布式计算

**[REQ-051]** Full MUST 提供安全代码执行管理接口和确定性执行路径；具体 Python/JS/WASM 等运行时可选且可卸载，依赖经受控安装验证，不直接以宿主特权执行生成代码。

按第 42 章选出的模型可负责理解、规划与代码生成，本地 CPU 仍执行 Python、SQL、文档解析、OCR 等任务。专业计算由授权 Edge/PC/Home/云节点执行。不能以“在线模型”推导手机不需要通用算力。Full 必须提供 compute 接口、可取消任务预算、隔离与可信状态提交；CPython、Shell、Node.js、WASM、Browser、JVM 等具体实现按需安装/卸载。可将 Python 作为 Standard 出厂推荐而非规范强制依赖。Python 的 venv 是依赖隔离而非安全沙箱；建议 Linux/glibc ARM64 参考运行环境以获得常见原生扩展兼容性，ABI/架构、Python 版本和 wheel 标签需匹配。禁止未经验证的自动 `pip install` 或以系统 root 构建第三方包；缺包时走受控 Package Manager，锁定依赖及产物摘要，必要时在独立低权限构建节点生成产物。

```text
LLM code proposal -> Harness -> compute.submit -> authorization + placement
 -> resolve approved runtime/dependencies -> prepare isolated input snapshot
 -> journal job + start restricted runner -> monitor -> validate outputs
 -> commit approved resources -> return job receipt (not just stdout)
```

**[REQ-052]** 计算执行端 MUST 强制 CPU、内存、期限、磁盘、进程和网络预算，限制输入/输出与凭据访问，保留安全核心资源并在超限时安全终止。

Compute Manager 根据 runtime/ABI、验证过的安全特性、数据域/出口政策、CPU/RAM/磁盘/网络、温度、电量、期限、费用、任务风险选择节点。先估算再执行中监控，不能静态判断任意脚本复杂度或保证结束。Linux 参考：独立低权限 UID、mount/network namespaces、cgroups v2（CPU、内存、PID）、seccomp、MAC/LSM（按配置）、无宿主密钥/容器控制 socket、受控文件描述符、只读运行时/输入与有配额输出目录。限内存、CPU 时间、wall-clock、PID、磁盘、网络、输出大小、并发与总模型费用；不能让脚本抢占权威/安全控制的保留资源。限制必须由实际执行端强制执行，不能依赖 Harness 善意。超限停止进程树、记录原因、保护未决效果；进程终止不等于外部交易撤销。高风险操作仅经 Broker 调用。

| 普通任务初始参考预算（可调） | 数值/策略 |
|---|---|
| CPU | 2 核等效配额；CPU 时间与墙钟分开限制；`cpu_quota_millis=1000` 为一个逻辑 CPU 等效配额 |
| RAM | 512 MiB；库/文档较大时重新估算 |
| wall-clock | 60 s，长任务明确批准/计划 |
| 临时输出 | 1 GiB，限制 stdout 与文件数 |
| 子进程 | 16，禁止宿主特权；网络默认关闭 |
| 授权 | 指定输入引用、输出目录和目标域，模型远程读取另行授权 |

**[REQ-053]** 分布式计算 MUST 验证节点、运行时、数据归属、出口及费用授权；沿用 Task/Run/Grant/Checkpoint，结果未知不得盲目迁移或重试。

跨节点计算使用现有 Task/Run/Invocation/Grant/Checkpoint，而不是另一套任务主权。优先本地或用户配置的可信节点；远程运行需明确数据传输和费用授权，最少数据、加密传输、独立执行身份、限制返回资源、完整日志。不得在未授权云节点自动运行。无可用节点时返回 `UNAVAILABLE`、缩小任务或请求确认，不承诺透明迁移任意运行中的 Python 进程；只有可移植检查点/确定性重跑且副作用已核对才恢复。示例 `examples/component-fixture.json` 提供 Python 部署、受限 Excel 作业与模拟卸载计划（全部虚构）。

候选计算 API：`compute.submit`, `compute.status`, `compute.cancel`, `compute.logs`, `compute.artifacts`, `compute.estimate`, `compute.placement`。统一返回 job/run/invocation ID、预算、执行节点和状态；对输出做格式、大小和授权验证后才进入 Resource Store。Runtime 卸载可触发作业重新规划，原始作业记录仍可审计。无模型/断网时继续预授权确定性脚本、任务和通信队列，不将模型 API 作为本地基础系统启动依赖。


<a id="s28"></a>
## 28. AI 原生通信、基础软件与过渡生态

### 28.1 重新做软件，而不是只给旧软件加对话框

**[REQ-054]** 基础软件 MUST 提供开放能力接口及必要手动交互；首发优先事务通信与文档，主终端替代主张以基础软件和实际硬件服务验收为条件。

PAOS 的应用基本单位仍是 capability + task + resource；具有视觉、社交或即时互动需求的软件可以拥有稳定专用 UI。通信、联系人、日历、文件、通知、文档、支付入口等基础体验必须由开放接口和可替换实现支撑。助理机第一阶段优先邮件、消息、通知、日程及任务中心，蜂窝电话/SMS 视产品和网络合规能力支持；在第二阶段主终端宣称前必须验证所承诺的电话、紧急通信、无障碍、账户恢复、支付等实际能力。不能用 Agent 生成的对话界面取代所有手动可控操作。

| 基础软件 | 原生能力示例 | 早期交付与扩展 |
|---|---|---|
| 通信 | contact.resolve, message.send, message.read, call.start, call.answer | 邮件/开放协议消息参考客户端；后续蜂窝/更多社区端口 |
| 日历与联系人 | calendar.query, calendar.propose, contact.share | 本地数据及开放同步适配，支持手动编辑 |
| 任务/通知 | task.status, interaction.notify, notification.ack | 事务中心、待确认、紧急通道与勿扰设置 |
| 文件/文档 | resource.read, document.parse, document.export | 基础阅读、编辑、扫描，社区专业包 |
| 网络/浏览器 | network.request, browser.session | API 优先，受控兼容网页；非任意会话劫持 |
| 支付/出行 | transaction.quote/approve/submit/status | 模拟优先；后续合规提供商、手动确认及对账 |

### 28.2 通信层架构与身份边界

**[REQ-055]** 通信 MUST 区分账户、联系人、域、消息来源、草稿、发送和回执；Agent 读取、发送、附件、身份及外发权限分别授权，防滥用与送达状态必须可见。

Communication 是可选组件族及标准化能力，不属于最小 TCB；生产 PAD 可将某个可替换通信实现列为产品交付基线。统一消息对象包含 account/provider、conversation、sender/recipient、message_id、thread、时间、类型、附件 resource 引用、E2EE 标志/验证状态、送达回执、来源（human/agent/automation）、可见域、消息内容访问策略。账号由独立服务凭据代理管理，个人 PAOS identity 不是自动等同第三方账号身份；联系人映射需明确验证。人类可直接发消息、接电话、静音、拉黑、查看送达；Agent 可提议摘要、草稿、预约及经授权发送，但不能伪装成用户本人获得新权限。确认显示真实收件人、内容、附件、账号和费用，首次/高风险联系人按策略确认；防垃圾、频控、举报、阻止陌生人、反自动滥用为通信服务责任与本地策略共同实现。OTP/认证码、登录会话、高敏内容默认不提供给非授权模型/Harness。

收件事件 → 可信账号适配 → 去重/验来源 → 域内消息存储 → 本地通知策略 → 可选 Agent 摘要/草稿 → 用户或预授权规则批准 → outbox → 发送 → 回执/对账。用户消息与 Agent 草稿区分，草稿不等于已发送；发送状态区分 queued/sent/provider_confirmed/delivered/read（仅提供方支持时）/failed/outcome_unknown。断网排队、网络恢复查询并谨慎重试；多端已读状态可以合并，但消息发送与权限撤销使用明确权威和幂等/对账。家庭群聊不是全量 Family Memory，消息只在被授权会话/域可见。跨个人、家庭、工作域的联系方式与附件按 §15 隔离。

**[REQ-056]** 通信 MUST 如实表示加密属性、端点与第三方处理；不得默默向模型/桥接暴露明文或声称普遍支持电话、SMS 或紧急呼叫。

加密优先复用经审查的成熟实现。Matrix 可作为开放联邦消息参考（具体协议和 SDK 待 ADR）；MLS RFC 9420 是候选群组密钥建立标准，不是完整消息产品或 Matrix 的必需实现。邮件、SMS、普通电话及某些桥接不天然具备端到端加密，UI 必须明确展示真实安全属性。E2EE 解密发生在经过授权的端点；给云 LLM 提供内容、桥接明文、加入 Agent 端点、备份恢复群组密钥均需要明确的数据权限与用户/会话策略，不能声称原安全属性不变。电话/短信依赖 modem、运营商/IMS、区域认证、SIM/eSIM 与紧急服务测试；原型不宣称紧急呼叫可用。用户手动拨打紧急服务不应依赖 LLM；若设备不提供该能力必须清晰标识。

### 28.3 新生态与现有世界的连接

**[REQ-057]** 第三方服务接入 MUST 尊重正式授权接口、身份验证和协议边界；原生生态与可选兼容/迁移路径分离，不依赖某个封闭 App 作为核心。

采用开放协议、正式授权 API 和合作伙伴适配器；对暂未开放接口的服务，提供可选隔离浏览器、手动跳转、标准导入导出或用户既有设备的授权委托。不得假定微信、iMessage、银行或任意 Android/iOS 软件可以接入；不得绕过服务商身份验证、访问控制或协议限制。兼容层可作为后续可选组件（包括符合许可的 Android 容器/远程现有设备能力），不是 PAOS 的主应用抽象，不进入 Core 信任边界。接口缺失时明确返回不支持。通过原生能力标准重新构建通信、办公、出行和支付的用户体验，与旧软件共存迁移。是否投入某项原生实现由用户需求、开放性、网络效应、维护成本与合规风险共同决定。


<a id="s29"></a>
## 29. 开放社区、开放标准、兼容认证和商业生态

### 29.1 开放性是系统约束

**[REQ-058]** 规范、SDK、参考 Core/平台实现、CTS、关键构建工具和导出格式 MUST 开放并采用明确许可；允许社区实现、移植、fork、自建服务与商店，不强制官方硬件或账号。

PAOS 必须开放规范、SDK、参考 Core/平台实现、兼容性测试、数据导出格式和关键构建工具的源码，使任何开发者可以审查、构建、移植、修改和实现兼容组件；通过明确开放许可证授予相应权利，非仅允许浏览源码。允许社区维护发行版/硬件端口、自建服务、商店、中继和模型连接器；不能以独占签名服务或必须购买官方硬件阻止兼容实现。品牌使用/生产认证可独立治理，不能与开放协议的使用权混同。用户数据、私钥、实际凭据、第三方专有驱动或商业服务实现不因开放标准自动公开。闭源可选组件可存在，但不能形成不可替换的核心锁定。

[ADR-020](../adr/ADR-020-publication-license.md) 记录适用范围内的原创仓库材料采用 Apache-2.0。第三方依赖保留各自条款。使用 SPDX 或 CycloneDX 清单记录版本、许可和再分发义务。硬件权利按第 37 章另行评审。硬件、专业服务、企业支持、可选托管和透明的市场费用可以支持维护工作。

**[REQ-059]** 社区 MUST 具有公开提案、版本治理、贡献与安全审查、漏洞报告和可持续发布流程；许可证、发布信任及治理决定有明确所有者并记录。

社区治理建议：公开 RFC/PEP 风格提案与 ADR；规范、实现、SDK、CTS 分别维护；重大协议变更公开评审并给迁移期；命名空间及版本注册规则公开，允许社区/厂商私有命名空间；维护者负责合并权限、利益冲突披露、代码评审，未来可考虑独立基金会/技术委员会。核心安全、密码与升级变更需要额外审核、签名发布与复现实测。公开 issue/roadmap、contributing、行为准则、安全漏洞私密报告与协调披露渠道、长期支持计划。社区代码可由 AI 生成，但不免除作者责任、许可证检查、测试及安全评审。发布密钥与维护权限分离，最小访问与多方审查；安全事件可撤销发布者/产物并保留用户数据与替代路径。不能让外部商店自行给组件授予系统特权。

### 29.2 生态的三条并行路径

| 路径 | 社区/合作方职责 | PAOS 团队职责 |
|---|---|---|
| 原生基础软件 | 通信、文档、日历、UI、语言与无障碍 | 定义协议、参考实现、稳定 SDK 和安全边界 |
| 硬件与运行时 | Linux/RTOS 端口、传感器、Python/JS/WASM、驱动 | Profile/KAL/HAL/RAL/TAL/SAL、硬件兼容矩阵和测试向量 |
| 商业能力服务 | 交通、购物、支付、办公、行业服务、模型 | 公开能力合同、市场可替换、交易与授权规范 |

**[REQ-060]** 兼容规范和 CTS MUST 区分必需与已声明可选项、平台及安全特性；所有分发来源遵守同一验证、授权和撤销规则，认证与开放实现权分离。

兼容性体系借鉴 Android CDD/CTS 的可预测 API 行为，但 PAOS 的测试覆盖不同内核、规格和扩展：`PAOS Compatibility Definition (PCD)` 定义 MUST/SHOULD/MAY 和产品基线；`PAOS CTS` 对 Profile 必需项及已声明可选项执行公共测试；安全证据和硬件认证额外验证，不把一次自测当成生产认证。组件需要针对声明的架构、ABI、特性、SDK 版本提供可复现测试。允许第三方实现公开兼容标准，不保证所有实现达到相同安全等级；拒绝虚假 capability/feature 声明。社区商店、官方商店、直装均遵循可信元数据、签名、依赖、许可证和安全验证；参考 TUF 的版本、过期、回滚/冻结防护设计，签名不是安全保证。用户可以选择受信发布源；生产策略不接受自动降级验证。市场可盈利但不必参与所有本地调用；不得把排序、付费或订阅权益当成 Grant。

### 29.3 生态冷启动

P0：公开 SDK/示例、开发板和模拟器、CLI/运行环境、可复现入门项目（温度传感、Excel、邮件/日历 mock、第三方 Harness）；提供贡献任务和 CI 测试向量。P1：开源基础通信与文档 UI、组件商店与直装、多个独立发布者、跨内核 CTS；邀请社区实现第二套 provider/harness。P2：与服务方和 OEM 对接规范，生产合规与安全审计，稳定 API 和版本支持；建立不依赖单一维护者的发布、漏洞修复和兼容性治理。生态网络效应与服务商意愿是核心商业风险，不假定技术规范发布即可获得用户或开发者。


<a id="s30"></a>
## 30. v0.2 整体交付策略、风险与研发优先级

**[REQ-061]** 路线图 MUST 区分平台合规性与产品成熟度。分阶段验证个人助理机、主终端和通用平台。移动产品的验收条件 MUST NOT 阻碍无关硬件的移植。首发范围 MUST NOT 永久限制生态。

| 产品 Gate（在 §22 技术 Gate 之上） | 退出条件 |
|---|---|
| V0 规范/核心 | 冻结权限、生命周期、对象/IDL；最小 Core、CLI、掉电/资源满测试；无 LLM 也可执行确定性事务 |
| V1 助理机原型 | Linux 独立镜像，至少两个 Harness 适配，Python 可安装/卸载/重装，Micro 双内核 CTS，单设备与家庭共享；在线 API 与断网体验 |
| V2 助理机产品 | 真实硬件 BSP、生产安全链和更新、功耗/脚本/存储 PTB、开放开发者工具、基础通信/文档、成本与售后验证；与现有手机共存 |
| V3 主终端候选 | 通信与日历等基础软件成熟、地区蜂窝/紧急通信测试（若宣称支持）、支付/出行/身份服务合规、可访问性、数据迁移与用户留存 |
| V4 通用开放平台 | 多家硬件厂商与社区发行版、服务覆盖及长期安全维护。移动产品若主张替代主力手机，须提供日常使用实证。 |

V0–V4 评估产品成熟度，G0–G7 追踪工程证据。替代主力手机的条件仅用于评价该项移动产品主张。桌面、服务器和嵌入式移植各自遵循适用要求。未承诺交付日期或市场份额。

**[REQ-062]** 关键设计与产品风险 MUST 有可测的退出条件；以事务正确性、成本、能耗、资源和用户体验验证性价比，所有数据注明环境和样本。

| 主要风险 | 早期验证/退出条件 |
|---|---|
| 手机 BSP/电源/基带封闭 | 先选可启动可维护板卡；真实休眠与唤醒、硬件驱动和生产签名测试；必要时先非蜂窝助理机 |
| 本地脚本性能与内存不足 | PTB 同任务对比档位；保留 Core 资源；允许远程委托且不把高端体验当作核心功能门槛 |
| 动态扩展破坏稳定性 | 依赖/版本锁定、安装卸载故障注入、未决事务恢复、默认拒绝；核心替换走独立路径 |
| 在线 API 价格/延迟/故障 | 多模型、按需请求、预算及出口控制；确定性任务、缓存和离线退化；非承诺所有 AI 功能断网可用 |
| 通信生态网络效应 | 先做好可互操作的通信和文档；公开 SDK；合作与桥接依赖第三方许可，缺能力明确展示 |
| 供应链及社区安全 | 公开审查、签名、SBOM、可复现构建目标、隔离、撤销与替代；第三方权限不受商店影响 |
| 用户主权与备份 | 域隔离、独立设备密钥、导出/恢复测试、卸载保留资产；权威撤销不靠 CRDT 合并 |
| 商业成本和可持续性 | 测量硬件与长期 API/服务费用、真实任务价值、可靠性、用户留存；付费选项不阻断本地核心 |

### 新增 ADR（待批准）

| ADR | 内容 | 状态 |
|---|---|---|
| ADR-015 | 助理机切入、移动产品目标、产品档位与 Profile 分离 | proposed |
| ADR-016 | 组件包与部署分离、安装/卸载 journal、依赖/替换策略 | proposed；需冻结 IDL |
| ADR-017 | Python/Linux ARM64/glibc 候选、隔离和 Compute placement | proposed；需基准与安全测试 |
| ADR-018 | PAD 硬件门槛、低功耗事件路径、存储保留策略 | proposed；需 BSP/原型 |
| ADR-019 | 原生通信、E2EE/开放协议、蜂窝及第三方互操作 | open；需选协议与合规验证 |
| ADR-020 | 仓库许可与公开开发预览 | 原创仓库材料的许可已获批准。社区治理、签名根、品牌和兼容性计划另行决策。 |

**[REQ-063]** 规范、双语正文、机器契约与验收测试 MUST 同步版本化；静态校验不得冒充已完成系统、实机、安全或商业验证。未冻结决策保留 ADR。

v0.2 保留 v0.1 的 16 类核心记录 Schema（0.1），新增独立组件/部署/计算/通信示例 schema 0.2，并增加 API 目录、产品档位及生命周期合同。`schema_version` 与架构版本分别演进，旧核心记录的形状仍可读；旧设备不能仅凭 v0.1 特性声明就标记通过 v0.2 Profile。包中的 JSON 是设计级数据契约，不是已实现 RPC、权限执行、密码协议或系统。迁移时以新运行规格验证节点，缺少特性明确报错，不凭字段自动补安全证据。验收案例全部 `not_run`，静态验证仅检查结构、引用、需求和示例。详细 API 参数、授权矩阵、平台 CTS 实现、密码评审、组件存储崩溃恢复、通信服务协议、BOM、实机功耗与商业验证仍需研发。未获得真实测试证据前不得宣称生产就绪。

### 新增技术参考（设计借鉴，非既有集成）

- Android Compatibility Program: https://source.android.com/docs/compatibility/overview — 兼容性定义和测试，借鉴 OEM 多样性而非绑定 Android。
- Matrix: https://spec.matrix.org/latest/ — 开放通信协议候选。
- RFC 9420: https://www.rfc-editor.org/info/rfc9420/ — 群组密钥建立候选，非完整通信系统。
- The Update Framework: https://theupdateframework.github.io/specification/latest/ — 安全更新元数据、防回滚及冻结设计。
- SPDX: https://spdx.dev/ — 软件物料及许可/供应链信息的开放标准。

以上新增参考于 2026-12-07 核对；具体上游版本在实施 ADR 中固定。

<a id="s31"></a>
## 31. 语言与运行时战略：AI 时代的选型原则

**[REQ-064]** 参考实现 MUST 明确模块的首选语言、可替代实现、信任级别和引入阶段；语言选择属于实现决策，不得成为 PAOS 开放协议的准入限制。

**[REQ-065]** 安全与资源关键模块 MUST 按威胁、目标硬件、运行时开销、生态成熟度和可验证性选型；AI 生成速度、语言流行度或编译成功不得替代安全与正确性证据。

### 31.1 四种战略语言，统一系统语义

PAOS 是多语言、跨内核、分布式操作系统。语言选型应兼顾个人助理机的性价比、低功耗、长期运行和独立移植。优先保证事务正确性、权限安全、可恢复性及本地 CPU 执行能力，娱乐和大型本地模型不是首发硬件重点。

| 语言 | 首选职责 | 约束与取舍 |
|---|---|---|
| Rust | Full/Linux Edge 可信 Core、调度、组件、Broker、IPC、存储 | 原生编译、所有权与类型约束有助于审查；异步、编译时间、unsafe 与 FFI 仍需治理 |
| Python | Reference Harness、Skills、数据/文档、AI 检索和评估 | AI/科学计算生态成熟；解释器、动态依赖、原生扩展占用资源，必须隔离且可卸载 |
| TypeScript | 普通事务 UI、服务适配、第二 Harness、SDK | 类型检查与 Web 生态降低社区门槛；运行时与渲染器占用、运行时输入验证不可忽视 |
| C | Micro SDK、RTOS、厂商驱动和 ABI | 可复用 MCU 生态，控制内存与实时行为；手动内存、并发和边界条件需严格测试 |
| C++ | 复用图形/音视频/专业库 | 不为语言统一重写成熟库；审查 FFI 及依赖 |
| Go | 可选中继、云服务或经过评估的替代服务 | 开发简洁、网络生态成熟；GC、运行时内存与延迟要测，不能简单认为一定比 Rust 慢 |
| SQL / Shell / 声明式配置 | 持久化、构建、部署、受控任务定义 | SQL 参数绑定与迁移测试；Shell 不作为最终授权机制；声明式工作流亦须授权 |

Rust 是官方参考 Core 的默认选型，不是每个语言/硬件实现的规范强制项。安全 Rust 对某些内存安全问题有编译时约束，但不能证明权限策略、加密、状态机或分布式业务正确；unsafe 与 C/C++ 库仍可能引入内存安全问题。Go 的 GC 并不必然导致产品不可用；实际资源和团队维护效率优于 Rust 时，可经 ADR 选择 Go。Python/TypeScript 可胜任大量业务逻辑，但不能因为 AI 写得快就将可替换 Harness 变成权威。

### 31.2 AI Coding Agent 改变的是开发成本，不是物理和安全边界

AI 时代的评价维度应包括代码生成后修复成本、编译器反馈质量、可执行测试、依赖生态、上下文规模、可维护性以及部署后的 CPU/RAM/电量。编译器、静态检查器和独立测试 oracle 是 Agent Loop 的反馈工具，而不是安全认证。Rust 的学习门槛可通过编译反馈、示例与 AI 协作部分降低；不同模型、任务和 Harness 的效果不同，不预设哪种语言的 AI 代码正确率最高。外部仓库活跃度、AI 参与 PR 比例、SWE-bench 之类数据集不能直接推导 PAOS 的语言优劣；§35 建立项目专用评估。当前没有 PAOS 多语言对照实测。

默认用最少的官方维护工具链开始，不因模块矩阵包含候选项而同时引入所有语言；优先复用成熟实现。语言选择以模块信任边界为单位，不以单个函数随意混用。对外能力接口与软件包规范开放，不要求第三方采用相同框架、语言或代码生成器。

<a id="s32"></a>
## 32. 逐模块语言选型与部署边界

**[REQ-066]** 参考 Full/Linux Edge 的权限、任务、组件、资源、持久化等权威行为 MUST 由经审查的可信实现执行；默认 Rust/SQL，其他实现须满足相同 CTS 与安全证据，不得将最终裁决委托给 Harness 或插件。

**[REQ-067]** 智能、模型适配、Skills、检索策略及界面 MUST 可独立替换；Python、TypeScript 或其他可选运行时的缺失与卸载不得破坏核心确定性事务、授权与恢复。

**[REQ-068]** Micro 参考实现 MUST 共享平台协议语义、能力及安全测试向量；C 优先复用成熟厂商 SDK/驱动，不要求运行完整 Core、动态脚本或统一二进制；可替代 Rust/C++ 后端必须通过同一适用 CTS。

**[REQ-069]** 可信授权、凭据、交易与紧急停止的用户界面 MUST 独立于不可信内容和可选 UI 运行时，由可信路径呈现实际操作及绑定确认；普通 WebView 不自动具备该保证。

### 32.1 信任边界与部署单元

参考实现分为可信 Core、受控平台后端、可替换智能与应用组件、独立开发/构建工具。Rust Core 在 Linux 用户态运行，复用内核进程、内存、调度、网络和驱动，不是重写内核。逻辑服务可以最初位于一个审查过的 daemon 内，权限/凭据/网络/执行代理逐步按威胁模型隔离为进程；禁止为了语言互操作而合并所有权限。下面矩阵的信任标签是设计责任，不代表已经实现安全隔离或验证。`trusted` 为承担权威职责的代码；`platform_trusted` 为平台信任边界；`trusted_host` 为经审查的运行时宿主（guest 不可信）；`constrained` 为需限权的服务；`mixed` 必须拆分可信和不可信路径；`external` 不自动拥有本地域权威；`client` 仅是客户端；`build_only` 不应默认预装；`untrusted`/`untrusted_runtime` 在隔离边界内运行。Gate 为建议首次引入阶段，不代表功能完成。

### 32.2 完整模块矩阵

矩阵中的首选和备选是 ADR-022 的提案。每个模块可在对应证据通过后替换，但不可放宽 Core 契约。机器可读版见 `language-matrix.json`。

| 模块 ID / 名称 | 首选语言 | 可替代实现 | 信任 / Gate | 理由 |
|---|---|---|---|---|
| `identity` 身份与设备身份 | Rust | Reviewed equivalent | trusted / G1 | 强类型 ID、认证上下文与独立密钥；复用密码库 |
| `policy` 权限/策略引擎 | Rust | Go after evidence | trusted / G1 | 默认拒绝、确定性校验；无模型参与最终裁决 |
| `domain` 计算域与成员 | Rust + SQL | Reviewed equivalent | trusted / G1 | 成员、归属、跨域授权与原子变更 |
| `capability` 能力注册与发现 | Rust | Go after evidence | trusted / G1 | Schema 校验、版本与权限过滤 |
| `component` 组件与依赖管理 | Rust | Reviewed equivalent | trusted / G1 | 部署身份、依赖 DAG、安装卸载日志、回滚 |
| `task` 任务/运行/调用状态机 | Rust + SQL | Reviewed equivalent | trusted / G1 | 类型化状态、事务提交、故障恢复 |
| `scheduler` 调度与事件总线 | Rust | Go after evidence | trusted / G1 | 单调时钟、背压、有界队列和优先级 |
| `journal` 事务、Outbox 与对账 | Rust + SQL | Reviewed equivalent | trusted / G1/G5 | 先记录意图、幂等与未知结果；外部交易先 mock |
| `storage` 存储管理与配额 | Rust + SQL | Reviewed equivalent | trusted / G1 | 持久化、空间预留、生命周期、断电恢复 |
| `resource` 资源/资产访问 | Rust | Reviewed equivalent | trusted / G1 | 用户资产与组件解耦、最小文件访问 |
| `memory` 权威记忆服务 | Rust + SQL | Reviewed equivalent | trusted / G1/G3 | 源数据、权限、版本和删除；不等于检索算法 |
| `runtime` 进程/沙箱管理 | Rust + OS primitives | C or reviewed equivalent | trusted / G3 | namespace/cgroup/LSM 等按平台强制；不能依靠语言 |
| `compute` 计算资源与放置 | Rust | Reviewed equivalent | trusted / G3/G4 | CPU、RAM、时间、能耗、数据授权、远程委托 |
| `network` 网络与出口控制 | Rust | Reviewed equivalent | trusted / G1/G3 | 控制目标、速率、请求和数据外发 |
| `credential` 凭据代理与安全存储 | Rust + audited platform libs | C via narrow reviewed FFI | trusted / G1/G3 | 只代理使用密钥，不向脚本返回明文 |
| `model_gateway` 模型网关与预算 | Rust | Reviewed equivalent | trusted / G3 | 授权与凭据留在网关，适配器不能扩大出口 |
| `audit` 审计与证据 | Rust + SQL | Reviewed equivalent | trusted / G1 | 防篡改证据、访问限制与敏感信息最小化 |
| `device` 设备管理/配对 | Rust | Reviewed equivalent | trusted / G2 | 配对、版本协商、防重放及撤销 |
| `sync` 同步/租约/备份恢复 | Rust | Go or reviewed equivalent | trusted / G4 | 权威状态不随意合并，区分数据与密钥 |
| `linux_platform` Linux KAL/HAL/RAL/TAL/SAL | Rust + C | Reviewed C++ | platform_trusted / G1/G2 | 复用内核、libc、驱动和硬件安全接口 |
| `micro_sdk` Micro 协议与 SDK | C | Rust no_std / C++ | platform_trusted / G2 | 小内存、厂商 SDK、协议负向测试 |
| `rtos_ports` FreeRTOS/Zephyr 后端 | C | Rust where supported / C++ | platform_trusted / G2 | 适配任务、定时器、ISR 队列、安全特性 |
| `hardware_drivers` 驱动、固件、实时控制 | Existing C/C++ + Rust where supported | Vendor supported languages | platform_trusted / G2/G7 | 先复用 BSP、保持硬件联锁、按平台审查 |
| `harness` 参考 Harness 与 Agent Loop | Python | TypeScript / Rust / other | untrusted / G3 | 快速迭代、AI SDK；仅经 PAOS 受控能力 |
| `context` 上下文/多 Agent/检索策略 | Python / TypeScript | Rust / other | untrusted / G3 | 策略可换，Core 管状态与授权 |
| `model_adapter` 模型格式与厂商适配 | Python / TypeScript | Rust / other | untrusted / G3 | 格式转换；网络和凭据经可信网关 |
| `skills_data` 表格/PDF/科研/自动化 Skills | Python | Rust / C++ / other | untrusted / G3 | 复用科学与文档生态，沙箱执行 |
| `skills_services` 网页/API/业务服务 Skills | TypeScript / Python | Other SDK languages | untrusted / G3 | 现有 Web/API 生态，按权限调用 |
| `workflow` 声明式工作流 | JSON + typed schema | Other approved DSL | untrusted / G3 | 有界、可审计，不直接等同权限 |
| `python_runtime` Python 执行环境 | CPython (reuse) | Compatible reviewed runtimes | untrusted_runtime / G3 | 原生扩展 ABI 与目标架构兼容，独立可卸载 |
| `js_runtime` JS 执行环境 | Node.js candidate | Other compatible runtime | untrusted_runtime / G3 | API 生态、并发 I/O；沙箱与资源限制 |
| `wasm_runtime` WASM 执行环境 | Reviewed existing runtime | WAMR / Wasmtime candidates | trusted_host / G3 | 宿主导入严格授权；特性和 ABI 协商 |
| `browser` 浏览器执行与网页适配 | Existing engine + TypeScript/Python | Other isolated engines | untrusted_runtime / G3 | 仅授权业务，按需安装、隔离及内存限制 |
| `shell` 受控 Shell 与系统脚本 | POSIX shell | Reviewed alternatives | mixed / G0/G6 | 构建脚本与用户沙箱分离，不允许宿主 root |
| `memory_intelligence` 记忆压缩、Embedding、RAG | Python | Rust / TypeScript | untrusted / G3 | 只提建议；原始证据、写入及外发由 Core 裁决 |
| `index` 向量/全文索引 | Rust / existing engine | Python adapters / other | constrained / G3 | 可重建索引，不代替权威存储 |
| `ui` 事务中心/普通 UI/商店 | TypeScript + HTML/CSS | Qt/QML, Slint, Flutter, native | untrusted / G3/G5 | 易开发、可替换，评估 WebView 的真实端侧开销 |
| `trusted_ui` 审批、安全中心、紧急停止 | Rust + reviewed native toolkit | Reviewed native path | trusted / G1/G7 | 可信显示、真实输入、无模型生成审批逻辑 |
| `generative_ui` Generative UI | TypeScript + validated UI schema | Other renderers | untrusted / G3 | 声明式受限组件，无自动授权或任意 JS |
| `communication_state` 消息、联系人与 Outbox | Rust + SQL | Reviewed equivalent | trusted / G5 | 账户/域、草稿/发送/回执分离 |
| `communication_crypto` 消息加密与协议 | Rust + mature SDK | Audited C/C++ libraries | constrained / G5 | 复用协议；E2EE 明文外发另授权 |
| `communication_adapter` 邮件、通信服务适配 | Python / TypeScript | Rust / other | untrusted / G5 | 正式接口与节流，凭据经 Broker |
| `media` 音频、语音、摄像、基础视频 | Existing C/C++/Rust libraries | Hardware SDK | mixed / G5/G7 | 满足事务交互，不追求游戏/高清；物理隐私 |
| `native_graphics` 原生渲染与显示服务 | Existing C/C++ / Rust | Reviewed toolkit | mixed / G6/G7 | 按目标板卡验证图形、内存及功耗 |
| `cloud` 可选中继、商店、同步服务 | Rust / TypeScript | Go / Java after evidence | external / G4/G5 | 不强制云账号，不在云端替代用户权威 |
| `sdk` 公共多语言 SDK | Rust / Python / TypeScript / C | Any conforming binding | client / G0-G3 | 从同一 IDL 生成/验证，客户端无最终权限 |
| `build` 工具链、构建与分发 | Python + Shell + declarative configs | CMake / Cargo / other | build_only / G0/G6 | 可复现构建、独立镜像与签名发布 |
| `cts_eval` CTS、AI 评估及基准 | Python + language-native tests | Other independent test tools | build_only / G0-G7 | 独立测试 oracle 与可复现证据，不是假通过 |

### 32.3 必须能力、默认实现与可卸载运行时

Full 必须能管理组件、确定性任务、受控执行和授权，不要求预装 Python、Node.js、WASM、浏览器、React 或本地模型。PAD Standard 可以将 CPython 和参考 Harness 设为出厂推荐；Essential 通过按需安装、限制并发、授权委托实现性价比；Pro 可配置更多运行时、更快 CPU 和更多 RAM。产品分档不能降低安全门槛。卸载前检查最后必需提供者、依赖、活跃 Run、未决副作用与数据归属；停止新调用，撤销部署授权并释放无引用依赖。用户报告、任务历史、原始记忆与交易回执必须保留（§26）。重装使用新部署身份与授权。不能让可选语言运行时成为系统急停、Core 恢复或授权确认的不可替代依赖。

CPython/Node.js 等原生运行时直接复用，不自造解释器。Full/Linux Edge 候选环境包括 x86_64 与 ARM64 Linux/glibc，x86_64 兼作开发基线。具体 ABI 与版本待冻结。Python wheel 需匹配解释器、ABI、平台标签；第三方 native 扩展可能包含 C/C++/Rust。缺少包时查受信运行时仓库/缓存，选择匹配平台的已验证产物；构建源包在单独受限环境，不允许 LLM 直接以 root 安装。WASM/WASI 适合可移植能力，宿主导入须审查，不能宣称它天然覆盖所有 Python 库、所有内核或所有系统调用。Micro 只运行固定可信固件及声明能力；设备可选择受限解释器，但不能默认执行不可信代码。硬实时 ISR/控制回路、看门狗与联锁不依赖 LLM/Harness。

### 32.4 UI 与原生软件

第一代普通界面优先 TypeScript + HTML/CSS，React 等为可替换参考组件；图形引擎候选为轻量 WebView 或原生工具包，Qt/QML、Slint、Flutter 等在目标硬件测启动、内存、触控响应、能耗后选择。不得将完整 Electron 作为无测量的低功耗默认方案。Generative UI 仅渲染经验证的组件树，不能生成任意脚本或授权按钮语义；可信授权、交易、安全设置和紧急停止使用独立可信路径，可通过外部可信设备确认。日历、消息、文档、服务商店可以按上述开放 SDK 重构，原生 UI 与 AI 事务接口并存。

通信中身份、联系人、消息状态和 outbox 由可信状态服务管理；加密和音视频复用经审查的实现。UI、摘要、草稿、服务适配可用 TypeScript/Python。消息发送、账号凭据、外发和 E2EE 明文处理均需独立授权，LLM 不维护真实送达状态；遵守 §28 的闭源平台、运营商和紧急通信限制。

### 32.5 网络服务与分布式执行

早期云端中继、包索引与开发者服务尽可能复用 Rust/TypeScript；Go、Java 等仅在规模、人才或运行成本证据支持时引入。任何云服务不得成为本地身份和任务的强制生命线。大模型负责代码生成，Compute Manager 负责权限、隔离、资源预算和计算放置；Python/JS 脚本由目标节点解释器执行，专业计算可经授权委托给 PC/Home/Edge。不同架构的运行时必须检查依赖和 checkpoint 可移植性，不能透明搬运任意运行中的进程。

<a id="s33"></a>
## 33. 跨语言契约、SDK 与执行隔离

**[REQ-070]** 跨语言接口 MUST 使用共享的版本化权威数据定义和待冻结的每方法 IDL，生成或验证各 SDK；不得让多个语言绑定各自解释权限、状态、错误、数值或版本语义。

**[REQ-071]** 不可信扩展 MUST 通过受认证 IPC、受限网络协议或经验证的 WASM 宿主接口调用能力；FFI 仅用于明确纳入可信计算基且经审核的边界，不得将任意原生插件加载进权威进程。

**[REQ-072]** 跨语言与跨架构实现 MUST 对整数精度、金额、时间、字节、缺省值、未知扩展、消息上限、取消和错误采用一致契约并执行双向兼容测试；非兼容或未验证能力必须拒绝或明确报告。

### 33.1 单一权威定义

`contract.json` 的 134 个语义方法、核心 schema 0.1 和组件 schema 0.2 保持原有形状；v0.5 不增加 RPC 或改变线协议。JSON Schema 定义数据结构而非完整业务权限。G0 的 WP-002 仍须批准每方法 IDL：请求/响应、调用者认证上下文、domain/target/audience、Grant/风险、资源、版本、输入输出、状态转移、并发与事务边界、错误、限额、截止期、取消、幂等与未知结果。Rust/Python/TypeScript/C SDK 从同一 IDL 生成或通过一致性测试验证；不得从示例 JSON 自动生成真实签名协议。生成代码需要标记源契约版本/生成器版本，CI 检查是否过期；应用层可包装接口，不得偷偷改变语义。

```text
Canonical schema + method IDL (reviewed)
       |             |             |             |
    Rust SDK      Python SDK       TS SDK       C SDK
       |             |             |             |
       +-------- authenticated IPC / transport --+
                             |
                     PAOS trusted Core
                validate -> authorize -> dispatch
```

### 33.2 进程、FFI 和 WASM 边界

| 方式 | 适用 | 要求 |
|---|---|---|
| Unix socket + 有界结构化 RPC | 同节点 Python/TS/Rust Harness、CLI | ADR-007/012 冻结 framing；操作系统验证对端、路径和句柄权限，不能信任请求 body 的 actor |
| 认证加密网络通道 | 多节点、Micro、远程执行 | 协议版本协商、目标绑定、防重放与必要的设备安全证据 |
| C ABI/FFI | 审核过的内核/驱动/密码库、性能关键共享库 | 明确所有权、长度、对齐、生命周期、线程安全、错误和 unwind 规则；审查 unsafe；不将任意插件加载进 Core |
| WASM host imports/WIT | 可选可移植组件 | 冻结支持的 WASI/WIT 版本；最小导入，受限内存/时间/资源；运行时漏洞及宿主接口需测试 |
| 受限子进程 | Python、JS、Shell、原生第三方工具 | 文件/网络/设备/凭据/进程配额由真实沙箱强制；venv 与 npm 依赖隔离不是安全沙箱 |

可信 Core 只接受已认证调用者的结构化请求；授权服务绑定真实 deployment、domain、task、target 和 Grant；验证/裁决与实际执行参数绑定，防止 TOCTOU。第三方进程不得直接打开权威 SQLite 文件或调用凭据存储，不得通过 SDK 获得宿主控制套接字。对端认证、传输 framing、序列化库和密码配置未冻结前，不允许对外暴露 mock CLI。FFI 若跨线程/内存管理边界必须用窄适配器封装，不允许 panic/异常穿越未约定的 ABI；分配与释放约定相同分配器。语言内存安全不是权限隔离，使用 WASM 也不能替代授权。

### 33.3 跨语言数据一致性检查清单（IDL 冻结前提案）

- ID 使用规范化字符串/强类型包装。TypeScript 不能用普通 Number 无损表示超过 2^53-1 的整数；在正式 IDL 中选择无损编码（有界整数或十进制字符串/二进制编码），并与旧 schema 整数形状制定兼容迁移。绝不静默舍入。金额为整数最小货币单位加币种；不用浮点金额。
- UTC 跨节点时间戳与本地单调截止期分离，使用明确单位、精度和时钟不确定度；不可拿另一节点单调时钟直接比较。取消不是回滚；超时后的未知副作用先核对。
- 明确 UTF-8、二进制编码、长度上限、整数溢出、null/缺失/空集合、枚举与未知字段，拒绝重复 JSON key、错误类型及越界输入。需要签名的字段编码、canonicalization 与算法由安全 ADR 冻结。
- 版本协商包含 protocol/schema/runtime ABI/features，未知必需特性拒绝；扩展字段只能按规范处理。C SDK 使用固定宽度类型和显式长度/容量，不能直接把 C struct 内存作为网络包；不依赖字节序、padding 或编译器布局。
- 测试同一向量 Rust↔Python、Rust↔TS、Rust↔C，覆盖双向 round-trip、错误域、非法状态、畸形长度、极值、撤销、取消、超时、重复调用以及 x86_64/ARM64/适用 MCU；客户端超时不能凭空创造成功回执。

以下仅为待冻结 SDK 的调用示意，并不代表现有 Starter Kit 已支持该 RPC：

```python
result = await paos.capability.invoke(capability_id="cap:temperature",
                                      grant_id="grant:temp",
                                      arguments={"unit": "celsius"})
```

```typescript
const result = await paos.capability.invoke({
  capabilityId: "cap:temperature", grantId: "grant:temp",
  arguments: {unit: "celsius"}
});
```

SDK 的命名风格允许不同，但 wire 字段、权限和结果语义完全一致。`grant_id` 不是凭据。真实权限仍由认证通道、Core 和执行端验证。

<a id="s34"></a>
## 34. AI 辅助工程、工具链与开放社区质量门槛

**[REQ-073]** 每个受支持的工具链 MUST 有可复现构建描述、锁定或可审计依赖、版本及目标架构记录、许可证和供应链检查；任何包安装或构建脚本不得越过隔离与授权。

**[REQ-074]** AI 辅助贡献 MUST 通过与人工贡献同等的编译、静态检查、正负测试、代码评审和证据追踪；禁止为使测试通过而削弱安全契约、删除失败用例或伪造测试结果。

**[REQ-075]** Rust unsafe/FFI、C/C++ 内存与并发操作、密码、权限、持久化和外部副作用 MUST 采用额外风险审查与适用动态测试；语言内存安全与静态类型不能替代权限隔离或协议正确性。

### 34.1 语言工具链与质量要求

| 语言/层 | 候选工具 | 最低交付检查 |
|---|---|---|
| Rust | Cargo、rustfmt、Clippy、cargo test | 格式、编译、lint、单元/集成/负向、安全审查；适用时 fuzz/Miri；记录版本、锁文件和目标 triple |
| Python | uv 或标准 venv、Ruff、Pyright、pytest | 锁定依赖与 wheel 哈希，类型和 lint、单元及端到端，隔离安装；不把 venv 当沙箱 |
| TypeScript | pnpm 或批准的等价工具、tsc strict、Vitest | 锁文件、严格类型、lint、外部输入运行时验证、组件与端到端测试 |
| C/C++ | CMake/厂商构建系统、clang-tidy、编译警告、Sanitizers | 宿主模拟 fuzz/ASan/UBSan 适用时运行；真实板卡测试、中断上下文与内存峰值；不能用宿主测试代替实机 |
| SQL | 版本化 migration、SQLite 测试、备份恢复 | 参数化查询，外键、原子提交、掉电/崩溃、磁盘耗尽、升级回滚 |
| Shell | ShellCheck、受控构建执行 | 审查命令、环境变量、路径和权限；脚本不可隐式获得 host root |
| Go（可选） | gofmt、go vet、go test、race detector | 锁定模块与工具链，race/负向测试；测 GC、峰值内存和尾延迟 |
| WASM（可选） | 版本化 WIT、runtime 验证、CTS | 受限 imports、资源耗尽、恶意 guest、ABI 与目标平台验证 |

以上工具为候选，不要求全部立即安装或增加额外设备端依赖。版本冻结由 ADR 与可复现构建确认；开发/CI 依赖和产品运行时依赖分开。每个组件提供可审计 manifest、SBOM、依赖树、构建环境、目标架构、签名/摘要以及安全功能需求。核心依赖减少数量、控制原生边界，发布前审核许可证、漏洞、升级及回滚。依赖安装脚本必须经过授权、隔离和资源控制，不能读取用户凭据。

### 34.2 AI 研发闭环

```text
REQ + ADR + bounded task + fixtures
         -> Agent implementation
         -> compile / typecheck / lint
         -> independent positive / negative tests
         -> review of threat, state and dependencies
         -> real device / fault tests when applicable
         -> evidence + traceability + reviewed PR
```

Codex/其他 Coding Agent 可以承担方案、编码、测试与修复，但维护者必须掌握架构、批准边界、审查变更与验收证据。将任务拆成小型垂直切片，明确修改范围、非目标、失败判据、REQ/CTS 关联。AI 不可修改测试使漏洞消失，不可跳过不可用工具，不可批量生成空模块冒充完成。编译失败、缺少工具链、沙箱测试失败和未冻结协议均记录为 blocked/not_run。安全关键模块先写可独立检查的测试向量，再实现；不能仅用 AI 自己编写的同一逻辑作为唯一 oracle。权限扩大、密码算法、unsafe/FFI、运行时宿主、持久化、真实副作用、可信界面变更必须额外评审，并保留迁移/回滚及真实负向测试。

### 34.3 Monorepo 与开放社区

沿用 Starter Kit 的 Rust workspace、`spec/`、`platform/`、`profiles/`、`components/`、`adapters/`、`sdk/`、`cts/`。新增实现按需归属 `intelligence/python-harness/`、`intelligence/typescript-harness/`、`applications/task-center/`、`applications/messenger/`、`applications/security-center/`、`components/runtimes/`、`sdk/{rust,python,typescript,c}/`、`benchmarks/`。目录是建议边界，不需要预先创建空项目或构建所有工具链。每个组件有独立 manifest、版本、依赖锁和本地开发文档；统一 CI 只运行受影响工具链及公共契约测试。公共 SDK、模板、可复现样例、CTS 让普通 Web/Python/C 开发者能参与，不要求理解全部 Core 或 Rust。开放许可证、专利、命名空间和社区治理仍遵守 ADR-020；本次不授予许可证、不公开仓库。

<a id="s35"></a>
## 35. 语言评估、硬件基准与研发落地

**[REQ-076]** 语言与运行时冻结 MUST 采用可复现、同任务同条件的 AI 辅助开发及目标设备评估，记录模型、Harness、预算、工具链、样本、人工干预、实际测试及资源指标，禁止将外部排行榜作为项目实测。

**[REQ-077]** 候选方案 MUST 先满足功能、安全、恢复、开放兼容和目标设备资源门槛，再比较成本、开发效率与用户体验；变更既有语言基线须有 ADR、证据、迁移及回滚计划。

**[REQ-078]** 研发 MUST 保持既有 G0–G7 与 V0–V4 编号，按需引入语言与运行时；规范、模块语言矩阵、评估计划、双语文档、CI 与实际进度必须同步，未运行测试保持 not_run。

### 35.1 PAOS 专用语言评估计划（全部尚未执行）

`language-evaluation.json` 记录候选任务、试验条件、门槛、指标与空结果集。不是生产 CTS 的替代，也不把公开榜单当本项目数据。选择安全沙箱中的 mock 数据与无副作用任务：

| 任务 | 比较候选 | 固定任务 |
|---|---|---|
| B01 | Rust, Go, Python, TypeScript | 权限默认拒绝、错误域/过期/重放 |
| B02 | Rust, Go, Python, TypeScript | 任务状态机与非法转换、取消 |
| B03 | Rust, Go, TypeScript, Python | 有界并发队列、背压、超时 |
| B04 | Rust, Go, Python, TypeScript | SQLite 事务、并发、崩溃及恢复 |
| B05 | Rust, Go, TypeScript | 本地 IPC、认证上下文、消息限制与重连 |
| B06 | Python, TypeScript, Rust | 固定 Excel/CSV 数据与可验证输出 |
| B07 | Rust, Go | 组件依赖、停止、卸载、故障恢复 |
| B08 | C, Rust (when target supported) | 同板卡/同 RTOS 的协议解析和定时器 |
| B09 | TypeScript/WebView, native candidate | 相同事务 UI、输入响应、启动及内存 |
| B10 | Python, TypeScript, Rust | 同模型、同工具、相同确定性测试及任务质量 |

不强制所有语言参与所有任务，比较可行的候选方案；例如 Python 文档生态与 C MCU 的目标不同，不建立跨任务通用语言排行榜。

### 35.2 公平试验与统计口径

冻结每项任务需求、输入/输出、负向与独立隐藏测试的摘要、平台、编译模式、依赖版本、预算、超时、模型快照与 Harness 配置；如用多个 Coding Agent，按 Agent 分层报告，不混合模型结果。每个候选至少 5 次独立配对试验（建议 10 次以上，样本少明确不确定性），随机顺序；记录失败、拒答、工具不可用、人工干预及重新尝试，不删除不利样本。区分依赖冷启动和热缓存，固定目标硬件/系统版本/网络；预先设定安全、正确性、恢复、资源硬门槛。评估任务仅在授权的受限环境运行，使用虚构数据，不执行真实交易或危险物理动作。

记录首次测试通过率、最终通过率、全部尝试成本（模型输入/输出 Token 和 API 费用、工具调用、编译/测试循环、人工修复时间、总 wall time）、代码与依赖复杂度、评审缺陷、安全拒绝、可复现性。运行指标包括冷启动、空闲 RSS/功耗、峰值 RSS、二进制/镜像和运行时依赖体积、P50/P95/P99、吞吐、CPU 时间、能耗 J/事务、持续负载温度与降频、崩溃及重启恢复。测量方法、仪器、采样窗口、背景任务、负载、置信区间/样本局限随结果记录。报告区分“未能实现”“未运行”“基础设施失败”“测试失败”“通过且有证据”。

先做 x86_64 Linux 开发基线，继而在 ARM64 Essential/Standard 代表板测试；Micro 用实际 ESP32/Zephyr 兼容目标，模拟器不等于硬件证据。在线 API 的真实网络延迟与计费另记；确定性性能测试优先使用固定回放，避免网络波动掩盖本地计算性能。UI 用同一事务流量和交互脚本，不以语言名推断渲染成本。建议基准包括 22/25/27 章原型目标与 CPU/RAM/存储/电池实测，不设置虚假的最终 SLA。

### 35.3 决策规则与初代交付

第一关：功能、安全、可恢复性、开放协议、目标设备资源预算；失败者不得靠快或便宜获得总分。第二关：可维护性、社区门槛、开发/AI 成本、运行时成本、用户事务体验。对安全关键模块优先稳定且审查可行的实现；若替代语言有明确工程优势、符合相同契约和回滚条件，通过 ADR 决定。评估不是推翻既有 Core 的借口。现有 Rust Starter Kit 先完成 WP-001 编译/测试/锁文件，再比较候选小模块。已有原型和 QEMU 证据见[进展记录](../../PROGRESS.md)。目标设备测量、隔离、通信和商业验证仍须分别提供证据。

| Gate | 语言与任务增量 | 验收重点 |
|---|---|---|
| G0 | Rust/SQL + Python 构建验证；WP-001/002，WP-003 语言评估设计 | 先真实编译现有 workspace；IDL/权限矩阵评审；冻结试验方案，不宣称通过 |
| G1 | Rust 最小 Core/CLI/组件生命周期；第一批可信边界评估 | 持久化、撤权、恢复；普通/恶意客户端；无 LLM 与可选运行时也能执行确定性任务 |
| G2 | C Micro SDK、两类 RTOS 后端；Rust 平台适配 | 同一适用 CTS、实际资源与安全边界 |
| G3 | Python Reference Harness、TypeScript 第二 Harness；可卸载 Python/JS/WASM 按需 | 真实受限执行、模型出口与预算、跨语言 SDK、可信审批与普通 UI 样例 |
| G4 | Rust 分布式状态、可选其他语言远程执行者 | 认证、租约、委托、备份恢复与拒绝故障路径 |
| G5 | TypeScript/Python 原生通信与服务、Rust 状态层；可选云服务语言 | 发送/回执、组件生命周期、社区 SDK、安全互操作 |
| G6 | Rust/C/C++、构建配置及 Shell；QEMU、x86_64 电脑及 ARM64 板卡独立镜像 | 启动、更新、驱动、轻量界面、目标机实测 |
| G7 | 硬件/功耗/性能、生产安全和开放生态 | 量产前审查、长期维护、产品 PTB 与真实用户价值 |

语言引入沿用 G0–G7，产品验证沿用 V0–V4。可选运行时仍可卸载。ADR-021 对应本地原型，ADR-022 为待评审和对比验证的语言战略提案。ADR-007/009/012/017 仍未冻结。v0.3 已新增 REQ-064–078 与 CTS-074–089。下文为 v0.4 的新增内容。

### 35.4 新增参考资料与边界

- Rust Book: https://doc.rust-lang.org/book/ch20-01-unsafe-rust.html — unsafe 与内存安全边界。并不证明整个 PAOS 安全。
- Python Packaging: https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/ — wheel 与解释器、ABI、平台兼容标签。
- WebAssembly Component Model WIT: https://component-model.bytecodealliance.org/design/wit.html — 类型化组件接口候选；实际 WASI/WIT 版本需冻结。
- Go GC guide: https://go.dev/doc/gc-guide — CPU/内存取舍的参考，PAOS 必须实际测量。

动态上游资料需在实施时锁版本。本文不宣称任何外部 AI 编程榜单可证明 Rust、Go、Python 或 TypeScript 在 PAOS 上的效果。

<a id="s36"></a>
## 36. 软硬件协同设计

**[REQ-079]** 参考平台 MUST 在受支持的板卡间复用核心的权限裁决、任务状态与恢复语义。板级驱动和固件通过第 5 章的平台接口接入。运行规格、角色、域和能力的指定独立于板卡型号、产品档位及供应商。

先适配现有 x86_64 电脑与市售 ARM64 板卡。优先选择有驱动文档、可靠恢复入口和维护者能重复测试的设备。在每种候选设备上运行同一任务，读取模拟值、保存回执、重启、重放、撤权并重试。核实只扣一次额度且撤权后拒绝执行。后续移植复用这项测试，逐机记录硬件限制。

长期目标是自主设计开放的软硬件一体化参考终端 [PAOS ONE](../../hardware/README.md#zh)。当独立团队能在两类实机上复现任务和恢复流程，且实测发现反复出现、值得通过专用设计解决的瓶颈时，再把主要研发力量转向自有整机。记录替代方案、预期收益、成本和验证方法，并继续维护现有移植。REQ-081 描述未来的参考整机，现有电脑无需采用它的模组、底板或存储容量。

**[REQ-080]** 每个板卡移植方案 MUST 对硬件描述与板级支持包（BSP）进行版本管理，列明板卡与修订版、处理器架构、启动路径、驱动、存储布局、资源、必需特性和证据。激活前须将目标与镜像及实测硬件核对。硬件声明 MUST NOT 用于授予权限或证明安全性。

**[REQ-081]** 首代 PAOS ONE 参考样机 MUST 给出外接电源的模块化桌面设计，包含可更换的计算模块、底板、本地存储、用户控制部件及恢复路径，并说明替换部件的连接器、供电、机械和软件约束。其他实现可自主选择模块、供应商与 AI 模型。

| PAOS ONE 设计项 | 后期实验 | 保留方案所需证据 |
| --- | --- | --- |
| 计算与存储 | 以 ARM64 模块、8 GB 内存和 256 GB 本地存储试验第 25 章的验证点 | 冷启动、驱动支持期限、恢复入口、存储耐久性和可重复负载下的温度 |
| 底板与外壳 | 定制 PCB 前先使用评估底板和外接电源 | 接口图纸、供电范围、恢复与停止控制的可达性、装配和散热 |
| 交互控制 | 试制本地显示、明确的确认与取消、麦克风断开和可见状态指示 | 追踪每条物理输入到可信裁决的路径，并测试显示丢失 |
| 唤醒与待机 | 增设独立微控制器前先测处理器内置的唤醒源 | 同一任务脚本下的休眠功耗、唤醒延迟和漏唤醒事件 |

表内均为候选实验。桌面验证阶段可暂缓蜂窝通信、摄像头、独立加速器与电池。移动方案须重新测量。

<a id="s37"></a>
## 37. 开放硬件、扩展与所有者控制

**[REQ-082]** 开放硬件发布 MUST 明确开放范围，并在此范围内公开可编辑的原理图、PCB 源文件、物料清单（BOM）、外壳设计、接口规范以及构建、装配和测试说明。逐项列明修改、制造和再分发权利。列出受限依赖、获取条件和缺失影响。

记录硬件修订版、工具版本、源文件位置、连接器图纸、已知替代件、固件与驱动依赖。逐项注明随包提供、另行获取或无法取得。若厂商允许公开接口资料但未提供固件源码，应指出受影响的具体功能与已测试的替代方案。仅发布项目有权分发的文件。仅凭设计草图或部件清单无法证明可投产。

**[REQ-083]** 扩展总线 MUST 记录电气、机械和驱动约束。开放接入部件的能力前，须落实兼容性、隔离和授权检查。移除时停止新调用，使该实例的授权失效，保留未完成工作的记录并标明结果不明的操作。替换部件 MUST NOT 继承原授权。

以可移除传感器为例，应记录连接器防错方式、电压与电流限制、总线类型、驱动与固件版本，以及是否支持热插拔。发现后仅列为候选。只有核验且获授权的实例才能执行任务。断开连接后保留历史回执，换用另一传感器前须重新裁决。

**[REQ-084]** 参考设计 MUST 支持由所有者授权的自定义构建，并能按所有者明确选择的个人或组织信任根重新锁定。解锁、变更信任根和重新锁定均须事先说明数据丢失风险，经可信本地确认，使不兼容的密钥与授权失效，并明确显示变更后的信任状态。衍生版本 MUST 区分构建来源、兼容性证据与品牌使用权。

启动和恢复时，区分项目签名、所有者签名及开发解锁状态。所有者变更状态前，核验恢复路径并说明哪些数据可能被擦除或无法读取。变更信任状态不能继承另一套安装的身份、秘密或权益。按第 14 章的要求重新登记。

<a id="s38"></a>
## 38. 可信交互、功耗与系统镜像

**[REQ-085]** 物理批准 MUST 将可信界面当前展示的确切操作与用户主动确认绑定，拒绝过期、替换或模拟的输入。参考样机 MUST 提供独立的本地取消和停止控制，并为每个配备的麦克风或摄像头提供物理采集切断机制。不可信软件 MUST NOT 绕过切断或停止控制。

显示域、预期接收方、实际操作与范围，适用时列出费用和有效期。目标变化或可信显示失效时取消待批准请求。停止工作后阻止新的派发，保留已开始操作的状态，以便按第 10 章核对结果。独立于请求应用展示实际采集状态。

**[REQ-086]** 每种受支持设备 MUST 按运行状态声明并实测功耗预算、唤醒来源、时限与离线行为。恢复运行后须重新核验时间、权限、任务归属和待确认结果，再决定是否派发。唤醒信号 MUST NOT 授予执行权。

对空闲、休眠、定时唤醒、离线重试与恢复使用同一负载。报告功率（mW）、耗时（ms）及每项已完成任务的能量（J），同时记录仪器与采样窗口。区分漏唤醒与操作被拒。当时钟或网络条件无法确认所需授权时，按第 7 章延后或拒绝任务。

**[REQ-087]** 参考 Full 安装程序 MUST 在改写安装目标前验证镜像完整性与签名、板卡及修订版、启动兼容性、存储布局、版本策略与恢复容量。破坏性变更须先确认目标。将更新写入非活动槽位，通过迁移与健康检查后方可转正。恢复仅可使用策略允许的兼容版本，不得回退撤权记录或策略纪元。

Full 的 A/B 安装应保留独立于候选槽位的恢复路径。首次启动时先创建新的设备身份，再登记。升级时保留用户资产和连续日志。两个槽位都无法安全读取当前数据或满足版本策略时，进入恢复状态并暂停派发。Edge 与 Micro 沿用第 18 章的相应更新路径。

<a id="s39"></a>
## 39. 可复现构建与硬件验收

**[REQ-088]** 参考镜像发布 MUST 包含可重复执行的构建步骤、固定的源码与工具链版本、目标描述、BSP 和固件标识、依赖清单及产物摘要。比较独立的全新构建，解释差异，将可复现声明限定于已验证的产物。不得发布私有签名材料或单台设备的秘密。

**[REQ-089]** 现有设备、参考设计与第三方变体 MUST 执行同一套适用的运行规格测试，并对每项声明的特性执行正向和负向测试。结果仅适用于受测的板卡修订版、固件、镜像和配置。依赖变化后须重新评估并复测受影响的项目，再更新兼容性声明。

**[REQ-090]** 硬件验收 MUST 区分静态检查、宿主系统内运行、仿真、实机独立启动、实物板卡测量与整机测试。宿主系统内运行 MUST NOT 作为独立启动的证据。仅凭启动成功 MUST NOT 宣称通过运行规格或整机验收。在 G6 和 G7 下记录实际目标的可复核证据，覆盖启动、可信输入、休眠唤醒、更新中断和恢复。未执行的用例保持 `not_run`。仿真结果 MUST NOT 用作实物硬件通过验收的依据。

| 既有路线阶段 | 交付物 | 验收边界 |
| --- | --- | --- |
| G6 · WP-060/061 | 重建虚拟镜像、启动两次，并对比更新中断前后的回执 | 每次运行分别记录仿真机型与固件 |
| G6 · WP-062 | 分别在现有 x86_64 电脑与市售 ARM64 板卡上验证冷启动、输入输出、回执重放、撤权和恢复 | 写入前拒绝不匹配的修订版，逐机公布功能缺口 |
| G7 · WP-070 | 先在现成设备上实测用户控制、热负载和断电恢复，后续以相同负载对比 PAOS ONE | 更换模块或底板后复测并公开受影响项目的结果 |

REQ-079–090 按顺序对应 CTS-090–101。这些用例属于测试计划。报告通过前，须公开准确的命令或步骤、输入、工具版本、环境、日志、测量值、失败条件与已知限制。另一位构建者应能独立复现结果，无需官方账户或生产密钥。

<a id="s40"></a>
## 40. 设备构建与共享运行规格

G2/G6。桌面、手表、摄像头属于构建目标。Full、Edge、Micro 定义行为。宿主上的开发进程无法证明移植合格。

**[REQ-091]** 每次构建 MUST 将目标修订版、内核、驱动、选用组件和运行规格绑定至镜像或固件摘要。

**[REQ-092]** 裁剪 MUST 保留运行规格要求的全部检查，包括本地授权、撤权与安全离线行为。依赖未满足时 MUST 阻止构建。

**[REQ-093]** 独立移植 MUST 无需宿主操作系统即可启动，并通过同一套适用的契约测试。精简实现 MAY 共享行为而不共享二进制文件。

对无图形目标（headless），检查构建依赖图、镜像内容和启动路径中是否残留 GUI 依赖。在无显示设备、无渲染器的环境启动，验证适用的核心功能，包括拒绝与恢复。图形镜像内的文本回退无法证明裁剪有效。须保留最后一个必需功能提供者和可信控制入口（第 26、32 章）。

CTS-102–103

<a id="s41"></a>
## 41. 智能等级评价与证据

WP-033A · G3。用不可变的评价输入识别配置。每版标准在试验前固定任务集、单位、评分和不确定性算法。按维度报告结果，不设通用智商总分。E1 为供应商自述，E2 为可复现评价，E3 为独立复现。等级仅描述证据质量。

**[REQ-094]** 评价 MUST 将测试标准版本、维度、模型修订版、量化方式、运行时、硬件和推理设置绑定至同一配置。不同标准的分数 MUST NOT 直接比较。

**[REQ-095]** 评价者 MUST 记录数据集摘要、抽样方法、重复次数、各维下界、评价者身份、证据等级及有效期。MUST NOT 用总分推算缺失维度。

**[REQ-096]** 注册表 MUST 校验证据来源，配置变化、过期或撤销后使证据失效，复用前重新评价。供应商自述 MUST NOT 视为独立验证。

CTS-104–107 · [ADR-029](../adr/ADR-029-intelligence.md#zh) · [JSON Schema](../proposals/wp-033-intelligence.schema.json)

<a id="s42"></a>
## 42. 智能资源自动调度

WP-033B · G3。Compute Manager 为操作选择方案，由可信调用上下文提供策略。低估价不能抵消隐私检查失败。决策过期则丢弃并重算。超出原同意范围的新目的地或更高费用上限须重新获批。

可信策略限定允许的执行位置。仅本机模式排除其他所有设备。本机优先模式先选合格的本机方案，仅在没有合格本机方案时考虑明确获准的其他目的地。经济模式在所有合格位置间比较成本。向个人域内另一台设备或云端传输数据均需相应的目的地授权。方案失败后，在考虑其他位置前重新核验同一组条件。本机请求失败不能视为用户同意上传云端。

**[REQ-097]** 调度器 MUST 对本机、个人域内其他设备和云端的模型执行统一的准入规则。排序前核验任务授权、允许的执行位置、针对目的地的数据传输许可、可用性、标准兼容性、证据门槛、各维阈值及最坏情况下的预算。域成员身份、指定模型和任务复杂度 MUST NOT 绕过检查。

**[REQ-098]** 调度器 MUST 按有效策略对合格方案确定性排序，记录策略版本和原因。MUST NOT 默认优先云端或在降级时扩大权限。无合格方案时，必需推理 MUST 停止。只有声明了可选降级路径才可在匹配失败后无模型继续。

**[REQ-099]** 派发在产生外部影响前 MUST 复核授权、评价证据与服务版本并原子预留最高费用。重试 MUST 复用调用绑定，在新增扣费前核对未知结果。

CTS-108–111、CTS-118 · [ADR-029](../adr/ADR-029-intelligence.md#zh) · [JSON Schema](../proposals/wp-033-intelligence.schema.json)

<a id="s43"></a>
## 43. 服务发布时的智能需求声明

WP-053A · G5。在 ADR-027 的服务条目中加入操作映射。模式为无需、可选、必需、动态、内嵌。动态请求须提供且仅提供声明的全部维度，各值在闭区间内。旧条目按可见性规则保留读取能力，须经新版审核后方可进入自动调度。

**[REQ-100]** 每个发布的操作 MUST 声明且仅声明一种智能依赖模式并通过严格校验。缺失或未知声明 MUST NOT 默认为无需智能。

**[REQ-101]** 注册和发布 MUST 将发布者、操作、需求及受众绑定到不可变的服务版本。变更须重新审核。目录快照、查询条件和有效权限相同时，内置与第三方客户端 MUST 获得相同的可见候选集合、来源信息和获准披露的操作需求。双方均不得获得隐藏元数据。

**[REQ-102]** 声明、发现结果或调度选择 MUST NOT 授予执行、支付或数据传输权限。内嵌智能在调用前 MUST 单独审核供应商、数据及费用。

比对所有页面合并后的获准结果，忽略展示顺序和不透明游标值。单独撤销一个客户端的发现权限后，只有该客户端失去可见性。详见 ADR-027 SD-01。

CTS-112–115、CTS-117 · [ADR-029](../adr/ADR-029-intelligence.md#zh) · [JSON Schema](../proposals/wp-033-intelligence.schema.json)

<a id="s44"></a>
## 44. 调度证据与隐私

G3/G5。在获准留存期内受限保存合格候选和排序输入的快照。到期后如实报告缺失证据。

**[REQ-103]** 决策记录 MUST 绑定调用、条目版本、评价引用、策略版本、原因、费用上限和结算状态。

**[REQ-104]** 审计访问 MUST 按域和角色限定。决策记录 MUST 排除提示词、凭据与用户原始文档。

**[REQ-105]** 审核者 MUST 能使用留存的授权元数据和版本化规则复算选择结果，无需调用模型。缺少输入时 MUST 报告无法验证。

CTS-116
