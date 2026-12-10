; HONEY RUN - src/main.s: start-up, the main loop, new game / day / flight
; (part of the program; assembled through src/bee.s)

; ============================================================
;  START-UP AND MAIN LOOP
; ============================================================
; Entered once from the boot loader.  Stops the drive, sets the
; defaults that survive from game to game (sound, skill, random
; seed) and falls into the title / game cycle.
start:  cld
        lda #0
        sta dcount              ; no sparks
        ldx BOOTSLOT            ; slot * 16 left by the boot ROM
        lda $C088,x             ; drive motor off
        lda #2
        sta sndon
        lda #1
        sta skill
        lda #12
        sta quota
        lda #$5A
        sta seed
        sta seed+1
        bit KBDSTRB

; Title page, then a new game.  Also the way out of a game or a
; demo, from anywhere: the stack is simply reset.
restart:
        ldx #$FF
        txs
        jsr title_screen
        jsr new_game
        jsr start_jingle

; ---- one frame of the game
; Order matters: input sets the bee's speed, move_bee applies it
; and moves the camera, the enemies move and are tested against
; the new bee position, check_cell handles what the bee is over,
; then everything is drawn.  "dead" and "daydone" are only flags
; until the frame has been shown.
main:   lda demo
        beq m_play
        lda KBD                 ; demo: any key goes back to the title
        bmi restart             ; (K or J there starts a game at once)
        inc dtimer
        bne m_d1
        inc dtimer+1
        lda dtimer+1
        cmp #4
        bcs restart
m_d1:   jsr demo_ai
        jmp m_go
m_play: jsr read_input
m_go:   jsr move_bee
        jsr update_enemies
        jsr check_cell
        jsr tick_sun
        inc frame
        jsr game_music
        jsr render
        lda daydone             ; (first: filling the hive on the very
        bne m_done              ; frame the bee is caught still counts)
        lda dead
        bne do_death
        jmp main
m_done: jmp do_daydone

; ---- the short tune at the start of each day
; Scratch: A X Y, tmp
start_jingle:
        lda #<tune_start
        ldx #>tune_start
        jmp play_tune

; ---- the bee was caught: tumble down, lose a life
; Sparks fly from where it was (render draws them while dcount is
; counting), with 12 frames of falling and a tone that drops in pitch (a larger
; delay value is a lower note), then either restart the day's
; flight from the hive or end the game.
do_death:
        jsr spark_init
        lda #12
        sta dcount
dd_l:   lda by
        cmp #158
        bcs dd_1
        adc #6
        sta by
dd_1:   inc frame
        jsr render
        lda dcount              ; falling pitch
        asl
        asl
        sta tmp
        asl
        clc
        adc tmp
        eor #$FF
        sec
        adc #$C0
        ldx #40
        jsr tone
        dec dcount
        bne dd_l
        lda #0
        sta dead
        dec lives
        jsr draw_lives
        lda lives
        beq game_over
        jsr reset_bee
        jmp main

; ---- no bees left
game_over:
        lda #<s_gameover
        sta ptr
        lda #>s_gameover
        sta ptr+1
        jsr print
        lda #<tune_gameover
        ldx #>tune_gameover
        jsr play_tune
        jsr wait_key
        jmp restart

; ---- hive is full: bonus for remaining daylight, next day
; The bonus is 100 points for every 16 units of sun left.  The
; score is BCD (decimal mode), so adding 1 to its middle byte is
; +100.  The quota grows by 4 a day up to 40.
do_daydone:
        lda #0
        sta daydone
        lda #<s_daydone
        sta ptr
        lda #>s_daydone
        sta ptr+1
        jsr print
        lda #<tune_daydone
        ldx #>tune_daydone
        jsr play_tune
        lda sun
        lsr
        lsr
        lsr
        lsr
        tax
        beq dn_1
dn_b:   sed                     ; 100 points per 16 units of sun
        clc
        lda score+1
        adc #1
        sta score+1
        lda score+2
        adc #0
        sta score+2
        cld
        dex
        bne dn_b
dn_1:   jsr draw_score
        jsr wait_key
        inc day
        lda quota
        cmp #40
        bcs dn_2
        adc #4
        sta quota
dn_2:   jsr new_day
        jsr start_jingle
        jmp main

; ------------------------------------------------------------
;  NEW GAME / NEW DAY / NEW FLIGHT
;  These three fall into each other: a new game starts day 1, a
;  new day builds a meadow, and every flight starts at the hive.
; Scratch: A X Y, ptr, gptr, sptr, dptr, tcol, tline, tmp, tmp+2..tmp+4
; ------------------------------------------------------------
new_game:
        lda #0
        sta score
        sta score+1
        sta score+2
        ldx skill
        lda sk_lives,x
        sta lives
        lda sk_quota,x
        sta quota
        lda #1
        sta day

; ---- build today's meadow and set how hard the day is
; level = day + skill - 1, at most 7.  From it:
;   spawnbase = 40 - 4 * level   frames between enemies (plus 0-15)
;   birdspd   = 5 + level / 2    pixels per frame
; Scratch: A X Y, ptr, gptr, sptr, dptr, tcol, tline, tmp, tmp+2..tmp+4
new_day:
        clc                     ; how hard: later days and higher skill
        lda day
        adc skill
        sbc #0                  ; (carry clear: one less)
        cmp #7
        bcc nd_1
        lda #7
