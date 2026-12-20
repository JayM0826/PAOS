# UART v1 · Isolated lighting experiment / 隔离照明实验

Use one private raw UART per guest, printable ASCII and LF. The relay accepts exact lines, with bounded boot output before Linux readiness. Only START and RESUME come from the test operator in the successful exchange. The other commands and replies are copied from the emitting guest. The initial ready indications need no peer.

每个来宾使用独立的原始串口，只传可打印 ASCII 和换行 LF。中继逐行核对，仅允许 Linux 就绪前有界的引导输出。正常任务只有 START、RESUME 由测试器发起，其余命令和回执原样转发。各设备无需对端即可报告就绪。

```text
Edge  → lab     EDGE READY
Micro → lab     MICRO READY lux.read lamp.set
Full  → lab     FULL READY
lab   → Full    START
Full  → Edge    DELEGATE 1 30
Edge  → Full    ACCEPT 1
Full  → lab     FULL OFFLINE
                [power down + exit 0 / 关机并正常退出]
Edge  → Micro   POLL 1
Micro → Edge    LUX 1 12
Edge  → Micro   SET 1 ON
Micro → Edge    ACK 1 ON
Edge  → lab     STORED 1
                [fresh Full boot / 重新启动 Full]
Full  → lab     FULL READY
lab   → Full    RESUME
Full  → Edge    FETCH 1
Edge  → Full    RESULT 1 12 ON
Full  → lab     FULL DONE 1 12 ON
                [power down + exit 0 / 关机并正常退出]
```

Edge can emit POLL with ACCEPT. The relay holds it until Full has powered down. The threshold is fixed at 30 lux. Edge accepts an unsigned integer through 65535 and ends the delegation without an action at or above 30. Micro supplies a synthetic 12 lux. A repeated SET for the same task repeats its ACK in memory. A repeated FETCH retrieves the same retained result. There is no automatic re-delegation.

Edge 可在接受委托时发出 POLL。中继等 Full 关机再交付。阈值固定为 30 勒克斯。Edge 允许 0 至 65535 的整数，达到或超过阈值时结束委托，不触发开灯。Micro 提供模拟值 12，同任务重复 SET 只返回相同的内存回执。重复 FETCH 取回相同结果，禁止自动重新委托。

On separate boots expect DENY for START 2 at Full, FETCH before acceptance at Edge and SET before POLL at Micro. Malformed or stalled sessions can also terminate. Task 1 is a fixture slot. Never use these bytes as an identity, grant or physical command.

单独冷启动分别验证 Full 拒绝 START 2、Edge 拒绝提前 FETCH、Micro 拒绝采样前 SET。损坏或超时的会话也可终止。任务 1 仅为实验槽位。串口内容不得作为身份、授权或物理设备指令。
