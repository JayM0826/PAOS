# PAOS · A task across two boots / 一项任务，两次启动

**Which of my devices has the most available memory?** The x86_64 Desktop, Edge and Server guests use the same UEFI image. The desktop compares live readings, waits for the Cortex-M3 acknowledgment and saves the recommendation and simulated cost. A second desktop boot retrieves the receipt without a network connection. Run both a clean shutdown and a forced stop after commit.

**我的哪台设备可用内存最多？** 桌面、边缘节点和服务器从同一份 x86_64 UEFI 镜像启动。桌面比较三台来宾的实时读数，等到 Cortex-M3 回执后保存推荐和模拟费用。桌面再次启动时无需联网即可取回记录。两条验证路径分别为正常关机和提交后强停。

[![Offline recovery in QEMU / QEMU 离线恢复实测画面](../../assets/paos-assistant-recovery.png)](EVIDENCE.md)

All three guests use the [general Rust Core](CORE.md). Desktop and Server exercise Full roles, Edge authorizes sensor and display actions, and the Micro firmware accepts one display command over UART. The [profile comparison](../corelab/PROFILES.md) checks this specific behavior. The [earlier Python store](STATE.md) runs only in standalone regression tests.

三台来宾均使用[通用 Rust Core](CORE.md)。桌面与服务器承担 Full 角色，Edge 负责采样和显示授权，Micro 固件通过串口接收一次显示指令。[运行规格比对](../corelab/PROFILES.md)只核查这组具体行为。[旧版 Python 存储](STATE.md)仅用于独立回归测试。

On the v2 image the desktop records authenticated peer leaf fingerprints before dispatch. The offline boot checks the original CA and active identity records, with no peer keys or network. User certificate authorization and the isolated median process run in the separate [Linux lab](../continuity/README.md).

v2 镜像的桌面在派发前记录已认证的对端叶证书指纹。离线启动核验原 CA 和有效的身份记录，无需对端私钥和网络。用户证书授权及隔离的中位数进程在独立 [Linux 实验](../continuity/README.md)中运行。

## Run the experiment / 复现实验

