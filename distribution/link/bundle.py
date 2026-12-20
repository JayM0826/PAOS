"""Build public, keyless lab inputs and private per-boot initramfs archives.
构建无密钥实验输入，按次生成临时私有启动文件。
"""
import gzip
import hashlib
import os
from pathlib import Path
import stat
import subprocess
from concurrent.futures import ThreadPoolExecutor

from . import identity

HERE = Path(__file__).resolve().parent
FILES = {"bzImage": 64, "Image": 128, "micro.elf": 1, "full.init": 32, "edge.init": 32}
ROLES = {"full": "x86_64-linux-gnu", "edge": "aarch64-linux-gnu"}


def check(ok):
    if not ok:
        raise ValueError("invalid link bundle")


def file(path, limit):
    info = path.lstat()
    check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= limit)
    data = path.read_bytes()
    check(len(data) == info.st_size)
    return data


def manifest(folder):
    # Fixed allowlist. Never include a provisioned initramfs in a reusable bundle.
    # 仅允许固定文件，排除已注入凭据的启动镜像。
    return b"".join((hashlib.sha256(file(folder / name, mib << 20)).hexdigest()
                     + "  " + name + "\n").encode("ascii") for name, mib in FILES.items())


def stage(folder, digest, dest):
    """Snapshot before checking. Only use verified private copies in QEMU."""
    check(folder.is_absolute() and folder.resolve(strict=True) == folder)
    check({p.name for p in folder.iterdir()} == set(FILES) | {"SHA256SUMS"})
    raw = file(folder / "SHA256SUMS", 1024)
    check(hashlib.sha256(raw).hexdigest() == digest)
    dest.mkdir(mode=0o700)
    for name, mib in FILES.items():
        (dest / name).write_bytes(file(folder / name, mib << 20))
    check(manifest(dest) == raw)


def _compile(role, folder):
    target = ROLES[role]
    prefix = Path(os.environ["PAOS_OPENSSL"])
    check(prefix.is_absolute())
    lib = prefix / "lib" / target
    include = prefix / "include"
    init = folder / (role + ".init")
    subprocess.run([target + "-gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                    f"-ffile-prefix-map={HERE}=distribution/link",
                    "-fstack-protector-strong", "-D_FORTIFY_SOURCE=2", "-static", "-s",
                    "-I", include / target, "-I", include, "-I", HERE / "tls",
                    HERE / "guest/init.c", HERE / "tls/tls.c",
                    lib / "libssl.a", lib / "libcrypto.a",
                    lib / "libz.a", lib / "libzstd.a", "-ldl", "-pthread", "-o", init],
                   check=True, timeout=180)
    check(os.fsencode(HERE) + b"/" not in init.read_bytes())
    check(b"INTERP" not in subprocess.check_output(["readelf", "-l", init], timeout=10))


def build(kernels, folder):
    # Reject paths that would pollute an enrolled domain or a credential export.
    folder = identity._entry(folder)
    inputs = {name: file(kernels / name, FILES[name] << 20) for name in ("bzImage", "Image")}
    folder.mkdir(mode=0o700)
    for name, data in inputs.items():
        (folder / name).write_bytes(data)
    subprocess.run(["bash", HERE.parent / "triad/micro/build.sh", folder],
                   check=True, timeout=60)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda role: _compile(role, folder), ROLES))
    check({p.name for p in folder.iterdir()} == set(FILES))
    raw = manifest(folder)
    (folder / "SHA256SUMS").write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def _entry(stream, ino, name, mode, data=b""):
    # The unprivileged network process can read only its own role's directory.
    uid = 65534 if name.split("/")[0] == "identity" else 0
    path = name.encode("ascii") + b"\0"
    fields = (ino, mode, uid, uid, 1, 0, len(data), 0, 0, 0, 0, len(path), 0)
    header = b"070701" + b"".join(b"%08x" % n for n in fields) + path
    stream.write(header + bytes(-len(header) % 4))
    stream.write(data)
    stream.write(bytes(-len(data) % 4))


def image(folder, root, role, dest):
    check(role in ROLES)
    secrets = dest / role
    identity.export(root, role, secrets)
    expected = {"cert.pem", "key.pem", "ca.pem", "peer.sha256"}
    check({p.name for p in secrets.iterdir()} == expected)
    archive = dest / (role + ".gz")
    with archive.open("xb") as raw:
        os.fchmod(raw.fileno(), 0o600)
        with gzip.GzipFile(filename="", mode="wb", compresslevel=2, fileobj=raw, mtime=0) as gz:
            for ino, name in enumerate(("dev", "sys", "proc", "tmp"), 1):
                _entry(gz, ino, name, stat.S_IFDIR | 0o755)
            _entry(gz, 5, "init", stat.S_IFREG | 0o755, file(folder / (role + ".init"), 32 << 20))
            _entry(gz, 6, "identity", stat.S_IFDIR | 0o700)
            for ino, name in enumerate(sorted(expected), 7):
                _entry(gz, ino, "identity/" + name, stat.S_IFREG | 0o600, file(secrets / name, 16384))
            _entry(gz, 11, "TRAILER!!!", 0)
    return archive
