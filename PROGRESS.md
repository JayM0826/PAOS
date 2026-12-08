# PAOS development evidence and outstanding work

Status: **Developer Starter Kit v0.2.0-docsync / partial G0 and authored G1 pilot**. Architecture updated to v0.3. The Rust/SQL pilot source and workspace version are unchanged. Do not present the starter as a bootable OS or security-certified implementation.

| Deliverable / test | Evidence at delivery | Status |
| --- | --- | --- |
| Canonical EN + ZH v0.3 architecture, machine contracts and fixtures | Earlier requirements/CTS preserved; shared v0.3 artifacts match | PASS (file integrity) |
| Spec structure and examples | `python spec/validate.py`: 35 chapters, 78 REQs, 65 fictional records, 21 record kinds, 89 planned CTS, 14 negative structural cases, state/contract checks | PASS (static) |
| Independent authorization oracle | `python tools/verify_pilot.py`: 21 local vectors, including denied scope, identity, version, epoch, expiry, revoked, exhausted quota and replay eligibility | PASS (Python oracle, not Rust) |
| Shared SQLite schema | Python SQLite constraints, transaction rollback on close, receipt uniqueness, audit trigger, reopen and revocation persistence, integrity check | PASS (SQLite smoke, not power-loss/production) |
| Embedded SQL literals | Python SQLite prepared 23 literal queries extracted from Rust; verified seeded context lookup | PASS (SQL syntax/lookup, not Rust) |
| Workspace layout | `python tools/verify_layout.py`: 4 crate manifests, 4 embedded include paths, no BP or runtime database | PASS (static) |
| Rust source and tests | Four crates authored, including unit, policy, DB lifecycle, concurrent duplicate and CLI process tests | AUTHORED / NOT RUN |
| Rust compile, format, dependency resolution and Cargo.lock | `cargo`, `rustc` absent; prior download source DNS unavailable; current environment still has no cargo/rustc | BLOCKED / NOT RUN |
| GitHub CI workflow | Added read-only permission workflow; has not run remotely | AUTHORED / NOT RUN |
| Language strategy and evaluation plan | 48 modules and 10 tasks; ADR-022, no comparative results | DESIGN / NOT RUN |
| Full-system CTS | All 89 canonical cases remain `not_run` | NOT RUN |
| Secure daemon, actual identity, sandbox, remote device, component install/uninstall, LLM, communication, QEMU and production hardware | Explicitly outside pilot scope; reserved directories are not implementations | PLANNED |
| Open source publication and license | Proposed Apache-2.0 text included; owner approval, patent/license checks and public repository creation pending | PENDING OWNER |

## Next actions (in order)

1. Use Linux/WSL with rustup and a C compiler. Run WP-001 from `docs/CODEX-START.md`; resolve/review `Cargo.lock`, format, compile and run all tests, record real outputs. Fix any source errors. The kit cannot assert successful Rust compilation yet.
2. Review ADR-021/022 and existing ADR-004/005/007/009/012/020. Complete the narrow full DTO/IDL, authentication, permission and durability design (WP-002), then implement the local daemon and protected broker boundary. Never expose the mock CLI as a remote service.
3. Complete G1 gates, including component-removal persistence, failure/recovery, real authorization enforcement and negative tests. Use G2-G7 and V0-V4 in canonical roadmap for later work.
4. Confirm name, IP rights, patent strategy, licenses, actual maintainers and private security reporting. Only then publish on GitHub. Candidate license is not finalized by this kit. Keep commercial BP out of public repo.

See `VALIDATION.txt` for the actual locally run checks. CI does not constitute passed evidence until it runs successfully on a real commit. Record changes in `CHANGELOG.md` and `docs/TRACEABILITY.md`.

Documentation-only synchronization: re-executed static spec/layout and independent Python/SQL smoke; no Rust compilation, real IPC, new runtime, cross-language SDK or hardware benchmark. WP-003 must pre-register and later execute approved comparisons; do not infer results from the new contract.

---

# 实际研发证据与待办（中文）

状态：Starter Kit v0.2.0-docsync，部分 G0 与已编写的 G1 pilot；架构 v0.3。Rust/SQL 原型及 workspace 版本不变，不是可启动 OS 或安全认证实现。

| 交付/检查 | 证据 | 状态 |
|---|---|---|
| 双语架构、契约、样例 | 原要求及 CTS 保留，机器文件一致 | 文件完整性通过 |
| 规范 | 35 章、78 REQ、65 虚构记录、21 类、89 计划 CTS、14 负向结构检查、状态/契约检查 | 静态通过 |
| 独立 oracle | 21 向量：范围、身份、版本、epoch、过期、撤权、配额、重放资格 | Python 通过，非 Rust |
| SQLite | 外键/约束、关闭回滚、回执唯一、审计 trigger、重开与撤权持久、完整性 | SQL 冒烟通过，非断电/生产 |
| 内嵌 SQL | 独立 prepare 23 条 SQL 和 seed 上下文查询 | SQL 通过，非 Rust |
| 布局 | 4 manifests、4 include、无 BP/运行数据库 | 静态通过 |
| Rust | 四个 crate、单元/策略/DB/并发/CLI 测试 | 已编写，未运行 |
| Rust 编译/格式/锁文件 | cargo/rustc 缺失，先前下载 DNS 不可用 | 阻塞，未运行 |
| GitHub CI | 只读工作流 | 已编写，未远程执行 |
| 语言选择 | 48 模块、10 实验、ADR-022 | 设计，未运行 |
| 系统 CTS | 全部 89 项 not_run | 未运行 |
| 安全 daemon、真实身份、沙箱、远程设备、组件、LLM、通信、QEMU、硬件 | pilot 范围外、预留目录非实现 | 计划 |
| 开源发布 | Apache-2.0 候选；所有者批准/专利/许可/公开仓库待办 | 待确认 |

下一步：1. Linux/WSL 使用 rustup/C 编译器，WP-001 解析审查 Cargo.lock、格式化、编译、测试，记录输出并修复。2. 审查 ADR-021/022 与 004/005/007/009/012/020，WP-002 完成最小 DTO/IDL、认证/授权、持久化设计，再实现 daemon/受保护 broker；勿开放模拟 CLI。3. 完成 G1，包括卸载持久、失败恢复、真实授权、负向测试；后续使用原 G2–G7/V0–V4。4. 确认名称、权属、专利、许可、维护者、私密漏洞渠道，再公开 GitHub；BP 不入公开工程。

详见 VALIDATION.txt。CI 需要在真实 commit 实际通过。保持 CHANGELOG 和 TRACEABILITY 更新。文档同步不证明 Rust、IPC、运行时、SDK、硬件；WP-003 预注册后实测，不能从契约推导实验结果。
