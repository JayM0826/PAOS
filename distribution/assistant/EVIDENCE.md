# Check the comparison and its receipt / 核对设备比较与恢复回执

[Recorder / 录制](run.py) · [Offline checker / 离线核查](evidence.py) · [Tests / 测试](test_evidence.py)

Use the trusted Linux checkout, Pillow and fonts from the image build. Set `NORMAL` and `CUT` to separate, completed recording directories. Keep them unchanged during verification. The checker needs no VM, network, enrollment material or state volume.

在构建镜像时使用的可信 Linux 源码、Pillow 和字体环境中，将 `NORMAL` 和 `CUT` 分别指向已结束的正常与断电实验目录。核查期间保持目录只读。核查无需虚拟机、联网、配对材料或状态卷。

```sh
python3 -B -m distribution.assistant.evidence "$NORMAL"
python3 -B -m distribution.assistant.evidence "$CUT" --cut
python3 -B -m unittest -v distribution.assistant.test_evidence
```

Each directory must contain exactly the four serial logs `desktop.log`, `edge.log`, `server.log`, `resume.log` and the frames below. Supply local regular files with no links. Each log is limited to 1 MiB, each P6 frame to 1920 × 1080 pixels plus its header. Reject extra entries, missing files and wrong run modes.

每个目录仅含 `desktop.log`、`edge.log`、`server.log`、`resume.log` 四份串口日志和下表中的画面。均须是本地普通文件，路径中不得含链接。单份日志最大 1 MiB，单张 P6 图像最多 1920 × 1080 像素，另计文件头。多余条目、缺失文件或实验模式不符均拒绝。

| Mode / 模式 | Application events / 应用事件数 | Frames / 画面 | End of Desktop log / 桌面端日志结尾 |
| --- | ---: | --- | --- |
| Normal / 正常 | 34 | `query.ppm`, `confirm.ppm`, `result.ppm`, `resume.ppm` | Result, completion, exit 0 / 展示结果、完成、正常退出 |
| `--cut` / 断电 | 32 | `query.ppm`, `confirm.ppm`, `resume.ppm` | Complete `ASSIST COMMIT` line, no further bytes / 完整提交行，之后无其他字节 |

Each log must show OVMF starting a USB path, the correct role and address at `PAOS INIT`, and exit 0 except for the interrupted desktop. Recovery uses `resume offline`. Check each role's application events once, in order, with LF or CRLF. Ignore unrelated firmware noise. All four boot markers must carry the same 16 lowercase hexadecimal digits from the ephemeral CA digest. The [runner](run.py) also compares these digits and the question with the actual run.

每份日志须包含 OVMF 从 USB 路径启动的消息、`PAOS INIT` 的正确角色与地址，除断电的桌面端外均须正常退出。恢复角色须为 `resume offline`。各角色的应用事件须按序各出现一次，以 LF 或 CRLF 结尾，忽略无关固件输出。四次启动须使用同一组 16 位小写十六进制临时 CA 摘要前缀。[录制程序](run.py)还会与本轮实际 CA 及指定问题核对。

The confirmed question must match `compare device memory` or `show memory usage`. Approval precedes the system classification and memory exchange. Compare the Server and Edge samples across logs. Recompute Edge status from integer KiB, with `LOW` below 20% available and `NORMAL` otherwise. Check the Micro acknowledgment and peer denials. Choose the most available KiB, breaking ties in Desktop, Edge, Server order. Require simulated cost 350 and balance 650. Recovery must reproduce the same question code, three readings, status, recommendation and budget, then deny replay. Compare the pixels for each phase against the expected question or device.

确认页仅允许 `compare device memory` 或 `show memory usage`。确认后才能出现系统分类与内存交换。跨日志比对 Server 和 Edge 的采样，按整数 KiB 复算 Edge 状态，可用内存低于 20% 为 `LOW`，其余为 `NORMAL`。核对 Micro 回执和对端拒绝记录。推荐可用内存最多的设备，相同时按 Desktop、Edge、Server 顺序优先。模拟开销须为 350，余额为 650。恢复时须重现相同的问题代码、三端读数、分级、推荐和预算，随后拒绝重放。每个阶段的画面按预期问题或设备逐像素核对。

Success prints JSON with scope `offline-consistency-only`. The three device values are available KiB. Recordings can be rewritten together. Verify VM isolation, live authentication, actual cut timing, storage behavior and inference separately. This check establishes no physical hardware support or formal CTS result.

成功时输出 JSON，范围为 `offline-consistency-only`，三个设备字段均表示可用内存，单位 KiB。记录可能被整体改写。虚拟机隔离、现场认证、实际断电时点、存储行为和推理执行须另验。该核查不能证明实机支持或正式 CTS 通过。

## Core coverage / Core 验证范围

The event and frame formats are unchanged from batch 60. The recordings alone cannot distinguish the former store from [Rust Core](CORE.md). Use the matching image manifest and source, then run the [private pipe tests](test_core.py) against the reviewed CLI to check receipts, authorization and uncertain reservations. The [profile comparison](../corelab/PROFILES.md) creates separate temporary tasks from verified observations. It never opens the original guest store.

事件和画面沿用第 60 批格式。仅凭录制文件无法区分旧存储与 [Rust Core](CORE.md)。请核对配套的镜像清单和源码，再用已审核的 CLI 运行[私有管道测试](test_core.py)，复核回执、权限和结果未决的预留。[运行规格比对](../corelab/PROFILES.md)用已核验的观测值新建临时任务，不访问原来宾状态库。

Batch 70 keeps the same recording format. The boot marker carries only a CA digest prefix. Device fingerprints stay off the serial console. The [Core integration test](test_core.py) uses temporary Fabric credentials and four real TLS handshakes over socket pairs, compares both stored leaf bindings with the enrollment pins and checks read-only recovery. Application replies in that test are fixtures. Separate negative cases cover a changed observation, stale peer identity, incorrect CA and an archived store. Use the boot experiment for actual guest traffic.

第 70 批沿用原有录制格式。启动标记只含 CA 摘要前缀，设备指纹不写入串口。[Core 集成测试](test_core.py)使用一次性 Fabric 凭据，通过套接字对进行四次真实 TLS 握手，将两条已存叶证书绑定与登记指纹比对，并验证只读恢复。该测试的业务应答来自固定样例。其他反例覆盖观测值变化、设备身份过期、CA 不符和误用归档库。来宾实际通信需另跑启动实验。
