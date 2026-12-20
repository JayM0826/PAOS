# Verify guest logs offline / 离线核对来宾日志

[Batch 50 / 第 50 批](https://github.com/JayM0826/PAOS/issues/236) · [Checker / 核查程序](evidence.py) · [Fixtures / 测试样本](test_evidence.py)

Use the trusted checkout that produced the run and a local, read-only copy of the completed logs. Set `NORMAL` and `DISRUPTED` to separate directories from the ordinary and interrupted runs. Each must contain three regular files named `desktop.log`, `edge.log` and `server.log`, each at most 1 MiB. Keep the paths free of links. The checker reads only those logs and runs no guests or network operations. Other files, including screenshots, are outside its scope.

使用生成记录时的可信源码和已结束运行的本地只读日志。将 `NORMAL` 和 `DISRUPTED` 分别指向普通与断网实验的目录。每个目录必须含有 `desktop.log`、`edge.log`、`server.log` 三个普通文件，各不超过 1 MiB，路径中不得含链接。核查程序仅读取上述日志，不启动来宾或联网。截图等其他文件须另行复核。

```sh
python3 -B distribution/fabric/evidence.py "${NORMAL:?}"
python3 -B distribution/fabric/evidence.py "${DISRUPTED:?}" --disrupt
python3 -B -m unittest -v distribution.fabric.test_evidence
```

Each log must show the lab OVMF starting a USB boot path, `PAOS INIT` with the role's assigned address, then the application events followed by `PAOS EXIT` with status zero. The checker allows different boot numbers, device labels and PCI addresses. It rejects a load message without a start, a non-USB path and application markers alone. Other firmware builds with different diagnostics require separate verification.

每份日志须依次包含实验用 OVMF 的 USB 路径启动消息、带有角色对应地址的 `PAOS INIT`、应用事件以及退出状态为零的 `PAOS EXIT`。启动编号、设备名称和 PCI 地址可变。仅加载而未启动、非 USB 路径或仅有应用输出均不能通过。采用其他诊断格式的固件需另行核验。

The checker compares every `FABRIC` and `PANEL` line in role order, with LF or CRLF. It ignores unrelated firmware output. All three application boot markers must carry the same 16 lowercase hex digits derived from the ephemeral lab CA certificate. This helps detect mixed recordings. The ordinary run has 23 application markers. The interrupted run adds server loss and rejoin, in that order, before task dispatch.

核查程序按角色逐行比对所有 `FABRIC` 和 `PANEL` 事件，以 LF 或 CRLF 结尾，忽略无关固件输出。三条应用启动记录须包含本轮临时 CA 证书摘要的同一组 16 位小写十六进制字符，便于识别混用不同实验的日志。普通场景有 23 条应用标记，断网场景在任务派发前额外要求服务器先离线、再加入。

| Guest / 来宾 | Required observations between boot and completion / 启动后至完成前的必需记录 |
| --- | --- |
| Desktop | Service and panel ready, optional interruption, Edge check, sample, Server check, classification, Micro receipt, local denial for Server, second panel result. / 服务和面板就绪、可选中断、核验 Edge、样本、核验 Server、分级、Micro 回执、本地拒绝访问 Server、再次打开面板显示结果。 |
| Edge | Desktop check, one memory sample, UART ready, matching Micro receipt. / 核验 Desktop、一次内存采样、串口就绪、匹配的 Micro 回执。 |
| Server | Desktop check, the same memory sample, classification, denied Desktop access. / 核验 Desktop、同一内存样本、分级、拒绝 Desktop 访问。 |

For task 1 the checker independently recomputes the classification from total and available KiB. Available memory below 20% means `LOW`, exactly 20% or more means `NORMAL`. All three guests must report identical counts and all results, receipts and final display must agree. A missing, unexpected or repeated marker fails the check.

核查程序根据任务 1 的总内存和可用内存（KiB）独立复算分级。可用比例低于 20% 为 `LOW`，达到或超过 20% 为 `NORMAL`。三台来宾的内存读数必须相同，分级、回执和最终面板状态必须一致。缺失、多余或重复的标记都会导致核查失败。

A successful JSON result establishes internal consistency only. A recording can be rewritten. Verify the boot media, QEMU launch and link controls, live peer authentication, permissions and framebuffer output separately. This check cannot certify physical hardware, general recovery or any system CTS case.

成功时输出的 JSON 只说明记录内部一致。记录可被改写，仍须另验启动介质、QEMU 启动与网络控制、现场身份认证、权限和帧缓冲画面。该核查不能证明实机支持、通用故障恢复或任何系统 CTS 用例通过。
