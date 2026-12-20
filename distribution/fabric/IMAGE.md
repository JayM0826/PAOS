# One UEFI image for three roles / 三个角色共用一个 UEFI 镜像

[PC builder](../pc/build.sh) · [Boot policy / 启动策略](init.sh) · [Guest files / 来宾文件](image_pack.py) · [Lab / 联验](run.py)

## Build twice / 两次独立构建

Use a trusted Debian trixie x86_64 Linux builder with the [PC packages](../pc/Dockerfile), Python 3.13, one readable kernel with matching module indexes and the reviewed [headless CLI](../../tools/verify_core_headless.py) at `/inputs/paos`. Run offline, from the repository root, as an ordinary user. Use a private Linux filesystem. Never supply an untrusted CLI. The builder inspects its dynamic dependencies with `ldd`.

在可信的 Debian trixie x86_64 Linux 环境中准备 [PC 构建依赖](../pc/Dockerfile)、Python 3.13、单个可读内核及对应模块索引。将已审核的[无屏 CLI](../../tools/verify_core_headless.py) 放到 `/inputs/paos`。以普通用户在仓库根目录离线运行，输出放入私有 Linux 文件系统。构建器用 `ldd` 检查动态依赖，不能传入不可信程序。

```bash
set -eu
out=$(mktemp -d /tmp/paos-fabric.XXXXXXXX)
mkdir "$out/first" "$out/second"
for build in first second; do
    bash distribution/pc/build.sh "$out/$build" /inputs/paos --fabric
    (cd "$out/$build" && sha256sum -c image.sha256)
done
cmp "$out/first/paos-live-x86_64.img" "$out/second/paos-live-x86_64.img"
cmp "$out/first/image.sha256" "$out/second/image.sha256"
```

The 192 MiB raw image uses the PC GPT, GRUB, kernel, USB and framebuffer path. `--fabric` selects a separate RAM-only init, virtio network and RNG drivers, QEMU configuration driver, role-independent service modules and framebuffer assets. The CLI and [routing helper](route.c) are local executables. Python runs only in Linux guests. Micro still uses the [Cortex-M3 build](../indicator/README.md). Compare only builds with identical inputs. `inputs.sha256` records the CI container lock or local tool versions. `components.sha256` covers packaged files. Checksums alone cannot establish trust.

192 MiB 原始镜像复用 PC 的 GPT、GRUB、内核、USB 和帧缓冲构建路径。`--fabric` 选用独立的内存启动脚本、virtio 网卡与随机数驱动、QEMU 配置驱动、通用服务模块和图形资源。CLI 和[路由助手](route.c)在来宾本地执行。仅 Linux 来宾使用 Python，Micro 继续采用 [Cortex-M3 固件](../indicator/README.md)。仅比较输入完全相同的构建。`inputs.sha256` 记录 CI 容器锁或本地工具版本，`components.sha256` 覆盖已打包文件。校验和不能提供来源认证。

## Boot boundary / 启动边界

Use the [isolated runner](run.py) with the same read-only image for each guest. The runner supplies the role and ephemeral enrollment through QEMU `fw_cfg` under `opt/paos/`. No device identity or private key is baked into the USB image. A role chooses the interface and address. The [trust module](trust.py) separately validates enrollment and peer identity.

用[隔离运行器](run.py)为每台来宾加载同一份只读镜像。运行器从 QEMU `fw_cfg` 的 `opt/paos/` 注入角色与临时登记材料。USB 镜像不含设备身份或私钥。角色用于选择接口与地址，[信任模块](trust.py)另行核验登记和对端身份。

| Role / 角色 | Profile / 规格 | IPv4 | Device granted / 开放设备 |
|---|---|---|---|
| desktop | Full | 10.77.0.11/24 | framebuffer / 帧缓冲 |
| server | Full | 10.77.0.12/24 | none / 无 |
| edge | Edge | 10.77.0.13/24 | Dedicated virtio port to Micro UART / 专用 virtio 端口连接 Micro 串口 |

Edge looks up the single named port `org.paos.micro` in sysfs. The kernel must include virtio console support. PID 1 binds the character device inside devtmpfs at `/dev/paos-micro` before dropping privileges. The console cannot write boot text to the indicator.

Edge 在 sysfs 中查找名称为 `org.paos.micro` 的唯一端口。内核须内建 virtio 控制台支持。初始进程降权前在 devtmpfs 中将字符设备绑定到 `/dev/paos-micro`，控制台不会将启动文本写到指示器。

PID 1 accepts only those roles. Each of `ca.crt`, `peer.crt`, `peer.key` and `pins.json` must have 1–16,384 bytes. The files reside in a 64 MiB tmpfs with mode 0600. The service starts once with UID/GID 1101, no supplementary groups, an empty capability bounding set and no new privileges. No default gateway is configured. A malformed role or missing file stops startup. The lab assumes a trusted hypervisor and temporary credentials. Any admitted service code runs in the same trusted guest account. It has no independent per-application sandbox. Shutdown discards the state.

初始进程只接受上述三种角色。`ca.crt`、`peer.crt`、`peer.key`、`pins.json` 每份登记材料限 1 至 16,384 字节，权限为 0600，存于 64 MiB 内存文件系统。服务仅启动一次，UID/GID 均为 1101，清空附加组和能力边界集，禁止获得新特权。未配置默认网关。角色格式错误或缺少文件即停止启动。本实验假设虚拟机管理器可信，凭据仅本轮使用。获准运行的代码共用同一个可信来宾账户，尚无独立应用沙箱。关机后状态丢弃。

For the original offline PC path, omit `--fabric` and use the [PC Live tests](../pc/LIVE.md) on a separate output. Neither variant authorizes writing physical media, connecting a real LAN or signing a release.

原有离线 PC 路径省略 `--fabric`，在另一输出目录运行 [PC Live 测试](../pc/LIVE.md)。两种构建均未授权实物写盘、接入实际局域网或发行签名。
