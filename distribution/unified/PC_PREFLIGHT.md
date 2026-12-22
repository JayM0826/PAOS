# PC candidate preflight / PC 候选启动介质预检

[Checker / 检查器](pc_preflight.py) · [Tests / 测试](test_pc_preflight.py) · [Bundle format / 制品格式](BUILD.md) · [Boot modes / 引导模式](IMAGE.md)

Use this check before scheduling a separate boot trial. It reads the ordinary Full and Edge image files in a previously built Unified bundle. It never mounts media, writes an image, starts a VM, accesses a physical drive or changes firmware settings. A successful check leaves hardware approval unchanged.

安排独立启动试验前，可使用此工具只读检查已构建的统一制品中的 Full 与 Edge 普通镜像文件。它不挂载介质、不写入镜像、不启动虚拟机、不访问物理磁盘，也不修改固件设置。检查通过不改变硬件操作的授权状态。

## Inputs and invocation / 输入与调用

Use a non-root account on a trusted Linux builder with Python, Pillow and mtools. Use the exact source tree recorded at build time. Set `bundle` to an absolute local directory and `pin` to the SHA-256 of `manifest.json` retained independently at build time. Stop all writers first. The checkout, tools and filesystem must be trusted and local. Do not pass device names, mounted media, mounted network shares, state volumes, a standalone image path or a digest recomputed from an untrusted delivery.

在可信 Linux 构建环境中使用普通账号，准备 Python、Pillow 和 mtools，使用构建时的同版源码。将 `bundle` 设为本机制品目录的绝对路径，将 `pin` 设为构建时独立保存的 `manifest.json` 的 SHA-256 摘要。先停止所有写入。源码、工具及文件系统须可信且在本机。不得传入设备名、挂载介质、网络共享目录、状态卷、单独的镜像文件路径，或从待验的不可信交付件重新计算的摘要。

~~~bash
python3 -B -m distribution.unified.pc_preflight "$bundle" "$pin"
python3 -B -m distribution.unified.pc_preflight "$bundle" "$pin" --profile full
python3 -B -m distribution.unified.pc_preflight "$bundle" "$pin" --profile edge
python3 -B -W error -m unittest distribution.unified.test_pc_preflight
~~~

The default `--profile all` requires both PC profiles. Select `full` or `edge` to report one profile. Repeating the option is an error. The checker verifies the entire pinned bundle even when only one report is requested. It accepts a complete bundle, a PC pair or a single PC profile when explicitly selected. A Micro-only bundle cannot provide PC evidence.

默认的 `--profile all` 要求同时包含两种 PC 规格。可指定 `full` 或 `edge` 仅输出对应证据，重复指定会被拒绝。无论输出哪种规格，都会复验整个制品。支持完整组合、PC 双规格组合，或显式指定的单一 PC 规格。仅包含 Micro 的制品无法生成 PC 证据。

## Verification and limits / 验证与边界

1. Reject ambiguous paths, device namespaces, links, unexpected file types and paths writable by other accounts. Check the separately held manifest digest before trusting profile selection. / 拒绝歧义路径、设备命名空间、链接、异常文件类型和其他账号可写的制品路径。先核对独立保存的清单摘要，再确定规格。
2. Check each 192 MiB image against the protective MBR and both GPT copies. Check the removable `EFI/BOOT/BOOTX64.EFI` header, the AMD64 EFI application type, the exact GRUB commands and the two matching role markers. / 对每份 192 MiB 镜像核对保护性 MBR 及主备 GPT。检查可移动引导文件头、AMD64 EFI 应用类型、完整 GRUB 指令及两处一致的角色标记。
3. Run the existing [bundle verifier](build.py) in a child process using only `--verify`. It reads back the ESP, checks image and component hashes, and validates the initramfs role, modules, driver plan and source correspondence. / 子进程仅调用现有[制品校验器](build.py)的 `--verify` 路径，回读 EFI 系统分区，核对镜像与组件摘要，并验证初始内存文件系统中的角色、模块、驱动计划及源码一致性。
4. Compare the directory listings and file metadata before and after verification, including Micro when present. Reject observed changes of identity, permissions, ownership, link count, size, modification time or status change time. This detects accidental changes without another image hash pass. / 在复验前后比对目录清单和文件元数据，有 Micro 时一并核对。发现对象身份、权限、属主、链接数、大小、修改时间或状态变更时间有差异即拒绝。这样可检测意外并发改动，无需再次计算大镜像摘要。

Exit 0 emits one JSON record with schema `paos.unified.pc_preflight.v1`, the manifest and image digests, byte counts, GPT check, EFI architecture and role. Exit 1 emits a fixed denial without paths, file contents or exception text. Both retain `physical_evidence="not_run"`, `boot_test="not_run"` and `activation_allowed=false`. Do not treat either result as signature verification, Secure Boot compatibility, an operating-system boot, physical qualification or permission to write a drive. The checker assumes exclusive control of the bundle throughout verification. It does not protect against a malicious concurrent writer or establish the origin of a supplied pin.

退出码 0 输出一条 JSON 记录，包含格式标识、清单及镜像摘要、字节数、GPT 检查、EFI 架构及角色。退出码 1 输出固定拒绝记录，省略路径、文件内容和异常文本。两种结果均保留实机未验、启动未测、不可激活三个字段。结果不证明签名、安全启动兼容性、系统已启动或实机合格，也不授予写盘权限。验证期间须独占制品目录。检查器无法抵御恶意并发写入，也无法自行证明输入摘要的来源。

## Integration / 集成

The [launcher](run.py) calls `verify_complete(bundle, pin)` before provisioning or opening the state volumes. The [offline joint check](AGREEMENT.md) uses the same function. It runs a fresh preflight and returns the supplied digest only for a verified Full, Edge and Micro bundle. The sorted `profiles` list must include all three. Each PC must have one image with the expected role, size, GPT and EFI checks. The two image digests must differ. An incomplete report, unexpected fields or a claim of boot success, physical qualification or activation stops the caller. The launcher still requires explicit consent.

[启动器](run.py)在配发或打开状态卷前调用 `verify_complete(bundle, pin)`，[离线联合检查](AGREEMENT.md)也使用同一入口。它重新执行预检，只有通过核验的 Full、Edge、Micro 完整组合才返回输入摘要。排序后的 `profiles` 列表须包含全部三种规格。两种 PC 各须有一份镜像，角色、大小、GPT 和 EFI 检查须符合要求，两份摘要须不同。报告缺项、出现额外字段、声称已启动、实机合格或允许激活时，调用方均停止。启动仍须明确授权。

The lightweight suite uses 64 KiB synthetic images. The three-profile fixture runs the builder's manifest and hash verification in-process with substitutes for ESP readback and firmware inspection. On Linux it exercises real directory checks as a non-root user. Separate tests isolate path admission and verifier invocation. Real bundle readback and boot acceptance require separate trials.

轻量测试使用 64 KiB 合成镜像。三规格测试在同一进程中执行构建器的清单与摘要核验，替代 ESP 回读和固件解析。在 Linux 上使用非 root 账号执行真实目录检查。路径准入和校验器调用另有隔离测试。真实制品回读与启动验收需单独执行。
