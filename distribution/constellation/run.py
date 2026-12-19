"""Three ephemeral x86_64 guests with fixed serial routes. No external RPC.
三个独立临时访客，串口仅转发本次实验的固定帧。离线校验不重跑访客或字体比对。

python3 -B distribution/constellation/run.py [--check] ABS_IMAGES ABS_EVIDENCE
"""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sys
import time

from PIL import Image, ImageChops

if __package__:
    from . import machines
else:
    import machines


SCENES = ("ready", "pending", "detached", "restored")
REPORT = "constellation.json"


class Guest(machines.Guest):
    def key(self, code):
        machines.require(self.role == "desktop" and code in ("s", "x", "r", "q"), "invalid key")
        self.qmp("send-key", keys=[{"type": "qcode", "data": code}], **{"hold-time": 70})
        time.sleep(.15)

    def capture(self, scene):
        machines.require(self.role == "desktop" and scene in SCENES, "invalid desktop scene")
        path = self.folder / (scene + ".ppm")
        time.sleep(.3)  # Let the graphical console update. / 等待帧缓冲刷新。
        self.qmp("screendump", filename=str(path))
        with Image.open(BytesIO(machines.read(path, 16 * machines.MIB)), formats=["PPM"]) as frame:
            geometry(frame)
            stream = BytesIO()
            frame.convert("RGB").save(stream, format="PNG")
            return stream.getvalue()


def geometry(frame):
    machines.require(800 <= frame.width <= 1920 and 600 <= frame.height <= 1080, "unsupported desktop resolution")


def decode(data):
    with Image.open(BytesIO(data), formats=["PNG"]) as frame:
        geometry(frame)
        machines.require(frame.mode == "RGB" and frame.n_frames == 1, "expected RGB screen")
        frame.verify()
    with Image.open(BytesIO(data), formats=["PNG"]) as frame:
        return frame.copy()


def pixels(pngs, total, available, pressure, exact):
    """Offline checks cover layout changes. The live run also verifies rendered glyphs.
    离线核对状态切换和清屏，实际仿真时还核对字形。"""
    seen = []
    for stage in SCENES:
        frame = decode(pngs[stage + ".png"])
        if stage == "detached":
            machines.require(frame.getbbox() is None, "panel was not cleared")
        else:
            machines.require(max(frame.convert("L").histogram()) < frame.width * frame.height - 512,
                             stage + " empty panel")
            if exact:
                if __package__:
                    from .test_panel import verify_frame
                else:
                    from test_panel import verify_frame
                try:
                    if stage == "restored":
                        verify_frame(frame, stage, total, available, pressure)
                    else:
                        verify_frame(frame, stage)
                except ValueError as error:
                    raise machines.Failure(stage + " glyph check failed") from error
        for earlier in seen:
            machines.require(frame.size == earlier.size, "screen dimensions changed")
            delta = ImageChops.difference(earlier, frame).convert("L")
            machines.require(sum(delta.histogram()[16:]) > 256, "stale panel screen")
        seen.append(frame)
    return list(seen[0].size)


