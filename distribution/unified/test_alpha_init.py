"""PID 1 offline lab admission with ordinary fixtures. / 用普通文件验证离线台架准入。"""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest


INIT = Path(__file__).with_name("init.sh").read_text(encoding="utf-8")
PROBE = INIT[INIT.index("select_mode()"):INIT.index("check_volume()")]
NETWORK = "eth0 0002000A 00000000 0001 0 0 0 00FFFFFF 0 0 0\n"
GATEWAY = "eth0 00000000 0202000A 0003 0 0 0 00000000 0 0 0\n"


class Boundary(unittest.TestCase):
    def test_route_precedes_persistence(self):
        self.assertLess(INIT.index("for list in /durable-load /load"), INIT.index("\n    alpha_session\n"))
        self.assertLess(INIT.index("\n    alpha_session\n"), INIT.index("\npersist\n"))
        self.assertIn('case "$durable" in yes|probe) shutdown ;; esac', INIT)
        for forbidden in ("persist", "/dev/", "mount ", "keyboard", "ip route add", "default"):
            self.assertNotIn(forbidden, PROBE)


@unittest.skipUnless(Path("/bin/busybox").is_file(), "Linux BusyBox")
class AlphaInit(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.write("sys/class/dmi/id/sys_vendor", "QEMU\n")
        self.write("sys/bus/virtio/devices/virtio0/device", "0x0001\n")
        self.write("sys/class/net/eth0/device/device", "0x0001\n")
        self.write("sys/class/net/eth0/address", "52:54:00:08:01:71\n")
        (self.root / "sys/class/net/lo").mkdir()
        self.write("proc/sys/net/ipv6/conf/all/disable_ipv6", "0\n")
        self.write("proc/net/route", "Iface Destination Gateway\n" + NETWORK)

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def invoke(self, *, role="desktop", status=0):
        # No real network commands, privilege changes, guests or shutdowns.
        # 不执行网络操作、权限变更、来宾程序或真实关机。
        script = (PROBE.replace("/proc/", "./proc/").replace("/sys/class/", "./sys/class/")
                  .replace("/sys/bus/", "./sys/bus/").replace("/sys/block/", "./sys/block/")
                  .replace("/busybox ip ", "echo ip ").replace("/busybox ", "/bin/busybox ")
                  .replace("/usr/bin/setpriv ", "guest ").replace("cd / ", "cd . "))
        head = """
set -u
role=$1
result=$2
durable=no
shutdown() { echo shutdown; exit 0; }
fail() { echo "fail $1"; exit 0; }
guest() { echo "guest $*"; echo output; return "$result"; }
"""
        tail = '\nselect_mode\necho "$durable"\nif [ "$durable" = probe ]; then alpha_session; fi'
        result = subprocess.run(["/bin/busybox", "sh", "-c", head + script + tail, "test", role, str(status)],
                                cwd=self.root, text=True, capture_output=True, check=True, timeout=5)
        return result.stdout.splitlines()

    def test_guest_protocol_and_errors(self):
        setup = ["probe", "ip link set dev lo up", "ip addr add 10.0.2.15/24 brd 10.0.2.255 dev eth0",
                 "ip link set eth0 up", "PAOS INIT alpha 10.0.2.15",
                 "guest --reuid=1101 --regid=1101 --clear-groups --bounding-set=-all "
                 "--no-new-privs /usr/bin/python3 -EsBu -m distribution.unified.alpha_guest", "output"]
        self.assertEqual(self.invoke(), setup + ["PAOS EXIT alpha 0", "shutdown"])
        self.assertEqual((self.root / "proc/sys/net/ipv6/conf/all/disable_ipv6").read_text(), "1\n")
        self.assertEqual(self.invoke(status=17), setup + ["PAOS EXIT alpha 17", "fail runtime"])

    def test_role_hypervisor_and_bus_counts(self):
        self.assertEqual(self.invoke(role="edge"), ["fail disk-count"])
        self.write("sys/class/dmi/id/sys_vendor", "other\n")
        self.assertEqual(self.invoke(), ["no"])
        self.write("sys/class/dmi/id/sys_vendor", "QEMU\n")
        self.write("sys/bus/virtio/devices/virtio1/device", "0x0001\n")
        self.assertEqual(self.invoke(), ["no"])
        self.write("sys/bus/virtio/devices/virtio1/device", "0x0002\n")
        self.assertEqual(self.invoke(), ["yes"])

    def test_wrong_mac_or_other_device_never_brings_up_network(self):
        for path, bad in (("eth0/address", "52:54:00:08:01:72"), ("eth0/device/device", "0x0002")):
            name = "sys/class/net/" + path
            old = (self.root / name).read_text()
            self.write(name, bad + "\n")
            self.assertEqual(self.invoke(), ["probe", "fail alpha-interface"])
            self.write(name, old)
        (self.root / "sys/class/net/eth1").mkdir()
        self.assertEqual(self.invoke(), ["probe", "fail alpha-interface"])
        self.write("sys/block/vda/size", "2048")
        self.assertEqual(self.invoke(), ["fail disk-count"])

    def test_reject_missing_extra_or_default_route(self):
        for routes in ("", GATEWAY, NETWORK + GATEWAY, NETWORK + NETWORK,
                       NETWORK.replace("00FFFFFF", "0000FFFF"), NETWORK.replace("eth0", "eth1")):
            self.write("proc/net/route", "Iface Destination Gateway\n" + routes)
            lines = self.invoke()
            self.assertEqual(lines[-1], "fail alpha-route")
            self.assertFalse(any("guest" in line for line in lines))
