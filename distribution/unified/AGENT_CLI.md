# PAOS task console / PAOS 任务控制台

Use the operator console attached to the running service. The optional `paos` prefix belongs to this line protocol. The Rust development CLI that takes a database path has a separate interface. Application callers use the [Python SDK](../../sdk/python/README.md). A request never supplies its own identity or approval.

请在已连接常驻服务的操作员控制台中输入命令。可选的 `paos` 前缀属于本逐行协议。接受数据库路径的 Rust 开发工具使用独立接口。应用通过 [Python SDK](../../sdk/python/README.md) 调用服务。请求不能自行声明身份或批准权限。

## Application packages / 应用包

Use the [external SDK guide](../../sdk/apps/README.md) with a fresh domain volume. Only the trusted operator can upload, authorize a run or remove an app. Keep private files off the serial console. A failed upload can be abandoned with `pkg abort`. An uncertain run needs reconciliation with `pkg history N` before further action. Test in a separate empty evidence directory after setting the variables below.

请按[仓外 SDK 指南](../../sdk/apps/README.md)使用新域卷。只有可信操作员可上传、授权运行或卸载。串口仅用合成资料。上传失败可用 `pkg abort` 放弃。未决调用需先用 `pkg history N` 核对。设置下文变量后，用独立新证据目录复验。

~~~sh
python3 -B -m distribution.standalone.package_vm "$image" "$lab/packages" --sha256 "$pin"
~~~

## Boot and verify / 启动与复验

Use the [Linux lab](README.md) as an ordinary user. Set `image` to the absolute path of the reviewed Full USB image, `pin` to its independently retained SHA-256 and `lab` to a new private directory outside the checkout. Use only synthetic files. Keep terminal input private. Each command needs a newline. A truncated final command is rejected.

在 [Linux 台架](README.md)中使用普通账户。将 `image` 指向经审核的 Full USB 镜像绝对路径，`pin` 设为独立保留的镜像 SHA-256，`lab` 设为仓库外新建的私有目录。仅用合成数据，保护串口输入。每条命令须以换行结束，末尾截断的指令会被拒绝。

~~~sh
umask 077
lab=$(mktemp -d "$HOME/paos-console.XXXXXXXX")
python3 -B -m distribution.standalone.play_agent "$image" "$lab/session" --sha256 "$pin" --fresh
# After quit, reopen the same session / 正常退出后重开
python3 -B -m distribution.standalone.play_agent "$image" "$lab/session" --sha256 "$pin"
# Two independent checks, each requires a fresh path / 独立验证各用新目录
python3 -B -m distribution.standalone.agent_vm "$image" "$lab/serial" --sha256 "$pin"
python3 -B -m distribution.standalone.agent_gui_vm "$image" "$lab/panel" --sha256 "$pin"
~~~

`play_agent` is headless. The separate panel probe uses an emulated keyboard and checks the framebuffer. A new 1 MiB volume is labeled `paos-agent`. It accepts up to 32 short ASCII files and 128 tasks. Never reuse Home or an earlier populated `agent.1` volume. The original console uses `agent.2`. Use a separate session for a domain image. Preserve interrupted volumes and investigate them without reissuing the request. Volume checks detect corruption but cannot establish authenticity or prevent rollback.

`play_agent` 不启用图形界面。独立面板验证使用仿真键盘并核对帧缓冲。新建 1 MiB 的 `paos-agent` 卷，最多 32 份 ASCII 短文档和 128 项任务。原控制台格式为 `agent.2`，域版镜像请另建会话，不要复用 Home 或已有记录的早期 `agent.1` 卷。中断时保留原卷，排查时不得重放请求。卷校验能够检测损坏，不能证明来源或阻止整卷回滚。

## Try it offline / 离线试用

On an empty test volume, create a sample and inspect it. Read the task ID from the create reply. Replace `1` below with that ID. Check the selected task before approval. If `demo` already exists, choose a new name to avoid replacing it.

