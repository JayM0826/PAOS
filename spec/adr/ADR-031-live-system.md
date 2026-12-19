# ADR-031 · One PC Live image / 统一 PC Live 镜像

Accepted for the isolated laboratory · 2026-12-19 · 仅在隔离实验内采用

## Context / 背景

The PC session relied on a diagnostic port. Device status and Rust routing ran along different paths. Shipping a new daemon or mounting a disk just to read status would expand the trust boundary. / PC 会话依赖诊断串口，设备状态与 Rust 路由分属不同路径。仅为查看状态而引入守护进程或挂载磁盘会扩大信任边界。

## Decision / 决策

Keep the same GPT image, UEFI path, Linux kernel, PID 1 and unprivileged local console. Diagnostics are optional at open time. Prove the local display and key path on a separate boot without a UART. Keep serial evidence from the original run. A machine without a working local console must still fail closed. / 保留 GPT 镜像、UEFI 路径、Linux 内核、初始进程与降权后的本地控制台。诊断口在打开阶段可缺省。独立验证无串口时的本地界面及键盘，保留常规串口证据。缺少可用本地控制台仍须拒绝进入会话。

Use one fixed, short-lived Rust command for an explicit status request. Return aggregate counts and configured RAM volume size only. No shell, network connection, database initialization or privilege elevation. Reject malformed or partial results. A failed status command leaves manual navigation available. No model can authorize a read. Separate a displayed suggestion from freshly entered consent. / 操作者明确查询状态时，执行一个固定、短时的 Rust 命令。只返回汇总计数与内存卷配置容量。不开放命令行、不联网、不初始化数据库、不提权。拒绝不完整或畸形结果，状态查询失败仍可手动导航。模型无权授权读取。建议展示与操作者重新确认分离。

## Consequences / 影响

Internal interface only. No change to wire contracts, storage schema or installed user data. An older guest may lack the new command and must show unavailable. Keep each archive with its matching verifier. Rebuild the preceding revision for rollback in the lab. No physical activation, hot-removal guarantee, peer identity, external service, system CTS or deployment approval follows from these tests. / 仅内部接口，线上契约、存储结构和用户数据不变。旧版缺少命令时显示不可用。归档配套使用对应版本验证器。实验内可复建上一版本回退。实验不授予实机启用、对端身份、外部服务、系统 CTS 或部署资格，不保证运行中移除串口仍可用。

[Plan / 计划](../../management/PC-26-30.md) · [Local pilot / 本地原型](ADR-021-local-pilot.md) · [Hardware / 硬件](ADR-028-open-hardware.md) · [Intelligence / 智能](ADR-029-intelligence.md)
