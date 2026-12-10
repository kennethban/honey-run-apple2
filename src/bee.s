; ============================================================
;  HONEY RUN  -  for the Apple II+ (48K), 6502 machine language
;
;  A bee leaves its hive, flies right over a scrolling meadow,
;  gathers nectar from flowers and carries it home before dark.
;
;  Graphics techniques
;   * Page flipping: every frame is drawn on the hidden hi-res
;     page and then shown with a single soft-switch access.
;   * Fine scrolling without bit shifting at run time: the view
;     moves 4, 4 and 6 pixels (three positions in every 14
;     pixels, which keeps the hi-res colours where they are).
;     The background is a tile map; every tile is stored in an
;     even-column and an odd-column version, and each of those
;     also pre-shifted for the two in-between positions.
;   * One pass per row, right to left: the part of a tile that
;     spills into the next byte is carried along in zero page,
;     so every screen byte is written once, with no read-back.
;   * Occupancy map: one byte per screen cell and page says
;     whether anything was drawn there, so only cells that
;     really need it are cleared.
;   * Pre-shifted, masked sprites (7 shifts each) with tables
;     for the divide / modulo by 7.
;
;  Sound: the speaker is one bit that the program toggles, so a
;  note is a timed loop and nothing else runs while it sounds.
;  The title tune and the jingles simply stop the action; the
;  in-game tune is one very short note every fourth frame.
;
;  Memory map
;   $0000-$008F  zero page variables (listed below)
;   $0300-$0397  enemy table, spider thread records, row tables,
;                sparks
;   $0400-$07FF  occupancy maps (this is the text screen's memory,
;                which is never shown); they continue at $1C00
;   $0800-$1BFF  tile map, 20 rows x 256 columns, one page per row
;   $1C00-$1CFF  occupancy maps, continued
;   $1D00-$1DBF  flower table (column, row, nectar left)
;   $1E00-$1FFF  occupancy maps, continued
;   $2000-$3FFF  hi-res page 1      $4000-$5FFF  hi-res page 2
;   $6000-       a jump to the start; the tile tables, each kept
;                inside one memory page (build/gen_hot.s); the
;                program; the other tables and art (build/gen_data.s)
;
;  How to read the source
;   This file holds the constants and the zero-page variables, and
;   then includes one file per part of the game (the list is at the
;   end), in the order the game runs: start-up and the main loop,
;   the renderer, input, the bee, the rules, the enemies, world
;   generation, sound, the demo, text, and the title page.
;   Every routine starts with a note saying what it does and what
;   it expects in A / X / Y or in zero page.  A "Scratch:" line
;   lists the registers and shared work bytes (the pointers, tmp
;   and the text cursor) it changes, counting everything it calls;
;   those lines are generated and checked by tools/scratch.py.
;   docs/architecture.html explains the ideas with diagrams.
;
;  Conventions
;   * World x is in pixels, 16 bit, 0 at the left end of the meadow.
;     Screen x = world x - scrpx.  y is always a screen line (0-191);
;     the world does not scroll vertically.
;   * The playfield is 20 rows of 8 lines, starting at line 16.
;     Lines 0-15 are the status panel, lines 176-191 the ground.
;   * A "cell" is one screen byte (7 pixels) wide and one row high.
;   * Labels with a short prefix (r_, ds_, mb_ ...) are local to the
;     routine they follow.
; ============================================================

        .include "../build/gen_equ.s"

; ---- Apple II soft switches (reading or writing the address acts)
KBD     = $C000                 ; last key pressed; bit 7 set = a new key
KBDSTRB = $C010                 ; any access clears bit 7 of KBD
                                ; (IIe: reading it also returns bit 7 =
                                ; "a key is being held down")
SPKR    = $C030                 ; each access moves the speaker cone once
TXTCLR  = $C050                 ; graphics, not text
MIXCLR  = $C052                 ; full screen, no 4 text lines
LOWSCR  = $C054                 ; show page 1
HISCR   = $C055                 ; show page 2
HIRES   = $C057                 ; hi-res, not lo-res
BUTN0   = $C061                 ; bit 7 = joystick button 0 down
PADDL0  = $C064                 ; bit 7 = paddle 0 timer still running
PTRIG   = $C070                 ; start both paddle timers

