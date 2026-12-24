# Full · Check total memory asynchronously / Full · 异步查询总内存

[Plan / 计划](../../management/PLAN-271-280.md) · [Decision / 决策](../../spec/adr/ADR-058-async-task.md) · [Results / 实测](../../PROGRESS.md)

## Reproduce offline / 离线复验

Use a normal account in a private x86-64 Linux lab with Python, Pillow, OpenSSL, QEMU and OVMF. [Build and verify Full](BUILD.md). In the matching checkout set `image` to the absolute Full image path and `image_sha` to the independently reviewed image file digest. Check the [sample declaration](../../examples/meter245/README.md) against the pin below. The command creates a fresh 1 MiB synthetic disk, a disposable HTTPS server and a synthetic credential. No provider account is required.

使用私有 x86-64 Linux 台架的普通账户，准备 Python、Pillow、OpenSSL、QEMU 和 OVMF。[构建并核验 Full](BUILD.md)。在对应版本的仓库根目录，将 `image` 设为 Full 镜像绝对路径，`image_sha` 设为独立核准的镜像文件摘要。比对[应用声明样本](../../examples/meter245/README.md)与下方摘要。命令新建 1 MiB 合成盘、一次性 HTTPS 服务端和合成凭据，无需服务商账户。

```bash
set -euo pipefail
umask 077
lab=$(mktemp -d "$HOME/paos-async.XXXXXXXX")
echo "$lab"
python3 -B -m distribution.standalone.async_lab "${image:?}" "$lab/run" \
  --sha256 "${image_sha:?}" --app examples/meter245/meter.json \
  --pin aeac766f337a1d57ab41f247b0eeb1d87cff9c2cd7ca4c3cf305170dc5bac635
```

## Follow the simulated keys / 跟随仿真按键

| Keys / 按键 | Expected behavior / 预期行为 |
|---|---|
| F8 → N → `demo` → F6 → `show total memory` → F6 | Save the document at the root. / 在根目录保存文档。 |
| A → R → B | Review the local action and the fixed outbound sample. Expect denial before approval and with zero budget. / 查看本地操作和固定外发样本，未批准和零预算均应拒绝。 |
| G → R | Lock the sample, approve one request and launch classification. Watch for `pending`. / 锁定样本，批准一次请求并启动分类，观察等待状态。 |
| F7 → A | Return to Documents and reopen the task before collecting the result. / 返回文档列表，在领取结果前重开任务。 |
| P | Refresh until `classified`. Refresh does not resend. / 刷新至已分类。刷新不重发。 |
| R | Confirm one Core reading. Record the total in MiB. / 确认一次 Core 查询，记录总量，单位为 MiB。 |
| Restart → F8 → A → R / 重启 → F8 → A → R | Without forwarding, recover the saved value and usage. Expect refusal of a second execution. / 关闭转发后恢复保存的读数及用量，第二次执行应被拒绝。 |

In a separate offline case press X while pending to cancel. A request may already have left the guest. Cancellation cannot retract it. Keep the disk private and preserve the unresolved record. Never retry it.

另用独立离线用例在等待时按 X 取消。请求可能已经发出，取消无法撤回。保密保存磁盘和未决记录，不得重试。

## Inspect the evidence / 核对证据

Require exit code zero. Inspect `report.json` and `lab.json` under `$lab/run`. Compare the serial receipts with the screen frames. Expect at least eight task frames on the first boot and two on the second. Extra pending refreshes add frames. Both boots should end at generation 8 with identical disk digests and zero writes during recovery. Expect `source=fixture`, `channels_complete=true` and token counts of 48 input and 1 output. The isolated TLS fixture uses the provider name. These files cannot prove a live provider call.

要求退出码为零。在 `$lab/run` 下检查 `report.json` 和 `lab.json`，比对串口回执与画面。首次启动应至少八帧任务画面，第二次两帧，额外等待刷新会增加帧数。两次启动结束时均应为第 8 代，磁盘摘要一致，恢复阶段零写入。预期 `source=fixture`、`channels_complete=true`、输入 48 个令牌、输出 1 个令牌。隔离 TLS 替身使用服务商域名，报告无法证明真实线上调用。

## Other phrases / 其他短语

The desktop recognizes a [limited set of English requests](doc_task.py) such as `how much memory is free` and `show used memory`. The selected action stays local. The model receives only the fixed public sample `show memory` and classification instruction. Keep the public demo offline. Any separately approved live trial needs independent operator evidence. Never submit personal files.

桌面识别[有限的英文请求](doc_task.py)，例如 `how much memory is free` 和 `show used memory`。所选操作保留在本地，模型只接收固定公开样本 `show memory` 和分类指令。公开演示保持离线，另行获准的线上试验需独立操作者证据。禁止提交个人文件。
