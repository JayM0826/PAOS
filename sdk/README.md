# Developer SDK and bindings

## [Full Developer Preview 1 · Rust and Wasm / Rust 应用开发](preview/README.md)

Start here for PAOS2 packages, document and system snapshots, private reports and external development. Use a new developer volume. The older API 1 below remains separate. / 新应用从此处开始，使用 PAOS2 包、授权快照及独立报告。需要全新的开发者卷，不继承下面的 API 1 卷。

## [Application SDK 1.0 preview / 应用 SDK 1.0 预览](apps/README.md)

Build a declarative or restricted WebAssembly package offline with [paos_app.py](apps/paos_app.py). This tool targets the Full operator console. The Python client below targets the task service. / 使用单文件工具离线构建声明式或受限 WebAssembly 应用包，经 Full 操作员终端导入。下方 Python 客户端面向任务服务。

## Python client preview / Python 客户端预览

[Copy the client and run an offline example](python/README.md) with Python 3.11+ and the standard library. A trusted caller supplies the transport and the host enforces permissions. This preview provides no public endpoint or application installer.

使用 Python 3.11 及以上版本和标准库即可[复制客户端并运行离线示例](python/README.md)。可信调用方提供传输函数，宿主负责权限校验。预览版不提供公共端点或应用安装器。

## Micro temperature conversion in the C SDK (WP-020)

The shared [C SDK](c/micro_temperature.h) normalizes a BME280 driver reading for both [RTOS benches](../profiles/micro/bench/README.md). The [WP-020 review](https://github.com/JayM0826/PAOS/issues/105) defines the local C conversion for [REQ-072](../spec/en/PAOS-Architecture-v0.5-en.md#s33). The wire protocol, device authentication and cross-language compatibility remain open.

- The input is the exact C `double` value from the driver. Supported builds require radix-2 `double` with a 53-bit significand, binary64 exponent range and `FLT_EVAL_METHOD == 0`. Disable fast-math and finite-only assumptions. The shared vectors check `FE_TONEAREST`. Callers must maintain this rounding mode and the default non-trapping environment for each call. The function leaves the mode unchanged.
- A missing driver sample returns `UNAVAILABLE`. Otherwise, the SDK rejects non-finite values and values outside the inclusive `[-40, 85]` °C range as `INVALID_READING`.
- For an accepted value, compute `scaled = celsius * 100.0` once in binary64, then use C `round()` on that computed value. Exact halfway cases go away from zero. Do not emulate this by adding or subtracting `0.5` and truncating: that extra operation can round a value just below a midpoint up to the next integer. The result is signed hundredths of a degree Celsius. Read `centi_celsius` only when status is `OK`.
- A decimal-looking C literal is still a binary64 input. For example, `0.125` is an exact scaled midpoint and returns `13`, while the binary64 literal `0.145` scales just below `14.5` and returns `14`. It does not promise decimal-text rounding to `15`.

| Shared input | Expected result | Meaning |
| --- | ---: | --- |
| `0.125`, `-0.125` | `13`, `-13` | Exact positive and negative halfway cases |
| `nextafter(0.005, 0.0)`, `nextafter(0.005, INFINITY)` | `0`, `1` | Immediately below and above a small positive midpoint |
| `nextafter(-0.005, -INFINITY)`, `nextafter(-0.005, 0.0)` | `-1`, `0` | Immediately beyond and toward zero from a small negative midpoint |
| `nextafter(0.125, 0.0)`, `nextafter(0.125, INFINITY)` | `12`, `13` | Immediately below and above the positive midpoint |
| `nextafter(-0.125, -INFINITY)`, `nextafter(-0.125, 0.0)` | `-13`, `-12` | Immediately beyond and toward zero from the negative midpoint |
| `0.145`, `-0.145` | `14`, `-14` | Binary64 literals; not decimal-text ties |
| `-40.0`, `85.0` | `-4000`, `8500` | Inclusive range endpoints |

The host C test and both emulated target firmware run the same shared vectors, including range-adjacent and invalid-input cases. If a supported toolchain cannot build the binary64 contract or return these vectors, do not integrate its readings into the PAOS invocation path; revise the SDK boundary to an explicit fixed-point input and review that change first. System CTS and physical-board measurements remain pending.

---

# 开发者 SDK 与语言绑定

## Micro C SDK 温度换算（WP-020）

共用的 [C SDK](c/micro_temperature.h) 为两个[实时系统台架](../profiles/micro/bench/README.md)统一 BME280 驱动读数。[WP-020 评审](https://github.com/JayM0826/PAOS/issues/105) 依据 [REQ-072](../spec/zh/PAOS-Architecture-v0.5-zh.md#s33) 确定本地 C 换算规则。线协议、设备认证和跨语言兼容性仍待验证。

- 输入值为驱动提供的精确 C `double` 值。受支持构建要求 radix-2 `double`、53 位有效数字、binary64 指数范围及 `FLT_EVAL_METHOD == 0`。禁用 fast-math 和仅有限数假设。共用向量检查 `FE_TONEAREST`。调用方在每次调用时须维持该舍入模式和默认不触发浮点陷阱的环境。函数不改变舍入模式。
- 驱动没有样本时返回 `UNAVAILABLE`。否则，非有限值或超出闭区间 `[-40, 85]` °C 的值返回 `INVALID_READING`。
- 对有效值，在 binary64 中只计算一次 `scaled = celsius * 100.0`，然后对该结果调用 C `round()`。恰好位于中点时向远离零的方向舍入。不要用加减 `0.5` 再截断来模拟：额外运算可能把略低于中点的值误舍入到下一个整数。结果为有符号的百分之一摄氏度。只有状态为 `OK` 时才能读取 `centi_celsius`。
- 看起来像十进制的 C 字面量仍是 binary64 输入。例如 `0.125` 是精确的缩放中点，返回 `13`；binary64 字面量 `0.145` 缩放后略低于 `14.5`，因此返回 `14`，并不承诺按十进制文本中点取整为 `15`。

| 共用输入 | 预期结果 | 含义 |
| --- | ---: | --- |
| `0.125`、`-0.125` | `13`、`-13` | 正负精确中点 |
| `nextafter(0.005, 0.0)`、`nextafter(0.005, INFINITY)` | `0`、`1` | 较小正中点紧邻的下方与上方 |
| `nextafter(-0.005, -INFINITY)`、`nextafter(-0.005, 0.0)` | `-1`、`0` | 较小负中点远离零方向与趋近零方向的紧邻值 |
| `nextafter(0.125, 0.0)`、`nextafter(0.125, INFINITY)` | `12`、`13` | 正中点紧邻的下方与上方 |
| `nextafter(-0.125, -INFINITY)`、`nextafter(-0.125, 0.0)` | `-13`、`-12` | 负中点远离零方向与趋近零方向的紧邻值 |
| `0.145`、`-0.145` | `14`、`-14` | binary64 字面量，不是十进制文本中点 |
| `-40.0`、`85.0` | `-4000`、`8500` | 闭区间端点 |

普通电脑上的 C 测试以及两种仿真目标固件都会运行同一组共享向量，并覆盖端点相邻值与无效输入。若受支持工具链无法构建此 binary64 契约，或无法对向量返回相同结果，就不要把该平台的读数接入 PAOS 调用链；应先将 SDK 边界改为明确的定点输入并重新评审。系统 CTS 和实机测量仍待完成。
