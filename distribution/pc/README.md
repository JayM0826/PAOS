# PAOS PC Live · x86_64

## Choose the image under review / 选择受测镜像

This guide covers the default offline PC Live candidate. Its normal boot uses RAM and no state drive. The [assistant experiment](../../spec/adr/ADR-036-boot-task.md) uses an opt-in `--assistant` build. Keep its image, evidence and controls separate from the PC Live archive below.

本指南针对默认离线 PC Live 候选版，正常启动仅使用内存，无需状态盘。[助理实验](../../spec/adr/ADR-036-boot-task.md)显式选择 `--assistant` 构建。助理镜像、证据与操作流程须与下文 PC Live 归档分开。

| Assistant check / 助理实验检查 | Expected boundary / 验收边界 |
| --- | --- |
| [56](https://github.com/JayM0826/PAOS/issues/245) · [57](https://github.com/JayM0826/PAOS/issues/246) | [Two fixed queries](../assistant/KEYBOARD.md), a fresh confirmation and one task record / 两条预设查询，单独确认，一份任务记录 |
| [58](https://github.com/JayM0826/PAOS/issues/247) · [59](https://github.com/JayM0826/PAOS/issues/248) | [Loopback classification](../assistant/INTELLIGENCE.md), simulated costs, three guest readings and a Micro receipt / 回环分类、模拟费用、三台来宾读数与 Micro 回执 |
| [60](https://github.com/JayM0826/PAOS/issues/249) | [QEMU runner](../assistant/run.py) · One disposable 32 MiB ext4 volume across two guest boots. The anonymous host memory file disappears after the last descriptor closes. Physical boot and recovery remain untested. / 两次来宾启动共用一个临时 32 MiB ext4 卷。宿主匿名内存文件在最后一个描述符关闭后消失。实机启动与恢复未测。 |
| [61–64](../../management/INTEGRATION-46-65.md) | [Headless checks](../README.md#core-lab) run on Linux independently. CLI and in-process handler results carry no PC boot verdict. / [无屏核查](../README.md#core-lab)在 Linux 上独立运行。命令行和进程内处理器的结果不能证明 PC 启动成功。 |
| [65](https://github.com/JayM0826/PAOS/issues/255) | [Rust Core integration](../assistant/CORE.md) · Check the new image under normal shutdown and forced stop after commit. Use fresh evidence for both. / [Rust Core 集成](../assistant/CORE.md)须用新镜像分别验证正常关机与提交后强停，两次均须重新采集证据。 |

For the optional image, use the [assistant builder](../assistant/IMAGE.md) and [runner](../assistant/RUN.md). After confirmation the [Desktop](../assistant/core.py) records six ordered steps in `/persist/session/core.db`. [Server and Edge](../assistant/peer_core.py) each check the authenticated Desktop against their own temporary Core state. The Edge checks permission again before sending to Micro. The recovery boot opens the Desktop store read-only and checks the completed receipt offline. The experiment uses temporary enrollment and a loopback test service. It leaves multi-device recovery and physical USB validation open.

选配镜像请使用[助理构建流程](../assistant/IMAGE.md)和[运行器](../assistant/RUN.md)。确认后，[桌面](../assistant/core.py)在 `/persist/session/core.db` 记录六个有序步骤。[服务器和边缘节点](../assistant/peer_core.py)各自使用临时 Core 状态，复核已认证桌面的请求。边缘节点向 Micro 发送前再次核权。恢复启动只读打开桌面存储，离线核验完成回执。实验使用临时登记与回环测试服务，多设备恢复和实机 U 盘验证仍待开展。

## Offline candidate / 离线候选镜像

[Batch 26](../../management/PC-26-30.md) adds a second UEFI cold boot with no serial backend. The lab checks the actual PAOS home, memory and refreshed sample glyphs, return to home, USB read counters and guest poweroff. Look for `PASS PC NO UART` in `boot.log`. The original run still requires serial evidence. This does not test removing a working port mid-session.

[第二十六批](../../management/PC-26-30.md)增加一次无串口 UEFI 冷启动，核对 PAOS 首页、内存页及刷新后的样本编号字形、返回首页、USB 读取计数和访客关机。查看 `boot.log` 中的 `PASS PC NO UART`。原有实验仍须提供串口证据，未测试运行中拔除串口。

[Guest graphics and recovery / 访客图形与故障回退](GRAPHICS.md)

Match the archive to its Actions run. Take the commit from the verified main revision and the raw image digest from `PAOS_LIVE_IMAGE_SHA256` in the successful PC job log. Compare the ZIP digest with the artifact record. These checks do not establish release signatures.

先确定归档所属的 Actions 运行。从通过验收的主线记录取提交号，从成功的 PC 作业日志取 `PAOS_LIVE_IMAGE_SHA256` 原始镜像摘要，再对照工件记录中的 ZIP 摘要。此流程不提供发行签名。

[Candidate guide / 候选镜像指南](LIVE.md) · [Readiness / 准入材料](READINESS.md) · [Receipts / 回执](RECEIPTS.md) · [Live roadmap / 路线图](../../docs/PAOS-LIVE-ROADMAP.md)

Batches 21–30 / 第 21–30 批 · G6 (partial scope / 部分范围) · WP-060/061/062 · REQ-089–093 · [Contract / 集成约定](CONTRACT.md) · [Guest ABI / 访客接口](live.h) · [Hardware / 硬件](../../spec/adr/ADR-028-open-hardware.md)

Press `4` to read local system status, then `R` to sample again. On the separate memory question, press `A`, wait for the new prompt and press `Y`. If earlier input cancelled the request, press `0` and try again. Do not paste key sequences. [Input contract](CONTRACT.md) · [Three-boot verification](UNIFIED.md).

按 `4` 查询本机系统状态，用 `R` 重新采样。另可按 `A` 选择内存问题，看到新提示后再按 `Y`。若提前输入导致取消，按 `0` 后重新操作。请逐键输入。参见[输入约定](CONTRACT.md)和[三次启动验收](UNIFIED.md)。

## Review a candidate / 复核候选镜像

Start with the [verification and QEMU walkthrough](LIVE.md). The PC lab targets a UEFI cold boot, bilingual graphics, keyboard input and in-memory state. Inspect the `pc-live-x86_64` artifact from the exact CI attempt. Check the PC job result separately. Keep the complete extracted directory, including the empty serial logs for missing and damaged media. Never mix evidence from different attempts.

从[归档校验与 QEMU 演示](LIVE.md)开始。PC 实验面向 UEFI 冷启动、双语图形界面、键盘操作和内存会话。选择对应 CI 运行与尝试次数的 `pc-live-x86_64` 归档，单独核对 PC 作业结果。保留完整解压目录，包括介质缺失和损坏场景的空串口日志。禁止混用不同运行的证据。

With Python 3.11+ and Pillow, replace `ABSOLUTE_DIR` with the archive's absolute local directory. Supply the trusted 40-character commit and raw image SHA-256 as independent lowercase hexadecimal values. Run from the matching trusted source root.

使用 Python 3.11 或更新版本和 Pillow，将 `ABSOLUTE_DIR` 替换为解压目录的本地绝对路径。独立取得可信的 40 位提交和原始镜像 SHA-256，以小写十六进制填入。从对应可信源码根目录运行。

```sh
python -B distribution/pc/candidate.py ABSOLUTE_DIR --commit COMMIT40 --image-sha256 SHA256
```

Require exit 0 and `packet=emulation_records_matched`. The [candidate checker](candidate.py) combines [readiness](readiness.py) with inventory, screen, query, crash recovery and isolated state checks. It cannot establish provenance, repeat the CI glyph comparisons or certify hardware. The result keeps `signature=not_verified`, `activation_allowed=false` and `physical_evidence=not_run`.

要求退出码为 0 且 `packet=emulation_records_matched`。[候选检查器](candidate.py)在[准入材料检查](readiness.py)的基础上核对清单、画面、查询、崩溃恢复和独立状态实验记录。工具无法证明来源，不重复执行 CI 字形比对，也不认证硬件。结果保持 `signature=not_verified`、`activation_allowed=false` 和 `physical_evidence=not_run`。

## Virtual USB boot / 虚拟 U 盘启动

From a clean Linux amd64 checkout with Docker and the pinned Rust toolchain, build the CLI and run the same isolated lab as CI. Use a new output directory. The first direct kernel boot only probes the toolchain. The acceptance VM uses fresh OVMF variables, the removable UEFI path, USB storage and a USB keyboard, without an optical drive or second state disk.

在干净的 Linux amd64 检出目录使用 Docker 和锁定的 Rust 工具链，先编译命令行程序，再运行与 CI 一致的隔离实验。输出目录须为新目录。首次直接引导内核只验证工具链。验收虚拟机使用全新 OVMF 变量、可移动介质 UEFI 入口、USB 存储和 USB 键盘，不挂载光盘或额外状态盘。

```bash
(
  set -euo pipefail
  GITHUB_SHA="$(git rev-parse HEAD)"
  RUNNER_TEMP="$(mktemp -d /tmp/paos-live.XXXXXXXX)"
  export GITHUB_SHA RUNNER_TEMP
  dest="$RUNNER_TEMP/pc-live-x86_64"
  printf '%s\n' "$dest"
  cargo build --workspace --locked
  bash distribution/pc/ci.sh "$dest"
  cd "$dest"
  sha256sum --check --strict SHA256SUMS
  cat rebuild.sha256 result.txt
)
```

Require two matching raw image digests, a successful exit and the keyboard and screenshot evidence. The 192 MiB GPT image uses the Linux kernel, GRUB and an in-memory PAOS session. For emulation, standard VGA uses the Bochs driver and EFI framebuffer support. The sample profile's simpledrm requirement is for a future hardware assessment. No physical driver, secure boot or installation support is asserted.

应核对两次原始镜像摘要、成功退出状态以及键盘和截图证据。192 MiB 的 GPT 镜像使用 Linux 内核、GRUB 与 PAOS 内存会话。仿真标准 VGA 使用 Bochs 驱动与 EFI 帧缓冲支持。样例配置中的 simpledrm 留待实机评估。尚未验证物理驱动、安全启动或安装支持。

For lab archives from before the precise route probes, explicitly pass `--legacy` to route_audit.py. / 对早于精确路由探针的实验归档，须显式向 route_audit.py 传入 `--legacy`。

## Offline checks / 离线检查

The PC target is `hardware/targets/pc-live-x86_64.json`. Keep the x86_64 and AArch64 QEMU lab images, serial controls and evidence separate. Even the x86_64 lab image lacks PC boot evidence. Batch 21 defines readiness and a RAM console. Batch 22 adds the virtual USB test.

PC 配置为 `hardware/targets/pc-live-x86_64.json`。两种 QEMU 实验环境（x86_64、AArch64）各自保留镜像、串口控制与证据。即使架构同为 x86_64，实验镜像也不能证明 PC 启动。第 21 批定义就绪条件和内存控制台，第 22 批新增虚拟 U 盘冷启动。

Run from the source root as an ordinary user with Python 3.11+ and Pillow. The [lab container](Dockerfile) supplies the Linux test dependencies. Read the preview JSON for volatile state, missing prerequisites and disabled physical activation. Check test counts and skips. Missing modules or zero tests mean no coverage. Windows skips Linux-only cases.

以普通用户在源码根目录使用 Python 3.11 或更新版本和 Pillow 执行下列命令。[实验容器](Dockerfile)提供 Linux 测试依赖。检查预览 JSON 中的易失状态、缺失条件和实机激活禁用状态。核对测试数量和跳过项。模块缺失或零项测试均表示没有覆盖。Windows 跳过仅适用于 Linux 的测试。

```sh
python -B distribution/pc/target.py
python -B -m unittest discover -s distribution/pc
python -X utf8 -B -m unittest discover -s distribution/qemu -p test_console.py
python -B -m unittest discover -s distribution/qemu -p test_route_audit.py
python -B -m unittest discover -s distribution/qemu -p test_rating_replay.py
```

For offline **lab** replay, give the [route auditor](../qemu/route_audit.py) the matching read-only directory containing `inputs.txt`, `target.json`, `console-first.log` and `console-resume.log`. It checks the canonical lab target and compares routing decisions across boots without launching a guest. Even individually valid scores of 50 and 66 for the same profile must fail if they differ across boots. Expect JSON on success and a nonzero exit on rejection. Keep PC markers separate.

离线复核**实验环境**时，将对应架构的只读目录传给[路由审计工具](../qemu/route_audit.py)。目录须包含 `inputs.txt`、`target.json`、`console-first.log` 和 `console-resume.log`。工具无需启动访客即可核对规范实验配置并比较两次启动的路由决策。同一配置的评分若分别为 50 和 66，即使各自有效也应拒绝。成功时输出 JSON，拒绝时返回非零退出码。PC 标记须单独保存。

```sh
python -B distribution/qemu/route_audit.py x86_64 evidence/x86_64
python -B distribution/qemu/route_audit.py aarch64 evidence/aarch64
```

## Keyboard demo / 键盘演示

Use the local keyboard on tty1. If ttyS0 is available, compare each screen with its output markers. Values below are illustrative.

用 tty1 上的本地键盘操作。若有 ttyS0，可对照各页对应的串口输出。下表数值仅作示例。

| Key / 按键 | View or action / 视图或操作 | Expected marker / 预期标记 |
| --- | --- | --- |
| Startup / 启动 | Ready / 就绪 | `PC READY` |
| `0` | Home / 主页 | `PC HOME` |
| `1` | Guest memory / 访客内存 | `PC DEVICE id=1 ms=1200 total=524288 available=320000` |
| `2` | Tasks / 任务 | `PC TASKS` |
| `3` | Services / 服务 | `PC SERVICES` |
| `4` | System status / 系统状态 | `PC SYSTEM ms=1800 interfaces=0 mounts=0 swaps=0 state_kib=65536` |
| `1` | Same sample / 沿用快照 | `PC DEVICE id=1 ms=1200 total=524288 available=320000` |
| `r` | Refresh / 刷新 | `PC DEVICE id=2 ms=1900 total=524288 available=319980` |
| `0` → `a` → `n` | Suggest and cancel / 建议后取消 | `PC SUGGEST` → `PC CONFIRM` → `PC CANCEL` |
| `a` → `y` | Confirm the preset memory query / 确认预设内存查询 | `PC READ count=3 source=/proc/meminfo` → `PC RESULT id=3 …` |
| `1` | Reuse the confirmed result / 复用确认后的快照 | `PC DEVICE id=3 …` |
| `t` | Switch to text / 回退到文本 | `PC TEXT` |
| `x` | Restart the UI, keeping the boot budget / 重启界面，保留本次开机的剩余额度 | `PC RESTART` → `PC SESSION pid=186 generation=2` → `PC READY` |
| `q` | Controlled shutdown / 受控关机 | `PC STOP` |

`ms` measures guest uptime. Memory fields use KiB. Try `l` for language and `t` for text fallback. Neither should trigger another memory read. The local router suggests a single preset query. Cancellation must leave the sample unchanged. Confirming with `y` requires a fresh permission check. Compare the ID, timestamp, total and available memory with the manual view. Manual navigation must remain available without a model.

`ms` 为访客启动后的毫秒数，内存单位为 KiB。用 `l` 切换语言，`t` 回退到文本，两者都不应重新采样。本地路由仅为一个预设问题提供建议。取消不得改变快照，按 `y` 确认时须重新检查权限。与手动页面对照快照编号、时间、总量及可用量。没有模型时仍须支持手动浏览。

PID 1 starts [sessiond](sessiond.c). Its launcher starts a fixed console that opens the terminal and optional framebuffer, then drops privileges before accepting input. The background query service allows **eight launches per boot**, including cancellations. `X` clears the UI sample and pending confirmation while the service keeps its count. A UI crash triggers a delayed text restart. Poweroff requires a matching `Q` notification and exit status. A normal exit with code 0 triggers recovery. Review `session_probe.log` in CI separately from the PC archive.

PID 1 启动 [sessiond](sessiond.c)。启动器运行固定控制台程序，打开终端和可选的帧缓冲设备，永久降权后才接收输入。后台查询服务**每次开机最多派发八次**，取消也计次。按 `X` 清除界面快照与待确认请求，服务保留已用次数。界面进程崩溃后稍候重启至文本模式。只有 `Q` 通知与退出码匹配时才会关机，普通退出码 0 触发恢复。界面重启验收另查 CI 日志 `session_probe.log`。

Keep the console read-only, without a shell. On a fresh boot, check for empty tmpfs state and no previous sample before an explicit read. Never substitute an internal disk or restore permissions from logs.

控制台仅供只读操作，无通用命令行。重新开机时核验新建的 tmpfs 为空，首次主动读取前没有旧样本。禁止改用内置磁盘或从日志恢复权限。

## Regression and recovery / 回归与恢复

Keep the default Live session in RAM. The [receipt tests](RECEIPTS.md) use shared PAOS test logic in two separate settings. Host SQLite fixtures interrupt transactions. Two offline QEMU guests boot the kernel directly without the primary disk and reuse one temporary FAT32 USB volume. Check `evidence/state-lab.json` for replay without duplicate charges and denial after revocation. A `state_lab=matched` result applies only to that experiment. It grants no installation or persistence support to the Live image.

默认 Live 会话只在内存中保存状态。[回执测试](RECEIPTS.md)在两个独立环境复用 PAOS 测试逻辑。主机 SQLite 夹具模拟事务中断。两台离线 QEMU 来宾依次直接引导内核，不挂接主盘，复用同一个临时 FAT32 虚拟 U 盘。核对 `evidence/state-lab.json`，要求重放不重复扣额，撤权后拒绝访问。`state_lab=matched` 只对应这项实验，不能据此宣称 Live 镜像支持安装或持久化。

Use isolated fixture copies. Change one input per case and preserve the originals. / 使用隔离的测试副本，每次只改变一个条件，保留原件。

| Check / 检查 | Expected result / 预期结果 |
| --- | --- |
| Send F6 (`ESC [ 1 7 ~`) at Home, then press `2` / 在主页输入 F6 转义序列后按 `2` | No device read or marker from F6. Only `2` opens Tasks / F6 不读取设备、不产生标记，仅 `2` 打开任务视图 |
| Remove a required USB driver, change the model or substitute a lab image / 移除必需的 USB 驱动、更改机型或换用实验镜像 | Report the gap and block physical use / 指明缺口并阻止实机使用 |
| Make rescue depend on the same failed boot medium / 让救援依赖同一故障启动介质 | Reject overlap. Require independent recovery evidence / 拒绝路径重叠，要求独立恢复证据 |
| [Crash probe](crash_probe.py) with a separate diagnostic image / 用单独的诊断镜像注入图形故障 | Inspect `evidence/crash.json` and `crash-serial.log` for SIGBUS, automatic text fallback without `t`, retained sample and controlled shutdown / 核对 SIGBUS、未按 `t` 即自动回退、快照保留和受控关机 |
| Replay valid lab records, then separately omit a log, swap boot records across architectures or forge the selected route / 先复核有效实验记录，再分别缺少日志、跨架构替换启动记录或伪造所选路由 | Accept the intact fixture and reject each altered set / 接受完整样例，拒绝每组篡改样例 |

On failure, retain bounded diagnostics, correct the fixture and repeat offline. Preserve firmware policy. A preview, score or replay grants no authority. Identity, revocation, quotas and retry rules still apply.

失败时保留限长诊断，修正测试样例后离线复验。保持固件策略不变。预览、评分与重放均不授予权限。身份、撤权、配额与重试规则仍然适用。

## Evidence limits / 证据边界

Coordinator Linux checks use the pinned [container](Dockerfile), static GNU C11, read-only sources and writable temporary storage. The [CI probe](ci.sh) uses Debian trixie amd64 kernel modules, QEMU q35/TCG and fresh OVMF 4M variables. The environment probe, rescue and isolated state lab boot the kernel directly. USB acceptance separately requires GRUB x64 on read-only virtual USB, local display and USB keyboard input.

协调方在固定的[容器](Dockerfile)内执行 Linux 检查，使用静态链接的 GNU C11、只读源码和可写临时空间。[CI 探针](ci.sh)使用 Debian trixie amd64 内核模块、QEMU q35/TCG 与全新 OVMF 4M 变量。环境探针、救援及独立状态实验直接加载内核。USB 验收另需通过只读虚拟 U 盘上的 GRUB x64 启动，并验证本地显示与 USB 键盘输入。

These are acceptance checks for a trusted local simulation. No physical activation, disk writes to real devices, signing or release. Physical testing remains blocked. No gate advances here. All 118 system CTS cases and 10 language evaluations remain `not_run`.

以上为可信本地模拟的验收条件。禁止激活实机、写入真实设备、签名或发布。实机测试仍受阻。本文不推进任何门槛。118 项系统 CTS 和 10 项语言评估均保持 `not_run`。
