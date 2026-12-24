"""PAOS preview client for trusted local callers. / 可信本地调用者的预览客户端。"""

import math
import re
from collections.abc import Callable


class ProtocolError(ValueError):
    """Invalid reply. Execution outcome unknown. / 响应无效，执行结果未知。"""


def _copy_json(value):
    """Detach mutable replies from the host. / 不向调用者暴露宿主可变对象。"""
    kind = type(value)
    if value is None or kind in (str, int, bool) or (kind is float and math.isfinite(value)):
        return value
    if kind is list:
        return [_copy_json(item) for item in value]
    if kind is dict and all(type(key) is str for key in value):
        return {key: _copy_json(item) for key, item in value.items()}
    raise ProtocolError("non-JSON response")


def _reply(value):
    if type(value) is dict and all(type(key) is str for key in value):
        if value.get("ok") is True and value.keys() == {"ok", "data"}:
            try:
                reply = _copy_json(value)
                data = reply["data"]
                for task in data if type(data) is list else [data]:
                    if (type(task) is dict and task.get("cap") == "file.protect"
                            and task.get("status") == "done"
                            and (type(task.get("result")) is not int or task["result"] != 1)):
                        raise ProtocolError("invalid file protection receipt")
                return reply
            except RecursionError:
                raise ProtocolError("cyclic or deeply nested response") from None
        if value.get("ok") is False and value.keys() == {"ok", "error"}:
            if type(value["error"]) is str and value["error"]:
                return value.copy()
    raise ProtocolError("invalid response envelope")


def _task_id(value):
    if type(value) is not int or not 1 <= value <= 128:
        raise ValueError("expected an integer task id in 1..128")
    return value


class Client:
    """One transport call per request. No approval API. / 每次请求仅调用一次，不提供批准接口。"""

    def __init__(self, transport: Callable[[dict], dict]):
        if not callable(transport):
            raise TypeError("expected a callable transport")
        self._transport = transport

    def system_status(self) -> dict:
        return _reply(self._transport({"op": "system.status"}))

    def service_list(self) -> dict:
        return _reply(self._transport({"op": "service.list"}))

    def file_list(self) -> dict:
        return _reply(self._transport({"op": "file.list"}))

    def task_list(self) -> dict:
        return _reply(self._transport({"op": "task.list"}))

    def task_create(self, cap: str, name: str | None = None) -> dict:
        if type(cap) is str and cap == "memory.read" and name is None:
            return _reply(self._transport({"op": "task.create", "cap": cap}))
        if (type(cap) is str and cap in ("file.inspect", "file.protect") and type(name) is str
                and re.fullmatch("[a-z][a-z0-9]{0,11}", name)):
            return _reply(self._transport({"op": "task.create", "cap": cap, "name": name}))
        raise ValueError("invalid capability or document name")

    def task_show(self, id: int) -> dict:
        return _reply(self._transport({"op": "task.show", "id": _task_id(id)}))

    def task_receipt(self, id: int) -> dict:
        return _reply(self._transport({"op": "task.receipt", "id": _task_id(id)}))

    def task_run(self, id: int, grant: int | None = None) -> dict:
        """Reference a host-issued grant. / 仅引用宿主签发的授权。"""
        request = {"op": "task.run", "id": _task_id(id)}
        if grant is not None:
            if type(grant) is not int or not 1 <= grant <= 32:
                raise ValueError("expected an integer grant id in 1..32")
            request["grant"] = grant
        return _reply(self._transport(request))
