"""Offline RAM session from a verified archive / 已核验包的离线内存桌面。"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def choose(names, requested):
    allowed = [n for n in names if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", n)
               and not n.lower().startswith("docker-desktop")]
    if requested in allowed:
        return requested
    if not requested and len(allowed) == 1:
        return allowed[0]
    if not requested and allowed and sys.stdin.isatty():
        for i, name in enumerate(allowed, 1):
            print(i, name)
        answer = input("Select WSL number / 选择发行版编号 > ")
        if answer in map(str, range(1, len(allowed) + 1)):
            return allowed[int(answer) - 1]
    raise ValueError("Select a prepared WSL with --distribution NAME / 请指定已准备的 WSL 发行版")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--distribution")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    flags = ["--check"] if args.check else []
    if sys.version_info < (3, 11):
        raise ValueError("Python 3.11+ required")
    if os.name == "nt":
        import tkinter  # noqa: F401
        wsl = str(Path(os.environ["SystemRoot"]) / "System32/wsl.exe")
        raw = subprocess.check_output([wsl, "--list", "--quiet"], timeout=30)
        name = choose(raw.decode("utf-16le").lstrip("\ufeff").splitlines(), args.distribution)
        print("WSL:", name, flush=True)
        subprocess.run([wsl, "-d", name, "--exec", "python3", "-IB", "sdk/doctor.py", "."],
                       cwd=root, check=True, timeout=120)
        return subprocess.call([sys.executable, "-IB", "sdk/view450.py", "--distribution", name,
                                *flags], cwd=root)
    if not sys.platform.startswith("linux") or args.distribution:
        raise ValueError("Use Linux or Windows with WSL / 仅支持 Linux 或 Windows + WSL")
    subprocess.run([sys.executable, "-IB", "sdk/doctor.py", ".", *([] if flags else ["--gui"])],
                   cwd=root, check=True)
    with tempfile.TemporaryDirectory(prefix="paos-ram-") as tmp:
        return subprocess.call([sys.executable, "-IB", "sdk/native_vm.py", ".", tmp, *flags], cwd=root)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ImportError, EOFError, OSError, ValueError, subprocess.SubprocessError) as error:
        print("Launch failed / 启动失败 · CLEAN.md", error, file=sys.stderr)
        sys.exit(1)
