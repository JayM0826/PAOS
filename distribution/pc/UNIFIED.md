# PAOS PC Live · Offline acceptance / 离线验收

Batches 26–30 / 第 26–30 批 · [Build and QEMU guide / 构建与仿真](LIVE.md) · [PC overview / PC 概览](README.md)

Use this checklist for one x86_64 UEFI candidate at a time. Each section describes what to verify. Record the tested commit, environment and actual outcome for each check. An absent probe, skipped test or missing archive leaves that check open.

每次只核对一份 x86_64 UEFI 候选镜像。下文列出验收条件，逐项记录受测提交、环境和实际结果。缺少探针、跳过测试或缺少归档时，该项仍待验证。

## 1. Boot without serial diagnostics / 无串口启动

[26 · #192](https://github.com/JayM0826/PAOS/issues/192) · Follow [LIVE.md](LIVE.md) to reproduce the Linux CI lab. Keep the original instrumented boot. Require a second cold boot of the same read-only virtual USB image with fresh firmware variables, networking disabled and QEMU `-serial none`. Neither boot needs an internal disk or external state volume. Booting without a UART must leave the local display and keyboard usable. Removing a port during a session is untested.

按 [LIVE.md](LIVE.md) 复现 Linux CI 实验。保留原有带串口日志的启动。用同一份只读虚拟 U 盘镜像另做一次冷启动，使用全新固件变量、禁用网络并指定 QEMU `-serial none`。两次都无需内盘或外置状态卷。在缺少诊断串口时冷启动，本地显示和键盘仍须可用。未测试运行中移除串口。

- Wait for the guest home screen. Press `1` → `R` → `0` → `Q`, allowing each screen to settle. Check the memory page, sample ID advancing from 1 to 2, return to Home and guest-requested poweroff.
- 等待来宾主页出现。依次按 `1` → `R` → `0` → `Q`，每步等待画面稳定。核对内存页、快照编号从 1 增至 2、返回主页和来宾主动关机。
- Inspect the PC job and `boot.log`. Require the no-UART probe to match the image digest, detect USB reads without writes, check guest pixels and observe shutdown over QMP. Its screenshots are temporary. The serial log from the other boot cannot establish this result.
- 检查 PC 作业和 `boot.log`。无串口探针须核对镜像摘要、虚拟 U 盘有读取且无写入、来宾画面和 QMP 关机事件。该探针的截图只作临时检查，另一次启动的串口日志不能替代这些证据。

## 2. Read system status / 查看系统状态

[27 · #193](https://github.com/JayM0826/PAOS/issues/193) · [28 · #194](https://github.com/JayM0826/PAOS/issues/194)

Start a fresh instrumented USB boot. Press `4` for **System**, `R` to refresh, `L` for Chinese, `T` for the ASCII console and `Q` to shut down. Use the number row. The probe records this sequence as `4rltq`. Refresh must advance guest uptime even if every value stays the same. Language and text mode changes must reuse the refreshed snapshot. Text mode lasts until restart.

另起一次带诊断记录的虚拟 U 盘冷启动。用键盘数字行按 `4` 打开**系统**页，按 `R` 刷新、`L` 切换中文、`T` 退回 ASCII 文本控制台、`Q` 关机。探针将此顺序记为 `4rltq`。即使四项数值都没变化，刷新后的来宾运行时间也应递增。切换语言和文本模式均应沿用刷新后的快照。本次会话切至文本后，需重启才能恢复图形模式。

| Field / 字段 | Meaning in this guest / 来宾中的含义 | Isolated lab only / 仅限隔离实验的预期值 |
| --- | --- | --- |
| `interfaces` | Interfaces in `/proc/net/dev` excluding `lo`. This reveals no addresses, link health or reachability. / 从 `/proc/net/dev` 排除 `lo` 后的接口数。不提供地址、链路健康或可达性。 | 0 |
| `mounts` | Entries with a nonzero device major number in `/proc/self/mountinfo`. One device can have several mounts. / `/proc/self/mountinfo` 中主设备号非零的挂载记录数。同一设备可以有多条记录。 | 0 |
| `swaps` | Active entries in `/proc/swaps`, including swap files. / `/proc/swaps` 中启用的交换项数，含交换文件。 | 0 |
| `state_kib` | Configured capacity of the `/state` tmpfs in KiB. Usage and available system memory are separate quantities. / `/state` 内存文件系统的配置容量，单位为 KiB。已用空间和系统可用内存另计。 | 65536 |

After the console drops privileges, the adapter in `system_status.h` runs the fixed internal command `/bin/paos pc-status`. It accepts no user arguments, terminal input or inherited environment. Only standard streams reach the command. No shell, network request or disk selection is involved. The adapter limits the child to 64 MiB of address space and waits up to two seconds for a single ASCII line of at most 98 bytes, including the final newline.

控制台降权后，`system_status.h` 中的适配器只调用固定内部命令 `/bin/paos pc-status`。不接受用户参数、终端输入或继承的环境变量，只保留标准流。整个过程不调用命令解释器，不发起网络请求，不选择磁盘。子进程地址空间上限为 64 MiB，适配器最多等待两秒，仅接受一行 ASCII 输出，含末尾换行最多 98 字节。

The following is the expected internal reply for this isolated configuration. / 下行为该隔离配置下的预期内部响应。

```text
PC STATUS interfaces=0 mounts=0 swaps=0 state_kib=65536
```

Missing data, invalid syntax, overflow, stderr output, timeout or failed execution must invalidate all four fields. Check for an unavailable message and `--` on the graphical page. A failed refresh must clear the previous result. Press `R` to retry. Never interpret unavailable values as observed zeroes.

数据缺失、格式错误、溢出、标准错误输出、超时或执行失败时，四个字段均应失效。图形页应显示不可用提示和 `--`。刷新失败须清除上次结果。按 `R` 重试，不得把不可用当作实测为零。

## 3. Check the confirmation boundary / 核对确认时机

[29 · #195](https://github.com/JayM0826/PAOS/issues/195) · Start from a fresh boot. `A` requests the preset memory suggestion. Each launch consumes one of eight credits per boot even on cancellation. A launch cannot by itself grant a new memory read. Count launches, target reads and logical deductions separately.

从重新开机开始。按 `A` 请求预设的内存查询建议。每次开机最多派发八次，每次实际派发消耗一次额度，即使取消也不退回。派发本身不能授权新的内存读取。分别核对派发、目标读取和逻辑扣额。

From batch 32, `X` restarts the UI while the query service keeps its count. For a separate check, confirm one launched request, cancel a second by restarting the UI, then launch and cancel six more. The next request must report `reason=quota`. Inspect `session_probe.log` in CI separately from the original PC archive.

自第 32 批起，按 `X` 重启界面，查询服务保留已用次数。单独验收时，先确认一次已派发的请求，第二次在确认页重启界面取消，再连续派发并取消六次。下一次请求必须报告 `reason=quota`。在 CI 中单独检查 `session_probe.log`，与原 PC 归档分开复核。

| Case / 场景 | Acceptance / 验收条件 |
| --- | --- |
| A queued `Y` before the prompt is ready / 确认页就绪前已排队的 `Y` | Cancel the pending request. No grant or new target read. Use the controlled Linux terminal test to establish input order. / 取消待确认请求，不授权、不新增目标读取。用受控 Linux 终端测试确定输入时序。 |
| Repeated `A` or explicit `N` / 连按 `A` 或明确按 `N` | No automatic confirmation or extra launch from a buffered repeat. Keep manual navigation available. / 不得自动确认或因缓存的重复输入再次派发。仍可手动导航。 |
| Fresh `Y` after seeing the prompt / 看见确认页后重新按 `Y` | Within 60 seconds of `A`, recheck eligibility before a single local read. Press `1` and compare the same sample ID, time, total and available memory. / 在按 `A` 后 60 秒内重新核验资格，再执行一次本地读取。按 `1` 对照同一快照的编号、时间、总量和可用内存。 |
| Expired or withdrawn permission, missing model / 超时、撤权或模型缺失 | Deny the target read. An earlier result cannot authorize a retry. / 拒绝目标读取。旧结果不能授权重试。 |

The Linux pseudo-terminal tests in `test_confirmation.py` queue input during routing and while a frame is still being drawn. The tests control timing and the routing response. They cannot establish behavior for every physical keyboard. A rapid manual key sequence alone cannot show when the guest received each key.

`test_confirmation.py` 用 Linux 伪终端分别在路由期间和画面尚未绘制完成时排入按键。测试控制输入时机和路由响应，无法证明所有实体键盘的行为。仅凭手动快速按键也无法判断来宾实际收到每个按键的时间。

## 4. Review the integrated archive / 复核集成归档

[30 · #196](https://github.com/JayM0826/PAOS/issues/196) · Follow the [archive verification steps](LIVE.md) from the same trusted revision. Record the exact main commit, CI run and attempt, artifact ID, ZIP SHA-256 and the raw image SHA-256 from the successful PC job. Verify `SHA256SUMS`, both rebuild digests and the [offline candidate check](candidate.py). Keep the extracted `pc-live-x86_64` directory unchanged. A successful upload alone cannot establish acceptance.

在对应的可信修订上按[归档校验步骤](LIVE.md)操作。记录主线完整提交号、CI 运行与尝试次数、归档 ID、ZIP 摘要，以及成功 PC 作业给出的原始镜像 SHA-256。核对 `SHA256SUMS`、两次构建摘要和[离线候选检查](candidate.py)结果。保持解压后的 `pc-live-x86_64` 目录不变。上传成功不能单独证明通过验收。

1. Require exit 0 and `system=matched` from the integrated checker. Check the two samples, image digest and shutdown in `evidence/system.json`. Compare the **refreshed** sample with `system-en.png`, `system-zh.png` and `system-text.png` in the same directory. Read all four values on each screen. The first sample has no exported screenshot.
2. Check `tests.log` and the CI job for negative cases, early input and the no-UART boot. Check `evidence/question.json` for normal cancellation and confirmation. Review disk protection, rescue, graphics failure and receipt replay separately. Require both existing x86_64 and AArch64 lab regressions at the same source revision.

1. 集成版检查器须返回退出码 0 和 `system=matched`。核对 `evidence/system.json` 中的两次采样、镜像摘要和受控关机。将**刷新后**的快照与同目录的 `system-en.png`、`system-zh.png`、`system-text.png` 逐屏对照，核查四项读数。归档不保留首次采样的截图。
2. 从 `tests.log` 和 CI 作业核查异常用例、提前输入及无串口启动。检查 `evidence/question.json` 中的正常取消和确认。分别复核内盘保护、救援、图形故障和回执重放。要求原有 x86_64、AArch64 双架构实验在同一源码修订上回归。

## 5. Recovery and scope / 恢复与范围

On an unexplained write, boot entry change, missing evidence or failed recovery, stop the review and preserve the original diagnostics. Repeat the lab with fresh VM state. The [graphics fault probe](GRAPHICS.md) uses a separate diagnostic image. Diskless rescue uses a separate initramfs. The [two-boot receipt test](RECEIPTS.md) uses synthetic data on a disposable virtual volume. Neither direct kernel boot verifies the primary UEFI path. The default Live session remains offline and loses its RAM state at shutdown.

发现不明写入、启动项变化、证据缺失或恢复失败时，停止验收并保留诊断原件。使用全新的虚拟机状态重跑。[图形故障探针](GRAPHICS.md)采用独立诊断镜像，无盘救援使用单独的 initramfs。[两次启动回执测试](RECEIPTS.md)在临时虚拟卷上使用合成数据。救援和状态卷的内核直启都不能替代主镜像 UEFI 验收。默认 Live 会话仍断网，关机后内存状态清空。

[Physical readiness](READINESS.md) remains `blocked / not_run`. No physical activation, installation, signing, network access or release is authorized by this guide. An AArch64 lab run does not qualify an ARM PC.

[实机准入](READINESS.md)保持 `blocked / not_run`。本指南不授权实机激活、安装、签名、联网或发行。AArch64 实验结果不能用于认定 ARM 电脑已受支持。
