# Integration handover / 集成交接

Date / 日期 · 2026-12-17
Branch / 分支 · `codex/batch2-g1-platform`
Baseline / 基线 · `1698071ab7d41166ea0d2df64a973190d5521bac`

## Scope / 范围

Integration lead · [#136](https://github.com/JayM0826/PAOS/issues/136), following [#131](https://github.com/JayM0826/PAOS/issues/131). Base `8c01eed`. The Rust tree at `179143b` matched `504ddc0` after resolving the run creation conflict. Core checks identity collision before the creation event and quota. The original v0.5 spec is intact. See [traceability / 追溯](../docs/TRACEABILITY.md). / 集成人按依赖整合。解决运行创建冲突后，Rust 与首批实验一致。先核对标识冲突，再记事件和扣配额，保留 v0.5 规范。

- WP-011 · `0ff6f5e` checks Linux UID before session allocation. / 创建会话前核验账户。
- WP-012/030 · `fb67a86`, `7c3cf0a` check prior completion and replay eligibility under the writer lock. / 锁内检查前序完成与重放资格。
- WP-033/053 · `9fa2d9e` checks offline references. WP-062 · `9b1bf10` checks external descriptions and local files. / 离线核对目录映射、移植描述及镜像。
- WP-062 · `936f3f0` separates summary fixtures from actual boot logs. `5400749` adapts the #127 pagination test without replacing v0.5 documentation. / 区分归档单测与启动实验，选择性复用翻页测试。

## Evidence / 证据

[Progress / 进度](../PROGRESS.md) · Windows GNU Rust 1.100.1, Python 3.11.7 with [dependencies / 依赖](../spec/requirements.txt). Run the full [.github/workflows/ci.yml](../.github/workflows/ci.yml) suite on Linux. / Linux 还需按工作流复核。Use the built executable for the final command, adding `.exe` on Windows. / Windows 下末条命令的可执行文件加扩展名。

```sh
python tools/verify_handover.py
python spec/validate.py
python tools/verify_bilingual.py
python tools/verify_layout.py
python tools/verify_pilot.py
python tools/verify_wp033_directory.py
python -m unittest discover -s hardware/ports
python -m unittest discover -s distribution/qemu
cargo fmt --all -- --check
cargo test --workspace --locked -j 2
cargo build --workspace --locked -j 2
cargo clippy --workspace --all-targets --locked -j 2 -- -D warnings
python tools/verify_readme_audit_pagination.py target/debug/paos
```

## Pending and blockers / 遗留与阻塞

Review [priorities / 优先级](CURRENT.md). Keep #126 proposed. No new identity protocol or live device tests. The integrated store uses pilot-3. Older clients reject migrated state. Roll back only in a disposable environment using a separate pre-migration copy. Never replay an old snapshot as current authority. / 暂不启用外部操作。未新增身份协议或开展实机测试。旧客户端拒绝迁移后的库。回退仅在隔离实验中使用迁移前副本，不将旧快照作为当前授权。

## Resume / 恢复

Follow the [resume protocol / 恢复流程](README.md). Check `git diff --stat 1698071..HEAD` and `git log -1 -- management/HANDOVER.md`, then check #136 and both workflows for the exact tip. The next review compares `git diff 504ddc0..HEAD -- crates` against the two G1 changes. Preserve the unrelated edits in the older documentation worktree. / 先比较交接后差异，核对当前提交的两项工作流，再对照首批实验评审两项 G1 行为变化。保留旧文档工作树的独立修改。
