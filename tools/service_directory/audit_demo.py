"""Offline patch history / 离线补丁决策复核."""

from dataclasses import replace
import json

from tools.service_directory import Client, DIRECTORY, EDITOR, REVISION, START
from tools.service_directory.__main__ import denied
from tools.service_directory.capture import capture, replay
from tools.service_directory.selection import PlacementReview
from tools.service_directory.viewer import visible


def demo():
    review = PlacementReview()
    clients = (Client.BUILTIN, Client.THIRD_PARTY)
    fast = {client: capture(review, client, now=START) for client in clients}
    review.narrow(denied_egress=["a-v1-fast"])
    fallback = {client: capture(review, client, now=START) for client in clients}
    review.directory.withdraw(Client.PUBLISHER, DIRECTORY, EDITOR, REVISION)

    results = {}
    for client, other in (clients, clients[::-1]):
        history = {"current": denied(review.select, client, now=START)}
        for stage, record in (("before", fast[client]), ("cloud_denied", fallback[client])):
            history[stage] = {
                "other_viewer": denied(visible, record, other),
                "original": visible(record, client),
                "replay": replay(record),
            }
        history["changed_egress"] = replay(replace(fallback[client], denied_egress=()))
        history["missing_fixture"] = replay(replace(fast[client], fixture=None))
        history["current_after_replay"] = denied(review.select, client, now=START)
        results[client.name] = history
    return {"clients": results, "sends": 0}


if __name__ == "__main__":
    print(json.dumps(demo(), sort_keys=True))
