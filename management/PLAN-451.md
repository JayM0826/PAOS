# 451 · Ask PAOS / 原生任务输入

Base 4ede688 · [#511](https://github.com/JayM0826/PAOS/issues/511) · [Setup / 启动](../distribution/preview/START.md) · [Gates / 验收](PLAN-441-450.md)

One short Full iteration. The guest loads the existing SDK rule planner and looks up tools with the same supervisor as the CLI. Only the two built-in read tools are eligible. A new Y press after review allows one synchronous sequence. Recheck the bindings at confirmation and the exact digest under the launch lock. Each step drops its temporary grants even on failure. Manual owner grants keep their own expiry. A completed step can leave a saved report if the next step fails. There is no in-flight abort on the local seat.

本轮在 Full 来宾中复用 SDK 规则规划器与命令行所用的服务，只接受两款内置只读工具。预览后重新按 Y 授权一次同步执行。确认时复核绑定，启动锁内复核摘要。每步无论成功或失败均清除临时权限，已手动授予的所有者权限仍按原期限生效。后续失败不删除前面已完成的报告。本地桌面尚不能中断执行中的步骤。

~~~sh
out="$HOME/full451"
bash distribution/preview/build.sh "$out"
python3 -IB distribution/preview/seat_check.py "$out/bundle" "$out/seat"
python3 -IB "$out/bundle/sdk/native_vm.py" "$out/bundle" "$out/disk" --persistent --check
~~~

Verify unsupported input, cancellation, two results, denial for both after temporary grants expire, and exit after unmount. Windows operator test in the extracted folder: `python -IB sdk/view450.py --distribution PAOS-Lab --check`. The viewer may ignore unsupported characters. Inspect the actual displayed text before pressing Y.

验证拒绝不支持的任务、取消、两项结果、回收授权后分别拒绝两款应用、卸载后关机。Windows 查看器可能忽略不支持的字符，确认前请核对实际输入。

Gates 5 and 6 now have guest-local evidence for a bounded English request and tool execution. Rule selection cannot establish model autonomy. No physical USB, paid inference, signing or public distribution. All other gate limits from 450 remain. / 第 5、6 项新增来宾内英文限定输入及工具执行证据，不证明模型自治。无实机写盘、付费推理、签名或公开发行。其余沿用 450 的验收边界。
