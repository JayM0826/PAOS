# PAOS v0.5 — 中文独立研发规范包

> 本目录是统一工程仓库中的中文规范。共享文件位于 `spec/`，请在仓库根目录运行 `python spec/validate.py`；下方独立规范包的命令和相对路径需按此调整。

**状态：架构草案 · 2026-12-17 · 非生产软件。**

## 关键战略

- 优先适配现有 x86_64 电脑和 ARM64 板卡，长期目标是自主设计开放整机 PAOS ONE。宿主运行、实机启动和整机验收分开记录。
- 面向多种硬件构建用户自主掌控的开放操作系统。首款产品为高性价比个人助理机。替代 Android/iOS 是移动产品线的长期目标。
- 最小核心与可选组件，完整安装/停用/卸载/替换，个人资产不绑定任何组件或设备。
- 开放规范、参考实现、SDK、CTS、社区与多商店；本机、个人域内其他设备和云端模型适用统一的调度策略。

## 阅读顺序

1. `PAOS-Architecture-v0.5-zh.md`：完整44章架构、105项需求，§01–30 保留 v0.2 基线；第 31–35 章为语言战略，第 36–39 章为软硬件协同设计，第 40–44 章为目标构建、原生智能和决策证据。
2. `contract.json`：134个语义 API、5协议族、三规格、要求级别、生命周期、产品档位、状态机和双语需求。
3. `schemas/paos-core.schema.json`：16类既有 core DTO（schema 0.1）；`schemas/paos-components.schema.json`：5类新增 DTO（schema 0.2）。
4. `examples/domain-fixture.json`、`examples/component-fixture.json`：60+5条虚构记录，包含未授权、等待审批的计算与卸载计划。
5. `tests/acceptance.json`：118项计划验收测试，全部 not_run。
6. `AGENTS.md`、`validate.py`、`requirements.txt`、`VALIDATION.txt`：AI 开发规范、静态校验与结果。
7. `CHANGELOG.md`：v0.3→v0.5 变更、迁移与待决项。

两种语言独立打包；机器文件共享字节，不依赖另一个压缩包。若冲突，提交 ADR 同步修订。

## 校验

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python validate.py
```

校验结构、引用、需求覆盖、状态机及负向结构示例，不代表实际运行、加密、安全隔离、组件卸载、硬件、通信或商业测试通过。先实现 §22 G0/G1 和 §30 V0，再验证独立镜像、双内核、脚本、安装卸载和通信。

## v0.4 软硬件协同设计

[ADR-028](../adr/ADR-028-open-hardware.md#zh) 将第 36–39 章与[参考终端](../../hardware/README.md#zh)关联。新增 12 项测试计划。保留 [v0.3 原文](PAOS-Architecture-v0.3-zh.md)供对照。

## 沿用 v0.3 语言战略

- `language-matrix.json`：48 个模块的首选、备选、信任标签和 Gate。
- `language-evaluation.json`：10 项项目级对照任务，均未执行，结果为空。
- `adr/ADR-022-language-strategy.md`：语言基线待审提案（ADR-021 已由原型占用）。

## v0.5 · 原生智能 · 2026-12-17

[ADR-029](../adr/ADR-029-intelligence.md#zh) 串联配置评级、预算内自动调度和服务发布时的逐操作声明。第 40–44 章新增 REQ-091–105、CTS-102–118，覆盖目标构建和决策隐私。118 项系统验收均为 `not_run`。运行时 API 和授权保持不变。旧条目须经审核补充声明后方可参与自动调度。
