"""Minimal two-pass 6502 assembler (NMOS opcodes only).

Syntax (a small ca65-like subset):
    label:              global label
    @local:             local label, scoped to the previous global label
    NAME = expr         constant
    .org expr           set origin (once, at the top)
    .byte e, e, "str"   bytes / ASCII strings
    .word e, e          little-endian words
    .res n [, fill]     reserve n bytes
    .scr "TEXT"         string in the program's own character codes
                        (given by set_charmap)
    .include "file"
Expressions: + - * / & | ^ << >> ( ) unary - ~, a leading < or > takes the
low / high byte of the whole expression, $hex %bin decimal 'c', * = PC.
"""
import os
import re

IMP, ACC, IMM, ZP, ZPX, ZPY, ABS, ABX, ABY, IND, IZX, IZY, REL = range(13)

_T = """
ADC imm 69 zp 65 zpx 75 abs 6D abx 7D aby 79 izx 61 izy 71
AND imm 29 zp 25 zpx 35 abs 2D abx 3D aby 39 izx 21 izy 31
ASL acc 0A zp 06 zpx 16 abs 0E abx 1E
BCC rel 90
BCS rel B0
BEQ rel F0
BMI rel 30
BNE rel D0
BPL rel 10
BVC rel 50
BVS rel 70
BIT zp 24 abs 2C
BRK imp 00
CLC imp 18
CLD imp D8
CLI imp 58
CLV imp B8
CMP imm C9 zp C5 zpx D5 abs CD abx DD aby D9 izx C1 izy D1
CPX imm E0 zp E4 abs EC
CPY imm C0 zp C4 abs CC
DEC zp C6 zpx D6 abs CE abx DE
DEX imp CA
DEY imp 88
EOR imm 49 zp 45 zpx 55 abs 4D abx 5D aby 59 izx 41 izy 51
INC zp E6 zpx F6 abs EE abx FE
INX imp E8
INY imp C8
JMP abs 4C ind 6C
JSR abs 20
LDA imm A9 zp A5 zpx B5 abs AD abx BD aby B9 izx A1 izy B1
LDX imm A2 zp A6 zpy B6 abs AE aby BE
LDY imm A0 zp A4 zpx B4 abs AC abx BC
LSR acc 4A zp 46 zpx 56 abs 4E abx 5E
NOP imp EA
ORA imm 09 zp 05 zpx 15 abs 0D abx 1D aby 19 izx 01 izy 11
PHA imp 48
PHP imp 08
PLA imp 68
PLP imp 28
ROL acc 2A zp 26 zpx 36 abs 2E abx 3E
ROR acc 6A zp 66 zpx 76 abs 6E abx 7E
RTI imp 40
RTS imp 60
SBC imm E9 zp E5 zpx F5 abs ED abx FD aby F9 izx E1 izy F1
SEC imp 38
SED imp F8
SEI imp 78
STA zp 85 zpx 95 abs 8D abx 9D aby 99 izx 81 izy 91
STX zp 86 zpy 96 abs 8E
STY zp 84 zpx 94 abs 8C
TAX imp AA
TAY imp A8
TSX imp BA
TXA imp 8A
TXS imp 9A
TYA imp 98
"""
_MODES = dict(imp=IMP, acc=ACC, imm=IMM, zp=ZP, zpx=ZPX, zpy=ZPY, abs=ABS,
              abx=ABX, aby=ABY, ind=IND, izx=IZX, izy=IZY, rel=REL)
OPCODES = {}          # (mnemonic, mode) -> opcode
for _line in _T.strip().splitlines():
    _p = _line.split()
    for _i in range(1, len(_p), 2):
        OPCODES[(_p[0], _MODES[_p[_i]])] = int(_p[_i + 1], 16)
MNEMONICS = {m for m, _ in OPCODES}
MODE_LEN = {IMP: 1, ACC: 1, IMM: 2, ZP: 2, ZPX: 2, ZPY: 2, ABS: 3, ABX: 3,
            ABY: 3, IND: 3, IZX: 2, IZY: 2, REL: 2}

SCR = {}              # character -> code for .scr; see set_charmap


def set_charmap(order):
    """The characters .scr accepts, in the order of their codes."""
    SCR.clear()
    SCR.update((c, i) for i, c in enumerate(order))


class AsmError(Exception):
    pass


class Undefined(Exception):
    pass


_TOK = re.compile(r"\s*(\$[0-9A-Fa-f]+|%[01]+|\d+|'.'|@?[A-Za-z_]\w*|<<|>>|[-+*/&|^()<>~])")