在空测试卷上创建并检查示例。先读取创建响应中的任务编号，用实际编号替换下文的 `1`。批准前核对任务。如果已有 `demo`，请换用新名称以免覆盖。

```text
paos system status
service list
file put demo Hello PAOS
file list
task create file.inspect demo
task show 1
task approve 1
task run 1
task receipt 1
```

## Commands / 命令

| Console / 控制台 | Python Client | Purpose / 用途 |
| --- | --- | --- |
| `help` | — | Bilingual command guide / 中英文帮助 |
| `system status` | `system_status()` | System status / 系统状态 |
| `service list` | `service_list()` | Available services / 可用服务 |
| `file list` | `file_list()` | Documents in the bounded volume / 受限卷文档 |
| `file put NAME TEXT` | — | Create or overwrite a document / 创建或覆盖文档 |
| `file protected` | — | List currently protected names / 列举当前受保护的文件名 |
| `file unprotect NAME` | — | Operator removes the read-only lock / 操作员解除只读锁 |
| `task create file.protect NAME` | `task_create("file.protect", name)` | Request a read-only lock / 申请只读锁 |
| `task create file.inspect NAME` | `task_create("file.inspect", name)` | Request a document inspection / 申请检查文档 |
| `task create memory.read` | `task_create("memory.read")` | Request a memory reading / 申请读取内存指标 |
| `task list` | `task_list()` | Task history / 任务历史 |
| `task show ID` | `task_show(id)` | Inspect a task / 查看任务 |
| `task approve ID` | — | Operator approval / 操作员批准 |
| `task run ID` | `task_run(id)` | Run an approved task / 执行已批准任务 |
| `task revoke ID` | — | Revoke permission / 撤权 |
| `task receipt ID` | `task_receipt(id)` | Read a receipt / 查看回执 |
| `desktop` | — | Open optional graphical client / 打开可选图形客户端 |
| `quit` | — | Leave this client / 退出本客户端 |

One command per line, up to 128 printable ASCII characters excluding LF or CRLF. Use lowercase commands, ordinary spaces and a decimal ID from 1 through 128 without leading zeros. NAME matches `[a-z][a-z0-9]{0,11}`. TEXT contains 1–80 printable ASCII characters. Every character after the first space following NAME is literal, including quotes and further spaces. No shell expansion. The console processes one line at a time and flushes one JSON reply per line. Blank or oversized lines produce one error each. EOF and `quit` return control to the caller without closing the service.

每行一条命令，最多 128 个可打印 ASCII 字符，不含 LF 或 CRLF。命令使用小写和普通空格，编号为 1 至 128 的十进制整数，不能有前导零。NAME 须匹配 `[a-z][a-z0-9]{0,11}`。TEXT 为 1 至 80 个可打印 ASCII 字符。NAME 后首个空格之后的内容原样保存，包括引号和后续空格，不展开脚本。每行输入立即回复一行 JSON。空行、过长行各返回一次错误。EOF 与 `quit` 将控制权交回调用者，保留服务。

## Domain console / 域版控制台

Only a domain-enabled host calls `console(..., domain=True)`. Check `help` for `identity list`. The original console rejects the extra commands. Ordinary task creation defaults to `alpha`. Only the trusted console operator can manually approve tasks. Before approval, compare `task show N` and `task access N` with `identity list` and `grant list`. Verify the intended actor, epoch, capability, document version and any grant. Stop on a mismatch.

只有域版宿主才会调用 `console(..., domain=True)`。输入 `help`，在帮助中查找 `identity list`。旧版控制台拒绝扩展命令。普通任务默认归属 `alpha`。只有可信控制台操作员能人工批准任务。批准前先对照 `task show N`、`task access N`、`identity list` 和 `grant list`，核对授权对象、身份代次、能力、文档版本及关联授权。信息不符时停止。

Use `alpha` or `beta` for A. N identifies a task and J a job, each from 1 to 128. G identifies a grant from 1 to 32. Set U to 1–32 uses and S to 1–86400 seconds. Omit the brackets when typing an optional argument.

