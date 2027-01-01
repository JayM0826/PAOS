"""Two-boot offline SDK and guest mission check. / 双启动离线 SDK 与来宾任务联验。
Only reviewed private bundles. No live model or network. / 仅用经审阅的私有包，不调用线上模型。
"""
import argparse
import json
from pathlib import Path
import shlex
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from accept import MONITOR, digest, metrics, require
from joint import validate


PROCESS = "org.example.process"
GOAL = "查看进程数量和可用内存"
SAMPLE = "How much memory is available?"


def run(ctrl, command):
    reply = ctrl.execute(command)
    require(reply["ok"], "unexpected rejection of " + command.split()[0])
    return reply["data"]


def blocked(ctrl, command):
    require(ctrl.execute(command)["ok"] is False, "expected rejection of " + command.split()[0])


def step(ctrl, expected):
    number = run(ctrl, "next")
    require(type(number) is int and number > 0, "invalid task number")
    # Never repeat dispatch after an uncertain reply. / 不重试结果不明的派发。
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        task = run(ctrl, f"task {number}")
        require(task["id"] == expected["id"] and task["pin"] == expected["pin"]
                and task["n"] == number and task["actor"] == "ai", "wrong task binding")
        if task["status"] == "done":
            require(task["bytes"] > 0, "empty snapshot")
            return number
        require(task["status"] == "running", "delegated task failed")
        time.sleep(0.1)
    raise TimeoutError("task did not finish")


def exercise(bundle, session):
    sys.path.insert(0, str(bundle / "sdk"))
    from controller import Controller
    from live import Console

    session.mkdir(mode=0o700)
    catalog = []
    choices = []

    def fixture(goal, caps):
        require(goal == SAMPLE and caps == ("process.read", "resources.read"), "unexpected request")
        choices.append(goal)
        return ["resources.read"]

    with Console(bundle, session) as vm:
        ctrl = Controller(vm)
        require(run(ctrl, "tools") == [], "expected clean install")
        for name, tool, cap in (("process", "probe.process", "process.read"),
                                ("monitor", "resource.monitor", "resources.read")):
            path = bundle / "examples" / (name + ".paos")
            pin = digest(path)
            run(ctrl, shlex.join(["install", str(path), pin]))
            catalog.append(dict(id="org.example." + name, tool=tool, cap=cap, pin=pin))
        require(run(ctrl, "tools") == catalog, "unexpected tools")
        require(run(ctrl, "plan " + GOAL) == catalog, "wrong bilingual plan")
        blocked(ctrl, "next")
        for app in (PROCESS, MONITOR):
            run(ctrl, f"grant {app} owner - 600")
            run(ctrl, f"grant {app} ai - 600")
        run(ctrl, "plan " + GOAL)
        run(ctrl, "abort")
        blocked(ctrl, "next")
        run(ctrl, "plan " + GOAL)
        run(ctrl, "revoke " + PROCESS + " owner")
        blocked(ctrl, "next")
        run(ctrl, "plan " + GOAL)
        blocked(ctrl, "next")
        require(run(ctrl, "tasks") == [], "unexpected execution")
        run(ctrl, "grant " + PROCESS + " owner - 600")
        run(ctrl, "grant " + PROCESS + " ai - 600")
        require(run(ctrl, "plan Count processes and show memory") == catalog, "wrong tool order")
        numbers = [step(ctrl, row) for row in catalog]
        blocked(ctrl, "next")
        # Explicit injected chooser, never a real provider. / 显式注入替身，不代表真实模型。
        ctrl = Controller(vm, choose=fixture)
        require(run(ctrl, "plan " + SAMPLE) == catalog[1:] and choices == [SAMPLE], "wrong choice")
        numbers.append(step(ctrl, catalog[1]))
        require(len(set(numbers)) == 3, "duplicate task")
        reports = {app: run(ctrl, "logs " + app) for app in (PROCESS, MONITOR)}
        require(len(reports[PROCESS]) == 1 and len(reports[MONITOR]) == 2, "wrong report count")
        validate("process", reports[PROCESS][0])
        metrics(reports[MONITOR][1], metrics(reports[MONITOR][0]))

    with Console(bundle, session) as vm:
        ctrl = Controller(vm)
        require(run(ctrl, "tools") == catalog and run(ctrl, "tasks") == [], "wrong reboot state")
        blocked(ctrl, "next")
        require(run(ctrl, "plan " + GOAL) == catalog, "catalog lost")
        blocked(ctrl, "next")
        for app in (PROCESS, MONITOR):
            blocked(ctrl, "run " + app)
            require(run(ctrl, "logs " + app) == reports[app], "history changed")
    return dict(schema="paos.dp440.mission.v1", boots=2, boot_sha256=digest(bundle / "boot.img"),
                tasks=numbers, chooser="offline fixture", reports=reports, tools=catalog)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("new_session", type=Path)
    args = parser.parse_args()
    print(json.dumps(exercise(args.bundle.resolve(strict=True), args.new_session.absolute()),
                     sort_keys=True))
