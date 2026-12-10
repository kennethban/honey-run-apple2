"""Scripted gameplay checks for HONEY RUN using the test harness in emu.py.

    python tools/test_game.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from emu import Machine  # noqa: E402
from hires import render, line_addr  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "build", "shots")
os.makedirs(OUT, exist_ok=True)

sym = {}
for line in open(os.path.join(ROOT, "build", "honeyrun.sym")):
    v, name = line.split()
    sym[name] = int(v, 16)


CODE = open(os.path.join(ROOT, "build", "honeyrun.bin"), "rb").read()
# generated data, which must never change: the tile tables at the start of
# the program and everything after the code
TABLES = [(0x6003, sym['start']), (sym['tables'], sym['tables_end'])]


def machine(wait_for_title=True):
    """A machine with the program loaded, run up to the title page."""
    m = Machine()
    m.mem[0x6000:0x6000 + len(CODE)] = CODE
    m.pc = 0x6000
    while wait_for_title and m.mem[sym['tstate']] != 1:
        m.run(10 ** 9, 20_000)
    return m


def tables_intact(m):
    return all(bytes(m.mem[a:b]) == CODE[a - 0x6000:b - 0x6000] for a, b in TABLES)


def waiting_for_key(m):
    return sym['wk_l'] <= m.pc < sym['wk_r']


def boot(key='K', seed_cycles=0, held=None):
    m = machine()
    m.keydown = held
    m.run(10 ** 9, seed_cycles)
    m.key = ord(key) | 0x80
    frames(m, 2)
    return m


def frames(m, n, key=None):
    if key is not None:
        m.key = key | 0x80
    worst = 0
    for _ in range(n):
        start = m.cycles
        m.run(m.flips + 1, 6_000_000)
        worst = max(worst, m.cycles - start)
        assert not m.halt, m.halt
    return worst


def get(m, name, size=1):
    a = sym[name]
    return m.mem[a] | (m.mem[a + 1] << 8 if size == 2 else 0)


def put(m, name, val, size=1):
    a = sym[name]
    m.mem[a] = val & 0xFF
    if size == 2:
        m.mem[a + 1] = (val >> 8) & 0xFF


def place_bee(m, x, y):
    """Teleport the bee and let the camera catch up."""
    put(m, 'bxl', x, 2)
    put(m, 'by', y)
    put(m, 'bvx', 0)
    put(m, 'bvy', 0)
    put(m, 'vimp', 0)
    scroll = max(0, min(sym['MAXSCROLL'], (x - 105) // 14 * 2))
    put(m, 'scroll', scroll)
    put(m, 'scroll7', scroll * 7, 2)
    put(m, 'scrpx', scroll * 7, 2)
    put(m, 'phase', 0)
    for row in range(sym['ROWS']):              # what row_count would find
        base = sym['MAP'] + row * 256
        m.mem[sym['rowcnt'] + row] = sum(1 for c in range(scroll, scroll + 41) if m.mem[base + (c & 255)])


def no_enemies(m):
    for i in range(6):
        m.mem[sym['ETYPE'] + i] = 0
    put(m, 'spawntmr', 200)


def shot(m, name):
    render(m.mem, m.page).save(os.path.join(OUT, name + ".png"))


def score(m):
    a = sym['score']
    return int("%02X%02X%02X" % (m.mem[a + 2], m.mem[a + 1], m.mem[a]))


def test_collect_and_deposit():
    m = boot()
    no_enemies(m)
    nf = get(m, 'FNUM')
    assert nf > 10, nf
    # richest flower
    best = max(range(nf), key=lambda i: m.mem[sym['FNEC'] + i])
    col, row, nec = (m.mem[sym[t] + best] for t in ('FCOL', 'FROW', 'FNEC'))
    place_bee(m, col * 7, 16 + row * 8 + 2)
    frames(m, 8)
    shot(m, "t_collect")
    frames(m, 40)
    no_enemies(m)
    assert get(m, 'load') == nec, (get(m, 'load'), nec)
    assert m.mem[sym['FNEC'] + best] == 0
    shot(m, "t_bud")
    # second flower to top up, then home
    place_bee(m, 4 * 7 + 6, 16 + 13 * 8 + 4)
    frames(m, 40)
    shot(m, "t_deposit")
    assert get(m, 'load') == 0 and get(m, 'hive') == nec, (get(m, 'load'), get(m, 'hive'))
    assert score(m) == nec * 30, score(m)
    print("collect/deposit ok: nectar %d, score %d" % (nec, score(m)))


def test_day_complete():
    m = boot()
    no_enemies(m)
    put(m, 'hive', get(m, 'quota') - 1)
    put(m, 'load', 3)
    place_bee(m, 4 * 7 + 6, 16 + 13 * 8 + 4)
    for _ in range(40):
        m.run(m.flips + 1, 300_000)
        if waiting_for_key(m):
            break
    shot(m, "t_daydone")
    assert waiting_for_key(m), hex(m.pc)
    m.key = 0xA0
    frames(m, 3)
    assert get(m, 'day') == 2 and get(m, 'quota') == 16 and get(m, 'hive') == 0
    assert score(m) > 0
    shot(m, "t_day2")
    print("day complete ok: day 2, score %d" % score(m))


def test_death_and_game_over():
    m = boot()
    for life in (2, 1, 0):
        no_enemies(m)
        bx, by = get(m, 'bxl', 2), get(m, 'by')
        m.mem[sym['ETYPE']] = 1                 # a bird right on the bee
        m.mem[sym['EXL']] = (bx + 12) & 0xFF
        m.mem[sym['EXH']] = (bx + 12) >> 8
        m.mem[sym['EY']] = by
        m.mem[sym['EVX']] = 0xFB
        m.mem[sym['EVY']] = 1
        for i in range(40):
            m.run(m.flips + 1, 400_000)
            if i == 6 and life == 2:
                shot(m, "t_death")
            if get(m, 'lives') == life:
                break
        assert get(m, 'lives') == life, (get(m, 'lives'), life)
    for _ in range(100):                        # the game over tune plays first
        if waiting_for_key(m):
            break
        m.run(m.flips + 1, 50_000)
    assert waiting_for_key(m), hex(m.pc)
    shot(m, "t_gameover")
    print("death / game over ok")


def test_enemies_and_scroll():
    m = boot(seed_cycles=123457)
    put(m, 'level', 3)                          # allow wasps
    put(m, 'by', 40)                            # above the tree tops
    worst = frames(m, 1, 0x15)                  # fly right
    types = set()
    for f in range(440):
        worst = max(worst, frames(m, 1))
        put(m, 'dead', 0)                       # immortal for this test
        put(m, 'sun', 200)
        for i in range(6):
            types.add(m.mem[sym['ETYPE'] + i])
        if f in (60, 140, 220, 300, 439):
            shot(m, "t_run%03d" % f)
    assert get(m, 'scroll') == sym['MAXSCROLL'], get(m, 'scroll')
    assert sym['MAXBX'] - 4 <= get(m, 'bxl', 2) <= sym['MAXBX'], get(m, 'bxl', 2)
    assert {1, 2, 3} <= types, types
    frames(m, 1, 0x08)                          # and back left
    put(m, 'dead', 0)
    for f in range(480):
        worst = max(worst, frames(m, 1))
        put(m, 'dead', 0)
        put(m, 'sun', 200)
        if f in (30, 200):
            shot(m, "t_back%03d" % f)
    assert get(m, 'scroll') == 0 and get(m, 'bxl', 2) < 4, (get(m, 'scroll'), get(m, 'bxl', 2))
    assert tables_intact(m), "something wrote over the program's tables"
    print("scroll / enemies ok, worst frame %d cycles (%.1f fps)" % (worst, 1020484 / worst))


def test_joystick():
    m = boot('J')
    no_enemies(m)
    x0, y0 = get(m, 'bxl', 2), get(m, 'by')
    m.pdl = [255, 0]                            # right + up
    frames(m, 10)
    assert get(m, 'bxl', 2) == x0 + 40 and get(m, 'by') == y0 - 30, (get(m, 'bxl', 2), get(m, 'by'))
    m.pdl = [127, 127]
    frames(m, 5)
    assert get(m, 'bxl', 2) == x0 + 40
    m.pdl = [0, 255]
    frames(m, 4)
    assert get(m, 'bxl', 2) == x0 + 24 and get(m, 'bdir') == 1
    print("joystick ok")


def test_keys():
    """Arrows set a direction that sticks; up / down hops, or climbs while held."""
    m = boot(held=True)
    assert get(m, 'akd') == 1
    m.keydown = False
    no_enemies(m)
    frames(m, 2)
    x0, y0 = get(m, 'bxl', 2), get(m, 'by')
    m.keydown = True
    frames(m, 3, 0x15)                          # right arrow
    m.keydown = False
    frames(m, 3)                                # keeps going after release
    assert get(m, 'bxl', 2) == x0 + 24, get(m, 'bxl', 2)
    m.keydown = True
    frames(m, 10, ord('A'))                     # up held: climbs, still flying right
    assert get(m, 'by') == y0 - 30 and get(m, 'bxl', 2) >= x0 + 64, (get(m, 'by'), get(m, 'bxl', 2))
    m.keydown = False
    frames(m, 4)
    y1 = get(m, 'by')
    frames(m, 4)
    assert get(m, 'by') == y1 and y0 - 39 <= y1 <= y0 - 30, y1
    x1 = get(m, 'bxl', 2)
    frames(m, 4, 0x08)                          # left arrow reverses at once
    assert get(m, 'bxl', 2) < x1 and get(m, 'bdir') == 1
    frames(m, 2, 0x20)                          # space hovers
    x2 = get(m, 'bxl', 2)
    frames(m, 4)
    assert get(m, 'bxl', 2) == x2
    frames(m, 1, ord('A'))                      # a tap gives a short hop
    frames(m, 8)
    assert get(m, 'by') == y1 - 15, (get(m, 'by'), y1)
    m2 = boot()
    assert get(m2, 'akd') == 0
    print("keys ok")


def test_pages_match():
    """With nothing moving, both hi-res pages must end up identical."""
    m = boot()
    no_enemies(m)
    frames(m, 4)
    no_enemies(m)
    a = bytes(m.mem[0x2000:0x4000])
    b = bytes(m.mem[0x4000:0x6000])
    diff = sum(1 for i in range(0x2000) if a[i] != b[i])
    # only the bee's wing frame differs between consecutive frames
    assert diff < 40, diff
    print("page flip consistency ok (%d bytes differ: wing animation)" % diff)


def test_skill():
    """1, 2, 3 on the title choose the skill; it sets bees, quota, day length."""
    for key, lives, quota, sunframes, lvl in (('1', 4, 8, 10, 0), ('2', 3, 12, 8, 1), ('3', 3, 16, 6, 2)):
        m = machine()
        assert get(m, 'skill') == 1
        m.key = ord(key) | 0x80
        while m.key & 0x80:
            m.run(10 ** 9, 20_000)
        m.run(10 ** 9, 200_000)
        if key == '3':
            render(m.mem, m.page).save(os.path.join(OUT, "t_title_hard.png"))
        m.key = ord('K') | 0x80
        frames(m, 2)
        no_enemies(m)
        assert (get(m, 'lives'), get(m, 'quota'), get(m, 'level')) == (lives, quota, lvl), key
        s0 = get(m, 'sun')
        for _ in range(sunframes * 5):
            frames(m, 1)
            put(m, 'dead', 0)
        assert s0 - get(m, 'sun') == 5, (key, s0, get(m, 'sun'))
    print("skill ok")


def expected_playfield(m, tiles):
    """What the 160 playfield lines should hold for the current view, built
    straight from the tile map: {(line, byte column): 7 pixel bits}."""
    px = get(m, 'scrpx', 2)
    out = {}
    for row in range(20):
        for line in range(8):
            bits = [0] * 280
            for w in range(px // 7, min(256, px // 7 + 42)):
                b = tiles[m.mem[sym['MAP'] + row * 256 + w]][line]
                for q in range(7):
                    x = 7 * w + q - px
                    if 0 <= x < 280 and b >> q & 1:
                        bits[x] = 1
            for c in range(40):
                out[(16 + row * 8 + line, c)] = sum(bits[7 * c + q] << q for q in range(7))
    return out


def test_pixels():
    """Fly out and back with no enemies: every frame shown must match the
    tile map pixel for pixel, at all three scroll positions, everywhere
    except around the bee.  This is the check on the shifted blitters, the
    spill carry and the occupancy map."""
    m = boot(seed_cycles=4321)
    tiles = [[m.mem[sym['tl%d' % n] + i] for n in range(8)] for i in range(sym['NTILEID'])]
    put(m, 'by', 30)
    frames(m, 1, 0x15)
    seen = set()
    steps = set()
    last = 0
    for f in range(420):
        if f == 200:
            m.key = 0x88                        # turn round
        if f in (120, 320):
            m.key = 0xA0                        # hover for a while
        if f in (150, 350):
            m.key = 0x95 if f == 150 else 0x88
        no_enemies(m)
        frames(m, 1)
        put(m, 'dead', 0)
        put(m, 'sun', 200)
        px = get(m, 'scrpx', 2)
        steps.add(abs(px - last))
        last = px
        seen.add(get(m, 'phase'))
        base = 0x4000 if m.page else 0x2000
        bx, by = get(m, 'bxl', 2) - px, get(m, 'by')
        for (y, c), want in expected_playfield(m, tiles).items():
            if by <= y < by + 10 and bx // 7 - 1 <= c <= bx // 7 + 3:
                continue
            got = m.mem[line_addr(y) - 0x2000 + base + c] & 0x7F
            assert got == want, "frame %d line %d column %d: %02X, expected %02X (phase %d)" % (
                f, y, c, got, want, get(m, 'phase'))
    assert seen == {0, 1, 2} and steps <= {0, 4, 6, 8, 10}, (seen, steps)
    print("pixels ok: 420 frames match the map at all three scroll positions")


def test_thread_cleanup():
    """A spider's thread must not stay on screen after the bee is lost."""
    m = boot()
    no_enemies(m)
    put(m, 'by', 150)
    frames(m, 2)
    m.mem[sym['ETYPE']] = 3                     # a spider well away from the bee
    m.mem[sym['EXL']] = 210
    m.mem[sym['EXH']] = 0
    m.mem[sym['EY']] = 100
    m.mem[sym['EVX']] = 0
    m.mem[sym['EVY']] = 2
    frames(m, 4)
    col = 30
    def dots():
        return sum(1 for pg in (0x2000, 0x4000) for y in range(16, 60, 2)
                   if m.mem[line_addr(y) - 0x2000 + pg + col] or m.mem[line_addr(y) - 0x2000 + pg + col + 1])
    assert dots() > 10, dots()
    put(m, 'dead', 1)
    for _ in range(60):
        frames(m, 1)
        no_enemies(m)
    assert get(m, 'lives') == 2
    assert dots() == 0, dots()
    print("thread cleanup ok")