class Expr:
    def __init__(self, text, lookup, pc):
        self.toks = []
        pos = 0
        text = text.strip()
        while pos < len(text):
            m = _TOK.match(text, pos)
            if not m:
                raise AsmError("bad expression: " + text)
            self.toks.append(m.group(1))
            pos = m.end()
        self.i = 0
        self.lookup = lookup
        self.pc = pc

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else None

    def take(self):
        t = self.peek()
        self.i += 1
        return t

    def value(self):
        v = self.top()
        if self.peek() is not None:
            raise AsmError("unexpected token " + self.peek())
        return v

    def top(self):
        if self.peek() == '<':
            self.take()
            return self.bor() & 0xFF
        if self.peek() == '>':
            self.take()
            return (self.bor() >> 8) & 0xFF
        return self.bor()

    def _bin(self, sub, ops):
        v = sub()
        while self.peek() in ops:
            op = self.take()
            r = sub()
            if op == '|': v |= r
            elif op == '^': v ^= r
            elif op == '&': v &= r
            elif op == '<<': v <<= r
            elif op == '>>': v >>= r
            elif op == '+': v += r
            elif op == '-': v -= r
            elif op == '*': v *= r
            elif op == '/': v //= r
        return v

    def bor(self): return self._bin(self.bxor, ('|',))
    def bxor(self): return self._bin(self.band, ('^',))
    def band(self): return self._bin(self.shift, ('&',))
    def shift(self): return self._bin(self.add, ('<<', '>>'))
    def add(self): return self._bin(self.mul, ('+', '-'))
    def mul(self): return self._bin(self.unary, ('*', '/'))

    def unary(self):
        t = self.peek()
        if t == '-':
            self.take()
            return -self.unary()
        if t == '~':
            self.take()
            return ~self.unary()
        return self.atom()

    def atom(self):
        t = self.take()
        if t is None:
            raise AsmError("unexpected end of expression")
        if t == '(':
            v = self.top()
            if self.take() != ')':
                raise AsmError("missing )")
            return v
        if t == '*':
            return self.pc
        if t[0] == '$':
            return int(t[1:], 16)
        if t[0] == '%':
            return int(t[1:], 2)
        if t[0].isdigit():
            return int(t)
        if t[0] == "'":
            return ord(t[1])
        return self.lookup(t)


def _strip_comment(s):
    out = []
    q = None
    i = 0
    while i < len(s):
        ch = s[i]
        if q:
            out.append(ch)
            if ch == q:
                q = None
        elif ch == '"':
            q = ch
            out.append(ch)
        elif ch == "'" and i + 2 < len(s) and s[i + 2] == "'":
            out.append(s[i:i + 3])
            i += 2
        elif ch == ';':
            break
        else:
            out.append(ch)
        i += 1
    return ''.join(out).rstrip()


def _split_args(s):
    args, cur, q = [], '', None
    for ch in s:
        if q:
            cur += ch
            if ch == q:
                q = None
        elif ch == '"':
            q = ch
            cur += ch
        elif ch == ',':
            args.append(cur.strip())
            cur = ''
        else:
            cur += ch
    if cur.strip():
        args.append(cur.strip())
    return args


