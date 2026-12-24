# Full Home · Personal workspace / 个人工作区

[Roadmap / 路线](../../ROADMAP.md) · [Acceptance / 验收](../../management/PLAN-291-320.md) · [Storage / 存储](../../spec/adr/ADR-060-home-runtime.md) · [Evidence / 证据](../../PROGRESS.md)

## Boot and keep your work / 启动与保存

Use an ordinary user on a private Linux x86-64 machine with Python, Pillow, QEMU and OVMF. [Build the bundle](BUILD.md) or use the verified offline archive. From the source root set `image` to the absolute path of the Full USB image and `sha` to its independently checked SHA-256. Keep the directory private and use synthetic documents. The harness creates ordinary files only.

在私有 Linux x86-64 台架以普通用户准备 Python、Pillow、QEMU 和 OVMF。[构建镜像](BUILD.md)或使用核验过的离线包。在源码根目录将 `image` 设为 Full USB 镜像绝对路径，`sha` 设为经独立核对的 SHA-256。目录保密，仅用合成文件。工具只创建普通文件。

```bash
set -eu
umask 077
lab=$(mktemp -d "$HOME/paos-home.XXXXXXXX")
echo "$lab"
python3 -B -m distribution.standalone.ram_home_vm "${image:?}" "$lab/ram" --sha256 "${sha:?}"
python3 -B -m distribution.standalone.home_vm "$image" "$lab/restart" --sha256 "$sha" --tasks 2
```

The first command verifies Chinese composition on a diskless desktop. The second keeps one new journal through two USB boots. Inspect the saved grant, task history, refused repeats, new task and Meter reading. For the full workload use a new evidence path and `--tasks 100`. Preserve failed runs. A short run is not a stress test.

第一条命令核验无数据盘桌面的中文组句。第二条命令使用同一新日志卷启动两次，检查保留的授权、任务历史、拒绝重放、新任务及 Meter 读数。全量负载使用新证据目录和 `--tasks 100`。保留失败现场，短复验不记作压力测试。

## Interactive use / 手动体验

On a local Linux desktop with a GTK-enabled QEMU, a local X11 or Wayland display and a filesystem with user extended attributes, the following commands open the same workspace twice. Use the private `lab` above. Save at least one file before the first shutdown. Return to the dashboard with Esc and use Q to power off. Stop on an error and preserve the directory. Only use `--fresh` with a new directory. Resume checks the image pin and requires a nonempty journal. The display launcher is distinct from the automated harness.

在支持用户扩展属性的 Linux 文件系统上，使用支持 GTK 的 QEMU 及本地 X11 或 Wayland 显示。沿用上面的私有目录。首次关机前至少保存一个文件，按 Esc 回到仪表盘，按 Q 关机。异常时保留现场。仅首次新建目录使用 `--fresh`。再次启动时检查镜像摘要及非空日志。窗口启动器与自动验收工具分开运行。

```bash
python3 -B -m distribution.standalone.play_home "$image" "$lab/personal" --sha256 "$sha" --fresh
python3 -B -m distribution.standalone.play_home "$image" "$lab/personal" --sha256 "$sha"
```

## Controls / 操作

| Keys / 按键 | Result / 效果 |
|---|---|
| F8 · W | Switch between root and work. / 在根目录与工作目录间切换。 |
| N · name · F6 · text · F6 | Save a new file. Use lowercase letters and digits for the name. / 新建并保存文件，文件名限小写字母与数字。 |
| Tab while editing / 编辑中 | Compose a complete phrase, e.g. `cha wenjian`, `cha yingyong`, `cha chuliqi`. Unknown input stays unchanged. / 将完整拼音组句为「查文件」「查应用」「查处理器」。词表外输入保持原样。 |
| A · G · R | Inspect a saved request, approve it and run once. / 查看已存请求，授权并执行一次。 |
| X | Revoke before execution or cancel a pending request. An ambiguous dispatch stays locked. / 执行前撤权，或取消等待。未决请求继续锁定。 |
| N in task view / 任务面板 | Request another draft from the source. Review the action again. / 从来源新建草稿，重新核对操作。 |
| F7 · H · ← → | Return to files, open history, browse by task ID. / 返回列表，打开历史，按任务编号浏览。 |
| F9 · I · G · R | Install the built-in Meter declaration, grant and read memory through Core. / 安装随镜像提供的 Meter 声明、授权并经 Core 读取内存。 |

## Boundaries / 限制

No data disk means temporary RAM storage. An offline persistent boot needs one dedicated 1 MiB virtio disk with serial `paos-home`, initialized by `journal.blank()`. No batch-specific DMI or injected Meter file is required. QEMU still supplies hardware and firmware. The journal holds one local identity, Meter, two folders of up to eight short texts each (90 supported characters, names up to 12) and 128 ordered records. A full history rejects new approvals. There is no automatic pruning or migration. Retain the whole volume. Earlier experimental disks remain separate.

无数据盘时仅使用内存。离线持久启动需挂载一块由 `journal.blank()` 初始化的 1 MiB virtio 专用盘，序列号为 `paos-home`。无需批次专用 DMI 或注入 Meter 文件，硬件和固件由 QEMU 提供。日志保存一个本地身份、Meter、两个各限八份短文本的目录（正文限 90 个支持字符，文件名限 12 字符）以及 128 条有序记录。历史满后拒绝新授权。无自动清理和迁移，须保留整卷。旧实验盘仍分开使用。

Only one recognized read action is accepted per request. Local counts use no model. Memory classification requires the [restricted network](EVENT-290.md), transmits only a fixed public sample and requires a separate confirmation. Only one classifier runs at a time. An independent local count can complete while it waits. The [native connector](NATIVE.md) requires a separately provisioned route and one-use credential. Neither is enabled by default. This is a virtual developer preview.

每个请求只接受一个已识别的只读动作。本地计数无需模型。内存分类使用[受限网络](EVENT-290.md)，只外发固定公开样本，执行前须再次确认。同一时间只接受一次分类派发，等待期间可执行独立的本地计数。[原生连接器](NATIVE.md)需要另行提供路由和一次性凭据，默认均未启用。当前为仿真开发者预览。
