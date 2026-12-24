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

    def test_events_requires_disk_and_network(self):
        self.write("sys/class/dmi/id/product_serial", "PAOS-AI-290\n")
        self.assertEqual(self.invoke(), ["fail ai-profile"])
        self.write("sys/bus/virtio/devices/virtio1/device", "0x0002\n")
        self.assertEqual(self.invoke(), ["local"])
        self.assertEqual(self.invoke(role="edge"), ["fail ai-profile"])

    def test_async_requires_disk_and_network(self):
        self.write("sys/class/dmi/id/product_serial", "PAOS-AI-280\n")
        self.assertEqual(self.invoke(), ["fail ai-profile"])
        self.write("sys/bus/virtio/devices/virtio1/device", "0x0002\n")
        self.assertEqual(self.invoke(), ["local"])
        self.assertEqual(self.invoke(role="edge"), ["fail ai-profile"])

    def test_resident_has_one_disk_and_one_network(self):
        self.write("sys/class/dmi/id/product_serial", "PAOS-AI-270\n")
        self.assertEqual(self.invoke(), ["fail ai-profile"])
        self.write("sys/bus/virtio/devices/virtio1/device", "0x0002\n")
        self.assertEqual(self.invoke(), ["local"])
        self.assertEqual(self.invoke(role="edge"), ["fail ai-profile"])
        self.write("sys/class/dmi/id/sys_vendor", "other\n")
        self.assertEqual(self.invoke(), ["fail ai-profile"])
        self.write("sys/class/dmi/id/sys_vendor", "QEMU\n")
        for device in ("0x0001", "0x0002"):
            self.write("sys/bus/virtio/devices/virtio2/device", device + "\n")
            self.assertEqual(self.invoke(), ["fail ai-profile"])

    def test_resident_link_without_privileges(self):
        # Run only the actual link admission code with inert mount, driver and IP commands.
        # 用无副作用替身代替挂载、驱动加载和网络命令，执行真实网络准入检查。
        init = (Path(__file__).parents[1] / "standalone/init.sh").read_text(encoding="utf-8")
        start = init.index("resident_link()")
        self.assertLess(init.index("then local_volume; fi"), start)
        self.assertIn("--reuid=1101 --regid=1101 --clear-groups --bounding-set=-all", init[start:])
        src = init[start:init.index('if [ -n "${PAOS_RECOVERY:-}"', start)]
        src = (src.replace("/proc/", "./proc/").replace("/sys/class/", "./sys/class/")
               .replace("/durable-load", "./durable-load").replace("/busybox mount", "echo mount")
               .replace("/busybox insmod", "echo insmod").replace("/busybox ip", "echo ip")
               .replace("/busybox ", "/bin/busybox "))
        script = 'set -eu\nfail() { echo "fail $1"; exit 0; }\nPAOS_AI=$1\n' + src
        self.write("durable-load", "/drivers/virtio_blk.ko\n/drivers/virtio_net.ko\n/drivers/ext4.ko\n")

        def invoke(mode="270"):
            result = subprocess.run(["/bin/busybox", "sh", "-c", script, "test", mode], cwd=self.root,
                                    check=True, timeout=5, text=True, capture_output=True)
            return result.stdout.splitlines()

        self.assertEqual(invoke("1"), [])
        self.assertEqual(invoke("280"), invoke())
        self.assertEqual(invoke("290"), invoke())
        self.assertEqual(invoke(), ["insmod /drivers/virtio_net.ko",
                                    "mount -o remount,rw,nosuid,nodev,noexec proc /proc",
                                    "mount -o remount,ro,nosuid,nodev,noexec proc /proc",
                                    "ip addr add 10.0.2.15/24 brd 10.0.2.255 dev eth0",
                                    "ip link set eth0 up"])
        self.assertEqual((self.root / "proc/sys/net/ipv6/conf/all/disable_ipv6").read_text(), "1\n")
        for routes in ("", GATEWAY, NETWORK + GATEWAY, NETWORK + NETWORK, NETWORK.replace("0001", "0003")):
            self.write("proc/net/route", "Iface Destination Gateway\n" + routes)
            self.assertEqual(invoke()[-1], "fail ai-route")
        self.write("sys/class/net/eth0/address", "52:54:00:08:01:72\n")
        self.assertEqual(invoke(), ["insmod /drivers/virtio_net.ko", "fail ai-interface"])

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
