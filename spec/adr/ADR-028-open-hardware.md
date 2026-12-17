# ADR-028 · Co-designing PAOS and its reference hardware / 软硬件协同与开放参考硬件

[中文](#zh) · [Architecture v0.4](../en/PAOS-Architecture-v0.4-en.md#s36) · [Reference terminal](../../hardware/README.md)

**2026-12-17 · Direction approved for the architecture draft.** REQ-079–090, CTS-090–101, WP-062 and WP-070. Component selection, trust roots, fabrication files and production releases remain open.

## Decision

Keep the Rust/SQLite Core, Linux pilot, portable SDKs and QEMU lab. Use PAOS ONE as a working name for a modular, externally powered desktop prototype. Start with a replaceable compute module and an evaluation carrier. Test a second carrier or independent port against the same contract before treating any particular connector, boot chain or processor as generally portable.

A generic PC alone would leave wake, privacy controls and physical confirmation untested. Starting with a custom mobile board would commit to power, radio and driver choices before we have measurements. A reference carrier lets us test one complete job and revise individual components.

| User task | Hardware responsibility | Core responsibility | Evidence required |
| --- | --- | --- | --- |
| Find a local service | Network and sensor state must be observable and controllable | Respect local-only mode and manual area selection under WP-053 | Deny location and outbound traffic, then exercise the offline directory fixture when implemented |
| Confirm one specific action | Independent indication and input path or explicit lack of support | Bind consent to the displayed target, scope, cost and request revision | Reject a stale confirmation, substitution or input from an ordinary app |
| Sleep and resume a task | Expose wake sources and retained state | Restore the journal, check time and authority again | Measure energy and wake latency, revoke before resume and verify no new effect |
| Change a module or system image | Identify the actual board revision, interfaces and active boot slot | Check compatibility and deny inherited access | Mismatched target, interrupted install, rollback and fresh enrollment tests |

## Openness and trust

Publish editable design sources and build inputs for project-owned work with per-file rights and revision history. Record external firmware, tools and restricted parts separately, including replacement paths and redistribution limits. Track mechanical fit, connectors, electrical limits, driver versions and alternative components. An unavailable dependency narrows the reproducibility claim. ADR-020 continues to govern existing PAOS materials. Hardware publication needs an explicit rights review before distribution.

Support modified systems without assuming they inherit the official trust state. An owner-authorized transition must display consequences and require local confirmation before changing keys or clearing data. Test recovery before that transition. Protect prior credentials, distinguish owner-signed boot from official boot and re-establish authority explicitly. An untrusted or missing input path disables actions that require it. A build digest alone cannot authenticate a device, sign an update or certify compatibility.

## Migration and review

- The [v0.3 baseline](../en/PAOS-Architecture-v0.3-en.md) stays readable. Consumers of the specification index must accept the new draft version and additive sections or keep using the [previous snapshot](https://github.com/JayM0826/PAOS/tree/f608327addbd7ab7393bd403ffe98423f14a7647/spec).
- Preserve the 134 semantic methods, 0.1 and 0.2 runtime data formats, existing grants, stored records and profile identities. No database migration or hardware access is introduced by this draft. ADR-027 remains a proposal.
- Keep historical test evidence separate from this revision. The 12 added cases are planned. Require physical measurements and an independent review of the actual hardware, boot and authority paths before product claims.
- For each change, review the source-to-image mapping, unexpected peripherals, loss of power, stale consent and rollback across storage versions. Test the safe refusal path as well as the nominal path.

---

<a id="zh"></a>
## 中文 · 设计决策

**2026-12-17 · 已确定架构草案方向。** 关联 REQ-079–090、CTS-090–101、WP-062 和 WP-070。器件选型、信任根、生产文件及量产发布仍待评审。

沿用 Rust/SQLite 核心、Linux 原型、跨平台 SDK 与 QEMU 实验。桌面样机暂称 PAOS ONE，使用外接供电、可换计算模组和评估底板。通过第二块底板或第三方独立移植验证相同契约，再判断哪些接口、启动方式和处理器可以通用。

只靠通用电脑难以验证唤醒、物理隐私开关和独立确认。一开始就做手机主板，又会在取得实测数据前锁定功耗、无线和驱动方案。先做参考底板可让团队围绕一项完整任务分别改进软硬件。

| 用户任务 | 硬件职责 | 核心职责 | 所需证据 |
| --- | --- | --- | --- |
| 查找本地服务 | 网络与传感器状态可观察、可控制 | 按 WP-053 遵守仅本地模式与手选区域 | 拒绝定位与外发，待离线目录实现后用虚构数据验证 |
| 确认一项具体操作 | 提供独立显示和输入路径，缺失时明确声明 | 将确认绑定到所示对象、范围、费用和请求修订版 | 拒绝过期确认、目标替换和普通应用代按 |
| 休眠后继续任务 | 声明唤醒来源和保留状态 | 恢复日志并复核时间与授权 | 测量能耗及唤醒时延，恢复前撤权并核实无新增动作 |
| 更换模组或系统镜像 | 识别实际板卡修订版、接口和启动槽位 | 检查兼容性，禁止继承旧权限 | 验证目标不匹配、安装中断、回退和重新登记 |

### 开放与信任

发布项目自有设计时提供可编辑源文件、构建输入、逐文件权利说明和修订历史。外部固件、工具和受限部件分别列出，包括替换方式和再分发限制。记录机械配合、连接器、电气限值、驱动版本和可替换器件。无法取得某项依赖时，应缩小可复现性声明。现有 PAOS 材料沿用 ADR-020，硬件资料对外分发前另行评审权利范围。

支持修改系统。变更密钥或清除数据之前，须展示后果、取得本机确认并预先验证恢复流程。保护旧凭据，区分设备所有者签名与官方签名，显式重建授权。依赖可信输入的操作在缺少对应路径时停用。仅有构建摘要不能认证设备、签署更新或证明兼容性。

### 迁移与评审

- 保留 [v0.3 原文](../zh/PAOS-Architecture-v0.3-zh.md)。读取规范索引的工具需要识别新版本及新增章节，或继续使用[旧版快照](https://github.com/JayM0826/PAOS/tree/f608327addbd7ab7393bd403ffe98423f14a7647/spec)。
- 保留 134 个语义方法、0.1 和 0.2 运行时格式、原授权、已有记录和设备规格身份。此次草案不迁移数据库，也不启用硬件访问。ADR-027 仍是提案。
- 历史证据按版本保留，新增 12 项用例均为计划。作出产品承诺前，需要实测并独立评审实际硬件、启动和授权路径。
- 每次变更复核源码到镜像的对应关系、意外外设、掉电、过期确认和跨存储版本回退。正常执行与安全拒绝均须测试。
