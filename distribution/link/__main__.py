"""Isolated, single-operation link. / 隔离的单操作网络实验。"""
import argparse
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from . import bundle, identity, relay


def boot(folder, root, work, case, *, previous=None):
    work.mkdir(mode=0o700)
    full = previous or bundle.image(folder, root, "full", work)
    edge = bundle.image(folder, root, "edge", work)
    return relay.run(folder, full, edge, folder / "micro.elf", case)


def exercise(folder, work):
    # The fault suite owns its disposable domain. It cannot rotate a caller's store.
    # 故障测试只使用一次性实验域，不修改调用者的持久凭据。
    domain = work / "domain"
    identity.create(domain)
    before = identity.reopen(domain)
    first = boot(folder, domain, work / "first", "ok")
    bundle.check(identity.reopen(domain) == before)
    reopened = boot(folder, domain, work / "reopen", "ok")
    forbidden = boot(folder, domain, work / "forbidden", "bad")
    identity.rotate(domain, "full")
    after = identity.reopen(domain)
    bundle.check(before["full"] != after["full"] and before["edge"] == after["edge"])
    stale = boot(folder, domain, work / "stale", "stale", previous=work / "first/full.gz")
    rotated = boot(folder, domain, work / "rotated", "ok")
    identity.revoke(domain, "full")
    for role in ("full", "edge"):
        try:
            identity.export(domain, role, work / ("revoked-" + role))
        except identity.RevokedError:
            continue
        raise ValueError("revocation not enforced")
    return {"runs": [first, reopened, forbidden, stale, rotated], "revoked_exports_denied": 2}


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build")
    build.add_argument("kernels", type=Path)
    build.add_argument("output", type=Path)
    enroll = sub.add_parser("enroll")
    enroll.add_argument("domain", type=Path)
    for name in ("read", "exercise"):
        run = sub.add_parser(name)
        run.add_argument("bundle", type=Path)
        run.add_argument("--sha256", required=True)
        if name == "read":
            run.add_argument("--domain", required=True, type=Path)
    args = parser.parse_args()
    if sys.platform != "linux" or os.geteuid() == 0:
        parser.error("use an ordinary Linux account")
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    start = time.monotonic()
    if args.command == "build":
        print(bundle.build(args.kernels.absolute(), args.output.absolute()))
        return
    if args.command == "enroll":
        identity.create(args.domain.absolute())
        return
    with TemporaryDirectory(prefix="paos-link-") as temp:
        work = Path(temp)
        folder = work / "inputs"
        bundle.stage(args.bundle.absolute(), args.sha256, folder)
        if args.command == "read":
            domain = args.domain.absolute()
            before = identity.reopen(domain)
            result = boot(folder, domain, work / "read", "ok")
            bundle.check(identity.reopen(domain) == before)
            report = {"runs": [result]}
        else:
            report = exercise(folder, work)
    report.update(schema="paos.link.v1", mode=args.command, bundle_sha256=args.sha256,
                  physical="not_run", elapsed_ms=round(1000 * (time.monotonic() - start)))
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError,
            relay.Failure) as exc:
        sys.exit("link failed / 联验失败 · " + (str(exc) if isinstance(exc, relay.Failure)
                                           else type(exc).__name__))
