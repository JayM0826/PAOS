# Integration handover / 集成交接

Date / 日期 · 2026-12-17
Branch / 分支 · `codex/v05-native-intelligence`
Baseline / 基线 · `2a8477928d4a22abc89ddd80b3ed0904f0ada5ad`

The baseline is the reviewed input commit. The commit containing this record can be found with `git log -1 -- management/HANDOVER.md`. / 基线是交接前核对的输入提交。用上述命令查找本记录的最新提交。

## Scope / 范围

v0.5 includes the bilingual system vision, placement policy, discovery parity and build targets. This batch establishes engineering memory and resume checks. No runtime behavior changed. / v0.5 包含双语愿景、调度策略、发现同权和构建目标。本批建立研发记忆与恢复检查，未改运行时行为。

## Evidence / 证据

See [validation / 验证](../VALIDATION.txt). Reproduce with Python 3.11+ and [dependencies / 依赖](../spec/requirements.txt). / 按以下命令复核静态证据。系统 CTS、实机及本次远端 CI 结果仍需单独核实。Verify CTS, physical tests and remote CI separately.

```sh
python tools/verify_handover.py
python spec/validate.py
python tools/verify_bilingual.py
python tools/verify_wp033_proposal.py
python tools/verify_wp053_proposal.py
```

## Pending and blockers / 遗留与阻塞

Clean working tree at intake. No runtime changes in this handover. Main was at `9cbb12f` when checked. No merge assumed. Recheck uncommitted files, PRs and CI. / 接手时工作树干净，本次交接不含运行时改动。核对时主线为上述提交，不推定已合并。重新确认未提交文件、PR 和 CI。

## Resume / 恢复

Follow [resume protocol / 恢复流程](README.md). First compare `git diff --stat 2a84779..HEAD` and verify branch ancestry. Review [priorities / 优先级](CURRENT.md) and report integration conflicts before starting WP-011/012. Do not merge without authorization. / 先比较基线以来的变更和提交关系，再核实优先级。启动 WP-011/012 前报告集成冲突。未经授权不合并。
