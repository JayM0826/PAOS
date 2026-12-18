# v0.5 · Native intelligence · 2026-12-17

[ADR-029](../adr/ADR-029-intelligence.md) connects configuration ratings, budget-aware scheduling and per-operation service declarations. §§40–44 add REQ-091–105 and CTS-102–118, including target builds and decision privacy. All 118 system cases remain `not_run`. Runtime APIs and grants are unchanged. Existing listings need reviewed declarations before automatic selection.

The platform vision covers user control and continuity across devices. Android/iOS replacement is a mobile product goal. CTS-071 separates product and port reviews. CTS-117 covers equal discovery rights. CTS-118 checks model placement across local devices, personal-domain peers and cloud providers under one policy.

# v0.4 draft · 2026-12-17

- Prioritize ports to existing x86_64 PCs and ARM64 boards. Keep PAOS ONE as the long-term open, integrated device. Track hosted execution, physical boot and product acceptance separately.

- [Chapters 36–39](PAOS-Architecture-v0.4-en.md#s36), REQ-079–090 and CTS-090–101 define the open reference terminal, modification, physical controls, recovery and evidence. [ADR-028](../adr/ADR-028-open-hardware.md) records alternatives and migration.
- Aligned legacy version text in REQ-024/028/032/038. Existing behavior, 134 method names, runtime schemas and G0–G7/V0–V4 stay in place. The 101 system cases are planned.

## Draft addendum · 2026-12-17

- Added [WP-053 / ADR-027](../adr/ADR-027-service-discovery.md) to sections 8.1 and 17 for review. The eight candidate operations and read-only examples are outside the 134-method v0.3 catalog. No runtime change.

# v0.3 (2026-12-08)

- Retain all 30 v0.2 chapters, REQ-001–063, CTS-001–073; add §§31–35, REQ-064–078 and CTS-074–089.
- ADR-022 language strategy (ADR-021 remains the Starter Kit pilot); 48-module matrix, 10 evaluation tasks, cross-language SDK/IDL and AI engineering quality standards.
- Preserve 134 semantic APIs, 21 DTO types, 65 fictional records; core schema 0.1 and extension schema 0.2 unchanged. No wire changes or production implementation claim.
- Retain G0–G7/V0–V4, add work package WP-003. Rust build, target measurements, all system CTS and language evaluation remain pending. Bilingual static validation only.

---

# v0.2 changelog

- Preserve REQ-001–041 and core record schema 0.1; add REQ-042–063 and chapters 25–30; revise original 24 chapters.
- Product: value-for-money assistant entry, premium options, long-term Android/iOS replacement; tiers independent of Profile.
- Platform: SAL, Compute/Storage/Component Managers, conditional MUST, complete removal lifecycle.
- Supplemental schema 0.2: component_manifest, deployment, removal_plan, compute_job, communication_policy.
- Communications: native capabilities, manual controls, E2EE/egress, compatibility and authorized bridges.
- Openness: public references/SDK/CTS, community governance, multiple stores, licensing pending.
- Migration: old core shapes readable; new Full features require actual verification, never synthetic security evidence; revalidate components/grants and preserve assets.
- Open work: full RPC/crypto, actual component lifecycle, native communications, production BSP/BOM, licensing and community publication, live CTS. ADR-015–020 remain proposals/open.
