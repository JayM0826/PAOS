# Import a synthetic document / 导入合成文档

[Two-boot probe / 双启动探针](persistent.py) · [Importer / 导入器](import_document.py) · [UserFS / 用户文件](../unified/USERFS.md) · [App review / 应用审核](../unified/PACKAGE_APP.md)

## Stopped lab only / 仅限已停机实验

Use a trusted non-root Linux account. Stop both QEMU sessions and all writers. Keep the probe directory private and unchanged. It must contain exactly `local.img`, `report.json`, `save/` and `open/`. Keep console logs outside this directory. Supply the independently retained **Full image** SHA-256 used for the probe. Choose a new absolute UserFS directory under an existing private 0700 parent outside the evidence, repository, bundle and state trees.

使用可信 Linux 普通账户。两次 QEMU 启动均须完成关机，停止所有写入。保持探针目录私有且原样留存。顶层仅允许上述四项。控制台日志另存。提供运行探针时独立留存的 **Full 镜像** SHA-256。在证据、仓库、制品与状态目录之外的已有私有 0700 父目录下，选择尚不存在的 UserFS 绝对路径。

From the repository root, approve only the synthetic `demo` document. The importer copies the single byte `q` to `demo.txt`. It cannot select a different file or overwrite an existing directory.

从仓库根目录执行，明确仅批准合成文档 `demo`。导入器只将单字节 `q` 复制为 `demo.txt`，不能选择其他文件或覆盖已有目录。

~~~sh
python3 -B -m distribution.standalone.import_document "$evidence" "$newroot" --sha256 "$image_sha" --approve-demo
~~~

The importer checks canonical report fields, the initial seed digest, both boots in order, guest shutdown, per-boot logs and counters. USB writes must be zero. Local writes must occur on save and be zero on reopen. The private single-link 1 MiB file must match both recorded digests and decode to exactly the expected synthetic content. Checks use advisory locks and assume exclusive control by a trusted operator. They cannot establish who created the evidence, detect every uncooperative writer or independently replay the framebuffer checks. The command never mounts a disk, starts a guest or reads physical devices.

导入器核对规范报告字段、初始盘摘要、两次启动顺序、来宾关机、分次日志与计数。USB 写入须为零，本地盘保存时须有写入，重开时须零写入。私有单链接 1 MiB 文件须匹配两份摘要并精确解码为预期的合成内容。核验使用协作锁，要求可信操作者独占目录。无法证明证据来源、发现所有不遵守锁的写入者或独立重放画面核验。命令不挂载磁盘、不启动来宾、不读实机设备。

## Separate application decision / 单独决定应用授权

Success reports `app_granted=false`. Preview the declarative example. Review its capability, requested counts and exact package digest separately. Supply `package_sha` only after approving that package for a single read of the selected file. No external executable is loaded. Command-line flags express trusted local decisions and provide no authentication.

成功结果为 `app_granted=false`。先预览声明式示例，独立复核能力、统计项目和应用包摘要。只有批准该包单次读取选中文件后才提供 `package_sha`。不会加载外部可执行代码。命令行参数表达可信本地决定，无法鉴权。

~~~sh
package=distribution/unified/text_stats.json
python3 -B -m distribution.unified.package_app preview "$package"
~~~

~~~sh
python3 -B -m distribution.unified.package_app run "$package" --root "$newroot" --path demo.txt --approve "$package_sha"
python3 -B -W error -m unittest distribution.standalone.test_import_document
~~~

Expect one character, one word, one line and zero digits. On failure preserve the evidence and any partially created directory. Do not authorize a read on uncertain output. Use a fresh destination after review.

预期为一个字符、一个词、一行、零个数字。失败时保留原始证据及可能已部分创建的目录。输出未决时不得批准读取。复核后另选新目标。
