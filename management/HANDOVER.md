# Integration handover / 集成交接

Date / 日期 · 2026-12-18
Branch / 分支 · `codex/batch5-g1-integration`
Baseline / 基线 · `586c7a86cca200f9d9ba9c9988e6ce4984049dd5`

## Scope / 范围

[PR #143](https://github.com/JayM0826/PAOS/pull/143) includes five batches, the [specialist review](INTEGRATION-REVIEW.md), [requirements](../docs/TRACEABILITY.md) and corrective commits through `586c7a8`. The checkpoint adds the review map, priorities, handover and evidence. / 集成人汇总前五批与专项审核后的修复，交接另提交评审表、优先级、交接及证据四份记录。

| Work / 工作 | Commits and reproduction / 提交与复现 |
|---|---|
| G0/G1 · WP-002/011 | `f18d3f2` · [ADR-030](../spec/adr/ADR-030-application-identity.md), [sessions](../tools/app_identity/test_lifecycle.py). A mixed writer closes admission. The daemon remains account-based. / 混合发送会使准入失效，后台仍按账户识别。 |
| G1/G3/G4 · WP-012/030/042 | `97c19e1`, `6fb65fd`, `ef53e66`, `b6df637`, `0cc880b` · [Core](../crates/paos-core/). Check skipped writes, receipt origin, journal ownership, migration and snapshot diagnostics. / 检查写入被跳过、回执来源、日志归属、迁移和快照诊断。 |
| WP-012 · Scale / 规模 | `7006c5c`, `52fb573` · [Two measurements](../docs/PILOT-001.md). Distinguish 100 runs from synthetic SQLite stress. / 区分 100 次模拟调用与合成 SQLite 压测。 |
| G3/G5 · WP-033A/B, WP-053A | `69da003`, `3b2f021`, `dcddd39` · [Placement](../tools/placement/README.md), [directory](../tools/service_directory/README.md) and [partial evidence](../cts/README.md). A separate fixture shares one clock. The original still expires. / 单独样例使用统一时钟，原样例仍会过期。 |
| G6 · WP-060/062 | `d24f9d7`, `765a106` · [QEMU](../distribution/README.md) and [UEFI review](../hardware/ports/README.md). Verify actual embedded files during the build. Physical activation remains blocked. / 在构建现场核验内嵌文件，实机激活保持阻塞。 |

## Evidence / 证据

[Progress / 进度](../PROGRESS.md) links tested revisions. Check #142 for final push and PR run IDs and the actual checkout of each. Windows GNU Rust/Cargo 1.100.1 and Python 3.11.7 with [spec dependencies](../spec/requirements.txt). Append `.exe` to the CLI on Windows. See the [workflows](../.github/workflows/) for Linux, ext4 and QEMU. / 按提交分别复现，最终推送和 PR 工作流及实际受测提交见 #142。Windows 可执行文件加扩展名，Linux、ext4 和 QEMU 环境见工作流。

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
python -B -m unittest discover -s tools -p test_trace_ext4_allocations.py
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
cargo test --locked -p paos-core --test history_scale -- --nocapture
python -B tools/measure_journal.py
```

Run `python -B hardware/ports/review_pc.py hardware/ports/nuc11-review.json` separately. The provided worksheet must exit 1 with 36 gaps, `blocked` and `activation_allowed=false`. / 单独运行 PC 样表命令。预期退出码 1、36 项缺口、阻塞且禁止启用。

## Pending and blockers / 遗留与阻塞

See [priorities](CURRENT.md). No new dependency or database schema. For rollback comparisons use separate disposable databases with `85c5930` and the candidate. Stop old writers throughout migration. Never use a snapshot for current authority. No live evaluation, external dispatch, board approval, release or formal CTS verdict. / 优先级见当前状态。本批未新增依赖或改动数据库结构。回退对比使用两套独立临时库。迁移全程停用旧写入者。快照不能充当当前授权。未进行真实评价、外部派发、实机批准、发布或正式系统验收。

## Resume / 恢复

Follow the [resume protocol](README.md). At handover `git diff --stat 586c7a8..HEAD` covers four records. Check [#143](https://github.com/JayM0826/PAOS/pull/143) and [#142](https://github.com/JayM0826/PAOS/issues/142) for the final reviewed head, main tree and CI. If merged, continue from verified main. Preserve unrelated worktrees. / 按恢复流程核实交接时的四份记录。查看 PR 与任务中的受审提交、主线文件树及 CI，已合并时从复验后的主线继续。保留其他工作树的独立变更。
