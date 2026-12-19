"""One headless task over four private UARTs. / 四路私有串口上的单次无界面任务。"""
from functools import partial
import os
from pathlib import Path
import re
import select
import sys
import time

from distribution.constellation import four, machines
from distribution.constellation.machines import require
from distribution.forge import catalog, policy
from distribution.indicator import link
from distribution.mesh import discovery, schedule, secure


SERVERS = ("server-a", "server-b")
LINUX = ("edge", *SERVERS)
PEERS = (*LINUX, "micro")


def _role(peer):
    return "server" if peer in SERVERS else peer


def _manifest():
    # Bind the preassigned pipes to the Forge recipes before starting any guest.
    # 启动前按 Forge 配方核验各串口的预定角色，广播内容不能自行选角。
    require(set(discovery.SLOTS) == set(PEERS), "unexpected slot set")
    services = {service.endpoint: service for service in policy.ROUTE}
    for peer in PEERS:
        role = _role(peer)
        service = services[role]
        slot = discovery.SLOTS[peer]
        require(slot.role == service.role and slot.capability == service.capability
                and slot.greeting == "READY " + role.upper(), "slot manifest mismatch")
        catalog.resolve(slot.profile, service.target, slot.role, "none",
                        omit=("diagnostics",) if peer == "micro" else ())


def _guest(stack, peer, images, folder, deadline):
    # Two separate QMP directories and UARTs share the server image.
    # 两台服务器共用镜像，各有独立的 QMP 目录和串口。
    return machines.Guest(stack, _role(peer), images, folder, deadline)


def _memory(kind, line):
    match = re.fullmatch(kind + r" 1 ([1-9][0-9]{0,7}) (0|[1-9][0-9]{0,7})", line)
    require(match, "invalid memory frame")
    total, available = map(int, match.groups())
    require(available <= total <= machines.MEMORY * 1024, "impossible guest memory")
    return total, available


class _Relay:
    def __init__(self, guests, links):
        self.guests = guests
        self.links = links
        self.registry = discovery.Registry()
        self.events = []

    def _exchange(self, peer, line, *, reverse):
        checked = self.links.exchange(peer, line, reverse=reverse)
        require(type(checked) is str and checked == line, "changed gateway frame")
        return checked

    def _authorize(self, peer, guard):
        self.registry.require(peer)
        self.links.require(peer)
        if guard is not None:
            guard()

    def receive(self, peer, *, greeting=False, guard=None):
        raw = self.guests[peer].receive()
        if not greeting:
            self._authorize(peer, guard)
        line = self._exchange(peer, raw, reverse=True)
        if greeting:
            self.registry.observe(peer, line)
        else:
            self._authorize(peer, guard)
        self.events.append([peer, "rx", line])
        return line

    def discover(self):
        pending = {node.proc.stdout: peer for peer, node in self.guests.items()}
        require(len(pending) == len(PEERS), "missing independent serial stream")
        deadline = time.monotonic() + 150
        while pending:
            ready, _, _ = select.select(list(pending), [], [], machines.remaining(deadline))
            require(ready, "missing guest greeting")
            for stream in ready:
                self.receive(pending.pop(stream), greeting=True)
                # A readable pipe can hold a partial frame. / 可读时可能只有半帧。
                machines.remaining(deadline)

    def send(self, peer, line, *, guard, dispatch=None):
        self._authorize(peer, guard)
        checked = self._exchange(peer, line, reverse=False)

        def authorize():
            # Readiness can block. Check all responders after the wait, then
            # spend the single dispatch before writing any sample bytes.
            # 等待可写后复核各端点，写入样本之前消耗唯一一次派发额度。
            for guest in self.guests.values():
                guest.quiet()
            for slot in PEERS:
                self.registry.require(slot)
                self.links.require(slot)
            if guard is not None:
                guard()
            if dispatch is not None:
                dispatch()

        self.guests[peer].send(checked, before_write=authorize)
        self.events.append([peer, "tx", checked])

    def task(self, session):
        offers = {}
        for peer in SERVERS:
            offer = partial(session.require, "NEW", peer)
            self.send(peer, "OFFER 1", guard=offer)
            offers[peer] = _memory("CAPACITY", self.receive(peer, guard=offer))
        selected = session.reserve(offers)
        require(type(selected) is str and selected in SERVERS, "unexpected scheduling target")
        read = partial(session.require, "RESERVED")
        self.send("edge", "READ 1", guard=read)
        sample = self.receive("edge", guard=read)
        total, available = _memory("SAMPLE", sample)
        self.send(selected, sample, guard=partial(session.require, "RESERVED", selected),
                  dispatch=partial(session.dispatch, selected, offers))
        result = self.receive(selected, guard=partial(session.require, "DISPATCHED", selected))
        pressure = result.rpartition(" ")[2]
        require(result == f"RESULT 1 {total} {available} {pressure}"
                and pressure == ("LOW" if 5 * available < total else "NORMAL"),
                "inconsistent server result")
        show = partial(session.require, "DISPATCHED")
        self.send("micro", "SHOW 1 " + pressure, guard=show)
        ack = self.receive("micro", guard=show)
        require(ack == "ACK 1 " + pressure, "unconfirmed indicator status")
        session.settle(selected)
        return dict(selected=selected, total_kib=total, available_kib=available,
                    pressure=pressure, ack=ack)

    def stop(self):
        for peer in PEERS:
            self.send(peer, "STOP", guard=None)
            require(self.receive(peer) == "BYE " + _role(peer).upper(), "unexpected farewell")
        for peer in LINUX:
            self.guests[peer].shutdown()
            self.events.append([peer, "shutdown", "guest-shutdown"])


def run(images: Path, elf: Path) -> tuple[list[list[str]], dict]:
    """Return a transcript and outcome only after clean exit and revalidation.
    仅在所有进程正常退出且输入复核通过后返回收发记录和结果。
    """
    require(sys.platform == "linux" and os.geteuid() != 0, "expected unprivileged Linux")
    _manifest()
    digests = four.inputs(images, elf)
    session = schedule.Session()
    try:
        with (secure.Links() as links, machines.fleet(images, LINUX, _guest) as linux,
              link.Indicator(elf) as micro):
            require(micro.sha256 == digests[1], "different ELF loaded")
            relay = _Relay({**linux, "micro": micro}, links)
            relay.discover()
            outcome = relay.task(session)
            relay.stop()
        # Indicator.__exit__ verifies termination and EOF. / 退出时已核验终止状态和流末尾。
        relay.events.append(["micro", "shutdown", "host-terminated"])
        require(four.inputs(images, elf) == digests, "guest inputs changed")
        audit = session.audit()
        counters = (audit.dispatches, audit.held, audit.charge)
        require(audit.state == "SETTLED" and audit.selected == outcome["selected"]
                and all(type(n) is int for n in counters) and counters == (1, 0, 0),
                "inconsistent live settlement")
        return relay.events, outcome
    except BaseException:
        session.abort()
        raise
