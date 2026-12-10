"""Note tables and tunes for HONEY RUN.

The Apple II speaker is a single bit that the program toggles itself, so a
note is a timed loop:  half period = 5 * pitch + 11 CPU cycles (see `tone`
in src/bee.s).  Notes are numbered in semitones from A4 = 1; 0 is a rest.
"""
CPU = 1020484
TICK = 60000          # CPU cycles in one tune tick (a sixteenth note)
BLIP = 4000           # length of one note of the in-game tune
NAMES = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
NNOTES = 28           # A4 .. C7


def note(name):
    if name == 'R':
        return 0
    semi = NAMES[name[0]] + (1 if '#' in name else 0)
    n = 12 * int(name[-1]) + semi - (12 * 4 + 9) + 1
    assert 1 <= n <= NNOTES, name
    return n


def tune(text):
    """'E5:2 G5:2 R:4' -> [note, ticks, ..., $FF]"""
    out = []
    for item in text.split():
        name, ticks = item.split(':')
        out += [note(name), int(ticks)]
    return out + [0xFF]


TITLE = """
E5:2 G5:2 C6:2 G5:2 E5:2 G5:2 C6:4   D6:2 C6:2 B5:2 A5:2 G5:4 R:4
F5:2 A5:2 D6:2 A5:2 F5:2 A5:2 D6:4   E6:2 D6:2 C6:2 B5:2 C6:4 R:4
G5:2 G5:2 A5:2 B5:2 C6:4 E6:4        D6:2 D6:2 C6:2 B5:2 A5:4 G5:4
A5:2 B5:2 C6:2 D6:2 E6:4 C6:4        D6:2 B5:2 G5:2 B5:2 C6:6 R:2
"""
START = "C5:1 E5:1 G5:1 C6:2"
DAYDONE = "G5:2 C6:2 E6:2 G6:4 E6:2 G6:6"
GAMEOVER = "E5:3 D5:3 C5:3 A4:6"
# in-game tune: one short note every fourth frame, looping
GAME = """C6 E6 G6 E6 C6 E6 G6 E6  A5 C6 E6 C6 A5 C6 E6 C6
          F5 A5 C6 A5 F5 A5 C6 A5  G5 B5 D6 B5 G5 B5 D6 G6"""


def tables():
    """Returns {label: bytes}."""
    pitch, ticks, blips = [0], [0], [0]
    for n in range(1, NNOTES + 1):
        f = 440.0 * 2 ** ((n - 1) / 12.0)
        half = CPU / (2 * f)
        p = int(round((half - 11) / 5))
        assert 1 <= p <= 255, n
        half = 5 * p + 11
        pitch.append(p)
        ticks.append(min(255, int(round(TICK / half))))
        blips.append(max(2, int(round(BLIP / half))))
    game = [note(x) for x in GAME.split()]
    return {
        "notep": pitch, "notect": ticks, "notecb": blips,
        "tune_title": tune(TITLE), "tune_start": tune(START),
        "tune_daydone": tune(DAYDONE), "tune_gameover": tune(GAMEOVER),
        "tune_game": game,
    }, len(game)