A 仅限 `alpha` 或 `beta`。N 为任务号，J 为作业号，各为 1 至 128。G 为授权号，范围 1 至 32。U 为 1 至 32 次，S 为 1 至 86400 秒。输入可选参数时省略方括号。

| Console / 控制台 | Effect / 作用 |
| --- | --- |
| `identity list` | Show the owner and agent identities / 查看所有者与各代理身份 |
| `identity rotate A` | Rotate one identity and revoke old grants / 轮换指定代理身份并撤销旧授权 |
| `grant issue A file.inspect NAME U S` | Delegate inspection of a specific revision / 委托检查指定文档版本 |
| `grant issue A file.protect NAME U S` | Delegate a read-only lock on that revision / 委托为指定版本加只读锁 |
| `grant issue A memory.read U S` | Delegate available memory reads / 委托读取可用内存 |
| `grant list` | Review grants, remaining uses and expiry / 核对授权、剩余次数和有效期 |
| `grant revoke G` | Revoke a grant / 撤销指定授权 |
| `task access N` | Review actor, epoch, version and grant / 核对代理、身份代次、版本与授权 |
| `task cancel N` | Alias for `task revoke N` / 等同于撤销任务 |
| `as A service list` | View services as the selected agent / 以指定代理查看服务 |
| `as A task create file.inspect NAME` | Request an inspection / 申请检查文档 |
| `as A task create file.protect NAME` | Request read-only protection / 申请只读保护 |
| `as A task create memory.read` | Request a memory reading / 申请读取内存 |
| `as A task show N` | Read an accessible task / 查看有权访问的任务 |
| `as A task run N [grant G]` | Run under manual approval or an explicit grant / 人工批准后执行，或明确引用授权执行 |
| `as A task receipt N` | Check a completed task / 查看已完成任务回执 |
| `job submit A N [grant G]` | Queue a run and obtain a job ID / 将执行请求入队，取得作业号 |
| `job list` | List this session’s jobs / 列出本次会话的作业 |
| `job cancel J` | Cancel a queued job only / 仅取消尚在排队的作业 |
| `legacy status` | Show imported format and counts / 查看导入来源格式与数量 |

Example on an empty domain volume. Read each returned ID before proceeding. Substitute the actual task and grant IDs for the example values. Skip manual approval when using the explicit grant below. Check the receipt and remaining uses after execution.

下例使用空白域卷。每一步先核对实际返回的任务号与授权号，再替换示例中的编号。下例明确使用限次授权，无需另行批准该任务。执行后核对回执和剩余次数。

~~~text
identity list
as beta task create memory.read
task show 1
task access 1
grant issue beta memory.read 1 120
grant list
as beta task run 1 grant 1
as beta task receipt 1
grant list
~~~

The operator selects a fixed agent with `as`. The [SDK](../../sdk/python/README.md) sends only the inner request, for example `client.task_run(1, grant=1)`. The trusted host binds the caller. Do not pass `actor` from an application. A queued job can finish before cancellation. Check the task and receipt after an interruption, without resubmitting. Revoking a grant cannot undo a completed file lock.

操作员用 `as` 选择固定代理。[SDK](../../sdk/python/README.md) 只提交内部请求，例如 `client.task_run(1, grant=1)`。调用身份由可信宿主绑定，应用不得自行传入 `actor`。排队作业可能先于取消请求完成。中断后请先核对任务和回执，切勿重复提交。撤销授权不会解除已经生效的只读锁。

## Discover and delegate / 发现与授权

On a **fresh domain volume**, enter each line separately. Check that `resource list` includes `file.inspect` for `note` at version 1. Review the grant and task numbers as you go. On a reused volume substitute the actual version and IDs. The grant and task use separate counters.

在**空白域卷**上逐行输入。先确认 `resource list` 中有 `note` 第 1 版的 `file.inspect`。逐步核对授权号和任务号，两者分别计数。在已有卷上请使用实际版本和编号。

```text
file put note Hello
resource list
resource grant alpha file.inspect note 1 2 900
grant list
resource call alpha 1
task access 1
task receipt 1
grant revoke 1
resource call alpha 1
task receipt 1
```

