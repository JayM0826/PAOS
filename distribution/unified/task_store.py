"""One serial writer for Home documents, Meter and bounded task history.
主界面文档、内存应用与有界任务历史共用单一串行写入者。
"""
import json
import os

from . import app_manifest, doc_task, documents, home_text, journal, recovery_guest, shared_codec, shared_store


MAX_TASKS = 128
PROFILE = "home-v1"
# Fixed field order on disk leaves space for settlement of all 128 tasks.
# 固定记录字段顺序，为全部 128 项任务预留结算空间。
_RECORD = ("identity", "document", "action", "model", "calls", "max_output", "generation",
           "status", "input_tokens", "output_tokens", "label", "result")
_BASE = ("identity", "generation", "root", "work", "meter")
_NEXT = {
    "approved": ("queued", "executing", "revoked"),
    "queued": ("uncertain", "revoked"),
    "uncertain": ("classified",),
    "classified": ("executing", "revoked"),
    "executing": ("done",),
}


def _require(ok):
    if not ok:
        raise ValueError("home journal rejected")


def locked(snapshot, folder, name):
    return any(t["folder"] == folder and t["name"] == name
               and t["record"]["status"] not in ("done", "revoked") for t in snapshot["tasks"])


def _wire(snapshot):
    tasks = []
    for task in snapshot["tasks"]:
        _require(task["record"].keys() == set(_RECORD))
        tasks.append(dict(task, record=[task["record"][k] for k in _RECORD]))
    data = (json.dumps(dict(snapshot, tasks=tasks), sort_keys=True, ensure_ascii=False,
                       separators=(",", ":")) + "\n").encode("utf-8")
    _require(len(data) <= journal.MAX_BYTES)
    return data


def encode(snapshot):
    _require(type(snapshot) is dict and snapshot.keys() == {*_BASE, "profile", "tasks"}
             and snapshot["profile"] == PROFILE)
    generation, tasks = snapshot["generation"], snapshot["tasks"]
    _require(type(generation) is int and 1 <= generation < 1 << 64
             and type(tasks) is list and len(tasks) <= MAX_TASKS)
    # Each step has its own publication. Folder and Meter history occupy the remainder.
    # 每个任务步骤独占一次提交，其余代次留给目录和内存应用。
    base = {field: snapshot[field] for field in _BASE}
    # Validate Unicode locally, then project only folder membership into the legacy codec.
    # 先在此校验 Unicode 正文，再交由旧编码器核验目录成员及内存应用。
    for folder in ("root", "work"):
        files = snapshot[folder]
        _require(type(files) is dict and len(files) <= documents.MAX_FILES)
        for text in files.values():
            home_text.validate_text(text)
        base[folder] = dict.fromkeys(files, "")
    sources, active = set(), set()
    for task_id, entry in enumerate(tasks, 1):
        _require(type(entry) is dict and entry.keys() == {"id", "folder", "name", "text", "record"}
                 and type(entry["id"]) is int and entry["id"] == task_id
                 and documents._valid(entry["name"]) and type(entry["record"]) is dict)
        sources.add(shared_store._folder(entry["folder"]))
        source = entry["folder"], entry["name"]
        _require(source not in active)
        text, record = entry["text"], entry["record"]
        home_text.validate_text(text)
        binding = dict(identity=snapshot["identity"], generation=generation, root={"demo": text})
        doc_task.validate(record, binding, extended=True, events=True)
        if record["status"] not in ("done", "revoked"):
            active.add(source)
            _require(snapshot[entry["folder"]].get(entry["name"]) == text)
        base["generation"] -= record["generation"]
    shared_codec.encode(base)
    # A historical source in an empty folder needs both creation and removal.
    # 空目录存在历史来源时，至少发生过一次创建和一次清空。
    minimum = sum(1 if base[f] else 2 if f in sources else 0 for f in ("root", "work"))
    _require(base["generation"] >= base["meter"]["generation"] + minimum)
    return _wire(snapshot)


