# PAOS | Personal Agent Operating System

**Developer Starter Kit v0.2.0-docsync** · Based on [PAOS Architecture v0.3](spec/en/PAOS-Architecture-v0.3-en.md) · **Pre-alpha / local simulation only**

[Chinese / 中文](README.zh-CN.md) · [Architecture (EN)](spec/en/PAOS-Architecture-v0.3-en.md) · [Architecture (中文)](spec/zh/PAOS-Architecture-v0.3-zh.md) · [Roadmap](ROADMAP.md) · [Evidence](PROGRESS.md) · [Codex start](docs/CODEX-START.md)

PAOS is a project to build a personal agent operating system around a simple conviction: people should decide what their agents can do, who can see their data, and when an authorization ends. We want every delegated action to have a clear scope, a durable record, and a way to revoke access. We want devices from different vendors to work together through a shared specification.

That vision starts with a single, testable promise. A local agent gets permission to read a simulated sensor once. It can retry the same request without spending another call. Revoke the grant, and even replay is denied. Help us make each step observable, repeatable, and worthy of the next one.

PAOS v0.3 describes the architecture for a cross-kernel, distributed platform spanning Full, Edge, and Micro devices. The current developer preview runs PILOT-001 under a trusted local operator account. The only capability returns a fictional temperature. Real authentication, device integration, model connectors, and bootable images are roadmap work.

## Build PAOS with us

We’re looking for contributors who want to help shape the foundations. A reproducible test report, a careful review of an authorization rule, or a precise translation can move this project forward.

- **Rust and SQLite** — Reproduce the pilot on Linux or WSL, review the dependency lock, or exercise replay, quota, and revocation.
- **Protocol and security review** — Help turn the English architecture into method contracts and review authority and recovery rules for WP-002.
- **Embedded systems** — Help design a reproducible test and resource budget for a future FreeRTOS or Zephyr Micro port.
- **Documentation and localization** — Compare English and Chinese requirements by ID, and report wording that changes behavior.

Pick a first task, then use the repository’s Issues tab to introduce yourself and say what you want to tackle. Include a work package or REQ ID if you have one. [Call for contributors](docs/CALL-FOR-CONTRIBUTORS.md) · [Contribution guide](CONTRIBUTING.md)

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
| `platform/`, `profiles/`, `sdk/`, `adapters/`, `components/`, `distribution/`, `cts/` | Reserved extension boundaries with explicit TODO/readmes; not implemented |
| `.github/` | Read-only CI and proposed contribution templates |

## Quick start

Recommended development environment: Linux or WSL2, Rust stable via rustup, C compiler and linker for bundled SQLite, Python 3.11+ (spec verification needs `jsonschema`), Git. This package contains source only, not a precompiled binary. macOS can be tried for the local pilot, but is not yet verified. Do not deploy on a phone or expose the CLI to other users.

Run static validation and an independent executable check (no Rust required for these checks):

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r spec/requirements.txt
python spec/validate.py
python tools/verify_pilot.py
python tools/verify_layout.py
```

On a machine with Rust and access to dependencies:

```sh
cargo generate-lockfile
cargo test --workspace --locked
cargo build --workspace --locked
cargo clippy --workspace --all-targets --locked
```

The initial lockfile is intentionally absent because Cargo was not available in the authoring environment; review and commit `Cargo.lock` after the first dependency resolution. Run `cargo fmt --all` before the first merge and pin the validated toolchain and dependencies. CI will run the Rust tests, not mark them passed automatically.

### Local simulated lifecycle

After the build succeeds, run in a private, empty development directory. Each command is a separate process to exercise persistence. No LLM API or actual sensor is needed.

```sh
mkdir -p .paos
chmod 700 .paos
umask 077
./target/debug/paos .paos/demo.db init
./target/debug/paos .paos/demo.db grant grant:demo 300 1
./target/debug/paos .paos/demo.db invoke grant:demo req:one
./target/debug/paos .paos/demo.db invoke grant:demo req:one
./target/debug/paos .paos/demo.db status
./target/debug/paos .paos/demo.db revoke grant:demo
./target/debug/paos .paos/demo.db invoke grant:demo req:one
```

Expected, not yet observed from Rust in the authoring environment: first invocation returns `simulated: true`, temperature `25.3`, `replayed: false`; duplicate returns the same stored result with `replayed: true`; completed invocation count remains 1; after revocation the replay and new calls are rejected with `REVOKED`. Use a fresh DB for each run, because IDs and revoked grants cannot be reused. Never point the CLI at an existing application database.

## Start developing with an AI agent

Open the repository root in Codex, read [AGENTS.md](AGENTS.md), then use [docs/CODEX-START.md](docs/CODEX-START.md). Start with G0/G1; do not generate the entire OS in one pass. See [the pilot scope](docs/PILOT-001.md) and [traceability](docs/TRACEABILITY.md) before modifying authorization or persistence. Every PR must distinguish tests actually run, partial coverage and open risks.

## Status and licensing

The v0.3 documents are proposals; the 134 semantic APIs are a catalog, not finalized RPC IDL. All 89 full-system CTS cases remain `not_run`. The supplied SQL and independent policy oracle were executed successfully; Rust compilation and Rust tests have not been verified here. See `PROGRESS.md` and `VALIDATION.txt`.

The proposed license is Apache-2.0 for original source and specifications, to be adopted by the project owner after ownership, patent and dependency review. The candidate full text is in `licenses/Apache-2.0.proposed.txt`. **No public repository or release has been created and the license has not been finalized.** Before public release, the owner must confirm the license, copy the approved text to `LICENSE`, update the README/NOTICE, resolve ADR-020 and complete [the publication checklist](docs/GITHUB-PUBLISH.md). Existing dependencies retain their licenses; trademarks and compatibility certification are separate. The repository intentionally excludes private BP, financing, actual credentials and user data.

## Language strategy (v0.3 architecture)

Rust/SQL trusted reference Core, C Micro, Python-first harness/skills, TypeScript second harness/ordinary UI; other languages may conform. Read §§31–35 and [ADR-022](spec/adr/ADR-022-language-strategy.md). The kit version identifies a documentation/contract synchronization; Rust workspace source and version remain the original v0.1 pilot. No new runtime or SDK is implemented.

---

# 中文入口 / Chinese edition

完整中文 README（包括目录、命令、示例、许可证及开发边界）见 [README.zh-CN.md](README.zh-CN.md)。本包是 v0.3 架构 + v0.2 Starter Kit 的双语归档，全部开发说明和社区政策提供中英文，机器契约只保留一份。请从 [BILINGUAL-INDEX.md](BILINGUAL-INDEX.md) 阅读；CTS 中文逐条对照见 [localization/acceptance.zh-CN.md](localization/acceptance.zh-CN.md)。
