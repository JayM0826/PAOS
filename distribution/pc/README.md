# PAOS PC Live · x86_64

[Keyboard and graphics / 键盘与图形](GRAPHICS.md) · [Protection and recovery / 保护与恢复](READINESS.md)

[Live roadmap / 路线图](../../docs/PAOS-LIVE-ROADMAP.md) · [Contract / 集成约定](CONTRACT.md) · [Guest ABI / 访客接口](live.h) · [Hardware / 硬件](../../spec/adr/ADR-028-open-hardware.md)

G6 (partial scope / 部分范围) · WP-060/061/062 · REQ-089–093

## Virtual USB boot / 虚拟 U 盘启动

From a clean Linux amd64 checkout with Docker and the pinned Rust toolchain, build the CLI and run the same isolated lab as CI. Use a new output directory. The first direct kernel boot only probes the toolchain. The acceptance VM uses fresh OVMF variables, the removable UEFI path, USB storage and a USB keyboard, without an optical drive or second state disk.

在干净的 Linux amd64 检出目录使用 Docker 和锁定的 Rust 工具链，先编译命令行程序，再运行与 CI 一致的隔离实验。输出目录须为新目录。首次直接引导内核只验证工具链。验收虚拟机使用全新 OVMF 变量、可移动介质 UEFI 入口、USB 存储和 USB 键盘，不挂载光盘或额外状态盘。

```bash
cargo build --workspace --locked
export RUNNER_TEMP="$(mktemp -d)"
dest="$RUNNER_TEMP/pc-live-x86_64"
GITHUB_SHA="$(git rev-parse HEAD)" bash distribution/pc/ci.sh "$dest"
(cd "$dest" && sha256sum --check SHA256SUMS && cat rebuild.sha256 result.txt)
```

Require two matching raw image digests, a successful exit and the keyboard and screenshot evidence. The 192 MiB GPT image uses the Linux kernel, GRUB and an in-memory PAOS session. For emulation, standard VGA uses the Bochs driver and EFI framebuffer support. The sample profile's simpledrm requirement is for a future hardware assessment. No physical driver, secure boot or installation support is asserted.

应核对两次原始镜像摘要、成功退出状态以及键盘和截图证据。192 MiB 的 GPT 镜像使用 Linux 内核、GRUB 与 PAOS 内存会话。仿真标准 VGA 使用 Bochs 驱动与 EFI 帧缓冲支持。样例配置中的 simpledrm 留待实机评估。尚未验证物理驱动、安全启动或安装支持。

For lab archives from before the precise route probes, explicitly pass `--legacy` to route_audit.py. / 对早于精确路由探针的实验归档，须显式向 route_audit.py 传入 `--legacy`。

## Offline checks / 离线检查

The PC target is `hardware/targets/pc-live-x86_64.json`. Keep the x86_64 and AArch64 QEMU lab images, serial controls and evidence separate. Even the x86_64 lab image lacks PC boot evidence. Batch 21 defines readiness and a RAM console. Batch 22 adds the virtual USB test.

PC 配置为 `hardware/targets/pc-live-x86_64.json`。两种 QEMU 实验环境（x86_64、AArch64）各自保留镜像、串口控制与证据。即使架构同为 x86_64，实验镜像也不能证明 PC 启动。第 21 批定义就绪条件和内存控制台，第 22 批新增虚拟 U 盘冷启动。

After integration, run from the source root as an ordinary user with Python 3 and its standard library. Read the preview JSON for volatile state, missing prerequisites and disabled physical activation. Check test counts and skips. Missing modules or zero tests mean no coverage. Windows skips Linux-only cases.

模块集成后，以普通用户在源码根目录使用 Python 3 和标准库执行下列命令。检查预览 JSON 中的易失状态、缺失条件和实机激活禁用状态。核对测试数量和跳过项。模块缺失或零项测试均表示没有覆盖。Windows 跳过仅适用于 Linux 的测试。

```sh
python -B distribution/pc/target.py
python -B -m unittest discover -s distribution/pc
python -X utf8 -B -m unittest discover -s distribution/qemu -p test_console.py
python -B -m unittest discover -s distribution/qemu -p test_route_audit.py
```

For offline **lab** replay, give the [route auditor](../qemu/route_audit.py) the matching read-only directory containing `inputs.txt`, `target.json`, `console-first.log` and `console-resume.log`. It checks the canonical lab target and compares routing decisions across boots without launching a guest. Even individually valid scores of 50 and 66 for the same profile must fail if they differ across boots. Expect JSON on success and a nonzero exit on rejection. Keep PC markers separate.

离线复核**实验环境**时，将对应架构的只读目录传给[路由审计工具](../qemu/route_audit.py)。目录须包含 `inputs.txt`、`target.json`、`console-first.log` 和 `console-resume.log`。工具无需启动访客即可核对规范实验配置并比较两次启动的路由决策。同一配置的评分若分别为 50 和 66，即使各自有效也应拒绝。成功时输出 JSON，拒绝时返回非零退出码。PC 标记须单独保存。

```sh
python -B distribution/qemu/route_audit.py x86_64 evidence/x86_64
python -B distribution/qemu/route_audit.py aarch64 evidence/aarch64
```

## Keyboard demo / 键盘演示

