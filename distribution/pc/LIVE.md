# PAOS PC Live · x86_64

[PC overview / 概览](README.md) · [Readiness / 准入材料](READINESS.md) · [Roadmap / 路线图](../../docs/PAOS-LIVE-ROADMAP.md)

**Batch 25 reviews a virtual USB candidate.** PAOS boots through UEFI and GRUB into a Linux kernel and a RAM session. The guest draws its own screen and reads its own data. This guide covers isolated emulation only. Physical activation stays `blocked` and hardware evidence stays `not_run`.

**第 25 批复核虚拟 U 盘候选镜像。** PAOS 经 UEFI 和 GRUB 启动 Linux 内核，进入内存会话。来宾自行绘制画面并读取本机数据。本文仅用于隔离仿真。实机激活保持 `blocked`，实机证据保持 `not_run`。

**Batches 26–30** extend this procedure with the [integration plan](../../management/PC-26-30.md) and [offline checklist](UNIFIED.md). Review each archive with the checker from its own tested revision. Keep older archives intact.

**第 26–30 批**在此基础上增加[集成计划](../../management/PC-26-30.md)和[离线验收清单](UNIFIED.md)中的检查。每份归档使用对应受测提交中的工具复核，历史归档保持原样。

## 1. Identify and verify the export / 确认归档并校验

In [CI](../../.github/workflows/ci.yml), find `rust-local-pilot (x86_64)` and the `pc-live-x86_64` artifact for the exact revision. Record the run, attempt, artifact ID, source commit and archive digest. Check the PC build step itself. CI can upload diagnostics after failure. A successful upload alone proves nothing about boot.

在 [CI](../../.github/workflows/ci.yml) 中找到目标修订对应的 `rust-local-pilot (x86_64)` 作业和 `pc-live-x86_64` 归档。记录运行编号、尝试次数、归档 ID、源码提交和归档摘要。核对 PC 构建步骤本身的结果。失败后 CI 也可能上传诊断材料，仅凭上传成功无法判断能否启动。

Use Bash, GNU coreutils and unzip on Linux as an ordinary user in a trusted checkout of the exact commit tested, including the merge commit for a merge build. Put the trusted ZIP in a private directory outside the checkout. Set these variables first. Use lowercase hex without a `sha256:` prefix. If an independent value is unavailable, leave verification pending.

在 Linux 上以普通用户使用 Bash、GNU coreutils 和 unzip，从实际受测提交的可信源码根目录执行。合并构建须使用对应的合并提交。将可信 ZIP 存入源码目录外的私有目录。先设置下列变量。摘要采用小写十六进制，去掉 `sha256:` 前缀。缺少独立参考值时保留待验状态。

| Variable / 变量 | Source / 来源 |
| --- | --- |
| `PAOS_RUN` | Absolute local directory containing `pc-live-x86_64.zip`. No links, commas or `..` segments. / 存放该 ZIP 的本地绝对目录，不含链接、逗号或上级目录跳转。 |
| `PAOS_COMMIT` | Full 40-character SHA of the tested checkout. / 实际受测源码的 40 位提交 SHA。 |
| `PAOS_ZIP_SHA256` | SHA-256 of the downloaded archive from trusted artifact metadata. / 从可信归档元数据取得的 ZIP 文件摘要。 |
| `PAOS_IMAGE_SHA256` | Raw image digest from an independent trusted record, such as `PAOS_LIVE_IMAGE_SHA256` in the corresponding successful PC job log. The ZIP has a separate digest. / 从独立可信记录取得原始镜像摘要，例如对应成功作业的 PC 日志中的 `PAOS_LIVE_IMAGE_SHA256`。ZIP 另有摘要。 |

Verify the ZIP before extracting into a fresh folder. Run the offline check with Python 3.11+ and Pillow. The offline check itself needs no display, font package or QEMU. / 先验 ZIP，再解压到新目录。离线检查使用 Python 3.11 以上版本和 Pillow。该离线检查不需要显示设备、字体包或 QEMU。

```bash
(
  set -euo pipefail
  [[ "${PAOS_RUN:?}" == /* && "${PAOS_ZIP_SHA256:?}" =~ ^[a-f0-9]{64}$ ]]
  cd "$PAOS_RUN"
  printf '%s  pc-live-x86_64.zip\n' "${PAOS_ZIP_SHA256:?}" | sha256sum --check --strict -
  mkdir pc-live-x86_64
  unzip -q pc-live-x86_64.zip -d pc-live-x86_64
  cd pc-live-x86_64
  sha256sum --check --strict SHA256SUMS
  cat source.txt rebuild.sha256 result.txt
)
```

