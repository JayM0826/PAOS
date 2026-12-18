# PAOS coding-agent instructions

This file is a project guide for implementing the proposed PAOS architecture. It is not an authorization token or a deployed security policy.

## Sources of truth

- Read `PAOS-Architecture-v0.5-en.md` in full before making architectural changes. Keep the same sections and REQ IDs as the separately distributed Chinese edition.
- Use `contract.json` for the requirement index, method names, profile features, state machines and error codes. Use `schemas/paos-core.schema.json` for DTO shapes. Neither is a complete production RPC/cryptographic contract.
- Use `tests/acceptance.json` as a test-design backlog, not as evidence of successful execution.
- If sources disagree or a required detail is absent, open an ADR/issue and ask the design owner to resolve it. Do not invent privileges or implicitly choose the weaker policy.

## Non-negotiable boundaries

- The user identity, device identity, harness identity and domain are distinct.
- Core owns authority, personal state and task journals. LLMs, tools, skills and stores propose actions, not permissions.
- Default deny. Authenticate the actor and target, check domain, grant scope, expiry, epoch, version, audience, risk, resource limits and local safety. Recheck at the executor. No raw credentials, arbitrary file access or unrestricted egress in untrusted runtimes.
- Separate Personal and Family/Team domains. Shared hardware does not imply shared data. Multiple Full devices do not imply multiple independent authorities.
- Distinguish Task, Run, Invocation and Transaction. Journal before dispatch; reconcile ambiguous outcomes. Never blindly retry irreversible effects. No implicit success, cancellation or permission escalation.
- Support Profile-specific features and explicit unsupported errors; never claim isolation on an untested platform. Preserve device-local safety independently of the model.
- User data and task history remain portable; private keys are not copied. No global atomicity/exactly-once or immediate offline revocation claims.

## Implementation workflow

1. Choose a small gate from §22. Identify relevant REQ IDs and planned CTS cases.
2. Resolve blocking ADRs (especially crypto, pairing, grant enforcement, RPC IDL, durable journal) before production integration. Use existing vetted libraries rather than custom cryptography.
3. Implement DTOs, validation, deterministic policy, journal, then executor. Add denial, failure, replay, timeout and recovery tests alongside success tests.
4. Run `python validate.py` after spec changes. This is only static validation; run actual unit/integration/security/portability CTS separately and record evidence, environment and versions.
5. Each PR must state scope, linked requirements, changed contracts, migration plan, actual tests and unresolved risks. Never set a planned case to passed without reproducible runtime evidence.

## Initial development boundary

Use Linux Full/Edge and ESP-IDF/FreeRTOS + Zephyr Micro reference implementations. Begin with mock or harmless local sensor capabilities, online grants and deterministic workflows. No real payments, physical safety-critical operations, unsigned offline remote grants, or general untrusted code on Micro. Code can use Rust/C/C++ as suggested; language choice is not normative.


## v0.2 additional non-negotiable product and implementation rules

- PAOS spans device classes, starting with a value-for-money assistant device. Replacing Android/iOS is a long-term mobile goal. Do not impose mobile readiness criteria on unrelated ports.
- Read §25–30. Separate required profile functions from implementations, preinstallation and product tiers. Optional components support install/disable/uninstall/reinstall. Last MUST provider requires safe replacement. Uninstall retains user assets, transaction/audit and task history by default; does not cancel subscription or delete user data. Fresh deployment identity and authority on reinstall.
- `schemas/paos-components.schema.json` and `examples/component-fixture.json` are supplemental DTOs/fictional fixtures, not executable authority. Core schema 0.1 remains. Implement positive and negative tests against REQ-042–063 and new CTS cases.
- Online LLM does not eliminate local compute. Python/JS/WASM optional runtimes; no unverified dependencies/host root. Enforce quotas and egress authority; reserve Core resources.
- Native communications distinguish draft/send/receipt. E2EE plaintext is not automatically exposed to models. No unauthorized closed-service integration or unverified emergency-calling claims.
- Open specifications, reference implementation, SDK, CTS, data formats and build tooling. Licensing/governance pending ADR-020; do not claim existing publication or granted licenses. Community contributions require security review, pinning and supply-chain validation.


## v0.3 language and AI engineering rules

- Read §§31–35, `language-matrix.json`, `language-evaluation.json`, ADR-022. Rust Core/SQL, C Micro, Python first harness/skills, TypeScript second harness/ordinary UI are proposed reference choices, not third-party admission restrictions. Preserve ADR-021.
- First WP-001 real compile/tests of Rust pilot, then WP-002 per-method IDL/authority, WP-003 evaluation design. Keep G0–G7/V0–V4; do not rewrite the repo just to compare languages. Runtimes remain optional/removable without breaking Core, user assets or emergency control.
- Untrusted components use isolated authenticated IPC/network or controlled WASM imports; FFI only reviewed trusted boundaries. All SDKs share contracts; no silent integer/state conversion. Consent independent of ordinary UI.
- Run relevant compile, lint, positive/negative tests, independent oracles, risk/dependency review; lock versions/hashes and record evidence. AI leaderboards, static checks and unavailable tools are not passes. All 118 CTS and 10 language evaluations remain planned. Authority/crypto/unsafe/FFI changes need additional review.
- Synchronize docs, contracts, matrix, evaluation, CI and PROGRESS; do not adopt licenses, publish or enable real transactions automatically.
