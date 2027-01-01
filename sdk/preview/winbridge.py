"""Windows operator UI to a private WSL console. / Windows 操作台连接私有 WSL。"""
import json
from pathlib import Path
import subprocess
import sys


class Bridge:
    def __init__(self, bundle, distribution, session, resume=False):
        self.cmd = ["pwsh", "-NoProfile", "-NonInteractive", "-File",
                    str(Path(bundle).resolve() / "Start-PAOS.ps1"),
                    "-Distribution", distribution, "-Session", session, "-Wire"]
        if resume:
            self.cmd.append("-Resume")
        self.ready = False

    def __enter__(self):
        self.proc = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     text=True, encoding="ascii")
        if self.proc.stdout.readline().strip() != "READY":
            self.proc.communicate()
            raise RuntimeError("no WSL handshake")
        self.ready = True
        return self

    def call(self, *args):
        if not self.ready:
            raise EOFError
        self.ready = False
        self.proc.stdin.write(json.dumps(args) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise EOFError
        result = json.loads(line)
        self.ready = args != ("quit",)
        return result

    def __exit__(self, *exc):
        try:
            if self.ready:
                self.call("quit")
        finally:
            self.proc.communicate()
        if self.proc.returncode and not exc[0]:
            raise RuntimeError("WSL session ended unexpectedly")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from controller import Controller
    from desktop import launch
    with Bridge(Path(__file__).resolve().parents[1], sys.argv[1], sys.argv[2],
                sys.argv[3] == "True") as vm:
        launch(Controller(vm))
