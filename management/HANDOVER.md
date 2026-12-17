# Integration handover / 集成交接

Date / 日期 · 2026-12-18
Branch / 分支 · `codex/batch4-g1-readiness`
Baseline / 基线 · `60f0eff756d69345a9795f357262f0120f30c85a`

## Scope / 范围

Integration lead · [#140](https://github.com/JayM0826/PAOS/issues/140) on [#139](https://github.com/JayM0826/PAOS/pull/139) at `5fa4120`. Baseline includes implementation, tests, bilingual guides and the [review map](INTEGRATION-REVIEW.md). The checkpoint adds only CURRENT, HANDOVER and PROGRESS. See [REQ, CTS and ADR links](../docs/TRACEABILITY.md). / 集成人以第三批评审分支为起点。基线包含实现、测试、双语指南与评审关系，随后仅提交当前状态、交接及进度记录。需求、验收与决策见映射表。

| Work / 工作 | Commits and reproduction / 提交与复现 |
|---|---|
| WP-002/011 | `f672a89` · [ADR-030](../spec/adr/ADR-030-application-identity.md) and [offline model](../tools/app_identity/). A different sender cannot reuse the fictional admission. Linux still identifies the account. / 离线模型拒绝新发送进程沿用原准入，Linux 后台仍只识别账户。 |
| WP-012/042, WP-030 | `ec9b861`, `30237be` · [Core](../crates/paos-core/). Regress receipt isolation, corrupt stream writes, skipped inserts and migration rollback. / 回归回执隔离、异常日志写入、插入零行与迁移回滚。 |
| WP-033A/B, WP-053A | `92f930a`, `7590514` · [Planner](../tools/placement/README.md), [directory](../tools/service_directory/README.md). All inputs simulated. The directory clock yields `NO_MATCH`. / 调度与目录使用模拟数据，按目录时钟匹配失败。 |
| WP-060/062 | `48b0987`, `ae232cf`, `d4e0923` · [QEMU build](../distribution/README.md) and [board review](../hardware/ports/WP-062-first-board-review.md). A build alone records no guest result. / 独立构建、板卡评审，单独构建不会生成启动通过结论。 |
| QA | `d18c168` · [Partial checks](../cts/README.md) require clean CI sources and recheck the live EFI region. / CI 强制干净检出，重新核验镜像中的 EFI 区域。 |

## Evidence / 证据

[Progress / 进度](../PROGRESS.md) records the first eight CI jobs and local results. Use #140 for final push and PR workflow IDs. Check out each recorded revision separately when reproducing. Windows GNU Rust and Cargo 1.100.1, Python 3.11.7 with [spec dependencies](../spec/requirements.txt). Append `.exe` to the CLI on Windows. See [workflows](../.github/workflows/) for the Linux, ext4 and QEMU environments. / 首轮 8 个作业和本地结果见进度，最终推送与 PR 工作流见 #140。按受测提交分别复现。Windows 可执行文件加扩展名，双架构环境见工作流。

```sh
python -B tools/verify_handover.py
python -B spec/validate.py
python -B tools/verify_bilingual.py
python -B tools/verify_layout.py
python -B tools/verify_pilot.py
python -B tools/verify_wp002_proposal.py
python -B tools/verify_wp002_envelopes.py
python -B tools/verify_wp053_proposal.py
python -B tools/verify_wp033_proposal.py
python -B tools/verify_wp033_directory.py
python -B hardware/paos-one/check_design.py
python -B -m unittest discover -s hardware/paos-one
python -B -m unittest discover -s hardware/ports
python -B -m unittest discover -s distribution/qemu
python -B -m unittest discover -s tools/app_identity
python -B -m tools.app_identity
python -B -m unittest discover -s tools/placement
python -B -m tools.placement --all
python -B -m unittest discover -s tools/service_directory
python -B -m unittest discover -s cts
python -B cts/run.py --require-clean intelligence
cargo fmt --all -- --check
cargo test --workspace --locked -j 2
cargo build --workspace --locked -j 2
cargo clippy --workspace --all-targets --locked -j 2 -- -D warnings
python -B tools/verify_readme_audit_pagination.py target/debug/paos
```

## Pending and blockers / 遗留与阻塞

Review [priorities](CURRENT.md). No dependency or database schema changes. For regression comparisons, use `5fa4120` with separate disposable data. Keep old writers stopped through pilot-3 migration. No restoring a snapshot as current authorization. No external dispatch, live ratings, approved board, release or system CTS verdict. / 优先级见当前状态。本批未变更依赖或数据库结构。基线比较使用独立临时数据，pilot-3 迁移期间旧写入者须全程停写。旧快照不能充当当前授权。未接入外部执行或真实评级，未批准板卡、发布或系统验收。

## Resume / 恢复

Follow the [resume protocol](README.md). Run `git diff --stat 60f0eff..HEAD` and expect three management records at handover. Then inspect `git diff 5fa4120..HEAD -- crates cts distribution tools hardware spec/adr`. Recheck remote heads, workflow revisions and owner decisions. Preserve unrelated worktrees. / 按恢复流程核对交接后的差异，初始应仅有三份管理记录。再比较完整第四批改动，复核远端提交、工作流受测版本及负责人决定，保留其他工作树的独立变更。
