# Current priorities / 当前优先级

2026-12-18 · [Management / 研发管理 #145](https://github.com/JayM0826/PAOS/issues/145) · [Handover / 交接](HANDOVER.md) · [Evidence / 证据](../PROGRESS.md) · [Batch rules / 批次规则](BATCHES.md)

[PR #143](https://github.com/JayM0826/PAOS/pull/143) integrated batches 1–5. [PR #144](https://github.com/JayM0826/PAOS/pull/144) integrated #108 and #122 at `a6952e8`. The prior checkpoint reports 11 passing jobs for that revision only. The partial runner covers parts of 12 definitions. All 118 system CTS and 10 language evaluations remain `not_run`. / 前五批已通过 #143 集成，#144 后续纳入 #108 与 #122。旧记录仅报告该提交的 11 个作业通过。局部检查涉及 12 项定义的部分行为，118 项系统验收和 10 项语言评估仍未运行。

Batch 14 · `relay/batch-14-89c5d59c97` · `89c5d59c` → `39f546bf` · G4/G6 WP-042/060 · REQ-018/034/045 · ADR-021/028. Partial Windows host demonstration of snapshot continuity across two console boots. / 第十四批在 Windows 主机模拟跨两次控制台启动的快照连续性，局部完成。

Correction 1 · With valid plan progress but only four audit records, the guest fixture at `6a1ce32b` left `complete.sqlite` behind. Before export, `snapshot-info` must now report the expected formats, integrity, watermark 5 and matching totals. Missing final or interior records and a wrong watermark stop the fixture without a complete export or success frame. / 第一次修复前，计划进度正常但仅四条审计记录时，模拟访客仍留下完成快照。现导出前核对格式、完整性、水位 5 和统计值。缺末条、中间记录或水位错误时均停止，不生成完成快照或成功帧。

Correction 2 · At `9f1ed401`, changing one audit outcome left SQLite integrity intact and count and maximum row ID at 5, yet the guest fixture created `complete.sqlite`. Boot one now saves SHA-256 in a fixed file with umask 077 and no overwrite. On resume a mismatch or missing digest stops export and suppresses snap success. This assumes a trusted local disk. Replacing both files defeats the check. / 第二次修复前，改动一条审计结果后 SQLite 完整性检查通过，条数和最大行号仍为 5，模拟访客却生成了完成快照。现首次启动以 umask 077 在固定位置保存 SHA-256 摘要，禁止覆盖。恢复时摘要不符或缺失均停止导出且不返回成功帧。依赖可信本地磁盘，无法防止两个文件同时被替换。

Base source inspection showed `snap` fell through to rejection. Synthetic x86_64 and aarch64 records now require one snapshot after each plan step. The second boot rereads the partial plan. Partial → complete passes (audit 5→9), reverse fails (9→5). Active plan status matches before and after each export and comparison sequence. / 基线源码中 snap 默认被拒。双架构模拟记录要求每次启动执行 plan 后取一次快照。第二次重读部分计划，部分到完成通过（审计 5→9），逆序拒绝（9→5），每轮快照操作前后活动计划状态一致。

Independent re-review, merge and exact main CI pending. Live Rust/BusyBox and ext4 snapshot comparisons on x86_64 and aarch64 QEMU await CI. Physical hardware untested. No gate advanced. All 118 CTS and 10 language evaluations remain `not_run`. / 独立复审、合并及主线精确提交验证待办。双架构 QEMU 下真实 Rust、BusyBox 和 ext4 快照比较待 CI 验证。实机未测，门槛未推进，118 项系统验收与 10 项语言评估仍未运行。

Stop after batch 14. Batch 15 is a proposal only and requires new owner authorization. / 第十四批后停止。第十五批仅为提案，须所有者重新授权。

**Historical / 历史** · Batch 13 · `relay/batch-13-fbafff793a` · `fbafff79` → `59badf45` · G3/G6 WP-030/060 · REQ-010/014/034/038 · ADR-021/028. Partial Windows host demo of fixed plan recovery across two console boots on one ext4 disk. / 第十三批在 Windows 主机模拟同一 ext4 磁盘跨两次控制台启动恢复固定计划，局部完成。

Correction 1 · At `98c16e10`, six audit records still allowed grant:second and resume-plan in the guest fixture. Resume now requires one run and five audit records before granting. Extra audits, runs, charges or revocations stop after plan-status and status. / 第一次修复前，模拟访客在六条审计记录下仍补授权并续跑。现补授权前须有一次运行和五条审计记录。审计、运行、扣次或撤权计数异常时仅读取两项状态即停止。

The base allowlist rejected `plan`. Synthetic x86_64 and aarch64 logs now show step 2 stopped with PERMISSION_DENIED. Only grant:second is added on resume. Step 1 replays its receipt and step 2 completes. Confirmed steps go 0→1→2, plan.db calls and completed invocations 1→2, pilot calls stay at 1. / 基线拒绝 plan。双架构模拟日志显示第二步缺授权而停止。恢复时仅补第二步授权，第一步重放原回执，第二步完成。确认步数 0→1→2，独立计划库调用消耗和完成数均为 1→2，原型库消耗保持 1。

**Historical / 历史** · Batch 12 · `relay/batch-12-12b987aa27` · `fe4dd06c` → `c35ca8db` · G3 WP-033B · REQ-097/099/103–105 · ADR-027/029. Partial Windows host demonstration of restricted offline editor patch history. / 第十二批在 Windows 主机局部演示离线编辑器补丁的受限结算历史。

Windows Python 3.11.7 · `python -B -m unittest discover -s tools/placement` passed 30 and `python -B -m unittest discover -s tools/service_directory` passed 64, including 19 new regressions overall. Retry preserved the first record and handle. Reads exposed no receipt and moved no funds. Another client, ledger, invocation, forged handle and changed binding were rejected. Withdrawal preserved review but denied reuse. / 两套测试分别通过 30 和 64 项，共含新增回归 19 项。重试保留首条记录和句柄，读取不显示回执、不改变余额。拒绝其他客户端、账本、调用、伪造句柄及绑定替换。撤回后可复核但不可复用。

**Historical / 历史** · Batch 11 · `relay/batch-11-b5161d0bfc` · `b5161d0b` → `70bee688` · G3 WP-033B · REQ-097/099/102–104 · ADR-027 and ADR-029 §6. Partial Windows host demo of synthetic editor patch consent and budget holds. / 第十一批在 Windows 主机局部演示编辑器补丁的模拟同意与额度预留。

Fresh directory and placement checks rejected the old cloud approval after peer reselection. Fresh approval failed at 8999 and held 9000 at 9000. Expiry and withdrawal left zero held. Invocation stayed denied. Zero sends or real charges. / 重新查询目录与调度后，改选个人域使原云端批准失效。重新批准后额度 8999 不足，9000 可足额预留。到期或撤回均无预留，调用仍被拒，零发送、零实际扣费。

The owner renewed the mandate for batches 12–14 only. Each batch requires its own fresh intake, independent review, exact merge and main CI. Stop after 14. The local plan and owner instruction govern execution. This record grants no rights. / 项目所有者本次仅授权第十二至十四批。每批重新接收任务、独立评审并核验合并结果和主线 CI，第十四批结束后停止。执行依据为本地计划和所有者指令，本文不授予权限。

Batch 11 · [PR #158](https://github.com/JayM0826/PAOS/pull/158) merged after independent AI review. [Main CI](https://github.com/JayM0826/PAOS/actions/runs/50248718860) passed six jobs at `d7889f8`. No new boot or board result. All 118 CTS and 10 language evaluations remain not_run. / 第十一批经独立 AI 评审后合并，主线该提交六项作业通过。未新增启动或实机结论，118 项系统验收与 10 项语言评估仍未运行。

**Historical / 历史** · Batch 10 · `relay/batch-10-fd34c8e84b` · `fd34c8e8` → `ca40486f` · G3/G5 WP-033B/053A · REQ-101–105 · ADR-027/029. Partial Windows host demo of restricted editor patch history. / 第十批在 Windows 主机局部演示编辑器补丁决策历史的受限复核。

Correction 1 after `380c376c` · Separate reads could hide missing or corrupt evidence for an unselected candidate. Capture and replay now validate the planner's single registry read per operation. Sequential changes to local-v1 reject bad capture or yield UNVERIFIABLE on replay. The temporary loader replacement is limited to this synchronous simulation. / 第一次修复前，分次读取可能漏检未选候选的缺失或损坏证据。现记录和复核均校验规划器当次唯一读取的数据。连续变更 local-v1 时，异常数据导致拒绝记录或复核无法验证。临时替换加载函数仅用于同步模拟。

Both clients selected cloud a-v1-fast (ceiling 6000), then personal domain a-v1-high (9000) when cloud egress closed. After withdrawal all four replays returned MATCH. Current lookup stayed denied before and after replay. Cross-client viewing failed. Changed egress or missing fixture returned UNVERIFIABLE. Zero sends. / 两个客户端均先选云端（上限 6000），禁云端外发后改选个人域（9000）。撤回后四次复核均匹配，复核前后当前查询均被拒，跨客户端不可见。外发限制变化或样本缺失均无法验证，零发送。

**Historical / 历史** · Batch 9 · `relay/batch-9-3cddaccebd` · `3cddacce` → `f8585f69` · G3/G5 WP-053A/033B · REQ-009/033/034/101/102 · ADR-027 SD-01/06, ADR-029. Partial Windows host demo of rating expiry and publisher withdrawal. / 第九批在 Windows 主机局部演示评级到期与发布者撤回。

Both clients shared one review. At +59 both paths returned SELECTED. At +60 required selection returned NO_MATCH and optional comparison returned NO_MODEL while the editor remained visible. Withdrawal that same second denied old cursors, both rechecks, description, invocation checks and mapping. Only the reader remained. Zero sends. / 双客户端共用一次评审，第 59 秒两路均选中，第 60 秒必选无匹配、可选无模型，编辑器仍可见。同秒撤回后旧游标、两路复核、详情、调用检查与映射均被拒，仅阅读器可见，零发送。

**Historical / 历史** · Batch 8 candidate from `75d4a43` · G3/G5 WP-053A/033B · REQ-009/033/034/101/102 · ADR-027 SD-01/06 and ADR-029. Partial offline demonstration only. / 第八批候选，仅离线演示部分行为。

Correction to `e6efe17` · The zero-cost standalone suggestion started local. Run `python -B -m tools.service_directory` for the new `synthetic_directory_suggest` comparison. Both clients move from cloud to this device when egress closes and lose access after withdrawal. Patch still goes cloud → personal domain → NO_MATCH at coding floor 100. / 修正原独立建议因零成本直接选本机而缺少重选的问题。运行上述命令，新增的目录建议对比中双方禁外发后均从云端转到本机，撤回后均被拒。补丁编码门槛仍为 100，依次选择云端、个人域、无匹配。

Windows rerun of checks 7–11 · All exited 0. Directory 25, placement 19, app identity 25, synthetic QEMU log tests 34. Linux CI pending. / Windows 复跑第 7 至 11 项均返回 0，目录 25、调度 19、应用身份 25、模拟日志 34 项通过，Linux CI 待验。

Independent review and exact main CI pending. Linux/Rust, QEMU and physical hardware not run here. 118 CTS and 10 evaluations remain not_run. / 独立评审与主线精确版本 CI 待办，未运行 Linux、Rust、模拟器或实机。118 项系统验收与 10 项评估仍未运行。

**Historical / 历史** · **Batch 7 candidate / 第七批候选** · From `b8bafc8`, [account boot](../distribution/README.md) has synthetic coverage only. Independent review, Linux, both QEMU targets and exact main CI remain pending. [Batch 8](HANDOVER.md) proposes offline withdrawal and pre-send checks. / 基于上述版本，分账户启动仅有合成测试，待独立评审、Linux、双架构模拟和主线精确版本 CI。第八批提议离线撤下服务并在发送前复核。

Correction from `9757955` · Connect and EOF share one second. Ordered negative tests verify the exact failure. Windows passed 34 offline tests and eight syntax checks. Six Rust tests and both QEMU boots pending. / 连接与 EOF 共用一秒，负例保持记录顺序并核对具体错误。Windows 通过 34 项离线测试及八项语法检查，六项 Rust 测试与双架构模拟待验。

Batch 6 / 第六批 · Review correction · CR and LF framing are separate. Both denial records reject extra fields. 29 offline tests passed. GitHub QEMU CI awaits review. / 评审修正已分离回车与换行分帧，两次拒绝均禁止额外字段。29 项离线测试通过，双架构模拟 CI 待评审后运行。

| Priority / 优先级 | Next action / 下一步 |
|---|---|
| P0 · G0/G1 | Recheck [independent proposals](INTEGRATION-REVIEW.md) against the latest main. #108 and #122 are integrated. Align WP-002 retries with WP-012 recovery before any external dispatch. / 按最新主线重新核对独立提案，#108 和 #122 已纳入。外部派发前先统一 WP-002 重试规则与 WP-012 恢复语义。 |
| P0 · WP-002/011 | Review [ADR-030](../spec/adr/ADR-030-application-identity.md). Identify trustworthy per-message sender evidence and process lifetime guarantees. The [offline sessions](../tools/app_identity/) show expected rejection behavior. Linux still verifies only the connecting account. / 评审逐消息发送者证据与进程存续保证。离线会话仅演示预期拒绝行为，Linux 仍只核验连接账户。 |
| P1 · WP-012/030/042 | Review prior authorization, route binding, migration with writers stopped and [recovery diagnostics](../docs/WP-042-LOCAL-SNAPSHOT.md). Measure snapshot cost on larger independent histories. Keep [#126](https://github.com/JayM0826/PAOS/pull/126) separate pending decisions on unknown outcomes, quota and retention. / 核对前序授权、入口绑定、停写迁移和恢复诊断，继续测量更大规模多运行快照。结果不明、配额和留存方案决策前单独评审 #126。 |
| P1 · WP-060/062 | Use the [PC review](../hardware/ports/README.md) to collect a real board revision, firmware policy, driver and independent recovery evidence. The worksheet is blocked. Review the ARM64 board separately. [Images](../distribution/README.md) remain QEMU-only. / 补齐真实板卡修订、固件策略、驱动与独立恢复证据。PC 样表仍阻塞，ARM64 板卡另行评审，镜像仅限 QEMU。 |
| P2 · WP-033A/B, WP-053A | Review authenticated evaluators, trusted time, publication withdrawal and a final sender-side authorization check. The [combined exercise](../tools/service_directory/selection.py) uses fictional inputs and cannot dispatch. / 评审评价方认证、可信时钟、发布撤销与发送端最后一次授权核验。联合实验使用虚构输入，不能派发。 |

See the [module map / 模块导航](MODULES.md) and [review procedure / 评审流程](README.md).
