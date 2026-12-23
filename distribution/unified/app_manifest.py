"""Pinned declarative memory views. / 核对摘要的声明式内存视图。"""
from hashlib import sha256
import json
import re


MAX_BYTES = 1024
_FIELDS = {"api", "id", "capability", "view"}


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate manifest field")
    return obj


def parse(raw: bytes, pin: str) -> dict:
    """The host supplies an independently approved digest. Parsing grants no access.
    宿主提供独立获批的摘要。解析成功不授予访问权限。
    """
    if (type(raw) is not bytes or not 0 < len(raw) <= MAX_BYTES or not raw.isascii()
            or type(pin) is not str or not re.fullmatch("[0-9a-f]{64}", pin)
            or sha256(raw).hexdigest() != pin):
        raise ValueError("manifest rejected")
    try:
        obj = json.loads(raw.decode("ascii"), object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise ValueError("invalid manifest JSON") from None
    if (type(obj) is not dict or obj.keys() != _FIELDS
            or type(obj["api"]) is not int or obj["api"] != 1
            or type(obj["id"]) is not str or not re.fullmatch(r"[a-z]{1,16}(?:\.[a-z]{1,16}){2}", obj["id"])
            or obj["capability"] != "memory.read"
            or obj["view"] not in ("available_mib", "total_mib")):
        raise ValueError("invalid manifest declaration")
    return obj
