"""Offline prototype build plans. / 离线原型构建计划，不能证明运行规格合规。"""
import argparse
import json
from typing import NamedTuple


# Contract features plus the mandatory checks in §§4 and 40. These are
# obligations, never inferred providers. / 规格义务与镜像实际组件分开记录。
_COMMON = (
    "identity.verify", "grant.validate", "capability.declare", "capability.invoke",
    "secure_update_path", "replay_defense", "local_authorization", "revocation",
    "safe_offline", "credential.protect", "device.pair", "capability.result",
    "capability.error",
)
_EVENTS = ("event.publish", "event.subscribe", "version.report", "fault.report")
_REQUIRED = {
    "full": _COMMON + _EVENTS + (
        "domain.manage", "task.schedule", "task.define", "task.record",
        "memory.manage", "resource.manage", "harness.interface", "runtime.isolation",
        "transaction.authorize", "trusted_consent", "sync.replica", "component.manage",
        "component.remove", "compute.interface", "storage.quota", "emergency.stop",
        "data.egress_control",
    ),
    "edge": _COMMON + _EVENTS + (
        "domain.validate", "task.delegate", "task.checkpoint", "task.local",
        "task.recover", "resource.authorized_access", "storage.local", "runtime.isolation",
    ),
    "micro": _COMMON + ("firmware.boundary",),
}

# Targets select kernels and base drivers. The role and UI select the remaining
# dependencies. / 目标定义内核和基础驱动，分工与界面决定其余依赖。
_TARGETS = {
    "qemu-x86_64": ("linux", ("serial8250",)),
    "mps2-an385": ("bare-metal", ("cmsdk-uart",)),
    "x86_64-pc": ("linux", ("xhci_pci", "hid_generic", "usbhid", "sd_mod",
                            "usb_storage", "bochs", "ahci", "fbcon")),
}
_INIT = ("init", "busybox")
_CLI = ("paos", "cli-libraries")


class _Recipe(NamedTuple):
    components: tuple[str, ...]
    drivers: tuple[str, ...] = ()
    optional: tuple[str, ...] = ()


# Each key is an entire allowed selection. PC Live links its panel into guest.
# 每个键对应一个完整组合，PC Live 的面板链接在 guest 内。
_RECIPES = {
    ("full", "qemu-x86_64", "desktop", "panel"):
        _Recipe(_INIT + ("desktop", "panel"), ("bochs", "i8042", "atkbd", "fbcon")),
    ("full", "qemu-x86_64", "server", "none"):
        _Recipe(_INIT + ("server",) + _CLI),
    ("edge", "qemu-x86_64", "collector", "none"):
        _Recipe(_INIT + ("edge",)),
    ("micro", "mps2-an385", "indicator", "none"):
        _Recipe(("indicator",), optional=("diagnostics",)),
    ("full", "x86_64-pc", "desktop", "panel"):
        _Recipe(("grub-efi",) + _INIT + ("guest", "sessiond") + _CLI),
}
_FIELDS = ("profile", "target", "role", "ui")


def selections():
    """Return the exact supported tuples as fresh keyword arguments for resolve."""
    return [dict(zip(_FIELDS, key, strict=True)) for key in _RECIPES]


def resolve(profile, target, role, ui, omit=()):
    """Return a detached plan or raise ValueError before any build takes place."""
    key = (profile, target, role, ui)
    if any(type(value) is not str for value in key) or key not in _RECIPES:
        raise ValueError("unsupported profile/target/role/ui combination")
    recipe = _RECIPES[key]
    kernel, base = _TARGETS[target]
    drivers = base + recipe.drivers
    required = _REQUIRED[profile]

    # Reject unknown omissions too, so a typo never appears to trim an image.
    # 同时拒绝未知名称，避免因拼写错误而误报裁剪成功。
    if type(omit) not in (list, tuple):
        raise ValueError("omit must be a list or tuple of names")
    optional = list(recipe.optional)
    for name in omit:
        if type(name) is not str:
            raise ValueError("invalid omission name")
        if name in required:
            raise ValueError("cannot omit required profile behavior: " + name)
        if name == kernel or name in drivers or name in recipe.components:
            raise ValueError("cannot omit required image dependency: " + name)
        if name not in optional:
            raise ValueError("unknown or duplicate omission for this selection")
        optional.remove(name)

    return {
        "profile": profile, "target": target, "role": role, "ui": ui,
        "kernel": kernel, "drivers": list(drivers), "components": [*recipe.components, *optional],
        "required_behaviors": list(required), "conformance": "unverified",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="list supported selections")
    plan = commands.add_parser("plan", help="print a prototype plan", allow_abbrev=False)
    for name in _FIELDS:
        plan.add_argument("--" + name, action="append", required=True)
    plan.add_argument("--omit", action="append", default=[], help="check a proposed omission")
    args = parser.parse_args(argv)
    if args.command == "list":
        result = selections()
    else:
        values = [getattr(args, name) for name in _FIELDS]
        if any(len(items) != 1 for items in values):
            plan.error("specify each selector exactly once")
        try:
            result = resolve(*(items[0] for items in values), omit=args.omit)
        except ValueError as error:
            plan.error(str(error))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
