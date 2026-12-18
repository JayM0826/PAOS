"""Display only fictional settlement history / 仅展示模拟结算历史。"""

from tools.service_directory import capture
from tools.service_directory.viewer import visible


def project(record, viewer, state, amount):
    """Format a supplied status. Replay verifies selection, not ledger ownership."""
    if type(record) is not capture.Record:
        raise PermissionError("history unavailable")
    view = visible(record, viewer)
    if (view["result"] != "SELECTED" or type(state) is not str
            or state not in ("HELD", "UNKNOWN", "SETTLED")):
        raise PermissionError("history unavailable")
    if state == "SETTLED":
        if type(amount) is not int or not 0 <= amount <= view["max_charge"]:
            raise PermissionError("history unavailable")
    elif amount is not None:
        raise PermissionError("history unavailable")
    if capture.replay(record) != "MATCH":
        raise PermissionError("history unavailable")
    return view | {"state": state, "settled_amount": amount}
