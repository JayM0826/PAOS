# ADR-021: Narrow local mock reference slice (PILOT-001)

- Status: proposed; implementation scaffold authored, owner review pending.
- Related: ADR-001, 003, 004, 005, 007, 009, 012, 015-020; REQ-004, 009-014, 017-019, 034, 038-041, 063.
- Scope: G0/G1 only. Does not supersede v0.2 canonical requirements or authorize production operation.

## Decision

Use Rust workspace with serde and SQLite (`rusqlite` bundled), a fixed read-only simulated capability, a trusted local CLI, projected internal DTOs, SQL transactions and shared policy vectors. No cryptographic grant, network, external side effect, runtime or general component install. Use SQLite foreign keys, WAL, FULL synchronous and unique invocation ID. Keep the bilingual architecture intact and one shared machine contract; validate both languages from monorepo layout.

## Rationale and alternatives

A fully authenticated distributed daemon is too broad before IDL/security reviews. A pure in-memory demo would not expose durability/replay issues. A local SQL mock exercises state and policy while reducing risk. The test oracle is Python stdlib, not a second production implementation. Cargo dependencies are proposed, not vendor-audited or lockfile-pinned until the first build. Rust stable toolchain is provisional. No root LICENSE is finalized; proposed Apache-2.0 (including specs for simplicity) requires ADR-020 approval. This is a change from the earlier optional CC BY document recommendation, not a license grant.

## Consequences and required follow-up

- Explicitly separate pilot projection from final wire DTO, fake actor from authentication, local clock from trusted time, SQLite commit from external effect exactly-once.
- Recheck current grant before replay; persist quota and simulated receipt atomically. A DB owner can tamper with data. Audit triggers are not a security guarantee. No trust in unverified device/feature claims.
- Freeze full IDL and errors, principal enrollment/local IPC, consent, grant signature/revocation/time, journal/outbox, schema version migrations, limits and sandbox before accepting real callers or effects. Add fault injection and actual CTS. Run Rust build and tests, record evidence; review Cargo.lock, licenses and vulnerable dependencies. Do not silently promote this prototype.
- Maintain canonical Gate numbering and requirements. Any scope change requires separate ADR and tests.

---

# ADR-021：狭窄本地模拟参考切片（PILOT-001）

状态：提案；原型源码已写，待所有者审查。关联 ADR-001/003/004/005/007/009/012/015–020、REQ-004/009–014/017–019/034/038–041/063；仅 G0/G1，不替换 v0.2 要求或授权生产。

## 决策
Rust workspace、serde、SQLite（rusqlite bundled）；固定只读模拟、可信本地 CLI、内部投影 DTO、SQL 事务和策略向量。无密码 Grant、网络、外部副作用、runtime 或通用安装。SQLite 外键/WAL/FULL synchronous/唯一调用 ID。保留双语规范及共享契约，monorepo 校验两语言。

## 原因与替代
在 IDL/安全评审前构建完整认证分布式 daemon 范围太大；内存 demo 无法检验持久/重放；本地 SQL 降低风险且覆盖状态/策略。Python stdlib oracle 非第二生产实现。Cargo 候选依赖尚未审计/锁定，stable 工具链暂定。无正式根 LICENSE；原创含规范建议 Apache-2.0，需 ADR-020 批准。这改变先前可选 CC BY 推荐，不构成授权。

## 后果和跟进
- 区分 pilot 投影/final wire、模拟主体/认证、local clock/可信时间、SQLite commit/外部恰好一次。
- 重放前复查 Grant，配额和模拟回执原子保存；DB 所有者可篡改，审计 trigger 非安全保证；不信未验证设备/特性。
- 真实调用/副作用前冻结 IDL/错误、入网/IPC、确认、签名/撤权/时间、journal/outbox、迁移、限额及沙箱。增加故障注入和真实 CTS；编译/测试、记录证据，审查 Cargo.lock/许可/漏洞；不擅自提升为生产。
- 保留 Gate/需求编号；范围变更需 ADR 和测试。
