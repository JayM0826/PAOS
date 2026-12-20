"""Operator commands for offline Core history. / 本地操作者的 Core 离线归档命令。"""

import json
from pathlib import Path
import sys

from . import snapshot

_HELP = """\
python3 -B -m distribution.continuity.archive save SOURCE TARGET OWNER
python3 -B -m distribution.continuity.archive restore SOURCE TARGET OWNER --sha256 DIGEST

Stop all clients first. Use private absolute paths and a new target.
先停止全部客户端。使用私有目录中的绝对路径，目标须为新文件。

save     Archive an active v2 store. Keep the returned SHA-256 separately.
         归档活动 v2 库，另行保管返回的 SHA-256 摘要。
restore  Verify an archived v2 file against an independently trusted digest.
         使用独立可信的摘要验证归档 v2 文件，生成新副本。

Inspect either output with system-read only. Neither operation replays work.
两种输出均仅供 system-read 检查。保存和恢复均不重放任务。"""


def _path(value):
    # Reject forms that Path would silently rewrite, such as a trailing slash.
    # 拒绝 Path 会悄然改写的路径写法，例如末尾的斜线。
    path = Path(value)
    if not path.is_absolute() or str(path) != value:
        raise ValueError
    return path


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args in (["--help"], ["-h"], ["save", "--help"], ["restore", "--help"]):
        print(_HELP)
        return 0
    try:
        match args:
            case ["save", source, target, owner]:
                digest = snapshot.save(_path(source), _path(target), owner)
            case ["restore", source, target, owner, "--sha256", digest]:
                snapshot.restore(_path(source), _path(target), owner, digest)
            case _:
                raise ValueError
    except ValueError:
        print(json.dumps({"error": "invalid_arguments"}), file=sys.stderr)
        return 2
    except (RuntimeError, OSError, MemoryError):
        print(json.dumps({"error": "archive_failed"}), file=sys.stderr)
        return 1

    print(json.dumps({"operation": args[0], "archived": True, "sha256": digest}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
