#!/usr/bin/env python3
"""Packaging checks only / 仅双语归档检查，非运行时测试。"""
import json
import re
from pathlib import Path
root = Path(__file__).resolve().parents[1]
source = json.loads((root/'spec/tests/acceptance.json').read_text(encoding="utf-8"))
translation = json.loads((root/'localization/acceptance.zh-CN.json').read_text(encoding="utf-8"))
assert source['version'] == translation['version'] == '0.5'
assert translation['canonical'] == 'spec/tests/acceptance.json'
assert translation['status'] == 'translation_only_not_run'
canonical = source['cases']
localized = translation['cases']
assert [x['id'] for x in canonical] == [x['id'] for x in localized]
assert len(canonical) == 118
assert all(x['status']=='not_run' for x in canonical+localized)
for x in localized:
    assert all(re.search(r'[\u4e00-\u9fff]', x[k]) for k in ('setup_zh','action_zh','expected_zh')), x['id']
md = (root/'localization/acceptance.zh-CN.md').read_text(encoding="utf-8")
assert md.startswith(f'# PAOS v0.5 · {len(canonical)} ')
blocks = re.split(r'^## ', md, flags=re.M)[1:]
assert len(blocks) == len(canonical)
fields = [('setup','Setup / 前提'), ('action','Action / 操作'), ('expected','Expected / 预期')]
for en, zh, block in zip(canonical, localized, blocks):
    lines = block.splitlines()
    assert lines[0] == f"{en['id']} · {en['area']}", en['id']
    assert lines[1] == f"REQ: {', '.join(en['requirements'])} · Status / 状态: `not_run`", en['id']
    for field, label in fields:
        expected = f"| {label} | {en[field]} | {zh[field+'_zh']} |"
        assert [line for line in lines if line.startswith(f'| {label} |')] == [expected], (en['id'],field)
paired = {'README.md':'README.zh-CN.md'}
for f in ('AGENTS.md','CHANGELOG.md','README.md','PAOS-Architecture-v0.3-en.md','PAOS-Architecture-v0.4-en.md','PAOS-Architecture-v0.5-en.md'):
    paired['spec/en/'+f]='spec/zh/'+f.replace('-en.md','-zh.md')
for en,zh in paired.items():
    assert (root/en).is_file() and (root/zh).is_file(), (en,zh)
    assert re.search(r'[\u4e00-\u9fff]',(root/zh).read_text(encoding="utf-8")), zh
excluded=set(paired)|set(paired.values())
local_dirs = {'.git', '.paos', '.venv', 'target'}
typescript_dependencies = root / "adapters/typescript/node_modules"
mds = [
    p for p in root.rglob('*.md')
    if p.relative_to(root).parts[0] not in local_dirs
    and not p.is_relative_to(typescript_dependencies)
    and p.relative_to(root).as_posix() not in excluded
]
for p in mds:
    assert re.search(r'[\u4e00-\u9fff]',p.read_text(encoding="utf-8")), p
    assert re.search(r'[A-Za-z]{3,}',p.read_text(encoding="utf-8")), p
for p in (root/'.github/ISSUE_TEMPLATE').glob('*.yml'):
    assert re.search(r'[\u4e00-\u9fff]',p.read_text(encoding="utf-8")),p
for f in ['BILINGUAL-INDEX.md','localization/MACHINE-REFERENCE.md','localization/CODE-GUIDE.md','licenses/README.md','NOTICE','VALIDATION.txt']:
    assert (root/f).is_file(),f
print(f'PASS / 通过: {len(paired)} paired document sets / 双语文档对; {len(mds)} bilingual Markdown files / 双语说明文件; {len(canonical)} matched CTS translations / 验收译文. Status unchanged: not_run / 未运行。')
print('Localization structure only; not a translation-certification, Rust build, or full CTS. / 仅本地化结构校验；非翻译认证、Rust 编译或完整 CTS。')
