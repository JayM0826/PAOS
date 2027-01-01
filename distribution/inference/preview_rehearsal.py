"""Offline Full VM with a synthetic model response. / 仅用合成模型回包的 Full 联验。"""
from argparse import ArgumentParser
from contextlib import ExitStack
from hashlib import file_digest
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sdk.preview.controller import Controller
from sdk.preview.live import Console
from . import preview_plan as p, provider, trial_service as trial


def rehearse(bundle, session):
    session.mkdir(mode=0o700)
    with ExitStack() as stack:
        for obj, name in ((socket, "getaddrinfo"), (socket.socket, "connect")):
            stack.enter_context(patch.object(obj, name, side_effect=AssertionError))
        stack.enter_context(patch.object(trial.operator, "_read_key", return_value="dummy"))
        msg = dict(role="assistant", content="memory")
        packet = dict(model=p.plan_trial.MODEL, usage=dict(prompt_tokens=80, completion_tokens=1),
                      choices=[dict(index=0, finish_reason="stop", message=msg)])
        post = stack.enter_context(patch.object(provider, "_post", return_value=json.dumps(packet).encode()))
        stack.enter_context(patch("builtins.input", side_effect=lambda line: line[:-3]))
        root = Path(stack.enter_context(TemporaryDirectory())).resolve()
        target = p.Target(p.plan_trial.ENDPOINT, p.plan_trial.MODEL, "fixture", 1000, 2000)
        grant = trial.Approval(p.quote(target)["config"], 1, 320, "offline", str(root / "ledger"),
                               str(root / "unused"), True, True)
        pins = []
        with Console(bundle, session) as vm:
            for app in ("monitor", "process"):
                path = bundle / "examples" / (app + ".paos")
                with path.open("rb") as stream:
                    pin = file_digest(stream, "sha256").hexdigest()
                if not vm.call("install", str(path), pin)["ok"]:
                    raise RuntimeError("install rejected")
                pins.append(pin)
            p._session(Controller(vm, choose=p.chooser(target, grant)), *pins)
            post.assert_called_once()
        print(json.dumps({"model": "synthetic", "external_calls": 0, "guest": "Full"}))


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("session", type=Path)
    args = parser.parse_args()
    rehearse(args.bundle.resolve(strict=True), args.session.absolute())
