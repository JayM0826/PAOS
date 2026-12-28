---
spec_id: PAOS-ARCH
version: "0.5.0-draft"
language: en
date: 2026-12-17
status: proposed
schema_version: "0.1"
extension_schema_version: "0.2"
---

# PAOS Architecture and System Specification v0.5

Personal Agent Operating System | Draft architecture specification

Normative vocabulary: MUST = required; MUST NOT = prohibited; SHOULD = recommended; MAY = optional. `REQ-*` are traceable requirements. Example technology choices not explicitly mandated are proposals.

## Contents

- [01 Vision, scope and non-goals](#s01)
- [02 Architecture and trust boundaries](#s02)
- [03 Canonical object model and terminology](#s03)
- [04 Profiles, device roles and compatibility](#s04)
- [05 Cross-kernel platform interface and boot](#s05)
- [06 System services and API surface](#s06)
- [07 Identity, trust and authorization](#s07)
- [08 Capability contracts, packages and discovery](#s08)
- [09 Replaceable harnesses, models, skills and runtime](#s09)
- [10 Tasks, events, scheduling and failure recovery](#s10)
- [11 Personal resources, memory and data sovereignty](#s11)
- [12 Discovery, enrollment, communication and hardware expansion](#s12)
- [13 Distributed personal domains and state consistency](#s13)
- [14 Device replacement, identity and disaster recovery](#s14)
- [15 Family groups, team domains and cross-domain collaboration](#s15)
- [16 Interaction, experiences and trusted user control](#s16)
- [17 Marketplace, transactions and commercial ecosystem](#s17)
- [18 Threat model, audit and updates](#s18)
- [19 Protocol versions, messages and error contract](#s19)
- [20 End-to-end scenarios and failure paths](#s20)
- [21 Reference implementation, repository and build order](#s21)
- [22 Roadmap, acceptance gates and metrics](#s22)
- [23 Architecture decisions and open questions](#s23)
- [24 References, AI collaboration and deliverable index](#s24)

- [25 Product strategy, hardware tiers and storage design](#s25)
- [26 Minimal core, component specification, installation and removal](#s26)
- [27 Local code execution, resource budgets and distributed compute](#s27)
- [28 AI-native communications, essential software and transition ecosystem](#s28)
- [29 Open community, open standards, compatibility and business ecosystem](#s29)
- [30 v0.2 delivery strategy, risks and engineering priorities](#s30)
- [31 Language and runtime strategy in the AI era](#s31)
- [32 Module-level language choices and deployment boundaries](#s32)
- [33 Cross-language contracts, SDKs and execution isolation](#s33)
- [34 AI-assisted engineering, toolchains and open-community quality gates](#s34)
- [35 Language evaluation, hardware benchmarks and engineering rollout](#s35)
- [36 Hardware and software co-design](#s36)
- [37 Open hardware, extensions and owner control](#s37)
- [38 Trusted interaction, power and system images](#s38)
- [39 Reproducible builds and hardware acceptance](#s39)
- [40 Target builds and shared Profiles](#s40)
- [41 Intelligence ratings and evidence](#s41)
- [42 Automatic model selection](#s42)
- [43 Service requirements at publication](#s43)
- [44 Decision evidence and privacy](#s44)

> **Product scope.** PAOS spans hardware classes. The first product is a personal assistant device. Sections 25–30 define product milestones, optional component lifecycles and the open ecosystem.

> **v0.3 language strategy: Rust/SQL trusted reference Core, Python-first intelligence and transaction automation, TypeScript ordinary UI/second harness, C Micro; C++/Go as needed. Language choices are reference implementation decisions; open protocols do not constrain languages. Sections 31–35 and ADR-022 define 48 module choices, cross-language contracts, AI quality gates and evaluation. Earlier constraints and Gate IDs remain; historical v0.2 references do not loosen authority. v0.3 does not change runtime schemas or wire/API.**

> **v0.4 · Start with hardware people already own.** Port PAOS to existing computers and boards. Use the measured limits of those ports to design our own open, integrated PAOS ONE terminal. [Hardware strategy](#s36).

> **v0.5 · Native intelligence.** Rate configurations, select within consent and publish operation requirements. [Protocol](../adr/ADR-029-intelligence.md)

<a id="s01"></a>
## 01. Vision, scope and non-goals

### Project vision

PAOS (Personal Agent Operating System) aims to give each person lasting control of a computing environment that spans devices and outlives individual products. Users should be able to replace hardware, models, agent harnesses, service providers and stores while retaining their identity, memory, digital assets, task history and records of past approvals. A replacement receives its own identity and permissions. Recovery must respect revocations.

### System scope

PAOS is an open, distributed AI-native operating system. Each supported device boots a PAOS image or firmware directly. Nodes may use different kernels and component sets. Shared contracts for identity, tasks and capabilities let them cooperate inside an authorized domain. A task can start on one device, run on another and report results to a third. The user controls what may be shared, delegated or stopped.

Intelligence is a system resource. Services declare needs per operation. PAOS compares verified configurations and schedules work within the user's permissions and budget. Open protocols, SDKs, reference implementations, export formats and compatibility tests support independent ports, applications, service directories and distributions. §§40–44 define the build, selection, publication and evidence requirements.

**[REQ-001]** The system MUST separate user identity from device, model, harness and store identities. Replacing a component MUST NOT automatically transfer or expand grants or erase personal state.

**[REQ-002]** The system MUST reuse mature kernel mechanisms for processes, memory, scheduling, networking, drivers and security, and define its own upper-level API and business semantics. Kernel extensions are proposed only after measurements show that existing mechanisms cannot meet requirements.

### Design principles

| Principle | Engineering implication |
|---|---|
| Intent-first | Translate goals into auditable tasks and structured grants; natural language is not authority |
| Capability-first | Describe callable software, services and hardware uniformly; visual experiences may retain dedicated UI |
| Local-first | Default to local state and deterministic execution; network/cloud are explicit dependencies, not the system's lifeline |
| Protocol-first | Specify before implementing; stable semantics, versions and tests form the ecosystem contract |
| Replaceable Intelligence | Models, harnesses and skills can change independently and hold no ultimate authority |
| Distributed-native | Devices are nodes; personal state outlives hardware |
| User Sovereignty | Users govern data egress, recovery, deletion, sharing, credential use and transaction approval |
| Open Ecosystem | Multiple stores, vendors and direct integration; a store is not an authorization authority |
| Safety by construction | Enforcement occurs in trusted services and on executing devices; prompts are not isolation |
| Transaction-first | Task lifecycle, reliable execution and user value before entertainment benchmarks |
| Minimal Core, Extensible Everything | Required core functions; replaceable implementations; installable, disableable, removable optional components |
| Open-by-design | Public specs, reference code, SDK, CTS and data formats; community and multiple stores |
| Policy-based inference | Apply one policy to local, personal-domain and cloud models. Keep authorization, state and deterministic execution independent of model availability. |
| [GUI independence](#ui-independence) | Core runs without graphics. Users can close, replace or restart a desktop while authorized services and tasks continue. |

Non-goals: v0.2 does not build a new CPU or kernel, claim compatibility with all Android/iOS apps, require identical binaries on every device, transparently pool physical memory, place LLMs in hard-real-time loops, enable generic automated payments/locks/vehicle control, or promise fully decentralized consensus and instantaneous revocation during arbitrary partitions. This is a design draft, not production security certification, legal compliance certification or a description of an existing product.


<a id="ai-principals"></a>
### Six principles for AI-native architecture

These principles apply §§2, 6–10, 16, 27 and 41–44 together. The AI principal is the agent entrusted with work on a user's behalf. Models supply inferences, Core decides authority and the executor verifies it again.

1. **AI is a first-class PAOS principal with its own identity, permissions, tasks and resource quotas.** Record the delegator, agent, device, harness and executing service separately. Model output cannot issue a grant.
2. **In principle, any system resource may be exposed to AI within the user's authority to delegate and the actual grant.** Expose each resource through a controlled capability. Deny by default and enforce owner, domain, device safety and resource limits.
3. **Every system service must publish machine-readable capability declarations for automatic discovery and dynamic invocation by AI.** Discovery reveals only visible operations and constraints. Check arguments, versions, grants and budgets separately before invocation.
4. **AI and humans share one capability system to avoid duplicating functionality for AI.** All interfaces use the same service, task, execution and receipt semantics. Authorize each principal separately and keep trusted consent independent of ordinary interaction.
5. **Support autonomous one-time, standing and cross-device delegation without repeated prompts inside the authorized scope.** Recheck each execution. Proceed directly only when the active grant covers the actual action and mandatory confirmation rules are satisfied. Stop using the grant on material changes, expiry or revocation.
6. **Users retain final control through revocable grants, auditable execution and independent controls on sensitive data transfers.** Read access excludes permission to send data to a model. Users can inspect tasks, revoke future authority and investigate uncertain outcomes.

[ADR-061](../adr/ADR-061-agent-authority.md) scopes the initial trusted local preview to one agent and one-time task approvals for `file.inspect`, `memory.read` and `file.protect`. Only the operator may remove write protection.

[ADR-062](../adr/ADR-062-local-domain.md) defines the `domain.1` experiment. Two local agents retain distinct identities across boots and map to separate session devices in one Rust Core. The owner controls rotation and bounded grants. Execution rechecks authority after queueing. Offline import retains history without transferring authority. Hardware identity and cross-device delegation still require separate evidence.

[ADR-063](../adr/ADR-063-app-sdk.md) defines the Full preview application package. For each run the owner selects a reviewed package and authorizes one local reading through Core. An optional bounded WebAssembly expression receives only the integer reading. Removal prevents future starts and preserves history. The package digest identifies reviewed bytes and does not authenticate the publisher.

### Six roles of AI and autonomy levels A0–A5

<a id="ai-roles"></a>

These roles describe system responsibilities. They do not create privileges. A user delegates work, Core enforces the limits and the executor checks every action. The kernel maintains scheduling, memory protection and safe operation even when inference is unavailable.

1. **Digital representative.** Act under a distinct, revocable identity. Show the delegator, purpose, scope and receipts. Stop when authority ends.
2. **Unified interaction.** Translate a goal from speech, a desktop, the CLI or an application into the same inspectable tasks. Keep consent independent of the input channel.
3. **System resource manager.** Observe and adjust exposed processes, compute, storage, networking, power and peripherals within policy. Verify outcomes and preserve a user override.
4. **Intelligence scheduler.** Match service requirements to rated configurations, data destinations, budgets and latency. Normally choose an authorized online model. Local inference requires eligible hardware and explicit selection. Loss of connectivity does not change eligibility.
5. **Cross-device coordinator.** Discover, authorize and coordinate Full, Edge and Micro capabilities within a trusted domain. Each target retains local safety controls and reconciles interruptions.
6. **Shared intelligence service for applications.** Give third parties a provider-independent interface for declared needs, consent, metering and receipts. No application inherits a system grant or provider key.

Evaluate a named scenario on one build and profile. Each level requires its own evidence and all lower levels on that path. Record missing evidence explicitly. Independent demonstrations on different builds do not establish an integrated level.

| Level | Observable acceptance |
|---|---|
| A0 · Conversational assistant | Answer a request without invoking a system effect. |
| A1 · System assistant | Interpret a supported intent, surface the proposed operation and reject unsupported requests. |
| A2 · Authorized executor | Bind an agent and resource to bounded authority. Demonstrate success, denial after revocation and recovery with receipts. |
| A3 · Autonomous task executor | Derive a multi-step plan from an outcome, handle a changed dependency by safely replanning, verify the outcome and resume without repeating effects. |
| A4 · System manager | Observe changes over a declared duration, adapt resources within policy, measure benefit, accept interruption and demonstrate safe restoration. |
| A5 · Distributed intelligent system | Maintain a long-term goal across independently booted profiles, enforce delegation at each device, recover from partitions and reconcile results without duplicate effects. |

[ADR-064](../adr/ADR-064-resident-goals.md) bounds the first Full planner experiment. A fixed vocabulary and ordered steps alone cannot prove A3. Autonomy levels describe behavior separately from §§41–44 model ratings and evidence quality.

### Product strategy and openness

The first product turns an existing compatible device into a personal assistant alongside the user’s phone. Real tasks, total cost, reliability and user experience determine value. Measurements across hardware ports guide PAOS ONE, an open reference device. The mobile product line aims to offer an independent alternative to Android and iOS. Other ports follow their own Profiles and hardware tests. See §§25, 29–30 and 36–40.

<a id="s02"></a>
## 02. Architecture and trust boundaries

```text
 Personal / Family / Team domains
 GUI / CLI / AI agents / third-party apps      Trusted controls
 Harnesses / Models / Skills / Workflows              |
         |                                           |
 PAOS SDK / Runtime API                      Consent and stop
         |  Requests only                            |
 +-------v-------------------------------------------v--------+
 | PAOS Core: Identity, Domain, Authority, Capability, Task,   |
 | Scheduler, Event, Resource, Memory, Runtime, Device,        |
 | Network Broker, Transaction, Audit                         |
 | Distributed services: discovery, sync, lease, recovery     |
 +-------+--------------------------+-------------------------+
         |                          | verified remote channel
 Platform Interface                 +---- Edge / Micro / Full
 KAL / HAL / RAL / TAL / SAL                     remote service adapter
         |
 Linux / Zephyr / FreeRTOS / other supported kernels
         |
 Hardware
```

The logical layers are infrastructure, Core, intelligence/interaction, marketplace, and external service ecosystem. Both marketplace and harness enter through Core; the store is not on every invocation path. Distributed services operate alongside Core and need not be separate processes. Full/Edge/Micro are deployment profiles, not software layers. Nodes implement their relevant specification subset and need not share source code.

**[REQ-003]** Core is the trust boundary for authorization and persistent state. Untrusted runtimes, plugins, external providers, model outputs and tool results MUST execute via controlled interfaces; no host root, unrestricted network, unauthorized file access or raw credentials. Nodes that cannot isolate code MUST NOT load untrusted third-party programs.

Trusted computing base (TCB): hardware root/boot chain where available, kernel/security configuration, platform adapters, minimal Core authority/credential/runtime control services, trusted consent UI, and corresponding remote validators. Trust is scoped by domain and capability, not by a vendor signature alone. Storage and relay services do not acquire plaintext rights just because they hold ciphertext. Compromised roots and supply chains remain residual risks not eliminated by protocol design.

<a id="ui-independence"></a>
### GUI independence

The following six principles apply to every Profile within its declared scope. Ordinary interfaces are clients. Core owns authorization and task records. The arrows show calls into Core, which can start before any ordinary client or agent.

| Principle | Required behavior | Counterexample that fails review |
| --- | --- | --- |
| 1. Zero GUI dependencies in Core | All Core functions MUST build, boot and operate without a display, graphical session or GUI library. | The scheduler imports a renderer or waits for desktop login. |
| 2. Independent system services | Services MUST run independently of the UI. Closing it MUST leave system services and authorized background tasks running. | Closing the last window stops a service, cancels a run or powers off the node. |
| 3. Unified system interfaces | GUI, CLI, AI agents and third-party apps MUST use the same controlled capability contracts and authorization rules (§§6–7, 33). | The bundled desktop writes task records directly or treats a model response as consent. |
| 4. Replaceable GUI | Different desktops and device-specific interfaces MUST be able to attach to the same services without changing Core or taking over the previous client's grants. | A replacement needs the old desktop's private state to recover a task. |
| 5. Optional graphics in images | A server or camera build MUST be able to omit the entire GUI, including its private dependencies and startup units (§40). | A supposedly headless image still requires a hidden compositor. |
| 6. GUI fault isolation | A crashed GUI MUST be restartable on its own while the system and authorized background work continue. | Recovery reboots the guest or resubmits a completed invocation. |

The trusted consent and emergency-stop path remains independent of the ordinary GUI. Use a trusted alternative appropriate to the device. If required confirmation is unavailable, defer or deny the operation. Losing a trusted display invalidates its pending approval (§38). Closing a client never extends a grant, overrides revocation or suppresses a safety stop.

### Ownership versus reuse

Own specifications, objects/state machines, authorization semantics, SDK, personal data model, compatibility tests and reference system services. Reuse kernels, crypto libraries, filesystems, drivers, compilers, databases and regulated payment channels. Implementations may be rewritten; changes to contracts require compatible upgrades, migration and regression tests. Core is LLM-agnostic; each model connects through the Model Interface.


Core adds trusted Component Manager (deployment lifecycle), Compute Manager (placement and budgets), and Storage Manager (quotas and durability) interfaces. Interpreters, communications clients, stores, indexes, ordinary experience UI, models and harnesses are replaceable components outside the minimum TCB. The trusted consent and emergency-stop UI security path remains in the TCB. SAL is the security interface family; actual enforcement is by kernel/runtime/hardware. The trusted Core and its implementations are auditable and safely updatable, never bypassable by dynamic components.

<a id="s03"></a>
## 03. Canonical object model and terminology

Objects are first-class protocol entities rather than particular database tables. Field names are English, identifiers are stable and never reused, and identity is independent of device labels/public keys. Domain-scoped records carry `domain_id`. Timestamps use RFC 3339 UTC; recurring schedules additionally specify an IANA time zone. Cross-domain references are `(domain_id, object_id)`, never permission by knowledge of an ID. Money is integer minor units plus ISO 4217 currency code, not floating-point ledger amounts.

| Object (kind) | Semantics, ownership and key relationships |
|---|---|
| principal | Acting identity: user / agent / device / service; independently authenticated; agents act for users, not as users |
| domain | Trust, collaboration and data scope: personal / family / team / temporary; distinct governance and keys |
| membership | Principal-to-domain relation, role and status; membership is not resource authorization |
| device | Node identity, profile, roles, capabilities and verified features; may serve several domains |
| capability | Provider, name, version, input/output contract, execution/effects, resource/security requirements |
| grant | Issuer, subject, audience, capability/resource scope, constraints, validity, delegation chain, epoch |
| resource | Domain resource metadata, content reference, ownership, sensitivity, version and retention |
| memory | Structured memory resource: fact/preference/summary, provenance, confidence, expiry; derived data are not ground truth |
| task | Goal/plan definition, schedule, budgets and owner; may produce many runs |
| run | One task execution, binding harness, state, node, lease and checkpoints |
| invocation | One concrete capability call, binding run, argument digest, grant, idempotency key and status |
| event | Source, type, time, sequence and correlation IDs; not authority |
| checkpoint | Reference to portable task state, version, digest and resume compatibility |
| transaction | Quote, approval, submission, provider receipt, cost and reconciliation state |
| package | Capability-package metadata, signature/digest, dependencies and deployment requirements |
| envelope | Transport message wrapper: request/response/event; not proof of user identity |

**[REQ-004]** Every read, write, discovery and subscription MUST check domain and caller. Cross-domain actions require explicit target-domain permission and preserve source ownership. Authentication and authorization are distinct decisions.

Relationships: `domain -> membership -> principal`; `device -> principal`; `capability -> provider`; `task -> run -> invocation -> event`; `grant -> issuer + subject + audience + capability + resource`; `checkpoint -> run + resource`; `transaction -> invocation`. Owning, using, copying and delegating a resource are separate rights.

Machine-readable records are in `schemas/paos-core.schema.json`; examples are in `examples/domain-fixture.json`. Schemas define structure only; trusted implementations verify signatures, live grants, cross-record references and state transitions. A mismatch between prose and schema is a defect, not a license for an agent to choose either interpretation.


New supplemental 0.2 records are `component_manifest`, `deployment`, `removal_plan`, `compute_job` and `communication_policy`; see §26–28 and `schemas/paos-components.schema.json`. The original 16 core record shapes remain schema 0.1; architecture/profile and record versions are independent.

<a id="s04"></a>
## 04. Profiles, device roles and compatibility

**[REQ-005]** Profile defines required services; Role defines assigned duties; Domain defines trust scope; Capability defines actual functionality. They MUST be orthogonal. Full is not automatically authoritative, and Micro is not automatically insecure; verified features and local safety determine eligibility.

| Function | Full | Edge | Micro |
|---|---|---|---|
| Device identity, protected credentials, pairing | Required | Required | Required (trusted gateway may relay transport; distinct identity remains) |
| Grant validation, revocation handling, replay defense | Required | Required | Required (limited scope) |
| Capability declaration, execution, results/errors | Required | Required | Required |
| Event publish/subscribe | Required | Required | As declared |
| Full domain/membership/authority management | Required | Limited validation/delegation | Not required |
| Full task definition, schedule and records | Required | Local tasks/recovery required | Invocation; optional simple timers |
| Personal resource and memory management | Required | Authorized access/local storage | Not required |
| Replaceable harness/model interface | Interface required | Optional | Not required |
| Runtime isolation | Required by security class | Required by execution type | Firmware boundary; generic sandbox not mandatory |
| Transaction protocol | Authorization interface required | Optional | Not required |
| User interaction | Local or remote trusted consent supported | Optional | Optional |
| Secure updates, version, fault state | Required | Required | Controlled update path required; OTA optional |

Full reference: Linux ARM64/x86_64, full Core, SDK, distributed services, replaceable harness, deterministic workflows and trusted consent UI. Edge: Linux/Zephyr and others, delegated tasks, local workflows, minimum persistent state, optional light models, local coordination and disconnected operation. Micro: ESP-IDF/FreeRTOS, Zephyr or bare metal, preinstalled firmware, command dispatch, events and safety interlocks, without requiring arbitrary program loading.

Roles: authority (one online authority per domain, later a consensus group), execution (compute), storage (replicas), interaction (interaction), capability (hardware/service). Roles are assigned per domain; a node may have many. Role assignment and specific action grants are separate. Example: phone Full/authority+interaction; PC Full/execution+storage; robot Edge/execution+capability; temperature sensor Micro/capability.

**[REQ-006]** Capability packages and devices declare `requires/provides` in both directions. Installers and schedulers MUST match versions, features, security class, resource limits and signing status before execution. Unsupported features return `UNSUPPORTED`; security MUST NOT silently degrade.

Proposed security classes: S0 trusted firmware only; S1 constrained commands or fixed workflows; S2 validated restricted bytecode sandbox; S3 enforced isolation for third-party runtimes. A class is not a kernel name or hardware certification and requires evidence. Devices may support subsets. Boot time, memory and power budgets must be measured, not inferred from a profile.


### Required/optional feature extensions

Full adds required functionality/interfaces `component.manage`, `component.remove`, `compute.interface`, `storage.quota`, `emergency.stop`, `data.egress_control`. Specific Python/JS/WASM, browser, default harness, models, GUI and native communications are replaceable components. Edge dynamic installation conditionally requires disable/removal and isolation. Micro firmware update/feature disable is not arbitrary dynamic uninstall. Product tiers are independent of profiles; see §25–26.

<a id="s05"></a>
## 05. Cross-kernel platform interface and boot

Four portability levels: L1 protocol interoperability (mandatory); L2 same-profile behavioral/API compatibility (priority); L3 portable source (goal, depending on language/platform features); L4 package compatibility (only with matching WASM/ABI/host interfaces). The entire Linux POSIX surface is not a Micro requirement.

| Abstraction | Contract | Linux reference backend | RTOS/bare-metal reference backend |
|---|---|---|---|
| KAL | clock, timer, task/thread, queue, lock, storage, entropy, power | clock_gettime/timerfd, pthreads, filesystem, getrandom | RTOS tick/timers, queues, Flash/NVS, chip entropy |
| HAL | device.enumerate, sensor.read, actuator.set, display/audio, wake | kernel drivers, ALSA, V4L2, device files | ESP-IDF/Zephyr driver APIs, GPIO, I2C, SPI, UART |
| RAL | runtime.launch, limit, stop, checkpoint, host imports | unprivileged process, namespace/cgroup/seccomp, WASM | preinstalled firmware, constrained workflows, optional WAMR/MPU |
| TAL | connect, authenticate, send, receive, stream, close | Unix sockets, TLS networking | Wi-Fi TLS, BLE/gateway, CAN/UART adapters |
| SAL | security.probe/isolate/seal/sign/verify/attest/restrict/revoke/destroy | MMU, kernel access control, TPM/TEE if verified, key broker | MPU/privilege modes/secure element as evidenced, trusted firmware; unsupported fails closed |

**[REQ-007]** Platform Interface MUST specify clock and error semantics: monotonic time for local deadlines, UTC for cross-node time, separately advertised suspend-clock support; no universal hard-real-time callback or power-loss persistence guarantee. Distinguish `UNSUPPORTED`, `UNAVAILABLE` and `RESOURCE_EXHAUSTED`. No stub may pretend to enforce security.

Illustrative IDL: `clock.monotonic_ms() -> u64`, `clock.utc_now() -> timestamp+uncertainty`, `timer.arm(deadline_mono, wake_policy) -> timer_id`, `storage.commit(batch) -> durable_receipt`, `runtime.launch(artifact, isolation, limits) -> handle`, `transport.open(peer, domain, auth) -> session`. Each backend defines message limits, blocking behavior, call context, cancellation, clock precision, errors and cleanup. Micro ISRs enqueue work; task context handles requests; network operations never block hard-real-time loops.

**[REQ-008]** PAOS MUST isolate non-real-time agent decisions from hard-real-time device control. Local interlocks, emergency stop, watchdogs and rate/range limits may reject authorized commands. On remote timeout, reset or disconnect, enter the device-defined safe state rather than universally powering off or retaining the last output.

### Independent distribution and boot

Prototype first as a Linux userspace daemon. Then create a bootable QEMU image: firmware/bootloader -> Linux kernel -> initramfs/rootfs -> PID 1/init -> Core -> authority/state recovery -> brokers -> interaction and harness. Candidate build tools: Buildroot or Yocto; BusyBox/systemd selection is pending an ADR. Both physical x86_64 PCs and ARM64 boards are porting targets. ARM64 remains the mobile candidate. The independent distribution does not depend on Android Framework/iOS. Production still needs BSP, modem, GPU/NPU, ISP, audio, display, power management, secure boot and A/B OTA; KAL does not supply those drivers. A Micro node boots linked firmware and RTOS through boot ROM/bootloader, with PAOS Micro SDK inside the firmware.

Cross-kernel acceptance is more than connecting two boards. The same Micro profile must pass common CTS cases on FreeRTOS and Zephyr (supported board or simulator), distinguishing protocol connectivity from backend semantic compatibility.


<a id="s06"></a>
## 06. System services and API surface

The following are logical services. A prototype may combine them in a modular Core monolith while separating executors and credential brokers. Only the owning service mutates its data; inter-service calls carry actor, domain, task/invocation ID and verified authorization context. Detailed per-method input/output IDL, authorization matrix and concurrency semantics must be frozen in an interface ADR before implementation.

| Service | Authoritative data | Main semantic APIs |
|---|---|---|
| Identity | principals, device public keys/status | identity.resolve, identity.enroll, identity.rotate, identity.revoke |
| Domain / Membership | domains, members, governance | domain.create, domain.invite, domain.accept, domain.leave, domain.policy.update |
| Authority | grants, approvals, policy epoch | grant.request, grant.issue, grant.validate, grant.delegate, grant.revoke |
| Capability | verified manifests, versions, instances | capability.register, capability.discover, capability.invoke, capability.status, capability.cancel |
| Task | task/run/invocation/checkpoint metadata | task.create, task.start, task.pause, task.resume, task.cancel, task.status |
| Scheduler | triggers, next due time, execution leases | schedule.put, schedule.remove, schedule.next, lease.acquire, lease.renew, lease.release |
| Event | bounded event logs, subscription cursors | event.publish, event.subscribe, event.ack, event.replay |
| Resource | ownership, refs, versions, retention | resource.read, resource.write, resource.share, resource.export, resource.delete |
| Memory | records, provenance and indexes | memory.query, memory.propose, memory.commit, memory.correct, memory.forget |
| Runtime | harness/skill registration, sandbox state | runtime.install, runtime.start, runtime.stop, runtime.switch, model.infer |
| Device / Distributed Resource | nodes, features, health, capacity | device.discover, device.pair, device.status, device.unpair, placement.select |
| Network/Credential Broker | egress policy, credential refs, usage audit | network.request, credential.use, credential.revoke |
| Transaction | quotes, approvals, receipts, reconciliation | transaction.quote, transaction.approve, transaction.submit, transaction.status, transaction.refund |
| Audit | bounded append-oriented logs and queries | audit.append, audit.query, audit.export |
| Distribution / Update | packages, signatures, versions/migrations | package.verify, package.install, package.update, package.remove |
| Sync / Recovery | replicas, cursors, backup manifests | sync.exchange, backup.create, backup.restore, authority.transfer |

**[REQ-009]** APIs MUST check authenticated session, domain and grant. Registration/discovery never grants execution. Errors use `code, message, retryable, correlation_id` without leaking another user's resource existence. Side effects are journaled under Invocation/Transaction; callers cannot directly mark tasks successful.

Physical deployment: minimal trusted `paos-core` on Full owns DB and grants; unprivileged isolated `paos-runner` executes workloads; `paos-net` brokers egress and credential use; `paos-sync` connects nodes with domain isolation; `paos-consent` provides trusted confirmation. Other modules may split by performance needs. Micro uses static C dispatch and a bounded event ring; Edge runs delegated plans in local services. Health checks expose minimal diagnostics and recovery reconstructs state from journals.

The API catalog and object schemas accompany this package. They are a semantic catalog, not a live server or complete OpenAPI definition.


### New service families (semantic APIs)

| Service | Authority/state | Interface family |
|---|---|---|
| Component Manager | Deployment, dependencies, disable/removal journal | `component.*` (§26) |
| Compute Manager | Job, budgets, placement | `compute.*` (§27) |
| Storage Manager | Quotas, recovery reserve, tiers and reclamation | `storage.*` (§25) |
| Communication | Account adapters, message/draft/delivery (optional) | `contact.*`, `message.*`, `call.*`, `calendar.*` (§28) |
| Security / SAL | Protected keys, platform evidence, isolation and stop | `security.*` (§18) |

`package.remove` must not bypass `component.plan_remove` / `component.remove`; `runtime.install` goes through Component Manager. Semantic API catalog is in `contract.json`.

<a id="s07"></a>
## 07. Identity, trust and authorization

A user ID is a stable logical identifier, not an account provider, device serial or permanent public key. A user holds recovery-root credentials; every device/agent/service has distinct keys and identity records. Device keys should reside in hardware-backed storage where available and never be copied directly to another device. Initially each domain has one online authority, with monotonic `policy_epoch` for current policy and `authority_term` for authority changes. Roles are administrative permission sets; actual calls use fine-grained grants.

**[REQ-010]** Default deny. Core and the target executor enforce decisions. Natural language, model output, capability descriptions, event contents and store signatures cannot grant rights. Consent must use trusted UI or an explicit standing rule, binding actual action, arguments, resources, domain, provider, cost and validity. Material parameter changes after approval require fresh consent.

Grant fields: `issuer_id, subject_id, audience_id, domain_id, capability_ids, resource_ids, constraints, not_before, expires_at, policy_epoch, parent_grant_id, delegation_depth`. Audience is the target device/service principal; capabilities are instance IDs, not unlimited wildcards; an empty resource list means no resource-read rights. Constraints include call count, egress destination, budget (integer minor units+currency), physical/device scope and offline/delegation permission. A grant may reference an issuance record; its ID alone is not authorization. v0.2 checks online authority state; offline grants require signature and replay verification before enablement.

**[REQ-011]** Child grants MUST be verifiable subsets of parents: applicable actor/audience, narrower capabilities/resources, intersected constraints, no longer validity, decremented depth, and atomic budget reservations at the authority rather than duplicated balances. Targets validate chains and revocation. Deny if trusted time, a valid chain or risk classification is missing. Cross-domain delegation requires both domain policies and resource-owner consent; another domain's administrator is not automatically trusted.

Decision path: authenticate session -> check actor/domain/membership -> resolve capability/version -> verify issuer, subject, audience, scope, time, epoch and chain -> validate arguments, resource flow and security class -> risk approval and quota reservation -> journal invocation -> revalidate at local/remote target -> execute -> receipt/audit. Short-lived authorization, atomic reservations, version locks and target rechecks mitigate time-of-check/time-of-use races.

| Risk | Example | Default policy |
|---|---|---|
| R0 low | Non-sensitive temperature, deterministic compute | Bounded standing grant; short offline allowed |
| R1 ordinary effect | Write personal draft, ordinary light state | Scoped, revocable and rate limited; offline case-dependent |
| R2 sensitive | Camera/private data, external send, shared-data changes | Explicit consent, minimization, online check or assessed short delegation |
| R3 high | Payment, irreversible delete, locks/safety-critical hardware | Online authority, trusted approval, local interlocks; v0.2 mock transactions and denial tests only |

Policy derives risk from data and actual effects, not provider self-reporting. **[REQ-012]** High-risk actions and new high-privilege grants MUST fail closed. Revocation cannot propagate instantly during a partition, so low-risk offline grants must be short, count/scope limited, and reconciled on reconnection. Immediate global revocation is not promised offline. Without trusted time, offline grants are not reused after reboot. Membership exit, lost devices or key compromise require credential revocation, epoch advance, affected key rotation and termination of subsequent sessions; previously disclosed plaintext cannot be recalled remotely.


<a id="s08"></a>
## 08. Capability contracts, packages and discovery

A capability is not just a function name but an executable promise with provider, semantic version, arguments, effects and responsibilities. Type names use namespaces/reverse domains (e.g., `org.paos.device.temperature.read`); `id` identifies a provider instance. One type can have several versions/vendors. Discovery returns visible candidates; placement considers compatibility, security, cost, online state, preference and provenance, not default marketplace ranking.

**[REQ-013]** Each capability MUST declare input/output JSON Schemas, execution mode (sync/async/stream), effects, data class, minimum security, resource/feature requirements, grants, timeout, idempotency, cancellation/recovery support, events, provider and version. Declarations are candidates, not proof of effects; installers and targets validate behavior. Validate both inputs and outputs and bound size, resource count, traffic and recursion. Reject unknown required fields or incompatible versions.

Suggested `.cap` container: `manifest.json`, `schemas/`, `artifacts/` (native/WASM/remote adapter), `permissions.json`, `tests/`, signed manifest of every file digest, SBOM, license and upgrade/rollback instructions. A remote service package may contain only interfaces and trusted connection metadata, with no executable download. Manifest `requires` and device `features` form the compatibility contract. Signatures prove publisher/integrity, not safety. Defend parsing against path traversal, decompression bombs and dependency poisoning. Installation grants no business permissions. Renew consent when updates expand rights or change price/effects. Rollback cannot restore revoked rights.

**[REQ-014]** A capability invocation MUST pin instance/version, canonicalize arguments and hash them, binding task/domain/grant/idempotency key. Async first returns invocation_id/status and supports query/cancel; streams are sequenced and backpressured; only a final receipt confirms completion. Streaming text is not a confirmed effect. A duplicate with identical arguments and key returns prior state; the same key with different arguments is rejected. Never blindly retry an effectful call of unknown outcome without provider idempotency.

Example: a temperature sensor advertises a capability over BLE or Wi-Fi. Full discovers the registry entry and calls `temperature.read`. Micro verifies the authorized command, reads the I2C sensor in a local task, and returns structured temperature and sample time. The provider can change to a Zephyr device with the same contract and tests. Fixed hardware commands need neither an LLM nor dynamic code. Software capabilities may use WASM or constrained local processes; external APIs use service adapters.

Marketplace distributes capabilities, harnesses, models, skills, devices and visual experiences. Direct installs allow self-hosted/enterprise registries but undergo the same signature, grant and compatibility checks. Installed, discoverable and invocable are separate states.


Component lifecycle is unified in §26: preinstalled optional packages can also be disabled/removed (protect the last required provider); user assets remain independent of publisher/deployment. Delisting, local uninstall, subscription cancellation and device unpairing are distinct actions.

<a id="service-discovery"></a>
### 8.1 Service discovery at system and application level (WP-053 draft)

A request to “find a printer” may mean a device on the local network or a print shop within 2 km of a chosen place. The first uses §12 device discovery and §8 capability discovery. The second queries a service directory. A nearby shop need not be a paired device, and a visible printer need not accept a print job.

| Layer | Responsibility in the proposal |
| --- | --- |
| PAOS system | Expose a common interface to register, publish, search, describe, verify, subscribe to and withdraw listings. Authenticate callers, filter by domain and grant, enforce location and network permissions, and preserve source, revision and expiry. |
| Third-party applications and providers | Supply independent directories, industry-specific offers, maps, comparison, ranking, accessibility and user experiences. Publish through an authorized adapter or consume the same public interface. Users choose providers without a mandatory app, account or store. |

For a geographic search, offer a manually selected area without reading the device location. Require separate authority to read location and to send any area or query to a named external provider. A result grants no access to a file, device or order. Recheck the chosen provider and current authorization before any action.

[ADR-027](../adr/ADR-027-service-discovery.md) defines the proposed split, eight candidate operations and review cases. [Sample requests and results](../proposals/wp-053-service-discovery.json) cover read-only lookup. This proposal leaves the v0.5 method catalog, grants, wire formats and local pilot unchanged.

<a id="s09"></a>
## 09. Replaceable harnesses, models, skills and runtime

A harness is the agent execution engine: planning, context construction, tool selection, model routing, reflection and multi-agent orchestration; it is not Core. The LLM proposes plans and arguments; system services perform deterministic authorization, state commits and resource enforcement. A skill may be a workflow template, prompt, script or capability reference, but never carries cross-domain rights on its own. Models and harnesses undergo supply-chain checks and run under constrained identities.

**[REQ-015]** A harness MUST use standard interfaces for scoped task context, memory queries, capability discovery/invocation, event subscription, checkpoints and approval. It must not require a private complete memory store, obtain service tokens, bypass brokers or mutate authoritative state. The model adapter handles `model.infer/stream/cancel`, capabilities, metering, timeout/fallback and egress checks. Cloud inference requires explicit data-egress authorization. Deterministic workflows require no model.

Proposed interfaces: `harness.describe() -> version, features, checkpoint_formats`; `harness.start(task_ref, context_ref, budget) -> run_id`; `harness.on_event(run_id,event_ref)`; `harness.checkpoint(run_id) -> checkpoint_ref`; `harness.resume(checkpoint_ref)`; `harness.cancel(run_id)`; `model.infer(request, egress_grant) -> response + usage`. Core allocates the final run_id; the returned value is a Core-confirmed handle.

Execution loop: Core triggers run -> acquire scoped context -> harness plans -> proposes call -> Core authorizes/journals -> runner/remote executes -> validate result -> commit event/state -> harness chooses next step or ends. Budget steps, tokens, money, CPU, RAM, network, deadlines and concurrency; pause or wait for approval at limits rather than recurse indefinitely. Preserve auditable state on failures. Tool/web outputs are untrusted data; embedded instructions to call other tools confer no rights.

**[REQ-016]** Harness replacement MUST preserve system ownership of tasks/runs/resources/memory. Existing runs finish on the old version or pause safely by default; new runs use the new one. Migrate old runs only if checkpoint format, workflow semantics, dependencies, grants and outstanding effects are compatible. Otherwise replan from confirmed steps or request user resolution; arbitrary live agent migration is not promised. The replacement harness uses a new principal/grants, not inherited runtime keys.

Reference runtime: unprivileged Linux process plus namespaces/resource limits/syscall restrictions (validated by configuration and tests); WASM for portable restricted capabilities with host-import allowlist and memory/instruction/time quotas. RTOS defaults to trusted preinstalled firmware, not arbitrary scripts. Broad browser/file operations are exposed through bounded adapters. MCP may integrate external tools/resources but does not replace PAOS domains, tasks, revocation, runtime isolation or transactions. MCP service declarations are not grants.


Complex inference follows the same placement policy as other inference (§42). A local LLM is optional. Full retains code-execution and budget interfaces; CPython, Shell, Node, WASM and Browser are installable/removable on demand (§26–27). Dependency isolation such as Python venv is not a security sandbox.

<a id="s10"></a>
## 10. Tasks, events, scheduling and failure recovery

A task defines goal/plan/schedule; a run is one execution; an invocation is one external call. A run uses a deterministic workflow or a harness. Task definitions and run states are separate. For recurring tasks, derive each `occurrence_id` from task_id and the agreed due instant, preventing nodes from inventing separate IDs from local clocks.

| Run state | Permitted next states |
|---|---|
| queued | running, canceled |
| running | waiting_event, waiting_approval, paused, succeeded, failed, canceled, outcome_unknown |
| waiting_event / waiting_approval | queued, failed, canceled |
| paused | queued, canceled, failed |
| outcome_unknown | queued (confirmed safe retry only), succeeded, failed, canceled (confirmed no unresolved effects) |
| succeeded / failed / canceled | Terminal; retry creates a new run or attempt and retains history |

Independent invocation states: pending -> authorized -> dispatching -> running -> succeeded/failed/canceled/outcome_unknown. Persist intent and argument digest before dispatching. Cancellation is a request, not proof of rollback. A missing success receipt becomes outcome_unknown; query provider state first and ask the user when unresolved. Atomically commit journal/outbox. Events are at least once with deduplication, not global exactly once.

**[REQ-017]** Scheduler MUST support `once`, `cron`, `event`, `manual` triggers. Calendar schedules have IANA zone and UTC due records; define DST repeated/skipped times, clock adjustments, missed-run skip/coalesce/catch_up_bounded, concurrency, deadline, priority and power policy. Recurrence does not require continuous LLM polling. Kernel timers wake the scheduler; persisted events trigger matching runs. Devices retain real-time control.

**[REQ-018]** Run ownership uses an authority lease; store `owner_node, lease_expires_at, fencing_token`. Once a successor receives a higher token, controlled resources reject old tokens. For external services unable to validate fencing, use provider idempotency/status. Leases do not ensure zero duplicate effects. No new global-singleton lease is issued while authority is unavailable; bounded delegated local work may continue. An irreversible in-flight external operation cannot be declared safely canceled.

Event fields: `event_type, source_id, domain_id, sequence, occurred_at, correlation_id, payload`. Order per source/stream, not globally; subscribers persist cursors and detect gaps, duplicates and reordering. Replay only within retention. Filter subscriptions by grants, bound recursive triggers; events are not commands. Scheduler supports power-loss recovery, journal replay and task-dependency DAGs; loops/dynamic branches need bounded steps and stopping conditions.

**[REQ-019]** Checkpoints MUST include run ID, harness/format version, last confirmed step, resource refs/digests and outstanding invocations, without raw credentials. Resume rechecks grants, lease, dependencies and unresolved outcomes. Encrypt in transit, commit atomically and retain last readable version on failure. A harness without exportable state supports only boundary-step recovery or task restart.


<a id="s11"></a>
## 11. Personal resources, memory and data sovereignty

Core owns personal state; harnesses consume/propose it. Storage: SQLite metadata (transactions/WAL), encrypted domain-separated content-addressed blobs, event/invocation journal, rebuildable full-text/vector indexes and optional external-resource refs. Resources use opaque IDs instead of exposing host paths to models. Large files use scoped streaming handles, digest verification, chunking and resumption.

| Data class | Example | Storage/sync strategy |
|---|---|---|
| Private | Personal chats, calendars, credentials | Personal domain only, authorized devices; no ordinary credential sync |
| Shared | Family calendar, joint projects, albums | Separate shared resource or controlled view, explicit member access |
| Derived | Summaries, embeddings, model inference | Provenance/version, rebuildable/correctable; no lower sensitivity than source |
| Operational | Task state, invocation journal, receipts | Authority plus replicas; audit retention |
| Public | Public documents, classified public sensor data | Low-risk sync where appropriate; validate provenance |

**[REQ-020]** Memory MUST record provenance, author, fact/preference/inference type, version, time, confidence and visibility. Users can inspect, correct, export and delete. Agents propose memory changes and the system commits by authorization/policy; inference must not masquerade as user confirmation. Semantic conflicts (e.g., contradictory coffee preferences) preserve source/time and ask the user rather than treating CRDT merge as truth.

**[REQ-021]** Resource Manager MUST enforce minimization, domain/resource/field-level grants, separation of copying/sharing, retention and deletion. Deletion generates tombstones propagated to controlled replicas and derived indexes; backups expire by retention and replay deletions on restore. Erasure of exported, offline third-party or legally retained copies cannot be promised. Private data are not shared merely because a device joins a family, a harness is installed or a model is synchronized.

Credentials live in a dedicated vault. `credential.use` exposes limited service operations instead of returning passwords/API keys; only necessary authentication material reaches the intended endpoint. Cross-service transfers contain minimal fields; Network Broker binds destinations, data class, request content/size, time and costs to task/grant. Use mature crypto libraries, per-domain data keys and revocable per-device key wrapping. Authorized members may still export plaintext; rotation cannot erase previous disclosures.

Export: versioned JSON/JSONL plus content files, resource-reference mapping and digest manifest. Users choose memory, tasks, settings or full-domain export; exclude keys and nontransferable third-party credentials. Rebuildable indexes and model caches are not irreplaceable assets.


Persistent storage tiers separate critical control state, task state, user assets, derived indexes and temporary data. Uninstall must not delete user/domain-owned resources; distributed hot/warm/cold storage, power loss and low-space policies are in §25–26.

<a id="s12"></a>
## 12. Discovery, enrollment, communication and hardware expansion

**[REQ-022]** New devices MUST be discovered, authenticated, then authorized. BLE/mDNS/QR discovery is candidate information, not trust. A user-confirmed one-time pairing code/QR plus proof of key possession binds device public key, target domain, nonce and expiry before establishing an encrypted session. Authority checks manifest, version, verified features and capabilities, creates membership/roles/grants, and defaults to least privilege. No universal default passwords. Key rotation, unpairing, ownership transfer and factory reset have distinct workflows.

Device manifest: `profile, roles_by_domain, features, security_class, firmware_version, kernel, architecture, capabilities, resource_limits, status`. Dynamic capacity samples carry time/TTL; stale/unverified values are unknown to placement. Verify claimed features through CTS or policy; never trust self-reported isolation. Static capabilities and online status are separate; disconnect does not delete user assets.

TAL options: Unix-domain socket (map local peer credentials to principals); Wi-Fi/Ethernet (authenticated encrypted TLS); BLE (authenticated session or trusted gateway); MQTT/WebSocket transports. SPI/I2C/UART/CAN are local hardware/bus interfaces, not end-to-end identity/authority; usually map them through a trusted gateway/HAL into capabilities. Public-network connectivity may use mature mechanisms such as WireGuard or a controlled relay, but network reachability is not PAOS identity. A relay defaults to ciphertext forwarding and no authority role.

**[REQ-023]** Messages include protocol version, type, message_id, correlation_id, domain_id, sender/recipient, time, method and body. Bind identity to authenticated session, not self-asserted JSON sender. Audience-bind grants/high-risk calls and check replay and time; bound message size, chunks, rate, outstanding calls and retries. Time out abandoned fragments to prevent Micro memory exhaustion. Do not execute side effects via TLS 0-RTT.

v0.2 reference: Unix socket locally and authenticated TLS 1.3 over network; semantic messages are UTF-8 JSON; first Micro supports bounded JSON. Later CBOR (RFC 8949)/COSE (RFC 9052) can encode compact messages and signed offline grants. Freeze signing algorithms, canonicalization, certificates and replay windows in a security ADR with test vectors. Until signature verification is implemented, Micro accepts no offline remote grants; IDs and sample JSON are not credentials. The fixture and schema are structural tests only.

Extension workflow: implement HAL/firmware function -> declare manifest -> run Micro/Edge SDK -> pass CTS -> pair/register -> expose authorized capabilities. Chips need not match, and Full need not rewrite business logic per vendor. Physical outputs remain subject to firmware interlocks.


<a id="s13"></a>
## 13. Distributed personal domains and state consistency

A user may own a phone, workstation, home server, glasses and sensors. They form a logical domain, not an unbounded shared-memory machine. Full nodes may hold interaction/execution/storage/authority roles. Initially each domain has one transferable online authority, not permanently tied to a phone. Edge runs authorized workflows and Micro bounded actions; nodes may communicate directly when identities, grants and secure channels are verifiable.

```text
 Personal identity / recovery root
                |
       Personal Domain (one authority per term)
         /          |            \
 Full phone    Full workstation   Full home server
 interaction   execution          storage / candidate authority
         \          |            /
        Authenticated capability + state network
             /                   \
       Edge robot            Micro sensor
```

**[REQ-024]** The distributed framework MUST provide discovery, connectivity, device trust, state sync, resource placement, lease scheduling and backup/recovery. Topology may be centralized, a relayed mesh or direct local links; no mandatory cloud account. Replicate domain data by grants, not automatically in full plaintext when nodes join. v0.2 uses a primary plus authorized replicas. A later consensus group may hold authority; multiple uncoordinated authorities cannot issue new grants concurrently.

| State class | Consistency and conflict strategy |
|---|---|
| Principal, membership, grants, policy epoch, authority term | Authority serializes commits; future quorum consensus; without quorum deny new authority operations |
| Global singleton task ownership, payment budget/approval | Single writer+transaction, leases and fencing; provider confirms external effects |
| Mergeable fields in notes/shared calendars | Versions or CRDTs, deletion tombstones and conflict provenance |
| Personal memory/preferences | Append events, provenance and versions; resolve factual conflict with user, not mechanical last-write-wins |
| Files and model indexes | Encrypted content-addressed incremental sync, version vectors/digests; indexes rebuildable |
| Device liveness, temperature, capacity | Eventual consistency with TTL; stale = unknown |
| Audit and execution receipts | Bounded append-oriented node logs, causal links and authority reconciliation; no claim of global linear ordering |

**[REQ-025]** Sync MUST exchange versions/digests, missing deltas and acknowledged cursors by domain/resource grants. Reject unauthorized replica writes; verify issuer, version, ownership and integrity before application. Deduplicate operation IDs. Keep deletions until controlled replicas acknowledge or isolate long-offline nodes by policy. A revoked node must re-enroll and rebuild sync, never overwrite newer state with stale replicas. CRDTs are for mergeable data, not payment, revocation or unique task ownership.

Placement first filters hard constraints: domain/grant, security features, egress, feature/version, timing, memory and compute. Then score soft factors: latency, cost, energy, preference and network stability. Reserve resources after selection; re-place on failure and recheck grants. Prefer data locality; if sensitive data cannot move, execute on its data node. The resource pool allocates tasks, not automatically aggregate GPU memory; dedicated capabilities handle distributed training.

### Network partitions

Disconnected is not globally stopped. Full runs deterministic work on available data; without authority, deny new high-risk grants. Edge executes valid bounded delegations, without blindly resending external effects. Micro retains local sensing/safety and bounded event buffers. Reconnect: verify identity/epoch, exchange revocations and state before ordinary sync, then reconcile unresolved calls. v0.2 never automatically promotes a replica when authority is lost; future quorum consensus requires separate fault-injection validation.


<a id="s14"></a>
## 14. Device replacement, identity and disaster recovery

**[REQ-026]** Separate user/domain identifiers, personal assets, device credentials, third-party credentials and execution state. Replacement retains user identity, memory, task definitions, purchased entitlements (subject to provider terms), resource references, compatible capabilities and preferences. Generate new device private keys; do not migrate old ones. Hardware-bound credentials, bank/enterprise identities and nontransferable subscriptions need revalidation or reissuance. Running tasks resume only under checkpoint compatibility policy.

### Normal replacement or adding a device

1. New node boots and generates device keys, discovers old authority; user confirms pairing and public-key fingerprint via trusted UI.
2. Authority verifies user, device security features and target domain. Join with least privilege, not copies of old device grants.
3. Generate encrypted state snapshot, version manifest and trailing journal. New node checks digests, decrypts authorized resources, installs compatible packages, restores preferences and rebuilds indexes.
4. Verify state and outstanding invocations. New node may initially act as interaction/execution/storage.
5. If transferring authority: old authority freezes new writes, commits final log, closes old leases and hands off `authority_term+1` with reissuance policy. New authority activates only after validating handoff; old demotes and remote nodes validate new term. No dual writers during an incomplete handoff.
6. For retirement/sale: revoke identity/sessions/roles/grants, rotate relevant wrapping keys, prompt local wipe and factory reset (cannot prove an offline node erased data). For adding a device, retain old node with distinct grants.

### Lost or damaged authority

Authenticate via recovery root (offline recovery key, trusted device or future multiparty recovery), load available backup/journal, check whether old authority is unreachable; establish a new term via recovery and reissue device authorization. Fence and expire old offline executors. Suspend high-risk actions until latest term is verified. Recovery is not automatic failover; require a recovery root and audit. The recovery root and authority must not exist only on one phone. Losing all replicas or all recovery credentials may make recovery impossible.

**[REQ-027]** Backup MUST support user-selected local devices, personal mesh/NAS and optional end-to-end encrypted cloud storage. Manifest records version, domain, resource/object digests, journal watermark, key wrapping and retention. Restore replays updates/revocations/deletions and never rolls back policy epochs from a backup. No raw device private keys or nonexportable credentials by default. Test RPO/RTO, deletion propagation and key rotation; untested backups are not declared recoverable. Prototype test target, not SLA: no loss of synchronized resources; restore 1 GiB locally within 10 minutes in the lab, reporting actual data size, devices and network.


<a id="s15"></a>
## 15. Family groups, team domains and cross-domain collaboration

Family is not superior to Personal. Personal, family, team and temporary domains are peer governance units. A principal can have multiple memberships, and a device can serve several isolated domains. Joining a family does not merge personal memory or automatically share location, credentials, private calendars, photos or agent chats. A family agent is a distinct Family Domain principal that may use different harnesses, not an unrestricted proxy for any member.

```text
 Personal Domain A         Personal Domain B
  private memory            private memory
  Agent A                   Agent B
       | bounded query / explicit grants |
       +---------- Family Domain ---------+
                 family Agent(s)
                 shared calendar / budget / album
                 robot / server / car / sensors
```

**[REQ-028]** Domain, Membership, ownership and cross-domain grants MUST exist in the v0.2 model. Creators configure governance. Invitations bind target domain, role, expiry and nonce; members actively accept. Exit/removal revokes membership and associated grants, stops new work, closes sessions and rotates domain keys as needed, without changing personal domains. Child/guardian roles require additional policy and applicable legal review; an administrator never automatically owns another adult's private data.

| Family role | Default duty (actual rights still require policy and grant) |
|---|---|
| owner / designated co-owner | Joint governance, asset transfer, designated approvals; no access to other private domains |
| admin | Manage delegated shared devices/services |
| adult | Use explicitly shared resources and propose joint tasks |
| child | Guardian policy bounds capabilities, time and spend |
| guest | Time/device/scope limited, expiry revokes |
| family agent | Performs delegated family tasks; no governance authority |

### Sharing and multi-principal negotiation

Family travel: Agent A reads its own personal calendar -> requests a joint plan from family agent -> family agent sends a structured availability query to B -> B or its agent returns only authorized free-time windows -> family domain combines permitted preferences and budget -> quotes travel services -> collects approvals under governance -> submits transaction (mock in v0.2). The family agent never directly accesses private calendar details or raw bank credentials.

**[REQ-029]** Multi-domain devices MUST isolate data, sessions, caches, keys, logs, runtimes and quotas by domain. Shared GPUs/sensors are exposed through authorized instances; inputs/results of another domain are never ambient context. Cross-domain sharing uses minimal views, explicit copies or time-bound references. Revocation stops future access but cannot recall previously authorized exports. Multi-party approval binds the same action digest and is renewed after membership change, quote expiry or parameter change.

Conflict order: local safety interlock/stop > applicable governance > resource ownership/grant scope > confirmed reservations/leases > negotiation > human decision. Agents can propose temperature compromises, vehicle times or travel plans but cannot alter rights. Concurrent control uses resource locks/version checks; racing is not governance. Shared budget uses atomic reservations to prevent several agents spending the same allowance.

Exit: personal assets/device identity persist; shared assets follow ownership and governance for retention/transfer. Revoke shared access and pending delegations, reconcile irreversible effects; shared purchase rights follow provider contracts rather than automatic portability. Temporary domains require expiry and cleanup; team domains additionally need organizational administration, audit and retention, distinct from family.


<a id="s16"></a>
## 16. Interaction, experiences and trusted user control

PAOS does not eliminate apps or interfaces; it is service-first. Voice, text, earbuds, glasses, watches, native GUI and generated UI are interaction surfaces. Capability packages may include experience modules for games, video, maps, drawing and precision editing where visual impact and stable interaction matter. UI uses SDK capabilities, not extra authority. UI state may hand off to another device, but detailed state resumes only on compatible components.

**[REQ-030]** Users MUST see the executor, domain, task progress, data provenance, grants, call history, estimated costs and actual receipts, and be able to pause/cancel, revoke, switch harness/model and change devices. Trusted system UI renders actual structured actions for approval; a provider or model cannot counterfeit system consent. Generated UI uses restricted components and declarative interaction, not arbitrary scripts; a click produces an authorization request.

Proposed interaction APIs: `experience.render(view_model)`, `interaction.notify`, `consent.request`, `consent.resolve`, `interaction.handoff`. Trusted approval includes action digest, nonce, domain, expiry, risk and human-readable summary. Approval is not proof of effect. Voice approval needs suitable authentication, not high-risk grants from a recorded voice alone. Provide accessibility, localization, privacy mode and manual operation. Display disconnected and unresolved outcomes clearly. Users need not use an agent to operate basic functions.

**[REQ-031]** Users MUST be able to inspect and constrain personal-data flows to cloud models and third parties; send task-minimal data by default. Support local-model-first, local-only and cloud-allowed policies. Model API access is not permission for cloud retention; record provider, purpose and retention statement, disclosing unverifiable external deletion. Sponsorship and ads must not secretly alter user goals.


Task center is the launch primary UI: pending, running, waiting for external events, approval, failure, completion, costs and security records. Keep manual contact/document/consent/stop controls. Gaming and high-end video are not launch priorities; future visual experiences are optional components. See §28 for native communications.

### Acceptance without a running desktop

Close a client during a task, then separately inject a GUI crash. Observe service progress while the GUI is absent. Reopen the client or use an authorized alternative to retrieve the same run, source sample and result. Check that neither recovery path restarts the service, samples again, repeats the analysis or charges twice. Test explicit cancellation and shutdown separately.

The [ADR-032 lab](../adr/ADR-032-ui-independence.md) uses three network-disabled QEMU guests. Desktop requests a memory report and closes its interface. Edge samples its own memory. Server analyzes that sample deterministically offline. Desktop reopens the interface to read the recorded result. The host relays only fixed serial messages. A host-generated sample, an old result or a screenshot alone fails this check. The exercise cannot establish authenticated remote calls or recovery after power loss.

<a id="s17"></a>
## 17. Marketplace, transactions and commercial ecosystem

Under the [§8.1 proposal](#service-discovery), a directory may return competing offers. Apps may compare them and must label sponsored results separately. Selecting a listing does not upload a document, make a reservation or transfer funds. Use the existing capability and transaction checks for each effect. A change of provider, price or scope requires a fresh decision.

Third parties need not build an app if they supply trusted capability APIs and required experiences. Participants include local algorithms, SaaS, models, harnesses, skills, hardware vendors, stores and payment providers. Markets handle discovery/presentation, signed indexes, distribution, compatibility, entitlements and reviews, not final authorization. No mandatory single store. Direct integration still undergoes grant and compatibility checks.

Business paths: metered calls, subscription, direct sales, order/transaction commissions, outcome-based payment with verifiable outcomes, premium experiences/hardware, enterprise private deployment and support. PAOS may charge platform subscriptions, transparent marketplace transaction fees or enterprise support; basic local functions do not require subscription/cloud login. Advertising is a user setting; sponsorship is labeled and separated from organic ranking and never changes authorization. Users select price, provider and market without interface monopoly. Commercial terms and SLAs need separate contracts; no fixed revenue split is assumed here.

**[REQ-032]** Transactions use `quote -> approve -> submit -> reconcile`. A quote binds provider, capability/version, currency/amount, tax/fees, scope, expiry, refund/cancellation terms and quote digest. Consent binds the actual quote, task, domain, payment-instrument reference and budget. Recheck grant, expiry and reserved funds before submission; use provider idempotency keys and retain receipts. Changed quotes require renewed approval. No irreversible submission before confirmation; R3 uses mock providers only in v0.2.

| Transaction state | Meaning |
|---|---|
| quoted | Explicit time-limited quote |
| approved | Trusted approval complete; not paid |
| submitting | Journal committed; request may have left device |
| pending / outcome_unknown | Waiting or ambiguous; query/reconcile, no blind retry |
| settled | Provider confirmed success and receipt received |
| failed / canceled | Confirmed failure/cancel (no unresolved effects) |
| refund_pending / refunded | Separate refund workflow and receipt, never presumed |

**[REQ-033]** Marketplace and Transaction Manager MUST separate installation, invocation rights, entitlements and settlement. Payment credentials are used only through regulated providers/credential brokers; PAOS does not store plaintext cards or presume to replace regulated payment systems. Providers declare service scope, privacy, metering, idempotency/cancellation and responsibilities. Users audit costs and transaction history. Distinguish refundable and irreversible effects.

A market may present recommendations and prices but need not intermediate local calls. Paid entitlements follow issuer-signed credentials and contracts; compatible rights may recover on replacement, but third-party license portability is not guaranteed. Delisting a package does not automatically delete personal data; security policy, revocation and user choices govern disablement.


The open ecosystem is not a single store: publish specs, portable SDK, open-source references and CTS; allow third-party stores, independent distributions, community software and commercial services. See §26 for lifecycle/removal, §29 for governance, licensing, supply chain and business.

<a id="s18"></a>
## 18. Threat model, audit and updates

Threat model: models hallucinate or suffer prompt injection; packages/providers may be malicious; networks are untrusted; devices may be lost, disconnected or have inaccurate clocks; legitimate members may overreach; an attacker may control a low-trust node. Neither same-domain membership nor vendor identity proves safety. A fully compromised authority/transport endpoint, implanted hardware and supply-chain attacks require additional mechanisms; this is not a complete security proof.

| Threat | Controls and failure behavior |
|---|---|
| Prompt injection / tool poisoning | Outputs are data; structured requests, independent policy and trusted consent; deny unauthorized effects |
| Malicious skill/harness/package | Signatures, SBOM, constrained identity, default no network/files, quotas; quarantine suspect package |
| Cross-domain leakage | Domain scope, independent keys, isolated caches, authorized queries; deny missing target consent |
| Replay, impersonation, MITM | Session auth, nonce/sequence/expiry, audience binding, TLS; deny invalid credentials |
| Revoked device reconnects | Term/epoch checks, revocation-first sync, short offline grants, re-enrollment |
| Permission races, TOCTOU | Atomic reservations, fencing, target rechecks; pause/deny conflicts |
| Supply chain/malicious update | Signed manifests, trusted update, rights-diff checks, anti-rollback; retain bootable version on failure |
| DoS/resource exhaustion | Rate, size, concurrency and task budgets, priority, fault isolation |
| Physical loss of control | Local interlocks, watchdog, emergency stop and safe state; remote grant cannot override |
| Privacy leakage via logs | Redaction, digests/references, access/retention; no raw tokens/private full text |

**[REQ-034]** Core MUST audit actor/domain/task/run/invocation, actual capability version, grant decision, argument digest, time, result and costs. Sensitive bodies/raw credentials are excluded from ordinary logs. Apply access/retention controls; sequence digests or signed receipts provide tamper evidence for important records (not absolute immutability). Users can export/review security events. Remote telemetry is minimal and explicitly consented.

**[REQ-035]** Updates MUST verify signature/integrity, version and dependencies and support atomic switch or A/B, rollback and data migration. Security epochs/revocations cannot roll back with software; known vulnerable versions are not automatic fallback targets. Firmware updates check power and safe device state. Micro may have controlled local update instead of OTA. After key compromise isolate, revoke, re-enroll and audit. Production needs threat-model review, cryptographic protocol review, penetration/fuzz tests, supply-chain and hardware security assessment; high-risk hardware also needs professional safety certification.


### v0.2 security execution and emergency control

SAL unifies security semantics without inventing hardware guarantees: `probe` needs evidence; `isolate`/`restrict` are enforced by kernel/runtime; `seal/sign` prefer protected hardware keys; absent `attest` returns `UNSUPPORTED`. Credential brokers use authorized keys without exposing raw API keys to scripts/models. Reading, exporting and credential use require separate authority. Trusted UI provides harness-independent emergency stop: prevent new grants/controlled effects, freeze/terminate local execution, close relevant network channels and revoke deployment grants. Offline nodes remain bounded by short grants and local safety; no promise of instantaneous global stop or reversal of completed transactions. Reserve resources for stop and authority. See §25–27 and open release/vulnerability governance in §29.

<a id="s19"></a>
## 19. Protocol versions, messages and error contract

Five protocol families: Identity & Authority (including Domain/Membership), Capability (Device/Package), Task & Event (Harness/Lease), Personal Data (Memory/Resource/Sync/Recovery), and Transaction (Quote/Receipt). Each family specifies behavior independently of transport; Platform Interface is the internal backend contract. Handshake negotiates common versions and required features; reject mismatches. Never silently downgrade new risk fields to optional.

**[REQ-036]** Protocols MUST use stable fields, explicit states and error codes. Breaking changes increase major version; compatible increments are minor. Old field semantics cannot change within a major version; retired IDs/codes are never reused. Validate security-critical records strictly; unknown extensions belong in explicit `extensions`; reject unknown required features. Preserve records and migrate by version instead of allowing a harness to guess fields. Business, protocol, schema and runtime ABI versions are distinct.

Illustrative envelope (consistent with the fixture; unsigned, not real authorization):

```json
{
  "kind": "envelope",
  "schema_version": "0.1",
  "id": "msg:temp-01",
  "domain_id": "domain:family",
  "message_type": "request",
  "protocol_version": "0.1",
  "correlation_id": "inv:temp-01",
  "sender_id": "principal:agent-family",
  "recipient_id": "principal:sensor",
  "sent_at": "2026-12-05T12:00:00Z",
  "method": "capability.invoke",
  "body": {
    "invocation_id": "inv:temp-01",
    "capability_id": "cap:temperature",
    "grant_id": "grant:temp",
    "arguments": {"unit": "celsius"}
  }
}
```

Real issuance, revocation and invocation verify authenticated actor, target, expiry, epoch, nonce/message ID, validated grant chain and actual arguments. A client-supplied `grant_id` is not a bearer token. v0.2 transport starts with request/response and events; streaming and signed offline frames require separate ADRs.

| Error code | Recommended handling |
|---|---|
| INVALID_ARGUMENT / SCHEMA_MISMATCH | Fix request, no blind retry |
| UNAUTHENTICATED / PERMISSION_DENIED | Reauthenticate/explicitly authorize, never auto-escalate |
| REVOKED / EXPIRED / STALE_EPOCH | Refresh authority state; reauthorize |
| NOT_FOUND | Disclose only allowed information |
| UNSUPPORTED / VERSION_MISMATCH | Select compatible node or upgrade |
| UNAVAILABLE / TIMEOUT / RESOURCE_EXHAUSTED | Retry/backoff only according to effects and idempotency |
| CONFLICT / STALE_LEASE | Re-read state, reacquire or resolve with user |
| APPROVAL_REQUIRED | Wait for trusted consent |
| OUTCOME_UNKNOWN | Query, reconcile, human resolution; no blind retry |
| SAFETY_BLOCKED | Preserve safe state, do not bypass interlocks |
| INTERNAL | Record correlation_id and recover safely |

`contract.json` contains profile constraints, APIs, state transitions and errors. Structural schemas help coding agents generate DTOs, validators and tests. Signing and complete per-RPC argument contracts are not frozen; do not treat this as a production interoperability protocol.


v0.2 adds `DEPENDENCY_CONFLICT`, `REQUIRED_PROVIDER`, `ACTIVE_DEPENDENTS`, `REMOVAL_BLOCKED`, `INCOMPATIBLE_RUNTIME`, `UNVERIFIED_SECURITY`. Legacy core envelope 0.1 retains its shape/tests; new component records use schema 0.2; RPC negotiation and signing details await ADR freeze.

<a id="s20"></a>
## 20. End-to-end scenarios and failure paths

### Scenario A: phone initiates, computer computes, glasses display

The user captures a paper with glasses. Personal Agent creates `task:reproduce` on the phone; glasses supply an image resource and Core authorizes parsing. Scheduler filters PCs with a GPU, enough memory and permission to access the paper. A PC Edge/Full receives a delegated run, uses a bounded Python environment for authorized steps, commits results/checkpoints and notifies phone/glasses. On disconnect retain confirmed steps. With no compatible GPU, queue/notify rather than upload to cloud by default. Model changes affect inference, not paper ownership or invocation history.

### Scenario B: family robot and Micro sensor

Family policy permits living-room inspection at 20:00. Authority issues a short bounded task grant. Edge plans a local route and requests non-sensitive temperature from Micro; camera access needs a separate grant. Micro validates grant/safety and returns readings; robot retains independent safety interlocks. While authority is offline, new R2 grants are denied; signed/verified low-risk delegations may continue (before offline signing exists in v0.2, only preauthorized fixed local work requiring no new remote grant). An open window produces an event/notification, not an unsafe autonomous action.

### Scenario C: replacement device, harness and provider

User adds Full, restores memory/tasks/preferences and registers a new harness. New runs use the new harness principal; old runs remain until safe checkpoints. New node has no old private keys; retain or revoke old node. After replacing a sensor, discover another provider; compatible version and new target grant are required, never reuse old grant automatically. Switching stores preserves personal state; purchased rights recover according to contracts.

### Scenario D: family transaction and conflict

Family policy governs travel budget; two agents share only free-time windows. Family agent obtains a mock quote and identical action digest; both users confirm in trusted UIs. Authority atomically reserves funds and submits. If connection fails before outcome arrives, enter `outcome_unknown` and query by idempotency key. If member B leaves, unsubmitted transactions invalidate; submitted transactions reconcile/cancel by provider rules. Private calendars and memories remain separate.

**[REQ-037]** These scenarios MUST have positive and negative tests: matching identity, domain isolation, risk approval, node unavailability, duplicate messages, unknown outcomes, expired grants, migration compatibility and safety controls. Successful demos must not relax authorization or skip recovery.


### Scenario E: generated script, runtime install, removal

Spreadsheet analysis → agent proposes Python → Core locates compatible compute → if absent, authorize verified runtime installation → quota sandbox → commit user-owned output → user uninstalls Python → check dependents, deny new work, reconcile, revoke deployment grants, remove unreferenced artifacts → reports/history retained. Reinstall needs new identity and authority.

### Scenario F: AI-native communication

Incoming mail → local notification → authorized agent draft → trusted consent shows recipient/body/attachments → outbox → send → receipt. Malicious mail cannot expand authority; disconnection does not imply delivery; cloud summaries need separate egress authority.

<a id="s21"></a>
## 21. Reference implementation, repository and build order

Initial reference choices: Rust for Full/Core and Linux Edge; C/C++ for Micro SDK, ESP-IDF/FreeRTOS first backend, Zephyr second; SQLite metadata, JSON messages, Unix socket+TLS, WASM as needed. Languages/frameworks are implementation choices, not normative. Do not port the entire Core to MCU for reuse; share schemas, semantics, test vectors and necessary portable protocol libraries.

v0.3 refinement: Rust/SQL for reference Core, C for Micro; Python reference harness, TypeScript second harness and ordinary UI introduced as needed. See §§31–35 / ADR-022 for module choices, trust boundaries, SDKs and introduction stages. Existing PILOT-001 Rust code is not automatically execution-verified by this specification update.

```text
paos/                         # proposed implementation repository
  spec/                       # bilingual normative docs, schemas, ADRs
  crates/paos-types/          # IDs, DTOs, error/state validation
  crates/paos-core/           # domain, authority, task, registry, resource
  crates/paos-policy/         # deterministic checks and policy tests
  crates/paos-journal/        # transactional state/outbox/recovery
  crates/paos-transport/      # local IPC, authenticated network
  crates/paos-components/     # deployment, dependency resolution, install/uninstall journal
  crates/paos-compute/        # budgets, execution placement and receipts
  crates/paos-storage/        # quotas, durability and lifecycle
  crates/paos-runner/         # isolated runtime and model adapters
  crates/paos-sync/           # replication, backup, device recovery
  crates/paos-cli/            # inspection, consent, device/task commands
  profiles/edge/              # delegated workflow executor
  profiles/micro/             # C SDK, FreeRTOS/Zephyr ports
  platform/linux/             # KAL/HAL/RAL/TAL/SAL backend
  platform/zephyr/            # optional backend
  platform/freertos/          # ESP-IDF adapter
  sdk/{rust,c,typescript}/    # typed developer interfaces
  adapters/{harness,mcp,service,device}/
  components/{runtime,communication,experience}/ # optional reference packages
  community/                  # RFCs, contributor/security policy, build guides
  marketplace/                # signed package index and mock transactions
  distribution/               # QEMU image, rootfs, init, update scripts
  hardware/                   # reference designs, board descriptions and test evidence
  cts/{unit,integration,fault,security,portability}/
```

First executable vertical slice: CLI `paos domain create` -> `paos device pair` joins Micro -> `paos capability discover` -> `paos grant request` obtains consent -> `paos task run` reads temperature/tests ordinary light -> journal+audit -> `paos device revoke` verifies denial. CLI names are proposed. Add Edge delegation, second Full sync, family domain and harness A/B next. A prototype with direct host file/network access must not claim S3.

**[REQ-038]** The reference implementation MUST progress through small end-to-end testable slices. Generated code tracks schemas, state machines and CTS. Distinguish mock from actual effects. Start public interfaces with reversible safe scenarios; no real transactions or high-risk physical actions in v0.2. A boot image is a separate acceptance artifact; an Ubuntu app is not an independent OS.

Suggested lab: Linux PC/WSL or VM for Core (verify isolation support; ARM64 is mobile target), another Linux/ARM Edge node, ESP32-S3 Micro, and a Zephyr-compatible board or native_sim as second Micro. Start on LAN; public-network and low-power mobile work follows. Performance targets are in §22 and require measurement.


<a id="s22"></a>
## 22. Roadmap, acceptance gates and metrics

**[REQ-039]** Development proceeds through verifiable gates. UI demos, model quality and device connectivity do not substitute for security/recovery. Each gate carries requirement IDs, reproducible tests, fault records and measured resource use. These are relative stages, not promised durations.

| Gate | Scope | Exit criteria |
|---|---|---|
| G0 specification freeze | Objects, grants, APIs/transport, test vectors, ADRs | Bilingual/machine contracts align; threat model review; clear non-goals |
| G1 local Core | Linux daemon, CLI, SQLite, registry, authority, task/event | Read/deny, durable journal, restart recovery, deterministic no-LLM tasks |
| G2 cross-kernel | ESP32 FreeRTOS, Zephyr Micro, Linux Edge | Same CTS on two Micro backends; deny unauthorized/replay; safety boundary |
| G3 intelligence | Two harnesses, model routing, skill/WASM or isolated process | State survives harness/model replacement; malicious outputs cannot escalate |
| G4 multi-device | Second Full, sync, leases, replacement/backup | No duplicate controlled effects; partitions/recovery/expiry; new device keys |
| G5 family and market | Domains, family sharing, mock transactions, store/direct install | Domain isolation, exit revocation, two-person approval, reconcile unknown outcomes |
| G6 independent distribution | QEMU boot, update/rollback, existing x86_64 PC and ARM64 board | Independent of Ubuntu/Android framework; power-loss recovery; security review |
| G7 later productization | Mobile BSP, UI, power, device tests, vendors | Compliance/hardware safety review, operations/support, UX; not promised in v0.2 |

Proposed prototype targets (not measured/SLAs): Full local capability dispatch (excluding model and actual hardware/remote execution) p95 < 50 ms; LAN Micro low-risk read end-to-end p95 < 500 ms; additional Micro runtime RAM <= 128 KiB target (excluding platform network stack, measure allocation and peak); at least two Micro implementations against one fixture; 100 duplicate requests with one idempotency key cause one controlled effect; 100 fault injections produce no unauthorized action; synchronized digests converge; replacement retains all synchronized user resources; fixed low-risk local tasks continue during a 60-second disconnect. Record environment, sample count, network, hardware and P50/P95/P99. Adjust goals/design if unmet; never fabricate results.

**[REQ-040]** CTS MUST cover schema/object references, versions, grant denial, scope/epoch/expiry/replay, transitions, timer semantics, device compatibility, cross-domain access, leases, recovery, update rollback, resource exhaustion, model injection and physical interlocks. `tests/acceptance.json` is a specification-level case catalog to automate. `validate.py` currently checks static contracts/fixtures only, not a passing system CTS.


Technical gate extension: G1 includes component registry/removal journal and storage reserve; G3 includes constrained Python and resource stress; G5 includes multiple stores/direct install and community communications; G6/G7 validate independent image, hardware and open developer tools. Product gates V0–V4 are separate; see §30.

v0.3 adds no new Gate: G0 adds WP-003 language evaluation design; G1 validates Rust Core first; G2 C Micro; G3 Python/TypeScript and SDK/isolation; G4–G7 extend as needed. See §35 for evidence.

v0.4 extends G6 with WP-062 board bring-up and G7 with WP-070 platform and power verification. Fault and recovery tests use disposable test devices. See [§39](#s39) for the evidence required at each stage.

<a id="s22-core-phase-one"></a>
### 22.1 General Core · Phase one acceptance

These twelve checks apply to the general Core reference path under G1. They draw on G2, G3 and G6 for profiles, inference and boot. Use the existing requirements and [cases](../tests/acceptance.json). Each row needs reproducible positive and negative evidence for the stated scope. Report any missing part separately. A run of one service, one UI or one profile cannot establish the other results.

| # | Core must support | Required observation | References |
|---|---|---|---|
| 1 | Initialization without demo data | Create an empty domain store, close and reopen it. No example user, sensor, task, service or grant appears. Reject a second initialization attempt and leave the existing store unchanged. | REQ-038, REQ-045 |
| 2 | Dynamic users, devices, services and capabilities | Enroll distinct users and devices, register deployments with caller-selected capability identifiers and discover them. Reject duplicate identities and deployment on a retired device. Registration grants no right to execute. | REQ-001, REQ-009, REQ-013 |
| 3 | Concurrent tasks | Observe overlap between two independent handlers within the worker bound. Race two claims for one step and admit only one. Verify queue order and the concurrency limit. | REQ-017, REQ-018 |
| 4 | Multiple services in one task | Execute ordered calls on at least two distinct deployments under one task. Record separate step results. Reject completion out of order and duplicate dispatch of a completed step. | REQ-014, REQ-018, REQ-019 |
| 5 | A common authorization decision for every action | Match actor, domain, task and service instance at admission and recheck before each effect. Deny missing, mismatched or revoked authority even after scheduling. The executor also checks local constraints. | REQ-003, REQ-004, REQ-010 |
| 6 | One budget for all model calls | Charge evaluation and inference against the authorized account. Reserve the ceiling before dispatch, settle once, reject overspend and preserve unresolved holds. A model choice cannot authorize a transfer. | REQ-031, REQ-099, REQ-102 |
| 7 | Durable event publishing and subscription | Commit business events with their state changes. After restart, a subscriber can resume at its acknowledged sequence and re-read unacknowledged events. A failed transaction publishes no success. | REQ-017, REQ-034, REQ-045 |
| 8 | Service start, stop, failure recovery and removal | Start and call a registered service. Stop or fail it and deny calls. Recover under fresh authority, then uninstall and deny further dispatch. Preserve user data, pending effects and history. | REQ-047, REQ-049, REQ-050 |
| 9 | Safe restart | Recover committed state and balances with revocations intact. Reject a mismatched domain and block replay of unfinished or ambiguous work until reconciliation. | REQ-019, REQ-045 |
| 10 | Standalone operation without a GUI, AI or network | In a headless build with no model service or network access, execute an authorized deterministic task, inspect its receipt and verify denial after revocation. | REQ-038, REQ-046, REQ-066 |
| 11 | Assistant execution through the Core API | Trace approval, dispatch, model accounting, peer actions and the Micro receipt through Core. After a forced stop between commit and display, read the result offline from Core without a new call or charge. Reject a missing receipt. | REQ-015, REQ-030, REQ-037, REQ-099 |
| 12 | Profile-specific behavior for Full, Edge and Micro | Identify each build and role. Verify coordination on Full, authorized execution on Edge and bounded firmware behavior on Micro. Exercise refusals independently. Require equivalent applicable behavior across supported implementations, allowing different code and storage. | REQ-005, REQ-068, REQ-089, REQ-092 |

When online inference is the selected normal route, apply the destination, data and budget checks in [§42](#s42) first. Running a model locally requires explicit selection and measured capacity for that model. Losing connectivity changes neither condition. A deterministic task with no model dependency must remain usable offline.

[ADR-037](../adr/ADR-037-general-core.md) specifies the local test boundary and the remaining verification work. Preserve the distinctions between Task, Run, Invocation and Transaction in [§10](#s10). Report trusted local commands, booted guests and named physical hardware separately. These criteria do not change the public wire contract or grant a CTS verdict.

<a id="s22-continuity"></a>
### 22.2 General Core · Authority and recovery checks

Test the same local domain before and after an interruption. History should survive even when authority to execute ends. These checks extend §22.1 under G1 and supply partial evidence for G3, G4 and G6. [ADR-038](../adr/ADR-038-continuity.md) defines the trusted operator's role and the private store formats.

| Batch | Required observation in the reference implementation | References |
|---|---|---|
| 66 | Reopen a registered user and device with distinct certificate bindings. Rotate or suspend one binding. Reject its old epoch and grants even after resumption. | REQ-001, REQ-010, REQ-012 |
| 67 | Observe both authenticated identities in the Linux lab. Match the actor and the actual service device at grant time. Reject a substituted certificate or a grant request that omits a required binding. | REQ-010, REQ-022, REQ-023 |
| 68 | Supervise one fixed computation in a constrained child. Check authority before work and before accepting its result. Deny file and network access. Withhold success on crash, timeout or revocation. | REQ-003, REQ-052, REQ-071 |
| 69 | Inspect the old store read-only. Upgrade explicitly with writers stopped. Check the domain, schema and integrity. Recover a cold snapshot only as a separate archive. Refuse execution there. | REQ-019, REQ-027, REQ-045 |
| 70 | After stopping workers, mark interrupted work unknown and retain holds. Preserve committed receipts. Separately, boot the assistant offline and verify the saved result against the original lab trust anchor without repeating a call. | REQ-019, REQ-038, REQ-099 |

Separate host authentication, guest observations and offline inspection in the evidence. None establishes personal pairing, a fresh session on reboot, transfer of domain authority or protection against rollback of the entire store. Keep the public contract, product gates and formal CTS status unchanged.

<a id="s23"></a>
## 23. Architecture decisions and open questions

| ADR | Suggested status | Decision / verification pending |
|---|---|---|
| ADR-001 | proposed | Linux first Full; FreeRTOS/Zephyr Micro; kernel independence; boot image later |
| ADR-002 | proposed | Orthogonal Profile, Role, Domain, Capability; independent S0-S3 security classes |
| ADR-003 | proposed | Initially one authority plus replicas per domain; later quorum; explicit partition denial |
| ADR-004 | proposed | Grants bind target/version/domain; online authority first; separately review signed offline grants |
| ADR-005 | proposed | SQLite metadata, journal/outbox, encrypted blobs; CRDT only for mergeable state |
| ADR-006 | proposed | Replaceable harness; Core owns state; compatible checkpoint resume |
| ADR-007 | proposed | JSON semantics+TLS; future CBOR/COSE; exact wire/auth/pairing to freeze |
| ADR-008 | proposed | Replaceable store/direct integration; mock transactions initially |
| ADR-009 | open | Linux sandbox (process/WASM/microVM), minimum security evidence and escape tests |
| ADR-010 | open | Buildroot vs Yocto, init and mobile BSP |
| ADR-011 | open | Recovery root/multiparty recovery, key lifecycle, anti-rollback and old-authority fencing trust model |
| ADR-012 | open | Specific SDK ABI/IDL, per-RPC arguments, error versioning, offline signing vectors |
| ADR-013 | open | Joint asset governance, minors, jurisdictional privacy, payment/hardware legal review |
| ADR-014 | open | Namespace governance, ecosystem licenses, commercial terms, certification bodies/costs |

Tradeoffs: do not demand equivalent security across kernels; expose absent features; avoid complete decentralization in the first version; start with reproducible safe scenarios before complex mobile hardware. Authority, task and object semantics are design constraints, but crypto protocols, per-RPC contracts, database DDL, drivers, production UI, performance and vendor agreements remain to be implemented. This document is not existing software or security-certified product.

**[REQ-041]** Changes affecting identity, authority, user state, domains, transactions or compatibility MUST have ADR, migration, threat assessment and CTS. Maintain changelog and traceability. Choices not approved by the user/design owner remain reviewable proposals.


See §30 for ADR-015–020. The existing repository license is recorded in [ADR-020](../adr/ADR-020-publication-license.md). Hardware rights, communication protocols, the mobile BSP, full component RPCs and removal recovery need separate review.

ADR-021 is reserved for the Starter Kit PILOT-001 local mock. ADR-022 is this language/runtime strategy, still proposed; see §§31–35 and `adr/ADR-022-language-strategy.md` (localized specification package; `spec/adr/` in the repository). Earlier ADRs are not automatically approved.

[ADR-027](../adr/ADR-027-service-discovery.md) remains a proposal. [ADR-028](../adr/ADR-028-open-hardware.md) records hardware co-design, trust boundaries, migration and alternatives for this draft. Neither decision enables new calls or grants.

[ADR-032](../adr/ADR-032-ui-independence.md) applies the existing client, task and component boundaries to [GUI independence](#ui-independence). Its laboratory protocol adds no public RPC.

<a id="s24"></a>
## 24. References, AI collaboration and deliverable index

Public references (checked 2026-12-05; pin dynamic upstream documents to versions/commits during implementation; these are not already integrated dependencies):

| Reference | Design lesson | Boundary |
|---|---|---|
| [OpenHarmony Overview](https://github.com/openharmony/docs/blob/master/en/OpenHarmony-Overview.md) | KAL, multiple kernels, profiles, distributed soft bus | PAOS defines distinct agent/grant/domain/task semantics |
| [Android VINTF](https://source.android.com/docs/core/architecture/vintf) | Device manifests and framework compatibility matrices | No Android Framework dependency |
| [Zephyr POSIX](https://docs.zephyrproject.org/latest/services/portability/posix/overview/index.html) / [FreeRTOS Kernel](https://github.com/FreeRTOS/FreeRTOS-Kernel) | Subset APIs, RTOS scheduling and portability | MCU need not provide general Linux process isolation |
| [WAMR](https://github.com/wasm-micro-runtime/wasm-micro-runtime) / [WIT](https://component-model.bytecodealliance.org/design/wit.html) | Portable bytecode and typed host contracts | Arbitrary WASM is not universally executable or automatically safe |
| [Matter SDK](https://github.com/project-chip/connectedhomeip) | Device data model and interoperability | PAOS extends beyond smart home; adapt capabilities |
| [Local-first software](https://www.inkandswitch.com/local-first/) / [Automerge](https://automerge.org/) | Local-first and mergeable replicas | No arbitrary CRDT merge for grants/ledger |
| [Raft](https://raft.github.io/) | Future authority replica consensus | Single authority in v0.2; quorum availability constraints |
| [MCP specification](https://modelcontextprotocol.io/specification) | Tool and resource connectivity | Does not replace system security/task/transaction protocols |
| [TLS 1.3 (RFC 8446)](https://www.rfc-editor.org/rfc/rfc8446) / [CBOR (RFC 8949)](https://www.rfc-editor.org/rfc/rfc8949) / [COSE (RFC 9052)](https://www.rfc-editor.org/rfc/rfc9052) / [JCS (RFC 8785)](https://www.rfc-editor.org/rfc/rfc8785) | Mature authenticated encryption, encoding and canonicalization | Exact profiles/vectors pending ADR; reuse libraries, no custom cryptography |

### AI-friendly development instructions

Read this file and `contract.json` first. Decompose work by `REQ-*`; never skip security requirements. Generate data models from `schemas/paos-core.schema.json`; test structure with `examples/domain-fixture.json`; implement positive/negative paths from `tests/acceptance.json`. Every code change links REQ, tests and ADR if contracts change. Never treat prose/sample grants as real credentials. Mark unresolved details TODO/ADR, do not assume rights or claim execution succeeded. Log conflicts between languages/schemas and submit a joint revision.

### Deliverable index

- `PAOS-Architecture-v0.5-en.md`: complete English specification.
- The matching Chinese specification is distributed separately, with identical section and requirement IDs; it is not needed to use this package.
- `contract.json`: protocol families, service methods, profiles, state machines, errors and requirement index.
- `schemas/paos-core.schema.json`: JSON Schema 2020-12 for canonical record structures.
- `examples/domain-fixture.json`: simulated personal/family domains, Full/Edge/Micro, capabilities, grants, tasks, events, resources and transaction.
- `tests/acceptance.json`: specification-level CTS cases for kernels, security, migration, family and ecosystem.
- `validate.py`, `requirements.txt`, `VALIDATION.txt`: static validator, dependency and execution results.
- `README.md`: AI/human entry point and validation instructions.
- `schemas/paos-components.schema.json` and `examples/component-fixture.json`: supplemental component/deployment/removal/compute/communication records.
- `CHANGELOG.md`: changes and migration from v0.1.

Example IDs, users, devices, quotes and performance targets are fictional test data; no actual device run or production validation occurred. Maintain both languages together and review changes jointly. Schema governs target structure, explicit requirements/state machines govern behavior; conflicts require explicit revision.


v0.5 retains the v0.3 language plan and v0.4 hardware track. §§40–44 bring the totals to 105 requirements and 118 planned CTS cases.

<a id="s25"></a>
## 25. Product strategy, hardware tiers and storage design

### 25.1 Initial product and mobile roadmap

**Start with a value-for-money Personal Assistant Device (PAD).** The independent general-purpose mobile platform is one product line within PAOS. Start on supported equipment that people already own. A PAD can be an existing computer. Users need no PAOS-branded hardware. The tiers below guide future designs and measurements. Universal legacy-app compatibility, gaming, high-end video capture and large local models are not launch prerequisites. Gradually cover daily communication, mobile payments, mobility, office work, social interaction and richer visual experiences. Claim readiness to replace a primary phone only after actual use and ecosystem maturity have been validated. PAOS is the platform; PAD is the initial product category, not a mandatory phone form factor.

**[REQ-042]** PAOS MUST support a common system architecture across device classes. The first product is a value-for-money personal assistant device. The mobile product line aims to offer an independent alternative to Android and iOS. Each product claim MUST be supported by evidence of real tasks, total cost and readiness.

| Stage | Value to the user | No promise at this stage |
|---|---|---|
| A Assistant device | Proactive tasks, reliable scripts, cross-device cooperation, value relative to price | Primary-phone replacement, every social platform |
| B Primary transaction terminal | Reliable everyday messaging, documents, calendar, mobility and payments, with manual controls | All legacy apps or entertainment demands |
| C General-purpose mobile platform | Broad third-party software, native communication, mature mobile hardware, rich experiences and long-term maintenance | Guaranteed defeat of any incumbent commercial platform |

Value means greater useful task output at a comparable price, or comparable task quality with a more reasonable total cost of ownership. Premium hardware is consistent with this direction: stronger CPUs, memory, storage, displays, audio, cameras, networking and security can improve latency, concurrency, reliability and experience. Premium products are welcome; the security floor must never be traded for a price advantage. Pricing must account for BOM, after-sales service, maintenance, model tokens, service charges and connectivity; no fixed low price or subsidy model is assumed.

### 25.2 Product tiers are separate from system profiles

**[REQ-043]** Product tiers MUST be independent of Profile, Role, Domain and Capability. Performance and price may vary, but any compliant device must meet its declared profile and security floor.

| Reference tier | Target workload | Candidate RAM | Candidate persistent storage | Candidate CPU |
|---|---|---:|---:|---|
| PAD Essential (entry value) | Messaging, calendar, light scripts, mostly one task | 4–6 GB | 64–128 GB | Mature low-power ARM64 with MMU |
| PAD Standard (mainstream) | Python, spreadsheets, PDFs, everyday transactions, multitasking | 8 GB | 256 GB | Mature 6–8-core ARM64; single-thread and efficiency emphasis |
| PAD Pro (premium experience) | Multiple harnesses/browsers, complex documents, small local models | 12–16 GB | 512 GB or more | Faster CPU, memory bandwidth and sustained cooling |
| Home/Workstation | Shared storage, long-running tasks, professional compute | Scale to workload | Expandable SSD/NAS | ARM64/x86_64, optional GPU |

These are reference tiers requiring measurement, not normative Full minima or a final BOM. Essential may claim Full only after the complete Core CTS and applicable product baseline pass. Profile/Role/Domain/Capability remain orthogonal; a tier cannot substitute for security evidence or actual features. 8 GB/256 GB is the preferred validation point, not a compulsory configuration. Authorized devices can extend compute/storage, but basic local transactions must work without another device.

| Hardware property | Priority / decision |
|---|---|
| Owner-controlled signed boot, maintainable BSP, Linux drivers, power management | Selection gates; prove boot/suspend before comparing performance |
| CPU, RAM, durable storage, hardware root of trust, MMU, protected keys | Production Full essentials; validate against workloads and security configuration |
| Networking (Wi-Fi, optional cellular, BLE), RTC, low-power event wake | High priority; recover from connectivity loss; cellular is not required for every Full node |
| Screen, microphone, camera, audio, touch, physical stop/privacy controls | Product baseline depends on form factor; trusted consent must be available; a camera or screen is not compulsory for every Full node |
| NPU/GPU/high refresh/high-definition video/high-performance games | Not an initial competitive focus; retain integrated SoC units; expand on demand later |
| Always-on MCU/DSP | Prefer the existing SoC subsystem; discrete MCU optional. Authorized wake/listen/control only, no complete personal data store |

**[REQ-044]** Production devices MUST validate maintainable boot chains, hardware security, actual suspend/wake, essential drivers and update paths. Background tasks MUST NOT rely on permanently running models or unverified low-power network wake.

Production device procurement includes trust root, boot chain, update-support lifetime, driver maintainability and energy testing; an unlocked lab board cannot claim production-grade security. Development allows owner-authorized flashing; relocking supports confirmed user/organization trust roots, isolated keys and clearly indicated trust state. Unlock/relock must not silently retain incompatible security state; recovery explains data-wipe implications and risk. AP suspend does not keep every network connection online: RTC, low-power device events, trusted relays and authorized remote execution are separate wake paths; only local functions are guaranteed during disconnection. The previous 5000 mAh/3.85 V and 2–3-day endurance are prototype targets: 19.25 Wh nominal implies roughly 267–401 mW average, before conversion and reserve losses. Measure realistic task workloads, not benchmark marketing scores.

### 25.3 Storage designed for transaction state, not entertainment content

**[REQ-045]** Critical authority, transaction and lifecycle journals MUST persist before acknowledgement. Define quotas, recovery reserve, encryption, failure recovery and user-asset tiers; storage exhaustion must not destroy critical state.

Initial mobile design: one mature UFS device (or validated eMMC) plus logical isolation; no compulsory pair of large flash chips. A secure element protects keys, while MCU flash holds minimum firmware and wake schedules. Provide system recovery/A-B images, encrypted user data, versioned package content store, per-job temporary area, and reserved recovery/journal capacity. Home/professional nodes may use NVMe/NAS. microSD, USB and remote storage extend nonessential resources; never make an unavailable removable disk the sole authority database. Prioritize random I/O, endurance, power-loss durability, temperature, error rate and health alerts.

| Data class | Example | Durability and eviction |
|---|---|---|
| D0 critical control state | Identity, epoch, grant, submitted transaction/outbox, removal journal | Persist before acknowledgement; never evict to make cache space; fail closed on failure |
| D1 task state | Checkpoints, event cursors, run budgets | Commit at important steps; recover and retain per policy |
| D2 user assets | Source memory, documents, messages, reports | User/domain-owned; optional encrypted backup; export/delete by user, not component-owned |
| D3 derived data | Search index, embeddings, thumbnails | Source-versioned, rebuildable, reclaimable |
| D4 temporary data | Execution cache, downloads, sandbox temp files | Quota/TTL cleanup without damaging required active state |

D0–D4 denote durability classes here, not the sensitivity classes in §18. SQLite WAL and reliable sync are reference candidates; database assurances depend on actual flash/filesystem semantics. Reserve journal capacity before effects. When storage is full, evict D3/D4 and pause new transactions rather than discard D0. Test random power loss, full storage, failed updates, damaged indexes, restore and deletion propagation. Content addressing/deduplication occurs within authorized boundaries to avoid leaking cross-domain content existence. Hot storage resides on the terminal; warm storage on personal PC/Home; cold storage on NAS or user-selected end-to-end encrypted backup. Resource references and authorized queries avoid compulsory full copies. Synchronization is not backup; critical assets need versioned recovery drills.

### 25.4 Transaction benchmark

PTB (PAOS Transaction Benchmark) measures realistic mixes: light calendar/messages, 100,000-row spreadsheet, ordinary PDF/OCR, file organization, online service, long event waits, device replacement/power-loss recovery. Report local execution time separately from model/network waiting; CPU seconds, peak RSS, bytes written, Wh, tokens and actual cost, human interventions, and completion without incorrect side effects. Compare tiers with identical correctness, authority and workload. Freeze thresholds only after prototypes and user research. Core control and emergency stop must remain usable under stress.


<a id="s26"></a>
## 26. Minimal core, component specification, installation and removal

### 26.1 Requirements do not make three kinds of immutable software

| Level | Definition | Lifecycle rule |
|---|---|---|
| MUST (profile-required capability) | Required function/contract, e.g. identity, authorization, trusted updates and task state | Atomically replace with compatible implementation; cannot remove last working provider and break profile or recovery |
| SHOULD (reference distribution/product recommendation) | Default harness, light GUI, communication or Python; may be a shipment requirement for a PAD configuration | Defaults can be removed; user may accept a smaller product feature set with explicit impact |
| MAY (optional) | Browser, vector index, local LLM, specialist components | Independently install, disable, update, remove, reinstall; authorize on demand |
| MUST NOT (prohibited behavior) | Unauthorized execution, silent escalation, sandbox bypass, false security claims | No optional module, development mode or store substitution may relax these |

**[REQ-046]** Every platform/product feature MUST be classified as MUST/SHOULD/MAY/MUST NOT or an explicit conditional MUST. Preinstallation, required interface, required function and implementation choice must not be conflated.

Required interface does not mean a required brand, language, database or store, nor preinstallation. Full provides secure execution and component-management interfaces plus at least one working deterministic core task path. Specific harnesses, models, interpreters and services can be removed/replaced. A shipped assistant product must have working interaction and an agent reference implementation, but a user can remove it and select an alternative, or explicitly disable intelligence and retain the basic Core. Record profile requirements, product SKU and user installation state separately. Conditional MUST: a camera requires access control; remote models require egress authorization; third-party code requires real isolation and budgets; paid services require price and transaction confirmation. Micro without dynamic components offers controlled firmware updates, feature disabling and unpairing, not arbitrary removal of compiled firmware modules.

### 26.2 Component Manager and unified manifest

**[REQ-047]** Components MUST distinguish published artifacts from deployments; declare dependencies, version, ABI, provided/required features, permissions, resources, signatures and licenses. Installation grants no business authority.

Component Manager owns deployment records/dependency graph; Capability Manager owns published capabilities; Runtime Manager owns execution instances; Authority owns grants; Resource Manager owns user assets. Separate immutable published `package` (content/publisher) from `deployment` (node, domain/grants, state, active version, references, operation journal). A package may be a code-free remote adapter or firmware. A package can have multiple deployments without sharing their identities/grants. See `schemas/paos-components.schema.json` for the new manifest; it supplements the core DTOs, not a replacement for existing package records.

| Component type | Example | Trust/execution |
|---|---|---|
| core_provider | Storage/platform backend, trusted system service | Special TCB release track, strict review, maintenance mode, A/B and state migration |
| runtime | Python, WASM, Node, browser | Verified host, constrained process, per-task isolation |
| harness / model_adapter / skill | Agent engine, model connector, workflow | New identity; independent action grants; no security-policy mutation |
| capability / service_adapter | Document processing, API service | Local/remote execution; provider/version/domain-bound grants |
| experience / communication | UI, email, messaging | Controlled UI, sessions, data access and trusted consent |
| device_adapter / firmware | Sensors, protocol ports | Device compatibility and trust evidence; physical interlocks |
| store / index / storage_provider | Distribution, search, backup | Replaceable; data ownership, encryption and export constraints |

Manifest includes `component_id`, version, publisher, artifact digest, type, target Profile/architecture/ABI, `provides/requires`, dependency constraints and locked resolutions, requested permissions, CPU/RAM/disk requirements, security features, signature/SBOM/license references, migration version, revocation and removal-hook declarations. Manifest is input, not authorization or proof. Dynamic install/remove hooks run under ordinary untrusted-code isolation; Core does not run arbitrary community package scripts as root. First install, first business grant and enablement are separate. Active executions pin artifact digest and deployment ID; same-name substitution cannot hijack prior grants.

### 26.3 Installation and upgrade transactions

**[REQ-048]** Component install/update MUST plan, verify, stage, atomically activate and recover from failure; pin versions/dependencies, reapprove escalation and never restore invalid grants on rollback.

Install: discover candidates (local/community store/direct repository) → resolve dependencies and platform compatibility → present install/permission/price/disk plan → user or pre-authorized rule approves → download and verify trusted metadata, signature, digest, version and revocation → stage → constrained self-test → atomically register version → default unauthorized → explicitly enable and issue needed business grants. Dependency graph must be acyclic or have explicitly supported verifiable cycle handling; first version rejects cycles and returns `DEPENDENCY_CONFLICT` for incompatible versions. Different domains/ABIs may coexist in isolation. Record download cache and shared dependency reference counts. Crash recovery replays incomplete deployment journals; never report an unknown operation as successful.

Upgrade stages/verifies/migrates before activation. Running jobs pin the prior version; a security update may quarantine it and migrate or pause work. Compatibility changes require replanning; expanded permissions require reauthorization. Rollback cannot restore revoked grants, keys, identities or old policy epoch. Revoked vulnerable versions cannot be re-enabled; for incompatible data formats restore verified snapshots while retaining subsequent transaction records. A Core provider replacement requires compatible fallback/recovery, not ordinary untrusted component installation privileges.

### 26.4 Uninstall is a first-class system operation

**[REQ-049]** All dynamic optional components MUST support user-visible disable and uninstall. Removal rejects new starts, handles dependencies and pending jobs, revokes deployment grants, terminates execution and reclaims unreferenced artifacts; preserve user data and essential audit by default.

Users list all installed items (including defaults, dependencies, disk usage, grants, task references and source), preview with `component.plan_remove`, and choose disable, uninstall, orphan-dependency cleanup or export followed by deletion of user data. Removal:

```text
plan_remove -> check required providers/dependents/active runs
 -> choose substitute | drain | migrate | cancel safe work | block
 -> durable removal intent -> deny new starts + unpublish capability
 -> reconcile pending effects + close subscriptions/leases/sessions
 -> revoke component-scoped grants/credentials -> terminate isolated processes
 -> detach deployment -> decrement dependency references
 -> delete unreferenced executable/cache/sandbox data -> removal receipt
```

Active runs, scheduled tasks and unsettled transactions cannot silently disappear. For unknown external outcomes, preserve component-independent journal and status-query path; removal does not mean success/cancellation. If safe cleanup cannot complete, enter `blocked` with reasons; security incidents permit immediate quarantine with reconciliation state retained. Removing one domain's deployment must not delete code/assets referenced by another domain. Irreversible user data deletion requires separate approval; by default preserve user resources, memories, reports, grant history and essential transaction/audit records, detach active authority, and allow a new component to access them only under fresh grants. Cache and component-private temporary data cleanup is not user-asset deletion. Uninstall ≠ cancel service subscription ≠ revoke external account ≠ unpair device ≠ delete all history; separate flows and external receipts are required.

**[REQ-050]** Removal MUST be auditable and recoverable; never delete the last required provider, destroy another domain’s referenced dependency or hide unknown external effects. Reinstall with new deployment identity and fresh grants. Subscription cancellation, data deletion and unpairing are separate.

Disable is distinct from uninstall: deny new invocations and revoke or suspend deployment-scoped grants, retaining artifacts and configuration; re-enable still requires validation and authority under current policy.

Deployment states: `staged -> installed_disabled -> active -> draining -> disabled -> removing -> removed`. Failures can enter `quarantined` or `blocked`; recovery revalidates signature, dependencies and permissions. `removed` is terminal for this deployment. Reinstallation creates a new ID/identity without historical grants. After crash, restore from deployment journal; no stale registry may discover/start an item after removal begins. Actual cancellation of external effects requires executor/provider confirmation. For required functionality or active dependents, block, substitute or stop dependents with explanation. The last MUST provider cannot be removed directly; a user may replace it with a compliant implementation or explicitly downgrade to a different valid Profile, never falsify CTS. Show actual reclaimed space; shared dependencies may remain.

### 26.5 Decouple components and stores

Candidate API: `component.list`, `component.resolve`, `component.plan_install`, `component.install`, `component.enable`, `component.disable`, `component.plan_remove`, `component.remove`, `component.update`, `component.rollback`, `component.gc`, `component.status`. Underlying `package.*` handles artifacts and validation and must not bypass deployment lifecycle. Support multiple stores, owner-configured signing sources, LAN repositories, offline signed packages and source builds; local execution/removal must not require an official account. See §29.


<a id="s27"></a>
## 27. Local code execution, resource budgets and distributed compute

**[REQ-051]** Full MUST expose secure code-execution management and a deterministic execution path. Specific Python/JS/WASM runtimes are optional/removable; dependencies use controlled installation and generated code never runs with host privilege.

A model selected under §42 may interpret requests, plan or generate code. The local CPU still executes Python, SQL, document parsing and OCR. Authorized Edge/PC/Home/cloud nodes perform specialist compute. Online models do not remove the need for general-purpose compute. Full provides compute interfaces, cancelable job budgets, isolation and trusted state commits; CPython, Shell, Node.js, WASM, Browser and JVM are installable/removable implementations. Python may be the Standard default recommendation, not a normative dependency. A Python venv isolates dependencies, not hostile code. Candidate Full runtime is Linux/glibc ARM64 to reuse common native extensions; match ABI/architecture/Python/wheel tags. Do not auto-run unverified `pip install` or build third-party packages as host root. Resolve missing dependencies via the controlled package manager, pin versions and digests, build artifacts on a separate low-privilege build node when needed.

```text
LLM code proposal -> Harness -> compute.submit -> authorization + placement
 -> resolve approved runtime/dependencies -> prepare isolated input snapshot
 -> journal job + start restricted runner -> monitor -> validate outputs
 -> commit approved resources -> return job receipt (not just stdout)
```

**[REQ-052]** The compute executor MUST enforce CPU, memory, deadline, disk, process and network budgets, restrict inputs/outputs and credentials, reserve Core resources and safely terminate over-budget work.

Compute Manager selects nodes by runtime/ABI, verified security features, domain/egress policy, CPU/RAM/disk/network, temperature, power, deadline, cost and risk. Estimate before execution, monitor during execution; arbitrary script complexity/termination cannot be perfectly predicted. Linux reference: separate unprivileged UID, mount/network namespaces, cgroups v2 (CPU, memory, PID), seccomp, MAC/LSM as configured, no host keys/container-control sockets, controlled file descriptors, read-only runtime/input and quota-limited output. Limit memory, CPU time, wall-clock, PID, disk, network, output, concurrency and total model fees. Reserve resources for authority/security controls. Enforce limits at the actual executor, not via harness goodwill. Terminate process tree on excess, record cause, protect unresolved effects; stopping a process is not canceling an external transaction. High-risk effects use brokers only.

| Initial ordinary-job budget (adjustable) | Value/policy |
|---|---|
| CPU | 2-core equivalent quota; CPU time and wall-clock separate; `cpu_quota_millis=1000` represents one logical CPU equivalent |
| RAM | 512 MiB; re-estimate for larger libraries/documents |
| Wall-clock | 60 s; explicitly approve/schedule long jobs |
| Temporary output | 1 GiB, limit stdout and file count |
| Child processes | 16, no host privileges; networking off by default |
| Authority | Specific input refs, output directory, domain; remote model data access separately authorized |

**[REQ-053]** Distributed compute MUST validate nodes, runtime, data ownership, egress and cost authority; reuse Task/Run/Grant/Checkpoint and avoid blind migration or retry when outcomes are unknown.

Distributed compute uses existing Task/Run/Invocation/Grant/Checkpoint rather than separate task ownership. Prefer local or owner-configured trusted nodes; remote jobs require explicit data transfer and cost authorization, minimum data, encrypted transport, independent executor identity, bounded returned resources and audit. No automatic execution on unauthorized cloud nodes. When no eligible node exists, return `UNAVAILABLE`, reduce task scope or request consent. No transparent migration promise for arbitrary running Python processes; resume only from portable checkpoints or deterministic replay with reconciled effects. `examples/component-fixture.json` contains a fictional Python deployment, constrained Excel job and mock removal plan.

Candidate API: `compute.submit`, `compute.status`, `compute.cancel`, `compute.logs`, `compute.artifacts`, `compute.estimate`, `compute.placement`. Return job/run/invocation IDs, budget, execution node and status; validate output format/size/authority before committing to Resource Store. Removing a runtime may trigger replanning; historical job records remain auditable. Without a model or network, pre-authorized deterministic scripts, tasks and communications queues continue as supported; model API is not a local boot dependency.


<a id="s28"></a>
## 28. AI-native communications, essential software and transition ecosystem

### 28.1 Rebuild software rather than merely adding chat to legacy apps

**[REQ-054]** Essential software MUST provide open capability interfaces and necessary manual interaction. Launch prioritizes task communication and documents; primary-terminal claims require validated essential software and hardware services.

Capability + task + resource remain the fundamental PAOS software abstractions. Visual, social or real-time experiences can have stable dedicated UI. Communication, contacts, calendar, files, notifications, documents and payment entry points require open interfaces and replaceable implementations. First assistant device prioritizes email, messaging, notifications, calendar and task center; cellular calls/SMS depend on product/network compliance. Before positioning the second stage as a primary terminal, validate promised calls, emergency communications, accessibility, account recovery and payments. Do not replace all manual controls with agent-generated chat interfaces.

| Essential software | Native capability examples | Initial delivery and expansion |
|---|---|---|
| Communication | contact.resolve, message.send, message.read, call.start, call.answer | Email/open-protocol reference client; cellular and community ports later |
| Calendar and contacts | calendar.query, calendar.propose, contact.share | Local data, open sync adapters, manual editing |
| Tasks/notifications | task.status, interaction.notify, notification.ack | Task center, pending approvals, urgent channels and do-not-disturb |
| Files/documents | resource.read, document.parse, document.export | Basic reading/editing/scanning, specialist community packages |
| Network/browser | network.request, browser.session | API first, controlled web compatibility; no arbitrary session hijacking |
| Payments/mobility | transaction.quote/approve/submit/status | Mock first; compliant providers, manual confirmation and reconciliation later |

### 28.2 Communication architecture and identity boundaries

**[REQ-055]** Communication MUST distinguish account, contact, domain, origin, draft, send and receipt. Separately authorize agent reading, sending, attachments, identity and egress; abuse controls and delivery state must be visible.

Communication is an optional component family and standardized capabilities, not part of minimum TCB. Production PAD may require one replaceable implementation in its shipment baseline. Unified message object includes account/provider, conversation, sender/recipient, message_id, thread, time, type, attachment resource ref, E2EE indicator/verification state, delivery receipt, origin (human/agent/automation), visible domain and content-access policy. Independent service credential broker manages accounts; PAOS identity is not automatically a third-party account identity; verify contact mappings explicitly. People can send, answer calls, mute, block and inspect delivery directly. Agents may propose summaries, drafts, scheduling and authorized send operations, not impersonate a person to obtain new authority. Confirm actual recipient, content, attachments, account and fees; first-time/high-risk recipients follow policy. Anti-spam, rate limits, reporting, blocking strangers and abuse prevention combine provider responsibilities and local policy. OTPs/authentication codes, login sessions and high-sensitivity contents are unavailable to unauthorized models/harnesses by default.

Incoming event → trusted account adapter → dedup/source verification → domain message storage → local notification policy → optional agent summary/draft → user/preauthorized rule → outbox → send → receipt/reconciliation. Human messages and agent drafts are distinct; draft is not sent. Distinguish queued/sent/provider_confirmed/delivered/read (where provider supports them)/failed/outcome_unknown. Queue offline, query status and retry carefully on reconnection. Multi-device read states can merge; sending and grant revocation require explicit authority and idempotency/reconciliation. Family chat is not the whole Family Memory. Messages remain scoped to authorized conversations/domains; contact data and attachments across personal/family/work domains follow §15 isolation.

**[REQ-056]** Communications MUST accurately represent encryption, endpoints and third-party processing; never silently expose plaintext to models/bridges or claim universal calling, SMS or emergency support.

Reuse reviewed encryption implementations. Matrix is an open federated messaging reference candidate (protocol/SDK pending ADR). MLS RFC 9420 is a candidate for group key establishment, not a complete messaging product or mandatory Matrix implementation. Email, SMS, ordinary calls and some bridges are not inherently E2EE; UI must show actual security properties. E2EE decryption occurs at authorized endpoints; sending content to cloud LLMs, plaintext bridges, adding agent endpoints and backup/recovery of group keys require explicit data permissions and user/conversation policy. Do not claim original security properties are unchanged. Calls/SMS depend on modem, carrier/IMS, regional certification, SIM/eSIM and emergency service testing. Prototype does not claim emergency calling; manual emergency calling must not rely on LLM where supported, and absent support must be clearly disclosed.

### 28.3 Connect the new ecosystem to the existing world

**[REQ-057]** Third-party integration MUST respect authorized interfaces, authentication and protocol boundaries. Separate native ecosystem from optional compatibility/migration paths; no closed app is a Core dependency.

Use open protocols, officially authorized APIs and partner adapters. When APIs are absent, offer optional isolated browsers, manual handoff, standard import/export or authorized delegation to existing devices. Do not assume WeChat, iMessage, banks or arbitrary Android/iOS apps are accessible. No bypass of provider authentication, access controls or protocol restrictions. A compatibility layer may be a future optional component (e.g. appropriately licensed Android containers/remote capabilities on existing devices), not the main app abstraction or part of Core TCB. Clearly report unsupported integrations. Rebuild native communication, office, mobility and payment experiences using capability standards while coexisting with and migrating from legacy apps. Prioritize native implementations by user demand, openness, network effects, maintenance and compliance risk.


<a id="s29"></a>
## 29. Open community, open standards, compatibility and business ecosystem

### 29.1 Openness is a system constraint

**[REQ-058]** Specifications, SDK, reference Core/platform, CTS, key build tools and export formats MUST be open under explicit licenses. Permit community implementations, ports, forks and self-hosted services/stores without compulsory official hardware or accounts.

PAOS must publish specifications, SDKs, reference Core/platform implementation, compatibility tests, data-export formats and key build tooling as source so developers can audit, build, port, modify and implement compatible components, with explicit open licenses granting those rights rather than source viewing alone. Permit community distributions/hardware ports, self-hosted services, stores, relays and model connectors. No exclusive signing service or compulsory official hardware purchase may block compatible implementations. Branding and production certification can be governed separately from the right to use the open protocol. User data, private keys, real credentials, third-party proprietary drivers or commercial service implementations do not become public because standards are open. Proprietary optional components may coexist but cannot create irreplaceable Core lock-in.

[ADR-020](../adr/ADR-020-publication-license.md) records Apache-2.0 for the original repository materials in its scope. Third-party dependencies retain their own terms. Use SPDX or CycloneDX inventories to record versions, licenses and redistribution obligations. Review hardware rights separately under §37. Hardware, professional services, enterprise support, optional hosting and transparent market fees can fund maintenance.

**[REQ-059]** The community MUST have public proposals, version governance, contribution/security review, vulnerability reporting and sustainable release processes; licensing, release trust and governance decisions have accountable owners and records.

Suggested governance: public RFC/PEP-style proposals and ADRs; separate maintainers for spec, implementation, SDK and CTS; public review and migration period for significant protocol changes; public namespace/version rules supporting community/vendor private namespaces; maintainer merge permissions, conflict-of-interest disclosure and reviews; a future independent foundation/technical committee is optional. Core security, crypto and update changes require extra review, signed releases and reproducible test evidence. Public issues/roadmap, contributing guide, conduct policy, private vulnerability reporting/coordinated disclosure, long-term support plan. AI-generated community code does not waive contributor responsibility, license checks, tests or security review. Separate release keys from maintainer access with least privilege and multiparty review. Incidents can revoke publishers/artifacts while preserving user data and alternatives. Stores cannot grant system privileges themselves.

### 29.2 Three parallel ecosystem paths

| Path | Community/partner responsibility | PAOS team responsibility |
|---|---|---|
| Native essential software | Communication, documents, calendar, UI, localization, accessibility | Protocols, reference implementations, stable SDK and security boundary |
| Hardware and runtimes | Linux/RTOS ports, sensors, Python/JS/WASM, drivers | Profile/KAL/HAL/RAL/TAL/SAL, hardware compatibility and test vectors |
| Commercial capabilities | Mobility, shopping, payment, office, vertical services, models | Open capability contracts, replaceable market, transaction and authority standards |

**[REQ-060]** Compatibility definitions and CTS MUST distinguish required and declared optional functions, platform and security features. All distribution sources follow the same verification, authority and revocation rules; certification is separate from open implementation rights.

Learn predictable API behavior from Android CDD/CTS, while covering multiple kernels, profiles and extensions. `PAOS Compatibility Definition (PCD)` defines MUST/SHOULD/MAY and product baselines. `PAOS CTS` tests mandatory profile functions plus declared optional ones; independently verify security evidence/hardware certification, never equate self-test with production certification. Components supply reproducible tests for declared architecture, ABI, features and SDK version. Third-party implementations are allowed without assuming equal security classes; reject false feature/capability claims. Community stores, official stores and direct installs use trusted metadata, signatures, dependencies, licensing and security validation. Learn version/expiry/rollback/freeze defenses from TUF; signatures are not proof of safety. Users choose trusted publication sources; production policy cannot automatically weaken verification. Markets can earn revenue without mediating every local call; ranking, payment and subscription entitlement are not grants.

### 29.3 Ecosystem bootstrap

P0: public SDK/examples, developer boards and simulator, CLI/runtime, reproducible starter projects (temperature sensor, Excel, mock mail/calendar, third-party harness); contribution issues and CI vectors. P1: open essential communication/document UI, component store/direct install, multiple independent publishers and cross-kernel CTS; invite a second provider/harness implementation. P2: service provider/OEM contracts, production compliance and security audit, stable APIs and version support; release, vulnerability repair and compatibility governance without dependence on one maintainer. Network effects and partner willingness are core business risks; publishing specifications alone does not guarantee users/developers.


<a id="s30"></a>
## 30. v0.2 delivery strategy, risks and engineering priorities

**[REQ-061]** The roadmap MUST distinguish platform conformance from product readiness. Validate the assistant device, primary terminal and general-purpose platform in stages. Mobile readiness criteria MUST NOT block unrelated hardware ports. Launch scope MUST NOT permanently restrict the ecosystem.

| Product gate (above technical gates in §22) | Exit criteria |
|---|---|
| V0 Specification/Core | Freeze authority, lifecycle, DTO/IDL; minimal Core/CLI, power-loss/full-storage tests; deterministic tasks without LLM |
| V1 Assistant prototype | Independent Linux image, at least two harness adapters, Python install/uninstall/reinstall, dual-kernel Micro CTS, single-device and family sharing; online APIs and offline experience |
| V2 Assistant product | Real BSP, production secure boot/update, power/script/storage PTB, open developer tools, essential communication/documents, cost/support validation; coexist with existing phones |
| V3 Primary-terminal candidate | Mature communications/calendar, regional cellular/emergency testing where claimed, compliant payment/mobility/identity services, accessibility, data migration and retention |
| V4 Open general-purpose platform | Multiple OEMs and community distributions, service coverage and sustained security maintenance. Mobile replacement claims require evidence from everyday use as a primary device. |

V0–V4 assess product readiness. G0–G7 track engineering evidence. Mobile replacement criteria apply to that product claim only. Desktop, server and embedded ports retain their own applicable requirements. No delivery dates or market share are promised.

**[REQ-062]** Key design/product risks MUST have measurable exit criteria. Validate value via transaction correctness, cost, energy, resources and user experience, recording environment and sample.

| Main risk | Early validation/exit |
|---|---|
| Closed mobile BSP/power/baseband | Select bootable maintainable boards first; actual suspend/wake, drivers and signing tests; non-cellular assistant first if necessary |
| Insufficient script performance/RAM | PTB across tiers on identical tasks; reserve Core resources; authorized offload without making premium experience a core prerequisite |
| Extension destabilizes system | Dependency/version locks, install/remove fault injection, pending transaction recovery, deny by default; separate Core replacement track |
| Online API cost/latency/outage | Multiple models, demand-driven calls, budget and egress control; deterministic tasks, cache and offline degradation; no promise all AI works offline |
| Communication network effects | Interoperable communications/documents first, open SDK; partnerships/bridges depend on third-party rights, surface missing capabilities |
| Supply-chain/community security | Open review, signatures, SBOM, reproducible build goal, isolation, revocation and alternatives; stores do not grant authority |
| User sovereignty/backup | Domain isolation, separate device keys, export/restore tests, assets survive removal; no CRDT merging of authority revocation |
| Cost/sustainability | Measure hardware and long-term API/service expenses, task value, reliability and retention; paid options do not block local Core |

### New ADRs (pending approval)

| ADR | Decision | Status |
|---|---|---|
| ADR-015 | Assistant entry, mobile product goals and separation of product tiers from Profiles | proposed |
| ADR-016 | Separate package/deployment, install/remove journal, dependency/replacement policy | proposed; freeze IDL |
| ADR-017 | Candidate Python/Linux ARM64/glibc, isolation and compute placement | proposed; benchmark/security tests |
| ADR-018 | PAD hardware gates, low-power event paths, storage retention | proposed; BSP/prototype needed |
| ADR-019 | Native communication, E2EE/open protocols, cellular and third-party interoperability | open; protocol and compliance |
| ADR-020 | Repository licensing and public developer preview | Accepted for original repository materials. Governance, signing roots, branding and compatibility programs remain separate decisions. |

**[REQ-063]** Specifications, bilingual text, machine contracts and acceptance tests MUST be versioned together. Static validation MUST NOT be represented as completed system, device, security or business validation. Unfrozen decisions retain ADRs.

v0.2 retains the 16 core record schemas (0.1) from v0.1 and adds separate component/deployment/compute/communications example schema 0.2, API catalog, product tiers and lifecycle contracts. `schema_version` and architecture version evolve separately; old core shapes are readable, but old device feature claims do not pass the v0.2 Profile automatically. JSON contracts are design-level data definitions, not implemented RPC, enforced authority, cryptography or system behavior. During migration validate new profile features; report missing features, never synthesize security evidence from fields. All acceptance cases remain `not_run`; static verification checks structure, references, requirements and fixtures only. Full RPC parameters, authorization matrix, platform CTS implementation, cryptographic review, deployment crash recovery, communications protocols, BOM, device energy and business validation remain engineering work. No production-readiness claim without actual test evidence.

### Additional technical references (design references, not integrated dependencies)

- Android Compatibility Program: https://source.android.com/docs/compatibility/overview — compatibility definitions and tests for OEM diversity, not an Android dependency.
- Matrix: https://spec.matrix.org/latest/ — candidate open communications protocol.
- RFC 9420: https://www.rfc-editor.org/info/rfc9420/ — candidate group key establishment, not a complete communication system.
- The Update Framework: https://theupdateframework.github.io/specification/latest/ — secure update metadata, rollback and freeze defenses.
- SPDX: https://spdx.dev/ — open standard for software inventory, licensing and supply-chain information.

These additional references were checked on 2026-12-07; pin precise upstream versions in implementation ADRs.

<a id="s31"></a>
## 31. Language and runtime strategy in the AI era

**[REQ-064]** The reference implementation MUST declare preferred languages, alternatives, trust level and introduction stage per module. Language choice is an implementation decision, not an admission restriction on the open PAOS protocols.

**[REQ-065]** Security- and resource-critical modules MUST be selected according to threats, target hardware, runtime overhead, ecosystem maturity and verifiability. AI generation speed, language popularity or successful compilation MUST NOT replace security and correctness evidence.

### 31.1 Four strategic languages, one system semantics

PAOS spans multiple languages, kernels and devices. Language choices should support affordable assistant devices, low power, long service life and independent ports. Transaction correctness, authorization, recovery and local CPU execution take priority over gaming and large local models at launch.

| Language | Preferred role | Constraints and trade-offs |
|---|---|---|
| Rust | Trusted Full/Linux Edge Core, scheduling, components, brokers, IPC and storage | Native compilation, ownership and types aid review; asynchronous complexity, build time, unsafe and FFI still need governance |
| Python | Reference harness, skills, data/documents, AI retrieval and evaluation | Mature AI/scientific ecosystem; interpreter, dynamic dependencies and native extensions consume resources; isolate and make removable |
| TypeScript | Ordinary transaction UI, service adapters, second harness and SDK | Type checking and Web ecosystem lower community barriers; account for runtime/rendering overhead and validate runtime inputs |
| C | Micro SDK, RTOS, vendor drivers and ABI | Reuse MCU ecosystem, control memory and timing; rigorously test manual memory, concurrency and boundaries |
| C++ | Reuse graphics, media and specialist libraries | Do not rewrite mature libraries for uniformity; review FFI and dependencies |
| Go | Optional relay, cloud services or evaluated alternatives | Simple development and mature networking; measure GC, runtime memory and latency instead of assuming it is slower than Rust |
| SQL / Shell / declarative config | Persistence, builds, deployment and controlled task definitions | Parameterized SQL and migration tests; shell is not final authority; declarative workflows still require grants |

Rust is the default official reference Core implementation, not a mandatory language for every platform or implementation. Safe Rust imposes compile-time constraints on certain memory-safety failures, but does not prove policy, cryptography, state machines or distributed business correctness; unsafe and C/C++ libraries can introduce memory unsafety. Go's GC does not automatically make a product unusable. A Go alternative can be approved by ADR if real resource and maintainability evidence warrants it. Python/TypeScript are effective for business logic, but fast AI generation does not justify giving a replaceable harness authority.

### 31.2 AI coding agents change development cost, not physics or security

Evaluate repair cost after code generation, compiler feedback, executable tests, dependencies, context size, maintainability, and deployed CPU/RAM/energy. Compilers, static checkers and independent test oracles are feedback tools for the agent loop, not security certifications. Compiler feedback, examples and AI collaboration can mitigate Rust's learning curve; results differ across models, tasks and harnesses, so no language is presumed to have the highest AI correctness. Repository activity, AI participation in PRs and datasets such as SWE-bench do not establish PAOS language rankings. Section 35 defines project-specific evaluation. No PAOS comparative language measurement exists yet.

Begin with the fewest officially maintained toolchains; matrix alternatives do not require simultaneous adoption. Reuse mature implementations. Select by module trust boundary, not arbitrary per-function language mixing. Open capability and package contracts do not impose the same language, framework or code generator on third parties.

<a id="s32"></a>
## 32. Module-level language choices and deployment boundaries

**[REQ-066]** Authoritative behavior for authorization, tasks, components, resources and persistence in reference Full/Linux Edge MUST be enforced by reviewed trusted implementations. Rust/SQL are the preferred choices; alternatives require equivalent CTS and security evidence. Final decisions MUST NOT be delegated to a harness or plug-in.

**[REQ-067]** Intelligence, model adapters, skills, retrieval strategies and experiences MUST be independently replaceable. Absence or removal of optional Python, TypeScript or other runtimes MUST NOT break core deterministic transactions, authorization or recovery.

**[REQ-068]** Reference Micro implementations MUST share platform protocol semantics, capabilities and security vectors. C is preferred to reuse mature vendor SDKs/drivers; full Core, dynamic scripts and identical binaries are not required. Alternative Rust/C++ backends must pass the same applicable CTS.

**[REQ-069]** Trusted authorization, credential, transaction and emergency-control interfaces MUST remain independent of untrusted content and optional UI runtimes, presenting actual operations and bound consent via a trusted path. An ordinary WebView does not automatically provide this guarantee.

### 32.1 Trust boundaries and deployment units

Separate trusted Core, controlled platform backends, replaceable intelligence/application components and independent build/development tools. Rust Core runs in Linux userspace, reusing kernel process, memory, scheduling, network and driver mechanisms rather than rewriting the kernel. Logical services may start inside a reviewed daemon; gradually isolate authority, credentials, network and execution brokers into processes according to the threat model. Never merge privileges just to facilitate language interoperability. Trust labels in the matrix describe design responsibilities, not implemented or verified isolation. `trusted` denotes authoritative code; `platform_trusted` a platform trust boundary; `trusted_host` a reviewed runtime host (guest remains untrusted); `constrained` a restricted service; `mixed` requires distinct trusted/untrusted paths; `external` has no automatic local authority; `client` is only a client; `build_only` should not be preinstalled by default; `untrusted`/`untrusted_runtime` run within isolation. Gates indicate proposed first introduction, not completion.

### 32.2 Complete module matrix

Preferred languages and alternatives are ADR-022 proposals. A module may be replaced after equivalent evidence is accepted, without weakening Core contracts. Machine-readable version: `language-matrix.json`.

| Module ID / name | Preferred | Alternatives | Trust / Gate | Rationale |
|---|---|---|---|---|
| `identity` Identity and device identity | Rust | Reviewed equivalent | trusted / G1 | Typed IDs, authenticated context, independent keys; reuse crypto libraries |
| `policy` Authority and policy engine | Rust | Go after evidence | trusted / G1 | Default deny and deterministic checks; no LLM in final decisions |
| `domain` Domain and membership | Rust + SQL | Reviewed equivalent | trusted / G1 | Membership, ownership, cross-domain grants and atomic changes |
| `capability` Capability registry and discovery | Rust | Go after evidence | trusted / G1 | Schema validation, versions and permission-filtered discovery |
| `component` Component and dependency manager | Rust | Reviewed equivalent | trusted / G1 | Deployment identity, dependency DAG, install/removal journal, rollback |
| `task` Task/run/invocation state machines | Rust + SQL | Reviewed equivalent | trusted / G1 | Typed states, transactional commits and failure recovery |
| `scheduler` Scheduler and event bus | Rust | Go after evidence | trusted / G1 | Monotonic time, backpressure, bounded queues and priority |
| `journal` Transaction, outbox and reconciliation | Rust + SQL | Reviewed equivalent | trusted / G1/G5 | Durable intent, idempotency, unknown outcomes; external effects mock first |
| `storage` Storage manager and quotas | Rust + SQL | Reviewed equivalent | trusted / G1 | Durability, reserves, lifecycle and power-loss recovery |
| `resource` Resource and asset access | Rust | Reviewed equivalent | trusted / G1 | User assets independent of components, least-privilege file access |
| `memory` Authoritative memory store | Rust + SQL | Reviewed equivalent | trusted / G1/G3 | Source records, access, versions and deletion; separate retrieval |
| `runtime` Process and sandbox manager | Rust + OS primitives | C or reviewed equivalent | trusted / G3 | Platform-enforced namespaces/cgroups/LSM as appropriate; not language alone |
| `compute` Compute resource and placement | Rust | Reviewed equivalent | trusted / G3/G4 | CPU, RAM, time, energy, data authority and remote delegation |
| `network` Network and egress broker | Rust | Reviewed equivalent | trusted / G1/G3 | Control destinations, rates, requests and data egress |
| `credential` Credential broker and secure storage | Rust + audited platform libs | C via narrow reviewed FFI | trusted / G1/G3 | Use keys on behalf of clients; never return raw secrets to scripts |
| `model_gateway` Model gateway and budget | Rust | Reviewed equivalent | trusted / G3 | Authorization and credentials remain in gateway; adapters cannot widen egress |
| `audit` Audit and evidence | Rust + SQL | Reviewed equivalent | trusted / G1 | Tamper-evident evidence, restricted access and data minimization |
| `device` Device management and pairing | Rust | Reviewed equivalent | trusted / G2 | Pairing, negotiation, replay defense and revocation |
| `sync` Sync, leases and backup/recovery | Rust | Go or reviewed equivalent | trusted / G4 | No arbitrary merge of authoritative state; distinguish data from keys |
| `linux_platform` Linux KAL/HAL/RAL/TAL/SAL | Rust + C | Reviewed C++ | platform_trusted / G1/G2 | Reuse kernel, libc, drivers and hardware security interfaces |
| `micro_sdk` Micro protocol and SDK | C | Rust no_std / C++ | platform_trusted / G2 | Small memory, vendor SDK and negative protocol tests |
| `rtos_ports` FreeRTOS/Zephyr backends | C | Rust where supported / C++ | platform_trusted / G2 | Adapt tasks, timers, ISR queues and security features |
| `hardware_drivers` Drivers, firmware, real-time control | Existing C/C++ + Rust where supported | Vendor supported languages | platform_trusted / G2/G7 | Reuse BSP first, retain interlocks, platform review |
| `harness` Reference harness and agent loop | Python | TypeScript / Rust / other | untrusted / G3 | Fast iteration, AI SDKs; only brokered capabilities |
| `context` Context, multi-agent and retrieval strategy | Python / TypeScript | Rust / other | untrusted / G3 | Replaceable policy; Core owns state and authority |
| `model_adapter` Model format and provider adapters | Python / TypeScript | Rust / other | untrusted / G3 | Format conversion; egress and credentials brokered |
| `skills_data` Spreadsheet/PDF/science/automation skills | Python | Rust / C++ / other | untrusted / G3 | Reuse scientific and document ecosystem; sandbox execution |
| `skills_services` Web/API/business service skills | TypeScript / Python | Other SDK languages | untrusted / G3 | Existing web/API ecosystems, authorized invocation |
| `workflow` Declarative workflows | JSON + typed schema | Other approved DSL | untrusted / G3 | Bounded and auditable; not itself authority |
| `python_runtime` Python runtime | CPython (reuse) | Compatible reviewed runtimes | untrusted_runtime / G3 | Native extension ABI/target compatibility; independently removable |
| `js_runtime` JS runtime | Node.js candidate | Other compatible runtime | untrusted_runtime / G3 | API ecosystem and concurrent I/O; isolation and limits |
| `wasm_runtime` WASM runtime | Reviewed existing runtime | WAMR / Wasmtime candidates | trusted_host / G3 | Strictly authorized host imports; feature and ABI negotiation |
| `browser` Browser execution and web adapter | Existing engine + TypeScript/Python | Other isolated engines | untrusted_runtime / G3 | Authorized tasks only, on-demand, isolated and memory-limited |
| `shell` Controlled shell and system scripts | POSIX shell | Reviewed alternatives | mixed / G0/G6 | Separate build scripts from user sandboxes; no host root |
| `memory_intelligence` Memory compaction, embeddings and RAG | Python | Rust / TypeScript | untrusted / G3 | Proposals only; Core controls evidence, writes and egress |
| `index` Vector and full-text indexes | Rust / existing engine | Python adapters / other | constrained / G3 | Rebuildable indexes, not authoritative storage |
| `ui` Task center, ordinary UI and store | TypeScript + HTML/CSS | Qt/QML, Slint, Flutter, native | untrusted / G3/G5 | Accessible development, replaceable; measure actual WebView overhead |
| `trusted_ui` Consent, security center and emergency stop | Rust + reviewed native toolkit | Reviewed native path | trusted / G1/G7 | Trusted display/input; no model-generated approval logic |
| `generative_ui` Generative UI | TypeScript + validated UI schema | Other renderers | untrusted / G3 | Constrained declarative components; no automatic authority or arbitrary JS |
| `communication_state` Messages, contacts and outbox | Rust + SQL | Reviewed equivalent | trusted / G5 | Account/domain and draft/send/receipt separation |
| `communication_crypto` Message encryption and protocol | Rust + mature SDK | Audited C/C++ libraries | constrained / G5 | Reuse protocols; separately authorize E2EE plaintext export |
| `communication_adapter` Mail and communications adapters | Python / TypeScript | Rust / other | untrusted / G5 | Official interfaces and throttling; brokered credentials |
| `media` Audio, speech, camera and basic video | Existing C/C++/Rust libraries | Hardware SDK | mixed / G5/G7 | Transaction interaction, not gaming/high-end video; physical privacy |
| `native_graphics` Native rendering and display service | Existing C/C++ / Rust | Reviewed toolkit | mixed / G6/G7 | Validate graphics, memory and power on target boards |
| `cloud` Optional relay, store and sync services | Rust / TypeScript | Go / Java after evidence | external / G4/G5 | No mandatory cloud account or replacement of user authority |
| `sdk` Public multi-language SDKs | Rust / Python / TypeScript / C | Any conforming binding | client / G0-G3 | Generate/verify against one IDL; client has no final authority |
| `build` Toolchain, build and distribution | Python + Shell + declarative configs | CMake / Cargo / other | build_only / G0/G6 | Reproducible builds, independent image and signed release |
| `cts_eval` CTS, AI evaluation and benchmarks | Python + language-native tests | Other independent test tools | build_only / G0-G7 | Independent test oracle and reproducible evidence, no fabricated pass |

### 32.3 Required capabilities, default implementations and removable runtimes

Full must manage components, deterministic tasks, controlled execution and authorization, but need not preinstall Python, Node.js, WASM, a browser, React or local models. PAD Standard may ship CPython and the reference harness as recommended defaults; Essential can use on-demand installs, bounded concurrency and authorized delegation to deliver value; Pro can offer additional runtimes, faster CPUs and larger RAM. Product tiers must not reduce the security baseline. Before removal check last required provider, dependencies, active runs, unresolved effects and data ownership; deny new invocations, revoke deployment grants and release unreferenced dependencies. Retain user reports, task history, source memories and receipts (§26). Reinstallation requires fresh deployment identity and grants. Optional runtimes cannot become irreplaceable dependencies of emergency control, Core recovery or consent.

Reuse CPython/Node.js and other mature runtimes; do not invent interpreters. Full/Linux Edge targets include x86_64 and ARM64 Linux/glibc, with x86_64 also serving as the development baseline. Exact ABI and versions remain open. Python wheels must match interpreter, ABI and platform tags; native extensions can contain C/C++/Rust. For missing packages, use a trusted runtime repository/cache and verified platform-compatible artifacts; build source packages in a separate restricted environment, never let an LLM install as root. WASM/WASI may support portable capabilities; review host imports and do not claim it covers all Python packages, kernels or system calls. Micro runs trusted fixed firmware and declared capabilities. A bounded interpreter may be optional, but arbitrary untrusted code is not enabled by default. Hard-real-time ISR/control loops, watchdogs and interlocks do not depend on LLMs/harnesses.

### 32.4 UI and native software

Prefer TypeScript + HTML/CSS for ordinary first-generation experiences; React and other frameworks are replaceable reference components. Candidate renderers include lightweight WebViews or native toolkits; compare Qt/QML, Slint, Flutter and others on target hardware for startup, memory, touch latency and energy. Do not default to full Electron on low-power devices without measurements. Generative UI renders validated component trees only, not arbitrary scripts or approval semantics. Consent, transactions, security settings and emergency stop use a separate trusted path, potentially a separate trusted device. Rebuild calendar, messaging, documents and stores with open SDKs; native interfaces coexist with AI transaction APIs.

In communications, trusted state services manage identity, contacts, message status and outbox; reuse reviewed encryption and media implementations. UI, summaries, drafts and adapters may use TypeScript/Python. Sending, account credentials, egress and E2EE plaintext handling require separate grants. The LLM never owns real delivery status. Follow §28 restrictions on closed platforms, carriers and emergency communication.

### 32.5 Network services and distributed execution

Early optional relay, package indexes and developer services should reuse Rust/TypeScript where practical; introduce Go, Java or other languages only with scale, talent or cost evidence. No cloud service becomes a mandatory lifeline for local identity and tasks. The LLM generates code; Compute Manager handles authorization, isolation, budgets and placement. Target-node interpreters execute Python/JS scripts, and authorized PC/Home/Edge nodes can accept specialist computation. Check architecture, dependencies and checkpoint portability; do not transparently migrate arbitrary running processes.

<a id="s33"></a>
## 33. Cross-language contracts, SDKs and execution isolation

**[REQ-070]** Cross-language interfaces MUST use shared versioned canonical data definitions and a per-method IDL to be finalized, generating or verifying every SDK. Bindings MUST NOT independently reinterpret authorization, states, errors, numeric values or version semantics.

**[REQ-071]** Untrusted extensions MUST invoke capabilities through authenticated IPC, constrained network protocols or verified WASM host interfaces. FFI is restricted to reviewed boundaries explicitly admitted into the TCB; arbitrary native plug-ins MUST NOT be loaded into authoritative processes.

**[REQ-072]** Cross-language and cross-architecture implementations MUST share contracts for integer precision, money, time, bytes, defaults, unknown extensions, message limits, cancellation and errors, with bidirectional compatibility tests. Incompatible or unverified capabilities must be rejected or reported explicitly.

### 33.1 One canonical definition

The 134 semantic methods in `contract.json`, core schema 0.1 and component schema 0.2 retain their existing shapes. v0.5 adds no RPC and changes no wire protocol. JSON Schema describes data structure, not complete business authority. G0 WP-002 must still approve per-method IDL: request/response, authenticated peer context, domain/target/audience, grant/risk, resources, versions, inputs/outputs, transitions, concurrency/transaction boundaries, errors, quotas, deadline, cancellation, idempotency and unknown outcomes. Generate or verify Rust/Python/TypeScript/C SDKs against one IDL; never derive a real signing protocol from sample JSON. Generated code records source-contract/generator versions, and CI checks staleness. Application wrappers may differ but cannot reinterpret semantics.

```text
Canonical schema + method IDL (reviewed)
       |             |             |             |
    Rust SDK      Python SDK       TS SDK       C SDK
       |             |             |             |
       +-------- authenticated IPC / transport --+
                             |
                     PAOS trusted Core
                validate -> authorize -> dispatch
```

### 33.2 Process, FFI and WASM boundaries

| Mechanism | Use | Requirements |
|---|---|---|
| Unix socket + bounded structured RPC | Local Python/TS/Rust harnesses and CLI | ADR-007/012 freeze framing; OS verifies peer, socket path and handle access; never trust actor in body |
| Authenticated encrypted network | Multiple nodes, Micro and remote execution | Version negotiation, target binding, replay defense and necessary device-security evidence |
| C ABI/FFI | Reviewed kernel/driver/crypto libraries and performance-critical shared libraries | Define ownership, lengths, alignment, lifetime, threads, errors and unwind rules; review unsafe; no arbitrary plug-ins in Core |
| WASM host imports/WIT | Optional portable components | Freeze supported WASI/WIT version; minimal imports, bounded memory/time/resources; test runtime and host API vulnerabilities |
| Restricted subprocess | Python, JS, shell and native third-party tools | Real sandbox enforces files/network/devices/credentials/process quotas; venv/npm dependency isolation is not a security sandbox |

Trusted Core accepts structured requests from authenticated callers. Authority binds actual deployment, domain, task, target and grant; validation/decision binds actual executed arguments against TOCTOU. Third-party processes cannot open authoritative SQLite files, read credential stores or gain host control sockets through SDKs. Do not expose the mock CLI externally before peer authentication, framing, serialization and cryptographic configuration are reviewed. Encapsulate cross-thread/memory FFI in narrow adapters; do not allow panic/exception through an unspecified ABI; use agreed allocators for allocation/free. Memory safety is not authority isolation, and WASM does not replace authorization.

### 33.3 Cross-language consistency checklist (pre-IDL-freeze proposal)

- IDs use canonical strings/typed wrappers. Ordinary TypeScript Number cannot represent every integer above 2^53-1 exactly; choose a lossless encoding in the final IDL (bounded integers or decimal strings/binary encoding) with compatibility migration for legacy integer schemas. Never silently round. Money uses integer minor units plus currency, not floating-point currency amounts.
- Separate cross-node UTC timestamps and local monotonic deadlines; specify units, precision and clock uncertainty. Do not compare a remote monotonic clock directly. Cancellation is not rollback; reconcile unknown effects after timeout.
- Specify UTF-8, binary encoding, bounds, integer overflow, null/missing/empty, enums and unknown fields; reject duplicate JSON keys, wrong types and out-of-range input. Security ADR freezes signed-field encoding, canonicalization and algorithms.
- Negotiate protocol/schema/runtime ABI/features; reject unknown mandatory features; handle extensions only as specified. C SDK uses fixed-width types and explicit lengths/capacities. Never serialize a C struct's memory directly as a network packet or depend on endian, padding or compiler layout.
- Test the same vectors Rust↔Python, Rust↔TS, Rust↔C: bidirectional round-trip, wrong domain, invalid states, malformed lengths, extrema, revocation, cancellation, timeout and replay across x86_64/ARM64/applicable MCUs. Client timeout cannot manufacture a success receipt.

The following illustrates a proposed SDK surface, not a currently implemented Starter Kit RPC:

```python
result = await paos.capability.invoke(capability_id="cap:temperature",
                                      grant_id="grant:temp",
                                      arguments={"unit": "celsius"})
```

```typescript
const result = await paos.capability.invoke({
  capabilityId: "cap:temperature", grantId: "grant:temp",
  arguments: {unit: "celsius"}
});
```

SDK naming may be idiomatic; wire fields, authority and result semantics are identical. `grant_id` is not a credential; the authenticated channel, Core and executor verify real authority.

<a id="s34"></a>
## 34. AI-assisted engineering, toolchains and open-community quality gates

**[REQ-073]** Every supported toolchain MUST have reproducible build instructions, locked or auditable dependencies, version and target-architecture records, license and supply-chain checks. Package installation or build scripts MUST NOT bypass isolation and authorization.

**[REQ-074]** AI-assisted contributions MUST pass the same compilation, static checks, positive and negative tests, review and evidence tracking as human contributions. Weakening security contracts, deleting failing cases or fabricating results to pass tests is prohibited.

**[REQ-075]** Rust unsafe/FFI, C/C++ memory and concurrency operations, cryptography, authorization, persistence and external effects MUST receive additional risk review and applicable dynamic testing. Memory safety and static types cannot replace authorization isolation or protocol correctness.

### 34.1 Language toolchains and quality requirements

| Language/layer | Candidate tools | Minimum delivery checks |
|---|---|---|
| Rust | Cargo, rustfmt, Clippy, cargo test | Format, compile, lint, unit/integration/negative/security review; fuzz/Miri where appropriate; record versions, lockfile and target triple |
| Python | uv or standard venv, Ruff, Pyright, pytest | Locked dependencies and wheel hashes, types and lint, unit/end-to-end, isolated install; venv is not a sandbox |
| TypeScript | pnpm or approved equivalent, tsc strict, Vitest | Lockfile, strict types, lint, runtime validation for external input, component/end-to-end tests |
| C/C++ | CMake/vendor build systems, clang-tidy, compiler warnings, sanitizers | Host fuzz/ASan/UBSan where appropriate; physical target, interrupt context and memory peaks; host tests do not substitute for device tests |
| SQL | Versioned migrations, SQLite tests, backup/restore | Parameterized queries, foreign keys, atomic commits, power-loss/crash/disk-full and update rollback |
| Shell | ShellCheck, controlled build execution | Review commands, environment, paths and privileges; scripts cannot implicitly obtain host root |
| Go (optional) | gofmt, go vet, go test, race detector | Locked modules/toolchain, race and negative tests; measure GC, peak memory and tail latency |
| WASM (optional) | Versioned WIT, runtime verification, CTS | Limited imports, resource exhaustion, hostile guests, ABI and platform validation |

These are candidates, not mandatory immediate installs or additional device dependencies. Freeze versions by ADR and reproducible build review; separate development/CI and product runtime dependencies. Each component declares auditable manifest, SBOM, dependency tree, build environment, target architecture, signatures/digests and security feature requirements. Minimize Core dependencies and native boundaries; review license, vulnerability, update and rollback before release. Dependency install scripts need authorization, isolation and budgets, and cannot read user credentials.

### 34.2 AI engineering loop

```text
REQ + ADR + bounded task + fixtures
         -> Agent implementation
         -> compile / typecheck / lint
         -> independent positive / negative tests
         -> review of threat, state and dependencies
         -> real device / fault tests when applicable
         -> evidence + traceability + reviewed PR
```

Codex/other coding agents can plan, code, test and fix, but maintainers own architecture, approve boundaries and review changes and evidence. Split work into small vertical slices with scope, non-goals, failure criteria and REQ/CTS links. AI cannot change tests to hide vulnerabilities, skip unavailable tools silently or mass-generate placeholder modules as completed work. Record build failures, missing tools, failed sandbox tests and unfinalized protocols as blocked/not_run. Write independently checkable vectors before security-sensitive implementations; do not use the same AI-authored logic as the only oracle. Privilege expansion, crypto, unsafe/FFI, runtime hosts, persistence, real side effects and trusted-UI changes require additional review, migration/rollback and real negative tests.

### 34.3 Monorepo and open community

Keep Starter Kit's Rust workspace, `spec/`, `platform/`, `profiles/`, `components/`, `adapters/`, `sdk/`, `cts/`. Add implementations as needed under `intelligence/python-harness/`, `intelligence/typescript-harness/`, `applications/task-center/`, `applications/messenger/`, `applications/security-center/`, `components/runtimes/`, `sdk/{rust,python,typescript,c}/`, `benchmarks/`. These are proposed boundaries, not instructions to create empty projects or build every toolchain. Each component has its own manifest, version, dependency lock and local developer guide; unified CI runs affected toolchains plus common contract tests. Open SDKs, templates, reproducible examples and CTS let Web/Python/C developers participate without mastering all Core internals or Rust. Open licenses, patents, namespace and governance still follow ADR-020; this revision grants no license and publishes no repository.

<a id="s35"></a>
## 35. Language evaluation, hardware benchmarks and engineering rollout

**[REQ-076]** Freezing languages and runtimes MUST use reproducible AI-assisted development and target-device evaluation on matched tasks and conditions, recording model, harness, budget, toolchain, samples, human interventions, executed tests and resource metrics. External rankings MUST NOT be represented as project measurements.

**[REQ-077]** Candidates MUST first meet functionality, security, recovery, open compatibility and target-device resource gates before comparing cost, development efficiency and user experience. Changing an existing language baseline requires an ADR, evidence, migration and rollback plans.

**[REQ-078]** Development MUST retain existing G0–G7 and V0–V4 identifiers and introduce languages/runtimes as needed. The specification, module language matrix, evaluation plan, bilingual docs, CI and actual progress must stay synchronized; tests not executed remain not_run.

### 35.1 PAOS-specific language evaluation plan (none executed)

`language-evaluation.json` records candidate tasks, experiment conditions, gates, metrics and an empty results collection. It does not replace production CTS or turn external rankings into project results. Use sandboxed mock data and no-effect tasks:

| Task | Candidates | Fixed workload |
|---|---|---|
| B01 | Rust, Go, Python, TypeScript | Default-deny policy, wrong domain, expiry, replay |
| B02 | Rust, Go, Python, TypeScript | Task state machine, invalid transitions, cancellation |
| B03 | Rust, Go, TypeScript, Python | Bounded concurrent queue, backpressure, timeout |
| B04 | Rust, Go, Python, TypeScript | SQLite transaction, concurrency, crash and recovery |
| B05 | Rust, Go, TypeScript | Local IPC, auth context, frame limits and reconnect |
| B06 | Python, TypeScript, Rust | Fixed spreadsheet/CSV dataset and verifiable output |
| B07 | Rust, Go | Dependencies, drain, uninstall, failure recovery |
| B08 | C, Rust (when target supported) | Protocol parsing and timers on same board and RTOS |
| B09 | TypeScript/WebView, native candidate | Same task UI, input response, startup and memory |
| B10 | Python, TypeScript, Rust | Same model/tools, deterministic tests and task quality |

Not every language competes for every task. Compare viable candidates. Python document tooling and C MCU code have different goals, so do not rank languages globally across unrelated tasks.

### 35.2 Fair trials and reporting

Freeze each task's requirements, I/O, negative/independent hidden-test digest, platform, build mode, dependency versions, budget, timeout, model snapshot and harness configuration. If multiple coding agents are used, stratify by agent rather than mix model results. At least five independent paired trials per candidate (ten or more recommended; disclose uncertainty for small samples), randomize order, record failures, refusals, unavailable tools, human intervention and retries. Do not discard unfavorable samples. Separate cold dependencies and warm caches, hold target hardware/system/network fixed, and predeclare hard gates for security, correctness, recovery and resource budgets. Run only in authorized restricted environments, with fictional data and no real transactions or hazardous physical actions.

Record first-pass and final-pass rates, total attempt cost (model input/output tokens and API charges, tool calls, compile/test cycles, human repair time, wall time), code/dependency complexity, review defects, denials and reproducibility. Runtime metrics include cold startup, idle RSS/power, peak RSS, binary/image/runtime dependency footprint, P50/P95/P99, throughput, CPU time, joules per transaction, sustained thermal throttling, crash and restart recovery. Report method, instruments, sampling window, background tasks, load, confidence intervals/sample limitations. Distinguish not implemented, not run, infrastructure failure, test failure, and passed with evidence.

Use x86_64 Linux development baseline, then representative ARM64 Essential/Standard boards; Micro uses actual ESP32/Zephyr-compatible targets; simulators are not hardware evidence. Record online API network latency and fees separately; use fixed replay for deterministic performance to avoid network variance masking local compute. Compare UI using identical transaction flow and input scripts, not language assumptions. Adopt provisional targets in sections 22/25/27 plus real CPU/RAM/storage/battery measures, without fictitious final SLAs.

### 35.3 Decision rules and initial delivery

Gate one: functionality, security, recovery, open protocol and target-device budgets. A failed hard gate cannot be offset by speed or price. Gate two: maintainability, community accessibility, development/AI cost, runtime cost and user transaction experience. Prefer stable, reviewable security-critical implementations; approve alternative languages by ADR with concrete benefits, equivalent contracts and rollback. Evaluation is not a pretext to rewrite the existing Core. First compile, test and lock the Rust Starter Kit (WP-001), then compare bounded candidate modules. See [PROGRESS](../../PROGRESS.md) for existing pilot and QEMU evidence. Target measurements, isolation, communications and commercial validation each require separate evidence.

| Gate | Language and task increment | Exit evidence |
|---|---|---|
| G0 | Rust/SQL + Python build validation; WP-001/002, WP-003 language evaluation design | Actually compile current workspace; review IDL/auth matrix; freeze evaluation plan, no false pass |
| G1 | Rust minimum Core/CLI/component lifecycle; first trusted-boundary evaluations | Persistence, revocation, recovery; ordinary/hostile clients; deterministic tasks without LLM/optional runtimes |
| G2 | C Micro SDK, two RTOS ports, Rust platform adapter | Same applicable CTS, real resources and safety boundaries |
| G3 | Python reference harness, TypeScript second harness; removable Python/JS/WASM on demand | Real restricted execution, model egress/budget, multilingual SDK, trusted consent and ordinary UI example |
| G4 | Rust distributed state, optional other-language remote executors | Auth, leases, delegation, backup/recovery and denial/fault paths |
| G5 | TypeScript/Python native communication and services, Rust state layer; optional cloud languages | Send/receipt, component lifecycle, community SDK and safe interoperability |
| G6 | Rust/C/C++, build config and shell; independent images for QEMU, x86_64 PCs and ARM64 boards | Boot, updates, drivers, lightweight UI and target measurements |
| G7 | Hardware/power/performance, production safety and open ecosystem | Preproduction review, long-term maintenance, product PTB and real user value |

Language rollout follows G0–G7. Product validation follows V0–V4. Optional runtimes remain removable. ADR-021 covers the local pilot and ADR-022 proposes the language strategy, pending review and comparative evaluation. ADR-007/009/012/017 remain open or proposed. The v0.3 baseline added REQ-064–078 and CTS-074–089. The v0.4 additions follow below.

### 35.4 Additional references and boundaries

- Rust Book: https://doc.rust-lang.org/book/ch20-01-unsafe-rust.html — unsafe and memory-safety boundaries; not proof of PAOS security.
- Python Packaging: https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/ — wheel/interpreter/ABI/platform tags.
- WebAssembly Component Model WIT: https://component-model.bytecodealliance.org/design/wit.html — typed component interface candidate; freeze actual WASI/WIT version before use.
- Go GC guide: https://go.dev/doc/gc-guide — CPU/memory trade-offs; PAOS needs measurements.

Pin dynamic upstream materials during implementation. No external AI coding leaderboard proves Rust, Go, Python or TypeScript performance on PAOS.

<a id="s36"></a>
## 36. Hardware and software co-design

**[REQ-079]** The reference platform MUST reuse Core policy, task state and recovery semantics across supported boards. Isolate board drivers and firmware behind the platform interfaces in §5. Assign Profile, Role, Domain and Capability independently of board model, price tier and supplier.

Begin with existing x86_64 PCs and commercially available ARM64 boards. Prefer documented drivers, reliable recovery and a maintainer who can repeat the tests. Exercise the same task on each candidate. Retrieve a simulated reading, save a receipt, restart, replay, revoke permission and retry. Check for a single charge and denial after revocation. Each additional port reuses this test and records its own hardware limits.

[PAOS ONE](../../hardware/README.md) is the long-term open reference terminal. Shift the main engineering effort to it after independent builders reproduce the task and recovery on both target families, and measurements identify a recurring limitation that justifies a custom design. Record the alternatives, expected benefit, cost and test for improvement. Continue maintaining existing ports. REQ-081 describes that future terminal. An existing PC need not use its module, carrier or storage capacity.

**[REQ-080]** Each board port MUST version its hardware description and board support package (BSP). Identify the board and revision, processor architecture, boot path, drivers, storage layout, resources, required features and evidence. Check the target against the image and observed hardware before activation. A declaration MUST NOT confer authority or prove security.

**[REQ-081]** The first PAOS ONE reference prototype MUST document a modular, externally powered desktop design with a replaceable compute module, carrier board, local storage, user controls and a recovery path. Document connector, power, mechanical and software constraints for replacements. Other implementations may choose their own modules, suppliers and AI models.

| PAOS ONE design choice | Future experiment | Evidence needed to keep it |
| --- | --- | --- |
| Compute and storage | Try an ARM64 module with 8 GB RAM and 256 GB local storage, the §25 validation point | Cold boot, driver support period, recovery access, storage endurance and temperature under a repeatable load |
| Carrier and enclosure | Use an evaluation carrier and external power before designing a custom PCB | Connector drawings, power envelope, accessible recovery and stop controls, fit and cooling |
| Interactive controls | Prototype a local display, explicit confirmation and cancel, microphone disconnect and visible indication | Trace each input from the physical control to the trusted decision and test loss of the display |
| Wake and standby | Measure the processor's built-in wake sources before adding a separate microcontroller | Sleep power, wake latency and missed events under the same task script |

All four rows describe proposed experiments. The design can omit cellular service, a camera, a dedicated accelerator and a battery during desktop evaluation. A mobile proposal needs new measurements.

<a id="s37"></a>
## 37. Open hardware, extensions and owner control

**[REQ-082]** An open hardware release MUST identify its exact scope and publish editable schematics, PCB sources, a bill of materials (BOM), enclosure design, interface specifications and build, assembly and test instructions for that scope. State modification, fabrication and redistribution rights per artifact. Identify restricted dependencies, access conditions and the consequences of omission.

List the hardware revision, tool versions, source paths, connector drawings, known substitutions, firmware and driver dependencies. Mark each part as included, obtained separately or unavailable. When a vendor permits public interface documentation but withholds firmware sources, identify the exact affected functions and any tested substitute. Publish only files the project has the right to distribute. A design sketch or component list alone does not establish manufacturing readiness.

**[REQ-083]** Extension buses MUST have a documented electrical, mechanical and driver contract. Enforce compatibility, isolation and authorization before making an attached capability available. On removal, stop new calls, invalidate grants for the removed instance, preserve outstanding work and record uncertain effects. A replacement MUST NOT inherit grants.

A removable sensor illustrates the boundary. Record connector keying, voltage and current limits, bus type, driver and firmware version, and whether hot insertion is supported. Discovery creates a candidate. Only a verified, authorized instance may serve a task. After disconnection, keep the previous receipt available and require a new decision before using another sensor.

**[REQ-084]** The reference design MUST support owner-authorized custom builds and relocking to an explicitly selected owner or organization trust root. Unlocking, changing roots and relocking require trusted local confirmation, advance notice of data loss, invalidation of incompatible keys and grants, and a visible resulting trust state. Forks MUST distinguish build origin, compatibility evidence and branding rights.

Distinguish project-signed, owner-signed and unlocked development states at startup and recovery. Before an owner changes state, verify a recovery path and explain which data may be erased or become unreadable. A trust change cannot transfer another installation's identity, secrets or entitlements. Re-enroll where required under §14.

<a id="s38"></a>
## 38. Trusted interaction, power and system images

**[REQ-085]** Physical approval MUST bind a fresh trusted display of the exact action to a deliberate confirmation. Reject stale, substituted or synthetic input. The reference prototype MUST provide independent local cancel and stop controls, and a physical capture cutoff for each fitted microphone or camera. Untrusted software MUST NOT override a cutoff or stop.

Show the domain, intended recipient, actual operation and scope, plus cost and expiry where applicable. If the target changes or the trusted display fails, cancel the pending approval. Stopping work prevents new dispatch and preserves the status of effects already in progress for reconciliation under §10. Show the actual capture state independently of the requesting application.

**[REQ-086]** Each supported device MUST declare and measure power budgets by operating state, wake sources, timing limits and offline behavior. On resume, revalidate time, authorization, task ownership and outstanding results before dispatch. A wake signal MUST NOT grant execution rights.

Use the same workload for idle, suspend, timed wake, offline retry and recovery. Report power in mW, elapsed time in ms and energy per completed task in J, alongside instruments and sampling windows. Separate a missed wake from a denied action. If the clock or network cannot establish the required authorization, defer the task or deny it under §7.

**[REQ-087]** Before modifying the installation target, the reference Full installer MUST verify image integrity and signature, board and revision, boot compatibility, storage layout, version policy and recovery capacity. Confirm the target before destructive changes. Stage updates in an inactive slot, validate migrations and health before promotion, and recover only to an allowed compatible version without rolling back revocations or policy epochs.

For a Full A/B installation, keep a recovery route independent of the candidate slot. On first boot create a fresh device identity before enrollment. On upgrade, preserve user assets and journal continuity. If neither slot can safely read the current data or satisfy version policy, enter recovery without dispatching tasks. Edge and Micro retain their profile-specific update paths under §18.

<a id="s39"></a>
## 39. Reproducible builds and hardware acceptance

**[REQ-088]** A reference image release MUST include a repeatable build recipe, pinned source and toolchain versions, target description, BSP and firmware identities, dependency inventory and artifact digests. Compare independent clean builds, explain differences and restrict reproducibility claims to verified artifacts. Publish no private signing material or per-device secrets.

**[REQ-089]** Existing devices, reference designs and third-party variants MUST run the same applicable Profile tests and positive and negative tests for each declared feature. Scope results to the tested board revision, firmware, image and configuration. Reassess changed dependencies and rerun affected tests before renewing a compatibility claim.

**[REQ-090]** Hardware acceptance MUST separate static checks, hosted software runs, emulation, independent physical boot, board measurements and integrated product tests. Hosted runs MUST NOT qualify independent boot. Boot alone MUST NOT qualify a Profile or product. Under G6 and G7, record reproducible evidence for the actual target, including boot, trusted input, suspend and resume, update interruption and recovery. Keep unexecuted cases at `not_run`. Simulated results MUST NOT qualify physical hardware.

| Stage in the existing roadmap | Deliverable | Acceptance boundary |
| --- | --- | --- |
| G6 · WP-060/061 | Rebuild the virtual image, boot twice and compare receipts across interrupted updates | Report the emulated machine and firmware separately for each run |
| G6 · WP-062 | Test an existing x86_64 PC and an off-the-shelf ARM64 board separately. Record cold boot, I/O, receipt replay, revocation and recovery | Reject a mismatched revision before writing. Publish feature gaps per device |
| G7 · WP-070 | Measure controls, thermal load and power interruptions on existing devices, then compare PAOS ONE under the same workload | Repeat after changing a module or carrier and publish the affected test results |

Trace REQ-079–090 to CTS-090–101 in order. These cases are test plans. Publish the exact command or procedure, inputs, tool versions, environment, logs, measured values, failure conditions and unresolved limits before reporting a pass. A second builder should be able to reproduce a result without an official account or access to production keys.

<a id="s40"></a>
## 40. Target builds and shared Profiles

G2/G6. Desktop, watch and camera identify build targets. Full, Edge and Micro define behavior. A hosted development process cannot qualify a port.

**[REQ-091]** Each build MUST bind a target revision, kernel, drivers, selected components and Profile to an image or firmware digest.

**[REQ-092]** Trimming MUST preserve all mandatory Profile checks, including local authorization, revocation and safe offline behavior. Unsatisfied dependencies MUST block the build.

**[REQ-093]** Independent ports MUST boot without a host OS and pass the same applicable contract tests. A smaller implementation MAY share behavior without sharing binaries.

For a headless target, inspect the build dependency graph, image contents and startup path for GUI dependencies. Boot without a display or renderer and exercise the applicable Core functions, including denial and recovery. A text fallback in a graphical image cannot demonstrate trimming. Preserve the last required provider and trusted controls (§§26, 32).

CTS-102–103

<a id="s41"></a>
## 41. Intelligence ratings and evidence

WP-033A · G3. Identify a configuration by its immutable evaluation inputs. Each standard fixes task sets, units, scoring and uncertainty before trials. Report a vector, never a universal intelligence number. E1 records a supplier claim, E2 a reproducible evaluation, E3 an independent reproduction. These grades describe evidence quality only.

**[REQ-094]** Ratings MUST bind a versioned test standard, dimensions, model revision, quantization, runtime, hardware and inference settings to one configuration. Scores across standards MUST NOT be compared.

**[REQ-095]** Evaluators MUST record the dataset digest, sampling protocol, repeat count, per-dimension lower bounds, evaluator identity, evidence tier and expiry. Missing dimensions MUST NOT be inferred from a composite score.

**[REQ-096]** The registry MUST verify provenance, invalidate changed, expired or revoked evidence and require fresh evaluation before reuse. A provider claim alone MUST NOT establish independent verification.

CTS-104–107 · [ADR-029](../adr/ADR-029-intelligence.md) · [JSON Schema](../proposals/wp-033-intelligence.schema.json)

<a id="s42"></a>
## 42. Automatic model selection

WP-033B · G3. Compute Manager selects a plan for an operation. A trusted caller context supplies policy. A low estimate cannot offset a failed privacy check. On a stale decision, discard the plan and re-evaluate. A new destination or higher ceiling outside consent requires new approval.

The trusted policy specifies allowed execution locations. Local-only excludes all other devices. Local-first prefers eligible local plans and permits fallback only to explicitly allowed destinations. Economy compares cost across eligible locations. For either policy, sending data to another personal device or a cloud endpoint requires a grant for that destination. If a plan fails, reapply the same checks before considering another location. Never turn a failed local request into implicit cloud consent.

**[REQ-097]** The scheduler MUST apply the same eligibility rules to on-device models, models on other personal-domain devices and cloud models. Before ranking, check the task grant, allowed locations, destination-specific data transfer permission, availability, compatible standard, evidence floor, per-dimension thresholds and worst-case budget. Domain membership, pinning and task complexity MUST NOT bypass these checks.

**[REQ-098]** The scheduler MUST rank eligible plans deterministically under the effective policy and record its version and reason. It MUST NOT prefer the cloud by default or expand permissions on fallback. With no eligible plan, required inference MUST stop. Only an explicitly declared optional fallback may continue without a model.

**[REQ-099]** Dispatch MUST recheck grants, evidence and listing revision and atomically reserve the maximum cost before an effect. Retries MUST reuse the invocation binding and reconcile unknown outcomes before new charges.

CTS-108–111, CTS-118 · [ADR-029](../adr/ADR-029-intelligence.md) · [JSON Schema](../proposals/wp-033-intelligence.schema.json)

<a id="s43"></a>
## 43. Service requirements at publication

WP-053A · G5. Extend the ADR-027 listing with an operation map. Modes are none, optional, required, dynamic and embedded. A dynamic request supplies all and only the declared dimensions within inclusive bounds. Older listings remain readable under visibility rules but require a reviewed revision to enter automatic selection.

**[REQ-100]** Each published operation MUST declare exactly one dependency mode and pass strict validation. Missing or unknown declarations MUST NOT silently mean no intelligence required.

**[REQ-101]** Registration and publication MUST bind publisher, operations, requirements and audience to an immutable listing revision. Changes require fresh review. For the same directory snapshot, query and effective permissions, built-in and third-party clients MUST receive the same visible candidate set, provenance and permitted operation requirements. Neither may receive hidden metadata.

**[REQ-102]** A declaration, discovery result or selection MUST NOT confer execution, payment or data transfer rights. Embedded intelligence MUST undergo separate provider, data and cost review before invocation.

Compare complete authorized results across pages, ignoring presentation order and opaque cursor values. After revocation, only the affected client loses visibility. See ADR-027 SD-01.

CTS-112–115, CTS-117 · [ADR-029](../adr/ADR-029-intelligence.md) · [JSON Schema](../proposals/wp-033-intelligence.schema.json)

<a id="s44"></a>
## 44. Decision evidence and privacy

G3/G5. Preserve a restricted snapshot of the eligible plans and ordering inputs for the authorized retention window. After expiry report missing evidence.

**[REQ-103]** A decision record MUST bind the invocation, listing revision, rating reference, policy revision, reason, ceiling and settlement status.

**[REQ-104]** Audit access MUST be scoped by domain and role. Decision records MUST exclude prompts, credentials and raw user documents.

**[REQ-105]** Reviewers MUST be able to reproduce selection from retained authorized metadata and the versioned rule without invoking a model. Missing inputs MUST be reported as unverifiable.

CTS-116
