# Full desktop with Edge and Micro / Full 桌面与 Edge、Micro 联动

[Resumable workspace, F6 and F7 / 可续开工作区及 F6、F7](PERSISTENCE.md) · A clean interactive exit with access off can resume in workspace mode. / 交互模式正常退出且授权关闭后可用工作区模式续开。

For an offline **host preview** run `python -B tools/preview_desk.py` from the repository root with Python 3.11+ and Tk. It uses the same drawing code and synthetic reports. Home → Esc closes the preview. This shortcut has no OS boot, permission changes or live devices. Use `--check` for an in-memory rendering check.

**本机离线预览**使用 Python 3.11 以上版本和 Tk，在仓库根目录执行 `python -B tools/preview_desk.py`。使用同一绘制代码和合成报告，主页按 Esc 退出。预览不启动系统，不授权或操作设备。`--check` 只在内存绘制。

Use a trusted local Linux desktop as an ordinary user. Prepare the complete pinned bundle, Core reader and Bash `base` array in [Build once](README.md). Choose one authorized demo and a new private path outside the repository and bundle. Start each demo with `--fresh`, separate enrollment and synthetic data only. Keep the directory private. It holds the enrolled volumes. Neither mode calls an external model.

以普通用户在可信的本地 Linux 桌面上操作。按[一次构建](README.md)准备完整且已固定摘要的制品、核心读取器及 Bash 数组 `base`。任选一项获准演示，在仓库与制品外使用新的私有路径。两种模式首次启动使用 `--fresh`，各自独立登记，仅用合成数据。目录保有登记卷，请勿共享。两种模式均不调用外部模型。

## Local window / 本地窗口

Requires Python Tk (`python3-tk`) and a local X11 display such as `:0`. Wait for both guests and the Micro link, then focus the window. The host displays Full's QEMU VGA frame after each acknowledgement. Tap one key and wait for the next frame. Input goes through the private QMP socket pair to the virtual USB keyboard. No TCP listener, VNC, clipboard or command prompt.

需要 Python Tk（`python3-tk`）及本地 X11 显示（如 `:0`）。等待两台来宾与 Micro 链路就绪，点击窗口使其获得焦点。宿主在每次应答后显示 Full 的 QEMU 显存画面。每次轻按一个键，等到下一帧再操作。输入通过私有 QMP 套接字对送到虚拟 USB 键盘。无 TCP 监听、VNC、剪贴板或命令行入口。

```bash
"${base[@]}" "$D/interactive" --approve --fresh --mode interactive
```

| Keys / 按键 | Action / 操作 |
|---|---|
| F1, F2, F3, F4, F5 | Home, Notes, Insights, Devices, Files / 主页、便签、洞察、设备、文件 |
| 1–4 on Home / 主页 | Open an app / 打开应用 |
| a–z, 0–9, Space, Backspace, arrows / 方向键 | Edit session notes and select slots / 编辑本次便签、切换槽位 |
| ← → in Files / 文件 | Older or newer report / 查看更早或更新的报告 |
| Esc | Return to Home, then dashboard / 先回主页，再回仪表盘 |
| A, Y or N, Enter | On dashboard request permission, confirm or cancel, then compare / 在仪表盘请求授权、确认或取消，再按回车比较 |
| 1–9, O, N | Dashboard pages, older and newer on page 9 / 仪表盘翻页，第 9 页向前、向后查看 |
| R, Q | Revoke or quit from dashboard / 在仪表盘撤销或退出 |

Dashboard permission confirmation expires after at most 20 seconds. On page 9 with no reports, O and N keep the view empty. During confirmation N cancels. The runner requests shutdown after 100 completed comparisons, 200 inputs, 120 seconds idle outside confirmation or a window close. It never retries an unexpected denial. Collection lasts at most 900 seconds including boot after QMP connects, with the final 60 reserved for exit. A zero-task exit records no comparison. Private interactive frames use temporary memory-backed storage. Use only test text.