The first call measures five bytes. Revocation blocks the second call even though the 900-second grant initially allowed two uses. The previous receipt remains readable. Rewriting the document changes its version. Discover it again and review the new scope before granting access.

首次调用测得 5 字节。授权原本允许在 900 秒内使用两次，撤销后第二次调用应被拒绝，原回执仍可查看。改写文档会改变版本，请重新发现资源，核对新范围后再授权。

Only the operator can run `resource list`, `resource grant ACTOR CAP NAME VERSION USES SECONDS` and `resource call ACTOR G`. Discovery gives no authority. For a document use the listed `file.inspect` or `file.protect` entry. For available memory use `memory.read - 0`. The call takes its scope from grant G. Never repeat an uncertain call.

仅操作员可执行 `resource list`、`resource grant ACTOR CAP NAME VERSION USES SECONDS` 和 `resource call ACTOR G`。发现资源不授予权限。文档操作使用列表中的 `file.inspect` 或 `file.protect`，读取可用内存用 `memory.read - 0`。调用范围由授权 G 决定。结果未决时禁止重复调用。

## Review a plan / 审核计划

On a fresh Full domain volume, use a synthetic document and enter each line separately. Only the trusted operator can use these commands. `plan ask ACTOR NAME TEXT` creates a session preview. Use a file name or `-` for available memory, and 1–80 printable ASCII characters of nonblank text. Check the returned actor, version and available tools. This console walkthrough uses a manually supplied label and makes no model request.

在空白 Full 域卷上用合成文档逐行操作。下列计划命令仅限可信操作员。`plan ask ACTOR NAME TEXT` 创建本次会话的预览。NAME 用文件名，查询可用内存则用 `-`。TEXT 为 1 至 80 个可打印 ASCII 字符，不能全为空格。核对返回的主体、版本及可用工具。本例手工输入建议标签，不调用模型。

```text
file put note hello
plan ask alpha note How many bytes are in this file?
plan show 1
plan select 1 inspect
plan show 1
```

`plan select ID LABEL` records a proposal. Accept only a listed tool that matches your request. `inspect` measures bytes, `protect` applies a service-local write lock, and `memory` reads available MiB. Use `unsupported` when no tool fits. Never paste a model response as a command. To stop before execution use `plan cancel ID`. Canceling a plan leaves any separate grant in place.

`plan select ID LABEL` 记录建议。只选择清单中与原请求相符的工具。`inspect` 测量字节数，`protect` 在本服务内加写保护，`memory` 读取可用内存（MiB）。无适用工具时用 `unsupported`。禁止把模型回复直接粘贴为命令。执行前可用 `plan cancel ID` 取消计划，已经单独签发的授权仍需另行撤销。

After review, grant one inspection for 300 seconds and run it. Replace each example number with the observed value. Plan IDs (1–32), grant IDs and task IDs are separate. Expect five bytes. Use the task ID from the receipt to check the grant binding.

审核后，签发 300 秒内有效的一次检查授权并执行。计划号（1 至 32）、授权号与任务号各自编号，示例数字请替换为实际值。预期返回 5 字节。用回执中的任务号核对授权绑定。

```text
resource grant alpha file.inspect note 1 1 300
plan run 1 1
task access 1
task receipt 1
```

Plans expire when the session ends. After restarting on the same volume, use `task list`, `task access ID`, `task receipt ID` and `grant list` to reconcile the outcome. Never replay an uncertain operation.

计划随会话结束而失效。使用原卷重启后，用 `task list`、`task access ID`、`task receipt ID` 和 `grant list` 核对结果。未决操作禁止重放。

## Resident goals / 常驻服务目标

Use a fresh Full domain console and check for `goal list` in `help`. Only the trusted operator can submit, start, inspect or cancel a goal. The local planner derives the following steps without an online model. **Both guard and survey can lock a document.** Protection applies within this service.

