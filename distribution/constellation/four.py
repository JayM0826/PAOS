"""One detached Desktop task, three Linux guests and an ARM indicator.
桌面面板退出后，由三个 Linux 访客和一个 ARM 指示器协作完成同一任务。

python3 -B -m distribution.constellation.four [--check] ABS_IMAGES ABS_ELF ABS_EVIDENCE
"""
import argparse
from contextlib import nullcontext
from functools import partial
import json
import os
from pathlib import Path
import sys

from distribution.forge.policy import Session
from distribution.indicator.link import Failure as IndicatorFailure, Indicator, firmware
from . import inventory, machines, run as desktop


REPORT = "four.json"
RECEIPT = "receipt.json"
SCREENS = {scene + ".png" for scene in desktop.SCENES}


class Relay(desktop.Relay):
    """Keep panel lifetime, PID checks and Linux poweroff in the original dialogue.
    复用三机流程，保留面板生命周期、进程标识与关机检查。
    """

    def __init__(self, *, guests=None, elf=None, elf_sha256=None, replay=None):
        super().__init__(guests, replay)
        self.elf = elf
        self.elf_sha256 = elf_sha256

    def dialogue(self):
        machines.require(not self.events, "cannot reuse a relay")
        self.session = Session()
        try:
            outcome = super().dialogue()
            self.session.delivered()
            self.receipt = self._pending
            return outcome
        except Exception:
            self.session.abort()
            raise
        finally:
            self._pending = None

    def step(self, role, op, value=None):
        # STOP only ends the lab. Recheck all data sends and the result read
        # at dispatch, after waiting for the guests. / STOP 仅用于停机。
        # 等待来宾就绪后，在实际下发数据和重新查看结果时复核权限。
        guard = None
        if op == "tx" and value != "STOP":
            guard = partial(self.session.authorize, role)
        elif op == "key" and value == "r":
            guard = partial(self.session.authorize, "restore")
        return super().step(role, op, value, before_write=guard)

    def transfer(self):
        # Called once, after the panel has exited and before storing the result.
        # 仅在面板退出后、结果存储前调用一次。
        linux = self.guests
        try:
            controller = Indicator(self.elf) if linux is not None else nullcontext()
            with controller as indicator:
                if linux is not None:
                    machines.require(indicator.sha256 == self.elf_sha256, "different ELF loaded")
                    # Include the fourth stream in the relay's pre-send quiet checks.
                    # 发送前也要检查第四路串口是否有意外输出。
                    self.guests = {**linux, "micro": indicator}
                self.expect("micro", "READY MICRO")
                self.session.start()
                total, available, pressure, result = super().transfer()
                self.step("micro", "tx", self.session.decide(total, available, pressure))
                self._pending = self.session.confirm(self.step("micro", "rx"))
                self.step("micro", "tx", "STOP")
                self.expect("micro", "BYE MICRO")
        finally:
            self.guests = linux
        return total, available, pressure, result


def encode(data):
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("ascii")


def inputs(images, elf):
    inventory.check(images)
    return machines.inputs(images), machines.sha(firmware(elf))


