"""Install offline tools outside a verified Full bundle. / 从已核验的 Full 包独立安装离线工具。"""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import stat
import sys


FILES = (
    "LICENSE", "NOTICE", "THIRD-PARTY.txt",
    "sdk/README.md", "sdk/paos.py", "sdk/paos.rs", "sdk/live.py",
    "sdk/controller.py", "sdk/desktop.py", "sdk/planner.py", "sdk/pinyin.py",
    "examples/developer420/README.md",
    "examples/developer430/build.sh", "examples/developer430/main.rs",
    *(f"examples/developer420/{app}/{name}"
      for app in ("monitor", "inspector") for name in ("main.rs", "manifest.json")),
    *(f"examples/{app}.paos"
      for app in ("monitor", "inspector", "files", "process", "network", "devices", "events")),
)


def checked(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("Linked path / 路径含链接")
    return info


def directory(path):
    for part in (*reversed(path.parents), path):
        if not stat.S_ISDIR(checked(part).st_mode):
            raise ValueError("Directory required / 需要目录")
    return path.resolve(strict=True)


def read(path, limit):
    info = checked(path)
    if not (stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= limit):
        raise ValueError("Invalid SDK file / 非法工具包文件")
    return path.read_bytes()


def install(bundle, dest):
    # Use stable, trusted private directories. Verify all selected bytes before creating output.
    # 仅使用可信、私有、无并发改动的目录。先核对全部待安装内容，再创建输出。
    root = directory(bundle.absolute())
    dest = dest.absolute()
    parent = directory(dest.parent)
    if dest.name in ("", "..") or parent.is_relative_to(root):
        raise ValueError("Choose a new directory outside the bundle / 请在包外指定新目录")
    pins = {}
    for line in read(root / "SHA256SUMS", 1 << 20).decode("ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([\w.-]+(?:/[\w.-]+)*)", line)
        if not match or match[2] in pins or {".", ".."}.intersection(match[2].split("/")):
            raise ValueError("Invalid SHA256SUMS / 摘要清单异常")
        pins[match[2]] = match[1]
    payload = {}
    for name in FILES:
        path = root / name
        directory(path.parent)
        data = read(path, 16 << 20)
        if sha256(data).hexdigest() != pins.get(name):
            raise ValueError("Missing or mismatched digest / 摘要缺失或不符 " + name)
        payload[name] = data
    payload["SHA256SUMS"] = "".join(f"{pins[n]}  {n}\n" for n in sorted(FILES)).encode("ascii")

    dest.mkdir(mode=0o700)
    created = []
    try:
        for name, data in payload.items():
            path = dest / name
            folder = dest
            for part in Path(name).parts[:-1]:
                folder /= part
                if folder not in created:
                    folder.mkdir(mode=0o700)
                    created.append(folder)
            with path.open("xb") as stream:
                created.append(path)
                stream.write(data)
    except OSError:
        for path in reversed(created):
            if path.is_dir():
                path.rmdir()
            else:
                path.unlink()
        dest.rmdir()
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    try:
        install(Path(__file__).parent.parent, args.dest)
    except (ValueError, OSError) as error:
        sys.exit(f"PAOS SDK: {error}")
    print("SDK installed / 已安装", args.dest)
    print("In this directory / 进入该目录后运行")
    print("python -IB sdk/paos.py inspect examples/monitor.paos")
    print("python -IB sdk/paos.py new snapshot")
    print("python -IB sdk/paos.py build snapshot snapshot.paos")
    print("python -IB sdk/paos.py inspect snapshot.paos")