新建 Full 域版控制台会话，检查 `help` 中是否有 `goal list`。只有可信操作员可提交、启动、查看或取消目标。本地规划器离线推导以下步骤。**guard 与 survey 均可为文档加锁。** 保护范围限于本服务。

| Goal / 目标 | Required grants in order / 所需授权顺序 |
| --- | --- |
| `audit` | `memory.read` → `file.inspect` |
| `guard` | `file.inspect` → `file.protect` |
| `survey` | `memory.read` → `file.inspect` → `file.protect` |

`goal submit ACTOR GOAL NAME` creates a preview. Use `goal list` and `goal show ID` to review it. Check the actor and document revision before issuing grants. In this empty-volume example, replace goal ID 1 and grant IDs 1, 2, 3 with the numbers returned by the service. Each grant permits one use within 300 seconds.

`goal submit ACTOR GOAL NAME` 创建预览。用 `goal list` 和 `goal show ID` 查看，核对主体及文档版本再授权。下例从空卷开始，将目标号 1 和授权号 1、2、3 分别替换为实际返回值。每项授权限 300 秒内使用一次。

~~~text
file put note hello
goal submit alpha survey note
goal list
goal show 1
grant issue alpha memory.read 1 300
grant issue alpha file.inspect note 1 300
grant issue alpha file.protect note 1 300
grant list
goal start 1 1 2 3
goal show 1
~~~

`goal start ID G [G [G]]` queues work. Poll `goal show ID` until it settles. Check `task list`, `task receipt N`, `file protected` and `grant list`. Expect a memory reading in MiB, a 5-byte inspection, protection result 1 and no remaining uses. `goal cancel ID` requests cancellation. Check completed effects separately. Only the operator can unlock with `file unprotect note`.

`goal start ID G [G [G]]` 将工作入队。重复查询 `goal show ID` 直到状态确定。用 `task list`、`task receipt N`、`file protected` 和 `grant list` 核实结果。预期读取可用内存（MiB），测得 5 字节，保护结果为 1，三项授权均已用尽。用 `goal cancel ID` 请求取消，另行核实已完成的操作。只有操作员可用 `file unprotect note` 解锁。

After an interruption check the same volume and reconcile receipts first. Never replay an uncertain action. For a resumable goal, explicitly start the same ID with grants for the remaining steps only, in order. A plan cannot authorize itself.

中断后先在原卷上核对回执，禁止重放未决操作。若目标允许恢复，使用原目标号显式启动，仅按顺序提供剩余步骤的授权号。计划不能自行授权。

## Remember a file watch / 记住文件观察规则

On a fresh Full domain volume, use an existing synthetic document. The trusted operator chooses an actor, a goal (`survey`, `audit` or `guard`) and the document to watch. The preference survives restart. Store up to eight watches. Setting an existing watch updates it and clears any pending arm. A watch alone cannot grant access. Only `survey` and `audit` begin with a memory sample.

在空白 Full 域卷上先创建合成文档。可信操作员指定主体、目标（`survey`、`audit` 或 `guard`）和要观察的文档。偏好在重启后保留，最多八条。重新设置已有规则会更新偏好并清除待用的自动采样状态。观察规则本身不授予权限。仅 `survey` 和 `audit` 以内存采样开始。

~~~text
file put note hello
memory set alpha survey note
memory list
memory show alpha note
resource grant alpha memory.read - 0 1 300
memory arm alpha note 1
file put note revised
memory show alpha note
goal list
task list
grant list
~~~

Verify the returned grant number before arming. Here grant 1 permits one sample of available memory within 300 seconds. Arming applies only to the next edit in this session, without automatic retries. Check the goal and task receipts after the edit. File inspection and protection need separate grants. If the result is uncertain, stop and reconcile the original volume.

启用自动采样前核对返回的授权号。示例中授权 1 允许在 300 秒内采样一次可用内存。自动采样仅对本次会话中的下一次编辑有效，不自动重试。编辑后核对目标与任务回执。检查文档和加写保护分别需要额外授权。结果未决时请停止并核对原卷。

