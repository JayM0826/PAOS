# PAOS Resident · 常驻三规格原型

[Architecture / 架构](../../spec/adr/ADR-042-resident.md) · [Build / 构建](IMAGE.md) · [Controls and trials / 操作与联验](RUN.md) · [Evidence / 证据核查](EVIDENCE.md) · [Results / 结果](../../PROGRESS.md)

Full and Edge boot the same UEFI image. Full runs a controller and a separate desktop. Edge runs headless. Both keep their own Rust Core process and writable volume. Micro boots a Cortex-M3 event loop. A completed task returns to the desktop, ready for another request.

Full 和 Edge 从同一份 UEFI 镜像启动。Full 运行控制器和独立桌面，Edge 无图形界面。两端各自运行 Rust Core 进程，独占可写状态卷。Micro 启动 Cortex-M3 事件循环。任务完成后桌面继续等待下一次操作。

![Guest desktop after a comparison / 首次比较后的来宾桌面](../../assets/paos-resident.png)

## Try a session / 体验一次会话

In the [manual trial](RUN.md), press Enter before approval to see a denial. Press **A**, read the scope, then press **Y** to allow repeated comparisons with the enrolled Edge. Press **Enter** again. The desktop shows which machine has more available memory. The result can change. **6** shows the remaining budgets and **7** shows the completion count and latest result. **W** terminates the assistant worker to exercise recovery. **P** replaces only the panel. Compare again. Press **R**, then Enter to verify revocation. **T** rotates the local device label. **Q** stops the pair.

在[手动模式](RUN.md)下，先按回车观察未授权拒绝。按 **A** 阅读范围，再按 **Y**，允许与登记的 Edge 重复比较。再按**回车**，桌面显示哪台机器的可用内存更多。结果可能变化。按 **6** 查看剩余预算，按 **7** 查看完成次数与最近结果。按 **W** 强制结束助理工作进程，观察恢复。按 **P** 单独重启显示进程，再进行一次比较。按 **R** 撤销权限，按回车核验拒绝。**T** 轮换本机标识，**Q** 让两端有序停机。

| Component / 组件 | State and authority / 状态与权限 |
|---|---|
| [Controller / 控制器](guest.py) · [Panel / 界面](PANEL.md) | USB input remains with the controller. Only bounded display fields go to the renderer. / USB 输入由控制器持有，显示进程仅接收限定字段。 |
| [Identity / 身份](IDENTITY.md) · [Core / 核心](CORE.md) | Grants and task receipts survive guest restarts on the same volumes. Uncertain work blocks further dispatch. / 同卷重启保留授权和任务回执，未决任务阻断后续派发。 |
| [Assistant / 助理](ASSISTANT.md) | One declared phrase, six rating examples, a simulated reservation and a bounded result. An online provider needs authorized transfer and spending. A local model requires eligible hardware and explicit selection. / 一种声明指令、六个评级样例、模拟预留和限定结果。真实线上服务须获外发与费用授权，本地模型须硬件达标且显式选择。 |
| [Network / 网络](NETWORK.md) · [Micro](micro/README.md) | Discover Edge, open a fresh mutually authenticated connection and compare live samples. Edge updates its own memory-pressure indicator over a private UART and checks readback. / 发现 Edge，重新双向认证，比较实时采样。Edge 通过专用串口更新自身内存压力指示并回读。 |

## Reproduce / 复现

Use the [Debian build environment](IMAGE.md) as an ordinary user. Start at the repository root with `PAOS_CORE_CLI` pointing to a reviewed Linux x86-64 executable. Only use the disposable QEMU lab. The commands below create temporary directories and run an automated grant. Allow time for the cold starts. Run the four scenarios in order on a constrained host.

在 [Debian 构建环境](IMAGE.md)中使用普通账户。从仓库根目录运行，将 `PAOS_CORE_CLI` 指向已核验的 Linux x86-64 可执行文件。仅用于一次性 QEMU 实验。以下命令新建临时目录并自动完成实验授权。冷启动需要时间，资源受限时按顺序跑四个场景。

```bash
set -eu
: "${PAOS_CORE_CLI:?}"
export PAOS_CORE_CLI
python3 -B -W error -m unittest discover -s distribution/resident -t .
trial=$(mktemp -d)
mkdir "$trial/usb" "$trial/micro"
bash distribution/resident/image.sh "$trial/usb" "$PAOS_CORE_CLI"
bash distribution/resident/micro/build.sh "$trial/micro"
(cd "$trial/usb" && sha256sum -c image.sha256)
sha256sum "$trial/micro/indicator.elf"
for mode in smoke reconnect reboot soak; do
    mkdir "$trial/$mode"
    python3 -B -m distribution.resident.run "$trial/usb/paos-live-x86_64.img" \
        "$trial/micro/indicator.elf" "$trial/$mode" --approve --mode "$mode"
done
python3 -B -m distribution.resident.test_frames "$trial/smoke/boot-00"
python3 -B -m distribution.resident.evidence "$trial"/{smoke,reconnect,reboot,soak}
```

The four modes require 14 rounds with 115 successful comparisons in total. Only the timed run must span at least 1,800 seconds between its first and hundredth completion. CI repeats the smaller smoke scenario and pixel checks. The working state outlives guest restarts within a run and disappears when the launcher exits. Keep logs and captures private.

四个模式共要求 14 轮启动、115 次成功比较。长测单独要求第一次和第一百次完成相隔至少 1,800 秒。CI 重复交互冒烟和像素检查。工作状态在同一轮仿真中跨来宾重启保留，启动器退出后销毁。请妥善保管日志和截图。

This is an isolated prototype. Both Linux guests use x86-64. The HTTPS model is a loopback fixture, the indicator is simulated and the UART has no independent device authentication. Physical installation, board-specific boot, real inference, unattended multi-day service and power-loss durability remain outside the evidence.

这是隔离原型。两个 Linux 来宾均为 x86-64。模型由 HTTPS 回环服务模拟，指示器为模拟状态，串口没有独立设备认证。实机安装、原生板级启动、真实推理、多日无人值守运行和掉电持久性仍需独立验证。
