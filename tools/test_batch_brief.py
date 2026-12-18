"""Offline checks for the handover parser and the live main-branch guard."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from . import batch_brief
else:
    import batch_brief


BASELINE = "ab" * 20
BRANCH = "codex/review-handoff"
HEADERS = (
    f"Branch / 分支 · `{BRANCH}`",
    f"Baseline / 基线 · `{BASELINE}`",
)
SECTION = "## Next batch / 下一批"
FIELDS = {
    "batch": ("Batch / 批次", 17),
    "agent_limit": ("Agent limit / 子 Agent 上限", 8),
    "milestone": ("Milestone / 里程碑", "Review G1 / 复核 G1"),
    "acceptance": ("Acceptance / 验收", "Replay succeeds / 回放成功"),
    "budget": ("Budget / 预算", "Two hours / 两小时"),
    "architecture": ("Architecture / 架构", "Keep the schema / 保留现有结构"),
    "evidence": ("Evidence / 证据", "Test log / 测试日志"),
    "blockers": ("Blockers / 阻塞", "Missing fixture / 缺少样例"),
    "first_step": ("First step / 第一步", "Read the log / 阅读日志"),
}
ITEMS = [f"- {label} · {value}" for label, value in FIELDS.values()]
BRIEF = "\n".join((
    "# Integration handover / 集成交接", "", *HEADERS, "", SECTION, "",
    *ITEMS, "", "## Notes / 备注", "- Unrelated note / 其他说明", "",
))


class ParseBriefTests(unittest.TestCase):
    def test_bilingual_section_and_integer_types(self):
        result = batch_brief.parse_brief(BRIEF)
        self.assertEqual(result["baseline"], BASELINE)
        self.assertEqual(result["branch"], BRANCH)
        for key, (_, value) in FIELDS.items():
            self.assertEqual(result[key], value)
            self.assertIs(type(result[key]), type(value))

    def test_each_header_section_and_item_required_once(self):
        for line in (*HEADERS, SECTION, *ITEMS):
            for replacement in ("", f"{line}\n{line}"):
                with self.subTest(line=line, replacement=replacement), self.assertRaises(ValueError):
                    batch_brief.parse_brief(BRIEF.replace(line, replacement))

    def test_wrong_section_or_extra_field(self):
        for text in (
            BRIEF.replace(ITEMS[-1], "") + ITEMS[-1] + "\n",
            BRIEF + "  " + SECTION + "  \n" + ITEMS[0] + "\n",
            BRIEF + "##  Next batch / 下一批 ##\n" + ITEMS[0] + "\n",
            BRIEF.replace(SECTION, SECTION + "\n- Approval / 批准 · Yes / 是"),
            BRIEF.replace(HEADERS[0], "- " + HEADERS[0]),
            BRIEF.replace(HEADERS[1], HEADERS[1] + " trailing"),
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                batch_brief.parse_brief(text)

    def test_malformed_values(self):
        for old, choices in (
            (BASELINE, (BASELINE.upper(), BASELINE[:-1], BASELINE + "0", "z" * 40)),
            (BRANCH, ("", "two words")),
            ("· 17", ("· 0", "· -1", "· 2.5")),
            ("· 8", ("· 0", "· -1", "· 9", "· eight")),
            (FIELDS["evidence"][1], ("", "Only English", "只有中文", "Log / English", "a" * 1001 + " / 日志")),
        ):
            for value in choices:
                with self.subTest(old=old, value=value), self.assertRaises(ValueError):
                    batch_brief.parse_brief(BRIEF.replace(old, value))


class CheckMainTests(unittest.TestCase):
    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.root, text=True, check=True, capture_output=True,
        ).stdout.strip()

    def commit(self, *paths):
        self.git("add", "--", *paths)
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name).resolve()
        # Keep even inherited Git worktree, URL rewrite and hook settings out.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(
            HOME=str(home), USERPROFILE=str(home), XDG_CONFIG_HOME=str(home),
            GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0",
            GIT_AUTHOR_NAME="Fixture", GIT_COMMITTER_NAME="Fixture",
            GIT_AUTHOR_EMAIL="fixture@example.invalid", GIT_COMMITTER_EMAIL="fixture@example.invalid",
        )
        isolated = patch.dict(os.environ, env, clear=True)
        isolated.start()
        self.addCleanup(isolated.stop)
        self.root = home / "work"
        self.root.mkdir()
        self.origin = home / "origin.git"
        self.git("init", "-q", "--bare", str(self.origin))
        self.git("init", "-q")
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.git("remote", "add", "origin", str(self.origin))
        self.code = self.root / "pilot.py"
        self.code.write_text("version = 1\n", encoding="utf-8")
        self.baseline = self.commit("pilot.py")
        (self.root / "management").mkdir()
        docs = ("management/CURRENT.md", "management/HANDOVER.md", "PROGRESS.md")
        for path in docs:
            (self.root / path).write_text("checkpoint\n", encoding="utf-8")
        self.head = self.commit(*docs)
        self.git("push", "-qu", "origin", "main")

    def test_clean_main_and_document_only_checkpoint(self):
        for base in (self.baseline, self.head):
            self.assertEqual(batch_brief.check_main(self.root, base), self.head)

    def test_wrong_branch_and_detached_head(self):
        self.git("checkout", "-qb", "topic")
        with self.assertRaises(ValueError):
            batch_brief.check_main(self.root, self.baseline)
        self.git("checkout", "-q", "--detach")
        with self.assertRaises(ValueError):
            batch_brief.check_main(self.root, self.baseline)

    def test_dirty_worktree_index_and_untracked_file(self):
        pending = self.root / "pending.txt"
        pending.write_text("untracked\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            batch_brief.check_main(self.root, self.baseline)
        pending.unlink()
        self.code.write_text("version = 2\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            batch_brief.check_main(self.root, self.baseline)
        self.git("add", "pilot.py")
        with self.assertRaises(ValueError):
            batch_brief.check_main(self.root, self.baseline)

    def test_unavailable_origin_is_not_a_match(self):
        self.git("remote", "remove", "origin")
        with self.assertRaises(ValueError):
            batch_brief.check_main(self.root, self.baseline)

    def test_cli_checks_batch_and_never_authorizes_launch(self):
        note = self.root / "management/HANDOVER.md"
        note.write_text(BRIEF.replace(BASELINE, self.baseline), encoding="utf-8")
        committed = self.commit("management/HANDOVER.md")
        self.git("push", "-q", "origin", "main")
        with patch.object(batch_brief, "ROOT", self.root):
            output = io.StringIO()
            with patch.object(sys, "argv", ["brief", "--batch", "17", "--json", "--check-main"]), \
                    redirect_stdout(output):
                batch_brief.main()
            result = json.loads(output.getvalue())
            self.assertEqual(result["revision"], committed)
            self.assertIs(result["main_checked"], True)
            self.assertIs(result["ci_checked"], False)
            self.assertIs(result["launch_authorized"], False)
            self.assertNotIn("Unrelated note", output.getvalue())
            with patch.object(sys, "argv", ["brief", "--batch", "18", "--json"]), \
                    redirect_stdout(io.StringIO()) as rejected, redirect_stderr(io.StringIO()), \
                    self.assertRaises(SystemExit) as failure:
                batch_brief.main()
            self.assertEqual(failure.exception.code, 2)
            self.assertEqual(rejected.getvalue(), "")

    def test_remote_drift_even_when_tracking_ref_matches(self):
        self.git("--git-dir", str(self.origin), "update-ref", "refs/heads/main", self.baseline)
        self.assertEqual(self.git("rev-parse", "origin/main"), self.head)
        with self.assertRaises(ValueError):
            batch_brief.check_main(self.root, self.baseline)

    def test_unrelated_commit_with_identical_tree(self):
        unrelated = self.git("commit-tree", "HEAD^{tree}", "-m", "independent root")
        with self.assertRaises(ValueError):
            batch_brief.check_main(self.root, unrelated)

    def test_code_change_even_when_pushed(self):
        self.code.write_text("version = 2\n", encoding="utf-8")
        self.commit("pilot.py")
        self.git("push", "-q", "origin", "main")
        with self.assertRaises(ValueError):
            batch_brief.check_main(self.root, self.baseline)

    def test_leading_space_is_a_different_path(self):
        (self.root / " PROGRESS.md").write_text("unexpected", encoding="utf-8")
        self.commit(" PROGRESS.md")
        self.git("push", "-q", "origin", "main")
        with self.assertRaises(ValueError):
            batch_brief.check_main(self.root, self.baseline)

    def test_same_sha_branch_change_during_remote_check(self):
        real_git = batch_brief.git

        def change_branch(root, *args):
            result = real_git(root, *args)
            if args[0] == "ls-remote":
                self.git("checkout", "-qb", "concurrent")
            return result

        with patch.object(batch_brief, "git", side_effect=change_branch), self.assertRaises(ValueError):
            batch_brief.check_main(self.root, self.baseline)

    def test_rename_into_allowed_document_cannot_hide_source_deletion(self):
        # Ordinary git diff --name-only can list just the allowed destination.
        self.code.replace(self.root / "management/CURRENT.md")
        self.commit("pilot.py", "management/CURRENT.md")
        self.git("push", "-q", "origin", "main")
        with self.assertRaises(ValueError):
            batch_brief.check_main(self.root, self.baseline)
