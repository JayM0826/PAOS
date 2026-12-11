# Offline assistants

WP-030 offers optional Python and TypeScript clients for the Linux developer preview. Each maps a short list of English and Chinese temperature requests to the existing simulated capability. Both run under the trusted local operator's account and use the existing PAOS client and Unix socket. The operator prepares the run and issues or revokes the grant separately. The Rust daemon checks current authority and stores the receipt, quota and audit in SQLite.

Prepare the daemon, run and grant using the [Linux interactive demo](../docs/WP-011-LINUX-MOCK.md#interactive-demo--交互演示). Use the absolute socket path printed in its first terminal. From a checkout, pass the trusted directory containing the built `paos-locald`, for example `./target/debug`.

```sh
python3 -I adapters/python/paos_assistant.py \
  --bin-dir ./target/debug --socket "$sock" --grant grant:demo \
  --run run:demo --invocation inv:demo --key key:demo "查询温度"

node adapters/typescript/paos_assistant.mts \
  --bin-dir ./target/debug --socket "$sock" --grant grant:demo \
  --run run:demo --invocation inv:demo --key key:demo "What is the temperature?"
```

The TypeScript client runs directly on Node.js 24.12 or newer using built-in modules. The Linux archive includes both clients. From the extracted directory, use `./paos_assistant.py` or `./paos_assistant.mts` and `--bin-dir ./bin` in the interactive commands, or run the verifier as an ordinary Linux user.

```sh
python3 -B verify_offline_assistant.py ./bin ./paos_assistant.py ./paos_assistant.mts
```

The response is the daemon's JSON receipt for a simulated 25.3 °C reading. Retry with the same run, invocation and key. The verifier switches clients in both orders, removing each client and restarting the daemon before invoking the next one. It checks that the native client recovers the same receipt after both clients are removed, the quota is charged once and revocation still applies. Omit the TypeScript path to run just the Python-to-native scenario. This exercises part of REQ-067. Separate Harness identities, managed installation and runtime isolation remain G3 work.

---

# 离线助手

WP-030 为 Linux 开发预览提供可选的 Python 和 TypeScript 客户端。两者把固定的中英文温度问句映射到已有的模拟能力，在可信本机操作者账户下通过 PAOS 客户端及 Unix 套接字发起调用。操作者单独准备执行并签发或撤销授权，Rust 后台核对当前授权，并把回执、配额和审计写入 SQLite。

按 [Linux 交互演示](../docs/WP-011-LINUX-MOCK.md#interactive-demo--交互演示) 准备后台、执行和授权，在第二个终端使用第一个终端输出的绝对套接字路径。从源码运行时，传入放有可信 `paos-locald` 的目录，例如 `./target/debug`。

```sh
python3 -I adapters/python/paos_assistant.py \
  --bin-dir ./target/debug --socket "$sock" --grant grant:demo \
  --run run:demo --invocation inv:demo --key key:demo "查询温度"

node adapters/typescript/paos_assistant.mts \
  --bin-dir ./target/debug --socket "$sock" --grant grant:demo \
  --run run:demo --invocation inv:demo --key key:demo "What is the temperature?"
```

TypeScript 客户端直接使用 Node.js 24.12 或更新版本的内置模块运行。Linux 下载包自带两个客户端。从解压目录交互运行时，使用 `./paos_assistant.py` 或 `./paos_assistant.mts`，并传入 `--bin-dir ./bin`。也可以用普通 Linux 账户直接运行端到端校验。

```sh
python3 -B verify_offline_assistant.py ./bin ./paos_assistant.py ./paos_assistant.mts
```

后台返回包含 25.3 摄氏度模拟读数的 JSON 回执。重试沿用执行 ID、调用 ID 和幂等键。校验分别按两个顺序切换，每次移除当前客户端并重启后台再调用下一个客户端。两个客户端都移除后，校验原生客户端仍能找回同一回执、配额只扣一次、撤权仍有效。省略 TypeScript 路径可单独测试从 Python 切换到原生客户端。本次覆盖 REQ-067 的一部分。独立 Harness 身份、受控安装和运行时隔离仍属于 G3 后续工作。
