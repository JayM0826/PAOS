# Constellation · Isolated PAOS guests / 隔离的 PAOS 访客

Each role cold-boots the same x86_64 Linux kernel with its own initramfs in a separate QEMU process. The host relays one exchange over dedicated serial streams. The PC Live USB and its boot path are unchanged.

每个角色在独立的 QEMU 进程中使用同一份 x86_64 Linux 内核和各自的内存根文件系统冷启动。宿主通过专用串口转发一次交互。实验不修改 PC Live 启动盘或其引导路径。

| Role / 角色 | Image / 镜像 | Scope / 范围 |
| --- | --- | --- |
| Edge | `edge.gz` | Sample guest memory from `/proc/meminfo` on request. / 收到请求后读取本机访客内存信息。 |
| Server | `server.gz` | Run the packaged Rust CLI with its loader and libraries. / 运行随镜像打包的 Rust 命令行程序及其动态依赖。 |
| Desktop | `desktop.gz` | Draw with a separate panel process and receive local keyboard input. / 由独立面板进程绘制画面，接收本地键盘输入。 |

[Desktop walkthrough and archive verification / 桌面演示与归档复验](../../docs/THREE-GUEST-DEMO.md)

The standard CLI can export the Task Center as HTML. Build the Server CLI without default features in a copy containing no application assets. Check the three-role inventory in `full` mode. The two-role `headless` test has no Desktop archive and verifies its own transcript. Only a successful node exit requests poweroff. A failed exit resets the guest and fails the lab.

常规命令行可导出任务中心 HTML。Server 在不含应用资源的独立源码副本中禁用默认特性编译。三角色清单检查适用于 `full` 模式。双机 `headless` 不含桌面归档，单独核验交互记录。仅节点正常退出时请求关机，异常退出将重置访客并判定实验失败。

## Reproduce / 复现

For a fresh checkout, prepare Python 3.11+, Git, Bash, GNU tar and binutils (including `strip`), a C compiler, Cargo and Docker. The following one-time preparation needs network access. Run it from the trusted revision at the repository root and keep the shell open. Skip this step if both caches are ready.

新环境请准备 Python 3.11 以上版本、Git、Bash、GNU tar、含 `strip` 的 binutils、C 编译器、Cargo 与 Docker。以下首次准备步骤需要联网。在可信版本的仓库根目录运行，并保留同一终端。依赖和镜像均已就绪时可跳过。

```bash
set -euo pipefail
cargo fetch --locked
PAOS_PC_BUILDER=$(docker build --platform linux/amd64 --pull -q - < distribution/pc/Dockerfile)
```

Use an unprivileged Linux x86_64 account, a local Linux Docker engine, the pinned Rust toolchain, cached Cargo dependencies and a prebuilt [PC builder](../pc/Dockerfile) for the same revision. Set `PAOS_PC_BUILDER` to its local image ID. Use a trusted checkout. The builder resolves runtime dependencies of the reviewed CLI with `ldd`. No physical disks, KVM, root access on the host or network are needed inside the build and test containers.

使用 Linux x86_64 普通账户、本地 Linux Docker 引擎、仓库锁定的 Rust 工具链、已缓存的 Cargo 依赖，以及同一版本预建的 [PC 构建容器](../pc/Dockerfile)。将本地镜像 ID 赋给 `PAOS_PC_BUILDER`。仅使用可信源码，构建器会用 `ldd` 解析已审核的命令行程序的运行库。构建和测试容器不需要物理磁盘、KVM、宿主 root 权限或网络。

Run from the repository root in Bash. Batch 33 uses `--headless`. For a revision containing Desktop and the panel, change `mode=headless` to `mode=full` and rerun in a fresh directory. The default build requires all three roles.

在仓库根目录使用 Bash 执行。第 33 批使用 `--headless`。在包含桌面和面板源码的版本上，将 `mode=headless` 改成 `mode=full`，重新执行并使用新目录。默认构建缺少任何角色都会失败。

