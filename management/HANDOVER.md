# Integration handover / 集成交接

Date / 日期 · 2026-12-17
Branch / 分支 · `codex/batch3-g1-conformance`
Baseline / 基线 · `31d23e2d8d0529b338de9f522b9b061c741855de`

## Scope / 范围

Integration lead · [#138](https://github.com/JayM0826/PAOS/issues/138) on [#137](https://github.com/JayM0826/PAOS/pull/137) at `3c294a3`. The baseline includes code and both language guides, immediately before the management checkpoint. [REQ, CTS and ADR links / 需求、验收及决策映射](../docs/TRACEABILITY.md). / 集成人从第二批草稿开始，基线含代码与双语指南，位于管理记录提交之前。

- WP-011 · `28cfaf8` validates split-account options and tests inherited descriptors. / 校验分账户参数并测试连接继承。
- WP-012/042 · `c74a95a` validates journal origins and integer sequences during reads and snapshot checks. / 检查日志起点、整数序号与快照一致性。
- WP-062 · `abc6037`, `31d23e2` check the boot catalog, EFI region and migration payloads against the independent rebuild. / 核对启动目录、EFI 区域、迁移文件及独立重构建。
- WP-033 · `c6c75ee` compares offline selection with 25 fixtures. / 离线调度与 25 个样例逐项对照。
- QA · `ebee424`, `cbd0ca3` link partial Linux and QEMU reports to reviewed case definitions. / 局部报告关联已复核的用例定义。

## Evidence / 证据

See [progress / 进度](../PROGRESS.md) and #138 for commit-specific CI. Windows GNU Rust 1.100.1 and Python 3.11.7 with [spec dependencies / 规范依赖](../spec/requirements.txt). Use the executable with `.exe` on Windows. For Linux and QEMU, follow the [partial evidence instructions / 局部证据说明](../cts/README.md) and [workflows / 工作流](../.github/workflows/). / 按受测提交核对 CI。Windows 可执行文件加扩展名，双架构复现见工作流。

```sh
python tools/verify_handover.py
python spec/validate.py
python tools/verify_bilingual.py
python tools/verify_layout.py
python tools/verify_pilot.py
python tools/verify_wp033_proposal.py
python tools/verify_wp033_directory.py
python -B -m unittest discover -s tools/placement
python -B -m tools.placement --all
python -B -m unittest discover -s hardware/ports
python -B -m unittest discover -s distribution/qemu
python -B -m unittest discover -s cts
cargo fmt --all -- --check
cargo test --workspace --locked -j 2
cargo build --workspace --locked -j 2
cargo clippy --workspace --all-targets --locked -j 2 -- -D warnings
python tools/verify_readme_audit_pagination.py target/debug/paos
```

## Pending and blockers / 遗留与阻塞

Review [priorities / 优先级](CURRENT.md). Same-account clients share identity. Two ratings rely on fictional bounds. No external effects, physical device or system CTS qualification. This batch adds no new dependencies or schema migration. To compare behavior, run `3c294a3` with separate disposable data. Keep old writers stopped through pilot-3 migration. Never restore old snapshots as current authority. / 同账户共享身份，两份评级沿用虚构下界。未接入真实外部操作、实机或正式验收。本批未新增依赖或库迁移。回退比较使用独立临时数据，旧写入者须在 pilot-3 迁移全程停写。旧快照不能充当当前授权。

## Resume / 恢复

Follow the [resume protocol / 恢复流程](README.md). Compare `git diff --stat 31d23e2..HEAD`, then `git diff 3c294a3..HEAD -- crates cts distribution/qemu tools/placement`. Check [#139](https://github.com/JayM0826/PAOS/pull/139) and #138 for the actual head and run IDs. The first diff should initially contain management records only. Preserve unrelated older worktrees. / 先核对交接后的差异，初始仅应包含管理记录，再复核与第二批的代码差异及当前提交对应的远端证据。保留其他工作树的独立改动。
