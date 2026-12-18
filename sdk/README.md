# Developer SDK and bindings

## Micro temperature conversion contract (WP-020 proposal)

The shared [C SDK](c/micro_temperature.h) normalizes a BME280 driver reading for both [RTOS benches](../profiles/micro/bench/README.md). This candidate contract is linked to [REQ-072](../spec/en/PAOS-Architecture-v0.3-en.md#s33) and is open for review in [issue #105](https://github.com/JayM0826/PAOS/issues/105); it does not define the Micro wire protocol, grants or device authentication.

- The input is the exact value supplied by the C `double` API. Supported builds require radix-2 `double` with a 53-bit significand and binary64 exponent range, `FLT_EVAL_METHOD == 0`, and no fast-math compiler mode. The shared vectors check that the active floating-point environment is `FE_TONEAREST`; before every production call, the caller must ensure the same precondition. This function neither inspects nor changes the environment. The SDK does not reconstruct a decimal string from the driver value.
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

The host C test and both emulated target firmware run the same shared vectors, including range-adjacent and invalid-input cases. If a supported toolchain cannot build the binary64 contract or return these vectors, do not integrate its readings into the PAOS invocation path; revise the SDK boundary to an explicit fixed-point input and review that change first. This proposal is not a system CTS pass or physical-board measurement.

---

# 开发者 SDK 与语言绑定

## Micro 温度换算契约（WP-020 提案）

共用的 [C SDK](c/micro_temperature.h) 为两个[实时系统台架](../profiles/micro/bench/README.md)统一 BME280 驱动读数。本候选契约关联[REQ-072](../spec/zh/PAOS-Architecture-v0.3-zh.md#s33)，并在 [issue #105](https://github.com/JayM0826/PAOS/issues/105) 中征求评审；它不定义 Micro 线协议、授权或设备认证。

- 输入值是 C `double` API 收到的精确浮点值。受支持的构建要求 radix-2 `double`、53 位有效数字和 binary64 指数范围、`FLT_EVAL_METHOD == 0`，且不得使用 fast-math。共用向量会检查当前浮点环境为 `FE_TONEAREST`；生产代码每次调用前也必须确保满足此条件。该函数不会检查或修改浮点环境。SDK 不会从驱动值还原十进制字符串。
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

普通电脑上的 C 测试以及两种仿真目标固件都会运行同一组共享向量，并覆盖端点相邻值与无效输入。若受支持工具链无法构建此 binary64 契约，或无法对向量返回相同结果，就不要把该平台的读数接入 PAOS 调用链；应先将 SDK 边界改为明确的定点输入并重新评审。本提案不代表系统 CTS 通过，也不代表实体开发板实测。
