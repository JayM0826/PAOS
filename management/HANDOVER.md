# Integration handover / 集成交接

Date / 日期 · 2026-12-18
Branch / 分支 · `relay/batch-6-bb0c3f0444`
Baseline / 基线 · `b04531f92474816907f205af1c26e0116030f6ba`

## Scope / 范围

Batch 6 from `bb0c3f0` · G1/G6 WP-060/011/012, REQ-009/012/023/038/039. One local simulated task through an optional UID 65534 serial loop. No new authority, hardware profile or external effect. / 第六批从上述提交出发，仅演示普通账户通过可选串口操作一项本地模拟任务，不增加权限、硬件配置或外部副作用。

## Evidence / 证据

[Progress](../PROGRESS.md) and [lab instructions](../distribution/README.md). Windows offline tests cover synthetic logs and rejection. Real serial results await both native Linux runners. / 进度和实验指南记录 Windows 离线合成日志及拒绝测试。真实串口结果待双架构 Linux 运行。

Correction from `256231a` · 29 offline tests and seven shell syntax checks passed. Host fixtures reject embedded CR and disclosure in either denial. Interactive Enter uses CR only. Dual-target QEMU CI follows review. / 从上述版本修正，29 项离线测试和七项脚本语法检查通过。主机夹具拒绝嵌入回车及任一拒绝响应泄露数据。交互回车仅用 CR。双架构模拟 CI 待评审。

## Pending and blockers / 遗留与阻塞

Hold merge and transition for independent review, Linux, both QEMU suites and exact main CI. Coordinator supplies the final baseline. [Current priorities](CURRENT.md) retain application identity, unknown outcomes, quota and retention, snapshot migration, board readiness, evaluator trust, live AI and external dispatch as deferred work. / 合并及切换前待独立审核、Linux、双架构启动及主线精确版本 CI，协调方填入最终基线。应用身份、结果不明、额度与留存、快照迁移、实机、评价方信任、真实 AI 和外部派发均另行处理。

## Resume / 恢复

Follow [memory](README.md) and [batch rules](BATCHES.md). Preserve local work. Coordinator validates handover and previews `python -B tools/batch_brief.py --batch 7 --json` after substitution. No launch or merge claimed. / 按记忆与批次规则保留现场，协调方替换基线后核验交接并预览第七批摘要。未启动下一批，未声明合并。

## Next batch / 下一批

- Batch / 批次 · 7
- Agent limit / 子 Agent 上限 · 1
- Milestone / 里程碑 · G1/G6 WP-011/012/060. Demonstrate the existing separate Linux account profile in a controlled QEMU fixture. / 用受控 QEMU 夹具演示现有 Linux 分账户配置。
- Acceptance / 验收 · Use distinct service and client UIDs. Charge once across retry, reject a wrong UID in the group, deny direct database reads and deny replay after revocation. Keep the console and all old boots. / 服务和客户端使用不同 UID，重试只扣一次，拒绝同组错误 UID、直接读库及撤权后重放，保留串口与旧启动测试。
- Budget / 预算 · One demo and up to three workstreams including independent review and main verification. Reassess after two failed approaches per blocker. / 一个演示，含独立评审和主线复验最多三条工作线，每项阻塞两次尝试失败后复核。
- Architecture / 架构 · Follow ADR-024 for account isolation and ADR-025 for local replay. No application authentication claim or external dispatch. / 按 ADR-024 隔离账户，按 ADR-025 本地重放，不声称应用认证，不对外派发。
- Evidence / 证据 · Compare sanitized UID, denial, receipt and quota records on both architectures against batch 6. / 对照第六批，记录双架构脱敏账户、拒绝、回执和额度结果。
- Blockers / 阻塞 · None. / 无。
- First step / 第一步 · Verify exact main CI and ownership, reproduce the console and inspect the existing separate-account test before editing. / 核对主线精确提交、CI 与负责人，先复现串口并检查现有分账户测试。
