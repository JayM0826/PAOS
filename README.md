# PAOS | Personal Agent Operating System

**Developer Starter Kit v0.2.0-docsync** · Based on [PAOS Architecture v0.3](spec/en/PAOS-Architecture-v0.3-en.md) · **Pre-alpha / local simulation only**

[Chinese / 中文](README.zh-CN.md) · [Architecture (EN)](spec/en/PAOS-Architecture-v0.3-en.md) · [Architecture (中文)](spec/zh/PAOS-Architecture-v0.3-zh.md) · [Roadmap](ROADMAP.md) · [Evidence](PROGRESS.md) · [Codex start](docs/CODEX-START.md)

**Build personal agents that expand human agency while keeping people in command.** As agents move from answers into action, their access to files, accounts, devices and daily life must come with clear boundaries. PAOS is our open effort to build a shared operating foundation across Full, Edge and Micro devices: explicit authorization before actions, durable evidence after them, and revocation when permission ends. We will earn trust one tested boundary at a time. If you want powerful assistants to serve people while people retain authority over their data, devices and choices, join us: build, test, review and translate PAOS.

**What PAOS is for:** PAOS is being built as a trusted control layer between personal agents and the capabilities on a person's computer and devices. Before an action runs, PAOS should be able to answer who requested it, what it may do, which task it belongs to, how long permission lasts, and whether the user has revoked it. The goal is to make assistants useful without giving them blanket access—not to provide a temperature or weather service.

**What works today:** the Rust/SQLite pilot and Linux daemon support one explicitly authorized, local mock capability. The fixed fictional reading of 25.3 °C is test data, not a real sensor measurement. It lets us check the permission path: grant, call, durable receipt, safe retry without a second quota charge, and denial after revocation. There is no LLM or physical sensor in this call path yet.

