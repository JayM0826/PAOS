# 454 · First run from an archive / 归档首次运行

[#517](https://github.com/JayM0826/PAOS/issues/517) · [ADR-070](../spec/adr/ADR-070-full-preview.md) · Full · 657a9119b228f28daf4f920dc28c83868b163fee

## Repeat / 复验

On a prepared Debian 13 builder export a clean source tree at the above revision and run distribution/preview/build.sh with an unused absolute output path. Reuse the approved offline toolchain. From the output directory create the archive below. Use the 454 checker from a reviewed checkout and supply independently trusted archive and boot pins. It runs code from the bundle. Only use trusted inputs in a private directory.

在已配置的 Debian 13 构建机导出上述提交的干净源码，使用已备离线工具链，以未使用的绝对输出路径运行 distribution/preview/build.sh。在输出目录组包。使用已审核的 454 源码检验，提供独立可信的归档和镜像摘要。检查会执行包内代码，仅在私有目录使用可信输入。

~~~sh
tar --sort=name --owner=0 --group=0 --mtime=@0 -czf full.tar.gz bundle
python3 -IB "$CHECKOUT/distribution/preview/first_run.py" full.tar.gz --sha256 "$ARCHIVE_PIN" --boot-sha256 "$BOOT_PIN"
~~~

| Artifact / 制品 | Local SHA-256 / 本地摘要 |
| --- | --- |
| Archive / 归档 | 86342708c0d3eafa206734790f1f49ae93ab190d3deb4be00e36ee9ac650a52e |
| Boot / 镜像 | d592b2f7e7787b0bc50291386b4586e4d92d12be7efd966d4a7500f9cb955260 |

## Scope / 范围

Fresh HOME and minimal PATH on existing Linux. Verify exact current inventory, boot headlessly, install SDK into a path with spaces, move the bundle away, inspect the example and scaffold a project. Windows Start.cmd --check separately exercised 42 frames. Existing system dependencies and compiler caches remain. No clean OS installation, physical PC, general GUI, signing or public approval inferred.
在已有 Linux 上使用空 HOME 和最小 PATH。核对完整清单、无显示启动、含空格路径安装 SDK、移开原包、检查示例并创建项目。Windows 启动检查另验 42 帧。沿用系统依赖和编译缓存，未验全新系统、实机或完整图形环境，未签名或公开发行。

Local evidence includes component hashes, build inputs and six package notices including OVMF and WQY. Review exact corresponding sources and redistribution obligations before [public delivery](../distribution/preview/RELEASE.md).
本地保留组件摘要、构建输入和含固件、字体在内的六份软件包声明。[公开交付](../distribution/preview/RELEASE.md)前仍需逐项核对对应源码和再分发条件。
