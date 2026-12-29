"""Offline component selection and image readback. / 离线组件选择与镜像回读。"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import sys
import zlib

from distribution.indicator import link
from distribution.pc import disk
from distribution.pc.disk import require


ROOT = Path(__file__).resolve().parents[2]
IMAGE = "paos-live-x86_64.img"
ELF = "indicator.elf"
MANIFEST = "manifest.json"
TARGETS = {"full": "x86_64", "edge": "x86_64", "micro": "cortex-m3"}
ESP = tuple("esp/" + path for path in disk.FILES)
PC_FILES = (*ESP, "manifest.txt", "drivers.txt", "components.sha256", "inputs.sha256", IMAGE)


def modules(folder, names):
    return tuple(f"distribution/{folder}/{name}.py" for name in names.split())


# Dependencies, installed files. Components are selected by the profile roots.
# 组件登记依赖和安装路径，由各规格根节点确定完整集合。
REGISTRY = {
    "linux": ((), ("init", "busybox", "load", "durable-load", "role", "usr/bin/python3", "usr/bin/setpriv")),
    "core": (("linux",), (
        "bin/paos", *modules("assistant", "__init__ core"), *modules("inference", "__init__ budget"))),
    "persistent": (("core",), (
        "usr/sbin/blkid", *modules("resident", "__init__ core identity"))),
    "pair": (("persistent",), (
        "bin/fabric-route", "usr/bin/openssl", *modules("fabric", "jobs trust service discovery"),
        *modules("resident", "network"), *modules("unified", "network indicator link_state"))),
    "services": (("pair",), modules("unified", "__init__ guest services anchor")),
    "edge": (("services",), ()),
    "console": (("core",), (
        "standalone-init", *modules("standalone", "__init__ guest panel disk"),
        *modules("fabric", "panel"), *modules("assistant", "keyboard panel"))),
    "planner": (("services",), (
        *modules("inference", "fixture hardware provider ratings runtime schedule guest_status tunnel_trial"),
        *modules("assistant", "intelligence"), *modules("resident", "assistant guest indicator"))),
    "full": (("planner", "console"), (
        *modules("resident", "panel"), *modules("unified", "panel reports history desk notes "
                                              "desk_keys raster workspace insights devices notestore filestore documents catalog text_service app_process alpha_guest "
                                              "app_manifest app_registry app_broker app_runtime core_guest "
                                              "checkpoint journal transaction recovery_guest meter_store meter_guest "
                                              "shared_codec shared_store doc_task resident_task resident_query "
                                              "async_task query_process credential "
                                              "event_task event_process service_launch native_transport home_text task_store task_queue "
                                              "agent_core agent_channel agent_service agent_store agent_cli agent_desktop "
                                              "domain_service domain_identity domain_peer domain_jobs domain_migrate "
                                              "package_service package_store wasm_app event_memory resource_status plan_service resource_registry goal_service goal_policy goal_planner"))),
    "mps2-an385": ((), (ELF,)),
    "micro": (("mps2-an385",), ()),
}


def components(profile):
    """Resolve a closed, acyclic set with one owner per file. / 校验依赖闭包和文件唯一归属。"""
    selected, visiting, files = {}, set(), set()

    def add(name):
        if name in selected:
            return
        require(name in REGISTRY and name not in visiting, "unknown or cyclic dependency")
        visiting.add(name)
        deps, paths = REGISTRY[name]
        for dep in deps:
            add(dep)
        visiting.remove(name)
        for path in paths:
            require(path not in files, "component collision")
            files.add(path)
        selected[name] = {"requires": deps, "files": paths}

    require(profile in TARGETS, "unknown profile")
    add(profile)
    return selected


def select(profile, target):
    require(profile in (*TARGETS, "all") and target in (*TARGETS.values(), "all"), "unknown selector")
    profiles = {name: components(name) for name, arch in TARGETS.items()
                if profile in (name, "all") and target in (arch, "all")}
    require(profiles, "unsupported profile/target")
    return profiles


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path, limit):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= limit,
            "expected bounded private file")
    with path.open("rb") as stream:
        return disk.digest(stream).hex()


def firmware(path):
    data = link.firmware(path)
    entry, offset = struct.unpack_from("<II", data, 24)
    size, count = struct.unpack_from("<HH", data, 42)
    require(offset == 52 and size == 32 and count == 3 and len(data) >= offset + size * count,
            "invalid Micro program headers")
    vectors, text, stack = struct.iter_unpack("<8I", data[offset:offset + size * count])
    require(vectors[:7] == (1, 256, 0, 0, 192, 192, 4) and stack[0] == 0x6474e551
            and text[:4] == (1, 448, 192, 192) and text[6] == 5
            and 0 < text[4] == text[5] <= 65536 - 192 and 448 + text[4] <= len(data)
            and 192 < entry < 192 + text[4] and entry & 1
            and struct.unpack_from("<II", data, 256) == (0x20004000, entry), "wrong MPS2 layout")
    code = data[448:448 + text[4]]
    for token in (b"READY MICRO 3\n", b"CAPS ", b" INDICATOR LOW NORMAL HEALTH\n",
                  b"HEALTH ", b"ACK ", b"STATE "):
        require(token + b"\0" in code, "missing Micro capability")


def archive(data):
    """Read GNU cpio --reproducible -H newc without extracting files. / 只读 GNU newc，不落盘。"""
    stream = zlib.decompressobj(16 + zlib.MAX_WBITS)
    raw = stream.decompress(data, (128 << 20) + 1)
    require(stream.eof and not stream.unused_data and len(raw) <= 128 << 20, "bad initrd gzip")
    pos, previous, files = 0, "", {}
    for _ in range(4096):
        header = raw[pos:pos + 110]
        require(re.fullmatch(rb"070701[0-9A-Fa-f]{104}", header), "invalid newc")
        fields = [int(header[i:i + 8], 16) for i in range(6, 110, 8)]
        mode, size, length = fields[1], fields[6], fields[11]
        pos += 110
        require(1 < length <= 512 and raw[pos + length - 1:pos + length] == b"\0", "bad name")
        name = raw[pos:pos + length - 1].decode("ascii")
        start = (pos + length + 3) & ~3
        end = (start + size + 3) & ~3
        require(end <= len(raw) and not any(raw[pos + length:start])
                and not any(raw[start + size:end]), "invalid padding")
        if name == "TRAILER!!!":
            require(size == mode == 0 and len(raw) == ((end + 511) & ~511)
                    and not any(raw[end:]), "invalid trailer")
            return files
        require(name > previous and (name == "." or re.fullmatch(r"[A-Za-z0-9_+./-]+", name)
                and not {"", ".", ".."}.intersection(name.split("/"))), "unexpected newc path")
        require(fields[2] == fields[3] == 0 and not mode & 0o7000, "invalid owner or permissions")
        if stat.S_ISDIR(mode):
            require(size == 0, "nonempty directory")
        else:
            require(stat.S_ISREG(mode) and fields[4] == 1, "unexpected link or device")
            files[name] = sha(memoryview(raw)[start:start + size])
        pos, previous = end, name
    raise ValueError("too many entries")


def check_guest(profile, registry, files, cli):
    paths = {path for spec in registry.values() for path in spec["files"]}
    missing = paths - files.keys()
    require(not missing, f"missing components: {sorted(missing)}")
    full = profile == "full"
    require(files["role"] == sha(b"desktop\n" if full else b"edge\n"), "role mismatch")
    require(cli is None or files["bin/paos"] == cli, "wrong Core")
    drivers = {name for name in files if name.startswith("drivers/")}
    expected = {"durable-load": "virtio_blk crc32c_generic jbd2 mbcache crc16 ext4 failover "
                                "net_failover virtio_net virtio-rng",
                "load": "evdev usb-common usbcore xhci-hcd xhci-pci hid hid-generic usbhid qemu_fw_cfg" if full else ""}
    planned = set()
    for path, names in expected.items():
        order = [f"drivers/{name}.ko" for name in names.split()]
        planned.update(order)
        listing = "".join(f"/{name}\n" for name in order)
        require(files[path] == sha(listing.encode("ascii")), "driver order mismatch")
    require(drivers == planned, "driver mismatch")
    panels = {"standalone", "resident", "unified"} if full else set()
    installed = set()
    for name, value in files.items():
        if name in paths:
            require(value != sha(b"") or name.endswith("/__init__.py")
                    or (name == "load" and not full), "empty component")
            if name in {"init", "standalone-init"}:
                source = "unified" if name == "init" else "standalone"
                require(sha((ROOT / "distribution" / source / "init.sh").read_bytes()) == value,
                        "init source drift")
            if name.endswith(".py"):
                require(sha((ROOT / name).read_bytes()) == value, f"guest source drift: {name}")
        elif (name in drivers or name.startswith("usr/lib/python3.13/") and name.endswith((".py", ".so"))
              or re.fullmatch(r"(?:usr/)?lib(?:64)?/(?:x86_64-linux-gnu/)?[\w.+-]+\.so(?:\.\d+)*", name)):
            continue
        else:
            match = re.fullmatch(r"distribution/(\w+)/[\w.-]+\.bgra\.z", name)
            require(match and match[1] in panels, f"unplanned guest file: {name}")
            installed.add(match[1])
    require(installed == panels, "missing panel assets")


def readback(folder, profile, registry, hashes, cli):
    with (folder / IMAGE).open("rb") as stream:
        disk.verify_gpt(stream)
    checks = "".join(f"{hashes[name]}  {name}\n" for name in PC_FILES)
    require((folder / "image.sha256").read_bytes() == checks.encode("ascii"), "bad PC record")
    for path in disk.FILES:
        data = subprocess.check_output(
            ["mcopy", "-i", f"{IMAGE}@@{disk.START * disk.SECTOR}", "::/" + path, "-"],
            cwd=folder, timeout=90, env={"PATH": os.defpath, "HOME": "/nonexistent", "LC_ALL": "C"})
        require(sha(data) == hashes["esp/" + path], "disk payload mismatch")
        if path.endswith("grub.cfg"):
            mode = b"PAOS_UNIFIED" if profile == "full" else b"PAOS_UNIFIED_EDGE"
            require(data.startswith(b"set paos_mode=" + mode + b"\n"), "wrong boot mode")
        if path.endswith("initrd.gz"):
            files = archive(data)
            checks = "".join(f"{value}  ./{name}\n" for name, value in files.items())
            require((folder / "components.sha256").read_bytes() == checks.encode("ascii"),
                    "initramfs component mismatch")
            check_guest(profile, registry, files, cli)


def record(out, profiles, *, checking, cli=None):
    disk.check_directory(out)
    expected = set(profiles) | ({MANIFEST} if checking else set())
    require(set(os.listdir(out)) == expected, "unexpected output layout")
    artifacts, targets = {}, {}
    for profile, registry in profiles.items():
        folder = out / profile
        disk.check_directory(folder)
        listing = set(os.listdir(folder))
        targets[profile] = dict(target=TARGETS[profile], components=registry)
        if profile == "micro":
            require(listing == {ELF}, "unexpected Micro output")
            firmware(folder / ELF)
            hashes = {ELF: digest(folder / ELF, link.MAX_ELF)}
        else:
            disk.inventory(folder / "esp")
            names = (*PC_FILES, "image.sha256")
            if "local-packages.txt" in listing:
                names += ("local-packages.txt",)
            require(listing == {name.split("/")[0] for name in names}, "unexpected PC output")
            hashes = {name: digest(folder / name, (192 if name == IMAGE or name in ESP else 2) << 20)
                      for name in names}
            readback(folder, profile, registry, hashes, cli)
        for name, value in hashes.items():
            artifacts[f"{profile}/{name}"] = dict(sha256=value, bytes=(folder / name).stat().st_size)
    manifest = dict(schema="paos.unified.local.v1", profiles=targets, artifacts=artifacts)
    return (json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")


def absolute(path):
    path = Path(path)
    require(path.is_absolute() and ".." not in path.parts, "expected absolute local path")
    disk.check_directory(path.parent)
    return path


def verify(root, pin, profile="all", target="all"):
    """Recompute against a separately held manifest pin. / 使用独立保存的摘要核验。"""
    profiles = select(profile, target)
    out = absolute(root)
    disk.check_directory(out)
    require(digest(out / MANIFEST, 65536) == pin, "manifest pin mismatch")
    try:
        actual = record(out, profiles, checking=True)
    except (link.Failure, zlib.error) as exc:
        raise ValueError("invalid firmware or archive") from exc
    require(sha(actual) == pin, "manifest mismatch")
    return pin


def package(out, profile, cli):
    folder = out / profile
    folder.mkdir(mode=0o700)
    args = (["distribution/unified/micro/build.sh", folder] if profile == "micro" else
            ["distribution/unified/image.sh", folder, cli, profile])
    subprocess.run(["bash", *args], cwd=ROOT, check=True, timeout=900, stdout=sys.stderr,
                   env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    print(datetime.now(timezone.utc).isoformat(), "assembled", profile, file=sys.stderr)


def build(root, profile, target, cli=None):
    profiles = select(profile, target)
    out = absolute(root)
    require(sys.platform == "linux" and os.geteuid() != 0, "nonroot Linux required")
    core = None
    if set(profiles) - {"micro"}:
        require(cli is not None, "provide --cli")
        cli = absolute(cli)
        require(os.access(cli, os.X_OK), "expected executable CLI")
        core = digest(cli, 128 << 20)
    out.mkdir(mode=0o700)
    with ThreadPoolExecutor(max_workers=len(profiles)) as pool:
        jobs = [pool.submit(package, out, name, cli) for name in profiles]
        for job in jobs:
            job.result()
    payload = record(out, profiles, checking=False, cli=core)
    with (out / MANIFEST).open("xb") as output:
        output.write(payload)
    return sha(payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--profile", required=True, choices=(*TARGETS, "all"))
    parser.add_argument("--target", required=True, choices=("x86_64", "cortex-m3", "all"))
    parser.add_argument("--out", required=True, type=Path)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--cli", type=Path)
    action.add_argument("--verify", metavar="MANIFEST_SHA256")
    args = parser.parse_args()
    try:
        if args.verify is not None:
            print(verify(args.out, args.verify, args.profile, args.target))
        else:
            print(build(args.out, args.profile, args.target, args.cli))
    except (OSError, ValueError, link.Failure, zlib.error, subprocess.SubprocessError) as exc:
        parser.exit(1, f"unified: {exc}\n")


if __name__ == "__main__":
    main()
