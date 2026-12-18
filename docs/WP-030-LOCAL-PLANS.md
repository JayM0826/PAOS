# Run a deterministic local pilot plan

For a named plan, Core checks the ordered prefix in the same SQLite write transaction as the requested step. Each preceding step must have a matching successful local invocation and run. A gap returns `CONFLICT` before charging quota or adding a run, including after restart. The CLI still checks current authorization on replay. This ordering rule applies to the named plan path only.

A receipt from the Linux daemon retains its transport binding. Even if its invocation, grant and derived run ID match a step, the direct plan path excludes that receipt when calculating progress. A successful daemon request cannot unlock the next step.

Core also checks whether each previous grant still permits replay at the transaction time, even if a caller requests a later step directly. A revoked or expired grant stops the requested step and records a denial. Earlier receipts remain intact and do not consume another call. Plan status reports historical completion independently of current authorization.

The local operator can explicitly submit a JSON file with a sequence of existing grant IDs and stable invocation IDs. Each step uses the existing simulated Celsius reading. Save this example as `temperature-plan.json` in UTF-8.

```json
{
  "format": "paos-local-plan-1",
  "plan_id": "plan:office",
  "steps": [
    {"invocation_id": "inv:room", "grant_id": "grant:room"},
    {"invocation_id": "inv:desk", "grant_id": "grant:desk"}
  ]
}
```

```sh
paos pilot.db init
paos pilot.db grant grant:room 120 1
paos pilot.db grant grant:desk 120 1
paos pilot.db run-plan temperature-plan.json
paos pilot.db plan-status plan:office
paos pilot.db task-center > task-center.html
```

The command validates the whole file before dispatch. A plan can contain 1–25 steps with distinct invocation IDs and occupy up to 32 KiB. The operator supplies each grant separately. Each step uses the existing Core authorization check and commits independently. When a step fails, the command stops before subsequent steps, prints a JSON report with the completed prefix and the first failure to standard output, and exits with code 1. File and format errors use the normal error output.

When retrying after a lost response or interrupted plan, reuse the same file and identifiers. The pilot rechecks authorization for each step and reuses an eligible saved receipt without charging quota again. A revoked grant stops the plan even if its earlier invocation completed. Each step appears as its own pilot run in the [Task Center](../applications/task-center/README.md). Scope is the trusted local CLI and the deterministic mock capability.

`plan_id` is optional. When supplied, Core binds it to the ordered list of invocation IDs and grant IDs before the first step. Formatting changes are allowed. A changed order or binding returns `CONFLICT` before executing anything. `plan-status` reports the definition's SHA-256, the number of consecutive steps with matching committed receipts and the next step, if any. It reads one consistent database view and also works on exported snapshots.

To save and inspect a named plan before starting it, run:

```sh
paos pilot.db stage-plan temperature-plan.json
paos pilot.db plan-status plan:office
paos pilot.db resume-plan plan:office
```

`stage-plan` requires a `plan_id` and records the definition without dispatching any step or charging quota. `plan-status` also shows the ordered invocation and grant IDs. Supply grants separately before explicitly starting the plan.

To prevent early execution, add `"not_before_utc": 1893456000` to a named plan before staging it. The value is a Unix timestamp in seconds (this example is 2030-01-01 00:00 UTC). PAOS binds this timestamp to the definition, shows it in `plan-status` and the Task Center, and returns `UNAVAILABLE` for an early invocation.

Run `paos pilot.db run-due 10` to attempt up to ten due, unfinished plans in timestamp and plan ID order. This runs once and accepts a limit of 1–25. Each step checks current authorization. A stopped plan is reported without preventing later plans in that batch from executing. A batch with any stopped plan exits 1 and still writes its JSON report. To continue after a returned cursor, pass its values as `run-due 10 <not_before_utc> <plan_id>`. Start without a cursor to retry earlier unfinished plans. Completed, canceled, future and manually staged plans without a timestamp are left out. A single plan can still be started with `resume-plan` or `run-plan`.

Run `paos pilot.db watch-due 15 10` to start a foreground scheduler. It attempts a batch immediately, then waits 15 seconds between batches. The interval accepts 5–3600 seconds, and the batch limit accepts 1–25 plans. It writes one startup line followed by one JSON line per nonempty batch. After reaching the end of the queue it starts again at the beginning, so blocked plans can proceed after their grants are supplied. Press Ctrl+C to stop. Restarting the command picks up unfinished due plans through saved receipts.

After a plan has been submitted, use `paos pilot.db resume-plan plan:office` with the active database even if the JSON file is missing. PAOS reads the saved definition and checks current grants from the first step. A still-authorized prior step returns its saved receipt without another quota charge. A blocked step stops execution and reports the reason. Anonymous plans resume by resubmitting the original file to `run-plan`.