PAOS v0.3 describes the architecture for a cross-kernel, distributed platform spanning Full, Edge, and Micro devices. The current developer preview runs PILOT-001 under a trusted local operator account, and its only Linux capability returns a fictional temperature. The daemon checks the kernel-reported UID; under the default profile, processes sharing that UID share one local principal and file-access boundary. An opt-in two-account profile for the local mock is implemented in [PR #115](https://github.com/JayM0826/PAOS/pull/115), while the service account and root remain trusted. Production identity management, authenticated device enrollment, hardware dispatch through PAOS, and model connectors remain roadmap work. The separate Micro bench reads an emulated BME280 sensor but is not yet connected to this Linux workflow. Experimental x86_64 and ARM64 images boot the pilot and recover its persisted state in QEMU. [Independent boot lab](distribution/README.md)

## Why start with a temperature fixture?

The Linux pilot's fixed 25.3 °C result is a harmless, repeatable stand-in capability. It lets us exercise PAOS's central job: checking who may invoke which capability for which task, recording a durable receipt, avoiding a second quota charge on retry, and denying access after revocation. The separate Micro BME280 bench checks sensor reads and C temperature conversion on ESP-IDF/FreeRTOS and Zephyr; emulator results are available, while physical board reports are still being recruited in [issue #26](https://github.com/JayM0826/PAOS/issues/26). The WP-020 numeric conversion candidate is open for review in [PR #122](https://github.com/JayM0826/PAOS/pull/122), with discussion in [issue #105](https://github.com/JayM0826/PAOS/issues/105). It is not a frozen cross-language contract or a physical-board result. That bench is not yet connected to the Linux agent workflow.

## Current milestone: G1 local trust boundary

The pre-alpha build runs the approved first Linux daemon slice: a local Unix socket verifies the operating system's UID, Core checks the current grant on every invocation, and the daemon dispatches only the fixed mock capability. Startup guards reject exposed database or directory permissions and leave an occupied non-socket path untouched ([PR #95](https://github.com/JayM0826/PAOS/pull/95)). Local transport failures use structured errors and provide safe retry guidance with the same invocation ID and idempotency key ([PR #97](https://github.com/JayM0826/PAOS/pull/97)); OS permission, argument, and resource failures retain their canonical PAOS codes and retryability ([PR #99](https://github.com/JayM0826/PAOS/pull/99)). Processes under the same UID still share one local principal in the default profile. The opt-in two-account mock profile is now implemented in [PR #115](https://github.com/JayM0826/PAOS/pull/115). It is limited to the local mock: the service account and root remain trusted, and the same-account profile remains the default. This is one G1 step, not a completed operating system. All 89 canonical system acceptance tests and 10 language-evaluation tasks remain `not_run`; follow the [roadmap](ROADMAP.md) and [development evidence](PROGRESS.md).

## Build PAOS with us

We’re looking for contributors who want to help shape the foundations. A reproducible test report, a careful review of an authorization rule, or a precise translation can move this project forward.

- **Rust and SQLite** — Reproduce the pilot on Linux or WSL in [the quickstart task](https://github.com/JayM0826/PAOS/issues/6), review the dependency lock, or exercise replay, quota, and revocation.
- **Linux account isolation** — Reproduce the default-off service/client profile and review the disposable cross-account checks in [merged PR #115](https://github.com/JayM0826/PAOS/pull/115); the same-account profile remains the default.
- **Protocol and security review** — Help turn the English architecture into method contracts. The first WP-002 method reviews are merged: capability.invoke ([PR #112](https://github.com/JayM0826/PAOS/pull/112)), grant.issue ([PR #113](https://github.com/JayM0826/PAOS/pull/113)), and grant.revoke ([PR #114](https://github.com/JayM0826/PAOS/pull/114)). The cause-based retryability proposal, including timeout and unknown-outcome handling, is open for review in [PR #120](https://github.com/JayM0826/PAOS/pull/120); it does not freeze the wire contract or change runtime behavior. Share decisions and evidence in the [review task](https://github.com/JayM0826/PAOS/issues/2).
- **Component lifecycle design** — Review the design-only [WP-013 proposal in PR #14](https://github.com/JayM0826/PAOS/pull/14) at `edb170b`. The self-reviewed bilingual proposal covers ADR-025 freshness during clock failure, reusable IDs after pre-acceptance blockers, reboot tombstones, re-enable with fresh grants, bounded plan-detail pages, deterministic effect/audit encoding and fail-closed quota handling. Exact quota sizing and owner approval remain open; no runtime policy is approved.
- **Language evaluation** — Review the [WP-003 plan and SQLite comparison scope in PR #121](https://github.com/JayM0826/PAOS/pull/121), or the [B01 authorization-binding proposal in PR #101](https://github.com/JayM0826/PAOS/pull/101), alongside the [review task](https://github.com/JayM0826/PAOS/issues/89). B01–B10 remain `not_run`; no benchmark has been approved or run.
- **Storage and recovery** — Review ext4-reserve-v2 [PR #124](https://github.com/JayM0826/PAOS/pull/124), especially its post-commit write-intent cleanup and ambiguous-commit recovery boundary. The dependent lifecycle journal [PR #125](https://github.com/JayM0826/PAOS/pull/125) and paired mount-profile measurement [PR #128](https://github.com/JayM0826/PAOS/pull/128) are now synced to #124 head `b334ad8`; their current-head Rust/ext4 and applicable QEMU checks passed. All three PRs remain open and unmerged. For #124/#125, review filesystem/device binding, lock coverage, offline migration, crash ordering, and remaining evidence. For #128, inspect the paired trace artifacts and report your environment, commands, and findings. The design-only [PR #126](https://github.com/JayM0826/PAOS/pull/126) still needs review of provider-ledger scope, caller-key visibility, revocation ordering, trusted-time/fencing, quotas, retention, and recovery; it does not authorize outbox runtime changes. The 64 KiB reserve and 1 MiB headroom remain candidates: disposable traces omit some metadata/journal activity and do not establish total ext4 peaks, production sizing, physical power-loss behavior, or completion of CTS-049. Storage initialization and migration require all writers stopped and the database offline.
- **Embedded systems** — Review the C Micro binary64 conversion candidate in [PR #122](https://github.com/JayM0826/PAOS/pull/122): exact binary64 versus decimal behavior, the caller's `FE_TONEAREST` precondition, and target assumptions. Review the first-device security and recovery design in [PR #25](https://github.com/JayM0826/PAOS/pull/25), especially interrupted-sample settlement, centi-degree wire encoding, trusted-time loss, and flash commit ordering. You can also report the [first physical sensor bench result](https://github.com/JayM0826/PAOS/issues/26). Emulator vectors do not replace a physical-board report.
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
| `spec/en/`, `spec/zh/` | Complete bilingual v0.3 architecture and guides |
| `spec/contract.json`, `spec/schemas/`, `spec/examples/` | One canonical machine-readable contract and fictional fixtures |
| `spec/language-matrix.json`, `spec/language-evaluation.json` | 48 module choices, 10 unexecuted comparative tasks; ADR-022 |
| `spec/tests/acceptance.json` | 89 planned system CTS cases, all `not_run` |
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

Read the committed local audit trail after the demo:

```sh
./target/debug/paos .paos/demo.db audit 0 3
```

To read the next page, pass the last returned `seq` as the cursor. Each page accepts a limit of 1–100 and returns events in ascending sequence order.

For a clean, reproducible two-page check, use a separate temporary database:

```sh
demo=$(mktemp -d)
chmod 700 "$demo"
umask 077
db="$demo/pilot.db"
./target/debug/paos "$db" init
./target/debug/paos "$db" discover
./target/debug/paos "$db" grant grant:onboarding 300 1
./target/debug/paos "$db" invoke grant:onboarding req:onboarding
./target/debug/paos "$db" audit 0 2
./target/debug/paos "$db" audit 2 2
```

On this fresh database, the first page ends at sequence 2; the second page starts at sequence 3. In general, pass the final `seq` printed by the previous page.

To export the complete demo-domain audit history as JSON, run `./target/debug/paos .paos/demo.db audit-export > .paos/audit-export.json`. The command accepts the active database or a pilot snapshot whose version and SQLite integrity check pass, streams one read-only SQLite view, and reports the source in the export. It does not change the database. This local export contains the pilot's event metadata and outcomes; it is not the complete v0.3 audit API or tamper-evidence chain. If the command exits unsuccessfully, discard the redirected file because it may contain a partial stream.

### Linux local daemon

The WP-011 experiment runs the simulated temperature capability in a separate Linux process. Use the local operator CLI to manage grants and the daemon client to invoke the capability over its private socket. The main-branch pilot verifies the connecting process's kernel-reported UID; processes with the same UID are treated as the same local principal, not isolated from one another. The opt-in two-account mock profile is available under [ADR-024](spec/adr/ADR-024-separate-linux-accounts.md) and [PR #115](https://github.com/JayM0826/PAOS/pull/115); the same-account path remains the default. [Linux demo](docs/WP-011-LINUX-MOCK.md)

## Start developing with an AI agent

Open the repository root in Codex, read [AGENTS.md](AGENTS.md), then use [docs/CODEX-START.md](docs/CODEX-START.md). Start with G0/G1; do not generate the entire OS in one pass. See [the pilot scope](docs/PILOT-001.md) and [traceability](docs/TRACEABILITY.md) before modifying authorization or persistence. Every PR must distinguish tests actually run, partial coverage and open risks.

## Status and licensing

The v0.3 documents are proposals; the 134 semantic APIs are a catalog, not finalized RPC IDL. All 89 full-system CTS cases remain `not_run`. See [current validation evidence](PROGRESS.md) for the Rust pilot, independent Python/SQL checks, and remaining work.

Original PAOS source, architecture and fixtures are available under the [Apache License 2.0](LICENSE). See the [publication decision](spec/adr/ADR-020-publication-license.md) and [third-party notices](NOTICE).

## Language strategy (v0.3 architecture)

Rust/SQL trusted reference Core, C Micro, Python-first harness/skills, TypeScript second harness/ordinary UI; other languages may conform. Read §§31–35 and [ADR-022](spec/adr/ADR-022-language-strategy.md). The kit version identifies a documentation/contract synchronization; Rust workspace source and version remain the original v0.1 pilot. No new runtime or SDK is implemented.

---

# 中文入口 / Chinese edition

完整中文 README（包括目录、命令、示例、许可证及开发边界）见 [README.zh-CN.md](README.zh-CN.md)。本包是 v0.3 架构 + v0.2 Starter Kit 的双语归档，全部开发说明和社区政策提供中英文，机器契约只保留一份。请从 [BILINGUAL-INDEX.md](BILINGUAL-INDEX.md) 阅读；CTS 中文逐条对照见 [localization/acceptance.zh-CN.md](localization/acceptance.zh-CN.md)。
## Latest G1 storage update (2026-12-17)

The approved, opt-in Linux ext4-reserve-v2 slice remains open and unmerged in [PR #124](https://github.com/JayM0826/PAOS/pull/124), now at head `b334ad8`. Self-review found an ambiguous-commit gap: the durable `storage.write_intent=active` now remains set throughout the protected application transaction and is cleared in a separate FULL-synchronous autocommit update only after SQLite reports that commit succeeded. A failed or ambiguous application commit therefore leaves new processes read-only; a crash between the two successful commits also requires explicit recovery with a fresh recovery ID. The explicit v1 upgrade still requires older writers stopped. PR Rust/spec/pilot/ext4 [#50020298040](https://github.com/JayM0826/PAOS/actions/runs/50020298040) and dual-architecture QEMU [#50020298055](https://github.com/JayM0826/PAOS/actions/runs/50020298055) passed, including 1, 2 and 4 KiB ext4 fixtures.

Paired measurement [PR #128](https://github.com/JayM0826/PAOS/pull/128) remains open at head `c22b72b`, synced to #124 head `b334ad8`. Its current PR Rust/spec/pilot and paired ext4 matrix passed [#50024763805](https://github.com/JayM0826/PAOS/actions/runs/50024763805); push Rust/spec/pilot [#50024754792](https://github.com/JayM0826/PAOS/actions/runs/50024754792) and dual-architecture QEMU [#50024754606](https://github.com/JayM0826/PAOS/actions/runs/50024754606) passed too. Six summaries report 63 phase markers, 54 intervals and no trace loss. Each block-size pair ran on the same runner/kernel with actual mounts `rw,relatime` and `rw,noatime`; measured recovery and degraded-marker intervals are fixture-specific trace observations. They omit some ext4 metadata/journal activity, so the 64 KiB reserve and 1 MiB headroom remain candidates, not proven bounds or production sizing. Physical power loss, controller-cache behavior, CTS-049 and all 89 canonical system CTS remain unqualified or `not_run`. `storage-init` requires all writers stopped and the database offline.

## Latest lifecycle-journal update (2026-12-16)

The dependent local lifecycle journal [PR #125](https://github.com/JayM0826/PAOS/pull/125) remains open at synced head `f79bbad` (code/test head `520a933`) on #124 head `b334ad8`. Lifecycle state transitions and their events share SQLite transactions; active reads and snapshots validate event identity, stream continuity, UTC timestamps, correlation IDs and the 2048-byte payload bound. Its current PR Rust/spec/pilot checks [#50024714989](https://github.com/JayM0826/PAOS/actions/runs/50024714989) and QEMU [#50024715191](https://github.com/JayM0826/PAOS/actions/runs/50024715191) passed; push Rust/spec/pilot [#50024700390](https://github.com/JayM0826/PAOS/actions/runs/50024700390) and QEMU [#50024700369](https://github.com/JayM0826/PAOS/actions/runs/50024700369) passed too. Pilot-2 to pilot-3 migration still requires stopping every old writer and keeping the database offline until completion. This journal has no retention policy, subscriber API, outbox worker or external effects; all 89 canonical CTS remain `not_run`.

## Latest outbox-design update (2026-12-15)

The design-only [ADR-026 / PR #126](https://github.com/JayM0826/PAOS/pull/126) is open at head `99587da`. Its bilingual state, security and storage gates passed PR CI [#49482565357](https://github.com/JayM0826/PAOS/actions/runs/49482565357) and push CI [#49482558901](https://github.com/JayM0826/PAOS/actions/runs/49482558901). No outbox runtime is approved: provider behavior, authority/revocation, trusted time, retention/capacity, offline migration and recovery evidence remain review gates. All 89 canonical CTS remain `not_run`.
