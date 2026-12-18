"""G3 WP-033B offline patch preflight / 离线补丁预留演示。"""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from tools.placement.reservation import Ledger
from tools.service_directory import DIRECTORY, EDITOR, OPERATION, REVISION, START, Client
from tools.service_directory.preflight import approve, reserve
from tools.service_directory.selection import PlacementReview


CLIENT = Client.THIRD_PARTY
KEY = "patch-1"


class ConcurrentRetry:
    """Race identical calls only at the ledger boundary."""

    def __init__(self, ledger):
        self.ledger = ledger

    def hold(self, invocation, binding, ceiling):
        start = Barrier(2, timeout=10)

        def attempt():
            start.wait()
            return self.ledger.hold(invocation, binding, ceiling)

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(attempt) for _ in range(2)]
            if [future.result() for future in futures] != ["HELD", "HELD"]:
                raise RuntimeError("retry failed")
        return "HELD"


def denied(action, *args, **kwargs):
    try:
        action(*args, **kwargs)
    except PermissionError:
        return
    raise RuntimeError("expected denial")


def demo():
    rows = {}

    def record(label, ledger):
        rows[label] = (ledger.available, ledger.held)

    args = dict(now=START, invocation=KEY, consent=(True, True))
    review = PlacementReview()
    ledger = Ledger(12000)
    record("initial", ledger)
    cloud = approve(review, CLIENT, **args)
    reserve(ConcurrentRetry(ledger), review, CLIENT, cloud, **args)
    record("cloud concurrent", ledger)
    reserve(ledger, review, CLIENT, cloud, **args)
    record("cloud retry", ledger)
    denied(review.directory.check_invocation, CLIENT, DIRECTORY, EDITOR, REVISION,
           OPERATION, now=START)
    record("invocation denied", ledger)
    ledger.unknown(KEY)
    denied(reserve, ledger, review, CLIENT, cloud, **args)
    record("unknown retry denied", ledger)
    ledger.settle(KEY, "receipt-1", 4500)
    record("settled", ledger)
    ledger.settle(KEY, "receipt-1", 4500)
    record("receipt replay", ledger)

    review = PlacementReview()
    cloud = approve(review, CLIENT, **args)
    review.narrow(denied_egress=["a-v1-fast"])
    ledger = Ledger(9000)
    denied(reserve, ledger, review, CLIENT, cloud, **args)
    record("stale cloud denied", ledger)
    peer = approve(review, CLIENT, **args)
    short = Ledger(8999)
    denied(reserve, short, review, CLIENT, peer, **args)
    record("peer over budget denied", short)
    reserve(ledger, review, CLIENT, peer, **args)
    record("peer reapproved", ledger)

    for case in ("expired", "withdrawn"):
        review = PlacementReview()
        ledger = Ledger(6000)
        cloud = approve(review, CLIENT, **args)
        if case == "withdrawn":
            review.directory.withdraw(Client.PUBLISHER, DIRECTORY, EDITOR, REVISION, now=START)
        now = START + 60 if case == "expired" else START
        denied(reserve, ledger, review, CLIENT, cloud, **(args | dict(now=now)))
        record(case + " denied", ledger)
    return rows


if __name__ == "__main__":
    print("Offline micro-USD       available   held")
    for step, (available, held) in demo().items():
        print(f"{step:26} {available:6} {held:6}")
    print("Sends: 0    Real charges: 0")
