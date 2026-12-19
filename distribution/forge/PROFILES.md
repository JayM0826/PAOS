# Choose a prototype build / 选择原型构建方案

Run from the repository root with Python 3.11. Both commands print JSON and leave images untouched. / 在仓库根目录用 Python 3.11 运行。两个命令都输出 JSON，保留镜像原状。

```sh
python -B -m distribution.forge.catalog list
python -B -m distribution.forge.catalog plan --profile full --target qemu-x86_64 --role desktop --ui panel
python -B -m distribution.forge.catalog plan --profile micro --target mps2-an385 --role indicator --ui none --omit diagnostics
```

| Profile / 规格 | Target / 目标 | Role / 实验分工 | UI / 界面 | Selected runtime / 所选运行组件 |
| --- | --- | --- | --- | --- |
| full | qemu-x86_64 | desktop | panel | Desktop node and separate panel / 桌面节点与独立面板 |
| full | qemu-x86_64 | server | none | Server node, PAOS CLI and libraries / 服务节点、PAOS 命令行及依赖库 |
| edge | qemu-x86_64 | collector | none | Edge sampler / Edge 采样节点 |
| micro | mps2-an385 | indicator | none | Bare-metal indicator with optional diagnostics / 裸机指示器，可裁剪诊断功能 |
| full | x86_64-pc | desktop | panel | PC Live sessiond, guest with built-in graphics and CLI / PC Live 会话服务、内置图形的 guest 及命令行 |

Here `qemu-x86_64` selects [Constellation](../constellation/build.sh) direct Linux boot on q35 with 768 MiB and volatile state. Its three node variants install as `/bin/node`. The 512 MiB [ISO lab](../../hardware/targets/qemu-x86_64.json) uses a separate recipe. [PC Live](../pc/build.sh) boots via EFI. The drivers list identifies requested functions, including built-ins. The builder must resolve module dependencies and bind the actual target revision, kernel, drivers, components and digest to each artifact.

这里的 `qemu-x86_64` 选择 Constellation 的 q35 直启 Linux 方案，使用 768 MiB 内存和易失状态。三个节点变体都安装为 `/bin/node`。512 MiB 的 ISO 实验另有构建方案。PC Live 经 EFI 启动。驱动列表包含所需的内建功能。构建器还须解析模块依赖，为产物绑定实际目标修订版、内核、驱动、组件及摘要。

## Trimming / 裁剪

Choose a headless row to exclude the panel and display drivers. All four selectors are mandatory. Only Micro can omit `diagnostics`. Its planned `VERSION` reply changes from the fixed `INFO PAOS-MICRO 1` to `DENIED`, without revealing sample data. Removing any dependency or required behavior, an unknown or duplicate omission, or an unsupported combination fails with exit 2 and no plan. Python callers use `resolve(profile, target, role, ui, omit=())` with a list or tuple of names and receive a dictionary or `ValueError`.

选择无图形行可排除面板和显示驱动。四项参数均必填。仅 Micro 允许移除 `diagnostics`，预期 `VERSION` 响应由固定的 `INFO PAOS-MICRO 1` 变为 `DENIED`，均不泄露样本。移除任一依赖或必需行为、未知或重复的裁剪项、不支持的组合均导致退出码 2，且无计划输出。Python 接口如上，裁剪项用列表或元组传入，返回字典或抛出 `ValueError`。

## Evidence boundary / 证据边界

`required_behaviors` lists obligations from the [contract](../../spec/contract.json), [§4](../../spec/en/PAOS-Architecture-v0.5-en.md#s04) and [§40](../../spec/en/PAOS-Architecture-v0.5-en.md#s40). Full keeps trusted consent even without a GUI. Edge requires delegated task recovery. Micro retains its firmware boundary. All retain local authorization, revocation and safe offline behavior. `components` lists prototype selections only. Roles convey no permission. The catalog leaves `conformance` as `unverified`. Build inventory, independent boot, denial, recovery and [UI independence](../../spec/adr/ADR-032-ui-independence.md) require separate evidence.

`required_behaviors` 列出契约及[第 4 章](../../spec/zh/PAOS-Architecture-v0.5-zh.md#s04)、[第 40 章](../../spec/zh/PAOS-Architecture-v0.5-zh.md#s40)要求。Full 无图形界面仍需可信确认，Edge 需恢复受托任务，Micro 需保留固件安全边界。三者均须本地授权、处理撤权并安全离线。`components` 仅列出所选原型组件。实验分工不授予权限。合规状态始终为 `unverified`，构建清单、独立启动、拒绝、恢复和界面独立性均须另行验证。
