"""One boot entry for the isolated UEFI demonstration. / 隔离 UEFI 联验的统一入口。"""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import time
from contextlib import closing

if __package__:
    from . import jobs
    from .service import Service, log
else:
    import jobs
    from service import Service, log


def expect(expected, actual):
    if actual != expected:
        raise ValueError("unexpected operation or reply")


def panel(phase):
    subprocess.run(["/usr/bin/python3", "-EsB", "/fabric/panel.py", phase],
                   stdin=subprocess.DEVNULL, cwd="/", close_fds=True, timeout=8, check=True)


def settle(service, needed):
    # Keep announcing long enough for a later booting peer to see us as well.
    # 双方均有机会收到广播后，再发起认证。
    stable = time.monotonic()
    while time.monotonic() - stable < 1.2:
        if not needed <= service.tick():
            stable = time.monotonic()


def ready(service):
    # A fresh authenticated probe before an optional QMP link interruption.
    # 仿真断网前先核实服务，恢复后再建立全新连接。
    needed = {"edge", "server"}
    settle(service, needed)
    service.call("server", "probe", "PROBE 1", lambda reply: expect("READY 1", reply))
    log("READY desktop")
    panel("READY")
    end = time.monotonic() + 9
    lost = False
    while True:
        peers = service.tick()
        if "server" not in peers:
            if not lost:
                log("LOST server")
                lost = True
        elif needed <= peers and (lost or time.monotonic() >= end):
            if lost:
                settle(service, needed)
                log("REJOIN server")
            return


def desktop(service):
    ready(service)
    sample = service.call("edge", "sample", "READ 1", jobs.parse_sample)
    log(sample)
    total, available = jobs.parse_sample(sample)
    status = "LOW" if available * 5 < total else "NORMAL"
    result = service.call("server", "classify", sample,
                          lambda reply: expect("RESULT 1 " + status, reply))
    log(result)
    ack = service.call("edge", "display", result,
                       lambda reply: expect("ACK 1 " + status, reply))
    log(ack)
    service.revoke("server")
    panel(status)
    time.sleep(2)  # keep the final frame visible for capture


def server(service):
    def probe(request):
        expect("PROBE 1", request)
        return "READY 1"

    def classify(request):
        jobs.parse_sample(request)
        log(request)
        result = jobs.classify(request)
        log(result)
        return result

    service.serve("probe", probe)
    service.serve("classify", classify)
    service.revoke("desktop")


def edge(service):
    expected = None

    def read(request):
        nonlocal expected
        expect("READ 1", request)
        sample = jobs.sample()
        total, available = jobs.parse_sample(sample)
        expected = "LOW" if available * 5 < total else "NORMAL"
        log(sample)
        return sample

    def display(request):
        expect(expected, jobs.parse_result(request))
        response = jobs.display(request, before_write=lambda: service.check("desktop"))
        log(response)
        return response

    service.serve("sample", read)
    service.serve("display", display)


def main(role):
    if (os.getuid(), os.getgid()) != (1101, 1101):
        raise PermissionError("guest account required")
    with closing(Service(role)) as service:
        session = hashlib.sha256(Path("/state/ca.crt").read_bytes()).hexdigest()[:16]
        Path("/state/peer.key").unlink()
        log(f"BOOT {role} {session}")
        try:
            {"desktop": desktop, "edge": edge, "server": server}[role](service)
            if not service.budget.complete():
                raise RuntimeError("incomplete operation")
        except Exception as exc:
            # Do not resend an uncertain invocation or disclose peer input.
            outcome = "UNKNOWN" if service.budget.pending else "STOPPED"
            log(f"{outcome} {role} {type(exc).__name__}")
            return 1
        log("DONE " + role)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1]))
    except Exception as exc:
        log("START_FAILED " + type(exc).__name__)
        sys.exit(1)
