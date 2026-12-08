# PAOS | Personal Agent Operating System（个人智能体操作系统）

**Developer Starter Kit v0.2.0-docsync · 架构 v0.3 · Pre-alpha，仅本地模拟**

[English](README.md) · [中文架构](spec/zh/PAOS-Architecture-v0.3-zh.md) · [English Architecture](spec/en/PAOS-Architecture-v0.3-en.md) · [双语索引](BILINGUAL-INDEX.md) · [路线图](ROADMAP.md) · [证据](PROGRESS.md) · [Codex 开发](docs/CODEX-START.md)

PAOS 是以人为主体、以能力、持久事务和用户主权为核心的开放、跨内核、分布式 AI 原生计算平台。首发定位为高性价比个人助理机（不是廉价娱乐手机），通过开放社区构建可互操作软硬件生态，最终成为能够替代 Android 和 iOS 的独立通用移动计算平台。

本仓库是**开发起点，不是已完成的操作系统**。参考实现仅为早期本地只读模拟，不含 Linux daemon、真实身份认证、真实传感器、任意代码运行器、支付、模型连接、生产沙箱或可启动镜像。不要连接真实凭据或私人数据。

## 原则

- 一份规范、Full/Edge/Micro 三规格、多内核与多硬件厂商。
- Profile、Role、Domain、Capability 正交；用户及家庭掌握数据和授权。
- 最小可信核心；可选组件支持安装和卸载；智能可替换；在线模型配合本地与分布式执行。
- 明确授权、内核强制隔离；不可信 Agent 无权自行授予权限。开放标准、实现、SDK、测试与社区治理。
- 性价比及可测事务成果优先，不追求游戏和峰值 AI TOPS。

## 目录地图

| 路径 | 用途 |
|---|---|
| `spec/en/`, `spec/zh/` | 完整 v0.3 中英文架构和指南 |
| `spec/contract.json`, `spec/schemas/`, `spec/examples/` | 唯一机器契约和虚构样例 |
| `spec/language-matrix.json`, `spec/language-evaluation.json` | 48 个模块、10 项待执行对照实验、ADR-022 |
| `spec/tests/acceptance.json` | 89 项系统 CTS 计划，全部 `not_run` |
| `spec/adr/`, `docs/` | 实施决策、原型边界、追踪、Codex 及发布指南 |
| `crates/paos-types/`, `crates/paos-policy/` | Rust 原型类型、状态转换及确定性限域授权 |
| `crates/paos-core/`, `crates/paos-cli/` | SQLite 模拟能力、任务/执行/调用、审计、重放及撤权 CLI |
| `pilot/` | 共享 SQL、虚构初始化数据、21 条策略向量 |
| `tools/` | 独立 Python oracle、SQL 冒烟、源码布局校验 |
| `platform/`, `profiles/`, `sdk/`, `adapters/`, `components/`, `distribution/`, `cts/` | 预留扩展边界，尚未实现 |
| `.github/` | 只读 CI、贡献模板草案 |
| `localization/` | 机器文件的双语阅读说明和 89 条 CTS 对照，不改变机器数据 |

## 快速开始

建议 Linux/WSL2、rustup stable、C 编译器和链接器（bundled SQLite）、Python 3.11+（需 jsonschema）、Git。仅提供源码；macOS 可尝试本地模拟但尚未验证。不要部署到手机或向其他用户暴露 CLI。

静态校验及独立执行检查（不需要 Rust）：

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r spec/requirements.txt
python spec/validate.py
python tools/verify_pilot.py
python tools/verify_layout.py
python tools/verify_bilingual.py
```

具备 Rust 和依赖访问时：

```sh
cargo generate-lockfile
cargo test --workspace --locked
cargo build --workspace --locked
cargo clippy --workspace --all-targets --locked
```

初始 Cargo.lock 缺失是因为交付环境没有 Cargo。首次解析依赖后审查并提交锁文件；首次合并前运行 `cargo fmt --all`，固定验证过的工具链、依赖。CI 必须实际执行测试，不能自动视为通过。

### 本地模拟生命周期

编译成功后，在私有空目录内执行。每条命令为独立进程，以检验持久化；无需模型或真实传感器。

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

预期（尚未从 Rust 实际观测）：首次返回 `simulated: true`、25.3 度、`replayed: false`；重复返回相同回执且 `replayed: true`，成功调用数仍为 1；撤权后重放和新调用返回 `REVOKED`。每次使用新数据库，ID 和已撤销授权不可复用；不要使用其他应用的数据库。

## 使用 AI 开发

在仓库根目录打开 Codex，阅读 `AGENTS.md` 和 `docs/CODEX-START.md`，从 G0/G1 开始，不要一次生成整个 OS。修改授权或持久化前阅读 `docs/PILOT-001.md` 和 `docs/TRACEABILITY.md`。PR 必须区分实测、部分覆盖及开放风险。

## 状态和许可证

v0.3 是设计草案；134 个语义 API 不等于完整 RPC IDL。89 项完整 CTS 全为 `not_run`。SQL 与 Python oracle 已执行；Rust 编译和 Rust 测试未验证。见 `PROGRESS.md` 和 `VALIDATION.txt`。

建议原创源码及规范采用 Apache-2.0，但需所有者审查权属、专利、依赖后批准。候选全文见 `licenses/Apache-2.0.proposed.txt`；尚未建立公开仓库或确定许可。公开前确认许可，将获批文本放入 `LICENSE`，同步 README/NOTICE，解决 ADR-020 并完成 `docs/GITHUB-PUBLISH.md`。依赖各有许可证；商标、兼容认证独立治理。工程不包含私人 BP、融资、真实凭据或用户数据。

## v0.3 语言战略

Rust/SQL 可信 Core、C Micro、Python 第一 Harness/Skills、TypeScript 第二 Harness/普通 UI；其他语言满足契约即可。见第 31–35 章、ADR-022。Starter Kit v0.2 为文档同步版，Rust workspace 仍为原 v0.1 pilot，未实现新 SDK 或运行时。
