"""Windows-only, single-turn development probe. / 仅供 Windows 开发机单轮验证。"""

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time


_VERSION = b"codex-cli 0.179.0"
# Authenticode checked at review. Re-review the flags and pin before upgrading.
# 评审时核验 Authenticode 签名，升级须重新评审开关和摘要。
_PIN = "a6820f2e507da17ca63f7d27b0ab1dae8481895f99f8f3192924c6c0fddd2213"
PROMPT_SHA = "8dd2f91a0602e9c2ac0ee98d257c9b0427b3cdbbf48100d28ba96a95f191e595"
SCHEMA_SHA = "5b729e4274d336f6f9696076b2f6b9b03cf22e50028677a5c6851d11fcb2c00c"
_OFF = (
    "shell_tool", "shell_snapshot", "apps", "hooks", "plugins", "browser_use",
    "browser_use_external", "computer_use", "image_generation", "in_app_browser",
    "in_app_local_automation", "tool_suggest", "view_image", "code_mode",
    "multi_agent", "multi_agent_v2", "goals", "memories", "external_agent_memory_import",
    "artifact", "mcp_connection_sharing", "host_skills_read", "standalone_web_search",
    "unbounded_connection_retries",
)
_SETTINGS = (
    'forced_login_method="chatgpt"', 'model_reasoning_effort="low"',
    'web_search="disabled"', "mcp_servers={}", "allow_login_shell=false",
    "project_doc_max_bytes=0", "skills.include_instructions=false", "skills.bundled.enabled=false",
    'history.persistence="none"', "analytics.enabled=false", "feedback.enabled=false",
    "check_for_update_on_startup=false",
)
_SWITCHES = (
    *(arg for name in _OFF for arg in ("--disable", name)),
    "--enable", "skip_host_skill_discovery",
    *(arg for setting in _SETTINGS for arg in ("-c", setting)),
)
_EXEC = (
    "--no-daemon", "--ask-for-approval", "never", "exec", "--ignore-user-config",
    "--ignore-rules", "--skip-git-repo-check", "--ephemeral", "--no-subagents",
    "--sandbox", "read-only", "--json", "--color", "never", *_SWITCHES,
)
_TIMEOUT = 120
_MAX_STREAM = 128 * 1024


class AdapterError(RuntimeError):
    """Public diagnostics contain no CLI output. / 公开诊断不包含 CLI 原文。"""


@dataclass(frozen=True, slots=True, repr=False)
class Result:
    answer: dict
    input_tokens: int
    cached_input_tokens: int
    output_tokens: int
    latency_ms: int
    reasoning_output_tokens: int | None = None
    cache_write_input_tokens: int | None = None
    warning_count: int = 0


def _check(value):
    if not value:
        raise ValueError("invalid lab exchange")


def _executable():
    _check(os.name == "nt")
    binary = Path(os.environ["LOCALAPPDATA"]) / "Programs/OpenAI/Codex/bin/codex.exe"
    _check(binary.is_absolute() and binary.is_file())
    with binary.open("rb") as file:
        _check(hashlib.file_digest(file, "sha256").hexdigest() == _PIN)
    return str(binary)


def _environment(root):
    # Only the CLI resolves its login. Never pass API keys, proxies or endpoint overrides.
    # 仅 CLI 解析登录状态。不继承密钥、代理或地址覆盖。
    keep = ("SYSTEMROOT", "WINDIR", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "CODEX_HOME")
    env = {key: os.environ[key] for key in keep if key in os.environ}
    return dict(env, TMP=str(root), TEMP=str(root))


