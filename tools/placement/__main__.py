"""Run only the checked-in WP-033 scenarios."""

import argparse
import json
import sys

from .planner import FIXTURE, plan, replay


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # Never reflect rejected arguments into logs.
        self.exit(2, "Invalid simulation request. See --help.\n")


def main(argv=None):
    parser = Parser(prog="python -m tools.placement", allow_abbrev=False,
                    description="Offline fictional selection only. No dispatch or billing.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--all", action="count", help="Replay the complete table")
    mode.add_argument("--case", type=int, action="append", metavar="N", help="One-based example")
    mode.add_argument("--operation", action="append", choices=tuple(FIXTURE["operations"]))
    parser.add_argument("--coding", type=int, action="append", metavar="N", help="Coding target for plan")
    args = parser.parse_args(argv)
    if ((args.all or 0) > 1 or (args.coding and not args.operation)
            or any(values and len(values) > 1 for values in (args.case, args.operation, args.coding))):
        parser.error("conflicting arguments")
    try:
        if args.all:
            results = [replay(i + 1) for i in range(len(FIXTURE["cases"]))]
        elif args.case:
            results = [replay(args.case[0])]
        else:
            results = [plan(args.operation[0], args.coding[0] if args.coding else None)]
    except ValueError:
        parser.error("invalid example")
    json.dump({"simulation_only": True, "decisions": results}, sys.stdout, sort_keys=True)
    print()


if __name__ == "__main__":
    main()
