"""Read back the headless Edge profile offline. / 离线回读无屏 Edge 构建物。"""
import argparse
import json
from pathlib import Path
import subprocess
import zlib

from ..constellation.machines import MEMORY, MIB
from ..pc.disk import require
from . import build


_SCOPES = {"edge": ("edge", "x86_64"), "pc": ("all", "x86_64"), "all": ("all", "all")}
_COMPONENTS = {"linux", "core", "persistent", "pair", "services", "edge"}
# Independent of the mutable build registry. New payloads need explicit review.
# 独立于构建组件表，新增载荷需要显式复核。
_MODULES = {
    *build.modules("assistant", "__init__ core"),
    *build.modules("fabric", "discovery jobs service trust"),
    *build.modules("inference", "__init__ budget"),
    *build.modules("resident", "__init__ core identity network"),
    *build.modules("unified", "__init__ anchor guest indicator link_state network services"),
}


def _inventory(files):
    modules = {name for name in files if name.startswith("distribution/")}
    require(modules == _MODULES and "standalone-init" not in files, "Edge module set changed")
    require(files.get("role") == build.sha(b"edge\n") and files.get("load") == build.sha(b""),
            "Edge role or console driver list changed")
    drivers = sorted(name for name in files if name.startswith("drivers/"))
    return dict(file_count=len(files), modules=sorted(modules), drivers=drivers,
                core_sha256=files["bin/paos"])


def report(out, pin, scope="edge"):
    """Require an independent bundle pin and stopped writers. / 使用独立保存的构建摘要，先停止写入。"""
    require(scope in _SCOPES, "unknown bundle scope")
    build.verify(out, pin, *_SCOPES[scope])
    root = Path(out)
    manifest = (root / build.MANIFEST).read_bytes()
    require(build.sha(manifest) == pin, "manifest changed")
    bundle = json.loads(manifest)
    edge = bundle["profiles"]["edge"]
    require(edge["target"] == "x86_64" and edge["components"].keys() == _COMPONENTS,
            "Edge component set changed")
    artifacts = bundle["artifacts"]
    image = artifacts["edge/" + build.IMAGE]
    kernel = artifacts["edge/esp/boot/vmlinuz"]
    archive = artifacts["edge/esp/boot/initrd.gz"]
    require(image["bytes"] == 192 * MIB, "Edge image size changed")
    # verify() compared the ESP copy with bytes read from the GPT image.
    # verify() 已对照 GPT 镜像回读内容核验 ESP 副本。
    data = (root / "edge/esp/boot/initrd.gz").read_bytes()
    require(build.sha(data) == archive["sha256"], "initrd changed")
    files = build.archive(data)
    inventory = _inventory(files)
    return dict(schema="paos.unified.edge_baseline.v1", manifest_sha256=pin,
                profile="edge", target=edge["target"], components=sorted(_COMPONENTS),
                omitted_components=["console", "full", "planner"], inventory=inventory,
                image=image, kernel=kernel, initrd_gzip=archive,
                simulation=dict(status="not_run", machine="q35", configured_ram_mib=MEMORY,
                                state_volume_mib=32, peak_ram_mib=None),
                physical=dict(status="not_run"))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--verify", metavar="MANIFEST_SHA256", required=True)
    parser.add_argument("--scope", choices=_SCOPES, default="edge")
    args = parser.parse_args()
    try:
        print(json.dumps(report(args.out, args.verify, args.scope), sort_keys=True, indent=2))
    except (OSError, ValueError, RuntimeError, zlib.error, subprocess.SubprocessError):
        parser.exit(1, "Edge baseline rejected / Edge 基线核验失败\n")


if __name__ == "__main__":
    main()
