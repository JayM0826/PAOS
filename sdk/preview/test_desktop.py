"""Desktop controller tests / 图形控制器测试。"""
from pathlib import Path
import sys
from threading import Event, get_ident
from time import monotonic, sleep
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import desktop
    import live
finally:
    sys.path.pop(0)


class TestDesktop(unittest.TestCase):
    def test_commands(self):
        for value in ["quit", " 'quit' ", 'q"uit"', "", "tools\nquit", "tools\0"]:
            with self.assertRaises(ValueError):
                desktop.command(value)
        path = "pending apps/foo's.paos"
        pin = "a" * 64
        self.assertEqual(live.split(desktop.install(path, pin)), ["install", path, pin])
        self.assertEqual(desktop.command("plan 查看资源"), "plan 查看资源")
        for bad in ["", "H" * 64, pin + "0"]:
            with self.assertRaises(ValueError):
                desktop.install(path, bad)
        with self.assertRaises(ValueError):
            desktop.install('x" extra', pin)

    def test_quoted_operation(self):
        for verb in ("install", "update", "rollback", "uninstall", "tools"):
            line = f'"{verb}" value'
            self.assertEqual(desktop.operation(line), live.split(line)[0])

    def test_hidden_window(self):
        try:
            import tkinter as tk
        except ImportError:
            self.skipTest("Tk is optional")
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Requires a display")
        root.withdraw()
        messages = []
        workers = set()
        release = Event()

        class Controller:
            def execute(self, line):
                messages.append(line)
                workers.add(get_ident())
                release.wait(3)
                if line == "tools":
                    data = [dict(id="org.example.monitor", tool="system.snapshot",
                                 cap="resources.read", pin="b" * 64)]
                elif line == "tasks":
                    data = [dict(n=7, id="org.example.monitor", status="running", actor="ai")]
                else:
                    return {"ok": False, "error": "denied"}
                return {"ok": True, "data": data}

        app = desktop.Desktop(root, Controller())

        def drain():
            limit = monotonic() + 4
            while app.pending and monotonic() < limit:
                root.update()
                sleep(.005)
            self.assertIsNone(app.pending)

        try:
            root.update()
            app.submit(lambda: "next")
            release.set()
            drain()
            app.tools.selection_set("org.example.monitor")
            root.update()
            self.assertIn("b" * 64, app.pin.get())
            self.assertEqual(live.split(app.grant("ai")), ["grant", "org.example.monitor", "ai", "-", "300"])
            app.submit(lambda: "tasks")
            drain()
            self.assertEqual(app.tasks.get_children(), ("7",))
            app.submit(lambda: "next")
            drain()
            self.assertIn("denied", app.output.get("1.0", "end"))
            self.assertEqual(messages, ["tools", "tasks", "next"])
            app.submit(lambda: 'up"date" invalid')
            drain()
            self.assertFalse(app.tools.get_children())
            self.assertFalse(app.pins)
            self.assertFalse(app.pin.get())
            self.assertEqual(len(workers), 1)
            self.assertNotIn(get_ident(), workers)
        finally:
            release.set()
            app.pool.shutdown()
            root.destroy()


if __name__ == "__main__":
    unittest.main()
