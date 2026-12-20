# USB query and confirmation / USB 提问与确认

The Desktop guest accepts exactly two public questions on its emulated USB keyboard. On the **Query** screen, type `compare device memory` or `show memory usage` using unmodified lowercase US keyboard keys and spaces. Release each key before pressing the next. Press and release Enter within 45 seconds. On the separate **Confirm** screen, check the question, then press and release `y` within 30 seconds. No second Enter is required. An invalid key, an incomplete press or a timeout stops this attempt.

Desktop 来宾仅接受两条公开问题。请在**提问**页按美式键盘布局输入 `compare device memory` 或 `show memory usage`，使用小写字母和空格，不按组合键。每次先松开上一键，再按下一键。请在 45 秒内按下并松开回车。在单独的**确认**页核对问题，再于 30 秒内按下并松开 `y`。无需再次回车。非法键、按键未完成或超时均会终止本轮操作。

## Input boundary / 输入边界

[The input module](keyboard.py) runs under UID 1101 on x86_64 Linux. It opens only the one read-only event device assigned to that account by the guest initializer. It checks the USB bus and keyboard capabilities, takes an exclusive evdev grab and reads nonblocking input reports. The panel draws only permitted prefixes. Serial output contains only the ready markers `ASSIST QUERY` and `ASSIST CONFIRM compare` or `ASSIST CONFIRM show`.

[输入模块](keyboard.py)在 x86_64 Linux 上以 UID 1101 运行，只打开来宾初始进程分配给该账户的唯一只读输入事件设备。它核对 USB 总线和键盘能力，独占 evdev 输入并以非阻塞方式读取事件。面板只显示允许的语句前缀。此模块的串口日志只有就绪标记 `ASSIST QUERY` 和 `ASSIST CONFIRM compare` 或 `ASSIST CONFIRM show`。

After each prompt is drawn, the reader discards queued events and checks that no key is held and Caps Lock is off. It rejects old timestamps, chords, repeats and lost synchronization. The returned question still requires the task, service and peer authorization checks. The automated runner uses QMP to exercise the virtual keyboard. That demonstrates the input path under a trusted lab controller. Real human presence and physical USB compatibility remain unverified.

每次画面绘制完成后，读取器都会清空排队事件，核实没有按住的键且大写锁定已关闭。旧时间戳、组合键、连发和失去同步都会被拒绝。返回的问题仍须通过任务、服务和对端授权检查。自动运行器通过 QMP 操作虚拟键盘，验证范围限于可信实验控制器下的输入路径。真人在场和实机 USB 兼容性仍未验证。

Run the synthetic event tests from the repository root on Linux. They never open a keyboard.

在 Linux 的仓库根目录执行合成事件测试。测试不会打开键盘。

```sh
python3 -Werror -B -m unittest -v distribution.assistant.test_keyboard
```
