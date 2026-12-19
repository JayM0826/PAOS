# Integration handover / 集成交接

Date / 日期 · 2026-12-19
Branch / 分支 · `native/paos-38`
Baseline / 基线 · `3bd5d053ea9471c44f9d3e9efeebf7657da000c2`

## Scope / 范围

Batch 38 · Unified build and artifact verification / 统一构建入口与产物核验 · #214 · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060/062 · REQ-005/006/091–093 · ADR-032

Build Full and Edge Linux lab images and Micro firmware through a fixed dispatcher. Verify selection, removal, revision and file hashes. Reject substitution. / 通过固定入口构建 Full、Edge Linux 实验镜像和 Micro 固件，核对裁剪、版本及文件摘要，拒绝替换。

## Evidence / 证据

Windows Python 3.11 passed 31 of 33 Forge tests with two platform skips. CI builds five plans and the trimmed Micro variant, compares PC and Linux outputs against independent builds, and checks all six records before boot. / Windows 的 33 项构建测试中 31 项通过，2 项受平台限制跳过。CI 构建五种组合及 Micro 精简版，与独立构建核对 PC 和 Linux 产物，在协同实验前检查全部六份清单。

Implementation / 实现 `3bd5d053ea`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/214). 118 CTS + 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未执行。

[Previous PR / 上批 PR](https://github.com/JayM0826/PAOS/pull/218) · [Tracking / 跟踪](https://github.com/JayM0826/PAOS/issues/214)

## Pending and blockers / 遗留与阻塞

No physical tests, remote authentication or CTS promotion. / 不做实机操作、远端认证或 CTS 升级。 All profiles remain experimental. / 三种运行规格仍在实验阶段。

## Resume / 恢复

Read [current priorities](CURRENT.md) and [the plan](PROFILES-36-40.md). Recheck the exact main revision and CI. Keep continuous mode and BatchRelay dispatch off. / 阅读当前优先级与计划，复核准确主线版本和 CI。持续模式与 BatchRelay 派发保持关闭。

## Next batch / 下一批

- Batch / 批次 · 39
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Offline cooperation policy and receipt / 离线协同策略与执行回执
- Acceptance / 验收 · Choose a supported service by explicit local policy. Check resource limits, denial, revocation and repeated delivery. Exercise a local routing decision without external RPC. / 按本地策略选择适用服务，验证资源、拒绝、撤销和重复投递，无外部 RPC。
- Budget / 预算 · One package plus review and fixes. No extra spending. / 一包加审核修复，不增加开支。
- Architecture / 架构 · Keep profiles, build targets, UI and authority separate. / 区分规格、目标、界面和权限。
- Evidence / 证据 · Verify main and issue #214. / 复核主线与任务 #214。
- Blockers / 阻塞 · No physical tests, remote authentication or CTS promotion. / 不做实机操作、远端认证或 CTS 升级。
- First step / 第一步 · Read issue #215 and confirm the prior evidence. / 阅读下一任务并复核前序证据。
