"""Offline Full bundle preflight. / Full 启动包离线环境自检。"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile


_REQUIRED = {"boot.img", "blank.img", "OVMF_CODE_4M.fd", "OVMF_VARS_4M.fd",
             "sdk/paos.py", "sdk/paos.rs", "sdk/native_vm.py", "sdk/doctor.py",
             "sdk/live.py", "examples/monitor.paos"}


def regular(path):
    info = path.lstat()
    if not (stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size > 0):
        raise ValueError("Expected a nonempty unlinked file / 需要非空普通文件")
    return info.st_size


def verify(root):
    root = root.resolve(strict=True)
    manifest = root / "SHA256SUMS"
    if regular(manifest) > 1 << 20:
        raise ValueError("Oversized SHA256SUMS / 摘要清单过大")
    listed = set()
    for line in manifest.read_text("ascii").splitlines():
        entry = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*)", line)
        if not entry:
            raise ValueError("Invalid SHA256SUMS / 摘要清单格式错误")
        digest, name = entry.groups()
        if (name in listed or name == "SHA256SUMS" or {".", ".."}.intersection(name.split("/"))):
            raise ValueError("Unsafe or duplicate path / 不安全或重复的路径")
        listed.add(name)
        path = root / name
        if path.resolve(strict=True) != path:
            raise ValueError("Linked path / 路径包含链接")
        regular(path)
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError("Checksum mismatch / 校验失败 " + name)
    if not _REQUIRED <= listed or ("sdk/view450.py" in listed and "sdk/pinyin.py" not in listed):
        raise ValueError("Incomplete bundle / 启动包不完整")
    # Check unlisted SDK imports even when the boot image matches.
    # 即使镜像校验通过，SDK 中也不能混入未登记的模块。
    for path in (root / "sdk").iterdir():
        if path.relative_to(root).as_posix() not in listed:
            raise ValueError("Unexpected SDK entry / SDK 含未登记内容，请重新解包")
    return len(listed)


def probe(argv, hint, source=""):
    try:
        result = subprocess.run(argv, input=source, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, env=dict(os.environ, LC_ALL="C",
                                                                    RUSTUP_AUTO_INSTALL="0"),
                                timeout=20, check=True)
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError(hint) from error
    return result.stdout


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--gui", action="store_true", help="Require a graphical QEMU backend / 检查图形后端")
    parser.add_argument("--build", action="store_true", help="Compile a tiny Wasm module / 编译最小模块")
    parser.add_argument("--sysroot", type=Path)
    parser.add_argument("--linker", type=Path)
    args = parser.parse_args(argv)
    if (args.sysroot or args.linker) and not args.build:
        parser.error("--sysroot and --linker require --build")
    if not sys.platform.startswith("linux") or sys.version_info < (3, 11) or os.geteuid() == 0:
        print("Use Linux or WSL, Python 3.11+, non-root / 请在 Linux 或 WSL 使用普通账号和 Python 3.11+")
        return 1
    try:
        print("Verified files / 已校验文件", verify(args.bundle))
        qemu = "qemu-system-x86_64"
        hint = "Need qemu-system-x86_64 on PATH / 缺少 QEMU，请检查 qemu-system-x86 包"
        version = probe([qemu, "--version"], hint)
        if not version.startswith("QEMU emulator version "):
            raise ValueError(hint)
        print(version.splitlines()[0])
        if args.gui:
            backends = probe([qemu, "-display", "help"], hint)
            if not {"gtk", "sdl"}.intersection(backends.splitlines()) or not (
                    os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY")):
                raise ValueError("Need GTK/SDL and a display. Try --check instead / 需图形后端与显示服务，可改用 --check")
        if args.build:
            hint = ("Check rustc, wasm32-unknown-unknown standard library and linker / "
                    "请检查 Rust 编译器、Wasm 标准库和链接器")
            with tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp) / "hello.wasm"
                flags = ["rustc", "--edition=2021", "--target", "wasm32-unknown-unknown",
                         "--crate-type=cdylib", "-C", "panic=abort", "-o", str(output)]
                if args.sysroot:
                    flags += ["--sysroot", str(args.sysroot.resolve(strict=True))]
                if args.linker:
                    flags += ["-C", "linker=" + str(args.linker.resolve(strict=True))]
                probe(flags + ["-"], hint, '#[no_mangle] pub extern "C" fn answer() -> i32 { 42 }')
                if not output.is_file() or output.read_bytes()[:4] != b"\0asm":
                    raise ValueError(hint)
    except (OSError, ValueError, RuntimeError) as error:
        print("FAIL / 未通过", error)
        return 1
    print("PASS preflight only. Run native_vm.py --check next. / 自检通过，仍需启动验证。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
