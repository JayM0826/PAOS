# Integration handover / 集成交接

Date / 日期 · 2026-12-19
Branch / 分支 · `native/paos-35`
Baseline / 基线 · `92680c88e9c098e315d766dbb6432cb03a212952`

## Scope / 范围

Batch 35 · Verify replacement, failure isolation and handover / 核验替换、故障隔离与交接 · #206 · G0/G1/G3/G4/G6 · WP-033B/053A/060/062 · REQ-003/014/091–093 · ADR-032

Exercise an alternate client and abnormal panel termination. Recheck the three-node task, default PC recovery and evidence on main. Document the local demo. / 验证替换客户端与面板异常退出，主线复验三节点任务、默认 PC 恢复和归档，提供复现教程。

## Evidence / 证据

[The Linux preview](https://github.com/JayM0826/PAOS/actions/runs/50503402118) passed 59 lab tests, the isolated build, role inventories and the two- and three-guest runs. One controller continued across panel failure and replacement in host tests. The QEMU walkthrough shut the panel down normally. The final build is tied to archived sources. Recheck merged evidence on [#206](https://github.com/JayM0826/PAOS/issues/206).

Linux 预检通过 59 项实验测试、隔离编译、镜像清单和双机、三机运行。宿主进程测试覆盖面板崩溃和替换，三机仿真覆盖面板正常关闭。最终构建统一采用归档源码。合并后实证见任务单。

Implementation / 实现 `92680c88e9`. [PR and main results / PR 与主线结果](https://github.com/JayM0826/PAOS/issues/206). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未运行。

[Previous PR / 上批 PR](https://github.com/JayM0826/PAOS/pull/210) · [Final checks / 本批最终核验](https://github.com/JayM0826/PAOS/issues/206)

## Pending and blockers / 遗留与阻塞

Stop after verifying main. Further work needs owner authorization. / 核验主线后停止。新增批次需重新授权。 RAM only. No persistent or production claims. / 限内存状态，无持久化或生产承诺。

## Resume / 恢复

Read [current priorities](CURRENT.md) and [the plan](UI-31-35.md). Verify revision, PR and CI. Keep BatchRelay and continuous mode off. / 阅读当前优先级和计划，核对版本、PR 和 CI。保持 BatchRelay 与持续模式关闭。

## Next batch / 下一批

- Batch / 批次 · 36
- Agent limit / 子 Agent 上限 · 1
- Milestone / 里程碑 · Hold for a new mandate / 等待新授权
- Acceptance / 验收 · Review the exact merged revision. Do not launch another batch. / 复核主线，不启动新批次。
- Budget / 预算 · No work authorized. / 未授权新工作。
- Architecture / 架构 · Separate services from replaceable interfaces. Keep the lab offline. / 服务和可替换界面分离，实验断网。
- Evidence / 证据 · Consult issue #206 and verify CI at the merged SHA. / 查看任务单与合并版本 CI。
- Blockers / 阻塞 · Stop after verifying main. Further work needs owner authorization. / 核验主线后停止。新增批次需重新授权。
- First step / 第一步 · Await a new mandate. / 等待新授权。