class Assembler:
    def __init__(self):
        self.sym = {}
        self.defined = set()
        self.lines = []

    def load(self, path):
        base = os.path.dirname(path)
        with open(path, encoding='utf-8') as f:
            for n, raw in enumerate(f, 1):
                text = _strip_comment(raw.rstrip('\n'))
                m = re.match(r'\s*\.include\s+"([^"]+)"', text)
                if m:
                    inc = m.group(1)
                    cand = os.path.join(base, inc)
                    self.load(cand if os.path.exists(cand) else inc)
                elif text.strip():
                    self.lines.append((path, n, text))

    def assemble(self, path):
        self.load(path)
        sizes = {}
        for final in (False, True):
            self.out = bytearray()
            self.org = None
            self.pc = 0
            self.scope = ''
            for idx, (fn, n, text) in enumerate(self.lines):
                try:
                    self.do_line(idx, text, final, sizes)
                except (AsmError, Undefined) as e:
                    raise AsmError("%s:%d: %s\n    %s" % (fn, n, e, text))
        return self.org, bytes(self.out), self.sym

    def name(self, s):
        return self.scope + s if s[0] == '@' else s

    def ev(self, text):
        def lookup(nm):
            nm = self.name(nm)
            if nm not in self.sym:
                raise Undefined("undefined symbol " + nm)
            return self.sym[nm]
        return Expr(text, lookup, self.pc).value()

    def emit(self, *bs):
        for b in bs:
            self.out.append(b & 0xFF)
        self.pc += len(bs)

    def do_line(self, idx, text, final, sizes):
        s = text.strip()
        m = re.match(r'(@?[A-Za-z_]\w*):\s*(.*)$', s)
        if m:
            lab = m.group(1)
            if lab[0] != '@':
                self.scope = lab
            full = self.name(lab)
            if not final:
                if full in self.defined:
                    raise AsmError("%s is defined twice" % full)
                self.defined.add(full)
            if final and self.sym[full] != self.pc:
                raise AsmError("phase error at " + full)
            self.sym[full] = self.pc
            s = m.group(2).strip()
            if not s:
                return
        m = re.match(r'([A-Za-z_]\w*)\s*=\s*(.+)$', s)
        if m:
            nm = m.group(1)
            if not final:
                if nm in self.defined:
                    raise AsmError("%s is defined twice" % nm)
                self.defined.add(nm)
            try:
                self.sym[nm] = self.ev(m.group(2))
            except Undefined:
                if final:
                    raise
            return
        parts = s.split(None, 1)
        op = parts[0]
        arg = parts[1].strip() if len(parts) > 1 else ''
        if op[0] == '.':
            return self.directive(op.lower(), arg, final)
        mn = op.upper()
        if mn not in MNEMONICS:
            raise AsmError("unknown mnemonic " + op)
        mode, expr = self.parse_operand(mn, arg)
        val = None
        if expr is not None:
            try:
                val = self.ev(expr)
            except Undefined:
                if final:
                    raise
        if mode in (ZP, ZPX, ZPY):
            # choose zero page only if known small in pass 1 and encodable
            absmode = {ZP: ABS, ZPX: ABX, ZPY: ABY}[mode]
            if not final:
                use_zp = (val is not None and 0 <= val < 256 and (mn, mode) in OPCODES)
                sizes[idx] = use_zp
            if not sizes[idx]:
                mode = absmode
        if (mn, mode) not in OPCODES:
            raise AsmError("illegal addressing mode for " + mn)
        opc = OPCODES[(mn, mode)]
        ln = MODE_LEN[mode]
        if not final:
            self.emit(*([0] * ln))
            return
        if ln == 1:
            self.emit(opc)
        elif mode == REL:
            off = val - (self.pc + 2)
            if not -128 <= off <= 127:
                raise AsmError("branch out of range (%d)" % off)
            self.emit(opc, off)
        elif ln == 2:
            if not -128 <= val <= 255:
                raise AsmError("value out of range: %d" % val)
            self.emit(opc, val)
        else:
            if not 0 <= val <= 0xFFFF:
                raise AsmError("address out of range: %d" % val)
            self.emit(opc, val, val >> 8)

    def parse_operand(self, mn, arg):
        if not arg:
            return (ACC if (mn, ACC) in OPCODES else IMP), None
        if arg.upper() == 'A' and (mn, ACC) in OPCODES:
            return ACC, None
        if arg[0] == '#':
            return IMM, arg[1:]
        if (mn, REL) in OPCODES:
            return REL, arg
        m = re.match(r'\((.+),\s*[xX]\s*\)$', arg)
        if m:
            return IZX, m.group(1)
        m = re.match(r'\((.+)\)\s*,\s*[yY]$', arg)
        if m:
            return IZY, m.group(1)
        if mn == 'JMP':
            m = re.match(r'\((.+)\)$', arg)
            if m:
                return IND, m.group(1)
            return ABS, arg
        if mn == 'JSR':
            return ABS, arg
        m = re.match(r'(.+),\s*[xX]$', arg)
        if m:
            return ZPX, m.group(1)
        m = re.match(r'(.+),\s*[yY]$', arg)
        if m:
            return ZPY, m.group(1)
        return ZP, arg

    def directive(self, op, arg, final):
        if op == '.org':
            if self.org is not None:
                raise AsmError("only one .org supported")
            self.org = self.pc = self.ev(arg)
        elif op == '.byte':
            for a in _split_args(arg):
                if a.startswith('"'):
                    self.emit(*[ord(c) for c in a[1:-1]])
                else:
                    v = self.ev(a) if final else 0
                    if not -128 <= v <= 255:
                        raise AsmError(".byte value out of range: %d" % v)
                    self.emit(v)
        elif op == '.word':
            for a in _split_args(arg):
                v = self.ev(a) if final else 0
                if not -32768 <= v <= 0xFFFF:
                    raise AsmError(".word value out of range: %d" % v)
                self.emit(v, v >> 8)
        elif op == '.res':
            a = _split_args(arg)
            self.emit(*([self.ev(a[1]) if len(a) > 1 else 0] * self.ev(a[0])))
        elif op == '.scr':
            for c in arg.strip()[1:-1]:
                if c not in SCR:
                    raise AsmError("the game's font has no character %r" % c)
                self.emit(SCR[c])
        else:
            raise AsmError("unknown directive " + op)


def assemble_file(path):
    return Assembler().assemble(path)
