# PAOS v0.5 — Standalone English specification kit

> This directory contains the English spec in the unified repository. Shared files are under `spec/`; run `python spec/validate.py` from the repository root. The standalone package commands/relative paths below are to be interpreted accordingly.

**Status: architecture draft · 2026-12-17 · not production software.**

## Strategy

- Prioritize ports to existing x86_64 PCs and ARM64 boards. Keep PAOS ONE as the long-term open, integrated device. Track hosted execution, physical boot and product acceptance separately.
- An open, user-controlled OS across devices, starting with a value-for-money assistant device. The mobile line aims to provide an independent alternative to Android and iOS.
- Minimal core and optional components with full install/disable/uninstall/replace; user assets independent of components and devices.
- Open specs, reference implementation, SDK, CTS, community and multiple stores; one policy for model selection on this device, other personal-domain devices and cloud services.

## Reading order

1. `PAOS-Architecture-v0.5-en.md`: complete 44-chapter architecture, 105 requirements; §§01–30 preserve the v0.2 baseline; §§31–35 define the language strategy. Chapters 36–39 cover hardware and software co-design. Chapters 40–44 cover target builds, native intelligence and decision evidence.
2. `contract.json`: 134 semantic APIs, five protocol families, three profiles, requirement levels, lifecycle, product tiers, state machines and bilingual requirements.
3. `schemas/paos-core.schema.json`: 16 inherited core DTOs (schema 0.1); `schemas/paos-components.schema.json`: 5 supplemental DTOs (schema 0.2).
4. `examples/domain-fixture.json`, `examples/component-fixture.json`: 60+5 fictional records, including unauthorized/approval-pending compute and planned removal.
5. `tests/acceptance.json`: 118 planned acceptance cases, all not_run.
6. `AGENTS.md`, `validate.py`, `requirements.txt`, `VALIDATION.txt`: AI implementation guide, static validation and results.
7. `CHANGELOG.md`: changes through v0.5, retained history, migration and open decisions.

Each language is independently packaged; machine files are shared byte-for-byte. Resolve conflicts with joint ADRs.

## Validate

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python validate.py
```

Checks structures, references, traceability, state machines and negative structural examples. Does not demonstrate execution, crypto, isolation, uninstall, hardware, communications or commercial validation. Start with §22 G0/G1 and §30 V0; then independent boot, dual-kernel, scripting, lifecycle and communications.

## Hardware and software co-design in v0.4

[ADR-028](../adr/ADR-028-open-hardware.md) links chapters 36–39 with the [reference terminal](../../hardware/README.md). The 12 new cases are a test plan. The earlier [v0.3 document](PAOS-Architecture-v0.3-en.md) stays available for comparison.

## Language work retained from v0.3

- `language-matrix.json`: 48 modules with preferred/alternative languages, trust labels and Gates.
- `language-evaluation.json`: 10 project-specific comparisons, unexecuted, empty results.
- `adr/ADR-022-language-strategy.md`: proposed language baseline (ADR-021 is already the local pilot).

## v0.5 · Native intelligence · 2026-12-17

[ADR-029](../adr/ADR-029-intelligence.md) connects configuration ratings, budget-aware scheduling and per-operation service declarations. §§40–44 add REQ-091–105 and CTS-102–118, including target builds and decision privacy. All 118 system cases remain `not_run`. Runtime APIs and grants are unchanged. Existing listings need reviewed declarations before automatic selection.