Use `paos pilot.db cancel-plan plan:office` to stop an unfinished named plan. Canceling again returns the same state. Steps that committed before cancellation retain their receipts. Each new dispatch checks the plan and its grant in one write transaction, so a loaded plan stops at the next step if cancellation committed first. Further attempts return `CONFLICT`, and the task center shows the plan as canceled. Completed plans reject cancellation. Existing grants remain separately managed.

---

# 执行本地确定性试点计划

执行命名计划时，核心在当前步骤的 SQLite 写事务内检查前序步骤。每一步都须有匹配且成功的本地调用与运行记录。即使重启后，前序有缺口也会在扣减配额或新增运行前返回 `CONFLICT`。CLI 重放时仍检查当前授权。此顺序约束只适用于命名计划路径。

Linux 后台的回执保留传输绑定。即使调用、授权和派生的运行标识恰好与某一步相同，直接执行计划时也不会把该回执计入进度。后台请求成功不能解锁计划的下一步。

即使直接请求后续步骤，核心也会按事务取时复核每个前序授权是否仍允许重放。已撤销或过期的授权会阻止当前步骤并记录拒绝。保留前序回执且不再次扣额。计划状态单独反映历史完成情况，不代表当前授权。

本机操作者可以显式提交 JSON 文件。计划按顺序列出现有授权 ID 和固定的调用 ID，每一步都读取同一个已有的摄氏温度模拟能力。把以下示例以 UTF-8 保存为 `temperature-plan.json`。

```json
{
  "format": "paos-local-plan-1",
  "plan_id": "plan:office",
  "steps": [
    {"invocation_id": "inv:room", "grant_id": "grant:room"},
    {"invocation_id": "inv:desk", "grant_id": "grant:desk"}
  ]
}
```

```sh
paos pilot.db init
paos pilot.db grant grant:room 120 1
paos pilot.db grant grant:desk 120 1
paos pilot.db run-plan temperature-plan.json
paos pilot.db plan-status plan:office
paos pilot.db task-center > task-center.html
```

命令在派发前校验整个文件。计划可包含 1–25 步，调用 ID 各不相同，文件最大 32 KiB。授权由操作者另行提供。每一步沿用 Core 的授权检查并独立提交。某一步失败时，命令停止后续步骤，向标准输出打印已完成步骤及首个失败原因的 JSON 报告，退出码为 1。文件或格式错误使用正常的错误输出。

回复丢失或计划中断后，重试时沿用同一份文件和原标识。试点会重新核验每一步的授权，并复用仍获授权的历史回执，配额不会重复扣减。即使某步曾执行成功，授权撤销后也会让计划停下。[任务中心](../applications/task-center/README.md)把每一步显示为一条独立的试点运行。范围是可信本机命令行和确定性模拟能力。

`plan_id` 可选。提供后，Core 会在第一步执行前把它与有序的调用 ID 和授权 ID 列表绑定。可调整 JSON 排版，变更步骤顺序或绑定会在执行前返回 `CONFLICT`。`plan-status` 在一次只读事务中显示定义的 SHA-256、已有匹配回执的连续步骤数和下一步编号（如有）。也可从导出快照读取。

如果想先保存并检查命名计划，再决定何时执行，可使用：

```sh
paos pilot.db stage-plan temperature-plan.json
paos pilot.db plan-status plan:office
paos pilot.db resume-plan plan:office
```

`stage-plan` 要求提供 `plan_id`。它只登记定义，期间不会执行步骤或扣减配额。`plan-status` 也会列出每一步的调用 ID 和授权 ID。请在显式启动计划前另行准备授权。

要限制最早启动时间，请在登记命名计划前加入 `"not_before_utc": 1893456000`。该值是以秒为单位的 Unix 时间戳（示例对应 2030 年 1 月 1 日 00:00 UTC）。PAOS 将时间与定义绑定，在 `plan-status` 和任务中心显示它，提前执行会返回 `UNAVAILABLE`。

用 `paos pilot.db run-due 10` 按到期时间和计划 ID 顺序尝试至多 10 个已到期的未完成计划。命令只执行一批，数量可设为 1–25，每一步仍会核验当前授权。计划受阻时仍会处理同批其他计划，整批返回退出码 1 并输出 JSON 报告。返回游标时，可以用 `run-due 10 <not_before_utc> <plan_id>` 继续。省略游标可重新尝试前面未完成的计划。已完成、已取消、未到期和没有设置时间的计划不参与调度。单独启动一个计划仍可用 `resume-plan` 或 `run-plan`。

使用 `paos pilot.db watch-due 15 10` 启动前台调度。它立即尝试一批，之后每批间隔 15 秒。间隔可设为 5–3600 秒，每批可设为 1–25 个计划。启动时输出一行 JSON，此后仅在批次非空时输出一行 JSON。扫完队列后从头检查，因此补齐授权的受阻计划会再被尝试。按 Ctrl+C 停止。重新启动后，未完成的到期计划可利用已保存的回执继续。

