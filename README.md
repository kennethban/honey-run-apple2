# Honey Run

A side-scrolling game for the Apple II+ (48K), written in 6502 machine language.
You are a bee: leave the hive, fly right across the meadow, gather nectar from
flowers and carry it home before the sun goes down.

![A flight: gathering nectar, a spider on its thread, and a caught bee](docs/gameplay.gif)

| Title page | In the meadow |
| --- | --- |
| ![Title page](docs/title.png) | ![In the meadow](docs/screenshot.png) |

The animation and pictures are frames from the real program, run in the
project's own 6502 simulator (so the animation's speed is approximate).

## Running it

`honeyrun.dsk` is a self-booting 5.25" disk image (no DOS on it).

- **AppleWin (Windows):** set the machine to Apple II+ or IIe, put `honeyrun.dsk`
  in drive 1 and restart the emulated machine.
- **In a browser:** open <https://www.scullinsteel.com/apple2/>, click the folder
  icon for Disk 1, choose `honeyrun.dsk` and press Open.
- **Real hardware:** write the image to a floppy (e.g. with ADTPro) or use a
  floppy emulator.

## Playing

| Key | Action |
| --- | --- |
| `1` / `2` / `3` on the title | skill: easy / normal / hard |
| `K` / `J` on the title | play with keyboard / joystick |
| `A`, `Z` (or `I`, `M`, IIe up/down arrows) | fly up / down: tap for a short hop, hold to keep going |
| `←`, `→` (or `J`, `K`) | fly left / right (keeps going; the other arrow reverses) |
| `Space` | hover |
| `Esc` | pause (any key resumes) |
| `S` | sound: music and effects / effects only / silent |

The Apple II keyboard only reports the last key pressed, never two at once, so
for a diagonal press an arrow and then `A` or `Z`. Holding `A` / `Z` to keep
climbing or diving needs a machine that reports a held key (Apple IIe and
later, and the browser emulator above); on a real II+ they give short hops.

- Hover over a flower head to draw nectar, one unit every few frames. The bee
  carries up to 8 units (the LOAD meter). An emptied flower closes into a bud.
- Flowers further from the hive are richer: white 1, violet 2, orange 3, blue 4.
  A flower always shows what it still holds: each unit taken turns it into the
  next poorer kind, and the last one closes it into a bud.
- Each unit of nectar scores 10 points when you gather it and 20 more when you
  bank it at the hive (hover over the hive to unload). Fill the hive to
  its quota (HIVE 00/12) to finish the day; remaining daylight is a bonus.
- Each day brings a new meadow, a bigger quota and faster, more frequent enemies.
- Birds cross the screen, spiders bob up and down on a thread, wasps (from
  day 2) chase you until they tire, and flytraps (from day 2) look like flowers
  with green jaws. Touching any of them, or being out when the SUN meter runs
  out, costs a bee. Trees are solid: fly over them.

Skill changes how a game starts and how fast it gets harder:

| | Easy | Normal | Hard |
| --- | --- | --- | --- |
| Bees | 4 | 3 | 3 |
| First day's quota | 8 | 12 | 16 |
| Length of the day | 25% longer | normal | 25% shorter |
| Enemy speed and numbers | one day behind | normal | one day ahead |
| Wasps and flytraps appear | day 3 | day 2 | day 1 |

The title page plays a tune. Leave it alone for two rounds (about 16 seconds)
and the game plays itself as a demo; any key returns to the title, and `K` or
`J` starts a game straight away.

## How it works

