"""Offline Micro v3 link budget. / Micro v3 离线链接预算核对。"""
import argparse
import hashlib
import json
import struct

if __package__:
    from .link import Failure, firmware, require
else:
    from link import Failure, firmware, require


# layout.ld reserves slices of emulated SRAM. / 仅为仿真 SRAM 划出的区域。
CODE = 64 * 1024
RAM = 16 * 1024
VECTORS = 192


def report(path, sha256):
    """Measure the pinned bytes once. / 对同一份已核验内容计量。"""
    data = firmware(path)
    require(hashlib.sha256(data).hexdigest() == sha256, "ELF digest mismatch")
    entry, offset = struct.unpack_from("<II", data, 24)
    require(struct.unpack_from("<HHH", data, 40) == (52, 32, 3)
            and offset == 52 and len(data) >= offset + 96, "invalid program headers")
    vectors, text, stack = struct.iter_unpack("<8I", data[offset:offset + 96])
    # Exact load map: no RAM payload, zero-fill, aliases or extra segments.
    # 精确匹配加载映射，拒绝 RAM 段、零填充、地址别名和多余段。
    length = text[4]
    used = VECTORS + length
    require(vectors == (1, 256, 0, 0, VECTORS, VECTORS, 4, 256)
            and text == (1, 256 + VECTORS, VECTORS, VECTORS, length, length, 5, 256)
            and stack == (0x6474e551, 0, 0, 0, 0, 0, 6, 0)
            and used <= CODE and 256 + used <= len(data), "unsupported link layout")
    require(VECTORS < entry < used and entry & 1
            and struct.unpack_from("<II", data, 256) == (0x20000000 + RAM, entry),
            "invalid initial stack or reset vector")
    require(b"READY MICRO 3\n\0" in data[256 + VECTORS:256 + used], "expected Micro v3")
    return dict(schema="paos.micro.link.v1", sha256=sha256, elf_bytes=len(data),
                code_budget_bytes=CODE, vector_bytes=VECTORS, text_rodata_bytes=length,
                code_used_bytes=used, code_remaining_bytes=CODE - used,
                ram_budget_bytes=RAM, static_ram_bytes=0, stack_budget_bytes=RAM,
                stack_peak_bytes=None, runtime_ram_peak_bytes=None)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("elf")
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    try:
        result = report(args.elf, args.sha256)
    except (Failure, OSError, ValueError):
        parser.exit(1, "Rejected Micro artifact / Micro 制品被拒绝\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
