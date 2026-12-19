"""Export a four-guest recording to one offline HTML file. / 单文件离线四机回放。"""
import argparse
from base64 import b64encode
import hashlib
from html import escape
from pathlib import Path

from . import four, machines


# The browser receives only fixed code, escaped text and inline PNG bytes.
# 浏览器只接收固定代码、转义文本及内嵌 PNG。
STYLE = """
*{box-sizing:border-box}
[hidden],html[lang=en] [lang=zh-CN],html[lang=zh-CN] [lang=en]{display:none!important}
:root{color-scheme:dark;--dark:#081321;--ink:#eff6ff;--muted:#afc3d9;--aqua:#64e9d0;--line:#293e55}
body{margin:0;background:var(--dark);color:var(--ink);font:16px/1.55 system-ui,"Microsoft YaHei",sans-serif}
main{width:min(1160px,94%);margin:auto;padding:22px 0 36px}
header,nav,.bar,.stat,footer{display:flex;align-items:center;justify-content:space-between;gap:12px}
header{margin-bottom:26px}
strong{letter-spacing:.12em;color:var(--aqua)}
small,footer,.bar,p{color:var(--muted)}
small{font-size:.84rem}
h1,h2,p,figure{margin:0}
h1{font-size:clamp(1.5rem,3vw,2.25rem);letter-spacing:-.03em;line-height:1.25}
h2{font-size:1.45rem;line-height:1.3;margin:.45rem 0}
button,summary{font:inherit;font-weight:600;color:inherit;cursor:pointer}
button{border:1px solid var(--line);border-radius:10px;background:#102338;padding:.44em .95em}
button:hover,summary:hover{color:var(--aqua)}
:focus-visible{outline:3px solid #ffc672;outline-offset:3px}
nav{gap:6px;margin:20px 0}
nav button{flex:1;padding:.65em .25em}
button[aria-pressed=true]{background:var(--aqua);color:#081e24;border-color:var(--aqua)}
code,kbd{font: .94em/1.5 Consolas,monospace;overflow-wrap:anywhere}
kbd{display:inline-block;border:1px solid currentColor;border-radius:5px;min-width:1.7em;margin-right:.5em}
#stage{display:grid;grid-template-columns:minmax(0,1.87fr) minmax(315px,1fr);gap:20px;align-items:start}
figure,aside,details{border:1px solid var(--line);background:#0f2033;border-radius:16px;overflow:hidden}
.bar{padding:10px 16px;font-size:.875rem}
.window{overflow:auto;background:#000}
img{display:block;width:100%;height:auto}
.zoom{grid-template-columns:100%!important}
.zoom img{width:auto;min-width:100%;max-width:none}
#end{background:#0b1a2b;padding:30px;text-align:center;display:grid;align-content:center;min-height:310px}
#end code{display:block;color:var(--aqua);margin-top:.45rem}
aside{padding:22px;overflow-wrap:anywhere}
aside p{font-size:.95rem;margin-bottom:1.25rem}
.stat{border-top:1px solid var(--line);padding:12px 0;font-size:.92rem}
.stat:last-child{padding-bottom:0}
.stat b{font-weight:550;color:var(--muted)}
.stat code{color:var(--aqua);text-align:right;white-space:pre-line}
details{margin-top:18px}
summary{padding:14px 20px}
details p{padding:0 20px 12px}
table{width:100%;text-align:left;border-collapse:collapse;font-size:.9rem}
td,th{padding:7px 14px;border-top:1px solid var(--line);overflow-wrap:anywhere}
th{color:var(--muted)}
tr.active{background:#15384a;color:#9df8e5}
footer{font-size:.84rem;flex-wrap:wrap;margin-top:18px}
@media(max-width:830px){
  #stage{grid-template-columns:minmax(0,1fr);gap:12px}
  header{margin-bottom:16px}aside{padding:16px}
  nav{margin:14px 0;font-size:.85rem}
  kbd{display:table;margin:0 auto .25em}
  td,th{padding:6px;font-size:.8rem}
  .bar{padding:8px 10px}
}
@media(max-width:480px){
  nav{font-size:.74rem;gap:3px}
  header small{display:block}
  #end{padding:10px}
}
"""
SCRIPT = """
const all = selector => Array.from(document.querySelectorAll(selector));
const id = name => document.getElementById(name);
const steps = all('nav button');
let current = 0;
function zoom(value) {
  id('stage').classList.toggle('zoom', value);
  id('zoom').setAttribute('aria-pressed', String(value));
  id('bigger').hidden = value;
  id('fit').hidden = !value;
}
function show(index) {
  current = Math.max(0, Math.min(index, steps.length - 1));
  steps.forEach((step, i) => step.setAttribute('aria-pressed', String(i === current)));
  all('[data-scene]').forEach(el => el.hidden = Number(el.dataset.scene) !== current);
  all('tbody tr').forEach(row => row.classList.toggle('active', Number(row.dataset.step) === current));
  id('zoom').hidden = current === 4;
  if (current === 4) zoom(false);
}
function toggleZoom() {
  if (current !== 4) zoom(!id('stage').classList.contains('zoom'));
}
steps.forEach((step, i) => step.addEventListener('click', () => show(i)));
id('zoom').addEventListener('click', toggleZoom);
id('language').addEventListener('click', () => {
  const page = document.documentElement;
  page.lang = page.lang === 'en' ? 'zh-CN' : 'en';
});
document.addEventListener('keydown', e => {
  if (e.ctrlKey || e.metaKey || e.altKey || e.isComposing) return;
  const key = e.key.toLowerCase();
  if (key === 'arrowleft' || key === 'arrowright') {
    e.preventDefault();
    show(current + (key === 'arrowleft' ? -1 : 1));
  } else if (key === 'home') {
    e.preventDefault();
    show(0);
  } else if (['s','x','r','q'].includes(key)) show('sxrq'.indexOf(key) + 1);
  else if (key === 'z' && !e.repeat) toggleZoom();
  else if (key === 'escape') zoom(false);
});
show(0);
"""