Stop on any error. The root must contain `paos-live-x86_64.img` (192 MiB), `exit_code=0` and `physical_hardware=not_run` in `result.txt`, and two matching image hashes in `rebuild.sha256`. The two build directories retain manifests. Only one raw image is exported. Run the next check against this directory.

任何错误均应停止。根目录须含 192 MiB 的 `paos-live-x86_64.img`，`result.txt` 应记录 `exit_code=0` 和 `physical_hardware=not_run`，`rebuild.sha256` 应有两条相同的镜像摘要。两个构建目录保留清单，归档只导出一份原始镜像。对该目录执行下列复核。

```bash
(
  set -euo pipefail
  test "$(git rev-parse HEAD)" = "${PAOS_COMMIT:?}"
  python3 -B distribution/pc/candidate.py "${PAOS_RUN:?}/pc-live-x86_64" \
    --commit "$PAOS_COMMIT" --image-sha256 "${PAOS_IMAGE_SHA256:?}"
)
```

Exit 0 means the checked emulation records, images and pixel digests agree. The verifier does not repeat the CI glyph checks. A rejection, missing file, changed digest or source mismatch stops the review. Check the run independently. The included checksum list cannot authenticate itself. Keep this directory unchanged throughout review.

退出码 0 只表示受检仿真记录、画面与像素摘要一致。该工具不重复执行 CI 字形校验。工具拒绝、文件缺失、摘要变化或提交不一致均须停止。独立核对原始运行记录，归档内的校验和清单无法自证来源。复核期间保持目录不变。

### Batch 30 acceptance / 第 30 批验收条件

Require exit 0 and `system=matched`. In `boot.log`, match `PAOS_LIVE_IMAGE_SHA256` to the independent image digest. Require each summary below exactly once in order. Stop if any record is missing, repeated or inconsistent.

要求退出码为 0 且返回 `system=matched`。核对 `boot.log` 中的 `PAOS_LIVE_IMAGE_SHA256` 与独立取得的镜像摘要一致。以下三条启动摘要须依次出现且各出现一次。缺失、重复或记录不一致时停止验收。

| Log prefix / 日志前缀 | Required observation / 必验内容 |
| --- | --- |
| `PASS PC Live QEMU` | UEFI USB boot, keyboard, display, refresh and poweroff. / UEFI 虚拟 U 盘启动、键盘、显示、刷新和关机。 |
| `PASS PC NO UART` | Same image digest, positive `usb_bytes_read`, device refresh, return home and shutdown without a serial port. / 无串口启动，镜像摘要相同，`usb_bytes_read` 为正，设备页刷新后返回主页并关机。 |
| `PASS PC SYSTEM` | Fresh USB boot, `4rltq`, English, Chinese, ASCII and shutdown. / 独立从虚拟 U 盘启动，按 `4rltq` 检查英文、中文、ASCII 画面和关机。 |

In `evidence/system.json`, match the digests for the image, firmware and initial firmware variables to `evidence/boot.json`. For each of `system-en.png`, `system-zh.png` and `system-text.png` in `evidence/`, compare the SHA-256 of the original PNG bytes with the digests listed by filename in `screens_sha256` and by path in `SHA256SUMS`. Read all four values against the refreshed sample. The initial System sample and the no-UART run have no exported screenshots.

将 `evidence/system.json` 的镜像、固件和初始固件变量摘要与 `evidence/boot.json` 比对。逐一核对 `evidence/` 下的 `system-en.png`、`system-zh.png` 和 `system-text.png`，原始 PNG 文件的 SHA-256 须与 `screens_sha256` 中对应文件名和 `SHA256SUMS` 中对应路径的摘要均一致。将每张图的四项数值与刷新后的样本对照。系统页首次采样和无串口启动均不导出截图。

## 2. Rebuild twice and rerun the lab / 双构建并重跑仿真

Use a clean Linux amd64 checkout, local Docker Engine on a Unix socket, Git, GNU build tools including `strip`, Python 3 and the [pinned Rust toolchain](../../rust-toolchain.toml). Fetching build dependencies and the [container](Dockerfile) needs network access. The [CI harness](ci.sh) then runs the tests and both image builds in isolated containers without networking. Run this block independently of the download.

