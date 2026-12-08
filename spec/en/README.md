# PAOS v0.3 — Standalone English specification kit

> This directory contains the English spec in the unified repository. Shared files are under `spec/`; run `python spec/validate.py` from the repository root. The standalone package commands/relative paths below are to be interpreted accordingly.

**Status: architecture draft · 2026-12-08 · not production software.**

## Strategy

- Value-for-money personal assistant device, not a cheap device; task-first entry, long-term independent platform replacing Android/iOS.
- Minimal core and optional components with full install/disable/uninstall/replace; user assets independent of components and devices.
- Open specs, reference implementation, SDK, CTS, community and multiple stores; online intelligence and local/distributed execution.

## Reading order

1. `PAOS-Architecture-v0.3-en.md`: complete 35-chapter architecture, 78 requirements; §§01–30 preserve the v0.2 baseline; §§31–35 define the language strategy.
2. `contract.json`: 134 semantic APIs, five protocol families, three profiles, requirement levels, lifecycle, product tiers, state machines and bilingual requirements.
3. `schemas/paos-core.schema.json`: 16 inherited core DTOs (schema 0.1); `schemas/paos-components.schema.json`: 5 supplemental DTOs (schema 0.2).
4. `examples/domain-fixture.json`, `examples/component-fixture.json`: 60+5 fictional records, including unauthorized/approval-pending compute and planned removal.
5. `tests/acceptance.json`: 89 planned acceptance cases, all not_run.
6. `AGENTS.md`, `validate.py`, `requirements.txt`, `VALIDATION.txt`: AI implementation guide, static validation and results.
7. `CHANGELOG.md`: changes from v0.2, retained history, migration and open decisions.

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

## v0.3 additions

- `language-matrix.json`: 48 modules with preferred/alternative languages, trust labels and Gates.
- `language-evaluation.json`: 10 project-specific comparisons, unexecuted, empty results.
- `adr/ADR-022-language-strategy.md`: proposed language baseline (ADR-021 is already the local pilot).

Core/extension schemas, 65 fictional records and 134 semantic APIs are retained. This revision adds architecture decisions and test plans, not implemented RPC or updated Rust runtime code. First actually compile/test the existing G0/G1 pilot, then finalize IDL and execute language evaluation.
