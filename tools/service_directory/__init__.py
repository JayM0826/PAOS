"""Offline WP-053A publication and discovery. No listener, real grants or dispatch."""

from copy import deepcopy
from enum import Enum
from uuid import uuid4

from tools.placement import planner
from tools.verify_wp033_directory import APPROVED, EXPIRES, LOOKUP, NOW, ROW, snapshot


class Client(Enum):
    """Test harness roles. No identity or permission comes from a request."""
    PUBLISHER = "dev"
    BUILTIN = "system-client"
    THIRD_PARTY = "independent-client"


DIRECTORY, EDITOR, REVISION, OPERATION, DESTINATION, VERSION = ROW
CATEGORY = "code.edit"
EXPIRES_AT = int(EXPIRES.timestamp())
START = int(NOW.timestamp())
_OMITTED = object()


def check_submission(client, body, *, now=START):
    """One fictional publisher, directory and reviewed WP-033 revision."""
    if client is not Client.PUBLISHER:
        raise PermissionError("publisher required")
    if not planner.valid_listing(body):
        raise ValueError("invalid declaration")
    if (type(now) is not int or not START <= now < EXPIRES_AT
            or snapshot(body) != APPROVED):
        raise PermissionError("new publication review required")


def _entry(ref, revision, name, declaration):
    summary = {
        "listing_ref": ref, "revision": revision, "provider_ref": "provider:dev",
        "category": CATEGORY, "label": name, "expires_at": EXPIRES.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "provider_identity": "unverified", "sponsored": False,
    }
    # Discovery exposes neither publisher-private fields nor authority to invoke.
    details = {k: deepcopy(declaration[k]) for k in ("listing", "revision", "operations")}
    return summary, details


class Directory:
    """Fixed in-memory snapshot. Only the harness may narrow the simulated grants."""

    # Standalone snapshots have no clock. A review tracks one time per instance.
    _last_time = None

    def _time(self, now):
        if now is _OMITTED:
            return START if self._last_time is None else self._last_time
        if type(now) is not int or (self._last_time is not None and now < self._last_time):
            raise PermissionError("invalid directory time")
        return now

    def __init__(self):
        editor = planner.EXCHANGE["listing"]
        check_submission(Client.PUBLISHER, editor)
        # Only the first entry has a reviewed binding to a placement request.
        reader = {"listing": "reader", "revision": "r1", "publisher": "dev",
                  "audience": "team", "operations": {"open": {"dependency": "none"}}}
        private = reader | {"listing": "private", "audience": "private"}
        if not all(map(planner.valid_listing, (reader, private))):
            raise ValueError("invalid directory fixture")
        rows = [
            _entry(EDITOR, REVISION, "Example editor", editor),
            _entry("listing:hidden", 1, "Private editor", private),
            _entry("listing:reader", 2, "Example reader", reader),
        ]
        self._rows = {(item["listing_ref"], item["revision"]): (item, full) for item, full in rows}
        permitted = frozenset({(EDITOR, REVISION), ("listing:reader", 2)})
        self._grants = {client: permitted for client in (Client.BUILTIN, Client.THIRD_PARTY)}
        self._pages = {}
        self._invocation_grants = frozenset()  # Neither lookup client has one.

    def withdraw(self, publisher, directory, ref, revision, *, now=_OMITTED):
        """Harness supplies the sole reviewed publisher independently of the key."""
        now = self._time(now)
        if (publisher is not Client.PUBLISHER
                or type(directory) is not str or directory != DIRECTORY
                or type(ref) is not str or ref != EDITOR
                or type(revision) is not int or revision != REVISION
                or not START <= now < EXPIRES_AT
                or (ref, revision) not in self._rows):
            raise PermissionError("withdrawal unavailable")
        if self._last_time is not None:
            self._last_time = now
        del self._rows[ref, revision]
        # Offset continuations belong to the old snapshot, including other clients'.
        self._pages.clear()

    def revoke(self, client):
        self._grants.pop(client, None)
        self._pages.pop(client, None)

    def _allowed(self, client, now):
        now = self._time(now)
        if self._last_time is not None:
            self._last_time = now
        if (not isinstance(client, Client) or client not in self._grants
                or not START <= now < EXPIRES_AT):
            raise PermissionError("lookup unavailable")
        return self._grants[client]

    def search(self, client, query, *, now=_OMITTED):
        allowed = self._allowed(client, now)
        if (not LOOKUP.is_valid(query) or query["method"] != "service.search"
                or "params" not in query):
            raise ValueError("invalid search")
        params = query["params"]
        limit = params["limit"]
        if type(limit) is not int or params["directory_ref"] != DIRECTORY:
            raise ValueError("unsupported search")
        key = (DIRECTORY, params["category"], limit)
        start = 0
        if "cursor" in params:
            page = self._pages.get(client)
            if page is None or page[:2] != (params["cursor"], key):
                raise PermissionError("invalid continuation")
            start = page[-1]
        rows = [item for ref, (item, _) in self._rows.items()
                if ref in allowed and item["category"] == params["category"]]
        stop = start + limit
        result = {"directory_ref": DIRECTORY, "items": deepcopy(rows[start:stop])}
        if stop < len(rows):
            # At most one outstanding continuation per test client. The opaque
            # handle carries no grant, identity, filter or private row count.
            cursor = f"page:{uuid4().hex}"
            self._pages[client] = (cursor, key, stop)
            result["next_cursor"] = cursor
        response = {"method": "service.search", "result": result}
        if not LOOKUP.is_valid(response):
            raise ValueError("invalid fixture response")
        return response

    def describe(self, client, directory, ref, revision, *, now=_OMITTED):
        allowed = self._allowed(client, now)
        if (directory != DIRECTORY or type(ref) is not str or type(revision) is not int
                or (ref, revision) not in allowed or (ref, revision) not in self._rows):
            raise PermissionError("listing unavailable")
        return deepcopy(self._rows[(ref, revision)][1])

    def check_invocation(self, client, directory, ref, revision, operation, *, now=_OMITTED):
        self.describe(client, directory, ref, revision, now=now)
        if (client, directory, ref, revision, operation) not in self._invocation_grants:
            raise PermissionError("no invocation grant")

    def _reviewed_entry(self, client, directory, ref, revision, *, now):
        now = self._time(now)
        entry = self.describe(client, directory, ref, revision, now=now)
        reviewed = planner.EXCHANGE["listing"]
        check_submission(Client.PUBLISHER, reviewed, now=now)
        expected = {k: reviewed[k] for k in ("listing", "revision", "operations")}
        if snapshot(entry) != snapshot(expected):
            raise PermissionError("no reviewed operation binding")
        return entry

    def placement_request(self, client, directory, ref, revision, operation, *, now=_OMITTED):
        """Use the one explicit offline mapping. This confers no execution rights."""
        entry = self._reviewed_entry(client, directory, ref, revision, now=now)
        if ((directory, ref, revision, operation, entry["listing"], entry["revision"]) != ROW
                or operation not in entry["operations"]):
            raise PermissionError("no reviewed operation binding")
        request = {"listing": DESTINATION, "revision": VERSION, "operation": operation}
        if not planner.valid("request", request):
            raise ValueError("invalid placement fixture")
        return request
