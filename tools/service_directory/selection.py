"""Narrow a fictional placement over time. No provider or invocation path."""

from tools.placement import planner
from tools.service_directory import DIRECTORY, EDITOR, OPERATION, REVISION, Directory


class PlacementReview:
    """One isolated directory and one set of restrictions shared across its clients."""

    def __init__(self):
        self.directory = Directory()
        self._last_time = -1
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

    def select(self, client, *, now):
        """Read the binding and ratings again, even when the clock has not advanced."""
        if type(now) is not int or now < 0 or now < self._last_time:
            raise ValueError("invalid or decreasing fixture clock")
        self._last_time = now
        request = self.directory.placement_request(
            client, DIRECTORY, EDITOR, REVISION, OPERATION, now=now,
        )
        return planner.evaluate_directory_request(
            request, now=now, revoked=tuple(self._unavailable),
            denied_egress=tuple(self._no_transfer),
        )