def badges(pngs, pressure):
    """Verify the panel.c state dot even on a verifier without the guest font.
    离线环境可能没有来宾字体，仍须核对面板状态灯，防止交换非黑画面。
    """
    colors = {"ready": (173, 190, 211), "pending": (131, 186, 255),
              "restored": (255, 198, 114) if pressure == "LOW" else (87, 225, 197)}
    for scene, color in colors.items():
        frame = desktop.decode(pngs[scene + ".png"])
        w = min(frame.width, frame.height * 4 // 3)
        h = w * 3 // 4
        x = (frame.width - w) // 2 + 814 * w // 1024
        y = (frame.height - h) // 2 + 133 * h // 768
        # Allow RGB565 quantization. / 兼容 RGB565 量化。
        machines.require(all(abs(a - b) <= 8 for a, b in zip(frame.getpixel((x, y)), color)),
                         scene + " unexpected panel state")


def report(digests, relay, outcome, *, exact):
    linux, arm = digests
    resolution = desktop.pixels(relay.pngs, outcome["total_kib"], outcome["available_kib"],
                                outcome["pressure"], exact=exact)
    return dict(schema="paos.constellation.four.v1", network="none", physical="not_run",
                roles=[*machines.ROLES, "micro"], keys="sxrq", accelerator="tcg",
                linux=dict(boot="direct-kernel", architecture="x86_64", machine="q35",
                           memory_mib=machines.MEMORY),
                micro=dict(boot="elf", machine="mps2-an385", cpu="cortex-m3", memory="board-default"),
                images_sha256=linux, elf_sha256=arm, transcript=relay.events, outcome=outcome,
                resolution=resolution, screens_sha256={k: machines.sha(v) for k, v in relay.pngs.items()},
                receipt_sha256=machines.sha(encode(relay.receipt)))


def check(digests, evidence):
    machines.require({p.name for p in evidence.iterdir()} == SCREENS | {REPORT, RECEIPT},
                     "unexpected evidence set")
    data = json.loads(machines.read(evidence / REPORT, 32768).decode("ascii"),
                      object_pairs_hook=machines.unique)
    machines.require(type(data) is dict and type(data.get("transcript")) is list, "missing transcript")
    relay = Relay(replay=data["transcript"])
    outcome = relay.dialogue()
    # Compare exact receipt bytes. Reject duplicate fields and type substitutions
    # even when someone also updated the hash. / 严格复算回执，换摘要也不能绕过字段和类型校验。
    machines.require(machines.read(evidence / RECEIPT, 1024) == encode(relay.receipt), "invalid receipt")
    relay.pngs = {name: machines.read(evidence / name, 16 * machines.MIB) for name in SCREENS}
    machines.require(encode(data) == encode(report(digests, relay, outcome, exact=False)), "evidence mismatch")
    badges(relay.pngs, outcome["pressure"])
    # Let offline viewers reuse the verified bytes without reopening the files.
    # 离线查看器直接使用已复核的内容，不再重读文件。
    return data, relay.receipt, relay.pngs


def run(images, elf, evidence, offline=False):
    for folder in (images, evidence):
        machines.local(folder, directory=True)
    machines.local(elf)
    machines.require(not images.is_relative_to(evidence) and not evidence.is_relative_to(images)
                     and not elf.is_relative_to(evidence), "separate inputs and evidence required")
    digests = inputs(images, elf)
    if offline:
        return check(digests, evidence)
    machines.require(sys.platform == "linux" and os.geteuid() != 0 and not any(evidence.iterdir()),
                     "use an unprivileged Linux user and empty evidence directory")
    with machines.fleet(images, machines.ROLES, desktop.Guest) as guests:
        relay = Relay(guests=guests, elf=elf, elf_sha256=digests[1])
        outcome = relay.dialogue()
    machines.require(inputs(images, elf) == digests, "guest inputs changed during execution")
    data = report(digests, relay, outcome, exact=True)
    for name, contents in {**relay.pngs, RECEIPT: encode(relay.receipt), REPORT: encode(data)}.items():
        with (evidence / name).open("xb") as stream:
            stream.write(contents)
    return check(digests, evidence)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("images", type=Path)
    parser.add_argument("elf", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--check", action="store_true", help="offline consistency only / 仅离线复核")
    args = parser.parse_args()
    try:
        _, receipt, _ = run(args.images, args.elf, args.evidence, args.check)
    except (machines.Failure, IndicatorFailure) as error:
        raise SystemExit("FAIL constellation four " + str(error)) from None
    except Exception as error:
        raise SystemExit("FAIL constellation four " + type(error).__name__) from None
    mode = "offline consistency only" if args.check else "QEMU desktop edge server micro sxrq"
    print("PASS constellation four", mode, receipt["ack"])


if __name__ == "__main__":
    main()