class Relay(machines.Relay):
    def panel(self, phase):
        row = self.step("desktop", "rx")
        match = re.fullmatch(r"PANEL ([1-9][0-9]{0,6}) (0|[1-9][0-9]{0,6})", row)
        machines.require(match, phase + " missing panel state")
        node, panel = map(int, match.groups())
        machines.require(1 < node < 4194304 and 0 <= panel < 4194304 and node != panel
                         and panel != 1, phase + " invalid process IDs")
        if phase == "ready":
            self.node = node
        machines.require(node == self.node, "desktop process changed")
        return panel

    def dialogue(self):
        first = self.panel("ready")
        machines.require(first, "missing initial panel")
        self.expect("desktop", "READY DESKTOP")
        for role in ("edge", "server"):
            self.expect(role, "READY " + role.upper())
        self.step("desktop", "screen", "ready")

        self.step("desktop", "key", "s")
        machines.require(self.panel("pending") == first, "pending panel changed")
        self.expect("desktop", "REQUEST 1")
        self.step("desktop", "screen", "pending")
        self.step("desktop", "key", "x")
        machines.require(self.panel("detached") == 0, "panel still running")
        self.expect("desktop", "DETACHED 1")
        self.step("desktop", "screen", "detached")
        if self.guests is not None:
            machines.require(decode(self.pngs["detached.png"]).getbbox() is None, "panel still visible")

        total, available, pressure, result = self.transfer()
        self.step("desktop", "tx", result)
        machines.require(self.panel("stored") == 0, "panel restarted before storage")
        self.expect("desktop", "STORED 1")
        self.step("desktop", "key", "r")
        second = self.panel("restored")
        machines.require(second and second != first, "panel did not restart")
        self.expect("desktop", "RESTORED " + result.removeprefix("RESULT "))
        self.step("desktop", "screen", "restored")

        for role in ("edge", "server"):
            self.step(role, "tx", "STOP")
            self.expect(role, "BYE " + role.upper())
        self.step("desktop", "key", "q")
        machines.require(self.panel("stop") == 0, "panel not reaped")
        self.expect("desktop", "BYE DESKTOP")
        for role in machines.ROLES:
            self.step(role, "shutdown", "guest-shutdown")
        machines.require(self.replay is None or len(self.events) == len(self.replay), "extra recorded frames")
        return dict(run=1, total_kib=total, available_kib=available, pressure=pressure,
                    desktop_pid=self.node, initial_panel_pid=first, restored_panel_pid=second)


def report(digests, events, outcome, pngs, *, exact):
    resolution = pixels(pngs, outcome["total_kib"], outcome["available_kib"], outcome["pressure"], exact=exact)
    return dict(schema="paos.constellation.v1", boot="direct-kernel", architecture="x86_64",
                machine="q35", accelerator="tcg", memory_mib=machines.MEMORY, network="none",
                roles=list(machines.ROLES), physical="not_run", keys="sxrq", images_sha256=digests,
                transcript=events, outcome=outcome, resolution=resolution,
                screens_sha256={name: machines.sha(data) for name, data in pngs.items()})


def check(digests, evidence):
    expected = {name + ".png" for name in SCENES}
    machines.require({p.name for p in evidence.iterdir()} == expected | {REPORT}, "unexpected evidence set")
    data = json.loads(machines.read(evidence / REPORT, 32768).decode("ascii"), object_pairs_hook=machines.unique)
    machines.require(type(data) is dict and type(data.get("transcript")) is list, "missing transcript")
    relay = Relay(replay=data["transcript"])
    outcome = relay.dialogue()
    pngs = {name: machines.read(evidence / name, 16 * machines.MIB) for name in expected}
    replayed = report(digests, relay.events, outcome, pngs, exact=False)
    machines.require(json.dumps(replayed, sort_keys=True) == json.dumps(data, sort_keys=True),
                     "evidence mismatch")


def run(images, evidence, offline=False):
    for directory in (images, evidence):
        machines.local(directory, directory=True)
    machines.require(not evidence.is_relative_to(images) and not images.is_relative_to(evidence),
                     "separate image and evidence directories required")
    digests = machines.inputs(images)
    if offline:
        check(digests, evidence)
        return
    machines.require(sys.platform == "linux" and os.geteuid() != 0 and not any(evidence.iterdir()),
                     "use an unprivileged Linux user and empty evidence directory")
    with machines.fleet(images, machines.ROLES, Guest) as guests:
        relay = Relay(guests=guests)
        outcome = relay.dialogue()
    machines.require(machines.inputs(images) == digests, "images changed during execution")
    data = report(digests, relay.events, outcome, relay.pngs, exact=True)
    for name, png in relay.pngs.items():
        with (evidence / name).open("xb") as stream:
            stream.write(png)
    with (evidence / REPORT).open("x", encoding="ascii", newline="\n") as stream:
        json.dump(data, stream, indent=2, sort_keys=True)
        stream.write("\n")
    check(digests, evidence)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--check", action="store_true", help="offline consistency only, no guests or font comparison")
    args = parser.parse_args()
    try:
        run(args.images, args.evidence, args.check)
    except machines.Failure as error:
        raise SystemExit("FAIL constellation " + str(error)) from None
    except Exception as error:
        raise SystemExit("FAIL constellation " + type(error).__name__) from None
    print("PASS constellation " + ("offline consistency only" if args.check else
                                   "three QEMU guests sxrq panel restart guest-shutdown"))


if __name__ == "__main__":
    main()
