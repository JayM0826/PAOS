# Desktop memory check / 桌面内存检查

[UI lifetime / 界面生命周期](../../spec/adr/ADR-032-ui-independence.md) · [Guest / 来宾端](panel.py) · [Build / 构建](panel_assets.py) · [Capture check / 截图核验](panel_check.py)

## What the screen shows / 画面含义

The desktop service starts one short-lived viewer for each snapshot. It passes a fixed phase on the command line. The viewer writes one bilingual frame to the virtual display, prints `PANEL <phase>` and exits. The service retains the task and contacts both peers while the first process is gone. A new process draws the result. Edge and Server never launch the viewer.

桌面服务为每次快照单独启动一个短时进程，通过命令行传入预定义状态。该进程将一帧双语界面写到虚拟显示器，输出 `PANEL <phase>` 后退出。服务保留任务，在第一个界面进程退出后与两个节点协作，再启动新进程绘制结果。Edge 与 Server 均不启动界面。

| Phase / 状态 | Desktop observation | 桌面观测 |
| --- | --- | --- |
| `READY` | Edge and Server discovered. The Server probe succeeded. Discovery alone grants no permission. | 已发现 Edge 与 Server，服务器探测通过。仅靠发现不能获得权限。 |
| `NORMAL` | Edge reports at least 20% available memory. Micro acknowledged task 1. | Edge 可用内存占比至少为 20%，Micro 已确认任务 1。 |
| `LOW` | Edge reports less than 20% available memory. Micro acknowledged task 1. | Edge 可用内存占比低于 20%，Micro 已确认任务 1。 |

The three rows describe responsibilities. A frozen frame is a snapshot. The removable viewer has no RPC, session, key or task API. It uses the same unprivileged guest account as the service. This exercise demonstrates separate process lifetimes. It does not establish sandboxing, grant independent application identities or prove GUI-free artifact trimming. The common USB image contains the optional panel assets for all three roles.

三行文字说明各节点的职责。保留在屏幕上的画面仅代表绘制时的状态。可替换的界面不调用远程服务，不处理会话、密钥或任务。界面与服务共用低权限来宾账户。本次验证进程生命周期分离，不证明应用沙箱隔离、独立应用身份或无图形镜像裁剪。共用的 USB 镜像含三种角色均可见的可选界面资源。

## Reproduce / 复核

Run in the Linux image builder with the same Pillow and WenQuanYi Micro Hei font used by PC Live. The builder generates compressed 800×600 and 1200×900 views. The guest uses the Python standard library, validates the x86_64 Linux framebuffer layout against the PC Live bounds and centers the largest matching view. Missing framebuffers, unsupported formats and invalid phases fail the display check.

使用构建镜像时的 Linux 环境，沿用 PC Live 的 Pillow 与文泉驿微米黑。构建时生成 800×600 和 1200×900 两种尺寸的压缩图像。来宾使用 Python 标准库，按照 PC Live 的边界核对 x86_64 Linux 帧缓冲布局，居中绘制可容纳的最大视图。帧缓冲缺失、格式不支持或状态无效时，显示检查失败。

```sh
python3 -B -m unittest discover -s distribution/fabric -p test_panel.py -v
python3 -B distribution/fabric/panel_check.py "$out" NORMAL
```

Set `out` to the QEMU output directory. Supply the independently checked task result from the [guest logs](EVIDENCE.md), using `LOW` for low memory. The second command compares the visible panel pixels of `ready.ppm` and `result.ppm` with the expected phases. Offscreen tests alone cannot establish that guest output reached the display. The screenshot check alone cannot authenticate a peer.

将 `out` 指向 QEMU 输出目录，传入由[来宾日志](EVIDENCE.md)独立核对的任务结果。内存偏低时改用 `LOW`。第二条命令按预期状态核对 `ready.ppm` 和 `result.ppm` 的面板像素。离屏单测不能单独证明来宾已显示画面，截图检查也不能单独证明对端身份。
