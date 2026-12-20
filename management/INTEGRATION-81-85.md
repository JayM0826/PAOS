# Hardware candidates and authenticated reads / 硬件候选与认证读取

[Baseline / 基线](https://github.com/JayM0826/PAOS/commit/577b08276516a64d25380f0ba1a9b6095bdccc55) · [Previous / 上轮](INTEGRATION-76-80.md) · [Decision / 架构决策](../spec/adr/ADR-041-link.md) · [Evidence / 实测](../PROGRESS.md)

| Batch / 批次 | Demonstration and acceptance | 演示与验收条件 |
|---|---|---|
| [81 · Full UEFI bench candidate / PC 台架启动候选](https://github.com/JayM0826/PAOS/issues/276) | Exercise the removable boot path and local controls in a dedicated diagnostic image. Independently qualify physical media, machine and recovery before any hardware claim. | 用专用诊断镜像验证可移动介质启动路径与本地交互。实机、介质和独立恢复另行核验。 |
| [82 · Edge and Micro bench paths / 树莓派与微控制器台架](https://github.com/JayM0826/PAOS/issues/277) | Assemble a Pi 3B boot volume with independently verified vendor input and test extraction. Exercise ESP32-S3 identity continuity after emulator restart. | 树莓派 3B 启动卷需独立校验的厂商输入，验证组装与回读。ESP32-S3 仿真重启后核对设备标识延续。 |
| [83 · Persistent device identities / 持久设备身份](https://github.com/JayM0826/PAOS/issues/278) | Reopen an offline lab domain. Issue separate Full and Edge credentials, rotate a leaf and deny revoked provisioning. No private images for distribution. | 重开离线实验域，分别签发 Full 和 Edge 凭证，轮换证书并拒绝已撤销配置。禁止分发私有镜像。 |
| [84 · Native authenticated link / 原生可信网络](https://github.com/JayM0826/PAOS/issues/279) | Boot x86-64 and ARM64 Linux with their own TCP/IP stacks. Authenticate both TLS peers and reject stale credentials and a forbidden action. | 启动 x86-64 与 ARM64 Linux，使用各自 TCP/IP 栈。双向 TLS 验证，拒绝旧凭证和越权动作。 |
| [85 · Three-profile acceptance / 三规格联合验收](https://github.com/JayM0826/PAOS/issues/280) | Read simulated light from Micro over a private Edge UART through an authenticated Full request. Repeat after fresh boots and rotation. Review and record limitations. | Full 经认证请求 Edge 通过私有串口向 Micro 读取模拟光照。重启和轮换后复验，独立审核并记录边界。 |

## Integration order / 集成顺序

The owner chose reproducible candidates and a bench procedure. Physical activation is deferred. Observe a dedicated diagnostic boot independently of the private network. The Pi acceptance fixture exercises volume layout using synthetic vendor bytes, then runs the real extracted kernel directly. No fixture qualifies a physical device.

按本轮委托交付可复验的候选镜像和台架流程，实机另验。专用诊断启动与私有网络分别验收。树莓派使用合成厂商文件验证卷布局，回读实际内核并直启。测试替身不计为实机通过。

1. Prepare [PC, Pi and ESP](../hardware/bench/README.md) independently. Require a separate board, media and recovery review before touching hardware. / 并行准备三个目标，操作设备前须另行核对板型、介质与救援路径。
2. Build [keyless inputs](../distribution/link/README.md) and test [identity lifecycle](../distribution/link/identity/README.md) before exchanging traffic. / 先构建不含凭据的输入并校验身份生命周期。
3. Reboot both guests with the same domain. Prove a forbidden write never boots Micro. Rotate Full, pair its old image with a newly provisioned Edge and require explicit peer rejection. Verify the new pair reads successfully. / 两端重启后复用同一域。越权写入不得启动 Micro。轮换 Full 后，重新配置的 Edge 须明确拒绝旧 Full，随后验证新组合能读取。
4. Preserve the [interrupted task experiment](../distribution/autonomy/README.md) separately. No automatic migration of stores, permissions or in-flight work. / 保留原中断恢复实验，身份库、权限及在途任务不自动迁移。

## Review and budget / 复核与预算

One coordinator on `native/paos-81-85` owns five issues, one merge and the main recheck. Eight specialist slots cover PC, Pi, Micro, kernel, enrollment, TLS, guest service and emulator orchestration. Peer review pairs cover PC and identity, Pi and Micro, transport and service, kernel and boot orchestration. Review is an agent review. The Linux lab has eight logical CPUs and 12 GiB. Use an isolated five-job kernel cache, up to three Rust jobs during compilation, bounded virtual machines and disposable credentials. Continuous mode off. Stop at batch 85.

由一个主进程统筹五项任务、一次合并和主线复验。八个专项分别负责 PC、树莓派、Micro、内核、身份、TLS、来宾服务和仿真编排。安排 Agent 交叉审核身份与启动、固件与卷回读、传输与服务、内核与编排。Linux 实验室 8 逻辑处理器、12 GiB，内核独立缓存五路编译，Rust 最多三路，限制仿真资源并使用实验凭据。持续模式关闭，止于第 85 批。

G1 and partial G3/G4/G6 evidence. All formal CTS and language trials remain not_run. No physical action, model call or public release. / 仅 G1 和部分 G3/G4/G6 证据。正式 CTS 和语言评估未运行。无实物操作、模型调用或公开发版。
