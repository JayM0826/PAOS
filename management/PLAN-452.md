# 452 · Chinese task entry / 中文任务入口

[#513](https://github.com/JayM0826/PAOS/issues/513) · Full · 26726cd1ad645041e6219cf81d5890116d01a6b8

One iteration on gates 5 and 6. The Windows field encodes a closed vocabulary into USB keystrokes. The guest resolves installed apps, displays the plan and requires separate consent. Input is limited to 48 encoded keys. Offline only. No change to release status.
本轮改进第 5、6 项体验。Windows 输入框按限定词表转为 USB 按键，最多 48 键。来宾解析已安装应用、显示计划并单独请求授权。仅离线验证，发行状态不变。

## Reproduce / 复验

Follow [START](../distribution/preview/START.md) with a fresh volume. Run each Linux check in its own directory. On Windows run the last command from the extracted bundle.
按启动指南使用新卷，Linux 两项检查分别使用独立目录。最后一行在 Windows 解包目录执行。

```sh
bash distribution/preview/build.sh "$out"
python3 -IB distribution/preview/seat_check.py "$out/bundle" "$out/zh" --chinese
python3 -IB distribution/preview/seat_check.py "$out/bundle" "$out/en"
python -IB sdk/view450.py --distribution PAOS-Lab --check
```

English and Chinese QEMU checks passed with one report per app, cancellation and post-task denial. Windows Tk passed 40 frames with automated field entry. Manual IME composition, physical boot and public distribution remain unverified.
中英文仿真通过，覆盖取消、每款应用各一份报告和任务后拒绝。Windows Tk 自动填入文本，40 帧通过。未人工验证输入法组词、实机启动或公开发行。
