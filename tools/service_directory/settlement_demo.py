"""Restricted editor patch history / 受限编辑器补丁历史。"""

from tools.placement.reservation import Ledger
from tools.service_directory import DIRECTORY, EDITOR, REVISION, START, Client
from tools.service_directory.preflight import approve
from tools.service_directory.preflight_demo import CLIENT, KEY, denied
from tools.service_directory.selection import PlacementReview
from tools.service_directory.settlement_history import reserve_tracked, visible_settlement


def demo():
    ledger = Ledger(12000)
    review = PlacementReview()
    args = dict(now=START, invocation=KEY, consent=(True, True))
    approval = approve(review, CLIENT, **args)
    handle = reserve_tracked(ledger, review, CLIENT, approval, **args)
    rows = {}

    def show(label):
        view = visible_settlement(ledger, KEY, handle, CLIENT)
        rows[label] = (view, ledger.available, ledger.held)

    show("initial hold")
    args["now"] += 1
    if reserve_tracked(ledger, review, CLIENT, approval, **args) is not handle:
        raise RuntimeError("retry replaced original handle")
    show("later retry")
    denied(visible_settlement, ledger, KEY, handle, Client.BUILTIN)
    denied(visible_settlement, ledger, KEY, object(), CLIENT)
    denied(visible_settlement, ledger, "other", handle, CLIENT)
    denied(visible_settlement, Ledger(12000), KEY, handle, CLIENT)
    changed = PlacementReview()
    changed.narrow(denied_egress=["a-v1-fast"])
    denied(reserve_tracked, ledger, changed, CLIENT, approve(changed, CLIENT, **args), **args)
    review.directory.withdraw(Client.PUBLISHER, DIRECTORY, EDITOR, REVISION, now=args["now"])
    denied(reserve_tracked, ledger, review, CLIENT, approval, **args)
    show("withdrawn")
    ledger.unknown(KEY)
    show("uncertain")
    ledger.settle(KEY, "receipt-1", 4500)
    show("settlement")
    ledger.settle(KEY, "receipt-1", 4500)
    show("receipt replay")
    return rows


if __name__ == "__main__":
    print(f"Offline {KEY} {CLIENT.name} (micro-USD)")
    print("Step            Configuration State    Settled Available Held")
    for step, (view, available, held) in demo().items():
        print(f"{step:15} {view['configuration']:13} {view['state']:8} "
              f"{str(view['settled_amount']):>7} {available:9} {held:4}")
    print("Denied: other client, forged handle, other invocation/ledger, changed binding, withdrawn retry")
    print("Sends: 0    Real charges: 0")
