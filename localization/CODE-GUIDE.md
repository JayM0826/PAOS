# Source and build guide | 源码及构建双语说明

The source is single-copy, unchanged from Starter Kit v0.2.0-docsync. All original comments and command strings are retained; this guide explains them in Chinese and English. 源码只保留一份，沿用 Starter Kit v0.2.0-docsync；保留原注释及命令，中文对照在本指南。For implementation details see the bilingual `docs/PILOT-001.md` and architecture. 详细边界见双语原型文档及架构。

| Path | English | 中文 |
|---|---|---|
| `Cargo.toml`, `crates/*/Cargo.toml` | Rust workspace membership and dependencies; no committed lockfile yet | Rust workspace 成员、依赖，尚无已解析锁文件 |
| `rust-toolchain.toml` | Provisional stable toolchain | 暂定 stable 工具链 |
| `crates/paos-types/src/lib.rs` | Narrow pilot DTOs and canonical transition lookup | 狭窄本地 DTO 与权威转换表查询 |
| `crates/paos-policy/src/lib.rs` | Deterministic checks of identity/scope/state/time/quota | 确定性身份、范围、状态、时间及配额检查 |
| `crates/paos-core/src/lib.rs` | Local SQLite lifecycle and fixed simulated read, not production security | 本地 SQLite 生命周期及固定模拟读取，不是生产安全边界 |
| `crates/paos-cli/src/main.rs` | Local development CLI; outputs simulated | 本地开发 CLI，输出明确模拟 |
| `crates/paos-core/tests/pilot.rs` | Authored persistence, replay, lifecycle and concurrency tests | 已编写的持久、重放、生命周期和并发测试 |
| `crates/paos-cli/tests/cli.rs` | Authored CLI process tests | 已编写 CLI 进程测试 |
| `pilot/schema.sql`, `pilot/seed.sql` | Proposed internal schema and fictional seed, no production grants | 内部候选数据库结构及虚构初始数据，非生产 Grant |
| `spec/validate.py` | Static DTO, references, requirements, state, planned CTS and language-matrix checks | 静态 DTO、引用、需求、状态、计划 CTS、语言矩阵校验 |
| `tools/verify_pilot.py` | Independent Python oracle, SQLite smoke and extracted SQL checks, not Rust | 独立 Python oracle、SQLite 冒烟及内嵌 SQL 检查，不是 Rust 验证 |
| `tools/verify_layout.py` | Static layout checks | 静态仓库布局检查 |
| `tools/verify_bilingual.py` | Bilingual packaging and test ID alignment check | 双语归档及测试编号一致性检查 |
| `.github/workflows/ci.yml` | Read-only CI: spec/oracle/layout, then independent Rust job | 只读 CI：规范/oracle/布局与独立 Rust 作业 |
| `.editorconfig`, `.gitattributes`, `.gitignore` | Text formatting, Git line handling and ignored local outputs | 文本格式、Git 换行规则与忽略本地产物 |
| `spec/requirements.txt` | Python validation dependencies | Python 校验依赖 |

## Source comments / 原代码注释对照

These are translations of the existing explanatory comments, not modifications to the source. 以下解释对应原代码中的说明注释，不修改实际执行逻辑。

### Rust CLI
- Local-only development CLI. All outputs are explicitly simulated. 仅本地开发 CLI；所有输出显式标为模拟。
- Never silently create a DB for commands other than explicit init. 除明确 init 外，不静默建库。

### Rust Core
- SQLite-backed local reference slice. No network listener, execution sandbox, crypto identity or real device operations. Not a security boundary against the OS account that owns the database. 基于 SQLite 本地参考切片；无监听、沙箱、密码身份或真实设备操作；不能抵御拥有 DB 的 OS 账户。
- Open only a user-owned, trusted development database. No secret material. 仅打开用户拥有的可信开发库，不含秘密。
- A memory-only test DB may report "memory"; never treat it as durable. 内存测试库可能报告 memory，不视为持久。
- INSERT OR IGNORE never reactivates revoked fixtures on restart. 重启时 INSERT OR IGNORE 不激活已撤权样例。
- Explicit local CLI operation represents a trusted operator in the mock, not proof of human approval, signed grant or production API. 本地 CLI 显式操作代表模拟中的可信操作者，不证明人类批准、签名授权或生产 API。
- Only the fixed local simulated actor can execute; never expose over IPC/RPC until actual authentication and trust boundaries exist. 仅固定本地模拟主体执行；真实认证及信任边界前不暴露 IPC/RPC。
- Validate first; arbitrary request strings never become stored audit IDs. 先验证；任意请求字符串不作为存储审计 ID。
- Authenticate and recheck current grant before reading previous receipt. 读旧回执前验证模拟身份并复查现 Grant。
- Fixed built-in capability only; no untrusted program or external effect. 仅固定内置能力；无不可信程序或外部副作用。
- Deterministic pure mock result; no GPIO, network, real order or script. 确定性纯模拟结果；无 GPIO、网络、真实订单或脚本。
- Local operator inspection only; do not expose counts as multi-tenant API. 仅本地操作者检查；不将计数暴露为多租户 API。
- Log authenticated local actor, not claimed actor or another domain. 记录可信本地模拟主体，不记录客户端冒称主体或其他域作为授权身份。

### Rust policy/types
- Deterministic authorization for one read-only built-in local capability. OS account is trusted; no remote authentication. 单一只读本地内置能力的确定性授权；信任 OS 账户，无远端认证。
- Check scope, identity, state and time before saved result lookup; quota reserved in same DB transaction as new effect. 查历史结果前检查范围、身份、状态和时间；新模拟副作用和配额同事务。
- Narrow local pilot types, not complete v0.2 wire DTOs. 狭窄本地 pilot 类型，不是完整 v0.2 wire DTO。
- Derived from trusted local state, never from model-supplied request fields. 由可信本地状态派生，不采用模型提供的字段作为身份。
- Check authoritative v0.2 transition table, not a second copy. 查权威状态转换表，而非复制一份规则。

### SQL and Python
- PILOT-001 local, single-writer-authority, deterministic read-only mock; not final wire DTO; no secrets/remote credentials. 单本地权威的确定性只读模拟；非最终 wire DTO，不放秘密/远端凭据。
- Append-only at API/SQL layer, not tamper-proof against DB owner. API/SQL 层仅追加，不防 DB 所有者篡改。
- Fictional non-authenticated local actors only; never import production grants. 仅虚构未认证主体，绝不导入生产授权。
- Negative structural cases are not actual semantic enforcement. 负向结构测试非真实语义强制。
- Packaged document requirement traceability and coverage; supplemental structures and cross-file references; no grant or code execution. 文档需求追踪及覆盖、补充结构和跨文件引用；不执行授权或代码。
- v0.3 metadata consistency, not runtime execution. v0.3 元数据一致性，不是运行执行。
- Simulate atomic read-only mock and abort before commit; completed mock not a test of an external effect/Rust binary; parse embedded SQL independently. 模拟原子只读事务并在提交前中止；完成模拟不证明外部副作用或 Rust 二进制；独立解析内嵌 SQL。

## CI labels and status / CI 标签及状态

`spec-and-pilot-oracle` = 规范及原型 oracle 检查; `rust-local-pilot` = Rust 本地原型; `Toolchain` = 工具链; `Resolve initial lockfile only if missing` = 仅缺失锁文件时初次解析。CI 仅定义流程，未执行远端 GitHub CI。The workflow is authored, not remotely executed. Build commands are unchanged; record exact tool versions and evidence. 编译命令不翻译，必须记录实际工具版本及证据。