**[Read the illustrated guide](https://kennethban.github.io/honey-run-apple2/)**:
19 sections with interactive diagrams (page flipping, the tile map, scrolling,
sprites, collision, sound and more). Its source is
[docs/architecture.html](docs/architecture.html). The program's source is in
[src/](src/) (start at [src/bee.s](src/bee.s)), with a note above every routine. In short:

- **Page flipping.** Each frame is drawn on the hidden hi-res page and shown
  with one soft-switch access, so nothing is ever seen half-drawn.
- **Fine scrolling from a tile map.** The world is 256 columns of 7-pixel-wide
  tiles. The view moves in steps of 4, 4 and 6 pixels (three positions in every
  14 pixels), one step per frame (two while the view catches up after a turn), and the bee is carried along so it stays put
  on screen. Hi-res colour depends on whether a pixel column is even or odd, so
  every tile is stored in an even-column and an odd-column version, and moving
  by even amounts keeps the colours steady.
- **Pre-shifted tiles, no shifting at run time.** For the two in-between
  positions each tile is stored already split into the part that stays in its
  own screen byte and the part that spills into the byte on its left. Rows are
  drawn right to left and the spill is carried along in zero page, so every
  screen byte is written once and never read back.
- **Occupancy map.** One byte per screen cell and page records whether anything
  was drawn there, so only cells that really need it are cleared; there is no
  full-screen or full-row erase.
- **Sound.** The speaker is a single bit that the program toggles itself, so a
  note is a timed loop and nothing else can run while it sounds. The title
  tune and the jingles (day start, hive full, game over) pause the action; the
  in-game tune is one very short note every fourth frame. Notes and tunes are
  written as text in [tools/sound.py](tools/sound.py).
- **Demo.** A small autopilot cruises above the tree tops, drops onto the
  nearest flower that still has nectar, and flies home once it carries six.
- **Pre-shifted masked sprites.** Each sprite frame is stored in 7 shifts
  (2-pixel steps, which also keeps its colours right), with lookup tables
  replacing division by 7.
- **Sparks.** When the bee is caught, six sparks fly out as it tumbles. They are
  plotted from bit patterns, not stored images, and are erased for free by the
  occupancy map.
- **Page boundaries.** A 6502 indexed read costs an extra cycle when it crosses
  a 256-byte page. The tile tables are placed one per page at the start of the
  program (sprite images fill the gaps), and the occupancy rows six to a page,
  so the hot loops never pay it. The test suite checks this.

Measured speed is about 22 frames per second while scrolling on a 1 MHz machine
(dipping to about 15 on frames with a sound effect), depending
on how much is on screen. The three scroll positions take different times to
draw, so the quicker ones wait a little to keep the scroll evenly paced.

## Building

Needs Python 3 with Pillow; no other tools.

```
python build.py
```

| File | Purpose |
| --- | --- |
| `src/bee.s` | constants, zero-page variables, and the list of files below |
| `src/main.s` | start-up, main loop, new game / day / flight |
| `src/render.s` | background rows, sprites, threads, page flip |
| `src/input.s` | keyboard and joystick |
| `src/player.s` | the bee: movement, solid tiles, camera, scrolling |
| `src/rules.s` | flowers, hive, flytraps, score, daylight |
| `src/enemies.s` | birds, wasps, spiders |
| `src/world.s` | meadow generation, random numbers |
| `src/sound.s` | tones, tunes, in-game music |
| `src/demo.s` | the self-playing bee |
| `src/text.s` | text and the status panel |
| `src/title.s` | title page and all strings |
| `src/boot.s` | boot sector: loads the game using the Disk II ROM's read routine |
| `tools/gfx.py` | all the art (as text) and the table / code generator |
| `tools/sound.py` | note table and tunes |
| `tools/hires.py` | hi-res line addresses and a screen-to-PNG renderer for the tests |
| `tools/asm6502.py` | a small 6502 assembler |
| `tools/emu.py`, `tools/test_game.py` | a 6502 test harness and scripted gameplay checks |
| `tools/scratch.py` | works out which registers and work bytes each routine changes; writes and checks the `Scratch:` notes in the source |
| `build.py` | builds everything into `honeyrun.dsk` |

To change the art, edit the text pictures in `tools/gfx.py` and rebuild;
`build/art_preview.png` shows every tile and sprite. `python tools/test_game.py`
plays through collecting, depositing, dying, finishing a day and a full flight
out and back, and saves screenshots to `build/shots/`.

## License

MIT. See [LICENSE](LICENSE).
