"""Offline Full desktop with an ephemeral TLS peer. No live CLI.
Full 桌面隔离仿真，使用临时 TLS 对端。命令行不提供线上入口。
"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from distribution.constellation.machines import Failure, local, require
from distribution.unified import app_manifest, pc_preflight as pc
from . import alpha_fixture, alpha_lab, core_vm, persistent, resident_vm


def _trial(image, sha, evidence, raw, pin, config, read_key, serve, *, fixture, asynchronous=False, events=False):
    require(type(config) is dict and config.keys() == {"host", "model", "pin", "ca_pem"}
            and all(type(v) is str and v.isascii() for v in config.values())
            and config["host"] == "llmapi.paratera.com" and config["model"] == "Qwen3.7-Plus"
            and re.fullmatch("[0-9a-f]{64}", config["pin"])
            and "-----BEGIN CERTIFICATE-----" in config["ca_pem"]
            and len(json.dumps(config, separators=(",", ":"))) <= 65536
            and callable(read_key) and callable(serve), "invalid operator configuration")

    if events:
        # Hold the TLS relay until the visible return to the file list.
        # 先确认返回文件列表再转发 TLS，避免依赖网络延迟或固定等待。
        from threading import Event
        gate = Event()
        forward = serve

        def serve(conn):
            require(gate.wait(10), "missing navigation")
            forward(conn)

    def launch(tls, control):
        if events:
            from . import event_vm
            return event_vm.run(image, sha, evidence, raw, pin, tls, control, release=gate.set)
        if asynchronous:
            from . import async_vm
            return async_vm.run(image, sha, evidence, raw, pin, tls, control)
        return resident_vm.run(image, sha, evidence, raw, pin, tls, control)

    # Only publish the lab receipt after both channels finish naturally.
    # 只有两个通道都自然结束才写入台架回执。
    report = alpha_lab._channels(config.copy(), read_key, serve, launch)
    receipt = report["boots"][0]["ai"][-1]
    inputs, outputs = receipt["input_tokens"], receipt["output_tokens"]
    require(receipt["status"] == "done" and receipt["denied"] is False
            and type(inputs) is int and 1 <= inputs <= 4096
            and type(outputs) is int and 1 <= outputs <= 32
            and (not fixture or (inputs, outputs) == (48, 1)), "invalid token accounting")
    name = "event_lab" if events else "async_lab" if asynchronous else "resident_lab"
    result = dict(schema=f"paos.standalone.{name}.v1", sha256=sha,
                  source="fixture" if fixture else "operator", channels_complete=True,
                  online_verified=False, input_tokens=inputs, output_tokens=outputs)
    persistent._write(evidence / "lab.json", result)
    return report


def run(image, sha, evidence, raw, pin, config, read_key, serve):
    """Trusted operator only. Callbacks must enforce deadlines and one-use authorization.
    仅供可信操作者使用。回调必须限制时长并落实一次性授权。
    """
    return _trial(image, sha, evidence, raw, pin, config, read_key, serve, fixture=False)


def _main(argv, description, *, asynchronous=False, events=False):
    parser = core_vm._Parser(description=description, allow_abbrev=False)
    parser.add_argument("image", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--app", type=Path, action="append", required=True)
    parser.add_argument("--pin", action="append", required=True)
    parser.add_argument("--sha256", action="append", required=True)
    try:
        args = parser.parse_args(argv)
        app, = args.app
        pin, = args.pin
        sha, = args.sha256
        path = app.absolute()
        require(sys.platform == "linux" and os.geteuid() != 0
                and local(path) <= app_manifest.MAX_BYTES, "ordinary local manifest required")
        raw = pc._read(path, app_manifest.MAX_BYTES)
        with alpha_fixture.fixture(document=True) as (config, token, serve):
            report = _trial(args.image.absolute(), sha, args.evidence.absolute(), raw, pin,
                            config, lambda: token, serve, fixture=True,
                            asynchronous=asynchronous, events=events)
    except (Failure, OSError, ValueError, RuntimeError, subprocess.SubprocessError,
            KeyError, IndexError, TypeError):
        print("Resident trial stopped. / 常驻服务验收已停止。", file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


def main(argv=None):
    return _main(argv, __doc__)


if __name__ == "__main__":
    sys.exit(main())
