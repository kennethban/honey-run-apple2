"""Build HONEY RUN:  art -> assembly -> honeyrun.dsk (self-booting, no DOS).

    python build.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import gfx                               # noqa: E402
from asm6502 import assemble_file, set_charmap   # noqa: E402

BUILD = os.path.join(ROOT, "build")
LOAD = 0x6000
# The boot sector reads whole tracks.  Six tracks less the boot sector are
# 95 pages, $6000-$BEFF; a seventh track would run into the I/O area at $C000.
LIMIT = 0xBF00

# DOS 3.3 logical sector that holds each physical sector in a .dsk image
PHYS_TO_DOS = [0, 7, 14, 6, 13, 5, 12, 4, 11, 3, 10, 2, 9, 1, 8, 15]


def main():
    gfx.generate(BUILD)
    set_charmap(gfx.FONT_ORDER)

    org, code, sym = assemble_file(os.path.join(ROOT, "src", "bee.s"))
    assert org == LOAD
    end = org + len(code)
    if end > LIMIT:
        raise SystemExit("program too large: ends at $%04X, limit $%04X" % (end, LIMIT))
    with open(os.path.join(BUILD, "honeyrun.bin"), "wb") as f:
        f.write(code)
    with open(os.path.join(BUILD, "honeyrun.sym"), "w") as f:
        for name, val in sorted(sym.items(), key=lambda kv: kv[1]):
            f.write("%04X %s\n" % (val & 0xFFFF, name))

    pages = (len(code) + 255) // 256
    with open(os.path.join(BUILD, "boot_equ.s"), "w") as f:
        f.write("LOAD    = $%04X\nLOADEND = $%04X\n" % (LOAD, LOAD + pages * 256))
    borg, boot, _ = assemble_file(os.path.join(ROOT, "src", "boot.s"))
    assert borg == 0x0800 and len(boot) <= 256

    # Physical layout: T0 S0 = boot sector, then the program one page per
    # sector in physical sector order, track after track.
    disk = bytearray(35 * 16 * 256)

    def put(track, phys, data):
        off = (track * 16 + PHYS_TO_DOS[phys]) * 256
        disk[off:off + len(data)] = data

    put(0, 0, boot)
    padded = code + bytes(pages * 256 - len(code))
    track, phys = 0, 1
    for p in range(pages):
        put(track, phys, padded[p * 256:(p + 1) * 256])
        phys += 1
        if phys == 16:
            track, phys = track + 1, 0
    out = os.path.join(ROOT, "honeyrun.dsk")
    with open(out, "wb") as f:
        f.write(disk)
    print("program $%04X-$%04X (%d bytes, %d sectors, tracks 0-%d, %d bytes free)"
          % (org, end - 1, len(code), pages + 1, track, LIMIT - end))
    print("wrote", out)


if __name__ == "__main__":
    main()
