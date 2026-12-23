"""Export only reviewed public files. / 仅导出已审查的公开文件。"""
from pathlib import Path
import shutil
import sys

base = Path(__file__).resolve().parent
out = Path(sys.argv[1])
out.mkdir(mode=0o700)
for name in ("index.html", "zh.html", "style.css", "paos-qemu.mp4", "zh-CN.vtt", "en.vtt"):
    shutil.copyfile(base / name, out / name)
for source in ("brand/paos.png", "paos-unified.png"):
    shutil.copyfile(base.parent / "assets" / source, out / Path(source).name)
(out / ".nojekyll").touch()