使用干净的 Linux amd64 源码目录、经 Unix 套接字连接的本地 Docker Engine、Git、含 `strip` 的 GNU 构建工具、Python 3 和[锁定的 Rust 工具链](../../rust-toolchain.toml)。获取构建依赖和[构建容器](Dockerfile)需联网。随后 [CI 脚本](ci.sh)在断网隔离容器内测试和构建两次。以下步骤可以独立于归档下载执行。

```bash
(
  set -euo pipefail
  test "$(id -u)" -ne 0
  git diff --quiet HEAD --
  GITHUB_SHA="$(git rev-parse HEAD)"
  RUNNER_TEMP="$(mktemp -d /tmp/paos-live.XXXXXXXX)"
  export GITHUB_SHA RUNNER_TEMP
  dest="$RUNNER_TEMP/pc-live-x86_64"
  printf '%s\n' "$dest"
  cargo build --workspace --locked
  bash distribution/pc/ci.sh "$dest"
  cd "$dest"
  sha256sum --check --strict SHA256SUMS
  sha256sum paos-live-x86_64.img
  cat rebuild.sha256 result.txt
)
```

The harness compares two clean image builds using the same CLI binary, then [boots the image](boot_test.py) from read-only virtual USB. A direct kernel smoke test only checks the environment. Compare `source.txt`, `inputs.sha256`, `smoke/packages.txt`, `first/`, `second/` and the final image digest across runs. Matching builds within one run do not establish reproducibility across machines.

脚本复用同一份命令行二进制，独立组装两次镜像并逐字节比较，再从只读虚拟 U 盘[冷启动镜像](boot_test.py)。直接加载内核的冒烟测试只检查环境。跨运行比较 `source.txt`、`inputs.sha256`、`smoke/packages.txt`、`first/`、`second/` 和最终镜像摘要。单次运行内两次构建一致，仍需另验跨机器复现性。

## 3. Try the guest in QEMU / 在 QEMU 中体验

Optional after section 1 succeeds. Use an isolated Linux desktop with GTK-enabled QEMU and the matching OVMF 4M files. This interactive run attaches only the verified image as read-only virtual USB. Each run gets private firmware variables and a serial log. No network, host disk or shared folder is attached. Use the automated lab for acceptance.

第 1 节通过后可选用。使用隔离的 Linux 桌面、支持 GTK 的 QEMU 及匹配的 OVMF 4M 文件。交互演示只挂接已校验的只读虚拟 U 盘镜像。每次新建固件变量副本和串口日志。不接入网络、宿主磁盘或共享目录。正式验收使用自动化实验。

```bash
(
  set -euo pipefail
  data="${PAOS_RUN:?}/pc-live-x86_64"
  case "$data" in *,*) exit 1 ;; esac
  test "$(id -u)" -ne 0
  test "$(git rev-parse HEAD)" = "${PAOS_COMMIT:?}"
  python3 -B distribution/pc/candidate.py "$data" \
    --commit "$PAOS_COMMIT" --image-sha256 "${PAOS_IMAGE_SHA256:?}"
  code=/usr/share/OVMF/OVMF_CODE_4M.fd
  vars=/usr/share/OVMF/OVMF_VARS_4M.fd
  for fw in "$code" "$vars"; do
    grep -Fxq "$(sha256sum "$fw")" "$data/smoke/boot-inputs.sha256"
  done
  vm="$(mktemp -d /tmp/paos-demo.XXXXXXXX)"
  printf '%s\n' "$vm"
  cp "$vars" "$vm/vars.fd"
  qemu-system-x86_64 -machine q35 -accel tcg -m 1536 -nodefaults \
    -vga std -display gtk -monitor none -nic none -no-reboot -serial "file:$vm/serial" \
    -drive "if=pflash,unit=0,format=raw,readonly=on,file=$code" \
    -drive "if=pflash,unit=1,format=raw,file=$vm/vars.fd" \
    -device qemu-xhci,id=xhci -device usb-kbd,bus=xhci.0,id=keyboard \
    -drive "if=none,id=usb,format=raw,readonly=on,file=$data/paos-live-x86_64.img" \
    -device usb-storage,bus=xhci.0,id=live,drive=usb,removable=on
)
```

Focus the guest window. Wait for each screen. The serial port is output only. / 将焦点切到来宾窗口，每步等画面更新。串口仅用于输出。

