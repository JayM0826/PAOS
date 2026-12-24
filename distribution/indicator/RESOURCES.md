# Micro v3 link budget / Micro v3 链接预算

[Reporter / 报告工具](resource_report.py) · [Linker / 链接脚本](layout.ld) · [Unified firmware / 统一固件](../unified/micro/README.md)

Run from a trusted checkout as an ordinary Linux user with Python 3.11+, Bash,
Clang (ARM) and LLD. Keep the private output directory unchanged after verification.
The report goes to stdout. Leave it outside the build tree so readback still works.
No emulator, board or network is needed.

在可信仓库根目录以 Linux 普通用户运行，需要 Python 3.11+、Bash、支持 ARM 的
Clang 和 LLD。核验后保持私有产物目录不变。报告写入标准输出，如需保存请放在
产物目录之外，以免影响统一构建回读。无需模拟器、开发板或网络。

```bash
set -eu
python3 -B -m unittest -v distribution.indicator.test_resource_report
lab=$(mktemp -d)
out=$lab/out
pin=$(python3 -B -m distribution.unified.build --profile micro --target cortex-m3 --out "$out")
python3 -B -m distribution.unified.build --profile micro --target cortex-m3 --out "$out" --verify "$pin"
sha=$(python3 -B -c 'import json,sys;print(json.load(sys.stdin)["artifacts"]["micro/indicator.elf"]["sha256"])' < "$out/manifest.json")
python3 -B -m distribution.indicator.resource_report "$out/micro/indicator.elf" --sha256 "$sha"
```

For a previously built three-profile bundle, set `out` to its absolute root and
`pin` to the independently retained manifest digest. Start at the verification
command with `--profile all --target all`. The reporter requires the **ELF** digest
from that verified manifest. It checks a bounded local file, the exact v3 load map,
initial stack pointer, Thumb reset vector and greeting. Any mismatch exits nonzero.
Only the unified verifier checks the complete bundle.

已有三规格制品可将 `out` 设为产物根目录的绝对路径，将 `pin` 设为独立留存的
清单摘要，从核验命令开始执行，核验时改用 `--profile all --target all`。
报告工具需要已核验清单中的 **ELF** 摘要，检查文件大小与路径、v3 加载布局、
初始栈指针、Thumb 复位向量及就绪标识。检查失败返回非零。整个制品包由统一核验器检查。

## Reading the report / 解读报告

All sizes in `paos.micro.link.v1` use bytes. The example is one build, not a
required binary size. The [linker script](layout.ld) uses two slices of emulated
SRAM on MPS2 AN385. Neither is a physical board capacity claim.

`paos.micro.link.v1` 的大小单位均为字节。示例数值来自一次构建，可随工具链变化。
链接脚本使用 MPS2 AN385 的两段仿真 SRAM，不能据此推断实际板卡容量。

| Field / 字段 | Example / 示例 | Meaning / 含义 |
|---|---:|---|
| `elf_bytes` | 2416 | Entire file including padding and metadata / 整个文件，含填充与元数据 |
| `code_used_bytes` | 1375 | 192 vector bytes + 1183 text and read-only data / 向量表 192 加代码及只读数据 1183 |
| `code_remaining_bytes` | 64161 | 65536 code budget minus loaded bytes / 65536 代码预算减去加载字节数 |
| `static_ram_bytes` | 0 | No writable load segment or zero-fill / 无可写加载段或零填充 |
| `ram_budget_bytes`, `stack_budget_bytes` | 16384 | Same reserved region counted once / 同一块预留区域，只计一次 |
| `stack_peak_bytes`, `runtime_ram_peak_bytes` | null | Unmeasured. Stack safety and runtime headroom require separate instrumentation. / 未测。栈安全和运行时余量需另行采样。 |

A zero code margin is an exact link fit. Even one byte over budget is rejected.
The boundary tests use synthetic ELF records and do not establish bootability,
latency, power use or hardware readiness.

代码余量为零意味着恰好符合链接预算，超出一个字节即拒绝。
边界测试采用合成 ELF 记录，无法证明启动、延迟、功耗或实机就绪度。