def decode(data, generation):
    _require(type(generation) is int and type(data) is bytes
             and 0 < len(data) <= journal.MAX_BYTES)
    try:
        snapshot = json.loads(data.decode("utf-8"))
    except (ValueError, RecursionError):
        raise ValueError("invalid home record") from None
    _require(type(snapshot) is dict and type(snapshot.get("tasks")) is list
             and len(snapshot["tasks"]) <= MAX_TASKS)
    for task in snapshot["tasks"]:
        _require(type(task) is dict and type(task.get("record")) is list
                 and len(task["record"]) == len(_RECORD))
        task["record"] = dict(zip(_RECORD, task["record"]))
    _require(encode(snapshot) == data and snapshot["generation"] == generation)
    return snapshot


def is_home(fd):
    """Blank media use Home. Unknown or malformed profiles fail closed.
    空白卷默认使用 Home，未知或损坏的卷拒绝打开。
    """
    generation, data = journal.read(fd)
    if not generation:
        return True
    try:
        profile = json.loads(data.decode("utf-8"))
    except (ValueError, RecursionError):
        raise ValueError("invalid home record") from None
    _require(type(profile) is dict)
    if profile.get("profile") == PROFILE:
        decode(data, generation)
        return True
    shared_codec.decode(data, generation, intelligence=True, extended=True, events=True)
    return False


class Pages(shared_store.Pages):
    """Reject stale writes, never prune and never resume an interrupted effect.
    拒绝陈旧写入，不裁剪历史，不接续中断的外部操作。
    """

    def __init__(self, fd, raw, pin, runner, hook=lambda stage: None):
        app_manifest.parse(raw, pin)
        _require(raw == recovery_guest._METER and pin == recovery_guest._PIN
                 and callable(runner) and callable(hook))
        self._fd, self._hook = fd, hook
        generation, self._data = journal.read(fd)
        if generation:
            self._snapshot = decode(self._data, generation)
        else:
            self._snapshot = dict(profile=PROFILE, generation=0, identity=os.urandom(32).hex(),
                                  root={}, work={}, tasks=[],
                                  meter=dict(generation=0, status="absent", result=None))
        self._interrupted = {t["id"] for t in self._snapshot["tasks"]
                             if t["record"]["status"] in ("uncertain", "executing")}
        self.meter = shared_store._Meter(self, raw, pin, runner)

    def _verified(self):
        previous = super()._verified()
        if self._data:
            _require(_wire(previous) == self._data)
        return previous

    def _replace(self, field, value):
        _require(field in ("root", "work", "meter"))
        previous = self._verified()
        if type(value) is dict and value == previous[field]:
            return
        self._publish(previous, field, value)

    def _publish(self, previous, field, value):
        expected = previous["generation"]
        candidate = dict(previous, generation=expected + 1)
        candidate[field] = value
        data = encode(candidate)
        # Invalidate before touching storage. A failed write requires a fresh open.
        # 写盘前先使旧视图失效，写入失败须重新打开。
        self._snapshot = None
        committed = journal.commit(self._fd, expected, data, hook=self._hook)
        _require(type(committed) is int and committed == expected + 1
                 and journal.read(self._fd) == (committed, data))
        self._data = data
        self._snapshot = decode(data, committed)

    def append(self, folder, name, text, record):
        previous = self._verified()
        tasks = previous["tasks"]
        _require(len(tasks) < MAX_TASKS and documents._valid(name) and type(text) is str
                 and previous[shared_store._folder(folder)].get(name) == text
                 and type(record) is dict and record.get("status") == "approved")
        task_id = len(tasks) + 1
        entry = dict(id=task_id, folder=folder, name=name, text=text, record=record)
        self._publish(previous, "tasks", tasks + [entry])
        return task_id

    def update(self, task_id, record):
        previous = self._verified()
        tasks = previous["tasks"].copy()
        _require(type(task_id) is int and 1 <= task_id <= len(tasks)
                 and task_id not in self._interrupted and type(record) is dict)
        entry = tasks[task_id - 1]
        old, status = entry["record"], record.get("status")
        _require(status in _NEXT.get(old["status"], ())
                 and record.get("generation") == old["generation"] + 1)
        # Only a new classification may introduce usage. Revocation retains the receipt.
        # 仅分类完成时允许写入用量，撤权仍保留原回执。
        if status != "classified":
            _require(all(record.get(k) == old[k] for k in ("label", "input_tokens", "output_tokens")))
        if status in ("queued", "uncertain", "executing"):
            _require(previous[entry["folder"]].get(entry["name"]) == entry["text"])
        tasks[task_id - 1] = dict(entry, record=record)
        self._publish(previous, "tasks", tasks)
