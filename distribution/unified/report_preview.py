"""Quote a verified Edge observation from a stopped pair. / 从停机卷对核验并报价 Edge 观测。"""

from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
import re
import sys

from ..constellation.machines import require
from ..inference import report_service, trial_service
from . import audit, cutover, renew, renewal_consent as consent, reports, run


def _pressure(root, state, cli, number):
    path = root / "volumes" / "desktop.img"
    with ExitStack() as stack:
        fd, stamp = audit._snapshot(stack, path, state["pins"]["desktop"])
        record, _, history, count = audit._role(fd, "desktop", cli)
        require(record.grant is False and count == state["completed"], "report history mismatch")
        raw = audit.reader._tool(fd, "cat /users/reports.json", limit=reports.MAX_BYTES)
        rows = reports.verify(raw, record.domain, record.enrollment, history)
        require(len(rows) == count and audit._stamp(path.lstat()) == stamp, "report changed")
        return "low" if rows[number - 1]["edge_low"] else "normal"


def _selected(target, pressure, approval, state, number, bundle, root):
    proposal = report_service.run_report(target, pressure)
    digest = consent.fingerprint(dict(scope="edge-memory-v1", checkpoint=state,
                                      number=number, proposal=proposal["config"]))
    if approval is None:
        return dict(proposal, config=digest)
    trial_service.validate_approval(approval, digest, target.ceiling)
    for name in (approval.key_file, approval.ledger):
        path = Path(name)
        require(path.resolve() == path and not path.is_relative_to(root)
                and not path.is_relative_to(bundle), "separate private paths required")
    # Only the normalized flag reaches the adapter. The local selection never
    # enters the model messages. / 仅传规范化标志，选择信息不进入模型消息。
    grant = replace(approval, approve_config=proposal["config"])
    return dict(report_service.run_report(target, pressure, grant), config=digest)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["--help"]:
        print("python -m distribution.unified.report_preview BUNDLE PIN CLI ROOT NUMBER "
              "--endpoint URL --model MODEL --revision REV --input-rate N --output-rate N")
        return 0
    try:
        bundle, pin, cli, root, number, *options = args
        require(re.fullmatch("[1-9][0-9]{0,2}", number)
                and not any(arg.split("=", 1)[0] == "--pressure" for arg in options),
                "select a saved report")
        bundle, cli, root, number = Path(bundle), Path(cli), Path(root), int(number)
        renew._build(bundle, pin, cli, root)
        with run.locked(root, False):
            state = run.prior(root, pin)
            cutover.guard(root, state)
            require(state["allowed"] is False and number <= state["completed"], "unavailable")
            status = consent.inspect(root, pin)
            require(all(status[k] == v for k, v in state.items()), "checkpoint changed")
            renew._audit(root / "volumes", state["pins"], cli, state, True)
            pressure = _pressure(root, state, cli, number)

            def selected(target, flag, approval):
                cutover.guard(root, state)
                require(flag == pressure and run.prior(root, pin) == state, "selection changed")
                return _selected(target, flag, approval, state, number, bundle, root)

            return trial_service.operator_cli([*options, "--pressure", pressure], report=selected)
    except Exception:
        print("Selection stopped. Preserve pair and ledger. / 选择已停止，请保留卷对及账本。",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
