"""Pair agreement on a stopped lab snapshot. / 仅核对停机实验副本的一致性。"""
import json
from pathlib import Path
import re
import sys

from cts import continuity
from . import pc_preflight, reconcile


class Mismatch(ValueError):
    pass


def _check(condition):
    if not condition:
        raise Mismatch("incomplete evidence")


def inspect(bundle, cold, endurance, pin):
    """Caller supplies immutable, trusted offline inputs and an independent pin.
    调用方提供静止可信的离线输入与单独保管的构建摘要。
    """
    _check(type(pin) is str and re.fullmatch("[0-9a-f]{64}", pin))
    roots = (Path(bundle), Path(cold), Path(endurance))
    for i, root in enumerate(roots):
        _check(root.is_absolute() and ".." not in root.parts and not root.drive.startswith("\\\\"))
        for other in roots[:i]:
            _check(not root.is_relative_to(other) and not other.is_relative_to(root))
    builds = pc_preflight.preflight(roots[0], pin)
    _check(builds["result"] == "verified" and builds["manifest_sha256"] == pin
           and builds["profiles"] == ["edge", "full", "micro"]
           and builds["activation_allowed"] is False and builds["physical_evidence"] == "not_run"
           and len(builds["images"]) == 2
           and {item["profile"] for item in builds["images"]} == {"full", "edge"})
    for root in roots[1:]:
        state = reconcile.diagnose(root, pin)
        _check(state["state"] == "checkpoint_match" and state["automatic_retry"] is False)
    evidence = continuity.verify(roots[1], roots[2], pin)
    _check(evidence["declared_build"] == pin and evidence["consistency"] == "matched"
           and evidence["authenticity"] == "unverified" and evidence["system_cases_run"] == 0)
    return dict(schema="paos.offline.agreement.v1", manifest=pin, agreement="matched",
                authenticity="unverified", system_cases_run=0, physical_evidence="not_run",
                permission_to_start=False, automatic_retry=False, activation_allowed=False)


def main():
    if len(sys.argv) != 5:
        print("Usage / 用法: python3 -B -m distribution.unified.agreement BUNDLE COLD ENDURANCE PIN")
        return 2
    try:
        result = inspect(*sys.argv[1:])
    except (ValueError, OSError, RuntimeError, TypeError, KeyError, RecursionError, OverflowError):
        print("Incomplete evidence / 证据不完整", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
