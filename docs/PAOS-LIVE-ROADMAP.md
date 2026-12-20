# PAOS Live · v0.6–v1.0

[English](#en) · [简体中文](#zh) · [Roadmap / 路线图](../ROADMAP.md) · [Current priorities / 当前优先级](../management/CURRENT.md)

<a id="en"></a>

## English · PC Live development plan

### Batches 56–60 · Optional assistant image

Apply the [three delivery questions](../management/BATCHES.md) to the [ADR-036 experiment](../spec/adr/ADR-036-boot-task.md). These are acceptance targets. Record the tested image and actual outcomes in [PROGRESS](../PROGRESS.md).

- **User task.** [56](https://github.com/JayM0826/PAOS/issues/245) adds a separate confirmation after one of two fixed keyboard queries. [57](https://github.com/JayM0826/PAOS/issues/246) binds one result and its consumed grant to the enrolled group. Verify the saved recommendation without repeating the task.
- **Inside the image.** [58](https://github.com/JayM0826/PAOS/issues/247) runs the classification and accounting path against a fixed HTTPS fixture on Desktop loopback. [59](https://github.com/JayM0826/PAOS/issues/248) compares three live guest readings and checks the separate Micro firmware's receipt. The host injects USB input and observes the result.
- **Physical devices.** [60](https://github.com/JayM0826/PAOS/issues/249) targets QEMU. Stop Desktop after commit and recover from a host-backed, temporary state volume. Physical USB boot, host power loss and PC recovery remain `not_run`. The default offline candidate and its rescue checks stay separate.

**[Batches 31–35](../management/UI-31-35.md) · [GUI independence](../spec/adr/ADR-032-ui-independence.md).** Verify two distinct lifetimes. On the [PC Live USB](../distribution/pc/LIVE.md), replacing the UI must clear a pending confirmation and preserve the query service's launch count. In the [three-guest experiment](THREE-GUEST-DEMO.md), the Desktop service must retain one result across a panel change.

The [branch preflight](https://github.com/JayM0826/PAOS/actions/runs/50501583899) showed the latter sequence. After the panel exited, Edge measured its own memory. Server checked the fixed intent offline and used a deterministic threshold. Below 20% available means `LOW`. Exactly 20% or more means `NORMAL`. A new panel retrieved the same result. These diskless guests use direct kernel boot and a fixed serial relay with networking disabled. Verify the two headless guests, an open panel, a replacement client and abnormal termination separately. See [#206](https://github.com/JayM0826/PAOS/issues/206) for final main evidence. No release, hardware activation or later batch is authorized here.

**Scope for batches 21–25.** Build an x86_64 PC Live disk image and verify it on an emulated UEFI PC. Hardware testing is separate and remains `blocked / not_run`. These are acceptance criteria. Check [progress](../PROGRESS.md) and the [handover](../management/HANDOVER.md) for actual results.

**Review a specific build.** Start with the [candidate guide](../distribution/pc/LIVE.md). Match the `pc-live-x86_64` artifact to its source commit and expected raw image digest. Review [guest interaction and fallback](../distribution/pc/README.md) and [disk protection and rescue](../distribution/pc/READINESS.md). Repeat both architecture labs at the same revision. Record missing evidence separately for each check.

### 01 What the image must do

On an offline virtual PC, select PAOS from a virtual USB drive, cold-boot, check guest resources with the keyboard and shut down. The guest runs a system image PAOS assembles, boots and manages, with a Linux kernel and drivers from pinned sources. A host can build and emulate the image. The eventual physical target must boot it independently.

**Start from demonstrated behavior.** Batch 20 at [3198de3](https://github.com/JayM0826/PAOS/commit/3198de3c866cf924a1269a3e8451c1b7b76d1ecb) includes [serial inspection](V06-CONSOLE.md), [CPU intent classification](V06-INFERENCE.md) and [rated routing](V06-ROUTING.md). A classification does not read the requested data. The [Task Center](../applications/task-center/README.md) renders an offline HTML export. This plan adds a guest display, keyboard interaction and separate checks before reading live data.

| Milestone | Pass criteria | Separate verification needed |
| --- | --- | --- |
| USB emulation | UEFI cold-boots a virtual USB disk image with a local display and keyboard, without an optical drive or extra state disk | Physical media, controllers and PC firmware |
| Protection and recovery in emulation | No internal disk writes or fallback to internal state. Demonstrate a separate rescue path and record gaps for later PC testing | Physical controller independence, device identity and recovery under actual firmware |
| Interactive Live candidate | From the same image, navigate the guest home screen, query real guest data, verify denials and return to the console on failure | Physical boot, sustained use, broad compatibility and production security |

**Choosing the first PC.** Prefer an available dedicated test machine with 64-bit UEFI, onboard display output, usable USB ports, a wired keyboard and independently verifiable recovery. Rank candidates by recovery readiness and driver evidence. The [NUC11 sample record](../hardware/ports/nuc11-review.json) lacks a confirmed physical revision and firmware details. Start with generic emulation until a machine is selected. Make no support claim for the sample.

### 02 Versions and release criteria

| Version | Demonstrable result | Evidence required to advance |
| --- | --- | --- |
| v0.6 Alpha · Live candidate | Boot from virtual USB, inspect hardware, tasks and services, and find read-only pages using natural language. In-memory sessions reset on reboot by default | Image, manifest, emulated PC acceptance and existing x86_64 and AArch64 lab regressions. A separate test on a named PC is required before any claim of physical support |
| v0.7 Alpha · Daily trials | Save settings and tasks on dedicated external media. Support basic Ethernet, device status, file browsing, diagnostic export and offline use | Aim for at least one desktop and one laptop. Never substitute an internal disk for missing or faulty state media. Verify power-loss recovery, revocation and no duplicate execution of a request |
| v0.8 Alpha · Maintainable system | Offer optional installation on specified targets, reversible updates, backup and restore, session management, display and input support. Reuse the core on the first ARM64 board | Test installation on blank virtual disks and dedicated test disks first. Refuse writes to the wrong target. Recover the previous version and consistent user state after interrupted upgrades. Reproduce one harmless task on both hardware classes and record differences |
| v0.9 Beta → RC · Apps and models | Isolate app installation, removal, revocation and reinstallation. Open the SDK, service declarations and local model package interfaces. Verify two interchangeable AI harnesses and operation without a model | Independent clients with equal rights see the same directory. Verify software provenance, quotas, model switching, migration and recovery. Freeze applicable interfaces and list test coverage and failures |
| v1.0 · First stable release | Publish supported models, installation and recovery media, apps, developer tools, bilingual documentation and the maintenance period | Complete independent rebuilds and security review. Resolve all applicable acceptance blockers. Reproduce upgrades, rollback, export and recovery. Decide signing roots, licensing, branding, release authority and maintenance ownership |

**Track version numbers and product maturity separately.** Retain [G0–G7 and V0–V4](../ROADMAP.md) and [architecture sections 22, 30 and 40](../spec/en/PAOS-Architecture-v0.5-en.md). One PC cold boot provides partial G6 evidence. The V1 assistant device also requires two harnesses, Python installation and reinstallation, CTS on two Micro kernels, household sharing, online APIs and offline use. Publish v1.0 support item by item. V1 status and hardware certification require separate proof. All 118 full-system CTS cases and 10 language evaluations remain `not_run`. Map, run and document applicable cases individually.

#### How the four workstreams continue after batch 25

| Version | Operating system | Hardware and boot | Graphics and interaction | Intelligence |
| --- | --- | --- | --- | --- |
| v0.7 | Add external state volumes, migration, power-loss recovery, networking and offline diagnostics | Retest the first PC and cover a second form factor. Check Ethernet, keyboards, mice and common display modes | File browser, network settings, task history, Chinese input and diagnostic export | Expand independent evaluations. Check selection under memory and budget limits, durable receipts and revocation |
| v0.8 | Installer, account sessions, switchable system versions, backup, restore and Live rescue | Verify disk identity and automatic fallback. Repeat the task and independent recovery on an ARM64 board | Show target disk and consequences before installation, update progress, recovery steps and input options | Test the same declarations with different available models on both families. Enforce resource limits and allow manual fallback |
| v0.9 | Application identity, process isolation, package lifecycle, compatibility and SDK | Freeze the candidate compatibility list. Measure power and wake behavior, test offline and peripheral failures | Manage applications, permissions, models and services. Check accessibility | Two interchangeable harnesses, service publication checks, model package upgrades and rollback, offline regression |
| v1.0 | Pin release inputs, update channels and support windows. Verify data migration | Rebuild independently for each supported target. Rerun installation, power failure, rollback and rescue checks. Document limitations | Test first use, everyday tasks, fault recovery and bilingual help | Pin evaluation methods and model versions. Publish capabilities and limits. Recheck permissions, resource use and failure evidence |

**Sequencing.** Verify recovery on removable external storage before introducing optional installation. Prove local identity and isolation before allowing third-party services. Begin ARM64 board selection during v0.7 and use common task and recovery criteria. Break only the next version into detailed batches and adjust later work using the results. Cross-device collaboration, Micro and custom hardware remain long-term goals. See the [hardware plan](../hardware/README.md) for prerequisites.

### 03 Parallel work for batches 21–25

Agree on shared data, error behavior and acceptance examples first. Give each module its own files and use one integrator per batch. The OS and hardware tracks establish the emulated boot path. Graphics and intelligence work can start with controlled fixtures in batch 21. Verify both in the guest before accepting the integrated image.

| Batch · Main result | Operating system | Hardware and boot | Graphics and interaction | Intelligence core |
| --- | --- | --- | --- | --- |
| 21 · PC Live target | Separate lab and PC boot paths. Define in-memory state, read-only queries and shutdown | Rank test PCs, preserve firmware policy, check primary and recovery dependencies and produce an image skeleton | Define read-only status, task and service data plus keyboard navigation using fixtures | Reuse denial tests, check mismatched boot records and missing evidence, and align scoring fixtures |
| 22 · Virtual USB cold boot | Assemble the PC kernel, initramfs, minimal services and console. Remove the required virtual state disk | Build a USB disk image. Verify UEFI, virtual USB storage, display and keyboard | Use the guest display and keyboard for queries. Test a first graphical frame separately | Retain both headless lab targets, add guest probes for the existing precise operation and check input limits |
| 23 · PC protection and recovery | Test media failure, controlled shutdown and redacted diagnostics in emulation | Monitor a virtual internal disk, exercise rescue and prepare the physical readiness packet | Check guest console recovery and trial graphical keyboard input separately | Recompute scores from six results independently. Verify reselection after eligibility changes and refusal when no model qualifies |
| 24 · Native home screen | Provide a shared read-only view of state and restore console access after UI failure | Verify guest graphics, keyboard and optional mouse. Record resolution and missing drivers | Device overview, task details, services, back, refresh and shutdown. Full keyboard access and English and Chinese display | Expose built-in operation declarations through the local directory within visibility limits. Discovery grants no invocation rights |
| 25 · Integrated Live candidate | Produce a clean candidate image, manifest and fallback instructions. Isolate the virtual external state experiment | Rerun PC emulation against the final digest and both existing lab targets against the same source. Independently review recovery and disk protection | Select or type a question. After confirmation show real guest data, source and time. Keep manual navigation available | Check budgets, read-only queries, denials, receipts and replay. Test persistence separately. Default Live sessions retain no personal state |

#### Deliverables and stop conditions by batch

**21 · Define the PC target first.** One command should show read-only in-memory session status and missing hardware prerequisites. Deliver a reviewable target description, driver inventory, boot and recovery dependencies, state initialization tests and interface examples. Block physical testing for a mismatched model, a lab image, missing required components or overlapping primary and rescue paths. Record missing hardware and continue virtual USB work. Covers WP-060/061/062 and REQ-089–093.

**22 · Cold-boot the disk image.** Build twice in clean directories from identical locked inputs. Compare image and key file digests. Use UEFI, a USB controller and USB storage in emulation. Exclude direct kernel loading, virtual optical drives and preset boot entries. Reach the guest console offline with no internal or additional state disk. Demonstrate local display, keyboard queries and shutdown. Record the boot source. A serial transcript alone is insufficient. Covers G6 and WP-060/061.

**23 · Prove protection and recovery in emulation.** Repeat the boot with a monitored virtual internal disk. Record zero PAOS write requests, unchanged disk digest and boot order, and no internal mount or swap. With missing or damaged boot media, PAOS must never borrow an internal root filesystem or state. Log firmware fallback before PAOS starts separately. End PAOS write monitoring when the original OS takes over. Exercise rescue independently of the primary boot medium. Stop on unexplained writes, boot changes or failed recovery. Deliver the PC readiness packet with missing evidence and hardware tests marked `blocked / not_run`. Covers WP-062 and REQ-089–093.

**24 · Native guest interaction.** The guest graphics stack must render the screen. Navigate overview, tasks and services by keyboard. Refreshed values must agree with the underlying source. Restore local console access if the graphics process exits or a driver is missing. A host web page, static image or serial output alone fails graphical acceptance. Covers G1/G3/G5/G6 and WP-053A.

**25 · From question to evidence.** Use “Show memory usage” to demonstrate intent recognition, a suggested action, confirmation, permission checks and a real resource reading. For the same snapshot, both views must show identical IDs, timestamps and values. On independent refreshes, verify unchanged total memory, increasing timestamps and available memory between zero and the total. Keep manual queries available without a model. Low budget, revocation, timeout or unknown intent must prevent target access. Count model dispatches, target reads and quota deductions separately. On isolated virtual state media, verify one valid receipt per request across restarts, no duplicate deductions and refusal after revocation. Defer physical persistence to v0.7. Covers WP-011/012/033A/033B/053A/062 and applicable parts of REQ-094–105.

**Evidence boundaries for batch 25.** The PC demonstration uses one preset question, “Show memory usage”. Record the manual and confirmed views of the same sample. A separate diagnostic image tests automatic text fallback after a graphics fault. Default Live state stays in RAM and resets on reboot.

**Receipt recovery.** The [two experiments](../distribution/pc/RECEIPTS.md) share PAOS receipt test logic. Host SQLite tests cover interrupted transactions. The offline QEMU lab boots the kernel directly twice with one temporary FAT32 USB state volume and no primary disk. Require `evidence/state-lab.json` to show successful exits, one receipt with unchanged counts after replay and denial after revocation. This evidence cannot establish installation, persistent Live sessions, physical recovery or billing behavior. Missing evidence remains open.

### 04 USB boot design

**Why the PC needs a separate target.** The [existing boot lab](../distribution/qemu/boot.sh) covers x86_64 and AArch64, including direct kernel and optical boot. Its [initialization code](../distribution/qemu/init.sh) and [serial console](../distribution/qemu/console.sh) assume virtual devices such as `/dev/vda`. A separate PC build target shares PAOS identity, permissions, state, task, event and service protocols. Keep both architecture regression suites intact.

#### From firmware to the PAOS home screen

1. **Boot media.** The [PC profile](../hardware/targets/pc-live-x86_64.json) defines a raw GPT disk image with a FAT32 EFI system partition. The [image builder](../distribution/pc/build.sh) places GRUB at `\EFI\BOOT\BOOTX64.EFI` under the [UEFI removable media boot rules](https://uefi.org/specs/UEFI/2.11/03_Boot_Manager.html#removable-media-boot-behavior). Require the digest, component inventory and separate rescue evidence. Every boot component must satisfy the physical PC’s existing trust policy before hardware testing.
2. **Kernel and drivers.** Pin the Linux kernel source, configuration and dependencies. Cover UEFI display output, USB host controllers, storage, HID keyboards, a text terminal and shutdown first. Add target-specific graphics drivers, firmware and licenses. Build essential components into the kernel or ship them in the initial filesystem. Physical operation requires no Windows, Ubuntu, VM or network.
3. **Startup and services.** Enter PAOS `/init` via [Linux initramfs](https://docs.kernel.org/filesystems/ramfs-rootfs-initramfs.html). Separate read-only system files from writable memory. Cap memory for `/state`. Start minimal services and the local console before graphics and optional inference. Reuse account separation and local permission checks. Limit restart attempts after crashes and keep diagnosis and shutdown accessible.
4. **Local graphics.** Verify kernel display output and keyboard input first. Then evaluate Linux DRM/KMS, restricted input access and a lightweight native UI. Select a backend by time to first frame, memory, Chinese font licensing and input support. Share a read-only query interface between the console and home screen. Offer keyboard selection of preset English and Chinese questions. Support English typing first and plan a full Chinese input method for v0.7.
5. **Intelligent interaction.** Keep the small local CPU intent classifier. It can suggest only approved pages or operations. Use the actual local session to check model budget and target permissions separately, then recheck after confirmation. Never assemble shell commands in the UI or accept model output or test switches as authorization. Allow manual access without a model and flag stale data or unknown sources.

#### Verify recovery before attempting a boot

- **Media and internal disks.** v0.6 has no installer. Work only with disposable virtual disks during batches 21–25. Do not auto-mount the internal disk, enable its swap, write internal boot entries or permanently change the boot order. Never default to the first disk. This plan does not authorize writing a physical USB drive, changing firmware settings or rebooting a physical PC.
- **Two recovery paths.** Returning to the console after a graphics failure restores the session. Failure of the primary boot medium requires independent system rescue. Under [WP-062](../hardware/ports/README.md), document separate media, controllers, loaders and state dependencies for primary boot and rescue. Two USB drives on one controller cannot establish independence. Assess shared firmware and power risks separately.
- **Later physical acceptance.** `packet=matched` confirms consistent records only. Keep activation disabled in the offline tool. Require separate authorization for the machine and disposable medium. Verify model, board revision, Secure Boot trust without changing policy, media identity, readback against the image digest and independent recovery. Only then use the one-time boot menu. Require three consecutive offline cold boots, keyboard queries, clean shutdown, USB removal and return to the original OS. Compare boot settings and document internal disk protection and observation limits.
- **Traceable evidence.** For each trial, record the commit, image digest, device configuration, firmware policy, boot source, display and keyboard response, shutdown, recovery and failure reasons. Publish only non-sensitive model details and digests. A physical cold boot requires hands-on access or an authorized dedicated rig. A standard code runner cannot provide this evidence.

### 05 How the five intelligence tasks fit

Each batch includes one intelligence task. These share the local query, session and receipt protocols. Boot depends only on the minimal OS and hardware. The [intelligence proposal](../spec/adr/ADR-029-intelligence.md) remains subject to review. Record any gaps separately and withhold acceptance for incomplete features.

| Original proposal | Minimum deliverable this round | Follow-up |
| --- | --- | --- |
| 21 · Routing replay audit | Extend [existing denial and tampering tests](../distribution/qemu/test_console.py) with mismatched boot records, wrong architectures and missing inputs. Retain original passing samples | v0.7 evidence migration across versions and long-term audits |
| 22 · Precise routing on both architectures | Enable existing `precise` routing in both lab guests. Cover first boot, recovery, 96/97-byte limits and rejection. Handle prefix lengths consistently | v0.8 ARM64 hardware retest and more services |
| 23 · Scoring and reselection | Independently recompute scores from six raw results. Distinguish fixture values from measured scores. Verify reselection or denial when eligibility falls, a model disappears or budget runs out | v0.7 wider evaluation and resource stress tests. v0.9 versioned model packages |
| 24 · Declarations and directory | Declare each built-in operation’s minimum capabilities, cost, data scope and fallback. Test discovery, invocation, revocation and version changes | v0.9 third-party package identity, publication and compatibility |
| 25 · Budget and recovery | Make local quota accounting, denial reasons and receipts verifiable. Prevent duplicate deductions after retries or interruptions. Test persistence only on isolated state targets | v0.7 physical state recovery. Design external dispatch, live billing and cross-domain execution separately |

**Acceptance limits.** “Show memory usage” must report values from the PAOS guest in this lab. Compare manual and intelligent views using the same sample ID. Denied target access means zero target reads. Count any legitimate prior inference separately. A failed model budget check also means zero model dispatches. Replay after revocation must reveal no old results. The small rating set tests the mechanism only and cannot support a general intelligence rating.

### 06 Running four tracks in parallel

**Original allocation for batches 21–25.** The plan proposed 30% for the OS, 25% for hardware and boot emulation, 15% for graphics, 15% for intelligence and 15% for integration and independent verification. For batches 31–35, use the [current scope and budget](../management/UI-31-35.md). BatchRelay and continuous mode are off for this work.

#### One integrator and up to eight concurrent slots

| Slot | Responsibility and file ownership | First output |
| --- | --- | --- |
| 1 · Integration | Pin commits, manage shared interfaces, workspace inventory, cross-module edits, merges and handover | Shared read-only state and error examples, build parameters and verification commands |
| 2 · OS | PC startup, state and local services. Assign one writer per shared core file | In-memory sessions, local queries and safe exit after a fault |
| 3 · Hardware | PC target description, kernel, bootloader and media packaging | Driver coverage and primary media dependencies |
| 4 · Graphics | Native display, input, pages and accessibility | Bilingual keyboard navigation |
| 5 · Intelligence | Ratings, selection, declarations, quotas and receipts | Independently runnable acceptance cases |
| 6 · Testing as needed | Virtual USB, internal disk write monitoring, rescue and fault injection | Repeatable cold boot, recovery and negative tests |
| 7 · Support as needed | Pick ready tasks in compatibility research, measurement, bilingual documentation or test data | Compatibility matrix, demo records and risk updates |
| 8 · Independent review | Read-only checks of changes, permissions, emulation evidence and physical readiness gaps, fallback and final diff | Findings and re-review of fixes. No self-approval |

**Parallel work.** Follow the [three-tier session rules](../management/BATCHES.md). Use one fresh integration session per batch. Include reviewers and nested agents within the lower of the authorized limit and eight. Work from common contracts and verified evidence in isolated workspaces. Assign one writer per shared file. Only explicitly authorized, independent future modules may start early under BatchRelay v0.6. Recheck on the verified new base and retest before integration. Keep acceptance, review, merge and handover in batch order.

**Dependencies.** PC target and in-memory state → virtual USB → protection and recovery in emulation. Graphics moves from fixtures to live guest data. Intelligence starts with offline checks and adds permissions, quotas and receipts. Both converge in batches 24–25. A missing PC does not block this scope. Failed emulation or a missing demonstration remains an explicit gap.

**Resources and budget.** The external plan sets the limits. The estimate of 24 agent calls and two repair rounds applied to batches 21–25. Review limits at kickoff, midpoint and before merge. At the limit, reduce scope while preserving mandatory checks. Record unavailable token usage and development costs as unknown. The PC's local launch counter measures neither. Schedule compilation and emulation by available CPU, memory, disk and ready work. Partition caches by toolchain, lockfile, architecture and configuration. Assign one builder per input set. Use isolated directories and independent outputs for reproducibility checks. Automatically retry only safe, repeatable environment failures. Verify state before retrying disk writes, reboots or uncertain external operations.

#### Delivery record for each batch

1. **Kickoff.** Batch 21 incorporated the offline audit proposed after batch 20. Verify the applicable external mandate, exact main revision, CI and generated brief. Record scope, exclusions, budget and the demonstration. Align both READMEs, architecture decisions, CURRENT, HANDOVER, PROGRESS and [traceability](TRACEABILITY.md).
2. **Independent checks.** Run affected module tests first. On the final candidate, check Rust formatting, build, tests and Clippy, then Python checks for specifications, layout, pilot and handover. Include applicable independent image rebuilds, both lab architectures, PC emulation and fault injection. Review architecture, permissions, evidence and diffs under the [repository rules](../AGENTS.md). Recheck repairs. Report hardware results separately.
3. **Merge and handover.** Follow the [engineering process](../management/README.md) to verify the branch, PR, exact merged commit on main and its CI. Preserve tested commits, image digests and before-and-after comparisons. Label each result by environment (host, offline, emulated or physical) and outcome (demonstrated, partial or blocked). An authorized successor starts from verified main. Handover alone grants no authority.
4. **Efficiency.** Consistently track elapsed time, critical path, average and peak concurrency, time with at least two agents active, ready queue delays, compiler cache hits, test and CI waits, rework, peak CPU and peak memory. Compare similar work separately against batches 18–20. Report on-site waits separately. Prioritize time from commit to bootable image and from fault to diagnosis.

### 07 Schedule, risks and trade-offs

These estimates assume four parallel tracks. Re-estimate using the first complete build and boot measurements in batch 22. Hardware procurement, firmware trust, physical testing and approvals are separate. No physical test or release date is committed.

| Batch | Estimated time | What the user can see by the end |
| --- | --- | --- |
| 21 | 1–2 days | A reviewable PC target, working read-only query example and explicit first-boot blockers |
| 22 | 2–3 days | A virtual PC boots PAOS directly from a USB disk image, accepts keyboard queries and shuts down |
| 23 | 1–2 days | Virtual disk write evidence, rescue rehearsal and a readiness packet documenting the physical test gap |
| 24 | 2–4 days | PAOS displays status, tasks and services on its native home screen and falls back to the console on failure |
| 25 | 1–2 days | Manual and intelligent queries can be cross-checked in one image, with reviewable demo and failure evidence |

**Planning horizon.** Use 7–13 effective working days as an initial estimate for the emulated Live candidate. Revisit later milestones using measured results. Hardware testing needs its own schedule and authorization.

| Risk | Response | Delivery impact |
| --- | --- | --- |
| Unresolved Secure Boot trust or physical rescue | Record gaps in the readiness packet. Preserve firmware policy | Hardware testing remains blocked. Emulation can continue |
| Blank screen, lost keyboard or failed shutdown | Inspect bootloader, kernel, input and service logs separately | Missing any basic operation blocks PC boot acceptance |
| Unexpected writes or boot order change | Stop the affected trial. Preserve evidence and reproduce on disposable virtual disks | Block acceptance until fixed and retested |
| Graphics or inference process failure | Check the console and manual access. Repair and retest each component separately | First boot can pass independently. Interactive Alpha retains a gap |
| Excess image size, memory or boot time | Measure firmware to first frame and first frame to interaction, idle and peak memory and image size. Remove optional components as needed | Keep emulator baselines separate from later hardware measurements |

**Deferred.** Physical testing, a full desktop, internal disk installation, broad hardware support, large-model training, third-party stores, cross-device AI dispatch, and phone and microcontroller ports. First demonstrate the entire path from boot to safe shutdown in the emulated PC. Future devices share the protocols and select components to fit their capabilities.

---

<a id="zh"></a>

## 中文 · PC Live 研发计划

### 第 56–60 批 · 可选助理镜像

按[三个交付问题](../management/BATCHES.md)复核 [ADR-036 实验](../spec/adr/ADR-036-boot-task.md)。以下为验收目标，受测镜像与实际结论记入[进度记录](../PROGRESS.md)。

- **用户任务。** [第 56 批](https://github.com/JayM0826/PAOS/issues/245)在两条预设键盘查询之后增加单独确认。[第 57 批](https://github.com/JayM0826/PAOS/issues/246)把一次结果及已消耗的授权绑定到登记设备组。复查原推荐时不得重复执行。
- **镜像内功能。** [第 58 批](https://github.com/JayM0826/PAOS/issues/247)在桌面来宾中用回环 HTTPS 固定回复验证分类与记账。[第 59 批](https://github.com/JayM0826/PAOS/issues/248)比较三台来宾实时读数，核验独立 Micro 固件回执。宿主注入 USB 按键并观察结果。
- **具名实机。** [第 60 批](https://github.com/JayM0826/PAOS/issues/249)目标环境为 QEMU。提交后停止桌面来宾，使用宿主提供的临时状态卷恢复。实体 U 盘启动、宿主掉电和 PC 实机恢复均为 `not_run`。默认离线候选镜像及其救援检查单独验收。

**[第 31–35 批](../management/UI-31-35.md) · [图形界面独立](../spec/adr/ADR-032-ui-independence.md)。** 分开验证两种服务生命周期。在 [PC Live 启动盘](../distribution/pc/LIVE.md)上，替换界面须清除待确认请求，同时保留查询服务的调用计数。在[三机实验](THREE-GUEST-DEMO.md)中，Desktop 服务须在面板更换前后保留同一次任务的结果。

[分支预检](https://github.com/JayM0826/PAOS/actions/runs/50501583899)展示了三机流程。面板退出后，Edge 采集自身内存。Server 离线核对固定意图，再按确定性阈值分级。可用比例低于 20% 为 `LOW`，恰好 20% 或更高为 `NORMAL`。新面板取回同一结果。三个无盘来宾直接加载内核，禁用网络，只通过固定串口中继协作。两个无图形来宾单独运行、面板保持打开、客户端替换和异常退出分别验证。主线最终证据见 [#206](https://github.com/JayM0826/PAOS/issues/206)。本路线图不授权发行、实机激活或启动后续批次。

**第 21–25 批范围。** 构建 x86_64 PC Live 磁盘镜像，在 UEFI 虚拟电脑中验证。实机测试另行安排，保持 `blocked / not_run`。下文列出验收条件，实际结果见[研发进展](../PROGRESS.md)和[交接记录](../management/HANDOVER.md)。

**复核指定构建。** 从[候选镜像指南](../distribution/pc/LIVE.md)开始，核对 `pc-live-x86_64` 归档、受测提交与预期原始镜像摘要。检查[来宾交互与图形回退](../distribution/pc/README.md)、[内盘保护与救援](../distribution/pc/READINESS.md)。在同一源码修订上重跑双架构实验，逐项记录缺失的证据。

### 01 镜像要做到什么

在断网的虚拟电脑上选择 PAOS 虚拟 U 盘，冷启动后用键盘查看来宾资源并关机。来宾直接运行由 PAOS 自主组装、启动和管理的系统镜像，采用锁定来源的 Linux 内核与驱动。宿主可用于构建和仿真。后续目标实机须独立启动。

**从已有能力出发。** 第 20 批合并提交 [3198de3](https://github.com/JayM0826/PAOS/commit/3198de3c866cf924a1269a3e8451c1b7b76d1ecb)已有[串口查询](V06-CONSOLE.md)、[CPU 意图分类](V06-INFERENCE.md)和[按评分路由](V06-ROUTING.md)。分类本身不读取所问数据。[任务中心](../applications/task-center/README.md)展示离线导出的 HTML。本计划新增来宾本地显示、键盘交互与读取实时数据前的独立权限检查。

| 里程碑 | 什么算通过 | 什么仍需单列 |
| --- | --- | --- |
| USB 仿真 | UEFI 从虚拟 USB 磁盘文件冷启，本机式屏幕与键盘可用，不接光驱或额外状态盘 | 物理介质、控制器、实机固件 |
| 仿真保护与恢复 | 内盘零写入，状态不回退到内盘。演练单独救援路径，列出后续实机测试缺项 | 物理控制器独立性、设备身份及真实固件下的恢复 |
| 可交互的 Live 候选 | 用同一镜像进入来宾首页，查询来宾真实数据，验证越权拒绝和故障回到控制台 | 实机启动、长期使用、广泛兼容与生产安全 |

**首台选型。** 优先现有可专用的测试机，带 64 位 UEFI、板载显示输出、可用 USB 口、有线键盘和可独立验证的恢复路径。优先级由恢复条件和驱动证据决定。仓库的 [NUC11 样表](../hardware/ports/nuc11-review.json)尚无实物修订版或固件确认。机型未定时先做通用仿真目标，禁止宣称该样机受支持。

### 02 版本与发布条件

| 版本 | 可演示的成果 | 进入下一阶段前的证据 |
| --- | --- | --- |
| v0.6 Alpha · Live 候选 | 从虚拟 U 盘启动，查看硬件、任务和服务，用自然语言定位只读页面。内存会话默认重启即清空 | 镜像、清单、PC 仿真验收和原有 x86_64 与 AArch64 实验回归。宣称支持实机前必须另行完成具名 PC 实测 |
| v0.7 Alpha · 日常试用 | 在专用外置介质保存设置与任务。支持基础以太网、设备状态、文件浏览、诊断导出和离线模式 | 建议至少覆盖一台台式机和一台笔记本。状态盘丢失或出错时不选内盘替代。验证断电恢复、撤权、同一请求不重复执行 |
| v0.8 Alpha · 可维护系统 | 为明确目标提供可选安装、可回滚更新、备份恢复、会话管理、显示与输入适配。首块 ARM64 板卡复用共同核心 | 安装先在空白虚拟盘和专用测试盘验证。选错目标拒绝写入。升级中断回旧版，用户状态一致。两类实机复现同一无害任务，分别记录差异 |
| v0.9 Beta → RC · 应用与模型 | 隔离应用安装、卸载、撤权与重装。开放 SDK、服务声明和本地模型包接口。验证两种可替换智能执行框架及无模型降级 | 独立客户端按同一权限查看相同目录。验证软件来源、配额、模型切换、数据迁移与恢复。冻结适用接口，列清测试范围和未通过项 |
| v1.0 · 首个稳定发行版 | 明确支持机型、安装介质、恢复介质、应用与开发工具、双语文档及维护周期 | 独立复建与安全评审完成，适用验收无未解决阻断，升级、回滚、导出和故障恢复可复现。签名根、许可证、品牌、发布及维护责任均有明确决定 |

**版本号和产品成熟度分开。** 保留 [G0–G7 与 V0–V4](../ROADMAP.md) 及[架构规范第 22、30、40 章](../spec/zh/PAOS-Architecture-v0.5-zh.md)。单机冷启动只增加 G6 的一部分证据。V1 助理机还有双 Harness、Python 安装与重装、双 Micro 内核 CTS、家庭共享、在线 API 与离线体验等条件。v1.0 的支持范围要逐项公布，不自动授予 V1 或硬件认证。当前仓库仍将 118 项完整系统 CTS 及 10 项语言评估标为 `not_run`。新工作逐项映射、执行和留证。

#### 第 25 批后，四条线各自接什么

| 版本 | 操作系统本体 | 硬件与启动 | 图形与交互 | 智能核心 |
| --- | --- | --- | --- | --- |
| v0.7 | 独立外置状态卷、迁移和断电恢复。增加网络服务与离线诊断 | 复测首台 PC，再覆盖另一类机型。验证以太网、键盘、鼠标与常用显示模式 | 文件浏览、网络设置、任务历史、中文输入和诊断导出 | 扩充独立评测集。根据能力、内存和预算重选，实测持久回执与撤权 |
| v0.8 | 安装器、账户会话、可切换系统版本、备份恢复。保留 Live 救援 | 核对目标盘身份，验证启动失败自动回退。ARM64 板卡复跑同一任务和独立恢复 | 安装预览、明确目标与影响、升级进度、恢复向导和输入适配 | 在两类硬件上验证同一声明与不同可用模型，限制资源并提供手动降级 |
| v0.9 | 应用身份、进程隔离、包生命周期、版本兼容和 SDK | 冻结候选兼容清单，量测功耗、唤醒、离线及外设异常 | 应用管理、权限查看与撤销、模型和服务管理、辅助功能 | 两种可替换执行框架，服务发布校验、模型包更新与回退、离线回归 |
| v1.0 | 固定发布输入、更新渠道和维护窗口，验证旧版数据迁移 | 逐机型独立复建，重跑安装、断电、回退、救援及已知限制 | 覆盖首次使用、日常任务、故障恢复和双语帮助 | 固定评测方法和模型版本。公开能力与限制，复核权限、资源和失败证据 |

**扩展顺序。** 先在可拔出的外置介质上验证数据恢复，再放开可选安装。先证明本地身份和隔离，再开放第三方服务。ARM64 板卡的选型可在 v0.7 提前开展，移植沿用同一套任务与恢复标准。每次只把下一个版本拆到批次，按实际结果调整后续范围。跨设备协同、Micro 与自有硬件保留在长期路线中，前置条件见[硬件计划](../hardware/README.md)。

### 03 第 21–25 批并行任务板

先约定共享数据、错误处理和验收样例，分开写入，每批由一名集成人负责。系统与硬件两线打通仿真启动路径。图形和智能两线可从第 21 批起用受控样例开发，集成镜像验收前必须在来宾中联测。

| 批次 · 主成果 | 操作系统本体 | 硬件与启动 | 图形与交互 | 智能核心 |
| --- | --- | --- | --- | --- |
| 21 · PC Live 目标 | 分离实验与 PC 启动入口，建立内存状态、只读查询和关机流程 | 明确测试机优先顺序、保留固件策略、核对主介质与恢复依赖，生成镜像骨架 | 定义状态、任务、服务的只读数据结构及键盘导航，先用固定样例 | 复用现有拒绝测试，补启动记录错配与证据缺失检查，统一评分样例 |
| 22 · 虚拟 USB 冷启 | 组装 PC 内核、initramfs、最小服务和本地控制台，去掉必需的虚拟状态盘 | 生成 USB 磁盘文件，验证 UEFI、虚拟 USB 存储、显示与键盘 | 来宾本地屏幕可见，键盘执行查询。图形首帧独立试验 | 保留双架构无头实验，接入已有精确操作的来宾探针，验证输入边界 |
| 23 · PC 仿真保护与恢复 | 在仿真中测试介质故障、受控关机与脱敏诊断 | 监测模拟内盘、演练救援并准备实机准入材料 | 检查来宾控制台恢复，单独验证图形键盘操作 | 独立复算六题评分，模拟资格变化，验证重选与无合格模型时拒绝 |
| 24 · 原生图形首页 | 输出统一只读状态，界面异常可重新进入控制台 | 验证来宾图形、键盘和可选鼠标，记录分辨率与缺失驱动 | 设备概览、任务详情、服务列表、返回、刷新和关机。中英显示，键盘可全程操作 | 将内置服务操作声明接入本地目录，按可见范围查询。发现服务不授予调用权 |
| 25 · 集成 Live 候选 | 干净构建候选镜像、清单与回退说明。另设隔离的虚拟外置状态实验 | 对最终摘要重跑 PC 仿真，同一源码重跑现有双架构实验。独立复核恢复和原盘保护 | 在首页输入或选择问题，确认后显示来宾真实数据、来源和时间，保留手动导航 | 预算预检、只读查询、拒绝、回执与重放。持久化另测，默认 Live 仍不保存个人状态 |

#### 每一批的交付与停线条件

**21 · 先定义 PC 目标。** 让操作者用同一命令查看内存会话的只读状态和缺失的硬件条件。交付可复核的目标描述、驱动清单、启动与恢复关系、内存状态初始化测试和接口样例。错误机型、实验镜像、缺失必需组件、主救援路径重叠时不能进入实机步骤。没有可用实机时记录缺项，不妨碍虚拟 USB 开发。对应 WP-060/061/062、REQ-089–093。

**22 · 从磁盘镜像冷启。** 两个干净目录用相同锁定输入构建，比较镜像和关键文件摘要。仿真采用 UEFI 固件、USB 控制器和 USB 存储，不用直传内核、虚拟光驱或预置启动项。无网、无内盘、无额外状态盘时进入来宾控制台，演示本地显示、键盘查询和关机。记录启动来源，只有串口日志不能通过。对应 G6、WP-060/061。

**23 · 在仿真中验证保护与恢复。** 加入可监测写入的模拟内盘复测。记录 PAOS 写请求为零、内盘摘要及启动顺序不变，内盘未挂载也未启用其交换分区。主介质缺失或损坏时，PAOS 不得借用内盘的根文件系统或状态。固件在 PAOS 执行前回退原系统的情况单独记录，原系统接管后的写入不计入 PAOS 监测。脱离主启动介质演练独立救援。出现不明写入、启动配置变化或恢复失败时停止。交付实机准入材料，列明缺失证据，实机保持 `blocked / not_run`。对应 WP-062、REQ-089–093。

**24 · 真实交互。** 屏幕显示来自访客图形栈。按键能在概览、任务与服务间导航，刷新后与同一数据源一致。图形进程中止或驱动缺失时仍可回到本地控制台。只有主机网页、静态图片或串口输出时图形验收不通过。对应 G1/G3/G5/G6、WP-053A。

**25 · 从提问到证据。** 用“查看内存用量”演示意图识别、显示建议、用户确认、检查权限、读取实际资源数据。对照手动页面，同一快照的标识、时间和数值应一致。独立刷新时检查总量、时间递增和可用量范围。无模型时手动查询仍可用。低预算、撤权、超时或未知意图不得触发目标访问。对模型派发数、目标读取数和扣额分别计数。使用隔离的虚拟状态介质验证同一请求跨重启只生成一份有效回执、额度不重复扣减、撤权后拒绝。实机持久化列入 v0.7。对应 WP-011/012/033A/033B/053A/062、REQ-094–105 中适用部分。

**第 25 批证据边界。** PC 演示采用“查看内存用量”这一个预设问题，需记录手动入口和确认后入口显示的同一快照。图形故障后自动回退到文本的测试使用单独的诊断镜像。默认 Live 会话仅在内存中保存状态，重启后清空。

**回执恢复。** [两项实验](../distribution/pc/RECEIPTS.md)复用 PAOS 回执测试逻辑。主机 SQLite 测试覆盖事务中断。独立离线 QEMU 实验不挂接主盘，两次直接引导内核，复用同一临时 FAT32 虚拟 U 盘状态卷。要求 `evidence/state-lab.json` 记录两次正常退出、重放后仍只有一份回执且计数不变、撤权后拒绝访问。该证据无法证明安装、Live 会话持久化、实机恢复或计费行为。缺失的证据仍待补齐。

### 04 U 盘启动方案

**为什么要单独做 PC 版。** [现有启动实验](../distribution/qemu/boot.sh)覆盖 x86_64 和 AArch64，支持直启和光盘等实验路径。[初始化代码](../distribution/qemu/init.sh)和[串口控制台](../distribution/qemu/console.sh)按虚拟环境设计，包含 `/dev/vda` 等约定。PC 路径单列构建目标，继续共享 PAOS 的身份、权限、状态、任务、事件和服务协议。保留现有双架构回归，避免为了实机改坏实验环境。

#### 从固件到 PAOS 首页

1. **启动介质。** [PC 目标配置](../hardware/targets/pc-live-x86_64.json)定义带 FAT32 EFI 系统分区的原始 GPT 磁盘镜像。[构建脚本](../distribution/pc/build.sh)按 [UEFI 可移动介质引导规则](https://uefi.org/specs/UEFI/2.11/03_Boot_Manager.html#removable-media-boot-behavior)将 GRUB 放在 `\EFI\BOOT\BOOTX64.EFI`。验收须提供摘要、组件清单及单独的救援证据。实机测试前，每个启动组件都要满足目标机现有信任策略。
2. **内核与驱动。** 固定 Linux 内核来源、配置与依赖。先覆盖 UEFI 画面、USB 主控、存储、HID 键盘、文本终端和关机。按目标补充对应的显示驱动、固件与许可。启动必需组件内建或随初始文件系统交付。实机不依赖 Windows、Ubuntu、虚拟机或网络。
3. **启动与服务。** 按 [Linux initramfs 机制](https://docs.kernel.org/filesystems/ramfs-rootfs-initramfs.html)进入 PAOS 的 `/init`。只读系统内容与可写内存分开。为 `/state` 设置内存上限，先启动最小系统服务和本地控制台，再启动图形和可选推理服务。复用分账户与本地权限检查。服务崩溃时限制重试，可查看故障并关机。
4. **本地图形。** 先验证内核显示输出和键盘，再试用 Linux DRM/KMS 显示接口、受限输入和轻量原生界面。按首帧耗时、内存、中文字体许可和输入支持选定后端。控制台与首页共享只读查询接口。预置中英文问题支持键盘选择，文本输入先覆盖英文，完整中文输入法排入 v0.7。
5. **智能交互。** 继续使用小型本地 CPU 意图识别。它只提出允许列表内的页面或操作建议。系统用真实本地会话分别核验模型预算和目标操作权限，确认后再次校验。界面不拼接命令，不把模型返回值或测试开关当成授权。无模型可以手动查看，未知来源或过期数据必须可辨。

#### 先验证能回去，再验证能进来

- **介质与原盘。** v0.6 不含安装器。第 21–25 批只在可丢弃的虚拟磁盘上测试。不得自动挂载内盘、启用内盘交换分区、写内置引导项或永久更改启动顺序。严禁默认选择第一块磁盘。本计划不授权写入实体 U 盘、更改固件设置或重启实机。
- **两条恢复路径。** 图形失效回控制台属于会话降级。主介质失效时还要能用独立系统救援。按照 [WP-062](../hardware/ports/README.md)，主启动与救援分别记录介质、控制器、加载程序和状态依赖，四类依赖都要分离。两只 U 盘插在同一控制器上不足以证明独立。另查共有固件和电源风险。
- **后续实机验收。** `packet=matched` 只表明材料一致，离线工具仍须拒绝激活。设备与可覆盖介质须另获授权。确认机型、主板修订版、现有安全启动策略的信任链、介质身份、写入后回读摘要及独立救援，不改动安全策略。条件具备后才使用一次性启动菜单。要求连续三次断网冷启、键盘查询、正常关机、拔盘后返回原系统。比较启动配置，记录内盘保护证据与观测限制。
- **证据可追溯。** 对每次试验记录代码提交、镜像摘要、设备配置、固件策略、启动来源、显示和按键反馈、关机、恢复及失败原因。公开报告只留非敏感型号与摘要。真实冷启需要现场设备操作或已授权的专用台架，普通代码运行器无法替代。

### 05 原定五个智能任务怎么保留

每批保留一项智能任务，共用本地查询、会话和回执协议。启动只依赖最小系统和硬件。[智能架构提案](../spec/adr/ADR-029-intelligence.md#zh)仍须评审。智能专项缺口单列，未完成的功能不通过验收。

| 原提议 | 本轮要完成的最小切片 | 后续深化 |
| --- | --- | --- |
| 21 · 路由回放审计 | 在[已有拒绝与篡改用例](../distribution/qemu/test_console.py)上增加启动记录、架构错配和输入缺失反例。保留原始成功样本 | v0.7 跨版本证据迁移与长时间审计 |
| 22 · 双架构精确路由 | 将已有 `precise` 路由接入两种架构实验来宾，覆盖首启、恢复、96/97 字节边界和拒绝。统一前缀长度处理 | v0.8 ARM64 实机复验，扩展到更多服务 |
| 23 · 评分和重选 | 独立复算六题原始结果，区分测试样例分值与实际得分。资格下降、模型缺失或超额时验证重选或拒绝 | v0.7 扩展评测集与资源压力试验，v0.9 引入版本化模型包 |
| 24 · 声明和目录 | 内置服务逐操作声明最低能力、成本、数据范围与降级方式。测试发现、调用、撤权与版本变更 | v0.9 验证第三方包身份、发布和兼容性 |
| 25 · 预算与恢复 | 本地逻辑额度、拒绝原因和回执可复核。重试与中断不重复扣减，持久化仅在隔离状态目标测试 | v0.7 实机状态恢复。外部派发、真实计费与跨域执行另行设计 |

**验收边界。** “查看内存用量”应读出当前 PAOS 来宾系统的值。手动入口和智能入口比较同一采样标识。目标拒绝时应为零次目标读取，已发生的合法模型推理单独计量。模型预算预检失败时还要求零次模型派发。撤权后重放不得泄露旧结果。现有小样本评级只用于验证机制，不能据此发布通用智能等级。

### 06 怎么让四条线同时推进

**第 21–25 批原工时分配。** 计划建议本体 30%、硬件与启动仿真 25%、图形 15%、智能 15%、集成和独立验证 15%。第 31–35 批以[本轮范围与预算](../management/UI-31-35.md)为准，停用 BatchRelay 和持续模式。

#### 一个集成入口，最多八个并行名额

| 名额 | 职责与写入边界 | 首轮产出 |
| --- | --- | --- |
| 1 · 集成 | 固定提交、共享接口、工作区清单、跨模块改动、合并与交接 | 四线共用的只读状态与错误样例、构建参数及验证命令 |
| 2 · 本体 | PC 启动环境、状态和本地服务。核心共享文件逐项分配唯一写入人 | 内存会话、本机查询、故障退出 |
| 3 · 硬件 | PC 目标描述、内核、引导与介质打包 | 驱动覆盖表和主介质依赖说明 |
| 4 · 图形 | 原生显示、输入、页面及可访问性 | 可用键盘走通的双语导航 |
| 5 · 智能 | 评级、选择、声明、额度与回执 | 可独立运行的验收用例 |
| 6 · 按需测试 | 虚拟 USB、模拟内盘监测、救援与失败注入 | 可复跑的冷启、恢复及负向证据 |
| 7 · 按需支援 | 适配调查、性能测量、双语文档或测试数据，按就绪任务填补 | 兼容性矩阵、演示记录与风险变化 |
| 8 · 独立审核 | 只读检查变更、权限、仿真证据和实机准入缺项、回退流程和最终差异 | 逐项结论与修复复审，不自审自批 |

**并行方法。** 按[三层会话规则](../management/BATCHES.md)每批新开一个集成会话。含审核与嵌套任务在内，并发不超过八名或更低的授权上限。各独立工作区共享冻结契约与已核实证据，共享文件指定唯一写入人。使用 BatchRelay v0.6 时，仅可提前开发获明确授权且独立的后续模块。正式集成前在核实后的新基线上核对并复测，逐批验收、审核、合并和交接。

**依赖关系。** PC 目标与内存状态 → 虚拟 USB → 仿真保护与恢复。图形先用固定样例，再接来宾实时数据。智能先跑离线用例，再接权限、额度和回执。两者在第 24–25 批汇合。本轮不因缺少实机而停工。仿真失败或缺失演示仍须明确列为缺口。

**资源和预算。** 实际限额以外部计划为准。每批 24 次 Agent 调用和两轮修复是第 21–25 批的估算。立项、中点和合并前复核限额。额度耗尽时缩减增量范围，必要检查不减。无法取得的令牌用量与研发费用记为未知，PC 的本地调用次数无法衡量这两项。编译和仿真按 CPU、内存余量、磁盘和可运行任务调度。缓存按工具链、锁文件、架构和配置区分。相同输入只安排一名构建者，复建证明使用隔离目录与独立产物。自动重试仅限可安全重放的环境故障，写盘、重启和不确定的外部操作必须先核对状态。

#### 每批交付记录

1. **立项。** 第 20 批后提出的离线审计已并入第 21 批。核验本轮外部授权、主线精确提交、CI 和生成简报。记录范围、排除项、预算与演示。同步双语 README、架构决策、CURRENT、HANDOVER、PROGRESS 和[验收映射](TRACEABILITY.md)。
2. **独立检查。** 模块先跑受影响的测试，最终候选执行 Rust 格式、构建、测试、Clippy，Python 规范、布局、试点和交接校验，适用镜像双构建、双架构回归、PC 仿真及故障注入。依照[仓库规则](../AGENTS.md)复核架构、权限、证据和差异，处理返修。硬件结果单独列示。
3. **合并与交接。** 按[研发管理流程](../management/README.md)核对分支、PR、合并后的主线精确提交与 CI。保留受测提交、镜像摘要和前后对照。每项注明宿主、离线、仿真或实机，并写清已演示、部分完成或阻塞。获授权的新批次从核验过的主线接手，交接记录本身不授予权限。
4. **效率。** 同口径记录批次总时间、关键路径、平均与峰值并发、至少两人重叠时间、就绪队列等待、编译缓存命中、测试与 CI 等待、返修以及 CPU 和内存峰值。与第 18–20 批对照，按同类任务分开比较。现场等待单列。优先降低从提交到可启动镜像、从故障到定位的用时。

### 07 排期、风险和取舍

以下为四线并行的初步工时估算。第 22 批使用首次完整构建和启动数据重新估算。设备准备、固件信任、实测及审批等待另计。实机测试与发行日期均未承诺。

| 批次 | 预计用时 | 到这一批结束，用户能看到什么 |
| --- | --- | --- |
| 21 | 1–2 天 | 可核对的 PC 目标、可运行的只读查询样例，以及明确列出的首启阻塞 |
| 22 | 2–3 天 | 虚拟电脑直接从 USB 磁盘文件进入 PAOS，用键盘查看状态并关机 |
| 23 | 1–2 天 | 模拟内盘写入证据、救援演练及列明实机缺项的准入材料 |
| 24 | 2–4 天 | PAOS 自己的图形首页可查看状态、任务和服务。故障时退回控制台 |
| 25 | 1–2 天 | 同一启动镜像里手动和智能查询可交叉验证，完整演示与失败证据可复查 |

**排期范围。** 仿真 Live 候选按 7–13 个有效工作日初估。后续版本按实测结果滚动排期。实机测试另行安排与授权。

| 风险 | 怎么处理 | 对交付的影响 |
| --- | --- | --- |
| 安全启动信任或实机独立救援未核实 | 在准入材料列明缺项，保持现有固件策略 | 实机保持阻塞，仿真可以继续 |
| 黑屏、键盘无响应或关机失败 | 分阶段检查引导器、内核、输入与服务日志 | 缺任一基础操作，PC 启动验收不通过 |
| 内盘非预期写入或启动顺序被改动 | 停止相关试验，保留证据，在可丢弃虚拟盘重现 | 修复并复测前不通过验收 |
| 图形或推理进程异常 | 验证控制台和手动操作，分别修复与复测 | 首启可独立验收，交互 Alpha 保留缺口 |
| 镜像体积、内存或启动时间超预期 | 分段测量固件到首屏、首屏到可操作、空闲和峰值内存、镜像大小。按需移走非必需组件 | 仿真基线与后续硬件实测分列 |

**本轮暂缓。** 实机测试、全功能桌面、内盘安装、普遍机型支持、大模型训练、第三方商店、跨设备智能派发以及手机和微控制器移植。先在仿真 PC 中演示从启动到操作再到安全退出的完整流程。后续设备共享统一协议，按能力裁剪。