def bi(en, zh):
    return f'<span lang="en">{escape(en)}</span><span lang="zh-CN">{escape(zh)}</span>'


def digest(text):
    return b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii")


def stat(label, value):
    return f'<div class="stat"><b>{label}</b><code>{escape(str(value))}</code></div>'


def panels(data, receipt):
    out = data["outcome"]
    stages = (
        ("Ready", "就绪", "Three Linux guests are ready. The ARM indicator joins after the panel exits.",
         "三台 Linux 来宾已就绪。面板退出后，ARM 指示器将加入。"),
        ("Report requested", "已请求报告", "Desktop requests one memory report. The panel shows the pending task.",
         "桌面发出一次内存报告请求。面板显示任务正在等待。"),
        ("Panel closed", "面板已关闭", "The screen clears. Server flags LOW if less than 20% of Edge memory "
         "is available. Micro confirms only the status. Desktop stores the result.",
         "画面已清空。Edge 可用内存低于 20% 时，Server 判定为 LOW。Micro 仅确认状态，随后桌面保存结果。"),
        ("Result restored", "已恢复结果", "A new panel reads the stored result from the same controller. No second sample is requested.",
         "新面板从原控制进程读取已保存的结果，没有再次采样。"),
        ("Run ended", "运行结束", "Micro has already replied and stopped. Q closes Desktop after Edge and Server say goodbye.",
         "Micro 已回复并停止。Edge 和 Server 告别后，Q 关闭桌面。"),
    )
    pids = [out["initial_panel_pid"], out["initial_panel_pid"], None, out["restored_panel_pid"], None]
    for i, (en, zh, description, translation) in enumerate(stages):
        metrics = stat(bi("Controller PID", "控制进程 PID"), out["desktop_pid"] if i < 4 else "—")
        metrics += stat(bi("Panel PID", "面板 PID"), pids[i] or "—")
        metrics += stat(bi("Edge · available / total", "Edge · 可用 / 总量"),
                        f'{out["available_kib"]} / {out["total_kib"]} KiB' if i >= 2 else "—")
        metrics += stat("Server", out["pressure"] if i >= 2 else "—")
        metrics += stat(bi("Micro receipt", "Micro 回执"), receipt["ack"] if i >= 2 else "—")
        yield (f'<section data-scene="{i}"{" hidden" if i else ""}><strong>0{i+1} / 05</strong>'
               f'<h2>{bi(en, zh)}</h2><p>{bi(description, translation)}</p>{metrics}</section>')


def transcript(events):
    step = 0
    for index, (node, op, value) in enumerate(events, 1):
        if op == "key":
            step += 1
        yield (f'<tr data-step="{step}"><td>{index:02}</td><td>{escape(node)}</td>'
               f'<td>{escape(op)}</td><td><code>{escape(value)}</code></td></tr>')


