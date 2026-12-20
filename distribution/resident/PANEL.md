# PAOS 常驻桌面 / Resident desktop

## 操作 / Controls

| 按键 / Key | 操作 | Action |
| --- | --- | --- |
| 1–4 | 概览、设备、助理、服务 | Home, Devices, Assistant, Services |
| 5–8 | 权限、预算、历史、设置 | Permissions, Budget, History, Settings |
| A | 查看持续授权范围和两项预算 | Review standing access and both balances |
| Y / N | 在确认页 30 秒内单独按下并释放 Y 同意，按 N 或超时取消 | Press and release Y alone within 30 seconds to grant access. N or timeout cancels |
| Enter | 比较桌面端与已绑定 Edge 的可用内存 | Compare available memory on Desktop and the pinned Edge |
| R | 撤销持续授权 | Revoke the grant |
| W / P | 分别重启助理工作进程或界面进程 | Restart the assistant worker or viewer independently |
| T | 轮换身份并撤销授权 | Rotate identity and clear access |
| Q | 结束实验 | End the session |

使用来宾 USB 键盘，关闭大写锁定，逐键按下并释放，无需 Shift。先按 A 查看授权页。提前输入的 Y 不会生效。授权跨启动保留，按 R 撤销或轮换身份后需重新授权。耗尽任一预算都会阻止比较。界面不可用时仍可按 R、P 或 Q。

Use the guest USB keyboard with Caps Lock off. Press and release one key at a time without Shift. Open the review with A. A queued Y cannot approve a request. Access persists across boots until revoked or the identity rotates. Either depleted budget blocks the task. R, P and Q remain available if the viewer fails.

## 数字与权限 / Balances and scope

核心配额与助理模拟余额分别显示。比较任务使用隔离的线上模型模拟服务，每次调用要求余额至少 320 微美元，结算扣除 50 微美元。每次启动助理进程的六次评级共扣除 300 模拟微美元。重启界面不会触发评级。任务发送状态至 Micro 并保存结果。历史页仅显示累计完成次数、上次结果与相关计数。界面不显示原始内存数值、凭据、任意提示词或模型原文。

Core comparisons and the assistant's simulated balance are shown separately. The isolated online model fixture requires at least 320 micro-USD available per call and charges 50 on settlement. Six evaluations at each worker startup cost 300 simulated micro-USD in total. Restarting the viewer does not run evaluations. The task sends status to Micro and saves a result. History summarizes completions, the previous result and related counters. Raw memory readings, credentials, free-form prompts and model output stay outside the display protocol.

## 复验 / Verification

```sh
python3 -B -m unittest -v distribution.resident.test_panel
```

在 Linux 构建端安装 Pillow 和文泉驿微米黑。构建时复用[助理绘图组件](../assistant/assets.py)生成 800×600、1200×900 双语页面和动态字段字形。来宾使用标准库和 [Fabric 帧缓冲检查](../fabric/panel.py)合成画面。控制器独占键盘，向独立进程的私有管道发送有界状态快照，等到单字节绘制回执后再清空旧按键并开始读取。进程共用来宾用户，协议只读不等于操作系统级沙箱。

On the Linux builder, install Pillow and WenQuanYi Micro Hei. The [assistant artwork](../assistant/assets.py) generates bilingual pages and glyphs at 800×600 and 1200×900. Guest rendering uses the standard library and [Fabric framebuffer checks](../fabric/panel.py). The controller owns keyboard input. It sends bounded snapshots to a separate process over a private pipe, waits for a one-byte frame acknowledgment, then drains old input and arms the keyboard. The read-only protocol separates lifetimes. Both processes share the guest UID and have no independent OS sandbox.

离屏测试覆盖九种画面、字段更新、异常资源与非公开字段拒绝、按键时序及真实子进程管道的退出和重启。主机测试用替代进程确认管道，来宾显示、真实按键和持久化须分别验证。

The host suite covers nine views, changing fields, damaged assets, rejected non-public fields, input timing and a real subprocess pipe with a stand-in receiver for crash and restart checks. Guest rendering, physical input and persistence require separate verification.

## 核对实测画面 / Check captured screens

在构建该镜像的源码版本、字体和 Pillow 版本下执行。第一个命令验证首次启动的完整 smoke 截图，第二个命令只核对到持续授权页，适用于长时间试验的首次启动。最后一条命令用合成画面检验错误余额和截断截图的拒绝路径。

Use the source revision, fonts and Pillow version that built the image. The first command checks a complete first-boot smoke run. The second checks the prefix through the standing permission screen on a fresh long-running trial. The last uses synthetic frames to test rejection of stale balances and truncated images.

```sh
python3 -B -m distribution.resident.test_frames "$smoke/boot-00"
python3 -B -m distribution.resident.test_frames --approval-only "$soak/boot-00"
python3 -B -m unittest -v distribution.resident.test_frames
```

核对器仅读取采集目录中的 `desktop.log` 与 P6 截图。它从事件推算推荐节点、授权状态、核心配额与模拟余额，重绘后逐像素比较全屏，包括留白。串口未报告工作进程号和轮换后的设备标识，因此这两项从字形反读，可检查格式、一致性与标识变化，不能独立证明进程或设备身份。画面核对不能证明真人授权、任务执行或持久化。

The checker reads only `desktop.log` and P6 captures in the trial directory. It reconstructs the recommendation, grant, Core quota and simulated balance from events and compares all screen pixels including margins. The serial stream omits the worker PID and rotated device ID. Reading their glyphs checks formatting, consistency and ID change without independently establishing process or device identity. Frame checks cannot establish human consent, task execution or persistence.
