"""Check handover structure and local links, not remote state."""
import re
from pathlib import Path

if __package__:
    from .batch_brief import parse_brief
else:
    from batch_brief import parse_brief

ROOT = Path(__file__).resolve().parents[1]


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def verify(root):
    files = ["VISION.md"] + [f"management/{stem}.md" for stem in
                             ("QA", "README", "CURRENT", "HANDOVER", "MODULES", "TEMPLATE", "BATCHES", "INTEGRATION-REVIEW")]
    for name in files:
        path = root / name
        text = path.read_text(encoding="utf-8")
        require(re.search("[一-鿿]", text) and re.search("[A-Za-z]{3}", text), name)
        for link in re.findall(r"\]\(([^)]+)\)", text):
            if link.startswith("https://"):
                continue
            target = (path.parent / link.split("#")[0]).resolve()
            require(target.is_relative_to(root) and target.exists(), f"{name}: {link}")

    note = (root / "management/HANDOVER.md").read_text(encoding="utf-8")
    for label in ["Scope / 范围", "Evidence / 证据", "Pending and blockers / 遗留与阻塞", "Resume / 恢复"]:
        body = re.search(r"^## " + re.escape(label) + r"\n(.*?)(?=^## |\Z)", note, re.M | re.S)
        require(body and body[1].strip(), f"Missing section: {label}")
    try:
        parse_brief(note)
    except ValueError as exc:
        raise SystemExit(f"Invalid handover brief / 交接摘要无效 · {exc}") from None
    for name in ["AGENTS.md", "docs/CODEX-START.md", "README.md", "README.zh-CN.md"]:
        text = (root / name).read_text(encoding="utf-8")
        require("management/README.md" in text and "management/BATCHES.md" in text, name)


if __name__ == "__main__":
    verify(ROOT)
    print("PASS handover structure and local links. Verify Git, CI and translation separately.")