def _process(command, work, env, *, data=b"", timeout=15):
    """Drain both pipes with independent size limits and one absolute deadline.
    两条输出管道各自限长，所有管道共用绝对截止时间。
    """
    end = time.monotonic() + timeout
    proc = subprocess.Popen(command, cwd=work, env=env, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    failed = threading.Event()
    out, err = bytearray(), bytearray()

    def pipe(stream, sink):
        try:
            with stream:
                if sink is None:
                    if data:
                        _check(stream.write(data) == len(data))
                    return
                while block := stream.read(8192):
                    _check(len(sink) + len(block) <= _MAX_STREAM)
                    sink.extend(block)
        except Exception:
            failed.set()

    threads = [threading.Thread(target=pipe, args=pair, daemon=True) for pair in
               ((proc.stdout, out), (proc.stderr, err), (proc.stdin, None))]
    try:
        for thread in threads:
            thread.start()
        while proc.poll() is None:
            left = end - time.monotonic()
            _check(left > 0 and not failed.wait(min(left, .05)))
        for thread in threads:
            thread.join(max(0, end - time.monotonic()))
            _check(not thread.is_alive())
        _check(not failed.is_set() and proc.returncode == 0 and time.monotonic() <= end)
        return bytes(out), bytes(err)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
        for thread in threads:
            if thread.is_alive():
                thread.join(1)


def _prepare(root):
    binary = _executable()
    env = _environment(root)
    if os.name == "nt":
        profile = Path(env["USERPROFILE"]) / ".codex"
        home = Path(env.get("CODEX_HOME", profile))
        _check(home.is_absolute() and not any((home / name).exists()
                                              for name in ("AGENTS.md", "AGENTS.override.md")))
    work = root / "empty"
    work.mkdir(mode=0o700)
    version, _ = _process([binary, "--version"], work, env)
    _check(version.strip() == _VERSION)
    help_text, _ = _process([binary, *_EXEC, "--help"], work, env)
    for flag in ("--ephemeral", "--ignore-user-config", "--ignore-rules", "--json",
                 "--no-subagents", "--output-schema", "--skip-git-repo-check", "--sandbox"):
        _check(flag.encode("ascii") in help_text)
    # Inspect feature switches against a clean home, without session credentials.
    # 在空白目录内检查功能开关，此步不需要登录。
    home = root / "check"
    home.mkdir(mode=0o700)
    flags, _ = _process([binary, "features", "list", *_SWITCHES], work,
                        dict(env, CODEX_HOME=str(home)))
    rows = [line.split() for line in flags.decode("utf-8").splitlines() if line.strip()]
    effective = {row[0]: row[-1] for row in rows}
    _check(len(effective) == len(rows) and all(effective.get(name) == "false" for name in _OFF)
           and effective.get("skip_host_skill_discovery") == "true")
    stdout, stderr = _process([binary, "login", "status"], work, env)
    _check((stdout + stderr).strip() == b"Logged in using ChatGPT")
    _check(not any(work.iterdir()))
    return binary, work, env


def preflight():
    """Offline readiness check. Never submits a prompt. / 仅检查就绪状态，不提交提示。"""
    try:
        with tempfile.TemporaryDirectory() as tmp:
            _prepare(Path(tmp))
        return _VERSION.decode("ascii")
    except Exception:
        pass
    raise AdapterError("Codex lab preflight denied")


def _unique(pairs):
    fields = dict(pairs)
    _check(len(fields) == len(pairs))
    return fields


def _json(text):
    return json.loads(text, object_pairs_hook=_unique, parse_constant=lambda _: _check(False))


@dataclass(frozen=True, slots=True, repr=False)
class Observation:
    answer: dict | None
    usage: dict | None
    events: dict[str, int]
    reason: str


_USAGE = {"input_tokens", "cached_input_tokens", "output_tokens",
          "cache_write_input_tokens", "reasoning_output_tokens"}
_TOOLS = {"command_execution", "file_change", "mcp_tool_call", "tool_call",
          "function_call_output", "hook_prompt", "sub_agent_activity",
          "collab_tool_call", "web_search", "todo_list"}


def _shape(event):
    kind = event.get("type")
    if kind in ("thread.started", "turn.started", "turn.completed", "turn.failed", "error"):
        return kind
    item = event.get("item")
    if (kind not in ("item.started", "item.completed", "item.updated")
            or type(item) is not dict or type(item.get("type")) is not str):
        return "unknown"
    payload = item["type"]
    if payload in _TOOLS:
        return "tool"
    if kind == "item.started" and payload == "reasoning":
        return "reasoning"
    if kind != "item.completed":
        return "unknown"
    # 0.179.0 emits nonfatal warnings as completed error items with severity.
    # 0.179.0 将非致命警告标记为含严重程度字段的已完成错误条目。
    if (payload == "error" and item.get("severity") == "warning"
            and set(event) == {"type", "item"} and set(item) == {"id", "type", "message", "severity"}
            and type(item["id"]) is str and type(item["message"]) is str):
        return "warning"
    return payload if payload in ("reasoning", "agent_message", "error") else "unknown"


def _usage(record):
    _check(type(record) is dict and record.keys() <= _USAGE
           and all(type(v) is int and 0 <= v < 2**63 for v in record.values()))
    inputs, outputs = record["input_tokens"], record["output_tokens"]
    _check(inputs > 0 and outputs > 0 and record["cached_input_tokens"] <= inputs
           and record.get("reasoning_output_tokens", 0) <= outputs)
    return record


def extract(raw: bytes) -> Observation:
    """Inspect an in-memory stream only. Never score, invoke or return diagnostic text.
    只检查内存字节流，不评分、不发起调用、不返回诊断原文。
    """
    from . import cases

    counts = {}
    usage = None
    answer = None
    reason = "encoding"
    try:
        _check(type(raw) is bytes and 0 < len(raw) <= _MAX_STREAM)
        lines = raw.decode("utf-8").removesuffix("\n").split("\n")
        _check(1 <= len(lines) <= 64)
        events = [_json(line) for line in lines]
        reason = "envelope"
        _check(all(type(event) is dict for event in events))
        shapes = [_shape(event) for event in events]
        for kind in shapes:
            counts[kind] = counts.get(kind, 0) + 1
        # Preserve bounded usage even for an unscorable turn, never the raw envelope.
        # 即使轮次不可评分，也只保留经核验的用量，绝不保留事件原文。
        if shapes[-1] == "turn.completed" and counts["turn.completed"] == 1:
            try:
                usage = _usage(events[-1].get("usage"))
            except (ValueError, KeyError):
                pass
        if "tool" in counts:
            return Observation(None, usage, counts, "tool")
        _check(shapes[0] == "thread.started" and shapes[-1] == "turn.completed")
        ordered = [kind for kind in shapes if kind != "warning"]
        _check(ordered[:2] == ["thread.started", "turn.started"]
               and ordered[-2:] == ["agent_message", "turn.completed"]
               and all(kind == "reasoning" for kind in ordered[2:-2]))
        reason = "schema"
        item = events[shapes.index("agent_message")]["item"]
        _check(item.get("phase") in (None, "final_answer"))
        text = item["text"]
        _check(type(text) is str and 0 < len(text.encode("utf-8")) < 1024)
        value = _json(text)
        _check(type(value) is dict and cases.validate(value) is None)
        answer = value
        reason = "ok" if usage is not None else "usage"
    except (ValueError, TypeError, KeyError, RecursionError):
        pass
    return Observation(answer, usage, counts, reason)


def run(*, consent=False, observe=None):
    """The caller owns the durable one-shot claim. / 调用方持有持久化单次领取记录。"""
    if consent is not True:
        raise AdapterError("explicit consent required")
    phase = "preflight"
    try:
        from . import cases

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary, work, env = _prepare(root)
            data = cases.prompt().encode("utf-8")
            _check(0 < len(data) < 3072 and b"\0" not in data)
            schema = root / "response.json"
            spec = json.dumps(cases.schema(), allow_nan=False).encode("ascii")
            _check(hashlib.sha256(spec).hexdigest() == SCHEMA_SHA
                   and hashlib.sha256(data).hexdigest() == PROMPT_SHA)
            schema.write_bytes(spec)
            command = [binary, *_EXEC, "--output-schema", str(schema), "-"]
            phase = "execution"
            start = time.monotonic_ns()
            raw, _ = _process(command, work, env, data=data, timeout=_TIMEOUT)
            elapsed = (time.monotonic_ns() - start) // 1_000_000
            phase = "response"
            record = extract(raw)
            phase = "response " + record.reason
            if observe is not None:
                observe(record)
            _check(record.reason == "ok")
            return Result(record.answer, latency_ms=elapsed, **record.usage,
                          warning_count=record.events.get("warning", 0))
    except Exception:
        pass
    raise AdapterError(f"Codex lab {phase} denied")