nd_1:   sta level
        jsr clear_all
        jsr clear_occ
        jsr gen_world
        lda #0
        sta hive
        sta THN                 ; the pages are blank: no threads to erase
        sta THN+1
        lda level               ; spawn interval and bird speed
        sta tmp
        asl
        asl
        eor #$FF
        sec
        adc #40                 ; 40 - 4 * level
        sta spawnbase
        lda tmp
        lsr
        clc
        adc #5
        sta birdspd
        jsr draw_ground
        jsr draw_status

; ---- put the bee at the hive with a full day ahead
; Also used after losing a life: the meadow and the hive's
; contents stay, the view, enemies, load and sun are reset.
; Scratch: A X Y, ptr, gptr, sptr, dptr, tcol, tline, tmp
reset_bee:
        lda #0
        sta scroll
        sta scroll7
        sta scroll7+1
        sta scrpx
        sta scrpx+1
        sta phase
        sta bxh
        sta bvx
        sta bvy
        sta bdir
        sta load
        sta vimp
        sta dead
        sta daydone
        sta suntick
        lda #70
        sta bxl
        lda #84
        sta by
        lda #255
        sta sun
        lda #30
        sta spawntmr
        ldx #NENT-1
        lda #0
rb_e:   sta ETYPE,x
        dex
        bpl rb_e
        jsr row_count
        jsr draw_load
        jsr draw_sun
        lda #0
        jsr set_page
        bit HISCR
        rts

; ---- forget everything the occupancy maps know (both pages)
; Used together with clear_all, when the screen really is empty.
; Scratch: A X Y, ptr
clear_occ:
        lda #0                  ; the maps live in three stretches of
        sta ptr                 ; whole pages (see OCC_ROWS in gfx.py)
        lda #>OCCA
        sta ptr+1
        ldx #OCCA_PAGES
        jsr co_pg
        lda #>OCCB
        sta ptr+1
        ldx #OCCB_PAGES
        jsr co_pg
        lda #>OCCC
        sta ptr+1
        ldx #OCCC_PAGES
        jsr co_pg
        ldx #2*ROWS-1
co_d:   sta rowdirty,x
        dex
        bpl co_d
        rts

; ---- count the tiles in view on every row (rowcnt), from scratch
; The view is map columns scroll .. scroll+40.
; Scratch: A X Y, ptr, tmp
row_count:
        lda #0
        sta ptr
        lda #(MAP>>8)+ROWS-1
        sta ptr+1
        ldx #ROWS-1
rc_l:   lda #0
        sta rowcnt,x
        lda scroll
        clc
        adc #40
        tay
        lda #41
        sta tmp
rc_c:   lda (ptr),y
        beq rc_1
        inc rowcnt,x
rc_1:   dey
        dec tmp
        bne rc_c
        dec ptr+1
        dex
        bpl rc_l
        rts

; ---- keep rowcnt right when the view moves one map column:
;      column tmp+6 leaves it, column tmp+7 enters.
; Scratch: A X Y, ptr
row_shift:
        lda #0
        sta ptr
        lda #(MAP>>8)+ROWS-1
        sta ptr+1
        ldx #ROWS-1
rs_l:   ldy tmp+6
        lda (ptr),y
        beq rs_1
        dec rowcnt,x
rs_1:   ldy tmp+7
        lda (ptr),y
        beq rs_2
        inc rowcnt,x
rs_2:   dec ptr+1
        dex
        bpl rs_l
        rts

; clear X whole pages (256 bytes each) at ptr; leaves A = 0, Y = 0
; Scratch: A X Y, ptr
co_pg:  ldy #0
        tya
co_l:   sta (ptr),y
        iny
        bne co_l
        inc ptr+1
        dex
        bne co_l
        rts

; ---- choose the page to draw on.  A = 0 (page 1) or 1 (page 2)
; pagex turns a page 1 line address into a page 2 one: page 1 is
; $2000-$3FFF, page 2 $4000-$5FFF, and $20 EOR $60 = $40.
; Scratch: A X
set_page:
        sta page
        tax
        lda pg_x,x
        sta pagex
        lda pg_row,x
        sta pagerow
        rts
pg_x:   .byte $00,$60
pg_row: .byte 0,ROWS

; ---- clear both hi-res pages ($2000-$5FFF)
; Scratch: A X Y, ptr
clear_all:
        lda #$20
        sta ptr+1
        lda #0
        sta ptr
        tay
ca_l:   sta (ptr),y
        iny
        bne ca_l
        inc ptr+1
        ldx ptr+1
        cpx #$60
        bne ca_l
        rts

; ---- wait for a key (or the joystick button in joystick mode)
; In the demo nobody is there to press one, so it returns at once.
; Scratch: A
wait_key:
        lda demo
        bne wk_r
        bit KBDSTRB
        lda joymode
        beq wk_l
wk_u:   lda BUTN0               ; a button still held from play does
        bmi wk_u                ; not count: wait for it to be let go
wk_l:   lda joymode
        beq wk_k
        lda BUTN0
        bmi wk_r
wk_k:   lda KBD
        bpl wk_l
        bit KBDSTRB
wk_r:   rts
