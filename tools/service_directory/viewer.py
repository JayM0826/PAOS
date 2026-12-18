"""Display fictional patch history only. No authentication or current grant."""

from tools.service_directory import Client


def visible(record, viewer=None):
    """Return a fresh projection for the original lookup client."""
    if ((viewer is not Client.BUILTIN and viewer is not Client.THIRD_PARTY)
            or getattr(record, "client", None) is not viewer):
        raise PermissionError("history unavailable")

    missing = object()
    result = getattr(record, "result", missing)
    configuration = getattr(record, "configuration", missing)
    ceiling = getattr(record, "max_charge", missing)
    reason = getattr(record, "reason", missing)

    # Only the fixed patch's two choices and empty outcome are displayable.
    if type(result) is str and result == "NO_MATCH":
        valid = configuration is None and ceiling is None and reason is None
    else:
        valid = (type(result) is str and result == "SELECTED"
                 and type(configuration) is str and type(ceiling) is int
                 and (configuration, ceiling) in (("a-v1-fast", 6000), ("a-v1-high", 9000))
                 and type(reason) is str and reason == "economy")
    if not valid:
        raise PermissionError("history unavailable")
    return {"result": result, "configuration": configuration,
            "max_charge": ceiling, "reason": reason}
