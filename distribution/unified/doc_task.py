"""One document, one classification and one local measurement on a private journal.
独占日志上的单文档、单次分类、单次本地测量。
"""
from hashlib import sha256


TEXT = "show memory"
MODEL = "Qwen3.7-Plus"
MAX_OUTPUT = 32
_STEPS = {"approved": (1,), "queued": (2,), "uncertain": (3,), "classified": (4,),
          "executing": (5,), "done": (6,), "revoked": (2, 3, 5)}


# The text never selects an executable or changes the provider prompt.
# 本地短语仅选择读数，不能指定可执行程序或改变外发提示。
_ACTIONS = {
    TEXT: "available",
    "show available memory": "available",
    "show free memory": "available",
    "how much memory is free": "available",
    "how much memory is available": "available",
    "show total memory": "total",
    "how much memory is installed": "total",
    "how much memory do i have": "total",
    "show used memory": "used",
    "how much memory is used": "used",
    "how much memory is in use": "used",
}


# Local counts never enter the classifier queue or acquire a lease.
# 本地计数不进入分类队列，也不领取凭据。
_LOCAL = {
    "count files": "files",
    "how many files do i have": "files",
    "count apps": "apps",
    "how many apps are installed": "apps",
    "show cpu count": "cpus",
    "how many cpus do i have": "cpus",
}
_LOCAL_STEPS = {"approved": (1,), "executing": (2,), "done": (3,), "revoked": (2,)}


def intent(text, *, events=False):
    """A bounded single-action grammar. / 限定为一个已知动作。"""
    if type(text) is str and len(text) <= 32:
        if not text.isascii():
            if events is True:
                from .home_text import chinese
                return chinese(text)
            return None
        phrase = text.lower()
        if events is True:
            phrase = phrase.removeprefix("please ")
        if events is True and phrase in _LOCAL:
            return _LOCAL[phrase]
        return _ACTIONS.get(phrase)
    return None


def _require(ok):
    if not ok:
        raise ValueError("document task rejected")


def _valid_result(value, action=None):
    if type(value) is not int:
        return False
    if action == "files":
        from .documents import MAX_FILES
        return 1 <= value <= 2 * MAX_FILES
    if action == "apps":
        from .catalog import APPS
        return 1 <= value <= len(APPS)
    return (1 if action == "cpus" else 0) <= value <= 1536


def validate(record, snapshot, *, extended=False, events=False):
    """Check the entire binding on encode and recovery. / 写入及恢复时核对全部绑定。"""
    _require(type(extended) is bool and type(events) is bool and (not events or extended))
    if record is None:
        return
    fields = {
        "identity", "document", "model", "calls", "max_output", "generation",
        "status", "input_tokens", "output_tokens", "label", "result"}
    if extended:
        fields.add("action")
    _require(type(record) is dict and record.keys() == fields)
    text = snapshot["root"].get("demo")
    if extended:
        _require(type(record["action"]) is str and intent(text, events=events) == record["action"])
    else:
        _require(type(text) is str and text == TEXT)
    action = record.get("action")
    local = action in _LOCAL.values()
    steps = _LOCAL_STEPS if local else _STEPS
    model = record["model"]
    _require(model is None if local else type(model) is str and model == MODEL)
    _require(type(record["identity"]) is str and record["identity"] == snapshot["identity"]
             and type(record["document"]) is str
             and record["document"] == sha256(text.encode()).hexdigest()
             and type(record["calls"]) is int and record["calls"] == (0 if local else 1)
             and type(record["max_output"]) is int and record["max_output"] == (0 if local else MAX_OUTPUT))
    status, step = record["status"], record["generation"]
    _require(type(status) is str and type(step) is int and step in steps.get(status, ())
             and step <= snapshot["generation"])
    inputs, outputs = record["input_tokens"], record["output_tokens"]
    _require(type(inputs) is int and type(outputs) is int)
    if step >= 4:
        _require(type(record["label"]) is str and record["label"] == "system"
                 and 1 <= inputs <= 4096 and 1 <= outputs <= MAX_OUTPUT)
    else:
        _require(record["label"] is None and inputs == outputs == 0)
    _require(_valid_result(record["result"], action) if status == "done" else record["result"] is None)


def _advance(pages, previous, status, **receipt):
    record = dict(previous, generation=previous["generation"] + 1, status=status, **receipt)
    pages._replace("ai", record)
    return record


def dispatch(pages, query):
    """Exclusive journal owner only, on the guest or after shutdown. Never re-send an uncertain call.
    仅由来宾内或关机后的日志独占者调用。未决请求绝不重发。
    """
    from ..inference.provider import Reply

    snapshot = pages._verified()
    record = snapshot.get("ai")
    if record is None or "action" in record or record["status"] != "queued" or not callable(query):
        return False
    consumed = _advance(pages, record, "uncertain")
    try:
        reply = query(TEXT)
        if type(reply) is not Reply or reply.label != "system":
            return False
        inputs, outputs = reply.prompt_tokens, reply.completion_tokens
        if not (type(inputs) is int and 1 <= inputs <= 4096 and type(outputs) is int
                and 1 <= outputs <= consumed["max_output"]):
            return False
    except Exception:
        return False
    _advance(pages, consumed, "classified", label="system", input_tokens=inputs, output_tokens=outputs)
    return True


class Service:
    """Serial desktop controls. The model cannot grant access or supply code.
    桌面串行控制，模型不能授权或提供代码。
    """

    def __init__(self, pages, runner, *, extended=False, events=False):
        _require(type(extended) is bool and getattr(pages, "_extended", False) is extended)
        _require(type(events) is bool and (not events or extended)
                 and getattr(pages, "_events", False) is events)
        self._events = events
        self._extended = extended
        _require("ai" in pages._current() and callable(runner))
        self._pages, self._runner = pages, runner
        self._denied = False

    def snapshot(self):
        record = self._pages._current()["ai"]
        if record is None:
            return dict(status="absent", denied=self._denied, result=None,
                        input_tokens=0, output_tokens=0)
        return dict(status=record["status"], denied=self._denied, result=record["result"],
                    input_tokens=record["input_tokens"], output_tokens=record["output_tokens"])

    def handle(self, key):
        snapshot = self._pages._verified()
        record = snapshot["ai"]
        self._denied = True
        if type(key) is not str:
            return False
        if record is None:
            text = snapshot["root"].get("demo")
            if key != "g":
                return False
            extra = {}
            if self._extended:
                action = intent(text, events=self._events)
                if action is None:
                    return False
                extra["action"] = action
            elif text != TEXT:
                return False
            local = extra.get("action") in _LOCAL.values()
            self._pages._replace("ai", dict(
                identity=snapshot["identity"], document=sha256(text.encode()).hexdigest(),
                model=None if local else MODEL, calls=0 if local else 1,
                max_output=0 if local else MAX_OUTPUT, generation=1,
                status="approved", label=None, result=None, input_tokens=0, output_tokens=0, **extra))
        elif key == "x" and record["status"] in ("approved", "queued", "classified"):
            _advance(self._pages, record, "revoked")
        elif key == "r" and record["status"] == "approved" and record["calls"] == 1:
            _advance(self._pages, record, "queued")
        elif key == "r" and (record["status"] == "classified" or
                             (record["status"] == "approved" and record["calls"] == 0)):
            consumed = _advance(self._pages, record, "executing")
            try:
                result = self._runner()
            except Exception:
                return False
            if not _valid_result(result, record.get("action")):
                return False
            _advance(self._pages, consumed, "done", result=result)
        else:
            return False
        self._denied = False
        return True
