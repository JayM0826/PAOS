# A memory check on the PAOS desktop / 在 PAOS 桌面检查设备内存

[Keyboard / 键盘](keyboard.py) · [Viewer / 视图](panel.py) · [QMP verifier / 屏幕核验](panel_check.py) · [UI independence / 界面独立](../../spec/adr/ADR-032-ui-independence.md)

## Try it / 操作

1. On the virtual USB keyboard, type `compare device memory` or `show memory usage`, then press Enter. Both requests compare available memory on Desktop, Edge and Server.
2. Read the permission screen. It shows the exact phrase, the guest test service, what the three devices will compare, the Micro status message, the saved receipt and the simulated charge. Press lowercase `y` to allow this run. A different confirmation key denies it.
3. Look for the device with the most available memory. The label, icon and highlighted node identify the same winner. The result shows 350 simulated micro-USD used and 650 remaining. The one-run grant has expired.
4. On a recovery boot, the blue view shows the previous recommendation from the saved receipt. No measurement or dispatch runs again. In the power-cut scenario only this restored view shows the winner.

1. 在虚拟 USB 键盘上输入 `compare device memory` 或 `show memory usage`，按回车。两个短句都用于对比桌面端、边缘节点和服务器的可用内存。
2. 查看独立授权页面，核对输入的短句、来宾内的测试服务、三机比较、Micro 状态通知、回执保存和模拟费用。按小写 `y` 仅授权这一次，其他确认键拒绝。
3. 查看可用内存最多的设备。名称、图标和高亮项均指向同一台设备。模拟预算已用 350 微美元，剩余 650 微美元，本次授权已撤销。
4. 恢复启动后，蓝色页面从已保存回执显示上次推荐，不重新测量或派发。断电实验中只在恢复页显示推荐结果。

## Verification boundary / 核验边界

The UI accepts only two public phrases and their prefixes during entry. It never renders arbitrary input, raw memory readings, credentials or model output. It displays the winner supplied by the service after the service verifies the fixed settlement totals. These totals are part of this one demonstration. Changes to the task or cost require new assets and tests. Authority, measurement, selection and persistence stay outside the viewer.

输入时只呈现两个公开短句及其合法前缀。界面不显示任意输入、原始内存读数、凭据或模型原文。服务核对固定结算金额后把获选设备交给界面。预算数字仅适用于这次演示，修改任务或费用须更新资源和测试。授权、测量、选机和持久化均由界面之外的服务负责。

The [builder](assets.py) uses the PC Live font and palette to prepare 800×600 and 1200×900 artwork. The guest reuses Fabric's Linux x86_64 framebuffer checks and updates only the text field between keystrokes. GUI code uses the Python standard library in the guest. It runs as a separate process with the same guest UID as the service. This demonstrates separate lifetimes without claiming an application sandbox.

[构建工具](assets.py)沿用 PC Live 字体与配色生成 800×600 和 1200×900 图像。来宾复用 Fabric 的 Linux x86_64 帧缓冲边界检查，连续按键间只更新输入区域。来宾图形代码只使用 Python 标准库，界面和服务分进程运行，共用来宾账户。本次展示生命周期分离，不证明应用沙箱隔离。

Recreate the offscreen checks on the Linux image builder with the same Pillow and WenQuanYi Micro Hei versions. Live [evidence](evidence.py) also requires exact QMP pixels for the independently checked request, phase and winner. A screenshot by itself cannot establish user consent or prove a durable commit.

在 Linux 镜像构建环境中使用相同版本的 Pillow 与文泉驿微米黑复验离屏测试。[实测证据](evidence.py)还须按独立核对的请求、阶段和获选设备逐像素比对 QMP 画面。单张截图不能证明用户已授权或回执已持久保存。

```sh
python3 -B -m unittest -v distribution.assistant.test_panel
```
