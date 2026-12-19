"""Offline synthetic cpio records only. / 仅使用离线合成记录，不执行来宾程序。"""
import gzip
import io
from pathlib import Path
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from . import inventory as inv
else:
    import inventory as inv
from distribution.pc.state_pack import write_newc


INIT = b"#!/busybox sh\n/bin/node\n"
DIR = (stat.S_IFDIR | 0o755, b"")
PRIVATE = stat.S_IFREG | 0o700
PUBLIC = stat.S_IFREG | 0o755
MODULE = stat.S_IFREG | 0o600


def binary(kind=2, payload=b"", dynamic=False):
    # Minimal x86-64 headers for the inventory. These are not runnable programs.
    # 仅提供清单所需的文件头，不是可执行程序。
    header = bytearray(64)
    header[:7] = b"\x7fELF\x02\x01\x01"
    header[16] = kind
    header[18] = 62
    struct.pack_into("<Q", header, 24, 0x1000)
    header[32] = 64
    header[54] = 56
    header[56] = 2 if dynamic else 1
    start = 64 + header[56] * 56
    table = struct.pack("<II6Q", 1, 5, start, 0x1000, 0x1000, 1, 1, 1)
    if dynamic:
        interp = bytearray(56)
        interp[0] = 3
        interp[8] = start + 1
        interp[32] = len(payload)
        table += interp
    return bytes(header) + table + b"\x90" + payload


def guest(role):
    entries = dict.fromkeys(("bin","dev","proc","sys","state"), DIR)
    entries.update({"init": (PRIVATE, INIT), "busybox": (PRIVATE, binary()),
                    "bin/node": (PRIVATE, binary(payload=b"READY " + role.upper().encode() + b"\0"))})
    if role == "server":
        entries.update({"lib": DIR, "lib64": DIR, "lib/x86_64-linux-gnu": DIR,
                        "lib64/ld-linux-x86-64.so.2": (PUBLIC, binary(3)),
                        "bin/paos": (PUBLIC, binary(3, b"/lib64/ld-linux-x86-64.so.2\0", True))})
        for name in ("libc.so.6", "libgcc_s.so.1", "libm.so.6"):
            entries["lib/x86_64-linux-gnu/"+name] = (PUBLIC, binary(3))
    if role == "desktop":
        entries.update({"drivers": DIR, "bin/panel": (PUBLIC, binary())})
        plan = b""
        for driver in ("drm","drm_kms_helper","ttm","drm_ttm_helper","drm_vram_helper","bochs"):
            path = "drivers/"+driver+".ko"
            entries[path] = (MODULE, binary(1))
            plan += b"/"+path.encode()+b"\n"
        entries["load"] = (MODULE, plan)
    return entries


def newc(entries):
    stream = io.BytesIO()
    write_newc(stream, entries)
    return stream.getvalue()


def kernel_image():
    kernel = bytearray(1536)
    kernel[0x1f1] = 1
    kernel[0x1f4] = 32
    kernel[510:512] = b"\x55\xaa"
    kernel[514:518] = b"HdrS"
    kernel[0x236] = 1
    return kernel


