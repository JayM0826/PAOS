"""Submit a local, offline temperature request through the PAOS pilot client."""

import argparse
import json
from pathlib import Path
import subprocess
import sys


TEMPERATURE_PROMPTS = {
    "show the temperature",
    "what is the temperature",
    "read the temperature",
    "查询温度",
    "读取温度",
    "现在多少度",
}


def report_unavailable(message, *, retryable):
    json.dump({"code": "UNAVAILABLE", "message": message, "retryable": retryable}, sys.stderr)
    sys.stderr.write("\n")
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin-dir", type=Path, required=True, help="trusted PAOS binary directory")
    parser.add_argument("--socket", type=Path, required=True, help="private PAOS daemon socket")
    parser.add_argument("--grant", required=True, help="grant ID supplied by the local operator")
    parser.add_argument("--run", required=True, help="existing PAOS run ID")
    parser.add_argument("--invocation", required=True, help="invocation ID to reuse on retry")
    parser.add_argument("--key", required=True, help="idempotency key to reuse on retry")
    parser.add_argument("prompt", help='for example, "What is the temperature?" or "查询温度"')
    args = parser.parse_args()
    if len(args.prompt) > 160:
        parser.error("the offline prompt may contain at most 160 characters")
    prompt = " ".join(args.prompt.casefold().split()).rstrip(".?!。？！")
    if prompt not in TEMPERATURE_PROMPTS:
        parser.error("the offline pilot supports a temperature read")
    if not args.socket.is_absolute():
        parser.error("--socket must be an absolute path")

    # The operator selects the installed client and supplies the existing IDs.
    # Only the daemon interprets the request against current PAOS authorization.
    command = (
        args.bin_dir.absolute() / "paos-locald", "call", args.socket,
        args.grant, args.run, args.invocation, args.key,
    )
    try:
        return subprocess.run(
            command, stdin=subprocess.DEVNULL, timeout=10, check=False
        ).returncode
    except subprocess.TimeoutExpired:
        return report_unavailable(
            "The local client timed out. Retry with the same invocation ID and key.",
            retryable=True,
        )
    except OSError:
        return report_unavailable("Could not start the trusted PAOS local client.", retryable=False)


if __name__ == "__main__":
    raise SystemExit(main())
