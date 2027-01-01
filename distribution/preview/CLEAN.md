# First boot on a clean host / 净机首次启动

Use a private x86-64 Linux or WSL2 account, never root. This private candidate runs a Full guest under QEMU. No USB stick, physical disk, model key, checkout, pip packages or Rust compiler is needed to boot. Keep your archive, session volumes and reports private. No hardware compatibility claim.

使用 x86-64 Linux 或 WSL2 普通账号。私有候选包在 QEMU 中运行 Full 来宾。启动无需 U 盘、物理磁盘操作、模型密钥、源码仓库、pip 依赖或 Rust 编译器。归档、会话卷和报告只供本地使用。此流程不证明实机兼容性。

## Prepare / 准备

On Debian 13 or Ubuntu 24.04 provide Python 3.11+, GNU tar, gzip, coreutils and qemu-system-x86. A GUI additionally needs a graphical session and QEMU GTK or SDL support (often qemu-system-gui). Provision dependencies through your approved package source before running offline. The checker installs nothing. Allow at least 1.5 GiB for the guest alone and space for the extracted bundle, logs and a 256 MiB volume per persistent session.

Debian 13 或 Ubuntu 24.04 需准备 Python 3.11+、GNU tar、gzip、coreutils 和 qemu-system-x86。图形模式另需显示环境及 QEMU GTK 或 SDL 支持，通常由 qemu-system-gui 提供。离线前通过受信软件源准备依赖，自检不安装软件。单独为来宾留出至少 1.5 GiB 内存，并预留解包、日志及每个持久会话 256 MiB 状态卷的空间。

On Windows, put the archive in Downloads. In PowerShell replace Ubuntu with your WSL2 distribution. Run the remaining commands **inside Linux**, on the Linux filesystem. WSLg is optional for headless checks. For a separate Windows operator console see [START](START.md).

Windows 用户把归档放入下载目录，在 PowerShell 将 Ubuntu 替换为实际 WSL2 发行版名。其余命令均在 Linux 内运行，解包到 Linux 文件系统。无图形自检无需 WSLg。另见 [Windows 操作台](START.md)。

~~~powershell
Set-Location "$HOME\Downloads"
wsl -d Ubuntu
~~~

## Verify and boot / 核验并启动

Start in the directory containing the archive. Replace the filename and paste the trusted archive SHA-256 from the coordinator through an independent channel. Stop on any error. A bundled manifest alone cannot establish publisher identity. Choose an unused short path for each test.

从归档所在目录开始。替换文件名，粘贴从独立可信渠道获得的整包 SHA-256。遇错即停。包内摘要不能认证发行者。每次测试选用新的短目录名。

~~~sh
set -eu
umask 077
archive="$PWD/PAOS-Full-DP1-450.tar.gz"
expected='REPLACE_WITH_VERIFIED_SHA256'
test "$(sha256sum < "$archive" | cut -d' ' -f1)" = "$expected"
work=$(mktemp -d "$HOME/paos.XXXXXXXX")
cd "$work"
tar -xzf "$archive" --no-same-owner
cd bundle
sha256sum --strict -c SHA256SUMS
python3 -IB sdk/doctor.py .
python3 -IB sdk/native_vm.py . "$work/ram" --check
python3 -IB sdk/native_vm.py . "$work/state" --persistent --check
~~~

Expect one RAM boot, then two persistent boots. Inspect each session's private logs and screenshots. The check drives the guest keyboard. Unapproved execution must fail, then a grant permits execution. The second persistent boot retains history but requires permission again. A preflight pass alone proves none of those outcomes.

先验证一次内存启动，再验证两次持久启动。查看会话目录中的私有日志与截图。自动检查通过来宾键盘验证未授权执行被拒、授权后执行成功，以及持久重启后保留历史但需重新授权。仅通过自检不能证明以上行为。

For interactive use with a graphical display, run the following in the bundle directory. Without a display, stay with the preceding headless checks. / 有图形显示服务时在包目录执行以下命令。无显示服务请使用上面的无图形检查。

~~~sh
python3 -IB sdk/doctor.py . --gui
python3 -IB sdk/native_vm.py . "$work/interactive"
~~~

## Build separately / 独立开发

For development, provide an installed rustc with the wasm32-unknown-unknown standard library and linker. With a previously configured rustup installation, provision the target using `rustup target add wasm32-unknown-unknown` before going offline. The checker compiles a temporary minimal module only with `--build`. For custom tools provide the same `--sysroot PATH --linker PATH` to the checker and SDK build. Use [START](START.md) for application installation in the developer console.

开发另需 rustc、wasm32-unknown-unknown 标准库与链接器。已配置 rustup 时可在离线前用上述 rustup 命令添加目标。自检仅在传入 `--build` 时编译临时最小模块。自备工具链时在自检和 SDK 构建中指定相同的 `--sysroot PATH --linker PATH`。应用安装使用 [开发者控制台](START.md)。

~~~sh
python3 -IB sdk/doctor.py . --build
python3 -IB sdk/paos.py new ../snapshot
python3 -IB sdk/paos.py build ../snapshot ../snapshot.paos
python3 -IB sdk/paos.py inspect ../snapshot.paos
~~~
