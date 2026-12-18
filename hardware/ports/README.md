# WP-062 offline port preparation / 实机移植离线准备

[First x86_64 and ARM64 candidate review / 首轮 x86_64 与 ARM64 候选评审](WP-062-first-board-review.md)

[Hardware plan / 硬件计划](../README.md) · [ADR-028](../../spec/adr/ADR-028-open-hardware.md) · G6 · REQ-089/090 · CTS-100/101

## First x86_64 UEFI PC / 首台 x86_64 UEFI 电脑

Run these from the repository root with Python 3.11+. The [NUC worksheet](nuc11-review.json) records only the kit and board identifiers from the [candidate review](WP-062-first-board-review.md). Unknowns remain null. No device has been selected. / 在仓库根目录使用 Python 3.11 或更新版本。[NUC 样表](nuc11-review.json)仅列出[候选评审](WP-062-first-board-review.md)中有资料依据的套件和主板标识，未知项保留 null。尚未选定设备。

~~~sh
python -B hardware/ports/review_pc.py hardware/ports/nuc11-review.json
python -B -m unittest discover -s hardware/ports -v
~~~

The first command intentionally exits 1 with `packet=incomplete`. Read `gaps` for missing fields, independent expectations and media copies. The tests create [synthetic records and bytes](test_review_pc.py) in temporary folders. They exercise a matching packet and negative cases including changed controller evidence, shared recovery dependencies and renamed lab images. / 第一条命令预期退出 1，返回 `packet=incomplete`，在 `gaps` 中列出待补字段、独立核对值和介质副本。测试只在临时目录创建[合成记录和字节](test_review_pc.py)，覆盖匹配样例、控制器证据错位、恢复依赖重叠和改名实验镜像等情况。

For a separate review, fill in a private copy of the worksheet outside the repository. Supply independently checked model, board and revision, and the SHA-256 of the exact reviewed UTF-8 file including line endings. This binds the two role-specific digests and all evidence references together. Obtain the expected digest through an independent review. Computing it from an unreviewed packet supplies no provenance. / 另行评审时在仓库外填写私有副本，独立核对机型、主板标识与实物修订号。提供经独立评审的 UTF-8 记录原始字节摘要，含换行符，从而同时约束两份镜像摘要和证据引用。对未经评审的文件自行计算摘要不能证明其来源。

~~~sh
python -B hardware/ports/review_pc.py /local/review.json --model MODEL --board BOARD --revision REVISION --record-sha256 REVIEWED_SHA256 --image /local/main.bin --recovery /local/rescue.bin
~~~

| Worksheet / 样表 | Review requirements / 评审要求 |
| --- | --- |
| `source`, `firmware`, `kernel` | Cite the exact product manual, installed UEFI version and policy review, and PC kernel build. Keep `firmware.policy=preserve-existing`. / 引用确切型号手册、现有 UEFI 版本及策略评审和 PC 内核构建记录，要求保留既有策略。 |
| `storage`, `recovery_storage`, `input`, `display` | Name each device, versioned driver and evidence reference. Storage device IDs must match their respective controllers. / 分别记录设备、带版本的驱动和证据出处。两项存储设备标识须各自对应控制器。 |
| `image`, `recovery` | Specify `pc-uefi` and `standalone-os` roles, separate procedures and distinct lowercase SHA-256 digests. Firmware capsule recovery cannot restore the OS. / 分别指定 PC 启动与独立系统恢复角色、不同操作流程和不同的小写 SHA-256 摘要。固件胶囊恢复不能替代系统恢复。 |
| `medium`, `controller`, `loader`, `state` | Use stable non-secret component IDs of 1–64 lowercase ASCII letters, digits or hyphens, starting with a letter or digit. Reuse the same ID for the same dependency. The two sets must be disjoint. / 以小写英文字母或数字开头，可含短横线，共 1–64 字符。全表为同一依赖使用同一公开代号。两条路径的介质、控制器、加载程序与状态依赖不得重叠。 |

The same local file limits as below apply. No reference is opened. The review rejects known lab names, virtual target declarations and the current QEMU `PAOS_LAB` marker anywhere in either byte stream. It cannot detect arbitrary relabeling, authenticate sources or verify actual hardware separation. Check shared firmware, power and recovery dependencies independently. / 适用下方相同的本地文件限制，不访问任何证据引用。检查拒绝已知实验镜像名、虚拟目标声明以及两份介质任意位置的当前 QEMU 标记 `PAOS_LAB`。工具无法识别任意伪装、认证来源或证明实物路径隔离。仍需另行核实共用固件、电源和恢复依赖。

Invalid packets exit 2. Even `packet=matched` exits 1 and only records consistency. All review results remain `status=blocked`, `physical_evidence=not_run`, `activation_allowed=false`. The tool never probes a machine, installs anything, writes media or authorizes a test. / 不合规记录退出 2。即使 `packet=matched` 也只代表材料一致，仍退出 1。所有结果均为阻塞、实机未测、禁止激活。工具不探测机器、不安装、不写介质，也不授权测试。

## Original single-image check / 原有单镜像检查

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
