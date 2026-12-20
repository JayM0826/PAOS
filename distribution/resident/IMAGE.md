# Resident · One boot image, two private volumes / 同一启动镜像，两个私有状态卷

[Builder / 构建器](../pc/build.sh) · [PID 1 / 初始进程](init.sh) · [Session runner / 会话运行器](run.py) · [Identity / 身份](IDENTITY.md)

Desktop and Edge boot the same 192 MiB read-only virtual USB image in separate x86-64 UEFI machines. Each machine has its own writable 32 MiB state volume. Rebooting the same role with the same enrollment and volume exercises identity and Core recovery. Micro runs separate firmware. The x86-64 Edge guest tests the service role. A board-native Edge boot needs separate evidence.

Desktop 和 Edge 在两台 x86-64 UEFI 虚拟机中共用一份 192 MiB 只读虚拟 U 盘镜像。每台虚拟机独占一块 32 MiB 可写状态卷。使用原角色、登记材料和状态卷重新启动，验证身份与核心状态恢复。Micro 独立运行固件。这里的 x86-64 Edge 来宾验证边缘服务角色，原生板级启动需单独验收。

## Build / 构建

Use a trusted non-root [Debian 13 x86-64 builder](../pc/Dockerfile) with Python 3.13, one generic amd64 kernel and its matching module tree. The existing PC build inspects the reviewed headless CLI with `ldd`. Use a private Linux filesystem and an empty output directory. From the repository root, with `cli` set to the absolute path of that executable, run the following offline.

在可信的 [Debian 13 x86-64 构建环境](../pc/Dockerfile)中使用普通账户，准备 Python 3.13、唯一的通用 amd64 内核及配套模块。原有 PC 构建流程使用 `ldd` 检查经审核的无屏命令行程序。使用私有 Linux 文件系统及空输出目录。将 `cli` 设为该可执行文件的绝对路径，在仓库根目录离线运行。

~~~bash
set -eu
out=$(mktemp -d)
bash distribution/pc/build.sh --self-test
/usr/bin/python3 -B -m unittest distribution.resident.test_image distribution.resident.test_identity
bash distribution/resident/image.sh "$out" "$cli"
(cd "$out" && sha256sum -c image.sha256)
~~~

The wrapper selects `--resident` and produces `paos-live-x86_64.img`. The older `--assistant` and `--fabric` modes remain available. Check the input and component digests before a trial. Keep a trusted digest separately. The image includes the headless CLI, SQLite, OpenSSL, Python multiprocessing, the routing helper, generated panel assets and an explicit list of guest modules. It excludes host runners, enrollment files and session data. The module list is in the [builder](../pc/build.sh).

包装脚本选择 `--resident` 并生成 `paos-live-x86_64.img`，保留原有 `--assistant` 和 `--fabric` 模式。实验前核对输入与组件摘要，另存一份可信摘要。镜像包含无屏命令行程序、SQLite、OpenSSL、Python 多进程支持、路由工具、生成的面板资源，以及[构建器](../pc/build.sh)明确列出的来宾模块。宿主运行器、登记材料和会话数据留在镜像之外。

## Boot and recovery / 启动与恢复

| Role / 角色 | Guest address / 来宾地址 | Additional access / 额外访问 |
|---|---|---|
| Desktop | `10.77.0.11/24` | Framebuffer and a single USB input event device / 帧缓冲和唯一的 USB 输入事件设备 |
| Edge | `10.77.0.13/24` | Dedicated `org.paos.micro` port / 专用 Micro 串口 |

PID 1 admits only these roles. The trusted QEMU host supplies the role, `ca.crt`, `peer.crt`, `peer.key` and `pins.json` via `fw_cfg`. Each enrollment file must be 1–8192 bytes. PID 1 copies them to private RAM, masks the firmware interface, configures the isolated network without a default gateway, and runs `distribution.resident.guest` as UID/GID 1101 with no supplementary groups, no capability bounding set and no privilege gain. Role selection, enrollment and wiring rely on a trusted host.

初始进程只接受表中两种角色。可信 QEMU 宿主通过 `fw_cfg` 注入角色、`ca.crt`、`peer.crt`、`peer.key` 和 `pins.json`。每份登记文件限 1–8192 字节。初始进程将材料复制到私有内存，遮蔽固件入口，配置无默认网关的隔离网络，以 UID/GID 1101 启动 `distribution.resident.guest`，清空附加组和能力边界集并禁止提权。角色选择、登记与连线依赖可信宿主。

1. The [formatter](../assistant/run.py) creates a new anonymous RAM file per role. PID 1 never formats storage. It requires one writable `/dev/vda` with the test serial `paos-assist-60`, 65536 sectors, ext4 and label `PAOSSTATE`. / [格式化程序](../assistant/run.py)为每个角色新建独立匿名内存文件。初始进程不格式化存储，只接受一块可写 `/dev/vda`，测试序列号为 `paos-assist-60`，大小为 65536 个扇区，文件系统为 ext4，卷标为 `PAOSSTATE`。
2. A read-only mount suppresses journal replay while validating the volume root. After remounting for writes, PID 1 checks the layout again and rejects changes to freshness. Both mounts require `nosuid,nodev,noexec`. / 首次只读挂载禁用日志回放并核验卷根目录。重新可写挂载后再次核验，拒绝新旧状态发生变化的卷。两次挂载都要求 `nosuid,nodev,noexec`。
3. The initial seed `PAOS-ASSIST-60` permits one new session. PID 1 creates `/persist/session` (1101:1101, mode 0700), records the role in root-only `/persist/.resident-role`, renames the seed to `PAOS-RESIDENT-90`, syncs and exports `RESIDENT_FRESH=1`. / 初始标记 `PAOS-ASSIST-60` 只允许新建一次会话。初始进程创建 `/persist/session`（1101:1101，权限 0700），用仅根用户可访问的 `/persist/.resident-role` 标记角色，将初始标记改名为 `PAOS-RESIDENT-90`，同步后向来宾传入 `RESIDENT_FRESH=1`。
4. Reuse requires the consumed seed, role binding and protected session directory together. Only then does the guest receive `RESIDENT_FRESH=0`. Invalid or partial layouts stop boot. The guest additionally verifies its identity and ledger. / 复用时必须同时具有已使用标记、匹配的角色绑定和受保护的会话目录，来宾才会收到 `RESIDENT_FRESH=0`。布局异常或不完整时停止启动。来宾还要核验自身身份和账本。

State lasts for the runner's lifetime. Lab markers prevent accidental reuse and swaps. They cannot prevent host replacement of the entire volume or rollback. No physical device, installation, public network or real provider is involved.

状态仅在运行器持有内存卷期间保留。实验标记用于防止误复用和串盘，无法防止宿主替换整个状态卷或回滚。本实验不涉及实机、安装、公网或真实模型服务。
