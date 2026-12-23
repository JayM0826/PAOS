"""Link a new transport to a stopped, pinned lab identity.
在已固定摘要的停机卷内将新通信凭据关联至原身份。此记录本身不授予权限。
"""
from hashlib import sha256
import json
import re


def wire(role, data):
    domain = sha256(data["ca.crt"]).hexdigest()
    binding = "|".join(("resident-v1", role, domain, sha256(data["peer.crt"]).hexdigest(),
                        sha256(data["pins.json"]).hexdigest()))
    return domain, sha256(binding.encode("ascii")).hexdigest()


def encode(role, domain, enrollment, wire_domain, wire_enrollment):
    if (type(role) is not str or role not in ("desktop", "edge")
            or domain == wire_domain or enrollment == wire_enrollment
            or not all(type(v) is str and re.fullmatch("[0-9a-f]{64}", v)
                       for v in (domain, enrollment, wire_domain, wire_enrollment))):
        raise ValueError("invalid identity transition")
    record = dict(schema="paos.anchor.v1", role=role, domain=domain, enrollment=enrollment,
                  wire_domain=wire_domain, wire_enrollment=wire_enrollment)
    return (json.dumps(record, sort_keys=True) + "\n").encode("ascii")


def resolve(raw, role, wire_domain, wire_enrollment):
    record = json.loads(raw)
    if type(record) is not dict:
        raise ValueError("invalid identity reference")
    prior = record.get("domain"), record.get("enrollment")
    if raw != encode(role, *prior, wire_domain, wire_enrollment):
        raise ValueError("unmatched identity reference")
    return prior