~~~text
resource grant alpha file.inspect note 2 1 300
goal step 1 2
file put note latest
memory show alpha note
resource list
memory suggest alpha note 3 recheck
goal show 1
~~~

The `remaining` field previews the steps for the new revision. Here it contains inspection and protection. A stop suggestion returns an empty list. Neither suggestion changes the goal. / `remaining` 预览新版所需步骤，本例为检查和保护。停止建议返回空列表。两种建议都不修改目标。

Check that the current revision is 3 and the goal ID is 1. The last two commands illustrate an offline suggestion and a separate inspection of the goal. The labels `recheck` and `stop` convey advice only. Review the change before using `goal replan 1 3`. To stop a goal, use `goal cancel ID`. Revoke any unused grants with `grant revoke G`.

确认当前版本为 3，目标号为 1。末两条命令分别演示离线建议和独立查看目标。`recheck` 与 `stop` 仅表达建议。审查变更后再决定是否使用 `goal replan 1 3`。要停止目标，请使用 `goal cancel ID`。剩余授权请用 `grant revoke G` 单独撤销。

Use `memory pause alpha note` to suspend observation and `memory resume alpha note` to resume it. Edits during the pause are not replayed. To remove the preference, enter `memory forget alpha note` and check `memory list` after restart. This is logical deletion. Earlier snapshots and task receipts may retain history.

用 `memory pause alpha note` 暂停观察，用 `memory resume alpha note` 恢复。暂停期间的编辑不补发。要移除偏好，请输入 `memory forget alpha note`，重启后用 `memory list` 核对。这是逻辑删除，旧快照和任务回执仍可能保留历史。

## Schedule a timed observation / 设定定时观测

On a fresh Full domain volume, the trusted operator can schedule a watch. Replace `UNTIL` with a Unix timestamp in seconds later than the guest clock and at most 604800 seconds ahead. If the clocks agree, run `date -d '+10 minutes' +%s` on the Linux host just before scheduling. Choose an interval of 1–86400 seconds.

在新 Full 域卷上，由可信操作员设定时间表。把 `UNTIL` 换成以秒计的 Unix 时间戳，须晚于来宾时钟且最多提前 604800 秒。若两端时钟一致，可在设定前在 Linux 主机运行 `date -d '+10 minutes' +%s` 取得该值。间隔可选 1 至 86400 秒。

~~~text
file put note hello
memory set alpha survey note
memory schedule alpha note 5 UNTIL
~~~

Leave the console idle for 12 seconds, then enter the following commands one at a time. The first observation is due immediately. The resident timer records time, version and byte count without reading the document into a model. Missed periods collapse into one observation. A version change between samples raises `review`. Inspection, grants and execution remain separate decisions.

让控制台空闲 12 秒，再逐行输入以下命令。首次观测立即到期。常驻计时器记录时刻、版本与字节数，不向模型发送文档。错过的周期合并为一次观测。两次观测间版本变化会置位 `review`。检查、授权与执行仍需另行决定。

~~~text
memory show alpha note
memory pause alpha note
memory resume alpha note
memory stop alpha note
memory show alpha note
~~~

Check `count` and `observations`. Pause suspends both scheduled observations and edit triggers and drops any pending arm. Resume continues a valid schedule without rearming. Stop clears the timer and pending arm, records `stopped` and leaves the watch itself in place. Reopen the same volume and check that `schedule` is null. Restart and resume cannot restore a stopped schedule.

核对 `count` 和 `observations`。暂停同时挂起定时观测和编辑触发，并取消待用的单次动作。恢复仅继续有效时间表，不重新预置动作。中止会清除时间表和待用动作、记录 `stopped`，保留观察规则本身。重开同一卷确认 `schedule` 为空。重启和恢复均无法还原已中止的时间表。

At 16 observations the schedule clears. Explicitly schedule again to retain the newest eight and continue the cumulative count. Replacing an active schedule records the previous interval and count in `changes`. Repeating `memory set` resets the watch history. See [ADR-069](../../spec/adr/ADR-069-timed-observation.md) before migrating a volume.

