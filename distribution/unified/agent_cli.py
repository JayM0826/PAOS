"""Line-oriented client of the controlled service. / 受控服务的逐行命令行客户端。"""
import json
import re


_LIMIT = 128
_NAME = "[a-z][a-z0-9]{0,11}"
_PUT = re.compile(rf" *(?:paos +)?file +put +({_NAME}) (.+)")
_SIMPLE = {"system status": "system.status", "service list": "service.list",
           "file list": "file.list", "task list": "task.list", "help": "help", "quit": "quit",
           "desktop": "desktop", "file protected": "file.protected"}
_BY_ID = ("show", "approve", "run", "revoke", "receipt")
_ERRORS = ("invalid", "denied", "unavailable", "uncertain", "full", "timeout")
_HELP = {
    "commands": [*_SIMPLE, "file put NAME TEXT", "file unprotect NAME", "task create file.inspect NAME",
                 "task create file.protect NAME", "task create memory.read",
                 *("task " + verb + " ID" for verb in _BY_ID)],
    "en": "Optional paos prefix. NAME starts with a lowercase letter, then up to 11 lowercase "
          "letters or digits. TEXT 1-80 printable ASCII characters. ID 1-128. Approve before run. "
          "Revoke does not remove a read-only lock. Only the operator can use file unprotect NAME. "
          "Reboot to check uncertain results, never retry.",
    "zh": "可加 paos 前缀。NAME 以小写字母开头，后接至多 11 个小写字母或数字。"
          "TEXT 为 1 至 80 个可打印 ASCII 字符。ID 为 1 至 128。先批准再执行。"
          "撤销任务不解除只读锁，仅限操作员执行 file unprotect NAME。结果未决时重启核查，不重试。",
}


def parse(line: str) -> dict:
    """Parse one complete command without evaluating shell syntax. / 单条指令，不执行脚本。"""
    if type(line) is not str or len(line) > _LIMIT + 2:
        raise ValueError("invalid command")
    line = line.removesuffix("\r\n") if line.endswith("\r\n") else line.removesuffix("\n")
    if len(line) > _LIMIT or not line.isascii() or not line.isprintable():
        raise ValueError("invalid command")
    # Consume one separator after NAME. All remaining spaces belong to the file.
    # NAME 后只去掉一个分隔空格，保留原文空格。
    put = _PUT.fullmatch(line)
    if put and len(put[2]) <= 80:
        return {"op": "file.put", "name": put[1], "text": put[2]}
    words = line.split()
    if words[:1] == ["paos"]:
        words = words[1:]
    simple = _SIMPLE.get(" ".join(words))
    if simple:
        return {"op": simple}
    if words == ["task", "create", "memory.read"]:
        return {"op": "task.create", "cap": "memory.read"}
    if len(words) == 3 and words[:2] == ["file", "unprotect"] and re.fullmatch(_NAME, words[2]):
        return {"op": "file.unprotect", "name": words[2]}
    if (len(words) == 4 and words[:2] == ["task", "create"]
            and words[2] in ("file.inspect", "file.protect") and re.fullmatch(_NAME, words[3])):
        return {"op": "task.create", "cap": words[2], "name": words[3]}
    if (len(words) == 3 and words[0] == "task" and words[1] in _BY_ID
            and re.fullmatch("[1-9][0-9]{0,2}", words[2]) and int(words[2]) <= 128):
        return {"op": "task." + words[1], "id": int(words[2])}
    raise ValueError("invalid command")


def _response(dispatch, request):
    if request["op"] == "help":
        return {"ok": True, "data": _HELP}
    if request["op"] == "quit":
        return {"ok": True, "data": {"quit": True}}
    reply = dispatch(request)
    if type(reply) is dict:
        if reply.keys() == {"ok", "data"} and reply["ok"] is True:
            data = reply["data"]
            for task in data if type(data) is list else [data]:
                if (type(task) is dict and task.get("cap") == "file.protect"
                        and task.get("status") == "done"
                        and (type(task.get("result")) is not int or task["result"] != 1)):
                    return {"ok": False, "error": "uncertain"}
            return reply
        if (reply.keys() == {"ok", "error"} and reply["ok"] is False
                and type(reply["error"]) is str and reply["error"] in _ERRORS):
            return reply
    return {"ok": False, "error": "uncertain"}


def console(dispatch, input_stream, output_stream):
    """Caller owns the service and both text streams. / 调用方持有服务和两个文本流。"""
    while True:
        line = input_stream.readline(_LIMIT + 2)
        if line == "":
            return
        # Drain an oversized line without interpreting its tail as another command.
        # 超长行分段丢弃，尾部不能被解释成新指令。
        if len(line) == _LIMIT + 2 and not line.endswith("\n"):
            while line and not line.endswith("\n"):
                line = input_stream.readline(_LIMIT + 2)
            line = ""
        quitting = False
        try:
            # A truncated task number can target another task. / 截断的编号可能指向另一项任务。
            if not line.endswith("\n"):
                raise ValueError("incomplete command")
            request = parse(line)
        except ValueError:
            encoded = '{"ok":false,"error":"invalid"}'
        else:
            quitting = request["op"] == "quit"
            try:
                reply = _response(dispatch, request)
                encoded = json.dumps(reply, allow_nan=False, separators=(",", ":"))
            except Exception:
                # A failed reply can follow a durable transition. Never echo details or replay.
                # 回包失败时状态可能已经提交，不泄露异常详情、不重放。
                encoded = '{"ok":false,"error":"uncertain"}'
        output_stream.write(encoded + "\n")
        output_stream.flush()
        if quitting:
            return
