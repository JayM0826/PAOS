# PAOS | Personal Agent Operating System

**Developer preview** · Based on [PAOS Architecture v0.4](spec/en/PAOS-Architecture-v0.4-en.md) · **Pre-alpha / local simulation only**

[Chinese / 中文](README.zh-CN.md) · [Architecture (EN)](spec/en/PAOS-Architecture-v0.4-en.md) · [Architecture (中文)](spec/zh/PAOS-Architecture-v0.4-zh.md) · [Roadmap](ROADMAP.md) · [Evidence](PROGRESS.md) · [Codex start](docs/CODEX-START.md)

**Build a device you can change.** The [v0.4 co-design draft](spec/en/PAOS-Architecture-v0.4-en.md#s36) starts with [PAOS ONE](hardware/README.md), a modular desktop assistant. Keep the Core, change the carrier or compute module and test the same task again. Independent builders can publish their own variants. The hardware is a design target. Current boot evidence comes from virtual machines.

Personal agents are moving from conversation to action. As their power grows, people must remain in command. PAOS is our open effort to build the operating foundation for that future: one specification across devices, explicit authorization before action, durable evidence after it, and revocation when permission ends. This is a long road. We are taking it in public, one tested boundary at a time, and inviting builders, reviewers, and translators to help lay the ground.

**What PAOS is for:** PAOS is being built as a trusted control layer between personal agents and the capabilities on a person's computer and devices. Before an action runs, PAOS should be able to answer who requested it, what it may do, which task it belongs to, how long permission lasts, and whether the user has revoked it. The goal is to make assistants useful without giving them blanket access—not to provide a temperature or weather service.

**What works today:** the Rust/SQLite pilot and Linux daemon support one explicitly authorized, local mock capability. The fixed fictional reading of 25.3 °C is test data, not a real sensor measurement. It lets us check the permission path: grant, call, durable receipt, safe retry without a second quota charge, and denial after revocation. There is no LLM or physical sensor in this call path yet.

PAOS v0.4 describes the architecture for a cross-kernel, distributed platform spanning Full, Edge, and Micro devices. The current developer preview runs PILOT-001 under a trusted local operator account. The only capability returns a fictional temperature. A separate Linux daemon checks the kernel-reported UID for this mock; processes running under that same UID share one local principal and file-access boundary. The separate-account option isolates the daemon from the client. Authenticated device enrollment, dispatching hardware capabilities through PAOS, and model connectors remain roadmap work. The separate Micro bench already reads an emulated BME280 sensor, but it is not yet connected to this Linux workflow. Experimental x86_64 and ARM64 images boot the pilot and recover its persisted state in QEMU. [Independent boot lab](distribution/README.md)

## Why start with a temperature fixture?

The Linux pilot's fixed 25.3 °C result is a harmless, repeatable stand-in capability. It lets us exercise PAOS's central job: checking who may invoke which capability for which task, recording a durable receipt, avoiding a second quota charge on retry, and denying access after revocation. The separate Micro BME280 bench checks sensor reads and C temperature conversion on ESP-IDF/FreeRTOS and Zephyr; emulator results are available, while physical board reports are still being recruited in [issue #26](https://github.com/JayM0826/PAOS/issues/26). The C SDK's numeric rounding contract is under review in [WP-020 issue #105](https://github.com/JayM0826/PAOS/issues/105). That bench is not yet connected to the Linux agent workflow.

## Current milestone: G1 local trust boundary

The pre-alpha build runs the approved first Linux daemon slice: a local Unix socket verifies the operating system's UID, Core checks the current grant on every invocation, and the daemon dispatches only the fixed mock capability. Startup guards reject exposed database or directory permissions and leave an occupied non-socket path untouched ([PR #95](https://github.com/JayM0826/PAOS/pull/95)). Local transport failures use structured errors and provide safe retry guidance with the same invocation ID and idempotency key ([PR #97](https://github.com/JayM0826/PAOS/pull/97)); OS permission, argument, and resource failures retain their canonical PAOS codes and retryability ([PR #99](https://github.com/JayM0826/PAOS/pull/99)). Processes under the same UID still share one local principal in the default profile. The opt-in two-account mock profile is now implemented in [PR #115](https://github.com/JayM0826/PAOS/pull/115). It is limited to the local mock: the service account and root remain trusted, and the same-account profile remains the default. This is one G1 step, not a completed operating system. All 101 canonical system acceptance tests and 10 language-evaluation tasks remain `not_run`; follow the [roadmap](ROADMAP.md) and [development evidence](PROGRESS.md).

## Build PAOS with us

We’re looking for contributors who want to help shape the foundations. A reproducible test report, a careful review of an authorization rule, or a precise translation can move this project forward.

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
- A minimal trusted core, optional components with installation **and removal**, replaceable intelligence, online models with local/distributed execution.
- Explicit authorization and OS-enforced isolation; untrusted agents cannot create permissions. Open standards, implementations, SDKs, tests and community governance.
- Value for money and measurable transaction outcomes rather than gaming or peak AI TOPS.

## Repository map

| Path | Purpose |
| --- | --- |
| `spec/en/`, `spec/zh/` | Complete bilingual v0.4 architecture and guides |
| [Service discovery draft](spec/adr/ADR-027-service-discovery.md) | WP-053 proposes shared system services and open third-party directories, maps and search apps. [Read-only examples](spec/proposals/wp-053-service-discovery.json) use fictional data. |
| `spec/contract.json`, `spec/schemas/`, `spec/examples/` | One canonical machine-readable contract and fictional fixtures |
| `spec/language-matrix.json`, `spec/language-evaluation.json` | 48 module choices, 10 unexecuted comparative tasks; ADR-022 |
| `spec/tests/acceptance.json` | 101 planned system CTS cases, all `not_run` |
| `spec/adr/`, `docs/` | Implementation decisions, pilot boundary, traceability, Codex plan, publication checklist |
| `crates/paos-types/`, `crates/paos-policy/` | Rust pilot DTOs, spec state transitions and deterministic scoped authorization |
| `crates/paos-core/`, `crates/paos-cli/` | SQLite-backed mock capability, task/run/invocation, audit, replay and revocation CLI |
| `pilot/` | Shared local SQL schema, fictional seed and 21 policy vectors |
| `tools/` | Independently executable Python oracle, SQL smoke and source-layout verification |
| `adapters/`, `distribution/` | [Offline assistant lab](adapters/README.md) and [independent boot lab](distribution/README.md) |
| `applications/task-center/` | [Offline Task Center](applications/task-center/README.md) for saved runs, receipts and audit history |
| `platform/`, `profiles/`, `sdk/`, `components/`, `cts/` | Platform, device profiles, SDK, component and acceptance work |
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

The append-only local lifecycle journal can be read with `./target/debug/paos .paos/demo.db run-events run:req:one 20`. It records run and invocation state transitions in the same SQLite transaction; older databases expose migrated history as incomplete rather than inventing events.

Read the committed local audit trail after the demo:

```sh
./target/debug/paos .paos/demo.db audit 0 3
```

To read the next page, pass the last returned `seq` as the cursor. Each page accepts a limit of 1–100 and returns events in ascending sequence order.

To export the complete demo-domain audit history as JSON, run `./target/debug/paos .paos/demo.db audit-export > .paos/audit-export.json`. The command accepts the active database or a pilot snapshot whose version and SQLite integrity check pass, streams one read-only SQLite view, and reports the source in the export. It does not change the database. This local export contains the pilot's event metadata and outcomes; it is not the complete v0.4 audit API or tamper-evidence chain. If the command exits unsuccessfully, discard the redirected file because it may contain a partial stream.

### Linux local daemon

The WP-011 experiment runs the simulated temperature capability in a separate Linux process. Use the local operator CLI to manage grants and the daemon client to invoke the capability over its private socket. The main-branch pilot verifies the connecting process's kernel-reported UID; processes with the same UID are treated as the same local principal, not isolated from one another. The opt-in two-account mock profile is available under [ADR-024](spec/adr/ADR-024-separate-linux-accounts.md) and [PR #115](https://github.com/JayM0826/PAOS/pull/115); the same-account path remains the default. [Linux demo](docs/WP-011-LINUX-MOCK.md)

## Start developing with an AI agent

Open the repository root in Codex, read [AGENTS.md](AGENTS.md), then use [docs/CODEX-START.md](docs/CODEX-START.md). Start with G0/G1; do not generate the entire OS in one pass. See [the pilot scope](docs/PILOT-001.md) and [traceability](docs/TRACEABILITY.md) before modifying authorization or persistence. Every PR must distinguish tests actually run, partial coverage and open risks.

## Status and licensing

The v0.4 documents are proposals; the 134 semantic APIs are a catalog, not finalized RPC IDL. All 101 full-system CTS cases remain `not_run`. See [current validation evidence](PROGRESS.md) for the Rust pilot, independent Python/SQL checks, and remaining work.

Original PAOS source, architecture and fixtures are available under the [Apache License 2.0](LICENSE). See the [publication decision](spec/adr/ADR-020-publication-license.md) and [third-party notices](NOTICE).

## Language strategy (v0.4 architecture)

Rust/SQL trusted reference Core, C Micro, Python-first harness/skills, TypeScript second harness/ordinary UI; other languages may conform. Read §§31–35 and [ADR-022](spec/adr/ADR-022-language-strategy.md). The architecture and runtime use separate versions. The v0.4 draft leaves the Rust pilot and SDK interfaces unchanged.

---

# 中文入口 / Chinese edition

完整中文 README（包括目录、命令、示例、许可证及开发边界）见 [README.zh-CN.md](README.zh-CN.md)。本仓库包含 v0.4 架构草案与开发原型，全部开发说明和社区政策提供中英文，机器契约只保留一份。请从 [BILINGUAL-INDEX.md](BILINGUAL-INDEX.md) 阅读；CTS 中文逐条对照见 [localization/acceptance.zh-CN.md](localization/acceptance.zh-CN.md)。