观测记录达到 16 条时清除时间表。显式重设时间表后保留最近八条，累计次数继续递增。替换有效时间表时，旧间隔和计数记入 `changes`。再次执行 `memory set` 会重置观察历史。迁移卷前请阅读 [ADR-069](../../spec/adr/ADR-069-timed-observation.md)。

## Replan after an edit / 编辑后重新规划

Use a **fresh Full domain volume**. Only the operator can step through a goal or approve a revision change. Each `goal step ID G` waits for one step and returns the updated goal. Check each reply before continuing. Substitute the observed goal, task and grant IDs. The final step locks the current document within this service.

使用**空白 Full 域卷**。只有操作员能逐步执行目标或批准版本变化。`goal step ID G` 等待一步完成并返回更新后的目标。逐条核对响应，按实际返回的目标号、任务号及授权号操作。最后一步将对当前文档施加服务内写保护。

~~~text
file put note hello
goal submit alpha survey note
resource grant alpha memory.read - 0 1 300
goal step 1 1
resource grant alpha file.inspect note 1 1 300
goal step 1 2
task receipt 2
file put note updated
resource list
quit
~~~

Reopen the same volume. Confirm that the inspection measured five bytes on revision 1 and the inventory now shows revision 2. Review the change before entering `goal replan ID VERSION`. Supply the **current newer** file version. This updates the goal without issuing grants or running tasks. The memory sample remains part of the goal. The old inspection moves to `superseded` and remains available as a historical receipt.

重开原卷。核对第 1 版的检查回执为 5 字节，资源清单已显示第 2 版。审查变更后再输入 `goal replan ID VERSION`，版本号必须为**当前且更新**的文档版本。重规划只更新目标，不授权、不执行。目标保留原内存采样，旧检查任务号移入 `superseded`，历史回执仍可查询。

~~~text
goal show 1
task receipt 2
resource list
goal replan 1 2
resource grant alpha file.inspect note 2 1 300
goal step 1 3
task receipt 3
resource grant alpha file.protect note 2 1 300
goal step 1 4
goal show 1
task list
file protected
~~~

Before granting protection, check the new seven-byte result. Expect one memory sample, two inspections and one lock. If a reply is lost, check the goal and receipts on the same volume. Do not repeat an uncertain operation.

授权保护前请确认新检查结果为 7 字节。预期共采样内存一次、检查两次、加锁一次。若回包丢失，请在原卷核对目标和回执，禁止重放未决操作。

## Read resource counts / 查看资源计数

The operator can query three read-only snapshots when the guest exposes the required counters. These commands disclose counts without identifiers and grant no control over processes, interfaces or devices.

来宾提供对应计数时，操作员可查询三种只读快照。命令仅返回数量，不披露标识符，也不授予进程、接口或设备控制权。

| Command / 命令 | Count / 计数范围 |
| --- | --- |
| `resource status process` | Threads in the current service process / 当前服务进程的线程数 |
| `resource status network` | Visible network interfaces including loopback / 可见网络接口数，含回环接口 |
| `resource status device` | Whole block devices including virtual disks, excluding partitions / 整块设备数，含虚拟磁盘，不含分区 |

## Protect a document / 保护文档

Enter `task create file.protect demo`, inspect the returned task ID, then approve and run it. The service blocks writes to the protected document. A successful protection receipt has the integer result `1`. It records the action at execution time. Use `file protected` to check which names are currently locked.

输入 `task create file.protect demo`，核对返回的任务编号后批准并执行。服务会拒绝写入受保护文档。保护成功时，回执中的结果为整数 `1`，记录执行当时的加锁动作。用 `file protected` 查询当前处于只读锁定状态的文件名。

Revoking a pending task cannot remove an applied lock. Only the human operator can explicitly unlock the document using `file unprotect demo`. The Agent has no unlock operation. If the outcome is uncertain, reboot with the same volume and check both the task and the protected list before doing anything else.

撤销待执行任务无法解除已生效的只读锁。只有人类操作员可以显式执行 `file unprotect demo` 解锁文档。代理没有解锁操作。若结果未决，使用原卷重启，先核对任务与受保护文件列表。