def test_caught_while_filling_hive():
    """Meeting the quota on the frame the bee is caught still ends the day."""
    m = boot()
    no_enemies(m)
    put(m, 'hive', get(m, 'quota'))             # both flags set by the same frame
    put(m, 'daydone', 1)
    put(m, 'dead', 1)
    for _ in range(200):
        m.run(m.flips + 1, 300_000)
        if waiting_for_key(m):
            break
    assert waiting_for_key(m), hex(m.pc)
    m.key = 0xA0
    frames(m, 3)
    assert get(m, 'day') == 2 and get(m, 'lives') == 3, (get(m, 'day'), get(m, 'lives'))
    print("caught while filling the hive ok")


def test_meadows_have_enough_nectar():
    """Every generated meadow holds the quota and 8 to spare."""
    m = boot()
    worst = 999
    for i in range(40):
        put(m, 'seed', 1 + i * 1637, 2)
        put(m, 'level', 7)
        put(m, 'quota', 40)
        m.mem[0x1F0:0x1F4] = bytes([0x20, sym['gen_world'] & 255, sym['gen_world'] >> 8, 0x02])
        m.pc, m.halt = 0x1F0, None
        m.run(10 ** 9, 30_000_000)
        assert m.pc in (0x1F3, 0x1F4), hex(m.pc)
        n = get(m, 'FNUM')
        worst = min(worst, sum(m.mem[sym['FNEC'] + j] for j in range(n)))
    assert worst >= 48, worst
    print("meadows ok: least nectar in 40 hard meadows = %d (quota 40)" % worst)


