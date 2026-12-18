"""Narrow a fictional placement over time. No provider or invocation path."""

from tools.placement import planner
from tools.service_directory import DIRECTORY, EDITOR, OPERATION, REVISION, START, Directory


class PlacementReview:
    """One isolated directory and one set of restrictions shared across its clients."""

    def __init__(self):
        self.directory = Directory()
        self.directory._last_time = START
        self._unavailable = set()
        self._no_transfer = set()

    def narrow(self, *, revoked=(), offline=(), denied_egress=()):
        """Restrictions persist for this review. No operation restores eligibility."""
        for group in (revoked, offline, denied_egress):
            if (type(group) not in (tuple, list)
                    or any(type(name) is not str or name not in planner.LOCATIONS for name in group)):
                raise ValueError("unknown fixture restriction")
        self._unavailable.update(revoked)
        self._unavailable.update(offline)
        self._no_transfer.update(denied_egress)

    def _advance(self, now):
        if type(now) is not int or now < self.directory._last_time:
            raise ValueError("invalid or decreasing fixture clock")
        self.directory._last_time = now

    def select(self, client, *, now):
        """Read the binding and ratings again, even when the clock has not advanced."""
        self._advance(now)
        request = self.directory.placement_request(
            client, DIRECTORY, EDITOR, REVISION, OPERATION, now=now,
        )
        return planner.evaluate_directory_request(
            request, now=now, revoked=tuple(self._unavailable),
            denied_egress=tuple(self._no_transfer),
        )

    def synthetic_suggest(self, client, *, now):
        """Fixed harness comparison only. Never expose a new placement mapping."""
        self._advance(now)
        entry = self.directory._reviewed_entry(client, DIRECTORY, EDITOR, REVISION, now=now)
        request = planner._request("suggest")
        if (request["listing"] != entry["listing"] or request["revision"] != entry["revision"]
                or "suggest" not in entry["operations"] or not planner.valid("request", request)):
            raise PermissionError("unavailable comparison")
        planner._review()
        # Fixed fictional upfront units for this comparison only. Copy on every call.
        profiles = planner.FIXTURE["profiles"].copy()
        profiles["local-v1"] = profiles["local-v1"] | {"expected_total": 4000, "max_charge": 4000}
        policy = planner.FIXTURE["policy"]
        policy = policy | {"egress": [k for k in policy["egress"] if k not in self._no_transfer]}
        return planner._select(
            entry["operations"]["suggest"], request, policy,
            {k: v for k, v in profiles.items() if k not in self._unavailable},
            now=now, registry=planner.RegistryFixture.DIRECTORY,
        )
