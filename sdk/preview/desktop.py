"""PAOS Full operator desktop / PAOS Full 图形操作台。

All authority and task state remain in the shared controller and guest.
授权与任务状态由共享控制器和来宾管理。
"""
from concurrent.futures import ThreadPoolExecutor
import json
import re
if __package__:
    from .live import split
else:
    from live import split


def quoted(value):
    if not value or any(c in value for c in '"\r\n\0'):
        raise ValueError("Invalid field / 字段无效")
    return '"' + value + '"'


def install(path, pin):
    if not re.fullmatch("[a-f0-9]{64}", pin):
        raise ValueError("Verify the SHA-256 / 请核对摘要")
    return "install " + quoted(path) + " " + pin


def operation(line):
    args = split(line)
    if any(c in line for c in "\r\n\0") or not args or args[0] == "quit":
        raise ValueError("Close this window to exit / 请关闭窗口退出")
    return args[0]


def command(line):
    operation(line)
    return line


class Desktop:
    def __init__(self, root, controller):
        import tkinter as tk
        from tkinter import ttk
        from tkinter.scrolledtext import ScrolledText

        self.root, self.controller = root, controller
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="paos-desktop")
        self.pending = None
        self.closing = False
        root.title("PAOS   /   Full     ·     Operator desktop   操作台")
        root.geometry("1080x740")
        root.minsize(880, 660)
        root.protocol("WM_DELETE_WINDOW", self.close)
        night, panel, ink, mint = "#101b2c", "#192a40", "#eff5fa", "#69e3bf"
        root.configure(bg=night)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("Treeview", rowheight=26, background=panel, fieldbackground=panel,
                        foreground=ink, borderwidth=0)
        style.configure("Treeview.Heading", background="#29415c", foreground=ink)
        style.map("Treeview", background=[("selected", "#196b6c")])
        self.status = tk.StringVar(root, "Ready / 就绪")
        self.pin = tk.StringVar(root)

        def row(parent):
            bar = tk.Frame(parent, bg=night)
            bar.pack(fill="x", pady=4)
            return bar

        def title(bar, text):
            tk.Label(bar, text=text, fg=mint, bg=night, anchor="w",
                     font=("Segoe UI", 11, "bold")).pack(side="left", padx=(0, 9))

        def field(bar, width=20, value="", expand=False):
            widget = tk.Entry(bar, width=width, bg=panel, fg=ink, relief="flat",
                              insertbackground=mint, font=("Segoe UI", 10))
            widget.insert(0, value)
            widget.pack(side="left", fill="x", expand=expand, padx=(0, 6), ipady=6)
            return widget

        def button(bar, text, action, primary=False):
            tk.Button(bar, text=text, command=lambda: self.submit(action), relief="flat",
                      padx=9, pady=4, bg=mint if primary else "#29415c",
                      fg=night if primary else ink, cursor="hand2").pack(side="left", padx=3)

        def table(parent, columns, height):
            frame = tk.Frame(parent, bg=night)
            frame.pack(fill="both", expand=True)
            view = ttk.Treeview(frame, columns=[c[0] for c in columns],
                                show="headings", selectmode="browse", height=height)
            for key, label, width in columns:
                view.heading(key, text=label)
                view.column(key, width=width, minwidth=40)
            scroll = ttk.Scrollbar(frame, command=view.yview)
            view.configure(yscrollcommand=scroll.set)
            scroll.pack(side="right", fill="y")
            view.pack(fill="both", expand=True)
            return view

        outer = tk.Frame(root, bg=night)
        outer.pack(fill="both", expand=True, padx=20, pady=12)
        bar = row(outer)
        title(bar, "PAOS    /    FULL     •     Task workspace   任务工作区")
        tk.Label(bar, textvariable=self.status, bg=night, fg=ink).pack(side="right")
        bar = row(outer)
        title(bar, "Goal  目标")
        self.goal = field(bar, expand=True)
        button(bar, "Plan  规划", lambda: "plan " + self.goal.get(), True)
        button(bar, "Next  执行一步", lambda: "next")
        button(bar, "Abort  中止", lambda: "abort")
        bar = row(outer)
        title(bar, "Tools  工具")
        button(bar, "Refresh  刷新", lambda: "tools")
        button(bar, "Logs  报告", lambda: "logs " + self.app())
        title(bar, "   Package  包")
        package = field(bar, 18, "examples/process.paos", True)
        title(bar, "SHA-256")
        digest = field(bar, 16, expand=True)
        button(bar, "Install  安装", lambda: install(package.get(), digest.get()))
        self.tools = table(outer, [("id", "App  应用", 240), ("tool", "Tool  工具", 200),
                                   ("cap", "Capability  能力", 160)], 4)
        self.pins = {}
        self.tools.bind("<<TreeviewSelect>>", self.show_pin)
        pin = field(row(outer), expand=True)
        pin.configure(textvariable=self.pin, state="readonly", readonlybackground=night)
        bar = row(outer)
        title(bar, "Scope  范围")
        self.scope = field(bar, 14, "-", True)
        for actor, label in (("owner", "用户"), ("ai", "AI")):
            button(bar, f"Grant 授权 {label} 300s", lambda a=actor: self.grant(a))
            button(bar, "Revoke  撤销 " + label, lambda a=actor: "revoke " + self.app() + " " + a)
        bar = row(outer)
        title(bar, "Tasks  任务")
        button(bar, "Refresh  刷新", lambda: "tasks")
        button(bar, "Cancel selected  取消选中任务", lambda: "cancel " + self.selected(self.tasks))
        self.tasks = table(outer, [("n", "#", 55), ("id", "App  应用", 230),
                                   ("actor", "Actor  主体", 90), ("status", "Status  状态", 130)], 3)
        title(row(outer), "Plan and replies   计划与回执")
        self.output = ScrolledText(outer, height=6, bg=panel, fg=ink, borderwidth=0,
                                   wrap="word", state="disabled", padx=8, pady=5)
        self.output.pack(fill="both", expand=True)
        bar = row(outer)
        title(bar, "CLI  命令")
        line = field(bar, expand=True)
        line.bind("<Return>", lambda _: self.submit(line.get))
        button(bar, "Send  发送", line.get, True)
        self.submit(lambda: "tools")

    @staticmethod
    def selected(view):
        if not view.selection():
            raise ValueError("Select a row / 请先选中一行")
        return view.selection()[0]

    def app(self):
        return self.selected(self.tools)

    def show_pin(self, _):
        selection = self.tools.selection()
        self.pin.set("SHA-256   " + self.pins[selection[0]] if selection else "")

    def grant(self, actor):
        return "grant " + self.app() + " " + actor + " " + quoted(self.scope.get()) + " 300"

    def submit(self, action):
        if self.closing:
            return
        if self.pending:
            self.status.set("Busy, not sent / 忙碌，未发送")
            return
        try:
            line = action()
            op = operation(line)
        except ValueError as exc:
            self.status.set(str(exc))
            return
        self.status.set("Working / 处理中")
        self.pending = self.pool.submit(self.controller.execute, line)
        self.root.after(40, self.finish, op)

    def finish(self, op):
        if not self.pending.done():
            self.root.after(40, self.finish, op)
            return
        future, self.pending = self.pending, None
        if self.closing:
            self.close()
            return
        try:
            reply = future.result()
        except Exception:
            reply = {"ok": False, "error": "Check session before retrying / 重试前请检查会话"}
        if op in ("install", "update", "rollback", "uninstall", "tools"):
            self.tools.delete(*self.tools.get_children())
            self.pins.clear()
            self.pin.set("")
        if reply["ok"]:
            if op in ("tools", "tasks"):
                table = self.tools if op == "tools" else self.tasks
                table.delete(*table.get_children())
                for item in reply["data"]:
                    key = str(item["id" if op == "tools" else "n"])
                    if op == "tools":
                        self.pins[key] = item["pin"]
                    table.insert("", "end", iid=key, values=[item[k] for k in table["columns"]])
        self.status.set("Ready / 就绪" if reply["ok"] else "Failed / 未完成")
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.insert("end", json.dumps(reply, ensure_ascii=False, indent=2)[:65536])
        self.output.configure(state="disabled")
        if reply["ok"] and op in ("install", "update", "rollback", "uninstall"):
            self.submit(lambda: "tools")

    def close(self):
        self.closing = True
        if self.pending:
            self.status.set("Closing after reply / 等待回执后关闭")
            return
        self.pool.shutdown()
        self.root.destroy()


def launch(controller):
    import tkinter as tk
    root = tk.Tk()
    app = Desktop(root, controller)
    try:
        root.mainloop()
    finally:
        app.pool.shutdown()
