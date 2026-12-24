# Full · Receive a classification notice / Full · 接收分类通知

[Plan / 计划](../../management/PLAN-281-290.md) · [Decision / 决策](../../spec/adr/ADR-059-event-service.md) · [Results / 实测](../../PROGRESS.md)

New blank event volumes now use [Home](HOME.md). Old event journals retain the one-task reader. The labels below describe the restricted network experiment, not the default offline session. / 新空白事件卷使用 [Home](HOME.md)。已有事件日志沿用单任务读取路径。下列步骤仅用于受限联网实验，默认离线会话不提供该网络。

## Reproduce offline / 离线复验

Use a normal account in a private x86-64 Linux lab with Python, Pillow, OpenSSL, QEMU and OVMF. [Build and verify Full](BUILD.md). In the matching checkout set `image` to the absolute Full image path and `image_sha` to the independently reviewed image file digest. Check the [sample declaration](../../examples/meter245/README.md) against the pin below. The command creates a fresh 1 MiB synthetic disk, a disposable HTTPS server and a synthetic credential. No provider account is required.

使用私有 x86-64 Linux 台架的普通账户，准备 Python、Pillow、OpenSSL、QEMU 和 OVMF。[构建并核验 Full](BUILD.md)。在对应版本的仓库根目录，将 `image` 设为 Full 镜像绝对路径，`image_sha` 设为独立核准的镜像文件摘要。比对[应用声明样本](../../examples/meter245/README.md)与下方摘要。命令新建 1 MiB 合成盘、一次性 HTTPS 服务端和合成凭据，无需服务商账户。

```bash
set -euo pipefail
umask 077
lab=$(mktemp -d "$HOME/paos-event.XXXXXXXX")
echo "$lab"
python3 -B -m distribution.standalone.event_lab "${image:?}" "$lab/run" \
  --sha256 "${image_sha:?}" --app examples/meter245/meter.json \
  --pin aeac766f337a1d57ab41f247b0eeb1d87cff9c2cd7ca4c3cf305170dc5bac635
```

## Follow the demonstration / 跟随演示

The harness sends the keys below. It delays TLS forwarding until it observes the return to Documents. This ordering tests navigation while classification is pending. It does not measure normal provider latency.

台架发送下列按键，观察到返回文档列表后才放行 TLS 转发。这一受控顺序验证等待期间的导航行为，不能用于测量服务商的正常延迟。

| Keys / 按键 | Expected behavior / 预期行为 |
|---|---|
| F8 → N → `demo` → F6 → `show total memory` → F6 | Save the sample in the root folder. / 在根目录保存样本。 |
| A → R → B | Inspect the proposed action. Check refusal without approval and with zero budget. / 查看建议操作，核对未授权及零预算时的拒绝。 |
| G → R → F7 | Approve one request, start it and return to Documents. / 批准一次请求，启动后返回文档列表。 |
| Wait / 等待 | Look for a classification notice without pressing P. The list retains focus. No measurement has run yet. / 无需按 P，等待分类通知。列表保留焦点，尚未执行采样。 |
| A → R | Reopen the result and confirm one Core measurement of total memory in MiB. / 重开结果，确认通过 Core 查询一次总内存，单位为 MiB。 |
| Restart → F8 → A → R / 重启 → F8 → A → R | Recover the same reading and token counts without forwarding. Refuse a second execution. / 无转发恢复原读数和令牌用量，拒绝再次执行。 |

## Evidence / 证据

Require exit code zero and inspect `report.json` and `lab.json` in `$lab/run`. Compare serial receipts and screen frames. Check the banner separately from task frames. Verify zero P presses, generation 8 across restart, identical journal digest and zero recovery writes. Expect `source=fixture`, `channels_complete=true` and 48 input and 1 output tokens. Keep private evidence on failure and do not replay an unresolved attempt.

要求退出码为零，检查 `$lab/run` 下的 `report.json` 和 `lab.json`。比对串口回执和画面，通知横幅与任务画面分别核对。确认未按 P，重启前后均为第 8 代、日志摘要一致、恢复零写入。预期 `source=fixture`、`channels_complete=true`、输入 48 个令牌、输出 1 个令牌。失败时保留私有证据，不重放未决请求。

The isolated server uses the provider name. These files alone cannot demonstrate real provider access. An authorized live trial requires separate operator evidence of the endpoint, certificate verification and single credential release. Only the fixed public sample `show memory` and classification instruction may leave the guest. Keep personal files out of the lab.

隔离服务端使用服务商域名。仅凭上述文件不能证明访问过真实服务商。另行获准的线上联验须核对操作者提供的目的地、证书验证及单次凭据供应证据。来宾仅可外发固定公开样本 `show memory` 和分类指令。不得在台架中使用个人文件。

## Local tasks / 本地任务

Test each [local phrase](doc_task.py) on a separate fresh journal. Open the task with A, approve with G and run with R. X revokes the approval before execution. The two-boot command above covers the memory case only.

每条[本地短语](doc_task.py)用独立新日志测试。按 A 打开任务，按 G 批准，按 R 执行。执行前可按 X 撤权。上方双启动命令仅覆盖内存用例。

| Example / 示例 | Scope / 范围 |
|---|---|
| `count files` | Documents in root and work including demo / 根目录及工作目录内的文档，包含 demo |
| `count apps` | Installed built-ins including disabled ones / 已安装的内置应用，含已禁用应用 |
| `show cpu count` | Guest logical CPUs / 来宾逻辑 CPU 数量 |

Run the three local cases with fresh disks and no relay. Expect one document, five installed built-ins and one guest logical CPU. Run after setting the same variables as above. / 沿用上方变量，分别用新盘验证三种本地任务。无转发端点，预期一个文档、五个内置应用和一个来宾逻辑 CPU。

```bash
python3 -B -m distribution.standalone.count_lab "${image:?}" "$lab/counts" --sha256 "${image_sha:?}"
```
