"""Offline inventory of the three direct-boot lab images / 三来宾镜像离线清单。

python3 -B distribution/constellation/inventory.py ABS_IMAGES [--headless | --role edge|server|desktop]
Never unpack to disk or run an input. This checks the builder's layout, not
binary provenance, complete runtime dependencies or boot success.
不解包到磁盘，不执行输入。清单核验不能证明二进制来源、完整运行依赖或启动成功。
"""
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import sys
import zlib

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from distribution.pc.state_pack import LIMIT, regular, require, valid


HERE = Path(__file__).resolve().parent
TASK_CENTER = HERE.parents[1] / "applications/task-center/index.html"
HTML_MARKERS = (b"<title>PAOS Task Center</title>",
                b'<script id="paos-data" type="application/json">', b"/*__PAOS_DATA__*/")
HEADLESS = ("edge", "server")
ROLES = (*HEADLESS, "desktop")
# Pinned Debian builder and CLI. Review the inventories again on upgrades.
# 适用于锁定的构建环境及 CLI，升级依赖时须重新审核清单。
LOADER = "lib64/ld-linux-x86-64.so.2"
LIBS = ("libc.so.6", "libgcc_s.so.1", "libm.so.6")
DISPLAY = ("drm", "drm_kms_helper", "ttm", "drm_ttm_helper", "drm_vram_helper", "bochs")
OPTIONAL = {"i8042", "serio", "libps2", "atkbd", "fbcon"}


def archive(data):
    """One bounded gzip member, one canonical newc. / 限长单段 gzip 和规范 newc。"""
    stream = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        raw = stream.decompress(data, LIMIT + 1)
    except zlib.error:
        raise ValueError("invalid gzip stream") from None
    require(stream.eof and not stream.unused_data and len(raw) <= LIMIT, "invalid gzip boundary")
    entries, pos, last = {}, 0, ""
    # Mirror state_pack.write_newc, including ownership, order, links and padding.
    # 连同属主、次序、链接数和填充一起检查，拒绝覆盖或隐藏记录。
    for ino in range(1, 129):
        head = raw[pos:pos+110]
        require(re.fullmatch(rb"070701[0-9a-f]{104}", head), "bad newc header")
        fields = [int(head[i:i+8], 16) for i in range(6, 110, 8)]
        mode, size, length = fields[1], fields[6], fields[11]
        require(fields == [ino, mode, 0, 0, 1, 0, size, 0, 0, 0, 0, length, 0], "bad newc metadata")
        pos += 110
        require(1 < length <= 512 and raw[pos+length-1:pos+length] == b"\0", "bad newc name")
        name = raw[pos:pos+length-1].decode("ascii")
        start = (pos + length + 3) & ~3
        end = (start + size + 3) & ~3
        require(end <= len(raw) and not any(raw[pos+length:start]) and not any(raw[start+size:end]),
                "invalid body or padding")
        if name == "TRAILER!!!":
            require(mode == size == 0 and len(raw) == ((end+511) & ~511) and not any(raw[end:]),
                    "invalid newc trailer")
            return entries
        require(valid(name) > last, "duplicate or unsorted entry")
        require(stat.S_ISREG(mode) or stat.S_ISDIR(mode) and not size, "unexpected entry type")
        entries[name] = (mode, raw[start:start+size])
        pos, last = end, name
    raise ValueError("too many guest entries")


def elf(blob, kinds):
    """Check only x86-64 file and program headers. / 只检查 x86-64 文件头和程序头。"""
    require(len(blob) >= 64 and blob[:7] == b"\x7fELF\x02\x01\x01"
            and int.from_bytes(blob[16:18], "little") in kinds and blob[18:20] == b"\x3e\0",
            "unexpected ELF file")


def executable(blob, dynamic=False):
    elf(blob, (2, 3))
    entry, offset = struct.unpack_from("<QQ", blob, 24)
    count = int.from_bytes(blob[56:58], "little")
    require(blob[54:56] == b"\x38\0" and 64 <= offset and 0 < count <= 128
            and offset + count*56 <= len(blob), "invalid ELF program headers")
    mapped = False
    interpreters = 0
    for i in range(offset, offset+count*56, 56):
        kind, flags, start, address, _, size, memory, _ = struct.unpack_from("<II6Q", blob, i)
        require(not size or start + size <= len(blob), "truncated executable segment")
        if kind == 1:  # PT_LOAD
            require(size <= memory and address + memory <= 1 << 64, "invalid load segment")
            # An entry in zero-filled memory has no code in the file. / 零填充区没有入口代码。
            if flags & 1 and address <= entry < address + size:
                mapped = True
        elif kind == 3:  # PT_INTERP
            require(blob[start:start+size] == b"/" + LOADER.encode("ascii") + b"\0",
                    "unexpected CLI interpreter")
            interpreters += 1
    require(entry and mapped, "invalid executable entry")
    # The busybox and guest executables are static. Only the Rust CLI uses PT_INTERP.
    # 初始程序和节点静态链接，仅 Rust 命令行程序需要动态加载器。
    require(interpreters == int(dynamic), "unexpected executable loader")


