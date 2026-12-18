"""Print the next PAOS batch brief. Never launch a session or modify a checkout."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
HEADING = "## Next batch / 下一批"
FIELDS = {
    "batch": "Batch / 批次",
    "agent_limit": "Agent limit / 子 Agent 上限",
    "milestone": "Milestone / 里程碑",
    "acceptance": "Acceptance / 验收",
    "budget": "Budget / 预算",
    "architecture": "Architecture / 架构",
    "evidence": "Evidence / 证据",
    "blockers": "Blockers / 阻塞",
    "first_step": "First step / 第一步",
}
RECORDS = {"management/HANDOVER.md", "management/CURRENT.md", "PROGRESS.md"}


def parse_brief(text):
    """Take only the bounded, reviewed fields, never the full transcript or logs."""
    lines = text.splitlines()
    headings = [" ".join(line.rstrip().rstrip("#").split()) for line in lines]
    if HEADING not in lines or headings.count(HEADING) != 1:
        raise ValueError(f"Expected one {HEADING}")

    def header(label, pattern):
        values = [line for line in lines if line.startswith(label)]
        if len(values) == 1:
            match = re.fullmatch(re.escape(label) + r" · `(" + pattern + r")`", values[0])
            if match:
                return match[1]
        raise ValueError(f"Check {label}")

    result = {
        "baseline": header("Baseline / 基线", r"[0-9a-f]{40}"),
        "branch": header("Branch / 分支", r"[A-Za-z0-9][A-Za-z0-9._/-]{0,119}"),
    }
    labels = {label: key for key, label in FIELDS.items()}
    for line in lines[lines.index(HEADING) + 1:]:
        if line.startswith("## "):
            break
        if not line.strip():
            continue
        label, sep, value = line.partition(" · ")
        key = labels.get(label.removeprefix("- "))
        if not line.startswith("- ") or not key or key in result or not sep:
            raise ValueError("Unexpected or repeated field / 字段未知或重复")
        if key in ("batch", "agent_limit"):
            if not re.fullmatch(r"[1-9][0-9]{0,5}", value):
                raise ValueError(f"Expected positive integer / 请输入正整数 · {label}")
            value = int(value)
            if key == "agent_limit" and value > 8:
                raise ValueError("At most 8 subagents / 子 Agent 上限为 8")
        else:
            en, _, zh = value.partition(" / ")
            if (len(value) > 480 or not value.isprintable()
                    or not re.search("[a-zA-Z]{2}", en) or not re.search("[一-鿿]", zh)):
                raise ValueError(f"Expected concise English / 中文 · {label}")
        result[key] = value
    for key, label in FIELDS.items():
        if key not in result:
            raise ValueError(f"Missing / 缺少 · {label}")
    return result


def git(root, *args):
    try:
        return subprocess.run(
            ["git", *args], cwd=root, capture_output=True, check=True,
            stdin=subprocess.DEVNULL, timeout=30, encoding="utf-8", errors="replace",
        ).stdout.rstrip("\n")
    except (OSError, subprocess.SubprocessError):
        raise ValueError(f"Cannot verify git {args[0]} / 无法核验 Git 状态") from None


def clean_main(root):
    if git(root, "symbolic-ref", "HEAD") != "refs/heads/main":
        raise ValueError("Expected main / 请核对当前分支")
    if git(root, "status", "--porcelain", "--untracked-files=all"):
        raise ValueError("Preserve local changes / 请保留并核对本地改动")
    return git(root, "rev-parse", "HEAD")


def check_main(root, baseline):
    """Verify local state and the live remote ref. Remote CI is checked separately."""
    if not re.fullmatch("[a-f0-9]{40}", baseline):
        raise ValueError("Invalid baseline / 基线无效")
    head = clean_main(root)
    git(root, "merge-base", "--is-ancestor", baseline, head)
    changed = git(root, "diff", "--name-only", "-z", "--no-renames", baseline, head)
    if set(changed.split("\0")) - RECORDS - {""}:
        raise ValueError("Changes beyond checkpoint records / 基线后存在交接记录之外的改动")
    remote = git(root, "ls-remote", "--exit-code", "origin", "refs/heads/main")
    if remote != head + "\trefs/heads/main":
        raise ValueError("Remote main differs / 远程主线已变化")
    if clean_main(root) != head:
        raise ValueError("Checkout changed / 检出内容已变化")
    return head


def main():
    parser = argparse.ArgumentParser(description=__doc__ + " / 输出交接摘要，不启动会话或修改工作区。")
    parser.add_argument("--batch", type=int, help="Reject a different batch number / 核对批次号")
    parser.add_argument("--check-main", action="store_true",
                        help="Check clean main and live origin / 核对干净主线与实时远端")
    parser.add_argument("--json", action="store_true", help="Print structured data / 输出结构化数据")
    args = parser.parse_args()
    try:
        data = parse_brief((ROOT / "management/HANDOVER.md").read_text(encoding="utf-8"))
        if args.batch is not None and args.batch != data["batch"]:
            raise ValueError("Batch number mismatch / 批次不符")
        revision = (check_main(ROOT, data["baseline"]) if args.check_main
                    else git(ROOT, "rev-parse", "HEAD"))
        if args.check_main and data != parse_brief(git(ROOT, "show", revision + ":management/HANDOVER.md")):
            raise ValueError("Brief differs from main / 摘要与主线不一致")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    if args.json:
        print(json.dumps(dict(data, revision=revision, main_checked=args.check_main,
                              ci_checked=False, launch_authorized=False), sort_keys=True))
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        status = "Main matched / 主线一致" if args.check_main else "Preview / 预览"
        print(f"{status} · {revision}")
        print("CI unchecked. No launch authority. / 未核验 CI，摘要不授予启动权限。")
        print(f"Checkpoint / 交接基线 · {data['branch']} @ {data['baseline']}")
        for key, label in FIELDS.items():
            print(f"{label} · {data[key]}")


if __name__ == "__main__":
    main()
