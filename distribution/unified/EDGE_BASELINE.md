# Edge image baseline / Edge 镜像基线

This host tool inspects the existing headless x86-64 UEFI Linux image offline. It adds no guest features. Use the [unified builder](BUILD.md) environment, including Linux, Python 3.11+ and mtools (`mcopy`). Work in the corresponding trusted checkout with a stable private bundle. Stop all writers first. Retain the manifest digest separately when building.

本工具离线核验已有的无屏 x86-64 UEFI Linux 镜像，不新增来宾功能。使用[统一构建](BUILD.md)环境，包含 Linux、Python 3.11+ 和 mtools 的 `mcopy`。在对应的可信源码目录中操作，使用私有构建目录，先停止所有写入。构建时另存清单摘要。

## Recheck / 复验

Set `bundle` to the absolute directory containing `manifest.json` and `pin` to its independently retained SHA-256. A digest of the image alone cannot verify the bundle. The default expects an Edge-only build. Add `--scope pc` for Full and Edge, or `--scope all` for Full, Edge and Micro. The verifier checks every selected profile, including source consistency. Save output outside the bundle.

将 `bundle` 设为包含 `manifest.json` 的绝对目录，将 `pin` 设为独立保存的清单 SHA-256。仅有镜像摘要不足以验证构建包。默认核验单独构建的 Edge，双 x86 规格包追加 `--scope pc`，三规格包追加 `--scope all`。核验覆盖所选包的全部规格及其源码一致性。请将输出保存在构建目录之外。

```sh
python3 -B -m distribution.unified.edge_baseline --out "$bundle" --verify "$pin"
python3 -B -W error -m unittest distribution.unified.test_edge_baseline distribution.unified.test_build
```

For a new offline Edge-only build, run these commands first with a trusted executable Rust CLI. / 新建离线 Edge 单规格构建时，请先用可信的 Rust 可执行文件运行以下命令。

```sh
set -eu
work=$(mktemp -d)
install -m 755 /inputs/paos "$work/paos"
bundle="$work/images"
pin=$(python3 -B -m distribution.unified.build --profile edge --target x86_64 --out "$bundle" --cli "$work/paos")
printf '%s\n' "$pin" > "$work/manifest.sha256"
```

## Reading the report / 解读报告

| Evidence / 证据 | Scope / 范围 |
| --- | --- |
| Image / 镜像 | Read back GPT, ESP and initramfs. Report image, kernel and compressed initramfs sizes in bytes with digests. The 192 MiB disk has fixed geometry, so compare payload sizes separately. / 回读 GPT、ESP 和初始内存文件系统，列出镜像、内核及压缩初始内存文件系统的字节数与摘要。磁盘固定为 192 MiB，比较裁剪效果时请单独看载荷大小。 |
| Components / 组件 | Linux, Core, persistence, pairing and services remain. Check the Edge role, empty console driver list and 19 PAOS module paths. No Full desktop, standalone entry or planner. Inference budget accounting remains. / 保留 Linux、核心、持久化、配对与服务。核对 Edge 角色、空控制台驱动列表与 19 个 PAOS 模块路径。排除 Full 桌面、独立桌面入口和规划器，保留推理预算核算。 |
| Simulation / 仿真 | The [q35 recipe](../fabric/run.py) uses 768 MiB RAM and the [unified runner](run.py) expects a separate 32 MiB state volume. These are configuration values. No VM starts, peak RAM is unknown and no minimum hardware is inferred. / q35 配置 768 MiB 内存，统一运行器要求独立的 32 MiB 状态盘。本工具不启动虚拟机，峰值内存未知，配置值不能推导最低硬件要求。 |
| Physical / 实机 | No device access or boot evidence. The legacy ARM64 recipe and physical boards require separate tests. / 不访问设备，无实机启动证据。旧版 ARM64 配方和实物板需另测。 |

Success prints one `paos.unified.edge_baseline.v1` JSON report. A mismatched pin, scope, source or payload fails without a report. The check establishes local consistency only. It cannot prove binary provenance, service availability, disconnected operation or recovery.

成功输出一份 `paos.unified.edge_baseline.v1` JSON 报告。摘要、规格范围、源码或载荷不匹配时失败且不输出报告。核验只证明本地一致性，二进制来源、服务可用性、断网自治与恢复需要独立证据。
