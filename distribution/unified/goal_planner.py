"""Derive bounded plans for Full's local domain. / 为 Full 本地域推导有界计划。

The caller binds verified receipts to one actor and document revision and checks
each grant at execution. A plan grants no authority.
调用方核对同一主体及文档版本的回执，执行时逐步检查授权。计划本身不授予权限。
"""
from . import agent_service


# Ordered goal predicates break ties between independent reads.
# 目标谓词顺序决定独立读取之间的先后。
_GOALS = {
    "audit": ("memory_sampled", "size_known"),
    "guard": ("protected",),
    "survey": ("memory_sampled", "protected"),
}

# Required fact -> (capability, prerequisites). / 所需事实 →（能力，前置条件）。
_RULES = {
    "memory_sampled": ("memory.read", ()),
    "size_known": ("file.inspect", ()),
    "protected": ("file.protect", ("size_known",)),
}


def compile_goal(goal, name):
    """Return a fresh dependency-ordered plan. / 按依赖顺序返回新计划。"""
    if type(goal) is not str or goal not in _GOALS or not agent_service.valid_name(name):
        raise ValueError("invalid local goal")
    plan = []
    established = set()
    visiting = set()

    def require(fact):
        if fact in established:
            return
        if fact in visiting or fact not in _RULES:
            raise ValueError("unreachable predicate")
        visiting.add(fact)
        capability, dependencies = _RULES[fact]
        for dependency in dependencies:
            require(dependency)
        visiting.remove(fact)
        established.add(fact)
        plan.append(capability)

    for fact in _GOALS[goal]:
        require(fact)
    return plan


def next_step(goal, name, done):
    """Reject gaps and duplicates before resuming. / 恢复前拒绝跳步和重复步骤。"""
    plan = compile_goal(goal, name)
    if (type(done) is not list or len(done) > len(plan)
            or any(type(cap) is not str for cap in done) or plan[:len(done)] != done):
        raise ValueError("invalid completed steps")
    return plan[len(done)] if len(done) < len(plan) else None
