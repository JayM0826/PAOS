"""Private development environments / 独立研发环境。"""
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import sys

LAB_TOOLS = ("cargo rustc cc clang ld.lld openssl mcopy mkfs.fat sgdisk grub-mkstandalone "
             "flock qemu-system-x86_64 qemu-system-arm qemu-img cpio zstd").split()
OVMF = Path("/usr/share/OVMF/OVMF_CODE_4M.fd")


def private(folder, root):
    if folder.resolve() != folder or folder.is_relative_to(root):
        raise ValueError
    folder.mkdir(mode=0o700, exist_ok=True)
    item = folder.lstat()
    if (not stat.S_ISDIR(item.st_mode) or folder.resolve() != folder
            or os.name != "nt" and (item.st_uid != os.getuid() or item.st_mode & 0o077)):
        raise ValueError


def run(*cmd, cwd, timeout=120, extra=None):
    env = dict(os.environ, PYTHONUTF8="1", PIP_CONFIG_FILE=os.devnull)
    env.update(extra or {})
    return subprocess.run(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=timeout, check=True).stdout.decode("utf-8", "replace").strip()


def location(root):
    key = hashlib.sha256(os.fsencode(root)).hexdigest()[:16]
    return Path.home().resolve() / ".paos-dev" / key


def fingerprint(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def environment(root, dest):
    private(dest.parent, root)
    fresh = not dest.exists()
    private(dest, root)
    marker = dest / "paos-managed.json"
    exe = dest / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if fresh:
        run(sys.executable, "-I", "-B", "-m", "venv", "--copies", dest, cwd=root)
    files = (exe, dest / "pyvenv.cfg")
    if any(p.resolve() != p or not p.is_file() for p in files):
        raise ValueError
    signature = [str(root), sys.version, *map(fingerprint, files)]
    if fresh:
        with marker.open("x", encoding="utf-8") as f:
            json.dump(signature, f)
    if marker.resolve() != marker or json.loads(marker.read_text(encoding="utf-8")) != signature:
        raise ValueError
    return exe


def install(exe, root, wheels):
    source = ["--index-url", "https://pypi.org/simple"]
    if wheels is not None:
        path = Path(wheels)
        if (str(wheels).replace("\\", "/").startswith("//") or not path.is_absolute()
                or not path.is_dir()):
            raise ValueError
        # Do not follow direct URLs in wheel metadata. / 不解析包内的直接下载链接。
        source = ["--no-index", "--no-deps", "--find-links", str(path),
                  "attrs", "jsonschema-specifications", "referencing", "rpds-py"]
        if sys.version_info < (3, 13):
            source.append("typing-extensions")
    installer = [exe, "-I", "-B", "-m", "pip"]
    if os.name == "nt" and wheels is None:
        # Older ensurepip bundles lack Windows trust-store support. Use the
        # host pip only as installer, retaining the private interpreter target.
        # 如系统 pip 已支持系统证书，则显式指定独立环境为安装目标。
        try:
            version = run(sys.executable, "-I", "-B", "-c",
                          "from importlib.metadata import version; print(version('pip'))", cwd=root)
            if tuple(map(int, version.split(".")[:2])) >= (24, 2):
                installer = [sys.executable, "-I", "-B", "-m", "pip", "--python", exe]
        except (ValueError, subprocess.SubprocessError):
            pass
    run(*installer, "--isolated", "--disable-pip-version-check",
        "install", "--no-input", "--only-binary=:all:", *source,
        "jsonschema>=4.22,<5", "Pillow>=10", cwd=root, timeout=300)
    run(exe, "-I", "-B", "-m", "pip", "--isolated", "check", cwd=root)


class LabError(Exception):
    """Fixed diagnostic names only. / 仅用固定检查点名称。"""


def lab(root, exe, channel, jobs, fetch):
    if sys.platform != "linux" or os.getuid() == 0 or platform.machine() != "x86_64":
        raise LabError("native_linux_x86_64_nonroot")
    lab_dir = Path.home().resolve() / "qa-lab"
    for path in (lab_dir, lab_dir / "runs"):
        private(path, root)
    for path in (lab_dir, root):
        if run("stat", "-f", "-c", "%T", path, cwd=root) not in {"ext2/ext3", "btrfs", "xfs"}:
            raise LabError("native_filesystem")
    if shutil.disk_usage(lab_dir).free < 3 * 1024**3:
        raise LabError("lab_free_space")
    if not OVMF.is_file() or any(not shutil.which(tool) for tool in LAB_TOOLS):
        raise LabError("lab_tools")
    run(exe, "-I", "-B", "-c", "from PIL import Image", cwd=root)
    # A rustup proxy may download a missing toolchain. Select an installed one
    # explicitly unless provisioning was requested. / 默认只用已安装工具链。
    extra = {"CARGO_TARGET_DIR": str(location(root) / "target"), "CARGO_BUILD_JOBS": str(jobs),
             "RUSTUP_TOOLCHAIN": channel, "RUSTUP_AUTO_INSTALL": "0"}
    if shutil.which("rustup"):
        if fetch:
            run("rustup", "toolchain", "install", channel, "--profile", "minimal",
                "--component", "rustfmt,clippy", cwd=root, timeout=600)
        run("rustup", "which", "--toolchain", channel, "rustc", cwd=root)
    if run("rustc", "-V", cwd=root, extra=extra).split()[1] != channel:
        raise ValueError
    if fetch:
        run("cargo", "fetch", "--locked", cwd=root, timeout=600, extra=extra)
    private(Path(extra["CARGO_TARGET_DIR"]), root)
    try:
        run("cargo", "build", "--workspace", "--frozen", cwd=root, extra=extra, timeout=900)
    except subprocess.SubprocessError:
        raise LabError("cargo_frozen_build") from None
    cli = Path(extra["CARGO_TARGET_DIR"]) / "debug/paos"
    if not cli.is_file():
        raise ValueError
    run(exe, "-I", "-B", "-m", "unittest", "discover", "-s", "sdk/python",
        cwd=root, extra={"PAOS_CORE_CLI": str(cli)}, timeout=180)
    return cli
