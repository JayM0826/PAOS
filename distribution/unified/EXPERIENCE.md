# 131–140 · Full workspace and online advice / Full 工作区与线上建议

[Build / 构建](README.md) · [Keyboard / 键盘](INTERACTIVE.md) · [Catalog / 应用目录](APP_CATALOG.md) · [Design / 决策](../../spec/adr/ADR-049-workspace-services.md)

[New local disk mode / 新增本地盘模式](INDEPENDENT.md) · The table below describes 131–140 only. / 下表仅描述第 131–140 批。

## Choose a session / 选择会话

| Path / 路径 | What survives shutdown / 关机后保留内容 |
|---|---|
| Host preview / 宿主预览 | Nothing. Synthetic reports and local keyboard only. / 无。仅模拟报告与本机键盘。 |
| Full USB without state controller / 无状态控制器的 Full USB | Nothing. Press F1 for Home, F8 for Documents or F9 for Apps. No network. / 无。F1 主页、F8 文档、F9 应用，无网络。 |
| Enrolled Full + Edge / 已登记双端 | Explicitly saved documents, notes and audited reports on the same private pair. / 同一私有卷对上的已保存文档、便签和已核验报告。 |

Use synthetic text. The private volume stores plaintext. App registration, enablement and uninstall state last one session. Removal hides the bundled app without deleting user data. No package downloads or arbitrary executables. The local Apps screen cannot grant network or device authority.

仅输入测试文字，私有卷明文存储。应用登记、启用和卸载状态仅本次会话有效。会话内移除内置应用会隐藏入口，保留用户数据。不下载包或执行任意程序。应用页不能授予网络或设备权限。

## Verify the USB candidate / 验证 USB 候选镜像

Use the same Linux checkout, private directory D, pin and base array as the build guide. Start every example with fresh output directories. Run only in an authorized virtual lab. [Export limitations](USB_CANDIDATE.md) apply.

沿用构建指南的 Linux 源码、私有目录 D、摘要和 base 数组。每项使用新目录，仅在获准的仿真台架执行，遵守[导出限制](USB_CANDIDATE.md)。

```bash
set -euo pipefail
umask 077
usb=(python3 -B -m distribution.unified.usb_candidate)
"${usb[@]}" export "$D/images" "$pin" "$D/usb" > "$D/export.json"
"${usb[@]}" verify "$D/images" "$pin" "$D/usb"
image="$D/usb/paos-live-x86_64.img"
sha=$(python3 -c 'import json,sys;print(json.load(sys.stdin)["image"]["sha256"])' < "$D/export.json")
mkdir "$D/usbcheck"
python3 -B -m distribution.standalone.run "$image" "$D/usbcheck" --sha256 "$sha" --unified --workspace
```

The keyboard probe types Q as document text, visits Apps and returns to the local dashboard for Core tasks. A separate boot without a keyboard checks read-only behavior. The guest receives only a read-only USB image. No physical writes, installation or Secure Boot qualification.

键盘探测在文档中输入字母 Q，进入应用页，再返回本机仪表盘执行 Core 任务。另一次无键盘启动检查只读行为。来宾仅接入只读 USB 镜像。无实机写入、安装或安全启动认证。

## Save, restart and select a report / 保存、重启与选择报告

```bash
"${base[@]}" "$D/files" --approve --fresh --mode save-file
"${base[@]}" "$D/files" --approve --mode reopen-file
python3 -B -m distribution.unified.check_documents "$D/files"
python3 -B -m distribution.unified.reconcile "$D/files" "$pin"
python3 -B -m distribution.unified.report_preview "$D/images" "$pin" "$D/paos" "$D/files" 1 \
  --endpoint https://api.example.org/v1/chat/completions --model sample --revision v1 \
  --input-rate 1000 --output-rate 2000
python3 -B -m distribution.unified.advice
```

The first two boots use synthetic keyboard input and one approved comparison each. Verify the seven document and catalog frames. Preserve any pending state for inspection. Never feed a personal workspace to a scripted capture.

前两次启动使用合成键盘输入，每次授权执行一次比较。核对七幅文档与目录画面。未决状态保留待查。禁止将个人工作区用于脚本截图。

The [trusted host service](../inference/REPORT_SERVICE.md) verifies the stopped pair and selects one report. Preview uses test prices, reads no model credential and sends nothing. A separately approved online request would contain a fixed instruction and one normalized Edge memory flag. Do not transmit document names, text, notes, readings or IDs. A provider outage leaves local tools usable. Do not retry uncertain requests or install a model automatically. [Advice and indicator review](ADVICE.md) uses a separate synthetic session. A suggestion never authorizes a device operation.

[可信宿主服务](../inference/REPORT_SERVICE.md)核验停机卷对并选取一份报告。预览采用测试费率，不读取模型密钥，不发送请求。另行获准的线上请求仅含固定指令与一个归一化 Edge 内存标志。禁止传输文件名、正文、便签、原始读数或标识符。服务中断时本机工具仍可使用。结果未知不重试，不自动安装模型。[建议与指示复核](ADVICE.md)使用单独的合成会话。建议本身不授权设备操作。
