"""Explicit maintenance of stopped lab pairs. / 显式维护停机实验卷对。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat

from ..constellation.machines import local, require
from . import audit, cutover, pc_preflight, provision, renewal_consent as consent, renewal_stage, run


def _build(bundle, pin, cli, root):
    require(os.geteuid() != 0 and root.is_absolute() and root.resolve() == root
            and bundle.is_absolute() and bundle.resolve() == bundle
            and not root.is_relative_to(bundle) and not bundle.is_relative_to(root)
            and not any((p / ".git").exists() or (p / run.IMAGE).exists()
                        or (p / "manifest.json").exists() for p in root.parents), "private lab only")
    require(pc_preflight.verify_complete(bundle, pin) == pin, "build verification")
    raw = (bundle / "manifest.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == pin, "manifest changed")
    run.check_reader(cli, bundle, json.loads(raw)["artifacts"])


def _audit(path, pins, cli, state, old):
    provision.validate(path, pins, fresh=False, renewal=old)
    summary = audit.inspect_pair(path, cli, pins=pins)
    require(summary == dict(boots=state["boots"], completed=state["completed"],
                            reports=state["completed"], allowed=state["allowed"]), "history mismatch")


def _receipt(root, confirm):
    require(type(confirm) is str and re.fullmatch("[a-f0-9]{64}", confirm), "confirmation required")
    return root / ("consumed-" + confirm + ".json")


def _read(path):
    require(0 < local(path) <= 4096, "invalid receipt")
    info = path.lstat()
    require(info.st_mode == stat.S_IFREG | 0o600 and info.st_uid == os.geteuid()
            and info.st_nlink == 1, "private receipt")
    return path.read_bytes()


def execute(bundle, pin, cli, root, action, *, approve=False, request=None, confirm=None):
    require(action in ("status", "request", "apply", "recover")
            and (action == "status" or approve is True)
            and (action == "apply" or request is None)
            and (action in ("apply", "recover") or confirm is None), "explicit maintenance action")
    _build(bundle, pin, cli, root)
    with run.locked(root, False):
        state = run.prior(root, pin)
        require(not os.path.lexists(root / "demo-final.json"), "finalized demo")
        if action == "recover":
            raw = _read(_receipt(root, confirm))
            require(not state["allowed"] and raw == _read(root / "cutover.json"), "intent mismatch")
            original = json.loads(raw)["old"]
        else:
            cutover.guard(root, state)
            _audit(root / "volumes", state["pins"], cli, state, True)
            if action == "status":
                return consent.inspect(root, pin)
            require(not state["allowed"], "revoke before renewal")
            if action == "request":
                proposal = consent.request(root, pin)
                return dict(request=proposal, confirm=consent.fingerprint(proposal))
            receipt = _receipt(root, confirm)
            require(not os.path.lexists(receipt), "consumed request")
            consent.validate(request, root, pin, confirm)
            pins = renewal_stage.stage(root / "volumes", state["pins"], root / "replacement")
            _audit(root / "replacement", pins, cli, state, False)
            consent.validate(request, root, pin, confirm)
            original = state
            cutover._publish(receipt, dict(old=state, pins=pins))

        def validate(path, candidate):
            _audit(path, candidate, cli, state, candidate == original["pins"])

        if action == "recover":
            return cutover.recover(root, validate)
        return cutover.promote(root, state, pins, validate)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("pin")
    parser.add_argument("cli", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("action", choices=("status", "request", "apply", "recover"))
    parser.add_argument("--approve", action="store_true")
    parser.add_argument("--request")
    parser.add_argument("--confirm")
    args = vars(parser.parse_args())
    try:
        if args["request"] is not None:
            require(len(args["request"]) <= 4096, "oversized request")
            args["request"] = json.loads(args["request"])
        print(json.dumps(execute(**args), sort_keys=True))
    except Exception:
        parser.exit(1, "Maintenance denied. Preserve the stopped pair. / 维护拒绝，请保留停机卷对。\n")


if __name__ == "__main__":
    main()
