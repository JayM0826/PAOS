# ADR-052 · Full process and guest network boundaries / Full 进程与来宾网络边界

[Previous decision / 前序决策](ADR-051-guest-services.md) · [Statistics / 统计进程](../../distribution/unified/app_process.py) · [Boot selection / 启动选择](../../distribution/unified/init.sh) · [Guest request / 来宾请求](../../distribution/inference/guest_status.py) · [Host launcher / 宿主启动器](../../distribution/standalone/alpha_vm.py)

## Decision / 决策

Keep document processing and network classification in separate Full boot modes. The operator needs a way to recover from a failed statistics worker and a separate way to test a guest-originated request. Running both in the enrolled desktop would put saved documents and the request channel in the same session. The selected design gives the network trial no user volume and keeps the document workflow offline.

文档处理和网络分类使用 Full 的两种独立启动模式。操作者需要在统计进程失败后继续工作，也需要独立验证来宾发起请求的路径。若都放在已登记桌面，用户文档与请求通道会共处一个会话。因此网络实验不接入用户卷，文档操作保持离线。

## Saved text / 已存正文

This supersedes the in-process statistics choice in ADR-051. In the offline local-disk editor, S rechecks the saved selection before launching one fixed Python module. A one-byte length and at most 90 ASCII letters, digits or spaces cross stdin. No filename, path, draft, code or package selector crosses that pipe. The child runs the reviewed embedded definition. The parent accepts a zero exit and exactly seven response bytes, the TS1 tag and four bounded counts. It checks the length and consistency of the counts. These checks cannot prove the computation correct.

本决策替代 ADR-051 中的同进程统计方案。在离线本地盘编辑器中按 S，先复核已保存的选中项，再启动一次固定的 Python 模块。标准输入只传一个长度字节及最多 90 个 ASCII 英文字母、数字或空格，不传文件名、路径、草稿、代码或包选择参数。子进程执行已审查的内嵌定义。父进程要求退出码为零，响应恰为七个字节，包括 TS1 标记和四个有界计数。父进程核对长度与计数一致性，这些检查不能证明计算正确。

The Linux child starts with an empty environment and closed unrelated descriptors. The reply pipe also receives stderr. Extra bytes invalidate the reply and are never displayed. The parent waits up to three seconds for exit, kills and reaps a timed-out worker and shows a service failure without retry or in-process fallback. A failed disk check still blocks storage. The worker shares the guest UID and filesystem privileges. It can reopen resources allowed to that UID. Process separation limits failure propagation but provides no authority to execute untrusted code. A persistent worker or third-party executable would require separate review of identity, privileges and IPC.

Linux 子进程以空环境启动，关闭无关文件描述符，标准错误并入响应管道，多余字节使响应失效且不会显示。父进程最多等待三秒，超时后终止并回收子进程，显示服务失败，不重试、不回退到进程内执行。磁盘复核失败仍会封锁存储。子进程与来宾编辑器共享用户身份和文件系统权限，仍可重新打开该身份有权访问的资源。独立进程可限制故障传播，不授权执行不可信代码。常驻进程或第三方可执行文件需另行审核身份、权限与进程间通信。

## One network trial / 单次网络实验

The trusted host selects a reviewed USB image by digest. The dedicated QEMU path requires Full, no virtio block controller and one virtio NIC with the lab MAC. The guest checks the interface and the directly connected IPv4 route without a default gateway. The launcher uses restricted QEMU user networking with two explicit forwards to separate private Unix sockets. The MAC and QEMU vendor string select a mode and provide no authentication. This depends on the trusted host controlling the image, network and both listeners.

可信宿主按摘要选择已审核的 USB 镜像。专用 QEMU 路径要求 Full、无 virtio 块控制器及一块带实验指定 MAC 的 virtio 网卡。来宾核对接口及 IPv4 直连路由，不配置默认网关。启动器使用受限的 QEMU 用户网络，将两个指定端点分别转发到私有 Unix 套接字。MAC 和 QEMU 厂商字符串用于选择模式，无法鉴权。宿主须可信且独占镜像、网络和两个监听端。

The control channel at 10.0.2.101 port 444 supplies the host, model, CA and leaf digest. This channel carries plaintext within the isolated lab. The guest connects through 10.0.2.100 port 443 and verifies the TLS chain, hostname and leaf digest before requesting a single credential over the control channel. A compromised control peer could substitute the entire trust configuration. Keep the lab isolated and use a disposable fixture credential. A successful handshake cannot authorize a transfer or a charge.

控制通道位于 10.0.2.101 的 444 端口，提供目标主机、模型、CA 和叶证书摘要。该通道在隔离台架内传输明文。来宾经 10.0.2.100 的 443 端口建立 TLS 连接，核验信任链、主机名及叶证书摘要后，才向控制通道请求一次凭据。控制端失陷可导致整套信任配置被替换。台架须隔离并使用一次性替身凭据。握手成功不授予外发或付费权限。

Only a fixed synthetic storage question is sent to the classifier. Only the system label and valid usage fields permit the fixed local capacity check. It measures the guest’s temporary /state filesystem against 8 MiB. The response cannot select a command, file or device. The host checks the bounded serial result, shutdown and USB counters. A fixture receipt establishes neither real inference nor provider settlement.

分类请求只使用固定的合成存储问题。仅在收到 system 标签和有效用量字段后执行固定的本地容量检查，以 8 MiB 为阈值检查来宾 /state 临时文件系统。响应无法选择命令、文件或设备。宿主核对限长串口结果、关机和 USB 计数。替身回执不能证明真实推理或供应商结算。

## Migration and failure / 迁移与故障

Rebuild the Full image with the matching parent, worker and boot scripts. Keep the disk format and earlier recovery rules. No migration of user files, Edge or Micro is required. Keep the offline regression on isolated doubles. Online inference remains the normal product path. Any live trial separately requires verified destination, transfer scope, call count, rates, budget, durable intent and operator approval. Failure after potential dispatch leaves the outcome unknown. Preserve partial evidence and reconcile without automatic retry. Local inference requires suitable hardware and explicit selection.

使用配套的父进程、子进程及启动脚本重建 Full 镜像，沿用磁盘格式和既有恢复规则。用户文件、Edge 和 Micro 无需迁移。离线回归继续使用隔离替身。产品常规推理走线上。真实联验须另行核验目的地、外发范围、次数、费率和预算，持久记录调用意图并取得操作者批准。请求可能已发出后若失败，结果保持未决。保留不完整证据，人工对账，不自动重试。本地推理须硬件达标并显式选择。