| Keys / 按键 | What to check / 观察要点 |
| --- | --- |
| `l` → `l` | Switch to Chinese and back to English. / 切至中文，再切回英文。 |
| `1` → `2` → `3` → `1` | Inspect device memory, tasks and services. Returning to memory retains the sample. / 查看设备内存、任务和服务，回到内存页复用原快照。 |
| `r` → `0` | Refresh on the device page, then return Home. / 在设备页刷新，再返回主页。 |
| `a` → `n` | Request the preset “Show memory usage” and cancel. No new target read. / 选择预设的“查看内存用量”后取消，不新增目标读取。 |
| `a` → `y` → `1` | Wait for the prompt and press a fresh `y` within 60 seconds of `a`. The result and manual view must match on ID, time, total and available KiB. / 等确认页就绪，在按 `a` 后 60 秒内重新按 `y`。结果与手动入口的编号、时间、总量和可用量须完全相同。 |
| `r` | The ID and uptime in ms advance. Total stays fixed. Available memory must stay between zero and total. / 编号和启动后毫秒数递增，总量不变，可用量在零至总量之间。 |
| `2` → `x` → `2` | Wait for Home after `x`. The console PID changes and uptime advances. / 按 `x` 后等待首页，重新进入任务页，检查控制台进程号已变、运行时间继续增加。 |
| `t` → `2` → `0` → `q` | Enter the text console, inspect tasks, return Home and shut down cleanly. / 回退到文本控制台、查看任务、返回主页并受控关机。 |

The local intent router allows **eight launches per boot** with zero monetary charge. Each launch counts even if cancelled. A suggestion requires a fresh confirmation and eligibility check before one read. Pressing `x` replaces the UI and clears its snapshot and pending request. The service retains the launch count in RAM until shutdown. Manual navigation stays available on denial. Check the separate CI log `session_probe.log` for the [UI restart walkthrough](GRAPHICS.md).

本地意图路由**每次开机最多派发八次**，货币费用为零。派发后即使取消也占用一次。建议须经操作者重新确认并复核资格后才能读取一次。按 `x` 重启界面会清除快照和待确认请求，后台服务在内存中保留派发次数，直至关机。拒绝后仍可手动浏览。[界面重启演示](GRAPHICS.md)的验收记录见单独的 CI 日志 `session_probe.log`。

For batch 30, a `y` queued before the prompt is ready must cancel the request without granting access or reading the target. Check the [controlled terminal tests](UNIFIED.md) for input timing. Then repeat the VM command twice with fresh firmware variables for each run.

第 30 批要求确认页就绪前已排队的 `y` 使请求取消，不授权、不读取目标。输入时序以[受控终端测试](UNIFIED.md)为准。再分别运行两次上面的虚拟机命令，每次使用全新的固件变量副本。

1. Replace `-serial "file:$vm/serial"` with `-serial none`. Press `1 → r → 0 → q` to inspect memory, refresh, return home and shut down. / 将 `-serial "file:$vm/serial"` 替换为 `-serial none`，按 `1 → r → 0 → q` 查看内存、刷新、返回主页并关机。
2. Restore the original command. Press `4 → r → l → t → q`. In this isolated VM expect zero non-loopback interfaces, zero block device mounts, zero swap entries and a 65536 KiB RAM state volume. Refresh must advance uptime. Language and text mode changes must retain the refreshed sample. Unavailable fields display `--` on the graphical page. / 恢复原命令，按 `4 → r → l → t → q`。本隔离虚拟机预期非回环接口、块设备挂载和交换项均为零，内存状态卷容量为 65536 KiB。刷新后启动时长须递增，切换语言和文本模式须沿用刷新后的样本。图形页用 `--` 表示不可用。

## 4. Inspect failures and recovery / 排查故障与恢复

