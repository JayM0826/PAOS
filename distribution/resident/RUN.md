# 常驻联验驱动 / Resident lab runner

在普通 Linux 账户下，用自建并核验过的 192 MiB 镜像和 Cortex-M3 固件进行隔离实验。需要 QEMU x86_64 和 Arm、OVMF 4M、Python 3.11+、Pillow、OpenSSL、mkfs.ext4 与可用的 `/dev/shm`。从仓库根目录运行，每次使用新的空输出目录。将下面两个文件路径替换为本次构建的绝对路径。

Use an unprivileged Linux account with a trusted, verified 192 MiB image and Cortex-M3 firmware. The isolated lab requires QEMU for x86_64 and Arm, OVMF 4M, Python 3.11+, Pillow, OpenSSL, mkfs.ext4 and writable `/dev/shm`. Run at the repository root with a fresh empty output directory per invocation. Substitute absolute paths to your build.

```sh
python3 -B -m unittest -v distribution.resident.test_run
image=/path/to/paos-live-x86_64.img
micro=/path/to/indicator.elf
out=$(mktemp -d)
python3 -B -m distribution.resident.run "$image" "$micro" "$out" --approve --mode smoke
```

`--approve` 允许本轮临时登记、自动化按键和模拟任务。自动化场景会在确认页按 Y，授予本轮内跨重启的重复比较权限。仅用隔离模型模拟服务和虚拟设备。无实际费用、写盘安装、外部网络或真实执行器。

`--approve` authorizes disposable enrollment, scripted keys and simulated tasks. Automated modes press Y on the confirmation page, granting repeated comparisons across guest restarts in this invocation. Traffic stays inside the lab. It uses a model fixture and virtual devices with no real charges, installation, LAN uplink or physical actuation.

## 场景 / Modes

| `--mode` | 验收 | Acceptance |
| --- | --- | --- |
| `smoke` | 未授权拒绝、确认授权、两次比较，中间重启服务与界面。逐页检查 1–8，撤销后再次拒绝并轮换身份代次。 | Deny before approval, compare twice with worker and panel restarts between them. Visit pages 1–8, revoke, deny again and rotate the device generation. |
| `reboot` | 首次启动后冷重启十次。每轮新建三台仿真机，核对两端标识、启动次数和完成序号。只授权一次，每轮完成一次比较。 | Initial boot plus ten cold restarts. Fresh emulators each round. Require stable device labels and increasing boot and task counters on both guests. Approve once, compare once per round. |
| `burst` | 串行完成 100 次比较。每次结果返回后尽快触发下一次，不计作长测。 | Run 100 sequential comparisons as each result arrives. This does not count as a timed soak. |
| `soak` | 用宿主单调时钟分散提交 100 次。第 1 至第 100 次完成间隔至少 1,800 秒。 | Pace 100 requests by the host monotonic clock. Require at least 1,800 seconds between observed completions 1 and 100. |
| `reconnect` | 第一次完成后断开 Edge 网卡 8 秒，提交一次请求并等明确错误。恢复连接 4 秒后另发新请求。必须得到第 2 次完成且两端次数一致。 | After completion 1, disconnect the Edge NIC for 8 seconds, request once and require an explicit error. Restore the link, wait 4 seconds and issue a separate request. Require completion 2 and matching peer count. |
| `manual` | 交互终端逐键操作，主机仅转发允许的按键。 | Use a terminal to choose one allowed key at a time. |

手动模式输入单个字符后回车。空行相当于来宾 Enter。数字 1–8 切页，A 请求授权，Y 确认或 N 取消，R 撤销，W 重启工作进程，P 重启显示，T 轮换，Q 退出。已有授权时重复按 A 只显示当前授权状态。确认页在来宾内限时 30 秒，宿主等待 25 秒仍未收到确认会发 N 取消。每步截图保存在 `boot-00`。每次手动会话最多 100 次按键，每次普通输入限时 120 秒。

In manual mode submit one character per line. A blank line sends Enter. Use 1–8 to navigate, A to request access, Y to confirm or N to cancel, R to revoke, W to restart the worker, P to restart the panel, T to rotate, Q to quit. Pressing A while already authorized shows the existing grant. The guest allows 30 seconds for confirmation. After 25 seconds without input the host sends N to cancel. Inspect each capture in `boot-00`. Manual sessions are bounded to 100 keys and ordinary input waits up to 120 seconds.

## 证据与边界 / Evidence and limits

- Desktop 和 Edge 使用同一个只读镜像快照、不同 MAC 和独立匿名 ext4 卷。两端通过继承的本机套接字直连。Edge 的单独串口连接 MPS2 AN385 仿真固件。宿主通过 QMP 采集画面、发送虚拟 USB 按键和控制测试网卡，不转发业务报文。
- Desktop and Edge use the same read-only image snapshot, distinct MAC addresses and separate anonymous ext4 volumes. An inherited socket pair links their NICs. Edge has a separate serial link to the emulated MPS2 AN385 firmware. Host QMP controls keys, captures and test link state without relaying application data.
- 单次调用内保留登记和两个卷。正常退出后释放，不证明断电恢复或实机持久化。十次重启验证正常关机后的恢复。断网测试验证明确错误、完成序号和两端计数，不能据此推断任意故障下的分布式恰好一次执行。
- Enrollment and both volumes persist only inside one invocation. The reboot case tests orderly restarts. Power loss and hardware persistence remain outside its scope. Link interruption checks explicit failure and matching completion counters. This does not establish distributed exactly-once execution.
- 每轮 `boot-NN` 包含两个串口日志和 P6 截图。批量任务只采集首尾完成画面及控制步骤。驱动校验有界图像格式和状态顺序。界面文案与视觉效果请直接审阅截图。失败时保留已有记录。全部通过后写出 `report.json`，其中 `span_ms` 和 `completion_offsets_ms` 均从本轮首次完成计算。只有长测通过才标记 `soak_passed`。
- Each `boot-NN` contains two serial logs and P6 captures. Bulk modes sample the first and final completion plus control steps. The runner checks bounded image format and event order. Review screenshots for appearance and wording. Failures preserve partial recordings. After all rounds pass, `report.json` records `span_ms` and `completion_offsets_ms` from the first completion of each boot. Only a passing timed soak sets `soak_passed` to true.