Grant expiry is checked on admission under the writer lock after the worker returns. A queued request must still qualify. Admitted work may finish after expiry. Old grants stay visible for audit, but cannot be used on a rewritten document. The panel assumes alpha. Once beta has task history, use the console for all tasks on that volume.

执行端在收到工作进程回包后持写锁核对期限，排队期间到期则拒绝。已准入的操作可以在期限结束后完成。旧授权留作审计，不能用于改写后的文档。图形面板仅识别 alpha，卷内一旦有 beta 任务历史，请使用控制台管理该卷。

## Task states and desktop / 任务状态与桌面

A new task is `draft`. The operator may approve it once (`approved`) or revoke it before execution (`revoked`). Writing a document again invalidates its drafts and approvals even if the bytes are identical. The volume holds up to 32 files and 128 tasks. A `done` receipt gives the document size (1–80 bytes), the protection result (1) or the available memory in MiB (including zero). After `uncertain`, reboot with the same volume and check `task show ID`. Only completed tasks have receipts.

新任务为 `draft`。操作员可批准一次（`approved`），也可在执行前撤销（`revoked`）。重写文档会使其草稿与已有授权失效，即使内容相同。卷最多容纳 32 个文档和 128 项任务。`done` 回执记录文档大小（1 至 80 字节）、保护结果（1）或可用内存（MiB，可为零）。遇到 `uncertain` 请使用原卷重启，再用 `task show ID` 核对，只有已完成任务才有回执。

On a supported guest, `desktop` opens the same task list. Select with the arrow keys. Press G to approve, X to revoke or R to run. Esc or 120 seconds without input returns to the serial console. Missing display or keyboard returns `unavailable`. The SDK uses a caller-supplied transport. Only the operator can list files. The service denies `file.list` to the Agent. In the original single-principal profile the Agent can still see document names associated with tasks in the shared task history.

在支持图形界面的来宾中，输入 `desktop` 即可打开同一任务列表。方向键选择，G 批准，X 撤销，R 执行。按 Esc 或 120 秒无输入后返回串口。缺少显示设备或键盘时返回 `unavailable`。SDK 使用调用方提供的传输函数。仅操作员可以列举文件，服务拒绝代理的 `file.list` 请求。在原单主体版本中，代理仍能通过共享任务历史看到任务关联的文件名。

## Replies and recovery / 响应与恢复

Successful replies have `ok` set to `true` and a JSON `data` value. A successful create does not authorize execution. Errors such as `{"ok":false,"error":"denied"}` use the following codes.

成功响应包含 `ok` 值 `true` 和 JSON 格式的 `data`。创建成功不授予执行权限。错误响应示例为 `{"ok":false,"error":"denied"}`，错误码如下。

| Code / 错误码 | Action / 处理方式 |
| --- | --- |
| `invalid` | Check syntax, name and ID / 检查语法、名称与编号 |
| `denied` | Check authority and task state / 核对权限和任务状态 |
| `unavailable` | Check service and device availability / 检查服务及设备可用性 |
| `timeout` | Check the Agent channel and task state / 检查代理通道及任务状态 |
| `full` | Check capacity before creating more tasks or files / 新增任务或文件前核查容量 |
| `uncertain` | Reboot with the same volume and inspect task history. Never replay automatically / 使用原卷重启后核对任务历史，禁止自动重放 |

If dispatch or reply encoding fails, the console reports `uncertain`. A broken output stream can leave the operator without a reply even after a state change. Check the existing task before taking further action. The SDK raises `ValueError` for bad arguments and `ProtocolError` for malformed responses. Transport exceptions propagate. Neither client retries.

派发异常或响应编码失败时，控制台报告 `uncertain`。输出中断时，即使未收到回包，状态也可能已经改变。先核对原任务再决定后续操作。SDK 参数非法时抛出 `ValueError`，响应格式异常时抛出 `ProtocolError`，传输异常向上传递。两种客户端均不重试。
