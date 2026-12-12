# WP-061 signed image admission and rollback policy

Status: proposed for maintainer review. Scope: offline x86_64 QEMU pilot under REQ-035 and CTS-035. Production key custody and recovery remain open under ADR-011 and ADR-020.

## Admission

Use a maintained implementation of [The Update Framework](https://theupdateframework.github.io/specification/latest/) to verify metadata from a local, read-only update bundle. Pin the initial lab root in the trusted boot image. The bundle may carry root rotations, but the client must verify each rotation from the existing root. Verify timestamp, snapshot and targets through the same client, using one fixed start time. Expired metadata or a lab clock outside its accepted window blocks new admission. The lab receives a fixed trusted clock from the test harness. Real trusted time and recovery after key compromise are separate platform decisions.

Protect both the image and its PAOS metadata as signed targets. The signed image descriptor binds the exact payload digest and size, artifact type, architecture, hardware profile, release generation, supported device dependency versions and supported data schema range. A separately authorized policy target carries the policy generation and excludes forbidden image digests and generations below the minimum security release. The client verifies all referenced targets against one verified metadata view, checks local dependency and schema versions, and stages only within explicit size limits. A release signature gives permission to consider an image. Boot eligibility also requires current platform policy and intact bytes.

The lab signs only CI fixtures with keys generated for that run. Pin each fixture root outside the writable update disk and destroy the private fixture keys with the disposable environment. Keep the current GRUB fixture separate from the proposed verifier. The future pilot must reject unsigned test overrides when exercising signed admission.

## Durable state and recovery

- Store trusted metadata versions, current policy generation, minimum security release and forbidden digests outside A/B. Keep PAOS revocations and their epoch on the existing independent state store. Reopen those stores during recovery. The guest lab can evidence interruption durability. Protection against deliberate replacement of the whole state disk requires a platform monotonic anchor.
- Serialize update, security-policy and confirmation writes. Before staging, commit any stricter signed policy. Before arming a candidate, flush the written slot and read it back to check the admitted digest. Publish the trial record atomically with its slot, digest, admitted policy generation and attempt budget. Power loss before publication leaves the previous eligible slot as the boot candidate.
- Use a trusted selector to verify slot contents and consult current policy before transferring execution to either trial or fallback. Recheck the policy at confirmation. If it changed after admission, repeat eligibility checks against the current policy. Consume the trial attempt durably before executing the candidate. On boot failure, choose the previous slot only if its verified digest is currently eligible. If neither is eligible, enter separately authorized recovery with PAOS effects disabled.
- For the first pilot, allow only additive migrations that the prior supported reader can still open. Use an actual A-to-B schema change and validate it before confirmation. Commit schema changes transactionally and keep grant, receipt, quota, epoch and audit state live across recovery. Before supporting incompatible changes, define a separately reviewed migration and recovery protocol. Restoring an older state snapshot must not resurrect authority.

## Evidence required before closure

| Case | Observable result |
| --- | --- |
| Valid B from a trusted root | B boots the admitted bytes, verifies dependencies and state schema, then confirms. The next boot selects B without a trial marker. |
| Tampered bytes, wrong signing key, expired or stale metadata, wrong architecture, unsatisfied dependency, unsupported schema | No trial is armed and the active slot remains unchanged. Record the reason and verify the rejection survives restart where applicable. |
| Power cut during write or after slot flush but before trial record | GRUB or the trusted successor selects the prior eligible slot. The staged or fully written candidate cannot acquire boot authority through file presence alone. |
| Previously signed A becomes forbidden while B is pending | The selector refuses A even when B fails. A separately signed eligible recovery path is selected, or the device enters recovery without invoking capabilities. |
| Power cut during migration or confirmation | Reboot leaves one eligible selection and a recoverable data schema. Previously revoked grants stay revoked, the epoch never decreases, prior receipts remain identical and quota is not charged again. |

Review request: confirm the offline lab trust scope, the TUF client selection criteria, the authority for security-policy targets, and the recovery behavior when no slot is eligible. Production signing roots, secure boot, hardware-backed monotonic state and trusted time need separate review. Keep CTS-035 pending until the implementation exercises both interrupted update and forbidden-version rejection.

---

# WP-061 签名镜像准入与回滚策略

状态为提议，待维护者评审。本轮范围是 REQ-035 和 CTS-035 下的 x86_64 QEMU 离线试点。生产密钥托管和恢复仍由 ADR-011、ADR-020 跟踪。

## 准入

采用维护中的 [The Update Framework](https://theupdateframework.github.io/specification/latest/) 实现，从本地只读升级包验证元数据。在可信启动镜像预置实验根。升级包可携带根轮换信息，客户端须从现有根逐步验证轮换。客户端用同一固定起始时间验证 timestamp、snapshot 和 targets。元数据过期或实验时钟超出允许区间时，拒绝新的升级准入。试点的可信时钟由测试框架提供。实际设备的可信时间及密钥泄露恢复由平台另行决定。

把镜像及其 PAOS 元数据作为签名目标。签名镜像描述符绑定准确的内容摘要与大小、制品类型、架构、硬件规格、发布代次、支持的设备依赖版本和数据结构版本区间。由独立权限签名的策略目标携带策略代次、禁止的镜像摘要和安全发布最低代次。客户端从同一组已验证的元数据依次核验目标，检查本地依赖及数据结构版本，并在明确的大小限制内写入候选槽。发布签名使候选镜像具备审核资格，启动还需满足当前平台策略且镜像字节完整。

实验仅用本次运行生成的密钥签署 CI 测试制品。实验根预置在可写升级盘之外，实验销毁时一并销毁私钥。现有 GRUB 实验和提议的验证器保持独立。后续签名准入试验应拒绝未签名的测试覆盖项。

## 持久状态与恢复

- 在 A/B 槽之外保存可信元数据版本、当前策略代次、最低安全发布代次及禁止摘要。PAOS 撤权记录和安全纪元继续保存在独立状态盘，恢复时重新打开。虚拟机实验可验证断电持久性。防止整块状态盘被人为换成旧副本需要平台提供单调可信状态。
- 串行提交升级、安全策略和启动确认。写入候选槽之前先提交更严格的签名策略。设置试启动前刷盘并回读候选槽，核对准入时记录的摘要。用原子提交发布包含槽位、摘要、准入策略代次和尝试次数的记录。发布前断电时，旧的合规槽仍可启动。
- 由可信的启动选择器在控制权交接前核验试启动槽和回退槽字节并检查当前策略，确认时复查策略。若策略变化，按当前策略重新检查。运行候选镜像前持久化消耗一次试启动机会。候选启动失败时，仅允许回退到当前策略准许的已验证槽。两个槽都不合规时，进入单独授权的恢复模式并停用 PAOS 能力调用。
- 首轮仅允许旧版读取器仍能打开的增量数据结构变更。用一次实际的 A 到 B 数据结构变更验证确认流程。数据结构迁移按事务提交，恢复时沿用授权、回执、配额、安全纪元和审计状态。支持不兼容迁移前，另行评审迁移与恢复流程。恢复旧的状态快照不得恢复已经撤销的权限。

## 关闭前所需的证据

| 用例 | 可观察结果 |
| --- | --- |
| 可信根签发的有效 B | B 启动已准入的镜像字节，核对依赖和数据结构后确认。下一次无需试启动标记即可进入 B。 |
| 字节被篡改、密钥错误、元数据过期或陈旧、架构不匹配、依赖不满足、数据结构不受支持 | 不设置试启动，活动槽保持原状。记录具体原因，适用时复查拒绝结果跨重启生效。 |
| 写入中断电，或刷盘后在发布试启动记录前断电 | GRUB 或后续可信选择器启动此前合规的槽。候选槽文件仅因存在而获得启动资格的情况应被拒绝。 |
| B 待启动时，旧有签名的 A 被列为禁用 | 即使 B 失败也拒绝 A。进入另行签名且合规的恢复路径，否则停在禁用能力调用的恢复模式。 |
| 迁移或确认途中断电 | 重启后保留一个合规选择及可恢复的数据结构。先前撤权保持有效，安全纪元不下降，原回执一致，配额不重复扣减。 |

请维护者确认离线试点的信任边界、TUF 客户端选择标准、安全策略目标的签发权限以及没有合规槽时的恢复行为。生产签名根、安全启动、硬件保护的单调可信状态和可信时间需单独评审。实现同时覆盖升级中断和禁用版本拒绝之后，再更新 CTS-035 的正式验收记录。
