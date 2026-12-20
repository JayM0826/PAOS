"""Admission for the optional built-in CPU intent classifier.
可选内置 CPU 意图分类器的本机准入检查。
"""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import stat
import subprocess


_MIN_KIB = 64 * 1024
_MAX = (1 << 63) - 1
_ROOT = "/sys/fs/cgroup"


@dataclass(frozen=True, slots=True, repr=False)
class Hardware:
    system: str
    machine: str
    cpus: int
    available_kib: int

    def __post_init__(self):
        if (any(type(s) is not str or not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", s)
                for s in (self.system, self.machine))
                or type(self.cpus) is not int or not 0 <= self.cpus <= 2**20
                or type(self.available_kib) is not int or not 0 <= self.available_kib <= _MAX // 1024):
            raise ValueError("invalid hardware")


def admits(hw: Hardware) -> bool:
    if type(hw) is not Hardware:
        raise ValueError("invalid hardware")
    try:
        hw.__post_init__()
    except (AttributeError, ValueError):
        return False
    return (hw.system == "Linux" and hw.machine in ("x86_64", "aarch64")
            and hw.cpus >= 1 and hw.available_kib >= _MIN_KIB)


def _read(path, limit=4096):
    with open(path, "rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("measurement too large")
    return data.decode("ascii").strip()


def _number(text):
    if not re.fullmatch(r"0|[1-9][0-9]{0,18}", text) or int(text) > _MAX:
        raise ValueError("invalid resource counter")
    return int(text)


def _hierarchies(membership, mounts):
    """Match both resource controllers to fully visible Linux mount roots.
    将两个控制器分别对应到可完整检查的挂载层级。
    """
    groups = {}
    for line in membership.splitlines():
        index, names, group = line.split(":", 2)
        if (_number(index) == 0) != (names == ""):
            raise ValueError("invalid hierarchy")
        for key in set(names.split(",")) & {"", "cpu", "memory"}:
            if key in groups:
                raise ValueError("duplicate hierarchy")
            groups[key] = group
    roots = {}
    for line in mounts.splitlines():
        left, right = line.split(" - ", 1)
        kind, _, flags = right.split()
        if kind not in ("cgroup", "cgroup2"):
            continue
        root, mount = left.split()[3:5]
        keys = {""} if kind == "cgroup2" else set(flags.split(",")) & {"cpu", "memory"}
        for key in keys:
            if (key in roots or root != "/" or
                    not re.fullmatch(_ROOT + r"(?:/[a-z0-9,_-]+)?", mount)):
                raise ValueError("ambiguous control mount")
            roots[key] = mount
    for name in ("cpu", "memory"):
        key = name if name in groups else ""
        if key not in groups or key not in roots or (not key and name in roots):
            raise ValueError("missing control mount")
        group = groups[key]
        if not group.startswith("/"):
            raise ValueError("invalid cgroup path")
        parts = [] if group == "/" else group[1:].split("/")
        if len(parts) > 32 or any(p in (".", "..") or not re.fullmatch(
                r"[A-Za-z0-9._:@-]{1,255}", p) for p in parts):
            raise ValueError("invalid cgroup path")
        yield name, bool(key), roots[key], parts


def _limits(cpu, ram, membership):
    mounts = _read("/proc/self/mountinfo", 1024 * 1024)
    for name, legacy, root, parts in _hierarchies(membership, mounts):
        path = root
        for depth in range(len(parts) + 1):
            if depth:
                path += "/" + parts[depth - 1]
            if not legacy:
                try:
                    maximum = _read(f"{path}/{name}.max")
                except FileNotFoundError:
                    # Only a real v2 root can lack both limits and cgroup.type.
                    # 仅 v2 真正的根可同时缺少限额文件和 cgroup.type。
                    if depth or name not in _read(path + "/cgroup.controllers").split():
                        raise
                    try:
                        _read(path + "/cgroup.type")
                    except FileNotFoundError:
                        continue
                    raise ValueError("missing cgroup limit")
            if name == "cpu":
                if legacy:
                    quota = _read(path + "/cpu.cfs_quota_us")
                    period = _read(path + "/cpu.cfs_period_us")
                else:
                    quota, period = maximum.split()
                interval = _number(period)
                if not interval:
                    raise ValueError("invalid CPU period")
                if quota != ("-1" if legacy else "max"):
                    cpu = min(cpu, _number(quota) // interval)
            else:
                limit = _read(path + "/memory.limit_in_bytes") if legacy else maximum
                used = _number(_read(path + ("/memory.usage_in_bytes" if legacy else "/memory.current")))
                if legacy or limit != "max":
                    ram = min(ram, max(0, _number(limit) - used) // 1024)
    return cpu, ram


def probe() -> Hardware:
    """Measure visible headroom, never silently assume missing limits are unlimited.
    只测量可见余量，不将缺失的限额视为无限资源。
    """
    try:
        info = os.uname()
        if info.sysname != "Linux":
            raise ValueError("unsupported system")
        membership = _read("/proc/self/cgroup", 65536)
        affinity = os.sched_getaffinity(0)
        available, = re.findall(r"^MemAvailable:[ \t]+([0-9]+)[ \t]+kB$",
                                _read("/proc/meminfo", 65536), re.MULTILINE)
        cpu, ram = _limits(len(affinity), _number(available), membership)
        if membership == _read("/proc/self/cgroup", 65536) and affinity == os.sched_getaffinity(0):
            return Hardware(info.sysname, info.machine, cpu, ram)
    except (AttributeError, OSError, ValueError):
        pass
    raise ValueError("hardware measurement unavailable")


def _executable(cli):
    if type(cli) is not str or not (1 <= len(cli) <= 4096):
        raise ValueError("invalid local executable")
    path = Path(cli)
    if (path.name != "paos" or not path.is_absolute() or ".." in path.parts
            or str(path.resolve(strict=True)) != cli):
        raise ValueError("invalid local executable")
    meta = path.lstat()
    if (not stat.S_ISREG(meta.st_mode) or meta.st_uid not in (0, os.geteuid())
            or meta.st_mode & (stat.S_ISUID | stat.S_ISGID | 0o022) or not os.access(cli, os.X_OK)):
        raise ValueError("untrusted local executable")
    # Reject launcher scripts. The operator must separately review the binary.
    # 拒绝启动脚本，二进制仍须由操作者独立审核。
    with path.open("rb") as stream:
        if stream.read(6) != b"\x7fELF\x02\x01":
            raise ValueError("expected 64-bit little-endian ELF")


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate fields")
    return result


def _label(raw):
    if not 1 <= len(raw) <= 512 or not raw.endswith(b"\n") or raw.count(b"\n") != 1:
        raise ValueError("invalid classifier output")
    data = json.loads(raw.decode("ascii"), object_pairs_hook=_unique)
    if (type(data) is not dict
            or set(data) != {"mode", "profile", "label", "elapsed_us", "budget_kib", "estimated_kib"}
            or data["mode"] != "LOCAL_INTENT" or data["profile"] != "context"
            or data["label"] not in ("system", "service", "task", "unknown")
            or type(data["elapsed_us"]) is not int or not 0 <= data["elapsed_us"] < 2_000_000
            or any(type(data[field]) is not int or data[field] != 8192
                   for field in ("budget_kib", "estimated_kib"))):
        raise ValueError("invalid classifier metadata")
    return data["label"]


def classify_local(cli: str, prompt: str) -> str:
    """Only call with an operator-reviewed PAOS binary after explicit local approval.
    仅在用户明确同意本地执行后使用操作者审核过的 PAOS 程序。
    """
    try:
        if (type(prompt) is not str or not 1 <= len(prompt) <= 96 or not prompt.strip()
                or re.search(r"[\x00-\x1f\x7f-\x9f]", prompt)):
            raise ValueError("invalid input")
        payload = prompt.encode("utf-8")
        if len(payload) > 96:
            raise ValueError("input too long")
        _executable(cli)
        if admits(probe()):
            result = subprocess.run([cli, "intent-hex"], input=payload.hex().encode("ascii"),
                                    cwd="/", env={}, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, timeout=3, check=True)
            return _label(result.stdout)
    except (AttributeError, OSError, RuntimeError, ValueError, subprocess.SubprocessError):
        pass
    # Do not propagate OS paths, child diagnostics, prompts or raw JSON.
    # 不传播路径、子进程诊断、提示词或原始回复。
    raise ValueError("local classification unavailable")