```bash
set -euo pipefail
mode=headless
test "$(id -u)" -ne 0
test -n "${PAOS_PC_BUILDER:?}"
work=$(mktemp -d)
mkdir "$work"/{src,inputs,images,results}
git rev-parse HEAD > "$work/commit"
git archive "$(cat "$work/commit")" | tar -xf - -C "$work/src"
mkdir "$work/headless"
(cd "$work/src" && CARGO_TARGET_DIR="$work/target" python3 -B tools/verify_core_headless.py --build "$work/headless")
strip --strip-debug -o "$work/inputs/paos" "$work/headless/paos"
chmod 0555 "$work/inputs/paos"
lab=(docker run --rm --pull=never --platform linux/amd64 --network none
     --user "$(id -u):$(id -g)" --cap-drop=ALL --security-opt no-new-privileges
     --workdir /src --mount "type=bind,source=$work/src,target=/src,readonly")
extra=()
probe=run.py
if [[ $mode == headless ]]; then
    extra=(--headless)
    probe=headless.py
fi
"${lab[@]}" --mount "type=bind,source=$work/inputs,target=/inputs,readonly" \
    --mount "type=bind,source=$work/images,target=/images" "$PAOS_PC_BUILDER" \
    bash distribution/constellation/build.sh /images /inputs/paos "${extra[@]}"
if [[ $mode == full ]]; then
    "${lab[@]}" --mount "type=bind,source=$work/images,target=/images,readonly" \
        "$PAOS_PC_BUILDER" python3 -B distribution/constellation/inventory.py /images
fi
"${lab[@]}" --mount "type=bind,source=$work/images,target=/images,readonly" \
    --mount "type=bind,source=$work/results,target=/results" "$PAOS_PC_BUILDER" \
    python3 -B "distribution/constellation/$probe" /images /results
(cd "$work/images" && sha256sum vmlinuz *.gz)
printf '%s\n' "$work"
```

The builder takes an empty absolute output directory. It checks every compressed archive against its in-memory file list. Only Desktop gets the generated font atlas, the panel and display drivers. The two headless roles boot without these assets. Each kernel runs `/init`, mounts devtmpfs, proc, sysfs and a fresh 64 MiB tmpfs at `/state` (1101:1101, 0700), then starts its static `/bin/node`. Each node opens its fixed devices and drops privileges. PID 1 powers off on a successful exit.

构建器接收一个空目录的绝对路径，并将每份压缩归档与内存中的文件清单逐项核对。生成的字体图集、面板和显示驱动仅供桌面使用，两台无界面设备可独立启动。各内核运行 `/init`，挂载 devtmpfs、proc、sysfs，并为 `/state` 新建 64 MiB tmpfs（1101:1101，0700），随后启动静态链接的 `/bin/node`。节点打开指定设备后降权，正常退出时由 PID 1 关机。

## Evidence boundary / 证据边界

Use direct kernel boot with TCG, no network adapter and no attached disk. Keep kernel output on `tty0`. Only the node uses `ttyS0` for bounded ASCII lines terminated by LF. Desktop uses standard VGA and `vga=0x317 video=1024x768`. Acceptance requires the expected role messages and clean guest shutdown. Treat timeout, malformed messages or missing replies as failure. No state survives reboot. This lab cannot establish authenticated peers, durable delivery, physical boot or production readiness.

实验采用 TCG 直接加载内核，不连接网卡或磁盘。内核输出保留在 `tty0`，仅节点通过 `ttyS0` 传输限长、以 LF 结尾的 ASCII 行。桌面使用标准 VGA 和 `vga=0x317 video=1024x768`。验收同时要求角色消息符合预期、访客正常关机。超时、格式错误或缺少回复均视为失败。重启后不保留状态。本实验无法证明节点身份认证、持久交付、实机启动或生产就绪。