def inventory(role, entries, init):
    expected = {n: stat.S_IFDIR | 0o755 for n in ("dev", "proc", "sys", "state")}

    def file(name, mode=0o700):
        for parent in PurePosixPath(name).parents:
            if str(parent) != ".":
                expected[str(parent)] = stat.S_IFDIR | 0o755
        expected[name] = stat.S_IFREG | mode
        require(name in entries and entries[name][1], "missing guest file")
        return entries[name][1]

    require(role in ROLES and file("init") == init, "unexpected init script")
    executable(file("busybox"))
    node = file("bin/node")
    executable(node)
    # Role strings catch accidental swaps. They do not authenticate a binary.
    # 角色标记用于发现误装，不能认证二进制程序。
    markers = [r for r in ROLES if b"READY " + r.upper().encode("ascii") + b"\0" in node]
    require(markers == [role], "wrong guest role")
    if role != "desktop":
        require(b"/bin/panel" not in node and b"/dev/fb0" not in node, "graphics in headless node")
    if role == "server":
        cli = file("bin/paos", 0o755)
        executable(cli, dynamic=True)
        # include_str! can ship a UI inside an otherwise valid CLI. Check the
        # reviewed anchors against the source before relying on their absence.
        # include_str! 可把界面嵌入命令行程序。先核对模板标记，变化时要求复审。
        template = regular(TASK_CENTER, 256 << 10)
        require(all(template.count(m) == 1 for m in HTML_MARKERS), "review changed task center template")
        require(not any(m in cli for m in HTML_MARKERS), "embedded task center HTML")
        elf(file(LOADER, 0o755), (3,))
        for library in LIBS:
            elf(file("lib/x86_64-linux-gnu/" + library, 0o755), (3,))
    if role == "desktop":
        executable(file("bin/panel", 0o755))
        load = file("load", 0o600)
        require(load.endswith(b"\n") and len(load) <= 8192, "invalid driver list")
        drivers = []
        for line in load[:-1].decode("ascii").split("\n"):
            match = re.fullmatch(r"/drivers/([a-zA-Z0-9_+-]+)\.ko", line)
            require(match and match[1] not in drivers, "invalid driver name")
            drivers.append(match[1])
            elf(file(line[1:], 0o600), (1,))
        require(tuple(drivers[:len(DISPLAY)]) == DISPLAY and set(drivers[len(DISPLAY):]) <= OPTIONAL,
                "unexpected driver plan")
    require({k:v[0] for k,v in entries.items()} == expected, "unexpected paths or permissions")


def plain(path, directory=False):
    require(path.is_absolute() and not path.drive.startswith("\\\\") and ".." not in path.parts,
            "expected absolute local path")
    info = path.lstat()
    require(path.resolve(strict=True) == path and not getattr(info, "st_file_attributes", 0) & 0x400
            and (stat.S_ISDIR(info.st_mode) if directory else
                 stat.S_ISREG(info.st_mode) and info.st_nlink == 1), "invalid input path")


def kernel(data: bytes) -> None:
    require(len(data) >= 1024 and data[510:512] == b"\x55\xaa" and data[514:518] == b"HdrS"
            and data[0x236] & 1, "missing x86-64 kernel header")
    setup = 512 * ((data[0x1f1] or 4) + 1)
    size = 16 * int.from_bytes(data[0x1f4:0x1f8], "little")
    require(0 < size <= len(data)-setup, "truncated kernel")


def check(images, *, role=None, headless=False):
    """Require exactly the requested image set. / 只接受所选角色的完整镜像集。"""
    require(type(headless) is bool, "invalid guest selection")
    roles = HEADLESS if headless else ROLES
    if role is not None:
        require(not headless and type(role) is str and role in ROLES, "invalid guest selection")
        roles = (role,)
    files = {"vmlinuz", *(name + ".gz" for name in roles)}
    plain(images, directory=True)
    require({p.name for p in images.iterdir()} == files, "unexpected image set")
    for name in files:
        plain(images / name)
    kernel(regular(images / "vmlinuz"))
    init = regular(HERE / "init.sh", 64 << 10)
    result = {}
    for role in roles:
        try:
            entries = archive(regular(images / (role + ".gz")))
            inventory(role, entries, init)
        except UnicodeError:
            raise ValueError(role + " invalid name or load list") from None
        except ValueError as error:
            raise ValueError(role + " " + str(error)) from None
        result[role] = len(entries)
    return result


if __name__ == "__main__":
    if len(sys.argv) == 2:
        options = {}
    elif sys.argv[2:] == ["--headless"]:
        options = {"headless": True}
    elif len(sys.argv) == 4 and sys.argv[2] == "--role":
        options = {"role": sys.argv[3]}
    else:
        sys.exit("usage: python3 -B distribution/constellation/inventory.py ABS_IMAGES "
                 "[--headless | --role edge|server|desktop]")
    try:
        totals = check(Path(sys.argv[1]), **options)
    except ValueError as error:
        sys.exit("Invalid guest inventory / 来宾镜像清单不合格 · " + str(error))
    except (OSError, RuntimeError):
        sys.exit("Invalid guest inventory / 来宾镜像清单不合格")
    print("Guest entries / 来宾条目", *(f"{k}={v}" for k,v in totals.items()))
