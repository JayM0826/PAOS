# Checking one build / 核对单次构建

[REQ-091–093](../../spec/en/PAOS-Architecture-v0.5-en.md#s40) · [中文规范](../../spec/zh/PAOS-Architecture-v0.5-zh.md#s40) · [ADR-032](../../spec/adr/ADR-032-ui-independence.md) · [Issue 214 / 任务](https://github.com/JayM0826/PAOS/issues/214)

Run from a trusted checkout matching the build recipe. Supply the expected source commit and selection independently. For example, check an Edge collector copied from the builder with its original `build.json` by calling this function with an absolute local directory and the reviewed commit.

在与构建配方对应的可信检出目录中运行。独立给出预期的源码提交和构建选项。例如，复制 Edge 采集节点的产物及原始 `build.json` 后，将本地绝对目录和已核对的提交号传给下列函数。

```python
from pathlib import Path
from distribution.forge import catalog, record


def check_collector(directory, expected_commit):
    plan = catalog.resolve("edge", "qemu-x86_64", "collector", "none")
    return record.verify(Path(directory), expected_commit, plan)
```

The dispatcher first calls `record.write(root, revision, plan)` on a private directory containing exactly one row of outputs below. It checks the files before creating `build.json` exclusively. Keep writers stopped during both operations. Use a fresh directory after an interrupted build. A missing or partial record fails verification. Reject links, extra entries, subdirectories, special files and paths containing `..`. Validation raises `ValueError`. I/O failures may raise `OSError`.

调度入口先调用 `record.write(root, revision, plan)`。独占目录中只放下表一行所列的产物，检查通过后才新建 `build.json`，不覆盖已有文件。写入和核验时均需停止其他写入者。构建中断后请改用新目录，清单缺失或不完整均无法通过。拒绝链接、多余条目、子目录、特殊文件及带 `..` 的路径。校验失败抛出 `ValueError`，读写失败可能抛出 `OSError`。

| Target / 目标 | Role / 分工 | Outputs / 产物 |
| --- | --- | --- |
| qemu-x86_64 | collector | `vmlinuz`, `edge.gz` |
| qemu-x86_64 | server | `vmlinuz`, `server.gz` |
| qemu-x86_64 | desktop | `vmlinuz`, `desktop.gz` |
| mps2-an385 | indicator | `indicator.elf` |
| x86_64-pc | desktop | `paos-live-x86_64.img` |

## What verification covers / 核验范围

Both calls return the same record on success. Its fields are `schema` (`paos.forge.build.v1`), `revision` (40 lowercase hexadecimal digits), `plan` (the complete result of `catalog.resolve`, preserving list order) and `files` (each fixed name maps to byte count `size` and lowercase hexadecimal `sha256`). Recompute the record from these independent inputs and compare every byte. The format uses sorted JSON keys, ASCII escapes, no spaces between tokens and one final LF. The maximum is 64 KiB. Duplicate keys, trailing data and changes in type all fail. No filename or option comes from parsing the saved record.

两个调用成功时返回相同的记录。字段为 `schema`（`paos.forge.build.v1`）、`revision`（40 位小写十六进制）、`plan`（`catalog.resolve` 的完整结果，保留列表顺序）和 `files`（固定文件名对应字节数 `size` 及小写十六进制摘要 `sha256`）。核验时从独立输入重新计算记录，逐字节比对。JSON 键排序，非 ASCII 字符转义，标记间无空格，末尾只有一个 LF，上限 64 KiB。重复键、尾随数据和类型变化均会失败。不从已存清单提取文件名或构建选项。

- **QEMU** checks the x86-64 kernel header and the [role inventory](../constellation/inventory.py), including the init script and GUI restrictions. Individual input files and the decompressed archive each have a 128 MiB limit.
- **QEMU** 检查 x86-64 内核头及[角色清单](../constellation/inventory.py)，包括初始化脚本和图形界面裁剪约束。每个输入文件与解压后的归档各限 128 MiB。
- **Micro** checks an ARM ELF32 up to 1 MiB, the MPS2 vector table size, initial stack pointer, Thumb entry and read-only load segments. The version response marker must agree with the presence of `diagnostics`. Use `omit=["diagnostics"]` in the expected plan for the trimmed build.
- **Micro** 检查不超过 1 MiB 的 ARM ELF32、MPS2 向量表空间、初始栈指针、Thumb 入口和只读加载段。版本回复标记须与 `diagnostics` 的保留状态一致。核验裁剪版时，解析预期计划须传入 `omit=["diagnostics"]`。
- **PC** checks the 192 MiB size, the protective MBR, both GPT copies, FAT32 geometry, mirrored allocation tables and the EFI and boot directory entries before hashing the whole image. It does not inspect each file inside the partition.
- **PC** 核对 192 MiB 大小、保护 MBR、两份 GPT、FAT32 布局、两份分配表及 EFI 和 boot 目录项，再计算整个镜像的摘要。未逐一检查分区内的文件。

Run `python -B -m unittest distribution.forge.test_record` from the repository root. These tests use synthetic data. If someone replaces both a valid-looking artifact and its local hash, the pair can still match. Check independent evidence for origin and reproducibility. This format provides no signature, proof of boot, safety verdict or Profile certification. Conformance stays `unverified`.

在仓库根目录运行 `python -B -m unittest distribution.forge.test_record`。专项测试采用合成数据。若同时替换结构合规的产物及其本地摘要，两者仍可能匹配。来源和可复现性须另行核验独立证据。本格式不提供签名、启动证明、安全结论或运行规格认证。合规状态保持 `unverified`。
