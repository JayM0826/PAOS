"""Run offline withdrawal scenarios without exposing handles."""

import json

from tools.placement import planner
from tools.service_directory import CATEGORY, DIRECTORY, EDITOR, OPERATION, REVISION, START, Client
from tools.service_directory.selection import PlacementReview


def denied(action, *args, **kwargs):
    try:
        action(*args, **kwargs)
    except PermissionError:
        return "denied"
    raise RuntimeError("expected denial")


def expiry_demo():
    review = PlacementReview()
    directory = review.directory
    clients = (Client.BUILTIN, Client.THIRD_PARTY)
    key = DIRECTORY, EDITOR, REVISION
    params = {"directory_ref": DIRECTORY, "category": CATEGORY, "limit": 1}
    query = {"method": "service.search", "params": params}
    before, expiry = START + 59, START + 60
    results, pages = {}, {}
    for client in clients:
        first = directory.search(client, query, now=before)["result"]
        pages[client] = query | {"params": params | {"cursor": first["next_cursor"]}}
        results[client.name] = {
            "at_59": review.select(client, now=before)["result"],
            "optional_59": review.synthetic_suggest(client, now=before)["result"],
        }
    for client in clients:
        results[client.name].update(
            at_60=review.select(client, now=expiry)["result"],
            optional_60=review.synthetic_suggest(client, now=expiry)["result"],
            visible=directory.describe(client, *key, now=expiry)["listing"],
            rewind=denied(directory.describe, client, *key, now=before),
        )
    rewind = denied(directory.withdraw, Client.PUBLISHER, *key, now=before)
    directory.withdraw(Client.PUBLISHER, *key, now=expiry)
    for client in clients:
        results[client.name]["after_withdrawal"] = {
            "cursor": denied(directory.search, client, pages[client]),
            "recheck": denied(review.select, client, now=expiry),
            "optional": denied(review.synthetic_suggest, client, now=expiry),
            "describe": denied(directory.describe, client, *key),
            "invoke": denied(directory.check_invocation, client, *key, OPERATION),
            "mapping": denied(directory.placement_request, client, *key, OPERATION),
            "remaining": [row["listing_ref"] for row in directory.search(client, query)["result"]["items"]],
        }
    return {"clients": results, "publisher_rewind": rewind, "sends": 0}


def demo():
    review = PlacementReview()
    directory = review.directory
    clients = (Client.BUILTIN, Client.THIRD_PARTY)
    params = {"directory_ref": DIRECTORY, "category": CATEGORY, "limit": 1}
    query = {"method": "service.search", "params": params}
    results = {}
    comparison = {}
    pages = {}
    for client in clients:
        comparison[client.name] = {"before": review.synthetic_suggest(client, now=START)["configuration"]}
        first = directory.search(client, query)["result"]
        pages[client] = query | {"params": params | {"cursor": first["next_cursor"]}}
        results[client.name] = {"before": review.select(client, now=START)["configuration"]}

    review.narrow(denied_egress=["a-v1-fast"])
    for client in clients:
        results[client.name]["cloud_denied"] = review.select(client, now=START)["configuration"]
    review.narrow(denied_egress=["a-v1-high"])
    for client in clients:
        comparison[client.name]["all_egress_denied"] = review.synthetic_suggest(
            client, now=START,
        )["configuration"]
        results[client.name]["all_egress_denied"] = review.select(client, now=START)["result"]

    # Separate standalone demand. Never substitute it for the directory's patch.
    suggestion = planner.replay(3, denied_egress=["a-v1-fast", "a-v1-high"])
    for client in clients:
        results[client.name]["invoke"] = denied(
            directory.check_invocation, client, DIRECTORY, EDITOR, REVISION, OPERATION,
        )
    directory.withdraw(Client.PUBLISHER, DIRECTORY, EDITOR, REVISION)
    for client in clients:
        comparison[client.name]["recheck"] = denied(review.synthetic_suggest, client, now=START)
        results[client.name].update(
            cursor=denied(directory.search, client, pages[client]),
            recheck=denied(review.select, client, now=START),
            remaining=[row["listing_ref"] for row in directory.search(client, query)["result"]["items"]],
        )
    return {"expiry": expiry_demo(), "clients": results, "synthetic_directory_suggest": comparison,
            "standalone_suggest": suggestion["configuration"], "sends": 0}


if __name__ == "__main__":
    print(json.dumps(demo(), sort_keys=True))
