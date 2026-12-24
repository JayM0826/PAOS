# Starting a PAOS session in Codex

**New checkout** · [Windows and Linux takeover](../management/TAKEOVER.md). A short prompt is enough. “Take over PAOS, check the environment and report the current handover.” / 新检出请按[接管指南](../management/TAKEOVER.md)执行。可直接说「接管 PAOS，检查环境，汇报当前交接」。

**Returning sessions** — Follow [the resume protocol](../management/README.md). Read CURRENT, HANDOVER and MODULES, check Git and CI, then continue the authorized task. The first-session example below describes the original pilot baseline.

For Rust pilot or QEMU runs, use the [Cargo input cache guide](CI-INPUT-CACHE.md) to interpret a hit or miss. Check build and test results separately.

**New batch** · Start in the project directory with the authorized batch number. Follow [the three session roles](../management/BATCHES.md). For batch 6 run `python -B tools/batch_brief.py --batch 6 --check-main` and confirm the reviewed merge, CI at that exact revision and the absence of another integrator. On failure reconcile before writing. A same-batch restart uses its task record and original branch.

Open the repository root. The integrator follows the [review and merge procedure](../management/README.md) for authorized development. Use the current batch brief if the example below has expired.

## Batch 6 example for a fresh session

```text
Start PAOS batch 6 from the project root. Read AGENTS.md and management/README.md, then run python -B tools/batch_brief.py --batch 6 --check-main. Verify the exact main CI, open PRs and task ownership. Preserve local work. Resolve drift or an existing claim before starting. Deliver the QEMU console milestone within the budget in management/HANDOVER.md. Keep continuous mode off and use at most eight concurrent subagents including reviewers. Implement, independently review, test, record, push, merge when checks pass and verify main. Update the bilingual handover, then stop after batch 6.
```

## Historical pilot prompt for WP-001 and WP-010 only

You are the PAOS core developer. Read `AGENTS.md`, `README.md`, `ROADMAP.md`, `PROGRESS.md`, `docs/PILOT-001.md`, `docs/TRACEABILITY.md`, the complete architecture in `spec/en/` or `spec/zh/`, `spec/contract.json`, `spec/schemas/`, and `spec/tests/acceptance.json`, `spec/language-matrix.json`, `spec/language-evaluation.json`, and ADR-022.

Your initial scope is WP-001 and WP-010 (G0/G1 local pilot stabilization). Do not implement the entire OS or real external capabilities.

1. Inspect repository and report architecture/contract conflicts and missing requirements. Check that all 118 canonical CTS statuses remain `not_run`. Do not overwrite the original spec without an ADR.
2. Check tools, OS, available disk, network and Rust versions. If Rust is unavailable, explain the blocker; do not fabricate build results. On a supported Linux/WSL environment with approved dependency access, generate and review Cargo.lock, run `cargo fmt --all`, `cargo test --workspace --locked`, `cargo build --workspace --locked`, and `cargo clippy --workspace --all-targets --locked`. Record actual toolchain/dependency versions and outputs. Fix build/test failures in small commits; no unnecessary dependencies. Do not run commands that expose user credentials or modify the host outside this workspace.
3. Run `python spec/validate.py`, `python tools/verify_pilot.py`, `python tools/verify_layout.py`. The Python oracle is not Rust execution; keep separate evidence.
4. Exercise the documented CLI on a fresh isolated development DB. Verify first invocation, identical replay without extra quota, wrong actor/domain/version/time, quota exhaustion, restart, revocation, and conflicting replay. Add tests for gaps and record stdout/stderr/exit status. The temperature is fictional; no network, model, script, real device or payment.
5. Review unresolved ADR-004, 005, 007, 009, 012, 017, 020, 021, 022. Propose a narrow detailed IDL and authorization matrix for next slice WP-002/WP-011, distinguish peer identity from request data and durable local state from external effects. Present security-sensitive decisions for maintainer approval before implementing them. Preserve user data ownership and install/uninstall rules. Do not weaken rules or invent crypto.
6. Update `PROGRESS.md` and traceability with actual evidence, not assumptions. Submit a plan and diff summary with explicit outstanding risks. Keep canonical Gate numbering G0-G7 and V0-V4. Do not claim any complete system CTS solely from pilot tests. Do not publish or push to GitHub, adopt license, access actual secrets, or create production service.

Deliver only a reviewable, tested baseline and the next implementation plan. Preserve the Rust pilot; do not install Python/TypeScript production runtimes or change language solely to run a benchmark. The first objective is a reliable local core that works with no LLM, not a demo that simply calls a model.

## Historical follow-up prompts

- **WP-002**: generate proposed per-method IDL and DTO conversions from the canonical schemas; include errors, actor/domain/target, input/output, version, concurrency, timeout, replay and authorization rules. Write ADR and contract tests. Stop before production protocol changes without review.
- **WP-011**: after ADR approval, implement a separate trusted daemon and authenticated local IPC; prove peer credentials cannot be spoofed; no untrusted caller can issue arbitrary grants. Keep CLI a client, not the authority. Add negative tests and isolation evidence.
- **WP-013**: implement component deployment and removal journal after IDL freeze; dependency checks, last required provider protection, drain/revoke, retained user assets, recovery after interruption; install only controlled mock packages.
- **WP-020**: after local protocol/auth review, implement shared Micro SDK and two backend ports; same CTS, feature negotiation, no insecure downgrade. Measure RAM/latency and log actual target evidence.

