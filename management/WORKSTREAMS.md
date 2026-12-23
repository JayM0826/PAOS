# Eight continuing workstreams / 八条长期研发线

[Batch rules / 批次规则](BATCHES.md) · [Task handover / 专项交接](TEMPLATE.md) · [Independent review / 独立审核](QA.md)

One primary coordinator checks the approved scope, budgets, main SHA and CI, assigns work and orders integration. Each batch retains one tracking issue and one integration owner under the batch rules. Only that owner updates shared checkpoints. Responsibilities carry across batches. A handoff grants no new authority and starts no scheduler. Keep BatchRelay and continuous mode off.

唯一主协调者核对授权范围、预算、主线提交与 CI，统一派工并确定集成顺序。依批次规则，每批保留一份跟踪任务和一名集成人，仅由该集成人更新共享检查点。各线职责跨批延续。交接不扩大权限，也不启动调度器。保持 BatchRelay 和持续模式关闭。

## Ownership and example demonstrations / 职责与演示示例

| Workstream / 研发线 | Owns / 职责 | What a user can verify / 用户可验证的变化 |
|---|---|---|
| System / 系统 | Session lifecycle, lab runs and image integration / 会话生命周期、台架运行和镜像集成 | Open and close the desktop, then resume the original task flow. / 开关桌面后仍能使用原任务流程。 |
| Core / 核心 | Identity, grants, task state and budgets / 身份、授权、任务状态和预算 | Revoke access and see the next request denied. / 撤权后下一次请求被拒。 |
| Storage / 存储 | Scoped data, limits and recovery / 分域数据、限额和恢复 | Browse saved reports without opening arbitrary paths. / 翻阅已存报告，不能打开任意路径。 |
| Hardware / 硬件 | Boot paths, device interfaces and profile constraints / 启动路径、设备接口与规格约束 | Identify supported inputs and see unsupported events ignored. / 使用支持的输入，未支持的事件不生效。 |
| Graphics / 图形 | Input events, layout and rendering / 输入事件、布局和绘制 | Follow the cursor without text spilling beyond the frame. / 光标跟随编辑，文字不越界。 |
| AI / 智能 | Summaries, model interfaces and inference boundaries / 摘要、模型接口和推理边界 | Compare recorded samples and see when data is missing. / 比较已有采样，缺数据时看到提示。 |
| Edge & Micro / 边缘与微型设备 | Peer discovery, identity checks, transport, firmware and recovery / 对端发现、身份检查、传输、固件和恢复 | Distinguish an observed Edge from unknown Micro health. / 区分已发现的 Edge 和健康状态未知的 Micro。 |
| Apps / 应用 | Focus, commands and user workflows / 焦点、命令和用户流程 | Switch apps and return to the same session note. / 切换应用后回到同一会话中的原便签。 |

These examples illustrate acceptance criteria. For each approved change, name the target image or firmware, starting state, action, observable benefit and failure case. Record separate evidence for implementation, integration and demonstration across Full, Edge and Micro. Mark omissions and distinguish virtual runs from physical tests. Independent review applies to every line.

以上仅举例说明验收方式。每项获准改动写清目标镜像或固件、起始状态、用户操作、可见收益和失败用例。对 Full、Edge 和 Micro 分别记录实现、集成和演示证据，说明裁剪项，区分仿真与实测。每条线均须独立审核。

## Dispatch and handoff / 派工与交接

1. Agree on interfaces, dependencies, writable files, tests and stop conditions. Give each file one writer. At completion, review, test or CI wait, check actual assignments and give free workers the next independent, approved task, including across batches. Keep up to eight workers productive when resources permit. Count local, nested, external and review workers together under the smaller of eight and the approved cap. Leave capacity idle and report the reason when work conflicts, resources are tight or useful tasks run out. Avoid duplicate work and filler tasks.

   先约定接口、依赖、可写文件、测试与停止条件，每个文件仅一人写入。任务完成、进入审核、测试或等待 CI 时，核实实际分工，及时向空闲人员补派已获准的独立工作，可跨批推进。资源允许时尽量保持八人有效并行。本地、嵌套、外部和审核人员统一计数，上限取八与获准人数中的较小值。任务冲突、资源紧张或没有有效工作时允许空闲并说明原因，避免重复劳动和凑数。

2. Freeze the product branch at the exact candidate SHA for testing. Preserve its artifacts, state volumes, processes, timing and evidence. Continue independent work in separate branches and isolated workspaces with separate outputs. Reduce or pause new work if it affects the test. Stage fixes separately. A changed candidate needs a new SHA and renewed verification. Recheck dependencies on the integration baseline, obtain independent review, merge in order and verify main.

   测试期间将产品分支冻结在候选提交，保护制品、状态卷、进程、时序与证据。独立任务在其他分支与隔离工作区继续，产物分开存放。若影响测试，降低并发或暂停新增工作。修复另行准备，候选变更后按新提交重新验证。在集成基线上复验依赖，独立审核后顺序合并并复验主线。

3. Return the bilingual task record with branch, SHA, changed files, uncommitted work, evidence, gaps and next owner. Release file ownership before a successor writes. Record UTC starts, waits, handoffs and reassignments. Over the stated window report peak active workers, average workers (sum of active assignment durations divided by elapsed time) and time with two or more active workers. Exclude waits and CI jobs from active time. Mark missing intervals unknown.

   按双语模板交回分支、提交、变更文件、未提交工作、证据、缺口与下一负责人。交出文件写入权后继任者方可写入。按 UTC 记录开工、等待、交接与补派时间。注明统计窗口，报告活跃人数峰值、平均人数（有效派工时长之和除以窗口时长）及至少两人同时工作的时长。有效时长剔除等待与 CI 作业，缺失区间记为未知。