仪表盘授权确认最多等待 20 秒，超时取消。第 9 页暂无报告时，O、N 均保持空页，确认时 N 取消。完成 100 次比较、输入达到 200 次、非确认状态空闲 120 秒或关闭窗口都会请求关机。遇到意外拒绝不重试。QMP 连接后采集时间最多 900 秒，包含后续启动，最后 60 秒留给退出。零任务退出不计为比较成功。交互画面只暂存于私有内存文件系统。请只输入测试文字。

## [F8 Documents and F9 Apps / F8 文档与 F9 应用](EXPERIENCE.md)

Use these keys on the enrolled Full guest. The host preview keeps documents only in memory. A [USB-only boot](USB_CANDIDATE.md) without a state controller opens a local dashboard. F1 opens the volatile desktop. The optional [host report CLI](../inference/REPORT_SERVICE.md) and [offline advice demo](ADVICE.md) run separately. These desktop steps make no external calls, spend no money and operate no physical device.

以下按键用于已登记的 Full 来宾。宿主机预览仅在内存中保留文档。[仅从虚拟 U 盘启动](USB_CANDIDATE.md)且无状态卷控制器时，系统进入独立的内存仪表盘，按 F1 可进入易失工作区。可选的[宿主机报告命令行工具](../inference/REPORT_SERVICE.md)与[离线建议演示](ADVICE.md)单独运行。以下桌面操作不实际外发、不付费、不操作实机。

| Keys / 按键 | Action / 操作 |
|---|---|
| F8 → N → `demo` → F6 | Create an empty document and enter the editor / 创建空文档并进入编辑器 |
| `paos` → F6 | Save the text and return to the list / 保存正文并返回列表 |
| ↑ ↓ → O | Select a document and open it / 选中文档并打开 |
| R → `demo2` → F6 | Rename the selected document from the list / 在列表中重命名选中文档 |
| D → Y or N | Delete the selected document or cancel / 确认删除选中文档或取消 |
| F7 | Cancel the current operation. An already created file remains. / 取消当前操作，已创建的文件仍保留 |
| F9 → ↑ ↓ | Select a built-in app in the [catalog](APP_CATALOG.md) / 在[目录](APP_CATALOG.md)中选择内置应用 |
| D or E / D 或 E | Disable or enable the app for this session / 本次会话内停用或启用应用 |
| X → Y or N, I | Confirm or cancel removal. I reinstalls the built-in app with saved data intact. / 确认或取消移除。按 I 重新安装内置应用，保留已存数据 |

F8 manages up to eight documents. Names use 1–12 lowercase ASCII letters or digits. Text allows up to 90 ASCII letters, digits or spaces. Use ←, → and Backspace to edit. Switching apps cancels pending deletion or removal. Save before shutdown. F5 remains a read-only report browser.

F8 最多管理八份文档。名称限 1–12 个小写英文字母或数字。正文最多 90 个英文字母、数字或空格。用左右键和退格键编辑。切换应用会取消待确认的文档删除或应用移除。关机前请保存。F5 仍用于浏览只读报告。

## Scripted demonstration / 脚本演示

```bash
"${base[@]}" "$D/showcase" --approve --fresh --mode showcase
python3 -B -m distribution.unified.check_showcase "$D/showcase"
```

Without Tk, the script enters `paos` in Notes, simulates consent and one comparison, visits Insights, Devices, Files, Notes and page 9, then quits. Inspect the 21 PPM frames under `launch-01`. Both modes require clean guest exits, live Micro and a matching stopped-volume audit before publishing `launch-01/evidence.json` and the final record. Showcase and still-authorized interactive exits are terminal. Use workspace mode for a revoked window checkpoint. Preserve any `pending` marker for inspection and never replay an interrupted demo.

脚本无需 Tk，在便签输入 `paos`，模拟授权并执行一次比较，依次查看洞察、设备、文件、便签和第 9 页后退出。可检查 `launch-01` 下的 21 张 PPM 画面。两种模式都要求来宾正常退出、Micro 仍在运行且停机双卷核验一致，随后才发布 `launch-01/evidence.json` 和终态记录。脚本演示与未撤权的交互退出不可续跑，已撤权的窗口检查点可用工作区模式续开。若留有 `pending` 标记，请保留供检查，禁止重放中断的演示。
