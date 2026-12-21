# Full · 已保存报告 / Saved report

## 查看与授权 / Controls

在 Full 桌面的任一常规页面按 **9**，查看已保存的报告数和最近一份报告。首次没有记录时，页面明确显示空状态。按 **A** 阅读持续授权说明，单独按 **Y** 确认或按 **N** 取消，再按 **Enter** 比较可用内存。确认页会提示本机将保存双方读数和告警，并通知 Micro。用 **R** 撤销后，已有报告仍可查看，新的比较需要重新授权。切换页面和重启界面都不会触发采样。沿用[其余桌面按键](../resident/PANEL.md)。

Press **9** from any normal Full page for the saved count and latest report. An empty view appears before the first result. Press **A** to review standing permission, **Y** alone to allow or **N** to cancel, then **Enter** to compare available memory. The review explains local storage of readings and alerts and notification to Micro. **R** revokes future access. Saved reports remain readable and further comparisons need authorization. Page changes and panel restarts do not trigger measurements. [Other controls](../resident/PANEL.md) remain available.

## 模拟费用 / Simulated charges

每次比较预留 320 微美元，成功后实际扣 50。助理每次启动或重启的评级扣 300。上次评级满 40 分钟后的首次请求会先重启助理复评，需要至少 620 微美元余额，其中 300 用于复评，320 用于任务预留。成功完成这次请求合计扣 350。时钟倒退也会触发相同的复评检查。仅打开报告或重启界面不会计费。

Each comparison reserves 320 micro-USD and settles 50 on success. Assistant startup or restart costs 300 for rating. The first request at least 40 minutes after rating restarts the assistant to renew that rating. It requires a balance of at least 620, covering the 300 rating and the 320 task reservation. A successful request then costs 350 in total. A clock rollback triggers the same check. Opening a report or restarting the viewer incurs no charge.

## 数据与边界 / Data and limits

[报告服务](reports.py)在启动时核对本地用户数据与 Core 历史。Full 显示的是上次保存的读数。可用内存向下取整到 MiB，比较使用 KiB，所以显示数字相同时仍可能选出一台设备。各端可用内存严格低于本机总量的 20% 时，页面用琥珀色标注该端。告警仅在本机显示。授权状态反映当前权限，与历史结果分开。

The [report service](reports.py) checks local user records against Core history at boot. Full shows the last saved measurements. The comparison uses KiB before rounding down to MiB, so equal displayed numbers may still have a winner. An amber label identifies each device below 20% available memory relative to its own total. Alerts stay local. The grant indicator shows current access independently of the saved result.

只有报告页向界面进程传递报告编号、比较结果、两个 MiB 数值和两个告警标志，不传递摘要原文。界面不直接打开用户存储。查看报告的按键不能确认授权。独立的界面进程与控制器共用系统账号。

Only the report view receives the report number, comparison outcome, two MiB readings and two alert flags. The renderer receives no free-form summaries and does not open user storage. The shortcut cannot approve access. The viewer and controller run as separate processes under the same system account.

## 核验 / Verification

```sh
python3 -B -m unittest distribution.unified.test_panel distribution.resident.test_panel
python3 -B -m distribution.unified.test_panel "$root" --empty --confirm
```

第二条命令适用于同一工作目录下首次连续两次 `once` 启动的本地 QMP 截图。构建机需使用同版 Pillow 和文泉驿微米黑。它核对首次空页面、首次授权页、第一次启动最后一张报告页及第二次启动第一张报告页。若未采集授权页则省略 `--confirm`。核验器反读固定字形，逐像素复原整帧，再比较两次的保存内容，允许当前授权状态独立变化。报告数须为一。核验结果不打印内存读数，也不能单独证明持久化或人工同意，需结合[存储核查](audit.py)和启动记录。

The second command checks local QMP captures for the first two consecutive `once` launches under one root. Use the build host's Pillow and WenQuanYi Micro Hei versions. It checks the empty page, initial consent, the last report view from launch one and the first report view from launch two. Omit `--confirm` if consent was not captured. The checker decodes fixed glyphs, reconstructs each complete frame pixel for pixel, then compares saved fields while allowing current access to differ. Exactly one saved report is required. The output omits memory readings. Combine this with the [storage audit](audit.py) and boot logs to assess persistence. Screenshots alone cannot establish persistence or human consent.
