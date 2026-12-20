"""Package trusted Debian Python and guest modules. / 打包受信任的 Debian Python 与来宾模块。"""

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


GUEST = ("runtime", "service", "discovery", "trust", "jobs", "panel")
EXTENSIONS = ("_ssl", "_hashlib", "_queue", "_contextvars", "_ctypes",
              "_decimal", "_bz2", "_lzma", "mmap", "termios", "resource")


def install(source, dest, mode=0o644):
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, dest)
    dest.chmod(mode)


def dependencies(binary):
    # Only query executables in the approved build system. Never inspect user files with ldd.
    # 仅对构建环境中的可信工具运行 ldd。
    for line in subprocess.check_output(["ldd", binary], text=True).splitlines():
        if "not found" in line:
            raise ValueError(f"unresolved dependency of {binary}")
        name = line.split("=>")[-1].split()[0]
        if name.startswith("linux-vdso.") or line.strip() == "statically linked":
            continue
        if not re.fullmatch(r"/(?:usr/)?lib(?:64)?/[a-zA-Z0-9_+./-]+", name) or ".." in name:
            raise ValueError("unexpected runtime dependency")
        yield Path(name)


def package(root):
    if (os.geteuid() == 0 or not root.is_absolute() or root.resolve(strict=True) != root
            or not (root / "busybox").is_file() or (root / "usr").exists()
            or (root / "fabric").exists()):
        raise ValueError("expected a private PC staging directory")
    if sys.version_info[:2] != (3, 13) or sys.executable != "/usr/bin/python3":
        raise ValueError("expected Debian Python 3.13")
    library = Path("/usr/lib/python3.13")
    executables = [Path("/usr/bin/python3"), Path("/usr/bin/setpriv")]
    for item in sorted(library.rglob("*.py")):
        if item.is_symlink() or {"test", "tests", "unittest", "venv", "dist-packages"} & set(item.parts):
            continue
        install(item, root / item.relative_to("/"))
    for stem in EXTENSIONS:
        ext, = (library / "lib-dynload").glob(stem + ".cpython-313-*.so")
        executables.append(ext)
    libs = set()
    for file in executables:
        install(file, root / file.relative_to("/"), 0o700 if file.name == "setpriv" else 0o755)
        libs.update(dependencies(file))
    for lib in sorted(libs):
        install(lib, root / lib.relative_to("/"), 0o755)

    guest_code(Path(__file__).parent, root / "fabric")


def guest_code(base, dest):
    # Allowlist guest code. Never copy enrollment inputs, tests or host runners.
    # 仅复制来宾代码，排除登记材料、测试与宿主工具。
    for name in GUEST:
        source = base / (name + ".py")
        if source.is_symlink() or not source.is_file():
            raise ValueError(f"missing guest module {name}")
        install(source, dest / source.name)


if __name__ == "__main__":
    package(Path(sys.argv[1]))
