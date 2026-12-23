"""Pair agreement on a stopped lab snapshot. / 仅核对停机实验副本的一致性。"""
from contextlib import ExitStack
import json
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
    roots = tuple(continuity.local_path(path) for path in (bundle, cold, endurance))
    for i, root in enumerate(roots):
        for other in roots[:i]:
            _check(not root.is_relative_to(other) and not other.is_relative_to(root))
    # Both diagnoses must remain valid through the final read and context exits.
    # 两组卷须持锁直到读完证据，退出时的复检也必须通过。
    with ExitStack() as locks:
        for root in roots[1:]:
            state = locks.enter_context(reconcile.locked_diagnosis(root, pin))
            _check(state["state"] == "checkpoint_match" and state["automatic_retry"] is False)
        _check(pc_preflight.verify_complete(roots[0], pin) == pin)
        evidence = continuity.verify(roots[1], roots[2], pin)
        digest = evidence["evidence_sha256"]
        _check(evidence["schema"] == "paos.continuity.local.v1"
               and evidence["declared_build"] == pin and evidence["consistency"] == "matched"
               and evidence["authenticity"] == "unverified"
               and type(evidence["system_cases_run"]) is int and evidence["system_cases_run"] == 0
               and type(digest) is str and re.fullmatch("[0-9a-f]{64}", digest))
    return dict(schema="paos.offline.agreement.v1", manifest=pin, agreement="matched",
                evidence_sha256=digest, authenticity="unverified", system_cases_run=0, physical_evidence="not_run",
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
