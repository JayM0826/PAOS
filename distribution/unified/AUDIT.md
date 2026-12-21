# 双端停机核对 / Offline pair audit

[启动器](run.py)在两端停机、写入落盘后且仍持有独占锁时调用 [audit.inspect_pair](audit.py)。`root` 是只含 `desktop.img` 和 `edge.img` 的 0700 私有目录。两个文件必须是当前用户拥有的 0600 普通单链接文件，各 32 MiB。`cli` 是从匹配版本构建的可信 Rust Core 程序。两条路径均须为规范绝对路径。

The [launcher](run.py) calls [audit.inspect_pair](audit.py) after both guests stop and their volumes are synced, while still holding the exclusive lock. The owner-only 0700 directory `root` contains exactly `desktop.img` and `edge.img`. Both are ordinary, single-link 32 MiB files owned by the current user with mode 0600. The operator supplies a trusted Rust Core `cli` from the matching build. Both paths must be canonical and absolute.

```python
from distribution.unified import audit

observed = audit.inspect_pair(root, cli, pins=pins)
```

- `pins` 是启动器停机后计算的两份 SHA-256 摘要，键为 `desktop` 和 `edge`。省略时仅验证本次读取得到的副本一致性。工具对密封内存副本复算摘要，再执行限时的 `e2fsck -fn` 和只读 `debugfs`。不挂载、不修复、不回放日志。
- `pins` maps `desktop` and `edge` to the SHA-256 digests recorded at shutdown. Omitting it checks consistency within this read only. The audit rechecks each sealed memory copy before running bounded `e2fsck -fn` and read-only `debugfs`. It never mounts, repairs or replays a journal.
- 检查目录、属主、角色标记、证书与密钥匹配、双向证书固定值、设备身份和启动次数。Edge 保持指示授权，用户目录为空。Desktop 可撤销后再次授权。每端独立读取任务总数，逐条核对 Rust `system-read` 返回的事件、已结算调用、余额与结果，再核对两端完整结果和 Desktop 的[报告](REPORTS.md)。同一轮可完成多个任务。
- The audit checks layout, ownership, role markers, certificate and key pairing, reciprocal peer pins, device identities and boot counts. Edge keeps its indicator grant and an empty user directory. Desktop can revoke and re-grant access. Each Rust `system-read` ledger supplies its own task count. The checker validates ordered events, settled invocations, balance and every outcome, then compares both full histories with the desktop [reports](REPORTS.md). A boot can complete multiple tasks.

成功只返回 `boots`（1–32）、`completed`（0–512）、`reports`（与完成数相等）和 `allowed`（当前桌面授权）。失败抛出 `AuditError`，保留未决状态。核对只说明受信宿主下的记录一致性，无法独立证明原始采样、实机动作或防回滚。

Success returns only `boots` (1–32), `completed` (0–512), `reports` (equal to completions) and `allowed` (current desktop grant). On `AuditError` preserve the pending state. Agreement under a trusted host cannot independently establish sensor accuracy, hardware execution or rollback resistance.

## 测试 / Tests

在 Debian 实验环境中使用普通用户，将 `PAOS_CORE_CLI` 设为已审核的 Rust 程序绝对路径。仅测试准备阶段写入新建的匿名 ext4 卷。测试覆盖早期回执分歧、重算校验和的错误报告、两份核心历史同时偏离报告、单独篡改中间事件、密封副本变化、权限及登记错误。

Use an ordinary account in the Debian lab. Set `PAOS_CORE_CLI` to the absolute path of the reviewed Rust executable. Only synthetic fixture setup formats new anonymous ext4 volumes. Tests cover earlier receipt disagreement, rehashed incorrect reports, matching ledgers that diverge from the report, an altered intermediate event, changed snapshot bytes, permission and enrollment errors.

```bash
python3 -B -W error -m unittest -v distribution.unified.test_audit
```
