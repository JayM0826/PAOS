# ADR-039 · One build, three boot boundaries / 统一构建，三条启动边界

Accepted for the [71–75 prototype](../../management/INTEGRATION-71-75.md) · 适用于第 71–75 批原型。

## Decision / 决策

Apply [REQ-005](../en/PAOS-Architecture-v0.5-en.md#s04) at build time. A profile names required behavior. The recipe selects a role, a board and a kernel independently. This first catalog permits only three explicit combinations. Keep interfaces narrow. Full uses the existing Rust Core locally. Edge evaluates one fixed delegation in an independent ARM64 userspace. Micro shares a C state machine between the Cortex-M3 firmware and two ESP32-S3 RTOS builds. These are board adapters. A general KAL/HAL remains open.

在构建时落实 [REQ-005](../zh/PAOS-Architecture-v0.5-zh.md#s04)。规格定义行为要求，配方另选角色、板型和内核。首版仅开放三种明确组合。Full 复用本机 Rust Core，Edge 在独立 ARM64 用户空间执行一条固定委托，Micro 在 Cortex-M3 固件与两套 ESP32-S3 RTOS 构建之间共享 C 状态机。已实现特定板级适配，通用 KAL/HAL 仍需建设。

## Consequences / 影响

[UART v1](../../distribution/triad/WIRE.md) connects only isolated emulators. The trusted harness relays exact frames in order and holds the poll until Full exits. It supplies neither a lux value nor a lamp decision. Local grants expire with Full's RAM. Edge retains one result until its own exit or timeout. A retry at Micro can repeat an acknowledgment within one boot. Never connect this fixture to a real actuator or use its serial messages as authenticated grants. Preserve the existing network and recovery tests separately. A deployable version needs authenticated delegation, expiry, durable reconciliation and real board tests.

[串口 v1](../../distribution/triad/WIRE.md) 仅连接隔离仿真器。受信测试器按序原样中继，等 Full 退出才放行采样请求。光照值来自 Micro，开灯决定来自 Edge。Full 本地授权随本机内存清空，Edge 只在自身运行且未超时时保留一条结果。Micro 在同一次启动中可重复回执。禁止连接真实执行器或把串口消息视为认证授权。网络与持久恢复仍由原实验分别验证。部署前须补齐带认证和有效期的委托、持久对账与实机测试。
