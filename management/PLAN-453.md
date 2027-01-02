# 453 · First run / 首次体验

[#515](https://github.com/JayM0826/PAOS/issues/515) · [ADR-070](../spec/adr/ADR-070-full-preview.md) · Full · f4e378ef21f2d82e3a2168d4203ea2e223fbe347

## Scope / 范围

[Start and reproduce](../distribution/preview/START.md). Use a verified private archive. Launch in RAM, navigate with the Windows toolbar, confirm separately and install the SDK in a new directory. A failed action followed by Esc must leave navigation available across refreshes.
[启动及复验](../distribution/preview/START.md)。核验私有归档，启动内存桌面，使用 Windows 工具栏，单独按键授权，在新目录安装 SDK。操作失败后按 Esc 返回，反复刷新仍需可导航。

## Evidence / 证据

Repacked unchanged 452 guest, packages and probes via bundle.sh. Boot pin 9cd28e8686f0f32769c1e8c50fe1e9d583096f89a6031c66f1c9565e6ae98494. Verified 46 files. Start.cmd --check passed 42 frames with WSL. Linux launch453.py --check passed. Independent review found a stale mode on refresh. Fixed and reviewed again. External project created on both platforms, built and inspected on Linux with the prepared Wasm sysroot and linker.
复用 452 未变的来宾、应用和探针重新组包，核验 46 个文件。Windows 启动检查通过 42 帧，Linux 无显示启动通过。独立审核发现刷新后状态错误，已修复复审。两平台均在仓库外创建项目，Linux 用已备工具链构建并检查。

[Release limits](../distribution/preview/RELEASE.md) remain. No fresh OS, Linux graphical interaction, physical PC, production signing or public binary verification. The toolbar belongs to the viewer. No new guest mouse driver.
[发行限制](../distribution/preview/RELEASE.md) 不变。未验净机、Linux 图形交互、实机、正式签名或公开二进制。工具栏属于查看器，未增加来宾鼠标驱动。
