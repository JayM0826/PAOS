# Help build PAOS | PAOS 共建招募

## English

Who should decide what an agent can do with your data and devices? We believe that decision belongs to you. PAOS is a project to make that principle concrete through explicit permissions, durable task records, and shared contracts that can work across kernels and devices.

The project is at the pre-alpha developer preview. Our local pilot uses fictional data to demonstrate scoped grants, replay without extra quota, and revocation. We’re looking for contributors who want to make those foundations verifiable and help design what comes next.

| First task | What to bring back |
| --- | --- |
| Reproduce WP-001 on Linux or WSL | OS and tool versions, the four Cargo check results, and the first error if a step fails |
| Review or exercise PILOT-001 | One finding about authorization, quota, revocation, or recovery, with a small reproducible case |
| Review WP-002 against the English architecture | One method or DTO, its REQ IDs, and any ambiguities about authority or failure handling |
| Review the WP-013 component lifecycle proposal in [PR #14](https://github.com/JayM0826/PAOS/pull/14) at `edb170b` | Compare the candidate decisions with REQ-045–050; review ADR-025 freshness during clock failure, denied-ID reuse, re-enable, blocked-operation recovery, reboot expiry, permanent records, page/frame limits, effect/audit encoding, and the remaining measured-quota gate. Runtime policy remains unapproved. |
| Review the Linux ext4 reserve/recovery slice in [PR #124](https://github.com/JayM0826/PAOS/pull/124) | Review ext4/device assumptions and lock coverage; the current 1/2/4 KiB block-size matrix passed on one Ubuntu 24.04 kernel/default mount setup and reported 64 KiB reserve allocation. Help qualify per-write peak allocation, including metadata/journal activity, across additional kernels, mount options and devices. The 64 KiB reserve and 1 MiB headroom remain candidates, not proven bounds; also review ENOENT/ENOTDIR handling and disposable-VM limits. |
| Review the transactional lifecycle journal in [PR #125](https://github.com/JayM0826/PAOS/pull/125) | Check offline pilot-2 to pilot-3 migration, atomic state/event writes, stream continuity and snapshot version labels; #125 depends on #124 |
| Review unknown-outcome recovery design in [PR #126](https://github.com/JayM0826/PAOS/pull/126) | Identify unresolved policy choices; this is a design proposal and does not authorize outbox runtime changes |
| Review the C Micro binary64 conversion candidate in [PR #122](https://github.com/JayM0826/PAOS/pull/122) | Check exact binary64 versus decimal behavior, the caller's `FE_TONEAREST` precondition, and target assumptions; emulation is not a physical-board result |
| Review the first-device security and recovery design in [PR #25](https://github.com/JayM0826/PAOS/pull/25) | Examine interrupted-sample settlement, centi-degree wire encoding, trusted-time loss detection, and flash commit ordering before implementation |
| Review bilingual documentation | One English/Chinese requirement ID and the difference in meaning, plus suggested wording |
| Plan a future Micro verification run | Target board, memory limits, and a way to measure one capability without external effects |

To join in, open an issue and tell us which task you want to try and what environment or experience you’ll bring. For a first contribution, a concise report with reproducible evidence is enough.

[Roadmap](../ROADMAP.md) · [English architecture](../spec/en/PAOS-Architecture-v0.3-en.md) · [Contribution guide](../CONTRIBUTING.md)

## 中文

智能体能拿你的数据和设备做什么，应该由谁决定？我们认为，这项决定权属于你。PAOS 想把这件事做进系统：授权范围清楚，任务记录可以追查，同一份契约能在不同内核和设备上协作。

项目目前处于早期开发预览。我们从虚构数据和本地原型起步，验证限域授权、重放不重复扣额以及撤权。欢迎愿意一起把这些基础做扎实、并参与下一步设计的小伙伴。

| 第一个任务 | 可以提交什么 |
| --- | --- |
| 在 Linux 或 WSL 复测 WP-001 | 操作系统和工具版本、四项 Cargo 检查结果，如果失败就附上第一条错误 |
| 审查或运行 PILOT-001 | 一项关于授权、配额、撤权或恢复的发现，附最小复现 |
| 按英文架构审查 WP-002 | 一个方法或 DTO、对应的 REQ 编号，以及权限来源或错误处理方面的歧义 |
| 评审 [PR #14](https://github.com/JayM0826/PAOS/pull/14) 当前头部 `edb170b` 的 WP-013 组件生命周期提案 | 对照 REQ-045–050 审查候选决议：时钟故障时的 ADR-025 时效边界、拒绝 ID 重用、重新启用、受阻操作恢复、重启过期、永久记录、分页/帧边界、影响/审计编码及仍待测量的配额门槛；运行时策略尚未获批 |
| 评审 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 的 Linux ext4 预留与恢复切片 | 检查文件系统/设备假设与锁范围；协助测量降级/恢复各个有界写入（包括元数据）的峰值分配。当前 64 KiB 预留和 1 MiB 余量只是候选值，尚未证明为上界；同时评审 ENOENT/ENOTDIR 处理及一次性虚拟机结果的适用边界 |
| 评审 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 的事务化生命周期日志 | 检查 pilot-2 到 pilot-3 的离线迁移、状态/事件原子写入、日志连续性和快照版本标签；#125 依赖 #124 |
| 评审 [PR #126](https://github.com/JayM0826/PAOS/pull/126) 的未知结果恢复设计 | 指出尚未决定的策略问题；这只是设计提案，不代表批准实现 outbox 运行时代码 |
| 评审 [PR #122](https://github.com/JayM0826/PAOS/pull/122) 的 C Micro binary64 换算候选 | 检查精确 binary64 与十进制语义差异、调用方 `FE_TONEAREST` 前提和目标平台假设；仿真不等于实体板结果 |
| 评审 [PR #25](https://github.com/JayM0826/PAOS/pull/25) 的首台设备安全与恢复设计 | 实现前检查中断样本的终态处理、百分之一摄氏度线上编码、可信时间丢失检测和 flash 提交顺序 |
| 核对中英文文档 | 一条需求 ID、两种表述的语义差异和建议措辞 |
| 为后续 Micro 试验设计验证方案 | 目标开发板、内存限制、一项无外部副作用的能力及其测量方法 |

想加入，欢迎到仓库开一个 Issue，说说你想尝试的任务，以及你可以使用的环境或带来的经验。第一份贡献可以是一份简短、可复现的报告。

[路线图](../ROADMAP.md) · [英文架构](../spec/en/PAOS-Architecture-v0.3-en.md) · [贡献指南](../CONTRIBUTING.md)
