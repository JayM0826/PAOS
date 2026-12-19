# Constellation · Isolated PAOS guests / 隔离的 PAOS 访客

Each role cold-boots the same x86_64 Linux kernel with its own initramfs in a separate QEMU process. The host relays one exchange over dedicated serial streams. The PC Live USB and its boot path are unchanged.

每个角色在独立的 QEMU 进程中使用同一份 x86_64 Linux 内核和各自的内存根文件系统冷启动。宿主通过专用串口转发一次交互。实验不修改 PC Live 启动盘或其引导路径。

| Role / 角色 | Image / 镜像 | Scope / 范围 |
| --- | --- | --- |
| Edge | `edge.gz` | Sample guest memory from `/proc/meminfo` on request. / 收到请求后读取本机访客内存信息。 |
| Server | `server.gz` | Run the packaged Rust CLI with its loader and libraries. / 运行随镜像打包的 Rust 命令行程序及其动态依赖。 |
| Desktop | `desktop.gz` | Draw with a separate panel process and receive local keyboard input. / 由独立面板进程绘制画面，接收本地键盘输入。 |

[Desktop walkthrough and archive verification / 桌面演示与归档复验](../../docs/THREE-GUEST-DEMO.md)

The standard CLI can export the Task Center as HTML. Build the Server CLI without default features in a copy containing no application assets. Only a successful node exit requests poweroff. A failed exit resets the guest and fails the lab.

常规命令行可导出任务中心 HTML。Server 在不含应用资源的独立源码副本中禁用默认特性编译。仅节点正常退出时请求关机，异常退出将重置访客并判定实验失败。

## Select guests / 选择访客

Pass the same option to `build.sh` and `inventory.py`. Both use an absolute directory. The verifier requires exactly the listed archives and `vmlinuz`. Names identify lab duties. A passing inventory alone establishes neither boot success nor Profile conformance.

为 `build.sh` 和 `inventory.py` 传入相同的选项和目录绝对路径。目录中只允许下表所列的归档与 `vmlinuz`，缺一不可。角色名表示实验分工。清单通过不能证明启动成功或符合 Profile 要求。

| Demo mode / 示例模式 | Option / 选项 | Archives / 归档 | Probe / 验证 |
| --- | --- | --- | --- |
| `full` | default / 默认 | `edge.gz`, `server.gz`, `desktop.gz` | Three guests / 三机 |
| `headless` | `--headless` | `edge.gz`, `server.gz` | Two guests / 双机 |
| `edge` | `--role edge` | `edge.gz` | Collector inventory / 采集端清单 |
| `server` | `--role server` | `server.gz` | Server inventory / 服务端清单 |
| `desktop` | `--role desktop` | `desktop.gz` | Desktop inventory / 桌面清单 |

Keep the literal second argument `/inputs/paos` for every build. Only builds containing Server access the file. For Python callers, use `distribution.constellation.inventory.check(images, role="edge")` with an absolute `Path`, substitute another role, use `headless=True` for the pair or omit both options for all three. Mixing the options fails.

构建时第二个参数始终填写 `/inputs/paos`，仅包含 Server 的构建会访问这个文件。Python 调用示例为 `distribution.constellation.inventory.check(images, role="edge")`，其中 `images` 是绝对路径 `Path`。可替换角色名，双机使用 `headless=True`，三机省略两个选项。混用选项会失败。

## Reproduce / 复现

Prepare Git, Bash, GNU tar and Docker. Builds containing Server also need Python 3.11+, binutils (including `strip`), a C compiler, the pinned Rust toolchain and cached Cargo dependencies. The following one-time preparation needs network access. Run it from the trusted revision at the repository root and keep the shell open. Skip this step if the required caches are ready.

准备 Git、Bash、GNU tar 和 Docker。包含 Server 时还需 Python 3.11 以上版本、含 `strip` 的 binutils、C 编译器、锁定的 Rust 工具链与 Cargo 依赖缓存。以下首次准备步骤需要联网。在可信版本的仓库根目录运行，并保留同一终端。所需缓存均已就绪时可跳过。

```bash
set -euo pipefail
cargo fetch --locked  # Skip for edge or desktop alone. / 单独构建 edge 或 desktop 时跳过本行。
PAOS_PC_BUILDER=$(docker build --platform linux/amd64 --pull -q - < distribution/pc/Dockerfile)
```

Use an unprivileged Linux x86_64 account, a local Linux Docker engine and a prebuilt [PC builder](../pc/Dockerfile) for the same revision. Set `PAOS_PC_BUILDER` to its local image ID. Use a trusted checkout. The builder resolves runtime dependencies of the reviewed CLI with `ldd`. No physical disks, KVM, root access on the host or network are needed inside the build and test containers.

