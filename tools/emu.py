"""Small Apple II test harness for HONEY RUN (not a full emulator).

Runs build/honeyrun.bin on a 6502 core with just the soft switches the game
uses (keyboard, speaker, paddles, hi-res page select), counts CPU cycles per
displayed frame and saves screenshots.  There is no ROM and no disk: the
program is loaded straight to $6000.

    python tools/emu.py [--frames N] [--shots 1,50,100] [--keys SCRIPT] [--joy]

SCRIPT is a comma list of frame:key, e.g. "0:K,5:RIGHT,40:A,90:SPACE".
Frame 0 is the title screen.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from asm6502 import OPCODES, IMP, ACC, IMM, ZP, ZPX, ZPY, ABS, ABX, ABY, IND, IZX, IZY, REL  # noqa: E402
from hires import render  # noqa: E402

CYC = {IMP: 2, ACC: 2, IMM: 2, ZP: 3, ZPX: 4, ZPY: 4, ABS: 4, ABX: 4, ABY: 4, IZX: 6, IZY: 5, REL: 2}
RMW = {'ASL', 'LSR', 'ROL', 'ROR', 'INC', 'DEC'}
# instructions that take one more cycle when indexing crosses a page
PAGEX = {'LDA', 'LDX', 'LDY', 'ADC', 'SBC', 'AND', 'ORA', 'EOR', 'CMP'}
SPECIAL = {'JSR': 6, 'RTS': 6, 'RTI': 6, 'BRK': 7, 'PHA': 3, 'PHP': 3, 'PLA': 4, 'PLP': 4}
DECODE = [None] * 256
for (mn, mode), opc in OPCODES.items():
    c = CYC.get(mode, 5)
    if mn in RMW and mode != ACC:
        c += 3 if mode == ABX else 2
    if mn == 'STA' and mode in (ABX, ABY):
        c = 5
    if mn == 'STA' and mode == IZY:
        c = 6
    if mn == 'JMP':
        c = 3 if mode == ABS else 5
    c = SPECIAL.get(mn, c)
    DECODE[opc] = (mn, mode, c)

KEYS = {'LEFT': 0x08, 'RIGHT': 0x15, 'UP': 0x0B, 'DOWN': 0x0A, 'SPACE': 0x20, 'ESC': 0x1B}


class Machine:
    def __init__(self):
        self.mem = bytearray(0x10000)
        self.a = self.x = self.y = 0
        self.sp = 0xFF
        self.pc = 0
        self.c = self.z = self.n = self.v = self.d = 0
        self.cycles = 0
        self.key = 0
        self.keydown = None     # None: no "any key down" flag (Apple II+)
        self.page = 0
        self.flips = 0
        self.flip_cycles = []
        self.spk = 0
        self.ptrig = -10 ** 9
        self.pdl = [127, 127]
        self.halt = None

    def io(self, addr, write):
        a = addr & 0xFF
        if a == 0x00:
            return self.key
        if a == 0x10:
            self.key &= 0x7F
            return 0x80 if self.keydown else 0
        elif a == 0x30:
            self.spk += 1
        elif a in (0x54, 0x55):
            self.page = a & 1
            self.flips += 1
            self.flip_cycles.append(self.cycles)
        elif a in (0x64, 0x65):
            return 0x80 if self.cycles - self.ptrig < self.pdl[a - 0x64] * 11 else 0
        elif a == 0x70:
            self.ptrig = self.cycles
        return 0

    def run(self, until_flips, max_cycles):
        mem = self.mem
        a, x, y, sp, pc = self.a, self.x, self.y, self.sp, self.pc
        c, z, n, v, d = self.c, self.z, self.n, self.v, self.d
        cycles = self.cycles
        limit = cycles + max_cycles
        io = self.io
        while cycles < limit and self.flips < until_flips:
            op = mem[pc]
            dec = DECODE[op]
            if dec is None:
                self.halt = "illegal opcode $%02X at $%04X" % (op, pc)
                break
            mn, mode, cyc = dec
            pc += 1
            cycles += cyc
            ea = None
            if mode == IMM:
                ea = pc
                pc += 1
            elif mode == ZP:
                ea = mem[pc]
                pc += 1
            elif mode == ABS:
                ea = mem[pc] | (mem[pc + 1] << 8)
                pc += 2
            elif mode == ABX:
                t = mem[pc] | (mem[pc + 1] << 8)
                ea = (t + x) & 0xFFFF
                pc += 2
                if (ea ^ t) & 0xFF00 and mn in PAGEX:
                    cycles += 1                 # indexing crossed a page
            elif mode == ABY:
                t = mem[pc] | (mem[pc + 1] << 8)
                ea = (t + y) & 0xFFFF
                pc += 2
                if (ea ^ t) & 0xFF00 and mn in PAGEX:
                    cycles += 1
            elif mode == IZY:
                t = mem[pc]
                pc += 1
                t = mem[t] | (mem[(t + 1) & 0xFF] << 8)
                ea = (t + y) & 0xFFFF
                if (ea ^ t) & 0xFF00 and mn in PAGEX:
                    cycles += 1
            elif mode == ZPX:
                ea = (mem[pc] + x) & 0xFF
                pc += 1
            elif mode == ZPY:
                ea = (mem[pc] + y) & 0xFF
                pc += 1
            elif mode == REL:
                t = mem[pc]
                pc += 1
                ea = (pc + (t - 256 if t > 127 else t)) & 0xFFFF
            elif mode == IZX:
                t = (mem[pc] + x) & 0xFF
                pc += 1
                ea = mem[t] | (mem[(t + 1) & 0xFF] << 8)
            elif mode == IND:
                t = mem[pc] | (mem[pc + 1] << 8)
                pc += 2
                ea = mem[t] | (mem[(t & 0xFF00) | ((t + 1) & 0xFF)] << 8)

            # operand value for reading instructions
            if mn in ('LDA', 'LDX', 'LDY', 'ADC', 'SBC', 'AND', 'ORA', 'EOR', 'CMP', 'CPX', 'CPY', 'BIT') or \
                    (mode != ACC and mn in RMW):
                if 0xC000 <= ea < 0xC100:
                    self.cycles = cycles
                    m = io(ea, False)
                else:
                    m = mem[ea]
            wr = None
            if mn == 'LDA':
                a = m; z = a == 0; n = a >> 7
            elif mn == 'STA':
                wr = a
            elif mn == 'BNE':
                if not z:
                    cycles += 2 if (ea ^ pc) & 0xFF00 else 1; pc = ea
            elif mn == 'BEQ':
                if z:
                    cycles += 2 if (ea ^ pc) & 0xFF00 else 1; pc = ea
            elif mn == 'BCC':
                if not c:
                    cycles += 2 if (ea ^ pc) & 0xFF00 else 1; pc = ea
            elif mn == 'BCS':
                if c:
                    cycles += 2 if (ea ^ pc) & 0xFF00 else 1; pc = ea
            elif mn == 'BPL':
                if not n:
                    cycles += 2 if (ea ^ pc) & 0xFF00 else 1; pc = ea
            elif mn == 'BMI':
                if n:
                    cycles += 2 if (ea ^ pc) & 0xFF00 else 1; pc = ea
            elif mn == 'DEX':
                x = (x - 1) & 0xFF; z = x == 0; n = x >> 7
            elif mn == 'DEY':
                y = (y - 1) & 0xFF; z = y == 0; n = y >> 7
            elif mn == 'INX':
                x = (x + 1) & 0xFF; z = x == 0; n = x >> 7
            elif mn == 'INY':
                y = (y + 1) & 0xFF; z = y == 0; n = y >> 7
            elif mn == 'CMP':
                t = a - m; c = t >= 0; t &= 0xFF; z = t == 0; n = t >> 7
            elif mn == 'CPX':
                t = x - m; c = t >= 0; t &= 0xFF; z = t == 0; n = t >> 7
            elif mn == 'CPY':
                t = y - m; c = t >= 0; t &= 0xFF; z = t == 0; n = t >> 7
            elif mn == 'ADC':
                if d:
                    lo = (a & 15) + (m & 15) + (1 if c else 0)
                    hi = (a >> 4) + (m >> 4)
                    if lo > 9:
                        lo += 6
                        hi += 1
                    if hi > 9:
                        hi += 6
                        c = 1
                    else:
                        c = 0
                    a = ((hi << 4) | (lo & 15)) & 0xFF
                else:
                    t = a + m + (1 if c else 0)
                    v = (~(a ^ m) & (a ^ t) & 0x80) != 0
                    c = t > 255
                    a = t & 0xFF
                z = a == 0; n = a >> 7
            elif mn == 'SBC':
                m ^= 0xFF
                t = a + m + (1 if c else 0)
                v = (~(a ^ m) & (a ^ t) & 0x80) != 0
                c = t > 255
                a = t & 0xFF
                z = a == 0; n = a >> 7
            elif mn == 'AND':
                a &= m; z = a == 0; n = a >> 7
            elif mn == 'ORA':
                a |= m; z = a == 0; n = a >> 7
            elif mn == 'EOR':
                a ^= m; z = a == 0; n = a >> 7
            elif mn == 'LDX':
                x = m; z = x == 0; n = x >> 7
            elif mn == 'LDY':
                y = m; z = y == 0; n = y >> 7
            elif mn == 'STX':
                wr = x
            elif mn == 'STY':
                wr = y
            elif mn == 'TAX':
                x = a; z = x == 0; n = x >> 7
            elif mn == 'TAY':
                y = a; z = y == 0; n = y >> 7
            elif mn == 'TXA':
                a = x; z = a == 0; n = a >> 7
            elif mn == 'TYA':
                a = y; z = a == 0; n = a >> 7
            elif mn == 'CLC':
                c = 0
            elif mn == 'SEC':
                c = 1
            elif mn in RMW:
                t = a if mode == ACC else m
                if mn == 'ASL':
                    c = t >> 7; t = (t << 1) & 0xFF
                elif mn == 'LSR':
                    c = t & 1; t >>= 1
                elif mn == 'ROL':
                    t = (t << 1) | (1 if c else 0); c = t >> 8; t &= 0xFF
                elif mn == 'ROR':
                    t |= 0x100 if c else 0; c = t & 1; t >>= 1
                elif mn == 'INC':
                    t = (t + 1) & 0xFF
                else:
                    t = (t - 1) & 0xFF
                z = t == 0; n = t >> 7
                if mode == ACC:
                    a = t
                else:
                    wr = t
            elif mn == 'JSR':
                t = pc - 1
                mem[0x100 + sp] = t >> 8; sp = (sp - 1) & 0xFF
                mem[0x100 + sp] = t & 0xFF; sp = (sp - 1) & 0xFF
                pc = ea
            elif mn == 'RTS':
                sp = (sp + 1) & 0xFF; t = mem[0x100 + sp]
                sp = (sp + 1) & 0xFF; t |= mem[0x100 + sp] << 8
                pc = (t + 1) & 0xFFFF
            elif mn == 'JMP':
                pc = ea
            elif mn == 'BIT':
                z = (a & m) == 0; n = m >> 7; v = (m >> 6) & 1
            elif mn == 'PHA':
                mem[0x100 + sp] = a; sp = (sp - 1) & 0xFF
            elif mn == 'PLA':
                sp = (sp + 1) & 0xFF; a = mem[0x100 + sp]; z = a == 0; n = a >> 7
            elif mn == 'TXS':
                sp = x
            elif mn == 'TSX':
                x = sp; z = x == 0; n = x >> 7
            elif mn == 'CLD':
                d = 0
            elif mn == 'SED':
                d = 1
            elif mn == 'BVC':
                if not v:
                    cycles += 2 if (ea ^ pc) & 0xFF00 else 1; pc = ea
            elif mn == 'BVS':
                if v:
                    cycles += 2 if (ea ^ pc) & 0xFF00 else 1; pc = ea
            elif mn == 'NOP' or mn in ('CLI', 'SEI', 'CLV'):
                pass
            else:
                self.halt = "unsupported %s at $%04X" % (mn, pc)
                break
            if wr is not None:
                if ea < 0xC000:
                    mem[ea] = wr
                elif ea < 0xC100:
                    self.cycles = cycles
                    io(ea, True)
        self.a, self.x, self.y, self.sp, self.pc = a, x, y, sp, pc
        self.c, self.z, self.n, self.v, self.d = c, z, n, v, d
        self.cycles = cycles


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", type=int, default=120)
    ap.add_argument("--shots", default="")
    ap.add_argument("--keys", default="0:K")
    ap.add_argument("--joy", default="", help="frame:x:y,... paddle values 0-255")
    ap.add_argument("--poke", default="", help="frame:addr:val,... (hex addr/val)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    out = args.out or os.path.join(root, "build", "shots")
    os.makedirs(out, exist_ok=True)
    m = Machine()
    code = open(os.path.join(root, "build", "honeyrun.bin"), "rb").read()
    m.mem[0x6000:0x6000 + len(code)] = code
    m.pc = 0x6000
    sym = {}
    for line in open(os.path.join(root, "build", "honeyrun.sym")):
        v, name = line.split()
        sym[name] = int(v, 16)

    keys = {}
    for item in filter(None, args.keys.split(",")):
        f, k = item.split(":")
        keys.setdefault(int(f), []).append(KEYS.get(k.upper(), ord(k.upper()[0])))
    joy = {int(f): (int(px), int(py)) for f, px, py in (i.split(":") for i in filter(None, args.joy.split(",")))}
    pokes = {}
    for item in filter(None, args.poke.split(",")):
        f, ad, val = item.split(":")
        pokes.setdefault(int(f), []).append((int(ad, 16), int(val, 16)))
    shots = {int(s) for s in filter(None, args.shots.split(","))}

    # frame 0 = title: run until the title waits for a key
    for _ in range(400):
        m.run(10 ** 9, 20_000)
        if m.halt or m.mem[sym['tstate']] == 1:
            break
    pending = []
    stats = []
    for frame in range(0, args.frames + 1):
        pending += keys.get(frame, [])
        if pending and not (m.key & 0x80):
            m.key = pending.pop(0) | 0x80
        if frame in joy:
            m.pdl = list(joy[frame])
        for ad, val in pokes.get(frame, []):
            m.mem[ad] = val
        if frame in shots:
            render(m.mem, m.page).save(os.path.join(out, "f%04d.png" % frame))
        start = m.cycles
        m.run(m.flips + 1, 4_000_000)
        stats.append(m.cycles - start)
        if m.halt:
            print("HALT:", m.halt)
            break
    game = stats[3:]
    if game:
        avg = sum(game) / len(game)
        print("frames %d  cycles/frame avg %d  min %d  max %d  -> %.1f fps at 1.02 MHz"
              % (len(game), avg, min(game), max(game), 1020484 / avg))
    z = m.mem
    print("pc=$%04X  bee x=%d y=%d  scroll=%d  load=%d hive=%d lives=%d sun=%d  flowers=%d  speaker toggles=%d"
          % (m.pc, z[sym['bxl']] | z[sym['bxh']] << 8, z[sym['by']], z[sym['scroll']], z[sym['load']],
             z[sym['hive']], z[sym['lives']], z[sym['sun']], z[sym['FNUM']], m.spk))
    print("enemies:", [(z[0x300 + i], z[0x308 + i] | z[0x310 + i] << 8, z[0x318 + i]) for i in range(6) if z[0x300 + i]])


if __name__ == "__main__":
    main()
