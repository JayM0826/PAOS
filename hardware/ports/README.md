# WP-062 offline port preparation / 实机移植离线准备

[First x86_64 and ARM64 candidate review / 首轮 x86_64 与 ARM64 候选评审](WP-062-first-board-review.md)

[Hardware plan / 硬件计划](../README.md) · [ADR-028](../../spec/adr/ADR-028-open-hardware.md) · G6 · REQ-089/090 · CTS-100/101

Use Python 3.11+ from the repository root. Keep the description and image outside the repository. Obtain the expected model and revision independently from the device or board documentation. Replace the paths and arguments below.

在仓库根目录使用 Python 3.11 或更高版本。描述文件和镜像放在仓库外。另从设备或板卡资料核对机型和修订版。请替换下列路径和参数。

~~~sh
python hardware/ports/check_port.py /local/candidate.json /local/image.bin --arch x86_64 --model "MODEL" --revision "REVISION"
python -m unittest discover -s hardware/ports
~~~

Supply one UTF-8 JSON object up to 16 KiB. Use exactly these keys with nonempty single-line string values up to 512 characters each. Omit serial numbers, credentials and personal data. Documentation references are never opened.

输入为一个不超过 16 KiB 的 UTF-8 JSON 对象。仅使用下表字段，每项为 1 至 512 个字符的单行文本。请勿包含序列号、凭据或个人信息。工具不访问资料链接。

| Field / 字段 | Content / 内容 |
| --- | --- |
| `kind` | `physical-candidate-1` |
| `arch` | `x86_64` for a PC or `aarch64` for an ARM64 board / 电脑或 ARM64 板卡 |
| `model`, `revision` | Exact product and hardware revision / 确切型号与硬件修订版 |
| `source` | Document title, version and page or public reference covering boot and recovery / 启动与恢复资料的标题、版本和页码或公开出处 |
| `firmware`, `boot_path` | Firmware version and documented independent boot procedure / 固件版本和有资料可查的独立启动方式 |
| `recovery_path` | Separate recovery media and procedure if the candidate fails / 候选镜像失败时可独立使用的恢复介质和方法 |
| `image_sha256` | SHA-256 from a separately reviewed build record, 64 lowercase hex digits / 从独立复核的构建记录取得的 64 位小写十六进制摘要 |
| `bsp`, `device_tree` | ARM64 only, both required. Record BSP revision and DTB identity or documented firmware alternative / 仅 ARM64 必填，记录板级支持包版本、设备树标识或有文档依据的固件替代方案 |

Use stable regular files on trusted local storage. Avoid links, device paths, network mounts and concurrent writers. Exit 0 means the description and supplied digest matched. Exit 2 rejects invalid inputs. The report always states `offline-preparation-only`, `physical_evidence=not_run` and `activation_allowed=false`. Tests use synthetic bytes in temporary directories.

The lab exclusion checks only declared fields and the known QEMU filenames `paos-x86_64.iso` and `paos-aarch64.iso`. The tool cannot identify renamed images, authenticate provenance, detect mapped network drives or prevent races in attacker-controlled directories. Check bootability and recovery independence separately. No installation, disk writing, CTS run or hardware qualification occurs. Keep QEMU records and PAOS ONE design reviews separate.

使用可信本地存储上的稳定普通文件，避开链接、设备路径、网络挂载和并发写入。退出码 0 只表示描述和所给摘要核对一致。输入不合规时退出码为 2。报告固定标明仅限离线准备、实机未测、禁止启用。测试在临时目录使用合成数据。

排除实验目标时仅核对声明字段和已知 QEMU 文件名 `paos-x86_64.iso`、`paos-aarch64.iso`。工具不能识别改名镜像、验证真实来源、识别映射网络盘，也无法在攻击者可修改的目录中防止竞态。启动能力和恢复路径的独立性须另行核实。工具不会安装、写盘、执行 CTS 或验收实机。QEMU 记录和 PAOS ONE 设计评审须单独保存。
