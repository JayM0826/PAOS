# ADR-047 · Interactive Full desktop / Full 交互桌面

2026-12-23 · v0.7 Alpha · [Plan / 计划](../../management/ROAD-111-150.md) · [Lab / 台架](../../distribution/unified/INTERACTIVE.md) · [ADR-046](ADR-046-continuity.md)

## Decision / 决策

Prioritize a demonstrable interaction across the eight [workstreams](../../management/WORKSTREAMS.md). Preserve the shared Core and headless operation. The Full guest alone packages these built-in views. The host can display the guest framebuffer and forward a limited set of keys over the existing private QMP channel. A separate local preview uses synthetic values. Neither introduces a public endpoint, a plugin ABI or an inference provider.

八条研发线优先合成交互演示。保留共享核心和无屏运行，只有 Full 来宾打包这些内置视图。宿主可展示来宾帧缓冲并通过已有私有 QMP 通道传送限定按键。独立本机预览使用合成数据。本次不新增公共端口、插件 ABI 或推理服务商。

## Boundaries / 边界

The controller owns focus. While an app is active, consume commands as local input. Esc returns through Home before system commands resume. Drop queued input on rearming. A separate fresh prompt grants a task. Reject mixed frames and hidden text. Keep the old panel limit at 512 bytes and cap Full at 2048. Only the active note is visible in Notes. Never copy it to reports, inference, serial output or approval. Use synthetic text in the lab. The fixed showcase records synthetic frames privately. Interactive frames are short-lived. A demo has a separate terminal marker and cannot seed a resume.

控制器拥有输入焦点。应用内消费本地输入，经 Esc 回到主页再退出后才处理系统命令。重新接收输入时丢弃排队事件。授权须独立确认，混合画面与隐藏文本均拒绝。旧面板保持 512 字节限制，Full 上限 2048。只有便签页可见当前文本，禁止写入报告、传给推理、输出到串口或混入授权。台架只用合成文字。固定演示私有保存合成画面，交互帧短暂保留。演示使用独立终态，不接受续跑。

## Consequences / 取舍

Three volatile notes and eight read-only public report summaries require no storage migration. Files cannot browse other paths. Insights compute deterministic trends. The normal online-first policy and explicit opt-in for eligible local models remain unchanged. No new model calls. A durable editor needs a separate recovery design. Remove the optional desktop together with its Full imports, package list and demo modes if retired.

三个内存便签与最近八份只读公开字段摘要无需迁移存储。文件页不能浏览其他路径。洞察采用确定性计算。线上优先、本地须硬件达标并显式选择的策略保持不变，未新增模型调用。持久化编辑器另需恢复设计。移除该桌面时同步移除 Full 导入、打包项和演示入口。