def find_tile(m, lo, hi, rows=range(20), cols=range(30, 200)):
    """First map cell (column, row) holding a tile id in lo..hi-1."""
    for c in cols:
        for r in rows:
            if lo <= m.mem[sym['MAP'] + r * 256 + c] < hi:
                return c, r
    raise AssertionError("no such tile")


def test_trees_block():
    """A trunk stops the bee; it can go no further right than the tree."""
    m = boot()
    no_enemies(m)
    col, row = find_tile(m, sym['T_TRUNK'], sym['T_CANOPY'], rows=range(14, 18))
    place_bee(m, col * 7 - 60, 16 + row * 8)
    frames(m, 1, 0x15)
    for _ in range(40):
        frames(m, 1)
        no_enemies(m)
        put(m, 'sun', 200)
    x = get(m, 'bxl', 2)
    assert col * 7 - 20 <= x <= col * 7 - 7, (x, col * 7)
    assert get(m, 'lives') == 3
    print("trees ok: stopped at x=%d by the trunk at x=%d" % (x, col * 7))


def test_flytrap_and_sunset():
    """Touching a flytrap costs a bee; so does the sun going down."""
    m = boot()
    no_enemies(m)
    col, row = 60, 6                            # plant a trap in mid-air
    m.mem[sym['MAP'] + row * 256 + col] = sym['T_TRAP'] | (col & 1)
    place_bee(m, col * 7 - 7, 16 + row * 8 - 2)
    for _ in range(80):
        frames(m, 1)
        no_enemies(m)
        if get(m, 'lives') == 2:
            break
    assert get(m, 'lives') == 2, "the flytrap did nothing"
    frames(m, 3)
    no_enemies(m)
    put(m, 'sun', 1)
    put(m, 'suntick', 0)
    for _ in range(80):
        frames(m, 1)
        no_enemies(m)
        if get(m, 'lives') == 1:
            break
    assert get(m, 'lives') == 1, "sunset did nothing"
    frames(m, 2)
    assert get(m, 'sun') > 250, get(m, 'sun')  # a new flight gets a full day
    print("flytrap / sunset ok")


