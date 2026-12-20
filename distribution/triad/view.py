"""Read one offline QEMU receipt and emit UTF-8 HTML. / 离线读取一份联验回执并输出 UTF-8 网页。

python3 -B -m distribution.triad.view report.json --sha256 DIGEST >report.html
Use a separately recorded manifest SHA-256. / 使用单独保存的构建清单摘要。
This validates report structure and order, not its origin. For the files use
distribution.triad verify. / 仅核对回执结构和顺序，来源与构建文件需另验。
"""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys


LIMIT = 16 * 1024
HASH = re.compile(r"[0-9a-f]{64}")
FILES = ("full.img", "Image", "edge.cpio.gz", "micro.elf")
BOOTS = {"full": 3, "edge": 2, "micro": 2}
KEYS = {"schema", "manifest_sha256", "sha256", "boots", "trace", "offline", "result", "elapsed_ms"}

# Independent UART v1 transcript, including all three separate refusal boots.
# 独立列出串口 v1 的完整记录，含三次独立拒绝测试。
TRACE = """full> FULL READY
full< START 2
full> DENY
full exited 0
edge> EDGE READY
edge< FETCH 1
edge> DENY
micro> MICRO READY lux.read lamp.set
micro< SET 1 ON
micro> DENY
edge> EDGE READY
micro> MICRO READY lux.read lamp.set
full> FULL READY
full< START
full> DELEGATE 1 30
edge< DELEGATE 1 30
edge> ACCEPT 1
full< ACCEPT 1
full> FULL OFFLINE
full exited 0
edge> POLL 1
micro< POLL 1
micro> LUX 1 12
edge< LUX 1 12
edge> SET 1 ON
micro< SET 1 ON
micro> ACK 1 ON
edge< ACK 1 ON
edge> STORED 1
full> FULL READY
full< RESUME
full> FETCH 1
edge< FETCH 1
edge> RESULT 1 12 ON
full< RESULT 1 12 ON
full> FULL DONE 1 12 ON
full exited 0""".splitlines()


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def validate(raw, pin):
    """Reject missing, extra, reordered or loosely typed fields. / 严格检查字段、顺序及类型。"""
    if len(raw) > LIMIT or not HASH.fullmatch(pin):
        raise ValueError("bad size or pin")
    r = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if (type(r) is not dict or r.keys() != KEYS or r["schema"] != "paos.triad.v1"
            or r["manifest_sha256"] != pin or r["trace"] != TRACE
            or r["result"] != "FULL DONE 1 12 ON" or r["offline"] is not True
            or type(r["elapsed_ms"]) is not int or not 0 < r["elapsed_ms"] < 2**31
            or r["boots"] != BOOTS or any(type(n) is not int for n in r["boots"].values())):
        raise ValueError("unexpected report")
    hashes = r["sha256"]
    if (type(hashes) is not dict or hashes.keys() != set(FILES)
            or any(type(h) is not str or not HASH.fullmatch(h) for h in hashes.values())
            or len({pin, *hashes.values()}) != len(FILES) + 1):
        raise ValueError("unexpected digests")
    return r


def read_report(path):
    if path.drive.startswith("\\\\") or path.absolute() != path.resolve(strict=True):
        raise ValueError("expected local file")
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= LIMIT:
        raise ValueError("expected small report")
    flags = getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with open(path, "rb", opener=lambda name, mode: os.open(name, mode | flags)) as source:
        if not os.path.samestat(info, os.fstat(source.fileno())):
            raise ValueError("report replaced")
        data = source.read(LIMIT + 1)
    if len(data) != info.st_size:
        raise ValueError("report changed")
    return data


STYLE = """
*{box-sizing:border-box}
body{margin:0;background:#f0f4f8;color:#162b44;font:15px/1.5 system-ui,"Microsoft YaHei",sans-serif}
main{max-width:1000px;margin:3vw auto;padding:4%;background:white;border-radius:20px}
header,.metrics{display:flex;align-items:center;gap:1em;flex-wrap:wrap}
header{font-weight:700;letter-spacing:.1em;padding-bottom:1em;border-bottom:1px solid #d6dfe8}
header b{color:#007057;margin-left:auto;background:#e1faf0;padding:.4em .85em;border-radius:2em}
h1{margin:1em 0 .15em;font-size:clamp(22px,3vw,34px);letter-spacing:-.03em}
p{margin:.5em 0;color:#475a70}
.metrics{margin:1.6em 0}
.metrics div{flex:1;min-width:8em;border-left:3px solid #147aa0;padding-left:1em}
strong{display:block;font-size:1.7em;letter-spacing:-.03em}
table{border-spacing:5px;width:100%;table-layout:fixed;margin:0 -5px}
th,td{text-align:left;padding:.8em;border-radius:6px;vertical-align:top}
th{color:white;background:#204e96;font-size:1.15em}
th:nth-child(2){background:#006b6a}th:last-child{background:#68449c}
td{background:#f2f6fa}
.off{border:1px dashed #9faec0;color:#475a70;background:white}
small{display:block;font-size:.85em;font-weight:400}
code{font:13px/1.55 ui-monospace,Consolas,monospace;overflow-wrap:anywhere}
td code{display:block;margin-top:.5em}
h2{font-size:1em;margin:1.6em 0 .5em}
.hashes{display:grid;grid-template-columns:8em 1fr;gap:.3em 1em}
footer{margin-top:1.5em;border-top:1px solid #d6dfe8;font-size:.84em}
@media(max-width:600px){main{padding:4vw}body{font-size:13px}table{border-spacing:3px}
th,td{padding:.55em;overflow-wrap:anywhere}code{font-size:11px}.hashes{grid-template-columns:1fr}}
@page{size:A4;margin:14mm}
@media print{main{padding:0;margin:0}body{background:white;font-size:10pt}
th,td,header b{color:#162b44;background:white;border:1px solid #8899ad}
code{font-size:9pt}tr,.hashes,footer{break-inside:avoid}}
"""


