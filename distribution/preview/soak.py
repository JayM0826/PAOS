"""Run a five-minute Full QEMU monitor check with a reviewed bundle and new private session.
用已审核的 Full 预览包和新私有会话进行五分钟 QEMU 监控测试。
Usage / 用法: python -I -B distribution/preview/soak.py BUNDLE NEW_SESSION
Keep the session private. Only aggregate results go to stdout.
请私密保存会话目录。标准输出仅含汇总结果。
"""
import argparse
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from accept import MONITOR, denied, digest, grant, metrics, ok, require


def exercise(bundle, session):
    sys.path.insert(0, str(bundle / "sdk"))
    from live import Console

    session.mkdir(mode=0o700)
    package = bundle / "examples" / "monitor.paos"
    pin = digest(package)
    started = time.monotonic()
    recent = []
    previous = None
    longest = 0.0
    with Console(bundle, session) as vm:
        require(ok(vm, "list") == [], "expected blank session")
        installed = ok(vm, "install", str(package), pin)
        require(installed["id"] == MONITOR and installed["pin"] == pin, "wrong package")
        denied(vm, "run", MONITOR)
        grant(vm, MONITOR, "-")
        start = time.monotonic()
        for index in range(101):
            # Fixed monotonic schedule. Fail on a missed interval instead of catching up.
            # 使用单调时钟，错过整段间隔即失败，不突发补跑。
            due = start + index * 3
            time.sleep(max(0, due - time.monotonic()))
            before = time.monotonic()
            require(before - due < 3, "missed sample interval")
            report = ok(vm, "run", MONITOR)
            longest = max(longest, time.monotonic() - before)
            previous = metrics(report, previous)
            recent = (recent + [report])[-8:]
            if index == 50:
                ok(vm, "revoke", MONITOR, "owner")
                denied(vm, "run", MONITOR)
                require(ok(vm, "history", MONITOR) == recent, "changed after denial")
                grant(vm, MONITOR, "-")
        duration = time.monotonic() - start
        require(ok(vm, "history", MONITOR) == recent, "wrong rolling history")

    # The last grant was active at shutdown. / 关机时最后一次授权仍有效。
    with Console(bundle, session) as vm:
        denied(vm, "run", MONITOR)
        require(ok(vm, "history", MONITOR) == recent, "lost history on reboot")
        grant(vm, MONITOR, "-")
        report = ok(vm, "run", MONITOR)
        metrics(report, previous)
        ok(vm, "revoke", MONITOR, "owner")
        denied(vm, "run", MONITOR)
        require(ok(vm, "history", MONITOR) == recent[1:] + [report], "wrong final history")

    return dict(boots=2, scheduled_runs=101, reboot_runs=1, expected_denials=4,
                sample_seconds=round(duration, 3), max_run_seconds=round(longest, 3),
                elapsed_seconds=round(time.monotonic() - started, 3),
                monitor_sha256=pin, boot_sha256=digest(bundle / "boot.img"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("session", type=Path)
    args = parser.parse_args()
    print(json.dumps(exercise(args.bundle.resolve(strict=True), args.session)))