使用 Linux x86_64 普通账户、本地 Linux Docker 引擎，以及同一版本预建的 [PC 构建容器](../pc/Dockerfile)。将本地镜像 ID 赋给 `PAOS_PC_BUILDER`。仅使用可信源码，构建器会用 `ldd` 解析已审核的命令行程序的运行库。构建和测试容器不需要物理磁盘、KVM、宿主 root 权限或网络。

Run from the repository root in Bash. Set `mode` to one value from the table. Each run uses a fresh directory.

在仓库根目录使用 Bash 执行。将 `mode` 设为上表中的一种模式，每次使用新目录。

```bash
set -euo pipefail
mode=headless
case "$mode" in
    full) extra=(); probe=run.py ;;
    headless) extra=(--headless); probe=headless.py ;;
    edge|server|desktop) extra=(--role "$mode"); probe= ;;
    *) exit 2 ;;
esac
test "$(id -u)" -ne 0
test -n "${PAOS_PC_BUILDER:?}"
work=$(mktemp -d)
mkdir "$work"/{src,images,results}
git rev-parse HEAD > "$work/commit"
git archive "$(cat "$work/commit")" | tar -xf - -C "$work/src"
inputs=()
if [[ $mode == full || $mode == headless || $mode == server ]]; then
    mkdir "$work"/{inputs,headless}
    (cd "$work/src" && CARGO_TARGET_DIR="$work/target" python3 -B tools/verify_core_headless.py --build "$work/headless")
    strip --strip-debug -o "$work/inputs/paos" "$work/headless/paos"
    chmod 0555 "$work/inputs/paos"
    inputs=(--mount "type=bind,source=$work/inputs,target=/inputs,readonly")
fi
lab=(docker run --rm --pull=never --platform linux/amd64 --network none
     --user "$(id -u):$(id -g)" --cap-drop=ALL --security-opt no-new-privileges
     --workdir /src --mount "type=bind,source=$work/src,target=/src,readonly")
"${lab[@]}" "${inputs[@]}" \
    --mount "type=bind,source=$work/images,target=/images" "$PAOS_PC_BUILDER" \
    bash distribution/constellation/build.sh /images /inputs/paos "${extra[@]}"
"${lab[@]}" --mount "type=bind,source=$work/images,target=/images,readonly" \
    "$PAOS_PC_BUILDER" python3 -B distribution/constellation/inventory.py /images "${extra[@]}"
if [[ -n $probe ]]; then
    "${lab[@]}" --mount "type=bind,source=$work/images,target=/images,readonly" \
        --mount "type=bind,source=$work/results,target=/results" "$PAOS_PC_BUILDER" \
        python3 -B "distribution/constellation/$probe" /images /results
fi
(cd "$work/images" && sha256sum vmlinuz *.gz)
printf '%s\n' "$work"
```

The builder takes an empty absolute output directory. It checks every compressed archive against its in-memory file list. Only Desktop gets the generated font atlas, the panel and display drivers. The two headless roles boot without these assets. Each kernel runs `/init`, mounts devtmpfs, proc, sysfs and a fresh 64 MiB tmpfs at `/state` (1101:1101, 0700), then starts its static `/bin/node`. Each node opens its fixed devices and drops privileges. PID 1 powers off on a successful exit.

构建器接收一个空目录的绝对路径，并将每份压缩归档与内存中的文件清单逐项核对。生成的字体图集、面板和显示驱动仅供桌面使用，两台无界面设备可独立启动。各内核运行 `/init`，挂载 devtmpfs、proc、sysfs，并为 `/state` 新建 64 MiB tmpfs（1101:1101，0700），随后启动静态链接的 `/bin/node`。节点打开指定设备后降权，正常退出时由 PID 1 关机。

## Evidence boundary / 证据边界

Use direct kernel boot with TCG, no network adapter and no attached disk. Keep kernel output on `tty0`. Only the node uses `ttyS0` for bounded ASCII lines terminated by LF. Desktop uses standard VGA and `vga=0x317 video=1024x768`. Acceptance requires the expected role messages and clean guest shutdown. Treat timeout, malformed messages or missing replies as failure. No state survives reboot. This lab cannot establish authenticated peers, durable delivery, physical boot or production readiness.

实验采用 TCG 直接加载内核，不连接网卡或磁盘。内核输出保留在 `tty0`，仅节点通过 `ttyS0` 传输限长、以 LF 结尾的 ASCII 行。桌面使用标准 VGA 和 `vga=0x317 video=1024x768`。验收同时要求角色消息符合预期、访客正常关机。超时、格式错误或缺少回复均视为失败。重启后不保留状态。本实验无法证明节点身份认证、持久交付、实机启动或生产就绪。
