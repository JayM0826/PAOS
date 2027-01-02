![PAOS](assets/brand/paos.png)

# PAOS · Personal Agent Operating System

**An AI-native operating system designed to boot directly on a range of hardware**

[简体中文](README.zh-CN.md) · [Project site](https://paos-project.wenzaiyin.chatgpt.site/) · [Technical brief](docs/PAOS-BRIEF.md) · [Discussions](https://github.com/JayM0826/PAOS/discussions)

**One system. Many devices. Shared intelligence.** Our goal is for computers, edge nodes and microcontrollers to boot independently and share capabilities with your permission. Full, Edge and Micro are configurable profiles. The graphical interface is separate from Core. PAOS favors online models, with optional local inference on capable hardware.

**v0.8 Alpha · Developer preview**　Explore in QEMU. Physical PC compatibility, whole-disk power-loss recovery and production security remain unverified.

## Boot the Full native desktop

The guest draws its own screen and reads a USB keyboard. Press **G** to grant the selected app five minutes of read access, **R** to run it and **V** to revoke. Switch between the resource monitor and process count with **1** and **2**. The default RAM session works without a command bridge, network or writable disk.

![Full desktop in QEMU after an authorized reading](assets/paos-full-450.png)

[Clean setup](distribution/preview/CLEAN.md) · [Launch](distribution/preview/START.md) · [Evidence and limits](management/PLAN-441-450.md). Private x86-64 UEFI candidate, tested in QEMU. The operator console below is a separate mode of the same image.

### Launch the private Full preview

[DP1 RC1 guide](management/DP1-DRAFT.md) · [Verification and release status](management/PLAN-456.md). Private candidate only. No public download yet.

[Isolated Debian validation and source inventory](management/PLAN-455.md) document the offline QEMU test and remaining release checks.

[Archive acceptance](management/PLAN-454.md) checks the current file set, headless boot and project creation with a fresh Linux home directory. Public distribution remains pending.

After [checking the archive and prerequisites](distribution/preview/START.md), double-click **Start.cmd** on Windows (Python launcher, Tk and prepared WSL). On graphical Linux run `python3 -IB sdk/launch453.py`. The Windows toolbar navigates the guest. Authorize with a separate keypress. RAM changes disappear at shutdown.

Install the offline SDK and examples outside the bundle with `python -IB sdk/install453.py DEST`. Use a fresh destination. Building requires Rust and a Wasm target. No repository checkout required.

### Chinese tasks in the Full preview

In the Windows viewer, enter **查看内存和进程** and click **预览计划**. On a USB keyboard press **T**, type `neicun he jincheng` and press Enter. Review the two reads in the guest. Press **Y** to approve once or **Esc** to cancel. The offline vocabulary is limited to supported queries.

![Guest memory and process reports](assets/paos-chinese-452.png)

### Ask PAOS inside the guest

Press **T**, type `memory and processes`, and press **Enter**. Check the two proposed reads. Press **Y** once to run both, or **Esc** to cancel. The guest discovers installed tools and uses the SDK's offline rules. The Windows viewer forwards only supported keys. Use English letters and spaces (48 characters maximum) and check the displayed goal before confirming. No model or network is needed.

[Guest acceptance](management/PLAN-451.md) · [Result screenshot](assets/paos-task-451.png)

## Plan a task from the desktop or CLI

Try `plan Count processes and show memory` after installing the process probe and monitor. Review the selected tools and run one authorized step at a time with `next`. Both interfaces use the same controller. The graphical console runs on the operator computer. The applications run inside Full.

The default bilingual rules work offline. In a separate host-assisted online trial, Qwen3.7-Plus selected memory for one public question. The guest ran the installed monitor and retained the report across reboot. This trial covers one fixed intent.

[Start](distribution/preview/START.md) · [Online controls](distribution/inference/PREVIEW_PLAN.md) · [Evidence](management/PLAN-431-440.md)

## Explore system resources in one Full VM

Run `tools` to inspect installed capabilities. Grant one application access to a single document or an aggregate view of processes, network interfaces, block devices or write events. Use `call` to exercise a delegated tool, then revoke access and reboot. This offline preview uses an operator to request delegation. It has no external network connection or model planner.

[Try the console](distribution/preview/START.md) · [Probe source](examples/developer430/main.rs) · [421–450 roadmap](management/PLAN-421-450.md)

## Build an app outside PAOS · Developer Preview 1 candidate

Install two Rust applications in the same Full x86-64 VM. Let the inspector read a synthetic document collection, modify its task rule and roll back. Or grant the monitor access to guest CPU, available memory and disk readings. Reboot to compare snapshots. Reports survive, permissions expire with the session.

[Start here](distribution/preview/START.md) · [SDK](sdk/preview/README.md) · [App sources](examples/developer420/README.md) · [Build and verify](management/PLAN-411-420.md) · [Evidence](https://github.com/JayM0826/PAOS/issues/503)

This is an offline **source preview**. The unsigned QEMU bundle is private. The separate application disk and Wasm processes support scoped snapshots. The AI role exercises explicit delegation with no live model. No native Linux binaries, GUI toolkit or physical PC support is claimed.

### Observe a document while the console is idle · Batches 401–410

In the [Full console](distribution/unified/AGENT_CLI.md#schedule-a-timed-observation--设定定时观测), schedule a watch and leave the keyboard alone. While the service runs, it records the time, document version and byte count. Pause and resume the watch, or stop its timer and reopen the same volume to check that it stayed stopped.

Each watch holds up to 16 observations. Sampling grants no access, runs no model and starts no task. This preview covers [bounded local observation](management/PLAN-401-410.md). Sustained autonomous operation remains unverified.

### Remember a file watch · Batches 391–400

[Try the Full console](distribution/unified/AGENT_CLI.md#remember-a-file-watch--记住文件观察规则). Ask PAOS to remember a survey for one document. An edit creates a preview. With a separate one-time trigger, it can sample available memory. After another edit, compare the proposed steps with the saved goal before approving a revision.

Preferences survive restart. Triggers expire with the session. [Model suggestions](distribution/inference/REPLAN.md) stay separate from execution. [Scope and recovery](management/PLAN-391-400.md).

### Resume a task after an edit · Batches 381–390

[Try a survey](distribution/unified/AGENT_CLI.md#replan-after-an-edit--编辑后重新规划). Sample memory, measure a document and change it before protection. The old inspection stays in history. Review the new revision and supply fresh grants. After reboot, the service can finish without sampling memory twice.

The [external reviewer](sdk/replan/README.md) suggests the next command without granting access. The Full console also reports thread, network interface and block device counts. [Scope and verification](management/PLAN-381-390.md).

### Review a model proposal before it runs · Batches 371–380

[Try the Full console](distribution/unified/AGENT_CLI.md#review-a-plan--审核计划) with `plan ask alpha note How many bytes are in this document?`. The console shows which tools apply to the current revision. The operator brings back a label, checks the action and supplies a matching grant. Cancel before execution or inspect the task receipt after restart.

The [online adapter](distribution/inference/PLAN.md) sends only a fixed public question under explicit approval. The guest stays offline. The [standalone Python example](sdk/plans/README.md) previews commands for review. [Scope and A2 criteria](management/PLAN-371-380.md).

### Let an agent measure one document · Batches 361–370

[Start in the Full console](distribution/unified/AGENT_CLI.md#discover-and-delegate--发现与授权). Save a short document, discover its version and let `alpha` measure it. Revoke the remaining uses and restart. The next call should be denied, while the first receipt still shows the byte count.

Developers can [select a resource outside the checkout](sdk/resources/README.md) with Python alone. The operator reviews the command. The registry covers three built-in operations. Edge and Micro have separate [boot checks](distribution/unified/profile_smoke.py). [Roadmap to 450](management/PLAN-361-450.md).

### Delegate a goal to a resident agent · Batches 351–360

In the [Full domain console](distribution/unified/AGENT_CLI.md#resident-goals--常驻服务目标), create a test document named `note` and try `goal submit alpha survey note`. A local rule planner works out three steps for `alpha` — sample available memory, measure the document and protect that revision against edits within the service. Submission only previews the plan. The operator supplies grants with `goal start`, then a background worker checks each step and records its result.

The service remembers progress across restarts. The queue lives in memory. After reboot, check the receipts and explicitly start the remaining steps with valid grants. An uncertain step blocks further execution. The three goals (`audit`, `guard`, `survey`) work offline without a model call.

The [351–400 roadmap](management/PLAN-351-400.md) puts planning, delegated resource access and recovery at the center of development. Evaluate the six AI roles against observable behavior on the A0–A5 scale. [Design and limits](spec/adr/ADR-064-resident-goals.md) · [Test records](PROGRESS.md)

### Build an app outside the PAOS checkout

Copy the [single-file SDK](sdk/apps/paos_app.py) to an empty directory. With Python 3.11+ you can build and inspect an API 1 package offline.

~~~sh
python paos_app.py build org.demo.stat 1 file.inspect --program "value 2 *" -o app.json
python paos_app.py inspect app.json
~~~

In the Full preview an operator can install a reviewed package and authorize a single read. The app receives one integer, such as the size of a selected document. Core checks the read. The restricted WebAssembly interpreter computes the app result. [SDK tutorial](sdk/apps/README.md) · [Two-boot experiment](distribution/standalone/package_vm.py) · [Evidence and limits](https://github.com/JayM0826/PAOS/issues/488)

### Continue development on another computer

Clone the repository with Git and open its root in Codex. Ask **“Take over PAOS, check the environment and report the current handover.”** No previous chat is required. With Python 3.11+ run `./bootstrap.ps1` on Windows or `bash bootstrap.sh` on Linux for an offline check. [Prepare dependencies, verify GitHub CI or build Core](management/TAKEOVER.md).

### Does a grant survive a reboot? · Batches 331–340

The Full prototype now has a local domain for one owner and two fixed agents, `alpha` and `beta`. The owner can limit a grant to a document version, a number of uses and an expiry time. **Two QEMU boots verified the remaining use and the first receipt.** [Evidence and limits](https://github.com/JayM0826/PAOS/issues/484). This offline QEMU experiment uses a private `domain.1` volume. It does not verify hardware identity, multi-user isolation or online inference.

1. Follow the [console tutorial](distribution/unified/AGENT_CLI.md) to prepare a reviewed domain image and a new session. Check `identity list`. Give `alpha` two inspections of a synthetic document.
2. Try the grant as `beta`. Expect denial with both uses intact. Run once as `alpha`, then quit and reopen the same session. Check the first receipt and the one remaining use.
3. To run the [automated two-boot check](distribution/standalone/domain_vm.py) separately, use the tutorial’s image and digest with a fresh evidence path. It also checks exhaustion, identity rotation and jobs from both agents.

~~~sh
python3 -B -m distribution.standalone.domain_vm "$image" "$lab/domain" --sha256 "$pin"
~~~

[331–340 plan and gates](management/PLAN-331-340.md) · [Local authority model](spec/adr/ADR-062-local-domain.md) · [Import from a read-only copy](distribution/unified/MIGRATE.md)

### Delegate a task from the console · Batches 321–330

Boot the Full image in the private QEMU lab with a dedicated Agent volume. Use the serial console without a desktop or network. Ask the built-in Agent to inspect a document, protect a version against overwrites or read available memory. Approve one request, inspect its receipt and revoke another after restart. The optional graphical task panel shares that session. Only the operator can remove protection.

The original console is a single-owner experiment with a fixed local worker. The original Home volume stays separate. No online model, public RPC, persistent Agent identity or general filesystem access is required or demonstrated here.

[Start the console](distribution/unified/AGENT_CLI.md) · [Python SDK preview](sdk/python/README.md) · [Six principles](spec/en/PAOS-Architecture-v0.5-en.md#ai-principals) · [Original 321–380 plan](management/PLAN-321-380.md) · [Evidence](PROGRESS.md)

[![A saved memory comparison after a virtual reboot](assets/paos-unified.png)](showcase/paos-qemu.mp4?raw=true)

[20 seconds of QEMU stills](showcase/paos-qemu.mp4?raw=true) · [Build from source](distribution/unified/README.md) · [Contribute](CONTRIBUTING.md)

### Keep working on the same disk · v0.8 Beta development

Open **F8**, create a document with **N**, name it and press **F6**. Type `count files` or type `cha wenjian` and press **Tab** for `查文件`. Save with **F6**. Press **A** to inspect, **G** to approve and **R** to run. Use **N** in the task view for a new draft. **F7** returns to the list, **H** opens history and the arrows browse results.

The same Full image supports a temporary RAM session or a dedicated Home journal that retains documents, Meter grants and up to 128 tasks across reboots. Counts stay local. The networked classification experiment below needs a separate restricted network setup. Chinese composition is limited to the supported task vocabulary.

[Try Home offline](distribution/unified/HOME.md) · [291–320 acceptance](management/PLAN-291-320.md) · [Path to v1.0](ROADMAP.md)

### Get notified while you work · restricted network

In the Full QEMU lab, save `show total memory` as `demo` in F8. Review with A, approve with G, start with R and return to Documents with F7. A notice appears when classification finishes. Reopen with A and confirm with R. Only then does Core read memory. The public demo uses an isolated TLS fixture.

Try `count files`, `count apps` or `show cpu count` on separate fresh volumes. PAOS handles these requests locally without obtaining a model credential. For approved memory classification, a separate service user holds the restricted network connection. The desktop has no external interface.

[Run the notification test](distribution/unified/EVENT-290.md) · [Identity and credential boundaries](spec/adr/ADR-059-event-service.md) · [Measurements](PROGRESS.md)

### Three experiments to inspect

- [Recovery](distribution/unified/RECOVERY-240.md)　Eight Full boots and two forced stops. Five synthetic records recovered together on a dedicated volume. Revocation survived a restart.
- [Coordination](https://github.com/JayM0826/PAOS/issues/455)　A three-profile regression completed 21 boots. A separate trial tested reconnection.
- [Intelligence](distribution/unified/ALPHA.md)　In one restricted trial Full contacted Qwen3.7-Plus via a host relay and checked temporary storage inside the guest.

### What survives an interrupted save?

[Run the four-boot experiment](distribution/unified/SHARED-250.md) · [Storage design](spec/adr/ADR-055-shared-volume.md) · [Results](PROGRESS.md)

In the optional Full QEMU lab, F8 documents and F9 Meter now share a journal. Edit a saved document and stop the VM before the change commits. On reboot, check the original text and the unused permission together. Run Meter, remove it and reopen the document. The dedicated virtual disk uses synthetic data. Existing volumes stay separate.

### One permission across a reboot

[Try Meter in Full QEMU](distribution/unified/METER-245.md) · [Standalone Linux sample](examples/meter245/README.md) · [241–260 plan](management/PLAN-241-260.md)

Install Meter from F9 and try to run it. The first attempt is denied. Grant one reading, reboot and run it through Core. In a separate trial revoke the unused grant before a forced stop. After restart the app still cannot read memory. This opt-in experiment requires one reviewed declaration and a dedicated virtual disk. Regular desktop boots keep the built-in catalog.

<details><summary>Explore previous demonstrations, reproduction steps and limits</summary>

## [Recovery after interruption](distribution/unified/RECOVERY-240.md) · Batches 221–240

**Eight Full boots passed in QEMU, including two forced stops.** The QEMU exercise uses a dedicated 1 MiB synthetic disk. After an interrupted update, check that the app declaration, delegation, task, identity and `demo` text all match one committed generation. An uncertain task must stay blocked against replay. This exercise covers those five items only. Whole-disk recovery and physical power loss remain untested.

## v0.8 Alpha · [Core applications](distribution/unified/CORE-APPS.md) · Batches 201–220

**Both external declarations completed a Full boot.** The desktop and these apps now share the Core memory task and receipt checks. [Evidence](PROGRESS.md) · Start with the separate PAOS-Meter source archive, delivered locally. Choose `meter.json` for available memory or `total.json` for total memory in MiB. Each file declares one `memory.read` view. Review the exact file bytes against an independently approved SHA-256 digest before installation.

The [201–250 plan](management/PLAN-201-250.md) separates the Linux operator workflow from the disposable QEMU guest trial. The plan calls for a separate Full boot for each sample. On each boot the guest must install the declaration, run one Core task and remove the declaration before publishing a receipt. A matching digest identifies the reviewed bytes. It neither authenticates a publisher nor grants access. The runtime interprets declarations only. Arbitrary third-party code and persistent guest installation are outside this trial.

## v0.8 Alpha · [Guest networking and services](distribution/unified/ALPHA.md)

Full called **Qwen3.7-Plus** once from the guest through a restricted transparent relay. The model classified a public question as `system`. PAOS checked its temporary storage locally and returned `ready`. The host supplied the credential and forwarded encrypted traffic. [Trial evidence](PROGRESS.md)

The [Full guest trial](distribution/unified/alpha_guest.py) tests one fixed storage question in QEMU. The [restricted network](distribution/standalone/alpha_vm.py) provides two private channels for transparent TCP forwarding and control. The guest verifies the TLS server and checks available space in its own temporary storage. It has no default gateway or general Internet access. The [test double](distribution/standalone/alpha_fixture.py) supplies a canned classification. A live guest call requires separate approval for data transfer and spending.

On a separate boot with a marked data disk, press **F8** and select a saved document. **S** starts a [trusted statistics process](distribution/unified/app_process.py). If it fails, the document stays unchanged. Press **F7** to return to the list. This trial covers one built-in app. Third-party app isolation remains unverified.

[Earlier host trial](distribution/inference/TUNNEL_TRIAL.md) · A trusted host completed one Qwen3.7-Plus query through an explicitly selected TLS tunnel. The model classified the fixed question and PAOS checked disk space locally. That result applies only to the host.

## [v0.7 Beta · Analyze a saved document inside Full](distribution/unified/BETA.md)

![Guest statistics after reboot](assets/paos-beta-stats.png)

On a marked QEMU disk press **F8**, **W** to open work. Save a short document, power off, then reboot and press **F8**, **W**, **S**. The built-in service computes four metrics without exporting the document. **F3** explains offline admission using the guest memory sample. USB alone stays volatile. Physical installation and arbitrary package execution remain open.

## [141–150 · Reopen a document on a standalone virtual PC](distribution/unified/INDEPENDENT.md)

![A document reopened from the local disk after a second boot](assets/paos-local-disk.png)

Full boots from a read-only USB image. With a dedicated virtual data disk it saves F8 documents across shutdowns without a paired server. USB alone still uses RAM. After shutdown the Linux lab can import the synthetic sample and grant a declarative text app a single read. Batches 141–150 did not test physical installation or live model inference.

## [131–140 · Create a document and manage apps](distribution/unified/EXPERIENCE.md)

![Apps running in the Full USB guest under QEMU](assets/paos-usb-apps.png)

On the enrolled Full guest, press **F8**, then **N**. Type `demo` and press **F6** to create an empty document. Type `paos` and press **F6** again to save the text. Press **O** to reopen it. **F5** still browses read-only reports. **F9** opens the [built-in app catalog](distribution/unified/APP_CATALOG.md). Removing an app affects this session and keeps its saved data.

[USB-only boot](distribution/unified/USB_CANDIDATE.md) opens a local dashboard. Press **F1** to use the workspace in RAM, **F8** for documents and **F9** for apps. Powering off discards this session. The optional [host report CLI](distribution/inference/REPORT_SERVICE.md) previews a request from one memory flag. The [offline cooperation demo](distribution/unified/ADVICE.md) uses synthetic observations and simulated devices. Neither runs from the editor. This walkthrough sends no external requests, incurs no charges and uses no physical devices.

## [121–130 · Save a note across virtual boots](distribution/unified/PERSISTENCE.md)

In the Full guest, open Notes with **F2**. When the save controls appear, press **F6** to save the selected note and check for **Saved**. **F7** disables or restores Notes for the session without deleting the text. **RAM only** means edits disappear at shutdown. Use the linked lab procedure to reopen a saved note on the same enrolled volumes.

The Linux lab also supports staging a replacement Full and Edge credential pair offline. An interrupted switch blocks launch pending reconciliation. The separate [host inference trial](distribution/inference/TRIAL_SERVICE.md) defaults to an offline quote for one public sample. It does not read desktop notes or reports. Batches 121–130 did not verify live inference or billing.

## [PAOS v0.7 Alpha · An interactive desktop for Full](distribution/unified/INTERACTIVE.md)

Write a note, check your devices and return to the same line without starting a new comparison. **Batches 111–120** bring this keyboard workspace to the unified Full guest. The earlier PC Live archive does not include it.

**Try the offline preview** with `python -B tools/preview_desk.py` (Python 3.11+ and Tk). It uses synthetic reports. For a real virtual boot, follow the steps below.

1. Follow the [interactive lab guide](distribution/unified/INTERACTIVE.md) to boot Full. Press **F1** for Home, then **F2** for Notes. Type `test 123`. Use synthetic text only. Save explicitly when available.
2. Press **F3** for Insights. It uses fixed rules to summarize available memory and low-memory alerts from up to eight saved reports. It needs no model call. With no reports, expect an empty view.
3. Press **F4** for Devices to inspect existing observations. Press **F5** for Files and use **←** and **→** to browse older and newer saved reports.
4. Press **F2** to check your note and cursor. Press **Esc** to return to Home and **Esc** again to close Home.

[Milestones and scope](management/ROAD-111-150.md) · [Engineering workstreams](management/WORKSTREAMS.md) · [Evidence](PROGRESS.md) · [简体中文](README.zh-CN.md)

### Earlier milestone · Three profiles and saved reports

Start Full without a state disk to inspect the PC offline. With the prepared virtual disks attached, Full and Edge can compare available memory. Confirm access, then press **Enter** twice for two comparisons. Open **9** and use **O** for an older report or **N** for a newer one. Browsing neither samples the devices again nor spends inference budget. **R** revokes access.

After a connection loss, Edge keeps checking its own health. A new action requires fresh authentication and authorization. When the result of a previous action is unknown, the system blocks replay and preserves both volumes for [offline inspection](distribution/unified/RECONCILE.md).

![PAOS after a cold restart. The saved report compares 523 MiB on Full with 555 MiB on Edge.](assets/paos-unified.png)

One build produces two x86-64 UEFI images and a Cortex-M3 firmware image. Edge runs without a display. Micro negotiates its indicator capability and confirms the output over a dedicated serial link. These unsigned candidates run in isolated QEMU with pre-enrolled virtual devices. The readings come from both guest kernels. Intent classification uses an HTTPS test double. Real hardware and online inference require separate validation.

[Build and run](distribution/unified/README.md) · [Design](spec/adr/ADR-046-continuity.md) · [Batches 101–110](management/INTEGRATION-101-110.md) · [Evidence and limits](PROGRESS.md) · [简体中文](README.zh-CN.md)

### Previous standalone prototype

**[PAOS v0.6 Alpha · Boot a standalone PC](distribution/standalone/README.md)**

Start a PC from one USB image. The desktop shows memory and logical CPUs before it has a network, a peer or a model. Press Enter to request a fresh reading. The Rust Core checks the grant and records the receipt. This unsigned candidate runs in RAM and has been tested in QEMU.

![The PAOS desktop after two Core tasks in QEMU](assets/paos-standalone.png)

[Keep a Full and Edge session across launches](distribution/resident/DURABLE.md) · [Check the two histories offline](distribution/resident/INSPECT.md) · [Test model decisions on a development machine](tools/codex_lab/README.md) · [Board candidates](management/INTEGRATION-91-95.md)

These are separate experiments. The standalone desktop has no persistent user disk. Physical boot and installation are pending.

### Networked lab · Earlier milestone

**[PAOS v0.6 Alpha · Resident prototype](distribution/resident/README.md)**

Full and Edge boot the same read-only UEFI image with separate state volumes. Micro boots its own Cortex-M3 firmware. From the Full desktop, authorize a memory comparison once, run it repeatedly and revoke it at any time between tasks. Edge measures its available memory, updates Micro's indicator and verifies the reply. Both systems record the outcome in their own Rust Core.

![PAOS desktop after the first comparison. Edge has more available memory and 511 task credits remain.](assets/paos-resident.png)

[Try the keyboard controls](distribution/resident/RUN.md) · [How the system fits together](spec/adr/ADR-042-resident.md) · [Tests and limitations](PROGRESS.md) · [Batches 86–90](management/INTEGRATION-86-90.md) · [简体中文](README.zh-CN.md)

This prototype runs in isolated QEMU machines. The normal model path is online with data-transfer permission and a budget. This exercise substitutes an HTTPS loopback service and a single declared intent. Local models require qualified hardware and explicit opt-in. Physical boot remains a separate milestone.

### Earlier cross-architecture experiment

**[One reading across three devices](distribution/link/README.md)** · Full and Edge boot their own Linux kernels and authenticate each other over TCP with TLS 1.3. Edge reads 12 lux from the simulated Micro sensor. Reopen the identity store and repeat the read. Rotate Full's certificate and reconnect the old client. The updated Edge refuses it before the sensor starts.

[Reproduce the five scenarios](distribution/link/RELAY.md) · [Prepare a PC, Pi 3B or ESP32-S3](hardware/bench/README.md) · [Batches 81–85](management/INTEGRATION-81-85.md) · [简体中文](README.zh-CN.md)

The network demonstration runs in isolated virtual machines. The board candidates have separate boot procedures. Physical qualification is pending.

**[What survives a power cut?](distribution/autonomy/README.md)** Full signs a lighting task and powers down. Edge restarts, gets a simulated reading from Micro and saves the outcome. After another Edge restart, Full can fetch the signed receipt. Withhold the acknowledgment in a separate run and Edge stops instead of repeating an uncertain action.

[Reproduce 13 guest boots](distribution/autonomy/RELAY.md) · [UEFI PC probe](hardware/probe/README.md) · [Raspberry Pi 3B](hardware/armboard/README.md) · [ESP32-S3](distribution/triad/rtos/README.md) · [Batches 76–80](management/INTEGRATION-76-80.md) · [简体中文](README.zh-CN.md)

Board probes and the private delegation lab run separately in emulation. Physical qualification is still open.

**[Full, Edge and Micro · three independent boots](distribution/triad/README.md)** · Can a task finish after the PC powers off? In QEMU, an x86-64 Full guest delegates a lighting task and shuts down. ARM64 Edge checks the simulated reading from a Cortex-M3 and waits for its acknowledgment. On a fresh boot, Full fetches the result from Edge. Build both Linux kernels from source and the Micro firmware with one command.

[Build by profile](distribution/triad/BUILD.md) · [Reproduce the seven boots](distribution/triad/RUN.md) · [Check two RTOS ports](distribution/triad/rtos/README.md) · [Batches 71–75](management/INTEGRATION-71-75.md) · [简体中文](README.zh-CN.md)

**[Identity, isolated execution and recovery](distribution/continuity/README.md)** · What survives a device replacement? In the Linux lab, rotate a certificate, reject the old grant, run a measurement in a restricted process and restart Core with a charge still unresolved. Read an earlier receipt without reactivating the retired device. The optional UEFI image checks its saved trust evidence before displaying a result offline.

[Architecture §22.2](spec/en/PAOS-Architecture-v0.5-en.md#s22-continuity) · [Upgrade an existing store](docs/CORE-UPGRADE.md) · [Batches 66–70](management/INTEGRATION-66-70.md) · [Evidence](https://github.com/JayM0826/PAOS/issues/261) · [简体中文](README.zh-CN.md)

**[General Core · phase one](docs/GENERAL-CORE.md)** · Start with an empty domain. Register a device and a service, grant access for one task and follow its events across restarts. The Linux Core works without a display, a model or a network. The optional UEFI image uses the same Rust API for Desktop, Edge and Server. Micro acknowledges a bounded command in separate firmware.

[12 acceptance criteria](spec/en/PAOS-Architecture-v0.5-en.md#s22-core-phase-one) · [Run the local checks](distribution/corelab/ACCEPTANCE.md) · [Compare profiles](distribution/corelab/PROFILES.md) · [Batches 61–65](https://github.com/JayM0826/PAOS/issues/255) · [简体中文](README.zh-CN.md)

**[One task across two boots](distribution/assistant/README.md)** · Which device has the most memory available? In QEMU, Desktop, Edge and Server boot from the same PAOS UEFI image. After a separate confirmation, the system compares live readings, checks the Cortex-M3 receipt and records the recommendation. If the desktop stops after the record is committed and before the result appears, a fresh offline boot can display the original receipt and balance. Incomplete tasks stay blocked.

[![PAOS desktop displaying a saved recommendation after offline recovery in QEMU](assets/paos-assistant-recovery.png)](distribution/assistant/EVIDENCE.md)

[Reproduce the two trials](distribution/assistant/RUN.md) · [Batches 56–60](https://github.com/JayM0826/PAOS/issues/249) · [Roadmap through 65](management/INTEGRATION-46-65.md) · [简体中文](README.zh-CN.md)

The opt-in image accepts two preset questions over an emulated keyboard. The guest evaluates an isolated HTTPS test service with fixed replies. Device readings stay out of the prompt. The temporary state disk survives the VM restart within this test. Physical boot, long-term storage and live model quality remain unverified. Default PC Live stays offline.

**[Inference policy](distribution/inference/README.md)** · Online models are the usual path after the operator authorizes a destination. Local inference requires opt-in and measured hardware capacity. [Check the Linux pilot](distribution/inference/ACCEPTANCE.md) for separate tests with the Rust CPU classifier.

**[One USB image, three roles](distribution/fabric/README.md)** · Desktop, Server and Edge boot independently in QEMU. They discover each other over private Ethernet. The desktop authenticates its peers, keeps working while its panel is closed and waits for an acknowledgment from a Cortex-M3 through Edge. [Run the link-loss scenario](distribution/fabric/RUN.md) · [Batches 46–65](management/INTEGRATION-46-65.md) · [Evidence](https://github.com/JayM0826/PAOS/issues/236).

The guest network uses temporary operator-approved identities. The demo checks memory against a fixed threshold. Physical PC boot, persistent pairing and model inference remain separate milestones.

[![PAOS guest desktop after the Micro acknowledgment in QEMU](assets/paos-guest-task.png)](distribution/fabric/PANEL.md)

**[Which server gets the task?](distribution/mesh/README.md)** Two headless Full servers report their available memory. The controller checks service requirements and sends the Edge sample to one server. A Cortex-M3 indicator acknowledges the decision. [Rebuild locally](distribution/local/README.md) or [verify the 26 events](distribution/mesh/EVIDENCE.md). Mutual TLS protects the local gateway exchange. The serial links remain inside the trusted lab.

[简体中文](README.zh-CN.md) · [Architecture v0.5](spec/en/PAOS-Architecture-v0.5-en.md) · [Hardware ports](hardware/README.md) · [Roadmap](ROADMAP.md) · [Evidence](PROGRESS.md) · [Developer guide](docs/CODEX-START.md)

**[PAOS PC Live · x86_64](distribution/pc/README.md)** is the v0.6 development candidate for an offline UEFI PC in QEMU. [Build or verify the image](distribution/pc/LIVE.md), then use the [offline checklist](distribution/pc/UNIFIED.md) to review boot without a serial port, the System page and local confirmation. Check the [evidence](PROGRESS.md) for the tested revision. Physical testing remains `blocked / not_run`.

**[Three-guest demonstration](docs/THREE-GUEST-DEMO.md)** · In a [branch preflight](https://github.com/JayM0826/PAOS/actions/runs/50501583899), the Desktop panel exited before Edge sampled its memory. Server analyzed the sample offline. A new panel displayed the result kept by the original Desktop service. See [#206](https://github.com/JayM0826/PAOS/issues/206) for final verification on main.

**[Build and verify](distribution/forge/README.md)** · Run `python -B -m distribution.forge list` for the [five supported selections](distribution/forge/PROFILES.md). Compare a PC disk, individual Linux roles and two Cortex-M3 firmware variants. The smaller firmware keeps the status indicator and drops the version query. Plans list profile requirements. Conformance remains unverified.

**[Three profiles, four guests](distribution/constellation/FOUR.md)** · A desktop submits a memory check and closes its panel. A headless collector samples memory, a server classifies it locally and a Cortex-M3 indicator receives only the task number and status. Follow the acknowledgment back to the restored desktop in the [offline replay](distribution/constellation/REPLAY.md). [Track verification](https://github.com/JayM0826/PAOS/issues/216).

</details>

## Lakeside · PAOS concept film

“Turn these 12 clips into a 30-second film. Keep the originals off the cloud.”

In this animation, a home workstation finishes the edit after you close your laptop. On your phone, you can watch the result, check the cost and revoke access to the original clips. This workflow is a design goal. [See what the pre-alpha can do today](PROGRESS.md).

[![Watch Lakeside. A laptop hands the edit to a home workstation and the finished film arrives on a phone.](assets/film/lakeside-preview.gif)](assets/film/lakeside.mp4?raw=true)

**[▶ Watch Lakeside](assets/film/lakeside.mp4?raw=true)** · 50 seconds · Chinese interface · MP4, 9.3 MB

## Project vision

[Vision](VISION.md) · [Engineering memory and handover](management/README.md) · [Batch milestones and sessions](management/BATCHES.md) · [Independent review, cloud checks and Linux endurance](management/QA.md)

PAOS aims to give people a computing environment they can keep as their devices, models and service providers change. Users should be able to change computers, assistants or service providers while retaining their identity, data, memory, digital assets and task history. Each new device and assistant needs its own authorization.

We are building an open, distributed operating system that boots directly on supported hardware. PCs, servers, edge devices and microcontrollers run their own images or firmware and cooperate through shared protocols. PAOS treats intelligence as a system resource. People decide which data may leave a device, which actions an agent may take and when it must stop.

Open specifications, SDKs, reference implementations and compatibility tests let independent teams build hardware ports, applications, services and distributions. The design gives built-in and third-party clients equal access to service information under the same permissions.

Our first product goal is to turn compatible hardware people already own into a personal assistant device (PAD). Results from these ports will guide the open PAOS ONE reference design. The mobile product line has a longer-term goal of offering an independent alternative to Android and iOS. [See the product roadmap](spec/en/PAOS-Architecture-v0.5-en.md#s25).

**Development status · Pre-alpha** — Experimental x86_64 and ARM64 images have booted independently and recovered persistent state in [QEMU](distribution/README.md). Physical ports await qualification. Linux hosts support development and testing. Target devices require no preinstalled operating system.

## System architecture

| Layer | Design responsibilities |
|---|---|
| Kernel and hardware support | Integrate the boot chain, board support package and drivers with Linux, Zephyr or FreeRTOS according to the target. |
| Shared core | Manage identity, authorization, revocation and invocation records. Constrained devices can use smaller implementations that meet the same applicable protocol and safety requirements. |
| System services | Manage tasks, storage, device discovery and communication across devices. Coordinate recovery after failures. |
| Intelligence and applications | Provide common interfaces for agents and third-party apps. Select models and execution devices according to task requirements, data permissions and resource limits. |
| [Replaceable interfaces](spec/adr/ADR-032-ui-independence.md) | Keep Core independent of graphics. GUI, CLI, agents and third-party apps use controlled interfaces. Services own task state. |

The [Full, Edge and Micro profiles](spec/en/PAOS-Architecture-v0.5-en.md#s04) define required behavior. The [build target](spec/en/PAOS-Architecture-v0.5-en.md#s40) determines the kernel, drivers and optional components. The first physical targets are existing x86_64 PCs and off-the-shelf ARM64 boards. Porting results will inform the design of [PAOS ONE](hardware/paos-one/README.md), the open reference device.

## Native intelligence in the v0.5 architecture

The design calls for services to declare the intelligence each operation needs. One policy covers on-device, personal-domain and cloud models. It filters candidates by permissions, data destination, verified capabilities and budget before ranking them. Complex tasks never imply permission to upload data. Service discovery and selection do not authorize execution.

[Configuration ratings](spec/en/PAOS-Architecture-v0.5-en.md#s41) · [Automatic scheduling](spec/en/PAOS-Architecture-v0.5-en.md#s42) · [Service declarations](spec/en/PAOS-Architecture-v0.5-en.md#s43) · [Protocol](spec/adr/ADR-029-intelligence.md) · [Messages](spec/proposals/wp-033-exchange.json)

The [offline planner](tools/placement/README.md) compares [25 scenarios](spec/proposals/wp-033-intelligence.json) across three fictional configurations. The [service directory](tools/service_directory/README.md) checks five ways an operation can declare its intelligence needs. Built-in and third-party clients with equal grants see the same services.

With the [spec dependencies](spec/requirements.txt) installed, run `python -B cts/run.py intelligence`. In one simulation, an editor requests a code change. After permission to transfer data to the cloud is withdrawn, the scheduler selects a personal-domain device. When that device goes offline, the result is `NO_MATCH`.

The [local routing experiment](docs/V06-ROUTING.md) scores two CPU profiles on six fixed examples and can dispatch one local classification. Those scores apply only to this task. General model ratings, production service publication, authenticated cross-domain dispatch and durable budget reservations remain future work.

## Local pilot and device testing

The Rust/SQLite pilot runs under a trusted local operator account. Authenticated device enrollment and hardware capability dispatch remain planned.

The Linux pilot's fixed 25.3 °C result is a harmless, repeatable stand-in capability. It lets us exercise PAOS's central job: checking who may invoke which capability for which task, recording a durable receipt, avoiding a second quota charge on retry, and denying access after revocation. The separate Micro BME280 bench checks sensor reads and C temperature conversion on ESP-IDF/FreeRTOS and Zephyr; emulator results are available, while physical board reports are still being recruited in [issue #26](https://github.com/JayM0826/PAOS/issues/26). The [C SDK](sdk/README.md) converts binary64 sensor values into hundredths of a degree using shared [WP-020](https://github.com/JayM0826/PAOS/issues/105) tests on the host and both emulated targets. The bench runs independently of the Linux agent. Cross-language compatibility and physical readings remain unverified.

### v0.6 Alpha · Existing QEMU experiments through batch 20

After PAOS boots in QEMU on `x86_64` or `aarch64`, enter these read-only commands one at a time on the [guest serial console](docs/V06-CONSOLE.md). These commands reject extra arguments such as `system extra`.

```text
system
service
status
task
```

`system` shows the guest architecture, UID, CPU count, memory and `/state` storage. `service` lists local registry metadata. Discovery neither checks service health nor grants permission to invoke a service. `status` includes grant and revocation counts. `task` shows the state of `run:boot`.

Try the optional [local CPU classifier](docs/V06-INFERENCE.md) with `ask show memory usage` (expect `system`) or `ask 查看任务进度` (expect `task`). This lab diagnostic only predicts a label. It generates no answer, grants no permissions and runs no command. Use public examples only. Replies omit the input, but serial traffic can be recorded. Supply 1–96 UTF-8 bytes after `ask `, with no control characters or all-whitespace input.

To try [rated local routing](docs/V06-ROUTING.md), enter `route show memory usage`. The built-in `standard` operation compares two CPU profiles against its accuracy and memory requirements. Expect one local classification (`system`). Repeat with `limit show memory usage` to lower the budget from 8192 to 1024 KiB. Neither profile fits, so expect `NO_MATCH` and zero dispatches. Both commands follow the same input rules as `ask`. Neither reads memory statistics or grants authority.

### v0.6 · Service continuity in batches 31–35

The [integration plan](management/UI-31-35.md) separates two experiments. Both use volatile state.

- **PC Live USB.** `X` restarts the UI and clears its sample and pending confirmation. The query service retains its budget of eight local model launches per boot. Each launch counts, even after cancellation. No money changes hands. `Q` shuts down.
- **Three QEMU guests.** The [script](docs/THREE-GUEST-DEMO.md) sends `S` to start and `X` to close the panel. Edge reads its own total and available memory. Server checks a preset memory intent locally, then applies a fixed rule to the sample. Below 20% available is `LOW`, otherwise `NORMAL`. `R` opens a new panel on the stored result. The demo waits for panel exit to make background progress observable. The service can also accept a result with the panel open.

The guests boot directly from a kernel and separate RAM filesystems. A lab host relays fixed serial messages without guest networking. Test front-end replacement and crashes separately. This experiment provides no authenticated remote service or hardware qualification.

### PC Live · Offline acceptance for batches 26–30

The [integration plan](management/PC-26-30.md) requires three separate boot checks for the same read-only virtual USB image. Use the [walkthrough](distribution/pc/UNIFIED.md) to compare the regular boot with a cold boot without a serial port and a fresh boot for the System page.

- Press `4` to view non-loopback interfaces, block device mounts, swap entries and the RAM state volume's capacity. `R` refreshes the sample. `L` switches language and `T` enters text mode without resampling. `Q` shuts down. Unavailable values must stay distinct from measured zeroes.
- For the memory question, wait for the prompt before pressing `Y`. An answer queued before the prompt is ready must cancel the request without a new target read.
- Check the three ordered summaries in `boot.log` and compare all three System screenshots with the SHA-256 values in `evidence/system.json` and `SHA256SUMS`. A single successful boot cannot establish acceptance.

### PC Live · Review the candidate for batches 21–25

1. **Verify the image.** Follow the [PC Live guide](distribution/pc/LIVE.md) to check the `pc-live-x86_64` CI artifact against the tested commit and expected image SHA-256, or reproduce both builds and the QEMU lab on Linux. A failed job may upload diagnostics alone.
2. **Compare the two ways to read memory.** In the guest, press `1` for device memory. Press `a` to select “Show memory usage” and `n` to cancel without another target read. Try `a`, then `y` to confirm. After the permission check, compare the result with `1`. Both views must show the same guest snapshot from `/proc/meminfo`. Use `r` to refresh. Manual navigation must work without a model.
3. **Check recovery.** Review [keyboard navigation and graphical fallback](distribution/pc/README.md), [disk protection and rescue](distribution/pc/READINESS.md) and both architecture regressions. Live state resets on reboot. The [receipt experiments](distribution/pc/RECEIPTS.md) test interrupted host transactions and replay on an isolated virtual volume separately.

The [v0.6–v1.0 roadmap](docs/PAOS-LIVE-ROADMAP.md#en) separates emulation, device qualification and release criteria. This candidate carries no installation or hardware support claim.

## G1 local trust boundary

[Batch 5](https://github.com/JayM0826/PAOS/issues/142) checks the origin of a call and its committed history before reusing a receipt or advancing a plan. Interrupted storage writes and malformed snapshots have [reproducible tests](docs/PILOT-001.md). Linux still identifies the connecting account. The [application identity proposal](spec/adr/ADR-030-application-identity.md) tests mixed senders, connection handoff and readmission offline.

The [image builder](distribution/README.md) checks the kernel and initramfs inside the finished ISO. A [separate PC review](hardware/ports/README.md) records missing boot and recovery evidence before hardware testing. [Partial checks](cts/README.md) cover parts of 12 definitions. All 118 system cases remain `not_run`. See the [integration review](management/INTEGRATION-REVIEW.md) for the scope of the first five batches.

The pre-alpha build runs the approved first Linux daemon slice: a local Unix socket verifies the operating system's UID, Core checks the current grant on every invocation, and the daemon dispatches only the fixed mock capability. Startup guards reject exposed database or directory permissions and leave an occupied non-socket path untouched ([PR #95](https://github.com/JayM0826/PAOS/pull/95)). Local transport failures use structured errors and provide safe retry guidance with the same invocation ID and idempotency key ([PR #97](https://github.com/JayM0826/PAOS/pull/97)); OS permission, argument, and resource failures retain their canonical PAOS codes and retryability ([PR #99](https://github.com/JayM0826/PAOS/pull/99)). Processes under the same UID still share one local principal in the default profile. The opt-in two-account mock profile is now implemented in [PR #115](https://github.com/JayM0826/PAOS/pull/115). It is limited to the local mock: the service account and root remain trusted, and the same-account profile remains the default. This is one G1 step, not a completed operating system. All 118 canonical system acceptance tests and 10 language-evaluation tasks remain `not_run`; follow the [roadmap](ROADMAP.md) and [development evidence](PROGRESS.md).

## Contributing

Current priorities include reproducing experiments, reviewing authorization rules and checking both editions of the specification.

- **Rust and SQLite** — Reproduce the pilot on Linux or WSL in [the quickstart task](https://github.com/JayM0826/PAOS/issues/6), review the dependency lock, or exercise replay, quota, and revocation.
- **Linux account isolation** — Reproduce the default-off service/client profile and review the disposable cross-account checks in [merged PR #115](https://github.com/JayM0826/PAOS/pull/115); the same-account profile remains the default.
- **Protocol and security review** — Help turn the English architecture into method contracts. The current WP-002 reviews cover capability.invoke ([PR #112](https://github.com/JayM0826/PAOS/pull/112)), grant.issue ([PR #113](https://github.com/JayM0826/PAOS/pull/113)), and grant.revoke ([PR #114](https://github.com/JayM0826/PAOS/pull/114)); share decisions and evidence in the [review task](https://github.com/JayM0826/PAOS/issues/2).
- **Language evaluation** — Review the [WP-003 experiment plan](https://github.com/JayM0826/PAOS/issues/89) for fair, reproducible comparisons before any benchmark is approved.
- **Storage and recovery** — The first Linux ext4 reserve implementation is in [PR #124, open for review](https://github.com/JayM0826/PAOS/pull/124), based on the [approved design](https://github.com/JayM0826/PAOS/pull/83) and [physical ENOSPC baseline](https://github.com/JayM0826/PAOS/pull/118). Its v2 durable write-intent path now passes x86_64/ARM64 Rust, ext4 and QEMU checks, including fresh-process write fencing after crash cuts and explicit recovery before retry ([Rust/ext4 CI](https://github.com/JayM0826/PAOS/actions/runs/49708647472), [dual-architecture QEMU](https://github.com/JayM0826/PAOS/actions/runs/49708647466)). The first [phase-marked trace artifact](https://github.com/JayM0826/PAOS/actions/runs/49588660060) captured 63 phases with no buffer loss; five reserve allocations each used 16 × 4 KiB blocks, while three successful recovery transaction windows saw 20 blocks gross and at most 7 in one interval. These are observations from disposable fixtures, not physical power-loss qualification, total filesystem peaks or production reserve guarantees. Help review the trace, upgrade path, reserve sizing and recovery.
- **Lifecycle journal** — The dependent [PR #125](https://github.com/JayM0826/PAOS/pull/125) adds a local per-run event journal. Review migration safety, honest incomplete-history reporting, event cursors, and snapshot continuity. Pilot-2 to pilot-3 migration requires stopping every old writer and keeping the database offline until the new startup migration completes; an already-open pilot-2 process cannot be fenced by the new journal. Subscriber delivery and external effects remain future work.
- **Embedded systems** — Review the [Micro numeric contract](https://github.com/JayM0826/PAOS/issues/105) or report the [first physical sensor bench result](https://github.com/JayM0826/PAOS/issues/26), then help design reproducible tests for FreeRTOS or Zephyr Micro.
- **Documentation and localization** — Compare English and Chinese requirements by ID, and report wording that changes behavior.

Pick a first task, then use [GitHub Issues](https://github.com/JayM0826/PAOS/issues) to introduce yourself and say what you want to tackle. Include a work package or REQ ID if you have one. [Pinned contributor call](https://github.com/JayM0826/PAOS/issues/1) · [Contribution guide](CONTRIBUTING.md)

## Principles

- One specification; Full, Edge, Micro profiles; multiple kernels and hardware vendors.
- Profile, Role, Domain and Capability are independent; users and families own their data and authorizations.
- A minimal trusted core, removable components and replaceable models. One policy governs inference on this device, on a personal-domain peer or in the cloud.
- Explicit authorization and OS-enforced isolation; untrusted agents cannot create permissions. Open standards, implementations, SDKs, tests and community governance.
- Value for money and measurable transaction outcomes rather than gaming or peak AI TOPS.

## Repository map

| Path | Purpose |
| --- | --- |
| `spec/en/`, `spec/zh/` | Complete bilingual v0.5 architecture and guides |
| [Service discovery draft](spec/adr/ADR-027-service-discovery.md) | WP-053 proposes shared system services and open third-party directories, maps and search apps. [Read-only examples](spec/proposals/wp-053-service-discovery.json) use fictional data. |
| `spec/contract.json`, `spec/schemas/`, `spec/examples/` | One canonical machine-readable contract and fictional fixtures |
| `spec/language-matrix.json`, `spec/language-evaluation.json` | 48 module choices, 10 unexecuted comparative tasks; ADR-022 |
| `spec/tests/acceptance.json` | 118 planned system CTS cases, all `not_run` |
| `spec/adr/`, `docs/` | Implementation decisions, pilot boundary, traceability, Codex plan, publication checklist |
| `crates/paos-types/`, `crates/paos-policy/` | Rust pilot DTOs, spec state transitions and deterministic scoped authorization |
| `crates/paos-core/`, `crates/paos-cli/` | SQLite-backed mock capability, task/run/invocation, audit, replay and revocation CLI |
| `pilot/` | Shared local SQL schema, fictional seed and 21 policy vectors |
| `tools/` | Independently executable Python oracle, SQL smoke and source-layout verification |
| `adapters/`, `distribution/` | [Offline assistant lab](adapters/README.md) and [independent boot lab](distribution/README.md) |
| `applications/task-center/` | [Offline Task Center](applications/task-center/README.md) for saved runs, receipts and audit history. The default CLI includes HTML export. The headless Server build omits it. |
| `platform/`, `profiles/`, `sdk/`, `components/` | Platform, device profiles, SDK and components |
| [`cts/`](cts/README.md) | Partial evidence for Linux replay, QEMU boot and recovery, and offline intelligence |
| `.github/` | Read-only CI and proposed contribution templates |

## Quick start

Recommended development environment: Linux or WSL2, Rust via rustup using the version in `rust-toolchain.toml`, C compiler and linker for bundled SQLite, Python 3.11+ (spec verification needs `jsonschema`), Git. This package contains source only, not a precompiled binary. macOS can be tried for the local pilot, but is not yet verified. Do not deploy on a phone or expose the CLI to other users.

Run static validation and an independent executable check (no Rust required for these checks):

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r spec/requirements.txt
python spec/validate.py
python tools/verify_pilot.py
python tools/verify_layout.py
python tools/verify_bilingual.py
```

On a machine with Rust and access to dependencies:

```sh
cargo fmt --all -- --check
cargo test --workspace --locked
cargo build --workspace --locked
cargo clippy --workspace --all-targets --locked -- -D warnings
```

The workspace uses the committed `Cargo.lock`. Run `cargo fmt --all` before committing Rust changes. See [current validation evidence](PROGRESS.md) for tested targets.

### Local simulated lifecycle

After the build succeeds, run in a private, empty development directory. Each command is a separate process to exercise persistence. No LLM API or actual sensor is needed.

```sh
mkdir -p .paos
chmod 700 .paos
umask 077
./target/debug/paos .paos/demo.db init
./target/debug/paos .paos/demo.db discover
./target/debug/paos .paos/demo.db grant grant:demo 300 1
./target/debug/paos .paos/demo.db invoke grant:demo req:one
./target/debug/paos .paos/demo.db invoke grant:demo req:one
./target/debug/paos .paos/demo.db status
./target/debug/paos .paos/demo.db revoke grant:demo
./target/debug/paos .paos/demo.db invoke grant:demo req:one
```

The `discover` step lists the active simulated sensor and its version before any grant exists. Issue a grant explicitly before invoking it.

Expected output from the pilot: first invocation returns `simulated: true`, temperature `25.3`, `replayed: false`; duplicate returns the same stored result with `replayed: true`; completed invocation count remains 1; after revocation the replay and new calls are rejected with `REVOKED`. Use a fresh DB for each run, because IDs and revoked grants cannot be reused. Never point the CLI at an existing application database.

If stdout fails during a simulated invocation, the CLI reports `UNAVAILABLE` on stderr when available. The invocation may already be committed. With the same still-valid grant, use the same request ID to recover its stored receipt.

To check whether a known run committed without replaying it, run `./target/debug/paos .paos/demo.db run-status run:req:one`. This local operator command returns the run and invocation state without returning the receipt or changing quota or audit.

Read the local lifecycle journal with `./target/debug/paos .paos/demo.db run-events run:req:one 20`. Run and invocation transitions commit alongside their events. The query returns `VERSION_MISMATCH` on a legacy database until it is migrated separately. Existing runs then report `history_complete: false`.

Read the committed local audit trail after the demo:

```sh
./target/debug/paos .paos/demo.db audit 0 3
```

In this fresh demo the first page ends at `seq=3`. Run `./target/debug/paos .paos/demo.db audit 3 3` to see replay, revocation and denial. Continue with the last returned sequence number. Each page accepts 1–100 events. [Verify the full example](tools/verify_readme_audit_pagination.py).

The [directory binding example](docs/WP-033-DIRECTORY-BINDING.md) compares service declarations offline. The [port preparation tool](hardware/ports/README.md) checks a candidate board description and local image digest without writing to a device.

To export the complete demo-domain audit history as JSON, run `./target/debug/paos .paos/demo.db audit-export > .paos/audit-export.json`. The command accepts the active database or a pilot snapshot whose version and SQLite integrity check pass, streams one read-only SQLite view, and reports the source in the export. It does not change the database. This local export contains the pilot's event metadata and outcomes; it is not the complete v0.5 audit API or tamper-evidence chain. If the command exits unsuccessfully, discard the redirected file because it may contain a partial stream.

### Linux local daemon

The WP-011 experiment runs the simulated temperature capability in a separate Linux process. Use the local operator CLI to manage grants and the daemon client to invoke the capability over its private socket. The main-branch pilot verifies the connecting process's kernel-reported UID; processes with the same UID are treated as the same local principal, not isolated from one another. The opt-in two-account mock profile is available under [ADR-024](spec/adr/ADR-024-separate-linux-accounts.md) and [PR #115](https://github.com/JayM0826/PAOS/pull/115); the same-account path remains the default. [Linux demo](docs/WP-011-LINUX-MOCK.md)

## Start developing with an AI agent

Open the repository root in Codex, read [AGENTS.md](AGENTS.md), then use [docs/CODEX-START.md](docs/CODEX-START.md). Start with G0/G1; do not generate the entire OS in one pass. See [the pilot scope](docs/PILOT-001.md) and [traceability](docs/TRACEABILITY.md) before modifying authorization or persistence. Every PR must distinguish tests actually run, partial coverage and open risks.

## Status and licensing

The v0.5 documents are proposals; the 134 semantic APIs are a catalog, not finalized RPC IDL. All 118 full-system CTS cases remain `not_run`. See [current validation evidence](PROGRESS.md) for the Rust pilot, independent Python/SQL checks, and remaining work.

Original PAOS source, architecture and fixtures are available under the [Apache License 2.0](LICENSE). See the [publication decision](spec/adr/ADR-020-publication-license.md) and [third-party notices](NOTICE).

## Language strategy (v0.5 architecture)

Rust/SQL trusted reference Core, C Micro, Python-first harness/skills, TypeScript second harness/ordinary UI; other languages may conform. Read §§31–35 and [ADR-022](spec/adr/ADR-022-language-strategy.md). The architecture and runtime use separate versions. The v0.5 draft leaves the Rust pilot and SDK interfaces unchanged.

---

# 中文入口 / Chinese edition

完整中文 README（包括目录、命令、示例、许可证及开发边界）见 [README.zh-CN.md](README.zh-CN.md)。本仓库包含 v0.5 架构草案与开发原型，全部开发说明和社区政策提供中英文，机器契约只保留一份。请从 [BILINGUAL-INDEX.md](BILINGUAL-INDEX.md) 阅读；CTS 中文逐条对照见 [localization/acceptance.zh-CN.md](localization/acceptance.zh-CN.md)。