def render(raw, pin):
    # Only bounded integers, validated hex and exact fixed tokens enter HTML.
    # 只有限界整数、已验证的十六进制和固定字面值进入网页。
    report = validate(raw, pin)
    ms, boots, hashes = report["elapsed_ms"], report["boots"], report["sha256"]
    lux, lamp = report["result"].split()[-2:]
    rows = "".join(f"<code>{name}</code><code>{hashes[name]}</code>" for name in FILES)
    return f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>PAOS · 三规格联验回执 / Triad receipt</title>
<style>{STYLE}</style>
<main>
<header>PAOS　/　TRIAD　·　QEMU <b>回执匹配　MATCH</b></header>
<h1>Full 关机后，Edge 与 Micro 完成了照明任务</h1>
<p lang="en">Edge and Micro completed the lighting task while Full was offline.</p>
<section class="metrics">
<div>模拟读数 · Sample<strong>{lux} lx</strong></div>
<div>模拟灯 · Lamp<strong>{lamp}</strong></div>
<div>冷启动 · Boots<strong>{sum(boots.values())}</strong></div>
<div>总耗时 · Elapsed<strong>{ms // 1000}.{ms % 1000:03d} s</strong></div>
</section>
<table>
<thead><tr>
<th>Full<small>x86_64 · {boots["full"]} boots</small></th>
<th>Edge<small>ARM64 · {boots["edge"]} boots</small></th>
<th>Micro<small>Cortex-M3 · {boots["micro"]} boots</small></th>
</tr></thead>
<tbody>
<tr>
<td>拒绝越界请求<small>Invalid start rejected</small><code>START 2 → DENY</code></td>
<td>拒绝提前查询<small>Early fetch rejected</small><code>FETCH 1 → DENY</code></td>
<td>拒绝未采样开灯<small>Early action rejected</small><code>SET 1 ON → DENY</code></td>
</tr>
<tr>
<td>委托并关机<small>Delegate and exit</small><code>DELEGATE 1 30</code></td>
<td>接受任务<small>Accept task</small><code>ACCEPT 1</code></td>
<td>声明能力<small>Publish capabilities</small><code>lux.read lamp.set</code></td>
</tr>
<tr>
<td class="off">已退出<small>Offline</small><code>full exited 0</code></td>
<td>采样并核对阈值<small>Check threshold</small><code>{lux} lx &lt; 30 lx</code></td>
<td>返回光照读数<small>Return sample</small><code>LUX 1 {lux}</code></td>
</tr>
<tr>
<td class="off">保持关机<small>Still offline</small></td>
<td>确认后保留回执<small>Keep receipt in RAM</small><code>STORED 1</code></td>
<td>确认模拟开灯<small>Confirm simulated lamp</small><code>ACK 1 {lamp}</code></td>
</tr>
<tr>
<td>重启并取回结果<small>Reboot and fetch</small><code>{report["result"]}</code></td>
<td>返回保存的结果<small>Return receipt</small><code>RESULT 1 {lux} {lamp}</code></td>
<td>保持运行<small>Still running</small></td>
</tr>
</tbody></table>
<h2>清单与四项启动文件 · Reported SHA-256</h2>
<section class="hashes"><code>manifest.json</code><code>{pin}</code>{rows}</section>
<footer>
<p>已比对预期清单摘要和完整串口记录。文件摘要来自回执，未重新读取镜像或认证回执来源。限隔离仿真。</p>
<p lang="en">Expected manifest digest and UART sequence matched. File hashes are reported.
This offline view does not reread images or authenticate the report. Simulation only.</p>
</footer>
</main></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("report", type=Path)
    parser.add_argument("--sha256", required=True, help="Expected manifest SHA-256 / 预期清单摘要")
    args = parser.parse_args()
    try:
        page = render(read_report(args.report), args.sha256)
    except (OSError, ValueError, RecursionError, RuntimeError):
        print("Invalid Triad report or manifest digest / 回执或清单摘要无效", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(page.encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
