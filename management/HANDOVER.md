# Integration handover / 集成交接

Date / 日期 · 2026-12-18
Branch / 分支 · `codex/review-ci-micro`
Baseline / 基线 · `1fa2837c100929738637d57469c174d2f6a0749d`

## Scope / 范围

[Five batches / 前五批 #143](https://github.com/JayM0826/PAOS/pull/143) merged at `41318b2`. This follow-up integrates the existing [CI dependency pins](https://github.com/JayM0826/PAOS/pull/108) and [Micro conversion](https://github.com/JayM0826/PAOS/pull/122) reviewed separately. The baseline includes both original heads and the regression fixes. / 前五批已合入主线。后续单独评审工作流依赖与 Micro 温度换算，基线包含两个原始提交和复核修复。

## Evidence / 证据

See [progress](../PROGRESS.md) and [#105](https://github.com/JayM0826/PAOS/issues/105) for measured results and final checks. Use a temporary directory for the host binary. / 进度与任务记录列出实测数据、最终提交及检查。主机测试二进制保存在临时目录。

```sh
git diff --check 41318b2..HEAD
git diff 41318b2..HEAD -- .github/workflows sdk profiles/micro/bench
python -B tools/verify_handover.py
python -B tools/verify_bilingual.py
python -B tools/verify_layout.py
python -B spec/validate.py
bash -n profiles/micro/bench/verify_emulated_sensor.sh
out=$(mktemp -d)
cc -std=c11 -O2 -DNDEBUG -Wall -Wextra -Werror -pedantic -I sdk/c sdk/c/micro_temperature.c sdk/c/tests/micro_temperature_test.c -lm -o "$out/test"
"$out/test"
```

## Pending and blockers / 遗留与阻塞

[Priorities](CURRENT.md) and [earlier evidence](https://github.com/JayM0826/PAOS/blob/8c9aa0e/management/HANDOVER.md). Use [Micro CI](../.github/workflows/micro-sensor-bench.yml) for ESP-IDF and Zephyr. No real board, grant, transport or cross-language compatibility claim. / 优先级与早期复现命令见链接。两种嵌入式环境按 Micro 工作流验证。实机、授权、传输和跨语言兼容性均未确认。

## Resume / 恢复

Follow the [resume protocol](README.md). At handover, `git diff --stat 1fa2837..HEAD` contains three records. Recheck the PR and main CI from #105. Verify ancestry before reusing earlier branches. / 按恢复流程核实交接时的三份记录。从 #105 核实 PR 和主线 CI，复用早期分支前先查祖先关系。
