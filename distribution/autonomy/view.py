"""Offline renderer for the signed-delegation lab. / 签名委托实验的离线报告。

python3 -B -m distribution.autonomy.view report.json --sha256 DIGEST > report.html
Use the previously recorded base manifest digest. / 请用独立保管的基础清单摘要。
"""
import argparse
import json
from pathlib import Path
import sys

from ..triad.view import HASH, LIMIT, STYLE, read_report, unique


KEYS = {"schema", "base_sha256", "boots", "build_ms", "elapsed_ms", "trace", "result"}
BOOTS = {"full": 3, "edge": 8, "micro": 2}
# Independent, exact redacted transcript. The two SETs target separate simulated lamps.
# 独立列出完整脱敏记录，两次开灯指令分别发给不同的模拟灯。
TRACE = """edge> EDGE READY
full> FULL READY
full< START
full> DELEGATE
edge< DELEGATE altered
edge> DENY
edge< DELEGATE
edge> ACCEPT
full< ACCEPT
full> FULL OFFLINE
full exited 0
edge> POLL 1
edge killed
corrupt journal
edge> EDGE BLOCKED
expired delegation
edge> EDGE BLOCKED
lost acknowledgment branch
edge> EDGE RESUMED
micro> MICRO READY lux.read lamp.set
edge> POLL 1
micro< POLL 1
micro> LUX 1 12
edge< LUX 1 12
edge> SET 1 ON
micro< SET 1 ON
micro> ACK 1 ON
ACK withheld
edge killed
uncertain action
edge> EDGE BLOCKED
completion branch
edge> EDGE RESUMED
micro> MICRO READY lux.read lamp.set
edge> POLL 1
micro< POLL 1
micro> LUX 1 12
edge< LUX 1 12
edge> SET 1 ON
micro< SET 1 ON
micro> ACK 1 ON
edge< ACK 1 ON
edge> STORED 1
edge killed
edge> EDGE STORED
full> FULL READY
full< RESUME
full> FETCH
edge< FETCH
edge> RESULT
full< RESULT altered
full> DENY
full exited 0
edge> EDGE STORED
edge< DELEGATE
edge> DENY
full> FULL READY
full< RESUME
full> FETCH
edge< FETCH altered
edge> DENY
edge< FETCH
edge> RESULT
full< RESULT
full> FULL DONE 1 12 ON
full exited 0""".splitlines()


def validate(raw, pin):
    if len(raw) > LIMIT or not HASH.fullmatch(pin):
        raise ValueError("bad size or pin")
    report = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if (type(report) is not dict or report.keys() != KEYS
            or report["schema"] != "paos.autonomy.v1" or report["base_sha256"] != pin
            or report["trace"] != TRACE or report["result"] != "FULL DONE 1 12 ON"
            or report["boots"] != BOOTS or any(type(n) is not int for n in report["boots"].values())
            or any(type(report[key]) is not int or not 0 < report[key] < 2**31
                   for key in ("build_ms", "elapsed_ms"))):
        raise ValueError("unexpected report")
    return report


def seconds(ms):
    return f"{ms // 1000}.{ms % 1000:03d} s"


def render(raw, pin):
    # Only fixed labels, bounded integers and a validated hex digest reach the page.
    # 页面只插入固定标记、有界整数和校验后的十六进制摘要。
    report = validate(raw, pin)
    boots = report["boots"]
    return f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>PAOS · 委托与恢复 / Delegation and recovery</title>
<style>{STYLE}
.faults td:first-child{{width:32%;font-weight:600;background:#faf2de;color:#804600}}
.faults td:last-child{{background:#f8f8f9}}
.faults{{table-layout:auto}}
@media print{{main{{font-size:9pt}}.metrics{{margin:1em 0}}h1{{font-size:20pt}}}}</style>
<main>
<header>PAOS　/　AUTONOMY　·　QEMU <b>记录匹配　MATCH</b></header>
<h1>Edge 两次重启，Full 取回同一任务的回执</h1>
<p lang="en">On the successful path, Edge restarted twice before Full retrieved the receipt.</p>
<section class="metrics">
<div>各分支启动 · Boots<strong>{sum(boots.values())}</strong></div>
<div>事件 · Events<strong>{len(report["trace"])}</strong></div>
<div>组装 · Assembly<strong>{seconds(report["build_ms"])}</strong></div>
<div>联验 · Exercise<strong>{seconds(report["elapsed_ms"])}</strong></div>
</section>
<h2>正常路径 · Completion path</h2>
<table>
<tr>
<th>Full<small>x86-64 · {boots["full"]} boots</small></th>
<th>Edge<small>ARM64 · {boots["edge"]} boots</small></th>
<th>Micro<small>Cortex-M3 · {boots["micro"]} boots</small></th>
</tr>
<tr>
<td>委托并关机<small>Delegate and shut down</small></td>
<td>接受并保存，随后停机<small>Record acceptance, then stop</small></td>
<td class="off">尚未采样<small>No sample yet</small></td>
</tr>
<tr>
<td class="off">保持关机<small>Offline</small></td>
<td>恢复任务，保存确认后再次停机<small>Resume, store the ACK, then stop</small></td>
<td>模拟读数 12 lx，确认开灯<small>12 lx simulated · lamp ON</small></td>
</tr>
<tr>
<td>取回结果<small>Retrieve the result</small><code>{report["result"]}</code></td>
<td>重启后只返回保存的回执<small>Return the stored receipt</small></td>
<td class="off">未再次执行<small>No new action</small></td>
</tr>
</table>
<h2>隔离故障分支 · Independent fault branches</h2>
<p>各分支使用停机后的磁盘副本。丢失确认与正常完成分别使用一台模拟 Micro。</p>
<p lang="en">Each fault starts on a copy of a stopped disk. Lost ACK and completion use separate simulated lamps.</p>
<table class="faults">
<tr><td>日志损坏<small>Corrupt journal</small></td><td>阻断启动任务<small>Edge blocks the task</small></td></tr>
<tr><td>委托过期<small>Expired delegation</small></td><td>拒绝继续执行<small>Edge refuses to resume</small></td></tr>
<tr><td>确认丢失<small>Lost ACK</small></td><td>结果未决，重启后阻断重发<small>Outcome unknown, retry blocked on restart</small></td></tr>
<tr><td>回执被改写<small>Altered result</small></td><td>Full 拒绝该回执<small>Full rejects the result</small></td></tr>
</table>
<p>正常路径另行拒绝篡改的委托和查询，以及已完成委托的重放。</p>
<p lang="en">The main path also rejects altered grants and queries, and replay of the completed grant.</p>
<h2>基础清单 · Base manifest SHA-256</h2>
<code>{pin}</code>
<footer>
<p>仅比对脱敏记录与基础摘要。未认证报告来源、验证实机掉电或证明全局仅执行一次。</p>
<p lang="en">Offline transcript and digest check only. Report origin, physical power loss and global exactly-once execution remain unverified.</p>
</footer></main></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("report", type=Path)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    try:
        page = render(read_report(args.report), args.sha256)
    except (OSError, ValueError, RuntimeError, RecursionError):
        print("Invalid autonomy report or pin / 委托记录或摘要无效", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(page.encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
