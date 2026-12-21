# Unified image build / 统一镜像构建

Use the [PC builder](../pc/Dockerfile) on x86-64 Linux as an unprivileged account with a fixed source snapshot. Supply a trusted, executable, single-link headless Rust CLI file. The builder inspects its runtime libraries with `ldd`. Keep at least 1 GiB free for simultaneous assembly. No download, enrollment, disk device or VM is required.

使用 [PC 构建环境](../pc/Dockerfile)，以 x86-64 Linux 普通账户在固定源码快照中运行。提供受信任、可执行且只有一个硬链接的无界面 Rust CLI 文件，构建脚本会用 `ldd` 查看运行库。并行构建建议至少预留 1 GiB 空间。无需下载、登记、访问磁盘设备或运行虚拟机。

```bash
set -eu
work=$(mktemp -d)
install -m 755 /inputs/paos "$work/paos"
pin=$(python3 -B -m distribution.unified.build --profile all --target all \
    --out "$work/bundle" --cli "$work/paos")
printf '%s\n' "$pin" > "$work/manifest.sha256"
python3 -B -m distribution.unified.build --profile all --target all \
    --out "$work/bundle" --verify "$pin"
python3 -B -m distribution.unified.build --profile micro --target cortex-m3 --out "$work/mcu"
python3 -B -Werror -m unittest distribution.unified.test_build
```

| Profile / 规格 | Target / 目标 | Output / 产物 | Scope / 范围 |
|---|---|---|---|
| full | x86_64 | `full/paos-live-x86_64.img` | UEFI desktop, standalone fallback, planner, keyboard and panels / UEFI 桌面、独立后备模式、规划、键盘和界面 |
| edge | x86_64 | `edge/paos-live-x86_64.img` | UEFI headless peer with Core, services and persistent volume support / 无屏 UEFI 节点，含核心、服务和持久卷支持 |
| micro | cortex-m3 | `micro/indicator.elf` | MPS2-AN385 Thumb firmware with indicator and health protocol / 带指示与健康协议的 Thumb 固件 |

Selectors intersect. `all` covers that column only. For example `--profile all --target x86_64` builds Full and Edge. Unsupported combinations fail. The separate [legacy ARM64 Edge build](../triad/BUILD.md) uses `python3 -B -m distribution.triad build ABS_NEW_ROOT --profile edge` with its own kernel inputs and direct boot recipe. It does not participate in this session.

两个选择项取交集。`all` 仅覆盖对应列。例如 `--profile all --target x86_64` 同时构建 Full 和 Edge。无效组合直接报错。[原有 ARM64 Edge 配方](../triad/BUILD.md)通过 `python3 -B -m distribution.triad build ABS_NEW_ROOT --profile edge` 独立构建，使用单独的内核输入和直接引导方式，不参与本次统一会话。

## Verification / 核验

A build creates a new absolute output directory with one subdirectory per selected profile. Keep this tree separate from mutable run state. The builder checks the component graph, rejects duplicate ownership, runs the actual recipes concurrently, reads the GPT and all four ESP files back from each image and checks each initramfs file against `components.sha256`. It checks the role, guest modules against the checkout, driver inclusion and load order, asset groups and CLI digest. The Micro check covers ARM ELF layout, reset vector and protocol strings in the mapped code. Only then does it write `manifest.json` with relative artifact paths, sizes, SHA-256 values and dependencies. Keep the printed digest separately. Recheck with the same selection and unchanged source after all writers stop. Discard incomplete builds.

构建时指定尚不存在的绝对目录，每个选中规格占一个子目录。运行状态另存。构建器检查组件依赖图，拒绝文件归属冲突，并行调用实际配方。从镜像回读 GPT 与四个 ESP 文件，逐项对照 `components.sha256` 核验初始内存文件系统，检查角色、来宾模块与源码是否一致、驱动集合和加载顺序、界面资源组及 CLI 摘要。Micro 检查 ARM ELF 布局、复位向量及代码段内的协议标识。通过后才生成 `manifest.json`，记录相对路径、大小、SHA-256 与组件依赖。单独保管输出摘要。停止所有写入后，使用相同选择项和源码复验。失败时弃用未完成的构建。

These local consistency checks assume trusted tools, build inputs and private directories. They do not establish binary provenance, signatures, successful execution or physical compatibility. Boot and protocol tests are separate. The EFI and Micro artifacts contain no provisioned credentials.

本地一致性检查依赖可信工具、构建输入和私有目录。二进制来源、签名、启动成功和实机兼容性需要另行验证。启动和协议测试独立执行。EFI 镜像与 Micro 固件不预置登记凭据。
