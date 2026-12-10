"""Work out which registers and shared scratch bytes every routine changes.

    python tools/scratch.py            list them
    python tools/scratch.py --check    compare with the "; Scratch:" notes in src/
    python tools/scratch.py --write    rewrite those notes

A routine is anything called with jsr.  Its flow is followed through
branches and jumps; a jsr or a jump to another routine adds everything that
one changes.  Only the registers and the bytes that several routines share
as scratch are reported (the pointers, tmp .. tmp+7 and the text cursor):
what a routine does to the game's own variables is in its description.
"""
import glob
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SHARED = ["ptr", "gptr", "sptr", "dptr", "mptr", "tcol", "tline"]
WRITE = {"STA", "STX", "STY", "INC", "DEC", "ASL", "LSR", "ROL", "ROR"}
REG = {"A": {"LDA", "ADC", "SBC", "AND", "ORA", "EOR", "PLA", "TXA", "TYA"},
       "X": {"LDX", "TAX", "INX", "DEX", "TSX"},
       "Y": {"LDY", "TAY", "INY", "DEY"}}
BRANCH = {"BCC", "BCS", "BEQ", "BNE", "BMI", "BPL", "BVC", "BVS"}
INDIRECT = re.compile(r"(blit|prime)")      # where the patched jumps can go


def sources():
    main = os.path.join(ROOT, "src", "bee.s")
    files = [main]
    for line in open(main, encoding="utf-8"):
        m = re.match(r'\s*\.include\s+"([^"]+)"', line)
        if m:
            files.append(os.path.normpath(os.path.join(ROOT, "src", m.group(1))))
    return files


def parse():
    """-> (instructions [(mnemonic, operand)], labels {name: index})"""
    ins, labels, scope = [], {}, ""
    for path in sources():
        for raw in open(path, encoding="utf-8"):
            s = raw.split(";")[0].strip()
            m = re.match(r"(@?[A-Za-z_]\w*):\s*(.*)$", s)
            if m:
                name = m.group(1)
                if name[0] == "@":
                    name = scope + name
                else:
                    scope = name
                labels[name] = len(ins)
                s = m.group(2)
            if not s or "=" in s.split()[0] or (len(s.split()) > 1 and s.split()[1] == "="):
                continue
            parts = s.split(None, 1)
            op = parts[0].upper()
            arg = parts[1].strip() if len(parts) > 1 else ""
            if arg.startswith("@"):
                arg = scope + arg
            ins.append((op, arg))
    return ins, labels


def target_of(arg):
    """The shared byte an operand names, or None."""
    if not arg or arg[0] in "#(" or arg.upper() == "A":
        return None
    arg = re.sub(r",\s*[xXyY]$", "", arg).replace(" ", "")
    m = re.match(r"(\w+)(?:\+(\d+))?$", arg)
    if not m:
        return None
    base, off = m.group(1), int(m.group(2) or 0)
    if base == "tmp":
        return "tmp+%d" % off
    return base if base in SHARED else None


def analyse():
    ins, labels = parse()
    routines = sorted({a for op, a in ins if op == "JSR"})
    indirect = [n for n in labels if INDIRECT.match(n)]
    own, calls = {}, {}
    for r in routines:
        seen, todo, ch, cl = set(), [labels[r]], set(), set()
        while todo:
            i = todo.pop()
            while i not in seen and i < len(ins):
                seen.add(i)
                op, arg = ins[i]
                for reg, ops in REG.items():
                    if op in ops or (reg == "A" and op in ("ASL", "LSR", "ROL", "ROR") and arg.upper() in ("", "A")):
                        ch.add(reg)
                if op in WRITE and target_of(arg):
                    ch.add(target_of(arg))
                if op == "JSR":
                    cl.add(arg)
                elif op == "JMP":
                    if INDIRECT.match(arg):     # a jump the renderer patches
                        todo += [labels[n] for n in indirect]
                    elif arg in routines and arg != r:
                        cl.add(arg)
                    else:
                        todo.append(labels[arg])
                    break
                elif op in BRANCH:
                    todo.append(labels[arg])
                elif op in ("RTS", "RTI", "BRK") or op.startswith("."):
                    break
                i += 1
        own[r], calls[r] = ch, cl
    changed = True
    while changed:
        changed = False
        for r in routines:
            for c in calls[r]:
                if not own[c] <= own[r]:
                    own[r] |= own[c]
                    changed = True
    return {r: describe(own[r]) for r in routines}


def describe(ch):
    out = [r for r in "AXY" if r in ch]
    text = " ".join(out) if out else "no registers"
    more = [v for v in SHARED if v in ch]
    t = sorted(int(v[4:]) for v in ch if v.startswith("tmp+"))
    runs = []
    for n in t:
        if runs and runs[-1][1] == n - 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    for a, b in runs:
        one = "tmp" if a == 0 else "tmp+%d" % a
        more.append(one if a == b else "%s..tmp+%d" % (one, b))
    return text + (", " + ", ".join(more) if more else "")


def notes(write):
    """Check (or rewrite) the '; Scratch:' line above every routine."""
    want = analyse()
    bad = []
    files = sorted(glob.glob(os.path.join(ROOT, "src", "*.s")))
    found = set()
    for path in files:
        lines = open(path, encoding="utf-8").read().split("\n")
        out = []
        for line in lines:
            m = re.match(r"([A-Za-z_]\w*):", line)
            if m and m.group(1) in want:
                name = m.group(1)
                found.add(name)
                note = "; Scratch: " + want[name]
                at = len(out) - 1               # the note goes above a closing rule
                if at >= 0 and re.match(r"; [-=]{20,}$", out[at]):
                    at -= 1
                if at >= 0 and out[at].startswith("; Scratch:"):
                    if out[at] != note:
                        bad.append("%s: says '%s', is '%s'" % (name, out[at][2:], note[2:]))
                        out[at] = note
                else:
                    bad.append("%s: no Scratch note" % name)
                    out.insert(at + 1, note)
            out.append(line)
        if write and out != lines:
            open(path, "w", encoding="utf-8", newline="\n").write("\n".join(out))
    bad += ["%s: not found in src/" % n for n in sorted(set(want) - found) if not INDIRECT.match(n)]
    return bad


if __name__ == "__main__":
    if "--write" in sys.argv:
        notes(True)
    elif "--check" in sys.argv:
        problems = notes(False)
        print("\n".join(problems) or "scratch notes ok")
        sys.exit(1 if problems else 0)
    else:
        for name, text in sorted(analyse().items()):
            print("%-14s %s" % (name, text))