def test_bonus_and_caps():
    """Daylight left is worth 100 points per 16 units; the quota stops at 40
    and the level at 7."""
    m = boot()
    no_enemies(m)
    put(m, 'day', 12)
    put(m, 'quota', 40)
    put(m, 'hive', 39)
    put(m, 'load', 1)
    put(m, 'sun', 170)
    place_bee(m, 4 * 7 + 6, 16 + 13 * 8 + 4)
    for _ in range(40):
        m.run(m.flips + 1, 300_000)
        if waiting_for_key(m):
            break
    assert waiting_for_key(m), hex(m.pc)
    assert score(m) == 20 + 100 * (get(m, 'sun') // 16) == 1020, score(m)
    m.key = 0xA0
    frames(m, 3)
    assert (get(m, 'day'), get(m, 'quota'), get(m, 'level')) == (13, 40, 7)
    print("bonus / caps ok")


def test_pause_and_sound_key():
    """Esc stops the game until a key is pressed; S steps the sound setting."""
    m = boot()
    no_enemies(m)
    frames(m, 2)
    m.key = 0x9B
    m.run(m.flips + 3, 400_000)
    assert waiting_for_key(m), hex(m.pc)
    flips = m.flips
    m.run(m.flips + 1, 400_000)
    assert m.flips == flips and waiting_for_key(m)
    frames(m, 2, 0xA0)
    assert not waiting_for_key(m)
    seen = []
    for _ in range(3):
        frames(m, 2, ord('S'))
        seen.append(get(m, 'sndon'))
    assert seen == [1, 0, 2], seen
    print("pause / sound key ok")


def test_flower_shows_nectar():
    """A flower always looks like what it holds: each unit taken turns it
    into the next poorer kind, and the last one into a bud."""
    m = boot()
    no_enemies(m)
    nf = get(m, 'FNUM')
    best = max(range(nf), key=lambda i: m.mem[sym['FNEC'] + i])
    col, row, nec = (m.mem[sym[t] + best] for t in ('FCOL', 'FROW', 'FNEC'))
    assert nec >= 3, nec

    def kind():
        ids = [m.mem[sym['MAP'] + (row + dy) * 256 + col + dx] for dy in (0, 1) for dx in (0, 1)]
        first = ids[0] - (col & 1)
        assert ids == [first + 2 * i + ((col + i) & 1) for i in range(4)], ids
        return first

    assert kind() == sym['T_BLOSSOM'] + 8 * (nec - 1)
    place_bee(m, col * 7, 16 + row * 8 + 2)
    seen = []
    for _ in range(40):
        frames(m, 1)
        no_enemies(m)
        left = m.mem[sym['FNEC'] + best]
        assert kind() == (sym['T_BLOSSOM'] + 8 * (left - 1) if left else sym['T_BUD']), (left, kind())
        if left not in seen:
            seen.append(left)
    assert seen[-1] == 0 and len(seen) >= nec, seen
    print("flower shows its nectar ok: %s" % seen)


def test_sparks():
    """Sparks fly when the bee is caught, and nothing of them is left behind."""
    m = boot(seed_cycles=4321)
    no_enemies(m)
    tiles = [[m.mem[sym['tl%d' % n] + i] for n in range(8)] for i in range(sym['NTILEID'])]
    col, row = find_tile(m, sym['T_BLOSSOM'], sym['T_TRAP'], cols=range(60, 120))
    place_bee(m, col * 7 - 28, 16 + row * 8 - 30)
    frames(m, 3)
    no_enemies(m)
    bx, by = get(m, 'bxl', 2) - get(m, 'scrpx', 2), get(m, 'by')
    put(m, 'dead', 1)
    most = 0
    for f in range(1, 13):
        frames(m, 1)
        no_enemies(m)
        base = 0x4000 if m.page else 0x2000
        beey = get(m, 'by')
        extra = 0                               # lit bytes that are neither map nor bee
        for (y, c), want in expected_playfield(m, tiles).items():
            if beey - 8 <= y < beey + 10 and bx // 7 - 1 <= c <= bx // 7 + 3:
                continue
            if m.mem[line_addr(y) - 0x2000 + base + c] & 0x7F != want:
                extra += 1
        most = max(most, extra)
        if f == 3:
            shot(m, "t_sparks")
            assert extra >= 12, extra           # 6 sparks of 3 lines, some hidden by the bee
        if f >= 10:
            assert extra == 0, (f, extra)       # gone from both pages
    assert get(m, 'lives') == 3                 # (lost only after the 12th frame)
    frames(m, 2)
    assert get(m, 'lives') == 2 and tables_intact(m)
    def panel():                                # the two text lines at the top
        return [bytes(m.mem[line_addr(y) - 0x2000 + pg + c] for y in range(16) for c in range(40))
                for pg in (0x2000, 0x4000)]
    put(m, 'by', 18)                            # caught at the very top: sparks going
    frames(m, 2)                                # up are clipped, not drawn on the panel
    before = panel()
    put(m, 'dead', 1)
    for f in range(8):
        frames(m, 1)
        assert panel() == before, f
    print("sparks ok: up to %d screen bytes lit, none left behind" % most)


def test_even_pace():
    """Scrolling frames take the same time at all three scroll positions
    (to within 1.5%): that is what the padding in render is tuned for."""
    m = boot(seed_cycles=4321)
    put(m, 'by', 30)
    frames(m, 1, 0x15)
    t = {0: [], 1: [], 2: []}
    for _ in range(300):
        c0 = m.cycles
        frames(m, 1)
        put(m, 'dead', 0)
        put(m, 'sun', 200)
        t[get(m, 'phase')].append(m.cycles - c0)
    avg = [sum(v) // len(v) for v in t.values()]
    assert max(avg) - min(avg) < 0.015 * min(avg), avg
    print("even pace ok: %d / %d / %d cycles (%.1f fps)" % (*avg, 1020484 * 3 / sum(avg)))


def test_layout():
    """No table the blitters index crosses a memory page, and no occupancy
    row does either: each crossing would cost a cycle on every access."""
    n = sym['NTILEID']
    names = ['tl%d' % i for i in range(8)] + ['tf4', 'tf1'] +             ['t%s%d_%d' % (k, s, i) for k in 'rq' for s in (4, 1) for i in range(8)]
    for name in names:
        assert sym[name] >> 8 == (sym[name] + n - 1) >> 8, name
    for i in range(2 * sym['ROWS']):
        a = m_occ(i)
        assert a >> 8 == (a + 39) >> 8, hex(a)
        assert 0x0400 <= a < 0x0800 or 0x1C00 <= a < 0x1D00 or 0x1E00 <= a < 0x2000, hex(a)
    assert len({m_occ(i) for i in range(2 * sym['ROWS'])}) == 2 * sym['ROWS']
    print("layout ok")


def m_occ(i):
    return CODE[sym['occlo'] - 0x6000 + i] | CODE[sym['occhi'] - 0x6000 + i] << 8


def test_scratch_notes():
    """The 'Scratch:' note above every routine matches what the code does."""
    import scratch
    problems = scratch.notes(False)
    assert not problems, problems
    print("scratch notes ok")


def test_title_and_demo():
    """Left alone, the title tune plays twice and the game plays itself."""
    m = machine(wait_for_title=False)
    while m.mem[sym['tstate']] != 1:
        m.run(10 ** 9, 20_000)
    render(m.mem, m.page).save(os.path.join(ROOT, "docs", "title.png"))
    start = m.cycles
    while m.mem[sym['demo']] != 1:
        m.run(10 ** 9, 100_000)
        assert m.cycles - start < 40_000_000
    print("title tune: %.1f s for two rounds, %d speaker clicks" % ((m.cycles - start) / 1020484, m.spk))
    assert m.spk > 5000
    best_load = best_hive = far = 0
    for f in range(900):
        frames(m, 1)
        put(m, 'dead', 0)                       # keep it alive to see the whole routine
        best_load = max(best_load, get(m, 'load'))
        best_hive = max(best_hive, get(m, 'hive'))
        far = max(far, get(m, 'bxl', 2))
        if f in (40, 200, 400):
            shot(m, "t_demo%03d" % f)
    assert get(m, 'demo') == 1
    assert best_load >= 6 and best_hive >= 6, (best_load, best_hive)
    print("demo ok: carried %d, banked %d, flew out to x=%d" % (best_load, best_hive, far))
    m.key = ord('K') | 0x80                     # a key ends the demo; K starts a game
    for _ in range(400):
        m.run(m.flips + 1, 100_000)
        if get(m, 'demo') == 0 and m.mem[sym['tstate']] == 0 and m.flips > 5:
            break
    frames(m, 3)
    assert get(m, 'demo') == 0 and get(m, 'lives') == 3 and get(m, 'hive') == 0
    print("demo -> game ok")


if __name__ == "__main__":
    test_title_and_demo()
    test_skill()
    test_pages_match()
    test_pixels()
    test_thread_cleanup()
    test_caught_while_filling_hive()
    test_meadows_have_enough_nectar()
    test_collect_and_deposit()
    test_day_complete()
    test_death_and_game_over()
    test_joystick()
    test_keys()
    test_enemies_and_scroll()
    test_trees_block()
    test_flytrap_and_sunset()
    test_bonus_and_caps()
    test_pause_and_sound_key()
    test_flower_shows_nectar()
    test_sparks()
    test_even_pace()
    test_layout()
    test_scratch_notes()
    print("ALL OK")
