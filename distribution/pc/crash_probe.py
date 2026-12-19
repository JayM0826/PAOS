"""Exercise automatic VT recovery on a separate test USB. / 独立故障镜像的自动文本恢复。"""
import json
from pathlib import Path
import re
import subprocess
import tempfile

if __package__:
    from .boot_test import EFI, IMAGE, digest, regular, require, sample, source_evidence
    from . import visual
else:
    from boot_test import EFI, IMAGE, digest, regular, require, sample, source_evidence
    import visual


FIXTURE = "distribution/pc/crash_fixture.c"
READ = "PC READ count=1 source=/proc/meminfo"
FAULT = ["PC TEST RENDER SIGBUS", "PC TEST REAP SIGBUS"]


def table(path):
    require(regular(path) <= 1024 * 1024, "oversized build record")
    entries = {}
    for line in path.read_text("ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([a-zA-Z0-9_+./-]+)", line)
        require(match and match[2] not in entries, "ambiguous build record")
        entries[match[2]] = match[1]
    return entries


def compare(original, probe):
    inputs = table(original / "inputs.sha256")
    fault = table(probe / "inputs.sha256")
    require(FIXTURE not in inputs and "distribution/pc/ui.c" in inputs
            and fault.pop(FIXTURE, None) == digest(Path(FIXTURE)) and inputs == fault,
            "unexpected crash fixture inputs")
    base = table(original / "components.sha256")
    test = table(probe / "components.sha256")
    guest = "./bin/guest"
    require(guest in base and guest in test and base.pop(guest) != test.pop(guest)
            and "./init" in base and "./bin/paos" in base and base == test,
            "only the test guest may differ")
    return "distribution/pc/query.c" in inputs


def verify_log(lines, query):
    prefix = [EFI, "PC STORAGE BEGIN mounts=0 swap=0 state=tmpfs", "PC READY", "PC GUI", "PC HOME"]
    prefix += ([READ] if query else []) + FAULT + ["PC TEXT"]
    require(len(lines) == len(prefix) + 9 and lines[:len(prefix)] == prefix,
            "incomplete crash evidence or unexpected restart")
    line = lines[len(prefix)]
    require(line.startswith("PC DEVICE ") and sample(line)["id"] == 1, "lost initial sample")
    require(lines[len(prefix)+1:] == ["PC TEXT", line, "PC TEXT", "PC TASKS", "PC TEXT", "PC HOME",
                                     "PC STOP", "PC STORAGE END mounts=0 swap=0 state=tmpfs"],
            "unexpected navigation, new read or missing shutdown")
    return sample(line)


def exercise(vm, query):
    vm.ready()
    source = source_evidence(vm)
    require(vm.mode == "PC GUI", "crash test requires functioning graphics")
    before = vm.shot("crash-home")
    visual.frame(before, True)
    visual.displayed(before, "Local session", 24, 260, 440)

    def expect(marker):
        require(vm.wait("PC ") == marker, "unexpected crash sequence, expected " + marker)

    # Never press T. Require the parent's observation of real signal termination.
    vm.key("1")
    for marker in ([READ] if query else []) + FAULT + ["PC TEXT"]:
        expect(marker)
    device = vm.wait("PC ")
    require(device.startswith("PC DEVICE ") and sample(device)["id"] == 1, "lost initial sample")
    text = vm.shot("crash-device")
    visual.frame(text, False)
    visual.changed(before, text)
    vm.key("1")
    expect("PC TEXT")
    expect(device)
    for key, page in (("2", "tasks"), ("0", "home")):
        vm.key(key)
        expect("PC TEXT")
        expect("PC " + page.upper())
        frame = vm.shot("crash-text-" + page)
        visual.frame(frame, False)
        visual.changed(text, frame)
        text = frame
    vm.shutdown()
    retained = verify_log([s for s in vm.lines() if s.startswith("PC ")], query)
    require(retained == sample(device), "serial evidence changed")
    return dict(source, fault="SIGBUS", signal_observed=True, automatic_text=True,
                keys="1120q", sample=retained, shutdown="guest-shutdown")


def run(image, evidence, VM):
    """Keep the primary read-only. Only diagnostics leave the temporary build."""
    regular(image)
    original = digest(image)
    with tempfile.TemporaryDirectory(dir="/tmp") as folder:
        probe = Path(folder).resolve()
        subprocess.run(["bash", "distribution/pc/build.sh", str(probe), "/inputs/paos",
                        "--probe-crash"], check=True, timeout=180)
        query = compare(image.parent, probe)
        disk = probe / IMAGE
        regular(disk)
        stamp = digest(disk)
        require(stamp != original, "expected distinct fault image")
        with VM(disk, evidence, "crash") as vm:
            report = exercise(vm, query)
        require(digest(disk) == stamp and digest(image) == original, "USB image changed")
    report.update(image_sha256=original, probe_image_sha256=stamp, physical="not_run")
    with (evidence / "crash.json").open("x", encoding="ascii") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