; ---- tables outside the program
FCOL    = $1D00                 ; flowers: map column of the blossom
FROW    = $1D40                 ;          map row of the blossom
FNEC    = $1D80                 ;          units of nectar left

NENT    = 6                     ; enemy slots, one byte per slot in each:
ETYPE   = $0300                 ; 0 none, 1 bird, 2 wasp, 3 spider
EXL     = $0308                 ; world x, low
EXH     = $0310                 ; world x, high
EY      = $0318                 ; screen line
EVX     = $0320                 ; x speed, signed pixels per frame
EVY     = $0328                 ; y speed
ETMR    = $0330                 ; wasp: frames of chasing left
THN     = $0340                 ; spider threads drawn on each page (2 bytes)
THCOL   = $0342                 ; their byte column  (2 per page)
THEND   = $0346                 ; their last line    (2 per page)
rowcnt  = $0350                 ; per row: tiles in the 41 map columns in view
rowdirty = $0364                ; per page and row: anything drawn there?
SPX     = $038C                 ; sparks: screen x / 2   (6 bytes)
SPY     = $0392                 ;         line, before the fall is added

BOOTSLOT = $2B                  ; left by the Disk II boot ROM: slot * 16
                                ; (read once in start, before the game
                                ; uses the same byte for "lives")

; ---- the size of the world.  tools/gfx.py supplies MAP (address of the
;      tile map) and the C_ character codes; everything else follows
;      from the numbers here.
CAP     = 8                     ; nectar the bee can carry
ROWS    = 20                    ; playfield rows
MAPW    = 256                   ; map columns (one page per row)
VIEWW   = 40                    ; cells across the screen
MAXSCROLL = MAPW-VIEWW          ; last value of scroll (216)
MAXBX   = MAPW*7-13             ; the bee's world x stops here (1779)
GROUNDROW = ROWS-1              ; map row of the grass tufts
STEMROW = ROWS-3                ; a flower with no stem has its blossom here
TITLEROWS = 12                  ; map rows blanked behind the title text

; ---- zero page ----
; pointers
ptr     = $00                   ; general: strings, map rows, clearing
gptr    = $02                   ; font glyph / logo source
sptr    = $06                   ; screen line being written
dptr    = $08                   ; sprite image data (or 2nd page line)
mptr    = $0A                   ; sprite mask data
; display
page    = $0E                   ; page being drawn: 0 = page 1, 1 = page 2
pagex   = $0F                   ; $00 / $60, EORed into a line's high byte
                                ; to turn a page 1 address into page 2
