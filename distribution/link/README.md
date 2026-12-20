# PAOS · Read across two kernels / 跨内核读取

[Decision / 决策](../../spec/adr/ADR-041-link.md) · [Kernel / 内核](kernel/README.md) · [Enrollment / 身份](identity/README.md) · [TLS](tls/README.md) · [Guest / 来宾](guest/README.md) · [Emulator / 仿真](RELAY.md) · [Bench / 台架](../../hardware/bench/README.md)

```text
Full · x86-64 q35  ← TCP / TLS 1.3 →  Edge · ARM64 virt  ← UART →  Micro · Cortex-M3
     10.85.0.1                           10.85.0.2                    12 lux
```

Two Linux guests negotiate a mutually authenticated connection over a private pair of virtio NICs. Edge restricts the operation to one simulated light reading. Micro boots only after the request is accepted. The host wires the emulators together and observes fixed status lines. It never terminates TLS. No port is published on the host.

两个 Linux 来宾通过隔离的 virtio 网卡建立双向认证连接。Edge 只允许读取一次模拟光照，接受请求后才启动 Micro。宿主负责连接仿真器与观察固定状态，TLS 在来宾内终止，宿主没有对外开放端口。

## Reproduce / 复现

Use a trusted ordinary x86-64 Linux account. See [the CI environment](../../.github/workflows/link.yml) for Debian 13 build packages and [the script](ci.sh) for pinned kernel extraction. QEMU 10 provides the two PL011 ports. Run at the source root. Source, toolchains, storage, launcher and guest clocks must be trusted. Use a private native filesystem. Never distribute the domain, exported credentials or temporary guest images.

使用可信的 x86-64 Linux 普通账户，在仓库根目录运行。Debian 13 依赖见 CI 环境，固定摘要的内核解包见脚本，QEMU 10 提供两个 PL011 串口。源码、工具链、存储、启动器和来宾时钟均须可信。使用原生私有文件系统。禁止分发身份域、导出的凭据和临时来宾镜像。

```bash
set -eu
umask 077
work=$(mktemp -d)
# Set PAOS_LINUX_SRC first / 先按内核手册准备源码
bash distribution/link/kernel/build.sh "$work/kernels"
bash distribution/link/openssl.sh "$work/ssl"
export PAOS_OPENSSL="$work/ssl/usr"
bundle="$work/public"
pin=$(python3 -B -m distribution.link build "$work/kernels" "$bundle")
printf '%s\n' "$pin"
```

The build pins OpenSSL, zlib and Zstandard archives for both architectures. For an offline build set `PAOS_SSL_CACHE` to an absolute directory with the six original Debian packages. Only the two kernels, two keyless programs, Micro ELF and their manifest may enter the public input directory. Keep the manifest digest separately. A local digest detects changes relative to a trusted build. It cannot authenticate an unknown publisher.

构建核对两种架构的 OpenSSL、zlib 和 Zstandard 归档。离线构建可设置 `PAOS_SSL_CACHE` 指向包含六个原始 Debian 包的绝对目录。公开输入目录仅允许两个内核、两个无密钥程序、Micro ELF 与清单。清单摘要单独保存，仅用于比对可信构建，不能认证未知发布方。

### Use the same private domain twice / 跨进程复用身份域

```bash
python3 -B -m distribution.link enroll "$work/domain"
python3 -B -m distribution.link read "$bundle" --sha256 "$pin" --domain "$work/domain"
python3 -B -m distribution.link read "$bundle" --sha256 "$pin" --domain "$work/domain"
```

Each read starts fresh guests. Keep the domain path to reopen on a later run. A missing store never triggers automatic enrollment. A powered-off guest loses its temporary key copy. The provisioning host still holds the private domain. Retire that domain and any host crash remnants under your local credential policy.

每次读取都启动新的来宾。保留身份域路径可跨进程复用。身份库缺失时不会自动注册。来宾停机后内存中的临时副本消失，配发主机仍保存私有身份域。按本地凭据管理要求退役身份域，并检查宿主异常退出后的临时文件。

### Five scenarios / 五个场景

```bash
python3 -B -m distribution.link exercise "$bundle" --sha256 "$pin" > "$work/report.json"
python3 -B -m distribution.link.view "$work/report.json" --sha256 "$pin" > "$work/report.html"
```

| Case / 场景 | Expected / 预期 | Micro boots / 启动 |
|---|---|---:|
| First read / 首次读取 | 12 lux | 1 |
| Reopen / 重开身份域 | 12 lux | 1 |
| Authenticated write request / 已认证的写请求 | DENY / 拒绝 | 0 |
| Old Full against refreshed Edge / 旧 Full 连接更新后的 Edge | PEER REJECT / 身份拒绝 | 0 |
| Rotated pair / 轮换后 | 12 lux | 1 |

The exercise uses its own disposable domain. After 13 boots, revocation must prevent both role exports. The offline viewer checks the expected transcript and input pin. It cannot attest to the execution environment. For independent review retain execution logs separately.

五场景使用独立的一次性身份域。共 13 次启动，最后撤销后须阻止两端继续配发。离线报告校验事件和输入摘要，无法证明实际运行环境。独立审核需另存执行日志。
