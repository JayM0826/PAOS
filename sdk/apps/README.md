# Build a PAOS app offline / 离线构建 PAOS 应用

This API 1 preview builds a small package for the [Full domain console](../../distribution/unified/AGENT_CLI.md). Our example takes a document’s byte count and doubles it. Only the count reaches the app. Installation grants no access. **Each `pkg run` is an explicit one-time approval by the operator.**

API 1 预览版为 [Full 域版控制台](../../distribution/unified/AGENT_CLI.md)构建小型应用包。示例将文档字节数乘以二，应用只接收计数。安装不授予访问权。**每次输入 `pkg run` 都代表操作员明确批准一次执行。**

## 1. Build and inspect / 构建与审查

Copy [paos_app.py](paos_app.py) into an empty private directory outside the checkout. Run these host commands with Python 3.11+ and the standard library. Build creates a new file and refuses an existing output path.

把 [paos_app.py](paos_app.py) 复制到仓库外的私有空目录。以下命令在开发机上执行，仅需 Python 3.11 及以上版本和标准库。构建只新建文件，拒绝覆盖已有路径。

~~~sh
python3 -B paos_app.py --version
python3 -B paos_app.py build org.demo.stat 1 file.inspect --program 'value 2 *' -o app.json
python3 -B paos_app.py inspect app.json
~~~

Review the app ID, version, capability and decoded program. The exact example is 153 bytes. Its SHA-256 is shown below. Compare the digest with an independently reviewed copy. A matching digest only identifies the bytes. It does not authenticate a publisher. Never accept a digest automatically from an untrusted package. Keep the app digest separate from the boot image digest.

核对应用标识、版本、能力和解码后的程序。此示例为 153 字节，SHA-256 见下方。请对照独立审核的副本核验摘要。摘要一致只说明字节匹配，不能证明发布者身份。切勿自动采信不受信任的包提供的摘要。应用包摘要与启动镜像摘要应分开保存。

~~~sh
app_pin=127fa170cf1183cd0a5f446d59afa86a55392d41f007660fbf294f7994dc502d
python3 -B paos_app.py serial app.json --pin "$app_pin"
~~~

The tool prints commands only. Its Python equivalents are `build(app_id, version, cap, program=None)` returning bytes, `inspect(raw)` returning review metadata and `serial(raw, pin)` returning a list of lines.

工具只打印命令。对应的 Python 接口为 `build(app_id, version, cap, program=None)`（返回字节串）、`inspect(raw)`（返回审核信息）与 `serial(raw, pin)`（返回命令行列表）。

## 2. Install and run / 安装与运行

Start a fresh test session using the console guide. Confirm that `help` includes `pkg begin PIN`. Send each generated line in order and check each JSON reply before continuing. The sequence starts with `pkg begin PIN`, sends `pkg chunk HEX` lines of 1–48 bytes each, then installs with `pkg commit`. Use `pkg abort` to discard an unfinished upload. Stop on failure. If a reply is lost, check the registry and history before any further action.

按控制台教程新建测试会话，确认 `help` 包含 `pkg begin PIN`。逐行输入生成的命令，每行都要检查 JSON 响应。先用 `pkg begin PIN` 开始，接着逐条发送每块 1 至 48 字节的 `pkg chunk HEX`，最后用 `pkg commit` 安装。用 `pkg abort` 放弃未完成的上传。遇到失败即停止。回包丢失时，先核对注册表与历史。

In the guest, check `pkg list` against the reviewed ID, version, capability and digest. Use a new synthetic document named `sample` in an empty session. Inspect the command before granting the one-time run.

在来宾系统中，用 `pkg list` 核对已审核的标识、版本、能力和摘要。在空会话中新建合成文档 `sample`。请在批准这次执行前仔细核对命令。

~~~text
pkg list
file put sample hello
pkg run org.demo.stat 127fa170cf1183cd0a5f446d59afa86a55392d41f007660fbf294f7994dc502d sample
pkg history
~~~

Expect `status=done`, `reading=5`, `result=10`. The receipt includes sequence number `n`, `id`, `version`, `pin`, `cap`, `name` and document `revision`. For `memory.read`, omit the filename. The reading is available memory in MiB, the name is empty and the revision is null. `pkg history` returns a list of the latest 16 of up to 128 records. Use `pkg history N` with the receipt sequence number (1–128) to retrieve a single record, even outside that window. For example, `pkg history 1` reads the first record. If its status is `uncertain`, inspect the record without running the app again.

预期回执为 `status=done`、`reading=5`、`result=10`。其中还有序号 `n`、应用标识 `id`、版本 `version`、摘要 `pin`、能力 `cap`、文档名 `name` 及文档版本 `revision`。运行 `memory.read` 时省略文档名，读数为可用内存 MiB，名称为空字符串，文档版本为 null。历史最多保存 128 项，`pkg history` 返回最近 16 项的列表。使用回执序号（1 至 128）执行 `pkg history N`，可查回单条记录，包括已超出该窗口的记录。例如 `pkg history 1` 查看首条记录。若状态为 `uncertain`，请核查该未决记录，切勿重复执行应用。

## 3. Update or remove / 更新或移除

For an update or reinstall, keep the ID and capability, raise the version and repeat the review with the new digest. To uninstall the sample while version 1 is still active, review and send the following command. Removal retains user files, history and the version floor. The registry accepts at most eight distinct IDs over its lifetime.

升级或重装需保持标识与能力不变，提高版本号，并用新摘要再次审核。示例仍为第 1 版时，核对后可执行以下卸载命令。卸载保留用户文档、历史与版本下限。注册表生命周期内最多接纳八个不同的标识。

~~~text
pkg remove org.demo.stat 127fa170cf1183cd0a5f446d59afa86a55392d41f007660fbf294f7994dc502d
~~~

## Format limits / 格式限制

- API 1 uses canonical ASCII JSON up to 1,280 bytes. The app ID has three dot-separated groups of 1–12 lowercase letters each. Version is 1–999. PIN is 64 lowercase hexadecimal digits. Commands fit in 128 printable ASCII characters including any `paos ` prefix. Omit the prefix for long names.
- API 1 使用规范化 ASCII JSON，最大 1,280 字节。标识由点分隔的三段小写字母组成，每段 1 至 12 个字母。版本为 1 至 999，PIN 为 64 位小写十六进制摘要。命令含可选 `paos ` 前缀最多 128 个可打印 ASCII 字符，名称较长时省略前缀。
- Choose `file.inspect` or `memory.read`. Omit `--program` for a declarative package. The optional WebAssembly subset exports only `run(i32) -> i32`, with no imports or linear memory. Maximum module size is 512 bytes.
- 能力限 `file.inspect` 或 `memory.read`。省略 `--program` 可构建声明式包。可选的 WebAssembly 子集只导出 `run(i32) -> i32`，无导入和线性内存，模块不超过 512 字节。
- Use at most 32 space-separated postfix instructions leaving one result. Push `value` or integers from 0 to 63. Binary operations are `+`, `-`, `*`, `&`, `|`, `^` and `>>`. Each step keeps the low 32 bits. Right shift is unsigned with the count modulo 32.
- 后缀式最多 32 条指令，以空格分隔，最终只保留一个结果。可压入 `value` 或 0 至 63 的整数。二元运算支持 `+`、`-`、`*`、`&`、`|`、`^` 和 `>>`。每步保留低 32 位，右移为无符号右移，位数对 32 取模。