- **Build or boot.** Check `tests.log`, `smoke.log`, `first.log`, `second.log` and `boot.log` where available. Keep original diagnostics. Fix the input and rerun in a fresh directory.
- **构建或启动。** 按阶段查看现有的 `tests.log`、`smoke.log`、`first.log`、`second.log` 和 `boot.log`。保留原始诊断，纠正输入后在新目录重跑。
- **Screen or query.** Compare `evidence/boot.json`, `visual.json`, `question.json`, PNGs and `main-serial.log` in the same evidence directory. For the scripted cancel and confirm sequence expect two dispatches, one grant and one confirmed read of guest `/proc/meminfo`. A stale sample needs an explicit refresh. Text fallback preserves access but leaves graphical acceptance open.
- **画面或查询。** 在 `evidence/` 内交叉核对 `boot.json`、`visual.json`、`question.json`、截图和 `main-serial.log`。自动化的取消及确认流程应产生两次派发、一次授权、一次确认后读取来宾 `/proc/meminfo`。快照过期须显式刷新。文本回退可保留操作入口，图形验收仍需通过。
- **Protection or rescue.** Review `protection.json`, `protected-serial.log` and `rescue.json` under `evidence/`. Require zero virtual internal writes and discards, unchanged disk digest and session boot order, no internal mount or swap, and firmware-only behavior for missing and damaged media. Stop for any unexplained change. Restart only with fresh VM state. The separate diskless rescue shares the emulated platform and kernel.
- **保护或救援。** 查看 `evidence/` 下的 `protection.json`、`protected-serial.log` 和 `rescue.json`。要求虚拟内盘写入与丢弃均为零、内盘摘要和会话内启动顺序不变、内盘未挂载且未启用交换空间。介质缺失或损坏时仅观察到固件行为。出现不明变化即停止。重启须使用全新虚拟机状态。独立无盘救援仍共用模拟平台及内核。
- **Receipt recovery.** Review the [two receipt experiments](RECEIPTS.md) separately. Host SQLite tests interrupt transactions. A dedicated offline QEMU lab reuses one temporary FAT32 USB volume across two direct kernel boots with no Live disk. Require `evidence/state-lab.json` to show one dispatch, one synthetic read and one deduction across replay, then denial after revocation. This is a test of PAOS receipt logic, outside the UEFI boot and installation paths.
- **回执恢复。** 分别核查[两项回执实验](RECEIPTS.md)。主机 SQLite 测试模拟事务中断。独立的离线 QEMU 实验不挂接 Live 主盘，两次直接引导内核，复用同一个临时 FAT32 虚拟 U 盘。要求 `evidence/state-lab.json` 显示重放后仍是一次派发、一次模拟读取、一次扣额，随后撤权并拒绝访问。此实验验证 PAOS 回执逻辑，不涉及 UEFI 引导或系统安装。

The [two architecture labs](../../.github/workflows/qemu-boot.yml) publish `paos-qemu-boot-x86_64-evidence` and `paos-qemu-boot-aarch64-evidence`. Match both to the same source revision. After extracting each under its artifact name in the private directory, replay the route decisions separately. Their ISO boot and routing records cannot substitute for the PC USB test.

[双架构实验](../../.github/workflows/qemu-boot.yml)分别归档 `paos-qemu-boot-x86_64-evidence` 和 `paos-qemu-boot-aarch64-evidence`。核对两者对应同一源码修订。在私有目录中分别解压到与归档同名的目录后，单独回放路由决策。ISO 启动与路由记录不能代替 PC 虚拟 U 盘验收。

```bash
(
  set -euo pipefail
  for arch in x86_64 aarch64; do
    python3 -B distribution/qemu/route_audit.py "$arch" \
      "${PAOS_RUN:?}/paos-qemu-boot-$arch-evidence"
  done
)
```

## 5. Distribution limits / 分发边界

[Apache 2.0](../../LICENSE) covers original PAOS materials. See [NOTICE](../../NOTICE). Before redistribution, review the actual kernel, modules, GRUB, BusyBox, libraries, font-derived assets and other dependencies for applicable notices, licenses and corresponding source obligations. The build inventories are a starting point. This guide provides no release signature or license clearance.

PAOS 原创材料采用 [Apache 2.0](../../LICENSE)，详见 [NOTICE](../../NOTICE)。再分发前须逐项审查实际内核、模块、GRUB、BusyBox、库、字体衍生资源及其他依赖涉及的声明、许可和对应源码义务。构建清单可作为核查起点。本文不提供发行签名或许可放行结论。

No physical PC, firmware trust chain, Secure Boot, media readback, real disk protection, independent rescue or power-loss behavior is certified. Preserve firmware policy. A separate device-specific review and authorization remain necessary. This exercise advances no release, system CTS or language evaluation status.

尚未认证具体 PC、固件信任链、安全启动、介质回读、真实内盘保护、独立救援或断电行为。保持固件策略不变，实机仍需按设备独立复核与授权。本实验不推进发行、系统 CTS 或语言评估状态。
