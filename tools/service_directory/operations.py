"""Read-only local projection of the paos-cli intent manifest (WP-053A)."""

from tools.service_directory import DIRECTORY, START, Client, Directory, _entry, _OMITTED

REF = "listing:intent"
REVISION = 1
CATEGORY = "intent.classify"
DEPLOYMENT = "local-intent-v1"
_KEY = (REF, REVISION)


def manifest():
    """Reviewed intent-manifest fixture. Return a fresh copy for each harness."""
    return {
        "service": "paos.local.intent", "version": "1.0.0", "capability": CATEGORY,
        "standard": "status-v1", "local_only": True, "charge": 0,
        "operations": [
            {"name": "standard", "min_score": 50, "requires_context": False},
            {"name": "precise", "min_score": 66, "requires_context": True},
        ],
        "tiers": [
            {"profile": "compact", "estimated_kib": 4096, "context_features": False,
             "priority": 1},
            {"profile": "context", "estimated_kib": 8192, "context_features": True,
             "priority": 2},
        ],
        "order": ["priority_asc", "profile_asc"],
    }


def _matches(value, expected):
    """Exact JSON types, including bool versus int, before equality checks."""
    if type(value) is not type(expected):
        return False
    if type(expected) is dict:
        return (len(value) == len(expected) and all(type(k) is str for k in value)
                and all(k in value and _matches(value[k], v) for k, v in expected.items()))
    if type(expected) is list:
        return (len(value) == len(expected)
                and all(_matches(a, b) for a, b in zip(value, expected)))
    return value == expected


def _details(declaration, scores):
    reviewed = manifest()
    if not _matches(declaration, reviewed):
        raise ValueError("unreviewed intent manifest")
    binding = {k: reviewed[k] for k in ("service", "version", "standard")}
    binding["deployment"] = DEPLOYMENT
    # status-v1 counts six probes and rounds whole percentages down.
    possible = {100 * hits // 6 for hits in range(7)}
    names = ("compact_score", "context_score")
    if (type(scores) is not dict or len(scores) != len(binding) + len(names)
            or any(type(k) is not str for k in scores)
            or any(not _matches(scores.get(k), v) for k, v in binding.items())
            or any(type(scores.get(k)) is not int or scores[k] not in possible for k in names)):
        raise ValueError("invalid local rating snapshot")

    operations = {}
    for requirement in reviewed["operations"]:
        profiles = []
        for tier in reviewed["tiers"]:
            if requirement["requires_context"] and not tier["context_features"]:
                continue
            score = scores[tier["profile"] + "_score"]
            profiles.append(tier | {
                "score": score, "meets_minimum": score >= requirement["min_score"],
            })
        operations[requirement["name"]] = {
            "dependency": "embedded", "provider": reviewed["service"],
            "data": "local-utf8-text", "max_charge": reviewed["charge"],
            "min_score": requirement["min_score"], "requires_context": requirement["requires_context"],
            "profiles": profiles, "fallback": "NO_MATCH",
        }
    return binding | {
        "listing": reviewed["service"], "revision": reviewed["version"],
        "capability": reviewed["capability"], "local_only": reviewed["local_only"],
        "order": reviewed["order"], "operations": operations,
    }


class OperationDirectory(Directory):
    """Trusted harness snapshot. No client-supplied publication or invocation."""

    def __init__(self, declaration, scores):
        details = _details(declaration, scores)
        super().__init__()
        self._last_time = START
        summary, _ = _entry(REF, REVISION, "Local intent", details)
        summary.update(category=CATEGORY, provider_ref="provider:paos")
        self._rows[_KEY] = summary, details
        self._visible = {}
        for client in (Client.BUILTIN, Client.THIRD_PARTY):
            self._grants[client] |= {_KEY}
            self._visible[client] = frozenset(details["operations"])

    def _allowed(self, client, now):
        if type(client) is not Client or client not in self._grants:
            raise PermissionError("lookup unavailable")
        return super()._allowed(client, now)

    def describe(self, client, directory, ref, revision, *, now=_OMITTED):
        if type(directory) is not str:
            raise PermissionError("listing unavailable")
        details = super().describe(client, directory, ref, revision, now=now)
        if (ref, revision) == _KEY:
            visible = self._visible.get(client, ())
            details["operations"] = {name: op for name, op in details["operations"].items()
                                     if name in visible}
            if not details["operations"]:
                raise PermissionError("listing unavailable")
        return details

    def check_invocation(self, client, directory, ref, revision, operation, *, now=_OMITTED):
        if type(operation) is not str:
            raise PermissionError("no invocation grant")
        return super().check_invocation(client, directory, ref, revision, operation, now=now)

    def revoke_intent(self, client, operation=_OMITTED):
        """Narrow one client's discovery grant. Hide an empty listing."""
        if type(client) is not Client or client not in self._grants:
            raise PermissionError("lookup unavailable")
        if operation is _OMITTED:
            self._visible[client] = frozenset()
        elif type(operation) is str and operation in self._visible[client]:
            self._visible[client] -= {operation}
        else:
            raise PermissionError("lookup unavailable")
        if not self._visible[client]:
            self._grants[client] -= {_KEY}
        self._pages.pop(client, None)

    def remove_deployment(self):
        """Harness deactivation invalidates both the declaration and its scores."""
        self._rows.pop(_KEY, None)
        self._pages.clear()
        for client in self._grants:
            self.revoke_intent(client)


def demo():
    """Show the same fictional snapshot to two independently scoped clients."""
    directory = OperationDirectory(manifest(), {
        "service": "paos.local.intent", "version": "1.0.0", "standard": "status-v1",
        "deployment": DEPLOYMENT, "compact_score": 50, "context_score": 66,
    })
    query = {"method": "service.search",
             "params": {"directory_ref": DIRECTORY, "category": CATEGORY, "limit": 1}}
    for client in (Client.BUILTIN, Client.THIRD_PARTY):
        row, = directory.search(client, query)["result"]["items"]
        key = DIRECTORY, row["listing_ref"], row["revision"]
        details = directory.describe(client, *key)
        for name, op in details["operations"].items():
            profiles = [(p["profile"], p["score"]) for p in op["profiles"]]
            print(client.value, name, op["min_score"], profiles)
        try:
            directory.check_invocation(client, *key, "standard")
        except PermissionError:
            print(client.value, "invocation denied")
        else:
            raise RuntimeError("unexpected invocation grant")
    directory.revoke_intent(Client.BUILTIN, "standard")
    remaining = directory.describe(Client.BUILTIN, DIRECTORY, REF, REVISION)
    print("remaining", list(remaining["operations"]))
    directory.revoke_intent(Client.BUILTIN, "precise")
    for client in (Client.BUILTIN, Client.THIRD_PARTY):
        print(client.value, "visible", len(directory.search(client, query)["result"]["items"]))


if __name__ == "__main__":
    demo()