提交计划后，可以在活动库上用 `paos pilot.db resume-plan plan:office` 续跑，即使原 JSON 文件已丢失。PAOS 读取保存的定义，从第一步开始核验当前授权。已执行且仍获授权的步骤返回原回执，无需再次扣配额。受阻步骤会停止执行并报告原因。匿名计划仍用 `run-plan` 重新提交原文件。

用 `paos pilot.db cancel-plan plan:office` 停止未完成的命名计划。重复取消会返回相同状态。取消前已提交的步骤保留回执。每一步在同一个写事务内检查计划状态和授权，因此即使进程已加载计划，取消先提交时也会在下一步停止。之后的执行请求会返回 `CONFLICT`，任务中心显示为已取消。已完成的计划拒绝取消，现有授权仍由操作者单独管理。

## Resuming a committed prefix / 续跑前核对已完成步骤

The writer checks for gaps and mismatched invocation bindings first, then reauthorizes every prior grant and the requested step. It verifies the fixed mock results and committed journals under that same lock. A damaged prefix stops the next step before charging. A revoked grant still returns `REVOKED`. Plan status and the task center use the same receipt checks. A skipped plan insert or cancellation update aborts instead of returning a false acknowledgement. See [plan tests](../crates/paos-core/src/plans.rs).

写入方先检查步骤缺口和调用绑定，再重新验证前序授权与当前步骤的授权。随后在同一写锁内核对固定模拟结果和已提交日志。前序记录损坏时，下一步在扣配额前停止。已撤销的授权仍返回 `REVOKED`。计划状态与任务中心也会核验回执。计划插入或取消更新被跳过时直接中止，避免误报成功。参见[计划测试](../crates/paos-core/src/plans.rs)。

<a id="plan-console"></a>

## Fixed QEMU console plan / QEMU 固定串口计划

G3/G6 · WP-030/060 · REQ-010/014/034/038 · ADR-021/028

Use the [two-boot lab](../distribution/README.md) on x86_64 or aarch64. The optional `plan` command uses the direct local CLI under UID 65534. The trusted fixture alone supplies the following ordered bindings for `paos-local-plan-1`, ID `plan:console`. Each grant permits one simulated call for 600 seconds.

在 x86_64 或 aarch64 上按[双启动实验](../distribution/README.md)操作。可选命令 `plan` 以 UID 65534 直接调用本地 CLI。仅由可信测试程序为 `paos-local-plan-1` 格式的 `plan:console` 提供以下有序绑定，每份授权在 600 秒内允许一次模拟调用。

| Phase / 阶段 | New grant / 新授权 | Invocation / 调用 | confirmed_steps | consumed_calls | completed_invocations |
| --- | --- | --- | --- | --- | --- |
| console-first | `grant:first` | `inv:first` | 0 → 1 | 1 | 1 |
| console-resume | `grant:second` | `inv:second` | 1 → 2 | 2 | 2 |

For each `PAOS_REPLY plan`, compare `before` and `after` (active `plan-status plan:console` around execution), `result` (stdout from `resume-plan plan:console`) and `totals` (subsequent `status` on `/state/paos/plan.db`).

逐次核对 `PAOS_REPLY plan` 中的 `before` 和 `after`（执行前后活动库的 `plan-status plan:console`）、`result`（`resume-plan plan:console` 的标准输出）和 `totals`（随后对 `/state/paos/plan.db` 执行的 `status`）。

1. Initialize the separate store, issue only the first grant and stage once. Expect exit 1, `stopped`, one fresh receipt and `failed.step=2` with `failed.code=PERMISSION_DENIED`. / 初始化独立库，仅发第一份授权，登记一次计划。预期退出码 1、状态 `stopped`、一张新回执，且 `failed.step=2`、`failed.code=PERMISSION_DENIED`。
2. Reopen the same store and read `before` **before** issuing only the second grant. Keep the stored definition and original first grant. Expect exit 0, `succeeded` and `failed=null`. The first receipt must match boot one except that `replayed` changes from false to true. The second must be newly committed with `replayed=false`. / 重开同一库，**先**读取 `before`，再仅发第二份授权。不重新登记计划或补发第一份授权。预期退出码 0、状态 `succeeded`、`failed=null`。第一张回执仅 `replayed` 从 false 变为 true，其余与首次启动一致。第二张必须是新提交的回执，`replayed=false`。

Reject unexpected state, changed receipts or extra charges. An expired or revoked first grant blocks replay even with one confirmed step. This local mock exercises recovery only. Offline fixtures cannot establish live QEMU results, physical hardware behavior, authenticated access or exactly-once external effects.

状态异常、回执不符或重复扣额均判失败。即使已确认一步，第一份授权过期或撤销仍会阻止重放。本地模拟仅检查恢复行为。离线样例无法证明 QEMU 实跑结果、实机行为、访问身份认证或外部副作用恰好执行一次。
