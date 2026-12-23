# Built-in app catalog / 内置应用目录

[Desktop / 桌面](INTERACTIVE.md) · [Saving work / 工作留存](PERSISTENCE.md) · [Catalog / 目录实现](catalog.py)

Press F9 on the Full desktop to open Apps. Up and Down move one row and stop at either end. All five apps start enabled in a new desktop session. The selected row determines which app a command affects.

在 Full 桌面按 F9 打开应用目录。上下键每次移动一行，到首尾停止。每个新桌面会话开始时五个应用均已启用。命令只作用于当前选中行。

| App / 应用 | Declared use / 声明用途 |
| --- | --- |
| Notes / 便签 | Edit local notes / 编辑本地便签 |
| Insights / 洞察 | Read report trends / 读取报告趋势 |
| Devices / 设备 | Read device status / 读取设备状态 |
| Files / 文件 | Read recent reports / 读取近期报告 |
| Documents / 文档 | Manage local documents / 管理本地文档 |

| Key / 按键 | Effect / 效果 |
| --- | --- |
| D | Disable an enabled app and block opening it. / 停用已启用的应用，阻止打开。 |
| E | Enable a disabled app. / 重新启用已停用的应用。 |
| X | Request removal of the selected installed app. / 请求卸载当前已安装的应用。 |
| Y or N / Y 或 N | Confirm removal or keep the previous state. The selection stays fixed during confirmation. / 确认卸载或保留原状态，确认期间锁定选中行。 |
| I | Reinstall a removed app and enable it. / 重新安装已卸载的应用并启用。 |

Save work before leaving an editor. Uninstall removes the session registration only. It leaves the built-in code in the image and keeps saved user data. To check this with synthetic data, save a note with F6. In the catalog select Notes, press X then Y and check that E cannot restore it. Press I, open Notes and verify the saved text. F7 within Notes controls a separate pause. If paused, press F7 again inside Notes to resume.

离开编辑器前先保存。卸载只移除本次会话的应用登记，镜像中的内置代码和已存用户数据均保留。可用合成数据验证。按 F6 保存一条便签，在目录中选中便签，依次按 X、Y，确认按 E 无法恢复。按 I 重新安装后打开便签，核对已存内容。便签内的 F7 独立控制暂停状态，若已暂停，进入便签再按 F7 恢复。

Only the fixed built-ins are available. The catalog accepts no external manifests, executable paths or downloads. Capability labels describe intended use and confer no task or device authority. The desktop checks the live registration on launch. Display snapshots contain the row index, five states and a confirmation flag. They cannot change registration or authorize actions. Leaving the catalog must cancel any pending removal.

目录仅包含固定的内置应用，不接受外部清单、可执行路径或下载。能力标签说明预期用途，不授予任务或设备权限。桌面在打开应用时核对当前登记。显示快照只含行号、五项状态和确认标记，不能更改登记或授权。离开目录时须取消尚未完成的卸载确认。

Run the offline catalog tests from the repository root. / 在仓库根目录运行离线目录测试。

```sh
python3 -B -W error -m unittest distribution.unified.test_catalog
```
