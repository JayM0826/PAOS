# Two independent Full apps / 两个独立 Full 应用

Copy the two application folders and the standalone Preview SDK into a new working directory. In a bundle, take the two source directories from `examples/developer420` and the SDK from `sdk`. No PAOS checkout or Cargo registry is needed. Use the SDK's documented Python and Rust toolchains with the `wasm32-unknown-unknown` target. Build reviewed source only.

把两个应用目录和独立的预览版 SDK 复制到新工作目录。在候选包中，从 `examples/developer420` 取两个应用源码目录，从 `sdk` 取开发工具。无需 PAOS 源码或 Cargo 注册表。使用 SDK 文档列出的 Python 和 Rust 工具链，备好 `wasm32-unknown-unknown` 目标。只构建已审查的源码。

~~~sh
python sdk/paos.py build inspector inspector.paos
python sdk/paos.py inspect inspector.paos
python sdk/paos.py build monitor monitor.paos
python sdk/paos.py inspect monitor.paos
~~~

Check the ID, tool, capability, version and digest before importing each package into Full. Try running without approval first. Require denial. Use the SDK operator guide to grant only the indicated capability, run, then revoke and verify another denial. An installed package and a tool name do not authorize data access.

逐包核对标识、工具、能力、版本、摘要，再导入 Full。先在未批准时执行，确认被拒绝。按 SDK 操作指南只授权下列能力，运行后撤销并确认再次被拒绝。安装和工具声明本身不授予访问权。

## Inspector · 文档巡检

`org.example.inspector` exposes `document.inspect` and requests `documents.read`. On each run it analyzes the entire supplied document snapshot in memory. The report contains counts only. It excludes paths, raw text and fingerprints. Counts can still reveal document metadata. Revocation cannot erase a previously saved report.

`org.example.inspector` 提供 `document.inspect`，申请 `documents.read`。每次在内存中分析获准提供的文档快照。报告只保留计数，不返回路径、正文或指纹。计数仍可能透露文档特征，撤权不会抹去旧报告。

Try two synthetic files with LF newlines and **no final newline**. Each `\n` below represents an actual newline.

使用两份合成文档。下列 `\n` 表示实际的 LF 换行，末尾不加换行。

| File / 文件 | Text / 正文 |
|---|---|
| a.txt | `TODO ship\n\nhello` |
| b.txt | `hello\n\n待办：检查` |

~~~text
files=2 bytes=38 paragraphs=4 duplicates=1 todo=2
~~~

Blank lines separate paragraphs. Comparison trims each line's outer whitespace, folds CRLF to LF and remains case-sensitive. Each occurrence after the first across all files counts as a duplicate. A line counts once if it contains a standalone ASCII case-insensitive `TODO`, or after trimming begins with `待办` or `- [ ] `. The byte count uses the original UTF-8 body, including whitespace.

空行分段。比较时去掉每行两端空白，统一 CRLF 和 LF，区分大小写。在所有文件中，相同段落首次出现后的每次重复计一次。含独立单词 `TODO`（忽略 ASCII 大小写），或去掉两端空白后以 `待办` 或 `- [ ] ` 开头的行均算一条待办。原始 UTF-8 字节数包含空白。

**Try an update.** In a separate copy, extend `is_task` in `inspector/main.rs` with `|| line.starts_with("FIXME")`, increase the manifest version to 2 and build to a fresh output path. For a file containing just `FIXME`, the new report should change from `todo=0` to `todo=1`. Review the new digest and permissions again. Use the same system image.

**试做一次升级。** 在独立副本的 `inspector/main.rs` 中为 `is_task` 加入 `|| line.starts_with("FIXME")`，把清单版本提高到 2 并构建到新路径。对只有 `FIXME` 的文件，结果应从 `todo=0` 变为 `todo=1`。重新审核摘要和权限，沿用同一系统镜像。

## Monitor · 资源快照

`org.example.monitor` exposes `resource.monitor` and requests `resources.read`. Run twice. It reports the guest's CPU count and available memory and storage in MiB. It subtracts the previous compatible report's available quantities from the current ones. A negative delta means less is available. A missing or incompatible prior report yields `na` for both deltas. Zero means no change at MiB precision. Each invocation produces one snapshot, with no background process.

`org.example.monitor` 提供 `resource.monitor`，申请 `resources.read`。运行两次，查看来宾 CPU 数量、可用内存与可用存储（MiB）。变化量等于当前可用量减去上次兼容报告中的可用量。负值表示可用量减少。缺少兼容报告时两项变化量均显示 `na`。零表示以 MiB 为单位未见变化。每次调用采集一份快照，无后台进程。

## Local logic tests / 本地逻辑测试

Run in a fresh directory with a native Rust linker. On Windows use `-o inspector-tests.exe` and `-o monitor-tests.exe` for the two test binaries and run them with that extension. These tests exercise the public Rust types and report calculations. They do not prove package installation, authorization or guest execution.

在有原生 Rust 链接器的全新工作目录运行。Windows 上两个测试命令分别用 `-o inspector-tests.exe` 和 `-o monitor-tests.exe` 指定输出名，然后运行 `./inspector-tests.exe` 和 `./monitor-tests.exe`。测试覆盖公开 Rust 类型和报告计算，不能证明应用安装、授权或来宾执行。

~~~sh
rustc --edition 2021 --crate-name paos --crate-type rlib sdk/paos.rs -o libpaos.rlib
rustc --edition 2021 --extern paos=libpaos.rlib --test inspector/main.rs -o inspector-tests
./inspector-tests
rustc --edition 2021 --extern paos=libpaos.rlib --test monitor/main.rs -o monitor-tests
./monitor-tests
~~~