class Inventory(unittest.TestCase):
    def test_three_images_and_kernel(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(inv, "HERE", Path(tmp)):
            (Path(tmp)/"init.sh").write_bytes(INIT)
            root = Path(tmp).resolve()/"images"
            root.mkdir()
            kernel = kernel_image()
            (root/"vmlinuz").write_bytes(kernel)
            for role in ("edge","server","desktop"):
                (root/(role+".gz")).write_bytes(gzip.compress(newc(guest(role))))
            self.assertEqual(inv.check(root), {"edge":8, "server":16, "desktop":17})
            (root/"unknown").write_bytes(b"extra")
            with self.assertRaises(ValueError):
                inv.check(root)
            (root/"unknown").unlink()
            (root/"vmlinuz").write_bytes(kernel[:-1])
            with self.assertRaises(ValueError):
                inv.check(root)
            (root/"vmlinuz").write_bytes(kernel)
            (root/"desktop.gz").unlink()
            with self.assertRaises(ValueError):
                inv.check(root)

    def test_gzip_boundaries_and_crc(self):
        data = gzip.compress(newc(guest("edge")))
        for broken in (data[:-1], data[:-8]+bytes(8), data+b"\0", data+gzip.compress(b"")):
            with self.assertRaises(ValueError):
                inv.archive(broken)
        with patch.object(inv, "LIMIT", 1024), self.assertRaises(ValueError):
            inv.archive(data)

    def test_noncanonical_newc(self):
        raw = newc(guest("edge"))
        # The first record is 'bin'. Alter its type, ownership, links or padding.
        # 首条为 bin 目录，修改类型、属主、链接、填充或路径。
        for bad in (raw[:14]+b"0000a1ff"+raw[22:], raw[:22]+b"00000001"+raw[30:],
                    raw[:38]+b"00000002"+raw[46:], raw[:114]+b"P"+raw[115:],
                    raw.replace(b"dev\0",b"bin\0",1),raw.replace(b"dev\0",b"../\0",1),
                    raw.replace(b"TRAILER!!!",b"TRAILER??!"),raw[:-1],raw+bytes(512)):
            with self.assertRaises(ValueError):
                inv.archive(gzip.compress(bad))

    def test_headless_and_boot_contract(self):
        for role in ("edge","server"):
            entries = guest(role)
            for extra in ({"bin/panel": (PUBLIC,binary())}, {"fonts": DIR}, {".init": (PRIVATE,b"x")},
                          {"init": (PRIVATE, INIT+b"/bin/panel\n")}, {"init": (PUBLIC,INIT)},
                          {"bin/node": guest("desktop")["bin/node"]},
                          {"bin/node": (PRIVATE, entries["bin/node"][1]+b"/dev/fb0\0")},
                          {"busybox": (PRIVATE,binary(dynamic=True))}):
                with self.subTest(role=role, path=next(iter(extra))), self.assertRaises(ValueError):
                    inv.inventory(role, entries | extra, INIT)

    def test_reject_ambiguous_node_markers(self):
        for role, extra in (("edge", "server"), ("server", "desktop"), ("desktop", "edge")):
            entries = guest(role)
            entries["bin/node"] = (PRIVATE, entries["bin/node"][1] + b"READY " + extra.upper().encode() + b"\0")
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, "wrong guest role"):
                inv.inventory(role, entries, INIT)

    def test_entry_must_be_in_file_backed_executable_load_segment(self):
        for change in ("oversize", "overflow", "empty", "no_execute", "zero_fill", "no_entry"):
            data = bytearray(binary())
            if change == "oversize":
                data[64+40] = 0  # p_filesz > p_memsz
            elif change == "overflow":
                struct.pack_into("<Q", data, 64+40, 2**64 - 1)
            elif change == "empty":
                data[64+32] = 0
            elif change == "no_execute":
                data[64+4] = 4
            elif change == "zero_fill":
                data[64+40] = 2
                struct.pack_into("<Q", data, 24, 0x1001)
            else:
                struct.pack_into("<Q", data, 24, 0)
            with self.subTest(change=change), self.assertRaises(ValueError):
                inv.executable(data)

    def test_server_rejects_embedded_task_center(self):
        server = guest("server")
        template = inv.TASK_CENTER.read_bytes()
        for fragment in (template, b"<title>PAOS Task Center</title>",
                         b'<script id="paos-data" type="application/json">', b"/*__PAOS_DATA__*/"):
            bad = server | {"bin/paos": (PUBLIC, server["bin/paos"][1] + fragment)}
            with self.assertRaisesRegex(ValueError, "embedded task center"):
                inv.inventory("server", bad, INIT)
        changed = template.replace(b"/*__PAOS_DATA__*/", b"/*__UPDATED__*/")
        with patch.object(inv, "regular", return_value=changed):
            with self.assertRaisesRegex(ValueError, "review changed"):
                inv.inventory("server", server, INIT)

    def test_load_and_runtime(self):
        desktop, server = guest("desktop"), guest("server")
        for role, key in (("desktop","drivers/bochs.ko"), ("desktop","bin/panel"), ("desktop","load"),
                          ("server","lib64/ld-linux-x86-64.so.2"), ("server","lib/x86_64-linux-gnu/libm.so.6"),
                          ("server","bin/paos"), ("edge","proc")):
            entries = guest(role)
            del entries[key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                inv.inventory(role, entries, INIT)
        for name in ("drivers/bochs.ko","drivers/extra.ko"):
            bad = desktop | {name:(MODULE,binary(1)), "load":(MODULE,desktop["load"][1]+b"/"+name.encode()+b"\n")}
            with self.assertRaises(ValueError):
                inv.inventory("desktop", bad, INIT)
        with self.assertRaises(ValueError):
            inv.inventory("server",server | {"lib/x86_64-linux-gnu/libX11.so.6":(PUBLIC,binary(3))},INIT)
        with self.assertRaises(ValueError):
            inv.inventory("server",server | {"bin/paos":(PUBLIC,binary(3,b"/bad\0",True))},INIT)


class Selection(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (self.root / "vmlinuz").write_bytes(kernel_image())

    def add_guest(self, role):
        entries = guest(role)
        entries["init"] = (PRIVATE, (inv.HERE / "init.sh").read_bytes())
        (self.root / (role + ".gz")).write_bytes(gzip.compress(newc(entries)))

    def verify_cli(self, *args):
        return subprocess.run([sys.executable, "-B", inv.HERE / "inventory.py", self.root, *args],
                              capture_output=True, timeout=10)

    def test_one_role_at_a_time(self):
        for role, count in (("edge", 8), ("server", 16), ("desktop", 17)):
            with self.subTest(role=role):
                self.add_guest(role)
                self.assertEqual(inv.check(self.root, role=role), {role: count})
                result = self.verify_cli("--role", role)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"{role}={count}".encode(), result.stdout)
                with self.assertRaisesRegex(ValueError, "image set"):
                    inv.check(self.root)
                (self.root / (role + ".gz")).unlink()

    def test_only_edge_and_server_are_headless(self):
        self.add_guest("edge")
        with self.assertRaisesRegex(ValueError, "image set"):
            inv.check(self.root, headless=True)
        self.add_guest("server")
        self.assertEqual(inv.check(self.root, headless=True), {"edge": 8, "server": 16})
        self.assertEqual(self.verify_cli("--headless").returncode, 0)
        with self.assertRaisesRegex(ValueError, "image set"):
            inv.check(self.root, role="edge")
        self.add_guest("desktop")
        with self.assertRaisesRegex(ValueError, "image set"):
            inv.check(self.root, headless=True)

    def test_single_image_still_checks_contents(self):
        self.add_guest("server")
        (self.root / "server.gz").rename(self.root / "edge.gz")
        with self.assertRaisesRegex(ValueError, "wrong guest role"):
            inv.check(self.root, role="edge")
        self.add_guest("edge")
        (self.root / "vmlinuz").write_bytes(kernel_image()[:-1])
        with self.assertRaisesRegex(ValueError, "truncated kernel"):
            inv.check(self.root, role="edge")

    def test_reject_unknown_or_ambiguous_selection(self):
        self.add_guest("edge")
        for options in ({"role": ""}, {"role": "../edge"}, {"role": ["edge"]}, {"headless": 1},
                        {"role": "edge", "headless": True}):
            with self.subTest(options=options), self.assertRaisesRegex(ValueError, "selection"):
                inv.check(self.root, **options)
        for args in (("--role",), ("--role", "EDGE"), ("--role", "../edge"),
                     ("--role", "edge", "--headless"), ("--role", "edge", "--role", "edge")):
            with self.subTest(args=args):
                self.assertNotEqual(self.verify_cli(*args).returncode, 0)
                if sys.platform.startswith("linux"):
                    result = subprocess.run(["bash", inv.HERE / "build.sh", self.root, "/inputs/paos", *args],
                                            capture_output=True, timeout=10)
                    self.assertEqual(result.returncode, 2, result.stderr)


if __name__ == "__main__":
    unittest.main()