pagerow = $10                   ; 0 / 20, added to a row to index occlo/occhi
scroll  = $11                   ; left map column on screen
scroll7 = $12                   ; scroll * 7 (16 bit), for tile lookups
scol    = $14                   ; sprite: first screen byte column (signed)
row     = $18                   ; row being drawn
tmp     = $19                   ; 8 bytes of scratch, tmp .. tmp+7
; the bee
bxl     = $21                   ; world x (pixels, 16 bit)
bxh     = $22
by      = $23                   ; screen line of its top
bvx     = $24                   ; x speed: -4, 0, +4
bvy     = $25                   ; y speed: -3, 0, +3
bdir    = $26                   ; 0 facing right, 1 facing left
vimp    = $27                   ; frames left of an up / down hop
; game state
load    = $28                   ; nectar carried (0-8)
hive    = $29                   ; nectar banked today
quota   = $2A                   ; nectar needed today
lives   = $2B
day     = $2C
sun     = $2D                   ; daylight left, 255 down to 0
suntick = $2E                   ; frames since sun last dropped
score   = $2F                   ; 3 bytes BCD, low first
seed    = $32                   ; random number generator (16 bit)
frame   = $34                   ; frame counter, drives animation
joymode = $35                   ; 1 = joystick, 0 = keyboard
sndon   = $36                   ; 2 music + effects, 1 effects, 0 silent
colltmr = $37                   ; frames spent over a flower / the hive
spawntmr = $38                  ; frames until the next enemy appears
dead    = $39                   ; set by anything that kills the bee
daydone = $3A                   ; set when the hive reaches its quota
; sprite drawing
sprpx   = $3B                   ; sprite screen x + 28 (16 bit)
spry    = $3D                   ; sprite top line
sw      = $3E                   ; width in bytes
sh      = $3F                   ; height in lines
c0      = $40                   ; first / one past last byte of the sprite
c1      = $41                   ; that is on screen (clipping)
sext    = $42                   ; $FF if scol is negative, else 0
eidx    = $43                   ; enemy slot being handled
fidx    = $44                   ; flower being handled
dcount  = $45                   ; frames left of the death tumble
tonep   = $46                   ; pitch of the note being played
; text
tcol    = $47                   ; text byte column
tline   = $48                   ; text top line
mval    = $49                   ; meter value
mi      = $4A                   ; index into the string being printed
ti      = $4B                   ; small counter (meters, title)
; tile lookups and world building
tcw     = $4C                   ; tile_at: map column found
trow    = $4D                   ; tile_at: map row found
stile   = $4E                   ; stamp: tile id
stw     = $4F                   ; stamp: width in tiles
sth     = $50                   ; stamp: height in tiles
scolw   = $51                   ; stamp: map column
srow    = $52                   ; stamp: map row
gcol    = $53                   ; gen_world: column being filled
grow    = $54                   ; gen_world: row
gh      = $55                   ; gen_world: height / gap
gt      = $56                   ; gen_world: flower type
spawnbase = $57                 ; shortest gap between enemies, frames
birdspd = $58                   ; bird speed, pixels per frame
; scrolling
scrpx   = $59                   ; left edge of the view in world pixels (16 bit)
phase   = $5B                   ; 0,1,2: view is scroll*7 + 0, 4, 1 pixels
campass = $5C                   ; camera: 0 first step, 1 second step
rstart  = $5D                   ; render: first cell of a row (39 or 40)
nrows   = $5E                   ; sprite: rows to mark in the occupancy map
ln0     = $60                   ; the 8 screen lines of the row being drawn
ln1     = $62
ln2     = $64
ln3     = $66
ln4     = $68
ln5     = $6A
ln6     = $6C
ln7     = $6E
pd0     = $70                   ; spill from the tile on the right, per line
pd1     = $71
pd2     = $72
pd3     = $73
pd4     = $74
pd5     = $75
pd6     = $76
pd7     = $77
mrow    = $78                   ; map row + scroll: (mrow),y = tile in cell y
orow    = $7A                   ; occupancy row: (orow),y = cell y drawn on?
; input, sound, demo, difficulty
akd     = $82                   ; 1 = this machine can tell if a key is held
lastv   = $83                   ; 1 = the last key was up or down
tuneptr = $84                   ; next note of the tune being played
tunelen = $86                   ; ticks left of the current note
tunenote = $87                  ; the current note
demo    = $88                   ; 1 = the game is playing itself
dtimer  = $89                   ; demo frame counter (16 bit)
gnote   = $8B                   ; position in the in-game tune
tstate  = $8C                   ; 1 = waiting on the title page
dhome   = $8D                   ; demo: heading home
skill   = $8E                   ; 0 easy, 1 normal, 2 hard
level   = $8F                   ; day + skill - 1: how hard this day is

        .org $6000
        jmp start

; The tables the cell blitters index come first, so that tools/gfx.py
; knows their addresses and can keep each inside one memory page.
        .include "../build/gen_hot.s"

; ---- the program, in the order it is laid out in memory
        .include "main.s"      ; start-up, the main loop, new game / day / flight
        .include "render.s"    ; the renderer: background rows, sprites, threads, page flip
        .include "sparks.s"    ; the sparks when the bee is caught
        .include "input.s"     ; keyboard and joystick
        .include "player.s"    ; the bee: movement, solid tiles, camera and scrolling
        .include "rules.s"     ; flowers, the hive, flytraps, score, daylight
        .include "enemies.s"   ; birds, wasps and spiders
        .include "world.s"     ; building a meadow; random numbers
        .include "sound.s"     ; tones, tunes and the in-game music
        .include "demo.s"      ; the bee that flies itself
        .include "text.s"      ; text and the status panel
        .include "title.s"     ; the title page and all strings

FNUM:   .byte 0                 ; number of flowers

        .include "../build/gen_data.s"
tables_end:
