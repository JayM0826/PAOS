"""Recover PAOS development context. Never start a batch. / 恢复上下文，不启动批次。"""
import sys

if sys.version_info < (3, 11):
    sys.exit("Python 3.11+ required / 需要 Python 3.11 以上")

import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import batch_brief
import takeover_ci
import takeover_env as setup
import verify_handover


def git(*args):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
    return subprocess.run(["git", "--no-pager", "-c", "core.fsmonitor=false",
                           "-c", "core.untrackedCache=false", *args], cwd=ROOT, env=env,
                          capture_output=True, check=True, stdin=subprocess.DEVNULL,
                          timeout=30).stdout.decode("utf-8", "replace").rstrip("\n")


def snapshot():
    if any(k in os.environ for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")):
        raise ValueError
    if Path(git("rev-parse", "--show-toplevel")).resolve() != ROOT:
        raise ValueError
    head = git("rev-parse", "HEAD")
    if not re.fullmatch("[a-f0-9]{40}", head):
        raise ValueError
    if git("status", "--porcelain", "--untracked-files=all", "--ignore-submodules=all"):
        raise ValueError
    return head


def checkpoint(head, brief):
    if git("rev-parse", "--abbrev-ref", "HEAD") != "main":
        raise ValueError
    base = brief["baseline"]
    git("merge-base", "--is-ancestor", base, head)
    paths = git("diff", "--name-only", "-z", "--no-ext-diff", "--no-renames", base, head)
    if set(paths.split("\0")) - batch_brief.RECORDS - {""}:
        raise ValueError
    if batch_brief.parse_brief(git("show", head + ":management/HANDOVER.md")) != brief:
        raise ValueError


def memory():
    try:
        if os.name == "nt":
            import ctypes
            raw = (ctypes.c_uint64 * 8)()
            raw[0] = ctypes.sizeof(raw)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(raw)):
                return raw[2] // 2**20
        else:
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except (OSError, AttributeError, ValueError, IndexError):
        pass
    return None


def resources():
    cpus = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1
    ram = memory()
    return dict(system=platform.system(), arch=platform.machine(), python=platform.python_version(),
                cpu=cpus, available_MiB=ram, checkout_free_MiB=shutil.disk_usage(ROOT).free // 2**20,
                home_free_MiB=shutil.disk_usage(Path.home()).free // 2**20,
                build_jobs=max(1, min(8, cpus, (ram or 1024) // 1024)),
                git_found=bool(shutil.which("git")), wsl_launcher=bool(shutil.which("wsl.exe")),
                kvm_access=os.access("/dev/kvm", os.R_OK | os.W_OK) if sys.platform == "linux" else None,
                lab_missing=[cmd for cmd in setup.LAB_TOOLS if not shutil.which(cmd)]
                + ([] if setup.OVMF.is_file() else ["OVMF_CODE_4M.fd"]))


def flags(argv):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--json", action="store_true", help="Structured report / 结构化报告")
    parser.add_argument("--check-main", action="store_true", help="Check public main and CI / 联网核验主线和 CI")
    parser.add_argument("--init", action="store_true", help="Create/reuse private venv / 初始化独立环境")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--install", action="store_true", help="Install wheels from PyPI / 联网安装 Python 依赖")
    source.add_argument("--wheels", metavar="DIR", help="Use absolute offline wheel directory / 离线包绝对路径")
    parser.add_argument("--verify", action="store_true", help="Run portable checks / 运行跨平台检查")
    parser.add_argument("--lab", action="store_true", help="Prepare Linux lab and build Core / 准备 Linux 台架并构建")
    parser.add_argument("--fetch", action="store_true", help="Allow Rust toolchain and crate downloads / 允许 Rust 下载")
    args = parser.parse_args(argv)
    if args.fetch and not args.lab:
        parser.error("--fetch requires --lab")
    if args.install or args.wheels is not None or args.lab:
        args.init = True
    return args


def main(argv=None):
    args = flags(argv)
    report = dict(schema="paos.takeover.1", launch_authorized=False, remote="unchecked",
                  environment="unchecked", lab="unchecked", checks=[],
                  guide="management/TAKEOVER.md", cwd_policy="trusted checkout / 可信检出")
    stage = "resources"
    try:
        report["resources"] = resources()
        stage = "clean_checkout"
        report["head"] = head = snapshot()
        stage = "handover"
        verify_handover.verify(ROOT)
        brief = batch_brief.parse_brief((ROOT / "management/HANDOVER.md").read_text(encoding="utf-8"))
        report["brief"] = brief
        report["read_first"] = ["AGENTS.md", "VISION.md", "management/CURRENT.md", "management/HANDOVER.md",
                                "management/MODULES.md", "management/BATCHES.md", "management/QA.md", "PROGRESS.md"]
        channel = tomllib.loads((ROOT / "rust-toolchain.toml").read_text(encoding="utf-8"))["toolchain"]["channel"]
        if not re.fullmatch(r"\d+\.\d+\.\d+", channel):
            raise ValueError
        report["rust_required"] = channel
        report["main_branch"] = git("rev-parse", "--abbrev-ref", "HEAD") == "main"
        if args.check_main:
            stage = "checkpoint"
            checkpoint(head, brief)
            stage = "github_main_ci"
            report["ci_run"] = takeover_ci.verify(head)
            checkpoint(head, brief)
            if snapshot() != head:
                raise ValueError
            report["remote"] = "matched"
        exe = Path(sys.executable)
        if args.init:
            stage = "private_venv"
            dest = setup.location(ROOT)
            exe = setup.environment(ROOT, dest)
            report["environment"] = "venv"
            report["home_relative_venv"] = dest.relative_to(Path.home().resolve()).as_posix()
            if args.install or args.wheels is not None:
                stage = "python_dependencies"
                setup.install(exe, ROOT, args.wheels)
                report["environment"] = "installed"
        if args.verify:
            for script in ("tools/verify_handover.py", "tools/verify_layout.py", "tools/verify_bilingual.py",
                           "tools/verify_pilot.py", "tools/verify_core_headless.py", "spec/validate.py"):
                stage = script
                setup.run(exe, "-B", script, cwd=ROOT)
                report["checks"].append(script)
            stage = "sdk"
            setup.run(exe, "-I", "-B", "-m", "unittest", "discover", "-s", "sdk/python",
                      "-p", "test_paos_sdk.py", cwd=ROOT)
            report["checks"].append(stage)
        if args.lab:
            stage = "linux_lab"
            setup.lab(ROOT, exe, channel, report["resources"]["build_jobs"], args.fetch)
            report["lab"] = "core_sdk_passed_no_vm"
        stage = "checkout_changed"
        if snapshot() != head:
            raise ValueError
        if args.check_main:
            checkpoint(head, brief)
        report["result"] = "requested_checks_passed"
    except setup.LabError as exc:
        report.update(result="blocked", failed_stage=str(exc))
    except (Exception, SystemExit):
        # Only bounded stage names reach the report. Never copy remote errors or credentials.
        # 仅输出检查点，不回显远端报错或凭据。
        if stage == "checkout_changed":
            report.pop("brief", None)
        report.update(result="blocked", failed_stage=stage)
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        print("PAOS · Context only, no batch started / 仅恢复上下文，未启动批次")
        for key, value in report.items():
            print(key, json.dumps(value, ensure_ascii=False))
        if report["result"] == "blocked":
            print("See failed_stage in management/TAKEOVER.md / 请按接管指南排查失败阶段")
    return int(report["result"] == "blocked")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
