# Boot twice, open a document and run an app / 重启后打开文档并运行应用

[Plan / 计划](../../management/PLAN-141-150.md) · [Decision / 架构决策](../../spec/adr/ADR-050-independent-storage.md) · [Build / 构建](README.md)

## Full on a virtual PC / 虚拟电脑上的 Full

The Full image runs under x86-64 UEFI with a USB keyboard. The probe supplies an empty, premarked QEMU data disk. It creates demo, saves q, powers off and opens the same document after a second boot. Check four frames, unchanged disk digest on reopen and zero USB writes. No paired guest, network, physical disks or host workspace service participate in editing.

Full 通过 x86-64 UEFI 启动，使用 USB 键盘。工具提供预置标记的空白 QEMU 数据盘，新建 demo，保存 q，关机再启动后打开同一文档。验证四帧画面、重开时数据盘摘要不变、USB 零写入。编辑时无需配对来宾、网络、实机磁盘或宿主工作区服务。

Run from the lab checkout on Linux as a normal user with a verified unified bundle and its independently retained Full image digest. Use absolute paths. Stop on failure, preserve the directory and never reuse incomplete output. / 在 Linux 仿真环境使用普通用户，从源码根目录执行。使用已核验的统一构建目录、独立留存的 Full 摘要和绝对路径。失败即停并保留现场，不复用未完成的输出。

~~~bash
set -euo pipefail
umask 077
lab=$(mktemp -d "$HOME/pc150.XXXXXXXX")
image="$bundle/full/paos-live-x86_64.img"
python3 -B -m distribution.standalone.persistent "$image" "$lab/probe" --sha256 "$image_sha"
python3 -B -m distribution.standalone.import_document "$lab/probe" "$lab/files" --sha256 "$image_sha" --approve-demo
pkg=distribution/unified/text_stats.json
python3 -B -m distribution.unified.package_app preview "$pkg"
~~~

After reviewing the sample, use its pinned digest. The statistics refer to the saved single character. / 复核示例后使用其固定摘要。统计对象是已保存的单个字符。

~~~bash
python3 -B -m distribution.unified.package_app run "$pkg" --root "$lab/files" --path demo.txt --approve 8b6eb1d35e05e70605711d924a25c17242d0c69cb06459bbe484e153009d46d4
~~~

## What is independent / 独立运行范围

F8 retains eight short plaintext documents only on the marked disk or enrolled volumes. Other apps on the offline PC remain volatile. The [hierarchical file service](USERFS.md) and [external package runner](PACKAGE_APP.md) run on Linux after shutdown. The sample runs bounded text metrics. It cannot start arbitrary executables. See [PC checks](PC_READINESS.md) before considering a separate physical trial.

仅标记盘或已登记卷支持 F8 跨启动保存八份短明文。离线电脑的其他应用仍使用内存。关机后由 Linux 运行[分层文件服务](USERFS.md)和[外部应用执行器](PACKAGE_APP.md)。示例仅运行受限的文本统计，禁止启动任意可执行文件。实机另验前先核对[电脑条件](PC_READINESS.md)。

[Reviewed tasks](../inference/TASK_ACTION.md) and [durable receipts](ACTION_RECEIPT.md) are independent host exercises. Never send document contents for inference. Local inference requires suitable hardware and explicit selection. / [待办复核](../inference/TASK_ACTION.md)与[持久回执](ACTION_RECEIPT.md)分别在宿主验证。禁止将文档内容发送给模型。本地推理需硬件达标并显式选择。
