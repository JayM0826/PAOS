# Full · Check memory in one session / Full · 一次会话内查询内存

[Plan / 计划](../../management/PLAN-261-270.md) · [Decision / 决策](../../spec/adr/ADR-057-resident-task.md) · [Results / 实测](../../PROGRESS.md)

## Reproduce offline / 离线复验

Use a normal account in a private x86-64 Linux lab with Python, Pillow, OpenSSL, QEMU and OVMF. [Build and verify Full](BUILD.md). In the matching checkout set `image` to the absolute Full image path and `image_sha` to the independently reviewed image file digest. Check the [sample declaration](../../examples/meter245/README.md) against the pin below. The command creates a fresh 1 MiB synthetic disk, a disposable HTTPS server and a synthetic credential. No provider account is required.

使用私有 x86-64 Linux 台架的普通账户，准备 Python、Pillow、OpenSSL、QEMU 和 OVMF。[构建并核验 Full](BUILD.md)。在对应版本的仓库根目录，将 `image` 设为 Full 镜像绝对路径，`image_sha` 设为独立核准的镜像文件摘要。比对[应用声明样本](../../examples/meter245/README.md)与下方摘要。命令新建 1 MiB 合成盘、一次性 HTTPS 服务端和合成凭据，无需服务商账户。

```bash
set -euo pipefail
umask 077
lab=$(mktemp -d "$HOME/paos-resident.XXXXXXXX")
echo "$lab"
python3 -B -m distribution.standalone.resident_lab "${image:?}" "$lab/run" \
  --sha256 "${image_sha:?}" --app examples/meter245/meter.json \
  --pin aeac766f337a1d57ab41f247b0eeb1d87cff9c2cd7ca4c3cf305170dc5bac635
```

## Watch the keyboard sequence / 观察模拟按键

| Keys / 按键 | Expected behavior / 预期行为 |
|---|---|
| F8 → N → `demo` → F6 → `show memory` → F6 | Save this exact text in the root folder. / 将准确文本保存到根目录。 |
| A → R → B | Open the panel. Refuse the unapproved request and the zero budget. / 打开面板，拒绝未授权和零预算请求。 |
| G → R | Lock the sample and approve once. R asks the guest to classify it. The desktop waits for a reply. / 锁定样本并批准一次，按 R 让来宾发起分类，桌面等待回复。 |
| R | Confirm the proposed memory check. Expect a saved reading in MiB before shutdown. / 确认查询内存，关机前应显示保存的 MiB 读数。 |
| Restart / 重启 → F8 → A → R | With no forwarders, recover the same historical reading and token counts. Refuse a repeat. / 关闭转发后恢复同一历史读数与用量，拒绝重复执行。 |

For a pass, require exit code zero and inspect both files under `$lab/run`. Compare the panel frames, serial receipts and `report.json`. Both boots should finish on generation 8 with unchanged disk digest and zero writes during recovery. In `lab.json`, expect `source=fixture`, `channels_complete=true`, 48 input tokens and 1 output token. The fixture uses the provider name inside its private TLS environment. These reports cannot establish a real provider call.

通过条件包括退出码为零，并须核查 `$lab/run` 下的两份文件。将面板图像、串口回执与 `report.json` 比对。两次启动都应结束于第 8 代，盘摘要相同，恢复阶段零写入。`lab.json` 应显示 `source=fixture`、`channels_complete=true`、输入 48 个令牌、输出 1 个令牌。替身在私有 TLS 环境中使用服务商域名。这些报告不能证明真实服务调用。

## Boundaries / 边界

In [260](DOC-260.md) an operator edited task state while the guest was off. Here the guest owns the entire transition. The host still supplies virtual devices, keyboard input, a private credential channel and restricted transport. For any separate authorized live trial, verify the endpoint and certificate, enforce one request and record operator evidence independently. Never use personal files. Stop on any failure. Preserve private evidence and unresolved entries without replay.

[第 260 批](DOC-260.md)由操作者在关机期间更新任务状态。本流程由来宾推进全部状态转换。虚拟设备、按键输入、私有凭据通道和受限传输仍依赖宿主。另行获准的真实联验须核对目的地与证书，限一次请求，单独记录操作者证据。不使用个人文件。失败即停，保留私有证据与未决状态，不重放。
