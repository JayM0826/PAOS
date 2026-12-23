# v0.7 Beta · Work folder and guest statistics / 工作目录与系统内统计

[Plan / 计划](../../management/PLAN-151-170.md) · [ADR-051](../../spec/adr/ADR-051-guest-services.md) · [Build / 构建](README.md) · [Prior storage / 旧版存储](INDEPENDENT.md)

## Inside Full / 在 Full 内操作

Boot the unified Full image with the dedicated, premarked offline lab disk. Open F8 and press W in the list to switch between root and work. Press N, type demo and press F6. Enter hello 42, save with F6, then Esc twice and Q. After reboot use F8, W, S. Expect eight characters, two words, one line and two digits. F7 returns to the list. S processes the selected saved text in the guest. It requires no host export, internet or model. Both directories allow eight short plaintext documents each. The fixed work directory does not provide arbitrary nesting.

通过专用预标记离线实验盘启动统一 Full 镜像。按 F8，在列表按 W 切换根目录和 work。按 N，输入 demo，按 F6。输入 hello 42，按 F6 保存，再按两次 Esc 和 Q。重启后按 F8、W、S，应见八个字符、两个词、一行、两个数字。F7 返回列表。统计只处理选中且已保存的文本，系统内完成，无需宿主导出、联网或模型。两个目录各容纳八份短明文，固定工作目录不支持任意嵌套。

F3 shows a boot or Enter sample. Below 20% available memory the display advises review. Standalone networking remains disabled. No local fallback is assumed. USB alone stays volatile. Use only synthetic data. / F3 展示启动或 Enter 采样。可用内存不足 20% 时提示检查。独立模式不联网、不自动回退本地推理。单独 USB 仍使用内存。仅限合成数据。

## Two-boot test / 两次启动验证

Use a private non-root Linux lab as in the build guide. Supply the absolute image path and independently retained SHA-256. Stop on failure and keep the evidence. / 使用构建指南中的非特权私有 Linux 台架，提供镜像绝对路径及独立留存的摘要。失败时停止并保留证据。

~~~bash
set -euo pipefail
umask 077
lab=$(mktemp -d "$HOME/beta170.XXXXXXXX")
python3 -B -m distribution.standalone.beta_probe "$image" "$lab/probe" --sha256 "$image_sha"
~~~

After both poweroffs, compare the disk and report.json digests with independent references. For this exact demo only, authorize a new copy in a private directory. The source must stay stopped. Never point this at physical media. / 两次关机后，将数据盘及 report.json 摘要与独立参照比对。仅针对该合成案例，授权在私有目录生成新副本。保持源盘停机，不得指向实机介质。

~~~bash
python3 -B -m distribution.standalone.beta_recovery "$lab/probe" "$lab/recovered.img" --sha256 "$disk_sha" --report-sha256 "$report_sha" --approve-restore
cmp "$lab/probe/local.img" "$lab/recovered.img"
~~~

## Joint evidence / 联合证据

Use the completed output of restarts.sh, the retained manifest pin and the trusted matching Core reader. Supply a fourth argument on subsequent checks to compare the retained evidence digest. / 使用已完成的重启序列目录、清单摘要及匹配的可信 Core 读取程序。复核时追加第四参数比对已留存的证据摘要。

~~~bash
python3 -B -m distribution.unified.beta_health "$sequence" "$pin" "$cli"
~~~

This checks stopped paired volumes, task records, logs and frame structure. Edge settlement for the indicator is indirect evidence. Raw UART frames were not captured. No device activation, signature or hardware claim. / 核对停机双卷、任务记录、日志及画面结构。Edge 指示动作结算仅为间接证据，未保留原始串口帧。未激活设备、签名或验证实机。
