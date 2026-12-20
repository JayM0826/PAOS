"""Core authorization at the Server and Edge endpoints. / 服务端和边缘端的本地 Core 授权。"""
from pathlib import Path

from . import core


# A fixed, trusted handler maps each authenticated transport action to a service.
# 只有镜像内固定处理器可将已认证的传输操作映射为本地服务。
_SERVICES = {"server": {"probe": "server", "classify": "classify"},
             "edge": {"sample": "edge", "display": "display"}}
_ROOT = Path("/state/core")
_ACTOR = "operator"
_TASK = "comparison"


class Peer:
    """Authorize one enrolled Desktop through Fabric and a local Core.
    Fabric 验证本轮桌面身份，本机 Core 按步骤授权。
    """

    def __init__(self, fabric, api):
        self.fabric = fabric
        self.api = api
        self.index = 0
        self.active = False
        self.services = _SERVICES[fabric.role]
        api.call("enroll", id=_ACTOR, kind="user")
        api.call("enroll", id=fabric.role, kind="device")
        steps = []
        for name in self.services.values():
            api.call("register", id=name, device=fabric.role, capability="memory." + name)
            api.call("start_service", id=name)
            grant = "permit." + name
            api.call("grant", id=grant, actor=_ACTOR, service=name, task=_TASK)
            steps.append({"service": name, "grant": grant})
        api.call("submit", id=_TASK, actor=_ACTOR, priority=1, steps=steps)

    def check(self, peer):
        # Rechecked just before Micro output as well. / 向 Micro 写串口之前再次核验。
        if peer != "desktop" or not self.active:
            raise PermissionError("inactive peer task")
        if self.api.call("check", id=_TASK, index=self.index) != {}:
            raise PermissionError("unexpected authorization")
        self.fabric.check(peer)

    def serve(self, action, handle):
        if self.active or action not in self.services:
            raise PermissionError("unexpected peer action")
        result = None

        def execute(request):
            nonlocal result
            if self.active:
                raise PermissionError("duplicate dispatch")
            # Called only after mTLS admission. Never adopt a service name from a frame.
            # 仅在双向认证后调用。服务名不得来自消息内容。
            claimed = self.api.call("claim", id=_TASK)
            self.active = True
            if (claimed != {"index": self.index, "service": self.services[action]}
                    or type(claimed["index"]) is not int):
                raise PermissionError("wrong peer step")
            self.check("desktop")
            result = handle(request)
            return result

        try:
            self.fabric.serve(action, execute)
            # Fabric returns only after the Desktop acknowledgment.
            # Fabric 在收到桌面接收确认后才返回。
            if type(result) is not str or not result:
                raise PermissionError("missing peer result")
            self.api.call("finish", id=_TASK, index=self.index, result=result)
        except Exception:
            if self.active:
                # Uncertain delivery never requeues an action. / 不因送达未决而重新派发。
                try:
                    self.api.call("interrupt", id=_TASK, index=self.index)
                except core.CoreError:
                    # A lost pipe can leave RUNNING. Keep the original failure.
                    # 管道中断时可能仍为运行中，保留最初的错误。
                    pass
            raise
        self.active = False
        self.index += 1

    def revoke(self, peer):
        self.fabric.revoke(peer)

    def verify(self):
        summary = self.api.call("inspect", id=_TASK)
        if (self.active or self.index != len(self.services) or summary["state"] != "DONE"
                or summary["next"] != self.index):
            raise PermissionError("incomplete peer task")


def run_peer(service, domain, handler):
    if service.role not in _SERVICES:
        raise PermissionError("unexpected peer role")
    _ROOT.mkdir(mode=0o700)
    with core.Client(str(_ROOT / "peer.db"), domain) as api:
        peer = Peer(service, api)
        handler(peer)
        peer.verify()
