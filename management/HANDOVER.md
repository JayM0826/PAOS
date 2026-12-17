# Integration handover / 集成交接

Date / 日期 · 2026-12-17
Branch / 分支 · `codex/v05-native-intelligence`
Baseline / 基线 · `ba5fc2427d505f102b010a5f8ce0a39fb1947848`

## Scope / 范围

[Batch #131 / 首批任务](https://github.com/JayM0826/PAOS/issues/131) · Started at main `9cbb12f`, draft `82f0301`, 16 open PRs and 6 open issues. [#123](https://github.com/JayM0826/PAOS/pull/123) corrected the bilingual account profile after independent review and CI. Main advanced to `6c895e7`. This baseline includes that documentation and the v0.5 verification changes. #133–135 are separate review branches. / 接手时有 16 个开放 PR、6 个开放任务。独立复核与 CI 后合并 #123 的双语分账户说明。基线含该说明和 v0.5 验证修复，未纳入 #133–135 的运行时代码。

## Evidence / 证据

See [Progress / 进度](../PROGRESS.md) for run IDs and tested revisions. Use Python 3.11+ with [dependencies / 依赖](../spec/requirements.txt) and Rust 1.100.1. Run the Rust suite separately on each runtime branch. / 运行编号和受测版本见进度。分别在各运行时分支执行 Rust 验证。

```sh
python spec/validate.py
python tools/verify_handover.py
python tools/verify_layout.py
python tools/verify_bilingual.py
python tools/verify_pilot.py
python tools/verify_wp033_proposal.py
python tools/verify_wp053_proposal.py
python -m unittest discover -s distribution/qemu
cargo fmt --all -- --check
cargo test --workspace --locked -j 2
cargo build --workspace --locked -j 2
cargo clippy --workspace --all-targets --locked -j 2 -- -D warnings
```

## Pending and blockers / 遗留与阻塞

At intake #124 conflicted in PROGRESS and TRACEABILITY, #126 in PROGRESS, #127 in multiple files. An older documentation worktree had uncommitted PROGRESS and ROADMAP edits. Leave them intact. Local WP-012 tips `9ec8468`, `0e5deac`, `0c54620` and `c932c38` were already ancestors of the corresponding PRs. / 初查 #124、#126、#127 存在文本冲突。旧文档工作树的进度和路线图有未提交修改，须保留。上述四个本地提交已在对应 PR 历史中，无需重复移植。

## Resume / 恢复

Follow the [protocol / 流程](README.md). Run `git diff --stat ba5fc24..HEAD` and `git log -1 -- management/HANDOVER.md`. Check #131 and current head CI before the [next integration / 下一步集成](CURRENT.md). Retain the two distinct WP-012 bases. Do not infer merge approval from green checks. / 先核对基线、交接提交、任务和各分支当前 CI，再按依赖顺序复核。保留两个不同的 WP-012 目标分支。通过检查不等于获准合并。
