# PAOS ONE · Desktop reference concept / 桌面参考设计

[中文](#zh) · [Hardware overview](../README.md) · [v0.4 §§36–39](../../spec/en/PAOS-Architecture-v0.4-en.md#s36) · [ADR-028](../../spec/adr/ADR-028-open-hardware.md)

[design.json](design.json) is a proposed assembly for a desk assistant. The ARM64 module, 8 GB RAM and 256 GB storage are design targets. GB means 1,000,000,000 bytes. Usable space, exact module and carrier revisions, board support package (BSP), boot path and storage layout all need evidence. No vendor has been selected.

Run from the repository root with Python 3.11+ and its standard library.

```sh
python hardware/paos-one/check_design.py
python hardware/paos-one/check_design.py --replace display --json
python -m unittest discover -s hardware/paos-one -p "test_*.py"
```

An exit code of zero means the concept is internally consistent. Every report keeps `activation_allowed=false` and `physical_evidence=not_run`. No command inspects a device, builds an image or grants permission. The five `null` selection fields intentionally block identifying this concept as a deployment target. Record an actual board under a separate revision after review.

### What changes when a part changes?

`requires` describes proposed constraints. `depends_on` models retesting after a change, not wiring or operating dependencies. Changing the display requires retesting its own output, the control path that presents and confirms an action, and the independent indication of microphone state. Stop and capture cutoff must still work if the display fails. Changing the carrier reopens all seven reviews. Review any new dependency that changes the design boundary under a new revision.

### Board evidence plan

| Stage | Record for each exact assembly | Do not advance when |
| --- | --- | --- |
| WP-062 · selection · REQ-079–084 | Module and carrier drawings, BOM, fit and thermal review, driver maintenance, available firmware sources, redistribution rights and revision identifiers | Fit or limits are unknown, or a required part lacks a documented support path |
| WP-062 · boot · REQ-085–088 | Board identity and image digest, storage map, recovery route, first boot, reboot, reject a mismatched target, one simulated receipt and denial after revocation | Target identity cannot be verified, recovery depends on the candidate image, or a receipt is lost |
| WP-070 · controls and power · REQ-085–087 | Trusted controls, capture cutoff, standby power in mW, wake latency in ms, missed events offline and interrupted update recovery | The screen can be spoofed, an old action is approved, capture continues after cutoff or recovery restores a revoked right |
| Replication · REQ-088–090 | Independent build logs, controlled substitutions, affected retests and both positive and negative results for declared features | The only available evidence is a virtual machine or another board revision |

Retain test inputs, environment, operator procedure, measured result and limitations with each report. Omit private keys, user records and device secrets. CTS-090–101 remain planned.

<a id="zh"></a>
## 中文 · 桌面参考设计

[设计清单](design.json)描述拟议的桌面助理机。ARM64 模组、8 GB 内存和 256 GB 存储都是验证目标，1 GB 按十亿字节计算。实际可用容量、模组与底板修订版、板级支持包（BSP）、启动路径和存储布局均待核实，尚未选定供应商。

用 Python 3.11 及以上版本的标准库，在仓库根目录执行上方命令。返回码为零仅表示概念设计内部一致。报告始终保留 `activation_allowed=false` 和 `physical_evidence=not_run`。命令不会探测设备、构建镜像或授权操作。五项选型字段保留为 `null`，概念设计不能直接用于部署。实物板卡评审后另建修订版。

### 替换部件要复测什么？

`requires` 列出拟议要求，`depends_on` 仅表示改动后的复测关系，不代表电气连线或工作依赖。更换显示屏后，须依次复核显示、操作确认链路和麦克风独立状态指示。屏幕失效时，停止和物理切断采集仍须有效。更换底板须重新检查全部七项。改变设计边界的新增依赖，应另建修订版评审。

### 板卡验证计划

| 阶段 | 每套具体硬件须记录 | 暂停推进的条件 |
| --- | --- | --- |
| WP-062 选型 · REQ-079–084 | 模组与底板图纸、物料清单、装配与散热评估、驱动维护、可获得的固件源码、再分发权及修订版 | 装配或限值未知，或必需部件没有可追溯的支持方案 |
| WP-062 启动 · REQ-085–088 | 板卡标识、镜像摘要、存储布局、恢复入口、首次启动、重启、错配拒绝、模拟回执及撤权后的拒绝结果 | 无法核验目标、恢复依赖待测镜像或回执丢失 |
| WP-070 控制与功耗 · REQ-085–087 | 可信控制、物理切断、待机功耗（mW）、唤醒时延（ms）、离线遗漏事件与更新中断恢复 | 可信显示可被仿冒、旧操作获批、切断后仍采集或恢复后已撤销权限重新生效 |
| 独立复现 · REQ-088–090 | 独立构建记录、受控替换、受影响的复测，以及所声明特性的正反结果 | 证据仅来自虚拟机或其他板卡修订版 |

报告须保留输入、环境、操作步骤、实测结果和适用限制，不得包含私钥、用户记录或设备秘密。CTS-090–101 仍为计划用例。
