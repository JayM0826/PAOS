"""Pure package registry state. The caller owns publication and trust in the pin.
纯状态包注册表。调用方负责持久化和核验摘要来源。安装本身不授予权限。
"""
from hashlib import sha256
import json
import re


MAX_BYTES = 1280
MAX_APPS = 8
MAX_WASM = 512
_ID = re.compile(r"[a-z]{1,12}(?:\.[a-z]{1,12}){2}")
_PIN = re.compile("[0-9a-f]{64}")
_CAPS = ("memory.read", "file.inspect")


def _require(ok):
    if not ok:
        raise ValueError("package rejected")


def _identity(app_id):
    _require(type(app_id) is str and _ID.fullmatch(app_id))


def _declaration(version, cap):
    _require(type(version) is int and 1 <= version <= 999 and type(cap) is str and cap in _CAPS)


def parse(raw, pin):
    _require(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES and raw.isascii()
             and type(pin) is str and _PIN.fullmatch(pin) and sha256(raw).hexdigest() == pin)
    try:
        text = raw.decode("ascii")
        obj = json.loads(text)
    except (ValueError, RecursionError):
        raise ValueError("invalid package JSON") from None
    _require(type(obj) is dict and obj.keys() == {"api", "id", "version", "cap", "wasm"}
             and type(obj["api"]) is int and obj["api"] == 1)
    _identity(obj["id"])
    _declaration(obj["version"], obj["cap"])
    wasm = obj["wasm"]
    _require(type(wasm) is str and len(wasm) <= 2 * MAX_WASM and len(wasm) % 2 == 0
             and re.fullmatch("[0-9a-f]*", wasm))
    # Canonical equality excludes duplicates, escapes, whitespace and trailing bytes.
    # 规范编码比对排除重复键、转义别名、空白及多余尾部字节。
    _require(text == json.dumps(obj, sort_keys=True, separators=(",", ":")))
    if wasm:
        from . import wasm_app
        wasm_app.validate(bytes.fromhex(wasm))
    return obj


def new():
    return {}


def _installed(registry):
    _require(type(registry) is dict and len(registry) <= MAX_APPS)
    active = {}
    for app_id, entry in registry.items():
        _identity(app_id)
        _require(type(entry) is dict and entry.keys() == {"version", "cap", "raw", "pin"})
        _declaration(entry["version"], entry["cap"])
        raw, pin = entry["raw"], entry["pin"]
        if raw is None:
            _require(pin is None)
            continue
        _require(type(raw) is str and len(raw) <= MAX_BYTES and raw.isascii())
        obj = parse(raw.encode("ascii"), pin)
        _require(obj["id"] == app_id and obj["version"] == entry["version"] and obj["cap"] == entry["cap"])
        active[app_id] = obj
    return active


def validate(registry):
    _installed(registry)


def _info(obj, pin):
    return dict(id=obj["id"], version=obj["version"], cap=obj["cap"], pin=pin,
                kind="wasm" if obj["wasm"] else "declarative")


def install(registry, raw, pin):
    validate(registry)
    obj = parse(raw, pin)
    app_id, version, cap = obj["id"], obj["version"], obj["cap"]
    previous = registry.get(app_id)
    if previous is None:
        _require(len(registry) < MAX_APPS)
    else:
        _require(previous["version"] < version and previous["cap"] == cap)
    # Publish one complete replacement only after all checks.
    # 全部检查通过后再整体替换单个条目。
    registry[app_id] = dict(version=version, cap=cap, raw=raw.decode("ascii"), pin=pin)
    return _info(obj, pin)


def resolve(registry, app_id, pin):
    _identity(app_id)
    active = _installed(registry)
    _require(app_id in active and type(pin) is str and pin == registry[app_id]["pin"])
    return active[app_id]


def remove(registry, app_id, pin):
    obj = resolve(registry, app_id, pin)
    # Lifetime IDs and version floors survive removal. / 删除后保留标识与版本下限。
    registry[app_id] = dict(version=obj["version"], cap=obj["cap"], raw=None, pin=None)
    return True


def list_apps(registry):
    active = _installed(registry)
    return [_info(active[key], registry[key]["pin"]) for key in sorted(active)]
