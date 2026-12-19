"""Two headless QEMU guests, one bounded task. / 双访客无界面单任务实验。
python3 -B distribution/constellation/headless.py [--check] ABS_IMAGES ABS_EVIDENCE
"""
import argparse
import json
import os
from pathlib import Path
import sys

if __package__:
    from . import machines as lab
else:
    import machines as lab


ROLES = ("edge", "server")
REPORT = "headless.json"


def dialogue(relay):
    for role in ROLES:
        relay.expect(role, "READY " + role.upper())
    total, available, pressure, _ = relay.transfer()
    for role in ROLES:
        relay.step(role, "tx", "STOP")
        relay.expect(role, "BYE " + role.upper())
    # Recorded only after QMP confirms guest poweroff, a zero process exit
    # and an empty stream. / 关机事件须经 QMP、退出码及串口末尾三项核对。
    for role in ROLES:
        relay.step(role, "shutdown", "guest-shutdown")
    lab.require(relay.replay is None or len(relay.events) == len(relay.replay), "extra frames")
    return dict(run=1, total_kib=total, available_kib=available, pressure=pressure)


def report(digests, relay):
    outcome = dialogue(relay)
    return dict(schema="paos.constellation.headless.v1", boot="direct-kernel", architecture="x86_64",
                machine="q35", accelerator="tcg", memory_mib=lab.MEMORY, network="none",
                display="none", roles=list(ROLES), physical="not_run", images_sha256=digests,
                transcript=relay.events, outcome=outcome)


def check(digests, evidence):
    lab.require({p.name for p in evidence.iterdir()} == {REPORT}, "unexpected evidence set")
    data = json.loads(lab.read(evidence / REPORT, 32768).decode("ascii"), object_pairs_hook=lab.unique)
    lab.require(type(data) is dict and type(data.get("transcript")) is list, "missing transcript")
    expected = report(digests, lab.Relay(replay=data["transcript"]))
    lab.require(json.dumps(expected, sort_keys=True) == json.dumps(data, sort_keys=True, allow_nan=False),
                "evidence mismatch")


def run(images, evidence, offline=False):
    lab.local(images, directory=True)
    lab.local(evidence, directory=True)
    lab.require(not images.is_relative_to(evidence) and not evidence.is_relative_to(images),
                "separate image and evidence directories required")
    digests = lab.inputs(images, ROLES)
    if offline:
        # Consistency only. No QEMU invocation or origin claim.
        # 离线只检查记录一致性，不运行访客或证明来源。
        check(digests, evidence)
        return
    lab.require(sys.platform == "linux" and os.geteuid() != 0 and not any(evidence.iterdir()),
                "expected nonroot Linux and an empty evidence directory")
    with lab.fleet(images, ROLES) as guests:
        data = report(digests, lab.Relay(guests=guests))
    lab.require(lab.inputs(images, ROLES) == digests, "guest images changed")
    with (evidence / REPORT).open("x", encoding="ascii", newline="\n") as stream:
        json.dump(data, stream, sort_keys=True, indent=2)
        stream.write("\n")
    check(digests, evidence)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("images", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--check", action="store_true", help="offline replay only / 仅离线复核")
    args = parser.parse_args()
    try:
        run(args.images, args.evidence, args.check)
    except lab.Failure as error:
        raise SystemExit("FAIL constellation headless " + str(error)) from None
    except Exception as error:
        raise SystemExit("FAIL constellation headless " + type(error).__name__) from None
    print("PASS constellation headless " + ("offline consistency only" if args.check
                                             else "edge server guest-shutdown"))


if __name__ == "__main__":
    main()
