"""Check recorded QEMU summaries only. A log cannot authenticate a run or authorize hardware.
只核对 QEMU 摘要。日志不能证明来源、授权实机操作或证明实机通过。
"""
import re


LIMIT = 4096
# The crash probe can print FAT tool output before the three CI boots report.
# 崩溃回退探针可在三次启动摘要前输出 FAT 工具信息，拒绝其他前后缀。
_RECORDS = re.compile(
    rb"(?:mkfs\.fat (?P<version>[0-9]{1,3}\.[0-9]{1,3} \([0-9]{4}-[0-9]{2}-[0-9]{2}\))\n"
    rb"fsck\.fat (?P=version)\n"
    rb"esp\.img: [1-9][0-9]{0,9} files, [1-9][0-9]{0,9}/[1-9][0-9]{0,9} clusters\n)?"
    rb"PAOS_LIVE_IMAGE_SHA256=(?P<image>[0-9a-f]{64})\n"
    rb"PASS PC Live QEMU UEFI removable USB, keyboard, display, refresh and guest poweroff\n"
    rb"PASS PC NO UART UEFI USB image_sha256=(?P=image) usb_bytes_read=(?P<reads>[1-9][0-9]{0,19}) "
    rb"home device refresh home guest-shutdown\n"
    rb"PASS PC SYSTEM UEFI USB 4rltq English Chinese text guest-shutdown\n"
)


def verify(data: bytes, image_sha: str) -> None:
    """Require ordered, unique lines bound to an external digest. / 逐行核对顺序、唯一性及外部摘要。"""
    if type(data) is not bytes or len(data) > LIMIT or type(image_sha) is not str:
        raise ValueError("invalid PC boot records")
    records = _RECORDS.fullmatch(data)
    if (not records or records["image"].decode("ascii") != image_sha
            or int(records["reads"]) >= 2**64):
        raise ValueError("invalid PC boot records")
