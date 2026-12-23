# Full · 已保存报告 / Saved report

## 查看与授权 / Controls

在配有持久卷的 Full 来宾桌面按 **9** 查看[报告历史](HISTORY.md)。每次按 **9** 都回到最新报告。报告页底部显示“序号 / 总数”，例如 `1 / 2` 表示两份中的第一份，`0 / 0` 表示暂无记录。无状态的本机内存桌面、Edge 和 Micro 不提供此视图。

Press **9** on the persistent Full guest desktop to open [report history](HISTORY.md). Each press of **9** selects the latest report. The footer shows the report number and total. For example, `1 / 2` means the first of two reports and `0 / 0` means no reports yet. The standalone RAM desktop, Edge and Micro lack this view.

| 按键 / Key | 中文 | English |
| --- | --- | --- |
| **O**, **N** | 在报告页查看较旧、较新的记录。到两端后停在原处。 | Move older or newer on the report page. Stop at either end. |
| **P** | 重启界面，保留当前选择。来宾重启后重新校验，默认选择最新报告。 | Restart the panel and keep the selection. A guest reboot revalidates and selects the latest report. |
| **A**, **Y**, **N** | 未授权时按 **A** 阅读持续授权提示。单独按 **Y** 确认，**N** 取消。 | With access off, press **A** to review standing permission. **Y** alone confirms and **N** cancels. |
| **Enter** | 请求一次新比较，需核验授权和预算。成功后保存双方读数和告警，选中新报告。比较过程中通知 Micro。 | Request a new comparison subject to permission and budget checks. The comparison notifies Micro. Success saves the readings and flags and selects the new report. |
| **R**, **Q** | **R** 撤销后仍能浏览已有报告，发起新比较须重新授权。**Q** 退出。 | **R** revokes access. Existing reports stay readable and new comparisons require permission again. **Q** quits. |

翻页不会发起推理、采样、报告写入或 Micro 通知。后台设备发现仍按时运行。参见[其余桌面按键](../resident/PANEL.md)。

Navigation triggers no inference, sampling, report writes or Micro notifications. Scheduled discovery continues independently. See [other desktop controls](../resident/PANEL.md).

## 模拟费用 / Simulated charges

每次比较预留 320 微美元，成功后实际扣 50。助理每次启动或重启的评级扣 300。上次评级满 40 分钟后的首次请求会先重启助理复评，需要至少 620 微美元余额，其中 300 用于复评，320 用于任务预留。成功完成这次请求合计扣 350。时钟倒退也会触发相同的复评检查。仅打开报告或重启界面不会计费。

Each comparison reserves 320 micro-USD and settles 50 on success. Assistant startup or restart costs 300 for rating. The first request at least 40 minutes after rating restarts the assistant to renew that rating. It requires a balance of at least 620, covering the 300 rating and the 320 task reservation. A successful request then costs 350 in total. A clock rollback triggers the same check. Opening a report or restarting the viewer incurs no charge.

## 数据与边界 / Data and limits

[报告服务](REPORTS.md)在启动时核对本地用户数据与 Core 历史。Full 显示选中报告的已保存读数。可用内存向下取整到 MiB，比较使用 KiB，所以显示数字相同时仍可能选出一台设备。各端可用内存严格低于本机总量的 20% 时，页面用琥珀色标注该端。翻页时复用最近一次显示的授权状态，发起新比较前重新核验实际权限和余额。

The [report service](REPORTS.md) checks local user records against Core history at boot. Full shows the selected report's saved readings. The comparison uses KiB before rounding down to MiB, so equal displayed numbers may still have a winner. An amber label identifies each device below 20% available memory relative to its own total. Navigation reuses the last displayed grant status. New comparisons check live permission and funds.

只有报告页向界面进程传递报告编号、比较结果、两个 MiB 数值和两个告警标志，不传递摘要原文。界面不直接打开用户存储。查看报告的按键不能确认授权。独立的界面进程与控制器共用系统账号。

Only the report view receives the report number, comparison outcome, two MiB readings and two alert flags. The renderer receives no free-form summaries and does not open user storage. The shortcut cannot approve access. The viewer and controller run as separate processes under the same system account.

## 核验 / Verification

第一条命令使用合成输入。后两条命令分别读取两个独立私有目录里的本地 QMP 截图。核验端需使用与构建端相同版本的 Pillow 和文泉驿微米黑。

The first command uses synthetic inputs. The other two read local QMP captures from separate private roots. Match the build host's Pillow and WenQuanYi Micro Hei versions.

```sh
python3 -B -m unittest distribution.unified.test_panel distribution.resident.test_panel
python3 -B -m distribution.unified.test_panel "$once_root" --empty --confirm
python3 -B -m distribution.unified.test_panel "$smoke_root" --history
```

连续两次 `once` 的核验覆盖首次空页面、授权页、第一轮最后一张报告页和第二轮第一张报告页。两次显示的第一份报告须相同，授权状态可不同。未采集授权页时省略 `--confirm`。

For two consecutive `once` launches, check the initial empty page, consent prompt, last report frame from launch one and first report frame from launch two. Both views of the single saved report must match. Access may differ. Omit `--confirm` if consent was not captured.

另用新卷对首次 `smoke` 的 `launch-01` 截图单独核验 `--history`。两次比较后按 **O N N**，五帧依次显示 `1 / 1 → 2 / 2 → 1 / 2 → 2 / 2 → 2 / 2`，授权均开启。核验器逐像素复原各帧，对照前两帧检查翻页内容。结果不打印读数。结合启动日志和[卷审计](AUDIT.md)确认只有两项任务。模拟按键和截图不能独立证明人工同意或持久化。

Run `--history` separately on the first `smoke` launch of a fresh pair. In `launch-01`, two comparison captures followed by **O N N** must show `1 / 1 → 2 / 2 → 1 / 2 → 2 / 2 → 2 / 2`, all with access on. The checker reconstructs complete frames pixel for pixel and compares the three navigation results with the first two reports. It omits readings from its output. Use boot logs and the [volume audit](AUDIT.md) to confirm only two tasks completed. Simulated keys and screenshots alone cannot establish human consent or persistence.
