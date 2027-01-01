"""How large AFL++'s map must be for a fuzzer, from its counters."""

import struct
from pathlib import Path

RESERVED = 5  # AFL++'s own, at the start
STATES = 4096  # driver/feedback_stubs.c, at the end


def section_size(path: Path, wanted: str) -> int:
    with open(path, "rb") as f:
        header = f.read(64)
        if header[:5] != b"\x7fELF\x02":
            raise ValueError(f"{path} is no 64-bit ELF file")
        (offset,) = struct.unpack_from("<Q", header, 0x28)
        size, count, names = struct.unpack_from("<HHH", header, 0x3A)
        f.seek(offset)
        table = f.read(size * count)
        sections = [struct.unpack_from("<IIQQQQ", table, i * size) for i in range(count)]
        f.seek(sections[names][4])
        strings = f.read(sections[names][5])
    for section in sections:
        if strings[section[0] : strings.index(b"\0", section[0])] == wanted.encode():
            return section[5]
    raise ValueError(f"{path} has no section {wanted}")


def map_size(fuzzer: Path) -> int:
    return section_size(fuzzer, "caml_afl_guards") // 4 + RESERVED + STATES
