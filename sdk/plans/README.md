# Review a tool proposal offline / 离线审核工具提案

Copy [paos_plan.py](paos_plan.py) to an empty directory outside the checkout. The example needs only Python 3.11+ and its standard library. It accepts a proposed label as an argument, reads one preview from standard input and prints commands for human review. It has no model connection, authority, or execution channel.

将 [paos_plan.py](paos_plan.py) 复制到仓库外的空目录。只需 Python 3.11 及其以上版本和标准库。示例从参数接收建议标签，从标准输入读取一次预览，仅打印待人工审核的命令。它不连接模型、不持有权限，也没有执行通道。

## Capture the plan / 获取计划

On a fresh Full [domain console](../../distribution/unified/AGENT_CLI.md), enter these lines. Save only the JSON reply to the second line as `plan.json` beside the script. Keep it private since it includes your original request.

在新建的 Full [域控制台](../../distribution/unified/AGENT_CLI.md) 逐行输入。只将第二行的 JSON 回复保存为脚本同目录的 `plan.json`。其中含有原始请求，请在本地妥善保管。

```text
file put note hello
plan ask alpha note How many bytes are in this document?
```

For an offline exercise use this synthetic preview instead. / 离线练习可直接保存这份合成预览。

```json
{"ok":true,"data":{"id":1,"actor":"alpha","name":"note","text":"How many bytes are in this document?","epoch":1,"version":1,"tools":["inspect","protect"],"label":null,"status":"preview","task":null}}
```

## Check the proposed label / 核对建议标签

Here `inspect` is a test input. The example only checks whether the preview offers it. The operator decides whether it matches the request. Do not pass untrusted model text to a shell.

这里的 `inspect` 是测试输入。示例只检查预览是否提供该操作，由操作员判断它是否符合请求。请勿将未经验证的模型文本交给命令行解释器。

Linux:

```sh
python3 -I -S -B paos_plan.py inspect < plan.json
```

Windows PowerShell:

```powershell
Get-Content -Raw -Encoding UTF8 plan.json | py -3 -I -S -B paos_plan.py inspect
```

Expected output / 预期输出

```text
Review selection | plan select 1 inspect
Only after approval | resource grant alpha file.inspect note 1 1 300
After checking grant G | plan run 1 G
```

1. In the same Full session compare `plan show 1` and `resource list` with the original request, actor, identity epoch, target and version. Enter the selection only if they match. Reject a mismatched action with `plan cancel 1`. For `unsupported`, the example prints only the refusal.
2. Review the selection before granting a single inspection valid for 300 seconds. Check `grant list` and replace `G` with the returned grant ID. Never pipe the output into a console. A grant and a plan have different IDs and lifetimes. Revoke unused grants separately with `grant revoke G`.
3. Expect five bytes for `hello`. Record the returned task ID `T` and check `task receipt T` after reboot. Plans expire with the session. Never replay an uncertain execution.

1. 在同一次 Full 会话中，用 `plan show 1` 和 `resource list` 核对请求、主体、身份代次、目标与版本。匹配后再输入选择命令。若操作不符合意图，用 `plan cancel 1` 取消。输入 `unsupported` 时示例只打印拒绝命令。
2. 先审核选择，再批准 300 秒内的单次检查。用 `grant list` 核对授权，将 `G` 替换为返回的授权号。禁止将输出直接传给控制台。授权与计划分别编号，生命周期也不同。未使用的授权需另行执行 `grant revoke G` 撤销。
3. `hello` 应返回 5 字节。记录返回的任务号 `T`，重启后用 `task receipt T` 核对。计划随会话结束失效。结果未决时切勿重放。
