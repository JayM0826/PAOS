# PAOS · A delegation through a restart / 跨重启委托

[Architecture / 架构](../../spec/adr/ADR-040-autonomy.md) · [Full](full/README.md) · [Edge](edge/README.md) · [Trust / 身份与签名](trust/README.md) · [Storage / 存储](journal/README.md) · [Fault cases / 故障分支](RELAY.md)

When the controller stops, how can a device tell whether to resume, return a result or wait for investigation? This experiment follows one fixed lighting task through two Edge restarts while Full is off. The device persists acceptance before sampling, writes an execution marker before requesting the simulated effect and records completion only after an acknowledgment.

控制器停机后，设备如何决定继续执行、返回结果，还是等待核实？实验中，Full 关机期间 Edge 先后两次重启。它在采样前记录已接受委托，在请求模拟操作前持久化执行标记，收到确认后才记录完成。

| Observation / 观察 | Expected outcome / 期望结果 |
|---|---|
| Edge stops before polling / 采样前停止 | Restart and resume the accepted task / 重启并恢复已接受的任务 |
| Micro replies but the relay withholds the reply / 中继扣留 Micro 确认 | Block the uncertain task on restart / 重启后阻断未决任务 |
| Stored result survives restart / 结果已保存后重启 | Deny repeated delegation and answer a signed query / 拒绝重复委托，响应签名查询 |
| Altered signature, invalid record or expired scope / 签名被改、记录损坏或授权过期 | Deny or block without dispatch / 拒绝或阻断，不派发 |

The normal execution and the lost-acknowledgment experiment use separate copies of a stopped virtual disk and independent simulated lamps. The runner starts 13 guests across the normal and fault cases. It does not run a physical actuator or contact a model provider.

正常执行和丢失确认的故障实验分别使用已停虚拟盘的独立副本和不同的模拟灯。正常与故障分支共启动 13 次来宾，不连接实物执行器或模型服务。

## Reproduce / 复现

Follow the [Triad build](../triad/BUILD.md) through the full base bundle and retain `work`, `pin` and `PAOS_CLI`. Use a trusted non-root Linux account with Python 3.11+, QEMU, OVMF, the native and ARM64 static C toolchains, curl and dpkg-deb. The helper downloads and verifies two fixed Debian libsodium development archives, then extracts them without installation. Supply a trusted equivalent prefix for an offline run.

按[三规格构建手册](../triad/BUILD.md)生成完整基础包，保留 `work`、`pin` 与 `PAOS_CLI`。使用可信 Linux 普通账户、Python 3.11 及以上版本、QEMU、OVMF、本机与 ARM64 静态 C 工具链、curl 与 dpkg-deb。辅助脚本校验两份固定的 Debian libsodium 开发包并解包，无需系统安装。离线环境可直接指定已核验的同等前缀目录。

```sh
set -eu
bash distribution/autonomy/sodium.sh "$work/sodium"
export PAOS_SODIUM="$work/sodium/usr"
python3 -B -m distribution.autonomy "$work/system" --sha256 "$pin" > "$work/report.json"
python3 -B -m distribution.autonomy.view "$work/report.json" --sha256 "$pin" > "$work/report.html"
```

Open the local HTML. It checks the expected transcript and base digest. For audit, preserve the original evidence separately. The base digest identifies the input bundle only. Each run creates new temporary guest images with fresh private keys. Keep the build host, environment and scratch storage trusted. Never publish those temporary images. A host crash may leave private files behind.

本地打开 HTML 可核对预期事件序列和基础包摘要，审计时须另存原始证据。基础包摘要只标识输入。每轮会重新生成含短期私钥的临时来宾镜像，构建主机、环境与临时存储都须可信。严禁发布临时镜像。宿主异常停机可能留下私有文件。

## Board evidence / 板级证据

[UEFI PC](../../hardware/probe/README.md) · [Pi 3B](../../hardware/armboard/README.md) · [ESP32-S3](../triad/rtos/README.md)

These separate board experiments test observation and boot. The signed path uses QEMU q35, ARM virt and a Cortex-M3 simulator. The lab trusts the launcher clock and the private Micro UART. It has no authenticated remote network, physical qualification, online revocation or independent protection against rollback of the entire matching disk and credentials.

板级实验单独验证硬件观察和启动。签名路径运行在 QEMU q35、ARM virt 和 Cortex-M3 模拟器上，信任启动器时钟与私有 Micro 串口。远程认证网络、实机认证、在线撤权及整盘连同凭证回退的独立防护仍未完成。
