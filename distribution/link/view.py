"""Offline evidence from a five-run exercise. / 五场景联验离线记录。

python3 -B -m distribution.link.view report.json --sha256 PIN > report.html
Use the independently recorded bundle digest. / 使用独立保存的构建包清单摘要。
"""
import argparse
import json
from pathlib import Path
import sys

from ..triad.view import HASH, LIMIT, STYLE, read_report, unique


KEYS = {"schema", "mode", "bundle_sha256", "physical", "elapsed_ms", "revoked_exports_denied", "runs"}
RUN_KEYS = {"case", "trace", "result", "boots", "elapsed_ms"}
# Check the relay independently, including the distinction between denial and TLS failure.
# 独立核对中继记录，区分授权拒绝与 TLS 身份拒绝。
READY = ["edge> EDGE READY", "full> FULL READY"]
AUTH = READY + ["edge> EDGE AUTH", "full> FULL AUTH"]
TRACE = {
    "ok": AUTH + ["edge> EDGE UART", "edge> EDGE SENSOR READY",
                  "edge> EDGE RESULT 1 LUX 12", "full> FULL RESULT 1 LUX 12"],
    "bad": AUTH + ["edge> EDGE DENY", "full> FULL DENY"],
    "stale": READY + ["edge> EDGE PEER REJECT", "full> FULL TLS REJECT"],
}
CASES = (
    ("ok", "首次读取", "First read"),
    ("ok", "重新打开身份域", "Reopen domain"),
    ("bad", "越权写入", "Unauthorized write"),
    ("stale", "轮换前的 Full 身份", "Old Full identity"),
    ("ok", "轮换后的 Full 身份", "New Full identity"),
)


def duration(value):
    return type(value) is int and 0 < value < 2**31


def validate(raw, pin):
    if len(raw) > LIMIT or not HASH.fullmatch(pin):
        raise ValueError("invalid size or pin")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if (type(data) is not dict or data.keys() != KEYS or data["schema"] != "paos.link.v1"
            or data["mode"] != "exercise" or data["physical"] != "not_run"
            or data["bundle_sha256"] != pin or not duration(data["elapsed_ms"])
            or type(data["revoked_exports_denied"]) is not int or data["revoked_exports_denied"] != 2
            or type(data["runs"]) is not list or len(data["runs"]) != len(CASES)):
        raise ValueError("unexpected exercise")
    for run, (case, _, _) in zip(data["runs"], CASES):
        expected = dict(full=1, edge=1, micro=int(case == "ok"))
        if (type(run) is not dict or run.keys() != RUN_KEYS or run["case"] != case
                or run["trace"] != TRACE[case] or run["result"] != TRACE[case][-1].removeprefix("full> ")
                or run["boots"] != expected or any(type(n) is not int for n in run["boots"].values())
                or not duration(run["elapsed_ms"])):
            raise ValueError("unexpected link case")
    # Five individual timers and total are rounded to milliseconds.
    # 五次独立计时与总计时均四舍五入到毫秒。
    if sum(r["elapsed_ms"] for r in data["runs"]) > data["elapsed_ms"] + 3:
        raise ValueError("inconsistent duration")
    return data


def seconds(ms):
    return f"{ms // 1000}.{ms % 1000:03d} s"


def row(run, case):
    kind, zh, en = case
    micro = ("启动<small>Booted</small>" if kind == "ok"
             else '未启动<small>Stayed off</small>')
    return f"""<tr class="{kind}">
<td>{zh}<small>{en}</small></td><td><code>{run["result"]}</code></td>
<td>{micro}</td><td>{seconds(run["elapsed_ms"])}</td></tr>"""


def render(raw, pin):
    data = validate(raw, pin)
    runs = data["runs"]
    boots = {role: sum(r["boots"][role] for r in runs) for role in ("full", "edge", "micro")}
    rows = "".join(row(run, case) for run, case in zip(runs, CASES))
    return f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>PAOS · 隔离链路 / Isolated link</title>
<style>{STYLE}
.path{{display:grid;grid-template-columns:repeat(5,1fr);align-items:center;text-align:center}}
.path div{{padding:.85em .2em;border:2px solid #204e96;border-radius:9px}}
.path div:nth-child(3){{border-color:#006b6a}}.path div:last-child{{border-color:#68449c}}
.path span{{color:#204e96}}.path span:last-of-type{{color:#68449c}}
.path span:after{{content:"⟷";display:block;font-size:1.5em;line-height:1}}
.bad td,.stale td{{background:#fff2dd;color:#743f00}}
td code{{margin:0}}th,td{{vertical-align:middle}}th:last-child{{width:17%}}
@media(max-width:600px){{.path{{grid-template-columns:1fr;gap:.3em}}
.path span:after{{content:"↕"}}.path div{{padding:.45em}}.path small{{display:inline;margin-left:.5em}}}}
@media print{{main{{font-size:9pt}}.metrics{{margin:1em 0}}h1{{font-size:18pt}}}}
</style>
<main>
<header>PAOS　/　LINK　·　QEMU <b>记录匹配　MATCH</b></header>
<h1>三次读取成功，两次拒绝均未启动 Micro</h1>
<p lang="en">Three reads returned 12 lx. Both rejected requests left Micro off.</p>
<section class="metrics">
<div>场景 · Cases<strong>{len(runs)}</strong></div>
<div>启动 · Boots<strong>{sum(boots.values())}</strong></div>
<div>模拟读数 · Simulated<strong>12 lx</strong></div>
<div>总计 · Elapsed<strong>{seconds(data["elapsed_ms"])}</strong></div>
</section>
<h2>仿真链路 · Emulated path</h2>
<section class="path">
<div><b>Full</b><small>x86-64 · {boots["full"]} boots</small></div>
<span>TCP + mTLS<small>双向认证 · Mutual TLS</small></span>
<div><b>Edge</b><small>AArch64 · {boots["edge"]} boots</small></div>
<span>UART<small>可信串口 · Trusted</small></span>
<div><b>Micro</b><small>Cortex-M3 · {boots["micro"]} boots</small></div>
</section>
<p>Edge 通过授权检查后才打开串口。Micro 没有 TLS 身份。</p>
<p lang="en">Edge opens the serial port only after granting access. Micro has no TLS identity.</p>
<h2>按实验顺序 · Exercise sequence</h2>
<table><tr><th>场景<small>Case</small></th><th>终态<small>Full result</small></th>
<th>Micro<small>启动 · Boot</small></th><th>用时<small>Elapsed</small></th></tr>{rows}</table>
<p>吊销后，Full 与 Edge 的凭据导出均被拒绝。</p>
<p lang="en">After revocation, both credential exports were denied.</p>
<h2>构建包清单 · Bundle manifest SHA-256</h2><code>{pin}</code>
<footer>
<p>离线核对记录和摘要。场景名按预定顺序标注，三次成功读取的状态相同。报告来源和身份变更需独立核实。</p>
<p lang="en">Offline transcript and digest check. Labels follow the planned order. The three successful traces are identical. Verify origin and identity changes separately.</p>
<p>PC、树莓派 3B 和 ESP32-S3 台架单独验证。本次未启动实机、读取真实传感器或调用线上模型。</p>
<p lang="en">PC, Pi 3B and ESP32-S3 bench checks are separate. No physical boot, real sensor or online inference in this lab.</p>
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
        print("Invalid link report or pin / 链路记录或摘要无效", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(page.encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
