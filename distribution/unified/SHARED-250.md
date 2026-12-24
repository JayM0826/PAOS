# One volume for F8 and F9 / F8 与 F9 同卷恢复

[Design / 设计](../../spec/adr/ADR-055-shared-volume.md) · [Plan / 计划](../../management/PLAN-246-250.md) · [Evidence / 证据](../../PROGRESS.md)

## Question / 核心问题

Can an interrupted save drop an existing permission, or can removing an app delete a document? This offline Full experiment uses one 1 MiB synthetic journal. Every change commits the document folders, local continuity ID, Meter declaration, permission, task and receipt as a single version. Separate keyboard actions are separate commits. File access remains local to the desktop. Meter receives no document contents.

保存中断会丢失已有授权吗？卸载应用会删掉文档吗？本实验在离线 Full 使用一块 1 MiB 合成日志盘。每次变更将两个文档目录、本地连续性标识、Meter 声明、权限、任务与回执一起发布为同一版本。不同按键操作分别提交。文档读写在桌面本地完成，Meter 不接收文档内容。

## Reproduce / 复验

Start at the repository root on x86-64 Linux as a non-root user with QEMU, OVMF and Pillow. Follow the [builder](BUILD.md) to verify the bundle. Set `image` to the absolute path of its Full image and `image_sha` to the independently approved **image** digest. Review the exact [sample](../../examples/meter245/README.md) bytes and the declaration pin below before proceeding. The harness only creates new virtual media. No live model, personal volume or hardware is involved.

在 x86-64 Linux 仓库根目录用普通账户操作，准备 QEMU、OVMF 和 Pillow。按[构建指南](BUILD.md)校验构建包。设置 `image` 为 Full 镜像的绝对路径，`image_sha` 为经独立核准的**镜像文件**摘要。先复核[样例](../../examples/meter245/README.md)字节和下方声明摘要。工具只新建虚拟介质，不接入真实模型、个人卷或实机。

```bash
set -euo pipefail
umask 077
lab=$(mktemp -d "$HOME/paos-shared.XXXXXXXX")
echo "$lab"
python3 -B -m distribution.standalone.shared_vm "${image:?}" "$lab/run" \
    --sha256 "${image_sha:?}" --app examples/meter245/meter.json \
    --pin aeac766f337a1d57ab41f247b0eeb1d87cff9c2cd7ca4c3cf305170dc5bac635
```

| Boot / 启动 | Expected observations / 预期观察 |
|---|---|
| 1 | F8 creates demo with text `q`. F9 installs Meter, refuses a read and records a grant. Global generation 4. / F8 新建 demo，保存正文 `q`。F9 安装 Meter、拒绝未授权读取并记录授权。全卷第 4 代。 |
| 2 | Edit to `qx`. Kill the running VM after the new payload is synced but before publication. The prepared slot changes, generation 4 stays current. / 改为 `qx`。新内容同步后、提交标记发布前强停运行中的虚拟机。准备槽改变，当前版本仍为第 4 代。 |
| 3 | Reopen `q`, use the existing grant once, revoke, verify denial and uninstall. Global generation 8. / 重开 `q`，使用原授权一次、撤权、验证拒绝并卸载。全卷第 8 代。 |
| 4 | Meter remains removed and denied. Reopen `q` with no disk writes. / Meter 保持卸载且拒绝执行。零写入重开 `q`。 |

F9 displays Meter's own transition count (2 then 6 at rest). Compare it separately from the global generation in `report.json`. The host checks serial events, screen pixels and the exact unpublished bytes. Keep reports, logs, screenshots and the disk private. On failure preserve the directory. An uncertain dispatch never authorizes a replay.

F9 显示应用自己的状态代次（各阶段结束时为 2 或 6），与 `report.json` 的全卷代次分别核对。宿主检查串口事件、屏幕像素和未发布的精确字节。报告、日志、截图与磁盘均须保密。失败时保留现场，未决任务不允许自动重放。

## Limits / 边界

The host supplies the same reviewed declaration and pin on every boot, attaches the disk, sends keys and controls the stop. The VM uses a trusted worker and per-call Core session. Its local ID is not authenticated. The [older F9 lab](METER-245.md) and F8 disks stay separate. No migration, general filesystem, whole-volume rollback protection or physical durability is claimed.

宿主每次启动都提供同一份审定声明和摘要，挂载虚拟设备、发送按键并控制中断。来宾使用可信解释进程和单次 Core 会话。本地标识未做身份认证。旧版 F9 和 F8 实验盘仍隔离。本轮不迁移旧盘，未验证通用文件系统、整卷回滚防护或物理断电耐久性。
