# Current priorities / 当前优先级

Snapshot / 快照 · 2026-12-17 · v0.5 draft · G0/G1 · [Handover / 交接](HANDOVER.md)

- Focus / 重点 — Stabilize PILOT-001 and the local trust boundary before expanding capabilities. / 在扩展能力前稳定 PILOT-001 和本地信任边界。
- Evidence / 证据 — [Progress / 进度](../PROGRESS.md) records the local mock and QEMU experiments. All 118 system CTS cases remain not_run at this baseline. / 已记录本地模拟与 QEMU 实验。基线中 118 项系统 CTS 均未执行。
- Next / 下一步 — Reconcile the v0.5 branch with main and review [WP-011](../docs/WP-011-LINUX-MOCK.md) identity assumptions and WP-012 recovery changes. / 核对 v0.5 分支与主线差异，审查 WP-011 身份假设及 WP-012 恢复改动。
- Dependencies / 依赖 — Check [#125](https://github.com/JayM0826/PAOS/pull/125), [#126](https://github.com/JayM0826/PAOS/pull/126) and [#127](https://github.com/JayM0826/PAOS/pull/127) before duplicating journal, recovery or bilingual work. Verify current status live. / 开发日志、恢复或双语文档前实时核对相关 PR，避免重复。
- Risks / 风险 — Shared UID identity is limited. Physical ports and live model scheduling remain unqualified. / 同 UID 身份边界有限，实机移植和真实模型调度尚未验收。
- Decisions / 决策 — Review the identity binding and external-effect recovery design before enabling new authority. / 扩大权限前评审身份绑定与外部操作恢复设计。

Update when priorities, evidence or blockers change. Use [module owners and entry points / 模块入口](MODULES.md). / 优先级、证据或阻塞变化时更新。
