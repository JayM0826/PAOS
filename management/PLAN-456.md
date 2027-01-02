# 456 · DP1 release review / DP1 发行评审

[#521](https://github.com/JayM0826/PAOS/issues/521) · [ADR-070](../spec/adr/ADR-070-full-preview.md) · Full only · 92b6d6b03fa8bdf18ad0b15e73883b70aec17e16

[Draft and first project / 草稿及首个项目](DP1-DRAFT.md) · [Candidate / 候选记录](candidate456.json) · [Debian](sources455.tsv) · [Rust](crates456.tsv)

The private dp1-rc.1 archive is byte-identical to [454](PLAN-454.md) tested in [455](PLAN-455.md). Its source is 657a9119b228f28daf4f920dc28c83868b163fee, distinct from the later verification tooling. Keep this filename and digest immutable. Assign a new candidate number to any changed archive and repeat acceptance. GitHub draft 507869255 points at the original source. No binary upload, public tag or signature.
私有候选与 454 原包逐字节相同，沿用 455 隔离验收。草稿指向实际构建源码，后续验证工具另行提交。禁止同版本替换归档，内容变化须换候选编号并重验。未上传二进制、公开打标或签名。

## Recheck / 复验

Run on the original trusted Linux builder with mtools, e2fsprogs, Pillow, GRUB and prepared Cargo caches. FULL points to the 454 full output. KERNEL points to the extracted 6.12.122+deb13-amd64 kernel module tree ending in /kernel. Keep the archive and evidence outside the repository.
在原可信 Linux 构建机准备上述依赖及 CARGO_HOME、PAOS_RUNNER_CARGO_HOME。FULL 指向 454 的 full 目录，KERNEL 指向对应解包模块树的 kernel 目录。归档和验收输出均放在仓库外。

~~~bash
set -eo pipefail
python3 -IB distribution/preview/candidate456.py "$ARCHIVE" | cmp - management/candidate456.json
python3 -IB distribution/preview/provenance456.py "$FULL" "$KERNEL" | cmp - management/crates456.tsv
~~~

The verifier checks the exact archive and boot pins, 46 entries, GPT, ESP and detached blank volume. The builder check pins the image manifest and both Cargo locks, checks 19 decompressed kernel modules and reproduces the GRUB EFI binary and Chinese glyph data. The Rust table records 76 distinct cached archives from the two locks, verified against their checksums and declared metadata. It includes potential build and target-specific dependencies. Local review copies are separate from the candidate.
校验归档和镜像摘要、46 个文件、GPT、ESP 及离线初始卷。锁定构建清单和两份 Cargo 锁文件，核对 19 个解压内核模块，复现 GRUB 引导程序和中文字形。Rust 表包含 76 份去重缓存源码包及其声明信息，含可能的构建和平台专用依赖。本机审核副本与候选包分离。

## Open gates / 待核验

Reconcile the actual linked set with notices, collect corresponding Debian sources and build materials, review generated font and boot assets, and obtain owner approval for license, brand, signing and publication under [release rules](../distribution/preview/RELEASE.md). The inventories alone do not certify distribution rights. Physical USB remains separate.
按发行规则核对实际链接依赖与声明，补齐 Debian 对应源码和构建材料，复核字体及引导生成物，取得负责人对许可、品牌、签名和公开发行的批准。清单本身不能证明分发权利。实体 U 盘另验。
