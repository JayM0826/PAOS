# Build the three profiles / 三规格统一构建

One command selects the lab target, board support and task for each profile. Each row describes the current demonstration. Other combinations can be added behind the same profile contracts.

统一命令按规格选择实验目标、板级支持和任务。下表是本次演示的组合，后续可按同一规格契约增加其他组合。

| Profile / 规格 | Board and role / 板级目标和职责 | Files / 产物 |
| --- | --- | --- |
| [Full](full/README.md) | x86-64 q35 UEFI · delegate and query / 委托与查询 | `full.img`, `bzImage`, `x86.config` |
| [Edge](edge/README.md) | AArch64 virt · offline decision and receipt / 离线决策与回执 | `Image`, `edge.cpio.gz`, `arm64.config` |
| [Micro](micro/README.md) | Cortex-M3 MPS2-AN385 · simulated light sensor and lamp / 模拟光照与灯具 | `micro.elf` |

## First build / 首次构建

Use a trusted non-root x86-64 Linux lab, a clean source tree and Python 3.11+. Run from the repository root. Each output directory must be new, with an existing parent. Keep logs and the kernel cache outside it. The Micro build needs Clang and LLD with ARM support. It can run without Linux kernel sources, Rust, a display or either RTOS.

在可信 x86-64 Linux 实验环境用普通账户和 Python 3.11 及以上版本，从干净的仓库根目录执行。每次输出到已有父目录下的新目录。日志与内核缓存请放在产物目录之外。Micro 使用支持 ARM 的 Clang 与 LLD，可独立构建，无需 Linux 内核源码、Rust、屏幕或 RTOS。

```sh
work=$(mktemp -d)
python3 -B -m distribution.triad build "$work/firmware" --profile micro
python3 -B -m distribution.triad verify "$work/firmware" --profile micro
python3 -B -m unittest -v distribution.triad.test_build
```

For the two Linux targets, provision the [kernel build tools](kernel/build.sh) and the trusted Debian source package named below. The [extractor](kernel/extract.sh) checks its pinned digest before unpacking. Edge needs the GNU AArch64 cross compiler and static libc. Full needs the trusted PAOS CLI built from this checkout, GCC, static libc, cpio, gzip, EFI GRUB tools, dosfstools and mtools. Full includes the CLI loader and libraries discovered by `ldd`. Use only trusted inputs.

两个 Linux 目标需要[内核构建工具](kernel/build.sh)和下列可信 Debian 源码包。[解包脚本](kernel/extract.sh)核验锁定摘要后再解包。Edge 需要 GNU AArch64 交叉编译器与静态 libc。Full 需要从本次源码构建的可信 PAOS CLI、GCC、静态 libc、cpio、gzip、EFI GRUB 工具、dosfstools 和 mtools。Full 通过 `ldd` 找到 CLI 所需的加载器与库并打包，仅使用可信输入。

```sh
bash distribution/triad/kernel/extract.sh linux-source-6.12_6.12.122-1_all.deb "$work/src"
export PAOS_LINUX_SRC="$work/src/linux-source-6.12"
export PAOS_KERNEL_WORK="$work/cache"
export PAOS_JOBS=6
cargo build --release --locked -p paos-cli
export PAOS_CLI="$PWD/target/release/paos"
python3 -B -m distribution.triad build "$work/system" > "$work/build.json"
pin=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["manifest_sha256"])' < "$work/build.json")
python3 -B -m distribution.triad verify "$work/system" --profile all --sha256 "$pin"
python3 -B -m distribution.triad.run "$work/system" --sha256 "$pin"
```

Select `--profile full` or `--profile edge` to build only the corresponding kernel and payload. The default `all` builds both kernels, then packages three targets concurrently. Reuse a cache only for sequential builds from the same trusted sources. A failed build leaves its work for diagnosis. Retry with a fresh output directory.

用 `--profile full` 或 `--profile edge` 单独构建该目标的内核和负载。默认 `all` 先构建两套内核，再并行打包三种规格。仅在相同可信源码的串行构建间复用缓存。失败时保留现场供排查，重试请换新目录。

## Checking an output / 核验产物

With writers stopped, `verify` reconstructs the exact file list, selected roles, board bindings, SHA-256 hashes of the direct recipe files and every artifact, including generated Linux configurations. It checks selected image headers, GPT metadata, required configuration lines and the Edge archive layout. It rejects changed recipe bytes, links, extra files and noncanonical manifests. Keep the printed digest separately and pass `--sha256` to detect changes to both outputs and `manifest.json`. Use explicit `--profile all` to require the complete set. Without a profile the verifier accepts any one supported set.

停写后，`verify` 重建精确文件列表、职责、板级绑定、直接构建配方和全部产物的 SHA-256 摘要，其中包括生成的内核配置。检查范围还包括部分镜像头、GPT 元数据、必需配置行和 Edge 归档布局。配方字节变化、链接、多余文件和非规范清单均被拒绝。独立保存输出的清单摘要，用 `--sha256` 检测产物与 `manifest.json` 同时被改写的情形。指定 `--profile all` 要求全套产物，省略规格时接受任一支持的组合。

This local record is unsigned. Trust in source archives, compilers, CLI, libraries and cache remains with the builder. Checkouts need identical recipe bytes. The checks cannot prove which sources produced a binary, resolve conflicting kernel settings, prove embedded content matches external files or demonstrate a boot. The [UART run](WIRE.md) supplies separate execution evidence. The lab keeps the existing [Forge recipes](../forge/PROFILES.md) available for prior experiments.

本地记录未签名。源码归档、编译器、CLI、依赖库和缓存由构建者核验，复查版本需保留相同配方字节。检查无法证明二进制来源、解析冲突的内核配置、证明内嵌内容与外部文件一致或证明实际启动。执行证据由独立的[串口联验](WIRE.md)提供。既有 [Forge 配方](../forge/PROFILES.md)继续支持原实验。
