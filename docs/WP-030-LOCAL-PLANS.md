# Run a deterministic local pilot plan

The local operator can explicitly submit a JSON file with a sequence of existing grant IDs and stable invocation IDs. Each step uses the existing simulated Celsius reading. Save this example as `temperature-plan.json` in UTF-8.

```json
{
  "format": "paos-local-plan-1",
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
paos pilot.db task-center > task-center.html
```

The command validates the whole file before dispatch. A plan can contain 1–25 steps with distinct invocation IDs and occupy up to 32 KiB. The operator supplies each grant separately. Each step uses the existing Core authorization check and commits independently. When a step fails, the command stops before subsequent steps, prints a JSON report with the completed prefix and the first failure to standard output, and exits with code 1. File and format errors use the normal error output.

When retrying after a lost response or interrupted plan, reuse the same file and identifiers. The pilot rechecks authorization for each step and reuses an eligible saved receipt without charging quota again. A revoked grant stops the plan even if its earlier invocation completed. Each step appears as its own pilot run in the [Task Center](../applications/task-center/README.md). Scope is the trusted local CLI and the deterministic mock capability.

---

# 执行本地确定性试点计划

本机操作者可以显式提交 JSON 文件。计划按顺序列出现有授权 ID 和固定的调用 ID，每一步都读取同一个已有的摄氏温度模拟能力。把以下示例以 UTF-8 保存为 `temperature-plan.json`。

```json
{
  "format": "paos-local-plan-1",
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
paos pilot.db task-center > task-center.html
```

命令在派发前校验整个文件。计划可包含 1–25 步，调用 ID 各不相同，文件最大 32 KiB。授权由操作者另行提供。每一步沿用 Core 的授权检查并独立提交。某一步失败时，命令停止后续步骤，向标准输出打印已完成步骤及首个失败原因的 JSON 报告，退出码为 1。文件或格式错误使用正常的错误输出。

回复丢失或计划中断后，重试时沿用同一份文件和原标识。试点会重新核验每一步的授权，并复用仍获授权的历史回执，配额不会重复扣减。即使某步曾执行成功，授权撤销后也会让计划停下。[任务中心](../applications/task-center/README.md)把每一步显示为一条独立的试点运行。范围是可信本机命令行和确定性模拟能力。