def render(data, receipt, pngs):
    """Use the verified in-memory snapshot. / 仅使用已核验的内存快照。"""
    buttons = []
    for i, (key, en, zh) in enumerate((("Home", "Ready", "就绪"), ("S", "Submit", "请求"),
                                       ("X", "Detach", "退出"), ("R", "Restore", "恢复"),
                                       ("Q", "Stop", "关机"))):
        buttons.append(f'<button aria-pressed="{str(i == 0).lower()}"><kbd>{key}</kbd>{bi(en, zh)}</button>')
    frames = []
    for i, name in enumerate(("ready", "pending", "detached", "restored")):
        encoded = b64encode(pngs[name + ".png"]).decode("ascii")
        frames.append(f'<img data-scene="{i}"{" hidden" if i else ""} alt="Desktop · {name}" '
                      f'src="data:image/png;base64,{encoded}">')
    events = data["transcript"]
    shutdown = "".join(f'<code>{escape(role)} · {escape(value)}</code>'
                       for role, op, value in events if op == "shutdown")
    size = " × ".join(escape(str(n)) for n in data["resolution"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:;
 style-src 'sha256-{digest(STYLE)}'; script-src 'sha256-{digest(SCRIPT)}'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>PAOS · Constellation · 四机回放</title><style>{STYLE}</style></head>
<body><main>
<header><div><strong>PAOS · CONSTELLATION</strong> <small>{bi("Offline replay", "离线回放")}</small></div>
<button id="language">{bi("中文", "English")}</button></header>
<h1>{bi("One memory report across four guests", "四台来宾协作完成一份内存报告")}</h1>
<p>{bi("3 × Linux x86_64 and 1 × Cortex-M3 · QEMU with networking disabled",
       "3 台 Linux x86_64 与 1 台 Cortex-M3 · QEMU 网络已禁用")}</p>
<nav>{''.join(buttons)}</nav>
<div id="stage"><figure>
<div class="bar"><span>Desktop · {size}</span>
<button id="zoom" aria-pressed="false"><span id="bigger">{bi("Zoom", "放大")}</span>
<span id="fit" hidden>{bi("Fit", "适应")}</span> · Z</button></div>
<div class="window">{''.join(frames)}
<div id="end" data-scene="4" hidden><strong>{bi("Shutdown log", "关机记录")}</strong>{shutdown}
<small>{bi("No screenshot was taken at Q.", "Q 步骤未截屏。")}</small></div></div>
<figcaption class="bar">{bi("← → Step through the recording or use S, X, R, Q.",
                            "用 ← → 逐步回放，或按 S、X、R、Q 跳转。")}</figcaption></figure>
<aside aria-live="polite" aria-atomic="true">{''.join(panels(data, receipt))}</aside></div>
<details><summary>{bi("Exchange log", "交互记录")} · {len(events)}</summary>
<p>{bi("tx and rx are host sends and receives. The highlighted rows belong to this step.",
       "tx 和 rx 表示宿主发送与接收。高亮行属于当前步骤。")}</p>
<table><thead><tr><th>#</th><th>{bi("Guest", "来宾")}</th><th>{bi("Event", "事件")}</th>
<th>{bi("Value", "内容")}</th></tr></thead><tbody>{''.join(transcript(events))}</tbody></table></details>
<footer>{bi("Offline consistency check only. No physical hardware test or proof of origin.",
            "仅核对离线记录的一致性。未验证实机或记录来源。")}</footer>
<noscript>Enable JavaScript for step controls. / 启用 JavaScript 后可切换步骤。</noscript>
</main><script>{SCRIPT}</script></body></html>
"""


def write(images, elf, evidence, output):
    """Create a new file outside the evidence and images. / 在输入目录外新建文件。"""
    machines.require(output.is_absolute() and output.suffix.lower() == ".html"
                     and ":" not in output.name and not output.is_reserved()
                     and not output.is_relative_to(images) and not output.is_relative_to(evidence),
                     "expected a separate absolute HTML path")
    machines.local(output.parent, directory=True)
    snapshot = four.run(images, elf, evidence, offline=True)
    page = render(*snapshot).encode("utf-8")
    with output.open("xb") as stream:
        stream.write(page)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ("images", "elf", "evidence", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        write(args.images, args.elf, args.evidence, args.output)
    except Exception as error:
        raise SystemExit("FAIL offline replay " + type(error).__name__) from None
    print("PASS offline replay exported")


if __name__ == "__main__":
    main()
