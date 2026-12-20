"""Continuity across fresh Core processes. / 跨核心进程的身份与恢复实验。"""
import argparse
import contextlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from . import snapshot, supervisor, trust
from .client import Client

_OWNER = "household.lab"


def _require(condition):
    if not condition:
        raise RuntimeError("unexpected continuity outcome")


def _issue(api, keys, task, *, rotated=False):
    # Neither a requested name nor a JSON fingerprint authenticates a caller.
    # 每次签发前重建双向认证连接，从实际会话中取对端证书。
    api.call("trusted_grant", id="allow." + task, actor="person", service="stats",
             task=task, user_epoch=2 if rotated else 1,
             user_fingerprint=trust.prove(keys, "user2" if rotated else "user"),
             device_epoch=4 if rotated else 1,
             device_fingerprint=trust.prove(keys, "device2" if rotated else "device"))
    api.call("submit", id=task, actor="person", priority=1,
             steps=[dict(service="stats", grant="allow." + task)])


def _enroll(api, keys):
    for principal, role in (("person", "user"), ("sensor", "device")):
        api.call("enroll", id=principal, kind=role)
        api.call("bind_identity", id=principal, fingerprint=trust.prove(keys, role))
    api.call("register", id="stats", device="sensor", capability="stats.median")
    api.call("start_service", id="stats")
    api.call("account", id="budget", actor="person", limit=100)
    _issue(api, keys, "queued")


def _replace(api, keys):
    _require(api.reject("grant", id="legacy", actor="person", service="stats",
                        task="other") == "denied")
    api.call("suspend_identity", id="sensor", epoch=1)
    _require(api.reject("verify_identity", id="sensor", epoch=2,
                        fingerprint=trust.prove(keys, "device")) == "denied")
    api.call("resume_identity", id="sensor", epoch=2)
    api.call("rotate_identity", id="sensor", epoch=3, fingerprint=trust.prove(keys, "device2"))
    api.call("rotate_identity", id="person", epoch=1, fingerprint=trust.prove(keys, "user2"))
    api.call("start_service", id="stats")
    for principal, name, epoch in (("person", "user", 2), ("sensor", "device", 4)):
        _require(api.reject("verify_identity", id=principal, epoch=epoch,
                            fingerprint=trust.prove(keys, name)) == "denied")
    _require(api.reject("trusted_grant", id="reused", actor="person", task="wrong",
                        service="stats", user_epoch=2, device_epoch=4,
                        user_fingerprint=trust.prove(keys, "user2"),
                        device_fingerprint=trust.prove(keys, "device")) == "denied")
    _require(api.reject("claim", id="queued") == "denied")
    api.call("cancel", id="queued")


def _check_history(api):
    completed = api.call("inspect", id="reading", receipts=True)
    _require(completed["state"] == "DONE" and completed["result"] == "17")
    _require(api.call("inspect", id="lost")["state"] == "UNKNOWN")
    _require(api.call("balance", account="budget") == {"remaining": 60})
    _require(api.call("hold", account="budget", invocation="pending")["state"] == "STARTED")


class _PowerLoss(Exception):
    pass


def run(binary: Path, worker: Path):
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        db, keys = root / "core.db", root / "keys"
        trust.provision(keys)
        with Client(binary, db, _OWNER, "system-init") as api:
            _enroll(api, keys)
        with contextlib.suppress(_PowerLoss), Client(binary, db, _OWNER) as api:
            _replace(api, keys)
            _issue(api, keys, "reading", rotated=True)
            median = supervisor.run(api, worker, "reading", [20, 9, 17])
            _require(median == 17)
            _issue(api, keys, "lost", rotated=True)
            api.call("claim", id="lost")
            # Model an uncertain effect. No provider or payment is contacted.
            # 仅模拟未决费用，不连接外部服务。
            hold = dict(task="lost", index=0, account="budget", invocation="pending",
                        binding="a" * 64)
            api.call("reserve", **hold, ceiling=40)
            api.call("start_hold", **hold)
            api.proc.kill()
            _require(api.proc.wait(timeout=5) == -9)
            raise _PowerLoss

        with Client(binary, db, _OWNER) as api:
            recovered = api.call("recover_interrupted")
            _require(recovered == dict(interrupted=1, revoked=1, stopped=1))
            _require(api.call("recover_interrupted") == dict(interrupted=0, revoked=0, stopped=0))
            _check_history(api)
            _require(api.reject("claim", id="lost") in ("denied", "conflict"))
            api.call("start_service", id="stats")
            _issue(api, keys, "fresh", rotated=True)
            _require(supervisor.run(api, worker, "fresh", [2, 10, 3]) == 3)
        # Preserve a checkpoint from before retirement. Its grants can never
        # authorize a live operation after restore. 退役前的旧归档也不能复活授权。
        saved, restored = root / "saved.db", root / "archive.db"
        digest = snapshot.save(db, saved, _OWNER)
        with Client(binary, db, _OWNER) as api:
            api.call("retire", id="sensor")
            _require(api.call("identity", id="sensor")["state"] == "RETIRED")
        snapshot.restore(saved, restored, _OWNER, digest)
        with Client(binary, restored, _OWNER, "system-read") as archive:
            _require(archive.call("store_info") == dict(version=2, archived=True))
            _check_history(archive)
            _require(archive.reject("verify_identity", id="sensor", epoch=4,
                                    fingerprint=trust.prove(keys, "device2")) == "denied")
        with Client(binary, db, _OWNER, "system-read") as live:
            _require(live.call("identity", id="sensor")["state"] == "RETIRED")
            _check_history(live)
        return dict(scope="trusted-linux-lab", user_epoch=2, device_epoch=4,
                    device="RETIRED", median=median, after_restart=3, recovery=recovered,
                    uncertain=40, remaining=60, archive="read-only", replay="denied")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("binary", type=Path)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.binary, args.worker), sort_keys=True))


if __name__ == "__main__":
    main()
