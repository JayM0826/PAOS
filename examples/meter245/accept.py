"""Exercise the public application CLI from a Linux checkout.
从 Linux 工作副本验证应用命令行接口。
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


PIN = "aeac766f337a1d57ab41f247b0eeb1d87cff9c2cd7ca4c3cf305170dc5bac635"
MANIFEST = Path(__file__).resolve().with_name("meter.json")


def invoke(command, registry, *options, denial=False):
    process = subprocess.run(
        [sys.executable, "-EsB", "-m", "distribution.unified.app_tool",
         command, registry, *options],
        stdin=subprocess.DEVNULL, capture_output=True, timeout=60,
    )
    if denial:
        if (process.returncode != 1 or process.stdout
                or process.stderr != "Application operation failed / 应用操作失败\n".encode()):
            raise RuntimeError(f"{command} expected refusal / 预期拒绝操作")
        return
    if process.returncode or process.stderr:
        raise RuntimeError(f"{command} failed / 操作失败")
    result = json.loads(process.stdout)
    if command == "run":
        if (type(result) is not dict or set(result) != {"status", "view", "value"}
                or result["status"] != "done" or result["view"] != "available_mib"
                or type(result["value"]) is not int or not 0 <= result["value"] < 10**10):
            raise RuntimeError("invalid memory reading / 内存读数无效")
    elif result != {"status": {"install": "installed", "remove": "removed"}[command]}:
        raise RuntimeError(f"{command} invalid receipt / 操作回执无效")
    print(json.dumps(result, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", required=True, help="trusted absolute paos path / 可信核心绝对路径")
    args = parser.parse_args()
    if sys.platform != "linux" or os.geteuid() == 0:
        parser.error("ordinary Linux account required / 需要 Linux 普通账户")
    if not Path(args.cli).is_absolute():
        parser.error("absolute path required / 需要绝对路径")
    raw = MANIFEST.read_bytes()
    if len(raw) != 81 or sha256(raw).hexdigest() != PIN:
        parser.error("meter.json mismatch / 清单不符")

    with TemporaryDirectory(dir="/tmp") as registry:
        invoke("install", registry, MANIFEST, "--pin", PIN)
        invoke("run", registry, "--pin", "0" * 64, "--cli", args.cli, denial=True)
        print("Wrong pin refused / 已拒绝错误摘要", flush=True)
        invoke("run", registry, "--pin", PIN, "--cli", args.cli)
        invoke("remove", registry, "--pin", PIN)
        invoke("run", registry, "--pin", PIN, "--cli", args.cli, denial=True)
        print("Run after removal refused / 已拒绝卸载后运行")


if __name__ == "__main__":
    main()
