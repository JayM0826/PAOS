# Meter on the Full desktop / Full 桌面的内存应用

[Plan / 计划](../../management/PLAN-241-260.md) · [Sample / 样例](../../examples/meter245/README.md) · [Evidence / 证据](../../PROGRESS.md) · [F9 without Meter / 默认 F9](APP_CATALOG.md)

## What is installed? / 安装了什么？

F9 can register one reviewed declaration for a single available-memory reading. This opt-in QEMU workflow stores a local continuity identifier, declaration, pin, permission state and last reading together. An installation does not grant access. The identifier is random and local to one synthetic volume. It does not authenticate a person.

F9 可登记一份已审核的声明，能力限于读取一次可用内存。在显式启用的 QEMU 实验里，合成卷保存本地连续性标识、声明、核准摘要、权限状态和上次读数。安装不授权。随机标识只用于同一卷内的连续性核对，不能认证用户。

[Desk](desk.py) passes keyboard events to the [store](meter_store.py). Before dispatch it durably consumes the grant as `uncertain`. The [guest](meter_guest.py) verifies and leases a temporary registry entry. The trusted [worker](app_runtime.py) uses [Broker](app_broker.py) and a private Rust Core session. It checks the receipt before recording `done`. A worker failure after consumption blocks all actions on an uncertain record. Keep the volume private for diagnosis. Never retry automatically.

桌面把按键交给日志状态机。派发前先消耗授权并持久写入未决状态。来宾核验临时登记项并在持锁期间通过可信解释进程、代理和独立 Rust Core 会话执行。回执核验后才写入完成状态。消耗授权后若执行失败，未决记录禁止操作，保留私有卷供诊断，不自动重放。

The durable grant belongs to the desktop journal. Core grants are invocation-scoped. Revoking after completion records a local decision and preserves history. Revoking **before** execution tests a still-usable permission. Removal leaves a terminal record and any historical reading. Reinstallation, general packages, distributed revocation and protection against replacement of an entire volume are outside this exercise.

持久授权由桌面日志管理，Core 授权限单次调用。完成后撤权保留历史，执行前撤权才检验尚可使用的权限。卸载保留终态记录和历史读数。本实验不支持重装、通用软件包、分布式撤权或防止整卷替换。

## Reproduce / 复验

Use a non-root Linux account with the [Full build prerequisites](BUILD.md), QEMU x86-64, OVMF and Pillow. From the repository root, use the exact sample bytes and compare against a separately approved pin. Set `image` to an absolute path to your reviewed Full image and `image_sha` to its approved SHA-256. Never use a physical device. The harness creates two new 1 MiB test disks and issues real keyboard events. Each scenario forcibly stops one guest after revocation. Do not reuse an interrupted workspace.

在 Linux 普通账户下准备 Full 构建依赖、QEMU x86-64、OVMF 和 Pillow。在仓库根目录核对样例原始字节和独立核准摘要。将 `image` 设为已审查 Full 镜像绝对路径，`image_sha` 为其已核准 SHA-256。禁止使用实机磁盘。以下两组命令分别新建一块 1 MiB 虚拟盘，通过 QMP 发送键盘事件，各在撤权后强停一次。中断现场不得复用。

```bash
set -euo pipefail
umask 077
lab=$(mktemp -d "$HOME/paos-meter.XXXXXXXX")
app=examples/meter245/meter.json
pin=aeac766f337a1d57ab41f247b0eeb1d87cff9c2cd7ca4c3cf305170dc5bac635
echo "$lab"
python3 -B -m distribution.standalone.meter_vm "${image:?}" "$lab/run" --sha256 "${image_sha:?}" --app "$app" --pin "$pin"
python3 -B -m distribution.standalone.meter_vm "$image" "$lab/revoke" --sha256 "$image_sha" --app "$app" --pin "$pin" --revoke-before-run
```

| Boot / 启动 | Keys / 按键 | Visible state / 可见状态 |
|---|---|---|
| 1 | F9 I R G | Installed, run denied, grant once / 安装、拒绝运行、一次授权 |
| 2 | F9 R V R | Read MiB, revoke, deny new reading, forced stop / 读取、撤权、拒绝重读、强停 |
| 3 | F9 R X | Revoked, denied, removed / 恢复撤权、拒绝、移除 |
| 4 | F9 R | Removed and denied / 保持卸载、拒绝运行 |

M switches between Meter and built-ins. For the second scenario, boot 1 is identical. On boot 2 press F9 V R, then after the forced stop press F9 R. Both attempts must be denied with no historical reading. Compare the respective report.json, frames and logs. Keep raw evidence private.

M 切换 Meter 与内置目录。第二组实验首次启动相同，第二次按 F9 V R，强停后按 F9 R。两次均须拒绝且无历史读数。核对各自的 report.json、画面和日志，原始证据不公开。

Every boot still needs host-provided emulated hardware, the same declaration and approved pin over firmware, and the dedicated disk. Without the input set, startup in this mode fails closed. Ordinary desktop boots retain the original catalog. The F8 file volume is separate and unavailable in Meter mode. Edge and Micro do not include this UI.

每次启动都依赖宿主提供虚拟硬件、经固件传入的同一份声明及核准摘要和专用盘。专用模式缺失输入时拒绝启动。普通桌面保留原目录，Meter 模式不接入 F8 文件卷。Edge 与 Micro 不包含这套界面。
