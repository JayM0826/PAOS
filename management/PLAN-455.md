# 455 · Isolated Debian acceptance / 隔离 Debian 验收

[#519](https://github.com/JayM0826/PAOS/issues/519) · [ADR-070](../spec/adr/ADR-070-full-preview.md) · Full · bced4b5d4b769fbada258af3b1425a03626e7e63

Use the exact [454 archive and boot pins](PLAN-454.md) on a trusted Debian 13 amd64 machine with unprivileged user namespaces, Bash, APT, dpkg, util-linux and coreutils. Use an existing private local filesystem with no concurrent writers. Use only approved authenticated Debian repositories. This test extracts package data without maintainer scripts. It shares the Linux kernel and uses a private process, network and mount namespace. It does not install a new OS or prove a physical or graphical boot.
在可信 Debian 13 amd64 主机使用 [454 原包及双摘要](PLAN-454.md)。需非特权用户命名空间、Bash、APT、dpkg、util-linux 和 coreutils。使用无并发写入的私有本地目录和可信认证软件源。测试只提取包内容，不执行维护脚本。隔离进程、网络和挂载，共享宿主内核。未安装全新操作系统，未验实机或图形启动。

## Repeat / 复验

Run from a reviewed checkout. Set ARCHIVE, ARCHIVE_PIN and BOOT_PIN separately. Use a fresh directory for each run. Preserve the log and package hashes. Never mix third-party files into the package cache.
在已审仓库中设置归档路径和两项独立可信摘要。每次用新目录，保留日志与包摘要。禁止向包目录混入第三方文件。

~~~bash
set -eu
work=$(mktemp -d)
mkdir -p "$work/debs/partial"
touch "$work/status"
apt-get -o Dir::State::status="$work/status" -o Dir::Cache::archives="$work/debs" \
  --no-install-recommends --download-only -y install python3 qemu-system-x86 mtools coreutils util-linux bash tar gzip
(cd "$work/debs" && sha256sum *.deb) > "$work/debian.sha256"
bash distribution/preview/clean_root.sh "$(mktemp -d "$work/root.XXXXXX")" "$work/debs" \
  "$ARCHIVE" "$ARCHIVE_PIN" "$BOOT_PIN"
~~~

The recorded run used 117 packages verified against local APT SHA-256 metadata, including cached downloads. Test account UID 1000, offline QEMU, 46 files, SDK install and project creation after moving the original bundle. No Rust compilation in this root.
本轮使用 117 个按本地 APT 元数据核对 SHA-256 的软件包，含缓存文件。测试账号 UID 1000，断网启动 QEMU，核对 46 个文件，安装 SDK，移开原包后创建项目。此环境未编译 Rust。

## Provenance / 组件来源

Run `python3 -IB distribution/preview/sources455.py "$BUILD_OUTPUT"` on the original trusted builder. The TSV gives binary package, binary version, source package, source version and matched file count. It hashes installed bytes for selected userspace files and OVMF. [Recorded table](sources455.tsv) covers 555 paths in 20 packages. A mismatch stops the check. This subset cannot certify completeness or redistribution.
在原可信构建机运行上述命令。表中依次为二进制包、版本、源码包、版本和匹配文件数。对选定用户空间文件和 OVMF 核对本地字节摘要，差异即停。[记录表](sources455.tsv)覆盖 20 包的 555 个路径，仅供来源审查。

Kernel package linux-image-6.12.122+deb13-amd64 6.12.122-1 matched APT SHA-256 `0a8bcdd2e6177a15a3226a1e0e51b9b2d1d7b8f7a4c803fbcf934534f94350f1`. The extracted kernel matched the builder input `13ded5fca1b02fa7d147024193ada49840330bbd75383be2559ad0d68a49a04b`. Keep [release gates](../distribution/preview/RELEASE.md) open for kernel modules, generated bootloader and glyphs, Rust dependencies, corresponding sources, notices and owner approval.
内核包与 APT 摘要相符，提取内核与构建输入相符。内核模块、引导器和字形生成物、Rust 依赖、对应源码、声明及负责人批准仍需按[发行规则](../distribution/preview/RELEASE.md)核验。