Expected fixture sequence, with illustrative values. In the guest, use the local keyboard on tty1. Each accepted key produces a fresh bounded ASCII line on ttyS0, terminated by a newline. Match the marker prefix and check any fields. Serial is output only.

以下为预期测试顺序，数值仅作示例。访客通过 tty1 接收本地键盘输入。每次接受按键后，ttyS0 都应输出一条新的限长 ASCII 记录，以换行符结束。匹配标记前缀并核对字段。串口仅输出。

| Key / 按键 | View or action / 视图或操作 | Expected marker / 预期标记 |
| --- | --- | --- |
| Startup / 启动 | Ready / 就绪 | `PC READY` |
| `0` | Home / 主页 | `PC HOME` |
| `1` | Guest memory / 访客内存 | `PC DEVICE id=1 ms=1200 total=524288 available=320000` |
| `2` | Tasks / 任务 | `PC TASKS` |
| `3` | Services / 服务 | `PC SERVICES` |
| `1` | Same sample / 沿用快照 | `PC DEVICE id=1 ms=1200 total=524288 available=320000` |
| `r` | Refresh / 刷新 | `PC DEVICE id=2 ms=1900 total=524288 available=319980` |
| `q` | Controlled shutdown / 受控关机 | `PC STOP` |

`ms` measures guest uptime. Memory fields use KiB. Try `l` for language and `t` for text fallback. Neither should trigger another read. Manual views remain available without a model. The later query flow reserves `a/y/n` for suggestion, permission recheck and cancellation.

`ms` 为访客启动后的毫秒数，内存单位为 KiB。用 `l` 切换语言，`t` 回退到文本，两者都不应重新采样。没有模型时仍可手动浏览。后续查询流程预留 `a/y/n`，依次对应建议、权限复核和取消。

PID 1 starts the console. Open fixed terminals and optional fb0 before permanently dropping group and user privileges. Offer read-only views without a shell. Start with zeroed samples in RAM until an explicit read. Exit code 0 requires controlled shutdown. Restart with fresh tmpfs state and verify the prior sample is gone. Never substitute an internal disk or restore permissions from logs.

PID 1 启动控制台，在永久降低组和用户权限前打开固定终端及可选的 fb0。仅提供只读视图，无通用命令行。内存中的采样数据在首次显式读取前保持全零。只有受控关机才能返回 0。重启时使用全新 tmpfs，核验旧快照已消失。禁止改用内置磁盘或从日志恢复权限。

## Regression and recovery / 回归与恢复

Use isolated fixture copies. Change one input per case and preserve the originals. / 使用隔离的测试副本，每次只改变一个条件，保留原件。

| Check / 检查 | Expected result / 预期结果 |
| --- | --- |
| Send F6 (`ESC [ 1 7 ~`) at Home, then press `2` / 在主页输入 F6 转义序列后按 `2` | No device read or marker from F6. Only `2` opens Tasks / F6 不读取设备、不产生标记，仅 `2` 打开任务视图 |
| Remove a required USB driver, change the model or substitute a lab image / 移除必需的 USB 驱动、更改机型或换用实验镜像 | Report the gap and block physical use / 指明缺口并阻止实机使用 |
| Make rescue depend on the same failed boot medium / 让救援依赖同一故障启动介质 | Reject overlap. Require independent recovery evidence / 拒绝路径重叠，要求独立恢复证据 |
| Replay valid lab records, then separately omit a log, swap boot records across architectures or forge the selected route / 先复核有效实验记录，再分别缺少日志、跨架构替换启动记录或伪造所选路由 | Accept the intact fixture and reject each altered set / 接受完整样例，拒绝每组篡改样例 |

On failure, retain bounded diagnostics, correct the fixture and repeat offline. Preserve firmware policy. A preview, score or replay grants no authority. Identity, revocation, quotas and retry rules still apply.

失败时保留限长诊断，修正测试样例后离线复验。保持固件策略不变。预览、评分与重放均不授予权限。身份、撤权、配额与重试规则仍然适用。

## Evidence limits / 证据边界

Coordinator Linux checks use the pinned [container](Dockerfile), static GNU C11, read-only sources and writable temporary storage. The [CI probe](ci.sh) uses Debian trixie amd64 kernel modules, QEMU q35/TCG and fresh OVMF 4M variables. Direct kernel loading checks the environment only. USB acceptance separately requires GRUB x64 on read-only virtual USB, local display and USB keyboard input.

协调方在固定的[容器](Dockerfile)内执行 Linux 检查，使用静态链接的 GNU C11、只读源码和可写临时空间。[CI 探针](ci.sh)使用 Debian trixie amd64 内核模块、QEMU q35/TCG 与全新 OVMF 4M 变量。直接加载内核仅检查环境。USB 验收另需通过只读虚拟 U 盘上的 GRUB x64 启动，并验证本地显示与 USB 键盘输入。

These are acceptance checks for a trusted local simulation. No physical activation, disk writes to real devices, signing or release. Physical testing remains blocked. No gate advances here. All 118 system CTS cases and 10 language evaluations remain `not_run`.

以上为可信本地模拟的验收条件。禁止激活实机、写入真实设备、签名或发布。实机测试仍受阻。本文不推进任何门槛。118 项系统 CTS 和 10 项语言评估均保持 `not_run`。
