# Integration handover / 集成交接

Date / 日期 · 2026-12-18
Branch / 分支 · `codex/batch-management-handoff`
Baseline / 基线 · `b33f8f50b8e5cc67cc8112520317d427e7d34e71`

## Scope / 范围

[Management work #145](https://github.com/JayM0826/PAOS/issues/145) follows [#144](https://github.com/JayM0826/PAOS/pull/144) at `a6952e8`. This checkpoint covers session roles, product milestones, budgets, architecture review and automatic briefs. Batch 6 is proposed. No product code or system contract changes. / 继 #144 之后完善三层会话、产品里程碑、预算、架构审核及自动交接。第六批为待启动提案。本次未改产品代码或系统契约。

## Evidence / 证据

See [progress](../PROGRESS.md), [rules](BATCHES.md) and the PR linked from #145 for tested commits, CI and the final main revision. On the candidate run the offline checks below. / 受测提交、CI 与实际主线版本见进度、规则和 #145 关联 PR。候选分支执行以下离线检查。

```sh
python -B tools/verify_handover.py
python -B tools/verify_bilingual.py
python -B tools/verify_layout.py
python -B spec/validate.py
python -B -m unittest discover -s tools -p test_batch_brief.py
python -B tools/batch_brief.py --batch 6 --json
```

## Pending and blockers / 遗留与阻塞

The [main priorities](CURRENT.md) still apply. No session launcher is enabled. An unavailable remote or unknown CI state holds the automatic transition. Preserve the worktree and investigate rather than resetting it. / 保留[当前优先级](CURRENT.md)。未启用会话启动器。远端不可达或 CI 未知时暂停自动切换，保留工作树并排查，禁止重置。

## Resume / 恢复

Follow the [resume protocol](README.md). At handover `git diff --stat b33f8f5..HEAD` covers CURRENT, HANDOVER and PROGRESS. On clean main run `python -B tools/batch_brief.py --batch 6 --check-main`. Verify the returned revision against GitHub, its CI and active tasks. A preview alone cannot start work. Resume an existing batch on its recorded branch. / 遵循恢复流程。交接时相对基线只改动当前优先级、交接和进度三份记录。在干净主线执行以上命令，核对 GitHub 对应提交、CI 与活动任务。预览不启动研发。批内恢复沿用原任务分支。

## Next batch / 下一批

- Batch / 批次 · 6
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Proposed G1 and G6 demonstration. Boot PAOS in QEMU and use a restricted serial console to inspect a task and its receipt. / 拟在 G1 与 G6 联合演示。用户可启动 PAOS 虚拟机，通过受限串口控制台查看任务和回执。
- Acceptance / 验收 · Show one saved mock operation, reboot with the same virtual disk, retry without a second charge, then revoke and deny replay. Reject unknown commands. Keep both boot suites green. / 演示一次本地模拟调用，保留虚拟盘重启，重试不重复扣额，撤权后拒绝重放。拒绝未知命令，保留双架构自动启动验证。
- Budget / 预算 · One demo, up to three workstreams including review. Reassess after two failed approaches per blocker. Reserve the last workstream for regression and main verification. / 一个演示，含评审最多三条工作线。每项阻塞尝试两种方案未果即复核范围，保留最后一条工作线做回归与主线验证。
- Architecture / 架构 · WP-060 and WP-011/012. Run as an ordinary guest account, allow only fixed operations, preserve grant checks and receipt ownership. No general shell or external dispatch. / 以普通来宾账户只执行白名单操作，保留授权核验与回执归属，禁止开放通用命令行或外部派发。
- Evidence / 证据 · Start from the boot and replay evidence in PRs #143 and #144. Capture sanitized before and after serial logs, quota and denial on the tested revision. / 核对 #143、#144 的启动与重放证据。按受测提交保存脱敏的前后串口记录、配额与拒绝结果。
- Blockers / 阻塞 · Application identity, unknown outcomes, board readiness and live AI remain open. Keep the demonstration local and simulated. / 应用身份、结果不明时的恢复、实机就绪及真实 AI 尚待解决。演示限本地模拟。
- First step / 第一步 · Verify GitHub main and its CI, check for an active owner, then reproduce the current boot and review distribution/qemu/init.sh and boot.sh before editing. / 核对远程主线与对应 CI，确认无其他集成人占用，再复现现有启动并审阅启动脚本。
