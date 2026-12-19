# View a four-guest recording / 查看四机回放

From the trusted source revision used for the [four-guest run](FOUR.md), use Python 3.11+ with Pillow on Linux or Windows. Replace the four arguments with absolute local paths. Keep the original inputs read-only. Choose a new `.html` file in an existing directory outside the images and evidence. Run at the repository root.

在 Linux 或 Windows 上使用 Python 3.11 以上版本和 Pillow，进入[四机实验](FOUR.md)所用可信源码版本的仓库根目录。将四个参数换成本地绝对路径。保持原始输入只读，输出选择镜像和记录目录外已有目录下的新 `.html` 文件。

```sh
python -B -m distribution.constellation.replay ABS_IMAGES ABS_ELF ABS_EVIDENCE ABS_NEW_HTML
```

The exporter runs the same offline checks as `four --check`. It embeds the four checked PNGs, the exchange log and the Micro acknowledgment from that snapshot. A changed receipt or invalid sequence stops export. Existing files stay intact. Open the resulting file locally in a browser with JavaScript. The page is self-contained. Controls only navigate the recording.

导出器执行与 `four --check` 相同的离线核验，从同一份快照内嵌四张已核验的 PNG、交互记录与 Micro 回执。回执不符或顺序错误会阻止导出。已有文件保留原样。用启用 JavaScript 的浏览器直接打开导出的单文件，页面无需联网，按键只控制回放。

| Key / 按键 | Observation / 观察内容 |
| --- | --- |
| Home → S | The original panel requests one report. / 原面板请求一份报告。 |
| X | The black capture confirms the display cleared. Compare the Edge sample, Server status and Micro acknowledgment in the log. / 黑屏截图记录清屏，展开交互记录核对 Edge 样本、Server 状态及 Micro 回执。 |
| R | The controller PID stays the same while the panel PID changes. / 控制进程号保持不变，面板进程号已改变。 |
| Q | The three Linux shutdown events appear. This step has no screenshot. / 查看三台 Linux 来宾的关机记录，此步没有截图。 |
| ← → · Z · Esc | Move one step, toggle zoom or return to fit. / 逐步切换、放大或恢复适应窗口。 |

Offline checks establish consistency only. Verify the source and build records separately. The HTML includes the recorded memory values. Keep it with the lab material. The export cannot establish physical boot, peer identity or Profile conformance.

离线核验仅检查记录的一致性，来源与构建记录须另行核实。HTML 包含采集的内存数值，应与实验材料一同保管。导出无法证明实机启动、对端身份或运行规格合规。
