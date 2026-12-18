"""Verify the dedicated split-account boot independently of archived suites."""
import json
from pathlib import Path
import re
import sys

from console_driver import revoked, unique_object
from verify import read_boot, require


ORDER = "start initial first charged server other unchanged probe retry replayed revoked finish final".split()
PROFILE = dict(service=1101, client=1102, other=1103, group=1200, read="EACCES")
SERVER = "The local daemon socket path is unavailable or its directory permissions are not authorized."
OTHER = ("The local handshake did not complete. Back off and retry with the same invocation "
         "ID and idempotency key.")


def check(records, boot):
    require(list(records) == ORDER, "unexpected account sequence")
    require(records["probe"] == {"boot": str(boot), "read": "EOF"}, "missing current peer EOF")
    require(records["start"] == records["finish"] == PROFILE, "account isolation")
    for key, code, message, retry in (("server", "PERMISSION_DENIED", SERVER, False),
                                      ("other", "UNAVAILABLE", OTHER, True)):
        error = records[key]
        corr = error["correlation_id"]
        require(re.fullmatch(r"corr:client-[0-9]{1,21}", corr)
                and error["retryable"] is retry
                and error == dict(code=code, message=message, retryable=retry, correlation_id=corr),
                "unexpected identity failure")
    require(revoked(records["revoked"]), "revoked replay disclosed data")
    reading = dict(temperature=25.3, unit="celsius", simulated=True)
    for key, replay in (("first", False), ("retry", True)):
        receipt = records[key]
        require(receipt == dict(run_id="run:boot", invocation_id="inv:boot",
                                result=reading, replayed=replay)
                and receipt["result"]["simulated"] is True and receipt["replayed"] is replay,
                "invalid receipt or reading")
    for key in ("initial", "charged", "unchanged", "replayed", "final"):
        for field in ("consumed_calls", "completed_invocations", "revoked_grants"):
            value = records[key][field]
            expected = int(key == "final" if field == "revoked_grants" else key != "initial")
            require(type(value) is int and value == expected, "unexpected quota or completion")
    charged = records["charged"]
    require(charged["audit_records"] == 3 and records["unchanged"] == charged
            and records["replayed"] == dict(charged, audit_records=4)
            and records["final"] == dict(charged, audit_records=6, revoked_grants=1),
            "unexpected audit or state change")


def verify_accounts(arch, evidence):
    path = evidence / "accounts.log"
    boot, records = read_boot(path, "accounts", set(ORDER), arch=arch)
    lines = path.read_bytes().replace(b"\r\n", b"\n").decode("ascii")
    require("\r" not in lines, "embedded carriage return")
    tags = [line for line in lines.splitlines() if line.startswith("PAOS_")]
    require(len(tags) == len(ORDER) + 6 and tags[-1] == "PAOS_PASS accounts", "unexpected markers")
    for line, key in zip(tags[5:-1], ORDER):
        require(line.startswith("PAOS_JSON " + key + " "), "record order")
        json.loads(line.split(" ", 2)[2], object_pairs_hook=unique_object)
    check(records, boot)
    print(f"PASS {arch} accounts 1101/1102, 1103 handshake closed, EACCES, one charge, REVOKED")


if __name__ == "__main__":
    verify_accounts(sys.argv[1], Path(sys.argv[2]))
