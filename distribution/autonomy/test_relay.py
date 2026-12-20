"""Private process fixtures, no physical I/O. / 私有进程夹具，不接实物。"""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, TemporaryFile
import unittest
from unittest.mock import patch

from . import relay

# Give the process only its UART pipes and (Edge only) a private state descriptor.
# 进程仅获得串口管道，另向 Edge 交付私有磁盘描述符。
PEER = r"""
import os,sys
role,mode=sys.argv[1:3]
token="do-not-record" + "a"*420
def send(op):
    print(op, token)
def expect(value):
    if input()!=value: raise SystemExit(3)
def invalid(op):
    expect(op+" "+token[:-1]+"0")
    print("DENY")
if role=="full":
    print("FULL READY")
    request=input()
    if request=="START":
        if mode=="extra":
            print("DELEGATE " + "q"*600)
        send("DELEGATE")
        expect("ACCEPT "+token)
        print("FULL OFFLINE")
        if mode=="reset": raise SystemExit()
    elif request=="RESUME":
        send("FETCH")
        if input()=="RESULT "+token or mode=="bad-result":
            print("FULL DONE 1 12 ON")
        else:
            print("DENY")
    print("reboot: Power down\r")
elif role=="micro":
    print("MICRO READY lux.read lamp.set")
    expect("POLL 1")
    print("LUX 1 12")
    expect("SET 1 ON")
    print("ACK 1 ON")
    input()
elif role=="edge":
    disk=int(sys.argv[3])
    phase=os.pread(disk,1,0)
    if sys.argv[4]=="expired" or phase not in (b"E",b"A",b"D"):
        print("EDGE BLOCKED")
        if phase==b"F" and mode=="reissue": print("SET 1 ON")
        if phase==b"@" and mode=="corrupt": print("POLL 1")
    elif phase==b"E":
        print("EDGE READY")
        invalid("DELEGATE")
        expect("DELEGATE "+token)
        if mode!="lost": os.pwrite(disk,b"A",0)
        send("ACCEPT")
        print("POLL 1")
    elif phase==b"A":
        print("EDGE RESUMED")
        print("POLL 1")
        expect("LUX 1 12")
        os.pwrite(disk,b"F",0)
        print("SET 1 ON")
        expect("ACK 1 ON")
        if mode!="forgot": os.pwrite(disk,b"D",0)
        print("STORED 1")
    elif phase==b"D":
        print("EDGE STORED")
        frame=input()
        if frame=="DELEGATE "+token:
            print("ACCEPT" if mode=="replay" else "DENY")
            invalid("FETCH")
            frame=input()
        if frame!="FETCH "+token: raise SystemExit(4)
        send("RESULT")
    input()
"""


@unittest.skipUnless(sys.platform == "linux", "Linux serial pipes and anonymous files")
class RelayTests(unittest.TestCase):
    def setUp(self):
        self.procs = []

    def tearDown(self):
        for proc in self.procs:
            self.assertIsNotNone(proc.poll())
            self.assertTrue(proc.stdin.closed and proc.stdout.closed)

    def exercise(self, mode="ok"):
        def launch(stack, role, images, disk=None, expired=False):
            args = [sys.executable, "-I", "-u", "-c", PEER, role, mode, str(disk),
                    "expired" if expired else "valid"]
            proc = subprocess.Popen(args, pass_fds=() if disk is None else (disk,),
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, bufsize=0)
            self.procs.append(proc)
            return proc

        def edge(images, disk, expired):
            return launch(None, "edge", images, disk, expired)

        with patch.object(relay.run, "launch", launch), patch.object(relay, "edge_guest", edge):
            with TemporaryFile() as source:
                source.truncate(relay.run.MIB)
                os.pwrite(source.fileno(), b"E", 0)
                try:
                    return relay.exercise({}, source.fileno())
                finally:
                    self.assertEqual(os.pread(source.fileno(), 1, 0), b"E")

    def test_restarts(self):
        report = self.exercise()
        self.assertNotIn("do-not-record", json.dumps(report))
        self.assertEqual(report["boots"], {"full": 3, "edge": 8, "micro": 2})
        self.assertEqual(report["result"], "FULL DONE 1 12 ON")
        trace = report["trace"]
        self.assertEqual(trace.count("edge killed"), 3)
        self.assertEqual(trace.count("edge> EDGE BLOCKED"), 3)
        self.assertEqual(trace.count("edge> EDGE STORED"), 2)
        self.assertEqual(trace.count("edge> EDGE RESUMED"), 2)
        self.assertEqual(trace.count("full exited 0"), 3)
        self.assertLess(trace.index("full exited 0"), trace.index("micro< POLL 1"))
        self.assertLess(trace.index("ACK withheld"), trace.index("uncertain action"))
        self.assertEqual(trace.count("micro< SET 1 ON"), 2)
        self.assertEqual(trace.count("edge< ACK 1 ON"), 1)

    def test_safety_failures(self):
        for mode in ("lost", "reset", "corrupt", "reissue", "forgot", "replay", "bad-result", "extra"):
            with self.subTest(mode=mode), self.assertRaises(relay.run.Failure) as err:
                self.exercise(mode)
            self.assertNotIn("do-not-record", str(err.exception))

    def test_timeout(self):
        with patch.object(relay.select, "select", return_value=([], [], [])):
            with self.assertRaisesRegex(relay.run.Failure, "timeout"):
                self.exercise()

    def test_untrusted_directory(self):
        with TemporaryDirectory() as tmp, ExitStack() as stack:
            root = Path(tmp)
            root.chmod(0o755)
            with self.assertRaisesRegex(relay.run.Failure, "private"):
                relay.inputs(stack, root)
            root.chmod(0o700)
            (root / "full.img").symlink_to("/dev/null")
            with self.assertRaises(relay.run.Failure):
                relay.inputs(stack, root)

    def test_short_state_never_extended(self):
        with TemporaryFile() as source:
            source.truncate(512)
            with self.assertRaises(relay.run.Failure), relay.branch(source.fileno()):
                self.fail()
            self.assertEqual(os.fstat(source.fileno()).st_size, 512)


if __name__ == "__main__":
    unittest.main()
