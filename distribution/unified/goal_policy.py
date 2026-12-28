"""Full goal grant preview and result checks. / Full 目标授权预检与结果校验。"""

from . import domain_identity
from .agent_service import number, reading, valid_name


def check(identity, actor, epoch, name, version, caps, grants, *, watermark=None):
    """Simulate the remaining plan on a private copy. This reserves nothing.

    The domain must persist its time watermark even on denial and consume
    each grant again with the task intent under the writer lock.
    在副本上预检余下步骤，不预留权限。域服务拒绝时仍须保存时间水位，
    派发时在写锁内重新校验并随任务意图扣次。
    """
    if (type(actor) is not str or not number(epoch) or not valid_name(name)
            or not number(version) or type(caps) is not list or type(grants) is not list
            or not 1 <= len(caps) <= 3 or len(caps) != len(grants)
            or not all(type(cap) is str for cap in caps) or len(set(caps)) != len(caps)
            or not all(number(gid) for gid in grants)):
        raise ValueError("invalid goal scope")
    preview = domain_identity.info(identity)
    if actor not in preview["agents"] or preview["agents"][actor]["epoch"] != epoch:
        raise ValueError("stale goal identity")
    for cap, gid in zip(caps, grants):
        scope = ("", None) if cap == "memory.read" else (name, version)
        try:
            domain_identity.consume(preview, gid, actor, cap, *scope)
        finally:
            if watermark is not None:
                watermark["clock"] = max(watermark["clock"], preview["clock"])


def verify_result(cap, value, size):
    """Verify a raw Core reading. / 核对 Core 原始读数。"""
    if (type(cap) is not str or cap not in ("memory.read", "file.inspect", "file.protect")
            or not reading(cap, value)
            or cap == "file.inspect" and (type(size) is not int or value != size)):
        raise ValueError("invalid goal result")
