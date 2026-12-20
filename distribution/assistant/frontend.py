"""The trusted console has no peer sessions or budget objects.
受信控制台进程不接收对端会话或预算对象。
"""
import sys

# Only these successful exit statuses represent a confirmed operation.
# 操作确认只用专用退出码传递，不转发任意按键或自由文本。
QUERIES = {
    20: ("compare", "compare device memory"),
    21: ("show", "show memory usage"),
}


def main(args):
    if args == ["confirm"]:
        from .keyboard import confirm
        command = confirm()
        for status, (_, expected) in QUERIES.items():
            if type(command) is str and command == expected:
                return status
        raise PermissionError("unsupported operation")
    if (len(args) == 2 and args[0] in ("RESULT", "RESUME")
            and args[1] in ("desktop", "edge", "server")):
        from .panel import show
        show(*args)
        return 0
    raise PermissionError("invalid view")


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception:
        sys.exit(1)
