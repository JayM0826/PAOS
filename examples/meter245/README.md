# Read available memory on Linux / 在 Linux 读取可用内存

Run this local demonstration from the root of a trusted PAOS checkout as a
non-root user. Use Python 3.11+, Rust with Cargo, a C toolchain for bundled
SQLite, and a Linux /tmp supporting O_TMPFILE, hard links and directory sync.
Keep /proc mounted. The sample needs no separate Meter repository, model key,
VM or Python packages.

请在可信 PAOS 工作副本根目录用 Linux 普通账户操作。准备 Python 3.11
或更高版本、Rust 和 Cargo、编译内置 SQLite 所需的 C 工具链。挂载 /proc，
确保 Linux 的 /tmp 支持匿名临时文件、硬链接和目录同步。无需另取 Meter
仓库、模型密钥、虚拟机或第三方 Python 包。

Review [meter.json](meter.json) before running. It declares only memory.read
for org.demo.meter with the available_mib view. The expected SHA-256 below
pins all 81 ASCII bytes, including the absence of a final newline. Verify the
checkout and Core independently. A matching sample digest alone grants no
authority.

运行前审核 [meter.json](meter.json)。它只为 org.demo.meter 声明
memory.read 的 available_mib 视图。以下 SHA-256 固定了全部 81 个 ASCII
字节，文件末尾没有换行。请独立核验工作副本和 Core，样例摘要一致本身不构成授权。

~~~bash
set -eu
umask 077
printf '%s  %s\n' aeac766f337a1d57ab41f247b0eeb1d87cff9c2cd7ca4c3cf305170dc5bac635 examples/meter245/meter.json | sha256sum -c -
cargo build --locked -p paos-cli --bin paos --target-dir target
python3 -B examples/meter245/accept.py --cli "$(pwd -P)/target/debug/paos"
~~~

With a reviewed prebuilt Linux binary, skip the build and pass its absolute
path without symlinks to --cli. Cargo may need to fetch locked dependencies
for a fresh build. The consumer uses only the public
[operator CLI](../../distribution/unified/app_tool.py) in the current checkout.
You can copy accept.py and meter.json together elsewhere and invoke the script
by its new path from the same checkout root.

已有审核过的 Linux 二进制文件时，可跳过构建，将无符号链接的绝对路径传给
--cli。首次构建时 Cargo 可能需要下载锁定的依赖。示例仅调用当前工作副本的
[操作命令](../../distribution/unified/app_tool.py)。也可将 accept.py 与
meter.json 一起复制到其他目录，仍从工作副本根目录按新路径运行脚本。

Expect exit 0 after these five steps. The reading varies with the Linux host.
The script uses a fresh private temporary registry and stops on unexpected
results without retrying. These denials test the operator interface only.

五步全部符合预期后退出码为 0。读数随 Linux 宿主机状态变化。脚本使用新建的
私有临时登记目录，出现意外结果即停止，不重试。两次拒绝只验证操作命令的行为。

| Step / 步骤 | Expected / 预期 |
| --- | --- |
| Install / 安装 | installed |
| Run with an incorrect digest / 使用错误摘要运行 | Refused, no reading / 拒绝且无读数 |
| Run with the reviewed digest / 使用核定摘要运行 | done, available_mib, integer MiB / 整数 MiB |
| Remove / 卸载 | removed |
| Run with the same reviewed digest / 再用核定摘要运行 | Refused, no reading / 拒绝且无读数 |