Use the trusted x86_64 Linux [builder](../pc/Dockerfile) and matching PAOS source as an ordinary user. The **paos-constellation** artifact of a successful [CI run](https://github.com/JayM0826/PAOS/actions/workflows/ci.yml) contains the lab USB file under `assistant/`, the firmware under `minimal/` and the recordings under `assistant-normal/` and `assistant-cut/`. Check `SHA256SUMS` in the unpacked artifact. Alternatively build the [image](IMAGE.md) and [indicator](../indicator/build.sh) from reviewed inputs. Keep this opt-in profile in the private emulator.

在受信任的 x86_64 Linux [构建环境](../pc/Dockerfile)中使用普通账户和对应提交的源码。成功的 [CI](https://github.com/JayM0826/PAOS/actions/workflows/ci.yml) 提供 **paos-constellation** 工件，其中 `assistant/` 存放仿真启动盘，`minimal/` 存放固件，`assistant-normal/` 和 `assistant-cut/` 存放两次记录。解包后先核验 `SHA256SUMS`，也可用已审输入构建[镜像](IMAGE.md)和[指示器固件](../indicator/build.sh)。此选配镜像仅限隔离仿真。

From the source root, set `LAB` to the absolute path of the unpacked artifact. The first group only verifies existing recordings. The second runs two new trials with separate enrollments and state volumes.

从源码根目录运行，将 `LAB` 设为解包目录的绝对路径。第一组只核查已有记录，第二组另做两次全新实验，各用独立登记与状态卷。

```sh
set -eu
(cd "${LAB:?}" && sha256sum --check --quiet SHA256SUMS)
python3 -B -m distribution.assistant.evidence "$LAB/assistant-normal"
python3 -B -m distribution.assistant.evidence "$LAB/assistant-cut" --cut
```

```sh
USB="$LAB/assistant/paos-live-x86_64.img"
ELF="$LAB/minimal/indicator.elf"
normal=$(mktemp -d)
cut=$(mktemp -d)
python3 -B -m distribution.assistant.run "$USB" "$ELF" "$normal" --approve
python3 -B -m distribution.assistant.run "$USB" "$ELF" "$cut" --approve --cut --query 'show memory usage'
python3 -B -W error -m unittest discover -s distribution/assistant -t .
```

## What to check / 验收重点

| Step / 步骤 | Observation / 观察结果 |
|---|---|
| [Boot and confirm / 启动确认](KEYBOARD.md) | QMP checks the [display](PANEL.md), types one of two supported English questions and enters a separate `y` only on the matching confirmation page. / 仿真驱动核对[画面](PANEL.md)，输入两条受支持的英文问题之一，仅在匹配的确认页单独按下 `y`。 |
| [Admission / 推理准入](INTELLIGENCE.md) | The desktop persists intent, runs six evaluations and submits the approved text to its own loopback HTTPS fixture. Only a qualified `system` reply advances the task. No device readings enter the prompt. / 桌面先记录意图，在来宾内回环 HTTPS 完成六次评测和一次分类。仅合格的 `system` 应答可进入下一步。设备读数不进入提示词。 |
| [Peer actions / 跨机操作](guest.py) | Recheck the task and peer permissions at dispatch. Compare available KiB. Prefer Desktop, then Edge, then Server for ties. Only Edge's pressure category and the task number reach Micro. / 派发时复核任务和对端权限，按可用 KiB 比较。同分按桌面、边缘、服务器顺序选取。Micro 只接收边缘节点的压力分级和任务号。 |
| [Commit / 提交](CORE.md) | Check the Micro receipt and budget, then save the final receipt and revoke the task grants. Seven simulated charges of 50 leave 650 of 1,000 micro-USD. Missing receipts never trigger automatic retries. / 核对 Micro 回执及账本，提交最终回执并撤销各步骤授权。七笔模拟费用各 50 微美元，初始 1,000，剩余 650。丢失回执不触发自动重试。 |
| [Cold boot / 冷启动](RUN.md) | Restore without a NIC, peer key or new execution grant. Expect [34 events and four frames](EVIDENCE.md) normally, 32 and three on forced stop. The winner depends on the samples. / 无网卡、无对端私钥、无新执行权恢复。正常为 [34 条事件和四帧](EVIDENCE.md)，强停为 32 条和三帧。推荐设备随读数而变。 |

## Limits / 适用范围

The trusted host injects test keystrokes and temporary enrollment. The console and service are separate processes under the same guest account. The operator approves a narrow experiment. There is no general chat or workload migration. The online protocol uses a fixed responder. There is no external request, local model fallback or real charge. Online inference normally needs explicit destination approval. Local inference requires opt-in and measured capacity.

可信宿主注入测试按键和临时登记。界面和服务是同一来宾账户下的独立进程。仅验证这一项受限任务，尚无自由对话或负载迁移。线上协议使用固定应答服务，未发起外部请求、本机模型回退或真实扣费。常规线上推理须明确批准目的地，本机推理须主动选用且硬件实测达标。

The anonymous 32 MiB state disk survives a desktop VM restart only while the runner lives. Recovery allows journal replay before a read-only remount. A matching CA digest identifies one lab enrollment. Pending or inconsistent records fail closed. This does not establish lasting personal identity, malicious rollback protection, survival of host power loss, distributed exactly-once effects or physical PC support. Keep [PC Live](../pc/README.md) offline by default. See [ADR-036](../../spec/adr/ADR-036-boot-task.md), [requirements](../../docs/TRACEABILITY.md) and [the three delivery questions](../../management/BATCHES.md).

32 MiB 匿名状态盘只在仿真驱动存续期间跨桌面来宾重启保留。恢复先允许文件系统回放日志，再重新挂成只读。CA 摘要仅标识当次实验登记。未决、异常记录均停止处理。长期个人身份、防恶意回滚、宿主掉电留存、分布式恰好一次和实物电脑支持仍待验证。[PC Live](../pc/README.md) 保持默认离线。参阅 [ADR-036](../../spec/adr/ADR-036-boot-task.md)、[需求映射](../../docs/TRACEABILITY.md)和[三项交付问题](../../management/BATCHES.md)。
