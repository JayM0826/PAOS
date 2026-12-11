# Offline Python assistant

WP-030 starts with an optional Python client for the Linux developer preview. It maps a short list of English and Chinese temperature requests to the existing simulated capability. It runs locally with the trusted operator's account and uses the existing PAOS client and Unix socket. The operator prepares the run and issues or revokes the grant separately. The Rust daemon checks current authority and stores the receipt, quota and audit in SQLite.

Prepare the daemon, run and grant using the [Linux interactive demo](../docs/WP-011-LINUX-MOCK.md#interactive-demo--交互演示). Use the absolute socket path printed in its first terminal. From a checkout, pass the trusted directory containing the built `paos-locald`, for example `./target/debug`.

```sh
python3 -I adapters/python/paos_assistant.py \
  --bin-dir ./target/debug --socket "$sock" --grant grant:demo \
  --run run:demo --invocation inv:demo --key key:demo "查询温度"
```

The pilot archive includes `paos_assistant.py` and `verify_offline_assistant.py`. From the extracted directory, use `./paos_assistant.py` and `--bin-dir ./bin` in the interactive example, or run the end-to-end verifier as an ordinary Linux user.

```sh
python3 -B verify_offline_assistant.py ./bin ./paos_assistant.py
```

The supported queries include “What is the temperature?” and “查询温度”. The response is the daemon's JSON receipt for a simulated 25.3 °C reading. Retry with the same run, invocation and key. The verifier checks unrecognized prompts and missing grants, removes the adapter, restarts the daemon and recovers the receipt with the native client. The Python adapter uses the standard library. Separate Harness identities, the TypeScript Harness, installation and runtime isolation remain G3 work. This exercise covers part of the state-independence behavior in REQ-067.

---

# 离线 Python 助手

WP-030 从 Linux 开发预览的可选 Python 客户端起步。它把固定的一组中英文温度问句映射到已有的模拟能力。助手在可信本机操作者账户下运行，通过已有的 PAOS 客户端及 Unix 套接字发起调用。操作者单独准备执行并签发或撤销授权，Rust 后台负责核对当前授权，并把回执、配额和审计写入 SQLite。

按 [Linux 交互演示](../docs/WP-011-LINUX-MOCK.md#interactive-demo--交互演示) 准备后台、执行和授权，在第二个终端使用第一个终端输出的绝对套接字路径。从源码运行时，传入放有可信 `paos-locald` 的目录，例如 `./target/debug`。

```sh
python3 -I adapters/python/paos_assistant.py \
  --bin-dir ./target/debug --socket "$sock" --grant grant:demo \
  --run run:demo --invocation inv:demo --key key:demo "What is the temperature?"
```

Linux 下载包自带 `paos_assistant.py` 和 `verify_offline_assistant.py`。从解压目录交互运行时，用 `./paos_assistant.py` 和 `--bin-dir ./bin`，也可以用普通 Linux 账户直接运行端到端校验。

```sh
python3 -B verify_offline_assistant.py ./bin ./paos_assistant.py
```

支持“查询温度”和“What is the temperature?”等固定问句。后台返回包含 25.3 摄氏度模拟读数的 JSON 回执。重试沿用执行 ID、调用 ID 和幂等键。校验覆盖未知问句、缺失授权、移除适配器、重启后台及用原生客户端取回回执。Python 端使用标准库。独立 Harness 身份、TypeScript Harness、安装和运行时隔离仍属于 G3 后续工作。本次覆盖 REQ-067 中状态独立性的一部分。
