"""Offline route replay for batches 20–22 / 第二十至二十二批离线路由回放。

Demo / 演示: python route_audit.py x86_64 EVIDENCE
G3/G5/G6 · WP-033B/053A/060 · REQ-098/104 · ADR-029
Checks consistency only. No inference, authentication or boot.
仅核对一致性，不执行推理、认证或启动。两次启动的评分必须一致。
"""

import argparse
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys
import uuid

import console_driver
from lab_target import PLATFORMS, canonical, kernel_release, load_target
from verify import require


def boot_routes(path, *, legacy=False):
    lines = path.read_text(encoding="ascii").split("\n")
    if lines[-1] == "":
        lines.pop()
    require(lines and all(line.isprintable() and line for line in lines),
            "invalid serial markers")
    boot = uuid.UUID(lines[0].removeprefix("PAOS_BOOT_ID "))
    require(boot.int and lines[0] == f"PAOS_BOOT_ID {boot}", "invalid boot ID")
    prefix = "PAOS_REPLY route "
    replies = [json.loads(line[len(prefix):], object_pairs_hook=console_driver.unique_object)
               for line in lines if line.startswith(prefix)]
    probes = console_driver.LEGACY_ROUTE_PROBES if legacy else console_driver.ROUTE_PROBES
    verbs = [verb for verb, kind in probes if kind == "route"]
    require(len(replies) == len(verbs), "incomplete or duplicate route evidence")
    for reply, verb in zip(replies, verbs):
        console_driver.check_route(reply, verb)
        if reply["reason"] == "ELIGIBLE":
            # The same fixed probes and requests are repeated. Timing can vary.
            del reply["result"]["elapsed_us"]
    return replies


def audit(arch, evidence, *, legacy=False):
    """Replay a local evidence directory. Return only sanitized decision fields."""
    root = Path(evidence)
    require(arch in PLATFORMS and root.is_dir(), "invalid target or directory")
    logs = [root / f"console-{phase}.log" for phase in ("first", "resume")]
    inputs, target = root / "inputs.txt", root / "target.json"
    for path in (inputs, target, *logs):
        require(not path.is_symlink() and path.is_file()
                and 0 < path.stat().st_size <= 4 * 1024 * 1024, "invalid evidence file")
    require(target.read_bytes() == canonical(load_target(arch)), "unexpected lab profile")
    require(kernel_release(inputs.read_text(encoding="utf-8").splitlines(), arch),
            "missing kernel inputs")
    first, resumed = [boot_routes(path, legacy=legacy) for path in logs]
    require(first == resumed, "route changed across boots")
    # Bind replies to exact probe positions, IDs, firmware, kernel, target digest,
    # rejection, shutdown and recovered state. Suppress the driver's verbose report.
    with redirect_stdout(None):
        console_driver.verify_console(arch, root, legacy=legacy)
    success, refusal, *precise = first
    result = dict(arch=arch, boots=2, selected=success["selected"],
                  compact_score=success["compact_score"], context_score=success["context_score"],
                  dispatches=success["dispatches"], limited=refusal["reason"],
                  limited_dispatches=refusal["dispatches"], charge=success["charge"])
    if precise:
        result.update(precise_selected=precise[0]["selected"],
                      precise_dispatches=[reply["dispatches"] for reply in precise])
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--legacy", action="store_true",
                        help="Only for pre-batch-22 logs without precise probes / 仅用于旧归档")
    parser.add_argument("arch", choices=PLATFORMS)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args(argv)
    try:
        result = audit(args.arch, args.evidence, legacy=args.legacy)
    except (OSError, ValueError, RuntimeError, LookupError, TypeError, AttributeError, OverflowError):
        print("Invalid route evidence / 路由证据无效", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