- **WP-003**: preregister bounded language comparisons from the matrix and evaluation plan. Freeze fixtures, independent negative tests, model/harness/toolchain, budgets and target hardware. Execute only after owner approval and available tools; record failures, uncertainty, costs and resources. Hard security/function/recovery gates precede efficiency. No language ranking, no fabricated results, no wholesale rewrite.

---

# 在 Codex 中启动 PAOS 会话

**恢复已有项目** — 遵循[恢复流程](../management/README.md)。读取 CURRENT、HANDOVER 和 MODULES，核对 Git 与 CI 实况，再继续已授权任务。下方首次会话示例描述原始试点基线。

核对 Rust 原型或 QEMU 作业时，按 [Cargo 输入缓存指南](CI-INPUT-CACHE.md)判断是否命中，另行核实构建与测试结果。

**新批次** · 在项目目录按授权批次启动，遵循[三层会话分工](../management/BATCHES.md)。第六批执行 `python -B tools/batch_brief.py --batch 6 --check-main`，确认受审合并、该提交的 CI 及没有其他集成人占用。失败时先核对差异再写入。批内重启沿用任务记录与原分支。

打开仓库根目录。集成人依照[评审与合并流程](../management/README.md)完成授权范围内的研发。若下列示例已过期，使用当前批次交接摘要。

## 第六批新会话示例

```text
启动 PAOS 第六批研发。读取 AGENTS.md 和 management/README.md，执行 python -B tools/batch_brief.py --batch 6 --check-main。核对该主线提交的 CI、开放 PR 和任务归属，保留本地工作，核清差异与重复接手风险。按 management/HANDOVER.md 的预算完成 QEMU 串口控制台演示。不开持续模式，含评审在内最多并行 8 个子 Agent。负责实现、独立审核、测试、记录、推送、检查通过后合并及主线复验，更新双语交接后结束本批。
```

## 历史试点提示词，仅供 WP-001 与 WP-010 参考

你是 PAOS 核心开发工程师。阅读 `AGENTS.md`、README、ROADMAP、PROGRESS、`docs/PILOT-001.md`、`docs/TRACEABILITY.md`、`spec/en/` 或 `spec/zh/` 完整架构、contract、schemas、acceptance、language-matrix、language-evaluation 和 ADR-022。

初期仅 WP-001 和 WP-010（G0/G1 本地原型稳定），不实现全 OS 或真实外部能力。

1. 检查架构/契约冲突及缺失需求；118 CTS 应全部 not_run。不经 ADR 不覆盖原规范。
2. 检查工具、OS、空间、网络和 Rust 版本。工具缺失记录阻塞，不虚构编译结果。Linux/WSL 且批准依赖访问时，生成/审查 Cargo.lock，执行 `cargo fmt --all`、`cargo test --workspace --locked`、`cargo build --workspace --locked`、`cargo clippy --workspace --all-targets --locked`。记录实际版本和输出，小批修复，不引入无关依赖，不暴露凭据、不在工作区外修改宿主。
3. 运行 `python spec/validate.py`、`python tools/verify_pilot.py`、`python tools/verify_layout.py`、`python tools/verify_bilingual.py`。Python oracle 不等于 Rust，证据分开。
4. 使用全新隔离 DB 验证 CLI：首次调用、相同重放不重复扣额、错误 actor/domain/version/time、耗尽、重启、撤权、冲突重放；补测试并记录 stdout/stderr/退出码。温度虚构；无网络、模型、脚本、真实设备或支付。
5. 审查 ADR-004/005/007/009/012/017/020/021/022；为 WP-002/WP-011 提议窄 IDL 与授权矩阵，区分对端身份/请求数据和本地持久/外部副作用。安全敏感决定先获维护者批准，保留用户数据和安装卸载规则；不降级、不自创密码。
6. 更新 PROGRESS 与追踪，真实证据而非假设；交付计划、差异摘要及风险；保留 G0–G7/V0–V4，不用 pilot 证明完整 CTS；不擅自发布/推送/采用许可/访问秘密/建生产服务。

仅交付可审查、已测试基线与下一步计划。保留 Rust pilot，不为基准测试预装生产 Python/TS 或改语言。第一目标是无需 LLM 的可靠本地核心，不是仅调用模型的 demo。

## 历史后续提示
- WP-002：依据共享 Schema 提议逐方法 IDL 与 DTO 转换，覆盖错误、主体/域/目标、输入输出、版本、并发、超时、重放、授权；ADR 与契约测试，生产协议变更先审查。
- WP-011：ADR 通过后独立可信 daemon 和认证 IPC；证明对端不可伪造、不可信调用者不能签任意 Grant；CLI 是客户端而非权威，增加负向与隔离证据。
- WP-013：IDL 冻结后实现部署/卸载 journal、依赖和最后提供者保护、排空/撤权、资产保留、中断恢复；只装受控模拟包。
- WP-020：协议/认证审查后共享 Micro SDK 和两个端口，同 CTS、特性协商、不降级；测 RAM/延迟，记录实际目标证据。
- WP-003：预注册有限语言对照，冻结样例、独立负向测试、模型/Harness/工具版本、预算和硬件；仅所有者批准和工具可用后执行；记录失败、不确定性、成本与资源。安全/功能/恢复硬门槛优先，不虚构排名或结果，不整体重写。
