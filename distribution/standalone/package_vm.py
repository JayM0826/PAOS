"""Replay independently built SDK packages across two offline Full USB boots.
独立构建 SDK 测试包，在两次离线 Full USB 启动中核对运行与升级。
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from distribution.constellation.machines import require
from . import agent_vm, core_vm


_SDK = Path(__file__).resolve().parents[2] / "sdk/apps/paos_app.py"
_SPECS = (
    ("org.demo.double", 1, "file.inspect", "value 2 *"),
    ("org.demo.next", 1, "file.inspect", "value 1 +"),
    ("org.demo.raw", 1, "file.inspect", None),
    ("org.demo.double", 2, "file.inspect", "value 3 *"),
    ("org.demo.double", 3, "memory.read", "value 3 *"),
)
# The builder sees the copied SDK and standard library only.
# 构建器的模块搜索路径中仅保留标准库，独立加载 SDK 副本。
_BUILD = """
import hashlib, json, runpy, sys
sdk = runpy.run_path("paos_app.py")
raw = sdk["build"](*json.loads(sys.argv[1]))
pin = hashlib.sha256(raw).hexdigest()
print(json.dumps([raw.decode("ascii"), sdk["serial"](raw, pin)]))
"""


@dataclass(frozen=True)
class Fixture:
    info: dict
    raw: str
    commands: list

    def entry(self, removed):
        return dict(version=self.info["version"], cap=self.info["cap"],
                    pin=None if removed else self.info["pin"], raw=None if removed else self.raw)


def _build(source, spec):
    with TemporaryDirectory(dir="/tmp") as directory:
        (Path(directory) / "paos_app.py").write_bytes(source)
        result = subprocess.run([sys.executable, "-IBS", "-c", _BUILD, json.dumps(spec)],
                                cwd=directory, env={"PATH": os.defpath, "LC_ALL": "C"},
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=15)
    require(result.returncode == 0 and len(result.stdout) <= 8192, "isolated SDK build failed")
    raw, commands = json.loads(result.stdout)
    require(type(raw) is str and raw.isascii() and 0 < len(raw) <= 1280, "invalid SDK package")
    pin = sha256(raw.encode("ascii")).hexdigest()
    require(type(commands) is list and len(commands) >= 3
            and commands[0] == "pkg begin " + pin and commands[-1] == "pkg commit"
            and all(type(cmd) is str and re.fullmatch(r"pkg chunk (?:[a-f0-9]{2}){1,48}", cmd)
                    for cmd in commands[1:-1])
            and "".join(cmd[10:] for cmd in commands[1:-1]) == raw.encode("ascii").hex(),
            "unexpected SDK transfer")
    app, version, cap, program = spec
    return Fixture(dict(id=app, version=version, cap=cap, pin=pin,
                        kind="wasm" if program else "declarative"), raw, commands)


def _exercise(process, deadline, fixtures, previous):
    double, plus, raw, upgrade, escalation = fixtures
    history = [] if previous is None else list(previous)
    commands = []

    def ask(text, expected=None, *, denied=False):
        reply = agent_vm._request(process, deadline, text)
        wanted = agent_vm._DENIED if denied else dict(ok=True, data=expected)
        require(agent_vm._equal(reply, wanted), f"unexpected package reply at command {len(commands)+1}")
        commands.append("pkg chunk" if text.startswith("pkg chunk ") else text)

    def publish(pkg, *, denied=False):
        for line in pkg.commands[:-1]:
            ask(line, True)
        ask(pkg.commands[-1], pkg.info, denied=denied)

    def execute(pkg, value):
        info = pkg.info
        receipt = dict(n=len(history)+1, id=info["id"], version=info["version"], pin=info["pin"],
                       cap="file.inspect", name="note", revision=1, status="done", reading=5, result=value)
        ask(f"pkg run {info['id']} {info['pin']} note", receipt)
        history.append(receipt)

    def remove(pkg):
        ask(f"pkg remove {pkg.info['id']} {pkg.info['pin']}", True)

    if previous is None:
        ask("file put note hello", dict(name="note", version=1))
        ask("pkg list", [])
        ask("pkg history", [])
        for pkg in (double, plus, raw):
            publish(pkg)
        ask("pkg list", [double.info, plus.info, raw.info])
        ask(f"pkg run org.demo.double {plus.info['pin']} note", denied=True)
        ask("pkg history", [])
        execute(double, 10)
        execute(plus, 6)
        execute(raw, 5)
        remove(raw)
        ask("pkg list", [double.info, plus.info])
    else:
        ask("pkg list", [double.info, plus.info])
        ask("pkg history", history)
        execute(double, 10)
        execute(plus, 6)
        publish(upgrade)
        ask(f"pkg run org.demo.double {double.info['pin']} note", denied=True)
        publish(escalation, denied=True)
        ask("pkg list", [upgrade.info, plus.info])
        execute(upgrade, 15)
        remove(upgrade)
        remove(plus)
        ask("pkg list", [])
        ask(f"pkg run org.demo.double {upgrade.info['pin']} note", denied=True)
    ask("pkg history", history)
    ask("pkg history 1", history[0])
    ask("file list", ["note"])
    ask("task list", [])
    ask("quit", dict(quit=True))
    require(agent_vm._line(process, deadline) == b"PAOS EXIT agent 0", "missing console exit")
    return dict(commands=commands, history=history, tasks=[], restored=previous is not None)


def _verify(saved, boot, fixtures):
    double, plus, raw, upgrade, _ = fixtures
    restored = boot["restored"]
    registry = {pkg.info["id"]: pkg.entry(restored or pkg is raw)
                for pkg in (upgrade if restored else double, plus, raw)}
    checksums = [sha256(json.dumps(row, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
                 for row in boot["history"]]
    require(saved.get("schema") == "domain.1"
            and agent_vm._equal(saved["base"]["files"], {"note": dict(text="hello", version=1)})
            and agent_vm._equal(saved.get("packages"), dict(registry=registry, history=boot["history"], checksums=checksums)),
            "package journal mismatch")
    return boot["history"]


def run(image, sha, evidence):
    fixtures = []

    def launch(fd, disk, folder, previous):
        if previous is None:
            source = _SDK.read_bytes()
            for spec in _SPECS:
                fixture = _build(source, spec)
                fixtures.append(fixture)
                with (folder / f"{spec[0]}-v{spec[1]}.json").open("xb") as output:
                    output.write(fixture.raw.encode("ascii"))
        return agent_vm._launch(fd, disk, folder,
                                lambda vm, end: _exercise(vm.process, end, fixtures, previous))

    return agent_vm._sessions(image, sha, evidence, launch, "paos.standalone.package_vm.v1",
                              lambda saved, boot: _verify(saved, boot, fixtures))


def main(argv=None):
    parser = core_vm._Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("image", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--sha256", required=True, action="append")
    args = parser.parse_args(argv)
    sha, = args.sha256
    print(json.dumps(run(args.image.absolute(), sha, args.evidence.absolute()), sort_keys=True))


if __name__ == "__main__":
    main()
